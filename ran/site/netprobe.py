#!/usr/bin/env python3
"""netLabs!UG-5G path probes: ICMP echo round-trip times and per-hop (traceroute) times, plus a Prometheus histogram
registry for them. Used by the site exporter, the hub exporter and the UPF path prober. Standard library only.

Sockets: an unprivileged ICMP "ping socket" (SOCK_DGRAM, allowed by net.ipv4.ping_group_range), else a raw socket
(root / CAP_NET_RAW; needed where ping_group_range is "1 0", e.g. site-b, or inside a pod's network namespace).
A probe can run inside another network namespace (netns="/proc/<pid>/ns/net", needs CAP_SYS_ADMIN): the socket is
created there by the calling thread and keeps that namespace.

  python3 netprobe.py 1.1.1.1                 6 pings
  python3 netprobe.py --trace 203.0.113.11   hop-by-hop round-trip times (a firewall that drops pings still shows
                                              the routers before it)
"""
import ctypes, errno, os, select, socket, struct, threading, time

IP_RECVERR = 11
CLONE_NEWNET = 0x40000000
BUCKETS = (1, 2, 3, 5, 7.5, 10, 15, 20, 30, 50, 75, 100, 150, 200, 300, 500, 1000, 2000)
_seq = [0]
_lock = threading.Lock()


def _next_id():
    with _lock:
        _seq[0] = (_seq[0] + 1) & 0xFFFF
        return (os.getpid() * 31 + _seq[0]) & 0xFFFF


def _checksum(b):
    if len(b) % 2:
        b += b"\0"
    s = sum(struct.unpack(f"!{len(b) // 2}H", b))
    s = (s >> 16) + (s & 0xFFFF)
    s += s >> 16
    return ~s & 0xFFFF


def _in_netns(path, fn):
    """Run fn() with the calling thread in the network namespace at path (then return to the original one)."""
    if not path:
        return fn()
    libc = ctypes.CDLL(None, use_errno=True)
    home = os.open("/proc/thread-self/ns/net", os.O_RDONLY)
    target = os.open(path, os.O_RDONLY)
    try:
        if libc.setns(target, CLONE_NEWNET) != 0:
            raise OSError(ctypes.get_errno(), "setns " + path)
        try:
            return fn()
        finally:
            libc.setns(home, CLONE_NEWNET)
    finally:
        os.close(home)
        os.close(target)


class Pinger:
    """One ICMP socket (ping socket or raw) for a train of echo requests to one destination."""

    def __init__(self, dst, netns=None):
        self.dst, self.raw = dst, False

        def make():
            if os.environ.get("NETPROBE_FORCE_RAW"):
                return socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP), True
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP)
                s.setsockopt(socket.IPPROTO_IP, IP_RECVERR, 1)
                return s, False
            except OSError as e:
                if e.errno not in (errno.EACCES, errno.EPERM, errno.EPROTONOSUPPORT):
                    raise
            return socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP), True

        self.sock, self.raw = _in_netns(netns, make)
        self.ident = _next_id()
        self.seq = 0

    def close(self):
        self.sock.close()

    def echo(self, ttl=64, timeout=1.0):
        """-> (rtt_ms or None, responder address or None, 'reply' | 'hop' | 'unreach' | 'timeout')."""
        self.seq = (self.seq + 1) & 0xFFFF
        seq = self.seq
        payload = struct.pack("!d", time.time()) + b"netlabs5g-probe!" * 2
        hdr = struct.pack("!BBHHH", 8, 0, 0, self.ident, seq)
        pkt = hdr[:2] + struct.pack("!H", _checksum(hdr + payload)) + hdr[4:] + payload
        self.sock.setsockopt(socket.IPPROTO_IP, socket.IP_TTL, ttl)
        t0 = time.perf_counter()
        try:
            self.sock.sendto(pkt, (self.dst, 0))
        except OSError:
            return None, None, "unreach"
        deadline = t0 + timeout
        p = select.poll()
        p.register(self.sock, select.POLLIN | select.POLLERR)
        while True:
            left = deadline - time.perf_counter()
            if left <= 0:
                return None, None, "timeout"
            for _fd, ev in p.poll(left * 1000):
                if ev & select.POLLERR and not self.raw:
                    r = self._errqueue(seq)
                    if r:
                        return (time.perf_counter() - t0) * 1000, r[0], r[1]
                if ev & select.POLLIN:
                    try:
                        data, addr = self.sock.recvfrom(2048)
                    except OSError:
                        continue
                    r = self._match(data, addr[0], seq)
                    if r:
                        return (time.perf_counter() - t0) * 1000, r[0], r[1]

    def _errqueue(self, seq):
        try:
            data, anc, _flags, _addr = self.sock.recvmsg(2048, 512, socket.MSG_ERRQUEUE)
        except OSError:
            return None
        for level, typ, cdata in anc:
            if level == socket.IPPROTO_IP and typ == IP_RECVERR and len(cdata) >= 32:
                _errno, origin, etype, _code = struct.unpack("=IBBB", cdata[:7])
                offender = socket.inet_ntoa(cdata[16 + 4:16 + 8])
                if origin == 2:        # SO_EE_ORIGIN_ICMP
                    if len(data) >= 8 and struct.unpack("!H", data[6:8])[0] != seq:
                        return None
                    return offender, "hop" if etype == 11 else "unreach"
        return None

    def _match(self, data, src, seq):
        if self.raw:                   # raw socket: IP header first; we see every ICMP packet of the namespace
            ihl = (data[0] & 0x0F) * 4
            icmp = data[ihl:]
            if len(icmp) < 8:
                return None
            typ = icmp[0]
            if typ == 0:
                ident, s = struct.unpack("!HH", icmp[4:8])
                return (src, "reply") if ident == self.ident and s == seq else None
            if typ in (11, 3) and len(icmp) >= 8 + 20 + 8:
                inner = icmp[8:]
                ihl2 = (inner[0] & 0x0F) * 4
                orig = inner[ihl2:ihl2 + 8]
                if len(orig) == 8 and orig[0] == 8:
                    ident, s = struct.unpack("!HH", orig[4:8])
                    if ident == self.ident and s == seq:
                        return src, "hop" if typ == 11 else "unreach"
            return None
        if len(data) >= 8 and data[0] == 0 and struct.unpack("!H", data[6:8])[0] == seq:
            return src, "reply"         # ping socket: the kernel matched the identifier already
        return None


def ping_train(dst, count=6, interval=0.2, timeout=1.0, ttl=64, netns=None):
    """count echoes -> list of rtt_ms (None = lost). Errors (no route, no permission) count as lost."""
    try:
        pg = Pinger(dst, netns)
    except OSError:
        return [None] * count
    out = []
    try:
        for i in range(count):
            t0 = time.perf_counter()
            rtt, _addr, kind = pg.echo(ttl=ttl, timeout=timeout)
            out.append(rtt if kind in ("reply", "hop") else None)
            if i < count - 1:
                time.sleep(max(0.0, interval - (time.perf_counter() - t0)))
    finally:
        pg.close()
    return out


def trace(dst, max_hops=20, probes=2, timeout=1.0, netns=None, stop_after_silent=4):
    """-> list of (hop, address or None, best rtt_ms or None, reached). Stops at the destination or after
    stop_after_silent silent hops in a row (a firewall that drops echo requests ends the trace there)."""
    try:
        pg = Pinger(dst, netns)
    except OSError:
        return []
    hops, silent = [], 0
    try:
        for ttl in range(1, max_hops + 1):
            best, addr, reached = None, None, False
            for _ in range(probes):
                rtt, a, kind = pg.echo(ttl=ttl, timeout=timeout)
                if kind in ("reply", "hop", "unreach") and rtt is not None:
                    addr = a
                    best = rtt if best is None else min(best, rtt)
                    reached = reached or kind == "reply"
            hops.append((ttl, addr, best, reached))
            if reached:
                break
            silent = 0 if addr else silent + 1
            if silent >= stop_after_silent:
                break
    finally:
        pg.close()
    while hops and hops[-1][1] is None:          # drop the silent tail
        hops.pop()
    return hops


def last_responding_hop(hops):
    """(ttl, address, rtt) of the furthest hop that answered and is not the destination, or None."""
    for ttl, addr, rtt, reached in reversed(hops):
        if addr and not reached and rtt is not None:
            return ttl, addr, rtt
    return None


def default_gateway():
    """(gateway, interface) of the IPv4 default route, from /proc/net/route."""
    try:
        for line in open("/proc/net/route").read().splitlines()[1:]:
            f = line.split()
            if len(f) > 7 and f[1] == "00000000" and int(f[3], 16) & 2:
                return socket.inet_ntoa(struct.pack("<I", int(f[2], 16))), f[0]
    except (OSError, ValueError):
        pass
    return None, None


class PathStats:
    """Cumulative histogram + counters for one probed path; label dict set by the owner."""

    def __init__(self, labels):
        self.labels = labels
        self.b = [0] * len(BUCKETS)
        self.count = self.sent = self.lost = 0
        self.sum = 0.0
        self.last = {}
        self.updated = 0.0

    def add(self, rtts):
        ok = [r for r in rtts if r is not None]
        self.sent += len(rtts)
        self.lost += len(rtts) - len(ok)
        for r in ok:
            self.count += 1
            self.sum += r
            for i, le in enumerate(BUCKETS):
                if r <= le:
                    self.b[i] += 1
        if ok:
            avg = sum(ok) / len(ok)
            jit = sum(abs(a - b) for a, b in zip(ok, ok[1:])) / (len(ok) - 1) if len(ok) > 1 else 0.0
            self.last = {"min": min(ok), "avg": avg, "max": max(ok), "jitter": jit}
        else:
            self.last = {}
        self.last_loss = (len(rtts) - len(ok)) / len(rtts) if rtts else 1.0
        self.updated = time.time()


class Registry:
    """Thread-safe set of PathStats, rendered as Prometheus text. Metric family names are fixed:
    netlabs5g_path_rtt_ms (histogram), netlabs5g_path_sent_total / _lost_total (counters),
    netlabs5g_path_rtt_last_ms{stat} and netlabs5g_path_loss_last (last train), netlabs5g_path_up,
    netlabs5g_path_hop_rtt_ms{hop,addr} (latest trace)."""

    def __init__(self, base=None, stale=300):
        self.base, self.stale = base or {}, stale
        self.paths, self.traces = {}, {}
        self.lock = threading.Lock()

    def record(self, labels, rtts):
        key = tuple(sorted(labels.items()))
        with self.lock:
            ps = self.paths.get(key)
            if ps is None:
                ps = self.paths[key] = PathStats(dict(labels))
            ps.add(rtts)

    def record_trace(self, labels, hops):
        with self.lock:
            self.traces[tuple(sorted(labels.items()))] = (dict(labels), hops, time.time())

    def drop(self, pred):
        with self.lock:
            for k in [k for k, p in self.paths.items() if pred(p.labels)]:
                del self.paths[k]

    def render(self):
        now, out = time.time(), []

        def lab(d):
            return ",".join(f'{k}="{_esc(v)}"' for k, v in {**self.base, **d}.items())

        with self.lock:
            paths = list(self.paths.values())
            traces = list(self.traces.values())
        out += ["# HELP netlabs5g_path_rtt_ms ICMP round-trip time samples per probed path (ms)",
                "# TYPE netlabs5g_path_rtt_ms histogram"]
        for p in paths:
            for le, c in zip(BUCKETS, p.b):
                out.append(f'netlabs5g_path_rtt_ms_bucket{{{lab({**p.labels, "le": le})}}} {c}')
            out.append(f'netlabs5g_path_rtt_ms_bucket{{{lab({**p.labels, "le": "+Inf"})}}} {p.count}')
            out.append(f"netlabs5g_path_rtt_ms_sum{{{lab(p.labels)}}} {round(p.sum, 3)}")
            out.append(f"netlabs5g_path_rtt_ms_count{{{lab(p.labels)}}} {p.count}")
        for name, attr, help_ in (("netlabs5g_path_sent_total", "sent", "echo requests sent"),
                                  ("netlabs5g_path_lost_total", "lost", "echo requests without an answer")):
            out += [f"# HELP {name} {help_}", f"# TYPE {name} counter"]
            out += [f"{name}{{{lab(p.labels)}}} {getattr(p, attr)}" for p in paths]
        out += ["# HELP netlabs5g_path_rtt_last_ms last probe train: min/avg/max RTT and jitter (mean |delta|)",
                "# TYPE netlabs5g_path_rtt_last_ms gauge"]
        for p in paths:
            if now - p.updated < self.stale:
                out += [f'netlabs5g_path_rtt_last_ms{{{lab({**p.labels, "stat": k})}}} {round(v, 3)}' for k, v in p.last.items()]
        out += ["# HELP netlabs5g_path_loss_last loss ratio of the last probe train", "# TYPE netlabs5g_path_loss_last gauge"]
        out += [f"netlabs5g_path_loss_last{{{lab(p.labels)}}} {round(getattr(p, 'last_loss', 1.0), 3)}"
                for p in paths if now - p.updated < self.stale]
        out += ["# HELP netlabs5g_path_up 1 = the last probe train got at least one answer", "# TYPE netlabs5g_path_up gauge"]
        out += [f"netlabs5g_path_up{{{lab(p.labels)}}} {1 if p.last and now - p.updated < self.stale else 0}" for p in paths]
        out += ["# HELP netlabs5g_path_hop_rtt_ms latest hop-by-hop trace (best of 2 probes per hop)",
                "# TYPE netlabs5g_path_hop_rtt_ms gauge"]
        for labels, hops, t in traces:
            if now - t > 3 * 3600:
                continue
            for ttl, addr, rtt, reached in hops:
                if addr and rtt is not None:
                    out.append(f'netlabs5g_path_hop_rtt_ms{{{lab({**labels, "hop": ttl, "addr": addr, "reached": int(reached)})}}} {round(rtt, 3)}')
        return "\n".join(out) + "\n"


def _esc(v):
    return str(v).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


if __name__ == "__main__":
    import sys
    args = sys.argv[1:]
    if args and args[0] == "--trace":
        for ttl, addr, rtt, reached in trace(args[1]):
            print(f"{ttl:2d}  {addr or '*':16s} {'%.1f ms' % rtt if rtt is not None else '-':>10s} {'(destination)' if reached else ''}")
        h = last_responding_hop(trace(args[1]))
        print("last responding hop before the destination:", h)
    elif args:
        r = ping_train(args[0])
        ok = [x for x in r if x is not None]
        print(f"{args[0]}: {len(ok)}/{len(r)} answered", " ".join("%.1f" % x if x is not None else "*" for x in r))
    else:
        print(__doc__)

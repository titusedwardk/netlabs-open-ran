#!/usr/bin/env python3
"""netLabs!UG-5G site exporter: per-cell metrics from the running OAI gNB, the network path from this site to the core,
and log shipping to Loki. Prometheus text format on http://<tunnel IP>:9110/metrics.

  netlabs5g-exporter.py [--listen 10.200.0.3:9110] [--captures ~/captures] [--site NAME]

Cell (follows the newest gNB log that 5g-up writes, <captures>/run_*/gnb_N.log):
  gNB process up, NG Setup seen, scheduler alive (Frame.Slot every 1.28 s), connected UEs, per-UE RSRP / PUSCH SNR /
  DL-UL MCS, BLER, HARQ rounds / MAC bytes, cell DL/UL MAC bytes, random-access attempts, failures and Msg2/Msg4
  retransmissions, radio RX overruns (the host fell behind real time), log growth (a looping gNB floods its log),
  watchdog restarts, host CPU clock / load, boot time (power cuts) and free disk.
Network path (every PROBE_INTERVAL s, ICMP trains through ran/site/netprobe.py), label segment=:
  lan        this machine -> its default gateway (Wi-Fi or LAN hop)
  tunnel     -> the hub's tunnel address: this site's network + campus / ISP path + WireGuard (WireGuard's own
                crypto costs well under 1 ms; tunnel minus lan is the internet path to the hub)
  plus a hop-by-hop trace to the hub's public address and to 1.1.1.1 (netlabs5g_path_hop_rtt_ms): where along the
  internet path delay appears. Hop times are router replies from their slow path: indicative, not forwarding delay.
  core-lan   -> the core nodes' LAN addresses (through the hub)
  core-pod   -> UPF / AMF / SMF / SMSC / IMS pods (addresses from Ops /api/probe-targets)
  internet   -> 1.1.1.1 directly (this site's own internet, not through the core)
  plus the network in use (interface, Wi-Fi SSID and signal, metered or not, interface errors) and, on fixed sites, a
  4 s up/down throughput test to the hub every 6 h (CAPACITY_INTERVAL; off on the mobile laptop and on metered links).
Tunnel fallback (netlabs5g-tunnel-tcp, ran/site/tcp_tunnel.py; state in TUNNEL_STATE): installed and fresh, transport
  udp / tcp, ready (SSH to the hub and relay up), switches, roamed-back count, WireGuard handshake age.
Logs: the gNB log and the netlabs5g-gnb journal (5g-up / watchdog) are pushed to Loki (LOKI_URL), at most
  LOG_LINES_PER_S lines/s so a looping gNB cannot flood the backhaul (dropped lines are counted).
Settings come from /etc/netlabs5g/{local,site}.env (or the environment). When this file or netprobe.py changes on disk
(core/site-sync.sh), the exporter re-executes itself after a syntax check, so updates need no sudo on the site.
Standard library only. Installed on sites by `sudo netlabs5g-site monitor`; Prometheus scrapes it through the tunnel.
"""
import argparse, glob, http.server, json, os, re, shutil, socket, subprocess, sys, threading, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import netprobe  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--listen", default="")
ap.add_argument("--captures", default="", help="capture folder(s), comma-separated; the newest run wins")
ap.add_argument("--site", default="")
a = ap.parse_args() if __name__ == "__main__" else ap.parse_args([])


def env_file(p):
    d = {}
    try:
        for line in open(p):
            m = re.match(r"^([A-Z_][A-Z0-9_]*)=(.*)$", line.strip())
            if m: d[m.group(1)] = m.group(2).strip('"')
    except OSError:
        pass
    return d
ETC = "/etc/netlabs5g" if os.path.isdir("/etc/netlabs5g") else "/etc/legacy5g"      # legacy folder until the site is migrated
SITE = {**env_file(f"{ETC}/local.env"), **env_file(f"{ETC}/site.env")}
SITE_MODE = bool(SITE.get("SITE_NAME"))
def cfg(k, default=""): return os.environ.get(k) or SITE.get(k) or default


def parse_build_info(text, missing="native"):
    """Read old prose BUILD_INFO and new key=value lines without executing either."""
    def value(key, default):
        m = re.search(r"(?:^|\s)" + re.escape(key) + r"=([^\s]+)", text)
        return m.group(1) if m else default
    patches = re.search(r"(?:^patches=|patches: *)([^\n]*)", text, re.M)
    return {"release": value("release", "unknown" if text.strip() else missing),
            "oai": value("oai", "unknown"),
            "patches": ",".join(sorted(set(patches.group(1).split()))) if patches else "unknown",
            "e2": value("E2_AGENT", "unknown")}


def build_info():
    if SITE_MODE:
        path = "/opt/netlabs5g/oai/BUILD_INFO"
    else:
        user_env = env_file(os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "netlabs5g/5g-up.env"))
        build = cfg("OAI_BUILD", user_env.get("OAI_BUILD", "~/openairinterface5g/cmake_targets/ran_build/build"))
        build = os.path.expanduser(build.replace("$HOME", os.path.expanduser("~")))
        # The exporter may run as root while the laptop gNB belongs to another
        # user. Its actual executable is authoritative when a cell is running.
        for p in glob.glob("/proc/[0-9]*/comm"):
            try:
                if open(p).read().strip() != "nr-softmodem": continue
                if any(k in open(p[:-4] + "cgroup").read() for k in CONTAINER_CG): continue
                argv = open(p[:-4] + "cmdline", "rb").read().split(b"\0")
                if b"--rfsim" in argv or b"--vrtsim" in argv: continue
                build = os.path.dirname(os.readlink(p[:-4] + "exe")); break
            except OSError:
                pass
        path = os.path.join(build, "..", "BUILD_INFO")
    try:
        with open(path) as f: return parse_build_info(f.read())
    except OSError:
        return parse_build_info("", missing="unknown" if SITE_MODE else "native")

NAME = a.site or SITE.get("SITE_NAME", os.uname().nodename)
LISTEN = a.listen or f"{SITE.get('WG_CLIENT_IP', '0.0.0.0')}:9110"
CAPS = [os.path.expanduser(c) for c in (a.captures or SITE.get("CAPTURE_DIR", "") or os.path.join(os.environ.get("HOME", "/root"), "captures")).split(",") if c]

PROBE_INTERVAL = int(cfg("PROBE_INTERVAL", "30"))
HUB_TUNNEL = cfg("WG_SERVER_IP", "10.200.0.1")
HUB_PUBLIC = cfg("WG_ENDPOINT", "203.0.113.11:51820").rsplit(":", 1)[0]
CORE_LAN = [x.split("=", 1) for x in cfg("PROBE_CORE_LAN", "control-plane=10.10.0.11,worker=10.10.0.12").split(",") if "=" in x]
INTERNET = cfg("PROBE_INTERNET", "1.1.1.1")
OPS = cfg("NETLABS5G_OPS", "http://10.10.0.245")
LOKI = cfg("LOKI_URL", "http://10.10.0.246:3100")
LOG_RATE = int(cfg("LOG_LINES_PER_S", "200"))
CAP_INTERVAL = int(cfg("CAPACITY_INTERVAL", "21600" if SITE_MODE else "0"))
CAP_PORT = int(cfg("CAPACITY_PORT", "9588"))
TUNNEL_STATE = cfg("TUNNEL_STATE", "/run/netlabs5g/tcp-tunnel.json")   # written every 5 s by ran/site/tcp_tunnel.py
TUNNEL_FRESH_S = 60

ANSI = re.compile(r"\x1b\[[0-9;]*m")
R_UE = re.compile(r"UE RNTI (\w{4}) .*?(in-sync|out-of-sync) PH (-?\d+) dB PCMAX (-?\d+) dBm, average RSRP (-?\d+)")
R_DL = re.compile(r"UE (\w{4}): dlsch_rounds .*?BLER ([\d.]+) MCS \(\d\) (\d+)")
R_UL = re.compile(r"UE (\w{4}): ulsch_rounds .*?BLER ([\d.]+) MCS \(\d\) (\d+).*?SNR ([\d.-]+) dB")
R_ROUNDS = re.compile(r"UE (\w{4}): (dl|ul)sch_rounds (\d+)/(\d+)/(\d+)/(\d+)")
R_MAC = re.compile(r"UE (\w{4}): MAC:\s+TX\s+(\d+) RX\s+(\d+) bytes")

totals = {"log_bytes": 0, "overruns": 0, "underruns": 0, "ra_retx": 0}


class Cell:
    def __init__(self, log, catchup=False):
        self.log, self.pos = log, 0
        self.catchup = catchup        # exporter (re)start on a running gNB: rebuild state from the whole log, ship nothing old
        self.ng = 0; self.ng_lost = 0; self.ticks = 0; self.last_tick = 0.0; self.ra_try = 0; self.ra_fail = 0; self.rrc = 0
        self.ues = {}; self.block = set(); self.connected = 0; self.gone_dl = 0; self.gone_ul = 0
    def feed(self, sink=None):
        chunk = (64 << 20) if self.catchup else (8 << 20)
        try:
            with open(self.log, "r", errors="replace") as f:
                f.seek(self.pos); data = f.read(chunk); self.pos = f.tell()
        except OSError:
            return
        at_end = len(data) < chunk
        totals["log_bytes"] += len(data)
        now = time.time()
        for line in data.splitlines():
            line = ANSI.sub("", line)
            if sink and not self.catchup: sink(line)
            if "Frame.Slot" in line:
                self.ticks += 1; self.last_tick = now; self.connected = len(self.block); self.block = set()
                for r in [r for r, u in self.ues.items() if now - u["seen"] > 12]:   # UE gone: keep its bytes in the cell total
                    self.gone_dl += self.ues[r]["dl_bytes"]; self.gone_ul += self.ues[r]["ul_bytes"]; del self.ues[r]
                continue
            if "Received NGSetupResponse" in line: self.ng = 1
            elif "Received SCTP SHUTDOWN EVENT" in line or "AMF state  = 0" in line:
                if self.ng: self.ng_lost += 1
                self.ng = 0
            elif "Initiating RA procedure" in line: self.ra_try += 1
            elif "RA failed" in line: self.ra_fail += 1
            elif "RRC_CONNECTED reached" in line: self.rrc += 1
            elif "RX overrun" in line: totals["overruns"] += 1
            elif "underrun" in line or "underflow" in line: totals["underruns"] += 1
            elif "Scheduling retransmission of Msg" in line: totals["ra_retx"] += 1
            m = R_UE.search(line)
            if m:
                u = self.ues.setdefault(m.group(1), {"dl_bytes": 0, "ul_bytes": 0})
                u.update(seen=now, sync=int(m.group(2) == "in-sync"), ph=int(m.group(3)), rsrp=int(m.group(5))); self.block.add(m.group(1)); continue
            m = R_ROUNDS.search(line)
            if m and m.group(1) in self.ues:
                self.ues[m.group(1)][m.group(2) + "_rounds"] = [int(x) for x in m.groups()[2:]]
            for rx, keys in ((R_DL, ("dl_bler", "dl_mcs")), (R_UL, ("ul_bler", "ul_mcs", "snr"))):
                m = rx.search(line)
                if m and m.group(1) in self.ues:
                    vals = m.groups()[1:]
                    for k, v in zip(keys, vals): self.ues[m.group(1)][k] = float(v)
            m = R_MAC.search(line)
            if m and m.group(1) in self.ues:
                self.ues[m.group(1)]["dl_bytes"], self.ues[m.group(1)]["ul_bytes"] = int(m.group(2)), int(m.group(3))
        if at_end: self.catchup = False

state = {"cell": None, "run": "", "logs": 0}
lock = threading.Lock()

def newest_log():
    runs = sorted((r for c in CAPS for r in glob.glob(os.path.join(c, "run_*"))), key=os.path.getmtime)
    if not runs: return None, "", 0
    logs = sorted(glob.glob(os.path.join(runs[-1], "gnb_*.log")), key=os.path.getmtime)
    return (logs[-1] if logs else None), os.path.basename(runs[-1]), len(logs)


# ---------------------------------------------------------------------------------------------- log shipping (Loki)
class LogShip:
    """Batches lines per source and pushes them to Loki; token bucket of LOG_RATE lines/s, bounded buffer."""
    def __init__(self):
        self.buf, self.lock = [], threading.Lock()
        self.shipped = self.dropped = self.errors = 0
        self.tokens, self.t_last = float(LOG_RATE), time.time()
        self.ok = 0
    def add(self, source, line, run=""):
        if not LOKI or not line.strip(): return
        now = time.time()
        with self.lock:
            self.tokens = min(float(LOG_RATE), self.tokens + (now - self.t_last) * LOG_RATE); self.t_last = now
            if self.tokens < 1 or len(self.buf) > 20000:
                self.dropped += 1; return
            self.tokens -= 1
            self.buf.append((source, run, str(time.time_ns()), line[:4000]))
    def pusher(self):
        while True:
            time.sleep(2)
            with self.lock:
                batch, self.buf = self.buf[:5000], self.buf[5000:]
            if not batch: continue
            streams = {}
            for src, run, ts, line in batch:
                streams.setdefault((src, run), []).append([ts, line])
            body = {"streams": [{"stream": {"site": NAME, "job": "netlabs5g-site", "source": s, **({"run": r} if r else {})},
                                 "values": v} for (s, r), v in streams.items()]}
            try:
                req = urllib.request.Request(LOKI.rstrip("/") + "/loki/api/v1/push", data=json.dumps(body).encode(),
                                             headers={"Content-Type": "application/json"})
                urllib.request.urlopen(req, timeout=10).read()
                self.shipped += len(batch); self.ok = 1
            except Exception:
                self.errors += 1; self.ok = 0
                with self.lock:                        # keep the batch for the next try (bounded by the buffer cap)
                    if len(self.buf) < 20000: self.buf = batch + self.buf
                time.sleep(10)
    def journal(self):
        """5g-up / watchdog output of the netlabs5g-gnb service (sites run the cell as that service)."""
        while True:
            if shutil.which("journalctl") and subprocess.run(["systemctl", "cat", "netlabs5g-gnb"], capture_output=True).returncode == 0:
                try:
                    p = subprocess.Popen(["journalctl", "-f", "-n", "0", "-o", "cat", "-u", "netlabs5g-gnb"],
                                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors="replace")
                    for line in p.stdout: self.add("5g-up", ANSI.sub("", line.rstrip("\n")))
                except OSError:
                    pass
            time.sleep(60)
ship = LogShip()


def follower():
    while True:
        log, run, n = newest_log()
        with lock:
            if log and (state["cell"] is None or state["cell"].log != log):
                state["cell"] = Cell(log, catchup=state["cell"] is None)   # first log after a (re)start: state only
            state["run"], state["logs"] = run, n
            if state["cell"]: state["cell"].feed(lambda l, r=run: ship.add("gnb", l, r))
        time.sleep(2)

CONTAINER_CG = ("docker", "containerd", "libpod", "lxc", "kubepods")

def gnb_processes():  # (over the air, emulation) nr-softmodem processes on this host, containerised test gNBs excluded
    ota = emu = 0
    for p in glob.glob("/proc/[0-9]*/comm"):
        try:
            if open(p).read().strip() != "nr-softmodem": continue
            if any(k in open(p[:-4] + "cgroup").read() for k in CONTAINER_CG): continue
            argv = open(p[:-4] + "cmdline", "rb").read().split(b"\0")
            if b"--rfsim" in argv or b"--vrtsim" in argv: emu += 1   # RF simulator: no radio, not this site's cell
            else: ota += 1
        except OSError:
            pass
    return ota, emu

def gnb_running():  # the site's over-the-air cell only
    return 1 if gnb_processes()[0] else 0

def host():
    try: load1 = float(open("/proc/loadavg").read().split()[0])
    except OSError: load1 = 0
    f = []
    for p in glob.glob("/sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq"):
        try: f.append(int(open(p).read()) / 1000)
        except (OSError, ValueError): pass
    return load1, (sum(f) / len(f) if f else 0), (min(f) if f else 0)

def boot_time():
    try:
        for line in open("/proc/stat"):
            if line.startswith("btime "): return int(line.split()[1])
    except OSError:
        pass
    return 0

def parse_tunnel_state(text, now):
    """State of the TCP tunnel fallback (netlabs5g-tunnel-tcp, ran/site/tcp_tunnel.py) from its JSON file, or None when
    the text is not that file's format or the file was not updated in the last TUNNEL_FRESH_S (service stopped)."""
    try:
        st = json.loads(text)
        transport, age = st["transport"], now - float(st["updated"])
        if transport not in ("udp", "tcp") or not abs(age) <= TUNNEL_FRESH_S:      # NaN / inf are stale too
            return None
        def num(k, kinds=(int, float)):
            v = st.get(k)
            return v if isinstance(v, kinds) and not isinstance(v, bool) and 0 <= v < float("inf") else None
        return {"transport": transport, "ready": int(st.get("ssh_up") is True and st.get("relay_connected") is True),
                "switches": num("switches", int) or 0, "roamed_back": num("roamed_back", int) or 0,
                "handshake_age": num("handshake_age_s"), "since": num("since")}
    except Exception:          # garbage of any shape: no fallback state, never a broken scrape
        return None

def tunnel_state():
    try:
        with open(TUNNEL_STATE, errors="replace") as f: text = f.read(1 << 16)
    except OSError:
        return None
    return parse_tunnel_state(text, time.time())


# ---------------------------------------------------------------------------------------------- network path probes
paths = netprobe.Registry({"vantage": "site", "site": NAME})
net = {"iface": "", "gateway": "", "ssid": "", "kind": "", "metered": "", "signal": None, "edge": None, "targets": {}, "targets_at": 0}

def sh(args, timeout=5):
    try: return subprocess.run(args, capture_output=True, text=True, timeout=timeout).stdout.strip()
    except (OSError, subprocess.SubprocessError): return ""

def network_info():
    gw, iface = netprobe.default_gateway()
    net["gateway"], net["iface"] = gw or "", iface or ""
    wifi = os.path.isdir(f"/sys/class/net/{iface}/wireless") if iface else False
    net["kind"] = "wifi" if wifi else ("wired" if iface else "")
    net["signal"] = None
    if wifi:
        try:
            for line in open("/proc/net/wireless"):
                if line.strip().startswith(iface + ":"):
                    net["signal"] = float(line.split()[3].rstrip("."))
        except (OSError, ValueError, IndexError):
            pass
        ssid = sh(["iwgetid", "-r"]) if shutil.which("iwgetid") else ""
        if not ssid and shutil.which("nmcli"):
            for l in sh(["nmcli", "-t", "-f", "active,ssid", "dev", "wifi"]).splitlines():
                if l.startswith("yes:"): ssid = l[4:]; break
        net["ssid"] = ssid
    else:
        net["ssid"] = ""
    m = sh(["nmcli", "-t", "-g", "GENERAL.METERED", "dev", "show", iface]) if iface and shutil.which("nmcli") else ""
    net["metered"] = "yes" if m.startswith("yes") else ("no" if m.startswith("no") else "unknown")

def probe_targets():
    """[(segment, target, address, ttl)] for this cycle."""
    t = []
    if net["gateway"]: t.append(("lan", "gateway", net["gateway"], 64))
    t.append(("tunnel", "hub", HUB_TUNNEL, 64))
    t += [("core-lan", n, ip, 64) for n, ip in CORE_LAN]
    t += [("core-pod", n, ip, 64) for n, ip in sorted(net["targets"].items())]
    if INTERNET: t.append(("internet", INTERNET, INTERNET, 64))
    return t

def refresh_core_targets():
    try:
        j = json.load(urllib.request.urlopen(OPS.rstrip("/") + "/api/probe-targets", timeout=8))
        net["targets"] = {k: v for k, v in j.get("pods", {}).items() if re.fullmatch(r"\d+\.\d+\.\d+\.\d+", str(v))}
    except Exception:
        pass
    net["targets_at"] = time.time()

def prober():
    last_trace = last_inet_trace = 0
    while True:
        t0 = time.time()
        try:
            network_info()
            if time.time() - net["targets_at"] > 300: refresh_core_targets()
            if time.time() - last_trace > 600:
                hops = netprobe.trace(HUB_PUBLIC)
                paths.record_trace({"target": "hub-public", "addr": HUB_PUBLIC}, hops)
                net["edge"] = netprobe.last_responding_hop(hops); last_trace = time.time()
            if INTERNET and time.time() - last_inet_trace > 1800:
                paths.record_trace({"target": "internet", "addr": INTERNET}, netprobe.trace(INTERNET))
                last_inet_trace = time.time()
            results = {}
            def run(seg, tgt, addr, ttl):
                results[(seg, tgt, addr)] = netprobe.ping_train(addr, count=6, interval=0.2, timeout=1.0, ttl=ttl)
            th = [threading.Thread(target=run, args=x, daemon=True) for x in probe_targets()]
            for x in th: x.start()
            for x in th: x.join(15)
            live = set()
            for (seg, tgt, addr), rtts in results.items():
                paths.record({"segment": seg, "target": tgt, "addr": addr}, rtts); live.add((seg, tgt, addr))
            paths.drop(lambda l: (l["segment"], l["target"], l["addr"]) not in live and l["segment"] == "core-pod")
        except Exception as e:
            print("probe cycle failed:", repr(e), flush=True)
        time.sleep(max(1.0, PROBE_INTERVAL - (time.time() - t0)))


# ---------------------------------------------------------------------------------------------- backhaul capacity
cap = {"up": None, "down": None, "at": 0, "error": ""}

def capacity_test(seconds=4):
    """Upload then download through the tunnel to the hub's capacity server (hub exporter, port CAP_PORT)."""
    res = {}
    for d in ("UP", "DOWN"):
        s = socket.create_connection((HUB_TUNNEL, CAP_PORT), timeout=10)
        s.settimeout(seconds + 10)
        s.sendall(f"{d} {seconds}\n".encode())
        n, t0 = 0, time.time()
        if d == "UP":
            chunk = b"\0" * 65536
            while time.time() - t0 < seconds:
                s.sendall(chunk); n += len(chunk)
            s.shutdown(socket.SHUT_WR)
            reply = s.makefile().readline().split()        # server: "<bytes> <seconds>"
            res["up"] = int(reply[0]) * 8 / float(reply[1]) / 1e6 if len(reply) == 2 and float(reply[1]) > 0 else None
        else:
            while True:
                b = s.recv(65536)
                if not b: break
                n += len(b)
            res["down"] = n * 8 / max(time.time() - t0, 1e-3) / 1e6
        s.close()
    return res

def capacity_loop():
    if CAP_INTERVAL <= 0: return
    time.sleep(300)
    while True:
        if net["metered"] == "yes":
            cap["error"] = "skipped: metered connection"
        else:
            try:
                r = capacity_test(); cap.update(up=r.get("up"), down=r.get("down"), at=time.time(), error="")
            except Exception as e:
                cap["error"] = repr(e)
        time.sleep(CAP_INTERVAL)


# ---------------------------------------------------------------------------------------------- self update
def self_update():
    files = [os.path.abspath(__file__), os.path.join(HERE, "netprobe.py")]
    stamp = {f: os.path.getmtime(f) for f in files if os.path.exists(f)}
    while True:
        time.sleep(30)
        try:
            now = {f: os.path.getmtime(f) for f in files if os.path.exists(f)}
            if now != stamp:
                time.sleep(3)                                 # let site-sync finish writing
                for f in files: compile(open(f).read(), f, "exec")      # syntax check in memory (writes nothing)
                print("code changed on disk: re-executing", flush=True)
                os.execv(sys.executable, [sys.executable] + sys.argv)
        except SyntaxError as e:
            print("new code does not compile, keeping the running version:", e, flush=True)
            stamp = now
        except OSError:
            pass


# ---------------------------------------------------------------------------------------------- metrics
def render():
    out = []; base = {"site": NAME}
    def m(name, typ, rows, help_=""):
        out.append(f"# HELP {name} {help_ or name}"); out.append(f"# TYPE {name} {typ}")
        for lab, v in rows:
            l = ",".join(f'{k}="{netprobe._esc(x)}"' for k, x in {**base, **lab}.items()); out.append(f"{name}{{{l}}} {v}")
    m("netlabs5g_build_info", "gauge", [(build_info(), 1)], "installed gNB release, OAI revision, patches and E2 build option")
    now = time.time(); up = gnb_running()
    with lock:
        c, run, nlogs = state["cell"], state["run"], state["logs"]
        m("netlabs5g_site_info", "gauge", [({"gnb_id": SITE.get("GNB_ID", ""), "pci": SITE.get("PCI", ""), "tac": SITE.get("TAC", ""),
                                          "dl_mhz": SITE.get("DL_MHZ", ""), "tunnel_ip": SITE.get("WG_CLIENT_IP", LISTEN.split(':')[0]), "run": run}, 1)])
        m("netlabs5g_gnb_up", "gauge", [({}, up)], "over-the-air nr-softmodem running (RF-simulator gNBs excluded)")
        m("netlabs5g_gnb_emulation_up", "gauge", [({}, 1 if gnb_processes()[1] else 0)], "RF-simulator nr-softmodem running on this host (emulation, not on air)")
        m("netlabs5g_gnb_watchdog_restarts", "gauge", [({}, max(nlogs - 1, 0))], "gNB restarts by the 5g-up watchdog in the current run")
        m("netlabs5g_gnb_log_bytes_total", "counter", [({}, totals["log_bytes"])], "gNB log bytes read (a looping gNB floods its log)")
        m("netlabs5g_gnb_rx_overruns_total", "counter", [({}, totals["overruns"])], "radio RX overruns: the host did not keep up with real time")
        m("netlabs5g_gnb_tx_underruns_total", "counter", [({}, totals["underruns"])], "radio TX underruns / underflows")
        m("netlabs5g_cell_ra_retransmissions_total", "counter", [({}, totals["ra_retx"])], "Msg2/Msg4 retransmissions during random access")
        if c:
            alive = int(up and c.last_tick and now - c.last_tick < 10)
            m("netlabs5g_gnb_ng_setup", "gauge", [({}, c.ng * up)], "NG Setup Response received from the AMF (current gNB instance)")
            m("netlabs5g_gnb_ng_lost_total", "counter", [({}, c.ng_lost)], "NG (SCTP) association to the AMF lost; the gNB needs a restart")
            m("netlabs5g_gnb_scheduler_alive", "gauge", [({}, alive)], "Frame.Slot advancing (MAC scheduler running)")
            m("netlabs5g_gnb_scheduler_ticks_total", "counter", [({}, c.ticks)])
            m("netlabs5g_cell_connected_ues", "gauge", [({}, c.connected if alive else 0)], "UEs with MAC statistics in the last 1.28 s block")
            m("netlabs5g_cell_ra_attempts_total", "counter", [({}, c.ra_try)], "random-access preambles detected")
            m("netlabs5g_cell_ra_failures_total", "counter", [({}, c.ra_fail)], "random-access procedures failed (Msg3 not received)")
            m("netlabs5g_cell_rrc_connections_total", "counter", [({}, c.rrc)], "RRC_CONNECTED reached")
            dl = c.gone_dl + sum(u["dl_bytes"] for u in c.ues.values()); ul = c.gone_ul + sum(u["ul_bytes"] for u in c.ues.values())
            m("netlabs5g_cell_dl_bytes_total", "counter", [({}, dl)], "MAC bytes sent to UEs")
            m("netlabs5g_cell_ul_bytes_total", "counter", [({}, ul)], "MAC bytes received from UEs")
            live = {r: u for r, u in c.ues.items() if now - u["seen"] < 5} if alive else {}
            for key, name, help_ in (("rsrp", "netlabs5g_ue_rsrp_dbm", "UE-reported RSRP"), ("snr", "netlabs5g_ue_pusch_snr_db", "gNB-measured PUSCH SNR"),
                                     ("ph", "netlabs5g_ue_power_headroom_db", "UE power headroom"), ("dl_mcs", "netlabs5g_ue_dl_mcs", ""),
                                     ("ul_mcs", "netlabs5g_ue_ul_mcs", ""), ("dl_bler", "netlabs5g_ue_dl_bler", ""), ("ul_bler", "netlabs5g_ue_ul_bler", ""),
                                     ("sync", "netlabs5g_ue_in_sync", "1 = in-sync")):
                m(name, "gauge", [({"rnti": r}, u[key]) for r, u in live.items() if key in u], help_)
            m("netlabs5g_ue_dl_bytes_total", "counter", [({"rnti": r}, u["dl_bytes"]) for r, u in live.items()])
            m("netlabs5g_ue_ul_bytes_total", "counter", [({"rnti": r}, u["ul_bytes"]) for r, u in live.items()])
            m("netlabs5g_ue_harq_tx_total", "counter",
              [({"rnti": r, "dir": d, "round": str(i + 1)}, n) for r, u in live.items() for d in ("dl", "ul")
               for i, n in enumerate(u.get(d + "_rounds", []))],
              "HARQ transmissions by round (1 = first; 2-4 = retransmissions, ~8 ms each on n1 FDD)")
    load1, mhz, mhz_min = host()
    m("netlabs5g_host_load1", "gauge", [({}, load1)])
    m("netlabs5g_host_cpu_mhz", "gauge", [({"stat": "avg"}, round(mhz)), ({"stat": "min"}, round(mhz_min))], "current CPU clock (throttling shows as a drop)")
    m("netlabs5g_host_boot_time_seconds", "gauge", [({}, boot_time())], "host boot time (a change = reboot or power cut)")
    disks = []
    for p in ["/"] + [c for c in CAPS if os.path.isdir(c)]:
        try:
            st = os.statvfs(p); disks.append(({"path": p}, st.f_bavail * st.f_frsize))
        except OSError:
            pass
    m("netlabs5g_host_disk_free_bytes", "gauge", disks, "free space for the captures and the system")
    try:
        backup = json.load(open('/var/lib/netlabs5g/backup-status.json'))
    except (OSError, ValueError):
        backup = {}
    m("netlabs5g_backup_last_success_timestamp_seconds", "gauge", [({}, backup.get("last_success_timestamp_seconds", 0))],
      "completion time of newest verified mirrored backup (zero until first success)")
    m("netlabs5g_backup_bytes", "gauge", [({}, backup.get("bytes", 0))], "encrypted backup bytes retained on this site")
    try:
        mirror_since = os.stat('/etc/netlabs5g/backup-mirror.json').st_mtime
    except OSError:
        mirror_since = 0
    if mirror_since:   # present only after `netlabs5g-site backup-mirror on`, so unconfigured sites never alert
        m("netlabs5g_backup_mirror_enabled_timestamp_seconds", "gauge", [({}, mirror_since)], "when the backup mirror was enabled")
    # tunnel fallback (sudo netlabs5g-site tunnel-tcp on): the rest only while its state file is fresh
    tun = tunnel_state()
    m("netlabs5g_tunnel_fallback_installed", "gauge", [({}, 1 if tun else 0)],
      "TCP tunnel fallback service running (its state file was updated in the last 60 s)")
    if tun:
        m("netlabs5g_tunnel_transport", "gauge", [({"transport": x}, int(tun["transport"] == x)) for x in ("udp", "tcp")],
          "WireGuard to the hub runs over this transport now (tcp = through SSH because UDP to the hub is blocked)")
        m("netlabs5g_tunnel_fallback_ready", "gauge", [({}, tun["ready"])],
          "1 = SSH to the hub and the local relay are up, so the fallback can take over at once")
        m("netlabs5g_tunnel_switches_total", "counter", [({}, tun["switches"])], "UDP <-> TCP switches since the fallback service started")
        m("netlabs5g_tunnel_roamed_back_total", "counter", [({}, tun["roamed_back"])],
          "WireGuard roamed back to a half-blocked UDP path while on TCP and was put back")
        if tun["handshake_age"] is not None:
            m("netlabs5g_tunnel_handshake_age_seconds", "gauge", [({}, round(tun["handshake_age"], 1))], "age of the last WireGuard handshake with the hub")
        if tun["since"]:
            m("netlabs5g_tunnel_transport_since_timestamp_seconds", "gauge", [({}, tun["since"])],
              "when the tunnel moved to its current transport (or the fallback service started)")
    # network in use and path probes
    m("netlabs5g_site_network_info", "gauge", [({"iface": net["iface"], "gateway": net["gateway"], "kind": net["kind"], "ssid": net["ssid"],
                                              "metered": net["metered"], "edge_hop": net["edge"][1] if net["edge"] else ""}, 1)],
      "network this site uses to reach the hub (mobile cell: changes with location)")
    if net["signal"] is not None:
        m("netlabs5g_site_wifi_signal_dbm", "gauge", [({"iface": net["iface"]}, net["signal"])], "Wi-Fi signal level")
    if net["iface"]:
        rows = {}
        for k in ("rx_bytes", "tx_bytes", "rx_errors", "tx_errors", "rx_dropped", "tx_dropped"):
            try: rows[k] = int(open(f"/sys/class/net/{net['iface']}/statistics/{k}").read())
            except (OSError, ValueError): pass
        for kind in ("bytes", "errors", "dropped"):
            m(f"netlabs5g_site_iface_{kind}_total", "counter",
              [({"iface": net["iface"], "dir": d}, rows[f"{d}_{kind}"]) for d in ("rx", "tx") if f"{d}_{kind}" in rows])
    if cap["at"]:
        m("netlabs5g_capacity_mbps", "gauge", [({"dir": d}, round(cap[d], 2)) for d in ("up", "down") if cap[d] is not None],
          "site <-> hub tunnel throughput, 4 s TCP test (up = site to hub)")
        m("netlabs5g_capacity_last_run_timestamp_seconds", "gauge", [({}, int(cap["at"]))])
    m("netlabs5g_logship_lines_total", "counter", [({"result": "shipped"}, ship.shipped), ({"result": "dropped"}, ship.dropped)],
      "log lines pushed to Loki / dropped by the rate cap or a full buffer")
    m("netlabs5g_logship_up", "gauge", [({}, ship.ok)], "1 = the last push to Loki succeeded")
    return "\n".join(out) + "\n" + paths.render()

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = render().encode() if self.path.startswith("/metrics") else f"netlabs5g site exporter ({NAME}): /metrics\n".encode()
        self.send_response(200); self.send_header("Content-Type", "text/plain; version=0.0.4"); self.end_headers(); self.wfile.write(body)
    def log_message(self, *x): pass

if __name__ == "__main__":
    for target in (follower, prober, capacity_loop, ship.pusher, ship.journal, self_update):
        threading.Thread(target=target, daemon=True).start()
    host_, port = LISTEN.rsplit(":", 1)
    print(f"netlabs5g-exporter: site {NAME}, captures {','.join(CAPS)}, listening {LISTEN}, Loki {LOKI or 'off'}, "
          f"capacity test every {CAP_INTERVAL or 'never'} s", flush=True)
    http.server.ThreadingHTTPServer((host_, int(port)), H).serve_forever()

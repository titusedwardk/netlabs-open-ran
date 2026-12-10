#!/usr/bin/env python3
"""Keep a site's WireGuard tunnel up when its network blocks UDP: fall back to TCP through SSH to the hub.

Run as the root service netlabs5g-tunnel-tcp (sudo netlabs5g-site tunnel-tcp on). Always running, so a fallback
only switches the WireGuard endpoint and never waits for a connection:
  ssh      ssh -N -L 127.0.0.1:51822:127.0.0.1:51822 to the hub's public address, port 22, with a key that the hub
           restricts to that one forward (cloud/tunnel-tcp/authorize.sh); no shell
  relay    UDP 127.0.0.1:51821 <-> that forward (udp_over_tcp.py); the hub side relays to its WireGuard
  control  every 5 s:
           on UDP:  handshake older than 150 s (or none 30 s after start) and the hub (WG_SERVER_IP) does not answer
                    a ping -> WireGuard endpoint := 127.0.0.1:51821 (TCP)
           on TCP:  the hub's UDP packets are dropped (iptables, comment netlabs5g-tcp-tunnel) so WireGuard cannot roam
                    back to a half-blocked UDP path; if it does anyway, the endpoint is put back at the next tick.
                    Every 5 min check whether public UDP works (DNS to 8.8.8.8 / 1.1.1.1, NTP to a public time server); if it
                    does, or when the back-off (5, 10, 20 ... 180 min) has passed, try UDP: pause the relay, endpoint := the hub's UDP address, ping the
                    hub; answers -> stay on UDP, none -> back to TCP within ~10 s and wait twice as long next time
                    (up to 3 h). The cell's SCTP association to the AMF survives such a 10 s gap.
  mode     "auto" (above) or "tcp" (stay on TCP). netlabs5g-site tunnel-tcp off puts the UDP endpoint back.
State for status/monitoring: /run/netlabs5g/tcp-tunnel.json.
"""
import argparse
import asyncio
import json
import logging
import os
import socket
import struct
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from udp_over_tcp import Client  # noqa: E402

log = logging.getLogger("tcp-tunnel")
STALE_S = 150            # WireGuard rekeys every 120 s while PersistentKeepalive sends; older means the tunnel is dead
START_GRACE_S = 30
PROBE_S = 300
DIRECT_TRY_S = 3 * 3600
MAX_BACKOFF_S = 3 * 3600
UDP_PROBES = (("8.8.8.8", 53, "dns"), ("1.1.1.1", 53, "dns"), ("162.159.200.1", 123, "ntp"))


def hub_profile(registry, name='cloud'):
    """Select endpoint, public key and pinned SSH fallback from the same hub."""
    if name in ('cloud', 'campus'):
        profile = registry['core' if name == 'cloud' else 'campus_hub']
    else:
        entry = next((h for h in registry.get('hubs', []) if h['name'] == name), None)
        if entry is None: raise ValueError('unknown hub')
        profile = dict(registry.get(entry.get('profile'), {}), **{k:v for k,v in entry.items() if k != 'profile'})
    if not profile['tcp_fallback']['host_key']:
        raise ValueError('hub SSH host public key missing; verify it from the console first')
    return profile


# ------------------------------------------------------------------------------------------------- WireGuard access
class WireGuard:
    def __init__(self, interface, peer):
        self.interface, self.peer = interface, peer

    def _show(self, what):
        out = subprocess.run(["wg", "show", self.interface, what], capture_output=True, text=True, timeout=10).stdout
        for line in out.splitlines():
            parts = line.split("\t")
            if len(parts) == 2 and parts[0] == self.peer:
                return parts[1].strip()
        return None

    def endpoint(self):
        return self._show("endpoints")

    def handshake_age(self, now=None):
        stamp = self._show("latest-handshakes")
        if not stamp or stamp == "0":
            return None
        return max(0, (now or time.time()) - int(stamp))

    def set_endpoint(self, endpoint):
        subprocess.run(["wg", "set", self.interface, "peer", self.peer, "endpoint", endpoint], check=True, timeout=10)


def ping(host, count=3, wait=2):
    r = subprocess.run(["ping", "-n", "-q", "-c", str(count), "-i", "0.5", "-W", str(wait), host],
                       capture_output=True, timeout=count * (wait + 1) + 5)
    return r.returncode == 0


class Firewall:
    """While on TCP, drop the hub's UDP packets that still get IN (campus blocks only outbound UDP): each one is a
    valid WireGuard message and would make WireGuard roam its endpoint straight back to UDP, where replies are lost."""

    def __init__(self, udp_endpoint):
        host, port = udp_endpoint.rsplit(":", 1)
        self.rule = ["INPUT", "-p", "udp", "-s", host, "--sport", port,
                     "-m", "comment", "--comment", "netlabs5g-tcp-tunnel", "-j", "DROP"]

    def _iptables(self, op):
        try:
            return subprocess.run(["iptables", op] + self.rule, capture_output=True, timeout=10).returncode == 0
        except (OSError, subprocess.SubprocessError) as exc:
            log.error("iptables: %s", exc)
            return False

    def block(self):
        if not self._iptables("-C"):
            self._iptables("-I")

    def unblock(self):
        for _ in range(10):
            if not self._iptables("-D"):
                break


def _probe_packet(kind):
    if kind == "ntp":
        return b"\x1b" + 47 * b"\0"
    # DNS query: id, recursion desired, one question for "." type NS
    return struct.pack("!HHHHHH", 0x5e2a, 0x0100, 1, 0, 0, 0) + b"\x00" + struct.pack("!HH", 2, 1)


def public_udp_works(timeout=2.0):
    for host, port, kind in UDP_PROBES:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(timeout)
        try:
            s.sendto(_probe_packet(kind), (host, port))
            if s.recvfrom(512)[0]:
                return True
        except OSError:
            pass
        finally:
            s.close()
    return False


# --------------------------------------------------------------------------------------------------------- control
class Controller:
    """Decides UDP or TCP. Blocking helpers (wg, ping, probes) are injected so the logic is testable."""

    def __init__(self, cfg, wg, relay, ping_hub, udp_probe, clock=time.monotonic, fw=None):
        self.cfg, self.wg, self.relay, self.fw = cfg, wg, relay, fw
        self.ping_hub, self.udp_probe, self.clock = ping_hub, udp_probe, clock
        self.local = "127.0.0.1:%d" % cfg["local_udp"]
        self.started = clock()
        self.backoff = PROBE_S
        self.next_probe = self.started + PROBE_S
        self.last_direct_try = self.started
        self.since = time.time()
        self.reason = "start"
        self.switches = 0
        self.roamed_back = 0
        self.want = "tcp" if wg.endpoint() == self.local else "udp"   # a restart while on TCP stays on TCP
        if self.want == "tcp" and fw:
            fw.block()

    @property
    def transport(self):
        return "tcp" if self.wg.endpoint() == self.local else "udp"

    def _switch(self, endpoint, reason):
        self.want = "tcp" if endpoint == self.local else "udp"
        if self.fw:
            (self.fw.block if self.want == "tcp" else self.fw.unblock)()
        self.wg.set_endpoint(endpoint)
        self.since, self.reason = time.time(), reason
        self.switches += 1
        log.warning("tunnel now on %s: %s", "TCP" if endpoint == self.local else "UDP", reason)

    def to_tcp(self, reason):
        self._switch(self.local, reason)
        self.next_probe = self.clock() + self.backoff

    def tick(self):
        now = self.clock()
        on_tcp = self.wg.endpoint() == self.local
        if self.want == "tcp" and not on_tcp:   # WireGuard roamed back to UDP (a hub packet got in): undo it
            if self.fw:
                self.fw.block()
            self.wg.set_endpoint(self.local)
            self.roamed_back += 1
            on_tcp = True
        if self.cfg.get("mode") == "tcp":
            if not on_tcp:
                self.to_tcp("mode tcp")
            return
        if not on_tcp:
            age = self.wg.handshake_age()
            stale = age > STALE_S if age is not None else now - self.started > START_GRACE_S
            if stale and not self.ping_hub():
                self.to_tcp("UDP handshake %s, hub %s not answering" %
                            ("%d s old" % age if age is not None else "never", self.cfg["hub_ip"]))
            return
        if now < self.next_probe:
            return
        # public UDP answering is a hint, not proof either way (15 Oct: campus let WireGuard's port through again while
        # DNS/NTP to the internet stayed blocked), so also try the hub directly, every 5, 10, 20 ... 180 min
        if self.udp_probe() or now - self.last_direct_try >= min(self.backoff, DIRECT_TRY_S):
            self.try_udp()
        else:
            self.next_probe = now + PROBE_S        # look again in 5 min, no tunnel gap

    def try_udp(self):
        self.last_direct_try = self.clock()
        self.relay.paused = True                # no hub replies over TCP while testing, or WireGuard roams back
        try:
            if self.fw:
                self.fw.unblock()
            self.wg.set_endpoint(self.cfg["udp_endpoint"])
            ok = self.ping_hub(count=5, wait=2)
        finally:
            self.relay.paused = False
        if ok:
            self.want = "udp"
            self.backoff = PROBE_S
            self.since, self.reason = time.time(), "UDP works again"
            self.switches += 1
            log.warning("tunnel now on UDP: UDP works again")
        else:
            if self.fw:
                self.fw.block()
            self.wg.set_endpoint(self.local)
            self.backoff = min(self.backoff * 2, MAX_BACKOFF_S)
            self.next_probe = self.clock() + self.backoff
            log.info("UDP to the hub still blocked; staying on TCP, next try in %d min", self.backoff // 60)

    def state(self, ssh_up):
        age = self.wg.handshake_age()
        return {"transport": self.transport, "mode": self.cfg.get("mode", "auto"), "since": int(self.since),
                "reason": self.reason, "switches": self.switches, "roamed_back": self.roamed_back, "handshake_age_s": age,
                "ssh_up": ssh_up, "relay_connected": self.relay.connected.is_set(),
                "next_udp_try_s": max(0, int(self.next_probe - self.clock())) if self.transport == "tcp" else None,
                "updated": int(time.time())}


# ------------------------------------------------------------------------------------------------------------- ssh
class Ssh:
    def __init__(self, cfg):
        self.cfg = cfg
        self.up = False

    def command(self):
        s = self.cfg["ssh"]
        return ["ssh", "-N", "-T", "-F", "/dev/null", "-i", s["key"], "-p", str(s["port"]),
                "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-o", "ExitOnForwardFailure=yes",
                "-o", "StrictHostKeyChecking=yes", "-o", "UserKnownHostsFile=" + s["known_hosts"],
                "-o", "GlobalKnownHostsFile=/dev/null", "-o", "ConnectTimeout=15",
                "-o", "ServerAliveInterval=10", "-o", "ServerAliveCountMax=3",
                "-L", "127.0.0.1:%d:%s" % (self.cfg["forward_port"], self.cfg["hub_relay"]),
                "%s@%s" % (s["user"], s["host"])]

    async def run(self):
        delay = 5
        while True:
            started = time.monotonic()
            proc = await asyncio.create_subprocess_exec(*self.command(), stdin=subprocess.DEVNULL,
                                                        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            self.up = True
            err = (await proc.stderr.read()).decode(errors="replace").strip()
            rc = await proc.wait()
            self.up = False
            ran = time.monotonic() - started
            delay = 5 if ran > 60 else min(delay * 2, 120)
            log.warning("ssh to the hub ended (status %s after %d s)%s; again in %d s", rc, ran,
                        ": " + err.splitlines()[-1] if err else "", delay)
            await asyncio.sleep(delay)


async def control_loop(ctl, ssh, state_path):
    loop = asyncio.get_running_loop()
    while True:
        try:
            await loop.run_in_executor(None, ctl.tick)
        except Exception as exc:  # a failed wg/ping call must not stop the service
            log.error("control: %s", exc)
        try:
            os.makedirs(os.path.dirname(state_path), exist_ok=True)
            tmp = state_path + ".tmp"
            with open(tmp, "w") as f:
                json.dump(ctl.state(ssh.up), f)
            os.replace(tmp, state_path)
        except Exception as exc:
            log.error("state file: %s", exc)
        await asyncio.sleep(5)


async def amain(cfg, state_path):
    wg = WireGuard(cfg["wg_if"], cfg["peer"])
    relay = Client(("127.0.0.1", cfg["local_udp"]), ("127.0.0.1", cfg["forward_port"]))
    await relay.start()
    port = subprocess.run(["wg", "show", cfg["wg_if"], "listen-port"], capture_output=True, text=True).stdout.strip()
    if port.isdigit():      # so hub replies can be delivered before WireGuard has sent anything to the relay
        relay.wg_addr = ("127.0.0.1", int(port))
    ctl = Controller(cfg, wg, relay, lambda count=3, wait=2: ping(cfg["hub_ip"], count, wait), public_udp_works,
                     fw=Firewall(cfg["udp_endpoint"]))
    ssh = Ssh(cfg)
    log.info("started: %s, endpoint %s, mode %s", cfg["wg_if"], wg.endpoint(), cfg.get("mode", "auto"))
    await asyncio.gather(relay.run(), ssh.run(), control_loop(ctl, ssh, state_path))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", default="/etc/netlabs5g/tcp-tunnel.json")
    p.add_argument("--state", default="/run/netlabs5g/tcp-tunnel.json")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    with open(a.config) as f:
        cfg = json.load(f)
    asyncio.run(amain(cfg, a.state))


if __name__ == "__main__":
    main()

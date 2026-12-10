#!/usr/bin/env python3
"""netLabs!UG-5G hub exporter: per-site backhaul metrics at the WireGuard hub, in Prometheus text format on :9586/metrics.

For every peer of the hub interface: bytes received from / sent to the site (the site's whole N2 + N3 + Xn
traffic), latest handshake, endpoint (the site's public NAT address), and a 5-packet ICMP train to the site's
tunnel address every 10 s (netlabs5g_backhaul_* as before, plus the netlabs5g_path_* histograms of netprobe.py).
Hub-side path probes (vantage="hub", every 30 s): segment site (each site's tunnel address), core-lan (the worker
node), core-pod (UPF/AMF/SMF/SMSC/IMS pods, addresses from Ops /api/probe-targets) and internet (1.1.1.1).
Capacity server: TCP on <hub tunnel IP>:9588 for the sites' 4 s up/down throughput tests ("UP n" / "DOWN n").
Site names come from the registry (ConfigMap netlabs5g-sites). Runs the host's `wg` via nsenter (pod: hostNetwork,
hostPID, privileged); ICMP from the host network. Standard library only (+ netprobe.py from ran/site).
"""
import http.server, json, os, re, socket, subprocess, threading, time, urllib.request
import netprobe

IF, PORT, REG = os.environ.get("WG_IF", "wg0"), int(os.environ.get("PORT", "9586")), os.environ.get("REGISTRY", "/sites/registry.json")
OPS = os.environ.get("NETLABS5G_OPS", "http://10.10.0.245")
CORE_LAN = [x.split("=", 1) for x in os.environ.get("PROBE_CORE_LAN", "worker=10.10.0.12").split(",") if "=" in x]
INTERNET = os.environ.get("PROBE_INTERNET", "1.1.1.1")
CAP_BIND, CAP_PORT = os.environ.get("CAPACITY_BIND", "10.200.0.1"), int(os.environ.get("CAPACITY_PORT", "9588"))
HOST = ["nsenter", "-t", "1", "-m", "-n", "--"]
state = {"peers": [], "ping": {}, "ok": 0, "poll_seconds": 0.0, "polls": 0}
lock = threading.Lock()
paths = netprobe.Registry({"vantage": "hub"})
core = {"pods": {}, "at": 0}
capstat = {"tests": 0, "busy": 0, "last": {}}

def registry():
    try:
        with open(REG) as f:
            r = json.load(f)
        m = {s["wg_ip"]: {**s, "kind": "site"} for s in r.get("sites", [])}
        m.update({c["wg_ip"]: {**c, "kind": "client"} for c in r.get("clients", [])})
        m.update({n["wg_ip"]: {**n, "kind": "node"} for n in r.get("nodes", [])})
        location = os.environ.get('HUB_LOCATION', 'cloud')
        remote = r.get('core' if location == 'campus' else 'campus_hub', {})
        if remote.get('wg_server_pubkey'):
            m[remote['wg_server_ip']] = {'kind': 'hub', 'name': 'cloud' if location == 'campus' else 'campus',
                                         'pubkey': remote['wg_server_pubkey']}
        return m
    except Exception:
        return {}

def run(args, timeout):
    return subprocess.run(HOST + args, capture_output=True, text=True, timeout=timeout)

def poll_once():
    t0 = time.time(); peers = []; ok = 0
    reg = registry()
    hub_keys = {s["pubkey"]: ip for ip, s in reg.items() if s["kind"] == "hub"}
    try:
        r = run(["wg", "show", IF, "dump"], 10)
        for line in r.stdout.splitlines()[1:]:
            f = line.split("\t")
            if len(f) < 8: continue
            pub, _psk, ep, allowed, hs, rx, tx = f[:7]
            ips = [a.split("/")[0] for a in allowed.split(",") if a.strip().endswith("/32")]
            if pub in hub_keys: ips = [hub_keys[pub]]
            peers.append({"pub": pub, "endpoint": "" if ep == "(none)" else ep, "ip": ips[0] if ips else "",
                          "hs": int(hs), "rx": int(rx), "tx": int(tx)})
        ok = int(r.returncode == 0)
    except Exception:
        pass
    reg, pings, res = registry(), {}, {}
    def one(p):
        res[p["ip"]] = netprobe.ping_train(p["ip"], count=5, interval=0.2, timeout=1.0)
    th = [threading.Thread(target=one, args=(p,), daemon=True) for p in peers if p["ip"]]
    for x in th: x.start()
    for x in th: x.join(12)
    for ip, rtts in res.items():
        okr = [v for v in rtts if v is not None]
        pings[ip] = {"sent": len(rtts), "recv": len(okr), "rtt": [min(okr), sum(okr) / len(okr), max(okr)] if okr else None}
        s = reg.get(ip, {})
        if s.get("kind") == "site":
            paths.record({"segment": "site", "target": s["name"], "site": s["name"], "addr": ip}, rtts)
    with lock:
        state.update(peers=peers, ping=pings, ok=ok, poll_seconds=time.time() - t0, polls=state["polls"] + 1)

def poller():
    while True:
        poll_once(); time.sleep(10)

def core_prober():
    while True:
        t0 = time.time()
        try:
            if time.time() - core["at"] > 300:
                try:
                    j = json.load(urllib.request.urlopen(OPS.rstrip("/") + "/api/probe-targets", timeout=8))
                    core["pods"] = {k: v for k, v in j.get("pods", {}).items() if re.fullmatch(r"\d+\.\d+\.\d+\.\d+", str(v))}
                except Exception:
                    pass
                core["at"] = time.time()
            targets = [("core-lan", n, ip) for n, ip in CORE_LAN] + [("core-pod", n, ip) for n, ip in sorted(core["pods"].items())]
            if INTERNET: targets.append(("internet", INTERNET, INTERNET))
            res = {}
            def one(seg, tgt, ip): res[(seg, tgt, ip)] = netprobe.ping_train(ip, count=6, interval=0.2, timeout=1.0)
            th = [threading.Thread(target=one, args=t, daemon=True) for t in targets]
            for x in th: x.start()
            for x in th: x.join(15)
            for (seg, tgt, ip), rtts in res.items():
                paths.record({"segment": seg, "target": tgt, "addr": ip}, rtts)
            live = set(res)
            paths.drop(lambda l: l.get("segment") == "core-pod" and (l["segment"], l["target"], l["addr"]) not in live)
        except Exception as e:
            print("core probe cycle failed:", repr(e), flush=True)
        time.sleep(max(1.0, 30 - (time.time() - t0)))

def capacity_server():
    """One test at a time. 'UP n': read until EOF (n <= 10 s), reply '<bytes> <seconds>'. 'DOWN n': send for n s."""
    busy = threading.Lock()
    def handle(c, addr):
        try:
            c.settimeout(20)
            if not busy.acquire(blocking=False):
                capstat["busy"] += 1; c.sendall(b"BUSY\n"); return
            try:
                line = b""
                while not line.endswith(b"\n") and len(line) < 32:
                    b = c.recv(1)
                    if not b: return
                    line += b
                parts = line.decode(errors="replace").split()
                if len(parts) != 2 or parts[0] not in ("UP", "DOWN"): return
                secs = min(max(float(parts[1]), 1.0), 10.0)
                if parts[0] == "UP":
                    n, t_first, t_last = 0, None, None
                    deadline = time.time() + secs + 10
                    while time.time() < deadline:
                        b = c.recv(262144)
                        if not b: break
                        t_last = time.time(); t_first = t_first or t_last; n += len(b)
                    dur = (t_last - t_first) if t_first and t_last and t_last > t_first else secs
                    c.sendall(f"{n} {dur:.4f}\n".encode())
                else:
                    chunk, t0 = b"\0" * 65536, time.time()
                    while time.time() - t0 < secs:
                        c.sendall(chunk)
                capstat["tests"] += 1; capstat["last"][addr[0]] = time.time()
            finally:
                busy.release()
        except OSError:
            pass
        finally:
            c.close()
    while True:
        try:
            srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind((CAP_BIND, CAP_PORT)); srv.listen(4)
            print(f"capacity server on {CAP_BIND}:{CAP_PORT}", flush=True)
            while True:
                c, addr = srv.accept()
                threading.Thread(target=handle, args=(c, addr), daemon=True).start()
        except OSError as e:
            print("capacity server:", repr(e), "(retry in 60 s)", flush=True)
            time.sleep(60)

def esc(v): return str(v).replace("\\", "\\\\").replace('"', '\\"')

def render():
    reg = registry(); now = time.time(); out = []
    def m(name, help_, typ, rows):
        out.append(f"# HELP {name} {help_}"); out.append(f"# TYPE {name} {typ}")
        for labels, val in rows:
            lab = ",".join(f'{k}="{esc(v)}"' for k, v in labels.items())
            out.append(f"{name}{{{lab}}} {val}" if lab else f"{name} {val}")
    with lock:
        peers, pings, ok = list(state["peers"]), dict(state["ping"]), state["ok"]
        m("netlabs5g_hub_up", "wg show succeeded on the last poll", "gauge", [({}, ok)])
        m("netlabs5g_hub_poll_seconds", "duration of the last poll (wg + pings)", "gauge", [({}, round(state["poll_seconds"], 3))])
    compute = [(ip, n) for ip, n in reg.items() if n['kind'] == 'node']
    handshake = {p['ip']: p['hs'] for p in peers}
    m("netlabs5g_compute_registered", "compute nodes enrolled in the registry", "gauge",
      [({'node': n['name'], 'tunnel_ip': ip}, 1) for ip, n in compute])
    # Emit 0 for an absent peer too; a removed/missing peer must not disappear from alerting.
    m("netlabs5g_compute_last_handshake_timestamp_seconds", "compute handshake (0 = missing/never)", "gauge",
      [({'node': n['name'], 'tunnel_ip': ip}, handshake.get(ip, 0)) for ip, n in compute])
    m("netlabs5g_hub_link_last_handshake_timestamp_seconds", "inter-hub handshake (0 = missing)", "gauge",
      [({'peer': n['name']}, handshake.get(ip, 0)) for ip, n in reg.items() if n['kind'] == 'hub'])
    def lab(p):
        s = reg.get(p["ip"], {})
        return {"site": s.get("name", p["ip"] or p["pub"][:8]), "tunnel_ip": p["ip"], "kind": s.get("kind", "unknown")}
    m("netlabs5g_backhaul_rx_bytes_total", "bytes received at the hub from the site (site uplink: N2+N3+Xn)", "counter", [(lab(p), p["rx"]) for p in peers])
    m("netlabs5g_backhaul_tx_bytes_total", "bytes sent by the hub to the site (site downlink)", "counter", [(lab(p), p["tx"]) for p in peers])
    m("netlabs5g_backhaul_last_handshake_timestamp_seconds", "latest WireGuard handshake (0 = never)", "gauge", [(lab(p), p["hs"]) for p in peers])
    m("netlabs5g_backhaul_handshake_age_seconds", "seconds since the latest handshake (-1 = never)", "gauge",
      [(lab(p), round(now - p["hs"]) if p["hs"] else -1) for p in peers])
    rtt_rows, loss_rows, up_rows, info_rows = [], [], [], []
    for p in peers:
        pg = pings.get(p["ip"]); l = lab(p)
        if pg:
            loss_rows.append((l, round(1 - pg["recv"] / max(pg["sent"], 1), 3)))
            if pg["rtt"]:
                for stat, v in zip(("min", "avg", "max"), pg["rtt"]): rtt_rows.append(({**l, "stat": stat}, round(v, 3)))
        fresh = p["hs"] and now - p["hs"] < 180
        up_rows.append((l, int(bool(fresh and pg and pg["recv"] > 0))))
        s = reg.get(p["ip"], {})
        info_rows.append(({**l, "endpoint": p["endpoint"].rsplit(":", 1)[0], "gnb_id": s.get("gnb_id", ""), "pci": s.get("pci", ""),
                           "tac": s.get("tac", ""), "dl_mhz": s.get("dl_mhz", ""), "lat": s.get("lat", ""), "lon": s.get("lon", ""),
                           "mobile": str(bool(s.get("mobile", False))).lower()}, 1))
    m("netlabs5g_backhaul_rtt_ms", "ping round-trip time hub -> site tunnel address (5 packets every 10 s)", "gauge", rtt_rows)
    m("netlabs5g_backhaul_loss_ratio", "ping loss hub -> site (0..1)", "gauge", loss_rows)
    m("netlabs5g_backhaul_up", "1 = handshake in the last 180 s and the site answers ping", "gauge", up_rows)
    m("netlabs5g_site_info", "site identity (from the registry) and public endpoint", "gauge", info_rows)
    m("netlabs5g_sites_registered", "gNB sites in the registry", "gauge", [({}, sum(1 for s in reg.values() if s["kind"] == "site"))])
    m("netlabs5g_clients_registered", "tunnel clients (PCs) in the registry", "gauge", [({}, sum(1 for s in reg.values() if s["kind"] == "client"))])
    m("netlabs5g_capacity_server_tests_total", "throughput tests served to sites", "counter", [({}, capstat["tests"])])
    return "\n".join(out) + "\n" + paths.render()

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = render().encode() if self.path.startswith("/metrics") else b"netlabs5g hub exporter: /metrics\n"
        self.send_response(200); self.send_header("Content-Type", "text/plain; version=0.0.4"); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass

if __name__ == "__main__":
    for t in (poller, core_prober, capacity_server):
        threading.Thread(target=t, daemon=True).start()
    http.server.ThreadingHTTPServer(("", PORT), H).serve_forever()

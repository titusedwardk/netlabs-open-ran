#!/usr/bin/env python3
"""netLabs!UG-5G UPF path prober: round-trip times measured from inside the UPFs' network namespaces, on :9587/metrics.

Runs on the UPF's node (Deployment netlabs5g-path-prober: hostPID to find the UPF processes, privileged to enter their
network namespace with setns). Nothing in the UPF changes; the UPF is not restarted. Probes (vantage="upf"):
  ue     each phone's PDU-session address, every UE_INTERVAL s (default 300): 6 echoes 0.5 s apart. The first one is
         reported apart as netlabs5g_ue_wakeup_ms: if the phone was idle it includes paging and RRC set-up; the other
         five are the connected round trip (UPF -> gNB -> radio -> phone and back) in netlabs5g_path_rtt_ms.
         Session addresses come from the SMF log (UE SUPI[...] DNN[...] IPv4[...] / Removed Session), followed through
         the Kubernetes API; the phone's cell (site) from the SMSC's netlabs5g_ue_location_info.
  site   each gNB site's tunnel address over the user-plane path (UPF -> hub -> WireGuard -> site), every 30 s
  n6     the internet from the UPF (1.1.1.1, 8.8.8.8), every 30 s: the N6 / breakout segment
UE probing wakes idle phones every UE_INTERVAL s (a little battery); UE_PROBES=0 turns it off. Standard library only
(+ netprobe.py).
"""
import ctypes, glob, http.server, json, os, re, ssl, threading, time, urllib.request
import netprobe

PORT = int(os.environ.get("PORT", "9587"))
SMF_NS = os.environ.get("SMF_NAMESPACE", "open5gs")
SMF_SELECTOR = os.environ.get("SMF_SELECTOR", "app.kubernetes.io/name=smf")
REG = os.environ.get("REGISTRY", "/sites/registry.json")
SMSC_METRICS = os.environ.get("SMSC_METRICS", "http://ims-smsc.ims.svc.cluster.local:9200/metrics")
N6_TARGETS = [x for x in os.environ.get("N6_TARGETS", "1.1.1.1,8.8.8.8").split(",") if x]
UE_PROBES = os.environ.get("UE_PROBES", "1") == "1"
UE_INTERVAL = int(os.environ.get("UE_INTERVAL", "300"))
ANSI = re.compile(r"\x1b\[[0-9;]*m")
R_ADD = re.compile(r"UE SUPI\[imsi-(\d+)\] DNN\[([^\]]+)\] IPv4\[([\d.]+)\]")
R_DEL = re.compile(r"Removed Session: UE IMSI:\[imsi-(\d+)\] DNN:\[([^:\]]+)[^\]]*\] IPv4:\[([\d.]+)\]")

paths = netprobe.Registry({"vantage": "upf"})
sessions, locations = {}, {}          # (imsi, dnn) -> ip ; imsi -> {"site", "msisdn"}
wake = {}                             # imsi -> (rtt_ms or None, timestamp, dnn)
upfs = {}                             # name -> {"pid", "netns", "nets": [(net, mask)]}
lock = threading.Lock()
stats = {"smf_lines": 0, "smf_follow": 0}


def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)


def k8s(path, stream=False):
    tok = open("/var/run/secrets/kubernetes.io/serviceaccount/token").read().strip()
    ctx = ssl.create_default_context(cafile="/var/run/secrets/kubernetes.io/serviceaccount/ca.crt")
    host = os.environ.get("KUBERNETES_SERVICE_HOST", "kubernetes.default.svc")
    req = urllib.request.Request(f"https://{host}{path}", headers={"Authorization": f"Bearer {tok}"})
    return urllib.request.urlopen(req, context=ctx, timeout=None if stream else 30)


def follow_smf():
    since = 7 * 86400                                  # rebuild the session table from the last week of SMF log
    while True:
        try:
            pods = json.load(k8s(f"/api/v1/namespaces/{SMF_NS}/pods?labelSelector={urllib.request.quote(SMF_SELECTOR)}"))
            pod = next(p["metadata"]["name"] for p in pods["items"] if p["status"].get("phase") == "Running")
            log("following SMF log of", pod, "since", since, "s")
            stats["smf_follow"] += 1
            for raw in k8s(f"/api/v1/namespaces/{SMF_NS}/pods/{pod}/log?follow=true&sinceSeconds={since}", stream=True):
                line = ANSI.sub("", raw.decode("utf-8", errors="replace"))
                stats["smf_lines"] += 1
                m = R_ADD.search(line)
                if m:
                    with lock: sessions[(m.group(1), m.group(2))] = m.group(3)
                    continue
                m = R_DEL.search(line)
                if m:
                    with lock:
                        if sessions.get((m.group(1), m.group(2))) == m.group(3): del sessions[(m.group(1), m.group(2))]
        except Exception as e:
            log("SMF log follow interrupted:", repr(e))
        since = 120
        time.sleep(5)


def find_upfs():
    """UPF processes on this node and the UE subnets routed to their TUN devices (from /proc/<pid>/net/route)."""
    found = {}
    for comm in glob.glob("/proc/[0-9]*/comm"):
        try:
            if open(comm).read().strip() != "open5gs-upfd": continue
            pid = comm.split("/")[2]
            nets = []
            for line in open(f"/proc/{pid}/net/route").read().splitlines()[1:]:
                f = line.split()
                if f[0].startswith("ogstun"):
                    dst, mask = int(f[1], 16), int(f[7], 16)
                    if mask: nets.append((f[0], dst, mask))
            if nets:          # the internet UPF has ogstun (10.45/16) and a spare ogstun2; the IMS UPF only ogstun2
                name = "internet" if any(n[0] == "ogstun" for n in nets) else "ims"
                found[name] = {"pid": pid, "netns": f"/proc/{pid}/ns/net", "nets": nets}
        except (OSError, ValueError, IndexError):
            pass
    return found


def ip_le(ip):  # dotted quad -> little-endian int as in /proc/net/route
    a = [int(x) for x in ip.split(".")]
    return a[0] | a[1] << 8 | a[2] << 16 | a[3] << 24


def upf_for(ip, dnn=""):
    """The UPF serving this session: by DNN (internet -> open5gs-upf, ims -> ims-core), else by route."""
    want = "internet" if dnn == "internet" else ("ims" if dnn == "ims" else "")
    if want in upfs: return want, upfs[want]
    v = ip_le(ip)
    for name, u in upfs.items():
        if any(v & mask == dst & mask for _if, dst, mask in u["nets"]): return name, u
    return None, None


def refresh_locations():
    try:
        txt = urllib.request.urlopen(SMSC_METRICS, timeout=8).read().decode()
        loc = {}
        for m in re.finditer(r'netlabs5g_ue_location_info\{imsi="(\d+)",msisdn="(\d*)",site="([^"]*)"', txt):
            loc[m.group(1)] = {"msisdn": m.group(2), "site": m.group(3)}
        with lock:
            locations.clear(); locations.update(loc)
    except Exception:
        pass


def sites():
    try: return [(s["name"], s["wg_ip"]) for s in json.load(open(REG)).get("sites", [])]
    except Exception: return []


def path_cycle():
    """N6 and site paths from the internet UPF, every 30 s."""
    while True:
        t0 = time.time()
        try:
            upfs.clear(); upfs.update(find_upfs())
            refresh_locations()
            u = upfs.get("internet")
            if u:
                res = {}
                def one(seg, tgt, ip, site):
                    res[(seg, tgt, ip, site)] = netprobe.ping_train(ip, count=6, interval=0.2, timeout=1.0, netns=u["netns"])
                th = [threading.Thread(target=one, args=("n6", t, t, ""), daemon=True) for t in N6_TARGETS]
                th += [threading.Thread(target=one, args=("site", n, ip, n), daemon=True) for n, ip in sites()]
                for x in th: x.start()
                for x in th: x.join(15)
                for (seg, tgt, ip, site), rtts in res.items():
                    paths.record({"segment": seg, "target": tgt, "addr": ip, **({"site": site} if site else {})}, rtts)
        except Exception as e:
            log("path cycle failed:", repr(e))
        time.sleep(max(1.0, 30 - (time.time() - t0)))


def ue_cycle():
    """Every UE_INTERVAL s: each phone once (internet session preferred, else ims), probes spread over the interval."""
    time.sleep(20)
    while True:
        t0 = time.time()
        with lock:
            by_imsi = {}
            for (imsi, dnn), ip in sessions.items():
                if dnn == "internet" or imsi not in by_imsi: by_imsi[imsi] = (dnn, ip)
            loc = dict(locations)
        gap = UE_INTERVAL / max(len(by_imsi), 1)
        live = set()
        for imsi, (dnn, ip) in sorted(by_imsi.items()):
            name, u = upf_for(ip, dnn)
            if not u: continue
            rtts = netprobe.ping_train(ip, count=6, interval=0.5, timeout=3.0, netns=u["netns"])
            l = loc.get(imsi, {})
            labels = {"segment": "ue", "target": imsi, "imsi": imsi, "msisdn": l.get("msisdn", ""), "site": l.get("site", ""), "dnn": dnn, "addr": ip}
            paths.record(labels, rtts[1:])
            wake[imsi] = (rtts[0], time.time(), dnn, l.get("site", ""), l.get("msisdn", ""))
            live.add(imsi)
            time.sleep(min(gap, 30))
        paths.drop(lambda l: l.get("segment") == "ue" and l.get("imsi") not in live)
        for k in [k for k in wake if k not in live]: del wake[k]
        time.sleep(max(5.0, UE_INTERVAL - (time.time() - t0)))


def render():
    out = []
    with lock:
        sess = dict(sessions)
    out += ["# HELP netlabs5g_ue_session_info PDU sessions seen in the SMF log (address per IMSI and DNN)",
            "# TYPE netlabs5g_ue_session_info gauge"]
    out += [f'netlabs5g_ue_session_info{{imsi="{i}",dnn="{d}",ip="{ip}"}} 1' for (i, d), ip in sorted(sess.items())]
    out += ["# HELP netlabs5g_ue_wakeup_ms first echo of the last UE probe: includes paging + RRC set-up when the phone was idle",
            "# TYPE netlabs5g_ue_wakeup_ms gauge"]
    for imsi, (rtt, t, dnn, site, ms) in sorted(wake.items()):
        out.append(f'netlabs5g_ue_wakeup_ms{{imsi="{imsi}",msisdn="{ms}",site="{site}",dnn="{dnn}"}} {round(rtt, 1) if rtt is not None else "NaN"}')
    out += ["# HELP netlabs5g_upf_found UPF network namespaces found on this node", "# TYPE netlabs5g_upf_found gauge"]
    out += [f'netlabs5g_upf_found{{upf="{n}",pid="{u["pid"]}"}} 1' for n, u in upfs.items()]
    out += ["# TYPE netlabs5g_prober_smf_lines_total counter", f"netlabs5g_prober_smf_lines_total {stats['smf_lines']}",
            "# HELP netlabs5g_prober_ue_probes_enabled 1 = phones are probed", "# TYPE netlabs5g_prober_ue_probes_enabled gauge",
            f"netlabs5g_prober_ue_probes_enabled {int(UE_PROBES)}"]
    return "\n".join(out) + "\n" + paths.render()


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = render().encode() if self.path.startswith("/metrics") else b"netlabs5g UPF path prober: /metrics\n"
        self.send_response(200); self.send_header("Content-Type", "text/plain; version=0.0.4"); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass


if __name__ == "__main__":
    upfs.update(find_upfs())
    log("UPFs found:", {n: (u["pid"], [x[0] for x in u["nets"]]) for n, u in upfs.items()}, "UE probes:", UE_PROBES, "every", UE_INTERVAL, "s")
    for t in [follow_smf, path_cycle] + ([ue_cycle] if UE_PROBES else []):
        threading.Thread(target=t, daemon=True).start()
    http.server.ThreadingHTTPServer(("", PORT), H).serve_forever()

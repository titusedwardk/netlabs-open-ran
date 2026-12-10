#!/usr/bin/env python3
"""Manage gNB sites of the multi-site RAN (run on the admin machine: anything with `ssh <hub>` + sudo there).

  core/site-admin.py hub-setup                         one-time: prepare the core's WireGuard hub (idempotent)
  core/site-admin.py hub-shape [MBIT|off|status]       pace the hub's tunnel traffic to the sites (default 120 Mbit/s):
                                                       the hub's upstream drops bursts > ~10-30 KB, which throttled TCP
                                                       downloads at every site to ~30 Mbit/s per flow (2 Oct 2026)
  core/site-admin.py add <site> <wg-public-key> [--pci N] [--dl-mhz F] [--tac T] [--notes "..."]
  core/site-admin.py token <site>                      print the enrollment token again
  core/site-admin.py remove <site>                     revoke the site (tunnel peer removed, registry updated)
  core/site-admin.py list                              sites, addresses, cell identities
  core/site-admin.py sync                              push the registry to the cluster (monitoring targets, ops app)
  core/site-admin.py add-node <name> <wg-public-key>   reserve compute .100-.119, /32 only (no gNB identity)
  core/site-admin.py remove-node <name>
  core/site-admin.py add-client <name> <wg-public-key> [--admin]   a PC that can open Grafana + Ops through the tunnel
                                                       (viewer: only those two; --admin: full access like a site)
  core/site-admin.py remove-client <name>  |  client-config <name>

`add` allocates everything a new gNB needs to be unique in the network (tunnel address, gNB ID, NR cell identity,
PCI), registers the site's public key on the hub (live + persisted, other sites are not interrupted), records it
in sites/registry.json and prints an ENROLLMENT TOKEN. On the new machine:  sudo ran/site/bootstrap.sh enroll <token>
The token contains no secrets (addresses, identities and the hub's PUBLIC key) - it can be sent by chat/email.
Environment: NETLABS5G_HUB (ssh host of the tunnel node, default "control-plane").
"""
import argparse, base64, datetime, ipaddress, json, os, re, shlex, subprocess, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "hub"))
from topology import SITE_ALLOWED_IPS, selected_hub, validate, peer_plan, hubs, get_hub, site_hubs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REG = os.path.join(ROOT, "sites", "registry.json")
HUB_SCRIPT = os.path.join(ROOT, "core", "hub", "wg-hub.sh")
HUB = os.environ.get("NETLABS5G_HUB", "control-plane")

def load():
    with open(REG) as file: return json.load(file)
def save(r):
    json.dump(r, open(REG + ".tmp", "w"), indent=2); os.replace(REG + ".tmp", REG)
    print(f"registry updated: {os.path.relpath(REG, ROOT)}  (commit & push it: git -C {ROOT} commit -am 'site change' && git push)")
    sync_cluster()

def sync_cluster():
    """Push the registry to ConfigMap monitoring/netlabs5g-sites: Prometheus scrapes every site's exporter, the ops app lists them."""
    try:
        cm = subprocess.run([sys.executable, os.path.join(ROOT, "cloud", "monitoring", "sync-sites.py"), REG], capture_output=True, text=True, check=True).stdout
        r = subprocess.run(["ssh", HUB, "kubectl", "apply", "-f", "-"], input=cm, capture_output=True, text=True, timeout=60)
        print("monitoring: site list synced to the cluster" if r.returncode == 0 else f"monitoring: sync failed ({r.stderr.strip()[:120]}); run: core/site-admin.py sync")
    except Exception as ex:
        print(f"monitoring: sync skipped ({ex}); run: core/site-admin.py sync")

def hub(*args):
    """copy wg-hub.sh to the hub and run it with sudo on a real tty. Output is streamed live (so a sudo password
    prompt is visible and answerable) and also parsed for KEY=value result lines."""
    subprocess.run(["scp", "-q", HUB_SCRIPT, f"{HUB}:/tmp/netlabs5g-wg-hub.sh"], check=True)
    remote = "sudo bash /tmp/netlabs5g-wg-hub.sh " + " ".join(shlex.quote(a) for a in args) + "; rc=$?; rm -f /tmp/netlabs5g-wg-hub.sh; exit $rc"
    p = subprocess.Popen(["ssh", "-t", HUB, remote], stdout=subprocess.PIPE)
    buf = b""
    while True:
        chunk = os.read(p.stdout.fileno(), 4096)
        if not chunk: break
        sys.stdout.buffer.write(chunk); sys.stdout.flush(); buf += chunk
    if p.wait(): sys.exit(f"hub command failed ({p.returncode})")
    lines = buf.decode(errors="replace").replace("\r", "").splitlines()
    return dict(l.split("=", 1) for l in lines if re.match(r"^[A-Z_]+=", l))

def token_for(reg, s):
    c = reg["core"]; h = selected_hub(reg, s)
    core = s.get("core", "cloud")
    if core not in ("cloud", "campus"): raise ValueError("core must be cloud or campus")
    amf = c["amf_n2_ip"] if core == "cloud" else reg["campus_hub"]["amf_n2_ip"]
    env = {"SITE_NAME": s["name"], "WG_CLIENT_IP": s["wg_ip"], "WG_SERVER_IP": h["wg_server_ip"],
           "WG_SERVER_PUBKEY": h["wg_server_pubkey"], "WG_ENDPOINT": h["wg_endpoint"], "WG_ALLOWED_IPS": SITE_ALLOWED_IPS.replace(" ", ""),
           "HUB": site_hubs(reg,s)[0] if "primary_hub" in s else s.get("hub", "cloud"), "CORE": core, "AMF_N2_IP": amf, "MCC": c["mcc"], "MNC": c["mnc"], "SST": c["sst"], "SD": c["sd"],
           "RIC_IP": "10.10.0.247" if core == "cloud" else "10.201.0.247",
           "NETLABS5G_OPS": "http://10.10.0.245" if core == "cloud" else "http://10.201.0.245",
           "LOKI_URL": "http://10.10.0.246:3100" if core == "cloud" else "http://10.201.0.246:3100",
           "PROBE_CORE_LAN": "control-plane=10.10.0.11,worker=10.10.0.12" if core == "cloud" else "core1=10.200.0.100",
           "TAC": s["tac"], "GNB_ID": s["gnb_id"], "NR_CELLID": s["nr_cellid"], "PCI": s["pci"], "DL_MHZ": s["dl_mhz"]}
    return "NETLABS5G1:" + base64.urlsafe_b64encode("\n".join(f"{k}={v}" for k, v in env.items()).encode()).decode()


def print_site_commands(reg, station, change_hub=True):
    """Exact commands for the operator to run on the site after reviewing the hub plans."""
    h = selected_hub(reg, station)
    if not h['wg_server_pubkey']:
        sys.exit('selected hub public key missing; record it from the console first')
    print(f"# Run locally at {station['name']}; update its checkout to this revision first.")
    if change_hub and station["name"] in hubs(reg):
        print("# Cluster hub node: retain its separate site address; services use local kube-proxy OUTPUT.")
        print_site_commands(reg,station,False); return
    if change_hub and len(site_hubs(reg,station)) == 2:
        for name in site_hubs(reg,station):
            if not get_hub(reg,name).get("wg_server_pubkey"): sys.exit("record both hub public keys first")
        print("# Apply every hub plan first; preview the site change locally, then apply it.")
        print("sudo netlabs5g-site dual-hub "+shlex.quote(station["name"]))
        print("sudo netlabs5g-site dual-hub "+shlex.quote(station["name"])+" --apply")
    elif change_hub:
        if not h.get("tcp_fallback", {}).get("host_key"):
            sys.exit("selected hub SSH host public key missing; verify it at the console first")
        print('# Apply BOTH hub peer plans before these commands (keep a LAN/console session open).')
        print('sudo netlabs5g-site tunnel-tcp off')
        print('sudo netlabs5g-site enroll '+shlex.quote(token_for(reg, station)))
        print('sudo netlabs5g-site tunnel-tcp on')
    else:
        fields = ("CORE", "AMF_N2_IP", "RIC_IP", "NETLABS5G_OPS", "LOKI_URL", "PROBE_CORE_LAN")
        env = dict(line.split('=', 1) for line in base64.urlsafe_b64decode(token_for(reg, station).split(':', 1)[1]).decode().splitlines())
        expression = '/^\\('+'\\|'.join(fields)+'\\)=/d'
        print('sudo sed -i '+shlex.quote(expression)+' /etc/netlabs5g/site.env')
        print("printf '%s\\n' "+' '.join(shlex.quote(k+'='+env[k]) for k in fields)+' | sudo tee -a /etc/netlabs5g/site.env >/dev/null')
    print('sudo ran/site/render-gnb-conf.sh /etc/netlabs5g/site.env /etc/netlabs5g/gnb.conf')
    print('sudo netlabs5g-site upgrade')
    print('sudo netlabs5g-site status')


NODE_LO, NODE_HI = 100, 119

def candidate_ips(reg, kind):
    """Disjoint pools even when the registry is incomplete; the hub checks its live peers too."""
    taken = {reg["core"]["wg_server_ip"]} | {x["wg_ip"] for key in ("sites", "clients", "nodes") for x in reg.get(key, [])}
    lo, hi = (NODE_LO, NODE_HI) if kind == "node" else (2, 99)
    taken.update(h["wg_server_ip"] for h in hubs(reg).values())
    return [f"10.200.0.{n}" for n in range(lo, hi + 1) if f"10.200.0.{n}" not in taken]


def client_config(reg, cl):
    c = reg["core"]; allowed = c["site_allowed_ips"] if cl["access"] == "admin" else "10.10.0.244/32, 10.10.0.245/32"
    return (f"[Interface]\n# PrivateKey = <keep the key your WireGuard app generated>\nAddress = {cl['wg_ip']}/32\n\n"
            f"[Peer]\n# netLabs!UG-5G core (hub)\nPublicKey = {c['wg_server_pubkey']}\nEndpoint = {c['wg_endpoint']}\n"
            f"AllowedIPs = {allowed}\nPersistentKeepalive = 25\n")

def client_instructions(reg, cl):
    return (f"\n=== WireGuard settings for '{cl['name']}' ({cl['access']}) ===\n" + client_config(reg, cl) +
            "\nWindows / macOS / Android / iOS (WireGuard app): open the tunnel you created with 'Add empty tunnel',\n"
            "keep its PrivateKey line, paste everything above below it (without the '# PrivateKey' line), save, Activate.\n"
            "Linux: put the PrivateKey from step 1 into the [Interface] section, save as /etc/wireguard/netlabs5g-view.conf,\n"
            "then: sudo systemctl enable --now wg-quick@netlabs5g-view\n"
            "Then open  http://10.10.0.244:3000  (Grafana)  and  http://10.10.0.245  (Ops).\n")

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("hub-setup"); sub.add_parser("list"); sub.add_parser("sync")
    switch = sub.add_parser("set-site", help="offline registry change; print site commands, never run them")
    switch.add_argument("site"); switch.add_argument("--hub", help="legacy alias for --primary-hub")
    switch.add_argument("--primary-hub"); switch.add_argument("--secondary-hub", help="hub name or none")
    switch.add_argument("--apply", action="store_true", help="persist offline change after reviewing preview")
    switch.add_argument("--core", choices=["cloud", "campus"])
    commands = sub.add_parser("commands"); commands.add_argument("site")
    plan = sub.add_parser("hub-plan"); plan.add_argument("hub", help="hub name or all")
    sub.add_parser("validate")
    hs = sub.add_parser("hub-shape"); hs.add_argument("rate", nargs="?", default="120")
    an = sub.add_parser("add-node"); an.add_argument("name"); an.add_argument("pubkey")
    an.add_argument("--notes", default="")
    rn = sub.add_parser("remove-node"); rn.add_argument("name")
    ac = sub.add_parser("add-client"); ac.add_argument("name"); ac.add_argument("pubkey")
    ac.add_argument("--admin", action="store_true", help="full access like a site (default: viewer = Grafana + Ops only)")
    ac.add_argument("--notes", default="")
    rc = sub.add_parser("remove-client"); rc.add_argument("name")
    cc = sub.add_parser("client-config"); cc.add_argument("name")
    a = sub.add_parser("add"); a.add_argument("site"); a.add_argument("pubkey")
    a.add_argument("--offline", action="store_true", help="register locally; reconcile both hubs separately")
    a.add_argument("--pci", type=int); a.add_argument("--dl-mhz", type=float); a.add_argument("--tac", type=int); a.add_argument("--notes", default="")
    t = sub.add_parser("token"); t.add_argument("site")
    r_ = sub.add_parser("remove"); r_.add_argument("site"); r_.add_argument("--offline", action="store_true")
    o = ap.parse_args(); reg = load(); sites = reg["sites"]; byname = {s["name"]: s for s in sites}

    if reg.get('campus_hub', {}).get('wg_server_pubkey') and o.cmd in ('add', 'remove', 'add-node', 'remove-node', 'add-client', 'remove-client', 'hub-setup') and not getattr(o, 'offline', False):
        sys.exit('Two hubs active: use add/remove --offline (or edit public registry), validate, then reconcile BOTH hubs; incremental cloud-only updates would violate site ownership')
    if o.cmd in ("validate", "hub-plan", "set-site", "commands"):
        validate(reg)
        if o.cmd == "validate":
            for name in hubs(reg): peer_plan(reg, name)
            print("registry and all enabled hub site /32 ownership plans valid"); return
        if o.cmd == "hub-plan":
            plan_data = {name: peer_plan(reg, name) for name in hubs(reg)} if o.hub == "all" else peer_plan(reg, o.hub)
            print(json.dumps(plan_data, indent=2)); return
        station = byname.get(o.site) or sys.exit("unknown site")
        change_hub = o.cmd == "commands" or any(getattr(o,k,None) for k in ("hub","primary_hub","secondary_hub"))
        if o.cmd == "set-site":
            if o.hub and o.primary_hub: sys.exit("choose --hub or --primary-hub")
            if o.hub: station["hub"] = o.hub; station.pop("primary_hub",None)
            if o.primary_hub: station["primary_hub"] = o.primary_hub
            if o.secondary_hub:
                if o.secondary_hub == "none": station.pop("secondary_hub",None)
                else: station["secondary_hub"] = o.secondary_hub
            if station.get("secondary_hub") and not reg.get("distributed_hubs"):
                sys.exit("enable distributed_hubs before assigning a secondary")
            if o.core: station["core"] = o.core
            if not selected_hub(reg, station)["wg_server_pubkey"]:
                sys.exit("selected hub public key missing; registry unchanged")
            if change_hub and not selected_hub(reg, station).get("tcp_fallback", {}).get("host_key"):
                sys.exit("selected hub SSH host public key missing; registry unchanged")
            if change_hub:
                for name in site_hubs(reg,station):
                    if not get_hub(reg,name).get("wg_server_pubkey"):
                        sys.exit("record both hub public keys first; registry unchanged")
            validate(reg)
            for name in hubs(reg): peer_plan(reg, name)
            print(json.dumps(station,indent=2))
            if o.apply:
                # Explicitly offline: do not call save(), which syncs via SSH.
                with open(REG + ".tmp", "w") as file: json.dump(reg,file,indent=2)
                os.replace(REG + ".tmp", REG)
            else: print("# Preview only; repeat with --apply to persist locally.")
        print_site_commands(reg, station, change_hub); return
    if o.cmd == "hub-shape":
        hub("shape", o.rate); return
    if o.cmd == "hub-setup":
        res = hub("setup")
        if not res.get("SERVER_PUBKEY"): sys.exit("hub did not report its public key")
        reg["core"]["wg_server_pubkey"] = res["SERVER_PUBKEY"]; save(reg); return
    nodes = reg.setdefault("nodes", [])
    if o.cmd == "add-node":
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,23}", o.name): sys.exit("invalid node name")
        if not re.fullmatch(r"[A-Za-z0-9+/]{42}[AEIMQUYcgkosw048]=", o.pubkey): sys.exit("invalid WireGuard public key")
        existing = next((n for n in nodes if n["name"] == o.name), None)
        if existing:
            if existing["pubkey"] != o.pubkey: sys.exit("node name already has another key")
            candidates = [existing["wg_ip"]]
        else:
            if any(x["name"] == o.name or x.get("pubkey") == o.pubkey for key in ("sites", "clients", "nodes") for x in reg.get(key, [])):
                sys.exit("name or key already registered")
            candidates = candidate_ips(reg, "node")
        if not candidates: sys.exit("no free node address")
        res = hub("add-node", o.name, o.pubkey, *candidates)
        ip = res.get("ASSIGNED_IP") or res.get("PEER_EXISTS", "").split("/")[0]
        if ip not in candidates: sys.exit("hub address conflicts with registry; reconcile before proceeding")
        reg["core"]["wg_server_pubkey"] = res.get("SERVER_PUBKEY", reg["core"]["wg_server_pubkey"])
        if not existing:
            nodes.append({"name": o.name, "wg_ip": ip, "pubkey": o.pubkey,
                          "added": datetime.date.today().isoformat(), "notes": o.notes})
        save(reg)
        print(f"Node {o.name}: {ip}/24; hub public key: {reg['core']['wg_server_pubkey']}")
        return
    if o.cmd == "remove-node":
        node = next((n for n in nodes if n["name"] == o.name), None)
        if not node: sys.exit("unknown node")
        hub("remove-node", node["pubkey"])
        reg["nodes"] = [n for n in nodes if n["name"] != o.name]; save(reg); return
    clients = reg.setdefault("clients", []); cbyname = {c["name"]: c for c in clients}
    if o.cmd == "add-client":
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,23}", o.name): sys.exit("client name: 2-24 chars, lowercase letters, digits, '-'")
        if o.name in cbyname or o.name in byname or any(n["name"] == o.name for n in nodes): sys.exit(f"{o.name} already exists")
        if any(x.get("pubkey") == o.pubkey for x in sites + clients + nodes): sys.exit("this public key is already registered")
        c = reg["core"]; lo, hi = c["admin_client_range" if o.admin else "client_range"].split("-")
        taken = {c["wg_server_ip"]} | {x["wg_ip"] for x in sites + clients + nodes}
        cand = [str(ipaddress.ip_address(n)) for n in range(int(ipaddress.ip_address(lo)), int(ipaddress.ip_address(hi)) + 1)]
        cand = [x for x in cand if x not in taken][:20]
        if not cand: sys.exit("no free client address")
        res = hub("add-client", "client-" + o.name, o.pubkey, *cand)
        c["wg_server_pubkey"] = res.get("SERVER_PUBKEY", c["wg_server_pubkey"])
        ip = res.get("ASSIGNED_IP") or res.get("PEER_EXISTS", "").split("/")[0]
        if not ip: sys.exit("hub did not return an address")
        cl = {"name": o.name, "wg_ip": ip, "access": "admin" if o.admin else "viewer", "pubkey": o.pubkey,
              "added": datetime.date.today().isoformat(), "notes": o.notes}
        clients.append(cl); save(reg); print(client_instructions(reg, cl)); return
    if o.cmd == "remove-client":
        cl = cbyname.get(o.name) or sys.exit(f"no client {o.name}")
        hub("remove", cl["pubkey"]); reg["clients"] = [x for x in clients if x["name"] != o.name]; save(reg); return
    if o.cmd == "client-config":
        cl = cbyname.get(o.name) or sys.exit(f"no client {o.name}")
        print(client_instructions(reg, cl)); return
    if o.cmd == "sync":
        sync_cluster(); return
    if o.cmd == "list":
        for node in nodes: print("compute node:", node["name"], node["wg_ip"])
        print(f"{'site':16} {'tunnel IP':12} {'primary/secondary hubs':30} {'core':6} {'gNB ID':7} {'NR cell ID':>11} {'PCI':>4} {'TAC':>4} {'DL MHz':>8}  notes")
        for s in sites:
            print(f"{s['name']:16} {s['wg_ip']:12} {'/'.join(site_hubs(reg,s)):30} {s.get('core','cloud'):6} {s['gnb_id']:7} {s['nr_cellid']:>11} {s['pci']:>4} {s['tac']:>4} {s['dl_mhz']:>8}  {s.get('notes','')[:50]}")
        if reg.get("clients"):
            print(f"\n{'client':16} {'tunnel IP':12} {'access':7}  added       notes")
            for c in reg["clients"]:
                print(f"{c['name']:16} {c['wg_ip']:12} {c['access']:7}  {c['added']}  {c.get('notes','')[:50]}")
        return
    if o.cmd == "token":
        if not selected_hub(reg, byname[o.site])["wg_server_pubkey"]: sys.exit("hub public key unknown - run: core/site-admin.py hub-setup")
        print(token_for(reg, byname[o.site])); return
    if o.cmd == "remove":
        s = byname.get(o.site) or sys.exit(f"no site {o.site}")
        if not s.get("pubkey"): sys.exit(f"{o.site} has no recorded public key (configured by hand) - remove it on the hub manually")
        if o.offline:
            reg['sites'] = [x for x in sites if x['name'] != o.site]
            validate(reg)
            json.dump(reg, open(REG+'.tmp','w'), indent=2); os.replace(REG+'.tmp',REG)
            print('Registry updated offline. Remove the revoked public key explicitly on BOTH hubs, then reconcile both plans.'); return
        hub("remove", s["pubkey"]); reg["sites"] = [x for x in sites if x["name"] != o.site]; save(reg); return

    # ---- add
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,23}", o.site): sys.exit("site name: 2-24 chars, lowercase letters, digits, '-'")
    if o.site in byname or o.site in cbyname or any(n["name"] == o.site for n in nodes): sys.exit(f"site {o.site} already exists (use token/remove)")
    if any(s.get("pubkey") == o.pubkey for s in sites + clients + nodes): sys.exit("this public key is already registered")
    c = reg["core"]
    candidates = candidate_ips(reg, "site")
    if not candidates: sys.exit("no free site address (.2-.99)")
    gnb_id = max((int(s["gnb_id"], 16) for s in sites), default=0) + 1
    pci = o.pci if o.pci is not None else next(p for p in range(1008) if p not in {s["pci"] for s in sites})
    if pci in {s["pci"] for s in sites}: print(f"warning: PCI {pci} already used by another site (fine only if their coverage never overlaps)")
    if o.offline:
        if not re.fullmatch(r"[A-Za-z0-9+/]{42}[AEIMQUYcgkosw048]=", o.pubkey): sys.exit('invalid WireGuard public key')
        res = {'ASSIGNED_IP': candidates[0]}
    else:
        res = hub("add", o.site, o.pubkey, *candidates)
    c["wg_server_pubkey"] = res.get("SERVER_PUBKEY", c["wg_server_pubkey"])
    ip = res.get("ASSIGNED_IP") or res.get("PEER_EXISTS", "").split("/")[0]
    if not ip: sys.exit("hub did not return an address")
    # OAI sends a 28-bit gNB ID, so the 36-bit NR cell identity is gNB ID (28 bits) + local cell ID (8 bits)
    s = {"name": o.site, "wg_ip": ip, "gnb_id": hex(gnb_id), "nr_cellid": (gnb_id << 8) | 1, "pci": pci,
         "tac": o.tac or c["default_tac"], "dl_mhz": o.dl_mhz or c["default_dl_mhz"], "wg_interface": "netlabs5g",
         "pubkey": o.pubkey, "added": datetime.date.today().isoformat(), "notes": o.notes}
    sites.append(s)
    if o.offline:
        validate(reg)
        for name in hubs(reg): peer_plan(reg, name)
        json.dump(reg, open(REG+'.tmp','w'), indent=2); os.replace(REG+'.tmp',REG)
        print('Registry updated offline; reconcile each enabled hub plan before enrolling the site.')
    else: save(reg)
    if s["tac"] != c["default_tac"]:
        print(f"NOTE: TAC {s['tac']} is new - add it to amf.taiList in cloud/open5gs values (PLMN {c['mcc']}/{c['mnc']}) and apply")
    print("\n=== ENROLLMENT TOKEN for", o.site, "===\n" + token_for(reg, s))
    print(f"\nOn the new machine:  sudo ran/site/bootstrap.sh enroll '<token above>'")

if __name__ == "__main__":
    main()

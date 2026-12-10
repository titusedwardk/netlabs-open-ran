#!/usr/bin/env python3
"""netLabs!UG-5G Ops: subscriber management and a network summary for the netLabs!UG-5G network (namespace monitoring).

  /                      overview: subscribers, IMS subscribers, sites, links to Grafana
  /subscribers           list (IMSI, MSISDN, slice, DNNs, IMS profile) — never shows K/OPc
  /subscribers/new       create a subscriber in Open5GS (MongoDB) and, optionally, in the IMS HSS (PyHSS), with the
                         same documents as cloud/subscribers/provision.py: DNN internet (5QI 9) + ims (5QI 5) with the
                         two N5 PCC rules (5QI 1 voice, 5QI 2 video). K/OPc typed in, or generated and shown ONCE.
  /subscribers/<imsi>    details; delete (from both databases)
  /sites                 gNB sites from the registry (ConfigMap netlabs5g-sites)
  /messages              SMS service (cloud/sms): per-cell welcome SMS and cell-broadcast texts, broadcasts, groups,
                         contact names, message and welcome logs (MongoDB database netlabs_messaging)
  /api/pws/<site>        read-only JSON for the site's gNB: that cell's broadcast text (public by nature; no login)
  /api/probe-targets     read-only JSON: current core pod addresses (UPF, AMF, SMF, SMSC, IMS) for the sites' and the hub's
                         path probes (from Prometheus kube_pod_info; no login: reachable through the tunnel only)
  /messages/ai           netlabsAI roles (admin / user numbers, permissions, daily limits; read by cloud/ai/agent/policy.py)
  /api/alertmanager      Alertmanager webhook (Bearer ALERT_TOKEN): stores the alert history and sends an SMS to the
                         alert recipients set on /messages (SMSC job target "lines:...")
  /metrics               Prometheus: netlabs5g_subscribers_total, netlabs5g_ims_subscribers_total,
                         netlabs5g_subscriber_info{imsi,msisdn,name} (for dashboards; never keys)

HTTP basic auth (OPS_USER / OPS_PASSWORD from Secret netlabs5g-ops-auth) on every page except /metrics and /healthz;
state-changing requests must come from the app's own pages (Origin/Referer check). Standard library + pymongo.
"""
import base64, datetime, hmac, html, json, os, re, secrets, time, urllib.error, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from bson.int64 import Int64
from pymongo import MongoClient

MONGO_URI = os.environ.get("MONGO_URI", "mongodb://open5gs-mongodb.open5gs.svc:27017/open5gs")
PYHSS = os.environ.get("PYHSS_URL", "http://ims-pyhss.ims.svc:8080").rstrip("/")
GRAFANA = os.environ.get("GRAFANA_URL", "http://10.10.0.244:3000")
USER, PASSWORD = os.environ.get("OPS_USER", "admin"), os.environ.get("OPS_PASSWORD", "")
REG = os.environ.get("REGISTRY", "/sites/registry.json")
IMS_DOMAIN = os.environ.get("IMS_DOMAIN", "ims.mnc001.mcc001.3gppnetwork.org")
PROM = os.environ.get("PROMETHEUS_URL", "http://prometheus.monitoring.svc:9090").rstrip("/")
ALERT_TOKEN = os.environ.get("ALERT_TOKEN", "")
SCSCF = f"scscf.{IMS_DOMAIN}"
_mc = MongoClient(MONGO_URI, serverSelectionTimeoutMS=4000)
db = _mc["open5gs"]
mdb = _mc["netlabs_messaging"]          # shared with the SMSC (cloud/sms/smsc.py)

# ---------------------------------------------------------------- Open5GS documents (as provision.py)
AMBR = {"downlink": {"value": 1000000000, "unit": 0}, "uplink": {"value": 1000000000, "unit": 0}}
def session(name, qi, prio, pcc):
    return {"name": name, "type": 3, "qos": {"index": qi, "arp": {"priority_level": prio, "pre_emption_capability": 1,
            "pre_emption_vulnerability": 2}}, "ambr": AMBR, "pcc_rule": pcc}
def pcc(qi, prio, cap, vul, gbr, mbr):
    return {"qos": {"index": qi, "arp": {"priority_level": prio, "pre_emption_capability": cap, "pre_emption_vulnerability": vul},
            "mbr": {"downlink": {"value": mbr, "unit": 1}, "uplink": {"value": mbr, "unit": 1}},
            "gbr": {"downlink": {"value": gbr, "unit": 1}, "uplink": {"value": gbr, "unit": 1}}}, "flow": []}
def subscriber_doc(imsi, msisdn, k, opc, amf, sst, sd, ims):
    sessions = [session("internet", 9, 8, [])]
    if ims:
        sessions.append(session("ims", 5, 1, [pcc(1, 2, 2, 1, 128, 128), pcc(2, 4, 2, 2, 1024, 2048)]))
    return {"schema_version": 1, "imsi": imsi, "msisdn": [msisdn] if msisdn else [], "mme_host": [], "mm_realm": [],
            "purge_flag": [], "slice": [{"sst": sst, "sd": sd, "default_indicator": True, "session": sessions}],
            "security": {"k": k, "opc": opc, "op": None, "amf": amf, "sqn": Int64(0)}, "ambr": AMBR,
            "access_restriction_data": 32, "network_access_mode": 0, "subscriber_status": 0,
            "operator_determined_barring": 0, "subscribed_rau_tau_timer": 12, "__v": 0}

# ---------------------------------------------------------------- PyHSS (as cloud/ims/provision-pyhss.py)
def hss(method, path, body=None):
    req = urllib.request.Request(PYHSS + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            t = r.read().decode(); return r.status, (json.loads(t) if t.strip() else None)
    except urllib.error.HTTPError as e:
        t = e.read().decode(errors="replace")
        try: return e.code, json.loads(t)
        except Exception: return e.code, t
    except Exception as e:
        return 0, str(e)
def hss_apn(name):
    code, apns = hss("GET", "/apn/list")
    for a in apns if isinstance(apns, list) else []:
        if a.get("apn") == name: return a["apn_id"]
    code, a = hss("PUT", "/apn/", {"apn": name, "apn_ambr_dl": 0, "apn_ambr_ul": 0})
    if code != 200: raise RuntimeError(f"PyHSS APN {name}: HTTP {code}")
    return a["apn_id"]
def hss_ims_list():
    code, d = hss("GET", "/ims_subscriber/list?page=0&page_size=1000")
    return {x["imsi"]: x for x in d} if code == 200 and isinstance(d, list) else None
def hss_provision(imsi, msisdn, k, opc, amf):
    notes = []; internet, ims = hss_apn("internet"), hss_apn("ims")
    code, auc = hss("GET", f"/auc/imsi/{imsi}")
    if not (code == 200 and isinstance(auc, dict) and auc.get("auc_id")):
        code, auc = hss("PUT", "/auc/", {"ki": k, "opc": opc, "amf": amf, "sqn": 0, "imsi": imsi})
        if code != 200: raise RuntimeError(f"PyHSS AUC: HTTP {code}")
        notes.append("HSS AUC created")
    code, sub = hss("GET", f"/subscriber/imsi/{imsi}")
    if not (code == 200 and isinstance(sub, dict) and sub.get("subscriber_id")):
        code, sub = hss("PUT", "/subscriber/", {"imsi": imsi, "enabled": True, "auc_id": auc["auc_id"], "default_apn": internet,
                                              "apn_list": f"{internet},{ims}", "msisdn": msisdn, "ue_ambr_dl": 0, "ue_ambr_ul": 0})
        if code != 200: raise RuntimeError(f"PyHSS SUBSCRIBER: HTTP {code}")
        notes.append("HSS subscriber created")
    code, isub = hss("GET", f"/ims_subscriber/ims_subscriber_imsi/{imsi}")
    if not (code == 200 and isinstance(isub, dict) and isub.get("ims_subscriber_id")):
        code, isub = hss("PUT", "/ims_subscriber/", {"imsi": imsi, "msisdn": msisdn, "msisdn_list": f"[{msisdn}]",
                     "sh_profile": "string", "ifc_path": "default_ifc.xml", "scscf_peer": SCSCF,
                     "scscf": f"sip:{SCSCF}:6060", "scscf_realm": IMS_DOMAIN})
        if code != 200: raise RuntimeError(f"PyHSS IMS_SUBSCRIBER: HTTP {code}")
        notes.append("IMS profile created")
    return notes
def hss_delete(imsi):
    notes = []
    for path, key, kind in ((f"/ims_subscriber/ims_subscriber_imsi/{imsi}", "ims_subscriber_id", "ims_subscriber"),
                            (f"/subscriber/imsi/{imsi}", "subscriber_id", "subscriber"), (f"/auc/imsi/{imsi}", "auc_id", "auc")):
        code, obj = hss("GET", path)
        if code == 200 and isinstance(obj, dict) and obj.get(key):
            c, _ = hss("DELETE", f"/{kind}/{obj[key]}"); notes.append(f"HSS {kind} deleted" if c == 200 else f"HSS {kind}: HTTP {c}")
    return notes

# ---------------------------------------------------------------- pages
CSS = """body{font-family:"Noto Sans","DejaVu Sans",Arial,sans-serif;margin:0;color:#1f2a33;background:#f6f8f9}
header{background:#0f6e6e;color:#fff;padding:10px 20px;display:flex;gap:22px;align-items:baseline;flex-wrap:wrap}
header b{font-size:17px}header a{color:#fff;text-decoration:none;opacity:.9}main{padding:16px 20px;max-width:1100px}
table{border-collapse:collapse;width:100%;background:#fff;font-size:13px}th{background:#eef4f4;text-align:left;padding:6px 8px;border-bottom:1.5px solid #0f6e6e}
td{padding:5px 8px;border-bottom:1px solid #d9dee2}code{background:#f0f2f3;padding:0 3px}
.kpis{display:flex;gap:12px;flex-wrap:wrap;margin:6px 0 16px}.kpi{background:#fff;border-top:3px solid #0f6e6e;padding:8px 14px;min-width:150px}
.kpi .v{font-size:24px;font-weight:700;color:#0f6e6e}.kpi .l{font-size:12px;color:#6b7780}
form.card,.card{background:#fff;padding:14px 16px;border:1px solid #d9dee2;margin-bottom:14px}label{display:block;margin:8px 0 2px;font-size:13px;font-weight:600}
input[type=text]{width:360px;max-width:100%;padding:5px;font-family:monospace}textarea{width:100%;max-width:760px;height:62px;padding:5px;font-family:inherit;font-size:13px}
select{padding:4px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}@media(max-width:820px){.grid{grid-template-columns:1fr}}button{background:#0f6e6e;color:#fff;border:0;padding:7px 14px;margin-top:10px;cursor:pointer}
button.danger{background:#c8641e}.warn{border-left:4px solid #c8641e;background:#fbf3ec;padding:8px 12px;margin:10px 0}
.ok{border-left:4px solid #0f6e6e;background:#eef4f4;padding:8px 12px;margin:10px 0}.muted{color:#6b7780;font-size:12px}"""
def page(title, body):
    return f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} · netLabs!UG-5G Ops</title><style>{CSS}</style></head><body>
<header><b>netLabs!UG-5G</b> <span style='opacity:.8'>Ops</span><a href="/">Overview</a><a href="/subscribers">Subscribers</a><a href="/subscribers/new">New subscriber</a>
<a href="/sites">Sites</a><a href="/messages">Messages</a><a href="{GRAFANA}" target="_blank">Grafana ↗</a></header><main>{body}</main></body></html>"""
e = lambda s: html.escape(str(s))
def registry():
    try: return json.load(open(REG))
    except Exception: return {"sites": []}

def overview():
    try: n5g = db.subscribers.count_documents({})
    except Exception as ex: n5g = f"error: {ex}"
    ims = hss_ims_list(); sites = registry().get("sites", [])
    return page("Overview", f"""<h2>Network</h2><div class="kpis">
<div class="kpi"><div class="v">{e(n5g)}</div><div class="l">subscribers (Open5GS)</div></div>
<div class="kpi"><div class="v">{len(ims) if ims is not None else '?'}</div><div class="l">IMS profiles (PyHSS)</div></div>
<div class="kpi"><div class="v">{len(sites)}</div><div class="l">registered gNB sites</div></div></div>
<p>Live state (active cells, registered UEs, traffic, backhaul per site, radio per cell) is in <a href="{GRAFANA}" target="_blank">Grafana</a>.
Subscriber changes take effect at the next registration of the phone (airplane-mode toggle).</p>""")

def list_subs():
    ims = hss_ims_list() or {}
    rows = []
    for d in db.subscribers.find({}, {"security": 0}).sort("imsi", 1):
        sl = (d.get("slice") or [{}])[0]; dnns = ", ".join(s.get("name", "") for s in sl.get("session", []))
        rows.append(f"<tr><td><a href='/subscribers/{e(d['imsi'])}'><code>{e(d['imsi'])}</code></a></td><td>{e(', '.join(d.get('msisdn') or []))}</td>"
                    f"<td>{e(sl.get('sst',''))} / {e(sl.get('sd',''))}</td><td>{e(dnns)}</td><td>{'yes' if d['imsi'] in ims else '—'}</td></tr>")
    return page("Subscribers", f"<h2>Subscribers ({len(rows)})</h2><p><a href='/subscribers/new'>+ New subscriber</a></p>"
                "<table><tr><th>IMSI</th><th>MSISDN</th><th>SST / SD</th><th>DNNs</th><th>IMS profile</th></tr>" + "".join(rows) + "</table>")

def sub_detail(imsi, msg=""):
    d = db.subscribers.find_one({"imsi": imsi}, {"security.k": 0, "security.opc": 0, "security.op": 0})
    if not d: return None
    code, isub = hss("GET", f"/ims_subscriber/ims_subscriber_imsi/{imsi}")
    sl = (d.get("slice") or [{}])[0]
    sess = "".join(f"<tr><td>{e(s['name'])}</td><td>5QI {e(s['qos']['index'])}, ARP {e(s['qos']['arp']['priority_level'])}</td>"
                   f"<td>{e(', '.join('5QI %s' % r['qos']['index'] for r in s.get('pcc_rule', [])) or '—')}</td></tr>" for s in sl.get("session", []))
    imsline = (f"IMS profile: MSISDN {e(isub.get('msisdn'))}, S-CSCF {e(isub.get('scscf'))}" if code == 200 and isinstance(isub, dict)
               else "No IMS profile (no VoNR/ViNR).")
    return page(imsi, f"""{msg}<h2>Subscriber <code>{e(imsi)}</code></h2><div class="card">
<p>MSISDN: <b>{e(', '.join(d.get('msisdn') or []) or '—')}</b> · slice SST {e(sl.get('sst'))} / SD {e(sl.get('sd'))} ·
AMF field {e(d.get('security', {}).get('amf'))} · keys are stored but never shown here.</p>
<table><tr><th>DNN</th><th>Default QoS</th><th>PCC rules (N5)</th></tr>{sess}</table><p>{imsline}</p></div>
<form class="card" method="post" action="/subscribers/{e(imsi)}/delete" onsubmit="return confirm('Delete {e(imsi)} from Open5GS and the IMS HSS?')">
<p>Deleting removes the subscriber from Open5GS and its AUC / subscriber / IMS entries from PyHSS. A phone with this SIM can
no longer register.</p><button class="danger">Delete subscriber</button></form>""")

def new_form(err="", v=None):
    v = v or {}
    g = lambda k, d="": e(v.get(k, d))
    return page("New subscriber", f"""<h2>New subscriber</h2>{f'<div class="warn">{e(err)}</div>' if err else ''}
<form class="card" method="post" action="/subscribers" autocomplete="off">
<label>IMSI (15 digits; the network is PLMN 001/01, so normally 00101…)</label><input type="text" name="imsi" value="{g('imsi')}" required pattern="[0-9]{{15}}">
<label>MSISDN (the number to dial, e.g. 100191)</label><input type="text" name="msisdn" value="{g('msisdn')}" pattern="[0-9]{{3,15}}">
<label>K (32 hex; empty = generate)</label><input type="text" name="k" value="{g('k')}" pattern="[0-9a-fA-F]{{32}}">
<label>OPc (32 hex; empty = generate)</label><input type="text" name="opc" value="{g('opc')}" pattern="[0-9a-fA-F]{{32}}">
<label>AMF field (4 hex)</label><input type="text" name="amf" value="{g('amf', '8000')}" pattern="[0-9a-fA-F]{{4}}">
<label>Slice SST / SD</label><input type="text" name="sst" value="{g('sst', '1')}" style="width:60px"> <input type="text" name="sd" value="{g('sd', '000001')}" style="width:100px">
<label><input type="checkbox" name="ims" value="1" {'checked' if v.get('ims', '1') else ''}> IMS profile (VoNR / ViNR; needs an MSISDN)</label>
<button>Create</button><p class="muted">Keys you type must match the SIM. Generated keys are shown once, to program a writable
SIM (<code>sim/program-test-plmn.py</code>); they are never displayed again.</p></form>""")

def create(f):
    v = {k: (f.get(k, [""])[0]).strip() for k in ("imsi", "msisdn", "k", "opc", "amf", "sst", "sd", "ims")}
    if not re.fullmatch(r"\d{15}", v["imsi"]): return new_form("IMSI must be 15 digits", v)
    if v["msisdn"] and not re.fullmatch(r"\d{3,15}", v["msisdn"]): return new_form("MSISDN must be 3-15 digits", v)
    if v["ims"] and not v["msisdn"]: return new_form("An IMS profile needs an MSISDN", v)
    gen = []
    for key in ("k", "opc"):
        if not v[key]: v[key] = secrets.token_hex(16); gen.append(key)
        if not re.fullmatch(r"[0-9a-fA-F]{32}", v[key]): return new_form(f"{key.upper()} must be 32 hex digits", v)
    if not re.fullmatch(r"[0-9a-fA-F]{4}", v["amf"] or ""): return new_form("AMF field must be 4 hex digits", v)
    if not re.fullmatch(r"\d{1,3}", v["sst"]) or not re.fullmatch(r"[0-9a-fA-F]{6}", v["sd"]): return new_form("SST 1-3 digits, SD 6 hex digits", v)
    if db.subscribers.find_one({"imsi": v["imsi"]}, {"_id": 1}): return new_form(f"{v['imsi']} already exists — delete it first to replace it", v)
    k, opc = v["k"].lower(), v["opc"].lower()
    db.subscribers.insert_one(subscriber_doc(v["imsi"], v["msisdn"], k, opc, v["amf"].lower(), int(v["sst"]), v["sd"].lower(), bool(v["ims"])))
    notes = ["Open5GS subscriber created"]
    if v["ims"]:
        try: notes += hss_provision(v["imsi"], v["msisdn"], k, opc, v["amf"].lower())
        except Exception as ex: notes.append(f"IMS provisioning FAILED: {ex} — the 5GC subscriber exists; retry by deleting and re-creating")
    keys = ""
    if gen:
        keys = (f"<div class='warn'><b>Generated keys — copy them now, they will not be shown again.</b><br>"
                + "".join(f"{x.upper()}: <code>{e(v[x].lower())}</code><br>" for x in ("k", "opc")) + "Program them into the SIM with "
                "<code>sim/program-test-plmn.py</code> (with the ADM key of that card).</div>")
    return sub_detail(v["imsi"], f"<div class='ok'>{e('; '.join(notes))}.</div>{keys}")

def delete(imsi):
    r = db.subscribers.delete_one({"imsi": imsi}); notes = [f"Open5GS: {r.deleted_count} deleted"] + hss_delete(imsi)
    return page("Deleted", f"<div class='ok'>{e(imsi)}: {e('; '.join(notes))}.</div><p><a href='/subscribers'>Back to subscribers</a></p>")

def sites_page():
    r = registry(); rows = "".join(
        f"<tr><td><b>{e(s['name'])}</b></td><td><code>{e(s['wg_ip'])}</code></td><td>{e(s['gnb_id'])}</td><td>{e(s['nr_cellid'])}</td>"
        f"<td>{e(s['pci'])}</td><td>{e(s['tac'])}</td><td>{e(s['dl_mhz'])}</td><td class='muted'>{e(s.get('notes',''))[:60]}</td></tr>" for s in r.get("sites", []))
    return page("Sites", f"""<h2>gNB sites ({len(r.get('sites', []))})</h2><table><tr><th>Site</th><th>Tunnel IP</th><th>gNB ID</th><th>NR cell ID</th>
<th>PCI</th><th>TAC</th><th>DL MHz</th><th>Notes</th></tr>{rows}</table><p class="muted">Add or remove sites with
<code>core/site-admin.py</code> on the admin laptop; this list is the registry synced to the cluster. Live status per site:
<a href="{GRAFANA}/d/netlabs5g-sites" target="_blank">Grafana → Cells and backhaul</a>.</p>""")

# ---------------------------------------------------------------- messaging (SMS service, cell broadcast)
EAT = datetime.timezone.utc
MSG_DEFAULTS = {"sender_name": "netLabsUG",
                "welcome_text": "Welcome to the netLabs!UG 5G RAN testbed. You are currently connected to the {cell} base station cell. "
                                "Enjoy our fast internet!",
                "cb_text": "netLabs!UG 5G testbed: this lab has a private 5G network ({cell}). Ask the lab team for a test SIM."}
CB_CATEGORIES = [(4381, "Exercise (recommended: shown when the phone's test/exercise alerts are on)"),
                 (4380, "Required monthly test (test alerts setting)"),
                 (4398, "State/local test (test alerts setting)"),
                 (4396, "Public safety (shown on every phone by default, also on phones without our SIM)")]
GSM7_CHARS = set("@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà")
GSM7_EXT = set("\f^{}\\[~]|€")

def sms_parts(text):
    """Number of SMS parts the text needs (GSM 7-bit with extension characters counted twice, else UCS-2)."""
    if all(c in GSM7_CHARS or c in GSM7_EXT for c in text):
        n = sum(2 if c in GSM7_EXT else 1 for c in text); return 1 if n <= 160 else -(-n // 153), "GSM 7-bit", n
    n = len(text.encode("utf-16-be")) // 2; return 1 if n <= 70 else -(-n // 67), "UCS-2", n

def msettings(key):
    try: return mdb.settings.find_one({"_id": key}) or {}
    except Exception: return {}

def fmt_t(t):
    try: return datetime.datetime.fromtimestamp(float(t), EAT).strftime("%d %b %H:%M:%S")
    except Exception: return "—"

def pws_json(site):
    names = [x["name"] for x in registry().get("sites", [])]
    if site not in names: return None
    s, gl = msettings(f"site:{site}"), msettings("global")
    text = (s.get("cb_text") or gl.get("cb_text") or MSG_DEFAULTS["cb_text"]).replace("{cell}", s.get("display_name") or site).replace("{site}", site)
    today = datetime.datetime.now(EAT).date()
    # serial: changes each day when 'daily' is on (phones show a broadcast once per serial), and whenever the text changes
    serial = (today.toordinal() % 1000 if s.get("cb_daily", True) else 0) * 4 + (sum(text.encode()) % 4)
    return {"site": site, "enabled": bool(s.get("cb_enabled", False)), "message_identifier": int(s.get("cb_category", 4381)),
            "serial": serial % 4096, "text": text, "updated": s.get("updated", 0)}

AI_PERMS = [("knowledge", "O-RAN / 5G knowledge"), ("web", "internet search"), ("network", "network status"),
            ("own_phone", "own phone"), ("phones", "other phones"), ("subscribers", "subscribers"),
            ("alerts", "alert details"), ("diagnostics", "diagnostics (latency, capacity, counters)"),
            ("broadcast", "emergency SMS broadcast")]
AI_DEFAULT = {"admins": ["100102", "100101"], "users": [], "unknown_role": "user",
              "broadcast_daily_limit": 10,
              "roles": {"admin": {"perms": [k for k, _ in AI_PERMS], "daily_limit": 300},
                        "user": {"perms": ["knowledge", "web", "network", "own_phone"], "daily_limit": 40},
                        "blocked": {"perms": [], "daily_limit": 0}}}

def ai_policy():
    p = (msettings("ai") or {}).get("policy") or {}
    roles = {r: {**AI_DEFAULT["roles"][r], **(p.get("roles", {}).get(r) or {})} for r in AI_DEFAULT["roles"]}
    result = {**AI_DEFAULT, **{k: v for k, v in p.items() if k in AI_DEFAULT}, "roles": roles}
    try: result["broadcast_daily_limit"] = max(0, int(result["broadcast_daily_limit"]))
    except (TypeError, ValueError): result["broadcast_daily_limit"] = AI_DEFAULT["broadcast_daily_limit"]
    return result

def ai_card():
    p = ai_policy()
    day = datetime.datetime.now(EAT).date().isoformat()
    usage = sorted(((d["_id"].split("|")[0], d.get("n", 0)) for d in mdb.ai_usage.find({"_id": {"$regex": f"\\|{day}$"}})), key=lambda x: -x[1])
    role_of = lambda m: "admin" if m in p["admins"] else "user" if m in p["users"] else p["unknown_role"] + " (unlisted)"
    urows = "".join(f"<tr><td>{e(m)}</td><td>{e(role_of(m))}</td><td>{n}</td></tr>" for m, n in usage) or "<tr><td colspan=3 class='muted'>No questions yet today.</td></tr>"
    def role_block(r, title):
        boxes = " ".join(f"<label style='display:inline-block;margin-right:10px'><input type='checkbox' name='{r}_perm' value='{k}' "
                         f"{'checked' if k in p['roles'][r]['perms'] else ''}> {e(lbl)}</label>" for k, lbl in AI_PERMS)
        return (f"<h4 style='margin:10px 0 4px'>{title}</h4>{boxes}<br><label>Questions per day</label>"
                f"<input type='number' min='0' max='5000' name='{r}_limit' value='{int(p['roles'][r]['daily_limit'])}' style='width:90px'>")
    opts = "".join(f"<option value='{r}' {'selected' if p['unknown_role'] == r else ''}>{r}</option>" for r in ("user", "admin", "blocked"))
    return f"""<form class="card" method="post" action="/messages/ai"><h3 style="margin:0">netlabsAI (text 10001)</h3>
<p class="muted">Who may ask what. Enforced by the agent before any data is fetched; the model never sees what the asker may not.
Changes apply within 30 s.</p>
<label>Admin numbers (comma-separated)</label><input type="text" name="admins" value="{e(', '.join(p['admins']))}">
<label>User numbers</label><input type="text" name="users" value="{e(', '.join(p['users']))}">
<label>Lines in neither list are treated as</label><select name="unknown_role">{opts}</select>
{role_block('admin', 'Admins may ask about')}{role_block('user', 'Users may ask about')}
<br><label>Broadcasts per permitted line per day (UTC)</label><input type="number" min="0" max="5000" name="broadcast_daily_limit" value="{p['broadcast_daily_limit']}" style="width:90px">
<br><button>Save netlabsAI roles</button>
<table style="margin-top:10px"><tr><th>Line</th><th>Role</th><th>Questions today</th></tr>{urows}</table></form>"""

def alerts_card():
    gl = msettings("global")
    rows = "".join(f"<tr><td>{e(eat(a.get('startsAt', '')))}</td><td>{e(a.get('status', ''))}</td><td>{e(a.get('labels', {}).get('severity', ''))}</td>"
                   f"<td>{e(alert_line(a))}</td><td>{e(eat(a.get('endsAt', '')) if a.get('status') != 'firing' else '')}</td></tr>"
                   for a in mdb.alerts.find({}).sort("updated", -1).limit(15)) or "<tr><td colspan=5 class='muted'>No alerts yet.</td></tr>"
    return f"""<form class="card" method="post" action="/messages/alerts"><h3 style="margin:0">Alert SMS (from Prometheus / Alertmanager)</h3>
<p class="muted">Cells off air, sites unreachable, gNB restarts and log floods, core NFs down, disks filling, high latency or loss on a path.
One SMS per notification; resolved alerts are reported too.</p>
<label>Send alerts to (MSISDNs, comma-separated)</label><input type="text" name="alert_msisdns" value="{e(gl.get('alert_msisdns', ''))}" placeholder="100101">
<label>Sender name (up to 11 letters/digits)</label><input type="text" name="alert_sender" value="{e(gl.get('alert_sender', 'netLabsOps'))}" maxlength="11">
<button>Save</button> <button name="test" value="1">Save and send a test alert</button>
<table style="margin-top:10px"><tr><th>Since (UTC)</th><th>Status</th><th>Severity</th><th>Alert</th><th>Ended</th></tr>{rows}</table></form>"""

def messages_page(msg=""):
    sites = registry().get("sites", [])
    gl = {**MSG_DEFAULTS, **{k: v for k, v in msettings("global").items() if v}}
    help_ = "<p class='muted'>Placeholders: <code>{cell}</code> the cell's display name, <code>{site}</code>, <code>{msisdn}</code>, <code>{name}</code> (contact name), <code>{date}</code>, <code>{time}</code>.</p>"
    cards = []
    for x in sites:
        n = x["name"]; s = msettings(f"site:{n}")
        wt = s.get("welcome_text") or gl["welcome_text"]; ct = s.get("cb_text") or gl["cb_text"]
        wp, wa, wn = sms_parts(wt)
        cat = int(s.get("cb_category", 4381))
        opts = "".join(f"<option value='{c}' {'selected' if c == cat else ''}>{c} · {e(l)}</option>" for c, l in CB_CATEGORIES)
        cards.append(f"""<form class="card" method="post" action="/messages/site/{e(n)}"><h3 style="margin:0 0 6px">{e(n)} <span class='muted'>gNB {e(x['gnb_id'])}</span></h3>
<label>Display name (fills <code>{{cell}}</code>)</label><input type="text" name="display_name" value="{e(s.get('display_name', ''))}" placeholder="{e(n)}">
<label><input type="checkbox" name="welcome_enabled" value="1" {'checked' if s.get('welcome_enabled', True) else ''}> Welcome SMS on the first connection of each line per day</label>
<textarea name="welcome_text">{e(wt)}</textarea><div class="muted">{wn} characters, {e(wa)}, {wp} SMS part(s)</div>
<label><input type="checkbox" name="cb_enabled" value="1" {'checked' if s.get('cb_enabled') else ''}> Cell broadcast on this cell (SIB8, needs the cell-broadcast gNB build)</label>
<textarea name="cb_text">{e(ct)}</textarea>
<label>Alert category</label><select name="cb_category">{opts}</select>
<label><input type="checkbox" name="cb_daily" value="1" {'checked' if s.get('cb_daily', True) else ''}> New serial number each day (phones show it once a day)</label>
<button>Save {e(n)}</button></form>""")
    try:
        groups = list(mdb.groups.find({}).sort("_id", 1)); contacts = {d["_id"]: d.get("name", "") for d in mdb.contacts.find({})}
        recent = list(mdb.messages.find({}, {"parts": 0}).sort("created", -1).limit(40))
        welcomes = list(mdb.welcome_log.find({}).sort("at", -1).limit(20))
        jobs = list(mdb.jobs.find({}).sort("created", -1).limit(8))
    except Exception as ex:
        return page("Messages", f"<div class='warn'>Messaging database unavailable: {e(ex)}</div>")
    lines = sorted((m for d in db.subscribers.find({}, {"msisdn": 1, "imsi": 1}) for m in (d.get("msisdn") or [])[:1]))
    targets = "<option value='all'>Everyone (all lines)</option>" + "".join(f"<option value='site:{e(x['name'])}'>Lines on {e(x['name'])} (last 6 h)</option>" for x in sites) \
        + "".join(f"<option value='group:{e(g['_id'])}'>Group {e(g['_id'])} · {e(g.get('name', ''))}</option>" for g in groups)
    grows = "".join(f"""<tr><td><b>{e(g['_id'])}</b></td><td colspan=3><form method="post" action="/messages/groups" style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
<input type="hidden" name="number" value="{e(g['_id'])}"><input type="text" name="name" value="{e(g.get('name', ''))}" style="width:120px">
<input type="text" name="members" value="{e(', '.join(g.get('members', [])))}" style="width:260px">
<label style="margin:0;font-weight:400"><input type="checkbox" name="open" value="1" {'checked' if g.get('open', True) else ''}> anyone may JOIN</label>
<button style="margin:0">Save</button></form></td><td><form method="post" action="/messages/groups/{e(g['_id'])}/delete" onsubmit="return confirm('Delete group {e(g['_id'])}?')"><button class="danger" style="margin:0">Delete</button></form></td></tr>""" for g in groups)
    crows = "".join(f"<tr><td><code>{e(m)}</code></td><td><input type='text' name='name_{e(m)}' value='{e(contacts.get(m, ''))}' style='width:200px'></td></tr>" for m in lines)
    rrows = "".join(f"<tr><td>{fmt_t(d.get('created'))}</td><td>{e(d.get('kind'))}</td><td>{e(d.get('from'))}</td><td>{e(d.get('to'))}</td>"
                    f"<td>{e((d.get('text') or '')[:70])}</td><td>{e(d.get('status'))}{(' · ' + e(d.get('error'))) if d.get('error') and d.get('status') != 'delivered' else ''}</td></tr>" for d in recent)
    wrows = "".join(f"<tr><td>{fmt_t(d.get('at'))}</td><td>{e(d.get('msisdn'))}</td><td>{e(d.get('site'))}</td><td>{e(d.get('date'))}</td></tr>" for d in welcomes)
    jrows = "".join(f"<tr><td>{fmt_t(j.get('created'))}</td><td>{e(j.get('cell') or j.get('target'))}</td>"
                    f"<td>{e(j.get('requester') or j.get('sender') or gl['sender_name'])}</td>"
                    f"<td>{e((j.get('message') or j.get('text') or '')[:60])}</td><td>{e(j.get('status'))} {e(j.get('recipients', ''))}</td></tr>" for j in jobs)
    return page("Messages", f"""{msg}<h2>Messages</h2>
<p>SMS over IMS for every line with an IMS profile: person-to-person texts, group numbers, broadcasts, and a welcome SMS the first time a
line connects to each cell on a given day. Cell broadcast (SIB8) reaches every phone camped on the cell, our SIMs and phones without service.</p>
<h3>Per cell</h3>{help_}<div class="grid">{''.join(cards) or '<p>No sites in the registry.</p>'}</div>
<div class="grid"><form class="card" method="post" action="/messages/broadcast"><h3 style="margin:0">Send a broadcast SMS</h3>
<label>To</label><select name="target">{targets}</select><label>Text (from <b>{e(gl['sender_name'])}</b>)</label><textarea name="text" required></textarea>
<button>Send</button><table style="margin-top:10px"><tr><th>When</th><th>To</th><th>From</th><th>Text</th><th>Status / phones</th></tr>{jrows}</table></form>
<form class="card" method="post" action="/messages/global"><h3 style="margin:0">Sender and defaults</h3>
<label>Sender name for welcome and broadcast SMS (letters/digits, up to 11)</label><input type="text" name="sender_name" value="{e(gl['sender_name'])}" maxlength="11" pattern="[A-Za-z0-9!. -]{{1,11}}">
<label>Default welcome text (cells without their own)</label><textarea name="welcome_text">{e(gl['welcome_text'])}</textarea>
<label>Default cell-broadcast text</label><textarea name="cb_text">{e(gl['cb_text'])}</textarea><button>Save defaults</button></form></div>
<div class="grid"><div class="card"><h3 style="margin:0 0 6px">Group numbers</h3><table><tr><th>Number</th><th colspan=3>Name · members (MSISDNs, comma-separated)</th><th></th></tr>{grows}</table>
<form method="post" action="/messages/groups" style="margin-top:10px"><label>New group: number, name, members</label>
<input type="text" name="number" placeholder="2001" style="width:80px" pattern="[0-9]{{3,8}}" required> <input type="text" name="name" placeholder="Lab" style="width:120px" required>
<input type="text" name="members" placeholder="100101, 100102" style="width:220px"><input type="hidden" name="open" value="1"><button>Create group</button></form>
<p class="muted">Members text the group number to reach everyone; JOIN, LEAVE and WHO work as keywords.</p></div>
<form class="card" method="post" action="/messages/contacts"><h3 style="margin:0 0 6px">Contact names (shown in group chats)</h3><table><tr><th>MSISDN</th><th>Name</th></tr>{crows}</table><button>Save names</button></form></div>
<div class="card"><h3 style="margin:0 0 6px">Recent messages</h3><table><tr><th>When (UTC)</th><th>Kind</th><th>From</th><th>To</th><th>Text</th><th>Status</th></tr>{rrows}</table></div>
<div class="card"><h3 style="margin:0 0 6px">Welcome messages sent</h3><table><tr><th>When (UTC)</th><th>Line</th><th>Cell</th><th>Day</th></tr>{wrows}</table></div>
{alerts_card()}
{ai_card()}""")

def messages_post(p, f):
    v = lambda k: (f.get(k, [""])[0]).strip()
    names = [x["name"] for x in registry().get("sites", [])]
    m = re.fullmatch(r"/messages/site/([a-z0-9-]+)", p)
    if m:
        site = m.group(1)
        if site not in names: return page("Not found", "<p>No such site.</p>")
        cat = int(v("cb_category") or 4381)
        if cat not in [c for c, _ in CB_CATEGORIES]: cat = 4381
        mdb.settings.update_one({"_id": f"site:{site}"}, {"$set": {"display_name": v("display_name")[:40], "welcome_enabled": bool(v("welcome_enabled")),
            "welcome_text": v("welcome_text")[:600], "cb_enabled": bool(v("cb_enabled")), "cb_text": v("cb_text")[:1200], "cb_category": cat,
            "cb_daily": bool(v("cb_daily")), "updated": time.time()}}, upsert=True)
        return messages_page(f"<div class='ok'>Saved {e(site)}.</div>")
    if p == "/messages/global":
        sn = re.sub(r"[^A-Za-z0-9!. -]", "", v("sender_name"))[:11] or MSG_DEFAULTS["sender_name"]
        mdb.settings.update_one({"_id": "global"}, {"$set": {"sender_name": sn, "welcome_text": v("welcome_text")[:600], "cb_text": v("cb_text")[:1200]}}, upsert=True)
        return messages_page("<div class='ok'>Defaults saved.</div>")
    if p == "/messages/ai":
        nums = lambda k: [x for x in re.split(r"[\s,;]+", v(k)) if re.fullmatch(r"\d{3,15}", x)]
        admins, users = nums("admins"), nums("users")
        users = [u for u in users if u not in admins]
        roles = {}
        for r in ("admin", "user"):
            perms = [x for x in f.get(f"{r}_perm", []) if x in dict(AI_PERMS)]
            try: lim = max(0, min(5000, int(v(f"{r}_limit") or 0)))
            except ValueError: lim = AI_DEFAULT["roles"][r]["daily_limit"]
            roles[r] = {"perms": perms, "daily_limit": lim}
        roles["blocked"] = AI_DEFAULT["roles"]["blocked"]
        ur = v("unknown_role") if v("unknown_role") in ("user", "admin", "blocked") else "user"
        try: broadcast_limit = max(0, min(5000, int(v("broadcast_daily_limit"))))
        except ValueError: broadcast_limit = ai_policy()["broadcast_daily_limit"]
        mdb.settings.update_one({"_id": "ai"}, {"$set": {"policy": {"admins": admins, "users": users, "unknown_role": ur, "roles": roles,
                                                                 "broadcast_daily_limit": broadcast_limit},
                                                         "updated": time.time()}}, upsert=True)
        return messages_page("<div class='ok'>netlabsAI roles saved.</div>")
    if p == "/messages/alerts":
        nums = [x for x in re.split(r"[\s,;]+", v("alert_msisdns")) if re.fullmatch(r"\d{3,15}", x)]
        snd = re.sub(r"[^A-Za-z0-9!. -]", "", v("alert_sender"))[:11] or "netLabsOps"
        mdb.settings.update_one({"_id": "global"}, {"$set": {"alert_msisdns": ", ".join(nums), "alert_sender": snd}}, upsert=True)
        if v("test"):
            if not nums: return messages_page("<div class='warn'>Add at least one number first.</div>")
            mdb.jobs.insert_one({"_id": f"{int(time.time() * 1000)}-{secrets.token_hex(3)}", "created": time.time(), "kind": "alert",
                                 "target": "lines:" + " ".join(nums), "sender": snd, "status": "pending",
                                 "text": f"netLabs!UG-5G {datetime.datetime.now(EAT).strftime('%H:%M')} test alert from the Ops page: alert SMS work."})
            return messages_page(f"<div class='ok'>Test alert queued to {e(', '.join(nums))}.</div>")
        return messages_page("<div class='ok'>Alert settings saved.</div>")
    if p == "/messages/broadcast":
        t, tgt = v("text")[:1000], v("target") or "all"
        if not t: return messages_page("<div class='warn'>Nothing to send.</div>")
        mdb.jobs.insert_one({"_id": f"{int(time.time() * 1000)}-{secrets.token_hex(3)}", "created": time.time(), "kind": "broadcast", "target": tgt, "text": t, "status": "pending"})
        return messages_page(f"<div class='ok'>Broadcast to {e(tgt)} queued; the SMSC sends it within a few seconds.</div>")
    if p == "/messages/groups":
        num = v("number")
        if not re.fullmatch(r"\d{3,8}", num): return messages_page("<div class='warn'>A group number has 3 to 8 digits.</div>")
        if db.subscribers.find_one({"msisdn": num}, {"_id": 1}): return messages_page("<div class='warn'>That number belongs to a line.</div>")
        members = [x for x in re.split(r"[\s,;]+", v("members")) if re.fullmatch(r"\d{3,15}", x)]
        mdb.groups.update_one({"_id": num}, {"$set": {"name": v("name")[:30] or num, "members": list(dict.fromkeys(members)), "open": bool(v("open"))}}, upsert=True)
        return messages_page(f"<div class='ok'>Group {e(num)} saved.</div>")
    m = re.fullmatch(r"/messages/groups/(\d{3,8})/delete", p)
    if m:
        mdb.groups.delete_one({"_id": m.group(1)}); return messages_page(f"<div class='ok'>Group {e(m.group(1))} deleted.</div>")
    if p == "/messages/contacts":
        for k, vals in f.items():
            mm = re.fullmatch(r"name_(\d{3,15})", k)
            if mm:
                name = vals[0].strip()[:30]
                if name: mdb.contacts.update_one({"_id": mm.group(1)}, {"$set": {"name": name}}, upsert=True)
                else: mdb.contacts.delete_one({"_id": mm.group(1)})
        return messages_page("<div class='ok'>Names saved.</div>")
    return None

_targets = {"pods": {}, "at": 0}
PROBE_PODS = [("upf", r"open5gs-upf-.*"), ("amf", r"open5gs-amf-.*"), ("smf", r"open5gs-smf-.*"), ("smsc", r"netlabs-smsc-.*"),
              ("ims-core", r"ims-core-.*"), ("scscf", r"ims-scscf-.*"), ("icscf", r"ims-icscf-.*")]

def probe_targets():
    if time.time() - _targets["at"] > 60:
        try:
            q = 'kube_pod_info{namespace=~"open5gs|ims",pod_ip!=""}'
            r = json.load(urllib.request.urlopen(f"{PROM}/api/v1/query?" + urllib.parse.urlencode({"query": q}), timeout=8))
            pods = {}
            for x in r["data"]["result"]:
                for name, rx in PROBE_PODS:
                    if re.fullmatch(rx, x["metric"].get("pod", "")) and re.fullmatch(r"\d+\.\d+\.\d+\.\d+", x["metric"].get("pod_ip", "")):
                        pods[name] = x["metric"]["pod_ip"]
            _targets.update(pods=pods, at=time.time())
        except Exception:
            _targets["at"] = time.time() - 45             # retry soon
    return {"pods": _targets["pods"], "updated": int(_targets["at"])}

def eat(ts):
    try: return datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(EAT).strftime("%d %b %H:%M")
    except Exception: return ""

def alert_line(a):
    lab, ann = a.get("labels", {}), a.get("annotations", {})
    what = ann.get("summary") or lab.get("alertname", "alert")
    return what if lab.get("site", "") in what or not lab.get("site") else f"{what} ({lab['site']})"

def alert_hook(payload):
    """Alertmanager webhook -> alert history + one SMS per notification to the alert recipients."""
    alerts = payload.get("alerts", [])
    for a in alerts:
        key = f"{a.get('fingerprint', '')}-{a.get('startsAt', '')}"
        mdb.alerts.update_one({"_id": key}, {"$set": {"status": a.get("status"), "labels": a.get("labels", {}),
                                                      "annotations": a.get("annotations", {}), "startsAt": a.get("startsAt"),
                                                      "endsAt": a.get("endsAt"), "updated": time.time()}}, upsert=True)
    gl = msettings("global")
    rcpt = " ".join(x for x in re.split(r"[\s,;]+", gl.get("alert_msisdns", "")) if re.fullmatch(r"\d{3,15}", x))
    if not rcpt or not alerts: return 0
    firing = [a for a in alerts if a.get("status") == "firing"]; resolved = [a for a in alerts if a.get("status") != "firing"]
    parts = []
    if firing: parts.append("ALERT: " + "; ".join(sorted({alert_line(a) for a in firing})))
    if resolved: parts.append("OK again: " + "; ".join(sorted({alert_line(a) for a in resolved})))
    text = f"netLabs!UG-5G {datetime.datetime.now(EAT).strftime('%H:%M')} " + " | ".join(parts)
    mdb.jobs.insert_one({"_id": f"{int(time.time() * 1000)}-{secrets.token_hex(3)}", "created": time.time(), "kind": "alert",
                         "target": "lines:" + rcpt, "text": text[:600], "sender": gl.get("alert_sender") or "netLabsOps", "status": "pending"})
    return len(alerts)

def metrics():
    try: n = db.subscribers.count_documents({}); up = 1
    except Exception: n, up = 0, 0
    ims = hss_ims_list()
    return (f"# TYPE netlabs5g_ops_mongo_up gauge\nnetlabs5g_ops_mongo_up {up}\n# TYPE netlabs5g_ops_pyhss_up gauge\nnetlabs5g_ops_pyhss_up {int(ims is not None)}\n"
            f"# HELP netlabs5g_subscribers_total subscribers in Open5GS\n# TYPE netlabs5g_subscribers_total gauge\nnetlabs5g_subscribers_total {n}\n"
            f"# HELP netlabs5g_ims_subscribers_total IMS profiles in PyHSS\n# TYPE netlabs5g_ims_subscribers_total gauge\nnetlabs5g_ims_subscribers_total {len(ims or {})}\n"
            f"# TYPE netlabs5g_sites_in_registry gauge\nnetlabs5g_sites_in_registry {len(registry().get('sites', []))}\n" + subscriber_info())

def subscriber_info():
    try:
        names = {c["_id"]: c.get("name", "") for c in mdb.contacts.find({}, {"name": 1})}
        rows = []
        for d in db.subscribers.find({}, {"imsi": 1, "msisdn": 1}):
            ms = (d.get("msisdn") or [""])[0]
            nm = names.get(ms, "").replace("\\", "").replace('"', "'")
            rows.append(f'netlabs5g_subscriber_info{{imsi="{d.get("imsi", "")}",msisdn="{ms}",name="{nm}"}} 1')
        return "# HELP netlabs5g_subscriber_info subscriber identity for dashboards (no keys)\n# TYPE netlabs5g_subscriber_info gauge\n" + "\n".join(rows) + "\n"
    except Exception:
        return ""

class H(BaseHTTPRequestHandler):
    def send(self, code, body, ctype="text/html; charset=utf-8"):
        b = body.encode(); self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store"); self.send_header("X-Frame-Options", "DENY"); self.end_headers(); self.wfile.write(b)
    def authed(self):
        h = self.headers.get("Authorization", "")
        if PASSWORD and h.startswith("Basic "):
            try: u, _, p = base64.b64decode(h[6:]).decode().partition(":")
            except Exception: u = p = ""
            if hmac.compare_digest(u, USER) and hmac.compare_digest(p, PASSWORD): return True
        self.send_response(401); self.send_header("WWW-Authenticate", 'Basic realm="netLabs!UG-5G Ops"'); self.end_headers(); return False
    def same_origin(self):
        src = self.headers.get("Origin") or self.headers.get("Referer") or ""
        return urllib.parse.urlparse(src).netloc == self.headers.get("Host", "")
    def do_GET(self):
        p = urllib.parse.urlparse(self.path).path.rstrip("/") or "/"
        if p == "/metrics": return self.send(200, metrics(), "text/plain; version=0.0.4")
        if p == "/healthz": return self.send(200, "ok\n", "text/plain")
        m = re.fullmatch(r"/api/pws/([a-z0-9-]+)", p)
        if m:
            j = pws_json(m.group(1))
            return self.send(200 if j else 404, json.dumps(j or {"error": "no such site"}), "application/json")
        if p == "/api/probe-targets": return self.send(200, json.dumps(probe_targets()), "application/json")
        if not self.authed(): return
        try:
            if p == "/": return self.send(200, overview())
            if p == "/subscribers": return self.send(200, list_subs())
            if p == "/subscribers/new": return self.send(200, new_form())
            if p == "/sites": return self.send(200, sites_page())
            if p == "/messages": return self.send(200, messages_page())
            m = re.fullmatch(r"/subscribers/(\d{15})", p)
            if m:
                body = sub_detail(m.group(1)); return self.send(200 if body else 404, body or page("Not found", "<p>No such subscriber.</p>"))
            self.send(404, page("Not found", "<p>Not found.</p>"))
        except Exception as ex:
            self.send(500, page("Error", f"<div class='warn'>{e(ex)}</div>"))
    def do_POST(self):
        if urllib.parse.urlparse(self.path).path.rstrip("/") == "/api/alertmanager":
            tok = self.headers.get("Authorization", "")
            if not ALERT_TOKEN or not hmac.compare_digest(tok, "Bearer " + ALERT_TOKEN):
                return self.send(401, "unauthorized\n", "text/plain")
            n = int(self.headers.get("Content-Length", "0") or 0)
            try:
                k = alert_hook(json.loads(self.rfile.read(min(n, 1 << 20)) or b"{}"))
                return self.send(200, json.dumps({"alerts": k}), "application/json")
            except Exception as ex:
                return self.send(500, json.dumps({"error": repr(ex)}), "application/json")
        if not self.authed(): return
        if not self.same_origin(): return self.send(403, page("Forbidden", "<p>Cross-site request refused.</p>"))
        n = int(self.headers.get("Content-Length", "0") or 0); f = urllib.parse.parse_qs(self.rfile.read(min(n, 65536)).decode())
        p = urllib.parse.urlparse(self.path).path.rstrip("/")
        try:
            if p == "/subscribers": return self.send(200, create(f))
            if p.startswith("/messages"):
                body = messages_post(p, f)
                if body: return self.send(200, body)
            m = re.fullmatch(r"/subscribers/(\d{15})/delete", p)
            if m: return self.send(200, delete(m.group(1)))
            self.send(404, page("Not found", "<p>Not found.</p>"))
        except Exception as ex:
            self.send(500, page("Error", f"<div class='warn'>{e(ex)}</div>"))
    def log_message(self, fmt, *a):   # log method + path only (never bodies: they may contain keys)
        print(f"{self.address_string()} {self.command} {urllib.parse.urlparse(self.path).path} {a[1] if len(a) > 1 else ''}", flush=True)

if __name__ == "__main__":
    if not PASSWORD: raise SystemExit("OPS_PASSWORD not set")
    ThreadingHTTPServer(("", 8080), H).serve_forever()

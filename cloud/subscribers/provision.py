#!/usr/bin/env python3
"""Create/replace 5G subscribers in Open5GS (MongoDB) and IMS subscribers in PyHSS from ONE private file.

  python3 cloud/subscribers/provision.py secrets/subscribers.json            # run where kubectl works
  python3 cloud/subscribers/provision.py secrets/subscribers.json --no-ims

secrets/subscribers.json (never committed) - see secrets.example/subscribers.json:
  [{"imsi": "001010000000101", "msisdn": "100101", "k": "<32 hex>", "opc": "<32 hex>", "amf": "8000",
    "sst": 1, "sd": "000001", "ims": true}]
The documents reproduce the as-built ones: DNN internet (5QI 9) + ims (5QI 5, ARP 1) with the two PCC rules
(5QI 1 voice ARP 2 GBR/MBR 128 kbps; 5QI 2 video ARP 4 GBR 1024 / MBR 2048 kbps) that N5 needs.
Keys travel only over stdin of `kubectl exec`, never on a command line.
"""
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
subs = json.load(open(sys.argv[1]))
AMBR = {"downlink": {"value": 1000000000, "unit": 0}, "uplink": {"value": 1000000000, "unit": 0}}

def session(name, qi, prio, pcc):
    return {"name": name, "type": 3, "qos": {"index": qi, "arp": {"priority_level": prio, "pre_emption_capability": 1,
            "pre_emption_vulnerability": 2}}, "ambr": AMBR, "pcc_rule": pcc}

def pcc(qi, prio, cap, vul, gbr, mbr):
    return {"qos": {"index": qi, "arp": {"priority_level": prio, "pre_emption_capability": cap, "pre_emption_vulnerability": vul},
            "mbr": {"downlink": {"value": mbr, "unit": 1}, "uplink": {"value": mbr, "unit": 1}},
            "gbr": {"downlink": {"value": gbr, "unit": 1}, "uplink": {"value": gbr, "unit": 1}}}, "flow": []}

js = []
for s in subs:
    sessions = [session("internet", 9, 8, [])]
    if s.get("ims", True):
        sessions.append(session("ims", 5, 1, [pcc(1, 2, 2, 1, 128, 128), pcc(2, 4, 2, 2, 1024, 2048)]))  # ARP cap/vul as live: 2/1 voice, 2/2 video
    doc = {"schema_version": 1, "imsi": s["imsi"], "msisdn": [s["msisdn"]] if s.get("msisdn") else [],
           "mme_host": [], "mm_realm": [], "purge_flag": [],
           "slice": [{"sst": s.get("sst", 1), "sd": s.get("sd", "000001"), "default_indicator": True, "session": sessions}],
           "security": {"k": s["k"], "opc": s["opc"], "op": None, "amf": s.get("amf", "8000")},
           "ambr": AMBR, "access_restriction_data": 32, "network_access_mode": 0, "subscriber_status": 0,
           "operator_determined_barring": 0, "subscribed_rau_tau_timer": 12, "__v": 0}
    d = json.dumps(doc)
    js.append(f'db.subscribers.replaceOne({{imsi:"{s["imsi"]}"}}, Object.assign({d}, {{security: Object.assign({json.dumps(doc["security"])}, {{sqn: Long.fromNumber(0)}})}}), {{upsert:true}}); print("open5gs: {s["imsi"]} ok");')
subprocess.run(["kubectl", "-n", "open5gs", "exec", "-i", "deploy/open5gs-mongodb", "-c", "mongodb", "--",
                "mongosh", "--quiet", "open5gs"], input="\n".join(js), text=True, check=True)
if "--no-ims" not in sys.argv:
    ims = [s for s in subs if s.get("ims", True) and s.get("msisdn")]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        os.chmod(f.name, 0o600)
        json.dump([{"imsi": s["imsi"], "security": {"k": s["k"], "opc": s["opc"], "amf": s.get("amf", "8000")}} for s in ims], f)
    try:
        subprocess.run([sys.executable, os.path.join(HERE, "..", "ims", "provision-pyhss.py"), f.name] +
                       [f'{s["imsi"]}={s["msisdn"]}' for s in ims], check=True)
    finally:
        os.unlink(f.name)

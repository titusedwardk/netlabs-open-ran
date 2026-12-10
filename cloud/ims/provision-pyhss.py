#!/usr/bin/env python3
"""Provision IMS subscribers in PyHSS from Open5GS subscriber documents.

Usage: provision-pyhss.py <open5gs-subscribers.ejson> IMSI=MSISDN [IMSI=MSISDN ...]

K/OPc/AMF are taken from the Open5GS documents and sent to PyHSS over stdin of `kubectl exec`
(never on a command line, never printed). Idempotent: existing AUC/SUBSCRIBER/IMS_SUBSCRIBER
entries for an IMSI are left alone and reported.
"""
import json
import subprocess
import sys

API = "http://127.0.0.1:8080"
IMS_DOMAIN = "ims.mnc001.mcc001.3gppnetwork.org"
SCSCF = f"scscf.{IMS_DOMAIN}"


def api(method, path, body=None):
    cmd = ["kubectl", "-n", "ims", "exec", "-i", "deploy/ims-pyhss", "-c", "pyhss", "--",
           "curl", "-s", "-m", "10", "-w", "\n%{http_code}", "-X", method,
           "-H", "Content-Type: application/json", f"{API}{path}"]
    if body is not None:
        cmd[-1:-1] = ["--data-binary", "@-"]
    r = subprocess.run(cmd, input=json.dumps(body) if body is not None else None,
                       capture_output=True, text=True, check=True)
    text, _, code = r.stdout.rpartition("\n")
    try:
        data = json.loads(text) if text.strip() else None
    except json.JSONDecodeError:
        data = None
    return int(code), data


def ensure_apn(name):
    code, apns = api("GET", "/apn/list")
    for a in apns or []:
        if a.get("apn") == name:
            return a["apn_id"], "exists"
    code, a = api("PUT", "/apn/", {"apn": name, "apn_ambr_dl": 0, "apn_ambr_ul": 0})
    if code != 200:
        sys.exit(f"APN {name}: HTTP {code}")
    return a["apn_id"], "created"


def main():
    docs = {d["imsi"]: d for d in json.load(open(sys.argv[1]))}
    pairs = [a.split("=", 1) for a in sys.argv[2:]]

    internet_id, st = ensure_apn("internet")
    print(f"APN internet id={internet_id} ({st})")
    ims_id, st = ensure_apn("ims")
    print(f"APN ims id={ims_id} ({st})")

    for imsi, msisdn in pairs:
        sec = docs[imsi]["security"]
        amf = sec.get("amf") or "8000"

        code, auc = api("GET", f"/auc/imsi/{imsi}")
        if code == 200 and auc and auc.get("auc_id"):
            auc_id, st = auc["auc_id"], "exists"
        else:
            code, auc = api("PUT", "/auc/", {"ki": sec["k"], "opc": sec["opc"], "amf": amf,
                                             "sqn": 0, "imsi": imsi})
            if code != 200:
                sys.exit(f"AUC {imsi}: HTTP {code}")
            auc_id, st = auc["auc_id"], "created"
        print(f"{imsi}: AUC id={auc_id} amf={amf} ({st})")

        code, sub = api("GET", f"/subscriber/imsi/{imsi}")
        if code == 200 and sub and sub.get("subscriber_id"):
            print(f"{imsi}: SUBSCRIBER id={sub['subscriber_id']} msisdn={sub.get('msisdn')} (exists)")
        else:
            code, sub = api("PUT", "/subscriber/", {
                "imsi": imsi, "enabled": True, "auc_id": auc_id, "default_apn": internet_id,
                "apn_list": f"{internet_id},{ims_id}", "msisdn": msisdn,
                "ue_ambr_dl": 0, "ue_ambr_ul": 0})
            if code != 200:
                sys.exit(f"SUBSCRIBER {imsi}: HTTP {code} {sub}")
            print(f"{imsi}: SUBSCRIBER id={sub['subscriber_id']} msisdn={msisdn} (created)")

        code, ims = api("GET", f"/ims_subscriber/ims_subscriber_imsi/{imsi}")
        if code == 200 and ims and ims.get("ims_subscriber_id"):
            print(f"{imsi}: IMS_SUBSCRIBER id={ims['ims_subscriber_id']} msisdn={ims.get('msisdn')} (exists)")
        else:
            code, ims = api("PUT", "/ims_subscriber/", {
                "imsi": imsi, "msisdn": msisdn, "msisdn_list": f"[{msisdn}]",
                "sh_profile": "string", "ifc_path": "default_ifc.xml",
                "scscf_peer": SCSCF, "scscf": f"sip:{SCSCF}:6060", "scscf_realm": IMS_DOMAIN})
            if code != 200:
                sys.exit(f"IMS_SUBSCRIBER {imsi}: HTTP {code} {ims}")
            print(f"{imsi}: IMS_SUBSCRIBER id={ims['ims_subscriber_id']} msisdn={msisdn} (created)")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Render sites/registry.json as ConfigMap monitoring/netlabs5g-sites (JSON manifest on stdout):
  registry.json  the registry (public keys, addresses, cell identities; no secrets)
  targets.json   Prometheus file_sd targets: every site's exporter at <tunnel IP>:9110
Used by deploy.sh and core/site-admin.py (after add/remove):  python3 sync-sites.py | kubectl apply -f -
"""
import json, pathlib, sys
reg_path = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parents[2] / "sites" / "registry.json"
reg = json.load(open(reg_path))
targets = [{"targets": [f"{s['wg_ip']}:9110"], "labels": {"site": s["name"], "gnb_id": s["gnb_id"], "pci": str(s["pci"])}} for s in reg["sites"]]
print(json.dumps({"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": "netlabs5g-sites", "namespace": "monitoring"},
                  "data": {"registry.json": json.dumps(reg, indent=1), "targets.json": json.dumps(targets, indent=1)}}))

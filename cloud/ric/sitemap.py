#!/usr/bin/env python3
"""Render sites/registry.json as ConfigMap ric/ric-sites (JSON manifest on stdout): sites.json maps the decimal gNB ID
that FlexRIC prints ("Node ID 3584") to the site name used in every other netlabs5g_* metric.
  python3 sitemap.py [registry.json] | kubectl apply -f -
A site added later shows up as gnb-0x<hex> until this is run again (cloud/ric/deploy.sh --sites)."""
import json
import pathlib
import sys


def sites_map(registry):
    out = {}
    for s in registry.get("sites", []):
        gid = s.get("gnb_id")
        if gid is None:
            continue
        out[str(int(str(gid), 0))] = s["name"]       # "0xe00" -> "3584"
    return out


def manifest(registry):
    return {"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": "ric-sites", "namespace": "ric"},
            "data": {"sites.json": json.dumps(sites_map(registry), indent=1, sort_keys=True)}}


if __name__ == "__main__":
    path = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parents[2] / "sites" / "registry.json"
    print(json.dumps(manifest(json.load(open(path)))))

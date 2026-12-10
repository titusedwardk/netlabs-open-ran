#!/usr/bin/env python3
"""Prepare rendered Open5GS values for the book; no network or cluster access.

Print a reviewable file on stdout. The default omits the not-yet-installed IMS
PFCP peer. --with-ims restores it for Chapter 9. Run after every kit render.
"""
import argparse
import copy
import os
from pathlib import Path
import sys

import yaml


def prepare(values, env, with_ims=False):
    result = copy.deepcopy(values)
    if env.get("DNN_INTERNET") != "internet" or env.get("DNN_IMS") != "ims":
        raise ValueError("the kit hard-codes the DNNs internet and ims")
    if env.get("PCSCF_IP") != env.get("IMS_GW"):
        raise ValueError("the current SMF template requires PCSCF_IP = IMS_GW")
    if not env.get("NETWORK_NAME") or "\n" in env["NETWORK_NAME"]:
        raise ValueError("NETWORK_NAME must be a nonempty single line")
    first = result["amf"]["config"]["guamiList"][0]["plmn_id"]
    if first != {"mcc": env["MCC"], "mnc": env["MNC"]}:
        raise ValueError("the cell PLMN must be the first GUAMI")
    smf = result["smf"]["customOpen5gsConfig"]["smf"]
    smf["pfcp"]["client"]["upf"] = [
        {"address": "open5gs-upf-pfcp", "dnn": ["internet"]}
    ]
    if with_ims:
        smf["pfcp"]["client"]["upf"].append({
            "address": "ims-upf-pfcp.ims.svc.cluster.local", "dnn": ["ims"]
        })
    smf["metrics"] = {"server": [{"dev": "eth0", "port": 9090}]}
    for nf in ("amf", "smf", "upf", "pcf"):
        result.setdefault(nf, {}).setdefault("metrics", {})["enabled"] = True
    result["amf"]["config"]["networkName"] = env["NETWORK_NAME"]
    for nf, service, address in (
        ("amf", "ngap", env["AMF_N2_IP"]),
        ("upf", "gtpu", env["UPF_N3_IP"]),
    ):
        settings = result[nf].setdefault("services", {}).setdefault(service, {})
        settings.update({
            "type": "LoadBalancer", "externalTrafficPolicy": "Cluster",
        })
        settings.setdefault("annotations", {})["metallb.universe.tf/loadBalancerIPs"] = address
    result["upf"].setdefault("services", {}).setdefault("pfcp", {}).update({
        "type": "ClusterIP", "clusterIP": "None",
    })
    # Same main-container budgets as cloud/k8s-base/placement.py resource_budget.
    # This does not invoke distributed placement or change the StorageClass.
    for nf in ("amf", "ausf", "bsf", "nrf", "nssf", "pcf", "scp", "sepp",
               "smf", "udm", "udr", "upf", "webui", "mongodb"):
        cpu, memory, cap_cpu, cap_memory = "50m", "64Mi", "500m", "256Mi"
        if nf == "amf":
            cpu, memory, cap_cpu, cap_memory = "50m", "128Mi", "1", "2Gi"
        elif nf == "upf":
            cpu, memory, cap_cpu, cap_memory = "100m", "96Mi", "1", "384Mi"
        elif nf == "mongodb":
            cpu, memory, cap_cpu, cap_memory = "200m", "384Mi", "1500m", "1Gi"
        result.setdefault(nf, {})["resources"] = {
            "requests": {"cpu": cpu, "memory": memory},
            "limits": {"cpu": cap_cpu, "memory": cap_memory},
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("values", type=Path)
    parser.add_argument("--with-ims", action="store_true")
    args = parser.parse_args()
    try:
        text = args.values.read_text()
        if "${" in text:
            raise ValueError("unresolved template field; run the renderer first")
        result = prepare(yaml.safe_load(text), os.environ, args.with_ims)
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as error:
        sys.exit(f"STOP: {error}")
    print("# Chapter 3 overlay; regenerate with ch03-prepare-values.py after render.sh.")
    print("# IMS PFCP peer: " + ("enabled" if args.with_ims else "deferred to Chapter 9"))
    print(yaml.safe_dump(result, sort_keys=False), end="")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Prepare Chapter 10 configurations. No cluster, modem or radio commands."""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import re
import runpy
import sys

HERE = Path(__file__).resolve().parent


def lab(name):
    return os.environ[name]


def write(path, contents):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(contents)


def replace_one(text, pattern, replacement):
    changed, count = re.subn(pattern, replacement, text, flags=re.MULTILINE)
    if count != 1:
        raise ValueError(f"expected exactly one configuration anchor, found {count}: {pattern}")
    return changed


def stage_gnb(args):
    config = runpy.run_path(str(HERE / "ch06-adapt-reference.py"))
    text = args.source.read_text()
    address = str(ipaddress.IPv4Address(lab("RIC_E2_IP"))) if args.ric == "cluster" else "127.0.0.1"
    if not args.models.is_absolute() or len(list(args.models.glob("*.so"))) != 8:
        raise ValueError("use an absolute service-model directory containing the eight .so files")
    block = (
        "e2_agent = {\n"
        f"  near_ric_ip_addr = {json.dumps(address)};\n"
        f"  sm_dir = {json.dumps(str(args.models) + '/')};\n"
        "};"
    )
    if config["block_span"](text, "e2_agent"):
        text = config["replace_block"](text, "e2_agent", block)
    else:
        text = text.rstrip() + "\n\n" + block + "\n"
    if args.slicing:
        if int(lab("SD"), 16) != 1:
            raise ValueError("the worked configuration uses SDs 1, 2 and 3")
        sst = int(lab("SST"), 10)
        entries = ", ".join(f"{{ sst = {sst}; sd = {sd}; }}" for sd in (1, 2, 3))
        text = replace_one(text, r"snssaiList\s*=\s*\(\s*\{[^{}]+\}\s*\)", f"snssaiList = ({entries})")
    write(args.destination, text)
    print(f"PASS: E2 configuration staged for {address}:36421")


def stage_ue(args):
    text = replace_one(args.source.read_text(), r"\bnssai_sd\s*=\s*0x[0-9A-Fa-f]{6};",
                       f"nssai_sd = 0x{args.sd:06x};")
    write(args.destination, text)
    print(f"PASS: UE session configuration staged for SD {args.sd:06x}")


def stage_cluster(args):
    manifests = (args.directory / "ric.yaml").read_text()
    address = ipaddress.IPv4Address(lab("RIC_E2_IP"))
    node = lab("CORE_NODE_NAME")
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", node):
        raise ValueError("invalid Kubernetes node name")
    manifests = replace_one(manifests, r"(?<=kubernetes.io/hostname: )control-plane\b", node)
    manifests = replace_one(manifests, r"(?<=metallb.universe.tf/loadBalancerIPs: )[0-9.]+", str(address))
    configmaps = json.loads((args.directory / "configmaps.json").read_text())
    sitemap = runpy.run_path(str(HERE.parents[1] / "cloud/ric/sitemap.py"))
    ids = [{"gnb_id": lab("GNB_ID"), "name": lab("GNB_NAME")},
           {"gnb_id": lab("RFSIM_GNB_ID"), "name": lab("GNB_NAME") + "-rfsim"}]
    if len(sitemap["sites_map"]({"sites": ids})) != len(ids):
        raise ValueError("physical and simulated gNB IDs must differ")
    matches = [item for item in configmaps["items"] if item["metadata"]["name"] == "ric-sites"]
    if len(matches) != 1:
        raise ValueError("expected one ric-sites ConfigMap")
    matches[0]["data"] = sitemap["manifest"]({"sites": ids})["data"]
    write(args.directory / "lab-ric.yaml", manifests)
    write(args.directory / "lab-configmaps.json", json.dumps(configmaps, indent=2) + "\n")
    print(f"PASS: RIC manifest staged for {node}, {address}:36421/SCTP")


def slice_identity(config):
    sd = config.get("sd", 0)
    return int(config["sst"]), sd if isinstance(sd, int) else int(sd, 16)


def stage_core(args):
    import yaml

    sst = int(lab("SST"), 10)
    if int(lab("SD"), 16) != 1:
        raise ValueError("the worked configuration uses SDs 1, 2 and 3")
    for name in ("amf", "nssf"):
        key = f"{name}.yaml"
        obj = json.loads((args.directory / f"{name}.before.json").read_text())
        config = yaml.safe_load(obj["data"][key])
        if name == "amf":
            plmn = {"mcc": lab("MCC"), "mnc": lab("MNC")}
            entry, = [entry for entry in config["amf"]["plmn_support"] if entry["plmn_id"] == plmn]
            entries = entry["s_nssai"]
            slice_of = lambda entry: entry
        else:
            entries = config["nssf"]["sbi"]["client"]["nsi"]
            slice_of = lambda entry: entry["s_nssai"]
        baseline, = [entry for entry in entries if slice_identity(slice_of(entry)) == (sst, 1)]
        for sd in (2, 3):
            present = [entry for entry in entries if slice_identity(slice_of(entry)) == (sst, sd)]
            if len(present) > 1:
                raise ValueError(f"{name}: duplicate slice {sd}")
            if not present:
                new = dict(slice_of(baseline), sd=f"0x{sd:06x}")
                entries.append(new if name == "amf" else dict(baseline, s_nssai=new))
        after = yaml.safe_dump(config, sort_keys=False)
        metadata = {"resourceVersion": obj["metadata"]["resourceVersion"]}
        patch = {"metadata": metadata, "data": {key: after}}
        write(args.directory / f"{name}.patch.json", json.dumps(patch, indent=2) + "\n")
        write(args.directory / f"{name}.after.yaml", after)
        print(f"PASS: {name} slice entries staged for SDs 000001, 000002, 000003")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    gnb = commands.add_parser("gnb")
    gnb.add_argument("source", type=Path)
    gnb.add_argument("destination", type=Path)
    gnb.add_argument("--ric", choices=("local", "cluster"), required=True)
    gnb.add_argument("--models", type=Path, required=True)
    gnb.add_argument("--slicing", action="store_true")
    gnb.set_defaults(func=stage_gnb)
    ue = commands.add_parser("ue")
    ue.add_argument("source", type=Path)
    ue.add_argument("destination", type=Path)
    ue.add_argument("sd", type=int, choices=(1, 2, 3))
    ue.set_defaults(func=stage_ue)
    for name, func in (("cluster", stage_cluster), ("core", stage_core)):
        cmd = commands.add_parser(name)
        cmd.add_argument("directory", type=Path)
        cmd.set_defaults(func=func)
    args = parser.parse_args()
    try:
        args.func(args)
    except (KeyError, ValueError, OSError, ImportError) as exc:
        sys.exit(f"STOP: {exc}")


if __name__ == "__main__":
    os.umask(0o077)
    main()

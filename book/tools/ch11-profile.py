#!/usr/bin/env python3
"""Render review copies for Chapter 11. No SSH, sockets or live writes."""
import argparse
import base64
import importlib.util
import ipaddress
import json
import os
from pathlib import Path
import re
import runpy
import shlex
import sys


def env(name):
    value = os.environ.get(name)
    if not value:
        raise ValueError(f"set and export {name} from lab.env")
    return value


def ip(name):
    return str(ipaddress.IPv4Address(env(name)))


def initial_registry():
    endpoint = ip("HUB_ENDPOINT_IP")
    return {
        "core": {
            "wg_server_ip": ip("WG_SERVER_IP"),
            "wg_endpoint": f"{endpoint}:{int(env('WG_PORT'))}",
            "wg_interface_on_hub": "wg0",
            "wg_server_pubkey": "",
            "site_allowed_ips": env("HUB_TUNNEL_CIDR"),
            "admin_client_range": "10.200.0.180-10.200.0.191",
            "client_range": "10.200.0.192-10.200.0.250",
            "mcc": env("MCC"),
            "mnc": env("MNC"),
            "sst": int(env("SST")),
            "sd": env("SD"),
            "default_tac": int(env("TAC")),
            "default_dl_mhz": int(env("DL_FREQ_HZ")) / 1_000_000,
            "amf_n2_ip": ip("AMF_N2_IP"),
            "tcp_fallback": {"ssh": f"{endpoint}:22", "host_key": "",
                             "user": env("CH11_RELAY_USER"), "hub_port": 51822, "local_udp": 51821},
        },
        "sites": [], "nodes": [], "clients": [],
    }


def retarget_token():
    token = sys.stdin.read().strip()
    if not token.startswith("NETLABS5G1:"):
        raise ValueError("expected one NETLABS5G1 enrollment token on stdin")
    body = base64.urlsafe_b64decode(token.split(":", 1)[1]).decode()
    lines = body.splitlines()
    if not all(re.fullmatch(r"[A-Z][A-Z0-9_]*=[A-Za-z0-9.:/+=,_-]*", line) for line in lines):
        raise ValueError("unexpected token characters")
    fields = dict(line.split("=", 1) for line in lines)
    if len(fields) != len(lines) or fields.get("AMF_N2_IP") != ip("AMF_N2_IP"):
        raise ValueError("token AMF differs from lab.env, or token contains duplicate fields")
    # Site enrollment permits service routes to be passed separately on the command line.
    # Replace only the legacy monitoring addresses. Keep all allocated IDs and keys.
    fields.update(RIC_IP=ip("RIC_E2_IP"), NETLABS5G_OPS="http://" + ip("OPS_IP"),
                  LOKI_URL="http://" + ip("LOKI_IP") + ":3100",
                  PROBE_CORE_LAN="core=" + fields["WG_SERVER_IP"])
    return "NETLABS5G1:" + base64.urlsafe_b64encode(
        "\n".join(f"{key}={value}" for key, value in fields.items()).encode()
    ).decode()


def routed_profile():
    path = Path(__file__).with_name("ch02-site-profile.py")
    base = runpy.run_path(str(path))["profile"]
    values = base(dict(os.environ, SITE=env("HA_SITE"), TRANSPORT="lan"))
    routed = ipaddress.IPv4Network(env("SERVICE_ROUTED_CIDR"))
    pod = ipaddress.IPv4Network(env("HA_POD_CIDR"))
    mesh = ipaddress.IPv4Network(env("MESH_CIDR"))
    if (str(routed), str(pod), str(mesh)) != ("10.201.0.0/24", "10.245.0.0/16", "10.202.0.0/24"):
        raise ValueError("routed HA requires the ranges recognised by the kit's current rollout")
    ranges = [routed, pod, mesh]
    ranges.extend(ipaddress.IPv4Network(values[key]) for key in
                  ("UNDERLAY_CIDR", "SERVICE_CIDR", "WG_SUBNET", "INTERNET_POOL", "IMS_POOL"))
    if any(first.overlaps(second) for index, first in enumerate(ranges) for second in ranges[index + 1:]):
        raise ValueError("HA lab subnets overlap")
    primary = env("HA_PRIMARY_NODE")
    values.update(SITE_NAME=env("HA_SITE"), CP_NODE_NAME=primary, WORKER_NODE_NAME=primary,
                  POD_CIDR=str(pod), CLUSTER_LOCATION="campus", PLACEMENT="campus", TRANSPORT="wireguard",
                  RAN_NG_IP=values["WG_CLIENT_IP"], RAN_CAPTURE_IF="netlabs5g", UE_MTU="1340",
                  CP_PUBLIC_IP=ip("HUB_ENDPOINT_IP"), METALLB_ANNOUNCE="none",
                  METALLB_RANGE=f"{routed[240]}-{routed[250]}")
    for offset, key in enumerate(("AMF_N2_IP", "UPF_N3_IP", "IMS_UPF_N3_IP", "GRAFANA_IP", "OPS_IP",
                                  "LOKI_IP", "RIC_E2_IP", "BACKUP_MIRROR_IP", "PROMETHEUS_IP"), start=241):
        values[key] = str(routed[offset])
    return "\n".join(f"{key}={shlex.quote(value)}" for key, value in values.items())


def relay_unit():
    # Reuse the already reviewed host-service definition without running its migration CLI.
    path = Path(env("KIT")) / "cloud/tunnel-tcp/retire-cloud.py"
    return runpy.run_path(str(path))["relay_unit"](51822, int(env("WG_PORT"))).rstrip()


def members():
    return [
        ("HA_PRIMARY_NODE", "HA_PRIMARY_MESH_IP", "CORE_NODE_IP", "primary"),
        ("HA_GNB_NODE", "HA_GNB_MESH_IP", "CORE2_NODE_IP", "gnb-node"),
        ("HA_VOTER_NODE", "HA_VOTER_MESH_IP", "HA_VOTER_LAN_IP", "voter"),
    ]


def kit_names():
    template = Path(env("KIT")) / "cloud/k8s-base/ha/ha.example.json"
    values = {member["role"]: member["name"] for member in json.loads(template.read_text())["members"]}
    return " ".join(values[role] for _, _, _, role in members())


def mesh_registry(path):
    registry = json.loads(path.read_text())
    if registry.get("cluster_nodes"):
        raise ValueError("cluster_nodes already present; preserve its public identities")
    voter_endpoint, _ = registry["core"]["tcp_fallback"]["ssh"].rsplit(":", 1)
    if voter_endpoint != ip("HUB_ENDPOINT_IP"):
        raise ValueError("core.tcp_fallback.ssh host must match the announced voter endpoint")
    registry["cluster_nodes"] = [
        {"name": env(name), "role": role, "mesh_ip": ip(mesh),
         "lan_endpoint": f"{ip('HUB_ENDPOINT_IP' if role == 'voter' else lan)}:51830",
         "transport": "tcp" if role == "voter" else "udp",
         "mesh_pubkey": "", "ssh_host_key": ""}
        for name, mesh, lan, role in members()
    ]
    return registry


def ha_profile(voter_ready):
    result = {"endpoint": "api.netlabs5g.internal:7443", "haproxy_version": env("HA_HAPROXY_VERSION"),
              "pod_cidr": env("HA_POD_CIDR"), "mesh_interface": "netlabs-mesh", "members": []}
    for name, mesh, lan, role in members():
        row = {"name": env(name), "ip": ip(mesh), "lan_ip": ip(lan), "role": role}
        if role != "primary" and not voter_ready:
            row["lb"] = False
        result["members"].append(row)
    return result


def radio(args):
    path = Path(__file__).with_name("ch06-adapt-reference.py")
    spec = importlib.util.spec_from_file_location("chapter6", path)
    adapter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(adapter)
    source = args.reference.read_text()
    # The site's enrollment provides physical IDs. Pass simulation IDs separately.
    os.environ["NR_CELL_ID"] = env("NR_CELLID")
    os.environ["GNB_NAME"] = "gNB-" + env("SITE_NAME")
    os.environ["RAN_HOST_IP"] = ip("WG_CLIENT_IP")
    cell, _ = adapter.adapt(source, args.mode)
    cell = adapter.set_scalar(cell, "physCellId", str(int(env("PCI"))))
    if args.compliant_n1:
        if adapter.get(cell, "dl_frequencyBand") != "1" or adapter.get(cell, "ul_frequencyBand") != "1":
            raise ValueError("the compliant n1 tuple requires the n1 site template")
        for key, value in (("absoluteFrequencySSB", 432990), ("dl_absoluteFrequencyPointA", 432024),
                           ("ul_absoluteFrequencyPointA", 394024)):
            cell = adapter.set_scalar(cell, key, str(value))
    lines, invalid = adapter.check(cell, adapter.bands_module(), env("OAI_DIR"))
    print("\n".join(lines), file=sys.stderr)
    if invalid:
        raise ValueError("candidate configuration failed its waveform check")
    return cell.rstrip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("registry")
    commands.add_parser("names")
    commands.add_parser("routed")
    commands.add_parser("relay")
    commands.add_parser("token")
    mesh = commands.add_parser("mesh")
    mesh.add_argument("registry", type=Path)
    ha = commands.add_parser("ha")
    ha.add_argument("--joiners-ready", action="store_true")
    cell = commands.add_parser("radio")
    cell.add_argument("mode", choices=["radio", "rfsim"])
    cell.add_argument("reference", type=Path)
    cell.add_argument("--compliant-n1", action="store_true")
    args = parser.parse_args()
    if args.command == "names":
        print(kit_names())
    elif args.command == "routed":
        print(routed_profile())
    elif args.command == "relay":
        print(relay_unit())
    elif args.command == "token":
        print(retarget_token())
    elif args.command == "radio":
        print(radio(args))
    else:
        profiles = {"registry": initial_registry, "mesh": lambda: mesh_registry(args.registry),
                    "ha": lambda: ha_profile(args.joiners_ready)}
        print(json.dumps(profiles[args.command](), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError) as error:
        sys.exit(f"STOP: {error}")

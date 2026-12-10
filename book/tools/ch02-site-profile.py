#!/usr/bin/env python3
"""Print a non-secret kit profile from exported book variables. Never deploy it."""
import ipaddress
import os
import re
import shlex
import sys


def profile(e):
    def get(name):
        value = e.get(name, "")
        if not value or "\n" in value or "\r" in value:
            raise ValueError(f"missing or multiline variable: {name}")
        return value

    site = get("SITE")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,23}", site):
        raise ValueError("SITE must have 2–24 lowercase letters, digits or hyphens")
    transport = get("TRANSPORT")
    if transport not in ("lan", "wireguard"):
        raise ValueError("TRANSPORT must be lan or wireguard")
    if get("K8S_VERSION") != "1.30.14":
        raise ValueError("the kit pins Kubernetes 1.30.14")
    if get("SERVICE_CIDR") != "10.96.0.0/12":
        raise ValueError("cluster-init.sh does not override kubeadm's service subnet")
    nets = [ipaddress.ip_network(get(k)) for k in
            ("LAB_CIDR", "POD_CIDR", "SERVICE_CIDR", "WG_SUBNET", "INTERNET_POOL", "IMS_POOL")]
    if any(net.version != 4 or not net.is_private for net in nets):
        raise ValueError("this chapter requires private IPv4 networks")
    if any(a.overlaps(b) for i, a in enumerate(nets) for b in nets[i + 1:]):
        raise ValueError("LAN, pod, service, tunnel and UE networks must not overlap")
    if nets[3].prefixlen != 24:
        raise ValueError("the WireGuard templates require a /24 tunnel subnet")
    tunnel_ips = [ipaddress.ip_address(get(k)) for k in ("WG_SERVER_IP", "WG_CLIENT_IP")]
    if len(set(tunnel_ips)) != 2 or any(address not in nets[3] or address in
            (nets[3].network_address, nets[3].broadcast_address) for address in tunnel_ips):
        raise ValueError("tunnel endpoints must be distinct usable addresses inside WG_SUBNET")
    if not 1 <= int(get("WG_PORT")) <= 65535:
        raise ValueError("WG_PORT must be between 1 and 65535")
    lo, hi = map(ipaddress.ip_address, get("METALLB_RANGE").split("-"))
    if lo not in nets[0] or hi not in nets[0] or lo > hi:
        raise ValueError("METALLB_RANGE must be an ordered range inside LAB_CIDR")
    fixed = [ipaddress.ip_address(get(k)) for k in
             ("CORE_NODE_IP", "CORE2_NODE_IP", "LAB_GW")]
    if any(lo <= address <= hi for address in fixed):
        raise ValueError("MetalLB overlaps a router or node address")
    dhcp_lo, dhcp_hi = [ipaddress.ip_address(get(k)) for k in ("LAB_DHCP_START", "LAB_DHCP_END")]
    if dhcp_lo not in nets[0] or dhcp_hi not in nets[0] or dhcp_lo > dhcp_hi:
        raise ValueError("DHCP interval must be ordered and inside LAB_CIDR")
    if max(lo, dhcp_lo) <= min(hi, dhcp_hi):
        raise ValueError("DHCP overlaps METALLB_RANGE")
    for k in ("CORE_NODE_IP", "CORE2_NODE_IP", "RAN_HOST_IP", "UE_HOST_IP", "WORKSTATION_IP", "LAB_GW"):
        address = ipaddress.ip_address(get(k))
        if dhcp_lo <= address <= dhcp_hi:
            raise ValueError(f"DHCP overlaps fixed address {k}")
    for k in ("AMF_N2_IP", "UPF_N3_IP", "IMS_UPF_N3_IP"):
        if not lo <= ipaddress.ip_address(get(k)) <= hi:
            raise ValueError(f"{k} is outside METALLB_RANGE")
    announce = get("METALLB_ANNOUNCE")
    if announce not in ("l2", "none"):
        raise ValueError("METALLB_ANNOUNCE must be l2 or none")
    result = dict(SITE_NAME=site, TRANSPORT=transport, UNDERLAY_CIDR=get("LAB_CIDR"),
                  CP_NODE_NAME=get("CORE_NODE_NAME"), CP_NODE_IP=get("CORE_NODE_IP"),
                  WORKER_NODE_NAME=get("CORE_NODE_NAME"), WORKER_NODE_IP=get("CORE_NODE_IP"),
                  CP_PUBLIC_IP=e.get("CP_PUBLIC_IP", ""))
    for k in ("POD_CIDR", "SERVICE_CIDR", "METALLB_RANGE", "METALLB_ANNOUNCE",
              "AMF_N2_IP", "UPF_N3_IP", "IMS_UPF_N3_IP", "IMS_DNS_CLUSTER_IP",
              "WG_SUBNET", "WG_SERVER_IP", "WG_CLIENT_IP", "WG_PORT"):
        result[k] = get(k)
    # The stock L2Advertisement selects this label even on a local, physical server.
    result["CLUSTER_LOCATION"] = "cloud"
    result["RAN_NG_IP"] = get("WG_CLIENT_IP") if transport == "wireguard" else get("RAN_HOST_IP")
    result["RAN_CAPTURE_IF"] = "wg0" if transport == "wireguard" else get("RAN_IF")
    result["GNB_SERIALS"] = get("SDR_SERIAL")
    for k in ("MCC", "MNC", "TAC", "SST", "SD", "INTERNET_POOL", "INTERNET_GW",
              "IMS_POOL", "IMS_GW", "UE_MTU"):
        result[k] = get(k)
    result["UE_DNS"] = get("LAB_DNS")
    result["UE_DNS_SECONDARY"] = get("LAB_DNS")
    result["ADMIN_SSH_SOURCES"] = get("WORKSTATION_IP") + "/32"
    result["PUBLIC_WEB"] = "0"
    result["PUBLIC_TCP_PORTS"] = ""
    if transport == "wireguard":
        if not result["CP_PUBLIC_IP"]:
            raise ValueError("WireGuard requires CP_PUBLIC_IP; obtain the endpoint from its operator")
        if result["UE_MTU"] != "1340":
            raise ValueError("this chapter's WireGuard budget requires UE_MTU=1340")
    return result


if __name__ == "__main__":
    try:
        values = profile(os.environ)
    except ValueError as error:
        sys.exit(f"STOP: {error}")
    print("# Generated by book/tools/ch02-site-profile.py; no private keys or SIM secrets.")
    for key, value in values.items():
        print(f"{key}={shlex.quote(value)}")

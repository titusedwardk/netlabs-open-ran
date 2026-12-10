#!/usr/bin/env python3
"""Render the chapter's n1/52-PRB cell from exported lab.env; never open a radio.

Usage: python3 ch06-render.py NEW_CONFIG_FILE
Refuses overwrites, unsupported waveform tuples, invalid identities and serial placeholders.
"""
import ipaddress
import os
from pathlib import Path
import re
import runpy
import string
import sys


def env(name):
    value = os.environ.get(name, "")
    if not value:
        raise ValueError(f"export {name} from ~/lab.env first")
    return value


def integer(name, low, high, base=10):
    value = int(env(name), base)
    if not low <= value <= high:
        raise ValueError(f"{name} outside supported range")
    return value


def quoted(value):
    if any(c in value for c in ('"', '\\', '\n', '\r', '\x00')):
        raise ValueError("unsafe character in a configuration string")
    return value


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("site template changed; review the chapter transformations")
    return text.replace(old, new, 1)


def render():
    kit = Path(env("KIT"))
    waveform = tuple(env(k) for k in ("NR_BAND", "DUPLEX", "SCS_KHZ", "NUMEROLOGY", "N_PRB", "SAMPLE_RATE"))
    if waveform != ("1", "FDD", "15", "0", "52", "15360000"):
        raise ValueError("this renderer supports only the documented n1 FDD 52-PRB waveform")
    if integer("UL_OFFSET_HZ", -1000000000, 0) != -190000000:
        raise ValueError("n1 needs UL_OFFSET_HZ=-190000000")
    compute = runpy.run_path(str(kit / "ran/site/nr-arfcn.py"))["compute"]
    centre = integer("DL_FREQ_HZ", 2110000000, 2170000000)
    # The kit checks the occupied grid only. Also bound the nominal 10 MHz channel.
    # This is still not a channel-raster, emissions-mask or authorisation validator.
    if centre - 5000000 < 2110000000 or centre + 5000000 > 2170000000:
        raise ValueError("nominal 10 MHz downlink channel extends outside band n1")
    freq = compute(centre / 1e6)
    if round(freq["DL_CENTER_MHZ"] * 1e6) != int(env("DL_FREQ_HZ")):
        raise ValueError("DL_FREQ_HZ must equal the calculator's snapped DL_CENTER_MHZ")
    for name in ("SSB_ARFCN", "DL_POINTA_ARFCN", "UL_POINTA_ARFCN"):
        if int(env(name)) != freq[name]:
            raise ValueError(f"{name} disagrees with the frequency calculator")
    if integer("CORESET0_INDEX", 0, 15) != 7 or integer("SSB_SUBCARRIER_OFFSET", 0, 31) != 0:
        raise ValueError("retain CORESET0_INDEX=7 and SSB_SUBCARRIER_OFFSET=0 for this cell")
    family = env("SDR_TYPE")
    if family not in ("bladerf", "usrp", "lime"):
        raise ValueError("SDR_TYPE must be bladerf, usrp or lime")
    serial = env("SDR_SERIAL")
    if "CHANGE_ME" in serial or not re.fullmatch(r"[A-Za-z0-9]+", serial):
        raise ValueError("discover and store the real SDR_SERIAL privately")
    default_addr = f"libusb: serial={serial}" if family == "bladerf" else f"serial={serial}"
    addr = quoted(os.environ.get("SDR_ADDRS") or default_addr)
    clock = os.environ.get("SDR_CLOCK_SRC", "internal")
    timing = os.environ.get("SDR_TIME_SRC", "internal")
    if clock not in ("internal", "external", "gpsdo") or timing not in ("internal", "external", "gpsdo"):
        raise ValueError("unsupported clock/time source name")
    if family != "usrp" and (clock != "internal" or timing != "internal"):
        raise ValueError("external clock/time mapping is only documented here for UHD")
    transport = env("TRANSPORT")
    if transport not in ("lan", "wireguard"):
        raise ValueError("unsupported TRANSPORT")
    bind = env("RAN_HOST_IP" if transport == "lan" else "WG_CLIENT_IP")
    ipaddress.IPv4Address(bind)
    ipaddress.IPv4Address(env("AMF_N2_IP"))
    prefix = integer("LAB_PREFIX", 1, 32) if transport == "lan" else ipaddress.ip_network(env("WG_SUBNET")).prefixlen
    mcc, mnc = env("MCC"), env("MNC")
    if not re.fullmatch(r"[0-9]{3}", mcc) or not re.fullmatch(r"[0-9]{2,3}", mnc):
        raise ValueError("MCC/MNC digit lengths are invalid")
    name = env("GNB_NAME")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
        raise ValueError("GNB_NAME must use letters, digits, dot, underscore or hyphen")
    values = dict(
        GNB_NAME=name, GNB_ID=hex(integer("GNB_ID", 0, (1 << 22) - 1, 0)),
        TAC=integer("TAC", 1, 0xFFFFFD), MCC_NUM=int(mcc), MNC_NUM=int(mnc), MNC_LEN=len(mnc),
        SST=integer("SST", 0, 255), SD_NUM=integer("SD", 0, 0xFFFFFE, 16),
        NR_CELLID=integer("NR_CELL_ID", 0, (1 << 36) - 1), PCI=integer("PCI", 0, 1007),
        SSB_ARFCN=freq["SSB_ARFCN"], DL_POINTA_ARFCN=freq["DL_POINTA_ARFCN"],
        UL_POINTA_ARFCN=freq["UL_POINTA_ARFCN"], AMF_N2_IP=env("AMF_N2_IP"),
        WG_CLIENT_IP=bind, SDR_ADDRS=addr, RFSIM_PORT=4043, RIC_IP=env("RIC_E2_IP"),
    )
    text = string.Template((kit / "ran/site/gnb-site.conf.tmpl").read_text()).substitute(values)
    # The template uses a tunnel /24. Map it explicitly to this lab's bind address/prefix.
    if text.count(f'"{bind}/24"') != 2:
        raise ValueError("site template changed: expected two local bind addresses")
    text = text.replace(f'"{bind}/24"', f'"{bind}/{prefix}"')
    # Optional service features belong to later chapters; do not import their private runtime state.
    text, count = re.subn(r"\ne2_agent = \{.*?\n\};", "", text, flags=re.S)
    if count != 1:
        raise ValueError("site template changed: expected one optional E2 block")
    text = re.sub(r'^\s*(?:#.*|//.*)\n', '', text, flags=re.M)
    text, count = re.subn(r'^\s*pws_file\s*=.*\n', '', text, flags=re.M)
    if count != 1:
        raise ValueError("site template changed: expected one optional PWS path")
    text = replace_once(text, '    do_CSIRS', '    enable_sdap = 1;\n    do_CSIRS')
    for key, value in (
        ("tx_amp_backoff_dB", integer("TX_BACKOFF_DB", 0, 90)),
        ("att_tx", integer("TX_ATT", 0, 100)),
        ("max_rxgain", integer("RX_GAIN", 0, 120)),
    ):
        text, count = re.subn(rf"(\b{key}\s*=\s*)[^;]+;", rf"\g<1>{value};", text)
        if count != 1:
            raise ValueError(f"template changed: expected one {key}")
    text = replace_once(text, 'clock_src = "internal";', f'clock_src = "{clock}";\n  time_src = "{timing}";')
    if "${" in text:
        raise ValueError("unresolved placeholder in generated configuration")
    return "# Chapter 6: generated from ~/lab.env; keep private (contains a board selector).\n" + text


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError("usage: ch06-render.py NEW_CONFIG_FILE")
        result = render()
        dest = Path(sys.argv[1])
        dest.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as stream:
            stream.write(result)
        print("PASS: physical-cell configuration rendered; no radio opened")
    except (ValueError, KeyError, OSError) as exc:
        sys.exit(f"STOP: {exc}")

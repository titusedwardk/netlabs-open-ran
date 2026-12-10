#!/usr/bin/env python3
"""Prepare a reviewable UHD/Lime copy of kit 5g-up; never execute it.

Usage: python3 ch06-launcher.py NEW_DIRECTORY
The destination contains scripts/5g-up.sh and scripts/5g-down.sh. bladeRF uses
the original kit launcher. This is a source adaptation, not hardware validation.
"""
import os
from pathlib import Path
import re
import sys


def replace_region(text, start, end, replacement):
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError("kit launcher changed; review its source before adapting")
    a, b = text.index(start), text.index(end)
    return text[:a] + replacement + text[b:]


def replace_line(text, pattern, replacement):
    text, count = re.subn(pattern, lambda match: replacement, text, flags=re.M)
    if count != 1:
        raise ValueError("kit launcher changed; expected one matching assignment")
    return text


def main():
    if len(sys.argv) != 2 or os.environ.get("SDR_TYPE") not in ("usrp", "lime"):
        raise ValueError("usage: export SDR_TYPE=usrp or lime; ch06-launcher.py NEW_DIRECTORY")
    kit = Path(os.environ["KIT"])
    text = (kit / "ran/scripts/5g-up.sh").read_text()
    text = replace_region(text, "# Either bladeRF x40", 'GNB_SERIAL=""', "# Board selection is supplied by this chapter's reviewed configuration.\n")
    text = replace_region(text, "# E2 agent:", "# With autostart", "# Chapter 6 uses the E2-disabled build from Chapter 4.\nE2_ARGS=()\n\n")
    text = replace_region(text, "# 3. The gNB bladeRF", "# 4. Clean slate", '''# 3. UHD/Lime: hardware identity, images and clock were checked by the human.
# No bladeRF discovery/version command belongs on these paths.
if [ "$RFSIM" = 1 ]; then
  RF_ARGS=(--rfsim)
else
  case "${SDR_TYPE:-}" in
    usrp)
      RF_ADDR="${SDR_ADDRS:-serial=${SDR_SERIAL:?source ~/lab.env}}"
      [ -z "$GNB_SERIAL" ] || RF_ADDR="serial=$GNB_SERIAL"
      RF_ARGS=(--RUs.[0].sdr_addrs "$RF_ADDR") ;;
    lime)
      [ -z "$GNB_SERIAL" ] || die "this Lime backend ignores --serial; connect only the intended board"
      [ -r "${LIME_RF_CONFIG:-}" ] || die "LIME_RF_CONFIG must name a reviewed LimeSuite register file"
      RF_ARGS=(--rf-config-file "$LIME_RF_CONFIG") ;;
    *) die "adapted launcher requires SDR_TYPE=usrp or lime" ;;
  esac
  RF_ARGS+=(--RUs.[0].att_tx "$TX_ATT" --RUs.[0].max_rxgain "$RXGAIN")
fi

''')
    if re.search(r'^  REPO=.+$', text, re.M):
        # The private launcher reads the bundled release from bootstrap.sh.
        text = replace_line(text, r'^  REPO=.+$', '  REPO="${KIT:?source ~/lab.env first}"')
    text = replace_line(text, r'^WG_ENDPOINT=.+$', 'WG_ENDPOINT="${CP_PUBLIC_IP:-}:${WG_PORT:-51820}"')
    text = replace_line(text, r'^CELL_TXT=.+$', 'CELL_TXT="${DL_FREQ_HZ:?} Hz, PLMN $MCC/$MNC, PCI ${PCI:?}"')
    if text.count('TX gain $((73 - TX_ATT))') != 1:
        raise ValueError("kit launcher changed; review the driver gain banner")
    text = text.replace('TX gain $((73 - TX_ATT))', 'TX setting $TX_ATT (driver units)')
    # Chapter 6 defines RAN_CAPTURE_IF from lab.env's discovered RAN_IF for the LAN.
    # Require that bridge explicitly; never fall back to a historical tunnel here.
    text = replace_line(text, r'^CAP_IF=.+$', 'CAP_IF="${RAN_CAPTURE_IF:?source the Chapter 6 lab.env settings}"')
    text = '#!/usr/bin/env bash\n# Chapter 6 adaptation: review against the original before use.\n' + '\n'.join(text.splitlines()[1:]) + '\n'
    dest = Path(sys.argv[1])
    dest.mkdir(mode=0o700)  # Never overwrite an earlier reviewed copy.
    (dest / "scripts").mkdir(mode=0o700)
    (dest / "scripts/5g-up.sh").write_text(text)
    (dest / "scripts/5g-down.sh").write_text((kit / "ran/scripts/5g-down.sh").read_text())
    for p in (dest / "scripts").iterdir():
        p.chmod(0o700)
    print("PASS: launcher copies prepared; review and bash -n required; nothing started")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError) as exc:
        sys.exit(f"STOP: {exc}")

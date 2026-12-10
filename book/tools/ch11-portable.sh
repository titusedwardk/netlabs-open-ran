#!/usr/bin/env bash
# Stage a Docker-only copy of the portable test, addressed to this lab.
set -euo pipefail
umask 077
if [[ ${1:-} != --live-amf-ok || ! -f ${OAI_BUNDLE:-} ]]; then
    printf 'Usage: set OAI_BUNDLE, then pass --live-amf-ok after the core quiet-window check\n' >&2
    exit 2
fi
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
mkdir -p "$stage/ran/oai/portable" "$stage/ran/site"
cp "$KIT/ran/oai/portable/"{SHA256SUMS,test-distros.sh,test-in-container.sh,test-helpers.sh,cluster-common.sh} "$stage/ran/oai/portable/"
cp "$KIT/ran/site/"{gnb-site.conf.tmpl,render-gnb-conf.sh,nr-arfcn.py} "$stage/ran/site/"
python3 - "$stage/ran/oai/portable/test-in-container.sh" <<'PY'
import ipaddress
import os
from pathlib import Path
import re
import sys

target = Path(sys.argv[1])
text = target.read_text()
for field, variable in (
    ("AMF_N2_IP", "AMF_N2_IP"),
    ("RIC_IP", "CH11_NO_RIC_IP"),
):
    matches = re.findall(rf"(?m)^{field}=([0-9.]+)$", text)
    if len(matches) != 1:
        raise SystemExit(f"portable test assignment for {field} changed; review the source")
    old = re.compile(r"(?<![\d.])" + re.escape(matches[0]) + r"(?![\d.])")
    text, count = old.subn(str(ipaddress.IPv4Address(os.environ[variable])), text)
    if count != 2:
        raise SystemExit("portable test addresses changed; review the source before staging")
target.write_text(text)
PY
shift
bash "$stage/ran/oai/portable/test-distros.sh" --live-amf-ok --docker "$OAI_BUNDLE" "$@"

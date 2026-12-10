#!/usr/bin/env bash
# Render the per-site OAI gNB config from a site env file.
#   ran/site/render-gnb-conf.sh [/etc/netlabs5g/site.env] [out.conf]      (default: stdout)
# Needs in the env: SITE_NAME WG_CLIENT_IP AMF_N2_IP MCC MNC SST SD TAC GNB_ID NR_CELLID PCI DL_MHZ
# Optional:         GNB_NAME (gNB-<site>) GNB_SERIAL (bladeRF serial, informational: 5g-up selects the board)
#                   RFSIM_PORT (4043), RIC_IP (10.10.0.247)
set -euo pipefail
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
ENV=${1:-/etc/netlabs5g/site.env}; OUT=${2:-}
[ -r "$ENV" ] || { echo "cannot read $ENV" >&2; exit 1; }
set -a; . "$ENV"; set +a
export $(python3 "$HERE/nr-arfcn.py" "$DL_MHZ")          # SSB_ARFCN DL_POINTA_ARFCN UL_POINTA_ARFCN GSCN ...
export MCC_NUM=$((10#$MCC)) MNC_NUM=$((10#$MNC)) MNC_LEN=${#MNC} SD_NUM=$((16#$SD))
export GNB_NAME=${GNB_NAME:-gNB-$SITE_NAME} RFSIM_PORT=${RFSIM_PORT:-4043}
export RIC_IP=${RIC_IP:-10.10.0.247}
export SDR_ADDRS=${GNB_SERIAL:+libusb: serial=$GNB_SERIAL}
python3 - "$HERE/gnb-site.conf.tmpl" "${OUT:-/dev/stdout}" <<'EOF'
import os, string, sys
t = string.Template(open(sys.argv[1]).read())
try:
    out = t.substitute(os.environ)
except KeyError as e:
    sys.exit(f"render-gnb-conf: {e.args[0]} is not set")
open(sys.argv[2], "w").write(out)
EOF

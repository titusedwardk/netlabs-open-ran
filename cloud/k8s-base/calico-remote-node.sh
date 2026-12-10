#!/usr/bin/env bash
# Operator laptop. Shows only the proposed address-detection diff. --apply rolls calico-node: approval required.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
exec python3 "$HERE/calico-remote-node.py" "$@"

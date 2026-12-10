#!/usr/bin/env bash
# Distributed hubs only; campus-setup.sh remains the existing single-node setup.
set -euo pipefail
set +x
HERE=$(cd "$(dirname "$0")" && pwd)
exec python3 "$HERE/hub-setup.py" "$@"

#!/usr/bin/env bash
# Read-only local/cluster checks; no mutation flags.
set -euo pipefail
set +x
umask 077
HERE=$(cd "$(dirname "$0")" && pwd)
exec python3 -B "$HERE/check.py" "$@"

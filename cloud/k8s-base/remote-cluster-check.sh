#!/usr/bin/env bash
# Read-only laptop audit. Checks scheduling and critical DaemonSets using live objects, never patches vendor DSs.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
exec python3 "$HERE/remote-cluster-check.py" "$@"

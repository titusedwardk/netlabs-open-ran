#!/usr/bin/env bash
# Preview is the default. Python uses only the host standard library.
set -euo pipefail
set +x
umask 077
HERE=$(cd "$(dirname "$0")" && pwd)
exec python3 -B "$HERE/cp_join.py" "$@"

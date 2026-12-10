#!/usr/bin/env bash
# Operator entry point; preview by default. No SSH fallback or implicit context.
set -euo pipefail
set +x
HERE=$(cd "$(dirname "$0")" && pwd)
exec python3 "$HERE/migrate-pvc.py" "$@"

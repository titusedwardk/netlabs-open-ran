#!/usr/bin/env bash
set -euo pipefail
set +x
HERE=$(cd "$(dirname "$0")" && pwd)
exec python3 "$HERE/manage.py" uninstall "$@"

#!/usr/bin/env bash
# Operator laptop: one workload per invocation, preview by default. No core/IMS controllers in the allow-list.
set -euo pipefail
set +x
HERE=$(cd "$(dirname "$0")" && pwd)
exec python3 "$HERE/move-to-remote.py" "$@"

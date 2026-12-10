#!/usr/bin/env bash
# Helm post-renderer: stdin/stdout only, no cluster or host mutation.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
exec python3 "$HERE/../k8s-base/placement.py" - --placement distributed

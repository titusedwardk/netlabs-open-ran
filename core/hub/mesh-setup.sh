#!/usr/bin/env bash
# Offline preview by default. Mutation modes are local root only; never contacts other nodes.
set -euo pipefail
set +x
HERE=$(cd "$(dirname "$0")" && pwd)
NODE=${1:?usage: mesh-setup.sh NODE [--apply|--collect-keys]}; shift
exec python3 "$HERE/mesh-reconcile.py" "${NETLABS5G_REGISTRY:-$HERE/../../sites/registry.json}" "$NODE" "$@"

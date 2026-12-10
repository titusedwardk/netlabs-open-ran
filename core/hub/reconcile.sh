#!/usr/bin/env bash
# Local hub only. Preview is offline; --apply runs on the selected hub as root.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
HUB=${1:?usage: reconcile.sh HUB [--apply]}; shift
REGISTRY=${NETLABS5G_REGISTRY:-$HERE/../../sites/registry.json}
if [ "${1:-}" != --apply ]; then exec python3 "$HERE/reconcile.py" "$REGISTRY" "$HUB" "$@"; fi
if python3 -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1])).get("distributed_hubs") else 1)' "$REGISTRY"; then
  exec python3 "$HERE/hub-setup.py" "$HUB" --registry "$REGISTRY" --apply
fi
[ "$EUID" = 0 ] || { echo 'run locally as root' >&2; exit 1; }
IF=$(python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); print(r["core" if sys.argv[2]=="cloud" else "campus_hub"]["wg_interface_on_hub"])' "$REGISTRY" "$HUB")
# Reuse the existing no-NAT forwarding, client filtering and persistence helper.
WG_PEER_MONITORING=1 WG_HUB_KIND=$HUB WG_HUB_IF=$IF bash "$HERE/wg-hub.sh" setup
exec 9>/run/netlabs5g-wg-hub.lock
flock -x 9
python3 "$HERE/reconcile.py" "$REGISTRY" "$HUB" --apply --interface "$IF"

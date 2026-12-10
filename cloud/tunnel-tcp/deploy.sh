#!/usr/bin/env bash
# Deploy / update the hub end of the TCP tunnel fallback (namespace tunnel, host network on the control-plane).
#   cloud/tunnel-tcp/deploy.sh            apply + check the relay listens on the hub's 127.0.0.1:51822
# Sites: sudo netlabs5g-site tunnel-tcp on   then authorize the key it prints:  cloud/tunnel-tcp/authorize.sh SITE 'ssh-ed25519 ...'
# Nothing here touches the hub's WireGuard, the core or any cell.
set -euo pipefail
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd); REPO=$(cd "$HERE/../.." && pwd)
if [ "${PLACEMENT:-cloud}" = distributed ]; then
  echo 'Distributed mode keeps the TCP relay as a host service. Use retire-cloud.py and Chapter 11 for a reviewed hand-back to a voter pod.' >&2
  exit 2
fi
HUB=${NETLABS5G_HUB:-control-plane}
if command -v kubectl >/dev/null && kubectl version --request-timeout=3s >/dev/null 2>&1; then k() { kubectl "$@"; }
else k() { ssh "$HUB" "$(printf "%q " kubectl "$@")"; }; fi
. "$REPO/cloud/k8s-base/deploy-common.sh"

say() { printf '\033[1;32m[tunnel-tcp]\033[0m %s\n' "$*"; }

say "offline tests"
python3 -m unittest discover -s "$REPO/ran/site/tests" -p 'test_tcp_tunnel.py' >/dev/null 2>&1 || { echo "tests failed" >&2; exit 1; }
HASH=$(sha256sum "$REPO/ran/site/udp_over_tcp.py" | cut -c1-12)
printf '{"apiVersion":"v1","kind":"Namespace","metadata":{"name":"tunnel","labels":{"app.kubernetes.io/part-of":"netlabs5g"}}}' | k apply -f - >/dev/null
python3 - "$REPO/ran/site/udp_over_tcp.py" <<'PY' | k apply -f - | sed 's/^/  /'
import json, pathlib, sys
print(json.dumps({"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": "udp-over-tcp", "namespace": "tunnel"},
                  "data": {"udp_over_tcp.py": pathlib.Path(sys.argv[1]).read_text()}}))
PY
site_manifest "$HERE/relay.yaml" | sed "s/__CONFIG_HASH__/$HASH/" | k apply -f - | sed 's/^/  /'
k -n tunnel rollout status deploy/udp-over-tcp --timeout=120s | sed 's/^/  /'
ssh "$HUB" 'ss -Htln "sport = :51822"' | grep -q '127.0.0.1:51822' && say "relay listening on the hub's 127.0.0.1:51822" \
  || { echo "relay not listening on 127.0.0.1:51822" >&2; exit 1; }
say "authorized tunnel keys:"; "$HERE/authorize.sh" --list | sed 's/^/  /'

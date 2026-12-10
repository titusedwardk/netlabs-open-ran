#!/usr/bin/env bash
# Deploy / update the cloud near-RT RIC (namespace ric). Idempotent; safe to re-run.
#   cloud/ric/deploy.sh            tests -> build on the control-plane (skipped when already built) -> manifests -> verify
#   cloud/ric/deploy.sh --no-build apply only (the build directory must exist on the control-plane)
#   cloud/ric/deploy.sh --sites    only refresh ConfigMap ric-sites from sites/registry.json (after site-admin add/remove)
#   cloud/ric/deploy.sh --verify   checks only
#   cloud/ric/deploy.sh --render DIR   write the manifests to DIR and exit (no cluster, no build)
#   PLACEMENT=distributed cloud/ric/deploy.sh --build   checked primary-only build + apply
# Result: E2 listens on 10.10.0.247:36421/SCTP (the sites' near_ric_ip_addr); metrics on ric/nearrt-ric-metrics:9590.
# Nothing here touches the core or any cell. Stop the RIC:  kubectl -n ric scale deploy/nearrt-ric --replicas=0
set -euo pipefail
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd); REPO=$(cd "$HERE/../.." && pwd)
REQUESTED_PLACEMENT=${PLACEMENT:-cloud}
HUB=${NETLABS5G_HUB:-control-plane}
say() { printf '\033[1;32m[ric]\033[0m %s\n' "$*"; }
# shellcheck source=ran/ric/cluster/ric-id.sh
. "$REPO/ran/ric/cluster/ric-id.sh"
MODE=all; RENDER=""; DISTRIBUTED_BUILD=0
case "${1:-}" in
  "") ;; --no-build) MODE=apply ;; --sites) MODE=sites ;; --verify) MODE=verify ;;
  --render) MODE=render; RENDER=${2:?--render needs a directory} ;;
  --build) DISTRIBUTED_BUILD=1 ;;
  *) echo "usage: deploy.sh [--build | --no-build | --sites | --verify | --render DIR]" >&2; exit 2 ;;
esac

distributed_build() {
  # Validate the same primary-only Job before the existing runner creates it.
  python3 "$REPO/ran/ric/cluster/cluster-job.py" ric-build-preview ubuntu:22.04 "$RIC_ID" \
    | python3 "$REPO/cloud/k8s-base/placement.py" --job-json --placement distributed \
    | k create --dry-run=server -f - >/dev/null
  (
    # cluster-common.sh supports local transport. Inject an explicit context into
    # its kubectl boundary, without editing the shared runner or exporting keys.
    _RIC_REAL_KUBECTL=$(command -v kubectl)
    _RIC_BUILD_CONTEXT=${NETLABS5G_CONTEXT:-campus}
    export _RIC_REAL_KUBECTL _RIC_BUILD_CONTEXT
    kubectl() { "$_RIC_REAL_KUBECTL" --context "$_RIC_BUILD_CONTEXT" --request-timeout=20s "$@"; }
    export -f kubectl
    NETLABS5G_HUB=local PLACEMENT=distributed "$REPO/ran/ric/cluster/build-in-cluster.sh"
  )
}

# v1 List of the generated ConfigMaps (kubectl reads a stream starting with '{' as JSON)
configmaps() { python3 - "$HERE" "$REPO/sites/registry.json" <<'PY'
import json, pathlib, sys
here, registry = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
sys.path.insert(0, str(here)); import sitemap
def cm(name, files): return {"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": name, "namespace": "ric"},
                             "data": {f: (here / f).read_text() for f in files}}
items = [cm("ric-scripts", ["ric-run.sh", "xapp-loop.sh"]), cm("ric-exporter", ["ric_exporter.py"]),
         sitemap.manifest(json.load(open(registry)))]
print(json.dumps({"apiVersion": "v1", "kind": "List", "items": items}))
PY
}
RIC_ID=$(ric_id "$REPO")
CONFIG_HASH=$(cat "$HERE/ric-run.sh" "$HERE/xapp-loop.sh" "$HERE/ric_exporter.py" | sha256sum | cut -c1-12)
manifests() { python3 "$REPO/cloud/k8s-base/placement.py" "$HERE/ric.yaml" | sed -e "s/__RIC_ID__/$RIC_ID/g" -e "s/__CONFIG_HASH__/$CONFIG_HASH/g"; }

if [ "$MODE" = render ]; then
  mkdir -p "$RENDER"; manifests > "$RENDER/ric.yaml"; configmaps > "$RENDER/configmaps.json"
  say "rendered build $RIC_ID to $RENDER"; exit 0
fi
if [ "$REQUESTED_PLACEMENT" = distributed ] && [ "$MODE" = all ] && [ "$DISTRIBUTED_BUILD" = 0 ]; then
  echo 'PREVIEW: use --render DIR to inspect primary-only RIC, then --build for a checked build/apply or --no-build for a staged build. See Chapter 10.' >&2
  exit 1
fi
if [ "$REQUESTED_PLACEMENT" = distributed ]; then
  if [ "$MODE" != verify ] && [ "$EUID" -ne 0 ]; then echo 'Distributed apply requires root on a prepared campus node.' >&2; exit 1; fi
  k() { kubectl --context "${NETLABS5G_CONTEXT:-campus}" --request-timeout=20s "$@"; }
  k get nodes -o json | python3 "$REPO/cloud/monitoring/distributed/deploy.py" --check-nodes
  export PLACEMENT=distributed
else
  if command -v kubectl >/dev/null && kubectl version --request-timeout=3s >/dev/null 2>&1; then k() { kubectl "$@"; }
  else k() { ssh "$HUB" "$(printf "%q " kubectl "$@")"; }; fi
  . "$REPO/cloud/k8s-base/deploy-common.sh"
fi
if [ "$MODE" = sites ]; then
  if [ "$REQUESTED_PLACEMENT" = distributed ]; then
    configmaps | k apply --dry-run=server -f - >/dev/null
  fi
  configmaps | python3 -c 'import json,sys; l=json.load(sys.stdin); l["items"]=[i for i in l["items"] if i["metadata"]["name"]=="ric-sites"]; print(json.dumps(l))' | k apply -f - >/dev/null
  say "ric-sites updated (the exporter re-reads it within about a minute)"; exit 0
fi

verify() {
  say "verify"
  k -n ric rollout status deploy/nearrt-ric --timeout=300s | sed 's/^/  /'
  k -n ric get svc nearrt-ric-e2 -o jsonpath='  E2 service: {.status.loadBalancer.ingress[0].ip}:{.spec.ports[0].port}/{.spec.ports[0].protocol}{"\n"}'
  k -n ric logs deploy/nearrt-ric -c ric --tail=40 | grep -E 'IP Address|SETUP-REQUEST|disconnected' | sed 's/^/  ric: /' || true
  k -n ric exec deploy/nearrt-ric -c exporter -- python3 -c '
import urllib.request
for l in urllib.request.urlopen("http://127.0.0.1:9590/metrics", timeout=10).read().decode().splitlines():
    if l.startswith(("netlabs5g_e2_node_connected", "netlabs5g_ran_cell_ues", "netlabs5g_ric_e2_associations", "netlabs5g_ric_xapp_db_up")): print("  " + l)' || true
  say "Prometheus target (job ric) appears after cloud/monitoring/deploy.sh; dashboard: Grafana -> RAN (E2)"
}
if [ "$MODE" = verify ]; then verify; exit 0; fi

if [ "$MODE" = all ]; then
  say "offline tests"
  ( cd "$HERE" && env -u NETLABS5G_SITE -u PLACEMENT -u CLUSTER_LOCATION python3 -m unittest discover -s tests >/dev/null 2>&1 ) || { echo "cloud/ric tests failed" >&2; exit 1; }
  if [ "$REQUESTED_PLACEMENT" = distributed ]; then
    say "build $RIC_ID on the primary"
    distributed_build
  else
    say "build $RIC_ID on the control-plane (nothing compiles on this machine)"
    "$REPO/ran/ric/cluster/build-in-cluster.sh"
  fi
  if [ "${PLACEMENT:-cloud}" = remote ]; then
    say "remote build collected; operator must install the printed artifact on control-plane, then rerun deploy (RIC stays cloud-local)"
    exit 0
  fi
fi
say "manifests"
if [ "$REQUESTED_PLACEMENT" = distributed ]; then
  configmaps | k apply --dry-run=server -f - >/dev/null
  manifests | k apply --dry-run=server -f - >/dev/null
fi
printf '{"apiVersion":"v1","kind":"Namespace","metadata":{"name":"ric","labels":{"app.kubernetes.io/part-of":"netlabs5g"}}}' | k apply -f - >/dev/null
configmaps | k apply -f - | sed 's/^/  /'
manifests | k apply --dry-run=server -f - >/dev/null
manifests | k apply -f - | sed 's/^/  /'
verify

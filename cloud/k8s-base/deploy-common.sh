#!/usr/bin/env bash
# Source after defining k(). NETLABS5G_SITE may be an env profile or rendered directory.
# Existing entry points default to the unchanged as-built profile.
set -euo pipefail
_DEPLOY_BASE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
_DEPLOY_SITE=${NETLABS5G_SITE:-${OUT:-$_DEPLOY_BASE/../../site/as-built.env}}
if [ -d "$_DEPLOY_SITE" ]; then _DEPLOY_SITE=$_DEPLOY_SITE/env.sh; fi
[ -r "$_DEPLOY_SITE" ] || { echo "missing site profile: $_DEPLOY_SITE" >&2; exit 1; }
_DEPLOY_REQUESTED_PLACEMENT=${PLACEMENT:-cloud}
# A previous sourced campus profile must not leak identity/placement into the cloud profile.
unset CP_NODE_NAME CP_NODE_IP WORKER_NODE_NAME WORKER_NODE_IP POD_CIDR EXPECTED_NODES
CLUSTER_LOCATION=cloud; PLACEMENT=cloud
set -a; . "$_DEPLOY_SITE"; set +a
if [ "$CLUSTER_LOCATION" = cloud ] && [ "$_DEPLOY_REQUESTED_PLACEMENT" = remote ]; then PLACEMENT=remote; fi
export CLUSTER_LOCATION PLACEMENT
# No mutations or fallback to another cluster after this check fails.
k get nodes -o json | python3 "$_DEPLOY_BASE/cluster-guard.py" \
  --cp-name "$CP_NODE_NAME" --cp-ip "$CP_NODE_IP" \
  --worker-name "$WORKER_NODE_NAME" --worker-ip "$WORKER_NODE_IP" --pod-cidr "$POD_CIDR" \
  --expected-nodes "${EXPECTED_NODES:-}"
site_manifest() { python3 "$_DEPLOY_BASE/placement.py" "$1" --placement "${PLACEMENT:-cloud}"; }

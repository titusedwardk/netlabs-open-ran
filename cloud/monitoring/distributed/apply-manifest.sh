#!/usr/bin/env bash
# Apply ONE monitoring/IMS manifest on the campus HA cluster exactly as the D3 deploy renders it (placement
# "distributed"), after showing which live objects change. Run ON the server as the admin user (no sudo):
#   bash cloud/monitoring/distributed/apply-manifest.sh cloud/monitoring/manifests/85-alloy.yaml [deploy/NAME ...]
# Extra arguments are rolled (kubectl rollout restart) in the manifest's namespace after the apply, for pods that
# read a changed ConfigMap only at start. Use the full D3 deploy (deploy.py) for multi-file changes.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/../../.."
M=${1:?manifest path}; shift
export PYTHONDONTWRITEBYTECODE=1 PLACEMENT=distributed
K=(kubectl --context "${KUBE_CONTEXT:-campus}")
R=$(mktemp); trap 'rm -f "$R"' EXIT
python3 -c "import sys; sys.path.insert(0, 'cloud/k8s-base'); import placement; print(placement.render(open(sys.argv[1]).read(), 'distributed'))" "$M" > "$R"
echo "== objects that change:"; "${K[@]}" diff -f "$R" | grep -E '^diff -u' | sed -E 's#.*/#   #' || true
"${K[@]}" apply -f "$R"
NS=$(python3 -c "import sys,yaml; print(next((d['metadata'].get('namespace') for d in yaml.safe_load_all(open(sys.argv[1])) if d and d.get('metadata',{}).get('namespace')), 'default'))" "$R")
for d in "$@"; do "${K[@]}" -n "$NS" rollout restart "$d" && "${K[@]}" -n "$NS" rollout status "$d" --timeout=180s; done

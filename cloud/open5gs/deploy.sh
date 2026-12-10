#!/usr/bin/env bash
# Deploy Open5GS 2.7.5 exactly as built (chart 2.3.4, vendored in chart/) with the site's rendered values.
#   cloud/open5gs/deploy.sh rendered/<site>            (fresh install)
#   cloud/open5gs/deploy.sh rendered/<site> --apply    (existing release: render + kubectl apply, no helm upgrade)
# Why --apply: a real `helm upgrade` re-creates hand-tuned Services and restarts NRF/UPF via the config hash.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); OUT=$(cd "${1:?rendered/<site>}" && pwd)
if [ "${PLACEMENT:-cloud}" = distributed ]; then
  if [ "${2:-}" = --render ]; then
    exec helm template open5gs "$HERE/chart" -n open5gs -f "$OUT/open5gs/5gSA-values.yaml" --post-renderer "$HERE/distributed-post-render.sh"
  fi
  echo 'Distributed migration: use monitoring/distributed/deploy.py with --core-manifest to preserve live core tuning; --render produces fresh Helm output for review.' >&2
  exit 2
fi
. "$OUT/env.sh"
k() { kubectl "$@"; }
. "$HERE/../k8s-base/deploy-common.sh"
VALUES="$OUT/open5gs/5gSA-values.yaml"
if [ "${2:-}" = "--apply" ]; then
  helm template open5gs "$HERE/chart" -n open5gs -f "$VALUES" | kubectl apply -n open5gs -f -
  echo "applied; restart only the NFs whose ConfigMaps changed (SMF => then AMF => then gNB)"; exit 0
fi
helm install open5gs "$HERE/chart" -n open5gs --create-namespace -f "$VALUES"
# PFCP must be headless (never kube-proxy NAT) - replace the chart's ClusterIP Service
kubectl -n open5gs delete svc open5gs-upf-pfcp --ignore-not-found
kubectl apply -f "$HERE/services/upf-pfcp-headless.yaml"
AMF_N2_IP=$AMF_N2_IP UPF_N3_IP=$UPF_N3_IP "$HERE/services/expose-n2-n3.sh"
kubectl -n open5gs rollout restart deploy/open5gs-upf && kubectl -n open5gs rollout status deploy/open5gs-upf --timeout=180s
kubectl -n open5gs rollout restart deploy/open5gs-smf && kubectl -n open5gs rollout status deploy/open5gs-smf --timeout=180s
kubectl -n open5gs wait --for=condition=ready pod --all --timeout=600s
echo "GATE: expect 'PFCP associated' against a POD IP and then silence:"; sleep 20
kubectl -n open5gs logs deploy/open5gs-smf --since=2m | grep -E "PFCP associated|restor|No UPF" || true

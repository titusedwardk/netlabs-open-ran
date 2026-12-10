#!/usr/bin/env bash
# Deploy the Kubernetes IMS (P/I/S-CSCF, PyHSS, RTPEngine, DNS, MySQL + the ims UPF) from rendered/<site>/ims.
#   cloud/ims-deploy.sh rendered/<site>
# Then restart SMF -> AMF -> gNB so the SMF resolves ims-upf-pfcp (headless names are resolved once at start).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$(cd "${1:?rendered/<site>}" && pwd); cd "$OUT/ims"
if [ "${PLACEMENT:-cloud}" = distributed ]; then
  exec python3 "$HERE/monitoring/distributed/deploy.py" --ims-dir "$OUT/ims" "${@:2}"
fi
k() { kubectl "$@"; }
. "$HERE/k8s-base/deploy-common.sh"
python3 gen-configmaps.py
for f in 00-namespace.yaml 10-configmaps.yaml 20-backend.yaml 25-cscf.yaml 30-ims-core.yaml; do
  site_manifest "$f" | kubectl apply -f -
done
kubectl -n ims wait --for=condition=ready pod --all --timeout=900s
kubectl -n ims get pods -o wide; kubectl -n ims get svc ims-upf-gtpu
kubectl -n open5gs rollout restart deploy/open5gs-smf && kubectl -n open5gs rollout status deploy/open5gs-smf
kubectl -n open5gs rollout restart deploy/open5gs-amf && kubectl -n open5gs rollout status deploy/open5gs-amf
echo "Now restart the gNB (RAN host: sudo pkill -INT -x nr-softmodem; the 5g-up watchdog restarts it)."

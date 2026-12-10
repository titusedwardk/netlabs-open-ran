#!/usr/bin/env bash
# Deploy / update the netLabs!UG-5G SMSC (SMS over IMS) in namespace ims. Idempotent; safe to re-run.
#   cloud/sms/deploy.sh            from the admin laptop (kubectl through `ssh control-plane`) or on a node with kubectl
# Steps: offline tests -> ConfigMap with smsc.py -> manifests -> wait for the pod. The IMS side (DNS record for
# smsc.<ims domain>, PyHSS iFC copying REGISTER to the SMSC) is part of cloud/ims (src/dns/ims_zone, src/pyhss/default_ifc.xml):
#   cloud/sms/deploy.sh --ims      also applies those two ConfigMaps and restarts ims-dns and ims-pyhss (a few seconds each;
#                                  no CSCF restart, no registration is dropped; phones pick up the iFC at their next re-registration)
set -euo pipefail
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd); REPO=$(cd "$HERE/../.." && pwd)
if [ "${PLACEMENT:-cloud}" = distributed ]; then
  echo 'Use cloud/monitoring/distributed/deploy.py to preview/render/apply the distributed SMSC and its alert dependencies.' >&2
  exit 2
fi
HUB=${NETLABS5G_HUB:-control-plane}
if command -v kubectl >/dev/null && kubectl version --request-timeout=3s >/dev/null 2>&1; then k() { kubectl "$@"; }
else k() { ssh "$HUB" "$(printf "%q " kubectl "$@")"; }; fi
. "$REPO/cloud/k8s-base/deploy-common.sh"

say() { printf '\033[1;32m[sms]\033[0m %s\n' "$*"; }

say "offline tests"; python3 "$HERE/test_smsc.py" >/dev/null 2>&1 || { python3 "$HERE/test_smsc.py"; exit 1; }
python3 "$HERE/test_netlabs_ai.py"
say "ConfigMap netlabs-smsc-app"
python3 - "$HERE/smsc.py" "$HERE/netlabs_ai.py" "$HERE/emergency_broadcast.py" "$REPO/cloud/ai/agent/policy.py" "$REPO/ran/site/netprobe.py" <<'PY' | k apply -f - >/dev/null
import json, os, sys
print(json.dumps({"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": "netlabs-smsc-app", "namespace": "ims",
                  "labels": {"app.kubernetes.io/part-of": "ims"}}, "data": {os.path.basename(f): open(f).read() for f in sys.argv[1:]}}))
PY
say "manifests"; site_manifest "$HERE/manifests.yaml" | k apply -f - | sed 's/^/  /'

if [ "${1:-}" = "--ims" ]; then
  say "IMS: DNS record smsc.<domain> and the PyHSS iFC (REGISTER copy to the SMSC)"
  IMS_SOURCE="$REPO/cloud/ims"
  if [ "${PLACEMENT:-cloud}" = campus ]; then IMS_SOURCE="$REPO/rendered/$SITE_NAME/ims"; fi
  [ -d "$IMS_SOURCE" ] || { echo 'render the selected site before --ims' >&2; exit 1; }
  (cd "$IMS_SOURCE" && python3 gen-configmaps.py >/dev/null)
  python3 - "$IMS_SOURCE/10-configmaps.yaml" <<'PY' | k apply -f - | sed 's/^/  /'
import sys, yaml, json
docs = [d for d in yaml.safe_load_all(open(sys.argv[1])) if d and d["metadata"]["name"] in ("ims-dns", "ims-pyhss")]
print(json.dumps({"apiVersion": "v1", "kind": "List", "items": docs}))
PY
  k -n ims rollout restart deploy/ims-dns deploy/ims-pyhss >/dev/null
  k -n ims rollout status deploy/ims-dns --timeout=120s | sed 's/^/  /'
  k -n ims rollout status deploy/ims-pyhss --timeout=180s | sed 's/^/  /'
fi

k -n ims rollout restart deploy/netlabs-smsc >/dev/null
k -n ims rollout status deploy/netlabs-smsc --timeout=300s | sed 's/^/  /'
k -n ims logs deploy/netlabs-smsc --tail=8 | sed 's/^/  /'
say "done. Messages page: http://10.10.0.245/messages  ·  metrics: ims-smsc.ims.svc:9200/metrics"

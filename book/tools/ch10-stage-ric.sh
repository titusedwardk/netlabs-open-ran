#!/usr/bin/env bash
# Render or build the RIC for the Chapter 2 node, using an isolated copy of the kit scripts.
set -euo pipefail
: "${KIT:?source ~/lab.env first}" "${CORE_NODE_NAME:?source ~/lab.env first}"
case "$#" in
    0) ;;
    2) [[ "$1" == --render ]] || exit 2 ;;
    *) printf 'usage: %s [--render DIR]\n' "$0" >&2; exit 2 ;;
esac

overlay=$(mktemp -d)
trap 'rm -rf -- "$overlay"' EXIT
for file in \
    cloud/ric/{deploy.sh,ric.yaml,ric-run.sh,xapp-loop.sh,ric_exporter.py,sitemap.py} \
    cloud/k8s-base/{placement.py,remote-pvcs.json} \
    ran/oai/patches/xapp_kpm_moni-snssai-filter.patch \
    ran/oai/portable/cluster-common.sh \
    ran/ric/cluster/{build-in-cluster.sh,build-in-container.sh,cluster-job.py,ric-id.sh} \
    sites/registry.json; do
    install -D -m 0644 "$KIT/$file" "$overlay/$file"
done
cp -a "$KIT/ran/ric/patches" "$overlay/ran/ric/"
# Keep the runtime configure independent of the broken pinned FlexRIC test target.
python3 - "$overlay/ran/ric/cluster/build-in-container.sh" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
text = path.read_text()
if "-DUNIT_TEST=FALSE" not in text:
    old = "-DXAPP_DB=SQLITE3_XAPP\n"
    if text.count(old) != 1:
        sys.exit("expected one kit FlexRIC configure anchor")
    path.write_text(text.replace(old, "-DXAPP_DB=SQLITE3_XAPP -DUNIT_TEST=FALSE\n"))
PY

if [[ "$#" == 2 ]]; then
    PLACEMENT=cloud bash "$overlay/cloud/ric/deploy.sh" "$@"
    exit
fi

command kubectl get node "$CORE_NODE_NAME" -o name
kubectl() {
    if [[ "$*" == 'create -f -' ]]; then
        python3 -c '
import json, os, sys
job = json.load(sys.stdin)
if job["kind"] != "Job" or not job["metadata"]["name"].startswith("ric-build-"):
    sys.exit("expected only the kit RIC build Job")
selector = job["spec"]["template"]["spec"]["nodeSelector"]
if selector != {"kubernetes.io/hostname": "control-plane"}:
    sys.exit("unexpected build Job selector")
selector["kubernetes.io/hostname"] = os.environ["CORE_NODE_NAME"]
json.dump(job, sys.stdout)
' | command kubectl "$@"
    else
        command kubectl "$@"
    fi
}
export -f kubectl
PLACEMENT=cloud NETLABS5G_HUB=local bash "$overlay/ran/ric/cluster/build-in-cluster.sh"

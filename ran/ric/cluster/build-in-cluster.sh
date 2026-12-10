#!/usr/bin/env bash
# Build the near-RT RIC (+ monitor xApps) on the control-plane as a Kubernetes Job and install it to
# /var/lib/netlabs5g-ric/<flexric-commit>-<patchset-hash>/ on that node. Run from the admin laptop; nothing compiles here.
# Idempotent: the Job exits at once when that directory already holds a valid BUILD_INFO.
#   ran/ric/cluster/build-in-cluster.sh            prints the build id on the last line
set -euo pipefail
REPO=$(cd "$(dirname "$(readlink -f "$0")")/../../.." && pwd)
# shellcheck source=ran/ric/cluster/ric-id.sh
. "$REPO/ran/ric/cluster/ric-id.sh"
# shellcheck source=ran/oai/portable/cluster-common.sh
. "$REPO/ran/oai/portable/cluster-common.sh"
RIC_ID=$(ric_id "$REPO")
OUT="$HOME/netlabs5g-bundles/ric"; mkdir -p "$OUT"
JOB="ric-build-$(date +%s)-$$"; LOG="$OUT/cluster-build-$RIC_ID.log"
trap cluster_cleanup EXIT
python3 "$REPO/ran/ric/cluster/cluster-job.py" "$JOB" ubuntu:22.04 "$RIC_ID" | python3 "$REPO/cloud/k8s-base/placement.py" --job-json | cluster_start
# cluster_start runs in a pipeline subshell; recover the pod name for the transfers.
POD=$(k -n default get pods -l "job-name=$JOB" -o jsonpath='{.items[0].metadata.name}')
tar -C "$REPO" -cf - ran/oai/patches/xapp_kpm_moni-snssai-filter.patch ran/ric/patches ran/ric/cluster/ric-id.sh \
  ran/ric/cluster/build-in-container.sh \
  | k -n default exec -i "$POD" -- tar -xf - -C /repo
k -n default exec "$POD" -- touch /work/ready
cluster_wait 3600 | tee "$LOG"
INFO=$(k -n default exec "$POD" -- cat "/store/$RIC_ID/BUILD_INFO")
grep -qx "ric_id=$RIC_ID" <<< "$INFO"
printf '%s\n' "$INFO"
if [ "${PLACEMENT:-cloud}" = remote ]; then
  # Keep RIC runtime cloud-local: collect a portable artifact, then the operator installs it on the cloud node.
  k -n default exec "$POD" -- tar -C /store -cf - "$RIC_ID" > "$OUT/$RIC_ID.tar"
  printf 'Remote build collected: %s/%s.tar\n' "$OUT" "$RIC_ID"
  printf 'Operator runs to install cloud-local runtime (no RIC restart):\n'
  printf '  scp %q control-plane:/tmp/\n' "$OUT/$RIC_ID.tar"
  printf '  ssh -t control-plane sudo tar -C /var/lib/netlabs5g-ric -xf /tmp/%s.tar\n' "$RIC_ID"
else
  printf 'RIC build installed on the %s node: /var/lib/netlabs5g-ric/%s\n' "${PLACEMENT:-cloud}" "$RIC_ID"
fi
k -n default exec "$POD" -- touch /work/collected

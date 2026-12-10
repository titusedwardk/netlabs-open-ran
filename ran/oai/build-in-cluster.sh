#!/usr/bin/env bash
# Build on control-plane, retrieve and verify locally. Does not publish or bump the pin.
#   ran/oai/build-in-cluster.sh oai-build-YYYY-MM-DD-e2
set -euo pipefail
REPO=$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)
RELEASE=${1:?usage: build-in-cluster.sh oai-build-YYYY-MM-DD-e2}
[[ $RELEASE =~ ^oai-build-[A-Za-z0-9._-]+$ ]] || { echo "invalid release" >&2; exit 2; }
OUT="$HOME/netlabs5g-bundles/$RELEASE"; mkdir -p "$OUT"
compgen -G "$OUT/oai-gnb-portable-*.tar.zst" >/dev/null && { echo "bundle already exists in $OUT; use a new release" >&2; exit 1; }
# shellcheck source=ran/oai/portable/cluster-common.sh
. "$REPO/ran/oai/portable/cluster-common.sh"
JOB="oai-build-$(date +%s)-$$"; LOG="$OUT/cluster-build.log"
trap cluster_cleanup EXIT
python3 "$REPO/ran/oai/portable/cluster-job.py" build "$JOB" ubuntu:22.04 --release "$RELEASE" | python3 "$REPO/cloud/k8s-base/placement.py" --job-json | cluster_start
# cluster_start runs in a pipeline subshell; recover the pod name for subsequent transfers.
POD=$(k -n default get pods -l "job-name=$JOB" -o jsonpath='{.items[0].metadata.name}')
tar -C "$REPO" -cf - ran/oai/BASE_COMMIT ran/oai/get-oai.sh ran/oai/patches ran/oai/snapshot \
  ran/oai/portable/build-in-container.sh ran/bladerf/build-libbladerf.sh \
  | k -n default exec -i "$POD" -- tar -xf - -C /repo
k -n default exec "$POD" -- touch /work/ready
cluster_wait 7200 > "$LOG"
k -n default exec "$POD" -- tar -cf - -C /out . | tar -xf - -C "$OUT"
( cd "$OUT" && sha256sum -c SHA256SUMS )
BUNDLES=("$OUT"/oai-gnb-portable-*.tar.zst)
[ "${#BUNDLES[@]}" = 1 ]
INFO=$(tar --zstd -xOf "${BUNDLES[0]}" BUILD_INFO)
grep -qx "release=$RELEASE" <<< "$INFO"
grep -q 'E2_AGENT=ON' <<< "$INFO"
python3 - "$REPO/ran/oai/portable/SHA256SUMS" "$OUT/SHA256SUMS" <<'PY'
import pathlib, sys
p, new = map(pathlib.Path, sys.argv[1:])
lines = p.read_text().splitlines()
for line in new.read_text().splitlines():
    digest, name = line.split()
    if any(x.split()[-1] == name and x != line for x in lines):
        sys.exit(f"refusing to replace existing checksum for {name}")
    if line not in lines: lines.append(line)
p.write_text("\n".join(lines) + "\n")
PY
k -n default exec "$POD" -- touch /work/collected
printf 'Bundle verified: %s\n' "${BUNDLES[0]}"

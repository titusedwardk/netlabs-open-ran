#!/usr/bin/env bash
# Six clean OS images, one sequential Job/container each; explicit live-AMF opt-in.
# test-distros.sh --live-amf-ok [--cluster|--docker] bundle.tar.zst [image ...]
set -euo pipefail
echo 'REMINDER: check for active UEs and coordinate a quiet window before testing the live AMF.'
REPO=$(cd "$(dirname "$(readlink -f "$0")")/../../.." && pwd)
MODE=cluster; OK=0
while [[ ${1:-} = --* ]]; do
  case "$1" in --live-amf-ok) OK=1 ;; --cluster) MODE=cluster ;; --docker) MODE=docker ;; *) echo "unknown option $1" >&2; exit 2 ;; esac
  shift
done
[ "$OK" = 1 ] || { echo '--live-amf-ok is required; nothing started' >&2; exit 2; }
BUNDLE=$(readlink -f "${1:?provide bundle.tar.zst}"); shift
IMAGES=("$@"); [ ${#IMAGES[@]} -gt 0 ] || IMAGES=(ubuntu:22.04 ubuntu:24.04 ubuntu:26.04 debian:12 debian:13 kalilinux/kali-rolling)
[ ${#IMAGES[@]} -le 6 ] || { echo 'at most six test identities available' >&2; exit 2; }
WORK=$(mktemp -d); JOB=""; POD=""; LOG=/dev/null
# shellcheck source=ran/oai/portable/cluster-common.sh
. "$REPO/ran/oai/portable/cluster-common.sh"
cleanup() { [ "$MODE" != cluster ] || cluster_cleanup; rm -rf "$WORK"; }
trap cleanup EXIT
python3 - "${OAI_SHA256SUMS:-$REPO/ran/oai/portable/SHA256SUMS}" "$BUNDLE" > "$WORK/SHA256SUMS" <<'PY'
import pathlib, sys
name = pathlib.Path(sys.argv[2]).name
lines = [s for s in pathlib.Path(sys.argv[1]).read_text().splitlines() if s.split()[-1] == name]
if len(lines) != 1: sys.exit("bundle must have exactly one checksum in the repo")
print(lines[0])
PY
( cd "$(dirname "$BUNDLE")" && sha256sum -c "$WORK/SHA256SUMS" )
RIC_ARGS=()
if [ "$MODE" = cluster ]; then
  # shellcheck source=ran/ric/cluster/ric-id.sh
  . "$REPO/ran/ric/cluster/ric-id.sh"
  RIC_ID=$(ric_id "$REPO")
  # A Directory hostPath cannot be optional: omit the mount when the build is absent.
  # Transport errors remain fatal; only an absent directory skips the private phase.
  PRESENT=$(ssh -o BatchMode=yes "$HUB" "if test -d /var/lib/netlabs5g-ric/$RIC_ID; then echo yes; else echo no; fi")
  if [ "$PRESENT" = yes ]; then RIC_ARGS=(--ric-id "$RIC_ID"); else echo "SKIP private-RIC phase: no RIC build $RIC_ID on $HUB"; fi
fi
INDEX=0; FAILED=0
for img in "${IMAGES[@]}"; do
  echo "=== $img"
  LOG="$(dirname "$BUNDLE")/test-distro-$INDEX.log"
  RC=0
  if [ "$MODE" = cluster ]; then
    JOB="oai-test-$(date +%s)-$$-$INDEX"
    python3 "$REPO/ran/oai/portable/cluster-job.py" test "$JOB" "$img" --index "$INDEX" "${RIC_ARGS[@]}" | python3 "$REPO/cloud/k8s-base/placement.py" --job-json | cluster_start
    POD=$(k -n default get pods -l "job-name=$JOB" -o jsonpath='{.items[0].metadata.name}')
    tar -C "$REPO" -cf - ran/site/gnb-site.conf.tmpl ran/site/render-gnb-conf.sh ran/site/nr-arfcn.py \
      ran/oai/portable/test-in-container.sh ran/oai/portable/test-helpers.sh | k -n default exec -i "$POD" -- tar -xf - -C /repo
    tar -C "$(dirname "$BUNDLE")" -cf - "$(basename "$BUNDLE")" -C "$WORK" SHA256SUMS \
      | k -n default exec -i "$POD" -- tar -xf - -C /work
    k -n default exec "$POD" -- touch /work/ready
    cluster_wait 1500 > "$LOG" || RC=$?
    cluster_cleanup; JOB=""; POD=""
  else
    pgrep -x nr-softmodem >/dev/null && { echo 'stop the host gNB before Docker testing' >&2; exit 1; }
    docker run --rm --network host --cap-add SYS_NICE --cap-add IPC_LOCK --ulimit rtprio=99 --ulimit memlock=-1 \
      -e TEST_INDEX="$INDEX" -v "$REPO:/repo:ro" -v "$WORK:/work" \
      -v "$BUNDLE:/work/$(basename "$BUNDLE"):ro" "$img" bash /repo/ran/oai/portable/test-in-container.sh > "$LOG" 2>&1 || RC=$?
  fi
  tail -5 "$LOG"
  if [ "$RC" != 0 ] || ! grep -aq "^RESULT PASS" "$LOG"; then echo "RESULT FAIL: $img (exit $RC)"; FAILED=1; fi
  INDEX=$((INDEX + 1))
done
[ "$FAILED" = 0 ] || exit 1

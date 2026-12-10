#!/usr/bin/env bash
# Build the portable gNB bundle (see ran/oai/portable/build-in-container.sh) on any machine with Docker.
#   ran/oai/build-portable.sh [out-dir]          JOBS=4 by default (OAI compile units need ~1 GB each)
# Takes 30-60 min. Uses a local OAI clone as the git source when ~/openairinterface5g exists (faster).
set -euo pipefail
REPO=$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd); OUT=$(readlink -f "${1:-.}"); mkdir -p "$OUT"
RELEASE=${RELEASE:?set RELEASE to the new release tag}
SRC=()
if [ -d "${OAI_LOCAL:-$HOME/openairinterface5g}/.git" ]; then
  SRC=(-v "$(readlink -f "${OAI_LOCAL:-$HOME/openairinterface5g}"):/oai-src:ro" -e OAI_GIT_URL=/oai-src)
fi
# host network: the build downloads (apt, git, CPM) use the host's resolver; the source cache volume survives retries
docker run --rm --name netlabs5g-oai-build --network host --memory "${MEM:-8g}" --memory-swap "${MEM:-8g}" \
  -v "$REPO:/repo:ro" -v "$OUT:/out" -v netlabs5g-build-src:/build/src "${SRC[@]}" -e JOBS="${JOBS:-4}" -e RELEASE="$RELEASE" -e E2="${E2:-ON}" -e OUT_UID="$(id -u)" -e BUNDLE_SUFFIX="${BUNDLE_SUFFIX:-}" \
  ubuntu:22.04 bash /repo/ran/oai/portable/build-in-container.sh

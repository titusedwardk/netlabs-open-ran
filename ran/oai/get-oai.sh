#!/usr/bin/env bash
# Restore the pinned OAI source with either the book snapshot or the smaller standalone patch set.
set -euo pipefail
usage() {
  printf '%s\n' 'Usage: get-oai.sh [DEST] [--patches-only] [--offline]' \
    '  --offline uses an existing clean checkout with its pinned submodules already initialised.'
}
case "${1:-}" in -h|--help) usage; exit 0 ;; esac
HERE=$(cd "$(dirname "$0")" && pwd)
DEST=${OAI_DIR:-$HOME/openairinterface5g}
if [ "$#" -gt 0 ] && [[ "$1" != --* ]]; then
  DEST=$1
  shift
fi
MODE=exact
OFFLINE=0
for option in "$@"; do
  case "$option" in
    --patches-only) MODE=standalone ;;
    --offline) OFFLINE=1 ;;
    *) usage >&2; exit 2 ;;
  esac
done

BASE=$(cat "$HERE/BASE_COMMIT")
if [ ! -e "$DEST/.git" ]; then
  [ "$OFFLINE" = 0 ] || { echo "offline checkout missing: $DEST" >&2; exit 1; }
  git clone --no-checkout -- "${OAI_GIT_URL:-https://gitlab.eurecom.fr/oai/openairinterface5g.git}" "$DEST"
else
  [ -z "$(git -C "$DEST" status --porcelain --ignore-submodules=none)" ] ||
    { echo "use a clean OAI tree: $DEST" >&2; exit 1; }
fi
cd "$DEST"
if [ "$OFFLINE" = 0 ]; then
  if ! git cat-file -e "$BASE^{commit}" 2>/dev/null; then git fetch origin; fi
  git checkout -q --detach "$BASE"
  git submodule update --init --recursive
fi
FR=openair2/E2AP/flexric
COMMON="$FR/ci-scripts/common"
if [ "$(git rev-parse HEAD)" != "$BASE" ]; then
  echo "check out the pinned OAI base $BASE first" >&2
  exit 1
fi
if [ ! -e "$FR/.git" ] || [ "$(git -C "$FR" rev-parse HEAD)" != "$(git rev-parse "HEAD:$FR")" ]; then
  echo "initialise the pinned FlexRIC submodule at $FR first" >&2
  exit 1
fi
if [ ! -e "$COMMON/.git" ] || [ "$(git -C "$COMMON" rev-parse HEAD)" != "$(git -C "$FR" rev-parse HEAD:ci-scripts/common)" ]; then
  echo "initialise the pinned common CI submodule at $COMMON first" >&2
  exit 1
fi
[ -z "$(git status --porcelain --ignore-submodules=none)" ] ||
  { echo "OAI and its pinned submodules must be clean" >&2; exit 1; }

apply_checked() {
  local tree=$1 patch=$2
  shift 2
  git -C "$tree" apply --check "$@" "$patch"
  git -C "$tree" apply "$@" "$patch"
}

if [ "$MODE" = standalone ]; then
  for p in nrue-rf-bandwidth nrue-ssb-frame-edge nrue-prach-amplitude gnb-reestablishment-fallback \
           gnb-pdusession-nas-pdu-optional gnb-pdusession-modify-qos-flows; do
    apply_checked . "$HERE/patches/$p.patch" --index
    echo "applied $p"
  done
  apply_checked . "$HERE/../../book/tools/ch04-build-helper.patch"
  echo 'standalone source restored'
else
  apply_checked . "$HERE/snapshot/tracked-changes.diff" --exclude="$FR"
  cp -R "$HERE/snapshot/new-files/." .
  apply_checked "$FR" "$HERE/snapshot/flexric-submodule.diff"
  echo "exact deployed tree restored"
  apply_checked . "$HERE/patches/gnb-cell-broadcast-sib8.patch"
  printf '%s\n' gnb-cell-broadcast-sib8 > .netlabs-patches
  echo 'applied gnb-cell-broadcast-sib8'
fi
apply_checked . "$HERE/patches/gnb-msg3-phr-loop.patch"
printf '%s\n' gnb-msg3-phr-loop >> .netlabs-patches
echo 'applied gnb-msg3-phr-loop'
git diff --check HEAD
git -C "$FR" diff --check
git status --short

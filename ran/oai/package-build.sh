#!/usr/bin/env bash
# ARCHIVE of the laptop's deployed runtime (binaries + OAI shared libraries), as in release oai-build-2026-09-28.
# NOT portable: built with -march=native (i7-12700H) and a RUNPATH to this build directory, so it only runs from
# the same path on the same kind of CPU. For any other machine use ran/oai/build-portable.sh (portable bundle).
# Output: oai-ran-build-<commit>-<os>.tar.zst
set -euo pipefail
OAI=${1:-$HOME/openairinterface5g}; B="$OAI/cmake_targets/ran_build/build"; C=$(git -C "$OAI" rev-parse --short HEAD)
OUT=${2:-.}/oai-ran-build-$C-$(. /etc/os-release; echo $ID$VERSION_ID).tar.zst
( cd "$B" && tar cf - nr-softmodem nr-uesoftmodem *.so $(ls ldpc*.so 2>/dev/null) ) | zstd -q -T0 -10 -o "$OUT"
echo "$OUT ($(du -h "$OUT" | cut -f1))"

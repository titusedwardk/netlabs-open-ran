#!/usr/bin/env bash
# Preserve every deployed container image exactly (by digest) as compressed tarballs, for offline/air-gapped
# replication and for the GitHub Release of this repo. Needs docker (or Docker Desktop) and zstd.
#   images/save-images.sh [outdir]        default outdir: images/archive (git-ignored)
# Each image is pulled by DIGEST (immune to upstream re-tagging of :master/:latest), re-tagged with its
# original name:tag so that manifests keep working after import, saved, zstd-compressed and split at 1900 MB
# (GitHub release assets must be < 2 GB).
set -euo pipefail
cd "$(dirname "$0")"
OUT=${1:-archive}; mkdir -p "$OUT"
grep -v '^#' images.lock | awk -F'\t' '$4=="yes"{print $1"\t"$2}' | while IFS=$'\t' read -r name ref; do
  file="$OUT/$(echo "$name" | tr '/:' '__').tar.zst"
  if ls "$file"* >/dev/null 2>&1; then echo "have  $name"; continue; fi
  echo "pull  $ref"
  docker pull -q --platform linux/amd64 "$ref" >/dev/null
  docker tag "$ref" "$name"
  docker save "$name" | zstd -q -T0 -10 --long=27 -o "$file"
  size=$(stat -c %s "$file")
  if [ "$size" -gt 1992294400 ]; then split -b 1900M -d -a 2 "$file" "$file.part"; rm "$file"; fi
  echo "saved $name ($(du -h "$file"* | cut -f1 | paste -sd+))"
done
( cd "$OUT" && sha256sum *.tar.zst* > SHA256SUMS )
echo "done: $(ls "$OUT" | wc -l) files in $OUT"

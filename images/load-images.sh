#!/usr/bin/env bash
# Import the saved images into the containerd image store of a Kubernetes node (run on EVERY node), so the
# cluster starts without Internet or registry access. Usage: images/load-images.sh <dir-with-tar.zst>
#   (download the files from the GitHub Release first:  gh release download images-2026-09-28 -D <dir>)
set -euo pipefail
DIR=${1:?directory with *.tar.zst}
( cd "$DIR" && sha256sum -c SHA256SUMS )
for f in "$DIR"/*.tar.zst "$DIR"/*.tar.zst.part00; do
  [ -e "$f" ] || continue
  base=${f%.part00}
  echo "import $(basename "$base")"
  if [[ $f == *.part00 ]]; then cat "$base".part* | zstd -dc; else zstd -dc "$f"; fi | sudo ctr -n k8s.io images import -
done
sudo ctr -n k8s.io images ls -q | grep -vE '^sha256:' | sort
echo "Note: :latest images default to imagePullPolicy Always; set IfNotPresent (or retag) for fully offline use."

#!/usr/bin/env bash
# Fresh pulls from the reviewed lock, on EVERY reset node, after node-prep.sh.
set -euo pipefail
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export LC_ALL=C
HERE=$(cd "$(dirname "$0")" && pwd)
[ "$#" -eq 0 ] || { echo 'usage: cluster-images.sh (as root)' >&2; exit 2; }
[ "$EUID" -eq 0 ] || { echo 'run as root' >&2; exit 1; }
# Validate the entire lock before the first pull. Include kubeadm images marked save=no.
python3 -B - "$HERE/../../images/images.lock" <<'PY'
from pathlib import Path
import re
import sys
rows = [line.split('\t') for line in Path(sys.argv[1]).read_text().splitlines() if line and not line.startswith('#')]
if not rows or not all(len(r) == 4 and re.fullmatch(r'[^\s]+@sha256:[0-9a-f]{64}', r[1])
                       and re.fullmatch(r'[\w][^\s@]*:[^\s]+', r[0]) for r in rows):
    raise SystemExit('invalid images.lock')
PY
while IFS=$'\t' read -r name ref purpose save; do
  [ -n "$name" ] && [[ $name != \#* ]] || continue
  echo "[images] pull $ref"
  ctr -n k8s.io images pull --platform linux/amd64 "$ref"
  ctr -n k8s.io images tag --force "$ref" "$name"
done < "$HERE/../../images/images.lock"
echo 'PASS: lock images pulled by digest and tagged for existing manifests.'
echo 'Review manifests before deploy: use digest references; Always/tag-only pulls can bypass the lock.'

#!/usr/bin/env bash
# Default: isolated restore check. Explicit --restore --target --context promotes verified ciphertext into a stopped core.
set -euo pipefail
set +x
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
HUB=${NETLABS5G_HUB:-control-plane}
die() { echo "[restore-check] $*" >&2; exit 1; }
mode=check; target=; context=; backup_dir=; scratch_node=
day= identity= token_file= url=http://10.10.0.248:8088
while [ $# -gt 0 ]; do
  if [ "$1" = --restore ]; then mode=restore; shift; continue; fi
  [ $# -ge 2 ] || die 'options require values'
  case "$1" in
    --target) target=$2 ;;
    --context) context=$2 ;;
    --backup-dir) backup_dir=$2 ;;
    --scratch-node) scratch_node=$2 ;;
    --day) day=$2 ;;
    --identity) identity=$2 ;;
    --token-file) token_file=$2 ;;
    --url) url=$2 ;;
    *) die 'usage: restore.sh --day YYYY-MM-DD --identity FILE [--token-file FILE --url URL | --backup-dir DIR] [--target PROFILE --context CONTEXT] [--scratch-node NODE] [--restore]' ;;
  esac
  shift 2
done
if [ -n "$scratch_node" ]; then
  [[ $scratch_node =~ ^[a-z0-9]([a-z0-9.-]*[a-z0-9])?$ ]] || die 'invalid --scratch-node'
  [ -n "$context" ] || die '--scratch-node requires an explicit --context'
fi
[[ $day =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || die '--day required'
[ -r "$identity" ] || die 'readable age identity required'
[ -n "$backup_dir" ] || [ -r "$token_file" ] || die 'mirror token or --backup-dir required'
command -v age >/dev/null || die 'install age on the operator laptop first'
if [ -n "$context" ]; then
  k() { kubectl --context "$context" "$@"; }
else
  [ "$mode" = check ] || die '--restore requires an explicit --context and --target'
  if command -v kubectl >/dev/null && kubectl version --request-timeout=3s >/dev/null 2>&1; then k() { kubectl "$@"; }
  else k() { ssh "$HUB" "$(printf "%q " kubectl "$@")"; }; fi
fi
if [ -n "$target" ]; then export NETLABS5G_SITE=$target; fi
[ "$mode" = check ] || [ -n "$target" ] || die '--restore requires --target rendered/<site> or a site env file'
. "$HERE/../k8s-base/deploy-common.sh"
if [ -n "$scratch_node" ]; then
  k get node "$scratch_node" -o json | python3 -c '
import json,sys
n=json.load(sys.stdin)
if not any(c["type"] == "Ready" and c["status"] == "True" for c in n.get("status",{}).get("conditions",[])):
    sys.exit("scratch node is not Ready")
'
fi
umask 077
work=$(mktemp -d)
namespace= created=0
cleanup() {
  local rc=$?
  trap - EXIT
  if [ "$created" = 1 ]; then
    if ! k delete namespace "$namespace" --wait=true --timeout=120s >/dev/null; then
      echo "[restore-check] cleanup failed: delete scratch namespace $namespace manually" >&2
      rc=1
    fi
  fi
  rm -rf "$work"
  exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
# Only ciphertext and content-free counts enter this temporary directory.
python3 - "$HERE/../../ran/site" "$url" "$token_file" "$work" "$day" "$backup_dir" <<'PY'
import sys, pathlib, shutil, json, hashlib
sys.path.insert(0, sys.argv[1])
from backup_mirror import Client, fetch_day, validate_manifest
if sys.argv[6]:
    source = pathlib.Path(sys.argv[6])/sys.argv[5]
    manifest = json.loads((source/'manifest.json').read_text())
    validate_manifest(manifest, sys.argv[5])
    dest = pathlib.Path(sys.argv[4])/sys.argv[5]; dest.mkdir()
    for entry in manifest['files']:
        path = source/entry['name']
        if path.is_symlink(): sys.exit('ciphertext symlinks forbidden')
        if path.stat().st_size != entry['size'] or hashlib.sha256(path.read_bytes()).hexdigest() != entry['sha256']:
            sys.exit('ciphertext checksum mismatch')
        shutil.copyfile(path, dest/entry['name'])
    shutil.copyfile(source/'manifest.json', dest/'manifest.json')
else:
    manifest = fetch_day(Client(sys.argv[2], sys.argv[3], rate=64 * 1024 * 1024), sys.argv[4], sys.argv[5])
if not manifest['mongo'].get('version') or not manifest['mysql']['version'].startswith('8.0.'):
    raise SystemExit('unsupported database version; review pinned scratch images before checking')
PY
namespace=backup-check-$(python3 -c 'import secrets; print(secrets.token_hex(8))')
k create namespace "$namespace" >/dev/null
created=1
RESTORE_NODE=${scratch_node:-$CP_NODE_NAME} python3 "$HERE/restore_check.py" pods "$namespace" | k apply -f - >/dev/null
k -n "$namespace" wait --for=condition=Ready pod/mongo pod/mysql --timeout=300s >/dev/null
# Readiness of the process is separate from pod readiness (MySQL initialises its temporary database first).
ready=0
for i in $(seq 1 60); do
  if k -n "$namespace" exec mongo -- mongosh --quiet --eval 'quit(db.adminCommand({ping:1}).ok ? 0 : 1)' >/dev/null 2>&1 \
     && k -n "$namespace" exec mysql -- mysql --protocol=TCP -h 127.0.0.1 -u root -e 'SELECT 1' >/dev/null 2>&1; then
    ready=1; break
  fi
  sleep 2
done
[ "$ready" = 1 ] || die 'scratch database startup timed out'
for db in open5gs netlabs_messaging; do
  age --decrypt -i "$identity" "$work/$day/$db.archive.gz.age" \
    | k -n "$namespace" exec -i mongo -- mongorestore --host=127.0.0.1 --archive --gzip --stopOnError >/dev/null
done
age --decrypt -i "$identity" "$work/$day/pyhss.sql.age" \
  | k -n "$namespace" exec -i mysql -- mysql --binary-mode --protocol=TCP -h 127.0.0.1 -u root >/dev/null
k -n "$namespace" exec mongo -- mongosh --quiet --eval "$(cat "$HERE/mongo-counts.js")" > "$work/mongo.json"
k -n "$namespace" exec -i mysql -- bash -s < "$HERE/mysql-counts.sh" > "$work/mysql.tsv"
python3 "$HERE/restore_check.py" compare "$work/$day/manifest.json" "$work/mongo.json" "$work/mysql.tsv"
if [ "$mode" = restore ]; then
  bash "$HERE/restore-live.sh" "$work" "$day" "$identity" "$context"
fi
echo '[restore-check] counts match; deleting scratch namespace'

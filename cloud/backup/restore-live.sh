#!/usr/bin/env bash
# Called ONLY after restore.sh verified the archive in an isolated scratch namespace.
# Never resumes applications: operator reviews counts before enabling the core.
set -euo pipefail
set +x
[ $# -eq 4 ] || { echo 'internal usage: restore-live.sh WORK DAY IDENTITY CONTEXT' >&2; exit 2; }
WORK=$1; DAY=$2; IDENTITY=$3; CONTEXT=$4
HERE=$(cd "$(dirname "$0")" && pwd)
k() { kubectl --context "$CONTEXT" "$@"; }
# Application quiescence is a hard gate, not an implied side effect of selecting a cluster.
for ns in open5gs ims monitoring; do
  k -n "$ns" get deployment -o json | python3 -c '
import json,sys
namespace=sys.argv[1]
for d in json.load(sys.stdin)["items"]:
    name=d["metadata"]["name"]
    writer = (namespace in ("ims", "open5gs") and name not in ("ims-mysql", "open5gs-mongodb")) or (namespace == "monitoring" and name == "netlabs5g-ops")
    if writer and (d["spec"].get("replicas",1) != 0 or d.get("status",{}).get("replicas",0) != 0):
        sys.exit("Stop application writers and wait for their pods to terminate before restore")
' "$ns"
done
MONGO=$(k -n open5gs get pods -l app.kubernetes.io/name=mongodb -o jsonpath='{.items[0].metadata.name}')
[ -n "$MONGO" ] || { echo 'MongoDB pod not found' >&2; exit 1; }
for db in open5gs netlabs_messaging; do
  age --decrypt -i "$IDENTITY" "$WORK/$DAY/$db.archive.gz.age" \
    | k -n open5gs exec -i "$MONGO" -- mongorestore --host=127.0.0.1 --archive --gzip --drop --stopOnError >/dev/null 2>&1
done
age --decrypt -i "$IDENTITY" "$WORK/$DAY/pyhss.sql.age" \
  | k -n ims exec -i deploy/ims-mysql -- bash -c 'exec mysql --binary-mode --user="${MYSQL_USER:-root}"' >/dev/null 2>&1
k -n open5gs exec "$MONGO" -- mongosh --quiet --eval "$(cat "$HERE/mongo-counts.js")" > "$WORK/live-mongo.json"
k -n ims exec -i deploy/ims-mysql -- bash -s < "$HERE/mysql-counts.sh" > "$WORK/live-mysql.tsv"
python3 "$HERE/restore_check.py" compare "$WORK/$DAY/manifest.json" "$WORK/live-mongo.json" "$WORK/live-mysql.tsv"
echo '[restore] live counts match; applications remain stopped for operator review'

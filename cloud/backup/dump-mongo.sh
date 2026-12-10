#!/usr/bin/env bash
set -euo pipefail
umask 077
export TMPDIR=/ram
# The official mongo 8.0 image supplies mongosh and the database tools (the live server is bitnami 8.3.x, no auth).
uri=mongodb://open5gs-mongodb.open5gs.svc:27017
mongosh "$uri" --quiet /app/mongo-counts.js > /ram/mongo.json
for db in open5gs netlabs_messaging; do
  mongodump --uri "$uri" --db "$db" --archive --gzip --numParallelCollections=1 > "/ram/$db.archive.gz"
done
mongosh "$uri" --quiet /app/mongo-counts.js > /ram/mongo-after.json

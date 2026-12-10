#!/bin/sh
set -eu
umask 077
# Only ciphertext and content-free metadata ever reach this hostPath.
stage=/backup/.pending-${POD_UID:?}
mkdir -m 755 "$stage"
for name in open5gs.archive.gz netlabs_messaging.archive.gz pyhss.sql; do
  age -r "$(cat /recipient/recipient)" -o "$stage/$name.age" "/ram/$name"
  chmod 644 "$stage/$name.age"
  rm "/ram/$name"
done

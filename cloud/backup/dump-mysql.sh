#!/usr/bin/env bash
set -euo pipefail
umask 077
export TMPDIR=/ram
args=(--host="$MYSQL_HOST" --port=3306 --user="${MYSQL_USER:-root}" --batch --skip-column-names)
mysql "${args[@]}" -e 'SELECT VERSION()' > /ram/mysql-version
[[ $(cat /ram/mysql-version) == 8.0.* ]] || { echo 'MySQL 8.0 required; verify server/client compatibility' >&2; exit 1; }
nontransactional=$(mysql "${args[@]}" -e "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='ims_hss_db' AND TABLE_TYPE='BASE TABLE' AND ENGINE <> 'InnoDB'")
[ "$nontransactional" = 0 ] || { echo 'PyHSS has non-InnoDB tables; refusing inconsistent dump' >&2; exit 1; }
bash /app/mysql-counts.sh > /ram/mysql.tsv
mysqldump --host="$MYSQL_HOST" --port=3306 --user="${MYSQL_USER:-root}" --single-transaction --quick \
  --skip-lock-tables --no-tablespaces --set-gtid-purged=OFF --column-statistics=0 \
  --routines --events --triggers --hex-blob --databases ims_hss_db > /ram/pyhss.sql
bash /app/mysql-counts.sh > /ram/mysql-after.tsv

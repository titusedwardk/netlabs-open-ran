#!/usr/bin/env bash
# MYSQL_HOST and MYSQL_PWD come from the pod environment; never put credentials in argv.
set -euo pipefail
# Inside the MySQL pod use the local socket: campus root@localhost allows only the socket (13 Nov 2026).
# The backup job sets MYSQL_HOST and connects over TCP as root@'%'.
args=(--port=3306 --user="${MYSQL_USER:-root}" --batch --skip-column-names)
if [ -n "${MYSQL_HOST:-}" ]; then args=(--host="$MYSQL_HOST" "${args[@]}"); fi
tables=$(mysql "${args[@]}" -e "SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA='ims_hss_db' AND TABLE_TYPE='BASE TABLE' ORDER BY TABLE_NAME")
while IFS= read -r table; do
  [ -n "$table" ] || continue
  [[ $table =~ ^[A-Za-z0-9_]+$ ]] || { echo 'unsupported table identifier' >&2; exit 1; }
  count=$(mysql "${args[@]}" ims_hss_db -e "SELECT COUNT(*) FROM \`$table\`")
  printf '%s\t%s\n' "$table" "$count"
done <<< "$tables"

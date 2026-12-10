#!/usr/bin/env bash
# Run locally on EVERY gnb-node and the cloud voter. Ciphertext only; preview by default.
set -euo pipefail
set +x
HERE=$(cd "$(dirname "$0")" && pwd)
MODE=preview
ROLE=
TOKEN_FILE=
URL=http://10.201.0.248:8088
while [ $# -gt 0 ]; do
  case "$1" in
    --apply) MODE=apply; shift ;;
    --dry-run) MODE=preview; shift ;;
    --role|--token-file|--url)
      [ $# -ge 2 ] || { echo 'option requires a value' >&2; exit 2; }
      case "$1" in
        --role) ROLE=$2 ;;
        --token-file) TOKEN_FILE=$2 ;;
        --url) URL=$2 ;;
      esac
      shift 2 ;;
    *) echo 'usage: node-mirror-setup.sh --role gnb-node|voter --token-file FILE [--url URL] [--apply|--dry-run]' >&2; exit 2 ;;
  esac
done
[[ $ROLE = gnb-node || $ROLE = voter ]] || { echo 'explicit gnb-node or voter role required' >&2; exit 2; }
# Validate URL without contacting it; no credentials in argv/config/logs.
python3 - "$URL" <<'PY'
import sys, urllib.parse
p = urllib.parse.urlsplit(sys.argv[1])
if p.scheme not in ('http', 'https') or not p.hostname or p.username or p.password or p.query or p.fragment:
    raise SystemExit('mirror URL must be HTTP(S), without credentials, query or fragment')
PY
cat <<EOF_PLAN
$MODE: encrypted backup pull on role=$ROLE, from campus read-only endpoint.
Install client, protected token/config and resource-limited 15-minute systemd timer.
Keep 30 days under /var/lib/netlabs5g/backups; verify ciphertext SHA256; never decrypt.
Retain existing copies if primary/tunnel fails. No packages, firewall rules, or cluster changes.
EOF_PLAN
[ "$MODE" = apply ] || exit 0
[ "$EUID" = 0 ] || { echo 'run locally as root' >&2; exit 1; }
[ -n "$TOKEN_FILE" ] || { echo '--token-file required for apply' >&2; exit 2; }
# Token contents never enter shell variables, argv, env or logs.
python3 - "$TOKEN_FILE" <<'PY'
from pathlib import Path
import os,re,stat,sys
p=Path(sys.argv[1]); s=p.lstat()
if not stat.S_ISREG(s.st_mode) or s.st_uid != 0 or s.st_mode & 0o077:
    raise SystemExit('token must be a root-owned regular 0600/0400 file')
if not re.fullmatch(r'[A-Za-z0-9_-]{32,128}', p.read_text().strip()):
    raise SystemExit('invalid mirror token format')
PY
install -d -m 700 /etc/netlabs5g /var/lib/netlabs5g
install -d -m 755 /usr/local/lib/netlabs5g
# Reuse the existing, bounded site downloader unchanged.
install -m 644 "$HERE/../../ran/site/backup_mirror.py" /usr/local/lib/netlabs5g/backup_mirror.py
install -m 644 "$HERE/node_mirror.py" /usr/local/lib/netlabs5g/node_mirror.py
if [ "$TOKEN_FILE" != /etc/netlabs5g/campus-mirror.token ]; then
  install -m 600 "$TOKEN_FILE" /etc/netlabs5g/campus-mirror.token
fi
python3 - "$URL" "$ROLE" <<'PY'
import json,os,sys
path='/etc/netlabs5g/campus-mirror.json'
fd=os.open(path, os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
with os.fdopen(fd,'w') as f:
    json.dump({'url':sys.argv[1],'role':sys.argv[2],'token_file':'/etc/netlabs5g/campus-mirror.token'},f)
os.chmod(path,0o600)
PY
cat > /etc/systemd/system/netlabs5g-campus-mirror.service <<'UNIT'
[Unit]
Description=Pull and verify encrypted campus backups (gnb-node or voter)
Wants=network-online.target
After=network-online.target
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 -B /usr/local/lib/netlabs5g/node_mirror.py --config /etc/netlabs5g/campus-mirror.json
UMask=0077
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/lib/netlabs5g
PrivateTmp=true
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectControlGroups=true
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
CPUQuota=10%
Nice=19
IOSchedulingClass=idle
MemoryMax=256M
# A full first copy may take hours at 512 KiB/s; no default 90-second timeout.
TimeoutStartSec=12h
UNIT
cat > /etc/systemd/system/netlabs5g-campus-mirror.timer <<'UNIT'
[Unit]
Description=Periodic encrypted campus backup pull
[Timer]
OnBootSec=2m
OnUnitActiveSec=15m
RandomizedDelaySec=60
Persistent=true
[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now netlabs5g-campus-mirror.timer
echo 'Enabled. Live check: systemctl start netlabs5g-campus-mirror.service; inspect backup-status.json and a verified manifest on every node.'

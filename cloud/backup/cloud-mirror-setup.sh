#!/usr/bin/env bash
# Run locally on the cloud hub to retain campus ciphertext on a separate disk/site.
# Token is supplied as an existing protected file; its contents are never printed or passed in argv.
set -euo pipefail
set +x
[ "$EUID" = 0 ] || { echo 'run locally as root' >&2; exit 1; }
HERE=$(cd "$(dirname "$0")" && pwd)
TOKEN_FILE=${1:?usage: cloud-mirror-setup.sh TOKEN_FILE}
[ -r "$TOKEN_FILE" ] || { echo 'token file unreadable' >&2; exit 1; }
install -d -m 700 /etc/netlabs5g
install -m 600 "$TOKEN_FILE" /etc/netlabs5g/campus-mirror.token
install -d -m 755 /usr/local/lib/netlabs5g
install -m 644 "$HERE/../../ran/site/backup_mirror.py" /usr/local/lib/netlabs5g/
cat > /etc/netlabs5g/campus-mirror.json <<'EOF'
{"url":"http://10.201.0.248:8088","token_file":"/etc/netlabs5g/campus-mirror.token"}
EOF
chmod 600 /etc/netlabs5g/campus-mirror.json
cat > /etc/systemd/system/netlabs5g-campus-mirror.service <<'EOF'
[Unit]
Description=Pull encrypted campus backups to the cloud
After=network-online.target wg-quick@wg0.service
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /usr/local/lib/netlabs5g/backup_mirror.py --config /etc/netlabs5g/campus-mirror.json
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=/var/lib/netlabs5g
PrivateTmp=true
EOF
install -d -m 700 /var/lib/netlabs5g
cat > /etc/systemd/system/netlabs5g-campus-mirror.timer <<'EOF'
[Unit]
Description=Periodic encrypted campus backup pull
[Timer]
OnBootSec=2m
OnUnitActiveSec=15m
RandomizedDelaySec=60
Persistent=true
[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl enable --now netlabs5g-campus-mirror.timer

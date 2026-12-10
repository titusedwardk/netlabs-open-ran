#!/usr/bin/env bash
# Laptop operator entry point; credentials travel on stdin, never in a repository file or argv.
set -euo pipefail
set +x
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
HUB=${NETLABS5G_HUB:-control-plane}
die() { echo "[backup] $*" >&2; exit 1; }
recipient=${NETLABS5G_BACKUP_RECIPIENT:-}
while [ $# -gt 0 ]; do
  [ $# -ge 2 ] || die 'options require values'
  case "$1" in
    --recipient) recipient=$2 ;;
    *) die 'usage: deploy.sh --recipient age1...   (or NETLABS5G_BACKUP_RECIPIENT, or the public-key file ~/.config/netlabs5g/backup-recipient.pub)' ;;
  esac
  shift 2
done
[ -n "$recipient" ] || { f=${XDG_CONFIG_HOME:-$HOME/.config}/netlabs5g/backup-recipient.pub; [ -r "$f" ] && recipient=$(head -1 "$f"); }
[[ $recipient =~ ^age1[023456789acdefghjklmnpqrstuvwxyz]{58}$ ]] || die '--recipient must be an age X25519 public recipient'
if command -v kubectl >/dev/null && kubectl version --request-timeout=3s >/dev/null 2>&1; then k() { kubectl "$@"; }
else k() { ssh "$HUB" "$(printf "%q " kubectl "$@")"; }; fi
. "$HERE/../k8s-base/deploy-common.sh"
python3 - "$HERE" "$recipient" <<'PY' | k apply -f - >/dev/null
import json, pathlib, sys
here, recipient = pathlib.Path(sys.argv[1]), sys.argv[2]
# One v1 List: kubectl reads a stream starting with '{' as JSON, so YAML '---' separators would not parse.
items = [{'apiVersion': 'v1', 'kind': 'ConfigMap', 'metadata': {'name': name, 'namespace': 'ims'}, 'data': data}
         for name, data in [('backup-age-recipient', {'recipient': recipient}),
                            ('backup-code', {p.name: p.read_text() for p in here.iterdir()
                                             if p.name in ['catalog.py', 'mirror.py', 'dump-mongo.sh', 'dump-mysql.sh',
                                                           'mysql-counts.sh', 'mongo-counts.js', 'encrypt.sh']})]]
print(json.dumps({'apiVersion': 'v1', 'kind': 'List', 'items': items}))
PY
existing=$(k -n ims get secret netlabs5g-backup-mirror --ignore-not-found -o name)
tokfile=${XDG_CONFIG_HOME:-$HOME/.config}/netlabs5g/backup-mirror.token
if [ -z "$existing" ]; then
  # The token is never printed: it goes to a 0600 file on this laptop, from which it is copied to the sites.
  mkdir -p "$(dirname "$tokfile")"
  token=$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')
  (umask 077; printf '%s\n' "$token" > "$tokfile")
  printf '{"apiVersion":"v1","kind":"Secret","metadata":{"name":"netlabs5g-backup-mirror","namespace":"ims"},"stringData":{"token":"%s"}}' "$token" \
    | k create -f - >/dev/null
  unset token
  echo "[backup] mirror token written to $tokfile (mode 600); copy it to each site for backup-mirror on"
fi
site_manifest "$HERE/backup.yaml" | k apply --dry-run=server -f - >/dev/null
site_manifest "$HERE/backup.yaml" | k apply -f -
k -n ims rollout restart deploy/netlabs5g-backup-mirror
k -n ims rollout status deploy/netlabs5g-backup-mirror --timeout=180s
# Update only the monitoring objects needed for backup alerts, without running the broader monitoring deployer.
python3 - "$HERE/../monitoring/rules" <<'PYRULES' | k apply -f - >/dev/null
import json, pathlib, sys, os, subprocess
root = pathlib.Path(sys.argv[1])
data = {name: (root / name).read_text() for name in ['recording.yml', 'alerts.yml']}
if os.environ.get('PLACEMENT') == 'campus':
    data['alerts.yml'] = subprocess.check_output([sys.executable, str(root/'render-alerts.py')], text=True)
print(json.dumps({'apiVersion': 'v1', 'kind': 'ConfigMap', 'metadata': {'name': 'prometheus-rules', 'namespace': 'monitoring'},
                  'data': data}))
PYRULES
k apply -f - < "$HERE/../monitoring/manifests/30-kube-state-metrics.yaml"
k -n monitoring rollout restart deploy/prometheus
k -n monitoring rollout status deploy/kube-state-metrics --timeout=180s
k -n monitoring rollout status deploy/prometheus --timeout=180s
echo '[backup] scheduled 02:00 Etc/UTC; mirror http://10.10.0.248:8088'

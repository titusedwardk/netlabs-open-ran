#!/usr/bin/env bash
# Fast-forward a clean site clone to local HEAD, copy a verified bundle and upgrade.
#   ran/site/push-upgrade.sh site-b bundle.tar.zst
set -euo pipefail
SITE=${1:?usage: push-upgrade.sh site bundle.tar.zst}
[[ $SITE =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]*$ ]] || { echo 'use an SSH site alias' >&2; exit 2; }
BUNDLE=$(readlink -f "${2:?provide bundle.tar.zst}")
FILE=$(basename "$BUNDLE")
[[ $FILE =~ ^oai-gnb-portable-[a-zA-Z0-9._-]+\.tar\.zst$ ]] || exit 2
REPO=$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)
[ -z "$(git -C "$REPO" status --porcelain)" ] || { echo 'commit the release pin, checksums and code before pushing a site upgrade' >&2; exit 1; }
COMMIT=$(git -C "$REPO" rev-parse HEAD)
RELEASE=$(sed -n 's/.*OAI_RELEASE=\([^ ;]*\).*/\1/p' "$REPO/ran/site/bootstrap.sh" | head -1)
( cd "$(dirname "$BUNDLE")" && grep -F "  $FILE" "$REPO/ran/oai/portable/SHA256SUMS" | sha256sum -c - )
tar --zstd -xOf "$BUNDLE" BUILD_INFO | grep -qx "release=$RELEASE"
r() { ssh -o BatchMode=yes "$SITE" "$(printf '%q ' "$@")"; }
# Refuse before pushing any refs, and recheck just before merging.
R=$(r bash -ec 'cd ~/netlabs-ug-5g; test -z "$(git status --porcelain)" || { echo "site working tree has local changes" >&2; exit 1; }; pwd')
REMOTE_HOME=$(r printenv HOME); REMOTE_USER=$(r id -un)
[[ $REMOTE_HOME =~ ^/home/[a-zA-Z0-9._-]+$ ]] || { echo 'expected a normal site user home' >&2; exit 1; }
DEST="$REMOTE_HOME/netlabs5g-bundles/$FILE"
if ! r sudo -n -l /usr/local/bin/netlabs5g-site upgrade --bundle "$DEST" >/dev/null 2>&1; then
  printf 'Site admin must temporarily allow this exact command via visudo, then rerun:\n%s ALL=(root) NOPASSWD: /usr/local/bin/netlabs5g-site upgrade --bundle %s\n' "$REMOTE_USER" "$DEST" >&2
  exit 1
fi
GIT_SSH_COMMAND='ssh -o BatchMode=yes' git -C "$REPO" push "ssh://$SITE$R" "+$COMMIT:refs/remotes/laptop/main"
r bash -ec 'cd "$1"; test -z "$(git status --porcelain)" || { echo "site working tree has local changes" >&2; exit 1; }; git merge --ff-only refs/remotes/laptop/main; test "$(git rev-parse HEAD)" = "$2"' bash "$R" "$COMMIT"
r mkdir -p "$REMOTE_HOME/netlabs5g-bundles"
scp -o BatchMode=yes -- "$BUNDLE" "$SITE:$DEST"
T0=$(r date +%s)
r sudo -n /usr/local/bin/netlabs5g-site upgrade --bundle "$DEST"
r bash -s -- "$T0" <<'REMOTE'
set -euo pipefail
for ((i=0; i<60; i++)); do
  if systemctl is-active --quiet netlabs5g-gnb &&
     journalctl -u netlabs5g-gnb --since "@$1" -o cat --no-pager | grep -q 'on air' &&
     python3 - <<'PY'
import urllib.request
import pathlib, re
site = pathlib.Path('/etc/netlabs5g/site.env').read_text()
ip = re.search(r'^WG_CLIENT_IP=[\"\']?([0-9.]+)', site, re.M).group(1)
text = urllib.request.urlopen(f'http://{ip}:9110/metrics', timeout=3).read().decode()
assert any(line.startswith('netlabs5g_gnb_up{') and float(line.rsplit(' ', 1)[1]) == 1 for line in text.splitlines())
PY
  then echo 'verified: service active, fresh on-air journal entry, cells-on-air = 1'; exit 0; fi
  sleep 2
done
echo 'upgrade did not pass the cell checks; inspect the service journal' >&2
exit 1
REMOTE
printf 'Upgrade verified on %s. Remove the temporary sudoers rule.\n' "$SITE"

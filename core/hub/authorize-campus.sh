#!/usr/bin/env bash
# Local campus host only; add a PUBLIC site SSH key to the restricted relay account.
set -euo pipefail
set +x
[ "$EUID" = 0 ] || { echo 'run locally as root' >&2; exit 1; }
SITE=${1:?usage: authorize-campus.sh SITE PUBLIC_KEY_FILE}; KEY=${2:?public key file}
[[ $SITE =~ ^[a-z0-9][a-z0-9-]{1,30}$ ]] || exit 2
ssh-keygen -lf "$KEY" >/dev/null
python3 - "$SITE" "$KEY" <<'PY'
import os, pathlib, re, sys
site, keyfile = sys.argv[1:]
key = pathlib.Path(keyfile).read_text().strip()
if not re.fullmatch(r'ssh-ed25519 [A-Za-z0-9+/=]{68}( [^\r\n]*)?', key): sys.exit('expected one ed25519 public key')
key = ' '.join(key.split()[:2])
path = pathlib.Path('/etc/ssh/authorized_keys/netlabs-tunnel')
tag = 'netlabs5g-tcp-tunnel:'+site
lines = [l for l in path.read_text().splitlines() if not l.endswith(' '+tag)]
options = 'restrict,port-forwarding,permitopen="127.0.0.1:51822",permitlisten="127.0.0.1:1",command="/bin/false"'
lines.append(options+' '+key+' '+tag)
# Root owns the key file: the tunnel user cannot grant itself broader access.
tmp = path.with_suffix('.tmp')
fd = os.open(tmp, os.O_WRONLY|os.O_CREAT|os.O_TRUNC, 0o644)
with os.fdopen(fd,'w') as f: f.write('\n'.join(lines)+'\n')
os.chmod(tmp, 0o644)
stat = path.stat(); os.chown(tmp, stat.st_uid, stat.st_gid); os.replace(tmp,path)
PY

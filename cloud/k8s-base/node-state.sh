#!/usr/bin/env bash
# Read-only snapshots shared by node-harden.sh and node-audit.sh. No key or cron contents are saved.
set -euo pipefail

node_keys() {
  python3 - <<'PY'
import hashlib, pathlib, pwd, subprocess
paths = {pathlib.Path(p.pw_dir) / '.ssh' / name for p in pwd.getpwall()
         for name in ('authorized_keys', 'authorized_keys2')}
for path in sorted(paths):
    if not path.exists() and not path.is_symlink():
        continue
    data = path.read_bytes()
    print(f'{path}: sha256={hashlib.sha256(data).hexdigest()}')
    if not data.strip():
        print('  EMPTY')
        continue
    result = subprocess.run(['ssh-keygen', '-lf', str(path)], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f'invalid authorized keys: {path}')
    for line in result.stdout.splitlines():
        fields = line.split()
        print('  ' + ' '.join([fields[0], fields[1], fields[-1]]))
PY
}

node_cron() {
  python3 - <<'PY'
import hashlib, json, pathlib, stat
roots = [pathlib.Path('/etc/crontab'), pathlib.Path('/etc/anacrontab'),
         pathlib.Path('/var/spool/cron'), *pathlib.Path('/etc').glob('cron.*')]
paths = set()
for root in roots:
    if root.exists() or root.is_symlink():
        paths.add(root)
        if root.is_dir():
            paths.update(root.rglob('*'))
for path in sorted(paths):
    s = path.lstat()
    row = dict(path=str(path), mode=oct(stat.S_IMODE(s.st_mode)), uid=s.st_uid, gid=s.st_gid)
    if path.is_symlink():
        row['link'] = str(path.readlink())
    if path.is_file():
        row['sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
    print(json.dumps(row, sort_keys=True))
PY
}

node_units() {
  systemctl list-unit-files --state=enabled,enabled-runtime --no-legend --no-pager | LC_ALL=C sort
}

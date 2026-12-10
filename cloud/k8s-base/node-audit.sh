#!/usr/bin/env bash
# Read-only local checks. Run as root on the node; any WARN returns non-zero. Never writes a baseline or a temp file.
set -euo pipefail
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
HERE=$(cd "$(dirname "$0")" && pwd)
# shellcheck source=cloud/k8s-base/node-state.sh
. "$HERE/node-state.sh"
BASE=/var/lib/netlabs5g/baseline
WARNS=0
pass() { echo "PASS: $*"; }
warn() { echo "WARN: $*"; WARNS=$((WARNS + 1)); }
[ $# -eq 0 ] || { echo "usage: node-audit.sh (as root)" >&2; exit 2; }
# $EUID, not id(1): a tampered /usr/bin/id must not decide the root check. Tests define am_root.
declare -F am_root >/dev/null || am_root() { [ "$EUID" = 0 ]; }
am_root || { warn 'run as root to inspect all keys, crontabs, sockets and logins'; exit 1; }

if [ -e /etc/ld.so.preload ] || [ -L /etc/ld.so.preload ]; then
  warn '/etc/ld.so.preload exists (possible loader persistence); inspect it offline'
else pass '/etc/ld.so.preload absent'; fi

if counts=$(python3 - <<'PY'
import pathlib, subprocess, time
missing = None
for _ in range(3):
    proc = {int(p.name) for p in pathlib.Path('/proc').iterdir() if p.name.isdigit()}
    ps = {int(p) for p in subprocess.check_output(['ps', '-e', '-o', 'pid='], text=True).split()}
    missing = (proc - ps) if missing is None else missing & (proc - ps)
    time.sleep(0.1)
missing = {pid for pid in missing if pathlib.Path(f'/proc/{pid}').exists()}
print(f'/proc PIDs={len(proc)}, ps PIDs={len(ps)}; persistently absent from ps: {sorted(missing)}')
raise SystemExit(bool(missing))
PY
); then pass "$counts"; else warn "PID visibility: $counts (races are retried; investigate hidden processes)"; fi

if processes=$(top -b -n1 -w 200 -o %CPU 2>&1) && grep -qE '^[[:space:]]*PID ' <<< "$processes"; then
  pass 'top 10 processes by CPU (top -b -n1 snapshot; first-frame CPU can include earlier activity)'
  awk '/^[[:space:]]*PID / {print; n=10; next} n>0 && NF {print; n--}' <<< "$processes"
else warn "cannot read top: $processes"; fi

# Sample /proc/stat and CRI cumulative CPU together, not ps's lifetime average.
if cpu=$(python3 - <<'PY'
import json, os, pathlib, shutil, subprocess, time
endpoint = 'unix:///run/containerd/containerd.sock'
available = shutil.which('crictl') and pathlib.Path('/run/containerd/containerd.sock').exists()
def host():
    fields = pathlib.Path('/proc/stat').read_text().splitlines()[0].split()[1:]
    ticks = list(map(int, fields))[:8]  # guest/guest_nice are already counted in user/nice
    return sum(ticks) - ticks[3] - ticks[4]
def containers():
    if not available:
        return None
    data = json.loads(subprocess.check_output(
        ['crictl', '--runtime-endpoint', endpoint, '--timeout', '5s', 'stats', '-o', 'json'],
        text=True, stderr=subprocess.DEVNULL, timeout=8))
    return {s['attributes']['id']: int(s['cpu']['usageCoreNanoSeconds']['value']) for s in data['stats']}
error = None
try:
    first = containers()
except (subprocess.SubprocessError, ValueError, KeyError) as ex:
    first = None
    error = type(ex).__name__
a, start = host(), time.monotonic()
time.sleep(2)
try:
    last = containers()
except (subprocess.SubprocessError, ValueError, KeyError) as ex:
    last = None
    error = type(ex).__name__
b, end = host(), time.monotonic()
busy = (b - a) / os.sysconf('SC_CLK_TCK') / (end - start)
if first is None or last is None:
    print(f'node busy={busy:.2f} cores; container total unavailable ({error or "need crictl and containerd"})')
    raise SystemExit(1)
if first.keys() != last.keys():
    print(f'node busy={busy:.2f} cores; containers changed during sample, retry in a quiet interval')
    raise SystemExit(1)
used = sum(max(0, last[k] - first[k]) for k in first) / 1e9 / (end - start)
gap = busy - used
print(f'node busy={busy:.2f} cores; containers={used:.2f} cores; outside containers={gap:.2f} cores (2 s sample)')
raise SystemExit(gap > 3)
PY
); then pass "$cpu"; else warn "$cpu"; fi

compare() {
  local name=$1 file=$2 current=$3
  if [ ! -f "$BASE/$file" ]; then warn "$name baseline missing: $BASE/$file"
  elif diff -u "$BASE/$file" <(if [ -n "$current" ]; then printf '%s\n' "$current"; fi); then pass "$name matches baseline"
  else warn "$name changed since baseline (diff above)"; fi
}
if keys=$(node_keys 2>&1); then
  pass 'authorized_keys fingerprints and file hashes (including forwarding restrictions) collected'
  printf '%s\n' "$keys"
  compare authorized_keys authorized-keys.txt "$keys"
else warn "cannot fingerprint all authorized_keys: $keys"; fi

if effective=$(sshd -T 2>&1); then
  settings=$(awk '$1=="passwordauthentication" || $1=="permitrootlogin" {print}' <<< "$effective")
  if grep -qx 'passwordauthentication no' <<< "$settings" && grep -qx 'permitrootlogin no' <<< "$settings"; then
    pass "effective sshd: ${settings//$'\n'/; }"
  else warn "unsafe effective sshd: ${settings//$'\n'/; }"; fi
  compare 'effective sshd configuration' sshd.txt "$effective"
else warn "cannot read effective sshd: $effective"; fi

if cron=$(node_cron 2>&1); then compare 'user crontabs, /etc/crontab, /etc/anacrontab and /etc/cron.*' cron.txt "$cron"
else warn "cannot inspect crontabs: $cron"; fi
if units=$(node_units 2>&1); then compare 'enabled systemd units' enabled-units.txt "$units"
else warn "cannot inspect enabled units: $units"; fi

# Exact exceptions can be reviewed in /etc/netlabs5g/expected-listeners, one 'tcp|udp|sctp ADDRESS:PORT' per line.
# Port numbers are the host-network listeners used by kubeadm, Calico, MetalLB, node-exporter and the hub.
if sockets=$(python3 - "$BASE" <<'PY'
import ipaddress, pathlib, subprocess, sys
base = pathlib.Path(sys.argv[1])
try:
    active_role = base.parent / 'role'
    role = (active_role if active_role.exists() else base / 'role').read_text().strip()
    wg_port = (base / 'wg-port').read_text().strip()
    web = (base / 'public-web').read_text().strip() == '1'
except OSError:
    print('listener policy baseline missing')
    raise SystemExit(1)
extra = pathlib.Path('/etc/netlabs5g/expected-listeners')
approved = set()
if extra.exists():
    for line in extra.read_text().splitlines():
        line = line.split('#')[0].strip()
        if line:
            protocol, address = line.split()
            approved.add((protocol, address))
output = subprocess.check_output(['ss', '-H', '-l', '-n', '-p', '-A', 'tcp,udp,sctp'], text=True)
unexpected = []
for line in output.splitlines():
    fields = line.split()
    protocol, address = fields[0], fields[4]
    host, port = address.rsplit(':', 1)
    host = host.strip('[]').split('%')[0]
    try:
        loopback = ipaddress.ip_address(host).is_loopback
    except ValueError:
        loopback = False
    ok = (protocol, address) in approved
    if protocol == 'tcp':
        ok |= port in {'22', '9100', '10250', '10256', '9099', '7946'}
        ok |= loopback and port in {'53', '10248', '10249', '10257', '10259', '9094'}
        ok |= role in ('control-plane', 'campus-primary', 'gnb-node', 'voter') and port in {'6443', '2379', '2380'}
        ok |= loopback and port == '7443'
        ok |= role == 'gnb-node' and port == '9110'
        ok |= role in ('control-plane', 'campus-primary', 'gnb-node', 'voter') and loopback and port == '51822'
        ok |= role in ('campus-primary', 'gnb-node', 'voter') and ((loopback and port == '51823') or port in {'9586', '9588'})
        ok |= web and port in {'80', '443'}
    elif protocol == 'udp':
        ok |= role in ('campus-primary', 'gnb-node', 'voter') and port == '51830'
        ok |= port in {'68', '546', '4789', '7946'}  # DHCP, Calico VXLAN, MetalLB memberlist
        ok |= loopback and port in {'53', '323'}
        ok |= role in ('campus-primary', 'gnb-node', 'voter') and loopback and port == '51821'
        ok |= role in ('control-plane', 'campus-primary', 'gnb-node', 'voter') and port == wg_port
    print(('expected: ' if ok else 'UNEXPECTED: ') + line)
    if not ok:
        unexpected.append(line)
print(f'{len(unexpected)} unexpected listening sockets; inspect process ownership even on expected ports')
raise SystemExit(bool(unexpected))
PY
); then pass "listening sockets: $sockets"; else warn "listening sockets: $sockets"; fi

if executables=$(find /tmp /var/tmp /dev/shm -xdev -type f -perm /111 -print 2>&1); then
  if [ -n "$executables" ]; then warn "executables in temporary directories (inspect, do not execute): $executables"
  else pass 'no executable files in /tmp, /var/tmp or /dev/shm'; fi
else warn "cannot inspect temporary directories: $executables"; fi

if logins=$(journalctl --since '24 hours ago' --no-pager -o cat _COMM=sshd 2>&1) && \
    ! grep -q 'No journal files were found' <<< "$logins"; then
  accepted=$(awk '/Accepted / {print}' <<< "$logins" | tail -50)
  pass 'recent Accepted SSH logins from journal (24 hours, last 50; review sources below)'
  printf '%s\n' "${accepted:-(none)}"
elif [ -r /var/log/auth.log ]; then
  accepted=$(awk '/sshd.*Accepted / {print}' /var/log/auth.log | tail -50)
  pass 'Accepted SSH logins from auth.log (last 50; timestamps may predate 24 hours)'
  printf '%s\n' "${accepted:-(none)}"
else warn 'neither the SSH journal nor /var/log/auth.log is readable'; fi
if [[ ${accepted:-} = *'Accepted password '* ]]; then warn 'password SSH login found in the login history'; fi

if [ "$WARNS" -gt 0 ]; then echo "WARN: audit completed with $WARNS warning(s)"; exit 1; fi
pass 'audit completed without warnings (local checks cannot attest a compromised kernel)'

#!/usr/bin/env bash
# Local Ubuntu campus hub; root, after harden/prep. Re-run to reconcile public registry changes.
# Existing key material stays in /etc; only PUBLIC keys are printed.
set -euo pipefail
set +x
[ "$EUID" = 0 ] || { echo 'run locally as root' >&2; exit 1; }
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd)
ETC=/etc/netlabs5g; IF=netlabs5g
for cmd in wg wg-quick python3 ssh-keygen iptables; do command -v "$cmd" >/dev/null || { echo "missing $cmd; run node-prep first" >&2; exit 1; }; done
install -d -m 700 /etc/wireguard "$ETC"
exec 9>/run/netlabs5g-wg-hub.lock
flock -x 9
if [ ! -s "/etc/wireguard/$IF.key" ]; then (umask 077; wg genkey > "/etc/wireguard/$IF.key"); fi
if [ ! -f "/etc/wireguard/$IF.conf" ]; then
  (umask 077; cat > "/etc/wireguard/$IF.conf" <<EOF
[Interface]
Address = 10.200.0.100/24
Table = off
ListenPort = 51820
PostUp = wg set %i private-key /etc/wireguard/$IF.key
EOF
  )
fi
# Upgrade existing campus configs too, before a later wg-quick boot sees the cloud /0.
if grep -q '^Table[[:space:]]*=' "/etc/wireguard/$IF.conf"; then
  sed -i 's/^Table[[:space:]]*=.*/Table = off/' "/etc/wireguard/$IF.conf"
else
  sed -i '/^\[Interface\]$/a Table = off' "/etc/wireguard/$IF.conf"
fi
cat > /etc/sysctl.d/99-netlabs-campus-hub.conf <<'EOF'
net.ipv4.ip_forward = 1
net.ipv4.conf.all.rp_filter = 2
net.ipv4.conf.default.rp_filter = 2
net.ipv4.conf.netlabs5g.rp_filter = 2
EOF
flock -u 9
systemctl enable --now "wg-quick@$IF"
# The interface-specific key exists only after the first wg-quick start.
sysctl -q -p /etc/sysctl.d/99-netlabs-campus-hub.conf
echo 'Record these PUBLIC keys in sites/registry.json campus_hub:'
wg pubkey < "/etc/wireguard/$IF.key"
cat /etc/ssh/ssh_host_ed25519_key.pub
# Restricted account: public-key local forwarding only; no shell, remote forwards or PTY.
getent passwd netlabs-tunnel >/dev/null || useradd --system --create-home --shell /bin/sh netlabs-tunnel
# A locked shadow account may reject pubkeys with some PAM stacks. Disable password expiry; SSH forbids passwords.
usermod --expiredate '' --password '*' netlabs-tunnel
install -d -m 755 /etc/ssh/authorized_keys
touch /etc/ssh/authorized_keys/netlabs-tunnel
chown root:root /etc/ssh/authorized_keys/netlabs-tunnel
chmod 644 /etc/ssh/authorized_keys/netlabs-tunnel
[ -f /etc/ssh/sshd_config.d/01-netlabs-keyonly.conf ] || { echo 'run node-harden --role campus-primary first' >&2; exit 1; }
sshd -t
sshd -T -C user=netlabs-tunnel,host=localhost,addr=10.10.0.1 | grep -qx 'permitopen 127.0.0.1:51822'
# Keep code outside the checkout so the relay and cloud link survive checkout moves.
install -d -m 755 /usr/local/lib/netlabs5g
install -m 644 "$ROOT/ran/site/udp_over_tcp.py" "$ROOT/ran/site/tcp_tunnel.py" /usr/local/lib/netlabs5g/
cat > /etc/systemd/system/netlabs5g-campus-relay.service <<'EOF'
[Unit]
Description=Campus sites SSH UDP relay (loopback only)
After=network.target wg-quick@netlabs5g.service
[Service]
User=netlabs-tunnel
ExecStart=/usr/bin/python3 /usr/local/lib/netlabs5g/udp_over_tcp.py hub --listen 127.0.0.1:51822 --udp 127.0.0.1:51820
Restart=always
RestartSec=3
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
[Install]
WantedBy=multi-user.target
EOF
if [ ! -s "$ETC/campus-cloud.key" ]; then ssh-keygen -q -t ed25519 -N '' -f "$ETC/campus-cloud.key"; fi
echo 'Authorize this PUBLIC key on cloud using cloud/tunnel-tcp/authorize.sh --apply core1:'
cat "$ETC/campus-cloud.key.pub"
python3 - "$ROOT/sites/registry.json" "$ETC" <<'PY'
import json, os, sys
reg = json.load(open(sys.argv[1])); etc = sys.argv[2]; c = reg['core']; t = c['tcp_fallback']
host, port = t['ssh'].rsplit(':', 1)
if not t['host_key']: sys.exit('cloud SSH host key must be pinned')
with open(etc+'/campus-cloud.known_hosts', 'w') as f: f.write(host+' '+t['host_key']+'\n')
cfg = {'wg_if': 'netlabs5g', 'peer': c['wg_server_pubkey'], 'udp_endpoint': c['wg_endpoint'],
       'hub_ip': c['wg_server_ip'], 'mode': 'tcp', 'local_udp': 51821, 'forward_port': 51823,
       'hub_relay': '127.0.0.1:51822', 'ssh': {'host': host, 'port': int(port), 'user': t['user'],
       'key': etc+'/campus-cloud.key', 'known_hosts': etc+'/campus-cloud.known_hosts'}}
with open(etc+'/campus-cloud.json', 'w') as f: json.dump(cfg, f)
os.chmod(etc+'/campus-cloud.json', 0o600)
PY
cat > /etc/systemd/system/netlabs5g-campus-cloud.service <<'EOF'
[Unit]
Description=Campus to cloud WireGuard over SSH (UDP egress blocked)
After=network-online.target wg-quick@netlabs5g.service
Wants=network-online.target
[Service]
ExecStart=/usr/bin/python3 /usr/local/lib/netlabs5g/tcp_tunnel.py --config /etc/netlabs5g/campus-cloud.json --state /run/netlabs5g/campus-cloud.json
Restart=always
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true
[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now netlabs5g-campus-relay.service netlabs5g-campus-cloud.service
if python3 - "$ROOT/sites/registry.json" <<'PYKEY'
import json,sys
c=json.load(open(sys.argv[1]))['campus_hub']
sys.exit(0 if c['wg_server_pubkey'] and c['tcp_fallback']['host_key'] else 1)
PYKEY
then
  actual=$(wg pubkey < "/etc/wireguard/$IF.key")
  expected=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["campus_hub"]["wg_server_pubkey"])' "$ROOT/sites/registry.json")
  [ "$actual" = "$expected" ] || { echo 'campus public key does not match registry' >&2; exit 1; }
  bash "$HERE/reconcile.sh" campus --apply
else
  echo 'Public-key collection complete: record BOTH campus public keys in the registry, then re-run campus-setup.sh.'
fi

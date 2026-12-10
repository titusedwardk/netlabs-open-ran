#!/usr/bin/env bash
# Run on dell-worker as root. Never pass a join token as an argument or environment variable.
set -euo pipefail
set +x
HERE=$(cd "$(dirname "$0")" && pwd)
STATE=/etc/netlabs5g/remote-worker
MODE=; TCP=0; YES=0; PUB=; IP=10.200.0.100
usage() { echo 'remote-worker.sh --keygen|--configure|--preflight-internet|--preflight|--join|--check|--leave [--hub-public-key KEY] [--node-ip 10.200.0.100] [--tcp-fallback] [--yes]'; }
die() { echo "[remote-worker] $*" >&2; exit 1; }
while [ $# -gt 0 ]; do
  case "$1" in
    --keygen|--configure|--preflight-internet|--preflight|--join|--check|--leave) [ -z "$MODE" ] || die 'choose one action'; MODE=$1; shift ;;
    --tcp-fallback) TCP=1; shift ;; --yes) YES=1; shift ;;
    --hub-public-key|--node-ip) [ $# -ge 2 ] || die 'missing value'; case "$1" in --hub-public-key) PUB=$2 ;; *) IP=$2 ;; esac; shift 2 ;;
    --help) usage; exit 0 ;; *) usage >&2; exit 2 ;;
  esac
done
[ -n "$MODE" ] || { usage >&2; exit 2; }
[[ $IP =~ ^10\.200\.0\.(10[0-9]|11[0-9])$ ]] || die 'node IP must be in .100-.119'
[ "$EUID" = 0 ] || die 'run as root'
internet_preflight() {
  local target code body good=1
  body=$(mktemp); trap 'rm -f "$body"' RETURN
  for target in https://registry.k8s.io/v2/ https://registry-1.docker.io/v2/ https://auth.docker.io/token https://quay.io/v2/ https://ghcr.io/v2/ https://pkgs.k8s.io/core:/stable:/v1.30/deb/Release.key https://dl.k8s.io/release/v1.30.14/bin/linux/amd64/kubeadm.sha256 https://deb.debian.org/debian/; do
    if ! code=$(curl -sS -L --proto '=https' --proto-redir '=https' --connect-timeout 5 --max-time 20 -o "$body" -w '%{http_code}' "$target"); then
      echo "FAIL HTTPS $target (DNS/TLS/connectivity)" >&2; good=0; continue
    fi
    if grep -Eqi 'Web Filter Violation|FortiGuard|FortiGate|Access Denied' "$body"; then
      echo "FAIL HTTPS $target (campus web filter)" >&2; good=0
    elif [[ $code = 2?? ]] || { [[ $target = */v2/ ]] && [ "$code" = 401 ]; }; then
      echo "PASS HTTPS $target ($code)"
    else echo "FAIL HTTPS $target (HTTP $code)" >&2; good=0; fi
  done
  rm -f "$body"; trap - RETURN
  [ "$good" = 1 ] || die 'preflight failed; request campus allow-listing before joining'
}
if [ "$MODE" = --preflight-internet ]; then internet_preflight; exit 0; fi
if [ "$MODE" = --check ]; then
  # No config dump (PrivateKey), mutation, ping, registry request or SSH.
  for unit in wg-quick@netlabs5g kubelet netlabs5g-tunnel-tcp; do systemctl is-active "$unit" || true; done
  ip -4 addr show dev netlabs5g 2>/dev/null || true
  wg show netlabs5g latest-handshakes 2>/dev/null || true
  [ ! -f "$STATE/wg.pub" ] || { printf 'node public key: '; cat "$STATE/wg.pub"; }
  exit 0
fi
if [ "$MODE" = --leave ]; then
  echo 'Operator runs on laptop first: ssh control-plane kubectl drain dell-worker --ignore-daemonsets --delete-emptydir-data'
  echo 'Retain/migrate PVCs first. Then operator runs: ssh control-plane kubectl delete node dell-worker'
  echo 'Then: python3 core/site-admin.py remove-node dell-worker; cloud/tunnel-tcp/authorize.sh --remove dell-worker'
  echo 'Local action with --yes: kubeadm reset -f; stop kubelet and tunnel services. Data and keys are retained.'
  [ "$YES" = 1 ] || exit 0
  kubeadm reset -f
  systemctl disable --now kubelet wg-quick@netlabs5g
  if systemctl cat netlabs5g-tunnel-tcp.service >/dev/null 2>&1; then systemctl disable --now netlabs5g-tunnel-tcp; fi
  exit 0
fi
if [ "$MODE" = --keygen ]; then
  umask 077; install -d -m 700 "$STATE"
  [ -s "$STATE/wg.key" ] || wg genkey > "$STATE/wg.key"
  wg pubkey < "$STATE/wg.key" > "$STATE/wg.pub"
  [ -s "$STATE/tcp-key" ] || ssh-keygen -q -t ed25519 -N '' -f "$STATE/tcp-key"
  echo 'WireGuard PUBLIC key (enrol on laptop):'; cat "$STATE/wg.pub"
  echo 'TCP fallback PUBLIC key (authorize on laptop if needed):'; cat "$STATE/tcp-key.pub"
  exit 0
fi
if [ "$MODE" = --configure ]; then
  [ -s "$STATE/wg.key" ] || die 'run --keygen first'
  [[ $PUB =~ ^[A-Za-z0-9+/]{42}[AEIMQUYcgkosw048]=$ ]] || die '--hub-public-key is required'
  [ ! -f /etc/kubernetes/kubelet.conf ] || die 'already joined; use --check (tunnel transport changes need a maintenance window)'
  umask 077; install -d -m 700 /etc/wireguard
  # The only on-disk private key is local root-only WireGuard state; never displayed or copied off this node.
  { printf '[Interface]\nPrivateKey = '; cat "$STATE/wg.key"
    printf 'Address = %s/24\nMTU = %s\n\n[Peer]\nPublicKey = %s\nEndpoint = %s\nAllowedIPs = 10.200.0.0/24, 10.10.0.0/24\nPersistentKeepalive = 25\n' \
      "$IP" "$([ "$TCP" = 1 ] && echo 1280 || echo 1420)" "$PUB" "$([ "$TCP" = 1 ] && echo 127.0.0.1:51821 || echo 203.0.113.11:51820)"
  } > /etc/wireguard/netlabs5g.conf
  printf '%s\n' "$TCP" > "$STATE/tcp"
  printf '%s\n' "$IP" > "$STATE/ip"
  printf '%s\n' "$PUB" > "$STATE/hub.pub"
  if [ "$TCP" = 1 ]; then
    [ -s "$STATE/known_hosts" ] || die "copy the console-verified hub SSH host public key into $STATE/known_hosts first"
    install -d /usr/local/lib/netlabs5g-tunnel
    install -m 644 "$HERE/../../ran/site/"{tcp_tunnel,udp_over_tcp}.py /usr/local/lib/netlabs5g-tunnel/
    python3 - "$STATE" "$PUB" <<'PY'
import json, sys
from pathlib import Path
state, peer = sys.argv[1:]
Path(state, 'tcp.json').write_text(json.dumps({
    'wg_if': 'netlabs5g', 'peer': peer, 'hub_ip': '10.200.0.1', 'mode': 'tcp',
    'udp_endpoint': '203.0.113.11:51820', 'local_udp': 51821,
    'forward_port': 51822, 'hub_relay': '127.0.0.1:51822',
    'ssh': {'key': state+'/tcp-key', 'known_hosts': state+'/known_hosts',
            'user': 'user', 'host': '203.0.113.11', 'port': 22}}))
PY
    cat > /etc/systemd/system/netlabs5g-tunnel-tcp.service <<UNIT
[Unit]
Description=WireGuard TCP fallback (cloud/tunnel-tcp relay)
After=network-online.target wg-quick@netlabs5g.service
Wants=network-online.target wg-quick@netlabs5g.service
[Service]
ExecStart=/usr/bin/python3 /usr/local/lib/netlabs5g-tunnel/tcp_tunnel.py --config $STATE/tcp.json
Restart=always
RestartSec=5
[Install]
WantedBy=multi-user.target
UNIT
  elif systemctl cat netlabs5g-tunnel-tcp.service >/dev/null 2>&1; then
    systemctl disable --now netlabs5g-tunnel-tcp
  fi
  # Clamp inner TCP before VXLAN encapsulation/after decapsulation, for both tunnel transports.
  # Cloud pods keep their existing interfaces/MTU. 1280 WG - 50 VXLAN - 40 IPv4/TCP = 1190.
  cat > /etc/nftables.d/netlabs5g-mss.nft <<'NFT'
add table inet netlabs5g_mss
flush table inet netlabs5g_mss
table inet netlabs5g_mss {
  chain forward {
    type filter hook forward priority mangle; policy accept;
    tcp flags & syn == syn tcp option maxseg size > 1190 tcp option maxseg size set 1190
  }
}
NFT
  nft -c -f /etc/nftables.d/netlabs5g-mss.nft
  cat > /etc/systemd/system/netlabs5g-mss.service <<'UNIT'
[Unit]
Description=Remote VXLAN TCP MSS budget
After=nftables.service
[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/sbin/nft -f /etc/nftables.d/netlabs5g-mss.nft
[Install]
WantedBy=multi-user.target
UNIT
  systemctl daemon-reload
  systemctl enable --now netlabs5g-mss
  systemctl enable wg-quick@netlabs5g
  systemctl restart wg-quick@netlabs5g
  if [ "$TCP" = 1 ]; then systemctl enable --now netlabs5g-tunnel-tcp; fi
  echo 'Configured. Run --preflight after hub enrolment, then --join.'
  exit 0
fi
[ -s "$STATE/hub.pub" ] || die 'run --configure first'
TCP=$(cat "$STATE/tcp"); IP=$(cat "$STATE/ip")
preflight() {
  local hs end
  [ "$(kubeadm version -o short)" = v1.30.14 ] || die 'kubeadm must be exactly 1.30.14'
  [ "$(kubelet --version)" = 'Kubernetes v1.30.14' ] || die 'kubelet must be exactly 1.30.14'
  [ "$(wc -l < /proc/swaps)" = 1 ] || die 'swap is enabled'
  ip -4 route get 10.10.0.11 | grep -q 'dev netlabs5g' || die 'API route does not use WireGuard'
  # A UDP send success proves nothing; only an authenticated handshake plus a reply proves the path.
  end=$((SECONDS+15))
  while (( SECONDS < end )); do
    hs=$(wg show netlabs5g latest-handshakes | awk '{print $2}')
    if [[ $hs =~ ^[0-9]+$ ]] && (( $(date +%s) - hs < 150 )) && ping -n -c 1 -W 1 10.200.0.1 >/dev/null 2>&1; then break; fi
    sleep 1
  done
  (( SECONDS < end )) || die "no authenticated handshake/reply within 15s (tcp=$TCP). Check hub enrolment; if UDP 51820 is blocked use --tcp-fallback and cloud/tunnel-tcp."
  internet_preflight
  curl -sk --connect-timeout 5 --max-time 10 -o /dev/null https://10.10.0.11:6443/livez || die 'API TCP/TLS unreachable through tunnel'
  echo "PASS tunnel transport=$([ "$TCP" = 1 ] && echo TCP || echo UDP), API and registry reachability"
}
preflight
[ "$MODE" = --join ] || exit 0
[ ! -f /etc/kubernetes/kubelet.conf ] || { echo 'Already joined; use --check and verify on laptop.'; exit 0; }
[ "$(hostname -s)" = dell-worker ] || die 'expected hostname dell-worker'
# kubeadm normally writes the bootstrap token temporarily on disk. Redirect that one file into tmpfs.
[ "$(findmnt -n -o FSTYPE /run)" = tmpfs ] || die '/run must be tmpfs for bootstrap credentials'
install -d -m 700 /run/netlabs5g-join /etc/kubernetes
[ ! -e /etc/kubernetes/bootstrap-kubelet.conf ] && [ ! -L /etc/kubernetes/bootstrap-kubelet.conf ] || die 'stale bootstrap kubeconfig; review locally'
ln -s /run/netlabs5g-join/bootstrap-kubelet.conf /etc/kubernetes/bootstrap-kubelet.conf
trap 'rm -f /etc/kubernetes/bootstrap-kubelet.conf /run/netlabs5g-join/bootstrap-kubelet.conf' EXIT
# Parse a hidden prompt without eval. All kubeadm output is suppressed because errors can quote credentials.
python3 "$HERE/remote-join.py" "$IP"
echo 'Join complete. Operator runs on laptop:'
echo 'ssh control-plane kubectl label node control-plane worker netlabs5g.io/location=cloud --overwrite'
echo 'ssh control-plane kubectl taint node dell-worker netlabs5g.io/remote=true:NoSchedule --overwrite'
echo 'ssh control-plane kubectl label node dell-worker netlabs5g.io/location=remote node.kubernetes.io/exclude-from-external-load-balancers=true --overwrite'

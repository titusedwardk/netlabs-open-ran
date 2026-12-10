#!/usr/bin/env bash
# First step on Debian 12/13 or Ubuntu 24.04, as root at the provider console. Re-running preserves the first baseline.
# Usage: node-harden.sh --env site/local-lan.example.env --authorized-keys FILE --role control-plane|worker|remote-worker|campus-primary [--lan-ssh-sources CIDRs] [--new-password]
# Env: ADMIN_SSH_SOURCES (space-separated CIDRs), UNDERLAY_CIDR, POD_CIDR, SERVICE_CIDR, WG_SUBNET, WG_PORT,
#      PUBLIC_WEB=0|1 (TCP 80/443), PUBLIC_TCP_PORTS (space-separated extra public TCP ports, e.g. "8000").
set -euo pipefail
set +x
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export LC_ALL=C
HERE=$(cd "$(dirname "$0")" && pwd)
# shellcheck source=cloud/k8s-base/node-state.sh
. "$HERE/node-state.sh"
die() { echo "[harden] $*" >&2; exit 1; }
say() { echo "[harden] $*"; }
ADMIN=user; KEYS=""; ROLE=""; ENV_FILE=""; NEW_PASSWORD=0; APPLY=0; PREVIEW=0
while [ $# -gt 0 ]; do
  case "$1" in
    --apply) APPLY=1; shift ;;
    --preview) PREVIEW=1; shift ;;
    --new-password) NEW_PASSWORD=1; shift ;;
    --admin-user|--authorized-keys|--role|--env|--admin-ssh-sources|--wg-port|--public-web|--public-tcp-ports|--lan-ssh-sources)
      [ $# -ge 2 ] || die "$1 needs a value"
      case "$1" in
        --lan-ssh-sources) LAN_SSH_SOURCES=$2 ;; --admin-user) ADMIN=$2 ;; --authorized-keys) KEYS=$2 ;; --role) ROLE=$2 ;; --env) ENV_FILE=$2 ;;
        --admin-ssh-sources) SSH_SOURCES=$2 ;; --wg-port) PORT=$2 ;; --public-web) WEB=$2 ;; --public-tcp-ports) TCP_PORTS=$2 ;;
      esac
      shift 2 ;;
    *) die "unknown argument: $1" ;;
  esac
done
# $EUID, not id(1): a tampered /usr/bin/id must not decide the root check. Tests define am_root.
declare -F am_root >/dev/null || am_root() { [ "$EUID" = 0 ]; }
am_root || die "must run as root from the provider console"
if [ -n "$ENV_FILE" ]; then
  # Site profiles are trusted shell files, as in node-prep/cluster-init's render flow.
  # shellcheck disable=SC1090
  . "$ENV_FILE"
fi
ADMIN_SSH_SOURCES=${SSH_SOURCES-${ADMIN_SSH_SOURCES:-}}
WG_PORT=${PORT-${WG_PORT:-51820}}; PUBLIC_WEB=${WEB-${PUBLIC_WEB:-0}}
UNDERLAY_CIDR=${UNDERLAY_CIDR:-10.10.0.0/24}
POD_CIDR=${POD_CIDR:-10.244.0.0/16}; SERVICE_CIDR=${SERVICE_CIDR:-10.96.0.0/12}; WG_SUBNET=${WG_SUBNET:-10.200.0.0/24}
PEER_MONITORING_CIDRS=${PEER_MONITORING_CIDRS:-}
PUBLIC_TCP_PORTS=${TCP_PORTS-${PUBLIC_TCP_PORTS:-}}
[[ $ADMIN =~ ^[a-z_][a-z0-9_-]*$ ]] && [ "$ADMIN" != root ] || die "invalid admin account"
case "$ROLE" in control-plane|worker|remote-worker|campus-primary|gnb-node|voter) ;; *) die "--role control-plane|worker is required (also remote-worker, campus-primary, gnb-node, voter)" ;; esac
HA_ROLE=0
if [ "$ROLE" = gnb-node ] || [ "$ROLE" = voter ] || [ "${HA_MESH:-0}" = 1 ]; then HA_ROLE=1; fi
MESH_SUBNET=${MESH_SUBNET:-10.202.0.0/24}; MESH_PORT=${MESH_PORT:-51830}
for source in ${ADMIN_TUNNEL_SOURCES:-10.200.0.2}; do
  [[ $source =~ ^10\.200\.0\.[0-9]{1,3}(/32)?$ ]] || die "ADMIN_TUNNEL_SOURCES must be addresses in 10.200.0.0/24: $source"
done
# Cloud pairs use loopback TCP relays: cloud exposes no new mesh UDP port by default.
MESH_UPLINK_SOURCES=${MESH_UPLINK_SOURCES-$([ "$ROLE" = voter ] && echo '' || echo '10.0.0.0/8')}
[[ $MESH_PORT =~ ^[0-9]{1,5}$ ]] && [ "$MESH_PORT" -ge 1 ] && [ "$MESH_PORT" -le 65535 ] || die 'invalid MESH_PORT'
if [ "$HA_ROLE" = 1 ]; then
  [ "$MESH_SUBNET" = 10.202.0.0/24 ] || die 'MESH_SUBNET must be 10.202.0.0/24'
  [ "$NEW_PASSWORD" = 0 ] || die 'HA roles: set console password interactively with passwd'
fi
case "$PUBLIC_WEB" in 0|1) ;; *) die "PUBLIC_WEB must be 0 or 1" ;; esac
[[ $WG_PORT =~ ^[0-9]+$ ]] && [ "$WG_PORT" -ge 1 ] && [ "$WG_PORT" -le 65535 ] || die "invalid WG_PORT"
for port in $PUBLIC_TCP_PORTS; do
  [[ $port =~ ^[0-9]{1,5}$ ]] && [ "$port" -ge 1 ] && [ "$port" -le 65535 ] && [ "$port" != 22 ] \
    || die "invalid PUBLIC_TCP_PORTS entry: $port"
done
[ "$ROLE" = remote-worker ] || [ "$ROLE" = campus-primary ] || [ "$ROLE" = gnb-node ] || [ -n "$ADMIN_SSH_SOURCES" ] || die "set ADMIN_SSH_SOURCES to the laptop/site public CIDRs (or --admin-ssh-sources)"
if [ "$ROLE" = remote-worker ]; then
  [ "$NEW_PASSWORD" = 0 ] || die "remote-worker: set the console password interactively with passwd first"
  ADMIN_SSH_SOURCES=${LAN_SSH_SOURCES:-}
  [ "$PUBLIC_WEB" = 0 ] && [ -z "$PUBLIC_TCP_PORTS" ] || die 'remote-worker cannot expose public services'
fi
if [ "$ROLE" = campus-primary ] || [ "$ROLE" = gnb-node ]; then
  [ "$NEW_PASSWORD" = 0 ] || die 'campus-primary: set console password interactively with passwd'
  [ "$PUBLIC_WEB" = 0 ] && [ -z "$PUBLIC_TCP_PORTS" ] || die 'campus-primary cannot expose public services'
  ADMIN_SSH_SOURCES="${LAN_SSH_SOURCES:-10.0.0.0/8} $ADMIN_SSH_SOURCES"
fi
# Existing role defaults are preserved. New HA hardening always previews unless --apply.
if [ "$PREVIEW" = 1 ] || { [ "$HA_ROLE" = 1 ] && [ "$APPLY" = 0 ]; }; then
  say "preview role=$ROLE: key-only SSH, nft prerouting guard; HA mesh=$HA_ROLE $MESH_SUBNET UDP $MESH_PORT from ${MESH_UPLINK_SOURCES:-loopback-only}"
  say 'HA API/etcd are mesh-only; kubelet mesh/pod-only; site tunnel and gNB exporter retained on gnb-node. No mutation. Use --apply.'
  exit 0
fi
[ -s "$KEYS" ] && ssh-keygen -lf "$KEYS" >/dev/null 2>&1 || die "--authorized-keys must be a nonempty public-key file"
# ssh-keygen can accept a mixed file with one good key; validate every non-comment line too.
while IFS= read -r line || [ -n "$line" ]; do
  [[ $line =~ ^[[:space:]]*(#|$) ]] && continue
  ssh-keygen -lf /dev/stdin <<< "$line" >/dev/null 2>&1 || die "invalid line in authorized-keys file"
done < "$KEYS"
ACCOUNT=$(getent passwd "$ADMIN") || die "create the admin account first"
IFS=: read -r _ _ ADMIN_UID ADMIN_GID _ ADMIN_HOME _ <<< "$ACCOUNT"
[ "$ADMIN_UID" != 0 ] && [[ $ADMIN_HOME = /* && $ADMIN_HOME != / ]] || die "admin must have a non-root UID and home"
if [ "$NEW_PASSWORD" = 0 ]; then
  [ "$(passwd -S "$ADMIN" | awk '{print $2}')" = P ] || die "admin has no usable console password; use --new-password"
fi
if ! command -v python3 >/dev/null 2>&1; then
  apt-get update
  apt-get install -y python3
fi
WG_ADMIN_RANGE=$(python3 - "$HERE/../../sites/registry.json" "$UNDERLAY_CIDR" "$ADMIN_SSH_SOURCES" "$ROLE" <<'PY'
import ipaddress, json, sys
lan = ipaddress.ip_network(sys.argv[2], strict=True)
if lan.version != 4:
    raise ValueError('UNDERLAY_CIDR must be IPv4')
sources = sys.argv[3].split()
if not sources and sys.argv[4] not in ("remote-worker", "campus-primary", "gnb-node"):
    raise ValueError('ADMIN_SSH_SOURCES must contain at least one CIDR')
for source in sources:
    ipaddress.ip_network(source, strict=True)
lo, hi = json.load(open(sys.argv[1]))['core']['admin_client_range'].split('-')
lo, hi = ipaddress.IPv4Address(lo), ipaddress.IPv4Address(hi)
if lo > hi:
    raise ValueError('invalid admin_client_range')
print(f'{lo}-{hi}')
PY
)
# These ranges are written into nftables code: only private IPv4 networks are accepted.
python3 - "$UNDERLAY_CIDR" "$POD_CIDR" "$SERVICE_CIDR" "$WG_SUBNET" "$MESH_SUBNET" $MESH_UPLINK_SOURCES $PEER_MONITORING_CIDRS <<'PY' || die "UNDERLAY/POD/SERVICE_CIDR and WG_SUBNET must be private IPv4 CIDRs"
import ipaddress, sys
for cidr in sys.argv[1:]:
    net = ipaddress.ip_network(cidr, strict=True)
    if net.version != 4 or not net.is_private:
        raise ValueError(cidr)
PY
UPLINK=$(ip -4 route show default | awk '/dev/ {for(i=1;i<=NF;i++) if($i=="dev") {print $(i+1); exit}}')
[[ $UPLINK =~ ^[a-zA-Z0-9_.:-]+$ ]] && [ -d "/sys/class/net/$UPLINK/device" ] || die "no physical default-route interface found"
V6_UPLINK=$(ip -6 route show default | awk '/dev/ {for(i=1;i<=NF;i++) if($i=="dev") {print $(i+1); exit}}')
[ -z "$V6_UPLINK" ] || [ "$V6_UPLINK" = "$UPLINK" ] || die "IPv6 has a different uplink; review the firewall before proceeding"

STATE=/var/lib/netlabs5g; BASE=$STATE/baseline
install -d -m 700 "$STATE"
rm -f "$STATE/hardened"
if [ -e /etc/ld.so.preload ] || [ -L /etc/ld.so.preload ]; then
  say '!!! WARNING: /etc/ld.so.preload exists. Quarantining it; investigate before trusting this host !!!'
  [ ! -L /root/quarantine ] || die 'quarantine must not be a symlink'
  install -d -m 700 /root/quarantine
  PRELOAD_QUARANTINE=$(mktemp -d "/root/quarantine/preload-$(date -u +%Y%m%dT%H%M%SZ).XXXXXX")
  mv /etc/ld.so.preload "$PRELOAD_QUARANTINE/ld.so.preload"
fi
# Rebuild time only: packages come from the Debian mirror, never from the old disks.
apt-get update
apt-get install -y openssh-server nftables unattended-upgrades python3 sudo
usermod -aG sudo "$ADMIN"
[ ! -L "$ADMIN_HOME/.ssh" ] || die ".ssh must not be a symlink"
install -d -m 700 -o "$ADMIN_UID" -g "$ADMIN_GID" "$ADMIN_HOME/.ssh"
[ ! -L "$ADMIN_HOME/.ssh/authorized_keys" ] || die "authorized_keys must not be a symlink"
KEY_COPY=$(mktemp "$STATE/keys.XXXXXX")
trap 'rm -f "$KEY_COPY"' EXIT
cat "$KEYS" > "$KEY_COPY"
install -m 600 -o "$ADMIN_UID" -g "$ADMIN_GID" "$KEY_COPY" "$ADMIN_HOME/.ssh/authorized_keys"
rm -f "$KEY_COPY"

install -d -m 755 /etc/ssh/sshd_config.d
SSH_ALLOW_USERS=$ADMIN
SSH_CONFIG=/etc/ssh/sshd_config.d/10-netlabs5g.conf
if [ "$ROLE" = campus-primary ] || [ "$ROLE" = gnb-node ]; then
  SSH_ALLOW_USERS="$ADMIN netlabs-tunnel"
  SSH_CONFIG=/etc/ssh/sshd_config.d/01-netlabs-keyonly.conf
  rm -f /etc/ssh/sshd_config.d/10-netlabs5g.conf
fi
cat > "$SSH_CONFIG" <<SSH
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
PubkeyAuthentication yes
AllowUsers $SSH_ALLOW_USERS
MaxAuthTries 3
LoginGraceTime 20
X11Forwarding no
AllowAgentForwarding no
AllowTcpForwarding local
SSH
if [ "$ROLE" = campus-primary ] || [ "$ROLE" = gnb-node ]; then
  cat >> "$SSH_CONFIG" <<'SSH'
Match User netlabs-tunnel
    AuthorizedKeysFile /etc/ssh/authorized_keys/%u
    AuthenticationMethods publickey
    AllowTcpForwarding local
    PermitOpen 127.0.0.1:51822
    PermitListen none
    PermitTTY no
    ForceCommand /bin/false
Match all
SSH
fi
sshd -t
# OpenSSH uses the FIRST value: fail if the image's main config or an earlier drop-in overrides ours.
check_sshd() {
  local effective expected
  effective=$(sshd -T "$@")
  local user users=0
  for expected in 'passwordauthentication no' 'kbdinteractiveauthentication no' 'permitrootlogin no' \
      'pubkeyauthentication yes' 'maxauthtries 3' 'logingracetime 20' \
      'x11forwarding no' 'allowagentforwarding no' 'allowtcpforwarding local'; do
    grep -qxF "$expected" <<< "$effective" || die "sshd overrides '$expected'; fix the image config from this console"
  done
  # sshd -T prints one 'allowusers' line per entry, and AllowUsers appends across files: require the exact set.
  for user in $SSH_ALLOW_USERS; do
    grep -qxF "allowusers $user" <<< "$effective" || die "sshd AllowUsers lacks '$user'; fix the image config from this console"
    users=$((users + 1))
  done
  [ "$(grep -c '^allowusers ' <<< "$effective")" = "$users" ] || die "sshd AllowUsers has extra entries; fix the image config from this console"
}
check_sshd
for source in $ADMIN_SSH_SOURCES "${WG_ADMIN_RANGE%-*}"; do
  check_sshd -C "user=$ADMIN,host=localhost,addr=${source%/*}"
  check_sshd -C "user=root,host=localhost,addr=${source%/*}"
done
# The laptop/site TCP fallback is ssh -L 127.0.0.1:51822, restricted further by authorize.sh's permitopen.
# Ubuntu 24.04 uses socket activation; do not disable/restart ssh.socket.
if systemctl is-active --quiet ssh.service; then systemctl reload ssh.service; fi
say '!!! TEST A NEW KEY LOGIN FROM A SECOND TERMINAL BEFORE CLOSING THIS CONSOLE !!!'
passwd -l root >/dev/null
if [ "$NEW_PASSWORD" = 1 ]; then
  password=$(python3 -c 'import secrets, string; print("".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(24)))')
  printf '%s:%s\n' "$ADMIN" "$password" | chpasswd
  printf '\n!!! STORE OFFLINE: new console/sudo password for %s (printed once): %s\n' "$ADMIN" "$password"
  unset password
fi

install -d -m 755 /etc/nftables.d
RULES=$(mktemp "$STATE/firewall.XXXXXX")
trap 'rm -f "$KEY_COPY" "$RULES"' EXIT
cat > "$RULES" <<NFT
# Only our table is replaced, atomically. Never flush the Kubernetes/Calico/MetalLB ruleset.
add table inet netlabs5g_host
flush table inet netlabs5g_host
table inet netlabs5g_host {
  chain uplink_new {
    # After conntrack, BEFORE Kubernetes DNAT: public NodePorts/LoadBalancers cannot bypass this guard.
    type filter hook prerouting priority -110; policy accept;
    iifname "lo" accept
NFT
if [ "${HA_ROLE:-0}" = 1 ] || [ "$ROLE" = gnb-node ] || [ "$ROLE" = voter ]; then
  cat >> "$RULES" <<NFT
    # Never trust a site tunnel or the physical uplink for API/etcd, even before DNAT.
    iifname "netlabs-mesh" ip saddr ${MESH_SUBNET:-10.202.0.0/24} accept
    tcp dport { 2379, 2380, 6443 } counter drop
    ip saddr { ${MESH_SUBNET:-10.202.0.0/24}, $POD_CIDR } tcp dport 10250 accept
    tcp dport 10250 counter drop
    iifname "netlabs-mesh" counter drop
NFT
  for source in ${MESH_UPLINK_SOURCES:-}; do
    printf '    iifname "%s" ip saddr %s udp dport %s accept\n' "$UPLINK" "$source" "${MESH_PORT:-51830}" >> "$RULES"
  done
fi
if [ "$ROLE" = campus-primary ] || [ "$ROLE" = gnb-node ]; then
  if [ "$ROLE" = gnb-node ]; then
    # Hubs scrape the site exporter: cloud hub .1, campus hubs .100/.101 (13 Nov 2026 review).
    printf '    iifname { "netlabs5g", "wg0" } ip saddr { 10.200.0.1, 10.200.0.100, 10.200.0.101, %s } tcp dport 9110 accept\n' "$POD_CIDR" >> "$RULES"
    # Downlink user plane: the UPF sends GTP-U to the gNB's own tunnel address as a NEW flow (Calico NAT
    # rewrites the source to the hub), so established/related does not match. Accept it from the core only
    # (13 Nov 2026: without this every phone lost data and IMS at SITE-B after hardening).
    printf '    iifname { "netlabs5g", "wg0" } ip saddr { 10.200.0.1, 10.200.0.100, 10.200.0.101, 10.201.0.0/24, %s } udp dport 2152 accept\n' "$POD_CIDR" >> "$RULES"
    # Keep the site kit's remote admin path (netlabs5g-site admin-ssh: the laptop 10.200.0.2 by default).
    printf '    iifname { "netlabs5g", "wg0" } ip saddr { %s } tcp dport 22 accept\n' "$(printf '%s\n' ${ADMIN_TUNNEL_SOURCES:-10.200.0.2} | paste -sd, - | sed 's/,/, /g')" >> "$RULES"
  fi
  cat >> "$RULES" <<NFT
    ct state established,related accept
    ct state invalid drop
    # Inspect tunnel packets before DNAT. Sites never get host SSH/API access.
    iifname { "netlabs5g", "wg0" } ip saddr $WG_ADMIN_RANGE accept
    iifname { "netlabs5g", "wg0" } ip daddr { 10.201.0.0/24, $POD_CIDR } accept
    iifname { "netlabs5g", "wg0" } ip daddr { $WG_SUBNET, 10.10.0.0/24, 10.244.0.0/16 } fib daddr type != local accept
    iifname { "netlabs5g", "wg0" } ip protocol icmp accept
    iifname { "netlabs5g", "wg0" } tcp dport 9588 accept
    # Cloud Prometheus / hub exporter access; no trust for gNB /32s.
    iifname { "netlabs5g", "wg0" } ip saddr { 10.200.0.1, 10.10.0.0/24, 10.244.0.0/16 } tcp dport { 9100, 9586 } accept
    iifname { "netlabs5g", "wg0" } counter drop
    iifname != "$UPLINK" accept
    icmpv6 type { nd-neighbor-solicit, nd-neighbor-advert, nd-router-solicit, nd-router-advert, packet-too-big, destination-unreachable, time-exceeded, parameter-problem } accept
NFT
elif [ "$ROLE" = voter ]; then
  cat >> "$RULES" <<NFT
    ct state established,related accept
    ct state invalid drop
    # Preserve the cloud hub data path without granting sites host API/SSH access.
    iifname { "netlabs5g", "wg0" } ip saddr $WG_ADMIN_RANGE accept
    iifname { "netlabs5g", "wg0" } ip daddr { 10.201.0.0/24, $POD_CIDR } accept
    # The cloud hub forwards between peers (off-campus sites, the laptop, campus hubs); never to itself.
    iifname { "netlabs5g", "wg0" } ip daddr { $WG_SUBNET, 10.10.0.0/24 } fib daddr type != local accept
    iifname { "netlabs5g", "wg0" } ip protocol icmp accept
    iifname { "netlabs5g", "wg0" } tcp dport 9588 accept
    iifname { "netlabs5g", "wg0" } ip saddr { 10.200.0.100, $POD_CIDR } tcp dport { 9100, 9586 } accept
    iifname { "netlabs5g", "wg0" } counter drop
    iifname != "$UPLINK" accept
    udp sport 67 udp dport 68 accept
    icmpv6 type { nd-neighbor-solicit, nd-neighbor-advert, nd-router-solicit, nd-router-advert, packet-too-big, destination-unreachable, time-exceeded, parameter-problem } accept
NFT
elif [ "$ROLE" = remote-worker ]; then
  cat >> "$RULES" <<NFT
    # Pod veth/Calico and WireGuard/tunnel interfaces carry N2/N3 and cluster traffic; do not filter them.
    ct state established,related accept
    ct state != new accept
    # Tunnel is named netlabs5g (wg0 is also accepted for an existing installation).
    iifname { "netlabs5g", "wg0" } ip saddr { $UNDERLAY_CIDR, 10.200.0.1, $POD_CIDR, $SERVICE_CIDR, $WG_ADMIN_RANGE } accept
    iifname { "netlabs5g", "wg0" } counter drop
    iifname != "$UPLINK" accept
    # DHCP replies can be NEW on an unnumbered netinst uplink. No DHCP server or host services exposed.
    udp sport 67 udp dport 68 accept
    icmpv6 type { nd-neighbor-solicit, nd-neighbor-advert, nd-router-solicit, nd-router-advert, packet-too-big, destination-unreachable, time-exceeded, parameter-problem } accept
NFT
else
  cat >> "$RULES" <<NFT
    # Pod veth/Calico and WireGuard/tunnel interfaces carry N2/N3 and cluster traffic; do not filter them.
    iifname != "$UPLINK" accept
    ct state established,related accept
    ct state != new accept
    # Node LAN plus pod/service/tunnel ranges. Calico routes pod traffic between nodes natively inside one
    # subnet, and the hub forwards site traffic to the worker, so both arrive on the uplink (10 Nov 2026:
    # trusting only the LAN cut worker pods off from CoreDNS and crash-looped the core).
    ip saddr { $UNDERLAY_CIDR, $POD_CIDR, $SERVICE_CIDR, $WG_SUBNET } accept
    # IPv6 needs neighbour discovery and path-MTU errors even without public services.
    icmpv6 type { nd-neighbor-solicit, nd-neighbor-advert, nd-router-solicit, nd-router-advert, packet-too-big, destination-unreachable, time-exceeded, parameter-problem } accept
    icmp type echo-request limit rate 5/second burst 10 packets accept
    icmpv6 type echo-request limit rate 5/second burst 10 packets accept
NFT
fi
if [ "$ROLE" = campus-primary ] || [ "$ROLE" = gnb-node ]; then
  printf '    meta nfproto ipv4 udp dport %s accept\n' "$WG_PORT" >> "$RULES"
elif [ "$ROLE" = control-plane ] || [ "$ROLE" = voter ]; then
  printf '    udp dport %s accept\n' "$WG_PORT" >> "$RULES"
fi
for source in $ADMIN_SSH_SOURCES; do
  family=ip; [[ $source = *:* ]] && family=ip6
  [ "$ROLE" != campus-primary ] || [ "$family" != ip6 ] || continue
  printf '    %s saddr %s tcp dport 22 accept\n' "$family" "$source" >> "$RULES"
done
if [ "$ROLE" != remote-worker ] && [ "$ROLE" != campus-primary ] && [ "$ROLE" != gnb-node ]; then printf '    ip saddr %s tcp dport 22 accept\n' "$WG_ADMIN_RANGE" >> "$RULES"; fi
if [ "$ROLE" = worker ] || [ "$ROLE" = control-plane ]; then
  # Explicit opt-in during campus migration; cloud defaults are unchanged.
  for cidr in ${PEER_MONITORING_CIDRS:-}; do
    printf '    ip saddr %s tcp dport 9100 accept\n' "$cidr" >> "$RULES"
  done
fi
if [ "$PUBLIC_WEB" = 1 ]; then echo '    tcp dport { 80, 443 } accept' >> "$RULES"; fi
if [ -n "$PUBLIC_TCP_PORTS" ]; then
  printf '    tcp dport { %s } accept\n' "$(printf '%s\n' $PUBLIC_TCP_PORTS | paste -sd, -)" >> "$RULES"
fi
printf '    counter drop\n  }\n}\n' >> "$RULES"
nft -c -f "$RULES"
install -m 600 "$RULES" /etc/nftables.d/netlabs5g-host.nft
cat > /etc/systemd/system/netlabs5g-firewall.service <<'UNIT'
[Unit]
Description=netLabs!UG-5G physical uplink firewall (own table only)
DefaultDependencies=no
Wants=network-pre.target
Before=network-pre.target shutdown.target
After=local-fs.target nftables.service
Conflicts=shutdown.target
[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/sbin/nft -f /etc/nftables.d/netlabs5g-host.nft
ExecReload=/usr/sbin/nft -f /etc/nftables.d/netlabs5g-host.nft
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable netlabs5g-firewall.service
systemctl restart netlabs5g-firewall.service
if [ "$ROLE" = campus-primary ] || [ "$ROLE" = gnb-node ]; then
  # Our guard is live before UFW is removed. Never flush ruleset or stop nftables.service.
  nft list table inet netlabs5g_host >/dev/null
  if command -v ufw >/dev/null; then ufw disable; fi
  systemctl disable ufw.service 2>/dev/null || true
  systemctl mask ufw.service
fi

. /etc/os-release
if [ "$ID" = ubuntu ]; then
  cat > /etc/apt/apt.conf.d/52netlabs5g-security <<'APT'
#clear Unattended-Upgrade::Allowed-Origins;
#clear Unattended-Upgrade::Origins-Pattern;
Unattended-Upgrade::Allowed-Origins { "Ubuntu:${distro_codename}-security"; };
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT
else
cat > /etc/apt/apt.conf.d/52netlabs5g-security <<'APT'
// Clear the package/image defaults so only Debian security updates are automatic.
#clear Unattended-Upgrade::Allowed-Origins;
#clear Unattended-Upgrade::Origins-Pattern;
Unattended-Upgrade::Origins-Pattern {
  "origin=Debian,codename=${distro_codename}-security,label=Debian-Security";
};
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT
fi
# Hold installed Kubernetes packages; node-prep holds them on a fresh host.
for package in kubelet kubeadm kubectl; do
  if dpkg-query -W -f='${Status}' "$package" 2>/dev/null | grep -qx "install ok installed"; then apt-mark hold "$package"; fi
done
systemctl enable --now unattended-upgrades.service apt-daily.timer apt-daily-upgrade.timer

if [ ! -d "$BASE" ]; then
  SNAP=$(mktemp -d "$STATE/baseline.XXXXXX")
  trap 'rm -f "$KEY_COPY" "$RULES"; rm -rf "${SNAP:-}"' EXIT
  sshd -T > "$SNAP/sshd.txt"
  node_keys > "$SNAP/authorized-keys.txt"
  node_cron > "$SNAP/cron.txt"
  node_units > "$SNAP/enabled-units.txt"
  printf '%s\n' "$ROLE" > "$SNAP/role"
  printf '%s\n' "$WG_PORT" > "$SNAP/wg-port"
  printf '%s\n' "$PUBLIC_WEB" > "$SNAP/public-web"
  mv "$SNAP" "$BASE"; SNAP=""
  say "first baseline recorded at $BASE (hashes/fingerprints only; reruns never replace it)"
fi
date -u +%FT%TZ > "$STATE/hardened"
printf '%s\n' "$ROLE" > "$STATE/role"  # active role; the first forensic baseline stays immutable
say '!!! TEST A NEW KEY LOGIN FROM A SECOND TERMINAL BEFORE CLOSING THIS CONSOLE !!!'
say "ready: role=$ROLE uplink=$UPLINK public-web=$PUBLIC_WEB public-tcp-ports=${PUBLIC_TCP_PORTS:-none}; root password locked, SSH passwords disabled"

#!/usr/bin/env bash
# WireGuard hub helper — runs AS ROOT on the core's tunnel node (as built: control-plane, interface wg0).
# Normally invoked by core/site-admin.py, which copies it to the hub and runs:  ssh -t <hub> sudo bash /tmp/netlabs5g-wg-hub.sh <cmd> ...
#
#   setup                              one-time, idempotent: IP forwarding, site<->site forwarding (Xn), persistence
#   add <site> <pubkey> <ip> [<ip>..]  add a site peer on the first candidate IP not already used on the hub
#   add-node <name> <pubkey> <ip>...    compute peer, reserved 10.200.0.100-119, /32 only
#   remove-node <pubkey>               revoke a compute peer
#   remove <pubkey>                    remove a site peer (live + config file)
#   pubkey                             print the hub's public key
#   status                             peers, allowed IPs, latest handshakes, viewer-client filter counters
#   shape [MBIT|off|status]            pace the hub's WireGuard egress to the sites (default 120 Mbit/s, bursts <= 8 KB)
#                                      so the upstream policer (gateway 10.10.0.1 side) stops dropping TCP bursts;
#                                      LAN traffic (10.10.0.0/24) and everything else are not shaped; kept at boot
# Every change to /etc/wireguard/<if>.conf is preceded by a timestamped backup. Peers are applied live
# (wg set) AND persisted, so no tunnel restart is ever needed and existing sites are never interrupted.
set -euo pipefail
IF=${WG_HUB_IF:-wg0}; CONF=/etc/wireguard/$IF.conf
[ "$(id -u)" = 0 ] || { echo "must run as root" >&2; exit 1; }
exec 9>/run/netlabs5g-wg-hub.lock
flock -x 9
[ -f "$CONF" ] || { echo "$CONF not found" >&2; exit 1; }
backup() { cp -a "$CONF" "$CONF.bak-$(date -u +%Y%m%dT%H%M%SZ)"; }

ensure_forwarding() {
  sysctl -qw net.ipv4.ip_forward=1
  grep -qs '^net.ipv4.ip_forward *= *1' /etc/sysctl.d/99-wg.conf || echo 'net.ipv4.ip_forward = 1' >> /etc/sysctl.d/99-wg.conf
  # site <-> site through the hub (Xn, UE traffic between sites never needs it — it goes via the UPF)
  iptables -C FORWARD -i "$IF" -o "$IF" -j ACCEPT 2>/dev/null || iptables -I FORWARD 1 -i "$IF" -o "$IF" -j ACCEPT
  if ! grep -q "netlabs5g-hub" "$CONF"; then
    backup
    # persist the rule with the interface (inserted right after the [Interface] header)
    sed -i "0,/^\[Interface\]/s//[Interface]\n# netlabs5g-hub: allow site<->site forwarding through the hub\nPostUp = iptables -C FORWARD -i %i -o %i -j ACCEPT 2>\/dev\/null || iptables -I FORWARD 1 -i %i -o %i -j ACCEPT\nPostDown = iptables -D FORWARD -i %i -o %i -j ACCEPT 2>\/dev\/null || true/" "$CONF"
  fi
}

ensure_node_forwarding() {
  [ "${WG_HUB_KIND:-cloud}" != campus ] || return 0
  if [ "${WG_PEER_MONITORING:-0}" = 1 ]; then
    # Campus public-source replies return over WG, while the main reverse route uses the uplink.
    cat > /etc/sysctl.d/99-wg-campus.conf <<SYSCTL
net.ipv4.conf.all.rp_filter = 2
net.ipv4.conf.$IF.rp_filter = 2
SYSCTL
    sysctl -q -p /etc/sysctl.d/99-wg-campus.conf
  fi
  local rules=/usr/local/sbin/netlabs5g-node-forward
  cat > "$rules" <<'RULES'
#!/usr/bin/env bash
set -euo pipefail
IF=${2:-wg0}
DEV=$(ip -4 route get 10.10.0.12 | awk '{for(i=1;i<=NF;i++) if($i=="dev") {print $(i+1); exit}}')
# No NAT; remote /32 source is needed by BGP and kubelet TLS. VXLAN carries pod traffic.
for direction in out in; do
  # All reserved nodes: .100-.119 (iprange avoids accidentally trusting sites).
  if [ "$direction" = out ]; then
    set -- -i "$IF" -o "$DEV" -m iprange --src-range 10.200.0.100-10.200.0.119 -d 10.10.0.0/24
  else
    set -- -i "$DEV" -o "$IF" -s 10.10.0.0/24 -m iprange --dst-range 10.200.0.100-10.200.0.119
  fi
  iptables -C FORWARD "$@" -j ACCEPT 2>/dev/null || iptables -I FORWARD 1 "$@" -j ACCEPT
done
RULES
  if [ "${WG_PEER_MONITORING:-0}" = 1 ]; then
    cat >> "$rules" <<'MONITORING'
# Campus Prometheus may keep its pod source when routed to cloud node exporters.
iptables -C FORWARD -i "$IF" -s 10.245.0.0/16 -d 10.10.0.0/24 -p tcp --dport 9100 -j ACCEPT 2>/dev/null || iptables -I FORWARD 1 -i "$IF" -s 10.245.0.0/16 -d 10.10.0.0/24 -p tcp --dport 9100 -j ACCEPT
iptables -C FORWARD -o "$IF" -s 10.10.0.0/24 -d 10.245.0.0/16 -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT 2>/dev/null || iptables -I FORWARD 1 -o "$IF" -s 10.10.0.0/24 -d 10.245.0.0/16 -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
# Keep these two accepts ahead of every other rule, including after repeated setup/PostUp.
# Determine the Internet uplink separately from the private cloud worker route above.
UPLINK=$(ip -4 route get 1.1.1.1 | awk '{for(i=1;i<=NF;i++) if($i=="dev") {print $(i+1); exit}}')
[ -n "$UPLINK" ] && [ "$UPLINK" != "$IF" ] || { echo 'cannot determine cloud Internet uplink' >&2; exit 1; }
prepend_accept() {
  while iptables -C FORWARD "$@" 2>/dev/null; do iptables -D FORWARD "$@"; done
  iptables -I FORWARD 1 "$@"
}
prepend_accept -i "$IF" -o "$UPLINK" -s 10.200.0.100 -p udp -j ACCEPT
prepend_accept -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
MONITORING
  fi
  if [ "${WG_HUB_DISTRIBUTED:-0}" = 1 ] && [ "${WG_PEER_MONITORING:-0}" = 1 ]; then
    cat >> "$rules" <<'DISTRIBUTED'
# Second campus hub; keep the original single-node behavior unless explicitly migrated.
iptables -C FORWARD -i "$IF" -o "$UPLINK" -s 10.200.0.101 -p udp -j ACCEPT 2>/dev/null || iptables -I FORWARD 1 -i "$IF" -o "$UPLINK" -s 10.200.0.101 -p udp -j ACCEPT
DISTRIBUTED
  fi
  chmod 755 "$rules"
  "$rules" up "$IF"
  if ! grep -q 'netlabs5g-node-forward' "$CONF"; then
    backup
    sed -i '0,/^\[Interface\]/s//[Interface]\nPostUp = \/usr\/local\/sbin\/netlabs5g-node-forward up %i/' "$CONF"
  fi
}

# Viewer clients (PCs added with `site-admin.py add-client`, default 10.200.0.192/26) may reach ONLY Grafana
# (10.10.0.244:3000) and Ops (10.10.0.245:80), plus ICMP. The filter is in mangle PREROUTING: it runs before
# Kubernetes' DNAT and Calico's filter chains, so nothing can accept their packets earlier. Admin clients
# (10.200.0.180-191) and sites are outside that range and unaffected.
ensure_client_filter() {
  local rules=/usr/local/sbin/netlabs5g-hub-rules
  cat > "$rules" <<'RULES'
#!/bin/sh
# netLabs!UG-5G hub: viewer clients may reach only Grafana and Ops (installed by core/hub/wg-hub.sh; do not edit)
IF=${2:-wg0}; NET=${NETLABS5G_CLIENT_NET:-10.200.0.192/26}
case "$1" in
  up)
    iptables -t mangle -N NETLABS5G-CLIENTS 2>/dev/null || true
    iptables -t mangle -F NETLABS5G-CLIENTS
    iptables -t mangle -A NETLABS5G-CLIENTS -p icmp -j RETURN
    iptables -t mangle -A NETLABS5G-CLIENTS -d 10.10.0.244 -p tcp --dport 3000 -j RETURN
    iptables -t mangle -A NETLABS5G-CLIENTS -d 10.10.0.245 -p tcp --dport 80 -j RETURN
    iptables -t mangle -A NETLABS5G-CLIENTS -j DROP
    iptables -t mangle -C PREROUTING -i "$IF" -s "$NET" -j NETLABS5G-CLIENTS 2>/dev/null || iptables -t mangle -I PREROUTING 1 -i "$IF" -s "$NET" -j NETLABS5G-CLIENTS
    ;;
  down)
    iptables -t mangle -D PREROUTING -i "$IF" -s "$NET" -j NETLABS5G-CLIENTS 2>/dev/null
    iptables -t mangle -F NETLABS5G-CLIENTS 2>/dev/null; iptables -t mangle -X NETLABS5G-CLIENTS 2>/dev/null
    ;;
  status)
    iptables -t mangle -L NETLABS5G-CLIENTS -v -n
    ;;
esac
exit 0
RULES
  chmod 755 "$rules"
  "$rules" up "$IF"
  if ! grep -q "netlabs5g-hub-rules" "$CONF"; then
    backup
    sed -i "0,/^\[Interface\]/s//[Interface]\n# netlabs5g-hub: viewer clients may reach only Grafana and Ops\nPostUp = \/usr\/local\/sbin\/netlabs5g-hub-rules up %i\nPostDown = \/usr\/local\/sbin\/netlabs5g-hub-rules down %i/" "$CONF"
  fi
}

# Egress shaper for the tunnels (found 2 Oct 2026): the path from the hub to the internet polices bursts larger than
# ~10-30 KB (UDP 50 Mbit/s in 32-packet bursts lost 33 %, smooth 150 Mbit/s lost 0.1 %; hub -> worker over the LAN lost
# nothing), so TCP inside the tunnels (phone downloads) saw ~1.6 % loss and ~30 Mbit/s per flow. HTB class 1:20 paces
# WireGuard (UDP source port of the hub's listen port) to RATE with 8 KB bursts, fq_codel shares it fairly per site.
ensure_shaper() {
  local rate=$1 port dev
  port=$(wg show "$IF" listen-port); dev=$(ip route show default | awk '{print $5; exit}')
  cat > /usr/local/sbin/netlabs5g-hub-shaper <<SHAPER
#!/bin/sh
# netLabs!UG-5G hub: pace WireGuard egress to the sites (installed by core/hub/wg-hub.sh shape; do not edit)
DEV=$dev; PORT=$port; RATE=\${RATE:-$rate}
case "\$1" in
  up)
    tc qdisc replace dev \$DEV root handle 1: htb default 10 r2q 10
    tc class replace dev \$DEV parent 1: classid 1:1 htb rate 10gbit ceil 10gbit quantum 200000
    tc class replace dev \$DEV parent 1:1 classid 1:10 htb rate 9gbit ceil 10gbit quantum 200000
    tc qdisc replace dev \$DEV parent 1:10 handle 10: fq_codel 2>/dev/null || tc qdisc replace dev \$DEV parent 1:10 handle 10: sfq perturb 10
    tc class replace dev \$DEV parent 1:1 classid 1:20 htb rate \${RATE}mbit ceil \${RATE}mbit burst 8k cburst 8k quantum 3028
    tc qdisc replace dev \$DEV parent 1:20 handle 20: fq_codel quantum 1514 2>/dev/null || tc qdisc replace dev \$DEV parent 1:20 handle 20: sfq perturb 10
    tc filter del dev \$DEV parent 1: 2>/dev/null || true
    tc filter add dev \$DEV parent 1: protocol ip prio 1 u32 match ip dst 10.10.0.0/24 flowid 1:10
    tc filter add dev \$DEV parent 1: protocol ip prio 2 u32 match ip protocol 17 0xff match ip sport \$PORT 0xffff flowid 1:20
    ;;
  down)
    tc qdisc del dev \$DEV root 2>/dev/null || true
    ;;
  status)
    tc -s class show dev \$DEV classid 1:20 2>/dev/null || echo "not shaped"
    ;;
esac
SHAPER
  chmod 755 /usr/local/sbin/netlabs5g-hub-shaper
  cat > /etc/systemd/system/netlabs5g-hub-shaper.service <<UNIT
[Unit]
Description=netLabs!UG-5G hub: pace WireGuard egress to the sites ($rate Mbit/s)
After=network-online.target wg-quick@$IF.service
Wants=network-online.target
[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/local/sbin/netlabs5g-hub-shaper up
ExecStop=/usr/local/sbin/netlabs5g-hub-shaper down
[Install]
WantedBy=multi-user.target
UNIT
  systemctl daemon-reload
  systemctl enable netlabs5g-hub-shaper >/dev/null 2>&1
  systemctl restart netlabs5g-hub-shaper
  echo "shaper on $dev: WireGuard (udp sport $port) paced to $rate Mbit/s, LAN and other traffic unshaped"
  /usr/local/sbin/netlabs5g-hub-shaper status | head -3
}

case "${1:-}" in
  shape)
    case "${2:-120}" in
      off) systemctl disable --now netlabs5g-hub-shaper >/dev/null 2>&1 || true; /usr/local/sbin/netlabs5g-hub-shaper down 2>/dev/null || true
           echo "shaper off: $(tc qdisc show dev "$(ip route show default | awk '{print $5; exit}')" | head -1)" ;;
      status) /usr/local/sbin/netlabs5g-hub-shaper status 2>/dev/null || echo "not installed" ;;
      *) [[ ${2:-120} =~ ^[0-9]+$ ]] || { echo "shape: rate in Mbit/s, off or status" >&2; exit 2; }; ensure_shaper "${2:-120}" ;;
    esac
    ;;
  setup)
    if grep -q "# legacy5g" "$CONF"; then backup; sed -i "s/# legacy5g-hub:/# netlabs5g-hub:/; s/# legacy5g site:/# netlabs5g site:/" "$CONF"; fi   # legacy comments
    ensure_forwarding
    ensure_node_forwarding
    ensure_client_filter
    echo "hub ready: $IF forwarding=$(sysctl -n net.ipv4.ip_forward) peers=$(wg show "$IF" peers | wc -l)"
    echo "SERVER_PUBKEY=$(wg show "$IF" public-key)"
    ;;
  pubkey)
    wg show "$IF" public-key
    ;;
  add|add-node|add-client)
    kind=$1
    site=$2; pub=$3; shift 3
    [[ $pub =~ ^[A-Za-z0-9+/]{42}[AEIMQUYcgkosw048]=$ ]] || { echo "not a WireGuard public key: $pub" >&2; exit 1; }
    [[ $site =~ ^[a-z0-9][a-z0-9-]{1,30}$ ]] || exit 2
    for c in "$@"; do
      octet=${c##*.}
      [[ $c =~ ^10\.200\.0\.[0-9]+$ ]] || { echo 'invalid peer address' >&2; exit 2; }
      if [ "$kind" = add-node ]; then
        [ "$octet" -ge 100 ] && [ "$octet" -le 119 ] || exit 2
      elif [ "$kind" = add ]; then
        [ "$octet" -ge 2 ] && [ "$octet" -le 99 ] || exit 2
      else
        [ "$octet" -ge 180 ] && [ "$octet" -le 250 ] || exit 2
      fi
    done
    if wg show "$IF" peers | grep -qx "$pub"; then
      if [ "$kind" = add-node ]; then
        existing=$(wg show "$IF" allowed-ips | awk -v k="$pub" '$1==k {$1=""; sub(/^ +/, ""); print}')
        matched=0
        for candidate in "$@"; do [ "$existing" != "$candidate/32" ] || matched=1; done
        [ "$matched" = 1 ] || { echo 'existing node peer does not have exactly the expected /32; reconcile manually' >&2; exit 1; }
        ensure_forwarding; ensure_node_forwarding
      fi
      echo "PEER_EXISTS=$(wg show "$IF" allowed-ips | awk -v k="$pub" '$1==k{print $2}')"; echo "SERVER_PUBKEY=$(wg show "$IF" public-key)"; exit 0
    fi
    used=$(wg show "$IF" allowed-ips | awk '{for(i=2;i<=NF;i++) print $i}' | sed 's#/.*##')
    ip=""
    for c in "$@"; do grep -qx "$c" <<<"$used" || { ip=$c; break; }; done
    [ -n "$ip" ] || { echo "no free candidate address" >&2; exit 1; }
    ensure_forwarding
    ensure_node_forwarding
    ensure_client_filter
    wg set "$IF" peer "$pub" allowed-ips "$ip/32"
    backup
    printf '\n[Peer]\n# netlabs5g site: %s (added %s)\nPublicKey = %s\nAllowedIPs = %s/32\n' "$site" "$(date -u +%FT%TZ)" "$pub" "$ip" >> "$CONF"
    echo "ASSIGNED_IP=$ip"; echo "SERVER_PUBKEY=$(wg show "$IF" public-key)"
    ;;
  remove|remove-node)
    pub=$2
    wg set "$IF" peer "$pub" remove || true
    backup
    python3 - "$CONF" "$pub" <<'EOF'
import sys, re
p, pub = sys.argv[1], sys.argv[2]
t = open(p).read()
blocks = re.split(r"(?m)^(?=\[Peer\])", t)
keep = [b for b in blocks if not (b.startswith("[Peer]") and re.search(r"(?m)^PublicKey\s*=\s*" + re.escape(pub) + r"\s*$", b))]
open(p, "w").write("".join(keep))
EOF
    echo "REMOVED=$pub"
    ;;
  status)
    wg show "$IF"
    echo; echo "viewer-client filter:"; /usr/local/sbin/netlabs5g-hub-rules status 2>/dev/null || echo "  not installed (run setup)"
    ;;
  *) echo "usage: wg-hub.sh setup | pubkey | add|add-node|add-client <name> <pubkey> <ip>... | remove <pubkey> | status | shape [MBIT|off|status]" >&2; exit 2 ;;
esac

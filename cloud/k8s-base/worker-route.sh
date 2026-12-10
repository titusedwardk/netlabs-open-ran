#!/usr/bin/env bash
# TRANSPORT=wireguard only, run as root on every node that does NOT terminate WireGuard (as-built: worker).
# Replies to the RAN (10.200.0.0/24) must go back via the tunnel node; without this route the user plane is
# silently one-way (fault T5). Installed as a systemd unit so it survives reboots.
set -euo pipefail
[ "$EUID" = 0 ] || { echo "must run as root" >&2; exit 1; }
WG_SUBNET=${WG_SUBNET:?export WG_SUBNET (e.g. 10.200.0.0/24)}; VIA=${CP_NODE_IP:?export CP_NODE_IP (tunnel node underlay IP)}
python3 - "$VIA" "$WG_SUBNET" ${EXTRA_ROUTED_CIDRS:-} <<'PYROUTES'
import ipaddress,sys
ipaddress.IPv4Address(sys.argv[1])
for cidr in sys.argv[2:]:
    net=ipaddress.ip_network(cidr,strict=True)
    if net.version != 4 or not net.is_private: raise ValueError('private IPv4 routes required')
PYROUTES
cat > /etc/systemd/system/wg-return-route.service <<UNIT
[Unit]
Description=Route to the WireGuard RAN subnet via the tunnel node
After=network-online.target
Wants=network-online.target
[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/sbin/ip route replace $WG_SUBNET via $VIA
UNIT
for cidr in ${EXTRA_ROUTED_CIDRS:-}; do
  printf 'ExecStart=/sbin/ip route replace %s via %s\n' "$cidr" "$VIA" >> /etc/systemd/system/wg-return-route.service
done
cat >> /etc/systemd/system/wg-return-route.service <<'UNIT'
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload && systemctl enable wg-return-route.service && systemctl restart wg-return-route.service && ip route | grep "$WG_SUBNET"

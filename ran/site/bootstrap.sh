#!/usr/bin/env bash
# Turn a machine (server, repurposed PC, laptop) into a gNB site of the netLabs!UG-5G network.
# Supported: Ubuntu 22.04 / 24.04 / 26.04, Debian 12 / 13, Kali (rolling) - x86-64 with AVX2.
#
#   sudo ran/site/bootstrap.sh prepare [--site NAME] [--bundle FILE | --source | --oai-build DIR] [--no-bladerf-flash] [--calibrate-bladerf]
#        packages, SCTP, OAI gNB, bladeRF tools, tunnel key; installs 5g-up / 5g-down; prints this site's PUBLIC key
#   ... the admin registers the key:   core/site-admin.py add <site-name> <public-key>   -> enrollment token
#   sudo ran/site/bootstrap.sh enroll <token> [--autostart] [--allowed-ips "CIDR,CIDR"]
#        persistent WireGuard tunnel to the core, gNB config for this site, end-to-end checks
#   sudo ran/site/bootstrap.sh status          tunnel, core reachability, radio, cell identity
#   sudo ran/site/bootstrap.sh key [NAME]      reprint this machine's public key + the admin's exact command
#   sudo ran/site/bootstrap.sh migrate         one-time: rename a site enrolled before 30 Sep 2026 to the netlabs5g names
#   sudo ran/site/bootstrap.sh autostart on [5g-up options] | off | status
#        unattended site: the cell starts at boot as a root service (no sudo prompts), restarts itself, the PC
#        never suspends, and the BIOS powers it on again when mains power returns (Dell: set from Linux)
#   sudo ran/site/bootstrap.sh bladerf [status|provision] [--calibrate] [--serial S]
#        plug-and-play radio: firmware 2.6.0 and FPGA 0.16.0 autoload flashed and verified, DC tables installed,
#        board recorded in ran/bladerf/boards.json (prepare does this for every connected board unless --no-bladerf-flash;
#        --calibrate measures the DC tables, with the TX port terminated or no antenna)
#   sudo ran/site/bootstrap.sh backup-mirror on <url> <token-file> | off | status
#   sudo ran/site/bootstrap.sh tunnel-tcp on [--tcp-only] [--wg-if IF] [--site NAME] | off | status
#        keep the tunnel up when this network blocks UDP: WireGuard falls back to TCP through SSH to the hub (port 22)
#        and returns to UDP by itself; prints this machine's key for:  cloud/tunnel-tcp/authorize.sh SITE 'KEY'
#   sudo ran/site/bootstrap.sh dual-hub SITE [--apply]
#        preview/install two hub peers and the route watchdog from the reviewed registry
#   sudo ran/site/bootstrap.sh monitor         (re)install the site exporter (gNB/radio metrics for Grafana, :9110 on the tunnel)
#   sudo ran/site/bootstrap.sh upgrade [--bundle FILE]
#        install the gNB bundle of the pinned release (checksum-verified), re-render gnb.conf, site services, restart the cell
#   sudo ran/site/bootstrap.sh admin-ssh 'ssh-ed25519 AAAA...' [--from 10.200.0.2]
#        remote administration over the tunnel: SSH by key only, from the admin laptop's tunnel address only
#   sudo ran/site/bootstrap.sh uninstall       remove tunnel + site config + units (keeps OAI and the key)
# After enrollment, forever:   5g-up      (5g-down to stop; the tunnel comes up by itself at boot)
#
# OAI: the portable gNB bundle from the GitHub release (one build for all the systems above: built on Ubuntu
# 22.04, -march=x86-64-v3, every library included; needs `gh auth login` or --bundle FILE copied over).
# --source builds that same bundle on this machine with Docker (30-60 min).
set -euo pipefail
REPO=$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)
GH_REPO=CHANGE_ME_PUBLIC_RELEASE_REPO; OAI_RELEASE=oai-build-2026-10-15-e2r
ETC=/etc/netlabs5g; WG_IF=netlabs5g; KEY=/etc/wireguard/$WG_IF.key
say()  { printf '\033[1;32m[netlabs5g]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[netlabs5g]\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m[netlabs5g]\033[0m %s\n' "$*"; exit 1; }
[ "$(id -u)" = 0 ] || die "run with sudo"
RUN_USER=${SUDO_USER:-root}
cmd=${1:-}; shift || true

sctp_check() {  # SCTP association to the AMF from the tunnel address (the AMF logs and drops it; harmless)
  python3 - "$1" "$2" <<'EOF'
import socket, sys
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM, 132); s.settimeout(5)
try:
    s.bind((sys.argv[1], 0)); s.connect((sys.argv[2], 38412)); print("ok")
except Exception as e:
    print(f"failed: {e}"); sys.exit(1)
finally:
    s.close()
EOF
}

bladerf_report() {  # informational only: must never abort the caller (set -e / pipefail)
  command -v bladeRF-cli >/dev/null || [ -x /opt/netlabs5g/oai/bladerf/bladeRF-cli ] || { warn "bladeRF-cli missing"; return 0; }
  python3 "$REPO/ran/bladerf/provision.py" status 2>&1 | grep -v "^\[WARNING" || true
  return 0
}

bladerf_provision() {  # plug-and-play radios: firmware 2.6.0, FPGA 0.16.0 autoload, DC tables (ran/bladerf/provision.py)
  local args=("$@")
  local rc=0
  python3 "$REPO/ran/bladerf/provision.py" provision "${args[@]}" 2>&1 | { grep -v "^\[WARNING" || true; } || rc=${PIPESTATUS[0]}
  case $rc in
    0) say "bladeRF: every connected board is at firmware 2.6.0 / FPGA 0.16.0 with DC tables" ;;
    1) warn "bladeRF: none on USB yet; plug it into a USB 3 port, then: sudo netlabs5g-site bladerf" ;;
    *) warn "bladeRF: not every board is ready (above); fix, then: sudo netlabs5g-site bladerf" ;;
  esac
  return 0
}

admin_command() {  # the exact line the admin runs on the laptop for this machine
  local site=${1:-<site-name>}
  echo "cd ~/netlabs-ug-5g && git pull && core/site-admin.py add $site $(cat /etc/wireguard/$WG_IF.pub)"
}

install_bundle() {  # $1 = oai-gnb-portable-*.tar.zst
  rm -rf /opt/netlabs5g/oai.new && mkdir -p /opt/netlabs5g/oai.new
  tar --zstd -xf "$1" -C /opt/netlabs5g/oai.new
  [ -x /opt/netlabs5g/oai.new/build/nr-softmodem ] && [ -d /opt/netlabs5g/oai.new/lib ] || die "$1 is not a portable gNB bundle"
  rm -rf /opt/netlabs5g/oai && mv /opt/netlabs5g/oai.new /opt/netlabs5g/oai
  # bladeRF tools of the bundle (libbladeRF 2.6.0-git-fcf94233; distro packages are older than FPGA 0.16.0)
  ln -sf /opt/netlabs5g/oai/bladerf/bladeRF-cli /usr/local/bin/bladeRF-cli
  install -m 644 /opt/netlabs5g/oai/bladerf/88-nuand-*.rules /etc/udev/rules.d/
  [ -n "${NETLABS5G_CONTAINER_TEST:-}" ] || { udevadm control --reload-rules && udevadm trigger; } || true
  if ( cd /opt/netlabs5g/oai && ldd build/nr-softmodem build/*.so lib/*.so* lib/flexric/*.so bladerf/bladeRF-cli 2>&1 | grep "not found" ); then
    die "missing libraries (above) - this OS is older than the bundle supports"
  fi
  /usr/local/bin/bladeRF-cli --version >/dev/null || die "bundled bladeRF-cli does not run here"
  say "gNB bundle: $(head -1 /opt/netlabs5g/oai/BUILD_INFO | cut -c1-60)..., $(grep -o 'libbladeRF=[^ ]*' /opt/netlabs5g/oai/BUILD_INFO)"
}

prepare() {
  local mode=bundle bundle="" oai_build="" site="" flash=1 cal=""
  while [ $# -gt 0 ]; do case "$1" in
    --no-bladerf-flash) flash=0; shift ;; --calibrate-bladerf) cal=--calibrate; shift ;;
    --bundle) bundle=$(readlink -f "$2"); shift 2 ;; --source) mode=source; shift ;; --oai-build) mode=existing; oai_build=$2; shift 2 ;;
    --site) site=$2; shift 2; [[ $site =~ ^[a-z0-9][a-z0-9-]{1,23}$ ]] || die "site name: 2-24 chars, lowercase letters, digits, '-'" ;;
    *) die "unknown option $1" ;; esac; done
  . /etc/os-release
  case " $ID ${ID_LIKE:-} " in
    *" ubuntu "*|*" debian "*|*" kali "*) ;;
    *) die "unsupported OS: $PRETTY_NAME (supported: Ubuntu 22.04/24.04/26.04, Debian 12/13, Kali)" ;;
  esac
  [ "$(uname -m)" = x86_64 ] || die "x86-64 only (this is $(uname -m))"
  # (no `| head` under pipefail: an early-closed pipe is a SIGPIPE failure)
  local glibc; glibc=$(ldd --version 2>&1 | awk 'NR==1{print $NF}')
  [ "$(printf '%s\n' 2.35 "$glibc" | sort -V | awk 'NR==1')" = 2.35 ] || die "glibc $glibc is too old: needs Ubuntu 22.04 / Debian 12 or newer"
  grep -qw avx2 /proc/cpuinfo || die "this CPU has no AVX2 - OAI needs it (Intel Haswell 2013+ / AMD Zen)"
  [ "$(nproc)" -ge 4 ] || warn "only $(nproc) CPU threads - OAI real time needs >= 4 fast cores"

  say "packages ($PRETTY_NAME)"
  export DEBIAN_FRONTEND=noninteractive
  # the groups first: Kali's wireshark-common refuses to configure without the wireshark system group
  groupadd -f plugdev; groupadd -r -f wireshark
  dpkg --configure -a || true                     # finish anything a previous interrupted run left half-installed
  apt-get update -q
  apt-get install -y -q debconf
  echo "wireshark-common wireshark-common/install-setuid boolean true" | debconf-set-selections
  apt-get install -y -q --no-install-recommends wireguard-tools iproute2 iptables iputils-ping procps kmod util-linux \
      python3 git curl zstd ca-certificates libudev1 udev wireshark-common tcpdump sudo
  [ "$RUN_USER" = root ] || usermod -aG plugdev,wireshark "$RUN_USER"

  say "SCTP (N2)"
  if [ -z "${NETLABS5G_CONTAINER_TEST:-}" ]; then
    modprobe sctp 2>/dev/null || { [ "$ID" = ubuntu ] && apt-get install -y -q "linux-modules-extra-$(uname -r)" && modprobe sctp; } \
      || die "no SCTP kernel module for kernel $(uname -r)"
    echo sctp > /etc/modules-load.d/netlabs5g-sctp.conf
  fi

  mkdir -p "$ETC" /opt/netlabs5g
  case "$mode" in
    source)
      say "building the portable gNB bundle with Docker (30-60 min)"
      command -v docker >/dev/null || { apt-get install -y -q docker.io && systemctl enable --now docker; }
      local d; d=$(mktemp -d /opt/netlabs5g/build.XXXX)
      OAI_LOCAL=/nonexistent "$REPO/ran/oai/build-portable.sh" "$d"
      bundle=$(ls "$d"/oai-gnb-portable-*.tar.zst) ;;
    bundle)
      if [ -z "$bundle" ]; then
        command -v gh >/dev/null || apt-get install -y -q gh || die "no 'gh' package here: copy the bundle over and use --bundle FILE"
        local d; d=$(mktemp -d); chown "$RUN_USER" "$d"
        sudo -u "$RUN_USER" gh release download "$OAI_RELEASE" -R "$GH_REPO" -p 'oai-gnb-portable-*' -p 'SHA256SUMS*' -D "$d" \
          || die "download failed: run 'gh auth login' as $RUN_USER, or copy the bundle over and use --bundle FILE"
        bundle=$(ls "$d"/oai-gnb-portable-*.tar.zst)
        ( cd "$d" && grep -h "$(basename "$bundle")" SHA256SUMS* | sha256sum -c - ) || die "bundle checksum mismatch"
      fi ;;
  esac
  if [ "$mode" = existing ]; then [ -x "$oai_build/nr-softmodem" ] || die "no nr-softmodem in $oai_build"
  else say "OAI gNB"; install_bundle "$bundle"; oai_build=/opt/netlabs5g/oai/build; fi
  say "nr-softmodem: $oai_build"

  say "radio"
  if [ $flash = 1 ]; then bladerf_provision $cal; else bladerf_report; fi

  say "tunnel key"
  if [ ! -s "$KEY" ]; then (umask 077; wg genkey > "$KEY"); fi
  wg pubkey < "$KEY" > "/etc/wireguard/$WG_IF.pub"

  cat > "$ETC/local.env" <<EOF
# machine-local settings (ran/site/bootstrap.sh prepare, $(date -u +%FT%TZ)); 5g-up reads this, then site.env
REPO=$REPO
OAI_BUILD=$oai_build
# bladeRF serial(s) this site may use as gNB, first found wins; empty = whichever board is plugged in
GNB_SERIALS=
EOF
  ln -sf "$REPO/ran/scripts/5g-up.sh" /usr/local/bin/5g-up
  ln -sf "$REPO/ran/scripts/5g-down.sh" /usr/local/bin/5g-down
  ln -sf "$REPO/ran/site/bootstrap.sh" /usr/local/bin/netlabs5g-site
  say "installed: 5g-up, 5g-down, netlabs5g-site (this script)"
  echo
  say "PREPARED. This site's tunnel public key (not secret - send it to the network admin):"
  echo; echo "    $(cat /etc/wireguard/$WG_IF.pub)"; echo
  say "On the admin laptop run exactly:"; echo; echo "    $(admin_command "$site")"; echo
  say "then here:   sudo netlabs5g-site enroll <token>"
  [ "$RUN_USER" = root ] || warn "log out and back in once (or reboot) so '$RUN_USER' gets the bladeRF/capture groups before 5g-up"
}

enroll() {
  local token=${1:-}; shift || true; local autostart=0 allowed=""
  while [ $# -gt 0 ]; do case "$1" in
    --autostart) autostart=1; shift ;; --allowed-ips) allowed=$2; shift 2 ;; *) die "unknown option $1" ;; esac; done
  [ -f "$ETC/local.env" ] && [ -s "$KEY" ] || die "run 'sudo netlabs5g-site prepare' first"
  [[ $token == NETLABS5G1:* ]] || die "not an enrollment token (expected NETLABS5G1:...)"
  TOKFILE=$(mktemp); trap 'rm -f "$TOKFILE"' EXIT; local t=$TOKFILE
  base64 -d <<<"$(tr '_-' '/+' <<<"${token#NETLABS5G1:}")" > "$t" 2>/dev/null || die "token is damaged (copy it in full)"
  # strict whitelist before the file is sourced: NAME=value, no spaces or shell metacharacters
  grep -Evq '^[A-Z][A-Z0-9_]*=[A-Za-z0-9.:/+=,_-]*$' "$t" && die "token contains unexpected characters"
  local k; for k in SITE_NAME WG_CLIENT_IP WG_SERVER_IP WG_SERVER_PUBKEY WG_ENDPOINT WG_ALLOWED_IPS AMF_N2_IP MCC MNC SST SD TAC GNB_ID NR_CELLID PCI DL_MHZ; do
    grep -q "^$k=." "$t" || die "token lacks $k"
  done
  set -a; . "$t"; set +a
  [ -n "$allowed" ] && WG_ALLOWED_IPS=${allowed// /}
  [ -n "$WG_SERVER_PUBKEY" ] || die "token has no hub key - the admin must run core/site-admin.py hub-setup first"
  local mykey; mykey=$(wg pubkey < "$KEY")

  # The routes the tunnel installs must not shadow this site's own LAN.
  python3 - "$WG_ALLOWED_IPS" <<'EOF' || die "choose non-overlapping --allowed-ips (docs/09-multi-site.md, 'address clashes')"
import ipaddress, subprocess, sys
want = [ipaddress.ip_network(c.strip()) for c in sys.argv[1].split(",")]
bad = 0
for line in subprocess.run(["ip", "-4", "-o", "addr"], capture_output=True, text=True).stdout.splitlines():
    f = line.split(); dev, net = f[1], ipaddress.ip_interface(f[3]).network
    if dev == "netlabs5g" or dev == "lo": continue
    for w in want:
        if net.overlaps(w):
            print(f"[netlabs5g] local network {net} on {dev} overlaps the core route {w}"); bad = 1
sys.exit(bad)
EOF

  say "tunnel $WG_IF: $WG_CLIENT_IP -> $WG_ENDPOINT"
  (umask 077; cat > "/etc/wireguard/$WG_IF.conf" <<EOF
# netLabs!UG-5G - tunnel from site '$SITE_NAME' to the core (ran/site/bootstrap.sh enroll, $(date -u +%FT%TZ)).
# Enabled as wg-quick@$WG_IF: up at every boot, re-established automatically after internet outages.
[Interface]
Address = $WG_CLIENT_IP/24
PostUp = wg set %i private-key $KEY
# accept N2 (SCTP), N3 (GTP-U) and Xn from the core side even when a host firewall (ufw) is active
PostUp = iptables -C INPUT -i %i -j ACCEPT 2>/dev/null || iptables -I INPUT 1 -i %i -j ACCEPT
PostDown = iptables -D INPUT -i %i -j ACCEPT 2>/dev/null || true

[Peer]
# the core's hub
PublicKey = $WG_SERVER_PUBKEY
Endpoint = $WG_ENDPOINT
# AllowedIPs is also the ingress filter: UPF replies arrive from worker/pod addresses (Calico masquerade)
AllowedIPs = $WG_ALLOWED_IPS
PersistentKeepalive = 25
EOF
)
  systemctl enable -q "wg-quick@$WG_IF"
  systemctl restart "wg-quick@$WG_IF"

  { echo "# site identity (ran/site/bootstrap.sh enroll, $(date -u +%FT%TZ)) - from the admin's token; 5g-up reads this"
    grep -v '^WG_ALLOWED_IPS=' "$t"; echo "WG_ALLOWED_IPS=$WG_ALLOWED_IPS"
    echo "WG_IF=$WG_IF"; echo "RAN_CAPTURE_IF=$WG_IF"; echo "GNB_CONF=$ETC/gnb.conf"; } > "$ETC/site.env"
  set -a; . "$ETC/local.env"; set +a
  "$REPO/ran/site/render-gnb-conf.sh" "$ETC/site.env" "$ETC/gnb.conf"
  say "gNB config $ETC/gnb.conf: gNB ID $GNB_ID, cell $NR_CELLID, PCI $PCI, TAC $TAC, PLMN $MCC/$MNC, $DL_MHZ MHz ($(python3 "$REPO/ran/site/nr-arfcn.py" "$DL_MHZ" | tr ' ' '\n' | grep -E 'SSB_ARFCN|CARRIER' | tr '\n' ' '))"

  if [ $autostart = 1 ]; then autostart_setup --no-pcap; fi

  say "checking the path to the core"
  local ok=0 i; for i in $(seq 1 20); do ping -c1 -W1 "$WG_SERVER_IP" >/dev/null 2>&1 && { ok=1; break; }; sleep 1; done
  if [ $ok = 0 ]; then
    warn "no answer from the hub $WG_SERVER_IP. Either outbound UDP to $WG_ENDPOINT is blocked here, or the hub"
    warn "does not know this site's key. Registered key must be:  $mykey"
    warn "Fix, then check with:  sudo netlabs5g-site status"; exit 1
  fi
  say "hub $WG_SERVER_IP answers ($(ping -c3 -q "$WG_SERVER_IP" | awk -F/ '/rtt/{print $5}') ms)"
  local r; r=$(sctp_check "$WG_CLIENT_IP" "$AMF_N2_IP") && say "AMF $AMF_N2_IP:38412 SCTP $r" || warn "AMF $AMF_N2_IP SCTP $r"
  bladerf_report
  monitor || warn "monitoring exporter not installed (run: sudo netlabs5g-site monitor)"
  echo; say "ENROLLED as '$SITE_NAME'. Start the cell with:  5g-up"
}

monitor() {  # site exporter as a boot service; Prometheus in the core scrapes <tunnel IP>:9110 through the tunnel
  [ -f "$ETC/site.env" ] || die "not enrolled"
  set -a; . "$ETC/site.env"; set +a
  local home; home=$(getent passwd "$RUN_USER" | cut -d: -f6)
  printf '%s\n' "[Unit]" "Description=netLabs!UG-5G site exporter (gNB and radio metrics for Prometheus), site $SITE_NAME" \
    "After=network-online.target wg-quick@$WG_IF.service" "Wants=wg-quick@$WG_IF.service" "" "[Service]" \
    "ExecStart=/usr/bin/python3 $REPO/ran/site/netlabs5g-exporter.py --captures ${home:-/root}/captures,/var/lib/netlabs5g/captures" \
    "Restart=always" "RestartSec=10" "" "[Install]" "WantedBy=multi-user.target" > /etc/systemd/system/netlabs5g-exporter.service
  # cell broadcast agent: the Ops dashboard's text for this cell -> /var/lib/netlabs5g/pws.conf (read by the gNB)
  printf '%s\n' "[Unit]" "Description=netLabs!UG-5G cell-broadcast agent (SIB8 text from the Ops dashboard), site $SITE_NAME" \
    "After=network-online.target wg-quick@$WG_IF.service" "Wants=wg-quick@$WG_IF.service" "" "[Service]" \
    "ExecStart=/usr/bin/python3 $REPO/ran/site/netlabs5g-pws.py --site $SITE_NAME" \
    "Restart=always" "RestartSec=30" "" "[Install]" "WantedBy=multi-user.target" > /etc/systemd/system/netlabs5g-pws.service
  systemctl daemon-reload; systemctl enable -q netlabs5g-exporter netlabs5g-pws; systemctl restart netlabs5g-exporter netlabs5g-pws
  local i ok=0
  for i in 1 2 3 4 5 6; do
    python3 -c "import urllib.request; urllib.request.urlopen('http://$WG_CLIENT_IP:9110/metrics', timeout=2)" 2>/dev/null && { ok=1; break; }; sleep 2
  done
  if [ $ok = 1 ]; then say "site exporter running on $WG_CLIENT_IP:9110 (Grafana http://10.10.0.244:3000 -> netLabs!UG-5G -> Cells and backhaul)"
  else warn "site exporter not answering yet: journalctl -u netlabs5g-exporter"; fi
}

migrate() {  # one-time: move a site enrolled before 2026-09-30 from the legacy "legacy5g" names to the netlabs5g names
  local old=legacy5g oldetc=/etc/legacy5g oldrepo
  [ -d "$oldetc" ] || [ -f /etc/wireguard/$old.conf ] || { say "nothing to migrate (no $oldetc, no /etc/wireguard/$old.conf)"; return 0; }
  pgrep -x nr-softmodem >/dev/null && die "stop the cell first: 5g-down (the tunnel interface is renamed)"
  say "migrating $old -> netlabs5g"
  systemctl disable --now -q "wg-quick@$old" $old-exporter $old-gnb 2>/dev/null || true
  for x in conf key pub; do [ -f /etc/wireguard/$old.$x ] && mv /etc/wireguard/$old.$x /etc/wireguard/netlabs5g.$x; done
  [ -f /etc/wireguard/netlabs5g.conf ] && sed -i "s#/etc/wireguard/$old.key#/etc/wireguard/netlabs5g.key#; s#$old#netlabs5g#g; s#netLabs!UG-5G#netLabs!UG-5G#g" /etc/wireguard/netlabs5g.conf
  [ -d "$oldetc" ] && { [ -d "$ETC" ] && cp -a "$oldetc/." "$ETC/" && rm -rf "$oldetc" || mv "$oldetc" "$ETC"; }
  [ -d /opt/$old ] && { [ -d /opt/netlabs5g ] || mv /opt/$old /opt/netlabs5g; }
  [ -d /var/lib/$old ] && { [ -d /var/lib/netlabs5g ] || mv /var/lib/$old /var/lib/netlabs5g; }
  [ -f /etc/modules-load.d/$old-sctp.conf ] && mv /etc/modules-load.d/$old-sctp.conf /etc/modules-load.d/netlabs5g-sctp.conf
  rm -f /etc/systemd/system/$old-exporter.service /etc/systemd/system/$old-gnb.service /usr/local/bin/$old-site
  # repository folder: <parent>/legacy-5g-sa-testbed -> <parent>/netlabs-ug-5g (the GitHub repo was renamed; its old URL redirects)
  if [ "$(basename "$REPO")" = "legacy-5g-sa-testbed" ] && [ ! -e "$(dirname "$REPO")/netlabs-ug-5g" ]; then
    oldrepo=$REPO; mv "$REPO" "$(dirname "$REPO")/netlabs-ug-5g"; REPO="$(dirname "$oldrepo")/netlabs-ug-5g"
    sudo -u "$RUN_USER" git -C "$REPO" remote set-url origin "$(sudo -u "$RUN_USER" git -C "$REPO" remote get-url origin | sed 's#legacy-5g-sa-testbed#netlabs-ug-5g#')" || true
    say "repository moved to $REPO"
  fi
  for f in "$ETC/local.env" "$ETC/site.env"; do
    [ -f "$f" ] && sed -i "s#/etc/$old#/etc/netlabs5g#g; s#/opt/$old#/opt/netlabs5g#g; s#=$old\$#=netlabs5g#; s#^REPO=.*#REPO=$REPO#" "$f"
  done
  [ -x /opt/netlabs5g/oai/bladerf/bladeRF-cli ] && ln -sf /opt/netlabs5g/oai/bladerf/bladeRF-cli /usr/local/bin/bladeRF-cli
  ln -sf "$REPO/ran/scripts/5g-up.sh" /usr/local/bin/5g-up; ln -sf "$REPO/ran/scripts/5g-down.sh" /usr/local/bin/5g-down
  ln -sf "$REPO/ran/site/bootstrap.sh" /usr/local/bin/netlabs5g-site
  set -a; . "$ETC/site.env"; set +a
  "$REPO/ran/site/render-gnb-conf.sh" "$ETC/site.env" "$ETC/gnb.conf"
  systemctl daemon-reload; systemctl enable -q "wg-quick@netlabs5g"; systemctl restart "wg-quick@netlabs5g"
  local i; for i in $(seq 1 20); do ping -c1 -W1 "$WG_SERVER_IP" >/dev/null 2>&1 && break; sleep 1; done
  ping -c1 -W2 "$WG_SERVER_IP" >/dev/null 2>&1 && say "tunnel netlabs5g up (hub $WG_SERVER_IP answers)" || warn "hub not answering yet: sudo netlabs5g-site status"
  monitor || true
  say "MIGRATED. Commands: netlabs5g-site, 5g-up, 5g-down. Start the cell: cd $REPO && 5g-up"
}

SLEEP_TARGETS="sleep.target suspend.target hibernate.target hybrid-sleep.target suspend-then-hibernate.target"

ac_power_on() {  # BIOS: switch itself on when mains power returns. Dell exposes it to Linux (dell-wmi-sysman: AcPwrRcvry)
  local fw=${NETLABS5G_FWATTR:-/sys/class/firmware-attributes} d a="" cur v
  modprobe dell-wmi-sysman 2>/dev/null || true
  for d in "$fw"/*/attributes/*; do
    [ -f "$d/current_value" ] || continue
    case "$(basename "$d") $(cat "$d/display_name" 2>/dev/null)" in
      *AcPwrRcvry*|*"AC Power Recovery"*|*"AC Recovery"*|*"AC Behavior"*|*"AC Power Loss"*) a=$d; break ;;
    esac
  done
  local by_hand="set it once in the BIOS: power on, press F2 (Dell; others Del/F10), Power (Management) -> 'AC Behavior' / 'AC Recovery' / 'Restore on AC Power Loss' -> Power On, save"
  [ -n "$a" ] || { warn "power cuts: this machine does not expose its AC-recovery setting to Linux - $by_hand"; return 0; }
  cur=$(cat "$a/current_value")
  v=$(tr ';' '\n' < "$a/possible_values" 2>/dev/null | grep -ixE "on|power ?on" | head -1 || true)
  [ -n "$v" ] || { warn "power cuts: $(basename "$a") = $cur, and 'On' is not one of its values ($(cat "$a/possible_values" 2>/dev/null)) - $by_hand"; return 0; }
  if [ "$cur" = "$v" ]; then say "power cuts: BIOS $(basename "$a") = $cur (switches itself on when power returns)"; return 0; fi
  if { printf '%s' "$v" > "$a/current_value"; } 2>/dev/null; then
    if [ "$(cat "$a/current_value")" = "$v" ]; then say "power cuts: BIOS $(basename "$a") $cur -> $v (switches itself on when power returns)"
    else say "power cuts: BIOS $(basename "$a") $cur -> $v, taken over by the BIOS at the next reboot"; fi
  else
    warn "power cuts: could not change BIOS $(basename "$a") (= $cur; a BIOS admin password?) - $by_hand"
  fi
}

net_at_boot() {  # the internet connection must come up at boot with nobody logged in (NetworkManager)
  command -v nmcli >/dev/null && systemctl is-active -q NetworkManager 2>/dev/null || return 0
  local dev con
  dev=$(ip -4 route show default 2>/dev/null | awk '{for (i = 1; i < NF; i++) if ($i == "dev") { print $(i + 1); exit }}')
  [ -n "$dev" ] || { warn "network: no default route right now, so the connection used at boot can't be checked"; return 0; }
  con=$(nmcli -g GENERAL.CONNECTION device show "$dev" 2>/dev/null || true)
  [ -n "$con" ] || { say "network: internet via $dev (not managed by NetworkManager)"; return 0; }
  if [ "$(nmcli -g connection.autoconnect connection show "$con")" != yes ]; then
    nmcli connection modify "$con" connection.autoconnect yes && say "network: '$con' now connects by itself"; fi
  if [ -n "$(nmcli -g connection.permissions connection show "$con")" ]; then
    nmcli connection modify "$con" connection.permissions "" && say "network: '$con' made available before anyone logs in"; fi
  case "$(nmcli -g 802-11-wireless-security.psk-flags connection show "$con" 2>/dev/null || true)" in
    ""|0*) say "network: '$con' ($dev) comes up at boot without a login" ;;
    *) warn "network: Wi-Fi '$con' keeps its password in a user's keyring, so it connects only after that user logs in."
       warn "  store it for the system (type the real Wi-Fi password):  sudo nmcli connection modify '$con' 802-11-wireless-security.psk-flags 0 802-11-wireless-security.psk 'WIFI-PASSWORD'" ;;
  esac
}

autostart_setup() {  # $@ = 5g-up options for the service
  local opts="$*"
  [[ $opts =~ ^[A-Za-z0-9\ ._-]*$ ]] || die "unexpected characters in the 5g-up options: $opts"
  mkdir -p /var/lib/netlabs5g/captures
  cat > /etc/systemd/system/netlabs5g-gnb.service <<EOF
[Unit]
Description=netLabs!UG-5G gNB, site $SITE_NAME (5g-up and its watchdog)
After=network-online.target wg-quick@$WG_IF.service
Wants=network-online.target wg-quick@$WG_IF.service
StartLimitIntervalSec=0

[Service]
# root: the watchdog restarts the gNB without any sudo prompt. Logs: /var/lib/netlabs5g/captures, journalctl -u netlabs5g-gnb
Environment=HOME=/var/lib/netlabs5g NETLABS5G_SERVICE=1
ExecStart=/usr/local/bin/5g-up $opts
KillSignal=SIGINT
KillMode=mixed
TimeoutStopSec=20
Restart=always
RestartSec=15

[Install]
WantedBy=multi-user.target
EOF
  # gNB logs of an always-on cell: keep 30 days
  echo "d /var/lib/netlabs5g/captures 0755 root root 30d" > /etc/tmpfiles.d/netlabs5g.conf
  systemctl daemon-reload; systemctl enable -q netlabs5g-gnb
  say "autostart: netlabs5g-gnb service enabled (5g-up $opts at every boot, restarted if it ever stops)"
  # an idle machine nobody logged into (desktop login screen) would otherwise suspend after ~15-20 min
  if [ "$(systemctl is-enabled suspend.target 2>/dev/null || true)" != masked ]; then
    systemctl mask -q $SLEEP_TARGETS; touch /var/lib/netlabs5g/sleep-masked; fi
  say "sleep: suspend and hibernate disabled (the machine stays on)"
  ac_power_on
  net_at_boot
}

autostart() {
  [ -f "$ETC/site.env" ] || die "not enrolled"
  set -a; . "$ETC/local.env"; . "$ETC/site.env"; set +a
  local what=${1:-status}; shift || true
  case "$what" in
    on)
      [ $# -gt 0 ] || set -- --no-pcap
      autostart_setup "$@"
      if ! systemctl is-active -q netlabs5g-gnb && pgrep -f '^(/usr/bin/|/bin/)?bash [^ ]*(oai-config/5g-up\.sh|bin/5g-up|scripts/5g-up\.sh)( |$)' >/dev/null; then
        say "stopping the 5g-up started by hand; the service takes over"; /usr/local/bin/5g-down >/dev/null 2>&1 || true
      fi
      local t0; t0=$(date +%s)
      systemctl restart netlabs5g-gnb
      say "starting the cell (up to 90 s)"
      local i line=""
      for i in $(seq 1 45); do
        line=$(journalctl -u netlabs5g-gnb --since "@$t0" -o cat --no-pager 2>/dev/null | sed 's/\x1b\[[0-9;]*m//g' | grep -E "on air|up \(RF simulator\)|without an NG|\] (no |gNB bladeRF .* not)" | tail -1 || true)
        [ -n "$line" ] && break; sleep 2
      done
      [ -n "$line" ] && say "service: ${line#\[5g-up\] }" || warn "no word from the cell yet: journalctl -u netlabs5g-gnb -f"
      say "AUTOSTART ON. Test it: pull the power plug, put it back - the cell should be on air ~2 min later (Grafana Cells on air)" ;;
    off)
      systemctl disable --now -q netlabs5g-gnb 2>/dev/null || true
      if [ -f /var/lib/netlabs5g/sleep-masked ]; then systemctl unmask -q $SLEEP_TARGETS; rm -f /var/lib/netlabs5g/sleep-masked; fi
      say "autostart off: cell stopped, not started at boot, sleep allowed again (BIOS power-on setting left as it is). By hand: 5g-up" ;;
    status)
      say "autostart: $(systemctl is-enabled netlabs5g-gnb 2>/dev/null || echo not-installed), service $(systemctl is-active netlabs5g-gnb 2>/dev/null || true), restarts by systemd: $(systemctl show -p NRestarts --value netlabs5g-gnb 2>/dev/null || echo 0)"
      say "sleep: $( [ "$(systemctl is-enabled suspend.target 2>/dev/null || true)" = masked ] && echo disabled || echo 'allowed (an idle login screen may suspend the machine)')"
      ac_power_on_status
      journalctl -u netlabs5g-gnb -n 5 -o cat --no-pager 2>/dev/null | sed 's/^/    /' || true ;;
    *) die "usage: sudo netlabs5g-site autostart on [5g-up options] | off | status" ;;
  esac
}

ac_power_on_status() {
  local d
  for d in "${NETLABS5G_FWATTR:-/sys/class/firmware-attributes}"/*/attributes/*; do
    case "$(basename "$d")" in *AcPwrRcvry*) say "power cuts: BIOS $(basename "$d") = $(cat "$d/current_value")"; return 0 ;; esac
  done
  say "power cuts: BIOS setting not visible from Linux (check 'AC Recovery' / 'AC Behavior' = Power On in the BIOS)"
}

status() {
  [ -f "$ETC/site.env" ] || die "not enrolled"
  set -a; . "$ETC/local.env"; . "$ETC/site.env"; set +a
  say "site $SITE_NAME: gNB ID $GNB_ID, NR cell $NR_CELLID, PCI $PCI, TAC $TAC, PLMN $MCC/$MNC, $DL_MHZ MHz"
  say "tunnel $WG_IF ($(systemctl is-enabled "wg-quick@$WG_IF" 2>/dev/null)/$(systemctl is-active "wg-quick@$WG_IF")), address $WG_CLIENT_IP, public key $(wg pubkey < "$KEY")"
  wg show "$WG_IF" latest-handshakes 2>/dev/null | awk -v now="$(date +%s)" '{ if ($2==0) print "    no handshake yet"; else printf "    last handshake %d s ago\n", now-$2 }'
  ping -c2 -W2 -q "$WG_SERVER_IP" >/dev/null 2>&1 && say "hub $WG_SERVER_IP answers" || warn "hub $WG_SERVER_IP does not answer"
  local r; r=$(sctp_check "$WG_CLIENT_IP" "$AMF_N2_IP") && say "AMF $AMF_N2_IP SCTP $r" || warn "AMF $AMF_N2_IP SCTP $r"
  pgrep -x nr-softmodem >/dev/null && say "gNB running" || say "gNB not running (start: 5g-up)"
  say "site exporter: $(systemctl is-active netlabs5g-exporter 2>/dev/null || true) (reinstall: sudo netlabs5g-site monitor)"
  say "autostart: $(systemctl is-enabled netlabs5g-gnb 2>/dev/null || echo off) (sudo netlabs5g-site autostart status)"
  bladerf_report
}

uninstall() {
  systemctl disable --now -q netlabs5g-gnb 2>/dev/null || true; rm -f /etc/systemd/system/netlabs5g-gnb.service
  systemctl disable --now -q "wg-quick@$WG_IF" 2>/dev/null || true
  rm -f "/etc/wireguard/$WG_IF.conf" "$ETC/site.env" "$ETC/gnb.conf" /usr/local/bin/5g-up /usr/local/bin/5g-down
  systemctl daemon-reload
  say "removed tunnel, site config and commands (kept: OAI in /opt/netlabs5g, key $KEY, $ETC/local.env)"
  say "ask the admin to run:  core/site-admin.py remove <site-name>"
}

upgrade() {  # new gNB bundle (the release pinned above) + re-rendered gnb.conf + site services; restarts the cell
  [ -f "$ETC/site.env" ] || die "not enrolled"
  set -a; . "$ETC/site.env"; set +a
  local bundle="" d sums="$REPO/ran/oai/portable/SHA256SUMS"
  while [ $# -gt 0 ]; do
    case "$1" in --bundle) bundle=$(readlink -f "$2"); shift 2 ;; *) die "usage: sudo netlabs5g-site upgrade [--bundle FILE]" ;; esac
  done
  if [ -z "$bundle" ]; then
    command -v gh >/dev/null || die "no 'gh' here: copy the bundle over (scp) and use --bundle FILE"
    d=$(mktemp -d); chown "$RUN_USER" "$d"
    say "downloading the gNB bundle of release $OAI_RELEASE"
    sudo -u "$RUN_USER" gh release download "$OAI_RELEASE" -R "$GH_REPO" -p 'oai-gnb-portable-*' -p 'SHA256SUMS*' -D "$d" \
      || die "download failed: run 'gh auth login' as $RUN_USER, or copy the bundle over and use --bundle FILE"
    bundle=$(ls "$d"/oai-gnb-portable-*.tar.zst | head -1)
    sums=$(ls "$d"/SHA256SUMS* | head -1)
  fi
  # the bundle must be one the repo knows (a copied file is checked against ran/oai/portable/SHA256SUMS)
  ( cd "$(dirname "$bundle")" && grep -h " $(basename "$bundle")\$" "$sums" | sha256sum -c - >/dev/null ) \
    || die "$(basename "$bundle"): checksum not listed in $(basename "$sums") or mismatch - not installed"
  say "installing $(basename "$bundle")"
  install_bundle "$bundle"
  "$REPO/ran/site/render-gnb-conf.sh" "$ETC/site.env" "$ETC/gnb.conf" && say "gnb.conf re-rendered from the current template"
  monitor || true
  say "$(grep -o 'patches: .*' /opt/netlabs5g/oai/BUILD_INFO || echo 'bundle without netLabs patches')"
  if systemctl is-enabled -q netlabs5g-gnb 2>/dev/null; then
    local t0; t0=$(date +%s); systemctl restart netlabs5g-gnb; say "cell restarting with the new gNB (netlabs5g-gnb)"
    local i line; for i in $(seq 1 45); do
      line=$(journalctl -u netlabs5g-gnb --since "@$t0" -o cat --no-pager 2>/dev/null | sed 's/\x1b\[[0-9;]*m//g' | grep -E "on air|without an NG" | tail -1 || true)
      [ -n "$line" ] && break; sleep 2
    done
    [ -n "$line" ] && say "service: ${line#\[5g-up\] }" || warn "no word from the cell yet: journalctl -u netlabs5g-gnb -f"
  else
    say "start the cell with: 5g-up   (5g-down first if one is running)"
  fi
}

admin_ssh() {  # remote administration over the tunnel: SSH by key only, only from the admin's tunnel address
  local key="" from="10.200.0.2" conf=/etc/ssh/sshd_config.d/10-netlabs5g.conf
  while [ $# -gt 0 ]; do
    case "$1" in --from) from=$2; shift 2 ;; *) key=$1; shift ;; esac
  done
  local re='^(ssh-ed25519|ssh-rsa|ecdsa-sha2-nistp(256|384|521)) [A-Za-z0-9+/=]+( [A-Za-z0-9@._+-]*)?$'
  [[ $key =~ $re ]] \
    || die "usage: sudo netlabs5g-site admin-ssh 'ssh-ed25519 AAAA... comment' [--from 10.200.0.2]  (the admin laptop's PUBLIC key)"
  [[ $from =~ ^10\.200\.0\.[0-9]{1,3}$ ]] || die "--from must be a tunnel address (10.200.0.x)"
  [ "$RUN_USER" != root ] || die "run it with sudo from this site's normal user (the account the admin logs in to)"
  [ -f "$ETC/site.env" ] && { set -a; . "$ETC/site.env"; set +a; }
  command -v sshd >/dev/null || { say "installing openssh-server"; apt-get install -y -q openssh-server >/dev/null; }
  local home grp; home=$(getent passwd "$RUN_USER" | cut -d: -f6); grp=$(id -gn "$RUN_USER")
  install -d -m 700 -o "$RUN_USER" -g "$grp" "$home/.ssh"
  touch "$home/.ssh/authorized_keys"
  grep -qxF "$key" "$home/.ssh/authorized_keys" || echo "$key" >> "$home/.ssh/authorized_keys"
  chown "$RUN_USER:$grp" "$home/.ssh/authorized_keys"; chmod 600 "$home/.ssh/authorized_keys"
  grep -qE '^\s*Include\s+/etc/ssh/sshd_config.d/\*\.conf' /etc/ssh/sshd_config || die "this sshd does not read /etc/ssh/sshd_config.d (OS too old)"
  local old=""; [ -f "$conf" ] && old=$(cat "$conf")
  printf '%s\n' "# netLabs!UG-5G remote administration (netlabs5g-site admin-ssh): keys only, only from the admin's tunnel address" \
    "PasswordAuthentication no" "KbdInteractiveAuthentication no" "PermitRootLogin no" "AllowUsers $RUN_USER@$from" > "$conf"
  # sshd -t needs its privilege separation directory, which only exists once the service has run (not yet right
  # after installing it, nor with socket activation as on Ubuntu 24.04)
  install -d -m 0755 /run/sshd
  if ! sshd -t 2>/tmp/netlabs5g-sshd-test; then     # never leave a config that would stop sshd
    if [ -n "$old" ]; then printf '%s\n' "$old" > "$conf"; else rm -f "$conf"; fi
    die "sshd rejected the configuration: $(cat /tmp/netlabs5g-sshd-test)"
  fi
  systemctl enable -q ssh 2>/dev/null || systemctl enable -q sshd 2>/dev/null || true
  systemctl restart ssh 2>/dev/null || systemctl restart sshd
  say "SSH on: from $from only, key only, user $RUN_USER (passwords and root login off)"
  say "from the admin laptop:  ssh $RUN_USER@${WG_CLIENT_IP:-TUNNEL-ADDRESS}"
}

tunnel_tcp() {  # WireGuard over SSH/TCP when this network blocks UDP (ran/site/tcp_tunnel.py, cloud/tunnel-tcp/)
  local unit=netlabs5g-tunnel-tcp
  case "${1:-status}" in
    on)
      shift; local mode=auto wg_if=$WG_IF site=""
      while [ $# -gt 0 ]; do
        case "$1" in
          --tcp-only) mode=tcp ;;
          --wg-if) wg_if=${2:?--wg-if IF}; shift ;;
          --site) site=${2:?--site NAME}; shift ;;
          *) die "usage: netlabs5g-site tunnel-tcp on [--tcp-only] [--wg-if IF] [--site NAME]" ;;
        esac; shift
      done
      if [ -f "$ETC/site.env" ]; then set -a; . "$ETC/site.env"; set +a; fi
      site=${site:-${SITE_NAME:-}}; [ -n "$site" ] || die "not enrolled here: give --site NAME"
      ip link show "$wg_if" >/dev/null 2>&1 || die "no WireGuard interface $wg_if (tunnel not set up?)"
      command -v ssh >/dev/null || apt-get install -y -qq openssh-client >/dev/null
      install -d -m 755 "$ETC"
      local key=$ETC/tcp-tunnel.key
      [ -s "$key" ] || ssh-keygen -q -t ed25519 -N "" -C "netlabs5g-tcp-tunnel@$site" -f "$key"
      chmod 600 "$key"; chmod 644 "$key.pub"
      python3 - "$REPO/sites/registry.json" "$wg_if" "$mode" "$ETC" "${WG_SERVER_PUBKEY:-}" "${WG_ENDPOINT:-}" "${WG_SERVER_IP:-}" "${HUB:-cloud}" <<'PYCONF'
import json, os, subprocess, sys
reg, wg_if, mode, etc, peer, endpoint, hub_ip, hub = sys.argv[1:]
registry = json.load(open(reg))
sys.path.insert(0, os.path.join(os.path.dirname(reg), "../ran/site"))
from tcp_tunnel import hub_profile
core = hub_profile(registry, hub); t = core["tcp_fallback"]
peer, endpoint, hub_ip = peer or core["wg_server_pubkey"], endpoint or core["wg_endpoint"], hub_ip or core["wg_server_ip"]
if peer not in subprocess.run(["wg", "show", wg_if, "peers"], capture_output=True, text=True).stdout.split():
    sys.exit("[netlabs5g] %s has no peer %s (the hub)" % (wg_if, peer))
host, port = t["ssh"].rsplit(":", 1)
with open(etc + "/tcp-tunnel.known_hosts", "w") as f:
    f.write("%s %s\n" % (host, t["host_key"]))
cfg = {"wg_if": wg_if, "peer": peer, "udp_endpoint": endpoint, "hub_ip": hub_ip, "mode": mode,
       "local_udp": t["local_udp"], "forward_port": t["hub_port"], "hub_relay": "127.0.0.1:%d" % t["hub_port"],
       "ssh": {"host": host, "port": int(port), "user": t["user"], "key": etc + "/tcp-tunnel.key",
               "known_hosts": etc + "/tcp-tunnel.known_hosts"}}
with open(etc + "/tcp-tunnel.json.tmp", "w") as f:
    json.dump(cfg, f, indent=2)
os.replace(etc + "/tcp-tunnel.json.tmp", etc + "/tcp-tunnel.json")
PYCONF
      cat > /etc/systemd/system/$unit.service <<EOF
[Unit]
Description=netLabs!UG-5G tunnel fallback: WireGuard over SSH/TCP when this network blocks UDP
After=network-online.target wg-quick@$wg_if.service
Wants=network-online.target
[Service]
ExecStart=/usr/bin/python3 $REPO/ran/site/tcp_tunnel.py --config $ETC/tcp-tunnel.json
Restart=always
RestartSec=3
MemoryMax=256M
NoNewPrivileges=true
PrivateTmp=true
ProtectHome=read-only
[Install]
WantedBy=multi-user.target
EOF
      systemctl daemon-reload; systemctl enable -q $unit; systemctl restart $unit
      say "TCP fallback on ($mode) for $wg_if: it takes over by itself when UDP to the hub stops working"
      say "send this line to the admin (laptop:  cloud/tunnel-tcp/authorize.sh ...):"
      echo "  cloud/tunnel-tcp/authorize.sh --apply $site '$(cut -d' ' -f1,2 "$key.pub")'"
      ;;
    off)
      systemctl disable --now $unit 2>/dev/null || true
      [ ! -f "$ETC/tcp-tunnel.json" ] || python3 - "$ETC/tcp-tunnel.json" "$REPO/ran/site" <<'PYOFF'
import json, subprocess, sys
c = json.load(open(sys.argv[1]))
subprocess.run(["wg", "set", c["wg_if"], "peer", c["peer"], "endpoint", c["udp_endpoint"]], check=True)
sys.path.insert(0, sys.argv[2]); from tcp_tunnel import Firewall
Firewall(c["udp_endpoint"]).unblock()
PYOFF
      say "TCP fallback off; tunnel endpoint back on UDP (key and config kept)"
      ;;
    status)
      systemctl is-active $unit >/dev/null 2>&1 && say "$unit active" || warn "$unit not running"
      [ ! -f /run/netlabs5g/tcp-tunnel.json ] || python3 -m json.tool /run/netlabs5g/tcp-tunnel.json
      journalctl -u $unit -n 12 --no-pager 2>/dev/null || true
      ;;
    *) die "usage: netlabs5g-site tunnel-tcp on [--tcp-only] [--wg-if IF] [--site NAME] | off | status" ;;
  esac
}

backup_mirror() {  # ciphertext only; token remains in the operator-provided file
  case "${1:-status}" in
    on)
      [ "$#" = 3 ] || die "usage: netlabs5g-site backup-mirror on <url> <token-file>"
      [ -f "$ETC/site.env" ] || die "not enrolled"
      local token_file; token_file=$(readlink -f "$3")
      python3 - "$REPO/ran/site" "$2" "$token_file" "$ETC/backup-mirror.json" <<'PYCONF'
import json, os, pathlib, sys
sys.path.insert(0, sys.argv[1])
from backup_mirror import Client, atomic_json
url, token_file, config = sys.argv[2:]
Client(url, token_file)  # validate locally, no network request and no token copy
if pathlib.Path(token_file).stat().st_uid != 0:
    raise SystemExit('token file must be owned by root')
atomic_json(config, {'url': url, 'token_file': token_file})
PYCONF
      install -d -m 700 /var/lib/netlabs5g/backups
      cat > /etc/systemd/system/netlabs5g-backup-mirror.service <<EOF
[Unit]
Description=netLabs!UG-5G encrypted backup mirror
After=network-online.target wg-quick@$WG_IF.service
Wants=network-online.target
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 $REPO/ran/site/backup_mirror.py --config $ETC/backup-mirror.json
CPUQuota=10%
Nice=19
IOSchedulingClass=idle
MemoryMax=256M
TimeoutStartSec=2h
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=read-only
ReadWritePaths=/var/lib/netlabs5g
EOF
      cat > /etc/systemd/system/netlabs5g-backup-mirror.timer <<'EOF'
[Unit]
Description=netLabs!UG-5G nightly backup copy
[Timer]
OnCalendar=*-*-* 03:30:00 Etc/UTC
RandomizedDelaySec=15m
Persistent=true
[Install]
WantedBy=timers.target
EOF
      systemctl daemon-reload
      systemctl enable --now netlabs5g-backup-mirror.timer
      say "backup mirror enabled for 03:30 Etc/UTC (+ up to 15 minutes)"
      ;;
    off)
      systemctl disable --now netlabs5g-backup-mirror.timer 2>/dev/null || true
      systemctl stop netlabs5g-backup-mirror.service 2>/dev/null || true
      say "backup mirror stopped (encrypted copies and token file kept)"
      ;;
    status)
      systemctl status netlabs5g-backup-mirror.timer --no-pager || true
      [ ! -f /var/lib/netlabs5g/backup-status.json ] || cat /var/lib/netlabs5g/backup-status.json
      ;;
    *) die "usage: netlabs5g-site backup-mirror on <url> <token-file> | off | status" ;;
  esac
}

case "$cmd" in
  prepare) prepare "$@" ;; enroll) enroll "$@" ;; status) status ;; uninstall) uninstall ;;
  monitor) monitor ;;
  backup-mirror) backup_mirror "$@" ;;
  dual-hub) exec python3 "$REPO/core/hub/hub-setup.py" "$@" --site ;;
  tunnel-tcp) tunnel_tcp "$@" ;;
  bladerf) case "${1:-provision}" in
             status) shift || true; python3 "$REPO/ran/bladerf/provision.py" status "$@" 2>&1 | grep -v "^\[WARNING" ;;
             provision) shift || true; bladerf_provision "$@" ;;
             *) bladerf_provision "$@" ;;
           esac ;;
  autostart) autostart "$@" ;;
  migrate) migrate ;;
  admin-ssh) admin_ssh "$@" ;;
  upgrade) upgrade "$@" ;;
  key) [ -s "/etc/wireguard/$WG_IF.pub" ] || die "no key yet - run prepare"; echo "public key: $(cat /etc/wireguard/$WG_IF.pub)"; echo "admin laptop: $(admin_command "${1:-}")" ;;
  *) sed -n '2,14p' "$0"; exit 2 ;;
esac

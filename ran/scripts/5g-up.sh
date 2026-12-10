#!/usr/bin/env bash
# 5g-up — start the lab 5G SA cell (OAI gNB + bladeRF) and join it to the Open5GS core.
# On a site enrolled as in Chapter 11 everything (identity, frequency, tunnel, OAI path) comes from
# /etc/netlabs5g/local.env + /etc/netlabs5g/site.env; without them the lab.env defaults apply.
#
#   5g-up                     start the cell, pcaps on, watchdog on
#   5g-up --tx-att 6          less TX gain (TX gain = 73 - att; default 0 -> 73)
#   5g-up --backoff 30        OAI digital TX backoff in dB (bladeRF DAC is 12-bit)
#   5g-up --rxgain 40         gNB RX gain
#   5g-up --no-pcap           no MAC / N2-N3 captures
#   5g-up --no-watchdog       don't auto-restart the gNB (the watchdog restarts it when it exits, stops scheduling
#                             for 15 s, loses the AMF for 90 s, or has no NG Setup 2 min after a start)
#   5g-up --serial <serial>   use this bladeRF (default: SDR_SERIAL or a registered gNB)
#   5g-up --check             print the resolved settings and exit before any hardware or network operation
#   5g-up --rfsim             no radio: OAI RF simulator (tests the tunnel + core path of a new site)
#   5g-up --scope             live PHY scope window (OAI imscope: uplink constellations, LLRs, channel, time domain)
#   5g-up --scope-record      record I/Q snapshots into the run's captures (imscope-dump/; view: imscope_iq_file_viewer)
#
# Ctrl-C stops the gNB and the captures cleanly. Unattended sites: `sudo netlabs5g-site autostart on` runs this
# script as the netlabs5g-gnb boot service instead (as root, so no sudo password is ever needed).
set -u

# Multi-site: an enrolled machine has /etc/netlabs5g/{local,site}.env (see Chapter 11).
SITE_DIR="${NETLABS5G_ETC:-/etc/netlabs5g}"
[ -r "$SITE_DIR/local.env" ] && { set -a; . "$SITE_DIR/local.env"; set +a; }
[ -r "$SITE_DIR/site.env" ] && { set -a; . "$SITE_DIR/site.env"; set +a; }

# Personal defaults for this user, e.g. OAI_BUILD=$HOME/oai-cb-build: ~/.config/netlabs5g/5g-up.env, one KEY=value per
# line (~ and $HOME are expanded). Anything already set in the environment or by the site files above wins.
USER_ENV="${XDG_CONFIG_HOME:-$HOME/.config}/netlabs5g/5g-up.env"
if [ -r "$USER_ENV" ]; then
  while IFS='=' read -r k v; do
    [[ $k =~ ^[A-Z_][A-Z0-9_]*$ ]] || continue
    [ -n "${!k+x}" ] && continue
    v=${v/#\~/$HOME}; v=${v//\$HOME/$HOME}; export "$k=$v"
  done < "$USER_ENV"
fi

# Everything below can be overridden from the environment (e.g. `. rendered/<site>/env.sh` first);
# the defaults follow book/lab.env.
OAI_BUILD="${OAI_BUILD:-$HOME/openairinterface5g/cmake_targets/ran_build/build}"
KIT="${KIT:-$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)}"
SITE="${SITE:-mylab}"
# Either bladeRF x40 role can be selected explicitly or registered by the operator.
KNOWN_SERIALS="${GNB_SERIALS:-}"
# every gNB board provisioned by ran/bladerf/provision.py (ran/bladerf/boards.json) also counts as known (after the above)
BOARDS_JSON="$(dirname "$(readlink -f "$0")")/../bladerf/boards.json"
[ -r "$BOARDS_JSON" ] && KNOWN_SERIALS="$KNOWN_SERIALS $(python3 -c 'import json,sys; b=json.load(open(sys.argv[1])); print(" ".join(k for k, v in b.items() if v.get("role") == "gnb"))' "$BOARDS_JSON" 2>/dev/null)"
# boards the registry marks faulty (or as UE radios) are never picked, not even as the "first one found"
BAD_SERIALS=$([ -r "$BOARDS_JSON" ] && python3 -c 'import json,sys; b=json.load(open(sys.argv[1])); print(" ".join(k for k, v in b.items() if v.get("role") in ("faulty", "ue")))' "$BOARDS_JSON" 2>/dev/null)
GNB_SERIAL=""
TRANSPORT="${TRANSPORT:-lan}"                 # wireguard | lan
WG_IF="${WG_IF:-wg0}"                              # tunnel interface (sites: netlabs5g)
CORE_PEER="${WG_SERVER_IP:-10.200.0.1}"          # WireGuard peer on the core side
WG_ENDPOINT="${WG_ENDPOINT:-${CP_PUBLIC_IP:-}:${WG_PORT:-51820}}"
CAP_IF="${RAN_CAPTURE_IF:-${RAN_IF:-}}"
if [ "$TRANSPORT" = wireguard ]; then CAP_IF="${CAP_IF:-$WG_IF}"; fi
CAPTURES="${CAPTURE_DIR:-$HOME/captures}"
FPGA_WANT="${BLADERF_FPGA:-0.16.0}"

PLMN="00101"; TX_ATT="${TX_ATT:-0}"; BACKOFF="${TX_BACKOFF_DB:-27}"; RXGAIN="${RX_GAIN:-40}"
PCAP=1; WATCHDOG=1; RFSIM=0; SCOPE=""; CHECK=0
while [ $# -gt 0 ]; do
  case "$1" in
    --plmn|--tx-att|--backoff|--rxgain|--serial)
      [ "$#" -ge 2 ] || { echo "missing value for $1" >&2; exit 2; } ;;
  esac
  case "$1" in
    --check) CHECK=1; shift ;;
    --plmn) PLMN="$2"; shift 2 ;;
    --tx-att) TX_ATT="$2"; shift 2 ;;
    --backoff) BACKOFF="$2"; shift 2 ;;
    --rxgain) RXGAIN="$2"; shift 2 ;;
    --no-pcap) PCAP=0; shift ;;
    --no-watchdog) WATCHDOG=0; shift ;;
    --serial) GNB_SERIAL="$2"; shift 2 ;;
    --rfsim) RFSIM=1; shift ;;
    --scope) SCOPE=imscope; shift ;;
    --scope-record) SCOPE=imscope-record; shift ;;
    -h|--help) sed -n '2,/^set -u/{ /^set -u/!p; }' "$0"; exit 0 ;;
    *) echo "unknown option $1"; exit 2 ;;
  esac
done
case "$PLMN" in
  00101|001/01) ;;
  *) echo "use lab.env to set the PLMN and render the gNB config" >&2; exit 2 ;;
esac
CONF="${GNB_CONF:-$KIT/rendered/$SITE/ran/gnb.conf}"
PLMN_TXT="${MCC:-001}/${MNC:-01}"
CELL_TXT="site ${SITE_NAME:-$SITE}, ${DL_FREQ_HZ:-2164850000} Hz, PLMN $PLMN_TXT, PCI ${PCI:-0}"

if [ "$CHECK" = 1 ]; then
  printf 'site=%s\ntransport=%s\nconfig=%s\nOAI_BUILD=%s\nserial=%s\nPLMN=%s\n' \
    "${SITE_NAME:-$SITE}" "$TRANSPORT" "$CONF" "$OAI_BUILD" \
    "${GNB_SERIAL:-${SDR_SERIAL:-CHANGE_ME_GNB_SERIAL}}" "$PLMN_TXT"
  exit 0
fi

say()  { printf '\033[1;32m[5g-up]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[5g-up]\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m[5g-up]\033[0m %s\n' "$*"; exit 1; }

# E2 agent: the RIC address comes from RIC_IP or lab.env's RIC_E2_IP; service models from the bundle's lib/flexric,
# else from the native install. Skipped for builds without the agent. A missing RIC never stops the cell (gnb-e2-no-ric patch).
E2_ARGS=()
if grep -aq near_ric_ip_addr "$OAI_BUILD/nr-softmodem" 2>/dev/null; then
  if [ -d "$OAI_BUILD/../lib/flexric" ]; then E2_SM="$(readlink -f "$OAI_BUILD/..")/lib/flexric/"; else E2_SM=/usr/local/lib/flexric/; fi
  E2_ARGS=(--e2_agent.near_ric_ip_addr "${RIC_IP:-${RIC_E2_IP:-10.10.0.247}}" --e2_agent.sm_dir "$E2_SM")
fi

# With autostart this script runs as the netlabs5g-gnb service; a second copy started by hand would fight it for the radio.
if [ -z "${NETLABS5G_SERVICE:-}" ] && systemctl is-active -q netlabs5g-gnb 2>/dev/null; then
  die "the cell already runs as the netlabs5g-gnb service (autostart). Watch it: journalctl -u netlabs5g-gnb -f | restart: sudo systemctl restart netlabs5g-gnb | stop: 5g-down"
fi

RUNAS=(sudo)
if [ "$(id -u)" = 0 ]; then
  sudo() { "$@"; }; RUNAS=()   # root (the autostart service): nothing to ask for, and sudo may not even be installed
elif ! sudo -n -l "$OAI_BUILD/nr-softmodem" >/dev/null 2>&1; then
  sudo -v || die "sudo is needed for the gNB and the captures"   # asks for the password once
  # keep that sudo ticket fresh while 5g-up runs: the watchdog restarts the gNB with sudo, and after the default
  # 15 minutes an expired ticket made it sit at a password prompt with the cell off air
  ( while sleep 60 && kill -0 $$ 2>/dev/null; do sudo -n -v 2>/dev/null || exit; done ) &
fi

[ -r "$CONF" ] || die "gNB config $CONF not found"
[ -x "$OAI_BUILD/nr-softmodem" ] || die "no nr-softmodem in $OAI_BUILD"

# 1. Power: a weak USB-C source makes Dell firmware pin the CPU at 400 MHz, and OAI then can't keep real time.
[ -r /sys/class/power_supply/AC/online ] && [ "$(cat /sys/class/power_supply/AC/online)" != 1 ] && warn "not on mains power: plug in the charger directly"
if [ -r /sys/devices/system/cpu/cpu2/cpufreq/scaling_cur_freq ]; then
  taskset -c 2 timeout 2 sh -c 'while :; do :; done' & BURN=$!; sleep 1
  # wait for the load generator only: a bare 'wait' also waits for the sudo keepalive loop above and never returns
  MHZ=$(( $(cat /sys/devices/system/cpu/cpu2/cpufreq/scaling_cur_freq) / 1000 )); wait "$BURN"
  [ "$MHZ" -ge 1500 ] || die "CPU is throttled to ${MHZ} MHz under load. Unplug USB-C monitors/docks that charge weakly and connect the charger."
  say "CPU ${MHZ} MHz under load"
fi
if powerprofilesctl set performance 2>/dev/null; then say "power profile: performance"
elif ls /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor >/dev/null 2>&1; then
  echo performance | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor >/dev/null 2>&1 && say "CPU governor: performance"
fi

# 2. WireGuard to the core (starts at boot; restart it if the peer isn't answering). Skipped when TRANSPORT=lan.
if [ "$TRANSPORT" = wireguard ] && ! ping -c1 -W2 "$CORE_PEER" >/dev/null 2>&1; then
  warn "core peer $CORE_PEER not answering, restarting wg-quick@$WG_IF"
  sudo systemctl restart "wg-quick@$WG_IF"
  for i in $(seq 1 15); do ping -c1 -W1 "$CORE_PEER" >/dev/null 2>&1 && break; sleep 1; done
  ping -c1 -W2 "$CORE_PEER" >/dev/null 2>&1 || die "no WireGuard path to the core. Needs internet with outbound UDP to $WG_ENDPOINT."
fi
[ "$TRANSPORT" = wireguard ] && say "WireGuard up (core peer $CORE_PEER via $WG_ENDPOINT)" || say "transport: $TRANSPORT"

# 3. The gNB bladeRF (FPGA 0.16.0 autoloads from flash). Use whichever known board is plugged in.
if [ "$RFSIM" = 1 ]; then
  RF_ARGS=(--rfsim); say "RF simulator (no radio), rfsim server port $(awk -F'[=;]' '/serverport/{gsub(/ /,"",$2); print $2}' "$CONF")"
else
GNB_SERIAL="${GNB_SERIAL:-${SDR_SERIAL:-}}"
[[ "$GNB_SERIAL" != CHANGE_ME* ]] || die "set SDR_SERIAL in ~/lab.env or pass --serial"
FOUND=$(bladeRF-cli -p 2>/dev/null | awk '/Serial/{print $2}')
for s in $BAD_SERIALS; do echo "$FOUND" | grep -Fxq -- "$s" && warn "ignoring bladeRF $s (ran/bladerf/boards.json: $(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]].get("role"))' "$BOARDS_JSON" "$s"))"; FOUND=$(echo "$FOUND" | grep -Fxv -- "$s"); done
[ -n "$FOUND" ] || die "no bladeRF found on USB"
if [ -z "$GNB_SERIAL" ]; then
  for s in $KNOWN_SERIALS; do echo "$FOUND" | grep -Fxq -- "$s" && { GNB_SERIAL=$s; break; }; done
  [ -n "$GNB_SERIAL" ] || die "choose a gNB explicitly with SDR_SERIAL or --serial"
fi
echo "$FOUND" | grep -Fxq -- "$GNB_SERIAL" || die "gNB bladeRF $GNB_SERIAL not found on USB (found: $(echo $FOUND))"
bladeRF-cli -d "*:serial=$GNB_SERIAL" -e version 2>/dev/null | grep -q "$FPGA_WANT" || die "gNB bladeRF $GNB_SERIAL is not provisioned (FPGA $FPGA_WANT not loaded): sudo netlabs5g-site bladerf"
say "gNB bladeRF $GNB_SERIAL ready"
RF_ARGS=(--RUs.[0].sdr_addrs "*:serial=$GNB_SERIAL" --RUs.[0].att_tx "$TX_ATT" --RUs.[0].max_rxgain "$RXGAIN")
fi

# 4. Clean slate and captures.
if [ "$PCAP" = 1 ] && [ -z "$CAP_IF" ]; then die "set RAN_CAPTURE_IF or pass --no-pcap"; fi
sudo pkill -INT -x nr-softmodem 2>/dev/null; sleep 2; sudo pkill -KILL -x nr-softmodem 2>/dev/null
RUN="$CAPTURES/run_$(date +%Y%m%d_%H%M%S)"; mkdir -p "$RUN"
CAP_PIDS=()
if [ "$PCAP" = 1 ]; then
  sudo dumpcap -q -i lo -f "udp port 9999" -F pcap -w - > "$RUN/gnb_mac.pcap" 2>/dev/null & CAP_PIDS+=($!)
  sudo dumpcap -q -i "$CAP_IF" -f "sctp port 38412 or udp port 2152" -F pcap -w - > "$RUN/n2n3.pcap" 2>/dev/null & CAP_PIDS+=($!)
  say "captures -> $RUN (gnb_mac.pcap, n2n3.pcap)"
fi

stop_all() {
  say "stopping"
  sudo pkill -INT -x nr-softmodem 2>/dev/null; sleep 3; sudo pkill -KILL -x nr-softmodem 2>/dev/null
  sudo pkill -INT -x dumpcap 2>/dev/null
  [ "${XHOST_ROOT:-0}" = 1 ] && xhost -SI:localuser:root >/dev/null 2>&1
  say "logs and captures in $RUN"
  exit "${1:-0}"
}
trap stop_all INT TERM

# PHY scope (OAI imscope plug-in, built with -DENABLE_IMSCOPE=ON / -DENABLE_IMSCOPE_RECORD=ON). The gNB runs as root, so the
# window is shown through XWayland/X11 with this user's X cookie; the recorder writes into this run's captures.
SCOPE_ARGS=(); SCOPE_ENV=(); XHOST_ROOT=0
if [ "$SCOPE" = imscope ]; then
  [ -r "$OAI_BUILD/libimscope.so" ] || die "this gNB build has no imscope plug-in ($OAI_BUILD/libimscope.so): build it with -DENABLE_IMSCOPE=ON"
  [ -n "${DISPLAY:-}" ] || die "--scope needs a desktop session (no DISPLAY); use --scope-record on a headless site"
  SCOPE_ARGS=(--imscope); SCOPE_ENV=(env DISPLAY="$DISPLAY" XAUTHORITY="${XAUTHORITY:-$HOME/.Xauthority}")
  if [ ${#RUNAS[@]} -gt 0 ] && command -v xhost >/dev/null && xhost +SI:localuser:root >/dev/null 2>&1; then XHOST_ROOT=1; fi
  say "PHY scope: imscope window (closing it leaves the cell running)"
elif [ "$SCOPE" = imscope-record ]; then
  [ -r "$OAI_BUILD/libimscope_record.so" ] || die "this gNB build has no imscope recorder: build it with -DENABLE_IMSCOPE_RECORD=ON"
  mkdir -p "$RUN/imscope-dump"; ln -sfn "$RUN/imscope-dump" "$OAI_BUILD/imscope-dump" 2>/dev/null \
    || die "cannot link $OAI_BUILD/imscope-dump to this run's captures"
  SCOPE_ARGS=(--imscope-record); say "PHY scope recording into $RUN/imscope-dump (max 1 GB per run)"
fi

start_gnb() {
  N=$((N + 1)); LOG="$RUN/gnb_$N.log"; LOG_OFF=0; NG=none; NG_SINCE=$(date +%s); LAST_ADV=$(date +%s)
  ( cd "$OAI_BUILD" && exec ${RUNAS[@]+"${RUNAS[@]}"} ${SCOPE_ENV[@]+"${SCOPE_ENV[@]}"} ./nr-softmodem -O "$CONF" "${RF_ARGS[@]}" ${E2_ARGS[@]+"${E2_ARGS[@]}"} \
      --L1s.[0].tx_amp_backoff_dB "$BACKOFF" --opt.type wireshark --opt.ip 127.0.0.1 ${SCOPE_ARGS[@]+"${SCOPE_ARGS[@]}"} ) > "$LOG" 2>&1 &
  for i in $(seq 1 60); do grep -aq "RU 0 RF started" "$LOG" && break; grep -aq "Assert\|Exiting" "$LOG" && break; sleep 1; done
  if grep -aq "NGSetupResponse" "$LOG"; then
    if [ "$RFSIM" = 1 ]; then say "gNB #$N up (RF simulator): $CELL_TXT, AMF connected"
    else say "gNB #$N on air: $CELL_TXT, TX gain $((73 - TX_ATT)), backoff ${BACKOFF} dB, RX gain $RXGAIN, AMF connected"; fi
  else
    warn "gNB #$N started without an NG Setup Response yet (check the core / AMF); log $LOG"
  fi
}

scan_log() {  # only what the gNB wrote since the last look: scheduler ticks and the NG (AMF) state
  local size from marks ev; size=$(stat -c %s "$LOG" 2>/dev/null || echo 0)
  [ "$size" -gt "$LOG_OFF" ] || return 0
  # a gNB that floods its log (OAI looping on "Invalid HARQ PID -1" wrote 3.3 GB in under a
  # minute, ~100 MB/s) must not cost memory here: only the three markers are kept, from at most the last 2 MB per look
  from=$LOG_OFF; [ $((size - from)) -gt 2097152 ] && from=$((size - 2097152))
  if [ $((size - LOG_OFF)) -gt $((FLOOD_BPS * 5)) ]; then FLOOD_N=$((FLOOD_N + 1)); else FLOOD_N=0; fi
  if [ $((size - LOG_OFF)) -gt 10485760 ]; then FLOOD_FAST=$((FLOOD_FAST + 1)); else FLOOD_FAST=0; fi
  marks=$(tail -c +$((from + 1)) "$LOG" 2>/dev/null | head -c $((size - from)) | tr -d '\000' \
          | grep -aoE "Frame\.Slot|Received NGSetupResponse|Received SCTP SHUTDOWN EVENT" | uniq | tail -20)
  LOG_OFF=$size
  grep -q "Frame.Slot" <<<"$marks" && LAST_ADV=$(date +%s)
  # OAI re-dials the AMF by itself ~30 s after losing it ("AMF state = 0" is part of that re-dial, not a loss)
  ev=$(grep -E "NGSetupResponse|SHUTDOWN" <<<"$marks" | tail -1)
  case "$ev" in *NGSetupResponse) NG=up ;; *SHUTDOWN*) NG=lost; NG_SINCE=$(date +%s) ;; esac
}

flood_line() {  # the line a flooding gNB repeats, for the restart message
  tail -c 200000 "$LOG" 2>/dev/null | sed 's/\x1b\[[0-9;]*m//g' | sort | uniq -c | sort -rn | head -1 | sed 's/^ *//' | cut -c1-100
}

gnb_ok() {  # sets WHY when the gNB needs a restart
  pgrep -x nr-softmodem >/dev/null || { WHY="exited"; return 1; }
  scan_log
  local now; now=$(date +%s)
  [ $((now - LAST_ADV)) -lt 15 ] || { WHY="hung (no scheduler output for 15 s)"; return 1; }
  [ "$NG" = lost ] && [ $((now - NG_SINCE)) -ge 90 ] && { WHY="lost the AMF 90 s ago and OAI did not reconnect"; return 1; }
  [ "$NG" = none ] && [ $((now - NG_SINCE)) -ge 120 ] && { WHY="no NG Setup with the AMF 2 min after the start"; return 1; }
  # a log growing > FLOOD_BPS for a minute, or > 2 MB/s for 10 s, means OAI is stuck in a loop (normal: < 1 KB/s)
  [ "$FLOOD_FAST" -ge 2 ] && { WHY="log flood (> 2 MB/s for 10 s): $(flood_line)"; FLOOD_N=0; FLOOD_FAST=0; return 1; }
  [ "$FLOOD_N" -ge 12 ] && { WHY="log flood (> $((FLOOD_BPS / 1024)) KB/s for 60 s): $(flood_line)"; FLOOD_N=0; return 1; }
  return 0
}

FLOOD_BPS=${NETLABS5G_FLOOD_BPS:-102400}; FLOOD_N=0; FLOOD_FAST=0
N=0; start_gnb; TICK=0
while true; do
  sleep 5; TICK=$((TICK + 5))
  if ! gnb_ok; then
    if [ "$WATCHDOG" = 1 ]; then
      warn "gNB #$N $WHY, restarting it (log kept: $LOG)"
      sudo pkill -KILL -x nr-softmodem 2>/dev/null; sleep 2; start_gnb
    else
      warn "gNB #$N $WHY; log $LOG"; stop_all 1
    fi
  fi
  if [ $((TICK % 60)) -eq 0 ]; then
    UES=$(tail -c 300000 "$LOG" | sed 's/\x1b\[[0-9;]*m//g' | grep -aE "UE RNTI [0-9a-f]{4} .*(in|out-of)-sync" | tail -1 | cut -c1-90)
    say "alive, gNB #$N, connects: $(grep -ac 'RRC_CONNECTED reached' "$LOG"), last UE: ${UES:-none}"
  fi
done

#!/bin/bash
# Containers "xapp-kpm" and "xapp-ran" of pod nearrt-ric: keep one monitoring xApp running.
#   xapp-loop.sh kpm   xapp_kpm_moni               KPM, one report a second, S-NSSAI KPM_SST / KPM_SD (default 1 / 0x000001)
#   xapp-loop.sh ran   xapp_gtp_mac_rlc_pdcp_moni  MAC, RLC, PDCP, GTP service models (XAPP_SMS, XAPP_SM_INTERVAL)
# Monitoring only: these xApps subscribe and read; neither sends a control message.
# Why a loop: a FlexRIC xApp learns the E2 nodes only once, when it starts, and stock xApps stop after XAPP_DURATION
# seconds. So: start when the RIC lists at least one node and the list has been stable for 5 s; stop when the exporter
# changes /run/ric/nodes (node joined or left, or the RIC restarted); start again. Also restart every RUN_SECONDS to
# rotate the sqlite file, and back off when the xApp dies at once (e.g. the RIC lists a node that is already gone).
set -u
kind=${1:?kpm|ran}
B=/opt/ric RUN=/run/ric D=/data/$kind
RUN_SECONDS=${RUN_SECONDS:-21600} KEEP_DBS=${KEEP_DBS:-2}
case $kind in
  kpm) bin=xapp_kpm_moni; export KPM_MEAS_LIST=$B/share/28_552_kpm_meas.txt KPM_SST=${KPM_SST:-1} KPM_SD=${KPM_SD:-0x000001} ;;
  ran) bin=xapp_gtp_mac_rlc_pdcp_moni ;;
  *) echo "usage: $0 kpm|ran" >&2; exit 2 ;;
esac
export XAPP_DURATION=-1                       # run until stopped
export XAPP_DB_PERIOD_MS=${XAPP_DB_PERIOD_MS:-1000}
mkdir -p "$D"
nodes() { cat "$RUN/nodes" 2>/dev/null; }
listed() { [ "$(nodes | wc -l)" -ge 2 ]; }    # "gen <stamp>" plus at least one node ID
delay=5
while true; do
  until listed; do sleep 2; done
  want=$(nodes); sleep 5
  [ "$(nodes)" = "$want" ] || continue        # still changing: let it settle first
  db=$kind-$(date +%s).db
  echo "[loop] $kind: starting $bin, nodes: $(echo "$want" | tail -n +2 | tr '\n' ' ')"
  start=$SECONDS
  "$B/bin/$bin" -c /etc/flexric/flexric.conf -p "$B/lib/flexric/" -a 127.0.0.1 -d "$D/" -n "$db" &
  pid=$!
  while kill -0 "$pid" 2>/dev/null; do
    sleep 2
    [ "$(nodes)" = "$want" ] || { echo "[loop] $kind: E2 nodes or RIC changed, restarting"; break; }
    [ $((SECONDS - start)) -lt "$RUN_SECONDS" ] || { echo "[loop] $kind: rotating the database"; break; }
  done
  if kill -0 "$pid" 2>/dev/null; then
    kill -INT "$pid"
    for _ in 1 2 3 4 5 6 7 8 9 10; do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
    kill -KILL "$pid" 2>/dev/null
  fi
  wait "$pid" 2>/dev/null
  # keep the newest KEEP_DBS database files (the exporter reads the newest one), delete the rest with their WAL files
  ls -1t "$D"/*.db 2>/dev/null | tail -n +$((KEEP_DBS + 1)) | while read -r f; do rm -f "$f" "$f-wal" "$f-shm"; done
  if [ $((SECONDS - start)) -lt 30 ]; then delay=$((delay * 2 > 120 ? 120 : delay * 2)); else delay=5; fi
  sleep "$delay"
done

#!/usr/bin/env bash
# Acceptance gates and private loopback RIC lifecycle; sourced by test-in-container.sh and offline tests.
fail() {
  echo "FAIL: $*"
  # the container log keeps only tails: every E2 line of the gNB run, so agent behaviour can be read after the pod is gone
  [ -z "${GNB_LOG:-}" ] || [ ! -f "$GNB_LOG" ] || { echo "=== E2 lines of $GNB_LOG"; grep -an 'E2' "$GNB_LOG" | tail -150; }
  exit 1
}
fixed_agent() { grep -aEq 'patches[:=].*\bgnb-e2-agent-robust\b' "$1"; }
check_abort() {
  if grep -aEq 'Assertion|AssertFatal|Segmentation fault|Illegal instruction' "$1"; then fail "abort in $1"; fi
}
check_no_ric() {
  local info=$1 log=$2 sent
  if fixed_agent "$info"; then
    grep -aEq 'E2 SETUP REQUEST timeout|E2 SETUP-REQUEST queued until the association to the nearRT-RIC is up' "$log" \
      || fail 'no E2 Setup retry or queued setup seen'
    # One initial send plus timer resends; queued/not-sending messages are not transmissions.
    sent=$(grep -aEc 'E2 SETUP-REQUEST tx|E2 SETUP REQUEST timeout\. Resending again \(tx\)' "$log" || true)
    [ "$sent" -ge 1 ] && [ "$sent" -le 3 ] || fail "no-RIC setup sends = $sent (expected 1..3)"
  else
    grep -aq 'E2 SETUP REQUEST timeout' "$log" || fail 'no E2 Setup retry seen'
  fi
  check_abort "$log"
}
check_registry() {
  if ! awk '/Registered E2 nodes = / { split($0, a, "Registered E2 nodes = "); if (a[2]+0 > 1) bad=1 } END { exit bad }' "$@"; then
    fail 'private RIC registered more than 1 E2 node'
  fi
}
subscribed() {
  grep -aq 'Successfully subscribed to RAN_FUNC_ID 142\b' "$1" &&
    grep -aq 'Successfully subscribed to RAN_FUNC_ID 143\b' "$1" &&
    grep -aq 'Successfully subscribed to RAN_FUNC_ID 2\b' "$2"
}
indications() {
  grep -aq 'MAC ind_msg latency' "$1" && grep -aq 'RLC ind_msg latency' "$1"
}
stop_pids() {
  local signal=$1 grace=$2 pid; shift 2
  [ "$#" -gt 0 ] || return 0
  kill "-$signal" "$@" 2>/dev/null || true
  sleep "$grace"
  kill -KILL "$@" 2>/dev/null || true
  for pid in "$@"; do wait "$pid" 2>/dev/null || true; done
}
stop_gnb() {
  [ -n "$PID" ] || return 0
  stop_pids INT 3 "$PID"
  PID=""
}
restore_path() {
  [ "$BLACKHOLE" = 1 ] || return 0
  iptables -w 2 -D OUTPUT -d 127.0.0.1 -p sctp --dport 36421 -j DROP || return 1
  BLACKHOLE=0
}
test_cleanup() {
  local rc=$?
  trap - EXIT TERM INT
  restore_path || { echo 'FAIL: could not remove private-RIC blackhole'; rc=1; }
  local pids=()
  [ -z "$RIC_PID" ] || pids+=("$RIC_PID")
  [ -z "$RAN_PID" ] || pids+=("$RAN_PID")
  [ -z "$KPM_PID" ] || pids+=("$KPM_PID")
  stop_pids TERM 5 "${pids[@]}"
  stop_gnb
  if [ "$rc" != 0 ]; then
    echo "FAIL: container acceptance test exited with status $rc"
    for log in /work/gnb*.log /work/private-ric/*.log; do
      [ ! -f "$log" ] || { echo "=== $log"; tail -40 "$log"; }
    done
  fi
  exit "$rc"
}
gnb_alive() {
  kill -0 "$PID" 2>/dev/null || fail "gNB exited during $STEP"
  check_abort "$GNB_LOG"
}
private_alive() {
  gnb_alive
  kill -0 "$RIC_PID" 2>/dev/null || fail "private RIC exited during $STEP"
  check_registry "${RIC_LOGS[@]}"
}
wait_private() {
  local end=$((SECONDS + $1))
  while ((SECONDS < end)); do private_alive; sleep 1; done
}
wait_gnb() {
  local end=$((SECONDS + $1))
  while ((SECONDS < end)); do gnb_alive; sleep 1; done
}
start_private_ric() {
  local generation=$1 start=$SECONDS before
  STEP="RIC start $generation"
  before=$(grep -ac 'E2 SETUP RESPONSE rx' "$GNB_LOG" || true)
  RIC_LOG="$D/ric-$generation.log"; RIC_LOGS+=("$RIC_LOG")
  : > "$RIC_LOG"                          # the first health check may run before the child opens its log
  stdbuf -oL -eL /opt/ric/bin/nearRT-RIC -c "$D/flexric.conf" -p /opt/ric/lib/flexric/ -a 127.0.0.1 > "$RIC_LOG" 2>&1 &
  RIC_PID=$!
  while ((SECONDS - start < 60)); do
    private_alive
    # 'Registered E2 nodes = N' is printed only when an xApp connects (E42), so it cannot gate the E2 setup;
    # check_registry applies it once the xApps are up.
    if grep -aq 'E2 SETUP-REQUEST rx' "$RIC_LOG" &&
       [ "$(grep -ac 'E2 SETUP RESPONSE rx' "$GNB_LOG" || true)" -gt "$before" ]; then
      echo "private RIC start $generation: E2 setup in $((SECONDS - start)) s"
      return
    fi
    sleep 1
  done
  fail "$STEP: no fresh E2 setup within 60 s"
}
start_private_xapps() {
  local generation=$1 start
  STEP="xApps $generation"
  # xapp-loop.sh waits for a stable node list before discovering nodes once at startup.
  wait_gnb 5
  RAN_LOG="$D/xapp-ran-$generation.log"; KPM_LOG="$D/xapp-kpm-$generation.log"
  export XAPP_SMS=mac,rlc XAPP_SM_INTERVAL=10_ms XAPP_DURATION=-1 XAPP_DB_PERIOD_MS=1000
  export KPM_MEAS_LIST=/opt/ric/share/28_552_kpm_meas.txt KPM_SST=1 KPM_SD=0x000001
  stdbuf -oL -eL /opt/ric/bin/xapp_gtp_mac_rlc_pdcp_moni -c "$D/flexric.conf" -p /opt/ric/lib/flexric/ \
    -a 127.0.0.1 -d "$D/" -n "ran-$generation.db" > "$RAN_LOG" 2>&1 &
  RAN_PID=$!
  stdbuf -oL -eL /opt/ric/bin/xapp_kpm_moni -c "$D/flexric.conf" -p /opt/ric/lib/flexric/ \
    -a 127.0.0.1 -d "$D/" -n "kpm-$generation.db" > "$KPM_LOG" 2>&1 &
  KPM_PID=$!
  start=$SECONDS
  while ((SECONDS - start < 30)); do
    private_alive
    kill -0 "$RAN_PID" 2>/dev/null || fail "$STEP: MAC/RLC xApp exited"
    kill -0 "$KPM_PID" 2>/dev/null || fail "$STEP: KPM xApp exited"
    if subscribed "$RAN_LOG" "$KPM_LOG"; then echo "private RIC: both xApps subscribed ($generation)"; return; fi
    sleep 1
  done
  fail "$STEP: MAC, RLC and KPM subscriptions not confirmed within 30 s"
}
private_ric_phase() {
  if [ ! -d /opt/ric ]; then echo 'SKIP private-RIC phase: /opt/ric is absent (Docker or no RIC build)'; return; fi
  fixed_agent /opt/netlabs5g/oai/BUILD_INFO || fail 'private-RIC phase requires gnb-e2-agent-robust in BUILD_INFO patches'
  grep -q '^patches=.*flexric-ric-e2-node-replace.patch' /opt/ric/BUILD_INFO || fail 'private RIC build lacks node-replace patch'
  local bin n end
  for bin in nearRT-RIC xapp_gtp_mac_rlc_pdcp_moni xapp_kpm_moni; do
    [ -x "/opt/ric/bin/$bin" ] || fail "private RIC build missing $bin"
  done
  [ -s /opt/ric/share/28_552_kpm_meas.txt ] || fail 'private RIC build missing KPM measurement list'
  D=/work/private-ric; mkdir -p "$D"
  printf '[NEAR-RIC]\nNEAR_RIC_IP = 127.0.0.1\n\n[XAPP]\nDB_DIR = %s/\n' "$D" > "$D/flexric.conf"
  GNB_LOG=/work/gnb-private-ric.log
  stdbuf -oL -eL ./nr-softmodem -O /work/gnb.conf --rfsim --rfsimulator.[0].serveraddr server \
    --gNBs.[0].min_rxtxtime 6 --e2_agent.near_ric_ip_addr 127.0.0.1 > "$GNB_LOG" 2>&1 &
  PID=$!; STEP='60 s before private RIC starts'
  wait_gnb 60
  start_private_ric 0
  start_private_xapps 0
  for n in 1 2 3 4 5; do
    STEP="rollout restart $n"
    stop_pids TERM 5 "$RIC_PID" "$RAN_PID" "$KPM_PID"
    RIC_PID=""; RAN_PID=""; KPM_PID=""
    wait_gnb "$((1 + RANDOM % 4))"
    start_private_ric "$n"
    start_private_xapps "$n"
  done
  STEP='150 s loopback SCTP blackhole'
  # Only this pod's loopback E2 traffic; E42, N2 and the sites are unaffected.
  BLACKHOLE=1
  iptables -w 2 -I OUTPUT -d 127.0.0.1 -p sctp --dport 36421 -j DROP || fail 'cannot install private-RIC blackhole (NET_ADMIN required)'
  wait_gnb 150
  restore_path || fail 'cannot restore private-RIC path'
  stop_pids INT 5 "$RAN_PID" "$KPM_PID"
  RAN_PID=""; KPM_PID=""
  start_private_xapps restored
  # Subscriptions, not indications: OAI's MAC/RLC/KPM models report nothing while no UE is attached, and this test
  # attaches none (the cloud harness's emulated agent invents stats, so it can check indications instead).
  STEP='subscriptions after blackhole and final xApp restart'
  end=$((SECONDS + 60))
  while ((SECONDS < end)); do
    private_alive
    kill -0 "$RAN_PID" 2>/dev/null || fail "$STEP: MAC/RLC xApp exited"
    kill -0 "$KPM_PID" 2>/dev/null || fail "$STEP: KPM xApp exited"
    if subscribed "$RAN_LOG" "$KPM_LOG"; then
      STEP='30 s with the restored subscriptions'
      wait_private 30
      echo 'RESULT PASS: private RIC: 5 restarts + blackhole'
      return
    fi
    sleep 1
  done
  fail 'MAC, RLC and KPM not all subscribed again within 60 s after the final xApp restart'
}

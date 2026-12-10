#!/usr/bin/env bash
# Shared cluster/Docker acceptance test. RF simulator only: no UE process or subscribers.
set -euo pipefail
# Includes package installation and cleanup; the Job's longer deadline also allows upload/collection.
if [ "${1:-}" != --timed ]; then
  exec timeout --signal=TERM --kill-after=10s 1180s bash "$0" --timed
fi
# shellcheck source=ran/oai/portable/test-helpers.sh
. "$(dirname "$(readlink -f "$0")")/test-helpers.sh"
PID=""; RIC_PID=""; RAN_PID=""; KPM_PID=""; BLACKHOLE=0; RIC_LOGS=()
trap test_cleanup EXIT
trap 'fail "container exceeded time budget or was interrupted"' TERM INT
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q zstd python3 libudev1 iproute2 iptables
mkdir -p /opt/netlabs5g/oai
BUNDLES=(/work/oai-gnb-portable-*.tar.zst)
[ "${#BUNDLES[@]}" = 1 ]
( cd /work && sha256sum -c SHA256SUMS )
tar --zstd -xf "${BUNDLES[0]}" -C /opt/netlabs5g/oai
grep -q 'E2_AGENT=ON' /opt/netlabs5g/oai/BUILD_INFO
[ -f /opt/netlabs5g/oai/lib/flexric/libkpm_sm.so ]
if ldd /opt/netlabs5g/oai/build/nr-softmodem /opt/netlabs5g/oai/lib/flexric/*.so | grep 'not found'; then exit 1; fi
INDEX=${TEST_INDEX:-0}
IP=$(ip -4 route get 10.10.0.241 | sed -n 's/.* src \([^ ]*\).*/\1/p' | head -1)
[ -n "$IP" ]
cat > /work/site.env <<EOF
SITE_NAME=distro-test-$INDEX
WG_CLIENT_IP=$IP
AMF_N2_IP=10.10.0.241
MCC=001
MNC=01
SST=1
SD=000001
TAC=1
GNB_ID=$((0xef0 + INDEX))
NR_CELLID=$(((0xef0 + INDEX) * 256 + 1))
PCI=$((900 + INDEX))
DL_MHZ=2164.85
RIC_IP=10.10.0.249
EOF
bash /repo/ran/site/render-gnb-conf.sh /work/site.env /work/gnb.conf
cd /opt/netlabs5g/oai/build
ulimit -c 0
# Line-buffered: FlexRIC's agent prints with stdio, which would otherwise sit in a 4 KB buffer until exit.
stdbuf -oL -eL ./nr-softmodem -O /work/gnb.conf --rfsim --rfsimulator.[0].serveraddr server \
  --gNBs.[0].min_rxtxtime 6 > /work/gnb.log 2>&1 &
PID=$!
for ((i=0; i<90; i++)); do
  kill -0 "$PID" 2>/dev/null || { echo 'FAIL: gNB exited before NG Setup'; exit 1; }
  grep -aq 'Received NGSetupResponse' /work/gnb.log && break
  sleep 2
done
grep -aq 'Received NGSetupResponse' /work/gnb.log || { echo 'FAIL: no NGSetupResponse within 180 s'; exit 1; }
# A full three minutes AFTER NG Setup, not including apt/startup time.
for ((i=0; i<90; i++)); do
  sleep 2
  kill -0 "$PID" 2>/dev/null || { echo 'FAIL: gNB exited during no-RIC soak'; exit 1; }
done
grep -aq 'Frame.Slot' /work/gnb.log || { echo 'FAIL: scheduler not running'; exit 1; }
grep -aq '10.10.0.249' /work/gnb.log || { echo 'FAIL: E2 agent not pointed at the unreachable RIC'; exit 1; }
# Stop first so every buffered line is in the log, then check the agent kept retrying and nothing aborted.
stop_gnb
check_no_ric /opt/netlabs5g/oai/BUILD_INFO /work/gnb.log
echo 'RESULT PASS: NG Setup, scheduler, >=180 s alive with unreachable RIC, no UEs'
private_ric_phase

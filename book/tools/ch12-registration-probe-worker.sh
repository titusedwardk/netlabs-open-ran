#!/bin/sh
# Runs inside the single UERANSIM container. Only stage names go to stdout.
set -eu

state=/run/probe
cd "$state"
export PATH="$PATH:/ueransim/build:/opt/ueransim:/opt/ueransim/build"
gnb=
ue=

cleanup() {
    for pid in "$ue" "$gnb"; do
        if [ -n "$pid" ]; then kill "$pid" 2>/dev/null || :; fi
    done
    for pid in "$ue" "$gnb"; do
        if [ -n "$pid" ]; then
            wait "$pid" 2>/dev/null || :
        fi
    done
    gnb=
    ue=
}
trap 'cleanup; exit 143' TERM INT
trap cleanup EXIT

wait_for() {
    pattern=$1 log=$2 process=$3 until_time=$4
    while [ "$(date +%s)" -lt "$until_time" ]; do
        if grep -Fq "$pattern" "$log" 2>/dev/null; then return 0; fi
        if ! kill -0 "$process" 2>/dev/null; then break; fi
        sleep 1
    done
    return 1
}

exercise() {
    stage=ng_setup
    timeout -k 1 43 nr-gnb -c gnb.yaml > gnb.log 2>&1 &
    gnb=$!
    wait_for 'NG Setup procedure is successful' gnb.log "$gnb" "$((start + 10))" || return 1
    stage=registration
    timeout -k 1 33 nr-ue -c /inputs/ue.yaml > ue.log 2>&1 &
    ue=$!
    wait_for 'Initial Registration is successful' ue.log "$ue" "$((start + 22))" || return 1
    stage=pdu_session
    wait_for 'PDU Session establishment is successful' ue.log "$ue" "$((start + 29))" || return 1
    wait_for 'TUN interface[uesimtun0,' ue.log "$ue" "$((start + 29))" || return 1
    stage=traffic
    # -I binds ICMP to the UE tunnel. -W bounds the wait for a reply.
    timeout 5 ping -n -I uesimtun0 -c 3 -W 1 "$PROBE_TARGET" > ping.log 2>&1 || return 1
    # Require every echo reply, including on ping builds that return 0 on partial delivery.
    grep -Eq '3 packets transmitted, 3 (packets )?received' ping.log
}

deregister() {
    if [ -z "$ue" ] || ! kill -0 "$ue" 2>/dev/null; then return 1; fi
    timeout 2 nr-cli "$PROBE_SUPI" --exec 'deregister normal' > deregister.log 2>&1 &&
        wait_for 'De-registration is successful' ue.log "$ue" "$((start + 40))"
}

umask 077
for tool in nr-gnb nr-ue nr-cli timeout ping ip; do
    if ! command -v "$tool" >/dev/null; then printf 'STOP: missing probe tool %s\n' "$tool"; exit 2; fi
done
if [ ! -c /dev/net/tun ]; then printf '%s\n' 'STOP: no TUN device'; exit 2; fi
sed "s/__POD_IP__/$POD_IP/g" /inputs/gnb-template.yaml > gnb.yaml

while :; do
    start=$(date +%s)
    phase=$((start % PROBE_PERIOD_SECONDS))
    slot=$((start - phase))
    if [ "$phase" -gt 2 ] || [ "$(cat last-slot 2>/dev/null || :)" = "$slot" ]; then
        sleep "$((PROBE_PERIOD_SECONDS - phase))"
        continue
    fi
    # Start with new log evidence, including after a rapid worker restart.
    : > gnb.log
    : > ue.log
    # A container restart in this pod cannot run the same slot twice.
    printf '%s\n' "$slot" > last-slot
    success=0
    if exercise; then success=1; fi
    if [ -n "$ue" ]; then
        if deregister; then
            printf '%s\n' 'Probe de-registration acknowledged'
        elif [ "$success" -eq 1 ]; then
            stage=registration
            success=0
            printf '%s\n' 'Probe cleanup: de-registration was not acknowledged'
        fi
    fi
    cleanup
    end=$(date +%s)
    last_success=0
    if [ -s result ]; then read -r old_success old_stage old_duration last_success < result; fi
    if [ "$success" -eq 1 ]; then
        stage=ok
        last_success=$end
    fi
    printf '%s %s %s %s\n' "$success" "$stage" "$((end - start))" "$last_success" > result.tmp
    chmod 0644 result.tmp
    mv result.tmp result
    printf 'Probe result: success=%s stage=%s duration_seconds=%s\n' "$success" "$stage" "$((end - start))"
    if [ "${PROBE_ONCE:-0}" = 1 ]; then exit "$((1 - success))"; fi
done

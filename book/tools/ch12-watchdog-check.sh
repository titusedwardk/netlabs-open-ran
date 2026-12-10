#!/usr/bin/env bash
# Exercise the kit's real decision functions with a file, clock and process stub.
set -euo pipefail
KIT=$(cd "$(dirname "$0")/../.." && pwd)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

# Extract only definitions, stopping before the launcher starts any process.
sed -n '/^scan_log() /,/^FLOOD_BPS=/{ /^FLOOD_BPS=/d; p; }' \
  "$KIT/ran/scripts/5g-up.sh" > "$WORK/functions.sh"
source "$WORK/functions.sh"

pgrep() { [[ "$*" == '-x nr-softmodem' ]]; }
date() { [[ "$*" == +%s ]] && printf '%s\n' "$CLOCK"; }

reset_case() {
  LOG="$WORK/gnb.log"
  : > "$LOG"
  LOG_OFF=0
  CLOCK=100
  LAST_ADV=$CLOCK
  NG=up
  NG_SINCE=$CLOCK
  FLOOD_BPS=102400
  FLOOD_N=0
  FLOOD_FAST=0
}

expect_failure() {
  if gnb_ok || [[ "$WHY" != "$1"* ]]; then
    printf 'FAIL: expected %s\n' "$1" >&2
    exit 1
  fi
  printf 'PASS: %s\n' "$1"
}

reset_case
CLOCK=114
gnb_ok || exit 1
CLOCK=115
expect_failure 'hung (no scheduler output for 15 s)'

reset_case
# Sparse extension exercises stat's size delta with negligible disk writes.
for tick in 1 2; do
  CLOCK=$((100 + tick * 5))
  truncate -s "$((tick * 11000000))" "$LOG"
  printf 'Frame.Slot%0199990d\n' 0 >> "$LOG"
  if ((tick == 1)); then
    gnb_ok || exit 1
  else
    expect_failure 'log flood (> 2 MB/s for 10 s)'
  fi
done

reset_case
for tick in $(seq 1 12); do
  CLOCK=$((100 + tick * 5))
  truncate -s "$((tick * 600000))" "$LOG"
  printf 'Frame.Slot%0199990d\n' 0 >> "$LOG"
  if ((tick < 12)); then
    gnb_ok || exit 1
  else
    expect_failure 'log flood (> 100 KB/s for 60 s)'
  fi
done

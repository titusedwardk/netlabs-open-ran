#!/usr/bin/env bash
# 5g-down — stop the cell started by 5g-up: the watchdog first (so it can't restart
# the gNB), then the gNB and the captures. Safe to run from any terminal.
UP='^(/usr/bin/|/bin/)?bash [^ ]*(oai-config/5g-up\.sh|bin/5g-up|scripts/5g-up\.sh)( |$)'   # a running 5g-up script (not an editor or a shell that merely mentions it)
[ "$(id -u)" = 0 ] && sudo() { "$@"; }   # as root (e.g. from netlabs5g-site) sudo is not needed, maybe not installed
say() { printf '\033[1;32m[5g-down]\033[0m %s\n' "$*"; }

# a site with autostart runs 5g-up as the netlabs5g-gnb service
if systemctl is-active -q netlabs5g-gnb 2>/dev/null; then
  say "stopping the netlabs5g-gnb service (it starts again at the next boot; to stop that: sudo netlabs5g-site autostart off)"
  sudo systemctl stop netlabs5g-gnb
fi

if pgrep -f "$UP" >/dev/null; then
  say "stopping the 5g-up watchdog"
  pkill -INT -f "$UP"
  for i in $(seq 1 10); do pgrep -f "$UP" >/dev/null || break; sleep 1; done
  pkill -TERM -f "$UP" 2>/dev/null
fi

if pgrep -x nr-softmodem >/dev/null; then
  say "stopping the gNB"
  sudo pkill -INT -x nr-softmodem
  for i in $(seq 1 8); do pgrep -x nr-softmodem >/dev/null || break; sleep 1; done
  pgrep -x nr-softmodem >/dev/null && sudo pkill -KILL -x nr-softmodem
fi
pgrep -x dumpcap >/dev/null && { say "stopping captures"; sudo pkill -INT -x dumpcap; }
sleep 1
if pgrep -x nr-softmodem >/dev/null || pgrep -f "$UP" >/dev/null; then
  say "something is still running:"; pgrep -af "nr-softmodem|5g-up"
else
  say "network stopped (logs and pcaps are in the latest ~/captures/run_* folder)"
fi

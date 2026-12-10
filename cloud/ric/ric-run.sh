#!/bin/bash
# Container "ric" of pod nearrt-ric: the FlexRIC near-RT RIC from the build in /opt/ric (hostPath, read-only).
# NEAR_RIC_IP 0.0.0.0: FlexRIC binds BOTH the E2 port (36421) and the E42 port (36422) to that one address, and the xApps in
# this pod reach E42 on 127.0.0.1 (xapp-loop.sh). The E42 port is never published; the Service exposes 36421 only.
set -u
B=/opt/ric RUN=/run/ric
mkdir -p "$RUN"
rm -f "$RUN/ric.log"                     # new inode: the exporter notices a RIC restart and forgets the old node list
date +%s%N > "$RUN/ric.start"
set -o pipefail
echo "[ric-run] starting $(head -1 "$B/BUILD_INFO") on 0.0.0.0"
# stdbuf: the RIC's printf is block-buffered into a pipe; the exporter follows this log line by line
stdbuf -oL -eL "$B/bin/nearRT-RIC" -c /etc/flexric/flexric.conf -p "$B/lib/flexric/" -a 0.0.0.0 2>&1 | tee "$RUN/ric.log"
rc=${PIPESTATUS[0]}
echo "[ric-run] nearRT-RIC exited with status $rc; Kubernetes restarts the container and the cells register again within seconds"
exit "$rc"

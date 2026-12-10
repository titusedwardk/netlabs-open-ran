#!/usr/bin/env bash
# Shared transport for laptop-driven Jobs. Always use the hub; never local compute.
HUB=${NETLABS5G_HUB:-control-plane}
# On the campus server (PLACEMENT=campus) or with NETLABS5G_HUB=local, kubectl runs locally; otherwise via the hub.
if [ "$HUB" = local ] || [ "${PLACEMENT:-}" = campus ]; then k() { kubectl "$@"; }
else k() { ssh -o BatchMode=yes "$HUB" "$(printf "%q " kubectl "$@")"; }; fi
cluster_start() {
  k create -f -
  POD=""
  for ((i=0; i<60; i++)); do
    POD=$(k -n default get pods -l "job-name=$JOB" -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || true)
    [ -z "$POD" ] || break
    sleep 2
  done
  [ -n "$POD" ] || { echo "no pod created for $JOB" >&2; return 1; }
  k -n default wait --for=condition=Ready "pod/$POD" --timeout=300s
}
cluster_wait() {
  local deadline=$((SECONDS + $1)) result phase
  while ((SECONDS < deadline)); do
    result=$(k -n default exec "$POD" -- cat /work/result 2>/dev/null || true)
    if [[ $result =~ ^[0-9]+$ ]]; then
      k -n default exec "$POD" -- cat /work/run.log
      [ "$result" = 0 ]; return
    fi
    phase=$(k -n default get pod "$POD" -o jsonpath='{.status.phase}')
    case "$phase" in Failed|Succeeded) k -n default logs "$POD"; return 1 ;; esac
    sleep 10
  done
  echo "timed out waiting for $JOB" >&2; return 1
}
cluster_cleanup() {
  if [ -n "${POD:-}" ]; then
    k -n default exec "$POD" -- cat /work/run.log > "$LOG" 2>/dev/null || true
  fi
  [ -z "${JOB:-}" ] || k -n default delete job "$JOB" --ignore-not-found --wait=false >/dev/null || true
}

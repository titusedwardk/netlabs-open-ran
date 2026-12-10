#!/usr/bin/env bash
# Enable the Open5GS Prometheus metrics (AMF, SMF, UPF, PCF) that the Grafana core panels use.
#
#   cloud/monitoring/open5gs-metrics/enable-metrics.sh              prepare: backup + patch ConfigMaps + Services (no restart)
#   cloud/monitoring/open5gs-metrics/enable-metrics.sh --restart    ... then restart UPF -> SMF -> PCF -> AMF (maintenance window!)
#   ... --dry-run                                                   show the config change only (nothing is modified)
#   ... --with-ims-upf                                              also the ims UPF (restarts pod ims-core: drops ALL IMS
#                                                                   registrations; phones re-register, the Xiaomi needs an airplane toggle)
# After an AMF restart every gNB must be restarted (5g-down; 5g-up at each site); phones then re-register.
# ConfigMaps are PATCHED (labels/Helm ownership kept, fault O6); backups: control-plane ~/backups/metrics-<UTC>/.
# To keep a future `helm upgrade` consistent, also set <nf>.metrics.enabled: true in ~/5gSA-values.yaml and add the same
# metrics block to the SMF customOpen5gsConfig (never upgrade without porting the live state).
set -euo pipefail
HUB=${NETLABS5G_HUB:-control-plane}; RESTART=0; IMSUPF=0; DRY=0
for a in "$@"; do case "$a" in --restart) RESTART=1 ;; --with-ims-upf) IMSUPF=1 ;; --dry-run) DRY=1 ;; *) echo "unknown option $a"; exit 2 ;; esac; done
if command -v kubectl >/dev/null && kubectl version --request-timeout=3s >/dev/null 2>&1; then k() { kubectl "$@"; }; remote() { bash -c "$*"; }
else k() { ssh "$HUB" "$(printf "%q " kubectl "$@")"; }; remote() { ssh "$HUB" "$*"; }; fi
say() { printf '\033[1;32m[metrics]\033[0m %s\n' "$*"; }
TS=$(date -u +%Y%m%dT%H%M%SZ); [ $DRY = 1 ] || remote "mkdir -p ~/backups/metrics-$TS"

patch_cm() {  # patch_cm NAMESPACE CONFIGMAP KEY SECTION
  local ns=$1 cm=$2 key=$3 sec=$4 cur new
  [ $DRY = 1 ] || remote "kubectl -n $ns get cm $cm -o yaml > ~/backups/metrics-$TS/$ns-$cm.yaml"
  cur=$(k -n "$ns" get cm "$cm" -o json)
  new=$(python3 -c '
import json, sys, re
cm = json.loads(sys.stdin.read()); key, sec = sys.argv[1], sys.argv[2]
y = cm["data"][key]
blk = y.split("\n" + sec + ":\n", 1)
if len(blk) != 2 and not y.startswith(sec + ":\n"): sys.exit(f"section {sec}: not found in {key}")
body = blk[1] if len(blk) == 2 else y[len(sec) + 2:]
end = re.search(r"^\S", body, re.M); section = body[:end.start()] if end else body
if re.search(r"^  metrics:", section, re.M): print(""); sys.exit(0)            # already enabled
add = "  metrics:\n    server:\n    - dev: eth0\n      port: 9090\n"
y = y.replace("\n" + sec + ":\n", "\n" + sec + ":\n" + add, 1) if len(blk) == 2 else sec + ":\n" + add + y[len(sec) + 2:]
print(json.dumps({"data": {key: y}}))' "$key" "$sec" <<<"$cur")
  if [ -z "$new" ]; then say "$ns/$cm: metrics already configured"; return; fi
  if [ $DRY = 1 ]; then
    say "$ns/$cm (dry run):"; diff <(python3 -c 'import json,sys; print(json.load(sys.stdin)["data"][sys.argv[1]])' "$key" <<<"$cur") \
         <(python3 -c 'import json,sys; print(json.load(sys.stdin)["data"][sys.argv[1]])' "$key" <<<"$new") | sed 's/^/    /' || true
    # validate the real patch server-side (nothing is changed); the patch goes over stdin, never through ssh word-splitting
    k -n "$ns" patch cm "$cm" --type merge --dry-run=server --patch-file=/dev/stdin <<<"$new" >/dev/null && say "    patch validated by the API server (dry run)"; return
  fi
  k -n "$ns" patch cm "$cm" --type merge --patch-file=/dev/stdin <<<"$new" >/dev/null && say "$ns/$cm: metrics block added (backup ~/backups/metrics-$TS/)"
}

svc() {  # svc NAMESPACE NAME SELECTOR-JSON  (Helm-adoptable labels so a later chart upgrade with metrics.enabled takes it over)
  printf '%s' "{\"apiVersion\":\"v1\",\"kind\":\"Service\",\"metadata\":{\"name\":\"$2\",\"namespace\":\"$1\",
   \"labels\":{\"app.kubernetes.io/managed-by\":\"Helm\",\"netlabs5g/monitoring\":\"true\"},
   \"annotations\":{\"meta.helm.sh/release-name\":\"open5gs\",\"meta.helm.sh/release-namespace\":\"open5gs\",\"prometheus.io/path\":\"/metrics\"}},
   \"spec\":{\"selector\":$3,\"ports\":[{\"name\":\"metrics\",\"port\":9090,\"targetPort\":9090}]}}" | k apply $([ $DRY = 1 ] && echo --dry-run=server) -f - >/dev/null && say "service $1/$2$([ $DRY = 1 ] && echo ' (dry run, valid)')"
}

for nf in amf smf upf pcf; do
  patch_cm open5gs "open5gs-$nf" "$nf.yaml" "$nf"
  svc open5gs "open5gs-$nf-metrics" "{\"app.kubernetes.io/instance\":\"open5gs\",\"app.kubernetes.io/name\":\"$nf\"}"
done
if [ $IMSUPF = 1 ]; then
  patch_cm ims ims-upf upf.yaml upf
  svc ims ims-upf-metrics '{"app.kubernetes.io/name":"ims-core"}'
fi

[ $DRY = 1 ] && { say "dry run only: nothing changed"; exit 0; }
if [ $RESTART = 0 ]; then
  say "prepared. The functions read the new config only after a restart:  $0 --restart   (in a maintenance window)"; exit 0
fi
say "restarting (order: UPF -> SMF -> PCF -> AMF)"
[ $IMSUPF = 1 ] && { k -n ims rollout restart deploy/ims-core >/dev/null; k -n ims rollout status deploy/ims-core --timeout=180s; }
for nf in upf smf pcf amf; do
  k -n open5gs rollout restart "deploy/open5gs-$nf" >/dev/null; k -n open5gs rollout status "deploy/open5gs-$nf" --timeout=180s
done
say "done. NOW restart every gNB (5g-down; 5g-up at each site). Check: Grafana -> netLabs!UG-5G -> Network overview (Active cells, UEs)."

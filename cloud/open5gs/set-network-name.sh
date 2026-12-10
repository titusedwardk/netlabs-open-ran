#!/usr/bin/env bash
# Set the network name the AMF sends to phones (NAS Configuration Update Command: full and short network name).
#
#   cloud/open5gs/set-network-name.sh --dry-run                    show the change, validate it server-side (nothing changes)
#   cloud/open5gs/set-network-name.sh --restart                    patch + restart the AMF (then restart every gNB: 5g-down; 5g-up)
#   FULL="netLabs!UG-5G" SHORT="netLabs!UG" cloud/open5gs/set-network-name.sh ...      (these are the defaults)
#
# Phones may still show the SIM's service-provider name (EF.SPN) instead; set that with sim/program-test-plmn.py (SPN=...).
# ConfigMap open5gs-amf is PATCHED (labels/Helm ownership kept); backup in control-plane ~/backups/network-name-<UTC>/.
# Keep ~/5gSA-values.yaml in step (amf network_name) before any future helm upgrade.
set -euo pipefail
FULL=${FULL:-netLabs!UG-5G}; SHORT=${SHORT:-netLabs!UG}; HUB=${NETLABS5G_HUB:-control-plane}; RESTART=0; DRY=0
for a in "$@"; do case "$a" in --restart) RESTART=1 ;; --dry-run) DRY=1 ;; *) echo "unknown option $a"; exit 2 ;; esac; done
if command -v kubectl >/dev/null && kubectl version --request-timeout=3s >/dev/null 2>&1; then k() { kubectl "$@"; }; remote() { bash -c "$*"; }
else k() { ssh "$HUB" "$(printf "%q " kubectl "$@")"; }; remote() { ssh "$HUB" "$*"; }; fi
say() { printf '\033[1;32m[network-name]\033[0m %s\n' "$*"; }

cur=$(k -n open5gs get cm open5gs-amf -o json)
new=$(FULL="$FULL" SHORT="$SHORT" python3 -c '
import json, os, re, sys
cm = json.loads(sys.stdin.read()); y = cm["data"]["amf.yaml"]
q = lambda s: json.dumps(s)          # JSON string = valid, quoted YAML scalar (the "!" is safe)
block = "  network_name:\n    full: %s\n    short: %s\n" % (q(os.environ["FULL"]), q(os.environ["SHORT"]))
if re.search(r"(?m)^  network_name:\n", y):
    y2 = re.sub(r"(?m)^  network_name:\n(?:    .*\n)+", block, y, count=1)
else:
    y2 = y.replace("\namf:\n", "\namf:\n" + block, 1)
if y2 == y: print(""); sys.exit(0)
print(json.dumps({"data": {"amf.yaml": y2}}))' <<<"$cur")
[ -n "$new" ] || { say "already set to $FULL / $SHORT"; exit 0; }

say "change in open5gs/open5gs-amf:"
diff <(python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["amf.yaml"])' <<<"$cur") \
     <(python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["amf.yaml"])' <<<"$new") | sed 's/^/    /' || true
if [ $DRY = 1 ]; then
  k -n open5gs patch cm open5gs-amf --type merge --dry-run=server --patch-file=/dev/stdin <<<"$new" >/dev/null && say "patch validated by the API server (dry run): nothing changed"
  exit 0
fi
TS=$(date -u +%Y%m%dT%H%M%SZ); remote "mkdir -p ~/backups/network-name-$TS && kubectl -n open5gs get cm open5gs-amf -o yaml > ~/backups/network-name-$TS/open5gs-amf.yaml"
k -n open5gs patch cm open5gs-amf --type merge --patch-file=/dev/stdin <<<"$new" >/dev/null && say "patched (backup ~/backups/network-name-$TS/)"
if [ $RESTART = 1 ]; then
  k -n open5gs rollout restart deploy/open5gs-amf >/dev/null; k -n open5gs rollout status deploy/open5gs-amf --timeout=180s
  say "AMF restarted with network name \"$FULL\" / \"$SHORT\". NOW restart every gNB (5g-down; 5g-up at each site)."
else
  say "the AMF reads it at its next restart:  $0 --restart"
fi

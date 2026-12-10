#!/usr/bin/env bash
# Deploy / update the netLabs!UG-5G monitoring and ops stack in namespace `monitoring`. Idempotent; safe to re-run.
#   cloud/monitoring/deploy.sh          from the admin laptop (kubectl through `ssh control-plane`) or on a node with kubectl
# Creates (once) the login secrets and stores the generated passwords in secrets/monitoring.env (git-ignored, mode 600).
# Result: Grafana http://10.10.0.244:3000  ·  Ops http://10.10.0.245  ·  Loki push 10.10.0.246:3100 (sites' logs)
# (all reachable through the WireGuard tunnel). Also: Prometheus rules + alerts (../rules), Alertmanager -> Ops -> SMS,
# Loki + Alloy (logs), the UPF path prober. Grafana is restarted when its datasources change (about 30 s).
set -euo pipefail
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd); REPO=$(cd "$HERE/../.." && pwd)
if [ "${PLACEMENT:-cloud}" = distributed ]; then
  exec python3 "$HERE/distributed/deploy.py" "$@"
fi
HUB=${NETLABS5G_HUB:-control-plane}
if command -v kubectl >/dev/null && kubectl version --request-timeout=3s >/dev/null 2>&1; then k() { kubectl "$@"; }
else k() { ssh "$HUB" "$(printf "%q " kubectl "$@")"; }; fi
. "$REPO/cloud/k8s-base/deploy-common.sh"

say() { printf '\033[1;32m[monitoring]\033[0m %s\n' "$*"; }

# ConfigMap manifest from files (no local kubectl needed): cm NAME file...
cm() { python3 - "$@" <<'PY'
import json, os, sys
name, files = sys.argv[1], sys.argv[2:]
print(json.dumps({"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": name, "namespace": "monitoring"},
                  "data": {os.path.basename(f): open(f).read() for f in files}}))
PY
}

say "dashboards"; python3 "$HERE/dashboards/gen_dashboards.py" >/dev/null
k get ns monitoring >/dev/null 2>&1 || k create namespace monitoring

SEC=${MONITORING_CREDENTIALS:-$REPO/secrets/monitoring.env};
if [ "${PLACEMENT:-cloud}" = campus ]; then SEC=${MONITORING_CREDENTIALS:-${XDG_CONFIG_HOME:-$HOME/.config}/netlabs5g/campus-monitoring.env}; fi
mkdir -p "$(dirname "$SEC")"; touch "$SEC"; chmod 600 "$SEC"
# one-time migration of the legacy "legacy5g" object names (30 Sep 2026): keep the Ops login, then remove the old objects
if k -n monitoring get secret legacy5g-ops-auth >/dev/null 2>&1; then
  if ! k -n monitoring get secret netlabs5g-ops-auth >/dev/null 2>&1; then
    k -n monitoring get secret legacy5g-ops-auth -o json | python3 -c 'import json,sys; s=json.load(sys.stdin); print(json.dumps({"apiVersion":"v1","kind":"Secret","metadata":{"name":"netlabs5g-ops-auth","namespace":"monitoring"},"data":s["data"]}))' | k apply -f - >/dev/null
  fi
  k -n monitoring delete deploy/legacy5g-ops deploy/legacy5g-hub-exporter svc/legacy5g-ops svc/legacy5g-ops-web svc/legacy5g-hub-exporter \
     cm/legacy5g-ops-app cm/legacy5g-hub-exporter cm/legacy5g-sites secret/legacy5g-ops-auth pvc/legacy5g-ops-deps --ignore-not-found >/dev/null
  k delete clusterrole legacy5g-prometheus legacy5g-kube-state-metrics --ignore-not-found >/dev/null
  k delete clusterrolebinding legacy5g-prometheus legacy5g-kube-state-metrics --ignore-not-found >/dev/null
  sed -i "s/^legacy5g_ops_auth_/netlabs5g_ops_auth_/" "$SEC"
  say "  legacy legacy5g-* objects replaced by netlabs5g-*"
fi

say "login secrets"
if ! k -n monitoring get secret netlabs5g-alert-token >/dev/null 2>&1; then   # Alertmanager -> Ops webhook (not a login)
  tok=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))")
  printf '{"apiVersion":"v1","kind":"Secret","metadata":{"name":"netlabs5g-alert-token","namespace":"monitoring"},"stringData":{"token":"%s"}}' "$tok" | k apply -f - >/dev/null
  say "  created netlabs5g-alert-token"
fi
for s in grafana-admin netlabs5g-ops-auth; do
  if ! k -n monitoring get secret "$s" >/dev/null 2>&1; then
    pw=$(python3 -c "import secrets; print(secrets.token_urlsafe(18))")
    printf '{"apiVersion":"v1","kind":"Secret","metadata":{"name":"%s","namespace":"monitoring"},"stringData":{"user":"admin","password":"%s"}}' "$s" "$pw" | k apply -f - >/dev/null
    sed -i "/^${s//-/_}_/d" "$SEC"; printf '%s_user=admin\n%s_password=%s\n' "${s//-/_}" "${s//-/_}" "$pw" >> "$SEC"
    say "  created $s (password saved in secrets/monitoring.env)"
  fi
done

say "config maps"
# replace, not apply: apply keeps a last-applied copy in an annotation, and the dashboards outgrew its 256 KB limit
dash=$(mktemp); cm grafana-dashboards "$HERE"/dashboards/*.json > "$dash"
k replace -f - < "$dash" >/dev/null 2>&1 || k create -f - < "$dash" >/dev/null; rm -f "$dash"
cm netlabs5g-hub-exporter "$HERE/hub-exporter/hub_exporter.py" "$REPO/ran/site/netprobe.py" | k apply -f - >/dev/null
cm netlabs5g-path-prober "$HERE/path-prober/path_prober.py" "$REPO/ran/site/netprobe.py" | k apply -f - >/dev/null
RULES=$(mktemp -d)
trap 'rm -rf "$RULES"' EXIT
python3 "$HERE/rules/render-alerts.py" > "$RULES/alerts.yml"
cm prometheus-rules "$HERE/rules/recording.yml" "$RULES/alerts.yml" "$HERE/rules/campus_host.yml" | k apply -f - >/dev/null
graf_before=$(k -n monitoring get cm grafana-provisioning -o jsonpath='{.metadata.resourceVersion}' 2>/dev/null || true)
cm netlabs5g-ops-app "$HERE/ops/app.py" | k apply -f - >/dev/null
python3 "$HERE/sync-sites.py" | k apply -f - >/dev/null

say "manifests"
loc=${PLACEMENT:-cloud}
[ -n "$(k get nodes -l "netlabs5g.io/location=$loc" -o name)" ] || { echo "no node is labelled netlabs5g.io/location=$loc; first run: ssh control-plane kubectl label node control-plane worker netlabs5g.io/location=cloud" >&2; exit 1; }
for f in "$HERE"/manifests/*.yaml; do python3 "$REPO/cloud/k8s-base/placement.py" "$f" | k apply -f - | sed 's/^/  /'; done

say "reload code and config"
k -n monitoring rollout restart deploy/netlabs5g-hub-exporter deploy/netlabs5g-ops deploy/netlabs5g-path-prober deploy/alertmanager deploy/alloy >/dev/null
if [ "$(k -n monitoring get cm grafana-provisioning -o jsonpath='{.metadata.resourceVersion}')" != "$graf_before" ]; then
  say "  Grafana datasources changed: restarting Grafana"; k -n monitoring rollout restart deploy/grafana >/dev/null
fi
# Prometheus: a ConfigMap update reaches the pod's file only after the kubelet syncs it (up to ~2 min); reloading
# earlier re-reads the OLD file. Wait for the file to match, reload, then confirm the running config is the new one.
want=$( { k -n monitoring get cm prometheus-config -o json; k -n monitoring get cm prometheus-rules -o json; } | python3 -c '
import json, sys, hashlib
docs = json.loads("[" + sys.stdin.read().replace("}\n{", "},{") + "]")
print(hashlib.sha256((docs[0]["data"]["prometheus.yml"] + docs[1]["data"]["recording.yml"] + docs[1]["data"]["alerts.yml"] + docs[1]["data"]["campus_host.yml"]).encode()).hexdigest())')
have=""
for i in $(seq 1 36); do
  have=$(k -n monitoring exec deploy/prometheus -- sh -c 'cat /etc/prometheus/config/prometheus.yml /etc/prometheus/rules/recording.yml /etc/prometheus/rules/alerts.yml /etc/prometheus/rules/campus_host.yml' 2>/dev/null \
         | python3 -c 'import sys,hashlib; print(hashlib.sha256(sys.stdin.read().encode()).hexdigest())')
  [ "$have" = "$want" ] && break; sleep 5
done
[ "$have" = "$want" ] || say "  WARNING: Prometheus config/rules not updated in the pod after 3 min (a new rules mount needs a pod restart: k -n monitoring rollout restart deploy/prometheus)"
k -n monitoring exec deploy/prometheus -- wget -q -O- --post-data= http://localhost:9090/-/reload >/dev/null 2>&1 || true
k -n monitoring exec deploy/prometheus -- wget -q -O- http://localhost:9090/api/v1/status/runtimeinfo | python3 -c 'import json,sys; d=json.load(sys.stdin)["data"]; print("  prometheus config reload:", "OK" if d.get("reloadConfigSuccess") else "FAILED", "(last", d.get("lastConfigTime"), ")")'
k -n monitoring exec deploy/prometheus -- wget -q -O- http://localhost:9090/api/v1/rules | python3 -c 'import json,sys; g=json.load(sys.stdin)["data"]["groups"]; print("  rule groups:", len(g), "| rules:", sum(len(x["rules"]) for x in g), "| unhealthy:", sum(1 for x in g for r in x["rules"] if r.get("health") not in ("ok", "unknown")))' 2>/dev/null || true
for d in prometheus grafana kube-state-metrics netlabs5g-hub-exporter netlabs5g-ops netlabs5g-path-prober alertmanager loki alloy; do k -n monitoring rollout status deploy/$d --timeout=300s | sed 's/^/  /'; done
# lab screen: a kiosk playlist of the main dashboards (stored in Grafana's database; created once)
python3 - "$SEC" <<'PY' || true
import base64, json, sys, urllib.request
sec = dict(l.strip().split("=", 1) for l in open(sys.argv[1]) if "=" in l)
auth = "Basic " + base64.b64encode(f"admin:{sec['grafana_admin_password']}".encode()).decode()
import os
G = "http://10.201.0.244:3000" if os.environ.get("PLACEMENT") == "campus" else "http://10.10.0.244:3000"
def call(method, path, body=None):
    req = urllib.request.Request(G + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": auth, "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=20))
name = "netLabs!UG-5G lab screen"
have = [p for p in call("GET", "/api/playlists") if p.get("name") == name]
if not have:
    have = [call("POST", "/api/playlists", {"name": name, "interval": "1m", "items": [
        {"type": "dashboard_by_uid", "value": u} for u in ("netlabs5g-overview", "netlabs5g-latency", "netlabs5g-alerts", "netlabs5g-sites")]})]
print(f"  lab screen (kiosk): {G}/playlists/play/{have[0]['uid']}?kiosk=true")
PY
say "Grafana  http://10.10.0.244:3000   (user admin; password: grep grafana_admin secrets/monitoring.env)"
say "Ops      http://10.10.0.245        (user admin; password: grep netlabs5g_ops_auth secrets/monitoring.env)"
say "Alerts   set the SMS recipients on Ops -> Messages -> Alert SMS (then 'Save and send a test alert')"

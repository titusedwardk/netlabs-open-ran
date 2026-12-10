#!/usr/bin/env bash
# Save selected live Kubernetes resources in a new, private directory.
set -euo pipefail
if [[ ${1:-} == --help ]]; then
  printf 'Usage: %s NEW_DIRECTORY\nSet KUBE_CONTEXT to the reviewed cluster context.\n' "$0"
  exit 0
fi
destination=${1:?usage: scripts/snapshot-live.sh NEW_DIRECTORY}
context=${KUBE_CONTEXT:?set KUBE_CONTEXT to the reviewed lab context}
umask 077
mkdir -m 700 -- "$destination"
k() { kubectl --context "$context" --request-timeout=30s "$@"; }

# These snapshots can expose operational details. Keep them private.
# Exclude Secrets, ConfigMaps, environment values, and last-applied annotations.
for namespace in open5gs ims; do
  k -n "$namespace" get deployments,statefulsets,daemonsets,services,persistentvolumeclaims -o json |
    python3 -c '
import json
import sys

snapshot = json.load(sys.stdin)
for item in snapshot["items"]:
    metadata = item["metadata"]
    item["metadata"] = {key: metadata[key] for key in ("name", "namespace") if key in metadata}
    spec = item.get("spec", {})
    preserved = ("replicas", "selector", "type", "ports", "storageClassName", "accessModes", "resources")
    item["spec"] = {key: spec[key] for key in preserved if key in spec}
    item.pop("status", None)
json.dump(snapshot, sys.stdout, indent=2)
print()
' > "$destination/$namespace.json"
done
printf 'Saved private object inventory in %s\n' "$destination"

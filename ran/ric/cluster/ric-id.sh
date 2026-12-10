#!/usr/bin/env bash
# Identity of one cloud RIC build: <flexric-commit>-<12 hex of the patch set and build script>.
# Sourced by build-in-cluster.sh (laptop), build-in-container.sh (inside the Job) and cloud/ric/deploy.sh, so the
# directory the Job installs to (/var/lib/netlabs5g-ric/<id>) and the one the Deployment mounts cannot disagree.
FLEXRIC_COMMIT=6a595d8b243601b7148f60b5cb2cec47658e58c5      # the submodule OAI c1462838 pins (gNB E2 agent side)
# ric_id REPO_ROOT -> prints the id
ric_id() {
  local repo=$1 hash
  hash=$(cat "$repo/ran/oai/patches/xapp_kpm_moni-snssai-filter.patch" "$repo/ran/ric/patches/flexric-netlabs-ric.patch" \
             "$repo/ran/ric/patches/flexric-ric-e2-node-replace.patch" \
             "$repo/ran/ric/cluster/build-in-container.sh" | sha256sum | cut -c1-12)
  printf '%s-%s\n' "$FLEXRIC_COMMIT" "$hash"
}

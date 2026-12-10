#!/usr/bin/env bash
# Update a site's netlabs-ug-5g checkout from this laptop, over the tunnel.
#   core/site-sync.sh <ssh-host>          e.g. core/site-sync.sh site-b   (needs 'netlabs5g-site admin-ssh' done on the site)
# Sites cannot 'git pull' over SSH: their GitHub login sits in the desktop keyring, which is locked in an SSH session.
# This pushes this laptop's main to the site as refs/remotes/laptop/main and fast-forwards the site's main to it.
# Local changes on the site stop it (nothing is overwritten); look at them with: ssh <host> 'cd ~/netlabs-ug-5g && git diff'
set -euo pipefail
H=${1:?usage: core/site-sync.sh <ssh-host>}
REPO=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
R=$(ssh -o BatchMode=yes "$H" 'cd ~/netlabs-ug-5g && pwd')
git -C "$REPO" push -q "ssh://$H$R" main:refs/remotes/laptop/main
ssh -o BatchMode=yes "$H" 'cd ~/netlabs-ug-5g && git merge -q --ff-only laptop/main && echo "$(hostname): $(git log --oneline -1 | cut -c1-70)"'

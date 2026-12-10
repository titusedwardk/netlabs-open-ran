#!/usr/bin/env bash
# Allow a site's TCP-fallback key to reach the hub relay (and nothing else) over SSH. Run from the admin laptop.
#   cloud/tunnel-tcp/authorize.sh [--mesh] [--apply] SITE 'ssh-ed25519 AAAA... comment'   add or replace that site's key
#   cloud/tunnel-tcp/authorize.sh [--mesh] --apply --remove SITE
#   cloud/tunnel-tcp/authorize.sh --list
# The key goes into the hub account's ~/.ssh/authorized_keys as
#   restrict,port-forwarding,permitopen="127.0.0.1:51822",permitlisten="127.0.0.1:1",command="/bin/false" KEY netlabs5g-tcp-tunnel:SITE
# i.e. no shell, no agent/X11/pty, local forwarding to the relay only, no usable remote forward.
# Every other line of authorized_keys is kept byte for byte; the previous file is kept as authorized_keys.bak-tcp-tunnel.
set -euo pipefail
set +x
relay=51822; apply=0
while [[ ${1:-} == --mesh || ${1:-} == --apply ]]; do
  case "$1" in --mesh) relay=51832 ;; --apply) apply=1 ;; esac
  shift
done
HUB=${NETLABS5G_HUB:-control-plane}
die() { echo "[tunnel-tcp] $*" >&2; exit 1; }
case "${1:-}" in
  --list) action=list; site=""; key="" ;;
  --remove) action=remove; site=${2:?--remove SITE}; key="" ;;
  -*|"") die "usage: authorize.sh [--mesh] [--apply] SITE 'ssh-ed25519 AAAA...' | --remove SITE | --list" ;;
  *) action=add; site=$1; key=${2:?the site public key (printed by: sudo netlabs5g-site tunnel-tcp on)} ;;
esac
[[ -z $site || $site =~ ^[a-z0-9][a-z0-9-]{0,30}$ ]] || die "site name: lowercase letters, digits, dashes"
if [ "$action" = add ]; then
  [[ $key =~ ^ssh-ed25519\ [A-Za-z0-9+/=]{68}(\ .*)?$ ]] || die "expected one ssh-ed25519 public key line"
  printf '%s\n' "$key" | ssh-keygen -l -f - >/dev/null 2>&1 || die "ssh-keygen does not accept that key"
fi
if [ "$apply" = 0 ] && [ "$action" != list ]; then
  printf 'Preview: %s %s on %s, relay 127.0.0.1:%s only. Repeat with --apply to execute.\n' "$action" "$site" "$HUB" "$relay"
  exit 0
fi
# the hub edits its own file (public keys only travel here; the script and request go over stdin)
req=$(python3 -c 'import json,sys; print(json.dumps({"action": sys.argv[1], "site": sys.argv[2], "key": " ".join(sys.argv[3].split()[:2]), "relay": int(sys.argv[4])}))' "$action" "$site" "$key" "$relay")
{ printf 'REQ = %s\n' "$(printf '%s' "$req" | python3 -c 'import sys; print(repr(sys.stdin.read()))')"; cat <<'PY'
import json, os, sys, time
req = json.loads(REQ)
path = os.path.expanduser("~/.ssh/authorized_keys")
tag = "netlabs5g-mesh-tunnel:" if req["relay"] == 51832 else "netlabs5g-tcp-tunnel:"
assert req["relay"] in (51822, 51832)
opts = 'restrict,port-forwarding,permitopen="127.0.0.1:%d",permitlisten="127.0.0.1:1",command="/bin/false"' % req["relay"]
with open(path) as f:
    lines = f.read().splitlines(keepends=True)
mine = [l for l in lines if tag in l]
if req["action"] == "list":
    for l in mine:
        print(l.rsplit(tag, 1)[1].strip(), l.split()[-2][:24] + "...")
    if not mine: print("(none)")
    sys.exit(0)
keep = [l for l in lines if not l.rstrip("\n").endswith(" " + tag + req["site"])]
if keep and not keep[-1].endswith("\n"): keep[-1] += "\n"
if req["action"] == "add":
    keep.append("%s %s %s%s\n" % (opts, req["key"], tag, req["site"]))
others_before = [l for l in lines if tag not in l]
others_after = [l for l in keep if tag not in l]
assert [l.rstrip("\n") for l in others_before] == [l.rstrip("\n") for l in others_after], "would change other keys"
with open(path + ".bak-tcp-tunnel", "w") as f: f.writelines(lines)
os.chmod(path + ".bak-tcp-tunnel", 0o600)
tmp = path + ".tmp-tcp-tunnel"
with open(tmp, "w") as f: f.writelines(keep)
os.chmod(tmp, 0o600)
os.replace(tmp, path)
print("%s %s" % ("authorized" if req["action"] == "add" else "removed", req["site"]))
PY
} | ssh "$HUB" python3 -
# prove the admin's own login still works before reporting success
ssh -o BatchMode=yes "$HUB" true || die "WARNING: a new SSH login to the hub failed; restore ~/.ssh/authorized_keys.bak-tcp-tunnel there"

Put WireGuard keys here in the real `secrets/wireguard/` (git-ignored): core.key, core.pub, ran.key, ran.pub.
Generate with: `umask 077; wg genkey | tee core.key | wg pubkey > core.pub` (same for ran).

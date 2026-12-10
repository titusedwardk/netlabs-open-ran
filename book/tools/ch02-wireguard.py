#!/usr/bin/env python3
"""Human-run key/config installation for Chapter 2; never starts an interface."""
import argparse
import base64
import os
from pathlib import Path
import re
import subprocess
import sys

KEY = Path("/etc/wireguard/ch02-private.key")
CONFIG = Path("/etc/wireguard/wg0.conf")


def valid_key(value):
    try:
        return len(base64.b64decode(value, validate=True)) == 32
    except ValueError:
        return False


def exclusive_write(path, value):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as output:
        output.write(value)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("key", help="create once, or reuse existing protected key; print PUBLIC key only")
    config = sub.add_parser("configure", help="fill a rendered template; refuse existing wg0.conf")
    config.add_argument("--template", required=True, type=Path)
    config.add_argument("--peer-public", required=True, type=Path)
    a = p.parse_args()
    if os.geteuid() != 0:
        p.error("run with sudo, on the machine that will own this key")
    if KEY.parent.is_symlink():
        p.error("WireGuard directory must not be a symlink")
    KEY.parent.mkdir(mode=0o700, exist_ok=True)
    os.chmod(KEY.parent, 0o700)
    if KEY.is_symlink():
        p.error("private key must not be a symlink")
    if a.action == "key" and not KEY.exists():
        private = subprocess.check_output(["wg", "genkey"], text=True).strip()
        if not valid_key(private):
            p.error("wg generated an invalid key")
        exclusive_write(KEY, private + "\n")
    st = KEY.stat()
    if st.st_uid != 0 or st.st_mode & 0o077:
        p.error("private key must be root-owned with mode 600")
    private = KEY.read_text().strip()
    if not valid_key(private):
        p.error("invalid local private key")
    if a.action == "key":
        public = subprocess.check_output(["wg", "pubkey"], input=private + "\n", text=True)
        print(public, end="")
        return
    peer = a.peer_public.read_text().strip()
    if not valid_key(peer):
        p.error("peer file must contain one WireGuard PUBLIC key")
    text = a.template.read_text()
    for field, value in (("PrivateKey", private), ("PublicKey", peer)):
        text, count = re.subn(r"(?m)^" + field + r"\s*=\s*<[^\n]+>$",
                              lambda match: f"{field} = {value}", text)
        if count != 1:
            p.error(f"expected one unfilled {field} field in the rendered template")
    active = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    if "${" in active or "<" in active or ">" in active:
        p.error("unresolved template field")
    if re.search(r"(?m)^MTU\s*=", text):
        p.error("template already supplies MTU; review it")
    text = text.replace("[Interface]\n", "[Interface]\nMTU = 1420\n", 1)
    exclusive_write(CONFIG, text)
    print("PASS: protected wg0.conf installed; interface remains stopped")


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.CalledProcessError) as error:
        # Never print a CalledProcessError's captured output or any key material.
        sys.exit(f"STOP: {type(error).__name__}; inspect file presence and permissions locally")

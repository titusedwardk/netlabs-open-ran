#!/usr/bin/env python3
"""Node entry point for the existing ciphertext-only, rate-limited site downloader."""
import argparse
import json
from pathlib import Path
import sys

# Repository execution and installed /usr/local/lib/netlabs5g execution both work.
if (Path(__file__).resolve().parents[2]/'ran/site/backup_mirror.py').is_file():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'ran/site'))
from backup_mirror import Client, sync


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', default='/etc/netlabs5g/campus-mirror.json')
    o = p.parse_args()
    config = json.loads(Path(o.config).read_text())
    if config.get('role') not in ('gnb-node', 'voter'):
        raise ValueError('node role must be gnb-node or voter')
    sync(Client(config['url'], config['token_file']), '/var/lib/netlabs5g/backups', '/var/lib/netlabs5g/backup-status.json')


if __name__ == '__main__':
    try:
        main()
    except Exception:
        sys.exit('Encrypted node mirror failed; existing copies retained. Check route, token, space and source integrity.')

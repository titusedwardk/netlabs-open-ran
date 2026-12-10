#!/usr/bin/env python3
"""Reconcile public peer routes on a local hub; caller holds wg-hub's flock. Never prints configs/keys."""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from topology import peer_plan, assert_site_owners, KEY, get_hub


def main_routes(peers):
    """Keep explicit peer routes; a WG default is only for policy-routed UE egress."""
    return list(dict.fromkeys(cidr for peer in peers for cidr in peer['allowed_ips']
                             if ipaddress.ip_network(cidr).prefixlen != 0))


def reconcile(source, plan, reg):
    blocks = re.split(r'(?m)^(?=\[Peer\])', source)
    header, old = blocks[0], {}
    for b in blocks[1:]:
        key = re.search(r'(?m)^PublicKey\s*=\s*(\S+)\s*$', b)
        if not key: raise ValueError('peer missing public key')
        if key[1] in old: raise ValueError('duplicate existing peer')
        routes = re.search(r'(?m)^AllowedIPs\s*=\s*([^\n]+)', b)
        old[key[1]] = (b, [v.strip() for v in routes[1].split(',')] if routes else [])
    wanted = []
    for p in plan:
        p = dict(p)
        if not p['public_key']:
            # A legacy manually configured station may lack its recorded public key.
            # Resolve only its exact /32 from the persisted config; never guess another key.
            if len(p['allowed_ips']) != 1: raise ValueError('record both hubs public keys before applying')
            owners = [k for k, (_, routes) in old.items() if p['allowed_ips'][0] in routes]
            if len(owners) != 1: raise ValueError('record the legacy site public key from its hub before applying')
            p['public_key'] = owners[0]
        if not KEY.fullmatch(p['public_key']): raise ValueError('invalid public key')
        wanted.append(p)
    if len({p['public_key'] for p in wanted}) != len(wanted): raise ValueError('duplicate desired key')
    site_routes = {s['wg_ip']+'/32' for s in reg['sites']}
    desired_keys = {p['public_key'] for p in wanted}
    result, effective = [header], []
    for key, (block, routes) in old.items():
        if key in desired_keys: continue
        routes = [r for r in routes if r not in site_routes]
        if routes:
            result.append(re.sub(r'(?m)^AllowedIPs\s*=\s*[^\n]+', 'AllowedIPs = '+', '.join(routes), block))
            effective.append({'name': key, 'allowed_ips': routes})
    for p in wanted:
        key, routes = p['public_key'], p['allowed_ips']
        block = old.get(key, (f'[Peer]\nPublicKey = {key}\n', []))[0]
        if re.search(r'(?m)^AllowedIPs\s*=', block):
            block = re.sub(r'(?m)^AllowedIPs\s*=\s*[^\n]+', 'AllowedIPs = '+', '.join(routes), block)
        else: block += 'AllowedIPs = '+', '.join(routes)+'\n'
        if p['name'] == 'cloud-hub':
            block = re.sub(r'(?m)^(Endpoint|PersistentKeepalive)\s*=.*\n?', '', block)
            block = block.rstrip()+'\nEndpoint = 127.0.0.1:51821\nPersistentKeepalive = 25\n'
        result.append(block.rstrip()+'\n\n'); effective.append(p)
    assert_site_owners(reg, effective)
    return ''.join(result), effective


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('registry', type=Path); ap.add_argument('hub')
    ap.add_argument('--apply', action='store_true'); ap.add_argument('--interface')
    a = ap.parse_args(); reg = json.loads(a.registry.read_text()); plan = peer_plan(reg, a.hub)
    if not a.apply: print(json.dumps(plan, indent=2)); return
    if reg.get('distributed_hubs'): ap.error('use hub-setup.sh for distributed reconciliation and watchdog ownership')
    if os.geteuid() != 0: ap.error('must run as root')
    interface = a.interface or get_hub(reg,a.hub)['wg_interface_on_hub']
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,15}', interface): ap.error('invalid interface')
    path = Path('/etc/wireguard')/(interface+'.conf')
    source = path.read_text(); text, peers = reconcile(source, plan, reg)
    fd, tmp = tempfile.mkstemp(prefix=interface+'-', suffix='.conf', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as f: f.write(text)
        # Update peers only: wg syncconf with a PostUp-loaded private key could clear the interface key.
        keep = {p['public_key'] if 'public_key' in p else p['name'] for p in peers}
        live = subprocess.check_output(['wg', 'show', interface, 'peers'], text=True).split()
        for key in live:
            if key not in keep: subprocess.run(['wg', 'set', interface, 'peer', key, 'remove'], check=True)
        for p in peers:
            key = p.get('public_key', p['name'])
            cmd = ['wg', 'set', interface, 'peer', key, 'allowed-ips', ','.join(p['allowed_ips'])]
            if p['name'] == 'cloud-hub': cmd += ['endpoint', '127.0.0.1:51821', 'persistent-keepalive', '25']
            subprocess.run(cmd, check=True)
        os.replace(tmp, path)
        for cidr in main_routes(peers):
            subprocess.run(['ip', '-4', 'route', 'replace', cidr, 'dev', interface], check=True)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    print(f'{a.hub}: persisted peers and routes; site /32 ownership verified')


if __name__ == '__main__': main()

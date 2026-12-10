#!/usr/bin/env python3
"""Prepare a minimal single-server Ops bootstrap, without deploying monitoring.

Writes a new directory: ops.yaml and registry.json. No cluster/network calls.
Use kubectl create (never apply) for the registry, preserving an existing one.
Does not create/read passwords; the human creates the login Secret separately.
"""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import re

import yaml


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('destination', type=Path)
    a = p.parse_args()
    os.umask(0o077)
    kit = Path(os.environ['KIT'])
    site = os.environ['SITE']
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', site):
        raise ValueError('SITE must be a lower-case registry identifier')
    ops = str(ipaddress.IPv4Address(os.environ['OPS_IP']))
    grafana = str(ipaddress.IPv4Address(os.environ['GRAFANA_IP']))
    realm = os.environ['IMS_DOMAIN']
    if not re.fullmatch(r'[A-Za-z0-9.-]+', realm):
        raise ValueError('invalid IMS domain')
    docs = list(yaml.safe_load_all((kit / 'cloud/monitoring/manifests/60-ops.yaml').read_text()))
    by_name = {d['metadata']['name']: d for d in docs}
    web = by_name['netlabs5g-ops-web']
    web['metadata']['annotations']['metallb.universe.tf/loadBalancerIPs'] = ops
    dep = next(d for d in docs if d['kind'] == 'Deployment' and d['metadata']['name'] == 'netlabs5g-ops')
    container = dep['spec']['template']['spec']['containers'][0]
    fields = {v['name']: v for v in container['env']}
    fields['GRAFANA_URL']['value'] = f'http://{grafana}:3000'
    fields['ALERT_TOKEN']['valueFrom']['secretKeyRef']['optional'] = True
    container['env'].append({'name': 'IMS_DOMAIN', 'value': realm})
    app = (kit / 'cloud/monitoring/ops/app.py').read_text()
    # Replace the optional AI administrator defaults without embedding historical identities here.
    app, n = re.subn(r'("admins"\s*:\s*)\[[^\]]*\]',
                     lambda m: m[1] + json.dumps([os.environ['SIM1_MSISDN'], os.environ['SIM2_MSISDN']]),
                     app, count=1)
    if n != 1:
        raise ValueError('Ops administrator-default anchor changed')
    objects = [{'apiVersion': 'v1', 'kind': 'Namespace', 'metadata': {'name': 'monitoring'}},
               {'apiVersion': 'v1', 'kind': 'ConfigMap',
                'metadata': {'name': 'netlabs5g-ops-app', 'namespace': 'monitoring'},
                'data': {'app.py': app}}, *docs]
    gnb = int(os.environ['GNB_ID'], 0)
    cell = int(os.environ['NR_CELL_ID'], 0)
    registry = {'sites': [{'name': site, 'gnb_id': hex(gnb), 'nr_cell_id': cell}]}
    a.destination.mkdir(mode=0o700)
    with (a.destination / 'ops.yaml').open('x') as f:
        yaml.safe_dump_all(objects, f, sort_keys=False, width=1000)
    with (a.destination / 'registry.json').open('x') as f:
        json.dump(registry, f, indent=2)
        f.write('\n')
    print('PASS: minimal Ops manifests prepared; no credentials read and nothing deployed')
    if cell >> 8 != gnb:
        print('LIMIT: NR_CELL_ID >> 8 differs from GNB_ID; stock welcome-SMS site lookup will not match')
    print('NEXT: preserve any existing registry; review manifests, create login Secret privately, then apply')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, StopIteration, yaml.YAMLError) as error:
        raise SystemExit('STOP: ' + str(error))

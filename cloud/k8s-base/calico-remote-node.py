#!/usr/bin/env python3
"""Check the live CRD schema and node addresses before changing Calico; no MTU/IPPool/BGP changes."""
import argparse
import difflib
import json
import os
import shlex
import subprocess


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--hub', default=os.environ.get('NETLABS5G_HUB', 'control-plane'))
    o = ap.parse_args()
    def k(*args):
        return subprocess.check_output(['ssh', o.hub, shlex.join(['kubectl', *args])])
    def get(*args): return json.loads(k('get', *args, '-o', 'json'))
    schema = get('crd', 'installations.operator.tigera.io')
    versions = schema['spec']['versions']
    props = next(v for v in versions if v['name'] == 'v1')['schema']['openAPIV3Schema']['properties']['spec']['properties']['calicoNetwork']['properties']['nodeAddressAutodetectionV4']['properties']
    if 'kubernetes' not in props or ('enum' in props['kubernetes'] and 'NodeInternalIP' not in props['kubernetes']['enum']):
        raise SystemExit('Installed operator CRD does not advertise kubernetes: NodeInternalIP; stop and review version/schema.')
    # Pair schema support with the pinned running operator/node images; do not infer a live version from repo pins.
    operator = get('deployment', 'tigera-operator', '-n', 'tigera-operator')
    op_images = [c['image'] for c in operator['spec']['template']['spec']['containers']]
    if not any(i.endswith(':v1.34.0') or 'sha256:479ddc7ff9ab095058b96f6710bbf070abada86332e267d6e5dcc1df36ba2cc5' in i for i in op_images):
        raise SystemExit('Running operator is not pinned v1.34.0; review before proceeding')
    calico = get('daemonset', 'calico-node', '-n', 'calico-system')
    node_images = [c['image'] for c in calico['spec']['template']['spec']['containers']]
    if not any(i.endswith('/node:v3.28.0') or 'sha256:385bf6391fea031649b8575799248762a2caece86e6e3f33ffee19c0c096e6a8' in i for i in node_images):
        raise SystemExit('Running calico-node is not pinned v3.28.0; review before proceeding')
    print('Confirmed live CRD field plus operator v1.34.0 / Calico v3.28.0 image pins; validating patch with API server.')
    for name, expected in (('control-plane', '10.10.0.11'), ('worker', '10.10.0.12')):
        node = get('node', name)
        actual = [a['address'] for a in node['status']['addresses'] if a['type'] == 'InternalIP']
        if actual != [expected]: raise SystemExit(f'{name}: expected InternalIP {expected}; stop and inspect node status')
    installation = get('installation', 'default')
    old = installation['spec']['calicoNetwork'].get('nodeAddressAutodetectionV4', {})
    new = {'kubernetes': 'NodeInternalIP'}
    print(''.join(difflib.unified_diff(json.dumps(old, indent=2).splitlines(True),
                                     json.dumps(new, indent=2).splitlines(True), fromfile='live autodetection', tofile='proposed autodetection')))
    patch = {'spec': {'calicoNetwork': {'nodeAddressAutodetectionV4': {
        **{key: None for key in old}, 'kubernetes': 'NodeInternalIP'}}}}
    k('patch', 'installation', 'default', '--type=merge', '-p', json.dumps(patch), '--dry-run=server')
    if o.apply:
        print('Applying address detection only. Operator-approved calico-node rollout; application pods are not restarted.')
        k('patch', 'installation', 'default', '--type=merge', '-p', json.dumps(patch))
        print('Operator checks: ssh control-plane kubectl -n calico-system rollout status ds/calico-node --timeout=300s')
    else:
        print('Preview only; no live mutation. Operator approval required before --apply.')


if __name__ == '__main__': main()

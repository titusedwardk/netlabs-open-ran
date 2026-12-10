#!/usr/bin/env python3
"""Explicit, reversible Calico VXLAN-over-WireGuard apply plan; legacy render stays unchanged."""
import argparse
import json
from pathlib import Path
from common import K, api_ready, load, pods_ready, root, run, wait, write


def plan(installation, pools, cfg):
    network = installation['spec']['calicoNetwork']
    matching = [p for p in pools['items'] if p['spec']['cidr'] == cfg['pod_cidr']]
    if len(matching) != 1:
        raise ValueError('expected exactly one Calico pool matching the campus pod CIDR')
    desired = json.loads(json.dumps(network.get('ipPools', [])))
    if len(desired) != 1 or desired[0]['cidr'] != cfg['pod_cidr']:
        raise ValueError('operator must have exactly the matching explicit pool')
    desired[0]['encapsulation'] = 'VXLAN'
    patch = {'spec': {'calicoNetwork': {'mtu': 1370,
             'nodeAddressAutodetectionV4': {'kubernetes': 'NodeInternalIP', 'firstFound': None,
                 'interface': None, 'skipInterface': None, 'canReach': None, 'cidrs': None},
             'ipPools': desired}}}
    return patch, matching[0]['metadata']['name']


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', default='/etc/netlabs5g/ha.json')
    p.add_argument('--apply', action='store_true')
    p.add_argument('--rollback', action='store_true')
    p.add_argument('--backup', type=Path, default=Path('/var/lib/netlabs5g/calico-pre-mesh.json'))
    a = p.parse_args(); cfg = load(a.config)
    print('Plan: restore saved Calico spec.' if a.rollback else
          'Plan: Calico NodeInternalIP, VXLAN Always, pod MTU=1370 (mesh 1420 minus IPv4 VXLAN 50). '
          'Existing pod veth MTUs require a gated workload restart; no automatic workload deletion.')
    if not a.apply:
        print('Preview only; no host/cluster calls. Add --apply.'); return
    root(); api_ready()
    if a.rollback:
        saved = json.loads(a.backup.read_text())
        run(K + ['patch', 'installation.operator.tigera.io', 'default', '--type=json', '-p', json.dumps([
            {'op': 'replace', 'path': '/spec', 'value': saved['installation']['spec']}])])
        for pool in saved['pools']['items']:
            run(K + ['patch', 'ippools.crd.projectcalico.org', pool['metadata']['name'], '--type=json', '-p',
                     json.dumps([{'op': 'replace', 'path': '/spec', 'value': pool['spec']}])])
    else:
        inst = json.loads(run(K + ['get', 'installation.operator.tigera.io', 'default', '-o', 'json']))
        pools = json.loads(run(K + ['get', 'ippools.crd.projectcalico.org', '-o', 'json']))
        patch, name = plan(inst, pools, cfg)
        if not a.backup.exists():
            write(a.backup, json.dumps({'installation': inst, 'pools': pools}))
        run(K + ['patch', 'installation.operator.tigera.io', 'default', '--type=merge', '-p', json.dumps(patch)])
        run(K + ['patch', 'ippools.crd.projectcalico.org', name, '--type=merge', '-p',
                 '{"spec":{"ipipMode":"Never","vxlanMode":"Always"}}'])
    run(K + ['-n', 'calico-system', 'rollout', 'status', 'daemonset/calico-node', '--timeout=300s'], timeout=330)
    wait('pods after Calico rollout', pods_ready)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, ValueError, OSError) as e:
        raise SystemExit(str(e)) from None

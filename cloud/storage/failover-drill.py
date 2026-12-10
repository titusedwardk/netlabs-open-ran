#!/usr/bin/env python3
"""Read-only storage failover acceptance check; never powers off or force-detaches nodes."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('pvc_migration', BASE/'migrate-pvc.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)


def ready(node):
    return any(c['type'] == 'Ready' and c['status'] == 'True' for c in node.get('status', {}).get('conditions', []))


def snapshot(k, expected_node, require_healthy):
    rows = {}
    for key, row in m.PLAN['move'].items():
        ns = row['namespace']; claim = row['claim']+'-replicated'
        deploy = k.get('deployment', row['deployment'], ns)
        if deploy['spec'].get('replicas', 1) != 1:
            raise ValueError('drill requires one replica per critical deployment')
        volumes = deploy['spec']['template']['spec']['volumes']
        if claim not in {v.get('persistentVolumeClaim', {}).get('claimName') for v in volumes}:
            raise ValueError('critical deployment has not migrated to reviewed replicated claim')
        # The selector is matched locally, including expression selectors rejected by migration.
        selector = deploy['spec']['selector']
        if selector.get('matchExpressions'):
            raise ValueError('review expression selectors before drill')
        pods = [p for p in k.get('pods', ns=ns)['items'] if p.get('status', {}).get('phase') == 'Running' and
                all(p['metadata'].get('labels', {}).get(a) == b for a, b in selector['matchLabels'].items()) and
                not p['metadata'].get('deletionTimestamp')]
        # A fenced failed-node pod can still say Running until node-controller eviction; do not
        # claim success while Kubernetes reports both copies as active.
        if len(pods) != 1 or pods[0]['spec'].get('nodeName') != expected_node or not any(
                c['type'] == 'Ready' and c['status'] == 'True' for c in pods[0].get('status', {}).get('conditions', [])):
            raise ValueError('critical pod is not uniquely Ready on the expected node')
        pvc = k.get('pvc', claim, ns); pv = k.get('pv', pvc['spec']['volumeName'])
        csi = pv['spec'].get('csi', {})
        if pvc['spec'].get('storageClassName') != m.SC or csi.get('driver') != 'driver.longhorn.io':
            raise ValueError('critical claim is not Longhorn')
        vol = k.get('volumes.longhorn.io', csi['volumeHandle'], 'longhorn-system')
        if vol['status'].get('currentNodeID') != expected_node or vol['status'].get('state') != 'attached':
            raise ValueError('Longhorn volume is not attached on expected node')
        if vol['status'].get('robustness') not in (('healthy',) if require_healthy else ('healthy', 'degraded')):
            raise ValueError('Longhorn volume is faulted or rebuilding without an available replica')
        if require_healthy:
            m.check_replicas(k, pvc)
        rows[key] = {'claim_uid': pvc['metadata']['uid'], 'pv': pv['metadata']['name'], 'handle': csi['volumeHandle'],
                     'counts': m.counts(k, row)}
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['baseline', 'verify'])
    p.add_argument('--context')
    p.add_argument('--record', type=Path, default=Path('.storage-migrations/failover.json'))
    p.add_argument('--primary', default='core1')
    p.add_argument('--gnb-node', default='site-b')
    p.add_argument('--check', action='store_true', help='perform read-only live API checks; baseline writes local record')
    p.add_argument('--writers-fenced', action='store_true')
    p.add_argument('--primary-fenced', action='store_true', help='primary confirmed powered off, not merely unreachable')
    o = p.parse_args()
    print(f'{"CHECK" if o.check else "PREVIEW"}: {o.action}: primary down -> Longhorn attached on gnb-node -> unchanged logical counts')
    if not o.check:
        print('No cluster access. See 02-storage.md for fencing, power-off and recovery gates.'); return
    if not o.context or not o.writers_fenced:
        p.error('--context and --writers-fenced required for checks')
    k = m.Cluster(o.context)
    if not ready(k.get('node', o.gnb_node)):
        raise ValueError('gnb-node must be Ready')
    primary = k.get('node', o.primary)
    if o.action == 'baseline':
        if o.record.exists():
            raise ValueError('baseline record exists; use a fresh record for each accepted drill')
        if not ready(primary):
            raise ValueError('baseline requires healthy primary')
        rows = snapshot(k, o.primary, True)
        m.persist(o.record, {'context': o.context, 'primary': o.primary, 'gnb_node': o.gnb_node, 'rows': rows})
        print('Baseline recorded. Keep writes fenced; perform the gated primary power-off manually.')
    else:
        if not o.primary_fenced or ready(primary):
            raise ValueError('verify requires primary physically fenced and NotReady')
        record = json.loads(o.record.read_text())
        if (record['context'], record['primary'], record['gnb_node']) != (o.context, o.primary, o.gnb_node):
            raise ValueError('baseline identity mismatch')
        if snapshot(k, o.gnb_node, False) != record['rows']:
            raise ValueError('claim identity or record counts differ from baseline')
        print('PASS: all four critical claims attached on gnb-node; MongoDB/PyHSS counts match. Restore primary and wait for two healthy replicas before ending drill.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, m.subprocess.CalledProcessError):
        sys.exit('Drill check failed; keep writes fenced and inspect live pod/volume state. No cluster mutations performed.')

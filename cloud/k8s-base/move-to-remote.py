#!/usr/bin/env python3
"""Migrate local-path claims through kubectl exec streams; preserve original claims/PVs for rollback."""
import argparse
import copy
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

from placement import PVC_MAP, pod_placement
BASE = Path(__file__).resolve().parent
HELPER_IMAGE = next(row.split('\t')[1] for row in (BASE.parents[1] / 'images/images.lock').read_text().splitlines()
                    if row.startswith('docker.io/library/python:3.12-slim\t'))
# No payload or credentials are stored on the laptop. Hash files >=64 MiB; include relative names so equal totals cannot hide missing blobs.
VERIFY = r'''
import hashlib,json,os,stat
from pathlib import Path
root=Path('/data'); count=0; size=0; hashes={}; entries={}
for base,dirs,files in os.walk(root, followlinks=False):
    for name in sorted(dirs+files):
        p=Path(base)/name; s=p.lstat(); rel=str(p.relative_to(root))
        entries[rel]=[stat.S_IFMT(s.st_mode),stat.S_IMODE(s.st_mode),s.st_uid,s.st_gid,os.readlink(p) if p.is_symlink() else '']
        if stat.S_ISREG(s.st_mode):
            count+=1; size+=s.st_size
            if s.st_size >= 64*1024*1024:
                h=hashlib.sha256()
                with p.open('rb') as f:
                    for b in iter(lambda:f.read(8*1024*1024),b''): h.update(b)
                hashes[rel]=h.hexdigest()
print(json.dumps({'files':count,'bytes':size,'sha256_large':hashes,'entries':entries},sort_keys=True))
'''


class Cluster:
    def __init__(self, hub):
        self.prefix = ['ssh', hub]

    def argv(self, *args):
        return self.prefix + [shlex.join(['kubectl', *args])]

    def run(self, *args, data=None):
        return subprocess.run(self.argv(*args), input=data, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, check=True).stdout

    def get(self, kind, name, ns=None):
        return json.loads(self.run(*(['-n', ns] if ns else []), 'get', kind, name, '-o', 'json'))

    def apply(self, value):
        self.run('apply', '-f', '-', data=json.dumps(value).encode())

    def patch(self, kind, name, patch, ns=None):
        self.run(*(['-n', ns] if ns else []), 'patch', kind, name, '--type=merge', '-p', json.dumps(patch))


def source_node(pv):
    terms = pv.get('spec', {}).get('nodeAffinity', {}).get('required', {}).get('nodeSelectorTerms', [])
    nodes = {v for term in terms for exp in term.get('matchExpressions', [])
             if exp.get('key') == 'kubernetes.io/hostname' and exp.get('operator') == 'In' for v in exp.get('values', [])}
    if len(nodes) != 1:
        raise ValueError('expected a local-path PV bound to exactly one hostname')
    return nodes.pop()


def helper(ns, name, claim, node, readonly):
    placement = pod_placement('cloud' if readonly else 'remote')
    if readonly:
        placement['tolerations'] = [{'key': 'node-role.kubernetes.io/control-plane', 'operator': 'Exists', 'effect': 'NoSchedule'}]
    return {'apiVersion': 'v1', 'kind': 'Pod', 'metadata': {'name': name, 'namespace': ns,
                'labels': {'netlabs5g.io/migration': 'true'}},
            'spec': {'restartPolicy': 'Never', 'automountServiceAccountToken': False,
                'nodeSelector': {'kubernetes.io/hostname': node},
                **placement,
                'containers': [{'name': 'copy', 'image': HELPER_IMAGE,
                    'command': ['python3', '-c', 'import time; time.sleep(604800)'],
                    'resources': {'requests': {'cpu': '20m', 'memory': '64Mi'}, 'limits': {'cpu': '1', 'memory': '256Mi'}},
                    'securityContext': {'runAsUser': 0, 'allowPrivilegeEscalation': False,
                                        'capabilities': {'drop': ['ALL'], 'add': ['CHOWN', 'DAC_OVERRIDE', 'FOWNER']}},
                    'volumeMounts': [{'name': 'data', 'mountPath': '/data', 'readOnly': readonly}]}],
                'volumes': [{'name': 'data', 'persistentVolumeClaim': {'claimName': claim, 'readOnly': readonly}}]}}


def stream_copy(cluster, ns, src, dst):
    producer = subprocess.Popen(cluster.argv('-n', ns, 'exec', src, '--', 'tar', '-C', '/data', '-cpf', '-', '.'),
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    consumer = subprocess.Popen(cluster.argv('-n', ns, 'exec', '-i', dst, '--', 'tar', '-C', '/data', '-xpf', '-'),
                                stdin=producer.stdout, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    producer.stdout.close()
    consumer_rc = consumer.wait()
    producer_rc = producer.wait()
    if producer_rc or consumer_rc:
        raise RuntimeError(f'copy failed: source={producer_rc}, destination={consumer_rc}; original data retained')


def persist(path, state):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(state, indent=2)+'\n'); tmp.chmod(0o600); tmp.replace(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('workload', choices=PVC_MAP)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument('--apply', action='store_true'); mode.add_argument('--dry-run', action='store_true')
    ap.add_argument('--rollback', action='store_true')
    ap.add_argument('--fresh-loki', action='store_true')
    ap.add_argument('--node', default='dell-worker')
    ap.add_argument('--state-dir', type=Path, default=Path('.remote-worker-migrations'))
    ap.add_argument('--hub', default=os.environ.get('NETLABS5G_HUB', 'control-plane'))
    o = ap.parse_args()
    if o.fresh_loki and o.workload != 'loki': ap.error('--fresh-loki is only for loki')
    ns = PVC_MAP[o.workload]['namespace']; claims = PVC_MAP[o.workload]['claims']
    print(f'{"APPLY" if o.apply else "PREVIEW"}: {ns}/{o.workload}, destination={o.node}; claims={claims or "none"}', flush=True)
    print('Retain source PVs -> stop workload -> helper pods -> new -remote claims -> tar stream -> counts/bytes/SHA256 >=64MiB -> switch. Originals never deleted.', flush=True)
    if not o.apply:
        print('Rollback: same command with --rollback --apply (restores original scheduling, claims and replica count).')
        return
    cluster = Cluster(o.hub); state_path = o.state_dir / (o.workload+'.json')
    if o.rollback:
        state = json.loads(state_path.read_text())
        if state['namespace'] != ns or state['workload'] != o.workload: raise ValueError('wrong rollback state')
        cluster.run('-n', ns, 'scale', 'deployment', o.workload, '--replicas=0')
        wait_stopped(cluster, ns, o.workload)
        # Old PVCs never deleted/rebound: verify binding before restoring.
        for name, data in state['claims'].items():
            if cluster.get('pvc', name, ns)['spec']['volumeName'] != data['pv']:
                raise ValueError('old claim binding changed; use runbook manual Retain rebind procedure')
        restored = dict(state['pod_patch'])
        current = cluster.get('deployment', o.workload, ns)['spec']['template']['spec']['containers']
        for c in current:
            c['resources'] = state['resources'][c['name']]
        restored['containers'] = current
        # Helpers from an interrupted copy must release both claims before restoring the workload.
        for claim in state['claims']:
            cluster.run('-n', ns, 'delete', 'pod', 'copy-'+claim, 'copy-'+claim+'-remote', '--ignore-not-found', '--wait=true', '--timeout=120s')
        cluster.patch('deployment', o.workload, {'spec': {'template': {'spec': restored}, 'replicas': state['replicas']}}, ns)
        cluster.run('-n', ns, 'rollout', 'status', 'deployment/'+o.workload, '--timeout=1800s')
        print('Rolled back. Destination claims/data retained; review before cleanup.')
        return
    if state_path.exists():
        raise ValueError(f'{state_path} already exists; use --rollback or review incomplete state before retrying (never overwrite rollback records)')
    node = cluster.get('node', o.node)
    if node['metadata'].get('labels', {}).get('netlabs5g.io/location') != 'remote': raise ValueError('destination is not labelled remote')
    if not any(c['type'] == 'Ready' and c['status'] == 'True' for c in node['status'].get('conditions', [])): raise ValueError('destination NotReady')
    deploy = cluster.get('deployment', o.workload, ns)
    spec = deploy['spec']['template']['spec']
    if any(t.get('key') == 'netlabs5g.io/remote' for t in spec.get('tolerations', [])): raise ValueError('already remote; refusing second migration')
    mounted = {v['persistentVolumeClaim']['claimName'] for v in spec.get('volumes', []) if 'persistentVolumeClaim' in v}
    if mounted != set(claims): raise ValueError('live PVC set differs from reviewed map')
    state = {'namespace': ns, 'workload': o.workload, 'replicas': deploy['spec'].get('replicas', 1),
             'pod_patch': {key: spec.get(key) for key in ('affinity', 'nodeSelector', 'tolerations', 'volumes', 'containers')}, 'claims': {}}
    # containers are not saved: only resources need restoration; no live env values/secrets in rollback files.
    state['pod_patch'].pop('containers')
    state['resources'] = {c['name']: c.get('resources', {}) for c in spec['containers']}
    for claim in claims:
        pvc = cluster.get('pvc', claim, ns); pv = cluster.get('pv', pvc['spec']['volumeName'])
        if pvc['status']['phase'] != 'Bound': raise ValueError('source claim is not bound')
        if pvc['spec'].get('storageClassName') != 'local-path': raise ValueError('expected local-path')
        old_node = source_node(pv)
        if old_node == o.node: raise ValueError('source is already on destination')
        state['claims'][claim] = {'pv': pv['metadata']['name'], 'node': old_node, 'spec': pvc['spec']}
    persist(state_path, state)
    # First live mutation: every source PV becomes Retain BEFORE stopping anything.
    for data in state['claims'].values(): cluster.patch('pv', data['pv'], {'spec': {'persistentVolumeReclaimPolicy': 'Retain'}})
    print('Source PVs retained; scaling workload to 0.', flush=True)
    cluster.run('-n', ns, 'scale', 'deployment', o.workload, '--replicas=0')
    wait_stopped(cluster, ns, o.workload)
    for claim, data in state['claims'].items():
        # Refuse concurrent readers/writers including eval Jobs before mounting/copying.
        pods = json.loads(cluster.run('-n', ns, 'get', 'pods', '-o', 'json'))['items']
        if any(p.get('status', {}).get('phase') not in ('Succeeded', 'Failed') and any(
            v.get('persistentVolumeClaim', {}).get('claimName') == claim for v in p['spec'].get('volumes', [])) for p in pods):
            raise ValueError('source PVC still has a consumer; stop eval/build Jobs and retry after reviewing state')
        dst_claim = claim+'-remote'
        # Create, never apply over or silently reuse an existing destination PVC.
        dest_spec = {k: copy.deepcopy(v) for k, v in data['spec'].items() if k in ('accessModes', 'resources', 'storageClassName', 'volumeMode')}
        dest = {'apiVersion': 'v1', 'kind': 'PersistentVolumeClaim',
                'metadata': {'name': dst_claim, 'namespace': ns, 'annotations': {'volume.kubernetes.io/selected-node': o.node}}, 'spec': dest_spec}
        cluster.run('create', '-f', '-', data=json.dumps(dest).encode())
        src_pod, dst_pod = 'copy-'+claim, 'copy-'+claim+'-remote'
        cluster.run('create', '-f', '-', data=json.dumps(helper(ns, src_pod, claim, data['node'], True)).encode())
        cluster.run('create', '-f', '-', data=json.dumps(helper(ns, dst_pod, dst_claim, o.node, False)).encode())
        for name in (src_pod, dst_pod): cluster.run('-n', ns, 'wait', '--for=condition=Ready', 'pod/'+name, '--timeout=300s')
        dst_pv = cluster.get('pvc', dst_claim, ns)['spec']['volumeName']
        if source_node(cluster.get('pv', dst_pv)) != o.node: raise ValueError('destination PV provisioned on wrong node')
        cluster.patch('pv', dst_pv, {'spec': {'persistentVolumeReclaimPolicy': 'Retain'}})
        if not o.fresh_loki:
            print(f'Copy {claim}: {data["node"]} -> {o.node} through API exec streams (no extra listener/NetworkPolicy bypass).', flush=True)
            stream_copy(cluster, ns, src_pod, dst_pod)
            checks = [json.loads(cluster.run('-n', ns, 'exec', name, '--', 'python3', '-c', VERIFY)) for name in (src_pod, dst_pod)]
            if checks[0] != checks[1]: raise ValueError('verification mismatch; source retained, workload remains stopped')
            print(f'Verified {checks[0]["files"]} files, {checks[0]["bytes"]} bytes, {len(checks[0]["sha256_large"])} large-file hashes.', flush=True)
        else: print('Fresh Loki: old logs retained only on old PV; destination starts empty.', flush=True)
        cluster.run('-n', ns, 'delete', 'pod', src_pod, dst_pod, '--wait=true', '--timeout=120s')
    patch = pod_placement('remote'); patch['nodeSelector'] = None
    patch['volumes'] = copy.deepcopy(spec.get('volumes', []))
    for v in patch['volumes']:
        if 'persistentVolumeClaim' in v: v['persistentVolumeClaim']['claimName'] += '-remote'
    patch['containers'] = copy.deepcopy(spec['containers'])
    for c in patch['containers']:
        if o.workload == 'netlabs-ai': c['resources'] = {'requests': {'cpu': '2', 'memory': '6Gi'}, 'limits': {'cpu': '8', 'memory': '8Gi'}}
        if o.workload == 'netlabs-ai-cp': c['resources'] = {'requests': {'cpu': '4', 'memory': '16Gi'}, 'limits': {'cpu': '12', 'memory': '20Gi'}}
        if o.workload == 'grafana': c.setdefault('resources', {}).setdefault('limits', {})['memory'] = '3Gi'
    cluster.patch('deployment', o.workload, {'spec': {'template': {'spec': patch}, 'replicas': state['replicas']}}, ns)
    cluster.run('-n', ns, 'rollout', 'status', 'deployment/'+o.workload, '--timeout=1800s')
    print(f'Moved. Rollback: cloud/k8s-base/move-to-remote.sh {o.workload} --rollback --apply --state-dir {shlex.quote(str(o.state_dir))}')
    for claim, data in state['claims'].items():
        print(f'LATER, after acceptance and backup, operator may run: ssh {shlex.quote(o.hub)} kubectl -n {ns} delete pvc {claim}')
        print(f'PV {data["pv"]} remains Retain; inspect its host path on {data["node"]}. Never auto-delete source data.')


def wait_stopped(cluster, ns, workload):
    deploy = cluster.get('deployment', workload, ns)
    selector = ','.join(k+'='+v for k, v in deploy['spec']['selector']['matchLabels'].items())
    cluster.run('-n', ns, 'wait', '--for=delete', 'pod', '-l', selector, '--timeout=300s')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        # Never dump kubectl payloads/live manifests in errors.
        print('Migration stopped; original PVCs/PVs retained. Review state and use --rollback --apply. '+
              (str(exc) if isinstance(exc, (ValueError, RuntimeError)) else type(exc).__name__), file=sys.stderr)
        sys.exit(1)

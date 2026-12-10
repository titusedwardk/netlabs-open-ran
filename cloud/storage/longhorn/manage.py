#!/usr/bin/env python3
"""Offline-staged Longhorn installer. Preview never calls Helm or Kubernetes."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import time

BASE = Path(__file__).resolve().parent
VERSION = '1.7.2'
# Longhorn tags cannot contain Kubernetes label syntax ('/' or '=').
TAG = 'netlabs5g-storage'
LABEL = 'netlabs5g.io/storage'


def run(*args, data=None):
    return subprocess.run(args, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout


class Cluster:
    def __init__(self, context):
        self.context = context

    def run(self, *args, data=None):
        return run('kubectl', '--context', self.context, *args, data=data)

    def get(self, kind, name=None, namespace=None):
        return json.loads(self.run(*(['-n', namespace] if namespace else []), 'get', kind,
                                   *([name] if name else []), '-o', 'json'))

    def patch(self, kind, name, patch, namespace=None):
        self.run(*(['-n', namespace] if namespace else []), 'patch', kind, name,
                 '--type=merge', '-p', json.dumps(patch))


def check_chart(path, checksum):
    if not re.fullmatch(r'[0-9a-f]{64}', checksum or ''):
        raise ValueError('require independently reviewed --chart-sha256 (64 lowercase hex digits)')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != checksum:
        raise ValueError('staged chart checksum mismatch')
    with tarfile.open(path, 'r:gz') as archive:
        info = archive.getmember('longhorn/Chart.yaml')
        if not info.isfile() or info.size > 65536:
            raise ValueError('invalid chart metadata')
        chart = archive.extractfile(info).read().decode()
    for key, expected in [('name', 'longhorn'), ('version', VERSION), ('appVersion', 'v'+VERSION)]:
        match = re.search(r'^'+key+r':\s*[\'"]?([^\s\'"#]+)', chart, re.M)
        if not match or match[1] != expected:
            raise ValueError('chart must be longhorn 1.7.2 / app v1.7.2')


def check_nodes(items, names):
    chosen = {n['metadata']['name'] for n in items if n['metadata'].get('labels', {}).get(LABEL) == 'true'}
    if chosen != set(names) or len(names) != 2:
        raise ValueError('exactly the reviewed primary and gnb-node must carry netlabs5g.io/storage=true')
    roles = set()
    for node in items:
        if node['metadata']['name'] not in names:
            continue
        role = node['metadata']['labels'].get('netlabs5g.io/role')
        if role not in ('primary', 'gnb-node'):
            raise ValueError('storage node role must be primary or gnb-node; voter forbidden')
        roles.add(role)
        if not any(c['type'] == 'Ready' and c['status'] == 'True' for c in node.get('status', {}).get('conditions', [])):
            raise ValueError('storage nodes must be Ready')
    if roles != {'primary', 'gnb-node'}:
        raise ValueError('initial storage pair must contain one primary and one gnb-node')


def longhorn_node_ready(node):
    """Longhorn 1.7 stores node conditions as a list (older releases used a map keyed by type)."""
    conditions = node.get('status', {}).get('conditions') or []
    if isinstance(conditions, dict):
        return conditions.get('Ready', {}).get('status') == 'True'
    return any(c.get('type') == 'Ready' and c.get('status') == 'True' for c in conditions)


def wait_longhorn_node_ready(k, name, timeout=300):
    deadline = time.monotonic() + timeout
    while True:
        nodes = k.get('nodes.longhorn.io', namespace='longhorn-system')['items']
        if any(n['metadata']['name'] == name and longhorn_node_ready(n) for n in nodes):
            return
        if time.monotonic() > deadline:
            raise ValueError('Longhorn node not Ready: ' + name)
        time.sleep(5)


def node_spec():
    return {'allowScheduling': True, 'tags': [TAG], 'disks': {'netlabs-data': {
        'path': '/var/lib/longhorn', 'diskType': 'filesystem', 'allowScheduling': True,
        'storageReserved': 10 * 1024**3, 'tags': [TAG]}}}


def install(o, k):
    if not o.prerequisites_checked:
        raise ValueError('run prep-longhorn-node.sh --check on BOTH data nodes; then --prerequisites-checked')
    if not o.chart:
        raise ValueError('a locally staged chart is required; no network chart repository is used')
    check_chart(o.chart, o.chart_sha256)
    check_nodes(k.get('nodes')['items'], o.nodes)
    # Refuse to adopt unknown disks/volumes during an existing install.
    crds = k.get('crds')['items']
    if any(c['metadata']['name'] == 'nodes.longhorn.io' for c in crds):
        for node in k.get('nodes.longhorn.io', namespace='longhorn-system')['items']:
            disks = node.get('spec', {}).get('disks', {})
            if disks and (node['metadata']['name'] not in o.nodes or set(disks) != {'netlabs-data'} or any(disks['netlabs-data'].get(key) != value for key, value in node_spec()['disks']['netlabs-data'].items())):
                raise ValueError('existing Longhorn disks differ; review manually rather than overwrite them')
    # Rendering uses only the supplied local archive; never helm repo add/update.
    run('helm', 'template', 'longhorn', str(o.chart), '--namespace', 'longhorn-system',
        '--values', str(BASE/'values.yaml'))
    run('helm', 'upgrade', '--install', 'longhorn', str(o.chart), '--kube-context', o.context,
        '--namespace', 'longhorn-system', '--create-namespace', '--values', str(BASE/'values.yaml'),
        '--wait', '--timeout', '10m')
    for name in o.nodes:
        wait_longhorn_node_ready(k, name)
        k.patch('nodes.longhorn.io', name, {'spec': node_spec()}, 'longhorn-system')
    # Non-data nodes may have an old Node CR. They must never schedule replicas.
    for node in k.get('nodes.longhorn.io', namespace='longhorn-system')['items']:
        if node['metadata']['name'] not in o.nodes:
            k.patch('nodes.longhorn.io', node['metadata']['name'], {'spec': {'allowScheduling': False}}, 'longhorn-system')
    # Explicit requests/limits for chart-managed components; system-managed instance managers
    # use guaranteedInstanceManagerCPU=5 and the per-node rebuild limit from values.yaml.
    for kind, name, container, requests, limits in [
        ('daemonset', 'longhorn-manager', 'longhorn-manager', 'cpu=100m,memory=128Mi', 'cpu=1,memory=512Mi'),
        ('deployment', 'longhorn-driver-deployer', 'longhorn-driver-deployer', 'cpu=20m,memory=64Mi', 'cpu=500m,memory=256Mi'),
        ('deployment', 'longhorn-ui', 'longhorn-ui', 'cpu=20m,memory=64Mi', 'cpu=200m,memory=256Mi')]:
        k.run('-n', 'longhorn-system', 'set', 'resources', kind+'/'+name, '--containers='+container,
              '--requests='+requests, '--limits='+limits)
        k.run('-n', 'longhorn-system', 'rollout', 'status', kind+'/'+name, '--timeout=300s')
    k.run('apply', '--dry-run=server', '-f', str(BASE/'storageclass.yaml'))
    k.run('apply', '-f', str(BASE/'storageclass.yaml'))
    print('Installed. Gate migration on two schedulable disks, a two-replica test volume, and the live checks in 02-storage.md.')


def uninstall(k):
    volumes = k.get('volumes.longhorn.io', namespace='longhorn-system')['items']
    claims = json.loads(k.run('get', 'pvc', '-A', '-o', 'json'))['items']
    pvs = k.get('pv')['items']
    if volumes or any(p['spec'].get('storageClassName') == 'netlabs-replicated' for p in claims) or any(
            p['spec'].get('csi', {}).get('driver') == 'driver.longhorn.io' for p in pvs):
        raise ValueError('uninstall refused: Longhorn volumes/claims/PVs still exist (including Retain data)')
    k.patch('settings.longhorn.io', 'deleting-confirmation-flag', {'value': 'true'}, 'longhorn-system')
    run('helm', 'uninstall', 'longhorn', '--kube-context', k.context, '--namespace', 'longhorn-system', '--wait', '--timeout', '10m')
    print('Uninstalled empty chart installation. CR/CRD cleanup follows chart hooks; no host prerequisites or disk paths are removed by this script.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['install', 'uninstall'])
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--apply', action='store_true')
    mode.add_argument('--dry-run', action='store_true')
    p.add_argument('--context')
    p.add_argument('--chart', type=Path)
    p.add_argument('--chart-sha256')
    p.add_argument('--nodes', nargs=2, default=['core1', 'site-b'])
    p.add_argument('--prerequisites-checked', action='store_true')
    o = p.parse_args()
    print(f'{"APPLY" if o.apply else "PREVIEW"}: {o.action} Longhorn v{VERSION}; context={o.context or "(required for apply)"}; data nodes={o.nodes}')
    print('Host checklist: open-iscsi/iscsid active; nfs-common; iscsi_tcp/dm_crypt/nfs; IET_ multipath blacklist; persistent disk >=25% free.')
    print('Run prep-longhorn-node.sh --role=primary|gnb-node --check locally on each data node. Cloud voter: no storage label/disks/replicas.')
    if not o.apply:
        print('Install: local chart + reviewed SHA256; tag nodes/disks; 2 replicas; local-path stays default. Uninstall refuses ANY retained volume/PV.')
        return
    if not o.context:
        p.error('--context is required for apply')
    k = Cluster(o.context)
    if o.action == 'install':
        install(o, k)
    else:
        uninstall(k)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, tarfile.TarError, subprocess.CalledProcessError):
        sys.exit('Longhorn operation stopped; review prerequisites, staged chart and live state (no payloads logged).')

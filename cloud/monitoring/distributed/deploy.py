#!/usr/bin/env python3
"""Preview/render distributed manifests; apply only with --apply and a checked campus context.

Existing IMS ConfigMaps and all Secrets are preserved. This is a workload migration,
not a replacement for initial site provisioning or the replicated-volume migration.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'cloud/k8s-base'))
import placement

EXPECTED = {'core1': ('primary', '10.202.0.1'), 'site-b': ('gnb-node', '10.202.0.2'),
            'control-plane': ('voter', '10.202.0.3')}
STORAGE = {'open5gs': {'open5gs-mongodb': 'open5gs-mongodb'}, 'ims': {'ims-mysql-data': 'ims-mysql', 'netlabs-smsc-deps': 'netlabs-smsc'},
           'monitoring': {'netlabs5g-ops-deps': 'netlabs5g-ops'}}


def write_artifact(path, content):
    fd, staging = tempfile.mkstemp(prefix='.'+path.name, dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, 'w') as stream:
            stream.write(content)
        os.replace(staging, path)
    finally:
        if os.path.exists(staging):
            os.unlink(staging)


def check_nodes(value, voter=True):
    nodes = {n['metadata']['name']: n for n in value['items']}
    for name, (role, ip) in EXPECTED.items():
        if not voter and role == 'voter' and name not in nodes:
            continue
        node = nodes.get(name, {})
        if node.get('metadata', {}).get('labels', {}).get(placement.ROLE_KEY) != role:
            raise ValueError('distributed role missing/mismatched: '+name)
        addresses = node.get('status', {}).get('addresses', [])
        if not any(a['type'] == 'InternalIP' and a['address'] == ip for a in addresses):
            raise ValueError('distributed mesh InternalIP missing: '+name)
        if not any(c['type'] == 'Ready' and c['status'] == 'True' for c in node.get('status', {}).get('conditions', [])):
            raise ValueError('node is not Ready: '+name)
        if role == 'voter' and {'key': 'netlabs5g.io/voter', 'value': 'true', 'effect': 'NoSchedule'} not in node.get('spec', {}).get('taints', []):
            raise ValueError('voter NoSchedule taint missing: '+name)


def configmap(name, files, namespace='monitoring'):
    return json.dumps({'apiVersion': 'v1', 'kind': 'ConfigMap', 'metadata': {'name': name, 'namespace': namespace},
                       'data': {p.name: p.read_text() for p in files}})+'\n'


def migrated_claims(source):
    """Keep ha-storage's accepted references without changing default render names.

    Never rewrite retained original PVCs (their PV bindings belong to rollback).
    Existing migrated PVCs need no apply. Storage provision/copy/swap remains the
    storage tool's responsibility; this overlay emits workload references only.
    """
    names = {name for claims in STORAGE.values() for name in claims}
    def object_overlay(value):
        if value.get('kind') == 'List':
            value['items'] = [object_overlay(i) for i in value['items'] if i.get('kind') != 'PersistentVolumeClaim']
        def walk(item):
            if isinstance(item, dict):
                pvc = item.get('persistentVolumeClaim', {})
                if pvc.get('claimName') in names:
                    pvc['claimName'] += '-replicated'
                for child in item.values(): walk(child)
            elif isinstance(item, list):
                for child in item: walk(child)
        walk(value)
        return value
    output = []
    for doc in re.split(r'(?m)^---[^\S\n]*(?:\n|$)', source):
        if doc.lstrip().startswith('{'):
            value = json.loads(doc)
            if value.get('kind') != 'PersistentVolumeClaim':
                output.append(json.dumps(object_overlay(value))+'\n')
        elif not re.search(r'^kind: PersistentVolumeClaim\s*$', doc, re.M):
            for name in names:
                doc = re.sub(r'(?<=claimName: )'+re.escape(name)+r'(?=[},\s])', name+'-replicated', doc)
            output.append(doc)
    return '---\n'.join(output)


def check_storage(k, migrated):
    """Apply cannot create empty critical PVCs or undo an accepted storage swap."""
    for namespace, claims in STORAGE.items():
        controllers = json.loads(subprocess.check_output(k+['-n', namespace, 'get', 'deployments,statefulsets', '-o', 'json'], text=True, stderr=subprocess.DEVNULL))['items']
        for original, deployment in claims.items():
            name = original+('-replicated' if migrated else '')
            pvc = json.loads(subprocess.check_output(k+['-n', namespace, 'get', 'pvc', name, '-o', 'json'], text=True, stderr=subprocess.DEVNULL))
            if pvc.get('status', {}).get('phase') != 'Bound' or pvc.get('spec', {}).get('storageClassName') != 'netlabs-replicated':
                raise ValueError('critical PVC must already be Bound on netlabs-replicated: '+namespace+'/'+name)
            matches = [c for c in controllers if c['metadata']['name'] == deployment]
            if len(matches) != 1:
                raise ValueError('expected one critical storage controller: '+namespace+'/'+deployment)
            current, = matches
            references = {v['persistentVolumeClaim']['claimName'] for v in current['spec']['template']['spec'].get('volumes', []) if 'persistentVolumeClaim' in v}
            if name not in references:
                raise ValueError('complete/accept storage migration before workload apply: '+namespace+'/'+deployment)


def bundle(ims_dir, core_manifest=None, cloud=False):
    mon = ROOT/'cloud/monitoring'
    files = {}
    for path in sorted((mon/'manifests').glob('*.yaml')):
        if not cloud and path.name == '50-hub-exporter.yaml':
            continue
        files['monitoring-'+path.name] = placement.render(path.read_text(), 'distributed')
    files['monitoring-light.yaml'] = placement.render((mon/'distributed/light.yaml').read_text(), 'distributed')
    files['monitoring-rebinder.yaml'] = placement.render((mon/'distributed/rebinder.yaml').read_text(), 'distributed')
    files['cm-core-rebinder.json'] = configmap('core-rebinder', [mon/'distributed/rebinder.py'])
    for name in ('20-backend.yaml', '25-cscf.yaml', '30-ims-core.yaml'):
        files['ims-'+name] = placement.render((ims_dir/name).read_text(), 'distributed')
    files['sms.yaml'] = placement.render((ROOT/'cloud/sms/manifests.yaml').read_text(), 'distributed')
    for name, sources, ns in [
        ('netlabs5g-ops-app', [mon/'ops/app.py'], 'monitoring'),
        ('netlabs5g-path-prober', [mon/'path-prober/path_prober.py', ROOT/'ran/site/netprobe.py'], 'monitoring'),
        ('netlabs-smsc-app', [ROOT/'cloud/sms'/n for n in ('smsc.py', 'netlabs_ai.py', 'emergency_broadcast.py')]
         + [ROOT/'cloud/ai/agent/policy.py', ROOT/'ran/site/netprobe.py'], 'ims'),
    ]:
        files['cm-'+name+'.json'] = configmap(name, sources, ns)
    files['sites.json'] = subprocess.check_output([sys.executable, str(mon/'sync-sites.py')], text=True, cwd=ROOT)
    # Recording rules are retained; full Prometheus no longer sends critical alerts.
    files['rules.json'] = configmap('prometheus-rules', [mon/'rules/recording.yml', mon/'rules/campus_host.yml'])
    if core_manifest:
        source = core_manifest.read_text()
        if source.lstrip().startswith('{'):
            value = json.loads(source)
            items = value['items'] if value.get('kind') == 'List' else [value]
            kinds = [item.get('kind') for item in items]
            for item in items:
                item.pop('status', None)
                for key in ('uid', 'resourceVersion', 'creationTimestamp', 'generation', 'managedFields'):
                    item['metadata'].pop(key, None)
                item['metadata'].get('annotations', {}).pop('kubectl.kubernetes.io/last-applied-configuration', None)
            source = json.dumps(value)
        else:
            kinds = re.findall(r'^kind: *(\w+)', source, re.M)
        if not kinds or set(kinds)-{'Deployment', 'StatefulSet', 'PersistentVolumeClaim', 'Service'}:
            raise ValueError('--core-manifest accepts workload/PVC/Service YAML only; preserve live ConfigMaps and Secrets')
        files['open5gs.yaml'] = placement.render(source, 'distributed')
    if cloud:
        # The host relay intentionally survives kubelet/reset/API outages. Do not
        # also start the pod on its loopback port; render relay.yaml separately
        # only for a deliberate later hand-back from the host service.
        files['cm-hub.json'] = configmap('netlabs5g-hub-exporter', [mon/'hub-exporter/hub_exporter.py', ROOT/'ran/site/netprobe.py'])
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--render-dir', type=Path)
    ap.add_argument('--ims-dir', type=Path, default=ROOT/'cloud/ims')
    ap.add_argument('--core-manifest', type=Path, help='reviewed Open5GS workload YAML or kubectl JSON List; no ConfigMaps/Secrets')
    ap.add_argument('--include-cloud', action='store_true', help='also render the cloud hub exporter after the voter has joined')
    ap.add_argument('--accepted-storage-migration', action='store_true', help="retain ha-storage's accepted -replicated references; omit all PVC declarations")
    ap.add_argument('--context', default='campus')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--check-nodes', action='store_true', help='validate distributed node JSON on stdin; read-only')
    args = ap.parse_args()
    if args.check_nodes:
        check_nodes(json.load(sys.stdin))
        print('Distributed node identity checked')
        return
    if not args.render_dir:
        if args.apply:
            ap.error('--apply requires --render-dir for reviewable artifacts')
        print('PREVIEW: render IMS, SMSC, Ops, light alerts and primary monitoring. Existing ConfigMaps/Secrets for IMS and auth stay in place.')
        print('Migrate PVCs first. Use --render-dir DIR; review it; then repeat with --apply. Cloud pods require --include-cloud after voter join.')
        return
    if args.apply and os.geteuid() != 0:
        ap.error('--apply must run as root on a prepared cluster node with the campus kubeconfig')
    os.environ['PLACEMENT'] = 'distributed'
    files = bundle(args.ims_dir, args.core_manifest, args.include_cloud)
    if args.accepted_storage_migration:
        files = {name: migrated_claims(content) for name, content in files.items()}
    args.render_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    args.render_dir.chmod(0o700)
    # Explicit file list: never apply unrelated/stale files left in an output directory.
    for name, content in files.items():
        path = args.render_dir/name
        write_artifact(path, content)
    print('Rendered '+str(len(files))+' artifacts to '+str(args.render_dir))
    if not args.apply:
        return
    k = ['kubectl', '--context', args.context, '--request-timeout=20s']
    result = subprocess.check_output(k+['get', 'nodes', '-o', 'json'], text=True)
    check_nodes(json.loads(result), voter=args.include_cloud)
    check_storage(k, args.accepted_storage_migration)
    # No writes until every resource passes API validation (including immutable PVCs).
    for name in files:
        subprocess.run(k+['apply', '--dry-run=server', '-f', str(args.render_dir/name)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for name in files:
        subprocess.run(k+['apply', '-f', str(args.render_dir/name)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('Applied. Run rollout checks and the gated failover drill; apply success is not a service recovery result.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, subprocess.CalledProcessError) as exc:
        # Never echo server errors which might contain an object with credentials.
        print(str(exc) if isinstance(exc, ValueError) else 'kubectl/render command failed; inspect locally without logging credentials', file=sys.stderr)
        sys.exit(1)

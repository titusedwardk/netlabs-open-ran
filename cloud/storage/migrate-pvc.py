#!/usr/bin/env python3
"""Quiesced local-path -> Longhorn migration, with retained source and explicit rollback."""
import argparse
import copy
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parent
PLAN = json.loads((BASE/'pvc-plan.json').read_text())
BACKUP = BASE.parent/'backup'
SC = PLAN['destination_storage_class']
# Every file is hashed, including small files. Only aggregate metadata/hashes leave the pod.
# Root metadata, hardlinks, symlinks and xattrs are covered; no filenames/content are logged.
VERIFY = r'''
import hashlib,json,os,stat,sys
from pathlib import Path
root=Path(sys.argv[1]); digest=hashlib.sha256(); files=0; size=0; inodes={}
paths=[root]
def fail(error): raise error
for base,dirs,names in os.walk(root,followlinks=False,onerror=fail):
    dirs.sort(); paths.extend(Path(base)/n for n in sorted(dirs+names))
for p in sorted(paths,key=lambda p:str(p.relative_to(root))):
    s=p.lstat(); rel=str(p.relative_to(root)); row=[rel,stat.S_IFMT(s.st_mode),stat.S_IMODE(s.st_mode),s.st_uid,s.st_gid]
    attrs={n:os.getxattr(p,n,follow_symlinks=False).hex() for n in sorted(os.listxattr(p,follow_symlinks=False))}
    row.append(attrs)
    if stat.S_ISLNK(s.st_mode): row.append(os.readlink(p))
    elif stat.S_ISREG(s.st_mode):
        files+=1; size+=s.st_size; h=hashlib.sha256()
        with p.open('rb') as f:
            for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
        inode=(s.st_dev,s.st_ino); row.extend([s.st_size,h.hexdigest(),inodes.setdefault(inode,rel)])
    elif not stat.S_ISDIR(s.st_mode): raise SystemExit('unsupported special file in data volume')
    digest.update(json.dumps(row,sort_keys=True,separators=(',',':')).encode()+b'\n')
print(json.dumps({'files':files,'bytes':size,'tree_sha256':digest.hexdigest()},sort_keys=True))
'''


class Cluster:
    def __init__(self, context):
        self.context = context

    def run(self, *args, data=None):
        timeout = '0' if any(a in args for a in ('exec', 'wait', 'rollout')) else '60s'
        return subprocess.run(['kubectl', '--context', self.context, '--request-timeout='+timeout, *args],
                              input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout

    def get(self, kind, name=None, ns=None):
        return json.loads(self.run(*(['-n', ns] if ns else []), 'get', kind, *([name] if name else []), '-o', 'json'))

    def merge(self, kind, name, patch, ns=None):
        self.run(*(['-n', ns] if ns else []), 'patch', kind, name, '--type=merge', '-p', json.dumps(patch))

    def create(self, obj):
        self.run('create', '-f', '-', data=json.dumps(obj).encode())


def persist(path, state):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_name(path.name+'.tmp')
    # O_EXCL and no symlink following; state is content-free but kept private.
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(state, stream, indent=2, sort_keys=True); stream.write('\n')
            stream.flush(); os.fsync(stream.fileno())
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def source_node(pv):
    spec = pv['spec']
    if not ('hostPath' in spec or 'local' in spec):
        raise ValueError('source PV is not node-local')
    terms = spec.get('nodeAffinity', {}).get('required', {}).get('nodeSelectorTerms', [])
    nodes = set()
    for term in terms:
        expressions = [e for e in term.get('matchExpressions', []) if e.get('key') == 'kubernetes.io/hostname' and e.get('operator') == 'In']
        if len(expressions) != 1 or len(expressions[0].get('values', [])) != 1:
            raise ValueError('every source PV affinity term must restrict a single hostname')
        nodes.update(expressions[0]['values'])
    if len(nodes) != 1:
        raise ValueError('source PV must bind exactly one node')
    return nodes.pop()


def helper(row, state, image):
    return {'apiVersion': 'v1', 'kind': 'Pod', 'metadata': {'name': state['helper'], 'namespace': row['namespace'],
        'labels': {'netlabs5g.io/migration': state['id']}}, 'spec': {
        'automountServiceAccountToken': False, 'restartPolicy': 'Never', 'activeDeadlineSeconds': 14400,
        'nodeSelector': {'kubernetes.io/hostname': state['node']},
        'tolerations': [{'key': 'node-role.kubernetes.io/control-plane', 'operator': 'Exists', 'effect': 'NoSchedule'}],
        'containers': [{'name': 'copy', 'image': image, 'command': ['python3', '-c', 'import time;time.sleep(14400)'],
            'resources': {'requests': {'cpu': '50m', 'memory': '64Mi'}, 'limits': {'cpu': '1', 'memory': '256Mi'}},
            'securityContext': {'runAsUser': 0, 'allowPrivilegeEscalation': False,
                'capabilities': {'drop': ['ALL'], 'add': ['CHOWN', 'DAC_OVERRIDE', 'FOWNER', 'FSETID', 'SETFCAP']}},
            'volumeMounts': [{'name': 'source', 'mountPath': '/source', 'readOnly': True},
                             {'name': 'target', 'mountPath': '/target'}]}],
        'volumes': [{'name': 'source', 'persistentVolumeClaim': {'claimName': row['claim'], 'readOnly': True}},
                    {'name': 'target', 'persistentVolumeClaim': {'claimName': state['target']}}]}}


def ref(deploy, ns):
    return {'namespace': ns, 'name': deploy['metadata']['name'], 'uid': deploy['metadata']['uid'],
            'replicas': deploy['spec'].get('replicas', 1)}


def inventory(k):
    controllers = {}
    crons = []
    for ns in PLAN['writer_namespaces']:
        # Unknown non-Deployment controllers can race a stopped application. Refuse them.
        for kind in ('statefulsets', 'daemonsets'):
            if k.get(kind, ns=ns)['items']:
                raise ValueError('non-Deployment writer controller found; review quiesce plan')
        for d in k.get('deployments', ns=ns)['items']:
            controllers[(ns, d['metadata']['name'])] = ref(d, ns)
    for row in PLAN['writer_deployments']:
        d = k.get('deployment', row['name'], row['namespace'])
        controllers[(row['namespace'], row['name'])] = ref(d, row['namespace'])
    # Suspend scheduled backups/writers before stopping apps. Active Jobs must finish first.
    for ns in set(PLAN['writer_namespaces']) | {r['namespace'] for r in PLAN['writer_deployments']}:
        for job in k.get('jobs', ns=ns)['items']:
            status = job.get('status', {})
            finished = any(c.get('type') in ('Complete', 'Failed') and c.get('status') == 'True' for c in status.get('conditions', []))
            if status.get('active', 0) or not (finished or status.get('completionTime')):
                raise ValueError('active/pending Job found; wait/stop it before migration')
        if k.get('hpa', ns=ns)['items']:
            raise ValueError('autoscaler found; disable autoscalers for the maintenance window')
        for cron in k.get('cronjobs', ns=ns)['items']:
            crons.append({'namespace': ns, 'name': cron['metadata']['name'], 'uid': cron['metadata']['uid'],
                          'suspend': cron['spec'].get('suspend', False)})
    return sorted(controllers.values(), key=lambda d: (d['namespace'], d['name'])), crons


def check_inventory(k, state):
    current, crons = inventory(k)
    def identities(rows):
        return {(r['namespace'], r['name'], r['uid']) for r in rows}
    if identities(current) != identities(state['controllers']) or identities(crons) != identities(state['crons']):
        raise ValueError('writer/controller inventory changed; manual maintenance review required')


def scale(k, row, replicas, wait=True):
    # 13 Nov 2026 live: right after the claim swap the Deployment controller bumps resourceVersion,
    # so an optimistic scale can conflict. Re-read (uid re-checked) and retry on conflict only.
    for attempt in range(6):
        live = k.get('deployment', row['name'], row['namespace'])
        if live['metadata']['uid'] != row['uid']:
            raise ValueError('workload was recreated; refusing to scale replacement')
        try:
            k.run('-n', row['namespace'], 'scale', 'deployment/'+row['name'], '--replicas='+str(replicas),
                  '--resource-version='+live['metadata']['resourceVersion'])
            break
        except subprocess.CalledProcessError as e:
            # API conflict ("has been modified") or kubectl's own scale precondition
            # ("Expected resource version to be X, was Y"); both mean re-read and retry.
            err = e.stderr or b''
            if attempt == 5 or not (b'has been modified' in err or b'Expected resource version' in err):
                raise
            time.sleep(2)
    if not wait:
        return
    if replicas:
        k.run('-n', row['namespace'], 'rollout', 'status', 'deployment/'+row['name'], '--timeout=600s')
    else:
        wait_stopped(k, row, live)


def wait_stopped(k, row, live=None):
    live = live or k.get('deployment', row['name'], row['namespace'])
    selector = live['spec']['selector']
    if selector.get('matchExpressions'):
        raise ValueError('expression selectors require manual quiesce review')
    labels = ','.join(a+'='+b for a, b in sorted(selector['matchLabels'].items()))
    k.run('-n', row['namespace'], 'wait', '--for=delete', 'pods', '-l', labels, '--timeout=300s')


def target_controller(state):
    return next(c for c in state['controllers'] if c['namespace'] == state['row']['namespace'] and c['name'] == state['row']['deployment'])


def stop_writers(k, state, stop_database=False):
    for cron in state['crons']:
        live = k.get('cronjob', cron['name'], cron['namespace'])
        if live['metadata']['uid'] != cron['uid']:
            raise ValueError('CronJob was recreated')
        k.merge('cronjob', cron['name'], {'metadata': {'resourceVersion': live['metadata']['resourceVersion']},
                                        'spec': {'suspend': True}}, cron['namespace'])
    dbs = {(d['namespace'], d['name']) for d in PLAN['databases']}
    writers = [c for c in state['controllers'] if (c['namespace'], c['name']) not in dbs]
    # Scale every writer to 0 first, then wait: pods terminate in parallel (13 Nov 2026 live:
    # one-at-a-time stop of 27 Deployments took ~8 min of core outage).
    for controller in writers:
        scale(k, controller, 0, wait=False)
    for controller in writers:
        wait_stopped(k, controller)
    check_inventory(k, state)  # catches a Job started at the suspend boundary
    assert_quiesced(k, state)
    if stop_database and state['row']['verify'] != 'files':
        scale(k, target_controller(state), 0)


def assert_quiesced(k, state, timeout=600, interval=5):
    """Wait for writer pods that are already terminating; fail at once on a live (not terminating) writer.
    13 Nov 2026 live: scale-to-zero returns while the last pod still runs its grace period."""
    deadline = time.monotonic() + timeout
    while True:
        live, terminating = _unquiesced(k, state)
        if live:
            raise ValueError('unquiesced/standalone writer pod found; stop it before continuing')
        if not terminating:
            return
        if time.monotonic() > deadline:
            raise ValueError('writer pods still terminating after the quiesce timeout')
        time.sleep(interval)


def _unquiesced(k, state):
    db_selectors = {}
    for db in PLAN['databases']:
        d = k.get('deployment', db['name'], db['namespace'])
        selector = d['spec']['selector']
        if selector.get('matchExpressions'):
            raise ValueError('database expression selectors require manual review')
        db_selectors.setdefault(db['namespace'], []).append(selector['matchLabels'])
    # Whole writer namespaces: any non-database pod is a writer. Namespaces that only host listed
    # writer Deployments (monitoring: netlabs5g-ops): only those Deployments' pods count, so the
    # monitoring stack beside them is not a writer (13 Nov 2026 live false positive).
    whole = set(PLAN['writer_namespaces'])
    writer_selectors = {}
    for row in PLAN['writer_deployments']:
        if row['namespace'] in whole:
            continue
        selector = k.get('deployment', row['name'], row['namespace'])['spec']['selector']
        if selector.get('matchExpressions') or not selector.get('matchLabels'):
            raise ValueError('writer Deployment selectors must be plain matchLabels')
        writer_selectors.setdefault(row['namespace'], []).append(selector['matchLabels'])
    live, terminating = [], []
    for ns in {c['namespace'] for c in state['controllers']}:
        for pod in k.get('pods', ns=ns)['items']:
            if pod.get('status', {}).get('phase') in ('Succeeded', 'Failed'):
                continue
            labels = pod['metadata'].get('labels', {})
            if ns not in whole and not any(all(labels.get(key) == value for key, value in sel.items())
                                           for sel in writer_selectors.get(ns, [])):
                continue
            is_db = any(all(labels.get(key) == value for key, value in selector.items()) for selector in db_selectors.get(ns, []))
            is_helper = (pod['metadata']['name'] == state['helper'] and labels.get('netlabs5g.io/migration') == state['id'])
            if not is_db and not is_helper:
                (terminating if pod['metadata'].get('deletionTimestamp') else live).append(pod['metadata']['name'])
    return live, terminating


def assert_unused(k, ns, claims):
    for pod in k.get('pods', ns=ns)['items']:
        if pod.get('status', {}).get('phase') in ('Succeeded', 'Failed'):
            continue
        if any(v.get('persistentVolumeClaim', {}).get('claimName') in claims for v in pod['spec'].get('volumes', [])):
            raise ValueError('claim still mounted by a consumer (including terminating pods)')


def counts(k, row):
    if row['verify'] == 'files':
        return None
    prefix = ['-n', row['namespace'], 'exec', '-i', 'deploy/'+row['deployment'], '--']
    if row['verify'] == 'mongo':
        code = (BACKUP/'mongo-counts.js').read_text()
        data = k.run(*prefix, 'sh', '-c', 'if command -v mongosh >/dev/null; then exec mongosh --quiet --eval "$1"; else exec mongo --quiet --eval "$1"; fi', 'counts', code)
        value = json.loads(data)
        if 'subscribers' not in value['databases']['open5gs']:
            raise ValueError('MongoDB subscriber count absent')
        return value['databases']
    raw = k.run(*prefix, 'bash', '-s', data=(BACKUP/'mysql-counts.sh').read_bytes()).decode()
    result = {}
    for line in raw.splitlines():
        name, count = line.split('\t')
        if name in result or not re.fullmatch(r'[A-Za-z0-9_]+', name) or not count.isdigit():
            raise ValueError('invalid/duplicate MySQL table count')
        result[name] = int(count)
    if not result:
        raise ValueError('PyHSS table counts absent')
    return result


def swap(k, row, uid, old, new):
    # A single optimistic JSON Patch changes every matching volume reference in one workload.
    # PVC/PV identity is never renamed or rebound; original claim/PV remains intact.
    live = k.get('deployment', row['deployment'], row['namespace'])
    if live['metadata']['uid'] != uid or live['spec'].get('replicas', 1) != 0:
        raise ValueError('workload changed or is not stopped at claim swap')
    original = live['spec']['template']['spec']['volumes']
    volumes = copy.deepcopy(original)
    changed = 0
    for v in volumes:
        claim = v.get('persistentVolumeClaim', {})
        if claim.get('claimName') == old:
            claim['claimName'] = new; changed += 1
    if not changed or any(v.get('persistentVolumeClaim', {}).get('claimName') == new for v in original):
        raise ValueError('unexpected live claim references; refusing swap')
    patch = [{'op': 'test', 'path': '/metadata/resourceVersion', 'value': live['metadata']['resourceVersion']},
             {'op': 'test', 'path': '/spec/replicas', 'value': 0},
             {'op': 'test', 'path': '/spec/template/spec/volumes', 'value': original},
             {'op': 'replace', 'path': '/spec/template/spec/volumes', 'value': volumes}]
    k.run('-n', row['namespace'], 'patch', 'deployment', row['deployment'], '--type=json', '-p', json.dumps(patch))


def check_replicas(k, pvc):
    pv = k.get('pv', pvc['spec']['volumeName'])
    csi = pv['spec'].get('csi', {})
    if csi.get('driver') != 'driver.longhorn.io':
        raise ValueError('destination is not Longhorn')
    volume = k.get('volumes.longhorn.io', csi['volumeHandle'], 'longhorn-system')
    if volume['spec'].get('numberOfReplicas') != 2 or volume['status'].get('robustness') != 'healthy':
        raise ValueError('Longhorn volume must have two healthy replicas before swap')
    replicas = [r for r in k.get('replicas.longhorn.io', ns='longhorn-system')['items']
                if r['spec'].get('volumeName') == csi['volumeHandle'] and not r['spec'].get('failedAt')]
    locations = set()
    for replica in replicas:
        spec = replica['spec']; node = spec.get('nodeID')
        if not node or not spec.get('diskID'):
            continue
        labels = k.get('node', node)['metadata'].get('labels', {})
        if labels.get('netlabs5g.io/storage') != 'true' or labels.get('netlabs5g.io/role') not in ('primary', 'gnb-node'):
            raise ValueError('replica on non-storage/voter node')
        locations.add(node)
    if len(locations) != 2:
        raise ValueError('replicas are not on two distinct eligible nodes')
    return pv['metadata']['name']


def cleanup(k, state):
    # Never delete an unrelated pod with a colliding name.
    pods = k.get('pods', ns=state['row']['namespace'])['items']
    for pod in pods:
        if pod['metadata']['name'] == state['helper']:
            if pod['metadata'].get('labels', {}).get('netlabs5g.io/migration') != state['id']:
                raise ValueError('helper name occupied by unrelated pod')
            k.run('-n', state['row']['namespace'], 'delete', 'pod', state['helper'], '--wait=true', '--timeout=180s')


def resume(k, state):
    # Databases first; application writers and CronJobs only after verification passed.
    target = target_controller(state)
    scale(k, target, state['resume_replicas'])
    for attempt in range(30):
        try:
            observed = counts(k, state['row'])
            break
        except (subprocess.CalledProcessError, ValueError):
            if attempt == 29:
                raise ValueError('database counts unavailable after startup; writers remain stopped')
            time.sleep(2)
    if observed != state['counts']:
        raise ValueError('logical record counts differ; writers remain stopped; use rollback')
    stuck = start_all(k, [c for c in state['controllers'] if c != target])
    for cron in state['crons']:
        k.merge('cronjob', cron['name'], {'spec': {'suspend': cron['suspend']}}, cron['namespace'])
    if stuck:
        raise ValueError('writers restored but not ready: '+', '.join(stuck))


def start_all(k, rows):
    """Scale every writer back first, then wait. NFs depend on each other: 13 Nov 2026 live, the SMF
    aborted until the UPF existed (headless open5gs-upf-pfcp has no DNS name at 0 replicas), and a
    one-at-a-time alphabetical resume waited on the SMF before ever starting the UPF."""
    for row in rows:
        scale(k, row, row['replicas'], wait=False)
    stuck = []
    for row in rows:
        if row['replicas']:
            try:
                k.run('-n', row['namespace'], 'rollout', 'status', 'deployment/'+row['name'], '--timeout=600s')
            except subprocess.CalledProcessError:
                stuck.append(row['namespace']+'/'+row['name'])
    return stuck


def migrate(k, o, path):
    row = PLAN['move'][o.workload]; ns = row['namespace']
    # Any unfinished record means writers may still be stopped: inventory would capture replicas=0
    # and "resume" the core to zero. Finish or roll that migration back first.
    for other in sorted(path.parent.glob('*.json')):
        if json.loads(other.read_text()).get('phase') not in ('complete', 'rolled-back'):
            raise ValueError('unfinished migration record '+other.name+'; roll it back (--rollback --apply) first')
    if path.exists():
        if json.loads(path.read_text()).get('phase') != 'rolled-back':
            raise ValueError('migration record already exists; never overwrite it')
        kept = path.with_name(o.workload+'.rolled-back-'+time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())+'.json')
        if kept.exists():
            raise ValueError('archive name collision; retry in a second')
        path.rename(kept)
        print('Archived the rolled-back record as '+kept.name+'; starting a fresh migration.')
    controllers, crons = inventory(k)
    deploy = k.get('deployment', row['deployment'], ns)
    if deploy['spec'].get('replicas', 1) != 1:
        raise ValueError('reviewed target must have exactly one running replica')
    mounted = {v.get('persistentVolumeClaim', {}).get('claimName') for v in deploy['spec']['template']['spec'].get('volumes', [])}
    if row['claim'] not in mounted or mounted - {None, row['claim']}:
        raise ValueError('target PVC inventory differs from reviewed plan')
    pvc = k.get('pvc', row['claim'], ns)
    if pvc.get('status', {}).get('phase') != 'Bound' or pvc['spec'].get('storageClassName') != 'local-path':
        raise ValueError('source must be a Bound local-path claim')
    if pvc['spec'].get('volumeMode', 'Filesystem') != 'Filesystem' or pvc['spec'].get('accessModes') != ['ReadWriteOnce']:
        raise ValueError('only filesystem ReadWriteOnce migration is supported')
    pv = k.get('pv', pvc['spec']['volumeName']); node = source_node(pv)
    sc = k.get('storageclass', SC)
    if sc['provisioner'] != 'driver.longhorn.io' or sc['parameters'].get('numberOfReplicas') != '2' or any(
            sc['parameters'].get(key) != 'netlabs5g-storage' for key in ('nodeSelector', 'diskSelector')):
        raise ValueError('destination class differs from reviewed two-replica tagged class')
    target = row['claim']+'-replicated'
    # Read before first mutation; never adopt/reuse an existing destination.
    if any(p['metadata']['name'] == target for p in k.get('pvc', ns=ns)['items']):
        raise ValueError('destination claim already exists')
    state = {'schema': 1, 'context': o.context, 'workload': o.workload, 'row': row, 'id': hashlib.sha256(
        (deploy['metadata']['uid']+pvc['metadata']['uid']).encode()).hexdigest()[:12],
        'controllers': controllers, 'crons': crons, 'resume_replicas': 1, 'counts': None,
        'source_pv': pv['metadata']['name'], 'source_uid': pvc['metadata']['uid'], 'node': node,
        'target': target, 'phase': 'planned', 'helper': 'storage-copy-'+o.workload}
    persist(path, state)
    k.merge('pv', state['source_pv'], {'spec': {'persistentVolumeReclaimPolicy': 'Retain'}})
    stop_writers(k, state)
    state['counts'] = counts(k, row); state['phase'] = 'quiesced'; persist(path, state)
    scale(k, target_controller(state), 0)
    assert_unused(k, ns, {row['claim']})
    spec = {key: copy.deepcopy(pvc['spec'][key]) for key in ('accessModes', 'resources', 'volumeMode') if key in pvc['spec']}
    spec['storageClassName'] = SC
    k.create({'apiVersion': 'v1', 'kind': 'PersistentVolumeClaim', 'metadata': {'name': target, 'namespace': ns,
        'labels': {'netlabs5g.io/migration': state['id']}}, 'spec': spec})
    k.create(helper(row, state, o.helper_image))
    k.run('-n', ns, 'wait', '--for=condition=Ready', 'pod/'+state['helper'], '--timeout=600s')
    dest = k.get('pvc', target, ns)
    state['target_uid'] = dest['metadata']['uid']; state['phase'] = 'copying'; persist(path, state)
    k.run('-n', ns, 'exec', state['helper'], '--', 'rsync', '--version')
    # Both mounts are in one helper on the source node. Longhorn transports its replicas over mesh;
    # no rsync listener, SSH transport, privilege pod, or API-stream deadlock is required.
    k.run('-n', ns, 'exec', state['helper'], '--', 'rsync', '-aHAXS', '--numeric-ids', '--checksum', '--delete', '/source/', '/target/')
    summaries = [json.loads(k.run('-n', ns, 'exec', state['helper'], '--', 'python3', '-c', VERIFY, mount)) for mount in ('/source', '/target')]
    if summaries[0] != summaries[1]:
        raise ValueError('full file/ownership/link/xattr checksum mismatch; source retained')
    state['verification'] = summaries[0]
    state['target_pv'] = check_replicas(k, dest)
    k.merge('pv', state['target_pv'], {'spec': {'persistentVolumeReclaimPolicy': 'Retain'}})
    state['phase'] = 'verified'; persist(path, state)
    cleanup(k, state)
    assert_unused(k, ns, {row['claim'], target})
    check_inventory(k, state)
    # Save intent before swap, so interruption after the atomic patch is recoverable.
    if k.get('pvc', target, ns)['metadata']['uid'] != state['target_uid']:
        raise ValueError('destination claim was replaced after copy')
    state['phase'] = 'swap-intent'; persist(path, state)
    swap(k, row, target_controller(state)['uid'], row['claim'], target)
    state['phase'] = 'swapped'; persist(path, state)
    resume(k, state)
    state['phase'] = 'complete'; persist(path, state)
    print('PASS: full checksums and record counts match; workload uses '+target+'. Original PVC/PV retained. Keep rollback record privately.')


def resume_forward(k, o, path):
    """Finish a run that stopped after the verified, persisted claim swap (phase 'swapped')."""
    state = json.loads(path.read_text())
    if state['context'] != o.context or state['workload'] != o.workload or state['row'] != PLAN['move'][o.workload]:
        raise ValueError('resume context/workload/plan mismatch')
    if state['phase'] == 'complete':
        print('Already complete.'); return
    if state['phase'] != 'swapped':
        raise ValueError('resume is only for phase swapped (copy verified, claim swapped); use --rollback')
    row = state['row']; ns = row['namespace']
    live = k.get('deployment', row['deployment'], ns)
    claims = {v.get('persistentVolumeClaim', {}).get('claimName') for v in live['spec']['template']['spec'].get('volumes', [])}
    if state['target'] not in claims or row['claim'] in claims:
        raise ValueError('workload does not reference only the verified destination claim')
    if k.get('pvc', state['target'], ns)['metadata']['uid'] != state['target_uid']:
        raise ValueError('destination claim was replaced after copy')
    check_inventory(k, state)
    resume(k, state)
    state['phase'] = 'complete'; persist(path, state)
    print('PASS (resumed): record counts match; workload uses '+state['target']+'. Original PVC/PV retained.')


def rollback(k, o, path):
    state = json.loads(path.read_text())
    if state['context'] != o.context or state['workload'] != o.workload or state['row'] != PLAN['move'][o.workload]:
        raise ValueError('rollback context/workload/plan mismatch')
    if state['phase'] == 'rolled-back':
        print('Already rolled back; destination retained.'); return
    if state['phase'] in ('swap-intent', 'swapped', 'complete') and not o.discard_destination_writes:
        raise ValueError('rollback after swap may lose newer writes; require --discard-destination-writes after backup/review')
    row = state['row']; ns = row['namespace']
    old = k.get('pvc', row['claim'], ns)
    if old['metadata']['uid'] != state['source_uid'] or old['spec']['volumeName'] != state['source_pv'] or old['status']['phase'] != 'Bound':
        raise ValueError('retained source binding changed; manual recovery required')
    check_inventory(k, state)
    stop_writers(k, state, stop_database=True)
    scale(k, target_controller(state), 0)
    cleanup(k, state)
    assert_unused(k, ns, {row['claim'], state['target']})
    live = k.get('deployment', row['deployment'], ns)
    claims = {v.get('persistentVolumeClaim', {}).get('claimName') for v in live['spec']['template']['spec']['volumes']}
    if state['target'] in claims:
        swap(k, row, target_controller(state)['uid'], state['target'], row['claim'])
    elif row['claim'] not in claims:
        raise ValueError('workload claim references drifted; manual review required')
    # A failure before baseline capture has not touched source data. Keep writers stopped
    # unless a baseline can be established against the original database after restart.
    if state['phase'] == 'planned':
        scale(k, target_controller(state), state['resume_replicas'])
        state['counts'] = counts(k, row)
    resume(k, state)
    state['phase'] = 'rolled-back'; persist(path, state)
    print('Rolled back to retained source. Destination PVC/PV retained; no data deleted.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('workload', choices=PLAN['move'])
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--apply', action='store_true'); mode.add_argument('--dry-run', action='store_true')
    p.add_argument('--context')
    p.add_argument('--helper-image', help='locally staged image@sha256 with Python3 and rsync >=3.2, ACL/xattr support')
    p.add_argument('--writers-fenced', action='store_true', help='maintenance window: external writes/autoscalers/GitOps fenced')
    p.add_argument('--rollback', action='store_true')
    p.add_argument('--resume', action='store_true', help='finish a run that stopped after the verified claim swap')
    p.add_argument('--discard-destination-writes', action='store_true')
    p.add_argument('--state-dir', type=Path, default=Path('.storage-migrations'))
    o = p.parse_args()
    row = PLAN['move'][o.workload]
    print(f'{"APPLY" if o.apply else "PREVIEW"}: {row["namespace"]}/{row["claim"]} -> {row["claim"]}-replicated ({SC}); rollback={o.rollback}')
    print('Retain source -> suspend CronJobs/stop writers -> record counts -> stop target -> rsync -aHAXS -> all-file SHA256 -> atomic workload claim patch -> counts -> resume.')
    if not o.apply:
        print('Preview is offline. Apply requires explicit context, writers fenced, and digest-pinned helper image. Originals are never deleted.'); return
    if not o.context or not o.writers_fenced:
        p.error('--context and --writers-fenced required for apply (fence external writes, GitOps and autoscalers)')
    if o.rollback and o.resume:
        p.error('--rollback and --resume are exclusive')
    if not (o.rollback or o.resume) and not re.fullmatch(r'[^\s]+@sha256:[0-9a-f]{64}', o.helper_image or ''):
        p.error('--helper-image must be digest-pinned and already staged on the source node')
    o.state_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    if o.state_dir.is_symlink():
        raise ValueError('symlink state directory forbidden')
    # One lock for all claims: shared writers must never be migrated concurrently.
    with (o.state_dir/'.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        path = o.state_dir/(o.workload+'.json'); k = Cluster(o.context)
        if o.rollback:
            rollback(k, o, path)
        elif o.resume:
            resume_forward(k, o, path)
        else:
            migrate(k, o, path)


if __name__ == '__main__':
    try:
        main()
    except ValueError as e:
        # ValueError texts are fixed strings (no payloads); show why it stopped.
        sys.exit('Migration stopped: '+str(e)+'. Original PVC/PV retained; writers may be stopped. Review private state and use --rollback --apply.')
    except (RuntimeError, OSError, KeyError, StopIteration, subprocess.CalledProcessError) as e:
        sys.exit('Migration stopped ('+type(e).__name__+'). Original PVC/PV retained; writers may be stopped. Review private state and use --rollback --apply. No payloads logged.')

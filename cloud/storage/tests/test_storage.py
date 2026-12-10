"""Offline migration fault injection and Longhorn configuration contracts."""
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import types
import unittest
from unittest import mock

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


m = load('storage_migration', BASE/'migrate-pvc.py')
lh = load('longhorn_manage', BASE/'longhorn/manage.py')
drill = load('storage_drill', BASE/'failover-drill.py')
IMAGE = 'local/helper@sha256:'+'a'*64


def controller(name, claim=None):
    return {'metadata': {'name': name, 'uid': name+'-uid', 'resourceVersion': '7'}, 'spec': {
        'replicas': 1, 'selector': {'matchLabels': {'app': name}},
        'template': {'spec': {'containers': [{'name': 'app', 'env': [{'name': 'PRIVATE', 'value': 'do-not-persist'}]}],
            'volumes': [{'name': 'data', 'persistentVolumeClaim': {'claimName': claim}}] if claim else []}}}}


class FakeCluster:
    def __init__(self, workload='mongodb'):
        self.events = []
        self.row = m.PLAN['move'][workload]
        self.ns = self.row['namespace']
        self.deploys = {
            ('open5gs', 'open5gs-mongodb'): controller('open5gs-mongodb', 'open5gs-mongodb'),
            ('open5gs', 'open5gs-amf'): controller('open5gs-amf'),
            ('ims', 'ims-mysql'): controller('ims-mysql', 'ims-mysql-data'),
            ('ims', 'netlabs-smsc'): controller('netlabs-smsc', 'netlabs-smsc-deps'),
            ('monitoring', 'netlabs5g-ops'): controller('netlabs5g-ops', 'netlabs5g-ops-deps')}
        self.claims = {(self.ns, self.row['claim']): {'metadata': {'name': self.row['claim'], 'uid': 'old-uid'},
            'status': {'phase': 'Bound'}, 'spec': {'volumeName': 'old-pv', 'storageClassName': 'local-path',
            'resources': {'requests': {'storage': '2Gi'}}, 'accessModes': ['ReadWriteOnce']}}}
        self.pods = []
        self.cron_suspended = False
        self.corrupt = False
        self.count_changed = False
        self.healthy = True
        self.fail_copy = False
        self.extra_pod = False

    def get(self, kind, name=None, ns=None):
        if kind == 'deployment':
            return copy.deepcopy(self.deploys[(ns, name)])
        if kind == 'deployments':
            return {'items': [copy.deepcopy(d) for (n, _), d in self.deploys.items() if n == ns]}
        if kind in ('statefulsets', 'daemonsets', 'jobs', 'hpa'):
            return {'items': []}
        if kind == 'cronjobs':
            return {'items': [self.get('cronjob', 'nightly', ns)] if ns == 'ims' else []}
        if kind == 'cronjob':
            return {'metadata': {'name': 'nightly', 'uid': 'cron-uid', 'resourceVersion': '4'}, 'spec': {'suspend': self.cron_suspended}}
        if kind == 'pods':
            items = [copy.deepcopy(p) for p in self.pods if p['metadata']['namespace'] == ns]
            if self.extra_pod:
                items.append({'metadata': {'name': 'stray', 'namespace': ns}, 'spec': {'volumes': [
                    {'persistentVolumeClaim': {'claimName': self.row['claim']}}]}, 'status': {'phase': 'Running'}})
            return {'items': items}
        if kind == 'pvc':
            if name:
                return copy.deepcopy(self.claims[(ns, name)])
            return {'items': [copy.deepcopy(p) for (n, _), p in self.claims.items() if n == ns]}
        if kind == 'pv':
            if name == 'old-pv':
                return {'metadata': {'name': name}, 'spec': {'hostPath': {'path': '/retained'}, 'nodeAffinity': {'required': {'nodeSelectorTerms': [
                    {'matchExpressions': [{'key': 'kubernetes.io/hostname', 'operator': 'In', 'values': ['core1']}]}]}}}}
            return {'metadata': {'name': name}, 'spec': {'csi': {'driver': 'driver.longhorn.io', 'volumeHandle': 'vol-test'}}}
        if kind == 'storageclass':
            return {'provisioner': 'driver.longhorn.io', 'parameters': {'numberOfReplicas': '2', 'nodeSelector': lh.TAG, 'diskSelector': lh.TAG}}
        if kind == 'volumes.longhorn.io':
            return {'spec': {'numberOfReplicas': 2}, 'status': {'robustness': 'healthy' if self.healthy else 'degraded'}}
        if kind == 'replicas.longhorn.io':
            return {'items': [{'spec': {'volumeName': 'vol-test', 'nodeID': n, 'diskID': n}} for n in ['core1', 'site-b']]}
        if kind == 'node':
            return {'metadata': {'labels': {'netlabs5g.io/storage': 'true', 'netlabs5g.io/role': 'primary' if name == 'core1' else 'gnb-node'}}}
        raise AssertionError((kind, name, ns))

    def merge(self, kind, name, patch, ns=None):
        self.events.append(('merge', kind, name, copy.deepcopy(patch)))
        if kind == 'cronjob':
            self.cron_suspended = patch['spec']['suspend']

    def create(self, obj):
        self.events.append(('create', copy.deepcopy(obj)))
        if obj['kind'] == 'PersistentVolumeClaim':
            obj = copy.deepcopy(obj); obj['spec']['volumeName'] = 'new-pv'
            obj['metadata']['uid'] = 'new-uid'; obj['status'] = {'phase': 'Bound'}
            self.claims[(obj['metadata']['namespace'], obj['metadata']['name'])] = obj
        if obj['kind'] == 'Pod':
            self.pods.append(copy.deepcopy(obj))

    def run(self, *args, data=None):
        self.events.append(('run', args))
        if 'scale' in args:
            ns = args[1]; name = next(a.split('/', 1)[1] for a in args if a.startswith('deployment/'))
            replicas = int(next(a.split('=')[1] for a in args if a.startswith('--replicas=')))
            self.deploys[(ns, name)]['spec']['replicas'] = replicas
        if '--type=json' in args:
            ns = args[1]; name = args[4]; patch = json.loads(args[-1])
            self.events.append(('swap', patch))
            self.deploys[(ns, name)]['spec']['template']['spec']['volumes'] = patch[-1]['value']
        if 'delete' in args and 'pod' in args:
            self.pods = [p for p in self.pods if p['metadata']['name'] != args[4]]
        if 'rsync' in args and '-aHAXS' in args and self.fail_copy:
            raise subprocess.CalledProcessError(23, 'rsync')
        if 'python3' in args:
            return json.dumps({'files': 1, 'bytes': 7, 'tree_sha256': 'bad' if self.corrupt and args[-1] == '/target' else 'same'}).encode()
        if 'counts' in args:
            changed = self.count_changed and any(e[0] == 'swap' for e in self.events)
            return json.dumps({'databases': {'open5gs': {'subscribers': 2 if changed else 1}, 'netlabs_messaging': {}}}).encode()
        if 'bash' in args:
            return b'subscriber\t1\n'
        return b''


def options(workload='mongodb', **kwargs):
    return types.SimpleNamespace(workload=workload, context='campus', helper_image=IMAGE, discard_destination_writes=False, **kwargs)


class Migration(unittest.TestCase):
    def test_preview_has_no_cluster_or_state_access(self):
        with mock.patch.object(m.subprocess, 'run', side_effect=AssertionError('cluster access')), \
                mock.patch.object(sys, 'argv', ['migrate', 'mongodb']):
            m.main()

    def test_full_sequence_retains_before_scale_and_patches_atomically(self):
        k = FakeCluster()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'mongo.json'
            m.migrate(k, options(), path)
            state = json.loads(path.read_text())
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(k.events[0], ('merge', 'pv', 'old-pv', {'spec': {'persistentVolumeReclaimPolicy': 'Retain'}}))
        self.assertEqual(state['phase'], 'complete')
        self.assertNotIn('do-not-persist', json.dumps(state))
        self.assertIn(('run', ('-n', 'open5gs', 'exec', 'storage-copy-mongodb', '--', 'rsync', '-aHAXS', '--numeric-ids', '--checksum', '--delete', '/source/', '/target/')), k.events)
        patch = next(e[1] for e in k.events if e[0] == 'swap')
        self.assertEqual([p['op'] for p in patch], ['test', 'test', 'test', 'replace'])
        self.assertEqual(patch[-1]['value'][0]['persistentVolumeClaim']['claimName'], 'open5gs-mongodb-replicated')
        self.assertFalse(k.cron_suspended)
        self.assertIn(('open5gs', 'open5gs-mongodb'), k.claims)
        self.assertFalse(any(e[0] == 'run' and 'delete' in e[1] and ('pv' in e[1] or 'pvc' in e[1]) for e in k.events))

    def test_corruption_copy_failure_or_degraded_volume_never_swap(self):
        for flag in ('corrupt', 'fail_copy', 'healthy'):
            with self.subTest(flag=flag), tempfile.TemporaryDirectory() as directory:
                k = FakeCluster(); setattr(k, flag, flag != 'healthy')
                with self.assertRaises((ValueError, subprocess.CalledProcessError)):
                    m.migrate(k, options(), Path(directory)/'state.json')
                self.assertFalse(any(e[0] == 'swap' for e in k.events))
                self.assertEqual(k.deploys[('open5gs', 'open5gs-amf')]['spec']['replicas'], 0)
                self.assertEqual(k.deploys[('open5gs', 'open5gs-mongodb')]['spec']['replicas'], 0)
                self.assertTrue(k.cron_suspended)

    def test_post_start_count_mismatch_keeps_writers_stopped(self):
        k = FakeCluster(); k.count_changed = True
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'state.json'
            with self.assertRaisesRegex(ValueError, 'record counts differ'):
                m.migrate(k, options(), path)
            self.assertEqual(json.loads(path.read_text())['phase'], 'swapped')
        self.assertEqual(k.deploys[('open5gs', 'open5gs-amf')]['spec']['replicas'], 0)
        self.assertEqual(k.deploys[('ims', 'netlabs-smsc')]['spec']['replicas'], 0)

    def test_interrupted_copy_rollback_and_complete_rollback(self):
        for interrupted in (True, False):
            with self.subTest(interrupted=interrupted), tempfile.TemporaryDirectory() as directory:
                k = FakeCluster(); k.fail_copy = interrupted
                path = Path(directory)/'state.json'; o = options()
                if interrupted:
                    with self.assertRaises(subprocess.CalledProcessError): m.migrate(k, o, path)
                else:
                    m.migrate(k, o, path)
                    with self.assertRaisesRegex(ValueError, 'newer writes'): m.rollback(k, o, path)
                    o.discard_destination_writes = True
                m.rollback(k, o, path)
                self.assertEqual(json.loads(path.read_text())['phase'], 'rolled-back')
                self.assertEqual(k.deploys[('open5gs', 'open5gs-mongodb')]['spec']['template']['spec']['volumes'][0]['persistentVolumeClaim']['claimName'], 'open5gs-mongodb')
                self.assertEqual(k.deploys[('open5gs', 'open5gs-amf')]['spec']['replicas'], 1)
                self.assertFalse(k.pods)
                self.assertEqual(len(k.claims), 2)

    def test_source_binding_drift_refuses_rollback_before_scaling(self):
        k = FakeCluster()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'state.json'; m.migrate(k, options(), path)
            k.claims[('open5gs', 'open5gs-mongodb')]['metadata']['uid'] = 'replacement'
            k.events.clear(); o = options(); o.discard_destination_writes = True
            with self.assertRaisesRegex(ValueError, 'binding changed'): m.rollback(k, o, path)
            self.assertFalse(k.events)

    def test_other_planned_workloads_complete_with_selected_claim_only(self):
        for workload in ('mysql', 'smsc', 'ops'):
            with self.subTest(workload=workload), tempfile.TemporaryDirectory() as directory:
                k = FakeCluster(workload); path = Path(directory)/'state.json'
                m.migrate(k, options(workload), path)
                self.assertEqual(json.loads(path.read_text())['phase'], 'complete')
                volume = k.deploys[(k.ns, k.row['deployment'])]['spec']['template']['spec']['volumes'][0]
                self.assertEqual(volume['persistentVolumeClaim']['claimName'], k.row['claim']+'-replicated')

    def test_unreviewed_controllers_autoscalers_and_pending_jobs_refuse_before_mutation(self):
        for kind, value in [('statefulsets', {'metadata': {'name': 'writer'}}),
                            ('hpa', {'metadata': {'name': 'autoscaler'}}),
                            ('jobs', {'metadata': {'name': 'pending'}, 'status': {}})]:
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                k = FakeCluster(); original = k.get
                def get(requested, *args, **kwargs):
                    if requested == kind: return {'items': [value]}
                    return original(requested, *args, **kwargs)
                k.get = get
                with self.assertRaises(ValueError): m.migrate(k, options(), Path(directory)/'state.json')
                self.assertFalse(k.events)

    def test_stray_writer_stops_copy_and_can_be_rolled_back_after_fencing(self):
        k = FakeCluster(); k.extra_pod = True
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'state.json'
            with self.assertRaisesRegex(ValueError, 'standalone writer'): m.migrate(k, options(), path)
            self.assertFalse(any(e[0] == 'swap' for e in k.events))
            k.extra_pod = False
            m.rollback(k, options(), path)
            self.assertEqual(json.loads(path.read_text())['phase'], 'rolled-back')

    def test_interruption_after_patch_recovers_from_swap_intent(self):
        k = FakeCluster(); original = k.run
        def run(*args, **kwargs):
            result = original(*args, **kwargs)
            if '--type=json' in args:
                raise RuntimeError('simulated lost response after committed patch')
            return result
        k.run = run
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'state.json'
            with self.assertRaises(RuntimeError): m.migrate(k, options(), path)
            self.assertEqual(json.loads(path.read_text())['phase'], 'swap-intent')
            k.run = original
            o = options(); o.discard_destination_writes = True
            m.rollback(k, o, path)
            self.assertEqual(json.loads(path.read_text())['phase'], 'rolled-back')

    def test_helpers_colocated_readonly_source_and_no_credentials(self):
        pod = m.helper(m.PLAN['move']['mongodb'], {'helper': 'test', 'node': 'primary', 'target': 'new', 'id': 'id'}, IMAGE)
        spec = pod['spec']; mounts = spec['containers'][0]['volumeMounts']
        self.assertTrue(mounts[0]['readOnly']); self.assertNotIn('readOnly', mounts[1])
        self.assertFalse(spec['automountServiceAccountToken'])
        self.assertEqual(spec['nodeSelector'], {'kubernetes.io/hostname': 'primary'})
        self.assertNotIn('privileged', spec['containers'][0]['securityContext'])

    def test_small_file_checksum_permissions_symlinks_hardlinks_and_xattrs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); (root/'a').write_bytes(b'abc'); (root/'link').symlink_to('a')
            os.link(root/'a', root/'hard')
            def summary():
                return json.loads(subprocess.check_output([sys.executable, '-c', m.VERIFY, directory]))
            first = summary(); self.assertEqual((first['files'], first['bytes']), (2, 6))
            (root/'a').write_bytes(b'xyz'); self.assertNotEqual(summary()['tree_sha256'], first['tree_sha256'])
            before = summary(); (root/'a').chmod(0o600); self.assertNotEqual(summary(), before)
            before = summary(); (root/'hard').unlink(); (root/'hard').write_bytes(b'xyz'); (root/'hard').chmod(0o600)
            self.assertNotEqual(summary()['tree_sha256'], before['tree_sha256'])
            before = summary(); (root/'link').unlink(); (root/'link').symlink_to('hard'); self.assertNotEqual(summary(), before)
            os.setxattr(root/'a', 'user.netlabs-test', b'yes'); self.assertNotEqual(summary(), before)

    def test_unused_gate_and_broad_source_affinity_rejected(self):
        k = FakeCluster(); k.extra_pod = True
        with self.assertRaisesRegex(ValueError, 'consumer'): m.assert_unused(k, k.ns, {k.row['claim']})
        pv = k.get('pv', 'old-pv'); self.assertEqual(m.source_node(pv), 'core1')
        pv['spec']['nodeAffinity']['required']['nodeSelectorTerms'].append({})
        with self.assertRaises(ValueError): m.source_node(pv)

    def test_plan_preserves_noncritical_and_actual_state_location(self):
        moves = {row['claim'] for row in m.PLAN['move'].values()}
        self.assertEqual(moves, {'open5gs-mongodb', 'ims-mysql-data', 'netlabs-smsc-deps', 'netlabs5g-ops-deps'})
        self.assertIn('prometheus-data', {r['claim'] for r in m.PLAN['stay_on_primary']})
        self.assertTrue(all(not r['claim'] in moves for r in m.PLAN['stay_on_primary']))


class Longhorn(unittest.TestCase):
    def test_values_and_class_never_store_on_voter_or_change_default(self):
        import yaml
        values = yaml.safe_load((BASE/'longhorn/values.yaml').read_text())
        sc = yaml.safe_load((BASE/'longhorn/storageclass.yaml').read_text())
        self.assertFalse(values['persistence']['defaultClass'])
        self.assertEqual(values['defaultSettings']['systemManagedComponentsNodeSelector'], 'netlabs5g.io/storage:true')
        self.assertFalse(values['defaultSettings']['replicaSoftAntiAffinity'])
        self.assertFalse(values['defaultSettings']['allowVolumeCreationWithDegradedAvailability'])
        self.assertEqual(values['defaultSettings']['concurrentReplicaRebuildPerNodeLimit'], 2)
        self.assertEqual(values['defaultSettings']['replicaReplenishmentWaitInterval'], 60)
        for component in ('longhornManager', 'longhornDriver', 'longhornUI'):
            self.assertEqual(values[component]['nodeSelector'], {'netlabs5g.io/storage': 'true'})
        self.assertEqual(sc['parameters']['numberOfReplicas'], '2')
        self.assertEqual(sc['parameters']['nodeSelector'], lh.TAG)
        self.assertEqual(sc['parameters']['diskSelector'], lh.TAG)
        self.assertEqual(sc['reclaimPolicy'], 'Retain')

    def test_checksum_and_both_chart_versions_verified_without_extracting(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'chart.tgz'
            for chart in ['name: longhorn\nversion: 1.7.2\nappVersion: v1.7.2\n', 'name: longhorn\nversion: 1.8.0\nappVersion: v1.8.0\n']:
                with tarfile.open(path, 'w:gz') as archive:
                    data = chart.encode(); info = tarfile.TarInfo('longhorn/Chart.yaml'); info.size = len(data)
                    archive.addfile(info, io.BytesIO(data))
                sha = hashlib.sha256(path.read_bytes()).hexdigest()
                if '1.8.0' in chart:
                    with self.assertRaises(ValueError): lh.check_chart(path, sha)
                else:
                    lh.check_chart(path, sha)
                with self.assertRaises(ValueError): lh.check_chart(path, '0'*64)

    def test_node_gate_requires_two_ready_eligible_roles(self):
        nodes = [{'metadata': {'name': n, 'labels': {'netlabs5g.io/storage': 'true', 'netlabs5g.io/role': role}},
                  'status': {'conditions': [{'type': 'Ready', 'status': 'True'}]}}
                 for n, role in [('primary', 'primary'), ('gnb', 'gnb-node')]]
        lh.check_nodes(nodes, ['primary', 'gnb'])
        nodes[1]['metadata']['labels']['netlabs5g.io/role'] = 'voter'
        with self.assertRaises(ValueError): lh.check_nodes(nodes, ['primary', 'gnb'])

    def test_install_uninstall_prep_and_drill_previews_never_run_commands(self):
        with tempfile.TemporaryDirectory() as directory:
            env = Path(directory)/'env'
            env.write_text('kubectl() { exit 91; }; helm() { exit 92; }; systemctl() { exit 93; }; install() { exit 94; };\n')
            for argv in [[str(BASE/'longhorn/install.sh')], [str(BASE/'longhorn/uninstall.sh')],
                         [str(BASE/'longhorn/prep-longhorn-node.sh'), '--role=gnb-node'],
                         [str(BASE/'failover-drill.sh'), 'baseline']]:
                p = subprocess.run(['bash', *argv], capture_output=True, env=dict(os.environ, BASH_ENV=str(env)))
                self.assertEqual(p.returncode, 0, p.stderr.decode())

    def test_uninstall_refuses_retained_volumes_before_mutation(self):
        k = mock.Mock()
        k.get.side_effect = [{'items': [{'metadata': {'name': 'retained'}}]}, {'items': []}]
        k.run.return_value = b'{"items":[]}'
        with self.assertRaisesRegex(ValueError, 'uninstall refused'): lh.uninstall(k)
        k.patch.assert_not_called()


class Drill(unittest.TestCase):
    def test_snapshot_checks_attachment_and_reuses_counts(self):
        k = mock.Mock()
        def get(kind, name=None, ns=None):
            row = next((r for r in m.PLAN['move'].values() if r['deployment'] == name), None)
            if kind == 'deployment':
                d = controller(name, row['claim']+'-replicated'); return d
            if kind == 'pods':
                return {'items': [{'metadata': {'labels': {'app': r['deployment']}},
                    'spec': {'nodeName': 'site-b'}, 'status': {'phase': 'Running', 'conditions': [{'type': 'Ready', 'status': 'True'}]}}
                    for r in m.PLAN['move'].values() if r['namespace'] == ns]}
            if kind == 'pvc':
                return {'metadata': {'uid': name}, 'spec': {'storageClassName': m.SC, 'volumeName': 'pv-'+name}}
            if kind == 'pv':
                return {'metadata': {'name': name}, 'spec': {'csi': {'driver': 'driver.longhorn.io', 'volumeHandle': 'v-'+name}}}
            if kind == 'volumes.longhorn.io':
                return {'status': {'currentNodeID': 'site-b', 'state': 'attached', 'robustness': 'degraded'}}
            raise AssertionError(kind)
        k.get.side_effect = get
        with mock.patch.object(drill.m, 'counts', return_value={'subscribers': 1}) as counts:
            rows = drill.snapshot(k, 'site-b', False)
            self.assertEqual(len(rows), 4); self.assertEqual(counts.call_count, 4)
            with self.assertRaises(ValueError): drill.snapshot(k, 'core1', False)
        k.merge.assert_not_called(); k.run.assert_not_called()


if __name__ == '__main__': unittest.main()


class LonghornNodeReady(unittest.TestCase):
    """13 Nov 2026 live: Longhorn 1.7 conditions are a list; the map-style kubectl jsonpath wait never matched."""
    def test_list_and_map_conditions(self):
        spec = importlib.util.spec_from_file_location('lh_manage', Path(__file__).resolve().parents[1] / 'longhorn' / 'manage.py')
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        self.assertTrue(mod.longhorn_node_ready({'status': {'conditions': [{'type': 'Schedulable', 'status': 'True'}, {'type': 'Ready', 'status': 'True'}]}}))
        self.assertFalse(mod.longhorn_node_ready({'status': {'conditions': [{'type': 'Ready', 'status': 'False'}]}}))
        self.assertTrue(mod.longhorn_node_ready({'status': {'conditions': {'Ready': {'status': 'True'}}}}))
        self.assertFalse(mod.longhorn_node_ready({}))


class QuiesceWaitsForTerminating(unittest.TestCase):
    """13 Nov 2026 live: the last scaled-down writer was still terminating when quiescence was checked."""
    def load(self):
        spec = importlib.util.spec_from_file_location('mig', Path(__file__).resolve().parents[1] / 'migrate-pvc.py')
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        return mod

    def fake(self, pod_rounds):
        rounds = iter(pod_rounds)
        class K:
            def get(self, kind, name=None, ns=None):
                if kind == 'deployment':
                    return {'spec': {'selector': {'matchLabels': {'app.kubernetes.io/name': 'mongodb'}}}}
                if kind == 'pods':
                    return {'items': next(rounds) if ns == 'open5gs' else []}
                return {'items': []}
        return K()

    def pod(self, name, labels, terminating=False):
        meta = {'name': name, 'labels': labels}
        if terminating:
            meta['deletionTimestamp'] = '2026-11-13T14:24:00Z'
        return {'metadata': meta, 'status': {'phase': 'Running'}}

    def test_waits_then_passes_and_live_writer_fails(self):
        mod = self.load()
        state = {'controllers': [{'namespace': 'open5gs', 'name': 'open5gs-webui'}], 'helper': 'storage-copy-mongodb', 'id': 'x'}
        db = self.pod('open5gs-mongodb-1', {'app.kubernetes.io/name': 'mongodb'})
        webui_terminating = self.pod('open5gs-webui-1', {'app.kubernetes.io/name': 'webui'}, terminating=True)
        with mock.patch.object(mod, 'PLAN', {**mod.PLAN, 'databases': [{'namespace': 'open5gs', 'name': 'open5gs-mongodb'}]}):
            mod.assert_quiesced(self.fake([[db, webui_terminating], [db]]), state, timeout=5, interval=0)
            live = self.pod('open5gs-webui-2', {'app.kubernetes.io/name': 'webui'})
            with self.assertRaises(ValueError):
                mod.assert_quiesced(self.fake([[db, live]]), state, timeout=5, interval=0)


class StateRecordGuards(unittest.TestCase):
    """13 Nov 2026 live: a failed mongodb run left writers at 0; a new run must not record replicas=0."""
    def load(self):
        spec = importlib.util.spec_from_file_location('mig2', Path(__file__).resolve().parents[1] / 'migrate-pvc.py')
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        return mod

    def run_migrate(self, mod, d, workload):
        o = mock.Mock(workload=workload, context='campus')
        class Stop(Exception): pass
        def inv(k):
            raise Stop()
        with mock.patch.object(mod, 'inventory', inv):
            try:
                mod.migrate(mock.Mock(), o, d / (workload + '.json'))
            except Stop:
                return 'reached-inventory'

    def test_unfinished_record_blocks_other_workloads(self):
        mod = self.load()
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); (d / 'mongodb.json').write_text(json.dumps({'phase': 'planned'}))
            with self.assertRaisesRegex(ValueError, 'unfinished migration record mongodb.json'):
                self.run_migrate(mod, d, 'mysql')
            with self.assertRaisesRegex(ValueError, 'unfinished'):
                self.run_migrate(mod, d, 'mongodb')

    def test_rolled_back_record_is_archived_not_overwritten(self):
        mod = self.load()
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); (d / 'mongodb.json').write_text(json.dumps({'phase': 'rolled-back', 'mark': 1}))
            (d / 'smsc.json').write_text(json.dumps({'phase': 'complete'}))
            self.assertEqual(self.run_migrate(mod, d, 'mongodb'), 'reached-inventory')
            self.assertFalse((d / 'mongodb.json').exists())
            kept = list(d.glob('mongodb.rolled-back-*.json'))
            self.assertEqual(len(kept), 1)
            self.assertEqual(json.loads(kept[0].read_text())['mark'], 1)


class QuiesceScopesPartialNamespaces(unittest.TestCase):
    """13 Nov 2026 live: Prometheus/Grafana in 'monitoring' were treated as writers because netlabs5g-ops lives there."""
    def test_monitoring_stack_ignored_but_ops_pod_counts(self):
        spec = importlib.util.spec_from_file_location('mig3', Path(__file__).resolve().parents[1] / 'migrate-pvc.py')
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        def pod(name, labels):
            return {'metadata': {'name': name, 'labels': labels}, 'status': {'phase': 'Running'}}
        def cluster(monitoring_pods):
            class K:
                def get(self, kind, name=None, ns=None):
                    if kind == 'deployment':
                        sel = {'app': 'netlabs5g-ops'} if name == 'netlabs5g-ops' else {'app.kubernetes.io/name': name}
                        return {'spec': {'selector': {'matchLabels': sel}}}
                    if kind == 'pods':
                        return {'items': monitoring_pods if ns == 'monitoring' else []}
                    return {'items': []}
            return K()
        state = {'controllers': [{'namespace': 'open5gs', 'name': 'open5gs-amf'}, {'namespace': 'monitoring', 'name': 'netlabs5g-ops'}],
                 'helper': 'storage-copy-mongodb', 'id': 'x'}
        stack = [pod('prometheus-1', {'app': 'prometheus'}), pod('grafana-1', {'app': 'grafana'})]
        mod.assert_quiesced(cluster(stack), state, timeout=1, interval=0)
        with self.assertRaises(ValueError):
            mod.assert_quiesced(cluster(stack + [pod('netlabs5g-ops-1', {'app': 'netlabs5g-ops'})]), state, timeout=1, interval=0)


class ResumeStartsAllBeforeWaiting(unittest.TestCase):
    """13 Nov 2026 live: resume waited on the SMF before starting the UPF it needs."""
    def test_all_scales_precede_rollout_waits(self):
        spec = importlib.util.spec_from_file_location('mig4', Path(__file__).resolve().parents[1] / 'migrate-pvc.py')
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        calls = []
        class K:
            def get(self, kind, name=None, ns=None):
                return {'metadata': {'uid': 'u-'+name, 'resourceVersion': '1'}, 'spec': {'selector': {'matchLabels': {'a': name}}}}
            def run(self, *args):
                calls.append(args)
                if 'rollout' in args and 'deployment/open5gs-webui' in args:
                    raise subprocess.CalledProcessError(1, 'rollout')
                return ''
        rows = [{'namespace': 'open5gs', 'name': n, 'uid': 'u-'+n, 'replicas': r}
                for n, r in (('open5gs-smf', 1), ('open5gs-upf', 1), ('open5gs-webui', 1), ('open5gs-parked', 0))]
        stuck = mod.start_all(K(), rows)
        kinds = [('scale' if 'scale' in c else 'rollout') for c in calls]
        self.assertEqual(kinds, ['scale'] * 4 + ['rollout'] * 3)
        self.assertEqual(stuck, ['open5gs/open5gs-webui'])


class ResumeAfterSwap(unittest.TestCase):
    """13 Nov 2026 live: the mongodb scale-up after a verified swap hit a resourceVersion conflict."""
    def load(self):
        spec = importlib.util.spec_from_file_location('mig5', Path(__file__).resolve().parents[1] / 'migrate-pvc.py')
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        return mod

    def test_scale_retries_conflict_only(self):
        mod = self.load(); calls = []
        class K:
            def get(self, kind, name=None, ns=None):
                return {'metadata': {'uid': 'u', 'resourceVersion': str(len(calls))}, 'spec': {'selector': {'matchLabels': {'a': 'b'}}}}
            def run(self, *args):
                calls.append(args)
                if 'scale' in args and len(calls) == 1:
                    raise subprocess.CalledProcessError(1, 'scale', stderr=b'Operation cannot be fulfilled: the object has been modified')
                if 'scale' in args and len(calls) == 2:
                    raise subprocess.CalledProcessError(1, 'scale', stderr=b'error: Expected resource version to be 58930, was 59012')
                return ''
        with mock.patch.object(mod.time, 'sleep'):
            mod.scale(K(), {'namespace': 'open5gs', 'name': 'open5gs-mongodb', 'uid': 'u'}, 1, wait=False)
        self.assertEqual(sum('scale' in c for c in calls), 3)
        class Denied(K):
            def run(self, *args):
                raise subprocess.CalledProcessError(1, 'scale', stderr=b'forbidden')
        with self.assertRaises(subprocess.CalledProcessError):
            mod.scale(Denied(), {'namespace': 'open5gs', 'name': 'open5gs-mongodb', 'uid': 'u'}, 1, wait=False)

    def test_resume_only_after_swap(self):
        mod = self.load(); row = mod.PLAN['move']['mongodb']
        o = mock.Mock(workload='mongodb', context='campus')
        base = {'context': 'campus', 'workload': 'mongodb', 'row': row, 'target': 'open5gs-mongodb-replicated', 'target_uid': 't'}
        class K:
            def get(self, kind, name=None, ns=None):
                if kind == 'deployment':
                    return {'spec': {'template': {'spec': {'volumes': [{'persistentVolumeClaim': {'claimName': 'open5gs-mongodb-replicated'}}]}}}}
                return {'metadata': {'uid': 't'}}
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / 'mongodb.json'
            path.write_text(json.dumps({**base, 'phase': 'copying'}))
            with self.assertRaisesRegex(ValueError, 'use --rollback'):
                mod.resume_forward(K(), o, path)
            path.write_text(json.dumps({**base, 'phase': 'swapped'}))
            with mock.patch.object(mod, 'check_inventory'), mock.patch.object(mod, 'resume') as r:
                mod.resume_forward(K(), o, path)
            r.assert_called_once()
            self.assertEqual(json.loads(path.read_text())['phase'], 'complete')


class StopIsParallel(unittest.TestCase):
    def test_all_scale_downs_precede_waits(self):
        spec = importlib.util.spec_from_file_location('mig6', Path(__file__).resolve().parents[1] / 'migrate-pvc.py')
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        calls = []
        class K:
            def get(self, kind, name=None, ns=None):
                return {'metadata': {'uid': 'u-'+str(name), 'resourceVersion': '1'}, 'spec': {'selector': {'matchLabels': {'app': str(name)}}}}
            def run(self, *args):
                calls.append(args); return ''
            def merge(self, *a, **kw):
                pass
        rows = [{'namespace': 'open5gs', 'name': n, 'uid': 'u-'+n, 'replicas': 1} for n in ('open5gs-amf', 'open5gs-smf', 'open5gs-mongodb')]
        state = {'controllers': rows, 'crons': [], 'row': mod.PLAN['move']['mongodb'], 'helper': 'h', 'id': 'x'}
        with mock.patch.object(mod, 'check_inventory'), mock.patch.object(mod, 'assert_quiesced'):
            mod.stop_writers(K(), state)
        kinds = [('scale' if 'scale' in c else 'wait') for c in calls]
        self.assertEqual(kinds, ['scale', 'scale', 'wait', 'wait'])  # mongodb (database) untouched

"""Offline distributed placement, light alert path, retirement and recovery checks."""
import copy
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'cloud/k8s-base'))
import placement


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT/path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


driver = load('distributed_driver', 'cloud/monitoring/distributed/deploy.py')
drill = load('distributed_drill', 'cloud/monitoring/distributed/failover-drill.py')
rebinder = load('distributed_rebinder', 'cloud/monitoring/distributed/rebinder.py')
retire = load('cloud_retire', 'cloud/tunnel-tcp/retire-cloud.py')


def rendered(path):
    return list(yaml.safe_load_all(placement.render((ROOT/path).read_text().replace('__WEB_ITEMS__', '[]'), 'distributed')))


def workloads(docs):
    return [d for d in docs if d and d.get('kind') in ('Deployment', 'StatefulSet', 'DaemonSet')]


class DistributedPlacement(unittest.TestCase):
    def test_classes_require_roles_and_prefer_primary_and_allow_taints(self):
        for kind, roles in [('critical', ['primary', 'gnb-node']), ('primary-only', ['primary']), ('cloud-only', ['voter'])]:
            pod = placement.pod_placement('distributed', kind)
            aff = pod['affinity']['nodeAffinity']
            term, = aff['requiredDuringSchedulingIgnoredDuringExecution']['nodeSelectorTerms']
            self.assertEqual(term['matchExpressions'], [{'key': placement.ROLE_KEY, 'operator': 'In', 'values': roles}])
            self.assertIn({'key': 'node-role.kubernetes.io/control-plane', 'operator': 'Exists', 'effect': 'NoSchedule'}, pod['tolerations'])
            if kind == 'critical':
                self.assertEqual(aff['preferredDuringSchedulingIgnoredDuringExecution'][0]['weight'], 100)
                for key in ('not-ready', 'unreachable'):
                    self.assertIn({'key': 'node.kubernetes.io/'+key, 'operator': 'Exists', 'effect': 'NoExecute', 'tolerationSeconds': 30}, pod['tolerations'])
            if kind == 'cloud-only':
                self.assertIn({'key': 'netlabs5g.io/voter', 'operator': 'Equal', 'value': 'true', 'effect': 'NoSchedule'}, pod['tolerations'])
        with self.assertRaises(ValueError): placement.pod_placement('distributed', 'typo')

    def test_all_owned_manifests_parse_idempotently_without_old_pins(self):
        files = list((ROOT/'cloud/monitoring/manifests').glob('*.yaml'))
        files += list((ROOT/'cloud/monitoring/distributed').glob('*.yaml'))
        files += [ROOT/'cloud'/p for p in ('sms/manifests.yaml', 'ric/ric.yaml',
                                         'tunnel-tcp/relay.yaml')]
        files += list((ROOT/'cloud/ims').glob('[023]*.yaml'))
        with patch.dict(os.environ, IMS_MEMORY_PROFILE='lean'):
            for path in files:
                src = path.read_text().replace('__WEB_ITEMS__', '[]')
                text = placement.render(src, 'distributed')
                self.assertEqual(text, placement.render(text, 'distributed'), str(path))
                docs = list(yaml.safe_load_all(text))
                for d in workloads(docs):
                    pod = d['spec']['template']['spec']; name = d['metadata']['name']
                    if name == 'node-exporter': continue
                    self.assertNotIn('nodeSelector', pod, str(path))
                    self.assertNotIn('nodeName', pod, str(path))
                    selected = placement.workload_class(d['metadata']['namespace'], name)
                    if selected == 'critical':
                        self.assertEqual(d['spec']['replicas'], 1)
                        self.assertEqual(d['spec']['strategy']['type'], 'Recreate')
                        for c in pod.get('initContainers', [])+pod['containers']:
                            for dimension in ('requests', 'limits'):
                                self.assertEqual(set(c['resources'][dimension]), {'cpu', 'memory'}, (name, c['name']))

    def test_storage_classes_and_claim_names(self):
        for path, claim in [('cloud/ims/20-backend.yaml', 'ims-mysql-data'), ('cloud/sms/manifests.yaml', 'netlabs-smsc-deps'),
                            ('cloud/monitoring/manifests/60-ops.yaml', 'netlabs5g-ops-deps')]:
            pvc = next(d for d in rendered(path) if d.get('kind') == 'PersistentVolumeClaim')
            self.assertEqual(pvc['metadata']['name'], claim)
            self.assertEqual(pvc['spec']['storageClassName'], 'netlabs-replicated')
        for path in ('cloud/monitoring/manifests/10-prometheus.yaml',
                     'cloud/monitoring/manifests/40-grafana.yaml', 'cloud/monitoring/manifests/80-loki.yaml'):
            for pvc in [d for d in rendered(path) if d.get('kind') == 'PersistentVolumeClaim']:
                self.assertEqual(pvc['spec']['storageClassName'], 'local-path')

    def test_build_jobs_pin_primary_and_keep_claim_identity(self):
        value = {'kind': 'List', 'items': [{'kind': 'Job', 'spec': {'template': {'spec': {
            'nodeSelector': {'kubernetes.io/hostname': 'control-plane'}, 'nodeName': 'control-plane',
            'volumes': [{'persistentVolumeClaim': {'claimName': 'models'}}]}}}}, {'kind': 'PersistentVolumeClaim', 'metadata': {'name': 'models'}}]}
        placed = placement.place_job(copy.deepcopy(value), 'distributed')
        pod = placed['items'][0]['spec']['template']['spec']
        self.assertEqual(pod['affinity'], placement.pod_placement('distributed', 'primary-only')['affinity'])
        self.assertNotIn('nodeName', pod); self.assertNotIn('nodeSelector', pod)
        self.assertEqual(placed['items'][1]['metadata']['name'], 'models')
        self.assertEqual(pod['volumes'][0]['persistentVolumeClaim']['claimName'], 'models')

    def test_unknown_workload_and_unsupported_layout_rejected(self):
        with self.assertRaises(ValueError): placement.workload_class('default', 'unclassified')
        # Serves the server's own backup directory: must never be expected to fail over (13 Nov 2026 drill prep).
        self.assertEqual(placement.workload_class('ims', 'netlabs5g-backup-mirror'), 'primary-only')
        with self.assertRaises(ValueError): placement.render('kind: Deployment\nmetadata: {name: ims-dns, namespace: ims}\nspec: {}\n', 'distributed')

    def test_routed_services_use_cluster_dnat_for_yaml_and_live_json(self):
        service = {'apiVersion': 'v1', 'kind': 'Service', 'metadata': {'name': 'open5gs-amf-ngap', 'namespace': 'open5gs'},
                   'spec': {'type': 'LoadBalancer', 'externalTrafficPolicy': 'Local', 'loadBalancerIP': '10.10.0.241'}}
        for source in (yaml.safe_dump(service), json.dumps(service)):
            rendered = yaml.safe_load(placement.render(source, 'distributed'))
            self.assertEqual(rendered['spec']['externalTrafficPolicy'], 'Cluster')
            self.assertEqual(rendered['spec']['loadBalancerIP'], '10.201.0.241')

    def test_helm_alphabetical_container_keys_and_empty_init_list(self):
        source = '''kind: Deployment
metadata: {name: open5gs-mongodb, namespace: open5gs}
spec:
  template:
    spec:
      initContainers:
      - command:
        - /bin/sh
        - -ec
        - mkdir -p /tmp/test
        image: test-image
        name: prepare
      containers:
      - image: test-image
        name: mongodb
'''
        value = yaml.safe_load(placement.render(source, 'distributed'))
        init = value['spec']['template']['spec']['initContainers'][0]
        self.assertEqual(init['command'], ['/bin/sh', '-ec', 'mkdir -p /tmp/test'])
        self.assertIn('requests', init['resources'])
        source = source.replace('      initContainers:\n      - command:\n        - /bin/sh\n        - -ec\n        - mkdir -p /tmp/test\n        image: test-image\n        name: prepare\n', '      initContainers: []\n')
        value = yaml.safe_load(placement.render(source, 'distributed'))
        self.assertEqual(value['spec']['template']['spec']['initContainers'], [])


class LeanAndMonitoring(unittest.TestCase):
    def test_distributed_cached_dependencies_never_attempt_network_install(self):
        for path in ('cloud/sms/manifests.yaml', 'cloud/monitoring/manifests/60-ops.yaml'):
            init = workloads(rendered(path))[0]['spec']['template']['spec']['initContainers'][0]
            self.assertNotIn('pip', ' '.join(init['command']))
            result = subprocess.run([a.replace('/deps/', '/nonexistent-netlabs-dependency-cache/') for a in init['command']], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn('prewarm', result.stderr)
    def test_memory_defaults_stay_stock_and_lean_wrapper_strips_old_flags(self):
        with patch.dict(os.environ, {'IMS_MEMORY_PROFILE': 'default'}, clear=True):
            self.assertIsNone(placement.kamailio_command('pcscf'))
        with patch.dict(os.environ, {'IMS_MEMORY_PROFILE': 'lean'}, clear=True):
            command = placement.kamailio_command('pcscf')
        syntax = subprocess.run(['bash', '-n'], input=command[2], text=True, capture_output=True)
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        wrapper = command[2].split("<<'NETLABS_WRAPPER'\n", 1)[1].split('NETLABS_WRAPPER\n', 1)[0]
        with tempfile.TemporaryDirectory() as td:
            real = Path(td)/'real'; real.write_text('#!/bin/bash\nprintf "%s\\n" "$@"\n'); real.chmod(0o700)
            shim = Path(td)/'kamailio'; shim.write_text(wrapper); shim.chmod(0o700)
            result = subprocess.run([str(shim), '-f', '/etc/config', '-m', '32', '-M', '1024', '-DD'],
                                    env={**os.environ, 'NETLABS_KAMAILIO_BIN': str(real)}, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.splitlines(), ['-f', '/etc/config', '-DD', '-m', '32', '-M', '8'])
        with patch.dict(os.environ, KAMAILIO_SHM_MB='32; echo unsafe'), self.assertRaises(ValueError):
            placement.kamailio_command('pcscf')

    def test_light_alerts_have_bounded_retention_and_existing_sms_path(self):
        docs = rendered('cloud/monitoring/distributed/light.yaml')
        config = yaml.safe_load(docs[0]['data']['prometheus.yml'])
        jobs = {j['job_name'] for j in config['scrape_configs']}
        self.assertTrue({'open5gs-amf', 'open5gs-smf', 'open5gs-upf', 'ims-upf', 'ops', 'sms', 'kube-state-metrics'} <= jobs)
        rules = yaml.safe_load(docs[1]['data']['critical.yml'])
        self.assertIn('ClusterMemberDown', {r['alert'] for r in rules['groups'][0]['rules']})
        pod = workloads(docs)[0]['spec']['template']['spec']
        self.assertIn('--storage.tsdb.retention.time=2h', pod['containers'][0]['args'])
        self.assertIn('--storage.tsdb.retention.size=128MB', pod['containers'][0]['args'])
        am = rendered('cloud/monitoring/manifests/70-alertmanager.yaml')
        receiver = yaml.safe_load(am[0]['data']['alertmanager.yml'])['receivers'][0]
        webhook = receiver['webhook_configs'][0]
        self.assertEqual(webhook['url'], 'http://netlabs5g-ops.monitoring.svc:8080/api/alertmanager')
        self.assertIn('credentials_file', webhook['http_config']['authorization'])
        full = next(d for d in rendered('cloud/monitoring/manifests/10-prometheus.yaml') if d.get('kind') == 'ConfigMap')
        self.assertEqual(yaml.safe_load(full['data']['prometheus.yml'])['rule_files'], ['/etc/prometheus/rules/recording.yml'])

    def test_rebinder_waits_for_stable_unambiguous_peers_and_orders_restarts(self):
        self.assertIsNone(rebinder.fingerprint([{'subsets': []}, {'subsets': []}]))
        endpoints = [{'subsets': [{'addresses': [{'ip': '10.245.1.2'}]}]}, {'subsets': [{'addresses': [{'ip': '10.245.1.3'}]}]}]
        signature = rebinder.fingerprint(endpoints)
        self.assertEqual(signature, rebinder.fingerprint(endpoints))
        deployments = {n: {'metadata': {'generation': 2}, 'spec': {'template': {'metadata': {'annotations': {}}}},
                          'status': {'observedGeneration': 2, 'updatedReplicas': 1, 'availableReplicas': 1}}
                       for n in ('open5gs-smf', 'open5gs-amf')}
        patched = []
        def api(path, method='GET', data=None):
            name = path.split('/')[-1]
            if method == 'PATCH':
                patched.append(name); deployments[name]['spec']['template'] = data['spec']['template']
            return deployments[name]
        self.assertFalse(rebinder.reconcile(signature, api)); self.assertEqual(patched, ['open5gs-smf'])
        deployments['open5gs-smf']['status']['availableReplicas'] = 0
        self.assertFalse(rebinder.reconcile(signature, api)); self.assertEqual(len(patched), 1)
        deployments['open5gs-smf']['status']['availableReplicas'] = 1
        self.assertFalse(rebinder.reconcile(signature, api)); self.assertEqual(patched, ['open5gs-smf', 'open5gs-amf'])
        self.assertTrue(rebinder.reconcile(signature, api)); self.assertEqual(len(patched), 2)


class SafetyTools(unittest.TestCase):
    def test_all_touched_shell_entrypoints_have_valid_syntax(self):
        for name in ('open5gs/deploy.sh', 'open5gs/distributed-post-render.sh', 'ims-deploy.sh', 'sms/deploy.sh',
                     'monitoring/deploy.sh', 'tunnel-tcp/deploy.sh', 'ric/deploy.sh'):
            result = subprocess.run(['bash', '-n', str(ROOT/'cloud'/name)], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, name+': '+result.stderr)

    def test_all_preview_commands_are_offline(self):
        for script, args in [('cloud/monitoring/distributed/deploy.py', []), ('cloud/monitoring/distributed/failover-drill.py', []),
                             ('cloud/tunnel-tcp/retire-cloud.py', []), ('cloud/tunnel-tcp/retire-cloud.py', ['reset']),
                             ('cloud/tunnel-tcp/retire-cloud.py', ['rollback'])]:
            result = subprocess.run([sys.executable, str(ROOT/script), *args], text=True, capture_output=True,
                                    env={**os.environ, 'PATH': '/nonexistent'})
            self.assertEqual(result.returncode, 0, result.stderr); self.assertIn('PREVIEW', result.stdout)

    def test_legacy_entrypoints_cannot_drop_distributed_selection(self):
        with tempfile.TemporaryDirectory() as td:
            site = Path(td); (site/'ims').mkdir()
            marker = site/'contacted-cluster'
            tools = site/'bin'; tools.mkdir()
            for name in ('kubectl', 'ssh'):
                script = tools/name
                script.write_text('#!/bin/bash\ntouch '+str(marker)+'\nexit 99\n'); script.chmod(0o700)
            env = {**os.environ, 'PLACEMENT': 'distributed', 'PATH': str(tools)+':/usr/bin:/bin'}
            commands = [(['cloud/monitoring/deploy.sh'], 0), (['cloud/ims-deploy.sh', str(site)], 0),
                        (['cloud/sms/deploy.sh'], 2),
                        (['cloud/tunnel-tcp/deploy.sh'], 2), (['cloud/open5gs/deploy.sh', str(site), '--apply'], 2),
                        (['cloud/ric/deploy.sh'], 1)]
            for command, expected in commands:
                result = subprocess.run(['bash', str(ROOT/command[0]), *command[1:]], env=env, text=True, capture_output=True)
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertFalse(marker.exists(), command)

    def test_cluster_guards_reject_old_and_swapped_ips(self):
        old = {'items': [{'metadata': {'name': 'control-plane'}, 'status': {'addresses': [{'type': 'InternalIP', 'address': '10.10.0.11'}]}}]}
        retire.require_old_cluster(old)
        with self.assertRaises(ValueError): driver.check_nodes(old)
        nodes = {'items': [{'metadata': {'name': name, 'labels': {placement.ROLE_KEY: role}},
                            'spec': {'taints': [{'key': 'netlabs5g.io/voter', 'value': 'true', 'effect': 'NoSchedule'}] if role == 'voter' else []},
                            'status': {'addresses': [{'type': 'InternalIP', 'address': ip}], 'conditions': [{'type': 'Ready', 'status': 'True'}]}}
                           for name, (role, ip) in driver.EXPECTED.items()]}
        driver.check_nodes(nodes)
        without_taint = copy.deepcopy(nodes); without_taint['items'][2]['spec']['taints'] = []
        with self.assertRaises(ValueError): driver.check_nodes(without_taint)
        with self.assertRaises(ValueError): retire.require_old_cluster(nodes)
        nodes['items'][0]['status']['addresses'][0]['address'] = '10.10.0.11'
        with self.assertRaises(ValueError): driver.check_nodes(nodes)

    def test_bundle_parses_offline_without_creating_default_cloud_pods(self):
        with patch.dict(os.environ, PLACEMENT='cloud', IMS_MEMORY_PROFILE='lean'):
            files = driver.bundle(ROOT/'cloud/ims', cloud=True)
        self.assertNotIn('relay.yaml', files, 'host relay must not have a competing pod listener')
        for name, text in files.items():
            list(yaml.safe_load_all(text))
            self.assertNotIn('kind: Secret', text, name)
        self.assertIn('monitoring-light.yaml', files)
        self.assertIn('monitoring-rebinder.yaml', files)
        hub = workloads(list(yaml.safe_load_all(files['monitoring-50-hub-exporter.yaml'])))[0]
        env = {e['name']: e['value'] for e in hub['spec']['template']['spec']['containers'][0]['env']}
        self.assertEqual(env['WG_IF'], 'wg0')
        self.assertEqual(env['NETLABS5G_OPS'], 'http://10.201.0.245')
        self.assertNotIn('10.10.0.12', env['PROBE_CORE_LAN'])

    def test_apply_validates_all_files_before_any_cluster_write(self):
        nodes = {'items': [{'metadata': {'name': name, 'labels': {placement.ROLE_KEY: role}},
                            'status': {'addresses': [{'type': 'InternalIP', 'address': ip}], 'conditions': [{'type': 'Ready', 'status': 'True'}]}}
                           for name, (role, ip) in driver.EXPECTED.items() if role != 'voter']}
        calls = []
        def run(command, **kwargs):
            calls.append(command)
            if len(calls) == 2:
                raise subprocess.CalledProcessError(1, command)
        with tempfile.TemporaryDirectory() as td, patch.object(sys, 'argv', ['deploy.py', '--render-dir', td, '--apply']), \
                patch.object(driver, 'bundle', return_value={'a.json': '{}', 'b.json': '{}'}), \
                patch.object(driver, 'check_storage'), \
                patch.object(driver.os, 'geteuid', return_value=0), \
                patch.object(driver.subprocess, 'check_output', return_value=json.dumps(nodes)), \
                patch.object(driver.subprocess, 'run', side_effect=run), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(subprocess.CalledProcessError): driver.main()
            self.assertTrue(all('--dry-run=server' in c for c in calls))
            self.assertEqual(Path(td).stat().st_mode & 0o777, 0o700)
            self.assertTrue(all(p.stat().st_mode & 0o777 == 0o600 for p in Path(td).iterdir()))

    def test_accepted_storage_overlay_keeps_new_references_and_drops_retained_pvcs(self):
        for path in ('cloud/ims/20-backend.yaml', 'cloud/sms/manifests.yaml', 'cloud/monitoring/manifests/60-ops.yaml'):
            source = placement.render((ROOT/path).read_text(), 'distributed')
            for text in (source, json.dumps({'kind': 'List', 'items': list(yaml.safe_load_all(source))})):
                rendered_text = driver.migrated_claims(text)
                documents = list(yaml.safe_load_all(rendered_text))
                if documents[0].get('kind') == 'List': documents = documents[0]['items']
                self.assertFalse(any(d.get('kind') == 'PersistentVolumeClaim' for d in documents))
                pod = workloads(documents)[0]['spec']['template']['spec']
                refs = [v['persistentVolumeClaim']['claimName'] for v in pod['volumes'] if 'persistentVolumeClaim' in v]
                self.assertTrue(refs and all(n.endswith('-replicated') for n in refs))
                self.assertEqual(rendered_text, driver.migrated_claims(rendered_text))

    def test_storage_gate_requires_bound_class_and_accepted_controller_reference(self):
        wrong = None
        def output(command, **kwargs):
            ns = command[command.index('-n')+1]
            if 'deployments,statefulsets' in command:
                return json.dumps({'items': [{'metadata': {'name': deployment}, 'spec': {'template': {'spec': {
                    'volumes': [{'persistentVolumeClaim': {'claimName': original+('-replicated' if wrong != 'reference' else '')}}]}}}}
                    for original, deployment in driver.STORAGE[ns].items()]})
            return json.dumps({'status': {'phase': 'Pending' if wrong == 'phase' else 'Bound'},
                               'spec': {'storageClassName': 'local-path' if wrong == 'class' else 'netlabs-replicated'}})
        with patch.object(driver.subprocess, 'check_output', side_effect=output):
            driver.check_storage(['kubectl'], True)
            for wrong in ('phase', 'class', 'reference'):
                with self.assertRaises(ValueError): driver.check_storage(['kubectl'], True)

    def test_retirement_reuses_mesh_service_and_repeat_bridge_is_idempotent(self):
        old = {'items': [{'metadata': {'name': 'control-plane'}, 'status': {'addresses': [{'type': 'InternalIP', 'address': '10.10.0.11'}]}}]}
        def output(command, **kwargs):
            return json.dumps(old if 'nodes' in command else {'items': []})
        calls = []
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td); units = directory/'units'; units.mkdir()
            hostname = directory/'hostname'; hostname.write_text('control-plane\n')
            with patch.object(retire, 'HOSTNAME', hostname), patch.object(retire, 'RELAY_DIR', directory/'relay'), \
                    patch.object(retire, 'UNITS', units), patch.object(retire.os, 'geteuid', return_value=0), \
                    patch.object(retire.subprocess, 'check_output', side_effect=output), \
                    patch.object(retire.subprocess, 'run', side_effect=lambda command, **kw: calls.append(command)), \
                    contextlib.redirect_stdout(io.StringIO()):
                with patch.object(sys, 'argv', ['retire-cloud.py', 'bridge', '--apply']):
                    retire.main()
                    self.assertEqual(calls[0], ['systemctl', 'is-active', '--quiet', retire.MESH_SERVICE])
                    calls.clear(); retire.main()
                    self.assertFalse(any('restart' in c for c in calls))
                self.assertEqual([p.name for p in units.iterdir()], ['netlabs5g-tcp-relay.service'])
                calls.clear()
                with patch.object(sys, 'argv', ['retire-cloud.py', 'rollback', '--apply']): retire.main()
                self.assertFalse(any(retire.MESH_SERVICE in c for c in calls))

    def test_drill_ignores_primary_ai_and_completed_hooks_but_requires_core(self):
        labels = {'app': 'ims-core'}
        controller = {'kind': 'Deployment', 'metadata': {'name': 'ims-core', 'generation': 1},
                      'spec': {'replicas': 1, 'selector': {'matchLabels': labels}},
                      'status': {'observedGeneration': 1, 'availableReplicas': 1, 'updatedReplicas': 1}}
        pod = {'kind': 'Pod', 'metadata': {'labels': labels}, 'spec': {'nodeName': 'site-b'},
               'status': {'phase': 'Running', 'conditions': [{'type': 'Ready', 'status': 'True'}]}}
        ai = copy.deepcopy(controller); ai['metadata']['name'] = 'netlabs-ai'; ai['status']['availableReplicas'] = 0
        hook = {'kind': 'Pod', 'metadata': {'labels': labels}, 'spec': {'nodeName': 'core1'}, 'status': {'phase': 'Succeeded'}}
        snapshot = {'items': [controller, pod, ai, hook]}
        self.assertTrue(drill.off_primary(snapshot, 'ims', ['ims-core']))
        self.assertFalse(drill.off_primary(snapshot, 'ims', ['ims-core', 'ims-mysql']))
        pod['spec']['nodeName'] = 'core1'
        self.assertFalse(drill.off_primary(snapshot, 'ims', ['ims-core']))

    def test_live_core_json_list_is_cleaned_without_replacing_configuration(self):
        core = {'apiVersion': 'v1', 'kind': 'List', 'items': [
            {'kind': 'Deployment', 'metadata': {'name': 'open5gs-amf', 'namespace': 'open5gs', 'uid': 'synthetic',
                                               'annotations': {'kubectl.kubernetes.io/last-applied-configuration': 'synthetic'}},
             'status': {'replicas': 1}, 'spec': {'replicas': 1, 'template': {'spec': {
                 'nodeSelector': {'kubernetes.io/hostname': 'worker'},
                 'containers': [{'name': 'open5gs-amf', 'image': 'gradiant/open5gs:2.7.5',
                                 'env': [{'name': 'CONFIG_PATH', 'value': '/preserved/config'}]}]}}}},
            {'kind': 'PersistentVolumeClaim', 'metadata': {'name': 'open5gs-mongodb', 'namespace': 'open5gs'},
             'spec': {'storageClassName': 'local-path', 'volumeName': 'retained-pv'}},
        ]}
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/'core.json'; path.write_text(json.dumps(core))
            files = driver.bundle(ROOT/'cloud/ims', path)
            docs = json.loads(files['open5gs.yaml'])
            amf, pvc = docs['items']
            self.assertNotIn('status', amf); self.assertNotIn('uid', amf['metadata'])
            self.assertNotIn('kubectl.kubernetes.io/last-applied-configuration', amf['metadata']['annotations'])
            pod = amf['spec']['template']['spec']
            self.assertEqual(pod['containers'][0]['env'][0]['value'], '/preserved/config')
            self.assertEqual(pod['affinity'], placement.pod_placement('distributed', 'critical')['affinity'])
            self.assertEqual(pvc['spec']['volumeName'], 'retained-pv')
            self.assertEqual(pvc['spec']['storageClassName'], 'netlabs-replicated')
            core['items'].append({'kind': 'Secret', 'metadata': {'name': 'synthetic'}})
            path.write_text(json.dumps(core))
            with self.assertRaises(ValueError): driver.bundle(ROOT/'cloud/ims', path)

    def test_drill_rejects_stale_readiness_and_requires_both_pfcp_peers(self):
        self.assertFalse(drill.ready({'metadata': {'generation': 3}, 'spec': {'replicas': 1},
                                     'status': {'observedGeneration': 2, 'availableReplicas': 1, 'updatedReplicas': 1}}))
        self.assertFalse(drill.fresh_pods({'items': []}))
        endpoints = [{'subsets': [{'addresses': [{'ip': '10.245.1.2'}]}]}, {'subsets': [{'addresses': [{'ip': '10.245.1.3'}]}]}]
        self.assertFalse(drill.pfcp_ready('PFCP associated [10.245.1.2]:8805', endpoints))
        self.assertFalse(drill.pfcp_ready('PFCP associated [10.245.1.20]:8805\nPFCP associated [10.245.1.3]:8805', endpoints))
        self.assertTrue(drill.pfcp_ready('PFCP associated [10.245.1.2]:8805\nPFCP associated [10.245.1.3]:8805', endpoints))
        self.assertFalse(drill.pfcp_ready('PFCP associated [10.245.1.2]:8805\nPFCP associated [10.245.1.3]:8805\nPFCP de-associated [10.245.1.3]:8805', endpoints))
        for port, udp in ((51822, 51820), (51832, 51830)):
            unit = retire.relay_unit(port, udp)
            self.assertIn('127.0.0.1:'+str(port), unit); self.assertIn('127.0.0.1:'+str(udp), unit)
            self.assertIn('DynamicUser=yes', unit)

    def test_prometheus_rule_syntax_when_available(self):
        if not shutil.which('promtool'): self.skipTest('promtool not installed; live gate remains')
        cm = rendered('cloud/monitoring/distributed/light.yaml')[1]
        with tempfile.TemporaryDirectory() as td:
            rule = Path(td)/'critical.yml'; rule.write_text(cm['data']['critical.yml'])
            result = subprocess.run(['promtool', 'check', 'rules', str(rule)], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            config = yaml.safe_load(rendered('cloud/monitoring/distributed/light.yaml')[0]['data']['prometheus.yml'])
            config['rule_files'] = [str(rule)]
            path = Path(td)/'prometheus.yml'; path.write_text(yaml.safe_dump(config))
            result = subprocess.run(['promtool', 'check', 'config', str(path)], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)


if __name__ == '__main__': unittest.main()


class AlloyConfigSyntax(unittest.TestCase):
    """13 Nov 2026: a '#' comment in config.alloy crash-looped Alloy (its syntax only has // and /* */ comments)."""
    def test_no_hash_comments_in_alloy_config(self):
        import re
        import yaml
        docs = list(yaml.safe_load_all((ROOT/'cloud/monitoring/manifests/85-alloy.yaml').read_text()))
        config = next(d['data']['config.alloy'] for d in docs if d and d.get('kind') == 'ConfigMap')
        for number, line in enumerate(config.splitlines(), 1):
            code = re.sub(r'"(?:[^"\\]|\\.)*"', '""', line)   # ignore '#' inside strings
            self.assertNotIn('#', code, f'config.alloy line {number}: use // for comments')

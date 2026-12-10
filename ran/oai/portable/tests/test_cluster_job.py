import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parents[1]
RIC_ID = '6a595d8b243601b7148f60b5cb2cec47658e58c5-123456abcdef'
spec = importlib.util.spec_from_file_location('cluster', HERE / 'cluster-job.py')
cluster = importlib.util.module_from_spec(spec); spec.loader.exec_module(cluster)


class JobTests(unittest.TestCase):
    def test_build_resources_and_cache(self):
        j = cluster.job('test-build', 'ubuntu:22.04', 'build', 'oai-build-test')
        spec = j['spec']['template']['spec']; c, = spec['containers']
        self.assertEqual(spec['nodeSelector'], {'kubernetes.io/hostname': 'control-plane'})
        self.assertEqual(spec['tolerations'], [{'key': 'node-role.kubernetes.io/control-plane', 'operator': 'Exists', 'effect': 'NoSchedule'}])
        self.assertFalse(spec['automountServiceAccountToken'])
        self.assertEqual(c['resources']['limits'], {'cpu': '14', 'memory': '18Gi'})
        self.assertIn({'name': 'JOBS', 'value': '12'}, c['env'])
        self.assertIn({'name': 'E2', 'value': 'ON'}, c['env'])
        self.assertEqual(spec['volumes'][-1]['hostPath']['path'], '/var/lib/netlabs5g-build/cache')
        self.assertIn('flock -n', c['command'][-1])
        self.assertEqual(j['spec']['backoffLimit'], 0)
        self.assertEqual(j['spec']['activeDeadlineSeconds'], 7200)

    def test_distro_pods_have_private_ric_and_separate_network(self):
        for index, image in enumerate(('ubuntu:22.04', 'ubuntu:24.04', 'ubuntu:26.04', 'debian:12', 'debian:13', 'kalilinux/kali-rolling')):
            j = cluster.job('test-distro', image, 'test', index=index, ric_id=RIC_ID)
            spec = j['spec']['template']['spec']; c, = spec['containers']
            self.assertEqual(c['image'], image)
            self.assertIn({'name': 'TEST_INDEX', 'value': str(index)}, c['env'])
            self.assertNotIn('hostNetwork', spec)
            self.assertEqual(spec['nodeSelector'], {'kubernetes.io/hostname': 'control-plane'})
            self.assertEqual(spec['tolerations'], [{'key': 'node-role.kubernetes.io/control-plane', 'operator': 'Exists', 'effect': 'NoSchedule'}])
            self.assertFalse(spec['automountServiceAccountToken'])
            self.assertEqual([v for v in spec['volumes'] if 'hostPath' in v], [
                {'name': 'ric', 'hostPath': {'path': f'/var/lib/netlabs5g-ric/{RIC_ID}', 'type': 'Directory'}}])
            self.assertIn({'name': 'ric', 'mountPath': '/opt/ric', 'readOnly': True}, c['volumeMounts'])
            self.assertEqual(c['securityContext']['capabilities']['add'], ['SYS_NICE', 'IPC_LOCK', 'NET_ADMIN'])
            self.assertNotIn('privileged', c['securityContext'])
            self.assertNotIn('ports', c)
            self.assertEqual(j['spec']['activeDeadlineSeconds'], 1500)

    def test_missing_ric_build_omits_mount(self):
        spec = cluster.job('test', 'ubuntu:22.04', 'test')['spec']['template']['spec']
        self.assertFalse(any('hostPath' in v for v in spec['volumes']))
        self.assertFalse(any(v['mountPath'] == '/opt/ric' for v in spec['containers'][0]['volumeMounts']))

    def test_cli_passes_ric_id_and_index(self):
        result = subprocess.run([sys.executable, str(HERE / 'cluster-job.py'), 'test', 'test-cli', 'debian:13',
                                 '--index', '5', '--ric-id', RIC_ID], check=True, capture_output=True, text=True)
        self.assertEqual(json.loads(result.stdout), cluster.job('test-cli', 'debian:13', 'test', index=5, ric_id=RIC_ID))

    def test_ric_id_cannot_escape_build_directory(self):
        for value in ('../../etc', 'latest', RIC_ID + '/..'):
            with self.assertRaises(ValueError):
                cluster.job('test', 'ubuntu:22.04', 'test', ric_id=value)

    def test_driver_passes_computed_id_and_uploads_helpers(self):
        script = (HERE / 'test-distros.sh').read_text()
        self.assertIn('. "$REPO/ran/ric/cluster/ric-id.sh"', script)
        self.assertIn('RIC_ID=$(ric_id "$REPO")', script)
        self.assertIn('RIC_ARGS=(--ric-id "$RIC_ID")', script)
        self.assertIn('--index "$INDEX" "${RIC_ARGS[@]}" | python3 "$REPO/cloud/k8s-base/placement.py" --job-json | cluster_start', script)
        self.assertIn('ran/oai/portable/test-in-container.sh ran/oai/portable/test-helpers.sh |', script)
        self.assertIn('cluster_wait 1500 > "$LOG" || RC=$?', script)
        self.assertIn('if [ "$RC" != 0 ] || ! grep -aq "^RESULT PASS"', script)

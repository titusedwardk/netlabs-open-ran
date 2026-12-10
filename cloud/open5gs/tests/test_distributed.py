"""Open5GS Helm-style workloads including both MongoDB PVC shapes; no cluster."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import sys
import unittest
from unittest.mock import patch
import yaml

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'cloud/k8s-base'))
import placement

# Minimal, secret-free Helm output structure. The actual vendored chart is also
# rendered below when Helm is installed, without downloading any dependency.
FIXTURE = '''apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: open5gs-mongodb
  namespace: "open5gs"
spec:
  replicas: 1
  template:
    metadata: {labels: {app: mongodb}}
    spec:
      nodeSelector: {kubernetes.io/hostname: worker}
      containers:
        - name: mongodb
          image: bitnami/mongodb:7
  volumeClaimTemplates:
    - metadata:
        name: datadir
      spec:
        accessModes: [ReadWriteOnce]
        resources: {requests: {storage: 8Gi}}
'''


class CorePlacement(unittest.TestCase):
    def test_mongodb_claim_template_and_nf_budgets(self):
        for component in ('mongodb', 'amf', 'smf', 'upf', 'ausf', 'udm', 'udr', 'nrf', 'nssf', 'pcf', 'scp', 'bsf', 'webui'):
            source = FIXTURE.replace('mongodb', component)
            text = placement.render(source, 'distributed')
            value = yaml.safe_load(text)
            self.assertEqual(value['spec']['volumeClaimTemplates'][0]['metadata']['name'], 'datadir')
            self.assertEqual(value['spec']['volumeClaimTemplates'][0]['spec']['storageClassName'], 'netlabs-replicated')
            pod = value['spec']['template']['spec']
            self.assertEqual(pod['affinity'], placement.pod_placement('distributed', 'critical')['affinity'])
            self.assertIn('limits', pod['containers'][0]['resources'])
            self.assertEqual(text, placement.render(text, 'distributed'))
        pvc = 'kind: PersistentVolumeClaim\nmetadata: {name: open5gs-mongodb, namespace: open5gs}\nspec:\n  accessModes: [ReadWriteOnce]\n  storageClassName: local-path\n'
        self.assertEqual(yaml.safe_load(placement.render(pvc, 'distributed'))['spec']['storageClassName'], 'netlabs-replicated')

    def test_post_renderer_consumes_stdin_offline(self):
        result = subprocess.run(['bash', str(ROOT/'cloud/open5gs/distributed-post-render.sh')], input=FIXTURE,
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('netlabs-replicated', result.stdout)

    def test_vendored_helm_render_when_available(self):
        if not shutil.which('helm'): self.skipTest('helm not installed; vendored-chart render is a gated check')
        source = ROOT/'cloud/open5gs/values/5gSA-values.yaml.tmpl'
        with tempfile.TemporaryDirectory() as directory:
            values = Path(directory)/'values.yaml'
            # Source the public lab defaults and supply the renderer's DNS defaults.
            with source.open() as template, values.open('w') as rendered:
                subprocess.run(
                    ['bash', '-c', '. "$1"; export UE_DNS=8.8.8.8 UE_DNS_SECONDARY=8.8.4.4; exec envsubst',
                     'render-test', str(ROOT/'book/lab.env')], stdin=template, stdout=rendered, check=True)
            result = subprocess.run(['helm', 'template', 'open5gs', str(ROOT/'cloud/open5gs/chart'), '-n', 'open5gs',
                                     '-f', str(values),
                                     '--post-renderer', str(ROOT/'cloud/open5gs/distributed-post-render.sh')],
                                    capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for value in yaml.safe_load_all(result.stdout):
            if value and value.get('kind') in ('Deployment', 'StatefulSet'):
                pod = value['spec']['template']['spec']
                self.assertEqual(pod['affinity'], placement.pod_placement('distributed', 'critical')['affinity'])
                for container in pod.get('initContainers', [])+pod['containers']:
                    self.assertIn('resources', container)


if __name__ == '__main__': unittest.main()

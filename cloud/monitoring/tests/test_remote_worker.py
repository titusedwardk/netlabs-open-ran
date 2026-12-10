"""Offline exporter, scrape discovery and SMS routing checks for remote compute."""
import importlib.util
import json
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
MON = ROOT/'cloud/monitoring'
sys.path.insert(0,str(ROOT/'ran/site'))
spec = importlib.util.spec_from_file_location('hub_exporter_remote', MON/'hub-exporter/hub_exporter.py')
hub = importlib.util.module_from_spec(spec);spec.loader.exec_module(hub)


class RemoteMonitoring(unittest.TestCase):
    def test_missing_peer_is_emitted_from_registry(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'registry.json'
            path.write_text(json.dumps({'nodes':[{'wg_ip':'10.200.0.100','name':'dell-worker'}]}))
            with mock.patch.object(hub,'REG',str(path)), mock.patch.dict(hub.state, peers=[], ping={}, ok=1):
                text=hub.render()
        self.assertIn('netlabs5g_compute_registered{node="dell-worker",tunnel_ip="10.200.0.100"} 1',text)
        self.assertIn('netlabs5g_compute_last_handshake_timestamp_seconds{node="dell-worker",tunnel_ip="10.200.0.100"} 0',text)
        self.assertIn('netlabs5g_sites_registered 0',text)

    def test_scrapes_dynamic_nodes_and_sms_route(self):
        text=(MON/'manifests/10-prometheus.yaml').read_text()
        jobs={m[1]:m[0] for m in re.finditer(r'^    - job_name: (\S+).*?(?=^    - job_name:|^---|\Z)',text,re.M|re.S)}
        for name in ('kubelet-cadvisor',):
            self.assertIn('kubernetes_sd_configs: [{role: node}]',jobs[name])
            self.assertNotIn('worker',jobs[name])
        keep=re.search(r"regex: '([^']+)', action: keep",jobs['kube-state-metrics'])[1]
        self.assertIsNotNone(re.fullmatch(keep,''))
        self.assertIn('__meta_kubernetes_pod_node_name',jobs['node-exporter'])
        am=(MON/'manifests/70-alertmanager.yaml').read_text()
        self.assertIn('receiver: ops-sms',am)
        self.assertIn('url: http://netlabs5g-ops.monitoring.svc:8080/api/alertmanager',am)

    def test_remote_rules(self):
        tool=shutil.which('promtool')
        if not tool: self.skipTest('promtool not installed')
        out=subprocess.run([tool,'test','rules','remote_worker_test.yml','host_cpu_test.yml'],cwd=MON/'rules',text=True,capture_output=True)
        self.assertEqual(out.returncode,0,out.stdout+out.stderr)


if __name__=='__main__':unittest.main()

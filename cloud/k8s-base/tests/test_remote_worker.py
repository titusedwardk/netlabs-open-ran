"""Offline safety and data-path regression tests. No hosts contacted; no root/OS mutations."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[1]
sys.path.insert(0, str(BASE))
import placement
import importlib
join = importlib.import_module('remote-join')
migration = importlib.import_module('move-to-remote')
check = importlib.import_module('remote-cluster-check')
spec = importlib.util.spec_from_file_location('site_admin', ROOT/'core/site-admin.py')
site = importlib.util.module_from_spec(spec); spec.loader.exec_module(site)


class Firewall(unittest.TestCase):
    def rules(self, role, ssh=''):
        source = (BASE/'node-harden.sh').read_text()
        fragment = source[source.index('cat > "$RULES" <<NFT'):source.index('nft -c -f "$RULES"')]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'rules'
            env = dict(os.environ, RULES=str(path), ROLE=role, UPLINK='eth0', UNDERLAY_CIDR='10.10.0.0/24',
                       POD_CIDR='10.244.0.0/16', SERVICE_CIDR='10.96.0.0/12', WG_SUBNET='10.200.0.0/24',
                       WG_ADMIN_RANGE='10.200.0.180-10.200.0.191', ADMIN_SSH_SOURCES=ssh,
                       WG_PORT='51820', PUBLIC_WEB='0', PUBLIC_TCP_PORTS='')
            subprocess.run(['bash', '-euc', fragment], env=env, check=True, capture_output=True)
            return path.read_text()

    def test_remote_rejects_sites_before_interface_bypass(self):
        text = self.rules('remote-worker')
        self.assertNotIn('10.200.0.0/24', text)
        self.assertIn('10.200.0.180-10.200.0.191', text)
        self.assertLess(text.index('ct state established,related'), text.index('iifname { "netlabs5g", "wg0" } counter drop'))
        self.assertLess(text.index('iifname { "netlabs5g", "wg0" } counter drop'), text.index('iifname != "eth0" accept'))
        self.assertNotIn('tcp dport 22 accept', text)
        self.assertNotIn('udp dport 51820', text)
        for port in (10250, 9100, 179, 4789, 30000): self.assertNotIn(f'dport {port}', text)
        self.assertNotIn('flush ruleset', text)

    def test_lan_ssh_only_explicit_sources(self):
        text = self.rules('remote-worker', '192.168.50.2/32')
        self.assertIn('ip saddr 192.168.50.2/32 tcp dport 22 accept', text)
        self.assertEqual(text.count('tcp dport 22 accept'), 1)

    def test_cloud_trusts_forwarded_node_source(self):
        for role in ('control-plane', 'worker'):
            text = self.rules(role, '192.0.2.7/32')
            self.assertIn('10.200.0.0/24 } accept', text)
            self.assertEqual('udp dport 51820 accept' in text, role == 'control-plane')


class Enrollment(unittest.TestCase):
    def test_disjoint_exhausted_site_pool(self):
        reg = {'core': {'wg_server_ip': '10.200.0.1'}, 'sites': [{'wg_ip': f'10.200.0.{n}'} for n in range(2,100)],
               'nodes': [], 'clients': []}
        self.assertEqual(site.candidate_ips(reg, 'site'), [])
        self.assertEqual(site.candidate_ips(reg, 'node')[0], '10.200.0.100')
        reg['nodes'] = [{'wg_ip': '10.200.0.100'}]
        self.assertEqual(site.candidate_ips(reg, 'node')[0], '10.200.0.101')
        self.assertEqual(len(site.candidate_ips(reg, 'node')), 19)

    def test_join_parser_pins_endpoint_and_initial_taint(self):
        # Synthetic input generated in memory only; never a live credential.
        cmd = 'kubeadm join 10.10.0.11:6443 --token '+ 'a'*6+'.'+'b'*16+' --discovery-token-ca-cert-hash sha256:'+'c'*64
        conf = join.join_config(cmd, '10.200.0.100')
        self.assertEqual(conf['nodeRegistration']['taints'][0]['effect'], 'NoSchedule')
        self.assertEqual(conf['nodeRegistration']['kubeletExtraArgs']['node-ip'], '10.200.0.100')
        self.assertEqual(conf, join.join_config('sudo '+cmd, '10.200.0.100'))
        for bad in [cmd+'; touch /tmp/no', cmd.replace('10.10.0.11', '1.2.3.4'), cmd+' --ignore-preflight-errors all']:
            with self.assertRaises(ValueError): join.join_config(bad, '10.200.0.100')

    def test_status_and_leave_preview_dont_join(self):
        source = (BASE/'remote-worker.sh').read_text()
        self.assertLess(source.index('if [ "$MODE" = --check ]'), source.index('\npreflight()'))
        self.assertLess(source.index('[ "$YES" = 1 ] || exit 0'), source.index('kubeadm reset -f\n'))
        self.assertNotIn('eval ', source)


class Placement(unittest.TestCase):
    def test_render_all_moved_manifests(self):
        files = [f'cloud/monitoring/manifests/{x}.yaml' for x in ['40-grafana','80-loki','85-alloy']]
        for file in files:
            text = (ROOT/file).read_text()
            remote = placement.render(text, 'remote')
            self.assertNotIn('kubernetes.io/hostname', remote)
            self.assertNotIn('node-role.kubernetes.io/control-plane', remote)
            self.assertIn('netlabs5g.io/remote', remote)
            self.assertIn('requiredDuringSchedulingIgnoredDuringExecution', remote)
            self.assertIn('"values": ["remote"]', remote)
            self.assertEqual(placement.render(remote, 'remote'), remote)

    def test_claim_map_and_job_claims(self):
        claims = {c for w in placement.PVC_MAP.values() for c in w['claims']}
        self.assertEqual(len(claims), 6)
        job = {'kind':'Job','spec':{'template':{'spec':{'nodeSelector':{'kubernetes.io/hostname':'worker'}, 'volumes':[{'persistentVolumeClaim':{'claimName':'netlabs-kb'}}]}}}}
        remote = placement.place_job(job, 'remote')['spec']['template']['spec']
        self.assertNotIn('nodeSelector', remote)
        self.assertEqual(remote['volumes'][0]['persistentVolumeClaim']['claimName'], 'netlabs-kb-remote')
        with self.assertRaises(ValueError): placement.pod_placement('other')

    def test_daemonset_toleration_semantics(self):
        taints = [{'key':'netlabs5g.io/remote','value':'true','effect':'NoSchedule'}]
        self.assertTrue(check.tolerates(taints, [{'operator':'Exists'}]))
        self.assertFalse(check.tolerates(taints, [{'key':'node-role.kubernetes.io/control-plane','operator':'Exists'}]))
        self.assertFalse(check.tolerates(taints, [{'key':'netlabs5g.io/remote','value':'false','effect':'NoSchedule'}]))
        self.assertTrue(check.tolerates(taints, placement.pod_placement('remote')['tolerations']))


class Migration(unittest.TestCase):
    def test_preview_never_contacts_cluster_or_creates_state(self):
        with mock.patch.object(migration.subprocess, 'run', side_effect=AssertionError('network')), \
             mock.patch.object(sys, 'argv', ['move', 'netlabs-ai-cp']):
            migration.main()

    def test_control_plane_source_and_readonly_helper(self):
        pv = {'spec':{'nodeAffinity':{'required':{'nodeSelectorTerms':[{'matchExpressions':[{'key':'kubernetes.io/hostname','operator':'In','values':['control-plane']}]}]}}}}
        self.assertEqual(migration.source_node(pv), 'control-plane')
        helper = migration.helper('ims','copy-test','netlabs-ai-cp-models','control-plane',True)
        self.assertTrue(helper['spec']['containers'][0]['volumeMounts'][0]['readOnly'])
        self.assertTrue(check.tolerates([{'key':'node-role.kubernetes.io/control-plane','effect':'NoSchedule'}], helper['spec']['tolerations']))

    def test_copy_checks_both_exit_codes(self):
        for src_rc, dst_rc in [(1,0),(0,1),(1,1)]:
            src=mock.Mock(); src.wait.return_value=src_rc
            dst=mock.Mock(); dst.wait.return_value=dst_rc
            with mock.patch.object(migration.subprocess, 'Popen', side_effect=[src,dst]):
                with self.assertRaises(RuntimeError): migration.stream_copy(mock.Mock(), 'ims', 'src', 'dst')
                src.wait.assert_called_once(); dst.wait.assert_called_once()

    def test_verifier_detects_corruption_and_counts_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory);(root/'a').write_bytes(b'abc');(root/'large').write_bytes(b'x'*(64*1024*1024));(root/'link').symlink_to('a')
            code = migration.VERIFY.replace("Path('/data')", 'Path('+repr(directory)+')')
            first=json.loads(subprocess.check_output([sys.executable,'-c',code]))
            self.assertEqual(first['files'],2); self.assertEqual(first['bytes'],64*1024*1024+3)
            with (root/'large').open('r+b') as f: f.write(b'y')
            second=json.loads(subprocess.check_output([sys.executable,'-c',code]))
            self.assertEqual(first['bytes'],second['bytes']);self.assertNotEqual(first['sha256_large'],second['sha256_large'])


class PrepFallback(unittest.TestCase):
    def test_bad_checksum_refuses_before_install(self):
        source = (BASE/'node-prep.sh').read_text()
        fragment = source[source.index('binary_install() {'):source.index('apt_install() {')]
        with tempfile.TemporaryDirectory() as temp:
            # Fake downloads only. Correct hash syntax with wrong content must not reach install/systemctl.
            harness = r'''
set -euo pipefail
K8S_VERSION=1.30.14
binary_stage_root=$1
mktemp() { /usr/bin/mktemp -d "$binary_stage_root/stage.XXXXXX"; }
dpkg() { echo amd64; }
curl() {
  if [[ $* == *.sha256 ]]; then printf '%064d\n' 0; return; fi
  local dest
  while [ $# -gt 0 ]; do
    if [ "$1" = -o ]; then dest=$2; break; fi
    shift
  done
  printf 'fixture' > "$dest"
}
install() { echo UNEXPECTED_INSTALL; return 99; }
systemctl() { echo UNEXPECTED_SYSTEMCTL; return 99; }
'''+fragment+'\nbinary_install\n'
            result=subprocess.run(['bash','-c',harness,'test',temp],capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0)
            self.assertIn('FAILED',result.stdout)
            self.assertNotIn('UNEXPECTED',result.stdout+result.stderr)
            self.assertEqual(list(Path(temp).iterdir()),[])

    def test_runtime_versions_never_unpinned(self):
        source=(BASE/'node-prep.sh').read_text()
        self.assertNotIn('|| apt-get install',source)
        self.assertIn('kubelet=$K8S_VERSION-*',source)
        self.assertIn('registry.k8s.io/pause:3.9',source)
        self.assertIn('SystemdCgroup = true',source)
        self.assertIn('kubeadm config images list --kubernetes-version',source)

class MigrationSequence(unittest.TestCase):
    def test_control_plane_model_copy_retains_before_scale_and_reuses_no_source(self):
        events=[]
        def pv(name, node):
            return {'metadata':{'name':name},'spec':{'nodeAffinity':{'required':{'nodeSelectorTerms':[
                {'matchExpressions':[{'key':'kubernetes.io/hostname','operator':'In','values':[node]}]}]}}}}
        deploy={'spec':{'replicas':1,'selector':{'matchLabels':{'app':'netlabs-ai-cp'}},'template':{'spec':{
            'nodeSelector':{'kubernetes.io/hostname':'control-plane'},
            'tolerations':[{'key':'node-role.kubernetes.io/control-plane','operator':'Exists','effect':'NoSchedule'}],
            'containers':[{'name':'ollama','resources':{'limits':{'memory':'20Gi'}}}],
            'volumes':[{'name':'models','persistentVolumeClaim':{'claimName':'netlabs-ai-cp-models'}}]}}}}
        class FakeCluster:
            def __init__(self,hub):pass
            def get(self,kind,name,ns=None):
                if kind=='node':return {'metadata':{'labels':{'netlabs5g.io/location':'remote'}},'status':{'conditions':[{'type':'Ready','status':'True'}]}}
                if kind=='deployment':return deploy
                if kind=='pvc':return {'status':{'phase':'Bound'},'spec':{'volumeName':'new-pv' if name.endswith('-remote') else 'old-pv',
                    'storageClassName':'local-path','accessModes':['ReadWriteOnce'],'resources':{'requests':{'storage':'20Gi'}}}}
                return pv(name,'dell-worker' if name=='new-pv' else 'control-plane')
            def patch(self,kind,name,patch,ns=None):events.append(('patch',kind,name,patch))
            def run(self,*args,data=None):
                events.append(('run',args,json.loads(data) if data else None))
                if 'get' in args and 'pods' in args:return b'{"items":[]}'
                if 'python3' in args:return b'{"files":1,"bytes":123,"sha256_large":{}}'
                return b''
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(migration,'Cluster',FakeCluster), \
             mock.patch.object(migration,'stream_copy') as copy, \
             mock.patch.object(sys,'argv',['move','netlabs-ai-cp','--apply','--state-dir',temp]):
            migration.main()
            state=json.loads((Path(temp)/'netlabs-ai-cp.json').read_text())
        self.assertEqual(events[0],('patch','pv','old-pv',{'spec':{'persistentVolumeReclaimPolicy':'Retain'}}))
        self.assertIn('--replicas=0',events[1][1])
        copy.assert_called_once()
        created=[e[2] for e in events if e[0]=='run' and e[1][:2]==('create','-f')]
        old_helper=next(p for p in created if p['kind']=='Pod' and p['metadata']['name']=='copy-netlabs-ai-cp-models')
        self.assertEqual(old_helper['spec']['nodeSelector']['kubernetes.io/hostname'],'control-plane')
        self.assertEqual(state['claims']['netlabs-ai-cp-models']['pv'],'old-pv')
        patch=next(e[3] for e in events if e[0]=='patch' and e[1]=='deployment')
        self.assertEqual(patch['spec']['template']['spec']['volumes'][0]['persistentVolumeClaim']['claimName'],'netlabs-ai-cp-models-remote')
        self.assertFalse(any(e[0]=='run' and 'delete' in e[1] and ('pv' in e[1] or 'pvc' in e[1]) for e in events))

class InternetPreflight(unittest.TestCase):
    def probe(self, filtered):
        source=(BASE/'remote-worker.sh').read_text()
        function=source[source.index('internet_preflight() {'):source.index('if [ "$MODE" = --preflight-internet ]')]
        harness = r'''set -euo pipefail
die() { echo "$*" >&2; exit 1; }
curl() {
  local target=${@: -1} output
  while [ $# -gt 0 ]; do
    if [ "$1" = -o ]; then output=$2; break; fi
    shift
  done
  if [ "$MOCK_FILTER" = 1 ]; then printf 'Web Filter Violation' > "$output"; printf 200
  else
    printf '{}' > "$output"
    if [[ $target == */v2/ ]]; then printf 401; else printf 200; fi
  fi
}
'''+function+'\ninternet_preflight\n'
        return subprocess.run(['bash','-c',harness],env=dict(os.environ,MOCK_FILTER=str(int(filtered))),text=True,capture_output=True)

    def test_registry_auth_challenges_are_expected(self):
        result=self.probe(False)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(result.stdout.count('PASS HTTPS'),8)

    def test_filter_page_with_http_200_stops_flow(self):
        result=self.probe(True)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('campus web filter',result.stderr)
        self.assertNotIn('PASS HTTPS',result.stdout)


class CloudBoundAudit(unittest.TestCase):
    def test_legacy_cloud_wildcard_tolerations_do_not_fail_audit(self):
        self.assertTrue(check.cloud_bound({'nodeSelector':{'kubernetes.io/hostname':'control-plane'}}))
        self.assertTrue(check.cloud_bound({'affinity':{'podAffinity':{'requiredDuringSchedulingIgnoredDuringExecution':[
            {'topologyKey':'kubernetes.io/hostname','namespaces':['open5gs'],'labelSelector':{'matchLabels':{'app.kubernetes.io/name':'upf'}}}]}}}))
        self.assertFalse(check.cloud_bound({'tolerations':[{'operator':'Exists'}]}))
        self.assertTrue(check.remote_affinity(placement.pod_placement('remote')))
        self.assertFalse(check.remote_affinity(placement.pod_placement('cloud')))

if __name__ == '__main__': unittest.main()

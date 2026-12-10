"""Offline HA safety/ordering contracts. No network, root changes, installs or live kubectl."""
import contextlib
import importlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

BASE = Path(__file__).resolve().parents[1]
HA = BASE / 'ha'
sys.path.insert(0, str(HA))
import common
import convert
import cp_join
import cpu
import leave
import calico
quorum = importlib.import_module('check')
lb = importlib.import_module('api-lb')
spec = importlib.util.spec_from_file_location('ha_guard', BASE/'cluster-guard.py')
guard = importlib.util.module_from_spec(spec); spec.loader.exec_module(guard)
CFG = common.load(HA/'ha.example.json')
PRIMARY, GNB, VOTER = CFG['members']

ORIGINAL = '''apiVersion: kubeadm.k8s.io/v1beta3
kind: ClusterConfiguration
apiServer:
  certSANs:
  - custom.internal
  extraArgs:
    audit-log-maxage: "7"
  timeoutForControlPlane: 4m0s
certificatesDir: /etc/kubernetes/pki
clusterName: netlabs5g-campus
controllerManager: {}
dns: {}
etcd:
  local:
    dataDir: /var/lib/etcd
imageRepository: registry.k8s.io
kubernetesVersion: v1.30.14
networking:
  dnsDomain: cluster.local
  podSubnet: 10.245.0.0/16
  serviceSubnet: 10.96.0.0/12
scheduler: {}
'''


def node(m):
    return {'metadata': {'name': m['name']}, 'status': {'addresses': [{'type': 'InternalIP', 'address': m['ip']}]},
            'spec': {'podCIDR': '10.245.0.0/24'}}


class Guard(unittest.TestCase):
    def check(self, items, expected):
        return guard.check({'items': items}, 'core1', '10.10.0.11', 'core1',
                           '10.10.0.11', '10.245.0.0/16', expected_nodes=expected)

    def test_exact_mesh_set_overrides_legacy_ip_and_rejects_unknown_or_missing(self):
        expected = ' '.join(m['name']+'='+m['ip'] for m in CFG['members'])
        nodes = [node(m) for m in CFG['members']]
        self.check(nodes, expected)
        for bad in (nodes[:-1], nodes+[node(dict(GNB, name='foreign'))], [node(dict(PRIMARY, ip='10.10.0.11'))]+nodes[1:]):
            with self.assertRaises(ValueError): self.check(bad, expected)
        with self.assertRaises(ValueError): self.check(nodes, expected+' core1=10.202.0.1')

    def test_profile_source_does_not_leak_expected_nodes(self):
        text = (BASE/'deploy-common.sh').read_text()
        self.assertIn('POD_CIDR EXPECTED_NODES', text)


class Config(unittest.TestCase):
    def test_lb_health_backend_and_hosts_idempotence(self):
        rendered = lb.render(CFG)
        self.assertIn('bind 127.0.0.1:7443', rendered)
        self.assertIn('http-check expect status 200', rendered)
        self.assertIn('check check-ssl verify none', rendered)
        for m in CFG['members']:
            # Members held out of the LB (voter until its join) must not be backends.
            (self.assertIn if m.get('lb', True) else self.assertNotIn)(m['ip']+':6443', rendered)
        source = '127.0.0.1 localhost\n10.10.0.11 api.netlabs5g.internal other # preserved alias\n'
        first = lb.hosts(source, True)
        self.assertEqual(first, lb.hosts(first, True))
        self.assertIn('10.10.0.11\tother', first)
        self.assertEqual(first.count('api.netlabs5g.internal'), 1)
        self.assertNotIn('api.netlabs5g.internal', lb.hosts(first, False))

    def test_kubeadm_changes_preserve_other_settings(self):
        result = convert.cluster_config(ORIGINAL, CFG)
        self.assertIn('podSubnet: 10.245.0.0/16', result)
        self.assertIn('audit-log-maxage: "7"', result)
        self.assertIn('custom.internal', result)
        self.assertIn('controlPlaneEndpoint: "api.netlabs5g.internal:7443"', result)
        self.assertIn('node-monitor-grace-period: "20s"', result)
        self.assertIn('default-unreachable-toleration-seconds: "30"', result)
        for m in CFG['members']:
            self.assertIn(m['ip'], result); self.assertIn(m['lan_ip'], result)
        with self.assertRaises(ValueError): convert.cluster_config(ORIGINAL.replace('controllerManager: {}', 'controllerManager: {extraArgs: {foo: bar}}'), CFG)
        with self.assertRaises(ValueError): convert.cluster_config(ORIGINAL.replace('10.245.0.0/16', '10.244.0.0/16'), CFG)
        with self.assertRaises(ValueError): convert.cluster_config(ORIGINAL.replace('v1.30.14', 'v1.31.0'), CFG)

    def test_node_ip_replacement_preserves_resolver_and_is_idempotent(self):
        flags = 'OTHER=yes\nKUBELET_EXTRA_ARGS="--resolv-conf=/run/systemd/resolve/resolv.conf --node-ip=10.10.0.11"\n'
        first = convert.replace_node_ip(flags, PRIMARY['ip'])
        self.assertIn('--resolv-conf=/run/systemd/resolve/resolv.conf', first)
        self.assertNotIn('10.10.0.11', first)
        self.assertEqual(first.count('--node-ip='), 1)
        self.assertEqual(first, convert.replace_node_ip(first, PRIMARY['ip']))

    def test_cpu_partition_rejects_overlap_or_missing_cpu_and_sizes_memory(self):
        cfg = json.loads((HA/'cpu.example.json').read_text())
        cpu.validate(cfg, set(range(20)))
        for changed in (dict(cfg, gnb_cpus='0-15'), dict(cfg, cluster_cpus='0-7,16-18')):
            with self.assertRaises(ValueError): cpu.validate(changed, set(range(20)))
        result = cpu.kubelet_config('apiVersion: kubelet.config.k8s.io/v1beta1\nresolvConf: /etc/resolv.conf\n', cfg)
        self.assertIn('"memory": "2Gi"', result)
        self.assertIn('"cpu": "8500m"', result)
        bad = dict(cfg, system_reserved=dict(cfg['system_reserved'], cpu='500m'))
        with self.assertRaisesRegex(ValueError, 'gNB threads'): cpu.validate(bad, set(range(20)))
        self.assertIn('"memory.available": "750Mi"', result)
        self.assertIn('resolvConf: /etc/resolv.conf', result)
        self.assertIn('CPUAffinity=\nCPUAffinity=8-15', cpu.unit('8-15'))

    def test_calico_only_exact_existing_pool_and_budget(self):
        inst = {'spec': {'calicoNetwork': {'ipPools': [{'cidr': CFG['pod_cidr'], 'encapsulation': 'VXLANCrossSubnet', 'blockSize': 26}]}}}
        pools = {'items': [{'metadata': {'name': 'campus'}, 'spec': {'cidr': CFG['pod_cidr']}}]}
        patch, name = calico.plan(inst, pools, CFG)
        network = patch['spec']['calicoNetwork']
        self.assertEqual(name, 'campus'); self.assertEqual(network['mtu'], 1420-50)
        self.assertEqual(network['ipPools'][0]['encapsulation'], 'VXLAN')
        self.assertEqual(network['nodeAddressAutodetectionV4']['kubernetes'], 'NodeInternalIP')
        with self.assertRaises(ValueError): calico.plan(inst, {'items': []}, CFG)


class Credentials(unittest.TestCase):
    def command(self):
        # Deliberately synthetic; no real join credentials in fixtures or output.
        return ('kubeadm join '+common.ENDPOINT+' --token '+'a'*6+'.'+'b'*16+
                ' --discovery-token-ca-cert-hash sha256:'+'c'*64+' --control-plane --certificate-key '+'d'*64)

    def test_join_is_stacked_with_mesh_and_role_specific_taints(self):
        for m in (GNB, VOTER):
            conf = cp_join.join_config('sudo '+self.command(), m)
            self.assertEqual(conf['controlPlane']['localAPIEndpoint']['advertiseAddress'], m['ip'])
            registration = conf['nodeRegistration']
            self.assertEqual(registration['name'], m['name'])
            self.assertEqual(registration['kubeletExtraArgs']['node-ip'], m['ip'])
            if m['role'] == 'gnb-node':
                self.assertEqual(registration['taints'], [])
                self.assertIn('netlabs5g.io/storage=true', registration['kubeletExtraArgs']['node-labels'])
            else:
                self.assertEqual(registration['taints'][0]['key'], 'netlabs5g.io/voter')

    def test_parser_refuses_extra_flags_wrong_endpoint_and_injection(self):
        for command in (self.command()+' --ignore-preflight-errors all', self.command()+'; touch /tmp/unsafe',
                        self.command().replace(common.ENDPOINT, '10.10.0.11:6443'),
                        self.command().replace('--control-plane ', ''), self.command()+' --control-plane'):
            with self.assertRaises(ValueError): cp_join.join_config(command, GNB)

    def test_credential_issuer_uses_stdin_key_and_tty_only(self):
        calls = []
        terminal = io.StringIO()
        class Tty:
            def __enter__(self): return terminal
            def __exit__(self, *args): pass
        def run(args, data=None):
            calls.append((args, data))
            if 'get' in args:
                return json.dumps({'data': {'ClusterConfiguration': ORIGINAL}})
            return self.command().split(' --control-plane')[0] if 'token' in args else ''
        with mock.patch.object(cp_join, 'api_ready'), mock.patch.object(cp_join, 'etcd'), \
             mock.patch('builtins.open', return_value=Tty()), mock.patch.object(cp_join, 'run', side_effect=run), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            cp_join.issue_credentials()
        init = json.loads(calls[1][1].split('\n---\n')[0])
        self.assertEqual(len(init['certificateKey']), 64)
        self.assertNotIn(init['certificateKey'], repr(calls[1][0]))
        self.assertIn('--ttl=10m', calls[2][0])
        self.assertIn('--certificate-key', terminal.getvalue())
        self.assertNotIn(init['certificateKey'], output.getvalue())

    def test_subprocess_failure_omits_credential_output(self):
        result = subprocess.CompletedProcess([], 17, 'sensitive-output', 'sensitive-error')
        with mock.patch.object(common.subprocess, 'run', return_value=result):
            with self.assertRaisesRegex(RuntimeError, r'exit 17') as error:
                common.run(['kubeadm', 'join', '--config', '/dev/stdin'], data='private material')
        self.assertNotIn('sensitive', str(error.exception))
        self.assertNotIn('private', str(error.exception))


class MutationGates(unittest.TestCase):
    def test_successful_join_repeat_is_readonly_without_credentials(self):
        current = [{'name': GNB['name'], 'peerURLs': ['https://'+GNB['ip']+':2380']}]
        labels = {'netlabs5g.io/role': 'gnb-node', 'netlabs5g.io/storage': 'true', 'netlabs5g.io/location': 'campus'}
        calls = []
        def run(args, **kw):
            calls.append(args)
            return 'v1.30.14' if 'version' in args else json.dumps({'metadata': {'labels': labels}})
        with mock.patch.object(cp_join, 'mesh_ready'), mock.patch.object(cp_join, 'members', return_value=current), \
             mock.patch.object(cp_join, 'run', side_effect=run), mock.patch.object(Path, 'exists', return_value=True), \
             mock.patch.object(cp_join, 'gates'), mock.patch.object(cp_join, 'etcd') as etcd, \
             mock.patch('builtins.open', side_effect=AssertionError('credential prompt')), \
             contextlib.redirect_stdout(io.StringIO()):
            cp_join.join(CFG, GNB)
        self.assertFalse(any('join' in args for args in calls))
        etcd.assert_called_once_with('endpoint', 'health', '--cluster')

    def test_conversion_orders_backup_member_update_certs_manifest_and_health_gates(self):
        events = []
        with tempfile.TemporaryDirectory() as directory:
            fixture = Path(directory)
            real_path = Path
            def mapped(name, *args):
                path = real_path(name, *args)
                return fixture/str(path).lstrip('/') if path.is_absolute() and not str(path).startswith(directory) else path
            for cert in ('apiserver', 'etcd/server', 'etcd/peer'):
                for suffix in ('.crt', '.key'):
                    path = mapped('/etc/kubernetes/pki', cert+suffix)
                    path.parent.mkdir(parents=True, exist_ok=True); path.write_text('fixture')
            dest = fixture/'backup'; dest.mkdir()
            (dest/'state.json').write_text('{"phase":"backed-up"}')
            def fake_backup(*args):
                events.append('backup'); return dest
            def run(args, **kwargs):
                events.append(tuple(args))
                if args[:2] == ['kubeadm', 'version']: return 'v1.30.14'
                if any('projectcalico' in a for a in args):
                    return PRIMARY['ip'] + '/32'
                if 'get' in args and 'kube-proxy' in args:
                    return json.dumps({'data': {'kubeconfig.conf': 'clusters:\n- cluster:\n    server: https://10.10.0.11:6443\n'}})
                if 'get' in args: return json.dumps({'data': {'ClusterConfiguration': ORIGINAL}})
                return ''
            def write(path, value):
                events.append(('write', str(path))); common.write(mapped(path), value)
            def wait(description, callback):
                events.append(('gate', description)); callback()
            with mock.patch.object(convert, 'Path', side_effect=mapped), \
                 mock.patch.object(convert, 'run', side_effect=run), mock.patch.object(convert, 'write', side_effect=write), \
                 mock.patch.object(convert, 'mesh_ready'), mock.patch.object(convert, 'api_ready'), \
                 mock.patch.object(convert, 'pods_ready'), mock.patch.object(convert, 'node_ready'), \
                 mock.patch.object(convert, 'validate_single', return_value={'ID': 1, 'peerURLs': ['https://'+PRIMARY['lan_ip']+':2380']}), \
                 mock.patch.object(convert, 'etcd', side_effect=lambda *args: events.append(args)), \
                 mock.patch.object(convert, 'backup', side_effect=fake_backup), mock.patch.object(convert, 'wait', side_effect=wait), \
                 mock.patch.object(convert, 'gates', side_effect=lambda *args: events.append('gates')), \
                 mock.patch.object(convert, 'refresh_discovery'), mock.patch.object(convert, 'kubeconfigs'), \
                 mock.patch.object(cp_join, 'issue_credentials', side_effect=lambda: events.append('upload-certs')), \
                 contextlib.redirect_stdout(io.StringIO()):
                convert.convert(CFG, PRIMARY)
            peer_update = next(i for i,e in enumerate(events) if isinstance(e, tuple) and e[:2] == ('member', 'update'))
            cert = next(i for i,e in enumerate(events) if isinstance(e, tuple) and 'certs' in e)
            manifest = next(i for i,e in enumerate(events) if isinstance(e, tuple) and e[:5] == ('kubeadm', 'init', 'phase', 'etcd', 'local'))
            self.assertLess(events.index('backup'), peer_update)
            self.assertLess(peer_update, cert); self.assertLess(cert, manifest)
            self.assertGreater(events.index('upload-certs'), events.index('gates'))
            self.assertEqual(json.loads((dest/'state.json').read_text())['phase'], 'complete')
            restart = [i for i, e in enumerate(events) if isinstance(e, tuple) and 'daemonset/kube-proxy' in e and 'restart' in e]
            self.assertEqual(len(restart), 1)

    def test_rollback_refuses_membership_change_before_touching_host_state(self):
        with tempfile.TemporaryDirectory() as directory:
            backups = Path(directory); dest = backups/'one'; dest.mkdir()
            (dest/'state.json').write_text(json.dumps({'member': PRIMARY, 'old_members': [{'ID': 1}]}))
            with mock.patch.object(convert, 'BACKUPS', backups), \
                 mock.patch.object(convert, 'members', return_value=[{'ID': 1}, {'ID': 2}]), \
                 mock.patch.object(convert, 'run', side_effect=AssertionError('host mutation')), \
                 mock.patch.object(convert, 'etcd', side_effect=AssertionError('member mutation')):
                with self.assertRaisesRegex(RuntimeError, 'membership changed'): convert.rollback(dest)

    def test_every_preview_has_no_subprocess_or_filesystem_mutation(self):
        for module, args in ((lb, ['--node', PRIMARY['name']]),
                             (convert, ['--node', PRIMARY['name']]),
                             (cp_join, ['--node', GNB['name'], '--role', 'gnb-node']),
                             (leave, ['--node', VOTER['name'], '--local-node', PRIMARY['name']]),
                             (calico, []), (cpu, ['--config', str(HA/'cpu.example.json')])):
            with self.subTest(module=module.__name__), \
                 mock.patch.object(sys, 'argv', ['script', '--config', str(HA/'ha.example.json')]+args), \
                 mock.patch.object(common.subprocess, 'run', side_effect=AssertionError('host contact')), \
                 mock.patch.object(Path, 'write_text', side_effect=AssertionError('write')), \
                 mock.patch.object(Path, 'mkdir', side_effect=AssertionError('mkdir')), \
                 contextlib.redirect_stdout(io.StringIO()):
                module.main()

    def test_refuse_conversion_when_member_set_changed(self):
        with mock.patch.object(convert, 'members', return_value=[{'name': 'a'}, {'name': 'b'}]), \
             mock.patch.object(convert, 'run', side_effect=AssertionError('mutation')):
            with self.assertRaisesRegex(RuntimeError, 'single etcd member'): convert.validate_single(PRIMARY)

    def test_clean_leave_removes_etcd_before_workload_or_node_changes(self):
        events = []
        m = {'name': VOTER['name'], 'peerURLs': ['https://'+VOTER['ip']+':2380'], 'ID': 123}
        with mock.patch.object(leave, 'api_ready'), \
             mock.patch.object(leave, 'members', return_value=[m, {'name': 'one'}, {'name': 'two'}]), \
             mock.patch.object(leave, 'etcd', side_effect=lambda *args: events.append(args)), \
             mock.patch.object(leave, 'run', side_effect=lambda args, **kw: events.append(args)), \
             contextlib.redirect_stdout(io.StringIO()):
            leave.remove(CFG, VOTER['name'], PRIMARY['name'])
        removal = events.index(('member', 'remove', '7b'))
        cordon = next(i for i,e in enumerate(events) if 'cordon' in e)
        self.assertLess(removal, cordon)


class Quorum(unittest.TestCase):
    def test_one_loss_requires_two_healthy_endpoints_and_one_leader(self):
        current = [dict(name=m['name'], peerURLs=['https://'+m['ip']+':2380']) for m in CFG['members']]
        def endpoint(*args):
            if any(VOTER['ip'] in s for s in args): raise RuntimeError('offline')
            if 'status' in args:
                return json.dumps([{'Status': {'leader': 7, 'header': {'cluster_id': 1}}}])
            return ''
        with mock.patch.object(quorum, 'members', return_value=current), \
             mock.patch.object(quorum, 'etcd', side_effect=endpoint), \
             mock.patch.object(quorum, 'node_ready'), mock.patch.object(quorum, 'api_ready'), \
             contextlib.redirect_stdout(io.StringIO()):
            quorum.check(CFG, True)
            with self.assertRaisesRegex(RuntimeError, 'quorum'): quorum.check(CFG, False)


class Firewall(unittest.TestCase):
    def rules(self, role):
        source = (BASE/'node-harden.sh').read_text()
        fragment = source[source.index('cat > "$RULES" <<NFT'):source.index('nft -c -f "$RULES"')]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'rules'
            env = dict(os.environ, RULES=str(path), ROLE=role, HA_ROLE='1', MESH_SUBNET='10.202.0.0/24',
                       MESH_PORT='51830', MESH_UPLINK_SOURCES='' if role == 'voter' else '10.0.0.0/8', UPLINK='eth0',
                       UNDERLAY_CIDR='10.10.0.0/24', POD_CIDR='10.245.0.0/16', SERVICE_CIDR='10.96.0.0/12',
                       WG_SUBNET='10.200.0.0/24', WG_ADMIN_RANGE='10.200.0.180-10.200.0.191',
                       ADMIN_SSH_SOURCES='10.0.0.0/8', WG_PORT='51820', PUBLIC_WEB='0', PUBLIC_TCP_PORTS='')
            subprocess.run(['bash', '-euc', fragment], env=env, check=True, capture_output=True)
            return path.read_text()

    def test_mesh_only_host_ports_precede_tunnel_and_interface_bypasses(self):
        for role in ('campus-primary', 'gnb-node', 'voter'):
            rules = self.rules(role)
            self.assertIn('iifname "netlabs-mesh" ip saddr 10.202.0.0/24 accept', rules)
            self.assertIn('ip saddr { 10.202.0.0/24, 10.245.0.0/16 } tcp dport 10250 accept', rules)
            for token in ('ct state established,related accept', 'iifname != "eth0" accept',
                          'iifname { "netlabs5g", "wg0" } ip saddr'):
                self.assertLess(rules.index('tcp dport { 2379, 2380, 6443 } counter drop'), rules.index(token))
            self.assertEqual('udp dport 51830 accept' in rules, role != 'voter')
        self.assertIn('9110', self.rules('gnb-node'))


if __name__ == '__main__': unittest.main()


class KubeProxyEndpoint(unittest.TestCase):
    """13 Nov 2026 review: joined nodes' kube-proxy must reach the API through the shared endpoint."""
    def test_rewrites_only_server(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ha'))
        import convert
        kc = 'apiVersion: v1\nclusters:\n- cluster:\n    certificate-authority: /var/lib/kube-proxy/ca.crt\n    server: https://10.10.0.11:6443\n  name: default\n'
        out = convert.kube_proxy_kubeconfig(kc, 'api.netlabs5g.internal:7443')
        self.assertIn('    server: https://api.netlabs5g.internal:7443\n', out)
        self.assertIn('certificate-authority: /var/lib/kube-proxy/ca.crt', out)
        with self.assertRaises(RuntimeError):
            convert.kube_proxy_kubeconfig('clusters: []\n', 'x:1')


class HaRoleFirewallReview(unittest.TestCase):
    """13 Nov 2026 review fixes: keep site monitoring/admin on gnb-node and peer forwarding on the cloud voter."""
    def rules(self, role, extra=None):
        base = Path(__file__).resolve().parents[1]
        source = (base/'node-harden.sh').read_text()
        fragment = source[source.index('cat > "$RULES" <<NFT'):source.index('nft -c -f "$RULES"')]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'rules'
            env = dict(os.environ, RULES=str(path), ROLE=role, UPLINK='eth0', UNDERLAY_CIDR='10.10.0.0/24',
                       POD_CIDR='10.245.0.0/16', SERVICE_CIDR='10.96.0.0/12', WG_SUBNET='10.200.0.0/24',
                       WG_ADMIN_RANGE='10.200.0.180-10.200.0.191', ADMIN_SSH_SOURCES='10.0.0.0/8',
                       WG_PORT='51820', PUBLIC_WEB='0', PUBLIC_TCP_PORTS='', HA_ROLE='1', **(extra or {}))
            subprocess.run(['bash', '-euc', fragment], env=env, check=True, capture_output=True)
            return path.read_text()

    def test_gnb_node_keeps_hub_scrape_and_laptop_admin(self):
        text = self.rules('gnb-node')
        self.assertIn('ip saddr { 10.200.0.1, 10.200.0.100, 10.200.0.101, 10.245.0.0/16 } tcp dport 9110 accept', text)
        self.assertIn('ip saddr { 10.200.0.2 } tcp dport 22 accept', text)
        self.assertLess(text.index('tcp dport 22 accept'), text.index('iifname { "netlabs5g", "wg0" } counter drop'))
        gtpu = 'ip saddr { 10.200.0.1, 10.200.0.100, 10.200.0.101, 10.201.0.0/24, 10.245.0.0/16 } udp dport 2152 accept'
        self.assertIn(gtpu, text)
        self.assertLess(text.index(gtpu), text.index('iifname { "netlabs5g", "wg0" } counter drop'))
        custom = self.rules('gnb-node', {'ADMIN_TUNNEL_SOURCES': '10.200.0.2 10.200.0.185'})
        self.assertIn('ip saddr { 10.200.0.2, 10.200.0.185 } tcp dport 22 accept', custom)

    def test_voter_forwards_between_tunnel_peers_but_not_to_itself(self):
        text = self.rules('voter')
        line = 'iifname { "netlabs5g", "wg0" } ip daddr { 10.200.0.0/24, 10.10.0.0/24 } fib daddr type != local accept'
        self.assertIn(line, text)
        self.assertLess(text.index(line), text.index('iifname { "netlabs5g", "wg0" } counter drop'))


class LbVerifiesClusterCa(unittest.TestCase):
    """13 Nov 2026: the old cloud API on the voter's mesh IP answered /readyz and was load-balanced."""
    def test_ca_file_forces_verified_health_checks(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ha'))
        spec = importlib.util.spec_from_file_location('api_lb_t', Path(__file__).resolve().parents[1] / 'ha' / 'api-lb.py')
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        cfg = json.loads((Path(__file__).resolve().parents[1] / 'ha' / 'ha.example.json').read_text())
        cfg['ca_file'] = '/etc/kubernetes/pki/ca.crt'
        text = mod.render(cfg)
        self.assertIn('check-ssl verify required ca-file /etc/kubernetes/pki/ca.crt', text)
        self.assertNotIn('verify none', text)
        self.assertNotIn('10.202.0.3:6443', text)


class HiddenPromptTerminal(unittest.TestCase):
    """13 Nov 2026 live: open('/dev/tty', 'r+') raised 'File or stream is not seekable' before the prompt."""
    def test_tty_opened_write_only_for_getpass_prompt(self):
        base = Path(__file__).resolve().parents[1]
        for rel in ('ha/cp_join.py', 'remote-join.py'):
            text = (base / rel).read_text()
            self.assertNotIn("open('/dev/tty', 'r+')", text, rel)


class CalicoAddressRefresh(unittest.TestCase):
    """13 Nov 2026 live: after the node-ip move calico-node kept 10.10.0.11/23 and BGP never peered."""
    def test_restarts_only_when_stale(self):
        calls = []
        def run(args, **kw):
            calls.append(args)
            if 'jsonpath={.metadata.annotations.projectcalico\\.org/IPv4Address}' in args:
                return state['addr']
            return ''
        def wait(desc, check):
            state['addr'] = '10.202.0.1/32'; check()
        state = {'addr': '10.10.0.11/23'}
        with mock.patch.object(convert, 'run', side_effect=run), mock.patch.object(convert, 'wait', side_effect=wait):
            convert.refresh_calico_address({'name': 'core1', 'ip': '10.202.0.1'})
        self.assertTrue(any('delete' in a and 'spec.nodeName=core1' in a for a in calls))
        calls.clear(); state['addr'] = '10.202.0.1/32'
        with mock.patch.object(convert, 'run', side_effect=run):
            convert.refresh_calico_address({'name': 'core1', 'ip': '10.202.0.1'})
        self.assertFalse(any('delete' in a for a in calls))

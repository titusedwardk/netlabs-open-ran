#!/usr/bin/env python3
"""Hidden, stdin-only control-plane join material. No secret-bearing argv/env/files."""
import argparse
import getpass
import json
from pathlib import Path
import re
import secrets
import shlex
import socket
import warnings
from common import (ENDPOINT, K, api_ready, etcd, gates, load, member_for, members,
                    mesh_ready, root, run, wait)


def join_config(command, member):
    args = shlex.split(command)
    if args[:1] == ['sudo']:
        args = args[1:]
    if args[:3] != ['kubeadm', 'join', ENDPOINT]:
        raise ValueError('join endpoint must be the local API endpoint')
    args = args[3:]
    if args.count('--control-plane') != 1:
        raise ValueError('exactly one --control-plane is required')
    args.remove('--control-plane')
    if len(args) != 6:
        raise ValueError('unexpected join flags')
    flags = dict(zip(args[::2], args[1::2]))
    if set(flags) != {'--token', '--discovery-token-ca-cert-hash', '--certificate-key'}:
        raise ValueError('unexpected join flags')
    for flag, pattern in (('--token', r'[a-z0-9]{6}\.[a-z0-9]{16}'),
                          ('--discovery-token-ca-cert-hash', r'sha256:[a-f0-9]{64}'),
                          ('--certificate-key', r'[a-f0-9]{64}')):
        if not re.fullmatch(pattern, flags[flag]):
            raise ValueError('invalid join material')
    role = member['role']
    if role not in ('gnb-node', 'voter'):
        raise ValueError('join supports gnb-node or voter')
    labels = f'netlabs5g.io/role={role},netlabs5g.io/location=' + ('campus' if role == 'gnb-node' else 'cloud')
    labels += ',netlabs5g.io/storage=' + ('true' if role == 'gnb-node' else 'false')
    return {'apiVersion': 'kubeadm.k8s.io/v1beta3', 'kind': 'JoinConfiguration',
            'discovery': {'bootstrapToken': {'apiServerEndpoint': ENDPOINT, 'token': flags['--token'],
                'caCertHashes': [flags['--discovery-token-ca-cert-hash']]}},
            'controlPlane': {'localAPIEndpoint': {'advertiseAddress': member['ip'], 'bindPort': 6443},
                             'certificateKey': flags['--certificate-key']},
            'nodeRegistration': {'name': member['name'], 'criSocket': 'unix:///run/containerd/containerd.sock',
                'taints': [] if role == 'gnb-node' else [{'key': 'netlabs5g.io/voter', 'value': 'true', 'effect': 'NoSchedule'}],
                'kubeletExtraArgs': {'node-ip': member['ip'], 'node-labels': labels}}}


def issue_credentials():
    api_ready(); etcd('endpoint', 'health')
    # Prove there is a private terminal BEFORE creating/uploading any credentials.
    # Never print the material to stdout/stderr (which may be captured by sudo/logs).
    with open('/dev/tty', 'w') as tty:
        key = secrets.token_hex(32)
        init = {'apiVersion': 'kubeadm.k8s.io/v1beta3', 'kind': 'InitConfiguration', 'certificateKey': key}
        cm = json.loads(run(K + ['-n', 'kube-system', 'get', 'cm', 'kubeadm-config', '-o', 'json']))
        run(['kubeadm', 'init', 'phase', 'upload-certs', '--upload-certs', '--config', '/dev/stdin'],
            data=json.dumps(init) + '\n---\n' + cm['data']['ClusterConfiguration'])
        command = run(['kubeadm', 'token', 'create', '--ttl=10m', '--print-join-command']).strip()
        # kubeadm chooses controlPlaneEndpoint from its ConfigMap. Refuse an old endpoint.
        if shlex.split(command)[:3] != ['kubeadm', 'join', ENDPOINT]:
            raise RuntimeError('kubeadm endpoint is not migrated; no join command displayed')
        tty.write('\nPrivate terminal only. Paste at the destination HIDDEN prompt; do not record this terminal.\n')
        tty.write(command + ' --control-plane --certificate-key ' + key + '\n')
        tty.flush()
    print('Uploaded shared certs (two-hour kubeadm expiry); issued ten-minute bootstrap token to private terminal.')


def join(cfg, m):
    mesh_ready(cfg, m)
    if run(['kubeadm', 'version', '-o', 'short']).strip() != 'v1.30.14':
        raise RuntimeError('requires kubeadm v1.30.14')
    if Path('/etc/kubernetes/kubelet.conf').exists() or Path('/var/lib/etcd/member').exists():
        # A repeated successful invocation is read-only. Partial/foreign state must
        # never cause another member-add or a destructive automatic reset.
        current = members()
        matches = [n for n in current if n['name'] == m['name'] and
                   n['peerURLs'] == ['https://' + m['ip'] + ':2380'] and not n.get('isLearner')]
        if len(matches) != 1:
            raise RuntimeError('existing/partial cluster state: inspect membership before rejoin/reset')
        node = json.loads(run(K + ['get', 'node', m['name'], '-o', 'json']))
        labels = node['metadata'].get('labels', {})
        taints = node.get('spec', {}).get('taints', [])
        voter_taint = {'key': 'netlabs5g.io/voter', 'value': 'true', 'effect': 'NoSchedule'}
        if labels.get('netlabs5g.io/role') != m['role'] or labels.get('netlabs5g.io/storage') != ('true' if m['role'] == 'gnb-node' else 'false') or \
                labels.get('netlabs5g.io/location') != ('campus' if m['role'] == 'gnb-node' else 'cloud') or \
                any(t['key'] == 'node-role.kubernetes.io/control-plane' for t in taints) or \
                (m['role'] == 'voter' and voter_taint not in taints) or \
                (m['role'] == 'gnb-node' and voter_taint in taints):
            raise RuntimeError('existing join role/taints differ; reconcile explicitly')
        gates(m); etcd('endpoint', 'health', '--cluster')
        print('Already joined and healthy; no credentials requested or state changed.'); return
    defaults = Path('/etc/default/kubelet')
    if defaults.exists():
        # /etc/default overrides kubeadm-flags.env. Refuse a stale LAN node-ip
        # before a join can add a voting member with an unreachable kubelet.
        from convert import replace_node_ip
        text = defaults.read_text()
        replace_node_ip(text, m['ip'])  # validate quoting/duplicates without writing
        if '--node-ip' in text and re.findall(r'--node-ip=([0-9.]+)', text) != [m['ip']]:
            raise RuntimeError('stale /etc/default/kubelet node-ip; reconcile to the mesh IP before join')
    # No getpass fallback to echoed stdin. Fail without a controlling terminal.
    with open('/dev/tty', 'w') as tty:
        with warnings.catch_warnings():
            warnings.simplefilter('error', getpass.GetPassWarning)
            try:
                command = getpass.getpass('Paste short-lived control-plane join command (hidden): ', stream=tty)
            except getpass.GetPassWarning:
                raise RuntimeError('hidden terminal input is unavailable; refusing echoed fallback') from None
    try:
        config = join_config(command, m)
    except ValueError:
        raise ValueError('invalid join command; material was not used or logged') from None
    # all output is captured, never logged; failures contain no command/config text.
    run(['kubeadm', 'join', '--config', '/dev/stdin'], data=json.dumps(config), timeout=900)
    wait('API after join', api_ready)
    # Kubeadm may append its standard control-plane taint even for taints: []. Remove
    # only that key, preserving other taints, after validating the registered role.
    run(K + ['label', 'node', m['name'], 'netlabs5g.io/role=' + m['role'],
             'netlabs5g.io/storage=' + ('true' if m['role'] == 'gnb-node' else 'false'),
             'netlabs5g.io/location=' + ('campus' if m['role'] == 'gnb-node' else 'cloud'), '--overwrite'])
    node = json.loads(run(K + ['get', 'node', m['name'], '-o', 'json']))
    taints = [t for t in node.get('spec', {}).get('taints', []) if t['key'] != 'node-role.kubernetes.io/control-plane']
    if m['role'] == 'voter':
        taints = [t for t in taints if t['key'] != 'netlabs5g.io/voter']
        taints.append({'key': 'netlabs5g.io/voter', 'value': 'true', 'effect': 'NoSchedule'})
    run(K + ['patch', 'node', m['name'], '--type=merge', '-p', json.dumps({'spec': {'taints': taints}})])
    gates(m)
    etcd('endpoint', 'health', '--cluster')
    current = members()
    joined = [n for n in current if n['name'] == m['name'] and n['peerURLs'] == ['https://' + m['ip'] + ':2380']]
    if len(joined) != 1 or joined[0].get('isLearner'):
        raise RuntimeError('joined member not a voting mesh peer')
    print(f"PASS {m['name']} is a healthy stacked control-plane member; total members={len(current)}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', default='/etc/netlabs5g/ha.json')
    p.add_argument('--node', default=socket.gethostname())
    p.add_argument('--role', choices=('gnb-node', 'voter'))
    p.add_argument('--apply', action='store_true')
    p.add_argument('--issue-credentials', action='store_true')
    a = p.parse_args()
    cfg = load(a.config); m = member_for(cfg, a.node)
    if not a.issue_credentials and (not a.role or m['role'] != a.role):
        p.error('--role must match this node in the HA configuration')
    if a.issue_credentials and m['role'] not in ('primary', 'gnb-node', 'voter'):
        p.error('credential issuer must be a control-plane member')
    print('Plan: upload certs and issue ten-minute join material to /dev/tty.' if a.issue_credentials else
          f"Plan: require mesh and local LB; hidden-prompt stacked join {m['name']} as {m['role']}; label/taint; health/quorum gates.")
    if not a.apply:
        print('Preview only; no host/cluster calls. Add --apply.'); return
    root()
    if a.issue_credentials:
        mesh_ready(cfg, m); issue_credentials()
    else:
        join(cfg, m)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, ValueError, OSError) as e:
        raise SystemExit(str(e)) from None

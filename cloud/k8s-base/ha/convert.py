#!/usr/bin/env python3
"""Convert only a healthy, single-member kubeadm 1.30 cluster; explicit apply/rollback."""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import socket
from common import (ENDPOINT, K, api_ready, etcd, gates, load, member_for, members,
                    mesh_ready, node_ready, pods_ready, root, run, wait, write)

BACKUPS = Path('/var/lib/netlabs5g/ha-backups')
FILES = ('/etc/kubernetes', '/var/lib/kubelet/config.yaml', '/var/lib/kubelet/kubeadm-flags.env',
         '/etc/default/kubelet')


def set_field(text, path, value):
    """Edit kubeadm's block YAML without dependencies; reject inline parent mappings.

    Other fields survive verbatim. Values are JSON, a YAML subset. kubeadm validates
    the final document before disruption. This deliberately is not a general YAML parser.
    """
    lines = text.splitlines()
    lo, hi = 0, len(lines)
    for depth, key in enumerate(path):
        indent = 2 * depth
        pattern = re.compile(r'^' + ' ' * indent + re.escape(key) + r':(?:\s|$)')
        found = [i for i in range(lo, hi) if pattern.match(lines[i])]
        if len(found) > 1:
            raise ValueError('duplicate kubeadm field: ' + '.'.join(path))
        if not found:
            lines.insert(hi, ' ' * indent + key + ':')
            found = [hi]; hi += 1
        start = found[0]
        end = start + 1
        while end < hi:
            s = lines[end]
            spaces = len(s) - len(s.lstrip())
            if s.strip() and not s.lstrip().startswith('#') and (spaces < indent or
                    (spaces == indent and not s.lstrip().startswith('-'))):
                break
            end += 1
        if depth == len(path) - 1:
            lines[start:end] = [' ' * indent + key + ': ' + json.dumps(value)]
        else:
            tail = lines[start].split(':', 1)[1].strip()
            if tail not in ('', 'null', '{}') and not tail.startswith('#'):
                raise ValueError('inline kubeadm parent requires operator normalization: ' + key)
            lines[start] = ' ' * indent + key + ':'
            lo, hi = start + 1, end
    return '\n'.join(lines) + '\n'


def cluster_config(original, cfg):
    if not re.search(r'^apiVersion: kubeadm.k8s.io/v1beta3\s*$', original, re.M):
        raise ValueError('only kubeadm 1.30 v1beta3 configuration is supported')
    if not re.search(r'^kind: ClusterConfiguration\s*$', original, re.M):
        raise ValueError('missing kubeadm ClusterConfiguration')
    if re.search(r'^  external:', original, re.M):
        raise ValueError('external etcd is outside this single-member conversion')
    if re.search(r'^\s+(?:advertise-address|bind-address|advertise-client-urls|initial-advertise-peer-urls|initial-cluster|listen-client-urls|listen-peer-urls):', original, re.M):
        raise ValueError('custom listener/advertise extraArgs must be reconciled before conversion')
    if not re.search(r'^    dataDir: /var/lib/etcd\s*$', original, re.M):
        raise ValueError('conversion requires kubeadm local etcd at /var/lib/etcd')
    if not re.search(r'^kubernetesVersion: [\"\']?v1\.30\.14[\"\']?\s*$', original, re.M):
        raise ValueError('source kubeadm cluster must be Kubernetes v1.30.14')
    if not re.search(r'^  podSubnet: [\"\']?' + re.escape(cfg['pod_cidr']) + r'[\"\']?\s*$', original, re.M):
        raise ValueError('source kubeadm pod subnet differs from the HA configuration')
    sans = ['api.netlabs5g.internal', '127.0.0.1']
    sans += [m['ip'] for m in cfg['members']] + [m['lan_ip'] for m in cfg['members']]
    # Retain existing custom API SANs: refusing an unfamiliar representation is safer
    # than silently dropping access names. kubeadm normally emits a block sequence.
    match = re.search(r'^  certSANs:\s*\n((?:  - [^\n]+\n)*)', original, re.M)
    if match:
        for entry in match[1].splitlines():
            san = entry.split('- ', 1)[1].strip().strip('\"\'')
            if not re.fullmatch(r'[a-zA-Z0-9.*:-]+', san):
                raise ValueError('normalize existing certSANs before migration')
            sans.append(san)
    elif re.search(r'^  certSANs:', original, re.M):
        raise ValueError('normalize existing certSANs to a kubeadm block list')
    for path, value in [
        (['controlPlaneEndpoint'], ENDPOINT),
        (['apiServer', 'certSANs'], sorted(set(sans))),
        (['apiServer', 'extraArgs', 'default-not-ready-toleration-seconds'], '30'),
        (['apiServer', 'extraArgs', 'default-unreachable-toleration-seconds'], '30'),
        (['controllerManager', 'extraArgs', 'node-monitor-grace-period'], '20s'),
        (['controllerManager', 'extraArgs', 'node-monitor-period'], '5s'),
        (['etcd', 'local', 'serverCertSANs'], sorted(set(sans))),
        (['etcd', 'local', 'peerCertSANs'], sorted(set(sans))),
    ]:
        original = set_field(original, path, value)
    return original


def init_config(member, cluster):
    init = {'apiVersion': 'kubeadm.k8s.io/v1beta3', 'kind': 'InitConfiguration',
            'localAPIEndpoint': {'advertiseAddress': member['ip'], 'bindPort': 6443},
            'nodeRegistration': {'name': member['name'], 'criSocket': 'unix:///run/containerd/containerd.sock',
                                 'kubeletExtraArgs': {'node-ip': member['ip']}}}
    return json.dumps(init) + '\n---\n' + cluster


def replace_node_ip(text, ip):
    lines = text.splitlines()
    values = [s.split('=', 1)[1] for s in lines if s.startswith('KUBELET_EXTRA_ARGS=')]
    if len(values) > 1:
        raise ValueError('duplicate KUBELET_EXTRA_ARGS')
    outer = shlex.split(values[0]) if values else []
    if len(outer) > 1:
        raise ValueError('normalize KUBELET_EXTRA_ARGS quoting')
    args = shlex.split(outer[0]) if outer else []
    args = [s for s in args if not s.startswith('--node-ip=')]
    if '--node-ip' in args:
        raise ValueError('normalize node-ip argument to --node-ip=ADDRESS')
    args.append('--node-ip=' + ip)
    return '\n'.join(s for s in lines if not s.startswith('KUBELET_EXTRA_ARGS=')) + '\nKUBELET_EXTRA_ARGS=' + shlex.quote(' '.join(args)) + '\n'


def kubeconfigs():
    for name in ('admin', 'super-admin', 'kubelet', 'bootstrap-kubelet', 'controller-manager', 'scheduler'):
        path = Path('/etc/kubernetes') / (name + '.conf')
        if not path.exists():
            continue
        doc = json.loads(run(['kubectl', 'config', 'view', '--kubeconfig', str(path), '-o', 'json']))
        if len(doc.get('clusters', [])) != 1:
            raise RuntimeError('expected one cluster per kubeadm kubeconfig')
        run(['kubectl', 'config', 'set-cluster', doc['clusters'][0]['name'],
             '--server=https://' + ENDPOINT, '--kubeconfig', str(path)])


def backup(m, original_cm):
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    dest = BACKUPS / stamp
    dest.mkdir(parents=True, mode=0o700)
    os.chmod(BACKUPS, 0o700)
    for filename in FILES:
        src = Path(filename)
        target = dest / filename.lstrip('/')
        if src.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            if src.is_dir():
                shutil.copytree(src, target)
            else:
                shutil.copy2(src, target)
    # Host-mounted /var/lib/etcd is visible in the etcd container. Never copy a live DB.
    snapshot = '/var/lib/etcd/netlabs5g-pre-ha.snapshot'
    etcd('snapshot', 'save', snapshot)
    shutil.move(snapshot, dest/'etcd.snapshot')
    write(dest/'kubeadm-config.json', json.dumps(original_cm))
    write(dest/'node.json', run(K + ['get', 'node', m['name'], '-o', 'json']))
    write(dest/'state.json', json.dumps({'member': m, 'phase': 'backed-up',
                                       'old_members': members()}))
    print(f'Backup: {dest} (root only; contains cluster PKI and etcd snapshot)', flush=True)
    return dest


def phase(dest, value):
    state = json.loads((dest/'state.json').read_text())
    state['phase'] = value
    write(dest/'state.json', json.dumps(state))


def validate_single(m):
    current = members()
    if len(current) != 1 or current[0]['name'] != m['name'] or current[0].get('isLearner'):
        raise RuntimeError('conversion/rollback requires exactly the original single etcd member; no joins allowed')
    nodes = json.loads(run(K + ['get', 'nodes', '-o', 'json']))['items']
    if [n['metadata']['name'] for n in nodes] != [m['name']]:
        raise RuntimeError('conversion requires exactly the primary node')
    return current[0]


def convert(cfg, m):
    mesh_ready(cfg, m)
    if run(['kubeadm', 'version', '-o', 'short']).strip() != 'v1.30.14':
        raise RuntimeError('requires kubeadm v1.30.14')
    api_ready(); etcd('endpoint', 'health'); pods_ready()
    current = validate_single(m)
    if current['peerURLs'] == ['https://' + m['ip'] + ':2380']:
        gates(m)
        finish(m)
        print('Already converted; no certificate regeneration or new backup. Bookkeeping (discovery, '
              'kube-proxy, labels) is complete; issue join credentials with cp_join --issue-credentials.'); return
    if current['peerURLs'] != ['https://' + m['lan_ip'] + ':2380']:
        raise RuntimeError('original etcd peer URL differs from configured primary LAN IP')
    node_ready(m['name'], m['lan_ip'])
    cm = json.loads(run(K + ['-n', 'kube-system', 'get', 'cm', 'kubeadm-config', '-o', 'json']))
    cluster = cluster_config(cm['data']['ClusterConfiguration'], cfg)
    # Validate in /run (root only), before backup or any cluster mutation.
    candidate = Path('/run/netlabs5g-ha-init.json.yaml')
    try:
        write(candidate, init_config(m, cluster))
        run(['kubeadm', 'config', 'validate', '--config', str(candidate)])
        dest = backup(m, cm)
        write(dest/'init.yaml', candidate.read_text())
        write(dest/'ClusterConfiguration.yaml', cluster)
        default = Path('/etc/default/kubelet')
        new_flags = replace_node_ip(default.read_text() if default.exists() else '', m['ip'])
        try:
            # member update must commit on the old healthy listener before etcd restarts.
            phase(dest, 'changing-etcd')
            etcd('member', 'update', format(current['ID'], 'x'), '--peer-urls=https://' + m['ip'] + ':2380')
            for cert in ('apiserver', 'etcd/server', 'etcd/peer'):
                for suffix in ('.crt', '.key'):
                    Path('/etc/kubernetes/pki', cert + suffix).unlink()
            for cert in ('apiserver', 'etcd-server', 'etcd-peer'):
                run(['kubeadm', 'init', 'phase', 'certs', cert, '--config', str(candidate)])
            run(['kubeadm', 'init', 'phase', 'etcd', 'local', '--config', str(candidate)])
            wait('etcd healthy after peer/client URL and certificate change', lambda: etcd('endpoint', 'health'))
            phase(dest, 'etcd-healthy')
            run(['kubeadm', 'init', 'phase', 'control-plane', 'all', '--config', str(candidate)])
            # Start using the endpoint only once the renewed API serves the mesh backend.
            wait('API /readyz after advertise/SAN change', api_ready)
            kubeconfigs()
            wait('API via local LB', api_ready)
            phase(dest, 'api-healthy')
            write(default, new_flags)
            run(['systemctl', 'restart', 'kubelet'])
            gates(m)
            # Keep kubeadm's source of truth consistent for future joins/upgrades.
            run(['kubeadm', 'init', 'phase', 'upload-config', 'kubeadm', '--config', str(candidate)])
            finish(m)
            phase(dest, 'complete')
            from cp_join import issue_credentials
            issue_credentials()
            print('Conversion complete. Certificate upload expires after two hours; bootstrap token expires after ten minutes.')
        except BaseException:
            print(f'STOP: conversion incomplete. Preserve {dest}; rollback --backup {dest} before any joins.', flush=True)
            raise
    finally:
        candidate.unlink(missing_ok=True)


def finish(m):
    """Idempotent bookkeeping after the member/certificate change (13 Nov 2026: rerunnable)."""
    refresh_discovery(ENDPOINT)
    refresh_kube_proxy(ENDPOINT)
    refresh_calico_address(m)
    run(K + ['label', 'node', m['name'], 'netlabs5g.io/role=primary',
             'netlabs5g.io/storage=true', 'netlabs5g.io/location=campus', '--overwrite'])
    gates(m)


def refresh_calico_address(m):
    """calico-node autodetects its BGP/VXLAN address only at start (13 Nov 2026: it kept the old LAN IP after
    the node-ip move, so the first join never peered). Restart it on this node until it reports the mesh IP."""
    want = m['ip'] + '/32'
    def current():
        return run(K + ['get', 'node', m['name'], '-o', 'jsonpath={.metadata.annotations.projectcalico\\.org/IPv4Address}']).strip()
    if current() == want:
        return
    run(K + ['-n', 'calico-system', 'delete', 'pod', '-l', 'k8s-app=calico-node',
             '--field-selector', 'spec.nodeName=' + m['name'], '--wait=true'])
    def reports_mesh():
        if current() != want:
            raise RuntimeError('calico-node still reports a non-mesh address')
    wait('calico-node reports the mesh address', reports_mesh)
    run(K + ['-n', 'calico-system', 'rollout', 'status', 'daemonset/calico-node', '--timeout=300s'])


def kube_proxy_kubeconfig(text, endpoint):
    """kube-proxy reads the API address from its ConfigMap, not from the node's kubeconfigs."""
    new, count = re.subn(r'(?m)^(\s*server:)\s*.*$', r'\1 https://' + endpoint, text)
    if count != 1:
        raise RuntimeError('expected exactly one server entry in kube-proxy kubeconfig.conf')
    return new


def refresh_kube_proxy(endpoint):
    cm = json.loads(run(K + ['-n', 'kube-system', 'get', 'cm', 'kube-proxy', '-o', 'json']))
    old = cm['data'].get('kubeconfig.conf')
    if old is None:
        raise RuntimeError('kube-proxy ConfigMap lacks kubeconfig.conf')
    new = kube_proxy_kubeconfig(old, endpoint)
    if new == old:
        return
    run(K + ['-n', 'kube-system', 'patch', 'cm', 'kube-proxy', '--type=merge', '-p',
             json.dumps({'data': {'kubeconfig.conf': new}})])
    run(K + ['-n', 'kube-system', 'rollout', 'restart', 'daemonset/kube-proxy'])
    run(K + ['-n', 'kube-system', 'rollout', 'status', 'daemonset/kube-proxy', '--timeout=180s'])


def refresh_discovery(endpoint):
    public = json.loads(run(K + ['-n', 'kube-public', 'get', 'cm', 'cluster-info', '-o', 'json']))
    public['data']['kubeconfig'] = re.sub(r'(?m)^(\s*server:)\s*.*$', r'\1 https://' + endpoint, public['data']['kubeconfig'])
    run(K + ['-n', 'kube-public', 'patch', 'cm', 'cluster-info', '--type=merge', '-p', json.dumps({'data': public['data']})])


def rollback(dest):
    dest = dest.resolve()
    if dest.parent != BACKUPS.resolve() or dest.is_symlink():
        raise ValueError('rollback backup must be an immediate ha-backups child')
    state = json.loads((dest/'state.json').read_text())
    m = state['member']
    # Restore original manifests temporarily to recover a failed local etcd, but never
    # use a pre-join snapshot to overwrite a cluster that may have gained members.
    old = state['old_members']
    if len(old) != 1:
        raise RuntimeError('backup is not from a single-member cluster')
    current = members()  # If etcd is down, use the explicit recovery gate in the runbook.
    if len(current) != 1 or current[0]['ID'] != old[0]['ID']:
        raise RuntimeError('refusing rollback after membership changed')
    etcd('member', 'update', format(current[0]['ID'], 'x'), '--peer-urls=' + ','.join(old[0]['peerURLs']))
    run(['systemctl', 'stop', 'kubelet'])
    for filename in FILES:
        src = dest / filename.lstrip('/')
        target = Path(filename)
        if src.exists():
            if target.is_dir():
                shutil.rmtree(target)
            if src.is_dir():
                shutil.copytree(src, target)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, target)
        elif target.exists() and filename != '/etc/kubernetes':
            target.unlink()
    # Static pods are independent of kubelet restarts. Stop those exact containers
    # so restored certs/manifests take effect even when a file hash is unchanged.
    for name in ('etcd', 'kube-apiserver', 'kube-controller-manager', 'kube-scheduler'):
        cs = json.loads(run(['crictl', 'ps', '--name', name, '-o', 'json']))['containers']
        for c in cs:
            if c.get('metadata', {}).get('name') == name:
                run(['crictl', 'stop', c['id']])
    run(['systemctl', 'start', 'kubelet'])
    wait('restored etcd', lambda: etcd('endpoint', 'health'))
    wait('restored API', api_ready)
    cm = json.loads((dest/'kubeadm-config.json').read_text())
    patch = {'data': cm['data']}
    run(K + ['-n', 'kube-system', 'patch', 'cm', 'kubeadm-config', '--type=merge', '-p', json.dumps(patch)])
    # cluster-info contains only the public CA and endpoint, not client credentials.
    refresh_discovery(m['lan_ip'] + ':6443')
    refresh_kube_proxy(m['lan_ip'] + ':6443')
    run(K + ['-n', 'kube-system', 'delete', 'secret', 'kubeadm-certs', '--ignore-not-found'])
    old_node = json.loads((dest/'node.json').read_text())
    # Remove only migration-owned labels; preserve unrelated controller changes.
    labels = {k: old_node['metadata'].get('labels', {}).get(k) for k in
              ('netlabs5g.io/role', 'netlabs5g.io/storage', 'netlabs5g.io/location')}
    run(K + ['patch', 'node', m['name'], '--type=merge', '-p', json.dumps({'metadata': {'labels': labels}})])
    wait('restored node IP', lambda: node_ready(m['name'], m['lan_ip']))
    wait('all pods after rollback', pods_ready)
    phase(dest, 'rolled-back')
    print('Rollback complete. LB and mesh remain installed; recreate operator kubeconfigs from restored admin.conf.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', default='/etc/netlabs5g/ha.json')
    p.add_argument('--node', default=socket.gethostname())
    p.add_argument('--apply', action='store_true')
    p.add_argument('--rollback', action='store_true')
    p.add_argument('--backup', type=Path)
    a = p.parse_args()
    if a.rollback != bool(a.backup):
        p.error('--rollback and --backup must be used together')
    cfg = load(a.config); m = member_for(cfg, a.node)
    if m['role'] != 'primary' or m['ip'] != '10.202.0.1':
        raise ValueError('conversion is restricted to the primary at 10.202.0.1')
    print('Plan: restore backed-up node state and original peer URL (single member only).' if a.rollback else
          'Plan: health gates; root-only PKI/config backup + etcd snapshot; commit peer URL; renew leaf certs; '
          'regenerate static manifests; route kubeconfigs through local LB; change kubelet IP; upload kubeadm configuration. '
          'Workloads/API will briefly restart. Controller grace=20s; workload eviction tolerations belong to manifests.')
    if not a.apply:
        print('Preview only; no host/cluster calls. Add --apply during the maintenance window.'); return
    root()
    if a.rollback:
        rollback(a.backup)
    else:
        convert(cfg, m)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, ValueError, OSError) as e:
        raise SystemExit(str(e)) from None

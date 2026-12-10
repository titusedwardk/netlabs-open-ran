"""Host-side HA helpers. Python standard library only; subprocess errors omit output."""
import ipaddress
import http.client
import json
import os
from pathlib import Path
import re
import socket
import ssl
import subprocess
import tempfile
import time

ENDPOINT = 'api.netlabs5g.internal:7443'
K = ['kubectl', '--kubeconfig=/etc/kubernetes/admin.conf', '--request-timeout=15s']


def run(args, data=None, timeout=120):
    result = subprocess.run(args, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, timeout=timeout)
    if result.returncode:
        # kubeadm, kubeconfigs and ConfigMaps may contain credentials. Never echo them.
        raise RuntimeError(f'{args[0]} failed (exit {result.returncode}; output withheld)')
    return result.stdout


def write(path, value, mode=0o600):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, stage = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, 'w') as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(stage, path)
    finally:
        if os.path.exists(stage):
            os.unlink(stage)


def load(path):
    cfg = json.loads(Path(path).read_text())
    if cfg.get('endpoint') != ENDPOINT or cfg.get('mesh_interface') != 'netlabs-mesh':
        raise ValueError('endpoint/interface must be api.netlabs5g.internal:7443 / netlabs-mesh')
    net = ipaddress.ip_network(cfg['pod_cidr'], strict=True)
    if net.version != 4 or not net.is_private or net.overlaps(ipaddress.ip_network('10.202.0.0/24')):
        raise ValueError('invalid pod CIDR')
    names, ips, primaries = set(), set(), 0
    for member in cfg['members']:
        name, ip = member['name'], member['ip']
        if not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?', name):
            raise ValueError('invalid member name')
        if ipaddress.IPv4Address(ip) not in ipaddress.ip_network('10.202.0.0/24') or ip in ('10.202.0.0', '10.202.0.255'):
            raise ValueError('member IP must be a mesh host address')
        if not ipaddress.IPv4Address(member['lan_ip']).is_private:
            raise ValueError('LAN IP must be private IPv4')
        if name in names or ip in ips or member['role'] not in ('primary', 'gnb-node', 'voter'):
            raise ValueError('duplicate member or invalid role')
        names.add(name); ips.add(ip)
        primaries += member['role'] == 'primary'
    if primaries != 1 or len(names) < 2:
        raise ValueError('configure one primary and at least two planned members (three required for HA)')
    return cfg


def member_for(cfg, name):
    matches = [m for m in cfg['members'] if m['name'] == name]
    if len(matches) != 1:
        raise ValueError('node name is absent from local HA configuration')
    return matches[0]


def root():
    if os.geteuid() != 0:
        raise RuntimeError('apply/check requires root')


def mesh_ready(cfg, member, lb=True):
    addresses = json.loads(run(['ip', '-j', '-4', 'address', 'show', 'dev', cfg['mesh_interface']]))
    if member['ip'] not in {a['local'] for i in addresses for a in i.get('addr_info', [])}:
        raise RuntimeError('mesh IP is not configured on netlabs-mesh')
    if lb:
        resolved = {a[4][0] for a in socket.getaddrinfo(ENDPOINT.split(':')[0], 7443, family=socket.AF_INET)}
        if resolved != {'127.0.0.1'}:
            raise RuntimeError('API endpoint must resolve only to 127.0.0.1')
        run(['systemctl', 'is-active', '--quiet', 'netlabs5g-api-lb.service'])
        with socket.create_connection(('127.0.0.1', 7443), timeout=3):
            pass
        # This unauthenticated readiness probe carries no credentials. kubeadm's real
        # discovery still pins the CA; the final API gate uses the admin kubeconfig.
        connection = http.client.HTTPSConnection('127.0.0.1', 7443, timeout=5,
                                                context=ssl._create_unverified_context())
        try:
            connection.request('GET', '/readyz')
            response = connection.getresponse()
            if response.status != 200 or response.read().strip() != b'ok':
                raise RuntimeError('local LB has no Ready API backend')
        finally:
            connection.close()


def wait(description, check, timeout=600):
    end = time.monotonic() + timeout
    while True:
        try:
            check()
            print(f'PASS {description}', flush=True)
            return
        except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired):
            if time.monotonic() >= end:
                raise RuntimeError(f'timed out: {description}') from None
            time.sleep(3)


def api_ready():
    if run(K + ['get', '--raw=/readyz']).strip() != 'ok':
        raise RuntimeError('API not ready')


def node_ready(name, ip):
    node = json.loads(run(K + ['get', 'node', name, '-o', 'json']))
    ips = {a['address'] for a in node.get('status', {}).get('addresses', []) if a['type'] == 'InternalIP'}
    ready = any(c['type'] == 'Ready' and c['status'] == 'True' for c in node.get('status', {}).get('conditions', []))
    if not ready or ip not in ips:
        raise RuntimeError('node not Ready at expected InternalIP')


def pods_ready():
    pods = json.loads(run(K + ['get', 'pods', '-A', '-o', 'json']))['items']
    if not pods:
        raise RuntimeError('no pods found')
    for p in pods:
        status = p.get('status', {})
        if status.get('phase') == 'Succeeded':
            continue
        if p['metadata'].get('deletionTimestamp') or not any(
                c['type'] == 'Ready' and c['status'] == 'True' for c in status.get('conditions', [])):
            raise RuntimeError('pods not back to Ready')


def etcd_container():
    pods = json.loads(run(['crictl', 'ps', '-o', 'json', '--name', 'etcd']))['containers']
    containers = [c['id'] for c in pods if c.get('metadata', {}).get('name') == 'etcd']
    if len(containers) != 1:
        raise RuntimeError('expected exactly one running local etcd container')
    return containers[0]


def etcd(*args):
    return run(['crictl', 'exec', etcd_container(), 'etcdctl',
                '--endpoints=https://127.0.0.1:2379', '--cacert=/etc/kubernetes/pki/etcd/ca.crt',
                '--cert=/etc/kubernetes/pki/etcd/healthcheck-client.crt',
                '--key=/etc/kubernetes/pki/etcd/healthcheck-client.key'] + list(args))


def members():
    return json.loads(etcd('member', 'list', '-w', 'json'))['members']


def gates(member):
    wait('local etcd endpoint health', lambda: etcd('endpoint', 'health'))
    wait('API /readyz', api_ready)
    wait('node Ready at mesh IP', lambda: node_ready(member['name'], member['ip']))
    wait('all active pods Ready (completed jobs excluded)', pods_ready)

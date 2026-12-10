#!/usr/bin/env python3
"""Preview/apply the dedicated full mesh. No SSH commands are run by this installer."""
import argparse
import fcntl
import ipaddress
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from topology import endpoint, validate

IFACE = 'netlabs-mesh'
ETC = Path('/etc/netlabs5g/mesh')
LIB = Path('/usr/local/lib/netlabs5g')
UNITS = Path('/etc/systemd/system')
WG = Path('/etc/wireguard')


def plan(reg, name, strict=False):
    validate(reg)
    nodes = {n['name']: n for n in reg.get('cluster_nodes', [])}
    if name not in nodes: raise ValueError('unknown cluster node')
    local = nodes[name]
    if strict and any(not n['mesh_pubkey'] for n in nodes.values()):
        raise ValueError('collect every mesh PUBLIC key before applying')
    peers, clients = [], []
    for other in nodes.values():
        if other['name'] == name: continue
        tcp = 'tcp' in (local['transport'], other['transport'])
        p = {'name': other['name'], 'public_key': other['mesh_pubkey'], 'allowed_ips': [other['mesh_ip']+'/32'],
             'transport': 'tcp' if tcp else 'udp', 'endpoint': other['lan_endpoint'] if not tcp else None}
        # TCP nodes accept incoming campus connections. Two TCP nodes choose a stable initiator.
        initiates = tcp and (local['transport'] != 'tcp' or
                             (other['transport'] == 'tcp' and local['mesh_ip'] < other['mesh_ip']))
        if initiates:
            if strict and not other['ssh_host_key']: raise ValueError('pin the TCP peer SSH host public key first')
            octet = int(ipaddress.IPv4Address(other['mesh_ip'])) & 255
            host, _ = endpoint(other['lan_endpoint'])
            tcp_cfg = reg['core']['tcp_fallback'] if other['role'] == 'voter' else other.get('tcp_fallback', {})
            if strict and not tcp_cfg.get('user'): raise ValueError('TCP target requires tcp_fallback.user')
            ssh_host, ssh_port = endpoint(tcp_cfg.get('ssh', host+':22'))
            if ssh_host != host: raise ValueError('mesh SSH host must match the pinned node endpoint')
            base = str(ETC/other['name'])
            clients.append({'name': other['name'], 'host_key': other['ssh_host_key'],
                'config': {'wg_if': IFACE, 'peer': other['mesh_pubkey'], 'udp_endpoint': other['lan_endpoint'],
                    'hub_ip': other['mesh_ip'], 'mode': 'tcp', 'local_udp': 52000+octet, 'forward_port': 53000+octet,
                    'hub_relay': '127.0.0.1:51832', 'ssh': {'host': host, 'port': ssh_port,
                    'user': tcp_cfg.get('user', ''), 'key': str(ETC/'ssh.key'), 'known_hosts': base+'.known_hosts'}}})
            p['endpoint'] = '127.0.0.1:'+str(52000+octet)
        peers.append(p)
    return {'node': name, 'mesh_ip': local['mesh_ip'], 'interface': IFACE, 'listen_port': 51830,
            'mtu': 1420, 'calico_vxlan_mtu': 1370, 'peers': peers, 'tcp_clients': clients,
            'tcp_listener': local['transport'] == 'tcp'}


def unit(description, command, after='network-online.target wg-quick@netlabs-mesh.service', user=None):
    return ('[Unit]\nDescription='+description+'\nAfter='+after+'\nWants=network-online.target\n'
            '[Service]\n'+('User='+user+'\n' if user else 'RuntimeDirectory=netlabs5g\nRuntimeDirectoryPreserve=yes\nReadWritePaths=/run\n')+'ExecStart='+command+'\nRestart=always\nRestartSec=3\n'
            'NoNewPrivileges=true\nProtectSystem=strict\nProtectHome=true\nPrivateTmp=true\n'
            '[Install]\nWantedBy=multi-user.target\n')


def write(path, content, mode=0o600):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text() == content and path.stat().st_mode & 0o777 == mode: return False
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.'+path.name)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, 'w') as file: file.write(content)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    return True


def run(*cmd): return subprocess.run(list(cmd), check=True, timeout=60)


def install_transport(p, repo, registry):
    code_changed = False
    for file in ('tcp_tunnel.py', 'udp_over_tcp.py'):
        code_changed |= write(LIB/file, (repo/'ran/site'/file).read_text(), 0o644)
    changed, desired = [], []
    for client in p['tcp_clients']:
        name = client['name']; cfg = client['config']; s = cfg['ssh']; base = ETC/name
        # OpenSSH uses [host]:port for nonstandard ports, not host alone.
        known = s['host'] if s['port'] == 22 else '[%s]:%s' % (s['host'], s['port'])
        dirty = write(str(base)+'.known_hosts', known+' '+client['host_key']+'\n')
        dirty |= write(str(base)+'.json', json.dumps(cfg, indent=2)+'\n')
        service = 'netlabs-mesh-tcp-'+name+'.service'; desired.append(service)
        dirty |= write(UNITS/service, unit('Mesh TCP pair to '+name,
            '/usr/bin/python3 '+str(LIB/'tcp_tunnel.py')+' --config '+str(base)+'.json --state /run/netlabs5g/mesh-'+name+'.json'), 0o644)
        if dirty: changed.append(service)
    if p['tcp_listener']:
        service = 'netlabs-mesh-relay.service'; desired.append(service)
        if write(UNITS/service, unit('Mesh SSH relay (host service; independent of Kubernetes)',
            '/usr/bin/python3 '+str(LIB/'udp_over_tcp.py')+' hub --listen 127.0.0.1:51832 --udp 127.0.0.1:51830',
            user='nobody'), 0o644): changed.append(service)
    manifest = ETC/'services.json'
    previous = json.loads(manifest.read_text()) if manifest.exists() else []
    for stale in set(previous)-set(desired):
        if not (stale.startswith('netlabs-mesh-tcp-') or stale == 'netlabs-mesh-relay.service') or '/' in stale:
            raise ValueError('invalid managed service manifest')
        run('systemctl', 'disable', '--now', stale)
        if stale.startswith('netlabs-mesh-tcp-'):
            cfgpath = ETC/(stale[len('netlabs-mesh-tcp-'):-len('.service')]+'.json')
            if cfgpath.exists():
                sys.path.insert(0,str(repo/'ran/site'))
                from tcp_tunnel import Firewall
                Firewall(json.loads(cfgpath.read_text())['udp_endpoint']).unblock()
        (UNITS/stale).unlink(missing_ok=True)
    write(manifest, json.dumps(desired)+'\n')
    run('systemctl', 'daemon-reload')
    for service in desired:
        run('systemctl', 'enable', '--now', service)
        if code_changed or service in changed: run('systemctl', 'restart', service)


def apply(p, reg, repo):
    if os.geteuid() != 0: raise ValueError('apply requires root')
    ETC.mkdir(parents=True, exist_ok=True, mode=0o700); WG.mkdir(parents=True, exist_ok=True, mode=0o700)
    key = WG/(IFACE+'.key')
    if not key.exists():
        write(key, subprocess.check_output(['wg', 'genkey'], text=True))
    with key.open() as handle:
        public = subprocess.check_output(['wg', 'pubkey'], stdin=handle, text=True).strip()
    expected = next(n['mesh_pubkey'] for n in reg['cluster_nodes'] if n['name'] == p['node'])
    if public != expected: raise ValueError('local mesh public key differs from registry; collect with --collect-keys')
    if p['tcp_clients'] and not (ETC/'ssh.key').exists():
        run('ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(ETC/'ssh.key'))
    conf = '[Interface]\nAddress = '+p['mesh_ip']+'/32\nTable = off\nMTU = 1420\nListenPort = 51830\nPostUp = wg set %i private-key '+str(key)+'\n\n'
    routes = ''.join('PostUp = ip -4 route replace '+peer['allowed_ips'][0]+' dev %i\n' for peer in p['peers'])
    conf = conf.rstrip()+'\n'+routes+'\n'
    for peer in p['peers']:
        conf += '[Peer]\nPublicKey = '+peer['public_key']+'\nAllowedIPs = '+','.join(peer['allowed_ips'])+'\n'
        if peer['endpoint']: conf += 'Endpoint = '+peer['endpoint']+'\nPersistentKeepalive = 25\n'
        conf += '\n'
    write(WG/(IFACE+'.conf'), conf)
    run('systemctl', 'enable', '--now', 'wg-quick@'+IFACE)
    run('ip', 'address', 'replace', p['mesh_ip']+'/32', 'dev', IFACE)
    run('ip', 'link', 'set', 'dev', IFACE, 'mtu', '1420')
    run('wg', 'set', IFACE, 'private-key', str(key), 'listen-port', '51830')
    live = subprocess.check_output(['wg', 'show', IFACE, 'peers'], text=True).split()
    wanted = {peer['public_key'] for peer in p['peers']}
    for old in set(live)-wanted: run('wg', 'set', IFACE, 'peer', old, 'remove')
    for peer in p['peers']:
        cmd = ['wg', 'set', IFACE, 'peer', peer['public_key'], 'allowed-ips', ','.join(peer['allowed_ips'])]
        if peer['endpoint']: cmd += ['endpoint', peer['endpoint'], 'persistent-keepalive', '25']
        run(*cmd)
        run('ip', '-4', 'route', 'replace', peer['allowed_ips'][0], 'dev', IFACE)
    # Dedicated subnet: remove stale mesh /32 routes after nodes are retired.
    routes = json.loads(subprocess.check_output(['ip', '-j', '-4', 'route', 'show', 'dev', IFACE], text=True))
    desired = {peer['allowed_ips'][0] for peer in p['peers']}
    for route in routes:
        dst = route.get('dst', '')
        net = ipaddress.ip_network(dst, strict=False)
        if net.subnet_of(ipaddress.ip_network('10.202.0.0/24')) and net.prefixlen == 32 and str(net) not in desired:
            run('ip', '-4', 'route', 'del', dst, 'dev', IFACE)
    install_transport(p, repo, reg)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('registry', type=Path); parser.add_argument('node')
    parser.add_argument('--apply', action='store_true'); parser.add_argument('--collect-keys', action='store_true')
    args = parser.parse_args(); reg = json.loads(args.registry.read_text())
    if args.apply and args.collect_keys: parser.error('choose one mutation mode')
    p = plan(reg, args.node, strict=args.apply)
    if not args.apply and not args.collect_keys: print(json.dumps(p, indent=2)); return
    if os.geteuid() != 0: parser.error('must run locally as root')
    with open('/run/netlabs-mesh.lock', 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.collect_keys:
            ETC.mkdir(parents=True, exist_ok=True, mode=0o700); WG.mkdir(parents=True, exist_ok=True, mode=0o700)
            key = WG/(IFACE+'.key')
            if not key.exists(): write(key, subprocess.check_output(['wg', 'genkey'], text=True))
            if p['tcp_clients'] and not (ETC/'ssh.key').exists():
                run('ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(ETC/'ssh.key'))
            print('Mesh PUBLIC key:')
            with key.open() as handle: run_public = subprocess.check_output(['wg', 'pubkey'], stdin=handle, text=True)
            print(run_public.strip())
            print('SSH host PUBLIC key:'); print(Path('/etc/ssh/ssh_host_ed25519_key.pub').read_text().strip())
            if p['tcp_clients']:
                print('Authorize SSH client PUBLIC key on each TCP target relay:'); print((ETC/'ssh.key.pub').read_text().strip())
            return
        apply(p, reg, Path(__file__).resolve().parents[2])
    print(args.node+': mesh reconciled; only mesh /32 routes installed')


if __name__ == '__main__':
    try: main()
    except (ValueError, KeyError) as error: sys.exit(str(error))

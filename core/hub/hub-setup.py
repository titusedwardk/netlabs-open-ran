#!/usr/bin/env python3
"""Offline preview or local installation of distributed hubs / dual-hub sites."""
import argparse
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from topology import SITE_ALLOWED_IPS, SERVICE_RANGES, endpoint, get_hub, hub_name, hubs, peer_plan, site_hubs, validate

ROOT = Path(__file__).resolve().parents[2]
ETC = Path('/etc/netlabs5g/hubs')
SYSCTL = Path('/etc/sysctl.d/99-netlabs-hubs.conf')
spec = importlib.util.spec_from_file_location('mesh_installer', Path(__file__).with_name('mesh-reconcile.py'))
M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)


def site_plan(reg, site):
    validate(reg)
    names = site_hubs(reg, site)
    if len(names) != 2: raise ValueError('set primary_hub and secondary_hub first')
    if site['name'] in hubs(reg): raise ValueError('cluster hub nodes use local kube-proxy services; keep their site interface separate')
    profiles = [get_hub(reg, n) for n in names]
    peers = [{'name': n, 'ip': h['wg_server_ip'], 'public_key': h['wg_server_pubkey'],
              'endpoint': h['wg_endpoint'], 'allowed_ips': [h['wg_server_ip']+'/32']} for n,h in zip(names, profiles)]
    peers[0]['allowed_ips'] += [n.strip() for n in SITE_ALLOWED_IPS.split(',') if n.strip() not in SERVICE_RANGES]
    return {'interface': site.get('wg_interface', 'netlabs5g'), 'address': site['wg_ip'],
            'peers': peers, 'ranges': list(SERVICE_RANGES), 'lock': '/run/netlabs5g-site-hubs.lock'}


def cloud_watchdog(reg, plan):
    names = [hub_name(reg,n) for n in reg.get('campus_hubs', ['core1', 'site-b'])]
    movable = list(SERVICE_RANGES)
    for s in reg['sites']:
        owners = site_hubs(reg, s)
        if 'cloud' in owners: continue
        if len(owners) != 2 or set(owners) != set(names):
            raise ValueError('cloud failover requires every campus-only site to peer with both campus_hubs')
        movable.append(s['wg_ip']+'/32')
    peers = []
    for name in names:
        h = get_hub(reg,name); p = next(p for p in plan if p['name'] == name+'-hub')
        peers.append({'name':name,'ip':h['wg_server_ip'],'public_key':h['wg_server_pubkey'],
                      'allowed_ips':[n for n in p['allowed_ips'] if n not in movable]})
    return {'interface':get_hub(reg,'cloud')['wg_interface_on_hub'], 'peers':peers,
            'ranges':movable, 'lock':'/run/netlabs5g-wg-hub.lock'}


def preview(reg, name, site=False):
    if not reg.get('distributed_hubs'): raise ValueError('enable distributed_hubs explicitly after reviewing migration gates')
    if site:
        station = next((s for s in reg['sites'] if s['name'] == name), None)
        if station is None: raise ValueError('unknown site')
        return {'kind':'site','name':name,'watchdog':site_plan(reg,station)}
    name = hub_name(reg,name); h = get_hub(reg,name); plan = peer_plan(reg,name)
    return {'kind':'hub','name':name,'profile':h,'peers':plan,
            'watchdog':cloud_watchdog(reg,plan) if name == 'cloud' else None}


def tcp_client(h, interface, base, slot):
    t = h['tcp_fallback']; host,port = endpoint(t['ssh'])
    if not t['host_key']: raise ValueError('pin SSH host public key before TCP setup')
    return {'wg_if':interface,'peer':h['wg_server_pubkey'],'udp_endpoint':h['wg_endpoint'],
            'hub_ip':h['wg_server_ip'],'mode':'tcp','local_udp':slot,'forward_port':slot+1000,
            'hub_relay':'127.0.0.1:'+str(t['hub_port']),
            'ssh':{'host':host,'port':port,'user':t['user'],'key':str(base/'ssh.key'),
                   'known_hosts':str(base/'known_hosts')}}


def apply(reg, p):
    if os.geteuid() != 0: raise ValueError('apply requires root')
    import sys
    sys.path.insert(0,str(ROOT/'ran/site'))
    import hub_watchdog as W
    cfg = p['watchdog']; h = p.get('profile'); site = p['kind'] == 'site'
    interface = cfg['interface'] if site else h['wg_interface_on_hub']
    key = M.WG/(interface+'.key'); path = M.WG/(interface+'.conf')
    if site and not path.exists(): raise ValueError('enroll the site first; no changes made')
    if key.exists():
        with key.open() as f: public = subprocess.check_output(['wg','pubkey'], stdin=f,text=True).strip()
    elif path.exists() and re.search(r'(?m)^PrivateKey\s*=',path.read_text()):
        # Legacy cloud wg0 may keep its key inline. Verify only its public key; preserve that header.
        public = subprocess.check_output(['wg','show',interface,'public-key'],text=True).strip()
    else: raise ValueError('collect and register this hub public key first (see runbook); no changes made')
    expected = h['wg_server_pubkey'] if h else next(s['pubkey'] for s in reg['sites'] if s['name']==p['name'])
    if public != expected: raise ValueError('local tunnel public key differs from registry')
    if cfg: W.validate(cfg)
    plan = p.get('peers', [])
    if any(not n['public_key'] for n in plan): raise ValueError('record all hub and site public keys before applying')
    base = ETC/p['name']; services = []; changed = []
    # Every hub/site is a separate WG identity. SITE-B's existing site .3 remains on netlabs5g;
    # its new hub .101 uses netlabs-hub, avoiding duplicate keys / local self-peering.
    links = []
    if site:
        for peer in cfg['peers']:
            profile = get_hub(reg,peer['name'])
            station = next(s for s in reg['sites'] if s['name']==p['name'])
            mode = station.get('hub_transports',{}).get(peer['name'],'tcp' if peer['name']=='cloud' else 'udp')
            if mode not in ('udp','tcp'): raise ValueError('hub transport must be udp or tcp')
            if mode == 'tcp': links.append((peer,profile,51900+len(links)))
    elif p['name'] != 'cloud':
        cloud = next(n for n in plan if n['name']=='cloud-hub')
        links.append((cloud,get_hub(reg,'cloud'),51921))
    transport_artifacts = []
    for peer,profile,slot in links:
        target = base/('tcp-'+('cloud' if not site else peer['name']))
        tcp = tcp_client(profile,interface,target,slot)
        peer['endpoint'] = '127.0.0.1:'+str(slot)
        transport_artifacts.append((target,tcp,profile['tcp_fallback']['host_key']))
    # Complete validation before installing anything.
    peers = cfg['peers'] if site else plan
    conf = '[Interface]\nAddress = '+(cfg['address'] if site else h['wg_server_ip'])+('/32' if site else '/24')+'\nTable = off\n'
    if not site: conf += 'ListenPort = '+str(endpoint(h['wg_endpoint'])[1])+'\n'
    conf += 'PostUp = wg set %i private-key '+str(key)+'\n'
    routes = set(cfg['ranges'] if site else [])
    for i,peer in enumerate(peers):
        if not site:
            remote = next((v for n,v in hubs(reg).items() if peer['name']==n+'-hub'),None)
            if remote and 'endpoint' not in peer and p['name'] != 'cloud': peer['endpoint']=remote['wg_endpoint']
        routes.update(peer['allowed_ips'])
    if not site:
        # Kubernetes owns service/pod routes locally on campus cluster nodes.
        routes -= set(SERVICE_RANGES)
        if p['name']=='cloud': routes.update(SERVICE_RANGES)
    routes.discard('0.0.0.0/0')
    for cidr in sorted(routes): conf += 'PostUp = ip -4 route replace '+cidr+' dev %i\n'
    for i,peer in enumerate(peers):
        allowed = peer['allowed_ips']+(cfg['ranges'] if site and i==0 else [])
        conf += '\n[Peer]\nPublicKey = '+peer['public_key']+'\nAllowedIPs = '+','.join(allowed)+'\n'
        if peer.get('endpoint'): conf += 'Endpoint = '+peer['endpoint']+'\nPersistentKeepalive = 25\n'
    if path.exists():
        # Preserve existing PostUp firewall hooks and key handling. Only our route hooks are rebuilt.
        header = re.split(r'(?m)^(?=\[Peer\])',path.read_text())[0]
        header = re.sub(r'(?m)^(Address|Table|ListenPort)\s*=.*\n?', '',header)
        header = re.sub(r'(?m)^PostUp\s*=\s*ip -4 route replace .*\n?', '',header)
        header = re.sub(r'(?m)^PostUp\s*=\s*wg set %i private-key .*\n?', '',header)
        settings = '[Interface]\nAddress = '+(cfg['address']+'/32' if site else h['wg_server_ip']+'/24')+'\nTable = off\n'
        if not site: settings += 'ListenPort = '+str(endpoint(h['wg_endpoint'])[1])+'\n'
        if not re.search(r'(?m)^(PrivateKey|PostUp\s*=.*private-key)',header):
            settings += 'PostUp = wg set %i private-key '+str(key)+'\n'
        settings += ''.join('PostUp = ip -4 route replace '+cidr+' dev %i\n' for cidr in sorted(routes))
        header = header.replace('[Interface]',settings.rstrip(),1)
        conf = header.rstrip()+'\n\n'+conf[conf.index('[Peer]'):]
    lockpath = cfg['lock'] if cfg else '/run/netlabs5g-wg-hub.lock'
    with open(lockpath,'w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        for target,tcp,hostkey in transport_artifacts:
            target.mkdir(parents=True,exist_ok=True,mode=0o700)
            if not (target/'ssh.key').exists(): M.run('ssh-keygen','-q','-t','ed25519','-N','','-f',str(target/'ssh.key'))
            s=tcp['ssh']; host=s['host'] if s['port']==22 else '[%s]:%s' % (s['host'],s['port'])
            dirty=M.write(target/'known_hosts',host+' '+hostkey+'\n')
            dirty |= M.write(target/'config.json',json.dumps(tcp,indent=2)+'\n')
            service='netlabs-hubs-'+p['name']+'-'+target.name+'.service'; services.append(service)
            dirty |= M.write(M.UNITS/service,M.unit('Hub TCP link '+p['name'],
                '/usr/bin/python3 '+str(M.LIB/'tcp_tunnel.py')+' --config '+str(target/'config.json')+' --state /run/netlabs5g/'+service+'.json',
                after='network-online.target wg-quick@'+interface+'.service'),0o644)
            if dirty: changed.append(service)
            print('Authorize this SSH PUBLIC key on '+s['host']+': '+(target/'ssh.key.pub').read_text().strip())
        code_changed=False
        for file in ('tcp_tunnel.py','udp_over_tcp.py','hub_watchdog.py'):
            code_changed |= M.write(M.LIB/file,(ROOT/'ran/site'/file).read_text(),0o644)
        if not site and p['name']!='cloud':
            # Local relay for sites which cannot use campus UDP. Harden's restricted account must already exist.
            service='netlabs-hubs-'+p['name']+'-relay.service'; services.append(service)
            if M.write(M.UNITS/service,M.unit('Campus hub site relay',
                '/usr/bin/python3 '+str(M.LIB/'udp_over_tcp.py')+' hub --listen 127.0.0.1:51822 --udp 127.0.0.1:'+str(endpoint(h['wg_endpoint'])[1]),
                after='network-online.target wg-quick@'+interface+'.service',user='nobody'),0o644): changed.append(service)
        if cfg:
            dirty=M.write(base/'watchdog.json',json.dumps(cfg,indent=2)+'\n')
            service='netlabs-hubs-'+p['name']+'-watchdog.service'; services.append(service)
            dirty |= M.write(M.UNITS/service,M.unit('Dual hub route watchdog '+p['name'],
                '/usr/bin/python3 '+str(M.LIB/'hub_watchdog.py')+' --apply --config '+str(base/'watchdog.json')+' --state /run/netlabs5g/'+service+'.json',
                after='network-online.target wg-quick@'+interface+'.service'),0o644)
            if dirty: changed.append(service)
        # Apply peer-only updates without restarting site radios or clearing a PostUp-loaded key.
        M.write(path,conf)
        if not site and p['name']=='core1':
            for legacy_unit in ('netlabs5g-campus-cloud.service','netlabs5g-campus-relay.service'):
                if (M.UNITS/legacy_unit).exists(): M.run('systemctl','disable','--now',legacy_unit)
        if site or any(n['name']==p['name'] and n['role']=='gnb-node' for n in reg.get('cluster_nodes',[])):
            legacy=M.UNITS/'netlabs5g-tunnel-tcp.service'
            if legacy.exists():
                M.run('systemctl','disable','--now','netlabs5g-tunnel-tcp.service')
                old=Path('/etc/netlabs5g/tcp-tunnel.json')
                if old.exists():
                    from tcp_tunnel import Firewall
                    Firewall(json.loads(old.read_text())['udp_endpoint']).unblock()
        M.run('systemctl','enable','--now','wg-quick@'+interface)
        keep={peer['public_key'] for peer in peers}
        live=subprocess.check_output(['wg','show',interface,'peers'],text=True).split()
        for old in set(live)-keep: M.run('wg','set',interface,'peer',old,'remove')
        for i,peer in enumerate(peers):
            cmd=['wg','set',interface,'peer',peer['public_key'],'allowed-ips',','.join(peer['allowed_ips']+(cfg['ranges'] if site and i==0 else []))]
            if peer.get('endpoint'): cmd += ['endpoint',peer['endpoint'],'persistent-keepalive','25']
            M.run(*cmd)
        for cidr in sorted(routes): M.run('ip','-4','route','replace',cidr,'dev',interface)
        if not site:
            M.write(SYSCTL,'net.ipv4.ip_forward = 1\nnet.ipv4.conf.all.rp_filter = 2\nnet.ipv4.conf.default.rp_filter = 2\n',0o644)
            M.run('sysctl','-q','-p',str(SYSCTL))
        manifest=base/'services.json'
        previous=json.loads(manifest.read_text()) if manifest.exists() else []
        for stale in set(previous)-set(services):
            prefix='netlabs-hubs-'+p['name']+'-'
            if not stale.startswith(prefix) or '/' in stale or not stale.endswith('.service'):
                raise ValueError('invalid hub service manifest')
            M.run('systemctl','disable','--now',stale)
            target=base/stale[len(prefix):-len('.service')]/'config.json'
            if target.exists():
                from tcp_tunnel import Firewall
                Firewall(json.loads(target.read_text())['udp_endpoint']).unblock()
            (M.UNITS/stale).unlink(missing_ok=True)
        M.write(manifest,json.dumps(services)+'\n')
        M.run('systemctl','daemon-reload')
    if not site:
        env=dict(os.environ,WG_HUB_IF=interface,WG_HUB_KIND='cloud' if p['name']=='cloud' else 'campus',
                 WG_PEER_MONITORING='1',WG_HUB_DISTRIBUTED='1')
        subprocess.run(['bash',str(ROOT/'core/hub/wg-hub.sh'),'setup'],check=True,env=env,timeout=60)
    for service in services:
        M.run('systemctl','enable','--now',service)
        if code_changed or service in changed: M.run('systemctl','restart',service)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('name'); ap.add_argument('--site',action='store_true'); ap.add_argument('--apply',action='store_true')
    ap.add_argument('--collect-keys',action='store_true')
    ap.add_argument('--registry',type=Path,default=ROOT/'sites/registry.json')
    a=ap.parse_args(); reg=json.loads(a.registry.read_text())
    if a.collect_keys:
        if a.apply or a.site: ap.error('key collection is for hubs only')
        validate(reg); h=get_hub(reg,a.name)
        print('Collecting public identity for '+a.name+' on '+h['wg_interface_on_hub'])
        if os.geteuid()!=0: ap.error('key collection requires root')
        key=M.WG/(h['wg_interface_on_hub']+'.key')
        config=M.WG/(h['wg_interface_on_hub']+'.conf')
        if not key.exists() and config.exists():
            print(subprocess.check_output(['wg','show',h['wg_interface_on_hub'],'public-key'],text=True).strip())
        else:
            if not key.exists(): M.write(key,subprocess.check_output(['wg','genkey'],text=True))
            with key.open() as file: print(subprocess.check_output(['wg','pubkey'],stdin=file,text=True).strip())
        print(Path('/etc/ssh/ssh_host_ed25519_key.pub').read_text().strip())
        return
    p=preview(reg,a.name,a.site)
    print(json.dumps(p,indent=2))
    if a.apply: apply(reg,p)


if __name__=='__main__':
    try: main()
    except (ValueError,KeyError) as error: sys.exit(str(error))

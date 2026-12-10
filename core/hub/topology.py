#!/usr/bin/env python3
"""Public registry validation and deterministic site/hub plans (offline)."""
import ipaddress
import re

SITE_ALLOWED_IPS = '10.200.0.0/24, 10.10.0.0/24, 10.201.0.0/24, 10.244.0.0/16, 10.245.0.0/16'
SERVICE_RANGES = ['10.201.0.0/24', '10.245.0.0/16']
KEY = re.compile(r'[A-Za-z0-9+/]{42}[AEIMQUYcgkosw048]=')
NAME = re.compile(r'[a-z0-9][a-z0-9-]{0,30}')
SSH_KEY = re.compile(r'ssh-ed25519 [A-Za-z0-9+/]{68}')


def hubs(reg):
    """New named hubs supersede the legacy pair; profile references avoid two sources of keys."""
    if 'hubs' not in reg:
        return dict(cloud=reg['core'], **({'core1': reg['campus_hub']} if 'campus_hub' in reg else {}))
    result = {}
    for entry in reg['hubs']:
        name = entry['name']
        if not NAME.fullmatch(name) or name in result: raise ValueError('invalid or duplicate hub name')
        profile = entry.get('profile')
        if profile not in (None, 'core', 'campus_hub'): raise ValueError('unknown legacy hub profile')
        result[name] = dict(reg[profile] if profile else {}, **{k: v for k, v in entry.items() if k != 'profile'})
    if 'cloud' not in result: raise ValueError('cloud hub required')
    return result


def hub_name(reg, name):
    name = 'core1' if name == 'campus' else name
    if name not in hubs(reg): raise ValueError('unknown hub: '+name)
    return name


def get_hub(reg, name):
    return hubs(reg)[hub_name(reg, name)]


def site_hubs(reg, site):
    primary = hub_name(reg, site.get('primary_hub', site.get('hub', 'cloud')))
    secondary = site.get('secondary_hub')
    if not secondary: return [primary]
    secondary = hub_name(reg, secondary)
    if primary == secondary: raise ValueError('primary and secondary hubs must differ')
    return [primary, secondary]


def selected_hub(reg, site):
    return get_hub(reg, site_hubs(reg, site)[0])


def endpoint(value):
    host, port = value.rsplit(':', 1)
    address = ipaddress.IPv4Address(host)
    if address.is_unspecified or address.is_multicast or address.is_loopback: raise ValueError('endpoint must be a unicast LAN/public address')
    if not 1 <= int(port) <= 65535: raise ValueError('invalid endpoint port')
    return host, int(port)


def validate(reg):
    if not isinstance(reg.get('distributed_hubs',False),bool): raise ValueError('distributed_hubs must be boolean')
    addresses, keys, names = set(), set(), set()
    def public(key):
        if key:
            if not KEY.fullmatch(key) or key in keys: raise ValueError('invalid or duplicate public key')
            keys.add(key)
    for h in hubs(reg).values():
        ip = ipaddress.IPv4Address(h['wg_server_ip'])
        if ip not in ipaddress.ip_network('10.200.0.0/24') or str(ip) in addresses or ip.packed[-1] in (0,255):
            raise ValueError('duplicate or invalid hub address')
        addresses.add(str(ip)); public(h.get('wg_server_pubkey', ''))
        endpoint(h['wg_endpoint'])
        if not re.fullmatch(r'[a-zA-Z0-9_-]{1,15}', h['wg_interface_on_hub']): raise ValueError('invalid interface')
        t = h.get('tcp_fallback', {})
        if t.get('host_key') and not SSH_KEY.fullmatch(t['host_key']): raise ValueError('invalid SSH host key')
        if t:
            endpoint(t['ssh'])
            if not re.fullmatch(r'[a-z_][a-z0-9_-]*',t['user']): raise ValueError('invalid SSH user')
            for field in ('hub_port','local_udp'):
                if not isinstance(t[field],int) or not 1 <= t[field] <= 65535: raise ValueError('invalid relay port')
    for kind in ('sites', 'clients', 'nodes'):
        for s in reg.get(kind, []):
            if not NAME.fullmatch(s['name']) or s['name'] in names: raise ValueError('invalid or duplicate station name')
            names.add(s['name'])
            ip = ipaddress.ip_address(s['wg_ip'])
            if ip.version != 4 or ip not in ipaddress.ip_network('10.200.0.0/24') or str(ip) in addresses:
                raise ValueError('duplicate or invalid tunnel address')
            lo, hi = {'sites': (2, 99), 'nodes': (100, 119), 'clients': (180, 250)}[kind]
            if not lo <= ip.packed[-1] <= hi: raise ValueError('tunnel address is outside its reserved pool')
            addresses.add(str(ip))
            if kind == 'sites':
                selected = site_hubs(reg, s)
                for name,mode in s.get('hub_transports',{}).items():
                    if name not in selected or mode not in ('udp','tcp'): raise ValueError('invalid site hub transport')
                if s.get('core', 'cloud') not in ('cloud', 'campus'): raise ValueError('core must be cloud or campus')
            public(s.get('pubkey', ''))
    mesh_ips, mesh_names, host_keys = set(), set(), set()
    for node in reg.get('cluster_nodes', []):
        if not NAME.fullmatch(node['name']) or node['name'] in mesh_names: raise ValueError('invalid or duplicate cluster node name')
        mesh_names.add(node['name'])
        if node['role'] not in ('primary', 'gnb-node', 'voter'): raise ValueError('invalid cluster role')
        ip = ipaddress.IPv4Address(node['mesh_ip'])
        if ip not in ipaddress.ip_network('10.202.0.0/24') or ip.packed[-1] in (0,255) or str(ip) in mesh_ips:
            raise ValueError('invalid or duplicate mesh IP')
        mesh_ips.add(str(ip)); public(node['mesh_pubkey'])
        if endpoint(node['lan_endpoint'])[1] != 51830: raise ValueError('mesh endpoint port must be 51830')
        if node['transport'] not in ('udp', 'tcp'): raise ValueError('invalid mesh transport')
        if node['role'] == 'voter' and node['transport'] != 'tcp': raise ValueError('cloud voter requires TCP transport')
        key = node['ssh_host_key']
        if key:
            if not SSH_KEY.fullmatch(key) or key in host_keys: raise ValueError('invalid or duplicate SSH host key')
            host_keys.add(key)


def peer_plan(reg, hub):
    validate(reg)
    hub = hub_name(reg, hub)
    # No change to the existing two-hub deployment until distributed_hubs is explicitly enabled.
    if not reg.get('distributed_hubs', False): return legacy_plan(reg, hub)
    profiles = hubs(reg); peers = []
    for name, h in profiles.items():
        if name != hub:
            peers.append({'name': name+'-hub', 'public_key': h.get('wg_server_pubkey', ''),
                          'allowed_ips': [h['wg_server_ip']+'/32']})
    for kind in ('sites', 'clients', 'nodes'):
        for s in reg.get(kind, []):
            node_site = kind == 'sites' and s['name'] in profiles and any(n['name']==s['name'] and n['role']=='gnb-node' for n in reg.get('cluster_nodes',[]))
            direct = hub in site_hubs(reg, s) if kind == 'sites' else hub == 'cloud'
            if node_site: direct = hub == s['name']
            if direct:
                peers.append({'name': s['name'], 'public_key': s.get('pubkey', ''), 'allowed_ips': [s['wg_ip']+'/32']})
            else:
                owner = site_hubs(reg, s)[0] if kind == 'sites' else 'cloud'
                if node_site and hub != 'cloud': owner = s['name']
                next(p for p in peers if p['name'] == owner+'-hub')['allowed_ips'].append(s['wg_ip']+'/32')
    if hub == 'cloud':
        candidates = reg.get('campus_hubs', ['core1', 'site-b'])
        if len(candidates) != 2 or len(set(candidates)) != 2 or 'cloud' in candidates:
            raise ValueError('campus_hubs must name two distinct campus hubs')
        for name in candidates: get_hub(reg, name)
        next(p for p in peers if p['name'] == candidates[0]+'-hub')['allowed_ips'] += SERVICE_RANGES
    else:
        next(p for p in peers if p['name'] == 'cloud-hub')['allowed_ips'] += ['0.0.0.0/0', '10.10.0.0/24', '10.244.0.0/16']
    assert_site_owners(reg, peers)
    return peers


def legacy_plan(reg, hub):
    if hub not in ('cloud', 'core1'): raise ValueError('enable distributed_hubs before configuring new hubs')
    peers, remote_sites = [], []
    def peer(name, key, allowed): peers.append({'name': name, 'public_key': key, 'allowed_ips': allowed})
    for s in reg['sites']:
        cidr = s['wg_ip']+'/32'
        if site_hubs(reg, s)[0] == hub: peer(s['name'], s.get('pubkey', ''), [cidr])
        else: remote_sites.append(cidr)
    if hub == 'cloud':
        for kind in ('nodes', 'clients'):
            for p in reg.get(kind, []): peer(p['name'], p['pubkey'], [p['wg_ip']+'/32'])
        if 'core1' in hubs(reg):
            c = get_hub(reg, 'campus')
            peer('campus-hub', c['wg_server_pubkey'], [c['wg_server_ip']+'/32']+SERVICE_RANGES+remote_sites)
    else:
        peer('cloud-hub', reg['core']['wg_server_pubkey'], ['0.0.0.0/0', reg['core']['wg_server_ip']+'/32',
             '10.200.0.0/24', '10.10.0.0/24', '10.244.0.0/16']+remote_sites)
    assert_site_owners(reg, peers)
    return peers


def assert_site_owners(reg, peers):
    """Each interface has exactly one explicit /32 owner, even with overlapping broader ranges."""
    for s in reg['sites']:
        cidr = s['wg_ip']+'/32'
        owners = [p for p in peers if cidr in p['allowed_ips']]
        if len(owners) != 1: raise ValueError(f'{cidr} must appear in exactly one peer')
        nets = [(ipaddress.ip_network(n).prefixlen, p['name']) for p in peers for n in p['allowed_ips']
                if ipaddress.ip_address(s['wg_ip']) in ipaddress.ip_network(n)]
        winners = [name for prefix, name in nets if prefix == max(n[0] for n in nets)]
        if winners != [owners[0]['name']]: raise ValueError('ambiguous longest-prefix owner')

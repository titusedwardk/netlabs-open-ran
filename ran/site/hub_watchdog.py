#!/usr/bin/env python3
"""Move service prefixes between two WireGuard peers. Preview unless --apply is supplied.

The config contains public keys, hub /32s and static allowed_ips. The persisted WG
config keeps the primary on boot; the daemon infers the live owner after restart.
"""
import argparse
import fcntl
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import time


class Decision:
    def __init__(self, active=0, failures=3, recovery=6, hold=60):
        self.active, self.failures, self.recovery, self.hold = active, failures, recovery, hold
        self.bad = self.good_primary = 0
        self.switched = float('-inf')
        self.service_outage = False

    def tick(self, hubs, service, now):
        self.bad = self.bad+1 if not hubs[self.active] or not service else 0
        self.good_primary = self.good_primary+1 if hubs[0] else 0
        if service: self.service_outage = False
        other = 1-self.active
        target = self.active
        if now-self.switched >= self.hold:
            if self.bad >= self.failures and hubs[other] and (not hubs[self.active] or not self.service_outage):
                target = other
            elif self.active == 1 and self.good_primary >= self.recovery and service:
                target = 0
        if target != self.active:
            self.service_outage = not service
            self.active, self.switched, self.bad, self.good_primary = target, now, 0, 0
        return self.active


def validate(cfg):
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,15}', cfg['interface']): raise ValueError('invalid interface')
    if len(cfg['peers']) != 2: raise ValueError('exactly two hub peers required')
    keys = [p['public_key'] for p in cfg['peers']]
    if len(set(keys)) != 2 or any(not re.fullmatch(r'[A-Za-z0-9+/]{42}[AEIMQUYcgkosw048]=', k) for k in keys):
        raise ValueError('two distinct hub public keys required')
    movable = {str(ipaddress.IPv4Network(n)) for n in cfg['ranges']}
    if not {'10.201.0.0/24', '10.245.0.0/16'} <= movable: raise ValueError('service ranges required')
    for n in movable:
        net = ipaddress.IPv4Network(n)
        if n not in ('10.201.0.0/24', '10.245.0.0/16') and not (net.prefixlen == 32 and net.subnet_of(ipaddress.IPv4Network('10.200.0.0/24'))):
            raise ValueError('only service ranges and remote site /32s may move')
    all_static = []
    for p in cfg['peers']:
        ipaddress.IPv4Address(p['ip'])
        for n in p['allowed_ips']:
            net = ipaddress.IPv4Network(n)
            if net.prefixlen == 0 or str(net) in movable: raise ValueError('invalid static range')
            all_static.append((net, p['public_key']))
        if p['ip']+'/32' not in p['allowed_ips']: raise ValueError('each hub needs an independent probe /32')
    for ip in [p['ip'] for p in cfg['peers']]:
        matches = [(n.prefixlen, key) for n,key in all_static if ipaddress.IPv4Address(ip) in n]
        if len([key for prefix,key in matches if prefix == max(n[0] for n in matches)]) != 1:
            raise ValueError('ambiguous hub probe ownership')
    return cfg


def commands(cfg, active):
    validate(cfg)
    # Strip first, then grant. At every step at most one peer owns each prefix.
    result = []
    for p in cfg['peers']:
        result.append(['wg', 'set', cfg['interface'], 'peer', p['public_key'], 'allowed-ips', ','.join(p['allowed_ips'])])
    p = cfg['peers'][active]
    result.append(['wg', 'set', cfg['interface'], 'peer', p['public_key'], 'allowed-ips', ','.join(p['allowed_ips']+cfg['ranges'])])
    return result


def live_owner(cfg):
    out = subprocess.check_output(['wg', 'show', cfg['interface'], 'allowed-ips'], text=True, timeout=10)
    owners = {}
    for line in out.splitlines():
        parts = line.split()
        if parts: owners[parts[0]] = set(''.join(parts[1:]).split(','))
    matches = [i for i,p in enumerate(cfg['peers']) if set(cfg['ranges']) <= owners.get(p['public_key'], set())]
    return matches[0] if len(matches) == 1 else None


def move(cfg, active):
    for cmd in commands(cfg, active): subprocess.run(cmd, check=True, timeout=10)
    for cidr in cfg['ranges']:
        subprocess.run(['ip', '-4', 'route', 'replace', cidr, 'dev', cfg['interface']], check=True, timeout=10)


def connect(host, port, protocol=socket.IPPROTO_TCP):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM, protocol) as sock:
            sock.settimeout(2); sock.connect((host, port))
        return True
    except OSError: return False


def hub_probe(peer):
    result = subprocess.run(['ping', '-n', '-q', '-c', '1', '-W', '1', peer['ip']], capture_output=True, timeout=3)
    return result.returncode == 0 or connect(peer['ip'], peer.get('probe_port', 22))


def service_probe(cfg):
    host = cfg.get('service_ip', '10.201.0.241'); port = cfg.get('service_port', 38412)
    tcp = connect(host, port)
    # N2 normally listens on SCTP only. A TCP refusal is not an AMF failure.
    sctp = tcp or connect(host, port, 132)
    return sctp, tcp


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--apply', action='store_true'); parser.add_argument('--once', action='store_true')
    parser.add_argument('--state', type=Path, default=Path('/run/netlabs5g/hub-watchdog.json'))
    args = parser.parse_args(); cfg = validate(json.loads(args.config.read_text()))
    if not args.apply:
        print(json.dumps({'primary_commands': commands(cfg, 0), 'secondary_commands': commands(cfg, 1)}, indent=2)); return
    if os.geteuid() != 0: parser.error('apply requires root')
    # Same lock as hub reconcile/installer; hold only for reads and route mutations.
    lockpath = cfg.get('lock', '/run/netlabs5g-wg-hub.lock')
    if lockpath not in ('/run/netlabs5g-wg-hub.lock', '/run/netlabs5g-site-hubs.lock'): raise ValueError('invalid lock')
    with open(lockpath, 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        active = live_owner(cfg)
        if active is None: active = 0; move(cfg, active)
        ctl = Decision(active, cfg.get('failures', 3), cfg.get('recovery', 6), cfg.get('hold', 60))
        fcntl.flock(lock, fcntl.LOCK_UN)
        while True:
            try:
                health = [hub_probe(p) for p in cfg['peers']]
                service, tcp = service_probe(cfg)
                previous = ctl.active
                active = ctl.tick(health, service, time.monotonic())
                fcntl.flock(lock, fcntl.LOCK_EX)
                try:
                    if previous != active or live_owner(cfg) != active: move(cfg, active)
                finally: fcntl.flock(lock, fcntl.LOCK_UN)
                args.state.parent.mkdir(parents=True, exist_ok=True)
                tmp = args.state.with_suffix('.tmp')
                tmp.write_text(json.dumps({'active': cfg['peers'][active]['name'], 'hub_health': health,
                    'amf_reachable': service, 'amf_tcp_reachable': tcp, 'updated': int(time.time())})+'\n')
                os.replace(tmp, args.state)
            except (OSError, subprocess.SubprocessError) as error:
                print('hub watchdog retry: '+str(error), flush=True)
            if args.once: return
            time.sleep(cfg.get('interval', 5))


if __name__ == '__main__': main()

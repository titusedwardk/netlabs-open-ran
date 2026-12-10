#!/usr/bin/env python3
"""Read-only quorum evidence from a surviving member, including a one-member-loss drill."""
import argparse
import json
import socket
from common import api_ready, etcd, load, member_for, members, mesh_ready, node_ready, root


def check(cfg, allow_one_down=False):
    current = members()
    if len(current) != 3 or any(m.get('isLearner') for m in current):
        raise RuntimeError('HA acceptance requires exactly three voting members')
    configured = {m['name']: m for m in cfg['members']}
    if {m['name'] for m in current} != set(configured):
        raise RuntimeError('configured and actual member sets differ')
    healthy, leaders, clusters = [], set(), set()
    for m in current:
        expected = configured[m['name']]
        if m['peerURLs'] != ['https://' + expected['ip'] + ':2380']:
            raise RuntimeError('foreign etcd peer URL')
        endpoint = '--endpoints=https://' + expected['ip'] + ':2379'
        try:
            etcd('endpoint', 'health', endpoint)
            status = json.loads(etcd('endpoint', 'status', endpoint, '-w', 'json'))[0]['Status']
            if status.get('errors') or not status['leader']:
                raise RuntimeError('etcd endpoint has errors/no leader')
            leaders.add(status['leader']); clusters.add(status['header']['cluster_id'])
            node_ready(expected['name'], expected['ip'])
            healthy.append(expected['name'])
        except (RuntimeError, OSError):
            print('UNAVAILABLE ' + expected['name'])
    required = 2 if allow_one_down else 3
    if len(healthy) < required or len(leaders) != 1 or len(clusters) != 1:
        raise RuntimeError('quorum/leader/node readiness gate failed')
    api_ready()
    print(f'PASS healthy voting endpoints={len(healthy)}/3; quorum=2; one leader; one cluster; API ready')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', default='/etc/netlabs5g/ha.json')
    p.add_argument('--node', default=socket.gethostname())
    p.add_argument('--allow-one-down', action='store_true')
    a = p.parse_args(); cfg = load(a.config); m = member_for(cfg, a.node)
    root(); mesh_ready(cfg, m); check(cfg, a.allow_one_down)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, ValueError, OSError) as e:
        raise SystemExit(str(e)) from None

#!/usr/bin/env python3
"""Fail closed before a deploy: check kubectl's actual nodes against the selected site."""
import argparse
import ipaddress
import json
import sys


def check(nodes, cp_name, cp_ip, worker_name, worker_ip, pod_cidr, allow_extra_nodes=False, expected_nodes=None):
    items = nodes.get('items', [])
    actual = {n['metadata']['name']: n for n in items}
    pairs = ((cp_name, cp_ip), (worker_name, worker_ip))
    if expected_nodes:
        pairs = []
        for entry in expected_nodes.split():
            name, address = entry.split('=', 1)
            if not name or name in dict(pairs):
                raise ValueError('duplicate/empty expected node')
            ipaddress.IPv4Address(address)
            pairs.append((name, address))
        if set(actual) != set(dict(pairs)):
            raise ValueError('wrong cluster: expected node set differs')
    for name, address in pairs:
        if name not in actual:
            raise ValueError(f'wrong cluster: expected node {name}')
        ips = {a['address'] for a in actual[name].get('status', {}).get('addresses', []) if a['type'] == 'InternalIP'}
        if address not in ips:
            raise ValueError(f'wrong cluster: {name} must have InternalIP {address}')
    expected = ipaddress.ip_network(pod_cidr)
    for n in items:
        for cidr in n.get('spec', {}).get('podCIDRs', [n.get('spec', {}).get('podCIDR')]):
            if cidr and not ipaddress.ip_network(cidr).subnet_of(expected):
                raise ValueError('wrong cluster: foreign pod CIDR')
    if not expected_nodes and not allow_extra_nodes and cp_name == worker_name and set(actual) != {cp_name}:
        raise ValueError('wrong cluster: single-node profile requires exactly its own node')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ('cp-name', 'cp-ip', 'worker-name', 'worker-ip', 'pod-cidr'):
        p.add_argument('--'+arg, required=True)
    p.add_argument("--allow-extra-nodes", action="store_true", help="cluster-init CP check before worker enrollment")
    p.add_argument('--expected-nodes', help='exact space-separated name=InternalIP map for a distributed profile')
    a = p.parse_args()
    try:
        check(json.load(sys.stdin), a.cp_name, a.cp_ip, a.worker_name, a.worker_ip, a.pod_cidr, a.allow_extra_nodes, a.expected_nodes)
    except (ValueError, KeyError, TypeError) as e:
        sys.exit(f'[cluster-guard] {e}')

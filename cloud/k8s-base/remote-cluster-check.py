#!/usr/bin/env python3
"""Fail closed before allowing workloads onto a remote node; query through operator SSH."""
import json
import os
import shlex
import subprocess
import sys


def tolerates(taints, tolerations):
    return all(any((not t.get('effect') or t['effect'] == taint['effect']) and
                   ((t.get('operator', 'Equal') == 'Exists' and (not t.get('key') or t['key'] == taint['key'])) or
                    (t.get('key') == taint['key'] and t.get('value', '') == taint.get('value', '')))
                   for t in tolerations) for taint in taints if taint['effect'] == 'NoSchedule')


def cloud_bound(spec):
    """Existing hub exporter and UPF prober have wildcard tolerations but hard cloud placement."""
    selectors = spec.get('nodeSelector', {})
    if selectors.get('kubernetes.io/hostname') in ('control-plane', 'worker') or selectors.get('netlabs5g.io/location') == 'cloud':
        return True
    # UPF is explicitly kept cloud-local by this rollout; required colocation cannot put its prober remote.
    terms = spec.get('affinity', {}).get('podAffinity', {}).get('requiredDuringSchedulingIgnoredDuringExecution', [])
    return any(t.get('topologyKey') == 'kubernetes.io/hostname' and t.get('namespaces') == ['open5gs'] and
               t.get('labelSelector', {}).get('matchLabels', {}).get('app.kubernetes.io/name') == 'upf' for t in terms)


def remote_affinity(spec):
    terms = spec.get('affinity', {}).get('nodeAffinity', {}).get('requiredDuringSchedulingIgnoredDuringExecution', {}).get('nodeSelectorTerms', [])
    return bool(terms) and all(any(e.get('key') == 'netlabs5g.io/location' and e.get('operator') == 'In' and
                                  e.get('values') == ['remote'] for e in t.get('matchExpressions', [])) for t in terms)


def main():
    hub = os.environ.get('NETLABS5G_HUB', 'control-plane')
    def get(*args):
        return json.loads(subprocess.check_output(['ssh', hub, shlex.join(['kubectl', 'get', *args, '-o', 'json'])]))
    failed = []
    ds = get('daemonsets', '-A')['items']
    required = {'calico-node', 'csi-node-driver', 'kube-proxy', 'node-exporter'}
    taint = [{'key': 'netlabs5g.io/remote', 'value': 'true', 'effect': 'NoSchedule'}]
    found = set()
    for d in ds:
        name = d['metadata']['name']
        if name not in required: continue
        found.add(name); spec = d['spec']['template']['spec']
        ok = tolerates(taint, spec.get('tolerations', []))
        print(f'{d["metadata"]["namespace"]}/{name}: remote taint tolerated={ok}; selector={spec.get("nodeSelector", {})}; affinity={spec.get("affinity", {})}')
        if not ok: failed.append(name+' lacks a remote toleration')
    failed += ['missing DS '+n for n in sorted(required-found)]
    # Remote tolerations on non-moved controllers are a policy breach.
    allowed = {'netlabs-ai', 'netlabs-ai-cp', 'netlabs-agent', 'netlabs-search', 'grafana', 'loki', 'alloy'}
    for kind in ('deployments', 'statefulsets'):
        for d in get(kind, '-A')['items']:
            ns, name = d['metadata']['namespace'], d['metadata']['name']
            spec = d['spec']['template']['spec']
            if tolerates(taint, spec.get('tolerations', [])) and not cloud_bound(spec) and ns not in ('kube-system', 'calico-system', 'tigera-operator', 'metallb-system'):
                if name not in allowed or not remote_affinity(spec):
                    failed.append(f'{ns}/{name} can schedule remotely without approved required affinity')
    if failed:
        print('\n'.join('FAIL: '+f for f in failed), file=sys.stderr); sys.exit(1)
    print('PASS toleration audit. After join verify all four DS pods actually Ready on dell-worker (affinity/selectors may constrain them).')


if __name__ == '__main__': main()

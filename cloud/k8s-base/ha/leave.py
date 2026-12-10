#!/usr/bin/env python3
"""Remove a healthy member from a SURVIVING control-plane host; never reset a host."""
import argparse
import json
import socket
from common import K, api_ready, etcd, load, member_for, members, root, run


def remove(cfg, target, local):
    if target == local:
        raise ValueError('run leave on a surviving member, not on the departing host')
    member = member_for(cfg, target)
    api_ready()
    current = members()
    matches = [m for m in current if m['name'] == target and m['peerURLs'] == ['https://' + member['ip'] + ':2380']]
    if not matches:
        raise RuntimeError('member already absent: inspect/drain/delete node manually; removal is not replayed')
    if len(matches) != 1 or len(current) < 3:
        raise RuntimeError('clean leave requires at least three members before removal')
    # This is a clean leave, not force recovery: refuse unless all old members are healthy.
    etcd('endpoint', 'health', '--cluster')
    etcd('member', 'remove', format(matches[0]['ID'], 'x'))
    print('Etcd removal committed. If a later drain fails, finish drain/delete manually; do not replay member removal.', flush=True)
    etcd('endpoint', 'health', '--cluster')
    api_ready()
    run(K + ['cordon', target])
    run(K + ['drain', target, '--ignore-daemonsets', '--delete-emptydir-data', '--timeout=600s'], timeout=660)
    run(K + ['delete', 'node', target])
    print('Member removed before drain/node deletion. On the departing host: stop kubelet; preview cluster-reset.sh; '
          'preserve local PVs and gNB/site services. Update LB/member configs on every survivor before reuse. '
          'Two voters remain: replace the third immediately; another failure loses quorum.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', default='/etc/netlabs5g/ha.json')
    p.add_argument('--node', required=True, help='departing node')
    p.add_argument('--local-node', default=socket.gethostname())
    p.add_argument('--apply', action='store_true')
    a = p.parse_args()
    cfg = load(a.config); member_for(cfg, a.node); member_for(cfg, a.local_node)
    print(f'Plan: require all etcd members healthy; remove {a.node} from etcd FIRST; '
          'cordon/drain (emptyDir data deleted, PDBs respected); delete Node. No host reset or PVC deletion.')
    if not a.apply:
        print('Preview only; no host/cluster calls. Add --apply.'); return
    root(); remove(cfg, a.node, a.local_node)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, ValueError, OSError) as e:
        raise SystemExit(str(e)) from None

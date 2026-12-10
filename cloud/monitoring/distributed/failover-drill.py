#!/usr/bin/env python3
"""Preview a primary drain or observe a manually powered-off primary; report recovery timings.

No mutation without --execute. A successful UE hook must perform a fresh registration,
not merely ping a phone that registered before the drill. No raw logs are retained.
"""
import argparse
import datetime
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.parse

spec = importlib.util.spec_from_file_location('distributed_deploy', Path(__file__).with_name('deploy.py'))
deploy = importlib.util.module_from_spec(spec); spec.loader.exec_module(deploy)
IMS = ('ims-mysql', 'ims-dns', 'ims-pyhss', 'ims-icscf', 'ims-scscf', 'ims-core', 'netlabs-smsc')


def ready(value):
    spec, status = value.get('spec', {}), value.get('status', {})
    return (status.get('observedGeneration', 0) >= value.get('metadata', {}).get('generation', 0)
            and status.get('availableReplicas', 0) == spec.get('replicas', 1) == 1
            and status.get('updatedReplicas', 0) == 1)


def fresh_pods(value):
    pods = [p for p in value['items'] if not p.get('metadata', {}).get('deletionTimestamp')
            and p.get('status', {}).get('phase') not in ('Succeeded', 'Failed')]
    return bool(pods) and all(p.get('spec', {}).get('nodeName') != 'core1' and
                            any(c['type'] == 'Ready' and c['status'] == 'True'
                                for c in p.get('status', {}).get('conditions', [])) for p in pods)


def off_primary(snapshot, namespace, required):
    """Check every critical controller and its current pods, ignoring AI and Jobs.

    Label-only namespace queries also return primary-only AI pods and completed
    Helm hooks. Match the actual critical controllers instead, and require the
    named baseline so an empty/partial response cannot pass.
    """
    items = snapshot.get('items', [])
    controllers = []
    for item in items:
        if item.get('kind') not in ('Deployment', 'StatefulSet'):
            continue
        if deploy.placement.workload_class(namespace, item['metadata']['name']) == 'critical':
            controllers.append(item)
    if not set(required) <= {c['metadata']['name'] for c in controllers}:
        return False
    for controller in controllers:
        spec, status = controller['spec'], controller.get('status', {})
        if spec.get('replicas', 1) != 1 or status.get('observedGeneration', 0) < controller['metadata'].get('generation', 1):
            return False
        count = 'availableReplicas' if controller['kind'] == 'Deployment' else 'readyReplicas'
        if status.get(count, 0) != 1 or status.get('updatedReplicas', 0) != 1:
            return False
        selector = spec['selector']
        if selector.get('matchExpressions') or not selector.get('matchLabels'):
            return False  # The deployed charts use matchLabels only.
        pods = [p for p in items if p.get('kind') == 'Pod' and
                all(p['metadata'].get('labels', {}).get(k) == v for k, v in selector['matchLabels'].items())]
        if not fresh_pods({'items': pods}):
            return False
    return bool(controllers)


def pfcp_ready(logs, endpoints):
    addresses = {a['ip'] for e in endpoints for s in e.get('subsets', []) for a in s.get('addresses', [])}
    states = {}
    for line in logs.splitlines():
        if 'PFCP associated' in line or 'PFCP de-associated' in line:
            for ip in re.findall(r'\d+\.\d+\.\d+\.\d+', line):
                states[ip] = 'PFCP associated' in line
    return (len(endpoints) == 2 and all(len({a['ip'] for s in e.get('subsets', []) for a in s.get('addresses', [])}) == 1 for e in endpoints)
            and len(addresses) == 2 and all(states.get(ip, False) for ip in addresses))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--execute', action='store_true')
    ap.add_argument('--mode', choices=['drain', 'observe-poweroff'], default='drain')
    ap.add_argument('--context', default='campus')
    ap.add_argument('--ue-hook', type=Path, help='absolute executable that returns 0 only after fresh UE+IMS registration')
    ap.add_argument('--timeout', type=int, default=600)
    ap.add_argument('--report', type=Path, default=Path('failover-report.json'))
    args = ap.parse_args()
    if args.timeout < 1:
        ap.error('--timeout must be positive')
    if not args.execute:
        print('PREVIEW: verify three Ready mesh nodes; '+args.mode+' core1; observe fresh AMF NG, both PFCP associations, IMS and a UE registration.')
        print('Drain uses --ignore-daemonsets --delete-emptydir-data; primary-only pods stop. No force eviction or volume detach. Node stays cordoned for operator recovery.')
        return 0
    if os.geteuid() != 0:
        ap.error('--execute must run as root on a surviving cluster node')
    if args.ue_hook and (not args.ue_hook.is_absolute() or not os.access(args.ue_hook, os.X_OK)):
        ap.error('--ue-hook must be an absolute executable')
    k = ['kubectl', '--context', args.context, '--request-timeout=10s']
    def run(*command):
        return subprocess.check_output(k+list(command), text=True, stderr=subprocess.DEVNULL, timeout=15)
    deploy.check_nodes(json.loads(run('get', 'nodes', '-o', 'json')))
    # Quorum/storage/route/backup checks are a human gate, documented in 04-workloads.
    started = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    started_epoch = time.time()
    t0 = time.monotonic()
    result = {'started_utc': started, 'mode': args.mode, 'seconds': {}, 'complete': False,
              'ue': 'hook required' if not args.ue_hook else 'pending'}
    def save():
        fd = os.open(args.report, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, 'w') as stream:
            json.dump(result, stream, indent=2)
    def mark(key):
        if key not in result['seconds']:
            result['seconds'][key] = round(time.monotonic()-t0, 3)
            print(key+': '+str(result['seconds'][key])+' s')
    draining = None
    try:
        if args.mode == 'drain':
            subprocess.run(k+['cordon', 'core1'], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            # Run drain asynchronously so observations include recovery during eviction.
            draining = subprocess.Popen(k+['drain', 'core1', '--ignore-daemonsets', '--delete-emptydir-data',
                                           '--timeout=180s'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            draining = None
            print('Observation started. Power off the primary now using the approved physical procedure.')
        while time.monotonic()-t0 < args.timeout:
            result['complete'] = False
            try:
                if args.mode == 'observe-poweroff':
                    node = json.loads(run('get', 'node', 'core1', '-o', 'json'))
                    if any(c['type'] == 'Ready' and c['status'] == 'True' for c in node.get('status', {}).get('conditions', [])):
                        save(); time.sleep(5); continue
                    mark('primary_not_ready')
                snapshots = {ns: json.loads(run('-n', ns, 'get', 'deployments,statefulsets,pods', '-o', 'json'))
                             for ns in ('open5gs', 'ims', 'monitoring')}
                core_ok = off_primary(snapshots['open5gs'], 'open5gs', ('open5gs-amf', 'open5gs-smf', 'open5gs-upf', 'open5gs-mongodb'))
                ims_ok = off_primary(snapshots['ims'], 'ims', IMS)
                alerts_ok = off_primary(snapshots['monitoring'], 'monitoring', ('netlabs5g-ops', 'prometheus-light', 'alertmanager', 'kube-state-metrics', 'core-rebinder'))
                if core_ok and ims_ok and alerts_ok:
                    mark('critical_pods_off_primary')
                amf_ok = pfcp_ok = False
                if core_ok:
                    expr = '(gnb{job="open5gs-amf"} > 0) and (timestamp(gnb{job="open5gs-amf"}) >= '+str(started_epoch)+')'
                    query = 'http://127.0.0.1:9090/api/v1/query?'+urllib.parse.urlencode({'query': expr})
                    amf = json.loads(run('-n', 'monitoring', 'exec', 'deploy/prometheus-light', '--', 'wget', '-q', '-O-', query))
                    amf_ok = amf.get('status') == 'success' and bool(amf.get('data', {}).get('result'))
                    if amf_ok:
                        mark('amf_ng_up')
                    smf = run('-n', 'open5gs', 'logs', 'deploy/open5gs-smf', '--since-time='+started)
                    endpoints = [json.loads(run('-n', ns, 'get', 'endpoints', name, '-o', 'json'))
                                 for ns, name in [('open5gs', 'open5gs-upf-pfcp'), ('ims', 'ims-upf-pfcp')]]
                    pfcp_ok = pfcp_ready(smf, endpoints)
                    if pfcp_ok:
                        mark('pfcp_both_associated')
                if ims_ok:
                    mark('ims_ready')
                healthy = core_ok and ims_ok and alerts_ok and amf_ok and pfcp_ok
                if args.ue_hook and healthy and 'ue_registered' not in result['seconds']:
                    attempt = subprocess.run([str(args.ue_hook)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                             timeout=30, check=False)
                    if attempt.returncode == 0:
                        mark('ue_registered'); result['ue'] = 'fresh UE and IMS registration passed'
                result['complete'] = healthy and 'ue_registered' in result['seconds']
                if draining is not None and draining.poll() not in (None, 0):
                    result['drain_exit_code'] = draining.returncode
                    break
                if result['complete'] and (draining is None or draining.poll() == 0):
                    break
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired, ValueError, KeyError):
                pass  # A temporary API outage or unavailable pod is an observation, never success.
            save()
            time.sleep(5)
        if draining is not None:
            if draining.poll() is None:
                draining.terminate()
            result['drain_exit_code'] = draining.wait(timeout=15)
        save()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, KeyboardInterrupt):
        result['error'] = 'drill interrupted/command failed; inspect locally; node may remain cordoned'
        save()
        return 1
    finally:
        if draining is not None and draining.poll() is None:
            draining.terminate()
            draining.wait(timeout=15)
    print('Report: '+str(args.report))
    return 0 if result['complete'] and result.get('drain_exit_code', 0) == 0 else 1


if __name__ == '__main__':
    sys.exit(main())

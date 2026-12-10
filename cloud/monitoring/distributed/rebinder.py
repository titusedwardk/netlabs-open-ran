#!/usr/bin/env python3
"""Re-resolve headless UPF peers when their pod IPs change; no third-party modules.

Open5GS 2.7.5 resolves configured PFCP DNS peers at startup. Restart SMF, then
AMF, after two stable endpoint observations. Deterministic annotations make
repeated controller starts/idempotent reconciliations safe.
"""
import hashlib
import json
import os
from pathlib import Path
import ssl
import time
import urllib.error
import urllib.request

TOKEN = Path('/var/run/secrets/kubernetes.io/serviceaccount/token')
CA = '/var/run/secrets/kubernetes.io/serviceaccount/ca.crt'
BASE = 'https://'+os.environ.get('KUBERNETES_SERVICE_HOST', 'kubernetes.default.svc')+':'+os.environ.get('KUBERNETES_SERVICE_PORT_HTTPS', '443')
ANNOTATION = 'netlabs5g.io/pfcp-peers'


def request(path, method='GET', data=None):
    headers = {'Authorization': 'Bearer '+TOKEN.read_text().strip()}
    if data is not None:
        headers['Content-Type'] = 'application/merge-patch+json'
    req = urllib.request.Request(BASE+path, headers=headers, method=method,
                                 data=None if data is None else json.dumps(data).encode())
    with urllib.request.urlopen(req, context=ssl.create_default_context(cafile=CA), timeout=10) as response:
        return json.load(response)


def fingerprint(endpoints):
    peers = []
    for endpoint in endpoints:
        ips = sorted({a['ip'] for s in endpoint.get('subsets', []) for a in s.get('addresses', [])})
        if len(ips) != 1:
            return None  # Never restart against no peer or ambiguous duplicate UPFs.
        peers.append(ips[0])
    return hashlib.sha256(json.dumps(peers).encode()).hexdigest()[:20]


def reconcile(signature, api=request):
    for name in ('open5gs-smf', 'open5gs-amf'):
        path = '/apis/apps/v1/namespaces/open5gs/deployments/'+name
        deployment = api(path)
        template = deployment['spec']['template']
        if template.get('metadata', {}).get('annotations', {}).get(ANNOTATION) != signature:
            api(path, 'PATCH', {'spec': {'template': {'metadata': {'annotations': {ANNOTATION: signature}}}}})
            return False  # Wait for SMF availability before touching AMF.
        status = deployment.get('status', {})
        if (status.get('observedGeneration', 0) < deployment['metadata']['generation'] or
                status.get('updatedReplicas', 0) != 1 or status.get('availableReplicas', 0) != 1):
            return False
    return True


def main():
    previous = None
    while True:
        try:
            endpoints = [request('/api/v1/namespaces/'+ns+'/endpoints/'+name) for ns, name in
                         [('open5gs', 'open5gs-upf-pfcp'), ('ims', 'ims-upf-pfcp')]]
            signature = fingerprint(endpoints)
            if signature and signature == previous:
                reconcile(signature)
            previous = signature
        except (OSError, ValueError, KeyError, urllib.error.URLError):
            previous = None
            # Do not print response bodies, credentials, endpoint addresses or UE data.
            print('core-rebinder: API/peer unavailable; retrying', flush=True)
        time.sleep(5)


if __name__ == '__main__':
    main()

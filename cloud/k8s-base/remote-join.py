#!/usr/bin/env python3
"""Hidden, memory-only kubeadm join config. Never log tokens, command text or kubeadm output."""
import getpass
import json
import re
import shlex
import subprocess
import sys


def join_config(command, ip):
    args = shlex.split(command)
    if args[:1] == ['sudo']:
        args = args[1:]
    if args[:3] != ['kubeadm', 'join', '10.10.0.11:6443'] or len(args) != 7:
        raise ValueError('paste the standard kubeadm join command for 10.10.0.11:6443')
    flags = dict(zip(args[3::2], args[4::2]))
    if set(flags) != {'--token', '--discovery-token-ca-cert-hash'}:
        raise ValueError('unexpected join flags')
    if not re.fullmatch(r'[a-z0-9]{6}\.[a-z0-9]{16}', flags['--token']):
        raise ValueError('invalid token format')
    if not re.fullmatch(r'sha256:[a-f0-9]{64}', flags['--discovery-token-ca-cert-hash']):
        raise ValueError('invalid CA pin')
    return {'apiVersion': 'kubeadm.k8s.io/v1beta3', 'kind': 'JoinConfiguration',
            'discovery': {'bootstrapToken': {'apiServerEndpoint': '10.10.0.11:6443',
                'token': flags['--token'], 'caCertHashes': [flags['--discovery-token-ca-cert-hash']]}},
            'nodeRegistration': {'name': 'dell-worker', 'criSocket': 'unix:///run/containerd/containerd.sock',
                'taints': [{'key': 'netlabs5g.io/remote', 'value': 'true', 'effect': 'NoSchedule'}],
                'kubeletExtraArgs': {'node-ip': ip, 'node-labels':
                    'netlabs5g.io/location=remote,node.kubernetes.io/exclude-from-external-load-balancers=true'}}}


def main():
    # getpass falls back to echoed stdin if no tty; explicitly refuse that path.
    with open('/dev/tty', 'w') as tty:
        command = getpass.getpass('Paste short-lived join command (hidden): ', stream=tty)
    try:
        config = join_config(command, sys.argv[1])
    except ValueError:
        sys.exit('Invalid join command; token has not been used or logged.')
    result = subprocess.run(['kubeadm', 'join', '--config', '/dev/stdin'],
                            input=json.dumps(config).encode(), stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    if result.returncode:
        sys.exit('kubeadm join failed (output suppressed to protect token). Inspect node status; generate a new token before retrying.')


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Restore-check pod manifests and count comparison; no live database targets."""
import json
import os
from pathlib import Path
import re
import sys


def scratch_resources(namespace):
    if not re.fullmatch(r'backup-check-[0-9a-f]{16}', namespace):
        raise ValueError('unsafe scratch namespace')
    objects = [{'apiVersion': 'networking.k8s.io/v1', 'kind': 'NetworkPolicy',
                'metadata': {'name': 'isolate', 'namespace': namespace},
                'spec': {'podSelector': {}, 'policyTypes': ['Ingress', 'Egress'], 'ingress': [], 'egress': []}}]
    for name, image, mount, command, env in [
        ('mongo', 'mongo:8.0.4', '/data/db', ['mongod', '--bind_ip', '127.0.0.1'], []),
        ('mysql', 'mysql:8.0.41', '/var/lib/mysql', None, [{'name': 'MYSQL_ALLOW_EMPTY_PASSWORD', 'value': 'yes'}]),
    ]:
        container = {'name': name, 'image': image, 'env': env,
                     'resources': {'requests': {'cpu': '100m', 'memory': '256Mi'}, 'limits': {'cpu': '1', 'memory': '3Gi'}},
                     'volumeMounts': [{'name': 'data', 'mountPath': mount}, {'name': 'tmp', 'mountPath': '/tmp'}]}
        if command:
            container['command'] = command
        else:
            container['args'] = ['--bind-address=127.0.0.1', '--skip-log-bin']
        objects.append({'apiVersion': 'v1', 'kind': 'Pod', 'metadata': {'name': name, 'namespace': namespace},
                        'spec': {'restartPolicy': 'Never', 'activeDeadlineSeconds': 1800,
                                 'automountServiceAccountToken': False,
                                 'nodeSelector': {'kubernetes.io/hostname': os.environ.get('RESTORE_NODE', 'control-plane')},
                                 'tolerations': [] if os.environ.get('RESTORE_NODE') == 'core1' else [{'key': 'node-role.kubernetes.io/control-plane', 'operator': 'Exists', 'effect': 'NoSchedule'}],
                                 'containers': [container],
                                 'volumes': [{'name': name, 'emptyDir': {'medium': 'Memory', 'sizeLimit': '2Gi'}} for name in ['data', 'tmp']]}})
    return {'apiVersion': 'v1', 'kind': 'List', 'items': objects}


def compare(manifest, mongo, mysql):
    expected = {f'{db}.{name}': count for db, counts in manifest['mongo']['databases'].items() for name, count in counts.items()}
    expected.update({'pyhss.' + name: count for name, count in manifest['mysql']['tables'].items()})
    actual = {f'{db}.{name}': count for db, counts in mongo['databases'].items() for name, count in counts.items()}
    actual.update({'pyhss.' + name: count for name, count in mysql.items()})
    rows = [(name, expected.get(name), actual.get(name), name in expected and name in actual and expected[name] == actual[name])
            for name in sorted(set(expected) | set(actual))]
    return rows


if __name__ == '__main__':
    if sys.argv[1] == 'pods':
        print(json.dumps(scratch_resources(sys.argv[2])))
    elif sys.argv[1] == 'compare':
        manifest, mongo = [json.loads(Path(p).read_text()) for p in sys.argv[2:4]]
        mysql = dict((name, int(count)) for name, count in (line.split('\t') for line in Path(sys.argv[4]).read_text().splitlines()))
        rows = compare(manifest, mongo, mysql)
        print(f'{"Collection / table":60} {"Expected":>10} {"Restored":>10} Result')
        for name, expected, actual, ok in rows:
            print(f'{name:60} {str(expected):>10} {str(actual):>10} {"PASS" if ok else "FAIL"}')
        sys.exit(0 if rows and all(row[3] for row in rows) else 1)

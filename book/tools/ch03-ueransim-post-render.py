#!/usr/bin/env python3
"""Helm post-renderer for the book's isolated, initially stopped test UE."""
import json
import os
from pathlib import Path
import re
import sys

import yaml


def transform(objects, env):
    release = env['UERANSIM_RELEASE']
    ns = env['UERANSIM_NS']
    run = json.loads((Path.home() / 'ch03-ueransim/run.json').read_text())
    if (run['release'], run['namespace']) != (release, ns):
        raise ValueError('environment differs from prepared run')
    gid, cid = int(env['RFSIM_GNB_ID'], 0), int(env['RFSIM_NR_CELL_ID'], 0)
    if not 0 <= gid < 2**28 or not 0 <= cid < 2**36:
        raise ValueError('invalid test identities')
    if gid == int(env['GNB_ID'], 0) or cid == int(env['NR_CELL_ID'], 0):
        raise ValueError('test identities collide with physical cell')
    found = set()
    for obj in objects:
        name = obj['metadata']['name']
        if obj['kind'] == 'ConfigMap' and name == release:
            text = obj['data']['gnb.yaml']
            # UERANSIM derives a gNB ID from the high idLength bits of its 36-bit NCI.
            for field, value in [('nci', "'0x%010x'" % ((gid << 8) | (cid & 255))), ('idLength', '28')]:
                text, count = re.subn(r'^' + field + r':.*$', field + ': ' + value, text, flags=re.M)
                if count != 1:
                    raise ValueError('chart identity anchor changed: ' + field)
            obj['data']['gnb.yaml'] = text
            found.add('identity')
        if obj['kind'] == 'Deployment' and name == release + '-ues':
            obj['spec']['replicas'] = 0
            containers = obj['spec']['template']['spec']['containers']
            if len(containers) != 1 or containers[0]['args'] != ['ue', '-n', '1']:
                raise ValueError('expected one UE per process')
            variables = containers[0].setdefault('env', [])
            variables[:] = [x for x in variables if x['name'] != 'GNB_IP']
            variables.append(dict(name='GNB_IP', value=release))
            found.add('ue')
    if found != {'identity', 'ue'}:
        raise ValueError('required chart objects not found')
    return objects


if __name__ == '__main__':
    try:
        objects = [o for o in yaml.safe_load_all(sys.stdin) if o]
        result = transform(objects, os.environ)
        sys.stdout.write(yaml.safe_dump_all(result, sort_keys=False))
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as error:
        sys.exit('STOP: ' + str(error))

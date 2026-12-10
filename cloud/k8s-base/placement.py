#!/usr/bin/env python3
"""Stdlib placement renderer; distributed migration is explicit and cloud stays unchanged."""
import argparse
import json
import os
from pathlib import Path
import re
import sys

BASE = Path(__file__).resolve().parent
PVC_MAP = json.loads((BASE / 'remote-pvcs.json').read_text())


ROLE_KEY = 'netlabs5g.io/role'
CLASSES = ('critical', 'primary-only', 'cloud-only')
REPLICATED_CLAIMS = {'ims-mysql-data', 'netlabs-smsc-deps', 'netlabs5g-ops-deps'}


def pod_placement(location, workload_class='critical'):
    if location == 'distributed':
        if workload_class not in CLASSES:
            raise ValueError('unknown distributed placement class: '+workload_class)
        roles = {'critical': ['primary', 'gnb-node'], 'primary-only': ['primary'], 'cloud-only': ['voter']}[workload_class]
        affinity = {'requiredDuringSchedulingIgnoredDuringExecution': {
            'nodeSelectorTerms': [{'matchExpressions': [{'key': ROLE_KEY, 'operator': 'In', 'values': roles}]}]}}
        if workload_class == 'critical':
            affinity['preferredDuringSchedulingIgnoredDuringExecution'] = [{'weight': 100, 'preference': {
                'matchExpressions': [{'key': ROLE_KEY, 'operator': 'In', 'values': ['primary']}]}}]
        tolerations = [{'key': 'node-role.kubernetes.io/control-plane', 'operator': 'Exists', 'effect': 'NoSchedule'}]
        if workload_class == 'cloud-only':
            tolerations.append({'key': 'netlabs5g.io/voter', 'operator': 'Equal', 'value': 'true', 'effect': 'NoSchedule'})
        if workload_class == 'critical':
            tolerations += [{'key': 'node.kubernetes.io/'+key, 'operator': 'Exists', 'effect': 'NoExecute',
                             'tolerationSeconds': 30} for key in ('not-ready', 'unreachable')]
        return {'affinity': {'nodeAffinity': affinity}, 'tolerations': tolerations}
    if location not in ('cloud', 'remote', 'campus'):
        raise ValueError('PLACEMENT must be cloud, remote, campus or distributed')
    result = {'affinity': {'nodeAffinity': {'requiredDuringSchedulingIgnoredDuringExecution': {
        'nodeSelectorTerms': [{'matchExpressions': [{'key': 'netlabs5g.io/location', 'operator': 'In',
                                                   'values': [location]}]}]}}}, 'tolerations': []}
    if location == 'remote':
        result['tolerations'] = [{'key': 'netlabs5g.io/remote', 'operator': 'Equal', 'value': 'true', 'effect': 'NoSchedule'}]
    return result


def render(source, location):
    if location == 'distributed':
        return render_distributed(source)
    place = pod_placement(location)
    def replace(match):
        indent = match['indent']
        selected = dict(place)
        if location == 'cloud' and 'node-role.kubernetes.io/control-plane' in match[0]:
            selected['tolerations'] = [{'key': 'node-role.kubernetes.io/control-plane', 'operator': 'Exists', 'effect': 'NoSchedule'}]
        return indent+'# placement:start\n'+''.join(
            indent+k+': '+json.dumps(v)+'\n' for k, v in selected.items())+indent+'# placement:end'
    result = re.sub(r'(?P<indent> +)# placement:start\n.*?^ +# placement:end', replace, source,
                    flags=re.MULTILINE | re.DOTALL)
    if location == 'campus':
        result = re.sub(r'kubernetes.io/hostname: (control-plane|worker)', 'kubernetes.io/hostname: core1', result)
        result = result.replace('10.10.0.24', '10.201.0.24')
        result = re.sub(r'(?m)^(?P<i> +)tolerations:[^\n]*\n(?:(?P=i)(?: +|-)[^\n]*\n)*',
                        lambda m: m['i']+'tolerations: []\n', result)
        sys.path.insert(0, str(BASE.parent/'monitoring'))
        from campus import manifest
        result = manifest(result)
    if location == 'remote':
        claims = [c for v in PVC_MAP.values() for c in v['claims']] + ['netlabs-ai-eval-models', 'netlabs-ai-eval-models-cp']
        for claim in claims:
            # PVC metadata names and pod references only; do not rename arbitrary strings/config contents.
            result = re.sub(r'(?<=claimName: )'+re.escape(claim)+r'(?=[},\s])', claim+'-remote', result)
            result = re.sub(r'(?<=name: )'+re.escape(claim)+r'(?=, namespace:|$)', claim+'-remote', result, flags=re.MULTILINE)
        # 4B keeps its 16Gi limit: its recorded peak is 13.7 GiB and the remote node has 64 GB.
    return result


def place_job(value, location, workload_class='primary-only'):
    if location == 'cloud':
        return value
    placement = pod_placement(location, workload_class)
    if value.get('kind') == 'List':
        value['items'] = [place_job(v, location, workload_class) for v in value['items']]
        return value
    if value.get('kind') == 'PersistentVolumeClaim':
        if location == 'distributed':
            value.setdefault('spec', {})['storageClassName'] = 'local-path'
            return value
        if location == 'campus':
            return value
        # Eval caches are reproducible and deliberately start fresh on remote; production data uses migration.
        value['metadata']['name'] += '-remote'
        return value
    if value.get('kind') != 'Job':
        raise ValueError('job renderer accepts only Job, PVC or List')
    pod = value['spec']['template']['spec']
    pod.pop('nodeSelector', None)
    pod.pop('nodeName', None)
    pod.update(placement)
    for volume in pod.get('volumes', []) if location == 'remote' else []:
        if 'persistentVolumeClaim' in volume:
            name = volume['persistentVolumeClaim']['claimName']
            if not name.endswith('-remote'):
                volume['persistentVolumeClaim']['claimName'] = name+'-remote'
    return value


def field_span(text, key, indent):
    """Locate a block/flow field in the repository's block-style Kubernetes YAML.

    This is an indentation editor, not a YAML parser. JSON flow values are emitted
    for new fields; embedded ConfigMap documents are never parsed or rewritten.
    Unsupported pod layouts fail closed instead of silently retaining a node pin.
    """
    match = re.search(r'^'+' '*indent+re.escape(key)+r':[^\n]*(?:\n|$)', text, re.M)
    if not match:
        return None
    end = match.end()
    for line in text[end:].splitlines(True):
        stripped = line.lstrip(' ')
        depth = len(line)-len(stripped)
        if stripped.strip() and not stripped.startswith('#'):
            if depth < indent or (depth == indent and not stripped.startswith('-')):
                break
        end += len(line)
    return match.start(), end


def set_fields(text, indent, updates):
    for key, value in updates.items():
        span = field_span(text, key, indent)
        if span:
            text = text[:span[0]]+text[span[1]:]
        if value is not None:
            text = text.rstrip()+'\n'+' '*indent+key+': '+json.dumps(value)+'\n'
    return text


def metadata_field(doc, key):
    meta = field_span(doc, 'metadata', 0)
    if not meta:
        return ''
    text = doc[meta[0]:meta[1]]
    match = re.search(r'(?:\{|,|\n)\s*'+key+r':\s*["\']?([\w.-]+)', text)
    return match[1] if match else ''


def workload_class(namespace, name):
    if namespace == 'netlabs5g-public' or name in ('udp-over-tcp', 'netlabs5g-hub-exporter'):
        return 'cloud-only'
    # The backup mirror serves the server's own backup directory; it cannot fail over.
    if namespace == 'ric' or name.startswith(('netlabs-ai', 'netlabs-agent', 'netlabs-search')) or name == 'netlabs5g-backup-mirror':
        return 'primary-only'
    if namespace in ('ims', 'open5gs'):
        return 'critical'
    if name in ('netlabs5g-ops', 'alertmanager', 'prometheus-light', 'kube-state-metrics', 'netlabs5g-path-prober', 'core-rebinder'):
        return 'critical'
    if name in ('prometheus', 'grafana', 'loki', 'alloy'):
        return 'primary-only'
    raise ValueError('unclassified distributed workload: '+namespace+'/'+name)


def kamailio_command(component):
    profile = os.environ.get('IMS_MEMORY_PROFILE', 'default')
    if profile not in ('default', 'lean'):
        raise ValueError('IMS_MEMORY_PROFILE must be default or lean')
    shm = os.environ.get('KAMAILIO_SHM_MB', '32' if profile == 'lean' else '')
    pkg = os.environ.get('KAMAILIO_PKG_MB', '8' if profile == 'lean' else '')
    for value in (shm, pkg):
        if value and (not value.isdecimal() or not 1 <= int(value) <= 2048):
            raise ValueError('Kamailio memory sizes must be integers in 1..2048 MiB')
    if not (shm or pkg):
        return None
    # Keep the stock startup/DB/config logic. Only intercept the final exec; resolve
    # the real binary before changing PATH and strip only the overridden options.
    options = (' -m '+shm if shm else '')+(' -M '+pkg if pkg else '')
    strip = '|'.join(flag for flag, value in (('-m', shm), ('-M', pkg)) if value)
    wrapper = ('#!/bin/bash\nset -euo pipefail\nargs=()\n'
               'while (( $# )); do\n  case "$1" in\n    '+strip+') shift; (( $# )); shift ;;\n'
               '    *) args+=("$1"); shift ;;\n  esac\ndone\n'
               'exec "$NETLABS_KAMAILIO_BIN" "${args[@]}"'+options+'\n')
    script = ('set -euo pipefail\nexport NETLABS_KAMAILIO_BIN=$(command -v kamailio)\n'
              'mkdir -p /run/netlabs-kamailio\ncat > /run/netlabs-kamailio/kamailio <<\'NETLABS_WRAPPER\'\n'
              +wrapper+'NETLABS_WRAPPER\nchmod 700 /run/netlabs-kamailio/kamailio\n'
              'export PATH=/run/netlabs-kamailio:$PATH\n')
    if component == 'pcscf':
        script += 'cp -rL /mnt/pcscf-cm/. /mnt/pcscf/\n'
    return ['bash', '-ec', script+'exec /kamailio_init.sh\n']


def resource_budget(workload, container, init=False):
    cpu, memory, cap_cpu, cap_memory = ('25m', '32Mi', '500m', '256Mi') if init else ('50m', '64Mi', '500m', '256Mi')
    if not init:
        if 'mongodb' in workload:
            cpu, memory, cap_cpu, cap_memory = '200m', '384Mi', '1500m', '1Gi'
        elif workload == 'open5gs-amf':
            # 13 Nov 2026 Prometheus: AMF is usually 20-60 MiB but one instance peaked at 1530 MiB;
            # a 256Mi cap would OOM-kill the AMF (whole-core outage) instead of riding out the spike.
            cpu, memory, cap_cpu, cap_memory = '50m', '128Mi', '1', '2Gi'
        elif container == 'mysql':
            cpu, memory, cap_cpu, cap_memory = '100m', '256Mi', '1', '768Mi'
        elif container == 'pyhss':
            cpu, memory, cap_cpu, cap_memory = '100m', '192Mi', '750m', '512Mi'
        elif container in ('pcscf', 'icscf', 'scscf'):
            cpu, memory, cap_cpu, cap_memory = '100m', '192Mi', '750m', '512Mi'
            if container == 'pcscf' and os.environ.get('IMS_MEMORY_PROFILE', 'default') != 'lean':
                memory, cap_memory = '1Gi', '12Gi'
        elif container in ('upf', 'rtpengine') or workload == 'open5gs-upf':
            cpu, memory, cap_cpu, cap_memory = '100m', '96Mi', '1', '384Mi'
        elif container == 'prometheus-light':
            cpu, memory, cap_cpu, cap_memory = '100m', '96Mi', '500m', '384Mi'
    return {'requests': {'cpu': cpu, 'memory': memory}, 'limits': {'cpu': cap_cpu, 'memory': cap_memory}}


def container_updates(name, container, init, selected):
    changes = {}
    if selected == 'critical':
        changes['resources'] = resource_budget(name, container, init)
        if init and container == 'deps' and name in ('netlabs-smsc', 'netlabs5g-ops'):
            # Fail closed on a cold cache: recovery must not depend on pip/Internet.
            changes['command'] = ['sh', '-ec', 'test -f /deps/.pymongo-4.10.1 || { echo "prewarm dependency PVC before migration" >&2; exit 1; }']
    if container in ('pcscf', 'icscf', 'scscf'):
        command = kamailio_command(container)
        if command:
            changes['command'] = command
        changes['readinessProbe'] = {'tcpSocket': {'port': {'pcscf': 5060, 'icscf': 4060, 'scscf': 6060}[container]}, 'periodSeconds': 5}
    if name in ('ims-mysql', 'ims-dns', 'ims-pyhss') and not init:
        changes['readinessProbe'] = {'tcpSocket': {'port': {'ims-mysql': 3306, 'ims-dns': 53, 'ims-pyhss': 3875}[name]}, 'periodSeconds': 5}
    if name == 'netlabs5g-hub-exporter':
        changes['env'] = [{'name': key, 'value': value} for key, value in (
            ('WG_IF', 'wg0'), ('PORT', '9586'), ('REGISTRY', '/sites/registry.json'),
            ('CAPACITY_BIND', '10.200.0.1'), ('HUB_LOCATION', 'cloud'), ('NETLABS5G_OPS', 'http://10.201.0.245'),
            ('PROBE_CORE_LAN', 'core1=10.202.0.1,site-b=10.202.0.2,control-plane=10.202.0.3'))]
    return changes


def service_fields(name, spec):
    if spec.get('type') == 'LoadBalancer':
        spec['externalTrafficPolicy'] = 'Cluster'
    return spec


def distributed_placement(name, selected):
    result = pod_placement('distributed', selected)
    if name == 'netlabs5g-path-prober':
        result['affinity']['podAffinity'] = {'requiredDuringSchedulingIgnoredDuringExecution': [{
            'labelSelector': {'matchLabels': {'app.kubernetes.io/name': 'upf'}}, 'namespaces': ['open5gs'],
            'topologyKey': 'kubernetes.io/hostname'}]}
    return result


def distributed_object(value):
    """Also accept kubectl JSON Lists, for placement changes to live workloads.

    This avoids re-rendering Helm ConfigMaps and undoing live core tuning during
    migration, and needs no YAML dependency on the administrative host.
    """
    kind = value.get('kind')
    if kind == 'List':
        value['items'] = [distributed_object(item) for item in value['items']]
        return value
    meta = value.get('metadata', {})
    name, namespace = meta.get('name', ''), meta.get('namespace', '')
    if kind == 'Service':
        service_fields(name, value['spec'])
    if kind == 'PersistentVolumeClaim':
        value['spec']['storageClassName'] = 'netlabs-replicated' if namespace == 'open5gs' or name in REPLICATED_CLAIMS else 'local-path'
    if kind in ('Deployment', 'StatefulSet', 'DaemonSet', 'Job', 'CronJob', 'Pod') and name != 'node-exporter':
        selected = workload_class(namespace, name)
        spec = value['spec']
        if kind == 'Pod':
            pod = spec
        elif kind == 'CronJob':
            pod = spec['jobTemplate']['spec']['template']['spec']
        else:
            pod = spec['template']['spec']
        pod.pop('nodeSelector', None); pod.pop('nodeName', None)
        pod.update(distributed_placement(name, selected))
        if selected == 'critical':
            pod['terminationGracePeriodSeconds'] = 20
            if kind in ('Deployment', 'StatefulSet'):
                spec['replicas'] = 1
                if kind == 'Deployment':
                    spec['strategy'] = {'type': 'Recreate'}
        for field in ('containers', 'initContainers'):
            for container in pod.get(field, []):
                container.update(container_updates(name, container['name'], field == 'initContainers', selected))
        if kind == 'StatefulSet' and namespace == 'open5gs':
            for claim in spec.get('volumeClaimTemplates', []):
                claim['spec']['storageClassName'] = 'netlabs-replicated'
    return value


def distributed_pod(pod, indent, name, selected):
    pod = re.sub(r'^ +# placement:(?:start|end)\n', '', pod, flags=re.M)
    updates = {'nodeSelector': None, 'nodeName': None, **distributed_placement(name, selected)}
    if selected == 'critical':
        updates['terminationGracePeriodSeconds'] = 20
    pod = set_fields(pod, indent, updates)
    for field in ('containers', 'initContainers'):
        span = field_span(pod, field, indent)
        if not span:
            continue
        block = pod[span[0]:span[1]]
        # Helm's toYaml emits mapping keys alphabetically, so initContainers may
        # start with `- command:` and put name several lines later.
        matches = list(re.finditer(r'^( *)- [^\n]+', block, re.M))
        if not matches:
            if re.search(r'^ *'+field+r':\s*(?:\[\]|null)?\s*$', block):
                continue
            raise ValueError('unsupported '+field+' layout in '+name)
        list_indent = min(len(m[1]) for m in matches)
        matches = [m for m in matches if len(m[1]) == list_indent]
        for i in reversed(range(len(matches))):
            match = matches[i]
            end = matches[i+1].start() if i+1 < len(matches) else len(block)
            item = block[match.start():end]
            identity = re.search(r'^(?:'+' '*list_indent+r'- |'+' '*(list_indent+2)+r')name: *["\']?([\w.-]+)["\']?\s*(?:#.*)?$', item, re.M)
            if not identity:
                raise ValueError('unsupported container identity in '+name)
            container = identity[1]
            changes = container_updates(name, container, field == 'initContainers', selected)
            item = set_fields(item, list_indent+2, changes)
            block = block[:match.start()]+item+block[end:]
        pod = pod[:span[0]]+block+pod[span[1]:]
    return pod


def render_distributed(source):
    output = []
    for doc in re.split(r'(?m)^---[^\S\n]*(?:\n|$)', source):
        if doc.lstrip().startswith('{'):
            output.append(json.dumps(distributed_object(json.loads(doc))).replace('10.10.0.24', '10.201.0.24')+'\n')
            continue
        match = re.search(r'^kind: *(\w+)', doc, re.M)
        if not match:
            output.append(doc)
            continue
        kind, name, namespace = match[1], metadata_field(doc, 'name'), metadata_field(doc, 'namespace')
        if kind == 'PersistentVolumeClaim':
            span = field_span(doc, 'spec', 0)
            replicated = namespace == 'open5gs' or name in REPLICATED_CLAIMS
            block = set_fields(doc[span[0]:span[1]], 2, {'storageClassName': 'netlabs-replicated' if replicated else 'local-path'})
            doc = doc[:span[0]]+block+doc[span[1]:]
        if kind == 'Service' and re.search(r'^  type: LoadBalancer\s*$', doc, re.M):
            doc = set_fields(doc, 2, {'externalTrafficPolicy': 'Cluster'})
        if kind in ('Deployment', 'StatefulSet', 'DaemonSet', 'Job', 'CronJob', 'Pod'):
            # Node exporter is the sole all-node observer, including the voter.
            if name == 'node-exporter':
                output.append(doc)
                continue
            selected = workload_class(namespace, name)
            path = {'Pod': [0], 'CronJob': [0, 4, 8]}.get(kind, [0, 4])
            # Locate nested spec blocks by indentation, not by strings in configs.
            start, end = 0, len(doc)
            for depth in path:
                span = field_span(doc[start:end], 'spec', depth)
                if not span:
                    raise ValueError('unsupported pod spec layout: '+name)
                start, end = start+span[0], start+span[1]
            header_end = doc.index('\n', start)+1
            pod = distributed_pod(doc[header_end:end], path[-1]+2, name, selected)
            doc = doc[:header_end]+pod+doc[end:]
            if selected == 'critical' and kind in ('Deployment', 'StatefulSet'):
                span = field_span(doc, 'spec', 0)
                changes = {'replicas': 1}
                if kind == 'Deployment':
                    changes['strategy'] = {'type': 'Recreate'}
                spec = set_fields(doc[span[0]:span[1]], 2, changes)
                doc = doc[:span[0]]+spec+doc[span[1]:]
            if kind == 'StatefulSet' and namespace == 'open5gs':
                # MongoDB chart variants may use a volumeClaimTemplate rather than
                # a standalone PVC; keep the template/claim names unchanged.
                span = field_span(doc, 'volumeClaimTemplates', 2)
                if span:
                    block = re.sub(r'(?m)^        storageClassName:.*\n', '', doc[span[0]:span[1]])
                    block = re.sub(r'(?m)^(      spec:\s*\n)', r'\1        storageClassName: netlabs-replicated\n', block)
                    doc = doc[:span[0]]+block+doc[span[1]:]
        # Routed services belong to the campus cluster even on the voter. Keep
        # host addresses (notably 10.10.0.11 and wg0) intact for the cloud hub.
        doc = doc.replace('10.10.0.24', '10.201.0.24')
        if name == 'prometheus-config' and kind == 'ConfigMap':
            doc = doc.replace('rule_files: [/etc/prometheus/rules/*.yml]',
                              'rule_files: [/etc/prometheus/rules/recording.yml]')
        if name == 'prometheus' and kind == 'Service':
            doc = doc.replace('metadata: {name: prometheus, namespace: monitoring}',
                              'metadata: {name: prometheus, namespace: monitoring, annotations: {metallb.universe.tf/loadBalancerIPs: 10.201.0.249}}')
            doc = set_fields(doc, 2, {'type': 'LoadBalancer', 'externalTrafficPolicy': 'Cluster'})
        output.append(doc)
    return '---\n'.join(output)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('manifest', type=Path, nargs='?')
    ap.add_argument('--job-json', action='store_true')
    ap.add_argument('--placement', default=os.environ.get('PLACEMENT', 'cloud'), choices=['cloud', 'remote', 'campus', 'distributed'])
    ap.add_argument('--class', dest='workload_class', choices=CLASSES, default='primary-only', help='JSON build job class')
    o = ap.parse_args()
    if o.job_json:
        print(json.dumps(place_job(json.load(sys.stdin), o.placement, o.workload_class)))
    elif str(o.manifest) == '-':
        print(render(sys.stdin.read(), o.placement), end='')
    elif o.manifest:
        print(render(o.manifest.read_text(), o.placement), end='')
    else:
        ap.error('manifest or --job-json required')


if __name__ == '__main__':
    main()

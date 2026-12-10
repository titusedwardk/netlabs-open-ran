#!/usr/bin/env python3
"""Constrain gNB and Kubernetes to disjoint CPUs on cgroup-v2/systemd hosts."""
import argparse
import json
from pathlib import Path
import re
from common import root, run, wait, write
from convert import set_field


def cpus(value):
    if not re.fullmatch(r'\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*', value):
        raise ValueError('CPU set must be comma-separated CPUs/ranges')
    result = set()
    for part in value.split(','):
        bounds = [int(s) for s in part.split('-')]
        lo, hi = bounds[0], bounds[-1]
        if hi < lo or hi > 4095:
            raise ValueError('invalid CPU range')
        chunk = set(range(lo, hi + 1))
        if result & chunk:
            raise ValueError('duplicate CPU')
        result |= chunk
    return result


def validate(cfg, online):
    gnb, cluster = cpus(cfg['gnb_cpus']), cpus(cfg['cluster_cpus'])
    if gnb & cluster or gnb | cluster != online:
        raise ValueError('gNB/cluster CPUs must partition all online CPUs without overlap')
    for key in ('system_reserved', 'kube_reserved', 'eviction_hard'):
        if not isinstance(cfg[key], dict) or not cfg[key]:
            raise ValueError('reservation/eviction maps must be nonempty')
        for name, val in cfg[key].items():
            if not re.fullmatch(r'[a-zA-Z0-9.\-]+', name) or not re.fullmatch(r'[0-9]+(?:m|Mi|Gi|%)?', val):
                raise ValueError('invalid kubelet resource quantity')
    if type(cfg['max_pods']) is not int or not 10 <= cfg['max_pods'] <= 110:
        raise ValueError('max_pods outside 10..110')
    reserved = 0
    for name in ('system_reserved', 'kube_reserved'):
        value = cfg[name].get('cpu', '0')
        if not re.fullmatch(r'\d+m?', value):
            raise ValueError('CPU reservations must be integer cores or millicores')
        reserved += int(value[:-1]) if value.endswith('m') else 1000 * int(value)
    if not len(gnb) * 1000 <= reserved < len(online) * 1000:
        raise ValueError('CPU reservations must account for all gNB threads and leave pod capacity')


def unit(cpu_set):
    # systemd affinity uses spaces, AllowedCPUs accepts the same range list.
    return '[Service]\nCPUAffinity=\nCPUAffinity=' + cpu_set.replace(',', ' ') + '\nAllowedCPUs=\nAllowedCPUs=' + cpu_set.replace(',', ' ') + '\n'


def kubelet_config(text, cfg):
    for key, value in [('systemReserved', cfg['system_reserved']), ('kubeReserved', cfg['kube_reserved']),
                       ('evictionHard', cfg['eviction_hard']), ('maxPods', cfg['max_pods']),
                       ('cpuManagerPolicy', 'none'), ('reservedSystemCPUs', '')]:
        text = set_field(text, [key], value)
    return text


def verify(cfg):
    path = Path('/var/lib/kubelet/config.yaml')
    if kubelet_config(path.read_text(), cfg) != path.read_text():
        raise RuntimeError('local kubelet reservations/eviction/maxPods differ from CPU configuration')
    for name, expected in (('netlabs5g-gnb.service', cfg['gnb_cpus']), ('kubelet.service', cfg['cluster_cpus']),
                           ('containerd.service', cfg['cluster_cpus']), ('kubepods.slice', cfg['cluster_cpus'])):
        control = run(['systemctl', 'show', name, '--property=ControlGroup', '--value']).strip()
        if not control.startswith('/') or '..' in control:
            raise RuntimeError('missing cgroup: ' + name)
        effective = Path('/sys/fs/cgroup' + control, 'cpuset.cpus.effective').read_text().strip()
        if cpus(effective) != cpus(expected):
            raise RuntimeError('effective cgroup CPU set mismatch: ' + name)
        if name.endswith('.service'):
            pid = int(run(['systemctl', 'show', name, '--property=MainPID', '--value']).strip())
            status = Path('/proc', str(pid), 'status').read_text()
            actual = re.search(r'^Cpus_allowed_list:\s*(.*)$', status, re.M)
            if pid <= 0 or not actual or not cpus(actual[1]).issubset(cpus(expected)):
                raise RuntimeError('running process affinity mismatch: ' + name)
    print('PASS effective CPU cgroups and service process affinities')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', default='/etc/netlabs5g/gnb-cpu.json')
    p.add_argument('--apply', action='store_true')
    p.add_argument('--check', action='store_true')
    a = p.parse_args()
    if a.check and a.apply:
        p.error('--check and --apply are exclusive')
    cfg = json.loads(Path(a.config).read_text())
    # Preview validates syntax against its declared partition; --apply validates host CPUs too.
    validate(cfg, cpus(cfg['gnb_cpus']) | cpus(cfg['cluster_cpus']))
    print('Plan: gNB CPUs=' + cfg['gnb_cpus'] + '; kubelet/containerd/kubepods CPUs=' + cfg['cluster_cpus'] +
          '; kubelet reserves 3Gi by default plus 750Mi eviction headroom; maxPods=' + str(cfg['max_pods']))
    if not a.apply and not a.check:
        print('Preview only; apply restarts kubelet, containerd and gNB during maintenance.'); return
    root()
    validate(cfg, cpus(Path('/sys/devices/system/cpu/online').read_text().strip()))
    if not Path('/sys/fs/cgroup/cgroup.controllers').exists():
        raise RuntimeError('requires cgroup v2')
    memory = re.search(r'^MemTotal:\s+(\d+) kB$', Path('/proc/meminfo').read_text(), re.M)
    if not memory or int(memory[1]) < 14 * 1024 * 1024:
        raise RuntimeError('requires the 16 GB RAM upgrade (at least 14 GiB visible to the OS)')
    if a.check:
        verify(cfg); return
    path = Path('/var/lib/kubelet/config.yaml')
    if re.search(r'^cpuManagerPolicy:\s*[\"\']?static', path.read_text(), re.M):
        raise RuntimeError('static CPU-manager policy/checkpoint requires an explicit migration first')
    text = kubelet_config(path.read_text(), cfg)
    backup = Path('/var/lib/netlabs5g/gnb-cpu-kubelet.before.yaml')
    if not backup.exists():
        write(backup, path.read_text())
    for name, value in (('netlabs5g-gnb.service', cfg['gnb_cpus']), ('kubelet.service', cfg['cluster_cpus']),
                        ('containerd.service', cfg['cluster_cpus'])):
        write('/etc/systemd/system/' + name + '.d/40-netlabs5g-cpus.conf', unit(value), 0o644)
    write('/etc/systemd/system/kubepods.slice.d/40-netlabs5g-cpus.conf',
          '[Slice]\nAllowedCPUs=' + cfg['cluster_cpus'].replace(',', ' ') + '\n', 0o644)
    write(path, text)
    run(['systemctl', 'daemon-reload'])
    # Existing pod cgroups inherit the restriction immediately, without recreating pods.
    run(['systemctl', 'set-property', '--runtime', 'kubepods.slice', 'AllowedCPUs=' + cfg['cluster_cpus'].replace(',', ' ')])
    run(['systemctl', 'restart', 'containerd', 'kubelet', 'netlabs5g-gnb'])
    # Services have no cgroup for a moment while restarting (13 Nov 2026: 'missing cgroup: kubelet.service').
    wait('services restarted with their CPU partitions', lambda: verify(cfg), timeout=180)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, ValueError, OSError) as e:
        raise SystemExit(str(e)) from None

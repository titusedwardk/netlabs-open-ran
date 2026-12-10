#!/usr/bin/env python3
"""Dedicated loopback HAProxy; never change the distro HAProxy service/config."""
import argparse
from pathlib import Path
import re
import socket
from common import ENDPOINT, load, member_for, mesh_ready, root, run, wait, write

UNIT = '''[Unit]
Description=netLabs local Kubernetes API load balancer
Wants=network-online.target
After=network-online.target
Before=kubelet.service
[Service]
Type=notify
ExecStartPre=/usr/sbin/haproxy -c -f /etc/netlabs5g/api-lb.cfg
ExecStart=/usr/sbin/haproxy -Ws -f /etc/netlabs5g/api-lb.cfg -p /run/netlabs5g-api-lb.pid
ExecReload=/bin/kill -USR2 $MAINPID
Restart=always
RestartSec=2
NoNewPrivileges=true
ProtectHome=true
ProtectSystem=strict
ReadWritePaths=/run
[Install]
WantedBy=multi-user.target
'''


CA_CANDIDATES = ('/etc/kubernetes/pki/ca.crt', '/etc/netlabs5g/cluster-ca.crt')


def backend_tls(cfg):
    """Health checks must verify THIS cluster's CA: a foreign API answering /readyz (13 Nov 2026: the old
    cloud cluster on the voter's mesh IP) must never be marked healthy. Pre-join nodes use a copied public CA."""
    ca = cfg.get('ca_file') or next((c for c in CA_CANDIDATES if Path(c).is_file()), None)
    return f'check-ssl verify required ca-file {ca}' if ca else 'check-ssl verify none'


def render(cfg):
    return '''global
  maxconn 512
defaults
  mode tcp
  timeout connect 3s
  timeout client 1h
  timeout server 1h
listen kube_api
  bind 127.0.0.1:7443
  balance roundrobin
  option httpchk GET /readyz
  http-check expect status 200
''' + ''.join(f"  server {m['name']} {m['ip']}:6443 check {backend_tls(cfg)} inter 2s fall 3 rise 2\n"
              for m in cfg['members'] if m.get('lb', True))


def hosts(text, install):
    name = ENDPOINT.split(':')[0]
    lines = []
    for line in text.splitlines():
        if line.endswith('# netlabs5g-api-lb'):
            continue
        body, sep, comment = line.partition('#')
        fields = body.split()
        if name in fields[1:]:
            fields = [fields[0]] + [s for s in fields[1:] if s != name]
            if len(fields) == 1:
                continue
            line = '\t'.join(fields) + (f' #{comment}' if sep else '')
        lines.append(line)
    if install:
        lines.append(f'127.0.0.1 {name} # netlabs5g-api-lb')
    return '\n'.join(lines) + '\n'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', default='/etc/netlabs5g/ha.json')
    p.add_argument('--node', default=socket.gethostname())
    p.add_argument('--apply', action='store_true')
    p.add_argument('--uninstall', action='store_true')
    p.add_argument('--check', action='store_true')
    a = p.parse_args()
    if a.check and (a.apply or a.uninstall):
        p.error('--check cannot be combined with apply/uninstall')
    cfg = load(a.config); m = member_for(cfg, a.node)
    if a.check:
        root(); mesh_ready(cfg, m); print('PASS mesh and loopback LB'); return
    print('REMOVE dedicated API LB and managed hosts alias' if a.uninstall else render(cfg), end='\n')
    if not a.apply:
        print('Preview only; use --apply. HAProxy must already be installed at the exact configured distro version.')
        return
    root()
    if a.uninstall:
        if Path('/etc/systemd/system/netlabs5g-api-lb.service').exists():
            run(['systemctl', 'disable', '--now', 'netlabs5g-api-lb.service'])
        for path in ('/etc/systemd/system/netlabs5g-api-lb.service', '/etc/netlabs5g/api-lb.cfg'):
            Path(path).unlink(missing_ok=True)
        write('/etc/hosts', hosts(Path('/etc/hosts').read_text(), False), 0o644)
        Path('/etc/cloud/cloud.cfg.d/99-netlabs5g-api-hosts.cfg').unlink(missing_ok=True)
        run(['systemctl', 'daemon-reload']); return
    version = cfg['haproxy_version']
    if not re.fullmatch(r'[0-9][a-zA-Z0-9.+:~_-]*', version):
        raise ValueError('set haproxy_version to an exact distro package version')
    if run(['dpkg-query', '-W', '-f=${Version}', 'haproxy']).strip() != version:
        raise RuntimeError('installed HAProxy differs from the configured version; install the reviewed distro version first')
    mesh_ready(cfg, m, lb=False)
    # Validate before replacing a working config or hosts file.
    stage = Path('/etc/netlabs5g/api-lb.candidate')
    try:
        write(stage, render(cfg))
        run(['/usr/sbin/haproxy', '-c', '-f', str(stage)])
        write('/etc/netlabs5g/api-lb.cfg', render(cfg))
    finally:
        stage.unlink(missing_ok=True)
    write('/etc/hosts', hosts(Path('/etc/hosts').read_text(), True), 0o644)
    cloud = Path('/etc/cloud/cloud.cfg.d')
    if cloud.is_dir():
        write(cloud/'99-netlabs5g-api-hosts.cfg', 'manage_etc_hosts: false\n', 0o644)
    write('/etc/systemd/system/netlabs5g-api-lb.service', UNIT, 0o644)
    run(['apt-mark', 'hold', 'haproxy'])
    run(['systemctl', 'daemon-reload'])
    run(['systemctl', 'enable', '--now', 'netlabs5g-api-lb.service'])
    run(['systemctl', 'restart', 'netlabs5g-api-lb.service'])
    wait('mesh and local LB with Ready API backend', lambda: mesh_ready(cfg, m), timeout=60)
    print('PASS dedicated LB installed; backend API health is gated by conversion/join')


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, ValueError, OSError) as e:
        raise SystemExit(str(e)) from None

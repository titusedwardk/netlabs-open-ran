#!/usr/bin/env python3
"""Local cloud-VM retirement helper. Default is an offline preview; never joins or reads credentials.

The host relay removes the Kubernetes/mesh bootstrap cycle. Keep it as a host unit
through and after reset. Public site and exporter become campus pods after join.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
CLOUD_NAME = 'control-plane'
SERVICE = 'netlabs5g-tcp-relay'
MESH_SERVICE = 'netlabs-mesh-relay.service'  # Owned/installed by ha-mesh, never duplicated here.
HOSTNAME = Path('/etc/hostname')
RELAY_DIR = Path('/usr/local/lib/netlabs5g-relay')
UNITS = Path('/etc/systemd/system')


def relay_unit(port, udp):
    return f'''[Unit]
Description=netLabs5G host TCP relay ({port} to local WireGuard {udp})
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
DynamicUser=yes
ExecStart=/usr/bin/python3 -B /usr/local/lib/netlabs5g-relay/udp_over_tcp.py hub --listen 127.0.0.1:{port} --udp 127.0.0.1:{udp}
Restart=always
RestartSec=2
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX

[Install]
WantedBy=multi-user.target
'''


def require_old_cluster(nodes):
    names = {n['metadata']['name']: n for n in nodes['items']}
    node = names.get(CLOUD_NAME, {})
    ips = node.get('status', {}).get('addresses', [])
    if 'core1' in names or node.get('metadata', {}).get('labels', {}).get('netlabs5g.io/role'):
        raise ValueError('refusing: this node/context already belongs to the distributed cluster')
    if not any(a['type'] == 'InternalIP' and a['address'] == '10.10.0.11' for a in ips):
        raise ValueError('refusing: not the old cloud cluster')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action', choices=['bridge', 'reset', 'rollback'], nargs='?', default='bridge')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--old-context', default='kubernetes-admin@kubernetes')
    ap.add_argument('--archive-dir', type=Path, help='operator-verified encrypted backup location (not read)')
    args = ap.parse_args()
    if not args.apply:
        print('PREVIEW '+args.action+': cloud VM only; verify old context and host identity. No commands executed.')
        if args.action == 'bridge':
            print('Require ha-mesh netlabs-mesh-relay.service (51832 -> UDP 51830); stop old site relay pod; install host site relay 127.0.0.1:51822 -> UDP 51820. Test every TCP peer before reset.')
        elif args.action == 'reset':
            print('Require encrypted backup/archive and typed RESET control-plane; stop old public/exporter pods; kubeadm reset -f. Host relays and WireGuard remain. Join is delegated to ha-controlplane.')
        else:
            print('Before reset only: disable host site relay, preserve ha-mesh relay, restore old relay/public/exporter replica=1. After reset restore requires an approved full cluster recovery.')
        return
    if os.geteuid() != 0:
        ap.error('--apply requires root on the cloud VM')
    if HOSTNAME.read_text().strip() != CLOUD_NAME:
        ap.error('must run locally on control-plane')
    k = ['kubectl', '--context', args.old_context, '--request-timeout=15s']
    require_old_cluster(json.loads(subprocess.check_output(k+['get', 'nodes', '-o', 'json'], text=True)))
    print('APPLY '+args.action+': verified old cloud context on control-plane. See 05-retire-cloud-cluster.md for acceptance and rollback gates.')
    def run(command):
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    def scale(namespace, name, count):
        run(k+['-n', namespace, 'scale', 'deployment/'+name, '--replicas='+str(count)])
    site_unit = SERVICE+'.service'
    if args.action == 'bridge':
        # mesh-setup.sh control-plane --apply owns the bootstrap listener and its
        # code. It must already be active; writing a second 51832 unit breaks HA.
        run(['systemctl', 'is-active', '--quiet', MESH_SERVICE])
        target = RELAY_DIR
        target.mkdir(mode=0o755, parents=True, exist_ok=True)
        code = (ROOT/'ran/site/udp_over_tcp.py').read_bytes()
        changed = not (target/'udp_over_tcp.py').exists() or (target/'udp_over_tcp.py').read_bytes() != code
        shutil.copyfile(ROOT/'ran/site/udp_over_tcp.py', target/'udp_over_tcp.py')
        (target/'udp_over_tcp.py').chmod(0o644)
        unit_path = UNITS/site_unit
        content = relay_unit(51822, 51820)
        changed |= not unit_path.exists() or unit_path.read_text() != content
        # Restart after updates as enable --now does not reload a running unit.
        unit_path.write_text(content)
        scale('tunnel', 'udp-over-tcp', 0)
        deadline = time.monotonic()+90
        while json.loads(subprocess.check_output(k+['-n', 'tunnel', 'get', 'pods', '-l', 'app=udp-over-tcp', '-o', 'json'], text=True))['items']:
            if time.monotonic() > deadline:
                raise ValueError('old relay pods did not stop')
            time.sleep(1)
        run(['systemctl', 'daemon-reload'])
        run(['systemctl', 'enable', '--now', site_unit])
        if changed:
            run(['systemctl', 'restart', site_unit])
        run(['systemctl', 'is-active', '--quiet', site_unit])
        print('Host site relay and existing mesh relay active. Check actual peer handshakes through both relays before reset.')
    elif args.action == 'rollback':
        run(['systemctl', 'disable', '--now', site_unit])
        scale('tunnel', 'udp-over-tcp', 1)
        scale('netlabs5g-public', 'public-site', 1)
        scale('monitoring', 'netlabs5g-hub-exporter', 1)
        print('Old workloads restored; verify rollout and public/TCP checks.')
    else:
        if not args.archive_dir or not args.archive_dir.is_dir():
            ap.error('reset requires --archive-dir pointing to the verified encrypted archive directory')
        if not sys.stdin.isatty() or input('Irreversible reset: type RESET control-plane: ') != 'RESET control-plane':
            ap.error('reset confirmation did not match')
        for unit in (site_unit, MESH_SERVICE):
            run(['systemctl', 'is-active', '--quiet', unit])
        scale('netlabs5g-public', 'public-site', 0)
        scale('monitoring', 'netlabs5g-hub-exporter', 0)
        run(['kubeadm', 'reset', '-f'])
        print('Old cluster reset. Keep host relays/WireGuard active; run ha-controlplane join using its hidden credential prompts. Public site is offline until voter pods start.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, subprocess.CalledProcessError):
        print('retirement preflight/action failed; inspect locally and use the documented pre-reset rollback if applicable', file=sys.stderr)
        sys.exit(1)

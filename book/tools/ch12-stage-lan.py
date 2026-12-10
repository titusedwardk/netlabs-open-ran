#!/usr/bin/env python3
"""Render a private operations tree from public kit files and an approved LAN registry."""
import argparse
import ipaddress
import json
import os
import re
import runpy
import shutil
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]


def edit(path, changes):
    text = path.read_text()
    for old, new in changes:
        if old not in text:
            raise SystemExit(f"{path.name}: expected source line is missing")
        text = text.replace(old, new)
    path.write_text(text)


def edit_pattern(path, pattern, value):
    text, count = re.subn(pattern, lambda _: value, path.read_text())
    if count != 1:
        raise SystemExit(f"{path.name}: expected one match for {pattern}, found {count}")
    path.write_text(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("registry", type=Path)
    parser.add_argument("--longhorn", action="store_true")
    parser.add_argument("--probe", action="store_true")
    args = parser.parse_args()
    dest = args.destination
    if dest.exists():
        sys.exit("choose a new staging directory")
    if os.environ["TRANSPORT"] != "lan":
        sys.exit("this staging tool is for the book LAN profile only")
    keys = ("GRAFANA_IP", "OPS_IP", "LOKI_IP", "RIC_E2_IP", "BACKUP_MIRROR_IP",
            "PROMETHEUS_IP", "CORE_NODE_IP", "RAN_HOST_IP")
    addresses = {key: str(ipaddress.IPv4Address(os.environ[key])) for key in keys}
    node, domain = (os.environ[key] for key in ("CORE_NODE_NAME", "IMS_DOMAIN"))
    if not all(re.fullmatch(r"[a-z0-9.-]+", value) for value in (node, domain)):
        sys.exit("invalid node name or IMS domain")
    registry = json.loads(args.registry.read_text())
    if not registry["sites"]:
        sys.exit("supply the reviewed LAN registry with at least one site")
    site_name = os.environ["SITE"]
    if sum(site["name"] == site_name for site in registry["sites"]) != 1:
        sys.exit("the registry must contain exactly one entry for SITE")
    for site in registry["sites"]:
        if site["name"] == site_name:
            site.setdefault("wg_ip", addresses["RAN_HOST_IP"])
            site.setdefault("pci", int(os.environ["PCI"]))
        ipaddress.IPv4Address(site["wg_ip"])
        if not re.fullmatch(r"[a-z0-9-]+", site["name"]):
            sys.exit("invalid site name in registry")
    dest.mkdir(mode=0o700)
    for folder in ("cloud/monitoring", "cloud/backup", "cloud/k8s-base", "ran/site"):
        shutil.copytree(KIT / folder, dest / folder,
                        ignore=shutil.ignore_patterns("tests", "__pycache__", "*.env", "*.key"))
    (dest / "sites").mkdir()
    (dest / "sites/registry.json").write_text(json.dumps(registry, indent=2) + "\n")
    monitoring = dest / "cloud/monitoring"
    backup = dest / "cloud/backup"
    lan_service = re.compile(r"(?<![\d.])(?:10\.10\.0|192\.168\.\d{1,3})\.(24[4-8])(?![\d.])")
    ip_map = dict(zip(range(244, 249), (addresses[key] for key in keys)))
    for path in [*monitoring.glob("manifests/*.yaml"), monitoring / "deploy.sh",
                 monitoring / "rules/alerts.yml", monitoring / "dashboards/gen_dashboards.py",
                 backup / "backup.yaml", backup / "deploy.sh"]:
        text = path.read_text()
        text = lan_service.sub(lambda match: ip_map[int(match[1])], text)
        path.write_text(text.replace("kubernetes.io/hostname: control-plane",
                                     f"kubernetes.io/hostname: {node}"))
    prometheus = monitoring / "manifests/10-prometheus.yaml"
    edit(prometheus, [
        ('10.200.0.2:9111', addresses["RAN_HOST_IP"] + ':9111'),
        ('metadata: {name: prometheus, namespace: monitoring}\nspec:\n  selector:',
         'metadata: {name: prometheus, namespace: monitoring, annotations: '
         '{metallb.universe.tf/loadBalancerIPs: ' + addresses["PROMETHEUS_IP"] + '}}'
         '\nspec:\n  type: LoadBalancer\n  externalTrafficPolicy: Cluster\n  selector:'),
    ])
    edit_pattern(prometheus, r"labels: \{site: [a-z0-9-]+\}(?=\}\]\n    - job_name: ric)",
                 'labels: {site: ' + site_name + '}')
    edit(monitoring / "manifests/50-hub-exporter.yaml", [
        ('{name: CAPACITY_BIND, value: 10.200.0.1}',
         '{name: CAPACITY_BIND, value: ' + addresses["CORE_NODE_IP"] + '}'),
    ])
    edit(monitoring / "manifests/60-ops.yaml", [
        ('        - {name: REGISTRY,', f'        - {{name: IMS_DOMAIN, value: "{domain}"}}\n'
         '        - {name: REGISTRY,'),
    ])
    edit(backup / "deploy.sh", [
        ("if os.environ.get('PLACEMENT') == 'campus':\n    data['alerts.yml'] = "
         "subprocess.check_output([sys.executable, str(root/'render-alerts.py')], text=True)",
         "data['alerts.yml'] = subprocess.check_output([sys.executable, str(root/'render-alerts.py')], text=True)\n"
         "data['campus_host.yml'] = (root/'campus_host.yml').read_text()"),
    ])
    if args.longhorn or args.probe:
        additions = runpy.run_path(str(KIT / "book/tools/ch12-longhorn-monitoring.py"))
        rules_file = additions["RULE_NAME"]
        rules = monitoring / "rules"
        (rules / rules_file).write_text(additions["rule_pack"](args.longhorn, args.probe))
        prometheus.write_text(additions["add_scrapes"](
            prometheus.read_text(), args.longhorn, args.probe, indentation="    "))
        if args.probe:
            alerts = rules / "alerts.yml"
            alerts.write_text(additions["protect_gnb"](alerts.read_text()))
        # Include the new ConfigMap key in both deployers and in the reload parity check.
        edit(monitoring / "deploy.sh", [
            ('"$HERE/rules/campus_host.yml" | k apply',
             f'"$HERE/rules/campus_host.yml" "$HERE/rules/{rules_file}" | k apply'),
            ('docs[1]["data"]["campus_host.yml"]).encode()',
             f'docs[1]["data"]["campus_host.yml"] + docs[1]["data"]["{rules_file}"]).encode()'),
            ("/etc/prometheus/rules/campus_host.yml' 2>/dev/null",
             f"/etc/prometheus/rules/campus_host.yml /etc/prometheus/rules/{rules_file}' 2>/dev/null"),
        ])
        edit(backup / "deploy.sh", [
            ("data['campus_host.yml'] = (root/'campus_host.yml').read_text()",
             f"data['campus_host.yml'] = (root/'campus_host.yml').read_text()\n"
             f"data['{rules_file}'] = (root/'{rules_file}').read_text()"),
        ])
    dashboards = monitoring / "dashboards/gen_dashboards.py"
    edit_pattern(dashboards, r"(?m)^PUBLIC_SITES = .+$",
                 'PUBLIC_SITES = ' + repr(tuple((site["name"], site["name"]) for site in registry["sites"])))
    edit_pattern(dashboards, r"0x[0-9a-f]+ on [a-z0-9-]+", 'a reserved identity on the test host')
    edit_pattern(dashboards, r'site=\\"[a-z0-9-]+\\"', 'site=\\"' + site_name + '\\"')
    edit(dashboards, [
        ('count({PUBLIC_CELL}) == 3', 'count({PUBLIC_CELL}) == {len(PUBLIC_SITES)}'),
    ])
    # The public dashboard's completeness check scales with the source tuple.
    print("Staged monitoring and backup for", node)


if __name__ == "__main__":
    main()

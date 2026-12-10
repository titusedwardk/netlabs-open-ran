#!/usr/bin/env python3
"""Campus-only monitoring overlay. Source manifests remain unchanged for cloud deployments."""

def manifest(text):
    if 'name: prometheus-config' in text and 'job_name: cloud-node-exporter' not in text:
        text = text.replace('    scrape_configs:\n', '''    scrape_configs:
    - job_name: cloud-node-exporter
      static_configs:
      - targets: ['10.10.0.11:9100']
        labels: {node: control-plane, location: cloud}
    - job_name: cloud-hub
      static_configs: [{targets: ['10.200.0.1:9586'], labels: {location: cloud}}]
''', 1)
        # Kubernetes DNAT handles this IP on tunnel ingress; do not expose it on eno1.
        marker = 'metadata: {name: prometheus, namespace: monitoring}\nspec:\n  selector:'
        text = text.replace(marker, 'metadata: {name: prometheus, namespace: monitoring, annotations: {metallb.universe.tf/loadBalancerIPs: 10.201.0.249}}\nspec:\n  type: LoadBalancer\n  externalTrafficPolicy: Cluster\n  selector:')
    if 'name: netlabs5g-hub-exporter, namespace:' in text:
        text = text.replace('{name: WG_IF, value: wg0}', '{name: WG_IF, value: netlabs5g}\n        - {name: HUB_LOCATION, value: campus}\n        - {name: NETLABS5G_OPS, value: "http://10.201.0.245"}\n        - {name: PROBE_CORE_LAN, value: "core1=10.10.0.11"}')
        text = text.replace('{name: CAPACITY_BIND, value: 10.200.0.1}', '{name: CAPACITY_BIND, value: 10.200.0.100}')
    if 'alertmanager.yml: |' in text and 'receiver: infrastructure-only' not in text:
        text = text.replace('      receiver: ops-sms\n', '''      receiver: ops-sms
      routes:
      - matchers: ['alertname=~"CampusCloudLinkDown|CloudBackupUnavailable"']
        receiver: infrastructure-only
''', 1)
        text = text.replace('    receivers:\n', '    receivers:\n    - name: infrastructure-only\n', 1)
    return text


def alerts(text):
    return text + '''
- name: netlabs5g-campus-backup
  rules:
  - alert: CampusCloudLinkDown
    expr: |
      netlabs5g_hub_link_last_handshake_timestamp_seconds{peer="cloud"} == 0
      or (time() - netlabs5g_hub_link_last_handshake_timestamp_seconds{peer="cloud"} > 180)
    for: 3m
    labels: {severity: warning, dependency: backup}
    annotations:
      summary: "Campus/cloud hub link down; campus core and directly connected campus sites remain online"
  - alert: CloudBackupUnavailable
    expr: up{job=~"cloud-node-exporter|cloud-hub"} == 0
    for: 5m
    labels: {severity: warning, dependency: backup}
    annotations:
      summary: "Cloud backup/front door unreachable from campus; campus service availability is measured separately"
'''

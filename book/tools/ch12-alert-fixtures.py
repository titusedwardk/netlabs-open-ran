#!/usr/bin/env python3
"""Write standalone promtool fixtures. No listeners, cluster calls or notifications."""
import json
import re
import runpy
import subprocess
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
RULES = KIT / "cloud/monitoring/rules"
LIGHT = KIT / "cloud/monitoring/distributed/light.yaml"

# Each case is isolated. Values advance at one-minute intervals.
SITE = 'site="site-a"'
NODE = 'node="core2"'
IMS = 'namespace="ims",cronjob="netlabs5g-backup"'
GNB = (f'netlabs5g_gnb_up{{{SITE}}}', '1')
CASES = {
    "StationBuildMismatch": [GNB, (f'netlabs5g_build_info{{{SITE},release="fixture-old"}}', '1')],
    "SiteUnreachable": [(f'netlabs5g_backhaul_up{{{SITE},kind="site"}}', '0')],
    "CellOffAir": [(GNB[0], '0'), (f'netlabs5g_backhaul_up{{{SITE},kind="site"}}', '1')],
    "CellNotAtAMF": [GNB, (f'netlabs5g_gnb_ng_setup{{{SITE}}}', '0')],
    "SchedulerStalled": [GNB, (f'netlabs5g_gnb_scheduler_alive{{{SITE}}}', '0')],
    "E2NodeDown": [GNB, (f'netlabs5g_e2_node_connected{{{SITE}}}', '0')],
    "GnbRestarted": [(f'netlabs5g_gnb_watchdog_restarts{{{SITE}}}', '0+1')],
    "GnbLogFlood": [(f'netlabs5g_gnb_log_bytes_total{{{SITE}}}', '0+120000000')],
    "SiteRebooted": [(f'netlabs5g_host_boot_time_seconds{{{SITE}}}', '0+1')],
    "SiteDiskLow": [(f'netlabs5g_host_disk_free_bytes{{{SITE},path="/"}}', '4000000000')],
    "SiteCpuThrottled": [GNB, (f'netlabs5g_host_cpu_mhz{{{SITE},stat="avg"}}', '400')],
    "RadioOverruns": [(f'netlabs5g_gnb_rx_overruns_total{{{SITE}}}', '0+60')],
    "SiteLogShippingFailing": [(f'netlabs5g_logship_up{{{SITE}}}', '0')],
    "TunnelOnTcpFallback": [GNB, (f'netlabs5g_tunnel_transport{{{SITE},transport="tcp"}}', '1')],
    "TunnelFallbackNotReady": [GNB, (f'netlabs5g_tunnel_fallback_installed{{{SITE}}}', '1'),
                               (f'netlabs5g_tunnel_fallback_ready{{{SITE}}}', '0')],
    "TunnelFallbackStopped": [GNB, (f'netlabs5g_tunnel_fallback_installed{{{SITE}}}', '1 0')],
    "PathLatencyHigh": [(f'netlabs5g:path_rtt_ms:p95_5m{{{SITE},vantage="site",segment="tunnel"}}', '200')],
    "PathLossHigh": [(f'netlabs5g:path_loss:ratio_5m{{{SITE},vantage="site",segment="tunnel"}}', '0.1')],
    "CoreInternetDown": [('netlabs5g_path_up{vantage="upf",segment="n6"}', '0')],
    "ImsNotAnswering": [('netlabs5g_path_up{vantage="smsc",segment="ims-sip",target="pcscf"}', '0')],
    "RemoteWorkerDown:NotReady": [(f'netlabs5g_compute_registered{{{NODE}}}', '1')],
    "RemoteWorkerDown:WireGuard": [(f'netlabs5g_compute_last_handshake_timestamp_seconds{{{NODE}}}', '1')],
    "RemoteWorkerDown:PeerMissing": [(f'netlabs5g_compute_last_handshake_timestamp_seconds{{{NODE}}}', '0')],
    "CoreNodeCpuOutsideKubernetes": [
        ('node_cpu_seconds_total{job="node-exporter",mode="user",instance="fixture"}', '0+300'),
        ('node_uname_info{job="node-exporter",instance="fixture",nodename="core2"}', '1'),
        (f'container_cpu_usage_seconds_total{{{NODE},container="amf"}}', '0+60'),
    ],
    "CoreFunctionDown": [
        ('kube_deployment_status_replicas_available{namespace="open5gs",deployment="open5gs-amf"}', '0'),
        ('kube_deployment_spec_replicas{namespace="open5gs",deployment="open5gs-amf"}', '1'),
    ],
    "AiFunctionDown": [
        ('kube_deployment_status_replicas_available{namespace="ims",deployment="netlabs-agent"}', '0'),
        ('kube_deployment_spec_replicas{namespace="ims",deployment="netlabs-agent"}', '1'),
    ],
    "CorePodRestarting": [('kube_pod_container_status_restarts_total{namespace="ims",pod="fixture"}', '0+1')],
    "NoGnbAtAmf": [('gnb', '0')],
    "RegistrationFailures": [('fivegs_amffunction_rm_reginitfail', '0+1')],
    "CoreNodeDiskLow": [(f'node_filesystem_avail_bytes{{{NODE},mountpoint="/"}}', '9'),
                        (f'node_filesystem_size_bytes{{{NODE},mountpoint="/"}}', '100')],
    "MonitoringTargetDown": [('up{job="loki"}', '0')],
    "RicRestarting": [('kube_pod_container_status_restarts_total{namespace="ric",container="ric",pod="fixture"}', '0+1')],
    "BackupMissing": [],
    "BackupMirrorStale": [(f'netlabs5g_backup_mirror_enabled_timestamp_seconds{{{SITE}}}', '1')],
    "CampusIpConflict": [('netlabs5g_ip_conflict{ip="10.10.0.11",interface="fixture"}', '1')],
    "CampusUdpEgressDegraded": [('netlabs5g_udp_egress_cloud', '0')],
    "CampusCloudLinkDown": [('netlabs5g_hub_link_last_handshake_timestamp_seconds{peer="cloud"}', '0')],
    "CloudBackupUnavailable": [('up{job="cloud-hub"}', '0')],
    "CriticalTargetDown": [('up{job="open5gs-amf"}', '0')],
    "CriticalStateUnavailable": [('netlabs5g_ops_mongo_up', '0')],
    "CoreNGUnavailable": [('gnb{job="open5gs-amf"}', '0')],
    "CriticalDeploymentUnavailable": [
        ('kube_deployment_status_replicas_available{namespace="open5gs",deployment="open5gs-amf"}', '0')],
    "CriticalStatefulSetUnavailable": [
        ('kube_statefulset_status_replicas_ready{namespace="open5gs",statefulset="open5gs-mongodb"}', '0')],
    "ClusterMemberDown": [(f'kube_node_status_condition{{{NODE},condition="Ready",status="true"}}', '0')],
}


def fixture(case, series, minutes=65, expected=1):
    name, _, reason = case.partition(":")
    selector = f'alertname="{name}",alertstate="firing"'
    if reason:
        selector += f',reason="{reason}"'
    inputs = []
    for metric, values in series:
        if values == "1 0":
            values = f"1 0+0x{minutes - 1}"
        else:
            if "+" not in values:
                values += "+0"
            values += f"x{minutes}"
        inputs.append({"series": metric, "values": values})
    return {
        "name": case, "interval": "1m", "input_series": inputs,
        "promql_expr_test": [{
            "expr": f'count(ALERTS{{{selector}}}) or vector(0)',
            "eval_time": f"{minutes}m",
            "exp_samples": [{"labels": "{}", "value": expected}],
        }],
    }


def probe_count_case(light, healthy):
    alert = "CoreNGUnavailable" if light else "NoGnbAtAmf"
    metric = 'gnb{job="open5gs-amf"}' if light else "gnb"
    baseline = int(healthy)
    # A gNB joins only inside the fenced UTC slots at 15m and 30m.
    # The first slot ends at 1m15s. Recovery is observed outside the third slot.
    values = ([str(baseline)] * 60 + [str(baseline + 1)] * 3
              + [str(baseline)] * 57 + [str(baseline + 1)] * 3
              + [str(baseline)] * 3 + ["1"] * 10)
    expected = 0 if healthy else 1
    times = ["15m30s", "17m", "30m30s"] if light else ["14m", "17m", "30m30s"]
    counts = [expected, expected, expected] if light else [0, expected, expected]
    return {
        "name": alert + (": healthy association" if healthy else ": probe cannot hide outage"),
        "interval": "15s",
        "input_series": [{"series": metric, "values": " ".join(values)}],
        "promql_expr_test": [{
            "expr": f'count(ALERTS{{alertname="{alert}",alertstate="firing"}}) or vector(0)',
            "eval_time": when,
            "exp_samples": [{"labels": "{}", "value": count}],
        } for when, count in zip(times + ["31m30s"], counts + [0])],
    }


def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        sys.exit("usage: ch12-alert-fixtures.py NEW_DIRECTORY\n"
                 "Writes promtool rule files and fixtures for every Chapter 12 alert into NEW_DIRECTORY.")
    dest = Path(sys.argv[1])
    full = subprocess.check_output(
        [sys.executable, str(RULES / "render-alerts.py")],
        env={"PLACEMENT": "campus"}, text=True,
    )
    campus_host = (RULES / "campus_host.yml").read_text()
    light_manifest = LIGHT.read_text().split("  critical.yml: |\n", 1)[1].split("\n---", 1)[0]
    light = "\n".join(line[4:] for line in light_manifest.splitlines()) + "\n"
    overlay = runpy.run_path(str(KIT / "book/tools/ch12-longhorn-monitoring.py"))
    protect_gnb = overlay["protect_gnb"]
    probe_rules = {
        "full": protect_gnb(full, minutes=15),
        "light": overlay["protect_light_targets"](protect_gnb(light, light=True, minutes=15)),
    }
    packs = {"full": {"full": full, "campus-host": campus_host}, "light": {"light": light}}
    rules_name = "ch12-longhorn-rules.yml"
    for filename in (rules_name, "ch12-longhorn-rules_test.yml"):
        if not (KIT / "book/tools" / filename).is_file():
            sys.exit(f"missing Chapter 12 fixture file: {filename}")
    alert_pattern = r"(?m)^\s*- alert: (\w+)"
    source_names = set(re.findall(alert_pattern, full + campus_host + light))
    if source_names != {case.partition(":")[0] for case in CASES}:
        sys.exit("fixture and source alert names differ")
    dest.mkdir(mode=0o700)
    for filename in (rules_name, "ch12-longhorn-rules_test.yml"):
        (dest / filename).write_text((KIT / "book/tools" / filename).read_text())
    for name, files in packs.items():
        names = set(re.findall(alert_pattern, "\n".join(files.values())))
        tests = [fixture(case, values, minutes=3120 if case == "BackupMirrorStale" else 65)
                 for case, values in CASES.items() if case.partition(":")[0] in names]
        if name == "full":
            tests += [
                fixture("BackupMissing", [(f'kube_cronjob_created{{{IMS}}}', '1')], 1620),
                fixture("CellOffAir", CASES["CellOffAir"] + [
                    (f'netlabs5g_site_info{{{SITE},job="hub",mobile="true"}}', '1')], expected=0),
            ]
        light_pack = name == "light"
        tests += [probe_count_case(light_pack, healthy) for healthy in (True, False)]
        if light_pack:
            tests += [fixture("CriticalTargetDown", [
                ('up{job="longhorn"}', "0"), ('up{job="registration-probe"}', "0")], expected=0)]
        files[name] = probe_rules[name]
        filenames = []
        for base, content in files.items():
            filename = f"{base}.rules.yml"
            (dest / filename).write_text(content)
            filenames.append(filename)
        (dest / f"{name}.test.yml").write_text(json.dumps({
            "rule_files": filenames, "evaluation_interval": "15s", "tests": tests,
        }, indent=2) + "\n")
        print(f"{name}: {len(tests)} cases")


if __name__ == "__main__":
    main()

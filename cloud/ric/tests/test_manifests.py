#!/usr/bin/env python3
"""The rendered cloud/ric manifests, the generated ConfigMaps and the scripts: structure and safety properties."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parents[1]


def render():
    d = tempfile.TemporaryDirectory()
    subprocess.run([str(HERE / "deploy.sh"), "--render", d.name], check=True, capture_output=True,
                   env={**os.environ, "PATH": "/usr/bin:/bin"})      # no kubectl, no ssh: --render must not need a cluster
    docs = list(yaml.safe_load_all((Path(d.name) / "ric.yaml").read_text()))
    cms = json.loads((Path(d.name) / "configmaps.json").read_text())
    return d, {(x["kind"], x["metadata"]["name"]): x for x in docs}, cms


class ManifestTests(unittest.TestCase):
    def test_distributed_build_pins_primary_and_preserves_explicit_context_in_runner(self):
        source = (HERE/'deploy.sh').read_text()
        function = re.search(r'(?ms)^distributed_build\(\) \{.*?^\}', source)[0]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); repo = root/'repo'; commands = root/'bin'; commands.mkdir()
            for name in ('ran/ric/cluster/cluster-job.py', 'cloud/k8s-base/placement.py', 'cloud/k8s-base/remote-pvcs.json'):
                target = repo/name; target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(REPO/name, target)
            runner = repo/'ran/ric/cluster/build-in-cluster.sh'
            runner.write_text('#!/bin/bash\nset -euo pipefail\n[[ "$PLACEMENT" = distributed && "$NETLABS5G_HUB" = local ]]\nkubectl version\n')
            runner.chmod(0o700)
            kubectl = commands/'kubectl'; log = root/'calls.jsonl'
            kubectl.write_text('#!'+sys.executable+'\nimport json, os, sys\nargs=sys.argv[1:]\ndata=sys.stdin.read() if "create" in args else ""\nwith open(os.environ["MOCK_LOG"], "a") as f: f.write(json.dumps({"args":args,"stdin":data})+"\\n")\n')
            kubectl.chmod(0o700)
            script = 'set -euo pipefail\nk() { kubectl --context "$NETLABS5G_CONTEXT" "$@"; }\n'+function+'\ndistributed_build\n'
            result = subprocess.run(['bash', '-c', script], capture_output=True, text=True,
                                    env={**os.environ, 'PATH': str(commands)+':'+os.environ['PATH'], 'MOCK_LOG': str(log),
                                         'REPO': str(repo), 'RIC_ID': 'synthetic-build', 'NETLABS5G_CONTEXT': 'campus-explicit'})
            self.assertEqual(result.returncode, 0, result.stderr)
            calls = [json.loads(line) for line in log.read_text().splitlines()]
            self.assertEqual(len(calls), 2)
            self.assertTrue(all(c['args'][:2] == ['--context', 'campus-explicit'] for c in calls))
            self.assertIn('--dry-run=server', calls[0]['args'])
            pod = json.loads(calls[0]['stdin'])['spec']['template']['spec']
            self.assertNotIn('nodeSelector', pod)
            term, = pod['affinity']['nodeAffinity']['requiredDuringSchedulingIgnoredDuringExecution']['nodeSelectorTerms']
            self.assertEqual(term['matchExpressions'][0]['values'], ['primary'])
            self.assertIn('--request-timeout=20s', calls[1]['args'])

    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.docs, cls.cms = render()
        cls.dep = cls.docs[("Deployment", "nearrt-ric")]
        cls.pod = cls.dep["spec"]["template"]["spec"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_kinds_and_namespace(self):
        self.assertEqual(sorted(k for k, _ in self.docs), ["ConfigMap", "Deployment", "Namespace", "NetworkPolicy", "Service", "Service"])
        for (kind, name), doc in self.docs.items():
            if kind != "Namespace":
                self.assertEqual(doc["metadata"]["namespace"], "ric", name)

    def test_placeholders_are_replaced(self):
        text = (Path(self.tmp.name) / "ric.yaml").read_text()
        self.assertNotIn("__", text)
        path = [v for v in self.pod["volumes"] if v["name"] == "build"][0]["hostPath"]
        self.assertRegex(path["path"], r"^/var/lib/netlabs5g-ric/[0-9a-f]{40}-[0-9a-f]{12}$")
        self.assertTrue(path["path"].split("/")[-1].startswith("6a595d8b243601b7148f60b5cb2cec47658e58c5-"))
        self.assertRegex(self.dep["spec"]["template"]["metadata"]["annotations"]["netlabs5g/config-hash"], r"^[0-9a-f]{12}$")

    def test_runs_on_the_control_plane_only(self):
        self.assertEqual(self.pod["nodeSelector"], {"kubernetes.io/hostname": "control-plane"})
        self.assertEqual(self.pod["tolerations"], [{"key": "node-role.kubernetes.io/control-plane", "operator": "Exists", "effect": "NoSchedule"}])
        self.assertEqual(self.dep["spec"]["replicas"], 1)
        self.assertEqual(self.dep["spec"]["strategy"], {"type": "Recreate"})

    def test_pod_is_unprivileged_and_the_build_is_read_only(self):
        self.assertFalse(self.pod.get("hostNetwork"))
        self.assertFalse(self.pod.get("hostPID"))
        self.assertFalse(self.pod["automountServiceAccountToken"])
        self.assertEqual(self.pod["securityContext"]["runAsUser"], 65534)
        for c in self.pod["containers"]:
            self.assertFalse(c.get("securityContext", {}).get("privileged"), c["name"])
            self.assertNotIn(":latest", c["image"])
            self.assertIn(":", c["image"])
            self.assertIn("limits", c["resources"])
            for m in c["volumeMounts"]:
                if m["name"] == "build":
                    self.assertTrue(m["readOnly"], c["name"])

    def test_containers_and_images(self):
        names = {c["name"]: c for c in self.pod["containers"]}
        self.assertEqual(sorted(names), ["exporter", "ric", "xapp-kpm", "xapp-ran"])
        self.assertEqual(names["ric"]["image"], "ubuntu:22.04")                  # same base as the build, glibc 2.35
        self.assertIn("/scripts/xapp-loop.sh", names["xapp-kpm"]["command"])
        self.assertEqual(names["xapp-kpm"]["command"][-1], "kpm")
        self.assertEqual(names["xapp-ran"]["command"][-1], "ran")
        env = {e["name"]: e["value"] for e in names["xapp-kpm"]["env"]}
        self.assertEqual((env["KPM_SST"], env["KPM_SD"]), ("1", "0x000001"))          # the testbed slice
        env = {e["name"]: e["value"] for e in names["xapp-ran"]["env"]}
        self.assertEqual(env["XAPP_SM_INTERVAL"], "10_ms")

    def test_only_the_monitor_xapps_exist(self):
        text = (HERE / "ric.yaml").read_text() + (HERE / "xapp-loop.sh").read_text()
        for name in ("xapp_kpm_moni", "xapp_gtp_mac_rlc_pdcp_moni"):
            self.assertIn(name, text)
        for control in ("slice", "ctrl", "xapp_rc", "tc_ctrl", "control"):
            self.assertNotIn(f"xapp_{control}", text)
        self.assertEqual(set(self.cms_by_name()["ric-scripts"]["data"]), {"ric-run.sh", "xapp-loop.sh"})

    def test_e2_service_matches_the_sites_configuration(self):
        svc = self.docs[("Service", "nearrt-ric-e2")]
        self.assertEqual(svc["spec"]["type"], "LoadBalancer")
        self.assertEqual(svc["metadata"]["annotations"], {"metallb.universe.tf/loadBalancerIPs": "10.10.0.247"})
        self.assertEqual(svc["spec"]["externalTrafficPolicy"], "Cluster")
        self.assertEqual(svc["spec"]["ports"], [{"name": "e2", "port": 36421, "targetPort": 36421, "protocol": "SCTP"}])
        # the address the sites dial (ran/site/gnb-site.conf.tmpl, render-gnb-conf.sh)
        self.assertIn("10.10.0.247", (REPO / "ran/site/render-gnb-conf.sh").read_text())

    def test_e42_is_never_published(self):
        for (kind, name), doc in self.docs.items():
            if kind == "Service":
                self.assertNotIn(36422, [p["port"] for p in doc["spec"]["ports"]])
                self.assertNotIn(36422, [p["targetPort"] for p in doc["spec"]["ports"]])
        for c in self.pod["containers"]:
            self.assertNotIn(36422, [p["containerPort"] for p in c.get("ports", [])])
        self.assertEqual(self.docs[("Service", "nearrt-ric-metrics")]["spec"].get("type", "ClusterIP"), "ClusterIP")

    def test_network_policy(self):
        pol = self.docs[("NetworkPolicy", "nearrt-ric")]["spec"]
        self.assertEqual(pol["policyTypes"], ["Ingress"])
        self.assertEqual(pol["podSelector"], {"matchLabels": {"app": "nearrt-ric"}})
        e2, metrics = pol["ingress"]
        self.assertEqual(e2, {"ports": [{"protocol": "SCTP", "port": 36421}]})            # from anywhere: no `from`
        self.assertEqual(metrics["from"], [{"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "monitoring"}}}])
        self.assertEqual(metrics["ports"], [{"protocol": "TCP", "port": 9590}])

    def test_flexric_conf_binds_all_interfaces(self):
        conf = self.docs[("ConfigMap", "ric-flexric-conf")]["data"]["flexric.conf"]
        self.assertIn("NEAR_RIC_IP = 0.0.0.0", conf)
        self.assertRegex(conf, r"DB_DIR = /\S*/\n")                                         # FlexRIC wants the trailing slash
        # the scripts pass -a / -d explicitly too
        self.assertIn("-a 0.0.0.0", (HERE / "ric-run.sh").read_text())
        self.assertIn("-a 127.0.0.1", (HERE / "xapp-loop.sh").read_text())

    def cms_by_name(self):
        return {i["metadata"]["name"]: i for i in self.cms["items"]}

    def test_generated_config_maps(self):
        cms = self.cms_by_name()
        self.assertEqual(sorted(cms), ["ric-exporter", "ric-scripts", "ric-sites"])
        self.assertTrue(all(c["metadata"]["namespace"] == "ric" for c in cms.values()))
        self.assertEqual(json.loads(cms["ric-sites"]["data"]["sites.json"]), {})
        self.assertIn("class NodeTracker", cms["ric-exporter"]["data"]["ric_exporter.py"])
        # every script the Deployment runs is in the ConfigMap it mounts
        for c in self.pod["containers"]:
            for part in c["command"]:
                if part.startswith("/scripts/"):
                    self.assertIn(part.split("/")[-1], cms["ric-scripts"]["data"])

    def test_registry_site_ids_match_what_flexric_prints(self):
        reg = json.loads((REPO / "sites/registry.json").read_text())
        mapping = json.loads(self.cms_by_name()["ric-sites"]["data"]["sites.json"])
        for s in reg["sites"]:
            self.assertEqual(mapping[str(int(s["gnb_id"], 16))], s["name"])


class ScriptTests(unittest.TestCase):
    def test_bash_syntax(self):
        for f in ("deploy.sh", "ric-run.sh", "xapp-loop.sh", "../../ran/ric/cluster/build-in-cluster.sh",
                  "../../ran/ric/cluster/build-in-container.sh", "../../ran/ric/cluster/ric-id.sh"):
            r = subprocess.run(["bash", "-n", str(HERE / f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"{f}: {r.stderr}")

    def test_deploy_uses_the_hub_fallback_and_never_prints_secrets(self):
        text = (HERE / "deploy.sh").read_text()
        self.assertIn('else k() { ssh "$HUB" "$(printf "%q " kubectl "$@")"; }; fi', text)
        for word in ("password", "token", "secret"):
            self.assertNotIn(word, text.lower())

    def test_xapp_loop_rejects_unknown_kind(self):
        r = subprocess.run(["bash", str(HERE / "xapp-loop.sh"), "slice"], capture_output=True, text=True, timeout=10)
        self.assertEqual(r.returncode, 2)

    def test_deploy_usage(self):
        r = subprocess.run([str(HERE / "deploy.sh"), "--bogus"], capture_output=True, text=True, timeout=10)
        self.assertEqual(r.returncode, 2)

    def test_xapp_loop_restarts_on_node_changes_and_rotates(self):
        text = (HERE / "xapp-loop.sh").read_text()
        for needle in ("XAPP_DURATION=-1", "XAPP_DB_PERIOD_MS", "kill -INT", "RUN_SECONDS", "/run/ric/nodes", "-a 127.0.0.1"):
            self.assertIn(needle, text)

    def test_ric_wrapper_recreates_the_log_and_stamps_the_start(self):
        text = (HERE / "ric-run.sh").read_text()
        self.assertIn('rm -f "$RUN/ric.log"', text)
        self.assertIn("ric.start", text)
        self.assertIn("stdbuf -oL", text)


if __name__ == "__main__":
    unittest.main()

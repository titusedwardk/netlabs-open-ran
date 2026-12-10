"""Tunnel fallback wiring: alert rules, the SiteUnreachable inhibit, the generated "Tunnel path" tile, and that every
netlabs5g_tunnel_* series used by rules, dashboards and netlabsAI is one the site exporter emits. Also runs the promtool
rule tests when promtool is installed (on PATH, or PROMTOOL=/path/to/promtool)."""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parents[1]
spec = importlib.util.spec_from_file_location("site_exporter", REPO / "ran/site/netlabs5g-exporter.py")
X = importlib.util.module_from_spec(spec)
spec.loader.exec_module(X)

NAME = re.compile(r"netlabs5g_tunnel_[a-z_]+")
ALERTS = ("TunnelOnTcpFallback", "TunnelFallbackNotReady")


def emitted_metrics():
    """Metric names the site exporter emits with a fresh, complete state file from tcp_tunnel.py."""
    state = {"transport": "tcp", "mode": "auto", "since": int(time.time()) - 60, "reason": "x", "switches": 1, "roamed_back": 0,
             "handshake_age_s": 3.0, "ssh_up": True, "relay_connected": True, "next_udp_try_s": 240, "updated": int(time.time())}
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "tcp-tunnel.json"
        p.write_text(json.dumps(state))
        with patch.object(X, "TUNNEL_STATE", str(p)), patch.object(X, "build_info", return_value={}), \
             patch.object(X, "gnb_processes", return_value=(0, 0)), patch.object(X, "host", return_value=(0, 0, 0)), \
             patch.object(X, "boot_time", return_value=0):
            text = X.render()
    return set(re.findall(r"^# TYPE (\S+)", text, re.M))


class TunnelWiringTests(unittest.TestCase):
    def test_alert_rules(self):
        rules = {r["alert"]: r for g in yaml.safe_load((HERE / "rules/alerts.yml").read_text())["groups"] for r in g["rules"]}
        for name in ALERTS:
            self.assertEqual((rules[name]["for"], rules[name]["labels"]["severity"]), ("30m", "warning"), name)
            self.assertTrue(rules[name]["annotations"]["summary"].startswith("{{ $labels.site }} "), name)
        self.assertIn('netlabs5g_tunnel_transport{transport="tcp"}', rules["TunnelOnTcpFallback"]["expr"])
        expr = " ".join(rules["TunnelFallbackNotReady"]["expr"].split())
        self.assertIn("max by (site) (netlabs5g_tunnel_fallback_installed) == 1", expr)
        self.assertIn("and on (site) max by (site) (netlabs5g_tunnel_fallback_ready) == 0", expr)

    def test_muted_while_the_site_is_unreachable(self):
        cm = next(d for d in yaml.safe_load_all((HERE / "manifests/70-alertmanager.yaml").read_text()) if d.get("kind") == "ConfigMap")
        am = yaml.safe_load(cm["data"]["alertmanager.yml"])
        rule, = [r for r in am["inhibit_rules"] if r["source_matchers"] == ['alertname="SiteUnreachable"']]
        targets = re.fullmatch(r'alertname=~"(.*)"', rule["target_matchers"][0]).group(1).split("|")
        for name in ALERTS + ("CellOffAir", "SiteLogShippingFailing"):
            self.assertIn(name, targets)
        self.assertEqual(rule["equal"], ["site"])

    def test_tunnel_path_tile(self):
        d = json.loads((HERE / "dashboards/netlabs5g-sites.json").read_text())
        tile, = [p for p in d["panels"] if p["title"] == "Tunnel path"]
        self.assertEqual((tile["type"], tile["targets"][0]["legendFormat"]), ("stat", "{{site}}"))
        self.assertIn('site=~"$site"', tile["targets"][0]["expr"])
        options = tile["fieldConfig"]["defaults"]["mappings"][0]["options"]
        self.assertEqual({k: v["text"] for k, v in options.items()}, {"0": "no fallback", "1": "UDP", "2": "TCP fallback"})
        self.assertEqual((options["1"]["color"], options["2"]["color"]), ("green", "#e0a526"))
        builds, = [p for p in d["panels"] if p["title"] == "Station builds"]
        self.assertEqual((tile["gridPos"]["y"], tile["gridPos"]["x"]), (builds["gridPos"]["y"], builds["gridPos"]["w"]))

    def test_every_series_used_is_emitted_by_the_site_exporter(self):
        have = emitted_metrics()
        files = ["rules/alerts.yml", "rules/alerts_test.yml"] + \
                [f"dashboards/{p.name}" for p in sorted((HERE / "dashboards").glob("*.json"))]
        used = {f: set(NAME.findall((HERE / f).read_text())) for f in files}
        self.assertTrue(used["rules/alerts.yml"] and used["dashboards/netlabs5g-sites.json"])
        for f, names in used.items():
            self.assertEqual(sorted(names - have), [], f)

    def test_promtool_rule_tests(self):
        promtool = os.environ.get("PROMTOOL") or shutil.which("promtool")
        if not promtool:
            self.skipTest("promtool not installed (PROMTOOL=/path/to/promtool)")
        r = subprocess.run([promtool, "test", "rules", "alerts_test.yml", "budget_test.yml"], cwd=HERE / "rules",
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()

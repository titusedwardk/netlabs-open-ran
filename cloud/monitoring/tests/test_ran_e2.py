"""RAN (E2) wiring: Prometheus job, alert rules, the generated dashboard, and that every series they use is one the RIC exporter emits."""
import importlib.util
import json
import re
import unittest
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parents[1]
spec = importlib.util.spec_from_file_location("ric_exporter", REPO / "cloud/ric/ric_exporter.py")
X = importlib.util.module_from_spec(spec)
spec.loader.exec_module(X)

NAME = re.compile(r"netlabs5g_(?:(?:ran|ric)_[a-z0-9_]+|e2_(?:node|last)_[a-z0-9_]+)")


def emitted_metrics():
    """Metric names of a fully populated exporter state."""
    t = X.NodeTracker()
    t.nodes[3585] = {"since": 1.0, "ran_type": "x", "plmn": "001/01"}
    c = X.Cell()
    base = {"tstamp": 1, "rnti": 16, "dl_aggr_tbs": 0, "ul_aggr_tbs": 0, "wb_cqi": 9, "dl_mcs1": 1, "ul_mcs1": 2, "dl_bler": 0.0, "ul_bler": 0.0,
            "pusch_snr": 20.0}
    c.ingest_mac(base, 990.0)
    c.ingest_mac({**base, "tstamp": 1_000_001, "dl_aggr_tbs": 1000, "ul_aggr_tbs": 1000}, 991.0)
    c.ingest_rlc({"tstamp": 1, "rnti": 16, "txbuf_occ_bytes": 5}, 991.0)
    for n in ("DRB.UEThpDl", "DRB.UEThpUl", "RRU.PrbTotDl", "RRU.PrbTotUl"):
        c.ingest_kpm({"tstamp": 1, "ue_id": "1", "meas_name": n, "measure_value": 1.0}, 991.0)
    text = X.render(992.0, {"3585": "site-b"}, t, {3585: c}, 1, 0, {"ran": "x"})
    return set(re.findall(r"^# TYPE (\S+)", text, re.M))


class RanWiringTests(unittest.TestCase):
    def test_prometheus_scrapes_the_ric_exporter(self):
        docs = list(yaml.safe_load_all((HERE / "manifests/10-prometheus.yaml").read_text()))
        cfg = yaml.safe_load([d for d in docs if d.get("kind") == "ConfigMap" and "prometheus.yml" in d["data"]][0]["data"]["prometheus.yml"])
        job, = [j for j in cfg["scrape_configs"] if j["job_name"] == "ric"]
        self.assertEqual(job["kubernetes_sd_configs"], [{"role": "endpoints", "namespaces": {"names": ["ric"]}}])
        self.assertIn({"source_labels": ["__meta_kubernetes_service_name"], "regex": "nearrt-ric-metrics", "action": "keep"},
                      job["relabel_configs"])      # scaled to 0 on purpose: no target, so no MonitoringTargetDown SMS
        self.assertIn({"source_labels": ["__meta_kubernetes_endpoint_port_name"], "regex": "metrics", "action": "keep"},
                      job["relabel_configs"])      # endpoints discovery also lists the pod's E2 port 36421
        ksm, = [j for j in cfg["scrape_configs"] if j["job_name"] == "kube-state-metrics"]
        self.assertIn("ric", ksm["metric_relabel_configs"][0]["regex"].split("|"))      # RicRestarting needs kube-state-metrics for ns ric

    def test_alert_rules(self):
        rules = {r["alert"]: r for g in yaml.safe_load((HERE / "rules/alerts.yml").read_text())["groups"] for r in g["rules"]}
        a = rules["E2NodeDown"]
        self.assertEqual((a["for"], a["labels"]["severity"]), ("10m", "warning"))
        expr = " ".join(a["expr"].split())
        self.assertIn("max by (site) (netlabs5g_gnb_up) == 1", expr)
        self.assertIn("netlabs5g_e2_node_connected) == 0", expr)
        self.assertIn("and on (site)", expr)
        self.assertEqual(rules["RicRestarting"]["labels"]["severity"], "warning")
        self.assertIn('namespace="ric"', rules["RicRestarting"]["expr"])
        self.assertIn("|ric", rules["MonitoringTargetDown"]["expr"])
        alertmanager = (HERE / "manifests/70-alertmanager.yaml").read_text()
        self.assertIn("E2NodeDown", alertmanager)           # muted while the site is unreachable, like the other per-site alerts

    def test_dashboard_is_generated_and_complete(self):
        d = json.loads((HERE / "dashboards/netlabs5g-ran.json").read_text())
        self.assertEqual((d["uid"], d["title"]), ("netlabs5g-ran", "netLabs!UG-5G — RAN (E2)"))
        rows = [p for p in d["panels"] if p["type"] == "row"]
        self.assertEqual([r.get("repeat") for r in rows], [None, "site"])                 # one repeated row per cell
        self.assertEqual(d["templating"]["list"][0]["name"], "site")
        titles = {p["title"] for p in d["panels"]}
        for need in ("Phones in the cell", "Throughput", "PRB use (slice 1/1, KPM)", "CQI per phone", "MCS per phone", "BLER per phone",
                     "RLC buffer per phone", "E2 connection per cell"):
            self.assertIn(need, titles)
        rects = [p["gridPos"] for p in d["panels"]]
        for i, a in enumerate(rects):
            for b in rects[i + 1:]:
                self.assertFalse(a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"] and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"])

    def test_every_series_used_is_emitted_by_the_exporter(self):
        have = emitted_metrics()
        d = (HERE / "dashboards/netlabs5g-ran.json").read_text()
        used = set(NAME.findall(d))
        self.assertTrue(used)
        self.assertEqual(sorted(used - have), [])
        for f in ("rules/alerts.yml",):
            text = (HERE / f).read_text()
            ours = {m for m in NAME.findall(text)}
            self.assertEqual(sorted(ours - have), [], f)

    def test_dashboard_json_matches_the_generator(self):
        # test_build_parity covers the others; the new one must also be byte-identical to what the generator writes
        import runpy
        from unittest.mock import patch
        out = {}
        with patch.object(Path, "write_text", lambda self, text: out.__setitem__(self.name, text)), patch.object(sys, "argv", ["gen_dashboards.py"]):
            runpy.run_path(str(HERE / "dashboards/gen_dashboards.py"))
        self.assertEqual(json.loads(out["netlabs5g-ran.json"]), json.loads((HERE / "dashboards/netlabs5g-ran.json").read_text()))


if __name__ == "__main__":
    unittest.main()

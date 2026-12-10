import importlib.util
import json
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("sitemap", HERE / "sitemap.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)


class SitemapTests(unittest.TestCase):
    def test_hex_ids_become_the_decimal_ids_flexric_prints(self):
        reg = {"sites": [{"name": "a", "gnb_id": "0xe00"}, {"name": "b", "gnb_id": "0xe01"}, {"name": "c", "gnb_id": "0XE02"},
                         {"name": "d"}, {"name": "e", "gnb_id": "3600"}]}
        self.assertEqual(S.sites_map(reg), {"3584": "a", "3585": "b", "3586": "c", "3600": "e"})

    def test_manifest(self):
        m = S.manifest({"sites": [{"name": "a", "gnb_id": "0xe00"}]})
        self.assertEqual((m["kind"], m["metadata"]), ("ConfigMap", {"name": "ric-sites", "namespace": "ric"}))
        self.assertEqual(json.loads(m["data"]["sites.json"]), {"3584": "a"})

    def test_real_registry(self):
        reg = json.loads((HERE.parents[1] / "sites/registry.json").read_text())
        self.assertEqual(set(S.sites_map(reg).values()), {s["name"] for s in reg["sites"]})


if __name__ == "__main__":
    unittest.main()

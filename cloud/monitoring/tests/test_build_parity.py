import importlib.util
import json
from pathlib import Path
import re
import runpy
import unittest
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parents[1]
spec = importlib.util.spec_from_file_location('rules', HERE / 'rules/render-alerts.py')
rules = importlib.util.module_from_spec(spec); spec.loader.exec_module(rules)


class ParityTests(unittest.TestCase):
    def test_rule_uses_pin_and_only_on_air(self):
        template = (HERE / 'rules/alerts.yml').read_text()
        rendered = rules.render(template, 'GH_REPO=example; OAI_RELEASE=oai-build-test')
        self.assertNotIn('__OAI_RELEASE__', rendered)
        self.assertIn('netlabs5g_build_info{release!="oai-build-test"} == 1', rendered)
        self.assertIn('and on (site) (max by (site) (netlabs5g_gnb_up) == 1)', rendered)
        self.assertIn('for: 5m', rendered)
        actual = rules.render(template, (REPO / 'ran/site/bootstrap.sh').read_text())
        self.assertNotIn('__OAI_RELEASE__', actual)

    def test_missing_or_ambiguous_pin_rejected(self):
        for bootstrap in ('', 'OAI_RELEASE=bad', 'OAI_RELEASE=oai-build-a\nOAI_RELEASE=oai-build-b'):
            with self.assertRaises(ValueError): rules.render('__OAI_RELEASE__', bootstrap)

    def test_station_table_generated_not_hand_edited(self):
        output = {}
        def write(path, text): output[path.name] = json.loads(text)
        with patch.object(Path, 'write_text', write), patch.object(sys, 'argv', ['gen_dashboards.py']):
            runpy.run_path(str(HERE / 'dashboards/gen_dashboards.py'))
        dashboard = output['netlabs5g-sites.json']
        self.assertEqual(dashboard, json.loads((HERE / 'dashboards/netlabs5g-sites.json').read_text()))
        panel, = [p for p in dashboard['panels'] if p['title'] == 'Station builds']
        self.assertEqual(panel['type'], 'table')
        self.assertEqual(panel['targets'][0]['expr'], 'netlabs5g_build_info{site=~"$site"}')
        self.assertTrue(panel['targets'][0]['instant'])
        names = panel['transformations'][-1]['options']['renameByName']
        self.assertEqual(set(names), {'site', 'release', 'oai', 'patches', 'e2'})
        rects = [p['gridPos'] for p in dashboard['panels']]
        for i, a in enumerate(rects):
            for b in rects[i+1:]:
                self.assertFalse(a['x'] < b['x']+b['w'] and b['x'] < a['x']+a['w'] and
                                 a['y'] < b['y']+b['h'] and b['y'] < a['y']+a['h'])

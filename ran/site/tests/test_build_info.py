import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('exporter', HERE / 'netlabs5g-exporter.py')
exporter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exporter)


class BuildInfoTests(unittest.TestCase):
    def test_new_bundle_and_patch_normalization(self):
        info = exporter.parse_build_info('oai=c1462838 + snapshot + patches: beta alpha beta\n'
                                         'release=oai-build-2026-10-15-e2\n'
                                         'march=x86-64-v3 E2_AGENT=ON OAI_BLADERF=ON\n')
        self.assertEqual(info, dict(release='oai-build-2026-10-15-e2', oai='c1462838', patches='alpha,beta', e2='ON'))

    def test_legacy_bundle_is_unknown_not_native(self):
        info = exporter.parse_build_info('oai=c1462838 + snapshot\nE2_AGENT=OFF\n')
        self.assertEqual(info['release'], 'unknown')
        self.assertEqual(info['e2'], 'OFF')
        self.assertEqual(exporter.parse_build_info('')['release'], 'native')
        self.assertEqual(exporter.parse_build_info('', missing='unknown')['release'], 'unknown')

    def test_empty_patch_list_and_bad_lines(self):
        self.assertEqual(exporter.parse_build_info('patches=\nrelease=x\n')['patches'], '')
        self.assertEqual(exporter.parse_build_info('not_oai=bad\n#garbage')['oai'], 'unknown')

    def test_laptop_build_path_reloads_after_sync(self):
        with tempfile.TemporaryDirectory() as d, patch.object(exporter, 'SITE_MODE', False), patch.object(exporter.glob, 'glob', return_value=[]), patch.object(exporter, 'env_file', return_value={}):
            root = Path(d); (root / 'build').mkdir()
            with patch.dict(os.environ, {'OAI_BUILD': str(root / 'build')}):
                self.assertEqual(exporter.build_info()['release'], 'native')
                (root / 'BUILD_INFO').write_text('release=first\nE2_AGENT=ON\n')
                self.assertEqual(exporter.build_info()['release'], 'first')
                (root / 'BUILD_INFO').write_text('release=second\nE2_AGENT=ON\n')
                self.assertEqual(exporter.build_info()['release'], 'second')

    def test_metric_escaping(self):
        labels = dict(release='test"\\\n', oai='c1462838', patches='a,b', e2='ON')
        with patch.object(exporter, 'build_info', return_value=labels), patch.object(exporter, 'gnb_processes', return_value=(0, 0)), patch.object(exporter, 'host', return_value=(0, 0, 0)), patch.object(exporter, 'boot_time', return_value=0):
            metric = next(line for line in exporter.render().splitlines() if line.startswith('netlabs5g_build_info{'))
        self.assertIn('release="test\\"\\\\ "', metric)
        self.assertTrue(metric.endswith(' 1'))

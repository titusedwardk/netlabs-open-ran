import os
from pathlib import Path
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parents[1]
ENV = '''SITE_NAME=golden
WG_CLIENT_IP=10.200.0.3
AMF_N2_IP=10.10.0.241
MCC=001
MNC=01
SST=1
SD=000001
TAC=1
GNB_ID=0xe01
NR_CELLID=917761
PCI=1
DL_MHZ=2164.85
'''


class RenderTests(unittest.TestCase):
    def render(self, extra=''):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'site.env'; p.write_text(ENV + extra)
            env = {k: v for k, v in os.environ.items() if k not in ('RIC_IP', 'GNB_NAME', 'RFSIM_PORT', 'GNB_SERIAL')}
            return subprocess.check_output(['bash', str(HERE / 'render-gnb-conf.sh'), str(p)], env=env, text=True)

    def test_existing_enrollment_defaults(self):
        self.assertEqual(self.render(), (HERE / 'tests/fixtures/gnb-default.conf').read_text())

    def test_explicit_ric(self):
        self.assertEqual(self.render('RIC_IP=10.10.0.249\n'),
                         (HERE / 'tests/fixtures/gnb-default.conf').read_text().replace('10.10.0.247', '10.10.0.249'))

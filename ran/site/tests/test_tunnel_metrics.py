"""Site exporter: tunnel-fallback metrics from /run/netlabs5g/tcp-tunnel.json (written by tcp_tunnel.py every 5 s)."""
import importlib.util
import json
from pathlib import Path
import re
import tempfile
import time
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('exporter', HERE / 'netlabs5g-exporter.py')
exporter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exporter)

NOW = 1791206400.0


def state(**kw):
    """What tcp_tunnel.Controller.state() writes."""
    s = {"transport": "udp", "mode": "auto", "since": int(NOW) - 3600, "reason": "start", "switches": 0, "roamed_back": 0,
         "handshake_age_s": 42.0, "ssh_up": True, "relay_connected": True, "next_udp_try_s": None, "updated": int(NOW)}
    s.update(kw)
    return json.dumps(s)


def tunnel_lines(text):
    """{'name{labels}': value} for the netlabs5g_tunnel_* samples, labels without site."""
    out = {}
    for line in text.splitlines():
        m = re.match(r'^(netlabs5g_tunnel_\w+)\{(.*)\} (\S+)$', line)
        if m:
            labels = ",".join(x for x in m.group(2).split(",") if not x.startswith("site="))
            out[m.group(1) + ("{" + labels + "}" if labels else "")] = float(m.group(3))
    return out


class ParseTests(unittest.TestCase):
    def test_udp_ready(self):
        st = exporter.parse_tunnel_state(state(), NOW)
        self.assertEqual(st, {"transport": "udp", "ready": 1, "switches": 0, "roamed_back": 0, "handshake_age": 42.0,
                              "since": int(NOW) - 3600})

    def test_tcp_and_not_ready(self):
        st = exporter.parse_tunnel_state(state(transport="tcp", switches=3, roamed_back=2, ssh_up=True, relay_connected=False,
                                               next_udp_try_s=280), NOW)
        self.assertEqual((st["transport"], st["ready"], st["switches"], st["roamed_back"]), ("tcp", 0, 3, 2))
        self.assertEqual(exporter.parse_tunnel_state(state(ssh_up=False), NOW)["ready"], 0)
        self.assertEqual(exporter.parse_tunnel_state(state(ssh_up="yes"), NOW)["ready"], 0)    # only a real true counts

    def test_stale(self):
        self.assertIsNotNone(exporter.parse_tunnel_state(state(updated=NOW - 60), NOW))
        self.assertIsNone(exporter.parse_tunnel_state(state(updated=NOW - 61), NOW))
        self.assertIsNone(exporter.parse_tunnel_state(state(updated=NOW + 3600), NOW))         # clock far off: not trusted
        self.assertIsNone(exporter.parse_tunnel_state(state(updated=0), NOW))

    def test_no_handshake_yet(self):
        self.assertIsNone(exporter.parse_tunnel_state(state(handshake_age_s=None), NOW)["handshake_age"])

    def test_garbage(self):
        for text in ("", "not json", "[]", "null", '"udp"', "42", "{}", '{"transport": "udp"}',
                     json.dumps({"transport": "quic", "updated": NOW}), json.dumps({"transport": None, "updated": NOW}),
                     '{"transport": "udp", "updated": NaN}', '{"transport": "udp", "updated": Infinity}',
                     json.dumps({"transport": "udp", "updated": "soon"}), json.dumps({"transport": ["udp"], "updated": NOW}),
                     "[" * 100000, "\x00\xff\xfe", state()[:40]):
            self.assertIsNone(exporter.parse_tunnel_state(text, NOW), text[:60])

    def test_bad_counter_and_age_values_are_dropped(self):
        st = exporter.parse_tunnel_state(state(switches=-1, roamed_back="7", handshake_age_s=-5, since=True), NOW)
        self.assertEqual((st["switches"], st["roamed_back"], st["handshake_age"], st["since"]), (0, 0, None, None))
        st = exporter.parse_tunnel_state(state(switches=2.5, handshake_age_s="12"), NOW)
        self.assertEqual((st["switches"], st["handshake_age"]), (0, None))


def fresh(**kw):
    return state(updated=int(time.time()), **kw)


class RenderTests(unittest.TestCase):
    """The whole scrape, on the real clock (tcp_tunnel.py stamps the file with time.time())."""

    def render(self, content=None, as_dir=False):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "tcp-tunnel.json"
            if as_dir:
                p.mkdir()
            elif content is not None:
                p.write_text(content)
            with patch.object(exporter, 'TUNNEL_STATE', str(p)), \
                 patch.object(exporter, 'build_info', return_value=dict(release='r', oai='o', patches='', e2='ON')), \
                 patch.object(exporter, 'gnb_processes', return_value=(0, 0)), \
                 patch.object(exporter, 'host', return_value=(0, 0, 0)), patch.object(exporter, 'boot_time', return_value=0):
                return exporter.render()

    def assertOnlyInstalled(self, text, value=0):
        self.assertEqual(tunnel_lines(text), {"netlabs5g_tunnel_fallback_installed": value})
        self.assertIn("netlabs5g_build_info{", text)       # the rest of the scrape is intact

    def test_missing_file(self):
        self.assertOnlyInstalled(self.render())

    def test_unreadable_path(self):
        self.assertOnlyInstalled(self.render(as_dir=True))   # open() fails

    def test_stale_file(self):
        self.assertOnlyInstalled(self.render(state(transport="tcp", updated=int(time.time()) - 300)))

    def test_garbage_file(self):
        for text in ("", "{", "[1, 2]", '{"transport": "tcp"}', "\x00" * 100):
            self.assertOnlyInstalled(self.render(text))

    def test_fresh_tcp_file(self):
        got = tunnel_lines(self.render(fresh(transport="tcp", since=int(NOW) - 600, switches=1, roamed_back=4,
                                             handshake_age_s=7.26, ssh_up=True, relay_connected=True, next_udp_try_s=300)))
        self.assertEqual(got, {
            "netlabs5g_tunnel_fallback_installed": 1,
            'netlabs5g_tunnel_transport{transport="udp"}': 0, 'netlabs5g_tunnel_transport{transport="tcp"}': 1,
            "netlabs5g_tunnel_fallback_ready": 1, "netlabs5g_tunnel_switches_total": 1, "netlabs5g_tunnel_roamed_back_total": 4,
            "netlabs5g_tunnel_handshake_age_seconds": 7.3, "netlabs5g_tunnel_transport_since_timestamp_seconds": NOW - 600})

    def test_fresh_udp_file_not_ready_without_handshake(self):
        text = self.render(fresh(handshake_age_s=None, ssh_up=False, relay_connected=False))
        got = tunnel_lines(text)
        self.assertEqual(got['netlabs5g_tunnel_transport{transport="udp"}'], 1)
        self.assertEqual(got['netlabs5g_tunnel_transport{transport="tcp"}'], 0)
        self.assertEqual(got["netlabs5g_tunnel_fallback_ready"], 0)
        self.assertNotIn("netlabs5g_tunnel_handshake_age_seconds", text)
        self.assertIn("# TYPE netlabs5g_tunnel_switches_total counter", text)
        self.assertIn(f'netlabs5g_tunnel_fallback_installed{{site="{exporter.NAME}"}} 1', text)


if __name__ == '__main__':
    unittest.main()

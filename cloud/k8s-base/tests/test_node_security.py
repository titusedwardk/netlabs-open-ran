"""Offline checks: no root, host changes or network. Exercise preflight refusals and the audit's actual samplers."""
import base64
import contextlib
import io
import json
import os
import pathlib
import struct
import subprocess
import tempfile
import unittest
from unittest import mock

BASE = pathlib.Path(__file__).resolve().parents[1]
AUDIT = (BASE / "node-audit.sh").read_text()


def audit_python(section):
    marker = f"if {section}=$(python3 - "
    start = AUDIT.index("<<'PY'\n", AUDIT.index(marker)) + len("<<'PY'\n")
    return compile(AUDIT[start:AUDIT.index("\nPY\n", start)], f"node-audit.sh:{section}", "exec")


def run_python(code):
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        try:
            exec(code, {})
        except SystemExit as ex:
            return int(ex.code or 0), output.getvalue()
    return 0, output.getvalue()


class Preflight(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)
        self.env_file = self.root / "bash-env"
        # Bash functions override commands even after PATH is reset. Every mutation is a failing sentinel.
        self.env_file.write_text('''
id() { printf '0\\n'; }
am_root() { return 0; }
node_os() { ID=ubuntu; VERSION_ID=24.04; }
getent() { printf 'fixture:x:1000:1000::/home/fixture:/bin/bash\\n'; }
passwd() { printf 'fixture P 2026-11-10 0 99999 7 -1\\n'; }
install() { echo UNEXPECTED_MUTATION >&2; return 99; }
apt-get() { echo UNEXPECTED_NETWORK >&2; return 99; }
swapoff() { echo PREP_REACHED; return 99; }
''')
        self.env = dict(os.environ, BASH_ENV=str(self.env_file), ADMIN_SSH_SOURCES="192.0.2.7/32")
        self.key = self.root / "public-key"
        algorithm = b"ssh-ed25519"
        blob = struct.pack(">I", len(algorithm)) + algorithm + struct.pack(">I", 32) + bytes(range(32))
        self.key.write_text("ssh-ed25519 " + base64.b64encode(blob).decode() + " fixture\n")

    def harden(self, *args):
        return subprocess.run(["bash", str(BASE / "node-harden.sh"), "--admin-user", "fixture",
                               "--role", "worker", "--authorized-keys", str(self.key), *args],
                              env=self.env, text=True, capture_output=True, timeout=10)

    def refused(self, result, message):
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(message, result.stderr)
        self.assertNotIn("UNEXPECTED_", result.stderr)

    def test_empty_keys(self):
        self.key.write_text("")
        self.refused(self.harden(), "nonempty public-key file")

    def test_invalid_keys(self):
        self.key.write_text("not a public key\n")
        self.refused(self.harden(), "nonempty public-key file")

    def test_mixed_keys_are_rejected(self):
        with self.key.open("a") as f:
            f.write("not a public key\n")
        self.refused(self.harden(), "invalid line")

    def test_missing_sources(self):
        self.refused(self.harden("--admin-ssh-sources", ""), "set ADMIN_SSH_SOURCES")

    def test_whitespace_sources_are_rejected(self):
        self.refused(self.harden("--admin-ssh-sources", "  \t  "), "at least one CIDR")

    def test_invalid_cidr_is_not_used_as_nft_code(self):
        self.refused(self.harden("--admin-ssh-sources", "192.0.2.7/32;accept"), "ValueError")

    def test_invalid_public_port(self):
        self.refused(self.harden("--public-tcp-ports", "8000 99999"), "invalid PUBLIC_TCP_PORTS entry")
        self.refused(self.harden("--public-tcp-ports", "8000;drop"), "invalid PUBLIC_TCP_PORTS entry")

    def test_internal_ranges_must_be_private(self):
        env = dict(self.env, POD_CIDR="8.8.8.0/24")
        result = subprocess.run(["bash", str(BASE / "node-harden.sh"), "--admin-user", "fixture", "--role", "worker",
                                 "--authorized-keys", str(self.key)], env=env, text=True, capture_output=True, timeout=10)
        self.refused(result, "must be private IPv4 CIDRs")

    def test_invalid_role(self):
        self.refused(self.harden("--role", "other"), "--role control-plane|worker is required")

    def test_prep_gate_and_explicit_bypass(self):
        # The tests never create/remove the host marker.
        if pathlib.Path("/var/lib/netlabs5g/hardened").exists():
            self.skipTest("host already has a hardening marker")
        result = subprocess.run(["bash", str(BASE / "node-prep.sh")], env=self.env,
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 1)
        self.assertIn("node-harden.sh", result.stderr)
        self.assertNotIn("PREP_REACHED", result.stdout)
        result = subprocess.run(["bash", str(BASE / "node-prep.sh"), "--skip-harden-check"], env=self.env,
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 99)
        self.assertIn("PREP_REACHED", result.stdout)


class CpuSampler(unittest.TestCase):
    def sample(self, container_cores, available=True, turnover=False):
        proc = mock.Mock()
        proc.read_text.side_effect = ["cpu 0 0 0 0 0 0 0 0\n", "cpu 1600 0 0 1600 0 0 0 0\n"]
        socket = mock.Mock()
        socket.exists.return_value = True
        def path(name):
            return proc if str(name) == "/proc/stat" else socket
        def stats(name, value):
            return json.dumps({"stats": [{"attributes": {"id": name},
                                           "cpu": {"usageCoreNanoSeconds": {"value": str(value)}}}]})
        data = [stats("a", 0), stats("b" if turnover else "a", int(container_cores * 2e9))]
        with mock.patch("pathlib.Path", side_effect=path), \
             mock.patch("shutil.which", return_value="crictl" if available else None), \
             mock.patch("subprocess.check_output", side_effect=data), \
             mock.patch("time.monotonic", side_effect=[0, 2]), mock.patch("time.sleep"), \
             mock.patch("os.sysconf", return_value=100):
            return run_python(audit_python("cpu"))

    def test_host_miner_warns(self):
        status, output = self.sample(1)
        self.assertEqual(status, 1)
        self.assertIn("outside containers=7.00", output)

    def test_container_load_passes(self):
        status, output = self.sample(7)
        self.assertEqual(status, 0)
        self.assertIn("node busy=8.00", output)

    def test_exactly_three_cores_does_not_warn(self):
        self.assertEqual(self.sample(5)[0], 0)

    def test_missing_cri_is_a_warning(self):
        status, output = self.sample(0, available=False)
        self.assertEqual(status, 1)
        self.assertIn("unavailable", output)

    def test_container_turnover_is_a_warning(self):
        status, output = self.sample(1, turnover=True)
        self.assertEqual(status, 1)
        self.assertIn("changed during sample", output)


class ListenerPolicy(unittest.TestCase):
    def check(self, listeners, role="control-plane"):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            for name, value in {"role": role, "wg-port": "51820", "public-web": "0"}.items():
                (root / name).write_text(value)
            real_path = pathlib.Path
            def path(name):
                return root / "extra" if str(name) == "/etc/netlabs5g/expected-listeners" else real_path(name)
            with mock.patch("pathlib.Path", side_effect=path), \
                 mock.patch("sys.argv", ["-", directory]), \
                 mock.patch("subprocess.check_output", return_value=listeners):
                return run_python(audit_python("sockets"))

    def test_expected_hub_and_relay(self):
        status, _ = self.check("udp UNCONN 0 0 0.0.0.0:51820 0.0.0.0:*\n"
                               "tcp LISTEN 0 128 127.0.0.1:51822 0.0.0.0:*\n")
        self.assertEqual(status, 0)

    def test_worker_wireguard_is_unexpected(self):
        self.assertEqual(self.check("udp UNCONN 0 0 0.0.0.0:51820 0.0.0.0:*\n", "worker")[0], 1)

    def test_unexpected_loopback_listener_warns(self):
        self.assertEqual(self.check("tcp LISTEN 0 128 127.0.0.1:4444 0.0.0.0:*\n")[0], 1)

    def test_public_relay_warns(self):
        self.assertEqual(self.check("tcp LISTEN 0 128 0.0.0.0:51822 0.0.0.0:*\n")[0], 1)


if __name__ == "__main__":
    unittest.main()

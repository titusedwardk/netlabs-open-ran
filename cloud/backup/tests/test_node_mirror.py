"""Distributed mirror installation and survivor scratch-target regression tests."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
import node_mirror


class NodeMirror(unittest.TestCase):
    def test_gnb_and_voter_reuse_bounded_ciphertext_client(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory)/'config.json'
            for role in ('gnb-node', 'voter'):
                config.write_text(json.dumps({'role': role, 'url': 'http://10.201.0.248:8088', 'token_file': '/protected/token'}))
                with mock.patch.object(sys, 'argv', ['mirror', '--config', str(config)]), \
                        mock.patch.object(node_mirror, 'Client') as client, mock.patch.object(node_mirror, 'sync') as sync:
                    node_mirror.main()
                    client.assert_called_once_with('http://10.201.0.248:8088', '/protected/token')
                    sync.assert_called_once_with(client.return_value, '/var/lib/netlabs5g/backups', '/var/lib/netlabs5g/backup-status.json')
            config.write_text('{"role":"primary"}')
            with mock.patch.object(sys, 'argv', ['mirror', '--config', str(config)]), \
                    mock.patch.object(node_mirror, 'Client') as client:
                with self.assertRaises(ValueError): node_mirror.main()
                client.assert_not_called()

    def test_setup_preview_never_mutates_or_reads_token(self):
        with tempfile.TemporaryDirectory() as directory:
            env = Path(directory)/'env'
            env.write_text('install() { exit 91; }; systemctl() { exit 92; };\n')
            for script, args in [('node-mirror-setup.sh', ['--role', 'gnb-node', '--token-file', '/not-readable']),
                                 ('node-mirror-setup.sh', ['--role', 'voter'])]:
                p = subprocess.run(['bash', str(BASE/script), *args], env=dict(os.environ, BASH_ENV=str(env)), capture_output=True, text=True)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertIn('preview:', p.stdout)
                self.assertIn('Keep 30 days', p.stdout)

    def test_invalid_role_url_and_unsafe_token_stop_before_install(self):
        with tempfile.TemporaryDirectory() as directory:
            env = Path(directory)/'env'; env.write_text('install() { echo UNEXPECTED_INSTALL; exit 91; }; systemctl() { exit 92; };\n')
            token = Path(directory)/'token'; token.write_text('fixture'); token.chmod(0o644)
            for args in [['--role', 'primary'], ['--role', 'voter', '--url', 'file:///tmp/data'],
                         ['--role', 'voter', '--url', 'http://user:password@host'],
                         ['--role', 'voter', '--token-file', str(token), '--apply']]:
                p = subprocess.run(['bash', str(BASE/'node-mirror-setup.sh'), *args], env=dict(os.environ, BASH_ENV=str(env)), capture_output=True, text=True)
                self.assertNotEqual(p.returncode, 0)
                self.assertNotIn('UNEXPECTED_INSTALL', p.stdout)

    def test_surviving_scratch_override_requires_context_before_any_command(self):
        with tempfile.TemporaryDirectory() as directory:
            env = Path(directory)/'env'
            env.write_text('kubectl() { echo UNEXPECTED_COMMAND; exit 91; }; ssh() { echo UNEXPECTED_COMMAND; exit 92; };\n')
            p = subprocess.run(['bash', str(BASE/'restore.sh'), '--scratch-node', 'site-b'],
                               env=dict(os.environ, BASH_ENV=str(env)), capture_output=True, text=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn('--scratch-node requires an explicit --context', p.stderr)
            self.assertNotIn('UNEXPECTED_COMMAND', p.stdout)

    def test_unit_resource_limits_and_surviving_restore_target(self):
        setup = (BASE/'node-mirror-setup.sh').read_text()
        for text in ['CPUQuota=10%', 'Nice=19', 'IOSchedulingClass=idle', 'MemoryMax=256M',
                     'ProtectSystem=strict', 'TimeoutStartSec=12h', 'OnUnitActiveSec=15m']:
            self.assertIn(text, setup)
        restore = (BASE/'restore.sh').read_text()
        self.assertIn('--scratch-node) scratch_node=$2', restore)
        self.assertIn('RESTORE_NODE=${scratch_node:-$CP_NODE_NAME}', restore)
        self.assertIn('scratch node is not Ready', restore)


if __name__ == '__main__': unittest.main()

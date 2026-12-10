"""Explicit target/context and stopped-writer gates for promotion."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
import restore_check


class CampusRestore(unittest.TestCase):
    def test_scratch_target_can_be_campus_without_remote_tolerations(self):
        with mock.patch.dict(os.environ,RESTORE_NODE='core1'):
            pods=restore_check.scratch_resources('backup-check-'+'a'*16)['items'][1:]
        for pod in pods:
            self.assertEqual(pod['spec']['nodeSelector']['kubernetes.io/hostname'],'core1')
            self.assertEqual(pod['spec']['tolerations'],[])
            self.assertFalse(pod['spec']['automountServiceAccountToken'])

    def test_live_restore_requires_context_before_cluster_access(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory);identity=path/'identity';identity.touch()
            env=path/'env';env.write_text('command() { if [ "$1" = -v ]; then return 0; fi; }; kubectl() { echo UNEXPECTED_CLUSTER >&2; return 99; }\n')
            proc=subprocess.run(['bash',str(BASE/'restore.sh'),'--restore','--day','2026-11-13','--identity',str(identity),'--backup-dir',directory],env=dict(os.environ,BASH_ENV=str(env)),capture_output=True,text=True)
            self.assertNotEqual(proc.returncode,0)
            self.assertIn('explicit --context',proc.stderr)
            self.assertNotIn('UNEXPECTED_CLUSTER',proc.stderr)

    def test_running_writer_stops_restore_before_database_access(self):
        with tempfile.TemporaryDirectory() as directory:
            env=Path(directory)/'env'
            env.write_text('''kubectl() {
if [[ "$*" = *"get deployment"* ]]; then
  echo '{"items":[{"metadata":{"name":"open5gs-amf"},"spec":{"replicas":1}}]}'
else echo UNEXPECTED_DATABASE >&2; return 99; fi
}
''')
            proc=subprocess.run(['bash',str(BASE/'restore-live.sh'),directory,'2026-11-13','/not-read','campus'],env=dict(os.environ,BASH_ENV=str(env)),capture_output=True,text=True)
            self.assertNotEqual(proc.returncode,0)
            self.assertIn('Stop application writers',proc.stderr)
            self.assertNotIn('UNEXPECTED_DATABASE',proc.stderr)


if __name__=='__main__':unittest.main()

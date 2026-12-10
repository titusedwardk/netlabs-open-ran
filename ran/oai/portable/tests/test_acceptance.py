"""Offline log fixtures and shell helper tests; no gNB, RIC, network or real delays."""
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parents[1]
SEND = '[E2-AGENT]: E2 SETUP-REQUEST tx\n'
RETRY = '[E2 AGENT]: E2 SETUP REQUEST timeout. Resending again (tx) \n'
QUEUED = '[E2 AGENT]: E2 SETUP-REQUEST queued until the association to the nearRT-RIC is up (state 2); not sending another\n'


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        self.info = self.d / 'BUILD_INFO'
        self.info.write_text('oai=abc + patches: gnb-e2-no-ric gnb-e2-agent-robust\n')
        self.log = self.d / 'gnb.log'

    def shell(self, code, *args):
        return subprocess.run(['bash', '-c', 'set -euo pipefail; source "$1"; shift; ' + code,
                               'test', str(HERE / 'test-helpers.sh'), *map(str, args)],
                              capture_output=True, text=True, timeout=5)

    def no_ric(self, text):
        self.log.write_text(text)
        return self.shell('check_no_ric "$1" "$2"', self.info, self.log)

    def relocated_helpers(self):
        source = (HERE / 'test-helpers.sh').read_text().replace('/opt/ric', str(self.d / 'ric'))
        source = source.replace('/opt/netlabs5g/oai', str(self.d / 'oai')).replace('/work', str(self.d))
        helpers = self.d / 'helpers.sh'; helpers.write_text(source)
        return helpers

    def test_fixed_agent_accepts_queued_or_retry_without_counting_queue_logs(self):
        for text in (SEND + QUEUED * 10, SEND + RETRY * 2):
            result = self.no_ric(text)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_fixed_agent_rejects_piled_up_or_missing_sends(self):
        for text in (SEND + RETRY * 3, QUEUED):
            result = self.no_ric(text)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('setup sends =', result.stdout)

    def test_old_bundle_still_requires_timeout_without_send_limit(self):
        self.info.write_text('patches: gnb-e2-no-ric\n')
        self.assertEqual(self.no_ric(SEND + RETRY * 60).returncode, 0)
        self.assertNotEqual(self.no_ric(SEND + QUEUED).returncode, 0)

    def test_patch_name_outside_patches_does_not_enable_new_check(self):
        self.info.write_text('patches: gnb-e2-no-ric\nrelease=gnb-e2-agent-robust\n')
        self.assertNotEqual(self.no_ric(SEND + QUEUED).returncode, 0)

    def test_missing_retry_and_aborts_fail(self):
        for text in (SEND, SEND + QUEUED + 'Assertion failed', SEND + RETRY + 'Segmentation fault'):
            self.assertNotEqual(self.no_ric(text).returncode, 0)

    def test_registry_checks_every_generation_and_multidigit_counts(self):
        old = self.d / 'ric-0.log'; new = self.d / 'ric-1.log'
        new.write_text('Registered E2 nodes = 1\n')
        for count in (0, 1, 2, 10, 40):
            old.write_text(f'Registered E2 nodes = {count}\nRegistered E2 nodes = 1\n')
            result = self.shell('check_registry "$@"', old, new)
            self.assertEqual(result.returncode == 0, count <= 1)

    def test_subscriptions_require_both_ran_models_and_kpm(self):
        ran = self.d / 'ran.log'; kpm = self.d / 'kpm.log'
        kpm.write_text('[xApp]: Successfully subscribed to RAN_FUNC_ID 2\n')
        ran.write_text('[xApp]: Successfully subscribed to RAN_FUNC_ID 142\n')
        self.assertNotEqual(self.shell('subscribed "$@"', ran, kpm).returncode, 0)
        with ran.open('a') as f:
            f.write('[xApp]: Successfully subscribed to RAN_FUNC_ID 143\n')
        self.assertEqual(self.shell('subscribed "$@"', ran, kpm).returncode, 0)
        kpm.write_text('[xApp]: Successfully subscribed to RAN_FUNC_ID 20\n')
        self.assertNotEqual(self.shell('subscribed "$@"', ran, kpm).returncode, 0)

    def test_indications_must_be_in_the_new_xapp_log(self):
        old = self.d / 'ran-old.log'; new = self.d / 'ran-restored.log'
        old.write_text('MAC ind_msg latency = 30\nRLC ind_msg latency = 40\n')
        new.write_text('Successfully subscribed to RAN_FUNC_ID 142\n')
        self.assertNotEqual(self.shell('indications "$1"', new).returncode, 0)
        new.write_text(old.read_text())
        self.assertEqual(self.shell('indications "$1"', new).returncode, 0)

    def test_setup_requires_fresh_response_and_is_bounded(self):
        self.log.write_text('E2 SETUP RESPONSE rx\n')
        # All process operations are shell stubs; only fixture files are touched.
        code = '''
        D=$1; GNB_LOG=$2; RIC_LOGS=(); PID=123
        stdbuf() { :; }; kill() { return 0; }
        sleep() {
          SECONDS=$((SECONDS + 1))
          printf '[E2AP]: E2 SETUP-REQUEST rx from PLMN   1. 1 Node ID 3824 RAN type ngran_gNB\n' > "$RIC_LOG"
          if [ "$3" = fresh ]; then printf 'E2 SETUP RESPONSE rx\n' >> "$GNB_LOG"; fi
        }
        '''
        # Pass the fixture mode through a variable rather than the sleep function's arguments.
        code = code.replace('"$3"', '"$MODE"')
        for mode in ('stale', 'fresh'):
            result = self.shell(code + 'MODE=$3; start_private_ric 1', self.d, self.log, mode)
            self.assertEqual(result.returncode == 0, mode == 'fresh', result.stdout + result.stderr)
            if mode == 'stale':
                self.assertIn('no fresh E2 setup within 60 s', result.stdout)

    def test_blackhole_cleanup_deletes_only_its_loopback_rule(self):
        result = self.shell('''
            BLACKHOLE=1
            iptables() { printf '%s ' "$@"; echo; }
            restore_path
            restore_path
            test "$BLACKHOLE" = 0
        ''')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), '-w 2 -D OUTPUT -d 127.0.0.1 -p sctp --dport 36421 -j DROP')

    def test_failed_delete_stays_pending_for_exit_cleanup(self):
        result = self.shell('BLACKHOLE=1; iptables() { return 1; }; restore_path || test "$BLACKHOLE" = 1')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_failure_trap_restores_path_and_preserves_failure(self):
        result = self.shell('''
            PID=101; RIC_PID=102; RAN_PID=103; KPM_PID=104; BLACKHOLE=1
            iptables() { echo "iptables $*"; }
            kill() { :; }; sleep() { :; }; wait() { :; }
            trap test_cleanup EXIT
            exit 7
        ''')
        self.assertEqual(result.returncode, 7, result.stderr)
        self.assertIn('-D OUTPUT -d 127.0.0.1 -p sctp --dport 36421 -j DROP', result.stdout)

    def test_absent_build_skips_but_present_build_requires_fixed_agent(self):
        helpers = self.relocated_helpers()
        code = f'source {shlex.quote(str(helpers))}; private_ric_phase'
        result = self.shell(code)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('SKIP private-RIC phase', result.stdout)
        (self.d / 'ric').mkdir(); (self.d / 'oai').mkdir()
        (self.d / 'oai/BUILD_INFO').write_text('patches: gnb-e2-no-ric\n')
        result = self.shell(code)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('requires gnb-e2-agent-robust', result.stdout)

    def test_first_pass_cannot_hide_later_phase_failure(self):
        script = (HERE / 'test-distros.sh').read_text()
        verdict, = [line for line in script.splitlines() if 'if [ "$RC" != 0 ] || ! grep' in line]
        self.log.write_text('RESULT PASS: NG Setup, scheduler, >=180 s alive with unreachable RIC, no UEs\n')
        for rc in (0, 1, 124, 137):
            result = self.shell('LOG=$1; RC=$2; img=fixture; FAILED=0; ' + verdict + '\necho "$FAILED"', self.log, rc)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.splitlines()[-1], '0' if rc == 0 else '1')

    def test_restart_signals_are_sent_to_all_processes_before_grace(self):
        result = self.shell('''
            kill() { echo "kill $*"; }; sleep() { echo "sleep $*"; }; wait() { :; }
            stop_pids TERM 5 101 102 103
        ''')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), ['kill -TERM 101 102 103', 'sleep 5', 'kill -KILL 101 102 103'])

    def test_private_phase_sequence_with_mock_processes(self):
        # Relocate fixed container paths into this fixture; do not execute the container entry point.
        helpers = self.relocated_helpers()
        ric = self.d / 'ric'; (ric / 'bin').mkdir(parents=True); (ric / 'share').mkdir()
        (ric / 'BUILD_INFO').write_text('patches=flexric-ric-e2-node-replace.patch\n')
        (ric / 'share/28_552_kpm_meas.txt').write_text('fixture')
        for name in ('nearRT-RIC', 'xapp_gtp_mac_rlc_pdcp_moni', 'xapp_kpm_moni'):
            path = ric / 'bin' / name; path.touch(); path.chmod(0o755)
        (self.d / 'oai').mkdir(); (self.d / 'oai/BUILD_INFO').write_text(self.info.read_text())
        result = self.shell(f'source {shlex.quote(str(helpers))}; ' + '''
            stdbuf() { :; }; kill() { return 0; }
            wait_gnb() { echo "delay $1"; }
            start_private_ric() { echo "ric $1"; RIC_PID=101; }
            start_private_xapps() { echo "xapps $1"; RAN_PID=102; KPM_PID=103; RAN_LOG=unused; KPM_LOG=unused; }
            stop_pids() { echo "stop $*"; }
            iptables() { echo "iptables $*"; }
            private_alive() { :; }; subscribed() { return 0; }; wait_private() { echo "hold $1"; }
            private_ric_phase
        ''')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual([x for x in lines if x.startswith('ric ')], [f'ric {i}' for i in range(6)])
        self.assertEqual([x for x in lines if x.startswith('xapps ')], [f'xapps {i}' for i in range(6)] + ['xapps restored'])
        self.assertEqual(lines.count('stop TERM 5 101 102 103'), 5)
        self.assertIn('delay 60', lines); self.assertIn('delay 150', lines)
        self.assertIn('iptables -w 2 -I OUTPUT -d 127.0.0.1 -p sctp --dport 36421 -j DROP', lines)
        self.assertIn('iptables -w 2 -D OUTPUT -d 127.0.0.1 -p sctp --dport 36421 -j DROP', lines)
        self.assertIn('hold 30', lines)       # restored subscriptions must hold for 30 s before PASS
        self.assertIn('RESULT PASS: private RIC: 5 restarts + blackhole', lines)

    def test_entrypoint_caps_total_runtime_below_twenty_minutes(self):
        script = (HERE / 'test-in-container.sh').read_text()
        self.assertIn('timeout --signal=TERM --kill-after=10s 1180s', script)
        self.assertIn('trap test_cleanup EXIT', script)

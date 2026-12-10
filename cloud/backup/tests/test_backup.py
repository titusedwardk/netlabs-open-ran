import copy
import datetime as dt
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'cloud/backup'))
sys.path.insert(0, str(ROOT / 'ran/site'))
import backup_mirror as site
import catalog
import mirror
import restore_check

TODAY = dt.date(2026, 10, 15)
NOW = dt.datetime(2026, 10, 15, 2, 5, tzinfo=site.EAT)
CONTENT = b'encrypted test fixture, not database contents'


def manifest(day='2026-10-15'):
    return {'schema': 1, 'day': day,
            'completed_at': dt.datetime.combine(dt.date.fromisoformat(day), dt.time(2, 5), site.EAT).timestamp(),
            'files': [{'name': n, 'size': len(CONTENT), 'sha256': hashlib.sha256(CONTENT).hexdigest()} for n in sorted(site.FILES)],
            'mongo': {'version': '8.3.7', 'databases': {'open5gs': {'subscribers': 2}, 'netlabs_messaging': {'messages': 3}}},
            'mysql': {'version': '8.0.41', 'tables': {'subscriber': 2}}}


class FakeClient:
    def __init__(self, days=None):
        self.days = days or ['2026-10-15']
        self.downloads = []
        self.fail = False

    def json(self, name):
        return {'schema': 1, 'days': self.days} if name == 'index.json' else manifest(name.split('/')[0])

    def download(self, name, path, entry):
        if self.fail:
            raise OSError('interrupted')
        self.downloads.append(name)
        path.write_bytes(CONTENT)


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'backup'
        self.root.mkdir()
        self.ram = Path(self.tmp.name) / 'ram'
        self.ram.mkdir()
        self.stage = self.root / '.pending-test'
        self.stage.mkdir()
        for name in catalog.FILES:
            (self.stage / name).write_bytes(CONTENT)
        for name in ['mongo.json', 'mongo-after.json']:
            (self.ram / name).write_text(json.dumps(manifest()['mongo']))
        for name in ['mysql.tsv', 'mysql-after.tsv']:
            (self.ram / name).write_text('subscriber\t2\n')
        (self.ram / 'mysql-version').write_text('8.0.41\n')
        (self.ram / 'started').write_text(str(time.time() - 5))

    def test_publish_and_prune_only_complete_days(self):
        for day in ['2026-10-01', '2026-10-02']:
            (self.root / day).mkdir()
            (self.root / day / 'manifest.json').write_text('{}')
        (self.root / 'operator-notes').mkdir()
        with patch.dict(os.environ, {'POD_UID': 'test'}):
            catalog.publish(self.root, self.ram, NOW)
        data = json.loads((self.root / '2026-10-15/manifest.json').read_text())
        site.validate_manifest(data, '2026-10-15')
        self.assertEqual(data['mysql']['tables'], {'subscriber': 2})
        self.assertEqual(data['mongo'], manifest()['mongo'])
        self.assertGreater(data['duration_seconds'], 0)
        self.assertEqual(json.loads((self.root / 'index.json').read_text())['days'], ['2026-10-02', '2026-10-15'])
        self.assertFalse((self.root / '2026-10-01').exists())
        self.assertTrue((self.root / 'operator-notes').exists())
        with self.assertRaises(ValueError):
            catalog.publish(self.root, self.ram, NOW)

    def test_counts_changed_never_publish(self):
        (self.ram / 'mysql-after.tsv').write_text('subscriber\t3\n')
        with self.assertRaises(ValueError):
            catalog.publish(self.root, self.ram, NOW)
        self.assertFalse((self.root / 'index.json').exists())
        self.assertFalse((self.root / '2026-10-15').exists())

    def test_missing_ciphertext_never_publish(self):
        (self.stage / catalog.FILES[0]).unlink()
        with self.assertRaises(FileNotFoundError):
            catalog.publish(self.root, self.ram, NOW)
        self.assertFalse((self.root / 'index.json').exists())


class SiteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'copies'
        self.status = Path(self.tmp.name) / 'status.json'
        self.client = FakeClient()

    def test_verify_missing_corrupt_and_no_false_freshness(self):
        site.sync(self.client, self.root, self.status, TODAY)
        self.assertEqual(len(self.client.downloads), 3)
        state = json.loads(self.status.read_text())
        self.assertEqual(state['bytes'], 3 * len(CONTENT))
        site.sync(self.client, self.root, self.status, TODAY + dt.timedelta(days=1))
        self.assertEqual(json.loads(self.status.read_text()), state)
        self.assertEqual(len(self.client.downloads), 3)
        (self.root / '2026-10-15' / sorted(site.FILES)[0]).write_bytes(b'bad')
        site.sync(self.client, self.root, self.status, TODAY)
        self.assertEqual(len(self.client.downloads), 4)

    def test_interrupted_run_preserves_last_success(self):
        site.sync(self.client, self.root, self.status, TODAY)
        old = self.status.read_text()
        self.client.days.append('2026-10-16')
        self.client.fail = True
        with self.assertRaises(OSError):
            site.sync(self.client, self.root, self.status, TODAY + dt.timedelta(days=1))
        self.assertEqual(self.status.read_text(), old)
        self.assertFalse((self.root / '2026-10-16/manifest.json').exists())

    def test_prune_boundary_and_symlinks(self):
        self.root.mkdir()
        for day in ['2026-09-15', '2026-09-16', '2026-10-15']:
            (self.root / day).mkdir()
        target = Path(self.tmp.name) / 'outside'
        target.mkdir()
        (target / 'keep').write_text('test')
        (self.root / '2026-09-01').symlink_to(target)
        (self.root / 'notes').mkdir()
        site.prune(self.root, TODAY)
        self.assertFalse((self.root / '2026-09-15').exists())
        self.assertTrue((self.root / '2026-09-16').exists())
        self.assertTrue((self.root / 'notes').exists())
        self.assertTrue((target / 'keep').exists())

    def test_index_rejects_traversal_duplicate_empty_future_invalid(self):
        for days in [[], ['../../etc'], ['2026-10-15'] * 2, ['2026-10-16'], ['2026-02-30']]:
            with self.subTest(days=days), self.assertRaises(ValueError):
                site.validate_index({'schema': 1, 'days': days}, TODAY)

    def test_manifest_rejects_unsafe_files_and_bad_hashes(self):
        for name in ['../bad.age', 'dump.sql', 'manifest.json', '/etc/passwd', 'https://other/a.age']:
            data = manifest()
            data['files'][0]['name'] = name
            with self.subTest(name=name), self.assertRaises(ValueError):
                site.validate_manifest(data, '2026-10-15')
        for key, value in [('size', -1), ('size', True), ('sha256', 'invalid')]:
            data = manifest()
            data['files'][0][key] = value
            with self.assertRaises(ValueError):
                site.validate_manifest(data, '2026-10-15')
        data = manifest()
        data['completed_at'] = float('nan')
        with self.assertRaises(ValueError):
            site.validate_manifest(data, '2026-10-15')

    def test_download_rejects_partial_and_wrong_checksum(self):
        import io
        client = object.__new__(site.Client)
        client.rate = 512 * 1024
        entry = manifest()['files'][0]
        path = Path(self.tmp.name) / entry['name']
        for content in [b'partial', b'x' * len(CONTENT), CONTENT + b'excess']:
            with patch.object(client, 'open', return_value=io.BytesIO(content)), patch.object(site.time, 'sleep'):
                with self.assertRaises(ValueError):
                    client.download('2026-10-15/' + entry['name'], path, entry)
            self.assertFalse(path.exists())
            self.assertFalse(path.with_name('.' + path.name + '.part').exists())

    def test_redirects_and_credential_urls_rejected(self):
        with self.assertRaises(ValueError):
            site.NoRedirect().redirect_request(None, None, None, None, None, None)
        for url in ['file:///tmp/data', 'http://user:pass@host', 'http://host/?token=abc']:
            with self.assertRaises(ValueError):
                site.validate_url(url)


class MirrorTests(unittest.TestCase):
    def test_only_published_allowed_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / '2026-10-15').mkdir()
            for name in ['index.json', '2026-10-15/manifest.json', '2026-10-15/test.age', '2026-10-15/plain.sql']:
                (root / name).write_text('fixture')
            for name in ['/index.json', '/2026-10-15/manifest.json', '/2026-10-15/test.age']:
                self.assertIsNotNone(mirror.allowed_path(root, name))
            for name in ['/', '/2026-10-15/', '/2026-10-15/plain.sql', '/../index.json', '/%2e%2e/index.json', '/.pending/test.age', '/index.json?x=1']:
                self.assertIsNone(mirror.allowed_path(root, name))
            (root / '2026-10-15/link.age').symlink_to(root / 'index.json')
            self.assertIsNone(mirror.allowed_path(root, '/2026-10-15/link.age'))
            (root / '2026-10-14').symlink_to(root / '2026-10-15')
            self.assertIsNone(mirror.allowed_path(root, '/2026-10-14/test.age'))

    def test_auth_and_methods(self):
        # Feed the real HTTP parser in memory: this suite also runs where sockets
        # are forbidden. No loopback listener or network access is required.
        import io
        from unittest.mock import Mock
        class Connection:
            def __init__(self, request):
                self.request = io.BytesIO(request)
                self.response = io.BytesIO()
            def makefile(self, *args):
                return self.request
            def sendall(self, data):
                self.response.write(data)
            def settimeout(self, value):
                pass
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'MIRROR_TOKEN': 'test-placeholder'}), patch.object(mirror, 'ROOT', Path(tmp)):
            (Path(tmp) / 'index.json').write_text('{"days":[]}')
            for method, auth, expected in [('GET', '', 401), ('GET', 'Bearer wrong', 401),
                                           ('POST', 'Bearer test-placeholder', 501),
                                           ('GET', 'Bearer test-placeholder', 200),
                                           ('HEAD', 'Bearer test-placeholder', 200)]:
                request = (method+' /index.json HTTP/1.0\r\nAuthorization: '+auth+'\r\n\r\n').encode()
                connection = Connection(request)
                mirror.Handler(connection, ('127.0.0.1', 0), Mock())
                response = connection.response.getvalue()
                self.assertEqual(int(response.split(b' ', 2)[1]), expected)
                body = response.split(b'\r\n\r\n', 1)[1]
                if method == 'HEAD':
                    self.assertEqual(body, b'')
                elif expected == 200:
                    self.assertEqual(json.loads(body), {'days': []})



class RestoreTests(unittest.TestCase):
    def test_missing_extra_and_changed_counts_fail(self):
        data = manifest()
        mongo = copy.deepcopy(data['mongo'])
        self.assertTrue(all(row[3] for row in restore_check.compare(data, mongo, {'subscriber': 2})))
        mongo['databases']['open5gs']['subscribers'] = 1
        rows = restore_check.compare(data, mongo, {'unexpected': 0})
        self.assertTrue(all(not row[3] for row in rows if row[0] != 'netlabs_messaging.messages'))

    def test_scratch_isolation(self):
        with self.assertRaises(ValueError):
            restore_check.scratch_resources('ims')
        resources = restore_check.scratch_resources('backup-check-0123456789abcdef')['items']
        self.assertEqual(resources[0]['spec']['egress'], [])
        for pod in resources[1:]:
            self.assertFalse(pod['spec']['automountServiceAccountToken'])
            self.assertEqual(pod['spec']['nodeSelector']['kubernetes.io/hostname'], 'control-plane')
            self.assertTrue(all(v['emptyDir']['medium'] == 'Memory' for v in pod['spec']['volumes']))


if __name__ == '__main__':
    unittest.main()


class ManifestTests(unittest.TestCase):
    def test_cronjob_and_mirror_contract(self):
        import yaml
        docs = {d['kind']: d for d in yaml.safe_load_all((ROOT / 'cloud/backup/backup.yaml').read_text()) if d}
        cron = docs['CronJob']['spec']
        self.assertEqual((cron['schedule'], cron['timeZone'], cron['concurrencyPolicy']), ('0 2 * * *', 'Etc/UTC', 'Forbid'))
        pod = cron['jobTemplate']['spec']['template']['spec']
        self.assertEqual(pod['nodeSelector'], {'kubernetes.io/hostname': 'control-plane'})
        self.assertTrue(any(t['key'] == 'node-role.kubernetes.io/control-plane' for t in pod['tolerations']))
        self.assertEqual(next(v for v in pod['volumes'] if v['name'] == 'ram')['emptyDir']['medium'], 'Memory')
        self.assertIn('activeDeadlineSeconds', cron['jobTemplate']['spec'])
        for c in pod['initContainers'] + pod['containers']:
            if ':' not in c['image'] or c['image'].endswith(':latest'):
                self.fail('unpinned image ' + c['image'])
        for e in next(c for c in pod['initContainers'] if c['name'] == 'mysql')['env']:
            self.assertNotIn('value', e if e['name'] == 'MYSQL_PWD' else {})
            if 'valueFrom' in e:
                self.assertTrue(e['valueFrom']['secretKeyRef']['optional'])
        svc = docs['Service']
        self.assertEqual((svc['metadata']['annotations']['metallb.universe.tf/loadBalancerIPs'], svc['spec']['ports'][0]['port']), ('10.10.0.248', 8088))

    def test_deploy_requires_recipient_and_never_defaults_credentials(self):
        text = (ROOT / 'cloud/backup/deploy.sh').read_text()
        self.assertIn('--recipient must be an age X25519 public recipient', text)
        self.assertNotIn('MYSQL_PASSWORD', text)

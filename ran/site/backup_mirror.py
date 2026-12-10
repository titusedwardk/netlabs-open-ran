#!/usr/bin/env python3
"""Bounded, checksum-verified backup downloads; standard library only."""
import argparse
import datetime as dt
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import time
import urllib.parse
import urllib.request

FILES = {'open5gs.archive.gz.age', 'netlabs_messaging.archive.gz.age', 'pyhss.sql.age'}
EAT = dt.timezone.utc


def day_name(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise ValueError('invalid backup day')
    return dt.date.fromisoformat(value)


def validate_index(data, today):
    days = data.get('days')
    if data.get('schema') != 1 or not isinstance(days, list) or not days or len(days) > 30:
        raise ValueError('invalid or empty backup index')
    if any(day_name(day) > today for day in days) or len(set(days)) != len(days):
        raise ValueError('invalid backup index days')
    return sorted(days)


def validate_manifest(data, day):
    date = day_name(day)
    if data.get('schema') != 1 or data.get('day') != day:
        raise ValueError('manifest day/schema mismatch')
    completed = data.get('completed_at')
    if not isinstance(completed, (int, float)) or not math.isfinite(completed):
        raise ValueError('invalid completion timestamp')
    if dt.datetime.fromtimestamp(completed, EAT).date() != date:
        raise ValueError('completion timestamp disagrees with day')
    files = data.get('files')
    if not isinstance(files, list) or len(files) != len(FILES):
        raise ValueError('invalid file list')
    if {f.get('name') for f in files} != FILES:
        raise ValueError('only the three expected .age files are accepted')
    for entry in files:
        if type(entry.get('size')) is not int or not 0 < entry['size'] <= 8 * 1024**3:
            raise ValueError('invalid encrypted file size')
        if not re.fullmatch(r'[0-9a-f]{64}', entry.get('sha256', '')):
            raise ValueError('invalid checksum')
    return files


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(128 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def verified(path, entry):
    return (not path.is_symlink() and path.is_file() and path.stat().st_size == entry['size']
            and digest(path) == entry['sha256'])


def atomic_json(path, data):
    path = Path(path)
    tmp = path.with_name('.' + path.name + '.tmp')
    # Never follow a stale or malicious temporary symlink.
    tmp.unlink(missing_ok=True)
    with tmp.open('x') as f:
        json.dump(data, f, sort_keys=True)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)


def prune(root, today, days=30):
    for path in Path(root).iterdir():
        try:
            old = day_name(path.name) < today - dt.timedelta(days=days - 1)
        except ValueError:
            continue
        if old and path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError('mirror redirects are forbidden')


def validate_url(url):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError('expected HTTP(S) mirror URL without credentials, query or fragment')
    return url.rstrip('/')


class Client:
    def __init__(self, url, token_file, rate=512 * 1024):
        self.rate = rate  # bytes/s; the operator restore check passes a higher value
        self.url = validate_url(url)
        path = Path(token_file)
        st = path.stat()
        if path.is_symlink() or st.st_mode & 0o077:
            raise ValueError('token file must not be a symlink and must have mode 0600 or 0400')
        self.token = path.read_text().strip()
        if not re.fullmatch(r'[A-Za-z0-9_-]{32,128}', self.token):
            raise ValueError('invalid mirror token')
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def open(self, name):
        if name != 'index.json' and not re.fullmatch(
                r'\d{4}-\d{2}-\d{2}/(?:manifest\.json|[A-Za-z0-9_.-]+\.age)', name):
            raise ValueError('unsafe download path')
        if '..' in name:
            raise ValueError('unsafe download path')
        req = urllib.request.Request(self.url + '/' + name, headers={'Authorization': 'Bearer ' + self.token})
        return self.opener.open(req, timeout=30)

    def json(self, name):
        with self.open(name) as response:
            data = response.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024:
            raise ValueError('oversized metadata')
        return json.loads(data)

    def download(self, name, path, entry):
        tmp = path.with_name('.' + path.name + '.part')
        tmp.unlink(missing_ok=True)
        try:
            with self.open(name) as response, tmp.open('xb') as f:
                size = 0
                start = time.monotonic()
                while True:
                    block = response.read(128 * 1024)
                    if not block:
                        break
                    size += len(block)
                    if size > entry['size']:
                        raise ValueError('download exceeds declared size')
                    f.write(block)
                    # Keep the tunnel available to radio traffic as well as limiting CPU/IO in systemd.
                    time.sleep(max(0, size / self.rate - (time.monotonic() - start)))
                f.flush()
                os.fsync(f.fileno())
            if not verified(tmp, entry):
                raise ValueError('encrypted file checksum/size mismatch')
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def fetch_day(client, root, day):
    day_name(day)
    manifest = client.json(day + '/manifest.json')
    files = validate_manifest(manifest, day)
    folder = Path(root) / day
    if folder.is_symlink():
        raise ValueError('symlink backup directory')
    folder.mkdir(parents=True, exist_ok=True)
    # A marker is written only after every encrypted file verifies.
    (folder / 'manifest.json').unlink(missing_ok=True)
    for entry in files:
        path = folder / entry['name']
        if not verified(path, entry):
            client.download(day + '/' + entry['name'], path, entry)
    atomic_json(folder / 'manifest.json', manifest)
    return manifest


def sync(client, root, status, today=None):
    today = today or dt.datetime.now(EAT).date()
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    if root.is_symlink():
        raise ValueError('symlink backup root')
    with (root / '.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        days = validate_index(client.json('index.json'), today)
        recent = [day for day in days if day_name(day) >= today - dt.timedelta(days=29)]
        if not recent:
            raise ValueError('no recent backups available')
        manifests = [fetch_day(client, root, day) for day in recent]
        prune(root, today)
        total = sum(p.stat().st_size for d in root.iterdir() if d.is_dir() and not d.is_symlink()
                    for p in d.glob('*.age') if p.is_file() and not p.is_symlink())
        # Use the backup's completion time: fetching the same old day must not hide a stale source.
        atomic_json(status, {'last_success_timestamp_seconds': max(m['completed_at'] for m in manifests), 'bytes': total})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='/etc/netlabs5g/backup-mirror.json')
    args = parser.parse_args()
    config = json.loads(Path(args.config).read_text())
    try:
        sync(Client(config['url'], config['token_file']), '/var/lib/netlabs5g/backups', '/var/lib/netlabs5g/backup-status.json')
    except Exception:
        # No URLs, headers, token contents or response bodies in the journal.
        raise SystemExit('backup mirror failed; check tunnel, credentials, space and source integrity')

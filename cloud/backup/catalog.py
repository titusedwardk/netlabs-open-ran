#!/usr/bin/env python3
"""Publish complete encrypted days; shared validation for the HTTP mirror."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import time

FILES = ('open5gs.archive.gz.age', 'netlabs_messaging.archive.gz.age', 'pyhss.sql.age')


def day_name(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise ValueError('invalid day')
    return dt.date.fromisoformat(value)


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def atomic_json(path, data):
    path = Path(path)
    tmp = path.with_name('.' + path.name + '.tmp')
    with open(tmp, 'w') as f:
        json.dump(data, f, sort_keys=True)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)


def prune(root, today, days):
    for path in Path(root).iterdir():
        try:
            old = day_name(path.name) < today - dt.timedelta(days=days - 1)
        except ValueError:
            continue
        if old and path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)


def publish(root, ram, now=None):
    root, ram = Path(root), Path(ram)
    now = now or dt.datetime.now(dt.timezone.utc)
    day = now.date().isoformat()
    stage = root / ('.pending-' + os.environ.get('POD_UID', 'test'))
    # A retry never replaces a published day's immutable files.
    if (root / day).exists():
        raise ValueError('day already published')
    mongo = json.loads((ram / 'mongo.json').read_text())
    after = json.loads((ram / 'mongo-after.json').read_text())
    if mongo != after or (ram / 'mysql.tsv').read_bytes() != (ram / 'mysql-after.tsv').read_bytes():
        raise ValueError('database counts changed during backup; retry in a quiet window')
    tables = {}
    for line in (ram / 'mysql.tsv').read_text().splitlines():
        name, count = line.split('\t')
        tables[name] = int(count)
    if not tables or 'subscribers' not in mongo['databases']['open5gs'] or not mongo.get('version'):
        raise ValueError('missing database tables/subscribers or unsupported MongoDB version')
    files = [{'name': n, 'size': (stage / n).stat().st_size, 'sha256': digest(stage / n)} for n in FILES]
    if any(f['size'] == 0 for f in files):
        raise ValueError('empty encrypted file')
    manifest = {'schema': 1, 'day': day, 'completed_at': now.timestamp(), 'files': files,
                'mongo': mongo, 'mysql': {'version': (ram / 'mysql-version').read_text().strip(), 'tables': tables},
                'duration_seconds': round(time.time() - float((ram / 'started').read_text()), 3)}
    atomic_json(stage / 'manifest.json', manifest)
    stage.rename(root / day)
    # Publish the reduced index before pruning, so readers never see a partially written catalogue.
    cutoff = now.date() - dt.timedelta(days=13)
    days = []
    for path in sorted(root.iterdir()):
        try:
            date = day_name(path.name)
        except ValueError:
            continue
        if date >= cutoff and path.is_dir() and not path.is_symlink() and (path / 'manifest.json').is_file():
            days.append(path.name)
    atomic_json(root / 'index.json', {'schema': 1, 'days': days})
    prune(root, now.date(), 14)
    for path in root.glob('.pending-*'):
        if path.is_dir() and not path.is_symlink() and time.time() - path.stat().st_mtime > 86400:
            shutil.rmtree(path)


if __name__ == '__main__':
    publish('/backup', '/ram')

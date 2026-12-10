#!/usr/bin/env python3
"""Sweep a loopback rfsim channel, saving fresh MAC snapshots and filtered BLER.

No modem is launched. Refuse non-rfsim processes. Restore the original noise
even after an incomplete sweep. Outputs are exclusive and contain no SIM keys.
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import re
import socket
import time


ROW = re.compile(r'UE ([0-9a-fA-F]{4}): ([du])lsch_rounds ([0-9/]+), '
                 r'[du]lsch_errors (\d+), .*?BLER ([0-9.]+) MCS \((\d+)\) (\d+)')


def parse_stats(text):
    rows = []
    for rnti, direction, rounds, errors, bler, table, mcs in ROW.findall(text):
        rows.append(dict(rnti=rnti, direction='DL' if direction == 'd' else 'UL',
                         rounds=[int(x) for x in rounds.split('/')], errors=int(errors),
                         bler=float(bler), mcs_table=int(table), mcs=int(mcs)))
    if len(rows) != 2 or {x['direction'] for x in rows} != {'DL', 'UL'} or len({x['rnti'] for x in rows}) != 1:
        raise ValueError('expected exactly one UE with both MAC directions')
    return rows


def require_rfsim_pair():
    wanted = {'nr-softmodem': 'gnb.conf', 'nr-uesoftmodem': 'ue.conf'}
    found = set()
    directory = Path.home() / 'ch04-rfsim-channel'
    for proc in Path('/proc').iterdir():
        if not proc.name.isdigit():
            continue
        try:
            args = (proc / 'cmdline').read_bytes().decode().rstrip('\0').split('\0')
        except (OSError, UnicodeError):
            continue
        if not args or Path(args[0]).name not in wanted:
            continue
        name = Path(args[0]).name
        if '--rfsim' not in args or '-O' not in args:
            raise ValueError('a hardware or unidentified modem is running; stop sweep')
        config_index = args.index('-O') + 1
        if config_index >= len(args) or args[config_index] != str(directory / wanted[name]):
            raise ValueError('modem is not the prepared channel experiment')
        if name in found:
            raise ValueError('multiple modems of one role are running')
        found.add(name)
    if found != set(wanted):
        raise ValueError('prepared simulator pair is not running or /proc is unreadable')


class Control:
    def __init__(self, port):
        self.sock = socket.create_connection(('127.0.0.1', port), timeout=5)
        self.sock.settimeout(0.25)
        self.command('')

    def command(self, line):
        self.sock.sendall((line + '\n').encode())
        data = bytearray()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            try:
                chunk = self.sock.recv(65536)
                if not chunk:
                    raise ValueError('telnet connection closed')
                data.extend(chunk)
                # OAI's prompts end in >; strip negotiation and ANSI for parsing.
                if re.search(rb'softmodem[^\r\n>]*>\s*$', data):
                    break
            except socket.timeout:
                continue
        else:
            raise ValueError('telnet prompt timeout; retain partial evidence')
        text = data.decode(errors='replace')
        text = re.sub(r'\x1b\[[0-9;]*[A-Za-z]', '', text)
        if 'ERROR' in text or 'not found' in text.lower() or 'not implemented' in text:
            raise ValueError('telnet rejected command: ' + line)
        return text

    def close(self):
        self.sock.close()


def model_state(text, name):
    match = re.search(r'model (\d+) ' + re.escape(name) + r' type AWGN:(.*?)(?=model \d+ |softmodem|\Z)', text, re.S)
    if not match:
        raise ValueError('named AWGN model not found in current channel list')
    noise = re.search(r'noise:\s*(-?\d+(?:\.\d+)?)', match[2])
    if not noise:
        raise ValueError('current channel has no noise readback')
    return int(match[1]), float(noise[1])


def snapshot(path, previous=None):
    for _ in range(30):
        before = path.stat()
        text = path.read_text(errors='replace')
        after = path.stat()
        stamp = (after.st_mtime_ns, after.st_size)
        if (before.st_mtime_ns, before.st_size) == stamp and stamp != previous:
            try:
                return stamp, text, parse_stats(text)
            except ValueError:
                pass  # The writer rewinds/truncates its snapshot; retry a partial read.
        time.sleep(0.2)
    raise ValueError('no new complete single-UE MAC snapshot; check stats thread')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--direction', choices=['DL', 'UL'], default='DL')
    parser.add_argument('--stats', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    steps = [float(x) for x in os.environ['RFSIM_NOISE_STEPS'].split()]
    settle, samples = float(os.environ['RFSIM_SETTLE_SECONDS']), int(os.environ['RFSIM_SAMPLES'])
    if not steps or any(not math.isfinite(x) or not -100 <= x <= 0 for x in steps):
        raise ValueError('noise steps must be finite values from -100 to 0')
    if not 1 <= settle <= 60 or not 2 <= samples <= 60:
        raise ValueError('settle must be 1..60 s and samples 2..60')
    require_rfsim_pair()
    # A changed file in some other build directory is not this gNB's snapshot.
    stats = args.stats.resolve()
    if stats != (Path(os.environ['OAI_BUILD']) / 'nrMAC_stats.log').resolve():
        raise ValueError('stats must be OAI_BUILD/nrMAC_stats.log')
    os.umask(0o077)
    args.out.mkdir(mode=0o700)
    model = 'rfsimu_channel_enB0' if args.direction == 'DL' else 'rfsimu_channel_ue0'
    port = 9091 if args.direction == 'DL' else 9090
    control = None
    original = None
    ok = False
    try:
        control = Control(port)
        current = control.command('channelmod show current')
        (args.out / 'channel-before.txt').write_text(current)
        index, original = model_state(current, model)
        with (args.out / 'samples.csv').open('x', newline='') as stream:
            fields = ['point', 'sample', 'utc', 'noise_power_dB', 'direction', 'rnti',
                      'mcs_table', 'mcs', 'bler', 'rounds', 'errors']
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            previous = None
            for point, value in enumerate(steps):
                require_rfsim_pair()
                reply = control.command(f'channelmod modify {index} noise_power_dB {value}')
                current = control.command('channelmod show current')
                (args.out / f'point-{point:02d}-control.txt').write_text(reply + current)
                seen_index, actual = model_state(current, model)
                if seen_index != index or abs(actual - value) > 1e-6:
                    raise ValueError('noise change failed readback')
                time.sleep(settle)
                first = None
                for sample in range(samples):
                    previous, text, rows = snapshot(stats, previous)
                    (args.out / f'point-{point:02d}-sample-{sample:02d}.txt').write_text(text)
                    selected = next(x for x in rows if x['direction'] == args.direction)
                    if first is None:
                        first = selected
                    if selected['rnti'] != first['rnti'] or any(
                            a < b for a, b in zip(selected['rounds'], first['rounds'])):
                        raise ValueError('UE changed or counters reset during point')
                    for row in rows:
                        writer.writerow(dict(row, point=point, sample=sample,
                                             utc=dt.datetime.now(dt.timezone.utc).isoformat(), noise_power_dB=value))
                    stream.flush()
                    time.sleep(1)
                if selected['rounds'][0] <= first['rounds'][0]:
                    raise ValueError('no scheduled blocks in tested direction; traffic gate failed')
        ok = True
    finally:
        try:
            if control and original is not None:
                control.command(f'channelmod modify {index} noise_power_dB {original}')
                restored = control.command('channelmod show current')
                (args.out / 'channel-restored.txt').write_text(restored)
                restored_index, value = model_state(restored, model)
                if restored_index != index or abs(value - original) > 1e-6:
                    raise ValueError('original noise not restored; stop this simulator pair')
            elif control:
                ok = False
        except BaseException:
            ok = False
            raise
        finally:
            if control:
                control.close()
            (args.out / ('COMPLETE' if ok else 'INCOMPLETE')).write_text(
                'measurement and restore passed\n' if ok else 'retain evidence; investigate failure\n')
            paths = sorted(p for p in args.out.iterdir() if p.is_file() and p.name != 'SHA256SUMS')
            (args.out / 'SHA256SUMS').write_text(''.join(
                hashlib.sha256(p.read_bytes()).hexdigest() + '  ' + p.name + '\n' for p in paths))
    print('PASS: sweep recorded fresh MCS/BLER samples and restored original noise')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit('STOP: ' + str(error))

#!/usr/bin/env python3
"""Receive-only survey and offline spectrum/occupancy analysis. Python 3 + NumPy.

Native CSV: date,time,low_Hz,high_Hz,step_Hz,samples,dB,... (rtl_power,
hackrf_sweep, compatible soapy_power). Headerless native power is labelled
native_db: it is NOT assumed to be calibrated dBm. Long CSV has the header
timestamp,frequency_hz,bin_hz,power_db,unit. An optional noise_floor_db column
preserves per-tuning floor estimates on reload. Never mix gain/settings or units.
Raw files: TIMESTAMP_fc2164850000.cf32 or .cs16; little-endian interleaved IQ,
cf32 = float32 I,Q, cs16 = signed int16 I,Q divided by --iq-full-scale.
Same TIMESTAMP across centres means one observation. Raw --sample-rate is
mandatory. PSD uses non-overlapping Hann-windowed FFTs, linear averaging,
and units dBFS/Hz relative to unit complex power. No antenna calibration.

Unknown bins are never quiet. Occupancy is the percentage of OBSERVED epochs
above each source chunk's 10th-percentile floor + --threshold-db. It is sampled
occupancy, not continuous monitoring. Missing epochs are not zero power.
All candidates include --guard-hz on EACH side of --channel-hz. FDD candidates
also require measured quiet UL bins at --ul-offset-hz. Ranking never grants
permission to transmit. No TX API is used. Outputs refuse to overwrite files.
"""
import argparse
import csv
from datetime import datetime, timezone
from html import escape
import math
from pathlib import Path
import re
import sys
import tempfile

import numpy as np


LONG = ['timestamp', 'frequency_hz', 'bin_hz', 'power_db', 'unit']
CAPTURE = LONG + ['noise_floor_db']


def db(x):
    return 10 * np.log10(np.maximum(x, 1e-300))


def epoch(s, seconds):
    try:
        t = datetime.fromisoformat(s.strip().replace('Z', '+00:00'))
        # Native files with no zone must have been recorded in UTC by the operator.
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
        return str(math.floor(t.timestamp() / seconds))
    except ValueError:
        return s.strip()  # Opaque labels are allowed in long CSV fixtures.


def psd(x, fs, nfft, averages):
    n = min(len(x) // nfft, averages)
    if n == 0:
        raise ValueError('capture shorter than one FFT')
    w = np.hanning(nfft)
    z = x[:n * nfft].reshape(n, nfft)
    # Do not subtract DC: it is evidence, masked explicitly below if requested.
    p = np.mean(abs(np.fft.fft(z * w, axis=1)) ** 2, axis=0) / (fs * np.sum(w * w))
    return np.fft.fftshift(db(p))


def chunk(key, freq, width, power, unit, dc_hz=0, centre=None, floor=None):
    freq, power = np.asarray(freq, float), np.asarray(power, float)
    if freq.ndim != 1 or power.shape != freq.shape or not len(freq):
        raise ValueError('invalid frequency/power arrays')
    valid = np.isfinite(power)
    if dc_hz and centre is not None:
        valid &= abs(freq - centre) > dc_hz
    if not np.any(valid):
        raise ValueError('chunk has no finite unmasked bins')
    if not math.isfinite(width) or width <= 0 or not np.all(np.isfinite(freq)):
        raise ValueError('invalid bin geometry')
    floor = float(np.percentile(power[valid], 10)) if floor is None else float(floor)
    if not math.isfinite(floor):
        raise ValueError('non-finite noise floor')
    return (key, freq[valid], float(width), power[valid], floor, unit)


def read_csv(path, a):
    with path.open(newline='') as f:
        rows = [r for r in csv.reader(f) if r and not r[0].lstrip().startswith('#')]
    if not rows:
        raise ValueError(f'{path}: empty CSV')
    header = [v.strip() for v in rows[0]]
    chunks = []
    if set(LONG).issubset(header):
        groups = {}
        for row in rows[1:]:
            if len(row) != len(header):
                raise ValueError(f'{path}: long CSV row length differs from header')
            r = dict(zip(header, row))
            key = str(path) if a.file_as_snapshot else epoch(r['timestamp'], a.time_bin_seconds)
            w = float(r['bin_hz'])
            floor = float(r['noise_floor_db']) if r.get('noise_floor_db') else None
            if not r['unit'].strip():
                raise ValueError(f'{path}: power unit must not be empty')
            groups.setdefault((key, w, r['unit'], floor), []).append((float(r['frequency_hz']), float(r['power_db'])))
        for (key, w, unit, floor), pairs in groups.items():
            f, p = np.array(pairs).T
            chunks.append(chunk(key, f, w, p, unit, floor=floor))
    else:
        for line, r in enumerate(rows, 1):
            try:
                lo, hi, w = map(float, r[2:5])
                p = np.array([float(v) for v in r[6:] if v.strip()])
                if not all(math.isfinite(v) for v in (lo, hi, w)) or len(p) == 0 or w <= 0 or abs((hi - lo) - len(p) * w) > max(w * .02, 2):
                    raise ValueError('high-low must equal number of bins times step')
                key = str(path) if a.file_as_snapshot else epoch(r[0].strip() + 'T' + r[1].strip(), a.time_bin_seconds)
                chunks.append(chunk(key, lo + (np.arange(len(p)) + .5) * w, w, p, 'native_db'))
            except (ValueError, IndexError) as e:
                raise ValueError(f'{path}:{line}: unsupported CSV row: {e}') from e
    return chunks


def read_raw(path, a):
    m = re.search(r'(?:^|_)fc([0-9]+)(?:_|\.)', path.name)
    if not m or not a.sample_rate:
        raise ValueError(f'{path}: raw input needs _fcINTEGER_HZ and --sample-rate')
    fc = float(m[1])
    dtype = '<f4' if path.suffix == '.cf32' else '<i2'
    itemsize = np.dtype(dtype).itemsize
    if path.stat().st_size % (2 * itemsize):
        raise ValueError(f'{path}: truncated I/Q pair')
    raw = np.fromfile(path, dtype=dtype, count=2 * a.nfft * a.averages).astype(np.float64)
    if path.suffix == '.cs16':
        raw /= a.iq_full_scale
    if not np.all(np.isfinite(raw)):
        raise ValueError(f'{path}: non-finite raw sample')
    if np.any(abs(raw) >= .999):
        raise ValueError(f'{path.name}: full-scale samples; reject capture and review gain/scaling')
    if not np.any(raw):
        raise ValueError(f'{path.name}: all-zero samples; cannot establish a noise floor')
    x = raw[0::2] + 1j * raw[1::2]
    p = psd(x, a.sample_rate, a.nfft, a.averages)
    f = fc + np.fft.fftshift(np.fft.fftfreq(a.nfft, 1 / a.sample_rate))
    keep = abs(f - fc) < a.usable_fraction * a.sample_rate / 2
    key = path.name[:m.start()] or path.stem
    return [chunk(key, f[keep], a.sample_rate / a.nfft, p[keep], 'dBFS/Hz', a.dc_mask_hz, fc)]


def live(a):
    try:
        import SoapySDR as s
    except ImportError as e:
        raise ValueError('SoapySDR Python module unavailable; use --input instead') from e
    if not (a.start_hz is not None and a.stop_hz is not None and a.sample_rate and a.gain is not None):
        raise ValueError('--soapy needs --start-hz, --stop-hz, --sample-rate, --gain')
    if a.start_hz >= a.stop_hz:
        raise ValueError('start must be below stop')
    d = s.Device(a.device)
    stream = None
    result = []
    try:
        d.setSampleRate(s.SOAPY_SDR_RX, a.channel, a.sample_rate)
        fs = float(d.getSampleRate(s.SOAPY_SDR_RX, a.channel))
        if abs(fs - a.sample_rate) > 1:
            raise ValueError(f'device coerced sample rate to {fs}; use that rate explicitly')
        if a.antenna:
            d.setAntenna(s.SOAPY_SDR_RX, a.channel, a.antenna)
        # Explicitly request a filter setting: an inherited narrow filter can
        # otherwise make its rejected frequencies appear to be quiet spectrum.
        requested_bw = a.bandwidth_hz or fs
        d.setBandwidth(s.SOAPY_SDR_RX, a.channel, requested_bw)
        bw = float(d.getBandwidth(s.SOAPY_SDR_RX, a.channel))
        if not math.isfinite(bw) or bw <= 0:
            raise ValueError('driver must report positive RX bandwidth; use another capture path')
        usable_hz = min(a.usable_fraction * fs, .8 * bw)
        if usable_hz <= .5 * fs + 2 * a.dc_mask_hz:
            raise ValueError('RX filter too narrow for overlap/DC coverage; choose a wider filter or lower sample rate')
        print(f'RX bandwidth reported by driver: {bw:g} Hz; retained span: {usable_hz:g} Hz', file=sys.stderr)
        if d.hasGainMode(s.SOAPY_SDR_RX, a.channel):
            d.setGainMode(s.SOAPY_SDR_RX, a.channel, False)
        d.setGain(s.SOAPY_SDR_RX, a.channel, a.gain)
        print(f'RX gain reported by driver: {d.getGain(s.SOAPY_SDR_RX, a.channel):g} dB', file=sys.stderr)
        stream = d.setupStream(s.SOAPY_SDR_RX, s.SOAPY_SDR_CF32, [a.channel])
        # Adjacent usable half-spans must reach PAST each tuning centre to
        # fill its masked DC notch. A half-rate step cannot do that when only
        # 80% of the sample-rate span is retained; use a quarter-rate step.
        step = fs * .25
        centres = np.arange(a.start_hz - step / 2, a.stop_hz + step / 2 + step * .01, step)
        key = datetime.now(timezone.utc).isoformat()
        buf = np.empty(min(65536, a.nfft * a.averages), np.complex64)
        def receive(n):
            pieces, got = [], 0
            while got < n:
                count = min(len(buf), n - got)
                r = d.readStream(stream, [buf], count, timeoutUs=1000000)
                if r.ret <= 0:
                    raise ValueError(f'RX stream error {r.ret}; reject this sweep')
                pieces.append(buf[:r.ret].copy())
                got += r.ret
            return np.concatenate(pieces)
        for fc in centres:
            d.setFrequency(s.SOAPY_SDR_RX, a.channel, float(fc))
            actual = float(d.getFrequency(s.SOAPY_SDR_RX, a.channel))
            rc = d.activateStream(stream)
            if rc != 0:
                raise ValueError(f'RX activation failed: {rc}')
            try:
                receive(max(1, int(a.settle_seconds * fs)))
                x = receive(a.nfft * a.averages)
            finally:
                d.deactivateStream(stream)
            if np.any(abs(x.real) >= .999) or np.any(abs(x.imag) >= .999):
                raise ValueError('full-scale samples: lower gain and repeat')
            if not np.all(np.isfinite(x)) or not np.any(x):
                raise ValueError('non-finite or all-zero RX samples: reject this sweep')
            p = psd(x, fs, a.nfft, a.averages)
            f = actual + np.fft.fftshift(np.fft.fftfreq(a.nfft, 1 / fs))
            half_bin = fs / a.nfft / 2
            # FFT coordinates are bin centres. Retain bins intersecting an
            # edge, including the one centred exactly at stop, so its lower
            # half is not mistaken for missing coverage of the requested span.
            keep = (abs(f - actual) < usable_hz / 2) & (f + half_bin > a.start_hz) & (f - half_bin < a.stop_hz)
            result.append(chunk(key, f[keep], fs / a.nfft, p[keep], 'dBFS/Hz', a.dc_mask_hz, actual))
    finally:
        if stream is not None:
            d.closeStream(stream)
    return result


def aggregate(chunks, a):
    units = {c[5] for c in chunks}
    if len(units) != 1:
        raise ValueError('mixed power units: analyse separately: ' + ', '.join(sorted(units)))
    # Keep all bin fragments for each epoch. Coverage is union length, not
    # sample count; duplicate overlapping tunings must not fill an unknown gap.
    cells = {}
    for key, freq, width, power, floor, unit in chunks:
        for f, p in zip(freq, power):
            left, right = f - width / 2, f + width / 2
            first, last = math.floor(left / a.bin_hz), math.ceil(right / a.bin_hz)
            if last - first > 100000:
                raise ValueError('input bins too wide for output grid')
            for k in range(first, last):
                l, r = max(left, k * a.bin_hz), min(right, (k + 1) * a.bin_hz)
                if r - l <= a.bin_hz * 1e-9:
                    continue
                cells.setdefault((key, k), []).append((l, r, p, floor))
    per_bin = {}
    for (key, k), pieces in cells.items():
        pieces.sort()
        cover, end = 0., k * a.bin_hz
        for l, r, _, _ in pieces:
            cover += max(0., r - max(l, end))
            end = max(end, r)
        if cover < .999 * a.bin_hz:
            continue  # partial coverage does not pass a quiet-bin gate
        weights = np.array([r - l for l, r, _, _ in pieces])
        powers = np.array([p for _, _, p, _ in pieces])
        floors = np.array([n for _, _, _, n in pieces])
        mean = float(db(np.average(10 ** (powers / 10), weights=weights)))
        nf = float(db(np.average(10 ** (floors / 10), weights=weights)))
        excess = float(np.max(powers - floors))
        per_bin.setdefault(k, []).append((mean, float(max(powers)), nf, excess, excess > a.threshold_db))
    rows = []
    for k, observations in sorted(per_bin.items()):
        v = np.asarray(observations)
        rows.append(dict(frequency_hz=(k + .5) * a.bin_hz, bin_hz=a.bin_hz,
                         observations=len(v), occupancy_pct=float(v[:, 4].mean() * 100),
                         mean_db=float(db(np.mean(10 ** (v[:, 0] / 10)))), max_db=float(max(v[:, 1])),
                         noise_floor_db=float(db(np.mean(10 ** (v[:, 2] / 10)))), max_excess_db=float(max(v[:, 3])), unit=next(iter(units))))
    if not rows:
        raise ValueError('no fully covered output bins; check --bin-hz and capture coverage')
    return rows


def candidates(rows, a):
    lookup = {round(r['frequency_hz'] / a.bin_hz - .5): r for r in rows}
    def quiet(r):
        return r is not None and r['observations'] >= a.min_observations and r['occupancy_pct'] <= a.max_occupancy_pct
    keys = []
    shift = int(round(a.ul_offset_hz / a.bin_hz))
    if abs(shift * a.bin_hz - a.ul_offset_hz) > .01:
        raise ValueError('--ul-offset-hz must be an integer multiple of --bin-hz')
    for k, r in sorted(lookup.items()):
        lo, hi = k * a.bin_hz, (k + 1) * a.bin_hz
        if a.dl_start_hz is not None and lo < a.dl_start_hz:
            continue
        if a.dl_stop_hz is not None and hi > a.dl_stop_hz:
            continue
        if quiet(r) and quiet(lookup.get(k + shift)):
            keys.append(k)
    runs = []
    for k in keys:
        if not runs or k != runs[-1][-1] + 1:
            runs.append([])
        runs[-1].append(k)
    found = []
    required = a.channel_hz + 2 * a.guard_hz
    for run in runs:
        lo, hi = run[0] * a.bin_hz, (run[-1] + 1) * a.bin_hz
        if hi - lo < required:
            continue
        both = [lookup[k + s] for k in run for s in set((0, shift))]
        centre = (lo + hi) / 2
        found.append(dict(quiet_low_hz=lo, quiet_high_hz=hi, width_hz=hi - lo,
                          dl_centre_hz=centre, ul_centre_hz=centre + a.ul_offset_hz,
                          worst_occupancy_pct=max(r['occupancy_pct'] for r in both),
                          worst_excess_db=max(r['max_excess_db'] for r in both),
                          minimum_observations=min(r['observations'] for r in both)))
    found.sort(key=lambda r: (r['worst_occupancy_pct'], r['worst_excess_db'], -r['width_hz']))
    return [dict(rank=i, **r) for i, r in enumerate(found, 1)]


def write_csv(path, rows, fields):
    with Path(path).open('x', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def capture_rows(chunks):
    for key, freq, width, power, floor, unit in chunks:
        for f, p in zip(freq, power):
            yield dict(zip(CAPTURE, (key, f, width, p, unit, floor)))


def svg(path, rows, blocks):
    low = min(r['frequency_hz'] - r['bin_hz'] / 2 for r in rows)
    high = max(r['frequency_hz'] + r['bin_hz'] / 2 for r in rows)
    ymin = math.floor(min(r['mean_db'] for r in rows) / 10) * 10 - 10
    ymax = math.ceil(max(r['max_db'] for r in rows) / 10) * 10 + 10
    def x(f): return 80 + 870 * (f - low) / (high - low)
    def y(p): return 330 - 250 * (p - ymin) / (ymax - ymin)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" viewBox="0 0 1000 540" role="img">',
           '<title>Measured spectrum, sampled occupancy and candidate quiet blocks</title>',
           '<rect width="1000" height="540" fill="white"/>', '<g font-family="sans-serif" font-size="15" fill="#172b4d">',
           f'<text x="80" y="25">Spectrum: mean (blue), maximum (red); unit: {escape(rows[0]["unit"])}</text>',
           '<text x="80" y="50">Missing bins have no trace; grey occupancy background means unknown.</text>']
    for p in np.linspace(ymin, ymax, 6):
        out += [f'<path d="M80 {y(p):.2f}H950" stroke="#172b4d" stroke-opacity=".25"/>', f'<text x="8" y="{y(p)+5:.2f}">{p:.0f}</text>']
    # Separate paths at every missing bin, never bridge an unmeasured gap.
    groups = [[]]
    for r in rows:
        if groups[-1] and r['frequency_hz'] - groups[-1][-1]['frequency_hz'] > 1.01 * r['bin_hz']:
            groups.append([])
        groups[-1].append(r)
    for field, colour in [('max_db', '#b33b32'), ('mean_db', '#1864ab')]:
        for group in groups:
            pts = ' '.join(f'{x(r["frequency_hz"]):.2f},{y(r[field]):.2f}' for r in group)
            out.append(f'<polyline points="{pts}" fill="none" stroke="{colour}" stroke-width="1.4"/>')
    out += ['<rect x="80" y="370" width="870" height="35" fill="#172b4d" fill-opacity=".3"/>', '<text x="80" y="360">Sampled occupancy: white 0%, red 100%</text>']
    # Merge equal neighbouring occupancy values before drawing. Thousands of
    # subpixel white rectangles otherwise leave antialiased seams over the
    # unknown background, making observed quiet regions misleadingly grey.
    occupancy_runs = []
    for r in rows:
        lo, hi = r['frequency_hz'] - r['bin_hz']/2, r['frequency_hz'] + r['bin_hz']/2
        pct = r['occupancy_pct']
        if occupancy_runs and abs(lo - occupancy_runs[-1][1]) < .01*r['bin_hz'] and pct == occupancy_runs[-1][2]:
            occupancy_runs[-1][1] = hi
        else:
            occupancy_runs.append([lo, hi, pct])
    for lo, hi, pct in occupancy_runs:
        l, width = x(lo), x(hi) - x(lo)
        out += [f'<rect x="{l:.2f}" y="370" width="{width:.2f}" height="35" fill="white"/>', f'<rect x="{l:.2f}" y="370" width="{width:.2f}" height="35" fill="#b33b32" opacity="{pct/100:.3f}"/>']
    out.append('<text x="80" y="435">Candidate quiet intervals (DL and paired UL checked); raster checks still required</text>')
    for b in blocks:
        l, r = x(b['quiet_low_hz']), x(b['quiet_high_hz'])
        out += [f'<rect x="{l:.2f}" y="448" width="{r-l:.2f}" height="20" fill="#25816c"/>', f'<text x="{l:.2f}" y="490">#{b["rank"]}</text>']
    for i, f in enumerate(np.linspace(low, high, 6)):
        anchor = 'start' if i == 0 else 'end' if i == 5 else 'middle'
        out.append(f'<text x="{x(f):.2f}" y="525" text-anchor="{anchor}">{f/1e6:.3f} MHz</text>')
    out += ['</g></svg>']
    with Path(path).open('x') as f:
        f.write('\n'.join(out) + '\n')


def parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--selftest', action='store_true', help='synthetic tests only; never opens a device')
    p.add_argument('--input', nargs='+', default=[], help='CSV/raw paths or directories; directories are not recursive')
    p.add_argument('--soapy', action='store_true', help='perform one stepped RX sweep through SoapySDR')
    p.add_argument('--device', default='', help='Soapy device string, e.g. driver=bladerf,serial=...; never logged here')
    p.add_argument('--channel', type=int, default=0, help='receive channel index (default 0)')
    p.add_argument('--antenna', default='', help='driver antenna port name; discover with SoapySDRUtil --probe')
    p.add_argument('--start-hz', type=float, help='live sweep lower edge, Hz')
    p.add_argument('--stop-hz', type=float, help='live sweep upper edge, Hz, exclusive')
    p.add_argument('--sample-rate', type=float, help='complex samples/second; mandatory for raw/live input')
    p.add_argument('--bandwidth-hz', type=float, help='requested Soapy RX filter width (default sample rate); positive readback required')
    p.add_argument('--gain', type=float, help='manual aggregate RX gain in driver dB; mandatory for live')
    p.add_argument('--settle-seconds', type=float, default=.05, help='samples discarded after each retune (default .05 s)')
    p.add_argument('--nfft', type=int, default=4096, help='FFT length (default 4096)')
    p.add_argument('--averages', type=int, default=64, help='maximum FFT frames per raw capture/live dwell (default 64)')
    p.add_argument('--usable-fraction', type=float, default=.8, help='retained fraction of sample rate (default .8); live also caps at 80%% of filter width')
    p.add_argument('--dc-mask-hz', type=float, default=0, help='exclude +/-Hz around each raw/live tuning centre; gaps stay unknown')
    p.add_argument('--iq-full-scale', type=float, default=32768, help='cs16 divisor (default 32768; bladeRF SC16Q11 uses 2048)')
    p.add_argument('--time-bin-seconds', type=float, default=60, help='native/long CSV time grouping (default 60 s; naive dates assumed UTC)')
    p.add_argument('--file-as-snapshot', action='store_true', help='treat each CSV file as one whole sweep, ignoring row time')
    p.add_argument('--bin-hz', type=float, default=100000, help='output grid width (default 100000 Hz, aligned to 0 Hz)')
    p.add_argument('--threshold-db', type=float, default=6, help='occupied if source power > local 10th percentile + this (default 6 dB)')
    p.add_argument('--channel-hz', type=float, default=10000000, help='planned nominal channel bandwidth (default 10 MHz)')
    p.add_argument('--guard-hz', type=float, default=500000, help='extra quiet spectrum on EACH side (default .5 MHz)')
    p.add_argument('--max-occupancy-pct', type=float, default=0, help='largest occupancy allowed for candidates (default 0 percent)')
    p.add_argument('--min-observations', type=int, default=3, help='minimum observed epochs per candidate bin (default 3)')
    p.add_argument('--ul-offset-hz', type=float, default=0, help='UL minus DL; negative for n1/n3; 0 for TDD (default 0)')
    p.add_argument('--dl-start-hz', type=float, help='restrict candidate lower edge to DL range')
    p.add_argument('--dl-stop-hz', type=float, help='restrict candidate upper edge to DL range')
    p.add_argument('--capture-csv', help='write live observations in long CSV, exclusive create')
    p.add_argument('--capture-only', action='store_true', help='save --soapy --capture-csv and skip aggregate outputs')
    p.add_argument('--output', default='ch05-result', help='new output prefix: .csv, .svg, -candidates.csv (default ch05-result)')
    return p


def selftest():
    a = parser().parse_args([])
    a.nfft, a.averages, a.sample_rate = 1024, 32, 1024000.
    rng = np.random.default_rng(5)
    t = np.arange(a.nfft * a.averages) / a.sample_rate
    noise = .001 * (rng.normal(size=len(t)) + 1j * rng.normal(size=len(t)))
    signal = noise + .08 * np.exp(2j * np.pi * 100000 * t)
    pn, ps = psd(noise, a.sample_rate, a.nfft, a.averages), psd(signal, a.sample_rate, a.nfft, a.averages)
    integrated = np.sum(10 ** (ps / 10)) * a.sample_rate / a.nfft
    assert np.isclose(integrated, np.mean(abs(signal) ** 2), rtol=.02), 'PSD power normalisation'
    f = 100e6 + np.fft.fftshift(np.fft.fftfreq(a.nfft, 1/a.sample_rate))
    a.bin_hz, a.channel_hz, a.guard_hz, a.min_observations = 10000., 50000., 10000., 2
    rows = aggregate([chunk('quiet', f, 1000, pn, 'dBFS/Hz'), chunk('signal', f, 1000, ps, 'dBFS/Hz')], a)
    hit = next(r for r in rows if r['frequency_hz'] == 100105000.)
    assert hit['observations'] == 2 and hit['occupancy_pct'] == 50
    assert candidates(rows, a)
    print('PASS: synthetic tone detected; occupancy 1/2 = 50.0%')
    with tempfile.TemporaryDirectory(prefix='ch05-') as tmp:
        root = Path(tmp)
        for name in ('rtl_power', 'soapy_power', 'hackrf_sweep'):
            path = root / (name + '.csv')
            path.write_text('2020-01-01,00:00:00,100000000,100040000,10000,32,-90,-90,-60,-90\n')
            c = read_csv(path, a)
            assert c[0][1][0] == 100005000 and c[0][3][2] == -60
        print('PASS: shared native CSV layout fixtures and bin centres')
        malformed = root / 'malformed.csv'
        malformed.write_text('2020-01-01,00:00:00,100000000,100040000,10000,32,-90\n')
        try:
            read_csv(malformed, a)
            raise AssertionError('inconsistent native bin geometry accepted')
        except ValueError:
            pass
        for suffix, values in [('cf32', np.column_stack((signal.real, signal.imag)).astype('<f4')),
                               ('cs16', np.round(np.column_stack((signal.real, signal.imag))*32768).astype('<i2'))]:
            path = root / ('epoch_fc100000000.' + suffix)
            values.tofile(path)
            c = read_raw(path, a)
            assert c[0][1][np.argmax(c[0][3])] == 100100000
        print('PASS: cf32 and cs16 IQ PSD frequency mapping')
        longfile = root / 'long.csv'
        write_csv(longfile, [dict(zip(LONG, ['t', 100005000, 10000, -90, 'dBFS/Hz']))], LONG)
        assert len(read_csv(longfile, a)) == 1
        try:
            write_csv(longfile, [], LONG)
            raise AssertionError('existing evidence overwritten')
        except FileExistsError:
            pass
        empty_unit = root / 'empty-unit.csv'
        write_csv(empty_unit, [dict(zip(LONG, ['t', 100005000, 10000, -90, '']))], LONG)
        try:
            read_csv(empty_unit, a)
            raise AssertionError('missing power unit accepted')
        except ValueError:
            pass
        print('PASS: PSD integral, malformed CSV, missing units and overwrite protection')
        try:
            aggregate([chunk('t', [1], 1, [-90], 'a'), chunk('t', [1], 1, [-90], 'b')], a)
            raise AssertionError('mixed units accepted')
        except ValueError:
            pass
        assert not candidates([dict(r, observations=1) for r in rows], a)
        a.ul_offset_hz = -10000000
        assert not candidates(rows, a)
        assert candidates(rows + [dict(r, frequency_hz=r['frequency_hz']-10000000) for r in rows], a)
        a.ul_offset_hz = 0
        # Two overlapping half-bin observations may not make a full bin.
        try:
            aggregate([chunk('t', [100001000], 2000, [-90], 'u')]*2, a)
            raise AssertionError('partial coverage accepted')
        except ValueError:
            pass
        print('PASS: missing coverage, insufficient epochs, missing UL and mixed units rejected')
        saved = root / 'saved.csv'
        observations = [chunk('t', [100005000, 100015000], 10000, [-80, -60], 'dBFS/Hz', floor=-90),
                        chunk('t', [100025000, 100035000], 10000, [-100, -80], 'dBFS/Hz', floor=-110)]
        write_csv(saved, capture_rows(observations), CAPTURE)
        before, after = aggregate(observations, a), aggregate(read_csv(saved, a), a)
        assert before == after, 'noise floors changed across capture/reload'
        for name, data in [('zero', np.zeros((1024, 2), '<f4')),
                           ('clipped', np.ones((1024, 2), '<f4'))]:
            path = root / (name+'_fc100000000.cf32')
            data.tofile(path)
            try:
                read_raw(path, a)
                raise AssertionError(name+' capture accepted')
            except ValueError:
                pass
        print('PASS: per-tuning floors survive CSV reload; zero/clipped IQ rejected')
        write_csv(root/'out.csv', rows, list(rows[0]))
        svg(root/'out.svg', rows, candidates(rows, a))
        import xml.etree.ElementTree as ET
        ET.parse(root/'out.svg')
        svg(root/'quiet.svg', [dict(r, occupancy_pct=0) for r in rows], [])
        strip = [e for e in ET.parse(root/'quiet.svg').iter() if e.tag.endswith('rect') and e.get('y') == '370']
        assert len(strip) == 3, 'contiguous quiet strip must have no subpixel seams'
        print('PASS: occupancy CSV and standalone SVG written and parsed')
    # An in-process API double exercises acquisition without importing a real
    # driver, enumerating USB or opening hardware, even if Soapy is installed.
    import contextlib
    import io
    from types import SimpleNamespace
    class Receiver:
        def __init__(self):
            self.rate = self.bw = 0
            self.closed = False
        def setSampleRate(self, direction, channel, rate): self.rate = rate
        def getSampleRate(self, direction, channel): return self.rate
        def setBandwidth(self, direction, channel, bw): self.bw = bw
        def getBandwidth(self, direction, channel): return self.bw
        def hasGainMode(self, direction, channel): return True
        def setGainMode(self, direction, channel, automatic): assert not automatic
        def setGain(self, direction, channel, gain): self.gain = gain
        def getGain(self, direction, channel): return self.gain
        def setupStream(self, direction, fmt, channels):
            assert direction == 'RX' and fmt == 'CF32'
            return object()
        def setFrequency(self, direction, channel, fc): self.fc = fc
        def getFrequency(self, direction, channel): return self.fc
        def activateStream(self, stream): return 0
        def deactivateStream(self, stream): return 0
        def closeStream(self, stream): self.closed = True
        def readStream(self, stream, buffers, count, timeoutUs):
            buffers[0][:count] = .001 * (rng.normal(size=count) + 1j*rng.normal(size=count))
            return SimpleNamespace(ret=count)
    receiver = Receiver()
    old = sys.modules.get('SoapySDR')
    sys.modules['SoapySDR'] = SimpleNamespace(Device=lambda args: receiver, SOAPY_SDR_RX='RX', SOAPY_SDR_CF32='CF32')
    try:
        a.start_hz, a.stop_hz, a.gain = 100e6, 101e6, 20
        a.dc_mask_hz, a.settle_seconds = 20000, 0
        with contextlib.redirect_stderr(io.StringIO()):
            captured = live(a)
        assert receiver.closed and len(captured) > 1
        result = aggregate(captured, a)
        assert min(r['frequency_hz'] for r in result) <= 100005000
        assert max(r['frequency_hz'] for r in result) >= 100995000
        assert len(result) == 100, 'overlap did not cover DC gaps'
        receiver.closed = False
        receiver.readStream = lambda *args, **kwargs: SimpleNamespace(ret=-1)
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                live(a)
            raise AssertionError('failed RX stream accepted')
        except ValueError:
            assert receiver.closed, 'failed RX stream was not closed'
    finally:
        if old is None:
            del sys.modules['SoapySDR']
        else:
            sys.modules['SoapySDR'] = old
    print('PASS: simulated Soapy RX sweep, bandwidth readback, overlap and stream cleanup')
    print('SELFTEST PASS (no hardware opened)')


def main():
    p = parser()
    a = p.parse_args()
    if a.selftest:
        selftest()
        return
    for key in ('bin_hz', 'channel_hz', 'iq_full_scale', 'time_bin_seconds', 'nfft', 'averages', 'min_observations'):
        if not math.isfinite(getattr(a, key)) or getattr(a, key) <= 0:
            p.error('--' + key.replace('_', '-') + ' must be positive and finite')
    if a.nfft < 8 or not .5 < a.usable_fraction <= 1 or a.guard_hz < 0 or a.dc_mask_hz < 0 or a.settle_seconds < 0:
        p.error('invalid FFT, usable fraction, guard, DC mask or settling interval')
    for key in ('start_hz', 'stop_hz', 'gain', 'settle_seconds', 'guard_hz', 'dc_mask_hz', 'ul_offset_hz', 'dl_start_hz', 'dl_stop_hz', 'bandwidth_hz'):
        value = getattr(a, key)
        if value is not None and not math.isfinite(value):
            p.error('--' + key.replace('_', '-') + ' must be finite')
    if a.channel < 0:
        p.error('receive channel index must be non-negative')
    if not 0 <= a.max_occupancy_pct <= 100 or not math.isfinite(a.threshold_db):
        p.error('invalid occupancy or threshold')
    if a.sample_rate is not None and (not math.isfinite(a.sample_rate) or a.sample_rate <= 0):
        p.error('sample rate must be positive and finite')
    if a.bandwidth_hz is not None and a.bandwidth_hz <= 0:
        p.error('RX bandwidth must be positive')
    if a.soapy == bool(a.input):
        p.error('choose exactly one of --soapy and --input')
    if a.capture_only and not (a.soapy and a.capture_csv):
        p.error('--capture-only needs --soapy and --capture-csv')
    outputs = ([a.capture_csv] if a.capture_csv else []) + ([] if a.capture_only else [a.output+'.csv', a.output+'.svg', a.output+'-candidates.csv'])
    if len(set(outputs)) != len(outputs) or any(Path(o).exists() for o in outputs):
        p.error('output already exists or output paths collide; choose a fresh prefix')
    try:
        chunks = live(a) if a.soapy else []
        paths = []
        for item in a.input:
            path = Path(item)
            paths.extend(sorted(p for p in path.iterdir() if p.suffix in ('.csv', '.cf32', '.cs16')) if path.is_dir() else [path])
        for path in paths:
            if path.suffix not in ('.csv', '.cf32', '.cs16'):
                raise ValueError(f'{path}: unsupported suffix')
            chunks.extend(read_csv(path, a) if path.suffix == '.csv' else read_raw(path, a))
        if not chunks:
            raise ValueError('no input observations')
        if a.capture_csv:
            write_csv(a.capture_csv, capture_rows(chunks), CAPTURE)
        if a.capture_only:
            print('CAPTURE SAVED (receive only)')
            return
        rows = aggregate(chunks, a)
        blocks = candidates(rows, a)
        write_csv(a.output+'.csv', rows, list(rows[0]))
        fields = ['rank', 'quiet_low_hz', 'quiet_high_hz', 'width_hz', 'dl_centre_hz', 'ul_centre_hz', 'worst_occupancy_pct', 'worst_excess_db', 'minimum_observations']
        write_csv(a.output+'-candidates.csv', blocks, fields)
        svg(a.output+'.svg', rows, blocks)
        print(f'ANALYSED: {len(rows)} bins; {len(blocks)} candidate quiet blocks')
        print('Candidates require band, authorisation, sync-raster and SIB1 checks before use.')
    except (OSError, ValueError, RuntimeError) as e:
        p.exit(2, f'ch05-sweep: {e}\n')


if __name__ == '__main__':
    main()

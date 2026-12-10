#!/usr/bin/env python3
"""ch05-tdd-duty.py - is that carrier TDD? Measure its on/off pattern from one IQ capture.

A spectrum sweep (ch05-sweep.py) averages power over frequency. A TDD neighbour switches between downlink,
guard and uplink many times a second, so its average hides the pattern that matters to you: its PERIOD and how
much of each period it transmits. This tool looks at power versus TIME in one capture centred on the carrier.

Input: one raw capture, little-endian interleaved I/Q, the same convention as ch05-sweep.py:
  *.cf32  float32 I,Q            *.cs16  int16 I,Q divided by --iq-full-scale (bladeRF SC16Q11: 2048)
Capture it with the per-radio commands of Section 5.5 (UHD rx_samples_to_file, bladeRF-cli, SoapySDR) at a
sample rate wide enough for the carrier (for example 15.36 or 30.72 Msps) for at least 50 ms; 200 ms is better.

Output: duty cycle, the best-matching TDD period, the on-fraction inside one period, burst/gap lengths, a
classification, and optionally a CSV envelope and an SVG of the first periods.

  python3 ch05-tdd-duty.py --input cap.cs16 --sample-rate 30.72e6 --iq-full-scale 2048 --svg tdd.svg
  python3 ch05-tdd-duty.py --selftest

It never opens a radio. It cannot tell you who transmits, only how the energy behaves in time.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

TDD_PERIODS_MS = [0.5, 0.625, 1.0, 1.25, 2.0, 2.5, 3.0, 4.0, 5.0, 10.0]   # dl-UL-TransmissionPeriodicity (+Rel-16 ext)


def read_iq(path, scale):
    p = Path(path)
    if p.suffix == '.cf32':
        x = np.fromfile(p, dtype='<f4')
    elif p.suffix == '.cs16':
        x = np.fromfile(p, dtype='<i2').astype(np.float32) / float(scale)
    else:
        raise SystemExit('STOP: input must end in .cf32 or .cs16')
    if x.size < 4 or x.size % 2:
        raise SystemExit('STOP: empty or odd-length IQ file')
    return x[0::2] + 1j * x[1::2]


def envelope_db(iq, fs, window_us):
    n = max(1, int(round(fs * window_us * 1e-6)))
    m = iq.size // n
    if m < 100:
        raise SystemExit('STOP: capture too short for this window; record at least 50 ms')
    p = (np.abs(iq[:m * n].reshape(m, n)) ** 2).mean(axis=1)
    if not np.any(p > 0):
        raise SystemExit('STOP: all-zero capture (radio not streaming?)')
    return 10 * np.log10(p + 1e-20), n / fs


def runs(mask):
    """lengths of consecutive True and False runs"""
    if mask.size == 0:
        return np.array([]), np.array([])
    edges = np.flatnonzero(np.diff(mask.astype(np.int8))) + 1
    seg = np.split(mask, edges)
    on = np.array([len(s) for s in seg if s[0]])
    off = np.array([len(s) for s in seg if not s[0]])
    return on, off


def psd_floor_db(iq, nfft=1024):
    """noise reference from the quietest 10 % of FFT bins: the spectrum beside the carrier"""
    m = iq.size // nfft
    frames = iq[: m * nfft].reshape(m, nfft)[: 2000]
    p = (np.abs(np.fft.fft(frames, axis=1)) ** 2).mean(axis=0) / nfft      # mean(p) == mean(|x|^2)
    return float(10 * np.log10(np.percentile(p, 10) + 1e-20))


def analyse(iq, fs, window_us=35.0, threshold_db=10.0, noise_db=None):
    env, dt = envelope_db(iq, fs, window_us)
    # the floor is the lower of: the quietest moments in time, and the quietest bins beside the carrier.
    # A TDD carrier shows its floor in time (guard/UL gaps); a continuous carrier only beside itself in frequency.
    floor = noise_db if noise_db is not None else min(float(np.percentile(env, 10)), psd_floor_db(iq))
    peak = float(np.percentile(env, 99))
    mask = env > floor + threshold_db
    duty = float(mask.mean())
    res = dict(window_s=dt, floor_db=floor, p99_db=peak, duty=duty, period_ms=None, strength=0.0, on_fraction=None,
               burst_ms=None, gap_ms=None, n=env.size)
    on, off = runs(mask)
    if on.size:
        res['burst_ms'] = float(np.median(on)) * dt * 1e3
    if off.size:
        res['gap_ms'] = float(np.median(off)) * dt * 1e3
    if peak - floor < threshold_db:
        res['class'] = 'nothing above threshold: noise only, or gain too low'
        return res, env, mask
    if duty > 0.97:
        res['class'] = 'continuous: FDD downlink, or a carrier that never switches off'
        return res, env, mask
    x = mask.astype(float) - duty
    denom = float(np.dot(x, x)) or 1.0
    best = (0.0, None)
    for per in TDD_PERIODS_MS:
        lag = per * 1e-3 / dt
        if lag * 4 > x.size:
            continue
        li = int(round(lag))
        # average correlation at 1x and 2x the period (true periods repeat; sub-multiples of a burst do not)
        c = [float(np.dot(x[:-k * li], x[k * li:])) / denom for k in (1, 2) if k * li < x.size]
        score = min(c) if c else 0.0
        if score > best[0] + 0.02:            # prefer the shortest period that explains the pattern
            best = (score, per)
    res['strength'], res['period_ms'] = best
    if best[1] and best[0] > 0.5:
        li = int(round(best[1] * 1e-3 / dt))
        folded = mask[: (mask.size // li) * li].reshape(-1, li).mean(axis=0)
        res['on_fraction'] = float((folded > 0.5).mean())
        res['class'] = f'TDD-like: repeats every {best[1]:g} ms'
    else:
        res['class'] = 'bursty but not periodic: uplink bursts, Wi-Fi/radar-like or intermittent use'
    return res, env, mask


def write_svg(path, env, dt, mask, floor, thr, ms=20.0):
    n = min(env.size, int(ms * 1e-3 / dt))
    e, m = env[:n], mask[:n]
    lo, hi = float(min(e.min(), floor)), float(e.max())
    W, H, L, B = 960, 300, 60, 250
    def X(i): return L + (W - L - 20) * i / max(1, n - 1)
    def Y(v): return B - 200 * (v - lo) / max(1e-9, hi - lo)
    pts = ' '.join(f'{X(i):.1f},{Y(v):.1f}' for i, v in enumerate(e))
    on = ''.join(f'<rect x="{X(i):.1f}" y="262" width="{max(1.0,(W-L-20)/n):.1f}" height="10" fill="#2a6f97"/>'
                 for i in range(n) if m[i])
    t = Y(floor + thr)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="sans-serif" font-size="12">
<rect width="{W}" height="{H}" fill="white"/>
<text x="{L}" y="18">Power versus time, first {ms:g} ms (window {dt*1e6:.1f} us); blue bar = above threshold</text>
<line x1="{L}" y1="{t:.1f}" x2="{W-20}" y2="{t:.1f}" stroke="#c0392b" stroke-dasharray="4,3"/>
<text x="{W-200}" y="{t-4:.1f}" fill="#c0392b">threshold floor+{thr:g} dB</text>
<polyline fill="none" stroke="#1d3557" stroke-width="1" points="{pts}"/>
{on}
<text x="{L}" y="292">0 ms</text><text x="{W-60}" y="292">{ms:g} ms</text>
</svg>'''
    Path(path).write_text(svg)


def report(r):
    print(f"windows analysed      {r['n']} x {r['window_s']*1e6:.1f} us")
    print(f"floor / p99           {r['floor_db']:.1f} / {r['p99_db']:.1f} dB (relative, uncalibrated)")
    print(f"duty cycle            {100*r['duty']:.1f} % of time above floor+threshold")
    if r['period_ms']:
        print(f"best period           {r['period_ms']:g} ms (correlation {r['strength']:.2f})")
    if r['on_fraction'] is not None:
        print(f"on-fraction / period  {100*r['on_fraction']:.1f} %")
    if r['burst_ms'] is not None:
        print(f"median burst / gap    {r['burst_ms']:.3f} ms / {r['gap_ms'] if r['gap_ms'] is not None else float('nan'):.3f} ms")
    print(f"classification        {r['class']}")


# ----------------------------------------------------------------------------------------------------------
def synth_tdd(fs, period_ms, dl_slots, dl_sym, scs_khz, seconds, snr_db=25, ul_db=-30, rng=None):
    rng = rng or np.random.default_rng(1)
    n = int(fs * seconds)
    t = np.arange(n) / fs
    slot = 1e-3 * 15 / scs_khz
    sym = slot / 14
    tp = np.mod(t, period_ms * 1e-3)
    on = (tp < dl_slots * slot + dl_sym * sym)
    noise = (rng.standard_normal(n) + 1j * rng.standard_normal(n)) / np.sqrt(2)
    sig = (rng.standard_normal(n) + 1j * rng.standard_normal(n)) / np.sqrt(2)
    amp = np.where(on, 10 ** (snr_db / 20), 10 ** ((snr_db + ul_db) / 20))
    return noise + amp * sig


def selftest():
    fs = 7.68e6
    rng = np.random.default_rng(7)
    r, _, _ = analyse(synth_tdd(fs, 5.0, 7, 6, 30, 0.2, rng=rng), fs)
    assert r['period_ms'] == 5.0 and abs(r['on_fraction'] - (7 * 14 + 6) / 140) < 0.03, r
    print(f"PASS: DDDDDDDSUU 5 ms pattern -> period {r['period_ms']} ms, on-fraction {r['on_fraction']:.3f} (expect 0.743)")
    r, _, _ = analyse(synth_tdd(fs, 2.5, 3, 6, 30, 0.2, rng=rng), fs)
    assert r['period_ms'] == 2.5 and abs(r['on_fraction'] - (3 * 14 + 6) / 70) < 0.04, r
    print(f"PASS: DDDSU 2.5 ms pattern -> period {r['period_ms']} ms, on-fraction {r['on_fraction']:.3f} (expect 0.686)")
    r, _, _ = analyse(synth_tdd(fs, 1.25, 7, 6, 120, 0.05, rng=rng), fs, window_us=4.0)
    assert r['period_ms'] == 1.25, r
    print(f"PASS: FR2-style 1.25 ms pattern at 120 kHz -> period {r['period_ms']} ms")
    n = int(fs * 0.1)
    cont = np.fft.fft(rng.standard_normal(n) + 1j * rng.standard_normal(n))
    cont[int(0.3 * n):int(0.7 * n)] = 0                      # band-limited: the carrier fills 60 % of the capture
    cont = np.fft.ifft(cont) * 10
    r, _, _ = analyse(cont + (rng.standard_normal(n) + 1j * rng.standard_normal(n)) / np.sqrt(2), fs)
    assert r['class'].startswith('continuous'), r
    print('PASS: continuous carrier classified as continuous (FDD-like)')
    r, _, _ = analyse((rng.standard_normal(n) + 1j * rng.standard_normal(n)), fs)
    assert r['class'].startswith('nothing'), r
    print('PASS: noise only classified as nothing above threshold')
    bursts = (rng.standard_normal(n) + 1j * rng.standard_normal(n)) / np.sqrt(2)
    for start in rng.integers(0, n - 4000, 40):
        bursts[start:start + int(rng.integers(500, 4000))] *= 30
    r, _, _ = analyse(bursts, fs)
    assert r['class'].startswith('bursty'), r
    print('PASS: random bursts classified as bursty, not TDD')
    print('SELFTEST PASS (synthetic IQ only; no radio opened)')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--selftest', action='store_true')
    p.add_argument('--input', help='.cf32 or .cs16 capture')
    p.add_argument('--sample-rate', type=float, help='complex samples/second of the capture')
    p.add_argument('--iq-full-scale', type=float, default=32768, help='cs16 divisor (bladeRF SC16Q11: 2048)')
    p.add_argument('--window-us', type=float, default=35.0,
                   help='power window; about one symbol: 15 kHz 71.4, 30 kHz 35.7, 120 kHz 8.9 (default 35)')
    p.add_argument('--threshold-db', type=float, default=10.0, help='on if window power > 10th percentile + this')
    p.add_argument('--noise-db', type=float,
                   help='known noise level per window in this tool\'s dB units, e.g. from a capture into a 50-ohm load')
    p.add_argument('--csv', help='write time_ms,power_db,on per window')
    p.add_argument('--svg', help='write an SVG of the first 20 ms')
    a = p.parse_args()
    if a.selftest:
        return selftest()
    if not (a.input and a.sample_rate):
        p.error('--input and --sample-rate are required (or --selftest)')
    iq = read_iq(a.input, a.iq_full_scale)
    r, env, mask = analyse(iq, a.sample_rate, a.window_us, a.threshold_db, a.noise_db)
    report(r)
    if a.csv:
        with open(a.csv, 'w') as f:
            f.write('time_ms,power_db,on\n')
            for i, (v, m) in enumerate(zip(env, mask)):
                f.write(f'{i*r["window_s"]*1e3:.4f},{v:.2f},{int(m)}\n')
    if a.svg:
        write_svg(a.svg, env, r['window_s'], mask, r['floor_db'], a.threshold_db)


if __name__ == '__main__':
    sys.exit(main())

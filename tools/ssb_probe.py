#!/usr/bin/env python3
"""ssb_probe.py - listen-only NR SSB probe for a bladeRF.

  capture  record I/Q with bladeRF-cli (SC16Q11 .bin plus a .json sidecar)
  scan     search every sync raster point (GSCN) in a capture for PSS/SSS
  analyse  PCI, SNR, frequency offset, PBCH DMRS, gNB carrier feedthrough
           and this receiver's own DC for one SSB

15 kHz SCS (Case A) bands only, at a sample rate that is a multiple of
3.84 Msps (e.g. 15.36e6).

SNR is the SSB's per-RE signal power over the noise in the SSB's own zeroed
guard subcarriers of the PSS symbol, averaged over all bursts in the capture.
Frequency offset is the SSB's received frequency minus its nominal frequency,
as seen through this board's LO (gNB error minus this board's error).
"""
import argparse
import json
import os
import subprocess
import sys

import numpy as np

# TS 38.104 table 5.4.3.3-1, 15 kHz SSB bands
GSCN_RANGE = {1: (5279, 5419), 3: (4517, 4693)}
DET_RATE = 1.92e6   # PSS detection: 128-point symbols
ANA_RATE = 3.84e6   # analysis: 256-point symbols hold all 240 SSB subcarriers
NFFT = 256
CP = 18             # normal CP at 3.84 Msps (SSB symbols never use the long CP)
BACKOFF = 4         # FFT window starts this far inside the CP
CFO_HYPS = np.arange(-10e3, 10e3 + 1, 5e3)
FULL_SCALE = 2048.0


# ---------------------------------------------------------------- raster

def gscn_hz(g):
    n = int(round(g / 3))
    return n * 1.2e6 + (2 * (g - 3 * n) + 3) * 50e3


def nearest_gscn(f):
    n0 = int(round(f / 1.2e6))
    cands = [(3 * n + (m - 3) // 2, abs(n * 1.2e6 + m * 50e3 - f))
             for n in (n0 - 1, n0, n0 + 1) for m in (1, 3, 5)]
    return min(cands, key=lambda c: c[1])


# ---------------------------------------------------------------- sequences

def _mseq(init, taps):
    x = list(init) + [0] * 120
    for i in range(120):
        x[i + 7] = sum(x[i + t] for t in taps) % 2
    return np.array(x[:127])


_XP = _mseq([0, 1, 1, 0, 1, 1, 1], (4, 0))
_X0 = _mseq([1, 0, 0, 0, 0, 0, 0], (4, 0))
_X1 = _mseq([1, 0, 0, 0, 0, 0, 0], (1, 0))
_N127 = np.arange(127)
K_PSS = np.arange(-64, 63)      # PSS/SSS subcarriers relative to SS_REF


def pss_seq(nid2):
    return 1.0 - 2 * _XP[(_N127 + 43 * nid2) % 127]


def sss_table(nid2):
    nid1 = np.arange(336)[:, None]
    m0 = 15 * (nid1 // 112) + 5 * nid2
    m1 = nid1 % 112
    return (1.0 - 2 * _X0[(_N127 + m0) % 127]) * (1.0 - 2 * _X1[(_N127 + m1) % 127])


def pss_time(nid2, nfft):
    F = np.zeros(nfft, complex)
    F[K_PSS % nfft] = pss_seq(nid2)
    return np.fft.ifft(F)


def gold(cinit, n):
    tot = n + 1600
    x1 = np.zeros(tot + 31, np.uint8)
    x2 = np.zeros(tot + 31, np.uint8)
    x1[0] = 1
    x2[:31] = [(cinit >> i) & 1 for i in range(31)]
    for i in range(tot):
        x1[i + 31] = x1[i + 3] ^ x1[i]
        x2[i + 31] = x2[i + 3] ^ x2[i + 2] ^ x2[i + 1] ^ x2[i]
    return x1[1600:tot] ^ x2[1600:tot]


def pbch_dmrs(pci, ibar):
    cinit = (1 << 11) * (ibar + 1) * (pci // 4 + 1) + (1 << 6) * (ibar + 1) + pci % 4
    c = gold(cinit, 288).astype(float)
    return ((1 - 2 * c[0::2]) + 1j * (1 - 2 * c[1::2])) / np.sqrt(2)


def dmrs_groups(pci):
    """(SSB symbol, SSB subcarriers) runs of 4-spaced DMRS REs, in mapping order."""
    v = pci % 4
    full = v + 4 * np.arange(60)
    low = v + 4 * np.arange(12)
    return [(1, full), (2, low), (2, low + 192), (3, full)]


# ---------------------------------------------------------------- capture file

def sidecar(path):
    try:
        with open(path + ".json") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def level_stats(path):
    raw = np.fromfile(path, dtype="<i2")
    x = raw.astype(np.float32) / FULL_SCALE
    return dict(n=len(raw) // 2,
                rms=10 * np.log10(2 * np.mean(x * x) + 1e-30),
                peak=20 * np.log10(np.max(np.abs(x)) + 1e-30),
                clip=float(np.mean(np.abs(raw) >= 2047)))


def load(path, fs, skip_ms):
    raw = np.fromfile(path, dtype="<i2").astype(np.float32)
    x = (raw[0::2] + 1j * raw[1::2]) / FULL_SCALE
    x = x[int(skip_ms * 1e-3 * fs):]
    blk = int(round(fs / DET_RATE)) * 8192
    L = (len(x) // blk) * blk
    if L == 0:
        sys.exit(f"{path}: capture too short")
    return x[:L].astype(np.complex64)


class Spectrum:
    def __init__(self, x, fs):
        self.x, self.fs, self.L = x, fs, len(x)
        self.X = np.fft.fft(x)

    def baseband(self, f_off, rate):
        """Spectrum of x shifted so f_off sits at 0 Hz, ideally low-passed and
        resampled to rate. Returns it with the residual shift in Hz."""
        M = int(round(self.L * rate / self.fs))
        k0 = int(round(f_off * self.L / self.fs))
        idx = (k0 + np.fft.fftfreq(M, 1.0 / M).astype(int)) % self.L
        return self.X[idx] * (M / self.L), f_off - k0 * self.fs / self.L


# ---------------------------------------------------------------- PSS search

class Detector:
    def __init__(self, M):
        n = np.arange(128)
        self.tnorm = np.sum(np.abs(pss_time(0, 128)) ** 2)
        self.T = {}
        for nid2 in range(3):
            t = pss_time(nid2, 128)
            for h in CFO_HYPS:
                self.T[nid2, h] = np.conj(np.fft.fft(t * np.exp(2j * np.pi * h * n / DET_RATE), M))

    def search(self, spec, f_off, thr):
        Y, resid = spec.baseband(f_off, DET_RATE)
        y = np.fft.ifft(Y)
        cs = np.concatenate([[0.0], np.cumsum(np.abs(y) ** 2)])
        e = cs[128:] - cs[:-128]
        best = None
        for (nid2, h), Tc in self.T.items():
            m = np.abs(np.fft.ifft(Y * Tc)[:len(e)]) ** 2 / (e * self.tnorm + 1e-30)
            mx = float(m.max())
            if best is None or mx > best[0]:
                best = (mx, nid2, h, m)
        mx, nid2, h, m = best
        pk = find_peaks(m, thr, int(0.25e-3 * DET_RATE))
        found = (len(pk) >= 2 and periodic(pk, int(5e-3 * DET_RATE))) or (len(pk) == 1 and mx > 0.6)
        return dict(f_off=f_off, nid2=nid2, hyp=float(h), metric=mx, peaks=pk, found=found, resid=resid)


def find_peaks(m, thr, min_sep):
    cand = np.flatnonzero(m > thr)
    cand = cand[np.argsort(-m[cand])][:2000]
    kept = []
    for i in cand:
        if all(abs(int(i) - j) >= min_sep for j in kept):
            kept.append(int(i))
    return sorted(kept)


def periodic(peaks, per):
    for a in range(len(peaks)):
        for b in range(a + 1, len(peaks)):
            d = (peaks[b] - peaks[a]) % per
            if min(d, per - d) <= 2:
                return True
    return False


# ---------------------------------------------------------------- SSB analysis

def analyse_ssb(spec, det):
    Y, _ = spec.baseband(det["f_off"], ANA_RATE)
    y = np.fft.ifft(Y)
    n = np.arange(len(y))
    y = y * np.exp(-2j * np.pi * det["hyp"] * n / ANA_RATE)
    nid2 = det["nid2"]
    t = pss_time(nid2, NFFT)
    tn = np.sum(np.abs(t) ** 2)
    span = 3 * (NFFT + CP) + NFFT

    starts = []
    for p in det["peaks"]:
        best = None
        for q in range(2 * p - 4, 2 * p + 5):
            if q - BACKOFF < 0 or q + span > len(y):
                continue
            seg = y[q:q + NFFT]
            v = abs(np.vdot(t, seg)) ** 2 / (np.vdot(seg, seg).real * tn + 1e-30)
            if best is None or v > best[0]:
                best = (v, q)
        if best:
            starts.append(best[1])
    if not starts:
        return None

    acc = 0
    for q in starts:
        seg = y[q:q + NFFT]
        acc += np.vdot(t[NFFT // 2:], seg[NFFT // 2:]) * np.conj(np.vdot(t[:NFFT // 2], seg[:NFFT // 2]))
    f_fine = np.angle(acc) / (2 * np.pi * (NFFT / 2) / ANA_RATE)
    y = y * np.exp(-2j * np.pi * f_fine * n / ANA_RATE)
    cfo = det["hyp"] + f_fine - det["resid"]

    syms = [[np.fft.fft(y[q + l * (NFFT + CP) - BACKOFF:][:NFFT]) for l in range(4)] for q in starts]

    # SNR: PSS REs against the zeroed SSB guard REs of the PSS symbol
    sig_k = K_PSS[np.abs(K_PSS) > 1]
    guard_k = np.r_[-118:-66, 65:118]
    ps, noise = [], []
    for s in syms:
        ps.append(np.mean(np.abs(s[0][sig_k % NFFT]) ** 2))
        noise.append(np.abs(s[0][guard_k % NFFT]) ** 2)
    pn = np.median(np.concatenate(noise)) / np.log(2)
    ps = np.array(ps)
    snr = 10 * np.log10(max(ps.mean() - pn, 1e-30) / pn)
    snr_b = 10 * np.log10(np.maximum(ps - pn, 1e-30) / pn)
    epre = max(ps.mean() - pn, 1e-30) / NFFT ** 2

    # SSS: channel from PSS, NID1 by coherent correlation over all bursts
    keep = K_PSS != 0
    dp = pss_seq(nid2)
    Z = sum(s[2][K_PSS % NFFT] * np.conj(s[0][K_PSS % NFFT]) * dp for s in syms)
    S = (sss_table(nid2)[:, keep] @ Z[keep]).real
    nid1 = int(np.argmax(S))
    second = np.partition(S, -2)[-2]
    sss_ratio = S[nid1] / abs(second) if second != 0 else np.inf
    pci = 3 * nid1 + nid2

    # PBCH DMRS: differential correlation, per burst, over i_SSB/half-frame
    refs = [pbch_dmrs(pci, ib) for ib in range(8)]
    groups = dmrs_groups(pci)
    pbch = []
    for s in syms:
        scores = []
        for r in refs:
            num, den, pos = 0, 0, 0
            for l, kssb in groups:
                Q = s[l][(kssb - 120) % NFFT] * np.conj(r[pos:pos + len(kssb)])
                Q[kssb == 120] = 0
                pos += len(kssb)
                num += np.sum(Q[1:] * np.conj(Q[:-1]))
                den += np.sum(np.abs(Q[1:]) * np.abs(Q[:-1]))
            scores.append(abs(num) / (den + 1e-30))
        ib = int(np.argmax(scores))
        pbch.append((ib, scores[ib]))

    idx = sorted({ib % 4 for ib, _ in pbch})
    per = []
    for i in idx:
        qs = [q for q, (ib, _) in zip(starts, pbch) if ib % 4 == i]
        per += list(np.diff(qs) / ANA_RATE * 1e3)
    period = float(np.median(per)) if per else None

    return dict(pci=pci, nid1=nid1, nid2=nid2, snr=snr, snr_lo=snr_b.min(), snr_hi=snr_b.max(),
                epre=epre, cfo=cfo, sss_ratio=sss_ratio, bursts=len(starts),
                pbch=float(np.mean([m for _, m in pbch])), ssb_idx=idx,
                half_frames=sorted({ib // 4 for ib, _ in pbch}), period=period)


# ---------------------------------------------------------------- commands

def db(x):
    return 10 * np.log10(max(x, 1e-30))


def print_levels(path):
    st = level_stats(path)
    warn = ""
    if st["clip"] > 1e-6:
        warn = "  CLIPPING: lower --gain"
    elif st["rms"] > -15:
        warn = "  hot: little headroom for OFDM peaks"
    print(f"   capture: rms {st['rms']:.1f} dBFS, peak {st['peak']:.1f} dBFS, "
          f"clipped {100 * st['clip']:.4f}% of I/Q values{warn}")
    return st


def cmd_capture(a):
    n = int(round(a.ms * 1e-3 * a.fs))
    out = os.path.abspath(a.out)
    if os.path.exists(out):
        os.remove(out)
    script = "; ".join([
        f"set frequency rx {int(round(a.fc))}",
        f"set samplerate rx {int(round(a.fs))}",
        f"set bandwidth rx {int(round(a.bw))}",
        "set agc off",
        f"set gain rx {a.gain}",
        f"rx config file={out} format=bin n={n}",
        "rx start", "rx wait"])
    r = subprocess.run(["bladeRF-cli", "-d", a.device, "-e", script], capture_output=True, text=True)
    errs = [l for l in (r.stdout + r.stderr).splitlines() if "rror" in l]
    if not os.path.exists(out) or os.path.getsize(out) < 4 * n:
        sys.exit(f"capture failed (rc {r.returncode}):\n" + (r.stdout + r.stderr))
    with open(out + ".json", "w") as f:
        json.dump(dict(device=a.device, fc=a.fc, fs=a.fs, bw=a.bw, gain=a.gain, ssb_label=a.ssb), f)
    print(f"== capture {a.fc / 1e6:.3f} MHz, {a.fs / 1e6:.2f} Msps, bw {a.bw / 1e6:.1f} MHz, "
          f"gain {a.gain}, {n} samples -> {out}")
    for l in errs:
        print(f"   bladeRF-cli: {l.strip()}")
    print_levels(out)


def gscn_candidates(fc, fs, bw, band):
    lo, hi = GSCN_RANGE[band]
    lim = min(fs, bw) / 2 - 1.0e6
    return [g for g in range(lo, hi + 1) if abs(gscn_hz(g) - fc) <= lim]


def fmt_ssb(g, f, r):
    per = f"{r['period']:.0f} ms" if r["period"] else "single burst"
    return (f"GSCN {g}  {f / 1e6:.3f} MHz  PCI {r['pci']} (NID1 {r['nid1']}, NID2 {r['nid2']})  "
            f"SNR {r['snr']:.1f} dB  offset {r['cfo']:+.0f} Hz ({r['cfo'] / f * 1e6:+.3f} ppm)  "
            f"SSS {r['sss_ratio']:.1f}x  PBCH DMRS {r['pbch']:.2f} (SSB {r['ssb_idx']})  "
            f"{r['bursts']} SSBs, {per}")


def cmd_scan(a):
    bw = sidecar(a.file).get("bw", a.fs)
    x = load(a.file, a.fs, a.skip_ms)
    spec = Spectrum(x, a.fs)
    gs = gscn_candidates(a.fc, a.fs, bw, a.band)
    print(f"== scan {a.fc / 1e6:.3f} MHz ({a.fs / 1e6:.2f} Msps, {len(x) / a.fs * 1e3:.0f} ms): "
          f"band n{a.band}, GSCN {gs[0]}-{gs[-1]} ({len(gs)} points, "
          f"{gscn_hz(gs[0]) / 1e6:.3f}-{gscn_hz(gs[-1]) / 1e6:.3f} MHz)" if gs else
          f"== scan {a.fc / 1e6:.3f} MHz: no band n{a.band} raster points in this window")
    print_levels(a.file)
    if not gs:
        return
    det = Detector(int(round(spec.L * DET_RATE / a.fs)))
    res = {g: det.search(spec, gscn_hz(g) - a.fc, a.thr) for g in gs}
    found = sorted((g for g in gs if res[g]["found"]), key=lambda g: -res[g]["metric"])
    kept = []
    for g in found:
        if all(abs(gscn_hz(g) - gscn_hz(k)) > 1.5e6 for k in kept):
            kept.append(g)
    if not kept:
        g = max(gs, key=lambda g: res[g]["metric"])
        print(f"   no SSB found (best PSS metric {res[g]['metric']:.3f} at GSCN {g}, threshold {a.thr})")
        return
    for g in sorted(kept):
        r = analyse_ssb(spec, res[g])
        if r is None:
            print(f"   GSCN {g}  {gscn_hz(g) / 1e6:.3f} MHz  PSS seen but no complete SSB in the capture")
            continue
        weak = "" if r["sss_ratio"] > 1.5 and r["pbch"] > 0.3 else "  (SSS/PBCH weak: uncertain)"
        print("   " + fmt_ssb(g, gscn_hz(g), r) + weak)


def cmd_analyse(a):
    meta = sidecar(a.file)
    bw = meta.get("bw", a.fs)
    x = load(a.file, a.fs, a.skip_ms)
    spec = Spectrum(x, a.fs)
    g, err = nearest_gscn(a.ssb)
    lo, hi = GSCN_RANGE[a.band]
    on = err < 1 and lo <= g <= hi
    f_off = a.ssb - a.fc
    print(f"== analyse {a.file}")
    print(f"   SSB {a.ssb / 1e6:.6f} MHz = " + (f"GSCN {g} (on the band n{a.band} raster)" if on else
          f"not on the band n{a.band} raster (nearest GSCN {g})") +
          f", {abs(f_off) / 1e6:.3f} MHz {'below' if f_off < 0 else 'above'} the capture centre "
          f"{a.fc / 1e6:.3f} MHz")
    if abs(f_off) > min(a.fs, bw) / 2 - 1.0e6:
        print("   warning: SSB is at or beyond the edge of this capture's band")
    st = print_levels(a.file)
    det = Detector(int(round(spec.L * DET_RATE / a.fs))).search(spec, f_off, a.thr)
    if not det["found"]:
        print(f"   no SSB at that frequency (best PSS metric {det['metric']:.3f}, NID2 {det['nid2']}, "
              f"threshold {a.thr})")
        return
    r = analyse_ssb(spec, det)
    if r is None:
        print("   PSS seen but no complete SSB in the capture")
        return
    f = a.ssb
    print(f"   PCI           {r['pci']}  (NID1 {r['nid1']}, NID2 {r['nid2']}; SSS best/second {r['sss_ratio']:.1f}x)")
    print(f"   SNR           {r['snr']:.1f} dB  (per SSB {r['snr_lo']:.1f} to {r['snr_hi']:.1f} dB, "
          f"{r['bursts']} SSBs)")
    print(f"   SSB EPRE      {db(r['epre']):.1f} dBFS per RE")
    print(f"   Freq offset   {r['cfo']:+.0f} Hz  ({r['cfo'] / f * 1e6:+.3f} ppm), gNB relative to this board")
    print(f"   PBCH DMRS     {r['pbch']:.2f}  (SSB index {r['ssb_idx']}, half-frame {r['half_frames']}"
          + (f", period {r['period']:.0f} ms)" if r["period"] else ")"))

    L = spec.L
    w = np.hanning(L).astype(np.float32)
    Xw = np.fft.fft(x * w)
    gain = float(w.sum())

    def tone(f_rel, span):
        k = int(round(f_rel * L / a.fs))
        s = max(1, int(round(span * L / a.fs)))
        idx = np.arange(k - s, k + s + 1) % L
        j = int(idx[np.argmax(np.abs(Xw[idx]))])
        amp2 = (abs(Xw[j]) / gain) ** 2
        ring = np.arange(int(1e3 * L / a.fs), int(50e3 * L / a.fs))
        floor = np.median(np.abs(Xw[np.r_[j + ring, j - ring] % L]) ** 2) / gain ** 2
        f_j = (((j + L // 2) % L) - L // 2) * a.fs / L
        return amp2, db(amp2 / floor), f_j

    nre = 12 * a.nrb
    if a.gnb_centre:
        amp2, above, f_j = tone(a.gnb_centre - a.fc + r["cfo"], 2e3)
        where = f"{a.gnb_centre / 1e6:.3f} MHz"
        if above < 10:
            print(f"   gNB carrier feedthrough at {where}: not visible (best {above:.1f} dB above floor)")
        else:
            print(f"   gNB carrier feedthrough at {where}: tone {above:.0f} dB above floor, "
                  f"{db(amp2 / r['epre']):+.1f} dB rel. SSB EPRE, "
                  f"{db(amp2 / (r['epre'] * nre)):+.1f} dBc rel. a full {a.nrb}-PRB carrier at SSB EPRE")
    dc2 = abs(np.mean(x)) ** 2
    print(f"   This board's DC at {a.fc / 1e6:.3f} MHz: {db(dc2):.1f} dBFS, "
          f"{db(dc2 / r['epre']):+.1f} dB rel. SSB EPRE")
    print(f"   Gain check    capture rms {st['rms']:.1f} dBFS, clipped {100 * st['clip']:.4f}%"
          + (f", gain {meta['gain']}" if "gain" in meta else ""))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("capture", help="record I/Q with bladeRF-cli")
    c.add_argument("--device", default="")
    c.add_argument("--ssb", type=float, required=True, help="label only when --fc is given")
    c.add_argument("--fc", type=float, help="centre frequency (default: --ssb)")
    c.add_argument("--fs", type=float, default=15.36e6)
    c.add_argument("--bw", type=float, default=14e6)
    c.add_argument("--gain", type=int, default=30)
    c.add_argument("--ms", type=float, default=130)
    c.add_argument("--out", required=True)

    for name in ("scan", "analyse"):
        s = sub.add_parser(name)
        s.add_argument("file")
        s.add_argument("--fs", type=float, default=15.36e6)
        s.add_argument("--fc", type=float, required=True)
        s.add_argument("--band", type=int, default=1, choices=sorted(GSCN_RANGE))
        s.add_argument("--thr", type=float, default=0.2, help="PSS normalised correlation threshold")
        s.add_argument("--skip-ms", type=float, default=10, help="discard the start of the capture")
        if name == "analyse":
            s.add_argument("--ssb", type=float, required=True)
            s.add_argument("--gnb-centre", type=float)
            s.add_argument("--nrb", type=int, default=52)

    a = p.parse_args()
    if a.cmd == "capture" and a.fc is None:
        a.fc = a.ssb
    if abs(a.fs / ANA_RATE - round(a.fs / ANA_RATE)) > 1e-9:
        sys.exit("--fs must be a multiple of 3.84e6")
    {"capture": cmd_capture, "scan": cmd_scan, "analyse": cmd_analyse}[a.cmd](a)


if __name__ == "__main__":
    main()

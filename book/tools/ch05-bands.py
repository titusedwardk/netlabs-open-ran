#!/usr/bin/env python3
"""ch05-bands.py - the 5G NR band list and a cell-grid planner, read from YOUR OAI tree.

Every number this tool prints comes from three tables in the OAI source you built in Chapter 4:
  common/utils/nr/nr_common.c            nr_bandtable[]  (bands, channel raster)  and  sync_raster[] (GSCN ranges)
  openair2/LAYER2/NR_MAC_COMMON/nr_mac_common.c   table_38213_13_*_c*  (CORESET#0 rows, TS 38.213 Tables 13-1..13-10)
and from the same arithmetic OAI uses (to_nrarfcn, from_nrarfcn, get_ssb_subcarrier_offset, get_ssb_offset_to_pointA).
It never opens a radio and never writes a configuration file.

Commands
  list   [--fr fr1|fr2|ntn|all] [--format text|md|csv]   every band OAI knows, with duplex mode and rasters
  band   BAND                                             one band in detail
  arfcn  MHZ                                              frequency -> NR-ARFCN (exact, or refuses)
  freq   ARFCN                                            NR-ARFCN -> frequency
  gscn   GSCN                                             GSCN -> SSB reference frequency (SS_REF)
  plan   --band B --scs KHZ --prb N --centre-mhz F [--ssb-scs KHZ] [--max N]
         snaps the centre to the band's channel raster, computes point A, and lists every SSB position on the
         band's synchronisation raster that lies inside the grid, with the absoluteFrequencySSB, k_SSB and
         offsetToPointA OAI will derive, and the CORESET#0 indices that fit.
  --selftest                                             offline checks against known-good OAI configurations

Examples
  python3 ch05-bands.py list --format md
  python3 ch05-bands.py plan --band 1 --scs 15 --prb 52 --centre-mhz 2164.85
  python3 ch05-bands.py plan --band 78 --scs 30 --prb 106 --centre-mhz 3619.2
  python3 ch05-bands.py plan --band 257 --scs 120 --prb 66 --centre-mhz 27975
"""
import argparse
import os
import re
import sys
from fractions import Fraction as Fr
from pathlib import Path

RESERVED = None

# ----------------------------------------------------------------------------------------------------------
# Reading the OAI tables
# ----------------------------------------------------------------------------------------------------------

def _block(text, name):
    m = re.search(name + r'\s*\[\s*\]\s*=\s*\{(.*?)\};', text, re.S)
    if not m:
        raise SystemExit(f'STOP: cannot find {name}[] in the OAI source; is OAI_DIR right?')
    return m.group(1)


def parse_bandtable(text):
    rows = []
    for m in re.finditer(r'\{\s*([-\d\s,]+?)\s*\}', _block(text, 'nr_bandtable')):
        v = [int(x) for x in m.group(1).replace(' ', '').split(',') if x != '']
        if len(v) != 10:
            continue
        rows.append(dict(band=v[0], ul_min=v[1], ul_max=v[2], dl_min=v[3], dl_max=v[4], ul_step=v[5], dl_step=v[6],
                         n_offs_ul=v[7], n_offs_dl=v[8], raster_khz=v[9]))
    if not rows:
        raise SystemExit('STOP: nr_bandtable[] parsed empty')
    return rows


def parse_syncraster(text):
    rows = []
    for m in re.finditer(r'\{\s*(-?\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\}', _block(text, 'sync_raster')):
        b, s, f, st, l = (int(x) for x in m.groups())
        rows.append(dict(band=b, ssb_scs_idx=s, first=f, step=st, last=l))
    return rows


def parse_coreset(text):
    tables = {}
    for m in re.finditer(r'int32_t\s+table_38213_13_(\d+)_c(\d)\[\d+\]\s*=\s*\{([^}]*)\}', text):
        t, c, body = int(m.group(1)), int(m.group(2)), m.group(3)
        if t > 10:
            continue
        vals = []
        for x in body.split(','):
            x = x.strip()
            if not x:
                continue
            vals.append(RESERVED if x == 'reserved' else int(x))
        tables.setdefault(t, {})[c] = vals
    return tables


def load(oai_dir):
    d = Path(oai_dir).expanduser()
    common = d / 'common/utils/nr/nr_common.c'
    mac = d / 'openair2/LAYER2/NR_MAC_COMMON/nr_mac_common.c'
    if not common.is_file():
        raise SystemExit(f'STOP: {common} not found; export OAI_DIR (Chapter 4) or pass --oai-dir')
    t = common.read_text(errors='replace')
    coreset = parse_coreset(mac.read_text(errors='replace')) if mac.is_file() else {}
    return parse_bandtable(t), parse_syncraster(t), coreset


# ----------------------------------------------------------------------------------------------------------
# The arithmetic (TS 38.104 5.4.2 / 5.4.3, mirrored from OAI nr_common.c). Frequencies are exact Fractions in kHz.
# ----------------------------------------------------------------------------------------------------------

SEGMENTS = [  # (F_REF-Offs kHz, dF_Global kHz, N_REF-Offs, N first, N last)
    (Fr(0), Fr(5), 0, 0, 599999),
    (Fr(3000000), Fr(15), 600000, 600000, 2016666),
    (Fr(24250080), Fr(60), 2016667, 2016667, 3279165),
]


def arfcn_to_khz(n):
    for f0, df, n0, lo, hi in SEGMENTS:
        if lo <= n <= hi:
            return f0 + df * (n - n0)
    raise ValueError(f'NR-ARFCN {n} outside 0..3279165')


def khz_to_arfcn(f_khz):
    f_khz = Fr(f_khz)
    for f0, df, n0, lo, hi in SEGMENTS:
        n = n0 + (f_khz - f0) / df
        if lo <= n <= hi + 1:
            if n.denominator != 1:
                raise ValueError(f'{float(f_khz)/1000:.6f} MHz is not on the {df} kHz global grid of its range')
            return int(n)
    raise ValueError('frequency outside the NR-ARFCN ranges')


def gscn_to_khz(g):
    if 2 <= g <= 7498:
        n, r = divmod(g + 1, 3)          # GSCN = 3N + (M-3)/2, M in {1,3,5}
        m = 2 * r + 1
        return Fr(n * 1200) + Fr(m * 50)
    if 7499 <= g <= 22255:
        return Fr(3000000) + Fr(1440) * (g - 7499)
    if 22256 <= g <= 26639:
        return Fr(24250080) + Fr(17280) * (g - 22256)
    raise ValueError(f'GSCN {g} outside 2..26639')


def scs_idx(khz):
    return {15: 0, 30: 1, 60: 2, 120: 3, 240: 4, 480: 5, 960: 6}[int(khz)]


def oai_kssb(ssb_arfcn, pa_arfcn, ssb_scs_i):
    """get_ssb_subcarrier_offset() with an exactness check OAI does not make."""
    diff = ssb_arfcn - pa_arfcn
    scaling = 3 if pa_arfcn < 600000 else 1
    if ssb_scs_i > 2:
        scaling <<= (ssb_scs_i - 2)
    limit = 24 if ssb_scs_i == 1 else 12
    exact = diff % scaling == 0
    k = (diff // scaling) % limit
    ok = exact and not (ssb_scs_i == 1 and k % 2)
    return k, ok


def oai_offset_to_pointa(ssb_arfcn, pa_arfcn, ssb_scs_i, fr2):
    """get_ssb_offset_to_pointA(); returns (value, ok) with OAI's two assertions."""
    diff = ssb_arfcn - pa_arfcn
    s5 = 3 if pa_arfcn < 600000 else 1
    scaling = (1 << (ssb_scs_i - 2)) if pa_arfcn >= 2016667 else (1 << ssb_scs_i)
    scaled = diff // (s5 * scaling)
    off_scale = (1 << (ssb_scs_i - 2)) if fr2 else (1 << ssb_scs_i)
    val = ((scaled // 12) - 10) * off_scale
    return val, (val >= 0 and val % off_scale == 0)


def classify(r):
    b = r['band']
    if 254 <= b <= 256:
        return 'NTN (satellite) FR1', 'FDD'
    if 510 <= b <= 512:
        return 'NTN (satellite) Ka', 'FDD'
    fr = 'FR2' if max(r['dl_max'], r['ul_max']) >= 24250000 else 'FR1'
    if r['ul_max'] == 0:
        return fr, 'SDL'
    if r['dl_max'] == 0:
        return fr, 'SUL'
    if (r['ul_min'], r['ul_max']) == (r['dl_min'], r['dl_max']):
        return fr, 'TDD'
    return fr, 'FDD'


def merged(bands, sync):
    out = {}
    for r in bands:
        b = r['band']
        e = out.setdefault(b, dict(r, rasters=set()))
        e['rasters'].add(r['raster_khz'])
    for b, e in out.items():
        e['fr'], e['duplex'] = classify(e)
        e['ssb'] = sorted({s['ssb_scs_idx'] for s in sync if s['band'] == b})
        e['gscn'] = [(s['ssb_scs_idx'], s['first'], s['step'], s['last']) for s in sync if s['band'] == b]
    return [out[b] for b in sorted(out)]


def mhz(khz):
    return (f'{khz/1000:.3f}'.rstrip('0').rstrip('.')) if khz else '-'


def rng(lo, hi):
    return '-' if not hi else f'{mhz(lo)}-{mhz(hi)}'


SSB_KHZ = {0: 15, 1: 30, 3: 120, 4: 240}


def cmd_list(bands, sync, a):
    rows = merged(bands, sync)
    want = a.fr
    def keep(e):
        if want == 'all':
            return True
        if want == 'ntn':
            return e['fr'].startswith('NTN')
        return e['fr'].lower() == want
    rows = [e for e in rows if keep(e)]
    head = ['band', 'range', 'duplex', 'UL MHz', 'DL MHz', 'UL-DL MHz', 'ch raster kHz', 'SSB SCS kHz', 'GSCN range']
    table = []
    for e in rows:
        spacing = '-'
        if e['duplex'] == 'FDD':
            spacing = f"{(e['ul_min'] - e['dl_min'])/1000:+g}"
        elif e['duplex'] == 'TDD':
            spacing = '0'
        g = '; '.join(f"{SSB_KHZ.get(s, s)}k: {f}-{l}" + (f'/{st}' if st != 1 else '') for s, f, st, l in e['gscn']) or '-'
        table.append([f"n{e['band']}", e['fr'], e['duplex'], rng(e['ul_min'], e['ul_max']), rng(e['dl_min'], e['dl_max']),
                      spacing, ','.join(str(x) for x in sorted(e['rasters'])),
                      ','.join(str(SSB_KHZ.get(s, s)) for s in e['ssb']) or '-', g])
    if a.format == 'csv':
        print(','.join(head))
        for t in table:
            print(','.join('"' + c + '"' if ',' in c or ';' in c else c for c in t))
    elif a.format == 'md':
        print('| ' + ' | '.join(head) + ' |')
        print('|' + '---|' * len(head))
        for t in table:
            print('| ' + ' | '.join(t) + ' |')
    else:
        w = [max(len(h), *(len(t[i]) for t in table)) for i, h in enumerate(head)]
        print('  '.join(h.ljust(w[i]) for i, h in enumerate(head)))
        for t in table:
            print('  '.join(c.ljust(w[i]) for i, c in enumerate(t)))
    print(f'\n{len(table)} bands from nr_bandtable[]; GSCN "/k" means every k-th GSCN.', file=sys.stderr)


def cmd_band(bands, sync, a):
    rows = [e for e in merged(bands, sync) if e['band'] == a.band]
    if not rows:
        raise SystemExit(f'STOP: n{a.band} is not in this OAI tree\'s nr_bandtable[]; OAI cannot run it without a source change')
    e = rows[0]
    print(f"n{e['band']}: {e['fr']}, {e['duplex']}")
    print(f"  UL {rng(e['ul_min'], e['ul_max'])} MHz   DL {rng(e['dl_min'], e['dl_max'])} MHz")
    for r in [r for r in bands if r['band'] == a.band]:
        print(f"  channel raster {r['raster_khz']} kHz: DL N_REF from {r['n_offs_dl']} step {r['dl_step']}"
              f"   UL N_REF from {r['n_offs_ul']} step {r['ul_step']}")
    for s, f, st, l in e['gscn']:
        lo, hi = gscn_to_khz(f), gscn_to_khz(l)
        print(f"  SSB {SSB_KHZ.get(s, s)} kHz: GSCN {f}..{l} step {st}  (SS_REF {float(lo)/1000:.3f}..{float(hi)/1000:.3f} MHz)")


def raster_entry(bands, band, scs, want_raster):
    rows = [r for r in bands if r['band'] == band]
    if not rows:
        raise SystemExit(f'STOP: n{band} is not in nr_bandtable[] of this OAI tree')
    if want_raster:
        rows2 = [r for r in rows if r['raster_khz'] == want_raster]
    else:
        rows2 = [r for r in rows if r['raster_khz'] == scs] or [r for r in rows if r['raster_khz'] == 100] or rows
    if not rows2:
        raise SystemExit(f'STOP: n{band} has no {want_raster} kHz channel raster here; it has '
                         + ', '.join(str(r['raster_khz']) for r in rows))
    return rows2[0]


def coreset_table(ssb_khz, pdcch_khz, min_bw_40):
    key = {(15, 15): 1, (15, 30): 2, (30, 15): 5 if min_bw_40 else 3, (30, 30): 6 if min_bw_40 else 4,
           (120, 60): 7, (120, 120): 8, (240, 60): 9, (240, 120): 10}
    return key.get((ssb_khz, pdcch_khz))


def cmd_plan(bands, sync, coreset, a):
    scs = int(a.scs)
    ssb_scs = int(a.ssb_scs or (scs if scs in (15, 30, 120) else (120 if scs == 60 else 30)))
    r = raster_entry(bands, a.band, scs, a.raster_khz)
    fr, duplex = classify(r)
    if duplex == 'SUL':
        raise SystemExit('STOP: a supplementary-uplink band carries no SSB; plan its paired DL band instead')
    fr2 = fr == 'FR2' or a.band >= 510
    # 1. snap the requested centre to the channel raster
    n_want = khz_to_arfcn_nearest(Fr(str(a.centre_mhz)) * 1000)
    step, n0 = r['dl_step'], r['n_offs_dl']
    n_ctr = n0 + round((n_want - n0) / step) * step
    f_ctr = arfcn_to_khz(n_ctr)
    # 2. resource grid and point A (F_REF = point A + N_RB*6*SCS for even and odd N_RB alike)
    half = Fr(a.prb * 6 * scs)
    f_pa = f_ctr - half
    try:
        n_pa = khz_to_arfcn(f_pa)
    except ValueError as exc:
        raise SystemExit(f'STOP: point A {float(f_pa)/1000:.4f} MHz not representable: {exc}')
    grid_lo, grid_hi = f_pa, f_pa + 2 * half
    print(f'n{a.band} {duplex} {fr}: {a.prb} PRB x 12 x {scs} kHz = {float(2*half)/1000:g} MHz grid')
    print(f'  requested centre {a.centre_mhz} MHz -> on {r["raster_khz"]} kHz channel raster: '
          f'{float(f_ctr)/1000:.4f} MHz (NR-ARFCN {n_ctr})'
          + ('' if n_ctr == n_want else '  [moved to the nearest raster point]'))
    print(f'  point A {float(f_pa)/1000:.4f} MHz  dl_absoluteFrequencyPointA = {n_pa}')
    inside = r['dl_min'] <= grid_lo and grid_hi <= r['dl_max']
    print(f'  grid {float(grid_lo)/1000:.4f}-{float(grid_hi)/1000:.4f} MHz inside DL band edges: {"yes" if inside else "NO"}'
          '  (also check the nominal channel edges and your licence)')
    if duplex == 'FDD':
        off = Fr(r['ul_min'] - r['dl_min'])
        try:
            print(f'  UL: centre {float(f_ctr+off)/1000:.4f} MHz, ul_absoluteFrequencyPointA = {khz_to_arfcn(f_pa + off)}'
                  f'  (UL offset {float(off)/1000:+g} MHz)')
        except ValueError as exc:
            print(f'  UL point A not on the global grid: {exc}')
    elif duplex == 'TDD':
        print(f'  TDD: ul_absoluteFrequencyPointA = dl_absoluteFrequencyPointA = {n_pa}; add a TDD pattern (Chapter 6)')
    # 3. SSB candidates on the synchronisation raster
    si = scs_idx(ssb_scs)
    gs = [s for s in sync if s['band'] == a.band and s['ssb_scs_idx'] == si]
    if not gs:
        raise SystemExit(f'STOP: n{a.band} has no {ssb_scs} kHz SSB entry in sync_raster[]; try --ssb-scs '
                         + '/'.join(str(SSB_KHZ.get(s['ssb_scs_idx'])) for s in sync if s['band'] == a.band))
    half_ssb = Fr(120 * ssb_scs)
    tno = coreset_table(ssb_scs, scs, a.min_bw_40)
    ctab = coreset.get(tno, {})
    found = 0
    print(f'  SSB {ssb_scs} kHz candidates (OAI-derived k_SSB/offsetToPointA; CORESET#0 from TS 38.213 Table 13-{tno}):')
    print('    GSCN   SS_REF MHz    absoluteFrequencySSB  k_SSB  offsetToPointA  UE --ssb  SSB CRB  CORESET#0 indices that fit')
    for s in gs:
        for g in range(s['first'], s['last'] + 1, s['step']):
            f = gscn_to_khz(g)
            if not (grid_lo <= f - half_ssb and f + half_ssb <= grid_hi):
                continue
            try:
                n_ssb = khz_to_arfcn(f)
            except ValueError:
                continue
            k, kok = oai_kssb(n_ssb, n_pa, si)
            o, ook = oai_offset_to_pointa(n_ssb, n_pa, si, fr2)
            if not (kok and ook):
                continue
            # first common RB (in data-SCS RBs) overlapping the SSB's lowest subcarrier
            ssb_first = f - half_ssb
            crb = int((ssb_first - f_pa) // Fr(12 * scs))
            fits = []
            if ctab:
                for idx, (nrb, off) in enumerate(zip(ctab.get(2, []), ctab.get(4, []))):
                    if nrb is RESERVED or off is RESERVED:
                        continue
                    if k and (tno, idx) in ((7, 8), (7, 10), (8, 4), (8, 6), (10, 4), (10, 6)):
                        off -= 1          # OAI: 'condition A' only when k_SSB == 0
                    start = crb - off
                    if start >= 0 and start + nrb <= a.prb:
                        fits.append(f'{idx}({nrb}RB@{start})')
            fit_s = ' '.join(fits) if fits else ('none: move the SSB or centre' if ctab
                                                 else 'Table 13-%s not found; OAI asserts in the rfsim twin' % tno)
            print(f'    {g:<6} {float(f)/1000:<13.4f} {n_ssb:<21} {k:<6} {o:<15} {ue_ssb(o, k, scs, fr2):<9} {crb:<8} {fit_s}')
            found += 1
            if found >= a.max:
                print('    ... (more; raise --max)')
                return
    if not found:
        print('    none: no SSB raster point fits inside this grid with valid OAI offsets; move the centre or widen the grid')


def ue_ssb(off, k, scs, fr2):
    """nr-uesoftmodem --ssb: first SSB subcarrier counted in data-SCS subcarriers from point A"""
    ref = 60 if fr2 else 15
    if fr2 and k:
        return '?'
    num = off * 12 * ref + k * 15
    return num // scs if num % scs == 0 else '?'


def khz_to_arfcn_nearest(f_khz):
    for f0, df, n0, lo, hi in SEGMENTS:
        n = n0 + (f_khz - f0) / df
        if lo <= n <= hi + 1:
            return int(round(n))
    raise SystemExit('STOP: frequency outside the NR-ARFCN ranges')


# ----------------------------------------------------------------------------------------------------------
# Self-test: known configurations from our lab and from OAI's own reference configs
# ----------------------------------------------------------------------------------------------------------

MINI = '''
const nr_bandentry_t nr_bandtable[] = {{1,    1920000,  1980000,  2110000,  2170000, 20, 20,  384000,  422000, 100},
 {75, 000, 000, 1432000, 1517000, 0, 20, 0, 286400, 100},
 {78, 3300000, 3800000, 3300000, 3800000, 1, 1, 620000, 620000, 15},
 {78, 3300000, 3800000, 3300000, 3800000, 2, 2, 620000, 620000, 30},
 {84, 1920000, 1980000, 000, 000, 20, 0, 384000, 0, 100},
 {257, 26500080, 29500000, 26500080, 29500000, 2, 2, 2054167, 2054167, 120}};
const sync_raster_t sync_raster[] = { {1, 0, 5279, 1, 5419}, {78, 1, 7711, 1, 8051}, {257, 3, 22388, 1, 22558}, };
const int32_t table_38213_13_1_c2[16] = {24, 24, 24, 24, 24, 24, 48, 48, 48, 48, 48, 48, 96, 96, 96, reserved};
const int32_t table_38213_13_1_c4[16] = { 0,  2,  4,  0,  2,  4, 12, 16, 12, 16, 12, 16, 38, 38, 38, reserved};
const float   table_38213_13_11_c3[16] = { 1, 0.5f, 1, 0.5f};
'''


def selftest():
    bands, sync = parse_bandtable(MINI), parse_syncraster(MINI)
    cs = parse_coreset(MINI)
    assert len(bands) == 6 and len(sync) == 3 and cs[1][2][7] == 48 and cs[1][4][7] == 16
    m = {e['band']: e for e in merged(bands, sync)}
    assert (m[1]['duplex'], m[75]['duplex'], m[78]['duplex'], m[84]['duplex'], m[257]['fr']) == ('FDD', 'SDL', 'TDD', 'SUL', 'FR2')
    print('PASS: table parsing and duplex classification (FDD, SDL, TDD, SUL, FR2)')
    # our n1 cell: SSB 432970, point A 432034 -> k_SSB 0, offsetToPointA 16, GSCN 5411
    assert arfcn_to_khz(432970) == 2164850 and khz_to_arfcn(2164850) == 432970 and gscn_to_khz(5411) == 2164850
    assert oai_kssb(432970, 432034, 0) == (0, True) and oai_offset_to_pointa(432970, 432034, 0, False) == (16, True)
    print('PASS: as-built n1 tuple 432970/432034 -> GSCN 5411, k_SSB 0, offsetToPointA 16 (as OAI computes)')
    assert (432970 - 422000) % 20 == 10
    print('PASS: as-built n1 centre 2164.85 MHz is NOT on the 100 kHz channel raster ((432970-422000)/20 = 548.5)')
    # OAI reference n78: gnb.sa.band78.fr1.106PRB.usrpb210.conf SSB 641280 point A 640008
    assert arfcn_to_khz(641280) == 3619200 and oai_kssb(641280, 640008, 1) == (0, True)
    assert oai_offset_to_pointa(641280, 640008, 1, False) == (86, True)
    print('PASS: OAI n78 reference 641280/640008 -> 3619.2 MHz, k_SSB 0, offsetToPointA 86')
    # OAI reference FR2: gnb.sa.band257.u3.32prb.usrpx410.conf SSB 2071387 point A 2071003
    assert oai_kssb(2071387, 2071003, 3) == (0, True) and oai_offset_to_pointa(2071387, 2071003, 3, True) == (12, True)
    assert arfcn_to_khz(2071387) == 27533280
    print('PASS: OAI n257 X410 reference 2071387/2071003 -> 27533.28 MHz, k_SSB 0, offsetToPointA 12')
    assert gscn_to_khz(7929) == 3619200 and gscn_to_khz(22470) == arfcn_to_khz(2078299)
    print('PASS: GSCN formulas in all three ranges (5411, 7929, 22470)')
    assert (ue_ssb(16, 0, 15, False), ue_ssb(86, 0, 30, False), ue_ssb(8, 0, 120, True)) == (192, 516, 48)
    print('PASS: UE --ssb 192 (our n1), 516 (OAI n78 rfsim), 48 (OAI FR2 CI) reproduced')
    try:
        khz_to_arfcn(Fr(2164852))
        raise AssertionError('off-grid frequency accepted')
    except ValueError:
        pass
    print('PASS: off-grid frequency refused instead of rounded')
    print('SELFTEST PASS (no OAI tree, no radio)')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--oai-dir', default=os.environ.get('OAI_DIR', '~/openairinterface5g'))
    p.add_argument('--selftest', action='store_true')
    sub = p.add_subparsers(dest='cmd')
    l = sub.add_parser('list'); l.add_argument('--fr', default='all', choices=['all', 'fr1', 'fr2', 'ntn'])
    l.add_argument('--format', default='text', choices=['text', 'md', 'csv'])
    b = sub.add_parser('band'); b.add_argument('band', type=int)
    x = sub.add_parser('arfcn'); x.add_argument('mhz', type=str)
    y = sub.add_parser('freq'); y.add_argument('arfcn', type=int)
    z = sub.add_parser('gscn'); z.add_argument('gscn', type=int)
    pl = sub.add_parser('plan')
    pl.add_argument('--band', type=int, required=True); pl.add_argument('--scs', type=int, required=True)
    pl.add_argument('--prb', type=int, required=True); pl.add_argument('--centre-mhz', type=float, required=True)
    pl.add_argument('--ssb-scs', type=int); pl.add_argument('--raster-khz', type=int)
    pl.add_argument('--min-bw-40', action='store_true', help='band minimum channel bandwidth is 40 MHz (e.g. n79)')
    pl.add_argument('--max', type=int, default=12)
    a = p.parse_args()
    if a.selftest:
        return selftest()
    if a.cmd in ('arfcn', 'freq', 'gscn'):
        if a.cmd == 'arfcn':
            print(khz_to_arfcn(Fr(a.mhz) * 1000))
        elif a.cmd == 'freq':
            print(f'{float(arfcn_to_khz(a.arfcn))/1000:.5f} MHz')
        else:
            print(f'{float(gscn_to_khz(a.gscn))/1000:.5f} MHz')
        return
    bands, sync, coreset = load(a.oai_dir)
    if a.cmd == 'band':
        cmd_band(bands, sync, a)
    elif a.cmd == 'plan':
        cmd_plan(bands, sync, coreset, a)
    else:
        if a.cmd is None:
            a.fr, a.format = 'all', 'text'
        cmd_list(bands, sync, a)


if __name__ == '__main__':
    try:
        main()
    except ValueError as exc:
        raise SystemExit(f'STOP: {exc}')

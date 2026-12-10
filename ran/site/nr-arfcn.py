#!/usr/bin/env python3
"""Band n1, 52 PRB @ 15 kHz: compute the three OAI frequency values for a wanted DL carrier centre.

  ran/site/nr-arfcn.py 2164.85      ->  SSB_ARFCN=432970 DL_POINTA_ARFCN=432034 UL_POINTA_ARFCN=394034 GSCN=5411 ...
The SSB is placed on the nearest synchronization raster point (TS 38.101-1 5.4.3: FR1 < 3 GHz,
SS_REF = N*1200 kHz + M*50 kHz, M in {1,3,5}) and the carrier centred on it, which gives k_SSB = 0 and
offsetToPointA = 26 PRB, exactly like the verified as-built cell (2164.85 MHz).
The whole 10 MHz carrier must lie inside n1 DL 2110-2170 MHz; UL is DL - 190 MHz.
"""
import sys

def compute(want_mhz):
    best = None
    for n in range(1, 2500):
        for m in (1, 3, 5):
            f = n * 1.2 + m * 0.05
            gscn = 3 * n + (m - 3) // 2
            if best is None or abs(f - want_mhz) < abs(best[0] - want_mhz):
                best = (round(f, 3), gscn)
    ssb, gscn = best
    pointa = round(ssb - 26 * 0.18, 3)                   # 26 PRB x 180 kHz below the centre
    lo, hi = pointa, round(pointa + 52 * 0.18, 3)
    if lo < 2110 or hi > 2170:
        raise SystemExit(f"carrier {lo}-{hi} MHz falls outside band n1 DL (2110-2170 MHz)")
    to_arfcn = lambda mhz: round(mhz / 0.005)            # NR-ARFCN, F_REF < 3 GHz: 5 kHz raster
    return {"DL_CENTER_MHZ": ssb, "GSCN": gscn, "SSB_ARFCN": to_arfcn(ssb), "DL_POINTA_ARFCN": to_arfcn(pointa),
            "UL_POINTA_ARFCN": to_arfcn(round(pointa - 190, 3)), "UL_CENTER_MHZ": round(ssb - 190, 3),
            "CARRIER_MHZ": f"{lo}-{hi}"}

if __name__ == "__main__":
    r = compute(float(sys.argv[1]) if len(sys.argv) > 1 else 2164.85)
    print(" ".join(f"{k}={v}" for k, v in r.items()))

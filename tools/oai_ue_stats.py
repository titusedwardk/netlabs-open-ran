#!/usr/bin/env python3
"""Per-UE radio statistics (RSRP, PH, PUSCH SNR, MCS, BLER, MAC bytes) from an OAI gNB log over a wall-clock window.

  python3 tools/oai_ue_stats.py <gnb_N.log> <run start HH:MM:SS> <window start HH:MM:SS> <window end HH:MM:SS>

OAI logs carry no timestamps: time = run start + 8 s + (Frame.Slot lines x 1.28 s), so windows are good to ~10 s.
The run start is the time in the run folder name (captures/run_YYYYMMDD_HHMMSS). Used for report section 13.9.
"""
import re, sys, datetime as dt
fn, start, w0, w1 = sys.argv[1:5]
T0 = dt.datetime.strptime(start, "%H:%M:%S"); W0 = dt.datetime.strptime(w0, "%H:%M:%S"); W1 = dt.datetime.strptime(w1, "%H:%M:%S")
fs = 0; rf = False; now = T0; cur = None; S = {}
ansi = re.compile(r"\x1b\[[0-9;]*m")
for line in open(fn, errors="replace"):
    line = ansi.sub("", line)
    if "RU 0 RF started" in line: rf = True; rfs = fs
    if "Frame.Slot" in line: fs += 1; now = T0 + dt.timedelta(seconds=8 + fs * 1.28); continue
    if not (W0 <= now <= W1): continue
    m = re.search(r"UE RNTI (\w{4}) .*?(in-sync|out-of-sync) PH (-?\d+) dB PCMAX (-?\d+) dBm, average RSRP (-?\d+)", line)
    if m: cur = m.group(1); s = S.setdefault(cur, {"n":0,"rsrp":[],"ph":[],"oos":0,"dlmcs":[],"dlbler":[],"ulmcs":[],"ulbler":[],"snr":[],"tx":[],"rx":[],"t":[]}); s["n"]+=1; s["rsrp"].append(int(m.group(5))); s["ph"].append(int(m.group(3))); s["oos"] += m.group(2)=="out-of-sync"; s["t"].append(now); continue
    m = re.search(r"UE (\w{4}): dlsch_rounds.*BLER ([\d.]+) MCS \(\d\) (\d+)", line)
    if m and m.group(1) in S: S[m.group(1)]["dlbler"].append(float(m.group(2))); S[m.group(1)]["dlmcs"].append(int(m.group(3))); continue
    m = re.search(r"UE (\w{4}): ulsch_rounds.*BLER ([\d.]+) MCS \(\d\) (\d+).*SNR ([\d.-]+) dB", line)
    if m and m.group(1) in S: S[m.group(1)]["ulbler"].append(float(m.group(2))); S[m.group(1)]["ulmcs"].append(int(m.group(3))); S[m.group(1)]["snr"].append(float(m.group(4))); continue
    m = re.search(r"UE (\w{4}): MAC:\s+TX\s+(\d+) RX\s+(\d+) bytes", line)
    if m and m.group(1) in S: S[m.group(1)]["tx"].append(int(m.group(2))); S[m.group(1)]["rx"].append(int(m.group(3)))
rng = lambda a, f="%.0f": (f % min(a) + ".." + f % max(a) + " (avg " + f % (sum(a)/len(a)) + ")") if a else "-"
for r, s in S.items():
    if s["n"] < 3: continue
    dur = (s["t"][-1] - s["t"][0]).total_seconds() or 1
    print(f"RNTI {r}: {s['t'][0]:%H:%M:%S}-{s['t'][-1]:%H:%M:%S}, samples {s['n']}, out-of-sync {s['oos']}")
    print(f"   RSRP dBm {rng(s['rsrp'])} | UL SNR dB {rng(s['snr'],'%.1f')} | PH dB {rng(s['ph'])}")
    print(f"   DL MCS {rng(s['dlmcs'])}  DL BLER {rng(s['dlbler'],'%.3f')} | UL MCS {rng(s['ulmcs'])}  UL BLER {rng(s['ulbler'],'%.3f')}")
    if len(s['tx']) > 1: print(f"   MAC bytes in window: DL {s['tx'][-1]-s['tx'][0]:,}  UL {s['rx'][-1]-s['rx'][0]:,}  (~{(s['tx'][-1]-s['tx'][0])*8/dur/1000:.0f} / {(s['rx'][-1]-s['rx'][0])*8/dur/1000:.0f} kbit/s)")

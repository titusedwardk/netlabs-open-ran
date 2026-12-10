# Extract VoNR/ViNR metrics from the laptop's N2/N3 capture (wg0): SIP call flow (ESP null => readable),
# NGAP PDU Session Resource Modify request->response latency, and RTP loss/jitter per flow.
# usage: python3 volte_metrics.py <n2n3.pcap> <start HH:MM:SS local> <end HH:MM:SS local> > out.json
import struct, sys, re, json, time, collections, datetime
fn, t0s, t1s = sys.argv[1:4]
day = datetime.date.today()
def ep(s): return time.mktime(datetime.datetime.combine(day, datetime.time.fromisoformat(s)).timetuple())
T0, T1 = ep(t0s), ep(t1s)
LAPTOP = "10.200.0.2"
f = open(fn, "rb"); gh = f.read(24)
FRAC = 1e9 if gh[:4] == bytes.fromhex("4d3cb2a1") else 1e6  # nanosecond vs microsecond pcap
sip = []; ngap = []; rtp = collections.defaultdict(list); malformed = collections.Counter()
while True:
    h = f.read(16)
    if len(h) < 16: break
    ts, us, incl, _ = struct.unpack("<IIII", h)
    if ts < T0: f.seek(incl, 1); continue
    if ts > T1: break
    p = f.read(incl); t = ts + us / FRAC
    if p[0] >> 4 != 4: continue
    ihl = (p[0] & 15) * 4; src = ".".join(map(str, p[12:16]))
    if p[9] == 132:  # SCTP -> NGAP
        s = p[ihl:]; off = 12
        while off + 16 <= len(s):
            ctype, clen = s[off], struct.unpack(">H", s[off + 2:off + 4])[0]
            if clen < 4: break
            if ctype == 0:
                d = s[off + 16:off + clen]
                if len(d) >= 2: ngap.append((t, "UL" if src == LAPTOP else "DL", d[0] & 0xe0, d[1]))
            off += (clen + 3) & ~3
        continue
    if p[9] != 17: continue
    sp, dp = struct.unpack(">HH", p[ihl:ihl + 4])
    if 2152 not in (sp, dp): continue
    up = src == LAPTOP
    g = p[ihl + 8:]; off = 12; qfi = None
    while off < len(g) and g[off - 1]:
        l = g[off] * 4; qfi = g[off + 2] & 0x3f; nxt = g[off + l - 1]; off += l
        if nxt == 0: break
    inner = g[off:]
    if not inner: continue
    if inner[0] >> 4 != 4: malformed["UL" if up else "DL"] += 1; continue
    s_ = ".".join(map(str, inner[12:16])); d_ = ".".join(map(str, inner[16:20]))
    if not (s_.startswith("10.46.") or d_.startswith("10.46.")): continue
    proto = inner[9]; il = (inner[0] & 15) * 4
    if proto == 17:
        isp, idp = struct.unpack(">HH", inner[il:il + 4]); pl = inner[il + 8:]
        if min(isp, idp) >= 10000 and len(pl) >= 12 and pl[0] >> 6 == 2 and not (200 <= pl[1] <= 204):
            seq, rts = struct.unpack(">HI", pl[2:8]); pt = pl[1] & 0x7f
            rtp[(s_, isp, d_, idp, "UL" if up else "DL")].append((t, seq, rts, pt, qfi, len(inner)))
            continue
    m = re.search(rb"^(INVITE|ACK|BYE|CANCEL|PRACK|UPDATE|REGISTER|SIP/2\.0 \d{3})", inner[il:], re.M) or \
        re.search(rb"(INVITE sip|ACK sip|BYE sip|CANCEL sip|REGISTER sip|SIP/2\.0 \d{3})", inner)
    if m:
        cid = re.search(rb"Call-ID: *([^\r\n]+)", inner); cs = re.search(rb"CSeq: *(\d+) (\w+)", inner)
        rs = re.search(rb"Reason: *([^\r\n]+)", inner)
        sip.append(dict(t=t, dir="UL" if up else "DL", ue=s_ if up else d_, first=m.group(1).decode(errors="replace").split(" sip")[0],
                        callid=cid.group(1).decode(errors="replace")[:60] if cid else "", cseq=cs.group(2).decode() if cs else "",
                        reason=rs.group(1).decode(errors="replace")[:80] if rs else ""))
# NGAP PDU Session Resource Modify (procedure code 26): DL initiating -> UL successful outcome
mod = []; pending = []
for t, dirn, typ, pc in ngap:
    if pc != 26: continue
    if dirn == "DL" and typ == 0x00: pending.append(t)
    elif dirn == "UL" and typ == 0x20:
        # match the nearest earlier unanswered request (requests the gNB never answered, e.g. while it
        # was crashing, stay unmatched); a Modify round trip includes the RRCReconfiguration over the air
        cand = [x for x in pending if 0 <= t - x < 3.0]
        if cand:
            a = max(cand); pending.remove(a); mod.append((a, t))
# RTP stats (RFC 3550 interarrival jitter; clock 16 kHz for AMR-WB, 90 kHz for H.264)
flows = []
for k, pk in rtp.items():
    if len(pk) < 50: continue
    pk.sort(); pts = collections.Counter(x[3] for x in pk).most_common(1)[0][0]
    clock = 90000 if any(x[5] > 400 for x in pk[:200]) else 16000
    seqs = [x[1] for x in pk]; ext = []; base = 0; last = seqs[0]
    for sq in seqs:
        if sq < last - 30000: base += 65536
        ext.append(base + sq); last = sq
    expected = max(ext) - min(ext) + 1; lost = expected - len(set(ext))
    J = 0.0; prev = None
    for (t, sq, rts, pt, q, ln) in pk:
        if prev:
            D = (t - prev[0]) - (rts - prev[1]) / clock
            J += (abs(D) - J) / 16
        prev = (t, rts)
    dur = pk[-1][0] - pk[0][0]
    flows.append(dict(src=k[0], sport=k[1], dst=k[2], dport=k[3], dir=k[4], media="video" if clock == 90000 else "audio",
                      pkts=len(pk), start=time.strftime("%H:%M:%S", time.localtime(pk[0][0])), dur_s=round(dur, 1),
                      kbps=round(sum(x[5] for x in pk) * 8 / max(dur, 1e-3) / 1000, 1), expected=expected, lost=lost,
                      loss_pct=round(100 * lost / expected, 3), jitter_ms=round(J * 1000, 2),
                      qfis=sorted(set(x[4] for x in pk))))
out = dict(window=[t0s, t1s], sip=[dict(s, t=time.strftime("%H:%M:%S", time.localtime(s["t"])) + ".%03d" % int(s["t"] % 1 * 1000)) for s in sip],
           modify=[dict(req=time.strftime("%H:%M:%S", time.localtime(a)), ms=round((b - a) * 1000, 1)) for a, b in mod],
           rtp=sorted(flows, key=lambda x: x["start"]), malformed=dict(malformed),
           ngap_counts=collections.Counter(f"{d}:{typ:#x}:{pc}" for _, d, typ, pc in ngap).most_common(30))
print(json.dumps(out, indent=1))

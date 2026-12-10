# Count IMS media on N3 (laptop wg0 capture): well-formed RTP per phone/direction/QFI and malformed (SDAP-prefixed) packets.
# usage: python3 n3rtp.py <n2n3.pcap> <seconds_back>
import struct, sys, time, collections
fn, back = sys.argv[1], float(sys.argv[2])
f = open(fn, "rb"); f.read(24); since = time.time() - back
rtp = collections.Counter(); bad = collections.Counter()
while True:
    h = f.read(16)
    if len(h) < 16: break
    ts, us, incl, _ = struct.unpack("<IIII", h)
    if ts < since: f.seek(incl, 1); continue
    p = f.read(incl)
    if p[0] >> 4 != 4 or p[9] != 17: continue
    ihl = (p[0] & 15) * 4
    if 2152 not in struct.unpack(">HH", p[ihl:ihl + 4]): continue
    up = ".".join(map(str, p[12:16])) == "10.200.0.2"
    g = p[ihl + 8:]; off = 12; qfi = None
    while off < len(g) and g[off - 1]:
        l = g[off] * 4; qfi = g[off + 2] & 0x3f; nxt = g[off + l - 1]; off += l
        if nxt == 0: break
    inner = g[off:]
    if not inner: continue
    if inner[0] >> 4 != 4:
        bad[("UL" if up else "DL", qfi, "%02x" % inner[0])] += 1; continue
    if inner[9] != 17: continue
    s = ".".join(map(str, inner[12:16])); d = ".".join(map(str, inner[16:20]))
    il = (inner[0] & 15) * 4; sp, dp = struct.unpack(">HH", inner[il:il + 4])
    if s.startswith("10.46.") and d.startswith("10.46.") and min(sp, dp) >= 10000:
        phone = s if up else d
        rtp[(phone, "UL" if up else "DL", qfi)] += 1
print("RTP (well-formed):", dict(rtp) or "none")
print("malformed (non-IPv4 payload):", dict(bad) or "none")

# Scan N2 (SCTP/NGAP) in a raw-IP pcap for 5GMM/5GSM NAS messages (works because NAS ciphering is NEA0).
import struct, sys, time, re
MT = {0x41:"RegReq",0x42:"RegAccept",0x43:"RegComplete",0x44:"RegReject",0x45:"DeregReq(UE)",0x46:"DeregAccept(UE)",
      0x47:"DeregReq(NW)",0x4c:"ServiceReq",0x4d:"ServiceReject",0x4e:"ServiceAccept",0x56:"AuthReq",0x57:"AuthResp",
      0x5d:"SecModeCmd",0x5e:"SecModeComplete",0x5f:"SecModeReject",0x67:"ULNASTransport",0x68:"DLNASTransport",0x54:"ConfigUpdateCmd"}
SM = {0xc1:"PDUEstReq",0xc2:"PDUEstAccept",0xc3:"PDUEstReject",0xc9:"PDUModReq",0xcb:"PDUModCmd",0xd1:"PDURelReq",0xd3:"PDURelCmd",0xd4:"PDURelComplete",0xd6:"5GSMStatus"}
fn, since = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 0
f = open(fn, "rb"); gh = f.read(24)
FRAC = 1e9 if gh[:4] == bytes.fromhex("4d3cb2a1") else 1e6  # nanosecond vs microsecond pcap
while True:
    h = f.read(16)
    if len(h) < 16: break
    ts, us, incl, _ = struct.unpack("<IIII", h); p = f.read(incl)
    if ts < since or p[0] >> 4 != 4 or p[9] != 132: continue
    ihl = (p[0] & 15) * 4; s = p[ihl:]; sport, dport = struct.unpack(">HH", s[:4])
    up = dport == 38412; off = 12
    while off + 4 <= len(s):
        ctype, flags, clen = s[off], s[off+1], struct.unpack(">H", s[off+2:off+4])[0]
        if clen < 4: break
        if ctype == 0:  # DATA
            data = s[off+16:off+clen]
            # 5GMM: EPD 7e; security header 0 -> msg type at +2; protected (1..4) -> inner at +7
            for m in re.finditer(rb"\x7e\x00([\x41-\x68])", data):
                t = m.group(1)[0]
                if t not in MT: continue
                tail = data[m.end():m.end()+400]
                sm = ""
                if t in (0x67, 0x68):
                    i = tail.find(b"\x2e")
                    if i >= 0 and i + 3 < len(tail) and tail[i+3] in SM: sm = " /" + SM[tail[i+3]] + f" PSI={tail[i+1]}"
                print(time.strftime("%H:%M:%S", time.gmtime(ts)) + ".%03d" % int(us / FRAC * 1000), "UL" if up else "DL", MT[t] + sm, tail[:int(sys.argv[3]) if len(sys.argv)>3 else 28].hex())
        off += (clen + 3) & ~3

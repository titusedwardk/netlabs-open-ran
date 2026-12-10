#!/usr/bin/env python3
"""Live watcher: follow a growing N2/N3 capture and report what ONE handset does (SIP on its ims IP, DNS and
other traffic on its internet IP, and all 5GMM/5GSM NAS on N2), e.g. while it tries to place a call.

  python3 tools/watch_ue.py <n2n3.pcap> <ims-ip> <internet-ip> [minutes=15]
Stops 25 s after the first SIP INVITE from the handset, or after <minutes>. Prints a timeline.
"""
import re, struct, sys, time
fn, IMS, NET = sys.argv[1:4]; MINUTES = float(sys.argv[4]) if len(sys.argv) > 4 else 15
MT = {0x41: "RegistrationRequest", 0x42: "RegistrationAccept", 0x43: "RegistrationComplete", 0x44: "RegistrationReject",
      0x45: "DeregistrationRequest(UE)", 0x4c: "ServiceRequest", 0x4d: "ServiceReject", 0x4e: "ServiceAccept",
      0x67: "ULNASTransport", 0x68: "DLNASTransport", 0x54: "ConfigurationUpdateCommand", 0x64: "5GMMStatus"}
SVC = {0: "signalling", 1: "data", 2: "mobile-terminated", 3: "emergency", 4: "emergency-fallback", 5: "high-priority", 6: "elevated-signalling"}
f = open(fn, "rb"); gh = f.read(24); FR = 1e9 if gh[:4] == bytes.fromhex("4d3cb2a1") else 1e6
f.seek(0, 2)                                   # start at the current end: only new packets
start = time.time(); deadline = start + MINUTES * 60; invite_at = None; events = []
def ev(t, s):
    line = time.strftime("%H:%M:%S", time.localtime(t)) + f".{int(t % 1 * 1000):03d}  {s}"
    events.append(line); print(line, flush=True)
print(f"watching {fn} for ims={IMS} internet={NET} ({MINUTES} min) — place the call now", flush=True)
buf = b""
while time.time() < deadline and not (invite_at and time.time() > invite_at + 25):
    chunk = f.read()
    if not chunk: time.sleep(1); continue
    buf += chunk
    while len(buf) >= 16:
        ts, frac, incl, _ = struct.unpack("<IIII", buf[:16])
        if len(buf) < 16 + incl: break
        p = buf[16:16 + incl]; buf = buf[16 + incl:]; t = ts + frac / FR
        if not p or p[0] >> 4 != 4: continue
        ihl = (p[0] & 15) * 4
        if p[9] == 132:                                                      # N2: NAS inside NGAP
            for m in re.finditer(rb"\x7e\x00([\x41-\x68])", p[ihl:]):
                mt = m.group(1)[0]
                if mt not in MT: continue
                tail = p[ihl + m.end():ihl + m.end() + 6]
                extra = ""
                if mt == 0x4c and tail: extra = f" type={SVC.get(tail[0] >> 4 & 7, tail[0] >> 4)}"
                if mt == 0x44 or mt == 0x4d: extra = f" cause=#{tail[0] if tail else '?'}"
                ev(t, f"N2  NAS {MT[mt]}{extra}")
            continue
        if p[9] != 17 or 2152 not in struct.unpack(">HH", p[ihl:ihl + 4]): continue
        g = p[ihl + 8:]; off = 12
        while off < len(g) and g[off - 1]:
            l = g[off] * 4; nxt = g[off + l - 1]; off += l
            if nxt == 0: break
        inner = g[off:]
        if len(inner) < 20 or inner[0] >> 4 != 4: continue
        s = ".".join(map(str, inner[12:16])); d = ".".join(map(str, inner[16:20]))
        if IMS not in (s, d) and NET not in (s, d): continue
        il = (inner[0] & 15) * 4; proto = inner[9]
        sp, dp = struct.unpack(">HH", inner[il:il + 4]) if proto in (6, 17) else (0, 0)
        m = re.search(rb"(INVITE|BYE|CANCEL|REGISTER|SUBSCRIBE|MESSAGE|OPTIONS) sip:[^ \r\n]{0,60}|SIP/2\.0 \d{3}[^\r\n]{0,30}", inner)
        if m:
            ev(t, f"N3  {'UL' if s in (IMS, NET) else 'DL'} SIP {m.group(0).decode(errors='replace')}")
            if m.group(0).startswith(b"INVITE") and s == IMS and not invite_at: invite_at = time.time()
        elif proto == 17 and 53 in (sp, dp) and s == NET:
            q = inner[il + 8 + 12:]; name = []; i = 0
            while i < len(q) and q[i]:
                name.append(q[i + 1:i + 1 + q[i]].decode(errors="replace")); i += q[i] + 1
            ev(t, f"N3  UL DNS query {'.'.join(name)}")
        elif proto == 17 and s == NET and dp in (500, 4500):
            ev(t, f"N3  UL IKE/IPsec to {d}:{dp} (Wi-Fi-calling / ePDG attempt?)")
print("\n== summary ==")
print("INVITE from the handset seen" if invite_at else "NO INVITE from the handset in the window")

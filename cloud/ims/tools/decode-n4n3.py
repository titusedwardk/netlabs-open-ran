#!/usr/bin/env python3
"""Summarise an N4/N3 capture from the ims-core pod (no tshark/scapy needed).

  kubectl -n ims exec deploy/ims-core -c pcscf -- tcpdump -i eth0 -s 200 -w /tmp/n4n3.pcap 'udp port 8805 or udp port 2152'
  kubectl -n ims cp -c pcscf <pod>:/tmp/n4n3.pcap n4n3.pcap && ./decode-n4n3.py n4n3.pcap

PFCP: prints session-level messages with the QoS-relevant IEs (PDR/QER/FAR create/update/remove, QFI,
GBR/MBR, apply-action, outer header creation). GTP-U: packet counts per direction/TEID/QFI.
"""
import collections
import datetime
import socket
import struct
import sys

PFCP_MSG = {1: "HeartbeatReq", 2: "HeartbeatRsp", 5: "AssocSetupReq", 6: "AssocSetupRsp",
            50: "SessEstabReq", 51: "SessEstabRsp", 52: "SessModReq", 53: "SessModRsp",
            54: "SessDelReq", 55: "SessDelRsp", 56: "SessReportReq", 57: "SessReportRsp"}
GROUPED = {1: "CreatePDR", 2: "PDI", 3: "CreateFAR", 4: "ForwardingParams", 7: "CreateQER",
           9: "UpdatePDR", 10: "UpdateFAR", 11: "UpdForwardingParams", 14: "UpdateQER",
           15: "RemovePDR", 16: "RemoveFAR", 18: "RemoveQER", 8: "CreatedPDR"}
LEAF = {19: "Cause", 25: "MBR", 26: "GBR", 44: "ApplyAction", 56: "PDR_ID", 108: "FAR_ID",
        109: "QER_ID", 124: "QFI", 84: "OuterHdrCreation", 42: "DestIface", 20: "SrcIface",
        21: "F-TEID", 93: "UE_IP", 29: "Precedence"}


def leaf(t, v):
    if t in (56,):
        return str(struct.unpack("!H", v[:2])[0])
    if t in (108, 109):
        return str(struct.unpack("!I", v[:4])[0])
    if t == 124:
        return str(v[0] & 0x3F)
    if t in (25, 26) and len(v) >= 10:
        ul = int.from_bytes(v[0:5], "big")
        dl = int.from_bytes(v[5:10], "big")
        return f"UL {ul} DL {dl} kbps"
    if t == 44:
        f = v[0]
        return "|".join(n for b, n in [(1, "DROP"), (2, "FORW"), (4, "BUFF"), (8, "NOCP")] if f & b) or hex(f)
    if t == 19:
        return str(v[0])
    if t in (42, 20):
        return {0: "Access", 1: "Core", 2: "SGi-LAN", 3: "CP"}.get(v[0] & 0xF, str(v[0]))
    if t == 84 and len(v) >= 10:
        teid = struct.unpack("!I", v[2:6])[0]
        return f"TEID 0x{teid:x} -> {socket.inet_ntoa(v[6:10])}"
    if t == 21 and len(v) >= 9:
        teid = struct.unpack("!I", v[1:5])[0]
        return f"TEID 0x{teid:x} {socket.inet_ntoa(v[5:9]) if v[0] & 1 else ''}"
    if t == 93 and len(v) >= 5:
        return socket.inet_ntoa(v[1:5])
    return v.hex()


def ies(buf, depth, out):
    i = 0
    while i + 4 <= len(buf):
        t, ln = struct.unpack("!HH", buf[i:i + 4])
        v = buf[i + 4:i + 4 + ln]
        i += 4 + ln
        if t in GROUPED:
            out.append("  " * depth + GROUPED[t])
            ies(v, depth + 1, out)
        elif t in LEAF:
            out.append("  " * depth + f"{LEAF[t]}={leaf(t, v)}")


def packets(path):
    with open(path, "rb") as f:
        hdr = f.read(24)
        magic, _, _, _, _, _, link = struct.unpack("<IHHiIII", hdr)
        while True:
            h = f.read(16)
            if len(h) < 16:
                return
            sec, usec, incl, _ = struct.unpack("<IIII", h)
            data = f.read(incl)
            if link == 1:        # Ethernet
                data = data[14:]
            yield sec + usec / 1e6, data


def main(path):
    gtp = collections.Counter()
    for ts, ip in packets(path):
        if len(ip) < 28 or ip[9] != 17:
            continue
        ihl = (ip[0] & 0xF) * 4
        src, dst = socket.inet_ntoa(ip[12:16]), socket.inet_ntoa(ip[16:20])
        sport, dport = struct.unpack("!HH", ip[ihl:ihl + 4])
        pl = ip[ihl + 8:]
        t = datetime.datetime.utcfromtimestamp(ts).strftime("%H:%M:%S.%f")[:-3]
        if 8805 in (sport, dport) and len(pl) >= 4:
            mtype = pl[1]
            if mtype in (1, 2):
                continue
            s_flag = pl[0] & 1
            body = pl[16:] if s_flag else pl[8:]
            seid = struct.unpack("!Q", pl[4:12])[0] if s_flag else 0
            out = []
            ies(body, 2, out)
            print(f"{t} {src} -> {dst} PFCP {PFCP_MSG.get(mtype, mtype)} SEID 0x{seid:x}")
            print("\n".join(out))
        elif 2152 in (sport, dport) and len(pl) >= 8 and pl[1] == 0xFF:
            teid = struct.unpack("!I", pl[4:8])[0]
            qfi = "-"
            if pl[0] & 0x04 and len(pl) >= 16 and pl[11] == 0x85:
                qfi = str(pl[14] & 0x3F)
            direction = "UL(gNB->UPF)" if dport == 2152 and not dst.startswith("10.200") else "DL"
            gtp[(direction, src, dst, f"0x{teid:x}", qfi)] += 1
    print("\nGTP-U packets (direction, src, dst, TEID, QFI): count")
    for k, n in sorted(gtp.items()):
        print(" ", k, n)


if __name__ == "__main__":
    main(sys.argv[1])

#!/usr/bin/env python3
"""Strip Ethernet/Linux-cooked headers into a NEW classic RAW-IPv4 pcap.

--follow waits for appended complete packets until Ctrl-C, for watch_ue.py.
No packets are captured here. Original timestamps and input bytes are retained.
Only little-endian classic pcap is accepted, matching the kit's Python watcher.
"""
import argparse
from pathlib import Path
import struct
import time


def ipv4(packet, linktype):
    if linktype == 101:
        return packet if packet and packet[0] >> 4 == 4 else None
    if linktype == 1:
        if len(packet) < 14:
            raise ValueError("truncated Ethernet header")
        protocol, offset = struct.unpack(">H", packet[12:14])[0], 14
        while protocol in (0x8100, 0x88a8):
            if len(packet) < offset + 4:
                raise ValueError("truncated VLAN header")
            protocol = struct.unpack(">H", packet[offset + 2:offset + 4])[0]
            offset += 4
    elif linktype == 113:
        if len(packet) < 16:
            raise ValueError("truncated Linux cooked header")
        protocol, offset = struct.unpack(">H", packet[14:16])[0], 16
    elif linktype == 276:
        if len(packet) < 20:
            raise ValueError("truncated Linux cooked v2 header")
        protocol, offset = struct.unpack(">H", packet[:2])[0], 20
    else:
        raise ValueError("unsupported pcap link type")
    payload = packet[offset:]
    return payload if protocol == 0x0800 and payload and payload[0] >> 4 == 4 else None


def convert(source, target, follow=False):
    count = 0
    with source.open("rb") as src:
        header = src.read(24)
        if len(header) != 24 or header[:4] not in (bytes.fromhex("d4c3b2a1"), bytes.fromhex("4d3cb2a1")):
            raise ValueError("need little-endian classic pcap, not pcapng")
        linktype = struct.unpack("<I", header[20:24])[0]
        if linktype not in (1, 101, 113, 276):
            raise ValueError("unsupported pcap link type")
        # Exclusive creation prevents accidental replacement, including the input.
        with target.open("xb") as dst:
            dst.write(header[:20] + struct.pack("<I", 101))
            dst.flush()
            print("PASS: RAW IPv4 output header ready; input unchanged", flush=True)
            while True:
                position = src.tell()
                ph = src.read(16)
                if len(ph) == 16:
                    sec, frac, captured, original = struct.unpack("<IIII", ph)
                    if captured > 16 * 1024 * 1024:
                        raise ValueError("invalid packet length")
                    data = src.read(captured)
                else:
                    data, captured = b"", 1
                if len(ph) != 16 or len(data) != captured:
                    if follow:
                        src.seek(position)
                        time.sleep(0.2)
                        continue
                    if ph:
                        raise ValueError("incomplete final packet; retain the partial input")
                    break
                raw = ipv4(data, linktype)
                if raw is not None:
                    removed = len(data) - len(raw)
                    dst.write(struct.pack("<IIII", sec, frac, len(raw), max(len(raw), original - removed)))
                    dst.write(raw)
                    dst.flush()
                    count += 1
    return count


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("target", type=Path)
    p.add_argument("--follow", action="store_true")
    args = p.parse_args()
    import os
    os.umask(0o077)
    count = convert(args.source, args.target, args.follow)
    print(f"PASS: converted {count} IPv4 packets; input unchanged")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped following; output is a new partial observation, input unchanged")
    except (OSError, ValueError, struct.error) as error:
        raise SystemExit("STOP: " + str(error))

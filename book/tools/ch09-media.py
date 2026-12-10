#!/usr/bin/env python3
"""Run the kit's original media analysers with explicit LAN/date adaptation.

Input MUST be little-endian classic RAW-IPv4 pcap (link type 101).
Use ch07-pcap-raw.py first for Ethernet/cooked captures. No capture is started.
Only the RAN address, IMS prefix, capture date and optional replay clock change.
The original files and input capture are never modified. Their heuristic limits remain.
"""
import argparse
import datetime
import ipaddress
import os
from pathlib import Path
import struct
import sys


def inspect_capture(path):
    first = last = None
    with path.open('rb') as stream:
        h = stream.read(24)
        if len(h) != 24 or h[:4] not in (bytes.fromhex('d4c3b2a1'), bytes.fromhex('4d3cb2a1')):
            raise ValueError('need little-endian classic pcap, not pcapng')
        if struct.unpack('<I', h[20:24])[0] != 101:
            raise ValueError('need RAW IPv4 link type 101; convert into a new file first')
        frac = 1e9 if h[:4] == bytes.fromhex('4d3cb2a1') else 1e6
        while True:
            ph = stream.read(16)
            if not ph:
                break
            if len(ph) != 16:
                raise ValueError('incomplete packet header')
            sec, sub, size, _ = struct.unpack('<IIII', ph)
            if size < 20 or size > 16 * 1024 * 1024:
                raise ValueError('invalid IPv4 packet length')
            packet = stream.read(size)
            if len(packet) != size or packet[0] >> 4 != 4:
                raise ValueError('incomplete or non-IPv4 packet')
            ihl = (packet[0] & 15) * 4
            if ihl < 20 or size < ihl:
                raise ValueError('invalid IPv4 header')
            if struct.unpack('>H', packet[6:8])[0] & 0x3fff:
                raise ValueError('fragmented IPv4 needs reassembly before the kit analysers')
            # The original GTP walkers assume the optional header is present.
            if packet[9] == 17 and size >= ihl + 8:
                ports = struct.unpack('>HH', packet[ihl:ihl + 4])
                if 2152 in ports:
                    g = packet[ihl + 8:]
                    if len(g) < 12 or not g[0] & 4:
                        raise ValueError('GTP packet lacks the expected extension header')
                    off = 12
                    while g[off - 1]:
                        if off >= len(g) or not g[off] or off + g[off] * 4 >= len(g):
                            raise ValueError('invalid/truncated GTP extension chain')
                        off += g[off] * 4
                    inner = g[off:]
                    if not inner or (inner[0] >> 4 == 4 and len(inner) < 20):
                        raise ValueError('truncated inner packet')
            stamp = sec + sub / frac
            first = stamp if first is None else first
            last = stamp
    if first is None:
        raise ValueError('capture is empty')
    return first, last


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError('kit source anchor changed: inspect the analyser before adapting it')
    return text.replace(before, after)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('tool', choices=('n3rtp', 'volte_metrics'))
    p.add_argument('capture', type=Path)
    p.add_argument('--seconds-back', type=float, default=15)
    p.add_argument('--replay', action='store_true', help='n3rtp window ends at the final capture packet')
    a = p.parse_args()
    first, last = inspect_capture(a.capture)
    ran = str(ipaddress.IPv4Address(os.environ['RAN_HOST_IP']))
    pool = ipaddress.IPv4Network(os.environ['IMS_POOL'])
    if pool.prefixlen != 16:
        raise ValueError('kit prefix classifier needs an IMS /16; generalise/review before using another mask')
    prefix = '.'.join(str(pool.network_address).split('.')[:2]) + '.'
    path = Path(os.environ['KIT']) / 'tools' / (a.tool + '.py')
    text = path.read_text()
    if text.count('"10.200.0.2"') != 1 or text.count('"10.46."') != 2:
        raise ValueError('kit direction/prefix anchors changed; review the analyser first')
    text = text.replace('"10.200.0.2"', repr(ran)).replace('"10.46."', repr(prefix))
    if a.tool == 'n3rtp':
        if a.seconds_back <= 0:
            raise ValueError('seconds-back must be positive')
        if a.replay:
            text = replace_once(text, 'since = time.time() - back', f'since = {last!r} - back')
        argv = [str(path), str(a.capture), str(a.seconds_back)]
    else:
        if a.replay:
            raise ValueError('--replay applies only to n3rtp; metrics uses the whole capture day/window')
        date = datetime.datetime.fromtimestamp(first).date()
        if datetime.datetime.fromtimestamp(last).date() != date:
            raise ValueError('split a cross-midnight capture before using this daily-window analyser')
        text = replace_once(text, 'day = datetime.date.today()', f'day = datetime.date({date.year}, {date.month}, {date.day})')
        argv = [str(path), str(a.capture), '00:00:00', '23:59:59.999999']
    print('ADAPTED: original kit algorithm; RAN address and IMS prefix from lab.env; no capture changed', file=sys.stderr)
    old = sys.argv
    try:
        sys.argv = argv
        exec(compile(text, str(path), 'exec'), {'__name__': '__main__', '__file__': str(path)})
    finally:
        sys.argv = old


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, IndexError, struct.error) as error:
        raise SystemExit('STOP: ' + str(error))

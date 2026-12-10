#!/usr/bin/env python3
"""Experimental one-shot REGISTER challenge probe, NOT an IMS-AKA client.

Human-run only, on the software UE host. Binds the sole IMS IPv4 address on
oaitun_ue1 and sends an empty AKAv1-MD5 initial registration to PCSCF_IP:5060.
It never reads K/OPc, answers a challenge, installs IPsec or places a call.
Prints status/algorithm only, never the nonce/authentication vector.
"""
import argparse
import ipaddress
import json
import os
import re
import secrets
import socket
import subprocess


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sim', choices=('1', '2', '3'), required=True)
    a = p.parse_args()
    pool = ipaddress.IPv4Network(os.environ['IMS_POOL'])
    data = json.loads(subprocess.check_output(['ip', '-j', '-4', 'addr', 'show', 'dev', 'oaitun_ue1'], text=True))
    addresses = [x['local'] for link in data for x in link['addr_info']
                 if ipaddress.IPv4Address(x['local']) in pool]
    if len(addresses) != 1:
        raise ValueError('need exactly one IMS address on oaitun_ue1')
    local = addresses[0]
    pcscf = str(ipaddress.IPv4Address(os.environ['PCSCF_IP']))
    route = json.loads(subprocess.check_output(['ip', '-j', 'route', 'get', pcscf, 'from', local], text=True))
    if len(route) != 1 or route[0].get('dev') != 'oaitun_ue1':
        raise ValueError('P-CSCF route does not use oaitun_ue1; do not bypass the UE tunnel')
    realm, imsi = os.environ['IMS_DOMAIN'], os.environ['SIM' + a.sim + '_IMSI']
    if not re.fullmatch(r'[a-zA-Z0-9.-]+', realm) or not re.fullmatch(r'\d{15}', imsi):
        raise ValueError('invalid realm or test identity')
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((local, 5062))
        sock.settimeout(10)
        cid = secrets.token_hex(12) + '@' + local
        lines = [f'REGISTER sip:{realm} SIP/2.0',
                 f'Via: SIP/2.0/UDP {local}:5062;branch=z9hG4bK{secrets.token_hex(8)};rport',
                 'Max-Forwards: 70', f'From: <sip:{imsi}@{realm}>;tag={secrets.token_hex(6)}',
                 f'To: <sip:{imsi}@{realm}>', f'Call-ID: {cid}', 'CSeq: 1 REGISTER',
                 f'Contact: <sip:{imsi}@{local}:5062>;+g.3gpp.smsip', 'Expires: 60',
                 f'Authorization: Digest username="{imsi}@{realm}", realm="{realm}", nonce="", uri="sip:{realm}", response="", algorithm=AKAv1-MD5',
                 'Content-Length: 0', '', '']
        sock.sendto('\r\n'.join(lines).encode(), (pcscf, 5060))
        while True:
            packet, _ = sock.recvfrom(65535)
            reply = packet.decode(errors='replace')
            if f'Call-ID: {cid}' not in reply:
                continue
            status = reply.splitlines()[0]
            if re.match(r'SIP/2.0 1\d\d', status):
                continue
            print(status)
            alg = re.search(r'algorithm\s*=\s*"?([A-Za-z0-9-]+)', reply, re.I)
            print('challenge algorithm:', alg.group(1) if alg else 'not advertised')
            if not status.startswith('SIP/2.0 401') or not alg or not alg.group(1).upper().startswith('AKA'):
                raise ValueError('no AKA challenge; preserve private logs and investigate')
            print('PASS: AKA challenge reached the IMS tunnel; registration remains UNPROVED')
            break


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        raise SystemExit('STOP: ' + str(error))

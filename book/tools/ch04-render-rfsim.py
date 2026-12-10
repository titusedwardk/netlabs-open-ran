#!/usr/bin/env python3
"""Render a sanitised same-host RF-simulator pair from exported book variables."""
import ipaddress
import json
import os
from pathlib import Path
import re
import sys


def need(name):
    value = os.environ.get(name, '')
    if not value:
        raise SystemExit('STOP: missing exported variable ' + name)
    return value


def integer(name, base=10):
    return int(need(name), base)


def main():
    kit = Path(__file__).resolve().parents[2]
    out = Path.home() / 'ch04-rfsim'
    if out.exists():
        raise SystemExit('STOP: ~/ch04-rfsim exists; preserve the previous run before rendering')
    # This exercise keeps the tested n1/52-PRB waveform. Chapter 5 owns retuning.
    fixed = {'NR_BAND': 1, 'NUMEROLOGY': 0, 'SCS_KHZ': 15, 'N_PRB': 52,
             'DL_FREQ_HZ': 2164850000, 'UL_OFFSET_HZ': -190000000,
             'SSB_ARFCN': 432970, 'DL_POINTA_ARFCN': 432034,
             'UL_POINTA_ARFCN': 394034, 'CORESET0_INDEX': 7,
             'SSB_SUBCARRIER_OFFSET': 0, 'RFSIM_SSB_START': 192}
    for name, expected in fixed.items():
        if integer(name) != expected:
            raise SystemExit('STOP: Chapter 4 waveform differs at ' + name)
    if need('TRANSPORT') != 'lan':
        raise SystemExit('STOP: this helper implements Chapter 2 direct LAN mode')
    for name in ('RAN_HOST_IP', 'AMF_N2_IP'):
        ipaddress.IPv4Address(need(name))
    network = ipaddress.IPv4Network(need('LAB_CIDR'))
    if ipaddress.IPv4Address(need('RAN_HOST_IP')) not in network:
        raise SystemExit('STOP: RAN_HOST_IP is outside LAB_CIDR')
    if integer('LAB_PREFIX') != network.prefixlen:
        raise SystemExit('STOP: LAB_PREFIX disagrees with LAB_CIDR')
    if not re.fullmatch(r'\d{3}', need('MCC')) or not re.fullmatch(r'\d{2,3}', need('MNC')):
        raise SystemExit('STOP: invalid MCC/MNC')
    if not re.fullmatch(r'[0-9a-fA-F]{6}', need('SD')):
        raise SystemExit('STOP: SD must contain six hexadecimal digits')
    if not re.fullmatch(r'\d{15}', need('SIM3_IMSI')):
        raise SystemExit('STOP: SIM3_IMSI must contain fifteen digits')
    for name in ('SIM_K', 'SIM_OPC'):
        if not re.fullmatch(r'[0-9a-fA-F]{32}', need(name)):
            raise SystemExit('STOP: invalid private field format: ' + name)
    if not re.fullmatch(r'[0-9a-fA-F]{4}', need('SIM_AMF')):
        raise SystemExit('STOP: SIM_AMF must contain four hexadecimal digits')
    if integer('RFSIM_GNB_ID', 0) == integer('GNB_ID', 0):
        raise SystemExit('STOP: test and physical gNB IDs must differ')
    if integer('RFSIM_NR_CELL_ID', 0) == integer('NR_CELL_ID', 0):
        raise SystemExit('STOP: test and physical cell IDs must differ')
    if not 0 <= integer('RFSIM_NR_CELL_ID', 0) < 2**36:
        raise SystemExit('STOP: test cell identity is outside 36 bits')
    if not 0 <= integer('RFSIM_GNB_ID', 0) < 2**28:
        raise SystemExit('STOP: test gNB identity is outside this exercise\'s 28-bit range')
    text = (kit / 'ran/config/gnb/laptop-gnb-band1-bladerf-2165-00101.conf').read_text()

    def replace(pattern, value):
        nonlocal text
        text, count = re.subn(pattern, lambda m: value, text, flags=re.M)
        if count != 1:
            raise SystemExit('STOP: configuration anchor changed: ' + pattern)

    def field(name, value):
        replace(r'^\s*' + re.escape(name) + r'\s*=.*;.*$', '    ' + name + ' = ' + value + ';')

    name = json.dumps(need('GNB_NAME') + '-rfsim')
    replace(r'^Active_gNBs\s*=.*;', 'Active_gNBs = ( ' + name + ' );')
    field('gNB_name', name)
    field('gNB_ID', need('RFSIM_GNB_ID'))
    field('nr_cellid', str(integer('RFSIM_NR_CELL_ID', 0)) + 'L')
    field('tracking_area_code', str(integer('TAC')))
    field('plmn_list', '({ mcc = ' + str(integer('MCC')) + '; mnc = ' + str(integer('MNC')) +
          '; mnc_length = ' + str(len(need('MNC'))) + '; snssaiList = ({ sst = ' +
          str(integer('SST')) + '; sd = ' + str(integer('SD', 16)) + '; }) })')
    field('physCellId', str(integer('PCI')))
    field('amf_ip_address', '({ ipv4 = ' + json.dumps(need('AMF_N2_IP')) + '; })')
    for key in ('GNB_IPV4_ADDRESS_FOR_NG_AMF', 'GNB_IPV4_ADDRESS_FOR_NGU'):
        field(key, json.dumps(need('RAN_HOST_IP') + '/' + need('LAB_PREFIX')))
    field('sdr_addrs', '""')
    field('tx_amp_backoff_dB', str(integer('TX_BACKOFF_DB')))
    # Strip inherited block comments and obsolete explanatory frequency comments.
    text = re.sub(r'^\s*# this is .*\n', '', text, flags=re.M)
    text, count = re.subn(r'rfsimulator\s*:\s*\{.*?\};',
                         'rfsimulator = ( { serveraddr = "server"; serverport = 4043; options = (); } );',
                         text, flags=re.S)
    if count != 1:
        raise SystemExit('STOP: expected exactly one simulator configuration object')
    text = re.sub(r'e2_agent\s*=\s*\{.*?\};', '', text, count=1, flags=re.S)
    ue = 'uicc0 = {\n'
    for key, variable in (('imsi', 'SIM3_IMSI'), ('key', 'SIM_K'), ('opc', 'SIM_OPC'), ('amf', 'SIM_AMF')):
        ue += '  ' + key + ' = ' + json.dumps(need(variable)) + ';\n'
    ue += ('  pdu_sessions = ({ id = 1; type = "IPv4"; dnn = ' + json.dumps(need('DNN_INTERNET')) +
           '; nssai_sst = ' + str(integer('SST')) + '; nssai_sd = 0x' + need('SD') + '; });\n};\n' +
           'rfsimulator = ( { serveraddr = "127.0.0.1"; serverport = 4043; options = (); } );\n')
    os.umask(0o077)
    out.mkdir(mode=0o700)
    (out / 'gnb.conf').write_text(text)
    (out / 'ue.conf').write_text(ue)
    print('PASS: gnb.conf and private ue.conf rendered; no process started')


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Render the fixed n78 reference experiment without changing the n1 lab cell."""
import ipaddress
import json
import os
from pathlib import Path
import re


TDD = dict(referenceSubcarrierSpacing=1, dl_UL_TransmissionPeriodicity=6,
           nrofDownlinkSlots=7, nrofDownlinkSymbols=6, nrofUplinkSlots=2, nrofUplinkSymbols=4)


def main():
    env = os.environ
    expected = dict(RFSIM_TDD_BAND=78, RFSIM_TDD_NUMEROLOGY=1, RFSIM_TDD_N_PRB=106,
                    RFSIM_TDD_DL_FREQ_HZ=3619200000, RFSIM_TDD_UL_OFFSET_HZ=0, RFSIM_TDD_SSB_START=516)
    for key, value in expected.items():
        if int(env[key]) != value:
            raise ValueError('fixed reference exercise differs at ' + key)
    conf = Path(env['OAI_DIR']) / 'targets/PROJECTS/GENERIC-NR-5GC/CONF'
    base = conf / 'gnb.sa.band78.fr1.106PRB.usrpb210.conf'
    du = conf / 'gnb-du.sa.band78.106prb.rfsim.pci0.conf'
    text = base.read_text()
    other = du.read_text()
    for key, value in dict(TDD, prach_ConfigurationIndex=98, ssb_periodicityServingCell=2).items():
        for source in (text, other):
            matches = re.findall(r'^\s*' + key + r'\s*=\s*(\d+)\s*;', source, re.M)
            if matches != [str(value)]:
                raise ValueError('reference parameter changed: ' + key)

    def field(key, value):
        nonlocal text
        text, n = re.subn(r'^\s*' + re.escape(key) + r'\s*=.*$',
                          '    ' + key + ' = ' + value + ';', text, flags=re.M)
        if n != 1:
            raise ValueError('reference anchor changed: ' + key)

    gid, cid = int(env['RFSIM_GNB_ID'], 0), int(env['RFSIM_NR_CELL_ID'], 0)
    if gid == int(env['GNB_ID'], 0) or cid == int(env['NR_CELL_ID'], 0):
        raise ValueError('test IDs collide with physical cell')
    if not 0 <= gid < 2**28 or not 0 <= cid < 2**36:
        raise ValueError('test IDs outside range')
    for key in ('RAN_HOST_IP', 'AMF_N2_IP'):
        ipaddress.IPv4Address(env[key])
    if env['TRANSPORT'] != 'lan':
        raise ValueError('this exercise requires the Chapter 2 direct LAN')
    if not re.fullmatch(r'\d{3}', env['MCC']) or not re.fullmatch(r'\d{2,3}', env['MNC']):
        raise ValueError('invalid PLMN')
    if not re.fullmatch(r'[0-9a-fA-F]{6}', env['SD']):
        raise ValueError('invalid SD')
    name = json.dumps(env['GNB_NAME'] + '-rfsim-n78')
    field('Active_gNBs', '( ' + name + ' )')
    field('gNB_name', name)
    field('gNB_ID', env['RFSIM_GNB_ID'])
    field('nr_cellid', str(cid) + 'L')
    field('tracking_area_code', str(int(env['TAC'])))
    field('physCellId', str(int(env['PCI'])))
    field('plmn_list', '({ mcc = %d; mnc = %d; mnc_length = %d; snssaiList = '
          '({ sst = %d; sd = %d; }); })' % (int(env['MCC']), int(env['MNC']), len(env['MNC']),
                                           int(env['SST']), int(env['SD'], 16)))
    field('amf_ip_address', '({ ipv4 = ' + json.dumps(env['AMF_N2_IP']) + '; })')
    for key in ('GNB_IPV4_ADDRESS_FOR_NG_AMF', 'GNB_IPV4_ADDRESS_FOR_NGU'):
        field(key, json.dumps(env['RAN_HOST_IP'] + '/' + env['LAB_PREFIX']))
    # Stale frequency comments in upstream examples must not override actual fields.
    text = re.sub(r'^\s*# this is .*\n', '', text, flags=re.M)
    text = re.sub(r'e2_agent\s*=\s*\{.*?\};', '', text, flags=re.S)
    text = re.sub(r'vrtsim\s*:\s*\{.*?\};', '', text, flags=re.S)
    block = re.search(r'rfsimulator\s*=\s*\(\{.*?\}\);', other, re.S)
    if not block:
        raise ValueError('DU simulator array changed')
    text, n = re.subn(r'rfsimulator\s*:\s*\{.*?\};', lambda m: block.group(), text, flags=re.S)
    if n != 1:
        raise ValueError('monolithic simulator anchor changed')
    # This tuple is the B210 reference, not the DU example's different frequency.
    for key, value in [('absoluteFrequencySSB', 641280), ('dl_absoluteFrequencyPointA', 640008),
                       ('dl_carrierBandwidth', 106), ('ul_carrierBandwidth', 106),
                       ('initialDLBWPcontrolResourceSetZero', 12)]:
        if re.findall(r'^\s*' + key + r'\s*=\s*(\d+)', text, re.M) != [str(value)]:
            raise ValueError('reference grid changed: ' + key)
    ue = (Path.home() / 'ch04-rfsim/ue.conf').read_text()
    if 'options = ();' not in ue:
        raise ValueError('start from the baseline UE configuration')
    os.umask(0o077)
    out = Path.home() / 'ch04-rfsim-tdd'
    out.mkdir(mode=0o700)
    (out / 'gnb.conf').write_text(text)
    (out / 'ue.conf').write_text(ue)
    (out / 'reference.json').write_text(json.dumps(dict(
        sources=[str(base), str(du)], parameters=TDD, ue=expected), indent=2) + '\n')
    print('PASS: n78 reference pair prepared; n1 lab variables unchanged; no modem started')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit('STOP: ' + str(error))

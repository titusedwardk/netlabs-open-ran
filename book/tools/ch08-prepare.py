#!/usr/bin/env python3
"""Prepare a physical-card subscriber's RF-simulator twin; start nothing.

Uses Chapter 6's adapter and band source. All subscriber inputs come from the
exported lab.env values. Credentials are written only to new mode-600 files.
No card, core, socket, radio or build is accessed. Run on the RAN host.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re


def load_adapter():
    path = Path(__file__).with_name('ch06-adapt-reference.py')
    spec = importlib.util.spec_from_file_location('ch08_adapter', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def need(name, pattern=None):
    value = os.environ.get(name, '')
    if not value or (pattern and not re.fullmatch(pattern, value)):
        raise ValueError('missing or invalid exported input: ' + name)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sim', type=int, choices=(1, 2), required=True)
    parser.add_argument('--gnb', type=Path, help='reviewed lab or OAI reference configuration')
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    if args.destination.exists() or args.destination.is_symlink():
        raise ValueError('destination exists; preserve the previous preparation/run')
    imsi = need(f'SIM{args.sim}_IMSI', r'[0-9]{15}')
    mcc, mnc = need('MCC', r'[0-9]{3}'), need('MNC', r'[0-9]{2,3}')
    if not imsi.startswith(mcc + mnc):
        raise ValueError('subscriber prefix differs from the selected PLMN')
    key, opc = need('SIM_K', r'[0-9A-Fa-f]{32}'), need('SIM_OPC', r'[0-9A-Fa-f]{32}')
    amf = need('SIM_AMF', r'[0-9A-Fa-f]{4}')
    dnn = need('DNN_INTERNET', r'[A-Za-z0-9.-]+')
    sd, sst = need('SD', r'[0-9A-Fa-f]{6}'), int(need('SST', r'[0-9]+'))
    if not 1 <= sst <= 255:
        raise ValueError('SST must be between 1 and 255')
    source = args.gnb or Path(need('GNB_CONF'))
    adapter = load_adapter()
    bm = adapter.bands_module()
    text, _ = adapter.adapt(source.read_text(), 'rfsim')
    report, bad = adapter.check(text, bm, need('OAI_DIR'))
    if bad:
        raise ValueError('reference failed Chapter 6 cell checks; review it there')
    integer = lambda name: int(adapter.get(text, name))
    band = integer('dl_frequencyBand')
    rows = [r for r in bm.load(need('OAI_DIR'))[0] if r['band'] == band]
    if not rows or bm.classify(rows[0])[1] not in ('FDD', 'TDD'):
        raise ValueError('this standalone exercise needs both UL and DL')
    duplex = bm.classify(rows[0])[1]
    mu, prb = integer('dl_subcarrierSpacing'), integer('dl_carrierBandwidth')
    if mu != integer('ul_subcarrierSpacing') or prb != integer('ul_carrierBandwidth'):
        raise ValueError('unequal UL/DL grids need a separate reviewed UE command')
    if mu != integer('subcarrierSpacing'):
        raise ValueError('mixed carrier/SSB spacing needs a separate reviewed UE command')
    scs = 15 << mu
    pa = bm.arfcn_to_khz(integer('dl_absoluteFrequencyPointA'))
    ssb = bm.arfcn_to_khz(integer('absoluteFrequencySSB'))
    centre = (pa + prb * 6 * scs) * 1000
    start = (ssb - 120 * scs - pa) / scs
    offset = 0 if duplex == 'TDD' else (rows[0]['ul_min'] - rows[0]['dl_min']) * 1000
    # FDD reference files explicitly encode UL point A: prefer its actual grid.
    if duplex == 'FDD' and adapter.get(text, 'ul_absoluteFrequencyPointA') is not None:
        offset = (bm.arfcn_to_khz(integer('ul_absoluteFrequencyPointA')) - pa) * 1000
    if centre.denominator != 1 or start.denominator != 1 or not 0 <= start <= prb * 12 - 240:
        raise ValueError('derived UE carrier/SSB is not an integer grid position')
    width_hz = prb * 12 * scs * 1000
    for frequency, lo, hi in ((centre, rows[0]['dl_min'], rows[0]['dl_max']),
                              (centre + offset, rows[0]['ul_min'], rows[0]['ul_max'])):
        if frequency - width_hz / 2 < lo * 1000 or frequency + width_hz / 2 > hi * 1000:
            raise ValueError('derived occupied grid outside the selected band')
    if adapter.get(text, 'min_rxtxtime') is None:
        text = re.sub(r'(?m)^(\s*gNB_name\s*=.*)$', r'\1\n    min_rxtxtime = 6;', text)
    else:
        text = adapter.set_scalar(text, 'min_rxtxtime', '6')
    # The CI FR2 reference has RU band 261 but serving-cell band 257.
    text = adapter.set_scalar(text, 'bands', f'[{band}]')
    ue = 'uicc0 = {\n'
    for name, value in (('imsi', imsi), ('key', key), ('opc', opc), ('amf', amf)):
        ue += f'  {name} = {json.dumps(value)};\n'
    ue += ('  pdu_sessions = ({ id = 1; type = "IPv4"; dnn = ' + json.dumps(dnn)
           + f'; nssai_sst = {sst}; nssai_sd = 0x{sd};' + ' });\n};\n')
    address = need('RAN_HOST_IP')
    ue += ('rfsimulator = ({ serveraddr = ' + json.dumps(address)
           + '; serverport = 4043; options = (); modelname = "AWGN"; });\n')
    header = '''#!/usr/bin/env bash
# HUMAN START ONLY, after checking the live core and the exact configuration.
set -euo pipefail
source "$HOME/lab.env"
umask 077
set -o noclobber
here=$(cd -- "$(dirname -- "$0")" && pwd)
cd "$here"
'''
    gnb_command = header + '''exec sudo "$OAI_BUILD/nr-softmodem" -O "$here/gnb.conf" \\
  --loader.shlibpath "$OAI_BUILD" \\
  --rfsim '--rfsimulator.[0].serveraddr' server \\
  '--gNBs.[0].min_rxtxtime' 6 > "$here/gnb.log" 2>&1
'''
    ue_command = header + '''exec sudo "$OAI_BUILD/nr-uesoftmodem" -O "$here/ue.conf" \\
  --loader.shlibpath "$OAI_BUILD" \\
  --rfsim '--rfsimulator.[0].serveraddr' "${RAN_HOST_IP:?}" \\
'''
    ue_command += (f'  -r {prb} --numerology {mu} --band {band} -C {int(centre)}'
                   f' --CO {int(offset)} --ssb {int(start)} \\\n'
                   '  --ue-fo-compensation --cont-fo-comp 1 > "$here/ue.log" 2>&1\n')
    os.umask(0o077)
    args.destination.mkdir(mode=0o700)
    for name, content in (('gnb.conf', text), ('ue.conf', ue),
                          ('gnb-command.sh', gnb_command), ('ue-command.sh', ue_command)):
        with (args.destination / name).open('x') as stream:
            stream.write(content)
    print(f'PASS: SIM{args.sim} rfsim files prepared; no modem started')
    print(f'CHECK: band n{band} {duplex}; -r {prb} --numerology {mu} --band {band}'
          f' -C {int(centre)} --CO {int(offset)} --ssb {int(start)}')
    print('REQUIRED: compare UE flags with the gNB command-line-parameters log before starting the UE')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError, TypeError) as error:
        raise SystemExit('STOP: ' + str(error))

#!/usr/bin/env python3
"""Prepare Chapter 7 files, then copy UE waveform flags from the gNB log.

No modem, radio probe or core connection is started. For simulation supply
--gnb-source from ch06-adapt-reference.py --mode rfsim. Afterwards use
--ue-from-log LOG to check numeric waveform flags and write new UE commands.
Log text is never evaluated as shell code. Lab inputs come from lab.env.
"""
import argparse
import importlib.util
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import shlex


def ch06_module():
    path = Path(__file__).with_name('ch06-adapt-reference.py')
    spec = importlib.util.spec_from_file_location('ch06_reference', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def need(name):
    value = os.environ.get(name, '')
    if not value:
        raise ValueError('missing exported input ' + name)
    return value


def number(name):
    value = need(name)
    return int(value, 16) if value.lower().startswith('0x') else int(value)


def scalar(module, text, key):
    value = module.get(text, key)
    if value is None:
        raise ValueError('missing gNB field ' + key)
    value = value.rstrip('Ll')
    return int(value, 16) if value.lower().startswith('0x') else int(value)


def cell_tuple(module, text):
    bm = module.bands_module()
    band = scalar(module, text, 'dl_frequencyBand')
    table = Path(need('OAI_DIR')) / 'common/utils/nr/nr_common.c'
    rows = [r for r in bm.parse_bandtable(table.read_text()) if r['band'] == band]
    if not rows:
        raise ValueError("band absent from this pin's nr_bandtable[]")
    _, duplex = bm.classify(rows[0])
    if duplex not in ('FDD', 'TDD'):
        raise ValueError('SDL/SUL alone cannot supply this two-way standalone test')
    if scalar(module, text, 'ul_frequencyBand') != band:
        raise ValueError('review mixed UL/DL bands outside this helper')
    mu, prb = (scalar(module, text, k) for k in ('dl_subcarrierSpacing', 'dl_carrierBandwidth'))
    if not 0 <= mu <= 4 or not 0 < prb <= 275:
        raise ValueError('invalid numerology or PRB count')
    for key, expected in (('ul_subcarrierSpacing', mu), ('ul_carrierBandwidth', prb), ('subcarrierSpacing', mu),
                          ('dl_offstToCarrier', 0), ('ul_offstToCarrier', 0)):
        if scalar(module, text, key) != expected:
            raise ValueError('review unequal/mixed-spacing or offset grids outside this helper: ' + key)
    pa = scalar(module, text, 'dl_absoluteFrequencyPointA')
    ulpa = module.get(text, 'ul_absoluteFrequencyPointA')
    if ulpa is None and duplex == 'FDD':
        raise ValueError('explicit FDD UL point A required')
    ulpa = pa if ulpa is None else int(ulpa)
    scs = 15000 * 2**mu
    width = prb * 12 * scs
    dl = bm.arfcn_to_khz(pa) * 1000 + width // 2
    ul = bm.arfcn_to_khz(ulpa) * 1000 + width // 2
    ssref = bm.arfcn_to_khz(scalar(module, text, 'absoluteFrequencySSB')) * 1000
    start = (ssref - 120 * scs - bm.arfcn_to_khz(pa) * 1000) / scs
    if any(x.denominator != 1 for x in (dl, ul, start)) or not 0 <= start <= prb * 12 - 240:
        raise ValueError('non-integral waveform flags or SSB outside grid')
    if duplex == 'TDD' and dl != ul:
        raise ValueError('TDD needs identical centres')
    for centre, lo, hi in ((dl, rows[0]['dl_min'], rows[0]['dl_max']), (ul, rows[0]['ul_min'], rows[0]['ul_max'])):
        if centre - width // 2 < lo * 1000 or centre + width // 2 > hi * 1000:
            raise ValueError('occupied grid outside band')
    out, bad = module.check(text, bm, need('OAI_DIR'))
    if bad:
        raise ValueError('Chapter 6 configuration check failed: ' + ' | '.join(out))
    return dict(band=band, duplex=duplex, numerology=mu, prb=prb,
                dl_hz=int(dl), ul_hz=int(ul), offset_hz=int(ul - dl), ssb_start=int(start))


def simulator_block(address, enabled):
    options = '("chanmod")' if enabled else '()'
    return ('rfsimulator = ({ serveraddr = ' + json.dumps(address) + '; serverport = 4043; '
            'options = ' + options + '; modelname = "AWGN"; });')


def channels(noise):
    models = []
    for name in ('enB0', 'ue0', 'ue1', 'ue2'):
        models.append('    { model_name = "rfsimu_channel_' + name + '"; type = "AWGN"; '
                      'ploss_dB = 0; noise_power_dB = ' + str(noise) + '; '
                      'forgetfact = 1; offset = 0; ds_tdl = 0; }')
    return ('\nchannelmod = { max_chan = 10; modellist = "ch07_awgn";\n'
            '  ch07_awgn = (\n' + ',\n'.join(models) + '\n  );\n};\n')


def launch_header(work):
    return '''#!/usr/bin/env bash
# HUMAN START ONLY. Review core window and, for hardware, wiring and power first.
set -euo pipefail
source "$HOME/lab.env"
umask 077
set -o noclobber
here=$(cd -- "$(dirname -- "$0")" && pwd)
cd "$here/''' + work + '''"
'''


def gain(name):
    value = float(need(name))
    if not math.isfinite(value) or not 0 <= value <= 120:
        raise ValueError('gain outside helper format bounds: ' + name)
    # This is a format bound, NOT a vendor range or safe power limit.
    return value


def write_new(path, text):
    with path.open('x') as output:
        output.write(text)


def prepare(args, module):
    if args.destination.exists():
        raise ValueError('destination exists; preserve earlier preparation/results')
    simulated = args.mode == 'simulated'
    source = args.gnb_source or Path(need('GNB_CONF'))
    text = source.read_text()
    cell = cell_tuple(module, text)
    if need('TRANSPORT') != 'lan':
        raise ValueError('review tunnel binds separately; this helper uses the direct LAN')
    for name in ('RAN_HOST_IP', 'AMF_N2_IP'):
        ipaddress.IPv4Address(need(name))
    for key in ('GNB_IPV4_ADDRESS_FOR_NG_AMF', 'GNB_IPV4_ADDRESS_FOR_NGU'):
        if module.get(text, key) != need('RAN_HOST_IP') + '/' + need('LAB_PREFIX'):
            raise ValueError('source bind differs from lab.env: ' + key)
    span = module.block_span(text, 'amf_ip_address')
    if not span or not re.search(r'ipv4\s*=\s*' + re.escape(json.dumps(need('AMF_N2_IP'))), text[span[0]:span[1]]):
        raise ValueError('source AMF differs from lab.env')
    for key, normal, test in (('gNB_ID', 'GNB_ID', 'RFSIM_GNB_ID'), ('nr_cellid', 'NR_CELL_ID', 'RFSIM_NR_CELL_ID')):
        expected = number(test if simulated else normal)
        if simulated and expected == number(normal):
            raise ValueError('simulator and physical IDs collide')
        if scalar(module, text, key) != expected:
            raise ValueError("use Chapter 6's adapted twin/physical config: " + key)
    for name, pattern in (('MCC', r'\d{3}'), ('MNC', r'\d{2,3}'), ('SD', r'[a-fA-F0-9]{6}'),
                          ('SIM_AMF', r'[a-fA-F0-9]{4}'), ('SIM_K', r'[a-fA-F0-9]{32}'), ('SIM_OPC', r'[a-fA-F0-9]{32}')):
        if not re.fullmatch(pattern, need(name)):
            raise ValueError('invalid input format: ' + name)
    for sim in (1, 2, 3):
        identity = need(f'SIM{sim}_IMSI')
        if not re.fullmatch(r'\d{15}', identity) or not identity.startswith(need('MCC') + need('MNC')):
            raise ValueError('subscriber format/prefix mismatch')
    if len({need(f'SIM{s}_IMSI') for s in (1, 2, 3)}) != 3:
        raise ValueError('subscribers must differ')
    settings = {}
    if simulated:
        if args.gnb_source is None:
            raise ValueError('supply --gnb-source from ch06-adapt-reference.py --mode rfsim')
        if module.block_span(text, 'fhi_72'):
            raise ValueError('make the 7.2x twin with Chapter 6 first')
        if module.block_span(text, 'channelmod'):
            raise ValueError('source has channel models; retain it and review a new experiment')
        text = module.replace_block(text, 'rfsimulator', simulator_block('server', True))
        text += channels(args.noise)
    else:
        family = need('SDR_TYPE')
        if family not in ('bladerf', 'usrp') or module.block_span(text, 'fhi_72'):
            raise ValueError('use Chapter 6 for Lime migration or a 7.2x hardware launcher')
        for name in ('SDR_SERIAL', 'UE_SDR_SERIAL'):
            if need(name).startswith('CHANGE_ME'):
                raise ValueError('identify the idle board first: ' + name)
        if need('SDR_SERIAL') == need('UE_SDR_SERIAL'):
            raise ValueError('the two SDR roles need distinct boards')
        keys = ('CABLED_TX_ATT', 'CABLED_RX_GAIN', 'CABLED_UE_TX_GAIN', 'CABLED_UE_RX_GAIN') if args.mode == 'cabled' else ('TX_ATT', 'RX_GAIN', 'UE_TX_ATT', 'UE_RX_GAIN')
        settings = dict(zip(('gnb_tx_att', 'gnb_rx_gain', 'ue_tx_setting', 'ue_rx_gain'), map(gain, keys)))
        settings['family'] = family
        gain('TX_BACKOFF_DB')
    manifest = dict(mode=args.mode, source=str(source.resolve()), **cell, settings=settings,
                    noise_model_db=args.noise if simulated else None,
                    validation='prepared from source; no modem run')
    args.destination.mkdir(mode=0o700)
    out = args.destination
    (out / 'gnb-work').mkdir(mode=0o700)
    write_new(out / 'gnb.conf', text)
    write_new(out / 'cell.json', json.dumps(manifest, indent=2) + '\n')
    command = launch_header('gnb-work') + 'exec sudo "$OAI_BUILD/nr-softmodem" --loader.shlibpath "$OAI_BUILD" -O "$here/gnb.conf"'
    if simulated:
        command += " --rfsim '--rfsimulator.[0].serveraddr' server"
    else:
        command += f" '--RUs.[0].att_tx' {settings['gnb_tx_att']:g} '--RUs.[0].max_rxgain' {settings['gnb_rx_gain']:g}"
        selector = '"*:serial=${SDR_SERIAL:?}"' if settings['family'] == 'bladerf' else '"${SDR_ADDRS:-serial=${SDR_SERIAL:?}}"'
        command += " '--RUs.[0].sdr_addrs' " + selector
        command += f" '--L1s.[0].tx_amp_backoff_dB' {gain('TX_BACKOFF_DB'):g}"
    command += ''' '--gNBs.[0].min_rxtxtime' 6 > "$here/gnb.log" 2>&1\n'''
    write_new(out / 'gnb-command.sh', command)
    for sim in (3, 1, 2):
        ue = 'uicc0 = {\n'
        for key, name in (('imsi', f'SIM{sim}_IMSI'), ('key', 'SIM_K'), ('opc', 'SIM_OPC'), ('amf', 'SIM_AMF')):
            ue += '  ' + key + ' = ' + json.dumps(need(name)) + ';\n'
        ue += ('  pdu_sessions = ({ id = 1; type = "IPv4"; dnn = ' + json.dumps(need('DNN_INTERNET')) +
               '; nssai_sst = ' + str(number('SST')) + '; nssai_sd = 0x' + need('SD') + '; });\n};\n')
        ue += simulator_block(need('RAN_HOST_IP'), simulated) + '\n'
        if simulated:
            ue += channels(args.noise)
        write_new(out / f'ue-sim{sim}.conf', ue)
        (out / f'ue-sim{sim}-work').mkdir(mode=0o700)
    print(f"PASS: {args.mode} files prepared; band n{cell['band']}, mu {cell['numerology']}, PRB {cell['prb']}, SSB start {cell['ssb_start']}; nothing started")
    print('NEXT: start only the reviewed gNB; use --ue-from-log before starting a UE')


def flags_from_log(text, cell):
    clean = re.sub(r'\x1b\[[0-9;]*m', '', text)
    lines = [line.split('Command line parameters for OAI UE:', 1)[1].strip()
             for line in clean.splitlines() if 'Command line parameters for OAI UE:' in line]
    if not lines:
        raise ValueError('gNB has not printed its UE command line')
    expected = {'-C': cell['dl_hz'], '--CO': cell['offset_hz'], '-r': cell['prb'],
                '--numerology': cell['numerology'], '--band': cell['band'], '--ssb': cell['ssb_start']}
    for line in lines:
        tokens = shlex.split(line)
        observed = {}
        if len(tokens) % 2:
            raise ValueError('review unsupported flags, including -E; no shell text accepted')
        for key, value in zip(tokens[::2], tokens[1::2]):
            if key not in expected or key in observed or not re.fullmatch(r'-?\d+', value):
                raise ValueError('unexpected/duplicate/non-numeric UE flag')
            observed[key] = int(value)
        for key in ('-C', '-r', '--numerology', '--ssb'):
            if key not in observed:
                raise ValueError('incomplete gNB UE command line')
        # Inspected source omits --band; some retained build logs include it.
        # Same-frequency TDD omits --CO, whose parser default is zero.
        observed.setdefault('--band', cell['band'])
        observed.setdefault('--CO', 0)
        if observed != expected:
            raise ValueError('gNB UE flags differ from prepared cell; retain log and review')
    return ' '.join(f'{key} {value}' for key, value in expected.items())


def ue_commands(args):
    out = args.destination
    cell = json.loads((out / 'cell.json').read_text())
    # Recheck the actual prepared file so a stale manifest cannot hide a changed grid.
    if cell_tuple(ch06_module(), (out / 'gnb.conf').read_text()) != {k: cell[k] for k in ('band', 'duplex', 'numerology', 'prb', 'dl_hz', 'ul_hz', 'offset_hz', 'ssb_start')}:
        raise ValueError('prepared gNB changed; make a fresh preparation')
    flags = flags_from_log(args.ue_from_log.read_text(errors='replace'), cell)
    for sim in (3, 1, 2):
        if (out / f'ue-sim{sim}-command.sh').exists():
            raise ValueError('UE command already exists; preserve this preparation')
    for sim in (3, 1, 2):
        command = launch_header(f'ue-sim{sim}-work')
        command += f'exec sudo "$OAI_BUILD/nr-uesoftmodem" --loader.shlibpath "$OAI_BUILD" -O "$here/ue-sim{sim}.conf" {flags}'
        command += ' --ue-fo-compensation --cont-fo-comp 1'
        if cell['mode'] == 'simulated':
            command += " --rfsim '--rfsimulator.[0].serveraddr' \"${RAN_HOST_IP:?}\""
        else:
            settings = cell['settings']
            command += f" --ue-rxgain {settings['ue_rx_gain']:g} --ue-txgain {settings['ue_tx_setting']:g}"
            selector = '"*:serial=${UE_SDR_SERIAL:?}"' if settings['family'] == 'bladerf' else '"${UE_SDR_ADDRS:-serial=${UE_SDR_SERIAL:?}}"'
            command += ' --usrp-args ' + selector
        command += f' > "$here/ue-sim{sim}.log" 2>&1\n'
        write_new(out / f'ue-sim{sim}-command.sh', command)
    print('PASS: UE flags agree with gNB log and prepared cell: ' + flags)
    print('PASS: three UE command files written; nothing started')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--mode', choices=('simulated', 'cabled', 'ota'))
    parser.add_argument('--gnb-source', type=Path)
    parser.add_argument('--noise', type=float, default=-50)
    parser.add_argument('--ue-from-log', type=Path)
    args = parser.parse_args()
    if not math.isfinite(args.noise) or not -150 <= args.noise <= 0:
        parser.error('noise must be finite, between -150 and 0 model dB')
    os.umask(0o077)
    if args.ue_from_log:
        if args.mode or args.gnb_source:
            parser.error('--ue-from-log is a separate, second operation')
        ue_commands(args)
    else:
        if not args.mode:
            parser.error('preparation requires --mode')
        prepare(args, ch06_module())


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError, IndexError) as error:
        raise SystemExit('STOP: ' + str(error))

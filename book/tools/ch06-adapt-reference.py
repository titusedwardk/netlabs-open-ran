#!/usr/bin/env python3
"""ch06-adapt-reference.py - turn ANY OAI reference gNB config into one for your lab, then check its cell.

OAI ships tested gNB configurations for many bands, duplex modes and radios under
  $OAI_DIR/targets/PROJECTS/GENERIC-NR-5GC/CONF/      (USRP, 7.2x O-RU, rfsim ...)
  $OAI_DIR/ci-scripts/conf_files/                     (CI configs, e.g. the FR2 n257 rfsim cell)
They carry OAI's lab identities (PLMN 001/01 or 208/99, AMF 192.168.70.132, ...). This tool replaces ONLY
identity and addressing with your ~/lab.env values, leaves the radio grid exactly as OAI tested it, and then
prints and checks that grid: band, duplex, ARFCNs, SCS, PRB, SSB offsets, CORESET#0, PRACH and TDD pattern.

  --mode rfsim   an RF-simulator twin: test gNB ID/cell ID ($RFSIM_GNB_ID/$RFSIM_NR_CELL_ID), an rfsimulator
                 block, and for a 7.2x (fhi_72) config a plain local RU instead of the fronthaul. Run with --rfsim.
  --mode radio   keeps the RU/fhi_72 blocks for real hardware; uses $GNB_ID/$NR_CELL_ID.

  source ~/lab.env
  python3 ch06-adapt-reference.py --mode rfsim \\
      $OAI_DIR/targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band78.fr1.106PRB.usrpb210.conf ~/ch06-n78/gnb.conf
  python3 ch06-adapt-reference.py --check-only ~/ch06-n78/gnb.conf      # just print and check a config
  python3 ch06-adapt-reference.py --selftest

It writes one new file (mode 600) and refuses to overwrite. It never starts a modem or opens a radio.
"""
import argparse
import importlib.util
import ipaddress
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PERIOD_MS = {0: 0.5, 1: 0.625, 2: 1.0, 3: 1.25, 4: 2.0, 5: 2.5, 6: 5.0, 7: 10.0}


def bands_module():
    spec = importlib.util.spec_from_file_location('ch05_bands', HERE / 'ch05-bands.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ----------------------------------------------------------------------------------------------------------
# libconfig text helpers: find "key = value;" and whole "key = ( ... );" / "key = { ... };" blocks
# ----------------------------------------------------------------------------------------------------------

def strip_comments(t):
    return re.sub(r'(?m)(#|//).*$', '', t)


def get(t, key):
    m = re.search(r'(?m)^[ \t]*' + re.escape(key) + r'\s*=\s*([^;]+);', strip_comments(t))
    return m.group(1).strip().strip('"') if m else None


def set_scalar(t, key, value, required=True):
    t2, n = re.subn(r'(?m)^([ \t]*)' + re.escape(key) + r'\s*=\s*[^;#\n]+;', lambda m: f'{m.group(1)}{key} = {value};', t)
    if required and n == 0:
        raise ValueError(f'anchor "{key}" not found in the reference config')
    return t2


def block_span(t, key, start=0):
    """span of 'key = ( ... );' or 'key : { ... };' or 'key = { ... };' including the trailing ';'"""
    m = re.compile(r'(?m)^[ \t]*' + re.escape(key) + r'\s*[=:]\s*([({])').search(t, start)
    if not m:
        return None
    open_c = m.group(1)
    close_c = ')' if open_c == '(' else '}'
    depth, i = 0, m.start(1)
    while i < len(t):
        c = t[i]
        if c == '#' or (c == '/' and t[i:i + 2] == '//'):
            i = t.find('\n', i)
            if i < 0:
                break
            continue
        if c == '"':
            i = t.find('"', i + 1)
        elif c in '({':
            depth += 1
        elif c in ')}':
            depth -= 1
            if depth == 0 and c == close_c:
                end = i + 1
                while end < len(t) and t[end] in ' \t':
                    end += 1
                if end < len(t) and t[end] == ';':
                    end += 1
                return (m.start(), end)
        i += 1
    raise ValueError(f'unbalanced block {key}')


def replace_block(t, key, text, required=True):
    s = block_span(t, key)
    if not s:
        if required:
            raise ValueError(f'block "{key}" not found')
        return t
    indent = re.match(r'[ \t]*', t[s[0]:]).group(0)
    return t[:s[0]] + indent + text + t[s[1]:]


def remove_block(t, key):
    s = block_span(t, key)
    return t if not s else t[:s[0]] + t[s[1]:]


# ----------------------------------------------------------------------------------------------------------
# Adapting
# ----------------------------------------------------------------------------------------------------------

def env(name, default=None):
    v = os.environ.get(name, default)
    if v in (None, ''):
        raise ValueError(f'export {name} from ~/lab.env first')
    return v


RFSIM_RU = '''RUs = (
{
  local_rf       = "yes";
  nb_tx          = {nb_tx};
  nb_rx          = {nb_rx};
  att_tx         = 0;
  att_rx         = 0;
  bands          = [{band}];
  max_pdschReferenceSignalPower = -27;
  max_rxgain     = 114;
  sf_extension   = 0;
  eNB_instances  = [0];
  clock_src      = "internal";
}
);'''

RFSIM_BLOCK = '''rfsimulator = (
{
  serveraddr = "server";
  serverport = 4043;
  options = (); #("saviq"); or/and "chanmod"
  modelname = "AWGN";
  IQfile = "/tmp/rfsimulator.iqs";
}
);'''


def adapt(text, mode):
    mcc, mnc = int(env('MCC')), int(env('MNC'))
    mnc_len = len(env('MNC'))
    tac, sst, sd = int(env('TAC')), int(env('SST')), int(env('SD'), 16)
    name = env('GNB_NAME') + ('-rfsim' if mode == 'rfsim' else '')
    gid = env('RFSIM_GNB_ID') if mode == 'rfsim' else env('GNB_ID')
    cid = env('RFSIM_NR_CELL_ID') if mode == 'rfsim' else env('NR_CELL_ID')
    if mode == 'rfsim' and (int(gid, 0) == int(env('GNB_ID'), 0) or int(cid, 0) == int(env('NR_CELL_ID'), 0)):
        raise ValueError('RFSIM_GNB_ID/RFSIM_NR_CELL_ID must differ from the real cell (GNB_ID/NR_CELL_ID)')
    amf = str(ipaddress.ip_address(env('AMF_N2_IP')))
    ran_ip = str(ipaddress.ip_address(env('RAN_HOST_IP')))
    prefix = int(env('LAB_PREFIX', '24'))
    t = text
    t = re.sub(r'(?m)^Active_gNBs\s*=.*$', f'Active_gNBs = ( "{name}");', t)
    t = set_scalar(t, 'gNB_ID', gid)
    t = set_scalar(t, 'gNB_name', f'"{name}"')
    t = set_scalar(t, 'tracking_area_code', str(tac))
    t = set_scalar(t, 'nr_cellid', f'{int(cid, 0)}L')
    t = replace_block(t, 'plmn_list',
                      f'plmn_list = ({{ mcc = {mcc}; mnc = {mnc}; mnc_length = {mnc_len}; '
                      f'snssaiList = ({{ sst = {sst}; sd = 0x{sd:x}; }}); }});')
    t = replace_block(t, 'amf_ip_address', f'amf_ip_address = ({{ ipv4 = "{amf}"; }});')
    t = set_scalar(t, 'GNB_IPV4_ADDRESS_FOR_NG_AMF', f'"{ran_ip}/{prefix}"')
    t = set_scalar(t, 'GNB_IPV4_ADDRESS_FOR_NGU', f'"{ran_ip}/{prefix}"')
    t = remove_block(t, 'e2_agent')                    # Chapter 10 adds E2 deliberately
    notes = []
    if mode == 'rfsim':
        if block_span(t, 'fhi_72'):
            nb_tx = get(t, 'nb_tx') or '1'
            nb_rx = get(t, 'nb_rx') or '1'
            band = get(t, 'dl_frequencyBand')
            t = remove_block(t, 'fhi_72')
            t = replace_block(t, 'RUs', RFSIM_RU.replace('{nb_tx}', nb_tx).replace('{nb_rx}', nb_rx).replace('{band}', band))
            notes.append('7.2x fronthaul block replaced by a local RU for rfsim (fhi_72 removed)')
        for k in ('L1_rx_thread_core', 'L1_tx_thread_core', 'ru_thread_core', 'tx_amp_backoff_dB', 'phase_compensation'):
            if get(t, k) is not None:
                t = re.sub(r'(?m)^[ \t]*' + k + r'\s*=.*$\n?', '', t)
                notes.append(f'{k} removed (core pinning / O-RU level settings do not apply to rfsim)')
        t = re.sub(r'(?m)^[ \t]*sdr_addrs\s*=.*$\n?', '', t)
        # this OAI reads rfsimulator as a LIST: rfsimulator = ( { ... } );  The older group form
        # 'rfsimulator : { ... };' in many reference configs is not honoured and the gNB starts as a client.
        if block_span(t, 'rfsimulator'):
            t = replace_block(t, 'rfsimulator', RFSIM_BLOCK)
            notes.append('rfsimulator block rewritten in the list form this OAI reads (server on TCP 4043)')
        else:
            t = t.rstrip() + '\n\n' + RFSIM_BLOCK + '\n'
            notes.append('rfsimulator block added in list form (server on TCP 4043)')
    else:
        sdr = os.environ.get('SDR_ADDRS', '')
        if sdr and get(t, 'sdr_addrs') is not None:
            t = set_scalar(t, 'sdr_addrs', f'"{sdr}"')
            notes.append('RUs.sdr_addrs set from $SDR_ADDRS')
        elif get(t, 'sdr_addrs') is not None:
            notes.append('RUs.sdr_addrs kept from the reference: CHANGE it for your radio (Section 6.3)')
        if block_span(t, 'fhi_72'):
            notes.append('fhi_72 kept: set dpdk_devices, ru_addr, mtu, cores and T1a/Ta4 for YOUR O-RU (Section 6.16)')
    return t, notes


# ----------------------------------------------------------------------------------------------------------
# Checking the cell
# ----------------------------------------------------------------------------------------------------------

def check(text, bm, oai_dir):
    out, bad = [], []
    num = lambda k: int(get(text, k)) if get(text, k) is not None else None
    band, ssb, pa = num('dl_frequencyBand'), num('absoluteFrequencySSB'), num('dl_absoluteFrequencyPointA')
    scs, nrb = num('dl_subcarrierSpacing'), num('dl_carrierBandwidth')
    ssb_scs = num('subcarrierSpacing')
    prach = num('prach_ConfigurationIndex')
    cs0 = num('initialDLBWPcontrolResourceSetZero')
    if None in (band, ssb, pa, scs, nrb):
        return ['STOP: missing grid fields'], True
    scs_khz = 15 << scs
    fr2 = pa >= 2016667
    tdd_p = num('dl_UL_TransmissionPeriodicity')
    bands = bm.parse_bandtable((Path(oai_dir).expanduser() / 'common/utils/nr/nr_common.c').read_text(errors='replace')) \
        if oai_dir else None
    duplex = 'unknown'
    if bands:
        rows = [r for r in bands if r['band'] == band]
        if not rows:
            bad.append(f'n{band} not in this OAI tree')
        else:
            duplex = bm.classify(rows[0])[1]
    f_pa, f_ssb = bm.arfcn_to_khz(pa), bm.arfcn_to_khz(ssb)
    f_ctr = f_pa + nrb * 6 * scs_khz
    out.append(f'band n{band} ({duplex}{", FR2" if fr2 else ""}), {nrb} PRB x {scs_khz} kHz = {nrb*12*scs_khz/1000:g} MHz grid')
    out.append(f'point A {float(f_pa)/1000:.4f} MHz ({pa}); centre {float(f_ctr)/1000:.4f} MHz; '
               f'SSB {float(f_ssb)/1000:.4f} MHz ({ssb}) at {15 << ssb_scs if ssb_scs is not None else "?"} kHz')
    k, kok = bm.oai_kssb(ssb, pa, ssb_scs if ssb_scs is not None else scs)
    o, ook = bm.oai_offset_to_pointa(ssb, pa, ssb_scs if ssb_scs is not None else scs, fr2)
    out.append(f'OAI will derive k_SSB = {k}, offsetToPointA = {o}' + ('' if kok and ook else '   <-- OAI WILL ASSERT'))
    if not (kok and ook):
        bad.append('SSB offsets invalid')
    if bands and rows:
        r = [x for x in rows if x['raster_khz'] in (scs_khz, 100)] or rows
        n_ctr = bm.khz_to_arfcn(f_ctr) if (f_ctr * 1000).denominator == 1 else None
        on = n_ctr is not None and any((n_ctr - x['n_offs_dl']) % x['dl_step'] == 0 for x in r)
        out.append(f'centre on the n{band} channel raster: {"yes" if on else "NO (works in OAI, not standards-compliant)"}')
    if tdd_p is not None and duplex in ('TDD', 'unknown'):
        dls, dly, uls, uly = (num(k) for k in ('nrofDownlinkSlots', 'nrofDownlinkSymbols', 'nrofUplinkSlots', 'nrofUplinkSymbols'))
        ref = num('referenceSubcarrierSpacing')
        per = PERIOD_MS.get(tdd_p)
        slots = int(round(per / (1.0 / (1 << (ref if ref is not None else scs)))))
        special = 1 if (dly or uly) else 0
        pat = 'D' * dls + ('S' if special else '') + 'U' * uls
        guard = 14 - dly - uly if special else 0
        ok = dls + uls + special == slots and guard >= 0
        out.append(f'TDD pattern {per:g} ms = {slots} slots: {pat} (S = {dly} DL + {guard} guard + {uly} UL symbols)'
                   + ('' if ok else '   <-- slots do not add up'))
        tot = slots * 14
        out.append(f'  share of symbols: DL {100*(dls*14+dly)/tot:.1f} %  UL {100*(uls*14+uly)/tot:.1f} %  guard {100*guard/tot:.1f} %')
        if not ok:
            bad.append('TDD pattern inconsistent')
    elif tdd_p is not None and duplex == 'FDD':
        out.append('FDD band with a leftover TDD block: OAI takes FDD/TDD from the band (get_frame_type) and fix_scc() '
                   'discards it; delete it for clarity')
    elif duplex == 'TDD':
        bad.append('TDD band without dl_UL_TransmissionPeriodicity')
    if prach is not None:
        table = '6.3.3.2-4 (FR2)' if fr2 else ('6.3.3.2-3 (unpaired/TDD)' if duplex == 'TDD' else '6.3.3.2-2 (paired/FDD)')
        out.append(f'PRACH configuration index {prach} is read from TS 38.211 Table {table}')
    if cs0 is not None:
        out.append(f'CORESET#0 index {cs0} (check its fit with: ch05-bands.py plan ...)')
    return out, bool(bad)


# ----------------------------------------------------------------------------------------------------------

SAMPLE = '''Active_gNBs = ( "gNB-OAI");
gNBs =
(
 {
    gNB_ID    =  0xe00;
    gNB_name  =  "gNB-OAI";
    tracking_area_code  =  1;
    plmn_list = ({ mcc = 208; mnc = 99; mnc_length = 2; snssaiList = ({ sst = 1; }) });
    nr_cellid = 12345678L;
    servingCellConfigCommon = (
    {
      absoluteFrequencySSB                                          = 641280;
      dl_frequencyBand                                              = 78;
      dl_absoluteFrequencyPointA                                    = 640008;
        dl_subcarrierSpacing                                        = 1;
        dl_carrierBandwidth                                         = 106;
        initialDLBWPcontrolResourceSetZero                          = 12;
          prach_ConfigurationIndex                                  = 98;
      subcarrierSpacing                                             = 1;
      referenceSubcarrierSpacing                                    = 1;
      dl_UL_TransmissionPeriodicity                                 = 6;
      nrofDownlinkSlots                                             = 7;
      nrofDownlinkSymbols                                           = 6;
      nrofUplinkSlots                                               = 2;
      nrofUplinkSymbols                                             = 4;
    });
    amf_ip_address = ({ ipv4 = "192.168.70.132"; });
    NETWORK_INTERFACES :
    {
        GNB_IPV4_ADDRESS_FOR_NG_AMF              = "192.168.70.129/24";
        GNB_IPV4_ADDRESS_FOR_NGU                 = "192.168.70.129/24";
        GNB_PORT_FOR_S1U                         = 2152; # Spec 2152
    };
 }
);
L1s = (
{
  num_cc = 1;
  tr_n_preference = "local_mac";
  L1_rx_thread_core = 8;
  L1_tx_thread_core = 10;
}
);
RUs = (
{
  local_rf       = "no";
  nb_tx          = 4;
  nb_rx          = 4;
  bands          = [78];
}
);
fhi_72 = {
  dpdk_devices = ("0000:c1:11.0", "0000:c1:11.1");
  fh_config = ({ T1a_cp_dl = (285, 470); ru_config = { iq_width = 9; }; });
};
'''


def selftest():
    bm = bands_module()
    os.environ.update(MCC='001', MNC='01', TAC='1', SST='1', SD='000001', GNB_NAME='gnb-lab-1', GNB_ID='0xe00',
                      NR_CELL_ID='12345678', RFSIM_GNB_ID='0xe0f', RFSIM_NR_CELL_ID='12345679',
                      AMF_N2_IP='10.10.0.241', RAN_HOST_IP='10.10.0.50', LAB_PREFIX='24')
    t, notes = adapt(SAMPLE, 'rfsim')
    assert 'mcc = 1; mnc = 1; mnc_length = 2' in t and 'sd = 0x1' in t and '10.10.0.241' in t
    assert 'gNB_ID = 0xe0f' in t and 'nr_cellid = 12345679L' in t and '10.10.0.50/24' in t
    assert 'fhi_72' not in t and 'local_rf       = "yes"' in t and 'rfsimulator = (' in t and 'L1_rx_thread_core' not in t
    assert '192.168.70' not in t and 'mcc = 208' not in t
    print('PASS: identity, addresses and test IDs replaced; 7.2x block swapped for an rfsim RU; nothing of OAI\'s lab left')
    out, bad = check(t, bm, None)
    assert not bad and any('DDDDDDDSUU' in o for o in out) and any('k_SSB = 0, offsetToPointA = 86' in o for o in out), out
    print('PASS: n78 grid checked: k_SSB 0, offsetToPointA 86, TDD 5 ms DDDDDDDSUU, DL 74.3 %')
    t2, _ = adapt(SAMPLE, 'radio')
    assert 'fhi_72' in t2 and 'gNB_ID = 0xe00' in t2
    print('PASS: radio mode keeps the fhi_72 block and uses the real gNB ID')
    broken = SAMPLE.replace('nrofUplinkSlots                                               = 2;',
                            'nrofUplinkSlots                                               = 3;')
    _, bad = check(broken, bm, None)
    assert bad
    print('PASS: an inconsistent TDD pattern is reported')
    os.environ['RFSIM_GNB_ID'] = '0xe00'
    try:
        adapt(SAMPLE, 'rfsim')
        raise AssertionError('duplicate gNB ID accepted')
    except ValueError:
        print('PASS: an rfsim twin with the real gNB ID is refused')
    print('SELFTEST PASS (no OAI tree, no modem, no radio)')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--selftest', action='store_true')
    p.add_argument('--mode', choices=['rfsim', 'radio'], default='rfsim')
    p.add_argument('--check-only', action='store_true', help='only print and check the given config')
    p.add_argument('--oai-dir', default=os.environ.get('OAI_DIR', os.path.expanduser('~/openairinterface5g')))
    p.add_argument('files', nargs='*')
    a = p.parse_args()
    if a.selftest:
        return selftest()
    bm = bands_module()
    if a.check_only:
        if len(a.files) != 1:
            p.error('--check-only CONFIG')
        out, bad = check(Path(a.files[0]).read_text(), bm, a.oai_dir)
        print('\n'.join(out))
        return 1 if bad else 0
    if len(a.files) != 2:
        p.error('REFERENCE_CONFIG NEW_CONFIG')
    src, dst = Path(a.files[0]), Path(a.files[1]).expanduser()
    if dst.exists():
        raise SystemExit(f'STOP: {dst} exists; keep the old one and choose a new name')
    try:
        text, notes = adapt(src.read_text(), a.mode)
    except ValueError as exc:
        raise SystemExit(f'STOP: {exc}')
    out, bad = check(text, bm, a.oai_dir)
    dst.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    old = os.umask(0o077)
    try:
        dst.write_text(f'# generated by ch06-adapt-reference.py --mode {a.mode} from {src.name}\n' + text)
    finally:
        os.umask(old)
    print(f'wrote {dst} (mode {oct(dst.stat().st_mode & 0o777)}) from {src.name}, mode {a.mode}')
    for n in notes:
        print('  note: ' + n)
    print('\n'.join('  ' + o for o in out))
    if bad:
        print('CHECK FAILED: fix the items marked above before running this config')
        return 1
    print('CHECK PASSED: grid, SSB offsets and duplex pattern are consistent (this is not a licence)')
    return 0


if __name__ == '__main__':
    sys.exit(main())

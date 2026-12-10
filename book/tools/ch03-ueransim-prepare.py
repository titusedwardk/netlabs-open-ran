#!/usr/bin/env python3
"""Prepare private, single-UE acceptance inputs; never contact a cluster."""
import ipaddress
import json
import os
from pathlib import Path
import re
import uuid

import yaml


class Quoted(str):
    """A string that YAML always writes in single quotes."""


yaml.SafeDumper.add_representer(Quoted, lambda d, v: d.represent_scalar('tag:yaml.org,2002:str', str(v), style="'"))


def need(name, pattern=None):
    value = os.environ.get(name, '')
    if not value or (pattern and not re.fullmatch(pattern, value)):
        raise ValueError('missing or invalid ' + name)
    return value


def main():
    mcc = need('UERANSIM_MCC', r'999')
    mnc = need('UERANSIM_MNC', r'70')
    msin = need('UERANSIM_MSIN', r'\d{10}')
    imsi = mcc + mnc + msin
    ns = need('UERANSIM_NS', r'[a-z][a-z0-9-]{0,40}')
    release = need('UERANSIM_RELEASE', r'[a-z][a-z0-9-]{0,40}')
    if ns in ('open5gs', 'ims', 'ran', 'monitoring', 'ric', 'default', 'kube-system'):
        raise ValueError('a dedicated acceptance namespace is required')
    ipaddress.IPv4Address(need('AMF_N2_IP'))
    sd = need('SD', r'[0-9a-fA-F]{6}')
    sst = int(need('SST'))
    tac = int(need('TAC'))
    if not 0 <= sst <= 255 or not 1 <= tac < 65534:
        raise ValueError('SST/TAC outside acceptance range')
    if need('DNN_INTERNET') != 'internet':
        raise ValueError('this acceptance path uses the kit internet DNN')
    key = need('SIM_K', r'[0-9a-fA-F]{32}')
    opc = need('SIM_OPC', r'[0-9a-fA-F]{32}')
    if need('SIM_AMF', r'[0-9a-fA-F]{4}').lower() != '8000':
        raise ValueError('vendored UE template fixes authentication AMF to 8000')
    token = str(uuid.uuid4())
    ambr = {d: {'value': 1000000000, 'unit': 0} for d in ('downlink', 'uplink')}
    doc = dict(schema_version=1, imsi=imsi, msisdn=[], mme_host=[], mm_realm=[],
               purge_flag=[], slice=[dict(sst=sst, sd=sd, default_indicator=True,
               session=[dict(name='internet', type=3, qos=dict(index=9, arp=dict(
                   priority_level=8, pre_emption_capability=1, pre_emption_vulnerability=2)),
                   ambr=ambr, pcc_rule=[])])],
               security=dict(k=key, opc=opc, op=None, amf='8000'), ambr=ambr,
               access_restriction_data=32, network_access_mode=0, subscriber_status=0,
               operator_determined_barring=0, subscribed_rau_tau_timer=12,
               book_ch03_acceptance=token, __v=0)
    values = dict(fullnameOverride=release, replicaCount=1,
                  image=dict(pullPolicy='IfNotPresent'),
                  amf=dict(ip=need('AMF_N2_IP')), mcc=mcc, mnc=mnc,
                  sst=sst, sd='0x' + sd, tac=str(tac),
                  ues=dict(enabled=True, count=1, initialMSISDN=msin,
                           key=key, op=opc, opType='OPC', apnList=[dict(
                               type='IPv4', apn='internet', emergency=False,
                               slice=dict(sst=sst, sd='0x' + sd))]))
    selector = json.dumps(dict(imsi=imsi, book_ch03_acceptance=token))
    scripts = {
        'subscriber-add.js': (
            'if (db.subscribers.countDocuments({imsi:' + json.dumps(imsi) + '})) '
            'throw new Error("STOP: identity already exists; no overwrite");\n'
            'const d = ' + json.dumps(doc) + ';\n'
            'd.security.sqn = Long.fromNumber(0);\n'
            'const r = db.subscribers.insertOne(d);\n'
            'if (!r.acknowledged) throw new Error("STOP: insert not acknowledged");\n'
            'print("PASS: one owned acceptance subscriber inserted");\n'),
        'subscriber-check.js': (
            'if (db.subscribers.countDocuments(' + selector + ') !== 1) '
            'throw new Error("STOP: owned subscriber missing");\n'
            'print("PASS: one owned acceptance subscriber present");\n'),
        'subscriber-remove.js': (
            'const r = db.subscribers.deleteOne(' + selector + ');\n'
            'if (r.deletedCount !== 1) throw new Error("STOP: expected one owned deletion");\n'
            'print("PASS: one owned acceptance subscriber removed");\n'),
        'subscriber-absent.js': (
            'if (db.subscribers.countDocuments(' + selector + ') !== 0) '
            'throw new Error("STOP: owned subscriber remains");\n'
            'print("PASS: owned acceptance subscriber absent");\n'),
    }
    kit = Path(__file__).resolve().parents[2]
    defaults = yaml.safe_load((kit / 'cloud/ueransim/chart/values.yaml').read_text())
    image = defaults['image']
    image_name = image['registry'] + '/' + image['repository'] + ':' + str(image['tag'])
    server = dict(apiVersion='v1', kind='Pod', metadata=dict(name=release + '-iperf', namespace=ns),
                  spec=dict(restartPolicy='Never', containers=[dict(name='iperf', image=image_name,
                            imagePullPolicy='IfNotPresent', command=['iperf3'], args=['-s', '-p', '5201'])]))
    os.umask(0o077)
    out = Path.home() / 'ch03-ueransim'
    out.mkdir(mode=0o700)  # Refuse an existing run, including a symlink.
    # Helm's YAML parser reads a plain 0000000901 as the integer 901, which the chart schema rejects: quote it.
    values['ues']['initialMSISDN'] = Quoted(values['ues']['initialMSISDN'])
    (out / 'values.yaml').write_text(yaml.safe_dump(values, sort_keys=False))
    (out / 'iperf.yaml').write_text(yaml.safe_dump(server, sort_keys=False))
    for name, text in scripts.items():
        (out / name).write_text(text)
    (out / 'run.json').write_text(json.dumps(dict(namespace=ns, release=release, token=token), indent=2) + '\n')
    print('PASS: private single-UE inputs prepared; no cluster contacted')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, yaml.YAMLError) as error:
        raise SystemExit('STOP: ' + str(error))

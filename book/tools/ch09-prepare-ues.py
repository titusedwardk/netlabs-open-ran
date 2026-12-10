#!/usr/bin/env python3
"""Prepare IMS-DNN simulator UEs using Chapter 7's checked cell preparation.

prepare DEST --gnb-source TWIN creates new, private files only.
flags DEST --gnb-log LOG checks the gNB's printed waveform flags.
Neither operation starts a modem, opens a radio or contacts the core.
Use SIM1 and SIM2 on separate hosts; disconnect their physical phones first.
"""
import argparse
import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace


def chapter7():
    spec = importlib.util.spec_from_file_location('ch07', Path(__file__).with_name('ch07-prepare.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='action', required=True)
    prep = sub.add_parser('prepare')
    prep.add_argument('destination', type=Path)
    prep.add_argument('--gnb-source', required=True, type=Path)
    flags = sub.add_parser('flags')
    flags.add_argument('destination', type=Path)
    flags.add_argument('--gnb-log', required=True, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    module = chapter7()
    if a.action == 'prepare':
        if os.environ.get('DNN_IMS') != 'ims':
            raise ValueError('the IMS stack requires DNN_IMS=ims')
        module.prepare(SimpleNamespace(destination=a.destination, mode='simulated',
                                       gnb_source=a.gnb_source, noise=-50), module.ch06_module())
        old = 'dnn = "' + module.need('DNN_INTERNET') + '";'
        for sim in (1, 2, 3):
            path = a.destination / f'ue-sim{sim}.conf'
            text = path.read_text()
            if text.count(old) != 1:
                raise ValueError('Chapter 7 DNN anchor changed; inspect the retained preparation')
            path.write_text(text.replace(old, 'dnn = "ims";'))
        print('PASS: three private UE configurations request ims; no SIP client or modem started')
    else:
        module.ue_commands(SimpleNamespace(destination=a.destination, ue_from_log=a.gnb_log))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit('STOP: ' + str(error))

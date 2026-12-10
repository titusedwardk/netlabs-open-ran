#!/usr/bin/env python3
"""Copy the Chapter 4 n1 pair and add named AWGN models and loopback controls."""
import os
from pathlib import Path
import re


CHANNEL = '''
channelmod = {
  max_chan = 10;
  modellist = "book_awgn";
  book_awgn = (
    { model_name = "rfsimu_channel_enB0"; type = "AWGN";
      ploss_dB = 0; noise_power_dB = -50; forgetfact = 1; offset = 0; ds_tdl = 0; },
    { model_name = "rfsimu_channel_ue0"; type = "AWGN";
      ploss_dB = 0; noise_power_dB = -50; forgetfact = 1; offset = 0; ds_tdl = 0; }
  );
};
'''


def main():
    source = Path.home() / 'ch04-rfsim'
    texts = {}
    for role, address, port in [('gnb', 'server', 9090), ('ue', '127.0.0.1', 9091)]:
        text = (source / (role + '.conf')).read_text()
        if re.search(r'^\s*(channelmod|telnetsrv)\s*[:=]', text, re.M):
            raise ValueError('source already contains experimental controls')
        text, n = re.subn(r'rfsimulator\s*=\s*\(\s*\{.*?\}\s*\)\s*;',
                         'rfsimulator = ({ serveraddr = "' + address + '"; serverport = 4043;\n'
                         '  options = ("chanmod"); modelname = "AWGN"; });', text, flags=re.S)
        if n != 1:
            raise ValueError('expected one array-form simulator block')
        texts[role] = text + CHANNEL + ('\ntelnetsrv = { listenaddr = "127.0.0.1"; '
                                       'listenport = %d; };\n' % port)
    os.umask(0o077)
    out = Path.home() / 'ch04-rfsim-channel'
    out.mkdir(mode=0o700)
    for role, text in texts.items():
        (out / (role + '.conf')).write_text(text)
    print('PASS: named AWGN pair prepared; no modem started')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit('STOP: ' + str(error))

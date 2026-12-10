#!/usr/bin/env python3
"""ch05-tone.py - a known test tone for checking a survey receiver THROUGH CABLES AND ATTENUATORS ONLY.

Purpose: before you trust a spectrum survey, inject a signal whose frequency you know and whose level you can
calculate, and check that the survey (ch05-sweep.py) reports it at the right frequency and a sensible level.

  TX SDR --[coax]--[fixed attenuators, e.g. 30+30 dB]--[coax]--> survey SDR RX

This is a TRANSMITTER. It refuses to run unless you pass --cabled, and it stops by itself after --seconds
(maximum 120). Never connect it to an antenna: the tone may fall in someone else's licensed band.

It uses SoapySDR, so it works with any SDR that has a SoapySDR module (bladeRF, UHD/USRP, LimeSuite ...):
  python3 ch05-tone.py --device "driver=bladerf,serial=$UE_SDR_SERIAL" --freq-hz 2150e6 --offset-hz 200e3 \\
      --rate 2e6 --gain 0 --seconds 60 --cabled
  python3 ch05-tone.py --dry-run ...     # prints what it would do, opens nothing
  python3 ch05-tone.py --selftest        # checks the tone samples, opens nothing

The tone appears at freq-hz + offset-hz. The offset keeps it away from the TX local-oscillator leakage at
freq-hz, which shows up as a second, smaller spike: that spike is a useful marker, not a fault.
"""
import argparse
import sys
import time

import numpy as np

MAX_SECONDS = 120


def tone(rate, offset_hz, n, amplitude):
    t = np.arange(n) / rate
    return (amplitude * np.exp(2j * np.pi * offset_hz * t)).astype(np.complex64)


def selftest():
    rate, off, n = 2e6, 200e3, 8192
    x = tone(rate, off, n, 0.5)
    spec = np.abs(np.fft.fftshift(np.fft.fft(x))) / n
    f = np.fft.fftshift(np.fft.fftfreq(n, 1 / rate))
    peak = f[int(np.argmax(spec))]
    assert abs(peak - off) <= rate / n and abs(np.max(np.abs(x)) - 0.5) < 1e-6
    print(f'PASS: tone at {peak/1e3:.1f} kHz offset (asked {off/1e3:.1f}), amplitude 0.5 of full scale')
    try:
        main(['--device', 'driver=none', '--freq-hz', '2150e6', '--seconds', '10'])
        raise AssertionError('ran without --cabled')
    except SystemExit as exc:
        assert 'cabled' in str(exc)
    print('PASS: refuses to transmit without --cabled')
    print('SELFTEST PASS (no device opened)')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--selftest', action='store_true')
    p.add_argument('--device', help='SoapySDR device string, e.g. driver=bladerf,serial=...')
    p.add_argument('--freq-hz', type=float, help='TX centre frequency')
    p.add_argument('--offset-hz', type=float, default=200e3, help='tone offset from the centre (default 200 kHz)')
    p.add_argument('--rate', type=float, default=2e6, help='TX sample rate (default 2 Msps)')
    p.add_argument('--gain', type=float, default=0.0, help='TX gain in driver dB; start at the minimum')
    p.add_argument('--amplitude', type=float, default=0.25, help='digital amplitude 0..1 (default 0.25, about -12 dBFS)')
    p.add_argument('--channel', type=int, default=0)
    p.add_argument('--antenna', default='', help='TX port name if the driver has several')
    p.add_argument('--seconds', type=float, default=30.0)
    p.add_argument('--cabled', action='store_true', help='I confirm: TX goes only into attenuators/a load, no antenna')
    p.add_argument('--dry-run', action='store_true')
    a = p.parse_args(argv)
    if a.selftest:
        return selftest()
    if not (a.device and a.freq_hz):
        p.error('--device and --freq-hz are required')
    if not a.cabled:
        raise SystemExit('STOP: pass --cabled to confirm the TX port feeds only attenuators or a 50-ohm load')
    if not (0 < a.seconds <= MAX_SECONDS) or not (0 < a.amplitude <= 0.7):
        raise SystemExit(f'STOP: --seconds must be 0..{MAX_SECONDS} and --amplitude 0..0.7')
    plan = (f'TX tone at {(a.freq_hz + a.offset_hz)/1e6:.6f} MHz (LO {a.freq_hz/1e6:.6f} MHz), rate {a.rate/1e6:g} Msps, '
            f'gain {a.gain:g} dB, amplitude {a.amplitude}, {a.seconds:g} s, channel {a.channel}')
    print(plan)
    if a.dry_run:
        print('DRY RUN: no device opened')
        return 0
    import SoapySDR                                   # only needed for a real transmission
    from SoapySDR import SOAPY_SDR_TX, SOAPY_SDR_CF32
    dev = SoapySDR.Device(a.device)
    dev.setSampleRate(SOAPY_SDR_TX, a.channel, a.rate)
    dev.setFrequency(SOAPY_SDR_TX, a.channel, a.freq_hz)
    if a.antenna:
        dev.setAntenna(SOAPY_SDR_TX, a.channel, a.antenna)
    dev.setGain(SOAPY_SDR_TX, a.channel, a.gain)
    print(f'readback: freq {dev.getFrequency(SOAPY_SDR_TX, a.channel)/1e6:.6f} MHz, '
          f'rate {dev.getSampleRate(SOAPY_SDR_TX, a.channel)/1e6:g} Msps, gain {dev.getGain(SOAPY_SDR_TX, a.channel):g} dB')
    n = 8192
    # an integer number of tone cycles per buffer keeps the phase continuous between buffers
    off = round(a.offset_hz * n / a.rate) * a.rate / n
    buf = tone(a.rate, off, n, a.amplitude)
    st = dev.setupStream(SOAPY_SDR_TX, SOAPY_SDR_CF32, [a.channel])
    dev.activateStream(st)
    end = time.monotonic() + a.seconds
    try:
        while time.monotonic() < end:
            sr = dev.writeStream(st, [buf], n, timeoutUs=1000000)
            if sr.ret < 0:
                print(f'writeStream error {sr.ret}', file=sys.stderr)
                break
    except KeyboardInterrupt:
        pass
    finally:
        dev.deactivateStream(st)
        dev.closeStream(st)
    print('TX stopped')
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""Render every images/diagrams/*.svg to build/diagrams/*.png at 2x with headless Chrome (it honours the label
halos that Inkscape ignores). Usage: render-diagrams.py [--force]"""
import glob
import os
import re
import subprocess
import sys

root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')  # book/
os.chdir(root)
os.makedirs('build/diagrams', exist_ok=True)
force = '--force' in sys.argv
for svg in sorted(glob.glob('images/diagrams/*.svg')):
    png = 'build/diagrams/' + os.path.basename(svg)[:-4] + '.png'
    if not force and os.path.exists(png) and os.path.getmtime(png) >= os.path.getmtime(svg):
        continue
    head = open(svg, encoding='utf-8').read(4000)
    m = re.search(r'viewBox="\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)"', head)
    if m:
        w, h = float(m.group(1)), float(m.group(2))
    else:
        w = float(re.search(r'\swidth="([\d.]+)', head).group(1))
        h = float(re.search(r'\sheight="([\d.]+)', head).group(1))
    try:
        subprocess.run(['google-chrome', '--headless', '--disable-gpu', '--hide-scrollbars',
                        '--force-device-scale-factor=2', '--default-background-color=ffffffff',
                        f'--screenshot={os.path.abspath(png)}', f'--window-size={int(round(w))},{int(round(h))}',
                        'file://' + os.path.abspath(svg)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60, check=True)
        print('ok', png, flush=True)
    except Exception as e:  # noqa: BLE001 - report and continue with the rest
        print('FAILED', svg, e, flush=True)

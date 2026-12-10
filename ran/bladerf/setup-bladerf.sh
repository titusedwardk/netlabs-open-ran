#!/usr/bin/env bash
# SUPERSEDED by ran/bladerf/provision.py (unattended, verified, used by netlabs5g-site prepare/bladerf); kept for reference.
# Bring a bladeRF1 x40 to the as-built state: firmware 2.6.0 + FPGA 0.16.0 (autoloaded from SPI flash),
# DC calibration tables installed. NEVER run while the gNB is using the board (it resets the USB device).
#   ran/bladerf/setup-bladerf.sh <serial>
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); S=${1:?serial (bladeRF-cli -p)}; D="*:serial=$S"
bladeRF-cli -d "$D" -e version
read -rp "Flash firmware 2.6.0 and FPGA 0.16.0 autoload to $S? [y/N] " a; [ "$a" = y ] || exit 0
bladeRF-cli -d "$D" -f "$HERE/images/bladeRF_fw_v2.6.0.img"      # firmware first ...
echo "power-cycle / replug the board, then press enter"; read -r
bladeRF-cli -d "$D" -L "$HERE/images/hostedx40-v0.16.0.rbf"      # ... then the matching FPGA (fault R1)
bladeRF-cli -d "$D" -e version
sudo mkdir -p /etc/Nuand/bladeRF
if ls "$HERE"/dc-tables/"$S"_dc_*.tbl >/dev/null 2>&1; then sudo cp "$HERE"/dc-tables/"$S"_dc_*.tbl /etc/Nuand/bladeRF/
else echo "no stored DC tables for $S: run  bladeRF-cli -d '$D' -i  then  cal lms ; cal table dc rx 1900M 1950M 1M ; cal table dc tx 2140M 2170M 1M"; fi

#!/usr/bin/env bash
# Build + install the EXACT libbladeRF / bladeRF-cli the testbed runs: 2.6.0-git-fcf94233 (Nuand/bladeRF
# fcf9423325ae, 2025-10-06) into /usr/local. Ubuntu's libbladerf2 is 2.5.0, older than FPGA 0.16.0 / fw 2.6.0.
# OAI loads /usr/local/lib/libbladeRF.so.2 first (ld.so order). Needed only for hosts that build OAI from
# source; the prebuilt site bundle already contains these two files.
#   sudo ran/bladerf/build-libbladerf.sh [workdir]
set -euo pipefail
COMMIT=fcf9423325ae49f5fdd2e5b52ab68bfc2576ad47; W=${1:-/opt/netlabs5g/src}
apt-get install -y -q git cmake build-essential pkg-config libusb-1.0-0-dev libedit-dev libncurses-dev libcurl4-openssl-dev
mkdir -p "$W"; cd "$W"
[ -d bladeRF/.git ] || { git init -q bladeRF && git -C bladeRF remote add origin https://github.com/Nuand/bladeRF.git; }
cd bladeRF && git config core.abbrev 8          # version string "2.6.0-git-fcf94233" as on the as-built laptop
git fetch -q --depth 1 origin "$COMMIT" && git checkout -q -f FETCH_HEAD && git submodule update --init --recursive --depth 1 -q
cmake -S host -B host/build -DCMAKE_BUILD_TYPE=Release -DINSTALL_UDEV_RULES=ON -DTREAT_WARNINGS_AS_ERRORS=OFF
cmake --build host/build -j"$(nproc)" && cmake --install host/build && ldconfig
/usr/local/bin/bladeRF-cli --version

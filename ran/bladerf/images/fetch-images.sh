#!/usr/bin/env bash
# Download the bladeRF firmware and FPGA images the kit is pinned to, from Nuand, and verify them.
# The prebuilt binaries are Nuand's and are not redistributed in this repository.
# Usage: bash ran/bladerf/images/fetch-images.sh
set -euo pipefail
cd "$(dirname "$0")"
fetch() {  # name url sha256
  local name=$1 url=$2 want=$3
  if [ -f "$name" ] && [ "$(sha256sum "$name" | cut -d' ' -f1)" = "$want" ]; then
    echo "PASS: $name already present and verified"; return
  fi
  curl -fsSL --proto '=https' -o "$name.part" "$url"
  local got; got=$(sha256sum "$name.part" | cut -d' ' -f1)
  if [ "$got" != "$want" ]; then
    rm -f "$name.part"; echo "FAIL: $name SHA-256 $got does not match the pinned $want" >&2; exit 1
  fi
  mv "$name.part" "$name"; echo "PASS: $name downloaded and verified"
}
fetch bladeRF_fw_v2.6.0.img https://www.nuand.com/fx3/bladeRF_fw_v2.6.0.img \
  a5f65bffd51107c09e36b45eda77593d900d975388bcfd83a9b6c3c45240b54a
fetch hostedx40-v0.16.0.rbf https://www.nuand.com/fpga/v0.16.0/hostedx40.rbf \
  b21a50c87bccf915b8b1630354dbd07c87c17892c6011ec086bbf9e50dedc15a

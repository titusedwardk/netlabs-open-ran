#!/usr/bin/env bash
# Build the gNB (+ OAI UE) with the native bladeRF driver. Use -j8 on 16 GB RAM (-j20 was OOM-killed).
#   ran/oai/build.sh [oai-dir]          first time: installs dependencies with build_oai -I
set -euo pipefail
OAI=${1:-$HOME/openairinterface5g}; cd "$OAI/cmake_targets"
[ -f ran_build/build/build.ninja ] || { ./build_oai -I; ./build_oai --gNB --nrUE -w BLADERF --ninja; }
cmake --build ran_build/build --target nr-softmodem nr-uesoftmodem -j8
ls -la ran_build/build/nr-softmodem ran_build/build/nr-uesoftmodem ran_build/build/liboai_bladerfdevif.so
# For the optional E2/FlexRIC build, follow Chapter 10.

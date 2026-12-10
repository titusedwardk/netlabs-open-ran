#!/usr/bin/env bash
# Install and build the uplink slice control xApp. It goes into FlexRIC's
# existing slice example directory so only one CMakeLists needs touching.
# Usage: bash install-xapp.sh 2>&1 | tee ~/ric-step10.txt
#        REVERT=1 bash install-xapp.sh

set -u
OAI="${OAI:-$HOME/openairinterface5g}"
FR="$OAI/openair2/E2AP/flexric"
D="$FR/examples/xApp/c/slice"
SRC="$(cd "$(dirname "$0")" && pwd)"
hdr() { printf '\n===== %s =====\n' "$1"; }

[ -f "$D/CMakeLists.txt" ] || { echo "not found: $D/CMakeLists.txt"; exit 1; }

if [ "${REVERT:-0}" = "1" ]; then
  [ -f "$D/CMakeLists.txt.pre-ulslice" ] && cp -a "$D/CMakeLists.txt.pre-ulslice" "$D/CMakeLists.txt"
  rm -f "$D/xapp_ul_slice_ctrl.c"
  echo "reverted. re-run cmake in $FR/build to drop the target."
  exit 0
fi

hdr "install the source"
cp -a "$SRC/xapp_ul_slice_ctrl.c" "$D/"
echo "  $D/xapp_ul_slice_ctrl.c"

hdr "wire it into CMake"
if grep -q 'xapp_ul_slice_ctrl' "$D/CMakeLists.txt"; then
  echo "  already present"
else
  cp -a "$D/CMakeLists.txt" "$D/CMakeLists.txt.pre-ulslice"
  cat >> "$D/CMakeLists.txt" <<'CM'

add_executable(xapp_ul_slice_ctrl
             xapp_ul_slice_ctrl.c
                ../../../../src/util/alg_ds/alg/defer.c
                ../../../../src/util/time_now_us.c
                )

target_link_libraries(xapp_ul_slice_ctrl
                        PUBLIC
                        e42_xapp
                        -pthread
                        -lsctp
                        -ldl
                        )
CM
  echo "  target added, mirroring xapp_slice_moni_ctrl"
fi

hdr "build only this target"
cd "$FR/build" || { echo "no FlexRIC build directory; run scripts/02-build-flexric.sh first"; exit 1; }
cmake .. -DCMAKE_C_COMPILER=gcc-13 -DCMAKE_CXX_COMPILER=g++-13 \
         -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DXAPP_MULTILANGUAGE=OFF \
         -DE2AP_VERSION=E2AP_V2 -DKPM_VERSION=KPM_V2_03 >/dev/null 2>&1
make xapp_ul_slice_ctrl 2>&1 | tail -25

hdr "result"
B="$FR/build/examples/xApp/c/slice/xapp_ul_slice_ctrl"
if [ -x "$B" ]; then
  ls -la "$B"
  echo
  echo "Try it with the gNB, RIC and UE running:"
  echo "  UL_SLICES=\"1:12\" $B"
  echo
  echo "Then watch the gNB log for:  [SLICE] CONTROL ADD, 1 uplink slice(s), applied"
else
  echo "NOT BUILT. Paste the output above."
  exit 1
fi

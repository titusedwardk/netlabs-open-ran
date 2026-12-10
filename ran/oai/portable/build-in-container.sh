#!/usr/bin/env bash
# Runs INSIDE an ubuntu:22.04 container (started by ran/oai/build-portable.sh). Produces one gNB bundle that
# runs on Ubuntu 22.04 / 24.04 / 26.04, Debian 12 / 13 and Kali (glibc >= 2.35, x86-64 with AVX2):
#   - built on the oldest glibc of the targets (22.04: 2.35); newer glibc/libstdc++ are backward compatible
#   - -march=x86-64-v3 instead of OAI's -march=native (Haswell-level AVX2: runs on any AVX2 PC, Intel or AMD)
#   - every non-glibc library in lib/, RUNPATH=$ORIGIN, so no system OAI dependencies and no LD_LIBRARY_PATH
#   - E2 agent ON, E2AP_V2 + KPM_V2_03 (RIC optional); the exact deployed OAI tree otherwise (ran/oai/get-oai.sh)
#   - libbladeRF 2.6.0-git-fcf94233 (ran/bladerf/build-libbladerf.sh) + bladeRF-cli + udev rules
set -euxo pipefail
REPO=/repo; OUT=/out; JOBS=${JOBS:-4}; E2=${E2:-ON}
RELEASE=${RELEASE:?set RELEASE to the new release tag}
[[ $RELEASE =~ ^oai-build-[A-Za-z0-9._-]+$ ]] || exit 2
[[ $E2 = ON || $E2 = OFF ]] || exit 2
FLEXRIC_COMMIT=6a595d8b243601b7148f60b5cb2cec47658e58c5
export DEBIAN_FRONTEND=noninteractive CPM_SOURCE_CACHE=/build/src/cpm      # CMake package downloads, cached
retry() { local i; for i in 1 2 3; do "$@" && return 0; echo "attempt $i of: $* failed, retrying in 20 s"; sleep 20; done; return 1; }
retry apt-get update -q
apt-get install -y -q git sudo ca-certificates curl zstd file patchelf python3 lsb-release binutils software-properties-common
if [ "$E2" = ON ]; then
  add-apt-repository -y ppa:ubuntu-toolchain-r/test
  retry apt-get update -q
  apt-get install -y -q gcc-13 g++-13 libsctp-dev libpcre2-dev
  export CC=gcc-13 CXX=g++-13
fi
git config --global --add safe.directory '*'
git config --global user.email lab@example.org; git config --global user.name netlabs5g-build

"$REPO/ran/bladerf/build-libbladerf.sh" /build/src
# Cache a pristine source clone; each build gets a fresh patched working copy.
[ -d /build/src/oai/.git ] || git clone "${OAI_GIT_URL:-https://gitlab.eurecom.fr/oai/openairinterface5g.git}" /build/src/oai
# Do not reuse an old patched tree or compiler cache on a retry.
rm -rf /build/oai
OAI_GIT_URL=/build/src/oai "$REPO/ran/oai/get-oai.sh" /build/oai
FR=/build/oai/openair2/E2AP/flexric
[ "$(git -C /build/oai ls-tree HEAD openair2/E2AP/flexric | awk '{print $3}')" = "$FLEXRIC_COMMIT" ]
[ "$(git -C "$FR" rev-parse HEAD)" = "$FLEXRIC_COMMIT" ]
E2_ARGS=(--cmake-opt -DE2_AGENT=OFF)
if [ "$E2" = ON ]; then
  git -C "$FR" apply "$REPO/ran/oai/patches/gnb-e2-no-ric.patch"
  echo gnb-e2-no-ric >> /build/oai/.netlabs-patches
  # no RIC or xApp behaviour may abort the cell: duplicate E2 SETUP RESPONSEs, unknown deletes, RIC restarts
  git -C "$FR" apply "$REPO/ran/oai/patches/gnb-e2-agent-robust.patch"
  echo gnb-e2-agent-robust >> /build/oai/.netlabs-patches
  E2_ARGS=(--build-e2 --cmake-opt -DE2AP_VERSION=E2AP_V2 --cmake-opt -DKPM_VERSION=KPM_V2_03
           --cmake-opt -DCMAKE_C_COMPILER=gcc-13 --cmake-opt -DCMAKE_CXX_COMPILER=g++-13)
fi
cd /build/oai
sed -i 's/-mno-avx512f -march=native/-mno-avx512f -march=x86-64-v3 -mtune=generic/' CMakeLists.txt
grep -q 'march=x86-64-v3' CMakeLists.txt
cd cmake_targets
retry ./build_oai -I
retry ./build_oai --gNB --nrUE -w BLADERF --ninja --noavx512 --build-tool-opt "-j$JOBS" "${E2_ARGS[@]}"

B=/build/oai/cmake_targets/ran_build/build; T=/build/pkg; rm -rf "$T"; mkdir -p "$T/build" "$T/lib" "$T/bladerf"
( cd "$B" && cp -a nr-softmodem nr-uesoftmodem *.so "$T/build/" )
if [ "$E2" = ON ]; then
  cmake -S "$FR" -B /build/flexric -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_C_COMPILER=gcc-13 -DCMAKE_CXX_COMPILER=g++-13 \
    -DCMAKE_C_FLAGS='-march=x86-64-v3 -mtune=generic' \
    -DCMAKE_CXX_FLAGS='-march=x86-64-v3 -mtune=generic' \
    -DE2AP_VERSION=E2AP_V2 -DKPM_VERSION=KPM_V2_03 -DXAPP_MULTILANGUAGE=OFF -DUNIT_TEST=FALSE
  cmake --build /build/flexric -j"$JOBS" --target mac_sm rlc_sm pdcp_sm slice_sm tc_sm gtp_sm kpm_sm rc_sm
  mkdir -p "$T/lib/flexric"
  find /build/flexric/src/sm -name 'lib*_sm.so' -exec cp -L {} "$T/lib/flexric/" \;
  [ "$(find "$T/lib/flexric" -name '*.so' | wc -l)" = 8 ]
fi
cp -L /usr/local/lib/libbladeRF.so.2 "$T/lib/"
cp /usr/local/bin/bladeRF-cli "$T/bladerf/"
cp /etc/udev/rules.d/88-nuand-*.rules "$T/bladerf/" 2>/dev/null || cp /usr/local/lib/udev/rules.d/88-nuand-*.rules "$T/bladerf/"
# dependency closure: everything except the C runtime and libudev (must match the host's systemd)
KEEP_SYSTEM='^(linux-vdso|ld-linux-x86-64|libc|libm|libpthread|libdl|librt|libutil|libresolv|libudev)\.so'
for i in 1 2 3; do
  for f in "$T"/build/* "$T"/lib/* "$T"/lib/flexric/* "$T"/bladerf/bladeRF-cli; do
    file -L "$f" | grep -q ELF || continue
    ldd "$f" | awk '/=> \//{print $1, $3}' | while read -r name path; do
      [[ $name =~ $KEEP_SYSTEM ]] && continue
      [ -e "$T/lib/$name" ] || [ -e "$T/build/$name" ] || cp -L "$path" "$T/lib/$name"
    done
  done
done
for f in "$T"/build/* "$T"/lib/* "$T"/lib/flexric/* "$T"/bladerf/bladeRF-cli; do
  [ -L "$f" ] && continue; file "$f" | grep -q ELF || continue
  strip --strip-debug "$f"
  case "$f" in
    "$T"/build/*) patchelf --set-rpath '$ORIGIN:$ORIGIN/../lib' "$f" ;;
    "$T"/lib/flexric/*) patchelf --set-rpath '$ORIGIN:$ORIGIN/..' "$f" ;;
    "$T"/lib/*)   patchelf --set-rpath '$ORIGIN' "$f" ;;
    *)            patchelf --set-rpath '$ORIGIN/../lib' "$f" ;;
  esac
done
C=$(git -C /build/oai rev-parse --short HEAD)
{ echo "oai=$(git -C /build/oai rev-parse HEAD) + ran/oai/snapshot (exact deployed tree) + patches: $(tr '\n' ' ' < /build/oai/.netlabs-patches 2>/dev/null)"
  echo "built_on=ubuntu22.04 glibc=$(ldd --version | head -1 | awk '{print $NF}') gcc=$(${CC:-gcc} -dumpfullversion)"
  echo "march=x86-64-v3 (needs AVX2) E2_AGENT=$E2 OAI_BLADERF=ON"
  echo "libbladeRF=$(strings "$T/lib/libbladeRF.so.2" | grep -m1 -E '^2\.[0-9]+\.[0-9]+-git-')"
  echo "release=$RELEASE"
  echo "flexric=$FLEXRIC_COMMIT E2AP_VERSION=E2AP_V2 KPM_VERSION=KPM_V2_03"
  echo "built=$(date -u +%FT%TZ)"
  echo "bundled_libs=$(ls "$T/lib" | tr '\n' ' ')"; } > "$T/BUILD_INFO"
cat "$T/BUILD_INFO"
tar -C "$T" -cf - build lib bladerf BUILD_INFO | zstd -q -T0 -19 -o "$OUT/oai-gnb-portable-$C-$RELEASE${BUNDLE_SUFFIX:+-$BUNDLE_SUFFIX}-x86-64-v3.tar.zst"
( cd "$OUT" && sha256sum oai-gnb-portable-*.tar.zst > SHA256SUMS )
chown "${OUT_UID:-0}:${OUT_UID:-0}" "$OUT"/oai-gnb-portable-*.tar.zst
ls -la "$OUT"

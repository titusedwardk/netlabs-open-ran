#!/usr/bin/env bash
# Runs INSIDE an ubuntu:22.04 container (started as a Job by build-in-cluster.sh). Builds, from the pinned FlexRIC, what
# the cloud near-RT RIC needs and installs it to /store/<id>/ (the node's /var/lib/netlabs5g-ric/<id>/):
#   bin/nearRT-RIC                       the RIC (E2 on SCTP 36421, E42 on 36422)
#   bin/xapp_kpm_moni                    KPM monitor (S-NSSAI filter patch: KPM_SST / KPM_SD select the slice)
#   bin/xapp_gtp_mac_rlc_pdcp_moni       MAC / RLC / PDCP / GTP monitor (writes the sqlite DB the exporter reads)
#   lib/flexric/lib*_sm.so               the eight service models (ONLY these: the RIC dlopens every file in that directory)
#   lib/*.so*                            every non-glibc dependency, RUNPATH=$ORIGIN, so the run image needs nothing installed
#   share/28_552_kpm_meas.txt            KPM measurement units (xapp_kpm_moni reads it via KPM_MEAS_LIST)
#   BUILD_INFO                           written last: a directory without it is not a finished build
# Same recipe as the gNB bundle (ran/oai/portable/build-in-container.sh): ubuntu:22.04 (glibc 2.35), gcc-13 from
# ppa:ubuntu-toolchain-r/test (FlexRIC rejects gcc-11 and the 22.04 default is 11), E2AP_V2 + KPM_V2_03 as the agents.
# Patches: xapp_kpm_moni-snssai-filter.patch (the testbed slice is SST 1 / SD 0x000001), ran/ric/patches/flexric-netlabs-ric.patch
# and ran/ric/patches/flexric-ric-e2-node-replace.patch (an E2 node that sets up again replaces its old registration and drops
# its stale subscriptions instead of being registered once per E2 SETUP-REQUEST; see Chapter 10).
# gnb-e2-no-ric.patch and gnb-e2-agent-robust.patch are NOT applied: they only change the E2 agent (client) side that runs in
# the gNB.
set -euxo pipefail
REPO=/repo; STORE=${STORE:-/store}; JOBS=${JOBS:-4}
RIC_ID=${RIC_ID:?set RIC_ID}
# shellcheck source=ran/ric/cluster/ric-id.sh
. "$REPO/ran/ric/cluster/ric-id.sh"
[ "$(ric_id "$REPO")" = "$RIC_ID" ] || { echo "RIC_ID does not match the uploaded sources" >&2; exit 2; }
OUT="$STORE/$RIC_ID"
valid() { [ -s "$OUT/BUILD_INFO" ] && grep -qx "ric_id=$RIC_ID" "$OUT/BUILD_INFO" && [ -x "$OUT/bin/nearRT-RIC" ] \
          && [ -x "$OUT/bin/xapp_kpm_moni" ] && [ -x "$OUT/bin/xapp_gtp_mac_rlc_pdcp_moni" ] && [ -s "$OUT/share/28_552_kpm_meas.txt" ]; }
if valid; then echo "already built: $OUT"; cat "$OUT/BUILD_INFO"; exit 0; fi

export DEBIAN_FRONTEND=noninteractive
retry() { local i; for i in 1 2 3; do "$@" && return 0; echo "attempt $i of: $* failed, retrying in 20 s"; sleep 20; done; return 1; }
retry apt-get update -q
apt-get install -y -q git ca-certificates build-essential cmake patch file patchelf binutils software-properties-common libsctp-dev libpcre2-dev
add-apt-repository -y ppa:ubuntu-toolchain-r/test
retry apt-get update -q
apt-get install -y -q gcc-13 g++-13
export CC=gcc-13 CXX=g++-13

# Pristine clone cached on the node; every build gets a fresh working copy.
mkdir -p "$STORE/.cache"
[ -d "$STORE/.cache/flexric/.git" ] || retry git clone -q "${FLEXRIC_GIT_URL:-https://gitlab.eurecom.fr/mosaic5g/flexric.git}" "$STORE/.cache/flexric"
git -C "$STORE/.cache/flexric" cat-file -e "$FLEXRIC_COMMIT^{commit}" 2>/dev/null || retry git -C "$STORE/.cache/flexric" fetch -q origin
SRC=/build/flexric; rm -rf /build; mkdir -p /build
git clone -q "$STORE/.cache/flexric" "$SRC"
git -C "$SRC" checkout -q "$FLEXRIC_COMMIT"
[ "$(git -C "$SRC" rev-parse HEAD)" = "$FLEXRIC_COMMIT" ]
cd "$SRC"
patch -p0 examples/xApp/c/monitor/xapp_kpm_moni.c < "$REPO/ran/oai/patches/xapp_kpm_moni-snssai-filter.patch"
patch -p1 < "$REPO/ran/ric/patches/flexric-netlabs-ric.patch"
patch -p1 < "$REPO/ran/ric/patches/flexric-ric-e2-node-replace.patch"

cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=gcc-13 \
  -DE2AP_VERSION=E2AP_V2 -DKPM_VERSION=KPM_V2_03 -DXAPP_MULTILANGUAGE=OFF -DXAPP_DB=SQLITE3_XAPP -DUNIT_TEST=FALSE
cmake --build build -j"$JOBS" --target nearRT-RIC xapp_kpm_moni xapp_gtp_mac_rlc_pdcp_moni \
  mac_sm rlc_sm pdcp_sm slice_sm tc_sm gtp_sm kpm_sm rc_sm

T=/build/pkg; rm -rf "$T"; mkdir -p "$T/bin" "$T/lib/flexric" "$T/share"
cp build/examples/ric/nearRT-RIC build/examples/xApp/c/monitor/xapp_kpm_moni build/examples/xApp/c/monitor/xapp_gtp_mac_rlc_pdcp_moni "$T/bin/"
find build/src/sm -name 'lib*_sm.so' -exec cp -L {} "$T/lib/flexric/" \;
[ "$(find "$T/lib/flexric" -name '*.so' | wc -l)" = 8 ]
cp build/examples/xApp/c/monitor/28_552_kpm_meas.txt "$T/share/" 2>/dev/null || cp build/28_552_kpm_meas.txt "$T/share/"
# dependency closure: everything except the C runtime (same list as the gNB bundle)
KEEP_SYSTEM='^(linux-vdso|ld-linux-x86-64|libc|libm|libpthread|libdl|librt|libutil|libresolv|libudev)\.so'
for i in 1 2 3; do
  for f in "$T"/bin/* "$T"/lib/* "$T"/lib/flexric/*; do
    file -L "$f" | grep -q ELF || continue
    ldd "$f" | awk '/=> \//{print $1, $3}' | while read -r name path; do
      [[ $name =~ $KEEP_SYSTEM ]] && continue
      [ -e "$T/lib/$name" ] || [ -e "$T/lib/flexric/$name" ] || cp -L "$path" "$T/lib/$name"
    done
  done
done
for f in "$T"/bin/* "$T"/lib/* "$T"/lib/flexric/*; do
  [ -L "$f" ] && continue; file "$f" | grep -q ELF || continue
  strip --strip-debug "$f"
  case "$f" in
    "$T"/bin/*)         patchelf --set-rpath '$ORIGIN/../lib' "$f" ;;
    "$T"/lib/flexric/*) patchelf --set-rpath '$ORIGIN:$ORIGIN/..' "$f" ;;
    *)                  patchelf --set-rpath '$ORIGIN' "$f" ;;
  esac
done
# only the eight models may sit in lib/flexric (the RIC dlopens every file there; dependencies stay in lib/)
[ "$(find "$T/lib/flexric" -type f | wc -l)" = 8 ]
# nothing unresolved, and the programs start (usage text only; no SCTP socket, no cell involved)
for f in "$T"/bin/*; do
  if env -i ldd "$f" | grep 'not found'; then echo "unresolved libraries in $f" >&2; exit 1; fi
done
for f in "$T"/bin/*; do "$f" -h > /build/usage.txt; head -3 /build/usage.txt; done
# the RIC itself: bind on loopback for 3 s and see it load the models (a warning only: it needs the SCTP kernel module)
printf '[NEAR-RIC]\nNEAR_RIC_IP = 127.0.0.1\n\n[XAPP]\nDB_DIR = /tmp/\n' > /build/flexric.conf
timeout -s INT 3 "$T/bin/nearRT-RIC" -c /build/flexric.conf -p "$T/lib/flexric/" -a 127.0.0.1 2>&1 | tee /build/ric-smoke.log || true
grep -q 'nearRT-RIC IP Address = 127.0.0.1, PORT = 36421' /build/ric-smoke.log || echo "WARNING: RIC smoke start did not log its address (no SCTP in this container?)"

{ echo "ric_id=$RIC_ID"
  echo "flexric=$FLEXRIC_COMMIT E2AP_VERSION=E2AP_V2 KPM_VERSION=KPM_V2_03 XAPP_DB=SQLITE3_XAPP"
  echo "patches=xapp_kpm_moni-snssai-filter.patch flexric-netlabs-ric.patch flexric-ric-e2-node-replace.patch (gnb-e2-* patches not applied: agent side only)"
  echo "built_on=ubuntu22.04 glibc=$(ldd --version | head -1 | awk '{print $NF}') gcc=$($CC -dumpfullversion)"
  echo "built=$(date -u +%FT%TZ)"
  echo "bundled_libs=$(ls "$T/lib" | grep -v '^flexric$' | tr '\n' ' ')"
  echo "sha256:"; ( cd "$T" && sha256sum bin/* lib/flexric/* share/*); } > /build/BUILD_INFO
# install: stage next to the target, move into place, BUILD_INFO last
rm -rf "$OUT" "$STORE/.tmp-$RIC_ID"
mkdir -p "$STORE/.tmp-$RIC_ID"
cp -a "$T"/. "$STORE/.tmp-$RIC_ID/"
chmod -R a+rX "$STORE/.tmp-$RIC_ID"
mv "$STORE/.tmp-$RIC_ID" "$OUT"
cp /build/BUILD_INFO "$OUT/BUILD_INFO.tmp"; chmod a+r "$OUT/BUILD_INFO.tmp"; mv "$OUT/BUILD_INFO.tmp" "$OUT/BUILD_INFO"
valid
cat "$OUT/BUILD_INFO"

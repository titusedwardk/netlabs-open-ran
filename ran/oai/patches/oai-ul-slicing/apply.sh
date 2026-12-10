#!/usr/bin/env bash
# Apply slice-aware uplink allocation to the OAI tree.
#
# Runs pre-flight checks first and refuses to edit anything unless every anchor
# it expects is present exactly once. Every file it touches is backed up with a
# .pre-slicing suffix, and REVERT=1 puts them all back.
#
# Usage:  bash apply.sh            check, then apply
#         CHECK_ONLY=1 bash apply.sh
#         REVERT=1 bash apply.sh

set -u
OAI="${OAI:-$HOME/openairinterface5g}"
M="$OAI/openair2/LAYER2/NR_MAC_gNB"
RF="$OAI/openair2/E2AP/RAN_FUNCTION/CUSTOMIZED"
SRC="$(cd "$(dirname "$0")" && pwd)"
hdr() { printf '\n===== %s =====\n' "$1"; }

FILES=("$M/nr_mac_gNB.h" "$M/gNB_scheduler_ulsch.c" "$RF/ran_func_slice.c")

if [ "${REVERT:-0}" = "1" ]; then
  for f in "${FILES[@]}"; do
    [ -f "$f.pre-slicing" ] && cp -a "$f.pre-slicing" "$f" && echo "reverted $(basename "$f")"
  done
  rm -f "$M/nr_ul_slicing.c" "$M/nr_ul_slicing.h"
  CM=$(grep -rl 'gNB_scheduler_ulsch.c' "$OAI" --include=CMakeLists.txt 2>/dev/null | head -1)
  [ -n "$CM" ] && [ -f "$CM.pre-slicing" ] && cp -a "$CM.pre-slicing" "$CM" && echo "reverted $(basename "$CM")"
  echo "done. rebuild to take effect."
  exit 0
fi

hdr "pre-flight"
FAIL=0
chk() { # chk <file> <literal> <label>
  local n
  n=$(grep -cF "$2" "$1" 2>/dev/null)
  if [ "$n" = "1" ]; then printf '  ok    %s\n' "$3"
  else printf '  FAIL  %s (found %s, need exactly 1)\n' "$3" "${n:-0}"; FAIL=1; fi
}

for f in "${FILES[@]}"; do [ -f "$f" ] || { echo "  FAIL  missing $f"; FAIL=1; }; done

chk "$M/nr_mac_gNB.h" '} gNB_MAC_INST;' 'gNB_MAC_INST closing brace'
chk "$M/nr_mac_gNB.h" '  nssai_t nssai;' 'nr_lc_config_t carries the S-NSSAI'
chk "$M/nr_mac_gNB.h" '  seq_arr_t lc_config;' 'the UE holds a logical channel list'
chk "$M/nr_mac_gNB.h" '  pthread_mutex_t sched_lock;' 'scheduler mutex'
chk "$M/gNB_scheduler_ulsch.c" '  bool scheduled_something = false;' 'pf_ul preamble'
chk "$M/gNB_scheduler_ulsch.c" '    uint16_t max_rbSize = iterator->sched_inactive ? min_rb : bi.bwpSize;' 'grant size cap'
chk "$M/gNB_scheduler_ulsch.c" '    n_rb_sched[beam.idx] -= sched.rbSize;' 'resource block accounting'

echo "  --  container API available to the UE lookup:"
SEQ=$(find "$OAI/common" -name 'seq_arr.h' 2>/dev/null | head -1)
if [ -n "$SEQ" ]; then
  echo "      $SEQ"
  grep -oE '^[a-z_]+ *\*? *seq_arr_[a-z_]+' "$SEQ" | awk '{print "      " $0}' | head -12
  grep -q 'seq_arr_size' "$SEQ" && echo "  ok    seq_arr_size" || { echo "  FAIL  seq_arr_size absent"; FAIL=1; }
  grep -q 'seq_arr_at'   "$SEQ" && echo "  ok    seq_arr_at"   || { echo "  FAIL  seq_arr_at absent";   FAIL=1; }
else
  echo "  FAIL  seq_arr.h not found under $OAI/common"; FAIL=1
fi

CM=$(grep -rl 'gNB_scheduler_ulsch.c' "$OAI" --include=CMakeLists.txt 2>/dev/null | head -1)
if [ -n "$CM" ]; then echo "  ok    MAC sources listed in ${CM#$OAI/}"
else echo "  FAIL  cannot find the CMakeLists that lists gNB_scheduler_ulsch.c"; FAIL=1; fi

[ "$FAIL" = "0" ] || { echo; echo "Pre-flight failed. Nothing was changed. Send me the FAIL lines."; exit 1; }
echo; echo "pre-flight clean"
[ "${CHECK_ONLY:-0}" = "1" ] && exit 0

hdr "back up"
for f in "${FILES[@]}" "$CM"; do
  [ -f "$f.pre-slicing" ] || cp -a "$f" "$f.pre-slicing"
  echo "  $(basename "$f")"
done

hdr "install the new module"
cp -a "$SRC/nr_ul_slicing.h" "$SRC/nr_ul_slicing.c" "$M/"
cp -a "$SRC/ran_func_slice.c" "$RF/ran_func_slice.c"
echo "  nr_ul_slicing.{h,c} into NR_MAC_gNB"
echo "  ran_func_slice.c replaced"

hdr "hook the scheduler"
python3 - "$M" "$CM" <<'PY'
import sys, pathlib
M = pathlib.Path(sys.argv[1]); CM = pathlib.Path(sys.argv[2])

# --- nr_mac_gNB.h : include + per-instance state -------------------------
p = M/'nr_mac_gNB.h'; s = p.read_text()
if 'nr_ul_slicing.h' not in s:
    a = '} gNB_MAC_INST;'
    assert s.count(a) == 1
    s = s.replace(a,
        '  /// per-slice uplink resource block quotas set by the near-RT RIC\n'
        '  nr_ul_slice_state_t ul_slice;\n' + a)
    # place the include after the last existing one before the first typedef
    i = s.rfind('#include', 0, s.find('typedef'))
    j = s.find('\n', i) + 1
    s = s[:j] + '#include "nr_ul_slicing.h"\n' + s[j:]
    p.write_text(s); print('  nr_mac_gNB.h: include and ul_slice field added')
else:
    print('  nr_mac_gNB.h: already patched')

# --- gNB_scheduler_ulsch.c : three hooks in pf_ul ------------------------
p = M/'gNB_scheduler_ulsch.c'; s = p.read_text()
if 'nr_ul_slicing_begin_slot' in s:
    print('  gNB_scheduler_ulsch.c: already patched')
else:
    a = '  bool scheduled_something = false;'
    assert s.count(a) == 1
    s = s.replace(a, a + """

  /* Hook 1 of 3. Reset the per-slice budgets for this uplink slot. Inert while
     the RIC has configured no slices. */
  int n_rb_total_slice = 0;
  for (int i = 0; i < num_beams; i++)
    n_rb_total_slice += n_rb_sched[i];
  nr_ul_slicing_begin_slot(&nrmac->ul_slice, n_rb_total_slice);""")

    a = '    uint16_t max_rbSize = iterator->sched_inactive ? min_rb : bi.bwpSize;'
    assert s.count(a) == 1
    s = s.replace(a, a + """

    /* Hook 2 of 3. The slice quota binds the grant before the search for free
       resource blocks, so the allocator never sizes a grant it has to give
       back. A UE whose slice is spent is skipped here rather than allocated
       and trimmed, which keeps the accounting honest. */
    const int slice_idx = nr_ul_slicing_index_for_ue(&nrmac->ul_slice, iterator->UE);
    max_rbSize = nr_ul_slicing_cap(&nrmac->ul_slice, slice_idx, max_rbSize);
    if (nrmac->ul_slice.enabled && max_rbSize < min_rb) {
      if (slice_idx != NR_UL_SLICE_NO_MATCH)
        nrmac->ul_slice.s[slice_idx].denied_grants++;
      reset_beam_status(&nrmac->beam_info, frame, slot, iterator->UE->UE_beam_index, slots_per_frame, dci_beam.new_beam);
      reset_beam_status(&nrmac->beam_info, sched_frame, sched_slot, iterator->UE->UE_beam_index, slots_per_frame, beam.new_beam);
      LOG_D(NR_MAC, "[UE %04x][%4d.%2d] uplink slice budget spent, skipping\\n",
            iterator->UE->rnti, frame, slot);
      iterator++;
      continue;
    }""")

    a = '    n_rb_sched[beam.idx] -= sched.rbSize;'
    assert s.count(a) == 1
    s = s.replace(a, a + """
    /* Hook 3 of 3. Charge the grant to the slice that received it. */
    nr_ul_slicing_charge(&nrmac->ul_slice, slice_idx, sched.rbSize);""")
    p.write_text(s); print('  gNB_scheduler_ulsch.c: three hooks inserted')

# --- CMake ---------------------------------------------------------------
s = CM.read_text()
if 'nr_ul_slicing.c' in s:
    print('  CMakeLists.txt: already patched')
else:
    hits = [l for l in s.split('\n') if 'gNB_scheduler_ulsch.c' in l and not l.strip().startswith('#')]
    assert len(hits) >= 1, 'gNB_scheduler_ulsch.c is not listed on its own line'
    line = hits[0]
    sibling = line.replace('gNB_scheduler_ulsch.c', 'nr_ul_slicing.c')
    new = line + '\n' + sibling
    s = s.replace(line, new, 1)
    CM.write_text(s); print('  CMakeLists.txt: nr_ul_slicing.c added beside gNB_scheduler_ulsch.c')
    print('  >>> CHECK THIS LINE:'); print('      ' + new.replace('\n', ' | '))
PY

hdr "what changed"
for f in "${FILES[@]}" "$CM"; do
  printf '  %-45s ' "${f#$OAI/}"
  diff -q "$f.pre-slicing" "$f" >/dev/null 2>&1 && echo "unchanged" || echo "modified"
done
echo
echo "Now rebuild:"
echo "  cd $OAI/cmake_targets && ./build_oai --gNB --nrUE --build-e2 -w BLADERF --ninja \\"
echo "    --cmake-opt -DE2AP_VERSION=E2AP_V2 --cmake-opt -DKPM_VERSION=KPM_V2_03 \\"
echo "    --cmake-opt -DCMAKE_POLICY_VERSION_MINIMUM=3.5"
echo
echo "Revert with: REVERT=1 bash $0"

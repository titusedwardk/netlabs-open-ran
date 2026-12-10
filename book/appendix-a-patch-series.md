# Appendix A — Patch series

This appendix takes a clean checkout of the book's pinned software to a reviewed source state. Allow one sitting to rehearse the changes and a separate build and test window for the chapters that use them. You need storage for two local copies of the source and the companion kit. Source review and patching need no radio. Start with Chapters 0 and 4. Use Chapters 7–10 and 12 to verify the behaviour that the changed files implement.

```bash
# on the RAN host or your workstation
source ~/lab.env      # every terminal, every host, every chapter
```

A **patch** is a record of source changes. A **unified diff** shows file names, surrounding context and changed lines. A **hunk** is a consecutive block of such lines. A leading space keeps a line as context, `-` removes a line and `+` adds a line. In `@@ -a,b +c,d @@`, `a` and `c` are starting lines and `b` and `d` are lengths in the old and new file. Review the context as well as the change. Each diff below includes every hunk. Historical author/mail headers are omitted. The standalone filter diff's headers use relative names and omit timestamps. The Msg3 diff has one sanitised comment. The commands apply the canonical kit files.

**OAI (OpenAirInterface)** supplies the **gNB (next-generation Node B)**, the 5G base station, and **UE (User Equipment)** software. **RAN (Radio Access Network)** means the radio side of the network. **FlexRIC** supplies the **near-real-time RIC (RAN Intelligent Controller)** and the embedded gNB agent. **E2** is their signalling interface. An **xApp** is an application that uses the controller to receive reports or request supported changes. **RF (radio frequency)** describes the signal carried through a physical radio. **FDD (Frequency Division Duplex)** assigns separate uplink and downlink frequencies, as in our n1 example. **TDD (Time Division Duplex)** assigns transmit and receive intervals on the same carrier, as in the n78 reference. **Uplink (UL)** travels from UE to gNB and **downlink (DL)** travels from gNB to UE. The patch checks apply to the source irrespective of band. At run time use the selected band's complete configuration, including a compatible TDD pattern and random-access opportunities for unpaired spectrum.

**Test modes**

Table A-1: Command differences at the later behavioural gates. This appendix only runs source commands.

| Mode | What you need | What changes in the commands | Proves | Does not prove |
|---|---|---|---|---|
| Simulated | OAI pair and a writable UE working directory, or UERANSIM for the core alone | On the gNB use `--rfsim '--rfsimulator.[0].serveraddr' server` with separate `$RFSIM_GNB_ID` and `$RFSIM_NR_CELL_ID` in its config. Run the UE with `--rfsim '--rfsimulator.[0].serveraddr' 127.0.0.1` for loopback and copy `-C`, `-r`, `--numerology`, `--band`, `--ssb` and any paired `--CO` from the gNB's `Command line parameters for OAI UE:` output. For core-only acceptance use the Chapter 3 UERANSIM release with one UE process. | The OAI radio protocol in simulation, or the core session with UERANSIM. Chapter 10 adds E2 evidence. | Sample-clock and driver behaviour, physical signal quality or a phone result. |
| Cabled / conducted | Two compatible radios, protected 50-ohm coaxial paths, or a phone in a shield box with coupling antennas | Drop all simulator flags. For the Chapter 6 bladeRF example use the hardware launcher with `--tx-att "$CABLED_TX_ATT" --rxgain "$CABLED_RX_GAIN"`. The raw gNB selector is `'--RUs.[0].sdr_addrs' "*:serial=$SDR_SERIAL"`. Use UE `--usrp-args "*:serial=$UE_SDR_SERIAL" --ue-txgain "$CABLED_UE_TX_GAIN" --ue-rxgain "$CABLED_UE_RX_GAIN"`; for a phone use the handset route in §8.10. | Real waveform, driver and timing on the protected path when the physical and traffic gates pass. | Coverage beyond that fixture; this lab has no recorded conducted run. |
| Over the air (OTA) | Chapter 5 survey, authorised settings and band-matched antennas | Keep the physical selectors. For the bladeRF launcher use `--tx-att "$TX_ATT" --rxgain "$RX_GAIN"`; software UE uses `--ue-txgain "$UE_TX_ATT" --ue-rxgain "$UE_RX_GAIN"`. Choose the actual surveyed configuration. | The observed radiating link, including the tested handset where used. | Results for different bands, firmware or antenna arrangements. |

An **SDR (software-defined radio)** converts the host's waveform samples to and from RF. **Split 8** is the boundary at that sample connection. A **7.2x O-RU (Open Radio Access Network Radio Unit)** is a separate choice. Its **fronthaul** carries control and frequency-domain samples to a distributed unit over Ethernet. OAI uses `fhi_72`. Follow §6.16 for that build, its synchronisation and management, and the C/U/S/M planes (control, user data, synchronisation and management). It needs **PTP (Precision Time Protocol)** hardware timestamps, a **DPDK (Data Plane Development Kit)** compatible network adapter and isolated processor cores. Its simulated twin replaces the fronthaul. Its conducted test uses the vendor-approved RF ports and calibrated protective chain. Its OTA test adds the authorised radio and antenna checks. The portable bladeRF build cannot validate any of those fronthaul-specific dependencies.

**TX** means transmit, **RX** means receive, **dBm** gives power relative to 1 milliwatt and **dB** is a logarithmic ratio. Use separate protected paths for FDD. For TDD verify a separate-per-direction or approved combined path and the switching/isolation in every state. With illustrative TX 0 dBm, two 30 dB pads and 2 dB cable/block loss, RX is `0 - 30 - 30 - 2 = -62 dBm`. With the other source at +10 dBm and the same losses it is `+10 - 30 - 30 - 2 = -52 dBm`. If an example receiver damage limit is −10 dBm, the margins are 52 dB and 42 dB respectively. Enter the actual maximum TX, minimum in-band losses and receiver limits in Appendix E. Check the working range too, and start at the highest suitable attenuation. The band and power you transmit at must be authorised for your site by your national regulator. Get that in writing first.

Choose a **band** by its number first. Open OAI's `common/utils/nr/nr_common.c`, `nr_bandtable[]`, and use §5.3.5, Table 5-1, with the §5.8.5 planner. Compare both nominal channel edges against the rows before selecting a radio. **FR1 (Frequency Range 1)** includes FDD, TDD, **SDL (supplementary downlink)** and **SUL (supplementary uplink)**. A supplementary carrier lacks one direction and needs a supported anchor. The same planning rule covers shared n48 and unlicensed n46, n96 and n102, with the applicable access conditions. In **FR2 (Frequency Range 2)**, the millimetre-wave family spans n257–n262 in this discussion. The inspected pin has n257, n258, n260 and n261 rows. Use §6.15 for physical band reach, external frequency conversion and beam handling. The n257 simulator reference reached `RRCSetup`, the initial radio connection setup message, without millimetre-wave hardware. The n1, n78 and n77 reference twins in the other chapters have their own evidence. That does not extend any of them to registration or a packet test without the core. **NTN (Non-Terrestrial Network)** examples n254/255/256 are simulation references using a propagation model for satellite conditions.

> **Not verified in our lab:** Check missing FR2 bands against the applicable TS 38.101-2 release and OAI source. Verify physical FR2 and 7.2x on the selected hardware using Chapter 6.

## A.1 Choose the source route

**What we are doing.** Pick a **base commit**, an exact version of the source recorded in Git, and a route from it. A **submodule** is a separately versioned repository referenced by a **gitlink**, the parent repository's entry for the child commit. A **snapshot** combines a tracked-file diff with copies of added files. A **tracked** file has an entry in Git's index, the list of paths and versions Git manages.

**Why.** The same change can exist in a standalone diff and a snapshot. Adding each file successively would repeat these changes. The broadcast patch needs the snapshot's added scheduler line in the top-level build list.

**Before you start.** The kit must contain `ran/oai/BASE_COMMIT`, which specifies `c1462838b2f8a007bbd33e34c2be61cb3846ad5b` (OAI tag `2026.w11`). Its embedded FlexRIC gitlink points at `6a595d8b243601b7148f60b5cb2cec47658e58c5`. The same FlexRIC commit is the starting point for the separate controller build. All patch paths in the catalogue are relative to the kit. OAI file paths are relative to `$OAI_DIR`. FlexRIC paths are relative to `$OAI_DIR/openair2/E2AP/flexric` for the embedded agent, or the independent controller clone for the RIC build.

**Steps.**

1. Select the snapshot route for the book build. In order it restores the parent diff, three new files and the FlexRIC diff, then adds broadcast and the Msg3 fix. The E2-enabled portable build next adds the two embedded-agent fixes in that order. Appendix A's snapshot script includes those two source changes, ready for the Chapter 10 build. Ordinary `ran/oai/get-oai.sh` does the snapshot, broadcast and Msg3 portions.
2. If reviewing standalone carrier diffs, start again at the base and follow the order in §A.4. The three UE fixes, reconnect fallback and two QoS patches are already present in the snapshot baseline. The legacy loose slicing files have a dedicated catalogue in §A.7. Use the snapshot route for the build.
3. For the controller or monitor, apply §A.5 to an independent clean clone at the FlexRIC pin. The cluster builder and §10.3 use this split deliberately. The RIC receives E2 and the agent initiates it. Rebuilding the controller cannot deploy changes to the linked agent.

Table A-2: Source routes in build order.

| Starting point | Sequence | Owner |
|---|---|---|
| OAI base and pinned embedded FlexRIC | Parent snapshot → new files → FlexRIC diff → SIB8 → Msg3 → E2 no-RIC → E2 robust (last two enabled for E2 build) | §§4.2–4.5, 9.14, 10.4, 12.9 |
| OAI base, isolated review | Six standalone UE/gNB diffs → Chapter 4 allow-list hunk → Msg3; SIB8 context requires the snapshot route | §§4.4, 7.5–7.8, 8.8, 9.6–9.7, 12.9 |
| Separate FlexRIC at the same pin | Standalone KPM filter → RIC/monitor defaults → RIC node replacement | §§10.3, 10.5 |

![Figure A-1: Source paths from the OAI and FlexRIC pins](images/diagrams/appA-patch-routes.svg)

*Figure A-1: Each route starts at a clean base.*

**Check.** On an untouched candidate checkout the following prints the full OAI commit and the gitlink recorded in that commit. The final command prints no paths in a clean, initialised tree.

```bash
# on the RAN host, in the clean source candidate
git -C "$OAI_DIR" rev-parse HEAD
git -C "$OAI_DIR" ls-tree HEAD openair2/E2AP/flexric
git -C "$OAI_DIR" status --porcelain=v1 --untracked-files=all --ignore-submodules=none
```

You should see:

```text
c1462838b2f8a007bbd33e34c2be61cb3846ad5b
160000 commit 6a595d8b243601b7148f60b5cb2cec47658e58c5	openair2/E2AP/flexric
```

**If it goes wrong.** A different commit or a changed submodule requires a fresh local checkout. See Chapter 4 §4.2 for how its offline restore obtains pinned submodules. Preserve the present checkout. A checkout's `-dirty` marker is a description of work file changes, so reading it as a new FlexRIC commit leads to an invalid Git object.

> **With an AI agent.** Give it the inventory, the kit patch directories and the two source pins. Permit read-only inspection and work in a disposable local checkout.
>
> ```text
> Identify which patch route this checkout belongs to. Show both Git object
> IDs, worktree status, and forward and reverse checks for the matching
> carriers. Give each failing hunk with its file, enclosing function and
> prerequisite. Keep the deployed source and binaries outside the exercise.
> ```
>
> The human compares the reported base and expected route before authorising a build.

## A.2 The exact snapshot and its two gNB follow-ups

**What we are doing.** Read the full book source route in application order. Use §A.10 for the checked commands as a unit.

**Why.** The snapshot carries both tracked edits and new paths. Omitting either half leaves code that calls functions it cannot link.

**Before you start.** Both source pins and local worktrees satisfy §A.1.

**Steps.**

1. Review the next five subsections in order, then apply the single `snapshot` block in §A.10.

**Check.** Match the two worktree file lists, compare the three copies and require the snapshot PASS.

**If it goes wrong.** A missing `nr_ul_slicing.c` after restore means the new-file copy did not complete.

> **With an AI agent.** Provide the next diffs and the paired source pins. Permit a disposable source-only review.
>
> ```text
> List all baseline paths, including the files the second repository owns.
> Show the actual check result, the first failing context if any, and the
> proposed files for human review before any build.
> ```
>
> The human checks the stated route and accepts the source gate above.

### A.2.1 `tracked-changes.diff`

Restore the build allow-list, software UE repairs, gNB reconnect and session repairs, and baseline uplink scheduling hooks. The standalone carrier diffs in §A.4 give the same individual changes where available.

Kit source [`tracked-changes.diff`](../ran/oai/snapshot/tracked-changes.diff). Presented in §§4.2–4.3, 7.5–7.7, 8.8, 9.6–9.7 and 10.8.

Apply at the matching stage. Run the corresponding check first, as in §A.10.

```bash
# on the RAN host or source-review workstation
git -C "$OAI_DIR" apply --exclude=openair2/E2AP/flexric "$KIT/ran/oai/snapshot/tracked-changes.diff"
```

The build list registers the new uplink allocation module. The **MAC (Medium Access Control)** scheduler awards radio resources. In `pf_ul()`, the three hooks initialise budgets, cap new grants and debit grants actually awarded. Retransmissions use their existing earlier path. `ran_func_slice.c` handles the **SLICE** service model’s controls and leaves its own reports synthetic. A service model describes the reports or control messages for an E2 function. The radio connection and QoS hunks have their individual interpretation in §§A.4.4–A.4.6. The gitlink line records `-dirty` context. Excluding it keeps the child commit fixed while the child diff supplies its worktree changes.

Files and old-source anchors in diff order. Named anchors use the Git hunk context. The full surrounding lines follow.

- `CMakeLists.txt`
  - Old line 1271, `set (MAC_NR_SRC`.
- `cmake_targets/tools/build_helper`
  - Old line 103, `get_distribution_release() {`.
- `executables/nr-ue-ru.c`
  - Old line 315, `void nrue_init_openair0(void)`.
- `openair1/PHY/NR_UE_TRANSPORT/nr_initial_sync.c`
  - Old line 322, `void nr_scan_ssb(void *arg)`.
- `openair1/PHY/NR_UE_TRANSPORT/nr_prach.c`
  - Old line 56, `int32_t generate_nr_prach(PHY_VARS_NR_UE *ue, uint8_t gNB_id, int frame, uint8_t`.
- `openair2/COMMON/ngap_messages_types.h`
  - Old line 204, `typedef struct {`.
- `openair2/E2AP/RAN_FUNCTION/CUSTOMIZED/ran_func_slice.c`
  - Old line 19.
- `openair2/E2AP/flexric`
  - Old line 1.
- `openair2/LAYER2/NR_MAC_gNB/gNB_scheduler_ulsch.c`
  - Old line 1981, `static int  pf_ul(gNB_MAC_INST *nrmac,`.
  - Old line 2185, `static int  pf_ul(gNB_MAC_INST *nrmac,`.
  - Old line 2300, `static int  pf_ul(gNB_MAC_INST *nrmac,`.
- `openair2/LAYER2/NR_MAC_gNB/nr_mac_gNB.h`
  - Old line 90.
  - Old line 1010, `typedef struct gNB_MAC_INST_s {`.
- `openair2/LAYER2/nr_pdcp/cucp_cuup_handler.c`
  - Old line 192, `void e1_bearer_context_setup(const e1ap_bearer_setup_req_t *req)`.
- `openair2/RRC/NR/nr_rrc_defs.h`
  - Old line 121, `typedef struct pdu_session_param_s {`.
- `openair2/RRC/NR/rrc_gNB.c`
  - Old line 1567, `static void rrc_handle_RRCReestablishmentRequest(gNB_RRC_INST *rrc,`.
- `openair2/RRC/NR/rrc_gNB_NGAP.c`
  - Old line 427, `bool trigger_bearer_setup(gNB_RRC_INST *rrc, gNB_RRC_UE_t *UE, int n, pdusession`.
  - Old line 933, `void rrc_gNB_process_NGAP_PDUSESSION_SETUP_REQ(MessageDef *msg_p, instance_t ins`.
  - Old line 1026, `int rrc_gNB_process_NGAP_PDUSESSION_MODIFY_REQ(const ngap_pdusession_modify_req_`.
  - Old line 1081, `int rrc_gNB_send_NGAP_PDUSESSION_MODIFY_RESP(gNB_RRC_INST *rrc, gNB_RRC_UE_t *UE`.
- `openair2/RRC/NR/rrc_gNB_radio_bearers.c`
  - Old line 73, `nr_rrc_qos_t *add_qos(seq_arr_t *qos, const pdusession_level_qos_parameter_t *in`.
- `openair2/SDAP/nr_sdap/nr_sdap_entity.c`
  - Old line 78, `void nr_pdcp_submit_sdap_ctrl_pdu(ue_id_t ue_id, int sdap_ctrl_pdu_drb, nr_sdap_`.
  - Old line 105, `static bool nr_sdap_tx_entity(nr_sdap_entity_t *entity,`.
  - Old line 219, `static void nr_sdap_rx_entity(nr_sdap_entity_t *entity,`.
- `openair3/NGAP/ngap_gNB_handlers.c`
  - Old line 995, `static int ngap_gNB_handle_pdusession_setup_request(sctp_assoc_t assoc_id, uint3`.
  - Old line 1172, `static bool decodePDUSessionResourceModify(pdusession_transfer_t *out, const OCT`.
  - Old line 1179, `static bool decodePDUSessionResourceModify(pdusession_transfer_t *out, const OCT`.
  - Old line 1267, `static int ngap_gNB_handle_pdusession_modify_request(sctp_assoc_t assoc_id, uint`.
- `openair3/NGAP/ngap_gNB_pdu_session_management.c`
  - Old line 210, `int ngap_gNB_pdusession_modify_resp(instance_t instance, ngap_pdusession_modify_`.
  - Old line 239, `int ngap_gNB_pdusession_modify_resp(instance_t instance, ngap_pdusession_modify_`.
- `openair3/NGAP/ngap_msg_includes.h`
  - Old line 86.

```diff
diff --git a/CMakeLists.txt b/CMakeLists.txt
index 1cb3e09..32154dc 100644
--- a/CMakeLists.txt
+++ b/CMakeLists.txt
@@ -1271,6 +1271,7 @@ set (MAC_NR_SRC
   ${NR_GNB_MAC_DIR}/gNB_scheduler_bch.c
   ${NR_GNB_MAC_DIR}/gNB_scheduler_dlsch.c
   ${NR_GNB_MAC_DIR}/gNB_scheduler_ulsch.c
+  ${NR_GNB_MAC_DIR}/nr_ul_slicing.c
   ${NR_GNB_MAC_DIR}/gNB_scheduler_primitives.c
   ${NR_GNB_MAC_DIR}/gNB_scheduler_phytest.c
   ${NR_GNB_MAC_DIR}/gNB_scheduler_uci.c
diff --git a/cmake_targets/tools/build_helper b/cmake_targets/tools/build_helper
index 48be9ec..10a0f27 100755
--- a/cmake_targets/tools/build_helper
+++ b/cmake_targets/tools/build_helper
@@ -103,7 +103,7 @@ get_distribution_release() {
 check_supported_distribution() {
     local distribution=$(get_distribution_release)
     case "$distribution" in
-        "ubuntu24.04") return 0 ;;
+        "ubuntu24.04" | "ubuntu26.04") return 0 ;;
         "ubuntu22.04") return 0 ;;
         "debian11")    return 0 ;;
         "debian12")    return 0 ;;
diff --git a/executables/nr-ue-ru.c b/executables/nr-ue-ru.c
index 2e082b1..f3a18da 100644
--- a/executables/nr-ue-ru.c
+++ b/executables/nr-ue-ru.c
@@ -315,6 +315,14 @@ void nrue_init_openair0(void)
     openair0_config_t *cfg = &openair0_cfg[ru_id];
     cfg->configFilename    = NULL;
     cfg->sample_rate       = frame_parms->samples_per_subframe * 1e3;
+    // RF filter bandwidth, as the gNB sets it; left at 0, bladeRF clamps to 1.5 MHz
+    double unused_sample_rate;
+    get_samplerate_and_bw(frame_parms->numerology_index,
+                          frame_parms->N_RB_DL,
+                          frame_parms->threequarter_fs,
+                          &unused_sample_rate,
+                          &cfg->tx_bw,
+                          &cfg->rx_bw);
 
     if (frame_parms->frame_type == TDD)
       cfg->duplex_mode = duplex_mode_TDD;
diff --git a/openair1/PHY/NR_UE_TRANSPORT/nr_initial_sync.c b/openair1/PHY/NR_UE_TRANSPORT/nr_initial_sync.c
index 31566fd..0c50c16 100644
--- a/openair1/PHY/NR_UE_TRANSPORT/nr_initial_sync.c
+++ b/openair1/PHY/NR_UE_TRANSPORT/nr_initial_sync.c
@@ -322,7 +322,8 @@ void nr_scan_ssb(void *arg)
     nr_ssb_search_params_t search_params = {
         .frame_parms = fp,
         .rxdata = rxdata,
-        .rxdata_size = fp->samples_per_frame,
+        // an SSB near the end of this frame may run on into the next buffered frame
+        .rxdata_size = (ssbInfo->nFrames - frame_id) * fp->samples_per_frame,
         .ssb_start_subcarrier = ssbInfo->gscnInfo.ssbFirstSC,
         .target_nid_cell = ssbInfo->targetNidCell,
         .exclude_nid_cell = -1, // No exclusion for initial sync
diff --git a/openair1/PHY/NR_UE_TRANSPORT/nr_prach.c b/openair1/PHY/NR_UE_TRANSPORT/nr_prach.c
index d55b81e..240d48e 100644
--- a/openair1/PHY/NR_UE_TRANSPORT/nr_prach.c
+++ b/openair1/PHY/NR_UE_TRANSPORT/nr_prach.c
@@ -56,7 +56,8 @@ int32_t generate_nr_prach(PHY_VARS_NR_UE *ue, uint8_t gNB_id, int frame, uint8_t
   fapi_nr_ul_config_prach_pdu *prach_pdu = &ue->prach_vars[gNB_id]->prach_pdu;
 
   const int fd_occasion = prach_pdu->num_ra;
-  const int16_t amp = prach_pdu->prach_tx_power;
+  // prach_tx_power is in dBm; the sequence is scaled by the linear amplitude set in nr_ue_prach_procedures()
+  const int16_t amp = ue->prach_vars[gNB_id]->amp;
   const int prach_sequence_length = nrUE_config->prach_config.prach_sequence_length;
   const int N_ZC = (prach_sequence_length == 0) ? 839 : 139;
   const int mu = nrUE_config->prach_config.prach_sub_c_spacing;
diff --git a/openair2/COMMON/ngap_messages_types.h b/openair2/COMMON/ngap_messages_types.h
index 85d61bb..107b449 100644
--- a/openair2/COMMON/ngap_messages_types.h
+++ b/openair2/COMMON/ngap_messages_types.h
@@ -204,6 +204,9 @@ typedef struct {
   pdu_session_type_t pdu_session_type;
   // UPF endpoint of the NG-U (N3) transport bearer
   gtpu_tunnel_t n3_incoming;
+  // QoS Flow to Release List (PDU Session Resource Modify Request Transfer only)
+  uint8_t nb_qos_release;
+  uint8_t qos_release[MAX_QOS_FLOWS];
 } pdusession_transfer_t;
 
 typedef enum pdusession_qosflow_mapping_ind_e{
diff --git a/openair2/E2AP/RAN_FUNCTION/CUSTOMIZED/ran_func_slice.c b/openair2/E2AP/RAN_FUNCTION/CUSTOMIZED/ran_func_slice.c
index 11ce8b5..d3689f8 100644
--- a/openair2/E2AP/RAN_FUNCTION/CUSTOMIZED/ran_func_slice.c
+++ b/openair2/E2AP/RAN_FUNCTION/CUSTOMIZED/ran_func_slice.c
@@ -19,52 +19,192 @@
  *      contact@openairinterface.org
  */
 
+/*
+ * SLICE service model handler.
+ *
+ * Upstream this file is a stub. read_slice_sm filled its indication from
+ * FlexRIC's random test data generator, and write_ctrl_slice_sm printed the
+ * requested operation and returned success without touching the scheduler.
+ * The control path now reaches the uplink scheduler through nr_ul_slicing.
+ *
+ * The read path is left as it was. Reporting real per-slice statistics is a
+ * separate change, and leaving the generator in place makes it obvious that
+ * the numbers are not yet real rather than quietly plausible.
+ */
+
 #include "ran_func_slice.h"
 #include "../../flexric/test/rnd/fill_rnd_data_slice.h"
+#include "openair2/LAYER2/NR_MAC_gNB/nr_ul_slicing.h"
+#include "common/utils/LOG/log.h"
+
 #include <assert.h>
 #include <stdio.h>
+#include <stdlib.h>
+#include <string.h>
 
 bool read_slice_sm(void* data)
 {
   assert(data != NULL);
-//  assert(data->type == SLICE_STATS_V0);
-
   slice_ind_data_t* slice = (slice_ind_data_t*)data;
   fill_slice_ind_data(slice);
-
   return true;
 }
 
 void read_slice_setup_sm(void* data)
 {
   assert(data != NULL);
-//  assert(data->type == SLICE_AGENT_IF_E2_SETUP_ANS_V0 );
+  assert(0 != 0 && "Not supported");
+}
 
-  assert(0 !=0 && "Not supported");
+/* The service model carries a slice id and a free-form label but no S-NSSAI.
+   A label of the form "sst=N" names the service type; anything else defaults
+   to 1, which is what every slice on this testbed uses. */
+static uint8_t sst_from_label(fr_slice_t const* s)
+{
+  /* The label is NOT null terminated. FlexRIC's own senders allocate exactly
+     len_label bytes and memcpy into them, so strstr and atoi would both read
+     past the end. Scan within the declared length and copy out. */
+  if (s->label == NULL || s->len_label == 0)
+    return 1;
+  char buf[32];
+  uint32_t n = s->len_label < sizeof(buf) - 1 ? s->len_label : (uint32_t)sizeof(buf) - 1;
+  memcpy(buf, s->label, n);
+  buf[n] = '\0';
+  char const* p = strstr(buf, "sst=");
+  if (p != NULL) {
+    int v = atoi(p + 4);
+    if (v > 0 && v < 256)
+      return (uint8_t)v;
+  }
+  return 1;
+}
+
+static bool translate_ul_slices(ul_dl_slice_conf_t const* ul,
+                                uint32_t* ids,
+                                uint8_t* ssts,
+                                uint16_t* quotas,
+                                float* pcts,
+                                uint8_t* out_n)
+{
+  uint8_t n = 0;
+  for (uint32_t i = 0; i < ul->len_slices && n < NR_MAX_UL_SLICES; i++) {
+    fr_slice_t const* s = &ul->slices[i];
+    uint16_t q = 0;
+    float pct = 0.0f;
+
+    switch (s->params.type) {
+      case SLICE_ALG_SM_V0_STATIC: {
+        /* The width of the range becomes the quota. The absolute positions are
+           not honoured, because the uplink allocator places each grant at the
+           first free block it finds rather than at a fixed offset. */
+        uint32_t lo = s->params.u.sta.pos_low;
+        uint32_t hi = s->params.u.sta.pos_high;
+        q = (hi >= lo) ? (uint16_t)(hi - lo + 1) : 0;
+        break;
+      }
+      case SLICE_ALG_SM_V0_NVS: {
+        if (s->params.u.nvs.conf != SLICE_SM_NVS_V0_CAPACITY) {
+          LOG_W(NR_MAC, "[SLICE] slice %u uses NVS rate, which needs a rate to PRB model "
+                        "this build does not have. Use NVS capacity or static.\n", s->id);
+          return false;
+        }
+        pct = s->params.u.nvs.u.capacity.u.pct_reserved;
+        if (pct > 1.0f)
+          pct /= 100.0f; /* accept a reserved capacity given either way */
+        if (pct < 0.0f || pct > 1.0f) {
+          LOG_W(NR_MAC, "[SLICE] slice %u reserved capacity out of range\n", s->id);
+          return false;
+        }
+        break;
+      }
+      default:
+        LOG_W(NR_MAC, "[SLICE] slice %u uses algorithm %d, which this build does not "
+                      "implement. Supported: static and NVS capacity.\n",
+              s->id, (int)s->params.type);
+        return false;
+    }
+
+    ids[n] = s->id;
+    ssts[n] = sst_from_label(s);
+    quotas[n] = q;
+    pcts[n] = pct;
+    n++;
+  }
+  *out_n = n;
+  return true;
 }
 
 sm_ag_if_ans_t write_ctrl_slice_sm(void const* data)
 {
   assert(data != NULL);
-//  assert(data->type == SLICE_CTRL_REQ_V0);
-
-  slice_ctrl_req_data_t const* slice_req_ctrl = (slice_ctrl_req_data_t const* )data; // &data->slice_req_ctrl;
+  slice_ctrl_req_data_t const* slice_req_ctrl = (slice_ctrl_req_data_t const*)data;
   slice_ctrl_msg_t const* msg = &slice_req_ctrl->msg;
 
-  if(msg->type == SLICE_CTRL_SM_V0_ADD){
-    printf("[E2 Agent]: SLICE CONTROL ADD rx\n");
-  } else if (msg->type == SLICE_CTRL_SM_V0_DEL){
-    printf("[E2 Agent]: SLICE CONTROL DEL rx\n");
-  } else if (msg->type == SLICE_CTRL_SM_V0_UE_SLICE_ASSOC){
-    printf("[E2 Agent]: SLICE CONTROL ASSOC rx\n");
+  char* diag = NULL;
+  bool ok = false;
+
+  if (msg->type == SLICE_CTRL_SM_V0_ADD) {
+    ul_dl_slice_conf_t const* ul = &msg->u.add_mod_slice.ul;
+    uint32_t ids[NR_MAX_UL_SLICES];
+    uint8_t ssts[NR_MAX_UL_SLICES];
+    uint16_t quotas[NR_MAX_UL_SLICES];
+    float pcts[NR_MAX_UL_SLICES];
+    uint8_t n = 0;
+
+    /* The uplink section names its scheduler. That field exists to say which
+       scheduler the slices run under, so it is the natural place to carry the
+       work-conserving choice rather than inventing a side channel. A name
+       containing WC lets a slice that has spent its quota draw on blocks no
+       slice claimed; anything else keeps the partition hard. The name is not
+       null terminated, so it is copied out under its declared length. */
+    bool wc = false;
+    if (ul->sched_name != NULL && ul->len_sched_name > 0) {
+      char sn[32];
+      uint32_t k = ul->len_sched_name < sizeof(sn) - 1 ? ul->len_sched_name : (uint32_t)sizeof(sn) - 1;
+      memcpy(sn, ul->sched_name, k);
+      sn[k] = '\0';
+      wc = (strstr(sn, "WC") != NULL) || (strstr(sn, "wc") != NULL);
+    }
+
+    if (translate_ul_slices(ul, ids, ssts, quotas, pcts, &n))
+      ok = nr_ul_slicing_set_quotas(0, ids, ssts, quotas, pcts, wc, n, &diag);
+
+    LOG_I(NR_MAC, "[SLICE] CONTROL ADD, %u uplink slice(s), work conserving %s, %s%s%s\n",
+          n, wc ? "ON" : "off", ok ? "applied" : "refused",
+          diag ? ": " : "", diag ? diag : "");
+
+    if (msg->u.add_mod_slice.dl.len_slices > 0)
+      LOG_W(NR_MAC, "[SLICE] %u downlink slice(s) in the request were ignored. "
+                    "Only uplink slicing is implemented.\n",
+            msg->u.add_mod_slice.dl.len_slices);
+
+  } else if (msg->type == SLICE_CTRL_SM_V0_DEL) {
+    del_slice_conf_t const* del = &msg->u.del_slice;
+    ok = nr_ul_slicing_delete(0, del->ul, del->len_ul, &diag);
+    LOG_I(NR_MAC, "[SLICE] CONTROL DEL, %u uplink slice(s), %s%s%s\n",
+          del->len_ul, ok ? "applied" : "refused",
+          diag ? ": " : "", diag ? diag : "");
+
+  } else if (msg->type == SLICE_CTRL_SM_V0_UE_SLICE_ASSOC) {
+    /* UEs reach their slice through the S-NSSAI on their data radio bearer,
+       which the MAC already holds, so an explicit association by RNTI is not
+       needed here. Accepting it silently would be misleading. */
+    LOG_W(NR_MAC, "[SLICE] CONTROL ASSOC received and ignored. UEs are mapped to "
+                  "slices by S-NSSAI, not by RNTI, in this build.\n");
+    ok = false;
+
   } else {
-    assert(0!=0 && "Unknown msg_type!");
+    LOG_E(NR_MAC, "[SLICE] unknown control message type %d\n", (int)msg->type);
+    ok = false;
   }
 
+  free(diag);
+
+  /* The answer is built exactly as upstream built it. Returning a CONTROL
+     FAILURE with a diagnostic to the RIC needs the outcome union populated,
+     which is a separate change; for now a refusal is visible in the gNB log
+     rather than at the xApp. */
   sm_ag_if_ans_t ans = {.type = CTRL_OUTCOME_SM_AG_IF_ANS_V0};
   ans.ctrl_out.type = SLICE_AGENT_IF_CTRL_ANS_V0;
   return ans;
-
 }
-
-
diff --git a/openair2/E2AP/flexric b/openair2/E2AP/flexric
--- a/openair2/E2AP/flexric
+++ b/openair2/E2AP/flexric
@@ -1 +1 @@
-Subproject commit 6a595d8b243601b7148f60b5cb2cec47658e58c5
+Subproject commit 6a595d8b243601b7148f60b5cb2cec47658e58c5-dirty
diff --git a/openair2/LAYER2/NR_MAC_gNB/gNB_scheduler_ulsch.c b/openair2/LAYER2/NR_MAC_gNB/gNB_scheduler_ulsch.c
index 0998eb4..8ba734a 100644
--- a/openair2/LAYER2/NR_MAC_gNB/gNB_scheduler_ulsch.c
+++ b/openair2/LAYER2/NR_MAC_gNB/gNB_scheduler_ulsch.c
@@ -1981,6 +1981,13 @@ static int  pf_ul(gNB_MAC_INST *nrmac,
   int numUE = 0;
   bool scheduled_something = false;
 
+  /* Hook 1 of 3. Reset the per-slice budgets for this uplink slot. Inert while
+     the RIC has configured no slices. */
+  int n_rb_total_slice = 0;
+  for (int i = 0; i < num_beams; i++)
+    n_rb_total_slice += n_rb_sched[i];
+  nr_ul_slicing_begin_slot(&nrmac->ul_slice, n_rb_total_slice);
+
   /* Loop UE_list to calculate throughput and coeff */
   UE_iterator(UE_list, UE) {
 
@@ -2185,6 +2192,23 @@ static int  pf_ul(gNB_MAC_INST *nrmac,
     /* if it's for inactivity, min_grant_prb is enough, otherwise check what
      * would be the maximum */
     uint16_t max_rbSize = iterator->sched_inactive ? min_rb : bi.bwpSize;
+
+    /* Hook 2 of 3. The slice quota binds the grant before the search for free
+       resource blocks, so the allocator never sizes a grant it has to give
+       back. A UE whose slice is spent is skipped here rather than allocated
+       and trimmed, which keeps the accounting honest. */
+    const int slice_idx = nr_ul_slicing_index_for_ue(&nrmac->ul_slice, iterator->UE);
+    max_rbSize = nr_ul_slicing_cap(&nrmac->ul_slice, slice_idx, max_rbSize);
+    if (nrmac->ul_slice.enabled && max_rbSize < min_rb) {
+      if (slice_idx != NR_UL_SLICE_NO_MATCH)
+        nrmac->ul_slice.s[slice_idx].denied_grants++;
+      reset_beam_status(&nrmac->beam_info, frame, slot, iterator->UE->UE_beam_index, slots_per_frame, dci_beam.new_beam);
+      reset_beam_status(&nrmac->beam_info, sched_frame, sched_slot, iterator->UE->UE_beam_index, slots_per_frame, beam.new_beam);
+      LOG_D(NR_MAC, "[UE %04x][%4d.%2d] uplink slice budget spent, skipping\n",
+            iterator->UE->rnti, frame, slot);
+      iterator++;
+      continue;
+    }
     uint16_t available_rb = 1;
     while (rbStart + available_rb < bi.bwpSize && !(rballoc_mask[rbStart + bi.bwpStart + available_rb] & slbitmap) && available_rb < max_rbSize)
       available_rb++;
@@ -2300,6 +2324,8 @@ static int  pf_ul(gNB_MAC_INST *nrmac,
     post_process_ulsch(nrmac, pp_pusch, iterator->UE, &sched);
 
     n_rb_sched[beam.idx] -= sched.rbSize;
+    /* Hook 3 of 3. Charge the grant to the slice that received it. */
+    nr_ul_slicing_charge(&nrmac->ul_slice, slice_idx, sched.rbSize);
     for (int rb = bi.bwpStart; rb < sched.rbSize; rb++)
       rballoc_mask[rb + sched.rbStart] |= slbitmap;
 
diff --git a/openair2/LAYER2/NR_MAC_gNB/nr_mac_gNB.h b/openair2/LAYER2/NR_MAC_gNB/nr_mac_gNB.h
index adbba9c..87ef19e 100644
--- a/openair2/LAYER2/NR_MAC_gNB/nr_mac_gNB.h
+++ b/openair2/LAYER2/NR_MAC_gNB/nr_mac_gNB.h
@@ -90,6 +90,7 @@
 #include "LAYER2/NR_MAC_COMMON/nr_mac_common.h"
 #include "LAYER2/NR_MAC_gNB/mac_config.h"
 #include "NR_TAG.h"
+#include "nr_ul_slicing.h"
 
 /* Defs */
 #define MAX_NUM_BWP 5
@@ -1010,6 +1011,8 @@ typedef struct gNB_MAC_INST_s {
 
   dlul_mac_stats_t mac_stats;
   uint64_t num_scheduled_prach_rx;
+  /// per-slice uplink resource block quotas set by the near-RT RIC
+  nr_ul_slice_state_t ul_slice;
 } gNB_MAC_INST;
 
 #endif /*__LAYER2_NR_MAC_GNB_H__ */
diff --git a/openair2/LAYER2/nr_pdcp/cucp_cuup_handler.c b/openair2/LAYER2/nr_pdcp/cucp_cuup_handler.c
index 2789390..1d254e9 100644
--- a/openair2/LAYER2/nr_pdcp/cucp_cuup_handler.c
+++ b/openair2/LAYER2/nr_pdcp/cucp_cuup_handler.c
@@ -192,7 +192,12 @@ void e1_bearer_context_setup(const e1ap_bearer_setup_req_t *req)
     AssertFatal(req_pdu->numDRB2Setup == 1, "can only handle one DRB per PDU session\n");
     resp_pdu->numDRBSetup = req_pdu->numDRB2Setup;
     const DRB_nGRAN_to_setup_t *req_drb = &req_pdu->DRBnGRanList[0];
-    AssertFatal(req_drb->numQosFlow2Setup == 1, "can only handle one QoS Flow per DRB\n");
+    // several QoS flows (e.g. IMS signalling + voice) can be multiplexed on the DRB: SDAP maps them all,
+    // uplink GTP-U is marked with the first (default) flow's QFI
+    AssertFatal(req_drb->numQosFlow2Setup >= 1 && req_drb->numQosFlow2Setup <= MAX_QOS_FLOWS,
+                "invalid number of QoS Flows %d for DRB %ld\n",
+                req_drb->numQosFlow2Setup,
+                req_drb->id);
     DRB_nGRAN_setup_t *resp_drb = &resp_pdu->DRBnGRanList[0];
     resp_drb->id = req_drb->id;
     resp_drb->numQosFlowSetup = req_drb->numQosFlow2Setup;
diff --git a/openair2/RRC/NR/nr_rrc_defs.h b/openair2/RRC/NR/nr_rrc_defs.h
index e9d016a..50ae04e 100644
--- a/openair2/RRC/NR/nr_rrc_defs.h
+++ b/openair2/RRC/NR/nr_rrc_defs.h
@@ -121,6 +121,9 @@ typedef struct pdu_session_param_s {
   pdu_session_status_t status;
   uint8_t xid; // transaction_id
   ngap_cause_t cause;
+  // QFIs added/modified by the ongoing PDU Session Resource Modify, reported in its response
+  uint8_t nb_qos_mod;
+  uint8_t qos_mod[MAX_QOS_FLOWS];
 } rrc_pdu_session_param_t;
 
 typedef struct drb_s {
diff --git a/openair2/RRC/NR/rrc_gNB.c b/openair2/RRC/NR/rrc_gNB.c
index 7fea00e..f5875b9 100644
--- a/openair2/RRC/NR/rrc_gNB.c
+++ b/openair2/RRC/NR/rrc_gNB.c
@@ -1567,6 +1567,13 @@ static void rrc_handle_RRCReestablishmentRequest(gNB_RRC_INST *rrc,
   }
   gNB_RRC_UE_t *UE = &ue_context_p->ue_context;
 
+  /* Local change: always fall back to RRC setup. Re-establishing DRBs after the UE
+   * released one PDU session (e.g. its IMS session) asserts in encode_cellgroup_config()
+   * ("Could not encode CellGroup") and takes the whole gNB down. */
+  LOG_W(NR_RRC, "UE %d: re-establishment disabled, falling back to RRC setup\n", UE->rrc_ue_id);
+  ngap_cause = NGAP_CAUSE_RADIO_NETWORK_RELEASE_DUE_TO_NGRAN_GENERATED_REASON;
+  goto fallback_rrc_setup;
+
   if (!UE->as_security_active) {
     /* no active security context, need to restart entire connection */
     LOG_E(NR_RRC, "UE requested Reestablishment without activated AS security\n");
diff --git a/openair2/RRC/NR/rrc_gNB_NGAP.c b/openair2/RRC/NR/rrc_gNB_NGAP.c
index 76a96aa..3b7db4c 100644
--- a/openair2/RRC/NR/rrc_gNB_NGAP.c
+++ b/openair2/RRC/NR/rrc_gNB_NGAP.c
@@ -427,9 +427,11 @@ bool trigger_bearer_setup(gNB_RRC_INST *rrc, gNB_RRC_UE_t *UE, int n, pdusession
         LOG_E(NR_RRC, "UE %d: failed to add DRB for PDU session ID %d\n", UE->rrc_ue_id, session->pdusession_id);
         return false;
       }
-      DevAssert(seq_arr_size(&pduSession->param.qos) == 1);
-      nr_rrc_qos_t *qos = (nr_rrc_qos_t *)seq_arr_at(&pduSession->param.qos, 0);
-      qos->drb_id = rrc_drb->drb_id; // map DRB to QFI
+      DevAssert(seq_arr_size(&pduSession->param.qos) > 0);
+      // map all QoS flows of the PDU session to its single DRB
+      FOR_EACH_SEQ_ARR(nr_rrc_qos_t *, qos, &pduSession->param.qos) {
+        qos->drb_id = rrc_drb->drb_id;
+      }
       LOG_I(NR_RRC, "UE %d: added DRB %d for PDU session ID %d\n", UE->rrc_ue_id, rrc_drb->drb_id, rrc_drb->pdusession_id);
       pdu->DRBnGRanList[0] = fill_e1_drb_to_setup(rrc_drb, session, rrc->configuration.um_on_default_drb, UE->redcap_cap);
     }
@@ -933,34 +935,70 @@ void rrc_gNB_process_NGAP_PDUSESSION_SETUP_REQ(MessageDef *msg_p, instance_t ins
   }
 }
 
-/** @brief Update existing QoS Flow mapped in the UE context */
-static void nr_rrc_update_qos(seq_arr_t *list, const int nb_qos, const pdusession_level_qos_parameter_t *in_qos)
+/** @brief DRB carrying the QoS flows of PDU @param session (one DRB per PDU session), 0 if none */
+static int nr_rrc_get_pdusession_drb(gNB_RRC_UE_t *UE, const pdusession_t *session)
 {
-  DevAssert(nb_qos == 1);
-  DevAssert(nb_qos < MAX_QOS_FLOWS);
-  for (uint8_t i = 0; i < nb_qos; ++i) {
-    nr_rrc_qos_t *qos = find_qos(list, in_qos[i].qfi);
+  FOR_EACH_SEQ_ARR(nr_rrc_qos_t *, qos, &session->qos) {
+    if (qos->drb_id > 0)
+      return qos->drb_id;
+  }
+  FOR_EACH_SEQ_ARR(drb_t *, drb, &UE->drbs) {
+    if (drb->pdusession_id == session->pdusession_id)
+      return drb->drb_id;
+  }
+  return 0;
+}
+
+/** @brief Add, update and release the QoS flows of a PDU session as requested by a PDU Session Resource Modify.
+ *  New flows (e.g. 5QI 1/2 for an IMS call) are mapped to the existing DRB of the PDU session.
+ *  The added/modified QFIs are remembered in @param session to be reported in the Modify Response. */
+static void nr_rrc_update_qos(gNB_RRC_UE_t *UE, rrc_pdu_session_param_t *session, const pdusession_transfer_t *in)
+{
+  seq_arr_t *list = &session->param.qos;
+  DevAssert(in->nb_qos <= MAX_QOS_FLOWS);
+  session->nb_qos_mod = 0;
+  for (uint8_t i = 0; i < in->nb_qos; ++i) {
+    nr_rrc_qos_t *qos = find_qos(list, in->qos[i].qfi);
     if (qos) {
-      AssertFatal(qos->qos.qfi == in_qos[i].qfi, "QoS Flow to modify must match existing one");
-      LOG_I(NR_RRC, "Updating QoS for QFI=%d\n", in_qos[i].qfi);
-      qos->qos = in_qos[i];
+      LOG_I(NR_RRC, "Updating QoS for QFI=%d (5QI %lu)\n", in->qos[i].qfi, in->qos[i].fiveQI);
+      qos->qos = in->qos[i];
     } else {
-      LOG_E(NR_RRC, "Failed to update QoS for QFI=%d: QoS flow not found\n", in_qos[i].qfi);
+      const int drb_id = nr_rrc_get_pdusession_drb(UE, &session->param);
+      qos = add_qos(list, &in->qos[i]);
+      if (!qos) {
+        LOG_E(NR_RRC, "Failed to add QoS flow QFI=%d to PDU session %d\n", in->qos[i].qfi, session->param.pdusession_id);
+        continue;
+      }
+      qos->drb_id = drb_id;
+      LOG_I(NR_RRC,
+            "Added QoS flow QFI=%d (5QI %lu) to PDU session %d, mapped to DRB %d\n",
+            in->qos[i].qfi,
+            in->qos[i].fiveQI,
+            session->param.pdusession_id,
+            drb_id);
+    }
+    session->qos_mod[session->nb_qos_mod++] = in->qos[i].qfi;
+  }
+  for (uint8_t i = 0; i < in->nb_qos_release; ++i) {
+    nr_rrc_qos_t *qos = find_qos(list, in->qos_release[i]);
+    if (!qos) {
+      LOG_W(NR_RRC, "QoS flow QFI=%d to release not found in PDU session %d\n", in->qos_release[i], session->param.pdusession_id);
+      continue;
     }
+    LOG_I(NR_RRC, "Releasing QoS flow QFI=%d of PDU session %d\n", in->qos_release[i], session->param.pdusession_id);
+    seq_arr_erase(list, qos);
   }
 }
 
-/** @brief Update stored pdusession_t in list from NGAP PDU Session Resource item */
-static void nr_rrc_update_pdusession(pdusession_t *dst, const pdusession_resource_item_t *src)
+/** @brief Update stored PDU session from NGAP PDU Session Resource Modify item.
+ *  The Modify Request Transfer carries no session type, N3 tunnel or S-NSSAI: keep the stored ones. */
+static void nr_rrc_update_pdusession(gNB_RRC_UE_t *UE, rrc_pdu_session_param_t *session, const pdusession_resource_item_t *src)
 {
-  dst->pdusession_id = src->pdusession_id;
+  pdusession_t *dst = &session->param;
+  free_byte_array(dst->nas_pdu);
   dst->nas_pdu = src->nas_pdu;
-  dst->pdu_session_type = src->pdusessionTransfer.pdu_session_type;
-  dst->n3_incoming = src->pdusessionTransfer.n3_incoming;
-  dst->nssai = src->nssai;
   DevAssert(dst->qos.data); // QoS list has to be initialized at this stage
-  // Update QoS flow
-  nr_rrc_update_qos(&dst->qos, src->pdusessionTransfer.nb_qos, src->pdusessionTransfer.qos);
+  nr_rrc_update_qos(UE, session, &src->pdusessionTransfer);
 }
 
 //------------------------------------------------------------------------------
@@ -1026,7 +1064,7 @@ int rrc_gNB_process_NGAP_PDUSESSION_MODIFY_REQ(const ngap_pdusession_modify_req_
       all_failed = false;
       session->status = PDU_SESSION_STATUS_NEW;
       session->cause.type = NGAP_CAUSE_NOTHING;
-      nr_rrc_update_pdusession(&session->param, sessMod);
+      nr_rrc_update_pdusession(UE, session, sessMod);
     }
   }
 
@@ -1081,12 +1119,13 @@ int rrc_gNB_send_NGAP_PDUSESSION_MODIFY_RESP(gNB_RRC_INST *rrc, gNB_RRC_UE_t *UE
       DevAssert(resp->nb_of_pdusessions <= NGAP_MAX_PDU_SESSION);
       pdusession_modify_t *p = &resp->pdusessions[resp->nb_of_pdusessions++];
       p->pdusession_id = session->param.pdusession_id;
-      FOR_EACH_SEQ_ARR(nr_rrc_qos_t *, qos_session, &session->param.qos) {
+      // report only the QoS flows added/modified by this request: the SMF forwards downlink for each
+      // listed QFI, and treats a response without QoS Flow Add or Modify Response List as a release
+      for (int q = 0; q < session->nb_qos_mod; q++) {
         DevAssert(p->nb_of_qos_flow < MAX_QOS_FLOWS);
-        qos_flow_addmod_response_item_t *q = &p->qos[p->nb_of_qos_flow++];
-        q->qfi = qos_session->qos.qfi;
+        p->qos[p->nb_of_qos_flow++].qfi = session->qos_mod[q];
       }
-      p->pdusession_id = session->param.pdusession_id;
+      session->nb_qos_mod = 0;
     } else if ((session->status == PDU_SESSION_STATUS_NEW) || (session->status == PDU_SESSION_STATUS_ESTABLISHED)) {
       LOG_D(NR_RRC, "PDU SESSION is NEW or already ESTABLISHED\n");
     } else if (session->status == PDU_SESSION_STATUS_FAILED) {
diff --git a/openair2/RRC/NR/rrc_gNB_radio_bearers.c b/openair2/RRC/NR/rrc_gNB_radio_bearers.c
index c636e9e..6cd00dd 100644
--- a/openair2/RRC/NR/rrc_gNB_radio_bearers.c
+++ b/openair2/RRC/NR/rrc_gNB_radio_bearers.c
@@ -73,9 +73,7 @@ nr_rrc_qos_t *add_qos(seq_arr_t *qos, const pdusession_level_qos_parameter_t *in
   DevAssert(added);
   LOG_I(NR_RRC, "Added QoS flow with qfi=%d, total number of QoS flows = %ld\n", in->qfi, seq_arr_size(qos));
 
-  // Only one QoS flow is supported
-  AssertFatal(seq_arr_size(qos) == 1, "only 1 Qos flow supported\n");
-
+  // Multiple QoS flows of a PDU session (e.g. IMS signalling + voice) are multiplexed on its single DRB
   return added;
 }
 
diff --git a/openair2/SDAP/nr_sdap/nr_sdap_entity.c b/openair2/SDAP/nr_sdap/nr_sdap_entity.c
index 266fff1..d2dd2e5 100644
--- a/openair2/SDAP/nr_sdap/nr_sdap_entity.c
+++ b/openair2/SDAP/nr_sdap/nr_sdap_entity.c
@@ -78,6 +78,21 @@ void nr_pdcp_submit_sdap_ctrl_pdu(ue_id_t ue_id, int sdap_ctrl_pdu_drb, nr_sdap_
   return;
 }
 
+/** @brief SDAP header role (SDAP_UL/DL_TX/RX bits) of @param qfi carried on DRB @param drb_id.
+ *  The presence of the SDAP header is configured per DRB (TS 38.331 SDAP-Config), not per QoS flow:
+ *  a QoS flow that has no mapping rule in this entity (e.g. a 5QI 1 voice flow added by a PDU Session
+ *  Resource Modify and carried on the default DRB) uses the role of the QoS flows mapped to that DRB. */
+static int nr_sdap_get_role(const nr_sdap_entity_t *entity, uint8_t qfi, int drb_id)
+{
+  if (entity->qfi2drb_table[qfi].drb_id == drb_id && entity->qfi2drb_table[qfi].entity_role)
+    return entity->qfi2drb_table[qfi].entity_role;
+  for (int q = 0; q < SDAP_MAX_QFI; q++) {
+    if (entity->qfi2drb_table[q].drb_id == drb_id && entity->qfi2drb_table[q].entity_role)
+      return entity->qfi2drb_table[q].entity_role;
+  }
+  return 0;
+}
+
 static bool nr_sdap_tx_entity(nr_sdap_entity_t *entity,
                               protocol_ctxt_t *ctxt_p,
                               const srb_flag_t srb_flag,
@@ -105,8 +120,9 @@ static bool nr_sdap_tx_entity(nr_sdap_entity_t *entity,
   int drb_id = entity->qfi2drb_map(entity, qfi);
 
   if (drb_id != SDAP_MAP_RULE_EMPTY) {
-    sdap_ul_tx = entity->qfi2drb_table[qfi].entity_role & SDAP_UL_TX; // UE TX entity
-    sdap_dl_tx = entity->qfi2drb_table[qfi].entity_role & SDAP_DL_TX; // gNB TX entity
+    const int role = nr_sdap_get_role(entity, qfi, drb_id);
+    sdap_ul_tx = role & SDAP_UL_TX; // UE TX entity
+    sdap_dl_tx = role & SDAP_DL_TX; // gNB TX entity
     LOG_D(SDAP, "TX - QFI: %u is mapped to DRB ID: %d\n", qfi, entity->qfi2drb_table[qfi].drb_id);
   } else {
     LOG_E(SDAP, "QFI %u not mapped to any DRB - dropping SDU of size %d\n", qfi, sdu_buffer_size);
@@ -219,9 +235,10 @@ static void nr_sdap_rx_entity(nr_sdap_entity_t *entity,
       LOG_E(SDAP, "Invalid QFI %d received in SDAP header\n", qfi);
       return;
     }
-    // Fetch entity role from the qfi2drb_table
-    sdap_ul_rx = entity->qfi2drb_table[qfi].entity_role & SDAP_UL_RX; // gNB RX entity
-    sdap_dl_rx = entity->qfi2drb_table[qfi].entity_role & SDAP_DL_RX; // UE RX entity
+    // Fetch entity role of the DRB the PDU was received on (header presence is per DRB)
+    const int role = nr_sdap_get_role(entity, qfi, pdcp_entity);
+    sdap_ul_rx = role & SDAP_UL_RX; // gNB RX entity
+    sdap_dl_rx = role & SDAP_DL_RX; // UE RX entity
   }
 
 
diff --git a/openair3/NGAP/ngap_gNB_handlers.c b/openair3/NGAP/ngap_gNB_handlers.c
index ddd39b2..f0f1b3f 100644
--- a/openair3/NGAP/ngap_gNB_handlers.c
+++ b/openair3/NGAP/ngap_gNB_handlers.c
@@ -995,7 +995,10 @@ static int ngap_gNB_handle_pdusession_setup_request(sctp_assoc_t assoc_id, uint3
     // S-NSSAI
     msg->pdusession[i].nssai = decode_ngap_nssai(&item_p->s_NSSAI);
 
-    msg->pdusession[i].nas_pdu = create_byte_array(item_p->pDUSessionNAS_PDU->size, item_p->pDUSessionNAS_PDU->buf);
+    // PDU Session NAS-PDU is optional (TS 38.413 9.2.1.1), e.g. absent when the SMF re-activates the user plane
+    if (item_p->pDUSessionNAS_PDU) {
+      msg->pdusession[i].nas_pdu = create_byte_array(item_p->pDUSessionNAS_PDU->size, item_p->pDUSessionNAS_PDU->buf);
+    }
     bool ret = decodePDUSessionResourceSetup(&msg->pdusession[i].pdusessionTransfer, item_p->pDUSessionResourceSetupRequestTransfer);
     if (!ret) {
       NGAP_ERROR("Failed to decode pDUSessionResourceSetupRequestTransfer in NG Setup Request\n");
@@ -1172,6 +1175,7 @@ static bool decodePDUSessionResourceModify(pdusession_transfer_t *out, const OCT
         /* optional QosFlowAddOrModifyRequestList */
       case NGAP_ProtocolIE_ID_id_QosFlowAddOrModifyRequestList:
         out->nb_qos = pdusessionTransfer_ies->value.choice.QosFlowAddOrModifyRequestList.list.count;
+        DevAssert(out->nb_qos <= MAX_QOS_FLOWS);
         for (int i = 0; i < out->nb_qos; i++) {
           NGAP_QosFlowAddOrModifyRequestItem_t *item =
               pdusessionTransfer_ies->value.choice.QosFlowAddOrModifyRequestList.list.array[i];
@@ -1179,9 +1183,20 @@ static bool decodePDUSessionResourceModify(pdusession_transfer_t *out, const OCT
         }
         break;
 
+        /* optional QosFlowToReleaseList, e.g. when a voice/video flow ends */
+      case NGAP_ProtocolIE_ID_id_QosFlowToReleaseList:
+        out->nb_qos_release = pdusessionTransfer_ies->value.choice.QosFlowListWithCause.list.count;
+        DevAssert(out->nb_qos_release <= MAX_QOS_FLOWS);
+        for (int i = 0; i < out->nb_qos_release; i++) {
+          NGAP_QosFlowWithCauseItem_t *item = pdusessionTransfer_ies->value.choice.QosFlowListWithCause.list.array[i];
+          out->qos_release[i] = item->qosFlowIdentifier;
+        }
+        break;
+
       default:
-        LOG_E(NR_RRC, "Unhandled optional IE %ld\n", pdusessionTransfer_ies->id);
-        return false;
+        // other optional IEs (e.g. PDU Session AMBR) are not supported, but must not fail the whole request
+        LOG_W(NR_RRC, "Ignoring unsupported optional IE %ld in PDUSessionResourceModifyRequestTransfer\n", pdusessionTransfer_ies->id);
+        break;
     }
   }
   ASN_STRUCT_FREE(asn_DEF_NGAP_PDUSessionResourceModifyRequestTransfer, pdusessionTransfer);
@@ -1267,16 +1282,12 @@ static int ngap_gNB_handle_pdusession_modify_request(sctp_assoc_t assoc_id, uint
 
     msg->pdusession[i].pdusession_id = item_p->pDUSessionID;
 
-    // check for the NAS PDU
-    if (item_p->nAS_PDU != NULL && item_p->nAS_PDU->size > 0) {
+    // the NAS PDU is optional (TS 38.413 9.2.1.3), the transfer is always present
+    if (item_p->nAS_PDU != NULL && item_p->nAS_PDU->size > 0)
       msg->pdusession[i].nas_pdu = create_byte_array(item_p->nAS_PDU->size, item_p->nAS_PDU->buf);
-      if (!decodePDUSessionResourceModify(&msg->pdusession[i].pdusessionTransfer, item_p->pDUSessionResourceModifyRequestTransfer)) {
-        NGAP_ERROR("Failed to decode pDUSessionResourceModifyRequestTransfer\n");
-        return -1;
-      }
-    } else {
-      LOG_W(NGAP, "received pdu session modify with void content for UE %u, pdu session %lu\n", msg->gNB_ue_ngap_id, item_p->pDUSessionID);
-      continue;
+    if (!decodePDUSessionResourceModify(&msg->pdusession[i].pdusessionTransfer, item_p->pDUSessionResourceModifyRequestTransfer)) {
+      NGAP_ERROR("Failed to decode pDUSessionResourceModifyRequestTransfer\n");
+      return -1;
     }
   }
   itti_send_msg_to_task(TASK_RRC_GNB, ue_desc_p->gNB_instance->instance, message_p);
diff --git a/openair3/NGAP/ngap_gNB_pdu_session_management.c b/openair3/NGAP/ngap_gNB_pdu_session_management.c
index 7f4ec2d..f9c8ad8 100644
--- a/openair3/NGAP/ngap_gNB_pdu_session_management.c
+++ b/openair3/NGAP/ngap_gNB_pdu_session_management.c
@@ -210,13 +210,13 @@ int ngap_gNB_pdusession_modify_resp(instance_t instance, ngap_pdusession_modify_
   NGAP_PDUSessionResourceModifyResponse_t *out = &head->value.choice.PDUSessionResourceModifyResponse;
   /* mandatory */
   {
+    // asn1cSequenceAdd() already allocates and appends the IE: a second calloc+add left an empty IE
+    // in the list, which made the whole PDU Session Resource Modify Response fail to encode
     asn1cSequenceAdd(out->protocolIEs.list, NGAP_PDUSessionResourceModifyResponseIEs_t, ie);
-    ie = (NGAP_PDUSessionResourceModifyResponseIEs_t *)calloc(1, sizeof(NGAP_PDUSessionResourceModifyResponseIEs_t));
     ie->id = NGAP_ProtocolIE_ID_id_AMF_UE_NGAP_ID;
     ie->criticality = NGAP_Criticality_ignore;
     ie->value.present = NGAP_PDUSessionResourceModifyResponseIEs__value_PR_AMF_UE_NGAP_ID;
     asn_uint642INTEGER(&ie->value.choice.AMF_UE_NGAP_ID, pdusession_modify_resp_p->amf_ue_ngap_id);
-    asn1cSeqAdd(&out->protocolIEs.list, ie);
   }
   /* mandatory */
   {
@@ -239,11 +239,13 @@ int ngap_gNB_pdusession_modify_resp(instance_t instance, ngap_pdusession_modify_
       item->pDUSessionID = pdusession_modify_resp_p->pdusessions[i].pdusession_id;
 
       NGAP_PDUSessionResourceModifyResponseTransfer_t transfer = {0};
-      asn1cCalloc(transfer.qosFlowAddOrModifyResponseList, tmp);
-
-      for (int qos_flow_index = 0; qos_flow_index < pdusession_modify_resp_p->pdusessions[i].nb_of_qos_flow; qos_flow_index++) {
-        asn1cSequenceAdd(tmp->list, NGAP_QosFlowAddOrModifyResponseItem_t, qos);
-        qos->qosFlowIdentifier = pdusession_modify_resp_p->pdusessions[i].qos[qos_flow_index].qfi;
+      // the list has SIZE(1..maxnoofQosFlows): omit it when no QoS flow was added/modified (e.g. release only)
+      if (pdusession_modify_resp_p->pdusessions[i].nb_of_qos_flow > 0) {
+        asn1cCalloc(transfer.qosFlowAddOrModifyResponseList, tmp);
+        for (int qos_flow_index = 0; qos_flow_index < pdusession_modify_resp_p->pdusessions[i].nb_of_qos_flow; qos_flow_index++) {
+          asn1cSequenceAdd(tmp->list, NGAP_QosFlowAddOrModifyResponseItem_t, qos);
+          qos->qosFlowIdentifier = pdusession_modify_resp_p->pdusessions[i].qos[qos_flow_index].qfi;
+        }
       }
       asn_encode_to_new_buffer_result_t res = {0};
       res = asn_encode_to_new_buffer(NULL,
diff --git a/openair3/NGAP/ngap_msg_includes.h b/openair3/NGAP/ngap_msg_includes.h
index 911461e..2da290a 100644
--- a/openair3/NGAP/ngap_msg_includes.h
+++ b/openair3/NGAP/ngap_msg_includes.h
@@ -86,6 +86,7 @@
 #include "NGAP_Dynamic5QIDescriptor.h"
 #include "NGAP_PDUSessionResourceModifyRequestTransfer.h"
 #include "NGAP_QosFlowAddOrModifyRequestItem.h"
+#include "NGAP_QosFlowWithCauseItem.h"
 #include "NGAP_PDUSessionResourceItemHORqd.h"
 #include "NGAP_PDUSessionResourceInformationItem.h"
 #include "NGAP_QosFlowInformationItem.h"
```

### A.2.2 Copy the three added source files

Install the grant allocator, its interface and the one-shot controller. The tracked diff references the allocator and the separate FlexRIC diff builds the controller.

Presented in §§4.2–4.3 and 10.8. The source directory [snapshot/new-files](../ran/oai/snapshot/new-files/) mirrors the checkout paths. Check that all three destination paths are absent before copying, as the script in §A.10 does.

```bash
# on the RAN host or source-review workstation
cp -R "$KIT/ran/oai/snapshot/new-files/." "$OAI_DIR/"
```

The complete added-file diff follows. The header declares state and interfaces, the allocation source computes/charges slot budgets, and the xApp constructs ADD/DELETE requests. It sends these through E2. The scheduler decides the actual awards, and advancing measured counters are the later acceptance evidence.

- `openair2/E2AP/flexric/examples/xApp/c/slice/xapp_ul_slice_ctrl.c`

```diff
--- /dev/null
+++ b/openair2/E2AP/flexric/examples/xApp/c/slice/xapp_ul_slice_ctrl.c
@@ -0,0 +1,257 @@
+/*
+ * Uplink slice control xApp.
+ *
+ * FlexRIC's own xapp_slice_moni_ctrl hardcodes its slice configuration and
+ * fills only the downlink section, setting add_ul->len_slices = 0. This one
+ * takes the uplink allocation from the environment so an allocation vector can
+ * be driven from a shell, a script or a policy without recompiling between
+ * runs, which is what makes a sweep possible.
+ *
+ * Usage
+ *   UL_SLICES="1:12 2:20 3:8"      absolute resource blocks per slice
+ *   UL_SLICES="1:0.25 2:0.40"      fraction of the cell per slice
+ *   UL_SLICE_DELETE="1 2 3"        remove these slices instead
+ *   UL_SLICE_SST=1                 service type written into each label
+ *   UL_SLICE_MONITOR=1             also subscribe to slice indications
+ *
+ * A value containing a decimal point is sent as NVS reserved capacity, and an
+ * integer is sent as a static range whose width is the requested block count.
+ * The ranges are laid out contiguously so the request reads as a genuine
+ * partition in a packet capture, even though the gNB honours only the width.
+ *
+ * Slice indications are NOT subscribed to by default. The OAI agent still
+ * fills them from FlexRIC's random test data generator, so the numbers would
+ * be synthetic. Set UL_SLICE_MONITOR=1 if you want to see them anyway.
+ */
+
+#include "../../../../src/xApp/e42_xapp_api.h"
+#include "../../../../src/util/alg_ds/alg/defer.h"
+#include "../../../../src/util/time_now_us.h"
+#include "../../../../src/sm/slice_sm/slice_sm_id.h"
+
+#include <assert.h>
+#include <stdio.h>
+#include <stdlib.h>
+#include <string.h>
+#include <unistd.h>
+
+#define MAX_UL_SLICES 8
+
+typedef struct {
+  uint32_t id;
+  bool fractional;
+  uint32_t prb;   /* when absolute */
+  float pct;      /* when fractional */
+} req_slice_t;
+
+static int parse_slices(const char *spec, req_slice_t *out, int max)
+{
+  int n = 0;
+  char *dup = strdup(spec);
+  assert(dup != NULL);
+  for (char *tok = strtok(dup, " ,\t"); tok != NULL && n < max; tok = strtok(NULL, " ,\t")) {
+    char *colon = strchr(tok, ':');
+    if (colon == NULL) {
+      fprintf(stderr, "skipping '%s', expected <id>:<value>\n", tok);
+      continue;
+    }
+    *colon = '\0';
+    out[n].id = (uint32_t)strtoul(tok, NULL, 0);
+    const char *v = colon + 1;
+    if (strchr(v, '.') != NULL) {
+      out[n].fractional = true;
+      out[n].pct = strtof(v, NULL);
+    } else {
+      out[n].fractional = false;
+      out[n].prb = (uint32_t)strtoul(v, NULL, 0);
+    }
+    n++;
+  }
+  free(dup);
+  return n;
+}
+
+/* Match FlexRIC's own allocation convention exactly: len bytes, no terminator,
+   so that free_slice_ctrl_msg frees what it expects to free. */
+static void set_str(char **dst, uint32_t *len, const char *src)
+{
+  *len = (uint32_t)strlen(src);
+  *dst = malloc(*len);
+  assert(*dst != NULL && "memory exhausted");
+  memcpy(*dst, src, *len);
+}
+
+static void fill_ul_slices(slice_conf_t *add, const req_slice_t *req, int n, uint8_t sst,
+                           bool work_conserving)
+{
+  /* Downlink is left empty. This gNB implements uplink slicing only, and
+     sending a downlink section it would ignore would misrepresent the request. */
+  ul_dl_slice_conf_t *dl = &add->dl;
+  set_str(&dl->sched_name, &dl->len_sched_name, "PF");
+  dl->len_slices = 0;
+
+  ul_dl_slice_conf_t *ul = &add->ul;
+  /* The scheduler name carries the work-conserving choice to the gNB. */
+  set_str(&ul->sched_name, &ul->len_sched_name, work_conserving ? "PF_WC" : "PF");
+  ul->len_slices = (uint32_t)n;
+  ul->slices = calloc(ul->len_slices, sizeof(fr_slice_t));
+  assert(ul->slices != NULL && "memory exhausted");
+
+  uint32_t cursor = 0;
+  for (int i = 0; i < n; i++) {
+    fr_slice_t *s = &ul->slices[i];
+    s->id = req[i].id;
+
+    char label[32];
+    snprintf(label, sizeof(label), "sst=%u", sst);
+    set_str(&s->label, &s->len_label, label);
+    set_str(&s->sched, &s->len_sched, "PF");
+
+    if (req[i].fractional) {
+      s->params.type = SLICE_ALG_SM_V0_NVS;
+      s->params.u.nvs.conf = SLICE_SM_NVS_V0_CAPACITY;
+      s->params.u.nvs.u.capacity.u.pct_reserved = req[i].pct;
+      printf("  UL slice %u  sst %u  reserved capacity %.3f\n", s->id, sst, req[i].pct);
+    } else {
+      s->params.type = SLICE_ALG_SM_V0_STATIC;
+      s->params.u.sta.pos_low = cursor;
+      s->params.u.sta.pos_high = cursor + (req[i].prb > 0 ? req[i].prb - 1 : 0);
+      cursor += req[i].prb;
+      printf("  UL slice %u  sst %u  PRB [%u, %u]  width %u\n",
+             s->id, sst, s->params.u.sta.pos_low, s->params.u.sta.pos_high, req[i].prb);
+    }
+  }
+}
+
+static void fill_ul_delete(del_slice_conf_t *del, const char *spec)
+{
+  uint32_t ids[MAX_UL_SLICES];
+  uint32_t n = 0;
+  char *dup = strdup(spec);
+  assert(dup != NULL);
+  for (char *tok = strtok(dup, " ,\t"); tok != NULL && n < MAX_UL_SLICES; tok = strtok(NULL, " ,\t"))
+    ids[n++] = (uint32_t)strtoul(tok, NULL, 0);
+  free(dup);
+
+  del->len_dl = 0;
+  del->len_ul = n;
+  if (n > 0) {
+    del->ul = calloc(n, sizeof(uint32_t));
+    assert(del->ul != NULL);
+    for (uint32_t i = 0; i < n; i++) {
+      del->ul[i] = ids[i];
+      printf("  remove UL slice %u\n", ids[i]);
+    }
+  }
+}
+
+static void sm_cb_slice(sm_ag_if_rd_t const *rd)
+{
+  assert(rd != NULL);
+  assert(rd->type == INDICATION_MSG_AGENT_IF_ANS_V0);
+  assert(rd->ind.type == SLICE_STATS_V0);
+  printf("SLICE indication, latency %ld us. NOTE: the OAI agent still fills "
+         "these from a test data generator, so treat them as synthetic.\n",
+         time_now_us() - rd->ind.slice.msg.tstamp);
+}
+
+int main(int argc, char *argv[])
+{
+  const char *spec = getenv("UL_SLICES");
+  const char *del_spec = getenv("UL_SLICE_DELETE");
+  const char *sst_env = getenv("UL_SLICE_SST");
+  const bool monitor = getenv("UL_SLICE_MONITOR") != NULL;
+  const bool work_conserving = getenv("UL_SLICE_WC") != NULL;
+  const uint8_t sst = sst_env ? (uint8_t)strtoul(sst_env, NULL, 0) : 1;
+
+  if (spec == NULL && del_spec == NULL) {
+    fprintf(stderr,
+            "Nothing to do. Set one of:\n"
+            "  UL_SLICES=\"1:12 2:20\"      absolute resource blocks\n"
+            "  UL_SLICES=\"1:0.25 2:0.40\"  fraction of the cell\n"
+            "  UL_SLICE_DELETE=\"1 2\"      remove slices\n");
+    return 1;
+  }
+
+  fr_args_t args = init_fr_args(argc, argv);
+  init_xapp_api(&args);
+  sleep(1);
+
+  e2_node_arr_xapp_t nodes = e2_nodes_xapp_api();
+  defer({ free_e2_node_arr_xapp(&nodes); });
+  assert(nodes.len > 0 && "no E2 node connected");
+  printf("Connected E2 nodes = %d\n", nodes.len);
+
+  sm_ans_xapp_t *handle = NULL;
+  if (monitor) {
+    handle = calloc(nodes.len, sizeof(sm_ans_xapp_t));
+    assert(handle != NULL);
+  }
+
+  for (size_t i = 0; i < nodes.len; i++) {
+    bool has_slice_sm = false;
+    for (size_t j = 0; j < nodes.n[i].len_rf; j++)
+      if (nodes.n[i].rf[j].id == SM_SLICE_ID)
+        has_slice_sm = true;
+    if (!has_slice_sm) {
+      printf("node %zu does not declare RAN function %d, skipping\n", i, SM_SLICE_ID);
+      continue;
+    }
+
+    if (monitor) {
+      const char *inter_t = "5_ms";
+      handle[i] = report_sm_xapp_api(&nodes.n[i].id, SM_SLICE_ID, (void *)inter_t, sm_cb_slice);
+      assert(handle[i].success == true);
+      sleep(1);
+    }
+
+    if (spec != NULL) {
+      req_slice_t req[MAX_UL_SLICES];
+      int n = parse_slices(spec, req, MAX_UL_SLICES);
+      if (n == 0) {
+        fprintf(stderr, "no usable slice specifications in UL_SLICES\n");
+        break;
+      }
+      printf("sending SLICE CONTROL ADD to node %zu, work conserving %s\n",
+             i, work_conserving ? "ON" : "off");
+      slice_ctrl_req_data_t msg = {0};
+      msg.msg.type = SLICE_CTRL_SM_V0_ADD;
+      fill_ul_slices(&msg.msg.u.add_mod_slice, req, n, sst, work_conserving);
+      control_sm_xapp_api(&nodes.n[i].id, SM_SLICE_ID, &msg);
+      free_slice_ctrl_msg(&msg.msg);
+      sleep(1);
+    }
+
+    if (del_spec != NULL) {
+      printf("sending SLICE CONTROL DEL to node %zu\n", i);
+      slice_ctrl_req_data_t msg = {0};
+      msg.msg.type = SLICE_CTRL_SM_V0_DEL;
+      fill_ul_delete(&msg.msg.u.del_slice, del_spec);
+      control_sm_xapp_api(&nodes.n[i].id, SM_SLICE_ID, &msg);
+      /* free_slice_ctrl_msg is deliberately NOT called on the delete message.
+         It segfaults on a del_slice_conf_t carrying an uplink list and an empty
+         downlink one, which is the reverse of the shape FlexRIC's own example
+         builds and evidently the only shape its free path was tested against.
+         The message has already been sent and acknowledged by this point and
+         the process exits moments later, so the kernel reclaims the memory.
+         Crashing after a successful control action is far worse than leaking
+         a few bytes at exit. */
+      sleep(1);
+    }
+  }
+
+  if (monitor) {
+    sleep(5);
+    for (int i = 0; i < nodes.len; i++)
+      if (handle[i].success)
+        rm_report_sm_xapp_api(handle[i].u.handle);
+    free(handle);
+  }
+
+  sleep(1);
+  while (try_stop_xapp_api() == false)
+    usleep(1000);
+
+  printf("done. Check the gNB log for [SLICE] CONTROL ADD.\n");
+  return 0;
+}
```

- `openair2/LAYER2/NR_MAC_gNB/nr_ul_slicing.c`

```diff
--- /dev/null
+++ b/openair2/LAYER2/NR_MAC_gNB/nr_ul_slicing.c
@@ -0,0 +1,235 @@
+/*
+ * Slice-aware uplink resource allocation for the OAI NR MAC.
+ * See nr_ul_slicing.h for the design and for what is deliberately not done.
+ */
+
+#include "nr_ul_slicing.h"
+#include "nr_mac_gNB.h"
+#include "common/ran_context.h"
+#include "common/utils/LOG/log.h"
+
+#include <stdio.h>
+#include <stdlib.h>
+#include <string.h>
+#include <stdarg.h>
+
+extern RAN_CONTEXT_t RC;
+
+void nr_ul_slicing_init(nr_ul_slice_state_t *st)
+{
+  memset(st, 0, sizeof(*st));
+  st->enabled = false;
+  st->work_conserving = false;
+}
+
+/* ------------------------------------------------------------------ */
+/* Scheduler side                                                      */
+/* ------------------------------------------------------------------ */
+
+void nr_ul_slicing_begin_slot(nr_ul_slice_state_t *st, int n_rb_total)
+{
+  if (!st->enabled)
+    return;
+
+  st->total_prb = (n_rb_total > 0) ? (uint16_t)n_rb_total : 0;
+
+  /* A fractional policy is resolved against the cell every slot rather than
+     once at configuration time, so it stays correct if the bandwidth changes. */
+  for (int i = 0; i < st->num_slices; i++)
+    if (st->s[i].in_use && st->s[i].quota_pct > 0.0f)
+      st->s[i].quota_prb = (uint16_t)(st->s[i].quota_pct * (float)st->total_prb + 0.5f);
+
+  uint32_t claimed = 0;
+  for (int i = 0; i < st->num_slices; i++)
+    if (st->s[i].in_use)
+      claimed += st->s[i].quota_prb;
+
+  if (claimed > st->total_prb && claimed > 0) {
+    /* The RIC asked for more than the cell has. Rather than refuse the slot,
+       scale every quota by the same factor so the ordering the policy intended
+       is preserved, and count it so the condition is visible afterwards. */
+    st->scaled_slots++;
+    for (int i = 0; i < st->num_slices; i++) {
+      if (!st->s[i].in_use)
+        continue;
+      st->s[i].remaining_prb = (uint16_t)(((uint32_t)st->s[i].quota_prb * st->total_prb) / claimed);
+    }
+    st->residue_prb = 0;
+  } else {
+    for (int i = 0; i < st->num_slices; i++)
+      if (st->s[i].in_use)
+        st->s[i].remaining_prb = st->s[i].quota_prb;
+    st->residue_prb = (uint16_t)(st->total_prb - claimed);
+  }
+}
+
+int nr_ul_slicing_index_for_ue(const nr_ul_slice_state_t *st, const struct NR_UE_info *UE)
+{
+  if (!st->enabled || UE == NULL)
+    return NR_UL_SLICE_NO_MATCH;
+
+  const NR_UE_sched_ctrl_t *sched_ctrl = &((const NR_UE_info_t *)UE)->UE_sched_ctrl;
+  const seq_arr_t *lcs = &sched_ctrl->lc_config;
+  const size_t n = seq_arr_size((seq_arr_t *)lcs);
+
+  for (size_t j = 0; j < n; j++) {
+    const nr_lc_config_t *lc = (const nr_lc_config_t *)seq_arr_at((seq_arr_t *)lcs, j);
+    if (lc == NULL || lc->lcid < 4) /* signalling bearers carry no slice */
+      continue;
+    for (int i = 0; i < st->num_slices; i++) {
+      if (!st->s[i].in_use)
+        continue;
+      if (st->s[i].sst == lc->nssai.sst && st->s[i].sd == lc->nssai.sd)
+        return i;
+    }
+  }
+  return NR_UL_SLICE_NO_MATCH;
+}
+
+uint16_t nr_ul_slicing_cap(nr_ul_slice_state_t *st, int idx, uint16_t max_rbSize)
+{
+  if (!st->enabled)
+    return max_rbSize;
+
+  uint16_t budget;
+  if (idx == NR_UL_SLICE_NO_MATCH) {
+    /* Traffic on no configured slice uses only what no slice claimed. */
+    budget = st->residue_prb;
+  } else {
+    budget = st->s[idx].remaining_prb;
+    if (st->work_conserving)
+      budget = (uint16_t)(budget + st->residue_prb);
+  }
+  return (budget < max_rbSize) ? budget : max_rbSize;
+}
+
+void nr_ul_slicing_charge(nr_ul_slice_state_t *st, int idx, uint16_t rbSize)
+{
+  if (!st->enabled || rbSize == 0)
+    return;
+
+  if (idx == NR_UL_SLICE_NO_MATCH) {
+    st->residue_prb = (rbSize >= st->residue_prb) ? 0 : (uint16_t)(st->residue_prb - rbSize);
+    return;
+  }
+
+  nr_ul_slice_t *sl = &st->s[idx];
+  sl->granted_prb += rbSize;
+
+  /* Spend the slice's own quota first, then the residue when work conserving.
+     Charging in that order keeps the residue available to whoever needs it
+     rather than letting the first slice scheduled absorb it. */
+  if (rbSize <= sl->remaining_prb) {
+    sl->remaining_prb = (uint16_t)(sl->remaining_prb - rbSize);
+    return;
+  }
+  const uint16_t over = (uint16_t)(rbSize - sl->remaining_prb);
+  sl->remaining_prb = 0;
+  st->residue_prb = (over >= st->residue_prb) ? 0 : (uint16_t)(st->residue_prb - over);
+}
+
+/* ------------------------------------------------------------------ */
+/* Control side                                                        */
+/* ------------------------------------------------------------------ */
+
+static char *diag_printf(const char *fmt, ...)
+{
+  char buf[256];
+  va_list ap;
+  va_start(ap, fmt);
+  vsnprintf(buf, sizeof(buf), fmt, ap);
+  va_end(ap);
+  return strdup(buf);
+}
+
+bool nr_ul_slicing_set_quotas(uint32_t module_id,
+                              const uint32_t *ids,
+                              const uint8_t *ssts,
+                              const uint16_t *quotas,
+                              const float *pcts,
+                              bool work_conserving,
+                              uint8_t n,
+                              char **diag)
+{
+  if (n > NR_MAX_UL_SLICES) {
+    if (diag)
+      *diag = diag_printf("%u slices requested, this build supports %d", n, NR_MAX_UL_SLICES);
+    return false;
+  }
+  gNB_MAC_INST *mac = RC.nrmac[module_id];
+  if (mac == NULL) {
+    if (diag)
+      *diag = diag_printf("no MAC instance %u", module_id);
+    return false;
+  }
+
+  NR_SCHED_LOCK(&mac->sched_lock);
+  nr_ul_slice_state_t *st = &mac->ul_slice;
+  for (uint8_t i = 0; i < n; i++) {
+    st->s[i].id = ids[i];
+    st->s[i].sst = ssts[i];
+    st->s[i].sd = ids[i]; /* see the identity note in the header */
+    st->s[i].quota_prb = quotas ? quotas[i] : 0;
+    st->s[i].quota_pct = pcts ? pcts[i] : 0.0f;
+    st->s[i].in_use = true;
+  }
+  for (uint8_t i = n; i < NR_MAX_UL_SLICES; i++)
+    st->s[i].in_use = false;
+  st->num_slices = n;
+  st->enabled = (n > 0);
+  st->work_conserving = work_conserving;
+  st->ctrl_applied++;
+  NR_SCHED_UNLOCK(&mac->sched_lock);
+
+  LOG_I(NR_MAC, "[SLICE] uplink quotas applied, %u slice(s), work conserving %s\n",
+        n, st->work_conserving ? "on" : "off");
+  return true;
+}
+
+bool nr_ul_slicing_delete(uint32_t module_id, const uint32_t *ids, uint32_t n, char **diag)
+{
+  gNB_MAC_INST *mac = RC.nrmac[module_id];
+  if (mac == NULL) {
+    if (diag)
+      *diag = diag_printf("no MAC instance %u", module_id);
+    return false;
+  }
+
+  NR_SCHED_LOCK(&mac->sched_lock);
+  nr_ul_slice_state_t *st = &mac->ul_slice;
+  uint32_t removed = 0;
+  for (uint32_t k = 0; k < n; k++)
+    for (int i = 0; i < st->num_slices; i++)
+      if (st->s[i].in_use && st->s[i].id == ids[k]) {
+        st->s[i].in_use = false;
+        removed++;
+      }
+  bool any = false;
+  for (int i = 0; i < st->num_slices; i++)
+    any |= st->s[i].in_use;
+  st->enabled = any;
+  NR_SCHED_UNLOCK(&mac->sched_lock);
+
+  LOG_I(NR_MAC, "[SLICE] %u uplink slice(s) removed, slicing now %s\n",
+        removed, any ? "active" : "inactive");
+  return true;
+}
+
+void nr_ul_slicing_dump(const nr_ul_slice_state_t *st, char *buf, int len)
+{
+  int o = 0;
+  o += snprintf(buf + o, len - o, "UL slicing %s, work conserving %s, cell %u PRB\n",
+                st->enabled ? "on" : "off", st->work_conserving ? "on" : "off", st->total_prb);
+  for (int i = 0; i < st->num_slices && o < len; i++) {
+    if (!st->s[i].in_use)
+      continue;
+    o += snprintf(buf + o, len - o,
+                  "  slice %u (sst %u sd %u): quota %u, left %u, granted %llu, denied %llu\n",
+                  st->s[i].id, st->s[i].sst, st->s[i].sd, st->s[i].quota_prb,
+                  st->s[i].remaining_prb, (unsigned long long)st->s[i].granted_prb,
+                  (unsigned long long)st->s[i].denied_grants);
+  }
+  if (o < len)
+    snprintf(buf + o, len - o, "  residue %u, oversubscribed slots %llu\n",
+             st->residue_prb, (unsigned long long)st->scaled_slots);
+}
```

- `openair2/LAYER2/NR_MAC_gNB/nr_ul_slicing.h`

```diff
--- /dev/null
+++ b/openair2/LAYER2/NR_MAC_gNB/nr_ul_slicing.h
@@ -0,0 +1,108 @@
+/*
+ * Slice-aware uplink resource allocation for the OAI NR MAC.
+ *
+ * OpenAirInterface's 5G scheduler has no notion of slices. The only slicing
+ * implementation in the tree is under the LTE MAC, and neither
+ * nr_schedule_ulsch nor nr_schedule_dlsch consults it. This module adds a
+ * per-slice uplink physical resource block quota that the near-real-time RIC
+ * can set over E2 using the SLICE service model, and that pf_ul honours when
+ * it allocates uplink grants.
+ *
+ * Design notes that matter when reading pf_ul alongside this:
+ *
+ *  - The quota binds the allocation rather than trimming it afterwards. It is
+ *    applied to max_rbSize before the available_rb search runs, so the
+ *    allocator never sizes a grant it then has to give back.
+ *
+ *  - Uplink HARQ retransmissions are deliberately exempt. They are allocated
+ *    in the first loop of pf_ul, before any new transmission is considered,
+ *    and refusing one wastes the grant that was already spent on the initial
+ *    transmission. A retransmission therefore spends resource blocks that no
+ *    slice is charged for. This is stated rather than hidden because it puts
+ *    a floor on how exactly a quota can be honoured under load.
+ *
+ *  - With slicing disabled, which is the default, every entry point here is a
+ *    no-op and the scheduler behaves bit for bit as it did before.
+ *
+ * Slice identity. The SLICE service model carries a numeric slice id and an
+ * optional label, but no S-NSSAI field. This implementation maps a slice id
+ * directly onto the slice differentiator of the S-NSSAI, and takes the slice
+ * service type from the label when the label is of the form "sst=N", falling
+ * back to 1. A UE's S-NSSAI is read from its first data radio bearer, which
+ * the MAC already holds in nr_lc_config_t.
+ */
+
+#ifndef NR_UL_SLICING_H
+#define NR_UL_SLICING_H
+
+#include <stdbool.h>
+#include <stdint.h>
+
+#define NR_MAX_UL_SLICES 8
+#define NR_UL_SLICE_NO_MATCH (-1)
+
+typedef struct {
+  uint32_t id;            /* slice id as the RIC knows it */
+  bool in_use;
+  uint8_t sst;            /* slice service type this slice serves */
+  uint32_t sd;            /* slice differentiator, normally equal to id */
+  uint16_t quota_prb;     /* resource blocks per uplink slot, as configured */
+  float quota_pct;        /* if above zero, quota_prb is re-derived from this
+                             every slot, so a fractional policy survives a
+                             change of cell bandwidth without being restated */
+  uint16_t remaining_prb; /* working counter, reset every call to pf_ul */
+  uint64_t granted_prb;   /* cumulative, for the report path and for logs */
+  uint64_t denied_grants; /* times a UE was skipped because the quota was spent */
+} nr_ul_slice_t;
+
+typedef struct {
+  /* False until the RIC configures at least one slice. While false this module
+     changes nothing, which keeps the patch inert on an unconfigured gNB. */
+  bool enabled;
+
+  /* When false a slice may never exceed its quota even if the cell is idle,
+     which is the non-work-conserving arm. When true a slice that has spent its
+     quota may draw from resource blocks no slice claimed. Traffic belonging to
+     no configured slice always draws from that residue. */
+  bool work_conserving;
+
+  uint8_t num_slices;
+  nr_ul_slice_t s[NR_MAX_UL_SLICES];
+
+  uint16_t residue_prb;   /* unclaimed blocks this slot */
+  uint16_t total_prb;     /* what begin_slot was told the cell has */
+
+  uint64_t ctrl_applied;  /* control messages accepted */
+  uint64_t ctrl_rejected; /* control messages refused, see the diagnostic */
+  uint64_t scaled_slots;  /* slots where the quotas oversubscribed the cell */
+} nr_ul_slice_state_t;
+
+struct NR_UE_info;
+
+/* Lifecycle. Called once from the MAC initialisation. */
+void nr_ul_slicing_init(nr_ul_slice_state_t *st);
+
+/* Scheduler side. All three are called with sched_lock already held, which
+   pf_ul and nr_schedule_ulsch both guarantee. */
+void nr_ul_slicing_begin_slot(nr_ul_slice_state_t *st, int n_rb_total);
+int nr_ul_slicing_index_for_ue(const nr_ul_slice_state_t *st, const struct NR_UE_info *UE);
+uint16_t nr_ul_slicing_cap(nr_ul_slice_state_t *st, int idx, uint16_t max_rbSize);
+void nr_ul_slicing_charge(nr_ul_slice_state_t *st, int idx, uint16_t rbSize);
+
+/* Control side, called from the E2 agent's slice handler. Takes sched_lock
+   itself, so it must not be called from inside the scheduler. Returns false and
+   sets *diag to a malloc'd human-readable reason on refusal. */
+bool nr_ul_slicing_set_quotas(uint32_t module_id,
+                              const uint32_t *ids,
+                              const uint8_t *ssts,
+                              const uint16_t *quotas, /* absolute PRB, or 0 */
+                              const float *pcts,      /* fraction of the cell, or 0 */
+                              bool work_conserving,   /* may a spent slice use unclaimed blocks */
+                              uint8_t n,
+                              char **diag);
+bool nr_ul_slicing_delete(uint32_t module_id, const uint32_t *ids, uint32_t n, char **diag);
+
+/* For logs and for the indication path once it is written. */
+void nr_ul_slicing_dump(const nr_ul_slice_state_t *st, char *buf, int len);
+
+#endif /* NR_UL_SLICING_H */
```

### A.2.3 `flexric-submodule.diff`

Encode the slice filter for the KPM monitor and register the one-shot uplink controller target. These changes let the monitor distinguish slices and the builder link the controller.

Kit source [`flexric-submodule.diff`](../ran/oai/snapshot/flexric-submodule.diff). Presented in §§4.2, 10.3 and 10.8.

Apply at the matching stage. Run the corresponding check first, as in §A.10.

```bash
# on the RAN host or source-review workstation
git -C "$OAI_DIR/openair2/E2AP/flexric" apply "$KIT/ran/oai/snapshot/flexric-submodule.diff"
```

In `filter_predicate()` replace the one-octet type with a four-octet filter. The first octet holds the slice type and the three that follow hold the differentiator in network order. The CMake target compiles the new source and the accompanying time/defer helpers and links the E42 application library, threads, SCTP and the dynamic loader.

Files and old-source anchors in diff order. Named anchors use the Git hunk context. The full surrounding lines follow.

- `examples/xApp/c/monitor/xapp_kpm_moni.c`
  - Old line 272, `test_info_lst_t filter_predicate(test_cond_type_e type, test_cond_e cond, int va`.
- `examples/xApp/c/slice/CMakeLists.txt`
  - Old line 12, `add_executable(xapp_slice_moni_ctrl`.

```diff
diff --git a/examples/xApp/c/monitor/xapp_kpm_moni.c b/examples/xApp/c/monitor/xapp_kpm_moni.c
index 5cbb5c3c..385f9f92 100644
--- a/examples/xApp/c/monitor/xapp_kpm_moni.c
+++ b/examples/xApp/c/monitor/xapp_kpm_moni.c
@@ -272,11 +272,27 @@ test_info_lst_t filter_predicate(test_cond_type_e type, test_cond_e cond, int va
 
   dst.test_cond_value->octet_string_value = calloc(1, sizeof(byte_array_t));
   assert(dst.test_cond_value->octet_string_value != NULL && "Memory exhausted");
-  const size_t len_nssai = 1;
+  // O-RAN E2SM-KPM carries the S-NSSAI test condition as an OCTET STRING.
+  // A length of 1 carries the SST alone, which the OAI agent reads as
+  // "SD absent" and then matches only against UEs whose SD is 0xffffff.
+  // A length of 4 carries the SST followed by a three-byte SD, which is what
+  // a UE on an explicitly numbered slice requires.
+  // SST and SD are taken from the environment so that several slices can be
+  // monitored without rebuilding between runs.
+  const char* sst_env = getenv("KPM_SST");
+  const char* sd_env = getenv("KPM_SD");
+  const uint8_t sst = sst_env ? (uint8_t)strtoul(sst_env, NULL, 0) : (uint8_t)value;
+  const uint32_t sd = sd_env ? (uint32_t)strtoul(sd_env, NULL, 0) : 0x000001;
+  assert(sd <= 0xffffff && "SD is a 24 bit field");
+  printf("[xApp]: KPM subscription filtering on S-NSSAI (%u, 0x%06x)\n", sst, sd);
+  const size_t len_nssai = 4;
   dst.test_cond_value->octet_string_value->len = len_nssai;
   dst.test_cond_value->octet_string_value->buf = calloc(len_nssai, sizeof(uint8_t));
   assert(dst.test_cond_value->octet_string_value->buf != NULL && "Memory exhausted");
-  dst.test_cond_value->octet_string_value->buf[0] = value;
+  dst.test_cond_value->octet_string_value->buf[0] = sst;
+  dst.test_cond_value->octet_string_value->buf[1] = (uint8_t)((sd >> 16) & 0xff);
+  dst.test_cond_value->octet_string_value->buf[2] = (uint8_t)((sd >> 8) & 0xff);
+  dst.test_cond_value->octet_string_value->buf[3] = (uint8_t)(sd & 0xff);
 
   return dst;
 }
diff --git a/examples/xApp/c/slice/CMakeLists.txt b/examples/xApp/c/slice/CMakeLists.txt
index 47c4647f..347eed6f 100644
--- a/examples/xApp/c/slice/CMakeLists.txt
+++ b/examples/xApp/c/slice/CMakeLists.txt
@@ -12,3 +12,17 @@ add_executable(xapp_slice_moni_ctrl
  						-ldl
  						)
 
+
+add_executable(xapp_ul_slice_ctrl
+             xapp_ul_slice_ctrl.c
+                ../../../../src/util/alg_ds/alg/defer.c
+                ../../../../src/util/time_now_us.c
+                )
+
+target_link_libraries(xapp_ul_slice_ctrl
+                        PUBLIC
+                        e42_xapp
+                        -pthread
+                        -lsctp
+                        -ldl
+                        )
```

### A.2.4 `gnb-cell-broadcast-sib8.patch`

Build and schedule a local-file public warning as System Information Block 8 (SIB8). The UE change logs the received identifiers and supported text encodings.

Kit source [`gnb-cell-broadcast-sib8.patch`](../ran/oai/patches/gnb-cell-broadcast-sib8.patch). Presented in §§9.14–9.15.

Apply at the matching stage. Run the corresponding check first, as in §A.10.

```bash
# on the RAN host or source-review workstation
git -C "$OAI_DIR" apply "$KIT/ran/oai/patches/gnb-cell-broadcast-sib8.patch"
```

`pws_file` is a per-cell input at descriptor index 43. The new `nr_pws.c` parses bounded hexadecimal text, polls for replacement or withdrawal, takes the scheduler lock and rebuilds system information. The SIB1 scheduling entry follows the presence of other system blocks. The UE decoder calls `log_sib8()` from `nr_decode_SI()`; its rendering is limited to the encodings implemented there. This is local warning delivery. A core Cell Broadcast Centre is outside this change.

Files and old-source anchors in diff order. Named anchors use the Git hunk context. The full surrounding lines follow.

- `CMakeLists.txt`
  - Old line 1269, `set (MAC_NR_SRC`.
- `openair2/GNB_APP/MACRLC_nr_paramdef.h`
  - Old line 72.
  - Old line 93.
  - Old line 152.
  - Old line 198.
  - Old line 246.
- `openair2/GNB_APP/gnb_config.c`
  - Old line 1580, `void RCconfig_nr_macrlc(configmodule_interface_t *cfg)`.
- `openair2/LAYER2/NR_MAC_gNB/config.c`
  - Old line 917, `bool nr_mac_configure_other_sib(gNB_MAC_INST *nrmac, int num_cu_sib, const f1ap_`.
  - Old line 969, `bool nr_mac_configure_other_sib(gNB_MAC_INST *nrmac, int num_cu_sib, const f1ap_`.
- `openair2/LAYER2/NR_MAC_gNB/mac_proto.h`
  - Old line 60, `int get_ssbidx_from_beam(gNB_MAC_INST *mac, int beam_idx);`.
- `openair2/LAYER2/NR_MAC_gNB/nr_mac_gNB.h`
  - Old line 891, `typedef struct fsn {`.
  - Old line 988, `typedef struct gNB_MAC_INST_s {`.
- `openair2/LAYER2/NR_MAC_gNB/nr_pws.c`
  - Old line 0.
- `openair2/RRC/NR_UE/rrc_UE.c`
  - Old line 291, `static void nr_rrc_process_ntnconfig(NR_UE_RRC_INST_t *rrc, NR_UE_RRC_SI_INFO *S`.
  - Old line 337, `static void nr_decode_SI(NR_UE_RRC_SI_INFO *SI_info, NR_SystemInformation_t *si,`.

```diff
diff --git a/CMakeLists.txt b/CMakeLists.txt
index 32154dc..9f06f93 100644
--- a/CMakeLists.txt
+++ b/CMakeLists.txt
@@ -1269,6 +1269,7 @@ set (MAC_NR_SRC
   ${NR_GNB_MAC_DIR}/config.c
   ${NR_GNB_MAC_DIR}/gNB_scheduler.c
   ${NR_GNB_MAC_DIR}/gNB_scheduler_bch.c
+  ${NR_GNB_MAC_DIR}/nr_pws.c
   ${NR_GNB_MAC_DIR}/gNB_scheduler_dlsch.c
   ${NR_GNB_MAC_DIR}/gNB_scheduler_ulsch.c
   ${NR_GNB_MAC_DIR}/nr_ul_slicing.c
diff --git a/openair2/GNB_APP/MACRLC_nr_paramdef.h b/openair2/GNB_APP/MACRLC_nr_paramdef.h
index cb46836..c508a48 100644
--- a/openair2/GNB_APP/MACRLC_nr_paramdef.h
+++ b/openair2/GNB_APP/MACRLC_nr_paramdef.h
@@ -72,6 +72,7 @@
 #define CONFIG_STRING_MACRLC_DL_HARQ_ROUND_MAX             "dl_harq_round_max"
 #define CONFIG_STRING_MACRLC_UL_HARQ_ROUND_MAX             "ul_harq_round_max"
 #define CONFIG_STRING_MACRLC_MIN_GRANT_PRB                 "min_grant_prb"
+#define CONFIG_STRING_MACRLC_PWS_FILE                      "pws_file"
 #define CONFIG_STRING_MACRLC_IDENTITY_PM                   "identity_precoding_matrix"
 #define CONFIG_STRING_MACRLC_ANALOG_BEAMFORMING            "set_analog_beamforming"
 #define CONFIG_STRING_MACRLC_BEAM_DURATION                 "beam_duration"
@@ -93,6 +94,7 @@
 #define HLP_MACRLC_DL_HARQ_MAX "Maximum number of DL HARQ rounds"
 #define HLP_MACRLC_UL_HARQ_MAX "Maximum number of UL HARQ rounds"
 #define HLP_MACRLC_MIN_GRANT_PRB "Minimal Periodic ULSCH Grant PRBs"
+#define HLP_MACRLC_PWS_FILE "netLabs!UG: file with the public warning (CMAS) broadcast in SIB8, empty = off\n"
 #define HLP_MACRLC_IDENTITY_PM "Flag to use only identity matrix in DL precoding"
 #define HLP_MACRLC_AB "Flag to enable analog beamforming"
 #define HLP_MACRLC_BEAM_DURATION "number of consecutive slots for a given set of beams"
@@ -152,6 +154,7 @@
   {CONFIG_STRING_MACRLC_PUCCH_RSSI_THRESHOLD,        HLP_MACRLC_PUCCH_RSSI_THRESHOLD, \
                                                                                0, .iptr=NULL,   .defintval=0,               TYPE_INT,     0}, \
   {CONFIG_STRING_MACRLC_STATS_MAX_UE,                HLP_MACRLC_STATS_MAX_UE,  0, .iptr=NULL,   .defintval=8,               TYPE_INT,     0}, \
+  {CONFIG_STRING_MACRLC_PWS_FILE,                    HLP_MACRLC_PWS_FILE,      0, .strptr=NULL, .defstrval="",              TYPE_STRING,  0}, \
 }
 // clang-format off
 
@@ -198,6 +201,7 @@
 #define MACRLC_PUSCH_RSSI_THRES_IDX                            40
 #define MACRLC_PUCCH_RSSI_THRES_IDX                            41
 #define MACRLC_STATS_MAX_UE_IDX                                42
+#define MACRLC_PWS_FILE_IDX                                    43
 
 #define MACRLCPARAMS_CHECK { \
   { .s5 = { NULL } }, \
@@ -246,6 +250,7 @@
   { .s2 =  { config_check_intrange, {-1280, 0}} }, /* PUSCH RSSI threshold range */ \
   { .s2 =  { config_check_intrange, {-1280, 0}} }, /* PUCCH RSSI threshold range */ \
   { .s5 = { NULL } }, \
+  { .s5 = { NULL } }, \
 }
 
 /*---------------------------------------------------------------------------------------------------------------------------------------------------------*/
diff --git a/openair2/GNB_APP/gnb_config.c b/openair2/GNB_APP/gnb_config.c
index d3618bd..257f300 100644
--- a/openair2/GNB_APP/gnb_config.c
+++ b/openair2/GNB_APP/gnb_config.c
@@ -1580,6 +1580,11 @@ void RCconfig_nr_macrlc(configmodule_interface_t *cfg)
       else
         ul_bler_options->harq_round_max = *(MacRLC_ParamList.paramarray[j][MACRLC_UL_HARQ_ROUND_MAX_IDX].u8ptr);
       RC.nrmac[j]->min_grant_prb = *(MacRLC_ParamList.paramarray[j][MACRLC_MIN_GRANT_PRB_IDX].u16ptr);
+      char *pws_file = *(MacRLC_ParamList.paramarray[j][MACRLC_PWS_FILE_IDX].strptr);
+      if (pws_file && pws_file[0]) {
+        RC.nrmac[j]->pws_file = strdup(pws_file);
+        nr_pws_start(RC.nrmac[j]);
+      }
       RC.nrmac[j]->identity_pm = *(MacRLC_ParamList.paramarray[j][MACRLC_IDENTITY_PM_IDX].u8ptr);
       // PRB Blacklist
       uint16_t prbbl[MAX_BWP_SIZE] = {0};
diff --git a/openair2/LAYER2/NR_MAC_gNB/config.c b/openair2/LAYER2/NR_MAC_gNB/config.c
index bc402e7..1a54bfd 100644
--- a/openair2/LAYER2/NR_MAC_gNB/config.c
+++ b/openair2/LAYER2/NR_MAC_gNB/config.c
@@ -917,10 +917,21 @@ bool nr_mac_configure_other_sib(gNB_MAC_INST *nrmac, int num_cu_sib, const f1ap_
   int num_du_sib = 0;
   if (du_SIBs)
     num_du_sib = du_SIBs->size;
-  if (num_cu_sib + num_du_sib == 0)
-    return false; /* no updates */
+  int num_pws = nrmac->pws.active ? 1 : 0;   /* netLabs!UG: SIB8 from the public warning file */
+  NR_SIB1_t *sib1_ie = cc->sib1->message.choice.c1->choice.systemInformationBlockType1;
+  if (num_cu_sib + num_du_sib + num_pws == 0) {
+    if (!sib1_ie->si_SchedulingInfo)
+      return false; /* no updates */
+    /* the last other SIB (SIB8) went away: SIB1 without si-SchedulingInfo */
+    ASN_STRUCT_FREE(asn_DEF_NR_SI_SchedulingInfo, sib1_ie->si_SchedulingInfo);
+    sib1_ie->si_SchedulingInfo = NULL;
+    cc->sib1_bcch_length = encode_SIB_NR(cc->sib1, cc->sib1_bcch_pdu, sizeof(cc->sib1_bcch_pdu));
+    AssertFatal(cc->sib1_bcch_length > 0, "could not encode SIB1\n");
+    cc->other_sib_bcch_length[0] = cc->other_sib_bcch_length[1] = 0;
+    return true;
+  }
 
-  int config_sibs[num_cu_sib + num_du_sib];
+  int config_sibs[num_cu_sib + num_du_sib + num_pws];
   NR_SystemInformation_IEs_t *sysInfo = calloc(1, sizeof(*sysInfo)); //for SIB up to 14 included
   NR_SystemInformation_IEs_t *sysInfov17 = calloc(1, sizeof(*sysInfov17)); // for othersibs
   for (int i = 0; i < num_cu_sib; i++) {
@@ -969,7 +980,16 @@ bool nr_mac_configure_other_sib(gNB_MAC_INST *nrmac, int num_cu_sib, const f1ap_
     }
   }
 
-  update_SIB1_NR_SI(cc->sib1, num_cu_sib + num_du_sib, config_sibs);
+  if (num_pws) {
+    nr_pws_add_sib8(nrmac, sysInfo);
+    config_sibs[num_cu_sib + num_du_sib] = 8;
+  }
+  /* rebuilt on every call (also at runtime by the PWS thread): drop the previous scheduling info first */
+  if (sib1_ie->si_SchedulingInfo) {
+    ASN_STRUCT_FREE(asn_DEF_NR_SI_SchedulingInfo, sib1_ie->si_SchedulingInfo);
+    sib1_ie->si_SchedulingInfo = NULL;
+  }
+  update_SIB1_NR_SI(cc->sib1, num_cu_sib + num_du_sib + num_pws, config_sibs);
   cc->sib1_bcch_length = encode_SIB_NR(cc->sib1, cc->sib1_bcch_pdu, sizeof(cc->sib1_bcch_pdu));
   AssertFatal(cc->sib1_bcch_length > 0, "could not encode SIB1\n");
 
diff --git a/openair2/LAYER2/NR_MAC_gNB/mac_proto.h b/openair2/LAYER2/NR_MAC_gNB/mac_proto.h
index 5a59ed6..0b26bdb 100644
--- a/openair2/LAYER2/NR_MAC_gNB/mac_proto.h
+++ b/openair2/LAYER2/NR_MAC_gNB/mac_proto.h
@@ -60,6 +60,9 @@ int get_ssbidx_from_beam(gNB_MAC_INST *mac, int beam_idx);
 void nr_mac_config_scc(gNB_MAC_INST *nrmac, NR_ServingCellConfigCommon_t *scc, const nr_mac_config_t *mac_config);
 void nr_mac_configure_sib1(gNB_MAC_INST *nrmac, const plmn_id_t *plmn, uint64_t cellID, int tac);
 bool nr_mac_configure_other_sib(gNB_MAC_INST *nrmac, int num_cu_sib, const f1ap_sib_msg_t cu_sib[num_cu_sib]);
+/* netLabs!UG: public warning broadcast in SIB8 from a local file (nr_pws.c) */
+void nr_pws_start(gNB_MAC_INST *mac);
+void nr_pws_add_sib8(gNB_MAC_INST *mac, NR_SystemInformation_IEs_t *sysInfo);
 bool nr_mac_add_test_ue(gNB_MAC_INST *nrmac, uint32_t rnti, NR_CellGroupConfig_t *CellGroup);
 void nr_mac_prepare_ra_ue(gNB_MAC_INST *nrmac, NR_UE_info_t *UE);
 bool add_new_UE_RA(gNB_MAC_INST *nr_mac, NR_UE_info_t *UE);
diff --git a/openair2/LAYER2/NR_MAC_gNB/nr_mac_gNB.h b/openair2/LAYER2/NR_MAC_gNB/nr_mac_gNB.h
index 87ef19e..7f68a24 100644
--- a/openair2/LAYER2/NR_MAC_gNB/nr_mac_gNB.h
+++ b/openair2/LAYER2/NR_MAC_gNB/nr_mac_gNB.h
@@ -891,6 +891,16 @@ typedef struct fsn {
 } fsn_t;
 
 /*! \brief top level eNB MAC structure */
+/// netLabs!UG: current public warning broadcast in SIB8 (see nr_pws.c)
+typedef struct nr_pws_state {
+  bool active;
+  uint16_t message_identifier;
+  uint16_t serial_number;
+  uint8_t dcs;
+  uint8_t cb_data[1 + 3 * 83];
+  int cb_data_len;
+} nr_pws_state_t;
+
 typedef struct gNB_MAC_INST_s {
   /// Ethernet parameters for northbound midhaul interface
   eth_params_t                    eth_params_n;
@@ -988,6 +998,9 @@ typedef struct gNB_MAC_INST_s {
   NR_bler_options_t dl_bler;
   NR_bler_options_t ul_bler;
   uint16_t min_grant_prb;
+  /// netLabs!UG: public warning (CMAS) in SIB8, read from a local file (nr_pws.c)
+  char *pws_file;
+  nr_pws_state_t pws;
   bool identity_pm;
   int precoding_matrix_size[NR_MAX_NB_LAYERS];
   int beam_index_list[MAX_NUM_OF_SSB];
diff --git a/openair2/LAYER2/NR_MAC_gNB/nr_pws.c b/openair2/LAYER2/NR_MAC_gNB/nr_pws.c
new file mode 100644
index 0000000..6d1aacf
--- /dev/null
+++ b/openair2/LAYER2/NR_MAC_gNB/nr_pws.c
@@ -0,0 +1,173 @@
+/*
+ * netLabs!UG research build: public warning (CMAS/ETWS) broadcast in SIB8 for a monolithic gNB.
+ *
+ * Open5GS has no Cell Broadcast Centre, so the warning does not arrive as an NGAP Write-Replace Warning. Instead the
+ * site agent (netlabs-ug-5g ran/site/netlabs5g-pws.py) writes a small file and the MAC reads it (MACRLC pws_file).
+ * File format, one key=value per line (anything else is ignored):
+ *   enabled=1
+ *   message_identifier=4381          CMAS message identifier (TS 23.041 9.4.1.2.2), e.g. 4381 = CMAS Exercise
+ *   serial_number=53265              16 bits: geographical scope (2) | message code (10) | update number (4)
+ *   data_coding_scheme=01            CBS data coding scheme (TS 23.038 5), 1 octet hex
+ *   cb_data=<hex>                    Warning Message Contents = CB-Data: number of pages, then per page 82 octets of
+ *                                    message plus 1 length octet (TS 23.041 9.4.2.2.5), at most 3 pages here
+ * When the content changes, SIB8 is added to (or removed from) the SI message and SIB1 si-SchedulingInfo is rebuilt
+ * under the scheduler lock (nr_mac_configure_other_sib). A UE reads SIB8 when it selects the cell.
+ */
+
+#include <pthread.h>
+#include <stdio.h>
+#include <string.h>
+#include <sys/stat.h>
+#include <unistd.h>
+#include "BIT_STRING.h"
+#include "NR_SIB8.h"
+#include "NR_SystemInformation-IEs.h"
+#include "common/utils/LOG/log.h"
+#include "common/utils/assertions.h"
+#include "LAYER2/NR_MAC_gNB/mac_proto.h"
+#include "LAYER2/NR_MAC_gNB/nr_radio_config.h"
+
+#define PWS_POLL_S 5
+
+static int hexval(char c)
+{
+  if (c >= '0' && c <= '9')
+    return c - '0';
+  if (c >= 'a' && c <= 'f')
+    return c - 'a' + 10;
+  if (c >= 'A' && c <= 'F')
+    return c - 'A' + 10;
+  return -1;
+}
+
+static int unhex(const char *s, uint8_t *out, int max)
+{
+  int n = 0;
+  while (s[0] && s[1] && n < max) {
+    int h = hexval(s[0]), l = hexval(s[1]);
+    if (h < 0 || l < 0)
+      break;
+    out[n++] = (h << 4) | l;
+    s += 2;
+  }
+  return n;
+}
+
+/* parse the file into *p; returns false if it is missing or unusable (then the broadcast is off) */
+static bool pws_parse(const char *path, nr_pws_state_t *p)
+{
+  memset(p, 0, sizeof(*p));
+  FILE *f = fopen(path, "r");
+  if (!f)
+    return false;
+  char line[4096];
+  bool enabled = false;
+  while (fgets(line, sizeof(line), f)) {
+    line[strcspn(line, "\r\n")] = 0;
+    char *eq = strchr(line, '=');
+    if (!eq)
+      continue;
+    *eq = 0;
+    const char *k = line, *v = eq + 1;
+    if (!strcmp(k, "enabled"))
+      enabled = atoi(v) != 0;
+    else if (!strcmp(k, "message_identifier"))
+      p->message_identifier = (uint16_t)strtoul(v, NULL, 0);
+    else if (!strcmp(k, "serial_number"))
+      p->serial_number = (uint16_t)strtoul(v, NULL, 0);
+    else if (!strcmp(k, "data_coding_scheme"))
+      p->dcs = (uint8_t)strtoul(v, NULL, 16);
+    else if (!strcmp(k, "cb_data"))
+      p->cb_data_len = unhex(v, p->cb_data, sizeof(p->cb_data));
+  }
+  fclose(f);
+  /* CB-Data: 1 to 3 pages of 83 octets after the page count */
+  int pages = p->cb_data_len > 0 ? p->cb_data[0] : 0;
+  if (!enabled || pages < 1 || pages > 3 || p->cb_data_len != 1 + 83 * pages || p->message_identifier < 4352) {
+    if (enabled)
+      LOG_W(NR_MAC, "[PWS] %s: unusable content (id %u, %d pages, %d octets), broadcast off\n", path, p->message_identifier, pages,
+            p->cb_data_len);
+    memset(p, 0, sizeof(*p));
+    return false;
+  }
+  p->active = true;
+  return true;
+}
+
+/* SIB8 for the current warning, added to the SI message by nr_mac_configure_other_sib() */
+void nr_pws_add_sib8(gNB_MAC_INST *mac, NR_SystemInformation_IEs_t *sysInfo)
+{
+  const nr_pws_state_t *p = &mac->pws;
+  if (!p->active)
+    return;
+  NR_SIB8_t *sib8 = calloc_or_fail(1, sizeof(*sib8));
+  sib8->messageIdentifier.buf = calloc_or_fail(2, 1);
+  sib8->messageIdentifier.size = 2;
+  sib8->messageIdentifier.buf[0] = p->message_identifier >> 8;
+  sib8->messageIdentifier.buf[1] = p->message_identifier & 0xff;
+  sib8->serialNumber.buf = calloc_or_fail(2, 1);
+  sib8->serialNumber.size = 2;
+  sib8->serialNumber.buf[0] = p->serial_number >> 8;
+  sib8->serialNumber.buf[1] = p->serial_number & 0xff;
+  sib8->warningMessageSegmentType = NR_SIB8__warningMessageSegmentType_lastSegment;
+  sib8->warningMessageSegmentNumber = 0;
+  OCTET_STRING_fromBuf(&sib8->warningMessageSegment, (const char *)p->cb_data, p->cb_data_len);
+  sib8->dataCodingScheme = calloc_or_fail(1, sizeof(*sib8->dataCodingScheme));
+  OCTET_STRING_fromBuf(sib8->dataCodingScheme, (const char *)&p->dcs, 1);
+  struct NR_SystemInformation_IEs__sib_TypeAndInfo__Member *type = calloc_or_fail(1, sizeof(*type));
+  type->present = NR_SystemInformation_IEs__sib_TypeAndInfo__Member_PR_sib8;
+  type->choice.sib8 = sib8;
+  add_sib_to_systeminformation(sysInfo, type);
+}
+
+static void *pws_thread(void *arg)
+{
+  gNB_MAC_INST *mac = arg;
+  struct timespec last_mtime = {0};
+  off_t last_size = -1;
+  bool last_exists = false;
+  LOG_I(NR_MAC, "[PWS] watching %s for cell-broadcast content\n", mac->pws_file);
+  while (true) {
+    sleep(PWS_POLL_S);
+    if (!mac->f1_config.setup_resp)        /* SIB1/SI are only rebuilt once the cell is set up */
+      continue;
+    struct stat st;
+    bool exists = stat(mac->pws_file, &st) == 0;
+    if (exists == last_exists && (!exists || (st.st_mtim.tv_sec == last_mtime.tv_sec && st.st_mtim.tv_nsec == last_mtime.tv_nsec
+                                              && st.st_size == last_size)))
+      continue;
+    last_exists = exists;
+    if (exists) {
+      last_mtime = st.st_mtim;
+      last_size = st.st_size;
+    }
+    nr_pws_state_t next;
+    pws_parse(mac->pws_file, &next);
+    NR_SCHED_LOCK(&mac->sched_lock);
+    bool changed = memcmp(&next, &mac->pws, sizeof(next)) != 0;
+    if (changed) {
+      mac->pws = next;
+      const f1ap_setup_resp_t *r = mac->f1_config.setup_resp;
+      nr_mac_configure_other_sib(mac, r->cells_to_activate[0].num_SI, r->cells_to_activate[0].SI_msg);
+    }
+    NR_SCHED_UNLOCK(&mac->sched_lock);
+    if (changed) {
+      if (next.active)
+        LOG_I(NR_MAC, "[PWS] SIB8 on: message identifier %u, serial 0x%04x, DCS 0x%02x, %d page(s), SIB1 %d octets, SI %d octets\n",
+              next.message_identifier, next.serial_number, next.dcs, next.cb_data[0], mac->common_channels[0].sib1_bcch_length,
+              mac->common_channels[0].other_sib_bcch_length[0]);
+      else
+        LOG_I(NR_MAC, "[PWS] SIB8 off, SIB1 %d octets\n", mac->common_channels[0].sib1_bcch_length);
+    }
+  }
+  return NULL;
+}
+
+void nr_pws_start(gNB_MAC_INST *mac)
+{
+  if (!mac->pws_file || !mac->pws_file[0])
+    return;
+  pthread_t t;
+  AssertFatal(pthread_create(&t, NULL, pws_thread, mac) == 0, "cannot start the PWS thread\n");
+  pthread_detach(t);
+}
diff --git a/openair2/RRC/NR_UE/rrc_UE.c b/openair2/RRC/NR_UE/rrc_UE.c
index 65a8bf9..221f737 100644
--- a/openair2/RRC/NR_UE/rrc_UE.c
+++ b/openair2/RRC/NR_UE/rrc_UE.c
@@ -291,6 +291,42 @@ static void nr_rrc_process_ntnconfig(NR_UE_RRC_INST_t *rrc, NR_UE_RRC_SI_INFO *S
     nr_timer_start(&SI_info->SInfo_r17.sib19_timer);
 }
 
+/* netLabs!UG research build: print a received CMAS warning (SIB8), GSM 7-bit or UCS-2 CB-Data (TS 23.041 9.4.2.2.5) */
+static void log_sib8(const NR_SIB8_t *sib8)
+{
+  static const char *gsm7[128] = {"@","£","$","¥","è","é","ù","ì","ò","Ç","\n","Ø","ø","\r","Å","å","Δ","_","Φ","Γ","Λ","Ω","Π","Ψ","Σ","Θ","Ξ","","Æ","æ","ß","É",
+    " ","!","\"","#","¤","%","&","'","(",")","*","+",",","-",".","/","0","1","2","3","4","5","6","7","8","9",":",";","<","=",">","?",
+    "¡","A","B","C","D","E","F","G","H","I","J","K","L","M","N","O","P","Q","R","S","T","U","V","W","X","Y","Z","Ä","Ö","Ñ","Ü","§",
+    "¿","a","b","c","d","e","f","g","h","i","j","k","l","m","n","o","p","q","r","s","t","u","v","w","x","y","z","ä","ö","ñ","ü","à"};
+  const uint8_t *cb = sib8->warningMessageSegment.buf;
+  int len = sib8->warningMessageSegment.size;
+  int dcs = sib8->dataCodingScheme && sib8->dataCodingScheme->size ? sib8->dataCodingScheme->buf[0] : -1;
+  char text[1024] = {0};
+  int t = 0;
+  int pages = len > 0 ? cb[0] : 0;
+  for (int pg = 0; pg < pages && 1 + 83 * (pg + 1) <= len; pg++) {
+    const uint8_t *page = cb + 1 + 83 * pg;
+    int used = page[82];
+    if (dcs == 0x48) {                                  /* UCS-2: print only ASCII code points */
+      for (int i = 0; i + 1 < used && t < (int)sizeof(text) - 2; i += 2)
+        text[t++] = (page[i] == 0 && page[i + 1] >= 0x20 && page[i + 1] < 0x7f) ? page[i + 1] : '?';
+    } else {
+      int nsept = used * 8 / 7;
+      for (int k = 0; k < nsept && t < (int)sizeof(text) - 4; k++) {
+        int bit = 7 * k;
+        int two = page[bit / 8] | (bit / 8 + 1 < 82 ? page[bit / 8 + 1] << 8 : 0);
+        int s = (two >> (bit % 8)) & 0x7f;
+        if (s == 0x0d && k == nsept - 1)
+          continue;
+        t += snprintf(text + t, sizeof(text) - t, "%s", gsm7[s]);
+      }
+    }
+  }
+  int id = sib8->messageIdentifier.size == 2 ? (sib8->messageIdentifier.buf[0] << 8) | sib8->messageIdentifier.buf[1] : -1;
+  int sn = sib8->serialNumber.size == 2 ? (sib8->serialNumber.buf[0] << 8) | sib8->serialNumber.buf[1] : -1;
+  LOG_A(NR_RRC, "SIB8 public warning: message identifier %d, serial 0x%04x, DCS 0x%02x, %d page(s): \"%s\"\n", id, sn, dcs, pages, text);
+}
+
 static void nr_decode_SI(NR_UE_RRC_SI_INFO *SI_info, NR_SystemInformation_t *si, NR_UE_RRC_INST_t *rrc, int hfn, int frame)
 {
   // Dump contents
@@ -337,6 +373,7 @@ static void nr_decode_SI(NR_UE_RRC_SI_INFO *SI_info, NR_SystemInformation_t *si,
       case NR_SystemInformation_IEs__sib_TypeAndInfo__Member_PR_sib8:
         SI_info->sib8_validity = true;
         nr_timer_start(&SI_info->sib8_timer);
+        log_sib8(typeandinfo->choice.sib8);   /* netLabs!UG: show the received public warning */
         break;
       case NR_SystemInformation_IEs__sib_TypeAndInfo__Member_PR_sib9:
         SI_info->sib9_validity = true;
```

### A.2.5 `gnb-msg3-phr-loop.patch`

Skip a Power Headroom Report (PHR) in the third random-access message (Msg3) when there is no uplink HARQ process. This restores parser progress and prevents a repeated warning on the same control element.

Kit source [`gnb-msg3-phr-loop.patch`](../ran/oai/patches/gnb-msg3-phr-loop.patch). Presented in §12.9.

Apply at the matching stage. Run the corresponding check first, as in §A.10.

```bash
# on the RAN host or source-review workstation
git -C "$OAI_DIR" apply "$KIT/ran/oai/patches/gnb-msg3-phr-loop.patch"
```

In `nr_process_mac_pdu()`, under `UL_SCH_LCID_SINGLE_ENTRY_PHR`, a negative `harq_pid` means no process exists to index. `break` leaves the switch and reaches the common header/payload pointer advance. The previous `continue` returned to the loop with the pointer unchanged. The normal branch still reads the scheduled uplink information.

Files and old-source anchors in diff order. Named anchors use the Git hunk context. The full surrounding lines follow.

- `openair2/LAYER2/NR_MAC_gNB/gNB_scheduler_ulsch.c`
  - Old line 538, `static int nr_process_mac_pdu(instance_t module_idP,`.

```diff
diff --git a/openair2/LAYER2/NR_MAC_gNB/gNB_scheduler_ulsch.c b/openair2/LAYER2/NR_MAC_gNB/gNB_scheduler_ulsch.c
index 8ba734a..68edd14 100644
--- a/openair2/LAYER2/NR_MAC_gNB/gNB_scheduler_ulsch.c
+++ b/openair2/LAYER2/NR_MAC_gNB/gNB_scheduler_ulsch.c
@@ -538,8 +538,11 @@ static int nr_process_mac_pdu(instance_t module_idP,
 
       case UL_SCH_LCID_SINGLE_ENTRY_PHR:
         if (harq_pid < 0) {
-          LOG_E(NR_MAC, "Invalid HARQ PID %d\n", harq_pid);
-          continue;
+          /* netLabs!UG fix: 'continue' skipped the pointer advance at the end of the loop, so a PHR in a Msg3
+           * (processed with harq_pid -1) looped forever on the same sub-header, stopping uplink processing and logging
+           * as fast as the disk allows. Skip the CE instead. */
+          LOG_W(NR_MAC, "UE %04x: PHR without an UL HARQ process (Msg3), ignored\n", UE->rnti);
+          break;
         }
         NR_sched_pusch_t *sched_pusch = &sched_ctrl->ul_harq_processes[harq_pid].sched_pusch;
 
```

## A.3 Embedded E2 agent availability patches

**What we are doing.** Apply these to FlexRIC inside the OAI tree in the order shown, when preparing the snapshot-based E2 build. SCTP is the Stream Control Transmission Protocol used by E2.

**Why.** An unavailable controller must leave the base station processing its own traffic. Rebuilding the separately deployed controller has no effect on code linked into the gNB.

**Before you start.** The snapshot child diff already applies and the exact FlexRIC base is known.

**Steps.**

1. Apply the two embedded-agent changes in this order using §A.10. For a source-only check compare both pre- and post-patch endpoint signatures.

**Check.** The embedded patch checks pass, and the §10.4 build puts the intended setup-state code in the executable.

**If it goes wrong.** A mismatch in the send signature means the child is at the wrong source stage.

> **With an AI agent.** Provide the next diffs and the paired source pins. Permit a disposable source-only review.
>
> ```text
> Check order and new state paths in the embedded agent.
> Show the actual check result, the first failing context if any, and the
> proposed files for human review before any build.
> ```
>
> The human checks the stated route and accepts the source gate above.

### A.3.1 `gnb-e2-no-ric.patch`

Make SCTP send and receive non-blocking in the agent and report transport state instead of asserting on normal loss. The radio can keep serving traffic when the controller is unreachable.

Kit source [`gnb-e2-no-ric.patch`](../ran/oai/patches/gnb-e2-no-ric.patch). Presented in §10.4.

Apply at the matching stage. Run the corresponding check first, as in §A.10.

```bash
# on the RAN host or source-review workstation
git -C "$OAI_DIR/openair2/E2AP/flexric" apply "$KIT/ran/oai/patches/gnb-e2-no-ric.patch"
```

`init_sctp_conn_client()` subscribes to association changes and opens a non-blocking socket. Receive distinguishes interruption, no data, shutdown/loss and truncation. Send uses `MSG_DONTWAIT|MSG_NOSIGNAL`. The event loop and message destructor accept the new empty/error cases. The notification handler resets stream information and checks for an existing pending setup timer.

Files and old-source anchors in diff order. Named anchors use the Git hunk context. The full surrounding lines follow.

- `src/agent/endpoint_agent.c`
  - Old line 33.
  - Old line 44.
  - Old line 97.
  - Old line 106.
- `src/agent/asio_agent.c`
  - Old line 146.
  - Old line 155.
- `src/agent/e2_agent.c`
  - Old line 287.
- `src/agent/not_handler_agent.c`
  - Old line 9.
- `src/lib/ep/sctp_msg.h`
  - Old line 38.
- `src/lib/ep/sctp_msg.c`
  - Old line 29.

```diff
diff --git a/src/agent/endpoint_agent.c b/src/agent/endpoint_agent.c
--- a/src/agent/endpoint_agent.c
+++ b/src/agent/endpoint_agent.c
@@ -33,7 +33,7 @@
 static
 void init_sctp_conn_client(e2ap_ep_ag_t* ep, const char* addr, int port)
 {
-  int sock_fd = socket(AF_INET, SOCK_SEQPACKET, IPPROTO_SCTP);
+  int sock_fd = socket(AF_INET, SOCK_SEQPACKET | SOCK_NONBLOCK, IPPROTO_SCTP);
   assert(sock_fd != -1);
 
   struct sockaddr_in servaddr = { .sin_family = AF_INET,
@@ -44,6 +44,7 @@
   assert(rc == 1);
 
   struct sctp_event_subscribe evnts = { .sctp_data_io_event = 1,
+                                        .sctp_association_event = 1,
                                         .sctp_shutdown_event = 1}; 
 
   rc = setsockopt(sock_fd, IPPROTO_SCTP, SCTP_EVENTS, &evnts, sizeof (evnts));
@@ -97,8 +98,37 @@
 {
   assert(ep != NULL);
 
-  sctp_msg_t rcv = e2ap_recv_sctp_msg(&ep->base);// , &ba);
-  return rcv;
+  sctp_msg_t msg = {.type = SCTP_MSG_NONE};
+  uint8_t buf[65536];
+  socklen_t len = sizeof(msg.info.addr);
+  int flags = 0;
+  int rc = sctp_recvmsg(ep->base.fd, buf, sizeof(buf),
+                        (struct sockaddr*)&msg.info.addr, &len, &msg.info.sri, &flags);
+  if(rc <= 0){
+    if(rc == 0 || (errno != EAGAIN && errno != EWOULDBLOCK && errno != EINTR))
+      msg.type = SCTP_MSG_ERROR;
+    return msg;
+  }
+  if(flags & MSG_NOTIFICATION){
+    union sctp_notification const* n = (union sctp_notification const*)buf;
+    if((size_t)rc < sizeof(n->sn_header)) return msg;
+    bool lost = n->sn_header.sn_type == SCTP_SHUTDOWN_EVENT;
+    if(n->sn_header.sn_type == SCTP_ASSOC_CHANGE && (size_t)rc >= sizeof(n->sn_assoc_change)){
+      int state = n->sn_assoc_change.sac_state;
+      lost = state == SCTP_COMM_LOST || state == SCTP_SHUTDOWN_COMP ||
+             state == SCTP_CANT_STR_ASSOC || state == SCTP_RESTART;
+    }
+    if(lost) msg.type = SCTP_MSG_ERROR;
+    return msg;
+  }
+  // E2 messages fit in this buffer; never decode a truncated SCTP record.
+  if(!(flags & MSG_EOR)) return msg;
+  msg.type = SCTP_MSG_PAYLOAD;
+  msg.ba.len = rc;
+  msg.ba.buf = malloc(rc);
+  assert(msg.ba.buf != NULL && "Memory exhausted");
+  memcpy(msg.ba.buf, buf, rc);
+  return msg;
 }
 
 void e2ap_send_bytes_agent(e2ap_ep_ag_t* ep, byte_array_t ba)
@@ -106,11 +136,19 @@
   assert(ep != NULL);
   assert(ba.buf && ba.len > 0);
 
-  sctp_msg_t msg = { .info.addr = ep->to,
-                     .info.sri = ep->sri,
-                     .ba = ba};
-
-  e2ap_send_sctp_msg(&ep->base, &msg);
+  struct iovec iov = {.iov_base = ba.buf, .iov_len = ba.len};
+  union { struct cmsghdr align; char buf[CMSG_SPACE(sizeof(ep->sri))]; } control = {0};
+  struct msghdr msg = {.msg_name = &ep->to, .msg_namelen = sizeof(ep->to),
+                      .msg_iov = &iov, .msg_iovlen = 1,
+                      .msg_control = control.buf, .msg_controllen = sizeof(control.buf)};
+  struct cmsghdr* cmsg = CMSG_FIRSTHDR(&msg);
+  cmsg->cmsg_level = IPPROTO_SCTP;
+  cmsg->cmsg_type = SCTP_SNDRCV;
+  cmsg->cmsg_len = CMSG_LEN(sizeof(ep->sri));
+  memcpy(CMSG_DATA(cmsg), &ep->sri, sizeof(ep->sri));
+  // A missing RIC must neither block the agent nor deliver SIGPIPE to the gNB.
+  if(sendmsg(ep->base.fd, &msg, MSG_DONTWAIT | MSG_NOSIGNAL) < 0)
+    fprintf(stderr, "[E2 AGENT]: SCTP send unavailable: %s\n", strerror(errno));
 }
 
 void e2ap_free_ep_agent(e2ap_ep_ag_t* ep)
diff --git a/src/agent/asio_agent.c b/src/agent/asio_agent.c
--- a/src/agent/asio_agent.c
+++ b/src/agent/asio_agent.c
@@ -146,6 +146,7 @@
   const int timeout_ms = 1000;
 
   const int events_ready = epoll_wait(io->efd, events, maxevents, timeout_ms);
+  if (events_ready < 0 && errno == EINTR) return -1;
   if (events_ready < 0) {
     fprintf(stderr, "epoll_wait() returned -1: errno %d, %s\n", errno, strerror(errno));
     assert(0);
@@ -155,7 +156,7 @@
     return -1;
 
   // Max. one event ready
-  assert((events[0].events & EPOLLERR) == 0);
+  // Socket errors are consumed by the agent receive path, not fatal to the RAN.
   return events[0].data.fd; 
 }
 
diff --git a/src/agent/e2_agent.c b/src/agent/e2_agent.c
--- a/src/agent/e2_agent.c
+++ b/src/agent/e2_agent.c
@@ -287,12 +287,14 @@
 
   } else if (net_pkt(ag, fd) == true){
     e.msg = e2ap_recv_msg_agent(&ag->ep);
-    if(e.msg.type == SCTP_MSG_NOTIFICATION){
+    if(e.msg.type == SCTP_MSG_ERROR){
       e.type = SCTP_CONNECTION_SHUTDOWN_EVENT;
 
     } else if (e.msg.type == SCTP_MSG_PAYLOAD){
        e.type = SCTP_MSG_ARRIVED_EVENT;
 
+    } else if(e.msg.type == SCTP_MSG_NONE){
+      e.type = CHECK_STOP_TOKEN_EVENT;
     } else { 
       assert(0!=0 && "Unknown type");
     }
diff --git a/src/agent/not_handler_agent.c b/src/agent/not_handler_agent.c
--- a/src/agent/not_handler_agent.c
+++ b/src/agent/not_handler_agent.c
@@ -9,7 +9,12 @@
 void notification_handle_ag(e2_agent_t* ag, sctp_msg_t const* msg)
 {
   assert(ag != NULL);
-  assert(msg != NULL && msg->type == SCTP_MSG_NOTIFICATION);
+  assert(msg != NULL && msg->type == SCTP_MSG_ERROR);
+
+  // One setup timer already runs while the RIC is unavailable. Repeated socket
+  // errors must not insert duplicate pending events (pend_event asserts size 1).
+  memset(&ag->ep.sri, 0, sizeof(ag->ep.sri));
+  if(bi_map_size(&ag->pending) != 0) return;
 
   // A pending event is created along with a timer of 3000 ms,
   // after which an event will be generated
diff --git a/src/lib/ep/sctp_msg.h b/src/lib/ep/sctp_msg.h
--- a/src/lib/ep/sctp_msg.h
+++ b/src/lib/ep/sctp_msg.h
@@ -38,7 +38,9 @@
 
 typedef enum {
   SCTP_MSG_PAYLOAD,
-  SCTP_MSG_NOTIFICATION
+  SCTP_MSG_NOTIFICATION,
+  SCTP_MSG_NONE,
+  SCTP_MSG_ERROR
 } sctp_msg_type_t;
 
 typedef struct{
diff --git a/src/lib/ep/sctp_msg.c b/src/lib/ep/sctp_msg.c
--- a/src/lib/ep/sctp_msg.c
+++ b/src/lib/ep/sctp_msg.c
@@ -29,7 +29,7 @@
   free_byte_array(rcv->ba);
  else if(rcv->type == SCTP_MSG_NOTIFICATION)
    free(rcv->notif);
- else 
+ else if(rcv->type != SCTP_MSG_NONE && rcv->type != SCTP_MSG_ERROR)
    assert(0!=0 && "Unknown type");
 }
 
```

### A.3.2 `gnb-e2-agent-robust.patch`

Limit E2 setup to one outstanding request and make the event and subscription paths tolerate reconnection. The first E2 patch provides the socket behaviour that these additional changes extend.

Kit source [`gnb-e2-agent-robust.patch`](../ran/oai/patches/gnb-e2-agent-robust.patch). Presented in §§10.4 and 10.11.

Apply at the matching stage. Run the corresponding check first, as in §A.10.

```bash
# on the RAN host or source-review workstation
git -C "$OAI_DIR/openair2/E2AP/flexric" apply "$KIT/ran/oai/patches/gnb-e2-agent-robust.patch"
```

`pend_event()` returns false when a timer is absent. The setup helpers inspect association state and bound retries. The SCTP send signature changes to return success/failure, so the caller can distinguish a sent request from a failed send. The setup-response handler checks pending removal before using the event. Aperiodic descriptors get a separate key range. Inspect the endpoint declaration with its implementation and review the counters with the event loop that updates them.

Files and old-source anchors in diff order. Named anchors use the Git hunk context. The full surrounding lines follow.

- `src/agent/e2_agent.c`
  - Old line 238, `bool pend_event(e2_agent_t* ag, int fd, pending_event_t** p_ev)`.
  - Old line 309, `async_event_t next_async_event_agent(e2_agent_t* ag)`.
  - Old line 399, `void e2_event_loop_agent(e2_agent_t* ag)`.
  - Old line 484, `void e2_start_agent(e2_agent_t* ag)`.
  - Old line 502, `void e2_start_agent(e2_agent_t* ag)`.
  - Old line 560, `void e2_async_event_agent(e2_agent_t* ag, uint32_t ric_req_id, void* ind_data)`.
- `src/agent/e2_agent.h`
  - Old line 83, `typedef struct e2_agent_s`.
- `src/agent/endpoint_agent.c`
  - Old line 117, `sctp_msg_t e2ap_recv_msg_agent(e2ap_ep_ag_t* ep)`.
  - Old line 131, `sctp_msg_t e2ap_recv_msg_agent(e2ap_ep_ag_t* ep)`.
  - Old line 147, `void e2ap_send_bytes_agent(e2ap_ep_ag_t* ep, byte_array_t ba)`.
- `src/agent/endpoint_agent.h`
  - Old line 24.
  - Old line 44, `void e2ap_free_ep_agent(e2ap_ep_ag_t* ep);`.
- `src/agent/msg_handler_agent.c`
  - Old line 50, `bool check_valid_msg_type(e2_msg_type_t msg_type )`.
  - Old line 97, `bool stop_ind_event(e2_agent_t* ag, ric_gen_id_t id)`.
  - Old line 123, `e2ap_msg_t e2ap_msg_handle_agent(e2_agent_t* ag, const e2ap_msg_t* msg)`.
  - Old line 132, `static inline`.
  - Old line 176, `e2ap_msg_t e2ap_handle_subscription_request_agent(e2_agent_t* ag, const e2ap_msg`.
  - Old line 208, `e2ap_msg_t e2ap_handle_subscription_request_agent(e2_agent_t* ag, const e2ap_msg`.
  - Old line 276, `e2ap_msg_t e2ap_handle_control_request_agent(e2_agent_t* ag, const e2ap_msg_t* m`.
  - Old line 311, `e2ap_msg_t e2ap_handle_error_indication_agent(e2_agent_t* ag, const e2ap_msg_t*`.
  - Old line 329, `void stop_pending_event(e2_agent_t* ag, pending_event_t event)`.
  - Old line 341, `e2ap_msg_t e2ap_handle_setup_response_agent(e2_agent_t* ag, const e2ap_msg_t* ms`.
  - Old line 412, `e2ap_msg_t e2ap_handle_setup_failure_agent(e2_agent_t* ag, const e2ap_msg_t* msg`.
  - Old line 425, `e2ap_msg_t e2ap_handle_reset_request_agent(e2_agent_t* ag, const e2ap_msg_t* msg`.
- `src/agent/msg_handler_agent.h`
  - Old line 31, `void init_handle_msg_agent(size_t len, handle_msg_fp_agent (*handle_msg)[len]);`.
- `src/agent/not_handler_agent.c`
  - Old line 5.
  - Old line 14, `void notification_handle_ag(e2_agent_t* ag, sctp_msg_t const* msg)`.

```diff
diff --git a/src/agent/e2_agent.c b/src/agent/e2_agent.c
index c597fb22..9cb524f3 100644
--- a/src/agent/e2_agent.c
+++ b/src/agent/e2_agent.c
@@ -238,19 +238,60 @@ bool pend_event(e2_agent_t* ag, int fd, pending_event_t** p_ev)
   assert(ag != NULL);
   assert(fd > 0);
   assert(*p_ev == NULL);
-  
-  assert(bi_map_size(&ag->pending) == 1 );
 
   void* start_it = assoc_front(&ag->pending.left);
   void* end_it = assoc_end(&ag->pending.left);
 
   void* it = find_if(&ag->pending.left,start_it, end_it, &fd, eq_fd);
-
-  assert(it != end_it);
+  if(it == end_it)
+    return false;
   *p_ev = assoc_value(&ag->pending.left ,it);
   return *p_ev != NULL;
 }
 
+// Send an E2 SETUP-REQUEST: from e2_start_agent() and from the setup timer.
+static
+void send_setup_request_agent(e2_agent_t* ag)
+{
+  e2_setup_request_t sr = gen_setup_request(&ag->ap.version.type, ag);
+  defer({ e2ap_free_setup_request(&sr); } );
+
+  byte_array_t ba = e2ap_enc_setup_request_ag(&ag->ap, &sr);
+  defer({ free_byte_array(ba); } );
+
+  ag->setup_queued = e2ap_send_bytes_agent(&ag->ep, ba);
+  ag->setup_ticks = 0;
+  ag->setup_busy_ticks = 0;
+}
+
+// The setup timer fired. Resending on every tick queued one more E2 SETUP-REQUEST on the association being set up
+// whenever the RIC was unreachable (an outage queued 40), and the RIC answered each one: duplicate E2 nodes in the
+// RIC and duplicate E2 SETUP RESPONSEs here. Keep one in flight, going by the kernel's association state (SCTP
+// notifications of earlier attempts arrive late and say nothing about the current one):
+//   no association                          send (a new attempt carries it)
+//   being set up or shut down               wait: the last setup is queued on it, or it is about to go
+//   established, setup unanswered           wait 30 s (SCTP is reliable), then send again
+//   established, nothing in flight          send (the association was replaced or the RIC restarted)
+static
+void setup_timer_tick_agent(e2_agent_t* ag)
+{
+  enum { RESEND_UP_TICKS = 10, RESEND_DOWN_TICKS = 100 };
+  int const st = e2ap_assoc_state_agent(&ag->ep);
+  bool const busy = st != SCTP_EMPTY && st != SCTP_CLOSED && st != SCTP_ESTABLISHED;
+  if(busy){
+    ag->setup_ticks = 0;  // the 30 s below count from when the association is up
+    if(++ag->setup_busy_ticks < RESEND_DOWN_TICKS){
+      if(ag->setup_busy_ticks % 10 == 1)
+        printf("[E2 AGENT]: E2 SETUP-REQUEST queued until the association to the nearRT-RIC is up (state %d); not sending another\n", st);
+      return;
+    }
+  }
+  if(st == SCTP_ESTABLISHED && ag->setup_queued && ++ag->setup_ticks < RESEND_UP_TICKS)
+    return;
+  printf("[E2 AGENT]: E2 SETUP REQUEST timeout. Resending again (tx) \n");
+  send_setup_request_agent(ag);
+}
+
 static
 void consume_fd_sync(int fd)
 {
@@ -309,7 +350,10 @@ async_event_t next_async_event_agent(e2_agent_t* ag)
     e.type = PENDING_EVENT;
 
   } else {
-    assert(0!=0 && "Unknown event happened!");
+    // A descriptor nobody owns any more (e.g. a removed timer): drop it from epoll instead of aborting the RAN
+    printf("[E2 AGENT]: event on unknown fd %d, removed\n", fd);
+    rm_fd_asio_agent(&ag->io, fd);
+    e.type = CHECK_STOP_TOKEN_EVENT;
   }
   return e;
 }
@@ -399,15 +443,7 @@ void e2_event_loop_agent(e2_agent_t* ag)
         {
           assert(*e.p_ev == SETUP_REQUEST_PENDING_EVENT && "Unforeseen pending event happened!" );
 
-          // Resend the setup request message
-          e2_setup_request_t sr = gen_setup_request(&ag->ap.version.type, ag); 
-          defer({ e2ap_free_setup_request(&sr); } );
-
-          printf("[E2 AGENT]: E2 SETUP REQUEST timeout. Resending again (tx) \n");
-          byte_array_t ba = e2ap_enc_setup_request_ag(&ag->ap, &sr); 
-          defer({ free_byte_array(ba); } ); 
-
-          e2ap_send_bytes_agent(&ag->ep, ba);
+          setup_timer_tick_agent(ag);
 
           consume_fd_sync(e.fd);
 
@@ -484,13 +520,7 @@ void e2_start_agent(e2_agent_t* ag)
 {
   assert(ag != NULL);
 
-  // Resend the subscription request message
-  e2_setup_request_t sr = gen_setup_request(&ag->ap.version.type, ag); 
-  defer({ e2ap_free_setup_request(&sr);  } );
-
   printf("[E2-AGENT]: E2 SETUP-REQUEST tx \n");
-  byte_array_t ba = e2ap_enc_setup_request_ag(&ag->ap, &sr); 
-  defer({free_byte_array(ba); } ); 
 
   // A pending event is created along with a timer of 3000 ms,
   // after which an event will be generated
@@ -502,7 +532,7 @@ void e2_start_agent(e2_agent_t* ag)
   bi_map_insert(&ag->pending, &fd_timer, sizeof(fd_timer), &ev, sizeof(ev)); 
 
   // Send the message
-  e2ap_send_bytes_agent(&ag->ep, ba);
+  send_setup_request_agent(ag);
 
   e2_event_loop_agent(ag);
 }
@@ -560,7 +590,12 @@ void e2_async_event_agent(e2_agent_t* ag, uint32_t ric_req_id, void* ind_data)
     usleep(10);
   }
 
-  assert(it != l && "Not found RIC Request ID");
+  if(it == l){
+    // The subscription was deleted (or dropped with a lost association) while the RAN prepared this indication.
+    // ind_data stays with the caller's service model allocation; nothing is queued.
+    printf("[E2 AGENT]: aperiodic indication for RIC_REQ_ID %u without a subscription (removed), dropped\n", ric_req_id);
+    return;
+  }
 
   ind_event_t* ind_ev = assoc_rb_tree_key(tree, it);
 
diff --git a/src/agent/e2_agent.h b/src/agent/e2_agent.h
index 47bb38de..626f44fe 100644
--- a/src/agent/e2_agent.h
+++ b/src/agent/e2_agent.h
@@ -83,6 +83,12 @@ typedef struct e2_agent_s
   _Atomic uint32_t trans_id_setup_req;
 #endif
 
+  // At most one E2 SETUP-REQUEST in flight: true from a sent setup until its response or the loss of the association
+  // (whatever was queued on it is gone). setup_ticks counts the 3 s setup timer since that send.
+  bool setup_queued;
+  int setup_ticks;        // ticks with the association established
+  int setup_busy_ticks;   // ticks with the association being set up / shut down
+
   atomic_bool stop_token;
   atomic_bool agent_stopped;
 } e2_agent_t;
diff --git a/src/agent/endpoint_agent.c b/src/agent/endpoint_agent.c
index 246ac090..c9cc40a0 100644
--- a/src/agent/endpoint_agent.c
+++ b/src/agent/endpoint_agent.c
@@ -117,6 +117,10 @@ sctp_msg_t e2ap_recv_msg_agent(e2ap_ep_ag_t* ep)
       int state = n->sn_assoc_change.sac_state;
       lost = state == SCTP_COMM_LOST || state == SCTP_SHUTDOWN_COMP ||
              state == SCTP_CANT_STR_ASSOC || state == SCTP_RESTART;
+      // RESTART: the peer restarted, the association is up again but the RIC's state is gone (handled as lost)
+      printf("[E2 AGENT]: SCTP association %s (sac_state %d)\n",
+             state == SCTP_COMM_UP ? "up" : state == SCTP_RESTART ? "restarted by the peer" : "down", state);
+      fflush(stdout);
     }
     if(lost) msg.type = SCTP_MSG_ERROR;
     return msg;
@@ -131,7 +135,7 @@ sctp_msg_t e2ap_recv_msg_agent(e2ap_ep_ag_t* ep)
   return msg;
 }
 
-void e2ap_send_bytes_agent(e2ap_ep_ag_t* ep, byte_array_t ba)
+bool e2ap_send_bytes_agent(e2ap_ep_ag_t* ep, byte_array_t ba)
 {
   assert(ep != NULL);
   assert(ba.buf && ba.len > 0);
@@ -147,8 +151,27 @@ void e2ap_send_bytes_agent(e2ap_ep_ag_t* ep, byte_array_t ba)
   cmsg->cmsg_len = CMSG_LEN(sizeof(ep->sri));
   memcpy(CMSG_DATA(cmsg), &ep->sri, sizeof(ep->sri));
   // A missing RIC must neither block the agent nor deliver SIGPIPE to the gNB.
-  if(sendmsg(ep->base.fd, &msg, MSG_DONTWAIT | MSG_NOSIGNAL) < 0)
+  if(sendmsg(ep->base.fd, &msg, MSG_DONTWAIT | MSG_NOSIGNAL) < 0){
     fprintf(stderr, "[E2 AGENT]: SCTP send unavailable: %s\n", strerror(errno));
+    return false;
+  }
+  return true;
+}
+
+int e2ap_assoc_state_agent(e2ap_ep_ag_t* ep)
+{
+  assert(ep != NULL);
+  struct sctp_paddrinfo pinfo = {0};
+  memcpy(&pinfo.spinfo_address, &ep->to, sizeof(ep->to));
+  socklen_t len = sizeof(pinfo);
+  if(getsockopt(ep->base.fd, IPPROTO_SCTP, SCTP_GET_PEER_ADDR_INFO, &pinfo, &len) < 0)
+    return SCTP_EMPTY; // no association to the RIC's address
+  // An association still being set up has no association id yet (0), and SCTP_STATUS refuses it (EINVAL)
+  struct sctp_status st = {.sstat_assoc_id = pinfo.spinfo_assoc_id};
+  len = sizeof(st);
+  if(pinfo.spinfo_assoc_id == 0 || getsockopt(ep->base.fd, IPPROTO_SCTP, SCTP_STATUS, &st, &len) < 0)
+    return SCTP_COOKIE_WAIT;
+  return st.sstat_state;
 }
 
 void e2ap_free_ep_agent(e2ap_ep_ag_t* ep)
diff --git a/src/agent/endpoint_agent.h b/src/agent/endpoint_agent.h
index 8861646f..90091a0d 100644
--- a/src/agent/endpoint_agent.h
+++ b/src/agent/endpoint_agent.h
@@ -24,6 +24,7 @@
 
 #include "lib/ep/e2ap_ep.h"   // for e2ap_ep_t
 #include "util/byte_array.h"  // for byte_array_t
+#include <stdbool.h>
 
 typedef struct e2ap_ep_ag
 {
@@ -44,7 +45,12 @@ void e2ap_free_ep_agent(e2ap_ep_ag_t* ep);
 
 sctp_msg_t e2ap_recv_msg_agent(e2ap_ep_ag_t* ep);
 
-void e2ap_send_bytes_agent(e2ap_ep_ag_t* ep, byte_array_t ba);
+// false when the kernel refused the data (nothing was queued)
+bool e2ap_send_bytes_agent(e2ap_ep_ag_t* ep, byte_array_t ba);
+
+// State of the association to the RIC as the kernel sees it (enum sctp_sstat_state; SCTP_EMPTY: none). On this
+// one-to-many socket a send while an association is still being set up is queued on that association.
+int e2ap_assoc_state_agent(e2ap_ep_ag_t* ep);
 
 #endif
 
diff --git a/src/agent/msg_handler_agent.c b/src/agent/msg_handler_agent.c
index 6effa77a..a29a1bff 100644
--- a/src/agent/msg_handler_agent.c
+++ b/src/agent/msg_handler_agent.c
@@ -50,13 +50,43 @@ bool check_valid_msg_type(e2_msg_type_t msg_type )
       || msg_type == E2_CONNECTION_UPDATE;
 }
 
+// Aperiodic subscriptions have no timer fd. Upstream keyed all of them with fd 0, so with two of them the bi_map
+// left side held duplicate keys and removing one could extract the other one's node (bimap.c asserts). Each one now
+// gets its own key above any real file descriptor.
+#define APERIODIC_IND_KEY_BASE (1 << 30)
+
 static inline
 bool not_aperiodic_ind_event(int fd)
 {
   assert(fd > -1);
 
-  // 0 value used for aperiodic indication events
-  return fd != 0;
+  // 0 (upstream) or >= APERIODIC_IND_KEY_BASE: aperiodic indication events
+  return fd != 0 && fd < APERIODIC_IND_KEY_BASE;
+}
+
+// Logs a RIC message the agent does not implement, instead of assert(0): the RIC must not be able to stop the RAN.
+static
+e2ap_msg_t ignore_msg_agent(const e2ap_msg_t* msg, const char* name)
+{
+  assert(msg != NULL);
+  printf("[E2 AGENT]: %s (E2AP type %d) rx: not implemented, ignored\n", name, msg->type);
+  fflush(stdout);
+  e2ap_msg_t ans = {.type = NONE_E2_MSG_TYPE};
+  return ans;
+}
+
+// sm_plugin_ag() asserts on an unknown RAN function ID, which comes from the RIC. NULL when not found.
+static
+sm_agent_t* find_sm_agent(e2_agent_t* ag, uint16_t ran_func_id)
+{
+  assert(ag != NULL);
+  if(ran_func_id == 0)
+    return NULL;
+  lock_guard(&ag->plugin.sm_ds_mtx);
+  void* start_it = assoc_front(&ag->plugin.sm_ds);
+  void* end_it = assoc_end(&ag->plugin.sm_ds);
+  void* it = find_if(&ag->plugin.sm_ds, start_it, end_it, &ran_func_id, eq_ran_func_id);
+  return it == end_it ? NULL : assoc_value(&ag->plugin.sm_ds, it);
 }
 
 static
@@ -97,6 +127,25 @@ bool stop_ind_event(e2_agent_t* ag, ric_gen_id_t id)
   return true;;
 }
 
+// The association to the RIC is gone: its subscriptions died with it (a new E2 SETUP starts with none), so stop
+// every indication timer instead of sending reports into a dead association or to a restarted RIC that never asked.
+void stop_all_ind_event_agent(e2_agent_t* ag)
+{
+  assert(ag != NULL);
+  size_t n = 0;
+  lock_guard(&ag->mtx_ind_event);
+  while(bi_map_size(&ag->ind_event) > 0){
+    void* it = assoc_rb_tree_front(&ag->ind_event.right);
+    ind_event_t const* ev = assoc_rb_tree_key(&ag->ind_event.right, it);
+    ric_gen_id_t const id = ev->ric_id;
+    if(stop_ind_event(ag, id) == false)
+      break;
+    ++n;
+  }
+  if(n > 0)
+    printf("[E2 AGENT]: association to the nearRT-RIC lost: %zu subscription(s) dropped\n", n);
+}
+
 void init_handle_msg_agent(size_t len, handle_msg_fp_agent (*handle_msg)[len])
 {
   assert(len == NONE_E2_MSG_TYPE);
@@ -123,8 +172,8 @@ e2ap_msg_t e2ap_msg_handle_agent(e2_agent_t* ag, const e2ap_msg_t* msg)
 {
   assert(msg != NULL);
   const e2_msg_type_t msg_type = msg->type;
-  assert(check_valid_msg_type(msg_type) == true);
-  assert(ag->handle_msg[ msg_type ] != NULL);
+  if(check_valid_msg_type(msg_type) == false || ag->handle_msg[msg_type] == NULL)
+    return ignore_msg_agent(msg, "Unexpected E2AP message");
   return ag->handle_msg[msg_type](ag, msg); 
 }
 
@@ -132,9 +181,8 @@ static inline
 bool supported_ric_subscription_request(ric_subscription_request_t const* sr)
 {
   assert(sr != NULL);
-  assert(sr->len_action == 1 && "Only one action supported" );
-  assert(sr->action->type == RIC_ACT_REPORT && "Only report supported" );
-  return true;
+  // Only one REPORT action is supported. Anything else is the RIC's mistake: refuse it, do not abort the RAN.
+  return sr->len_action == 1 && sr->action != NULL && sr->action->type == RIC_ACT_REPORT;
 }
 
 static
@@ -176,13 +224,25 @@ e2ap_msg_t e2ap_handle_subscription_request_agent(e2_agent_t* ag, const e2ap_msg
   assert(msg->type == RIC_SUBSCRIPTION_REQUEST);
 
   ric_subscription_request_t const* sr = &msg->u_msgs.ric_sub_req;
-  assert(supported_ric_subscription_request(sr) == true);
 
   printf("[E2 AGENT]: RIC_SUBSCRIPTION_REQUEST rx RAN_FUNC_ID %d RIC_REQ_ID %d\n", sr->ric_id.ran_func_id, sr->ric_id.ric_req_id);
 
-  sm_subs_data_t data = generate_sm_subs_data(sr);
   uint16_t const ran_func_id = sr->ric_id.ran_func_id; 
-  sm_agent_t* sm = sm_plugin_ag(&ag->plugin, ran_func_id);
+  sm_agent_t* sm = find_sm_agent(ag, ran_func_id);
+  if(sm == NULL || supported_ric_subscription_request(sr) == false){
+    printf("[E2 AGENT]: RIC_SUBSCRIPTION_REQUEST RAN_FUNC_ID %d RIC_REQ_ID %d not supported (unknown RAN function or not one REPORT action), ignored\n", ran_func_id, sr->ric_id.ric_req_id);
+    return (e2ap_msg_t){.type = NONE_E2_MSG_TYPE};
+  }
+
+  // A RIC that restarted numbers its requests from the start again; the same ID must replace, not duplicate.
+  ind_event_t const known = {.ric_id = sr->ric_id};
+  void* end_r = assoc_rb_tree_end(&ag->ind_event.right);
+  if(find_if_rb_tree(&ag->ind_event.right, assoc_rb_tree_front(&ag->ind_event.right), end_r, (void*)&known, eq_ind_event) != end_r){
+    printf("[E2 AGENT]: RIC_REQ_ID %d was already subscribed: the old subscription is replaced\n", sr->ric_id.ric_req_id);
+    stop_ind_event(ag, sr->ric_id);
+  }
+
+  sm_subs_data_t data = generate_sm_subs_data(sr);
   
   //subscribe_timer_t t = sm->proc.on_subscription(sm, &data);
   //assert(t.ms > -2 && "Bug? 0 = create pipe value"); 
@@ -208,7 +268,9 @@ e2ap_msg_t e2ap_handle_subscription_request_agent(e2_agent_t* ag, const e2ap_msg
     ev.free_subs_aperiodic = subs.aper.free_aper_subs;
     // Aperiodic indication generated i.e., the RAN will generate it via 
     // void async_event_agent_api(uint32_t ric_req_id, void* ind_data);
-    int fd = 0;
+    static int next_aper_key = APERIODIC_IND_KEY_BASE;
+    int fd = next_aper_key++;
+    if(next_aper_key == INT32_MAX) next_aper_key = APERIODIC_IND_KEY_BASE;
     lock_guard(&ag->mtx_ind_event);
     bi_map_insert(&ag->ind_event, &fd, sizeof(int), &ev, sizeof(ev));
   } else {
@@ -276,7 +338,11 @@ e2ap_msg_t e2ap_handle_control_request_agent(e2_agent_t* ag, const e2ap_msg_t* m
   assert(msg->type == RIC_CONTROL_REQUEST);
  
   ric_control_request_t const* ctrl_req = &msg->u_msgs.ric_ctrl_req;
-  assert(ctrl_req->ack_req != NULL && *ctrl_req->ack_req == RIC_CONTROL_REQUEST_ACK );
+  if(ctrl_req->ack_req == NULL || *ctrl_req->ack_req != RIC_CONTROL_REQUEST_ACK
+     || find_sm_agent(ag, ctrl_req->ric_id.ran_func_id) == NULL){
+    printf("[E2 AGENT]: RIC_CONTROL_REQUEST RAN_FUNC_ID %d without ACK request or for an unknown RAN function, ignored\n", ctrl_req->ric_id.ran_func_id);
+    return (e2ap_msg_t){.type = NONE_E2_MSG_TYPE};
+  }
 
   sm_ctrl_req_data_t data = {.ctrl_hdr = ctrl_req->hdr.buf,
                           .len_hdr = ctrl_req->hdr.len,
@@ -311,17 +377,28 @@ e2ap_msg_t e2ap_handle_error_indication_agent(e2_agent_t* ag, const e2ap_msg_t*
 {
   assert(ag != NULL);
   assert(msg != NULL);
-  assert(0!=0 && "Not implemented");
+  return ignore_msg_agent(msg, "E2AP ERROR INDICATION");
+}
 
-  e2ap_msg_t ans = {0};
-  return ans; 
+static
+bool eq_pending_event_agent(const void* value, const void* key)
+{
+  return *(pending_event_t const*)value == *(pending_event_t const*)key;
 }
 
+// false when no such event is pending. Before, this was the incident's abort: a second E2 SETUP RESPONSE (the RIC
+// answering setups that queued up while the association was down, or the timer's resend) extracted a key the first
+// response had already removed -> assoc_rb_tree_extract(): "Trying to extract a key not found in the tree".
 static
-void stop_pending_event(e2_agent_t* ag, pending_event_t event)
+bool stop_pending_event(e2_agent_t* ag, pending_event_t event)
 {
   assert(ag != NULL);
 
+  void* end_it = assoc_rb_tree_end(&ag->pending.right);
+  void* it = find_if_rb_tree(&ag->pending.right, assoc_rb_tree_front(&ag->pending.right), end_it, &event, eq_pending_event_agent);
+  if(it == end_it)
+    return false;
+
   void (*free_pending_event)(void*)=NULL;
   int* fd = bi_map_extract_right(&ag->pending, &event, sizeof(event), free_pending_event);
   assert(*fd > 0);
@@ -329,6 +406,7 @@ void stop_pending_event(e2_agent_t* ag, pending_event_t event)
   //event = %d \n", *fd);
   rm_fd_asio_agent(&ag->io, *fd);
   free(fd);
+  return true;
 }
 
 
@@ -341,7 +419,12 @@ e2ap_msg_t e2ap_handle_setup_response_agent(e2_agent_t* ag, const e2ap_msg_t* ms
 
   // Stop the timer
   pending_event_t ev = SETUP_REQUEST_PENDING_EVENT;
-  stop_pending_event(ag,ev);
+  if(stop_pending_event(ag,ev) == false){
+    printf("[E2 AGENT]: E2 SETUP RESPONSE (transaction ID %u) without a pending E2 SETUP-REQUEST: duplicate or late answer, ignored\n", msg->u_msgs.e2_stp_resp.trans_id);
+    fflush(stdout);
+    return (e2ap_msg_t){.type = NONE_E2_MSG_TYPE};
+  }
+  ag->setup_queued = false;
 
 #if defined(E2AP_V2) || defined(E2AP_V3)
   assert(ag->trans_id_setup_req > 0 && "Receiving an E2 SETUP-RESPONSE, eventhough not E2 SETUP-REQUEST not sent from this E2 Node" );
@@ -412,10 +495,12 @@ e2ap_msg_t e2ap_handle_setup_failure_agent(e2_agent_t* ag, const e2ap_msg_t* msg
 
   e2_setup_failure_t const* e2_stp_fail = &msg->u_msgs.e2_stp_fail;
 	int const present = e2_stp_fail->cause.present;
-  assert(present < 6);
   int const idx = e2_stp_fail->cause.ricRequest;
-  assert(idx < 11);
-  printf("[E2-AGENT]: E2 SETUP FAILURE rx %s %s\n", str[present], str2[present][idx]);
+  // The cause comes from the RIC: print it when it is in range, never index out of the tables or assert.
+  if(present >= 0 && present < 6 && idx >= 0 && idx < 11 && str2[present][idx] != NULL)
+    printf("[E2-AGENT]: E2 SETUP FAILURE rx %s %s\n", str[present], str2[present][idx]);
+  else
+    printf("[E2-AGENT]: E2 SETUP FAILURE rx cause %d/%d\n", present, idx);
 
   e2ap_msg_t ans = {.type = NONE_E2_MSG_TYPE};
   return ans; 
@@ -425,79 +510,55 @@ e2ap_msg_t e2ap_handle_reset_request_agent(e2_agent_t* ag, const e2ap_msg_t* msg
 {
   assert(ag != NULL);
   assert(msg != NULL);
-  assert(0!=0 && "Not implemented");
-
-  e2ap_msg_t ans = {.type = NONE_E2_MSG_TYPE};
-  return ans; 
+  return ignore_msg_agent(msg, "E2AP RESET REQUEST");
 }
 
 e2ap_msg_t e2ap_handle_reset_response_agent(e2_agent_t* ag, const e2ap_msg_t* msg)
 {
   assert(ag != NULL);
   assert(msg != NULL);
-  assert(0!=0 && "Not implemented");
-
-  e2ap_msg_t ans = {.type = NONE_E2_MSG_TYPE};
-  return ans; 
+  return ignore_msg_agent(msg, "E2AP RESET RESPONSE");
 }
   
 e2ap_msg_t e2ap_handle_service_update_ack_agent(e2_agent_t* ag, const e2ap_msg_t* msg)
 {
   assert(ag != NULL);
   assert(msg != NULL);
-  assert(0!=0 && "Not implemented");
-
-  e2ap_msg_t ans = {.type = NONE_E2_MSG_TYPE};
-  return ans; 
+  return ignore_msg_agent(msg, "RIC SERVICE UPDATE ACKNOWLEDGE");
 }
 
 e2ap_msg_t e2ap_handle_service_update_failure_agent(e2_agent_t* ag, const e2ap_msg_t* msg)
 {
   assert(ag != NULL);
   assert(msg != NULL);
-  assert(0!=0 && "Not implemented");
-
-  e2ap_msg_t ans = {.type = NONE_E2_MSG_TYPE};
-  return ans; 
+  return ignore_msg_agent(msg, "RIC SERVICE UPDATE FAILURE");
 }
 
 e2ap_msg_t e2ap_handle_service_query_agent(e2_agent_t* ag, const e2ap_msg_t* msg)
 {
   assert(ag != NULL);
   assert(msg != NULL);
-  assert(0!=0 && "Not implemented");
-
-  e2ap_msg_t ans = {.type = NONE_E2_MSG_TYPE};
-  return ans; 
+  return ignore_msg_agent(msg, "RIC SERVICE QUERY");
 }
 
 e2ap_msg_t e2ap_handle_node_configuration_update_ack_agent(e2_agent_t* ag, const e2ap_msg_t* msg)
 {
   assert(ag != NULL);
   assert(msg != NULL);
-  assert(0!=0 && "Not implemented");
-
-  e2ap_msg_t ans = {.type = NONE_E2_MSG_TYPE};
-  return ans; 
+  return ignore_msg_agent(msg, "E2 NODE CONFIGURATION UPDATE ACKNOWLEDGE");
 }
 
 e2ap_msg_t e2ap_handle_node_configuration_update_failure_agent(e2_agent_t* ag, const e2ap_msg_t* msg)
 {
   assert(ag != NULL);
   assert(msg != NULL);
-  assert(0!=0 && "Not implemented");
-
-  e2ap_msg_t ans = {.type = NONE_E2_MSG_TYPE};
-  return ans; 
+  return ignore_msg_agent(msg, "E2 NODE CONFIGURATION UPDATE FAILURE");
 }
 
 e2ap_msg_t e2ap_handle_connection_update_agent(e2_agent_t* ag, const e2ap_msg_t* msg)
 {
   assert(ag != NULL);
   assert(msg != NULL);
-  assert(0!=0 && "Not implemented");
-
-  e2ap_msg_t ans = {.type = NONE_E2_MSG_TYPE};
-  return ans; 
+  return ignore_msg_agent(msg, "E2 CONNECTION UPDATE");
 }
 
diff --git a/src/agent/msg_handler_agent.h b/src/agent/msg_handler_agent.h
index 2c187fda..e54e0b7d 100644
--- a/src/agent/msg_handler_agent.h
+++ b/src/agent/msg_handler_agent.h
@@ -31,6 +31,9 @@ void init_handle_msg_agent(size_t len, handle_msg_fp_agent (*handle_msg)[len]);
 
 e2ap_msg_t e2ap_msg_handle_agent(e2_agent_t* agent, const e2ap_msg_t* msg);
 
+// Stop every indication event (the association to the RIC was lost)
+void stop_all_ind_event_agent(e2_agent_t* ag);
+
 ///////////////////////////////////////////////////////////////////////////////////////////////////
 // O-RAN E2APv01.01: Messages for Global Procedures ///////////////////////////////////////////////
 ///////////////////////////////////////////////////////////////////////////////////////////////////
diff --git a/src/agent/not_handler_agent.c b/src/agent/not_handler_agent.c
index f750f79e..2ad406ba 100644
--- a/src/agent/not_handler_agent.c
+++ b/src/agent/not_handler_agent.c
@@ -5,6 +5,7 @@
 #include <stdio.h>
 
 #include "../lib/pending_events.h"
+#include "msg_handler_agent.h"
 
 void notification_handle_ag(e2_agent_t* ag, sctp_msg_t const* msg)
 {
@@ -14,6 +15,12 @@ void notification_handle_ag(e2_agent_t* ag, sctp_msg_t const* msg)
   // One setup timer already runs while the RIC is unavailable. Repeated socket
   // errors must not insert duplicate pending events (pend_event asserts size 1).
   memset(&ag->ep.sri, 0, sizeof(ag->ep.sri));
+
+  // Whatever was queued on the lost association is gone, and so are the RIC's subscriptions: the next setup timer
+  // tick sends a new E2 SETUP-REQUEST, and no indication goes to a RIC that never asked for it.
+  ag->setup_queued = false;
+  stop_all_ind_event_agent(ag);
+
   if(bi_map_size(&ag->pending) != 0) return;
 
   // A pending event is created along with a timer of 3000 ms,
```

## A.4 Standalone source diffs in smaller-route order

**What we are doing.** Review individual fixes against the bare OAI base or reverse-check them after a full restore.

**Why.** The same edits are already present in the snapshot and the numbered OAI baseline. Keeping these small files visible makes it possible to check a single defect without importing the scheduler.

**Before you start.** Use a clean disposable parent for a forward rehearsal. Use the appropriate restored route for a read-only comparison.

**Steps.**

1. Follow the order below with the `standalone` argument in §A.10. Review the other source-state limitations in §A.4.8.

**Check.** Require the standalone PASS or the relevant reverse checks in the owning chapter.

**If it goes wrong.** An already present or altered hunk is a version check. Inspect the current source and preserve any unrelated changes.

> **With an AI agent.** Provide the next diffs and the paired source pins. Permit a disposable source-only review.
>
> ```text
> Show which standalone diffs are carried by the snapshot.
> Show the actual check result, the first failing context if any, and the
> proposed files for human review before any build.
> ```
>
> The human checks the stated route and accepts the source gate above.

### A.4.1 `nrue-rf-bandwidth.patch`

Initialise the UE transmit and receive RF filter bandwidth from its own frame parameters. This prevents the board falling back to the recorded 1.5 MHz filter.

Kit source [`nrue-rf-bandwidth.patch`](../ran/oai/patches/nrue-rf-bandwidth.patch). Presented in §§7.5 and 7.8.

Apply at the matching stage. Run the corresponding check first, as in §A.10.

```bash
# on the RAN host or source-review workstation
git -C "$OAI_DIR" apply "$KIT/ran/oai/patches/nrue-rf-bandwidth.patch"
```

In `nrue_init_openair0()` find the `sample_rate` assignment. The helper takes numerology, block count and sampling mode. The unused sample-rate result preserves the value already selected. The two other outputs supply `tx_bw` and `rx_bw`.

Files and old-source anchors in diff order. Named anchors use the Git hunk context. The full surrounding lines follow.

- `executables/nr-ue-ru.c`
  - Old line 315, `void nrue_init_openair0(void)`.

```diff
diff --git a/executables/nr-ue-ru.c b/executables/nr-ue-ru.c
index 2e082b1..f3a18da 100644
--- a/executables/nr-ue-ru.c
+++ b/executables/nr-ue-ru.c
@@ -315,6 +315,14 @@ void nrue_init_openair0(void)
     openair0_config_t *cfg = &openair0_cfg[ru_id];
     cfg->configFilename    = NULL;
     cfg->sample_rate       = frame_parms->samples_per_subframe * 1e3;
+    // RF filter bandwidth, as the gNB sets it; left at 0, bladeRF clamps to 1.5 MHz
+    double unused_sample_rate;
+    get_samplerate_and_bw(frame_parms->numerology_index,
+                          frame_parms->N_RB_DL,
+                          frame_parms->threequarter_fs,
+                          &unused_sample_rate,
+                          &cfg->tx_bw,
+                          &cfg->rx_bw);
 
     if (frame_parms->frame_type == TDD)
       cfg->duplex_mode = duplex_mode_TDD;
```

### A.4.2 `nrue-ssb-frame-edge.patch`

Expose the samples in every remaining buffered frame to the synchronisation search. This permits an SSB crossing an internal frame boundary to be inspected.

Kit source [`nrue-ssb-frame-edge.patch`](../ran/oai/patches/nrue-ssb-frame-edge.patch). Presented in §§7.6 and 7.8.

Apply at the matching stage. Run the corresponding check first, as in §A.10.

```bash
# on the RAN host or source-review workstation
git -C "$OAI_DIR" apply "$KIT/ran/oai/patches/nrue-ssb-frame-edge.patch"
```

In `nr_scan_ssb()`, the search starts at frame `frame_id`. Multiply the stride by the count of remaining frames; `rxdata_size` is the extent available from that starting pointer. An SSB is a Synchronisation Signal Block.

Files and old-source anchors in diff order. Named anchors use the Git hunk context. The full surrounding lines follow.

- `openair1/PHY/NR_UE_TRANSPORT/nr_initial_sync.c`
  - Old line 322, `void nr_scan_ssb(void *arg)`.

```diff
diff --git a/openair1/PHY/NR_UE_TRANSPORT/nr_initial_sync.c b/openair1/PHY/NR_UE_TRANSPORT/nr_initial_sync.c
index 31566fd..0c50c16 100644
--- a/openair1/PHY/NR_UE_TRANSPORT/nr_initial_sync.c
+++ b/openair1/PHY/NR_UE_TRANSPORT/nr_initial_sync.c
@@ -322,7 +322,8 @@ void nr_scan_ssb(void *arg)
     nr_ssb_search_params_t search_params = {
         .frame_parms = fp,
         .rxdata = rxdata,
-        .rxdata_size = fp->samples_per_frame,
+        // an SSB near the end of this frame may run on into the next buffered frame
+        .rxdata_size = (ssbInfo->nFrames - frame_id) * fp->samples_per_frame,
         .ssb_start_subcarrier = ssbInfo->gscnInfo.ssbFirstSC,
         .target_nid_cell = ssbInfo->targetNidCell,
         .exclude_nid_cell = -1, // No exclusion for initial sync
```

### A.4.3 `nrue-prach-amplitude.patch`

Scale the random-access waveform with a linear sample amplitude. A power expressed in dBm cannot serve as that multiplier.

Kit source [`nrue-prach-amplitude.patch`](../ran/oai/patches/nrue-prach-amplitude.patch). Presented in §§7.7–7.8.

Apply at the matching stage. Run the corresponding check first, as in §A.10.

```bash
# on the RAN host or source-review workstation
git -C "$OAI_DIR" apply "$KIT/ran/oai/patches/nrue-prach-amplitude.patch"
```

In `generate_nr_prach()` read `ue->prach_vars[gNB_id]->amp` after the frequency occasion field. PRACH is the Physical Random Access Channel.

Files and old-source anchors in diff order. Named anchors use the Git hunk context. The full surrounding lines follow.

- `openair1/PHY/NR_UE_TRANSPORT/nr_prach.c`
  - Old line 56, `int32_t generate_nr_prach(PHY_VARS_NR_UE *ue, uint8_t gNB_id, int frame, uint8_t`.

```diff
diff --git a/openair1/PHY/NR_UE_TRANSPORT/nr_prach.c b/openair1/PHY/NR_UE_TRANSPORT/nr_prach.c
index d55b81e..240d48e 100644
--- a/openair1/PHY/NR_UE_TRANSPORT/nr_prach.c
+++ b/openair1/PHY/NR_UE_TRANSPORT/nr_prach.c
@@ -56,7 +56,8 @@ int32_t generate_nr_prach(PHY_VARS_NR_UE *ue, uint8_t gNB_id, int frame, uint8_t
   fapi_nr_ul_config_prach_pdu *prach_pdu = &ue->prach_vars[gNB_id]->prach_pdu;
 
   const int fd_occasion = prach_pdu->num_ra;
-  const int16_t amp = prach_pdu->prach_tx_power;
+  // prach_tx_power is in dBm; the sequence is scaled by the linear amplitude set in nr_ue_prach_procedures()
+  const int16_t amp = ue->prach_vars[gNB_id]->amp;
   const int prach_sequence_length = nrUE_config->prach_config.prach_sequence_length;
   const int N_ZC = (prach_sequence_length == 0) ? 839 : 139;
   const int mu = nrUE_config->prach_config.prach_sub_c_spacing;
```

### A.4.4 `gnb-reestablishment-fallback.patch`

Take full radio connection setup when a recognised old context reaches this recovery path. That workaround avoids the recorded failure to encode the reconstructed cell group.

Kit source [`gnb-reestablishment-fallback.patch`](../ran/oai/patches/gnb-reestablishment-fallback.patch). Presented in §8.8.

Apply at the matching stage. Run the corresponding check first, as in §A.10.

```bash
# on the RAN host or source-review workstation
git -C "$OAI_DIR" apply "$KIT/ran/oai/patches/gnb-reestablishment-fallback.patch"
```

In `rrc_handle_RRCReestablishmentRequest()`, the added warning, cause initialiser and jump occur just before `if (!UE->as_security_active)`. The jump also covers recognised requests that would otherwise succeed. Expect a fresh setup and test subscriber recovery.

Files and old-source anchors in diff order. Named anchors use the Git hunk context. The full surrounding lines follow.

- `openair2/RRC/NR/rrc_gNB.c`
  - Old line 1567, `static void rrc_handle_RRCReestablishmentRequest(gNB_RRC_INST *rrc,`.

```diff
diff --git a/openair2/RRC/NR/rrc_gNB.c b/openair2/RRC/NR/rrc_gNB.c
index 7fea00e..f5875b9 100644
--- a/openair2/RRC/NR/rrc_gNB.c
+++ b/openair2/RRC/NR/rrc_gNB.c
@@ -1567,6 +1567,13 @@ static void rrc_handle_RRCReestablishmentRequest(gNB_RRC_INST *rrc,
   }
   gNB_RRC_UE_t *UE = &ue_context_p->ue_context;
 
+  /* Local change: always fall back to RRC setup. Re-establishing DRBs after the UE
+   * released one PDU session (e.g. its IMS session) asserts in encode_cellgroup_config()
+   * ("Could not encode CellGroup") and takes the whole gNB down. */
+  LOG_W(NR_RRC, "UE %d: re-establishment disabled, falling back to RRC setup\n", UE->rrc_ue_id);
+  ngap_cause = NGAP_CAUSE_RADIO_NETWORK_RELEASE_DUE_TO_NGRAN_GENERATED_REASON;
+  goto fallback_rrc_setup;
+
   if (!UE->as_security_active) {
     /* no active security context, need to restart entire connection */
     LOG_E(NR_RRC, "UE requested Reestablishment without activated AS security\n");
```

### A.4.5 `gnb-pdusession-nas-pdu-optional.patch`

Accept session setup with the optional NAS message absent. The guard avoids dereferencing a missing object when the user plane is being reactivated.

Kit source [`gnb-pdusession-nas-pdu-optional.patch`](../ran/oai/patches/gnb-pdusession-nas-pdu-optional.patch). Presented in §9.6.

Apply at the matching stage. Run the corresponding check first, as in §A.10.

```bash
# on the RAN host or source-review workstation
git -C "$OAI_DIR" apply "$KIT/ran/oai/patches/gnb-pdusession-nas-pdu-optional.patch"
```

In `ngap_gNB_handle_pdusession_setup_request()` the guard wraps only `create_byte_array()` using the optional size/buffer. Decode the setup transfer outside that guard. A PDU session carries packet data and NAS is Non-Access Stratum signalling between the core and UE.

Files and old-source anchors in diff order. Named anchors use the Git hunk context. The full surrounding lines follow.

- `openair3/NGAP/ngap_gNB_handlers.c`
  - Old line 995, `static int ngap_gNB_handle_pdusession_setup_request(sctp_assoc_t assoc_id, uint3`.

```diff
diff --git a/openair3/NGAP/ngap_gNB_handlers.c b/openair3/NGAP/ngap_gNB_handlers.c
index ddd39b2..305f70e 100644
--- a/openair3/NGAP/ngap_gNB_handlers.c
+++ b/openair3/NGAP/ngap_gNB_handlers.c
@@ -995,7 +995,10 @@ static int ngap_gNB_handle_pdusession_setup_request(sctp_assoc_t assoc_id, uint3
     // S-NSSAI
     msg->pdusession[i].nssai = decode_ngap_nssai(&item_p->s_NSSAI);
 
-    msg->pdusession[i].nas_pdu = create_byte_array(item_p->pDUSessionNAS_PDU->size, item_p->pDUSessionNAS_PDU->buf);
+    // PDU Session NAS-PDU is optional (TS 38.413 9.2.1.1), e.g. absent when the SMF re-activates the user plane
+    if (item_p->pDUSessionNAS_PDU) {
+      msg->pdusession[i].nas_pdu = create_byte_array(item_p->pDUSessionNAS_PDU->size, item_p->pDUSessionNAS_PDU->buf);
+    }
     bool ret = decodePDUSessionResourceSetup(&msg->pdusession[i].pdusessionTransfer, item_p->pDUSessionResourceSetupRequestTransfer);
     if (!ret) {
       NGAP_ERROR("Failed to decode pDUSessionResourceSetupRequestTransfer in NG Setup Request\n");
```

### A.4.6 `gnb-pdusession-modify-qos-flows.patch`

Handle media flow add, update and release across the core-to-gNB session procedure and radio bearer. Encode the actual response and preserve packet framing.

Kit source [`gnb-pdusession-modify-qos-flows.patch`](../ran/oai/patches/gnb-pdusession-modify-qos-flows.patch). Presented in §§9.7 and 9.11.

Apply at the matching stage. Run the corresponding check first, as in §A.10.

```bash
# on the RAN host or source-review workstation
git -C "$OAI_DIR" apply "$KIT/ran/oai/patches/gnb-pdusession-modify-qos-flows.patch"
```

QoS means Quality of Service. QFI is the flow identifier and DRB the Data Radio Bearer. The message structure carries an explicit bounded release list. The Modify decoder reads transfer independent of NAS, preserves existing session fields and records only successful QFIs. In the encoder keep the ASN.1 list helper allocation and allocate the optional response list only for positive count. Setup maps all flow entries to the same existing DRB. The SDAP (Service Data Adaptation Protocol) role lookup tests the exact QFI first and then another flow on the same DRB, where header presence is configured. See §9.7 for the dependent field-by-field walk. The D9 uplink default-QFI limitation remains open.

Files and old-source anchors in diff order. Named anchors use the Git hunk context. The full surrounding lines follow.

- `openair2/COMMON/ngap_messages_types.h`
  - Old line 204, `typedef struct {`.
- `openair2/LAYER2/nr_pdcp/cucp_cuup_handler.c`
  - Old line 192, `void e1_bearer_context_setup(const e1ap_bearer_setup_req_t *req)`.
- `openair2/RRC/NR/nr_rrc_defs.h`
  - Old line 121, `typedef struct pdu_session_param_s {`.
- `openair2/RRC/NR/rrc_gNB_NGAP.c`
  - Old line 427, `bool trigger_bearer_setup(gNB_RRC_INST *rrc, gNB_RRC_UE_t *UE, int n, pdusession`.
  - Old line 933, `void rrc_gNB_process_NGAP_PDUSESSION_SETUP_REQ(MessageDef *msg_p, instance_t ins`.
  - Old line 1026, `int rrc_gNB_process_NGAP_PDUSESSION_MODIFY_REQ(const ngap_pdusession_modify_req_`.
  - Old line 1081, `int rrc_gNB_send_NGAP_PDUSESSION_MODIFY_RESP(gNB_RRC_INST *rrc, gNB_RRC_UE_t *UE`.
- `openair2/RRC/NR/rrc_gNB_radio_bearers.c`
  - Old line 73, `nr_rrc_qos_t *add_qos(seq_arr_t *qos, const pdusession_level_qos_parameter_t *in`.
- `openair2/SDAP/nr_sdap/nr_sdap_entity.c`
  - Old line 78, `void nr_pdcp_submit_sdap_ctrl_pdu(ue_id_t ue_id, int sdap_ctrl_pdu_drb, nr_sdap_`.
  - Old line 105, `static bool nr_sdap_tx_entity(nr_sdap_entity_t *entity,`.
  - Old line 219, `static void nr_sdap_rx_entity(nr_sdap_entity_t *entity,`.
- `openair3/NGAP/ngap_gNB_handlers.c`
  - Old line 1172, `static bool decodePDUSessionResourceModify(pdusession_transfer_t *out, const OCT`.
  - Old line 1179, `static bool decodePDUSessionResourceModify(pdusession_transfer_t *out, const OCT`.
  - Old line 1267, `static int ngap_gNB_handle_pdusession_modify_request(sctp_assoc_t assoc_id, uint`.
- `openair3/NGAP/ngap_gNB_pdu_session_management.c`
  - Old line 210, `int ngap_gNB_pdusession_modify_resp(instance_t instance, ngap_pdusession_modify_`.
  - Old line 239, `int ngap_gNB_pdusession_modify_resp(instance_t instance, ngap_pdusession_modify_`.
- `openair3/NGAP/ngap_msg_includes.h`
  - Old line 86.

```diff
diff --git a/openair2/COMMON/ngap_messages_types.h b/openair2/COMMON/ngap_messages_types.h
index 85d61bb..107b449 100644
--- a/openair2/COMMON/ngap_messages_types.h
+++ b/openair2/COMMON/ngap_messages_types.h
@@ -204,6 +204,9 @@ typedef struct {
   pdu_session_type_t pdu_session_type;
   // UPF endpoint of the NG-U (N3) transport bearer
   gtpu_tunnel_t n3_incoming;
+  // QoS Flow to Release List (PDU Session Resource Modify Request Transfer only)
+  uint8_t nb_qos_release;
+  uint8_t qos_release[MAX_QOS_FLOWS];
 } pdusession_transfer_t;
 
 typedef enum pdusession_qosflow_mapping_ind_e{
diff --git a/openair2/LAYER2/nr_pdcp/cucp_cuup_handler.c b/openair2/LAYER2/nr_pdcp/cucp_cuup_handler.c
index 2789390..1d254e9 100644
--- a/openair2/LAYER2/nr_pdcp/cucp_cuup_handler.c
+++ b/openair2/LAYER2/nr_pdcp/cucp_cuup_handler.c
@@ -192,7 +192,12 @@ void e1_bearer_context_setup(const e1ap_bearer_setup_req_t *req)
     AssertFatal(req_pdu->numDRB2Setup == 1, "can only handle one DRB per PDU session\n");
     resp_pdu->numDRBSetup = req_pdu->numDRB2Setup;
     const DRB_nGRAN_to_setup_t *req_drb = &req_pdu->DRBnGRanList[0];
-    AssertFatal(req_drb->numQosFlow2Setup == 1, "can only handle one QoS Flow per DRB\n");
+    // several QoS flows (e.g. IMS signalling + voice) can be multiplexed on the DRB: SDAP maps them all,
+    // uplink GTP-U is marked with the first (default) flow's QFI
+    AssertFatal(req_drb->numQosFlow2Setup >= 1 && req_drb->numQosFlow2Setup <= MAX_QOS_FLOWS,
+                "invalid number of QoS Flows %d for DRB %ld\n",
+                req_drb->numQosFlow2Setup,
+                req_drb->id);
     DRB_nGRAN_setup_t *resp_drb = &resp_pdu->DRBnGRanList[0];
     resp_drb->id = req_drb->id;
     resp_drb->numQosFlowSetup = req_drb->numQosFlow2Setup;
diff --git a/openair2/RRC/NR/nr_rrc_defs.h b/openair2/RRC/NR/nr_rrc_defs.h
index e9d016a..50ae04e 100644
--- a/openair2/RRC/NR/nr_rrc_defs.h
+++ b/openair2/RRC/NR/nr_rrc_defs.h
@@ -121,6 +121,9 @@ typedef struct pdu_session_param_s {
   pdu_session_status_t status;
   uint8_t xid; // transaction_id
   ngap_cause_t cause;
+  // QFIs added/modified by the ongoing PDU Session Resource Modify, reported in its response
+  uint8_t nb_qos_mod;
+  uint8_t qos_mod[MAX_QOS_FLOWS];
 } rrc_pdu_session_param_t;
 
 typedef struct drb_s {
diff --git a/openair2/RRC/NR/rrc_gNB_NGAP.c b/openair2/RRC/NR/rrc_gNB_NGAP.c
index 76a96aa..3b7db4c 100644
--- a/openair2/RRC/NR/rrc_gNB_NGAP.c
+++ b/openair2/RRC/NR/rrc_gNB_NGAP.c
@@ -427,9 +427,11 @@ bool trigger_bearer_setup(gNB_RRC_INST *rrc, gNB_RRC_UE_t *UE, int n, pdusession
         LOG_E(NR_RRC, "UE %d: failed to add DRB for PDU session ID %d\n", UE->rrc_ue_id, session->pdusession_id);
         return false;
       }
-      DevAssert(seq_arr_size(&pduSession->param.qos) == 1);
-      nr_rrc_qos_t *qos = (nr_rrc_qos_t *)seq_arr_at(&pduSession->param.qos, 0);
-      qos->drb_id = rrc_drb->drb_id; // map DRB to QFI
+      DevAssert(seq_arr_size(&pduSession->param.qos) > 0);
+      // map all QoS flows of the PDU session to its single DRB
+      FOR_EACH_SEQ_ARR(nr_rrc_qos_t *, qos, &pduSession->param.qos) {
+        qos->drb_id = rrc_drb->drb_id;
+      }
       LOG_I(NR_RRC, "UE %d: added DRB %d for PDU session ID %d\n", UE->rrc_ue_id, rrc_drb->drb_id, rrc_drb->pdusession_id);
       pdu->DRBnGRanList[0] = fill_e1_drb_to_setup(rrc_drb, session, rrc->configuration.um_on_default_drb, UE->redcap_cap);
     }
@@ -933,34 +935,70 @@ void rrc_gNB_process_NGAP_PDUSESSION_SETUP_REQ(MessageDef *msg_p, instance_t ins
   }
 }
 
-/** @brief Update existing QoS Flow mapped in the UE context */
-static void nr_rrc_update_qos(seq_arr_t *list, const int nb_qos, const pdusession_level_qos_parameter_t *in_qos)
+/** @brief DRB carrying the QoS flows of PDU @param session (one DRB per PDU session), 0 if none */
+static int nr_rrc_get_pdusession_drb(gNB_RRC_UE_t *UE, const pdusession_t *session)
 {
-  DevAssert(nb_qos == 1);
-  DevAssert(nb_qos < MAX_QOS_FLOWS);
-  for (uint8_t i = 0; i < nb_qos; ++i) {
-    nr_rrc_qos_t *qos = find_qos(list, in_qos[i].qfi);
+  FOR_EACH_SEQ_ARR(nr_rrc_qos_t *, qos, &session->qos) {
+    if (qos->drb_id > 0)
+      return qos->drb_id;
+  }
+  FOR_EACH_SEQ_ARR(drb_t *, drb, &UE->drbs) {
+    if (drb->pdusession_id == session->pdusession_id)
+      return drb->drb_id;
+  }
+  return 0;
+}
+
+/** @brief Add, update and release the QoS flows of a PDU session as requested by a PDU Session Resource Modify.
+ *  New flows (e.g. 5QI 1/2 for an IMS call) are mapped to the existing DRB of the PDU session.
+ *  The added/modified QFIs are remembered in @param session to be reported in the Modify Response. */
+static void nr_rrc_update_qos(gNB_RRC_UE_t *UE, rrc_pdu_session_param_t *session, const pdusession_transfer_t *in)
+{
+  seq_arr_t *list = &session->param.qos;
+  DevAssert(in->nb_qos <= MAX_QOS_FLOWS);
+  session->nb_qos_mod = 0;
+  for (uint8_t i = 0; i < in->nb_qos; ++i) {
+    nr_rrc_qos_t *qos = find_qos(list, in->qos[i].qfi);
     if (qos) {
-      AssertFatal(qos->qos.qfi == in_qos[i].qfi, "QoS Flow to modify must match existing one");
-      LOG_I(NR_RRC, "Updating QoS for QFI=%d\n", in_qos[i].qfi);
-      qos->qos = in_qos[i];
+      LOG_I(NR_RRC, "Updating QoS for QFI=%d (5QI %lu)\n", in->qos[i].qfi, in->qos[i].fiveQI);
+      qos->qos = in->qos[i];
     } else {
-      LOG_E(NR_RRC, "Failed to update QoS for QFI=%d: QoS flow not found\n", in_qos[i].qfi);
+      const int drb_id = nr_rrc_get_pdusession_drb(UE, &session->param);
+      qos = add_qos(list, &in->qos[i]);
+      if (!qos) {
+        LOG_E(NR_RRC, "Failed to add QoS flow QFI=%d to PDU session %d\n", in->qos[i].qfi, session->param.pdusession_id);
+        continue;
+      }
+      qos->drb_id = drb_id;
+      LOG_I(NR_RRC,
+            "Added QoS flow QFI=%d (5QI %lu) to PDU session %d, mapped to DRB %d\n",
+            in->qos[i].qfi,
+            in->qos[i].fiveQI,
+            session->param.pdusession_id,
+            drb_id);
+    }
+    session->qos_mod[session->nb_qos_mod++] = in->qos[i].qfi;
+  }
+  for (uint8_t i = 0; i < in->nb_qos_release; ++i) {
+    nr_rrc_qos_t *qos = find_qos(list, in->qos_release[i]);
+    if (!qos) {
+      LOG_W(NR_RRC, "QoS flow QFI=%d to release not found in PDU session %d\n", in->qos_release[i], session->param.pdusession_id);
+      continue;
     }
+    LOG_I(NR_RRC, "Releasing QoS flow QFI=%d of PDU session %d\n", in->qos_release[i], session->param.pdusession_id);
+    seq_arr_erase(list, qos);
   }
 }
 
-/** @brief Update stored pdusession_t in list from NGAP PDU Session Resource item */
-static void nr_rrc_update_pdusession(pdusession_t *dst, const pdusession_resource_item_t *src)
+/** @brief Update stored PDU session from NGAP PDU Session Resource Modify item.
+ *  The Modify Request Transfer carries no session type, N3 tunnel or S-NSSAI: keep the stored ones. */
+static void nr_rrc_update_pdusession(gNB_RRC_UE_t *UE, rrc_pdu_session_param_t *session, const pdusession_resource_item_t *src)
 {
-  dst->pdusession_id = src->pdusession_id;
+  pdusession_t *dst = &session->param;
+  free_byte_array(dst->nas_pdu);
   dst->nas_pdu = src->nas_pdu;
-  dst->pdu_session_type = src->pdusessionTransfer.pdu_session_type;
-  dst->n3_incoming = src->pdusessionTransfer.n3_incoming;
-  dst->nssai = src->nssai;
   DevAssert(dst->qos.data); // QoS list has to be initialized at this stage
-  // Update QoS flow
-  nr_rrc_update_qos(&dst->qos, src->pdusessionTransfer.nb_qos, src->pdusessionTransfer.qos);
+  nr_rrc_update_qos(UE, session, &src->pdusessionTransfer);
 }
 
 //------------------------------------------------------------------------------
@@ -1026,7 +1064,7 @@ int rrc_gNB_process_NGAP_PDUSESSION_MODIFY_REQ(const ngap_pdusession_modify_req_
       all_failed = false;
       session->status = PDU_SESSION_STATUS_NEW;
       session->cause.type = NGAP_CAUSE_NOTHING;
-      nr_rrc_update_pdusession(&session->param, sessMod);
+      nr_rrc_update_pdusession(UE, session, sessMod);
     }
   }
 
@@ -1081,12 +1119,13 @@ int rrc_gNB_send_NGAP_PDUSESSION_MODIFY_RESP(gNB_RRC_INST *rrc, gNB_RRC_UE_t *UE
       DevAssert(resp->nb_of_pdusessions <= NGAP_MAX_PDU_SESSION);
       pdusession_modify_t *p = &resp->pdusessions[resp->nb_of_pdusessions++];
       p->pdusession_id = session->param.pdusession_id;
-      FOR_EACH_SEQ_ARR(nr_rrc_qos_t *, qos_session, &session->param.qos) {
+      // report only the QoS flows added/modified by this request: the SMF forwards downlink for each
+      // listed QFI, and treats a response without QoS Flow Add or Modify Response List as a release
+      for (int q = 0; q < session->nb_qos_mod; q++) {
         DevAssert(p->nb_of_qos_flow < MAX_QOS_FLOWS);
-        qos_flow_addmod_response_item_t *q = &p->qos[p->nb_of_qos_flow++];
-        q->qfi = qos_session->qos.qfi;
+        p->qos[p->nb_of_qos_flow++].qfi = session->qos_mod[q];
       }
-      p->pdusession_id = session->param.pdusession_id;
+      session->nb_qos_mod = 0;
     } else if ((session->status == PDU_SESSION_STATUS_NEW) || (session->status == PDU_SESSION_STATUS_ESTABLISHED)) {
       LOG_D(NR_RRC, "PDU SESSION is NEW or already ESTABLISHED\n");
     } else if (session->status == PDU_SESSION_STATUS_FAILED) {
diff --git a/openair2/RRC/NR/rrc_gNB_radio_bearers.c b/openair2/RRC/NR/rrc_gNB_radio_bearers.c
index c636e9e..6cd00dd 100644
--- a/openair2/RRC/NR/rrc_gNB_radio_bearers.c
+++ b/openair2/RRC/NR/rrc_gNB_radio_bearers.c
@@ -73,9 +73,7 @@ nr_rrc_qos_t *add_qos(seq_arr_t *qos, const pdusession_level_qos_parameter_t *in
   DevAssert(added);
   LOG_I(NR_RRC, "Added QoS flow with qfi=%d, total number of QoS flows = %ld\n", in->qfi, seq_arr_size(qos));
 
-  // Only one QoS flow is supported
-  AssertFatal(seq_arr_size(qos) == 1, "only 1 Qos flow supported\n");
-
+  // Multiple QoS flows of a PDU session (e.g. IMS signalling + voice) are multiplexed on its single DRB
   return added;
 }
 
diff --git a/openair2/SDAP/nr_sdap/nr_sdap_entity.c b/openair2/SDAP/nr_sdap/nr_sdap_entity.c
index 266fff1..d2dd2e5 100644
--- a/openair2/SDAP/nr_sdap/nr_sdap_entity.c
+++ b/openair2/SDAP/nr_sdap/nr_sdap_entity.c
@@ -78,6 +78,21 @@ void nr_pdcp_submit_sdap_ctrl_pdu(ue_id_t ue_id, int sdap_ctrl_pdu_drb, nr_sdap_
   return;
 }
 
+/** @brief SDAP header role (SDAP_UL/DL_TX/RX bits) of @param qfi carried on DRB @param drb_id.
+ *  The presence of the SDAP header is configured per DRB (TS 38.331 SDAP-Config), not per QoS flow:
+ *  a QoS flow that has no mapping rule in this entity (e.g. a 5QI 1 voice flow added by a PDU Session
+ *  Resource Modify and carried on the default DRB) uses the role of the QoS flows mapped to that DRB. */
+static int nr_sdap_get_role(const nr_sdap_entity_t *entity, uint8_t qfi, int drb_id)
+{
+  if (entity->qfi2drb_table[qfi].drb_id == drb_id && entity->qfi2drb_table[qfi].entity_role)
+    return entity->qfi2drb_table[qfi].entity_role;
+  for (int q = 0; q < SDAP_MAX_QFI; q++) {
+    if (entity->qfi2drb_table[q].drb_id == drb_id && entity->qfi2drb_table[q].entity_role)
+      return entity->qfi2drb_table[q].entity_role;
+  }
+  return 0;
+}
+
 static bool nr_sdap_tx_entity(nr_sdap_entity_t *entity,
                               protocol_ctxt_t *ctxt_p,
                               const srb_flag_t srb_flag,
@@ -105,8 +120,9 @@ static bool nr_sdap_tx_entity(nr_sdap_entity_t *entity,
   int drb_id = entity->qfi2drb_map(entity, qfi);
 
   if (drb_id != SDAP_MAP_RULE_EMPTY) {
-    sdap_ul_tx = entity->qfi2drb_table[qfi].entity_role & SDAP_UL_TX; // UE TX entity
-    sdap_dl_tx = entity->qfi2drb_table[qfi].entity_role & SDAP_DL_TX; // gNB TX entity
+    const int role = nr_sdap_get_role(entity, qfi, drb_id);
+    sdap_ul_tx = role & SDAP_UL_TX; // UE TX entity
+    sdap_dl_tx = role & SDAP_DL_TX; // gNB TX entity
     LOG_D(SDAP, "TX - QFI: %u is mapped to DRB ID: %d\n", qfi, entity->qfi2drb_table[qfi].drb_id);
   } else {
     LOG_E(SDAP, "QFI %u not mapped to any DRB - dropping SDU of size %d\n", qfi, sdu_buffer_size);
@@ -219,9 +235,10 @@ static void nr_sdap_rx_entity(nr_sdap_entity_t *entity,
       LOG_E(SDAP, "Invalid QFI %d received in SDAP header\n", qfi);
       return;
     }
-    // Fetch entity role from the qfi2drb_table
-    sdap_ul_rx = entity->qfi2drb_table[qfi].entity_role & SDAP_UL_RX; // gNB RX entity
-    sdap_dl_rx = entity->qfi2drb_table[qfi].entity_role & SDAP_DL_RX; // UE RX entity
+    // Fetch entity role of the DRB the PDU was received on (header presence is per DRB)
+    const int role = nr_sdap_get_role(entity, qfi, pdcp_entity);
+    sdap_ul_rx = role & SDAP_UL_RX; // gNB RX entity
+    sdap_dl_rx = role & SDAP_DL_RX; // UE RX entity
   }
 
 
diff --git a/openair3/NGAP/ngap_gNB_handlers.c b/openair3/NGAP/ngap_gNB_handlers.c
index ddd39b2..f0f1b3f 100644
--- a/openair3/NGAP/ngap_gNB_handlers.c
+++ b/openair3/NGAP/ngap_gNB_handlers.c
@@ -1172,6 +1175,7 @@ static bool decodePDUSessionResourceModify(pdusession_transfer_t *out, const OCT
         /* optional QosFlowAddOrModifyRequestList */
       case NGAP_ProtocolIE_ID_id_QosFlowAddOrModifyRequestList:
         out->nb_qos = pdusessionTransfer_ies->value.choice.QosFlowAddOrModifyRequestList.list.count;
+        DevAssert(out->nb_qos <= MAX_QOS_FLOWS);
         for (int i = 0; i < out->nb_qos; i++) {
           NGAP_QosFlowAddOrModifyRequestItem_t *item =
               pdusessionTransfer_ies->value.choice.QosFlowAddOrModifyRequestList.list.array[i];
@@ -1179,9 +1183,20 @@ static bool decodePDUSessionResourceModify(pdusession_transfer_t *out, const OCT
         }
         break;
 
+        /* optional QosFlowToReleaseList, e.g. when a voice/video flow ends */
+      case NGAP_ProtocolIE_ID_id_QosFlowToReleaseList:
+        out->nb_qos_release = pdusessionTransfer_ies->value.choice.QosFlowListWithCause.list.count;
+        DevAssert(out->nb_qos_release <= MAX_QOS_FLOWS);
+        for (int i = 0; i < out->nb_qos_release; i++) {
+          NGAP_QosFlowWithCauseItem_t *item = pdusessionTransfer_ies->value.choice.QosFlowListWithCause.list.array[i];
+          out->qos_release[i] = item->qosFlowIdentifier;
+        }
+        break;
+
       default:
-        LOG_E(NR_RRC, "Unhandled optional IE %ld\n", pdusessionTransfer_ies->id);
-        return false;
+        // other optional IEs (e.g. PDU Session AMBR) are not supported, but must not fail the whole request
+        LOG_W(NR_RRC, "Ignoring unsupported optional IE %ld in PDUSessionResourceModifyRequestTransfer\n", pdusessionTransfer_ies->id);
+        break;
     }
   }
   ASN_STRUCT_FREE(asn_DEF_NGAP_PDUSessionResourceModifyRequestTransfer, pdusessionTransfer);
@@ -1267,16 +1282,12 @@ static int ngap_gNB_handle_pdusession_modify_request(sctp_assoc_t assoc_id, uint
 
     msg->pdusession[i].pdusession_id = item_p->pDUSessionID;
 
-    // check for the NAS PDU
-    if (item_p->nAS_PDU != NULL && item_p->nAS_PDU->size > 0) {
+    // the NAS PDU is optional (TS 38.413 9.2.1.3), the transfer is always present
+    if (item_p->nAS_PDU != NULL && item_p->nAS_PDU->size > 0)
       msg->pdusession[i].nas_pdu = create_byte_array(item_p->nAS_PDU->size, item_p->nAS_PDU->buf);
-      if (!decodePDUSessionResourceModify(&msg->pdusession[i].pdusessionTransfer, item_p->pDUSessionResourceModifyRequestTransfer)) {
-        NGAP_ERROR("Failed to decode pDUSessionResourceModifyRequestTransfer\n");
-        return -1;
-      }
-    } else {
-      LOG_W(NGAP, "received pdu session modify with void content for UE %u, pdu session %lu\n", msg->gNB_ue_ngap_id, item_p->pDUSessionID);
-      continue;
+    if (!decodePDUSessionResourceModify(&msg->pdusession[i].pdusessionTransfer, item_p->pDUSessionResourceModifyRequestTransfer)) {
+      NGAP_ERROR("Failed to decode pDUSessionResourceModifyRequestTransfer\n");
+      return -1;
     }
   }
   itti_send_msg_to_task(TASK_RRC_GNB, ue_desc_p->gNB_instance->instance, message_p);
diff --git a/openair3/NGAP/ngap_gNB_pdu_session_management.c b/openair3/NGAP/ngap_gNB_pdu_session_management.c
index 7f4ec2d..f9c8ad8 100644
--- a/openair3/NGAP/ngap_gNB_pdu_session_management.c
+++ b/openair3/NGAP/ngap_gNB_pdu_session_management.c
@@ -210,13 +210,13 @@ int ngap_gNB_pdusession_modify_resp(instance_t instance, ngap_pdusession_modify_
   NGAP_PDUSessionResourceModifyResponse_t *out = &head->value.choice.PDUSessionResourceModifyResponse;
   /* mandatory */
   {
+    // asn1cSequenceAdd() already allocates and appends the IE: a second calloc+add left an empty IE
+    // in the list, which made the whole PDU Session Resource Modify Response fail to encode
     asn1cSequenceAdd(out->protocolIEs.list, NGAP_PDUSessionResourceModifyResponseIEs_t, ie);
-    ie = (NGAP_PDUSessionResourceModifyResponseIEs_t *)calloc(1, sizeof(NGAP_PDUSessionResourceModifyResponseIEs_t));
     ie->id = NGAP_ProtocolIE_ID_id_AMF_UE_NGAP_ID;
     ie->criticality = NGAP_Criticality_ignore;
     ie->value.present = NGAP_PDUSessionResourceModifyResponseIEs__value_PR_AMF_UE_NGAP_ID;
     asn_uint642INTEGER(&ie->value.choice.AMF_UE_NGAP_ID, pdusession_modify_resp_p->amf_ue_ngap_id);
-    asn1cSeqAdd(&out->protocolIEs.list, ie);
   }
   /* mandatory */
   {
@@ -239,11 +239,13 @@ int ngap_gNB_pdusession_modify_resp(instance_t instance, ngap_pdusession_modify_
       item->pDUSessionID = pdusession_modify_resp_p->pdusessions[i].pdusession_id;
 
       NGAP_PDUSessionResourceModifyResponseTransfer_t transfer = {0};
-      asn1cCalloc(transfer.qosFlowAddOrModifyResponseList, tmp);
-
-      for (int qos_flow_index = 0; qos_flow_index < pdusession_modify_resp_p->pdusessions[i].nb_of_qos_flow; qos_flow_index++) {
-        asn1cSequenceAdd(tmp->list, NGAP_QosFlowAddOrModifyResponseItem_t, qos);
-        qos->qosFlowIdentifier = pdusession_modify_resp_p->pdusessions[i].qos[qos_flow_index].qfi;
+      // the list has SIZE(1..maxnoofQosFlows): omit it when no QoS flow was added/modified (e.g. release only)
+      if (pdusession_modify_resp_p->pdusessions[i].nb_of_qos_flow > 0) {
+        asn1cCalloc(transfer.qosFlowAddOrModifyResponseList, tmp);
+        for (int qos_flow_index = 0; qos_flow_index < pdusession_modify_resp_p->pdusessions[i].nb_of_qos_flow; qos_flow_index++) {
+          asn1cSequenceAdd(tmp->list, NGAP_QosFlowAddOrModifyResponseItem_t, qos);
+          qos->qosFlowIdentifier = pdusession_modify_resp_p->pdusessions[i].qos[qos_flow_index].qfi;
+        }
       }
       asn_encode_to_new_buffer_result_t res = {0};
       res = asn_encode_to_new_buffer(NULL,
diff --git a/openair3/NGAP/ngap_msg_includes.h b/openair3/NGAP/ngap_msg_includes.h
index 911461e..2da290a 100644
--- a/openair3/NGAP/ngap_msg_includes.h
+++ b/openair3/NGAP/ngap_msg_includes.h
@@ -86,6 +86,7 @@
 #include "NGAP_Dynamic5QIDescriptor.h"
 #include "NGAP_PDUSessionResourceModifyRequestTransfer.h"
 #include "NGAP_QosFlowAddOrModifyRequestItem.h"
+#include "NGAP_QosFlowWithCauseItem.h"
 #include "NGAP_PDUSessionResourceItemHORqd.h"
 #include "NGAP_PDUSessionResourceInformationItem.h"
 #include "NGAP_QosFlowInformationItem.h"
```

### A.4.7 `ch04-build-helper.patch`

Allow the dependency helper to accept Ubuntu 26.04. Build and runtime behaviour otherwise follow the same code paths.

Kit source [`ch04-build-helper.patch`](../book/tools/ch04-build-helper.patch). Presented in §§4.3–4.4.

Apply at the matching stage. Run the corresponding check first, as in §A.10.

```bash
# on the RAN host or source-review workstation
git -C "$OAI_DIR" apply "$KIT/book/tools/ch04-build-helper.patch"
```

The distribution case arm is inside `check_supported_distribution()`. The kit smaller-route command edits that one arm with `sed`; this book patch reproduces it for a review rehearsal.

Files and old-source anchors in diff order. Named anchors use the Git hunk context. The full surrounding lines follow.

- `cmake_targets/tools/build_helper`
  - Old line 103, `get_distribution_release() {`.

```diff
diff --git a/cmake_targets/tools/build_helper b/cmake_targets/tools/build_helper
--- a/cmake_targets/tools/build_helper
+++ b/cmake_targets/tools/build_helper
@@ -103,7 +103,7 @@ get_distribution_release() {
 check_supported_distribution() {
     local distribution=$(get_distribution_release)
     case "$distribution" in
-        "ubuntu24.04") return 0 ;;
+        "ubuntu24.04" | "ubuntu26.04") return 0 ;;
         "ubuntu22.04") return 0 ;;
         "debian11")    return 0 ;;
         "debian12")    return 0 ;;
```

### A.4.8 Where the smaller route stops

The kit installer applies the six standalone diffs, the Chapter 4 build-helper patch, and the Msg3 fix when you supply `DEST --patches-only`. It checks each patch before applying it. Use section A.10 for the corresponding forward and reverse verification.

The SIB8 patch needs the snapshot's CMake list with `nr_ul_slicing.c`. Apply it through the snapshot route in section A.2, which supplies that context.

## A.5 Independent FlexRIC controller and monitoring patches

**What we are doing.** Apply these to the separate controller clone at the same FlexRIC pin, in the builder’s order. KPM means Key Performance Measurement, the reports consumed by the monitoring xApp.

**Why.** The deployed controller uses CMake and protocol options from §10.3/§10.5. Compiling it from a distinct checkout preserves the documented runtime boundary and its patch order.

**Before you start.** Use an independent clone at the FlexRIC pin in §A.1. The small commands below use §10.3’s default clone path.

**Steps.**

1. Follow the three patches in this order. For a fresh clone and the dry-run checks use §A.10.

**Check.** Require the controller patch-order PASS. Verify the separate controller build and protocol settings in §10.3.

**If it goes wrong.** A filter context already present usually means the clone was copied from a modified embedded agent tree.

> **With an AI agent.** Provide the next diffs and the paired source pins. Permit a disposable source-only review.
>
> ```text
> Show the monitor and controller hunk order against the clean FlexRIC pin.
> Show the actual check result, the first failing context if any, and the
> proposed files for human review before any build.
> ```
>
> The human checks the stated route and accepts the source gate above.

### A.5.1 `xapp_kpm_moni-snssai-filter.patch`

Make this KPM filter encode both the slice type and its three-octet differentiator. This lets the monitor request and compare reports for the intended slice.

Kit source [`xapp_kpm_moni-snssai-filter.patch`](../ran/oai/patches/xapp_kpm_moni-snssai-filter.patch). Presented in §10.3.

Apply at the matching stage. Run the corresponding check first, as in §A.10.

```bash
# on the RAN host or source-review workstation
(cd "$HOME/ch10-flexric" && patch --batch --forward --fuzz=0 -p0 examples/xApp/c/monitor/xapp_kpm_moni.c < "$KIT/ran/oai/patches/xapp_kpm_moni-snssai-filter.patch")
```

An S-NSSAI is Single Network Slice Selection Assistance Information. Its SST gives the slice/service type; an optional SD is the slice differentiator. The protocol has a one-octet form for a slice type alone. This patch deliberately sends four octets, using the environment or its defaults for the values. The SD assertion bounds the value to 24 bits. The apply command names the target explicitly.

Files and old-source anchors in diff order. Named anchors use the Git hunk context. The full surrounding lines follow.

- `examples/xApp/c/monitor/xapp_kpm_moni.c`
  - Old line 272.

```diff
--- examples/xApp/c/monitor/xapp_kpm_moni.c
+++ examples/xApp/c/monitor/xapp_kpm_moni.c
@@ -272,11 +272,27 @@
 
   dst.test_cond_value->octet_string_value = calloc(1, sizeof(byte_array_t));
   assert(dst.test_cond_value->octet_string_value != NULL && "Memory exhausted");
-  const size_t len_nssai = 1;
+  // O-RAN E2SM-KPM carries the S-NSSAI test condition as an OCTET STRING.
+  // A length of 1 carries the SST alone, which the OAI agent reads as
+  // "SD absent" and then matches only against UEs whose SD is 0xffffff.
+  // A length of 4 carries the SST followed by a three-byte SD, which is what
+  // a UE on an explicitly numbered slice requires.
+  // SST and SD are taken from the environment so that several slices can be
+  // monitored without rebuilding between runs.
+  const char* sst_env = getenv("KPM_SST");
+  const char* sd_env = getenv("KPM_SD");
+  const uint8_t sst = sst_env ? (uint8_t)strtoul(sst_env, NULL, 0) : (uint8_t)value;
+  const uint32_t sd = sd_env ? (uint32_t)strtoul(sd_env, NULL, 0) : 0x000001;
+  assert(sd <= 0xffffff && "SD is a 24 bit field");
+  printf("[xApp]: KPM subscription filtering on S-NSSAI (%u, 0x%06x)\n", sst, sd);
+  const size_t len_nssai = 4;
   dst.test_cond_value->octet_string_value->len = len_nssai;
   dst.test_cond_value->octet_string_value->buf = calloc(len_nssai, sizeof(uint8_t));
   assert(dst.test_cond_value->octet_string_value->buf != NULL && "Memory exhausted");
-  dst.test_cond_value->octet_string_value->buf[0] = value;
+  dst.test_cond_value->octet_string_value->buf[0] = sst;
+  dst.test_cond_value->octet_string_value->buf[1] = (uint8_t)((sd >> 16) & 0xff);
+  dst.test_cond_value->octet_string_value->buf[2] = (uint8_t)((sd >> 8) & 0xff);
+  dst.test_cond_value->octet_string_value->buf[3] = (uint8_t)(sd & 0xff);
 
   return dst;
 }
```

### A.5.2 `flexric-netlabs-ric.patch`

Add monitor configuration, runtime measurement names and rate-limited database writes. Export controller disconnect evidence that the monitoring stack can recognise.

Kit source [`flexric-netlabs-ric.patch`](../ran/ric/patches/flexric-netlabs-ric.patch). Presented in §§10.3, 10.5 and 10.11.

Apply at the matching stage. Run the corresponding check first, as in §A.10.

```bash
# on the RAN host or source-review workstation
(cd "$HOME/ch10-flexric" && patch --batch --forward --fuzz=0 -p1 < "$KIT/ran/ric/patches/flexric-netlabs-ric.patch")
```

The monitor reads `XAPP_SM_INTERVAL` and `XAPP_SMS` and supports a long-running mode. `init_kpm_meas_unit_hash_table()` initialises the lookup before attempting to open the measurement-name file and tolerates a missing file. `notification_handle_ric()` reports disconnect counts after processing association changes. In `src/xApp/db/db.c`, `write_db_xapp()` consults the new `db_skip()` interval by node and service model; callbacks still receive each report and KPM stays unthinned.

Files and old-source anchors in diff order. Named anchors use the Git hunk context. The full surrounding lines follow.

- `examples/xApp/c/monitor/xapp_gtp_mac_rlc_pdcp_moni.c`
  - Old line 27.
  - Old line 102.
  - Old line 118.
  - Old line 153.
- `examples/xApp/c/monitor/xapp_kpm_moni.c`
  - Old line 77.
- `src/ric/not_handler_ric.c`
  - Old line 2.
  - Old line 44.
- `src/xApp/db/db.c`
  - Old line 161.
  - Old line 168.

```diff
--- a/examples/xApp/c/monitor/xapp_gtp_mac_rlc_pdcp_moni.c
+++ b/examples/xApp/c/monitor/xapp_gtp_mac_rlc_pdcp_moni.c
@@ -27,6 +27,7 @@
 #include <stdlib.h>
 #include <stdio.h>
 #include <signal.h>
+#include <string.h>
 #include <time.h>
 #include <unistd.h>
 
@@ -102,6 +103,23 @@
 }
 
 
+// netLabs: the stock xApp asks for 1 ms reports and stops after XAPP_DURATION seconds.
+// XAPP_SM_INTERVAL sets the report period (the service models accept 1_ms, 2_ms, 5_ms and 10_ms) and
+// XAPP_SMS the models to subscribe to, e.g. "mac,rlc" (default: all four). XAPP_DURATION=-1 runs until stopped.
+static
+const char* sm_interval(void)
+{
+  const char* v = getenv("XAPP_SM_INTERVAL");
+  return (v != NULL && *v != '\0') ? v : "10_ms";
+}
+
+static
+bool sm_enabled(const char* name)
+{
+  const char* v = getenv("XAPP_SMS");
+  return v == NULL || *v == '\0' || strstr(v, name) != NULL;
+}
+
 int main(int argc, char *argv[])
 {
   fr_args_t args = init_fr_args(argc, argv);
@@ -118,16 +136,16 @@
   printf("Connected E2 nodes = %d\n", nodes.len);
 
   // MAC indication
-  const char* i_0 = "1_ms";
+  const char* i_0 = sm_interval();
   sm_ans_xapp_t* mac_handle = NULL;
   // RLC indication
-  const char* i_1 = "1_ms";
+  const char* i_1 = sm_interval();
   sm_ans_xapp_t* rlc_handle = NULL;
   // PDCP indication
-  const char* i_2 = "1_ms";
+  const char* i_2 = sm_interval();
   sm_ans_xapp_t* pdcp_handle = NULL;
   // GTP indication
-  const char* i_3 = "1_ms";
+  const char* i_3 = sm_interval();
   sm_ans_xapp_t* gtp_handle = NULL;
 
 
@@ -153,17 +171,25 @@
       // sm_ans_xapp_t const a = control_sm_xapp_api(&nodes.n[i].id, 142, &wr);
       // assert(a.success == true);
 
-      mac_handle[i] = report_sm_xapp_api(&nodes.n[i].id, 142, (void*)i_0, sm_cb_mac);
-      assert(mac_handle[i].success == true);
-
-      rlc_handle[i] = report_sm_xapp_api(&nodes.n[i].id, 143, (void*)i_1, sm_cb_rlc);
-      assert(rlc_handle[i].success == true);
-
-      pdcp_handle[i] = report_sm_xapp_api(&nodes.n[i].id, 144, (void*)i_2, sm_cb_pdcp);
-      assert(pdcp_handle[i].success == true);
-
-      gtp_handle[i] = report_sm_xapp_api(&nodes.n[i].id, 148, (void*)i_3, sm_cb_gtp);
-      assert(gtp_handle[i].success == true);
+      if(sm_enabled("mac")){
+        mac_handle[i] = report_sm_xapp_api(&nodes.n[i].id, 142, (void*)i_0, sm_cb_mac);
+        assert(mac_handle[i].success == true);
+      }
+
+      if(sm_enabled("rlc")){
+        rlc_handle[i] = report_sm_xapp_api(&nodes.n[i].id, 143, (void*)i_1, sm_cb_rlc);
+        assert(rlc_handle[i].success == true);
+      }
+
+      if(sm_enabled("pdcp")){
+        pdcp_handle[i] = report_sm_xapp_api(&nodes.n[i].id, 144, (void*)i_2, sm_cb_pdcp);
+        assert(pdcp_handle[i].success == true);
+      }
+
+      if(sm_enabled("gtp")){
+        gtp_handle[i] = report_sm_xapp_api(&nodes.n[i].id, 148, (void*)i_3, sm_cb_gtp);
+        assert(gtp_handle[i].success == true);
+      }
 
     } else if(n->id.type ==  ngran_gNB_CU || n->id.type ==  ngran_gNB_CUUP){
       pdcp_handle[i] = report_sm_xapp_api(&nodes.n[i].id, 144, (void*)i_2, sm_cb_pdcp);
--- a/examples/xApp/c/monitor/xapp_kpm_moni.c
+++ b/examples/xApp/c/monitor/xapp_kpm_moni.c
@@ -77,14 +77,19 @@
 static
 void init_kpm_meas_unit_hash_table(void)
 {
-  FILE *fp = fopen(KPM_MEAS_LIST, "r");
+  // netLabs: the compiled-in path points into the build tree; the cluster build runs from another directory.
+  // The table is initialised before the file is opened so a missing list only costs the unit names.
+  assoc_ht_open_init(&ht, sizeof(char*), cmp_str, free_str, hash_func);
+  const char* meas_list = getenv("KPM_MEAS_LIST");
+  if (meas_list == NULL || *meas_list == '\0')
+    meas_list = KPM_MEAS_LIST;
+  FILE *fp = fopen(meas_list, "r");
   if (!fp) {
-    printf("Cannot open the file \"%s\".\n", KPM_MEAS_LIST);
+    printf("Cannot open the file \"%s\".\n", meas_list);
     perror("Error");
     return;
   }
 
-  assoc_ht_open_init(&ht, sizeof(char*), cmp_str, free_str, hash_func);
   char line[128];
   while (fgets(line, sizeof(line), fp)) {
     char *col1, *col2;
--- a/src/ric/not_handler_ric.c
+++ b/src/ric/not_handler_ric.c
@@ -2,6 +2,7 @@
 
 #include <assert.h>
 #include <stdbool.h>
+#include <stdio.h>
 
 #include "e2_node.h"
 
@@ -44,6 +45,9 @@
   // seq_erase_free(&ric->conn_e2_nodes, it, it_next, free_e2_node_void);
   // Therefore, this nasty solution adopted
   e2_node_t *n = (e2_node_t *)it;
+  // netLabs: the cloud exporter follows this line to know when a cell has left the RIC
+  printf("[E2AP]: E2 node disconnected Node ID %d\n", id->nb_id.nb_id);
+  fflush(stdout);
   free_e2_node(n);
 
   void* it_next = seq_next(&ric->conn_e2_nodes, it);
--- a/src/xApp/db/db.c
+++ b/src/xApp/db/db.c
@@ -161,6 +161,52 @@
   close_db_gen(db->handler);  
 }
 
+// netLabs: the MAC, RLC, PDCP and GTP models report every 1 to 10 ms, which would write 100 rows per second and UE.
+// Keep one report per node and model every XAPP_DB_PERIOD_MS (default 1000; 0 keeps all). The xApp callbacks still
+// see every indication, and KPM (once a second already) is never thinned.
+static
+bool db_skip(global_e2_node_id_t const* id, sm_ag_if_rd_t const* rd)
+{
+  enum { SLOTS = 64 };
+  static pthread_mutex_t mtx = PTHREAD_MUTEX_INITIALIZER;
+  static struct { uint32_t nb_id; int type; int64_t t_us; } last[SLOTS];
+  static int64_t period_us = -1;
+
+  int const type = (int)rd->ind.type;
+  if(type != MAC_STATS_V0 && type != RLC_STATS_V0 && type != PDCP_STATS_V0 && type != GTP_STATS_V0)
+    return false;
+
+  bool skip = false;
+  pthread_mutex_lock(&mtx);
+  if(period_us < 0){
+    const char* e = getenv("XAPP_DB_PERIOD_MS");
+    period_us = (e != NULL && *e != '\0') ? (int64_t)atoll(e) * 1000 : 1000000;
+  }
+  if(period_us > 0){
+    int64_t const now = time_now_us();
+    int found = -1;
+    int unused = -1;
+    for(int i = 0; i < SLOTS; ++i){
+      if(last[i].t_us == 0){
+        if(unused < 0) unused = i;
+      } else if(last[i].nb_id == (uint32_t)id->nb_id.nb_id && last[i].type == type){
+        found = i;
+        break;
+      }
+    }
+    if(found >= 0){
+      skip = now - last[found].t_us < period_us;
+      if(!skip) last[found].t_us = now;
+    } else if(unused >= 0){
+      last[unused].nb_id = (uint32_t)id->nb_id.nb_id;
+      last[unused].type = type;
+      last[unused].t_us = now;
+    }
+  }
+  pthread_mutex_unlock(&mtx);
+  return skip;
+}
+
 void write_db_xapp(db_xapp_t* db, global_e2_node_id_t const* id, sm_ag_if_rd_t const* rd)
 {
   assert(db != NULL);
@@ -168,6 +214,9 @@
   assert(id != NULL);
   assert(rd->type == INDICATION_MSG_AGENT_IF_ANS_V0);
 
+  if(db_skip(id, rd))
+    return;
+
   e2_node_ag_if_t d = { .rd = cp_sm_ag_if_rd(rd) ,
                         .id = cp_global_e2_node_id(id) };
 
```

### A.5.3 `flexric-ric-e2-node-replace.patch`

Replace an older E2 association when the same global radio node reconnects. Dispose of subscriptions, timers and application mappings that belonged to the old association so fresh reports can attach to the current one.

Kit source [`flexric-ric-e2-node-replace.patch`](../ran/ric/patches/flexric-ric-e2-node-replace.patch). Presented in §§10.3, 10.5 and 10.11.

Apply at the matching stage. Run the corresponding check first, as in §A.10.

```bash
# on the RAN host or source-review workstation
(cd "$HOME/ch10-flexric" && patch --batch --forward --fuzz=0 -p1 < "$KIT/ran/ric/patches/flexric-ric-e2-node-replace.patch")
```

The identity comparison in `eq_global_e2_node_id_e2_node_ric()` checks the whole node identity through the common comparator. In `e2ap_handle_setup_request_ric()`, lookup precedes replacement. Endpoint and registry changes detach old resources. E42/iApp maps retain the associations needed for owned cleanup, guard removal against already-missing state and avoid applying old responses to the replacement. See §10.3 for the deletion-race path and §10.11 for the operational gate.

Files and old-source anchors in diff order. Named anchors use the Git hunk context. The full surrounding lines follow.

- `src/lib/msg_hand/reg_e2_nodes.c`
  - Old line 166.
- `src/ric/endpoint_ric.c`
  - Old line 122.
- `src/ric/iApp/e2_node_ric_id.h`
  - Old line 36.
- `src/ric/iApp/e42_iapp.c`
  - Old line 160.
  - Old line 331.
- `src/ric/iApp/e42_iapp.h`
  - Old line 97.
- `src/ric/iApp/e42_iapp_api.c`
  - Old line 94.
- `src/ric/iApp/e42_iapp_api.h`
  - Old line 47.
- `src/ric/iApp/map_ric_id.c`
  - Old line 88.
  - Old line 105.
  - Old line 147.
  - Old line 160.
  - Old line 212.
  - Old line 246.
- `src/ric/iApp/map_ric_id.h`
  - Old line 36.
  - Old line 52.
- `src/ric/iApp/msg_handler_iapp.c`
  - Old line 94.
  - Old line 117.
  - Old line 154.
  - Old line 354.
- `src/ric/iApp/msg_handler_iapp.h`
  - Old line 26.
- `src/ric/iApp/xapp_ric_id.c`
  - Old line 26.
- `src/ric/map_e2_node_sockaddr.c`
  - Old line 90.
  - Old line 133.
  - Old line 151.
- `src/ric/msg_handler_ric.c`
  - Old line 66.
  - Old line 110.
  - Old line 139.
  - Old line 155.
  - Old line 170.
  - Old line 211.
  - Old line 305.
  - Old line 334.
- `src/ric/near_ric.c`
  - Old line 256.
  - Old line 323.
  - Old line 378.
  - Old line 455.
- `src/ric/not_handler_ric.c`
  - Old line 29.
  - Old line 39.

```diff
FlexRIC 6a595d8b243601b7148f60b5cb2cec47658e58c5, after flexric-netlabs-ric.patch.
netLabs: replace repeated E2 SETUP registrations and retire stale subscriptions.
Harden late subscription/delete responses and failures, stale indications before
SM decoding, duplicate xApp deletes and competing delete confirmations. Claim a
confirmation under the request-map write lock before sending; retain only xApp
identities for dropped subscriptions not yet deleted. Guard removed pending fds
and node lookups; compare both xApp IDs. RIC side only, Debug and NDEBUG.

diff --git a/src/lib/msg_hand/reg_e2_nodes.c b/src/lib/msg_hand/reg_e2_nodes.c
--- a/src/lib/msg_hand/reg_e2_nodes.c
+++ b/src/lib/msg_hand/reg_e2_nodes.c
@@ -166,12 +166,16 @@
 
   lock_guard(&i->mtx);
 
+  // netLabs: an E2 node that sets up again (new association, RIC restart seen late, setups queued during an outage)
+  // replaces its old entry. Upstream asserted here, and in a Release (NDEBUG) RIC that meant one more entry per
+  // E2 SETUP-REQUEST: 40 copies of one gNB, and xApps that subscribed to every copy.
   if(assoc_size(&i->node_to_rf) > 0){
     void* it_node = assoc_front(&i->node_to_rf);
     void* end_node = assoc_end(&i->node_to_rf);
 
     it_node = find_if(&i->node_to_rf, it_node, end_node, id, eq_global_e2_node_id_wrapper );
-    assert(it_node == end_node && "Trying to add an already existing E2 Node");
+    if(it_node != end_node)
+      assoc_rb_tree_free_it(&i->node_to_rf, it_node);
   }
 
 //  if(it_node != end_node) {
diff --git a/src/ric/endpoint_ric.c b/src/ric/endpoint_ric.c
--- a/src/ric/endpoint_ric.c
+++ b/src/ric/endpoint_ric.c
@@ -122,6 +122,11 @@
 
   sctp_info_t s = find_map_e2_node_sad(( map_e2_node_sockaddr_t*)&ep->e2_nodes, id);
 
+  if(s.addr.sin_family == 0){
+    printf("[E2AP]: send to removed E2 node Node ID %d, ignored\n", id->nb_id.nb_id);
+    return;
+  }
+
   sctp_msg_t msg = {.ba = ba,
                     .info = s};
 
diff --git a/src/ric/iApp/e2_node_ric_id.h b/src/ric/iApp/e2_node_ric_id.h
--- a/src/ric/iApp/e2_node_ric_id.h
+++ b/src/ric/iApp/e2_node_ric_id.h
@@ -36,6 +36,7 @@
   global_e2_node_id_t e2_node_id;
   ric_gen_id_t ric_id;
   ric_request_type_e ric_req_type;
+  bool deleting; // protected by map_ric_id.rw; only the right-hand value is updated
 } e2_node_ric_id_t;
 
 e2_node_ric_id_t cp_e2_node_ric_id(e2_node_ric_id_t const* src);
diff --git a/src/ric/iApp/e42_iapp.c b/src/ric/iApp/e42_iapp.c
--- a/src/ric/iApp/e42_iapp.c
+++ b/src/ric/iApp/e42_iapp.c
@@ -160,9 +160,12 @@
   e2_node_ric_id_t* n = (e2_node_ric_id_t*)it; 
   e42_iapp_t* iapp = (e42_iapp_t*)data;
 
-  ric_subscription_delete_request_t dst = {.ric_id = n->ric_id}; 
-
-  fwd_ric_subscription_request_delete_gen(iapp->ric_if.type, &n->e2_node_id, &dst, notify_msg_iapp_api);
+  xapp_ric_id_xpct_t x = find_xapp_map_ric_id(&iapp->map_ric_id, n->ric_id.ric_req_id);
+  if(!x.has_value) return;
+  e2ap_msg_t msg = {.type = E42_RIC_SUBSCRIPTION_DELETE_REQUEST};
+  msg.u_msgs.e42_ric_sub_del_req.xapp_id = x.xapp_ric_id.xapp_id;
+  msg.u_msgs.e42_ric_sub_del_req.sdr.ric_id = x.xapp_ric_id.ric_id;
+  e2ap_handle_e42_ric_subscription_delete_request_iapp(iapp, &msg);
 }
 
 static
@@ -331,6 +334,19 @@
   rm_reg_e2_node(&i->e2_nodes,id);
 }
 
+size_t rm_e2_node_subs_iapp(e42_iapp_t* i, global_e2_node_id_t const* id)
+{
+  assert(i != NULL);
+  assert(id != NULL);
+  seq_arr_t confirm = {0};
+  seq_init(&confirm, sizeof(xapp_ric_id_t));
+  defer({ seq_free(&confirm, NULL); });
+  size_t const n = rm_node_map_ric_id(&i->map_ric_id, id, &confirm);
+  for(void* it = seq_front(&confirm); it != seq_end(&confirm); it = seq_next(&confirm, it))
+    confirm_delete_iapp(i, *(xapp_ric_id_t*)it);
+  return n;
+}
+
 void notify_msg_iapp(e42_iapp_t* iapp, e2ap_msg_t const* msg)
 {
   assert(iapp != NULL);
diff --git a/src/ric/iApp/e42_iapp.h b/src/ric/iApp/e42_iapp.h
--- a/src/ric/iApp/e42_iapp.h
+++ b/src/ric/iApp/e42_iapp.h
@@ -97,6 +97,9 @@
 
 void rm_e2_node_iapp(e42_iapp_t* i, global_e2_node_id_t* id);
 
+// netLabs: drop the xApp subscriptions to E2 node id (it set up again); returns how many
+size_t rm_e2_node_subs_iapp(e42_iapp_t* i, global_e2_node_id_t const* id);
+
 void notify_msg_iapp(e42_iapp_t* iapp, e2ap_msg_t const* msg);
 
 #undef NUM_HANDLE_MSG
diff --git a/src/ric/iApp/e42_iapp_api.c b/src/ric/iApp/e42_iapp_api.c
--- a/src/ric/iApp/e42_iapp_api.c
+++ b/src/ric/iApp/e42_iapp_api.c
@@ -94,6 +94,20 @@
   rm_e2_node_iapp(iapp, id);
 }
 
+size_t rm_e2_node_subs_iapp_api(global_e2_node_id_t const* id)
+{
+  assert(iapp != NULL);
+  assert(id != NULL);
+  return rm_e2_node_subs_iapp(iapp, id);
+}
+
+bool has_ric_subscription_iapp_api(ric_gen_id_t const* id)
+{
+  xapp_ric_id_xpct_t x = find_xapp_map_ric_id(&iapp->map_ric_id, id->ric_req_id);
+  return x.has_value && x.xapp_ric_id.ric_id.ran_func_id == id->ran_func_id
+         && x.xapp_ric_id.ric_id.ric_inst_id == id->ric_inst_id;
+}
+
 void notify_msg_iapp_api(e2ap_msg_t const* msg)
 {
   assert(iapp != NULL);
diff --git a/src/ric/iApp/e42_iapp_api.h b/src/ric/iApp/e42_iapp_api.h
--- a/src/ric/iApp/e42_iapp_api.h
+++ b/src/ric/iApp/e42_iapp_api.h
@@ -47,6 +47,11 @@
 
 void rm_e2_node_iapp_api(global_e2_node_id_t* id);
 
+// netLabs: drop the xApp subscriptions to E2 node id (it set up again); returns how many
+size_t rm_e2_node_subs_iapp_api(global_e2_node_id_t const* id);
+
+bool has_ric_subscription_iapp_api(ric_gen_id_t const* id);
+
 void notify_msg_iapp_api(e2ap_msg_t const* msg);
 
 #endif
diff --git a/src/ric/iApp/map_ric_id.c b/src/ric/iApp/map_ric_id.c
--- a/src/ric/iApp/map_ric_id.c
+++ b/src/ric/iApp/map_ric_id.c
@@ -88,6 +88,8 @@
   int rc = pthread_rwlock_init(&map->rw, &attr);
   assert(rc == 0);
 
+  seq_init(&map->dropped, sizeof(xapp_ric_id_t));
+
   size_t key_sz_1 = sizeof(e2_node_ric_id_t);
   size_t key_sz_2 = sizeof(xapp_ric_id_t); //);
 
@@ -105,6 +107,7 @@
   assert(rc == 0);
 
 
+  seq_free(&map->dropped, NULL);
   bi_map_free(&map->bimap);
 //  assoc_free(&map->tree);
 }
@@ -147,6 +150,9 @@
   it = find_if(left, it, end, node, eq_e2_node_ric_req);
   assert(it == end && "ric_req_id already in the map");
 
+  void* dropped = find_if(&map->dropped, seq_front(&map->dropped), seq_end(&map->dropped), (void*)x, eq_xapp_ric_gen_id_wrapper);
+  if(dropped != seq_end(&map->dropped))
+    seq_erase(&map->dropped, dropped, seq_next(&map->dropped, dropped));
   bi_map_insert(&map->bimap, node, sizeof(e2_node_ric_id_t), x, sizeof(xapp_ric_id_t));
 }
 
@@ -160,6 +166,13 @@
 
   // left: key1:   e2_node_ric_id_t | value: xapp_ric_id_t
   // right: key2:  xapp_ric_id_t | value: e2_node_ric_id_t  
+
+  assoc_rb_tree_t* r = &map->bimap.right;
+  if(find_if(r, assoc_front(r), assoc_end(r), ric_id, eq_xapp_ric_gen_id_wrapper) == assoc_end(r)){
+    rc = pthread_rwlock_unlock(&map->rw);
+    assert(rc == 0);
+    return;
+  }
 
   // It returns the void* of key1. the void* of the key2 is freed
   void (*free_xapp_ric_id)(void*) = NULL;
@@ -212,26 +225,86 @@
   return ans;
 }
 
-e2_node_ric_id_t find_ric_req_map_ric_id(map_ric_id_t* map, xapp_ric_id_t* x)
-{
-  assert(map != NULL);
-
-  int rc = pthread_rwlock_rdlock(&map->rw);
-  assert(rc == 0);
-
-  assoc_rb_tree_t* r = &map->bimap.right; 
-
-  void* it = assoc_front(r);
-  void* end = assoc_end(r);
-  it = find_if(r , it, end, x , eq_xapp_ric_gen_id_wrapper);
-  assert(it != end && "Not found xApp RIC ID ");
-
-  e2_node_ric_id_t const id = *(e2_node_ric_id_t*)assoc_value(r, it);
-
-  rc = pthread_rwlock_unlock(&map->rw);
-  assert(rc == 0);
-
-  return id;
+int begin_delete_map_ric_id(map_ric_id_t* map, xapp_ric_id_t const* x, e2_node_ric_id_t* node)
+{
+  int rc = pthread_rwlock_wrlock(&map->rw);
+  assert(rc == 0);
+  int ans = 0;
+  assoc_rb_tree_t* r = &map->bimap.right;
+  void* it = find_if(r, assoc_front(r), assoc_end(r), x, eq_xapp_ric_gen_id_wrapper);
+  if(it != assoc_end(r)){
+    e2_node_ric_id_t* n = assoc_value(r, it);
+    if(n->ric_req_type == SUBSCRIPTION_RIC_REQUEST_TYPE && !n->deleting){
+      n->deleting = true;
+      *node = cp_e2_node_ric_id(n);
+      ans = 1;
+    }
+  } else {
+    it = find_if(&map->dropped, seq_front(&map->dropped), seq_end(&map->dropped), (void*)x, eq_xapp_ric_gen_id_wrapper);
+    if(it != seq_end(&map->dropped)){
+      seq_erase(&map->dropped, it, seq_next(&map->dropped, it));
+      ans = 2;
+    }
+  }
+  rc = pthread_rwlock_unlock(&map->rw);
+  assert(rc == 0);
+  return ans;
+}
+
+xapp_ric_id_xpct_t take_delete_map_ric_id(map_ric_id_t* map, ric_gen_id_t const* id)
+{
+  xapp_ric_id_xpct_t ans = {0};
+  int rc = pthread_rwlock_wrlock(&map->rw);
+  assert(rc == 0);
+  e2_node_ric_id_t key = {.ric_id = *id};
+  assoc_rb_tree_t* l = &map->bimap.left;
+  void* it = find_if(l, assoc_front(l), assoc_end(l), &key, eq_e2_node_ric_req);
+  if(it != assoc_end(l)){
+    xapp_ric_id_t x = *(xapp_ric_id_t*)assoc_value(l, it);
+    assoc_rb_tree_t* r = &map->bimap.right;
+    void* ri = find_if(r, assoc_front(r), assoc_end(r), &x, eq_xapp_ric_gen_id_wrapper);
+    if(ri != assoc_end(r)){
+      e2_node_ric_id_t* n = assoc_value(r, ri);
+      if(n->deleting && eq_ric_gen_id(&n->ric_id, id)){
+        n = bi_map_extract_right(&map->bimap, &x, sizeof(x), NULL);
+        free_e2_node_ric_id(n);
+        free(n);
+        ans.has_value = true;
+        ans.xapp_ric_id = x;
+      }
+    }
+  }
+  rc = pthread_rwlock_unlock(&map->rw);
+  assert(rc == 0);
+  return ans;
+}
+
+size_t rm_node_map_ric_id(map_ric_id_t* map, global_e2_node_id_t const* id, seq_arr_t* confirm)
+{
+  int rc = pthread_rwlock_wrlock(&map->rw);
+  assert(rc == 0);
+
+  // collect first: extracting invalidates the iterators
+  assoc_rb_tree_t* right = &map->bimap.right;
+  size_t n = 0, cap = assoc_size(right);
+  xapp_ric_id_t* xs = calloc(cap > 0 ? cap : 1, sizeof(xapp_ric_id_t));
+  assert(xs != NULL && "Memory exhausted");
+  for(void* it = assoc_front(right); it != assoc_end(right); it = assoc_next(right, it)){
+    e2_node_ric_id_t const* node = assoc_value(right, it);
+    if(node->ric_req_type == SUBSCRIPTION_RIC_REQUEST_TYPE && eq_global_e2_node_id(&node->e2_node_id, id))
+      xs[n++] = *(xapp_ric_id_t*)assoc_key(right, it);
+  }
+  for(size_t i = 0; i < n; ++i){
+    e2_node_ric_id_t* node = bi_map_extract_right(&map->bimap, &xs[i], sizeof(xapp_ric_id_t), NULL);
+    seq_push_back(node->deleting ? confirm : &map->dropped, &xs[i], sizeof(xs[i]));
+    free_e2_node_ric_id(node);
+    free(node);
+  }
+  free(xs);
+
+  rc = pthread_rwlock_unlock(&map->rw);
+  assert(rc == 0);
+  return n;
 }
 
 // array of e2_node_ric_id_t 
@@ -246,8 +319,15 @@
                             .xapp_id = xapp_id
   };
 
-  int rc = pthread_rwlock_rdlock(&map->rw);
-  assert(rc == 0);
+  int rc = pthread_rwlock_wrlock(&map->rw);
+  assert(rc == 0);
+
+  for(void* d = seq_front(&map->dropped); d != seq_end(&map->dropped); ){
+    if(((xapp_ric_id_t*)d)->xapp_id == xapp_id)
+      seq_erase(&map->dropped, d, seq_next(&map->dropped, d));
+    else
+      d = seq_next(&map->dropped, d);
+  }
 
   assoc_rb_tree_t* right = &map->bimap.right; 
 
diff --git a/src/ric/iApp/map_ric_id.h b/src/ric/iApp/map_ric_id.h
--- a/src/ric/iApp/map_ric_id.h
+++ b/src/ric/iApp/map_ric_id.h
@@ -36,6 +36,7 @@
 
   bi_map_t bimap; // left: key:   e2_node_ric_req_t | value: xapp_ric_id_t
                   // right: key:  xapp_ric_id_t | value: e2_node_ric_req_t  
+  seq_arr_t dropped; // xapp_ric_id_t: dropped subscriptions awaiting their first delete
   pthread_rwlock_t rw;
 } map_ric_id_t;
 
@@ -52,7 +53,14 @@
 
 xapp_ric_id_xpct_t find_xapp_map_ric_id(map_ric_id_t* map, uint16_t ric_req_id);
 
-e2_node_ric_id_t find_ric_req_map_ric_id(map_ric_id_t* map, xapp_ric_id_t* x);
+// Claim a delete: 0 unknown/already pending, 1 forward (owned node copy), 2 confirm a dropped subscription.
+int begin_delete_map_ric_id(map_ric_id_t* map, xapp_ric_id_t const* x, e2_node_ric_id_t* node);
+
+// Atomically remove a live delete and claim its one xApp confirmation.
+xapp_ric_id_xpct_t take_delete_map_ric_id(map_ric_id_t* map, ric_gen_id_t const* id);
+
+// Remove the node's subscriptions; collect in-flight deletes to confirm after unlocking.
+size_t rm_node_map_ric_id(map_ric_id_t* map, global_e2_node_id_t const* id, seq_arr_t* confirm);
 
 // array of e2_node_ric_id_t 
 seq_arr_t find_all_subs_map_ric_id(map_ric_id_t* map, uint16_t xapp_id); 
diff --git a/src/ric/iApp/msg_handler_iapp.c b/src/ric/iApp/msg_handler_iapp.c
--- a/src/ric/iApp/msg_handler_iapp.c
+++ b/src/ric/iApp/msg_handler_iapp.c
@@ -94,7 +94,12 @@
   ric_subscription_response_t const* src = &msg->u_msgs.ric_sub_resp; 
 
   xapp_ric_id_xpct_t const xpctd = find_xapp_map_ric_id(&iapp->map_ric_id, src->ric_id.ric_req_id);
-  assert(xpctd.has_value == true && "RIC Req Id not found!"); 
+  if(xpctd.has_value == false){
+    printf("[iApp]: SUBSCRIPTION RESPONSE RIC_REQ_ID %d: already removed, ignored\n", src->ric_id.ric_req_id);
+    e2ap_msg_t none = {.type = NONE_E2_MSG_TYPE};
+    return none;
+  }
+ 
   xapp_ric_id_t const x = xpctd.xapp_ric_id; 
 
   assert(src->ric_id.ran_func_id == x.ric_id.ran_func_id);
@@ -117,29 +122,8 @@
   return none;
 }
 
-e2ap_msg_t e2ap_handle_subscription_delete_response_iapp(e42_iapp_t* iapp, const e2ap_msg_t* msg)
-{
-  assert(iapp != NULL);
-  assert(msg != NULL);
-  assert(msg->type == RIC_SUBSCRIPTION_DELETE_RESPONSE );
-
-  ric_subscription_delete_response_t const* src = &msg->u_msgs.ric_sub_del_resp; 
-
-  xapp_ric_id_xpct_t const xpctd = find_xapp_map_ric_id(&iapp->map_ric_id, src->ric_id.ric_req_id);
-  if(xpctd.has_value == false){
-    printf("[iApp]: SUBSCRIPTION DELETE RESPONSE rx RAN_FUNC_ID %d RIC REQ ID %d but no xApp associated\n",  src->ric_id.ran_func_id, src->ric_id.ric_req_id);
-    e2ap_msg_t none = {.type = NONE_E2_MSG_TYPE};
-    return none;
-  }
- 
-  assert(xpctd.has_value == true && "RIC Req Id not found!"); 
-
-
-  xapp_ric_id_t const x = xpctd.xapp_ric_id; 
-
-  assert(src->ric_id.ran_func_id == x.ric_id.ran_func_id);
-  assert(src->ric_id.ric_inst_id == x.ric_id.ric_inst_id);
-
+void confirm_delete_iapp(e42_iapp_t* iapp, xapp_ric_id_t x)
+{
   e2ap_msg_t ans = {.type = RIC_SUBSCRIPTION_DELETE_RESPONSE };
   defer( { e2ap_msg_free_iapp(&iapp->ap, &ans); } );
   ric_subscription_delete_response_t* dst = &ans.u_msgs.ric_sub_del_resp;
@@ -154,7 +138,33 @@
 
   printf("[iApp]: RIC_SUBSCRIPTION_DELETE_RESPONSE tx RAN_FUNC_ID %d RIC_REQ_ID %d \n", x.ric_id.ran_func_id, x.ric_id.ric_req_id);
 
-  rm_map_ric_id(&iapp->map_ric_id, &x);
+
+}
+
+e2ap_msg_t e2ap_handle_subscription_delete_response_iapp(e42_iapp_t* iapp, const e2ap_msg_t* msg)
+{
+  assert(iapp != NULL);
+  assert(msg != NULL);
+  assert(msg->type == RIC_SUBSCRIPTION_DELETE_RESPONSE );
+
+  ric_subscription_delete_response_t const* src = &msg->u_msgs.ric_sub_del_resp; 
+
+  xapp_ric_id_xpct_t const xpctd = take_delete_map_ric_id(&iapp->map_ric_id, &src->ric_id);
+  if(xpctd.has_value == false){
+    printf("[iApp]: SUBSCRIPTION DELETE RESPONSE rx RAN_FUNC_ID %d RIC REQ ID %d already removed or not deleting, ignored\n",  src->ric_id.ran_func_id, src->ric_id.ric_req_id);
+    e2ap_msg_t none = {.type = NONE_E2_MSG_TYPE};
+    return none;
+  }
+ 
+  assert(xpctd.has_value == true && "RIC Req Id not found!"); 
+
+
+  xapp_ric_id_t const x = xpctd.xapp_ric_id; 
+
+  assert(src->ric_id.ran_func_id == x.ric_id.ran_func_id);
+  assert(src->ric_id.ric_inst_id == x.ric_id.ric_inst_id);
+
+  confirm_delete_iapp(iapp, x);
 
   e2ap_msg_t none = {.type = NONE_E2_MSG_TYPE};
   return none;
@@ -354,8 +364,18 @@
                       .xapp_id = src->xapp_id 
                     };
 
-  e2_node_ric_id_t n = find_ric_req_map_ric_id(&iapp->map_ric_id, &x);
-  assert(n.ric_req_type == SUBSCRIPTION_RIC_REQUEST_TYPE);
+  e2_node_ric_id_t n = {0};
+  int const action = begin_delete_map_ric_id(&iapp->map_ric_id, &x, &n);
+  if(action != 1){
+    if(action == 2)
+      confirm_delete_iapp(iapp, x);
+    printf("[iApp]: RIC_SUBSCRIPTION_DELETE_REQUEST RAN_FUNC_ID %d RIC_REQ_ID %d: %s\n",
+           x.ric_id.ran_func_id, x.ric_id.ric_req_id,
+           action == 2 ? "subscription already dropped, confirmed to the xApp" : "unknown, already confirmed or pending, ignored");
+    e2ap_msg_t none = {.type = NONE_E2_MSG_TYPE};
+    return none;
+  }
+  defer({ free_e2_node_ric_id(&n); });
 
   ric_subscription_delete_request_t dst = cp_ric_subscription_delete_request(&src->sdr);
   dst.ric_id.ric_req_id = n.ric_id.ric_req_id;
diff --git a/src/ric/iApp/msg_handler_iapp.h b/src/ric/iApp/msg_handler_iapp.h
--- a/src/ric/iApp/msg_handler_iapp.h
+++ b/src/ric/iApp/msg_handler_iapp.h
@@ -26,6 +26,9 @@
 
 #include "e42_iapp.h"
 #include "lib/e2ap/type_defs_wrapper.h"
+
+// The caller must first claim the confirmation under map_ric_id.rw.
+void confirm_delete_iapp(e42_iapp_t* iapp, xapp_ric_id_t x);
 
 void init_handle_msg_iapp(size_t len, handle_msg_fp_iapp (*handle_msg)[len]);
 
diff --git a/src/ric/iApp/xapp_ric_id.c b/src/ric/iApp/xapp_ric_id.c
--- a/src/ric/iApp/xapp_ric_id.c
+++ b/src/ric/iApp/xapp_ric_id.c
@@ -26,7 +26,7 @@
   assert(m0 != NULL);
   assert(m1 != NULL);
 
-  if(eq_xapp_id(m0->xapp_id, m0->xapp_id) == false)
+  if(eq_xapp_id(m0->xapp_id, m1->xapp_id) == false)
     return false;
 
   return eq_ric_gen_id(&m0->ric_id, &m1->ric_id);
diff --git a/src/ric/map_e2_node_sockaddr.c b/src/ric/map_e2_node_sockaddr.c
--- a/src/ric/map_e2_node_sockaddr.c
+++ b/src/ric/map_e2_node_sockaddr.c
@@ -90,6 +90,24 @@
 
   lock_guard(&m->mtx);
 
+  // netLabs: one entry per E2 node and per SCTP peer. A node that sets up again replaces its old entry (and an
+  // address now used by this node forgets the node it belonged to), instead of adding a duplicate.
+  for(;;){
+    void* it = find_if(&m->map.left, assoc_front(&m->map.left), assoc_end(&m->map.left), (void*)id, eq_global_e2_node_id_wrapper);
+    if(it == assoc_end(&m->map.left)) break;
+    global_e2_node_id_t const old = *(global_e2_node_id_t*)assoc_key(&m->map.left, it);
+    sctp_info_t* info = bi_map_extract_left(&m->map, (void*)&old, sizeof(global_e2_node_id_t), free_global_e2_node_id_wrapper);
+    free(info);
+  }
+  for(;;){
+    void* it = find_if(&m->map.right, assoc_front(&m->map.right), assoc_end(&m->map.right), (void*)s, eq_sctp_info_wrapper);
+    if(it == assoc_end(&m->map.right)) break;
+    void (*no_free)(void*) = NULL;
+    global_e2_node_id_t* old = bi_map_extract_right(&m->map, (void*)s, sizeof(sctp_info_t), no_free);
+    free_global_e2_node_id(old);
+    free(old);
+  }
+
 #if DEBUG
   assoc_rb_tree_t* left = &m->map.left;  
 
@@ -133,6 +151,11 @@
   assert(s != NULL);
 
   lock_guard(&m->mtx);
+  // netLabs: NULL for a peer that is not registered (an association that closed before its E2 SETUP, or one whose
+  // node was already replaced). Upstream extracted blindly: an assert, or in a Release build, undefined behaviour.
+  void* it = find_if(&m->map.right, assoc_front(&m->map.right), assoc_end(&m->map.right), (void*)s, eq_sctp_info_wrapper);
+  if(it == assoc_end(&m->map.right))
+    return NULL;
   void (*free_sctp_info)(void*) = NULL;
   global_e2_node_id_t* id = bi_map_extract_right(&m->map, (sctp_info_t*) s, sizeof(sctp_info_t), free_sctp_info);
   return id;
@@ -151,7 +174,8 @@
   void* end = assoc_end(tree);
 
   it = find_if(tree, it, end, (global_e2_node_id_t*)id, eq_global_e2_node_id_wrapper);
-  assert(it != end && "E2 Node not found in the tree");
+  if(it == end)
+    return (sctp_info_t){0};
 
   sctp_info_t* s = assoc_value(tree, it);  
 
diff --git a/src/ric/msg_handler_ric.c b/src/ric/msg_handler_ric.c
--- a/src/ric/msg_handler_ric.c
+++ b/src/ric/msg_handler_ric.c
@@ -66,23 +66,42 @@
 }
 
 static
-void stop_pending_event(near_ric_t* ric, pending_event_ric_t* ev )
+bool stop_pending_event(near_ric_t* ric, pending_event_ric_t* ev )
 {
   assert(ric != NULL);
   assert(ev != NULL);
 
   int rc = pthread_mutex_lock(&ric->pend_mtx);
   assert(rc == 0);
+  assoc_rb_tree_t* r = &ric->pending.right;
+  if(find_if(r, assoc_front(r), assoc_end(r), ev, eq_pending_event_ric) == assoc_end(r)){
+    rc = pthread_mutex_unlock(&ric->pend_mtx);
+    assert(rc == 0);
+    return false;
+  }
   void (*free_pending_event)(void*) = NULL; 
   int* fd = bi_map_extract_right(&ric->pending, ev, sizeof(*ev), free_pending_event);
+  rm_fd_asio_ric(&ric->io, *fd);
   rc = pthread_mutex_unlock(&ric->pend_mtx);
   assert(rc == 0);
 
 //  assert(bi_map_size(&ric->pending) == 0 && "Just one SM supported");
   assert(*fd > 0);
   //printf("fd value in stopping pending event = %d \n", *fd);
-  rm_fd_asio_ric(&ric->io, *fd);
   free(fd);
+  return true;
+}
+
+static
+bool stale_subscription(ric_gen_id_t const* id, char const* what)
+{
+#ifndef TEST_AGENT_RIC
+  if(!has_ric_subscription_iapp_api(id)){
+    printf("[E2AP]: %s RIC_REQ_ID %d: subscription already removed, ignored\n", what, id->ric_req_id);
+    return true;
+  }
+#endif
+  return false;
 }
 
 e2ap_msg_t e2ap_msg_handle_ric(near_ric_t* ric, const e2ap_msg_t* msg)
@@ -110,7 +129,16 @@
   ric_subscription_response_t const* resp = &msg->u_msgs.ric_sub_resp;
 
   pending_event_ric_t ev = {.ev = SUBSCRIPTION_REQUEST_PENDING_EVENT, .id = resp->ric_id }; 
-  stop_pending_event(ric, &ev);
+  bool const pending = stop_pending_event(ric, &ev);
+  if(!pending){
+    printf("[E2AP]: SUBSCRIPTION RESPONSE RIC_REQ_ID %d: no pending request, ignored\n", resp->ric_id.ric_req_id);
+    e2ap_msg_t none = {.type = NONE_E2_MSG_TYPE};
+    return none;
+  }
+  if(stale_subscription(&resp->ric_id, "SUBSCRIPTION RESPONSE")){
+    e2ap_msg_t none = {.type = NONE_E2_MSG_TYPE};
+    return none;
+  }
 
   assert(resp->len_na == 0 && "No other case implemented");
   assert(resp->len_admitted == 1 && "No other case implemented");
@@ -139,7 +167,13 @@
   assert(ric != NULL);
   assert(msg != NULL);
   assert(msg->type == RIC_SUBSCRIPTION_FAILURE);
-  assert(0!=0 && "Not implemented");
+  ric_gen_id_t const* id = &msg->u_msgs.ric_sub_fail.ric_id;
+  pending_event_ric_t ev = {.ev = SUBSCRIPTION_REQUEST_PENDING_EVENT, .id = *id};
+  bool const pending = stop_pending_event(ric, &ev);
+  if(!pending)
+    printf("[E2AP]: SUBSCRIPTION FAILURE RIC_REQ_ID %d: no pending request, ignored\n", id->ric_req_id);
+  else if(!stale_subscription(id, "SUBSCRIPTION FAILURE"))
+    printf("[E2AP]: SUBSCRIPTION FAILURE RIC_REQ_ID %d: failure handling not implemented, ignored\n", id->ric_req_id);
 
   e2ap_msg_t ans = {.type = NONE_E2_MSG_TYPE};
   return ans;
@@ -155,7 +189,16 @@
   ric_subscription_delete_response_t const* resp = &msg->u_msgs.ric_sub_del_resp;
 
   pending_event_ric_t ev = {.ev = SUBSCRIPTION_DELETE_REQUEST_PENDING_EVENT, .id = resp->ric_id }; 
-  stop_pending_event(ric, &ev);
+  bool const pending = stop_pending_event(ric, &ev);
+  if(!pending){
+    printf("[E2AP]: SUBSCRIPTION DELETE RESPONSE RIC_REQ_ID %d: no pending request, ignored\n", resp->ric_id.ric_req_id);
+    e2ap_msg_t none = {.type = NONE_E2_MSG_TYPE};
+    return none;
+  }
+  if(stale_subscription(&resp->ric_id, "SUBSCRIPTION DELETE RESPONSE")){
+    e2ap_msg_t none = {.type = NONE_E2_MSG_TYPE};
+    return none;
+  }
 
 #ifndef TEST_AGENT_RIC  
   notify_msg_iapp_api(msg);
@@ -170,7 +213,13 @@
   assert(ric != NULL);
   assert(msg != NULL);
   assert(msg->type == RIC_SUBSCRIPTION_DELETE_FAILURE);
-  assert(0!=0 && "Not implemented");
+  ric_gen_id_t const* id = &msg->u_msgs.ric_sub_del_fail.ric_id;
+  pending_event_ric_t ev = {.ev = SUBSCRIPTION_DELETE_REQUEST_PENDING_EVENT, .id = *id};
+  bool const pending = stop_pending_event(ric, &ev);
+  if(!pending)
+    printf("[E2AP]: SUBSCRIPTION DELETE FAILURE RIC_REQ_ID %d: no pending request, ignored\n", id->ric_req_id);
+  else if(!stale_subscription(id, "SUBSCRIPTION DELETE FAILURE"))
+    printf("[E2AP]: SUBSCRIPTION DELETE FAILURE RIC_REQ_ID %d: failure handling not implemented, ignored\n", id->ric_req_id);
 
   e2ap_msg_t ans = {.type = NONE_E2_MSG_TYPE };
   return ans;
@@ -211,6 +260,11 @@
 
   ric_indication_t const* ric_ind = &msg->u_msgs.ric_ind;
 
+  if(stale_subscription(&ric_ind->ric_id, "INDICATION")){
+    e2ap_msg_t none = {.type = NONE_E2_MSG_TYPE};
+    return none;
+  }
+
   const uint16_t ran_func_id = ric_ind->ric_id.ran_func_id;  
   sm_ric_t* sm = sm_plugin_ric(&ric->plugin, ran_func_id);
 
@@ -305,6 +359,14 @@
   return ans;
 }
 
+static
+bool eq_global_e2_node_id_e2_node_ric(void const* it, void const* val)
+{
+  e2_node_t const* n = (e2_node_t const*)it;
+  global_e2_node_id_t const* id = (global_e2_node_id_t const*)val;
+  return eq_global_e2_node_id(&n->id, id);
+}
+
 // E2 -> RIC
  e2ap_msg_t e2ap_handle_setup_request_ric(near_ric_t* ric, const e2ap_msg_t* msg)
 {
@@ -334,6 +396,22 @@
     printf("[E2AP]: E2 SETUP-REQUEST rx from PLMN %3d.%*d Node ID %d RAN type %s\n", plmn->mcc, plmn->mnc_digit_len, plmn->mnc, req->id.nb_id.nb_id, ran_type);
   else
     printf("[E2AP]: E2 SETUP-REQUEST rx from PLMN %3d.%*d Node ID %d RAN type %s ID %ld\n", plmn->mcc, plmn->mnc_digit_len, plmn->mnc, req->id.nb_id.nb_id, ran_type, *req->id.cu_du_id);
+
+  // netLabs: the same node ID again replaces the old registration. Its subscriptions belonged to the old E2 setup
+  // (the agent drops them when its association goes, and a new setup starts from none): drop them here as well.
+  {
+    lock_guard(&ric->conn_e2_nodes_mtx);
+    void* it = find_if(&ric->conn_e2_nodes, seq_front(&ric->conn_e2_nodes), seq_end(&ric->conn_e2_nodes),
+                       (void*)&req->id, eq_global_e2_node_id_e2_node_ric);
+    if(it != seq_end(&ric->conn_e2_nodes)){
+      free_e2_node((e2_node_t*)it);
+      seq_erase(&ric->conn_e2_nodes, it, seq_next(&ric->conn_e2_nodes, it));
+      size_t const stale = rm_e2_node_subs_iapp_api((global_e2_node_id_t*)&req->id);
+      printf("[E2AP]: E2 node Node ID %d set up again: old registration replaced, %zu stale subscription(s) dropped\n",
+             req->id.nb_id.nb_id, stale);
+      fflush(stdout);
+    }
+  }
 
   // Add the E2 Node into the iApp
 #ifdef E2AP_V1
diff --git a/src/ric/near_ric.c b/src/ric/near_ric.c
--- a/src/ric/near_ric.c
+++ b/src/ric/near_ric.c
@@ -256,7 +256,8 @@
   assert(fd > 0);
   uint64_t read_buf = 0;
   ssize_t const bytes = read(fd,&read_buf, sizeof(read_buf));
-  assert(bytes == sizeof(read_buf));
+  if(bytes != sizeof(read_buf))
+    printf("[E2AP]: pending fd %d no longer readable, ignored\n", fd);
 }
 
 /*
@@ -323,25 +324,13 @@
 */
 
 static inline
-bool pend_event(near_ric_t* ric, int fd, pending_event_t** p_ev)
+bool pend_event(near_ric_t* ric, int fd)
 {
   assert(ric != NULL);
   assert(fd > 0);
-  assert(*p_ev == NULL);
- 
-  {
-  lock_guard(&ric->pend_mtx);
-  // assert(bi_map_size(&ric->pending) == 1 );
-
-  void* start_it = assoc_front(&ric->pending.left);
-  void* end_it = assoc_end(&ric->pending.left);
-
-  void* it = find_if(&ric->pending.left,start_it, end_it, &fd, eq_fd);
-
-  assert(it != end_it);
-  *p_ev = assoc_value(&ric->pending.left ,it);
-  }
-  return *p_ev != NULL;
+  // Caller holds pend_mtx; a response may have cancelled an already queued epoll event.
+  void* end = assoc_end(&ric->pending.left);
+  return find_if(&ric->pending.left, assoc_front(&ric->pending.left), end, &fd, eq_fd) != end;
 }
 
 
@@ -378,10 +367,11 @@
       } else { 
         assert(0!=0 && "Unknown type");
       }
-    } else if (pend_event(ric,fd_read.fd[i], &dst->p_ev) == true){
-      dst->type = PENDING_EVENT;
     } else {
-      assert( 0!=0 && "Unknown event happened!");
+      lock_guard(&ric->pend_mtx);
+      dst->type = pend_event(ric, dst->fd) ? PENDING_EVENT : CHECK_STOP_TOKEN_EVENT;
+      if(dst->type == CHECK_STOP_TOKEN_EVENT)
+        printf("[E2AP]: event on removed pending fd %d, ignored\n", dst->fd);
     }
   }
 
@@ -455,8 +445,13 @@
           }
         case PENDING_EVENT:
           {
-            printf("Pending event timeout happened. Communication with E2 Node lost?\n");
-            consume_fd(e.fd);
+            lock_guard(&ric->pend_mtx);
+            if(pend_event(ric, e.fd)){
+              printf("Pending event timeout happened. Communication with E2 Node lost?\n");
+              consume_fd(e.fd);
+            } else {
+              printf("[E2AP]: event on removed pending fd %d, ignored\n", e.fd);
+            }
 
             break;
           }
diff --git a/src/ric/not_handler_ric.c b/src/ric/not_handler_ric.c
--- a/src/ric/not_handler_ric.c
+++ b/src/ric/not_handler_ric.c
@@ -29,6 +29,11 @@
   assert(msg->notif->sn_header.sn_type == SCTP_SHUTDOWN_EVENT && "Only shutdown event supported");
 
   global_e2_node_id_t* id = e2ap_rm_sock_addr_ric(&ric->ep, &msg->info);
+  if(id == NULL){
+    printf("[E2AP]: SCTP shutdown from a peer without a registered E2 node, ignored\n");
+    fflush(stdout);
+    return;
+  }
   defer( { free_global_e2_node_id(id);  free(id); } );
 
   {
@@ -39,7 +44,11 @@
   void* end = seq_end(&ric->conn_e2_nodes);
 
   it = find_if(&ric->conn_e2_nodes, it, end, id, eq_global_e2_node_id_e2_node);
-  assert(it != end && "E2 Node not found!");
+  if(it == end){
+    printf("[E2AP]: E2 node disconnected Node ID %d (already removed)\n", id->nb_id.nb_id);
+    fflush(stdout);
+    return;
+  }
 
   // ASan does not like memmove.
   // seq_erase_free(&ric->conn_e2_nodes, it, it_next, free_e2_node_void);
```

## A.6 Not in this edition

The private edition catalogues a numbered scheduler and xApp series here. It belongs to a research experiment and is not part of this public edition.

## A.7 Legacy loose slicing source carriers

**What we are doing.** Inspect the older installer and its source payload. These are whole files shipped with script-driven injections in OAI and FlexRIC.

**Why.** The installer and loose sources can reflect different API stages. The numbered route includes ordered, reviewable API changes. Use that route for a new isolated slicing build.

### A.7.1 `nr_ul_slicing.h`

Define the residue mode, budget state and exported scheduler calls. The header must match all callers and the compiled implementation.

Source [`nr_ul_slicing.h`](../ran/oai/patches/oai-ul-slicing/nr_ul_slicing.h). The complete source change below is relative to the pinned base. Destination `openair2/LAYER2/NR_MAC_gNB/nr_ul_slicing.h` is relative to the parent checkout.

Carrier command for a disposable legacy inspection tree (see §A.7.5 before use).

```bash
# on a source-review workstation, with the legacy rehearsal tree
OAI="$OAI_DIR" bash "$KIT/ran/oai/patches/oai-ul-slicing/apply.sh"
```

```diff
--- /dev/null
+++ b/openair2/LAYER2/NR_MAC_gNB/nr_ul_slicing.h
@@ -0,0 +1,121 @@
+/*
+ * Slice-aware uplink resource allocation for the OAI NR MAC.
+ *
+ * OpenAirInterface's 5G scheduler has no notion of slices. The only slicing
+ * implementation in the tree is under the LTE MAC, and neither
+ * nr_schedule_ulsch nor nr_schedule_dlsch consults it. This module adds a
+ * per-slice uplink physical resource block quota that the near-real-time RIC
+ * can set over E2 using the SLICE service model, and that pf_ul honours when
+ * it allocates uplink grants.
+ *
+ * Design notes that matter when reading pf_ul alongside this:
+ *
+ *  - The quota binds the allocation rather than trimming it afterwards. It is
+ *    applied to max_rbSize before the available_rb search runs, so the
+ *    allocator never sizes a grant it then has to give back.
+ *
+ *  - Uplink HARQ retransmissions are deliberately exempt. They are allocated
+ *    in the first loop of pf_ul, before any new transmission is considered,
+ *    and refusing one wastes the grant that was already spent on the initial
+ *    transmission. A retransmission therefore spends resource blocks that no
+ *    slice is charged for. This is stated rather than hidden because it puts
+ *    a floor on how exactly a quota can be honoured under load.
+ *
+ *  - With slicing disabled, which is the default, every entry point here is a
+ *    no-op and the scheduler behaves bit for bit as it did before.
+ *
+ * Slice identity. The SLICE service model carries a numeric slice id and an
+ * optional label, but no S-NSSAI field. This implementation maps a slice id
+ * directly onto the slice differentiator of the S-NSSAI, and takes the slice
+ * service type from the label when the label is of the form "sst=N", falling
+ * back to 1. A UE's S-NSSAI is read from its first data radio bearer, which
+ * the MAC already holds in nr_lc_config_t.
+ */
+
+#ifndef NR_UL_SLICING_H
+#define NR_UL_SLICING_H
+
+#include <stdbool.h>
+#include <stdint.h>
+
+#define NR_MAX_UL_SLICES 8
+
+typedef enum {
+  NR_UL_RESIDUE_HARD = 0,
+  NR_UL_RESIDUE_PROPORTIONAL,
+  NR_UL_RESIDUE_GREEDY,
+} nr_ul_residue_e;
+#define NR_UL_SLICE_NO_MATCH (-1)
+
+typedef struct {
+  uint32_t id;            /* slice id as the RIC knows it */
+  bool in_use;
+  uint8_t sst;            /* slice service type this slice serves */
+  uint32_t sd;            /* slice differentiator, normally equal to id */
+  uint16_t quota_prb;     /* resource blocks per uplink slot, as configured */
+  float quota_pct;        /* if above zero, quota_prb is re-derived from this
+                             every slot, so a fractional policy survives a
+                             change of cell bandwidth without being restated */
+  uint16_t remaining_prb; /* working counter, reset every call to pf_ul */
+  uint64_t granted_prb;   /* cumulative, for the report path and for logs */
+  uint64_t denied_grants; /* times a UE was skipped because the quota was spent */
+} nr_ul_slice_t;
+
+typedef struct {
+  /* False until the RIC configures at least one slice. While false this module
+     changes nothing, which keeps the patch inert on an unconfigured gNB. */
+  bool enabled;
+
+  /* How unclaimed resource blocks are treated.
+     HARD        a slice may never exceed its quota, even with the cell idle.
+     PROPORTIONAL the unclaimed blocks are added to each slice up front, in
+                 proportion to its quota, so the ordering the policy asked for
+                 is preserved.
+     GREEDY      any slice that has spent its quota may take from the residue,
+                 first come first served. This is work conservation in the
+                 textbook sense and it can invert the intended ordering, which
+                 was observed on 1 September 2026 when a ten block tenant took
+                 28 blocks while a twenty block tenant took 24.
+     Traffic on no configured slice always draws from the residue. */
+  nr_ul_residue_e residue_mode;
+
+  uint8_t num_slices;
+  nr_ul_slice_t s[NR_MAX_UL_SLICES];
+
+  uint16_t residue_prb;   /* unclaimed blocks this slot */
+  uint16_t total_prb;     /* what begin_slot was told the cell has */
+
+  uint64_t ctrl_applied;  /* control messages accepted */
+  uint64_t ctrl_rejected; /* control messages refused, see the diagnostic */
+  uint64_t scaled_slots;  /* slots where the quotas oversubscribed the cell */
+} nr_ul_slice_state_t;
+
+struct NR_UE_info;
+
+/* Lifecycle. Called once from the MAC initialisation. */
+void nr_ul_slicing_init(nr_ul_slice_state_t *st);
+
+/* Scheduler side. All three are called with sched_lock already held, which
+   pf_ul and nr_schedule_ulsch both guarantee. */
+void nr_ul_slicing_begin_slot(nr_ul_slice_state_t *st, int n_rb_total);
+int nr_ul_slicing_index_for_ue(const nr_ul_slice_state_t *st, const struct NR_UE_info *UE);
+uint16_t nr_ul_slicing_cap(nr_ul_slice_state_t *st, int idx, uint16_t max_rbSize);
+void nr_ul_slicing_charge(nr_ul_slice_state_t *st, int idx, uint16_t rbSize);
+
+/* Control side, called from the E2 agent's slice handler. Takes sched_lock
+   itself, so it must not be called from inside the scheduler. Returns false and
+   sets *diag to a malloc'd human-readable reason on refusal. */
+bool nr_ul_slicing_set_quotas(uint32_t module_id,
+                              const uint32_t *ids,
+                              const uint8_t *ssts,
+                              const uint16_t *quotas, /* absolute PRB, or 0 */
+                              const float *pcts,      /* fraction of the cell, or 0 */
+                              nr_ul_residue_e residue_mode,
+                              uint8_t n,
+                              char **diag);
+bool nr_ul_slicing_delete(uint32_t module_id, const uint32_t *ids, uint32_t n, char **diag);
+
+/* For logs and for the indication path once it is written. */
+void nr_ul_slicing_dump(const nr_ul_slice_state_t *st, char *buf, int len);
+
+#endif /* NR_UL_SLICING_H */
```

### A.7.2 `nr_ul_slicing.c`

Provide the slot budget accounting and control-plane quota updates. The rest of the MAC calls this module for new uplink grants.

Source [`nr_ul_slicing.c`](../ran/oai/patches/oai-ul-slicing/nr_ul_slicing.c). The complete source change below is relative to the pinned base. Destination `openair2/LAYER2/NR_MAC_gNB/nr_ul_slicing.c` is relative to the parent checkout.

Carrier command for a disposable legacy inspection tree (see §A.7.5 before use).

```bash
# on a source-review workstation, with the legacy rehearsal tree
OAI="$OAI_DIR" bash "$KIT/ran/oai/patches/oai-ul-slicing/apply.sh"
```

```diff
--- /dev/null
+++ b/openair2/LAYER2/NR_MAC_gNB/nr_ul_slicing.c
@@ -0,0 +1,257 @@
+/*
+ * Slice-aware uplink resource allocation for the OAI NR MAC.
+ * See nr_ul_slicing.h for the design and for what is deliberately not done.
+ */
+
+#include "nr_ul_slicing.h"
+#include "nr_mac_gNB.h"
+#include "common/ran_context.h"
+#include "common/utils/LOG/log.h"
+
+#include <stdio.h>
+#include <stdlib.h>
+#include <string.h>
+#include <stdarg.h>
+
+extern RAN_CONTEXT_t RC;
+
+void nr_ul_slicing_init(nr_ul_slice_state_t *st)
+{
+  memset(st, 0, sizeof(*st));
+  st->enabled = false;
+  st->residue_mode = NR_UL_RESIDUE_HARD;
+}
+
+/* ------------------------------------------------------------------ */
+/* Scheduler side                                                      */
+/* ------------------------------------------------------------------ */
+
+void nr_ul_slicing_begin_slot(nr_ul_slice_state_t *st, int n_rb_total)
+{
+  if (!st->enabled)
+    return;
+
+  st->total_prb = (n_rb_total > 0) ? (uint16_t)n_rb_total : 0;
+
+  /* A fractional policy is resolved against the cell every slot rather than
+     once at configuration time, so it stays correct if the bandwidth changes. */
+  for (int i = 0; i < st->num_slices; i++)
+    if (st->s[i].in_use && st->s[i].quota_pct > 0.0f)
+      st->s[i].quota_prb = (uint16_t)(st->s[i].quota_pct * (float)st->total_prb + 0.5f);
+
+  uint32_t claimed = 0;
+  for (int i = 0; i < st->num_slices; i++)
+    if (st->s[i].in_use)
+      claimed += st->s[i].quota_prb;
+
+  if (claimed > st->total_prb && claimed > 0) {
+    /* The RIC asked for more than the cell has. Rather than refuse the slot,
+       scale every quota by the same factor so the ordering the policy intended
+       is preserved, and count it so the condition is visible afterwards. */
+    st->scaled_slots++;
+    for (int i = 0; i < st->num_slices; i++) {
+      if (!st->s[i].in_use)
+        continue;
+      st->s[i].remaining_prb = (uint16_t)(((uint32_t)st->s[i].quota_prb * st->total_prb) / claimed);
+    }
+    st->residue_prb = 0;
+  } else {
+    for (int i = 0; i < st->num_slices; i++)
+      if (st->s[i].in_use)
+        st->s[i].remaining_prb = st->s[i].quota_prb;
+    st->residue_prb = (uint16_t)(st->total_prb - claimed);
+
+    /* Under proportional handling the unclaimed blocks are distributed before
+       any user is scheduled, in the same ratio as the quotas. The alternative
+       is to leave them in a common pool, which lets whichever user the
+       proportional fair ordering reaches first take all of them, and that
+       inverts the ordering the policy asked for. */
+    if (st->residue_mode == NR_UL_RESIDUE_PROPORTIONAL && st->residue_prb > 0 && claimed > 0) {
+      uint16_t handed = 0;
+      for (int i = 0; i < st->num_slices; i++) {
+        if (!st->s[i].in_use)
+          continue;
+        uint16_t extra = (uint16_t)(((uint32_t)st->residue_prb * st->s[i].quota_prb) / claimed);
+        st->s[i].remaining_prb = (uint16_t)(st->s[i].remaining_prb + extra);
+        handed = (uint16_t)(handed + extra);
+      }
+      /* Integer division leaves a remainder of at most one block per slice.
+         Keeping it in the residue rather than rounding it away means a user on
+         no configured slice still has somewhere to draw from. */
+      st->residue_prb = (uint16_t)(st->residue_prb - handed);
+    }
+  }
+}
+
+int nr_ul_slicing_index_for_ue(const nr_ul_slice_state_t *st, const struct NR_UE_info *UE)
+{
+  if (!st->enabled || UE == NULL)
+    return NR_UL_SLICE_NO_MATCH;
+
+  const NR_UE_sched_ctrl_t *sched_ctrl = &((const NR_UE_info_t *)UE)->UE_sched_ctrl;
+  const seq_arr_t *lcs = &sched_ctrl->lc_config;
+  const size_t n = seq_arr_size((seq_arr_t *)lcs);
+
+  for (size_t j = 0; j < n; j++) {
+    const nr_lc_config_t *lc = (const nr_lc_config_t *)seq_arr_at((seq_arr_t *)lcs, j);
+    if (lc == NULL || lc->lcid < 4) /* signalling bearers carry no slice */
+      continue;
+    for (int i = 0; i < st->num_slices; i++) {
+      if (!st->s[i].in_use)
+        continue;
+      if (st->s[i].sst == lc->nssai.sst && st->s[i].sd == lc->nssai.sd)
+        return i;
+    }
+  }
+  return NR_UL_SLICE_NO_MATCH;
+}
+
+uint16_t nr_ul_slicing_cap(nr_ul_slice_state_t *st, int idx, uint16_t max_rbSize)
+{
+  if (!st->enabled)
+    return max_rbSize;
+
+  uint16_t budget;
+  if (idx == NR_UL_SLICE_NO_MATCH) {
+    /* Traffic on no configured slice uses only what no slice claimed. */
+    budget = st->residue_prb;
+  } else {
+    budget = st->s[idx].remaining_prb;
+    if (st->residue_mode == NR_UL_RESIDUE_GREEDY)
+      budget = (uint16_t)(budget + st->residue_prb);
+  }
+  return (budget < max_rbSize) ? budget : max_rbSize;
+}
+
+void nr_ul_slicing_charge(nr_ul_slice_state_t *st, int idx, uint16_t rbSize)
+{
+  if (!st->enabled || rbSize == 0)
+    return;
+
+  if (idx == NR_UL_SLICE_NO_MATCH) {
+    st->residue_prb = (rbSize >= st->residue_prb) ? 0 : (uint16_t)(st->residue_prb - rbSize);
+    return;
+  }
+
+  nr_ul_slice_t *sl = &st->s[idx];
+  sl->granted_prb += rbSize;
+
+  /* Spend the slice's own quota first, then the residue when work conserving.
+     Charging in that order keeps the residue available to whoever needs it
+     rather than letting the first slice scheduled absorb it. */
+  if (rbSize <= sl->remaining_prb) {
+    sl->remaining_prb = (uint16_t)(sl->remaining_prb - rbSize);
+    return;
+  }
+  const uint16_t over = (uint16_t)(rbSize - sl->remaining_prb);
+  sl->remaining_prb = 0;
+  st->residue_prb = (over >= st->residue_prb) ? 0 : (uint16_t)(st->residue_prb - over);
+}
+
+/* ------------------------------------------------------------------ */
+/* Control side                                                        */
+/* ------------------------------------------------------------------ */
+
+static char *diag_printf(const char *fmt, ...)
+{
+  char buf[256];
+  va_list ap;
+  va_start(ap, fmt);
+  vsnprintf(buf, sizeof(buf), fmt, ap);
+  va_end(ap);
+  return strdup(buf);
+}
+
+bool nr_ul_slicing_set_quotas(uint32_t module_id,
+                              const uint32_t *ids,
+                              const uint8_t *ssts,
+                              const uint16_t *quotas,
+                              const float *pcts,
+                              nr_ul_residue_e residue_mode,
+                              uint8_t n,
+                              char **diag)
+{
+  if (n > NR_MAX_UL_SLICES) {
+    if (diag)
+      *diag = diag_printf("%u slices requested, this build supports %d", n, NR_MAX_UL_SLICES);
+    return false;
+  }
+  gNB_MAC_INST *mac = RC.nrmac[module_id];
+  if (mac == NULL) {
+    if (diag)
+      *diag = diag_printf("no MAC instance %u", module_id);
+    return false;
+  }
+
+  NR_SCHED_LOCK(&mac->sched_lock);
+  nr_ul_slice_state_t *st = &mac->ul_slice;
+  for (uint8_t i = 0; i < n; i++) {
+    st->s[i].id = ids[i];
+    st->s[i].sst = ssts[i];
+    st->s[i].sd = ids[i]; /* see the identity note in the header */
+    st->s[i].quota_prb = quotas ? quotas[i] : 0;
+    st->s[i].quota_pct = pcts ? pcts[i] : 0.0f;
+    st->s[i].in_use = true;
+  }
+  for (uint8_t i = n; i < NR_MAX_UL_SLICES; i++)
+    st->s[i].in_use = false;
+  st->num_slices = n;
+  st->enabled = (n > 0);
+  st->residue_mode = residue_mode;
+  st->ctrl_applied++;
+  NR_SCHED_UNLOCK(&mac->sched_lock);
+
+  static const char *mode_name[] = {"hard", "proportional", "greedy"};
+  LOG_I(NR_MAC, "[SLICE] uplink quotas applied, %u slice(s), residue %s\n",
+        n, mode_name[residue_mode]);
+  return true;
+}
+
+bool nr_ul_slicing_delete(uint32_t module_id, const uint32_t *ids, uint32_t n, char **diag)
+{
+  gNB_MAC_INST *mac = RC.nrmac[module_id];
+  if (mac == NULL) {
+    if (diag)
+      *diag = diag_printf("no MAC instance %u", module_id);
+    return false;
+  }
+
+  NR_SCHED_LOCK(&mac->sched_lock);
+  nr_ul_slice_state_t *st = &mac->ul_slice;
+  uint32_t removed = 0;
+  for (uint32_t k = 0; k < n; k++)
+    for (int i = 0; i < st->num_slices; i++)
+      if (st->s[i].in_use && st->s[i].id == ids[k]) {
+        st->s[i].in_use = false;
+        removed++;
+      }
+  bool any = false;
+  for (int i = 0; i < st->num_slices; i++)
+    any |= st->s[i].in_use;
+  st->enabled = any;
+  NR_SCHED_UNLOCK(&mac->sched_lock);
+
+  LOG_I(NR_MAC, "[SLICE] %u uplink slice(s) removed, slicing now %s\n",
+        removed, any ? "active" : "inactive");
+  return true;
+}
+
+void nr_ul_slicing_dump(const nr_ul_slice_state_t *st, char *buf, int len)
+{
+  int o = 0;
+  static const char *mn[] = {"hard", "proportional", "greedy"};
+  o += snprintf(buf + o, len - o, "UL slicing %s, residue %s, cell %u PRB\n",
+                st->enabled ? "on" : "off", mn[st->residue_mode], st->total_prb);
+  for (int i = 0; i < st->num_slices && o < len; i++) {
+    if (!st->s[i].in_use)
+      continue;
+    o += snprintf(buf + o, len - o,
+                  "  slice %u (sst %u sd %u): quota %u, left %u, granted %llu, denied %llu\n",
+                  st->s[i].id, st->s[i].sst, st->s[i].sd, st->s[i].quota_prb,
+                  st->s[i].remaining_prb, (unsigned long long)st->s[i].granted_prb,
+                  (unsigned long long)st->s[i].denied_grants);
+  }
+  if (o < len)
+    snprintf(buf + o, len - o, "  residue %u, oversubscribed slots %llu\n",
+             st->residue_prb, (unsigned long long)st->scaled_slots);
+}
```

### A.7.3 `ran_func_slice.c`

Replace the stock SLICE handler with the quota-control translation and a synthetic report. The report alone does not measure delivered uplink blocks.

Source [`ran_func_slice.c`](../ran/oai/patches/oai-ul-slicing/ran_func_slice.c). The complete source change below is relative to the pinned base. Destination `openair2/E2AP/RAN_FUNCTION/CUSTOMIZED/ran_func_slice.c` is relative to the parent checkout.

Carrier command for a disposable legacy inspection tree (see §A.7.5 before use).

```bash
# on a source-review workstation, with the legacy rehearsal tree
OAI="$OAI_DIR" bash "$KIT/ran/oai/patches/oai-ul-slicing/apply.sh"
```

```diff
--- a/openair2/E2AP/RAN_FUNCTION/CUSTOMIZED/ran_func_slice.c
+++ b/openair2/E2AP/RAN_FUNCTION/CUSTOMIZED/ran_func_slice.c
@@ -19,52 +19,196 @@
  *      contact@openairinterface.org
  */
 
+/*
+ * SLICE service model handler.
+ *
+ * Upstream this file is a stub. read_slice_sm filled its indication from
+ * FlexRIC's random test data generator, and write_ctrl_slice_sm printed the
+ * requested operation and returned success without touching the scheduler.
+ * The control path now reaches the uplink scheduler through nr_ul_slicing.
+ *
+ * The read path is left as it was. Reporting real per-slice statistics is a
+ * separate change, and leaving the generator in place makes it obvious that
+ * the numbers are not yet real rather than quietly plausible.
+ */
+
 #include "ran_func_slice.h"
 #include "../../flexric/test/rnd/fill_rnd_data_slice.h"
+#include "openair2/LAYER2/NR_MAC_gNB/nr_ul_slicing.h"
+#include "common/utils/LOG/log.h"
+
 #include <assert.h>
 #include <stdio.h>
+#include <stdlib.h>
+#include <string.h>
 
 bool read_slice_sm(void* data)
 {
   assert(data != NULL);
-//  assert(data->type == SLICE_STATS_V0);
-
   slice_ind_data_t* slice = (slice_ind_data_t*)data;
   fill_slice_ind_data(slice);
-
   return true;
 }
 
 void read_slice_setup_sm(void* data)
 {
   assert(data != NULL);
-//  assert(data->type == SLICE_AGENT_IF_E2_SETUP_ANS_V0 );
-
-  assert(0 !=0 && "Not supported");
+  assert(0 != 0 && "Not supported");
+}
+
+/* The service model carries a slice id and a free-form label but no S-NSSAI.
+   A label of the form "sst=N" names the service type; anything else defaults
+   to 1, which is what every slice on this testbed uses. */
+static uint8_t sst_from_label(fr_slice_t const* s)
+{
+  /* The label is NOT null terminated. FlexRIC's own senders allocate exactly
+     len_label bytes and memcpy into them, so strstr and atoi would both read
+     past the end. Scan within the declared length and copy out. */
+  if (s->label == NULL || s->len_label == 0)
+    return 1;
+  char buf[32];
+  uint32_t n = s->len_label < sizeof(buf) - 1 ? s->len_label : (uint32_t)sizeof(buf) - 1;
+  memcpy(buf, s->label, n);
+  buf[n] = '\0';
+  char const* p = strstr(buf, "sst=");
+  if (p != NULL) {
+    int v = atoi(p + 4);
+    if (v > 0 && v < 256)
+      return (uint8_t)v;
+  }
+  return 1;
+}
+
+static bool translate_ul_slices(ul_dl_slice_conf_t const* ul,
+                                uint32_t* ids,
+                                uint8_t* ssts,
+                                uint16_t* quotas,
+                                float* pcts,
+                                uint8_t* out_n)
+{
+  uint8_t n = 0;
+  for (uint32_t i = 0; i < ul->len_slices && n < NR_MAX_UL_SLICES; i++) {
+    fr_slice_t const* s = &ul->slices[i];
+    uint16_t q = 0;
+    float pct = 0.0f;
+
+    switch (s->params.type) {
+      case SLICE_ALG_SM_V0_STATIC: {
+        /* The width of the range becomes the quota. The absolute positions are
+           not honoured, because the uplink allocator places each grant at the
+           first free block it finds rather than at a fixed offset. */
+        uint32_t lo = s->params.u.sta.pos_low;
+        uint32_t hi = s->params.u.sta.pos_high;
+        q = (hi >= lo) ? (uint16_t)(hi - lo + 1) : 0;
+        break;
+      }
+      case SLICE_ALG_SM_V0_NVS: {
+        if (s->params.u.nvs.conf != SLICE_SM_NVS_V0_CAPACITY) {
+          LOG_W(NR_MAC, "[SLICE] slice %u uses NVS rate, which needs a rate to PRB model "
+                        "this build does not have. Use NVS capacity or static.\n", s->id);
+          return false;
+        }
+        pct = s->params.u.nvs.u.capacity.u.pct_reserved;
+        if (pct > 1.0f)
+          pct /= 100.0f; /* accept a reserved capacity given either way */
+        if (pct < 0.0f || pct > 1.0f) {
+          LOG_W(NR_MAC, "[SLICE] slice %u reserved capacity out of range\n", s->id);
+          return false;
+        }
+        break;
+      }
+      default:
+        LOG_W(NR_MAC, "[SLICE] slice %u uses algorithm %d, which this build does not "
+                      "implement. Supported: static and NVS capacity.\n",
+              s->id, (int)s->params.type);
+        return false;
+    }
+
+    ids[n] = s->id;
+    ssts[n] = sst_from_label(s);
+    quotas[n] = q;
+    pcts[n] = pct;
+    n++;
+  }
+  *out_n = n;
+  return true;
 }
 
 sm_ag_if_ans_t write_ctrl_slice_sm(void const* data)
 {
   assert(data != NULL);
-//  assert(data->type == SLICE_CTRL_REQ_V0);
-
-  slice_ctrl_req_data_t const* slice_req_ctrl = (slice_ctrl_req_data_t const* )data; // &data->slice_req_ctrl;
+  slice_ctrl_req_data_t const* slice_req_ctrl = (slice_ctrl_req_data_t const*)data;
   slice_ctrl_msg_t const* msg = &slice_req_ctrl->msg;
 
-  if(msg->type == SLICE_CTRL_SM_V0_ADD){
-    printf("[E2 Agent]: SLICE CONTROL ADD rx\n");
-  } else if (msg->type == SLICE_CTRL_SM_V0_DEL){
-    printf("[E2 Agent]: SLICE CONTROL DEL rx\n");
-  } else if (msg->type == SLICE_CTRL_SM_V0_UE_SLICE_ASSOC){
-    printf("[E2 Agent]: SLICE CONTROL ASSOC rx\n");
+  char* diag = NULL;
+  bool ok = false;
+
+  if (msg->type == SLICE_CTRL_SM_V0_ADD) {
+    ul_dl_slice_conf_t const* ul = &msg->u.add_mod_slice.ul;
+    uint32_t ids[NR_MAX_UL_SLICES];
+    uint8_t ssts[NR_MAX_UL_SLICES];
+    uint16_t quotas[NR_MAX_UL_SLICES];
+    float pcts[NR_MAX_UL_SLICES];
+    uint8_t n = 0;
+
+    /* The uplink section names its scheduler. That field exists to say which
+       scheduler the slices run under, so it is the natural place to carry the
+       work-conserving choice rather than inventing a side channel. A name
+       containing WC lets a slice that has spent its quota draw on blocks no
+       slice claimed; anything else keeps the partition hard. The name is not
+       null terminated, so it is copied out under its declared length. */
+    nr_ul_residue_e mode = NR_UL_RESIDUE_HARD;
+    char sn[32] = "";
+    if (ul->sched_name != NULL && ul->len_sched_name > 0) {
+      uint32_t k = ul->len_sched_name < sizeof(sn) - 1 ? ul->len_sched_name : (uint32_t)sizeof(sn) - 1;
+      memcpy(sn, ul->sched_name, k);
+      sn[k] = '\0';
+      if (strstr(sn, "PROP") || strstr(sn, "prop"))
+        mode = NR_UL_RESIDUE_PROPORTIONAL;
+      else if (strstr(sn, "WC") || strstr(sn, "wc") || strstr(sn, "GREEDY"))
+        mode = NR_UL_RESIDUE_GREEDY;
+    }
+    static const char *mode_name[] = {"hard", "proportional", "greedy"};
+
+    if (translate_ul_slices(ul, ids, ssts, quotas, pcts, &n))
+      ok = nr_ul_slicing_set_quotas(0, ids, ssts, quotas, pcts, mode, n, &diag);
+
+    LOG_I(NR_MAC, "[SLICE] CONTROL ADD, %u uplink slice(s), residue %s (sched \"%s\"), %s%s%s\n",
+          n, mode_name[mode], sn, ok ? "applied" : "refused",
+          diag ? ": " : "", diag ? diag : "");
+
+    if (msg->u.add_mod_slice.dl.len_slices > 0)
+      LOG_W(NR_MAC, "[SLICE] %u downlink slice(s) in the request were ignored. "
+                    "Only uplink slicing is implemented.\n",
+            msg->u.add_mod_slice.dl.len_slices);
+
+  } else if (msg->type == SLICE_CTRL_SM_V0_DEL) {
+    del_slice_conf_t const* del = &msg->u.del_slice;
+    ok = nr_ul_slicing_delete(0, del->ul, del->len_ul, &diag);
+    LOG_I(NR_MAC, "[SLICE] CONTROL DEL, %u uplink slice(s), %s%s%s\n",
+          del->len_ul, ok ? "applied" : "refused",
+          diag ? ": " : "", diag ? diag : "");
+
+  } else if (msg->type == SLICE_CTRL_SM_V0_UE_SLICE_ASSOC) {
+    /* UEs reach their slice through the S-NSSAI on their data radio bearer,
+       which the MAC already holds, so an explicit association by RNTI is not
+       needed here. Accepting it silently would be misleading. */
+    LOG_W(NR_MAC, "[SLICE] CONTROL ASSOC received and ignored. UEs are mapped to "
+                  "slices by S-NSSAI, not by RNTI, in this build.\n");
+    ok = false;
+
   } else {
-    assert(0!=0 && "Unknown msg_type!");
+    LOG_E(NR_MAC, "[SLICE] unknown control message type %d\n", (int)msg->type);
+    ok = false;
   }
 
+  free(diag);
+
+  /* The answer is built exactly as upstream built it. Returning a CONTROL
+     FAILURE with a diagnostic to the RIC needs the outcome union populated,
+     which is a separate change; for now a refusal is visible in the gNB log
+     rather than at the xApp. */
   sm_ag_if_ans_t ans = {.type = CTRL_OUTCOME_SM_AG_IF_ANS_V0};
   ans.ctrl_out.type = SLICE_AGENT_IF_CTRL_ANS_V0;
   return ans;
-
-}
-
-
+}
```

### A.7.4 `xapp_ul_slice_ctrl.c`

Provide the legacy one-shot quota ADD/DELETE application. Its option selection and control API must match the receiving agent.

Source [`xapp_ul_slice_ctrl.c`](../ran/oai/patches/oai-ul-slicing/xapp_ul_slice_ctrl.c). The complete source change below is relative to the pinned base. Destination `examples/xApp/c/slice/xapp_ul_slice_ctrl.c` is relative to the child checkout.

Carrier command for a disposable legacy inspection tree (see §A.7.5 before use).

```bash
# on a source-review workstation, with the legacy rehearsal tree
OAI="$OAI_DIR" bash "$KIT/ran/oai/patches/oai-ul-slicing/install-xapp.sh"
```

```diff
--- /dev/null
+++ b/examples/xApp/c/slice/xapp_ul_slice_ctrl.c
@@ -0,0 +1,262 @@
+/*
+ * Uplink slice control xApp.
+ *
+ * FlexRIC's own xapp_slice_moni_ctrl hardcodes its slice configuration and
+ * fills only the downlink section, setting add_ul->len_slices = 0. This one
+ * takes the uplink allocation from the environment so an allocation vector can
+ * be driven from a shell, a script or a policy without recompiling between
+ * runs, which is what makes a sweep possible.
+ *
+ * Usage
+ *   UL_SLICES="1:12 2:20 3:8"      absolute resource blocks per slice
+ *   UL_SLICES="1:0.25 2:0.40"      fraction of the cell per slice
+ *   UL_SLICE_DELETE="1 2 3"        remove these slices instead
+ *   UL_SLICE_SST=1                 service type written into each label
+ *   UL_SLICE_MONITOR=1             also subscribe to slice indications
+ *
+ * A value containing a decimal point is sent as NVS reserved capacity, and an
+ * integer is sent as a static range whose width is the requested block count.
+ * The ranges are laid out contiguously so the request reads as a genuine
+ * partition in a packet capture, even though the gNB honours only the width.
+ *
+ * Slice indications are NOT subscribed to by default. The OAI agent still
+ * fills them from FlexRIC's random test data generator, so the numbers would
+ * be synthetic. Set UL_SLICE_MONITOR=1 if you want to see them anyway.
+ */
+
+#include "../../../../src/xApp/e42_xapp_api.h"
+#include "../../../../src/util/alg_ds/alg/defer.h"
+#include "../../../../src/util/time_now_us.h"
+#include "../../../../src/sm/slice_sm/slice_sm_id.h"
+
+#include <assert.h>
+#include <stdio.h>
+#include <stdlib.h>
+#include <string.h>
+#include <unistd.h>
+
+#define MAX_UL_SLICES 8
+
+typedef struct {
+  uint32_t id;
+  bool fractional;
+  uint32_t prb;   /* when absolute */
+  float pct;      /* when fractional */
+} req_slice_t;
+
+static int parse_slices(const char *spec, req_slice_t *out, int max)
+{
+  int n = 0;
+  char *dup = strdup(spec);
+  assert(dup != NULL);
+  for (char *tok = strtok(dup, " ,\t"); tok != NULL && n < max; tok = strtok(NULL, " ,\t")) {
+    char *colon = strchr(tok, ':');
+    if (colon == NULL) {
+      fprintf(stderr, "skipping '%s', expected <id>:<value>\n", tok);
+      continue;
+    }
+    *colon = '\0';
+    out[n].id = (uint32_t)strtoul(tok, NULL, 0);
+    const char *v = colon + 1;
+    if (strchr(v, '.') != NULL) {
+      out[n].fractional = true;
+      out[n].pct = strtof(v, NULL);
+    } else {
+      out[n].fractional = false;
+      out[n].prb = (uint32_t)strtoul(v, NULL, 0);
+    }
+    n++;
+  }
+  free(dup);
+  return n;
+}
+
+/* Match FlexRIC's own allocation convention exactly: len bytes, no terminator,
+   so that free_slice_ctrl_msg frees what it expects to free. */
+static void set_str(char **dst, uint32_t *len, const char *src)
+{
+  *len = (uint32_t)strlen(src);
+  *dst = malloc(*len);
+  assert(*dst != NULL && "memory exhausted");
+  memcpy(*dst, src, *len);
+}
+
+static void fill_ul_slices(slice_conf_t *add, const req_slice_t *req, int n, uint8_t sst,
+                           const char *sched)
+{
+  /* Downlink is left empty. This gNB implements uplink slicing only, and
+     sending a downlink section it would ignore would misrepresent the request. */
+  ul_dl_slice_conf_t *dl = &add->dl;
+  set_str(&dl->sched_name, &dl->len_sched_name, "PF");
+  dl->len_slices = 0;
+
+  ul_dl_slice_conf_t *ul = &add->ul;
+  /* The scheduler name carries the work-conserving choice to the gNB. */
+  set_str(&ul->sched_name, &ul->len_sched_name, sched);
+  ul->len_slices = (uint32_t)n;
+  ul->slices = calloc(ul->len_slices, sizeof(fr_slice_t));
+  assert(ul->slices != NULL && "memory exhausted");
+
+  uint32_t cursor = 0;
+  for (int i = 0; i < n; i++) {
+    fr_slice_t *s = &ul->slices[i];
+    s->id = req[i].id;
+
+    char label[32];
+    snprintf(label, sizeof(label), "sst=%u", sst);
+    set_str(&s->label, &s->len_label, label);
+    set_str(&s->sched, &s->len_sched, "PF");
+
+    if (req[i].fractional) {
+      s->params.type = SLICE_ALG_SM_V0_NVS;
+      s->params.u.nvs.conf = SLICE_SM_NVS_V0_CAPACITY;
+      s->params.u.nvs.u.capacity.u.pct_reserved = req[i].pct;
+      printf("  UL slice %u  sst %u  reserved capacity %.3f\n", s->id, sst, req[i].pct);
+    } else {
+      s->params.type = SLICE_ALG_SM_V0_STATIC;
+      s->params.u.sta.pos_low = cursor;
+      s->params.u.sta.pos_high = cursor + (req[i].prb > 0 ? req[i].prb - 1 : 0);
+      cursor += req[i].prb;
+      printf("  UL slice %u  sst %u  PRB [%u, %u]  width %u\n",
+             s->id, sst, s->params.u.sta.pos_low, s->params.u.sta.pos_high, req[i].prb);
+    }
+  }
+}
+
+static void fill_ul_delete(del_slice_conf_t *del, const char *spec)
+{
+  uint32_t ids[MAX_UL_SLICES];
+  uint32_t n = 0;
+  char *dup = strdup(spec);
+  assert(dup != NULL);
+  for (char *tok = strtok(dup, " ,\t"); tok != NULL && n < MAX_UL_SLICES; tok = strtok(NULL, " ,\t"))
+    ids[n++] = (uint32_t)strtoul(tok, NULL, 0);
+  free(dup);
+
+  del->len_dl = 0;
+  del->len_ul = n;
+  if (n > 0) {
+    del->ul = calloc(n, sizeof(uint32_t));
+    assert(del->ul != NULL);
+    for (uint32_t i = 0; i < n; i++) {
+      del->ul[i] = ids[i];
+      printf("  remove UL slice %u\n", ids[i]);
+    }
+  }
+}
+
+static void sm_cb_slice(sm_ag_if_rd_t const *rd)
+{
+  assert(rd != NULL);
+  assert(rd->type == INDICATION_MSG_AGENT_IF_ANS_V0);
+  assert(rd->ind.type == SLICE_STATS_V0);
+  printf("SLICE indication, latency %ld us. NOTE: the OAI agent still fills "
+         "these from a test data generator, so treat them as synthetic.\n",
+         time_now_us() - rd->ind.slice.msg.tstamp);
+}
+
+int main(int argc, char *argv[])
+{
+  const char *spec = getenv("UL_SLICES");
+  const char *del_spec = getenv("UL_SLICE_DELETE");
+  const char *sst_env = getenv("UL_SLICE_SST");
+  const bool monitor = getenv("UL_SLICE_MONITOR") != NULL;
+  /* UL_SLICE_RESIDUE selects how unclaimed blocks are treated.
+     hard (default), prop, or greedy. UL_SLICE_WC=1 still selects greedy. */
+  const char *rm = getenv("UL_SLICE_RESIDUE");
+  const char *sched = "PF";
+  if (rm && (strstr(rm, "prop") || strstr(rm, "PROP"))) sched = "PF_PROP";
+  else if (rm && (strstr(rm, "greedy") || strstr(rm, "hard") == NULL && strstr(rm, "wc"))) sched = "PF_WC";
+  else if (getenv("UL_SLICE_WC")) sched = "PF_WC";
+  const uint8_t sst = sst_env ? (uint8_t)strtoul(sst_env, NULL, 0) : 1;
+
+  if (spec == NULL && del_spec == NULL) {
+    fprintf(stderr,
+            "Nothing to do. Set one of:\n"
+            "  UL_SLICES=\"1:12 2:20\"      absolute resource blocks\n"
+            "  UL_SLICES=\"1:0.25 2:0.40\"  fraction of the cell\n"
+            "  UL_SLICE_DELETE=\"1 2\"      remove slices\n");
+    return 1;
+  }
+
+  fr_args_t args = init_fr_args(argc, argv);
+  init_xapp_api(&args);
+  sleep(1);
+
+  e2_node_arr_xapp_t nodes = e2_nodes_xapp_api();
+  defer({ free_e2_node_arr_xapp(&nodes); });
+  assert(nodes.len > 0 && "no E2 node connected");
+  printf("Connected E2 nodes = %d\n", nodes.len);
+
+  sm_ans_xapp_t *handle = NULL;
+  if (monitor) {
+    handle = calloc(nodes.len, sizeof(sm_ans_xapp_t));
+    assert(handle != NULL);
+  }
+
+  for (size_t i = 0; i < nodes.len; i++) {
+    bool has_slice_sm = false;
+    for (size_t j = 0; j < nodes.n[i].len_rf; j++)
+      if (nodes.n[i].rf[j].id == SM_SLICE_ID)
+        has_slice_sm = true;
+    if (!has_slice_sm) {
+      printf("node %zu does not declare RAN function %d, skipping\n", i, SM_SLICE_ID);
+      continue;
+    }
+
+    if (monitor) {
+      const char *inter_t = "5_ms";
+      handle[i] = report_sm_xapp_api(&nodes.n[i].id, SM_SLICE_ID, (void *)inter_t, sm_cb_slice);
+      assert(handle[i].success == true);
+      sleep(1);
+    }
+
+    if (spec != NULL) {
+      req_slice_t req[MAX_UL_SLICES];
+      int n = parse_slices(spec, req, MAX_UL_SLICES);
+      if (n == 0) {
+        fprintf(stderr, "no usable slice specifications in UL_SLICES\n");
+        break;
+      }
+      printf("sending SLICE CONTROL ADD to node %zu, scheduler \"%s\"\n", i, sched);
+      slice_ctrl_req_data_t msg = {0};
+      msg.msg.type = SLICE_CTRL_SM_V0_ADD;
+      fill_ul_slices(&msg.msg.u.add_mod_slice, req, n, sst, sched);
+      control_sm_xapp_api(&nodes.n[i].id, SM_SLICE_ID, &msg);
+      free_slice_ctrl_msg(&msg.msg);
+      sleep(1);
+    }
+
+    if (del_spec != NULL) {
+      printf("sending SLICE CONTROL DEL to node %zu\n", i);
+      slice_ctrl_req_data_t msg = {0};
+      msg.msg.type = SLICE_CTRL_SM_V0_DEL;
+      fill_ul_delete(&msg.msg.u.del_slice, del_spec);
+      control_sm_xapp_api(&nodes.n[i].id, SM_SLICE_ID, &msg);
+      /* free_slice_ctrl_msg is deliberately NOT called on the delete message.
+         It segfaults on a del_slice_conf_t carrying an uplink list and an empty
+         downlink one, which is the reverse of the shape FlexRIC's own example
+         builds and evidently the only shape its free path was tested against.
+         The message has already been sent and acknowledged by this point and
+         the process exits moments later, so the kernel reclaims the memory.
+         Crashing after a successful control action is far worse than leaking
+         a few bytes at exit. */
+      sleep(1);
+    }
+  }
+
+  if (monitor) {
+    sleep(5);
+    for (int i = 0; i < nodes.len; i++)
+      if (handle[i].success)
+        rm_report_sm_xapp_api(handle[i].u.handle);
+    free(handle);
+  }
+
+  sleep(1);
+  while (try_stop_xapp_api() == false)
+    usleep(1000);
+
+  printf("done. Check the gNB log for [SLICE] CONTROL ADD.\n");
+  return 0;
+}
```

### A.7.5 Inspect the two legacy installers as a unit

`apply.sh` copies the two scheduler source files and backs up the original handler before installing its replacement. It edits the MAC header, adds the source to `MAC_NR_SRC` and injects the begin/cap/charge hooks in `pf_ul()`. `install-xapp.sh` copies the C file and appends the CMake target if absent. The source text follows. Inspect the argument and target paths at the top of each script before use. The bundled hooks use the snapshot-style API while the loose files use three residue modes. The source-only gate is inspection of that call/definition mismatch.

**Before you start.** Use a disposable rehearsal checkout. The CMake build in the legacy xApp installer needs the dependencies configured in Chapter 10.

**Steps.**

1. Inspect the legacy installer and compare its injected hook arguments with the shipped header before considering any build. In the parent script, `CHECK_ONLY=1` stops after the anchor check. It does not verify C argument types.
2. Use the numbered route in §A.10 for the Chapter 10 procedure.

**Check.** Identify each caller that uses a different number or interpretation of arguments than the paired definition. The legacy sources are readable as a record of the edits. Treat the build gate as open until the mismatch is reconciled.

**If it goes wrong.** An edit anchor not found or found twice means the file is a different stage. Leave the rehearsal copy and compare a known starting commit. The xApp installer's build must be judged from its actual compiler exit/output and target age.

> **With an AI agent.** Provide the two installers and the exact header/source versions in a disposable checkout.
>
> ```text
> Read the injection anchors and identify each call with a mismatched API.
> Show the untouched source status and quote the exact caller and declaration.
> Use source inspection only.
> ```
>
> The human reviews the results and follows the numbered route for a build.

**Carrier** [`apply.sh`](../ran/oai/patches/oai-ul-slicing/apply.sh).

```bash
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
```

**Carrier** [`install-xapp.sh`](../ran/oai/patches/oai-ul-slicing/install-xapp.sh).

```bash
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
```

## A.8 The upstream 7.2x fronthaul integration patch

**What we are doing.** Identify the extra source dependency for a physical split-7.2x O-RU. **FHI (Fronthaul Interface)** is the library interface between OAI and the radio-side processing. **O-RAN SC (O-RAN Software Community)** publishes the separate `phy` source, and `xran` is the library built from its fronthaul code.

**Why.** OAI ships `cmake_targets/tools/oran_fhi_integration_patches/F/oaioran_F.patch` in the upstream tree to adapt the F-release library for its build. It changes the external library's build rules, public APIs, Ethernet I/O, control-plane packing, compression, timing and packet processing. It is an upstream OAI integration patch for **O-RAN SC `phy` checked out at `oran_f_release_v1.0`**. The kit routes in §A.10 have no dependency on this external repository.

**Before you start.** For a 7.2x build use §6.16.3 and the “F release” subsection of `$OAI_DIR/doc/ORAN_FHI7.2_Tutorial.md`. In simulated mode use the n77 configuration twin in §6.16.8. In conducted mode meet the complete §6.16 fronthaul requirements and then budget the vendor RF test path. In OTA mode use those same control and synchronisation gates and the authorised antenna-side test. S-plane timing and C/U-plane counters are physical fronthaul gates in the latter two modes. TDD timing in the tested n77 twin is unrelated to the FDD split-8 example's simultaneous separate paths.

**Steps.**

1. Inspect the patch from OAI. `git apply --stat` lists target paths without applying it. In the separate cloned `phy` tree the tutorial's command is `git checkout oran_f_release_v1.0`. Chapter 6 owns the library build and the reference configuration.

   ```bash
   # on the O-DU host, source review only
   git -C "$OAI_DIR" apply --stat "$OAI_DIR/cmake_targets/tools/oran_fhi_integration_patches/F/oaioran_F.patch"
   ```

   You should see entries beginning under `fhi_lib/`, including `fhi_lib/lib/Makefile`, `fhi_lib/lib/ethernet/ethdi.c` and `fhi_lib/lib/api/xran_fh_o_du.h`.

2. In the tutorial's `~/phy` F-release checkout, apply only after the forward check returns zero. The apply step changes the external checkout.

   ```bash
   # on the O-DU host, with the tutorial's F-release phy checkout
   git -C "$HOME/phy" apply --check "$OAI_DIR/cmake_targets/tools/oran_fhi_integration_patches/F/oaioran_F.patch" &&
     git -C "$HOME/phy" apply "$OAI_DIR/cmake_targets/tools/oran_fhi_integration_patches/F/oaioran_F.patch"
   ```

**Check.** A successful source gate is quiet. The patch must be reverse-applicable in the external tree.

```bash
# on the O-DU host
git -C "$HOME/phy" apply --reverse --check "$OAI_DIR/cmake_targets/tools/oran_fhi_integration_patches/F/oaioran_F.patch" &&
  printf '%s\n' 'PASS: upstream FHI patch present in phy'
```

You should see:

```text
PASS: upstream FHI patch present in phy
```

> **Not verified in our lab:** Confirm that the F-release patch applies at your external `phy` pin, then build the library and verify O-RU bring-up using §6.16.

**If it goes wrong.** An error referencing `fhi_lib/` from the OAI root points to the wrong target repository. An error in the external root calls for checking the tag and local changes before any application. A missing library at OAI launch is a link/build issue. An inactive association or late packets at the physical fronthaul are separate tests in §6.16.6.

> **With an AI agent.** Share the local patch, both source IDs and the tutorial. Permit inspection and forward/reverse checks in disposable trees.
>
> ```text
> Identify the repository expected by this patch. Show the checked tag and
> build/API paths. Run a source-only applicability check before proposing a
> build. Leave the NIC, timing service and O-RU settings under human control.
> ```
>
> The human reviews the target commit and separately verifies the fronthaul.

## A.9 Changes that live outside OAI and FlexRIC

**What we are doing.** Review the configuration and service changes behind the working deployment. **Helm** renders and installs sets of Kubernetes resources called charts. A Kubernetes **Service** provides a stable name and selected workload endpoints. **PFCP (Packet Forwarding Control Protocol)** connects the **SMF (Session Management Function)** to the **UPF (User Plane Function)** on **N4**. A **headless Service** arranges DNS answers from the workload endpoints without allocating a virtual Service address. **DNS (Domain Name System)** resolves names to addresses.

**Why.** An unchanged modem can fail after the network's temporary identity, peer address, offered codec or kernel state changes. The fixes here belong to the component that owns the behaviour. Use the render, install and recovery gates where each is introduced.

Table A-3: Non-series changes and their owners.

| Change and owner | Exact source anchors | What to check |
|---|---|---|
| Cell identity first, §3.2.3 | `cloud/open5gs/values/5gSA-values.yaml.tmpl`, `amf.config.guamiList` starts with `{mcc: "${MCC}", mnc: "${MNC}"}`; UERANSIM 999/70 follows. `taiList`, `plmnList` and `nrf.config.servingList` cover both. | **GUAMI (Globally Unique AMF Identifier)** names the **AMF (Access and Mobility Management Function)**. The recorded Open5GS path used the first GUAMI when building the **5G-GUTI (5G Globally Unique Temporary Identifier)**. Keep the cell's **PLMN (Public Land Mobile Network)** first so temporary and broadcast identities agree. Fault O11 manifested as re-registration about every two minutes. Check rendered order and fresh subscriber registration. |
| SMF configuration, §§3.2.2, 3.8, 9.3–9.4 | Same values template, `smf.customOpen5gsConfig`. Find `no_pfcp_rr_select: true`, both `pfcp.client.upf` names and DNN lists, `session`, `p-cscf` and `mtu`. | **DNN (Data Network Name)** selects the packet service. An unmatched DNN should not be handed to another UPF by round-robin fallback. The Session Management configuration must carry the right gateways, **MTU (Maximum Transmission Unit)** and IMS proxy. Confirm the selected peer and session pool by traffic, in addition to inspecting the rendered values. |
| Headless PFCP, §§3.4–3.5, 9.3–9.4 and 11.9 | `cloud/open5gs/services/upf-pfcp-headless.yaml` and the named `ims-upf-pfcp` document in `cloud/ims/30-ims-core.yaml`: `clusterIP: None` and `publishNotReadyAddresses: true`; `advertise: open5gs-upf-pfcp` in the internet values, and `advertise: ims-upf-pfcp.ims.svc.cluster.local` in `cloud/ims/src/ims-upf/upf.yaml`. | Direct DNS answers let peers associate before readiness and avoid the virtual address translation implicated in O4/I1. N3 remains a separately reachable user-packet endpoint at `$UPF_N3_IP` or `$IMS_UPF_N3_IP`. Compare current endpoints, advertised names, both PFCP associations after IMS and current N3 paths. |
| Peer restart order, §§3.8, 9.4, 11.9, 12.8 | `cloud/ims-deploy.sh` begins with the dependency comment `Then restart SMF -> AMF -> gNB so the SMF resolves ims-upf-pfcp`. | Wait for fresh stable peer associations and a fresh NG Setup before user tests. Confirm current attached UEs and agree a quiet window first. Recheck after any later pod move. |
| IMS socket and N5 policy, §§9.3–9.5 | `cloud/ims/src/pcscf/kamailio_pcscf.cfg`, `route[PIN_SOCKET]`, and the N5 Application Function configuration. **IMS (IP Multimedia Subsystem)** supplies multimedia signalling. The **P-CSCF (Proxy Call Session Control Function)** is a UE's first session-signalling hop. **N5** connects the application function to core policy. | Pin the core-facing outgoing socket on the dual-homed proxy. Fault I2 was reaching from the UE-side address. N5 requests need the Application Function user-agent identity (I4). Verify the selected socket and accepted policy, then actual media. |
| Video offer normalisation, §§9.8, 9.11 | `cloud/ims/src/pcscf/kamailio_pcscf.cfg`, `route[SDP_NORMALIZE_VIDEO]`. `cloud/ims/src/pcscf/route/mo.cfg` calls it before policy and media-side processing. **SDP (Session Description Protocol)** offers media formats and addresses. | Match INVITE/UPDATE with SDP and `42C01F`. Replace it by `428016`, cap the targeted `b=AS:2158` line at `384`, remove stale `sprop-parameter-sets`, commit edits, remove H265 and the two High payloads if both exact `fmtp` patterns match, and commit again. Read the resulting SDP and require accepted ports and two-way pictures/audio, with current QoS add/release evidence. Video added or removed mid-call remains a separate recorded limitation. |
| Node tuning, §§2.7, 2.10, 11.6 | `cloud/k8s-base/node-prep.sh`; `cloud/k8s-base/sysctl/k8s.conf` sets bridge IPv4/IPv6 filtering and IPv4 forwarding to 1. It sets `fs.inotify.max_user_instances = 8192` and `fs.inotify.max_user_watches = 1048576`. | `sysctl` reads or writes kernel settings. The bridge settings admit filtering of bridged traffic and forwarding routes packets. **inotify** is the file-change notification facility. The file-watch limits address the recorded shared watcher exhaustion. Check loaded modules, live values and the kubelet/container readiness gates. |
| N2 association state, §§2.7, 3.5, 12.8 | `cloud/k8s-base/sysctl/90-sctp-conntrack.conf` sets `net.netfilter.nf_conntrack_sctp_timeout_established = 432000`. | Connection tracking records packet flow state. The previous 210-second established timeout could discard an idle N2 SCTP association. Require the configured seconds value and subsequent stable protocol observations. |
| Tunnel routing, §§2.12, 11.2, 11.6 | `cloud/k8s-base/sysctl/99-wg.conf` sets IPv4 forwarding to 1 and `net.ipv4.conf.all.rp_filter = 2`. | **WireGuard** carries packets over an encrypted tunnel. Value 2 selects loose source-route filtering for the tunnel topology. Verify the outgoing and returning route, authenticated handshake and packet budget for the selected path. |
| Portable build edit, §4.5 | `ran/oai/portable/build-in-container.sh` runs `sed -i 's/-mno-avx512f -march=native/-mno-avx512f -march=x86-64-v3 -mtune=generic/' CMakeLists.txt`. It sets E2AP/KPM versions and the GCC 13 toolchain for the E2 build; `patchelf --set-rpath` sets shared-library search paths in the package. | The selected CPU instructions and load paths determine whether the package starts on the target. Check its digest, `BUILD_INFO`, executable dependencies, and the Chapter 4 end-to-end simulation. Packaging a native build in `ran/oai/package-build.sh` cannot change the original compiler's target. |

![Figure A-2: The PFCP Service and the two transport paths](images/diagrams/appA-core-pfcp.svg)

*Figure A-2: The gNB uses stable N2 and N3 addresses. The SMF resolves the two headless N4 names to the current UPF endpoints.*

The render mechanism keeps the same public identity and addresses in each owner. In `scripts/render.sh`, trace the explicit input profile, each output under `rendered/$SITE` and the writing of `env.sh`. The values gate in §3.2 and the frequency/config gate in §6.8 check different outputs of that step. For FDD n1 the gNB has two independently checked channels. For TDD n78 use an equal centre in both directions and an explicit slot pattern. Source-side core identity and two peer names follow the service design in either case.

## A.10 Apply a whole selected route in one shot

**What we are doing.** Apply one complete route to a clean, pinned OAI checkout with its pinned local FlexRIC and common submodules. The script also prepares a separate controller clone. All copies and object reads stay local.

**Why.** A failed context check should stop before the next patch makes the state harder to understand. The embedded and independent FlexRIC copies originally share one pin but have different functions. The script preserves that build boundary.

**Before you start.** Obtain the local unmodified pin and its two initialised submodules as described in Chapter 4. Use a disposable checkout. `$OAI_DIR` must point to it. An already restored checkout fails this input requirement. `$KIT` must be absolute, with the Appendix A companion files at the same revision. This step needs Bash, Git and GNU `patch`. Pass the KPM filter target explicitly to GNU `patch` so the same command also works with earlier copies of the diff. The independent clone is made under your home directory with a unique generated path. No new site variable is needed.

**Steps.**

1. Run the block with `snapshot` for the book route plus embedded E2 fixes. Change only that argument to `standalone` for the smaller rehearsal. Start from a clean checkout for each invocation. Keep the printed controller directory with the evidence. The checkout paths or patch names inside the block are script-local values.
2. Before the parent changes, the script checks the parent, the child and the common pin, and checks worktree status. It stages the controller patches in their builder order without opening a socket. `--fuzz=0` requires exact context lines. The controller whitespace check excludes blank characters at end of line because the original RIC replacement diff introduces them in its iApp changes. Other Git whitespace rules still apply. The parent and embedded checks use the ordinary whitespace rules.
3. The helper checks before each Git apply and reverse-checks that hunk set immediately afterwards. It does this before the next patch can alter surrounding context. The snapshot branch checks the three new paths before copying and compares each result to its source. The marker lines record the gNB fixes and the embedded E2 fixes in the kit builders’ `.netlabs-patches` format. The standalone route skips SIB8 for the CMake context reason in §A.4.8.

```bash
# on the RAN host or source-review workstation, with a disposable clean $OAI_DIR
source ~/lab.env
bash -s -- snapshot <<'BASH'
set -euo pipefail
trap 'printf "STOP: source gate or patch failed at script line %s\n" "$LINENO" >&2' ERR
export LC_ALL=C GIT_ALLOW_PROTOCOL=file GIT_TERMINAL_PROMPT=0
case "${1-}" in
  snapshot|scheduler|standalone) ;;
  *) printf '%s\n' 'STOP: select snapshot, scheduler or standalone' >&2; exit 2 ;;
esac

cd "$OAI_DIR"
[[ "$(git rev-parse --show-toplevel)" = "$(pwd -P)" ]]
[[ "$(git rev-parse HEAD)" = "$(cat "$KIT/ran/oai/BASE_COMMIT")" ]]
[[ "$(git -C openair2/E2AP/flexric rev-parse --show-prefix)" = '' ]]
[[ "$(git -C openair2/E2AP/flexric rev-parse HEAD)" =    "$(git rev-parse HEAD:openair2/E2AP/flexric)" ]]
for tree in . openair2/E2AP/flexric; do
  [[ -z "$(git -C "$tree" status --porcelain=v1 --untracked-files=all --ignore-submodules=none)" ]]
done
[[ "$(git -C openair2/E2AP/flexric/ci-scripts/common rev-parse --show-prefix)" = '' ]]
[[ "$(git -C openair2/E2AP/flexric/ci-scripts/common rev-parse HEAD)" = \
   "$(git -C openair2/E2AP/flexric rev-parse HEAD:ci-scripts/common)" ]]

apply_checked() {
  git -C "$1" apply --check "${@:3}" "$2"
  git -C "$1" apply "${@:3}" "$2"
  git -C "$1" apply --reverse --check "${@:3}" "$2"
  printf 'APPLIED %s\n' "$(basename "$2")"
}

# Stage the controller in a separate clone before changing the parent or child.
controller=$(mktemp -d "$HOME/appendix-a-controller.XXXXXX")
git clone --quiet --local --no-hardlinks openair2/E2AP/flexric "$controller"
[[ "$(git -C "$controller" rev-parse HEAD)" = "$(git rev-parse HEAD:openair2/E2AP/flexric)" ]]
(
  cd "$controller"
  rmdir ci-scripts/common
  git clone --quiet --local --no-hardlinks "$OAI_DIR/openair2/E2AP/flexric/ci-scripts/common" ci-scripts/common
  git -C ci-scripts/common -c advice.detachedHead=false checkout --quiet --detach \
    "$(git rev-parse HEAD:ci-scripts/common)"
  patch --batch --forward --fuzz=0 --dry-run -p0 examples/xApp/c/monitor/xapp_kpm_moni.c \
    < "$KIT/ran/oai/patches/xapp_kpm_moni-snssai-filter.patch"
  patch --batch --forward --fuzz=0 -p0 examples/xApp/c/monitor/xapp_kpm_moni.c \
    < "$KIT/ran/oai/patches/xapp_kpm_moni-snssai-filter.patch"
  for patch_file in flexric-netlabs-ric.patch flexric-ric-e2-node-replace.patch; do
    patch --batch --forward --fuzz=0 --dry-run -p1 < "$KIT/ran/ric/patches/$patch_file"
    patch --batch --forward --fuzz=0 -p1 < "$KIT/ran/ric/patches/$patch_file"
  done
  git -c core.whitespace=-blank-at-eol diff --check
)
printf '%s\n' 'PASS: independent FlexRIC controller patch order'

case "$1" in
  snapshot)
    for dest in openair2/LAYER2/NR_MAC_gNB/nr_ul_slicing.c \
      openair2/LAYER2/NR_MAC_gNB/nr_ul_slicing.h \
      openair2/E2AP/flexric/examples/xApp/c/slice/xapp_ul_slice_ctrl.c; do
      [[ ! -e "$dest" && ! -L "$dest" ]]
    done
    apply_checked . "$KIT/ran/oai/snapshot/tracked-changes.diff" \
      --exclude=openair2/E2AP/flexric
    cp -R "$KIT/ran/oai/snapshot/new-files/." .
    for dest in openair2/LAYER2/NR_MAC_gNB/nr_ul_slicing.c \
      openair2/LAYER2/NR_MAC_gNB/nr_ul_slicing.h \
      openair2/E2AP/flexric/examples/xApp/c/slice/xapp_ul_slice_ctrl.c; do
      cmp "$KIT/ran/oai/snapshot/new-files/$dest" "$dest"
    done
    apply_checked openair2/E2AP/flexric "$KIT/ran/oai/snapshot/flexric-submodule.diff"
    for patch_file in gnb-cell-broadcast-sib8.patch gnb-msg3-phr-loop.patch; do
      apply_checked . "$KIT/ran/oai/patches/$patch_file"
      printf '%s\n' "${patch_file%.patch}" >> .netlabs-patches
    done
    for patch_file in gnb-e2-no-ric.patch gnb-e2-agent-robust.patch; do
      apply_checked openair2/E2AP/flexric "$KIT/ran/oai/patches/$patch_file"
      printf '%s\n' "${patch_file%.patch}" >> .netlabs-patches
    done
    test -s openair2/LAYER2/NR_MAC_gNB/nr_pws.c
    ;;
  standalone)
    for patch_file in nrue-rf-bandwidth nrue-ssb-frame-edge nrue-prach-amplitude \
      gnb-reestablishment-fallback gnb-pdusession-nas-pdu-optional \
      gnb-pdusession-modify-qos-flows; do
      apply_checked . "$KIT/ran/oai/patches/$patch_file.patch"
    done
    apply_checked . "$KIT/book/tools/ch04-build-helper.patch"
    apply_checked . "$KIT/ran/oai/patches/gnb-msg3-phr-loop.patch"
    ;;
esac

# Report untracked additions explicitly alongside the tracked diff.
git diff --check
git -C openair2/E2AP/flexric diff --check
for tree in . openair2/E2AP/flexric "$controller"; do
  git -C "$tree" diff --stat
  git -C "$tree" ls-files --others --exclude-standard
done
printf 'PASS: %s source route at the pinned bases\n' "$1"
printf 'Controller source: %s\n' "$controller"
BASH
```

You should see the following lines in order among the file statistics for the snapshot selection:

```text
PASS: independent FlexRIC controller patch order
APPLIED tracked-changes.diff
APPLIED flexric-submodule.diff
APPLIED gnb-cell-broadcast-sib8.patch
APPLIED gnb-msg3-phr-loop.patch
APPLIED gnb-e2-no-ric.patch
APPLIED gnb-e2-agent-robust.patch
PASS: snapshot source route at the pinned bases
```

Then `Controller source:` names the actual clone directory. The scheduler run prints the thirteen filenames in order and `PASS: scheduler source route at the pinned bases`. The standalone run prints the eight applied files and `PASS: standalone source route at the pinned bases`. These are source-only observations. All three routes passed the source checks at the recorded pins.

**Check.** Require the corresponding `PASS`, both original commit IDs and the expected files for your selection. Inspect the tracked and added path lists. The representative source stems below apply to the snapshot branch with E2.

```bash
# on the RAN host or source-review workstation
git -C "$OAI_DIR" rev-parse HEAD
git -C "$OAI_DIR/openair2/E2AP/flexric" rev-parse HEAD
test -s "$OAI_DIR/openair2/LAYER2/NR_MAC_gNB/nr_pws.c" &&
  rg -Fq 'PHR without an UL HARQ process' "$OAI_DIR/openair2/LAYER2/NR_MAC_gNB/gNB_scheduler_ulsch.c" &&
  rg -Fq 'without a pending E2 SETUP-REQUEST' "$OAI_DIR/openair2/E2AP/flexric/src/agent/msg_handler_agent.c" &&
  printf '%s\n' 'PASS: snapshot broadcast, Msg3 progress and E2 setup paths present'
```

You should see:

```text
c1462838b2f8a007bbd33e34c2be61cb3846ad5b
6a595d8b243601b7148f60b5cb2cec47658e58c5
PASS: snapshot broadcast, Msg3 progress and E2 setup paths present
```

Follow Chapter 4 for the compiled binaries, Chapter 7 for the UE radio functions, Chapter 8 for reconnect, Chapter 9 for media and broadcast, Chapter 10 for E2 and scheduler evidence, and Chapter 12 for parser progress. Work in the table's mode order. Source application alone leaves those runtime gates open.

**If it goes wrong.** A failed input check indicates the wrong root, changed source, missing child tree or another commit. A failed patch gives the file and hunk. Keep the failed review directory, inspect the actual contents with the matching catalogue and retry in a fresh copy once you know the cause. A nonempty partially patched source tree must not be used as a new base. If a compiled binary appears to lack a verified change, identify which build directory produced it and check the executable actually launched.

> **With an AI agent.** Provide the source pins, §A.10 and the selected route. Permit fresh local clones and source checks only.
>
> ```text
> Rehearse this exact source route against disposable pinned trees. Show the
> actual patch/check output, both final object IDs, new-file lists and the
> tracked diff summary. Preserve the failing hunk and stage if anything
> fails. Do not build or start a modem or controller.
> ```
>
> The human reviews the final changes before building and owns each later radio-mode gate.

## A.11 Gates, terms and where we go next

- Record both pins, the selected route, all forward/reverse gates and the full changed-file lists.
- Record the separate controller clone and its independent patch check. If using 7.2x, also record the separate external `phy` pin and FHI patch gate when performed.
- Record which source produced each binary in Chapter 4 or Chapter 10. Attach the Chapter 7–10 and 12 test-mode evidence to the same recorded build.
- Confirm the core values and Services in the chapter that deploys them. Source review alone is the gate in this appendix.

**Terms introduced in this appendix.** Patch and hunk — source changes and their contiguous blocks. Base commit, tracked file and submodule — pinned starting version, file managed by Git and versioned child repository. FDD/TDD — separated frequencies or time intervals for the two directions. OAI, FlexRIC, E2 and xApp — modem software, controller software, their interface and an application of that controller. FHI and O-RU — fronthaul library interface and the 7.2x radio unit. PFCP and headless Service — UPF control protocol and Service DNS without a virtual address. GUAMI and 5G-GUTI — the AMF identity and the temporary subscriber-device identity that contains it. SDP — the media offer description. Source applicability — the patch fits its intended stage with the expected context.

The [offline restore helper](tools/ch04-restore-offline.py), [kit installer](../ran/oai/get-oai.sh), [portable builder](../ran/oai/portable/build-in-container.sh), [RIC builder](../ran/ric/cluster/build-in-container.sh) establish these routes. Use the [bill of materials](appendix-d-bill-of-materials.md) for a test system that can close the relevant mode gates and [Appendix E](appendix-e-worksheets.md) for the evidence record.

# Appendix E — Worksheets

At the end of this appendix you will have a printable record of the lab's addresses, spectrum, cell, subscriber allocations, sites and acceptance results. Allow an hour to prepare the blank record, then fill it as the relevant chapters pass. All of the preparation can be done on a workstation with the companion kit. The measurements depend on Chapters 2–12 and on which test modes you commission. Make a separate copy per site and another per material change to its configuration.

```bash
# on your workstation
source ~/lab.env      # every terminal, every host, every chapter
```

A **gate** is a required observation before progressing to the next step. Mark a gate Pass, Fail, Pending, or N/A. N/A means the procedure does not apply to the chosen scope. Give a reason. Pending means it applies but you have yet to obtain the evidence. An **evidence reference** points to the original immutable result and its checksum or a private inventory record. A **checksum** is a computed fingerprint of the exact file content. Keep names, private addresses and subscriber data out of sheets you intend to share. All example addresses and identities in the tables come from the public book conventions.

**RAN (Radio Access Network)** is the radio side of the network. A **gNB (next-generation Node B)** is the base station and a **UE (User Equipment)** is a handset or software subscriber device. **OAI (OpenAirInterface)** is the radio software. The **RF simulator (rfsim)** moves digital waveform samples between programs using TCP port 4043. **TCP (Transmission Control Protocol)** is the ordered transport used by this simulator. **RF (radio frequency)** describes the physical signal. **UERANSIM** simulates the gNB and UE protocol endpoints for the core-only exercise. It needs no waveform. **FDD (Frequency Division Duplex)** assigns separate simultaneous frequencies to the two directions, as in our n1 cell. **TDD (Time Division Duplex)** assigns directions by time on one frequency, as in the n78 reference.

**Test modes**

Table E-1: Record evidence in this mode order for each applicable chapter.

| Mode | What you need | What changes in the commands | Proves | Does not prove |
|---|---|---|---|---|
| Simulated | Compute and writable working directories for the OAI pair, or Chapter 3 core-only UERANSIM | gNB `--rfsim '--rfsimulator.[0].serveraddr' server` with `$RFSIM_GNB_ID` and `$RFSIM_NR_CELL_ID`. UE `--rfsim '--rfsimulator.[0].serveraddr' 127.0.0.1` on loopback. Copy the gNB's exact printed `-C`, `-r`, `--numerology`, `--band`, `--ssb` and paired `--CO` where applicable. For core-only acceptance use the Chapter 3 UERANSIM release, one UE per process. | The selected software path. RRCSetup proves initial radio setup, and core/packet acceptance needs independent evidence. | A physical sample clock, RF, device driver or handset result. |
| Cabled / conducted | Two real radios connected through attenuated 50-ohm coax, or a handset in a shield box coupled to its internal antenna | Remove all simulator flags. bladeRF gNB `'--RUs.[0].sdr_addrs' "*:serial=$SDR_SERIAL"` or the launcher with `--serial "$SDR_SERIAL" --tx-att "$CABLED_TX_ATT" --rxgain "$CABLED_RX_GAIN"`; UE `--usrp-args "*:serial=$UE_SDR_SERIAL" --ue-txgain "$CABLED_UE_TX_GAIN" --ue-rxgain "$CABLED_UE_RX_GAIN"`. Leave digital backoff on the approved `$TX_BACKOFF_DB`. For 7.2x use the `fhi_72` configuration in §6.16. | Real sample timing and tested radio/driver at known losses. The handset result applies to the exact enclosed fixture. | Coverage over the air or any unmeasured signal condition. |
| Over the air (OTA) | Authorised settings, Chapter 5 survey and matched antennas | Same physical selectors with gNB `--tx-att "$TX_ATT" --rxgain "$RX_GAIN"` and software UE `--ue-txgain "$UE_TX_ATT" --ue-rxgain "$UE_RX_GAIN"`; use the surveyed site profile. With an O-RU use §6.16's same fronthaul config before its authorised antenna-side test. | The actual air path and the accepted subscriber or UE hardware result there. | Conditions outside the recorded site, band, path and equipment. |

The gNB simulator option uses `[0]` because the pinned config reads a list of groups. Refer to the gNB log's `Command line parameters for OAI UE:` line instead of calculating a launch from a stale worksheet. The software UE writes `nrL1_UE_stats-0.log` into its working directory. The RF and gain assumptions in the following conducted example have no lab-run evidence.

An **SDR (software-defined radio)** converts the computer's waveform samples to/from RF. A **7.2x O-RU (Open Radio Access Network Radio Unit)** is an alternative to that split-8 device. **Split 8** describes a connection carrying samples in time order. In **7.2x**, the **O-DU (O-RAN Distributed Unit)** host sends frequency-domain samples and control over Ethernet **fronthaul** to a compatible Category A radio. **PTP (Precision Time Protocol)** synchronises these parts and **DPDK (Data Plane Development Kit)** moves Ethernet packets for OAI. §6.16 owns the procedure and the OAI `doc/ORAN_FHI7.2_Tutorial.md` is its source. Record isolated host threads and C/U/S/M (control, user, synchronisation and management) planes in this appendix. The n77 simulator twin omits the real fronthaul; the cabled and OTA O-RU modes include those gates.

The band and power you transmit at must be authorised for your site by your national regulator. Get that in writing first. Keep private authorisation documents outside anything you publish.

## E.1 Address plan

**What we are doing.** Copy role assignments from `lab.env` to a working record. A **LAN (Local Area Network)** is the directly connected lab network. **CIDR (Classless Inter-Domain Routing)** notation combines an address and prefix length. **DHCP (Dynamic Host Configuration Protocol)** leases addresses to a host. **DNS (Domain Name System)** resolves names to addresses. A **NIC (network interface card)** is a host network interface. A **pod** is the Kubernetes workload unit. A Kubernetes **Service** presents a chosen endpoint name and address; **MetalLB** allocates and advertises stable Service addresses on the lab network.

**Why.** An address on a server is different from the address of a Kubernetes Service on the same LAN. The router's DHCP leases must stay outside the static and Service ranges. The site's packet path must distinguish the gNB's **N2** control signalling, **N3** subscriber packet tunnels, and the core's **N4** forwarding control. **AMF (Access and Mobility Management Function)** owns N2 on the core side. **UPF (User Plane Function)** forwards N3 subscriber packets. **SMF (Session Management Function)** controls the UPF over N4 using **PFCP (Packet Forwarding Control Protocol)**. **IMS (IP Multimedia Subsystem)** supplies multimedia signalling, and **P-CSCF (Proxy Call Session Control Function)** is the UE's first IMS signalling point. **DNN (Data Network Name)** selects the service attached to a subscriber session.

**Before you start.** Keep separate worksheets for the direct LAN plan, optional tunnel and optional Chapter 11 deployment. `$LAB_DNS` and `$LAB_GW` may be the same device. `$CORE_IF` and `$RAN_IF` are discovered on the appropriate hosts. Leave the optional external endpoint in your restricted copy.

**Steps.**

1. On your workstation copy the proposed entries. Use your private site profile for real endpoints. Compare the rendered plan and enter the observed interface/source on the relevant device after Chapter 2. The **SCTP (Stream Control Transmission Protocol)** port carries N2 and E2 signalling. **UDP (User Datagram Protocol)** carries N3 tunnel packets and N4 control. **NGAP (Next Generation Application Protocol)** is the base station/core signalling on N2. **GTP-U (GPRS Tunnelling Protocol, User Plane)** carries subscriber packets on N3.
2. In simulated mode reserve the simulator identity and specify loopback or the authorised peer route. In conducted mode and then OTA record the actual physical site's N2/N3 addresses. The FDD and TDD differences are in the cell worksheet. The core transport checks still apply in both. For 7.2x record its fronthaul interfaces separately in Table E-13.

Table E-2: Default laboratory LAN, host and Service addresses.

| Role | Variables | Public book defaults and purpose | Your value/interface | Owner or evidence |
|---|---|---|---|---|
| Lab identity and access | `SITE`, `LAB_USER` | `mylab`, `labuser` | ______ | ______ |
| LAN and prefix | `LAB_CIDR`, `LAB_PREFIX` | `10.10.0.0/24`, `24` | ______ | ______ |
| Router, DNS | `LAB_GW`, `LAB_DNS` | `10.10.0.1` for both | ______ | ______ |
| DHCP lease span | `LAB_DHCP_START`, `LAB_DHCP_END` | `10.10.0.150–10.10.0.199` | ______ | ______ |
| Primary core | `CORE_NODE_NAME`, `CORE_NODE_IP`, `CORE_IF` | `core1`, `10.10.0.11`; interface discovered on core | ______ | ______ |
| Optional second core | `CORE2_NODE_NAME`, `CORE2_NODE_IP` | `core2`, `10.10.0.12` | ______ | ______ |
| Base-station host | `RAN_HOST_NAME`, `RAN_HOST_IP`, `RAN_IF`, `RAN_CAPTURE_IF` | `ran1`, `10.10.0.50`; discovered interface and capture interface | ______ | ______ |
| UE host | `UE_HOST_IP` | `10.10.0.60`; may be same machine as RAN when planned | ______ | ______ |
| Workstation | `WORKSTATION_IP` | `10.10.0.100` | ______ | ______ |
| Service address reservation | `METALLB_RANGE`, `METALLB_ANNOUNCE` | `10.10.0.240–10.10.0.250` (inclusive), `l2` (link-layer announcement) | ______ | ______ |
| N2 destination | `AMF_N2_IP` | `10.10.0.241`, NGAP/SCTP 38412 | ______ | ______ |
| Internet N3 destination | `UPF_N3_IP` | `10.10.0.242`, GTP-U/UDP 2152 | ______ | ______ |
| IMS N3 destination | `IMS_UPF_N3_IP` | `10.10.0.243`, GTP-U/UDP 2152 | ______ | ______ |
| Grafana dashboard | `GRAFANA_IP` | `10.10.0.244`, TCP 3000 | ______ | ______ |
| Operations web interface | `OPS_IP` | `10.10.0.245`, TCP 80 | ______ | ______ |
| Loki log store | `LOKI_IP` | `10.10.0.246`, TCP 3100 | ______ | ______ |
| Near-real-time RAN Intelligent Controller | `RIC_E2_IP` | `10.10.0.247`, E2/SCTP 36421 | ______ | ______ |
| Backup mirror | `BACKUP_MIRROR_IP` | `10.10.0.248` | ______ | ______ |
| Prometheus metrics store | `PROMETHEUS_IP` | `10.10.0.249`, TCP 9090 | ______ | ______ |
| In-cluster IMS DNS | `IMS_DNS_CLUSTER_IP`, `IMS_DOMAIN` | `10.96.53.53`, `ims.mnc001.mcc001.3gppnetwork.org` | ______ | ______ |
| N4 peer names | Chapter 3/9 charts | `open5gs-upf-pfcp`; `ims-upf-pfcp.ims.svc.cluster.local`; PFCP/UDP 8805 to current pod | ______ | ______ |

Table E-3: Workload, subscriber and optional routed networks. **MTU (Maximum Transmission Unit)** is the largest packet the interface can carry without fragmentation at the stated layer. **WireGuard** is the encrypted IP tunnel in the optional backhaul. A **mesh** connects the participating nodes to each other.

| Role | Variables | Public book defaults | Your value | Owner or evidence |
|---|---|---|---|---|
| Pod network | `POD_CIDR` | `10.244.0.0/16` | ______ | ______ |
| Cluster Service network | `SERVICE_CIDR` | `10.96.0.0/12` | ______ | ______ |
| Internet UE pool and gateway | `DNN_INTERNET`, `INTERNET_POOL`, `INTERNET_GW` | `internet`; `10.45.0.0/16`; `10.45.0.1` | ______ | ______ |
| IMS UE pool and gateway | `DNN_IMS`, `IMS_POOL`, `IMS_GW` | `ims`; `10.46.0.0/16`; `10.46.0.1` | ______ | ______ |
| P-CSCF address and UE packet size | `PCSCF_IP`, `UE_MTU` | `10.46.0.1`; 1400 bytes | ______ | ______ |
| Core transport option | `TRANSPORT`, `CP_PUBLIC_IP` | `lan`; external endpoint unset unless chosen for the optional tunnel | ______ | ______ |
| WireGuard overlay | `WG_SUBNET`, `WG_SERVER_IP`, `WG_CLIENT_IP`, `WG_PORT` | `10.200.0.0/24`, `10.200.0.1`, `10.200.0.2`, UDP 51820 | ______ | ______ |
| Chapter 11 hub overlay | `HUB_TUNNEL_CIDR`, `HUB_ENDPOINT_IP` | `10.200.0.0/24`; endpoint defaults to `$CORE_NODE_IP` | ______ | ______ |
| HA node mesh | `MESH_CIDR` | `10.202.0.0/24` | ______ | ______ |
| HA routed Service block | `SERVICE_ROUTED_CIDR` | `10.201.0.0/24`; chapter uses routed .241–.243 for core N2/N3 | ______ | ______ |
| HA pod network | `HA_POD_CIDR` | `10.245.0.0/16` | ______ | ______ |

**Check.** Compare the static addresses, DHCP reservations and the Service pool bounds. The host addresses and Services must have unambiguous owners. Reconcile the transport direction and current route with §§2.11–2.12 before attempting a session. Section 3.5 supplies the actual SCTP and PFCP gates. Record route-only and attached-traffic checks separately.

**If it goes wrong.** An interface or source in the wrong subnet calls for checking the host route and reservations before changing the AMF. In a routed site check both return and outgoing paths. A PFCP Service name must resolve to the live peer; changing the N3 address alone cannot refresh that internal association.

> **With an AI agent.** Give it the public plan and redacted route evidence only.
>
> ```text
> Compare my address worksheet to lab.env and the Chapter 2/3 checkpoints.
> Find overlapping scopes, duplicate owners and unresolved route directions.
> Show the comparison, without requesting private endpoints or credentials.
> ```
>
> The human verifies router leases and ownership on the actual network.

## E.2 Spectrum survey log

**What we are doing.** Keep one row per acquisition time, direction and receiver setup. A **spectrum survey** measures signal power across a range. A **bin** is one frequency interval in that measurement. **dB (decibels)** expresses a ratio, while **dBm** is power relative to one milliwatt and **dBFS** is relative to the receiver's digital full scale. **Gain** changes signal level. **Clipping** means the samples hit the converter's limit. **Occupancy** is the proportion exceeding the chosen measurement threshold. **Duty cycle** is the fraction of time a burst is active. A **guard** is unused frequency space at a channel edge or time space between TDD directions. Record which meaning applies.

**Why.** An empty-looking trace can be a gain, antenna, time or format error. A DL survey does not cover its paired UL. Averages can hide periodic bursts on an unpaired carrier. A saved raw source and correct units allow the next person to repeat the analysis.

**Before you start.** Choose `$NR_BAND` in OAI `common/utils/nr/nr_common.c`, `nr_bandtable[]`, with Table 5-1, then enter the actual planned limits. The **channel raster** constrains carrier references. The **synchronisation raster** separately constrains SSB placement. An **SSB (Synchronisation Signal Block)** gives radio synchronisation and broadcast information. Use §§5.4–5.8. In 7.2x, the fronthaul and synchronisation logs go in the site record. The receive-side survey still needs calibrated coverage.

**Steps.**

1. **Simulated.** Use Chapter 5's analyser self-tests and fixture. Label synthetic values and expected bin geometry. For rfsim tests keep the measured protocol evidence separate from frequency occupancy.
2. **Cabled / conducted.** Use §5.6.3's known tone and Table E-9. Record the received bin, gain step and return to the baseline. Record use of a shielded fixture and the loss chain. Never count that measurement as a site survey.
3. **OTA.** Collect the Chapter 5 repeated receive-only surveys and keep separate FDD UL/DL coverage. TDD uses the common range and the timed capture of §5.7.2. Use an appropriate authorised source for any follow-up transmit-and-receive test.

Table E-4: Copy for each capture or sweep. Defaults below describe the book's n1 survey window, which you replace after selecting a band.

| Field | Default/example to verify | Your entry or evidence |
|---|---|---|
| Site label, run name, mode, operator, date/time/timezone | Station record and acquisition time | ______ |
| Selected band, duplex, allowed limits | `$NR_BAND`, `$DUPLEX`; source row and local authority | ______ |
| Receiver model and setup | Antenna, filter, port, direction or position, driver and revision | ______ |
| Sweep DL start/stop | `$SURVEY_DL_START_HZ`, `$SURVEY_DL_STOP_HZ` = 2110000000, 2170000000 Hz | ______ |
| Sweep UL start/stop | `$SURVEY_UL_START_HZ`, `$SURVEY_UL_STOP_HZ` = 1920000000, 1980000000 Hz | ______ |
| Receiver gain/mode | `$SURVEY_GAIN` = 30; use and record manually fixed gain | ______ |
| Bin and channel width | `$SURVEY_BIN_HZ` = 100000; `$SURVEY_CHANNEL_HZ` = 10000000 | ______ |
| Frequency guard on each side | `$SURVEY_GUARD_HZ` = 500000 | ______ |
| Acquisition format, rate and scale | Native CSV or raw I/Q (in-phase and quadrature signal samples); actual divisor and units | ______ |
| Receiver health | Clipping check, stable shape, missing bins, retune artefact, acquisition errors | ______ |
| Time/coverage | Busy and quiet periods; clean sweeps count and excluded sweeps | ______ |
| Power and occupancy result | Reported units, baseline, maximum and occupancy threshold; note observed exclusions | ______ |
| Candidate extent | Lowest/highest accepted edge including guards, per direction | ______ |
| Source and plots | Original and digest; acquisition settings and derived outputs | ______ |

Table E-5: Survey calibration, TDD time and post-launch observations.

| Observation | Record | Gate reference |
|---|---|---|
| Simulated analyser fixture | Exact test output, owned synthetic data and units ______ | §5.6.3 |
| Cabled known tone | Expected/measured bin ______; reference and measured level ______; +10 dB step observed ______; baseline recovery ______ | §5.6.3; Table E-9 |
| OTA time sweep for TDD | Clock/reference ______; relevant time span ______; burst duration ______; duty cycle ______; overflow or gaps ______ | §5.7.2 |
| Candidate channel comparison | FDD paired directions or TDD common span and timing ______; interferer and protect/avoid decision ______ | §§5.7–5.9 |
| Post-launch SSB evidence | `$SURVEY_TUNE_HZ` default derives from `$DL_FREQ_HZ`; actual tune ______; sync/identity/correlation evidence ______ | §5.10; §6.12 |
| Separate system-information evidence | SIB1 (System Information Block 1) supplies cell access information; observed decode ______ | §§5.9, 7.9 |

**Check.** Require the source, correct frequency and sample scale, a known receiver level, complete coverage in the recorded time windows, and a candidate with full edge and guard clearance. For TDD compare maximum and time capture instead of averaging away bursts. Mark a candidate unqualified when a fault remains. Retain the exact self-test and acquisition gates in §§5.4–5.10.

**If it goes wrong.** Clipping or gain changes break comparability. Make a second record. A band cannot be declared empty when only a narrow receiver setup or a single quiet time was captured.

> **With an AI agent.** Provide sanitised raw-file metadata and no private site location.
>
> ```text
> Compare these capture rows against Chapter 5 units and bin geometry. Call
> out missing time coverage and direction. Report per-file evidence before
> suggesting an eligible interval. Leave transmitter control with me.
> ```
>
> The human confirms receiver setup and local requirements.

## E.3 Any-band cell parameter sheet

**What we are doing.** Use the same sheet for FR1 and FR2 with separate downlink and uplink entries. **FR1 (Frequency Range 1)** covers the lower NR bands, including shared and unlicensed bands. **FR2 (Frequency Range 2)** covers higher frequencies including millimetre wave. A **carrier** is a channel for a waveform. **Downlink (DL)** is gNB to UE and **uplink (UL)** is UE to gNB. **SCS (subcarrier spacing)** is the separation of the waveform's adjacent frequency components. A **PRB (Physical Resource Block)** is twelve adjacent subcarriers. **Numerology**, denoted μ, sets the SCS. A **slot** is a timing unit made up of symbols, the individual waveform intervals. A **frame** is the 10 ms interval within which slots are numbered. A **BWP (Bandwidth Part)** selects a portion of the frequency grid.

**Why.** The limits of the band, centre raster, occupied resource grid, SSB placement and the allowed times for access are separate constraints. A workable range on the SDR does not certify full-width emissions or UE support. Changing a BWP or a control region affects SIB1 and initial access even if the centre still looks plausible.

**Before you start.** Bring Chapter 5's source row and survey results and Chapter 6's reference for the selected mode. **NR-ARFCN (NR Absolute Radio Frequency Channel Number)** encodes a frequency. **GSCN (Global Synchronisation Channel Number)** indexes the SSB raster. **Point A** is the resource-grid frequency reference. A **CRB (Common Resource Block)** is a block numbered relative to it. **SS_REF** is the SSB reference frequency. **CORESET#0 (Control Resource Set zero)** is the initial downlink control region. **PRACH (Physical Random Access Channel)** carries the access preamble. **PCI (Physical Cell Identity)** is the physical cell identifier. **NCI (NR Cell Identity)** identifies this cell within the network. **PLMN (Public Land Mobile Network)** consists of an **MCC (Mobile Country Code)** and **MNC (Mobile Network Code)**. **TAC (Tracking Area Code)** identifies the tracking area. **S-NSSAI (Single Network Slice Selection Assistance Information)** comprises a **SST (Slice/Service Type)** and optional **SD (Slice Differentiator)**. A **slice** is a logical service grouping.

**Steps.**

1. Start with the band and source revision. Inspect its applicable channel raster row in `nr_bandtable[]` and the synchronisation row in the same OAI file. Compare the results with Chapter 5's Table 5-1 and the applicable standard edition. With an **SDL (Supplementary Downlink)** band such as n75/n76 or an **SUL (Supplementary Uplink)** band such as n80–n84/n86, name the supported anchor and band combination. Mark the missing direction N/A. A worksheet entry cannot make a one-direction carrier an independent two-way cell. For n46, n96 and n102, confirm the unlicensed NR access requirements. For shared n48 check the local shared-access requirements. Record full span and coexistence rules for upper FR1 up to 7.125 GHz.
2. Use the following relationships with the chosen band and its reference, before substituting an example. Convert ARFCNs with the range-dependent formulas in §5.3.1 or the `freq` subcommand from §5.8.5.
   - Data `SCS_Hz = 15000 × 2^μ`; `occupied_width_Hz = PRBs × 12 × SCS_Hz` for each direction. Nominal channel width includes guards and differs from occupied width.
   - For the reference arrangements with a zero carrier offset, centre = point-A frequency + half the grid width. If the carrier has an offset from point A, add it to find the grid origin. Compute UL − DL for the signed carrier offset. In an equal-width TDD reference UL and DL centres, point A and channel raster agree.
   - SSB lower edge = `SS_REF − 120 × SSB_SCS_Hz`. Use the selected range's offset units to place it relative to point A. For the aligned grid arrangements here, `--ssb = (SSB lower edge − grid lower edge) / data SCS_Hz`. Treat `k_SSB` as the remaining subcarrier displacement within the reference grid. `offsetToPointA` gives the block displacement in the prescribed units. The planner handles the 15 kHz FR1 and 60 kHz FR2 reference block units in its applicable cases. Check mixed spacings and non-zero offsets against OAI's computation. Record the actual UE flags the gNB prints.
   - Compare both nominal edges, applicable guards, complete SSB and CORESET spans. Verify index and starting block against the selected table and the whole BWP. Check PRACH format and available uplink time from the reference. **Timing advance** makes UE arrival fit the uplink receive interval. Record the fixed offset and any runtime timing limit separately from the frequency calculations.
3. **Simulated.** Use the exact completed configuration's simulator twin, distinct simulator identities and printed UE flags. For n1 confirm whether you chose the historic or raster-compliant tuple. For n78 use its TDD schedule and zero signed offset. For a 7.2x radio use the Chapter 6 stripped-down twin to check the cell; record the intended fronthaul in §E.6.
4. **Cabled / conducted.** Preserve the validated tuple and apply Table E-9. Check two simultaneous frequencies for FDD and receive/transmit windows plus physical leakage/switching for TDD. Record the analogue path and timing separately. A 7.2x O-RU must commission clocks, fronthaul and slot processing under §6.16 as well.
5. **OTA.** Record the as-surveyed tuple, authorisation, measured frequency and observed access result. For TDD check the common-band timings, allowed DL/UL allocations and their implications for measured direction shares. FDD uses separate channel clearance and isolation.

Table E-6: Cell and frequency configuration. Duplicate per site, candidate band and configuration revision.

| Field | Map to variable, source or tool | Your accepted entry and evidence |
|---|---|---|
| Selected band, range, source revision and exact raster row | `$NR_BAND`; FR1/FR2; `nr_bandtable[]`, §5.3.5; standard edition if checked | ______ |
| Duplex, anchor/combined carriers if relevant | `$DUPLEX`; FDD/TDD/SDL/SUL; operator procedure for shared or unlicensed access | ______ |
| Mode, reference config and generator | `$GNB_CONF` or Chapter 6 reference; actual build digest | ______ |
| PLMN, tracking area and slice | `$MCC/$MNC`, `$TAC`, `$SST/$SD`; defaults 001/01, 1, 1/000001 | ______ |
| gNB name, gNB ID, NCI, PCI (physical site) | `$GNB_NAME`, `$GNB_ID`, `$NR_CELL_ID`, `$PCI`; defaults gnb-lab-1, 0xe00, 12345678, 0 | ______ |
| Distinct simulator gNB ID and NCI | `$RFSIM_GNB_ID`, `$RFSIM_NR_CELL_ID`; defaults 0xe0f, 12345679 | ______ |
| DL and UL band edges, nominal edges and guard | Hz, each required direction; include authorised allocation, surveyed interval and front-end reach | ______ |
| DL and UL centre, channel ARFCNs, signed offset | `$DL_FREQ_HZ`, `$UL_OFFSET_HZ`, planner result and paired/zero case | ______ |
| Resource origin and Point A | `$DL_POINTA_ARFCN`, `$UL_POINTA_ARFCN`, carrier offsets and physical frequencies | ______ |
| DL/UL spacing, numerology, blocks and occupied width | `$SCS_KHZ`, `$NUMEROLOGY`, `$N_PRB`; each direction | ______ |
| Nominal channel width and sample rate | `$SURVEY_CHANNEL_HZ` when appropriate, `$SAMPLE_RATE`; independently verify waveform mode | ______ |
| SSB location and time | `$SSB_ARFCN`, GSCN, SS_REF, SSB SCS and periodicity, position/burst bitmap, FR2 beam IDs if used | ______ |
| SSB offset units and UE start | `$SSB_SUBCARRIER_OFFSET` where relevant, `k_SSB`, `offsetToPointA` and printed `--ssb` (the source of `$RFSIM_SSB_START` for the example) | ______ |
| BWP and initial control | Initial DL/UL BWP start/width and SCS; `$CORESET0_INDEX`, table, starting CRB, width and symbol count | ______ |
| Random access | PRACH index/table, format, frame/slot/symbol opportunity, frequency offset and power setting | ______ |
| Duplex timing and advance | Table E-7, positive timing allowance in slots by configuration, applicable `N_TA,offset` and source | ______ |
| RF path and authorised power | SDR/driver or 7.2x references, antenna/filter or converter, expected receive levels and limits | ______ |
| Actual printout and evidence | Current gNB UE flags, current SSB/SIB1, access, session and packet gates by mode | ______ |

In the duplex sheet, a TDD pattern has whole `D` (downlink) and `U` (uplink) slots and may contain `S` (special) slots. In an S slot, the DL and UL symbols leave a guard for switching. **HARQ (Hybrid Automatic Repeat Request)** combines received information with a possible retransmission. Schedule feedback in the allowed direction. For other unpaired references, check their pattern and spacing independently. For FR2, record antenna beam and switching assumptions in the cell and site records. Its SSB spacing may be 120 or 240 kHz with its own placement.

Table E-7: FDD versus TDD companion fields. `SCS` below refers to the numerology appropriate to each field.

| Field to fill | FDD evidence to supply | TDD evidence to supply | Your entry |
|---|---|---|---|
| Physical spectrum | Paired UL/DL centres, signed offset and both surveyed spans | Shared centre, offset zero for these TDD examples, common span | ______ |
| Direction handling | Concurrent TX/RX plus antenna or conducted-path isolation | Settled switching in both directions and guarded intervals | ______ |
| OAI frame type | Source-band lookup. `fix_scc()` discards stray TDD block, so remove it from your FDD file as in §6.14 | Keep the complete `tdd-UL-DL-ConfigurationCommon` for the selected unpaired reference | ______ |
| Reference SCS and period | N/A for TDD slot pattern | `referenceSubcarrierSpacing`, `dl_UL_TransmissionPeriodicity`, human-readable period in ms plus slots per period | ______ |
| Whole slots and partial symbols | N/A for TDD slot pattern | `nrofDownlinkSlots`, `nrofDownlinkSymbols`, `nrofUplinkSlots`, `nrofUplinkSymbols`; pattern 2 if supported and reviewed | ______ |
| Guard and resource shares | Simultaneous RF and applicable filters; measure loads per direction | Guard symbols = symbols in special slot minus used DL/UL; sum slots/symbols for DL, UL and guard fractions | ______ |
| Random-access table | TS 38.211 Table 6.3.3.2-2 for paired FR1; validate the index and frequency | Table 6.3.3.2-3 for unpaired FR1, table 6.3.3.2-4 for FR2 in these examples. Show PRACH fits UL | ______ |
| SSB burst and system information | Match raster and periodicity to the radio and UE | Match raster and periodicity, beam list for FR2, and fit into allowed DL | ______ |
| Timing and measured traffic | Record timing advance, RX/TX allowance, mixed load and isolation | Record timing advance, RX/TX allowance, HARQ feedback opportunities, directional load and slot wait | ______ |

Table E-8: Worked references to help check a filled sheet. These are examples after the band-variable method. For a real site use the full nominated reference and survey.

| Reference | Grid and carrier | Point A and SSB | Direction, initial control and status |
|---|---|---|---|
| n28 low FR1 FDD, §5.8.7 | 52 × 12 × 15 kHz = 9.36 MHz. DL 780.500 MHz, UL 725.500 MHz, offset −55 MHz. | DL/UL point A 155164/144164. Candidate SSB 156250, GSCN 1952, UE start 242. | CORESET#0 index 7 at CRB 4 fits this candidate. Planning evidence only. |
| n1 historic FDD, `lab.env` | 52 × 12 × 15 kHz = 9.36 MHz occupied; nominal 10 MHz. DL 2164.850 MHz, UL 1974.850 MHz, offset −190 MHz. | DL/UL point A 432034/394034, SSB 432970. | CORESET#0 7 and paired PRACH 98. Historical over-air cell; centre must not be copied as a raster-compliant choice. |
| n1 raster-compliant FDD, §5.8.6 | Same 52 PRB/15 kHz grid. DL 2164.800 MHz, UL 1974.800 MHz. | DL/UL point A 432024/394024, SSB 432990, GSCN 5412, `k_SSB` 10, `offsetToPointA` 16. | Index 7 stays. UE flags `-C 2164800000 --CO -190000000 -r 52 --numerology 0 --band 1 --ssb 202`; RRCSetup on loopback. |
| n41 mid FR1 TDD, §5.8.8 | 106 × 12 × 30 kHz = 38.16 MHz. Centre 2593.350 MHz for both directions. | Point A 514854, SSB 518670, GSCN 6483, UE start 516. | Index 12 fits the named OAI B210 reference. Use its own TDD pattern and PRACH choice. |
| n78 FR1 TDD, §6.14 | 106 × 12 × 30 kHz = 38.16 MHz. Centre 3619.200 MHz for both directions. | Point A 640008, SSB 641280, `k_SSB` 0, `offsetToPointA` 86. | Index 12; unpaired PRACH 98; 5 ms DDDDDDDSUU with special slot 6 DL / 4 guard / 4 UL symbols. UE `-C 3619200000 -r 106 --numerology 1 --band 78 --ssb 516`; RRCSetup on loopback. |
| n257 FR2 TDD, §§5.8.9, 6.15.3 | 66 × 12 × 120 kHz = 95.04 MHz. Centre 27975.360 MHz for both directions. | Point A 2077963, SSB 2078299, GSCN 22470, SSB SCS 120 kHz. | Index 4, FR2 PRACH 52, 1.25 ms DDDDDDDSUU. UE `-C 27975360000 -r 66 --numerology 3 --band 257 --ssb 48`; RRCSetup on loopback. |

FR2 n257–n262 is the range family here. This OAI pin includes rows n257, n258, n260 and n261. It lacks n259 and n262 in `nr_bandtable[]`. Inspect source support before planning any absent entry. Use `ci-scripts/conf_files/gnb.sa.band257.u3.66prb.rfsim.conf` for the 66-PRB software-only reference, and `targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band257.u3.32prb.usrpx410.conf` for the X410 and conversion example. The X410 itself needs conversion to reach n257. The installed source has alternative FR1 band41/66/77 references and **NTN (Non-Terrestrial Network)** n254/255/256 satellite-channel simulator examples. Use the same fields and record model inputs for NTN. **RRCSetup** is the initial connection setup message in **RRC (Radio Resource Control)**. It precedes full core registration and packet service.

> **Not verified in our lab:** Check n259 and n262 against your TS 38.101-2 release and confirm FR1 shared or unlicensed access requirements with the implementation and local authorisation. Confirm physical FR2 separately with your radio and array.

**Check.** Agree the band row, centres, both edges, SSB, control and random-access placements with §§5.3/5.8 and §6.14, and enter the exact printed UE tuple. Pass the appropriate actual scenario's initial access and data checks. Retain separate simulated, conducted and OTA lines. For a new 7.2x build finish §6.16 as well.

**If it goes wrong.** The centre can land exactly on its raster and still break the SSB or CORESET fit. Re-plan all three positions as a tuple. Check the unpaired PRACH slot against the actual TDD pattern when a UE sees SIB1 but never completes random access.

> **With an AI agent.** Share the selected source row, intended configuration and redacted gNB/UE lines.
>
> ```text
> Recompute the two grid coordinates and the SSB/control placement. Show
> the exact table row and every open timing or receiver check. Check the
> actual UE tuple against the gNB output. Leave all radio controls alone.
> ```
>
> The human confirms authorisation and accepts the correct evidence by mode.

## E.4 Cabled power-budget worksheet

**What we are doing.** Compute the strongest credible input and the weakest planned test signal for every protected **conducted** path, which carries the signal by cable. **TX** means transmit and **RX** receive. An **attenuator** adds a specified loss. A **DC block** stops direct current from passing. A **splitter** divides power and a **combiner** joins paths. Their unused ports may need **50-ohm loads**, matched components that absorb RF. **Insertion loss** is the measured reduction from including a component. **Damage limit** is the highest receiver input allowed against permanent damage. **Working range** is the interval in which the receiver can use the signal as intended. Document both.

**Why.** An RX can overload long before damage. An unpowered or misconnected branch shifts the actual loss and path. The gain setting is a device control. Its relation to input or output power must come from measurement or a relevant vendor specification.

**Before you start.** A responsible human verifies the diagram and authority, connector type, pads, terminations, environmental ratings and phone box leakage. Never connect TX directly to RX. FDD n1 has distinct protected directions. For TDD n78 use separate routes or a supported splitter/combiner arrangement and calculate the possible simultaneous and transient exposures. 7.2x O-RU ports can have much higher power, so apply their own vendor limits. Include the §6.16 timing and fronthaul gates if using that radio.

**Steps.**

1. **Simulated.** Record the tuple and sample connection. Set the physical power budget result to N/A for simulation. Keep the later path design in a separate sheet.
2. **Cabled / conducted.** Duplicate the rows for each directed branch, and each active combiner/switch condition. Use source maximum at the approved settings, including tolerance and any allowed start state. Minimum loss gives maximum input. The lowest planned output and maximum loss estimate whether the working minimum is reached. Define a required safety margin for each receiver from its stated limits and your engineering review. For a phone include measured coupling in its actual orientation and enclosure leakage. Calibrate with the highest suitable attenuation first and change one control at a time.
3. **OTA.** Keep the transmitter and antenna power calculation plus site evidence, and keep this conducted sheet as preparation only. An OTA test adds propagation and isolation that are absent from a coax measurement. Use the authorised levels and actual metrics, not cabled gain values.

Table E-9: Copy for each conducted RF chain and switch state. Enter one value for each actual pad and cable.

| Quantity, rating or calculation | DL direction | UL direction |
|---|---|---|
| Site, band, frequency, state and TX port → RX port | ______ | ______ |
| Credible maximum TX, dBm, with method/frequency | ______ | ______ |
| Lowest planned TX, dBm | ______ | ______ |
| Fixed attenuator 1 (label, nominal/min/max dB, input W rating) | ______ | ______ |
| Fixed attenuator 2 (label, nominal/min/max dB, input W rating) | ______ | ______ |
| Additional pad(s), each with min/max dB and rating | ______ | ______ |
| Cable(s), each with min/max loss at frequency, dB | ______ | ______ |
| Block, adaptor, coupler or duplexer loss, dB | ______ | ______ |
| Splitter branch and switch-state loss/isolation, dB | ______ | ______ |
| Calibrated enclosure/feedthrough and phone coupling loss, dB if present | ______ | ______ |
| Total minimum path loss, dB | ______ | ______ |
| Total maximum path loss, dB | ______ | ______ |
| Maximum RX, dBm = maximum TX − minimum loss | ______ | ______ |
| Weak RX, dBm = lowest planned TX − maximum loss | ______ | ______ |
| Receiver permitted working minimum/maximum, dBm | ______ | ______ |
| Absolute receiver damage limit, dBm, and document | ______ | ______ |
| Damage margin, dB = damage limit − maximum RX | ______ | ______ |
| Required margin and pass/fail, including compression | ______ | ______ |
| First pad safe input/dissipation; other port or load ratings | ______ | ______ |
| Measured leakage/reverse coupling and accepted termination | ______ | ______ |
| Human verification, date, evidence reference | ______ | ______ |

Example arithmetic: if DL maximum is 0 dBm, pads are 30 and 30 dB and cables plus block lose 2 dB, then `DL_RX = 0 − 30 − 30 − 2 = −62 dBm`. If UL maximum is +10 dBm through those losses, `UL_RX = +10 − 30 − 30 − 2 = −52 dBm`. An illustrative limit of −10 dBm leaves 52 and 42 dB of damage margin. An assumed working interval of −90 to −30 dBm would cover both. The +10 dBm source produces `10^(10/10) = 10 mW`, with `10 × 10^(−30/10) = 0.01 mW` leaving the first pad, or 9.99 mW dissipated there in this calculation. These losses and limits are illustrations. Fill measured bounds and ratings before any physical test. If multiple independent paths reach the same receiver simultaneously, add their powers in milliwatts before converting back to dBm, using an appropriate worst-case bound for the actual combining arrangement.

> **Not verified in our lab:** Confirm the worksheet’s calculated power and gains against your first protected cabled run.

Table E-10: Record calibration and staged acceptance. **RSRP (Reference Signal Received Power)** measures reference-signal level. **SNR (signal-to-noise ratio)** measures how large the signal is relative to noise. **BLER (Block Error Rate)** is the proportion of incorrect blocks. **MCS (Modulation and Coding Scheme)** is the selected encoding and signalling rate.

| Mode and trial | Physical arrangement or commands | RF readings, result and evidence |
|---|---|---|
| Simulated | rfsim or UERANSIM, run reference ______ | No RF power observation; simulator gate ______ |
| Conducted starting point | Start at highest appropriate calibrated attenuation; `$CABLED_TX_ATT`, `$CABLED_RX_GAIN`, `$CABLED_UE_TX_GAIN`, `$CABLED_UE_RX_GAIN` start blank and must be set from the checked path | RSRP/SNR/BLER/MCS plus timing/power evidence ______ |
| Conducted change (copy for each) | One changed value, rated path and prior reading ______ | Resulting readings and clipping/overload check ______ |
| OTA | Survey and authorised gain; power and antenna configuration ______ | Received levels, scheduling and packet evidence ______ |

**Check.** Both conducted receiver inputs must stay within the documented working limits and agreed damage margin. Verify the first attenuator and any other possible branch ratings before transmitting. Require the full mode's access and traffic gate with environment recorded. Keep the four conducted assignments unset if no approved budget and measurements exist.

**If it goes wrong.** Stop if the receiver overloads or a result breaks the expected trend. Trace the affected branch, verify losses and wrong-port possibilities, and recheck the limits. Do not draw a performance conclusion from a saturated test.

> **With an AI agent.** Give it the redacted path with rated and measured limits. Permit calculation only.
>
> ```text
> Compute the worst and weakest RX of each path, all documented limits and
> the positive margin. Show the first-pad power calculation. Flag missing
> switch states or leakage measurements before I approve any gain settings.
> ```
>
> The human verifies the physical assembly, containment and every accepted adjustment.

## E.5 SIM and subscriber register

**What we are doing.** Allocate one identity to each intended subscriber, and track provisioning without storing keys. **SIM (Subscriber Identity Module)** is the card. Its **USIM (Universal Subscriber Identity Module)** application holds the subscription data used to identify the UE. **IMSI (International Mobile Subscriber Identity)** is the mobile subscription identity. **MSISDN (Mobile Station International Subscriber Directory Number)** is the diallable number or lab alias. **ICCID (Integrated Circuit Card Identifier)** identifies an individual card.

**Why.** Two simultaneously active users of the same subscription can invalidate each other's registration. A phone's card programming, the database's provisioned subscription and IMS identity setup have their own validation points. No secret needs to appear on a sign-off sheet.

**Before you start.** Use Chapters 3, 7, 8 and 9. Share only the public examples or local aliases. Preserve leading zeroes in printed identifiers. Never write a real ICCID, authentication keys, management codes, PINs or passwords on this worksheet. For a private inventory link record the locker label or record pointer instead of the underlying credential. Use an owner role instead of a person's name on a shared copy.

**Steps.**

1. **Simulated.** Allocate the OAI software UE to the reserved SIM3 identity. Chapter 3's UERANSIM test uses a separate 999/70 profile with one UE per process. Studio's fake card is a rehearsal. When simulating a particular phone subscription in Chapter 8, agree an exclusive window while the physical card is offline.
2. **Cabled / conducted.** Reserve a private test card per actual phone, and confirm the matching core subscription. Use the shield-box procedure. Retain the separate FDD paths or approved TDD arrangements from Table E-9.
3. **OTA.** Reconfirm the reserved identity, accepted handset profile, cell and actual deployment setting. Record the handset's access, mobile data and later calls/messages in the corresponding mode row. If the gNB uses 7.2x, associate this result with the accepted fronthaul and timing record.

Table E-11: Public test identities and private lifecycle fields. **PDU (Protocol Data Unit) session** is the selected association for user packets.

| Label and assignment | Book IMSI and MSISDN | Scope and service | Local inventory pointer and owner role | Provisioned or retired date | Acceptance and evidence |
|---|---|---|---|---|---|
| SIM1, commercial UE 1 | `$SIM1_IMSI` 001010000000101; `$SIM1_MSISDN` 100101 | `$MCC/$MNC`; `$SST/$SD`; `$DNN_INTERNET`, `$DNN_IMS` | ______ | ______ | Card readback ______; registration/data ______; IMS/calls ______ |
| SIM2, commercial UE 2 | `$SIM2_IMSI` 001010000000102; `$SIM2_MSISDN` 100102 | Same public slice and DNNs | ______ | ______ | Card readback ______; registration/data ______; IMS/calls ______ |
| SIM3, software UE | `$SIM3_IMSI` 001010000000103; `$SIM3_MSISDN` 100103 | Software-only UE. Use Chapter 7's selected PDU list. | ______ | ______ | Session and bound packets ______ |
| UERANSIM core-only exercise | `$UERANSIM_MCC/$UERANSIM_MNC` 999/70 and `$UERANSIM_MSIN` 0000000901 | Chapter 3's `$UERANSIM_NS` and `$UERANSIM_RELEASE`, separate from cellular identity | ______ | ______ | Registration, data and cleanup ______ |
| Additional owned identity or alternate reservation | Write alias only for external copies ______ | Mode/slice/DNNs ______ | ______ | ______ | ______ |

![Figure E-1: Open5GS example subscriber labels](images/screens/ch03-webui-subscriber-list.png)

*Figure E-1: The captured subscriber list uses the book's example identities. Use §3.6 to reach the WebUI and §3.7 to check provisioned records.*

**Check.** Verify unique allocation, card readback where relevant, provisioned schema and one intended subscriber instance in use. Then require current registration and a bound packet or actual browser success as applicable. The chapter's test for calls and SMS follows separately.

**If it goes wrong.** Duplicate registration can displace the first device. Restore ownership and verify current sessions. Read-only provision checks cannot demonstrate real attachment. Use the exact failed sub-gate from Chapter 7 or 8 to find which stage remains.

> **With an AI agent.** Provide public aliases, mode and the output of the book's schema checker, without card readback secrets.
>
> ```text
> Check for conflicting reservations and incomplete lifecycle gates using
> these public labels. Identify evidence that needs the human reader or
> radio operator. Keep the originals private and make no subscriber writes.
> ```
>
> The human checks accepted card settings and actual subscriber results.

## E.6 Site register

**What we are doing.** Record each site, its cell, uplink/downlink band and core path. **Backhaul** carries traffic between the site and the core. For split-7.2x the **fronthaul** is the separate link between the O-DU and the radio unit. **VLAN (Virtual Local Area Network)** identifies a logical Ethernet segment. **MAC address (Media Access Control address)** identifies a link-layer interface. In the fronthaul worksheet, **VF (virtual function)** is a partitioned device function assigned to packet processing. The **PTP domain** distinguishes separate sync groups.

**Why.** A published source revision and healthy backhaul do not give a site permission to radiate. Two sites with duplicate addresses or identities are difficult to diagnose. A 7.2x port can carry data and still be out of synchronisation, so keep the timing evidence in its own field.

**Before you start.** Use the Chapter 11 allocation and enrolment procedure for multi-site. Plan FDD or TDD per site. Bring Table E-6 and the Chapter 5 authority, evidence and time-window records before any physical test.

**Steps.**

1. **Simulated.** Allocate each simulator node distinct gNB identity/NCI and its own runtime context. Check matching configuration pairs, backhaul/transport as applicable, current NG Setup, UE access and bound packet data. For 7.2x a simulator twin verifies the chosen grid and timing pattern only.
2. **Cabled / conducted.** Add the linked, signed budget and hardware paths per site. FDD needs isolation under simultaneous traffic. TDD requires authorised slot coordination and suitable switching behaviour. A handset uses a shield box. A physical 7.2x unit adds the §6.16 clock/counter gates.
3. **OTA.** Apply the surveyed band and documented site authority. Verify N2/N3 and observed radio access separately from inter-site traffic or calls. Record both endpoints for a multi-site result.

Table E-12: Create one record per site and deployment revision.

| Item | Entry | Evidence and owner role |
|---|---|---|
| Site label, environment, site contact role | ______ | ______ |
| Authority reference, allowed band, time/power/area, survey version | ______ | ______ |
| Modes planned and actual duplex; full cell worksheet | ______ | ______ |
| Public-test PLMN/TAC/slice or reviewed private equivalents | ______ | ______ |
| gNB name/ID, NCI, PCI and independent simulator identities | ______ | ______ |
| Host role, mode, radio backend and revision; cable or antenna record | ______ | ______ |
| Backhaul interface, overlay address, peer/hub owner and transport | ______ | ______ |
| Routed N2/N3 addresses and observed outbound/return path | ______ | ______ |
| Current handshake, link/MTU, stable SCTP and effective site path | ______ | ______ |
| Kit Git revision, OAI/FlexRIC pins and binary/config hashes | ______ | ______ |
| First NG Setup, registration and current packet observation | ______ | ______ |
| Neighbour or second site, intended traffic and media paths | ______ | ______ |
| Monitoring target, first current scrape and route recovery | ______ | ______ |
| Physical access/recovery owner, known-good rollback and next gate | ______ | ______ |

Table E-13: 7.2x-only physical and simulation fields. These values map to `lab.env`. Review every physical setting against the vendor and §6.16.

| Record | Variable or source | Accepted value and observation |
|---|---|---|
| Exact Category A radio, firmware, band, duplex, carrier width and reference file | OAI tutorial plus vendor | ______ |
| O-DU port and packet size | `FH_IF`, `FH_MTU` | ______ |
| C/U-plane VLAN and addresses | `FH_VLAN`, `DU_FH_MAC`, `RU_FH_MAC` | ______ |
| NIC/VF identities, binding and DPDK driver | `FH_DPDK_DRIVER`, allocated VFs | ______ |
| Clock chain, grandmaster and boundary-clock state | `FH_PTP_DOMAIN`, vendor clocks, PTP offsets | ______ |
| Processor role map and thread pool | `FH_ISOL_CPUS`, `FH_HOUSE_CPUS`, `FH_THREAD_POOL` | ______ |
| Large memory pages and driver/runtime identity | §6.16 host/build evidence | ______ |
| Management plane and actual RF activation permission | Vendor/OAI M-plane choice | ______ |
| Simulator twin and current UE tuple | §6.16.8; confirms cell setup before physical fronthaul | ______ |
| Physical timing, advancing per-port packet counters and warnings | §6.16.6; include current reception and timing status | ______ |

> **Not verified in our lab:** Confirm the physical 7.2x timing, fronthaul and service gates in your site acceptance run.

**Check.** Require unique allocation, published revision, route/handshake and current core connectivity, then the applicable radio, packet and monitoring gates. A simulator pass leaves the physical equipment and timing fields open. A completed site result uses one identified build and configuration.

**If it goes wrong.** Resolve route ownership and address collisions before changing a cell setting. Diagnose E2 and fronthaul at their own endpoints. Use Chapter 11's recovery procedure for a failed backhaul and Chapter 6's physical checks for a radio clock fault.

> **With an AI agent.** Provide redacted per-site identifiers and route, clock and radio results. Permit compilation of the record only.
>
> ```text
> Compare these site rows for duplicate allocations, changed revisions and
> missing evidence. Keep physical mode, fronthaul and packet gates tied
> to the same site and run. Do not enrol a site or change any service.
> ```
>
> The human verifies the allowed site settings and the owner of each real endpoint.

## E.7 Test-mode checklist by chapter

**What we are doing.** Write the date and result for each mode, for each chapter. The rows describe what that chapter can exercise. A core-only chapter or a source check can have common evidence and no physical run. An **acceptance result** combines the gate disposition, date and actual evidence.

**Why.** A source check, simulator access result, conducted link and OTA result answer different questions. They cannot be inferred from one another. The lab's OTA work cannot be copied to the reader's blank conducted entry.

**Before you start.** Decide the intended scope. Use the test modes table and capture the natural first and last gates of each chapter. Agree a quiet live-core window before creating test attachments.

**Steps.**

1. For each chapter record simulated done/date/result first. Use N/A with a reason on a paper-only stage. For the core-only path record UERANSIM where that is the test, and for OAI record rfsim and the exact reference. State whether the result stops at RRCSetup, registration or verified packets.
2. Record conducted done/date/result second. Add Table E-9 and any fixture-specific device acceptance evidence. If the chosen radio is 7.2x, include PTP and C/U-plane counters. For n1 check the two directions and for n78 the TDD pattern/timing. Leave the result pending while the bench remains untested.
3. Finally record OTA done/date/result with the actual authority, model and observed link. For each mode record the gNB and UE evidence at the declared scope. A distinct configuration needs another row.

Table E-14: Mode log. In each blank write done or N/A / date / result / reference.

| Chapter | Primary scope to record | Simulated | Cabled / conducted | OTA |
|---|---|---|---|---|
| 0 | Public values, safety/mode choice, operator boundaries | ______ | ______ | ______ |
| 1 | Band-variable design and which mode covers each gate | ______ | ______ | ______ |
| 2 | Host, cluster and packet transport prerequisites | ______ | ______ | ______ |
| 3 | Core readiness and UERANSIM packet test | ______ | ______ | ______ |
| 4 | Pinned builds, sample connection, registration and data, reference twins | ______ | ______ | ______ |
| 5 | Fixture; shielded tone calibration; radiating environment/receive survey | ______ | ______ | ______ |
| 6 | Validated twin, conducted timing and access, physical cell/scheduler/SSB; 7.2x if selected | ______ | ______ | ______ |
| 7 | Software UE initial access, verified session and packets | ______ | ______ | ______ |
| 8 | Fake-card practice or software session, shielded or OTA commercial handset | ______ | ______ | ______ |
| 9 | IMS registrations, calls, messages, media flows and broadcast by scope | ______ | ______ | ______ |
| 10 | RIC association, indications, slice test and continuity | ______ | ______ | ______ |
| 11 | Distinct sites, backhaul and HA recovery with fresh UE/application evidence | ______ | ______ | ______ |
| 12 | Matching monitoring, alert and recovery evidence through each run | ______ | ______ | ______ |

**Check.** A date and evidence reference accompany every pass. A section can show a working simulator and a still-pending physical scenario. After a changed band or reference configuration repeat the first relevant mode gate.

**If it goes wrong.** Relabel a partial pass at the actual boundary and retain its supporting evidence. A simulated setup with an attached core service requires actual proof of that attachment. A TDD timing or handset problem can remain open even when a simulation in another band passes.

> **With an AI agent.** Share only the redacted evidence intake and worksheet.
>
> ```text
> Fill the mode and scope cells from the dated evidence, and show the first
> gate still open for each. Mark missing records pending. Keep loopback,
> conducted and OTA results separate and leave hardware operations to me.
> ```
>
> The human compares the output to the original records.

## E.8 Gate checklist in book order

**What we are doing.** Carry the chapters' **Check** blocks into a field record. Each row names the source section and states what to mark. A parent section may place its shared Check after the last subsection. In that case the link reaches the heading immediately above the printed block. There are 152 labelled Checks from Chapters 0–12.

**Why.** A run can pass a lower-level gate and fail a later one. Keeping small observations in book order makes it possible to find the first failure. The original chapter defines the commands and any exact output. The short entries fit a printed page and point back to that authority.

**Before you start.** Open the source chapter at each row. For rows that refer to hardware follow the mode order from Table E-14 and keep separate evidence. Leave your values blank until observed.

**Steps.**

1. Read the source Check and run its exact procedure under the selected scope. Mark Pass only after the required observations. Enter scope, date and evidence. Where a gate collects several conditions, keep their detailed outputs together under this row.
2. On Fail, record the first absent evidence and change one justified parameter only. Preserve the old run. For optional chapters use N/A where the deployment has no such feature.
3. Check the chapter hand-off and keep its current result with the row set. The appendix's one-shot source route in §A.10 and the materials records in Appendix D have their own checks.

Some linked rows use protocol names from the build. **NRF (Network Repository Function)** registers core functions for discovery. **MIB (Master Information Block)** broadcasts basic cell information. **APN (Access Point Name)** is the handset's data-service setting. **SPN (Service Provider Name)** is the name read from the card. **EF_AD (Elementary File Administrative Data)** includes the length of the MNC. **NAS (Non-Access Stratum)** is signalling carried between the UE and core. **QoS (Quality of Service)** specifies traffic treatment, while **5QI (5G QoS Identifier)** identifies such a treatment and **PCC (Policy and Charging Control)** associates policy with the session. **SIB8 (System Information Block 8)** carries broadcast warnings; **SI** means System Information. The **SMSC (Short Message Service Centre)** handles SMS. **SIP (Session Initiation Protocol)** signals calls or messages, and **RP (Relay Protocol)** carries the SMS acknowledgement. **PUSCH (Physical Uplink Shared Channel)** carries scheduled uplink data. **KPM (Key Performance Measurement)** names the RIC's measurement reports. **RTT (round-trip time)** measures the time from sending until the reply returns, and **ICMP (Internet Control Message Protocol)** is the packet type used for IP echo tests.

### E.8.1 Chapter 0

Table E-15: Chapter 0 gates in printed order.

| Chapter.section | Check to record | Status/date | Evidence |
|---|---|---|---|
| [0.2.3](00-before-you-begin.md#023-why-ignored-secrets-still-need-care) | Kit layout readable and Git ignore rule protects the example private path. | ______ | ______ |
| [0.3.2](00-before-you-begin.md#032-root-commands-and-the-environment-boundary) | Each host loaded the book values and its interactive shell; list unresolved host-specific fields. | ______ | ______ |
| [0.4](00-before-you-begin.md#04-agree-the-safety-boundaries-before-powering-a-radio) | Human verifies radio authority, terminated path, receiver limits, containment and a stop method. | ______ | ______ |
| [0.4.1](00-before-you-begin.md#041-choose-your-test-mode) | Mode, duplex, two-way budget, open physical gates and permitted next action recorded. | ______ | ______ |
| [0.5.3](00-before-you-begin.md#053-select-permission-according-to-the-task-and-host) | Agent version/help and host instructions confirmed; two instruction file copies agree. | ______ | ______ |
| [0.6.4](00-before-you-begin.md#064-preserve-results-without-rewriting-history) | Reviewed diff, actual command output and exit status, unchanged shared state and verified sealed checksum. | ______ | ______ |

### E.8.2 Chapter 1

Table E-16: Chapter 1 gates in printed order.

| Chapter.section | Check to record | Status/date | Evidence |
|---|---|---|---|
| [1.8.7](01-architecture-and-planning.md#187-test-modes) | Each planned gate has a mode and evidence limit; physical scopes include budgets, containment or authority and real traffic. | ______ | ______ |
| [1.8.8](01-architecture-and-planning.md#188-which-band-fr1-fr2-and-the-band-classes) | Band, direction edges, channel raster and SSB spacing match the pinned C tables. | ______ | ______ |
| [1.9](01-architecture-and-planning.md#19-a-time-and-budget-plan-with-gates) | Each item, stage, open purchase and recovery action has an owner; record pending authority or evidence. | ______ | ______ |
| [1.10](01-architecture-and-planning.md#110-check-the-planning-values-without-contacting-the-network) | All three offline planning checks pass with the explicit qualification; same DHCP ownership and interfaces explained. | ______ | ______ |

### E.8.3 Chapter 2

Table E-17: Chapter 2 gates in printed order.

| Chapter.section | Check to record | Status/date | Evidence |
|---|---|---|---|
| [2.1](02-lab-foundation.md#21-cable-and-address-the-lab) | Wired workstation route has the intended source and all three lab-gateway pings return. | ______ | ______ |
| [2.2](02-lab-foundation.md#22-install-the-os-and-establish-host-identity) | Each machine has the intended static address and route, resolves both role names and can authenticate administrative access. | ______ | ______ |
| [2.3](02-lab-foundation.md#23-prove-internet-access-dns-and-time-synchronisation) | DNS answers; chrony leap status is Normal with the selected time source. | ______ | ______ |
| [2.4](02-lab-foundation.md#24-set-firmware-and-power-policy-before-remote-operation) | Both documented firmware settings and available power supply states recorded; unattended boot returns expected identity and route. | ______ | ______ |
| [2.5](02-lab-foundation.md#25-generate-the-site-profile-from-the-book-variables) | Required rendered files exist, shell syntax and private modes are correct and no unresolved template inputs remain. | ______ | ______ |
| [2.6](02-lab-foundation.md#26-harden-access-before-installing-the-cluster) | Key-only access and correct scoped firewall verified; intended interactive access survives a fresh login. | ______ | ______ |
| [2.7](02-lab-foundation.md#27-prepare-each-kubernetes-node) | Swap off; modules and containerd active; forwarding, SCTP timeout 432000, systemd cgroup and pinned Kubernetes checked. | ______ | ______ |
| [2.8](02-lab-foundation.md#28-initialise-the-single-server-cluster) | Core node, networking and service advertiser ready; cluster DNS and local-path checks complete. | ______ | ______ |
| [2.9](02-lab-foundation.md#29-add-the-workstation-and-optionally-a-second-node) | Workstation sees same Ready nodes; two-node option has real cross-node SCTP echo and placement evidence. | ______ | ______ |
| [2.10](02-lab-foundation.md#210-prepare-the-ran-host-without-starting-a-transmitter) | AVX2, SCTP, performance policy, at least 1500 MHz in the chapter preflight, and suitable USB/power verified. | ______ | ______ |
| [2.11](02-lab-foundation.md#211-pass-the-direct-lan-transport-gate-option-b) | AMF route uses intended LAN NIC and source. AMF protocol service remains a separate gate. | ______ | ______ |
| [2.12](02-lab-foundation.md#212-build-the-wireguard-transport-option-a) | WireGuard handshake, both directions, hub ping, MTU 1420, route and return route; verify private permissions. | ______ | ______ |

### E.8.4 Chapter 3

Table E-18: Chapter 3 gates in printed order.

| Chapter.section | Check to record | Status/date | Evidence |
|---|---|---|---|
| [3.2.5](03-5g-core.md#325-the-inherited-pcf-and-mongodb-settings) | Render order, identity, session/peer lists, gateway/MTU and supported values match the public checker. | ______ | ______ |
| [3.3](03-5g-core.md#33-prepare-the-first-core-configuration-metrics-and-budgets) | Review the nonempty Helm manifest, node placement, archive references, private inputs and local-path volume configuration. | ______ | ______ |
| [3.4](03-5g-core.md#34-install-the-core-and-understand-every-deployment-action) | Install/rollouts and correct external N2/N3 plus headless PFCP Services and endpoints. | ______ | ______ |
| [3.5](03-5g-core.md#35-pass-the-core-and-transport-gates) | Ready pods and volumes, NRF registration, all PFCP windows and current RAN SCTP gate; keep scope qualification. | ______ | ______ |
| [3.6](03-5g-core.md#36-reach-the-webui-and-enter-sim1-field-by-field) | Private loopback forwarding and working changed administrator access; expected SIM1 slice, DNN and policy saved. | ______ | ______ |
| [3.7.2](03-5g-core.md#372-where-open5gs-dbctl-fits) | Private file mode and ignore checks; provisioner succeeds, MongoDB responds, all three schema checks pass. | ______ | ______ |
| [3.7.3](03-5g-core.md#373-prepare-a-simulated-core-acceptance-path-with-ueransim) | UERANSIM inputs match test PLMN/slice with one UE, distinct ID/NCI, protected content and approved idle window. | ______ | ______ |
| [3.7.4](03-5g-core.md#374-deploy-register-and-establish-one-simulated-packet-session) | Current NG Setup, registration, one UE process and one internet pool address; core remains stable. | ______ | ______ |
| [3.7.5](03-5g-core.md#375-send-packets-through-the-upf-measure-and-remove-the-test) | Bound gateway/onward packets, UL/DL throughput evidence and then clean owned release/namespace/subscriber removal. | ______ | ______ |
| [3.8.2](03-5g-core.md#382-the-core-rebinder-idea) | After real maintenance repeat Service checks and stable PFCP/AMF/SCTP window; verify current radio recovery if in use. | ______ | ______ |

### E.8.5 Chapter 4

Table E-19: Chapter 4 gates in printed order.

| Chapter.section | Check to record | Status/date | Evidence |
|---|---|---|---|
| [4.2](04-ran-software-and-rfsim.md#42-restore-the-pinned-source-without-losing-existing-work) | Full parent and child pins, expected tracked modifications and separately restored files checked. | ______ | ______ |
| [4.3](04-ran-software-and-rfsim.md#43-build-both-modems-and-check-their-libraries) | Reverse allow-list check, successful build, both binaries, selected library and resolved dependencies; record toolchain/cache. | ______ | ______ |
| [4.4](04-ran-software-and-rfsim.md#44-use-the-same-patch-workflow-in-every-later-chapter) | Only the intended rehearsal hunk, quiet whitespace check and reverse application; attach the owner's build/test after real changes. | ______ | ______ |
| [4.5](04-ran-software-and-rfsim.md#45-choose-a-portable-bundle-when-compiling-here-is-unsuitable) | Portable archive digest/layout, build identity, compatible host and both binaries with resolved libraries. | ______ | ______ |
| [4.6](04-ran-software-and-rfsim.md#46-prepare-an-rf-simulator-pair-and-a-subscriber-request) | Prepared gNB IDs, four transport/identity categories and private UE session structure match the staged config. | ______ | ______ |
| [4.7](04-ran-software-and-rfsim.md#47-agree-a-quiet-live-core-test-window) | Human approves quiet window; identities and local ports unused, test processes scoped, core routes use intended sources. | ______ | ______ |
| [4.8.1](04-ran-software-and-rfsim.md#481-what-each-line-proves) | Sample listener, NG Setup, RRC connected, UE and core registration, matching session request and acceptance. | ______ | ______ |
| [4.9](04-ran-software-and-rfsim.md#49-prove-subscriber-packets-then-stop-only-this-test) | Current address in pool, tunnel-bound gateway and onward replies, exact test pair stopped. | ______ | ______ |
| [4.9.1](04-ran-software-and-rfsim.md#491-add-a-receive-side-channel-model-and-sweep-noise) | Channel sweep complete, original noise read back, direction counters advance and both rows and checksums verified. | ______ | ______ |
| [4.9.2](04-ran-software-and-rfsim.md#492-validate-a-complete-n78-tdd-variant-in-rfsim) | Reviewed n78 reference and UE tuple match; NG/RRC/registration, accepted session, pool, bound pings and teardown. | ______ | ______ |
| [4.9.3](04-ran-software-and-rfsim.md#493-run-an-fr2-n257-reference-against-the-core-without-mmwave-hardware) | FR2 preparation checks and private modes; for live core also exact tuple, NG/RRC/registration, session, pool, pings and teardown. | ______ | ______ |
| [4.10.1](04-ran-software-and-rfsim.md#4101-from-simulation-to-cabled-to-air) | Review only required simulator-to-physical config differences and duplex; after start use real radio and current packet gates. | ______ | ______ |

### E.8.6 Chapter 5

Table E-20: Chapter 5 gates in printed order.

| Chapter.section | Check to record | Status/date | Evidence |
|---|---|---|---|
| [5.1](05-spectrum-survey-and-radio-planning.md#51-choose-the-intersection-of-what-is-possible-and-permitted) | Written authority and source-backed RX/antenna/filter reach plus exact phone SA and band capability. | ______ | ______ |
| [5.3.5](05-spectrum-survey-and-radio-planning.md#535-every-nr-band-fr1-fr2-sdl-sul-shared-and-satellite) | Band list/self-test, exact direction, channel raster and GSCN range from current source. | ______ | ______ |
| [5.4](05-spectrum-survey-and-radio-planning.md#54-establish-the-receive-arrangement-and-choose-gain) | No clipping, useful headroom, stable known-signal shape and no compression; measured at intended settings. | ______ | ______ |
| [5.5](05-spectrum-survey-and-radio-planning.md#55-select-an-instrument-and-retain-comparable-evidence) | Acquisition nonempty with known format/range/units, no receive error and analysis coverage verified. | ______ | ______ |
| [5.5.1](05-spectrum-survey-and-radio-planning.md#551-soapy_power-one-sweep-interface-several-devices) | Soapy input has the native columns, units and matching bin-count geometry. | ______ | ______ |
| [5.5.2](05-spectrum-survey-and-radio-planning.md#552-hackrf_sweep-a-fast-wide-range-survey) | HackRF native geometry, full range and count across requested sweeps; no cropped fractional edges. | ______ | ______ |
| [5.5.3](05-spectrum-survey-and-radio-planning.md#553-rtl_power-inexpensive-reception-within-tuner-limits) | RTL tuner covers the actual needed directions without errors at fixed gain; offline import accepted. | ______ | ______ |
| [5.5.4](05-spectrum-survey-and-radio-planning.md#554-uhd-discovery-live-fft-and-a-usrp-sample-file) | UHD capture size, actual rate/format and scaling, sensible nonzero samples and no receiver errors. | ______ | ______ |
| [5.5.5](05-spectrum-survey-and-radio-planning.md#555-bladerf-cli-capture-with-the-kits-known-command-sequence) | bladeRF capture passes size, clean stream and SC16Q11 scale with divisor 2048. | ______ | ______ |
| [5.5.6](05-spectrum-survey-and-radio-planning.md#556-limesdr-native-discovery-and-the-common-receive-path) | Lime native/Soapy discovery agrees; valid receive port, unclipped samples and retained span coverage. | ______ | ______ |
| [5.6.2](05-spectrum-survey-and-radio-planning.md#562-read-the-three-outputs-and-recognise-their-limits) | Analyser self-test, units, enough independent epochs, full FDD/TDD coverage and missing bins inspected. | ______ | ______ |
| [5.6.3](05-spectrum-survey-and-radio-planning.md#563-prove-the-survey-chain-in-three-test-modes-before-you-trust-it) | Three self-tests; conducted tone in correct 100 kHz bin, +10 ± 1 dB observed and floor recovered. | ______ | ______ |
| [5.7.1](05-spectrum-survey-and-radio-planning.md#571-understand-the-wrappers-control-flow) | Busy/quiet repeats and comparable direction coverage, acquisition logs, no unexplained gaps, full authorised guarded fit. | ______ | ______ |
| [5.7.2](05-spectrum-survey-and-radio-planning.md#572-survey-a-tdd-band-bursts-duty-cycle-and-synchronisation) | TDD duty self-test, no overflow, matching plot/text pattern and the maximum-trace signal visible in timed data. | ______ | ______ |
| [5.8.4](05-spectrum-survey-and-radio-planning.md#584-work-a-tdd-example-n78-at-30-khz) | Independent all-frequency/edge computation, band and sync rasters, SSB/CORESET span, guards and both required paths. | ______ | ______ |
| [5.8.5](05-spectrum-survey-and-radio-planning.md#585-plan-a-cell-in-any-band-with-ch05-bandspy) | Convert one planner SSB/Point A candidate by hand and compare the helper's exact frequencies. | ______ | ______ |
| [5.9](05-spectrum-survey-and-radio-planning.md#59-case-study-a-synchronised-phone-with-unreadable-sib1) | Independent SIB1 decode, with actual UE/handset access checked in the later chapter. | ______ | ______ |
| [5.10.3](05-spectrum-survey-and-radio-planning.md#5103-use-another-receiver-without-pretending-capture-is-generic) | Unclipped samples and repeated expected SSB raster/PCI correlations and separate DC artefact; retain probe and later SIB1. | ______ | ______ |

### E.8.7 Chapter 6

Table E-21: Chapter 6 gates in printed order.

| Chapter.section | Check to record | Status/date | Evidence |
|---|---|---|---|
| [6.2](06-physical-gnb-on-any-sdr.md#62-choose-a-radio-that-can-carry-the-complete-cell) | Model, ports, images and clock requirements backed by the hardware inventory and later library gate. | ______ | ______ |
| [6.3](06-physical-gnb-on-any-sdr.md#63-install-the-host-driver-and-select-the-oai-build) | Successful family build; correct generic device-library link, runtime dependencies and gNB executable. | ______ | ______ |
| [6.4](06-physical-gnb-on-any-sdr.md#64-identify-the-board-then-provision-matching-images) | Confirm actual x40 model, matched firmware/FPGA pair and board-specific state on the idle device. | ______ | ______ |
| [6.5](06-physical-gnb-on-any-sdr.md#65-prove-usb-power-topology-and-calibration) | SuperSpeed, independent upstream resources, matching calibration, sustained clock and stable sample path. | ______ | ______ |
| [6.6](06-physical-gnb-on-any-sdr.md#66-build-an-fdd-rf-front-end) | Human traces both protected RF paths, ratings and attenuation, and confirms authority for the configured band/power. | ______ | ______ |
| [6.7.5](06-physical-gnb-on-any-sdr.md#675-read-the-ru-simulator-security-and-log-blocks) | Complete generated-file review and OAI's actual interpreted startup fields. | ______ | ______ |
| [6.8.1](06-physical-gnb-on-any-sdr.md#681-move-the-carrier-without-breaking-the-grid) | No unresolved fields; calculator, identity, binds, radio backend and full RF selection agree. | ______ | ______ |
| [6.9](06-physical-gnb-on-any-sdr.md#69-set-digital-level-tx-gain-and-rx-gain-separately) | Live driver settings, no clipping/timing faults and later MCS/BLER at known signal level. | ______ | ______ |
| [6.10](06-physical-gnb-on-any-sdr.md#610-give-the-waveform-predictable-cpu-time) | Loaded clock preflight passes the script threshold and intended CPUs are verified at runtime. | ______ | ______ |
| [6.11.3](06-physical-gnb-on-any-sdr.md#6113-stop-the-watchdog-before-its-modem) | Launcher syntax/preflight, fresh capture headers if enabled and §6.12 gate; correct stop sequence. | ______ | ______ |
| [6.12](06-physical-gnb-on-any-sdr.md#612-require-core-setup-scheduler-progress-and-an-observed-ssb) | Current NG Setup, advancing frame/slot and independent unclipped SSB at expected raster/PCI; retain run and stop evidence. | ______ | ______ |
| [6.13.1](06-physical-gnb-on-any-sdr.md#6131-run-your-rendered-configuration-as-an-rfsim-twin) | Exact rendered twin passes detection, SIB1, random access and RRCSetup before physical operation. | ______ | ______ |
| [6.13.2](06-physical-gnb-on-any-sdr.md#6132-build-a-cabled-conducted-bench) | Conducted registration and packet gate, SNR and BLER limits, and linear response to gain step in both directions. | ______ | ______ |
| [6.14.2](06-physical-gnb-on-any-sdr.md#6142-generate-and-check-a-tdd-configuration) | Reference check prints CHECK PASSED and intended pattern and DL/UL symbol shares. | ______ | ______ |
| [6.15.3](06-physical-gnb-on-any-sdr.md#6153-run-an-fr2-cell-in-the-simulator) | FR2 twin four radio-access gates; with live core require registration and accepted PDU session too. | ______ | ______ |
| [6.16.2](06-physical-gnb-on-any-sdr.md#6162-prepare-the-o-du-host) | PTP port locked with offsets, boot/CPU isolation settings and free hugepage inventory match the procedure. | ______ | ______ |
| [6.16.6](06-physical-gnb-on-any-sdr.md#6166-start-the-o-du-and-read-the-fronthaul-counters) | O-RU receives, equal per-port PUSCH/PRACH counts, no timing warnings and NG Setup/scheduler/SSB from radio side. | ______ | ______ |
| [6.17](06-physical-gnb-on-any-sdr.md#617-keep-the-ranradio-fault-history-beside-the-bench) | Repeat the original failed boundary's command and actual acceptance result after one repair. | ______ | ______ |

### E.8.8 Chapter 7

Table E-22: Chapter 7 gates in printed order.

| Chapter.section | Check to record | Status/date | Evidence |
|---|---|---|---|
| [7.1](07-software-ue-self-test.md#71-understand-why-the-software-ue-comes-before-phones) | Human knows mode, test identity, hosts, band/duplex and stop/acceptance actions. | ______ | ______ |
| [7.2](07-software-ue-self-test.md#72-prepare-the-ue-host-and-reserve-sim3) | Verified UE runtime, reserved SIM3 and, if physical, independent radio paths and adequate power/transport. | ______ | ______ |
| [7.3.3](07-software-ue-self-test.md#733-radio-reach-is-an-intersection-not-a-band-flag) | Expected full cell tuple and gNB parameters; validate rfsim, then safe conducted path, then authorised OTA where applicable. | ______ | ______ |
| [7.4](07-software-ue-self-test.md#74-write-the-subscriber-and-mandatory-pdu-session-configuration) | Private mode-specific UE configuration explicitly contains the correct identity and required PDU session list. | ______ | ______ |
| [7.5](07-software-ue-self-test.md#75-patch-one-initialise-the-ue-rf-bandwidth) | Reverse patch gate. For physical modes compare actual requested/returned analogue filter bandwidth. | ______ | ______ |
| [7.6](07-software-ue-self-test.md#76-patch-two-allow-an-ssb-to-cross-a-buffered-frame-edge) | Rebuild and synchronise; record whether frame-edge behaviour was exercised and physical streaming remained continuous. | ______ | ______ |
| [7.7](07-software-ue-self-test.md#77-patch-three-scale-prach-with-linear-amplitude) | Correct source/amplitude and successful 4-step random-access contention resolution. | ______ | ______ |
| [7.8](07-software-ue-self-test.md#78-apply-only-missing-patches-and-rebuild-the-ue) | Three reverse checks, fresh UE binary/build and dependency/source identity gates. | ______ | ______ |
| [7.9](07-software-ue-self-test.md#79-use-this-one-start-observe-packet-test-and-stop-procedure) | Sample stream, sync/MIB/SIB1, access, both RRC/registration sides, accepted session, pool and bound packets by mode. | ______ | ______ |
| [7.10](07-software-ue-self-test.md#710-first-pass-simulated-samples-noise-and-several-ues) | Baseline from printed flags; noise snapshots/scopes validated; multiple UEs have distinct live contexts and simultaneous traffic. | ______ | ______ |
| [7.11](07-software-ue-self-test.md#711-second-pass-conducted-fdd-paths-and-gain-calibration) | Both approved budgets, continuous streams, correct filter, stable non-clipped level and all §7.9 observations. | ______ | ______ |
| [7.12](07-software-ue-self-test.md#712-third-pass-the-ota-bladerf-example) | Authorised OTA power and sustained observations, sample stability and packet results for the actual site. | ______ | ______ |
| [7.13](07-software-ue-self-test.md#713-read-the-statistics-and-packet-watcher-without-overstating-them) | Correct statistics cadence and raw IPv4 watcher with new packets; tunnel and interface-bound evidence remains primary. | ______ | ______ |
| [7.14](07-software-ue-self-test.md#714-diagnose-the-first-failed-boundary-and-stop-cleanly) | Only the owned gNB/UE pair stopped; confirm process absence on dedicated hosts or exact process lifetime on shared hosts. | ______ | ______ |

### E.8.9 Chapter 8

Table E-23: Chapter 8 gates in printed order.

| Chapter.section | Check to record | Status/date | Evidence |
|---|---|---|---|
| [8.3](08-sims-and-commercial-handsets.md#83-prepare-pysim-and-make-a-read-only-card-inventory) | Intended card; public readback, known MNC length and understood optional-file errors. | ______ | ______ |
| [8.4](08-sims-and-commercial-handsets.md#84-rehearse-every-sim-studio-screen-without-a-card) | Fake SPN-only rehearsal observes verification, reread and snapshot while Core network stays offline. | ______ | ______ |
| [8.5](08-sims-and-commercial-handsets.md#85-programme-the-test-plmn-with-the-kit-script-then-read-back) | Same physical card read back privately, expected public identity/MNC length/selectors/network name and no unrelated writes. | ______ | ______ |
| [8.6](08-sims-and-commercial-handsets.md#86-match-the-core-then-prove-each-cards-subscriber-with-a-software-sim) | Private matching authentication inputs, card evidence, then simulated RRC, registration, session and gateway packet flow per identity. | ______ | ______ |
| [8.7](08-sims-and-commercial-handsets.md#87-match-the-handset-and-radio-to-any-selected-nr-band) | Confirmed band row, full tuple, exact handset SA support and radio chain reach. | ______ | ______ |
| [8.8](08-sims-and-commercial-handsets.md#88-review-the-gnb-re-establishment-fallback-and-rebuild-only-if-needed) | Reverse source and binary gate. Fresh fallback, RRC, registration, session recovery and packets when exercising the defect. | ______ | ______ |
| [8.9](08-sims-and-commercial-handsets.md#89-prepare-the-phones-settings-without-treating-a-menu-as-proof) | Test subscription selected for data/calls; saved APN and radio preference persist. Simulation uses explicit PDU list with passing session. | ______ | ______ |
| [8.10](08-sims-and-commercial-handsets.md#810-conducted-phone-test-calculate-both-directions-before-coupling) | Signed two-way budgets, measured isolation/no overload and closed-box RRC/registration/session/browser checks. | ______ | ______ |
| [8.11](08-sims-and-commercial-handsets.md#811-run-the-authorised-over-the-air-phone-test) | Complete OTA phone gates, fresh mobile-data page with Wi-Fi off and recorded model, firmware and radio settings. | ______ | ______ |
| [8.12](08-sims-and-commercial-handsets.md#812-read-the-registration-pdu-and-browsing-gates-in-order) | Same-attempt RRC, AMF registration, PDU plus address and fresh phone browsing or simulated bound packets. | ______ | ______ |
| [8.13](08-sims-and-commercial-handsets.md#813-diagnose-the-first-failed-boundary-and-preserve-the-evidence) | Failed boundary and all its later dependencies pass on a new run for the same mode and subscriber. | ______ | ______ |

### E.8.10 Chapter 9

Table E-24: Chapter 9 gates in printed order.

| Chapter.section | Check to record | Status/date | Evidence |
|---|---|---|---|
| [9.2.2](09-ims-vonr-vinr-and-sms.md#922-budget-the-shield-box-path-and-record-timing) | Written reference grid, duplex timing, equipment compatibility and both conducted power budgets. | ______ | ______ |
| [9.3](09-ims-vonr-vinr-and-sms.md#93-read-the-ims-deployment-before-applying-it) | All five rendered stages with correct PFCP, socket/copy changes, identity, pool and placement. | ______ | ______ |
| [9.4](09-ims-vonr-vinr-and-sms.md#94-deploy-ims-and-establish-two-pfcp-associations) | Ready IMS, right headless N4/N3 paths, two stable associations, correct AMF restart order and fresh cell/session gates. | ______ | ______ |
| [9.5](09-ims-vonr-vinr-and-sms.md#95-provision-the-ims-identities-and-prove-discovery) | All three IMS aliases, DNS at live pods and expected 5QI/PCC profile present; registration is tested later. | ______ | ______ |
| [9.6](09-ims-vonr-vinr-and-sms.md#96-patch-one-permit-pdu-session-setup-without-nas-pdu) | Guard and build verified; a real Setup with optional NAS absent completes. | ______ | ______ |
| [9.7](09-ims-vonr-vinr-and-sms.md#97-patch-two-add-release-and-report-media-qos-flows-correctly) | Voice/video QoS add, successful Modify and release; correct response and media framing in captured evidence. | ______ | ______ |
| [9.8](09-ims-vonr-vinr-and-sms.md#98-normalise-the-video-offer-for-the-recorded-phone-pair) | Initial video offer normalised in both directions; required codecs/bitrate, nonzero accepted ports and real sound/picture. | ______ | ______ |
| [9.9](09-ims-vonr-vinr-and-sms.md#99-first-mode-investigate-ims-over-two-simulated-ues) | Record simulated scope; two distinct IMS tunnels, registrations, both call directions, N5/NGAP and SMS/RP evidence for full pass. | ______ | ______ |
| [9.10](09-ims-vonr-vinr-and-sms.md#910-second-and-third-modes-register-phones-then-call) | Current phone registrations, two-way audio/video, QoS add/Modify/release and uncorrupted media by physical mode. | ______ | ______ |
| [9.11](09-ims-vonr-vinr-and-sms.md#911-capture-the-call-and-use-the-media-tools-honestly) | Nonzero uncorrupted two-way media, decoded successful flow modification/add and release, and human audio/video acceptance. | ______ | ______ |
| [9.12](09-ims-vonr-vinr-and-sms.md#912-deploy-the-smsc-and-follow-an-sms-from-sender-to-receiver) | SMSC ready, both receiving inboxes and delivered Ops states; tie to actual SIP MESSAGE and RP acknowledgement. | ______ | ______ |
| [9.13](09-ims-vonr-vinr-and-sms.md#913-reach-ops-edit-welcome-messages-groups-and-sms-broadcasts) | Saved, reloaded site/default/group settings and delivery to both intended phones; welcome uses accurate first-attach/site map. | ______ | ______ |
| [9.14](09-ims-vonr-vinr-and-sms.md#914-patch-three-broadcast-a-warning-in-sib8) | SIB8 build/source alignment, watcher encoded content and independently received identifier/serial/content. | ______ | ______ |
| [9.15](09-ims-vonr-vinr-and-sms.md#915-verify-cell-broadcast-in-simulation-then-shield-boxes-then-ota) | Matched simulated SIB8 or SI evidence, then recorded cabled and OTA display/category and withdrawal if commissioned. | ______ | ______ |
| [9.16](09-ims-vonr-vinr-and-sms.md#916-optional-a-short-assistant-conversation-over-sms) | Optional inbound question and returned answer in same thread, with final delivery states. | ______ | ______ |

### E.8.11 Chapter 10

Table E-25: Chapter 10 gates in printed order.

| Chapter.section | Check to record | Status/date | Evidence |
|---|---|---|---|
| [10.2](10-oran-near-rt-ric-and-e2.md#102-estimate-the-resource-and-measurement-budget-for-your-band) | Preserve selected grid, current gNB UE flags and DL/UL symbol counts; document the requested report period. | ______ | ______ |
| [10.3](10-oran-near-rt-ric-and-e2.md#103-build-the-matching-flexric-controller-plug-ins-and-monitor) | Requested compiler/protocol cache values, controller and monitor binaries, eight model libraries and resolved dependencies. | ______ | ______ |
| [10.4](10-oran-near-rt-ric-and-e2.md#104-build-an-e2-agent-that-tolerates-loss-of-the-ric) | E2 enabled with matching versions, robust-agent binary evidence and the simulator device library. | ______ | ______ |
| [10.5](10-oran-near-rt-ric-and-e2.md#105-deploy-the-monitor-only-ric-in-kubernetes) | Cluster verify gate, ready workload, exact E2 address/port, expected image/build and stable status. | ______ | ______ |
| [10.6](10-oran-near-rt-ric-and-e2.md#106-connect-the-gnb-and-read-its-first-kpm-indications) | Matching controller setup and live subscription indications, then traffic-correlated reports and application observations. | ______ | ______ |
| [10.7](10-oran-near-rt-ric-and-e2.md#107-follow-the-measurements-through-prometheus-and-grafana) | Current scrape, association and indication; selected rate rises during controlled UL and falls after the load. | ______ | ______ |
| [10.11](10-oran-near-rt-ric-and-e2.md#1011-verify-that-the-cell-survives-losing-the-ric) | Cell and UE traffic remain up during RIC outage; same identity returns and new subscription gives loaded reports. | ______ | ______ |

### E.8.12 Chapter 11

Table E-26: Chapter 11 gates in printed order.

| Chapter.section | Check to record | Status/date | Evidence |
|---|---|---|---|
| [11.1](11-multi-site-and-high-availability.md#111-plan-the-sites-identity-and-band) | Reviewed site band/grid, unique simulator or real identities, tested equipment and per-direction protection/authority by mode. | ______ | ______ |
| [11.2](11-multi-site-and-high-availability.md#112-make-one-outbound-only-backhaul-work) | Current WireGuard handshake, IP forwarding, both directions and intended N2/N3 backhaul; keep hub console available. | ______ | ______ |
| [11.3](11-multi-site-and-high-availability.md#113-prepare-allocate-enrol-and-publish-the-site) | Published revision and unique site address/ID/NCI/PCI; first current handshake and SCTP ok. | ______ | ______ |
| [11.4](11-multi-site-and-high-availability.md#114-bring-up-two-cells-verify-traffic-and-calls-and-operate-them) | Per-site exporter reachable with fresh site/core observations and two-cell traffic/application evidence in actual scope. | ______ | ______ |
| [11.5](11-multi-site-and-high-availability.md#115-recover-a-site-when-outbound-udp-fails) | TCP tunnel status, handshakes, SCTP and current packet gate; verify return to direct transport where configured. | ______ | ______ |
| [11.6](11-multi-site-and-high-availability.md#116-separate-the-ha-node-mesh-from-the-site-hubs) | Both peer routes for every node and nonfragmenting 1392-byte ICMP payload over the 1420-byte mesh link. | ______ | ______ |
| [11.7](11-multi-site-and-high-availability.md#117-convert-the-primary-and-join-two-more-control-planes) | Three joined control-plane members with real quorum/health/route evidence and private admin context. | ______ | ______ |
| [11.8](11-multi-site-and-high-availability.md#118-install-two-replica-storage-and-migrate-the-four-claims) | Four accepted bound claims, current restore counts or checksums, and two live replicas on distinct eligible hosts. | ______ | ______ |
| [11.9](11-multi-site-and-high-availability.md#119-place-workloads-spread-dns-and-open-longhorn-locally) | Current workload placement/DNS/storage and PFCP; fresh negotiated UE session and packets after placement. | ______ | ______ |
| [11.10](11-multi-site-and-high-availability.md#1110-drill-loss-failover-rebuild-and-failback) | Current failure and recovery timings for quorum, storage, pods, NG/PFCP, UE packets and IMS service, then failback. | ______ | ______ |

### E.8.13 Chapter 12

Table E-27: Chapter 12 gates in printed order.

| Chapter.section | Check to record | Status/date | Evidence |
|---|---|---|---|
| [12.1](12-operations-monitoring-and-troubleshooting.md#121-follow-a-measurement-through-the-system) | Every commissioned target appears and the queried source, interface, site and direction match the evidence. | ______ | ______ |
| [12.2](12-operations-monitoring-and-troubleshooting.md#122-deploy-monitoring-on-the-selected-cluster) | Monitoring workloads and Prometheus ready from cluster and LAN paths, with needed Services and reachability. | ______ | ______ |
| [12.3](12-operations-monitoring-and-troubleshooting.md#123-open-the-operator-views-and-read-every-dashboard) | Healthy data source, real recent Prometheus and Explore queries and matching dashboard inputs. | ______ | ______ |
| [12.4](12-operations-monitoring-and-troubleshooting.md#124-account-for-latency-and-set-a-directional-kpi-baseline) | Compare actual path RTT and directional load to the appropriate same-layer/timeband calculated limits. | ______ | ______ |
| [12.5](12-operations-monitoring-and-troubleshooting.md#125-drive-the-dashboards-in-a-quiet-test-window) | Dated idle/active/degraded/recovered phases and corresponding association, UPF session/traffic and mode-aware RAN signals. | ______ | ______ |
| [12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages) | Fixture, live rule, routed notification, intended SMS job and actual delivery observed separately; restore configured recipients. | ______ | ______ |
| [12.7](12-operations-monitoring-and-troubleshooting.md#127-operate-every-ops-page) | Authenticated Ops views, one intended subscriber record, alert history and actual gates for operator changes. | ______ | ______ |
| [12.8](12-operations-monitoring-and-troubleshooting.md#128-run-the-daily-preflight-stop-and-ordered-recovery) | Consistent core/PFCP, fresh gNB association and scheduler, bound UE flow, healthy monitor and scoped later stop. | ______ | ______ |
| [12.9](12-operations-monitoring-and-troubleshooting.md#129-repair-msg3-parsing-and-monitor-a-stalled-scheduler) | Exact binary/hunk and all harness outcomes; ongoing slots and fresh session; 7.2x PTP and counters if used. | ______ | ______ |
| [12.10](12-operations-monitoring-and-troubleshooting.md#1210-make-a-nightly-backup-and-restore-it-into-empty-databases) | Scheduled backup, verified matching day copy, exact scratch restore counts and cleanup. | ______ | ______ |
| [12.11](12-operations-monitoring-and-troubleshooting.md#1211-review-access-rotate-credentials-and-rehearse-a-clean-rebuild) | Verified backup, key-only scoped access, safe credential replacement and revocation, fresh service before routine users return. | ______ | ______ |
| [12.12](12-operations-monitoring-and-troubleshooting.md#1212-capture-first-then-test-one-boundary) | Bounded original and digest, first absent boundary, one justified change and fresh passing result for actual mode/service. | ______ | ______ |

**Check.** Reconcile each row with its linked source. Every applicable row has a result, date and evidence locator. Mark optional and upstream-only features with their explicit scope. Use the last passing row followed by the first failing one to route an unresolved result.

**If it goes wrong.** A summary with a missing original cannot close a gate. Go back to the responsible host and repeat the source check or mark it pending. If operation may disturb users, arrange a human-approved quiet window before repeating it. Preserve the original even if the repeated check passes.

> **With an AI agent.** Give it the local chapter and redacted final gate observations. Permit documentation work only.
>
> ```text
> Match this evidence to the chapter's exact Check and record the first
> unproven condition. Keep evidence paths, times, scope and exit statuses.
> Do not change an old result or run a live network or radio operation.
> ```
>
> The human validates the original outputs and the retained scope before signing.

## E.9 Gates, terms and where we go next

- Address and route ownership matches the actual topology and separation of Service, host and subscriber addresses.
- Each surveyed interval links to original acquisitions and a separately accepted cell tuple.
- Physical tests carry the power or authority evidence and any fronthaul-specific timing gates. Results remain separate for simulated, conducted and OTA operation.
- Subscriber allocations and site IDs are unique during simultaneous operation, with secrets outside the worksheets.
- Every linked Check has a status and an owner wherever it remains open.

**Terms introduced in this appendix.** Gate and evidence reference — required observable result and locator for its underlying record. CIDR, DHCP and DNS — network prefix, address leases and name lookup. N2, N3, N4 — gNB control, gNB user packets and core forwarding control. Survey bin, occupancy, duty cycle — unit of measurement bandwidth, threshold proportion and fraction of active time. NR-ARFCN, GSCN, point A — frequency index, synchronisation index and grid origin. SCS, PRB, BWP, CORESET and PRACH — subcarrier separation, twelve-subcarrier block, selected grid portion, downlink control region and access preamble channel. Damage margin — separation between receiver limit and the strongest credible input. IMSI and MSISDN — subscriber identity and diallable number. Backhaul and fronthaul — links towards the core and towards the split radio. PTP — synchronisation protocol for the selected fronthaul topology.

Keep this appendix beside [lab.env](lab.env), [Chapter 5's spectrum method](05-spectrum-survey-and-radio-planning.md), [Chapter 6's physical checks](06-physical-gnb-on-any-sdr.md), the fault register and [Chapter 12's evidence procedure](12-operations-monitoring-and-troubleshooting.md). The evidence record can guide the next change and keeps the accepted build reproducible.

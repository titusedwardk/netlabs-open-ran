# Chapter 10 — The O-RAN layer: near-RT RIC and E2

```bash
# on every host used in this chapter
source ~/lab.env      # every terminal, every host, every chapter
```

At the end you will have an **E2** connection from an OpenAirInterface cell to a **near-real-time RAN Intelligent Controller (near-RT RIC)**, a program that observes and can request changes in a **RAN (radio access network)**. You will see measured uplink load in Grafana and confirm that the cell keeps running when the controller goes away. **OpenAirInterface (OAI)** supplies the **gNB**, the 5G base station, and the software **UE (user equipment)**, the device that attaches to it. **Open RAN** is the approach of exposing RAN interfaces so network components can interoperate. **O-RAN** refers to the specifications and architecture published by the O-RAN Alliance.

Allow a half day for a first build and telemetry pass. Build times depend on the host and whether the build cache already exists. The primary path needs a Chapter 2 cluster, the Chapter 3 core, the Chapter 4 modem build, and a Linux RAN host. Use an additional Linux host or virtual machine for each extra software UE, following Chapter 7. A **virtual machine** runs its own guest operating system. Physical modes need the Chapter 5 frequency plan, Chapter 6 radio equipment, Chapter 7 conducted bench and Chapter 8 handset setup. Chapter 9 services can stay up throughout the telemetry work.

**Test modes**

Table 10-1: The three ways to supply samples and traffic to the same E2 procedure.
| Mode | What you need | What changes in the commands | Proves | Does not prove |
|---|---|---|---|---|
| Simulated | OAI **rfsim (RF simulator)**, which exchanges digital **IQ (in-phase and quadrature)** samples. A software UE per subscriber, and the Chapter 7 **AWGN (additive white Gaussian noise)** model when testing noise. | gNB: add `--rfsim '--rfsimulator.[0].serveraddr' server` and use the prepared simulator configuration with `$RFSIM_GNB_ID` and `$RFSIM_NR_CELL_ID`. UE: add `--rfsim '--rfsimulator.[0].serveraddr' "$RAN_HOST_IP"`. Both use the flags printed by the running gNB as applicable. | OAI protocol processing, data sessions, E2 and telemetry. | Radio hardware, real time, or commercial handset interoperability. |
| Cabled or conducted | Matched **SDRs (software-defined radios)**, 50-ohm **coax** (shielded RF cable), fixed attenuators that reduce signal power, and a measured power budget. A phone in this mode goes in an RF shield box with coupling antennas. | For the Chapter 7 SDR gNB wrapper drop the rfsim flags and set `'--RUs.[0].att_tx' "$CABLED_TX_ATT" '--RUs.[0].max_rxgain' "$CABLED_RX_GAIN"` with its device selector and backoff. Software UE: drop the rfsim flags, set `--usrp-args` as in Chapter 7, and set `--ue-txgain "$CABLED_UE_TX_GAIN" --ue-rxgain "$CABLED_UE_RX_GAIN"`. Use the physical cell configuration. | The real physical layer, driver and timing plus the preceding E2 gates. | Antenna coverage or performance at a distance. |
| Over the air (OTA) | Reviewed antennas and written site authorisation for the band and power, after the Chapter 5 survey. Use the Chapter 8 phones for this chapter. | Use the same physical wrapper with `'--RUs.[0].att_tx' "$TX_ATT" '--RUs.[0].max_rxgain' "$RX_GAIN"`. Connect authorised test phones with the Chapters 8 and 9 settings. A software UE repeat uses `--usrp-args` and `--ue-txgain "$UE_TX_ATT" --ue-rxgain "$UE_RX_GAIN"`. | The selected handset, band, site and radio under the observed conditions, plus the E2 gates. | General handset, band, speed or coverage claims. |

**RF (radio frequency)** is the electrical signal the physical radio sends and receives. **Transmit backoff** is a reduction of the digital waveform level to prevent clipping. It is independent of the external attenuation and the radio's gain. See §10.6 for the conducted arithmetic.

**FDD (frequency-division duplex)** uses separate UL (uplink, UE to gNB) and DL (downlink, gNB to UE) frequencies. **TDD (time-division duplex)** uses the same carrier, a defined frequency channel, at different times. Our FDD example is band n1. The TDD example is band n78 and needs its own slot pattern and random-access configuration. E2 itself keeps the same address, port and messages in either case. **UERANSIM** is a core test tool with no OAI physical layer or OAI E2 agent. Use the Chapter 3 UERANSIM gate for core-only faults. For this chapter use OAI rfsim, which moves IQ over **TCP (Transmission Control Protocol)** port 4043.

## 10.1 Understand where control sits

**What we are doing.** Locate each interface before attaching a controller. Start with a monolithic gNB, where one OAI process contains the radio-access functions, and then consider a split gNB. A **CU (central unit)** handles higher parts of the radio protocol. A **DU (distributed unit)** handles the scheduler and time-sensitive processing near the radio. A **scheduler** chooses which UE can occupy which radio resources at each opportunity. A **PHY (physical layer)** turns coded data into radio signals and receives those signals. In an **O-DU** and **O-RU**, the O denotes the O-RAN architecture. A split-8 SDR exchanges time-domain samples with the host, where PHY processing lives. With split 7.2x, the O-RU takes lower-PHY processing and the O-DU retains upper PHY and scheduling. **Fronthaul** is the DU-to-radio link. [Section 1.1.4](01-architecture-and-planning.md#114-where-the-cu-du-and-ru-run-in-this-build) maps these units onto the kit's processes and machines.

**Why.** A controller restart, a bad sample link and a mobile core failure interrupt different paths. Keeping those paths distinct tells you which process, log and counter to inspect. The **5G core** authenticates subscribers and establishes packet sessions. The **AMF (Access and Mobility Management Function)** handles registration and mobility on **N2**, the base station's control connection to the core. **NGAP (NG Application Protocol)** exchanges those control messages. The **UPF (User Plane Function)** forwards subscribers' packets on **N3**, the gNB-to-core packet path, using **GTP-U (GPRS Tunnelling Protocol, User Plane)**. E2 comes from the RAN to the controller. A packet sent by a UE does not travel through the RIC. It can continue to pass if the telemetry path fails and the gNB's agent handles that failure safely.

![Figure 10-1: O-RAN management, control and radio paths](images/diagrams/ch10-oran-architecture.svg)

*Figure 10-1: E2 ends at RAN software. Open Fronthaul links the O-DU and O-RU. The optional direct M-plane path lets a management system reach the O-RU.*

### 10.1.1 Follow three control loops

The **SMO (Service Management and Orchestration)** coordinates the lifecycle of network functions: inventory, configuration, deployment and operational monitoring. **O1** is its management interface to managed O-RAN functions. Long-term optimisation can run in the **non-RT RIC (non-real-time RAN Intelligent Controller)** within the SMO. An **rApp** is an application hosted through that environment. It might use an hour of data to decide what policy is appropriate when a site gets busy. **A1** conveys policy, enrichment information or related guidance between the non-RT and near-RT sides. Policy is a standing constraint or preference. An immediate request to change behaviour uses a controller-to-node procedure.

Think of the time ranges as design categories. Below about 10 ms, the base station makes local decisions. For example, it must decode a transmission and schedule feedback or a retry in time for its radio protocol. The near-RT loop is roughly 10 ms to 1 s. An **xApp** is an application that uses the near-RT RIC to observe the RAN or request an action. Its loop observes, decides, sends a request, and checks the effect. Above roughly 1 s, an rApp can use longer observations to set policy. The exact application loop takes the reporting time, transport, queueing, decision and implementation time together. An xApp that deliberately gathers a window longer than a second remains an xApp. A short subscription period does not make an xApp suitable for local PHY deadlines.

In the kit, **FlexRIC** provides the near-RT process `nearRT-RIC`, the xApp library and the reference agent integrated into OAI. It exposes **E42**, FlexRIC's connection between its RIC and an xApp. Here the xApp connects by **SCTP (Stream Control Transmission Protocol)** on port 36422. SCTP preserves messages and provides logical streams within an **association**, the transport relationship between endpoints. The external E2 port is 36421/SCTP. A phone can have a data session with no E2 association. A healthy E2 association can also exist before the first phone attaches. Our cluster runs the FlexRIC monitoring path. An SMO, rApp platform and A1 policy exchange are architectural context for this build.

### 10.1.2 Place radio timing and management at the right interface

The **WG4 (Working Group 4) Open Fronthaul** planes have distinct purposes. Its **C-plane (control plane)** describes radio section processing for a specific transmission interval. Its **U-plane (user plane)** carries the associated radio samples. Its **S-plane (synchronisation plane)** aligns the radio and DU in time and frequency. Its **M-plane (management plane)** configures and monitors the O-RU, for example its software, state, alarms and radio parameters. **NETCONF (Network Configuration Protocol)** exchanges configuration and state with the radio. **YANG** defines the structured data and capabilities that NETCONF operates on. In a hierarchical arrangement the O-DU manages the O-RU over the M-plane and is managed over O1. In a hybrid arrangement a management system can also reach the O-RU's M-plane directly. An SMO can therefore coordinate RU management without carrying NETCONF inside E2 or sending WG4 C-plane packets over O1.

OAI's `doc/ORAN_FHI7.2_Tutorial.md` specifies mandatory S-plane synchronisation for the supported path, Category A O-RUs, and the practical requirements for network hardware and CPU allocation. **Category A** places downlink precoding, the processing that shapes a signal across antenna elements, at the DU. **PTP (Precision Time Protocol)** provides time from a **grandmaster**, the clock that other devices follow. Use a **NIC (network interface card)** with hardware time stamping and **DPDK (Data Plane Development Kit)**, which gives the fronthaul process fast access to the Ethernet device. Keep the designated processing cores isolated from ordinary work. Set the `FH_*` values and follow §6.16 for the DU build with `fhi_72`, the NIC setup, the clock and the radio. A split-8 SDR uses its device driver and approved clock sources from Chapter 6. Both choices have the same E2 exchange from the appropriate RAN software. For a split DU, confirm that the particular service model and action are offered at the node that owns the function. E2 cannot substitute for a PTP lock check or an S-plane alarm. The n77 simulator twin of the VVDN reference reached RRCSetup, the message establishing a radio control connection.

> **Not verified in our lab:** Confirm the O-RU timing and fronthaul gates, then check E2 setup and indications with the selected hardware.

### 10.1.3 Read setup, subscription, indication and control

**E2AP (E2 Application Protocol)** defines the message envelope. An **E2 node** is the entity that offers functions over that envelope, such as a monolithic gNB or a DU. A **RAN function** has an identifier and a definition that tells the RIC what it can do. An **E2SM (E2 service model)** defines the payload for one kind of function. These are different layers of the same exchange. The envelope can say “indication for request 1 and function 2”. The model says which bits inside the indication represent uplink throughput.

1. **E2 Setup.** The gNB opens the association and sends its global node identity and function definitions. The RIC returns its setup outcome. This is separate from NG Setup with the AMF. An accepted function tells the client what the agent advertises, and may describe only particular supported styles or actions.
2. **RIC Subscription.** The xApp obtains the node list through E42 and requests a function, trigger and action. A **trigger** says when to report, such as once a second. A **REPORT action** defines which measurements and UEs to include. The RIC maps the app's request to a node-side request and relays the response. Admission tells you the action was accepted. You still need measurements.
3. **RIC Indication.** The node sends a report on the subscribed action. The RIC delivers it to the xApp's **callback**, a function invoked when data arrives. A UE filter that matches no bearer can yield a successful subscription and silence.
4. **RIC Control.** A control-capable xApp requests an action and can get an acknowledgement or failure. A later observation tests whether the intended action took effect. A subscription can continue independently of an individual control action. A subscription delete releases the reporting state.

![Figure 10-2: E2 setup, subscription, indications and optional control](images/diagrams/ch10-e2-sequence.svg)

*Figure 10-2: The gNB initiates E2 Setup. The xApp uses E42. A report returns through the RIC, and any control action needs its own evidence of application.*

**E2SM-KPM (Key Performance Measurement)** supplies standard measurement definitions and reporting styles. The monitored default is a per-UE report with an **S-NSSAI (Single Network Slice Selection Assistance Information)** filter. A **slice** identifies a distinct service context on the same network. **SST (Slice/Service Type)** is its one-byte type. **SD (Slice Differentiator)** is its optional three-byte identifier. A **bearer** carries user data with the associated treatment. The default lab slice is `$SST/$SD`. **E2SM-RC (RAN Control)** specifies control styles, actions and parameters. OAI's `openair2/E2AP/README.md` lists its implemented capabilities. Read the node advertisement and implementation before sending an RC action. The snapshot also carries a scheduler hook for FlexRIC's custom **SLICE service model**, ID 145 in the recorded setup. KPM is ID 2 and RC is ID 3 in that build. The other advertised custom models are MAC, RLC, PDCP, GTP and TC. **MAC (Medium Access Control)** schedules and multiplexes radio traffic, **RLC (Radio Link Control)** handles segmentation and appropriate retries, **PDCP (Packet Data Convergence Protocol)** handles higher radio data functions such as ciphering and sequence handling, **GTP (GPRS Tunnelling Protocol)** carries tunneled packets, and **TC (Traffic Control)** names a further custom model. The upstream SLICE write stub and synthetic read function illustrate why an advertised ID is insufficient proof of working scheduling control.

## 10.2 Estimate the resource and measurement budget for your band

**What we are doing.** Work from the selected band to an uplink resource denominator. A **PRB (physical resource block)** is 12 adjacent subcarriers, the narrow frequency components of the waveform. **SCS (subcarrier spacing)** determines their separation. **Numerology** is the index μ that selects a family of time and frequency parameters. A **slot** is a scheduling time unit. A **symbol** is one waveform interval within it. With normal **cyclic prefix**, a short repeated waveform segment used for more reliable reception, count 14 symbols per slot. A 10 ms radio **frame** contains `10 × 2^μ` slots.

**Why.** Two results of 12 PRBs per grant can consume different amounts of air-time and bandwidth. A faster CPU may also run rfsim faster than wall time. Comparing throughput before checking directions, measurement periods, available PRBs and radio progress can make a policy appear to improve simply because the denominator changed.

**Before you start.** Keep the complete Chapter 5 planner output and Chapter 6 gNB configuration for the selected cell. Use `$NR_BAND` and the source table, then read the matching configuration. A **raster** constrains allowed frequency positions. An **ARFCN (Absolute Radio Frequency Channel Number)** encodes a frequency. **Point A** is the reference for the carrier resource grid. The **SSB (synchronisation signal and physical broadcast channel block)** is the signal from which a UE first acquires a cell. Preserving the raster, SSB, carrier and initial access parameters together matters in all three modes.

**Steps.**

1. Read this build's band rows. Use an official 3GPP frequency-range standard as the external cross-check during planning, as in §5.3.5. **3GPP (3rd Generation Partnership Project)** defines the NR radio standards. **NR (New Radio)** is the 5G radio interface. `nr_bandtable[]` in `common/utils/nr/nr_common.c` is the authority for what this OAI build knows. Its rows include band, UL/DL edges and channel-raster parameters.

   ```bash
   # on the RAN host
   awk -v band="$NR_BAND" '
     /nr_bandtable\[\] =/ { in_table=1 }
     in_table && $0 ~ ("[{]" band ",") { print; found=1 }
     in_table && /}};/ { exit !found }
   ' "$OAI_DIR/common/utils/nr/nr_common.c"
   ```

   You should see one or more rows for the selected band. The n1 row in the source starts `{1,    1920000,  1980000,  2110000,  2170000`. Multiple raster entries for one band are possible. An empty result stops band selection. Chapter 5 §5.8.5–5.8.9 derives the grid, including compliant n1, low-band n28, TDD n41 and FR2 n257. Use that procedure and the separate §5.8.4 n78 worked tuple. A row is a frequency fact. It cannot establish driver throughput, availability of a particular bandwidth, support for listen-before-talk, or legal permission.

2. Classify directions and map them to hardware and opportunities. Use §5.6.3 for the simulator/survey/cabled tone steps and §5.7.2 for the TDD survey. **FR1 (Frequency Range 1)** is the lower range in this chapter's band plan. It has paired FDD and unpaired TDD cells. **SDL (supplementary downlink)**, for example n75 or n76, supplies extra DL and needs an associated serving arrangement. **SUL (supplementary uplink)**, for example n80–n84 or n86, supplies extra UL. Neither one-way carrier on its own provides the two directions of the end-to-end test. Include the anchor band and the scheduler context that actually owns the experimental uplink. Treat n46 (5 GHz NR in unlicensed spectrum), n48 (shared spectrum under the Citizens Broadband Radio Service framework), n96 and n102 (6 GHz) as frequency and regulatory cases. Check equipment support, applicable channel access and site authorisation before configuring an OTA test in any band. Even unlicensed operation has conditions. The table includes FR1 edges up to 7.125 GHz. **FR2 (Frequency Range 2)** uses much higher frequencies, commonly called **mmWave (millimetre wave)**. Of the n257–n262 range the local table includes n257, n258, n260 and n261. **NTN (non-terrestrial network)** refers here to satellite access. OAI has n254, n255 and n256 NTN rfsim references. Their propagation delay and scheduling offsets change the experimental timing. Start with the reference and document its timing model before comparing it to a terrestrial run.

   > **Not verified in our lab:** Check n259, n262 and any other bands absent from this pin against your TS 38.101-2 release and OAI build. Confirm E2 operation separately on the selected FR2 hardware.

3. Find complete reference files. Their names indicate band, PRB count, numerology or hardware in different combinations. Pick the whole configuration and adapt it with §6.13.1, §6.14 or §6.15 as applicable. **PRACH (Physical Random Access Channel)** is where the UE first sends its access preamble. A numerical PRACH index has different meanings in the paired, unpaired and FR2 tables. For FDD remove any leftover TDD configuration block when preparing the file. For TDD preserve slot and mixed-symbol assignments, special timing and the unpaired PRACH interpretation in §6.14.

   ```bash
   # on the RAN host
   find "$OAI_DIR/targets/PROJECTS/GENERIC-NR-5GC/CONF" "$OAI_DIR/ci-scripts/conf_files" \
     -name "*.band${NR_BAND}.*.conf" -print
   test -f "$OAI_DIR/ci-scripts/conf_files/gnb.sa.band257.u3.66prb.rfsim.conf"
   test -f "$OAI_DIR/targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band257.u3.32prb.usrpx410.conf"
   ```

   You should see the matching reference paths where a reference exists, and both FR2 checks exit zero on the book tree. Other starting points in the generic configuration directory include `gnb.sa.band41.fr1.106PRB.usrpb210.conf`, `gnb.sa.band66.fr1.24PRB.usrpx300.conf`, `gnb.sa.band77.fr1.273PRB.2x2.usrpn300.conf`, and `gnb.sa.band254.ntn.mu1.24prb.rfsim.conf`, `gnb.sa.band255.ntn.mu0.25prb.rfsim.conf` and `gnb.sa.band256.ntn.mu0.25prb.rfsim.conf`. Support must be checked for each tuple. FR2 data at 120 kHz and SSB at 120 or 240 kHz need the appropriate raster. Read OAI's `doc/analog_beamforming.md` for beam handling and Chapter 6 for the n261 references. Chapter 6 used the 66-PRB n257 file to reach RRCSetup in loopback without mmWave hardware. The 32-PRB X410 file is a different chain requiring conversion to the target RF band.

4. Check both ends' tuning ranges before a physical repeat. §6.15 Table 6-15 gives the detailed radio comparison. bladeRF 2.0 tunes 47 MHz–6 GHz and the USRP B2xx 70 MHz–6 GHz. They cover low paired bands such as n28, n1, and mid-band n41/n77/n78 within their tuning limits. They can tune n46 and n48, and only a sliver at the bottom of n96/n102. Complete occupied bandwidth, front-end filters, duplexing and access mechanisms still govern use. LimeSDR to 3.8 GHz covers n28, n1, n41, n48, the n78 range up to its edge and part of n77. It cannot tune n46/n96/n102. X410 to 7.2 GHz can tune the FR1 extremes discussed here. None of these radios directly tune FR2. FR2 physical work needs an external up/down-converter or a dedicated FR2 O-RU, a beam-capable antenna array and a plan for steering and calibrating its beams. An O-RU reaches the bands declared for its exact unit and radio front end. Check the phone's exact model and regional variant against the manufacturer's supported NR bands and standalone modes before using it. Chapter 6 §6.16 gives the 7.2x timing and transport checks. Channel support by the gNB alone cannot pass the handset gate.

5. Count what can carry the uplink. First compute `slot_ms = 1 / 2^μ`. For each pattern period, count complete uplink slots, then count allowed UL symbols in mixed slots. For a theoretical uniform-width envelope, multiply by the number of carrier PRBs: `N_PRB × (14 × full_UL_slots + mixed_UL_symbols)` PRB-symbols per period. Repeat the calculation for DL and count **guard symbols**, the unused intervals reserved for direction switching. A **BWP (bandwidth part)** is the active group of PRBs within a carrier. Preamble occasions, control, retransmissions, unavailable symbols, a smaller BWP and grants that will not fit can all reduce the envelope available for new UL data.

   * **Simulated.** The compliant n1 example is μ=0, 15 kHz, 1 ms per slot and 52 PRBs. A nominal one-second interval contains 1,000 radio slots in a real-time clock model. The separate UL carrier has a gross `52 × 14 × 1,000 = 728,000` UL PRB-symbols in that ideal interval. The n78 reference is μ=1, 30 kHz, 0.5 ms per slot, 106 PRBs, and has a 5 ms period of seven DL slots, one mixed slot with six DL and four UL symbols plus four guard symbols, and two UL slots. That is `(2 × 14 + 4) / 140 = 22.9%` gross UL time and `(7 × 14 + 6) / 140 = 74.3%` gross DL time. The gross UL envelope is `106 × 32 = 3,392` PRB-symbols per period. At μ=3, 120 kHz, the n257 66-PRB reference runs at 0.125 ms per slot. Its ten-slot TDD pattern occupies 1.25 ms. With the corresponding 32 UL symbols it gives `66 × 32 = 2,112` UL PRB-symbols per period. These are arithmetic ceilings under the stated patterns. Use radio-frame deltas for measured rfsim progress. Its CPU-dependent elapsed wall time is a separate observation.
   * **Cabled.** The same time/frequency arithmetic holds on your conducted topology. Verify placement and retransmissions with the real drivers. FDD needs separate directional paths. TDD needs the Chapter 6/7 switching and safe path design. Check PTP and fronthaul counters first if using a 7.2x O-RU.
   * **Over the air.** Derive the same envelope from the authorised configuration. TDD interference and feedback opportunities may differ with neighbour timing. Use §5.7.2's TDD survey and duty method. Record radio conditions and give capacity results only for the band, pattern, BWP, handset and load tested.

**Check.** For any band, preserve one record that includes the planner's accepted grid, the UE flags from the live gNB and the UL/DL symbol counts. The controller's KPM monitor uses `period_ms = 1000` in `examples/xApp/c/monitor/xapp_kpm_moni.c`; it copies this into both the event trigger's reporting period and the action definition's granularity. At real-time speed one 1 s report interval spans 1,000, 2,000 or 8,000 nominal slots at 15, 30 or 120 kHz respectively, before direction filters. Changing μ changes the number and duration of the slots under a report. It leaves the requested reporting interval unchanged. Compare measurements over whole pattern periods or stable multi-period windows. The number of grant opportunities and their symbols still comes from the pattern.

**If it goes wrong.** UE access can fail before E2 data appears. Diagnose the advertised grid and PRACH with Chapter 7. The lab's n78 bladeRF trial hit RX overruns, a condition where the host cannot consume received data in time, in faults R3/R4. Use the known simulator gate before testing physical TDD. The reference n78 UE flags are `-C 3619200000 --CO 0 -r 106 --numerology 1 --band 78 --ssb 516`. For the n257 loopback reference they are `-C 27975360000 --CO 0 -r 66 --numerology 3 --band 257 --ssb 48`. The compliant n1 generated tuple reports `--ssb 202`. The archived slicing cell used a different RF tuple. The actual `Command line parameters for OAI UE:` line is the authority for each run. **RRC (Radio Resource Control)** manages the UE's radio connection. Reaching RRCSetup is an access gate, before authentication and data.

> **With an AI agent.** Give a read-only agent the band row, Chapter 5 planner output, the selected gNB reference and a sanitised command-line log.
>
> ```text
> Check the selected reference against the OAI band table. Show the UL and DL
> carrier choices, SSB and UE flags, calculate the full and mixed slot symbol
> counts, and show the KPM report's slot counts. Run no modem.
> ```
>
> Compare the gate to the real gNB log yourself. The human approves the radio and clock configuration.

## 10.3 Build the matching FlexRIC controller, plug-ins and monitor

**What we are doing.** Build FlexRIC from the OAI **submodule**, a separate Git repository with its own pinned revision. A **patch** is a set of text additions, removals and surrounding context. Build a clean RIC copy for the controller-side patches. The Chapter 4 restored source also has local changes for the gNB. Keep its history and runtime separate from this controller build.

**Why.** The sender and receiver must agree on both E2AP and the KPM encoding. **ABI (application binary interface)** is the compiled calling and data-layout contract. It matters when a process loads a **shared library**, an installed compiled module. A familiar filename is insufficient. Match the library's source and version to the executable that loads it. The book pin is OAI `2026.w11`, commit `c1462838`, with FlexRIC `6a595d8b243601b7148f60b5cb2cec47658e58c5`. Both ends here use E2AP v2.03 (`E2AP_V2`) and KPM v2.03 (`KPM_V2_03`).

**Before you start.** Finish Chapter 4's source inspection or restore. **GCC (GNU Compiler Collection)** compiles C and C++. Use `gcc-13` and `g++-13` for this build. **CMake** configures a build and caches the compiler and options in `CMakeCache.txt`. **Make** or **Ninja** executes the resulting build rules. Prepare those programs, the SCTP headers in `libsctp-dev`, and the regular-expression library headers in `libpcre2-dev`. The cluster build uses the public `docker.io/library/ubuntu:22.04` image, the [Ubuntu Toolchain PPA](https://launchpad.net/~ubuntu-toolchain-r/+archive/ubuntu/test) for GCC 13, and the Ubuntu repositories for the remaining packages. The RIC runtime uses that same Ubuntu image and `docker.io/library/python:3.12-slim` for its exporter. Use a prepared package cache if offline. Set `XAPP_MULTILANGUAGE=OFF` so this C xApp build avoids **SWIG**, the bindings generator for other languages.

**Steps.**

1. Read the pins and compiler before creating a clean local controller copy.

   ```bash
   # on the RAN host
   gcc-13 -dumpversion
   g++-13 -dumpversion
   git -C "$OAI_DIR" ls-tree "$OAI_COMMIT" openair2/E2AP/flexric
   test ! -e "$HOME/ch10-flexric" &&
     git clone --no-checkout "$OAI_DIR/openair2/E2AP/flexric" "$HOME/ch10-flexric" &&
     git -C "$HOME/ch10-flexric" checkout --detach 6a595d8b243601b7148f60b5cb2cec47658e58c5
   ```

   You should see:

   ```text
   13
   13
   160000 commit 6a595d8b243601b7148f60b5cb2cec47658e58c5	openair2/E2AP/flexric
   ```

   Git also reports a checkout of the pinned revision. The `160000` entry identifies a submodule. Check that the source paths exist before compiling. Chapter 4 gives the offline restore route. A **detached HEAD** checks out a specific revision without changing a named branch. Keep any existing build and choose a fresh directory if you need a second copy.

2. Apply the KPM filter fix. In `examples/xApp/c/monitor/xapp_kpm_moni.c`, `filter_predicate()`, the hunk starts at old line 272 immediately after allocating the octet-string value. An **octet string** is a sequence of bytes. This is the key edit in `ran/oai/patches/xapp_kpm_moni-snssai-filter.patch`:

   ```diff
   -  const size_t len_nssai = 1;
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
   ```

   `getenv()` reads process settings. `strtoul()` with base zero accepts decimal or an explicit `0x` hexadecimal value. The byte-sized SST falls back to the existing function argument. SD falls back to 1. Supply an explicit `0x` prefix when passing `$SD`. The assertion documents the 24-bit field bound. A Release build can remove assertions, so validate values before launch. The print names the actual filter. The length drives both the advertised field length and allocation. The four assignments place SST first, then the three SD bytes in most-significant-first order. OAI's `openair2/E2AP/RAN_FUNCTION/O-RAN/ran_func_kpm.c`, `capture_sst_sd()` and `nssai_matches()`, give a one-byte test the absent-SD interpretation and look for the absent marker `0xffffff`. An accepted SST-only test therefore misses the numbered slice. Fault diagnosis uses the exact slice filter before it changes transport.

   The standalone patch has historical absolute headers. Pass the relative destination explicitly as the cluster builder does:

   ```bash
   # on the RAN host
   cd "$HOME/ch10-flexric" || exit
   patch --batch --forward --dry-run -p0 examples/xApp/c/monitor/xapp_kpm_moni.c \
     < "$KIT/ran/oai/patches/xapp_kpm_moni-snssai-filter.patch" &&
   patch --batch --forward -p0 examples/xApp/c/monitor/xapp_kpm_moni.c \
     < "$KIT/ran/oai/patches/xapp_kpm_moni-snssai-filter.patch"
   ```

   You should see:

   ```text
   checking file examples/xApp/c/monitor/xapp_kpm_moni.c
   patching file examples/xApp/c/monitor/xapp_kpm_moni.c
   ```

   Verify that the filter sends the SST and three SD octets. The monitor log shows the selected values after it subscribes.

3. Apply the two RIC patches in cluster build order.

   ```bash
   # on the RAN host
   (
     set -e
     cd "$HOME/ch10-flexric"
     for patch_file in flexric-netlabs-ric.patch flexric-ric-e2-node-replace.patch; do
       git apply --check "$KIT/ran/ric/patches/$patch_file"
       git apply "$KIT/ran/ric/patches/$patch_file"
     done
     git diff --stat
   )
   ```

   You should see a diff listing the monitor, database, registry and message-handler paths described below. `git apply --check` previews each hunk against the current text. A failure stops before the corresponding apply. Read numbers below as old-side hunk anchors in the exact patches.

   * **`flexric-netlabs-ric.patch`.** In `examples/xApp/c/monitor/xapp_gtp_mac_rlc_pdcp_moni.c` near 27, 102, 118 and 153, add `string.h`, add `sm_interval()` and `sm_enabled()`, and replace four fixed `"1_ms"` arguments with `sm_interval()`. An unset period defaults to `10_ms`. The source accepts 1, 2, 5 and 10 ms for these custom reports. The model selector checks the names in `XAPP_SMS`; the supported use here is a comma-separated list. Each optional subscription retains its own callback and success assertion. The cluster selects MAC and RLC. These changes reduce traffic before it travels over E2. In `examples/xApp/c/monitor/xapp_kpm_moni.c`, `init_kpm_meas_unit_hash_table()` near 77, initialise the lookup table before opening the measurement list and allow `getenv("KPM_MEAS_LIST")` to override the compiled path. If the file is missing, the unit dictionary can be empty without breaking its initialisation. In `src/ric/not_handler_ric.c` near 44, include `stdio.h` and print and flush `[E2AP]: E2 node disconnected Node ID %d`. The exporter follows that line. In `src/xApp/db/db.c` near 161 and 168, call `db_skip()` before database insertion. SQLite is a database stored in files. The new table stores the last saved time for up to 64 node/model combinations. A **mutex** lets one thread at a time change shared state. The mutex covers timestamp lookup and update. The environment period is converted from milliseconds to microseconds. Defaults keep about one MAC, RLC, PDCP or GTP report per model and node per second. Zero keeps all. Other report types, including KPM, pass straight through. Callbacks upstream of the write still see the original reports.
   * **`flexric-ric-e2-node-replace.patch`.** In `src/ric/msg_handler_ric.c` add the comparator near old 305 and use it in `e2ap_handle_setup_request_ric()` near old 334 to look up the full global node ID before adding the incoming setup. Drop the old connection entry and its subscriptions before installing the replacement. In `src/lib/msg_hand/reg_e2_nodes.c`, `add_reg_e2_node()` near 166, update an existing registry entry instead of inserting a second row. The xApp sees one node. In `src/ric/map_e2_node_sockaddr.c`, `add_map_e2_node_sad()` near 90, remove an old binding by node and by peer before inserting their new pair. Near 133 and 151, `rm_map_sad_e2_node()` checks a peer before extraction and `find_map_e2_node_sad()` yields an empty result for a missing entry. `src/ric/not_handler_ric.c:notification_handle_ric()` near 29 and 39 handles shutdown for a peer with no registered node. `src/ric/endpoint_ric.c:e2ap_send_bytes_ric()` near 122 treats a send to an already removed node as best-effort. These changes update all three views of node ownership and close the gap when setup or shutdown arrives during cleanup.
   * **Delete and indication lifetimes.** In the same replacement patch, `src/ric/iApp/e2_node_ric_id.h` adds a `deleting` flag. In `src/ric/iApp/map_ric_id.c` near 88–166, initialise, free and maintain a dropped-request list and compare full request identities. Near 212–246, `begin_delete_map_ric_id()`, `take_delete_map_ric_id()` and `rm_node_map_ric_id()` look up deletes under the write lock, return a copy of the node identity for forwarding, claim one confirmation at a time, and retire every request owned by a removed node. Keep enough app-side identity to confirm a later delete locally if needed. Remove that state when the xApp goes away. `map_ric_id.h` declares the result states and operations. `e42_iapp.c:gen_e2ap_subs_delete()` around 160 dispatches on that state and `rm_e2_node_subs_iapp()` around 331 batches confirmations after removing node subscriptions. `e42_iapp.h` and `e42_iapp_api.c/.h` publish cleanup and request-presence checks to the RIC. `xapp_ric_id.c` around 26 fixes the ID comparator to compare the two apps. Without that, equal local request numbers from different apps can be mistaken for the same request.
   * **Late events.** `src/ric/iApp/msg_handler_iapp.c` checks mappings in `e2ap_handle_subscription_response_iapp()` and `e2ap_handle_ric_indication_iapp()`. The hunk near old 354 changes `e2ap_handle_e42_ric_subscription_delete_request_iapp()` to handle a request that is already gone. Its `confirm_delete_iapp()` centralises the confirmation emitted by a successful claim. Its header declares that helper. `src/ric/msg_handler_ric.c:stop_pending_event()` around 66 protects timer removal with a mutex. The handlers around 110–170 check both pending and request state before processing subscription or deletion replies and failures. `e2ap_handle_indication_ric()` around 211 drops retired requests before invoking the decoder. `src/ric/near_ric.c` around 256, 323, 378 and 455 updates `consume_fd()`, `pend_event()`, `next_asio_event_ric()` and `e2_event_loop_ric()`. It uses the lock for pending-event lookup and consumption and treats a notification for an already removed timer as stale. These are ownership and ordering changes. A failed live subscription is still a failure. A live failure is not changed into a successfully completed request. See §10.11 for the recorded runtime limits.

4. Build in a separate prefix. Use GCC 13, E2AP V2 and KPM 2.03 on both the controller and the embedded agent. Build the selected runtime targets and install the eight service-model libraries under the same prefix.

   ```bash
   # on the RAN host
   cmake -S "$HOME/ch10-flexric" -B "$HOME/ch10-flexric/build" \
     -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=gcc-13 -DCMAKE_CXX_COMPILER=g++-13 \
     -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DXAPP_MULTILANGUAGE=OFF \
     -DE2AP_VERSION=E2AP_V2 -DKPM_VERSION=KPM_V2_03 -DXAPP_DB=SQLITE3_XAPP -DUNIT_TEST=FALSE \
     -DCMAKE_INSTALL_PREFIX="$HOME/ch10-flexric/install" -DCMAKE_INSTALL_LIBDIR=lib &&
   cmake --build "$HOME/ch10-flexric/build" --parallel "$BUILD_JOBS" --target \
     nearRT-RIC xapp_kpm_moni xapp_gtp_mac_rlc_pdcp_moni \
     mac_sm rlc_sm pdcp_sm gtp_sm slice_sm tc_sm kpm_sm rc_sm &&
   cmake --install "$HOME/ch10-flexric/build"
   ```

   You should see build/install progress followed by a zero exit. The build directory should hold `examples/ric/nearRT-RIC`, `examples/xApp/c/monitor/xapp_kpm_moni` and `examples/xApp/c/monitor/xapp_gtp_mac_rlc_pdcp_moni`. The following gate checks the chosen values even if an executable was left over from an earlier configure. `ldd` lists libraries that a program needs at startup.

**Check.**

```bash
# on the RAN host
rg '^(CMAKE_C_COMPILER|E2AP_VERSION|KPM_VERSION|XAPP_MULTILANGUAGE|XAPP_DB):' \
  "$HOME/ch10-flexric/build/CMakeCache.txt"
find "$HOME/ch10-flexric/install/lib/flexric/" -maxdepth 1 -name '*.so' | wc -l
ldd "$HOME/ch10-flexric/build/examples/ric/nearRT-RIC"
test -x "$HOME/ch10-flexric/build/examples/xApp/c/monitor/xapp_kpm_moni"
```

You should see GCC 13 and the requested protocol values, a count of eight, and library resolutions with no `not found` line. Resolve all of those before opening a controller socket. This build gate is identical for simulated, cabled and OTA traffic later. Only an attached test verifies service-model interoperability. The controller and both monitor targets were built and the eight libraries installed offline with GCC 13. No controller socket was opened during that check.

**If it goes wrong.** If CMake records the wrong compiler, configure in a new build directory. For a KPM filter path error, check the explicit target shown above. If a patch passes the reverse check, inspect the existing change before applying anything else. Check the build exit status and the expected executable paths.

> **With an AI agent.** Hand it the pinned tree and these three patch files. Give it permission to read source and work in a fresh local copy.
>
> ```text
> Show the patch dry-runs, the affected functions, the compiler and version
> cache entries, and the service-model file count. Keep the working runtime
> separate. Leave controller and modem processes stopped.
> ```
>
> Review each hunk and the Check output yourself before installing or starting a runtime.

## 10.4 Build an E2 agent that tolerates loss of the RIC

**What we are doing.** Add the agent to the OAI executable and patch the client path. The node and the cluster RIC have separate binaries. `E2_AGENT=ON` links the agent into the gNB. Apply both `gnb-e2-*.patch` files in the FlexRIC submodule, where the agent lives, and rebuild the modem.

**Why.** With the older agent, an absent controller could stall socket work. With the first nonblocking fix alone, a controller outage and return could leave multiple Setup responses. The second response tried to remove a timer already removed by the first. The resulting **assertion**, a program check that terminates on failure, killed the entire gNB. The recorded log ended with:

```text
Assertion `z_node != tree->dummy && "Trying to extract a key not found in the tree"' failed.
```

`src/util/alg_ds/ds/assoc_container/assoc_rb_tree.c:457`, `assoc_rb_tree_extract()`, is where the missing key was detected. The call came from `stop_pending_event()`, through the bi-directional map of timers and event IDs. A healthy design keeps the scheduler and core session running when this optional interface is down.

**Before you start.** Identify the exact Chapter 4 native build and hardware family. In a portable E2 bundle the portable builder already applies these two patches and records their names in `BUILD_INFO`; see §4.5. These instructions use a new native build directory. Default simulation needs no device, cabled and OTA use the matching installed radio module, and a 7.2x DU retains its reviewed §6.16 `fhi_72` options. Leave the deployed cell running its own untouched binary until the simulated acceptance and outage check pass.

**Steps.**

1. Read the implementation in order. The paths below are relative to `$OAI_DIR/openair2/E2AP/flexric`.

   * **`gnb-e2-no-ric.patch`.** `src/agent/endpoint_agent.c` around old lines 33 and 44 adds `SOCK_NONBLOCK` and enables association-change notifications in `init_sctp_conn_client()`. `e2ap_recv_msg_agent()` around 97 receives into 65,536 bytes, returns `NONE` on would-block or interruption, classifies end-of-stream or loss as `ERROR`, and handles notification lengths before reading the fields. `MSG_EOR` is the kernel's end-of-record flag. A partial record does not go into the E2 decoder. A full payload gets its own allocated copy. `e2ap_send_bytes_agent()` around 106 constructs an I/O vector for the message body and an aligned control header for SCTP stream information. It calls `sendmsg()` with `MSG_DONTWAIT | MSG_NOSIGNAL`. The flags prevent waiting for the send and suppress a fatal broken-pipe signal. An unavailable send is logged. `src/agent/asio_agent.c:146`, `event_asio_agent()`, handles interrupted polling and leaves socket error handling to the receive code. **epoll** is Linux's event mechanism for sockets and timers. `src/agent/e2_agent.c:287`, `next_async_event_agent()`, maps ERROR to loss handling and NONE to an opportunity to check for stop. `src/agent/not_handler_agent.c:9` clears stream metadata and avoids two live setup timers. `src/lib/ep/sctp_msg.h:38` introduces the two tags and `sctp_msg.c:29` accepts their empty payloads in `free_sctp_msg()`.
   * **`gnb-e2-agent-robust.patch`.** `src/agent/e2_agent.h:83` adds the in-flight flag and retry counters. `src/agent/e2_agent.c:238` makes `pend_event()` return false for a missing event. `send_setup_request_agent()` generates, encodes and frees the message and records whether the send queued it. `setup_timer_tick_agent()` checks the kernel's actual association state. With a 3 s tick it waits ten ticks for an unanswered established setup. A busy association normally waits, with a 100-tick fallback. `next_async_event_agent()` near 309 removes an unowned descriptor, `e2_event_loop_agent()` near 399 calls the retry routine, and `e2_start_agent()` near 484 registers the pending timer before sending. `e2_async_event_agent()` near 560 ignores an indication whose subscription vanished. `src/agent/endpoint_agent.c` near 117 and 147 logs association state, returns send-queue success and adds the state query using peer-address information and SCTP status. The header adds the Boolean declaration and query prototype.
   * **Agent message handlers.** `src/agent/msg_handler_agent.c` near 50 and 97 adds a no-message result, service-model lookup and indication cleanup. Give aperiodic reports, which trigger by event, distinct map keys. Retiring one must not remove another's registration. Near 123–208, ignore unsupported message types and actions, and replace a matching old subscription. Near 276, require a supported function and a usable acknowledgement request before invoking control. Around 311–341, check the pending-map entry before extracting the timer and ignore a duplicate or late Setup response. Clear retry state on accepted Setup. Around 412–425, bounds-check failure causes and replace fatal paths for unimplemented error, reset, service-update, service-query, node-configuration and connection-update messages with an ignored event. The header declares cleanup. `src/agent/not_handler_agent.c` around 14 adds that cleanup after loss and resets the counters before arranging a single fresh setup. These changes let normal cell service survive specified failures. They do not add the unsupported procedures.

2. Stage the patches and keep the exact diff for review. An ordinary forward check is required unless that patch's reverse check confirms the corresponding stage. Run this on the Chapter 4 reviewed source. If either patch already exists in a more substantially modified source, compare against a fresh restore before using a failed hunk as evidence.

   ```bash
   # on the RAN host
   (
     set -e
     cd "$OAI_DIR/openair2/E2AP/flexric"
     for patch_file in gnb-e2-no-ric.patch gnb-e2-agent-robust.patch; do
       if git apply --check "$KIT/ran/oai/patches/$patch_file"; then
         git apply "$KIT/ran/oai/patches/$patch_file"
         printf 'applied %s\n' "$patch_file"
       elif git apply --reverse --check "$KIT/ran/oai/patches/$patch_file"; then
         printf 'already present %s\n' "$patch_file"
       else
         exit 1
       fi
     done
     git diff --stat -- src/agent src/lib/ep
   )
   ```

   You should see two applied/present decisions and the changed paths above. If the tree has both patches already, overlapping later hunks may prevent an independent reverse check of the first patch. In that case use the portable manifest or reconstruct and compare the full ordered result. Do not force a forward apply.

3. Build the embedded agent in a separate build directory. Match the controller’s protocol and service-model versions. Keep the Chapter 4 build available for its E2-disabled test path.

   ```bash
   # on the RAN host; simulator build
   cmake -S "$OAI_DIR" -B "$HOME/ch10-oai-e2-build" -GNinja \
     -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=gcc-13 -DCMAKE_CXX_COMPILER=g++-13 \
     -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DE2_AGENT=ON \
     -DE2AP_VERSION=E2AP_V2 -DKPM_VERSION=KPM_V2_03 &&
   cmake --build "$HOME/ch10-oai-e2-build" --parallel "$BUILD_JOBS" \
     --target nr-softmodem nr-uesoftmodem rfsimulator ldpc ldpc_orig dfts coding params_libconfig params_yaml
   ```

   You should see a successful configure and link. On a build with Chapter 4's dependencies staged, `params_libconfig` provides the configuration reader and `rfsimulator` provides the sample transport. The local plug-in directory from §10.3 provides the eight service models. This target list builds no SDR driver, so this binary runs only with the RF simulator. For an over-the-air E2 gNB, add the radio's device library to `--target` (`oai_bladerfdevif` for a bladeRF, `oai_usrpdevif` for a USRP) and keep `--loader.shlibpath` pointing at this build directory.

**Check.**

```bash
# on the RAN host
rg '^(E2_AGENT|E2AP_VERSION|KPM_VERSION):' "$HOME/ch10-oai-e2-build/CMakeCache.txt"
strings "$HOME/ch10-oai-e2-build/nr-softmodem" | rg 'near_ric_ip_addr|without a pending E2 SETUP-REQUEST'
test -f "$HOME/ch10-oai-e2-build/librfsimulator.so"
```

You should see:

```text
E2_AGENT:BOOL=ON
E2AP_VERSION:STRING=E2AP_V2
KPM_VERSION:STRING=KPM_V2_03
near_ric_ip_addr
```

The long duplicate-or-late response format string contains the second expression. Its presence checks that the rebuilt executable contains that handler. The service test and planned outage gate in §10.11 are the final checks.

> **Not verified in our lab:** Build the native agent with the pinned OAI toolchain and retain the build and planned outage results.

**If it goes wrong.** For a missing `e2_agent` configuration, read `openair2/E2AP/e2_agent_arg.c`, `RCconfig_NR_E2agent()` near lines 26–49. Both `near_ric_ip_addr` and `sm_dir` must be explicitly present. `executables/nr-softmodem.c` near 463 checks those fields in the agent initialisation path. A RIC process is optional for the patched agent's ability to run. Its configuration and local plug-ins must still be valid. The operating system must provide SCTP. A RIC restart alone will never load patched gNB code.

> **With an AI agent.** Give it the before/after paths, patch pair, inventory and exact build gate.
>
> ```text
> Check both agent patches in order in a separate runtime build. Explain
> which timer and association branches changed, then show CMake values
> and the exact strings and library gate output. Start no cell.
> ```
>
> Review the diff and choose the active runtime yourself. Run the outage test with the owner of that lab window.

## 10.5 Deploy the monitor-only RIC in Kubernetes

**What we are doing.** Put the RIC and its monitors on the book's core server. **Kubernetes** schedules and supervises containers, which are isolated application processes with packaged dependencies. A **namespace** groups cluster objects. A **Job** runs work to completion. A **pod** groups containers that share a network address and can mount the same files. A **Deployment** maintains a desired pod count. A **sidecar** is a companion container in that pod. A **Service** gives the pods a stable access point. **MetalLB** assigns the external address for a LoadBalancer Service on the lab network.

**Why.** Several gNBs can send reports to one receiver, while RAN hosts keep their CPU time for the modem. The RIC pod has monitors and no policy app in this deployment. E42 stays on the pod's local network. The deployed implementation treats the controller as replaceable. Each cell is expected to reconnect after a RIC loss, using the patched agent. That expectation still needs §10.11's gate.

**Before you start.** The Chapter 2 cluster has its approved MetalLB pool and a working `kubectl`, the Kubernetes command-line client. Its **context** selects a cluster and credentials. Check it locally before any write. The build Job asks for 4 CPUs and 6 GiB of memory, with limits of 8 CPUs and 10 GiB. It needs the builder image, compiler packages and FlexRIC source cache or access to fetch them. For an offline deployment stage an already built matching directory on the selected node. A 7.2x O-DU may use dedicated fronthaul NICs and cores. Its E2 LAN address and route still need this separate check. See §6.16.

![Figure 10-3: Cluster RIC and telemetry flow](images/diagrams/ch10-cluster-ric.svg)

*Figure 10-3: The book lab exposes SCTP 36421 through MetalLB. The two xApps share loopback and write data inside the pod. Prometheus pulls metrics from port 9590, and Grafana reads Prometheus.*

**Steps.**

1. Render before applying. `cloud/ric/deploy.sh` has modes for build and deploy, `--no-build`, `--sites`, `--verify` and `--render DIR`. The default also runs offline unit tests. The core of the renderer runs `placement.py`, substitutes the RIC build ID and the hash of the scripts/exporter, and emits a JSON list of **ConfigMaps**, Kubernetes objects for non-secret configuration. In `configmaps()`, it creates `ric-scripts`, `ric-exporter` and calls `sitemap.manifest(...)` for `ric-sites`. **JSON (JavaScript Object Notation)** and **YAML** both represent structured configuration. The kit's unadapted default assumes a node named `control-plane` and a different MetalLB pool. The book adapter changes the node selector and the one E2 address annotation. It regenerates the site data from the book identities, so the names follow this lab. A **node selector** is a scheduling rule based on node labels.

   ```bash
   # on the core server
   kubectl config current-context
   kubectl get node "$CORE_NODE_NAME"
   umask 077
   mkdir "$HOME/ch10-ric-render" &&
     bash "$KIT/book/tools/ch10-stage-ric.sh" --render "$HOME/ch10-ric-render" &&
     python3 "$KIT/book/tools/ch10-config.py" cluster "$HOME/ch10-ric-render"
   ```

   You should see `rendered build` with the content ID and then, with the book defaults:

   ```text
   PASS: RIC manifest staged for core1, 10.10.0.247:36421/SCTP
   ```

   Review the generated `lab-ric.yaml`. The only Deployment placement change is `kubernetes.io/hostname: control-plane` to the value of `$CORE_NODE_NAME`. The Service's `metallb.universe.tf/loadBalancerIPs` becomes `$RIC_E2_IP`. The original protocol `SCTP`, port `36421`, destination port `36421` and `externalTrafficPolicy: Cluster` stay in the YAML. The latter allows Service traffic to be sent on to the serving pod when it arrives at a node. `sitemap.py:sites_map()` converts each kit `gnb_id` with `int(str(gid), 0)` before turning it back into a decimal string. For example, `0xe00` becomes `3584`. The generated `sites.json` is the data field under `ric-sites`. It gives `$GNB_NAME` to the physical node and that name with a `-rfsim` suffix to the test node. Unknown IDs display as `gnb-0x…`. A site-set update requires updating the book inputs in their eventual inventory or generating a matching local registry. The kit's `--sites` overwrites that ConfigMap from its own registry, so use it only when that registry is yours.

2. Stage the same build on the selected node. `ran/ric/cluster/build-in-cluster.sh` sends a tar of the patches and build scripts into the Job, touches `/work/ready` and checks `/work/result` and `BUILD_INFO`. In `build-in-container.sh`, the ordered commands are `patch -p0 examples/xApp/c/monitor/xapp_kpm_moni.c`, then `patch -p1` for `flexric-netlabs-ric.patch` and `flexric-ric-e2-node-replace.patch`. The build uses GCC 13, both protocol flags and SQLite. It bundles binary dependencies and sets search paths relative to the executable. The digest in `ric-id.sh` hashes the three patches and the build script. `BUILD_INFO` is written last underneath `/var/lib/netlabs5g-ric/` and records hashes for the programs, service-model libraries and data file. That directory lives on the node and is mounted read-only in the pod using a **hostPath**, a link to a host filesystem directory. A valid recorded build is reused. The Chapter 10 wrapper copies the kit scripts into a temporary overlay. In its copy of the builder, the configure line changes from `-DXAPP_DB=SQLITE3_XAPP` to `-DXAPP_DB=SQLITE3_XAPP -DUNIT_TEST=FALSE`. This bypasses the broken test target from §10.3. Render and build both use the overlaid recipe, so the hash covers the actual configure change. The wrapper also changes the submitted Job's node selector to match the Deployment. The checkout and stored build directories remain separate.

   ```bash
   # on the core server, after checking the current context
   bash "$KIT/book/tools/ch10-stage-ric.sh"
   ```

   You should see the selected node, `ric_id=` with the same ID as the render, and `E2AP_VERSION=E2AP_V2 KPM_VERSION=KPM_V2_03 XAPP_DB=SQLITE3_XAPP` within the build metadata. A build-cache hit still has a matching `BUILD_INFO`. A Job waiting for resources, missing packages or unable to fetch source has not produced a usable directory.

   > **Not verified in our lab:** Run the adapted Job on a clean Chapter 2 cluster and retain the build and rollout output.

3. Apply and wait. Read-only preview with `--dry-run=server` asks the server to validate the requested objects. The first apply creates the namespace for validating namespaced objects. The mounted ConfigMaps supply shell entry points, the FlexRIC configuration, the exporter and the site map. A **NetworkPolicy** limits inbound traffic to E2 SCTP and access to exporter TCP 9590 from the monitoring namespace. A single replica and a `Recreate` strategy avoid two controller instances during rollout. Expect a monitoring gap when it restarts.

   ```bash
   # on the core server
   (
     set -e
     cd "$HOME/ch10-ric-render"
     kubectl create namespace ric --dry-run=client -o yaml | kubectl apply -f -
     kubectl apply --dry-run=server -f lab-configmaps.json -f lab-ric.yaml
     kubectl apply -f lab-configmaps.json -f lab-ric.yaml
     kubectl -n ric rollout status deployment/nearrt-ric --timeout=300s
   )
   ```

   You should see the namespace rows, ConfigMap rows, Deployment, services and policy accepted, then:

   ```text
   deployment "nearrt-ric" successfully rolled out
   ```

   `ric.yaml` defines four containers. `ric` runs `ric-run.sh`. It removes the previous `/run/ric/ric.log`, writes a new generation stamp to `/run/ric/ric.start`, and runs `stdbuf -oL -eL "$B/bin/nearRT-RIC" -c /etc/flexric/flexric.conf -p "$B/lib/flexric/" -a 0.0.0.0` into `tee`. **Buffering** batches writes. Line buffering makes progress visible promptly. `0.0.0.0` binds the pod's IPv4 interfaces. The wrapper exits with the RIC process status using `PIPESTATUS[0]`. The RIC readiness probe searches the current log for `PORT = 36421`. A **readiness probe** determines whether the pod can serve traffic. It confirms the bind log, before any UE activity.

   `xapp-kpm` and `xapp-ran` use `xapp-loop.sh`. The gate is `[ "$(nodes | wc -l)" -ge 2 ]`: a generation line plus at least one registered node. The loop saves that list, waits five seconds and compares it again. It starts the matching monitor on `-a 127.0.0.1`, waits in two-second poll intervals and restarts the app when the node list or RIC generation changes. Since the xApp discovers nodes at startup, a changed list means a new set of subscriptions is needed. `XAPP_DURATION=-1` runs until stopped. Default rotation is six hours with two recent databases kept. Short failing runs increase the retry delay up to 120 seconds. The app first gets an interrupt, then a forced termination if it remains alive after the wait. These are operational safeguards for monitoring stability.

   The exporter in `ric_exporter.py` follows Setup/disconnect events, examines the kernel's SCTP associations, opens the current xApp SQLite files and writes `/run/ric/nodes`. `LogFollower` recognises log replacement, and `connected_nodes()` reconciles the number of established associations with listed nodes and recent activity. `Db` tails rows and changes files as the monitors rotate. `render()` publishes metrics from these separate sources. A new log generation does not inherit a previous list. The pod share `/data` is temporary storage via `emptyDir`, a volume whose lifetime is the pod. It is not an evidence archive.

**Check.**

```bash
# on the core server
kubectl -n ric rollout status deployment/nearrt-ric --timeout=300s
kubectl -n ric get svc nearrt-ric-e2 \
  -o jsonpath='E2 service: {.status.loadBalancer.ingress[0].ip}:{.spec.ports[0].port}/{.spec.ports[0].protocol}{"\n"}'
kubectl -n ric get svc nearrt-ric-e2 -o jsonpath='{.status.loadBalancer.ingress[0].ip}{"\n"}'
kubectl -n ric get pods -l app=nearrt-ric -o wide
```

You should see with the book defaults:

```text
E2 service: 10.10.0.247:36421/SCTP
10.10.0.247
```

Require one running pod with all four containers ready on `$CORE_NODE_NAME`. An E2 node count of zero is expected before a gNB connects. This port and pod check is the same for simulated, conducted and OTA nodes. Registration and measures follow in the next section.

**If it goes wrong.** A missing LoadBalancer address points to MetalLB and its pool. A healthy RIC log with an unreachable external service points to the SCTP path, node firewall or Service forwarding. A TCP probe cannot prove an SCTP listener. A failed volume mount points to build identity, permissions, or the Job and Deployment landing on different nodes. Inspect the pod events, replica count and restart state in the current cluster.

> **With an AI agent.** Let it render in an empty directory and inspect the build ID, selector, E2 Service and ConfigMap. Grant read-only cluster access after you approve the context.
>
> ```text
> Show the original and adapted RIC object fields, the build ID, the endpoint
> protocol and selectors, and the expected scrape path. Do not apply manifests.
> ```
>
> Review the generated files, run the deployment yourself and check the actual endpoint. Repeat placement verification before deploying to an additional node in Chapter 11.

## 10.6 Connect the gNB and read its first KPM indications

**What we are doing.** Connect one prepared cell and then send test traffic through a subscriber's **PDU (Protocol Data Unit) session**, the connection that gives the UE access to a data network. The session's **DNN (Data Network Name)** selects that network. Keep the E2 Setup, subscription, indication and packet-test gates distinct. Test the same progression first in rfsim, then conducted, then OTA.

**Why.** A quiet cell can be connected to the RIC with no matching UEs to report. A registered subscriber can still have a failed session. A phone's data proves the UE path, while a matching KPM indication proves the requested reporting path. Require both.

**Before you start.** Start from §10.4's binaries, §10.3's service models and §10.5's running controller. Follow §4.7 for an approved live-core window. A **PLMN (Public Land Mobile Network)** is a network identity composed of a mobile country code and a mobile network code. Keep the lab PLMN, slice and DNN aligned with Chapter 3. Reserve the test subscribers. Use distinct cell IDs for simulation and the physical cell. A **UICC (Universal Integrated Circuit Card)** is the device's subscriber credential container; the software UE reads its equivalent from a private config. Keep those files private.

**Steps.**

1. Add or replace the top-level `e2_agent` block in a copy of the chosen file. The helper's `gnb` operation locates the whole group with Chapter 6's parser or appends it if missing. In a fresh file without that section the diff adds all four lines:

   ```diff
   +e2_agent = {
   +  near_ric_ip_addr = "10.10.0.247";
   +  sm_dir = "/usr/local/lib/flexric/";
   +};
   ```

   The address is the output for the default cluster route. The library path shown is the system-install case. In the commands below the helper writes the private install path instead. `near_ric_ip_addr` selects the peer; `sm_dir` points to the local model libraries, with a trailing slash. Keep only those eight libraries in the directory. A portable bundle typically uses its own `lib/flexric/`. In a private local controller run choose `--ric local`, giving loopback. Changing this block does not alter the RF tuple, TDD pattern, or PRACH. The agent connects when the executable contains it and both fields are present.

2. **Simulated.** Prepare the Chapter 6 §6.13.1 rfsim twin and use the Chapter 7 tool to check the grid, add the AWGN model and create the UE config. For the compliant n1 example, first apply the planner tuple from §5.8.6 to the Chapter 6 inputs, then generate the twin in §6.13.1. An existing twin based on the as-built grid keeps that grid. Use the actual command line and record which tuple you ran. From the prepared twin:

   ```bash
   # on the RAN host, preparation only
   python3 "$KIT/book/tools/ch07-prepare.py" "$HOME/ch10-mon-sim" \
     --mode simulated --gnb-source "$HOME/ch06-twin/gnb.conf" --noise -50 &&
   python3 "$KIT/book/tools/ch10-config.py" gnb "$HOME/ch10-mon-sim/gnb.conf" \
     "$HOME/ch10-mon-sim/e2.conf" --ric cluster --models "$HOME/ch10-flexric/install/lib/flexric"
   ```

   You should see the Chapter 7 prepared-cell line and `PASS: E2 configuration staged for 10.10.0.247:36421` with the default IP. The Chapter 7 tool puts `options = ("chanmod")` and `modelname = "AWGN"` into the list-form `rfsimulator = ({ ... });`. It adds receive channel names for gNB and UE roles. AWGN adds noise without selecting a fading model. A **fading model** changes attenuation over time. Keep the default noise fixed for the first run. Make another prepared directory for a later noise sweep (§7.10). The simulator start below uses `--rfsimulator.[0].serveraddr server` and `--gNBs.[0].min_rxtxtime 6`. The old group form could make the gNB act as a client, leaving no listener on 4043. The latter flag sets the minimum receive/transmit timing offset used in the simulated access procedure. Use the chosen reference's UE flags from this real gNB launch.

   ```bash
   # on the RAN host, foreground gNB terminal, approved simulator window
   (
     set -e
     umask 077
     set -o noclobber
     cd "$HOME/ch10-mon-sim/gnb-work"
     sudo "$HOME/ch10-oai-e2-build/nr-softmodem" --loader.shlibpath "$HOME/ch10-oai-e2-build" \
       -O ../e2.conf --rfsim '--rfsimulator.[0].serveraddr' server \
       '--gNBs.[0].min_rxtxtime' 6 > ../gnb.log 2>&1
   )
   ```

   You should see the process remain in the foreground and the simulator log waiting as a server. In the observer terminal, generate the command from the actual log and then start the UE. The wrapper runs in a writable work directory because the modem writes `nrL1_UE_stats-0.log`.

   ```bash
   # on the RAN host, separate UE terminal
   python3 "$KIT/book/tools/ch07-prepare.py" "$HOME/ch10-mon-sim" \
     --ue-from-log "$HOME/ch10-mon-sim/gnb.log" &&
   bash "$HOME/ch10-mon-sim/ue-sim3-command.sh"
   ```

   You should see the extracted flags and a foreground UE. The source log lines are in the private files. For n78 follow §7.10 with the n78 twin, TDD radio grid and its own confirmed UE flags. With the compliant n1 grid expect the recorded `--ssb 202`. With the historical as-built grid expect the Chapter 6 value `--ssb 192`. For n257 adapt the separate simulator reference from §6.15.3. For the 7.2x n77 twin use §6.16.8. The E2 args are identical. The software prerequisites and gates for those alternatives remain as in §10.2.

3. **Cabled.** Do the Chapter 7 §7.11 power gate before connecting or transmitting. Write down `receiver input (dBm) = measured TX output (dBm) − fixed attenuation (dB) − cable/coupler loss (dB)` for each direction. **dBm** is an absolute level relative to one milliwatt. **dB** expresses a ratio. For an arithmetic example only, with a calibrated +0 dBm transmitter, 60 dB fixed attenuation and 2 dB other path loss, the RX input is `0 − 60 − 2 = −62 dBm`. If the reverse transmitter is +5 dBm into 70 dB plus 3 dB loss, the input is `5 − 70 − 3 = −68 dBm`. Measure your own values and check both the receiver's working range and its damage limit, including uncertainty and worst-case transmit power. Begin at the most attenuation, reduce it in controlled increments, and record **RSRP (reference signal received power)** and **SNR (signal-to-noise ratio)** at each increment. Never join a TX directly to an RX. FDD has separate DL and UL paths. TDD may need two paths with appropriate switching or a reviewed splitter/combiner and isolation. A handset uses a shield box and coupling antennas; measure leakage and follow local rules.

   > **Not verified in our lab:** Confirm sample continuity and E2 telemetry on your first protected cabled run.

   Use the newly prepared physical configuration and the Chapter 7 launcher, with the new RIC copy as its file. Set the RAN host's `OAI_BUILD` in `~/lab.env` to the reviewed §10.4 build containing the chosen radio driver. Keep the UE host's own settings pointing to its working UE runtime. Do this generation after sourcing the RAN host's updated environment:

   ```bash
   # on the RAN host, after measuring the Chapter 7 gain budget
   (
     set -e
     umask 077
     set -o noclobber
     python3 "$KIT/book/tools/ch07-prepare.py" "$HOME/ch10-mon-cabled" \
       --mode cabled --gnb-source "$GNB_CONF"
     cd "$HOME/ch10-mon-cabled"
     python3 "$KIT/book/tools/ch10-config.py" gnb gnb.conf e2.conf --ric cluster \
       --models "$HOME/ch10-flexric/install/lib/flexric"
     sed 's@"$here/gnb.conf"@"$here/e2.conf"@' gnb-command.sh > e2-command.sh
     diff -u gnb-command.sh e2-command.sh || test "$?" -eq 1
   )
   ```

   You should see the cabled preparation PASS lines and a one-line diff. The generated command differs only in its `-O` filename. Review the full line for the §7.11 `CABLED_*` options and driver selector. Then run `bash "$HOME/ch10-mon-cabled/e2-command.sh"` in the gNB terminal. Generate and start the software UE command from that gNB log using the same two commands as step 2 with the cabled directory. Keep the Chapter 7 host transfer procedure if using a separate UE host. If the real modem is a 7.2x O-DU, use §6.16's launch with the E2-enabled image, same E2 group and a supported conducted radio setup from the unit's instructions. Verify PTP synchronisation before taking a KPI. **KPI (key performance indicator)** is a measurement used to judge operation. A conducted check normally uses a software UE so gains, repeatability and acceptance are visible. A single bench UE verifies reporting.

4. **Over the air.** Prepare an OTA gNB copy from the authorised physical file and launch it with the approved OTA gains. The following is the split-8 bladeRF example. Follow Chapter 6 for the exact alternative driver selector. Keep the E2 block the same when using the §6.16 7.2x procedure.

   ```bash
   # on the RAN host, preparation only
   umask 077
   mkdir "$HOME/ch10-mon-ota" &&
   python3 "$KIT/book/tools/ch10-config.py" gnb "$GNB_CONF" "$HOME/ch10-mon-ota/e2.conf" \
     --ric cluster --models "$HOME/ch10-flexric/install/lib/flexric"
   ```

   ```bash
   # on the RAN host, approved bladeRF OTA window, after all Chapter 6 gates
   (
     set -e
     umask 077
     set -o noclobber
     test "$SDR_TYPE" = bladerf
     cd "$HOME/ch10-mon-ota"
     sudo "$OAI_BUILD/nr-softmodem" --loader.shlibpath "$OAI_BUILD" -O e2.conf \
       '--RUs.[0].sdr_addrs' "*:serial=$SDR_SERIAL" '--RUs.[0].att_tx' "$TX_ATT" \
       '--RUs.[0].max_rxgain' "$RX_GAIN" '--L1s.[0].tx_amp_backoff_dB' "$TX_BACKOFF_DB" \
       '--gNBs.[0].min_rxtxtime' 6 > gnb.log 2>&1
   )
   ```

   You should see the E2 staging PASS and an OTA modem log with the reviewed band/grid and controller Setup. Complete the Chapter 5 survey and Chapter 6 checks before enabling RF. On phones, Chapter 8's approved test SIM and data settings select the lab network. Chapter 9's IMS calls are independent of the control and telemetry proof; **IMS (IP Multimedia Subsystem)** supplies the lab voice and messaging services. For TDD, watch time synchronisation and the selected pattern; the UE can only send during valid UL opportunities. For FDD the two directions have separate carriers. For either case, keep the same register, session and packet gates and the unchanged E2 procedure.

5. Check the subscription and load. The cluster starts the monitors once a node settles. For a private local RIC, start `nearRT-RIC` first from the §10.3 build with `-c "$HOME/ch10-flexric/install/etc/flexric/flexric.conf" -p "$HOME/ch10-flexric/install/lib/flexric/" -a 127.0.0.1` and use a gNB configured with `--ric local`. After Setup, launch a KPM app in another terminal. Retain the run's logs and keep subscriber credential files private.

   ```bash
   # on the RAN host, for a private local RIC only
   umask 077
   mkdir "$HOME/ch10-kpm" &&
   KPM_SST="$SST" KPM_SD="0x$SD" XAPP_DURATION=60 \
     "$HOME/ch10-flexric/build/examples/xApp/c/monitor/xapp_kpm_moni" \
     -c "$HOME/ch10-flexric/install/etc/flexric/flexric.conf" \
     -p "$HOME/ch10-flexric/install/lib/flexric/" -a 127.0.0.1 -d "$HOME/ch10-kpm/"
   ```

   You should see an xApp registration, a subscription and, with a matched subscriber, further measurements. The traffic generator is the same in all modes. Simulated and conducted software UEs can send controlled traffic using their tunnel interface. An OTA phone uses a reviewed app or client pointed at the same lab receiver. In the software mode start with a bound ping as in Chapter 7. It selects the session's Linux **TUN interface**, a virtual network interface that passes IP packets to the modem.

   ```bash
   # on the software UE host, after the session gate
   ip -4 -brief address show dev oaitun_ue1
   ping -I oaitun_ue1 -c 5 "$INTERNET_GW"
   ```

   You should see the assigned address in the internet UE pool and five replies. An OTA device's equivalent is the Chapter 8 verified mobile data test. Sustained UL traffic makes the KPM change visible over several measurement intervals.

**Check.**

```bash
# on the core server, when using the cluster RIC
kubectl -n ric logs deployment/nearrt-ric -c ric --tail=100 | rg 'E2 SETUP-REQUEST|SETUP-RESPONSE|Registered E2 nodes'
kubectl -n ric logs deployment/nearrt-ric -c xapp-kpm --tail=200 | \
  rg 'Connected E2 nodes|KPM subscription filtering|Successfully subscribed|DRB.UEThpUl|RRU.PrbTotUl'
```

You should see the correct node ID once in the current registry and these recorded xApp lines for the default slice. Data values vary with load.

```text
Connected E2 nodes = 1
[xApp]: KPM subscription filtering on S-NSSAI (1, 0x000001)
[xApp]: Successfully subscribed to RAN_FUNC_ID 2
```

The archived monitor then recorded these two lines together for one report interval. Use them as a format example:

```text
DRB.UEThpUl = 7227.03 [kbps]
RRU.PrbTotUl = 85 [%]
```

Require repeated lines with traffic. A sample's numbers depend on load and radio conditions. Check the SCTP socket with `ss -na --sctp`, compare the gNB and RIC logs, and verify the UE tunnel. A **packet capture** is a saved trace of protocol packets. On the lab-only path capture with a filter on SCTP port 36421; fault X8 explains why its payload protocol identifier is zero. If decoding with **TShark**, the terminal packet decoder, use `-d 'sctp.port==36421,e2ap'`. That tells it to decode the E2AP payload. Keep captures private. For physical tests require the same Setup/subscription/indication results and the packet gate. A successful simulation or conducted run does not substitute for the phone's session check.

**If it goes wrong.** No `E2 SETUP-REQUEST` at the RIC means inspect the port, peer IP and `sm_dir` first. A working E2 Setup with zero UE reports means check N2, the actual PDU session, its slice and the four-byte filter. A stock xApp can exit when no E2 node exists, and the cluster wrapper delays until a node settles. A TDD/FR2 SSB or random-access failure must be fixed before judging KPM. The same applies to silent fronthaul or PTP loss in §6.16. A previously attached UE may have left the cell. Check the current node generation rather than grepping old reports as evidence of recovery.

> **With an AI agent.** Supply the lab variable names, reviewed gNB copy and sanitised E2 and UE log excerpts. Allow edits to a new config copy.
>
> ```text
> Show the e2_agent diff and identify the latest Setup, subscription and
> indication in separate logs. Compare the filter to the session's SD.
> List which evidence remains missing. Do not start a modem or switch RF modes.
> ```
>
> The human checks the operating mode, UE traffic and actual received indications.

## 10.7 Follow the measurements through Prometheus and Grafana

**What we are doing.** Verify the exporter, then plot a KPM series during traffic. **Prometheus** periodically fetches metrics and stores numeric **time series**, a sequence of values with timestamps. A **scrape** is one such fetch. **PromQL** is its query language. A **label** identifies a series dimension, such as `site` or `dir`. **Grafana** presents queries and visualisations in a **dashboard**, a related set of panels.

**Why.** A panel can show zeros because the cell is idle, because the slice has no UEs, or because its source vanished. Read each layer independently. The lab dashboards also distinguish OAI scheduler data from statistics computed by the KPM xApp. Those layers count different things. Its radio panels also show **CQI (channel quality indicator)**, a UE report about downlink reception, **MCS (modulation and coding scheme)**, the chosen bit mapping and error-protection setting, and **BLER (block error rate)**, the fraction of radio blocks failing the relevant decode.

**Before you start.** Use the Chapter 12 monitoring stack or a reviewed deployment of the kit's `cloud/monitoring/deploy.sh`. It generates dashboard ConfigMaps, applies monitoring manifests, waits for Prometheus's mounted configuration, and requests reload. It generates scoped login secrets at deployment. Use your own provisioned Grafana administrator credentials and rotate the password in Grafana's account settings. A **Secret** is the Kubernetes object that supplies credentials to the pod. Keep the credential record private. If adapting to the book's single-node LAN, review the monitoring deployment with Chapter 12 and use the endpoint checks below. The RIC path requires the `monitoring` namespace and the `ric` scrape job. With an O-RU, keep the §6.16 fronthaul health readings alongside these E2 metrics.

**Steps.**

1. Open the endpoints from the workstation. On the isolated LAN, Grafana is `http://$GRAFANA_IP:3000` and Prometheus is `http://$PROMETHEUS_IP:9090`, using the values you sourced. `http` is the browser communication protocol. Confirm the services and use local forwarding if cluster-only:

   ```bash
   # on the core server
   kubectl -n monitoring get svc grafana prometheus -o wide
   ```

   You should see Grafana on port 3000 and Prometheus on 9090. With the complete book LAN mapping the external-IP columns agree with the two variables. The kit's base Prometheus service is a ClusterIP service, reachable inside the cluster. Chapter 12 can expose it on the lab address. For a local route without opening it to the LAN, use separate workstation terminals with the approved cluster context:

   ```bash
   # on your workstation, one terminal for Grafana
   kubectl -n monitoring port-forward svc/grafana 3000:3000
   ```

   ```bash
   # on your workstation, another terminal for Prometheus
   kubectl -n monitoring port-forward svc/prometheus 9090:9090
   ```

   You should see `Forwarding from 127.0.0.1:3000` or `Forwarding from 127.0.0.1:9090` in the corresponding terminal. Open those loopback URLs in the browser. Keep the forwards running. A **port forward** maps a local socket to a service port. Stop it with Ctrl-C when finished.

   Sign in to Grafana with the administrator account you provisioned. Open **Dashboards**, go to the **netLabs!UG-5G** folder and select **RAN (E2)**.

2. Verify `job=ric` in Prometheus under **Status → Targets**. In the source `cloud/monitoring/manifests/10-prometheus.yaml`, `job_name: ric` discovers Kubernetes endpoints in namespace `ric` and keeps only the `nearrt-ric-metrics` Service. The target is the exporter on port 9590. No service on port 36422 is involved. Query `up{job="ric"}`; a value of 1 proves a successful scrape. Then use `netlabs5g_e2_node_connected{job="ric"}`; that value concerns the gNB's association rather than the HTTP fetch. `netlabs5g_ric_xapp_db_up{job="ric"}` shows which databases the exporter is reading. A database may be absent before a matching xApp starts. Use `time() - netlabs5g_e2_last_indication_timestamp_seconds{job="ric"}` to check age in seconds. A missing series and a zero-valued series have different meanings.

3. With the §10.6 gate passed, send the same test traffic on (1) the rfsim software UE, (2) the conducted software UE with its own gains, and (3) the authorised phone. Run each recording in a separate time window. Keep the gNB pointed at the cluster RIC for this plot. TDD results reflect the selected UL/DL pattern. Use §10.2's resource accounting. For a short monitored load pulse, use the receiver on the lab data-network side of the UPF and its permitted reachable address. The book uses the core host's LAN address.

   ```bash
   # on the core server, for the monitored cell's load pulse
   timeout --signal=INT 90 iperf -s -u -B "$CORE_NODE_IP" -p 5201 -i 1 -e
   ```

   ```bash
   # on the simulated or conducted software UE host, with its default session established
   iperf -c "$CORE_NODE_IP" -u -p 5201 \
     -B "$(ip -4 -o addr show dev oaitun_ue1 | awk '{split($4,a,"/"); print a[1]}')" \
     -l 1200 -b 2M -t 30 -i 1 -e
   ```

   For OTA, use the approved phone UDP client on cellular data with the same address, port and offered load. You should see UDP interval rows with received datagrams during the 30-second send. Keep one interval of quiet before and after it. If your scrape interval is too long to resolve the pulse, use a proportionately longer pulse and receiver window. In Prometheus at the address from step 1, enter this expression on the query page, click **Execute** and select **Graph**:

   ```text
   netlabs5g_ran_cell_slice_throughput_bps{job="ric",dir="ul"} / 1e6
   ```

   You should see one line per reporting site, in Mbit/s, over the observed window. It is a conversion of the monitored slice's stored KPM rate. Use `netlabs5g_ran_cell_prb_ratio{job="ric",dir="ul"}` for its PRB use, and `netlabs5g_ran_cell_throughput_bps{job="ric",dir="ul"}` for the MAC-derived cell-wide rate. Do not compare a slice rate to the all-cell rate as if they were identically defined measurements.

   In **Graph**, set the range to include quiet time before and after the pulse. In the legend, pick the series whose `site` label matches the test site. In the rfsim window, expect that series to rise above its quiet baseline during the controlled uplink load and fall after the sender stops. Use the receiver's interval timestamps to allow for the scrape delay.

   On the Grafana RAN (E2) dashboard, check connected E2 nodes, xApp databases and cell measurements for your test site. An idle cell can report zero attached UEs.

   The **RAN control (E2)** dashboard also has panels for requested and delivered PRBs and xApp control timing. They stay empty unless a control xApp and its exporter are running.

**Check.** Open the Grafana RAN panels for the same site and interval. Confirm scrape success, a live association, a fresh indication, and the test's actual traffic result. Verify at least one rate sample rises over baseline during controlled UL and falls when it ends. RIC and Prometheus scrape clocks have independent sampling. In `cloud/ric/ric_exporter.py:render()`, the KPM rate is the sum of per-UE `DRB.UEThpUl` values converted from kilobits per second to bits per second. The PRB ratio sums whole percentages, divides by 100 and caps at 1. OAI's `ran_func_kpm_subs.c:fill_RRU_PrbTotUl()` divides the UE's new-block counter change by the node's UL aggregate change. The denominator is the implementation's scheduled-opportunity count in PRB units. `nr_ulsch_preprocessor()` increments it by carrier bandwidth in PRBs after finding a usable UL time-domain allocation. A mixed slot can increment by that same width while offering fewer data symbols. Thus the reported percentage is neither per-symbol airtime nor a raw per-grant quota. The DL function uses the DL counters. Report both directions and preserve the TDD pattern before comparing runs.

**If it goes wrong.** First check the three clocks: radio frame progress, the one-second KPM period, and the Prometheus scrape time. In exporter code, stale reports age out. Connected nodes without a recent active report can show zero UE count and rates, and disconnected nodes can lose their RAN series entirely. `DRB.PdcpSduVolumeUL/DL` uses integer megabits. A non-zero small transfer can round to zero. Fault X9 and the OAI source explain the unit. Estimate interval volume from rate and duration when appropriate, and use received packets for a direct packet proof. A very large printed KPM “latency” in the historical log reflects a zero collection start value (fault X10). It is not usable as a control-delay estimate. Fix transport, filter or timing at the failed boundary. A 7.2x sync or user-plane fault may produce an entirely healthy E2 connection alongside missing radio data.

> **With an AI agent.** Give it timestamps, the metric names, the matching KPM lines and the exporter source. Let it query only the approved lab read endpoint.
>
> ```text
> Show the scrape, E2 association, indication age and uplink KPM series for
> the same interval. Identify what their labels and denominators measure and
> check the unit conversion. Use only the sanitised evidence I provide.
> ```
>
> Confirm the time range and site labels against the UI and the actual receiver yourself.

> **Public edition.** Sections 10.8 to 10.10, a controlled uplink-scheduling experiment, are not part of this edition. Continue with §10.11.

## 10.11 Verify that the cell survives losing the RIC

**What we are doing.** Check a planned, ordinary loss of the private RIC while test traffic continues. Then check that a restored controller gets one current registration and fresh indications. A **segmentation fault** is a process failure caused by invalid memory access. A **race** is a failure that depends on which of two concurrent events happens first.

**Why.** Two failures have related timing but different owners. The embedded-agent assertion in §10.4 killed the modem. The RIC-side fault in `docs/00-current-state.md` was exit 139 when a flapping radio node dropped E2 during xApp subscriptions. The RIC recovered in the recorded deployment with a stable cell and both monitors subscribed. The root race remained open in that record. The replacement patch protects request and node cleanup; its latest late-reply changes are documented with offline and staged checks in `docs/14-near-rt-ric.md` and `ran/ric/robustness/README.md`. A normal outage check cannot prove all concurrent paths.

**Before you start.** Use the hardened binary and private controller from §10.6. Keep a stable session, measured traffic and a foreground RIC terminal. Start in simulation. Run it with no control state to preserve. Agree a monitoring outage window before acting on any cluster controller. An O-RU path must first pass §6.16's PTP and fronthaul gates.

**Steps.**

1. Collect a short before interval with the RIC and gNB running. Confirm one node and fresh KPM.
2. **Simulated.** With the software UE's approved traffic running, stop the *private* RIC with Ctrl-C in its own terminal. Observe the gNB and UE session independently while there is no controller. Restart the private controller from its original command with a new log, and check one Setup and a fresh subscription. For a cold-start check, make a fresh simulated session, start the gNB with the configured RIC absent, then establish its UE packet gate before starting the RIC. A loss without an explicit send error is possible. Use socket and service evidence to establish which endpoints were running.
3. **Cabled.** Repeat the same plan only on the protected bench while the human maintains the approved gains and link. Do not disconnect a cable as the way to stop the RIC. If the user-plane session drops, check PHY errors, radio driver stability and gNB process status before attributing the failure to E2.
4. **Over the air.** Keep the known test phone on the authorised cell, during an approved maintenance window. Use the same controlled RIC stop and restore. A stable N2/PDU session and continued packet arrivals matter more than a cached phone network icon. For an O-RU keep the §6.16 timing checks active and keep that plane stable. For TDD, compare like intervals using the same UL/DL pattern. Expected traffic can be burstier than FDD even when the outage does not affect the scheduler.
5. If an approved cluster controller is repeatedly failing, collect logs of its current and previous containers and inspect the gNB's uptime and driver log. Use the previous container log if Kubernetes has restarted it:

   ```bash
   # on the core server, selected lab cluster
   kubectl -n ric get pods -l app=nearrt-ric
   kubectl -n ric logs deployment/nearrt-ric -c ric --tail=100
   kubectl -n ric logs deployment/nearrt-ric -c ric --previous --tail=100
   ```

   You should see the pod status and current log. The previous log is available only if the container restarted in that pod. Preserve the private symptom before changing deployment. The wrapper reports the process exit code from `PIPESTATUS[0]`; an exit status of 139 commonly corresponds to signal 11. Keep the RIC parked if the failure is recurring and the operator approves the telemetry gap. `kubectl -n ric scale deploy/nearrt-ric --replicas=0` parks it. `--replicas=1` restores it once the node and software are ready. Use the §10.5 readiness check and §10.6 association and report gates on return.

**Check.** Record gNB and UE continuity through the window, then continuity of node identity when E2 returns. For a one-cell private setup expect `Connected E2 nodes = 1` after the new monitor starts. Require loaded reports after the new subscription. Do not expect KPM during the outage. If the gNB restarted, any apparently continuous E2 chart fails the continuity gate. Device retries without a new RRC/session establishment can preserve a connection. Use the before/during/after packet record to judge the observed interruption.

**If it goes wrong.** Treat a repeatedly resetting radio or transport path as a separate availability fault. Restore a stable gNB first. Let the node list settle so that `xapp-loop.sh` starts a fresh subscription set. Use the back-off and database rotation already in the wrapper. Confirm the gNB contains both agent patches and the RIC contains the intended node-replacement revision. Do not repeatedly roll a live controller to try to collect proof. The kit's `ran/ric/robustness/` harness and test records distinguish socket-free request-map regression checks from runtime SCTP checks on isolated systems. The offline regression `tests/test_delete_race.c` linked against the rebuilt Release RIC and returned `PASS: delete confirmation claimed exactly once`. The harness also has a **User-Mode Linux** route, a Linux kernel that runs as a process, for a test host without SCTP support. Keep that transport test separate from production.

> **Not verified in our lab:** Reproduce a late subscription response during deletion and verify that it cannot revive the deleted subscription. An ordinary restart leaves this case untested.

> **With an AI agent.** Give it sanitised before, during and after logs and permission to correlate them. The operator owns the maintenance window and controller lifecycle.
>
> ```text
> Locate any gNB exit or new UE session, the RIC exit status, and the first
> fresh Setup, subscription and indication after return. Separate an agent
> abort from a controller restart. Show the relevant lines in time order.
> ```
>
> Verify the traffic continues while the RIC is down. Do not accept a chart with interpolated gaps as continuity evidence.

## 10.12 Chapter gates, terms and hand-off

- The version pins, GCC 13 and eight matching model libraries passed the build gate.
- The test node registered once, subscribed on the intended S-NSSAI and sent fresh KPM while the intended UE passed packets.
- The cluster Service used `$RIC_E2_IP` and SCTP 36421. Prometheus scraped `job="ric"` and Grafana showed the same test window.
- The chosen band, duplex, numerology and slot/opportunity denominator are recorded alongside the measurements. The 7.2x alternative has its separate timing gate.
- A planned controller outage left the test cell usable and the stock monitoring path recovered. The documented race still needs its dedicated verification.

### 10.12.1 Terms introduced in this chapter

- **A1, O1 and E2** — interfaces for non-RT guidance, management, and near-RT RIC interaction with RAN software, respectively.
- **ACK, acknowledgement** — a reply confirming a protocol outcome. A control reply alone does not measure policy delivery.
- **ABI** — binary-level layout and calling contract between compiled components.
- **AMF, SMF, UPF, NSSF and NRF** — core functions for mobility, sessions, packet forwarding, slice selection and service discovery.
- **ARFCN, raster and Point A** — frequency number, allowed frequency grid, and carrier resource-grid reference.
- **Assertion** — a program check that can terminate execution on failure.
- **Association, SCTP and TCP** — a transport connection, the E2 message transport and the simulator's reliable byte-stream transport.
- **AWGN and fading** — an additive noise model and time-varying attenuation.
- **Baseline** — the unchanged comparison condition.
- **Bearer and QoS** — the logical radio path for data and the treatment required by that data.
- **BWP and PRB** — a bandwidth part of the carrier and a block of 12 subcarriers.
- **C-plane, U-plane, S-plane and M-plane** — WG4 fronthaul control, sample transport, synchronisation and management planes.
- **Callback** — a function invoked by the program when an event arrives.
- **Category A** — 7.2x radio split category with downlink precoding at the DU.
- **CCE, DCI and grant** — a control-channel resource, scheduling information and an assignment to transmit.
- **CMake, GCC, Make, Ninja and SWIG** — build configuration, compiler collection, build executors and bindings generator.
- **Coax, attenuator, gain, dB and dBm** — shielded cable, power reduction device, amplification setting, ratio unit and absolute power unit relative to 1 mW.
- **ConfigMap, Secret, and resourceVersion** — Kubernetes configuration object, credential object and object revision token.
- **Container, pod, sidecar, namespace, Job and Deployment** — isolated process environment, common scheduling unit, companion container, object scope, completion task and pod controller.
- **CRC and HARQ** — error check, and retransmission with decoder combining.
- **CSV, JSON and YAML** — delimited rows and two structured configuration formats.
- **CU, DU, O-DU and O-RU** — central and distributed radio processing functions, with O-RAN DU and radio implementations.
- **Cyclic prefix and guard symbol** — repeated waveform segment and a time interval left unused for direction switching.
- **E2AP, E2SM and E2 node** — E2 message protocol, model-specific payload definition and RAN function provider.
- **E2SM-KPM and E2SM-RC** — performance measurement and RAN control service models.
- **E42 and FlexRIC** — the controller's xApp connection and the software platform providing controller, agent and apps.
- **emptyDir, hostPath and readiness probe** — pod-lifetime file storage, mounted host directory and a service-readiness test.
- **epoll, mutex and race** — event polling mechanism, lock for shared state, and timing-dependent concurrency failure.
- **FDD, TDD, SDL and SUL** — separated carrier directions, timed carrier directions, supplementary downlink and supplementary uplink.
- **Frame, slot, symbol, SCS and numerology** — 10 ms radio unit, scheduling interval, waveform interval, subcarrier spacing and its timing index.
- **Fronthaul and Split 8 / 7.2x** — DU-to-radio connection and choices for dividing radio functions between systems.
- **Git, detached HEAD, patch and submodule** — version-control system, pinned checkout state, text changes and nested repository.
- **Goodput and offered load** — payload delivered and rate the source attempts to send.
- **Grafana, Prometheus, PromQL, scrape and time series** — dashboard tool, metrics collector, query language, fetch and timestamped values.
- **gNB, UE, RAN, OAI and Open RAN** — base station, subscriber device, radio network, modem implementation and open-interface approach.
- **HTTP and port forward** — browser communication protocol and forwarding from a local port to a service.
- **IMS, IMSI and UICC** — multimedia service subsystem, subscriber identity and subscriber credential container.
- **iPerf 2 and UDP** — traffic test program and datagram transport used for the offered load.
- **IQ and RF** — paired digital sample components and radio-frequency electrical signals.
- **KPI and label** — operational measurement and a dimension of a time series.
- **Kubernetes, kubectl and context** — cluster orchestrator, command client and active cluster/credential selection.
- **MAC, RLC, PDCP and SDAP** — scheduler, radio segment/retry layer, packet convergence layer and service adaptation layer.
- **MetalLB, Service, NetworkPolicy and node selector** — lab LoadBalancer implementation, stable endpoint, network rule and placement constraint.
- **mmWave, FR1, FR2 and NTN** — millimetre wave, lower and higher NR frequency ranges, and non-terrestrial network.
- **Monotonic clock, ring and generation** — elapsed-time clock, bounded cyclic storage and policy revision.
- **N2, N3, N6, NGAP and GTP-U** — RAN/core control, RAN/core packet, UPF/data-network interfaces and the N2 and N3 protocols.
- **NETCONF and YANG** — configuration protocol and the model for the data it exchanges.
- **NIC, DPDK, PTP and grandmaster** — network interface, fast packet I/O toolkit, time synchronisation protocol and its reference clock.
- **NR and 3GPP** — 5G New Radio and the partnership that standardises it.
- **NVS and PF** — a slicing-model parameter family and proportional-fair scheduling.
- **Octet string** — bytes carried as a single field.
- **O-RAN and WG4** — the open RAN specifications and their Open Fronthaul working group.
- **Packet capture and TShark** — recorded packet trace and command-line decoder.
- **PDU session, DNN and TUN** — logical data-network connection, selected network name and virtual packet interface.
- **PLMN** — mobile network identity made from country and network codes.
- **PRACH and SSB** — radio access preamble channel and the initial synchronisation and broadcast block.
- **Scheduler** — the radio resource allocator.
- **RIC Subscription, Indication and Control** — request for reports, delivered report and requested action.
- **RNTI, RRC and RRCSetup** — temporary radio identifier, radio control protocol and its setup message.
- **RSRP, SNR, CQI, MCS and BLER** — reference signal received power, signal-to-noise ratio, channel quality indicator, modulation and coding scheme, and block error rate.
- **rfsim, UERANSIM and virtual machine** — IQ simulator, core protocol simulator and isolated guest system.
- **SHA-256 and seal** — file digest algorithm and preservation of a checked read-only package.
- **Shared library and buffering** — loadable binary code and writing in batches.
- **SMO, non-RT RIC and near-RT RIC** — management/orchestration environment, slower optimisation controller and shorter-timescale controller.
- **S-NSSAI, SST and SD** — slice identity, one-byte service type and optional three-byte differentiator.
- **Split-8 SDR and OTA** — host sample-processing radio path and over-the-air transmission.
- **SRS and TC** — sounding reference signal and the custom traffic control model.
- **Transmit backoff** — digital level reduction before the transmitter.
- **xApp and rApp** — applications for the near-real-time and non-real-time controller environments.

### 10.12.2 Sources and verification limits

Kit references include the [controller builder](../ran/ric/cluster/build-in-container.sh), the [E2 source routes](appendix-a-patch-series.md) and the commands in this chapter. OAI references include `openair2/E2AP/README.md`, `common/utils/nr/nr_common.c`, `doc/ORAN_FHI7.2_Tutorial.md` and the embedded FlexRIC submodule at the pin in §10.3.

### 10.12.3 Where we go next

Chapter 11 adds sites and covers how the core survives a node loss. Use the E2 identity, subscription and scrape gates for each site before comparing them. Chapter 12 connects those same signals to routine fault response and explains how to interpret them during changes and outages.

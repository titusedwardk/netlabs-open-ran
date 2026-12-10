# Appendix D — Bill of materials

At the end of this appendix you will have an equipment list sized for the path you intend to test, with quantities, sources and open purchasing questions. Allow an hour to inventory what you have, then time to check the exact radio and handset revisions. You need no radio for the planning work. Chapter 1 establishes the roles, Chapter 5 supplies the band and channel plan, and Chapter 6 gives the hardware gates. Use Appendix E to record the actual selection.

```bash
# on your workstation
source ~/lab.env      # every terminal, every host, every chapter
```

A **bill of materials (BOM)** is the list of parts and quantities the lab needs. **5G NR (New Radio)** is the radio system. A **gNB (next-generation Node B)** is its base station and a **UE (User Equipment)** is the subscriber device, such as a handset or a software modem. The **core** handles registration and subscriber packets. **RAN (Radio Access Network)** means the radio network between the UE and the core. **RF (radio frequency)** describes the physical signal. An **SDR (software-defined radio)** converts waveform samples between the computer and RF. **Split 8** is the processing boundary at that sample connection. **OAI (OpenAirInterface)** supplies both modems. Its **rfsim (RF simulator)** passes the samples between programs over **TCP (Transmission Control Protocol)**, normally on port 4043. **UERANSIM** exercises the core with simulated base-station and UE signalling and no physical waveform.

**Test modes**

Table D-1: Command and equipment differences for the three test modes. Only the software build, configuration and compute apply to an rfsim-only pair.

| Mode | What you need | What changes in the commands | Proves | Does not prove |
|---|---|---|---|---|
| Simulated | Compute for the gNB and UE, with a writable UE working directory. Add the core for subscriber traffic. | gNB `--rfsim '--rfsimulator.[0].serveraddr' server`; UE `--rfsim '--rfsimulator.[0].serveraddr' 127.0.0.1` on loopback. Use the simulator identities `$RFSIM_GNB_ID` and `$RFSIM_NR_CELL_ID`. Copy the running gNB's exact `-C`, `-r`, `--numerology`, `--band`, `--ssb` and applicable `--CO` from its UE parameter line. For core-only §3.7 use UERANSIM with one UE per process. | Sample-based radio protocol, or core-only registration and packet flow with UERANSIM. | RF path, physical clock accuracy or phone interoperability. |
| Cabled / conducted | Real radios, attenuated RF paths and an RF shield box with coupling antennas for each phone path. | Remove simulator/address flags, select the SDR and its calibrated gains. bladeRF gNB `'--RUs.[0].sdr_addrs' "*:serial=$SDR_SERIAL"`, or `5g-up --serial "$SDR_SERIAL" --tx-att "$CABLED_TX_ATT" --rxgain "$CABLED_RX_GAIN"`. Software UE `--usrp-args "*:serial=$UE_SDR_SERIAL" --ue-txgain "$CABLED_UE_TX_GAIN" --ue-rxgain "$CABLED_UE_RX_GAIN"`. For 7.2x use §6.16's `fhi_72` build and vendor config. | Radio hardware, real waveform, driver and timing at known loss, plus the exact phone inside its fixture if tested. | Field coverage, or behaviour beyond the tested arrangement. |
| Over the air (OTA) | Authorised spectrum after Chapter 5, matched antennas and the supported radio chain. | Same hardware selection. Pass `--tx-att "$TX_ATT" --rxgain "$RX_GAIN"` to the bladeRF launcher and `--ue-txgain "$UE_TX_ATT" --ue-rxgain "$UE_RX_GAIN"` to the software UE. Use the surveyed site config and the physical identity. For an O-RU use §6.16's same fronthaul plus the authorised antenna side. | Behaviour across the actual air path. | Performance across untested bands, paths, power settings or handsets. |

For the common call sites use `sudo ./nr-softmodem -O "$HOME/ch06-twin/gnb.conf"` from `$OAI_BUILD` with the simulator flags in §6.13.1, and `sudo ./nr-uesoftmodem -O "$HOME/ch04-rfsim/ue.conf"` from a writable working directory containing that executable or using its absolute path. Apply the live-core gates before either process starts. The physical calls in §§6.13.2–6.13.3 use `"$HOME/.local/bin/5g-up" --serial "$SDR_SERIAL"` with the mode's exact attenuator and gain flags above. The Chapter 7 procedure supplies the radio-specific UE invocation and its working/configuration directories.

The physical flags here are the Chapter 6/7 bladeRF path. The launcher keeps its chosen digital `--backoff "$TX_BACKOFF_DB"`. A **backoff** reduces digital signal level before conversion. Use a vendor-specific configuration for another radio and copy the band/grid arguments printed by that gNB. The source at `$OAI_DIR/radio/rfsimulator/README.md` describes `rfsimulator`; the pinned parser expects a list of groups, `rfsimulator = ( { ... } );`. Pass the indexed server option explicitly. A physical device is optional for the whole simulator build. There is no RF-specific item to purchase for an rfsim-only lab.

## D.1 Decide the scope and size the compute

**What we are doing.** Budget one lab and extend it only for the gates you plan to run. A **host** is a computer with a role in the lab. **CPU (Central Processing Unit)** cores execute instructions, **RAM (random-access memory)** holds working data, and an **SSD (solid-state drive)** stores disk data. **GbE (gigabit Ethernet)** indicates link speed in billions of bits per second. **AVX2 (Advanced Vector Extensions 2)** is an instruction set used by the x86-64 modem build to process several values together. **Real-time** work must complete before recurring deadlines. A long-term average processor utilisation can hide missed radio slots.

**Why.** The gNB can lose waveform timing when a laptop is starved for power or when two radios compete for one upstream USB link. The core has different bottlenecks, including disk persistence and memory for the control, multimedia and monitoring services. A quote for an SDR alone leaves both sets of dependencies out.

**Before you start.** Mark which gates apply in Appendix E. Start with simulated. Add equipment for conducted, then OTA. For a 7.2x installation add §D.5's separate timing and networking list. Each quantity in the following table is for one single-site lab unless a row says otherwise. Low, mid and high are relative budgeting classes for complete working parts in that list, with no currency or current market assumption.

**Steps.**

1. Identify one core role, one radio role and one administration role. They may share a physical host only if the capacity and network paths satisfy the Chapter 1 choice. A second software UE host improves fault isolation. In simulation, the gNB and UE can use one host. For conducted or OTA, separate machines or separate validated radio-controller ports prevent a shared bus bottleneck. Keep a second sample configuration and log destination when comparing modes.

Table D-2: Compute, network and power for one site.

| Qty | Item and purpose | Minimum planning specification | Recommended for this book’s full path | Class | What we used |
|---|---|---|---|---|---|
| 1 | Core server for Kubernetes, a platform that runs the core and related applications as containers | Chapter 1 baseline: eight cores, 16 GB RAM, SSD and 1 GbE | Add memory and SSD headroom for IMS (IP Multimedia Subsystem), metrics, caches and a restored backup. Use wired network and local or recoverable console access. | Mid to high | Reused Dell PowerEdge R730 for the primary roles. |
| 1 | RAN host for the OAI build and gNB | x86-64 with AVX2 and at least four fast cores; required device interface; reliable cooling | Fast dedicated cores and memory headroom for build and logs. A combined core/RAN host starts at the Chapter 1 planning figure of 12 physical cores and 32 GB, with six to eight fast cores reserved for radio if needed. Measure actual load. | Mid | We used an Intel Core i7-12700H laptop for the original SDR setup and an OptiPlex 5000 as a gNB and storage node. |
| 1 optional | UE host for simultaneous software UE and gNB waveforms | Able to build or run pinned `nr-uesoftmodem`, and a writable working directory for `nrL1_UE_stats-0.log`; supported sample interface if physical | Independent controller or neighbour host, sustained load, separate logs and output paths | Mid | We used the software UE with bladeRF in the physical workflow. The simulated pair ran over loopback. |
| 1 | Workstation with display and local terminal | Administration access on the lab network, local browser and secure storage for authorised credentials | A machine able to review capture files and run the offline planning helpers and card tools | Low if reused | Administrative workstation separate from at least some core and radio roles. |
| 1 | Wired switch for the lab **LAN (Local Area Network)** | One free port per attached host and the router link; 1 GbE for the baseline | Spare ports for the UE host and a next site or monitoring machine; use a separate appropriately sized path for high-rate Ethernet sample traffic or 7.2x fronthaul | Low to mid | Isolated wired lab arrangement as in Chapter 2. |
| 1 | Lab gateway/router for LAN addressing and desired external connectivity | Reserve static host and service ranges outside the automatic address pool | Ability to inspect address leases and routing and preserve them across restart; enough capacity for the planned traffic | Low to mid | We used direct LAN and tunnel paths. |
| One per wired link plus one spare | Ethernet patch leads | Link speed and connectors required by both endpoints | Label both ends and confirm the negotiated speed; short leads near the bench | Low | Standard network cabling. |
| One per machine; 1 spare if continuity matters | Power supply and cooling | Full manufacturer-rated supply and unobstructed airflow | The manufacturer's full-performance charger on a laptop. If continuity matters choose a UPS (uninterruptible power supply) sized for measured load and runtime. | Low to high | A 68 W dock held the original laptop at 400 MHz; the full-power 130 W charger was needed on that setup. |
| 1 independent destination | Protected backup storage, Chapter 12 | Enough capacity for an actual tested restore and recurring backup retention | Independent failure domain, offline copy or another host using restricted access | Low to mid | See Chapter 12's backup and mirror workflow. |
| 2 more voting machines for the three-voter HA option | **HA (high availability)** for Chapter 11 | Three control-plane voters in total, plus storage on eligible nodes and reachable mesh/backhaul | Independently powered recovery path and sufficient eligible SSD capacity for two live Longhorn replicas on different nodes. **Longhorn** is the replicated volume manager. | Mid to high | The later design used multiple hosts and a lightweight voter. Storage and quorum were commissioned as separate gates. |

2. Use Chapter 4's rfsim build before purchasing RF items. Inspect the pinned CPU and library requirements. A host booting successfully or finishing a compile leaves sample timing for the load test. The Chapter 6 launcher uses a short clock check to catch the charger fault. Carry its observed idle and loaded readings into the BOM.

3. For conducted tests add two real waveform endpoints, §D.3's full protected chain and the selected radio interfaces. For OTA retain the same compute, use authorised antennas and confirm the survey plus independent receive check. For an O-RU the Chapter 6 real-time processor and timing design replaces the split-8 sample-interface assumptions.

**Check.** Record each host role, sustained CPU settings, memory/disk inventory, network link, responsible owner and staged evidence. Inspect the award of cores before sharing a machine. In simulation complete Chapter 4's build and sample/packet gates. Conducted uses the Chapter 6/7 physical gate with the budget and continuous streaming. OTA adds Chapter 5 authority and an independent signal observation in §6.12.

**If it goes wrong.** A recurring sample timestamp error on a reused laptop can start with the power source or throttling. Inspect CPU speed under load and the available USB topology before buying a new radio. A fast core host with disk pressure needs storage work even if a short simulated attach succeeded.

> **With an AI agent.** Provide the proposed host inventory and sanitised CPU, memory and interface output. Permit an offline comparison.
>
> ```text
> Compare these hosts to Appendix D and the selected sections of Chapters
> 1, 4 and 6. Show the missing specification for every open role, identify
> shared sample-bus dependencies, and list the actual logs needed for each
> mode. Do not change firmware, CPU policy, NIC binding or radio settings.
> ```
>
> The human checks physical power, recovery access and timings.

## D.2 Choose a radio by band reach and duplex

**What we are doing.** Compare the selected band's frequency limits and occupied channel with the radio's verified capability. **Band reach** means the frequencies the equipment can physically tune and pass. **Downlink (DL)** is gNB to UE and **uplink (UL)** is UE to gNB. **FDD (Frequency Division Duplex)** uses separate frequencies at the same time. **TDD (Time Division Duplex)** uses one frequency and a scheduled change of direction. **Bandwidth** is the width in frequency. **SCS (subcarrier spacing)** is the distance between adjacent components of the signal. A **PRB (physical resource block)** uses twelve subcarriers. **Sample rate** counts complex signal samples per second. **MHz** and **GHz** mean millions and billions of cycles per second, and **Msps** means millions of samples per second.

**Why.** A tuner may reach the centre and miss a channel edge, or fit the channel and still fail continuous waveform deadlines. In our n78 TDD trial the bladeRF driver path had over 17,000 receive overruns, meaning unconsumed or undelivered samples. The antenna coverage was also unsuitable. We verified an n1 FDD cell with that radio family and two distinct frequency paths. These are concrete outcomes for particular configurations.

**Before you start.** Use `$NR_BAND` as the first input. In `$OAI_DIR/common/utils/nr/nr_common.c` inspect `nr_bandtable[]`. Read Table 5-1 in §5.3.5 and plan the exact row in §§5.8.5–5.8.9. Retain limits, offset, nominal edges, raster, allowed timing and the actual driver sample rate. An **NR-ARFCN (NR Absolute Radio Frequency Channel Number)** is a numeric frequency reference. A **raster** is the allowed set of such frequency positions. A **SSB (Synchronisation Signal Block)** is the initial synchronisation and broadcast block with its own position rules.

**Steps.**

1. For each required direction compare the nominal channel interval to the intersection of the band's range and the board/antenna/filter range. For a simple symmetric nominal channel use centre ± nominal channel width / 2. Separately check the grid width `12 × PRBs × SCS`, the supported sample mode, the tuned spans for both converter directions, the number of simultaneous chains, and the clock/reference. In FDD test concurrent transmit and receive and their isolation. In TDD test the same-frequency switching and guard periods. **SDL (supplementary downlink)** and **SUL (supplementary uplink)** have only one direction in their band rows. Record the supported anchor and band combination for another direction. A receiving or transmitting attachment path cannot be inferred from a missing range.

2. Apply this method to all FR1 (Frequency Range 1) types. Here n28 is a low FDD example, n1 is our paired example, n41/n77/n78 are unpaired examples and n75/n76 are SDL examples. n80–n84 and n86 illustrate SUL. For n46 (5 GHz) and n96/n102 (6 GHz), the NR-U (NR in unlicensed spectrum) access conditions are a separate deployment gate. Shared n48 has its own access conditions. Check the full width near 7.125 GHz. A compatible tuner cannot supply local operating authority or access/coexistence implementation. The band and power you transmit at must be authorised for your site by your national regulator. Get that in writing first.

3. Read the alternatives table at the model and revision level before allocating one gNB radio and, if needed, one matched software UE radio. One of those boards can serve as the independent survey receiver when it is idle and separate from the active gNB. Check the radio pair's software path before using either for a modem. **UHD (USRP Hardware Driver)** is the driver for the USRP family. **USB (Universal Serial Bus)** and Ethernet can carry samples between board and computer. An **FPGA (field-programmable gate array)** provides configurable logic on the radio. **PPS (pulse per second)** marks a timing edge, and a **GPSDO (GPS-disciplined oscillator)** steers a reference clock from satellite timing. Both must be matched to the actual board and assembly.

Table D-3: Radio choices by reach, following Chapter 6 Tables 6-1 and 6-15. Width means the approximate device class limit, with the selected mode's sustained width checked separately.

| Radio class | Range and width to verify | Which bands the range reaches | Interface and timing | Minimum and preferred choice | Class and lab evidence |
|---|---|---|---|---|---|
| bladeRF 1 x40/x115 | 300 MHz–3.8 GHz; about 28 MHz | Lower FR1 examples n5/n8/n20/n28/n71, n1/n3/n7, n38–n41, n48 and n78 in frequency. Only part of n77. No n79, n46, upper 6 GHz bands or FR2. | USB 3, internal clock. Image and revision must match. | One known board and matched images for the small demonstrator. Two validated powered paths for software UE work. Source at `radio/BLADERF`. | Mid. We used two x40s for the original radio and receive/UE roles. We have not used x115 as the demonstrated board. |
| bladeRF 2.0 micro xA4/xA9 | 47 MHz–6 GHz; up to 56 MHz | Lower FR1, n48/n77/n78/n79 and n46. Only 5925–6000 MHz of n96/n102. No n104 or FR2. | USB 3. Check timing and reference connectors. | Choose the FPGA capacity for your implementation. Both variants share this RF range. Use their own firmware/FPGA procedure. | Mid. OAI source/example exists. No run of these boards is established here. |
| USRP B200/B210/B205mini family | 70 MHz–6 GHz; up to 56 MHz | Same upper and FR2 limits as bladeRF 2.0 micro. | USB 3; reference/PPS/GPSDO provision depends on variant. | B200 or mini class for one chain and a confirmed reference option. B210 if the application needs two chains. A full-duplex stream still needs confirmed interface capacity. | Mid to high. OAI `radio/USRP` provides the family path. |
| USRP N310 | 10 MHz–6 GHz; up to 100 MHz | Same upper band group limit as B2xx including lower portions of n96/n102; no FR2. | 10 GbE sample network and separate management. Verify timing and firmware. | Use when the channel/number of streams needs more bandwidth and the host can sustain it. | High. OAI has an n3xx branch and N310 receive-correction table. |
| USRP X310 with UBX-160 | 10 MHz–6 GHz; up to 160 MHz | Same ceiling as the other 6 GHz cards with this daughterboard. Other front ends change the reach. No direct FR2. | 10 GbE, board-specific transport and reference/PPS. | Price the chassis and each installed daughterboard together. Prefer a tested transport and matching daughterboard sample mode. | High. The OAI x300 branch is source evidence. |
| USRP X410 | Approximately 1 MHz–7.2 GHz; up to 400 MHz class | Lower and upper FR1, including full n96/n102 and n104. FR2 via external conversion. | High-rate Ethernet transport; confirm configuration, interface width and timing. | Add the specific converter and beam hardware if using it as an FR2 intermediate-frequency radio. | High. Upstream hardware reference only. |
| LimeSDR USB | Approximately 100 kHz–3.8 GHz; 61.44 MHz | n1, n28, n41, n48, n78 in frequency, lower part of n77; no n79, n46, upper 6 GHz or FR2. | USB 3, verify reference option and RF settings file. | Survey candidate with confirmed tools. The pinned OAI `LMSSDR` interface mismatch is a build blocker in §6.3. | Mid. No physical gNB claim. |
| LimeSDR Mini | Approximately 10 MHz–3.5 GHz; 30.72 MHz | n1, n28 and n41 in frequency. Only the lower part of n77/n78 and below n48. Cannot tune the 3619.2 MHz n78 reference. No n79, n46, upper 6 GHz or FR2. | USB 3, one chain; exact revision matters. | Smaller receive/survey option within its range. Budget the same OAI integration review as LimeSDR USB. | Mid. No physical gNB claim. |
| HackRF, RTL receive dongle or other survey receiver | Manufacturer range for the exact revision | Use only where the complete survey interval fits. These instruments do not establish a working full-duplex gNB. | USB, receive software and correct antenna. | One receive-only survey chain or another independent validated instrument. | Low to mid. Chapter 5 includes acquisition paths. |
| Other X4xx device, IRIS or an unlisted SDR | Confirm the exact front end, channel width and streaming interface | Compare each DL and UL interval. OAI family source by itself gives no frequency guarantee. | Follow the actual reference and supported backend. | Allow time for a separate build and round of calibration. | Model-dependent. The book verifies the demonstrated x40 path. |
| 7.2x O-RU | The actual band, width, duplex and antenna ports on the selected model | One supported model/band combination. n77/n78 and n41 deployment options exist. FR2 needs a dedicated supported selection. | Ethernet fronthaul and hardware time synchronisation, §D.5. | Category A with a matching §6.16 configuration. | High. Only a simulator twin of the n77 reference has run in our lab. |

4. For **FR2 (Frequency Range 2)**, use the same planning method and check the matching beam and carrier capabilities. **mmWave (millimetre wave)** means the high-frequency radio operation discussed here. The family includes n257–n262; the pinned OAI table contains n257, n258, n260 and n261, but lacks n259 and n262. Cross-check the latter with TS 38.101-2 and the implementation before committing to hardware. Plan 120 kHz SCS for the n257 examples, and check 120/240 kHz SSB spacing separately. The **beam** directs energy using an antenna array. **Beam management** coordinates measurement and selection of those directions. `doc/analog_beamforming.md` gives the OAI parameters and implementation limits.

   - Simulated. Use Chapter 4 or §6.15.3 with `ci-scripts/conf_files/gnb.sa.band257.u3.66prb.rfsim.conf`. The 66-PRB loopback run printed `-C 27975360000 -r 66 --numerology 3 --band 257 --ssb 48` and reached RRCSetup. No converter, array or FR2 handset is required. The n28, n1 and n41 references in Chapter 5 show how the same planning coordinates change. OAI ships n41, n66 and n77 reference configs and NTN n254/255/256 rfsim configs. **NTN (Non-Terrestrial Network)** uses a model for satellite conditions in these exercises. The reference filenames identify examples and leave field integration for later checks.
   - Cabled. Choose the appropriate converter or FR2 radio from Table D-4 and a vendor-approved access/measurement setup. Use §6.13.2 and the worksheet for every path you can access. For integrated arrays the manufacturer may specify only a controlled shielded measurement facility. Use that procedure if coax cannot reach the RF path. Check TDD switching and timing, including the special slot. For 7.2x, budget high-power ports and clock lock as part of the setup.
   - OTA. Add the supported authorised band, calibrated antenna/array, beam and UE combination. **Intermediate frequency (IF)** is the converter's lower-frequency interface to the SDR. The hardware reference `targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band257.u3.32prb.usrpx410.conf` uses an X410 and includes a commented `if_freq`. The cell remains at its FR2 ARFCNs. Size and verify the IF, frequency conversion and array against the actual hardware.

Table D-4: Optional FR2-only extras for the physical path.

| Qty | Part and purpose | Minimum | Recommended | Class | What we used |
|---|---|---|---|---|---|
| 1 set per converted RF endpoint | mmWave up/down-conversion chain with reference/oscillator; translates between SDR IF and air carrier | Selected FR2 band and occupied width, verified IF on both TX and RX, matching expected switching and power limits | One characterised set with phase/frequency reference, protected ports and compatible beam selection | High | No physical FR2 chain. |
| 1 matched set per FR2 RF endpoint | Phased-array antenna and beam control, if external | Supports the selected band, orientation and control interface | Document the codebook, gain and calibration with the converter or radio | High | OAI simulation only. |
| 1 per FR2 cell, alternative | Dedicated FR2-capable radio or compatible Category A O-RU | Exact band and width, reference and integration path, instrumented access/beam handling | Matched vendor-supported setup, plus §D.5 if 7.2x | High | No FR2 radio or O-RU run. |

> **Not verified in our lab:** Confirm the converter, IF, FR2 band support and beam procedure against the documentation for your radio and array.

**Check.** For the selected radio, write the band row, both channel intervals, widths, sampling/duplex needs, confirmed driver and exact power/clock/port variants in Appendix E. The simulator passes the intended grid and access first. The conducted test then measures a protected signal and traffic. OTA adds surveyed/authorised settings and actual access over the air. A reference configuration or successful library compile leaves the physical gate open.

**If it goes wrong.** A device may pass the tuning check and still lack span or simultaneous transport. Reduce channel width only by replanning the full cell and both modems, then verify again in simulation. Return to §6.14 if TDD random access lands outside the intended uplink opportunity.

> **With an AI agent.** Give it the selected band row, planner output, specifications and the appropriate Chapter 6 configuration. Permit reading and arithmetic only.
>
> ```text
> Compare both channel intervals against the selected radio and antenna
> ranges. Calculate grid width and identify the exact driver, sample path
> and timing dependencies. State which gates need hardware and which
> simulator run can exercise the configuration first.
> ```
>
> The human checks actual revisions, limits and operating authority.

## D.3 Budget the complete RF path

**What we are doing.** List radio cables and protection by direction and by number of chains. **Coaxial cable (coax)** carries the radio signal between a centre conductor and an enclosing screen. **50 ohms** is the nominal impedance, the ratio of voltage to current for the travelling wave in this path. **SMA (SubMiniature version A)** is a threaded RF connector used on some boards. Match both connector type and polarity. **Loss** describes the reduction of power in the path. A **fixed attenuator** is a component designed to introduce a known loss. **dB (decibels)** expresses a ratio. **dBm** is absolute power referenced to one milliwatt. **TX** and **RX** denote transmit and receive. A **DC block** stops direct current from flowing through the signal connection. A **termination** or **load** absorbs the travelling power at a rated matched port. A **splitter/combiner** divides or joins paths. A **duplexer** separates two frequency bands at a shared antenna connection. **Isolation** is the loss between paths that should couple as little as possible.

The launcher parses `--tx-att) TX_ATT="$2"; shift 2 ;;` and `--rxgain) RXGAIN="$2"; shift 2 ;;` in `ran/scripts/5g-up.sh`. Those are the power controls for this split-8 path. For a software UE, the driver interprets the matching displayed transmit setting. Section 6.13.2 explains why increasing that attenuation suppresses output.

**Why.** The first attenuator can receive the full transmit power. A cable, connector adaptor or manufacturer gain knob cannot be counted as a protection device without evidence. A receiver may compress below its absolute damage threshold. A phone enclosure can leak enough signal to invalidate the measurement or change which cell the phone selects.

**Before you start.** Identify each transmitter and receiver, including the reverse direction, unused branches and the direct paths that a failed or miswired component might create. Bring documented signal limits and loss/power ratings at your actual band. A shield box encloses radiated energy so that a phone can link to an internal **coupling antenna** with the lid shut. Use the appropriate permission and containment gates in Chapter 0, §6.13 and §8.10.

**Steps.**

1. **Simulated.** No RF parts. Run Chapter 4 or the Chapter 6 twin with the table's flags. Use the identical grid as your later cell. Use a deliberate TDD pattern for n78. FDD n1 retains distinct UL/DL frequencies in the configuration.
2. **Cabled / conducted.** Plan separate DL and UL paths for FDD. In TDD use separate protected paths where the equipment supports them or an approved splitter/combiner arrangement. Check receive levels, reverse leakage and isolation in every switch state. Add the published loss for each branch in the used direction. A coupler is a component that taps off a characterised portion of a signal. If one is used, record its coupling and direct-path loss separately.
3. **OTA.** Replace the receiver-to-receiver patch path with the authorised and surveyed antenna front end. In FDD, keep the DL and UL filters and verify the simultaneous receive leakage. In TDD, keep the appropriate switching/timing and do the listen/measure work in the correct slots. Record directional antenna gain and line loss against the permitted power. The **EIRP (equivalent isotropically radiated power)** of the antenna path is output power minus feed loss plus antenna gain relative to an isotropic reference. An isotropic reference would radiate equally in every direction.

Table D-5: RF bench components. Buy by actual path count and operating frequency.

| Qty | Part and purpose | Minimum specification | Recommended | Class | What we used |
|---|---|---|---|---|---|
| 2 signal routes for one FDD pair, plus jumpers as required | 50-ohm SMA coax cables or the exact port equivalent | Working frequency, power rating and known insertion loss. Correct connector sex and pin polarity. | Short, labelled, low-loss repeatable assemblies with documented loss across the passband. Buy the additional segments required between inline parts. | Low to mid | Coax on the physical radio front end. We did not test a conducted pair. |
| Illustrative 2 fixed pads per protected direction, 4 for one pair, plus alternatives | Fixed attenuators, also called pads | Specified loss tolerance, max input/power at selected frequency, 50-ohm ports. Start from a measured/calculated budget. | Label pads by frequency, loss and rating. Keep several attenuation values available, including a sufficiently rated first pad for the maximum credible source power. High-power O-RU ports need their own vendor-rated parts. | Low to high | No cabled pads/gains were validated by a run. |
| Up to 1 per exposed path needing isolation from bias voltage | DC blocks between incompatible RF bias circuits | Passes the band and input power, with voltage and frequency ratings appropriate to the endpoints | Check both loss and whether either endpoint expects direct current, also called DC, for an active device supply | Low to mid | No conducted evidence. |
| 1 per unused source or splitter branch that needs termination, plus spare | 50-ohm loads | Power rating for that port in every mode and frequency range, matched connector | Rated for worst credible sustained power plus specified thermal margin. Keep operator-accessible spare. | Low to high | Keep the number conditional on the selected radio and branch plan. |
| 1 or more as topology requires | Splitter/combiner or direction-specific coupler for shared port paths | Per-port power, impedance, insertion loss and reverse isolation documented | Terminate unused branches, measure the real forward/reverse path and record all losses. For FDD prefer separate paths or a matched duplexer. | Mid | No combined conducted path was tested. |
| 1 enclosure per handset path | RF shield box, feedthrough and internal coupling antenna(s) | Specified shielding and matching frequency coverage with lid closed; rated connector paths; measured coupling in actual phone orientations | Use a contained test arrangement with documented leakage, coupling and bidirectional power margin. Budget two phone paths for a two-way handset acceptance test. | Mid to high | We tested handsets over the air. |
| 1 pair for separate FDD TX and RX per one-chain cell, or 1 shared antenna plus suitable duplexer | OTA antennas and band filters | Both required frequencies covered, suitable connector and correct power rating; agreed on-air power | Band-specific antenna/duplexer or enough physical isolation for separate paths. For TDD choose one combined-band antenna and correct switching/filter set per chain. | Low to high | n1 front end in Chapter 6. First n78 trial lacked appropriate antenna coverage. |
| Per direction/filter chain as its drawing requires | Bandpass filter and duplexer for paired use | In-band loss and out-of-band suppression meet the documented transmit/receive isolation budget | Document both insertion losses and use the manufacturer power rating. Include adaptors and cable in the same budget. | Mid to high | We used separate TX and RX paths. No specific filter model is confirmed. |
| 1 supply/USB lead per SDR, powered hub when the board/host require it | USB data and power path | Genuine matching negotiated USB speed and adequate voltage/current under load | Full-power PC supply, correct short USB 3 leads, independent root paths for active boards. A self-powered hub can improve current supply. It still shares its upstream data path. | Low to mid | Brownout at high gain was observed in the original x40 setup. The notes suggest the powered hub or board supply as options. |
| 1 set available for commissioning | Calibrated RF power and spectrum measurement | Receive or power measurement covers the carrier and the expected input range after its rated protection | Independent receiver for §6.12 plus access to calibrated power/loss measurement for the conducted chain | Mid to high | A second bladeRF and the Chapter 5 SSB probe served the independent receive role. |

Use Table E-9 to compute `RX dBm = maximum TX dBm − sum of minimum path losses in dB`. Suppose DL max is +8 dBm, pads are 30 and 30 dB, and measured cable loss is 1 dB. The input is `+8 − 30 − 30 − 1 = −53 dBm`. A third 10 dB pad sends it to −63 dBm. In a second illustrative path, UL max +10 dBm with pads of 30 and 30 dB and 2 dB other loss gives `+10 − 30 − 30 − 2 = −52 dBm`. With assumed receiver damage limits of −10 dBm, the original paths have 43 and 42 dB of margin. A hypothesised working interval of −90 to −30 dBm would contain both. These are worked values for selecting parts. Use measured or documented values for the chosen radios. The +10 dBm source supplies 10 mW to its first pad. After 30 dB the remaining power is 0.01 mW. The first pad must account for dissipating the difference as heat. The separate high-power O-RU path can change every power part in the calculation. Convert using `mW = 10^(dBm/10)`.

At approved assembly, begin at the highest suitable attenuation and verify the signal path in a controlled measurement. Change one value at a time under §§6.13.2 and 7.11. **RSRP (Reference Signal Received Power)** measures a reference signal's received level. **SNR (signal-to-noise ratio)** compares signal to noise. A stronger reading without the expected change in quality can indicate compression. Stop and check limits before increasing power. Enter accepted hardware settings in the four `CABLED_*` variables only after checking both budgets.

> **Not verified in our lab:** Confirm the two protected RF paths and their budgets in your first cabled run.

![Figure D-1: Two protected FDD bench paths](images/diagrams/ch06-cabled-bench.svg)

*Figure D-1: The Chapter 6 conducted diagram shows separate attenuated connections in each direction. Use the power worksheet before any RF run and add the vendor timing checks for 7.2x.*

**Check.** The signed worksheet accounts for each possible TX-to-RX connection, every maximum source, minimum loss, working range, damage threshold, first-pad rating and the bench measurements. Physical gates include observed quality and traffic, plus enclosure leakage where a phone is coupled. For OTA use the authorised antenna path as commissioned in §6.12. Symbol ratios under TDD and simultaneous-path isolation under FDD require their own evidence.

**If it goes wrong.** A missing or saturated uplink calls for tracing the reverse direction and comparing the receiver margin first. Keep analogue gain, digital backoff and attenuation separate. If an unpowered or disconnected branch changes the loss or protection, stop and change the inventory before running again.

> **With an AI agent.** Provide the rated path diagram and sanitised measurements. Permit offline arithmetic.
>
> ```text
> Compute worst-case input and damage margin in both directions and every
> active splitter state. Give the first-pad input and dissipation in watts.
> Identify the assumptions that need human measurement. Keep all hardware
> gain and power changes out of the exercise.
> ```
>
> The human verifies connector routing, containment and documented input limits.

## D.4 Allocate handsets, cards and the card reader

**What we are doing.** Buy and label enough independent identities to test one phone, then two. **SIM (Subscriber Identity Module)** is the removable card in this workflow. Its **USIM (Universal Subscriber Identity Module)** application holds mobile-network subscription material. An **ISIM (IP Multimedia Services Identity Module)** application can hold multimedia identities. **SA (Standalone)** uses the NR cell and 5G core directly. **VoNR (Voice over New Radio)** and **ViNR (Video over New Radio)** are the book's voice and video services over that access. **SMS (Short Message Service)** provides text messages. **PC/SC (Personal Computer/Smart Card)** is the interface between a card application and reader service. **CCID (Chip Card Interface Device)** is a common USB reader interface. **pySim** is the command-line card tool, and **SIM Studio** is the companion graphical tool with a fake-card mode.

**Why.** A handset advertised as 5G can still fail a band, SA mode or carrier policy check in its exact region and firmware. In our Xiaomi example, successful registration depended on the lab identity and phone settings. A card profile determines which files and services are writable. A fake-reader demonstration proves what the application can display and stage.

**Before you start.** Check the cell's band and duplex from Chapter 5 and its tested handset path from Chapter 8. Use one core subscriber and one owner per identity at any time. Keep the software UE's reserved identity independent of the commercial cards. The private subscriber register holds no keys and no card authentication codes.

**Steps.**

1. **Simulated.** Use the reserved software subscription in Chapters 4/7 and the Chapter 8 fake card for programming rehearsal. Check the applicable configuration without a USB reader. A simulator PDU (Protocol Data Unit) session is an association carrying subscriber packets for the selected service. It gives no handset interoperability result.
2. **Cabled / conducted.** Use the same legitimate test subscription and compatible phone in a shield box. Record firmware, active band/mode, enclosure and coupling results. Validate particular FDD or TDD behaviour with a matching gNB. This physical path remains pending in our lab.
3. **OTA.** Move only to the authorised, tested radio configuration at the site. Inspect vendor documentation for the exact model code and region for SA operation in the selected band; check the installed firmware and power and IMS capabilities, then verify registration, data and the relevant voice/video/SMS acceptance. The Chapter 8 recorded Xiaomi/Samsung results used n1. For an n78 TDD or FR2 cell repeat the same selection and the actual device gates including TDD timing or beams.

Table D-6: Subscriber-side equipment.

| Qty | Part and purpose | Minimum specification | Recommended | Class | What we used |
|---|---|---|---|---|---|
| 1 phone for data; 2 for paired calls/SMS | Commercial handset or capable tablet | Exact regional hardware/firmware supports SA on the chosen band and SIM form factor | Choose tested configurations and room for both endpoints; verify voice/video support and routing on the actual build | Mid to high | Xiaomi 17 and Samsung Galaxy Tab SM-X216B. The Pixel example illustrates a data configuration failure. |
| 1 programmable card per phone and 1 spare | Test USIM and any required ISIM/5G files | Owner-authorised card with known programmable profile, management credentials and matching physical adaptor | Verify support for the intended USIM/ISIM and 5G service files, including DF.5GS where the exercise needs it. Test cards separately and label them offline. | Low | sysmoISIM-SJA2 and an Eastcompeace test USIM. SJA5 is the richer synthetic demonstration profile. |
| 1 | PC/SC USB smart-card reader and holder/adaptor | Reader recognised by the chosen PC/SC and card-tool environment, suitable for the card voltage and form factor | Use a proven CCID reader with a secure holder and remove other readers during a card write | Low | Identiv SCR35xx family. |
| 1 per software UE identity | Software-only subscriber reservation | Separate owner and lifecycle from the physical SIMs | Use the private Chapter 3/7 preparation and a unique runtime directory per UE | Low | Separate software identity; the book's example is `$SIM3_IMSI`. |
| 1 per phone as needed | Charger and stand/fixture | Sustained power and hands-free repeatable placement | Hold the screen or enclosure position stable while logging, with any RF feedthrough approved for the enclosure | Low | Model-specific. Keep the enclosure worksheet if used. |

![Figure D-2: SIM Studio with a synthetic reader and card](images/screens/ch08-simstudio-00-card.png)

*Figure D-2: The captured Chapter 8 fake-card view is suitable for checking the training setup. Chapter 8 owns the separate PC/SC and physical card gates.*

**Check.** Proof for each planned phone includes the exact model code, firmware, SA band source, usable card profile and independent subscriber allocation. Chapter 8 supplies the staged readback, registration and browser checks. Chapter 9 adds two distinct endpoints and media or message delivery evidence. Retain the source for the actual firmware support.

**If it goes wrong.** A card the reader can identify may still lack an optional file. Resolve the specific profile and reader selection with §8.3 before writing. For a phone visible on the network but with no data, follow the ordered §8.12 gates to distinguish access, registration and packet service.

> **With an AI agent.** Provide the phone model identifiers and redacted card profile capabilities, using fake data where possible.
>
> ```text
> Compare this device and card inventory to the planned band and Chapter 8.
> Give the remaining checks for SA, calls and two-phone operation. Keep
> subscriber secrets and physical-card operations with the human operator.
> ```
>
> The human separately verifies reader/card matching and phone operation.

## D.5 Add an optional split-7.2x fronthaul BOM

**What we are doing.** Plan the **O-RU (O-RAN Radio Unit)** and **O-DU (O-RAN Distributed Unit)**. **O-RAN (Open Radio Access Network)** defines interoperable RAN interfaces. **7.2x** is a split within the physical layer. The O-RU runs the lower physical layer and uses Ethernet **fronthaul** to the host's O-DU. **Category A** is the O-RU category supported by the OAI path in the tutorial. **PTP (Precision Time Protocol)** distributes time. A **grandmaster** supplies the reference clock and a **boundary clock** follows one port and redistributes time on others. **GNSS (Global Navigation Satellite System)** can discipline that grandmaster. **DPDK (Data Plane Development Kit)** is the packet I/O library OAI uses for fronthaul. A **NIC (network interface card)** with **SR-IOV (Single Root I/O Virtualisation)** can expose **VFs (virtual functions)**, separately assignable devices which DPDK can use. **SFP28** is a pluggable 25 Gbit/s class transceiver form factor. Here **DAC (direct-attach cable)** means a short cable assembly terminated in pluggable transceiver-style connectors.

**Why.** A split-8 radio sample connection and a split-7.2x Ethernet connection have different timing, transport and management dependencies. The latter needs CPU isolation, transmitter/receiver timing agreement, well-formed control and sample packets and compatible radio provisioning before subscriber traffic means anything. Follow §6.16. Its source is `$OAI_DIR/doc/ORAN_FHI7.2_Tutorial.md`.

**Before you start.** Confirm the intended band's duplex, channel, number of chains, vendor/firmware compatibility and version of the reference configuration. **C-plane** schedules the frequency-domain resources. **U-plane** carries the frequency-domain signal samples. **S-plane** supplies synchronisation, and **M-plane** configures and reports on the radio. An **LLS-C3** arrangement has the grandmaster feed the boundary-clock switch, then the O-DU and O-RU track it. Select the applicable vendor topology; the Chapter 6 examples use that arrangement. N2 and N3 still take the gNB's core control and user packets respectively. They are separate from the fronthaul.

**Steps.**

1. **Simulated.** Adapt the model's shipped config with `book/tools/ch06-adapt-reference.py --mode rfsim` as §6.16.8 describes. The **n77 VVDN** twin used `-C 4049760000 -r 106 --numerology 1 --band 77 --ssb 516` and reached RRCSetup. The preparation replaces the fronthaul block with local simulator configuration and removes hardware pinning. It leaves the cell timing plan. Use the gNB's printed options and its §6.13.1 gates.
2. **Cabled / conducted.** Provision this BOM and follow §6.16 for `fhi_72`, DPDK, PTP and the vendor setup. Replace the simulator flags/config with the real model's `fhi_72` configuration. Check for timed advancing per-port counters and record protected RF budgets using rated high-power components. For an illustrative +30 dBm source, a 40 dB first pad followed by 40 dB more and 2 dB cable loss gives `30 − 40 − 40 − 2 = −52 dBm`. The first pad receives 1 W before system margins. Use the actual per-port power rating, duty cycle, protection and heat limits. For the receiver use its actual working and damage limits.
3. **OTA.** The same fronthaul configuration and timing gates precede authorised antenna-side work. Validate the chosen duplex: for a TDD model check timing across the frames and guard periods, and for an applicable FDD model check supported simultaneous operation in both bands. The n1 split-8 FDD run establishes neither of these 7.2x claims.

Table D-7: Optional 7.2x equipment for the single-radio LLS-C3 choice.

| Qty | Item and purpose | Minimum to verify | Recommended for reference-style use | Class | What we used |
|---|---|---|---|---|---|
| 1 | Category A O-RU | Firmware/reference and exact band, width, duplex, antenna power and link speed supported | A model/firmware combination documented by the OAI tutorial, with vendor timing/portal access and a reviewed physical setup | High | n77 VVDN configuration adapted in simulation only. |
| 1 | O-DU server, or reserved equivalent | Tutorial host class Intel Ice Lake or newer or AMD Genoa or newer, at least 3 GHz with AVX-512 and hyper-threading disabled. **AVX-512** is a wider vector instruction set. | Consult the tutorial's example 32–36-core/128-GB machines. Assign separate same-socket fronthaul, RU and Layer 1 processor roles plus isolated modem worker and housekeeping cores; use a real-time kernel and the documented large memory pages. The tutorial's 4 worker cores minimum and 8 recommended apply to the modem thread pool. | High | No physical O-DU host commissioned. |
| 1 | DPDK NIC with hardware PTP and SR-IOV | Validated driver/firmware, link/interface rate and clock timestamp support | Intel E810 or X710 class with the vendor firmware version used in the selected topology. Verify the actual port speed; the X710 example may use 10 GbE and SFP+. | High | None commissioned. |
| 1 | PTP grandmaster | Compatible time profile/domain and reference source | GNSS-locked reference with alarm/lock status and suitable enclosure, antenna and cabling | High | None commissioned. |
| 1 | PTP-capable switch acting as a boundary clock | Compatible PTP profile and timing, expected port/VLAN and maximum frame sizes | Validated LLS-C3 switch with capture/mirror capability and independent management | High | None commissioned. |
| Per physical link (typically 2 optics plus fibre, or 1 DAC) | Ethernet fronthaul media | Match port speed, connector type, optical compatibility and reach at each end | SFP28 optics or DACs for supported 25 Gbit/s links; use the actual compatible media at other rates. Size timing and management connections too. | Mid to high | None commissioned. |
| Per active port | Protected RF path or authorised antennas | Documented transmitter output and receiver protection/switching for the vendor path | High-power loads/attenuators and calibrated measurement access for physical verification; use adequately rated antennas for OTA | Mid to high | None commissioned. |

> **Not verified in our lab:** Confirm the O-RU’s conducted power settings and the physical fronthaul and timing gates using the OAI tutorial and §6.16.

**Check.** Record clocks and hardware timestamps, expected and observed PTP state, matching VLAN and packet size, allocated VFs/cores and the §6.16 fronthaul measurements. **VLAN (Virtual Local Area Network)** tags or separates Ethernet traffic. Require advancing proportional per-port observations with the actual waveform, then usual access and traffic acceptance. The simulated twin closes the configuration step on its own.

**If it goes wrong.** Counters at zero can come from Ethernet, VLAN, mismatched source/target address or activation. Counters with time warnings require the S-plane and real-time CPU checks. Work through §6.16 before treating a missing UE as a radio gain question.

> **With an AI agent.** Provide the clean hardware quote, port and CPU assignment and vendor-supported OAI config.
>
> ```text
> Review the proposed Category A fronthaul BOM against §6.16 and the pinned
> OAI tutorial. Show the owner, link speed and time role of each port.
> Check the simulation configuration without changing firmware, timing
> services, NIC binding or power.
> ```
>
> The human confirms the physical interface ratings, clocks, and commissioning evidence.

## D.6 Gates, terms and where we go next

- Record the quantities and selected parts per mode, the actual supported band spans and both direction budgets.
- Record the unresolved purchasing items and acceptance measurements before considering a candidate verified.
- Reserve independent subscriptions for the simulator, cards and phones used concurrently. Keep administrative credentials outside the workbook.
- For 7.2x keep the vendor reference and clock, network and slot evidence from Chapter 6 with the site record.

**Terms introduced in this appendix.** BOM and sizing — equipment list and allocation of capacity. RF and SDR — the signal path and radio that converts waveform samples. FDD and TDD — two simultaneous frequencies or scheduled time intervals. Band reach, bandwidth, sample rate, raster — tunable frequencies, width, sample throughput and allowed frequency positions. Attenuator, load and isolation — deliberate loss, matched power absorption and separation of paths. RSRP and SNR — measured reference level and signal quality relative to noise. USIM, ISIM and PC/SC — card applications for mobile or multimedia subscription and the reader interface. O-RU, O-DU, fronthaul and PTP — the split radio and host, their link, and precision network timing.

Use [Chapter 5](05-spectrum-survey-and-radio-planning.md), [Chapter 6](06-physical-gnb-on-any-sdr.md) and the pinned OAI reference configurations when selecting radio parts. Use [Appendix E](appendix-e-worksheets.md) to record the equipment and checks for your site.

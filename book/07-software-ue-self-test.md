# Chapter 7 — Software UE self-test: simulated, cabled and over the air

```bash
# on every host, in every terminal used for this chapter
source ~/lab.env      # every terminal, every host, every chapter
```

At the end you will have an **OAI (OpenAirInterface)** software **UE (User Equipment)** — the subscriber end of a mobile connection — registered with the core, requesting a packet session and carrying interface-bound pings. You will repeat one procedure in three test modes. The simulated mode needs no radio. The conducted mode adds real radios with protected cable paths. **OTA (over the air)** adds antennas and propagation. Our evidence includes rfsim initial-access runs recorded in Chapters 5–6 and a successful OTA software-UE run; it contains no conducted run. A procedure in this chapter is not evidence that its pending experiment has already passed.

**Antenna** means a component coupling electrical signals to radio waves. An **attenuator** reduces signal power by a stated amount. **Gain** changes signal level; **attenuation** reduces it. **Digital backoff** reduces waveform numbers before radio conversion. A **filter** passes a selected frequency span. **Waveform** means the time-varying signal represented by those samples. **dB (decibel)** is a logarithmic power ratio and **dBm** is power relative to one milliwatt. A **process** is a running program. **SIM (Subscriber Identity Module)** is the subscriber identity/authentication application; this UE simulates its data.

**Time needed:** allow half a day after Chapters 2–6 pass, longer for rebuilding, a new radio family or conducted calibration. This is a planning allowance, not a measured installation time. **Hardware needed:** two Linux processes for simulation; two supported **SDRs (software-defined radios)**, which convert between digital samples and radio signals, for conducted/OTA testing; suitable computers, power and cooling; the cable parts in section 7.11 or band-correct antennas. **Dependencies:** Chapter 3's core and SIM3 subscription; Chapter 4's pinned build; Chapter 5's frequency worksheet; Chapter 6 section 6.13.1's simulated twin for every mode, and its physical-radio commissioning for the last two modes. No physical SIM card or phone is required here.

**5G** means fifth-generation mobile networking. A **cell** is the configured radio service area. The **core** is the network software providing subscriber access and packet services. **TX** means transmission and **RX** reception. **Hz (hertz)** is cycles per second; **kHz**, **MHz** and **GHz** mean thousands, millions and billions of hertz. **I/Q (in-phase and quadrature)** are the two components of a complex sample; **sample rate** counts sample pairs per second and **Msps** means millions of those pairs per second. **RF (radio frequency)** means the physical signal side of the modem. A **gNB (next-generation Node B)** is the 5G base station. **RAN (Radio Access Network)** means the radio access part between subscribers and the core. **NR (New Radio)** is the 5G radio technology. **DL (downlink)** runs from gNB to UE; **UL (uplink)** runs from UE to gNB. **FDD (Frequency Division Duplex)** uses separate frequency ranges for the directions. **TDD (Time Division Duplex)** allocates them different times in one range. The cell's duplex method remains the same when its transport changes from simulated samples to **coaxial cable**, a screened transmission line, to antennas. **50-ohm impedance** is the intended electrical matching condition of these radio ports and cables. **CPU (central processing unit)** means the processor executing the modem; **USB (Universal Serial Bus)** is the peripheral connection carrying samples for several SDRs. A **driver** is software controlling a device. **TCP (Transmission Control Protocol)** carries reliable byte streams. **Band** means an operating-frequency/rule set. **Initial access** is discovery followed by the exchanges that establish an uplink connection. **Registration** establishes the UE's access context at the core.

**Test modes**

Table 7-1: One UE procedure, run in simulated, cabled and over-the-air order. The cell flags come from the gNB log; section 7.3 defines and derives them.

| Mode | What you need | What changes in the commands (flags, gains, config file) | Proves | Does not prove |
|---|---|---|---|---|
| Simulated | OAI gNB and UE, core, CPU capacity; no SDR | gNB: Chapter 6 section 6.13.1 twin copied to `-O "$HOME/ch07-sim/gnb.conf" --rfsim '--rfsimulator.[0].serveraddr' server`. UE: `-O "$HOME/ch07-sim/ue-sim3.conf" -r "$N_PRB" --numerology "$NUMEROLOGY" --band "$NR_BAND" -C "$DL_FREQ_HZ" --CO "$UL_OFFSET_HZ" --ssb "$RFSIM_SSB_START" --ue-fo-compensation --cont-fo-comp 1 --rfsim '--rfsimulator.[0].serveraddr' "$RAN_HOST_IP"`. Both configs enable `options = ("chanmod")`; change model noise, not radio gain. | Sample-processing software, initial access, core registration, packet session, traffic | Physical RF filters, USB, physical timing, antennas, phones |
| Cabled / conducted | Two commissioned SDRs, two protected 50-ohm paths for FDD; containment | gNB: `-O "$HOME/ch07-cabled/gnb.conf" '--RUs.[0].sdr_addrs' "*:serial=$SDR_SERIAL" '--RUs.[0].att_tx' "$CABLED_TX_ATT" '--RUs.[0].max_rxgain' "$CABLED_RX_GAIN"`. UE: same waveform flags, `-O "$HOME/ch07-cabled/ue-sim3.conf"`, remove `--rfsim` and its server flag; add `--usrp-args "*:serial=$UE_SDR_SERIAL" --ue-rxgain "$CABLED_UE_RX_GAIN" --ue-txgain "$CABLED_UE_TX_GAIN"`. bladeRF selectors shown; section 7.3 gives UHD/Lime differences. Start with calculated fixed attenuation and reviewed gains. | Real converters, filters, drivers, stream continuity, access and packets with controlled path loss | Antenna coverage, uncontrolled interference, physical mobility, phones |
| Over the air | Same two SDRs; suitable antennas; surveyed, authorised spectrum | Same hardware commands, using `ch07-ota` instead of `ch07-cabled`; remove cable paths, use reviewed antenna geometry. Our bladeRF example: gNB `--tx-att 6` in the launcher, equivalent to indexed `att_tx 6`; UE `--ue-rxgain 35 --ue-txgain 0`. Keep digital backoff from `lab.env`. | This physical link and its environment, plus preceding protocol gates | All bands, all radio models, long-duration reliability, phone interoperability |

The optional OTA variables `UE_RX_GAIN`, `UE_TX_ATT` and `UE_SDR_ADDRS` are introduced with defaults in section 7.2; add them to your private `~/lab.env`. The four `CABLED_*` variables already exist and deliberately have no defaults until the conducted budget is approved. All complete commands below identify their host. Root commands are for a human-controlled lab session. An agent preparing this chapter does not execute them.

## 7.1 Understand why the software UE comes before phones

**What we are doing.** We are placing an inspectable software implementation at both ends of the link. A **PHY (physical layer)** turns bits into waveforms and recovers them. **RRC (Radio Resource Control)** manages the radio connection; **NAS (Non-Access Stratum)** carries UE/core signalling. **MIB (Master Information Block)** and **SIB1 (System Information Block 1)** supply essential broadcast and cell-access information. **NACK (negative acknowledgement)** means a failed-decode indication in the log excerpts here. **RA (random access)** establishes initial uplink access using **PRACH (Physical Random Access Channel)** preambles, known sequences the receiver detects. A **log** records implementation observations. With a software UE, the gNB log and UE log can identify the first missing procedure, rather than reducing every fault to a phone showing no service.

**Why.** A phone adds carrier policy, supported-band combinations, network-selection settings and vendor diagnostics. It can refuse to attempt access even when a base station transmits. The OAI UE removes those settings from the first test. Simulation also removes the RF path. Conducted testing then introduces the actual filters, converters, driver and time-sensitive stream without relying on antennas. OTA introduces the remaining environmental variables. If the first mode fails, increasing transmitter power cannot repair its subscriber configuration. If simulation works and conducted reception fails, the hardware path deserves attention before a phone's settings do.

Our three source fixes were found along precisely these boundaries: an RF bandwidth request that was zero, an initial-search buffer described as too short, and a random-access waveform multiplied by the wrong quantity. The fourth failure was configuration: registration worked but no packet session was requested. These are separate faults. A phone might conceal their distinction; the two software logs exposed it.

![Figure 7-1: The same UE procedure in three topologies](images/diagrams/ch07-test-topology.svg)

*Figure 7-1: The core path stays real in every mode. Simulation replaces only the sample path with TCP port 4043. FDD conducted testing has two separate attenuated directions. TDD uses time-separated directions and a reviewed switching arrangement.*

**Before you start.** **IP (Internet Protocol)** supplies packet addresses. The default gNB computer is `$RAN_HOST_IP`, `10.10.0.50`; the optional second computer is `$UE_HOST_IP`, `10.10.0.60`. They can be the same computer for the single-UE simulator test. The **AMF (Access and Mobility Management Function)** manages access and registration, at `$AMF_N2_IP`, `10.10.0.241`. The **UPF (User Plane Function)** forwards subscriber packets; the internet UPF's access address is `$UPF_N3_IP`, `10.10.0.242`. The **SMF (Session Management Function)** controls sessions. A **PDU (Protocol Data Unit) session** connects a UE to a packet data network. A successful registration alone does not establish that connection.

**Steps.**

1. Write the question for this pass: simulated software/core correctness; conducted physical-stream correctness; or OTA link correctness. Use one row of Table 7-1, in that order. For FDD retain both paired frequencies. For TDD retain the common frequency and the configured slot pattern; replacing the backend does not create that pattern.
2. Agree a test window with the core operator before any gNB joins the live AMF. Check the currently attached UEs using Chapter 4 section 4.7. That etiquette applies equally to simulated, conducted and OTA gNBs. Unique simulator IDs prevent impersonating a physical cell but do not prevent core load or subscriber collisions.
3. Keep independent evidence directories for each pass. Do not overwrite a failed run with a corrected result. Raw UE logs are private: the **UICC (Universal Integrated Circuit Card)** is the subscriber-card platform being simulated, and its startup code prints authentication values. Share selected, sanitised copies only.

**Check.** Before executing any modem command, the human can identify the mode, subscriber, two host roles, expected band/duplex tuple, first acceptance gate and permitted stop method. Section 7.9 supplies the same gates for all three passes. No permission to transmit follows from passing a software configuration check.

**If it goes wrong.** A session on the core belongs to an unexpected device → stop this test and resolve identity ownership. A second gNB appears with the physical cell's ID → correct the simulator's identity before reconnecting. A core restart proposed to make an unprovisioned subscriber work → return to Chapter 3's database gate first.

> **With an AI agent.** Give it `lab.env`'s public fields, the selected test mode, this chapter and the failed gate. Allow read-only source inspection and edits in its assigned worktree.
>
> ```text
> Review our software-UE test boundary: simulated, then conducted, then OTA.
> Identify which observation distinguishes software, RF transport and core
> faults. Do not start a modem, query a board or restart a core function.
> Use only sanitised excerpts. Show the first missing gate and its source.
> ```
>
> The human owns core coordination, hardware and the gate output. Give no private SIM values in the prompt.

## 7.2 Prepare the UE host and reserve SIM3

**What we are doing.** We are selecting a computer and, for hardware modes, a second radio. A **USB root hub** is the host-controller root of a USB device tree. Two sockets can share one controller; a second external hub does not automatically supply another controller or more aggregate throughput. **USB (Universal Serial Bus)** carries samples to our bladeRF boards. **CPU (central processing unit)** time must also be available to process them.

**Why.** Chapter 6's one-radio success does not demonstrate that one computer can stream two radios while running both modems. Put the second SDR on a different root controller or use a second **PC (personal computer)** at `$UE_HOST_IP`. The latter is often easier to diagnose: gNB timing failures remain on the RAN computer; UE timing failures remain on the UE computer. An inadequate power supply can still fail on either machine. The recorded OTA run ended when the gNB board disappeared from USB after about 8.5 minutes; it did not prove a durable installation.

**Before you start.** An **ADC (analogue-to-digital converter)** turns received signals into numbers; a **DAC (digital-to-analogue converter)** turns transmit numbers into signals. **Firmware** is code running on the device itself. The UE computer needs Chapter 4's source/build or verified portable runtime, including `nr-uesoftmodem` and the chosen device library. **UHD (USRP Hardware Driver)** is the driver framework for **USRP (Universal Software Radio Peripheral)** radios. **LimeSuite** is the native driver/configuration library for LimeSDR. Chapter 6 documents an interface mismatch in this pin's legacy Lime backend. Frequency coverage is not evidence that this source already builds for Lime.

**Steps.**

1. On every modem host add these lines to `~/lab.env`, then load the file. **Gain** changes signal level; **attenuation** reduces it. Their driver settings are not measured connector power. The UE transmit setting follows the bladeRF/UHD attenuation convention, hence its name. `UE_SDR_ADDRS` is a separate optional UHD device string for the UE, so it cannot accidentally inherit the gNB's Ethernet-radio address:

   ```bash
   # on the RAN host and UE host; put these defaults in ~/lab.env
   : "${UE_RX_GAIN:=35}"
   : "${UE_TX_ATT:=0}"
   : "${UE_SDR_ADDRS:=}"
   export UE_RX_GAIN UE_TX_ATT UE_SDR_ADDRS
   source ~/lab.env
   ```

   You should see:

   ```text
   No output from the assignments.
   ```

   These are defaults for reproducing the OTA example, not safe conducted power settings. Section 7.11 sets separate prepared gains. Keep `$UE_SDR_SERIAL` distinct from `$SDR_SERIAL`. Their distributed `CHANGE_ME` values must be replaced through Chapter 6's idle-board identification procedure. Do not discover serials by probing a board while another process owns it.

2. In simulated mode skip radio discovery completely. For conducted mode, inspect USB topology while the modems are stopped; for OTA use the same check before connecting the antenna arrangement:

   ```bash
   # on each hardware modem host; human inspection, with radios idle
   lsusb -t
   ```

   You should see:

   ```text
   A USB topology tree, with each intended USB 3 radio on a suitable high-speed controller path.
   ```

   This describes the required observation, not a fabricated device listing. Record the actual bus/controller relationship. A `5000M` link indication is useful for a USB 3 radio but is not a throughput or power guarantee. **Ethernet**, a wired packet-link technology, connects the networked USRP models. They need Chapter 6's streaming-network and clock checks.

3. Reserve `$SIM3_IMSI` exclusively for this UE. **IMSI (International Mobile Subscriber Identity)** identifies the subscription. **SIM (Subscriber Identity Module)** is the subscriber identity/authentication application; here its required data is simulated in OAI. Chapter 3 section 3.7 provisioned three separate identities. Use its read-only check again:

   ```bash
   # on the core server; read-only subscription validation
   source ~/lab.env
   python3 "$KIT/book/tools/ch03-check-subscribers.py"
   ```

   You should see the SIM1–SIM3 checks, including:

   ```text
   PASS: SIM3 identity, security structure, slice, two DNNs and N5 PCC
   ```

   This is the earlier helper's success text, not an attached-UE indication. Inside `book/tools/ch03-check-subscribers.py`, the query requires one record and prints only a fixed summary:

   ```text
   require(db.subscribers.countDocuments({imsi: e.imsi}) === 1, e.label + ' unique record');
   print('PASS: ' + e.label + ' identity, security structure, slice, two DNNs and N5 PCC');
   ```

   It checks security-field structure, not secret equality, then the slice, session and policy schema. It runs a read-only `mongosh` query through `kubectl exec`, passing the query over standard input with a 90-second timeout. The short manual equivalent is Chapter 3 section 3.7's private database check; do not dump complete subscriber documents into a terminal used by an agent. Its final `NOT TESTED: SIM key equality, radio attach, user traffic or IMS registration` line deliberately limits the claim. **DNN (Data Network Name)** selects a data service; our first request is `$DNN_INTERNET`, `internet`. **Slice** means the selected logical service grouping. **N5** is the policy interface used later for multimedia, and **PCC (Policy and Charging Control)** describes those stored policy rules. Their database structure is checked here because the shared helper checks the complete Chapter 3 subscription; this test exercises only the internet session.

**Check.** All modes require a readable verified UE runtime and a reserved SIM3 subscription. Conducted and OTA additionally require distinct physical radios and adequate host transport/power. An agent must not infer an idle board from the fact that its process does not appear on a different computer.

**If it goes wrong.** Both radios sit below one loaded controller → move a board to a different controller or use `$UE_HOST_IP`. A second UE removes the phone's existing registration → stop and restore separate identities. The firmware/device check fails → return to Chapter 6; this chapter neither flashes firmware nor works around its failure by weakening a gate.

> **With an AI agent.** Supply a redacted `lsusb -t` listing, build provenance and the subscription checker output. Permit analysis only.
>
> ```text
> Check whether these two SDR paths share a root controller and whether the
> UE runtime matches our pinned OAI build. Do not run discovery, flashing,
> gain changes or a modem. Explain what the topology proves and what remains
> unknown about power and real-time processing. Preserve SIM3 ownership.
> ```
>
> The human verifies cables, power and identity ownership physically and privately.

## 7.3 Derive UE flags for the selected band, then work the examples

**What we are doing.** We are translating the cell worksheet into explicit command arguments. A **band** defines allowed UL/DL frequency ranges and associated radio rules. A **subcarrier** is one frequency component of the waveform. **SCS (subcarrier spacing)** is the separation of adjacent subcarriers. **Numerology**, written μ, gives SCS = 15 × 2^μ kHz. A **PRB (physical resource block)** contains twelve adjacent subcarriers. **RB (resource block)** is the general twelve-subcarrier unit; **CRB (common resource block)** numbers one relative to point A. A **symbol** is one multicarrier waveform interval. **CORESET (Control Resource Set)** is a region allocated to downlink control. **CORESET#0** is the initial such region derived from broadcast parameters. A **channel raster** is the allowed set of carrier-reference positions; the synchronisation raster separately limits SSB-reference positions. **Point A** is the reference origin for the resource grid. An **ARFCN (Absolute Radio Frequency Channel Number)** encodes a reference frequency; **NR-ARFCN** is its NR form. A **raster** is the allowed discrete set of reference positions.

**Why.** `--band` cannot retune an entire cell by itself. The centre, paired offset, resource count, spacing and synchronisation position must agree. The **SSB (Synchronisation Signal Block)** carries synchronisation signals and broadcast information across 240 subcarriers. It contains **PSS (Primary Synchronisation Signal)**, **SSS (Secondary Synchronisation Signal)** and **PBCH (Physical Broadcast Channel)**, which carry initial timing/identity information and the MIB. `--ssb` is its starting subcarrier in the configured UE grid; it is neither its ARFCN nor its beam number. Copying n1's 192 into a different grid is a reproducible way to search the wrong place.

**Before you start.** Use Chapter 5 sections 5.3 and 5.8's method and Chapter 6's complete configuration, not just the comment beside a frequency field. The helper introduced here checks occupied-grid bounds and arithmetic. It does not certify channel raster, nominal channel edges, emissions limits, mixed SSB/data spacings or radio support.

### 7.3.1 The general recipe, including all duplex classes

**Steps.**

1. Look up `$NR_BAND` in `$OAI_DIR/common/utils/nr/nr_common.c`, `nr_bandtable[]`, starting around line 180. Each row contains band, UL minimum/maximum, DL minimum/maximum, ARFCN steps, reference offsets and channel raster; frequencies are in kHz. Multiple rows can describe different rasters for one band. OAI derives duplex from the band: `get_delta_duplex()` supplies the paired spacing and `get_frame_type()` selects TDD for zero spacing, FDD otherwise. Chapter 6 section 6.14 explains the fields and PRACH tables. Its `fix_scc()` in `openair2/GNB_APP/gnb_config.c` discards a leftover TDD block for an FDD band; an inherited block does not make n1 TDD. Use the complete TDD pattern for an unpaired band. Do not select the first numeric field from a similarly numbered LTE configuration.

2. Establish the applicable duplex class before constructing a two-way command. **FR1 (Frequency Range 1)** is the lower NR frequency range, extending through the newer 7.125 GHz allocations. FDD includes low bands such as n8/n28 and our n1; paired offsets can have either sign. TDD includes n41/n77/n78 and shares the frequency between directions. **SDL (supplementary downlink)** bands such as n75/n76 have no UL in their own row. **SUL (supplementary uplink)** bands such as n80–n84 and n86 have no DL. n85, despite sitting among those numbers, has both directions in this table. An SDL/SUL carrier is not an independent two-way standalone cell: use a supported anchor/combination and implementation procedure. The Chapter 7 helper deliberately refuses rows with a missing direction. Chapter 5 section 5.3.5 and Table 5-1 contain the complete source-derived list; we use that list rather than reproduce it here.

3. Apply the same method to shared/unlicensed entries. n46 covers 5150–5925 MHz, n48 covers 3550–3700 MHz, n96 covers 5925–7125 MHz and n102 covers 5925–6425 MHz in this pin. **NR-U** means NR operation in unlicensed spectrum; n46 and the 6 GHz unlicensed examples need access/coexistence rules beyond frequency arithmetic. **CBRS (Citizens Broadband Radio Service)** names the shared-access framework associated with n48 in one jurisdiction. A table entry does not implement every jurisdiction's access procedure or give permission to transmit. The band and power you transmit at must be authorised for your site by your national regulator; get that in writing first. Simulation needs no radiating authorisation.

   > **Not verified in our lab:** Check shared-band coordination and unlicensed access requirements against your applicable TS 38.101-1 release, the modem implementation and your local authorisation.

4. For **FR2 (Frequency Range 2)**, including **mmWave (millimetre-wave)** operation, distinguish the complete family n257–n262 from this pin's implemented list. `nr_bandtable[]` includes n257, n258, n260 and n261; n259 and n262 are absent. Do not fabricate rows for the missing bands. Data SCS of 120 kHz is μ = 3; SSB configurations can use 120 or 240 kHz, with different positioning rules. This chapter's n257 example uses matching 120 kHz spacings. An absent band or unsupported numerology needs an upstream/source support review, even in simulation.

   > **Not verified in our lab:** Check n259 and n262 against the TS 38.101-2 release you follow and confirm implementation support in your OAI build.

5. Derive the numbers in this order, with the band as the input, before substituting examples:

   ```text
   SCS_Hz = 15000 × 2^NUMEROLOGY
   occupied_grid_Hz = N_PRB × 12 × SCS_Hz
   DL centre = DL point-A frequency + occupied_grid_Hz / 2
   UL centre = UL point-A frequency + UL occupied_grid_Hz / 2
   UL_OFFSET_HZ = UL centre − DL centre
   SSB lower edge = SS_REF − 120 × SSB_SCS_Hz
   --ssb = (SSB lower edge − DL point-A frequency) / SCS_Hz
   ```

   These formulae assume the examples' zero carrier offset and equal UL/DL grid widths. The helper also assumes equal SSB/data SCS. `SS_REF` is the frequency encoded by `absoluteFrequencySSB`. For mixed spacings use Chapter 5's reference units and OAI's `get_ssb_offset_to_pointA()` in `common/utils/nr/nr_common.c` and `nr_get_ssb_start_sc()` in `openair1/PHY/nr_phy_common/src/nr_phy_common.c`, around line 492. A fractional result is a disagreement to investigate, not a value to round away. Check that all 240 SSB subcarriers fit.

   **GSCN (Global Synchronisation Channel Number)** identifies a synchronisation-raster point. It is separate from NR-ARFCN. Below 3 GHz, the ARFCN conversion is 5 kHz × N; from 3 GHz, 3 GHz + 15 kHz × (N − 600000); from N = 2016667, 24.25008 GHz + 60 kHz × (N − 2016667). These are the in-tree global conversion regions. Band-specific channel/synchronisation raster checks still apply after conversion.

6. Use the resulting variables in the common UE command. The mode-specific suffix comes from Table 7-1 and sections 7.10–7.12:

   ```bash
   # on the UE host; recipe inspection only, do not execute this incomplete-mode example
   printf '%s\n' "-r $N_PRB --numerology $NUMEROLOGY --band $NR_BAND -C $DL_FREQ_HZ --CO $UL_OFFSET_HZ --ssb $RFSIM_SSB_START"
   ```

   You should see, with the unchanged lab defaults:

   ```text
   -r 52 --numerology 0 --band 1 -C 2164850000 --CO -190000000 --ssb 192
   ```

   `-O` chooses the UE configuration, including subscriber and session. `-r 52` means 52 PRBs, not 52 MHz. `--numerology 0` means 15 kHz. `--band` selects the operating-band interpretation. `-C` is the DL carrier centre in hertz; `--CO` is signed UL-minus-DL hertz. `--ssb` supplies the derived starting subcarrier. `--ue-fo-compensation` enables initial **frequency-offset compensation**, correction of the transmitter/receiver oscillator mismatch. `--cont-fo-comp 1` continues that correction digitally. Source `executables/nr-ue.c`, around lines 238–242, chooses `UE->freq_offset` when this flag is set; otherwise it calls `nrue_ru_set_freq()`. The recorded bladeRF retune stalled the stream, fault R7. Keep both flags for our hardware procedure. Simulation retains them for command consistency; it does not prove a real oscillator or retune works.

   `--ue-rxgain` is the UE receiver gain request, not gNB gain. `--ue-txgain` follows the driver's transmit-setting convention. For bladeRF/UHD it behaves as an attenuation from maximum gain; do not assume that convention for a repaired Lime driver. `--usrp-args` is a historical option name that fills `sdr_addrs`, even when the backend is bladeRF. The selected device library determines its parser. Use `"*:serial=$UE_SDR_SERIAL"` for bladeRF, `"serial=$UE_SDR_SERIAL"` for a USB UHD board. For Ethernet UHD use a complete reviewed device argument string from Chapter 6; serial discovery/control reachability and sample-network reachability are separate gates. The command generator uses `${UE_SDR_ADDRS:-serial=${UE_SDR_SERIAL:?}}` for UHD. Populate `UE_SDR_ADDRS` privately with Chapter 6's discovered device argument string when an Ethernet model needs address/master-clock parameters. `SDR_ADDRS` remains the gNB selector. Do not copy one radio's address into both roles. The generated hardware pair assumes the same selected family; a mixed-family pair needs the separately commissioned backend and reviewed selector on each host.

   For Lime, this source calls `LMS_GetDeviceList()` then `LMS_Open(&lms_device,list[0],NULL)` in `radio/LMSSDR/lms_lib.cpp`, around lines 166–175. It does not select a board from `--usrp-args`. There is no honest Lime serial-selector flag to invent. After Chapter 6's source migration and hardware commissioning, connect only the intended Lime to the UE PC and use `--rf-config-file "$LIME_RF_CONFIG"`; keep device selection limitations explicit. Our helper withholds Lime hardware launch files. The simulator works independently of any of these hardware families.

### 7.3.2 Worked grids: low FDD, n1, n78 and n257

Chapter 5 section 5.8.7 supplies a low-band FDD example in n28. Using its selected GSCN 1952 row, DL centre is 780.50 MHz, UL centre 725.50 MHz, DL point A 775.82 MHz and SS_REF 781.25 MHz. The paired offset is 725.50 − 780.50 = −55 MHz. With 52 PRBs at 15 kHz, SSB lower edge = 781.25 − 1.80 = 779.45 MHz; start = (779.45 − 775.82)/0.015 = 242. The resulting recipe is `--band 28 --numerology 0 -r 52 -C 780500000 --CO -55000000 --ssb 242`. This is a planner row, not a runnable standalone command: first generate the complete n28 gNB file with the chosen control/access fields, make its twin, and take the final flags from its log. Its FDD pairing requires two protected paths in conducted mode and antennas covering both ranges in OTA. Unlike n78 TDD, n28 has no shared-frequency slot pattern.

> **Not verified in our lab:** Confirm the n28 plan in rfsim before commissioning a cabled or over-the-air cell.

For our n1 FDD example, DL point A is 432034 × 5 kHz = 2160.17 MHz. The 52 × 12 × 15 kHz grid occupies 9.36 MHz, within the nominal 10 MHz channel. Centre = 2160.17 + 4.68 = 2164.85 MHz. UL = 2164.85 − 190 = 1974.85 MHz. SS_REF = 432970 × 5 kHz = 2164.85 MHz; SSB lower edge = 2163.05 MHz; start = (2163.05 − 2160.17)/0.015 = 192. Thus `-C "$DL_FREQ_HZ" --CO "$UL_OFFSET_HZ"` derives the two frequencies rather than embedding an earlier run's channel. Chapter 5 section 5.3.1 identifies that historical centre as off n1's 100 kHz channel raster. It remains the recorded kit example, not a compliant recommendation. Section 5.8.6 gives the resolved alternative: DL centre 2164.80 MHz, UL 1974.80 MHz, SSB ARFCN 432990, DL point A 432024, UL point A 394024, CORESET#0 index 7 and `--ssb 202`. Its arithmetic is (2164.95 − 1.80 − 2160.12)/0.015 = 202. Chapters 5 and 6 record that exact tuple reaching SIB1, RA success and RRCSetup on loopback rfsim with no core. Use whichever complete tuple your Chapter 6 file actually contains; never combine its 2164.80 MHz centre with historical 192. The simulator, conducted and OTA passes must use the same chosen tuple.

For the n78 reference used in section 7.10, μ = 1, 106 PRBs and point A ARFCN 640008 give point A = 3600.12 MHz. Grid width = 106 × 12 × 30 kHz = 38.16 MHz. Centre = 3619.20 MHz. SSB ARFCN 641280 also gives SS_REF = 3619.20 MHz. SSB lower edge = 3615.60 MHz; start = (3615.60 − 3600.12)/0.030 = 516. UL and DL centres are equal, so `--CO 0`. This is a nominal 40 MHz reference, not Chapter 5 section 5.8.4's narrower 24-PRB/10 MHz arithmetic example. Both use the same derivation; their values cannot be mixed. The n78 command is `--band 78 --numerology 1 -r 106 -C 3619200000 --CO 0 --ssb 516`.

For n257, the actual 66-PRB rfsim file in this checkout is `$OAI_DIR/ci-scripts/conf_files/gnb.sa.band257.u3.66prb.rfsim.conf`. Use that exact CI path for section 7.10; no same-named file exists under `targets/PROJECTS/GENERIC-NR-5GC/CONF/` in this checkout. **CI (continuous integration)** names the automated test area containing it. Its point A is 2077963, SS_REF is 2078299 and μ = 3. Point A = 24250.08 + (2077963 − 2016667) × 0.060 = 27927.84 MHz. Grid width = 66 × 12 × 120 kHz = 95.04 MHz, nominally 100 MHz. Centre = 27975.36 MHz. SS_REF = 27948.00 MHz; SSB lower edge = 27933.60 MHz; start = (27933.60 − 27927.84)/0.120 = 48. Therefore use `--band 257 --numerology 3 -r 66 -C 27975360000 --CO 0 --ssb 48 --rfsim`. Its stale “27.900 GHz” comment is not the arithmetic source. No mmWave hardware is involved.

For another mid-band TDD example, Chapter 5 section 5.8.8 reproduces n41 at DL/UL centre 2593.35 MHz, point A 2574.27 MHz, 106 PRBs and 30 kHz. Its SSB is centred: (2593.35 − 3.60 − 2574.27)/0.030 = 516. Its recipe is `--band 41 --numerology 1 -r 106 -C 2593350000 --CO 0 --ssb 516`. The OAI n41 reference uses a different TDD period from n78's; preserve the complete pattern from Chapter 6 section 6.14 rather than copying n78 timing because the SSB start happens to match.

> **Not verified in our lab:** Confirm n41 initial access in rfsim using the complete n41 reference configuration.

Other upstream starting points include `gnb.sa.band41.fr1.106PRB.usrpb210.conf`, the band66 25/106-PRB FDD references and band77 references in the same configuration directory. Choose a complete supported tuple rather than substituting a band number. **NTN (Non-Terrestrial Network)** means an access network involving satellites or other non-ground platforms. OAI supplies `gnb.sa.band254.ntn.mu1.24prb.rfsim.conf`, `gnb.sa.band255.ntn.mu0.25prb.rfsim.conf` and `gnb.sa.band256.ntn.mu0.25prb.rfsim.conf` there. They need propagation-delay, Doppler and timing treatment beyond this terrestrial procedure; an NTN band entry is not a satellite self-test. **Doppler** is frequency shift caused by relative motion.

### 7.3.3 Radio reach is an intersection, not a band flag

A bladeRF 1 x40 is approximately 300 MHz–3.8 GHz; it can reach n8/n28/n1, n41, n48 and n78 frequencies, and only the below-3.8-GHz portion of n77. It cannot reach n46 or the 6 GHz bands. A bladeRF 2.0 micro is specified approximately 47 MHz–6 GHz; B200/B210/B205mini are approximately 70 MHz–6 GHz. They can tune n46 and a small low-frequency portion of n96/n102, but cannot cover a complete channel above their upper limit merely because its band begins below it. LimeSDR USB reaches approximately 3.8 GHz and has the same upper-band tuning restrictions as the older bladeRF; LimeSDR Mini reaches approximately 3.5 GHz, so it cannot reach our 3.6192 GHz n78 reference at all. Both have the separate backend limitation. These are tuner spans: the original bladeRF 1 has approximately 28 MHz instantaneous bandwidth, so the 106-PRB/40 MHz n78 reference cannot fit it even though its centre is tunable. The 56 MHz bladeRF 2/B2xx class can encompass that channel in frequency, subject to sustainable transport and TDD timing. Use Chapter 6 Tables 6-14 and 6-15 for the complete rate/width/duplex intersection. N310 reaches approximately 6 GHz; X300/X310 coverage depends on the installed daughterboard, so the chassis name is insufficient. X410 reaches approximately 7.2 GHz and can cover the table's FR1 upper range, subject to daughterboard mode, usable bandwidth and driver support. RX-only survey devices and half-duplex radios are not substitutes for a commissioned two-way UE.

> **Not verified in our lab:** Check both tuning edges, usable channel width and margins against the vendor datasheet for the exact board, daughterboard and revision.

None of those bare sub-8-GHz radios tunes directly to n257–n262. FR2 hardware needs an external up/down-converter or a dedicated FR2 radio unit, appropriate phased-array antennas and **beam management**, selection/tracking of directional antenna coverage. The X410-labelled `targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band257.u3.32prb.usrpx410.conf` is a real hardware-chain reference, not proof of a native 28 GHz X410 tuner. Read `$OAI_DIR/doc/analog_beamforming.md`: it documents scheduler constraints, beam indices and partial split-mode support; the RU implementation remains work in progress. **Beamforming** combines antenna signals to shape direction. Simulation can exercise sample/protocol behaviour without proving that hardware chain.

An **O-RAN (Open Radio Access Network)** **O-RU (O-RAN radio unit)** at **split 7.2x**, a boundary within the PHY, changes the gNB transport but does not turn the UE into an O-RU. Chapter 6 section 6.16 owns that procedure. Its **fronthaul**, the link between distributed processing and the radio, needs **PTP (Precision Time Protocol)** timing on the **S-plane (synchronisation plane)**; **DPDK (Data Plane Development Kit)** packet processing on suitable **NICs (network interface controllers)**; and **isolated CPU cores**, reserved processors kept clear of unrelated work. The **C-plane (control plane)** describes radio resources, the **U-plane (user plane)** carries radio data and the **M-plane (management plane)** provisions the unit. **Precoding** maps transmit streams to antenna signals. OAI supports **Category A** here, the O-RU category whose precoding remains on the distributed-processing side. We have not run that hardware. Its n77 twin reached RRCSetup in rfsim; the physical O-RU still needs its own timing/transport gates. The second SDR UE follows this chapter's same simulated, conducted and OTA gates, using the O-RU's actual band and the gNB log. Do not give an O-RU a USB/USRP command; keep Chapter 6's launcher for that gNB. We never ran FR2 hardware; the n257 rfsim radio-access result is recorded in section 6.15.3.

**Check.** Compare band, μ, PRBs, centre, signed offset, SSB start and the complete gNB fields. For simulated mode require the rfsim initial-access gates; for conducted require both safe power budgets plus those gates; for OTA require the surveyed/authorised channel plus those gates. The `Command line parameters for OAI UE:` message emitted by `openair1/SCHED_NR/phy_procedures_nr_gNB.c`, around lines 126–145, is the authority for the executed waveform flags. Derivation checks that message rather than replacing it. In this inspected source the format omits `--band`; the retained Chapter 6 build excerpts include it. Always supply the actual configured band explicitly. The helper accepts either format, checking a printed band or filling an absent one from the prepared file. Its FDD form includes `--CO`; its same-frequency TDD form omits it, equivalent here to our explicit `--CO 0`.

**If it goes wrong.** Wrong SSB start → derive from actual fields, including SSB SCS. TDD with a non-zero paired offset → correct the entire TDD tuple. SDL/SUL alone → choose a supported anchor procedure. n259/n262 absent → stop at source support, not “try” a neighbouring band. An SDR tunes near a band edge → check both nominal edges and occupied bandwidth before accepting it.

> **With an AI agent.** Supply the public worksheet, `nr_bandtable[]`, conversion functions and selected complete reference. Allow offline arithmetic and proposed diffs.
>
> ```text
> Derive this band's UE flags from the actual gNB grid. Show centre, signed
> UL offset, SSB lower edge and starting subcarrier with units. Distinguish
> FDD, TDD, SDL/SUL and unsupported bands. Quote the source fields, flag
> parser and hardware reach limitation. Do not start a modem or retune RF.
> ```
>
> The human resolves standards/licensing questions and verifies the actual run gates. The Chapter 6 loopback results are limited to RRCSetup; a newly prepared file needs its own run.

## 7.4 Write the subscriber and mandatory PDU-session configuration

**What we are doing.** We are giving the UE its simulated **UICC (Universal Integrated Circuit Card)** data and an explicit packet-session request. **K**, also called Ki, is the long-term authentication key; **OPc** is the subscriber-specific derived operator authentication value. The UICC's **AMF (Authentication Management Field)** is a two-byte authentication input, distinct from the core function also abbreviated AMF. **S-NSSAI (Single Network Slice Selection Assistance Information)** selects a slice through **SST (Slice/Service Type)** and **SD (Slice Differentiator)**. **Authentication** checks the subscriber's identity through the key-based exchange. All values come from `lab.env` and must match Chapter 3's subscription.

**Why.** `ran/config/ue/` contains examples with the SIM3 identity and placeholders for K and OPc. The helper below inserts the lab values and prepares the appropriate RF settings. More subtly, after our waveform fixes the UE registered but logged:

```text
[SIM]    no PDU sessions to request configured
```

This is a real excerpt from `ue_1851_prachfix.log`. A connection icon or registration acceptance would have hidden that missing request. A PDU-session list repairs configuration; it is not a fourth C-source patch.

**Before you start.** Pass section 7.2's subscription check. For simulated mode a private config is sufficient. For conducted and OTA, prepare the same subscriber block before any hardware starts. The FDD/TDD difference belongs to the cell/grid and access timing, not the subscriber's authentication key or DNN.

**Steps.**

1. Read the four examples as schemas. `laptop-nrue-bladerf-00101.conf.example` and `laptop-nrue-bladerf-641.conf.example` both contain only `uicc0`: the first is the test-PLMN variant, the second a historical identity variant. Their header comments are not consistently updated; derive the network from the actual configured subscription, not the comment. Do not copy their identities or placeholder key text. `laptop-nrue-uicc.conf.example` adds position, worker threads, simulator and channel models. `laptop-nrue2-uicc.conf.example` is a second historical subscriber/slice variant; its different SD is not our book's slice.
2. Use this complete schema, rendered by the helper rather than pasted with literal dollar signs into a libconfig file. **Libconfig** is the structured configuration syntax OAI reads here. Quoted strings, semicolons, braces and list parentheses are meaningful:

   ```ini
   uicc0 = {
     imsi = "${SIM3_IMSI}";
     key = "${SIM_K}";
     opc = "${SIM_OPC}";
     amf = "${SIM_AMF}";
     pdu_sessions = ({
       id = 1;
       type = "IPv4";
       dnn = "${DNN_INTERNET}";
       nssai_sst = ${SST};
       nssai_sd = 0x${SD};
     });
   };
   ```

   This is a field-mapping illustration, not a shell expansion mechanism in OAI. `uicc0` is the first UE's subscriber group. `imsi` is a quoted string so its initial zeroes survive. `key`/`opc` are hexadecimal authentication inputs, not keys to regenerate independently on each end. `amf` supplies `$SIM_AMF`, not an AMF IP address. `pdu_sessions` is a list; `({ ... })` contains one group. `id = 1` names this session within the UE; it is unrelated to the IMSI's final digits. `type = "IPv4"` requests Internet Protocol version 4. `dnn` requests `internet`. `nssai_sst` is numeric. `0x${SD}` tells the configuration parser to interpret the six hexadecimal digits as a number. SD `000001` becomes numeric 1, not a different slice. The final semicolon closes the assignment.

   Do not replace this list with top-level legacy `dnn`/`nssai_*` fields. `openair3/UICC/usim_interface.c`, `checkUicc()`, lines 113–131, reads the explicit list, supports a legacy fallback only for its negative return case, and treats a zero count as no requested sessions. `openair3/NAS/NR_UE/nr_nas_msg.c` logs the zero-session warning after registration, then iterates configured requests. This explains how registration can pass without `oaitun_ue1` ever appearing.

3. Understand every remaining example line before reusing it. `position0.x/y/z` are Cartesian position coordinates used by position-dependent simulation/NTN paths; they are not the RAN host's IP or mandatory terrestrial authentication settings. `thread-pool` is a list of worker placement requests; `-1` entries leave those workers unpinned. It does not promise spare CPU capacity. `rfsimulator.serveraddr` chooses the sample peer, not the AMF. Loopback `127.0.0.1` means the current host; it fails as a remote gNB address on `$UE_HOST_IP`.

   The historical `channelmod.max_chan = 10` limits configured channel descriptors. `modellist` names the selected list, whose group must exist. `model_name` selects a directional connection; `type = "AWGN"` selects **AWGN (Additive White Gaussian Noise)**, random noise without the multipath fading of a more elaborate channel. `ploss_dB` sets the model path-loss parameter; `noise_power_dB` sets noise in simulator units, not receiver dBm. `forgetfact` controls channel memory, `offset` the channel sample offset, and `ds_tdl` the delay-spread parameter for a **TDL (tapped delay line)** multipath model. Zero offsets/spread leave those impairments absent. DL's model is applied in the receiving UE; UL's in the receiving gNB. The examples' historical noise/path values are not a calibrated link budget.

4. Reuse Chapter 6 section 6.13.1's twin of the actual rendered cell. If it does not exist, return to that section to create it with `ch06-adapt-reference.py --mode rfsim`. Do not substitute a generic simulator cell. Prepare new private files without launching anything:

   ```bash
   # on the RAN host; offline file preparation only
   source ~/lab.env
   umask 077
   test -r "$HOME/ch06-twin/gnb.conf"
   python3 "$KIT/book/tools/ch06-adapt-reference.py" --check-only "$HOME/ch06-twin/gnb.conf"
   python3 "$KIT/book/tools/ch07-prepare.py" "$HOME/ch07-sim" --mode simulated \
     --gnb-source "$HOME/ch06-twin/gnb.conf"
   stat -c '%a %n' "$HOME/ch07-sim" "$HOME/ch07-sim/ue-sim3.conf"
   cat "$HOME/ch07-sim/cell.json"
   ```

   You should see Chapter 6's grid check followed by, for the historical n1 defaults:

   ```text
   PASS: simulated files prepared; band n1, mu 0, PRB 52, SSB start 192; nothing started
   NEXT: start only the reviewed gNB; use --ue-from-log before starting a UE
   ```

   The compliant n1 tuple prints SSB start 202 instead. The permission lines must show 700 for the directory and 600 for the file. The manifest contains the public waveform tuple, mode, source path, model-noise value and `"validation": "prepared from source; no modem run"`; it contains no authentication values. **JSON (JavaScript Object Notation)** is that named-field text format. Do not mark a manifest as a run result. The helper refuses an existing destination, malformed inputs, colliding subscriber identities, missing band directions and inconsistent grids. A failed preparation can leave an incomplete new directory: retain it for diagnosis and choose a new directory for the corrected attempt.

   Inside `book/tools/ch07-prepare.py`, `need()` reads exported values without printing them. `number()` preserves decimal leading-zero inputs and recognises hexadecimal `0x` inputs. `ch06_module()` imports the existing Chapter 6 helper, which in turn uses Chapter 5's exact-fraction ARFCN conversion and band-table parser. **Exact fractions** preserve integer frequency arithmetic without floating-point rounding. `cell_tuple()` checks equal UL/DL widths and spacings, zero carrier offsets and equal SSB/data SCS for this procedure; mixed grids need an explicit extension/review. Its important lines are:

   ```python
   dl = bm.arfcn_to_khz(pa) * 1000 + width // 2
   ul = bm.arfcn_to_khz(ulpa) * 1000 + width // 2
   start = (ssref - 120 * scs - bm.arfcn_to_khz(pa) * 1000) / scs
   text = module.replace_block(text, 'rfsimulator', simulator_block('server', True))
   text += channels(args.noise)
   ```

   The first three lines derive the tuple in section 7.3; fractional results fail instead of being rounded. The last two operate only in simulated mode: they enable the indexed simulator list and add named AWGN descriptors. The twin's band, PRBs, numerology, point A, SSB and TDD pattern remain unchanged. Chapter 6's helper already supplied `$RFSIM_GNB_ID`/`$RFSIM_NR_CELL_ID`, the book's core destination and local binds and removed optional E2 settings. **PLMN (Public Land Mobile Network)** combines **MCC (Mobile Country Code)** and **MNC (Mobile Network Code)**; **TAC (Tracking Area Code)** identifies the tracking area; **PCI (Physical Cell Identity)** labels the physical cell. The private configuration must retain these Chapter 3/6 identities, including two-digit MNC length. **E2** is the later radio-controller interface from Chapter 10; this self-test needs no controller.

   For simulated mode the helper requires a supplied twin; for conducted and OTA it copies `$GNB_CONF`. It validates expected gNB/cell IDs and direct-LAN binds. It writes `ue-sim3.conf`, `ue-sim1.conf`, `ue-sim2.conf`, a public manifest and `gnb-command.sh`. **LAN (local area network)** is the direct lab subnet. No UE command file is written until the gNB has printed its authoritative UE flags. Section 7.10 performs that second operation. The extra subscriber files permit the later multi-UE test; they do not grant permission to compete with live phones.

   `write_new()` uses `path.open('x')`, refusing to overwrite; `main()` sets `os.umask(0o077)`. Launch files use shell **noclobber**, the setting that refuses to replace an existing log. They run the absolute binary under `$OAI_BUILD` but first change into a new private `gnb-work` or `ue-simN-work` directory. This matters: `executables/nr-ue.c`, `nrL1_UE_stats_thread()`, writes `nrL1_UE_stats-0.log` in the current directory. A read-only working directory can fail even when the binary is executable. The wrapper adds `--loader.shlibpath "$OAI_BUILD"`, the source-defined `loader` group's module search path from `common/utils/load_module_shlib.h`, `LOADER_PARAMS_DESC`. This keeps dynamically loaded radio/transform modules associated with the reviewed build. Chapter 4's native/portable dependency checks still apply; never copy only the executable to another PC.

   The short manual equivalent is to copy the Chapter 6 twin into a fresh private directory, replace only its `rfsimulator` list as shown in section 7.10, append the named channel list and write the `uicc0` block above. Use the complete physical file for the other modes and override only approved gains/device selectors. Do not hand-create a second version of the cell's radio grid.

5. For a visual subscriber cross-check, reuse Chapter 3's existing WebUI access route. With the workstation's Chapter 2 API tunnel running, open a separate terminal:

   ```bash
   # on your workstation; leave this read-only viewing route open
   source ~/lab.env
   kubectl --kubeconfig "$HOME/.kube/ch02-lab" -n open5gs port-forward \
     --address 127.0.0.1 svc/open5gs-webui 9999:9999
   ```

   You should see:

   ```text
   Forwarding from 127.0.0.1:9999 -> 9999
   ```

   Open `http://127.0.0.1:9999`, sign in with the administrator credentials already changed in Chapter 3 section 3.6, and select Subscriber. Use Chapter 3's account procedure before entering private material. No new account/password operation is introduced here. View SIM3 alongside SIM1/SIM2; do not edit or delete a live subscription to make this check pass. Stop the local forwarding terminal with Ctrl-C afterwards. This administrative view is identical for simulated, conducted and OTA tests and does not show a successful attach.

![Figure 7-2: Subscriber administration login](images/screens/ch03-webui-login.png)

*Figure 7-2: The subscriber administration login. Use the workstation loopback forwarding route, keeping administrative access off the lab-wide listening address.*

![Figure 7-3: Three separate test identities](images/screens/ch03-webui-subscriber-list.png)

*Figure 7-3: The subscriber list with SIM1, SIM2 and SIM3. A database record permits authentication; section 7.9's logs and packets prove actual service.*

**Check.** Check the session structure privately without dumping its file:

```bash
# on the RAN host; same check applies to each prepared mode directory
python3 - <<'PY'
import os
from pathlib import Path
p = Path.home() / 'ch07-sim' / 'ue-sim3.conf'
s = p.read_text()
for name in ('SIM3_IMSI', 'SIM_K', 'SIM_OPC', 'SIM_AMF', 'DNN_INTERNET'):
    assert os.environ[name] in s, 'STOP: private input mismatch'
assert 'pdu_sessions = ({' in s
assert 'nssai_sd = 0x' + os.environ['SD'] in s
assert p.stat().st_mode & 0o777 == 0o600
print('PASS: SIM3 and explicit internet session agree; credentials not displayed')
PY
```

You should see:

```text
PASS: SIM3 and explicit internet session agree; credentials not displayed
```

For conducted and OTA substitute `ch07-cabled` or `ch07-ota` in that check after preparing them. The real core subscription must still match; a renderer cannot prove it by comparing its own input with its output.

**If it goes wrong.** Zero-session warning → check `-O` points at the new file and its non-empty list. Wrong slice → compare UE, subscriber, gNB, AMF and SMF. Missing exported value → load/export `lab.env`; do not hard-code another lab's field. A log-sharing request includes the startup UICC line → make an allowlisted excerpt first, because `init_uicc()` prints IMSI, Ki and OPc even at normal information logging.

> **With an AI agent.** Give it the examples and renderer source, public slice/DNN values and the fixed PASS/STOP output. Keep private files local.
>
> ```text
> Explain each UICC and PDU-session field against checkUicc() and the NAS
> request loop. Review this renderer without displaying its generated UE
> files or authentication material. Show the structural gate and explain
> why registration can succeed with zero requested sessions. Start nothing.
> ```
>
> The human checks private values against the database and accepts the configuration gate.

## 7.5 Patch one: initialise the UE RF bandwidth

**What we are doing.** We are reviewing `ran/oai/patches/nrue-rf-bandwidth.patch`. **Sample rate** counts complex waveform samples per second; **RF filter bandwidth** is the passband requested in the radio. They are different settings. **I/Q (in-phase and quadrature)** names the two components of each complex sample. **Msps** means millions of complex sample pairs per second.

**Why.** In the unpatched UE, `nrue_init_openair0()` first zeroed `openair0_cfg` and set its sample rate, but never supplied `tx_bw`/`rx_bw`. The bladeRF driver received zero and clamped it to its minimum. The actual early capture `ue_1815.log` contains:

```text
Clamping bandwidth to 1500000 Hz
[HW]     Set RX0 bandwidth 0 (is 1500000)
[HW]     Set TX0 bandwidth 0 (is 1500000)
```

A 1.5 MHz analogue passband cannot carry our complete 10 MHz channel. More gain does not widen it. The problem belongs before synchronisation, not after subscriber authentication.

**Before you start.** Chapter 4's snapshot may already contain the patch. Do not apply it twice. All three modes use the reviewed source, but this patch's filter-clamp symptom is hardware-only: rfsim does not configure a bladeRF filter. It matters to both FDD and TDD hardware when their chosen backend consumes these fields.

**Steps.**

1. Locate `$OAI_DIR/executables/nr-ue-ru.c`, function `nrue_init_openair0()`, current lines 285–365. Search for `cfg->sample_rate`. The exact patch inserts the following hunk after the existing assignment; current inserted lines are 318–325:

   ```diff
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
   ```

   The following unchanged branch selects `duplex_mode_TDD` or `duplex_mode_FDD`. We are not changing duplex by adding this helper. `get_samplerate_and_bw()` is defined in `common/utils/nr/nr_common.c`, around line 740. Its μ=0/52-PRB case supplies 15.36 million samples/s and 10 MHz TX/RX bandwidth. The already-computed frame sample rate stays authoritative; `unused_sample_rate` receives the helper's extra output without overwriting it. `numerology_index`, `N_RB_DL` and `threequarter_fs` select the relevant case. The last two pointers receive the filter widths. Do not substitute the sample rate for those widths.

2. Review both consumers. `radio/BLADERF/bladerf_lib.c`, `configure_channel()`, lines 340–352, calls `bladerf_set_sample_rate()` and `bladerf_set_bandwidth()` independently. `device_init()` passes `openair0_cfg->rx_bw`/`tx_bw` to that configuration. By contrast, `radio/USRP/usrp_lib.cpp` sets defaults in its device/sample-rate branches; the 15.36 Msps branch around lines 1326–1331 assigns 20 MHz TX/RX bandwidth before the later `set_*_bandwidth()` calls. That explains why this exact clamp did not necessarily appear with USRP. It does not make zero initialisation correct for every other backend. Lime's legacy driver also replaces widths for supported sample rates, including 15.36 MHz in its 15.36 Msps case. Verify the actual branch after any Lime source migration.

3. Apply or recognise the patch through section 7.8, then rebuild `nr-uesoftmodem`. The same workflow applies in simulated, conducted and OTA modes; only hardware can exercise the analogue filter request. For n78, the bandwidth helper's μ=1/106-PRB branch requests 40 MHz filters and 61.44 Msps without three-quarter sampling. Band reach, sample transport and TDD switching must all support that wider tuple.

**Check.** The reverse-application/source gate in section 7.8 must pass. In simulated mode retain “hardware filter untested” in the result. In conducted and OTA inspect the actual driver's requested and returned bandwidth lines: for the bladeRF n1 tuple the request must be 10000000, with an appropriate supported returned value, not zero clamped to 1500000. The post-fix `ue_1825_g40_phydebug.log` contains the real lines below. Record your driver's actual returned width; another model can return a supported nearby setting.

```text
[HW]     Set RX0 bandwidth 10000000 (is 10000000)
[HW]     Set TX0 bandwidth 10000000 (is 10000000)
```

Also pass synchronisation and packets, because filter initialisation alone proves neither.

**If it goes wrong.** Request still zero → stale executable, wrong build directory or patch absent. Correct request but wrong returned filter → driver/model capability or coercion, not the UICC key. USRP succeeds before this patch → explain its defaults; do not infer that the bladeRF symptom was imaginary.

> **With an AI agent.** Provide this patch, the named caller/helper/driver source and the build gate. Permit a proposed worktree diff.
>
> ```text
> Trace rx_bw and tx_bw from nrue_init_openair0() to the chosen backend.
> Explain each inserted argument and distinguish sample rate from filter
> width. Check patch state before proposing an edit. Do not build/deploy or
> open hardware without review. Show source and reverse-apply gate output.
> ```
>
> The human reviews the diff before building and verifies returned hardware widths later.

## 7.6 Patch two: allow an SSB to cross a buffered frame edge

**What we are doing.** We are reviewing `ran/oai/patches/nrue-ssb-frame-edge.patch`. A **radio frame** is a 10 ms NR timing interval. A **buffer** stores received samples; its allocated length and the length advertised to a search routine must agree.

**Why.** `nr_scan_ssb()` searches buffered frames. Its old search descriptor advertised only one frame even when the next frame was available. `nr_search_ssb_common()` therefore rejected a four-symbol SSB extending past that advertised boundary. The real debug capture `ue_1837_edgefix_dbg.log` contains:

```text
[PHY]    SSB extends beyond buffer boundary (sync_pos 150832, ssb_offset 150760, buffer_size 153600)
```

For our 15.36 Msps tuple, 153600 samples are one 10 ms frame. That boundary is a software-search boundary, not a band edge. Moving RF frequency cannot repair a false description of buffered memory.

**Before you start.** Do not remove the boundary check. It protects against reading outside valid samples. In simulated, conducted and OTA modes, this shared synchronisation routine can be reached. FDD/TDD have different signal/timing arrangements, but neither permits a search beyond actually available data.

**Steps.**

1. Open `$OAI_DIR/openair1/PHY/NR_UE_TRANSPORT/nr_initial_sync.c`, `nr_scan_ssb()`, current lines 281–346. Inside the `nr_ssb_search_params_t` initialiser at lines 322–327, replace exactly:

   ```diff
            .frame_parms = fp,
            .rxdata = rxdata,
   -        .rxdata_size = fp->samples_per_frame,
   +        // an SSB near the end of this frame may run on into the next buffered frame
   +        .rxdata_size = (ssbInfo->nFrames - frame_id) * fp->samples_per_frame,
            .ssb_start_subcarrier = ssbInfo->gscnInfo.ssbFirstSC,
   ```

   `nFrames` is the number of buffered frames supplied for this search; `frame_id` is the frame currently being considered. Their difference is the remaining number. Multiplication by `samples_per_frame` expresses the available length in samples. For two frames at frame 0 this advertises two frames; at frame 1 only one remains. With a one-frame caller it remains one frame. The changed comment explains the boundary case; it does not allocate extra memory.

2. Read the consumer at `nr_search_ssb_common()`, around lines 217–226. It checks `ssb_offset + NR_N_SYMBOLS_SSB * (fp->ofdm_symbol_size + fp->nb_prefix_samples) >= params->rxdata_size` and returns false with the quoted message when the block does not fit. **OFDM (Orthogonal Frequency Division Multiplexing)** is the multicarrier waveform; a **cyclic prefix** repeats part of a symbol to support reception in delayed channels. Their lengths explain the samples required by four SSB symbols.
3. Check mode relevance from callers, not from the comment saying “simulation tools”. `executables/nr-ue.c`, `UE_synch()`, around line 228, calls `nr_initial_sync(..., UE, 2, ...)`; that call is not excluded by `--rfsim`. Thus a software UE using rfsim can take the two-frame path. Separate PHY simulation tools may use one frame, where the new expression reduces to the old length. Keep the fix in all three modes and test boundary placement deliberately if making a regression claim.

**Check.** Apply/recognise and rebuild through section 7.8. In simulation require initial synchronisation; explicitly record whether a frame-edge case was exercised. In conducted and OTA require the same gate with a continuous sample stream. Absence of one debug warning during an easy run does not prove that every boundary condition was exercised.

**If it goes wrong.** Repeated boundary rejections after rebuilding → verify buffer count, search frame and actual placement before extending lengths further. Failure only with a different SCS → inspect the symbol/prefix geometry and actual allocation. Never replace the guard with unconditional success.

> **With an AI agent.** Give it the patch, search routine, caller and available allocation context. Permit source review only until the diff is accepted.
>
> ```text
> Trace nFrames, frame_id and rxdata_size through nr_scan_ssb() and its
> consumer. Explain two-frame and one-frame behaviour and whether the
> nr-uesoftmodem --rfsim path reaches it. Preserve bounds checks. Show the
> patch-state gate; do not invent a passed frame-edge experiment.
> ```
>
> The human reviews memory bounds and later accepts actual synchronisation evidence.

## 7.7 Patch three: scale PRACH with linear amplitude

**What we are doing.** We are reviewing `ran/oai/patches/nrue-prach-amplitude.patch`. **RA (random access)** is the procedure establishing initial uplink access. **PRACH (Physical Random Access Channel)** carries its first preamble. A **preamble** is a known sequence the receiver detects. **dBm** measures power relative to one milliwatt; **dB** measures a ratio. Neither is a signed integer waveform-amplitude scale.

**Why.** `generate_nr_prach()` multiplied the sequence by `prach_tx_power`, a dBm value, instead of the intended linear amplitude. The notes describe an effectively silent preamble that the gNB did not detect. This is not proof that no samples were emitted: it is a severe scaling error. The retained notes do not supply a unique pre-fix gNB detector log line, so we do not invent one. The post-fix capture does show successful four-step access, followed by the separate missing-session warning.

**Before you start.** This is shared PHY waveform generation, not a bladeRF-only gain workaround. It affects rfsim samples as well as conducted and OTA samples, with detectability depending on the channel/noise. TDD still needs valid uplink access opportunities; a correctly scaled preamble sent at the wrong configured time is not sufficient.

**Steps.**

1. Open `$OAI_DIR/openair1/PHY/NR_UE_TRANSPORT/nr_prach.c`, `generate_nr_prach()`, current lines 52–63. Search `const int fd_occasion`. Apply the exact change:

   ```diff
      const int fd_occasion = prach_pdu->num_ra;
   -  const int16_t amp = prach_pdu->prach_tx_power;
   +  // prach_tx_power is in dBm; the sequence is scaled by the linear amplitude set in nr_ue_prach_procedures()
   +  const int16_t amp = ue->prach_vars[gNB_id]->amp;
      const int prach_sequence_length = nrUE_config->prach_config.prach_sequence_length;
   ```

   `gNB_id` selects the UE's per-cell PRACH state. `int16_t` is a signed 16-bit integer. The new value is the waveform amplitude already prepared for this procedure. The following sequence-length choice remains untouched; it selects the long or short PRACH sequence. We are changing scaling, not sequence identity, frequency occasion or PRACH timing.

2. Read `$OAI_DIR/openair1/SCHED_NR_UE/phy_procedures_nr_ue.c`, `nr_ue_prach_procedures()`, around lines 1376–1394. It stores `prach_tx_power` in `ue->tx_power_dBm[nr_slot_tx]`, then sets `prach_var->amp = AMP` before calling `generate_nr_prach()`. The separate destinations reveal the units. In `nr_prach.c`, around line 339, `c16xmulConstShift(Xu[offset], amp, 15)` multiplies the complex sequence using that amplitude and a fixed-point shift. **Fixed-point** arithmetic represents fractional scales with integers and explicit shifts. Substituting an ordinary dBm number in that multiplication was the root error.
3. Apply/recognise, rebuild and pass section 7.9's RA gate in simulated, conducted and OTA order. The fix is relevant to USRP and other SDRs too because waveform scaling happens before the backend. An ideal noiseless simulator may mask a weak waveform; that is one reason to include controlled noise rather than treating one ideal-channel pass as complete PHY validation.

**Check.** The patch-state gate must pass, followed by successful contention resolution, not just a UE “generating PRACH” message. The actual post-fix capture `ue_1851_prachfix.log` contains:

```text
[NR_MAC] [UE 0][162.9][RAPROC] 4-Step RA procedure succeeded. CBRA: Contention Resolution is successful.
```

**MAC (Medium Access Control)** is the scheduling/control layer producing this observation. **CBRA (contention-based random access)** allows UEs to choose potentially colliding preambles; contention resolution determines the successful UE. Your frame/slot numbers will differ. In TDD also check that uplink occasions fit the chosen pattern. A post-fix detector success establishes a stronger gate than a source assertion alone.

**If it goes wrong.** UE generates Msg1 but gNB never detects it → first check patch/build, UL frequency/ports, fixed attenuation and gain; then timing/detector context. Do not remove safe attenuation or raise gain blindly. A gNB detects Msg1 but fails Msg3 → inspect the later scheduling/timing boundary, including `min_rxtxtime`, instead of blaming preamble scaling again.

> **With an AI agent.** Provide the amplitude patch and both generation/procedure functions. Permit a reviewed diff only.
>
> ```text
> Explain the units of prach_tx_power, amp and the fixed-point multiply.
> Trace AMP to the preamble generator, including rfsim. Keep RF gain and
> power-control fields distinct. Show patch state and the required RA
> success observation. Do not transmit or alter detector thresholds.
> ```
>
> The human reviews the changed line and verifies gNB/UE access success during each permitted run.

![Figure 7-4: Initial access and the three patch boundaries](images/diagrams/ch07-initial-access.svg)

*Figure 7-4: Bandwidth initialisation precedes samples; the SSB fix acts during the buffered search; the amplitude fix acts on Msg1. Registration and the explicit PDU request are later gates. TDD schedules the same logical exchange into its configured directions.*

## 7.8 Apply only missing patches and rebuild the UE

**What we are doing.** We are checking whether each change is already present, applying only a missing one and rebuilding the exact executable we will run. A **patch** is a source-text change; **Git** records source history; a **worktree** is a separate checkout used to isolate edits. **Reverse application** checks whether a patch's added text can be removed, useful as a source-state check without removing it.

**Why.** Chapter 4's snapshot route already includes these changes. Applying them again produces failures, not extra correctness. Conversely, reviewing a patch file does not prove that an older binary contains it. [Appendix A](appendix-a-patch-series.md) documents this overlap and the configuration-only fourth fix (faults U1–U4). Keep source state and binary provenance together.

**Before you start.** Do this offline with all modems stopped on the host being rebuilt. The source operation is identical for simulated, conducted and OTA builds, FDD or TDD. Use Chapter 4's isolated working tree and retain its other required changes. Do not rerun the network-fetching installer as a patch-state probe.

**Steps.**

1. Inspect each patch and test both directions. This loop mutates source only when the forward check passes; it never commits:

   ```bash
   # on each host whose reviewed OAI source will be rebuilt; modems stopped
   source ~/lab.env
   for patch in nrue-rf-bandwidth nrue-ssb-frame-edge nrue-prach-amplitude; do
     if git -C "$OAI_DIR" apply --reverse --check "$KIT/ran/oai/patches/$patch.patch"; then
       printf 'PRESENT: %s\n' "$patch"
     elif git -C "$OAI_DIR" apply --check "$KIT/ran/oai/patches/$patch.patch"; then
       git -C "$OAI_DIR" apply "$KIT/ran/oai/patches/$patch.patch" || exit 1
       printf 'APPLIED: %s\n' "$patch"
     else
       printf 'STOP: review changed context for %s\n' "$patch"
       exit 1
     fi
   done
   ```

   You should see, for the Chapter 4 snapshot:

   ```text
   PRESENT: nrue-rf-bandwidth
   PRESENT: nrue-ssb-frame-edge
   PRESENT: nrue-prach-amplitude
   ```

   A failed forward check can also print patch-context diagnostics; the final state must be inspected. If neither direction passes, stop and compare the named functions by hand. Do not use `--reject` to leave partial changes hidden in a source tree. Hand editing means making precisely the before/after hunks in sections 7.5–7.7 and checking the resulting diff. Source line numbers are navigation aids for this pin; search anchors remain useful after surrounding code changes.

2. Review and rebuild. `ran/oai/build.sh` contains `cmake --build ran_build/build --target nr-softmodem nr-uesoftmodem -j8`. Its first-build branch installs dependencies and selects bladeRF. Do not invoke that branch on an offline or different-SDR host. The short manual equivalent below rebuilds just the UE in the already configured Chapter 4/6 build:

   ```bash
   # on the UE host, or RAN host for the same-host simulator UE
   git -C "$OAI_DIR" diff -- executables/nr-ue-ru.c \
     openair1/PHY/NR_UE_TRANSPORT/nr_initial_sync.c \
     openair1/PHY/NR_UE_TRANSPORT/nr_prach.c
   cmake --build "$OAI_BUILD" --target nr-uesoftmodem -j "$BUILD_JOBS"
   test -x "$OAI_BUILD/nr-uesoftmodem" && printf 'PASS: UE executable exists\n'
   sha256sum "$OAI_BUILD/nr-uesoftmodem"
   ldd "$OAI_BUILD/nr-uesoftmodem"
   ```

   You should see:

   ```text
   PASS: UE executable exists
   ```

   Compiler progress and the checksum are build-specific; do not copy a fabricated hash. Require successful compiler/link exit and no unresolved libraries. **CMake** drives the configured build; **linking** combines compiled objects/libraries into an executable; **SHA-256** produces a content checksum. `ldd` checks the executable's ordinary library dependencies; Chapter 6's separate dynamically loaded radio-library check still applies. A clean Git diff can mean the fixes were already committed in the restored baseline, not that they are absent.

**Check.** After rebuilding, run the reverse checks explicitly:

```bash
# on the UE host, or same-host simulator build host; read-only source gates
for patch in nrue-rf-bandwidth nrue-ssb-frame-edge nrue-prach-amplitude; do
  git -C "$OAI_DIR" apply --reverse --check "$KIT/ran/oai/patches/$patch.patch" || exit 1
  printf 'PASS: source contains %s\n' "$patch"
done
```

You should see:

```text
PASS: source contains nrue-rf-bandwidth
PASS: source contains nrue-ssb-frame-edge
PASS: source contains nrue-prach-amplitude
```

The Git check itself is silent on success. Record each successful exit alongside the binary checksum and build output. Then run the same section 7.9 gates in simulated, conducted and OTA modes; a build is not an RF test. `$BUILD_JOBS=8` is the book default because the notes record memory exhaustion at `-j20` on the original 16 GB host.

**If it goes wrong.** Patch context differs → compare actual functions and pin before editing. Compiler killed → reduce concurrency after checking memory; do not run a stale binary as if the failed build passed. Fixes already present but hardware logs unchanged → verify `$OAI_BUILD` and the running executable, not just the source directory.

> **With an AI agent.** Give it the three patches, inventory and source-state output. Allow edits only in its worktree, then review before building/deploying.
>
> ```text
> Classify each UE patch as present, applicable or conflicting. Quote every
> changed line and the relevant caller. Prepare a minimal diff only for
> missing fixes. Show reverse-check output and build/checksum evidence after
> review. Do not fetch, commit, start a modem or touch a board.
> ```
>
> The human reads the exact diff and verifies the actual run's executable and gates.

## 7.9 Use this one start, observe, packet-test and stop procedure

**What we are doing.** We are defining one acceptance sequence, then running it with each prepared mode. **MIB (Master Information Block)** carries essential broadcast parameters. **SIB1 (System Information Block 1)** carries cell-access/system information. **RRC (Radio Resource Control)** manages the radio connection; **RRC_CONNECTED** is its connected state. **NAS (Non-Access Stratum)** is UE/core signalling carried through the radio. **3GPP (3rd Generation Partnership Project)** is the cellular standards partnership; its name also appears in the registration-result log. A **TUN interface** is a virtual IP packet interface; OAI creates `oaitun_ue1` for the first UE's packet session.

**Why.** Each gate proves a different boundary. Synchronisation does not prove SIB1; RA does not prove authentication; registration does not prove a PDU session; a tunnel address does not prove packet forwarding. Every pass must climb the same sequence so that changing transport does not quietly change the definition of success.

**Before you start.** The human-approved live-core window is active. For simulation use `ch07-sim`; for conducted use `ch07-cabled` after its power-budget gate; for OTA use `ch07-ota` after its spectrum/antenna gate. Start no second gNB if a live one already owns this host/cell. **NG Setup** establishes the gNB/AMF signalling relationship. **N2** is their signalling interface, carrying **NGAP (NG Application Protocol)** over **SCTP (Stream Control Transmission Protocol)** port 38412. **N3** is the subscriber packet interface to the UPF, carrying **GTP-U (GPRS Tunnelling Protocol, User Plane)** over **UDP (User Datagram Protocol)** port 2152. GPRS expands to General Packet Radio Service, the older system name retained by this tunnel protocol.

**Steps.**

1. Run the prepared gNB command in a foreground terminal; section 7.10, 7.11 or 7.12 supplies the exact path. **Foreground** means the terminal remains attached to that command's lifetime. Wait for the real `Received NGSetupResponse from AMF` message in its private log, and confirm scheduler progress. `Frame.Slot` identifies radio timing counters. In TDD their DL/UL opportunities follow the pattern; in FDD the two directions occupy separate frequencies. Simulation additionally requires the TCP sample listener on port 4043. **TCP (Transmission Control Protocol)** carries reliable byte streams.
2. Read the current gNB's `Command line parameters for OAI UE:` line and use section 7.10's `--ue-from-log` operation to write the checked UE command. Transfer only the required private UE files to its host if needed. Start that matching SIM3 UE command in a separate foreground terminal. Require synchronisation and MIB, then SIB1, RA, RRC connection, registration and session acceptance in that order. **Msg1–Msg4** name the four messages of contention-based random access. Msg1 is the preamble, Msg2 the access response, Msg3 the scheduled UE message and Msg4 contention resolution. In TDD each scheduled message waits for a compatible direction; changing UE gains cannot manufacture a missing UL slot.
3. Inspect only selected message fragments from the current UE log. The following is the simulated pass; replace its directory with the conducted/OTA directory on the later passes:

   ```bash
   # on the UE host, observer terminal; private raw log stays local
   rg -a -o 'Initial sync successful, PCI: [0-9]+|UE synchronized!|Received PBCH \(MIB\)|SIB1 decoded|4-Step RA procedure succeeded\.|State = NR_RRC_CONNECTED|Received Registration Accept with result 3GPP|Received PDU Session Establishment Accept|TUN Interface oaitun_ue1 successfully configured|no PDU sessions to request configured' \
     "$HOME/ch07-sim/ue-sim3.log"
   ```

   You should see the applicable success fragments, including these historical/source-confirmed strings:

   ```text
   Initial sync successful, PCI: 0
   UE synchronized!
   SIB1 decoded
   4-Step RA procedure succeeded.
   State = NR_RRC_CONNECTED
   Received Registration Accept with result 3GPP
   Received PDU Session Establishment Accept
   TUN Interface oaitun_ue1 successfully configured
   ```

   This is an ordered checklist of substrings, not a single captured transcript. `SIB1 decoded` is confirmed in this checkout's `rrc_UE.c`, around line 488; historical logs may use another logging path. `Received PBCH (MIB)` is a debug message in `phy_procedures_nr_ue.c`, around line 503. If normal logging omits it, `executables/nr-ue.c` explicitly waits for decoded MIB/frame information before printing `UE synchronized!`, providing the MIB gate's source-backed implication. A “Decode MIB” attempt alone does not prove a decode. Require actual SIB1 decode evidence; a NACK line is a failure, not the SIB1 gate.

   On the gNB require `Received RRCSetupComplete (RRC_CONNECTED reached)` as the corresponding radio-control observation. On the core privately inspect AMF/SMF/UPF logs for this identity/window, following Chapter 4 section 4.8.1; `Registration complete` is the AMF's documented fragment. This distinguishes UE acceptance/sending from core receipt. Never paste unfiltered core logs containing other subscribers.

4. Check the interface on the computer actually running the UE:

   ```bash
   # on the UE host; identical in simulated, conducted and OTA modes
   ip -4 -o addr show dev oaitun_ue1
   python3 - <<'PY'
   import ipaddress, os, subprocess
   text = subprocess.check_output(['ip','-4','-o','addr','show','dev','oaitun_ue1'], text=True)
   address = text.split(' inet ',1)[1].split('/',1)[0]
   assert ipaddress.ip_address(address) in ipaddress.ip_network(os.environ['INTERNET_POOL'])
   print('PASS: oaitun_ue1 has an address in INTERNET_POOL')
   PY
   ping -I oaitun_ue1 -c 60 -W 2 "$INTERNET_GW"
   ```

   You should see:

   ```text
   PASS: oaitun_ue1 has an address in INTERNET_POOL
   ```

   The address is allocated dynamically; the recorded OTA run received 10.45.0.2, but that is not a reservation for every run. **ICMP (Internet Control Message Protocol)** echo packets are what `ping` sends. `-I oaitun_ue1` binds the test to this UE interface; otherwise the host's ordinary LAN route might answer and falsely “prove” the radio. `-c 60` counts requests, `-W 2` bounds each reply wait. For a full clean local-gateway pass, require the actual ping summary to report 60 transmitted and 60 received; retain and investigate any loss. This is our acceptance criterion, not a predicted modem output. If the gateway is intentionally configured not to answer, document and use an explicitly approved reachable data-network endpoint; do not label a silent endpoint as a PHY failure without investigating it.

5. Test beyond the UPF only when the lab has that route. `$LAB_GW` is the book's lab router, a lab-specific value already in `lab.env`:

   ```bash
   # on the UE host; identical test in all three modes, after the gateway gate
   ping -I oaitun_ue1 -c 60 -W 2 "$LAB_GW"
   ```

   You should see a ping summary with the actual transmitted/received counts. Require the intended return route and investigate losses before claiming a healthy link. The notes' **59/60 replies** were to an external endpoint, not this new gateway/router test. They demonstrate near-complete packet carriage during that historical run, not 100% reliability, a guaranteed latency or a fresh result at the book's centre frequency.

**Check.** Record these separate gates for each mode: sample connection/physical stream; sync; MIB; SIB1; RA success; gNB and UE RRC-connected observations; UE and core registration; configured internet PDU acceptance; current pool address; interface-bound replies. For TDD record the pattern and load direction too. Do not advance to phones with a missing session or an intermittently disappearing radio.

**If it goes wrong.** Missing MIB → inspect signal/grid/initial search. MIB but no SIB1 → inspect CORESET/control allocation and interference. Msg1 but no response → inspect UL path/scaling/access timing. RRC without registration → compare subscriber/core signalling. Registration without session → inspect the explicit session list. Session/address without packets → inspect N3, UPF forwarding and return routing. This ordering applies to simulation, conducted and OTA; only the possible physical causes change.

> **With an AI agent.** Hand it an allowlisted excerpt, mode, public tuple and the gate list. Permit read-only diagnosis.
>
> ```text
> Mark each self-test gate as observed, inferred from the cited source or
> missing. Separate MIB decode, SIB1, RA, RRC, registration, PDU acceptance
> and interface-bound packets. Do not claim a full pass from one later log
> line. Propose the next read-only check; start or restart nothing.
> ```
>
> The human runs packet commands and verifies that the interface belongs to the current UE, not a stale run.

## 7.10 First pass: simulated samples, noise and several UEs

**What we are doing.** We are running section 7.9 with **rfsim**, OAI's RF-simulator backend. It transfers complex samples over TCP 4043 instead of opening an SDR. The modem still executes PHY and higher protocols. **BLER (block error rate)** measures failed decoded blocks; **MCS (Modulation and Coding Scheme)** selects modulation/coding. Controlled noise lets us observe their response. A **backend** is the device-specific implementation behind the modem's common sample interface.

**Why.** An ideal channel can conceal waveform weaknesses. Controlled AWGN supplies a repeatable impairment. It does not model USB deadlines, analogue saturation, an interferer's detailed spectrum or a phone's policies. **UERANSIM** is a separate UE/gNB simulator for core-only tests without the NR PHY; Chapter 4 section 4.10 covers it. The kit's core-only acceptance records 562 Mbit/s and 18.1 ms, but those are not OAI PHY/rfsim or physical-radio performance claims. A **bit** is a binary digit; Mbit/s counts millions of bits per second and **ms** means milliseconds, thousandths of a second.

**Before you start.** Section 7.4 prepared `ch07-sim` from Chapter 6 section 6.13.1's twin of `$GNB_CONF`. It keeps the same band, PRBs and numerology as the real cell, with `$RFSIM_GNB_ID`/`$RFSIM_NR_CELL_ID` and a model added. The physical gNB is stopped: both processes would otherwise try to bind N3 UDP 2152 on the same host. The live-core window and SIM3 reservation are agreed. The sequence is simulated here, conducted in section 7.11, then OTA in section 7.12. Those later passes repeat the same section 7.9 gates with only transport/gain changes. FDD keeps both frequencies; TDD keeps its common frequency and slot pattern.

**Steps.**

1. Inspect the simulator change, which is the only transport/model change to the Chapter 6 twin. The relevant before/after is:

   ```diff
   -  options = (); #("saviq"); or/and "chanmod"
   +  options = ("chanmod");
   ```

   The complete list copied into both gNB and UE files is:

   ```ini
   rfsimulator = ({
     serveraddr = "server";
     serverport = 4043;
     options = ("chanmod");
     modelname = "AWGN";
   });
   ```

   The UE's `serveraddr` is rendered from `$RAN_HOST_IP`, not the literal `server`. Its command also supplies that address explicitly. Use the list form `({ ... })` validated in Chapter 6. Its old-group-form trial, `rfsimulator : { ... };`, left the gNB trying to connect as a client. `radio/rfsimulator/simulator.cpp`, `rfsimulator_readconfig()`, around line 539, calls `config_getlist()` for `rfsimulator`. The checkout also has a group fallback through `config_get()` when the list is empty; this does not replace explicit server-role selection or establish the behaviour of every earlier binary. Keep the list and indexed flag together rather than relying on that fallback. The command retains `'--rfsimulator.[0].serveraddr' server` as an explicit server gate. `[0]` means the first list entry, not a UE number.

   The helper appends the following model fields for each named direction:

   ```ini
   channelmod = {
     max_chan = 10;
     modellist = "ch07_awgn";
     ch07_awgn = (
       { model_name = "rfsimu_channel_enB0"; type = "AWGN";
         ploss_dB = 0; noise_power_dB = -50.0; forgetfact = 1;
         offset = 0; ds_tdl = 0; },
       { model_name = "rfsimu_channel_ue0"; type = "AWGN";
         ploss_dB = 0; noise_power_dB = -50.0; forgetfact = 1;
         offset = 0; ds_tdl = 0; }
     );
   };
   ```

   Two more groups, identical to `ue0` apart from names `ue1` and `ue2`, are written for the multi-UE exercise. Section 7.4 defined every field. `chanmod` enables channel application; `type = "AWGN"` in the named list chooses the channel. In this checkout the standalone `modelname` assignment in `simulator.cpp` is commented out: writing that field alone does not activate noise. The receiving UE applies `rfsimu_channel_enB0` to DL, and the gNB applies `rfsimu_channel_ue0` to the first UL connection. Extra UL names follow connection order, not IMSI. These directions and names are documented in `openair1/SIMULATION/TOOLS/DOC/channel_simulation.md`. Model noise is not calibrated dBm at a receiver connector. Hardware gain flags do not substitute for it; the simulator README explicitly lists unsupported TX/RX gain control as a caveat.

2. Start only the reviewed twin gNB. On another terminal observe the listener and core setup:

   ```bash
   # on the RAN host, gNB foreground terminal; human-approved core test
   source ~/lab.env
   bash "$HOME/ch07-sim/gnb-command.sh"
   ```

   You should see:

   ```text
   No modem output in this terminal; it remains active and writes private gnb.log.
   ```

   This is the expected command behaviour, not a modem-generated message. In an observer terminal:

   ```bash
   # on the RAN host; inspection only
   ss -ltn '( sport = :4043 )'
   rg -a -o 'Received NGSetupResponse from AMF' "$HOME/ch07-sim/gnb.log"
   rg -a -o 'Command line parameters for OAI UE:.*' "$HOME/ch07-sim/gnb.log"
   ```

   You should see a TCP listening entry on port 4043 and the `Received NGSetupResponse from AMF` fragment. The last command prints the cell's actual UE waveform flags. In the pinned build the MAC prints this line from `config_common()` in `openair2/LAYER2/NR_MAC_gNB/config.c` (around line 744), including `--band`. For the historical n1 file:

   ```text
   [NR_MAC] Command line parameters for OAI UE: -C 2164850000 --CO -190000000 -r 52 --numerology 0 --band 1 --ssb 192
   ```

   A second, older printer in `openair1/SCHED_NR/phy_procedures_nr_gNB.c` (around line 130) omits `--band`; logs from builds that use it show the same line without that flag. The compliant n1 file of section 5.8.6 prints centre 2164800000 and SSB start 202. We recorded that line ourselves: `-C 2164800000 --CO -190000000 -r 52 --numerology 0 --band 1 --ssb 202`. The log line is the authority. If no line has appeared yet, keep waiting for broadcast/scheduler progress or investigate the earlier gNB fault; do not invent a UE command to bypass it.

3. Copy those flags into the launch files with a bounded parser:

   ```bash
   # on the RAN host; writes commands, starts nothing
   python3 "$KIT/book/tools/ch07-prepare.py" "$HOME/ch07-sim" \
     --ue-from-log "$HOME/ch07-sim/gnb.log"
   bash -n "$HOME/ch07-sim/ue-sim3-command.sh"
   cat "$HOME/ch07-sim/ue-sim3-command.sh"
   ```

   You should see, for the historical n1 tuple:

   ```text
   PASS: UE flags agree with gNB log and prepared cell: -C 2164850000 --CO -190000000 -r 52 --numerology 0 --band 1 --ssb 192
   PASS: three UE command files written; nothing started
   ```

   `bash -n` is silent on success. Read the shown command before starting it; it contains no key. `flags_from_log()` removes terminal-colour escapes, accepts only numeric values for `-C`, `--CO`, `-r`, `--numerology`, `--band` and `--ssb`, requires the four always-printed fields and compares them with `cell.json` and the actual prepared gNB file. It adds the configured band only when absent from the message. A missing `--CO` means zero, which is correct for same-frequency TDD; omission in our FDD file fails the comparison. Repeated messages must all agree. Unexpected flags, duplicate options, shell syntax, changed tuples and an unreviewed `-E` fail closed. The code never executes a line taken from a log. The resulting command retains both frequency-compensation flags. This second operation creates three new UE command files without modifying the original log or manifest.

   The short manual equivalent is to type the numeric waveform flags exactly as printed, add the actual band if omitted, and append the selected mode suffix from Table 7-1. Compare each number with section 7.3 before execution. Do not use `eval`, command substitution on a log line, or a guessed SSB value.

4. If the UE runs on a second PC, copy only the required private preparation after its command has been checked. These commands deliberately fail when that destination already exists:

   ```bash
   # on the RAN host; skip for a same-host UE
   ssh "$LAB_USER@$UE_HOST_IP" 'umask 077; mkdir "$HOME/ch07-sim" && mkdir "$HOME/ch07-sim/ue-sim3-work"'
   scp "$HOME/ch07-sim/ue-sim3.conf" "$HOME/ch07-sim/ue-sim3-command.sh" \
     "$LAB_USER@$UE_HOST_IP:ch07-sim/"
   ```

   You should see successful SSH/file-transfer exits, with progress formatting dependent on the installed client. **SSH (Secure Shell)** authenticates and encrypts remote sessions; **scp (secure copy)** copies through that connection. The receiver must have Chapter 2's administrator trust and Chapter 4's complete runtime at its own `$OAI_BUILD`. Keep the destination directory at 700 and both files at 600; check using `stat -c '%a %n'` on that host before starting. The private UICC file must not enter a public worktree or shared chat. The client connects to `$RAN_HOST_IP`, including for a same-host run using that host's LAN address. TCP 4043 must be permitted between the two hosts. It is a sample connection, not N3 or the subscriber's internet path.

   ```bash
   # on the UE host, UE foreground terminal; same host is allowed
   source ~/lab.env
   bash "$HOME/ch07-sim/ue-sim3-command.sh"
   ```

   You should see no terminal log; it is redirected to private `ue-sim3.log`, while the foreground command remains active. The writable `ue-sim3-work` directory receives `nrL1_UE_stats-0.log`. Start no second copy of this UE. Do not add `--phy-test` or `--noS1`: these bypass procedures this test is meant to prove. **SA (Standalone)** means NR connected directly to the 5G core, the mode being tested here.

5. Pass every section 7.9 gate, preserve the packet summary, then stop this pair as section 7.14 describes. Now prepare fresh copies from the same Chapter 6 twin for a controlled noise series:

   ```bash
   # on the RAN host; preparation only, after preserving/stopping the baseline
   for noise in $RFSIM_NOISE_STEPS; do
     python3 "$KIT/book/tools/ch07-prepare.py" "$HOME/ch07-noise${noise}" \
       --mode simulated --gnb-source "$HOME/ch06-twin/gnb.conf" --noise "$noise"
   done
   ```

   You should see one preparation PASS/NEXT pair for each exported value; the distributed series is −50, −40, −30 and −20. They are model-noise settings, not RF gains. Start one prepared gNB at a time, extract its own UE command with `--ue-from-log`, then run that UE. For example, the −40 pass uses:

   ```bash
   # on the RAN host, gNB terminal
   bash "$HOME/ch07-noise-40/gnb-command.sh"
   ```

   ```bash
   # on the RAN host, observer terminal, after its command-line message appears
   python3 "$KIT/book/tools/ch07-prepare.py" "$HOME/ch07-noise-40" \
     --ue-from-log "$HOME/ch07-noise-40/gnb.log"
   ```

   ```bash
   # on the UE host; same host for this simple comparison, otherwise transfer as above
   bash "$HOME/ch07-noise-40/ue-sim3-command.sh"
   ```

   Each start remains in the foreground and logs privately. After session/address gates, use the same payload and request spacing at every level:

   ```bash
   # on the UE host; identical offered packet load for each simulated noise setting
   ping -I oaitun_ue1 -s 1200 -i 0.1 -c 600 -W 2 "$INTERNET_GW"
   ```

   You should see the real 600-request ping summary. `-s 1200` chooses 1200 data bytes per request and `-i 0.1` spaces requests by one tenth of a second. The intended observation window is about a minute plus reply waits, not a promised simulator speed. Retain loss and delay, gNB DL/UL MCS/BLER and available receive metrics. Section 7.13 explains the log parser. Increasing model noise makes decoding harder; the scheduler may choose a more robust MCS or BLER may rise, and sufficiently noisy cases fail access. A lightly loaded scheduler can leave MCS unchanged; do not manufacture a trend. If all settings look identical, first verify the named models were activated and inspect the reported BLER and offered traffic. A failed high-noise case is useful evidence when the baseline passed. Do not make the high-noise case pass by changing the cell or gain at the same time.

   Both prepared files receive the selected noise, so this changes both directions. For a directional repeat, start from a fresh preparation and change only the UE's `rfsimu_channel_enB0.noise_power_dB` for DL, or the gNB's appropriate `rfsimu_channel_ueN.noise_power_dB` for UL. Exact field change: `noise_power_dB = -50.0;` to `noise_power_dB = -40.0;`, within that named group only. Retain original configurations and results.

   > **Not verified in our lab:** Run the full AWGN noise and load sweep and record MCS and BLER at each step.

6. Run several UEs after the single-UE gate passes. Use three separate Linux networking contexts so processes cannot compete over `oaitun_ue1`: SIM3 on the RAN host, SIM1 on `$UE_HOST_IP` and SIM2 on the Linux workstation at `$WORKSTATION_IP`. Each needs its own Chapter 4 runtime, a private preparation directory and a writable statistics directory. Shut down/disconnect both phones and reserve their identities with the operator before borrowing SIM1/SIM2. Prepare separate new destinations, copying only configuration and checked commands:

   ```bash
   # on the RAN host; SIM1 destination on the second PC
   ssh "$LAB_USER@$UE_HOST_IP" 'umask 077; mkdir "$HOME/ch07-multi" && mkdir "$HOME/ch07-multi/ue-sim1-work"'
   scp "$HOME/ch07-sim/ue-sim1.conf" "$HOME/ch07-sim/ue-sim1-command.sh" \
     "$LAB_USER@$UE_HOST_IP:ch07-multi/"
   ```

   ```bash
   # on the RAN host; SIM2 destination on the Linux workstation
   ssh "$LAB_USER@$WORKSTATION_IP" 'umask 077; mkdir "$HOME/ch07-multi" && mkdir "$HOME/ch07-multi/ue-sim2-work"'
   scp "$HOME/ch07-sim/ue-sim2.conf" "$HOME/ch07-sim/ue-sim2-command.sh" \
     "$LAB_USER@$WORKSTATION_IP:ch07-multi/"
   ```

   You should see successful remote creation/transfers. Stop on an existing destination and retain its evidence. The wrappers resolve their own directory, so moving these two to `ch07-multi` preserves their relative configuration/log paths. The two addresses must represent different hosts for this three-host exercise. Do not copy a running UE's raw log. Start one subscriber per host:

   ```bash
   # on the RAN host, first UE terminal; skip if SIM3 already runs
   bash "$HOME/ch07-sim/ue-sim3-command.sh"
   ```

   ```bash
   # on the UE host, second UE terminal; SIM1 phone is disconnected
   source ~/lab.env
   bash "$HOME/ch07-multi/ue-sim1-command.sh"
   ```

   ```bash
   # on the Linux workstation, third UE terminal; SIM2 phone is disconnected
   source ~/lab.env
   bash "$HOME/ch07-multi/ue-sim2-command.sh"
   ```

   You should see three foreground lifetimes and private per-host logs. Start them sequentially, waiting for the complete session/packet gate between starts. Require three simultaneous gNB/core contexts and each host's own `ip -4 -o addr show dev oaitun_ue1` and interface-bound ping. Three logs alone do not prove three distinct subscribers; compare the identities privately. Faults X12–X15 record slice-list mismatch, simultaneous ideal-channel preamble collisions and stale simulator timing after saturation. Retain the first failure and recover only the agreed test pair. Return SIM1/SIM2 to phone ownership afterwards.

   OAI's `doc/NR_SA_Tutorial_OAI_multi_UE.md` and `tools/scripts/multi-ue.sh` offer a one-host alternative using a **network namespace**, an isolated set of network interfaces/routes. The script creates **veth pairs**, linked virtual Ethernet interfaces, with its own subnets and firewall rules. Do not run it unchanged on this lab LAN. Three hosts avoid that network mutation. UERANSIM's U5 fault required one UE per process; its multi-UE option is not an alternative way to exercise these PHY patches.

   > **Not verified in our lab:** Run all three prepared hosts together and retain a separate session and packet result for each subscriber.

7. Repeat the same procedure for the n78 TDD reference of sections 5.8 and 6.14. Stop the current pair first, then prepare a twin with the existing Chapter 6 tool:

   ```bash
   # on the RAN host; new files only, no modem starts
   python3 "$KIT/book/tools/ch06-adapt-reference.py" --mode rfsim \
     "$OAI_DIR/targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band78.fr1.106PRB.usrpb210.conf" \
     "$HOME/ch07-n78-twin.conf"
   python3 "$KIT/book/tools/ch07-prepare.py" "$HOME/ch07-n78" --mode simulated \
     --gnb-source "$HOME/ch07-n78-twin.conf"
   ```

   You should see Chapter 6's consistent-grid check and:

   ```text
   PASS: simulated files prepared; band n78, mu 1, PRB 106, SSB start 516; nothing started
   NEXT: start only the reviewed gNB; use --ue-from-log before starting a UE
   ```

   The reference is the same tuple as `$RFSIM_TDD_BAND`, `$RFSIM_TDD_NUMEROLOGY`, `$RFSIM_TDD_N_PRB`, `$RFSIM_TDD_DL_FREQ_HZ`, `$RFSIM_TDD_UL_OFFSET_HZ` and `$RFSIM_TDD_SSB_START`. These exercise variables do not overwrite the persistent n1 cell. The checked command will contain `--band 78 --numerology 1 -r 106 -C 3619200000 --CO 0 --ssb 516`; ordering does not change its meaning. Chapter 6 section 6.14.3 records that tuple finding the cell, decoding SIB1, completing RA and receiving RRCSetup on loopback with no core. That is an existing radio-access validation, not a registration/PDU result. Our added channel model and live-core session need their own run.

   ```bash
   # on the RAN host, gNB foreground terminal
   bash "$HOME/ch07-n78/gnb-command.sh"
   ```

   ```bash
   # on the RAN host, observer terminal; wait for the actual gNB flag message
   python3 "$KIT/book/tools/ch07-prepare.py" "$HOME/ch07-n78" \
     --ue-from-log "$HOME/ch07-n78/gnb.log"
   ```

   ```bash
   # on the UE host, after transfer if needed
   bash "$HOME/ch07-n78/ue-sim3-command.sh"
   ```

   You should see the same foreground/private-log behaviour and section 7.9 gate sequence. `--ue-from-log` prints the n78 tuple above. **Slot** means the scheduling time unit containing the waveform symbols. The complete TDD pattern is defined and explained in section 6.14, not re-created here: at 30 kHz it is ten slots per 5 ms, DDDDDDDSUU. The mixed slot has six DL symbols, four **guard symbols**, intervals reserved for changing direction, and four UL symbols. Counts give (7 × 14 + 6)/140 = 74.3% DL symbols, (2 × 14 + 4)/140 = 22.9% UL and 4/140 = 2.9% guard after rounding. These are resource shares, not promised throughput. UL packets and feedback wait for compatible opportunities; an FDD cell has no corresponding time split. Record the pattern with **KPIs (key performance indicators)**, the measurements used to judge behaviour, including directional MCS/BLER, achieved packet rates and delay. Do not equate CPU-dependent rfsim wall time to physical-radio latency.

   **Timing advance** shifts the UE's UL transmission so it arrives at the gNB at the intended instant. Fixed `N_TA_offset` is separate from frequency offset `--CO`: `executables/nr-ue.c`, `determine_N_TA_offset()`, chooses the frequency-range default or converts the broadcast value to samples. Preserve the reference's timing/PRACH choices. Section 6.14 explains why n1 and n78 can both say PRACH index 98 while referring to different paired/unpaired tables. A working n1 preamble index is not sufficient evidence for TDD access timing.

   > **Not verified in our lab:** Repeat n78 with this channel model and a live core through interface-bound packets. The Chapter 6 loopback reached RRCSetup and faults R3/R4 remain unresolved on our bladeRF 1 boards.

8. Repeat for FR2 n257 at numerology 3 without any mmWave hardware:

   ```bash
   # on the RAN host; after stopping the previous simulated pair
   python3 "$KIT/book/tools/ch06-adapt-reference.py" --mode rfsim \
     "$OAI_DIR/ci-scripts/conf_files/gnb.sa.band257.u3.66prb.rfsim.conf" \
     "$HOME/ch07-n257-twin.conf"
   python3 "$KIT/book/tools/ch07-prepare.py" "$HOME/ch07-n257" --mode simulated \
     --gnb-source "$HOME/ch07-n257-twin.conf"
   ```

   You should see:

   ```text
   PASS: simulated files prepared; band n257, mu 3, PRB 66, SSB start 48; nothing started
   NEXT: start only the reviewed gNB; use --ue-from-log before starting a UE
   ```

   Section 7.3 derived `-C 27975360000 --CO 0 -r 66 --numerology 3 --band 257 --ssb 48`. Chapter 6 section 6.15.3 records this reference reaching SIB1, RA success and RRCSetup on loopback without a core. Follow the same exact start/extract/start sequence:

   ```bash
   # on the RAN host, gNB foreground terminal
   bash "$HOME/ch07-n257/gnb-command.sh"
   ```

   ```bash
   # on the RAN host, observer terminal; after its flag message appears
   python3 "$KIT/book/tools/ch07-prepare.py" "$HOME/ch07-n257" \
     --ue-from-log "$HOME/ch07-n257/gnb.log"
   ```

   ```bash
   # on the UE host, after transfer if needed
   bash "$HOME/ch07-n257/ue-sim3-command.sh"
   ```

   You should see the checked n257 flags, foreground processes and the same gate sequence. This source's serving-cell bands are 257 while its RU metadata still says `[261]`; Chapter 6's twin preserves that upstream inconsistency. In rfsim the serving-cell grid is the authority for these UE flags. Do not treat that RU list as a ready-to-transmit hardware configuration or silently relabel the waveform. The “27.900 GHz” comment is also stale; section 7.3's actual ARFCN arithmetic gives the centre. A **BWP (bandwidth part)** is a configured subset of the carrier: the reference's initial encoded BWP value 6349 decodes to 24 RB starting at 24, using `NRRIV2BW()`/`NRRIV2PRBOFFSET()` with reference size 275, while its later active BWP has 66 PRBs. Preserve the complete relationship rather than following its stale “32 RB” comment.

   Its ten-slot TDD pattern occupies 1.25 ms at 120 kHz, with the same symbol-count fractions as the n78 example. PRACH index 52 uses the FR2 table, not either FR1 table. The configuration's `set_analog_beamforming = "lophy"`, `beam_duration = 1`, `beams_per_period = 1` and `beam_weights = [0]` describe one beam. These fields exercise scheduler signalling; they do not prove a converter, phased array or real beam steering. The X410 32-PRB hardware reference is a separate chain, covered in section 6.15. The simulated command above opens no mmWave radio.

   > **Not verified in our lab:** Extend the n257 loopback result with this channel model, live-core registration, a PDU session and interface-bound packets.

**Check.** Baseline: every section 7.9 gate, with flags copied from the running twin's log. Noise series: immutable configurations, comparable traffic, actual metrics or explicit access failures. Multiple UEs: distinct identities, separate tunnel contexts and simultaneous packets. n78/n257: preserve the known Chapter 6 radio-access validation and obtain separate end-to-end evidence for this run. Preparation PASS lines are never a replacement for modem output. Conducted and OTA use the same gates in that order, with their own hardware prerequisites.

**If it goes wrong.** Both peers wait → inspect the indexed server flag and list form. No model activation → inspect `chanmod` and descriptor names. “Missing exported input” → load `~/lab.env`; do not hard-code private data. Second UE fails → check subscriber/slice, independent networking context and staggered access. Failure after Msg3 → retain `min_rxtxtime = 6`. Saturation leaves access broken → preserve evidence and restart only the agreed pair. A missing band in the source's log format → supply its configured band; a different printed band → stop and review. Never restart the live core to repair a simulator listener mistake.

> **With an AI agent.** Give it the Chapter 6 twin, public manifest, named models and sanitised per-gate output. Permit file preparation and read-only analysis. The human agrees the core window and starts even a simulated pair that joins it.
>
> ```text
> Review the ch06-adapt-reference twin and ch07-prepare outputs. Check the
> gNB log's numeric UE flags against the actual grid without evaluating log
> text as shell code. Explain chanmod, receive direction, noise/load controls,
> multiple-UE identity ownership and the existing n78/n257 RRCSetup evidence.
> Keep new live-core/session gates separate. Show exact PASS/STOP output,
> preserve every failed run, and do not start any modem or touch a radio.
> ```
>
> The human accepts each actual protocol/packet gate and checks that no competing physical gNB or phone is disturbed.

## 7.11 Second pass: conducted FDD paths and gain calibration

**What we are doing.** We are using Chapter 6 section 6.13.2's bench, replacing simulated samples with two real radios joined by protected **coaxial cable**, a screened transmission line. **50 ohms** is the intended impedance of these ports/components. An **attenuator** inserts known loss; **SMA** names the small coaxial connector commonly used here. A **DC block** prevents direct-current voltage passing along the cable. A **termination** is a matched load for an unused port. Conducted testing still needs containment and a leakage assessment; cable screening does not guarantee zero emissions.

**Why.** This mode exercises actual filters, converter scaling, drivers and stream timing while reducing uncertainty from propagation and interference. There is no conducted run in our sources. The arithmetic and gains below extend section 6.13.2's method, not a recovered successful lab recipe. Simulated mode proved the preceding software gates; conducted mode now adds the real sample path; OTA follows only with its separate spectrum/antenna gate. For an O-RU, keep section 6.16's fronthaul launcher and include its connector/converter output in this same budget.

**Before you start.** Simulation passes. Both radios are commissioned and stopped. Confirm actual output/input limits from the exact vendor model/revision manual and, where possible, connector-power measurement. **Compression** is a receiver's loss of linear response at high input; **damage limit** is an absolute limit, not a working target. Neither can be inferred from an RX gain number.

Table 7-2: Provisional figures for vendor-document verification before connection. No local vendor manual was available, so none is certified here as a retrieved specification. Use the named primary document, exact model/revision and frequency curves to close each check; these are not measured working ranges.

| Radio class and vendor document to obtain | TX output figure to check at chosen frequency | RX upper-input figure to check | Useful receive range for this experiment |
|---|---|---|---|
| bladeRF 1 x40; Nuand bladeRF x40 hardware/specification documentation | Approximately +6 dBm reference maximum; frequency/gain dependent | Approximately −12 dBm upper-input reference | No single sensitivity-to-compression range verified locally; use section 6.13.2's provisional −60 to −50 dBm maximum-output target, then lower gain and calibrate |
| bladeRF 2.0 micro; Nuand bladeRF 2.0 micro hardware/specification documentation | Approximately +8 dBm reference maximum; frequency/gain dependent | Approximately −15 dBm upper-input reference | Same provisional planning interval; verify model/filter/gain behaviour |
| USRP B200/B210; Ettus UHD B200/B210 manual and product specifications | Up to approximately +20 dBm reference output; use its frequency curve | Approximately −15 dBm maximum input reference | Same provisional planning interval; driver gain/correction and bandwidth affect usable range |
| LimeSDR USB; Lime Microsystems/MyriadRF LimeSDR-USB hardware specifications | Approximately +10 dBm reference output; board/port/frequency dependent | Approximately +10 dBm upper-input figure requires confirmation | Same provisional planning interval; Chapter 6's source migration remains a separate prerequisite |
| N310, X3xx, X410 or external FR2 converter | Obtain the model/daughterboard/converter's own curve and maximum | Obtain that complete chain's own compression/damage limits | Do not reuse B210/bladeRF limits for another receiver or converter |

> **Not verified in our lab:** Check every TX/RX figure in Table 7-2 against the vendor’s operating, compression and damage limits for your exact radio revision and frequencies. Confirm both power budgets and calibrate the gains on your first protected cabled run.

A receiver's working range is not an unqualified “−120 to +10 dBm” slogan: sensitivity depends on bandwidth, modulation and acceptable errors; upper useful input depends on gain and compression. The table therefore identifies unverified upper references separately from our engineering target. **Sensitivity** is the minimum input meeting a specified decode/error criterion, not a fixed number valid for every NR bandwidth. A vendor frequency/gain curve and a defined error target are needed to turn “RX range” into a usable statement. Do not infer a lower sensitivity figure from a maximum-input specification. Record a confirmed maximum possible connector output even if normal digital backoff makes the present waveform weaker. Fixed attenuation must protect against an unexpected gain restoration.

**Steps.**

1. Assemble two independent FDD paths with both transmitters disabled:

   ```text
   gNB TX → 30 dB pad → 20 dB pad → 10 dB pad → cable/DC block if needed → UE RX
   UE TX  → 30 dB pad → 20 dB pad → 10 dB pad → cable/DC block if needed → gNB RX
   ```

   Use two sets of pads, suitable SMA cables/adaptors, matched terminations and DC blocks only where bias/current compatibility requires them. Check direction-labelled ports against the real model; a combined TX/RX port is not automatically the dedicated RX port. Pads must cover both frequencies, tolerate the transmitter's output and be rated for their dissipated power. Position protection so no plausible reconnection bypasses all attenuation. No direct TX-to-RX connection is permitted.

   TDD can retain two paths if the radio exposes suitable separate ports. A shared-port setup needs a reviewed splitter/combiner/switch network with isolation and a budget from every transmitter to every reachable receiver. A splitter does not provide guaranteed protection or replace the pads. Include switching loss and unused-port terminations. The sample timing follows the TDD pattern, unlike simultaneous FDD frequencies. For phones in Chapter 8 use an **RF shield box**, a screened enclosure with internal coupling antennas, cabled through attenuation; phones have no normal lab RF connectors. This chapter uses a software UE, so no phone is required.

2. Calculate each direction independently. Let measured/conservatively bounded transmitter output be P_TX, fixed attenuation A, cable loss L and other insertion loss D:

   ```text
   P_RX(dBm) = P_TX(dBm) − A(dB) − L(dB) − D(dB)
   A = 30 + 20 + 10 = 60 dB
   Chapter 6 example DL: +8 − 60 − 1 − 0 = −53 dBm
   Example UL, IF its own TX bound is also +8: +8 − 60 − 1 − 0 = −53 dBm
   With one more 10 dB pad per path: +8 − 70 − 1 = −63 dBm
   Higher-output example: +20 − 60 − 1 = −41 dBm
   Margin IF the RX maximum is confirmed as −15 dBm: −15 − (−41) = 26 dB
   ```

   The 1 dB cable loss is Chapter 6's assumption to replace with measured total loss at your DL/UL frequencies. The +8/+20 dBm figures are provisional until the table's verification closes. A 26 dB calculated damage margin does not prove linear reception or a regulatory limit. Include measurement uncertainty, attenuator tolerance, mismatches and any converter gain. Recalculate the reverse path with the UE's own bound rather than copying the gNB result. For FR2 use mmWave-rated parts and the external converter's output, not its sub-8-GHz IF input; **IF (intermediate frequency)** is the lower-frequency signal presented to that converter.

![Figure 7-5: Separate conducted power budgets](images/diagrams/ch07-conducted-budget.svg)

*Figure 7-5: Both FDD directions need protection. The illustrated −53 dBm result uses Chapter 6's provisional +8 dBm output, 60 dB fixed attenuation and assumed 1 dB total cable loss; confirm all inputs before connection. TDD shared-port networks need additional cross-path budgets.*

3. Use the four existing conducted variables from section 6.13.2. They are empty in the distributed `lab.env` on purpose. Its untested illustration uses `CABLED_TX_ATT=40`, `CABLED_RX_GAIN=30`, `CABLED_UE_TX_GAIN=40 (an attenuation from maximum on bladeRF/UHD; 0 would be full power)` and `CABLED_UE_RX_GAIN=30`; record your approved values in your private `~/lab.env` after calculating both paths. Do not automatically copy those values as a safe power plan. In particular, the name `CABLED_UE_TX_GAIN` is historical: bladeRF/UHD's `--ue-txgain` is attenuation from maximum, so zero requests maximum hardware gain, not zero transmitter output. Fixed pads must protect the receiver at that bound. Reducing the UE output means increasing that attenuation setting, subject to the verified driver range. Lime's direct-gain convention differs and is blocked by the separate source migration.

   ```bash
   # on the RAN host; preparation only, after section 6.13.2's budget and variable gate
   source ~/lab.env
   : "${CABLED_TX_ATT:?Complete the conducted power budget and lab.env first}"
   : "${CABLED_RX_GAIN:?Set the reviewed conducted gNB receive gain first}"
   : "${CABLED_UE_TX_GAIN:?Set the reviewed conducted UE transmit setting first}"
   : "${CABLED_UE_RX_GAIN:?Set the reviewed conducted UE receive gain first}"
   python3 "$KIT/book/tools/ch07-prepare.py" "$HOME/ch07-cabled" --mode cabled
   bash -n "$HOME/ch07-cabled/gnb-command.sh"
   cat "$HOME/ch07-cabled/gnb-command.sh"
   ```

   You should see, for the historical n1 cell:

   ```text
   PASS: cabled files prepared; band n1, mu 0, PRB 52, SSB start 192; nothing started
   NEXT: start only the reviewed gNB; use --ue-from-log before starting a UE
   ```

   An empty-variable guard prints its explanatory error instead; stop there. `bash -n` is silent on success. The helper stores the four approved numerical settings in `cell.json` and launch arguments. Loading `lab.env` again at launch therefore cannot silently substitute OTA gain. The gNB uses `CABLED_TX_ATT` and `CABLED_RX_GAIN`; the UE uses `CABLED_UE_TX_GAIN` and `CABLED_UE_RX_GAIN`. Serial/device selectors still resolve on their own host. The physical band/grid comes from `$GNB_CONF`; its preceding simulated twin must have passed. The compliant n1 cell prints 202, n78 516 and n257 48 only if those complete configurations were deliberately selected and commissioned. A matching flag number does not certify their hardware reach or switching.

4. With the human present and the physical budget/containment approved, start the gNB, inspect its actual flags and produce the UE command:

   ```bash
   # on the RAN host, gNB foreground terminal; HUMAN START into the protected paths
   bash "$HOME/ch07-cabled/gnb-command.sh"
   ```

   ```bash
   # on the RAN host, observer terminal; after broadcast progress
   rg -a -o 'Command line parameters for OAI UE:.*' "$HOME/ch07-cabled/gnb.log"
   python3 "$KIT/book/tools/ch07-prepare.py" "$HOME/ch07-cabled" \
     --ue-from-log "$HOME/ch07-cabled/gnb.log"
   bash -n "$HOME/ch07-cabled/ue-sim3-command.sh"
   cat "$HOME/ch07-cabled/ue-sim3-command.sh"
   ```

   You should see the same checked waveform flags as in the simulated pass and the two command-generation PASS lines. The suffix now contains the selected hardware device and the frozen conducted gains; it contains no `--rfsim` or simulator-server option. If a second PC is used, prepare its new private destination and transfer only the UE files:

   ```bash
   # on the RAN host; skip this block for a same-host UE
   ssh "$LAB_USER@$UE_HOST_IP" 'umask 077; mkdir "$HOME/ch07-cabled" && mkdir "$HOME/ch07-cabled/ue-sim3-work"'
   scp "$HOME/ch07-cabled/ue-sim3.conf" "$HOME/ch07-cabled/ue-sim3-command.sh" \
     "$LAB_USER@$UE_HOST_IP:ch07-cabled/"
   ```

   You should see successful transfer exits; confirm 700/600 permissions and the distinct UE device selector before execution.

   ```bash
   # on the UE host, UE foreground terminal; HUMAN START into the protected paths
   source ~/lab.env
   bash "$HOME/ch07-cabled/ue-sim3-command.sh"
   ```

   You should see foreground processes and private logs, as in simulation. These commands open the real radios and transmit into the approved protected paths. Wait for every section 7.9 gate. Do not reconnect pads or cables while either transmitter is active. For a 7.2x gNB, use the already reviewed Chapter 6 section 6.16 start instead of this SDR wrapper, then take UE flags from that gNB's log; the UE-side conducted protection and gates are unchanged.

5. Calibrate in small, recorded changes. Start with all pads and the approved low gains. Inspect requested/returned filter widths, sample continuity, initial-search metrics and actual received levels. **RSRP (Reference Signal Received Power)** describes reference-signal power; **SNR (signal-to-noise ratio)** compares signal power with noise. A provisional calibration goal is stable sync, RSRP roughly −95 to −70 dBm and decodable SNR, initially around 15–25 dB if the implementation's measurement supports it. These RSRP values describe reference-signal elements, while section 6.13.2's −60 to −50 dBm target describes total connector input at the bounded maximum output; they are not competing definitions of the same power. These are starting engineering targets, not 3GPP pass limits or vendor sensitivity specifications. Total connector power, per-reference-element RSRP and OAI's SSS correlation metric are different quantities; do not equate −56 dBm connector input with −56 dBm RSRP.

   If weak, stop both transmitters and review one variable: receiver gain first within the confirmed range, or a small loss reduction after recalculating the worst-case budget. Save the new settings in a fresh preparation/run directory. If strong, distorted or clipping, stop and increase fixed attenuation/reduce approved gain. **Clipping** truncates samples at a converter/numeric limit. Do not chase a high RSRP when SNR/decodes worsen. Repeat the same ping load and statistics window, confirm both directions, then **warm-soak** the physical stream, meaning keep it running long enough to observe temperature/power-dependent faults, beyond the recorded short failure interval. Record duration and errors; this chapter sets no invented durability threshold.

**Check.** Both signed power budgets are approved against confirmed limits; both streams remain continuous; the analogue-bandwidth check passes; every section 7.9 gate passes; and measured levels are stable without clipping. Mark the run “pending” until those measurements exist. For TDD additionally require correct switching/timing and zero unexplained direction-transition overruns. A conducted n1 result would not validate the failed n78 switching path. Section 6.13.2's high-SNR/low-BLER aims are engineering calibration observations; no fixed SNR alone guarantees a particular MCS. Compare actual errors, traffic and gain response at the selected numerology.

**If it goes wrong.** Very strong RX with poor decodes → compression or clipping; increase loss after stopping. No UL → inspect the separate UE-TX-to-gNB-RX path, signed offset and PRACH amplitude. Both directions fail only when the second board starts → investigate USB/CPU/power contention. An attenuator's frequency rating ends below the carrier → replace it before continuing; its printed loss is not valid everywhere.

> **With an AI agent.** Give it confirmed vendor pages/measurement bounds, component tolerances, topology and public settings. Permit arithmetic and a proposed calibration record only.
>
> ```text
> Calculate every conducted TX-to-RX path, including worst-case restored
> gain, cable/attenuator uncertainty and TDD cross-paths. Distinguish total
> power, RSRP, SNR and SSS metric. Flag provisional inputs and show margins.
> Do not energise, reconnect, reduce attenuation or change radio gain.
> ```
>
> The human verifies the actual components, wiring and measurements before accepting the physical gate.

## 7.12 Third pass: the OTA bladeRF example

**What we are doing.** We are repeating section 7.9 with antennas and the authorised physical link. **SSS (Secondary Synchronisation Signal)** helps determine cell identity after **PSS (Primary Synchronisation Signal)** detection. Its OAI correlation metric is an implementation score, not dBm or SNR.

**Why.** The notes record weak-gNB failures with the SSS metric below the fixed threshold 30000. Source `openair1/PHY/NR_UE_TRANSPORT/sss_nr.c`, around line 488, defines `SSS_METRIC_FLOOR_NR (30000)`. An actual debug capture contains:

```text
[PHY]    Failed to detect SSS after PSS, metric of SSS 20016, threshold to consider SSS valid 30000, detected PCI: 0
```

This is a receiver/search observation, not a reason to lower a source threshold. In our successful example the gNB used `att_tx 6`, approximately gain setting 73 − 6 = 67 on that bladeRF, and the UE used RX gain 35. Later guide commands use 45. The useful recorded range was 35–45, depending on level/placement; it is not a universal safe gain interval. Gain setting 67 is not +67 dBm.

**Before you start.** Simulation is complete; conducted testing is complete or honestly recorded as pending, with no claim that it passed. Chapter 5's actual site survey and written spectrum/power authorisation are current. Our demonstrated baseline is n1 FDD. TDD n78 needs its own validated rfsim tuple, switching path, suitable antennas and neighbour timing plan. The only recorded bladeRF n78 experiment failed; do not turn the n1 recipe into an n78 success claim. FR2 hardware remains unrun and needs its separate complete RF chain; its rfsim access evidence does not remove that requirement.

**Steps.**

1. With both radios stopped, label each board with its model and its role, **gNB** or **UE**. Give each board a separate USB root-controller path, or put the UE board on its own PC. Check that both boards have adequate power and airflow. Remove the two labelled attenuated FDD paths from the conducted arrangement in section 7.11 while both transmitters are disabled. Fit antennas covering both FDD frequencies and trace the labelled TX and RX leads at each board. Keep enough isolation between the gNB's transmitter and receiver to avoid FDD self-interference. For TDD, check that both radios cover the common band and follow the reviewed transmit/receive switching or shared-port arrangement.

2. Prepare the recorded OTA gain combination with the book's frequency variables:

   ```bash
   # on the RAN host; preparation only
   (
     export TX_ATT=6 UE_RX_GAIN=35 UE_TX_ATT=0
     python3 "$KIT/book/tools/ch07-prepare.py" "$HOME/ch07-ota" --mode ota
   )
   ```

   You should see:

   ```text
   PASS: ota files prepared; band n1, mu 0, PRB 52, SSB start 192; nothing started
   ```

   The helper also prints its NEXT line. Review the gNB file, then run the same start/extract/start sequence:

   ```bash
   # on the RAN host, gNB foreground terminal; HUMAN START on authorised antennas
   bash "$HOME/ch07-ota/gnb-command.sh"
   ```

   ```bash
   # on the RAN host, observer terminal; after its actual waveform message
   rg -a -o 'Command line parameters for OAI UE:.*' "$HOME/ch07-ota/gnb.log"
   python3 "$KIT/book/tools/ch07-prepare.py" "$HOME/ch07-ota" \
     --ue-from-log "$HOME/ch07-ota/gnb.log"
   bash -n "$HOME/ch07-ota/ue-sim3-command.sh"
   cat "$HOME/ch07-ota/ue-sim3-command.sh"
   ```

   You should see the checked flags and two PASS lines. For a separate UE PC, copy only the required new private files:

   ```bash
   # on the RAN host; skip this block for a same-host UE
   ssh "$LAB_USER@$UE_HOST_IP" 'umask 077; mkdir "$HOME/ch07-ota" && mkdir "$HOME/ch07-ota/ue-sim3-work"'
   scp "$HOME/ch07-ota/ue-sim3.conf" "$HOME/ch07-ota/ue-sim3-command.sh" \
     "$LAB_USER@$UE_HOST_IP:ch07-ota/"
   ```

   You should see successful transfers; confirm private modes and the correct UE board selector before starting.

   ```bash
   # on the UE host, UE foreground terminal; HUMAN START on authorised antennas
   source ~/lab.env
   bash "$HOME/ch07-ota/ue-sim3-command.sh"
   ```

   You should see the same foreground/private-log behaviour. With historical n1 defaults, waveform flags remain `-r 52 --numerology 0 --band 1 -C 2164850000 --CO -190000000 --ssb 192`; a deliberately selected compliant file changes the centre and SSB flags together as section 7.3 describes. Both compensation flags stay set. The kit guide's `5g-up --tx-att 6 --backoff "$TX_BACKOFF_DB" --rxgain "$RX_GAIN"` is the launcher spelling; `nr-softmodem` itself uses indexed RU/L1 arguments. Do not pass launcher flags directly to the modem.

   `ran/scripts/5g-up.sh` internally builds `RF_ARGS=(--RUs.[0].sdr_addrs "*:serial=$GNB_SERIAL" --RUs.[0].att_tx "$TX_ATT" --RUs.[0].max_rxgain "$RXGAIN")` and passes `--L1s.[0].tx_amp_backoff_dB "$BACKOFF"`. Those names are the launcher's internal variables; the reader supplies the `lab.env` values via its flags. It also probes boards, starts captures and runs a watchdog. We use the direct prepared command here to keep one foreground test lifetime. Do not run it alongside an existing launcher or service. Chapter 6 sections 6.11–6.12 explain the full launcher and its stop/progress gates.

3. Pass the full section 7.9 sequence and retain ping results before changing gain. The historical 59/60 result followed the three patches and explicit PDU configuration. Its earlier centre frequency differed from the current book cell; the guide supplies the later 2164.85 MHz command. We have not silently presented the earlier run as a new measurement at this frequency. The radio dropped off USB after roughly 8.5 minutes, so the result establishes short-run connectivity and a reliability fault, not a completed long soak.

**Check.** Require the complete per-gate record, packet summary, stable samples and measured/approved RF level for the actual site. Repeat the observation through the intended operating duration. If low TX produces the threshold failure, adjust one approved setting or placement at a time and retain the original evidence. Conducted mode's noise/leakage conditions and simulation's model-noise values are not OTA gain calibrations.

**If it goes wrong.** SSS metric below 30000 → compare source patches, bandwidth/grid and real signal/interference before approved gain adjustment. Initial sync works but SIB1 repeatedly NACKs → return to Chapter 5's control/data frequency occupancy investigation. USB drops → stop, inspect supply/cooling/controller health with the human, then use a new run; increasing gain worsens that failure mode.

> **With an AI agent.** Give it sanitised SSS/decode/stream observations, public settings and the earlier mode results. Permit diagnosis only.
>
> ```text
> Compare our simulated, conducted and OTA gates. Explain the fixed SSS
> threshold and separate gain setting from dBm. Do not lower thresholds,
> retune, start a transmitter or change power. Identify whether evidence
> supports a short packet pass, a stability failure or both.
> ```
>
> The human controls every antenna, frequency and gain change and verifies the repeated packet gate.

## 7.13 Read the statistics and packet watcher without overstating them

**What we are doing.** We are using two kit Python tools as supporting observations, not replacing protocol gates. **MAC (Medium Access Control)** schedules radio traffic. **RNTI (Radio Network Temporary Identifier)** labels a current radio context. **PH (power headroom)** reports available transmit-power margin. **PUSCH (Physical Uplink Shared Channel)** carries scheduled uplink data. A **pcap (packet capture)** file stores packets with timestamps and a declared link-layer format.

**Why.** `tools/oai_ue_stats.py` parses the gNB log, while `tools/watch_ue.py` follows packets. They see different boundaries and have different assumptions. A precise-looking parser output does not make its assumptions true for every numerology or capture interface.

**Before you start.** Keep original logs/captures private. For simulated, conducted and OTA comparisons use comparable traffic and observation windows. For TDD/other numerologies verify the log cadence before treating inferred wall time as measured time. The statistics tool cannot turn model noise into calibrated RF power.

**Steps.**

1. Read the statistics parser's key timing lines:

   ```python
   T0 = dt.datetime.strptime(start, "%H:%M:%S")
   if "Frame.Slot" in line: fs += 1; now = T0 + dt.timedelta(seconds=8 + fs * 1.28); continue
   ```

   The real source places other statements on the first line too; these are the relevant statements. It strips ANSI terminal-colour escapes, groups by RNTI, collects RSRP/PH/out-of-sync counts, DL/UL MCS/BLER and UL SNR, then differences cumulative MAC bytes over the inferred window. **ANSI escapes** are terminal formatting bytes. It skips contexts with fewer than three status samples. It does not count individual transmitted transport blocks independently, and its arithmetic averages are not necessarily traffic-weighted. Its documented time accuracy is roughly ten seconds for the source runs; the hard-coded eight-second start offset and 1.28-second cadence are assumptions. Midnight-spanning windows are not handled as a full date timeline.

   To inspect an entire prepared simulator log without inventing a start timestamp, deliberately choose an artificial start/window:

   ```bash
   # on the RAN host; offline inspection of the stopped simulated run
   python3 "$KIT/tools/oai_ue_stats.py" "$HOME/ch07-sim/gnb.log" 00:00:00 00:00:00 23:59:59
   ```

   You should see zero or more `RNTI` reports with `RSRP dBm`, `UL SNR dB`, `PH dB`, DL/UL MCS/BLER and MAC-byte differences. Zero reports means insufficient/mismatched status records, not zero traffic. This whole-file convenience has artificial times; do not quote its apparent throughput/duration as a measured result. Use recorded actual start/window times only after verifying the cadence for that run. Repeat on `ch07-cabled/gnb.log` and `ch07-ota/gnb.log` in order. Dynamic RNTIs can change after reconnection; join them to subscriber evidence privately rather than assuming one RNTI permanently identifies SIM3.

2. Understand the watcher before invoking it. Its real line `f.seek(0, 2)` starts at the file's current end, so it sees only packets appended afterwards. `struct.unpack("<IIII", ...)` assumes little-endian classic pcap packet headers. The packet test `p[0] >> 4 != 4` assumes each record starts at an IPv4 header. An Ethernet pcap from a LAN NIC does not meet that assumption merely because the filename ends in `.pcap`. It scans SCTP payload bytes for recognisable NAS markers rather than fully decoding NGAP, and does not filter those N2 messages to just one identity. It filters inner N3 addresses for the requested UE, detects **SIP (Session Initiation Protocol)** call/signalling text and **DNS (Domain Name System)** queries, then stops 25 seconds after the first matching outgoing SIP INVITE or at its duration limit. An INVITE requests a call. **IMS (IP Multimedia Subsystem)** is the multimedia service architecture covered in Chapter 9. This chapter's ping is not SIP and will not produce an INVITE.

3. If a packet timeline is needed, prepare a new raw-IPv4 derivative with `book/tools/ch07-pcap-raw.py`. It does not capture packets or edit originals. It recognises little-endian classic pcap containing Ethernet, Linux cooked v1/v2 or raw IPv4, strips the link headers (including tagged Ethernet), preserves timestamps and writes a new exclusive-created file. **Linux cooked capture** is the synthetic link header used by some Linux capture interfaces; it is not raw IP. It rejects pcapng, big-endian pcap and unsupported formats. `--follow` waits for complete appended records.

   With a human-approved N2/N3 capture already being written to the selected mode's directory, run the converter, then the watcher in another terminal. Section 6.11's capture command uses `dumpcap -F pcap`; use that established human capture workflow and its actual selected interface. This watcher is optional for all three modes and is not a reason to start another capture on a live host without ownership:

   ```bash
   # on the RAN host; follow an already running simulated-mode capture
   python3 "$KIT/book/tools/ch07-pcap-raw.py" \
     "$HOME/ch07-sim/n2n3.pcap" "$HOME/ch07-sim/n2n3-raw.pcap" --follow
   ```

   You should see:

   ```text
   PASS: RAW IPv4 output header ready; input unchanged
   ```

   ```bash
   # on the RAN host, another terminal; actual UE IPv4 is learned on its host
   python3 "$KIT/tools/watch_ue.py" "$HOME/ch07-sim/n2n3-raw.pcap" \
     "" "$(ssh "$LAB_USER@$UE_HOST_IP" "ip -4 -o addr show dev oaitun_ue1" | awk '{split($4,a,"/"); print a[1]}')" 1
   ```

   You should see a `watching` banner and any newly observed recognised events, followed by its summary. The empty first address argument disables IMS-address matching: this source accepts a string and never matches an empty string against a decoded IPv4 address. This UE requests internet only and has no assigned IMS address. If SIM3 runs locally, obtain the address locally rather than SSH to a different host. This command is supporting inspection, not a source of truth for all packets. `NO INVITE from the handset in the window` is the tool's literal summary wording; during a data-only software-UE test it is expected and says nothing adverse about ping. Stop the converter with Ctrl-C after the watcher/test ends. For conducted/OTA use their matching new capture paths, in that order. No captured secret or payload should enter an agent prompt.

**Check.** Statistics are interpreted within their cadence/sample limits; watcher input is actually raw IPv4 and new packets arrive after its start. Packet gates still come from `ping -I oaitun_ue1`, address checks and both ends' logs. A quiet or unparsable watcher is not proof that the UE sent no traffic.

**If it goes wrong.** Empty stats → inspect expected status-line format and sample count. Implausible throughput/time → reject the cadence inference. Empty watcher → check link type, end-of-file start, IPv4 and encrypted/fragmented signalling limitations before blaming the radio. Never relabel Ethernet as raw with a header-only edit: the Ethernet bytes must actually be stripped.

> **With an AI agent.** Give it tool source and selected summary output only. Allow parser review and offline derivative files.
>
> ```text
> Explain these tools' timing, link-layer, filtering and end-of-file
> assumptions. Identify which reported metrics are measured, inferred or
> unsupported. Preserve original evidence. Do not request payloads, raw UE
> startup logs, credentials or new hardware/core actions.
> ```
>
> The human verifies input provenance and the independent packet gates.

## 7.14 Diagnose the first failed boundary and stop cleanly

**What we are doing.** We are matching the known fault history to the first missing gate and stopping only the owned test. A **watchdog** automatically restarts a failed/stalled process; a **signal** requests an action from a running process. `SIGINT` requests interruption/clean exit.

**Why.** An unexplained restart destroys the failure boundary. An overbroad stop can also terminate the shell issuing it. Our notes specifically warn that `pkill -f` can match the calling shell's command line. Exact-name matching is the safer documented modem stop on a dedicated test host, but it still affects every matching modem on that host.

**Before you start.** Know which host owns each modem and whether a launcher/service watchdog exists. Simulation, conducted and OTA follow the same orderly UE-then-gNB stop, while the human retains responsibility for physical transmitters in the latter two modes. With TDD, stop both peers rather than interpreting a missing-direction stream as a valid partial cell.

**Steps.**

1. Use the fault boundary before changing anything. **NACK (negative acknowledgement)** means a failed-decode indication here. SIB1 NACK with an otherwise synchronised UE was fault R8; the real line is `Got NACK on NR-BCCH-DL-SCH-Message (SIB1)`. **BCCH (Broadcast Control Channel)** is the logical broadcast channel, and **DL-SCH (Downlink Shared Channel)** is the transport carrying it in that message name. Chapter 5 section 5.9 traces interference on the scheduled SIB1 region. **CORESET (Control Resource Set)** is the downlink control allocation; **PDSCH (Physical Downlink Shared Channel)** carries scheduled DL data. R13's `PDSCH is overlapping CORESET` assertion came from CORESET#0 index 0 in our narrow n1 tuple. Retain index 7 there. Do not apply “never index 0” to every band: the real n257 32-PRB X410 reference uses index 0 with different geometry. TDD n78's 106-PRB reference uses 12. Recalculate the whole control/data placement when changing the cell.
2. For board drop-off around the recorded 8.5-minute mark, preserve stream/kernel evidence privately and stop. Heat/power/USB are candidates recorded in R11, not an authenticated diagnosis of every future disconnection. A powered hub/cooling/reduced approved gain needs a new stability run; no cabled reliability improvement is recorded. For a duplicate IMSI, stop the competing software UE or phone as agreed and restore separate ownership; do not erase the database to force a win.
3. Stop each foreground command with Ctrl-C in its own terminal. If a separate observer must stop it on an otherwise dedicated test host:

   ```bash
   # on the UE host; human stops all nr-uesoftmodem processes on this test host
   sudo pkill -INT -x nr-uesoftmodem
   ```

   ```bash
   # on the RAN host; after its launcher/watchdog has been stopped, if any
   sudo pkill -INT -x nr-softmodem
   ```

   You should see no `pkill` output on a normal successful signal request. Wait for the process to exit and observe its private shutdown log. If Chapter 6's `5g-up` owns the gNB, use that chapter's `5g-down` workflow first; signalling only the modem invites the watchdog to restart it. `5g-down.sh` explicitly stops its recognised launcher/service before the modem and captures, and can affect every matching process, so it is not a selective multi-test stop. Do not copy unanchored `pkill -f` patterns. Escalate to TERM/KILL only for an actually hung, owned process after preserving evidence; a forced kill is not a successful clean shutdown.

**Check.** On each test host:

```bash
# on each test host; read-only post-stop check
pgrep -x nr-uesoftmodem
pgrep -x nr-softmodem
```

You should see no matching processes on these dedicated test hosts; `pgrep` returns status 1 when none exists. On a shared host inspect only the known test process/lifetime rather than adopting this all-process gate. Confirm no watchdog restarts it. Record any leftover tunnel interface as stale and recheck allocation after the next run; do not accept yesterday's IP as today's session gate.

**If it goes wrong.** Modem returns immediately → stop its owner/watchdog. Shell disappears → inspect the overbroad pattern before retrying. Hardware vanishes → keep transmitters stopped and involve the human; do not probe/reset a surviving board still serving a live cell. All modes require a fresh evidence directory on the next attempt.

> **With an AI agent.** Give it process ownership, the intended stop boundary and sanitised first-failure excerpts. Permit read-only checks only until a human stops the test.
>
> ```text
> Identify the first failed gate and the exact process owner. Explain a
> bounded clean-stop procedure without pkill -f. Do not stop a live core,
> probe a board or signal unrelated modem/capture processes. Keep failed
> evidence and show the actual post-stop process check.
> ```
>
> The human verifies transmitter state and accepts shutdown evidence on every involved host.

## 7.15 Chapter gates, terms and hand-off

Keep separate results for each mode and variant:

- [ ] SIM3 is unique, provisioned and not active in a phone; private UICC/log files are protected.
- [ ] Band, duplex, grid, signed offset and SSB start derive from actual source/configuration fields.
- [ ] All three patches are present, reviewed and included in the identified UE executable.
- [ ] Simulated baseline passes sync, MIB, SIB1, RA, RRC, registration, PDU, interface and packet gates.
- [ ] Noise and multiple-UE results contain measurements or explicit pending/failure records.
- [ ] The known n78/n257 loopback RRCSetup gates are distinguished from each new channel-model/live-core/session run; remaining gates are explicitly pending until observed.
- [ ] Conducted budgets, vendor limits, wiring and calibration are verified; no unrun cabled success is claimed.
- [ ] OTA uses authorised surveyed spectrum, approved gain and a stable stream; short packet success is distinct from endurance.
- [ ] Every test stops cleanly; original evidence is retained and all shared copies are sanitised.

### 7.15.1 Terms introduced in this chapter

- 5G; cell; core; TX; RX; antenna; process — fifth-generation mobile networking; configured radio service area; access/packet network software; transmission; reception; radio-wave coupling component; running program.
- Hz; kHz; MHz; GHz; ms; Msps; bit; Mbit/s — cycles per second; thousands/millions/billions of cycles per second; thousandth of a second; million complex sample pairs per second; binary digit; million bits per second.
- Digital backoff; filter; waveform; precoding — numerical amplitude reduction before conversion; selected-frequency passband component; time-varying signal; mapping transmit streams to antenna signals.
- Initial access; authentication; driver; firmware; ADC; DAC — cell discovery/uplink establishment; key-based identity check; device-control software; device-resident code; analogue-to-digital converter; digital-to-analogue converter.
- PC; LAN; SSH; scp; JSON; exact fractions; backend — personal computer; local area network; encrypted remote session protocol; secure file-copy command; structured named-field text; arithmetic retaining rational values; device implementation behind a common interface.
- OAI; NR; UE; gNB; RAN — OpenAirInterface; New Radio; subscriber equipment; 5G base station; radio access network.
- RF; SDR; OTA; PHY — radio-frequency signal path; programmable sampled radio; over-the-air transport; physical layer.
- DL; UL; FDD; TDD — downlink; uplink; frequency-separated duplex; time-separated duplex.
- Band; FR1; FR2; mmWave — operating frequency/rule set; lower NR range; higher NR range; millimetre-wave operation.
- SDL; SUL; NR-U; CBRS; NTN — supplementary downlink; supplementary uplink; NR unlicensed operation; named shared-access framework; non-terrestrial network.
- Subcarrier; SCS; numerology; PRB; point A — waveform frequency component; component spacing; spacing/timing index; twelve-subcarrier resource block; grid reference origin.
- ARFCN; NR-ARFCN; raster; GSCN; SS_REF — encoded radio reference; NR encoding; allowed positions; synchronisation channel number; SSB reference frequency.
- SSB; PSS; SSS; PBCH; MIB; SIB1 — synchronisation/broadcast block; primary/secondary synchronisation signals; physical broadcast channel; master broadcast information; first system-information block.
- Timing advance; N_TA_offset — uplink arrival alignment; related fixed timing offset expressed/converted according to the source.
- Radio frame; slot; OFDM; cyclic prefix; buffer; I/Q — 10 ms interval; scheduling time unit; orthogonal multicarrier waveform; repeated symbol prefix; stored samples; complex-sample components.
- BWP; CORESET; PDSCH; PUSCH — bandwidth part; downlink control allocation; scheduled downlink/uplink shared channels.
- RA; PRACH; preamble; Msg1–Msg4; CBRA — random access; access-preamble channel; known detection sequence; four access messages; contention-based access.
- RRC; RRC_CONNECTED; NAS; registration; PDU session — radio-control protocol; connected state; UE/core signalling; access-context establishment; connection to a packet service.
- SIM; UICC; IMSI; K/Ki; OPc; authentication AMF — subscriber application; card platform; subscription identity; long-term key; derived operator value; authentication-management field.
- PLMN; MCC; MNC; TAC; PCI; DNN; S-NSSAI; SST; SD; slice — network identity; country/network codes; tracking-area code; physical identity; data-service name; slice selector; service type; differentiator; logical service grouping.
- Core AMF; SMF; UPF — access manager; session controller; subscriber packet forwarder.
- N2; NGAP; NG Setup; N3; GTP-U; GPRS; N5; PCC — access-signalling interface/protocol/setup; user-data interface/tunnel; historical General Packet Radio Service name; policy interface; policy/charging rules.
- IP; IPv4; TCP; UDP; SCTP; ICMP; DNS; SIP; INVITE — packet addressing; its four-octet version; stream transport; datagrams; association transport; control/echo messages; name service; call signalling; call request.
- TUN; oaitun_ue1; network namespace; veth; Ethernet; USB; root hub; CPU — virtual IP interface; first OAI UE tunnel name; isolated networking context; virtual Ethernet pair; wired packet link; peripheral bus; controller root; processor.
- USRP; UHD; LimeSuite; libconfig — radio family; its driver framework; Lime native library; structured OAI configuration syntax.
- Gain; attenuation; dB; dBm; compression; clipping; damage limit — signal-level change; reduction; ratio; milliwatt-relative power; lost linearity; truncated amplitude; absolute input limit.
- Coax; 50-ohm impedance; SMA; DC block; termination; RF shield box; IF — screened cable; matching condition; coax connector; DC isolation; matched load; screened phone enclosure; converter intermediate frequency.
- Sample rate; RF bandwidth; frequency-offset compensation; Doppler; beamforming; beam management — samples/s; analogue passband; oscillator-error correction; motion frequency shift; directional combining; beam selection/tracking.
- RSRP; SNR; BLER; MCS; MAC; RNTI; PH; AWGN; TDL — reference power; signal/noise ratio; block failure fraction; modulation/coding choice; scheduling layer; radio-context identifier; power margin; noise model; multipath tap model.
- Git; worktree; patch; reverse application; CMake; linking; SHA-256; CI — history tool; isolated checkout; text change; inverse applicability check; build driver; binary assembly; content checksum; automated integration testing.
- Libconfig group/list; fixed-point; foreground; noclobber; watchdog; signal/SIGINT; pcap; ANSI escapes; Linux cooked capture — configuration structures; scaled integer arithmetic; attached command lifetime; overwrite refusal; automatic restart owner; process request/interruption; packet record format; terminal colour bytes; Linux synthetic capture header.
- O-RAN; O-RU; split 7.2x; fronthaul — open RAN interface architecture; its radio unit; a within-PHY functional boundary; processing-to-radio transport.
- PTP; S-plane; DPDK; NIC; isolated CPU cores — timing protocol; synchronisation plane; packet-processing kit; network interface controller; processors reserved from unrelated workloads.
- C-plane; U-plane; M-plane; Category A — radio-resource control; radio-data transport; unit management; the O-RU category with precoding retained on the distributed-processing side.
- Channel raster; CORESET#0; CRB; RB; symbol; guard symbols — permitted carrier references; initial control region; point-A-numbered block; twelve-subcarrier block; waveform interval; intervals reserved for direction change.
- BCCH; DL-SCH — logical broadcast control channel; downlink shared transport channel.
- Sensitivity; warm-soak; KPI; NACK — minimum input meeting a stated error criterion; sustained run observing thermal/power faults; key performance indicator; failed-decode indication.
- 3GPP; IMS — cellular standards partnership; multimedia service architecture.
- UERANSIM — core-oriented UE/gNB simulator without the NR waveform PHY.

### 7.15.2 Sources and verification limits

Primary kit sources are [UE examples](../ran/config/ue/), [three patch files](../ran/oai/patches/), [build script](../ran/oai/build.sh), [launcher](../ran/scripts/5g-up.sh), [stop script](../ran/scripts/5g-down.sh), [statistics parser](../tools/oai_ue_stats.py), [packet watcher](../tools/watch_ue.py) and [Appendix A](appendix-a-patch-series.md). The kit’s [n1 frequency helper](../ran/site/nr-arfcn.py) is specific to n1.

OAI source at tag `2026.w11` (commit `c1462838`) includes `common/utils/nr/nr_common.c` (`nr_bandtable[]`), the RF backends, UICC/NAS, synchronisation and PRACH code, RF simulator and channel-model documentation, the FR1, FR2 and NTN reference configurations, and `doc/analog_beamforming.md`.

Chapter 6 records loopback rfsim access on n1 (SSB 202), n78 (516), n257 (48) and the n77 twin of the 7.2x reference through RRCSetup without a core. The over-the-air UE test passed a short packet exchange before the board became unreliable.

### 7.15.3 Where we go next

[Chapter 8 — SIM cards and commercial handsets](08-sims-and-commercial-handsets.md) replaces the inspectable software subscriber with real cards and phones. Carry the successful software/core configuration, reserved identity plan, source/build record and the first-failure gate method with you. Return SIM1/SIM2 to their phone owners after any multi-UE experiment. Keep SIM3 for software tests and retain the conducted/OTA limits honestly alongside the evidence.

# Chapter 5 — Spectrum survey and radio planning

```bash
# on every host used in this chapter
source ~/lab.env      # every terminal, every host, every chapter
```

**At the end:** you will have a receive-only survey of both directions of your proposed radio band, repeated observations of its interference, ranked quiet intervals, and a reviewed frequency worksheet for the cell. You will understand why finding a synchronisation signal does not prove that a phone can read the cell's system information. You will also have two reusable survey helpers that work with several receiver families.

**Time needed:** allow a working day to learn the instruments and establish a repeatable antenna and gain arrangement. Then collect observations throughout at least one representative day, including busy periods. These are planning allowances, not measured execution times. A short survey is useful for rejecting a bad channel; it is weaker evidence for accepting one.

**Hardware needed:** the prepared **RAN (Radio Access Network)** host, the computer that processes the radio connection; an independent **SDR (software-defined radio)** receiver, hardware that converts radio signals into samples processed in software; an antenna, suitable cable and any necessary receive filter or attenuator; the intended phones' specifications; and written spectrum authorisation. Any receiver that covers the frequencies and supplies usable measurements can contribute. A receiver suitable for surveying is not necessarily capable of running the base station. Do not open the board currently owned by a running modem.

**OAI (OpenAirInterface)** is the open-source radio implementation built in Chapter 4. **RX** means receive and **TX** means transmit in instrument commands and port labels. This chapter measures reception; Chapter 6 owns the later transmitter launch.

**Depends on:** Chapter 0's variable, safety and evidence conventions, especially sections 0.3–0.6; Chapter 1's hardware planning in section 1.8; Chapter 2's prepared RAN host in section 2.10; and Chapter 4's working software/simulator gates in sections 4.8–4.9. **RF (radio frequency)** means the physical electromagnetic signal, rather than the computer-network packets carrying a subscriber's data. Offline analysis needs no connected radio. All hardware commands below are for the human operator to run in an agreed receive-only session.

## 5.1 Choose the intersection of what is possible and permitted

**What we are doing.** We are selecting a **band**, a specified interval or pair of intervals in which the radio technology operates, before selecting a particular **carrier**, the radio waveform occupying a channel within that band. **5G** means fifth-generation mobile networking. **NR (New Radio)** is its radio technology. **SA (Standalone)** means that the NR radio connects directly to a 5G core. A **gNB (next-generation Node B)** is an NR base station. A **UE (User Equipment)** is a subscriber device such as a phone or software modem.

**Downlink (DL)** means gNB towards UE. **Uplink (UL)** means UE towards gNB. **FDD (Frequency Division Duplex)** separates those directions in frequency, usually allowing simultaneous operation. **TDD (Time Division Duplex)** shares a frequency range between directions at different times. **Duplex spacing** is the separation between paired DL and UL reference frequencies. In this book, `UL_OFFSET_HZ` is signed: UL minus DL. For band n1 it is −190 MHz. Reversing that sign selects the wrong receiver range.

**Why.** Four constraints intersect. The band must be authorised at your site; the SDR must cover both necessary frequencies and the required instantaneous bandwidth; the antennas and filters must work there; and the exact phone variant must support NR SA in that band. A band name on a modem chipset's specification does not establish that the finished phone enables it. A quiet trace cannot grant spectrum rights. The band and power you transmit at must be authorised for your site by your national regulator; get that in writing first.

Our first n78 trial illustrates the hardware constraint. The fault register records more than seventeen thousand receive overruns and antennas that did not cover 3.6 GHz. An **overrun** means incoming samples arrived faster than the receiving software could retain them. Neither that trial nor a silent phone could establish interoperability. We moved to the supported FDD arrangement and investigated the spectrum separately.

**Before you start.** Know the intended site, authorised bands and power limits, receiver model, antenna coverage and handset model/region. **Instantaneous bandwidth** is the span observed at one tuning, rather than the much larger span assembled by retuning. Record whether the receiver can observe the required ranges at all. An RTL-SDR covering roughly 24 MHz–1.7 GHz cannot survey this book's n1 DL at 2.1 GHz.

**Steps.**

1. Read the receiver's actual model specifications and its driver-reported frequency, sample-rate, gain and antenna ranges. Save the observations using section 5.5. **bladeRF**, **LimeSDR** and **HackRF** name different radio hardware families; **USRP (Universal Software Radio Peripheral)** names another family. Their limits differ by model. **RTL-SDR** identifies inexpensive receivers based on compatible television-tuner hardware; tuner variants have different limits.
2. On each phone, open its system settings, then its device-information page. Record the model code and region variant, not a subscriber identity or equipment identifier. Compare that code with the manufacturer's band list and SA support statement. Distinguish an NR `n1` entry from a `B1` entry for **LTE (Long-Term Evolution)**, the earlier radio technology commonly associated with fourth-generation networks. Check that a band listing refers to SA operation, not only to **NSA (Non-Standalone)** operation anchored by a previous-generation network. Operator firmware, regional software and subscription settings can restrict what a phone actually attempts.
3. If the manufacturer list is incomplete, obtain a supported-band capability report through the phone vendor's documented diagnostic route. **UE capability** is the set of radio features a UE reports to a network. A capability report requires a suitable existing connection; it is not a prerequisite you can always obtain from a phone that has never attached. Do not invent a universal service-menu code. Preserve the model-specific reference with the worksheet and leave unresolved support as an open gate.
4. Write down the intersection, the signed UL offset, nominal channel bandwidth and intended subcarrier spacing. For the supplied lab defaults this is n1, FDD, DL 2110–2170 MHz, UL 1920–1980 MHz, 10 MHz nominal channel and 15 kHz spacing. A band range is not a declaration that your authorisation covers its whole width.

![Figure 5-1: Survey workflow and review gates](images/diagrams/ch05-survey-workflow.svg)
*Figure 5-1: Repeat both FDD directions, preserve evidence, then check the resource grid and system-information placement before the human launches a cell.*

**Check.** The worksheet must contain the authorisation reference, receiver coverage in both directions, antenna/filter coverage, exact handset variant and NR SA band support. Require a source for each entry. An unresolved entry fails this gate even if all the software commands pass. No command can turn missing written authority into a pass.

**If it goes wrong.** A phone does not list the network → band support, SA enablement, synchronisation, system information or network selection may be failing → first establish which of those is evidenced. Do not infer an RF defect from a handset menu alone. A receiver cannot tune the band → use suitable receiving hardware or choose another authorised intersection; changing an analyser's axis labels does not extend its tuner.

> **With an AI agent.** Give it public model specifications, the authorised limits without private identities, this chapter and your worksheet. Permit file reading and arithmetic only.
>
> ```text
> Review this proposed band against the receiver ranges, antennas, handset
> model/region and written authorised limits. Distinguish NR SA from LTE/NSA.
> List missing evidence. Do not open an SDR, change frequency/gain, contact
> the core, install firmware or start a transmitter. Show the intersection
> and signed UL-DL offset with sources; leave unsupported claims unresolved.
> ```
>
> You verify the authorisation and phone variant yourself. The agent must show its evidence, not merely say that a model supports 5G.

## 5.2 Understand what a spectrum measurement means

**What we are doing.** We are building the vocabulary needed to distinguish a real carrier from receiver artefacts. A **spectrum** describes signal power versus frequency. A survey is a measurement with a particular antenna, location, gain, bandwidth and time; it is not a timeless picture of a band.

**Why.** We measured external levels changing by about 10 dB within minutes. Our gain sweep also shows that increasing receive gain eventually reduced useful signal quality. Without units, headroom and time context, both effects can be misread as improvements or failures of the transmitter.

### 5.2.1 Frequency, wavelength and antennas

**Frequency** is the number of cycles per second. **Hz (hertz)** is one cycle per second; **kHz**, **MHz** and **GHz** are respectively one thousand, one million and one billion hertz. **Wavelength**, written λ, is the distance a wave travels in one cycle. In free space, λ = c/f, where c is approximately 299,792,458 metres per second and f is frequency in Hz. At 2164.85 MHz the wavelength is approximately 0.1385 metres. A quarter of that is approximately 34.6 millimetres. These are calculated dimensions, not instructions to cut a finished antenna without considering its construction and matching.

An **antenna** converts between guided electrical energy and a radiated electromagnetic field. Its **polarisation** describes the field orientation. Rotating a receive antenna relative to the transmitting antenna can change the measurement substantially. **Antenna gain** describes how strongly an antenna concentrates radiation/reception in a direction relative to a reference; it does not create power. **dBi** is antenna gain relative to an ideal isotropic radiator, a reference that radiates equally in all directions. An antenna advertised for another band can reject the signal we are trying to find.

**Impedance** describes the electrical relationship between voltage and current at a port. SDR systems commonly use nominal 50-ohm paths; an **ohm** is a unit of electrical resistance/impedance. **Matching** reduces unwanted reflection at discontinuities. A connector that screws on is not proof of matching, correct gender or frequency coverage. Cable loss and filter insertion loss reduce received power. An **attenuator** deliberately reduces signal level. A **filter** passes some frequencies while suppressing others. Put a suitable receive filter before the receiver if strong out-of-band signals overload it; software cannot reconstruct information already destroyed in the analogue front end.

**Bandwidth** is a frequency span. Keep three meanings separate: the nominal radio-channel width, the receiver's analogue filter width and the sample stream's represented span. A 10 MHz NR channel with this book's 52 resource blocks has a 9.36 MHz resource grid; a 15.36-million-sample-per-second capture spans a still wider interval. None of those numbers is interchangeable with the antenna's usable frequency range.

### 5.2.2 Power, ratios and references

**Power** is energy per unit time, measured in **W (watts)**. **mW (milliwatts)** are one thousandth of a watt. **dBm** expresses power relative to 1 mW: P(dBm) = 10 log10(P(mW)). Thus 0 dBm is 1 mW, 10 dBm is 10 mW, −10 dBm is 0.1 mW and −30 dBm is 0.001 mW. The minus sign describes a small positive physical power, not negative energy.

**dB (decibels)** express a ratio: 10 log10(P2/P1) for powers. A 3 dB increase is approximately twice the power; 10 dB is ten times; 20 dB is one hundred times. For amplitudes under equal impedance, use 20 log10(A2/A1), because power is proportional to amplitude squared. Adding 10 dB gain to −80 dBm ideally gives −70 dBm at the next measurement point. Real gain stages add noise and can overload.

**dBFS (decibels relative to full scale)** compares digital sample level with a specified converter/software full-scale reference. It is not dBm at the antenna connector. Converting it to dBm requires calibration for frequency, gain stages, filters, sample scaling and the definition of measured power. **Calibration** establishes a measured relationship to a reference. Do not add a guessed constant to make an uncalibrated survey appear absolute. The helper labels raw-sample spectra `dBFS/Hz`; imported native CSV spectra remain `native_db` because their calibration and normalisation are backend-dependent.

**PSD (Power Spectral Density)** expresses power per unit frequency, such as power per hertz. Integrating a PSD across frequency gives power when the scaling and reference are correct. A displayed “dB” FFT bin might instead be power in that bin. Changing FFT length can therefore change a displayed noise level without changing the analogue noise. Always retain the bin width and unit with the values. Averaging decibels directly is not the same as averaging power: convert dB to linear power, average, then take the logarithm.

The **noise floor** is the baseline against which signals are judged. It includes receiver noise and, in an actual room, unresolved external energy. **Interference** is unwanted received energy that impairs the desired reception. **SNR (Signal-to-Noise Ratio)** compares desired signal power with noise power in the same measurement bandwidth. A spectrum height above a percentile baseline is a detection statistic; it is not automatically the demodulator's SNR. If the “noise” region contains another transmission, a reported SNR becomes interference-limited.

### 5.2.3 I/Q, sampling, FFT and resolution

An **I/Q sample** contains an in-phase value I and a quadrature value Q. Together they form the complex number I + jQ, where j² = −1. They retain amplitude and phase, permitting software to distinguish frequencies above and below the tuned reference. **Baseband** is the frequency-translated representation processed around zero frequency. A **sample rate**, fs, is the number of complex sample pairs per second. **Msps** means million samples per second; here it means complex pairs, not twice that many independent RF bandwidth samples.

The **Nyquist condition** requires sufficient sampling to represent the filtered signal without ambiguity. For a complex baseband stream at fs, the nominal represented interval is −fs/2 to +fs/2. For a real-valued low-pass stream, the familiar maximum frequency is fs/2. **Aliasing** folds otherwise indistinguishable frequencies into the sampled interval. The analogue filter and any digital decimation must reject unwanted energy before it folds. In practice we discard the capture edges because filters roll off; their reduced sensitivity must not be labelled quiet spectrum.

An **FFT (Fast Fourier Transform)** efficiently calculates a discrete Fourier transform, separating a finite set of time samples into frequency bins. For an FFT of N samples, bin spacing is Δf = fs/N. At fs = 15.36 Msps and N = 4096, Δf = 3750 Hz. This says where bins are placed, not that two arbitrary signals 3750 Hz apart can always be resolved.

**RBW (Resolution Bandwidth)** describes the effective frequency selectivity of a spectral measurement. In our FFT analyser it depends on sample rate, FFT length and the **window**, the weighting applied to samples before transforming. A **Hann window** reduces spectral leakage from a finite observation at the cost of a wider main lobe. **Spectral leakage** spreads energy from a tone into neighbouring bins when the observation does not contain an exactly periodic segment. The Hann equivalent noise bandwidth is approximately 1.5 bin spacings for a sufficiently long window. Thus the 4096-point example has approximately 5.6 kHz noise bandwidth, even though the bins are spaced 3.75 kHz apart.

Averaging many FFTs reduces the random variation of the power estimate. It does not improve the bin spacing or turn a short dwell into day-long monitoring. **Dwell** is the observation time at one tuning. **Occupancy** here is the fraction of observed sweep epochs in which a frequency bin exceeded a detection threshold. An **epoch** is one separately counted observation. A signal present only between sweeps can escape every epoch. A short burst can also be diluted by averaging. Keep maximum traces, repeat observations and inspect suspicious intervals at longer dwell.

### 5.2.4 Gain stages, clipping and the centre spike

A receive chain can include an **LNA (Low-Noise Amplifier)**, an input stage intended to add little noise; a **mixer**, which translates frequencies; additional analogue amplifiers; an **ADC (Analogue-to-Digital Converter)**, which quantises the signal; and digital scaling. **Gain stages** are these separately adjustable level-changing stages. A driver's single gain control may distribute gain across several stages differently on different devices. **AGC (Automatic Gain Control)** changes gain automatically. For comparable surveys, use manual gain and retain its value.

**Clipping**, or ADC saturation, occurs when the analogue signal exceeds the converter's representable range. Samples hit a limit and waveform peaks flatten. This creates false spectral products and can reduce decoding quality even as the plotted signal grows. **Headroom** is the margin between current peaks and saturation. **RMS (Root Mean Square)** describes a power-related average amplitude; peaks can be much larger. An **OFDM (Orthogonal Frequency Division Multiplexing)** waveform combines many subcarriers, individual frequency components arranged for orthogonal demodulation. Their instantaneous sum can have large peaks. A comfortable RMS alone does not prove unclipped peaks.

An **LO (Local Oscillator)** provides the receiver's frequency-translation reference. **DC (Direct Current) offset** is a non-zero mean in the I/Q samples. After translation, DC appears at the receiver's tuned centre. Mixer imbalance, oscillator coupling and analogue offsets commonly create a visible central spike in direct-conversion SDRs. It is not literally guaranteed that every SDR displays one: other architectures and correction circuits can suppress it. The operational rule is to suspect a feature pinned to your own tuning centre until an offset-tuning test proves otherwise.

**LO leakage**, also called **carrier feedthrough** at a transmitter, is oscillator energy reaching the output as an unwanted narrow carrier. It remains at the transmitter's physical frequency when the independent receiver retunes. The receiver's DC spike moves with the receiver. Retune by a known small offset and compare absolute frequencies; keep the suspected external signal inside the usable filter passband. A spike moving with your receiver is not evidence of another network. A spike staying at the gNB centre may be transmitter feedthrough. A **DAC (Digital-to-Analogue Converter)** produces analogue output from transmitted samples; DAC clipping is a separate issue from receive ADC saturation.

## 5.3 Understand the NR coordinates before entering numbers

**What we are doing.** We are relating absolute radio frequencies to the grid coordinates a phone uses to find and read the cell. A **raster** is a defined set of allowed frequency reference points. NR has several rasters with different jobs. Numbers on one raster do not automatically satisfy another.

**Why.** Our original cell was visible to synchronisation processing while its essential broadcast data remained unreadable. Correct frequency arithmetic must include the allocation of that data, not merely the peak of the synchronisation block. The hardware tuner frequency, SSB frequency, point A and channel raster can all be distinct constraints.

### 5.3.1 Bands, global NR-ARFCN and the channel raster

An **operating band** defines frequency limits, duplex arrangement and associated radio requirements. Local OAI source `common/utils/nr/nr_common.c`, `nr_bandtable[]`, contains n1 UL 1920–1980 MHz and DL 2110–2170 MHz; n3 UL 1710–1785 MHz and DL 1805–1880 MHz; and n78 UL/DL 3300–3800 MHz. Their signed UL offsets are respectively −190 MHz, −95 MHz and zero. These are band definitions, not your authorised allocations.

**NR-ARFCN (NR Absolute Radio Frequency Channel Number)** is an integer representation of a frequency reference. Its general formula is:

```text
F_REF = F_REF-Offs + ΔF_Global × (N_REF − N_REF-Offs)
N_REF = N_REF-Offs + (F_REF − F_REF-Offs) / ΔF_Global
```

`N_REF` is the ARFCN. The frequency difference must divide exactly by the raster step; rounding a non-raster frequency does not validate it. Below 3 GHz, the offsets are zero and ΔF_Global is 5 kHz. From 3 GHz to below 24.25 GHz, F_REF-Offs is 3000 MHz, N_REF-Offs is 600000 and ΔF_Global is 15 kHz. Above that transition the next segment uses 24250.08 MHz, 2016667 and 60 kHz. These piecewise constants appear in OAI's `to_nrarfcn()`; NR-ARFCN uses specified integer ranges, so the high-frequency segment does not imply every intervening real frequency is a valid reference.

The **channel raster** is the band-specific set of permitted channel reference frequencies. It can be coarser than the global ARFCN grid. OAI's n1 entry includes 100 kHz raster and steps of 20 global ARFCN units. Its DL sequence starts at 422000. Being divisible by 5 kHz is insufficient to establish membership of that 100 kHz sequence.

Our as-built n1 tuple used 432970 at 2164.85 MHz. That is on the n1 synchronisation raster, but `(432970 − 422000) / 20 = 548.5` puts it off the 100 kHz channel raster. The kit helper centres the carrier on that SSB. See [section 5.8.6](#586-a-raster-compliant-replacement-for-our-own-n1-tuple) for the raster-compliant tuple that reached RRCSetup in simulation.


### 5.3.2 Synchronisation raster, GSCN and SSB

An **SSB (Synchronisation Signal Block)** groups the signals and broadcast channel used for initial cell discovery. It spans 240 subcarriers, or 20 resource blocks, over four OFDM symbols. A **symbol** is one waveform time interval carrying a set of subcarrier values. **SCS (Subcarrier Spacing)** is the separation of adjacent subcarriers. **Numerology**, μ, selects spacing and timing; spacing is 15 × 2^μ kHz. This chapter's n1 example has μ = 0 and 15 kHz SCS.

The SSB contains **PSS (Primary Synchronisation Signal)** and **SSS (Secondary Synchronisation Signal)** for initial timing and cell-identity discovery, plus **PBCH (Physical Broadcast Channel)** carrying the **MIB (Master Information Block)**. The MIB supplies initial access parameters, including indices used to find the next control region. **PCI (Physical Cell Identity)** is the physical-layer cell number; PSS selects one of three `NID2` values and SSS resolves `NID1`, giving PCI = 3 × NID1 + NID2.

The **synchronisation raster** tells a searching UE which SSB reference frequencies to examine. **GSCN (Global Synchronisation Channel Number)** labels those points. For the ordinary below-3-GHz raster used here:

```text
SS_REF = N × 1.2 MHz + M × 0.05 MHz, with M in {1, 3, 5}
GSCN = 3N + (M − 3)/2
```

**SS_REF** is the SSB reference frequency. `absoluteFrequencySSB` represents it as an NR-ARFCN, not as a GSCN. At 2164.85 MHz, N = 1804, M = 1, GSCN = 5411 and ARFCN = 432970. The two integers label different coordinate systems. The relevant n1 GSCN range is 5279–5419 for 15 kHz SSB spacing, as both the probe and OAI's `sync_raster[]` show.

Above 3 GHz in the relevant segment, SS_REF = 3000 MHz + N × 1.44 MHz and GSCN = 7499 + N. A band's allowed subset still applies. The local n78 entry is 7711–8051 at 30 kHz SSB spacing. **FR1 (Frequency Range 1)** names NR's lower-frequency operating range; **FR2 (Frequency Range 2)** names its higher-frequency range. A band's SSB case and permitted spacing are additional constraints; the simple n1 probe is not an FR2 scanner.

### 5.3.3 Point A, common resource blocks and SSB offsets

**Point A** is the frequency anchor for common resource-block numbering. A **resource element (RE)** is one subcarrier in one OFDM symbol. A **resource block (RB)** groups twelve adjacent subcarriers. A **CRB (Common Resource Block)** uses numbering relative to point A at its specified numerology. A **PRB (Physical Resource Block)** is numbered relative to a configured bandwidth part; the distinction matters when that bandwidth part starts above CRB zero. A **BWP (Bandwidth Part)** is a configured contiguous portion of the carrier that a UE uses with particular spacing and control settings.

`dl_absoluteFrequencyPointA` and `ul_absoluteFrequencyPointA` are OAI configuration names for the DL and UL anchors, expressed as ARFCNs. **offsetToCarrier** locates a carrier grid relative to that anchor; the kit's tested setting is zero. Point A is not normally the channel centre. With 52 RB at 15 kHz, the grid width is 52 × 12 × 15 kHz = 9.36 MHz. The helper places point A 26 × 180 kHz = 4.68 MHz below the centre.

**offsetToPointA** describes the resource-block distance from point A to the common block overlapping the SSB's lowest-frequency subcarrier. In FR1 it uses 15 kHz reference RB units, including when the SSB itself uses 30 kHz spacing. **k_SSB** supplies the residual subcarrier offset in the prescribed reference units. OAI's `ssb_SubcarrierOffset` calculation and MIB/PBCH signalling encode that relationship; do not equate it to a gain or a frequency in Hz.

For the n1 example, the SSB starts at SS_REF minus 120 × 15 kHz, or 2163.05 MHz. Point A is 2160.17 MHz. Their difference is 2.88 MHz = 16 × 180 kHz. Therefore `offsetToPointA = 16` and `k_SSB = 0`. The distance from point A to the SSB reference is 26 RB, because another ten RB reaches the middle of the 20-RB SSB. The introductory comment in `ran/site/nr-arfcn.py` says `offsetToPointA = 26 PRB`; its arithmetic implements the centre distance, not that field. The chapter uses the confirmed value 16.

![Figure 5-2: NR frequency-coordinate relationships](images/diagrams/ch05-rasters.svg)
*Figure 5-2: Global ARFCN, band channel raster, synchronisation raster and resource-grid offsets answer different questions. The as-built channel-raster question remains explicitly open.*

### 5.3.4 CORESET#0 and where SIB1 actually lands

**CORESET (Control Resource Set)** is a time/frequency region carrying downlink control. **3GPP (Third Generation Partnership Project)** develops the mobile-system specifications used here; **TS (Technical Specification)** identifies a specification document. **CORESET#0** is the initial region a UE derives using the MIB's `controlResourceSetZero` index and the appropriate table in 3GPP TS 38.213, clause 13. **PDCCH (Physical Downlink Control Channel)** carries scheduling control. A **search space** specifies where and when to try decoding that control. `searchSpaceZero` selects the initial monitoring arrangement; it is a separate index from `controlResourceSetZero`.

**DCI (Downlink Control Information)** is a decoded control message assigning radio resources. The **PDSCH (Physical Downlink Shared Channel)** carries downlink data, including **SIB1 (System Information Block 1)**, the broadcast information a UE needs to proceed with access. CORESET#0 is not itself SIB1. The UE finds control there, reads the assignment and then decodes SIB1's PDSCH. **ACK (Acknowledgement)** reports successful decoding; **NACK (Negative Acknowledgement)** reports failure in the feedback context. The case-study note records repeated SIB1 NACKs; it does not establish that ordinary broadcast SIB1 universally requests feedback in every NR implementation.

TS 38.213 tables 13-1 through 13-10 describe CORESET#0 combinations, selected by SSB/PDCCH spacing, frequency range and applicable minimum-bandwidth conditions. Tables 13-11 onward describe monitoring arrangements. Do not reuse row 7 across all bands. The local OAI function `get_type0_PDCCH_CSS_config_parameters()` in `openair2/LAYER2/NR_MAC_COMMON/nr_mac_common.c` explicitly selects table 13-1 for 15/15 kHz, 13-2 for 15/30, 13-3 or 13-5 for 30/15, and 13-4 or 13-6 for 30/30, before its higher-frequency cases.

For 15/15 kHz, actual source arrays include:

```c
const int32_t table_38213_13_1_c2[16] = {24, 24, 24, 24, 24, 24, 48, 48, 48, 48, 48, 48, 96, 96, 96, reserved};
const int32_t table_38213_13_1_c3[16] = { 2,  2,  2,  3,  3,  3,  1,  1,  2,  2,  3,  3,  1,  2,  3, reserved};
const int32_t table_38213_13_1_c4[16] = { 0,  2,  4,  0,  2,  4, 12, 16, 12, 16, 12, 16, 38, 38, 38, reserved};
```

These arrays are at lines 116–118 of `openair2/LAYER2/NR_MAC_COMMON/nr_mac_common.c` in the pinned source. Those columns give RB count, symbol count and RB offset. Indexing starts at zero. Entry 7 means 48 RB, one symbol and offset 16. With our first SSB RB at CRB 16, the control region starts at 16 − 16 = CRB 0 and extends through CRB 47. In `get_type0_PDCCH_CSS_config_parameters()`, around line 3882, the implementation calculates:

```c
type0_PDCCH_CSS_config->cset_start_rb = ssb_offset_point_a - type0_PDCCH_CSS_config->rb_offset;
```

The immediately following assertions require a non-negative start and `start + num_rbs <= grid_size`. Changing a table index can violate those bounds. The fault register additionally records `"PDSCH is overlapping CORESET"` for our index-zero experiment. Keep index 7 for the tested tuple. A historical note suggested trying 24-RB rows; that is a hypothesis, not a tested replacement plan.

The actual PDSCH allocation is scheduler-dependent. In `openair2/LAYER2/NR_MAC_gNB/gNB_scheduler_bch.c`, `update_rb_mcs_tbs()` at lines 249–296 skips occupied resources and calls `nr_find_nb_rb()` to choose enough RBs for the information size. It does not guarantee CRB 0–15 for every future SIB1. **TBS (Transport Block Size)** is the scheduled data-block capacity; **MCS (Modulation and Coding Scheme)** sets modulation and coding robustness. Changes to information content, MCS, timing, beam or scheduler revision can change the allocation. Check your actual DCI and SIB1 decoding, and compare the allocated frequencies with the survey.

![Figure 5-3: Anatomy of the 10 MHz carrier](images/diagrams/ch05-carrier-anatomy.svg)
*Figure 5-3: Frequency spans for the moved n1 grid. The SIB1 rectangle translates the historical 16-RB allocation to the new anchor; it is an example to verify, not a permanent scheduler promise.*

### 5.3.5 Every NR band: FR1, FR2, SDL, SUL, shared and satellite

**What we are doing.** We are listing every band OAI can configure, then reading the rest of this chapter as a method that works for any of them. Band n1 is only our example. Band n78 is only the TDD example. Your licence may be in a band neither of them describes.

The list comes from the source code of the OAI you built in Chapter 4, not from a website. A small tool, [`book/tools/ch05-bands.py`](tools/ch05-bands.py), reads three C tables directly:

- `nr_bandtable[]` and `sync_raster[]` in `common/utils/nr/nr_common.c`;
- the CORESET#0 tables `table_38213_13_*` in `openair2/LAYER2/NR_MAC_COMMON/nr_mac_common.c`.

Whatever the tool prints is exactly what your OAI build will accept.

Terms used in this section:

- **FR1 (Frequency Range 1)** is 410 MHz to 7125 MHz. Every SDR in Chapter 6 lives here.
- **FR2 (Frequency Range 2)** is the millimetre-wave range. **FR2-1** covers 24.25–52.6 GHz and **FR2-2** covers 52.6–71 GHz. **Millimetre wave (mmWave)** is the informal name: wavelengths there are around 1 cm to 5 mm.
- **SDL (Supplementary Downlink)** is a downlink-only band. It is always paired, by carrier aggregation, with a normal band that carries the uplink.
- **SUL (Supplementary Uplink)** is the reverse: an uplink-only band, usually low-frequency, added to a higher band to extend uplink range. Neither SDL nor SUL can be a stand-alone first cell, because a phone needs both directions and an SSB to find the cell. An SUL band carries no SSB at all.
- **NR-U** is NR in unlicensed spectrum (bands n46, n96, n102). It requires **LBT (listen-before-talk)**: the transmitter senses the channel before each transmission, as Wi-Fi does.
- **Shared spectrum** is spectrum a regulator assigns dynamically. One example is band n48 in a CBRS-style scheme. **CBRS** means Citizens Broadband Radio Service, a three-tier shared-access scheme for 3550–3700 MHz in which a database grants access.
- **NTN (Non-Terrestrial Network)** means NR via satellites. Bands n254–n256 are FR1 satellite bands, and n510–n512 are Ka-band satellite bands at 17–30 GHz.

**Why.** A cell plan that only works for n1 is useless to a reader whose licence is for n28 or n41, and dangerous if they copy our numbers. Three things change from band to band, and you must look each one up rather than assume it:

- **Duplex mode.** It is FDD, TDD, SDL or SUL, and OAI derives it from the band number (Chapter 6, section 6.14).
- **Rasters.** The channel raster and synchronisation raster differ by band and by subcarrier spacing.
- **Allowed spacings.** The permitted SSB and data subcarrier spacings also differ by band.

**Before you start.** You need Chapter 4's OAI tree at `$OAI_DIR`. No radio and no network are needed.

**Steps.**

1. Print the whole list from your own OAI tree:

   ```bash
   # on any lab machine with the OAI source (RAN host or workstation)
   source ~/lab.env
   python3 "$KIT/book/tools/ch05-bands.py" list
   ```

   You should see one line per band. These are the first lines:

   ```text
   band  range                duplex  UL MHz          DL MHz          UL-DL MHz  ch raster kHz  SSB SCS kHz  GSCN range
   n1    FR1                  FDD     1920-1980       2110-2170       -190       100            15           15k: 5279-5419
   n2    FR1                  FDD     1850-1910       1930-1990       -80        100            15           15k: 4829-4969
   ```

   The list ends with `68 bands from nr_bandtable[]` on the error stream. Add `--format md` for a Markdown table or `--format csv` for a spreadsheet. Add `--fr fr1`, `--fr fr2` or `--fr ntn` to filter.

2. Look at one band in detail. For example, here is n28, a low FDD band:

   ```bash
   python3 "$KIT/book/tools/ch05-bands.py" band 28
   ```

   You should see:

   ```text
   n28: FR1, FDD
     UL 703-748 MHz   DL 758-803 MHz
     channel raster 100 kHz: DL N_REF from 151600 step 20   UL N_REF from 140600 step 20
     SSB 15 kHz: GSCN 1901..2002 step 1  (SS_REF 760.850..800.650 MHz)
   ```

   Each line means:

   - **`step 20`** means the channel centre must be 20 global ARFCN units, that is 100 kHz, from the band's first channel number.
   - **`GSCN 1901..2002`** is the set of SSB positions a phone searches in this band.
   - **The SS_REF range** is the same set expressed in MHz.

3. Run the self-test once, so you know the arithmetic matches OAI's own:

   ```bash
   python3 "$KIT/book/tools/ch05-bands.py" --selftest
   ```

   You should see:

   ```text
   PASS: table parsing and duplex classification (FDD, SDL, TDD, SUL, FR2)
   PASS: as-built n1 tuple 432970/432034 -> GSCN 5411, k_SSB 0, offsetToPointA 16 (as OAI computes)
   PASS: as-built n1 centre 2164.85 MHz is NOT on the 100 kHz channel raster ((432970-422000)/20 = 548.5)
   PASS: OAI n78 reference 641280/640008 -> 3619.2 MHz, k_SSB 0, offsetToPointA 86
   PASS: OAI n257 X410 reference 2071387/2071003 -> 27533.28 MHz, k_SSB 0, offsetToPointA 12
   PASS: GSCN formulas in all three ranges (5411, 7929, 22470)
   PASS: off-grid frequency refused instead of rounded
   SELFTEST PASS (no OAI tree, no radio)
   ```

Table 5-1 is the complete output for the OAI tree pinned in Chapter 4 (tag `2026.w11`), produced with `list --format md`. In the "GSCN range" column, `/3` means only every third GSCN is allowed. "UL-DL" is the duplex spacing; a positive value means the uplink sits above the downlink ("reverse duplex", as in n13, n14, n20 and n71).

Table 5-1: Every NR band in OAI's `nr_bandtable[]` (pinned OAI tree), with duplex mode and rasters.

| band | range | duplex | UL MHz | DL MHz | UL-DL MHz | ch raster kHz | SSB SCS kHz | GSCN range |
|---|---|---|---|---|---|---|---|---|
| n1 | FR1 | FDD | 1920-1980 | 2110-2170 | -190 | 100 | 15 | 15k: 5279-5419 |
| n2 | FR1 | FDD | 1850-1910 | 1930-1990 | -80 | 100 | 15 | 15k: 4829-4969 |
| n3 | FR1 | FDD | 1710-1785 | 1805-1880 | -95 | 100 | 15 | 15k: 4517-4693 |
| n5 | FR1 | FDD | 824-849 | 869-894 | -45 | 100 | 15,30 | 15k: 2177-2230; 30k: 2183-2224 |
| n7 | FR1 | FDD | 2500-2570 | 2620-2690 | -120 | 100 | 15 | 15k: 6554-6718 |
| n8 | FR1 | FDD | 880-915 | 925-960 | -45 | 100 | 15 | 15k: 2318-2395 |
| n12 | FR1 | FDD | 699-716 | 729-746 | -30 | 100 | 15 | 15k: 1828-1858 |
| n13 | FR1 | FDD | 777-787 | 746-756 | +31 | 100 | 15 | 15k: 1871-1885 |
| n14 | FR1 | FDD | 788-798 | 758-768 | +30 | 100 | 15 | 15k: 1901-1915 |
| n18 | FR1 | FDD | 815-830 | 860-875 | -45 | 100 | 15 | 15k: 2156-2182 |
| n20 | FR1 | FDD | 832-862 | 791-821 | +41 | 100 | 15 | 15k: 1982-2047 |
| n24 | FR1 | FDD | 1626.5-1660.5 | 1525-1559 | +101.5 | 100 | 15,30 | 15k: 3818-3892; 30k: 3824-3886 |
| n25 | FR1 | FDD | 1850-1915 | 1930-1995 | -80 | 100 | 15 | 15k: 4829-4981 |
| n26 | FR1 | FDD | 814-849 | 859-894 | -45 | 100 | 15 | 15k: 2153-2230 |
| n28 | FR1 | FDD | 703-748 | 758-803 | -55 | 100 | 15 | 15k: 1901-2002 |
| n29 | FR1 | SDL | - | 717-728 | - | 100 | 15 | 15k: 1798-1813 |
| n30 | FR1 | FDD | 2305-2315 | 2350-2360 | -45 | 100 | 15 | 15k: 5879-5893 |
| n34 | FR1 | TDD | 2010-2025 | 2010-2025 | 0 | 100 | 15,30 | 15k: 5030-5056; 30k: 5036-5050 |
| n38 | FR1 | TDD | 2570-2620 | 2570-2620 | 0 | 100 | 15,30 | 15k: 6431-6544; 30k: 6437-6538 |
| n39 | FR1 | TDD | 1880-1920 | 1880-1920 | 0 | 100 | 15,30 | 15k: 4706-4795; 30k: 4712-4789 |
| n40 | FR1 | TDD | 2300-2400 | 2300-2400 | 0 | 100 | 30 | 30k: 5762-5989 |
| n41 | FR1 | TDD | 2496-2690 | 2496-2690 | 0 | 15,30 | 15,30 | 15k: 6246-6717/3; 30k: 6252-6714/3 |
| n46 | FR1 | TDD | 5150-5925 | 5150-5925 | 0 | 15 | 30 | 30k: 8993-9530 |
| n47 | FR1 | TDD | 5855-5925 | 5855-5925 | 0 | 15 | - | - |
| n48 | FR1 | TDD | 3550-3700 | 3550-3700 | 0 | 15,30 | 30 | 30k: 7884-7982 |
| n50 | FR1 | TDD | 1432-1517 | 1432-1517 | 0 | 100 | 30 | 30k: 3590-3781 |
| n51 | FR1 | TDD | 1427-1432 | 1427-1432 | 0 | 100 | 15 | 15k: 3572-3574 |
| n53 | FR1 | TDD | 2483.5-2495 | 2483.5-2495 | 0 | 100 | 15,30 | 15k: 6215-6232; 30k: 6221-6226 |
| n65 | FR1 | FDD | 1920-2010 | 2110-2200 | -190 | 100 | 15 | 15k: 5279-5494 |
| n66 | FR1 | FDD | 1710-1780 | 2110-2200 | -400 | 100 | 15,30 | 15k: 5279-5494; 30k: 5285-5488 |
| n67 | FR1 | SDL | - | 738-758 | - | 100 | 15 | 15k: 1850-1888 |
| n70 | FR1 | FDD | 1695-1710 | 1995-2020 | -300 | 100 | 15 | 15k: 4993-5044 |
| n71 | FR1 | FDD | 663-698 | 617-652 | +46 | 100 | 15 | 15k: 1547-1624 |
| n74 | FR1 | FDD | 1427-1470 | 1475-1518 | -48 | 100 | 15 | 15k: 3692-3790 |
| n75 | FR1 | SDL | - | 1432-1517 | - | 100 | 15 | 15k: 3584-3787 |
| n76 | FR1 | SDL | - | 1427-1432 | - | 100 | 15 | 15k: 3572-3574 |
| n77 | FR1 | TDD | 3300-4200 | 3300-4200 | 0 | 15,30 | 30 | 30k: 7711-8329 |
| n78 | FR1 | TDD | 3300-3800 | 3300-3800 | 0 | 15,30 | 30 | 30k: 7711-8051 |
| n79 | FR1 | TDD | 4400-5000 | 4400-5000 | 0 | 15,30 | 30 | 30k: 8480-8880/16 |
| n80 | FR1 | SUL | 1710-1785 | - | - | 100 | - | - |
| n81 | FR1 | SUL | 880-915 | - | - | 100 | - | - |
| n82 | FR1 | SUL | 832-862 | - | - | 100 | - | - |
| n83 | FR1 | SUL | 703-748 | - | - | 100 | - | - |
| n84 | FR1 | SUL | 1920-1980 | - | - | 100 | - | - |
| n85 | FR1 | FDD | 698-716 | 728-746 | -30 | 100 | 15 | 15k: 1826-1858 |
| n86 | FR1 | SUL | 1710-1780 | - | - | 100 | - | - |
| n89 | FR1 | SUL | 824-849 | - | - | 100 | - | - |
| n90 | FR1 | TDD | 2496-2690 | 2496-2690 | 0 | 15,30,100 | 30 | 30k: 6252-6714 |
| n91 | FR1 | FDD | 832-862 | 1427-1432 | -595 | 100 | 15 | 15k: 3572-3574 |
| n92 | FR1 | FDD | 832-862 | 1432-1517 | -600 | 100 | 15 | 15k: 3584-3787 |
| n93 | FR1 | FDD | 880-915 | 1427-1432 | -547 | 100 | 15 | 15k: 3572-3574 |
| n94 | FR1 | FDD | 880-915 | 1432-1517 | -552 | 100 | 15 | 15k: 3584-3787 |
| n95 | FR1 | SUL | 2010-2025 | - | - | 100 | - | - |
| n96 | FR1 | TDD | 5925-7125 | 5925-7125 | 0 | 15 | 30 | 30k: 9531-10363 |
| n100 | FR1 | FDD | 874.4-880 | 919.4-925 | -45 | 100 | 15 | 15k: 2303-2307 |
| n101 | FR1 | TDD | 1900-1910 | 1900-1910 | 0 | 100 | 15,30 | 15k: 4754-4768; 30k: 4760-4764 |
| n102 | FR1 | TDD | 5925-6425 | 5925-6425 | 0 | 15 | 30 | 30k: 9531-9877 |
| n104 | FR1 | TDD | 6425-7125 | 6425-7125 | 0 | 15,30 | 30 | 30k: 9882-10358/7 |
| n254 | NTN (satellite) FR1 | FDD | 1610-1626.5 | 2483.5-2500 | -873.5 | 10,100 | 15,30 | 15k: 6215-6244; 30k: 6218-6241 |
| n255 | NTN (satellite) FR1 | FDD | 1626.5-1660.5 | 1525-1559 | +101.5 | 10,100 | 15,30 | 15k: 3818-3892; 30k: 3824-3886 |
| n256 | NTN (satellite) FR1 | FDD | 1980-2010 | 2170-2200 | -190 | 10,100 | 15 | 15k: 5429-5494 |
| n257 | FR2 | TDD | 26500.02-29500 | 26500.02-29500 | 0 | 60,120 | 120,240 | 120k: 22388-22558; 240k: 22390-22556/2 |
| n258 | FR2 | TDD | 24250.08-27500 | 24250.08-27500 | 0 | 60,120 | 120,240 | 120k: 22257-22443; 240k: 22258-22442/2 |
| n260 | FR2 | TDD | 37000.02-40000 | 37000.02-40000 | 0 | 60,120 | 120,240 | 120k: 22995-23166; 240k: 22996-23164/2 |
| n261 | FR2 | TDD | 27500.04-28350 | 27500.04-28350 | 0 | 60,120 | 120,240 | 120k: 22446-22492; 240k: 22446-22490/2 |
| n510 | NTN (satellite) Ka | FDD | 27500-28350 | 17300-20200 | +10200 | 60,120 | 120,240 | 120k: 17448-19428/12; 240k: 17472-19416/24 |
| n511 | NTN (satellite) Ka | FDD | 28350-30000 | 17300-20200 | +11050 | 60,120 | 120,240 | 120k: 17448-19428/12; 240k: 17472-19416/24 |
| n512 | NTN (satellite) Ka | FDD | 27500-30000 | 17300-20200 | +10200 | 60,120 | 120,240 | 120k: 17448-19428/12; 240k: 17472-19416/24 |

There are three ways to read the table.

**By duplex mode:**

- **FDD bands** (n1, n2, n3, n5, n7, n8, n12, n20, n25, n28, n66, n71 and the others) need a radio that transmits and receives at the same time on two frequencies. Every full-duplex SDR in Chapter 6 can do this.
- **TDD bands** (n34, n38–n41, n48, n77–n79, n90 and all FR2 bands) need a radio that switches direction on a strict schedule and a TDD pattern in the configuration. Chapter 6, section 6.14, explains both.
- **SDL bands** (n29, n67, n75, n76) and **SUL bands** (n80–n84, n86, n89, n95; n85 between them is an ordinary FDD band) only make sense added to another cell. The test cells in this book are single stand-alone cells, so do not choose them for a first cell.

**By frequency:**

- **Below 1 GHz** (n5, n8, n12, n14, n18, n20, n26, n28, n71, n85, n100): longer range and better building penetration. The bands are narrow, so channels are usually 5–20 MHz. Antennas are physically larger.
- **1–2.7 GHz** (n1, n2, n3, n7, n25, n34, n38–n41, n65, n66, n70, n74, n90): the "mid-band" that LTE also used. Common FDD widths are 5–20 MHz; n40/n41 TDD allows up to 100 MHz.
- **3.3–5 GHz** (n48, n77, n78, n79): the main 5G capacity bands, always TDD, usually 30 kHz SCS, with 40–100 MHz channels. Most 5G phones support n78 SA.
- **5–7.125 GHz** (n46, n47, n96, n102, n104): unlicensed or newly opened spectrum. NR-U needs LBT. OAI's band table knows these numbers, but finding the band in the table does not mean OAI implements NR-U channel access. Treat them as unsupported until your OAI version's release notes say otherwise.
- **24–40 GHz, FR2** (n257, n258, n260, n261): 120 kHz SCS and beam-based operation. No SDR in Chapter 6 reaches these frequencies without an external mmWave converter or a dedicated FR2 radio unit (section 6.15).

**By what you may transmit:** only your written authorisation decides this. A band in this table is a technical possibility, not a permission. The licensing rule in Chapter 0 applies to every row.

3GPP has defined more bands than this OAI table holds. Examples: n259 (39.5–43.5 GHz), n262 (47.2–48.2 GHz), the FR2-2 band n263 (57–71 GHz), and newer FR1 bands such as n105 and n106. OAI cannot configure a band that is missing from `nr_bandtable[]` without a source change. If your licence is for such a band, check a newer OAI release before buying hardware.

> **Not verified in our lab:** Check the band edges and permitted channel bandwidths in TS 38.101-1 or TS 38.101-2 for your chosen release.

**Check.**

- `ch05-bands.py --selftest` passes.
- `list` prints the bands of your tree.
- `band N` for your licensed band shows the duplex mode, channel raster and GSCN range you expected.

If your band is not listed, stop here and read the previous paragraph.

**If it goes wrong.**

- `STOP: ... nr_common.c not found`: `OAI_DIR` is wrong, or Chapter 4 has not been done. Run `ls "$OAI_DIR/common/utils/nr/nr_common.c"`.
- A band shows `SSB SCS kHz` as `-`: it is an SUL band, or (n47) has no SSB raster entry in this tree. It cannot be your first cell.
- The edges differ slightly from a regulator's document. The regulator's licence wins for what you may transmit. OAI's table decides only what OAI accepts.

> **With an AI agent.** This is an ideal offline task: give the agent read-only access to `$OAI_DIR` and this tool.
>
> ```text
> Run book/tools/ch05-bands.py --selftest and then "band <my band>". Quote the
> matching nr_bandtable[] and sync_raster[] rows from common/utils/nr/nr_common.c
> so I can see the tool read them correctly. Tell me the duplex mode, channel
> raster, allowed SSB spacings and GSCN range. Do not open any radio, do not edit
> any configuration and do not tell me a band is permitted: I check my licence.
> ```
>
> Compare the quoted C rows with the tool output yourself. The agent must not decide which band you may use.

## 5.4 Establish the receive arrangement and choose gain

**What we are doing.** We are making the measurement repeatable before collecting a band map. **Receive gain** is amplification in the receiver chain; it is unrelated to the gNB's transmit attenuation. A **survey record** retains the conditions needed to interpret the samples later.

**Why.** Changing antenna position or gain between observations can resemble a traffic change. Opening the gNB's own bladeRF with `bladeRF-cli` can reset its USB connection: this is fault R12 in the kit. **USB (Universal Serial Bus)** is the host/device connection used by several SDRs. Use an independent receiver, or stop an idle experiment through its owner before using its board. Do not treat a discovery utility as harmless to an already open radio.

**Before you start.** Section 5.1 has passed. No process owns the survey board. The human controls each tuning and gain change. Keep the gNB off during the baseline survey so its own signal does not dominate the occupancy map. A **baseline** is the reference observation before adding the lab transmitter.

**Steps.**

1. Put the antenna where the intended UE or gNB will actually receive. Survey both positions if they differ substantially. Fix its height, orientation and nearby objects. Keep people and moving equipment from becoming unrecorded variables. Record model, frequency coverage, cable type/length, filters, attenuators, port and room position. Do not use a transmitter connector as a convenient receiver input without a reviewed, adequately attenuated cable plan.
2. Add the following survey-only settings to your `~/lab.env`. The range defaults are the n1 example. Change **all four edges**, the channel width and the signed UL offset when choosing another band. A fresh directory name prevents accidental replacement of earlier evidence.

   ```bash
   # on the RAN host; add these assignments to ~/lab.env for subsequent terminals
   : "${SURVEY_DIR:=$HOME/ch05-survey-$(date -u +%Y%m%dT%H%M%SZ)}"
   : "${SURVEY_DL_START_HZ:=2110000000}"
   : "${SURVEY_DL_STOP_HZ:=2170000000}"
   : "${SURVEY_UL_START_HZ:=1920000000}"
   : "${SURVEY_UL_STOP_HZ:=1980000000}"
   : "${SURVEY_GAIN:=30}"
   : "${SURVEY_SAMPLE_RATE:=$SAMPLE_RATE}"
   : "${SURVEY_BIN_HZ:=100000}"
   : "${SURVEY_CHANNEL_HZ:=10000000}"
   : "${SURVEY_GUARD_HZ:=500000}"
   : "${SURVEY_MINUTES:=10}"
   : "${SURVEY_HOURS:=24}"
   : "${SURVEY_DEVICE:=driver=$SDR_TYPE,serial=$UE_SDR_SERIAL}"
   : "${SURVEY_ANTENNA:=}"
   : "${SURVEY_RX_CHANNEL:=0}"
   : "${SURVEY_BANDWIDTH_HZ:=$SURVEY_SAMPLE_RATE}"
   export SURVEY_DIR SURVEY_DL_START_HZ SURVEY_DL_STOP_HZ
   export SURVEY_UL_START_HZ SURVEY_UL_STOP_HZ SURVEY_GAIN SURVEY_BIN_HZ
   export SURVEY_CHANNEL_HZ SURVEY_GUARD_HZ SURVEY_MINUTES SURVEY_HOURS SURVEY_DEVICE
   export SURVEY_ANTENNA SURVEY_RX_CHANNEL SURVEY_BANDWIDTH_HZ SURVEY_SAMPLE_RATE
   ```

   `:`, the shell's no-operation command, evaluates each default assignment. `:=` sets a default only when the value is unset or empty. `date -u` uses **UTC (Coordinated Universal Time)** so observations from different hosts can be compared. `export` makes values available to child processes. `SURVEY_DEVICE` is a Soapy driver selector, not necessarily an OAI radio argument. A USRP normally uses Soapy's `driver=uhd`; `SDR_TYPE=usrp` does not automatically produce that driver name. Lime commonly uses `driver=lime`, HackRF `driver=hackrf`, and RTL `driver=rtlsdr`. Confirm the actual selector through discovery rather than assuming these example names exist in your installation.
3. Choose the matching tool in section 5.5 and discover the independent receiver's serial, supported sample rates, filter widths and antenna-port names. The literal `CHANGE_ME_UE_SERIAL` default in the shared file is a stop condition. If discovery returns several devices, select the intended one physically and type its reported serial into `UE_SDR_SERIAL` in your private `~/lab.env`. Reload it and rebuild `SURVEY_DEVICE` with the matching discovered driver. Never publish serials in a screenshot or shared transcript. Set `SURVEY_SAMPLE_RATE` and `SURVEY_BANDWIDTH_HZ` within the independent receiver's supported ranges; their defaults suit the lab's wideband survey path, not every receiver. In particular, do not request 15.36 Msps from an RTL tuner that cannot supply it. Keep `SAMPLE_RATE` as the planned gNB waveform rate: changing the survey instrument does not change the cell's numerology or sampling configuration. Retain the actual readback and use it for raw-file analysis.
4. Begin at a low manual receive gain. Capture a representative busy interval. Inspect peaks, clipped-sample percentage and the spectrum. Raise gain in modest steps only while the human watches. Stop before full-scale peaks or compression. **Compression** is loss of proportional response before or during saturation; it may happen in an analogue stage even when no digital samples hit a rail. Reduce gain or add suitable input attenuation if a stronger signal makes the whole spectrum rise or produces spurious copies.
5. Hold the selected gain for the repeated survey. If conditions later demand another gain, create a separate dataset. Compare within each setting; do not merge raw dB values from different gains as though they shared a reference.

Our bladeRF gain sweep gives an unusually clear warning. These are exact excerpts from `~/captures/n1_gainsweep_1801.txt`:

```text
   capture: rms -25.0 dBFS, peak -10.6 dBFS, clipped 0.0000% of I/Q values
   [gain 40]   SNR           7.5 dB  (per SSB 7.3 to 8.1 dB, 6 SSBs)
   capture: rms -12.4 dBFS, peak 0.0 dBFS, clipped 0.0002% of I/Q values  CLIPPING: lower --gain
   [gain 50]   SNR           5.6 dB  (per SSB 5.1 to 6.1 dB, 6 SSBs)
   capture: rms -2.3 dBFS, peak 0.0 dBFS, clipped 9.3890% of I/Q values  CLIPPING: lower --gain
   [gain 60]   SNR           4.6 dB  (per SSB 4.1 to 5.2 dB, 6 SSBs)
```

Gain 40 retained headroom in that observation. Gain 50 reached the rails; gain 60 clipped heavily. The digital level rose while SNR fell. These are measurements for that board and scene, not universal limits. Another saved probe capture at gain 50 had no clipped samples. “Clipping at 50+” is a warning from the gain sweep, not a rule that gain 49 is always safe. Do not confuse `SURVEY_GAIN` with `RX_GAIN`, the existing gNB receiver setting.

**Check.** Accept a setting only after the human has seen no rail hits, useful peak margin, stable known-signal shape and no compression symptoms at the intended antenna position. Retain a stronger-signal observation, not just an empty-band sample. For raw IQ, section 5.5 supplies a sample-format gate; for the bladeRF probe, section 5.10 explains its actual clipping calculation. A native CSV alone cannot prove an ADC never clipped.

**If it goes wrong.** The plot is almost flat at a high level → saturation, AGC or incorrect sample scaling may hide real differences → inspect raw levels and manual-gain/readback settings. The centre spike dominates → perform the offset-tuning test; do not simply notch out a suspected external signal. The gNB disappears when discovery runs → a shared board was opened → stop the survey and restore exclusive device ownership with its operator.

> **With an AI agent.** Let the agent inspect saved samples and compute level statistics. The human operates the receiver.
>
> ```text
> Analyse these read-only survey captures with the supplied sample format,
> full-scale divisor, sample rate and gain metadata. Show peak, RMS and
> clipped-component counts. Compare spectra without changing their source
> files. Do not open any device or propose a gain increase as an automatic
> fix. Require a human-approved new capture for every hardware change.
> ```
>
> Hand it file paths and public metadata, not live device permissions or subscriber secrets. Review the numeric evidence before accepting its headroom judgement.

## 5.5 Select an instrument and retain comparable evidence

**What we are doing.** We are choosing one receiver/backend combination and a format that the offline analyser can read. A **backend** is the device-specific implementation behind a common interface. **SoapySDR** is a common SDR interface; its separate device modules connect that interface to particular hardware. **CLI (Command-Line Interface)** means a tool operated through typed commands. **CSV (Comma-Separated Values)** stores rows of textual fields. A **raw capture** stores samples without an intrinsic frequency, sample-rate or scaling description.

**Why.** One universal survey procedure can use several instruments, but their flags, gain controls and units are not universal. Our common evidence format comes after device-specific acquisition. Choose one acquisition path below; installing all of them is unnecessary.

**Before you start.** Section 5.4's variables and device-ownership check are complete. On an offline RAN host, use packages and their dependency closure transferred through Chapter 2's approved installation route. An `apt install` command needs a configured package source or complete local cache; typing it does not provide missing packages. **APT (Advanced Package Tool)** is Debian-family package management. Package availability differs by distribution release.

**Steps.** Read the applicable subsection, inspect the installed tool's help, then perform its receive-only command as the human. Save the actual help/version with your metadata. Check the flags called out in the lab notes before acquisition. Do not proceed merely because an example looks familiar.

**Check.** Require a non-empty capture, known range and units, no receiver errors, and a format/coverage check through section 5.6. Compare the discovery fields with your own device inventory.

**If it goes wrong.** A program is absent → install its package/module for the host's release. A device is absent from Soapy but visible natively → its Soapy module may be missing. A CSV import fails → inspect its columns and geometry; do not rename an unrelated export to `.csv` and claim compatibility.

> **With an AI agent.** Give it saved help and sample files. Permit parsing and documentation edits. Keep acquisition human-run.
>
> ```text
> Compare these saved instrument help listings with the acquisition command
> and input format in section 5.5. Explain each flag, unit and gain stage.
> Parse the saved sample into a new analysis file and show rejected rows and
> coverage gaps. Do not install packages, open hardware or change settings.
> ```
>
> Require the actual import output. You verify receiver ownership and headroom before taking another measurement.

### 5.5.1 soapy_power: one sweep interface, several devices

**What we are doing.** `soapy_power` tunes supported SoapySDR devices and writes frequency-bin power measurements. **SoapyUHD** is the Soapy module using **UHD (USRP Hardware Driver)** to reach a USRP. Equivalent modules exist for bladeRF, LimeSDR, HackRF and RTL-SDR. Their installation is additional to installing the common library.

**Why.** This gives a common acquisition workflow across hardware while retaining native tools for diagnosis. It does not remove frequency limits. An RTL tuner behind Soapy still cannot receive n1. Soapy's Python bindings are also needed for our helper's direct-sweep mode; `soapy_power` is an alternative acquisition program, not a required dependency of that mode.

**Before you start.** Install the common tools, Python bindings, NumPy and the one hardware module. A typical Debian-family starting point is:

```bash
# on the RAN host; human package administration, connected/cache-backed installation
sudo apt install soapysdr-tools python3-soapysdr python3-numpy soapysdr-module-bladerf
python3 -c 'import SoapySDR, numpy; print("PASS: Soapy Python and NumPy import")'
```

You should see, after package-manager output:

```text
PASS: Soapy Python and NumPy import
```

For other devices choose the distribution's corresponding module, commonly `soapysdr-module-lms7`, `soapysdr-module-uhd`, `soapysdr-module-hackrf` or `soapysdr-module-rtlsdr`. `soapy_power` is an optional download. The [1.6.1 release on PyPI](https://pypi.org/project/soapy_power/1.6.1/) provides the options used below. With the distribution's Soapy bindings installed, create a virtual environment with access to the system packages:

```bash
python3 -m venv --system-site-packages "$HOME/.venvs/soapy-power"
source "$HOME/.venvs/soapy-power/bin/activate"
python3 -m pip install soapy_power==1.6.1
```

PyPI installs SimpleSoapy and SimpleSpectral alongside it. Record the resolved package versions with your survey.

> **Not verified in our lab:** Check the Soapy packages and Python binding compatibility for your distribution and confirm that your `soapy_power` version supports the frequency, bin width, sweep count and output arguments below.

**Steps.** Discover, inspect and capture with the selected board. These commands open a receiver; the human runs them:

```bash
# on the RAN host; independent receiver only
SoapySDRUtil --find
SoapySDRUtil --probe="$SURVEY_DEVICE"
soapy_power --help
mkdir -p "$SURVEY_DIR/manual"
soapy_power -d "$SURVEY_DEVICE" -f "$SURVEY_DL_START_HZ:$SURVEY_DL_STOP_HZ" \
  -r "$SURVEY_SAMPLE_RATE" -b "$SURVEY_BIN_HZ" -g "$SURVEY_GAIN" -n 1 \
  "$SURVEY_DIR/manual/soapy-dl.csv"
test -s "$SURVEY_DIR/manual/soapy-dl.csv" && printf '%s\n' 'PASS: Soapy CSV exists'
```

You should see driver-specific discovery/probe information, including the supported ranges and selected channels, followed by the deterministic file check:

```text
PASS: Soapy CSV exists
```

`-d` selects the device, `-f` supplies the sweep edges, `-r` requests sample rate, `-b` requests bin width, `-g` requests gain and `-n 1` requests one acquisition count in the intended CLI variant. The final argument names the output. Check the actual help: variants differ in count, frequency and output options. Capture UL separately with the same command, replacing the two DL edge variables with their UL equivalents and the filename with `soapy-ul.csv`.


**Check.** Inspect the first CSV row. The supported native layout is date, time, low Hz, high Hz, bin-step Hz, sample count, then power values. Confirm that `(high − low) = step × number_of_power_values`, and that frequencies are in Hz. Section 5.6's parser enforces that geometry. A format that uses different endpoints needs an explicit conversion, not a guessed multiplier. Gain readback, stream errors and analogue headroom remain separate checks.

**If it goes wrong.** `No devices found` → missing module, permissions or wrong selector → inspect discovery and the native driver's diagnostic. A centre notch becomes a candidate → acquisition discarded bins or a DC correction created an artificial hole → overlap tunings and require full coverage. The helper's direct mode deliberately overlaps tunings for this reason.

> **With an AI agent.** Give it the installed `--help`, a sanitised probe listing and a saved CSV. Allow offline reading and new analysis files only.
>
> ```text
> Map each soapy_power flag in section 5.5.1 to this installed help. State
> its selected output format and the units of every CSV prefix field.
> Check high-low = bin count times step and show the import output. Flag
> unsupported options. Do not open a radio or try alternative live commands.
> ```
>
> You compare the reported range and gain with your intended physical receive setup. Parser success alone does not prove that setup.

### 5.5.2 hackrf_sweep: a fast wide-range survey

**What we are doing.** `hackrf_sweep` is a receive-only sweep program for HackRF hardware. Its input frequency range is commonly specified in MHz, while output CSV edges are in Hz. Keep that unit change visible.

**Why.** Fast retuning can cover a broad band quickly, but it sacrifices simultaneous observation. Strong blockers and limited converter resolution still matter. A whole-band sweep is assembled from short observations, not a single wideband capture.

**Before you start.** Install the host utilities and inspect help:

```bash
# on the RAN host; human package administration
sudo apt install hackrf
hackrf_sweep -h
```

You should see the package installed and the program's option list. Require the installed help to document frequency range, bin width, gains and one-sweep count before using the next block.


**Steps.** Select a HackRF serial in `UE_SDR_SERIAL`. Use integer-MHz range edges in this example:

```bash
# on the RAN host; human-operated independent HackRF receiver
mkdir -p "$SURVEY_DIR/manual"
hackrf_sweep -d "$UE_SDR_SERIAL" \
  -f "$((SURVEY_DL_START_HZ / 1000000)):$((SURVEY_DL_STOP_HZ / 1000000))" \
  -w "$SURVEY_BIN_HZ" -l "$SURVEY_GAIN" -g 0 -N 1 \
  > "$SURVEY_DIR/manual/hackrf-dl.csv"
test -s "$SURVEY_DIR/manual/hackrf-dl.csv" && printf '%s\n' 'PASS: HackRF CSV exists'
```

You should see backend diagnostics on its diagnostic stream and:

```text
PASS: HackRF CSV exists
```

`-l` controls the receive LNA gain; `-g` controls the subsequent **VGA (Variable-Gain Amplifier)** in this CLI, so `SURVEY_GAIN` is not the same aggregate control as Soapy's. Zero in the second stage is an initial choice to review, not a sensitivity recommendation. Hardware gain steps can quantise a request. Keep antenna amplifier controls off unless the physical chain requires them and the operator understands their input limits. Run an equivalent command for UL, with UL edges and a different filename.

**Check.** The output uses the native date/time/edge/step/count/power layout. Check the bin geometry, full range and number of sweeps. A successful process with an empty output fails. The wrapper rejects fractional-MHz edges for this backend so integer division cannot silently crop a band such as n41 starting at 2496 MHz or a custom fractional allocation. Use reviewed outward-rounded acquisition limits where needed, while keeping the candidate/authorisation limits exact.

**If it goes wrong.** Extra tones grow disproportionately with gain → reduce front-end gain and inspect blockers. Two runs show different amplitudes after changing LNA/VGA distribution → retain them as separate settings. Do not concatenate them into one absolute-power comparison.

> **With an AI agent.** Allow offline CSV geometry and occupancy analysis. Give it both gain-stage settings, saved help, CSV and diagnostic log.
>
> ```text
> Check this hackrf_sweep file against its saved help and diagnostics.
> Show requested versus reported bin width, actual range, sweep count,
> LNA/VGA settings and import output. Keep units uncalibrated. Do not open
> hardware, enable an amplifier, change gain or replace the original CSV.
> ```
>
> You verify the antenna input and headroom. An agent's CSV inspection cannot exclude analogue overload.

### 5.5.3 rtl_power: inexpensive reception within tuner limits

**What we are doing.** `rtl_power` measures power using compatible RTL-SDR tuners. Its useful tuning range is approximately 24 MHz–1.7 GHz for the common family considered here, with model-dependent exceptions and gaps.

**Why.** It is useful for lower authorised bands and for learning the method. It cannot establish that n1, n3, n7 or n78 is clear. Direct-sampling modes or unusual tuner modifications need their own calibrated procedure; they are not a way to assume coverage at 2.1 GHz.

**Before you start.** Use a proposed band fully inside the actual tuner and antenna range. Set the four `SURVEY_*_START_HZ`/`STOP_HZ` variables to that band in `~/lab.env`; do not run this block with the n1 defaults. The wrapper deliberately rejects such a request. Install:

```bash
# on the RAN host; human package administration
sudo apt install rtl-sdr
rtl_power -h
```

You should see the installed tool's usage and options. Check the single-shot option, integration interval, device selector and gain syntax before receiving.

> **Not verified in our lab:** Check the tuner’s range and the capture’s bin-edge convention against your tuner documentation and installed `rtl_power` version.

**Steps.** Select the receiver by its reported serial in `UE_SDR_SERIAL`, or its explicit device index if the tool requires one. Then acquire both directions separately:

```bash
# on the RAN host; human-operated independent RTL receiver, lower-band settings only
mkdir -p "$SURVEY_DIR/manual"
rtl_power -d "$UE_SDR_SERIAL" \
  -f "$SURVEY_DL_START_HZ:$SURVEY_DL_STOP_HZ:$SURVEY_BIN_HZ" \
  -g "$SURVEY_GAIN" -i 1 -1 "$SURVEY_DIR/manual/rtl-dl.csv"
rtl_power -d "$UE_SDR_SERIAL" \
  -f "$SURVEY_UL_START_HZ:$SURVEY_UL_STOP_HZ:$SURVEY_BIN_HZ" \
  -g "$SURVEY_GAIN" -i 1 -1 "$SURVEY_DIR/manual/rtl-ul.csv"
test -s "$SURVEY_DIR/manual/rtl-dl.csv" && test -s "$SURVEY_DIR/manual/rtl-ul.csv" &&
  printf '%s\n' 'PASS: RTL DL and UL files exist'
```

You should see:

```text
PASS: RTL DL and UL files exist
```

`-f` carries low:high:requested-bin-width in Hz here. `-g` requests manual tuner gain. `-i 1` requests a one-second integration interval and `-1` the intended single-shot exit. Actual bin spacing and dwell are implementation-dependent; inspect the resulting row, not only the requested number. Output powers remain uncalibrated native units in our analyser.

**Check.** Confirm both actual frequency ranges, the absence of tuner errors and a stable manual gain. Run the offline import gate. A single lower-frequency test file does not prove coverage of the intended NR band.

**If it goes wrong.** A television driver claims the device → follow the distribution's documented SDR device-ownership setup with the human; do not unload arbitrary modules on a working host. The survey looks quiet at an unsupported frequency → reject it rather than treating silence as evidence.

> **With an AI agent.** Give the actual tuner model, its supported range, saved help and capture. Permit offline parsing only.
>
> ```text
> Check whether both proposed ranges fit this RTL tuner before assessing
> the CSV. Explain -f, -g, -i and -1 from the saved help. Show bin geometry,
> observed coverage and import output. Report unsupported frequencies as a
> failed gate. Do not change labels, sample rate, drivers or live hardware.
> ```
>
> You verify the model and antenna range. A quiet output from an unsupported tuner is rejected.

### 5.5.4 UHD: discovery, live FFT and a USRP sample file

**What we are doing.** UHD reaches USRP hardware. `uhd_find_devices` discovers devices. `uhd_fft` is a graphical FFT application commonly supplied with GNU Radio's UHD integration, rather than a guaranteed part of every UHD-only installation. **GNU Radio** is a signal-processing framework. **GUI (Graphical User Interface)** means a window with visual controls. `rx_samples_to_file` is a UHD example that records samples.

**Why.** The native tools expose USRP-specific discovery and rate/gain messages. A live FFT helps identify clipping symptoms and tuning-centre artefacts; a saved sample file supplies reproducible offline analysis. Discovery by itself is not a spectrum survey.

**Before you start.** Use the installed UHD version's matching device support. Device image/firmware work belongs to Chapter 6's hardware preparation, not a surprise step in a spectrum survey. Install host tools and, only for the graphical path, GNU Radio:

```bash
# on the RAN host; human package administration
sudo apt install uhd-host gnuradio
uhd_find_devices --help
uhd_fft --help
```

You should see both help listings. If `uhd_fft` is absent, use the saved-IQ path or SoapyUHD.

> **Not verified in our lab:** Check the FFT options in your installed GNU Radio release. Confirm the path and `--type short` format of the UHD example before using the saved-IQ route.

**Steps.** Discover the independent receiver, then open the FFT from its local desktop terminal. Over a remote shell, use the host's already configured desktop session; this chapter introduces no web login, network listener or new remote-desktop service.

```bash
# on the RAN host's desktop; human-operated independent USRP
uhd_find_devices
uhd_fft --args "serial=$UE_SDR_SERIAL" -f "$DL_FREQ_HZ" \
  -s "$SURVEY_SAMPLE_RATE" -g "$SURVEY_GAIN"
```

You should see discovery fields identifying a USRP and the **UHD FFT** window. In GNU Radio 3.10.9.2 the controls are in the main window. Set **RX Tune Frequency** to `$DL_FREQ_HZ` for the first view, **Sampling Rate** to `$SURVEY_SAMPLE_RATE`, and **RX Gain (dB)** to `$SURVEY_GAIN`. In **Antenna**, select the receive port your cable is actually connected to. Use manual gain and leave automatic gain control off if your release offers it. Check the device's actual tuning and sample-rate readback in the terminal, and verify the displayed port and gain after any change. [GNU Radio 3.10.9.2 UHD FFT source](https://github.com/gnuradio/gnuradio/blob/v3.10.9.2/gr-uhd/apps/uhd_fft)

Open **Spectrum**. The frequency axis should be centred at the requested tune frequency and span the actual sample rate. In manual-gain mode the vertical axis reads **Relative Gain** in dB. Treat it as a relative display unless you have calibrated the receiver. If a narrow spike sits at the plot centre, retune slightly and see whether it follows the centre. A centre artefact moves with the tuning, while a real signal stays at its RF frequency. Check overlapping views across both DL and UL intervals, then close the window before the next program claims the receiver.

Find the installed example and record an IQ file. **cf32** is interleaved 32-bit floating-point I and Q; **cs16** is interleaved signed 16-bit I and Q. Here `--type short` is expected to produce cs16. The format must be verified against the installed example.

```bash
# on the RAN host; human-operated independent USRP
: "${UHD_RX_TOOL:=/usr/lib/uhd/examples/rx_samples_to_file}"
export UHD_RX_TOOL
if ! test -x "$UHD_RX_TOOL"; then
  export UHD_RX_TOOL=$(dpkg -L uhd-host | rg '/rx_samples_to_file$' | head -n 1)
fi
test -x "$UHD_RX_TOOL" && "$UHD_RX_TOOL" --help
mkdir -p "$SURVEY_DIR/manual"
"$UHD_RX_TOOL" --args "serial=$UE_SDR_SERIAL" --type short \
  --rate "$SURVEY_SAMPLE_RATE" --freq "$DL_FREQ_HZ" --gain "$SURVEY_GAIN" \
  --nsamps 262144 --file "$SURVEY_DIR/manual/epoch1_fc${DL_FREQ_HZ}.cs16"
python3 - <<'PY'
import os, pathlib
p = pathlib.Path(os.environ['SURVEY_DIR']) / 'manual' / ('epoch1_fc'+os.environ['DL_FREQ_HZ']+'.cs16')
assert p.stat().st_size == 262144 * 4, 'STOP: wrong sample count/format'
print('PASS: 262144 interleaved cs16 IQ pairs')
PY
```

You should see the UHD example's actual tuning/rate messages, then:

```text
PASS: 262144 interleaved cs16 IQ pairs
```

That file-size gate confirms bytes, not frequency accuracy. Require no overflow or rate-coercion warning. If the driver coerces `SURVEY_SAMPLE_RATE`, preserve the actual rate and use it in analysis. A cs16 integer container normally uses divisor 32768 in our helper; it does not imply the physical ADC has sixteen effective bits. Capture additional centres with the same epoch prefix and their real `fc` suffixes to assemble the band. Create new epoch prefixes at later times.

**Check.** Inspect file size and receiver messages, then import using the actual rate and format in section 5.6. No errors, known centre and correct sample scaling are required. A file of the expected length containing zeros still fails useful-signal and receiver-health checks.

**If it goes wrong.** Discovery finds a device but streaming overflows → reduce the acquisition demand or fix host/link capacity before interpreting gaps. A USRP image mismatch appears → stop for the reviewed Chapter 6 preparation; do not download and flash images as an automatic survey repair.

> **With an AI agent.** Give it the sample file, actual rate, saved UHD messages and installed example's source/help. Allow offline inspection and new analysis files.
>
> ```text
> Verify the UHD sample type, byte order, pair count, actual rate, frequency
> and overflow messages from these files. Show the byte-count gate and
> analyse with the documented scaling. Separate discovery, streaming and
> useful RF evidence. Do not launch a GUI, open hardware or run image tools.
> ```
>
> You check the receiver's physical port and live headroom. The agent must show the numerical gate and original driver messages.

### 5.5.5 bladeRF-cli: capture with the kit's known command sequence

**What we are doing.** We are using the same receive sequence implemented by `tools/ssb_probe.py`, with a fresh filename. bladeRF binary samples use **SC16Q11**, signed 16-bit containers whose normalised full-scale reference is 2048 for this path. That differs from full-range cs16.

**Why.** Reading the real kit command eliminates guesses about receive syntax. `cmd_capture()` sets frequency, rate, bandwidth, manual gain, file format and sample count, then starts and waits for reception. It does not enable transmission. Calibration and flashing are separate tasks.

**Before you start.** Chapter 6's matching host library/device preparation is available, or the board already passes its documented receive test. A typical host utility package is installed with:

```bash
# on the RAN host; human package administration only if the Chapter 6 source install is not already selected
sudo apt install bladerf
bladeRF-cli --help
```

You should see the CLI help. The kit uses a source-built libbladeRF; do not replace that known library simply because a distribution package also exists. See Chapter 6 for the library, firmware and programmable-logic version pairing.


**Steps.** Discover the independent board with `bladeRF-cli -p` while it is idle. Store its reported serial in `UE_SDR_SERIAL` privately. Then capture:

```bash
# on the RAN host; human-operated independent bladeRF
mkdir -p "$SURVEY_DIR/manual"
bladeRF-cli -d "*:serial=$UE_SDR_SERIAL" -e \
  "set frequency rx $DL_FREQ_HZ; set samplerate rx $SURVEY_SAMPLE_RATE; set bandwidth rx 14000000; set agc off; set gain rx $SURVEY_GAIN; rx config file=$SURVEY_DIR/manual/epoch1_fc${DL_FREQ_HZ}.cs16 format=bin n=262144; rx start; rx wait"
python3 - <<'PY'
import os, pathlib
p = pathlib.Path(os.environ['SURVEY_DIR']) / 'manual' / ('epoch1_fc'+os.environ['DL_FREQ_HZ']+'.cs16')
assert p.stat().st_size == 1048576, 'STOP: incomplete SC16Q11 capture'
print('PASS: 262144 SC16Q11 IQ pairs; analyse with divisor 2048')
PY
```

You should see device-specific setting/readback messages, then:

```text
PASS: 262144 SC16Q11 IQ pairs; analyse with divisor 2048
```

Use a path without spaces for this CLI's embedded command string; the default home/directory arrangement does so. `format=bin` requests binary, `n=262144` requests that many I/Q pairs, and `rx wait` waits for completion. The 14 MHz receive filter is the kit probe's choice for the 15.36 Msps n1 observation, not a universal analogue bandwidth. Capture at additional centres and in UL as required. For another board/path verify rate and bandwidth readback. Existing capture files are evidence; use a new filename rather than overwriting them.

**Check.** Require the size gate, successful CLI exit, no stream errors and a sample-level check with divisor 2048. Section 5.10 shows the kit's exact clipping criterion. Do not use the helper's cs16 default divisor 32768 for SC16Q11: that would understate the level by approximately 24 dB.

**If it goes wrong.** The board vanishes from a running cell → device ownership was violated. A 1.5 MHz receive filter is reported when a full SSB is expected → the filter setup is wrong; Chapter 4's UE bandwidth patch addresses that separate modem path. A correctly configured CLI capture does not prove the modem configured its own filter correctly.

> **With an AI agent.** Give it the saved CLI output, sample format and kit probe source. Permit offline analysis only.
>
> ```text
> Quote cmd_capture() and level_stats() in tools/ssb_probe.py. Explain the
> receive commands and SC16Q11 scaling. Check this saved file's byte count,
> peak, RMS and rail hits with divisor 2048; show actual results. Do not run
> bladeRF-cli, calibrate, load programmable logic or open any device.
> ```
>
> You verify ownership, receive port and physical gain. Compare the displayed level statistics with section 5.4's headroom gate.

### 5.5.6 LimeSDR: native discovery and the common receive path

**What we are doing.** **LimeSuite** supplies LimeSDR host support. `LimeUtil` identifies available devices; the Soapy module exposes their channels and settings to the common acquisition path.

**Why.** Native discovery separates a LimeSuite/connection issue from a Soapy-module issue. No separate Lime-only CSV format is needed if we capture through Soapy. This keeps the post-processing method the same across radios.

**Before you start.** Install the host utilities and matching module through the approved package route:

```bash
# on the RAN host; human package administration
sudo apt install limesuite soapysdr-tools soapysdr-module-lms7 python3-soapysdr python3-numpy
LimeUtil --help
```

You should see LimeUtil's installed option list. A newer host stack may use different package/module names; do not mix incompatible generations without checking the supported pairing.

> **Not verified in our lab:** Check that your distribution’s LimeSuite packages, `LimeUtil --find`, Soapy driver selector and Python bindings all work with your board revision.

**Steps.** Discover the independent receiver natively, then through Soapy:

```bash
# on the RAN host; human-operated independent LimeSDR
LimeUtil --find
SoapySDRUtil --find="driver=lime"
```

You should see the same physical device in both inventories. Store the observed serial privately and select the reported driver. Set the book's new `SURVEY_DEVICE` accordingly:

```bash
# on the RAN host; after selecting the serial reported by discovery
export SURVEY_DEVICE="driver=lime,serial=$UE_SDR_SERIAL"
SoapySDRUtil --probe="$SURVEY_DEVICE"
python3 -c 'import SoapySDR, numpy; print("PASS: Lime analysis dependencies import")'
```

You should see supported receive ports/ranges and:

```text
PASS: Lime analysis dependencies import
```

Use section 5.6's `--soapy` acquisition with that selector. If the board offers several RF inputs, set `--antenna` to the exact discovered receive-port name; a wrong input can make a busy band appear empty. Keep the sample-rate and filter settings within the device's actual supported ranges.

**Check.** Native and Soapy discovery agree, the intended receive port is selected, an unclipped capture contains plausible RF/noise rather than zeros, and offline analysis retains both DL and UL coverage. The dependency-import message alone proves none of those hardware facts.

**If it goes wrong.** Native discovery works but Soapy does not → inspect module/library installation. The noise floor changes drastically on choosing another input → check port frequency coverage and antenna connection before inferring a spectrum change. Do not run a calibration or programming utility on the gNB's live board.

> **With an AI agent.** Give it the sanitised inventories, supported-port list and saved captures. Allow offline inspection only.
>
> ```text
> Compare the LimeUtil and Soapy inventories. Map the physical receive
> input to the recorded selector, antenna and channel. Show actual rate,
> gain, filter width, headroom and DL/UL coverage from saved evidence.
> Do not open hardware, calibrate or change port, frequency or gain.
> ```
>
> You confirm the cable/input and approve any new capture. Require the coverage and raw-level gates, not an import-only success message.

## 5.6 Run the portable analyser and understand its decisions

**What we are doing.** We are using [`book/tools/ch05-sweep.py`](tools/ch05-sweep.py), a Python 3 helper with NumPy as its only required third-party dependency. **NumPy** supplies numerical arrays and FFT routines. The script either acquires a stepped receive sweep through optional SoapySDR bindings or reads existing native CSV/raw IQ files. It writes its own **SVG (Scalable Vector Graphics)** chart as text; it needs no plotting library or graphical desktop.

**Why.** A single trace hides variation over time. Our output combines mean power, maximum power, sampled occupancy and candidate quiet intervals while preserving unknown coverage. The script ranks measurements, not licences or guaranteed interference-free operation. Retain the original files alongside its conclusions.

**Before you start.** Python 3 and NumPy import successfully. Acquisition also needs the device's Soapy module. Offline analysis needs no Soapy module and never opens a device. The helpers are supplied by the kit; do not paste a reconstructed version from a screenshot.

**Steps.**

1. Read the argument documentation and run the hardware-free self-test:

   ```bash
   # on the RAN host or your workstation; no hardware access
   python3 "$KIT/book/tools/ch05-sweep.py" --help
   python3 "$KIT/book/tools/ch05-sweep.py" --selftest
   bash "$KIT/book/tools/ch05-survey.sh" --help
   ```

   You should see the option descriptions, followed by this self-test output.

   ```text
   PASS: synthetic tone detected; occupancy 1/2 = 50.0%
   PASS: shared native CSV layout fixtures and bin centres
   PASS: cf32 and cs16 IQ PSD frequency mapping
   PASS: PSD integral, malformed CSV, missing units and overwrite protection
   PASS: missing coverage, insufficient epochs, missing UL and mixed units rejected
   PASS: per-tuning floors survive CSV reload; zero/clipped IQ rejected
   PASS: occupancy CSV and standalone SVG written and parsed
   PASS: simulated Soapy RX sweep, bandwidth readback, overlap and stream cleanup
   SELFTEST PASS (no hardware opened)
   ```

   The synthetic test adds a known complex tone to seeded random noise. It checks the tone's mapped frequency and 50% occupancy across one quiet and one occupied observation. Integrating the PSD must also recover the generated signal's mean power within the test's 2% tolerance. That tolerance is a numerical regression criterion, not an instrument accuracy claim. It checks fixtures of the shared native CSV layout, both raw formats, rejection of malformed geometry/missing units/missing UL/insufficient observations/mixed units/partial coverage, overwrite protection, and XML parsing of the generated chart. It checks that per-tuning noise floors survive saving/reloading and that clipped or all-zero raw captures are rejected. Finally it substitutes an in-process simulated receiver for the Soapy module: no driver is imported, USB device enumerated or hardware opened. That test requires complete coverage, including the masked tuning centres and both range edges, and a closed stream after both success and a simulated stream failure. **XML (Extensible Markup Language)** is the structured text syntax SVG uses. This is software evidence, not a receiver calibration.

2. For direct acquisition, the human runs a new receive-only sweep. Use a fresh file and the selected independent device:

   ```bash
   # on the RAN host; human-operated independent Soapy receiver
   mkdir -p "$SURVEY_DIR/manual"
   python3 "$KIT/book/tools/ch05-sweep.py" --soapy --device "$SURVEY_DEVICE" \
     --antenna "$SURVEY_ANTENNA" --channel "$SURVEY_RX_CHANNEL" --bandwidth-hz "$SURVEY_BANDWIDTH_HZ" \
     --sample-rate "$SURVEY_SAMPLE_RATE" --gain "$SURVEY_GAIN" \
     --start-hz "$SURVEY_DL_START_HZ" --stop-hz "$SURVEY_DL_STOP_HZ" \
     --dc-mask-hz 20000 --capture-csv "$SURVEY_DIR/manual/direct-dl.csv" --capture-only
   ```

   You should see a driver gain readback and:

   ```text
   CAPTURE SAVED (receive only)
   ```

   `--soapy` chooses acquisition instead of input files. `--device`, `--channel` and optional `--antenna` select hardware and port; channel defaults to zero. `--sample-rate` and `--gain` are mandatory for acquisition. Start/stop are Hz, with the upper edge exclusive. The helper requests CF32 receive samples, checks the actual sample rate, disables AGC where supported and reports the driver's aggregate gain readback. Review readback against your intended setting. It rejects full-scale I or Q components. That cannot exclude earlier analogue compression.

   `--bandwidth-hz` requests the analogue receive-filter width, defaulting to sample rate, and requires a positive driver readback. The retained span is the smaller of 80% of sample rate and 80% of reported filter width. A narrow inherited filter must not masquerade as quiet spectrum. The default fractions are conservative analysis choices, not a measured filter calibration. A driver that cannot report filter width needs a native capture path with independently established usable coverage. `SURVEY_ANTENNA` is empty until you select a reported port; the empty value leaves the driver's default. `SURVEY_RX_CHANNEL` defaults to zero. Discover both through section 5.5 and record the actual selection.

   The helper steps only 25% of sample rate. This matters: with an 80% usable span, a 50% step leaves each tuning's centre beyond the adjacent tuning's usable half-span. Overlapping edges alone would not fill DC holes. `--dc-mask-hz 20000` removes bins within ±20 kHz of each centre; quarter-rate steps provide the needed overlap, and the filter-width check requires enough usable margin. The 20 kHz choice is an analysis setting to inspect, not a universally measured DC width. FFT bins are intervals centred on FFT frequencies; the helper keeps bins intersecting the requested range, including a half-bin at an edge. Candidate limits still constrain the full output interval. Initial/final tuning centres may lie outside the requested edges, so ensure those tunings also lie within the receiver's supported range.

   `--settle-seconds` defaults to 0.05: it discards that many received seconds after retuning. Driver buffering and settling behaviour still need validation on the actual device. A stream error, non-finite samples, an all-zero stream or full-scale components reject the sweep. No transmit stream is configured.

3. Analyse native CSV observations from a single backend/settings set:

   ```bash
   # on the RAN host or your workstation; saved files only
   python3 "$KIT/book/tools/ch05-sweep.py" --input "$SURVEY_DIR/manual" \
     --file-as-snapshot --bin-hz "$SURVEY_BIN_HZ" \
     --channel-hz "$SURVEY_CHANNEL_HZ" --guard-hz "$SURVEY_GUARD_HZ" \
     --ul-offset-hz "$UL_OFFSET_HZ" \
     --dl-start-hz "$SURVEY_DL_START_HZ" --dl-stop-hz "$SURVEY_DL_STOP_HZ" \
     --output "$SURVEY_DIR/manual-ranked"
   ```

   You should see:

   ```text
   ANALYSED: number of fully covered bins; number of candidate quiet blocks
   Candidates require band, authorisation, sync-raster and SIB1 checks before use.
   ```

   The first line describes two numeric fields, not a literal transcript. Their values depend on your files. With fewer than three independent observations per bin, the default candidate count is zero. That is intentional. Use separate directories for native CSV, direct-Soapy CSV and raw captures; their units/settings must not be mixed. Directory input includes immediate `.csv`, `.cf32` and `.cs16` files only, not subdirectories. Keep generated analysis outputs outside that input directory.

4. For raw IQ, use filenames such as the examples in section 5.5. Each must include `_fc` followed by the actual integer centre frequency in Hz. Files sharing the prefix before `_fc` form one epoch across different tunings. Later epochs need distinct prefixes. Supply the actual sample rate. For the bladeRF directory use:

   ```bash
   # on the RAN host or your workstation; SC16Q11 captures only
   python3 "$KIT/book/tools/ch05-sweep.py" --input "$SURVEY_DIR/manual" \
     --sample-rate "$SURVEY_SAMPLE_RATE" --iq-full-scale 2048 --nfft 4096 --averages 64 \
     --bin-hz "$SURVEY_BIN_HZ" --channel-hz "$SURVEY_CHANNEL_HZ" \
     --guard-hz "$SURVEY_GUARD_HZ" --ul-offset-hz "$UL_OFFSET_HZ" \
     --dl-start-hz "$SURVEY_DL_START_HZ" --dl-stop-hz "$SURVEY_DL_STOP_HZ" \
     --output "$SURVEY_DIR/raw-ranked"
   ```

   You should see the same two analysis-summary lines, with actual numeric counts. For full-range cs16 omit `--iq-full-scale 2048`, leaving 32768. Floating-point cf32 is already normalised and is not divided by this integer scale. Both formats are little-endian: the least-significant byte is stored first. Wrong byte order, swapped I/Q or the wrong centre/rate can produce a plausible but false plot. The raw path reads at most `nfft × averages` complex pairs from each file; at the defaults this is 262144 pairs. A longer file does not silently increase dwell. Split it into intentional epochs or increase `--averages` if that is the measurement you want.

### 5.6.1 Read the algorithm before trusting its ranking

The script's `psd()` uses these actual lines:

```python
n = min(len(x) // nfft, averages)
w = np.hanning(nfft)
z = x[:n * nfft].reshape(n, nfft)
p = np.mean(abs(np.fft.fft(z * w, axis=1)) ** 2, axis=0) / (fs * np.sum(w * w))
return np.fft.fftshift(db(p))
```

The first line chooses whole FFT frames only. The second creates the window. Reshaping makes each row one frame. The numerator averages linear squared FFT magnitudes across frames; the denominator normalises by sample rate and window energy, producing a two-sided complex PSD. `fftshift` moves negative frequencies to the left of zero. `db()` takes 10 log10 after linear averaging. The script deliberately does not subtract the sample mean: DC is evidence until explicitly masked.

`chunk()` estimates the floor with:

```python
floor = float(np.percentile(power[valid], 10)) if floor is None else float(floor)
```

A **percentile** is a value below which a specified fraction of observations falls. When no saved floor is supplied, this is the tenth percentile of valid spectral powers in that source chunk. The `else` branch retains an existing floor when reloading direct-acquisition CSV. The percentile is robust against some sparse carriers, but not an independent noise measurement. If an interferer fills an entire native row or tuning, that row's estimated floor can rise with it and conceal occupancy. Very short rows can be especially misleading. Compare against terminated-input/known-clear observations, adjacent overlapping tunings and different dwell settings. Never accept “quiet” solely because a whole block is equally loud.

The native parser accepts the six-field-prefix layout only when edges and step agree with the number of powers. Those six fields precede the first power value. Centres are `low + (i + 0.5) × step`. Long CSV requires `timestamp,frequency_hz,bin_hz,power_db,unit`. Direct-Soapy acquisition adds `noise_floor_db` to preserve the original per-tuning baseline on reload. Without that column an imported long CSV receives a newly estimated floor for each timestamp/width/unit group. Retain the column: otherwise an entire sweep could receive one floor even though its individual tunings had different baselines. Native rows carry `native_db`. The analyser refuses mixed unit labels; equal labels still require the human to ensure equal backend calibration, gain and RBW. The three backend-labelled fixtures share one layout; they are synthetic parser tests, not recordings from installed upstream tools or proof of every future export.

`aggregate()` maps source-bin intervals onto a uniform grid aligned to zero Hz. It counts an output bin only if the union of measured fragments covers at least 99.9% of its width within that epoch. Duplicate overlapping fragments cannot manufacture coverage of an unobserved gap. It combines powers in linear units with fragment-width weights. Maximum power retains the largest contributing source-bin value. Occupancy is conservative within a bin: any contributing source bin above its own floor plus `--threshold-db` marks that epoch occupied. The default threshold is 6 dB, an explicit analysis choice rather than a claimed optimum.

The occupancy denominator is the number of **observed** epochs for that bin. An unobserved epoch is not counted as quiet. `--min-observations`, default three, sets a minimum for candidate acceptance. Equal epoch weighting approximates sampled time occupancy only when sweeps are regularly spaced with comparable dwell. Unequal intervals or dwell do not yield a true percentage of wall-clock time. `--file-as-snapshot` treats an entire CSV as one sweep and ignores row timestamps. Without it, parseable CSV timestamps are grouped into `--time-bin-seconds`, default 60-second buckets; timezone-free native times are assumed UTC. That grouping can merge multiple sweeps or split a long sweep, so select it deliberately.

`candidates()` requires contiguous bins at or below `--max-occupancy-pct`, default zero, with enough observations. The quiet interval must be at least `channel_hz + 2 × guard_hz`. The guard is **extra** clearance on each side of the nominal channel, not the grid's internal unused edge. FDD additionally requires the shifted UL bins to pass. The offset must be an integer multiple of output-bin width; unsupported alignment is rejected. Candidate intervals rank first by worst occupancy, then by worst excess above floor, then by descending width. The listed centre is the midpoint of the quiet run, not a validated channel-raster or SSB frequency.

### 5.6.2 Read the three outputs and recognise their limits

`PREFIX.csv` contains frequency centre and width, observation count, occupancy percentage, linear-power mean expressed in dB, source-bin/time maximum, average estimated floor, maximum excess above floor and unit. `PREFIX-candidates.csv` contains the ranked quiet interval, width, suggested DL/UL midpoint, worst occupancy/excess and minimum observation count. An empty candidate file still has its header. It is a valid negative result, not a reason to lower the threshold until a block appears.

`PREFIX.svg` shows mean in blue, maximum in red, a sampled-occupancy strip and candidate quiet intervals. Missing bins have no spectral trace and remain grey in the occupancy background. White means observed zero occupancy under the chosen detector. Adjacent bins with equal occupancy are drawn as one rectangle; drawing thousands of narrower-than-pixel rectangles individually can leave visible seams that make a known quiet region look grey. Coarse native bins cannot establish narrow interferer structure, and a common grid cannot recover lost resolution. The maximum trace is a maximum of available averaged measurements, not an instantaneous peak detector. No output is a calibrated emissions-compliance measurement.

**Check.** Require the exact self-test pass, correct units/settings, both FDD ranges, enough independent epochs and inspection of missing bins. Re-run with a new output prefix whenever assumptions change; the helper refuses to overwrite results. Open the SVG locally in a browser or image viewer. It needs no server, account or network connection. Compare at least one known busy interval and one independently inspected quieter interval with the source data. If the detector calls both equally quiet, stop and investigate its baseline.

**If it goes wrong.** `mixed power units` → unlike inputs were combined → split datasets. `no fully covered output bins` → bin geometry, masked holes or narrow capture coverage fails → inspect source edges and overlap. No FDD candidates despite a clear DL → UL is occupied, missing or under-sampled → examine the paired range before changing anything. A whole busy row appears quiet → the percentile estimate has followed the signal → obtain an independent baseline and inspect the original spectrum.

> **With an AI agent.** Give it immutable input paths, formats, settings and the expected self-test output. Permit writing a new analysis prefix only.
>
> ```text
> Run ch05-sweep.py --selftest, then analyse these saved observations. Show
> units, epoch grouping, coverage gaps, observation counts and paired UL
> evidence for each proposed interval. Explain the percentile floor's failure
> modes. Do not overwrite evidence, open hardware, modify thresholds to force
> acceptance or convert uncalibrated dB to dBm. Show the CSV and SVG gates.
> ```
>
> A sandbox can do all offline work. You judge the physical measurement and retain responsibility for accepting a radio plan.

### 5.6.3 Prove the survey chain in three test modes before you trust it

**What we are doing.** We are testing the measuring instrument before using it to choose a channel. A survey that says "quiet" proves nothing unless you have seen it report a signal you put there yourself. Every RAN step in this book has three **test modes**:

- **Simulated:** no radio hardware at all.
- **Cabled (conducted):** real radios joined by coaxial cable through attenuators, so nothing is radiated on purpose.
- **Over the air (OTA):** antennas.

For the survey they look like this.

Table 5-2: The spectrum survey in the three test modes.

| Mode | What you need | What changes in the commands | Proves | Does not prove |
|---|---|---|---|---|
| Simulated | the RAN host only | `ch05-sweep.py --selftest`, `ch05-tdd-duty.py --selftest`, `ch05-tone.py --selftest`, plus analysing saved synthetic IQ files | the analyser's arithmetic, units, ranking, CSV/SVG output and TDD-pattern detection | that your radio, cable, antenna or gain setting works |
| Cabled | two SDRs (or one SDR plus a signal generator), two SMA cables, 60 dB of fixed attenuation | `ch05-tone.py --cabled` on the transmitting SDR; the usual `ch05-sweep.py`/`ch05-survey.sh` on the receiving SDR | frequency accuracy, level linearity, the absence of overload, and that the whole receive chain reports a known signal where it should | what is actually on the air at your site |
| Over the air | the survey antenna at the planned site (sections 5.4–5.7) | the normal survey commands | the real occupancy of your band over time | that a quiet channel stays quiet, or that you may transmit in it |

**Why.** An unnoticed fault makes a busy band look quiet: a disconnected antenna, a wrong port, an RX gain so low that everything sits under the noise floor, or a frequency error. That is the most expensive mistake this chapter can produce, because Chapter 6 then transmits on top of someone else. The simulated mode catches software and unit mistakes in seconds. The cabled mode catches hardware and configuration mistakes without radiating. Only then is an OTA result worth acting on.

**Before you start.**

- Simulated: Chapter 4's Python environment with NumPy.
- Cabled:
  - Both SDRs pass section 5.4's receive checks.
  - The SoapySDR Python module that `ch05-sweep.py --soapy` already uses is installed.
  - You have **fixed coaxial attenuators** rated for the frequency and for at least 1 W. A **fixed attenuator** is a passive part that reduces power by a stated number of dB at any frequency in its range. Two 30 dB parts in series give 60 dB.
- Never connect a transmitter directly to a receiver. Never fit an antenna to the transmitting SDR in this test.

**Steps.**

1. **Simulated.** Run all three self-tests. None of them opens a device.

   ```bash
   # on the RAN host
   source ~/lab.env
   python3 "$KIT/book/tools/ch05-sweep.py" --selftest
   python3 "$KIT/book/tools/ch05-tdd-duty.py" --selftest
   python3 "$KIT/book/tools/ch05-tone.py" --selftest
   ```

   You should see each tool finish with its `SELFTEST PASS` line. The TDD tool prints six `PASS` lines, starting with:

   ```text
   PASS: DDDDDDDSUU 5 ms pattern -> period 5.0 ms, on-fraction 0.748 (expect 0.743)
   PASS: DDDSU 2.5 ms pattern -> period 2.5 ms, on-fraction 0.690 (expect 0.686)
   ```

2. **Cabled: calculate the level before connecting anything.** Write the arithmetic down; it goes in the Appendix E worksheet.

   ```text
   P_rx (dBm) = P_tx (dBm) - cable losses (dB) - attenuation (dB)
   ```

   **P_tx** is the transmitting SDR's output at the connector. Take the maximum from its datasheet at your frequency. It is a property of the exact board and frequency, not of the gain number in software. **P_rx** is what reaches the receiving SDR's connector.

   - For a linear, trustworthy measurement keep P_rx at or below about −40 dBm.
   - Never let it come near the receiver's absolute maximum input from its datasheet.

   Worked example: if the datasheet maximum is +10 dBm and the two cables lose 1 dB together, 60 dB of attenuation gives P_rx = 10 − 1 − 60 = −51 dBm at full gain. At minimum gain it is far less.

   > **Not verified in our lab:** Confirm the level against your receiver’s working range and absolute maximum before connecting. Check the received level on your first conducted run.

3. **Cabled: connect and transmit a tone.** Connect the transmitting SDR's TX port, then 30 dB, then 30 dB, then the receiving SDR's RX port, all by coax. Choose a centre frequency inside the band you will survey. Start at minimum gain. First do a dry run, which opens nothing:

   ```bash
   # on the host of the TRANSMITTING SDR; cabled bench only, no antenna anywhere on this SDR
   source ~/lab.env
   : "${TONE_FREQ_HZ:=$((SURVEY_DL_START_HZ + 20000000))}"
   : "${TONE_DEVICE:=driver=$SDR_TYPE,serial=$SDR_SERIAL}"
   python3 "$KIT/book/tools/ch05-tone.py" --device "$TONE_DEVICE" --freq-hz "$TONE_FREQ_HZ" \
     --offset-hz 200e3 --gain 0 --seconds 60 --cabled --dry-run
   ```

   You should see:

   ```text
   TX tone at 2130.200000 MHz (LO 2130.000000 MHz), rate 2 Msps, gain 0 dB, amplitude 0.25, 60 s, channel 0
   DRY RUN: no device opened
   ```

   Repeat without `--dry-run`. Within the 60 s, run one sweep on the receiving SDR that covers the tone. Use the manual sweep of section 5.5.1, narrowed to ±5 MHz around the tone:

   ```bash
   # on the host of the RECEIVING (survey) SDR, while the tone runs
   source ~/lab.env
   : "${TONE_FREQ_HZ:=$((SURVEY_DL_START_HZ + 20000000))}"
   mkdir -p "$HOME/ch05-tone-check"
   python3 "$KIT/book/tools/ch05-sweep.py" --soapy --device "$SURVEY_DEVICE" \
     --antenna "$SURVEY_ANTENNA" --channel "$SURVEY_RX_CHANNEL" --bandwidth-hz "$SURVEY_BANDWIDTH_HZ" \
     --sample-rate "$SURVEY_SAMPLE_RATE" --gain "$SURVEY_GAIN" \
     --start-hz $((TONE_FREQ_HZ - 5000000)) --stop-hz $((TONE_FREQ_HZ + 5000000)) \
     --capture-csv "$HOME/ch05-tone-check/tone-$(date -u +%H%M%S).csv" --capture-only
   ```

   You should see a driver gain readback and `CAPTURE SAVED (receive only)`. Then analyse the CSV with `--input` exactly as section 5.6 does, and open its SVG.

4. **Cabled: read the result as three measurements.**

   - **Frequency.** The strongest bin must be the one containing `TONE_FREQ_HZ + 200 kHz`. A weaker spike at `TONE_FREQ_HZ` itself is the transmitter's local-oscillator leakage. It is an expected marker, not a second signal. Two boards that are each within ±2 ppm can disagree by up to 4 ppm: at 2.13 GHz that is 8.5 kHz, well inside one 100 kHz bin. A larger error means a reference-clock problem. Fix it before trusting any survey (section 5.4, Chapter 6 section 6.5).
   - **Linearity.** Stop the tone. Start it again with `--gain` raised by exactly 10 dB, still inside the budget of step 2. The reported peak must rise by about 10 dB. It must not rise by much less, which would mean compression, and no new spikes may appear elsewhere, which would mean overload.
   - **Floor.** With the tone stopped, the reported floor must return to the level from section 5.4. If the floor rises when you connect the cable at all, the receiver hears the transmitting board's own leakage. Separate the boards or put the receiving SDR in a metal box.

5. **Over the air.** Only now replace the attenuator chain with the survey antenna on the receiving SDR. The transmitting SDR stays disconnected. Continue with section 5.7.

**Check.**

- The three self-tests pass.
- The cabled tone appears in the right 100 kHz bin.
- A +10 dB gain step shows +10 ± 1 dB.
- The floor returns when the tone stops.

Record the numbers in the Appendix E worksheet.

**If it goes wrong.**

- No tone visible:
  - wrong TX port, or channel index (`--channel`, `--antenna`);
  - attenuator chain open;
  - receive gain far too low;
  - transmit sample stream not running (look for `writeStream error`).
- Tone in the wrong bin by tens of kHz: one board has a bad or unlocked reference clock. Compare each board with a third receiver, or with a known broadcast carrier.
- Peak rises by much less than 10 dB, or spurs appear: compression. Add attenuation or reduce `--gain`.
- `ModuleNotFoundError: SoapySDR`: the Python binding is missing on the transmitting host. Install the same SoapySDR packages section 5.5.1 used there.

> **With an AI agent.** An agent may run all three self-tests and prepare the dry-run commands. The cabled transmission is a human step.
>
> ```text
> Run the three ch05 self-tests and show their full output. Then prepare, but
> do not run, the ch05-tone.py --dry-run command for my lab.env values and
> calculate P_rx for these datasheet values: <P_tx max>, <cable loss>, 60 dB.
> Do not open any SDR, do not remove --dry-run, and do not suggest fitting an
> antenna to the transmitting SDR.
> ```
>
> You connect the attenuators and run the transmission yourself, with your eyes on the bench.

## 5.7 Repeat DL and UL surveys through the day

**What we are doing.** We are using [`book/tools/ch05-survey.sh`](tools/ch05-survey.sh) to collect timestamped receive sweeps and then rank paired intervals. A **guard interval in frequency**, called a guard here, is spare quiet spectrum around the planned nominal channel. It gives margin for neighbouring energy and imperfect filters; it is not permission to radiate outside an allocation.

**Why.** In FDD, a quiet downlink can coexist with an unusable uplink. A phone might find the cell while the gNB cannot hear access attempts. Traffic and propagation also vary. Our recorded approximately 10 dB swings within minutes are the reason to revisit the same antenna arrangement repeatedly, not to accept a single attractive trace.

**Before you start.** A manual receive capture has passed headroom and useful-signal checks. The chosen backend help matches the wrapper's command. The four survey edges describe the intended paired band and have equal widths for FDD. The baseline gNB is off. Keep the machine powered and prevent sleep; a suspended receiver is a missing observation, not a quiet one.

**Steps.**

1. Rehearse the exact schedule without opening hardware or creating files:

   ```bash
   # on the RAN host; hardware-free rehearsal
   bash "$KIT/book/tools/ch05-survey.sh" --band "$NR_BAND" \
     --dl-start-hz "$SURVEY_DL_START_HZ" --dl-stop-hz "$SURVEY_DL_STOP_HZ" \
     --ul-start-hz "$SURVEY_UL_START_HZ" --ul-stop-hz "$SURVEY_UL_STOP_HZ" \
     --sample-rate "$SURVEY_SAMPLE_RATE" --gain "$SURVEY_GAIN" \
     --minutes "$SURVEY_MINUTES" --hours "$SURVEY_HOURS" \
     --out "$SURVEY_DIR" --dry-run
   ```

   With the defaults, you should see this actual dry-run output:

   ```text
   RX survey: DL 2110000000-2170000000 Hz; UL 1920000000-1980000000 Hz; offset -190000000 Hz
   Schedule: every 600 seconds for 86400 seconds; backend soapy
   DRY RUN: no device opened; no files written
   ```

   The supplied band defaults cover n1, n3, n7, n41 and n78. For another band supply all four edges. The wrapper derives UL offset from those edges. It rejects unequal range widths, non-finite settings, incompatible offset/bin alignment and RTL requests outside its supported approximate interval. HackRF acquisition requires whole-MHz edges in this wrapper. It does not validate authorisation or handset capability.

2. Select a **new** output directory for the repeated survey. If section 5.5 created a manual directory under the previous name, choose another fresh name in `~/lab.env`, then reload it. The wrapper refuses reuse. Start the selected Soapy backend as the human:

   ```bash
   # on the RAN host; human present for receive setup and approved settings
   bash "$KIT/book/tools/ch05-survey.sh" --backend soapy --device "$SURVEY_DEVICE" \
     --antenna "$SURVEY_ANTENNA" --channel "$SURVEY_RX_CHANNEL" --bandwidth-hz "$SURVEY_BANDWIDTH_HZ" \
     --band "$NR_BAND" --dl-start-hz "$SURVEY_DL_START_HZ" --dl-stop-hz "$SURVEY_DL_STOP_HZ" \
     --ul-start-hz "$SURVEY_UL_START_HZ" --ul-stop-hz "$SURVEY_UL_STOP_HZ" \
     --sample-rate "$SURVEY_SAMPLE_RATE" --gain "$SURVEY_GAIN" \
     --minutes "$SURVEY_MINUTES" --hours "$SURVEY_HOURS" \
     --bin-hz "$SURVEY_BIN_HZ" --channel-hz "$SURVEY_CHANNEL_HZ" \
     --guard-hz "$SURVEY_GUARD_HZ" --out "$SURVEY_DIR"
   ```

   You should see the ranges/schedule, an epoch announcement at each acquisition, then the analyser's numeric summary and saved output paths. Exact timestamps and counts depend on the run. For native HackRF use `--backend hackrf --device "$UE_SDR_SERIAL"`; for a compatible lower band use `--backend rtl --device "$UE_SDR_SERIAL"`. Recheck each backend's distinct gain semantics first. Backend errors stop the wrapper; they are not converted to empty successful observations.

3. Inspect `settings.txt`, `raw/` and `logs/`. Keep `device-private.txt` private: it contains the selector/serial with restrictive creation permissions. Logs can also contain native-driver serials; redact copies before sharing, while preserving private originals. Each epoch has separate DL and UL CSV/log files. During acquisition the output ends in `.csv.part`. Only a successful command with a non-empty result renames it to `.csv`. Failed or interrupted files remain `.part`; directory analysis ignores them. Preserve them to diagnose the failed epoch, without counting it as quiet. TDD with identical ranges is captured once. DL and UL are sequential observations, not simultaneous sensing.
4. Inspect the SVG, the observation counts and the ranked candidate CSV. Require a quiet interval at least the full nominal width plus both guards. For a 10 MHz channel and 0.5 MHz each side, that is 11 MHz. Check each proposed interval against the authorised subset, then snap/recalculate its grid in section 5.8. After snapping, recheck the full channel/guard interval; the midpoint's clearance does not automatically survive a frequency adjustment.

### 5.7.1 Understand the wrapper's control flow

The wrapper validates numeric settings with Python before arithmetic, file creation or device access. Range edges and bin width must be whole Hz; Python normalises them to integers, so scientific notation such as `2.11e9` cannot reach Bash's integer arithmetic unchanged. Its acquisition dispatch uses quoted arguments rather than `eval`. For Soapy, the key command is the same helper path as the manual method:

```bash
python3 "$HERE/ch05-sweep.py" --soapy --device "$device" --gain "$gain" \
  --antenna "$antenna" --channel "$rx_channel" --bandwidth-hz "$bandwidth" \
  --sample-rate "$rate" --start-hz "$lo" --stop-hz "$hi" --dc-mask-hz 20000 \
  --capture-csv "$file" --capture-only
```

These are source lines, not another block to paste with undefined internal variables. `device`, `gain`, `rate`, `lo`, `hi`, `antenna`, `rx_channel`, `bandwidth` and `file` are wrapper-local values derived from its arguments. The native alternatives run `hackrf_sweep` or `rtl_power` with one-sweep settings already explained. Every output must be non-empty before the temporary file is renamed. Standard output/error from acquisition go to that epoch's log; native sweep data go to its CSV.

`started`, `deadline` and `next` define the wall-clock schedule. The interval is start-to-start when sweeps finish in time. If acquisition exceeds the interval, the wrapper warns and schedules the next epoch after the current one rather than spawning overlapping receivers. No new epoch starts after the deadline, though the final already-running sweep can finish later. Interrupting the wrapper leaves existing evidence for inspection. Do not count a partial last CSV as an accepted epoch without checking it.

At completion the script calls the analyser with `--file-as-snapshot`, the derived UL offset, the DL candidate limits and the selected width/guards. `--analyse-only --out "$SURVEY_DIR"` repeats analysis of an existing `raw/` directory without opening hardware; pass the same band/range/bin settings as the original run. It writes another timestamped result prefix. If the same-second prefix exists, wait and choose another run rather than deleting evidence.

**Check.** Enough epochs span the relevant busy and quiet periods; both FDD directions have comparable coverage; every accepted source file has a successful acquisition log; the SVG has no unexplained gaps across a candidate; and the entire guarded nominal channel fits the authorised plan. Zero candidates is a legitimate outcome. A 24-hour process uptime is not the same as 24 hours of continuous spectrum observation.

**If it goes wrong.** Occupancy seems lower after a failed run → inspect observation counts; missing samples must not become quiet. Floor/gain changes together → review AGC, device state and blockers; split incomparable runs. The chosen interval touches a carrier in the maximum trace → keep more clearance, inspect it at finer resolution, or choose another interval. Do not hide a peak by plotting only the mean.

> **With an AI agent.** Permit dry-run, syntax checks, stubbed backend tests and offline analysis. The human starts any receiver.
>
> ```text
> Review ch05-survey.sh against this backend's saved help and these settings.
> Rehearse with --dry-run. After I supply immutable survey results, report
> coverage, failed epochs, paired-UL evidence and candidate clearance after
> raster snapping. Do not start the wrapper on real hardware, change gains,
> restart a modem or overwrite raw files. Show the original log evidence.
> ```
>
> Review the diff before using any revised helper on a real receiver. Human agreement covers the actual device, frequency ranges and gain, not unrestricted future radio operations.

### 5.7.2 Survey a TDD band: bursts, duty cycle and synchronisation

**What we are doing.** We are measuring how a TDD neighbour behaves in **time**, not only how much power it puts into each frequency bin.

- **TDD (Time Division Duplex)** shares one carrier between downlink and uplink by taking turns.
- The **duty cycle** is the fraction of time a transmitter is on.
- The **TDD period** is the length of the repeating DL/guard/UL schedule: typically 2.5 ms or 5 ms in FR1 and 0.625 ms or 1.25 ms in FR2.
- The **on-fraction** is the duty cycle within one period.

The tool is [`book/tools/ch05-tdd-duty.py`](tools/ch05-tdd-duty.py). It reads one raw IQ capture, computes power in short windows of about one OFDM symbol, and answers three questions:

- Does the energy repeat with a TDD period?
- If so, which period?
- What fraction of each period is on?

**Why.**

1. **Averaging hides TDD carriers.** The sweep of section 5.6 averages power over a dwell time. A neighbour that transmits downlink 74 % of the time reads about 1.3 dB lower than its true level (10·log10 0.74). Its uplink, from phones that transmit in short bursts, can average down to nearly nothing. In a TDD band, use the sweep's **maximum** trace as well as its mean, and confirm suspicious channels in the time domain.
2. **TDD neighbours constrain your own pattern.** Two TDD networks on adjacent channels interfere badly if one is transmitting downlink while the other is receiving uplink. The neighbour's strong downlink lands in your gNB's receiver: this is **cross-link interference**. Licensed TDD operators avoid it by using the **same period and DL/UL split** and **aligning frame starts** to a common time reference, normally GPS.

   A lab next to a TDD operator therefore has two choices. It can stay well away in frequency. Or it can copy the neighbour's period and split and align its frame timing. Alignment needs a GPS-disciplined clock or PPS input on the gNB radio (Chapter 6, sections 6.2 and 6.14).
3. **FDD bands need it too.** A bursty signal in an FDD band can be an uplink you have not identified, radar, or another unlicensed system. Knowing that it is bursty and not periodic is useful evidence.

**Before you start.**

- The cabled checks of section 5.6.3 passed for your survey receiver.
- You know the centre of the carrier you want to examine, from your sweep. Store it as `TDD_PROBE_HZ`.
- The capture sample rate must cover the carrier's width with some spectrum to spare on each side (for a 20 MHz carrier use 30.72 Msps). The spare spectrum lets the tool see the true noise floor beside a continuous carrier.

**Steps.**

1. Set the probe frequency and capture length. Two hundred milliseconds holds forty 5 ms periods.

   ```bash
   # on the RAN host
   source ~/lab.env
   : "${TDD_PROBE_HZ:=3619200000}"            # >>> CHANGE: the carrier centre seen in your sweep
   : "${TDD_PROBE_RATE:=30720000}"
   export TDD_PROBE_HZ TDD_PROBE_RATE
   export TDD_PROBE_N=$((TDD_PROBE_RATE / 5))  # 0.2 s of samples
   mkdir -p "$SURVEY_DIR/tdd"
   ```

2. Capture with the receiver's own tool, exactly as in section 5.5, only with the new centre, rate and length.

   - **USRP (UHD):**

     ```bash
     "$UHD_RX_TOOL" --args "serial=$UE_SDR_SERIAL" --type short --rate "$TDD_PROBE_RATE" \
       --freq "$TDD_PROBE_HZ" --gain "$SURVEY_GAIN" --nsamps "$TDD_PROBE_N" \
       --file "$SURVEY_DIR/tdd/probe_fc${TDD_PROBE_HZ}.cs16"
     ```

   - **bladeRF:** use section 5.5.5's `bladeRF-cli` line with `set frequency rx $TDD_PROBE_HZ`, `set samplerate rx $TDD_PROBE_RATE`, a matching `set bandwidth rx`, `n=$TDD_PROBE_N`, and the file name `$SURVEY_DIR/tdd/probe_fc${TDD_PROBE_HZ}.cs16`. Its samples are SC16Q11, so later use `--iq-full-scale 2048`.

   A capture with overflow warnings is not valid: the gaps look like "off" time. Repeat it at a lower rate if needed.

3. Analyse it:

   ```bash
   python3 "$KIT/book/tools/ch05-tdd-duty.py" --input "$SURVEY_DIR/tdd/probe_fc${TDD_PROBE_HZ}.cs16" \
     --sample-rate "$TDD_PROBE_RATE" --iq-full-scale 32768 \
     --window-us 35.7 --svg "$SURVEY_DIR/tdd/probe.svg" --csv "$SURVEY_DIR/tdd/probe.csv"
   ```

   Use `--window-us 71.4` for a 15 kHz carrier, 35.7 for 30 kHz and 8.9 for 120 kHz. Each is about one symbol. For a typical 5 ms TDD neighbour you should see something shaped like this. It is the tool's real output for a synthetic DDDDDDDSUU signal sampled at 15.36 Msps:

   ```text
   windows analysed      2855 x 35.0 us
   floor / p99           -29.6 / -5.3 dB (relative, uncalibrated)
   duty cycle            75.0 % of time above floor+threshold
   best period           5 ms (correlation 0.88)
   on-fraction / period  74.8 %
   median burst / gap    3.748 ms / 1.261 ms
   classification        TDD-like: repeats every 5 ms
   ```

   Each line means:

   - **`on-fraction 74.8 %`** matches seven downlink slots plus six symbols of the special slot: (7 × 14 + 6) / 140 = 74.3 %.
   - **The 3.75 ms burst** is the downlink part of each period.
   - **The 1.26 ms gap** is the guard and the uplink. This neighbour's own uplink, from phones you cannot hear well, is below the threshold.

![Figure 5-4: A TDD carrier in the time domain](images/diagrams/ch05-tdd-envelope.svg)

*Figure 5-4: `ch05-tdd-duty.py --svg` output for a synthetic DDDDDDDSUU carrier. The downlink bursts repeat every 5 ms. The gaps hold the guard symbols and an uplink too weak to see from this position.*

4. Read the classification and act on it.

   Table 5-3: What each `ch05-tdd-duty.py` classification means and what you do about it.

   | Classification | Meaning | What you do |
   |---|---|---|
   | `TDD-like: repeats every X ms` | a synchronised TDD network | avoid that channel and its neighbours, or adopt period X and the same DL share and plan GPS-aligned timing (section 6.14) |
   | `continuous` | an FDD downlink or a broadcast carrier | treat as permanently occupied |
   | `bursty but not periodic` | uplink bursts, radar, Wi-Fi-like or intermittent use | repeat at other times of day (section 5.7); treat as occupied unless it disappears |
   | `nothing above threshold` | noise only, or your gain is too low | confirm with the cabled tone test before believing it |

**Check.**

- The self-test passes.
- The capture has no overflow warnings.
- The SVG shows the same pattern the text reports.
- A carrier you recorded in the sweep's maximum trace is also visible here.

**If it goes wrong.**

- `continuous` reported for a carrier you know is TDD: the capture is narrower than the carrier, so no noise floor is visible beside it. Use a wider sample rate, or measure the floor with a 50-ohm load on the receiver and pass it as `--noise-db`.
- Period found at twice the expected value: the special slot or uplink varies between periods. Look at the SVG. The tool prefers the shortest period that explains the pattern, but a weak, irregular uplink can mislead it.
- Everything `bursty`: your capture has gaps (overflows), or the window is far longer than a symbol.

> **With an AI agent.** The analysis is offline and safe to delegate.
>
> ```text
> Run book/tools/ch05-tdd-duty.py --selftest, then analyse this capture with
> --window-us <value for the carrier's SCS> and the correct --iq-full-scale.
> Show the full report and describe the SVG. If it is TDD-like, compute the
> DL/UL symbol shares for the common patterns DDDSU (2.5 ms) and DDDDDDDSUU
> (5 ms) and say which one the measured on-fraction matches. Do not open any
> radio and do not choose a channel for me.
> ```
>
> You decide whether to avoid the neighbour or synchronise with it. Synchronising requires their pattern and a GPS-aligned clock, not just a guess.

## 5.8 Translate a measured interval into cell parameters

**What we are doing.** We are producing a frequency worksheet rather than immediately editing a live gNB. The worksheet records band, duplex mode, spacing, nominal width, grid width, DL/UL centre and point A, SSB frequency/ARFCN/GSCN, `offsetToPointA`, `k_SSB`, CORESET#0 row and expected control/data regions.

**Why.** A quiet interval is measured in Hz. OAI configuration needs several related integers. Changing only `absoluteFrequencySSB` can leave the resource grid elsewhere, misplace initial control or make the channel extend beyond an authorised edge. Chapter 6 applies the reviewed tuple to the correct configuration fields; this chapter establishes the arithmetic and evidence first.

**Before you start.** The guarded interval passes section 5.7 in both directions, subject to written authorised limits. Use the SSB raster and CORESET table for the actual band/spacing. Treat the book's n1 tuple as measured history with its explicit raster question, not a universal replacement for the new site's worksheet.

**Steps.**

1. Start with the full nominal channel width. Subtract both external guards from the measured quiet interval to find the allowable centre interval. Pair it with the shifted UL interval in FDD. Snap a proposed channel reference only to its permitted channel raster, then select a valid SSB reference inside its grid. Do not assume those references coincide. Check the SSB's full 240-subcarrier extent, not only SS_REF.
2. Select a supported resource-block count and spacing for the nominal width. The n1 default is 52 RB at 15 kHz. With zero carrier-grid offset, point A is the centre minus half the grid width under the kit's frequency convention. Convert point A and SSB to exact global ARFCNs. Reject fractional results instead of silently rounding. Calculate SSB offsets in the proper reference units, then choose the applicable CORESET row whose region fits the grid.
3. Inspect the n1-only kit helper and reproduce its real output:

   ```bash
   # on the RAN host or your workstation; arithmetic only
   sed -n '1,100p' "$KIT/ran/site/nr-arfcn.py"
   python3 "$KIT/ran/site/nr-arfcn.py" 2164.85
   ```

   You should see the source followed by this locally reproduced line:

   ```text
   DL_CENTER_MHZ=2164.85 GSCN=5411 SSB_ARFCN=432970 DL_POINTA_ARFCN=432034 UL_POINTA_ARFCN=394034 UL_CENTER_MHZ=1974.85 CARRIER_MHZ=2160.17-2169.53
   ```

   This script has one positional argument in MHz, defaulting to 2164.85. It has no `--band`, bandwidth or numerology option. Do not pass `--band 78` and assume it understood you.

### 5.8.1 Read nr-arfcn.py line by line

Its executable calculation is short enough to inspect completely. The initial shebang chooses Python 3 through the environment. The opening docstring states its n1/52-RB/15-kHz scope and the intended synchronisation-raster selection. Its `offsetToPointA = 26` sentence needs the correction explained in section 5.3.3. `import sys` supplies the argument list and process-exit mechanism.

Inside `compute(want_mhz)`, `best = None` means no raster point has yet been selected. `for n in range(1, 2500)` enumerates N = 1 through 2499. `for m in (1, 3, 5)` enumerates the three ordinary below-3-GHz offsets. The exact frequency and GSCN lines are:

```python
f = n * 1.2 + m * 0.05
gscn = 3 * n + (m - 3) // 2
```

All frequencies there are MHz. `// 2` is integer floor division; `(m − 3)` is even for these choices, including the negative value at M = 1. The `if best is None or abs(f - want_mhz) < abs(best[0] - want_mhz)` comparison retains the nearest candidate. Strict `<` means the first encountered point wins an exact tie. `best = (round(f, 3), gscn)` stores the frequency rounded to a kilohertz and its GSCN. `ssb, gscn = best` unpacks them after enumeration.

The next real lines establish the resource grid:

```python
pointa = round(ssb - 26 * 0.18, 3)
lo, hi = pointa, round(pointa + 52 * 0.18, 3)
if lo < 2110 or hi > 2170:
    raise SystemExit(f"carrier {lo}-{hi} MHz falls outside band n1 DL (2110-2170 MHz)")
to_arfcn = lambda mhz: round(mhz / 0.005)
```

`26 × 0.18` subtracts half the 52-RB grid. `lo` and `hi` describe its 9.36 MHz extent. The conditional rejects a grid outside n1's DL bounds and `SystemExit` stops the program with a message. The small conversion function divides MHz by 0.005 MHz per ARFCN. Its `round()` assumes a valid 5 kHz frequency; the script does not independently check that assumption for arbitrary modifications.

The returned dictionary contains `DL_CENTER_MHZ`, `GSCN`, `SSB_ARFCN`, `DL_POINTA_ARFCN`, `UL_POINTA_ARFCN`, `UL_CENTER_MHZ` and the textual grid interval `CARRIER_MHZ`. UL point A and centre are exactly 190 MHz below DL, hard-coded for n1. Under `if __name__ == "__main__":`, the script converts the first argument to `float`, or chooses its default. The final `print(" ".join(f"{k}={v}" for k, v in r.items()))` emits space-separated assignments in dictionary order. It writes no file and touches no radio.

There are two important limits beyond the misleading offset comment. The band-edge check covers the 9.36 MHz grid, despite the docstring saying the whole 10 MHz carrier. It does not check nominal ±5 MHz edges or external guards. It also chooses the nearest global synchronisation point before doing a band check; it does not search all legal channel/SSB/grid combinations for your constraints. Manual equivalents are the two raster equations, a 4.68 MHz subtraction and a 190 MHz UL subtraction. Use the helper to reproduce its defined tuple, not as a general standards validator.


### 5.8.2 Work the n1 example without hiding the edges

For the as-built 2164.85 MHz cell:

- DL centre and SS_REF are 2164.85 MHz; SSB ARFCN is 2164.85 / 0.005 = 432970; GSCN is 5411.
- DL point A is 2164.85 − 4.68 = 2160.17 MHz, ARFCN 432034. UL point A is 1970.17 MHz, ARFCN 394034. UL centre is 1974.85 MHz.
- SSB lower coordinate is 2163.05 MHz. `offsetToPointA = (2163.05 − 2160.17) / 0.18 = 16`; `k_SSB = 0`.
- Table 13-1 row 7 gives 48 RB, one symbol, offset 16. CORESET starts at CRB 0 and extends through CRB 47, a frequency interval from point A to point A + 8.64 MHz.
- The nominal 10 MHz channel is 2159.85–2169.85 MHz, not the helper's `CARRIER_MHZ` interval. Its paired UL nominal channel is 1969.85–1979.85 MHz. Both nominal channels fit the full n1 limits, although the channel-raster question remains.
- Translating the historical CRB 0–15 SIB1 allocation gives 2160.17–2163.05 MHz on DL. Confirm the actual scheduler allocation after launch. The 0.5 MHz external guard would require measurements beyond each nominal edge; the upper guard extends beyond the full band's edge in this example. Quiet spectrum outside a band may be measured, but emission limits and any required spectral margin need separate review.

These intervals use the grid-coordinate convention of the kit: point A at the lowest subcarrier reference, upper boundary one subcarrier step beyond the final included subcarrier. They are planning coordinates, not measured emission-mask edges. An **emission mask** specifies permitted radiated or conducted power versus frequency offset. Passing a grid-boundary calculation does not establish compliance with it.

### 5.8.3 Work another FDD example: n3 with an offset SSB

This is an arithmetic example, not a measured available channel. Choose a channel reference of 1842.00 MHz, 52 RB at 15 kHz and UL offset −95 MHz. The DL point A is 1837.32 MHz; UL point A is 1742.32 MHz; their ARFCNs are 367464 and 348464. Nominal DL edges are 1837.00–1847.00 MHz and UL edges 1742.00–1752.00 MHz.

Choose SS_REF = 1842.15 MHz: N = 1535, M = 3, GSCN = 4605 and SSB ARFCN = 368430. This is within the local n3 GSCN subset 4517–4693. The carrier reference 1842.00 MHz is on the n3 100 kHz channel sequence. SSB and channel centre deliberately differ by 150 kHz.

The SSB starts at 1840.35 MHz. Relative to point A, this is 3.03 MHz = 16 × 180 kHz + 10 × 15 kHz. Therefore `offsetToPointA = 16` and `k_SSB = 10`. Table 13-1 row 7 again gives start CRB 0, width 48 RB and one symbol for this 15/15 kHz configuration. An example CRB 0–15 PDSCH would span 1837.32–1840.20 MHz; the actual SIB1 allocation must come from the scheduler, not this analogy.

> **Not verified in our lab:** Check n3 support on your phone and confirm the channel and SSB reference against your 3GPP release. Check the signalled offset and actual SIB1 allocation on your OAI build.

### 5.8.4 Work a TDD example: n78 at 30 kHz

Choose a nominal 10 MHz channel with 24 RB at 30 kHz, giving an 8.64 MHz grid. Choose centre and SS_REF 3501.12 MHz, a point on the 30 kHz channel raster and the n78 synchronisation raster. The above-3-GHz formula gives N = 348 and GSCN = 7847. SSB ARFCN is `600000 + (3501.12 − 3000)/0.015 = 633408`.

Point A is 3501.12 − 4.32 = 3496.80 MHz, ARFCN 633120. DL and UL point A are equal in TDD. Nominal edges are 3496.12–3506.12 MHz. The SSB now spans 7.2 MHz because its 240 subcarriers use 30 kHz spacing. It starts at 3497.52 MHz, 0.72 MHz above point A. That is `offsetToPointA = 4` in 15 kHz RB reference units, or two 30 kHz CRBs; `k_SSB = 0`.

For 30/30 kHz under the local 10 MHz minimum-bandwidth branch, use table 13-4 rather than table 13-1. Its row 2 gives 24 RB, two symbols and RB offset 2. The first SSB RB is CRB 2, so CORESET#0 starts at 2 − 2 = 0 and fits the 24-RB grid. Row 0 would start at CRB 2 and overrun that grid. There is no universal reason to retain n1's index 7 here.

This calculation does not configure the TDD pattern, access opportunities or timing. A **TDD pattern** assigns DL, UL and switching resources over time. Neighbouring TDD networks with incompatible patterns can interfere strongly even when averaged spectra look similar. The kit's earlier n78 hardware trial failed, so this example supplies arithmetic only; it is not a claim of a working n78 cell on that bladeRF setup.

> **Not verified in our lab:** Confirm the minimum n78 channel width and the applicable CORESET#0 table for your release and devices. Check timing, search space and SIB1 allocation in a reference-based n78 run.

**Check.** Independently recompute every frequency from the stored ARFCNs, then each interval from point A, RB count and spacing. Check nominal edges, extra guards, the band's channel raster, GSCN subset, SSB extent, k_SSB, CORESET start/width and both FDD directions. Compare the actual SIB1 frequencies against the survey's maximum and occupancy traces. Complete the applicable lab checks before asking for launch approval. Chapter 6 needs the reviewed values in `~/lab.env`, followed by explicit configuration-field/readback checks; merely exporting a variable does not edit `GNB_CONF`.

**If it goes wrong.** OAI reports a negative or out-of-grid CORESET → wrong table, index, offset units or SSB placement → recompute all coordinates together. The helper accepts a channel near a band edge → inspect its nominal width, since the helper tests only the grid. A phone finds MIB but no SIB1 → investigate the actual control and PDSCH allocations before changing core identities or subscriber data.

> **With an AI agent.** Give it the measured quiet intervals, full tuple and local OAI source paths. Allow offline arithmetic and a proposed worksheet only.
>
> ```text
> Independently derive DL/UL centre, point-A ARFCNs, SSB ARFCN/GSCN,
> offsetToPointA, k_SSB and CORESET#0 start/width from this worksheet.
> Quote the exact local nr_common.c functions and TS 38.213 table arrays.
> Check nominal channel plus guards in both directions, channel raster and
> actual SIB1 allocation. Do not edit a live configuration or open hardware.
> Show unresolved standard/version assumptions; do not certify them by rounding.
> ```
>
> Review all arithmetic and the source quotations yourself. Any later OAI source change follows Chapter 4's line-by-line review/build workflow; this chapter introduces no OAI patch.

### 5.8.5 Plan a cell in any band with ch05-bands.py

**What we are doing.** We are replacing the n1-only helper `nr-arfcn.py` with a planner that works for any band, any subcarrier spacing and any width. The planner runs the same three steps you did by hand in sections 5.8.2–5.8.4:

1. Snap the requested centre to the band's channel raster.
2. Place point A half a grid below the centre.
3. List every SSB position on the band's synchronisation raster that fits inside the grid.

For each SSB position it reports:

- `absoluteFrequencySSB`;
- the `k_SSB` and `offsetToPointA` that **OAI itself** will derive, computed with OAI's own `get_ssb_subcarrier_offset()` and `get_ssb_offset_to_pointA()` formulas, including their assertions;
- the software UE's `--ssb` value (section 4.6 and Chapter 7);
- the CORESET#0 indices that fit, taken from OAI's copy of TS 38.213 Tables 13-1 to 13-10.

**Why.**

- **A wrong tuple fails late.** Copying a working tuple from another band, or rounding an off-raster frequency, produces a configuration that passes a quick look but fails at the worst moment. It can fail as an assertion when the gNB starts, as a phone that never finds SIB1, or as a channel that is not standards-compliant.
- **Our own n1 tuple is the example.** Its centre is not on the 100 kHz raster (section 5.3.1). The planner shows the compliant alternative in section 5.8.6.
- **It uses the right table.** The planner reads `nr_bandtable[]` and `sync_raster[]` from your OAI tree, so it can never use a raster or GSCN range that your build does not have.

**Before you start.**

- Section 5.3.5's self-test passed.
- You have a measured quiet interval (section 5.7) and your authorised edges.
- Decide the **subcarrier spacing** and **PRB count** using Table 5-4. These are the common OAI combinations. A **PRB count** is the width in resource blocks: 52 PRB at 15 kHz fills a 10 MHz channel.

Table 5-4: Common channel widths, spacings and PRB counts OAI is often run with (TS 38.101 transmission bandwidth configuration). OAI reference configs exist for the starred rows.

| Channel | 15 kHz (FR1) | 30 kHz (FR1) | 120 kHz (FR2) | Typical sample rate (FR1, split 8) |
|---|---|---|---|---|
| 5 MHz | 25 PRB | 11 PRB | – | 7.68 Msps |
| 10 MHz | 52 PRB* | 24 PRB* | – | 15.36 Msps |
| 20 MHz | 106 PRB* | 51 PRB* | – | 30.72 Msps |
| 40 MHz | 216 PRB | 106 PRB* | – | 61.44 Msps (or 46.08 with 3/4 sampling) |
| 50 MHz | 270 PRB | 133 PRB | 32 PRB* | – |
| 100 MHz | – | 273 PRB* | 66 PRB* | 122.88 Msps |
| 200 MHz | – | – | 132 PRB | – |


**Steps.**

1. Plan the cell. Replace the band, spacing, PRB and centre with your own values:

   ```bash
   # on any machine with the OAI source
   source ~/lab.env
   python3 "$KIT/book/tools/ch05-bands.py" plan --band "$NR_BAND" --scs "$SCS_KHZ" --prb "$N_PRB" \
     --centre-mhz "$(python3 -c "print($DL_FREQ_HZ/1e6)")"
   ```

   With the book's defaults this plans our n1 cell. The output is explained in section 5.8.6.

2. Read the header lines first:

   - the requested centre, and whether it **moved** to the nearest raster point;
   - point A and its ARFCN;
   - whether the grid is inside the band;
   - for FDD, the uplink centre and uplink point A;
   - for TDD, the reminder that uplink point A equals downlink point A and that a TDD pattern is needed.

3. Choose one SSB row:

   - Prefer a row whose CORESET#0 list contains an index whose CORESET **starts at CRB 0** and is as wide as possible. The SIB1 control channel then sits in a predictable place.
   - Prefer an SSB near the centre of a quiet stretch, away from any interferer you measured.
   - If the list says `none: move the SSB or centre`, no CORESET#0 row fits that SSB in your grid. Pick another row, or move the centre by one raster step and rerun.

4. Write the chosen values into `~/lab.env` with a comment saying where they came from:

   - `DL_FREQ_HZ` is the snapped centre.
   - `SSB_ARFCN` is `absoluteFrequencySSB`.
   - `DL_POINTA_ARFCN` and `UL_POINTA_ARFCN` are the two point-A values.
   - `SSB_SUBCARRIER_OFFSET` is the row's `k_SSB`, recorded for your own checking. OAI derives it itself from the two ARFCNs.
   - `CORESET0_INDEX` is the index you chose.
   - `RFSIM_SSB_START` is the row's `UE --ssb`.

   Chapter 6 section 6.13.1 runs this new tuple in the simulator before anything transmits.

**Check.** Recompute one row by hand with the formulas of sections 5.3.1–5.3.3. For the row you chose:

- `ch05-bands.py freq <absoluteFrequencySSB>` must print the SS_REF of that row;
- `ch05-bands.py freq <point A>` must print the point A frequency.

**If it goes wrong.**

- `STOP: n<B> has no <S> kHz SSB entry`: the band does not allow that SSB spacing. The message lists the ones it does. Pass `--ssb-scs`.
- `point A ... not representable`: the grid edge falls between ARFCNs. Change the PRB count or the centre by one raster step.
- No SSB rows at all: the grid is too narrow, or too close to a band edge, for any synchronisation-raster point to fit. Widen it or move it inward.

> **With an AI agent.**
>
> ```text
> Run book/tools/ch05-bands.py plan for band <B>, SCS <S>, <N> PRB, centre <F>
> MHz. For the row with the CORESET#0 index starting at CRB 0, recompute by hand:
> centre on the channel raster, point A, SS_REF from the GSCN, k_SSB and
> offsetToPointA with the formulas in OAI's common/utils/nr/nr_common.c. Show
> both results side by side. Do not edit lab.env or any gNB configuration.
> ```
>
> Copy the values into `~/lab.env` yourself, only after the hand check agrees.

### 5.8.6 A raster-compliant replacement for our own n1 tuple

This is the planner's output for our cell, with the book's defaults:

```text
n1 FDD FR1: 52 PRB x 12 x 15 kHz = 9.36 MHz grid
  requested centre 2164.85 MHz -> on 100 kHz channel raster: 2164.8000 MHz (NR-ARFCN 432960)  [moved to the nearest raster point]
  point A 2160.1200 MHz  dl_absoluteFrequencyPointA = 432024
  grid 2160.1200-2169.4800 MHz inside DL band edges: yes  (also check the nominal channel edges and your licence)
  UL: centre 1974.8000 MHz, ul_absoluteFrequencyPointA = 394024  (UL offset -190 MHz)
  SSB 15 kHz candidates (OAI-derived k_SSB/offsetToPointA; CORESET#0 from TS 38.213 Table 13-1):
    GSCN   SS_REF MHz    absoluteFrequencySSB  k_SSB  offsetToPointA  UE --ssb  SSB CRB  CORESET#0 indices that fit
    5406   2162.5500     432510                6      3               42        3        0(24RB@3) 1(24RB@1) 3(24RB@3) 4(24RB@1)
    5409   2163.7500     432750                2      10              122       10       0(24RB@10) 1(24RB@8) 2(24RB@6) 3(24RB@10) 4(24RB@8) 5(24RB@6)
    5412   2164.9500     432990                10     16              202       16       0(24RB@16) 1(24RB@14) 2(24RB@12) 3(24RB@16) 4(24RB@14) 5(24RB@12) 6(48RB@4) 7(48RB@0) 8(48RB@4) 9(48RB@0) 10(48RB@4) 11(48RB@0)
    5415   2166.1500     433230                6      23              282       23       0(24RB@23) 1(24RB@21) 2(24RB@19) 3(24RB@23) 4(24RB@21) 5(24RB@19)
    5418   2167.3500     433470                2      30              362       30       1(24RB@28) 2(24RB@26) 4(24RB@28) 5(24RB@26)
    ... (more; raise --max)
```

Read it against what we actually ran:

- **The centre moved by 50 kHz**, from 2164.85 to 2164.80 MHz, because 2164.85 MHz is not a multiple of 100 kHz.
- **The SSB cannot sit exactly on the resource-block grid.**
  - Any n1 centre on the 100 kHz raster puts point A on a 10 kHz-aligned frequency. Every n1 synchronisation-raster point is N × 1.2 MHz plus 50, 150 or 250 kHz. So the distance from point A to an SSB is never a whole number of 180 kHz resource blocks.
  - Some distances are a whole number of 15 kHz subcarriers. Those are the rows the planner lists, and the remainder is `k_SSB`.
  - That is why every row has a non-zero `k_SSB`, and why the historical kit centred the SSB on the carrier and left the raster.
- **Row GSCN 5412 is the closest equivalent of our cell.** It keeps `offsetToPointA = 16`, adds `k_SSB = 10` (150 kHz), and keeps CORESET#0 index 7 starting at CRB 0 with 48 RB. The software UE then needs `--ssb 202` instead of 192.

So the compliant tuple is: centre 2164.80 MHz (NR-ARFCN 432960), `SSB_ARFCN=432990`, `DL_POINTA_ARFCN=432024`, `UL_POINTA_ARFCN=394024`, `CORESET0_INDEX=7`, `RFSIM_SSB_START=202`.

We ran this exact tuple on loopback without a core, using the pinned OAI build. We changed only the three ARFCN fields in the rfsim twin of our n1 gNB and started the OAI software UE with `-C 2164800000 --CO -190000000 -r 52 --numerology 0 --band 1 --ssb 202`. The gNB printed that same UE command line by itself. The UE found the SSB at subcarrier offset 202, decoded SIB1, completed 4-step random access and received RRCSetup. Section 6.13.1 shows how to repeat it.

> **Not verified in our lab:** Confirm conducted or authorised over-the-air operation on your hardware, including attachment on your target handset.

Section 5.8.3 already worked a non-zero `k_SSB` example in n3 by hand. The planner reproduces it:

```bash
python3 "$KIT/book/tools/ch05-bands.py" plan --band 3 --scs 15 --prb 52 --centre-mhz 1842
```

The row with GSCN 4605 shows `absoluteFrequencySSB 368430`, `k_SSB 10` and `offsetToPointA 16`.

### 5.8.7 A low-band FDD example: n28 at 15 kHz

Low bands carry further and penetrate buildings better. They suit a lab that must cover several rooms. The planner for a 10 MHz n28 cell centred at 780.5 MHz gives:

```text
n28 FDD FR1: 52 PRB x 12 x 15 kHz = 9.36 MHz grid
  requested centre 780.5 MHz -> on 100 kHz channel raster: 780.5000 MHz (NR-ARFCN 156100)
  point A 775.8200 MHz  dl_absoluteFrequencyPointA = 155164
  grid 775.8200-785.1800 MHz inside DL band edges: yes  (also check the nominal channel edges and your licence)
  UL: centre 725.5000 MHz, ul_absoluteFrequencyPointA = 144164  (UL offset -55 MHz)
  SSB 15 kHz candidates (OAI-derived k_SSB/offsetToPointA; CORESET#0 from TS 38.213 Table 13-1):
    GSCN   SS_REF MHz    absoluteFrequencySSB  k_SSB  offsetToPointA  UE --ssb  SSB CRB  CORESET#0 indices that fit
    1943   777.6500      155530                2      0               2         0        0(24RB@0) 3(24RB@0)
    1946   778.8500      155770                10     6               82        6        0(24RB@6) 1(24RB@4) 2(24RB@2) 3(24RB@6) 4(24RB@4) 5(24RB@2)
    1949   780.0500      156010                6      13              162       13       0(24RB@13) 1(24RB@11) 2(24RB@9) 3(24RB@13) 4(24RB@11) 5(24RB@9) 6(48RB@1) 8(48RB@1) 10(48RB@1)
    1952   781.2500      156250                2      20              242       20       0(24RB@20) 1(24RB@18) 2(24RB@16) 3(24RB@20) 4(24RB@18) 5(24RB@16) 7(48RB@4) 9(48RB@4) 11(48RB@4)
    1955   782.4500      156490                10     26              322       26       0(24RB@26) 1(24RB@24) 2(24RB@22) 3(24RB@26) 4(24RB@24) 5(24RB@22)
```

- **The UL offset is −55 MHz.** The uplink centre is 725.5 MHz, so the survey must clear 720.5–730.5 MHz as well as the downlink.
- **Which row?** GSCN 1952 keeps index 7, a 48 RB CORESET, but it starts at CRB 4. Index 9 does the same with two symbols. GSCN 1949 offers index 6/8/10 starting at CRB 1. Either is valid. The table makes the choice visible instead of hiding it.
- **The radio must reach about 700 MHz.** The bladeRF 2.0 micro, USRP B2xx and LimeSDR do. The bladeRF 1 x40, whose RF range starts at about 300 MHz, also does. Antennas for 700 MHz are much larger than for 2 GHz (section 6.15).

> **Not verified in our lab:** Check the selected n28 tuple in your OAI reference configuration. Confirm acquisition and access on your radio and handset before relying on the calculated result.

### 5.8.8 A mid-band TDD example: n41 at 30 kHz, 40 MHz

OAI ships `gnb.sa.band41.fr1.106PRB.usrpb210.conf`. Plan its cell, 106 PRB at 30 kHz centred at 2593.35 MHz:

```bash
python3 "$KIT/book/tools/ch05-bands.py" plan --band 41 --scs 30 --prb 106 --centre-mhz 2593.35 --max 200 | grep -E 'n41|centre|point A|grid|TDD:|GSCN|6483'
```

You should see:

```text
n41 TDD FR1: 106 PRB x 12 x 30 kHz = 38.16 MHz grid
  requested centre 2593.35 MHz -> on 30 kHz channel raster: 2593.3500 MHz (NR-ARFCN 518670)
  point A 2574.2700 MHz  dl_absoluteFrequencyPointA = 514854
  grid 2574.2700-2612.4300 MHz inside DL band edges: yes  (also check the nominal channel edges and your licence)
  TDD: ul_absoluteFrequencyPointA = dl_absoluteFrequencyPointA = 514854; add a TDD pattern (Chapter 6)
    GSCN   SS_REF MHz    absoluteFrequencySSB  k_SSB  offsetToPointA  UE --ssb  SSB CRB  CORESET#0 indices that fit
    6483   2593.3500     518670                0      86              516       43       0(24RB@43) 1(24RB@42) 2(24RB@41) 3(24RB@40) 4(24RB@39) 5(24RB@43) 6(24RB@42) 7(24RB@41) 8(24RB@40) 9(24RB@39) 10(48RB@31) 11(48RB@29) 12(48RB@27) 13(48RB@31) 14(48RB@29) 15(48RB@27)
```

- **It matches OAI's own config.** That file uses `absoluteFrequencySSB = 518670`, `dl_absoluteFrequencyPointA = 514854` and CORESET#0 index 12. The planner reproduces it exactly: the SSB is centred, `k_SSB` is 0 and index 12 fits.
- **The table entry differs from n1's.** n41 uses a 30 kHz channel raster: the centre must be a multiple of 30 kHz from 2496 MHz. Its GSCN step is 3, which is why the `band 41` output in section 5.3.5 shows `/3`.
- **The radio must sample fast.** 40 MHz at 30 kHz needs 61.44 Msps in each direction. A USB 3 SDR such as the B210 can just do this. The bladeRF family's 56 MHz instantaneous bandwidth is marginal for it, and the bladeRF 1 x40's 28 MHz is not enough (section 6.15).

### 5.8.9 An FR2 example: n257 at 120 kHz

OAI's continuous-integration tests run an FR2 cell in the RF simulator from `ci-scripts/conf_files/gnb.sa.band257.u3.66prb.rfsim.conf`: 66 PRB at 120 kHz, about 95 MHz wide. Plan it:

```bash
python3 "$KIT/book/tools/ch05-bands.py" plan --band 257 --scs 120 --prb 66 --centre-mhz 27975.36 --max 2
```

You should see:

```text
n257 TDD FR2: 66 PRB x 12 x 120 kHz = 95.04 MHz grid
  requested centre 27975.36 MHz -> on 120 kHz channel raster: 27975.3600 MHz (NR-ARFCN 2078755)
  point A 27927.8400 MHz  dl_absoluteFrequencyPointA = 2077963
  grid 27927.8400-28022.8800 MHz inside DL band edges: yes  (also check the nominal channel edges and your licence)
  TDD: ul_absoluteFrequencyPointA = dl_absoluteFrequencyPointA = 2077963; add a TDD pattern (Chapter 6)
  SSB 120 kHz candidates (OAI-derived k_SSB/offsetToPointA; CORESET#0 from TS 38.213 Table 13-8):
    GSCN   SS_REF MHz    absoluteFrequencySSB  k_SSB  offsetToPointA  UE --ssb  SSB CRB  CORESET#0 indices that fit
    22470  27948.0000    2078299               0      8               48        4        0(24RB@4) 1(24RB@0) 4(24RB@24)
    22471  27965.2800    2078587               0      32              192       16       0(24RB@16) 1(24RB@12) 2(48RB@2) 3(48RB@2) 4(24RB@36)
    ... (more; raise --max)
```

The first row is exactly OAI's CI cell:

- `absoluteFrequencySSB = 2078299` and point A 2077963;
- the UE command OAI's CI uses: `-C 27975360000 -r 66 --numerology 3 --ssb 48 --band 257`.

What is new in FR2:

- **ARFCN steps are 60 kHz.** Above 24.25 GHz, one ARFCN step is 60 kHz: F = 24250.08 MHz + 60 kHz × (N − 2016667).
- **GSCN steps are 17.28 MHz:** SS_REF = 24250.08 MHz + N × 17.28 MHz, GSCN = 22256 + N.
- **`offsetToPointA` is counted in 60 kHz resource blocks**, not 15 kHz ones.
- **CORESET#0 uses Tables 13-7 to 13-10.** Some rows have negative offsets: the CORESET is placed above the SSB in frequency ("multiplexing pattern 3"). OAI subtracts one more RB when `k_SSB` > 0 for those rows. The planner applies the same rule.
- **You cannot survey FR2 with the SDRs of section 5.5.** Their tuners stop at 6 or 7.2 GHz. An FR2 survey needs a mmWave down-converter in front of the SDR, or a spectrum analyser rated to 30–40 GHz. Section 6.15 explains the hardware. For learning, the RF simulator needs neither (section 6.15.3).

We ran this cell in the RF simulator with the pinned OAI build, adapted to our identities with section 6.13's tool. The OAI UE with `-C 27975360000 -r 66 --numerology 3 --ssb 48 --band 257` decoded SIB1, completed random access and received RRCSetup. The loopback run had no core, and we have not tested FR2 hardware in our lab.


## 5.9 Case study: a synchronised phone with unreadable SIB1

**What we are doing.** We are connecting the survey to a real access failure. This is the sanitised account from the local n1 interference note and the kit fault register. The original site and identities are deliberately omitted.

**Why.** The strongest peak does not have to cover the SSB centre to prevent access. System information elsewhere in the grid can be the first fatal collision. Seeing a PCI or a MIB is evidence of one stage only.

With the gNB idle and the independent receiver at gain 30, external carriers occupied 2110–2159 MHz. They were 7–21 dB above the estimated floor. The strongest interval was 2110–2114 MHz, 18–21 dB above it. The survey found quiet observations at 2099–2109 MHz and 2160–2168 MHz, and approximately 10 dB level swings within minutes. The lower quiet interval lies outside n1 DL; it was not an available n1 channel simply because it was quiet.

Our first cell centre was 2115.65 MHz. Its point A was 2110.97 MHz. Its SSB occupied 2113.85–2117.45 MHz, straddling some interference but still allowing synchronisation and MIB decoding. With CORESET#0 index 7 and `offsetToPointA = 16`, the recorded SIB1 PDSCH occupied CRB 0–15, 2110.97–2113.85 MHz. That put the essential system information directly under the strongest external carrier. The note reports that the OAI UE decoded MIB but NACKed every SIB1. A phone that never sends its first access preamble can therefore be failing before any subscriber authentication begins.

![Figure 5-5: Recorded n1 occupied and quiet intervals](images/diagrams/ch05-band-plan.svg)
*Figure 5-5: The measured interval summary and the old SIB1 collision. This is a schematic of recorded ranges, not an invented continuous PSD trace.*

We moved the cell to 2164.85 MHz, shifting its grid by 49.20 MHz. That is the as-built tuple carried into Chapters 4 and 6. It addresses the documented strong lower-band collision; it does not turn the old 8 MHz quiet observation into proof of an 11 MHz guarded interval. Later kit summaries describe 2160–2170 MHz as quiet, but the precise earlier note only establishes 2160–2168 MHz. A new site must re-survey the complete nominal edges, guards and paired UL instead of combining different summaries into a fictitious measurement.

Nor did moving frequency guarantee a large measured SNR. A later saved probe of the moved cell reported 0.9 dB SNR at gain 45 and clipped at gain 55. Receiver placement, gain and interference still mattered. The value of the case is the identified frequency collision and the staged diagnosis, not a promise that 2164.85 MHz solves every site.

**Before you start.** Apply this lesson when your own evidence shows discovery without complete system-information decoding. Do not change a working core to compensate for an untested radio hypothesis.

**Steps.**

1. Locate your actual SIB1 allocation in the decoded scheduling information or the modem's retained allocation evidence. Translate its resource blocks through point A to Hz. CORESET size alone does not reveal the PDSCH allocation.
2. Compare that span with saved maximum/occupancy data and repeat the reception at the intended UE location. Require the same sample scaling and a gain setting with headroom.
3. Change one reviewed radio-plan variable set at a time through Chapter 6's human-controlled procedure. Keep the original failed capture and write new evidence for the next attempt.

**Check.** Require decoded SIB1, not merely an SSB detection, a visible network name or a confident explanation. Section 5.10's probe cannot itself deliver that SIB1 gate; the OAI UE/handset access checks in Chapters 7 and 8 complete it.

**If it goes wrong.** Increasing transmit level appears to help briefly → traffic-dependent interference may still dominate, or the receiver may be compressing → retain the gain/level evidence and compare a quieter authorised allocation. Do not accept “more power” as an automatic remedy for this case.

> **With an AI agent.** Give it the failure note, survey, point A and actual scheduler/UE output with identities removed. Permit offline analysis into new files only.
>
> ```text
> Trace discovery, MIB and SIB1 as separate stages in this saved evidence.
> Translate the actual SIB1 allocation to Hz and compare its full span with
> the measured interference. Separate recorded facts, arithmetic and untested
> causes. Do not restart anything, increase power, retune or open hardware.
> Show the original decoding result and identify any missing allocation data.
> ```
>
> You accept only the independent decoding gate. A plausible collision explanation does not itself prove successful reception after a move.

## 5.10 After launch, verify the cell with the independent SSB probe

**What we are doing.** After the human has launched the reviewed cell through Chapter 6, we use `tools/ssb_probe.py` to observe its synchronisation signal independently. The script has three modes: `capture` records bladeRF samples; `scan` searches candidate GSCNs in a saved capture; `analyse` measures a specified SSB. Only `capture` opens hardware. The other modes work offline.

**Why.** A live gNB process does not prove that a usable SSB reaches the antenna. An SSB alone does not prove decoded MIB, SIB1 or successful access. Independent observation identifies a failure boundary before changing subscriber or core settings. The probe's limitations are essential: it supports 15 kHz SSB Case A bands n1 and n3, and sample rates that are multiples of 3.84 Msps. **Case A** is the specified SSB time-placement pattern used for these 15 kHz examples. This probe is not a general n78/30-kHz scanner and does not decode MIB or SIB1 payloads.

**Before you start.** Chapter 6's human-controlled cell launch has occurred at the reviewed band/power. The survey board is independent and idle. For n1/n3, use the actual SSB reference, centre and sample-rate metadata. For other bands use a receiver/analyser that explicitly supports their SSB case and spacing; do not force them into this script by changing its band label.

**Steps.**

1. Inspect the mode help without hardware access:

   ```bash
   # on the RAN host or your workstation; no device opened
   python3 "$KIT/tools/ssb_probe.py" --help
   python3 "$KIT/tools/ssb_probe.py" capture --help
   python3 "$KIT/tools/ssb_probe.py" scan --help
   python3 "$KIT/tools/ssb_probe.py" analyse --help
   ```

   You should see `capture`, `scan` and `analyse`, with the flags used below. Require `--device`, `--ssb`, `--fc`, `--fs`, `--bw`, `--gain`, `--ms` and `--out` on capture; file, `--fc`, `--fs` and `--band` on analysis modes. `--ssb` is a frequency in Hz here, not an ARFCN or the software UE's grid-relative `--ssb 192` argument from Chapter 4.
2. Offset the receiver centre so its own DC does not sit on the transmitter centre. The following 2.35 MHz offset follows the separation used in our saved evidence. Its suitability still depends on actual filter coverage. Add this new local variable to `~/lab.env` if retaining the arrangement:

   ```bash
   # on the RAN host; human-approved n1 receive setup
   : "${SURVEY_TUNE_HZ:=$((DL_FREQ_HZ + 2350000))}"
   export SURVEY_TUNE_HZ
   mkdir -p "$SURVEY_DIR/probe"
   test ! -e "$SURVEY_DIR/probe/own-cell.bin" &&
     test ! -e "$SURVEY_DIR/probe/own-cell.bin.json" &&
     python3 "$KIT/tools/ssb_probe.py" capture \
       --device "*:serial=$UE_SDR_SERIAL" --ssb "$((SSB_ARFCN * 5000))" \
       --fc "$SURVEY_TUNE_HZ" --fs "$SAMPLE_RATE" --bw 14000000 \
       --gain "$SURVEY_GAIN" --ms 130 --out "$SURVEY_DIR/probe/own-cell.bin"
   ```

   The `SSB_ARFCN × 5000` conversion is valid for the below-3-GHz n1/n3 segment only. For the default sample rate, you should see a capture heading reporting 1,996,800 samples and a level line. The absolute path and measured levels vary. A complete file has 7,987,200 bytes. `--ms 130` requests 130 milliseconds. **ms (milliseconds)** are thousandths of a second. The script stores a **JSON (JavaScript Object Notation)** metadata **sidecar**, a companion file describing the sample file, with centre, rate, filter, gain and device selector.

   `cmd_capture()` removes an existing output file before receiving; our explicit non-existence tests are therefore essential evidence protection. It builds the exact `set frequency rx`, `set samplerate rx`, `set bandwidth rx`, `set agc off`, `set gain rx`, `rx config`, `rx start` and `rx wait` sequence already shown in section 5.5.5. It checks file existence/minimum size and prints any output lines containing `rror`. Review all receiver output and the actual exit/size, not just the attractive level line. The metadata sidecar includes the serial inside its selector: keep it private.
3. Search the saved capture, then analyse the intended SSB:

   ```bash
   # on the RAN host or your workstation; saved capture only
   python3 "$KIT/tools/ssb_probe.py" scan "$SURVEY_DIR/probe/own-cell.bin" \
     --fc "$SURVEY_TUNE_HZ" --fs "$SAMPLE_RATE" --band "$NR_BAND"
   python3 "$KIT/tools/ssb_probe.py" analyse "$SURVEY_DIR/probe/own-cell.bin" \
     --fc "$SURVEY_TUNE_HZ" --fs "$SAMPLE_RATE" --band "$NR_BAND" \
     --ssb "$((SSB_ARFCN * 5000))" --gnb-centre "$DL_FREQ_HZ" --nrb "$N_PRB"
   ```

   You should see the searched GSCN interval, level statistics and, when detected, GSCN, frequency, PCI, SNR, frequency offset, SSS ratio, PBCH reference-signal score, burst count and inferred period. `analyse` expands those into separate lines and distinguishes transmitter feedthrough from receiver DC. Exact measurements are not prescribed; compare against the reviewed frequency and PCI, not a historical SNR target.

### 5.10.1 Follow the complete probe path

`GSCN_RANGE` restricts search to n1/n3. `gscn_hz()` and `nearest_gscn()` implement the below-3-GHz synchronisation arithmetic. `_mseq()`, `pss_seq()` and `sss_table()` generate the known synchronisation sequences; `gold()`, `pbch_dmrs()` and `dmrs_groups()` generate and map reference sequences for PBCH. A **reference signal** is a known transmitted sequence used to estimate or verify a radio channel.

`load()` reads little-endian signed 16-bit components and divides by `FULL_SCALE = 2048.0`. It discards `--skip-ms`, default ten milliseconds, then truncates to a processing-block multiple. `Spectrum.baseband()` translates and resamples by selecting frequency-domain bins. `Detector.search()` tests PSS sequences and coarse frequency-offset hypotheses at 1.92 Msps. It requires repeated suitably periodic peaks, or a single sufficiently strong one. The scan retains detections separated in frequency, then uses SSS and PBCH references to assess them. A printed detection can carry `SSS/PBCH weak: uncertain`; keep that qualification.

`analyse_ssb()` refines timing and frequency at 3.84 Msps with 256-point symbols. **CP (Cyclic Prefix)** is the repeated symbol-end segment placed before an OFDM symbol to accommodate channel delay. The probe accounts for CP and places its FFT window slightly inside it. It compares PSS signal subcarriers with nominally zeroed guard subcarriers, excluding the immediate DC neighbourhood. Its noise estimate is the median guard power divided by ln(2), an estimator appropriate to exponentially distributed ideal noise-bin power. Interference in those guards can bias the result.

The function derives PCI from PSS/SSS, tests PBCH reference hypotheses, and estimates repetition period from detected bursts. It does not implement a full broadcast-channel decoder. `cmd_analyse()` then searches a windowed full-capture FFT near the expected transmitter centre and measures the receiver sample mean at its own centre. Those two operations explain the two different “spikes” in the output.

The saved `~/captures/n1_scan_1801.txt` also contains this exact unsuccessful search:

```text
== scan 2127.000 MHz (15.36 Msps, 119 ms): band n1, GSCN 5303-5332 (30 points, 2121.650-2132.650 MHz)
   capture: rms -35.5 dBFS, peak -22.1 dBFS, clipped 0.0000% of I/Q values
   no SSB found (best PSS metric 0.134 at GSCN 5309, threshold 0.2)
```

The heading gives the receiver centre, sample rate, retained processing duration and searched references. The retained duration is shorter than the requested 130 ms because `load()` discards the initial ten milliseconds and truncates to a whole processing block. The level line shows no recorded rail hits. The last line says only that the best normalised PSS correlation did not pass this search's detection rule. It does not say that the interval contains no power: LTE or other interference need not produce an NR SSB. This is why a synchronisation scanner complements a power survey rather than replacing it.

`gscn_candidates()` uses a one-megahertz margin inside half the smaller of sample rate and recorded filter width. That is a search heuristic, not proof that an edge candidate's complete 3.6 MHz SSB lies in the flat passband. Offset-tune suspicious edge detections towards the useful capture interior and repeat under human control. A file without a sidecar defaults its filter width to sample rate; retain the independently measured filter information and check full SSB coverage yourself.

### 5.10.2 Read real probe output line by line

These exact lines come from `~/captures/n1_probe_0928_0914.txt`. They describe the **old** 2115.65 MHz cell observed with the receiver at 2118 MHz, not a new survey at the final frequency:

```text
[gain 35]   capture: rms -39.6 dBFS, peak -17.1 dBFS, clipped 0.0000% of I/Q values
[gain 35]   SNR           8.9 dB  (per SSB 8.9 to 9.0 dB, 6 SSBs)
[gain 35]   SSB EPRE      -51.4 dBFS per RE
[gain 35]   Freq offset   +338 Hz  (+0.160 ppm), gNB relative to this board
[gain 35]   PBCH DMRS     0.79  (SSB index [0], half-frame [0], period 20 ms)
[gain 35]   gNB carrier feedthrough at 2115.650 MHz: tone 24 dB above floor, -27.1 dB rel. SSB EPRE, -55.0 dBc rel. a full 52-PRB carrier at SSB EPRE
[gain 35]   This board's DC at 2118.000 MHz: -49.0 dBFS, +2.4 dB rel. SSB EPRE
```

The first line describes digital level, not power at the antenna connector. In `level_stats()`, RMS is `10 * log10(2 * mean(x*x))` over the normalised interleaved components; peak is `20 * log10(max(abs(x)))`. Clipping counts components whose absolute raw value is at least 2047. It is a percentage of individual I or Q values, not necessarily complex pairs. The gain-sweep clipping lines in section 5.4 use this same definition.

The SNR line reports mean per-RE signal power over estimated guard noise, after subtracting that noise from the signal estimate, plus its burst-to-burst range and number of detected bursts. It is neither whole-channel SNR nor proof of SIB1 quality. **EPRE (Energy Per Resource Element)** describes the per-RE reference level; this probe expresses its estimate as dBFS per RE. It is not calibrated received power in dBm.

The frequency offset is gNB error relative to this receiver's oscillator, not an absolute calibrated transmitter-frequency error. **ppm (parts per million)** expresses that relative error as one-millionth fractions of the reference frequency. Positive 338 Hz means the received reference is higher than nominal through this board's clock. Another receiver can report a different offset.

**DMRS (Demodulation Reference Signal)** is a known sequence used for channel estimation/demodulation. The PBCH DMRS value 0.79 is a normalised differential-correlation score from this algorithm. It is not 79% packet success, a decoded MIB or a calibrated modulation-quality metric. SSB index and half-frame are the selected reference hypotheses; 20 ms is the inferred period across the captured bursts. A **half-frame** is half the 10 ms radio-frame interval used here.

The feedthrough line searches near the gNB centre plus estimated frequency offset. “24 dB above floor” compares a narrow tone with nearby FFT-bin background. The −27.1 dB value compares tone power with estimated SSB EPRE. **dBc (decibels relative to carrier)** normally compares a component with carrier power; here the −55.0 dBc value is explicitly relative to a hypothetical full 52-PRB carrier at SSB EPRE. The script uses `nre = 12 * a.nrb` for that reference. It is not a measured total transmitted-carrier power or a compliance certificate.

The final line measures `abs(mean(x))**2` at the receiver's own 2118 MHz centre. That spike is physically separate from the transmitter's 2115.65 MHz feedthrough because we offset-tuned the receiver. Its +2.4 dB comparison uses the same EPRE reference. Increasing gain can make this receiver artefact large; it is not evidence that another transmitter appeared at every new tuning centre.

### 5.10.3 Use another receiver without pretending capture is generic

Only the probe's `capture` mode is bladeRF-specific. `scan` and `analyse` operate on files, but expect SC16Q11 scaling. If another receiver produces little-endian full-range cs16, preserve its original file and create a separate analysis copy scaled to that convention. For example, after selecting a file in section 5.5.4, add a default path and explicitly identify it:

```bash
# on the RAN host or your workstation; offline conversion of known full-range cs16 only
: "${SURVEY_IQ:=$SURVEY_DIR/manual/epoch1_fc${DL_FREQ_HZ}.cs16}"
export SURVEY_IQ
python3 - <<'PY'
import os, pathlib, numpy as np
src = pathlib.Path(os.environ['SURVEY_IQ'])
x = np.fromfile(src, dtype='<i2')
assert len(x) and len(x) % 2 == 0, 'STOP: incomplete cs16 IQ pairs'
assert np.max(np.abs(x.astype(np.int32))) < 32767, 'STOP: possible source clipping'
dst = pathlib.Path(os.environ['SURVEY_DIR']) / 'probe' / 'converted-sc16q11.bin'
y = np.clip(np.rint(x.astype(np.float64) / 16), -2048, 2047).astype('<i2')
with dst.open('xb') as f:
    f.write(y.tobytes())
print('PASS: new SC16Q11 analysis copy; original retained')
PY
```

You should see:

```text
PASS: new SC16Q11 analysis copy; original retained
```

This conversion deliberately reduces digital precision for compatibility. It cannot restore clipped analogue information or establish calibration. For cf32, the equivalent conversion is to interleave normalised I/Q floats, multiply by 2048, round and bound the signed values after inspecting original peaks; do not reinterpret float bytes as integers. Run the file modes with the source's actual `--fc` and `--fs`, which need not be `SURVEY_TUNE_HZ` if the file was captured elsewhere. The conversion writes no sidecar; provide the true bandwidth/rate explicitly and retain the external capture metadata. The probe's supported bands, spacing and rate restrictions remain unchanged.

**Check.** Require unclipped original samples, the expected raster/PCI, plausible repeated PSS/SSS and PBCH DMRS evidence, and separate identification of receiver DC. Retain the complete probe output. Then pass MIB/SIB1 and access checks in Chapters 7–8. A strong DMRS correlation alone cannot satisfy those later gates. A “no SSB” result is inconclusive if the capture format, rate, filter, gain, case or searched raster is wrong.

**If it goes wrong.** `--fs must be a multiple of 3.84e6` → this probe's processing assumptions are not met → use a compatible capture/analyser; do not relabel a different rate. PSS appears but no complete SSB → capture timing/length or filtering may omit its other symbols → inspect a fresh complete capture. The feedthrough follows the transmitter while DC follows receiver tuning → that is the expected separation, not two unexplained cells. SSB looks healthy but SIB1 fails → return to its actual allocation and interference evidence.

> **With an AI agent.** Give it saved captures, sidecars with device selectors redacted in sharing copies, the entire probe source and the expected tuple. Permit offline conversion and analysis into new files only.
>
> ```text
> Read tools/ssb_probe.py fully. Explain capture, scan and analyse, sample
> scaling, supported bands/case/rates, PSS/SSS search, SNR estimator, PBCH
> DMRS score, feedthrough and receiver DC. Analyse these immutable files
> with their actual metadata. Do not run capture or any device utility.
> Show raw level statistics and full output; do not claim MIB/SIB1 decoding
> from reference correlation. Identify which later human-run gate is missing.
> ```
>
> You operate the receiver and decide whether the observation supports the radio plan. An agent must not start a transmitter, retune it or increase power to make a probe result look better.

## 5.11 Chapter gates, terms and hand-off

**Summary checklist of gates passed.**

- The authorised allocation, exact handset variant, SDR coverage and antenna/filter coverage intersect.
- An independent receive path has documented position, port, format, manual gain and headroom evidence.
- The helper's exact self-test passes; native CLI differences are checked against installed help.
- Repeated DL and UL observations preserve original timestamps, settings and error logs. Missing coverage remains unknown.
- Each candidate contains the full nominal channel plus both guards, with enough comparable observations and acceptable paired UL.
- The worksheet distinguishes channel centre, global ARFCN, GSCN, SSB, point A and both offset units. Applicable table entries and grid bounds are checked.
- SIB1's actual allocation is compared with interferers. Remaining standards/version questions are resolved before launch, rather than counted as passed gates.
- The survey chain passed its three test modes (section 5.6.3): self-tests, a cabled known tone at the right frequency and level, and only then the over-the-air survey.
- In a TDD band, suspicious carriers were checked in the time domain (section 5.7.2) and their period and on-fraction recorded.
- The cell tuple for your band came from `ch05-bands.py plan` (section 5.8.5) and was checked by hand; its centre is on the band's channel raster, or the deviation is a recorded, conscious choice.
- After the human's Chapter 6 launch, an independent receiver confirms the expected synchronisation signal without confusing receiver DC with transmitter feedthrough. MIB/SIB1/access remain separate later checks.

### 5.11.1 Terms introduced in this chapter

- FR1; FR2-1; FR2-2; millimetre wave (mmWave) — 410–7125 MHz; 24.25–52.6 GHz; 52.6–71 GHz; the informal name for FR2's centimetre-to-millimetre wavelengths.
- SDL; SUL; reverse duplex — downlink-only band; uplink-only band; FDD band whose uplink is above its downlink.
- NR-U; LBT; shared spectrum; CBRS; NTN — NR in unlicensed spectrum; listen-before-talk channel access; dynamically assigned spectrum; a three-tier shared-access scheme at 3.55–3.7 GHz; NR via satellites.
- Test mode; simulated; cabled (conducted); over the air — the three ways every RAN step in this book is run: without radio hardware, through coax and attenuators, and through antennas.
- Fixed attenuator; LO leakage — passive part reducing power by a stated amount; the transmitter's own oscillator appearing as a spike at its tuned centre.
- Duty cycle; TDD period; on-fraction; cross-link interference — fraction of time a transmitter is on; repeat length of a DL/guard/UL schedule; duty cycle within one period; one network's downlink landing in another's uplink receiver.
- RAN (Radio Access Network) — the processing and radio equipment connecting subscribers to the core.
- SDR (software-defined radio) — radio hardware supplying or accepting samples for software processing.
- RF (radio frequency) — the physical electromagnetic signal used for radio communication.
- OAI (OpenAirInterface) — the radio implementation built in Chapter 4.
- RX — reception in device commands and port labels.
- TX — transmission in device commands and port labels.
- 5G — fifth-generation mobile networking.
- NR (New Radio) — the radio technology used by 5G.
- LTE (Long-Term Evolution) — the earlier mobile radio technology commonly associated with fourth-generation networks.
- SA (Standalone) — NR operation connected directly to a 5G core.
- NSA (Non-Standalone) — NR operation anchored by an earlier-generation radio network.
- gNB — an NR base station.
- UE (User Equipment) — a subscriber device, including a phone or software modem.
- UE capability — the radio features a UE reports as supported.
- Band — a specified radio-frequency interval or paired set of intervals.
- Operating band — a band definition with duplex arrangement and associated radio requirements.
- Carrier — a radio waveform occupying a channel within a band.
- DL (downlink) — the direction from gNB to UE.
- UL (uplink) — the direction from UE to gNB.
- FDD (Frequency Division Duplex) — separation of DL and UL in frequency.
- TDD (Time Division Duplex) — separation of DL and UL in time on shared frequencies.
- Duplex spacing — separation between paired DL and UL reference frequencies.
- TDD pattern — the timed assignment of downlink, uplink and switching resources.
- Instantaneous bandwidth — the span observable at one receiver tuning.
- Spectrum — signal power described versus frequency.
- Frequency — the number of waveform cycles per second.
- Hz (hertz) — one cycle per second.
- kHz (kilohertz) — one thousand hertz.
- MHz (megahertz) — one million hertz.
- GHz (gigahertz) — one billion hertz.
- Wavelength — the distance a wave travels during one cycle.
- Antenna — a device coupling guided electrical energy and radiated electromagnetic fields.
- Polarisation — the orientation of a radio wave's electric field.
- Antenna gain — directionality relative to a specified reference antenna.
- Isotropic radiator — an ideal reference radiating equally in every direction.
- dBi — antenna gain in decibels relative to an isotropic radiator.
- Impedance — the electrical relationship between voltage and current at a port.
- Ohm — the unit of electrical resistance and impedance.
- Matching — reducing unwanted reflection at electrical discontinuities.
- Attenuator — a component deliberately reducing signal level.
- Filter — a component passing selected frequencies and suppressing others.
- Bandwidth — a frequency span, whose channel, filter or sample-stream meaning must be stated.
- Power — energy transferred per unit time.
- W (watt) — the unit of power.
- mW (milliwatt) — one thousandth of a watt.
- dBm — power expressed relative to 1 mW.
- dB (decibel) — a logarithmic ratio of powers or appropriately squared amplitudes.
- dBFS — digital level relative to a stated full-scale reference.
- dBc — power ratio relative to a stated carrier-power reference.
- Calibration — establishing a measured relationship to a reference.
- PSD (Power Spectral Density) — power per unit frequency.
- Noise floor — the measured background baseline used to judge signals.
- Interference — unwanted received energy impairing desired reception.
- SNR (Signal-to-Noise Ratio) — desired signal power divided by noise power in the same bandwidth.
- I/Q sample — a complex sample containing in-phase and quadrature components.
- Baseband — the frequency-translated representation processed around zero frequency.
- Sample rate — the number of sample pairs per second in these complex captures.
- Msps — one million samples per second; here, complex sample pairs.
- Nyquist condition — sufficient sampling and filtering to represent a signal without ambiguity.
- Aliasing — unwanted frequency folding caused by indistinguishable sampled signals.
- FFT (Fast Fourier Transform) — an efficient calculation separating samples into frequency bins.
- RBW (Resolution Bandwidth) — the effective frequency selectivity of a spectral measurement.
- Window — weighting applied to a finite sample block before transforming it.
- Hann window — the window used here to reduce finite-record spectral leakage.
- Spectral leakage — energy spreading across bins because a finite observation is not exactly periodic.
- Dwell — observation time at one tuning.
- Epoch — a separately counted survey observation.
- Occupancy — the fraction of observed epochs exceeding the chosen detection threshold.
- Percentile — a value below which a stated fraction of observations falls.
- Baseline — a reference observation before adding the lab transmitter.
- Survey record — the retained acquisition conditions and evidence needed to interpret a measurement.
- Gain stages — separately adjustable analogue or digital level-changing stages.
- Receive gain — amplification in the receiver chain.
- AGC (Automatic Gain Control) — automatic adjustment of gain.
- LNA (Low-Noise Amplifier) — an input amplifier intended to add little noise.
- VGA (Variable-Gain Amplifier) — an amplifier with adjustable gain.
- Mixer — a circuit translating signals between frequencies.
- ADC (Analogue-to-Digital Converter) — the converter quantising received analogue signals.
- DAC (Digital-to-Analogue Converter) — the converter generating analogue signals from digital samples.
- Clipping — saturation when a signal exceeds the converter or sample representation's range.
- Compression — loss of proportional amplitude response in the receive chain.
- Headroom — margin between present signal peaks and saturation.
- RMS (Root Mean Square) — a power-related average amplitude statistic.
- OFDM (Orthogonal Frequency Division Multiplexing) — a waveform combining orthogonally demodulated subcarriers.
- Subcarrier — an individual frequency component of that multicarrier waveform.
- LO (Local Oscillator) — the oscillator reference used for frequency translation.
- DC offset — a non-zero mean in the receiver's I/Q samples.
- LO leakage — unwanted oscillator energy reaching a radio output.
- Carrier feedthrough — the transmitter-centre tone caused by oscillator leakage.
- Raster — a defined set of allowed frequency-reference points.
- NR-ARFCN — the NR integer encoding an absolute radio-frequency reference.
- Channel raster — the band-specific allowed set of channel-reference frequencies.
- Synchronisation raster — the allowed SSB reference frequencies searched during discovery.
- GSCN (Global Synchronisation Channel Number) — an integer labelling a synchronisation-raster point.
- SS_REF — the SSB frequency reference encoded by `absoluteFrequencySSB`.
- FR1 (Frequency Range 1) — NR's lower-frequency operating-range class.
- FR2 (Frequency Range 2) — NR's higher-frequency operating-range class.
- SSB (Synchronisation Signal Block) — the initial block containing PSS, SSS and PBCH.
- SCS (Subcarrier Spacing) — frequency separation between adjacent waveform subcarriers.
- Numerology — the index selecting subcarrier spacing and associated timing.
- Symbol — one waveform interval carrying a set of subcarrier values.
- PSS (Primary Synchronisation Signal) — the initial synchronisation sequence selecting NID2.
- SSS (Secondary Synchronisation Signal) — the sequence resolving NID1 and hence PCI.
- PBCH (Physical Broadcast Channel) — the broadcast channel carrying MIB.
- MIB (Master Information Block) — initial broadcast information needed to find further cell control.
- PCI (Physical Cell Identity) — the physical identity calculated as 3 × NID1 + NID2.
- Point A — the frequency anchor for common resource-block numbering.
- RE (Resource Element) — one subcarrier during one OFDM symbol.
- RB (Resource Block) — twelve adjacent subcarriers.
- CRB (Common Resource Block) — a block numbered relative to point A at the specified numerology.
- PRB (Physical Resource Block) — a block numbered relative to its configured bandwidth part.
- BWP (Bandwidth Part) — a contiguous carrier portion with specified spacing and control settings.
- offsetToCarrier — the carrier-grid offset relative to the point-A grid.
- offsetToPointA — the prescribed reference-RB distance locating the SSB's lowest overlapping block.
- k_SSB — the residual SSB subcarrier offset in the prescribed reference units.
- CORESET (Control Resource Set) — a time/frequency region carrying downlink control.
- CORESET#0 — the initial control region derived from MIB and the applicable specification table.
- PDCCH (Physical Downlink Control Channel) — the channel carrying scheduling control.
- Search space — where and when a UE attempts control-channel decoding.
- DCI (Downlink Control Information) — control assigning radio resources, including SIB1's allocation.
- PDSCH (Physical Downlink Shared Channel) — the channel carrying downlink data and SIB1.
- SIB1 (System Information Block 1) — broadcast information needed to proceed with access.
- ACK (Acknowledgement) — positive decoding feedback in a context that uses such feedback.
- NACK (Negative Acknowledgement) — negative decoding feedback in that context.
- TBS (Transport Block Size) — the scheduled data-block capacity.
- MCS (Modulation and Coding Scheme) — the selected modulation and coding robustness.
- Emission mask — permitted power versus frequency offset from an emission.
- 3GPP (Third Generation Partnership Project) — the partnership developing the mobile specifications used here.
- TS (Technical Specification) — a specification document in that standards family.
- Backend — the device-specific implementation behind a common software interface.
- SoapySDR — a common SDR software interface with separate device modules.
- SoapyUHD — the Soapy module reaching USRP hardware through UHD.
- UHD (USRP Hardware Driver) — the native USRP host driver/tool family.
- USRP (Universal Software Radio Peripheral) — a family of SDR hardware.
- bladeRF — the radio family used for the lab's recorded n1 observations.
- LimeSDR — a radio family usable through LimeSuite and compatible Soapy modules.
- RTL-SDR — compatible tuner-based receiving hardware with model-dependent tuning limits.
- HackRF — a radio family with a native wide-range sweep utility.
- LimeSuite — the host support and utilities for supported LimeSDR devices.
- CLI (Command-Line Interface) — operation through typed commands.
- GUI (Graphical User Interface) — operation through windows and visual controls.
- GNU Radio — a signal-processing framework supplying some graphical radio applications.
- APT (Advanced Package Tool) — Debian-family package management.
- NumPy — Python's numerical-array and FFT library used by both analysers.
- CSV (Comma-Separated Values) — a text format containing rows of delimited fields.
- Raw capture — sample bytes requiring external format, frequency and rate metadata.
- cf32 — interleaved 32-bit floating-point I and Q components.
- cs16 — interleaved signed 16-bit I and Q components.
- SC16Q11 — the signed sample convention using divisor 2048 in this bladeRF path.
- USB (Universal Serial Bus) — the host/device link used by several SDRs.
- Overrun — sample loss when reception outruns the receiving software or link.
- UTC (Coordinated Universal Time) — the common time reference used for survey timestamps.
- SVG (Scalable Vector Graphics) — the text-based vector format used for diagrams and charts.
- XML (Extensible Markup Language) — the structured-text syntax underlying SVG.
- JSON (JavaScript Object Notation) — the structured-text format used for probe metadata.
- Sidecar — a companion metadata file describing another file.
- Guard in frequency — extra quiet spectrum retained around the nominal channel.
- Case A — the specified 15-kHz SSB timing-placement pattern supported by this probe.
- CP (Cyclic Prefix) — a repeated symbol-end segment placed before an OFDM symbol.
- Reference signal — a known transmitted sequence used for channel estimation or verification.
- DMRS (Demodulation Reference Signal) — the known sequence supporting channel estimation/demodulation.
- EPRE (Energy Per Resource Element) — the per-resource-element reference level estimated by the probe.
- ppm (parts per million) — fractional frequency error expressed in millionths.
- ms (millisecond) — one thousandth of a second.
- Half-frame — half of the 10 ms radio frame used in these observations.

### 5.11.2 Sources and verification limits

- Kit [frequency calculator](../ran/site/nr-arfcn.py), [site template](../ran/site/gnb-site.conf.tmpl), [site renderer](../ran/site/render-gnb-conf.sh) and [SSB probe](../tools/ssb_probe.py). Sections 5.9–5.10 include the measurement examples and show how to record your own.

- OAI source at tag 2026.w11 (commit `c1462838`): `common/utils/nr/nr_common.c` (`nr_bandtable`, `sync_raster`, `to_nrarfcn`, `get_ssb_subcarrier_offset`, `get_ssb_offset_to_pointA`, `get_ssref_from_gscn`), `openair2/LAYER2/NR_MAC_COMMON/nr_mac_common.c` (tables 13-x and `get_type0_PDCCH_CSS_config_parameters`) and `openair2/LAYER2/NR_MAC_gNB/gNB_scheduler_bch.c` (`update_rb_mcs_tbs`). The deployed UE bandwidth and frame-edge patches are in [Appendix A](appendix-a-patch-series.md).

- 3GPP TS 38.104 and TS 38.101-1/-2 for band and raster definitions, TS 38.211 for physical signals and grid mapping, TS 38.213 clause 13 for initial control and monitoring, and TS 38.331 for broadcast and configuration fields.

### 5.11.3 Where we go next

Chapter 6 takes the reviewed worksheet, selects the actual SDR backend, applies the cell fields and brings up the physical gNB under human control. Keep the baseline survey, original IQ/CSV, settings, private device metadata and analysis outputs together. When a later phone fails, they let you distinguish an occupied system-information allocation from an untested guess about the core.

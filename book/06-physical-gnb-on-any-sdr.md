# Chapter 6 — A physical gNB on any SDR

```bash
# on the RAN host
source ~/lab.env      # every terminal, every host, every chapter
```

**At the end of this chapter:** a physical **gNB (next-generation Node B)**, the 5G base station, will have joined the core, will be scheduling radio frames, and will have an independently observed **SSB (Synchronisation Signal Block)**, the signal/broadcast block used for initial cell discovery. **5G** means fifth-generation mobile networking. A **cell** is one configured radio coverage area. **SDR (software-defined radio)** means hardware that converts between radio signals and digital samples while software implements much of the modem. “Any SDR” means learning the interfaces and checks needed to substitute a suitable supported radio. It does not mean that every receiver can transmit a 5G waveform. The **core** is the network software providing access management and packet services.

**Time needed:** reserve a full day after Chapters 2–5 pass, with another session for sustained operation. This is a planning allowance, not a measured installation time. Driver compilation, missing images, power faults and obtaining spectrum permission can extend it.

**Hardware needed:** the **RAN (Radio Access Network)** host; one supported full-duplex SDR; suitable power supplies and data cables; band-matched antennas or a properly attenuated cabled arrangement; and preferably a second receive-capable SDR for the independent check. **Full duplex** means simultaneous transmission and reception on the required separate frequencies. Have suitable 50-ohm terminations and attenuators available before calibration. The core server and its network path must already work.

**Depends on:** Chapter 0's safety and agent rules; Chapter 1's address and identity plan; Chapter 2, especially sections 2.10–2.11 for the host and direct laboratory network; Chapter 3 section 3.5 for the core; Chapter 4's reviewed **OAI (OpenAirInterface)** radio-software build and simulator packet test; and Chapter 5's spectrum survey and authorised carrier choice.

Carry forward the complete worksheet from sections 5.3 and 5.8, the receiver headroom check from section 5.4, and the probe limitations in section 5.10. Section 5.8.6 gives the raster-compliant n1 tuple for planning. Use section 6.8 to check the resulting configuration against your authorised frequency plan before transmitting.

The commands below are instructions for the human commissioning the lab. The human must be present and agree before starting transmission, changing radio power/frequency, calibrating a transmit path or flashing a board. The band and power you transmit at must be authorised for your site by your national regulator; get that in writing first.

## 6.1 Decide where the radio processing lives

**What we are doing.** We are replacing the sample simulator with a physical device while keeping the rest of the tested software. **OAI (OpenAirInterface)** is the open-source radio implementation built in Chapter 4. A **functional split** locates the boundary between processing done in different components. In **split 8**, the host implements the radio access protocols and the physical waveform processing; the external radio transports time-domain samples and converts them to or from analogue radio signals. [Section 1.1.4](01-architecture-and-planning.md#114-where-the-cu-du-and-ru-run-in-this-build) shows which configuration block holds each of the CU, DU and RU in this build; this chapter replaces the RU's hardware part.

**I/Q (in-phase and quadrature)** samples describe two components of a complex signal. Their amplitude and phase together describe the waveform. A **sample rate** counts complex samples each second; **Msps** means millions of samples per second. The chapter's cell needs 15.36 Msps in each direction. An **ADC (analogue-to-digital converter)** turns a received analogue signal into numbers. A **DAC (digital-to-analogue converter)** turns transmit numbers into an analogue signal. Mixers move that signal between its sampled representation and the selected **RF (radio frequency)**. **Hz (hertz)** measures cycles per second; **kHz**, **MHz** and **GHz** mean thousands, millions and billions of cycles per second. Filters restrict the passed frequencies. **Gain** changes signal level. The radio also supplies sample timing, buffering and programmable logic in an **FPGA (field-programmable gate array)**. **Firmware** is software running on the device's controller. “Only converts samples” describes the protocol boundary; it does not mean the radio has no firmware or digital processing.

**Why.** In split 8, a host that misses a waveform deadline cannot ask the antenna to wait. The converter clock keeps running. A **CPU (Central Processing Unit)** executes the host's radio work. Moving every RAN protocol into software makes the lab flexible, but ties useful operation to host scheduling, transport bandwidth and radio clocks. **PHY (physical layer)** means the waveform-processing layer. **MAC (Medium Access Control)** schedules radio resources. **RLC (Radio Link Control)** segments and manages radio-link data units. **PDCP (Packet Data Convergence Protocol)** handles packet sequencing and configured security. **RRC (Radio Resource Control)** establishes and manages radio connections. These stay in the host in this chapter.

**O-RAN (Open Radio Access Network)** defines interoperable RAN interfaces and architectures. An **O-RU (O-RAN radio unit)** using **7.2x**, a split within the PHY, performs lower physical-layer functions in the radio. **Ethernet** is the network-link technology used for that connection. Its fronthaul transports frequency-domain information and associated control/timing. **USB (Universal Serial Bus)** is the host-to-peripheral connection used by many split-8 SDRs; its sample interface differs from 7.2x fronthaul. **Fronthaul** is the connection between the distributed processing and radio unit. **FFT (Fast Fourier Transform)** is the operation that converts sampled time-domain signals into frequency-domain components; its inverse performs the reverse conversion. Split placement determines which side performs those operations. A **DU (Distributed Unit)** holds distributed radio processing; a **CU (Central Unit)** holds higher radio protocols. Here their logical roles run within one **monolithic** gNB process, meaning a combined executable deployment.

**AMF (Access and Mobility Management Function)** is the core function managing access and mobility. **N2** connects gNB control signalling to the AMF; **NGAP (Next Generation Application Protocol)** carries its messages over **SCTP (Stream Control Transmission Protocol)** port 38412. A **port** is a numbered transport endpoint. **NG Setup** is the base-station/core setup exchange; it does not authenticate a subscriber. **N3** carries subscriber packets between gNB and **UPF (User Plane Function)**, the core packet forwarder, using **GTP-U (GPRS Tunnelling Protocol, User Plane)** over **UDP (User Datagram Protocol)** port 2152. GPRS expands to General Packet Radio Service. **IP (Internet Protocol)** supplies network addresses; **IPv4** is its four-octet form. **NG-U** denotes the user-plane side of the next-generation core interface.

![Figure 6-1: Split 8 and O-RAN 7.2x carry different information](images/diagrams/ch06-splits.svg)

*Figure 6-1: The split-8 cable carries timed samples. A 7.2x fronthaul needs a matching lower-PHY radio, timing and transport implementation. Both still need N2 and N3 towards the core.*

The local OAI tree has `radio/fhi_72/`, including `oran-init.c`, `oran-config.c` and `oaioran.c`. Its README names `oran_fh_if4p5_south_in()`, `xran_fh_rx_read_slot()` and the callback `oai_xran_fh_rx_callback()`. `radio/CMakeLists.txt` guards it with `OAI_FHI72`; `build_oai` selects it with `-t oran_fhlib_5g` or `-t oran_fhlib_5g_mplane`. Section 6.16 turns those source paths into a step-by-step procedure taken from OAI's own 7.2 tutorial; we have not commissioned a 7.2x O-RU ourselves. Buying an O-RU does not make `-w USRP` its driver.

### 6.1.1 Follow the device library, not the product label

An **API (Application Programming Interface)** is the set of calls through which software uses another component. A **driver** is software that controls a device. A **host library** exposes that device API to software on the computer. A **shared library** is loadable program code; a **symbolic link** is a filesystem name pointing to another file. In `$OAI_DIR/radio/COMMON/common_lib.h`, the hardware library's default name is:

```c
#define OAI_RF_LIBNAME        "oai_device"
```

In `radio/COMMON/common_lib.c`, `load_lib()` sets `shlib_fdesc[0].fname="device_init"`, reads the `device.name` parameter, calls `load_module_shlib(devname,shlib_fdesc,1,NULL)`, then invokes the resolved initialisation function. **Runtime loading** means loading that implementation when the process starts. For ordinary hardware, `liboai_device.so` resolves to the chosen family library. `--rfsim` takes the separate simulator branch. A simulator success therefore does not establish which hardware backend will load without that flag.

**CMake** configures a software build. The three relevant CMake files contain these real build operations:

```text
radio/BLADERF/CMakeLists.txt: add_library(oai_bladerfdevif MODULE bladerf_lib.c)
radio/USRP/CMakeLists.txt:    add_library(oai_usrpdevif MODULE usrp_lib.cpp)
radio/LMSSDR/CMakeLists.txt:  add_library(oai_lmssdrdevif MODULE lms_lib.cpp)
```

Each creates a `liboai_device.so` link to its own module after building. **USRP (Universal Software Radio Peripheral)** is the Ettus radio family; **UHD (USRP Hardware Driver)** is its host library. bladeRF uses **libbladeRF**, its host library. LimeSDR uses **LimeSuite**, its control and streaming library. Building several modules in one directory can leave the generic link pointing at whichever build last created it. Inspect it before every family change.

Other local paths are `IRIS` with **SoapySDR**, a common radio-driver abstraction; `AW2SORI`, a specialised radio transport; `ETHERNET`, a transport backend; and `rfsimulator`, `vrtsim`, `emulator` and `iqplayer`, which are simulation/replay paths. `build_oai -w` accepts `USRP`, `BLADERF`, `LMSSDR`, `IRIS`, `SIMU`, `AW2SORI`, `AERIAL` and `None`. AERIAL is a separate accelerator integration, not a universal radio adapter. There is no `-w LIME` or `-w B210` in this version. SoapySDR's presence under IRIS does not establish support for every SoapySDR device.

> **With an AI agent.** Give it Chapter 4's build evidence and read-only access to `radio/`, `cmake_targets/build_oai` and the CMake files. No radio or core access is needed.
>
> ```text
> Trace load_lib and device_init for my selected SDR family in the pinned
> OAI tree. Quote the source paths and surrounding lines, identify the
> library link, and distinguish source presence from demonstrated support.
> Do not run either modem, enumerate hardware, install software or change a
> driver. Return a source-backed compatibility assessment for human review.
> ```
>
> Check the library against section 6.3 yourself before accepting that assessment.

## 6.2 Choose a radio that can carry the complete cell

**What we are doing.** We are comparing frequency coverage, instantaneous bandwidth, converters, transport and timing. **Bandwidth** is the width of the frequencies carried together. A device's tuning range is not its instantaneous bandwidth. **Bits** describe converter resolution, not guaranteed usable signal quality. **TX** means transmit and **RX** receive. **dBm** expresses power relative to one milliwatt; **dB** expresses a ratio. A **GPSDO (Global Positioning System disciplined oscillator)** corrects an oscillator against satellite timing. A **10 MHz reference** supplies frequency stability; **PPS (pulse per second)** supplies an epoch/timing reference. They solve different problems.

**Why.** A radio that tunes to the carrier may still fail because it cannot transmit and receive together, cannot stream continuously, has the wrong RF front end, or has no working OAI backend. The lab's demonstrated boards were **bladeRF 1 x40**, not bladeRF 2.0 micro xA4/xA9. The local OAI bladeRF README is titled “BladeRF 2.0 Micro Documentation” and contains a micro example, but also includes x40 image instructions. Read the actual device model and image names. A documentation title cannot change an x40 FPGA image into a micro image.

**Before you start.** Bring Chapter 5's required downlink, uplink, bandwidth and clock plan. **FDD (Frequency Division Duplex)** uses separate transmit and receive frequency ranges simultaneously. The demonstrated cell is band **n1**, the NR paired band used here; **NR (New Radio)** is 5G's radio technology. Its downlink is 2164.85 MHz and uplink 1974.85 MHz. A **PRB (Physical Resource Block)** contains twelve subcarriers; **SCS (subcarrier spacing)** is their frequency separation. This cell uses 52 PRBs at 15 kHz. Other SDRs can implement this same cell without changing its identity or radio grid.

Table 6-1: Candidate SDRs. Hardware specifications marked † are provisional procurement information awaiting the exact model/revision datasheet; they are not measurements from our lab. “Source” describes this OAI tree, not a passed over-the-air test.

| Radio | Tuning range; instantaneous bandwidth † | ADC / DAC bits † | TX output † | Interface † | Clocking † | OAI status; practical trade-off |
|---|---|---|---|---|---|---|
| USRP B200 | 70 MHz–6 GHz; up to 56 MHz | 12 / 12 | Frequency-dependent; verify at carrier | USB 3 | Internal; external reference/PPS; GPSDO option depends on assembly | `USRP` b200 branch; one TX/RX chain; straightforward small cell, USB/power still matter |
| USRP B210 | 70 MHz–6 GHz; up to 56 MHz | 12 / 12 | Frequency-dependent; verify at carrier | USB 3 | Internal; reference/PPS; optional GPSDO | Same b200 branch; two TX/RX channels; more channels do not remove USB limits |
| USRP B205mini / B205mini-i | 70 MHz–6 GHz; up to 56 MHz | 12 / 12 | Verify variant and frequency curve | USB 3 | Verify exposed reference/PPS connections; no assumption of B210 GPSDO compatibility | UHD family path; exact mini revision untested here; compact but connector/power constraints |
| USRP X310 | Set by installed daughterboard; up to 160 MHz with a suitable wideband daughterboard | 14 / 16 | Set by daughterboard and frequency | 10 GbE; other options exist | Reference/PPS; optional GPSDO | Explicit x300 branch and X310 RX correction table; strong expansion, higher cost and network work |
| USRP N310 | Approximately 10 MHz–6 GHz; up to 100 MHz | 16 / 14 | Frequency-dependent; verify curve | 10 GbE streaming; management network separate | Reference/PPS and integrated timing options; verify GPSDO provision | Explicit n3xx branch and N310 RX correction table; four channels, needs matching device software/images |
| bladeRF 2.0 micro xA4 | 47 MHz–6 GHz; up to 56 MHz | 12 / 12 | Verify at selected band; no single safe universal value | USB 3 | Internal; verify external-reference/timing capabilities | `BLADERF` source/README example; not the kit's x40 provisioner; smaller FPGA than xA9 |
| bladeRF 2.0 micro xA9 | Same RF range/bandwidth class as xA4 | 12 / 12 | Verify at selected band | USB 3 | As above; FPGA size does not add a GPSDO | Same host backend; larger FPGA, not automatically higher RF output or OAI throughput |
| LimeSDR USB | Approximately 100 kHz–3.8 GHz; up to 61.44 MHz | 12 / 12 | Verify board revision and frequency curve | USB 3 | Internal; verify external-reference connector/options | Legacy `LMSSDR` source has an interface mismatch, section 6.3; first-device selection and register-file dependency; economical hardware, source migration required |
| LimeSDR Mini | Approximately 10 MHz–3.5 GHz; about 30.72 MHz | 12 / 12 | Verify Mini revision and frequency curve | USB 3 | Revision-dependent reference connections; verify | Same legacy build blocker; Mini-specific operation unconfirmed; one chain, smaller bandwidth |
| bladeRF 1 x40 | Approximately 300 MHz–3.8 GHz; about 28 MHz | 12 / 12 | Lab driver maximum gain was 73; this is not dBm | USB 3 | Internal; verify reference arrangements for synchronised work | Demonstrated kit path at 15.36 Msps; known calibration, heat and supply history |
| USRP X4xx / IRIS / other full-duplex SDR | Model-dependent | Model-dependent | Must establish from its RF front end | Model-dependent | Model-dependent | X4xx branch and IRIS source exist; require model-specific build, timing and radio gates |
| HackRF / receive-only dongles | Coverage may suit some receive surveys | Model-dependent | HackRF is half-duplex; receive-only devices have no TX | Usually USB | Model-dependent | No native HackRF backend here; unsuitable as this full-duplex n1 gNB; survey usefulness is a separate question |

> **Not verified in our lab:** Confirm tuning range, bandwidth, converter bit depth, output power and timing connections against the exact revision’s datasheet. Check the N310 converter widths and the timing connections on your B205mini or B205mini-i.

**10 GbE (10 Gigabit Ethernet)** is an Ethernet link class, not a guarantee that a particular transceiver, cable, network card and image negotiate it. A **daughterboard** is an interchangeable RF module fitted to a motherboard. X310 frequency coverage and output cannot be specified independently of that module. A **half-duplex** radio alternates TX and RX; that conflicts with this simultaneous paired-frequency cell.

**Steps.**

1. Write down the exact model, revision, channel count and selected RF ports from the board label and vendor documentation. Match both n1 frequencies, not just the downlink. For X310 record the daughterboard. For a micro record xA4 or xA9; for a Mini record its generation.
2. Check sustained sample transport. One chain carrying a signed 16-bit I value and signed 16-bit Q value at `$SAMPLE_RATE` needs `15360000 × 4 = 61440000` bytes/s of sample payload in each direction. This is arithmetic for that host representation, not a measured USB utilisation or a universal wire format. Metadata and transport overhead add to it. More channels multiply the requirement.
3. Require a driver path from section 6.1 and a model-specific image. Treat a model absent from the lab evidence as a commissioning project. Keep the core and waveform fixed while validating its radio backend.

**Check.** The choice gate is a completed model/port/image/clock worksheet and the library gate in section 6.3. Do not buy on bandwidth alone or report an untested board as “supported and working”.

**If it goes wrong.** A suitable survey receiver can still be unsuitable for a gNB. A product advertised with two antennas may have only one switchable TX/RX path. Confirm simultaneous operation at the required offset. The kit's automatic provisioner explicitly rejects non-bladeRF-1 boards and has a pinned image only for x40. Do not bypass that rejection for a micro.

> **With an AI agent.** Supply the worksheet, locally available datasheets and this table; allow read-only comparison.
>
> ```text
> Check this exact SDR model against n1 FDD, 52 PRB and 15.36 Msps in each
> direction. Identify missing output-power, clock and driver evidence. Do
> not browse, purchase, probe hardware or convert provisional specifications
> into facts. Return uncertainties and the tests needed to resolve them.
> ```
>
> The human checks the actual board markings and authorised RF limits.

## 6.3 Install the host driver and select the OAI build

**What we are doing.** Install the radio's host library, then build its OAI device module. **Firmware** runs on a device's embedded controller. An **FPGA (field-programmable gate array)** is configurable digital logic; its image configures that logic. Installing the host library alone changes neither. A **package** is an operating-system software bundle; **CMake** configures compilation and **Ninja** executes the build. **CLI (command-line interface)** means operating a program through terminal arguments.

**Why.** Chapter 4 already installed libbladeRF for the native bladeRF route. Check that result before repeating installation. The kit pins libbladeRF `2.6.0-git-fcf94233`; its source comment identifies the distribution's `2.5.0` as older than the firmware 2.6.0/FPGA 0.16.0 combination. This is a compatibility requirement for that kit combination, not a claim that version 2.5.0 cannot operate any bladeRF.

**Before you start.** Stop the simulator pair using Chapter 4's owned-process procedure. Radios can remain disconnected for software installation. Keep the reviewed OAI source at `$OAI_TAG`, commit `$OAI_COMMIT`, with Chapter 4's patches. Offline installation needs the prepared packages, source dependencies and images, or Chapter 4’s bladeRF portable bundle.

**Steps.**

1. On the bladeRF path, inspect the installed version and dependency resolution:

   ```bash
   # on the RAN host; software queries only
   bladeRF-cli --version
   pkg-config --modversion libbladeRF
   ldd "$OAI_BUILD/liboai_bladerfdevif.so"
   ```

   You should see:

   ```text
   CLI and pkg-config versions containing 2.6.0-git-fcf94233.
   libbladeRF.so.2 resolves to the intended installed library; no dependency says not found.
   ```

   These are required fields, not a fabricated full transcript. The native source installation normally resolves `/usr/local/lib/libbladeRF.so.2`. The portable bundle resolves within its own supplied library layout. `--version` asks for the CLI software version; it does not select or open a board. `-e version`, used later, does open one.

   Only if the Chapter 4 prerequisite is absent, use an unused source directory:

   ```bash
   # on the RAN host; installation, radios disconnected
   test ! -e "$HOME/ch06-libbladerf-source" &&
     sudo bash "$KIT/ran/bladerf/build-libbladerf.sh" "$HOME/ch06-libbladerf-source"
   ```

   You should see:

   ```text
   Package and build progress, ending with a CLI version containing 2.6.0-git-fcf94233.
   All installation commands exit successfully.
   ```

   These are acceptance criteria. The script installs `git cmake build-essential pkg-config libusb-1.0-0-dev libedit-dev libncurses-dev libcurl4-openssl-dev`. USB development headers compile the USB backend; terminal libraries support the CLI. Its real pin and configure lines are:

   ```bash
   # on the RAN host; source excerpts for review
   COMMIT=fcf9423325ae49f5fdd2e5b52ab68bfc2576ad47; W=${1:-/opt/netlabs5g/src}
   git fetch -q --depth 1 origin "$COMMIT" && git checkout -q -f FETCH_HEAD && git submodule update --init --recursive --depth 1 -q
   cmake -S host -B host/build -DCMAKE_BUILD_TYPE=Release -DINSTALL_UDEV_RULES=ON -DTREAT_WARNINGS_AS_ERRORS=OFF
   cmake --build host/build -j"$(nproc)" && cmake --install host/build && ldconfig
   ```

   `--depth 1` fetches shallow history. `checkout -f` discards changes in that installer directory, which is why it must be new. The submodule command obtains nested source dependencies. Release mode enables the intended optimised build. **udev** supplies Linux device permissions; installing its rules does not flash hardware. The warning option prevents compiler warnings alone becoming fatal. `ldconfig` refreshes the shared-library lookup cache. The installer's `nproc` parallelism is separate from the OAI job limit. Its final `/usr/local/bin/bladeRF-cli --version` establishes which CLI it installed.

2. For USRP, install UHD and its images:

   ```bash
   # on the RAN host; software installation only
   sudo apt-get install -y libuhd-dev uhd-host
   sudo uhd_images_downloader
   uhd_config_info --version
   ```

   You should see:

   ```text
   Package installation and image download complete successfully.
   uhd_config_info reports the installed UHD version.
   ```

   These are acceptance criteria; the version depends on your prepared packages. The local OAI `cmake_targets/tools/build_helper` really uses `libuhd-dev`, `uhd-host` and `uhd_images_downloader`; it also has release-specific runtime package choices. The package route above avoids copying a runtime-library package name from a different distribution. Do not mix `/usr/local` UHD from one version with distribution headers or images from another. Downloading images places files on the host; updating a network radio's persistent image is a later, model-specific operation.

3. For LimeSDR, prepare the classic LimeSuite API used by this OAI source:

   ```bash
   # on the RAN host; software installation only
   sudo apt-get install -y limesuite liblimesuite-dev
   LimeUtil --help
   pkg-config --modversion LimeSuite
   ```

   You should see:

   ```text
   Successful package installation, LimeUtil help, and an installed LimeSuite library version.
   ```

   This is a software-installation criterion only. `radio/LMSSDR/CMakeLists.txt` contains `find_package(LimeSuite REQUIRED)`, and `lms_lib.cpp` includes `lime/LimeSuite.h`. A different API with a similar name is not necessarily a drop-in replacement.

   There is a confirmed source-level obstacle before hardware commissioning. In `radio/LMSSDR/lms_lib.cpp`, `device_init()`, line 402 of the deployed source assigns `device->Mod_id = 1;`. The current `struct openair0_device` in `radio/COMMON/common_lib.h` has no `Mod_id` member. The module therefore cannot compile unchanged against that interface. **C++** is the compiled programming language used for this driver; a **structure member** is a named field in its data type. Installing another gateware image cannot repair this type mismatch. The `-w LMSSDR` branch below documents the real selector and provides a build gate; an unchanged checkout is expected to fail that gate. Stop there for LimeSDR until a reviewed port of the backend exists. This chapter supplies no untested one-line deletion disguised as a complete port.

   > **Not verified in our lab:** Check your distribution’s LimeSuite package names and `pkg-config` module name before installing the legacy library.

4. Configure exactly one hardware family in the reviewed build. Run the case matching `$SDR_TYPE`:

   ```bash
   # on the RAN host; compilation only
   cd "$OAI_DIR/cmake_targets"
   case "$SDR_TYPE" in
     bladerf)
       ./build_oai --gNB --nrUE -w BLADERF --ninja \
         --build-tool-opt "-j$BUILD_JOBS" \
         --cmake-opt '-DE2_AGENT=OFF -DOAI_USRP=OFF -DOAI_LMSSDR=OFF' ;;
     usrp)
       ./build_oai --gNB --nrUE -w USRP --ninja \
         --build-tool-opt "-j$BUILD_JOBS" \
         --cmake-opt '-DE2_AGENT=OFF -DOAI_BLADERF=OFF -DOAI_LMSSDR=OFF' ;;
     lime)
       ./build_oai --gNB --nrUE -w LMSSDR --ninja \
         --build-tool-opt "-j$BUILD_JOBS" \
         --cmake-opt '-DE2_AGENT=OFF -DOAI_BLADERF=OFF -DOAI_USRP=OFF' ;;
     *) printf 'STOP: unknown SDR_TYPE\n'; exit 1 ;;
   esac
   ```

   You should see, for an acceptable build:

   ```text
   CMake configuration and Ninja compile/link complete with exit status zero; no failed target.
   ```

   This is a build criterion, not measured radio operation. The legacy Lime source mismatch above fails it and blocks subsequent Lime launch steps. `--gNB` builds the base station; `--nrUE` builds the software **UE (User Equipment)**, the phone/modem endpoint used in Chapter 7. `-w` selects the backend; `--ninja` selects Ninja; `--build-tool-opt` limits the initial compile as well as later rebuilds. **E2** is the RAN-to-controller interface. `E2_AGENT=OFF` retains Chapter 4's baseline without the controller introduced in Chapter 10. Explicitly disabling the other two family switches prevents stale cache selections. Inspect other hardware switches too if the directory was used for IRIS or specialised transports.

   These wrapper commands use `cmake_targets/ran_build/build`. If `$OAI_BUILD` still names a portable extraction or a different build directory, change its existing assignment in `~/lab.env` to `$OAI_DIR/cmake_targets/ran_build/build` and reload it before checking the result. Otherwise you could compile a new module while inspecting and launching an older executable elsewhere.

   The exact `build_oai` case appends `-DOAI_$2=ON` and target `oai_${2,,}devif` for USRP/BLADERF/LMSSDR/IRIS. The `,,` converts the name to lower case. The kit's `ran/oai/build.sh` hard-codes `-w BLADERF`; its existing-`build.ninja` shortcut does not reselect hardware. Use the explicit command above for a family change. General dependency installation with `./build_oai -I` was handled in Chapter 4; `-I -w USRP` can additionally remove/reinstall UHD packages and invoke its helper's source route, so do not run it casually on a working host.

**Check.** Require a successful compile, the correct link, and complete dependency resolution:

```bash
# on the RAN host
readlink "$OAI_BUILD/liboai_device.so"
ldd "$OAI_BUILD/liboai_device.so"
rg '^(OAI_BLADERF|OAI_USRP|OAI_LMSSDR|E2_AGENT):' "$OAI_BUILD/CMakeCache.txt"
test -x "$OAI_BUILD/nr-softmodem" && printf 'PASS: gNB executable exists\n'
```

You should see exactly the selected family module as the link target, its cache switch `ON`, the other two `OFF`, `E2_AGENT:BOOL=OFF`, no `not found`, and:

```text
PASS: gNB executable exists
```

**If it goes wrong.** An unexpected backend means inspect the cache and link before any radio run. The generic link is created by a module's post-build command; an already up-to-date target need not rerun that command. After a successful selected-family build, explicitly reselect the link while no modem is running:

```bash
# on the RAN host; select only an existing, successfully built family module
case "$SDR_TYPE" in
  bladerf) test -f "$OAI_BUILD/liboai_bladerfdevif.so" &&
    ln -sfn liboai_bladerfdevif.so "$OAI_BUILD/liboai_device.so" ;;
  usrp) test -f "$OAI_BUILD/liboai_usrpdevif.so" &&
    ln -sfn liboai_usrpdevif.so "$OAI_BUILD/liboai_device.so" ;;
  lime) test -f "$OAI_BUILD/liboai_lmssdrdevif.so" &&
    ln -sfn liboai_lmssdrdevif.so "$OAI_BUILD/liboai_device.so" ;;
  *) exit 1 ;;
esac
readlink "$OAI_BUILD/liboai_device.so"
```

You should see:

```text
The selected module filename: liboai_bladerfdevif.so, liboai_usrpdevif.so or liboai_lmssdrdevif.so.
```

That line is a choice of required values, not a three-module transcript. Repeat the full dependency/cache gate afterwards. A killed compiler may be the recorded memory exhaustion: retain `$BUILD_JOBS=8` on the documented 16 **GB (gigabyte)** host, and reduce it if necessary. A GB is a billion bytes of storage capacity. Missing LimeSuite headers require the matching development library; the confirmed `Mod_id` mismatch requires source work. An unresolved shared library must be fixed before launch. Do not apply a “latest” upstream patch to hide a mismatch with Chapter 4's source pin.

> **With an AI agent.** Permit source inspection and compilation in its assigned worktree; system installation remains a human-reviewed operation.
>
> ```text
> Check the selected radio module against SDR_TYPE and the pinned tree.
> Show the first-build job limit, CMake family switches, library link and
> dependency resolution. Build only after the human has reviewed the diff.
> Do not run a modem, access USB, flash firmware or restart the core.
> ```
>
> A sandbox without dependencies returns the failing command and actual error; it cannot substitute a claimed pass.

## 6.4 Identify the board, then provision matching images

**What we are doing.** Bind a physical board to `$SDR_SERIAL`, then make its firmware and programmable logic match the host driver. A **serial number** identifies one board. A **USB (Universal Serial Bus)** bus/device address can change after replugging; a serial is the stable selection key. **SPI flash (Serial Peripheral Interface flash memory)** stores the FPGA image for **autoload**, loading it automatically at power-up.

**Why.** We once misidentified which board was the gNB. Selecting “the first radio” then risks flashing the probe or opening the transmitter. The kit's provisioner also maintains a board registry, `ran/bladerf/boards.json`; the public registry starts empty. Store your own serial privately in `~/lab.env`. Do not copy the kit's `ran/scripts/bladerf-ids.sh`: it contains the original lab's assignments.

**Before you start.** No gNB, software UE, probe or automatic radio service may own either board. Check processes before using a vendor utility. **systemd** is Linux's service manager; an active boot service may own a radio without a terminal window.

**Steps.**

1. With the cell stopped, inspect process/service ownership:

   ```bash
   # on the RAN host
   pgrep -ax nr-softmodem
   pgrep -ax nr-uesoftmodem
   systemctl is-active netlabs5g-gnb
   ```

   You should see:

   ```text
   No modem-process rows; the gNB service is inactive, failed or absent.
   ```

   This is the required state, not a captured service response. These commands can return non-zero for absence; that is expected here. If a service is active, arrange a human-approved stop before continuing. Do not run `bladeRF-cli` against a live gNB, even to read a version: in our lab opening its board reset USB and killed the cell.

2. Connect only the intended gNB board for first identification. Use its family utility:

   ```bash
   # on the RAN host; radio idle, human present
   case "$SDR_TYPE" in
     bladerf)
       bladeRF-cli -p
       export SDR_SERIAL=$(bladeRF-cli -p | awk '/Serial:/ {print $2; exit}') ;;
     usrp)
       uhd_find_devices
       read -r -p 'Serial of the intended USRP from that output: ' SDR_SERIAL
       export SDR_SERIAL ;;
     lime)
       LimeUtil --find
       read -r -p 'Serial of the intended LimeSDR from that output: ' SDR_SERIAL
       export SDR_SERIAL ;;
     *) exit 1 ;;
   esac
   test -n "$SDR_SERIAL" && printf 'PASS: board serial selected privately\n'
   ```

   You should see a discovered device with model and serial fields, followed by:

   ```text
   PASS: board serial selected privately
   ```

   Serial strings are intentionally not reproduced. The bladeRF CLI prints `Serial:` followed immediately by the value, so `$2` is correct; do not use `$3`. Automatic first-board selection is acceptable only because you connected one board for this step. Enter the selected value into the existing `export SDR_SERIAL=` line of `~/lab.env` using your editor. Discover the second board separately and put its serial in `UE_SDR_SERIAL`. Reload the file and compare privately. The two values must differ.

   **GitHub edition.** The firmware and FPGA images are not stored in the repository. Fetch and verify them from Nuand once on the RAN host: `bash "$KIT/ran/bladerf/images/fetch-images.sh"`.

3. For a **bladeRF 1 x40 only**, review `ran/bladerf/setup-bladerf.sh`. Its older manual path does not check image hashes itself. Run the provisioner's file-only hash check first:

   ```bash
   # on the RAN host; image files only, no board opened
   python3 - "$KIT/ran/bladerf/provision.py" <<'PY'
   import runpy, sys
   runpy.run_path(sys.argv[1])["check_images"](40)
   print('PASS: x40 firmware and FPGA image hashes match the kit pins')
   PY
   ```

   You should see:

   ```text
   PASS: x40 firmware and FPGA image hashes match the kit pins
   ```

   `runpy.run_path()` loads function definitions without entering the script's `__main__` branch. `check_images(40)` reads the x40 firmware/FPGA files and compares their SHA-256 digests with `PINNED`; it calls no radio utility. **SHA-256** is a cryptographic file checksum. A missing or mismatched image is a stop. After this gate and a final serial/model check, the human runs:

   ```bash
   # on the RAN host; human-controlled firmware operation, cell stopped
   bash "$KIT/ran/bladerf/setup-bladerf.sh" "$SDR_SERIAL"
   ```

   You should see:

   ```text
   Existing versions → confirmation prompt → firmware programming → human replug prompt → FPGA programming → final versions.
   ```

   This describes the sequence encoded in the script, not an invented transcript. Do not approve the prompt until the selected serial matches the board on the bench. The script is retained for reference and marked superseded by `provision.py`; it remains useful for understanding each operation.

   Its setup line sets `HERE` to its own directory, takes `S` from argument 1 and forms `D="*:serial=$S"`. `set -euo pipefail` stops on unhandled errors, unset variables and pipeline failure. The initial `bladeRF-cli -d "$D" -e version` proves that exact selector opens. The `read` accepts only lower-case `y`; every other answer exits before flashing. These are the key programming lines:

   ```bash
   # on the RAN host; script excerpts, not a second flashing sequence
   bladeRF-cli -d "$D" -f "$HERE/images/bladeRF_fw_v2.6.0.img"
   echo "power-cycle / replug the board, then press enter"; read -r
   bladeRF-cli -d "$D" -L "$HERE/images/hostedx40-v0.16.0.rbf"
   bladeRF-cli -d "$D" -e version
   ```

   `-f` programs controller firmware. Replugging boots that firmware. Upper-case `-L` writes the matching FPGA autoload image into flash; it is different from a temporary load. The final version query must show firmware 2.6.0 and FPGA 0.16.0. Upgrade the pair together. Fault R1 was the mixed combination firmware 2.6.0 with FPGA 0.11.0; installing only the firmware left the board unusable for this path.

   The remaining lines create `/etc/Nuand/bladeRF`, then copy only tables named for `S`. If none exist, the script prints calibration instructions; printing those instructions does not create tables. The stored table ranges may belong to an older carrier. A successful version gate is therefore separate from the calibration gate in section 6.5.

4. Understand the automatic alternative before using site enrolment later. In `ran/bladerf/provision.py`, `FW_WANT, FPGA_WANT = "2.6.0", "0.16.0"`; `FPGA_IMAGE = {40: "hostedx40-v0.16.0.rbf"}`. `check_images()` checks the pinned hashes. `provision()` rejects a board whose model is not `bladerf1`, checks images, flashes firmware first, calls `reset()` and `wait_back()`, then programs FPGA autoload, resets again and checks both versions. `reset()` calls `bladerf_device_reset()` through libbladeRF. `wait_back()` can attempt a USB-port reset after a failed re-enumeration. It then installs or measures tables and `record()` updates the registry.

   These are real state-changing operations. `status` itself calls `info()`, which opens the device; it is not a safe live-cell query. Its busy detection and skip logic reduce risk but do not remove the human ownership check. In particular, `usb_port_reset()` also considers a bladeRF whose serial cannot be read; do not assume an unidentifiable second board is protected by serial filtering. Disconnect unrelated idle boards before provisioning. `docs/09-multi-site.md` describes `prepare` as plug-and-play because it invokes this flow, not because an arbitrary connected micro or LimeSDR can be flashed with x40 images.

   There are two further limits in the current code. `provision()` can return zero while DC tables remain pending; `bladerf_provision()` in `bootstrap.sh` can then print a readiness summary stronger than that result supports. Also, `calibrate()` checks that two table files were produced but does not reject every non-zero CLI exit. Require the independent version, table-range and sustained-run gates in this chapter. A wrapper's green message cannot replace them.

5. For UHD, keep the host images and device image compatible with the installed UHD. With the board idle:

   ```bash
   # on the RAN host; human present, board idle
   uhd_usrp_probe --args="serial=$SDR_SERIAL"
   ```

   You should see:

   ```text
   The intended motherboard and RF front end, available clock/time choices, and successful initialisation without an image compatibility error.
   ```

   These are the fields to inspect. B2xx devices normally load their runtime images from the host when opened. X310 persistent FPGA images and N310's embedded software/image compatibility require the model's supplied update procedure. Do not use a B210 loading command as an N310 system upgrade. Retain the exact image type and old/new versions in your private commissioning record.


6. For LimeSDR, inventory the board and gateware with the installed utility's help and model documentation. **Gateware** is another name for FPGA configuration. The commonly used updater is `LimeUtil --update`; first confirm that spelling in `LimeUtil --help`, obtain the exact model's images, stop all users and have the human run the reviewed update. Require a subsequent idle-device discovery and version query without an image mismatch. Do not flash Mini gateware onto LimeSDR USB or assume Mini generations share images.


**Check.** For the demonstrated x40 path:

```bash
# on the RAN host; only while the board is idle
bladeRF-cli -d "*:serial=$SDR_SERIAL" -e version -e info
```

You should see these required fields, with optional firmware build suffixes:

```text
Firmware version: 2.6.0
FPGA version: 0.16.0
USB speed: SuperSpeed
```

These are field/value criteria, not a complete CLI transcript. After a human power-cycle, repeat the version check: the FPGA must still load without a temporary image command. That proves autoload. Other families pass their own image compatibility probe; do not require bladeRF versions on UHD or LimeSDR.

**If it goes wrong.** Wrong image/model → stop and obtain the matching image. Version query times out after a flash → inspect enumeration, power and FPGA autoload before repeating writes. No table files → perform section 6.5. A board that configures but never answers its embedded logic may have a clock-supply fault, not corrupted host software; see the hardware story there.

> **With an AI agent.** Give it script source and sanitised idle-device output; allow read-only analysis. Firmware operations remain at the bench with the human.
>
> ```text
> Compare this board model and version output with setup-bladerf.sh and
> provision.py. Explain every planned write and reset, identify image hashes
> and the post-power-cycle gate. Do not open any board, run status, flash,
> reset USB, calibrate or start a modem. Return a plan for human execution.
> ```
>
> The human verifies the selected board and final versions. Never paste registry serials into a shared prompt.

## 6.5 Prove USB power, topology and calibration

**What we are doing.** We are checking the sample transport and correcting board-specific analogue offsets. A **root hub** is the host-controller-facing root of a USB device tree. A **powered hub** supplies device power from its own suitable supply. **DC (direct current) offset** is a constant signal component that can appear as an unwanted tone. A **calibration table** stores measured corrections over frequency for one physical board.

**Why.** USB reliability was a real limit in our lab. Two boards had to sit on different root hubs. A laptop-attached board needed a powered hub or suitable external supply for reliable operation. Repeated disconnects appeared after roughly eight minutes at high TX gain on a weak supply. A single 22-minute run at lower gain did not establish a safe continuous-duty rating. Heat-related failures also appeared after hours. Record sustained behaviour instead of treating one launch as proof of adequate power.

> **Not verified in our lab:** On your own board, compare supply stability and USB disconnects under sustained load with and without the powered hub, within the board’s supply limits.

**Before you start.** The board/version gate passed, all modems are stopped, and calibration emissions are contained. A **50-ohm termination** presents the expected load instead of an antenna. TX calibration drives the transmit chain. Use a rated termination or approved cabled setup, not a live antenna merely because the command is called calibration.

**Steps.**

1. Inspect topology without opening a radio:

   ```bash
   # on the RAN host
   lsusb -t
   ```

   You should see:

   ```text
   Each streaming USB board under a SuperSpeed path, normally labelled 5000M; no board on a 480M path.
   ```

   These are fields to inspect, not invented bus numbers. **SuperSpeed** is the USB 3 operating mode; `480M` indicates a USB 2 path and fails this gate. Trace the parent branches all the way to the root hubs. Different sockets on the same external hub do not establish independent upstream bandwidth. Separate bus trees are useful evidence; verify the host-controller arrangement as well where bandwidth is shared.

   Label each board with its model and role. Our gNB example uses a bladeRF 1 x40. Label the second board for the UE or independent receiver and connect each board by a USB 3 cable to a separate host path. Where a board needs a powered hub, connect the hub's own supply and keep the second board off that hub's upstream path. Trace the labelled TX and RX paths with the modems stopped, and verify the rated loads or approved attenuation at the RF ports before calibration.

   OAI's `radio/BLADERF/bladerf_lib.c`, `device_init()`, explicitly checks:

   ```c
   if (bladerf_device_speed(brf.dev) != BLADERF_DEVICE_SPEED_SUPER) {
     LOG_E(HW, "Device does not operate at max speed, change the USB port\n");
     return -1;
   }
   ```

   Use a real USB 3 data cable, a suitable port and a powered hub where needed. A charge-capable cable is not evidence of the required data path. Do not repeatedly reset USB while trying to operate a second radio on the same controller.

2. For bladeRF 1, measure tables in a new private directory. This example covers both n1 directions over 1900–2200 MHz so the board can later serve either role:

   ```bash
   # on the RAN host; board idle, TX terminated, human present
   umask 077
   mkdir "$HOME/ch06-calibration" || exit 1
   cd "$HOME/ch06-calibration" || exit 1
   bladeRF-cli -d "*:serial=$SDR_SERIAL" \
     -e 'cal lms' \
     -e 'cal table dc rx 1900M 2200M 1M' \
     -e 'cal table dc tx 1900M 2200M 1M' &&
   test -s "${SDR_SERIAL}_dc_rx.tbl" &&
     test -s "${SDR_SERIAL}_dc_tx.tbl" &&
     printf 'PASS: both board-specific DC tables exist\n'
   ```

   You should see calibration progress without an error, then:

   ```text
   PASS: both board-specific DC tables exist
   ```

   `cal lms` calibrates the analogue transceiver. The two `cal table dc` commands sweep RX and TX in one-megahertz steps; `M` denotes megahertz. Keep the per-direction files tied to the serial. Require a successful CLI exit as well as both non-empty files. The kit's `calibrate()` uses those same commands in a temporary directory and checks that two files were produced. Do not reuse old table files to make a failed sweep look successful.

3. Install only this board's files:

   ```bash
   # on the RAN host
   sudo install -d /etc/Nuand/bladeRF
   sudo install -m 644 "$HOME/ch06-calibration/${SDR_SERIAL}_dc_rx.tbl" \
     "$HOME/ch06-calibration/${SDR_SERIAL}_dc_tx.tbl" /etc/Nuand/bladeRF/
   test -s "/etc/Nuand/bladeRF/${SDR_SERIAL}_dc_rx.tbl" &&
     test -s "/etc/Nuand/bladeRF/${SDR_SERIAL}_dc_tx.tbl" &&
     printf 'PASS: calibration tables installed for this board\n'
   ```

   You should see:

   ```text
   PASS: calibration tables installed for this board
   ```

   Repeat separately for the second board using `UE_SDR_SERIAL` and another new calibration directory. A TX table covering an old lower carrier is not evidence of correction at the new upper carrier. Regenerate or extend the range after a move outside its measured frequencies. The older `setup-bladerf.sh` suggestion has narrower, asymmetric ranges; the provisioner's wider range is explicit in `DC_RANGES`.

4. For UHD, inspect the installed calibration utilities before using them. Common names are `uhd_cal_rx_iq_balance`, `uhd_cal_tx_iq_balance` and `uhd_cal_tx_dc_offset`; their model coverage differs. An **IQ imbalance** is an amplitude/phase mismatch between the two components. Use each utility's `--help`, a serial-specific selector and the vendor's terminated/loopback arrangement. Some devices use automatic internal calibration instead. Do not run a TX sweep in an open room or copy bladeRF tables into a UHD directory.


5. For LimeSDR, inspect the actual OAI startup path. `trx_lms_start()` in `radio/LMSSDR/lms_lib.cpp` calls `LMS_LoadConfig()`, sets the sample rate and local oscillator frequencies, then calls `LMS_SetLPFBW()` and `LMS_Calibrate()` for RX and TX. **LO (local oscillator)** is the frequency source used for mixing. This is not the same file format or correction mechanism as x40 DC tables. Calibration errors are failed radio gates, not harmless cosmetic output.

**Check.** Require SuperSpeed where USB streaming is used, separate upstream resources for the two active boards, correct per-serial tables where applicable, and a repeatable sustained run in section 6.12 without USB disappearance. A network USRP substitutes its link/image/stream checks for `lsusb -t`; its management interface being reachable does not establish sample transport.

### 6.5.1 A clock fault that looked like software

One bare bladeRF 1 board accepted FPGA configuration, but its **NIOS**, the soft processor implemented in the FPGA, never answered a version request. Status **LED (light-emitting diode)** D1 was dark. Investigation followed the hardware clock path: the **Si5338** clock generator, component U68, supplies `C4_CLK` to the FPGA and a reference to the radio transceiver. Its supply passed through L51, a **ferrite bead**, a small inductive filtering component. L51 had cracked open. The measured supply at C219 was 0 **V (volts)** while C221 had 1.8 V; voltage measures electrical potential difference. With the clock generator unpowered, the control path could not behave normally regardless of how often the host driver was rebuilt.

The repaired board subsequently answered FPGA 0.16.0, passed a clean RX capture and had autoload rewritten. The transferable diagnostic is **D1 dark → check the clock supply and board damage early**. It is not an instruction to bridge an unknown component. A qualified human should inspect the correct board schematic and measure safely. Avoid flexing bare boards; tiny components can crack. Keep software errors, USB enumeration and physical power measurements as separate evidence.

**If it goes wrong.** Repeated `USB disconnect` at high gain → check supply, hub, cable and heat; reduce load only under the authorised RF plan and retest. No SuperSpeed → change the cable/port path before changing OAI. Tables for another serial → measure this board. FPGA loads but control logic remains silent with D1 dark → investigate clock power before treating it as another firmware regression.

> **With an AI agent.** Give it sanitised topology, kernel USB messages, calibration command exit status and board model. Keep any live hardware inspection with the human.
>
> ```text
> Separate USB bandwidth, USB power, heat, calibration and clock-supply
> hypotheses from this evidence. Quote the relevant kit checks. Do not open
> a radio, reset USB, sweep TX, change gain or instruct an unreviewed hardware
> modification. Propose the next discriminating measurement and its gate.
> ```
>
> The human verifies physical wiring and actual supply measurements.

## 6.6 Build an FDD RF front end

**What we are doing.** Connect separate downlink TX and uplink RX paths. An **antenna** couples RF energy between a cable and space. An **attenuator** is a calibrated loss inserted in a path. A **duplexer** combines separate frequency-selective TX and RX paths onto one antenna while providing isolation. **Isolation** is suppression of unwanted coupling between paths. A splitter is not a substitute for a band-correct duplexer.

**Why.** The gNB transmits at `$DL_FREQ_HZ` and listens at that frequency plus `$UL_OFFSET_HZ`. A single connector marked TX/RX does not mean it can transmit and receive simultaneously through one antenna without the required switching/filtering arrangement. The basic bench uses separate TX and RX ports and antennas. One strong local transmitter can overload its own nearby receiver even though the wanted uplink is on another frequency.

**Before you start.** Confirm board port names from its model documentation. Select antennas covering both chosen frequencies. In fault R4, a 3.6 GHz cell was paired with antennas that did not cover it; the phone saw nothing. **TDD (Time Division Duplex)** alternates uplink/downlink in time on a common band; switching the configuration to TDD is not a fix for an unsuitable FDD RF arrangement. An **overrun** occurs when receive data arrives faster than software consumes it. Our bladeRF n78 trial produced 17,000 RX overruns with that driver, so n1 FDD remains the demonstrated baseline. Section 6.14 explains TDD properly, including which radios handle it.

![Figure 6-2: Separate FDD paths and an attenuated cable alternative](images/diagrams/ch06-fdd-chain.svg)

*Figure 6-2: Downlink and uplink have distinct paths. A cabled gNB-to-software-UE test needs attenuation in both directions. Never connect a transmitter directly to a receiver.*

**Steps.**

1. With transmitters stopped, trace gNB TX to the downlink antenna or downlink cable chain. Trace gNB RX to the uplink antenna or uplink chain. For a two-SDR cabled test, connect gNB TX through rated attenuation to UE RX, and UE TX through rated attenuation to gNB RX. Terminate unused ports as required by the radio vendor. Label cable direction and frequency.
2. Calculate receive power before connecting a cable: transmitter connector power minus cable loss minus inserted attenuation must remain within the receiver's safe input limit and useful operating range. Obtain the actual transmitter maximum and receiver damage/compression limits for the exact models. Do not substitute `73 - TX_ATT` for transmitter dBm: it is a gain-setting calculation. Use attenuation with suitable frequency coverage and power handling. There is no universal safe attenuation value for every radio pair.
3. For an antenna test, start with conservative authorised power, physical separation and a clear port plan. **EIRP (Equivalent Isotropically Radiated Power)** combines conducted TX power, antenna gain and cable losses. Authorisation can constrain frequency, occupied bandwidth, EIRP, location and duty. A driver's maximum gain does not state the regulatory limit. Record the written limit and measured/planned radiated level before start.
4. Adjust distance as part of the level plan. A nearby phone may overload while a distant phone cannot decode; “closer” is not an unlimited remedy. Walls, antenna orientation and external carriers alter the link. No fixed distance in metres can replace the RF-level and independent-receiver gates.

**Check.** The human can trace both paths, identify every port, show the attenuation/power calculation and confirm the authorised band/power. Only then may section 6.11 start a transmitter. The diagram's frequencies are lab.env defaults, not permission to use them at another site.

**If it goes wrong.** SSB present but uplink absent → check the RX path and paired uplink frequency. High received power with poor decoding → check overload and isolation, then reduce levels. No signal at all → check port selection, cable continuity and antenna coverage before increasing gain. Cabled operation that fails only when connecting the second direction can expose inadequate isolation or receiver overload.

> **With an AI agent.** Give it a wiring sketch, model input limits, attenuation ratings and the public authorisation limits; allow calculations only.
>
> ```text
> Audit both FDD RF paths and calculate worst-case receiver input and EIRP.
> List every missing rated value. Do not transmit, change a gain, select a
> new frequency or invent an authorised power limit. Return the calculation
> for the human to check against the physical cables before start.
> ```
>
> The human inspects the actual connections; an agent cannot see an incorrectly connected bench from a configuration file.

## 6.7 Read the gNB configuration from top to bottom

**What we are doing.** We are explaining every active setting in `ran/config/gnb/laptop-gnb-band1-bladerf-2165-00101.conf`, then generating a private version from `~/lab.env`. The file uses **libconfig**, a structured configuration syntax with named groups, lists and assignments. A list position such as `[0]` identifies its first entry. The `.conf` suffix does not make this a shell file; do not `source` it.

**Why.** The historical filename says “2165”, but its actual carrier reference is 2164.85 MHz. Some comments still mention 3600 MHz and an old bandwidth part. Historical network addresses, board serials and names also remain in that source. Copying it unchanged would import those settings and use digital backoff 21 dB and RX gain 25, values superseded by the working launcher. We preserve its waveform while translating identity, addresses and radio selection explicitly.

**Before you start.** The Chapter 3 core uses `$MCC/$MNC`, `$TAC` and `$SST/$SD`. **PLMN (Public Land Mobile Network)** is the network identity formed from **MCC (Mobile Country Code)** and **MNC (Mobile Network Code)**. **TAC (Tracking Area Code)** identifies the area used for mobility tracking. **NSSAI (Network Slice Selection Assistance Information)** identifies available/requested slices; one **S-NSSAI (Single NSSAI)** consists of **SST (Slice/Service Type)** and optional **SD (Slice Differentiator)**. A slice identifies logical network treatment, not a second radio frequency. A **frame** lasts 10 ms; a **slot** is a numerology-dependent scheduling interval, 1 ms for this cell. **ms (millisecond)** means one thousandth of a second.

The following tables are a reading map, in file order. Values shown are public lab defaults or fixed settings. Tables do not authorise transmitting. Section 6.8 supplies the actual edit/render commands and gate.

### 6.7.1 Active instance, identities and reference signals

Table 6-2: The opening configuration and gNB identity block.

| Parameter | Meaning and working choice |
|---|---|
| `Active_gNBs` | Names the instance to activate. Its string must equal `gNB_name`; the chapter renderer uses `$GNB_NAME` for both. It is not the core server hostname. |
| `Asn1_verbosity = "none"` | Suppresses verbose **ASN.1 (Abstract Syntax Notation One)** message dumps. ASN.1 describes encoded protocol structures. This does not disable ordinary logs. |
| `gNBs = (...)` | List of base-station instances. This chapter configures one entry, not one entry per subscriber. |
| `gNB_ID` | Core-facing base-station identifier, `$GNB_ID`, default `0xe00`. The `0x` prefix denotes hexadecimal. Keep it unique among gNBs joining this core. |
| `gNB_name` | Human-readable base-station name, `$GNB_NAME`. Changing it alone does not allocate a unique radio identity. |
| `min_rxtxtime = 6` | Minimum timing allowance used when constructing uplink allocations and feedback delays, expressed in slots. At this numerology six slots are 6 ms. This is not the complete packet latency or a six-second delay. Keep the tested value; earlier simulator work with value 2 failed after Msg3. |
| `tracking_area_code` | `$TAC`, default 1. Must be served by the AMF. Retain 1 for this first cell; do not import tracking-area values from the historical variants. |
| `plmn_list` | One entry: `mcc = 1; mnc = 1; mnc_length = 2`. Numeric values represent `001/01`; the explicit MNC length preserves two digits. Do not put quoted leading-zero shell strings into numeric fields without conversion. |
| `snssaiList` | Within that PLMN, `sst = 1; sd = 1`, corresponding to `$SST=1` and hexadecimal `$SD=000001`. The renderer converts SD from base 16. |
| `nr_cellid` | `$NR_CELL_ID`, default `12345678L`. The `L` marks the large-integer literal used by this syntax. The NR cell identity is distinct from the gNB ID and physical cell identity. |
| `do_CSIRS = 1` | Enables **CSI-RS (Channel State Information Reference Signal)**, a downlink reference used to assess the channel. It is not subscriber data. |
| `do_SRS = 1` | Enables **SRS (Sounding Reference Signal)**, an uplink reference used to assess the radio channel. Retain the tested setting before tuning scheduler behaviour. |

The timing interpretation comes from `openair2/GNB_APP/gnb_config.c`, `get_scc_config()`, which passes `minRXTXTIME` into `nr_rrc_config_ul_tda()`. That function in `openair2/LAYER2/NR_MAC_gNB/nr_radio_config.c`, around lines 1107–1119, assigns `const int k2 = min_fb_delay` and supplies it to the uplink time-domain allocation. **k2** is the slot delay from an uplink grant to its scheduled transmission. In the same file `set_dl_DataToUL_ACK()` starts its feedback-delay list at `min_feedback_time`. This parameter influences real radio scheduling; it does not reserve host CPU time.

OAI accepts **one PLMN per cell in this deployed path**. Its generic parser can accept more, which is why editing a second entry can appear syntactically successful. In `$OAI_DIR/openair2/RRC/NR/rrc_gNB_du.c`, `rrc_gNB_plmn_matches()` contains:

```c
const nr_rrc_config_t *conf = &rrc->configuration;
return conf->num_plmn == 1 // F1 supports only one
       && conf->plmn[0].mcc == info->plmn.mcc && conf->plmn[0].mnc == info->plmn.mnc;
```

**F1** is the CU–DU interface; it remains an internal logical boundary in this combined deployment. `openair2/F1AP/lib/f1ap_interface_management.c`, `decode_served_cell_info()`, around line 536, also requires `servedPLMNs.list.count == 1`, with the error text `at least and only 1 PLMN must be present`. Fault R14 was a two-entry list failing F1 setup. Multiple slice identifiers within one supported PLMN are a different question. Keep the one tested slice here and let later chapters explain extensions.

### 6.7.2 Describe the frequency grid and initial downlink

**SCS (subcarrier spacing)** is the frequency separation of neighbouring waveform subcarriers. **Numerology** is the index selecting that spacing; index 0 means 15 kHz here. A **PRB (Physical Resource Block)** groups 12 subcarriers. At 15 kHz, one PRB occupies 180 kHz; 52 PRBs occupy 9.36 MHz inside a nominal 10 MHz channel. The sample rate is 15.36 Msps, not 10 Msps. **Point A** is the frequency origin of the common resource-block grid. **ARFCN (Absolute Radio Frequency Channel Number)** encodes frequency on a specified grid or **raster**.

An **SSB (Synchronisation Signal Block)** carries initial synchronisation and broadcast information. **GSCN (Global Synchronisation Channel Number)** identifies its synchronisation-raster position. **BWP (Bandwidth Part)** is a contiguous operating portion of a carrier. **RIV (Resource Indication Value)** compactly encodes a resource-block start and length. These coordinates describe different things; a centre frequency, SSB channel number and RIV are not interchangeable.

Table 6-3: `servingCellConfigCommon`, the shared radio grid and initial downlink.

| Parameter | Meaning and working choice |
|---|---|
| `servingCellConfigCommon = (...)` | One set of common cell settings, used before a UE receives dedicated configuration. The nested comments are not additional groups. |
| `physCellId = 0` | `$PCI`, the **PCI (Physical Cell Identity)** used by synchronisation/reference sequences. It is not the large `nr_cellid`. |
| `absoluteFrequencySSB = 432970` | `$SSB_ARFCN`: 2164.85 MHz on the below-3-GHz 5-kHz ARFCN grid. Its valid SSB raster position is GSCN 5411. |
| `dl_frequencyBand = 1` | Downlink band n1. The band determines paired uplink behaviour; changing this alone cannot retune the complete cell. |
| `dl_absoluteFrequencyPointA = 432034` | `$DL_POINTA_ARFCN`: 2160.17 MHz. It anchors the downlink PRB grid, not the carrier centre. |
| `dl_offstToCarrier = 0` | No additional resource-block offset between the point-A grid and this carrier's grid. The spelling `offst` is the actual key. |
| `dl_subcarrierSpacing = 0` | Downlink numerology index 0, 15 kHz. Do not replace it with literal 15. |
| `dl_carrierBandwidth = 52` | Downlink grid size in PRBs, `$N_PRB`; not megahertz. |
| `initialDLBWPlocationAndBandwidth = 14025` | Full 52-PRB initial BWP starting at resource block 0. For this length, `275 × (52 − 1) + 0 = 14025`. The historical comment claiming start 27/length 48 does not describe this active value. |
| `initialDLBWPsubcarrierSpacing = 0` | Initial downlink BWP numerology, also 15 kHz. It must agree with the intended grid. |
| `initialDLBWPcontrolResourceSetZero = 7` | CORESET#0 table index, explained below. It is an index, not seven resource blocks. |
| `initialDLBWPsearchSpaceZero = 0` | Search-space-zero index. A **search space** defines when and where the UE searches for downlink control. |

**CORESET (Control Resource Set)** identifies the time/frequency resources carrying **PDCCH (Physical Downlink Control Channel)**, which tells a UE where scheduled data is. **PDSCH (Physical Downlink Shared Channel)** carries downlink transport data, including relevant system information. CORESET#0 is the initial common control resource set. In `openair2/LAYER2/NR_MAC_COMMON/nr_mac_common.c`, around lines 115–118, `table_38213_13_1_c2`, `_c3` and `_c4` give its resource-block count, symbol count and offset. Entry 7 is 48 RB, one symbol, offset 16. Entry 0 is 24 RB, two symbols, offset 0.

That difference is why “use a narrower CORESET” was not a free fix for interference in this build. In `openair2/LAYER2/NR_MAC_gNB/gNB_scheduler_RA.c`, `prepare_dl_pdus()`, around lines 1319–1322, the exact assertion is:

```c
AssertFatal(
    pdcch_pdu_rel15->StartSymbolIndex + pdcch_pdu_rel15->DurationSymbols <= sched_pdsch->tda_info.startSymbolIndex,
    "'initialDLBWPcontrolResourceSetZero' value in configuration file is not supported for the current Bandwidth! PDSCH is "
    "overlapping CORESET! Please check 3GPP TS 38.213 Section 13 and choose an index with less number of symbols for CORESET\n");
```

It checks that control ends before the scheduled data starts. Index 0 triggered “PDSCH is overlapping CORESET” in our configuration. Keep `$CORESET0_INDEX=7`; do not disable the assertion. A legal table entry still has to fit OAI's selected data timing. This is a timing/resource-placement failure, not evidence that the SDR cannot tune n1.

The SSB centre is 26 PRBs above point A in this fixed geometry: `26 × 180 kHz = 4.68 MHz`. The SSB itself spans 20 PRBs, so its first overlapping common resource block starts 16 PRBs above point A. Do not confuse that 16 with the separate CORESET table offset merely because both values occur in this cell. **SIB1 (System Information Block 1)** carries the cell information needed to proceed with access. In the lower-carrier interference case, its scheduled data occupied common resource blocks 0–15 under a strong external carrier. Finding the SSB did not establish that SIB1 could be read.

### 6.7.3 Describe uplink access and power control

**PRACH (Physical Random Access Channel)** carries the first access preamble, **Msg1**. A **preamble** is a known sequence used to announce an access attempt and estimate timing. **Msg3** is a later uplink message in the random-access exchange. **PUSCH (Physical Uplink Shared Channel)** carries scheduled uplink data. **PUCCH (Physical Uplink Control Channel)** carries uplink control, such as acknowledgements. These are distinct physical channels with different power and resource settings.

Table 6-4: Uplink frequency/BWP fields and random-access settings, in source order.

| Parameter | Meaning and working choice |
|---|---|
| `ul_frequencyBand = 1` | Uplink side of n1, not a second independent band selection. |
| `ul_absoluteFrequencyPointA = 394034` | `$UL_POINTA_ARFCN`, 1970.17 MHz. With the same grid geometry the uplink centre is 1974.85 MHz, 190 MHz below downlink. |
| `ul_offstToCarrier = 0` | No additional uplink carrier-grid offset. |
| `ul_subcarrierSpacing = 0` | Uplink carrier numerology 0, 15 kHz. |
| `ul_carrierBandwidth = 52` | Uplink width in PRBs. |
| `pMax = 20` | Configured UE maximum transmit power, in dBm. It is not the gNB output power or a permission limit. |
| `initialULBWPlocationAndBandwidth = 14025` | Full 52-PRB initial uplink BWP starting at zero, using the same RIV arithmetic. |
| `initialULBWPsubcarrierSpacing = 0` | Initial uplink BWP numerology 0. |
| `prach_ConfigurationIndex = 98` | Selects the PRACH occasion pattern from the paired-spectrum table, not frequency 98. Details below. |
| `prach_msg1_FDM = 0` | Encoded **FDM (Frequency Division Multiplexing)** choice: one frequency-domain PRACH occasion. Values 1/2/3 encode two/four/eight. |
| `prach_msg1_FrequencyStart = 0` | Starting resource-block offset for Msg1 within the relevant uplink allocation. |
| `zeroCorrelationZoneConfig = 12` | Encoded **ZCZ (zero-correlation zone)** setting, controlling separation of correlation peaks/preamble shifts. It is not a 12-dB gain. |
| `preambleReceivedTargetPower = -80` | Target received preamble level in dBm used in UE access power control, not a measured sample level. |
| `preambleTransMax = 6` | Enumeration value 6 corresponds to ten preamble transmissions in the file's documented mapping. It does not mean six attempts. |
| `powerRampingStep = 1` | Enumeration value 1 means 2 dB per ramp step. It is not one dB. |
| `ssb_perRACH_OccasionAndCB_PreamblesPerSSB_PR = 4` | Choice value selecting one SSB per random-access occasion in this configuration. **CB (contention based)** access allows users to choose competing preambles. |
| `ssb_perRACH_OccasionAndCB_PreamblesPerSSB = 15` | Encoded count corresponding to 64 contention-based preambles for that SSB/occasion choice. |
| `ra_ContentionResolutionTimer = 7` | Enumeration value selecting 64 subframes in the file's mapping; the UE waits for contention resolution, not seven seconds. A **subframe** is one millisecond. |
| `rsrp_ThresholdSSB = 19` | Encoded SSB selection threshold. **RSRP (Reference Signal Received Power)** measures reference-signal power. Do not interpret raw value 19 as +19 dBm. |
| `prach_RootSequenceIndex_PR = 2` | Choice of the short root-sequence family, length 139; choice 1 is length 839. |
| `prach_RootSequenceIndex = 1` | Root-sequence index within that family. Coordinate with the preamble format, not the PCI value by coincidence. |
| `msg1_SubcarrierSpacing = 0` | Msg1 spacing enumeration selecting 15 kHz. The source comment's old wording must not be read as a command to use literal 15. |
| `restrictedSetConfig = 0` | Unrestricted preamble set; other encoded choices select restricted sets. |
| `msg3_DeltaPreamble = 6` | Configured power offset for Msg3 relative to the preamble power-control relationship. This is not digital gNB backoff. |
| `p0_NominalWithGrant = -90` | Nominal scheduled-uplink power-control target for PUSCH. Retain the tested value before altering a UE's power behaviour. |
| `pucchGroupHopping = 0` | Neither group nor sequence hopping for PUCCH. **Hopping** changes sequence/group selection according to a defined pattern. |
| `hoppingId = 40` | PUCCH hopping/sequence identity parameter. It remains configured even with the selected hopping mode. |
| `p0_nominal = -70` | Nominal PUCCH power-control target, separate from the PUSCH target and PRACH target. |
| `n_TimingAdvanceOffset = 1` | Encoded timing-advance-offset choice `n25600`; the local NR ASN.1 source orders the alternatives `{ n0, n25600, n39936 }`. **Timing advance** aligns uplink arrival. This fixed offset is distinct from the separately commanded propagation correction; the value 1 is not one microsecond or one sample. |

For exact PRACH evidence, `nr_mac_common.c` defines `table_6_3_3_2_2_prachConfig_Index[256]` for FR1 paired spectrum. **FR1 (Frequency Range 1)** is NR's lower frequency-range class. Its zero-based entry 98 is:

```c
{0xa1, -1, 1, 0, 16, 0, 1, 6, 2}, // (subframe number)           4
```

The nearby struct orders those fields as `format`, `format2`, `x`, `y`, `s_map`, `start_symbol`, `N_RA_slot`, `N_t_slot`, `N_dur`. This selects short format A1, no second format, frame-period parameters 1/0, bitmap 16 for subframe 4, starting symbol 0, one PRACH slot, six occasions and duration 2. This is an interpretation of the actual table, not a guessed log line. Keep index, short-sequence choice and Msg1 spacing together. A change to TDD uses a different table; “98 worked on n1” is not a portable TDD timing plan.

### 6.7.4 Finish common signals, transport and local processing

Table 6-5: Remaining common-cell fields.

| Parameter | Meaning and working choice |
|---|---|
| `ssb_PositionsInBurst_Bitmap = 1` | One active SSB position in the configured burst. A **bitmap** encodes selected items as bits. This does not configure one antenna array element. |
| `ssb_periodicityServingCell = 2` | Encoded periodicity of 20 ms. Other listed indices select 5/10/40/80/160 ms. |
| `dmrs_TypeA_Position = 0` | Encoded position 2 for **DMRS (Demodulation Reference Signal)**, the known reference used to demodulate a scheduled channel. |
| `subcarrierSpacing = 0` | Common cell spacing index, 15 kHz. |
| `referenceSubcarrierSpacing = 0` | Reference spacing appearing under the historical TDD comment. No complete TDD UL/DL pattern follows; this cell remains FDD. |
| `ssPBCH_BlockPower = -25` | Configured SS/PBCH block power reference. **PBCH (Physical Broadcast Channel)** carries the master broadcast information in the SSB. This field is not a wattmeter reading at the antenna. |

The N2/N3 distinction from section 6.1 becomes concrete in the following address fields. N2 must reach the AMF's SCTP endpoint. N3 must bind to a reachable local address for the return path from the UPF; it is a separate packet path even when both use the same network adapter.

Table 6-6: SCTP and core-facing addresses. Section 6.8 renders these from the lab variables.

| Parameter | Meaning and working choice |
|---|---|
| `SCTP` | Group for control-transport options. |
| `SCTP_INSTREAMS = 2` | Requested incoming SCTP stream count. A stream separates ordered message delivery within an association. |
| `SCTP_OUTSTREAMS = 2` | Requested outgoing count; separate from radio channels. |
| `amf_ip_address = (...)` | One AMF entry whose `ipv4` is `$AMF_N2_IP`, default `10.10.0.241`. Do not copy the historical deployment address. |
| `NETWORK_INTERFACES` | Group of local bind addresses and user-plane port. A **bind address** chooses which local endpoint a socket uses. |
| `GNB_IPV4_ADDRESS_FOR_NG_AMF` | `$RAN_HOST_IP/$LAB_PREFIX`, default `10.10.0.50/24`, on the direct LAN. With Chapter 2's tunnel option it is `$WG_CLIENT_IP` with that tunnel prefix. |
| `GNB_IPV4_ADDRESS_FOR_NGU` | The corresponding local user-plane bind address, the same host address in this baseline. It is not `$UPF_N3_IP`. |
| `GNB_PORT_FOR_S1U = 2152` | Historical key spelling retained for the GTP-U port. Do not rename it to an invented `N3_PORT`. |

**LAN (Local Area Network)** is the laboratory network. A **network interface** is a host connection such as `$RAN_IF`; it is distinct from a radio antenna port. The gNB does not need the UPF address statically inserted in this file: session signalling supplies user-plane tunnel endpoints. Changing N2 to a working address does not establish the N3 return route. Chapter 2's optional **WireGuard**, an encrypted IP tunnel, requires the corresponding tunnel bind and capture interface, not mixed LAN/tunnel addresses.

Table 6-7: `MACRLCs` and `L1s`, the local scheduling and physical-processing instances.

| Parameter | Meaning and working choice |
|---|---|
| `MACRLCs` | List containing the local MAC/RLC instance. |
| `num_cc = 1` in MACRLC | One **component carrier**, a configured carrier participating in the cell. It is not one UE. |
| `tr_s_preference = "local_L1"` | Southbound connection to local layer-1 processing. **L1 (Layer 1)** means the PHY. |
| `tr_n_preference = "local_RRC"` | Northbound connection to local RRC. These preferences select software placement, not Ethernet interfaces. |
| `pusch_TargetSNRx10 = 200` | PUSCH target **SNR (signal-to-noise ratio)** in tenths of a dB: 20 dB. A target is not an observed result. |
| `pucch_TargetSNRx10 = 200` | Separate 20-dB PUCCH target. |
| `L1s` | List of physical-processing instances. |
| `tx_amp_backoff_dB = 21` in the old file | Digital transmit amplitude reduction. The launcher overrides it to 27 by default; our generated file uses `$TX_BACKOFF_DB` explicitly. See section 6.9 before running the historical file directly. |
| `num_cc = 1` in L1 | One physical component carrier, corresponding to the MAC instance. |
| `tr_n_preference = "local_mac"` | Connects this L1 instance to local MAC. |
| `prach_dtx_threshold = 120` | OAI PRACH **DTX (discontinuous transmission)**/detection threshold. It is a detector parameter in implementation units, not transmitter dBm. |
| `pucch0_dtx_threshold = 100` | Detection threshold for PUCCH format 0. Do not increase it to compensate for an unconnected antenna. |
| `ofdm_offset_divisor = 8` | Controls the receive timing offset used around **OFDM (Orthogonal Frequency Division Multiplexing)** processing. OFDM combines orthogonal subcarriers. The file notes the maximum unsigned integer for zero offset; keep the tested divisor here. |

**SDAP (Service Data Adaptation Protocol)** maps **QoS (Quality of Service)** flows to **DRBs (Data Radio Bearers)**, configured radio user-data paths. The historical file omits `enable_sdap`; `openair2/GNB_APP/gnb_paramdef.h` defines its default as 1, and `gnb_config.c`, around lines 2076–2078, copies it and logs whether SDAP is enabled. Our rendered file writes `enable_sdap = 1;` explicitly. Do not disable it while troubleshooting a radio problem. Chapter 9 explains the reviewed per-DRB SDAP fixes for multiple service flows already restored in Chapter 4.

### 6.7.5 Read the RU, simulator, security and log blocks

**RU (Radio Unit)** here names OAI's sample-facing configuration instance; with split 8 much of it is software on the host. It does not mean this USB SDR speaks O-RAN 7.2x.

Table 6-8: Every RU parameter in the historical file, plus the explicit time-source variant.

| Parameter | Meaning and working choice |
|---|---|
| `RUs = (...)` | One local radio-unit entry. |
| `local_rf = "yes"` | Use the local hardware-device path rather than a remote transport split. |
| `nb_tx = 1` | One transmit chain. Extra connectors do not enable extra configured layers automatically. |
| `nb_rx = 1` | One receive chain. Keep the single-chain baseline when changing family. |
| `att_tx = 10` in the old file | TX attenuation request passed into the driver. The native launcher overrides it from `--tx-att`, default 0. UHD and bladeRF subtract from their available gain; Lime differs below. |
| `att_rx = 0` | RX attenuation subtracted from `max_rxgain` before the backend's own correction. |
| `bands = [1]` | Radio-unit band list containing n1. It must agree with common cell settings. |
| `max_pdschReferenceSignalPower = -27` | OAI reference-signal power configuration used in its RF/power model. It is not calibrated connector output. |
| `max_rxgain = 40` in the public reference | Base receive-gain setting. The working launcher default is 40; the renderer uses `$RX_GAIN`. |
| `eNB_instances = [0]` | Legacy-named index binding this RU to the first configured base-station instance. Do not rename the field to `gNB_instances`. |
| `clock_src = "internal"` | Select internal frequency reference. UHD also implements external/GPSDO choices when hardware supports them. |
| `time_src = "internal"` in our variants | Explicit timing-source choice added by the renderer. UHD handles it separately from frequency reference. It is not evidence that every backend honours it. |
| `sdr_addrs` | Driver-specific board selector. bladeRF passes it to `bladerf_open()`; UHD uses its device-argument string; this Lime backend ignores it. |

The gain translation is visible in `$OAI_DIR/executables/nr-ru.c`, in `fill_rf_config()`: `cfg->tx_gain[i] = ru->att_tx;` and `cfg->rx_gain[i] = ru->max_rxgain-ru->att_rx;`. The same function derives sample rate and RF bandwidth with `get_samplerate_and_bw()` and selects downlink for gNB TX and uplink for gNB RX. Do not reverse them by following a software UE's port plan.

The bladeRF `device_init()` then uses `.gain = g->max - openair0_cfg->tx_gain[0]`; UHD `device_init()` similarly calls `set_tx_gain(gain_range_tx.stop()-openair0_cfg[0].tx_gain[i],i+choffset)`. Lime's `trx_lms_set_gains()` instead calls `LMS_SetGaindB(lms_device, LMS_CH_TX, 0, openair0_cfg->tx_gain[0]);` directly. That source difference means “att_tx 6” is not a universal request for six dB less output. Increasing it can increase the requested Lime TX gain.

RX settings also differ. UHD subtracts its frequency-dependent `rx_gain_offset` from `max_rxgain - att_rx` before calling `set_rx_gain()`. Lime subtracts its own table offset too: the selected legacy table has offset 54 near this uplink. Blindly carrying over the bladeRF value 40 would request `40 - 54 = -14` through an API taking a gain value, rather than establish a valid receiver level. Review the backend, API type/range and actual readback before choosing Lime gains. These are additional commissioning requirements after its build blocker is repaired. Do not treat a shared key name as shared hardware calibration.

The `rfsimulator` block is dormant without `--rfsim`. `serveraddr = "server"` selects listener operation; `serverport = 4043` is the simulator TCP port. **TCP (Transmission Control Protocol)** supplies a reliable byte stream. `options = ()` selects no optional recording/channel feature. `modelname = "AWGN"` names the **AWGN (Additive White Gaussian Noise)** model; `IQfile = "/tmp/rfsimulator.iqs"` is the optional sample-file path. The historical file uses a plain `rfsimulator : { ... };` group. The site template uses `rfsimulator = ({ ... });`, the list form this version actually reads. Our helper retains the template's corrected form.

The `security` group orders `ciphering_algorithms = ( "nea0" )` and `integrity_algorithms = ( "nia2", "nia0" )`. **Ciphering** protects confidentiality; **integrity** detects alteration. `nea0` is the null encryption algorithm; `nia2` is the preferred non-null integrity algorithm here, with `nia0` as fallback. `drb_ciphering = "yes"` enables applying the selected DRB algorithm, but selecting `nea0` still provides no user-data encryption. `drb_integrity = "no"` disables DRB integrity. These are lab choices, not production security assurances or a fix for failed synchronisation.

The `log_config` group has `global_log_level`, `hw_log_level`, `phy_log_level`, `mac_log_level`, `rlc_log_level`, `pdcp_log_level` and `rrc_log_level` all at `"info"`. These select overall, hardware and protocol-layer detail respectively. `ngap_log_level` and `f1ap_log_level` are `"debug"`, giving extra detail at the core-control and CU/DU boundaries. Debug logs can grow and contain sensitive identifiers. Keep raw logs private and sanitise extracts. Raising all layers to debug can itself increase host load and trigger the launcher's log-flood guard.

Finally, `e2_agent` sets `near_ric_ip_addr` and `sm_dir`. **E2** is the RAN-controller interface; a **RIC (RAN Intelligent Controller)** hosts control/observation applications, and a **service model** defines their data/control vocabulary. `sm_dir` names the service-model shared-library directory. Chapter 10 owns that integration. This chapter uses an E2-disabled build and removes that optional block from its generated file. A reachable RIC is not required to prove this physical cell.

**Steps.**

1. Read these blocks in the actual source, then use section 6.8's renderer. Do not hand-copy the historical private values.
2. If manually editing instead, apply the exact identity/address/radio substitutions listed there and compare every parameter in Tables 6-2 to 6-8.

**Check.** The configuration gate is the complete generated-file review in section 6.8, followed by OAI's actual startup interpretation in section 6.12. A text parser accepting a field is insufficient if its backend ignores it.

**If it goes wrong.** F1 setup fails after adding a PLMN → restore one entry. Overlapping CORESET assertion → restore index 7 and matching timing/grid; do not remove the assertion. Apparent old 21-dB backoff → check whether you launched the raw file without launcher overrides. Wrong bind address → render the correct transport mode. A stale comment is not stronger evidence than an active value and its consuming code.

> **With an AI agent.** This is a useful bounded configuration review; provide public lab variables and the source files, with serials redacted.
>
> ```text
> Compare every active parameter of the historical n1 gNB configuration,
> the site template and my generated file. Explain units and enumeration
> values, identify driver-ignored settings, and trace one-PLMN, CORESET and
> gain handling to OAI function names. Do not run a modem, edit OAI or invent
> logs. Return a line-by-line diff for the human to review before launch.
> ```
>
> The human independently checks authorised frequency, port wiring, selected serial and the actual startup gates.

## 6.8 Render the private cell and change frequency coherently

**What we are doing.** Generate a complete configuration from exported lab variables, using the kit's site template and a chapter-owned helper. A **renderer** substitutes values into a template; it does not start the gNB or validate radiated power.

**Why.** There are two kit rendering routes. Chapter 2's `scripts/render.sh` applies its restricted substitutions to the historical configuration and preserves its radio fields. The enrolled-site route, `ran/site/render-gnb-conf.sh`, uses `gnb-site.conf.tmpl`. Its key lines are:

```bash
# on the RAN host; source excerpts for review
set -a; . "$ENV"; set +a
export $(python3 "$HERE/nr-arfcn.py" "$DL_MHZ")
export MCC_NUM=$((10#$MCC)) MNC_NUM=$((10#$MNC)) MNC_LEN=${#MNC} SD_NUM=$((16#$SD))
export SDR_ADDRS=${GNB_SERIAL:+libusb: serial=$GNB_SERIAL}
```

The first line executes the trusted site environment and exports assignments. The second computes the nearest n1 synchronisation-raster carrier. Decimal conversion with `10#` preserves the intended value of leading-zero MCC/MNC; `16#` converts hexadecimal SD. The last line supplies a bladeRF selector if a serial is present. Its final Python `string.Template(...).substitute(os.environ)` rejects missing variables and writes the file. It does not calculate arbitrary bands. It also uses the site's tunnel address, fixed n1/52-PRB settings and optional later-service blocks. Do not point this shell script directly at `~/lab.env` and assume its distinct schema is populated.

**Before you start.** The SDR is selected, the RF plan approved and `$GNB_CONF` points to the intended generated file. Add these chapter-specific defaults to `~/lab.env` on the RAN host, then load it. They preserve explicit choices you already made:

```bash
# on the RAN host; persist these lines in ~/lab.env
: "${SDR_ADDRS:=}"
: "${SDR_CLOCK_SRC:=internal}"
: "${SDR_TIME_SRC:=internal}"
: "${GNB_CPUS:=$(awk '/^Cpus_allowed_list/ {print $2}' /proc/self/status)}"
: "${LIME_RF_CONFIG:=$OAI_DIR/radio/LMSSDR/LimeSDR_above_1p8GHz.ini}"
: "${RAN_CAPTURE_IF:=$RAN_IF}"
export SDR_ADDRS SDR_CLOCK_SRC SDR_TIME_SRC GNB_CPUS LIME_RF_CONFIG RAN_CAPTURE_IF
source ~/lab.env
```

You should see:

```text
No output; the additional settings are exported after loading the trusted file.
```

Empty `SDR_ADDRS` means derive the family selector from `SDR_SERIAL`. `GNB_CPUS` initially admits the shell's currently allowed processor set; choose a reviewed subset in section 6.10. `LIME_RF_CONFIG` is a candidate register file to inspect, not proof that its antenna routing or calibration suits your board. `SDR_CLOCK_SRC` and `SDR_TIME_SRC` default to internal; do not select external or GPSDO without the physical source and lock check. `RAN_CAPTURE_IF` bridges the book's discovered interface to the original launcher's variable name. Its LAN default is `$RAN_IF`; for Chapter 2's optional tunnel use the actual tunnel interface discovered there and persist that name. Check it again after any transport change.

**Steps.**

1. Validate the frequency tuple locally:

   ```bash
   # on the RAN host; calculation only
   python3 "$KIT/ran/site/nr-arfcn.py" "$(python3 -c 'import os; print(int(os.environ["DL_FREQ_HZ"])/1e6)')"
   ```

   You should see, for the defaults:

   ```text
   DL_CENTER_MHZ=2164.85 GSCN=5411 SSB_ARFCN=432970 DL_POINTA_ARFCN=432034 UL_POINTA_ARFCN=394034 UL_CENTER_MHZ=1974.85 CARRIER_MHZ=2160.17-2169.53
   ```

   This output is reproducible arithmetic from `nr-arfcn.py`, not an RF measurement. The calculator searches the below-3-GHz raster `N × 1.2 MHz + M × 0.05 MHz`, with `M` in 1, 3, 5; it centres this fixed cell on the nearest candidate, places point A 26 PRBs below, and subtracts 190 MHz for uplink. It checks the occupied resource grid against n1 edges. Separately check nominal channel width, guard spectrum and written authorisation from Chapter 5; that source check alone does not establish the complete emissions mask. An **emissions mask** limits power at different offsets from the carrier.

   Section 5.3.1 explains the channel-reference discrepancy in the as-built tuple. A **channel raster** gives permitted channel reference frequencies; a **synchronisation raster** gives SSB search references. The OAI n1 band entry uses a 100 kHz channel sequence starting at ARFCN 422000, with step 20. For the historical centre, `(432970 - 422000) / 20 = 548.5`. The SSB is on its own raster, but that does not put this carrier reference on the channel sequence. The helper reproduces the working history and cannot establish standards compliance. Its 9.36 MHz grid check also does not check the full nominal 10 MHz channel or external guards. Use section 5.8.6’s raster-compliant n1 tuple as the starting point for the worksheet, then check your site’s authorised channel edges.


2. Generate a candidate and inspect it privately:

   ```bash
   # on the RAN host; no device access
   umask 077
   python3 "$KIT/book/tools/ch06-render.py" "$GNB_CONF.ch06.new"
   cat "$GNB_CONF.ch06.new"
   diff -u "$GNB_CONF" "$GNB_CONF.ch06.new"
   ```

   You should see:

   ```text
   PASS: physical-cell configuration rendered; no radio opened
   ```

   Then you see the generated configuration and its differences. `diff` normally returns 1 when differences exist; inspect them rather than treating that status as an installation failure. Keep output private because it contains your board selector. The helper refuses an existing destination, so preserve an earlier candidate under a new name rather than silently overwriting it.

   `book/tools/ch06-render.py` reads exported lab settings, including the private board selector, and the site template. It does not open `~/lab.env` or any radio. It validates n1/FDD/15-kHz/52-PRB/15.36-Msps as one supported tuple; bounds the nominal 10 MHz channel inside n1 in addition to the kit calculator's grid check; checks all three ARFCNs against that calculator; rejects a serial-change marker; converts identity numbers; and supplies the LAN or tunnel bind address/prefix. It removes historical comments, the optional `pws_file` and `e2_agent` blocks, adds explicit SDAP and time-source settings, and writes the file with owner-only permissions. **PWS (Public Warning System)** is the later cell-broadcast integration; it is not needed to start this cell.

   Read its transformations in order. The imports provide address validation, environment/file access, regular expressions, loading the kit's arithmetic function, template substitution and process exits. `env()` requires a non-empty exported value without printing it. `integer()` converts and bounds a number; its `base` argument distinguishes decimal identities from hexadecimal SD and gNB ID. `quoted()` rejects quotes, backslashes and line/control characters that could break a libconfig string. `replace_once()` refuses an unexpectedly changed template anchor. `render()` performs the waveform checks first, then family/serial/clock checks, transport/address checks and identity checks before creating its substitution dictionary. This ordering makes an unsupported tuple fail before any candidate is created.

   `string.Template.substitute()` requires every placeholder to have a mapping. The helper checks for exactly two local bind strings, one optional E2 block and one PWS path before changing them. It removes only full comment lines, adds `enable_sdap` immediately before `do_CSIRS`, replaces each of the three level assignments exactly once, and inserts `time_src` beside `clock_src`. Missing or repeated anchors are a STOP, not permission to guess a new layout. A final unresolved-placeholder check precedes the return. The main block requires one destination argument, creates its parent directory, and uses `O_EXCL` to refuse overwriting an existing file. Mode `0o600` permits only its owner to read/write it. Exceptions produce `STOP:` and a failed process status. These are configuration checks; they leave the channel-raster and measured-power questions open.

   The exact intended changes relative to the source/template are:

   ```diff
   -    tx_amp_backoff_dB = 21;
   +    tx_amp_backoff_dB = 27;
   -  att_tx = 10;
   +  att_tx = 0;
   -  max_rxgain = 25;
   +  max_rxgain = 40;
   ```

   Those before-lines are from the historical file; the after-lines are lab defaults. The template already carries those safer defaults. The helper writes your three variables, not unconditional constants. It also replaces `Active_gNBs`/`gNB_name`, gNB/cell IDs, PLMN/slice/TAC, PCI, AMF/bind addresses and the serial selector. Every other common-cell parameter remains the value explained in section 6.7.

3. Review the family variant before installing the candidate.

   Table 6-9: RU variants produced from the same cell. Selector strings describe substitutions; let the renderer write actual libconfig strings.

   | Family | `sdr_addrs` selection | Clock/time and gain behaviour |
   |---|---|---|
   | bladeRF 1 or micro backend | `libusb: serial=` followed by the private `$SDR_SERIAL` | One TX/RX chain, bands `[1]`, internal clock/time in this helper; `att_rx=0`; TX max minus `TX_ATT`, RX base `RX_GAIN`. Micro firmware and complete radio operation still require separate model validation. |
   | USRP B210 | `serial=` followed by `$SDR_SERIAL` | Internal clock/time initially; external/GPSDO only if fitted and locked. UHD computes its available TX gain range; do not report the bladeRF's `maximum - att` value as its output. |
   | USRP X310 | Serial selector, or a complete discovered UHD argument string stored in `$SDR_ADDRS` | Same RU keys; correct daughterboard, sample-network path, reference and PPS wiring required. OAI's x300 branch sets a 184.32-MHz master clock for this family. |
   | LimeSDR | Recorded selector is informational in this backend | It opens `list[0]`; connect only the intended Lime board. Supply `--rf-config-file "$LIME_RF_CONFIG"`. Inspect gain behaviour; do not assume TX attenuation semantics. |

   For a network USRP whose discovery requires address arguments, take them from the intended device's inventory/discovery output and enter the complete string privately with `read -r -p 'Reviewed UHD device arguments: ' SDR_ADDRS; export SDR_ADDRS`. Persist it in `~/lab.env`. Do not copy an unrelated radio's management IP or use a wildcard that selects several radios.

   Lime's concrete limitation is in `trx_lms_start()`: `LMS_GetDeviceList(list)`, then `LMS_Open(&lms_device,list[0],NULL)`. It subsequently calls `LMS_LoadConfig(lms_device,device->openair0_cfg[0].configFilename)`. The gNB's `fill_rf_config()` passes `rf_config_file` into that field, and `executables/softmodem-common.h` defines `--rf-config-file`. The supplied `.ini` files must be reviewed for your RF port, board and band. We have no successful LimeSDR n1 result.

   > **Not verified in our lab:** After the backend builds, check the LimeSuite API and register file for your board. Verify antenna routing, gain units, error handling and timestamps on a protected test path.

4. After reviewing the candidate with the cell stopped, preserve the prior file and install it:

   ```bash
   # on the RAN host
   test ! -e "$GNB_CONF.pre-ch06" &&
     cp "$GNB_CONF" "$GNB_CONF.pre-ch06" &&
     install -m 600 "$GNB_CONF.ch06.new" "$GNB_CONF" &&
     printf 'PASS: reviewed physical-cell configuration installed\n'
   ```

   You should see:

   ```text
   PASS: reviewed physical-cell configuration installed
   ```

   If this is a fresh RAN checkout lacking Chapter 2's generated file, transfer that non-secret rendered tree first, or preserve the candidate and deliberately install it after reviewing why the old file is absent. Do not rerun the top-level renderer after this step without reapplying/reviewing the chapter render: Chapter 2's renderer replaces its output directory.

### 6.8.1 Move the carrier without breaking the grid

Stop the cell in an agreed window. Edit `DL_FREQ_HZ` in `~/lab.env` to the authorised Chapter 5 choice. Run the calculator from step 1. If it snaps to another centre, use that reported centre only after reviewing the full authorised channel. Update `SSB_ARFCN`, `DL_POINTA_ARFCN` and `UL_POINTA_ARFCN` together from its output; keep the SSB on the synchronisation raster. Preserve the candidate and prior configuration, then render/review/install a new candidate. Do not change only `absoluteFrequencySSB` while leaving point A at the old carrier.

The frequency helper deliberately rejects another band, spacing or PRB count. For those changes use Chapter 5's full worksheet and a reviewed OAI example: frequency conversion, BWP RIV, sample rate, PRACH, common signals, RF filters and antennas all need reconsideration. Regenerate bladeRF tables if the new TX/RX frequencies leave the measured ranges, and update Chapter 7's UE centre/offset. A frequency move does not mean the existing power authorisation automatically follows it.

**Check.** Require no unresolved `${...}` in the candidate, exact agreement with the calculator and lab identity, the right bind addresses, selected backend and reviewed RF selector. Then require section 6.12's startup interpretation and observed SSB. Do not accept the banner's frequency text as a readback from the radio.

**If it goes wrong.** Helper STOP → fix the conflicting variable rather than weakening validation. Wrong MNC length → keep its original two/three-digit string and numeric conversion. Wrong band after a top-level render → regenerate the physical candidate and review renderer ordering. Missing Lime register file → stop before opening the radio.

> **With an AI agent.** Allow candidate-file generation and source comparison in its worktree, not installation onto a running cell.
>
> ```text
> Render a new Chapter 6 candidate from the public lab variables. Show the
> complete field mapping, source/template differences and calculator output.
> Preserve previous files. Do not start or probe hardware, change my chosen
> frequency/power, read secrets or install the candidate without review.
> ```
>
> The human checks the actual frequency authorisation and final configuration.

## 6.9 Set digital level, TX gain and RX gain separately

**What we are doing.** Establish three separate controls: digital amplitude backoff, analogue TX gain and analogue RX gain. **Backoff** reduces waveform amplitude before conversion. **Clipping** truncates peaks beyond a converter/representation limit, distorting the signal. **MCS (Modulation and Coding Scheme)** selects coding and modulation robustness; **BLER (Block Error Rate)** is the fraction of transport blocks failing the relevant decode check.

**Why.** OAI supplies signed 16-bit sample containers to a 12-bit bladeRF conversion path. The local driver declares `BLADERF_FORMAT_SC16_Q11_META`; sixteen-bit storage does not provide sixteen bits of analogue headroom. Our recorded 21-dB backoff produced poor downlink behaviour: MCS stuck at 0 and BLER about 3–7%. The working default is 27 dB; close phones may need 30–36 dB. The difference between 16 and 12 bits explains roughly 24 dB of numeric scale, but does not by itself derive an exact OFDM operating backoff. Waveform peaks and implementation scaling matter. Treat 27 dB as the measured kit starting point, not a universal DAC rule.

**Before you start.** The approved RF arrangement and candidate file are ready. Keep `$TX_ATT`, `$RX_GAIN` and `$TX_BACKOFF_DB` in `~/lab.env`; the launch command passes them explicitly because the kit parser initialises its own defaults.

**Steps.**

1. Start with the reviewed values and change one control per run. On a bladeRF, OAI sets the TX gain to the board's maximum, as libbladeRF's gain range reports it, minus `TX_ATT` (`device_init()` in `radio/BLADERF/bladerf_lib.c`). The kit's `5g-up` prints this as `73 - TX_ATT`, which assumes a 73 dB maximum; confirm the applied value from the gNB log line `Get TX gain:`. Full gain heats the board, and a lower setting such as `--tx-att 6` was used to reduce load. This is not a guaranteed thermal rating.
2. Check receive level separately. RX gain 40 replaced the historical file's 25. Too little RX gain can hide the uplink; too much can overload it.
3. For a nearby phone, review lower radiated level or more digital backoff against the measurements. Other radios need their own headroom and RF-level checks. Preserve each setting combination with its own run rather than changing all three controls while watching one aggregate counter.

**Check.** At startup inspect the actual driver settings and absence of clipping/timing faults. After a UE connects in Chapters 7–8, inspect MCS and BLER with signal level; this chapter cannot pass a UE traffic-quality gate with no UE attached. Preserve a new run directory for each setting combination.

**If it goes wrong.** Strong signal with low MCS → check clipping and interference before raising TX gain. Repeated USB drop after warm-up → check cooling/supply and reduce load with human approval. A driver's gain number is never a regulatory dBm limit.

> **With an AI agent.** Permit analysis of sanitised per-run settings and metrics only.
>
> ```text
> Separate digital clipping, TX gain, RX overload and interference using
> these retained runs. Do not change power or start a test. State what each
> observation proves and propose one human-approved comparison at a time.
> ```
>
> The human owns each gain change and checks the resulting waveform.

## 6.10 Give the waveform predictable CPU time

**What we are doing.** Select a performance policy and processor placement. **CPU (Central Processing Unit)** is the processor executing the radio work. A **governor** chooses its frequency policy. **Real-time** means meeting deadlines, not merely achieving high average throughput. **Affinity**, or core pinning, restricts where a process can run. `taskset` controls that allowed CPU set.

**Why.** A weak 68 **W (watt)** charging path through **USB-C**, the reversible USB connector format, once held every laptop core at 400 MHz despite a performance policy. Watts measure power; the connector shape does not establish its available power. The gNB produced thousands of late-timestamp warnings; the software UE overran RX and filled its write queue. The full-power 130 W charger appropriate to that laptop was the remedy. Those wattages describe that fault, not a minimum specification for every host.

**Before you start.** Retain Chapter 2's host checks. Confirm the selected CPU IDs exist and are available. One deployed shared host pinned its gNB to CPUs 8–15 while placing cluster work on 0–7 and 16–19. That site-specific allocation is evidence of separation, not a universal command for an eight-thread laptop.

**Steps.**

1. Inspect the host's actual topology and clocks, then request its performance policy:

```bash
# on the RAN host; no radio access
lscpu -e=CPU,CORE,SOCKET,ONLINE
awk '/^Cpus_allowed_list/ {print}' /proc/self/status
awk '{s+=$1; n++} END{if(n) print s/n/1000 " MHz average"}' \
  /sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq
powerprofilesctl set performance
```

You should see:

```text
The host's CPU/CORE/SOCKET/ONLINE rows, Cpus_allowed_list, and a current-clock average in MHz.
The successful performance-policy command normally produces no output.
```

These are fields to inspect. An idle low clock is not itself failure: the launcher's load test is the relevant check. If `powerprofilesctl` is unavailable, the kit falls back to writing `performance` to available `scaling_governor` files with `sudo tee`. Confirm the host's policy mechanism before applying that fallback.

2. Set `GNB_CPUS` in `~/lab.env` to a reviewed allowed set if sharing the host. `taskset -c "$GNB_CPUS"` prefixes the launch command in section 6.11. This constrains inherited affinity; it does not reserve those cores against other processes or override OAI threads that explicitly change their own affinity. Check observed thread placement before claiming isolation.

**Check.** The kit's pre-flight deliberately loads CPU 2 for two seconds, reads its clock after one second and requires at least 1500 MHz. That threshold is the script's heuristic, not proof of sustained deadline performance. Require the load check and a running cell without repeated late timestamps. A real retained warning, after removing terminal colour escapes, is:

```text
[HW]     Timestamp error: Requested timestamp 10919607146 is in the past.
```

This comes from the local capture `run_20260928_232744/gnb_1.log`; the historical filename identifies evidence, not a date to copy into a new run. A timestamp warning means a requested radio time has already passed. It does not alone diagnose the charger.

**If it goes wrong.** 400 MHz under load → check the full-power supply and charging dock first. Adequate clocks but late samples → inspect contention, affinity, thermal throttling, transport and driver behaviour. On a machine without CPU 2 or readable frequency files, the kit's probe is not an adequate check; review that code for the host rather than accepting a skipped test as a pass.

> **With an AI agent.** Allow read-only host inspection and log analysis, without scheduling changes on a live cell.
>
> ```text
> Compare CPU topology, allowed affinity, load clock and late-timestamp
> evidence. Propose a core allocation that fits this host. Do not change
> scheduling, power policy, radio settings or services. Show why the actual
> deadline gate, not the performance-policy label, must decide acceptance.
> ```

## 6.11 Install the launcher and start the cell once

**What we are doing.** Use a reviewed launcher to perform pre-flight checks, preserve logs/captures and supervise the modem. A **watchdog** monitors liveness and restarts a failed or stalled process. A **pcap (packet capture)** records network packets. **Loopback**, interface `lo` and address `127.0.0.1`, is a host's connection to itself. Capturing MAC packets there is separate from transporting radio samples over USB.

**Why.** A gNB process can remain alive after its scheduler stops. A watchdog that checks only its process ID misses that failure. The kit watches scheduler log activity too. Conversely, an automatic restart cannot repair an overloaded USB supply or authorise new transmissions. Its repeated restarts are evidence to investigate.

**Before you start.** All preceding gates pass. Chapter 4's simulator processes have stopped. The core operator has checked for attached UEs and agreed this test window. **IMSI (International Mobile Subscriber Identity)** identifies a subscriber; no real IMSI, key or phone number belongs in shared evidence. Do not restart the **SMF (Session Management Function)**, the core session manager, or AMF to make a prettier startup transcript. Chapter 3 explains the disruption and restart-order dependencies.

![Figure 6-3: RAN host software and hardware stack](images/diagrams/ch06-host-stack.svg)

*Figure 6-3: OAI owns the protocol and waveform processing, the family module owns the sample API, and the radio owns conversion and RF timing. N2/N3 and packet captures are separate from sample transport.*

### 6.11.1 Read `5g-up.sh` in execution order

The following is a complete walkthrough of the functional blocks in `ran/scripts/5g-up.sh`. It groups adjacent lines by their effect; read the source beside it. Variable names inside excerpts belong to the script, not additional reader-maintained lab settings.

1. `set -u` rejects unset variables. The script does not globally enable `set -e`, so some failed commands can continue; this matters for quiet capture failures. It looks for enrolled-site settings under `/etc/netlabs5g`, then sources readable `local.env` and `site.env`. These trusted files can override inherited values. The book's ordinary LAN host is not an enrolled site; do not mix the two workflows accidentally.
2. It reads `~/.config/netlabs5g/5g-up.env` as simple uppercase assignments. Existing environment/site values win; it expands leading `~` and literal `$HOME`, rather than executing arbitrary shell text from that file. `$OAI_BUILD` exported by `lab.env` therefore wins over a personal build selection. `GNB_CONF` defaults to the rendered config under `$KIT/rendered/$SITE/ran/`.
3. It assembles known board serials, including gNB entries from `ran/bladerf/boards.json`, and excludes registry roles `faulty` and `ue`. Pass `--serial "$SDR_SERIAL"` explicitly on this chapter's bladeRF path. Discovery ordering is not a reliable role assignment for a new lab. The launcher defaults to LAN and uses the WireGuard repair branch only when you select that transport.
4. It sets capture directory `~/captures`, expected bladeRF FPGA `0.16.0`, and parser defaults: PLMN 001/01, TX attenuation 0, backoff 27, RX gain 40, captures on, watchdog on, simulator off. Exported lab settings override the default gains. The launch command passes the reviewed settings explicitly.
5. The option parser consumes the options in Table 6-10. The renderer sets the identity in `$GNB_CONF`. On enrolled sites the environment comes from enrolment. The display reports the site, carrier, PLMN and PCI from the environment. It is not a measured readback and can be stale after a retune.
6. The optional E2 argument block scans for `near_ric_ip_addr` in the binary and chooses a service-model directory; Chapter 6's E2-disabled build avoids that branch. The adapted non-bladeRF copy below removes it explicitly.
7. It refuses a second manual start if `netlabs5g-gnb` is active. For root it makes its `sudo` wrapper execute directly. Otherwise it checks sudo permission, obtains a credential ticket when needed, and refreshes that ticket every 60 seconds. This fixed the real failure where a watchdog restart waited at an expired password prompt with the cell off air. File readability and executable existence are checked next.
8. The power block warns when the available AC status reports offline, loads CPU 2, reads its clock, waits only for that load process, and refuses below 1500 MHz. Waiting for every background process would also wait forever for the sudo-refresh loop; the explicit `wait "$BURN"` avoids that. It then selects performance policy or writes the governor fallback.
9. With `TRANSPORT=wireguard`, failed ping to the configured core peer causes a `wg-quick` service restart and up to fifteen retry iterations. With `lan`, that block is skipped. A successful peer ping proves only transport reachability, not NG Setup. Do not rely on this block as the LAN connectivity gate from Chapter 2.
10. With `--rfsim`, the radio arguments become `--rfsim`. Otherwise the original script runs `bladeRF-cli -p`, filters known bad/UE roles, chooses or verifies a serial, and opens it for the expected FPGA version. It then sets indexed RU arguments. This block is **bladeRF-specific**, regardless of what `liboai_device.so` points to. Never run the unmodified script for UHD/Lime and assume it will select that radio.
11. The “clean slate” block sends SIGINT, waits two seconds, then SIGKILL to **all** processes named `nr-softmodem` on this host. **SIGINT**, **SIGTERM** and **SIGKILL** are interrupt, termination-request and uncatchable-stop signals. This is not process ownership isolation. Run one gNB per host under this launcher; it is unsuitable for co-located independent gNB processes without a separately reviewed change.
12. It creates `~/captures/run_` plus a timestamp. Captures remain in that directory across watchdog restarts. Its real capture lines are:

    ```bash
    # on the RAN host; source excerpts for review
    sudo dumpcap -q -i lo -f "udp port 9999" -F pcap -w - > "$RUN/gnb_mac.pcap" 2>/dev/null & CAP_PIDS+=($!)
    sudo dumpcap -q -i "$CAP_IF" -f "sctp port 38412 or udp port 2152" -F pcap -w - > "$RUN/n2n3.pcap" 2>/dev/null & CAP_PIDS+=($!)
    ```

    **dumpcap** is the packet-capture program. `-i` selects an interface; `-f` is the capture filter; `-F pcap` selects classic pcap format; `-w -` writes to standard output, redirected by the user's shell. Thus the log files can remain owned by the user even though packet access uses `sudo`. UDP 9999 is the local MAC export; SCTP 38412 and UDP 2152 are N2/N3. The interface must be `$RAN_IF` on the direct LAN. The book uses `RAN_CAPTURE_IF`, which defaults to the discovered `RAN_IF` in lab.env.
13. `stop_all()` stops all named gNB processes, then all named `dumpcap` processes, removes any temporary local-root desktop permission and prints the evidence directory. A `trap` invokes it for interrupt/termination. This broad capture stop can affect unrelated captures; do not share the host with an independent operator's dumpcap session during this test. `CAP_PIDS` is collected, but the current cleanup uses `pkill`, not those individual PIDs.
14. Scope handling checks the required library. `--scope` needs a desktop `DISPLAY`, supplies its X authorisation to the root gNB and may temporarily grant local-root display access with `xhost`. A **PHY scope** is a window showing physical-layer signals/metrics. Closing it does not stop the gNB. `--scope-record` checks `libimscope_record.so`, creates the run's `imscope-dump` directory and links it into the build directory. It needs a writable link location. Its banner states a 1-GB per-run recording limit; do not confuse that with a general pcap/log size limit.
15. `start_gnb()` increments restart number `N`, creates `gnb_N.log`, resets watchdog state, changes into the build directory and executes the modem. The essential real invocation is:

    ```bash
    # on the RAN host; source excerpt for review
    ./nr-softmodem -O "$CONF" "${RF_ARGS[@]}" \
      --L1s.[0].tx_amp_backoff_dB "$BACKOFF" \
      --opt.type wireshark --opt.ip 127.0.0.1
    ```

    Actual source also expands its reviewed privilege, E2 and scope arrays. `-O` selects configuration. The indexed L1 option overrides digital backoff. `--opt.type wireshark` exports MAC packets to the local capture path; it does not open a Wireshark GUI. `start_gnb()` waits up to sixty one-second iterations for `RU 0 RF started`, breaking early on `Assert` or `Exiting`, and checks for `NGSetupResponse`. The “gNB #1 on air” banner is script output conditional on that response; it is not proof that another receiver decoded the waveform.
16. `scan_log()` reads only new log data, capped to the last 2 MB of a large increment, strips NULs, and extracts `Frame.Slot`, `Received NGSetupResponse` and `Received SCTP SHUTDOWN EVENT`. A new scheduler marker refreshes `LAST_ADV`; an NG response marks the AMF up, while shutdown marks loss. It does not compare numeric frame values: section 6.12 does that independently. Its comments explicitly distinguish OAI's own reconnect activity from loss.
17. `gnb_ok()` fails when the named process is absent, no scheduler marker has arrived for 15 seconds, a lost AMF remains lost for 90 seconds, or the initial NG Setup is absent after 120 seconds. It also detects a log flood: default threshold 100 KB/s sustained across twelve five-second checks, or more than 10 MB per increment across two checks. `flood_line()` extracts a common repeated line for the restart reason. These are supervision heuristics, not radio-quality metrics.
18. The main loop checks every five seconds. With watchdog enabled, a failure kills the modem, waits two seconds and calls `start_gnb()` again while preserving old logs. With `--no-watchdog`, a detected failure calls `stop_all 1`; the option disables restarts, not monitoring. Every minute the script reports accumulated RRC connections and the latest UE status excerpt. A stored count of prior connections is not evidence of a currently attached UE.

![Figure 6-4: Launcher pre-flight, evidence and watchdog flow](images/diagrams/ch06-launch-flow.svg)

*Figure 6-4: Startup and supervision have separate gates. Restarting on a missing scheduler marker preserves evidence but cannot diagnose the physical cause.*

Table 6-10: Every user option parsed by this kit launcher.

| Option | Effect and constraint |
|---|---|
| `--plmn` | Accepts the legacy 001/01 flag. Set the PLMN in lab.env and render the file to change the cell identity. |
| `--tx-att` | Overrides RU TX setting; attenuation semantics on bladeRF/UHD, backend-specific on Lime. |
| `--backoff` | Overrides L1 digital amplitude backoff, in dB. |
| `--rxgain` | Overrides RU `max_rxgain`, before the configured RX attenuation/correction. |
| `--no-pcap` | Disables both packet captures; logs remain. |
| `--no-watchdog` | Stops after a monitored failure rather than restarting. |
| `--serial` | Selects the bladeRF in the original; selects a UHD serial in the chapter adaptation. Rejected for Lime, whose backend ignores serial selection. |
| `--check` | Prints the resolved configuration, build directory, site, serial and transport, then exits. |
| `--rfsim` | Selects the sample simulator and skips physical-radio pre-flight. It does not prove radio operation. |
| `--scope` | Opens imscope when its plugin and a local desktop session exist. |
| `--scope-record` | Records physical-layer snapshots when its recording plugin exists. The last scope option wins if both are given. |
| `-h`, `--help` | Prints the script's opening help excerpt and exits. It is not a hardware probe. |

The parser expects a following value for value-taking options and rejects unknown options. Avoid incomplete flags. Internal environment overrides such as capture paths, flood thresholds and expected FPGA version exist in source, but are not additional tuning instructions here.

### 6.11.2 Prepare the appropriate executable copy

**Steps.**

1. For bladeRF 1 x40, install links to the original scripts. These commands refuse to replace an existing launcher; inspect it if already installed:

   ```bash
   # on the RAN host; installation only, no modem starts
   mkdir -p "$HOME/.local/bin"
   test ! -e "$HOME/.local/bin/5g-up" &&
     test ! -L "$HOME/.local/bin/5g-up" &&
     ln -s "$KIT/ran/scripts/5g-up.sh" "$HOME/.local/bin/5g-up"
   test ! -e "$HOME/.local/bin/5g-down" &&
     test ! -L "$HOME/.local/bin/5g-down" &&
     ln -s "$KIT/ran/scripts/5g-down.sh" "$HOME/.local/bin/5g-down"
   export PATH="$HOME/.local/bin:$PATH"
   bash -n "$HOME/.local/bin/5g-up" && bash -n "$HOME/.local/bin/5g-down" &&
     bash "$HOME/.local/bin/5g-up" --check &&
     printf 'PASS: launcher syntax checked\n'
   ```

   You should see:

   ```text
   PASS: launcher syntax checked
   ```

   Existing correct links from earlier work need not be recreated. `bash -n` checks shell syntax, not hardware or core behaviour. Do not use the x40 version gate for a micro until that model's images and required gate are reviewed. A micro can use the direct modem command from `start_gnb()` with its reviewed RU configuration, but the kit's x40 provisioner and launcher gate are not a validated micro commissioning workflow.

2. For USRP or experimental Lime, prepare a reviewable adaptation instead:

   ```bash
   # on the RAN host; file generation only
   python3 "$KIT/book/tools/ch06-launcher.py" "$KIT/rendered/$SITE/ch06-launcher"
   bash -n "$KIT/rendered/$SITE/ch06-launcher/scripts/5g-up.sh"
   bash -n "$KIT/rendered/$SITE/ch06-launcher/scripts/5g-down.sh"
   diff -u "$KIT/ran/scripts/5g-up.sh" \
     "$KIT/rendered/$SITE/ch06-launcher/scripts/5g-up.sh"
   ```

   You should see:

   ```text
   PASS: launcher copies prepared; review and bash -n required; nothing started
   ```

   The diff must show only the chapter adaptation. `ch06-launcher.py` refuses an existing output directory and changed source anchors. It removes historical known-board selection, replaces block 3 with UHD/Lime argument construction, removes optional E2 setup, uses the endpoint from lab.env, requires the explicit capture-interface bridge and displays the variable carrier frequency. It replaces the bladeRF-specific gain banner with a driver-units description. It copies `5g-down.sh` unchanged, retaining a `scripts/5g-up.sh` path the stop pattern recognises. It does not probe hardware or execute either copy. It preserves the broad process-stop and capture limitations described above.

   Its two edit functions are deliberately narrow. `replace_region()` requires one start comment and one end anchor, then replaces only the region between them. `replace_line()` requires exactly one assignment matching its pattern; a function returns the replacement string literally, avoiding regular-expression escape processing. The main function requires a UHD/Lime family, reads the kit launcher, performs those bounded replacements and checks there is exactly one bladeRF gain-banner expression to replace. Only after constructing the candidate does it create a new mode-700 directory and its `scripts` child, write the two scripts and mark them executable for the owner. A generation failure is a failed gate; do not install a partial output directory. Preserve it for inspection and generate a corrected copy under a fresh name.

   For UHD the new block supplies `SDR_ADDRS`, defaulting to `serial=$SDR_SERIAL`; `--serial` explicitly replaces that with a serial-only selector. For Lime it rejects `--serial`, requires a readable `$LIME_RF_CONFIG` and passes `--rf-config-file`. Both retain indexed RU settings. Hardware/image/clock readiness must be checked manually in sections 6.3–6.5 because this adaptation removes the bladeRF-only version probe; it does not invent corresponding automatic UHD/Lime checks.

   After review, install the adapted links. Inspect existing links instead of replacing them automatically:

   ```bash
   # on the RAN host; installation only
   mkdir -p "$HOME/.local/bin"
   test ! -e "$HOME/.local/bin/5g-up" &&
     test ! -L "$HOME/.local/bin/5g-up" &&
     ln -s "$KIT/rendered/$SITE/ch06-launcher/scripts/5g-up.sh" "$HOME/.local/bin/5g-up"
   test ! -e "$HOME/.local/bin/5g-down" &&
     test ! -L "$HOME/.local/bin/5g-down" &&
     ln -s "$KIT/rendered/$SITE/ch06-launcher/scripts/5g-down.sh" "$HOME/.local/bin/5g-down"
   export PATH="$HOME/.local/bin:$PATH"
   readlink "$HOME/.local/bin/5g-up"
   readlink "$HOME/.local/bin/5g-down"
   ```

   You should see:

   ```text
   Two links into the chosen site's ch06-launcher/scripts directory: 5g-up.sh and 5g-down.sh.
   ```

   This describes the expected target paths; their prefix is your `$KIT/rendered/$SITE`. A failed refusal check means inspect the existing installation before continuing. Keep this generated directory until the cell stops; a later top-level render can remove it. Move reviewed copies outside `rendered/` before adopting them for routine operation, retaining the `scripts/5g-up.sh` path shape or reviewing the stop pattern. Do not replace a running launcher's files.

3. Recheck the selected configuration, library, human test window and RF wiring. For the initial bladeRF run use explicit options and the LAN capture mapping:

   ```bash
   # on the RAN host; HUMAN START: transmitter begins here
   source ~/lab.env
   taskset -c "$GNB_CPUS" "$HOME/.local/bin/5g-up" \
       --plmn 00101 --serial "$SDR_SERIAL" \
       --tx-att "$TX_ATT" --backoff "$TX_BACKOFF_DB" --rxgain "$RX_GAIN"
   ```

   You should see successful CPU/transport/board checks, the capture directory, and eventually a banner containing:

   ```text
   gNB #1 on air:
   AMF connected
   ```

   These are literal substrings of the launcher's formatted banner, not a captured full line. The native banner's frequency text can be stale after retuning; require the actual configuration/driver/probe checks. For UHD use the reviewed adapted launcher and the same command, omitting `--serial` when retaining a complete `$SDR_ADDRS` string is necessary. For a separately repaired and commissioned Lime backend omit `--serial` entirely; the supplied source has not passed that prerequisite. Stop immediately on image, clock, calibration, timing or power errors. Neither other family requires a bladeRF to be present.

### 6.11.3 Stop the watchdog before its modem

`ran/scripts/5g-down.sh` begins with the `UP` regular expression matching the accepted launcher path shapes: `oai-config/5g-up.sh`, `bin/5g-up` or `scripts/5g-up.sh`, preceded by Bash. A **regular expression** describes a text-matching pattern. This avoids matching an editor or a shell merely mentioning the filename. When already root, its `sudo()` function runs commands directly; `say()` prints the coloured status prefix. There is no global `set -e` in this stop script either.

It first stops an active `netlabs5g-gnb` service. That stops the current run but does not disable future boot autostart. It then matches the launcher command pattern, sends SIGINT, waits up to ten one-second checks and escalates to SIGTERM. Only after stopping the watchdog does it interrupt `nr-softmodem`, wait up to eight checks and use SIGKILL if still present. It interrupts dumpcap, waits one second, and reports remaining processes or the evidence location. Those loops test the process names again on each iteration and stop waiting early when the process disappears. Killing the gNB first while leaving the watchdog alive would make the cell restart.

```bash
# on the RAN host; human-approved end of test
"$HOME/.local/bin/5g-down"
pgrep -ax nr-softmodem
pgrep -af '[b]ash .*5g-up'
```

You should see:

```text
network stopped (logs and pcaps are in the latest ~/captures/run_* folder)
```

That is the script's success text after its coloured prefix; intermediate stop messages depend on what was running. The two process queries must then show no modem/launcher rows. Also confirm the independent receiver no longer sees your continuing SSB, allowing for the receiver's retained display/capture. A zero process list does not describe a separate radio host.

**Check.** Launcher syntax and pre-flight must pass, followed by all three evidence gates in section 6.12. Check the newest run's capture headers without printing packet contents:

```bash
# on the RAN host; file reading only, while captures are enabled
python3 - <<'PYCODE'
from pathlib import Path
runs = list((Path.home() / 'captures').glob('run_*'))
if not runs:
    raise SystemExit('STOP: no capture directory')
run = max(runs, key=lambda p: p.stat().st_mtime_ns)
for name in ('gnb_mac.pcap', 'n2n3.pcap'):
    p = run / name
    if not p.is_file() or p.stat().st_size < 24:
        raise SystemExit('STOP: capture missing or truncated: ' + name)
    with p.open('rb') as f:
        magic = f.read(4)
    if magic not in (bytes.fromhex('d4c3b2a1'), bytes.fromhex('a1b2c3d4')):
        raise SystemExit('STOP: expected microsecond classic pcap: ' + name)
    print('PASS:', name, 'classic pcap header; packet bytes=', p.stat().st_size - 24)
PYCODE
```

You should see:

```text
Two PASS rows: gnb_mac.pcap and n2n3.pcap, each with a valid classic pcap header and its packet-byte count.
```

This describes variable-size output. More than zero packet bytes are required when relevant traffic has occurred; a 24-byte header alone is not a traffic capture. Confirm growth during the test. Because capture errors are redirected away, the banner alone cannot prove capture success. Retain classic pcap format: fault M4 came from parsing nanosecond timestamps as microseconds.

**If it goes wrong.** Repeated `gnb_N.log` files → inspect the first error and watchdog reason. A 15-second restart can mean missing scheduler log output, not necessarily absent RF. No capture packets → check dumpcap permission/interface/export flags rather than restarting the core. `5g-down` misses a renamed launcher → interrupt that foreground launcher directly, then verify its watchdog is gone before stopping the modem. Do not enable boot autostart until the manually attended gates pass.

> **With an AI agent.** Give it the source/adaptation diff and sanitised output. Allow file preparation, syntax checks and log inspection; hardware operation remains human-controlled.
>
> ```text
> Review 5g-up/5g-down and this family adaptation line by line. Show which
> checks are automatic, which remain manual, and which processes cleanup
> can affect. Do not execute the launcher, stop services, open radios or
> contact the live AMF. Return the exact human launch/stop commands and the
> three required evidence gates. Keep previous run files unchanged.
> ```

## 6.12 Require core setup, scheduler progress and an observed SSB

**What we are doing.** We are proving three independent boundaries. The host joined the AMF; its scheduler continues working; another receiver sees the intended synchronisation signal. None alone proves a UE data session.

**Why.** The genuine gNB log in local capture `run_20260929_173826/gnb_1.log` contains, with colour escapes removed:

```text
[GNB_APP] SDAP layer is enabled
[NGAP]   Received NGSetupResponse from AMF
[HW]     BLADERF: Initializing device done
[PHY]    RU 0 RF started cpu_meas_enabled 0
[NR_MAC] Frame.Slot 128.0
```

These are actual lines, not predicted startup output. NG Setup appeared before RF start in that run. The order is a useful warning: core connectivity cannot be taken as proof of an emitted waveform. The same log then contains:

```text
[NR_MAC] Frame.Slot 256.0
[NR_MAC] Frame.Slot 384.0
```

Those later values show progress in that retained run. Require progress in your current run too. Frame numbers wrap, so compare progression rather than requiring an indefinitely increasing absolute number.

**Before you start.** The human has started the reviewed cell. Use a second bladeRF for the supplied probe, selected by `$UE_SDR_SERIAL`. Never open `$SDR_SERIAL` with the probe. `tools/ssb_probe.py` is specifically a bladeRF acquisition utility plus NumPy analysis, not a universal UHD/Lime capture frontend. **NumPy** is its numerical Python library. A different receive radio requires a reviewed capture-format conversion, not just changing its selector; section 5.10.3 explains that hand-off. Add or retain `SURVEY_GAIN` and `SURVEY_TUNE_HZ` in `~/lab.env` from Chapter 5. The defaults below apply to this demonstrated n1 receive arrangement, not a different cell geometry.

**Steps.**

1. Open the newest run's gNB log privately. For example, this command selects by modification time and prints only readiness/scheduler markers from a bounded tail:

   ```bash
   # on the RAN host; log reading only
   python3 - <<'PY'
   from pathlib import Path
   import re
   paths = list((Path.home() / 'captures').glob('run_*/gnb_*.log'))
   if not paths:
       raise SystemExit('STOP: no gNB log')
   p = max(paths, key=lambda f: f.stat().st_mtime_ns)
   with p.open('rb') as f:
       f.seek(max(0, p.stat().st_size - 200000))
       text = f.read().decode(errors='replace')
   text = re.sub(r'\x1b\[[0-9;]*m', '', text)
   for line in text.splitlines():
       if any(x in line for x in ('Received NGSetupResponse', 'RU 0 RF started', 'Frame.Slot')):
           print(line)
   PY
   ```

   You should see:

   ```text
   Readiness markers still within the bounded tail, plus Frame.Slot entries whose numeric values change between observations.
   ```

   This is the current-run criterion. Startup markers may have aged out; search the beginning of the same retained log for NG Setup and RF start rather than restarting to recreate them. Read twice several seconds apart and require changed frame/slot values. Check that a later SCTP shutdown has not superseded an old response. A cached successful line is not current connectivity.

2. Capture the signal on the separate idle receive board:

   ```bash
   # on the RAN host; second bladeRF only, receive operation
   test "$UE_SDR_SERIAL" != "$SDR_SERIAL" || exit 1
   : "${SURVEY_GAIN:=30}"
   : "${SURVEY_TUNE_HZ:=$((DL_FREQ_HZ + 2350000))}"
   export SURVEY_GAIN SURVEY_TUNE_HZ
   umask 077
   mkdir "$HOME/ch06-ssb-check" || exit 1
   python3 "$KIT/tools/ssb_probe.py" capture \
     --device "*:serial=$UE_SDR_SERIAL" --ssb "$((SSB_ARFCN * 5000))" \
     --fc "$SURVEY_TUNE_HZ" --fs "$SAMPLE_RATE" --bw 14000000 \
     --gain "$SURVEY_GAIN" --ms 130 --out "$HOME/ch06-ssb-check/ssb.bin" &&
   python3 "$KIT/tools/ssb_probe.py" analyse "$HOME/ch06-ssb-check/ssb.bin" \
     --fc "$SURVEY_TUNE_HZ" --fs "$SAMPLE_RATE" \
     --band "$NR_BAND" --ssb "$((SSB_ARFCN * 5000))" --gnb-centre "$DL_FREQ_HZ" --nrb "$N_PRB"
   ```

   You should see:

   ```text
   A complete 130 ms capture: 1,996,800 complex samples at 15.36 Msps, or 7,987,200 sample-file bytes.
   Capture level statistics without clipping, then SSB frequency/raster, PCI, repeated bursts and PBCH DMRS correlation.
   ```

   These are field and size criteria, not invented measurement values. Gain 30 is a conservative receiver starting point, not a reproduction of the historical gain-45 measurement below. Lower it if clipping is reported; choose it from Chapter 5's headroom check. The 2.35-MHz receive offset separates the receiver's own DC tone from the gNB centre. It changes only the independent receiver's tuning, not the cell. The `SSB_ARFCN × 5000` conversion applies only to the below-3-GHz ARFCN segment used here; it is not a general conversion for every band.

   The fresh directory is essential: the probe deletes an existing sample file of the same name. If the directory already exists, preserve it and choose another run directory before capturing. After retuning, update any persisted `SURVEY_TUNE_HZ` too; a default assignment with `:=` deliberately preserves an existing value. The 14 MHz filter is the probe's supplied default made explicit, not a change to the gNB's 10 MHz nominal channel.

   The probe's `capture` operation uses bladeRF-cli to record signed sample pairs and a metadata sidecar. `scan` searches supported raster points; `analyse` examines the chosen SSB. Its source limits analysis to supported 15-kHz Case-A bands and suitable sample rates. **PSS (Primary Synchronisation Signal)** and **SSS (Secondary Synchronisation Signal)** identify synchronisation and PCI components. Its SNR uses the SSB's guard subcarriers as a noise estimate; it is not a calibrated spectrum-analyser reading.

   Real retained output in `n1_probe_0928_1008_phone_2165.txt` includes:

   ```text
   [gain 45]   SSB 2164.850000 MHz = GSCN 5411 (on the band n1 raster), 2.350 MHz below the capture centre 2167.200 MHz
   [gain 45]   PCI           0  (NID1 0, NID2 0; SSS best/second 3.0x)
   [gain 45]   SNR           0.9 dB  (per SSB -0.4 to 1.9 dB, 6 SSBs)
   [gain 45]   Freq offset   +497 Hz  (+0.229 ppm), gNB relative to this board
   [gain 45]   PBCH DMRS     0.41  (SSB index [0], half-frame [0], period 20 ms)
   ```

   These values establish what that capture observed, not minimum required SNR/correlation or a promised result. **ppm (parts per million)** expresses fractional frequency error. The offset is gNB oscillator error relative to the receive board; it does not identify which oscillator is correct. PBCH DMRS correlation is not a decoded **MIB (Master Information Block)** and does not prove SIB1 decoding. Those are Chapter 7's gates.

3. Keep the attended cell running beyond the roughly eight-minute failure interval in the fault history, then repeat the marker and receive checks after warm-up. Inspect kernel USB messages and new watchdog logs. An appropriate commissioning interval depends on your intended duty and hardware; no duration here establishes a manufacturer's continuous-duty rating. Preserve this observation as a new run. Do not edit a prior results file to add a later success.

   For the optional scope, add `--scope` to the reviewed launch command in a local desktop terminal. OAI loads `libimscope.so`, built with `ENABLE_IMSCOPE=ON`, and opens the **imscope** window. Recording also needs `ENABLE_IMSCOPE_RECORD=ON`. In the gNB window, **Time domain samples** shows receiver samples. In **PUSCH SLOT IQ**, set **Select plot type** to **Scatter** to see compensated uplink samples with I on the horizontal axis and Q on the vertical axis. **PUSCH LLRs** shows decoder soft-bit values by index. PUSCH is the Physical Uplink Shared Channel. An LLR, or log-likelihood ratio, expresses confidence in a bit value. Use **Unfreeze** if a panel is holding an old trace. During an approved Chapter 7 or 8 uplink test, look for fresh PUSCH samples as the UE transmits. Use the log and receiver gates below to verify the cell. Stop the gNB separately with `5g-down` after closing the window.

   > **Not verified in our lab:** Check the scope panels against the running OAI build and correlate a fresh uplink trace with an active test UE.

**Check.** Pass only with current NG Setup, advancing frame/slot values, and an SSB on the expected raster/PCI observed independently without receiver clipping. Save the settings, build identity, log/capture paths and observations privately. Confirm a final human stop with `5g-down`. A phone displaying bars, an AMF pod being ready, or a process existing does not replace these gates.

**If it goes wrong.** NG response absent → inspect N2 routing, SCTP, PLMN/TAC and AMF readiness using Chapters 2–3. Frames stop while process remains → preserve the log and investigate host/driver timing. No SSB → check selected radio, RF port, frequency/raster and receiver tuning. SSB present but SIB1 later fails → revisit interference across the complete allocation, not only the centre tone. In our lower-carrier case, external signals occupied 2110–2159 MHz at 7–21 dB above the measured floor, burying the SIB1 allocation; moving to the surveyed upper carrier resolved that mechanism. Your site needs its own survey.

> **With an AI agent.** Give sanitised markers and a copied probe analysis, with permission to read retained evidence only.
>
> ```text
> Decide separately whether NG Setup is current, Frame.Slot advances and
> the second receiver sees the configured on-raster SSB/PCI without clipping.
> Quote actual evidence and state missing gates. Do not claim registration,
> SIB1 decoding or user data from these observations. Do not restart the
> core, transmit, probe the gNB board or edit sealed evidence files.
> ```
>
> The human verifies the radio identity and signal before accepting “cell on air”.

## 6.13 Run the same gNB three ways: simulated twin, cabled bench, over the air

**What we are doing.** We are running the physical gNB's own configuration in all three test modes:

- **Simulated.** The configuration runs in OAI's RF simulator, with nothing radiated.
- **Cabled (conducted).** The real radio runs, but its RF ports are joined to a second SDR by coax through attenuators, so nothing is deliberately radiated.
- **Over the air.** Antennas, as sections 6.6–6.12 already did.

The commands stay the same between modes, apart from a few flags and gains. Table 6-11 lists every difference.

Table 6-11: The physical gNB in the three test modes.

| Mode | What you need | What changes | Proves | Does not prove |
|---|---|---|---|---|
| Simulated: rfsim twin | the RAN host, Chapter 4's build, the Chapter 4 software UE configuration | `ch06-adapt-reference.py --mode rfsim "$GNB_CONF" ...` gives test IDs and an rfsimulator block; start with `--rfsim`; the UE uses `--rfsim` instead of `--usrp-args` | that this exact cell configuration starts without assertions, broadcasts a decodable SIB1, completes random access and reaches the core; that the UE flags match | anything about the radio, USB, clocks, gains, antennas or interference |
| Cabled | the gNB SDR, a second SDR for the software UE (Chapter 7), coax, 60–70 dB of fixed attenuation per direction, 50-ohm loads | the normal launcher (section 6.11) with the cabled gains `CABLED_TX_ATT`/`CABLED_RX_GAIN`; no antennas | the real waveform, sample streaming, clocks, our radio patches and the gain plan, at a known path loss | propagation, interference from the outside world, phones (they have no RF connector: use a shield box, Chapter 8) |
| Over the air | authorisation, the Chapter 5 survey, band-correct antennas | the launcher with the over-the-air gains `TX_ATT`/`RX_GAIN` | coverage, real interference, real phones | nothing beyond the place and time you measured |

**Why.**

- **The simulator catches configuration faults.** Many of our faults were configuration faults that the radio only revealed after a long debugging session: the CORESET#0 assertion (R13), the two-PLMN F1 failure (R14), and the SSB and offset arithmetic. The rfsim twin finds the same faults in a minute, and nothing transmits.
- **The cabled bench catches radio faults.** It shows the radio faults (clocks, USB, gains, the UE patches) at a path loss you calculated, so a failure cannot be blamed on "the air".
- **Over the air is then easier to read.** You start it already knowing that the cell and the radio work, so any new failure belongs to the air.

### 6.13.1 Run your rendered configuration as an rfsim twin

**What we are doing.** We are copying `$GNB_CONF` into a **twin**, a configuration identical in every radio parameter, and running it with the RF simulator against the live core. The twin has three changes:

- the test gNB ID `$RFSIM_GNB_ID` and cell ID `$RFSIM_NR_CELL_ID`, so the core never confuses it with the real cell;
- no radio selector;
- an `rfsimulator` block in the **list form** this OAI reads.

The tool is [`book/tools/ch06-adapt-reference.py`](tools/ch06-adapt-reference.py). It replaces only identities and addresses, never the radio grid. Then it prints and checks the grid:

- band and duplex;
- point A, centre and SSB;
- the `k_SSB` and `offsetToPointA` OAI will derive;
- whether the centre is on the channel raster;
- the TDD pattern, if any;
- which PRACH table the index is read from.

**Why.**

- **The twin runs the file you will transmit with.** A twin made from `$GNB_CONF` itself, not from a separate simulator file, is the closest you can get to that file without a radio.
- **It needs the list form.** Many older OAI configurations, including OAI's own `gnb.sa.band78.fr1.106PRB.usrpb210.conf`, write `rfsimulator : { ... };`. This OAI reads the parameters as a list, `rfsimulator = ( { ... } );` (`radio/rfsimulator/simulator.cpp`, around line 539). The source does contain a fallback for the older group form, but in our runs it did not take effect: a gNB given the group form started as a **client** that kept trying to connect to 127.0.0.1:4043. The likely reason is that the list reader accepts the group itself as a list of its settings, so the fallback never runs and the defaults apply. Either way, use the list form and pass the server option explicitly. The tool rewrites the block, and the start command below also passes `'--rfsimulator.[0].serveraddr' server`.

**Before you start.**

- Section 6.8 rendered `$GNB_CONF`.
- Chapter 4's simulator pair works.
- **The physical gNB is stopped.** Both bind the GTP-U port 2152 on the RAN host.
- Follow the live-core etiquette of Chapter 0: the twin joins the AMF as a second gNB with its own ID. Check that nobody is mid-experiment.

**Steps.**

1. Make the twin:

   ```bash
   # on the RAN host
   source ~/lab.env
   mkdir -p -m 700 "$HOME/ch06-twin"
   python3 "$KIT/book/tools/ch06-adapt-reference.py" --mode rfsim "$GNB_CONF" "$HOME/ch06-twin/gnb.conf"
   ```

   You should see the following. These are the real lines for the book's n1 cell:

   ```text
   wrote /home/labuser/ch06-twin/gnb.conf (mode 0o600) from gnb.conf, mode rfsim
     note: tx_amp_backoff_dB removed (core pinning / O-RU level settings do not apply to rfsim)
     note: rfsimulator block rewritten in the list form this OAI reads (server on TCP 4043)
     band n1 (FDD), 52 PRB x 15 kHz = 9.36 MHz grid
     point A 2160.1700 MHz (432034); centre 2164.8500 MHz; SSB 2164.8500 MHz (432970) at 15 kHz
     OAI will derive k_SSB = 0, offsetToPointA = 16
     centre on the n1 channel raster: NO (works in OAI, not standards-compliant)
     PRACH configuration index 98 is read from TS 38.211 Table 6.3.3.2-2 (paired/FDD)
     CORESET#0 index 7 (check its fit with: ch05-bands.py plan ...)
   CHECK PASSED: grid, SSB offsets and duplex pattern are consistent (this is not a licence)
   ```

   The `NO` on the raster line is the historical as-built tuple of section 5.3.1. If you adopted section 5.8.6's compliant tuple, the line reads `yes`, with `k_SSB = 10`.

2. Start the twin gNB in one terminal. This is exactly Chapter 4's command with the twin's file:

   ```bash
   # on the RAN host, terminal 1
   source ~/lab.env
   cd "$OAI_BUILD"
   sudo ./nr-softmodem -O "$HOME/ch06-twin/gnb.conf" --rfsim \
     '--rfsimulator.[0].serveraddr' server '--gNBs.[0].min_rxtxtime' 6 \
     > "$HOME/ch06-twin/gnb.log" 2>&1
   ```

3. In a second terminal, read the UE command the gNB computed for itself:

   ```bash
   # on the RAN host, terminal 2
   grep -m1 'Command line parameters for OAI UE' "$HOME/ch06-twin/gnb.log"
   ```

   You should see:

   ```text
   [NR_MAC] Command line parameters for OAI UE: -C 2164850000 --CO -190000000 -r 52 --numerology 0 --band 1 --ssb 192
   ```

   This line is the authority for the UE flags: the gNB derives it from the same fields the phone reads. It must agree with `RFSIM_SSB_START` and with Chapter 5's planner.

4. Start the Chapter 4 software UE with exactly those flags, plus the simulator client address:

   ```bash
   # on the RAN host, terminal 2
   cd "$OAI_BUILD"
   sudo ./nr-uesoftmodem -O "$HOME/ch04-rfsim/ue.conf" --rfsim '--rfsimulator.[0].serveraddr' 127.0.0.1 \
     -C 2164850000 --CO -190000000 -r 52 --numerology 0 --band 1 --ssb 192 \
     > "$HOME/ch06-twin/ue.log" 2>&1
   ```

5. Read the gates in order, in a third terminal:

   ```bash
   # on the RAN host, terminal 3
   sed 's/\x1b\[[0-9;]*m//g' "$HOME/ch06-twin/ue.log" | \
     grep -E 'Cell Detected|SIB1 decoded|RA procedure succeeded|Received NR_RRCSetup|REGISTRATION ACCEPT|PDU Session'
   ```

   You should see the four radio gates. For the compliant tuple of section 5.8.6 (`--ssb 202`) we recorded these real lines, on loopback with no core:

   ```text
   [NR_PHY] Cell Detected with GSCN: 0, SSB SC offset: 202, SSB Ref: 0.000000, PSS Corr peak: 96 dB, PSS Corr Average: 64
   [NR_RRC] SIB1 decoded
   [NR_MAC] [UE 0][503.0][RAPROC] 4-Step RA procedure succeeded. CBRA: Contention Resolution is successful.
   [NR_RRC] [UE0][RAPROC] Logical Channel DL-CCCH (SRB0), Received NR_RRCSetup
   ```

   Against the live core you then also see the registration and PDU-session lines of Chapter 4, sections 4.8–4.9.

6. Stop both with `Ctrl-C`, the UE first. If either hangs, use `sudo pkill -INT -x nr-uesoftmodem`, then `nr-softmodem`, and `-KILL` only if they still do not exit.

**Check.** The four gates, in order, for the twin of the exact file you will transmit with. If you change any radio field later (frequency, PRB, CORESET, PRACH, TDD), make a new twin and repeat. Never transmit a changed file whose twin you have not run.

**If it goes wrong.**

- The gNB log repeats `Trying to connect to 127.0.0.1:4043`: the gNB started as a client. The `rfsimulator` block is in the old group form and the `serveraddr server` option is missing. Remake the twin with the tool, or add the option.
- The UE never prints `Cell Detected`: wrong `--ssb`, `-C` or `--numerology`. Copy them from the gNB's own `Command line parameters` line.
- `Cell Detected` but no `SIB1 decoded`: a CORESET#0 or `k_SSB` problem. Run `ch05-bands.py plan` for your tuple and pick a row where CORESET#0 fits.
- An assertion at gNB start names PRACH, CORESET or SSB: the configuration is invalid. This is exactly what the twin exists to catch, so fix it here, not on the air.
- The UE logs `nrarfcn ... is not on the channel raster for step size 20` for point A or SSB: this is informational. OAI prints it for every ARFCN it converts, but only the **carrier centre** has to be on the channel raster. Point A and the SSB are on other grids.

### 6.13.2 Build a cabled (conducted) bench

**What we are doing.** We are joining the gNB SDR to the software-UE SDR of Chapter 7 with coaxial cable through fixed attenuators: one path per direction for FDD. Then we choose gains so that each receiver gets a comfortable signal.

**Conducted** means the signal travels in a cable rather than through the air. The parts are:

- **SMA cables.** SMA is the small threaded RF connector used on most SDRs.
- **Fixed attenuators.**
- **50-ohm terminations** on every unused TX port.
- Optionally, **DC blocks**: in-line parts that pass RF but block direct current, in case a port carries antenna bias voltage.

Figure 6-5 shows the bench.

![Figure 6-5: The cabled bench and its power budget](images/diagrams/ch06-cabled-bench.svg)

*Figure 6-5: Two separate attenuated paths for FDD. The arithmetic under each path is the power budget you write down before connecting anything. Keep the boards apart: an unshielded board radiates, and at 60–70 dB of attenuation that radiation can rival the cable path.*

**Why.**

- **It gives a known path loss.** Over the air, the path loss between two antennas changes when someone walks past. In a cable it is a number you wrote down. A gain plan made on the bench is therefore reproducible.
- **It needs no antennas.** It is the only way to test the real radio when you have no authorisation to radiate yet.

Even so, it is not "zero emission". Connectors, cables and unshielded boards leak a little. Check whether your regulator requires authorisation for conducted testing too.

**Before you start.** The power budget for **each** direction:

```text
P_rx (dBm) = P_tx (dBm) - L_cables (dB) - A_fixed (dB)
```

- **P_tx** is the maximum output of the transmitting SDR at your frequency, from its datasheet, at the maximum gain you will ever set.
- **A_fixed** is your fixed attenuation.
- **The target** is a P_rx around −60 to −50 dBm at full gain, which leaves room to lower the gain. It must also be far below the receiver's absolute maximum input from its datasheet.

Worked example: suppose the datasheet says +8 dBm maximum at 2.1 GHz, and two 1 m cables lose 1 dB together. 30 + 30 dB gives P_rx = 8 − 1 − 60 = −53 dBm. Adding a further 10 dB gives −63 dBm. Our over-the-air run worked with the gNB at `TX_ATT` 6 (TX gain 67) and the UE at `--ue-rxgain 35`. The cabled gains will be different, which is why they have their own variables in `lab.env`. Each attenuator must be rated for the power that reaches it. In this example, the first pad sees the full +8 dBm, or about 6.3 mW.

> **Not verified in our lab:** Check the −60 to −50 dBm starting target against your boards’ working ranges and absolute maximum inputs. Measure both directions on your first conducted run.

**Steps.**

1. With both radios **stopped**, connect:
   - gNB TX → 30 dB → 30 dB → UE SDR RX;
   - UE SDR TX → 30 dB → 30 dB → gNB RX;
   - a 50-ohm termination on every other TX port of both boards.

   Label both cables with direction and frequency. Keep the two boards at least a metre apart, or put one in a metal box.

2. Record the budget in `~/lab.env`. Start the gNB at its **lowest** output (largest `--tx-att`) and moderate RX gain:

   ```bash
   # on the RAN host: edit ~/lab.env, then reload it
   export CABLED_TX_ATT=40        # >>> CHANGE after your own budget: gNB attenuation, large = low output
   export CABLED_RX_GAIN=30
   export CABLED_UE_TX_GAIN=40    # value for --ue-txgain: on bladeRF/UHD an ATTENUATION from maximum, 0 = full power
   export CABLED_UE_RX_GAIN=30
   ```

   Both transmit settings work "backwards": OAI passes `--ue-txgain` to the device as `tx_gain`, and `radio/BLADERF/bladerf_lib.c` (around line 500) sets the board gain to `max - tx_gain`, mirroring the USRP library. A large number is therefore a low output, and 0 is the maximum. Start both transmitters high-attenuated.

3. Start the gNB exactly as in section 6.11, with the cabled values in place of the over-the-air ones:

   ```bash
   # on the RAN host; HUMAN START: the transmitter begins here, into the attenuators only
   source ~/lab.env
   taskset -c "$GNB_CPUS" "$HOME/.local/bin/5g-up" \
       --plmn 00101 --serial "$SDR_SERIAL" \
       --tx-att "$CABLED_TX_ATT" --backoff "$TX_BACKOFF_DB" --rxgain "$CABLED_RX_GAIN"
   ```

   This is section 6.11's launch line with only the two gain values changed. Use your adapted launcher for UHD exactly as section 6.11 describes.

4. Start the software UE as Chapter 7 describes, using `--ue-rxgain "$CABLED_UE_RX_GAIN"` and `--ue-txgain "$CABLED_UE_TX_GAIN"`. Watch three numbers, as section 6.12 taught:
   - the UE's SSB **RSRP**/SNR;
   - the gNB's uplink **SNR** for the UE;
   - the **MCS** and **BLER**.

5. **Calibrate one step at a time.** Lower `CABLED_TX_ATT` in 3 dB steps (more gNB output), restarting the gNB each time, until the UE's downlink SNR stops improving. Then step back 3 dB. Do the same for the uplink by **lowering** `CABLED_UE_TX_GAIN` in 3 dB steps, since lower means more UE output. A received level that rises without the SNR improving means a receiver is **compressing**, that is, overloaded. Add attenuation rather than reducing gain further.

6. Record the final gains in `~/lab.env` and in the Appendix E worksheet.

**Check.**

- The UE registers and pings through the cabled cell (Chapter 7's gates).
- DL and UL SNR sit comfortably above the MCS-28 requirement (typically above 20 dB).
- BLER stays below 10 %.
- Raising and lowering a gain by 3 dB moves the SNR by about 3 dB in the linear region.

**If it goes wrong.**

- The UE sees the SSB, but the gNB never sees PRACH: the uplink path. Check the cable, the attenuators and `CABLED_UE_TX_GAIN`. Remember fault R6: the unpatched OAI UE transmits an almost silent PRACH. Chapter 4 restored that patch.
- Everything is worse than over the air: the boards couple directly through the air, around the attenuators. Separate or shield them.
- The SNR is high, but there are many CRC errors: the receivers are overloaded. Add 10 dB of fixed attenuation.

### 6.13.3 Over the air

Over the air is sections 6.6 and 6.11–6.12, with `TX_ATT`, `RX_GAIN`, band-correct antennas and the written authorisation. Run it only after the twin and, if you have the parts, the cabled bench have passed. A new over-the-air failure then belongs to the air: interference, distance or antennas. Chapter 5's survey and probe are the tools for it.

> **With an AI agent.** The twin is the safest RAN task to delegate. It touches the live core only as a clearly labelled test gNB.
>
> ```text
> Using book/tools/ch06-adapt-reference.py, make an rfsim twin of $GNB_CONF in
> ~/ch06-twin and show its full check output. Then prepare (do not run) the
> nr-softmodem and nr-uesoftmodem commands of section 6.13.1, taking the UE flags
> from the gNB's "Command line parameters for OAI UE" log line. Confirm first
> that no physical gNB is running and show me that check. Never start the
> physical launcher, never change gains, never fit antennas.
> ```
>
> You start the twin after checking the live core is quiet. You, not the agent, connect cables and choose cabled gains.

## 6.14 FDD or TDD: configure a TDD cell

**What we are doing.** We are building a working TDD gNB configuration, checking it, and running it in the simulator. Then we look at what TDD demands from each kind of radio.

- **FDD (Frequency Division Duplex)** gives downlink and uplink their own frequencies, both active all the time. Our n1 cell is FDD: 2164.85 MHz down, 1974.85 MHz up.
- **TDD (Time Division Duplex)** gives both directions the **same** frequency and takes turns in time. It follows a repeating **TDD pattern** of downlink slots (D), one **special slot** (S) and uplink slots (U).

Inside the special slot, some symbols are downlink and some are uplink. The symbols between them are the **guard period**. That gap lets the gNB's transmitter switch off and its receiver switch on, and lets distant uplink signals arrive in time.

**Why.** Most 5G spectrum in the world is TDD: n77, n78 and n79 at 3.3–5 GHz, n40 and n41 at 2.3–2.7 GHz, n48, and every FR2 band. Many readers will be licensed for TDD only. TDD also changes three things an FDD lab never meets:

- the uplink/downlink capacity split is a configuration choice;
- neighbouring TDD networks must agree on timing;
- the radio must switch direction on a precise schedule.

That last point is where our own n78 attempt failed (fault R3).

### 6.14.1 How OAI decides FDD or TDD, and what changes in the file

OAI does not read "FDD" or "TDD" anywhere in the configuration. It derives the duplex mode from the **band number**. In `common/utils/nr/nr_common.c`:

```c
frame_type_t get_frame_type(uint16_t current_band, uint8_t scs_index)
{
  int32_t delta_duplex = get_delta_duplex(current_band, scs_index);
  frame_type_t current_type = delta_duplex == 0 ? TDD : FDD;
```

The duplex spacing comes from `nr_bandtable[]` (Table 5-1): zero means TDD. Then `fix_scc()` in `openair2/GNB_APP/gnb_config.c`, around line 555, handles the TDD block:

```c
  if (frame_type == FDD) {
    ASN_STRUCT_FREE(asn_DEF_NR_TDD_UL_DL_ConfigCommon, scc->tdd_UL_DL_ConfigurationCommon);
    scc->tdd_UL_DL_ConfigurationCommon = NULL;
  } else { // TDD
    fix_tdd_pattern(scc);
```

So a TDD block left in an FDD configuration is thrown away. It is harmless, but it misleads the next reader. OAI's own `gnb.sa.band66.fr1.106PRB.usrpn300.conf` carries one, and our n1 file carries a stray `referenceSubcarrierSpacing` under a commented TDD header (Table 6-5). Delete such leftovers. Conversely, a TDD band **without** a TDD block cannot work. `ch06-adapt-reference.py` reports both cases.

Table 6-12 lists every field that changes between our FDD n1 file and a TDD file.

Table 6-12: Configuration fields that differ between an FDD and a TDD cell, with the n78 values from OAI's reference configuration `gnb.sa.band78.fr1.106PRB.usrpb210.conf`.

| Field | FDD n1 (ours) | TDD n78 (OAI reference) | Meaning |
|---|---|---|---|
| `dl_frequencyBand`, `ul_frequencyBand` | 1, 1 | 78, 78 | the band, and with it the duplex mode |
| `absoluteFrequencySSB` | 432970 | 641280 | SSB centre ARFCN (Chapter 5) |
| `dl_absoluteFrequencyPointA` | 432034 | 640008 | downlink point A |
| `ul_absoluteFrequencyPointA` | 394034 (190 MHz lower) | **640008, the same as DL** | in TDD both directions share one grid |
| `dl_subcarrierSpacing`, `ul_subcarrierSpacing`, `subcarrierSpacing` (SSB), `msg1_SubcarrierSpacing` | 0 (15 kHz) | 1 (30 kHz) | n78 uses 30 kHz; its SSB is 30 kHz only |
| `dl_carrierBandwidth`, `ul_carrierBandwidth` | 52 | 106 | 106 PRB × 30 kHz is a 40 MHz channel |
| `initialDLBWPcontrolResourceSetZero` | 7 (Table 13-1) | 12 (Table 13-4) | a different table applies at 30/30 kHz |
| `prach_ConfigurationIndex` | 98, read from the **paired** table | 98, read from the **unpaired** table | the same number means a different PRACH (below) |
| `referenceSubcarrierSpacing` | leftover, ignored | 1 | the spacing the TDD pattern is counted in |
| `dl_UL_TransmissionPeriodicity` | absent | 6 | the period index: 6 = 5 ms |
| `nrofDownlinkSlots` | absent | 7 | D slots at the start of each period |
| `nrofDownlinkSymbols` | absent | 6 | DL symbols at the start of the special slot |
| `nrofUplinkSlots` | absent | 2 | U slots at the end of each period |
| `nrofUplinkSymbols` | absent | 4 | UL symbols at the end of the special slot |
| sample rate (split 8) | 15.36 Msps | 61.44 Msps | four times the samples: USB and CPU load rise accordingly |

**The period index.** `dl_UL_TransmissionPeriodicity` is an index into the RRC list `{0.5, 0.625, 1, 1.25, 2, 2.5, 5, 10}` ms, so 0 is 0.5 ms and 7 is 10 ms. The slots in a period are the period divided by the slot length at `referenceSubcarrierSpacing`:

- 1 ms at 15 kHz;
- 0.5 ms at 30 kHz;
- 0.125 ms at 120 kHz.

**Making the pattern add up.** The fields must fill the period exactly: D slots + 1 special slot + U slots = slots per period, with the special slot's DL + UL symbols ≤ 14. For the reference cell: 5 ms ÷ 0.5 ms = 10 slots = 7 D + 1 S + 2 U. That is the pattern **DDDDDDDSUU**. Its special slot has 6 DL symbols, 4 guard symbols and 4 UL symbols. OAI logs the result when it starts:

```text
[NR_MAC] Set TDD configuration period to: 8 DL slots, 3 UL slots, 10 slots per period (NR_TDD_UL_DL_Pattern is 7 DL slots, 2 UL slots, 6 DL symbols, 4 UL symbols)
[NR_PHY] TDD period configuration: slot 7 is FLEXIBLE: DDDDDDFFFFUUUU
```

"8 DL slots, 3 UL slots" counts the special slot in both directions. `FLEXIBLE` is OAI's word for the special slot. Its 14 letters are the 14 symbols: `F` marks guard symbols.

**PRACH: same index, different table.** TS 38.211 has one PRACH configuration table for paired spectrum (FDD) and another for unpaired spectrum (TDD). OAI holds both in `openair2/LAYER2/NR_MAC_COMMON/nr_mac_common.c` and chooses by frame type. Index 98 in each:

```c
// table_6_3_3_2_2_prachConfig_Index (paired, FDD), entry 98:
    {0xa1, -1, 1, 0, 16, 0, 1, 6, 2}, // (subframe number)           4
// table_6_3_3_2_3_prachConfig_Index (unpaired, TDD), entry 98:
    {0xa2, -1, 2, 1, 512, 0, 1, 3, 4}, // (subrame number 9)
```

- **In FDD,** 98 is format A1, every frame (x = 1, y = 0), in subframe 4, with 6 occasions of 2 symbols.
- **In TDD,** 98 is format A2, every **second** frame (x = 2, y = 1), in subframe 9, with 3 occasions of 4 symbols.

The TDD choice is deliberate: subframe 9 is the last millisecond of each frame, which the DDDDDDDSUU pattern makes uplink. A TDD PRACH must fall in uplink slots. Copying an FDD index into a TDD file, or the reverse, therefore either fails at start or puts PRACH where nobody is listening. FR2 uses a third table (6.3.3.2-4). The OAI FR2 configurations use 52 or 59 from it.

**Timing advance offset.** OAI's RU applies a fixed timing offset to everything it receives. In `common/utils/nr/nr_common.c`, `set_default_nta_offset()` uses 25600 Tc in FR1 and 13792 Tc in FR2, assuming no LTE in the same band. `executables/nr-ru.c` logs it as `Setting N_TA_offset to 800 samples` for the n78 cell at 61.44 Msps. That is 13 µs, the time a TDD radio is allowed for switching from receive to transmit. You do not set this yourself. But if your radio's TX/RX turnaround is slower than this, uplink at the start of each U slot will be damaged.

> **Not verified in our lab:** Check the timing offset for your frequency range and any LTE coexistence against TS 38.133 Table 7.1.2-2 for your release.

### 6.14.2 Generate and check a TDD configuration

**What we are doing.** We are taking OAI's tested TDD reference configuration and replacing only identities and addresses with ours, using the same tool as section 6.13.1. We do not hand-edit a TDD pattern from scratch.

**Why.** OAI's continuous-integration tests run these reference files. Starting from one means the grid, PRACH, CORESET and TDD pattern are already a combination OAI's developers have run. Your changes are then limited to what is genuinely yours.

**Before you start.** Chapter 5 section 5.8.5 planned your TDD band, or you accept the OAI reference frequencies for a simulator-only exercise.

**Steps.**

1. List the TDD references your OAI tree ships:

   ```bash
   # on the RAN host
   source ~/lab.env
   ls "$OAI_DIR/targets/PROJECTS/GENERIC-NR-5GC/CONF/" | grep -E 'band(34|38|39|40|41|48|77|78|79|25[78]|26[01])'
   ```

   You should see, among others, `gnb.sa.band78.fr1.106PRB.usrpb210.conf`, `gnb.sa.band41.fr1.106PRB.usrpb210.conf`, `gnb.sa.band77.fr1.273PRB.usrpx300.conf` and the 7.2x files `gnb.sa.band77.106prb.fhi72.4x4-vvdn.conf` and `gnb.sa.band78.273prb.fhi72.4x4-benetel550.conf`.

2. Make a simulator twin of the n78 reference:

   ```bash
   mkdir -p -m 700 "$HOME/ch06-n78"
   python3 "$KIT/book/tools/ch06-adapt-reference.py" --mode rfsim \
     "$OAI_DIR/targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band78.fr1.106PRB.usrpb210.conf" "$HOME/ch06-n78/gnb.conf"
   ```

   You should see these real lines:

   ```text
     band n78 (TDD), 106 PRB x 30 kHz = 38.16 MHz grid
     point A 3600.1200 MHz (640008); centre 3619.2000 MHz; SSB 3619.2000 MHz (641280) at 30 kHz
     OAI will derive k_SSB = 0, offsetToPointA = 86
     centre on the n78 channel raster: yes
     TDD pattern 5 ms = 10 slots: DDDDDDDSUU (S = 6 DL + 4 guard + 4 UL symbols)
       share of symbols: DL 74.3 %  UL 22.9 %  guard 2.9 %
     PRACH configuration index 98 is read from TS 38.211 Table 6.3.3.2-3 (unpaired/TDD)
     CORESET#0 index 12 (check its fit with: ch05-bands.py plan ...)
   CHECK PASSED: grid, SSB offsets and duplex pattern are consistent (this is not a licence)
   ```

3. To move it to **your** frequencies, change only the three ARFCN fields (and `dl_frequencyBand`/`ul_frequencyBand`/`bands` if the band changes) to the values `ch05-bands.py plan` gave you. Then rerun the check:

   ```bash
   # example: values from your own plan, not these
   sed -i -e 's/^\(\s*absoluteFrequencySSB\s*=\s*\)[0-9]*;/\1641280;/' \
          -e 's/^\(\s*dl_absoluteFrequencyPointA\s*=\s*\)[0-9]*;/\1640008;/' \
          -e 's/^\(\s*ul_absoluteFrequencyPointA\s*=\s*\)[0-9]*;/\1640008;/' "$HOME/ch06-n78/gnb.conf"
   python3 "$KIT/book/tools/ch06-adapt-reference.py" --check-only "$HOME/ch06-n78/gnb.conf"
   ```

4. Choose a TDD pattern deliberately. Table 6-13 lists the patterns you will meet and their resource shares, computed the same way as the tool prints them. If a TDD network operates next to you (section 5.7.2 measured its period and on-fraction), use **its** period and split.

   Table 6-13: Common TDD patterns. The shares count symbols; they are not throughput.

   | Pattern | SCS | Period (index) | Fields: D, DL sym, U, UL sym | DL | UL | Guard | Typical use |
   |---|---|---|---|---|---|---|---|
   | DDDSU | 30 kHz | 2.5 ms (5) | 3, 6, 1, 4 | 68.6 % | 25.7 % | 5.7 % | OAI's n41/n77 references; common national n78 pattern |
   | DDDDDDDSUU | 30 kHz | 5 ms (6) | 7, 6, 2, 4 | 74.3 % | 22.9 % | 2.9 % | OAI's n78 B210 reference |
   | DDDSUUDDDD | 30 kHz | 5 ms with two patterns | (pattern 2 needed) | – | – | – | some operator networks; requires an OAI `pattern2` block |
   | DDDSU | 120 kHz | 0.625 ms (1) | 3, 6, 1, 4 | 68.6 % | 25.7 % | 5.7 % | FR2 |
   | DDDDDDDSUU | 120 kHz | 1.25 ms (3) | 7, 6, 2, 4 | 74.3 % | 22.9 % | 2.9 % | OAI's FR2 n257 references |


5. Keep the pattern's consequences in mind:
   - **Throughput.** Uplink throughput is roughly the uplink share times what the same width would give in FDD. A DDDDDDDSUU cell has about a fifth of its symbols for uplink.
   - **Latency.** A packet arriving just after the last U slot waits up to one period for the next uplink opportunity. Shorter periods (2.5 ms) mean lower uplink latency than 5 ms.
   - **Feedback timing.** `min_rxtxtime` and the HARQ feedback timing must land in slots of the right direction. OAI handles this, but very unbalanced patterns can strand feedback.

**Check.** The tool prints `CHECK PASSED` with the pattern you intended. The DL/UL shares match the table.

**If it goes wrong.**

- `TDD pattern ... <-- slots do not add up`: the slot counts do not fill the period at `referenceSubcarrierSpacing`. Fix the four counts or the period index.
- `FDD band with a leftover TDD block`: you put a TDD pattern into an FDD band. OAI ignores it. Either the band is wrong, or the block should be deleted.
- An OAI assertion about PRACH at start: the PRACH index does not fall in uplink time for this pattern. Use the reference file's index, or choose one from the unpaired table whose subframe is uplink.

### 6.14.3 Validate the TDD cell in the simulator first

Run the twin exactly as in section 6.13.1. Copy the UE flags from the gNB's own log line. For the n78 reference these are:

```text
[NR_MAC] Command line parameters for OAI UE: -C 3619200000 -r 106 --numerology 1 --band 78 --ssb 516
```

We ran this pair with the pinned OAI build (loopback, no core). The real UE lines were:

```text
[NR_PHY] Cell Detected with GSCN: 0, SSB SC offset: 516, SSB Ref: 0.000000, PSS Corr peak: 99 dB, PSS Corr Average: 61
[NR_RRC] SIB1 decoded
[NR_MAC] [UE 0][489.13][RAPROC] 4-Step RA procedure succeeded. CBRA: Contention Resolution is successful.
[NR_RRC] [UE0][RAPROC] Logical Channel DL-CCCH (SRB0), Received NR_RRCSetup
```

Against the live core the UE then registers and gets an address, as in Chapter 4 section 4.9.2, which validates the same n78 variant end to end. Only after the twin passes does a TDD radio test make sense.

### 6.14.4 TDD on real radios

**What we are doing.** We are matching the TDD cell to a radio that can do it. In split 8 the SDR streams samples continuously in both directions, as for FDD. OAI inserts silence in the uplink slots of its transmit stream. The radio must:

- turn its transmitter off and its receiver on at the right instants (or keep both on through a switch or circulator);
- stream at the higher TDD sample rate;
- keep accurate timing.

Table 6-14: TDD on each radio family. Hardware facts marked † come from vendor documentation and are not lab measurements.

| Radio | TDD notes |
|---|---|
| bladeRF 1 x40 (our boards) | Our n78 trial gave more than 17,000 RX overruns at a rate that ran cleanly for 150 s in FDD (fault R3), and our antennas did not cover 3.6 GHz (R4). n78 is near the top of its 3.8 GHz range†, and its 28 MHz bandwidth† limits it to about 20 MHz channels. Treat it as an FDD radio. |
| bladeRF 2.0 micro | Covers n41/n77/n78† up to 56 MHz†. Not tested here. Repeat the twin and cabled steps before trusting it, and watch for overruns. |
| USRP B200/B210 | OAI's reference n78 and n41 configurations are written for the B210 (106 PRB, 61.44 Msps over USB 3). This is the most-used TDD path in the OAI community†. The TX/RX port of each channel can switch between directions. Keep the B210 on a dedicated USB 3 controller. |
| USRP N3xx / X3xx / X4xx | Ethernet sample transport removes the USB limit. OAI ships n77/n78 references up to 273 PRB (100 MHz) for N300/N310 and X300†. They need 10 GbE and the matching UHD image (section 6.3). |
| LimeSDR | The legacy LMSSDR backend does not build in this OAI tree (section 6.3). TDD is moot until it is repaired. |
| 7.2x O-RU | TDD is native. The O-RU handles switching, and the pattern travels in the C-plane. Most O-RUs are built for n77/n78/n41/n48 (section 6.16). |

**Synchronising with neighbours.** A lone lab cell needs only its own timing. A TDD cell next to another TDD network must start its frames at the same instant, to within microseconds, and use the same pattern (section 5.7.2). The common way is a GPS-disciplined clock:

- The radio's **time source** follows a **PPS** (pulse-per-second) and 10 MHz reference from a **GPSDO**. On a USRP, set `clock_src`/`time_src` (our `SDR_CLOCK_SRC`/`SDR_TIME_SRC`) to `gpsdo` or `external`.
- A 7.2x O-RU uses PTP from a GNSS-locked grandmaster instead (section 6.16).

Without such alignment, stay on a channel well away from any TDD neighbour.

**Antennas and front end.** A TDD cell uses one frequency, so the FDD duplexer of section 6.6 is unnecessary. Separate TX and RX antennas still give the most isolation. One antenna on a switched TX/RX port is the B210 approach. The antennas must cover the TDD band: n78 at 3.6 GHz needs 3.3–3.8 GHz antennas. Our R4 failure was exactly this.

> **With an AI agent.** Delegate the reference adaptation and the twin. Keep the radio choice and timing to yourself.
>
> ```text
> List the TDD reference configurations in $OAI_DIR/targets/PROJECTS/GENERIC-NR-5GC/CONF.
> Adapt gnb.sa.band78.fr1.106PRB.usrpb210.conf with book/tools/ch06-adapt-reference.py
> --mode rfsim into ~/ch06-n78, show the full check output, and explain each TDD field
> against Table 6-12 by quoting the lines of the generated file. Quote the PRACH
> table entry for its prach_ConfigurationIndex from nr_mac_common.c. Do not start
> any modem and do not edit frequencies: I supply those from my Chapter 5 plan.
> ```
>
> Check the quoted PRACH entry and the pattern arithmetic yourself before running the twin.

## 6.15 Any band: what your radio can reach, and FR2 (millimetre wave)

**What we are doing.** We are matching the band you planned in Chapter 5 (any row of Table 5-1) to a radio and antennas that can actually work there. Then we cover the special case of FR2, the millimetre-wave bands above 24 GHz.

**Why.** We have seen three ways for this to go wrong:

- A radio that tunes to the frequency can still fail through bandwidth, duplex or sample-rate limits.
- An antenna for the wrong band fails silently: our R4 fault.
- FR2 is a different kind of radio system altogether: beams, path loss, and hardware no USB SDR reaches.

### 6.15.1 Band reach of each radio family

Table 6-15 summarises which band groups each radio family can reach. "Width" is the largest channel the radio can carry. "Channels" is the largest common NR channel that fits.

Table 6-15: Band reach. Ranges and widths marked † are vendor figures to confirm for your exact model and revision. ✓ means it reaches the whole group, (✓) part of it, ✗ none of it.

| Radio | RF range † | Width † | < 1 GHz (n5, n8, n20, n28, n71) | 1–2.7 GHz (n1, n3, n7, n38–n41, n66) | 3.3–4.2 GHz (n48, n77, n78) | 4.4–5 GHz (n79) | 5–7.125 GHz (n46, n96, n102, n104) | FR2 24–40 GHz |
|---|---|---|---|---|---|---|---|---|
| bladeRF 1 x40/x115 (ours) | 300 MHz–3.8 GHz | 28 MHz (≤ 20 MHz channels) | ✓ (above 300 MHz) | ✓ | (✓) to 3.8 GHz | ✗ | ✗ | ✗ |
| bladeRF 2.0 micro xA4/xA9 | 47 MHz–6 GHz | 56 MHz (≤ 40 MHz) | ✓ | ✓ | ✓ | ✓ | (✓) to 6 GHz | ✗ |
| USRP B200/B210/B205mini | 70 MHz–6 GHz | 56 MHz (≤ 40 MHz) | ✓ | ✓ | ✓ | ✓ | (✓) to 6 GHz | ✗ |
| USRP N310 | 10 MHz–6 GHz | 100 MHz | ✓ | ✓ | ✓ | ✓ | (✓) | ✗ |
| USRP X310 + UBX-160 | 10 MHz–6 GHz | 160 MHz | ✓ | ✓ | ✓ | ✓ | (✓) | ✗ |
| USRP X410 | 1 MHz–7.2 GHz | 400 MHz | ✓ | ✓ | ✓ | ✓ | ✓ | only through an external converter (6.15.3) |
| LimeSDR USB / Mini | 100 kHz–3.8 GHz / 10 MHz–3.5 GHz | 61.44 / 30.72 MHz | ✓ | ✓ | (✓) | ✗ | ✗ | ✗ |
| 7.2x O-RU | one band per model, e.g. n77/n78 or n41 | typically 100 MHz | per model | per model | most models | some | rare | FR2 O-RUs exist |


Reaching a band is necessary but not sufficient. For each candidate radio also check:

- **Sample rate.** The rate it can sustain for your channel: 15.36 Msps for 10 MHz at 15 kHz, 61.44 Msps for 40 MHz at 30 kHz, 122.88 Msps for 100 MHz (Table 5-4).
- **Duplex.** Simultaneous TX and RX for FDD; clean switching for TDD (Table 6-14).
- **Output power.** It falls at the top of most SDRs' ranges, so a radio that "reaches" 6 GHz may have little power left there.

**Antennas scale with wavelength.** The wavelength is λ = c / f, with c = 3 × 10⁸ m/s. Table 6-16 gives the sizes for typical bands.

Table 6-16: Wavelength and quarter-wave antenna element against frequency.

| Frequency | Wavelength | Quarter-wave element |
|---|---|---|
| 700 MHz | 43 cm | 11 cm |
| 2.1 GHz | 14 cm | 3.6 cm |
| 3.6 GHz | 8.3 cm | 2.1 cm |
| 28 GHz | 1.07 cm | 2.7 mm |

**Free-space path loss** at the same distance grows with 20 log10 of the frequency ratio. Going from 2.1 GHz to 3.6 GHz costs 4.7 dB. Going to 28 GHz costs 22.5 dB. Low bands therefore cover rooms more easily. FR2 compensates with antenna **arrays** that concentrate energy into **beams**, which is why FR2 radios look so different.

### 6.15.2 FR2: what is different

- **Numerology 3, 120 kHz SCS.** A slot lasts 125 µs, eight times shorter than our n1 slot. Every scheduling deadline shrinks accordingly. In split 8 this needs a very fast host and a high-rate transport.
- **SSB at 120 or 240 kHz, sent in beams.** An FR2 cell sends up to 64 SSBs per burst, each in a different direction. The UE reports which one it hears best, and the gNB serves it on that beam. This is **beam management**.
- **Always TDD.** All FR2 bands in Table 5-1 are TDD. The 1.25 ms DDDDDDDSUU pattern of Table 6-13 is OAI's reference.
- **Phase noise.** Oscillator imperfections matter more at 28 GHz. NR adds **PT-RS** (phase-tracking reference signals) to compensate.
- **Analogue beamforming in OAI.** OAI implements it (`doc/analog_beamforming.md`): the RU applies a beam chosen from a fixed set, and the scheduler serves one beam (or a few) at a time. The parameters live in the `MACRLC` section:
  - `set_analog_beamforming = "none" | "preconfigured" | "lophy"`: who looks up the beam. `lophy` signals the beam index to the low PHY, for example over 7.2x fronthaul.
  - `beam_duration`: the slots a beam is held for.
  - `beams_per_period`: concurrent beams the RU can form.
  - `beam_weights`: one beam index per transmitted SSB.

  OAI's FR2 CI configuration uses `set_analog_beamforming = "lophy"`, `beam_duration = 1`, `beams_per_period = 1` and `beam_weights = [0]`: one SSB, one beam. OAI's own documentation says the RU-side implementation is still work in progress.
- **Hardware.** No SDR in Table 6-15 transmits at 28 GHz on its own. There are two routes:
  1. **An SDR plus an external mmWave up/down-converter.** The SDR works at an **intermediate frequency (IF)**, for example 2–6 GHz. The converter, with its own local oscillator, translates IF to 28 GHz and back. A phased-array antenna module forms the beams.
  2. **A dedicated FR2 radio unit**, for example an FR2 O-RU over 7.2x fronthaul.

  Both are expensive and specialised. Neither has been tried in our lab.

**How OAI drives an IF converter.** The RU section accepts `if_freq` (Hz) and `if_offset`. In `executables/nr-ru.c`, around lines 643–666, the radio is tuned to `if_freq` instead of the carrier when `if_freq` is set:

```c
    if (ru->if_frequency == 0) {
      cfg->tx_freq[i] = fp->dl_CarrierFreq;
    } else if (ru->if_freq_offset) {
      cfg->tx_freq[i] = ru->if_frequency;
```

and the receive frequency is `if_frequency + ul_CarrierFreq − dl_CarrierFreq` (zero difference in TDD). The cell's ARFCNs stay at 28 GHz, so the UE and the core see an FR2 cell. Only the SDR is tuned to the IF.

OAI's hardware FR2 reference, `targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band257.u3.32prb.usrpx410.conf`, shows the pattern:

- 32 PRB at 120 kHz (about 46 MHz) on n257 (`absoluteFrequencySSB = 2071387`, 27.533 GHz);
- `prach_ConfigurationIndex = 59` from the FR2 table;
- the 1.25 ms DDDDDDDSUU pattern;
- `sdr_addrs` for an X410;
- a commented `#if_freq = 2650000000L;`: the IF the converter expects.

> **Not verified in our lab:** Confirm the converter’s frequency plan, intermediate frequency and local oscillator arrangement against its datasheet before connecting it.

### 6.15.3 Run an FR2 cell in the simulator

**What we are doing.** We are running OAI's FR2 CI cell (`ci-scripts/conf_files/gnb.sa.band257.u3.66prb.rfsim.conf`: n257, 66 PRB at 120 kHz, about 95 MHz) as a twin against our core. You learn FR2 configuration with no mmWave hardware at all.

**Steps.**

1. Make the twin:

   ```bash
   # on the RAN host
   source ~/lab.env
   mkdir -p -m 700 "$HOME/ch06-fr2"
   python3 "$KIT/book/tools/ch06-adapt-reference.py" --mode rfsim \
     "$OAI_DIR/ci-scripts/conf_files/gnb.sa.band257.u3.66prb.rfsim.conf" "$HOME/ch06-fr2/gnb.conf"
   ```

   You should see these real lines:

   ```text
     band n257 (TDD, FR2), 66 PRB x 120 kHz = 95.04 MHz grid
     point A 27927.8400 MHz (2077963); centre 27975.3600 MHz; SSB 27948.0000 MHz (2078299) at 120 kHz
     OAI will derive k_SSB = 0, offsetToPointA = 8
     centre on the n257 channel raster: yes
     TDD pattern 1.25 ms = 10 slots: DDDDDDDSUU (S = 6 DL + 4 guard + 4 UL symbols)
       share of symbols: DL 74.3 %  UL 22.9 %  guard 2.9 %
     PRACH configuration index 52 is read from TS 38.211 Table 6.3.3.2-4 (FR2)
     CORESET#0 index 4 (check its fit with: ch05-bands.py plan ...)
   CHECK PASSED: grid, SSB offsets and duplex pattern are consistent (this is not a licence)
   ```

2. Start the gNB as in section 6.13.1, with `$HOME/ch06-fr2/gnb.conf`. The gNB prints:

   ```text
   [NR_MAC] Command line parameters for OAI UE: -C 27975360000 -r 66 --numerology 3 --band 257 --ssb 48
   ```

3. Start the software UE with those flags and `--rfsim '--rfsimulator.[0].serveraddr' 127.0.0.1`. We ran this pair with the pinned build (loopback, no core). The real UE lines were:

   ```text
   [NR_PHY] Cell Detected with GSCN: 0, SSB SC offset: 48, SSB Ref: 0.000000, PSS Corr peak: 96 dB, PSS Corr Average: 54
   [NR_RRC] SIB1 decoded
   [NR_MAC] [UE 0][187.0][RAPROC] 4-Step RA procedure succeeded. CBRA: Contention Resolution is successful.
   [NR_RRC] [UE0][RAPROC] Logical Channel DL-CCCH (SRB0), Received NR_RRCSetup
   ```

**What the simulator does and does not show.**

- **It shows** the configuration, the 120 kHz numerology, the FR2 PRACH and CORESET tables, the TDD timing at 125 µs slots, and the beam signalling in the scheduler. The simulator has beam options (`enable_beams`, `beam_map` in `radio/rfsimulator/simulator.cpp`).
- **It does not show** path loss, blockage, phase noise, real beam steering or converter behaviour.

Expect the 120 kHz cell to use far more CPU than the n1 cell. If the gNB logs late or missed slots, the host is too slow for numerology 3.

**Check.** The four UE radio gates for the FR2 twin. Against the live core, also registration and a PDU session.

**If it goes wrong.**

- Many `late` or `slot` warnings, and the UE loses sync: the host cannot keep up with 125 µs slots. Close other loads and pin cores (section 6.10), or use a faster host.
- `Cell Detected` but no SIB1: the UE was started with flags from another cell. Copy them from the gNB's log line.

> **With an AI agent.**
>
> ```text
> Adapt $OAI_DIR/ci-scripts/conf_files/gnb.sa.band257.u3.66prb.rfsim.conf with
> book/tools/ch06-adapt-reference.py --mode rfsim into ~/ch06-fr2, show the check,
> and explain every FR2-specific field (subcarrier spacings, ssb_PositionsInBurst,
> the TDD block, prach_ConfigurationIndex with its nr_mac_common.c table entry,
> and the MACRLC beam fields) with quoted lines. Do not start any modem.
> ```
>
> You start the twin in an agreed live-core window.

## 6.16 O-RAN 7.2x fronthaul radios (O-RU)

**What we are doing.** We are replacing the SDR with an **O-RU (O-RAN Radio Unit)** connected over **7.2x fronthaul**.

The O-RU is a self-contained radio, usually a weatherproof box with its own amplifiers and antenna ports. It performs the lower part of the physical layer itself: FFT/iFFT, cyclic prefix, and optionally beamforming. The host now acts as the **O-DU (O-RAN Distributed Unit)**: OAI's `nr-softmodem` with the `fhi_72` library. It sends **frequency-domain** samples over Ethernet instead of time-domain samples over USB.

The fronthaul carries four planes:

- **C-plane (control).** Tells the O-RU which resource blocks and symbols are coming, and on which beam.
- **U-plane (user).** Carries the frequency-domain I/Q of those resource blocks, usually **compressed** with **block floating point (BFP)**: 9 bits per I or Q value instead of 16.
- **S-plane (synchronisation).** Timing: **PTP** (Precision Time Protocol, IEEE 1588) and optionally **SyncE** (Synchronous Ethernet, which carries frequency in the Ethernet bit clock).
- **M-plane (management).** Configures the O-RU: carriers, gains, interfaces. It uses **NETCONF** over SSH, with configuration described in **YANG** data models.

C- and U-plane packets travel as **eCPRI** messages (enhanced Common Public Radio Interface) in **VLAN**-tagged Ethernet frames, often **jumbo frames** (MTU up to 9600 bytes).

Figure 6-6 shows the arrangement OAI has tested.

![Figure 6-6: A 7.2x O-RU, the O-DU and the S-plane in the LLS-C3 arrangement](images/diagrams/ch06-oran72.svg)

*Figure 6-6: LLS-C3 timing. A GNSS-locked PTP grandmaster feeds a PTP-aware switch (boundary clock). Both the O-DU's NIC and the O-RU follow it. C/U-plane eCPRI traffic and the PTP messages share the fronthaul switch. N2/N3 to the core are unchanged.*

**Why.** An O-RU removes three limits of split-8 SDRs:

- USB sample transport;
- low output power;
- the host doing the time-critical FFT work.

O-RUs are what real O-RAN deployments use. In exchange, you take on three new obligations:

- **precise timing**, without which nothing works;
- a **DPDK** host with isolated CPU cores;
- O-RU-specific configuration from the vendor.

**DPDK (Data Plane Development Kit)** is a library that lets a program drive a network card directly, bypassing the kernel, for predictable microsecond timing.

**OAI's support, from `doc/ORAN_FHI7.2_Tutorial.md` in your OAI tree:**

- **Category A only.** A **Category A** O-RU does no precoding; a **Category B** one does, which is needed for massive MIMO. SRS is therefore not supported.
- **One timing arrangement tested.** OAI's tests use **LLS-C3** only. The **LLS-C1–C4** labels name the O-RAN timing arrangements:
  - **C1:** the DU is the time source for the RU directly.
  - **C2:** through PTP-aware switches.
  - **C3:** an external grandmaster in the fronthaul network.
  - **C4:** the RU has its own GNSS receiver.
- **Tested O-RUs:** VVDN LPRU, LITEON, Benetel 550 and 650, Foxconn RPQN and Metanoia. Configuration files for each are shipped in `targets/PROJECTS/GENERIC-NR-5GC/CONF/`. ProtO-RU, an open-source O-RU, is also described.
- **The fronthaul library** is the O-RAN Software Community FHI library, `oran_f_release_v1.0`, with OAI's patch.

**We have not run a 7.2x O-RU.** This section follows OAI's tutorial and source. The rfsim twin of section 6.16.8 we did run. Treat every hardware step as untested in our lab.


Table 6-17: The 7.2x O-RU in the three test modes.

| Mode | What you need | Proves | Does not prove |
|---|---|---|---|
| Simulated | the O-RU's OAI reference file made into an rfsim twin (section 6.16.8) | the cell configuration (grid, TDD, PRACH, CORESET) | DPDK, PTP, the fronthaul, the O-RU |
| Simulated fronthaul | `--phy-test` with the real `fhi_72` block, no O-RU attached | the DPDK/VF set-up and the library build; no S-plane needed | the O-RU and timing |
| Cabled | the O-RU's RF ports into **high-power-rated** attenuators, then a UE SDR or a shield box. An O-RU can deliver several watts per port: budget with P_tx in the +24 to +30 dBm range, so 40 dB attenuators rated 10 W or more, then further attenuation | the whole chain at a known path loss | the air |
| Over the air | authorisation, survey, the O-RU's antennas | coverage | – |

### 6.16.1 Hardware you need

1. **The O-RU.** Choose one from OAI's tested list in a band you may use (most are n77/n78, 3.3–4.2 GHz). Note its firmware version and match it to the tutorial's table.
2. **A server for the O-DU.** OAI's tutorial asks for:
   - Intel Ice Lake or newer, or AMD Genoa or newer;
   - at least 3.0 GHz with **AVX-512** (a CPU instruction set for vector arithmetic);
   - hyper-threading disabled.

   Its examples use 32–36 cores and 128 GB RAM. These are its test machines, not proven minimums.
3. **A NIC** with **hardware PTP timestamping** and **SR-IOV**. **SR-IOV** (Single-Root I/O Virtualisation) splits one physical port into **VFs** (virtual functions) that DPDK can own. OAI has tested Intel X710, XXV710, E810-XXV and E810-C at specific firmware versions. Mellanox cards work with a different DPDK driver (`mlx5_core`, not `vfio-pci`).
4. **A PTP grandmaster** locked to GNSS, and a **PTP-aware switch** acting as a **boundary clock**: it recovers time from the grandmaster and serves it again on its other ports. The tutorial lists the models it used.
5. **Optics or DAC cables** for the NIC, switch and O-RU ports (usually SFP28, 25 Gbit/s).

### 6.16.2 Prepare the O-DU host

**What we are doing.** We are giving DPDK and OAI's real-time threads CPU cores the kernel will not touch, reserving **hugepages** (large 1 GB memory pages DPDK needs), installing a real-time kernel, and disciplining the clock with PTP.

**Before you start.** Define the fronthaul variables. They are chapter-local defaults, which Appendix E and `lab.env` record:

```bash
# on the O-DU host: add to ~/lab.env, adjust, then source it
: "${FH_IF:=ens1f0}"                    # >>> CHANGE: the NIC port facing the fronthaul switch (ip -br link)
: "${FH_VLAN:=9}"                       # >>> CHANGE: the O-RU vendor's C/U-plane VLAN
: "${FH_MTU:=9216}"                     # >>> CHANGE: from the O-RU vendor (1500 or jumbo)
: "${DU_FH_MAC:=00:11:22:33:44:66}"     # >>> CHANGE: the MAC address you give the DU's VF
: "${RU_FH_MAC:=98:ae:71:00:00:01}"     # >>> CHANGE: the O-RU's C/U-plane MAC (from its documentation or M-plane)
: "${FH_DPDK_DRIVER:=vfio-pci}"         # vfio-pci for Intel; mlx5_core for Mellanox
: "${FH_PTP_DOMAIN:=24}"                # >>> CHANGE: your grandmaster's PTP domain number
: "${FH_ISOL_CPUS:=0-15}"               # >>> CHANGE: cores for DPDK/L1/RU threads (see step 1)
: "${FH_HOUSE_CPUS:=16-31}"             # >>> CHANGE: cores left to the kernel
: "${FH_THREAD_POOL:=1,3,5,7,9,11,13,15}"  # >>> CHANGE: OAI's --thread-pool, non-DPDK cores
export FH_IF FH_VLAN FH_MTU DU_FH_MAC RU_FH_MAC FH_DPDK_DRIVER FH_PTP_DOMAIN FH_ISOL_CPUS FH_HOUSE_CPUS FH_THREAD_POOL
```

**Steps.**

1. **Plan the cores.** Run `lscpu | grep -E 'NUMA|Thread|Socket'`. The OAI reference files expect:
   - isolated cores **0, 2, 4** for DPDK/xran;
   - **6** for `ru_thread`;
   - **8** for `L1_rx_thread`;
   - **10** for `L1_tx_thread`;
   - at least 8 more for `--thread-pool`, which may be non-isolated.

   Keep the DPDK and L1 cores on the NIC's NUMA node, from `cat /sys/class/net/$FH_IF/device/numa_node`. If your numbering differs, you will change those core numbers in the configuration (section 6.16.5).

2. **Install a real-time kernel** for your distribution (on Ubuntu, the `linux-realtime` kernel from Ubuntu Pro). Disable hyper-threading in the BIOS, and set the BIOS to maximum-performance mode.

3. **Set the kernel command line.** Edit `GRUB_CMDLINE_LINUX` in `/etc/default/grub`. This is OAI's single-NUMA example with our variables:

   ```text
   isolcpus=$FH_ISOL_CPUS nohz_full=$FH_ISOL_CPUS rcu_nocbs=$FH_ISOL_CPUS kthread_cpus=$FH_HOUSE_CPUS
   rcu_nocb_poll nosoftlockup default_hugepagesz=1GB hugepagesz=1G hugepages=20
   intel_iommu=on iommu=pt mitigations=off skew_tick=1 tsc=reliable nmi_watchdog=0 softlockup_panic=0 audit=0
   ```

   (Write the real numbers, not the variable names: GRUB does not expand them. For AMD use `amd_iommu=on`.) Then run `sudo update-grub` and reboot.

   Each parameter does one job:

   - `isolcpus`/`nohz_full`/`rcu_nocbs` keep the scheduler, timer ticks and RCU callbacks off the listed cores.
   - `kthread_cpus` pins kernel threads elsewhere.
   - `hugepages=20` reserves 20 GB in 1 GB pages.
   - `iommu=pt` allows VFIO passthrough.
   - `mitigations=off` trades CPU security mitigations for latency. Accept that only on a dedicated lab machine.

4. **Disable CPU idle states and NTP:**

   ```bash
   sudo cpupower idle-set -D 0
   timedatectl set-ntp false
   ```

   PTP will discipline the clock instead. Two time services fighting each other is a classic S-plane fault.

5. **Configure PTP** with `linuxptp` (`sudo apt install linuxptp`; OAI tested version 3.1.1). Write `/etc/ptp4l.conf`:

   ```text
   [global]
   domainNumber            24
   slaveOnly               1
   time_stamping           hardware
   tx_timestamp_timeout    50
   logging_level           6
   summary_interval        0

   [ens1f0]
   network_transport       L2
   hybrid_e2e              0
   ```

   Use your `FH_PTP_DOMAIN` and `FH_IF` values. `tx_timestamp_timeout 50` is the tutorial's advice for E810 cards: the default 1 makes them miss timestamps.

   Then start `ptp4l -f /etc/ptp4l.conf` and `phc2sys -a -r -r -n <domain>`, as systemd services exactly as the tutorial's unit files show. `ptp4l` locks the NIC's hardware clock to the grandmaster. `phc2sys` then locks the system clock to the NIC clock.

**Check.**

- `journalctl -u ptp4l -f` shows the port in `SLAVE` state, with an `rms` offset settling to tens of nanoseconds.
- `phc2sys` shows small offsets.
- `cat /proc/cmdline` contains your parameters.
- `grep Huge /proc/meminfo` shows 20 free 1 GB pages.

> **Not verified in our lab:** Check the acceptable PTP offset and path delay for your O-RU against the vendor’s timing requirements.

**If it goes wrong.**

- `ptp4l` never reaches `SLAVE`: wrong domain number, the switch is not PTP-aware on that port, or a software-timestamping NIC.
- `rms` jumps: NTP or chrony is still running, or `skew_tick=1` is missing from the kernel command line.

### 6.16.3 Build DPDK, the fronthaul library and OAI

**What we are doing.** We are building three components in order: DPDK, the O-RAN SC fronthaul library with OAI's patch, and OAI with `-t oran_fhlib_5g`. These are upstream versions pinned by OAI's tutorial. Use them as written, because the patch only applies to that library release.

**Steps.**

1. **DPDK 20.11.9:**

   ```bash
   # on the O-DU host (needs Internet access for the downloads)
   sudo apt install -y wget xz-utils libnuma-dev meson
   cd ~ && wget http://fast.dpdk.org/rel/dpdk-20.11.9.tar.xz
   tar xf dpdk-20.11.9.tar.xz && cd dpdk-stable-20.11.9
   meson build && ninja -C build && sudo ninja install -C build
   ```

2. **The fronthaul library, F release, with OAI's patch.** It needs gcc and g++ 11 or newer:

   ```bash
   git clone https://gerrit.o-ran-sc.org/r/o-du/phy.git ~/phy
   cd ~/phy && git checkout oran_f_release_v1.0
   git apply "$OAI_DIR/cmake_targets/tools/oran_fhi_integration_patches/F/oaioran_F.patch"
   cd ~/phy/fhi_lib/lib && make clean
   WIRELESS_SDK_TOOLCHAIN=gcc RTE_SDK=$HOME/dpdk-stable-20.11.9/ XRAN_DIR=$HOME/phy/fhi_lib make XRAN_LIB_SO=1
   ls -l ~/phy/fhi_lib/lib/build/libxran.so
   ```

   You should see `libxran.so` listed. OAI's driver reports this F release as version `6.1.0` ("F" is the sixth letter).

3. **OAI with the 7.2 library.** This is the same `build_oai` you used in Chapter 4, with a different target:

   ```bash
   cd "$OAI_DIR/cmake_targets"
   export PKG_CONFIG_PATH=$PKG_CONFIG_PATH:/usr/local/lib64/pkgconfig/
   ./build_oai --gNB --ninja -t oran_fhlib_5g --cmake-opt -Dxran_LOCATION=$HOME/phy/fhi_lib/lib
   ldd ran_build/build/liboran_fhlib_5g.so | grep -E 'xran|rte_|not found'
   ```

   You should see `libxran.so` and the `librte_*` libraries resolved, and no `not found` lines. Our kit's OAI patches (Chapter 4) touch MAC, RRC and UE code outside the radio library. Rebuild from the same patched tree.

> **Not verified in our lab:** Build the patched tree with `-t oran_fhlib_5g` and confirm that the fronthaul and modem targets build together.

### 6.16.4 Prepare the fronthaul network and bind DPDK

**What we are doing.** We are creating a VF on the fronthaul port with the DU's MAC address, the O-RU's VLAN and the MTU, then handing it to DPDK. These settings do not survive a reboot. Put them in a script and run it after every boot.

**Steps.**

```bash
# on the O-DU host, after every boot
source ~/lab.env
sudo ethtool -G "$FH_IF" rx 4096 tx 4096        # use the maxima from: sudo ethtool -g $FH_IF
sudo ip link set "$FH_IF" mtu "$FH_MTU"
sudo modprobe iavf
echo 0 | sudo tee /sys/class/net/$FH_IF/device/sriov_numvfs
echo 1 | sudo tee /sys/class/net/$FH_IF/device/sriov_numvfs
sudo ip link set "$FH_IF" vf 0 mac "$DU_FH_MAC" vlan "$FH_VLAN" mtu "$FH_MTU" spoofchk off
export FH_VF_PCI=$(basename "$(readlink -f /sys/class/net/$FH_IF/device/virtfn0)")
echo "VF PCI address: $FH_VF_PCI"
sudo modprobe "$FH_DPDK_DRIVER"
sudo /usr/local/bin/dpdk-devbind.py --bind "$FH_DPDK_DRIVER" "$FH_VF_PCI"
/usr/local/bin/dpdk-devbind.py --status-dev net | grep -A2 'DPDK-compatible driver'
```

You should see the VF's PCI address, for example `0000:c1:11.0`, listed under "Network devices using DPDK-compatible driver".

Two NIC quirks:

- An E810 needs a **different** DU MAC per VF if you create two: one for the U-plane and one for the C-plane.
- Some O-RUs accept only one DU MAC for both planes. Follow the O-RU's notes in the tutorial.

If the O-RU wants untagged traffic, drop `vlan "$FH_VLAN"` and make the switch port an access port in that VLAN.

### 6.16.5 Configure the O-DU from the O-RU's reference file

**What we are doing.** We are starting from OAI's configuration for **your** O-RU model, giving it our identities with the same tool as before, and then setting the fronthaul fields for your hardware.

**Steps.**

1. Adapt the reference. Use `--mode radio`, which keeps the `fhi_72` block:

   ```bash
   source ~/lab.env
   mkdir -p -m 700 "$HOME/ch06-oru"
   python3 "$KIT/book/tools/ch06-adapt-reference.py" --mode radio \
     "$OAI_DIR/targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band77.106prb.fhi72.4x4-vvdn.conf" "$HOME/ch06-oru/gnb.conf"
   ```

   You should see the grid check, for this file a TDD n77 cell with the 2.5 ms DDDSU pattern, plus:

   ```text
     note: fhi_72 kept: set dpdk_devices, ru_addr, mtu, cores and T1a/Ta4 for YOUR O-RU (Section 6.16)
   ```

2. Set the frequencies from your Chapter 5 plan as in section 6.14.2. They must lie inside the O-RU's supported band and carrier range.

3. Edit the `fhi_72`, `L1s` and `RUs` fields. Table 6-18 explains every field. The authority for each value is the O-RU vendor's documentation together with OAI's tutorial.

Table 6-18: The fields of a 7.2x configuration (OAI `fhi_72`, `L1s` and `RUs` sections). Values are from OAI's VVDN reference; yours come from your O-RU.

| Field | Reference value | Meaning and where yours comes from |
|---|---|---|
| `fhi_72.dpdk_devices` | `("0000:c1:11.0", "0000:c1:11.1")` | the VF PCI addresses: U-plane first, then C-plane. One VF for both is allowed if the O-RU accepts it. Use `$FH_VF_PCI`. |
| `fhi_72.system_core` | 0 | an isolated core for DPDK's control threads |
| `fhi_72.io_core` | 1 (tutorial: 4) | an isolated core for the xran I/O thread |
| `fhi_72.worker_cores` | `(2)` | isolated core(s) for xran workers |
| `fhi_72.ru_addr` | `("98:ae:71:04:83:e3", ...)` | the O-RU's U- and C-plane MAC addresses, `$RU_FH_MAC` |
| `fhi_72.mtu` | 9216 | the O-RU's MTU, `$FH_MTU`. The switch must allow it too. |
| `fhi_72.file_prefix` | default `wls_0` | DPDK shared-memory prefix. Change it only to run two DPDK programs. |
| `fhi_72.dpdk_mem_size` | default 8192 MiB | hugepage memory DPDK pre-allocates on NUMA node 0 (0 = on demand) |
| `fhi_72.dpdk_iova_mode` | default `PA` | `VA` is recommended by the tutorial; needs the IOMMU (`iommu=pt`) |
| `fhi_72.owdm_enable` | 0 | eCPRI one-way delay measurement, if the O-RU supports it |
| `fh_config.T1a_cp_dl`, `T1a_cp_ul`, `T1a_up`, `Ta4` | `(285, 470)`, `(285, 429)`, `(125, 350)`, `(110, 180)` µs | the **delay windows**: how early the O-DU must send C/U-plane packets before air time (T1a), and when it expects uplink packets after air time (Ta4). Copy them from the O-RU's documentation. |
| `ru_config.iq_width`, `iq_width_prach` | 9, 9 | BFP compression width; 16 means uncompressed |
| `prach_config.eAxC_offset`, `kbar` | defaults | PRACH antenna-carrier offset and guard. Only change them on vendor advice. |
| `L1s.L1_rx_thread_core`, `L1_tx_thread_core` | 8, 10 | isolated cores for the L1 threads |
| `L1s.phase_compensation` | 0 | 0 if the O-RU compensates phase, 1 if the DU must. It must match the O-RU. |
| `L1s.tx_amp_backoff_dB` | 3 | output level relative to full scale. **From the O-RU documentation only: exceeding it can permanently damage the O-RU.** |
| `RUs.local_rf` | "no" | the radio is remote, behind fronthaul |
| `RUs.nb_tx`, `nb_rx` | 4, 4 | antenna ports; must match the O-RU and the `pdsch_AntennaPorts`/`pusch_AntennaPorts` fields |
| `RUs.ru_thread_core` | 9 (tutorial: 6) | isolated core for the RU thread |
| `RUs.sl_ahead` | 5 | slots the DU works ahead of air time |


4. Activate the O-RU's carrier through its own management interface or the M-plane (section 6.16.7), with the DU's MAC address, the VLAN and the carrier frequency. An O-RU that is not activated sends no uplink packets.

### 6.16.6 Start the O-DU and read the fronthaul counters

**Steps.**

1. **Optional, no O-RU: prove DPDK and the library.** Run the O-DU with artificial traffic. The tutorial says the S-plane is not needed for this:

   ```bash
   cd "$OAI_BUILD"
   sudo ./nr-softmodem -O "$HOME/ch06-oru/gnb.conf" --thread-pool "$FH_THREAD_POOL" --phy-test
   ```

2. **With the O-RU** (PTP locked, O-RU activated):

   ```bash
   sudo ./nr-softmodem -O "$HOME/ch06-oru/gnb.conf" --thread-pool "$FH_THREAD_POOL" > "$HOME/ch06-oru/gnb.log" 2>&1
   ```

3. Read the counters the PHY prints. A healthy 4×2 configuration looks like the tutorial's example:

   ```text
   [NR_PHY]   [o-du 0][rx   24604 pps   24520 kbps  455611][tx  126652 pps  126092 kbps 2250645][Total Msgs_Rcvd 24604]
   [NR_PHY]   [o_du0][pusch0   10766 prach0    1536]
   [NR_PHY]   [o_du0][pusch1   10766 prach1    1536]
   ```

   - The first line counts packets **from** the O-RU (rx) and **to** it (tx).
   - The PUSCH and PRACH counters per receive port must be equal across ports.

**Check.**

- Non-zero rx counters.
- Equal per-port PUSCH/PRACH counters.
- No timing warnings.
- Then the usual gates of section 6.12: NG Setup, scheduling, and an independently observed SSB, from the O-RU's antenna side.

**If it goes wrong.**

Table 6-19: 7.2x symptoms (OAI tutorial), with cause and fix.

| Symptom | Cause | Fix |
|---|---|---|
| rx counters near 0, all PUSCH/PRACH 0 | the O-RU is not sending: wrong DU MAC or VLAN, or the carrier is not activated | check the O-RU's configured DU MAC and VLAN and its activation; mirror the switch port and confirm packets, MAC and VLAN tag |
| `Received Time doesn't correspond to the time we think it is` and `Jump in frame counter` (jumps of 5–40 frames) | the S-plane is not working: DU and RU disagree about time | check `ptp4l`/`phc2sys` for jumps in the last hour; disable NTP; pin the PTP processes to an isolated core |
| unequal per-port counters | packets lost on some eAxC streams | NIC ring sizes (`ethtool -G`), MTU mismatch along the path, CPU isolation |
| O-RU damage or alarms after a power change | `tx_amp_backoff_dB` or `att_tx` beyond the O-RU's limit | stop; restore the vendor value. Never raise output without the vendor's scaling table. |

### 6.16.7 M-plane (optional)

OAI can configure some O-RUs itself over the M-plane, instead of you using the vendor's tools: interfaces, C/U-planes, antennas and carriers, plus performance counters every 10 s. It needs:

- `libyang` and `libnetconf2`;
- a build with `-t oran_fhlib_5g_mplane`;
- a DHCP server that gives the O-RU its address and tells it where the NETCONF client is (DHCP option 43 or 143);
- an `fhi_72` block with `du_key_pair`, `du_addr`, `vlan_tag`, `ru_username` and `ru_ip_addr`.

OAI's reference M-plane files are `gnb.sa.band78.273prb.fhi72.4x4-benetel550-mplane.conf` and a two-RU Benetel 650 variant. The tutorial's M-plane section is the procedure. Begin without the M-plane: one fewer moving part.

### 6.16.8 Run the O-RU's configuration as an rfsim twin first

**What we are doing.** We are checking the cell part of the O-RU configuration in the RF simulator before buying or connecting anything. In `--mode rfsim`, `ch06-adapt-reference.py` replaces the `fhi_72` block and the remote `RUs` section with a local simulator RU, and removes the core pinning. The cell (band, grid, TDD pattern, PRACH, CORESET) stays exactly as the O-RU file has it.

```bash
source ~/lab.env
python3 "$KIT/book/tools/ch06-adapt-reference.py" --mode rfsim \
  "$OAI_DIR/targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band77.106prb.fhi72.4x4-vvdn.conf" "$HOME/ch06-oru-twin/gnb.conf"
```

You should see notes that the 7.2x block was replaced and the core pinning removed. Then:

```text
  band n77 (TDD), 106 PRB x 30 kHz = 38.16 MHz grid
  point A 4030.6800 MHz (668712); centre 4049.7600 MHz; SSB 4049.7600 MHz (669984) at 30 kHz
  OAI will derive k_SSB = 0, offsetToPointA = 86
  centre on the n77 channel raster: yes
  TDD pattern 2.5 ms = 5 slots: DDDSU (S = 6 DL + 4 guard + 4 UL symbols)
    share of symbols: DL 68.6 %  UL 25.7 %  guard 5.7 %
  PRACH configuration index 159 is read from TS 38.211 Table 6.3.3.2-3 (unpaired/TDD)
  CORESET#0 index 11 (check its fit with: ch05-bands.py plan ...)
CHECK PASSED: grid, SSB offsets and duplex pattern are consistent (this is not a licence)
```

Run it as in section 6.13.1. We ran this twin with the pinned build (loopback, no core) and the UE flags the gNB printed, `-C 4049760000 -r 106 --numerology 1 --band 77 --ssb 516`. The UE detected the cell, decoded SIB1, completed random access and received RRCSetup. Note that PRACH index 159 here is format B4 in the unpaired table: one 12-symbol occasion per frame in subframe 9. At 30 kHz the single PRACH slot of a subframe is its second slot, slot 19, which the 2.5 ms DDDSU pattern makes a U slot.

> **With an AI agent.** 7.2x set-up is mostly host preparation. An agent is useful, but must not change the boot configuration or the O-RU without you.
>
> ```text
> Read $OAI_DIR/doc/ORAN_FHI7.2_Tutorial.md and the reference configuration for my
> O-RU model <file>. Produce, without running anything: (1) my core plan from
> lscpu and the NIC's numa_node, (2) the exact GRUB_CMDLINE_LINUX line, (3) the
> ptp4l.conf for my interface and domain, (4) the VF/DPDK script with my lab.env
> values, (5) a filled Table 6-18 for my O-RU with the source of every value.
> Then make the rfsim twin with book/tools/ch06-adapt-reference.py and show its
> check. Do not edit /etc/default/grub, do not reboot, do not touch the O-RU, do
> not change tx_amp_backoff_dB or att_tx.
> ```
>
> You review the plan against the O-RU vendor's documents, edit GRUB, reboot, cable the fronthaul and activate the O-RU yourself. Never let an agent raise an O-RU's output level.

## 6.17 Keep the RAN/radio fault history beside the bench

**What we are doing.** Use the fault register to choose a discriminating next check. **Overrun** means receive data arrived faster than the software consumed it. An **assertion** deliberately stops on a condition the program cannot handle safely.

**Why.** The table below groups the radio faults that affect commissioning. A visible symptom can cross radio, core, transport and handset boundaries. Test one cause at a time and record the first failing gate.

Table 6-20: RAN/radio fault routing, with the next action owned by this or a following chapter.

| Register | Symptom → source-backed cause → action |
|---|---|
| R1 | Inoperable after firmware update → mismatched firmware/FPGA → restore the matched pair, section 6.4. |
| R2 | Abort on transform size → `-E` selects three-quarter sampling → omit `-E` for this waveform. |
| R3–R4 | n78 overruns or no handset visibility → driver TDD switching/unsuitable antennas → use the demonstrated n1 FDD baseline and band-correct RF front end. |
| R5 | Calibration/gain limitations → missing analogue/DC calibration → section 6.5; this driver deliberately selects manual gain, so tables do not imply automatic gain control. |
| R6 | Software UE filter too narrow, SSB boundary rejected or silent PRACH → three UE source defects → Chapter 4 already restored `nrue-rf-bandwidth.patch`, `nrue-ssb-frame-edge.patch`, `nrue-prach-amplitude.patch`; Chapter 7 explains their radio consequences. |
| R7 | UE retune stalls sample stream → hardware frequency-offset correction → Chapter 7's `--cont-fo-comp 1` digital correction path. |
| R8 | Synchronises but SIB1 fails at the old lower carrier → external interference on scheduled data resources → redo Chapter 5's full-channel survey. |
| R9 | MCS 0, BLER 3–7% → clipping/low RX setting in the recorded combination → section 6.9, changing one reviewed level at a time. |
| R10–R12 | Late samples, USB disappearance, cell killed by a utility → weak host supply, board heat/power or opening an owned radio → sections 6.4–6.5 and 6.10. |
| R13–R14 | Overlapping CORESET assertion or failed two-PLMN setup → unsupported configuration in this path → section 6.7. |
| R15 | Re-establishment crash with `Could not encode CellGroup` → RRC recovery defect → Chapter 4's restored fallback patch; inspect the existing patch before changing radio gains. |
| R16 | Process alive, scheduling/SSB stops → unresolved scheduler-hang cause in the recorded case → retain evidence; watchdog detects missing markers but is not a root-cause fix. |
| R17–R24 / D1–D8 | Later session/QoS/voice crashes or broken media → protocol defects → Chapter 9 explains the already restored fixes; they do not justify skipping this chapter's physical gates. |

No new OAI patch is applied in this chapter. The three UE patches were opened alongside their deployed functions during source review: `nrue_init_openair0()` in `executables/nr-ue-ru.c`, around lines 315–328, now calls `get_samplerate_and_bw()`; `nr_scan_ssb()` in `openair1/PHY/NR_UE_TRANSPORT/nr_initial_sync.c`, around lines 322–330, sizes the search buffer across remaining frames; `generate_nr_prach()` in `openair1/PHY/NR_UE_TRANSPORT/nr_prach.c`, around lines 56–64, takes linear amplitude from `ue->prach_vars[gNB_id]->amp`. This matters before Chapter 7, but is not an instruction to apply them twice.

**Before you start.** Keep the failed run intact.

**Steps.**

1. Identify the failed gate and quote the actual error from its retained log.
2. Inspect the owning layer using the source paths in this chapter. Change one relevant thing within the agreed maintenance and radio permissions.
3. Record a new attempt under a new evidence path.

**Check.** Repeat that same gate before proceeding. The command and expected observation belong to the failed section; a fix is accepted only when that section's gate passes.

**If it goes wrong.** If the proposed cause cannot explain the observed boundary, keep it as a hypothesis rather than rewriting it as fact.

> **With an AI agent.** Use a read-only fault-analysis task with this table and the retained evidence.
>
> ```text
> Map this actual failure to the earliest failed Chapter 6 gate and the
> source fault register. Distinguish confirmed cause from hypothesis. Show
> the smallest next human-run check. Do not apply patches, restart services,
> change RF settings or overwrite the failed run.
> ```

## 6.18 Chapter gates, terms and hand-off

The completed chapter leaves a deliberately narrow result: a physical cell, connected to the core and independently observed. Keep this checklist with its evidence paths:

- [ ] Exact SDR model, ports, image pair and driver recorded; provisional specifications resolved for the actual hardware.
- [ ] Correct OAI family link and dependencies; reviewed build with E2 disabled.
- [ ] Private serial selection; no board opened while owned by a modem.
- [ ] Suitable USB/network transport and supply; board-specific calibration where required.
- [ ] Authorised RF arrangement, power calculation and frequency plan checked by the human.
- [ ] Complete private configuration reviewed, including one PLMN, both point-A fields, CORESET#0 7 and PRACH 98.
- [ ] Launcher/adaptation reviewed, syntax checked, capture interface correct and stop path known.
- [ ] Current NG Setup, advancing frame/slot and independently observed expected SSB/PCI.
- [ ] Warm-up observation retained and cell stopped cleanly after the commissioning window.
- [ ] rfsim twin of the exact configuration passed: Cell Detected, SIB1 decoded, RA succeeded, RRCSetup (section 6.13.1); UE flags copied from the gNB's own log line.
- [ ] If the parts exist: cabled bench passed with a written power budget and recorded cabled gains (section 6.13.2) before any over-the-air run.
- [ ] Duplex understood: FDD/TDD follows from the band; for TDD the pattern, PRACH table and radio's TDD behaviour checked (section 6.14).
- [ ] Radio, antennas and sample rate reach the planned band and width (Table 6-15); FR2 and 7.2x O-RU paths only after their twins pass (sections 6.15, 6.16).

### 6.18.1 Terms introduced in this chapter

- Test mode; rfsim twin; conducted (cabled) bench; SMA; DC block; compression — the three ways a RAN step is run; a simulator copy of the exact radio configuration; radios joined by coax through attenuators; small threaded RF connector; RF-passing, DC-blocking part; overload where output stops following input.
- TDD pattern; special slot; guard period; D/S/U; period index; paired/unpaired PRACH table; N_TA,offset — repeating DL/switch/UL schedule; mixed slot with DL symbols, guard and UL symbols; silent symbols for switching; downlink/special/uplink slots; dl_UL_TransmissionPeriodicity value; FDD/TDD PRACH configuration tables; fixed receive timing offset (25600 Tc in FR1).
- GPSDO-aligned frame timing; cross-link interference — common time reference so neighbouring TDD cells switch together; one cell's downlink landing in another's uplink.
- FR2; numerology 3; beam management; analogue beamforming; PT-RS; IF; mmWave converter — millimetre-wave range; 120 kHz spacing with 125 µs slots; choosing and tracking SSB beams; RU-applied fixed beams; phase-tracking reference signal; intermediate frequency; up/down-converter between IF and 24–40 GHz.
- O-RU; O-DU; split 7.2x; Category A/B; C/U/S/M-plane; eCPRI; BFP; VLAN; jumbo frame — O-RAN radio unit; distributed unit; low-PHY-in-RU split; without/with precoding in the RU; control, user, synchronisation and management planes; fronthaul message protocol; block floating point compression; tagged virtual LAN; Ethernet frame above 1500 bytes.
- PTP (IEEE 1588); grandmaster; boundary clock; SyncE; LLS-C1–C4; ptp4l; phc2sys — precision time protocol; GNSS-locked time source; switch re-serving PTP; frequency over Ethernet; O-RAN timing arrangements; PTP daemon; system-clock follower.
- DPDK; SR-IOV; VF; vfio-pci; hugepages; isolcpus/nohz_full/rcu_nocbs; real-time kernel; AVX-512; NETCONF; YANG; T1a/Ta4 — kernel-bypass packet library; NIC partitioning; virtual function; user-space device driver; large memory pages; CPU isolation boot options; low-latency kernel; vector instruction set; management protocol; data-model language; fronthaul delay windows.
- 5G; NR; gNB; cell; UE; RAN — fifth-generation networking; its radio technology; base station; radio coverage/configuration; user endpoint; radio access network.
- SDR; OAI; driver; host library; shared library; symbolic link; runtime loading — programmable radio hardware; radio implementation; device-control code; computer-side device API; loadable code; filesystem reference; selecting code at startup.
- Functional split; split 8; 7.2x; monolithic; CU; DU; RU; O-RU; fronthaul — processing boundary; sample-level split; lower-PHY split; combined deployment; central, distributed and radio units; O-RAN radio unit; DU/radio connection.
- O-RAN; E2; RIC; service model — open RAN architecture/interfaces; controller interface; RAN controller; its data/control vocabulary.
- PHY/L1; MAC; RLC; PDCP; RRC; SDAP — waveform processing; resource scheduling; radio-link control; packet convergence; radio connection control; service-flow mapping.
- ADC; DAC; I/Q; sample rate; Msps; RF; Hz; kHz; MHz; GHz; FFT — analogue/digital converters; complex signal components; sampling frequency; million samples/s; radio frequency; cycles/s; thousand, million and billion cycles/s; time/frequency transform.
- Bandwidth; bit; full duplex; half duplex; FDD; TDD; n1; FR1 — simultaneous frequency width; binary digit; simultaneous or alternating TX/RX; frequency- or time-separated duplex; selected paired NR band; lower NR frequency range.
- TX; RX; dB; dBm; EIRP; attenuator; antenna; duplexer; isolation; termination — transmission; reception; ratio; milliwatt-relative power; radiated-power equivalent; path loss device; radiation coupling device; frequency-selective combining device; unwanted-path suppression; matched load.
- USRP; UHD; libbladeRF; LimeSuite; SoapySDR; daughterboard; 10 GbE — radio family; its driver; bladeRF driver library; Lime driver library; radio abstraction API; interchangeable RF module; 10-Gbit/s Ethernet.
- Firmware; FPGA; gateware; SPI flash; autoload; SHA-256; NIOS; LED; Si5338 — device-controller software; programmable logic; its image; persistent board memory; boot-time image loading; file checksum; FPGA soft processor; status light; board clock generator.
- GPSDO; 10 MHz reference; PPS; clock source; time source; ppm — satellite-disciplined oscillator; frequency reference; epoch pulse; frequency basis; timestamp basis; fractional frequency-error unit.
- USB; root hub; powered hub; SuperSpeed; udev; DC; calibration table; IQ imbalance; LO — peripheral bus; root device-tree connection; independently powered hub; USB 3 mode; Linux device permissions; constant offset; measured corrections; component mismatch; mixing oscillator.
- PLMN; MCC; MNC; TAC; NSSAI; S-NSSAI; SST; SD; PCI; NR cell identity; gNB ID — network identity; country/network codes; tracking area; slice-selection information; one slice identity; slice type/differentiator; physical cell identifier; large cell identifier; base-station identifier.
- SCS; numerology; PRB; point A; ARFCN; raster; channel raster; synchronisation raster; GSCN; BWP; RIV — subcarrier separation; spacing index; twelve-subcarrier block; common-grid origin; channel number; frequency grid; permitted channel references; SSB search references; sync channel number; operating bandwidth part; encoded block start/length.
- SSB; PSS; SSS; PBCH; DMRS; MIB; SIB1; CSI-RS; SRS — synchronisation block; primary/secondary synchronisation sequences; broadcast channel; demodulation reference; master/system broadcast information; downlink channel-state reference; uplink sounding reference.
- CORESET; PDCCH; PDSCH; search space; bitmap — control-resource set; downlink control/shared channels; control-search timing/resources; encoded set of bits.
- PRACH; Msg1; Msg3; preamble; PUSCH; PUCCH; FDM; CB; ZCZ; hopping; timing advance — access channel; first/later access messages; known access sequence; uplink shared/control channels; frequency multiplexing; contention-based access; correlation-separation setting; sequence changes; uplink alignment compensation.
- SNR; RSRP; DTX; OFDM; MCS; BLER; clipping; backoff; overrun; assertion — signal/noise ratio; reference power; discontinuous-transmission detection; multicarrier modulation; coding/modulation choice; block failure fraction; truncated peaks; amplitude reduction; unread receive data; enforced program condition.
- AMF; SMF; UPF; N2; N3; NGAP; NG Setup; F1; NG-U; GTP-U; GPRS — access manager; session manager; packet forwarder; core control/user interfaces; control protocol/setup exchange; CU–DU interface; next-generation user plane; packet tunnel; historical packet-service name.
- IP; IPv4; UDP; TCP; SCTP; LAN; network interface; bind address; loopback; WireGuard — network addressing; four-octet version; datagram/byte-stream/message transports; local network; host connection; local socket endpoint; same-host network path; encrypted tunnel.
- QoS; DRB; ciphering; integrity; IMSI; PWS — traffic treatment; radio user-data bearer; confidentiality; alteration detection; subscriber identity; public-warning broadcasts.
- CPU; governor; real-time; affinity; frame; slot; subframe; ms; k2; systemd; SIGINT/SIGTERM/SIGKILL — processor; frequency policy; deadline requirement; allowed CPU set; radio timing intervals; millisecond; uplink grant-to-transmission slot delay; service manager; interrupt/terminate/forced-stop signals.
- API — application programming interface, the calls one software component offers another.
- CLI; package; CMake; Ninja; ASN.1; libconfig; renderer; watchdog; pcap; dumpcap; PHY scope; NumPy — terminal interface; software bundle; build configurator/executor; protocol-structure notation; configuration syntax; template generator; liveness supervisor; packet recording; capture utility; physical-layer viewer; numerical Python library.
- AWGN — additive white Gaussian noise, the named simulator channel model.
- Ethernet; emissions mask; C++; structure member — network-link technology; power-versus-frequency-offset limit; compiled language used by the UHD/Lime drivers; named field in a data type.
- Core; port; GB; W; V; USB-C; ferrite bead; regular expression — access/session/packet network functions; numbered transport endpoint; billion bytes; power unit; electrical-potential unit; reversible connector format; inductive filter component; text-matching pattern.

### 6.18.2 Sources and limits of verification

- Kit sources include the [n1 reference configuration](../ran/config/gnb/laptop-gnb-band1-bladerf-2165-00101.conf), [site template](../ran/site/gnb-site.conf.tmpl), [site renderer](../ran/site/render-gnb-conf.sh), [frequency calculator](../ran/site/nr-arfcn.py), [launcher](../ran/scripts/5g-up.sh), [stop script](../ran/scripts/5g-down.sh) and [SSB probe](../tools/ssb_probe.py). Section 6.4 covers board setup and calibration.

- Deployed OAI source based on tag 2026.w11 (commit `c1462838`): the radio loader and family drivers, build selector, RF mapper, configuration defaults, one-PLMN checks, CORESET and PRACH tables, and scheduler assertion. UE and recovery changes are listed in [Appendix A](appendix-a-patch-series.md).

- OAI `openair2/RRC/NR/MESSAGES/ASN.1/nr-rrc-17.3.0.asn1` for the timing-offset enumeration. See section 6.10 for host CPU allocation.

- OAI `common/utils/nr/nr_common.c` (`get_frame_type()`, `set_default_nta_offset()`, `nr_bandtable[]`), `openair2/GNB_APP/gnb_config.c` (`fix_scc()`), `openair2/LAYER2/NR_MAC_COMMON/nr_mac_common.c` (PRACH and CORESET#0 tables), `executables/nr-ru.c` (IF tuning and timing offset), `radio/rfsimulator/simulator.cpp` (list-form parameters), `doc/analog_beamforming.md`, `doc/ORAN_FHI7.2_Tutorial.md` and the reference configurations under `targets/PROJECTS/GENERIC-NR-5GC/CONF/` and `ci-scripts/conf_files/`.

### 6.18.3 Where we go next

Chapter 7 uses the second SDR as a software UE to decode broadcast information, perform access, register and carry packets through the cell. Passing this chapter narrows that next investigation: the gNB has a working core-control path, continues scheduling, and emits the intended observable synchronisation signal.

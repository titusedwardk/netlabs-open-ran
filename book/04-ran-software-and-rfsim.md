# Chapter 4 — RAN software and a first test without a radio

```bash
# on every host used in this chapter
source ~/lab.env      # every terminal, every host, every chapter
```

**At the end:** you will have the pinned, patched **OAI (OpenAirInterface)** radio software, both its base-station and subscriber-device executables, and evidence of one subscriber establishing a packet session through Chapter 3's live core. The link between the two modem processes carries simulated samples. No physical radio is needed.

**Time needed:** reserve half a day for the source tour, patch review and first build, then a separate quiet test window. This is a planning allowance. The portable-build wrapper estimates 30–60 minutes for compilation; caches, memory, processors and downloads change the actual duration. An offline installation also requires the source objects, packages and artefacts to have been transferred beforehand.

**Hardware needed:** the prepared Linux **RAN (Radio Access Network)** host, meaning the computer that runs radio-access processing; the working core server; and a workstation or another terminal for observation. The native build history used a host with 16 GB of memory and eight build jobs. **GB (gigabyte)** is a decimal memory/storage unit. The two software modems can share the RAN host for this exercise. Leave **SDRs (software-defined radios)**, boards whose waveforms are processed substantially in software, unused.

**Depends on:** Chapter 0's variables and evidence rules, Chapter 1's address plan, Chapter 2's direct-LAN foundation and transport gate in section 2.11, and Chapter 3's core gates in section 3.5 and SIM3 provisioning in section 3.7. **LAN (Local Area Network)** means the local network connecting the hosts. **SIM (Subscriber Identity Module)** means the subscriber-identity/authentication module; the OAI UE emulates its necessary data in a file. Do not put SIM3 into a phone or use its identity in another running test.

**Test modes.** A **test mode** chooses the sample/signal path between the **gNB (next-generation Node B)**, the base station, and **UE (User Equipment)**, the subscriber device. **FDD (Frequency Division Duplex)** uses separate uplink and downlink frequencies; **TDD (Time Division Duplex)** uses separate times on a shared carrier. The baseline below is our band n1 FDD waveform. Section 4.9.2 adds a complete n78 TDD reference variant; section 4.9.3 adds the higher-frequency n257 simulation. **Conducted** means signals pass through protected cables or a phone's screened enclosure; **OTA (over the air)** means radiating through antennas.

**TCP (Transmission Control Protocol)** supplies an ordered byte stream. **PHY (physical layer)** generates and decodes radio waveforms. A **PRB (Physical Resource Block)** groups twelve adjacent subcarriers, the parallel frequency components of the waveform. **Numerology** selects their spacing and slot timing. These quantities describe the waveform even when its sample path is simulated.

**Hz (hertz)** means cycles per second; **kHz (kilohertz)**, **MHz (megahertz)** and **GHz (gigahertz)** multiply that unit by one thousand, one million and one billion respectively. **Msps (million samples per second)** counts complex samples here, separately from the radio carrier frequency. **dB (decibel)** expresses a logarithmic power ratio; **dBm** expresses power relative to one milliwatt. Subtracting a path loss in dB from source power in dBm gives the receiver power in dBm used in the conducted calculations.

**RSRP (Reference Signal Received Power)** measures the cell's reference-signal power; **SNR (Signal-to-Noise Ratio)** compares signal with noise. They support calibration, but neither replaces a receiver-protection budget before startup.

Table 4-1: Test modes. Preparation and core gates stay common; physical launch is deferred until Chapters 6 and 7's safety/hardware gates pass.

| Mode | What you need | What changes in the commands (flags, gains, config file) | Proves | Does not prove |
|---|---|---|---|---|
| Simulated | OAI binaries, Chapter 3 core and SIM3; no SDR | Section 4.8 uses `--rfsim` on both modems; gNB server is `server`, UE peer is `127.0.0.1` on TCP 4043. Section 4.9.1 adds `options = ("chanmod")` and `--telnetsrv`; section 4.9.2 selects the n78 files and UE grid. Section 4.9.3 instead uses `ch04-rfsim-fr2/gnb.conf` and UE `-r 66 --numerology 3 --band 257 -C 27975360000 --CO 0 --ssb 48`, retaining both `--rfsim` flags and the indexed server/client addresses. | OAI waveform/protocol processing, core integration and bound subscriber packets. | Physical RF, hardware switching/deadlines, USB throughput or handset firmware. |
| Cabled / conducted | Two prepared SDRs, independently protected DL/UL paths, or phone in a shield box | Remove `--rfsim`, all `--rfsimulator...` and experimental telnet flags. gNB adds `'--RUs.[0].sdr_addrs' "*:serial=$SDR_SERIAL"`; UE adds `--usrp-args "*:serial=$UE_SDR_SERIAL"`. Use section 1.8.7's measured cabled gains and section 4.10.1's exact mapping. | Real PHY, sample-stream timing and driver/patch operation in a contained path. | OTA propagation, neighbouring-cell interference or guaranteed enclosure isolation. |
| Over the air | Authorised spectrum, Chapter 5 survey, suitable antennas and hardware gates | Same hardware backend; authorised OTA gains replace conducted settings. Chapter 6 uses `5g-up --tx-att "$TX_ATT" --rxgain "$RX_GAIN" --backoff "$TX_BACKOFF_DB"`; Chapter 7 supplies the physical UE command. | Actual link/device operation under the recorded conditions. | Universal coverage, another band or a different TDD pattern. |

The simulator carries complex radio samples over it, not application packets directly. Our sample-processing evidence is simulated and our physical UE/phone evidence is OTA. No conducted run is recorded. The illustrative budget `0 dBm - 60 dB - 2 dB = -62 dBm` in section 1.8.7 must be replaced with measured output, guaranteed losses and actual receiver limits in **both** directions.

The table's physical selector examples apply to the commissioned bladeRF-class lower-frequency path. They do not turn that hardware into a 28 GHz radio. Section 4.9.3 keeps the n257 grid but defers physical-backend, converter/array and calibrated-gain selection to section 6.15; a compatible radio using **split 7.2x**, a processing boundary inside the PHY, follows section 6.16. Removing `--rfsim` alone is never a higher-frequency hardware procedure.

For every gNB/UE action in sections 4.6–4.9, use the modes in this order: **simulated**, the complete procedure printed here; **cabled / conducted**, the same software/subscriber/core gate with section 4.10.1's hardware substitutions only after Chapters 6–7; **over the air**, the same hardware procedure after survey and authority. The baseline FDD n1 grid keeps its -190 MHz UL offset and carries no TDD pattern. The n78 variant uses zero frequency offset, 30 kHz/106 PRB and an explicit direction pattern. Never run either physical branch simply to complete this software chapter.

## 4.1 Understand the software you are about to build

**What we are doing.** We are locating the code between a subscriber's application packet and the core. **5G** is the fifth generation of mobile networking. **NR (New Radio)** is its radio technology. **SA (Standalone)** means NR connects directly to a 5G core without relying on a previous-generation radio network. Our core implementation is **Open5GS**, installed in Chapter 3. OAI is an open-source implementation of radio processing and cellular protocol stacks, organised here as the `openairinterface5g` repository. The local OAI repository supplies the radio side; installing it does not install or replace Open5GS.

A **gNB (next-generation Node B)** is the NR base station. A **UE (User Equipment)** is the subscriber device. Here the UE is a Linux process, not a handset. A **softmodem** implements modem processing in software. The gNB program is `nr-softmodem`; the UE program is `nr-uesoftmodem`. A **binary** is the compiled executable or library produced from source text. Building only the gNB leaves us unable to perform the independent subscriber-side check. The fault register records that omission as a methodological failure: waiting for a SIM while the available software UE target had not been built.

A **patch** is a file recording text changes to source or configuration. **AI (artificial intelligence)** coding agents can help inspect such changes, but their explanations need the same source and runtime checks as a human's.

**Why.** Layer names make symptoms useful. Synchronising to a cell, authenticating a subscriber and forwarding an application packet are different successes. A source patch that repairs one cannot be assumed to repair the others. We first learn which directory and process own each part, then use those boundaries in the gates.

**RF (radio frequency)** refers to the physical radio signal. **IP (Internet Protocol)** addresses packets. **Uplink** means UE towards network; **downlink** means network towards UE. `openair1/` contains **PHY (Physical Layer)** processing: generating and decoding waveform samples, synchronisation, channel estimation and error correction. **Baseband** is the digital representation used before conversion to physical radio frequencies. An **I/Q sample** contains in-phase and quadrature components, the two numbers representing a complex signal sample. A received packet cannot become a decoded radio message until this lower processing succeeds.

`openair2/` contains much of **Layer 2**, the layers above waveform processing, and **RRC (Radio Resource Control)**, which creates and manages the radio connection. **MAC (Medium Access Control)** assigns radio resources and handles control elements. **RLC (Radio Link Control)** handles radio-link data units, segmentation and configured retransmission behaviour. **PDCP (Packet Data Convergence Protocol)** handles convergence functions such as sequencing and configured security above RLC. **SDAP (Service Data Adaptation Protocol)** maps quality-of-service flows to data radio bearers. A **DRB (Data Radio Bearer)** is a configured radio user-data path. **QoS (Quality of Service)** describes the treatment required for traffic; it is not a second IP destination.

`openair3/` contains core-facing and subscriber/core signalling, including **NGAP (NG Application Protocol)** and **NAS (Non-Access Stratum)**. NGAP runs between gNB and core access management. NAS runs logically between UE and core, with the gNB carrying it. RRC and NGAP are therefore not alternate names for subscriber authentication. `openair2/COMMON/` also defines messages passed between these components; directory boundaries are helpful, not a claim that each protocol has only one file.

`executables/` contains process entry points and runtime integration. In particular, `nr-softmodem.c`, `nr-gnb.c`, `nr-ru.c` and `nr-ue-ru.c` organise modem operation. `radio/` contains the device libraries for hardware and simulated samples. `cmake_targets/` contains the build wrapper, dependency helpers and generated build area. The top-level `CMakeLists.txt` describes how source files become targets. `doc/` supplies the local upstream documentation; `ci-scripts/conf_files/` supplies example configurations. **CI (Continuous Integration)** means automated checks of software changes. Examples must still be reconciled with our core addresses, identities and pinned code.

![Figure 4-1: OAI layers and execution paths](images/diagrams/ch04-layers-and-threads.svg)
*Figure 4-1: Logical layers and selected real execution paths in the monolithic OAI gNB. Protocol layers are not one-thread-per-layer assignments.*

A **thread** is an execution stream within a process. A **queue** transfers work between execution streams. The local `executables/nr-gnb.c`, `L1_rx_thread()`, pulls from `gNB->resp_L1`, calls `rx_func(info)` and releases the queue element. In `rx_func()`, the code calls `phy_procedures_gNB_uespec_RX()` and then `gNB->if_inst->NR_UL_indication(&UL_INFO)`, which supplies uplink results to the higher processing/scheduler path. It posts completion on `L1_rx_out`. `L1_tx_thread()` waits on `L1_tx_out` and calls `tx_func()`. `executables/nr-ru.c`, `ru_thread()`, coordinates the radio-unit side. A **radio unit** is the sample-facing part of this architecture; its presence in software does not mean an external radio board has been opened.

These are actual function and queue names. They do not imply a fixed processor count or that every configuration enables the same thread arrangement. **CPU (Central Processing Unit)** is the processor executing these jobs. Thread priority and CPU placement affect execution deadlines later; a diagram cannot prove that the host meets them. A software simulator may run slower or faster than real time, unlike a physical sample stream tied to a clock. **SSB (Synchronisation Signal Block)** is the block the UE finds for initial cell synchronisation and broadcast decoding.

The gNB also has signalling tasks. Their messages connect RRC, NGAP and transport handling without turning every protocol into a synchronous function call. The UE has its own PHY, MAC/RRC and NAS state. A green core dashboard is not evidence that either modem has decoded a synchronisation block.

### 4.1.1 How the executable reaches a device

A **shared library** is code loaded or linked for use by another program. A **symbolic link** is a filesystem reference to another name. `radio/BLADERF/CMakeLists.txt` builds `oai_bladerfdevif` and creates the link:

```text
liboai_device.so -> liboai_bladerfdevif.so
```

The exact CMake command is:

```text
COMMAND ${CMAKE_COMMAND} -E create_symlink liboai_bladerfdevif.so liboai_device.so
```

The USRP implementation uses its own `liboai_usrpdevif.so` behind the same generic name. **USRP (Universal Software Radio Peripheral)** names that hardware family. **bladeRF** names the other hardware family used by the kit. A **device interface** is the common set of operations through which the modem starts, reads and writes its selected backend. It is not the Linux network interface used to reach the core.

Chapter 6 section 6.16 supplies a third radio route: an **O-RAN (Open Radio Access Network)** **O-RU (O-RAN Radio Unit)** using OAI's `fhi_72` library. Its **fronthaul**, the link between distributed processing and the radio, crosses the split-7.2x boundary rather than the **split-8** SDR sample boundary. That route needs a compatible radio, precision timing, a suitable packet-processing network interface and reserved CPU resources. Its hardware procedure follows the local `doc/ORAN_FHI7.2_Tutorial.md`; we have not run it. Section 4.9.3 defines its additional terms, while section 6.13.1 explains why an rfsim twin replaces that physical fronthaul and proves none of its timing or hardware behaviour.

`radio/COMMON/common_lib.h` defines `OAI_RF_LIBNAME` as `"oai_device"` and `OAI_RFSIM_LIBNAME` as `"rfsimulator"`. In `common_lib.c`, `load_lib()` starts with the normal device name, then makes this selection:

```c
} else if (IS_SOFTMODEM_RFSIM && flag == RAU_LOCAL_RADIO_HEAD) {
  deflibname=OAI_RFSIM_LIBNAME;
  shlib_fdesc[0].fname="device_init";
```

Later it calls `load_module_shlib(devname,shlib_fdesc,1,NULL)` and invokes the resolved initialisation function. **Runtime loading** means that selection happens as the process starts. `--rfsim` selects the RF simulator through this mechanism. It does not require replacing the bladeRF symbolic link with a simulator link. A build can contain both libraries. That distinction prevents a misleading test: `ldd liboai_device.so` can resolve bladeRF even while an RF-simulator run correctly loads `librfsimulator.so` instead.

![Figure 4-2: Device-library selection](images/diagrams/ch04-device-library.svg)
*Figure 4-2: The generic hardware link and the runtime RF-simulator selection are two branches of the same device-loading mechanism.*

> **With an AI agent.** This is a read-only source task. Give the agent this chapter, the inventory and the local OAI path; let it inspect code, not devices.
>
> ```text
> Trace nr-softmodem's device loading and the L1 receive/transmit queues at
> this pinned source revision. Quote paths, function names and surrounding
> lines. Explain which branch --rfsim takes. Do not run a modem, probe an SDR,
> install packages, contact the core or change the source tree. Distinguish
> logical protocol layers from threads actually created by the code.
> ```
>
> The human checks the quoted source and retains the difference between a source trace and a runtime result.

## 4.2 Restore the pinned source without losing existing work

**What we are doing.** We are reconstructing a known source state. **Git** is the version-control program. A **commit** identifies a recorded revision; a **tag** is a name for a revision; **HEAD** identifies the checked-out revision. A **working tree** is the editable copy. The **index** is Git's staging area for changes. A **diff** describes text differences. A **submodule** is a separate repository included at a commit recorded by its parent. A **snapshot** records a source state through tracked-file differences and copies of new files. **FlexRIC** supplies controller software and the embedded OAI controller agent. **RIC (RAN Intelligent Controller)** means the controller, and **E2** is its interface to the RAN.

**Why.** This book uses OAI tag `2026.w11`, commit `c1462838`, with the kit's local changes. `ran/oai/BASE_COMMIT` records the full identity:

```text
c1462838b2f8a007bbd33e34c2be61cb3846ad5b
```

A branch such as `develop` moves. A short commit name is convenient to read; the full identity in the file is the comparison authority. Pinning the base fixes the context in which our patches were written. It does not freeze downloaded dependencies, compiler behaviour or the host operating system. We record those separately, especially when distributing binaries.

**Before you start.** Have a complete kit checkout. Preserve any existing OAI tree, its local changes and build output. Do not run a restore over an experiment in progress. Source-only preparation needs no live-core access. A fresh online clone needs access to the repository; the offline route needs a local clone containing the base and its initialised FlexRIC submodule. **Offline** means no external network fetches, not merely an already downloaded top-level `.git` directory.

**Steps.**

1. Inspect the pin and destination before changing anything:

   ```bash
   # on the RAN host
   source ~/lab.env
   cat "$KIT/ran/oai/BASE_COMMIT"
   if test -d "$OAI_DIR"; then
     git -C "$OAI_DIR" rev-parse HEAD
     git -C "$OAI_DIR" status --short
   else
     printf '%s\n' 'Destination does not yet exist'
   fi
   ```

   You should see:

   ```text
   c1462838b2f8a007bbd33e34c2be61cb3846ad5b
   Destination does not yet exist
   ```

   Those are the fresh-install results. For an existing tree, actual HEAD/status replaces the second line. Stop and preserve it. Do not use `git reset --hard` or `git clean` to erase unexplained differences. The chapter's helper deliberately refuses an existing destination.

2. Read `ran/oai/get-oai.sh`. It clones the [public OAI repository](https://gitlab.eurecom.fr/oai/openairinterface5g) and checks out the full commit from `BASE_COMMIT`. The pinned checkout records two public dependencies:

   - [FlexRIC](https://gitlab.eurecom.fr/mosaic5g/flexric/-/tree/6a595d8b243601b7148f60b5cb2cec47658e58c5), pin `6a595d8b243601b7148f60b5cb2cec47658e58c5`.
   - [OAI common CI](https://gitlab.eurecom.fr/oai/cn5g/oai-cn5g-common-ci), nested inside FlexRIC at `382e158f4ba0c40db45d271692ce3f6b6f3b5018`.

   Git reads both repository URLs from the upstream `.gitmodules` files. The exact route checks and applies the parent snapshot, copies three added sources and checks and applies the separate FlexRIC diff. It then checks and applies SIB8 and the Msg3 fix. Any failed application terminates the script. `OAI_GIT_URL` optionally selects another OAI source with the same full base commit.

3. On a connected, fresh installation, the kit's intended exact route is:

   ```bash
   # on the RAN host; connected installation only, with an unused destination
   test ! -e "$OAI_DIR" &&
     bash "$KIT/ran/oai/get-oai.sh" "$OAI_DIR"
   ```

   You should see, after Git's variable clone/submodule output:

   ```text
   exact deployed tree restored
   applied gnb-cell-broadcast-sib8
   applied gnb-msg3-phr-loop
   ```

   Require successful exit too. A printed “restored” line comes before the final patches; it cannot prove those later commands passed.

   For a separate, smaller source rehearsal, use an unused destination:

   ```bash
   bash "$KIT/ran/oai/get-oai.sh" "$HOME/oai-standalone" --patches-only
   ```

   This checks and applies six standalone diffs, the Chapter 4 build-helper patch and the Msg3 fix. Choose the exact route for the main build and the later SIB8 exercise in Chapter 9.

4. For the offline route, create the pristine cache on a connected machine first:

   ```bash
   source ~/lab.env
   test ! -e "$OAI_SOURCE" &&
     git clone --branch "$OAI_TAG" --recurse-submodules \
       https://gitlab.eurecom.fr/oai/openairinterface5g.git "$OAI_SOURCE"
   test "$(git -C "$OAI_SOURCE" rev-parse HEAD)" = "$(cat "$KIT/ran/oai/BASE_COMMIT")"
   git -C "$OAI_SOURCE" submodule status --recursive
   ```

   Transfer that checkout including its `.git` directory. On the offline RAN host set `OAI_SOURCE` in `~/lab.env` to the transferred path and reconstruct into an unused `OAI_DIR`. Keep the pristine cache for Appendix A and Chapter 10.

   ```bash
   source ~/lab.env
   python3 "$KIT/book/tools/ch04-restore-offline.py" "$OAI_SOURCE" "$OAI_DIR"
   ```

   You should see Git checkout/diff output, ending with:

   ```text
   PASS: offline snapshot restored; no fetch, build, runtime or commit performed
   ```

   The helper's `git()` wrapper sets `GIT_ALLOW_PROTOCOL=file` and disables interactive Git login. It checks that the base and submodule commits exist locally before cloning. `clone_pinned()` uses `git clone --local --no-hardlinks --no-checkout`, checks out the requested revision, reads gitlinks with `ls-tree`, and repeats for each initialised local submodule. This copies recorded objects, not the cache's edited working files. The destination receives an independent object store rather than hard links.

   `apply()` first runs `git apply --check`, then applies the same patch. The helper excludes only the descriptive dirty gitlink from the parent diff; it restores the actual FlexRIC changes separately. It copies the new sources, applies SIB8 and Msg3, writes the two patch names, then checks whitespace and prints the diff statistics. Failure leaves a disposable partial destination for inspection; it never deletes an existing tree or rolls back your cache. Keep the error and choose another new destination after understanding it.

**Check.** On either completed exact route, compare the full commit and inspect both repositories:

```bash
# on the RAN host
python3 - <<'PY'
import os, pathlib, subprocess
p = pathlib.Path(os.environ['KIT']) / 'ran/oai/BASE_COMMIT'
expected = p.read_text().strip()
actual = subprocess.check_output(['git', '-C', os.environ['OAI_DIR'], 'rev-parse', 'HEAD'], text=True).strip()
assert actual == expected, 'STOP: wrong OAI base'
assert actual.startswith(os.environ['OAI_COMMIT']), 'STOP: lab.env pin disagrees'
print('PASS: full OAI base matches the kit pin')
PY
git -C "$OAI_DIR" diff --check
git -C "$OAI_DIR" diff --stat
git -C "$OAI_DIR" status --short
git -C "$OAI_DIR/openair2/E2AP/flexric" diff --stat
```

You should see:

```text
PASS: full OAI base matches the kit pin
```

The whitespace check should be quiet. The statistics/status must show the intended local changes and new files; a dirty tree is expected here. Match them against [Appendix A](appendix-a-patch-series.md), not a guessed universal line count. Git's ordinary diff statistics omit untracked new files, so status is part of this gate. The full-base check alone cannot prove the patch content.

**If it goes wrong.** Missing local commit means the transferred cache is incomplete; obtain the missing objects before continuing. For a failed download, check access to the three upstream repositories or transfer the initialised source cache. A patch failing because lines already exist usually means the destination was already patched. Preserve it and start a separate clean reconstruction. Do not use `--reject`, omit an unknown hunk or force a patch to make the terminal quiet.

> **With an AI agent.** Give it the kit pin, patch inventory, read-only source cache and permission to create one new destination. No network or Git commits are needed.
>
> ```text
> Reconstruct Chapter 4's exact snapshot in the unused OAI destination with
> ch04-restore-offline.py. Never fetch, reset, clean, overwrite an existing
> tree, compile, commit or start a process. Show the full-base comparison,
> git diff --check, parent/submodule diff statistics and untracked-file list.
> Explain any mismatch against the routes and file lists in Appendix A.
> ```
>
> Accept the actual gate output and review the local diff before authorising a build.

## 4.3 Build both modems and check their libraries

**What we are doing.** We are translating source into programs and libraries. A **compiler** translates source; a **linker** combines compiled objects and library references. **CMake** generates the build description. **Ninja** executes the required compile/link operations and tracks which outputs need updating. A **target** is a named output or group of work. A **dependency** is something a target needs first. **RAM (Random Access Memory)** is the host's working memory; simultaneous compilation can exhaust it even when disk space is plentiful.

**Why.** The kit records that `-j20` exhausted memory on a 16 GB host. `-j8` was the practical native-build choice. Eight means up to eight build jobs, not eight guaranteed physical processors or a promise that every smaller host has enough memory. Start lower if necessary. We build the UE now to avoid waiting for radio hardware before discovering that a required executable is missing.

**Before you start.** Section 4.2 passes and the human has reviewed the source changes. Chapter 2 prepared the host. Dependency installation requires administrative permission and package/source access, or a prepared offline package/cache set. If your host cannot obtain dependencies, choose the transferred portable bundle in section 4.5 rather than claiming an unsuccessful source build passed.

**Steps.**

1. Understand the build/system change already carried by the snapshot. In `$OAI_DIR/cmake_targets/tools/build_helper`, search for `check_supported_distribution()`, around lines 103–110. The relevant complete change is:

   ```diff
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

   The function obtains the distribution/release string. The shell `case` compares it with accepted patterns. The vertical bar means either pattern; `return 0` means accepted. We add exactly one accepted Ubuntu version without changing the following distributions. This is an allow-list change, not proof that every dependency or compiler version works on Ubuntu 26.04. Chapter 2 introduced the operating-system choice; here we show the source change that allows this build's installer to proceed.

   Do not apply this hunk again to the exact restored tree. Confirm its presence:

   ```bash
   # on the RAN host
   git -C "$OAI_DIR" apply --reverse --check "$KIT/book/tools/ch04-build-helper.patch" &&
     printf '%s\n' 'PASS: Ubuntu acceptance hunk is already present'
   ```

   You should see:

   ```text
   PASS: Ubuntu acceptance hunk is already present
   ```

   A reverse check changes no files. It asks whether the recorded addition could be removed with its context intact. Our separate book patch is the exact build-helper hunk extracted from the snapshot, so the next section can teach patching without also changing radio algorithms.

2. Read `ran/oai/build.sh`. Its executable body is short enough to explain completely:

   ```bash
   # on the RAN host; source excerpt, read before running the manual equivalent
   set -euo pipefail
   OAI=${1:-$HOME/openairinterface5g}; cd "$OAI/cmake_targets"
   [ -f ran_build/build/build.ninja ] || { ./build_oai -I; ./build_oai --gNB --nrUE -w BLADERF --ninja; }
   cmake --build ran_build/build --target nr-softmodem nr-uesoftmodem -j8
   ls -la ran_build/build/nr-softmodem ran_build/build/nr-uesoftmodem ran_build/build/liboai_bladerfdevif.so
   ```

   The first line establishes the same shell error controls as the restore script. `OAI` takes the directory argument; `cd` enters its build wrapper directory. The file test treats an existing Ninja build description as the signal that initial setup has happened. If absent, the brace group first runs `./build_oai -I`, which installs external prerequisites, then configures/builds gNB and NR UE with the bladeRF device option. The next command builds the two named executable targets with eight jobs. The last command lists both executables and the bladeRF interface library; it proves those files exist, not that all their dynamic dependencies resolve.

   `-I` means dependency installation, not a modem-only compile. The local `cmake_targets/build_oai` sets `INSTALL_EXTERNAL=1`, calls `check_install_oai_software`, and can install hardware-specific dependencies when `-w` is supplied. Its helper also handles the required ASN.1 compiler. **ASN.1 (Abstract Syntax Notation One)** describes protocol message structures; the generated encoders/decoders must agree with the pinned source. **CPM (CMake Package Manager)** downloads/caches some source dependencies. The Debian/Ubuntu package list is in `check_install_oai_software()` in the pinned `cmake_targets/tools/build_helper`. For a connected build, the wrapper resolves those packages from the OS repositories. Keep the packages at the versions selected by the Chapter 2 distribution.

   The pinned OAI dependency installer obtains [ASN.1 compiler asn1c](https://github.com/mouse07410/asn1c/tree/940dd5fa9f3917913fd487b13dfddfacd0ded06e) and [SIMDe](https://github.com/simd-everywhere/simde-no-tests/tree/c7f26b73ba8e874b95c2cec2b497826ad2188f68). CMake fetches [CPM.cmake v0.40.1](https://github.com/cpm-cmake/CPM.cmake/releases/tag/v0.40.1) and uses the OS `libyaml-cpp-dev` when available or [yaml-cpp 0.7.0](https://github.com/jbeder/yaml-cpp/tree/yaml-cpp-0.7.0). Enabling the optional imscope plug-in adds [Dear ImGui v1.91.3-docking](https://github.com/ocornut/imgui/tree/v1.91.3-docking) and [ImPlot v0.16](https://github.com/epezent/implot/tree/v0.16). A transfer for a fully disconnected build must include the OS packages and those source downloads required by the chosen build options.

   There is a subtle first-build limit: the initial `build_oai --gNB ...` in `build.sh` receives no job limit. The local wrapper starts with `BUILD_TOOL_OPT="-j$(nproc)"`, where `nproc` reports available processing units. Its `--build-tool-opt` appends the supplied option. The final `cmake ... -j8` is therefore too late to limit the initial compile. Use the manual equivalent below to impose the limit from the first compile. This keeps the source script honestly described while making the book's procedure reproducible on the recorded memory budget.

3. Prepare the bladeRF **host library**, the computer-side software OAI links to, before requesting the bladeRF build target. This is software installation; keep radios disconnected. The kit's `-I` invocation installs general dependencies without a `-w` hardware selection, so it does not by itself guarantee this library exists. For a fresh native-build host, use the pinned software-only installer in an unused source directory:

   ```bash
   # on the RAN host; connected dependency installation, radios disconnected
   test ! -e "$HOME/ch04-libbladerf-source" &&
     sudo bash "$KIT/ran/bladerf/build-libbladerf.sh" "$HOME/ch04-libbladerf-source"
   ```

   You should see:

   ```text
   Package/source-build progress, followed by a version containing 2.6.0-git-fcf94233.
   ```

   Require successful exit. This is a version criterion, not a board-detection transcript. An existing source directory is a reason to inspect prior work, not to force its deletion. An offline reader must transfer the prepared dependencies or choose section 4.5's bundle.

   The installer's real key lines are:

   ```bash
   # on the RAN host; source excerpt, not another installation
   COMMIT=fcf9423325ae49f5fdd2e5b52ab68bfc2576ad47; W=${1:-/opt/netlabs5g/src}
   cmake -S host -B host/build -DCMAKE_BUILD_TYPE=Release -DINSTALL_UDEV_RULES=ON -DTREAT_WARNINGS_AS_ERRORS=OFF
   cmake --build host/build -j"$(nproc)" && cmake --install host/build && ldconfig
   /usr/local/bin/bladeRF-cli --version
   ```

   It installs its listed compiler, USB-development and terminal-library packages; fetches that libbladeRF commit and its submodules; configures the host software; builds; installs into `/usr/local`; refreshes the dynamic-loader cache with `ldconfig`; and prints the CLI version. **CLI (command-line interface)** means a program operated through terminal arguments. **udev rules** describe Linux device permissions; installing them does not flash a board. The selected CMake options enable those rules and prevent compiler warnings alone becoming fatal errors. Its own parallelism uses `nproc`; the eight-job OAI limit below is separate. No board enumeration, firmware upload or modem launch is in this installer.

   This supplies the same library pin bundled by the portable route. Chapter 6 should reverse-check this software prerequisite rather than repeat it unnecessarily. Now run the manual OAI build equivalent, with its parallelism limit supplied from the first compile:

   ```bash
   # on the RAN host; dependency installation may download packages and request sudo
   source ~/lab.env
   cd "$OAI_DIR/cmake_targets"
   ./build_oai -I &&
     ./build_oai --gNB --nrUE -w BLADERF --ninja \
       --build-tool-opt "-j$BUILD_JOBS" --cmake-opt -DE2_AGENT=OFF &&
     cmake --build "$OAI_BUILD" --target nr-softmodem nr-uesoftmodem -j "$BUILD_JOBS"
   ```

   You should see:

   ```text
   Dependency installation messages, then CMake configuration and Ninja compile/link progress.
   Successful exit from all three commands; no compiler/linker error or killed compiler process.
   ```

   This is an output criterion, not a fabricated transcript with a fixed job count. `&&` prevents compilation after failed installation and prevents the final build after failed configuration. `--gNB` selects the base station and its needed targets; `--nrUE` selects the subscriber modem. `-w BLADERF` enables the kit's hardware interface for later chapters; it does not open a board. The simulator is also built by the ordinary modem build, as the local `doc/BUILD.md` and `radio/rfsimulator/README.md` explain. `--ninja` selects the build tool. `--build-tool-opt` passes its `-j` limit. `-DE2_AGENT=OFF` explicitly keeps controller integration outside this first native test. **E2** is the radio/controller interface taught in Chapter 10.

   Run the wrapper as the normal lab user. Its installer requests privilege for system operations; running the whole build with `sudo` leaves root-owned output and obscures which operations needed privilege. If choosing a simulator-only build instead, the local upstream documentation supports `-w SIMU`. That option is a different build configuration: do not claim its output includes the bladeRF library required by the subsequent physical-radio chapter.

4. Check the result without starting a modem:

   ```bash
   # on the RAN host
   test -x "$OAI_BUILD/nr-softmodem" &&
     test -x "$OAI_BUILD/nr-uesoftmodem" &&
     test -r "$OAI_BUILD/librfsimulator.so" &&
     test -r "$OAI_BUILD/liboai_bladerfdevif.so" &&
     printf '%s\n' 'PASS: both modems and both device backends exist'
   readlink "$OAI_BUILD/liboai_device.so"
   ldd "$OAI_BUILD/nr-softmodem" "$OAI_BUILD/nr-uesoftmodem" \
     "$OAI_BUILD"/*.so
   ```

   You should see:

   ```text
   PASS: both modems and both device backends exist
   liboai_bladerfdevif.so
   ```

   `ldd` then shows the actual library paths. **Dynamic dependency resolution** means finding the shared libraries that a binary needs. Every required entry must resolve; no entry may say `not found`. Library paths and memory addresses vary, so we do not invent them. Inspect both the executables and device modules: a library loaded later through the device loader need not appear in the executable's direct `ldd` list.

**Check.** Require the reverse patch check, successful compile exit, executable/library existence and resolved dependency output. Record the compiler version and selected CMake options with the evidence:

```bash
# on the RAN host
cc --version | head -1
cmake --version | head -1
ninja --version
rg 'E2_AGENT:|OAI_BLADERF:' "$OAI_BUILD/CMakeCache.txt"
```

You should see your installed tool versions, followed by these native-path cache entries:

```text
E2_AGENT:BOOL=OFF
OAI_BLADERF:BOOL=ON
```
 The simulator is an added build target; do not require an invented `OAI_SIMU` cache switch. These values are measurements from your host, not version numbers to copy from a different machine. Keep the full-base/patch evidence beside them. A passing `ls` alone is not this gate.

**If it goes wrong.** A compiler killed while many jobs are running is consistent with the memory exhaustion seen in our build. Reduce `BUILD_JOBS` in `~/lab.env`, reload it and repeat only the build after checking the kernel's memory-failure evidence. Do not increase parallelism because there are unused logical processors. A distribution rejection means inspect B1's hunk and the detected release string. A missing ASN.1 or CPM source dependency means finish provisioning the dependency/cache; editing C code will not provide it. A stale `build.ninja` can conceal a build configured for another device/compiler; inspect `CMakeCache.txt` and use a separate build directory rather than deleting unexplained artefacts.

> **With an AI agent.** Give it the reviewed source diff, host memory/tool observations and the build gate. Permit a build only in its assigned tree; dependency installation is a separate system action for the human to authorise.
>
> ```text
> Build both NR modem targets in the reviewed Chapter 4 tree with BUILD_JOBS
> applied to the first compile and E2_AGENT=OFF. Do not start either modem,
> probe hardware or restart services. Show command exit status, the compiler
> version, selected CMake options, executable/library checks and complete
> dependency-resolution failures if any. Do not report a successful build
> from file existence alone or change the pin to silence a compiler error.
> ```
>
> The human checks the dependency-installation scope and actual gate output. In a sandbox without packages or a compiler, the agent hands back these exact commands for the human to run; it cannot invent their output.

### 4.3.1 Register added source files with CMake

The exact restore also changes build lists. A new source file does not become a compiled target merely because it exists on disk. In top-level `CMakeLists.txt`, find `set (MAC_NR_SRC`, around line 1271. The snapshot's real hunk is:

```diff
@@ -1271,6 +1271,7 @@ set (MAC_NR_SRC
   ${NR_GNB_MAC_DIR}/gNB_scheduler_bch.c
   ${NR_GNB_MAC_DIR}/gNB_scheduler_dlsch.c
   ${NR_GNB_MAC_DIR}/gNB_scheduler_ulsch.c
+  ${NR_GNB_MAC_DIR}/nr_ul_slicing.c
   ${NR_GNB_MAC_DIR}/gNB_scheduler_primitives.c
   ${NR_GNB_MAC_DIR}/gNB_scheduler_phytest.c
   ${NR_GNB_MAC_DIR}/gNB_scheduler_uci.c
```

`NR_GNB_MAC_DIR` is a CMake source-directory variable, not a new `lab.env` setting. The added line includes the quota implementation in the gNB MAC sources. Its header supplies declarations; compiling the `.c` supplies definitions for the scheduler's calls. Chapter 10 explains their behaviour. A header declaration alone would leave unresolved functions at link time.

The later SIB8 patch has a separate real hunk in that list:

```diff
@@ -1269,6 +1269,7 @@ set (MAC_NR_SRC
   ${NR_GNB_MAC_DIR}/config.c
   ${NR_GNB_MAC_DIR}/gNB_scheduler.c
   ${NR_GNB_MAC_DIR}/gNB_scheduler_bch.c
+  ${NR_GNB_MAC_DIR}/nr_pws.c
   ${NR_GNB_MAC_DIR}/gNB_scheduler_dlsch.c
   ${NR_GNB_MAC_DIR}/gNB_scheduler_ulsch.c
   ${NR_GNB_MAC_DIR}/nr_ul_slicing.c
```

The added file supplies public-warning functions; Chapter 9 explains the source and configuration. Notice the final context line: this patch expects the slicing source-list entry already present. That is the precise smaller-route failure from section 4.2. These are existing restored changes to inspect, not instructions to add either file twice. CMake regeneration and the gNB rebuild must include them. Their protocol-owning chapters must say they were installed here.

## 4.4 Use the same patch workflow in every later chapter

**What we are doing.** We are practising on an isolated directory before applying later protocol changes. A **unified diff** groups adjacent edits into **hunks** with unchanged context. **Context lines** locate the edit and guard against applying it to different code. A **mail patch** also carries commit metadata and can be imported with `git am`. Importing it creates commits, so this chapter's rehearsal does not run `git am`.

**Why.** Keeping changes as files makes review repeatable. “I changed something near the scheduler” cannot tell the next operator whether a missing declaration, a stale object or a wrong branch caused the failure. The inventory records every supplied source change, its carrier and owning chapter. Many standalone fixes already exist in the default snapshot. Applying them twice is an error, not a way to make them more effective.

**Before you start.** Section 4.2 passed. Understand that this rehearsal does not change `$OAI_DIR`. `book/tools/ch04-build-helper.patch` contains only the build-system hunk shown in section 4.3. All commands below work offline and create no commit.

**Steps.**

1. Create an unused practice directory and put the base version of the affected file into its index:

   ```bash
   # on the RAN host
   test ! -e "$HOME/ch04-patch-practice" &&
     mkdir "$HOME/ch04-patch-practice" &&
     git -C "$OAI_DIR" archive "$OAI_COMMIT" cmake_targets/tools/build_helper |
       tar -xf - -C "$HOME/ch04-patch-practice"
   cd "$HOME/ch04-patch-practice"
   git init -q
   git add cmake_targets/tools/build_helper
   git apply --check "$KIT/book/tools/ch04-build-helper.patch" &&
     printf '%s\n' 'PASS: build-helper patch fits the base file'
   ```

   You should see:

   ```text
   PASS: build-helper patch fits the base file
   ```

   `git archive` reads recorded base content, not your patched working copy. `git add` makes that file the comparison baseline in a repository with no commit. The rehearsal is intentionally limited to one file. If the directory already exists, stop and inspect it before repeating; do not execute the later lines against unidentified previous contents. Check every preceding command succeeded.

2. Read the patch by hand. `--- a/...` names the old path and `+++ b/...` the new path. `a/` and `b/` are diff prefixes, not directories you create. In `@@ -103,7 +103,7 @@`, the minus side begins at old line 103 and spans seven lines; the plus side does the same in the result. A leading space means unchanged context. `-` means remove that exact line; `+` means insert it. The trailing `get_distribution_release()` label is nearby context generated by Git. The actual case arm belongs to `check_supported_distribution()`, visible inside the hunk. Do not use a hunk header as an infallible function attribution.

   To apply this edit manually, open `cmake_targets/tools/build_helper`, search for the `check_supported_distribution()` definition, then the exact Ubuntu 24.04 case arm. Replace only that one line with the shown alternative-pattern line. Keep the quotes, vertical bar and double semicolon. Each is shell syntax. Do not type diff markers into the script. Do not search/replace every occurrence of `ubuntu24.04` across the repository.

3. In this rehearsal, use Git instead of editing manually:

   ```bash
   # on the RAN host; inside ~/ch04-patch-practice
   git apply "$KIT/book/tools/ch04-build-helper.patch"
   git diff --check && git diff --stat
   git diff -- cmake_targets/tools/build_helper
   git apply --reverse --check "$KIT/book/tools/ch04-build-helper.patch" &&
     printf '%s\n' 'PASS: patch result matches the recorded change'
   ```

   You should see a one-file statistic with one insertion and one deletion, the exact hunk already shown, and:

   ```text
   PASS: patch result matches the recorded change
   ```

   `git apply --check` validates without changing files. `git apply` changes working text without making a commit. `git apply --index` also updates the index and therefore requires agreement between index and working content. `git am` reads a mail patch and creates a commit from its message/author/change. It is appropriate only in a separately authorised branch workflow, and this rehearsal does not use it. `git am --abort` abandons an in-progress import and restores its prior state; it is not a command to erase unrelated working edits.

4. Keep the reviewed patch file with the kit and the actual source/binary provenance with the run. If a later chapter asks for a fix already restored here, reverse-check it and read it, rather than applying it again. If a newer revision needs a modified patch, keep that as a new reviewed file. A partial hunk applied by hand must still reproduce the intended complete diff and pass a compile/runtime gate.

   Rebuild the targets that actually consume the changed source. A UE PHY-only fix needs `nr-uesoftmodem`; a gNB RRC/MAC fix needs `nr-softmodem`; common code or headers may affect both. New `.c` files require registration in the relevant CMake source list. New controller xApps belong to FlexRIC targets, while embedded agent changes require a rebuilt gNB. For the two OAI executables together, the repeat-build command is:

   ```bash
   # on the RAN host; the real reviewed tree, after an authorised source change
   cmake --build "$OAI_BUILD" --target nr-softmodem nr-uesoftmodem -j "$BUILD_JOBS"
   ```

   You should see:

   ```text
   Affected-object compilation and linking, or Ninja's no-work result for current targets.
   ```

   This is an output criterion, not a captured compile transcript. A compile in one directory does not refresh the portable bundle installed elsewhere. Always check which executable path the later launcher will use.

**Check.** The practice diff contains exactly the one allow-list edit, `git diff --check` is quiet, and the reverse check succeeds. For a real later change, add the appropriate target build and that chapter's behavioural gate. `git diff --stat` is a review index, not a protocol test or a list of untracked files.

**If it goes wrong.** A context mismatch means inspect the pin, working changes and enclosing function. A hunk offset can be harmless, but an unexplained semantic difference is not. Rejected patches must not be followed by a modem launch. A new source file copied into a directory but absent from CMake will not necessarily compile/link. A build with no work after editing the wrong tree proves nothing about the intended deployment.

> **With an AI agent.** Permit edits in the practice tree or an assigned development worktree only. Give the exact patch carrier and gate.
>
> ```text
> Explain this unified diff line by line, identify the real enclosing
> function and check it against the selected base. Apply it only to the
> disposable practice tree. Show git diff --check, --stat and the full diff.
> Do not commit, import mail patches, change other trees, build or deploy.
> List which targets would consume a real change and why.
> ```
>
> The human reads the actual diff. A later supervised build uses that reviewed tree, not an agent's summary of it.

## 4.5 Choose a portable bundle when compiling here is unsuitable

**What we are doing.** We are distinguishing two binary archives. An **archive** collects files for transfer. **Portable** here means built for a documented host/processor baseline with its dependent libraries packaged appropriately. It does not mean every processor, operating system or kernel is supported. **x86-64** is the processor architecture. **AVX2** is a vector-instruction capability. The builder selects the `x86-64-v3` architecture level; check the actual target CPU rather than treating “64-bit” as sufficient.

**Why.** `ran/oai/package-build.sh` archives the native build. Its header explicitly warns that `-march=native` and its original build-directory search path tie it to the as-built host/path. That file is a recovery archive, not the portable distribution. Moving it to another machine can fail before a modem reaches the core.

**Before you start.** Choose this as an alternative runtime to the native build. Build the archive from the public kit or obtain an archive with its matching checksum from your distributor. A **checksum** is a digest used to compare file content; **SHA-256** is the digest algorithm used here. A matching digest detects transfer/content mismatch; it does not independently establish who approved the software.

**Steps.**

1. Understand what the build scripts actually produce. `package-build.sh` obtains the current short OAI commit, names an `oai-ran-build-...tar.zst` output using the operating-system identity, and archives `nr-softmodem`, `nr-uesoftmodem` and shared libraries from the build directory through `zstd`. **zstd** is the compression tool. It does not rebuild code, collect all system dependencies or rewrite library paths.

   `build-portable.sh` instead starts `portable/build-in-container.sh` inside an Ubuntu 22.04 **container**, an isolated user-space environment sharing a host kernel. It requires `RELEASE`, defaults to four jobs and an 8 GB memory boundary, mounts the kit read-only, mounts output writable and retains a source cache. A local OAI clone can be mounted read-only as a Git source. It uses host networking for downloads; a local clone alone does not make the build offline. There are no SDR device mounts in the wrapper.

   Inside the container, the script installs build tools and libbladeRF, restores the kit tree and checks the FlexRIC pin `6a595d8b243601b7148f60b5cb2cec47658e58c5`. With E2 enabled it applies `gnb-e2-no-ric` then `gnb-e2-agent-robust`, selects gcc/g++ 13, and sets `E2AP_V2` and `KPM_V2_03`. **E2AP (E2 Application Protocol)** carries E2 messages. A **service model** defines the payload for a supported report/control function. **KPM (Key Performance Measurement)** is a controller reporting model. Those agent patches prevent controller unavailability and specified bad/repeated events from aborting the RAN; Chapter 10 explains them. They are additional to ordinary `get-oai.sh`, so source/native and portable builds have different E2 provenance.

   The portable CMake edit changes `-march=native` to `-march=x86-64-v3 -mtune=generic`. The script builds both modems and, for E2, eight service-model libraries. It repeatedly inspects library dependencies, copies the non-system dependency set and uses `patchelf` to rewrite **RUNPATH**, the embedded library-search path. `$ORIGIN` means the directory of the loaded executable/library, not the shell's working directory. System C runtime and libudev remain host dependencies. **glibc** is the GNU C runtime library; **libudev** interfaces with host device-management services. The build baseline uses glibc 2.35. Moving to an older incompatible runtime or a different architecture is outside this bundle's contract.

   `BUILD_INFO` records OAI source/patched state, compiler/runtime, architecture, E2 selection, release, FlexRIC version and packaged libraries. Keep it. The outer script defaults E2 on now; earlier release descriptions may refer to E2-off output. The file itself decides what you have.

2. To make your own bundle on a connected x86-64 host with Docker, run the builder. The image is `docker.io/library/ubuntu:22.04`. The E2 option uses the [Ubuntu Toolchain PPA](https://launchpad.net/~ubuntu-toolchain-r/+archive/ubuntu/test) for `gcc-13` and `g++-13`; build and runtime packages come from the Ubuntu repositories. The bladeRF library is from [Nuand bladeRF](https://github.com/Nuand/bladeRF/tree/fcf9423325ae49f5fdd2e5b52ab68bfc2576ad47). Transfer the archive and its generated `SHA256SUMS` together.

   ```bash
   RELEASE=oai-build-book-e2 bash "$KIT/ran/oai/build-portable.sh" "$HOME/oai-portable"
   ```

   Select your archive. For your own build, use the checksum file beside it. For a distributed archive, select the checksum file supplied by its distributor. The kit's `ran/oai/portable/SHA256SUMS` records earlier releases.

   ```bash
   : "${OAI_BUNDLE:=}"
   read -r -p 'Absolute path of the portable archive: ' OAI_BUNDLE
   export OAI_BUNDLE
   export OAI_SHA256SUMS="$(dirname "$OAI_BUNDLE")/SHA256SUMS"
   test -f "$OAI_BUNDLE" && python3 - <<'PYTHON'
   import hashlib, os, pathlib
   bundle = pathlib.Path(os.environ['OAI_BUNDLE']).expanduser().resolve()
   lines = pathlib.Path(os.environ['OAI_SHA256SUMS']).read_text().splitlines()
   matches = [line.split()[0] for line in lines if line.split()[-1] == bundle.name]
   assert len(matches) == 1, 'STOP: bundle needs one approved checksum'
   with bundle.open('rb') as f:
       digest = hashlib.sha256()
       for block in iter(lambda: f.read(1024 * 1024), b''):
           digest.update(block)
   assert digest.hexdigest() == matches[0], 'STOP: portable archive checksum mismatch'
   print('PASS: portable archive matches its kit checksum')
   PYTHON
   ```

   You should see:

   ```text
   PASS: portable archive matches its kit checksum
   ```

   Do not replace the recorded digest with the digest of an unrecognised file merely to pass. Obtain any missing checksum from the kit distributor. Verify the archive's patch list against the requirements of the chapter that uses it.

3. Extract a trusted archive into an unused runtime directory. This command refuses a previously installed copy:

   ```bash
   # on the RAN host
   test ! -e /opt/netlabs5g/oai &&
     sudo mkdir -p /opt/netlabs5g/oai &&
     sudo tar --zstd -xf "$OAI_BUNDLE" -C /opt/netlabs5g/oai
   cat /opt/netlabs5g/oai/BUILD_INFO
   export OAI_BUILD=/opt/netlabs5g/oai/build
   ```

   You should see these field names with the archive's actual values:

   ```text
   oai=
   built_on=
   march=x86-64-v3
   release=
   flexric=
   ```

   These are field prefixes, not a replacement BUILD_INFO; its architecture line also includes `E2_AGENT=`. Preserve the full content. `OAI_BUILD` is already a book variable; this shell selects the portable runtime path. Record that selection in `~/lab.env` if it will be the ongoing runtime, then reload each terminal. `$OAI_DIR` can still name source; changing one does not change the other.

   Re-run section 4.3's executable/library and `ldd` gate against this `OAI_BUILD`. For an E2-enabled bundle, also inspect the packaged plug-ins:

   ```bash
   # on the RAN host; read-only check of an extracted portable bundle
   if test -d /opt/netlabs5g/oai/lib/flexric; then
     ldd /opt/netlabs5g/oai/lib/flexric/*.so
   fi
   ```

   You should see:

   ```text
   Resolved plug-in library paths; no entry says not found.
   ```

   This is the output criterion; an E2-off archive can have no such directory. The directory check is quiet in that case and does not prove E2 support. Inspect the host's `lscpu` output and distribution/runtime compatibility before executing. The portable builder's declared architecture is the authority, not a filename alone.

**Check.** Require the checksum, complete extracted layout, compatible host, readable `BUILD_INFO`, both executables and all resolved libraries. The end-to-end gate in sections 4.8–4.9 still has to pass. An archive extraction is not a subscriber test.

**If it goes wrong.** `Illegal instruction` points towards an unsupported instruction set or a wrongly selected native archive. A missing library points towards incomplete extraction or unexpected system dependencies. Do not compensate by copying random libraries from another host. Reproduce the recorded portable build or select the correct compatible bundle.

`portable/test-distros.sh` is an acceptance harness, not a read-only checksum utility. It requires `--live-amf-ok`, runs sequential tests across up to six OS images and can start gNBs against a real AMF. Use the Chapter 11 wrapper to select your AMF and a reserved address for the unavailable-RIC check. Its first phase deliberately starts no UE: its `RESULT PASS` for NG Setup and scheduler survival cannot prove a PDU session. The scheduler log is also not a universal pre-UE gate: the inspected `gNB_dlsch_ulsch_scheduler()` conditions its `Frame.Slot` statistics on completed random access or PHY-test mode. A full subscriber run supplies the meaningful packet gate here. Its optional private-controller phase also changes test-container network rules. `build-in-cluster.sh` creates a cluster job, retrieves/validates output and updates the kit checksum list; it is not needed on the first-core path. Keep both workflows for an explicit later release-maintenance task.

> **With an AI agent.** Allow read-only bundle/checksum inspection and, after human review, extraction into one unused directory. Keep live testing separate.
>
> ```text
> Verify the supplied portable archive against the kit SHA256SUMS and inspect
> BUILD_INFO and its extracted libraries. Explain native versus portable
> compiler/search-path choices. Do not run test-distros.sh, bootstrap a site,
> start a modem, create a cluster job or change a release/checksum pin. Show
> any unsupported-host or unresolved-library evidence without claiming attach.
> ```
>
> The human approves the actual archive provenance and later live-test window. Source fixes require a new reviewed bundle; rebuilding `$OAI_DIR` cannot alter `/opt/netlabs5g/oai` automatically.

## 4.6 Prepare an RF-simulator pair and a subscriber request

**What we are doing.** We are configuring an **RF simulator**, a device backend that passes digital waveform samples between modem processes through a socket. A **socket** is a program's network communication endpoint. This OAI backend uses **TCP (Transmission Control Protocol)**, a reliable byte-stream transport, on port 4043. The gNB listens; the UE connects to it. **Loopback**, address `127.0.0.1`, means the same computer. We put both processes on the RAN host so that this sample path needs no second machine.

The **core** remains the real Open5GS installation. Its **AMF (Access and Mobility Management Function)** manages access and registration; its **SMF (Session Management Function)** manages packet sessions; its **UPF (User Plane Function)** forwards subscriber packets. **N2** is gNB–AMF signalling, using NGAP over **SCTP (Stream Control Transmission Protocol)** port 38412. **N3** is gNB–UPF user traffic, using **GTP-U (GPRS Tunnelling Protocol, User Plane)** over **UDP (User Datagram Protocol)** port 2152. GPRS expands to General Packet Radio Service, the historical name retained in the tunnel protocol. UDP carries individual datagrams. **N4** is SMF–UPF control, using **PFCP (Packet Forwarding Control Protocol)** on UDP 8805. **N6** is the UPF's connection to the data network.

**Why.** This removes the physical sample stream, board, antenna and propagation path from the first experiment. The gNB and UE still process samples and run their protocol stacks. Subscriber authentication, slice selection, session establishment and the N3 tunnel must still work. A successful test therefore narrows a later physical-radio fault: we already know one source/build/core/configuration combination carried a subscriber packet. It does not establish authorised spectrum, RF quality, a working USB cable or handset compatibility.

The simulator's local README says it can run faster or slower than real time. Do not interpret its ping delay or a throughput measurement as a prediction of the physical cell. Also distinguish this full-core test from **PHY-test mode**, a mode with prearranged radio/user-plane state, and **noS1 mode**, OAI's legacy-named mode that bypasses the core connection. We use neither `--phy-test` nor `--noS1`: those would remove procedures this gate is meant to exercise.

![Figure 4-3: RF-simulator test with the live core](images/diagrams/ch04-rfsim-core.svg)

*Figure 4-3: Only the sample path is simulated. N2, N3 and N4 are real connections to Chapter 3's core. Addresses shown are the lab.env defaults; the UE address is allocated from the internet pool.*

**Before you start.** Pass the source and build gates, or the portable bundle gate. Pass Chapter 3 section 3.5 and its SIM3 database check in section 3.7. **IMSI (International Mobile Subscriber Identity)** identifies the subscription; `$SIM3_IMSI` is `001010000000103` with the public defaults. It belongs exclusively to this software UE. An existing database entry is necessary; the UE configuration does not create one.

Use the direct-LAN build from section 2.11. The helper below deliberately refuses `TRANSPORT` values other than `lan`; the optional WireGuard route requires a separately reviewed bind-address translation. **WireGuard** is the encrypted IP tunnel introduced in Chapter 2. Do not put its historical source addresses into a direct-LAN configuration. IP supplies the addresses of the packets; **IPv4** is its four-octet address version. An **octet** is eight bits.

**Mode branches.** **Simulated:** render the unchanged n1 pair below; for TDD render section 4.9.2 as a separate experiment. **Cabled / conducted:** preserve the private UE subscription but render the physical gNB through Chapter 6 and select the measured gains/ports in section 4.10.1. **Over the air:** use that physical configuration only after Chapters 5–7. A simulator configuration is not a calibrated physical radio file. The n1 helper intentionally rejects a TDD tuple instead of mixing the two.

**Steps.**

1. Reserve two test identities in `~/lab.env` on the RAN host. These are additions for this chapter, pending incorporation into the shared file. Enter these assignment lines in that file, then load it. A `:=` default preserves a value you deliberately set earlier.

   ```bash
   # on the RAN host; add these lines to ~/lab.env, then source it
   : "${RFSIM_GNB_ID:=0xe0f}"
   : "${RFSIM_NR_CELL_ID:=12345679}"
   : "${RFSIM_SSB_START:=192}"
   export RFSIM_GNB_ID RFSIM_NR_CELL_ID RFSIM_SSB_START
   source ~/lab.env
   ```

   You should see:

   ```text
   No output from the assignments.
   ```

   The **gNB ID** identifies the base station towards the core. The **NR cell identity** identifies its cell. They differ from the future physical gNB's `$GNB_ID` and `$NR_CELL_ID`. Distinct IDs prevent a test from impersonating that cell, but do not make it invisible to the core. Coordinate allocation if another test already uses these defaults.

   `RFSIM_SSB_START` is the SSB's starting subcarrier within the UE's configured grid, not its absolute radio-channel number. A **subcarrier** is one frequency component of the multicarrier waveform. An **ARFCN (Absolute Radio Frequency Channel Number)** encodes a radio frequency on a defined raster. `$SSB_ARFCN=432970` and `--ssb 192` describe different coordinates; do not substitute one for the other. The fixed value 192 comes from the working UE command in the kit guide, and must agree with the gNB's printed UE command when launched. Changing the waveform requires Chapter 5's calculation and a new check.

2. Render new private test files. We use the current n1 configuration as the template rather than copying a historical RF-simulator variant with a different PLMN, frequency or bind address. **PLMN (Public Land Mobile Network)** is the network identity, composed of **MCC (Mobile Country Code)** and **MNC (Mobile Network Code)**. The test PLMN is `$MCC/$MNC`, `001/01`. **TAC (Tracking Area Code)** identifies the tracking area. **PCI (Physical Cell Identity)** identifies a cell in physical-layer procedures; it is distinct from both other IDs.

   ```bash
   # on the RAN host; run privately after exporting the three defaults above
   source ~/lab.env
   umask 077
   python3 "$KIT/book/tools/ch04-render-rfsim.py"
   stat -c '%a %n' "$HOME/ch04-rfsim" "$HOME/ch04-rfsim/gnb.conf" "$HOME/ch04-rfsim/ue.conf"
   ```

   You should see:

   ```text
   PASS: gnb.conf and private ue.conf rendered; no process started
   ```

   The following `stat` lines must show mode 700 for the directory and 600 for both files; their absolute home-directory paths vary. **File mode** is the filesystem permission setting. Mode 700 admits only the directory owner; 600 allows only its owner to read/write a file. The helper refuses an existing `~/ch04-rfsim` directory. Preserve the previous attempt under a new run name before rendering another; do not overwrite old logs to turn a failed attempt into a successful one.

3. Understand every transformation in `book/tools/ch04-render-rfsim.py`. `need()` requires an exported input without printing its value. `integer()` parses numeric inputs, retaining the special hexadecimal interpretation needed for IDs. The `fixed` dictionary requires the book's tested n1 tuple: band 1, numerology 0, 15 kHz subcarrier spacing, 52 resource blocks, the stated centre/offset and point-A/SSB numbers, and CORESET0 index 7. **Numerology** chooses subcarrier spacing and timing. A **PRB (Physical Resource Block)** groups twelve adjacent subcarriers. **SCS (Subcarrier Spacing)** is the separation between neighbouring subcarriers. **CORESET (Control Resource Set)** is the configured region carrying downlink control. **Point A** anchors the radio resource grid. Chapter 5 develops these calculations; this test keeps that tuple intact.

   The helper validates the network/identity and private-field formats, refuses a test ID matching the physical one, and reads `ran/config/gnb/laptop-gnb-band1-bladerf-2165-00101.conf`. `replace()` requires exactly one matching configuration anchor. An unexpected template layout therefore stops rendering instead of silently editing the wrong occurrence. `field()` replaces one complete named assignment. These are real key lines:

   ```python
   name = json.dumps(need('GNB_NAME') + '-rfsim')
   field('gNB_ID', need('RFSIM_GNB_ID'))
   field('nr_cellid', str(integer('RFSIM_NR_CELL_ID', 0)) + 'L')
   field('amf_ip_address', '({ ipv4 = ' + json.dumps(need('AMF_N2_IP')) + '; })')
   for key in ('GNB_IPV4_ADDRESS_FOR_NG_AMF', 'GNB_IPV4_ADDRESS_FOR_NGU'):
       field(key, json.dumps(need('RAN_HOST_IP') + '/' + need('LAB_PREFIX')))
   field('sdr_addrs', '""')
   ```

   `json.dumps()` safely quotes a string for these simple configuration values. It is not being used to construct a shell command. `Active_gNBs` and `gNB_name` receive the same suffixed name so the selected instance exists. `L` is the configuration's long-integer suffix for `nr_cellid`. The PLMN list is replaced by exactly one MCC/MNC with explicit MNC length, SST and SD. Both local N2/N3 binds become `$RAN_HOST_IP/$LAB_PREFIX`; the AMF destination becomes `$AMF_N2_IP`. A bind address belongs to this host. An AMF destination belongs to the core Service. Swapping those roles cannot work.

   The helper removes inherited board-selection text by setting `sdr_addrs` empty, sets the configured digital backoff from `$TX_BACKOFF_DB`, removes the E2-agent stanza, and replaces the old simulator object with an indexed list. It does not change gains on a board. The source template's physical waveform and scheduling fields remain, including `min_rxtxtime = 6`. This parameter gives the software UE enough receive-to-transmit processing time; the fault register records UE failure after Msg3 at the shorter value 2.

   For the unchanged lab defaults, compare these selected gNB assignments. These are configuration excerpts, not a complete second configuration to maintain:

   ```ini
   Active_gNBs = ( "gnb-lab-1-rfsim" );
   gNB_ID = 0xe0f;
   gNB_name = "gnb-lab-1-rfsim";
   nr_cellid = 12345679L;
   tracking_area_code = 1;
   plmn_list = ({ mcc = 1; mnc = 1; mnc_length = 2; snssaiList = ({ sst = 1; sd = 1; }) });
   amf_ip_address = ({ ipv4 = "10.10.0.241"; });
   GNB_IPV4_ADDRESS_FOR_NG_AMF = "10.10.0.50/24";
   GNB_IPV4_ADDRESS_FOR_NGU = "10.10.0.50/24";
   rfsimulator = ( { serveraddr = "server"; serverport = 4043; options = (); } );
   ```

   MCC/MNC are numeric in this OAI format; `mnc_length = 2` preserves the distinction between MNC 01 and MNC 001. SD 1 decimal is the same value as hexadecimal 000001. `serveraddr = "server"` is a special role selector, not a DNS name to resolve. **DNS (Domain Name System)** translates names to addresses. In `radio/rfsimulator/simulator.cpp`, `rfsimulator_readconfig()` reads the list for the selected radio-unit index; the server/client code uses `SOCK_STREAM`, `bind()` and `listen()`. The default server listener is not made loopback-only merely because the UE connects over loopback.

4. Review the software subscriber privately. **UICC (Universal Integrated Circuit Card)** is the card platform hosting subscriber applications; OAI's `uicc0` simulates the necessary subscriber data in software. **K**, also called Ki, is its long-term authentication key. **OPc** is the subscriber-specific derived operator authentication value. Both must match SIM3's core subscription. The helper takes them from `SIM_K` and `SIM_OPC` without printing them. The UICC's `amf` is the two-byte **AMF (Authentication Management Field)** from `$SIM_AMF`, distinct from the core Access and Mobility Management Function.

   This is the complete resulting `ue.conf` with the public test defaults only:

   ```ini
   uicc0 = {
     imsi = "001010000000103";
     key = "465B5CE8B199B49FAA5F0A2EE238A6BC";
     opc = "E8ED289DEBA952E4283B54E88E6183CA";
     amf = "8000";
     pdu_sessions = ({ id = 1; type = "IPv4"; dnn = "internet"; nssai_sst = 1; nssai_sd = 0x000001; });
   };
   rfsimulator = ( { serveraddr = "127.0.0.1"; serverport = 4043; options = (); } );
   ```

   A **PDU (Protocol Data Unit) session** associates a UE with a packet data network. Its `id = 1` is a session identifier, not an IMSI, gNB ID or slice ID. `type = "IPv4"` requests the version supported by the first-core pool. **DNN (Data Network Name)** selects the service: `$DNN_INTERNET`, `internet`. **S-NSSAI (Single Network Slice Selection Assistance Information)** selects a slice using **SST (Slice/Service Type)** and optional **SD (Slice Differentiator)**. Here SST is `$SST=1`, SD is `$SD=000001`. This first test requests only internet; Chapter 9 uses the separately provisioned IMS service. Configuring another slice only on the UE does not add it to the gNB, AMF, SMF or subscription.

   The list `pdu_sessions` matters. In `openair3/UICC/usim_interface.c`, `checkUicc()` calls `get_pdu_session_configs()` and distinguishes a positive count, a legacy-configuration fallback and a zero count. In `openair3/NAS/NR_UE/nr_nas_msg.c`, registration handling contains:

   ```c
   if (nas->uicc->n_pdu_sessions == 0)
     LOG_W(SIM, "no PDU sessions to request configured\n");
   ```

   It then iterates the configured sessions, checks their S-NSSAI against the allowed list, and calls `request_pdusession()`. A UE can authenticate and complete registration while requesting no packet session. We saw that failure after fixing the waveform. Adding the explicit list repairs the missing request; restarting UPF or increasing radio gain does not create one.

   Keep the raw UE log private too. `init_uicc()` in `openair3/UICC/usim_interface.c` prints `IMSI`, `IMEISV`, `Ki` and `OPc` in its startup information message. **IMEISV (International Mobile Equipment Identity and Software Version)** identifies equipment/software, distinct from a subscription. File permissions alone are insufficient if you later paste the file into chat. The following sections extract only selected message bodies; never share a raw startup log or a configuration containing replacement private keys.

![Figure 4-4: The three separate test subscriptions](images/screens/ch03-webui-subscriber-list.png)

*Figure 4-4: The Open5GS subscriber list shows SIM1, SIM2 and SIM3. A subscription entry permits authentication; this screen does not show that a UE is attached or that a session exists. Use Chapter 3 section 3.7's database gate before the test.*

**Check.** Check the generated fields without displaying the private UE file:

```bash
# on the RAN host
rg '^Active_gNBs|^[[:space:]]*(gNB_ID|gNB_name|nr_cellid|tracking_area_code|plmn_list|amf_ip_address|GNB_IPV4_ADDRESS_FOR_NG_AMF|GNB_IPV4_ADDRESS_FOR_NGU)[[:space:]]*=' "$HOME/ch04-rfsim/gnb.conf"
python3 - <<'PY'
import os, pathlib
p = pathlib.Path.home() / 'ch04-rfsim'
ue = (p / 'ue.conf').read_text()
assert 'pdu_sessions = (' in ue
for value in ('SIM3_IMSI', 'SIM_K', 'SIM_OPC', 'SIM_AMF', 'DNN_INTERNET'):
    assert os.environ[value] in ue, 'STOP: private input/render mismatch'
assert 'nssai_sd = 0x' + os.environ['SD'] in ue
assert 'serveraddr = "127.0.0.1"' in ue
for f in (p / 'gnb.conf', p / 'ue.conf'):
    assert f.stat().st_mode & 0o777 == 0o600, 'STOP: file permissions'
print('PASS: private UE request matches loaded book inputs')
PY
```

You should see the gNB fields matching your loaded variables, followed by:

```text
PASS: private UE request matches loaded book inputs
```

This is a configuration-consistency gate, not evidence of authentication. Confirm that Chapter 3's actual stored SIM3 subscription agrees too; do not reset its authentication counter merely to repeat a book example.

**If it goes wrong.** The renderer's `STOP` names a missing input, changed template anchor, identity collision or unsupported waveform/transport. Correct the input rather than removing the assertion. Registration followed by `no PDU sessions to request configured` means check the file actually passed with `-O` and the explicit session list. A slice mismatch needs comparison across all five locations: subscriber, UE, gNB, AMF and SMF. A copied variant containing another PLMN or historical bind address needs regeneration from the book values, not a sequence of unrelated core restarts.

> **With an AI agent.** Permit source/configuration review in an assigned worktree. The human handles secret inputs and retains the generated UE file locally.
>
> ```text
> Review the Chapter 4 renderer against the pinned UICC parser and the n1
> gNB template. Show the changed public fields and explain pdu_sessions,
> MCC/MNC length, SST/SD, local binds and simulator roles. Do not print or
> open my private UE credentials, start a modem, contact the live AMF,
> probe a board or change a subscriber. Show the configuration gate output.
> ```
>
> You compare the private inputs with the subscription yourself. A sandbox can render public-test fixtures and inspect source; that does not authorise a live registration.

## 4.7 Agree a quiet live-core test window

**What we are doing.** We are checking who uses the core before introducing another gNB. A **live core** is a running core that may already serve other experiments. An **attached UE** has active network context; an idle user can still depend on that context. A **metric** is a named measured value. A **counter** accumulates events or bytes; a **gauge** reports a current value. **Prometheus** collects metrics, and a query can calculate a counter's recent rate.

**Why.** In our lab, a test gNB joined the AMF while another cell was carrying video. No physical radio was touched, yet the AMF's gNB count and the experiment timeline changed. Host-networked RF-simulator containers are real NG peers too. A unique ID reduces identity ambiguity; it does not remove shared control-plane effects. The portable distro harness has an explicit `--live-amf-ok` guard for this reason.

**Before you start.** Configuration and binary gates pass. Coordinate with the human responsible for the core and every active RAN site. In the book's first sequential build, phones have not been introduced yet, but do not assume that remains true when revisiting the chapter. No core restart is part of this experiment.

**Mode branches.** **Simulated:** the test gNB still joins the live AMF; the observations below are mandatory. **Cabled / conducted:** the same live-core observations apply, plus two-direction power budgets, containment and the human hardware gate. **Over the air:** retain both sets and add survey/authority. For FDD n1 or TDD n78, a unique identity and a quiet window are required alike; a different duplex mode does not isolate the core.

**Steps.**

1. On the core server, inspect present pods and recent access/session messages. Keep the output in the operator's private terminal because core logs can identify subscribers:

   ```bash
   # on the core server; read-only observations, no restart
   source ~/lab.env
   kubectl -n open5gs get pods
   kubectl -n open5gs logs deploy/open5gs-amf --since=5m
   kubectl -n open5gs logs deploy/open5gs-smf --since=5m
   ```

   You should see:

   ```text
   Core pods Running and ready, without unexpected restart growth.
   ```

   This is a readiness criterion, not a fabricated pod listing. The logs are the actual recent activity, possibly empty for a quiet process. Look for current registration, release and session activity. An absence of recent lines does not count attached UEs: a quiet established session may produce no message during this interval. Ask the operator to account for those sessions and the other sites before proceeding.

2. If Chapter 12's monitoring already exists, query each site's connected count and recent downlink traffic. These commands are optional observations for an established lab, not a requirement to deploy monitoring early:

   ```bash
   # on the core server or a workstation with access to the lab metrics service
   source ~/lab.env
   curl --fail --silent --show-error --get "http://$PROMETHEUS_IP:9090/api/v1/query" \
     --data-urlencode 'query=netlabs5g_cell_connected_ues'
   curl --fail --silent --show-error --get "http://$PROMETHEUS_IP:9090/api/v1/query" \
     --data-urlencode 'query=rate(netlabs5g_ue_dl_bytes_total[1m]) * 8'
   ```

   You should see the following JSON success field, with actual site/UE-labelled results and current values in `data`:

   ```json
   {"status": "success"}
   ```

   This is a response fragment; inspect the full `data` result too. **JSON (JavaScript Object Notation)** is a structured text format. The queries are taken from the kit dashboards. Positive connected counts or traffic mean someone may be using the system: ask before testing. Empty results, stale collection or an unavailable metrics service are unknown, not zero. Before monitoring exists, use the operators' current knowledge and each RAN's status/logs. Do not turn the lack of a dashboard into permission.

3. Check the RAN host for existing modem processes, local sockets and the selected route:

   ```bash
   # on the RAN host
   source ~/lab.env
   pgrep -ax nr-softmodem || true
   pgrep -ax nr-uesoftmodem || true
   ss -ltn 'sport = :4043'
   ss -lun 'sport = :2152'
   ip route get "$AMF_N2_IP"
   ip route get "$UPF_N3_IP"
   ```

   You should see:

   ```text
   No modem process rows. No listener rows for TCP 4043 or UDP 2152.
   Routes use the RAN LAN interface and the source address from RAN_HOST_IP.
   ```

   These are output criteria for a clean exercise, not captured socket rows. `ss` may print only its column headings. Each route must choose the Chapter 2 LAN interface and source `$RAN_HOST_IP`. `pgrep` lists exact process names; `|| true` allows its normal “no match” exit to continue. It does not suppress a discovered process.

   If another modem is present, stop here. Find its owner and agree another host or a deliberate stop. Different gNB IDs alone cannot solve two processes binding the same local UDP port. Never kill an existing cell to clear this check. Remember that changing `OAI_BUILD` in one terminal does not change a modem already running from another path.

4. Agree the test ID, SIM3 identity, expected start/stop, responsible human and scope: one test gNB, one software UE, no core restarts, no radio operations. Use `RFSIM_GNB_ID=0xe0f` only if free. Record the actual interval in private run notes afterwards so the extra peer can be explained when interpreting monitoring. Dates of your evidence belong in that evidence, not in a fabricated book transcript.

**Check.** The responsible human has checked attached UEs and approved this specific window; the test IDs and SIM3 are unused; the local ports/process check is clear; and the two core routes select the intended source. If a human has not approved, stop before section 4.8. A successful SCTP reachability check from Chapter 3 is not approval to join the AMF.

**If it goes wrong.** A newly discovered active phone, call or experiment means defer or use a separately isolated core. A port conflict means investigate the existing owner. A stale UE metric means repair observation or obtain current operator evidence. A test gNB appearing in the core count is expected after NG Setup; label the run rather than restarting AMF to make the counter look familiar.

> **With an AI agent.** Allow read-only status inspection on its host role. Live launch requires the human's explicit decision after reviewing current activity.
>
> ```text
> Review these current core/RAN observations for a proposed single-UE
> RF-simulator test. Identify attached UEs, traffic, stale/absent metrics,
> identity collisions and local port conflicts. Do not treat silence as zero.
> Do not start a modem or test-distros.sh, restart a core function or stop
> another cell. Show the evidence and wait for the human's test-window decision.
> ```
>
> The human checks every live site. An agent with only the RAN view cannot certify that the whole core is idle.

## 4.8 Start the two modems and read the protocol progress

**What we are doing.** We are starting the gNB first, waiting for its **NG Setup**, the procedure by which a gNB and AMF establish their NGAP relationship, then starting the subscriber UE. **Registration** establishes the subscriber's access-management context. It is separate from establishing a PDU session and from forwarding a packet. A **log** is a program's recorded messages; its order helps locate the first missing procedure.

**Why.** Start order gives each failure a boundary. Without the gNB listener, the UE has no sample peer. Without NG Setup, a cell can exist locally while its core signalling is unusable. Without a configured subscriber session, registration can succeed without creating a packet interface. The fault register's X4–X6 entries also record indexed simulator-option mistakes, inherited client/server roles and insufficient receive-to-transmit timing. We make each explicit.

**Before you start.** Section 4.7's human-approved window is active. Use three RAN terminals: gNB, UE and observer. Use a fourth core-server terminal for AMF/SMF observations. Load `~/lab.env` in each.

> **Not verified in our lab:** Run the n1 pair against your Chapter 3 core and confirm attachment, session establishment and both bound pings.

**Mode branches.** **Simulated:** run the explicit pair below, or the separate n78 pair in section 4.9.2. **Cabled / conducted:** first finish Chapters 6–7, then use section 4.10.1's hardware backend and measured gains, retaining the same NG Setup → registration → session gates. **Over the air:** use the same physical command family with authorised gains and antennas after Chapter 5. n1 needs its paired UL offset; n78 needs its TDD pattern and zero offset, rather than just a new `--band` argument.

**Steps.**

1. In the gNB terminal, start the simulator backend and retain its private log. `noclobber` makes a shell redirection refuse an existing output file. The process stays in the foreground, so this terminal owns its lifetime:

   ```bash
   # on the RAN host, gNB terminal; human-approved live-core test
   source ~/lab.env
   umask 077
   set -o noclobber
   cd "$OAI_BUILD"
   sudo ./nr-softmodem -O "$HOME/ch04-rfsim/gnb.conf" --rfsim \
     '--rfsimulator.[0].serveraddr' server \
     '--gNBs.[0].min_rxtxtime' 6 \
     > "$HOME/ch04-rfsim/gnb.log" 2>&1
   ```

   `sudo` permits the scheduling/memory operations used by the modem. The normal shell opens the private log first. `-O` chooses the complete gNB configuration. `--rfsim` chooses `librfsimulator.so`; the indexed server option reinforces the configuration's server role. Quotes around indexed option names keep their brackets literal to the shell. The timing override is the same six-unit setting used by the kit configuration/upstream UE example. No physical launcher, SDR utility or device-selection argument is needed.

   You should see:

   ```text
   No modem log output in this terminal; the foreground command remains active.
   ```

   The modem output goes to the file. If privilege authentication is needed, complete it privately. The shell prompt should remain occupied while the gNB runs; an immediate return requires examining its exit and log. Do not start the UE yet.

2. In the observer terminal, check the listener and extract the first signalling gate:

   ```bash
   # on the RAN host, observer terminal
   source ~/lab.env
   ss -ltn 'sport = :4043'
   rg -a -o 'Received NGSetupResponse from AMF' "$HOME/ch04-rfsim/gnb.log"
   ```

   You should see a TCP listener on port 4043 and:

   ```text
   Received NGSetupResponse from AMF
   ```

   Socket address formatting varies with IPv4/IPv6; require the port and owning test process, not a made-up full `ss` line. The exact message comes from `openair3/NGAP/ngap_gNB_handlers.c`, `ngap_gNB_handle_ng_setup_response()`, around line 321. It also exists in a supplied historical gNB log. The `-o` switch prints only the matched body, removing subscriber-bearing prefixes. `-a` tells the search tool to treat the log as text despite terminal control bytes.

   A listener is sample-transport readiness. The response is core control-plane readiness. Neither is UE registration. If the response is absent, inspect the privately retained gNB log and the AMF observation before proceeding. Repeat this read-only command after startup has progressed; do not repeatedly launch more gNBs. Check the gNB's printed `Command line parameters for OAI UE:` against `$DL_FREQ_HZ`, `$N_PRB`, `$NUMEROLOGY` and `$RFSIM_SSB_START`. The local `doc/RUNMODEM.md` explains that diagnostic. A mismatch stops the exercise before starting the UE.

3. In the UE terminal, start the software subscriber with the same waveform tuple:

   ```bash
   # on the RAN host, UE terminal; human-approved SIM3 test
   source ~/lab.env
   umask 077
   set -o noclobber
   cd "$OAI_BUILD"
   sudo ./nr-uesoftmodem -O "$HOME/ch04-rfsim/ue.conf" --rfsim \
     -r "$N_PRB" --numerology "$NUMEROLOGY" --band "$NR_BAND" \
     -C "$DL_FREQ_HZ" --CO "$UL_OFFSET_HZ" --ssb "$RFSIM_SSB_START" \
     '--rfsimulator.[0].serveraddr' 127.0.0.1 \
     > "$HOME/ch04-rfsim/ue.log" 2>&1
   ```

   `-r` gives resource-block count. `--numerology` gives the grid timing index. `--band` supplies band 1. `-C` gives downlink centre frequency in **Hz (hertz)**, cycles per second. `--CO` gives the uplink offset in Hz; its negative sign matters in **FDD (Frequency Division Duplex)**, which uses separate uplink and downlink frequencies. The numeric pair is simulated here; no authorised physical carrier is being selected on hardware. `--ssb` gives the grid-relative synchronisation-block position. The simulator client address is loopback because both modems run here.

   The UE needs privilege to create its packet tunnel interface. It does not need the over-the-air frequency-compensation or hardware-gain flags in the Chapter 7 command. **Frequency-offset compensation** corrects a difference between actual and expected carrier clocks. The simulator README says transmit/receive gain control is unsupported; adjusting it would not be a useful fix for this exercise.

   You should again see no modem output in this terminal, with the foreground process remaining active. A returned prompt is a stopped/failed UE until its exit is understood. In the observer, extract the successful-procedure messages without dumping startup credentials:

   ```bash
   # on the RAN host, observer terminal
   rg -a -o 'Received RRCSetupComplete \(RRC_CONNECTED reached\)' "$HOME/ch04-rfsim/gnb.log"
   rg -a -o 'Received Registration Accept with result [A-Za-z0-9 -]+|Send NAS_UPLINK_DATA_REQ message\(RegistrationComplete\)|requested PDU session ID [0-9]+ type [0-9]+ NSSAI [0-9.]+ DNN [A-Za-z0-9._-]+|Received PDU Session Establishment Accept in DL NAS Transport|no PDU sessions to request configured' "$HOME/ch04-rfsim/ue.log"
   ```

   You should see these exact message bodies, with the request fields corresponding to the public defaults:

   ```text
   Received RRCSetupComplete (RRC_CONNECTED reached)
   Received Registration Accept with result 3GPP
   Send NAS_UPLINK_DATA_REQ message(RegistrationComplete)
   requested PDU session ID 1 type 1 NSSAI 1.1 DNN internet
   Received PDU Session Establishment Accept in DL NAS Transport
   ```

   This block combines source-confirmed message bodies into the required progression; it is not a captured new-run transcript. The request's `type 1` is the IPv4 session enumeration; `NSSAI 1.1` prints SST/SD in decimal, matching hexadecimal SD 000001. Logging from different threads can interleave, so preserve the actual full private logs for ordering investigations. Require all the relevant events rather than the exact adjacency shown here. The fault message `no PDU sessions to request configured` must be absent from a passing run.

### 4.8.1 What each line proves

`Received NGSetupResponse from AMF` proves the test gNB received an AMF response to setup. An SCTP association without that response would prove less. An NG Setup rejection should lead to PLMN/TAC/slice comparison, using the core configuration from Chapter 3, rather than to SIM-key changes: no subscriber authentication has occurred yet.

`Received RRCSetupComplete (RRC_CONNECTED reached)` is emitted from `openair2/RRC/NR/rrc_gNB.c`'s uplink RRC handling, around line 2268. **RRC_CONNECTED** is the UE's connected radio-control state. It means random access and RRC setup have progressed far enough for this message. It does not mean the subscriber was accepted by the core, nor that the UPF has installed forwarding state.

`Received Registration Accept with result 3GPP` comes from `openair3/NAS/NR_UE/nr_nas_msg.c`, around line 1875. **3GPP (3rd Generation Partnership Project)** is the standards partnership defining these cellular procedures; here the value denotes the cellular access result. The UE then generates its registration-complete message and logs `Send NAS_UPLINK_DATA_REQ message(RegistrationComplete)`. This send log proves a UE-side action. A core-side `Registration complete` message, documented in `docs/02-step-by-step.md`, is the corresponding AMF observation. Keep that distinction: “sent” and “received” are different evidence.

`requested PDU session ID 1 type 1 NSSAI 1.1 DNN internet` is emitted only for a configured request whose slice passed the allowed-list check. The preceding source loop tests `get_user_nssai_idx(...)`; its failure text says `Couldn't request PDU session`. Compare the allowed slice with the request before looking for an N3 packet. A request log is an attempt, not acceptance.

`Received PDU Session Establishment Accept in DL NAS Transport` is emitted by `process_nas_dl_transport()` around line 1596, then `handle_pdu_session_accept()` decodes and checks the returned session against the configured list. **DL NAS Transport** is downlink carriage of subscriber/core signalling. The source's `process_pdu_session_addr()` extracts the allocated address and calls `create_ue_ip_if()`. The positive log alone precedes possible later validation failures, so the interface and packet checks remain necessary.

4. On the core server, inspect the same interval privately:

   ```bash
   # on the core server; private terminal, same supervised test window
   source ~/lab.env
   kubectl -n open5gs logs deploy/open5gs-amf --since=5m
   kubectl -n open5gs logs deploy/open5gs-smf --since=5m
   kubectl -n open5gs logs deploy/open5gs-upf --since=5m
   ```

   You should see the actual test gNB relationship and SIM3 registration/session activity. The AMF's documented success fragment is:

   ```text
   Registration complete
   ```

   The SMF/UPF should establish the requested internet session without the Chapter 3 PFCP restoration loop. Exact IDs, assigned IPs and prefixes are runtime values. Compare them privately with SIM3, the chosen test gNB and the test interval, then share only sanitised excerpts. Do not invent an SMF success line from another Open5GS version.

   At this point the core is still serving the same deployment. Do not redeploy it because the test needs logs. A database subscriber list is not a substitute for these procedure observations, and a newly increased gNB metric is not an attached-UE count.

**Check.** Require the sample listener, NG Setup response, gNB RRC-connected message, UE registration acceptance/completion send, matching PDU request and acceptance, plus core-side registration/session observations for SIM3. No missing-session warning, decoder failure or process exit may be ignored. Then pass section 4.9. If registration succeeded but no packet interface appears, this section's overall end-to-end claim has not passed.

**If it goes wrong.** Both processes waiting for port 4043 usually means client/server roles were inherited incorrectly; verify the gNB's indexed `serveraddr server` and the UE's loopback client. An unrecognised option needs the exact indexed syntax supported by this pin, not flags copied from a different OAI release. Failure after Msg3 needs `min_rxtxtime = 6` checked before changing protocol code. A missing NG response needs N2/core checks; a registration rejection needs private subscription/identity/security comparison; a missing request needs the UICC session list. An accepted session with no traffic moves diagnosis to N3/N4/N6 and local tunnel state. These are separate fault boundaries.

> **With an AI agent.** The human runs the two live commands in a permitted window. Give the agent only selected, sanitised output, the generated public gNB fields and the source/message references.
>
> ```text
> Classify these exact observations as sample transport, NG Setup, RRC,
> registration, session request, session acceptance or packet forwarding.
> Quote the first missing gate and its source message. Do not request raw UE
> startup logs: init_uicc prints credentials. Do not start/restart a modem,
> core function or radio. Propose one read-only check at the failed boundary.
> ```
>
> You verify process ownership, the approved interval and the packet path yourself. A sandboxed agent cannot convert source-confirmed log strings into a claimed live result.

## 4.9 Prove subscriber packets, then stop only this test

**What we are doing.** We are checking the UE's **TUN interface**, a virtual Linux interface carrying IP packets between the kernel and a user-space program. Here that interface is `oaitun_ue1`. We then send **ICMP (Internet Control Message Protocol)** echo requests with `ping`, a reachability tool, through that interface. **Routing** chooses a packet's outgoing path; binding ping to the TUN makes this an actual subscriber-path check.

**Why.** An ordinary ping from the RAN host could use its Ethernet address and bypass the UE completely. It would succeed while the PDU session was broken. A real UE packet must enter OAI's TUN, traverse the UE stack, simulated samples, gNB stack and N3, reach the UPF, and return. We first target the UPF's subscriber-side gateway, then a known lab LAN destination beyond it. This separates the mobile tunnel from general data-network reachability without relying on a public Internet address.

**Before you start.** All section 4.8 observations are present and both modem terminals remain occupied. The core's internet UPF uses `$INTERNET_POOL=10.45.0.0/16` and `$INTERNET_GW=10.45.0.1`, as in Chapter 3. **CIDR (Classless Inter-Domain Routing)** represents an address range using a prefix length. Do not assume the UE received `10.45.0.2`: allocation depends on existing sessions.

**Mode branches.** **Simulated:** `oaitun_ue1` and the bound pings below prove the software subscriber path. **Cabled / conducted:** the physical OAI UE uses the same TUN/ping gates after the protected launch; stop only its identified processes before recabling. **Over the air:** repeat those gates through the authorised cell; phones require Chapter 8's subscriber-device traffic check. FDD n1 and TDD n78 use the same IP checks, but TDD traffic opportunities and latency follow the slot pattern; save the duplex/grid with each result.

**Steps.**

1. On the observer terminal, inspect and validate the assigned address:

   ```bash
   # on the RAN host, observer terminal
   source ~/lab.env
   ip -4 address show dev oaitun_ue1
   python3 - <<'PY'
   import ipaddress, json, os, subprocess
   rows = json.loads(subprocess.check_output(['ip', '-j', '-4', 'address', 'show', 'dev', 'oaitun_ue1'], text=True))
   addresses = [ipaddress.ip_address(a['local']) for row in rows for a in row['addr_info'] if a['family'] == 'inet']
   pool = ipaddress.ip_network(os.environ['INTERNET_POOL'])
   assert len(addresses) == 1 and addresses[0] in pool, 'STOP: no unique UE IPv4 address in internet pool'
   assert str(addresses[0]) != os.environ['INTERNET_GW'], 'STOP: UE has the gateway address'
   print('PASS: oaitun_ue1 has one subscriber address in INTERNET_POOL')
   PY
   ```

   You should see `inet` with the actual allocated address, then:

   ```text
   PASS: oaitun_ue1 has one subscriber address in INTERNET_POOL
   ```

   `openair2/SDAP/nr_sdap/nr_sdap.c`, `create_ue_ip_if()`, calls `tuntap_generate_ue_ifname()` with session `-1` for the default session. In `common/utils/tuntap_if.c`, the name uses basename `oaitun_ue`, instance plus one, and no per-session suffix for that default. Thus UE instance zero's first/default packet interface is `oaitun_ue1`. A non-default session can receive a `p` suffix; do not create a dummy interface with the expected name to satisfy this check.

2. Check the path towards the mobile gateway, and send four requests with an explicit interface:

   ```bash
   # on the RAN host, observer terminal
   ip route get "$INTERNET_GW" oif oaitun_ue1
   ping -n -c 4 -W 2 -I oaitun_ue1 "$INTERNET_GW"
   ```

   You should see a route using `oaitun_ue1` and the allocated subscriber source address, then four echo replies. Required ping-summary fragments are:

   ```text
   4 received
   0% packet loss
   ```

   Its source IP, sequence lines and delay statistics are measurements from your run; no timing numbers are prescribed here. An exit status other than zero or partial loss needs investigation and another separately recorded attempt.

   The route lookup alone is not enough: it asks what Linux would do. Echo replies show an actual round trip to the UPF's subscriber gateway. The interface bind is essential even when a route currently appears correct; it keeps the intention explicit in saved evidence.

3. Prove forwarding beyond the UPF with the core server's already known LAN address:

   ```bash
   # on the RAN host, observer terminal
   ping -n -c 4 -W 2 -I oaitun_ue1 "$CORE_NODE_IP"
   ```

   You should see four replies from `$CORE_NODE_IP`, with these summary fragments:

   ```text
   4 received
   0% packet loss
   ```

   This uses the first-core N6 forwarding/masquerade path prepared by the kit; **masquerade** replaces the source address for return routing. **NAT (Network Address Translation)** is the general mechanism of rewriting addresses at a network boundary. The first gateway ping and this second ping prove different distances through the stack. Neither tests DNS resolution, a web service or **IMS (IP Multimedia Subsystem)**, the call/multimedia services introduced in Chapter 9.

   > **Not verified in our lab:** Confirm that your core firewall permits subscriber-origin ICMP through the internet UPF’s N6 masquerade path.

   If the second target blocks ICMP, inspect the first-core forwarding/firewall policy with its owner. Do not disable the firewall or change a host-wide default route merely to obtain replies. Keep the successful shorter-path evidence separate from the still-failed beyond-UPF gate.

4. Finish the agreed test. Press **Ctrl-C** in the UE terminal first. Wait for that foreground command to finish and retain its exit/shutdown messages. Then press Ctrl-C in the gNB terminal. Stopping UE first avoids abruptly removing its sample peer while you are still observing it. This is deliberate terminal ownership: do not use a host-wide `pkill` when other experiments might exist.

   If a process does not exit, identify its exact process ID and owner before asking the human to signal it. A **PID (process identifier)** identifies one running process. Stop the process from its foreground terminal first. `pkill -f` can match the calling shell. Broad kill commands are unnecessary.

   Check the host afterwards:

   ```bash
   # on the RAN host, observer terminal
   pgrep -ax nr-uesoftmodem || true
   pgrep -ax nr-softmodem || true
   ss -ltn 'sport = :4043'
   ss -lun 'sport = :2152'
   ip link show dev oaitun_ue1
   ```

   You should see:

   ```text
   No remaining test modem rows or test listener rows.
   oaitun_ue1 is removed or down after teardown.
   ```

   These are teardown criteria, not a claim about another running cell. Depending on teardown, the TUN may be gone or down; do not treat a leftover interface as an established session. Inspect the AMF/SMF's corresponding release/disconnection observations privately on the core. No other cell should have disappeared. A metric may take its next collection interval to reflect the stop.

5. Preserve the run's inputs, binary provenance, complete private logs and separately saved gate output. Record whether this was a source or portable runtime, its exact path, the full base and applied patch set, test identities and actual start/stop interval. Keep a checksum of retained evidence if using Chapter 0's sealing procedure. A failed run is useful evidence too. Redact a copy for sharing; never edit the original results file into a different history.

**Check.** Require the address-in-pool PASS, interface-bound gateway replies, interface-bound beyond-UPF replies and confirmed shutdown of only these two processes. Combine those with the earlier message/core observations. That is the first end-to-end subscriber packet gate; an NG Setup response or an allocated address alone is insufficient.

**If it goes wrong.** No TUN means work back to the decoded PDU acceptance/configured-session match and privilege error. A TUN with the wrong pool means compare the selected DNN and actual SMF pool, rather than manually assigning the desired address. Gateway ping failure with accepted session means inspect N3 endpoint advertisement, UDP 2152 reachability and PFCP-installed state: faults O9 and O4 are relevant. Gateway success with beyond-UPF failure points towards N6 forwarding, masquerade, return routing or the responder policy. Large-packet-only failures later need the transport **MTU (Maximum Transmission Unit)**, the largest packet size carried without fragmentation at that interface, checked separately. A small ping is not proof that every application payload fits.

> **With an AI agent.** Give it sanitised interface/route observations, exact ping results and the procedure messages. Permit analysis; the human owns live traffic and shutdown.
>
> ```text
> Check whether these results prove the UE subscriber path. Require
> oaitun_ue1, an allocated address in INTERNET_POOL, ping -I to INTERNET_GW
> and CORE_NODE_IP, and the prior registration/session evidence. Separate
> the first failed boundary from successful shorter paths. Do not edit
> routes, assign a fake UE address, reset a subscriber, disable a firewall,
> restart the core or rewrite results. Show which gates remain unpassed.
> ```
>
> You verify the bind option, replies and exact stopped processes. An agent's statement that the network “works” is not substitute evidence.

### 4.9.1 Add a receive-side channel model and sweep noise

**What we are doing.** We are adding a controlled impairment to the simulator's sample path, then observing how the scheduler responds. A **channel model** is a mathematical transformation representing propagation effects. **AWGN (Additive White Gaussian Noise)** adds random noise with a Gaussian distribution; white means the model has no preferred frequency within its represented bandwidth. **Fading** is variation in the received channel, often produced by multiple delayed paths or motion. **TDL (Tapped Delay Line)** represents those paths as weighted delayed copies. A clean software cable and an AWGN channel answer different questions even though neither emits RF.

The controls we record are **MCS (Modulation and Coding Scheme)**, the selected modulation/coding index; **BLER (Block Error Rate)**, the fraction of blocks requiring a failed-decode/retransmission assessment under the implementation's definition; and **HARQ (Hybrid Automatic Repeat Request)**, coding with feedback and retransmission. An MCS index must be interpreted with its MCS table; it is not a bit rate. OAI's printed BLER here is filtered scheduler state, not a fresh independent laboratory error-rate calculation at each line.

**Why.** With no impairment it is easy to show an attach without learning how decoding errors affect resources. Adding controlled noise makes it possible to inspect adaptation before hardware. It does not calibrate simulator numbers into receiver dBm. The local upstream README explicitly says TX/RX gain settings are not supported in rfsim. Increasing `--ue-rxgain` is therefore not the simulator equivalent of increasing a physical RF amplifier. Use the model controls instead.

![Figure 4-5: Receive-side rfsim channel processing and controls](images/diagrams/ch04-rfsim-channel.svg)

*Figure 4-5: Samples travel over TCP 4043. The receiving gNB applies `rfsimu_channel_ue0` to uplink; the receiving UE applies `rfsimu_channel_enB0` to downlink. Loopback telnet controls change one model, and fresh gNB MAC snapshots record both directions.*

**Before you start.** Pass the baseline n1 FDD attach, session, ping and clean-stop gates. Preserve their logs. Keep the same SIM3 subscriber, but use it in only one pair at a time. Read OAI's `radio/rfsimulator/README.md`, `openair1/SIMULATION/TOOLS/DOC/channel_simulation.md`, `radio/rfsimulator/simulator.cpp` and `radio/rfsimulator/apply_channelmod.c`. The older documentation calls the implementation `simulator.c`; this deployed tree uses `simulator.cpp`. **Telnet** here is a plaintext local command interface, not a secure remote administration protocol. The optional library must be built before `--telnetsrv` can load it. No new GUI or scope screenshot is required.

**Steps.**

1. **Simulated:** inspect the implementation before choosing the model configuration. In `simulator.cpp`, `rfsimulator_readconfig()`, the `chanmod` branch calls `init_channelmod()` and `load_channellist(...)`, then sets `rfsimulator->channelmod = true`. `allocCirBuf()` constructs the receiving model name using:

   ```c
   "rfsimu_channel_%s%d",
   (bridge->role == SIMU_ROLE_SERVER) ? "ue" : "enB",
   (bridge->role == SIMU_ROLE_SERVER) ? bridge->nb_cnx - 1 : bridge->ru_id
   ```

   It then calls `find_channel_desc_fromname(modelname)` and reports `Channel model %s/%s not found, check config file` if neither the selected nor legacy name exists. With the gNB as server and one UE client, those names are `rfsimu_channel_ue0` and `rfsimu_channel_enB0`. Both processes load definitions, but only their receiving direction uses its matching model. This is why a downlink noise sweep controls the UE, not the gNB.

   The simulator parameter table declares `modelname` with default `AWGN`, and the reference files contain `modelname = "AWGN";`. However, in this local `rfsimulator_readconfig()` the statement reading `RFSIMU_MODELNAME` is commented out. Setting that field alone therefore does not select a new loaded channel in this tree. Use a named `channelmod` list with `type = "AWGN"` and verify activation. Model names such as `AWGN`, `TDL_A`, `TDL_B`, `EPA`, `EVA`, `ETU` and `Rice1` come from `CHANNELMOD_MAP_INIT` in `openair1/SIMULATION/TOOLS/sim.h` and their implementations in `random_channel.c`. Do not infer available algorithms from a README example's spelling.

2. Read the actual noise operation. In `radio/rfsimulator/apply_channelmod.c`, `rxAddInput()`, immediately after its comment about gain conventions, the code is:

   ```c
   const double pathLossLinear = pow(10, channelDesc->path_loss_dB / 20.0);
   const double noise_per_sample = pow(10, channelDesc->noise_power_dB / 10.0) * 256;
   ```

   After summing channel taps into `rx_tmp`, the receive loop adds:

   ```c
   out_ptr->r += rx_tmp.r * pathLossLinear + noise_per_sample * gaussZiggurat(0.0, 1.0);
   out_ptr->i += rx_tmp.i * pathLossLinear + noise_per_sample * gaussZiggurat(0.0, 1.0);
   ```

   `r` and `i` are the real and imaginary sample components. `gaussZiggurat` supplies Gaussian random values. The first expression scales signal amplitude; the second computes the coefficient multiplying the random noise. The source itself carries a comment questioning the volts/power convention. In this implementation increasing `noise_power_dB` by 10 multiplies this noise amplitude coefficient by ten. Do not label it a calibrated 10 dB change in receiver noise power or equate it to physical SNR. Likewise a positive `path_loss_dB` multiplies amplitude upwards in this function despite the field name; the test uses zero so the sign convention cannot silently change its sweep. The separate global `channelmod.noise_power_dBFS` path in `simulator.cpp` is another mechanism. Leave it unset here; do not mix two noise controls and call the result a single-variable experiment.

3. Build only the missing control library, without launching a modem:

   ```bash
   # on the RAN host; no core or SDR access
   source ~/lab.env
   cd "$OAI_DIR/cmake_targets"
   ./build_oai --build-lib telnetsrv &&
     test -r "$OAI_BUILD/libtelnetsrv.so" &&
     printf '%s\n' 'PASS: optional telnet library exists'
   ```

   You should see build-system output ending successfully and:

   ```text
   PASS: optional telnet library exists
   ```

   This command comes from `common/utils/telnetsrv/DOC/telnetusage.md`; it is not a package-install command. An offline build needs the dependencies already present. Loading the resulting library still requires `--telnetsrv` at runtime. Check `ldd "$OAI_BUILD/libtelnetsrv.so"` for unresolved dependencies before launch; no `not found` line is permitted.

4. Render a separate experimental pair from the baseline files:

   ```bash
   # on the RAN host
   python3 "$KIT/book/tools/ch04-rfsim-channel.py"
   stat -c '%a' "$HOME/ch04-rfsim-channel" "$HOME/ch04-rfsim-channel/ue.conf"
   ```

   You should see:

   ```text
   PASS: named AWGN pair prepared; no modem started
   700
   600
   ```

   The helper refuses an existing destination and copies the private subscriber request without printing it. It changes the array-form `rfsimulator` block in each copied file, from `options = ();` to `options = ("chanmod");`, then appends this complete definition:

   ```ini
   channelmod = {
     max_chan = 10;
     modellist = "book_awgn";
     book_awgn = (
       { model_name = "rfsimu_channel_enB0"; type = "AWGN";
         ploss_dB = 0; noise_power_dB = -50; forgetfact = 1; offset = 0; ds_tdl = 0; },
       { model_name = "rfsimu_channel_ue0"; type = "AWGN";
         ploss_dB = 0; noise_power_dB = -50; forgetfact = 1; offset = 0; ds_tdl = 0; }
     );
   };
   ```

   `max_chan` bounds the model registry; it exceeds the two defined models. `modellist` selects the list by name. `model_name` connects a list entry to `allocCirBuf()`'s lookup. `type` selects the algorithm. `ploss_dB = 0` leaves signal scaling unchanged in the quoted function. `noise_power_dB = -50` is the initial uncalibrated model coefficient input, not a measured noise floor. `forgetfact = 1` retains channel state instead of regenerating a fading realisation; AWGN noise is still random. `offset = 0` introduces no extra sample delay. `ds_tdl = 0` is unused as a multipath spread for this AWGN test. The initial noise and sweep points are experimental inputs, not a claim that this exact pair was run in our lab.

   The exact command-line equivalent of the option selection is `'--rfsimulator.[0].options' chanmod`; the list selector can be supplied as `--channelmod.modellist book_awgn`. Those flags still require the named model definitions in the configuration. This procedure keeps the selection in the copied files so the saved file describes the experiment without a hidden override.

   It also appends `telnetsrv = { listenaddr = "127.0.0.1"; listenport = 9090; };` on the gNB and the same block with port 9091 on the UE. The default server listens on all addresses at 9090, confirmed in `telnetsrv.c`; these explicit loopback binds prevent exposing a plaintext control surface and avoid a same-host port collision. Before launch use `ss -ltn 'sport = :9090 or sport = :9091 or sport = :4043'` and require no conflicting listeners. The simulator's special `server` role still listens according to its own implementation; do not confuse its bind with telnet's loopback bind.

5. Repeat section 4.7's live-core check and obtain the human's window decision. In the two modem terminals, run the same baseline n1 commands with the new files and the extra control-loading flag:

   ```bash
   # on the RAN host; gNB terminal, approved test window
   source ~/lab.env
   umask 077
   set -o noclobber
   cd "$OAI_BUILD"
   sudo ./nr-softmodem -O "$HOME/ch04-rfsim-channel/gnb.conf" --rfsim      '--rfsimulator.[0].serveraddr' server '--gNBs.[0].min_rxtxtime' 6 --telnetsrv      > "$HOME/ch04-rfsim-channel/gnb.log" 2>&1
   ```

   Wait for the same `Received NGSetupResponse from AMF` gate and port 4043 listener as section 4.8 before the UE terminal:

   ```bash
   # on the RAN host; UE terminal, after gNB NG Setup
   source ~/lab.env
   umask 077
   set -o noclobber
   cd "$OAI_BUILD"
   sudo ./nr-uesoftmodem -O "$HOME/ch04-rfsim-channel/ue.conf" --rfsim      -r "$N_PRB" --numerology "$NUMEROLOGY" --band "$NR_BAND"      -C "$DL_FREQ_HZ" --CO "$UL_OFFSET_HZ" --ssb "$RFSIM_SSB_START"      '--rfsimulator.[0].serveraddr' 127.0.0.1 --telnetsrv      > "$HOME/ch04-rfsim-channel/ue.log" 2>&1
   ```

   You should see the section 4.8 registration/session fragments in these new private logs, plus these exact activation fragments, generated by `allocCirBuf()`'s format string:

   ```text
   Random channel rfsimu_channel_ue0 in rfsimulator activated
   Random channel rfsimu_channel_enB0 in rfsimulator activated
   ```

   The first belongs to the gNB log and the second to the UE log. Require each matching receiver, then section 4.9's address and bound-ping gates. New failure means stop before the sweep. This is an extension of the FDD n1 baseline, not simultaneous operation alongside it.

6. Inspect local controls before automating them. The following telnet command is an interactive terminal client, not a modem command:

   ```bash
   # on the RAN host; observer terminal
   telnet 127.0.0.1 9091
   ```

   You should see a connection to loopback and an OAI prompt such as the documented `softmodem_5Gue>`. Enter:

   ```text
   channelmod show predef
   channelmod show current
   ```

   The source-backed current-list line for the DL model has this shape, with a runtime-assigned index:

   ```text
   model INDEX rfsimu_channel_enB0 type AWGN:
   ```

   `INDEX` here describes output, not a literal command argument. The helper discovers the numeric index rather than assuming zero. The following parameter line must contain `noise: -50.000000` initially, provided no other controller has changed it. `display_channelmodel()` in `random_channel.c` prints that number with `%lf`. Use the client's escape/quit sequence to close this inspection session before starting the sweep; the local server accepts a single active command connection.

   The actual dynamic syntax is `channelmod modify INDEX noise_power_dB VALUE`, implemented by `channelmod_modify_cmd()` in `random_channel.c`; its `noise_power_dB` branch assigns the parsed value to the selected descriptor and prints the resulting descriptor. `rfsimu setmodel` is separate: `rfsimu_setchanmod_cmd()` in `simulator.cpp` requires **two** arguments, model instance name and algorithm type. For example the grammar is `rfsimu setmodel rfsimu_channel_enB0 TDL_A`, not the one-argument shorthand shown near the end of the upstream documentation. Replacing a model creates a new descriptor with noise initially zero in this source. Do not run that substitution during an AWGN sweep or assume its old noise/index persists.

7. Keep subscriber packets flowing in another terminal. These echoed packets exercise both directions; the measurement is of adaptation, not a throughput benchmark:

   ```bash
   # on the RAN host; traffic terminal after the session gate
   source ~/lab.env
   sudo ping -n -i 0.01 -s 1200 -I oaitun_ue1 "$INTERNET_GW"
   ```

   You should see repeated replies sourced through the subscriber interface. If replies stop, retain that failure; do not continue to claim a steady-state MCS comparison. `-i 0.01` requests a 10 ms wall-clock interval; `-s 1200` chooses payload bytes. OAI rfsim may advance radio time faster or slower than wall time. This load is a chosen stimulus, not a statement about an air-interface slot's duration. Leave it running for the sweep, then stop it with Ctrl-C.

8. Run the helper with explicit experimental defaults. Keep these settings separate from physical gains.

   ```bash
   # on the RAN host; observer terminal, no other telnet client connected
   : "${RFSIM_NOISE_STEPS:=-50 -40 -30 -20}"
   : "${RFSIM_SETTLE_SECONDS:=5}"
   : "${RFSIM_SAMPLES:=10}"
   export RFSIM_NOISE_STEPS RFSIM_SETTLE_SECONDS RFSIM_SAMPLES
   python3 "$KIT/book/tools/ch04-rfsim-sweep.py" --direction DL      --stats "$OAI_BUILD/nrMAC_stats.log" --out "$HOME/ch04-rfsim-channel/sweep-dl"
   ```

   You should see only after all points and restoration pass:

   ```text
   PASS: sweep recorded fresh MCS/BLER samples and restored original noise
   ```

   `--direction DL` connects to UE loopback 9091 and selects `rfsimu_channel_enB0`; UL connects to gNB 9090 and selects `rfsimu_channel_ue0`. Run a separate UL sweep only after a fresh baseline check, using `--direction UL` and a new output directory `"$HOME/ch04-rfsim-channel/sweep-ul"`. The other direction's noise stays at its original value. The script connects only to loopback, verifies both running modems have `--rfsim` and the prepared channel files in their process arguments, and refuses unrelated/hardware modems. If `/proc` visibility prevents that check, it stops instead of assuming the right process is running.

   The helper queries `channelmod show current`, finds the name/index/original noise, changes one coefficient, and reads the descriptor back before sampling. It waits `$RFSIM_SETTLE_SECONDS` in wall time, then saves `$RFSIM_SAMPLES` fresh MAC snapshots at each point. It rejects incomplete snapshots, a changed UE identifier, counter resets and no scheduled blocks in the tested direction. Every sample includes direction, MCS table, MCS, filtered BLER, retransmission-round counters, errors and wall-clock UTC. **UTC (Coordinated Universal Time)** is the shared time reference. It writes `samples.csv`, individual raw snapshots, control replies, `COMPLETE` or `INCOMPLETE`, and `SHA256SUMS`. **CSV (comma-separated values)** is a tabular text format; **SHA-256** is the checksum algorithm. Files go into a new private directory; it does not modify a prior results file or the input log.

   Its `finally` block restores and verifies the original noise on normal completion, errors and Ctrl-C when the control connection remains available. If connection loss prevents restoration, the run is incomplete: stop this pair using its own foreground terminals and restart from the original configuration before another attempt. Do not claim that a failed restore succeeded. Saved failure evidence remains sealed; a rerun uses another directory.

9. Read where the statistics come from. In `openair2/LAYER2/NR_MAC_gNB/main.c`, `nrmac_stats_thread()` opens `nrMAC_stats.log` in the gNB's working directory, calls `dump_mac_stats()`, writes/flushed the snapshot, sleeps one second and truncates/rewinds for the next snapshot. This is a changing snapshot file, not an append-only history. Our launch uses `$OAI_BUILD` as working directory, so that is the path passed to the helper. Do not use the older analyser's assumption of one `Frame.Slot` print per 1.28 seconds to timestamp this simulator sweep.

   `dump_mac_stats()` formats downlink as `dlsch_rounds` and uplink as `ulsch_rounds`, then prints `BLER %.5f MCS (%d) %d`; the parenthesised integer is the MCS table and the next integer is MCS. `gNB_scheduler_primitives.c`, `get_mcs_from_bler()`, derives a window from new round-zero schedules and round-one retransmissions, filters it with `BLER_FILTER = 0.9f`, and checks at `BLER_UPDATE_FRAME = 10`. It only raises MCS below the lower BLER threshold with sufficient activity (`num_dl_sched > 3`); above the upper threshold or with too little activity it can lower MCS. Idle samples therefore do not demonstrate a degraded channel. The helper's active-block gate prevents reporting a wholly idle point as a useful result, but a complete sweep still needs human assessment of load, settling and rate adaptation.

10. **Cabled / conducted:** the analogous experiment uses calibrated path attenuation/noise equipment and actual gain settings after Chapters 6–7. Do not carry `channelmod`, telnet or the simulator's -50 value into a hardware power budget. Use physical receiver readings and both-direction damage/working limits; stop TX before changing pads. **Over the air:** keep authorised power fixed and observe the surveyed environment or an approved controlled change, retaining physical SNR/RSRP and traffic evidence. FDD n1 and TDD n78 differ in scheduled direction availability and feedback; an identical wall-clock averaging interval contains different radio opportunities. A TDD repeat needs its validated TDD configuration first, and a separately stated pattern. This supplied sweep deliberately targets the n1 channel pair; it does not silently launch an n78 test.

**Check.** The baseline gates must still pass before each experiment. For a completed sweep, require `COMPLETE`, successful original-noise readback in `channel-restored.txt`, advancing scheduled-block counts in the tested direction, both DL/UL rows with one UE per snapshot, and checksum verification:

```bash
# on the RAN host
( cd "$HOME/ch04-rfsim-channel/sweep-dl" && test -f COMPLETE && sha256sum -c SHA256SUMS )
```

You should see `OK` for every listed file and exit status zero. Read the actual curves or sample ranges from `samples.csv`; no monotonic MCS drop or particular BLER value is guaranteed. Link adaptation may hold BLER near its target by lowering MCS; very high noise may instead break synchronisation or access. Either is information if accurately recorded. Stop ping, then UE, then gNB via their foreground terminals and repeat section 4.9's cleanup/core-state check.

> **Not verified in our lab:** Use a supervised n1 rfsim run to check telnet control, filtered statistics, traffic load, settling time and restoration after interruption. The noise settings are experimental inputs without SNR or receive-power calibration.

**If it goes wrong.** `Channel model ... not found`: the named list or role-specific instance is absent; `modelname` alone is insufficient in this tree. No telnet listener: verify `libtelnetsrv.so`, `--telnetsrv` and the separate loopback ports. No fresh stats: inspect `nrMAC_stats.log`, the gNB working directory and whether `--disable-stats` disabled the thread; do not fabricate CSV zeros. BLER/MCS barely changes: first check readback and active scheduling, then allow more settling or choose a new bounded noise experiment under a new directory. Lost session: retain it as the failure boundary and restore/restart cleanly. Physical cabled/OTA problems need their own driver/RF checks; rfsim's no-gain caveat prevents using an RF gain tweak as a simulator explanation.

> **With an AI agent.** Hand it the quoted source functions and a sanitised sealed sweep copy. Allow read-only analysis or isolated helper edits; it may not alter a running model without the human's agreed test scope.
>
> ```text
> Audit this rfsim noise sweep from source and evidence. Distinguish model
> coefficient, dBFS, measured SNR and physical dBm. Verify named-model
> activation, receiver direction, readback, active blocks, MCS table/BLER
> parsing and original-noise restoration. Do not launch modems, change the
> live experiment, operate hardware or edit results. Show actual gate output
> and identify incomplete points. A simulation result is not RF calibration.
> ```
>
> The human owns launch/stop and accepts the checksums, actual traffic and restoration gate.

### 4.9.2 Validate a complete n78 TDD variant in rfsim

**What we are doing.** We are changing duplex mode in a separate simulated cell, without changing the book's physical n1 settings. **TDD** shares a carrier in time; our **FDD** baseline uses different frequencies concurrently. This variant uses 30 kHz SCS, numerology 1 and 106 PRB. **BWP (Bandwidth Part)** is a configured region of the carrier grid used for operation. **FR1 (Frequency Range 1)** is the lower NR frequency range containing these bands. This is an OAI reference-derived integration exercise, not evidence of a successful physical n78 trial.

**Why.** Renaming an FDD configuration “n78” leaves incompatible frequency, grid, random-access and timing fields. Starting from a complete TDD reference preserves their relationships. We use `targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band78.fr1.106PRB.usrpb210.conf` as the monolithic gNB base, and check its TDD values against `gnb-du.sa.band78.106prb.rfsim.pci0.conf` in the same directory. **Monolithic** means the core-facing and radio processing are in the local gNB arrangement here. The DU reference uses `tr_n_preference = "f1"` and separate local/remote F1 addresses; copying it whole would require a matching central unit. We take its array-form simulator block, not its DU-only transport.

**Before you start.** The baseline pair and noise experiment are stopped, their records preserved, and no UERANSIM test owns `$RFSIM_GNB_ID`. Repeat section 4.7's live-core etiquette and obtain a new window. Keep SIM3 idle elsewhere. The first-core Open5GS values and subscriber remain unchanged. The failed hardware n78 trial (R3/R4) does not invalidate the usefulness of this no-RF test, nor does this test repair that hardware automatically.

**Steps.**

1. **Simulated:** define only the fixed reference exercise inputs, separately from `$NR_BAND`, `$NUMEROLOGY`, `$N_PRB`, `$DL_FREQ_HZ` and `$UL_OFFSET_HZ`. Add these defaults to the reader's `~/lab.env` when using this extension:

   ```bash
   # on the RAN host; fixed n78 reference exercise, no hardware launch
   source ~/lab.env
   : "${RFSIM_TDD_BAND:=78}"
   : "${RFSIM_TDD_NUMEROLOGY:=1}"
   : "${RFSIM_TDD_N_PRB:=106}"
   : "${RFSIM_TDD_DL_FREQ_HZ:=3619200000}"
   : "${RFSIM_TDD_UL_OFFSET_HZ:=0}"
   : "${RFSIM_TDD_SSB_START:=516}"
   export RFSIM_TDD_BAND RFSIM_TDD_NUMEROLOGY RFSIM_TDD_N_PRB
   export RFSIM_TDD_DL_FREQ_HZ RFSIM_TDD_UL_OFFSET_HZ RFSIM_TDD_SSB_START
   python3 "$KIT/book/tools/ch04-rfsim-tdd.py"
   stat -c '%a' "$HOME/ch04-rfsim-tdd" "$HOME/ch04-rfsim-tdd/ue.conf"
   ```

   You should see:

   ```text
   PASS: n78 reference pair prepared; n1 lab variables unchanged; no modem started
   700
   600
   ```

   The helper rejects an existing destination, a changed reference tuple or a reference-file field mismatch. It checks all six TDD parameters, PRACH index and SSB periodicity in **both** source files. It copies the baseline's private UE request. It changes gNB/cell identity to `$RFSIM_GNB_ID`/`$RFSIM_NR_CELL_ID`, name to `$GNB_NAME-rfsim-n78`, PLMN to `$MCC/$MNC`, TAC to `$TAC`, slice to `$SST/$SD`, PCI to `$PCI`, AMF to `$AMF_N2_IP` and both N2/N3 local addresses to `$RAN_HOST_IP/$LAB_PREFIX`. Those transformations are the same lab/core substitutions explained in section 4.6; this helper refuses the non-LAN transport branch rather than guessing its bind. It removes the inherited E2 and unused `vrtsim` example blocks. No controller is claimed here.

2. Review the exact frequency and grid fields before launch. In the B210 reference, the operative lines are `absoluteFrequencySSB = 641280`, `dl_absoluteFrequencyPointA = 640008`, both frequency bands 78, both carrier bandwidths 106, and carrier/initial-BWP subcarrier-spacing enumerations 1. **Enumeration** means a number selecting a defined option; 1 here selects 30 kHz, not 1 kHz. The nominal channel is 40 MHz, while the occupied 106-PRB grid is `106 × 12 × 30000 = 38,160,000 Hz`. The reference's initial BWP value `28875 = 275 × (106 - 1) + 0` encodes a full 106-PRB BWP starting at block zero. Its old comment mentioning start 27/length 48 is not the operative arithmetic.

   Above 3 GHz the global ARFCN step in this example is 15 kHz from reference 600000 at 3000 MHz. Thus Point A is `3000 + (640008 - 600000) × 0.015 = 3600.12 MHz`. Half the grid is 19.08 MHz, so centre is `3600.12 + 19.08 = 3619.20 MHz`. SSB reference `641280` also gives `3619.20 MHz`. Its 240-subcarrier block at 30 kHz extends 3.6 MHz below that reference; its start relative to Point A is `(19.08 - 3.60) MHz / 0.030 MHz = 516` subcarriers. That is the UE's `--ssb 516`. The generated launch must still print a matching UE command; source arithmetic does not excuse a runtime mismatch.

   In `common/utils/nr/nr_common.c`, `get_samplerate_and_bw()`, the numerology-1, 106-PRB branch without three-quarter sampling sets `sample_rate = 61.44e6`, `tx_bw = 40e6` and `rx_bw = 40e6`. Thus this reference's ordinary sample stream is 61.44 million complex samples per second, compared with the n1 baseline's 15.36 million. Keep `-E`, the three-quarter-sampling option, absent on both ends here. The larger software workload is another reason to retain the host/build gates even though no radio is attached; a software stream can slow down where hardware would miss a deadline.

   The DU file has **different** frequency numbers: SSB 630048 and Point A 628776. Their actual frequencies are 3450.72 and 3431.64 MHz, despite a stale “3600 MHz” comment. Do not mix the DU file's Point A with the B210 file's SSB or UE centre. Our helper deliberately retains the B210 tuple and only imports the array-form simulator block from the DU reference. Chapter 5 section 5.8.4 is another n78 planning example, with 24 PRB/10 MHz; it is not this 106-PRB reference and must not be spliced into it.

3. Read every TDD/access/timing value as a coherent set. These lines sit inside `gNBs` → `servingCellConfigCommon`; they are flat OAI configuration fields representing the standard common TDD pattern, rather than a literal nested YAML object named `tdd-UL-DL-ConfigurationCommon`.

   Table 4-2: TDD reference parameters and the difference from the n1 FDD baseline.

   | Field / setting | Exact n78 reference value | Meaning and n1 difference |
   |---|---|---|
   | `referenceSubcarrierSpacing` | `1` | Pattern timing reference is 30 kHz. FDD n1 has no common TDD pattern. |
   | `dl_UL_TransmissionPeriodicity` | `6` | Enumeration for 5 ms, not 6 ms. At 30 kHz this gives ten 0.5 ms slots. |
   | `nrofDownlinkSlots` | `7` | Seven complete downlink slots at the beginning of each period. |
   | `nrofDownlinkSymbols` | `6` | Six downlink symbols in the transition slot after those seven slots. |
   | `nrofUplinkSlots` | `2` | Two complete uplink slots at the end of the period. |
   | `nrofUplinkSymbols` | `4` | Four uplink symbols at the end of the transition slot; four intervening symbols remain guard. |
   | `prach_ConfigurationIndex` | `98` | Selects random-access opportunities in the relevant band/duplex table. Same numeral as our FDD file does not mean the duplex tables or timing are interchangeable. |
   | `msg1_SubcarrierSpacing` | `1` | The reference's enumerated PRACH spacing selection; retain with its PRACH format and 30 kHz carrier tuple. |
   | `ssb_periodicityServingCell` | `2` | Enumeration for 20 ms SSB repetition, as the source comment maps explicitly. |
   | `initialDLBWPcontrolResourceSetZero` | `12` | Reference's control resource choice for this grid. Do not carry over n1's index 7 or use the invalid n1 index-0 workaround. |
   | UE `--CO` | `0` | UL and DL share the same carrier; the n1 UE uses `$UL_OFFSET_HZ=-190000000`. |
   | gNB `min_rxtxtime` override | `6` | Preserve the OAI simulator tutorial's receive-to-transmit processing allowance; this is not the four-symbol RF guard period. |

   Seven full DL slots plus one mixed slot plus two full UL slots is `DDDDDDDSUU`, drawn in Figure 1-8. The four guard symbols come from `14 - 6 - 4`, not a separate arbitrary gain parameter. The actual DL/UL payload rates are not exactly the raw 104/32 symbol counts; control and retransmissions matter. **PRACH (Physical Random Access Channel)** carries the initial UE access preamble. Its occasions must fall in usable uplink resources. **SSB (Synchronisation Signal Block)** supplies initial cell synchronisation/broadcast. SSB scheduling must fit downlink resources. Changing only the six pattern numbers without rechecking access and feedback can produce a cell that is visible but unusable.

   **Timing advance** adjusts the UE's uplink timing so it arrives at the gNB's expected interval. A separate **timing-advance offset** is part of waveform timing, not measured cable loss and not the DL/UL frequency offset. In `executables/nr-ru.c`, `setup_RU_buffers()`, the code calls `set_default_nta_offset(fp->freq_range, fp->samples_per_subframe)` and logs `Setting N_TA_offset to ... samples`. The implementation is `common/utils/nr/nr_common.c`, `set_default_nta_offset()`, which calculates a sample-count offset from frequency range and samples per subframe. Retain the source-derived value and inspect the actual startup line; do not hard-code a sample count from the 15 kHz/52-PRB cell into this 30 kHz/106-PRB run. The corresponding UE timing must agree. The sources do not justify a new manual timing-offset knob for this reference, so none is invented here.

4. Inspect the non-secret rendered gNB fields with an exact readback command:

   ```bash
   # on the RAN host; source/configuration inspection only
   rg -n 'gNB_ID|nr_cellid|plmn_list|absoluteFrequencySSB|dl_absoluteFrequencyPointA|frequencyBand|carrierBandwidth|referenceSubcarrierSpacing|dl_UL_TransmissionPeriodicity|nrofDownlink|nrofUplink|prach_ConfigurationIndex|ssb_periodicityServingCell|amf_ip_address|GNB_IPV4'      "$HOME/ch04-rfsim-tdd/gnb.conf"
   ```

   You should see the exact reference numbers and your lab/core substitutions described above, including test gNB `0xe0f` and cell `12345679L` for the defaults. Compare the whole relevant blocks privately, not only one matching line. `reference.json` records which two local files supplied this variant. No step writes `$GNB_CONF` or changes `$DUPLEX=FDD` for the physical cell.

5. In the approved window, start the gNB, then require port 4043 and the exact section 4.8 NG Setup gate before starting the UE:

   ```bash
   # on the RAN host; gNB terminal, TDD simulation only
   source ~/lab.env
   umask 077
   set -o noclobber
   cd "$OAI_BUILD"
   sudo ./nr-softmodem -O "$HOME/ch04-rfsim-tdd/gnb.conf" --rfsim      '--rfsimulator.[0].serveraddr' server '--gNBs.[0].min_rxtxtime' 6      > "$HOME/ch04-rfsim-tdd/gnb.log" 2>&1
   ```

   You should see `Received NGSetupResponse from AMF` in that log, a 4043 listener, and a printed UE grid matching band 78, 106 PRB, numerology 1, centre 3619200000, offset zero and SSB start 516. Stop if the printed tuple differs. Then:

   ```bash
   # on the RAN host; UE terminal, after the TDD gNB gates
   source ~/lab.env
   umask 077
   set -o noclobber
   cd "$OAI_BUILD"
   sudo ./nr-uesoftmodem -O "$HOME/ch04-rfsim-tdd/ue.conf" --rfsim      -r "$RFSIM_TDD_N_PRB" --numerology "$RFSIM_TDD_NUMEROLOGY" --band "$RFSIM_TDD_BAND"      -C "$RFSIM_TDD_DL_FREQ_HZ" --CO "$RFSIM_TDD_UL_OFFSET_HZ" --ssb "$RFSIM_TDD_SSB_START"      '--rfsimulator.[0].serveraddr' 127.0.0.1      > "$HOME/ch04-rfsim-tdd/ue.log" 2>&1
   ```

   Require the same RRC-connected, registration-accepted and PDU-session-accepted source messages as section 4.8, in these new log paths. No `--phy-test` or `--noS1` is used: those bypass parts of the complete subscriber/core procedure and would answer a different question. Source-confirmed message names are expected criteria; this book does not supply a fabricated TDD attach transcript.

6. Repeat section 4.9's exact `oaitun_ue1` pool check and the bound pings to `$INTERNET_GW` and `$CORE_NODE_IP`. Require successful address validation, all four replies and zero loss in each of those four-request tests. Record this as **simulated n78 TDD**, separately from **simulated n1 FDD**. Keep the pattern with the result. Stop UE, then gNB in their foreground terminals, verify only the test processes are gone, and inspect the core for released contexts and stable PFCP. Do not reuse the reserved test IDs before cleanup.

7. **Cabled / conducted:** after the simulated TDD gate passes, carry the complete reviewed n78 pattern to Chapters 6–7's hardware procedure, with the actual board's switching support and the two-direction budget. Separate RF paths do not remove the required TDD switch/timestamp behaviour inside the driver. Do not reuse n1's frequency pair, antenna filters or cabled gain calibration at 3.6 GHz. **Over the air:** add the authorised n78 spectrum, n78 antenna/front-end coverage, survey and neighbouring TDD timing/pattern agreement. The old failed bladeRF trial supplies no validated cabled or OTA gains.

**Check.** This extension passes only with a reviewed reference-derived file, matching printed gNB/UE grid, NG Setup, RRC connection, successful registration, accepted session, a pool address and both bound-ping gates, followed by clean teardown. Preserve every actual output. A configuration render alone earns only the preparation gate. A TDD run that merely advances frames is not subscriber acceptance. Do not move to TDD hardware while any of these software gates remains unresolved.

> **Not verified in our lab:** Run the 30 kHz, 106-PRB n78 pair against your Chapter 3 core. Record the printed UE settings, timing offset, registration, session, pings and teardown.

**If it goes wrong.** gNB waits for F1: the DU file was copied whole; use the monolithic base and local-RRC MAC preference. UE never finds SSB: compare the operative ARFCNs and 516 start rather than stale reference comments. Synchronises but access fails: inspect PRACH opportunities, pattern and processing timing, then the UE/gNB logs; do not change subscriber keys first. NG Setup succeeds but a slice rejects: check the rendered single PLMN and `$SST/$SD`. n78 hardware later overruns: return to the driver/switch/timing gate; rfsim success does not contradict fault R3. Antennas unsuitable: replace the front-end plan rather than increasing gain, as R4 illustrates.

> **With an AI agent.** Give it both full reference files, the new renderer, public lab values and actual sanitised gate output. Allow isolated source edits only until a human approves the live-core window.
>
> ```text
> Review this n78 TDD rfsim variant against both OAI references. Recompute
> frequency/grid/SSB arithmetic and every TDD pattern field. Explain PRACH,
> SSB periodicity, guard time, timing advance and core substitutions. Keep
> the physical n1 lab variables unchanged. Do not start a modem, touch an SDR,
> change gains or join the AMF. Return the diff, offline checks and the exact
> runtime gates still needing the human's supervised execution.
> ```
>
> The human checks the actual runtime tuple, traffic and cleanup; source review alone cannot close them.

### 4.9.3 Run an FR2 n257 reference against the core without mmWave hardware

**What we are doing.** We are preparing another separate simulated cell, this time from `$OAI_DIR/ci-scripts/conf_files/gnb.sa.band257.u3.66prb.rfsim.conf`. **FR2 (Frequency Range 2)** contains NR's higher-frequency bands; **mmWave (millimetre wave)** is their common radio-class name. This reference uses band n257, 66 PRB, 120 kHz SCS and numerology 3. A **beam** is a directional antenna pattern; **beamforming** combines antenna signals to shape it. The reference carries beam-related scheduling fields even though this exercise connects only software samples. It needs no converter, phased array or physical radio.

An **up/down-converter** translates between an SDR's intermediate frequency and the final radio carrier. A **phased array** uses controlled antenna-element phases to form beams; **beam management** selects and tracks usable beams. Those are physical FR2 requirements described in section 6.15, outside the simulated sample path here. A **channel raster** aligns carrier-reference frequencies; a **synchronisation raster** lists the SSB reference positions a UE searches. These are separate from the subcarrier spacing and resource-grid width.

**Why.** The method starts with the band as a variable: inspect `$NR_BAND` with Chapter 5 section 5.3.5's `ch05-bands.py band` command, plan its complete tuple with section 5.8.5, and use section 6.13.1's adapter to make a reference twin. Then take the final UE flags from the gNB's actual log. The fixed n257 example below demonstrates that method at 120 kHz. It does not change the physical cell's n1 variables to FR2, or pretend that renaming the n78 file creates an FR2 waveform. Section 5.8.9 works the n257 raster arithmetic; section 6.15.3 records our loopback result. We reuse its adapter rather than maintaining another identity/address renderer.

The local `nr_bandtable[]` in `common/utils/nr/nr_common.c` contains n257/n258/n260/n261. The wider n257–n262 planning family includes n259/n262, but those two have no entries in this pin. **FR1** also includes FDD, TDD, **SDL (Supplementary Downlink)** and **SUL (Supplementary Uplink)**; supplementary-only rows do not supply this independent two-way cell. Shared/unlicensed n46/n48/n96/n102 require their own supported channel-access regime as well as a table entry. The band table establishes none of those deployment permissions or implementation results. See Chapter 1 section 1.8.8 and Chapter 5 Table 5-1 for the whole-band context.

**Before you start.** Finish the baseline subscriber and binary gates, stop all earlier chapter experiments and preserve their evidence. Repeat section 4.7's attached-UE, test-ID, process/port and route checks; obtain a new human-approved live-core window before either modem starts. The same `$RFSIM_GNB_ID`, `$RFSIM_NR_CELL_ID` and `$SIM3_IMSI` are reused sequentially, never simultaneously. Keep the private baseline `$HOME/ch04-rfsim/ue.conf` unchanged: it already contains the explicit internet PDU request and the core's matching SIM3 credentials. This exercise implements the Chapter 2 direct-LAN branch, `$TRANSPORT=lan`.

Our loopback n257 test reached SIB1 decoding, successful random access and RRCSetup without a core; section 6.15.3 gives the retained message excerpts. Against Chapter 3's core, registration, session acceptance, subscriber packets and cleanup still need their own evidence. **SIB1 (System Information Block 1)** is the broadcast access information; **RRCSetup** is the radio-connection setup message. Neither alone establishes a subscriber session.

**Mode branches, in order.** **Simulated:** perform the complete no-RF procedure below. **Cabled / conducted:** use a separately engineered FR2 converter/radio and protected bidirectional chain through sections 6.13.2 and 6.15; a bare bladeRF, B2xx or X410 cannot transmit this 28 GHz waveform directly. **Over the air:** add authorised FR2 spectrum, suitable antennas/arrays, beam management and survey/coverage evidence. **O-RAN (Open Radio Access Network)** specifies open radio interfaces; an **O-RU (O-RAN Radio Unit)** driven by OAI `fhi_72`, its **split-7.2x** fronthaul library, is another radio architecture. Split 7.2x places a processing boundary within the PHY, with radio-side processing in the O-RU; section 6.16 owns its timing/transport procedure. We have not run FR2 hardware or a 7.2x O-RU. For n1 FDD the paired offset remains -190 MHz; n78 and this n257 reference are TDD with zero offset, but their numerologies and pattern durations differ.

**Steps.**

1. **Simulated preparation:** make a new private directory and use the existing Chapter 6 adapter. A failed `mkdir` is a stop: preserve the previous run instead of overwriting it.

   ```bash
   # on the RAN host; files only, no modem or core connection
   source ~/lab.env
   umask 077
   mkdir -m 700 "$HOME/ch04-rfsim-fr2" &&
     python3 "$KIT/book/tools/ch06-adapt-reference.py" --mode rfsim \
       "$OAI_DIR/ci-scripts/conf_files/gnb.sa.band257.u3.66prb.rfsim.conf" \
       "$HOME/ch04-rfsim-fr2/gnb.conf"
   ```

   You should see the written-path/mode line, a simulator-list note, and these actual offline output lines:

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

   Stop on any failed check. In `book/tools/ch06-adapt-reference.py::adapt()`, the actual selection is `gid = env('RFSIM_GNB_ID') if mode == 'rfsim' else env('GNB_ID')`; `cid` similarly selects the simulated cell ID. `set_scalar()` writes the identity scalars; `replace_block()` replaces the complete PLMN and AMF blocks. `amf = str(ipaddress.ip_address(env('AMF_N2_IP')))` validates the AMF address before it is rendered. Both local N2/N3 bind addresses use `$RAN_HOST_IP/$LAB_PREFIX`. The helper refuses test IDs equal to the physical IDs and refuses an existing output file. It does not start a modem. Section 6.13.1 explains its general implementation.

   Search the reference for `Active_gNBs`, then the `gNBs` identity block and `NETWORK_INTERFACES`. These are the exact before/after line excerpts for the default identity/address adaptation (unchanged intervening lines are omitted):

   ```diff
   -Active_gNBs = ( "gNB-OAI");
   +Active_gNBs = ( "gnb-lab-1-rfsim");
   -    gNB_ID    =  0xe00;
   -    gNB_name  =  "gNB-OAI";
   +    gNB_ID = 0xe0f;
   +    gNB_name = "gnb-lab-1-rfsim";
   -    tracking_area_code  =  1;
   +    tracking_area_code = 1;
   -    plmn_list = ({ mcc = 208; mnc = 99; mnc_length = 2; snssaiList = ({ sst = 1; }) });
   -    nr_cellid = 12345678L;
   +    plmn_list = ({ mcc = 1; mnc = 1; mnc_length = 2; snssaiList = ({ sst = 1; sd = 0x1; }); });
   +    nr_cellid = 12345679L;
   -    amf_ip_address = ({ ipv4 = "192.168.71.132"; });
   +    amf_ip_address = ({ ipv4 = "10.10.0.241"; });
   -        GNB_IPV4_ADDRESS_FOR_NG_AMF              = "192.168.71.140/24";
   -        GNB_IPV4_ADDRESS_FOR_NGU                 = "192.168.71.140/24";
   +        GNB_IPV4_ADDRESS_FOR_NG_AMF = "10.10.0.50/24";
   +        GNB_IPV4_ADDRESS_FOR_NGU = "10.10.0.50/24";
   ```

   The removed 192.168.71 addresses belong to the upstream example, not our deployment. `Active_gNBs` must name the same instance as `gNB_name`; the adapter appends `-rfsim` to `$GNB_NAME`. TAC was already 1; it is still written from `$TAC`. Integer MCC/MNC fields use `mnc_length = 2` to preserve the meaning of 001/01. SST/SD come from `$SST/$SD`, with SD converted from its hexadecimal string. The AMF destination and the two local bind addresses have different roles even when they share the lab subnet. The adapter adds a provenance comment naming the source file and `--mode rfsim`; none of these changes alters the frequency grid. The added addresses are examples of the rendered defaults, never values to copy over a different `lab.env`. Review the full generated file locally; do not dump the UE credential file into shared output.

2. Read the simulator block and reconcile the reference's RU band label before copying the private UE file:

   ```bash
   # on the RAN host; finish the unused render, no process started
   python3 "$KIT/book/tools/ch04-rfsim-fr2-prepare.py" \
     "$HOME/ch04-rfsim-fr2/gnb.conf" "$HOME/ch04-rfsim/ue.conf"
   stat -c '%a' "$HOME/ch04-rfsim-fr2" \
     "$HOME/ch04-rfsim-fr2/gnb.conf" "$HOME/ch04-rfsim-fr2/ue.conf"
   ```

   You should see:

   ```text
   PASS: n257 grid/beam fields and distinct test IDs checked; RUs.bands = [257]
   PASS: baseline private ue.conf copied; no modem started
   700
   600
   600
   ```

   `ch04-rfsim-fr2-prepare.py::prepare()` checks the fixed grid, TDD and beam fields against the reference, the private directory/file modes, the direct-LAN transport and the distinct test identities. It requires a newly generated directory containing only `gnb.conf`; logs or an existing UE file stop a rerun. Its only radio-field change is inside the generated file's `RUs` list:

   ```diff
   -  bands          = [261];
   +  bands = [257];
   ```

   The CI reference's actual `dl_frequencyBand` and `ul_frequencyBand` are both 257. The RU's leftover 261 is inconsistent metadata, also reflected in old wording in the beamforming documentation; we align it here rather than teaching the inconsistency. The source file in `$OAI_DIR` stays unchanged. The helper's real edit is `ru = adapter.set_scalar(ru, 'bands', '[257]')`, restricted to the `RUs` block. The short manual equivalent is to find `RUs = ({`, replace that single `bands` line, copy the unchanged section 4.6 `ue.conf` beside it and require directory mode 700/file mode 600. Do this only before any run, preserving the original reference and generated-file provenance.

   The source already has a short list, `rfsimulator = (` followed by `{ serveraddr = "server"; }` and `);`. The adapter expands that entry into the following operative fields (its inline options comment is omitted here):

   ```ini
   rfsimulator = (
   {
     serveraddr = "server";
     serverport = 4043;
     options = ();
     modelname = "AWGN";
     IQfile = "/tmp/rfsimulator.iqs";
   }
   );
   ```

   Parentheses make a **list**, an ordered collection of configuration entries; braces contain its first entry. This is the form used by `radio/rfsimulator/simulator.cpp::rfsimulator_readconfig()`, around lines 533–552, where `config_getlist(cfg, &rfsimuParamList, rfsimuParams, sizeofArray(rfsimuParams), NULL)` precedes selection of `paramarray[ru_id]`. Use the explicit indexed launch override below as well. The older group form has caused the gNB to start as a client in our source history. `serveraddr` selects the listening role, `serverport` selects TCP 4043, and the empty `options` list enables neither channel modelling nor sample recording. Thus `modelname = "AWGN"` alone does **not** add noise, and `IQfile` alone does **not** write samples. Section 4.9.1 enables modelling deliberately; leave it off for this first FR2 gate.

3. Read the operative FR2 fields in `gNBs` → `servingCellConfigCommon`. Retain the complete reference, including its access/power/BWP fields; these excerpts explain differences rather than replace the configuration:

   ```ini
   absoluteFrequencySSB = 2078299;
   dl_frequencyBand = 257;
   dl_absoluteFrequencyPointA = 2077963;
   dl_subcarrierSpacing = 3;
   dl_carrierBandwidth = 66;
   initialDLBWPsubcarrierSpacing = 3;
   initialDLBWPcontrolResourceSetZero = 4;
   ul_frequencyBand = 257;
   ul_subcarrierSpacing = 3;
   ul_carrierBandwidth = 66;
   initialULBWPsubcarrierSpacing = 3;
   prach_ConfigurationIndex = 52;
   msg1_SubcarrierSpacing = 3;
   ssb_PositionsInBurst_Bitmap = 1;
   ssb_periodicityServingCell = 2;
   subcarrierSpacing = 3;
   ```

   All the spacing enumerations shown as 3 select `15 × 2^3 = 120 kHz`; they are not 3 kHz. DL/UL carrier bandwidths count PRBs, not MHz. The occupied grid is `66 × 12 × 120 kHz = 95.04 MHz` inside a nominal 100 MHz channel. In `common/utils/nr/nr_common.c::get_samplerate_and_bw()`, the numerology-3, 66-PRB branch sets `*sample_rate = 122.88e6`, `*tx_bw = 100e6` and `*rx_bw = 100e6` without three-quarter sampling. We therefore keep `-E` absent on both modems. The nominal sample rate is eight times the 15.36 Msps n1 baseline's; that is workload arithmetic, not a measured CPU or throughput multiplier. **Msps (million samples per second)** counts complex samples here.

   FR2 ARFCN conversion here is `F_MHz = 24250.08 + (N - 2016667) × 0.060`. Point A is therefore 27927.84 MHz; centre is `27927.84 + 95.04/2 = 27975.36 MHz`. **SS_REF**, the SSB reference frequency, is 27948.00 MHz. A 240-subcarrier SSB at 120 kHz spans 28.8 MHz; its lower edge is `27948.00 - 14.40 = 27933.60 MHz`. The starting subcarrier is `(27933.60 - 27927.84)/0.120 = 48`, giving `--ssb 48`. This is distinct from the FR2 **offsetToPointA**, the grid-relative SSB placement, here 8 in 60 kHz resource-block units, and from **k_SSB**, the residual subcarrier offset, here zero. Section 5.8.9 explains those conventions. The reference's old “27.900 GHz” and “pointA + 16 PRBs” comments are not the operative values.

   CORESET#0 index 4 is the reference's initial control-resource choice for this grid, not n1's index 7 or n78's index 12. PRACH index 52 selects the FR2 random-access table. In `openair2/LAYER2/NR_MAC_COMMON/nr_mac_common.c::get_nr_prach_occasion_info_from_index()`, around line 1648, the `freq_range == FR2` branch reads `table_6_3_3_2_4_prachConfig_Index + index`. Its zero-based row 52 is `{0xa2, -1, 1, 0, -1, 567489872400, 5, 1, 2, 4}`. Retain this reference's access settings together; the same numerical PRACH index in a paired-FDD or FR1-unpaired table would describe different occasions. Section 6.14 explains that table distinction fully.

   `ssb_PositionsInBurst_Bitmap = 1` enables one SSB position. **SSB periodicity** is the repetition interval of the burst, separate from slot duration or TDD pattern period. The source comment maps `ssb_periodicityServingCell = 2` to 20 ms. The same periodicity value appears in the n78 reference, but at a different numerology. The `subcarrierSpacing = 3` field here selects the SSB spacing; permitted FR2 SSB spacings include 120/240 kHz in the local raster, but this reference uses 120 kHz. Do not change it to 240 while retaining all the 120 kHz positioning/control assumptions.

4. Read the TDD block and the beam fields as two different constraints. The reference's TDD block is:

   ```ini
   referenceSubcarrierSpacing = 3;
   dl_UL_TransmissionPeriodicity = 3;
   nrofDownlinkSlots = 7;
   nrofDownlinkSymbols = 6;
   nrofUplinkSlots = 2;
   nrofUplinkSymbols = 4;
   ```

   Numerology 3 gives `1 ms / 2^3 = 0.125 ms` slots. Periodicity enumeration 3 is 1.25 ms, containing ten slots: `DDDDDDDSUU`. The mixed slot has six DL symbols, four guard symbols and four UL symbols. The symbol fractions remain 104/140 DL, 32/140 UL and 4/140 guard, as in the n78 ten-slot example, but the n78 reference's whole period lasts 5 ms. Here one 20 ms SSB interval spans `20/1.25 = 16` TDD periods. These intervals constrain scheduling; they do not promise packet latency. Our n1 FDD file uses separate concurrent frequency resources and no operative common TDD pattern. OAI derives duplex from the band's frequency relationship; section 6.14 describes `get_frame_type()` and `fix_scc()`.

   Inside `MACRLCs`, the real beam lines are:

   ```ini
   set_analog_beamforming = "lophy";
   beam_duration = 1;
   beams_per_period = 1;
   beam_weights = [0]; // single SSB -> one analog beam
   ```

   Read them with `doc/analog_beamforming.md`. `lophy` tells the higher processing to signal the beam index directly to the **lower PHY**, radio-side physical processing, rather than look it up as a preconfigured higher-PHY vector. `beam_duration = 1` binds a scheduler beam allocation for one slot, 125 microseconds at this numerology. `beams_per_period = 1` allows one concurrent beam over that duration. `beam_weights = [0]` is the one beam **index** corresponding to the one transmitted SSB in this mode; it is not a zero-valued complex array weight or an angle of zero degrees.

   `openair2/GNB_APP/gnb_config.c::RCconfig_nr_macrlc()`, around lines 1591–1628, assigns `beam_info->beam_duration`, `beam_info->beams_per_period` and the beam list before calling `nr_mac_config_scc()`. The documentation says RU implementation is work in progress. Keeping this one-beam scheduler configuration does not activate a real array. For physical split 7.2x, beam-index transport also needs a compatible **Category A** O-RU, the category retaining **precoding**, stream-to-antenna mapping, on the distributed-processing side. **PTP (Precision Time Protocol)** supplies fronthaul timing on the **S-plane (synchronisation plane)**; **DPDK (Data Plane Development Kit)** supplies direct packet processing. Section 6.16 checks those paths, isolated cores and timing-capable network interfaces. Simulation removes that fronthaul path altogether.

5. Run the final offline check before entering the approved live-core window:

   ```bash
   # on the RAN host; configuration validation only
   python3 "$KIT/book/tools/ch06-adapt-reference.py" --check-only \
     "$HOME/ch04-rfsim-fr2/gnb.conf" &&
     printf '%s\n' 'PASS: final FR2 consistency check returned zero'
   ```

   You should see the same band/grid/pattern lines from step 1, without their leading indentation, ending with:

   ```text
   CORESET#0 index 4 (check its fit with: ch05-bands.py plan ...)
   PASS: final FR2 consistency check returned zero
   ```

   `--check-only` returns zero when these consistency checks pass; it does not print the adapter's final `CHECK PASSED` banner. The shell's `&&` prints our explicit PASS only on that zero exit. Require it as well as the expected values. The earlier two helper PASS lines and file modes are separate preparation gates.

6. In the gNB terminal, start only this simulated cell. Use a writable run directory rather than the build directory, while naming the executable by its absolute path:

   ```bash
   # on the RAN host, gNB terminal; human-approved live-core window
   source ~/lab.env
   umask 077
   set -o noclobber
   cd "$HOME/ch04-rfsim-fr2"
   sudo "$OAI_BUILD/nr-softmodem" -O "$HOME/ch04-rfsim-fr2/gnb.conf" --rfsim \
     '--rfsimulator.[0].serveraddr' server '--gNBs.[0].min_rxtxtime' 6 \
     > "$HOME/ch04-rfsim-fr2/gnb.log" 2>&1
   ```

   You should see no modem output in the occupied foreground terminal. In the observer terminal, require both sample listener and core setup, then read the authoritative UE flags:

   ```bash
   # on the RAN host, observer terminal
   source ~/lab.env
   ss -ltn 'sport = :4043'
   rg -a -o 'Received NGSetupResponse from AMF' "$HOME/ch04-rfsim-fr2/gnb.log"
   rg -a -o 'Command line parameters for OAI UE:.*' "$HOME/ch04-rfsim-fr2/gnb.log"
   ```

   You should see a 4043 listener and these message bodies, allowing trailing whitespace:

   ```text
   Received NGSetupResponse from AMF
   Command line parameters for OAI UE: -C 27975360000 -r 66 --numerology 3 --band 257 --ssb 48
   ```

   The first is the core gate already explained in section 4.8. The second is emitted by `openair2/LAYER2/NR_MAC_gNB/config.c::config_common()`, around lines 731–761; its equal-UL/DL branch omits `--CO`. Supplying zero explicitly below is equivalent. If the emitted tuple differs, stop before starting the UE and investigate the actual generated file/build. Do not force a mismatched tuple to resemble the expected line. This block is the required source-backed output, not a new live-core transcript.

7. In the UE terminal, use the same writable directory and the matching FR2 flags:

   ```bash
   # on the RAN host, UE terminal; after the FR2 gNB/core gates
   source ~/lab.env
   umask 077
   set -o noclobber
   cd "$HOME/ch04-rfsim-fr2"
   test -w . &&
     sudo "$OAI_BUILD/nr-uesoftmodem" -O "$HOME/ch04-rfsim-fr2/ue.conf" --rfsim \
       -r 66 --numerology 3 --band 257 -C 27975360000 --CO 0 --ssb 48 \
       '--rfsimulator.[0].serveraddr' 127.0.0.1 \
       > "$HOME/ch04-rfsim-fr2/ue.log" 2>&1
   ```

   You should again see no modem output while the foreground process runs. `--rfsim` selects samples over TCP, `-r 66` selects grid width, `--numerology 3` selects 120 kHz, `--band 257` selects this band, `-C` gives the centre in Hz, `--CO 0` selects the shared TDD frequency, and `--ssb 48` selects the derived starting subcarrier. The indexed address makes the UE a loopback client. The numbers here describe the fixed source reference, not new lab-specific environment values. `-O` still supplies SIM3 and its internet session. Neither `--phy-test` nor `--noS1` belongs in this live-core acceptance procedure.

   A writable current directory is mandatory because `executables/nr-ue.c::nrL1_UE_stats_thread()`, around lines 129–138, constructs `nrL1_UE_stats-%d.log` and opens it with `fopen(filename, "w")`. A read-only working directory can therefore abort an otherwise valid UE; granting write permission to the whole OAI source is unnecessary. Keep this run directory private and unused by another UE.

8. Require the same core/subscriber progression as section 4.8 in these new logs:

   ```bash
   # on the RAN host, observer terminal; select message bodies only
   rg -a -o 'Received RRCSetupComplete \(RRC_CONNECTED reached\)' "$HOME/ch04-rfsim-fr2/gnb.log"
   rg -a -o 'Received Registration Accept with result [A-Za-z0-9 -]+|Received PDU Session Establishment Accept in DL NAS Transport|no PDU sessions to request configured' \
     "$HOME/ch04-rfsim-fr2/ue.log"
   ```

   You should see:

   ```text
   Received RRCSetupComplete (RRC_CONNECTED reached)
   Received Registration Accept with result 3GPP
   Received PDU Session Establishment Accept in DL NAS Transport
   ```

   The `no PDU sessions to request configured` fault must be absent. These are existing source-confirmed acceptance messages; section 6.15.3's no-core RRCSetup result does not prove them. Then repeat section 4.9's complete `oaitun_ue1` address-in-pool check and its two interface-bound four-request pings to `$INTERNET_GW` and `$CORE_NODE_IP`. Require its exact PASS and `4 received` / `0% packet loss` fragments for each target, without prescribing delay or rate. Stop UE first, then gNB through their owning terminals, and pass section 4.9's process/socket/interface/core cleanup gate. Label the record **simulated n257 TDD, 120 kHz, 66 PRB**, keeping it separate from n1 and n78. Retain original private logs and a separately sanitised sharing copy.

9. **Cabled / conducted:** stop at the hardware-design boundary until section 6.15's physical FR2 chain and section 6.13.2's protected paths are commissioned. Its power budget remains `P_RX_dBm = P_TX_dBm - A_fixed_dB - L_cable_dB - L_coupling_dB`, separately for each direction. For an explicitly assumed 0 dBm source, 60 dB fixed attenuation and 2 dB cable loss, `P_RX = 0 - 60 - 2 = -62 dBm` before coupling loss. This is arithmetic, not a calibrated 28 GHz gain or receiver limit. Add measured converter gain/loss at the correct reference plane, pad tolerances and worst-case output, and compare against the actual receiver's working/damage limits. Start with the largest rated attenuation and calibrate down while observing RSRP/SNR, as in section 1.8.7. Phones require a frequency-appropriate shield box and coupling/beam arrangement; TDD duty cycle does not reduce peak receiver input.

> **Not verified in our lab:** Confirm receiver levels, containment and beam behaviour on your own FR2 hardware at the planned frequency.

   **Over the air:** retain the complete TDD/reference grid and hardware/timing gates, then add written authority, suitable FR2 measurement equipment and beam/blockage/coverage tests. Removing `--rfsim` and using the existing bladeRF gains cannot implement this chain. Chapter 6 section 6.15 owns converter/array details and section 6.16 owns any `fhi_72` O-RU path.

**What the simulator does and does not model.** This baseline exercises FR2 frequency arithmetic, the 120 kHz waveform, TDD timing, control/access table selection and the reference's one-beam scheduling constraints. It does not model an array's radiation pattern, beam steering/tracking, room propagation, blockage, penetration, converter response, oscillator phase noise or hardware synchronisation. OAI does have optional simplified beam controls: `radio/rfsimulator/simulator.cpp` declares `enable_beams`, `beam_map` and `beam_gains`; `get_rx_gain_db()` returns zero dB when beam simulation is disabled. They are not enabled here and are not a physical FR2 propagation model. Likewise the empty `options` list leaves the section 4.9.1 channel model disabled. Do not claim that rfsim has no modelling features; state exactly which features this experiment used and which real phenomena remain untested.

**Check.** Preparation passes only when the two helper checks, private modes and final grid check agree. Live-core acceptance additionally requires the exact printed UE tuple, NG Setup, completed RRC, registration/session acceptance, correct UE pool address, both bound-ping gates and clean teardown. If only a loopback result is available, report **radio access to RRCSetup only; live-core session/traffic NOT RUN**. The three modes prove different boundaries; none proves a handset or physical FR2 system merely because the band number is high.

> **Not verified in our lab:** Run the n257 pair against your Chapter 3 core and retain its NG Setup, completed RRC, registration and session messages, address, pings and cleanup results.

**If it goes wrong.** A failed grid/helper check means inspect source/configuration drift before any modem starts. Two simulator clients waiting means check list form and the gNB's indexed `serveraddr server`, as in faults X4–X6. A writable-directory assertion points to the UE statistics file, not a radio-frequency problem. SSB detection without SIB1 requires checking the whole printed tuple, CORESET and source fields before credentials. A missing NG Setup points to core route/identity/availability, independent of beams. An accepted RRC connection without a session returns to the SIM3/session/core gates. A slow host may process simulator samples below real time; `radio/rfsimulator/README.md` explicitly permits this. The larger sample workload is not evidence of a measured FR2 air-link latency or proof that a physical host could meet its 125-microsecond slot deadlines.

> **With an AI agent.** Give it the public variables, exact CI reference, both preparation tools and the local beamforming/parser sources. Permit file preparation in a new private directory; live-core launch remains the human's decision after section 4.7.
>
> ```text
> Prepare the fixed n257 FR2 reference using ch06-adapt-reference.py --mode
> rfsim and ch04-rfsim-fr2-prepare.py. Show the identity/address mapping,
> RUs.bands correction, private modes and complete offline grid output.
> Derive the 120 kHz/66-PRB centre, SSB start 48 and 1.25 ms TDD pattern;
> explain the one-beam fields and inactive channel/beam models from source.
> Keep n1 lab.env values unchanged. Do not start a modem, join the AMF,
> operate a radio, change gains or expose ue.conf credentials. Distinguish
> earlier loopback RRCSetup from unrun live-core and physical gates.
> ```
>
> Require actual command output, not the agent's summary. The human verifies the runtime flags, subscriber packets and teardown in the approved window; hardware testing follows Chapters 5–7 separately.

## 4.10 Understand the UERANSIM alternative

Chapter 3 sections 3.7.3–3.7.5 provide the full simulated core acceptance and teardown using this chart's 999/70 test PLMN. It is separate from the OAI waveform gate here. Do not copy the physical-cell identity into a concurrent UERANSIM UE or mistake its core-only result for FDD/TDD PHY evidence. **Simulated:** use that chart procedure. **Cabled / conducted:** retire it and use Chapters 6–7's real OAI path. **Over the air:** use the same hardware backend only after survey and authority.

**What we are doing.** We are locating an alternative software RAN already vendored in `cloud/ueransim/`. **UERANSIM** supplies a simulated UE and gNB for core-facing tests. Its UE packet interface is normally `uesimtun0`, as recorded in the kit's historical report; it is not OAI's `oaitun_ue1`. This section explains the alternative and its known integration issues. The chapter's required implementation remains the OAI sample-processing test above.

**Why.** UERANSIM can test subscriber/core procedures without compiling OAI. If its registration and packet tests pass while OAI's fail, that helps narrow an OAI/configuration problem. It cannot certify the OAI executables, their patches or their device-library selection. Conversely, a failure in a UERANSIM chart wrapper does not prove the core is broken. Treat each implementation's input, process and gate as separate evidence.

The kit contains a **Helm chart**, a package of Kubernetes resource templates. **Helm** renders those templates using values; **Kubernetes** runs the declared workloads. A **pod** is its unit of co-scheduled containers, and a **namespace** groups named resources. A **ConfigMap** holds non-secret configuration text. The chart metadata in `cloud/ueransim/chart/Chart.yaml` says chart version `0.2.6` and application version `3.2.6`. Its README badge still says `0.2.4`; use the metadata, not that stale badge, when identifying the vendored chart.

`chart/resources/gnb.yaml` supplies `mcc`, `mnc`, `nci`, `idLength`, `tac`, local radio/N2/N3 binds, AMF port 38412 and supported slices. The deployment declares radio-link UDP 4997 and GTP-U UDP 2152. `nci` is the NR cell identity and `idLength` describes the gNB identity bit length. The supplied resource has a fixed cell identity; an alternative deployment must allocate a distinct identity, just as section 4.7 requires. Changing only the release name is insufficient.

`chart/resources/ue.yaml` constructs the subscription identity and takes the authentication values from `ues.key`, `ues.op` and `ues.opType`. **OP (Operator Variant Algorithm Configuration Field)** is an operator authentication input; OPc is its derived subscriber value. Choose `OPC` when supplying `$SIM_OPC`. Its `sessions` array is rendered separately from `ues.apnList`. Both the UE's selected slice and the session's own slice must match `$SST/$SD`. The supplied `gnb-slice1.yaml`, `gnb-slice2.yaml` and legacy values contain older identities and a second slice. They are historical examples, not book defaults or an instruction to add ten new subscribers.

The fault register records several concrete wrapper problems. U2 is visible directly in the templates: `ues-deployment.yaml` sets environment name `GNB_HOSTNAME`, while the UE resource expects `${GNB_IP}`. Successful pod creation therefore does not ensure the UE finds a gNB. U3 is `DNN_NOT_SUPPORTED` caused by a different session slice in `ues.apnList`, even after the top-level SD was corrected. U5 records `Bad constructed NAS message` when several UEs share a UERANSIM 3.2.6 process; one UE per process avoids that known race. U6 records compiler errors with gcc 15 and an Ubuntu 22.04 container build route. These are separate faults, with separate checks.

`remote-worker-values.yaml` deliberately sets `replicaCount: 0` and `ues.enabled: false`. It is an inactive optional-test overlay, not a ready one-command alternative to this chapter's pair. Its placement selectors also belong to the later remote-worker design. Do not install it unchanged on the first single-server core, then interpret the absence of a running test as a core failure.

A supervised UERANSIM trial must supply the book identities and private subscriber values, repair/review the wrapper's gNB lookup, allocate distinct gNB/cell identity, select one UE process, and use the same live-core etiquette. Its acceptance chain is NG Setup, registration, PDU session, an allocated address on `uesimtun0`, and an interface-bound ping through the UPF. That is useful independent core evidence. The local historical report records such a user-plane result; this chapter makes no new UERANSIM runtime claim and does not replace the OAI gate with it.

> **With an AI agent.** Keep this a read-only comparison until a separate trial is approved.
>
> ```text
> Compare cloud/ueransim/chart/resources and deployment templates against
> Chapter 4's lab values. Trace GNB_HOSTNAME versus GNB_IP, top-level versus
> session S-NSSAI, fixed cell identity and one-UE-per-process requirements.
> Do not render credentials to shared output, install a Helm release, start
> a pod or join the AMF. Explain what its gate would prove independently
> of OAI and show the exact source lines behind each proposed correction.
> ```
>
> The human reviews those concrete corrections and the live-core window before any alternative deployment. No UERANSIM trial is required to proceed after the OAI gates pass.

### 4.10.1 From simulation to cabled to air

**What we are doing.** We are carrying the successful subscriber/core configuration into the next evidence level. The **backend** is the device implementation supplying samples: `librfsimulator.so` in simulation, a hardware-specific library for an SDR. The gNB selects its hardware address in `RUs`; the UE's historical option is named `--usrp-args` even for the kit's bladeRF backend. Those are different parsers. Do not assume that a gNB accepts every UE flag.

**Why.** Changing the smallest necessary set of inputs makes a new failure interpretable. It also exposes what has no hardware equivalent. A simulator's noise coefficient is not a TX gain, TCP 4043 is not an RF cable, and a loopback control connection does not configure a physical attenuator. The simulator's slower/faster-than-real-time operation can hide processing deadlines. Conducted work is the next deliberate gate before site propagation is introduced.

**Before you start.** Finish and preserve the applicable n1 FDD or n78 TDD simulated gates, stop their test modems and remove any UERANSIM acceptance release. Chapters 6 and 7 must establish hardware identity, matching firmware/driver, power, host timing and protected RF paths. Complete section 1.8.7's DL and UL arithmetic and gain calibration. An illustrative `0 - 60 - 2 = -62 dBm` is not a passed budget without measured transmitter output and actual receiver limits. For a phone, the protected path includes a closed shield box and measured coupling/leakage. We have not run a cabled test in our lab.

**Steps.**

1. **Simulated:** keep the accepted configuration and logs, noting whether the run was the baseline, AWGN experiment or n78 reference. **Cabled / conducted:** use the hardware substitutions below, with no radiating antenna attached outside the enclosure. **Over the air:** retain the physical backend and reviewed cell, then replace the contained path with the authorised antenna/filter arrangement and its power settings after Chapter 5. FDD retains concurrent separated directions; TDD retains its pattern plus real switching and neighbour synchronisation. These are staged alternatives, never three concurrent launches with the same test identity.

Table 4-3: Exact simulator-to-hardware mapping for Chapters 6 and 7. “Remove” means remove the option and its argument, where present.

| Simulated command/configuration | Cabled / conducted hardware equivalent | Over-the-air equivalent |
|---|---|---|
| gNB and UE `--rfsim` | Remove on both; build/select the actual hardware device library. | Same removal and library. |
| gNB `'--rfsimulator.[0].serveraddr' server`, UE peer `127.0.0.1`, optional `serverport` 4043 | Remove all these CLI fields; RF cables carry the signal instead of TCP. gNB adds `'--RUs.[0].sdr_addrs' "*:serial=$SDR_SERIAL"`; UE adds `--usrp-args "*:serial=$UE_SDR_SERIAL"` on bladeRF. | Same hardware-address flags; antennas carry the field. Other SDR families need Chapter 6's driver-specific address string. |
| `options = ("chanmod")`, `modelname`, `channelmod` list / noise sweep | Remove experimental simulator controls from the hardware configuration; replace with calculated fixed attenuation, measured losses and real receiver observations. | Remove the same controls; use actual surveyed propagation/interference and authorised power. |
| `--telnetsrv` and experimental loopback 9090/9091 blocks | Omit for the first physical test; no physical attenuation is set by this control connection. | Same omission unless a later reviewed monitoring procedure explicitly needs it. |
| Simulator's unsupported RF gain controls | gNB `'--RUs.[0].att_tx' "$CABLED_TX_ATT"`, `'--RUs.[0].max_rxgain' "$CABLED_RX_GAIN"`; UE `--ue-txgain "$CABLED_UE_TX_GAIN" --ue-rxgain "$CABLED_UE_RX_GAIN"`. Keep digital backoff separately via `'--L1s.[0].tx_amp_backoff_dB' "$TX_BACKOFF_DB"`. | gNB launcher maps `--tx-att "$TX_ATT" --rxgain "$RX_GAIN" --backoff "$TX_BACKOFF_DB"`; physical UE gains come from Chapter 7's authorised/calibrated procedure. Never treat a gain index as measured dBm. |
| n1 UE `-r "$N_PRB" --numerology "$NUMEROLOGY" --band "$NR_BAND" -C "$DL_FREQ_HZ" --CO "$UL_OFFSET_HZ" --ssb "$RFSIM_SSB_START"` | Keep the validated waveform tuple if the physical n1 plan is identical; use Chapter 6's physical gNB file and Chapter 7's hardware UE. | Same tuple only if Chapter 5 authorises/validates that channel. A new frequency requires coherent recalculation. |
| n78 UE `-r "$RFSIM_TDD_N_PRB" --numerology "$RFSIM_TDD_NUMEROLOGY" --band "$RFSIM_TDD_BAND" -C "$RFSIM_TDD_DL_FREQ_HZ" --CO 0 --ssb "$RFSIM_TDD_SSB_START"` | Carry the complete TDD grid/pattern, not merely the band flag; validate board switching and new band-specific loss/gain bounds. | Same plus authorised n78 channel, suitable antennas and neighbour timing/pattern. Reference simulation frequencies alone are not OTA authority. |
| gNB `'--gNBs.[0].min_rxtxtime' 6` | Preserve the tested processing allowance initially; hardware validation may impose additional requirements. It does not set the RF guard or sample clock. | Same principle; Chapter 6/7 must validate actual deadlines. |
| SIM3 private `ue.conf`, PLMN/TAC/slice/DNN | Keep the subscription if still the one idle software UE. Physical gNB/cell uses reviewed site IDs `$GNB_ID` / `$NR_CELL_ID`; retire test IDs before switching. | Same subscription/site identity rules; phones use SIM1/SIM2, not the simultaneously active software UE identity. |
| `oaitun_ue1`, pool check and `ping -I` | Same OAI software-UE packet checks, now with real radio processing. | Same for OAI UE; handset path gets Chapter 8's device-specific checks. |

2. Read the actual launcher mapping rather than guessing it. In `ran/scripts/5g-up.sh`, the hardware branch builds:

   ```bash
   RF_ARGS=(--RUs.[0].sdr_addrs "*:serial=$GNB_SERIAL" --RUs.[0].att_tx "$TX_ATT" --RUs.[0].max_rxgain "$RXGAIN")
   ```

   The final modem invocation also supplies `--L1s.[0].tx_amp_backoff_dB "$BACKOFF"`. These are source-variable names inside the script, not new lab variables to invent. The parser takes `--tx-att`, `--rxgain`, `--backoff`, `--serial` and `--rfsim`; each option has the spelling shown here. The launcher also checks hardware/host conditions, starts captures and may run a watchdog. Use Chapter 6's reviewed adapter and command, not a one-line excerpt of `RF_ARGS` as a standalone launch. Its simulator branch does not by itself allocate a unique test identity; sections 4.6–4.7 still own that requirement.

3. In the UE's `executables/nr-uesoftmodem.h`, verify `usrp-args`, `ue-rxgain` and `ue-txgain` before applying Table 4-3. The actual bladeRF library interprets its device settings; a similarly named USRP gain is not automatically equivalent output power. Chapter 7 also treats `--ue-fo-compensation --cont-fo-comp 1`, the frequency-offset compensation needed by our physical bladeRF UE to avoid the retune/stream stall recorded as R7. **Frequency-offset compensation** corrects oscillator mismatch; simulation does not reproduce that hardware fault simply by using the same flags. Keep this physical-only change explicit in the comparison.

**Check.** Before a human physical launch, the reviewed diff should show only the required backend, hardware address, measured gain/front-end, physical site identity and any validated timing/oscillator changes. It must contain no inherited TDD pattern in an n1 FDD file and no -190 MHz UL offset in an n78 TDD file. After launch, repeat NG Setup, radio connection, registration, session, bound packets and clean teardown. Then add hardware-specific gates: stable streaming, no sustained overruns, input levels inside the working range, safe component temperature and verified containment. OTA additionally needs written authority and actual site survey. No simulated success closes those additional gates.

**If it goes wrong.** Hardware open fails: inspect the selected backend/library and idle board identity through Chapter 6, without probing a board already in use. Attach passed in simulation but timing errors flood physically: inspect CPU power, clock and streaming before changing SIM keys; fault R10 links one such case to a throttled host. TDD alone overruns: inspect switching/timestamps and retain the R3 limitation. Conducted receiver overload: stop TX and repair the budget/attenuation before another attempt. No physical success should be attributed to the source-only mapping table.

> **With an AI agent.** Supply the accepted simulated files and proposed physical files without credential contents, plus public hardware specifications and measured budgets. Allow a source/diff review only.
>
> ```text
> Compare the accepted simulator pair with this conducted/OTA proposal.
> Account for every removed rfsim/channel/telnet flag, the two different
> hardware-address parsers, gains/backoff, site identities and FDD/TDD timing.
> Quote launcher and OAI source lines. Do not operate hardware, change power,
> start a transmitter or join the core. Return the minimal reviewable diff,
> missing physical evidence and the exact gates the human must run.
> ```
>
> The human verifies the chain, selects the authorised test mode and runs Chapters 6–7's physical gates.

## 4.11 Chapter gates, terms and hand-off

Keep the completed checklist beside the run evidence:

- [ ] The full OAI base matches `BASE_COMMIT`; parent, new-file and FlexRIC changes agree with the inventory.
- [ ] The Ubuntu/build source changes were reviewed, and the patch rehearsal passed without a commit.
- [ ] Both modem targets and required device libraries exist, with resolved dependencies and recorded provenance.
- [ ] A portable runtime, if selected, passed checksum, architecture, layout and library checks.
- [ ] Generated gNB/UE files use the book values, a distinct test identity and SIM3's explicit internet PDU request.
- [ ] The human checked attached UEs and approved the actual live-core test window.
- [ ] NG Setup, RRC connection, registration and session acceptance were observed at their appropriate endpoints.
- [ ] `oaitun_ue1` received an address in the internet pool; interface-bound pings passed both packet gates.
- [ ] Only this test's UE/gNB stopped; original evidence is retained privately with a separately sanitised copy.

- [ ] If attempted, the AWGN sweep retained named-model activation, readback, fresh active MAC samples, original-noise restoration and new sealed evidence; otherwise it is NOT RUN.
- [ ] If attempted, the n78 TDD reference passed the complete subscriber/ping/cleanup gates; a render alone is recorded only as preparation.
- [ ] If attempted, the n257 FR2 reference used the Chapter 6 adapter, aligned `RUs.bands` with band 257, preserved private modes and matched the printed 120 kHz/66-PRB/SSB-48 tuple. Live-core subscriber/ping/cleanup gates are recorded separately from the earlier no-core loopback RRCSetup result.
- [ ] The next-mode plan distinguishes conducted budgets/hardware timing from OTA survey/authority and claims no recorded cabled run.

### 4.11.1 Terms introduced in this chapter

- AI — artificial intelligence; here, software assistance for source/configuration work.
- OAI; Open5GS — the radio implementation and the separate core implementation used here.
- 5G; NR; SA — fifth-generation networking; New Radio; Standalone connection to a 5G core.
- RAN; gNB; UE; softmodem — access network; NR base station; subscriber device; software modem.
- SDR; bladeRF; USRP — software-defined radio; two hardware families supported by device modules.
- RF; baseband; I/Q sample — radio frequency; digital signal representation; in-phase/quadrature sample pair.
- PHY; Layer 2 — waveform processing; the protocol layers above it including MAC, RLC and PDCP.
- MAC; RLC; PDCP; SDAP; RRC — medium access; radio link control; packet convergence; QoS-flow adaptation; radio connection control.
- Uplink; downlink — UE towards network; network towards UE.
- Octet; radio unit; core — eight bits; sample-facing radio processing; subscriber/session network services.
- Authentication AMF; IMS — two-byte authentication field; IP Multimedia Subsystem for calls and multimedia.
- QoS; DRB — traffic treatment requirements; data radio bearer.
- NGAP; NAS; NG Setup; RRC_CONNECTED — gNB/core signalling; UE/core signalling; gNB/AMF setup; connected radio-control state.
- AMF; SMF; UPF — access/mobility management; session management; user-packet forwarding core functions.
- N2; N3; N4; N6 — gNB/AMF control; gNB/UPF user traffic; SMF/UPF control; UPF/data-network path.
- SCTP; TCP; UDP; GTP-U; GPRS; PFCP — message transport; byte-stream transport; datagrams; user-plane tunnelling; historical packet-service name; forwarding control.
- IP; IPv4; LAN; loopback; socket; DNS — packet addressing; version four; local network; same-host path; communication endpoint; name resolution.
- SIM; UICC; IMSI; K/Ki; OP; OPc; IMEISV — identity module; card platform; subscription identity; authentication key; operator input; derived operator value; equipment/software identity.
- PLMN; MCC; MNC; TAC; PCI — network identity; country/operator codes; tracking-area code; physical cell identity.
- gNB ID; NR cell identity — core-facing base-station identity and the distinct cell identity.
- PDU session; DNN; S-NSSAI; SST; SD — packet-service association; service name; slice selection; slice type; slice differentiator.
- PRB; SCS; numerology; SSB; ARFCN; Point A; CORESET — resource block; subcarrier spacing; timing/grid choice; synchronisation block; frequency raster number; grid anchor; control region.
- FDD; Hz; subcarrier; frequency-offset compensation — separated uplink/downlink frequencies; cycles per second; frequency component; carrier-clock error correction.
- 3GPP; DL NAS Transport — cellular standards partnership; downlink subscriber-signalling carriage.
- Binary; compiler; linker; shared library; symbolic link; runtime loading — compiled output; source translator; object combiner; reusable module; filesystem reference; startup module selection.
- Device interface; dynamic dependency resolution; thread; queue; CPU; RAM; GB — backend operations; library lookup; execution stream; work handoff; processor; working memory; gigabyte.
- Git; commit; tag; HEAD; working tree; index; origin; submodule — version control and its recorded revision, label, selected revision, editable files, staging area, remote name and embedded repository.
- Snapshot — recorded source state including tracked differences and new files.
- Patch; diff; unified diff; hunk; context line; mail patch — recorded changes, grouped edits and their location/metadata forms.
- Host library; CLI; udev rules — computer-side device software; terminal interface; Linux device-permission rules.
- CMake; Ninja; target; dependency; ASN.1; CPM; CI — build generator; executor; named output; prerequisite; protocol-description notation; dependency manager; automated integration checks.
- Archive; portable; x86-64; AVX2; checksum; SHA-256; zstd — transfer collection; specified host baseline; architecture; vector instructions; content comparison; digest algorithm; compression.
- FlexRIC; RIC; PHR; SIB8 — controller/agent software; RAN Intelligent Controller; power-margin report; warning system-information block.
- E2AP; service model — E2 message protocol; a supported function's reporting/control payload definition.
- Container; RUNPATH; glibc; libudev; E2; KPM — isolated user space; embedded library search path; C runtime; device-management library; RAN/controller interface; performance-reporting model.
- RF simulator; PHY-test mode; noS1 mode — sample transport backend; prearranged physical-layer test; core-bypass mode.
- WireGuard; file mode; offline — encrypted tunnel; filesystem permissions; operation without external fetches.
- Live core; attached UE; registration; metric; counter; gauge; Prometheus; JSON — shared running core; active subscriber context; access procedure; measured value; cumulative/current forms; metrics collector; structured text.
- Log; TUN; routing; ICMP; ping; NAT; masquerade; CIDR; MTU; PID — event record; virtual packet interface; path selection; control protocol; echo tool; address rewriting; egress source rewriting; address-prefix notation; packet-size limit; process identity.
- UERANSIM; Helm; chart; Kubernetes; pod; namespace; ConfigMap — alternative test RAN; package renderer; template package; workload manager; container group; resource scope; configuration object.

- Test mode; conducted; OTA; TDD — selected UE/gNB path; contained physical RF path; intentional radiated path; time-separated duplex.
- Channel model; AWGN; fading; TDL; channel tap — propagation transformation; additive white Gaussian noise; varying received path; delayed-copy model; one weighted delayed path.
- MCS; BLER; HARQ; filtered state — modulation/coding index; block-error measure; coding/feedback/retransmission; smoothed scheduler statistic.
- Telnet; enumeration; BWP; FR1; guard period — plaintext command interface; numeric option selector; bandwidth part; lower NR frequency range; direction-switching interval.
- Timing-advance offset; frequency-offset compensation — waveform timing offset distinct from UE range correction; correction of oscillator frequency mismatch.
- UTC; CSV; SHA-256; backend — common time reference; tabular text; checksum algorithm; sample-device implementation.
- FR2; mmWave; Msps — higher NR frequency range; millimetre-wave radio class; million complex samples per second.
- SDL; SUL; channel raster; synchronisation raster — supplementary downlink/uplink; channel alignment; permitted SSB search positions.
- Beam; beamforming; beam management; lower PHY — directional coverage; shaping an antenna pattern; beam selection/tracking; radio-side physical processing.
- Up/down-converter; phased array; precoding; O-RAN — radio-frequency translation; phase-controlled antenna elements; stream-to-antenna mapping; open radio interface architecture.
- SSB periodicity; SS_REF; k_SSB; offsetToPointA; RRCSetup — burst repetition interval; SSB reference frequency; residual SSB subcarrier offset; grid-relative SSB placement; radio-connection setup message.
- O-RU; split 7.2x; fhi_72; Category A — O-RAN radio unit; boundary within PHY processing; OAI's fronthaul library; radio category retaining precoding on the DU side.
- PTP; DPDK; S-plane — Precision Time Protocol; Data Plane Development Kit; fronthaul synchronisation plane.
- kHz; MHz; GHz; dB; dBm; RSRP; SNR — thousand/million/billion hertz; logarithmic ratio; power relative to one milliwatt; reference-signal received power; signal/noise ratio.

### 4.11.2 Sources and verification limits

- Kit [`get-oai.sh`](../ran/oai/get-oai.sh), [`build.sh`](../ran/oai/build.sh), [`build-portable.sh`](../ran/oai/build-portable.sh), [`package-build.sh`](../ran/oai/package-build.sh), portable builder and test harness, and [Appendix A](appendix-a-patch-series.md).

- OAI build and simulation documentation and examples: `doc/BUILD.md`, `doc/RUNMODEM.md`, `radio/rfsimulator/README.md`, `ci-scripts/conf_files/nrue.uicc.conf` and `nrue.uicc.2pdu.conf`.

- Channel modelling and n78 source at OAI tag 2026.w11 (commit `c1462838`): `radio/rfsimulator/{README.md,simulator.cpp,apply_channelmod.c}`, `openair1/SIMULATION/TOOLS/{DOC/channel_simulation.md,random_channel.c,sim.h}`, `common/utils/telnetsrv/{DOC/telnetusage.md,telnetsrv.c}`, `openair2/LAYER2/NR_MAC_gNB/{main.c,gNB_scheduler_primitives.c}`, `common/utils/nr/nr_common.c`, `executables/{nr-ru.c,nr-uesoftmodem.h}` and the two n78 reference configurations.

- FR2 source and examples: `ci-scripts/conf_files/gnb.sa.band257.u3.66prb.rfsim.conf`, `targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band257.u3.32prb.usrpx410.conf`, `doc/analog_beamforming.md`, `doc/ORAN_FHI7.2_Tutorial.md`, `openair2/GNB_APP/gnb_config.c`, `openair2/LAYER2/NR_MAC_gNB/config.c`, `openair2/LAYER2/NR_MAC_COMMON/nr_mac_common.c` and `executables/nr-ue.c`.

### 4.11.3 Where we go next

Chapter 5 surveys the intended site and selects an authorised carrier. Chapter 6 connects and configures the physical radio, then proves the cell on air. Keep this chapter's source/binary/configuration evidence: when physical reception fails, it lets you hold the working core and software state constant while investigating the added RF path.

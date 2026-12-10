# Appendix B — Symptom index

**Test modes**

Table B-1: How to identify the test path before interpreting a symptom. The command fragments show the changing arguments for the software user equipment (UE) and the bladeRF example. The linked sections give the complete launch commands and success gates.

| Mode | What you need | What changes in the commands | Proves | Does not prove |
|---|---|---|---|---|
| **sim** — Simulated | OpenAirInterface (OAI) base station and software UE, or UERANSIM (UE and Radio Access Network Simulator) for the core-only test | The `nr-softmodem` base station uses `-O "$HOME/ch06-twin/gnb.conf" --rfsim '--rfsimulator.[0].serveraddr' server '--gNBs.[0].min_rxtxtime' 6`. The `nr-uesoftmodem` uses its own file and waveform arguments, with `--rfsim '--rfsimulator.[0].serveraddr' "$RAN_HOST_IP"` when the server is on that host. Use the loopback address for the same-host run in [§6.13.1](06-physical-gnb-on-any-sdr.md#6131-run-your-rendered-configuration-as-an-rfsim-twin). UERANSIM uses the in-cluster procedure in [§3.7.4](03-5g-core.md#374-deploy-register-and-establish-one-simulated-packet-session). | The OAI physical-layer software receives samples, or the protocol simulator exercises the core. Either can test selected session and monitoring gates. | Physical radio timing, antenna coverage, radio hardware or commercial-phone behaviour. |
| **cabled** — Conducted | Commissioned radios, 50-ohm coax and rated fixed attenuators. For a phone, use coupling antennas inside a closed radio-frequency shield box. | Omit the simulator arguments and use the hardware configuration. The `5g-up` launcher uses `--serial "$SDR_SERIAL" --tx-att "$CABLED_TX_ATT" --rxgain "$CABLED_RX_GAIN" --backoff "$TX_BACKOFF_DB"`. For the bladeRF software UE use `--usrp-args "*:serial=$UE_SDR_SERIAL" --ue-txgain "$CABLED_UE_TX_GAIN" --ue-rxgain "$CABLED_UE_RX_GAIN"`. | The physical waveform, radio interface, driver and clocks at controlled path loss. | Antenna coverage and propagation at the site. |
| **OTA** — Over the air | Band-matched antennas, a survey and written authorisation for the site, band and power | Use the same hardware launcher and UE arguments with `"$TX_ATT"`, `"$RX_GAIN"`, `"$UE_TX_ATT"` and `"$UE_RX_GAIN"` in place of the four cabled values. A phone has no software modem command in either physical mode. | The actual radiated link and the subscriber used in the trial. | Performance at other sites, on other bands or with other devices. |

```bash
# on your workstation
source ~/lab.env      # every terminal, every host, every chapter
```

![Figure B-1: Troubleshooting from the process and access path to the media path](images/diagrams/ch12-troubleshooting-tree.svg)

*Figure B-1: Stop at the first failed boundary. The protocol milestone and the failing mode narrow the entries to inspect.*

**What we are doing.** This index maps a visible symptom or diagnostic message to the earliest gate worth checking. A **gate** is an observation the build requires before you continue. Use the layer sections when you know which subsystem failed, or search the [alphabetical master list](#b12-alphabetical-master-list) by the text you saw. A **gNB** is a 5G base station. A **UE (User Equipment)** is a phone or another subscriber device, including the software modem. The **RAN (Radio Access Network)** is the radio side of the mobile network. Other terms expand in the [glossary](appendix-c-glossary.md).

**Why.** The same outward failure can come from different boundaries. A connected call can lose its media inside the radio bearer, and a radio connection can complete before the core accepts the subscriber. Each entry gives a likely cause and a next check or fix, with a section that owns the full procedure and its expected output. Some entries include positive log landmarks so you can locate the first one missing. An ellipsis stands for varying or removed text. Mode tags describe where an entry applies. They also apply to shared hosting and core dependencies.

**Before you start.** Identify the host, selected test path, band and last passing gate. Use the present log and preserve the failed run privately. Search case-insensitively and omit instance numbers or other values that change from run to run. Fault codes such as O4 and D8 identify related entries in this appendix. Use the maintenance and radio permissions in [Chapter 0](00-before-you-begin.md) for any linked action.

Select the **NR (New Radio)** band using the OAI source table and planning method in [§5.3.5](05-spectrum-survey-and-radio-planning.md#535-every-nr-band-fr1-fr2-sdl-sul-shared-and-satellite) and [§5.8.5](05-spectrum-survey-and-radio-planning.md#585-plan-a-cell-in-any-band-with-ch05-bandspy). **FDD (Frequency Division Duplex)** uses separate uplink and downlink frequencies, as in n1. **TDD (Time Division Duplex)** uses a shared carrier with a slot pattern, switching guard and uplink random-access occasions, as in n78. In Frequency Range 1 (**FR1**), use the paired or unpaired table applicable to the actual band. Frequency Range 2 has its own random-access table. For **SDL (Supplementary Downlink)** and **SUL (Supplementary Uplink)** check the carrier supplying the complementary direction. The planning and authorisation gates also apply to shared n48 and unlicensed-band plans for n46/n96/n102. For **FR2 (Frequency Range 2)**, check source support for the selected band in the n257–n262 group and the physical frequency converter and antenna array or suitable radio. The n257 software reference is usable without millimetre-wave hardware. No physical FR2 test is recorded.

For any selected band, match the whole required receive and transmit ranges and instantaneous bandwidth to the hardware before interpreting a silent receiver. Table 6-15 groups the possibilities. The bladeRF 1 reaches low and mid FR1 through 3.8 GHz; the LimeSDR USB reaches through 3.8 GHz and the Mini through 3.5 GHz. The bladeRF 2.0 micro, the USRP B2xx and N310, and the X310 with the specified daughterboard reach up to 6 GHz, so they cover some of the shared or unlicensed range. An X310 with a different fitted module has different coverage. The X410 reaches the higher FR1 examples through 7.2 GHz, and its FR2 reference requires external conversion. A 7.2x O-RU has model-specific band coverage, including dedicated FR2 models. Confirm the provisional tuning limits, antennas or converter, waveform and timing for your exact radio revision. See [§6.15.1](06-physical-gnb-on-any-sdr.md#6151-band-reach-of-each-radio-family) for the full comparison and [§6.15.3](06-physical-gnb-on-any-sdr.md#6153-run-an-fr2-cell-in-the-simulator) for the n257 rfsim configuration.

For a conducted budget, take the selected transmitter's maximum power in **dBm**, meaning power relative to one milliwatt. Subtract the total cable, filter, coupling and pad losses in **dB (decibels)**, the unit for a power ratio, to get receiver input in dBm. The example in [§6.13.2](06-physical-gnb-on-any-sdr.md#6132-build-a-cabled-conducted-bench) works out **+8 − 1 − 30 − 30 = −53 dBm**, or **−63 dBm** with a further 10 dB pad. Those are arithmetic examples. Check both directions and each component's power rating and band coverage. Start with the highest approved attenuation and use the chapter's measured calibration gate. FDD uses separate paths. TDD needs a reviewed switching or splitter/combiner arrangement. No conducted run is recorded.

An **O-RU (O-RAN Radio Unit)** on **split 7.2x** handles low physical-layer processing and radio conversion, with high physical-layer processing in the **O-DU (O-RAN Distributed Unit)**. This is an alternative to a **split-8 SDR (Software-Defined Radio)**, which exchanges time-domain samples with the host. When diagnosing a 7.2x installation, check the dedicated **fronthaul**, the DU-to-radio link, and **PTP (Precision Time Protocol)** along with the ordinary cell gates. OAI's `doc/ORAN_FHI7.2_Tutorial.md` documents those hardware symptoms. See [§6.16](06-physical-gnb-on-any-sdr.md#616-o-ran-72x-fronthaul-radios-o-ru). The physical examples use their own hardware file and `--thread-pool "$FH_THREAD_POOL"` in both cabled and OTA modes. The hardware-library exercise adds `--phy-test` with the O-RU absent. The rfsim twin uses the simulator flags in Table B-1. The recorded n77 rfsim twin reached radio setup. Physical O-RU operation remains untested in our lab.

> **With an AI agent.** Give it the sanitised excerpt, the mode, the band and duplex, the last passing gate, the chapter section and the relevant fault-register row. Keep it read-only. Require the actual gate output before accepting a diagnosis. You own credential handling, RF controls and changes to live services.
>
> ```text
> Find the first missing or failing gate in this excerpt. Name the matching
> symptom and test mode, the linked chapter section and the exact observation
> that would distinguish the likeliest causes. Quote only sanitised evidence.
> Keep the original files and leave services, radios and credentials alone.
> ```

## B.1 Host

<a id="b-1-01"></a>

**`400 MHz under load`** — **cabled, OTA**

**Likely cause.** A weak charging dock held the lab host at its lowest clock. Thermal and firmware limits can look similar. **Fix and gate.** Use the correct supply and repeat the loaded frequency check. If the clock stays low, inspect cooling and power policy before starting the modem. [§2.10](02-lab-foundation.md#210-prepare-the-ran-host-without-starting-a-transmitter), [§6.10](06-physical-gnb-on-any-sdr.md#610-give-the-waveform-predictable-cpu-time)

<a id="b-1-02"></a>

**`AVX2 absent`** — **sim, cabled, OTA**

**Likely cause.** The CPU lacks the vector instructions required by this build. **Fix and gate.** Select a suitable host or a separately validated compatible build. Verify its instruction-set baseline before launching. [§2.10](02-lab-foundation.md#210-prepare-the-ran-host-without-starting-a-transmitter), [§4.5](04-ran-software-and-rfsim.md#45-choose-a-portable-bundle-when-compiling-here-is-unsuitable)

<a id="b-1-03"></a>

**`Boot does not reach Linux after power returns`** — **sim, cabled, OTA**

**Likely cause.** A firmware prompt, power alarm or boot-device problem can prevent unattended startup. **Fix and gate.** Inspect the console and firmware boot behaviour before diagnosing cluster services. [§2.4](02-lab-foundation.md#24-set-firmware-and-power-policy-before-remote-operation)

<a id="b-1-04"></a>

**`Cache or source dependency missing` / `stale build.ninja`** — **sim, cabled, OTA**

**Likely cause.** The offline dependency set is incomplete or CMake cached a different compiler or radio. **Fix and gate.** Inspect the required source and CMakeCache.txt. Reconfigure in a fresh directory for the intended build. [§4.2](04-ran-software-and-rfsim.md#42-restore-the-pinned-source-without-losing-existing-work), [§4.3](04-ran-software-and-rfsim.md#43-build-both-modems-and-check-their-libraries), [§10.3](10-oran-near-rt-ric-and-e2.md#103-build-the-matching-flexric-controller-plug-ins-and-monitor)

<a id="b-1-05"></a>

**`Checksum mismatch` / `changed sealed output`** — **sim, cabled, OTA**

**Likely cause.** The content differs from the recorded digest. A partial transfer, wrong archive or altered evidence can produce this result. **Fix and gate.** Keep the original evidence. Compare a separately verified copy. Give any new run its own files and checksum. [§0.6.4](00-before-you-begin.md#064-preserve-results-without-rewriting-history), [§4.5](04-ran-software-and-rfsim.md#45-choose-a-portable-bundle-when-compiling-here-is-unsuitable), [§12.10](12-operations-monitoring-and-troubleshooting.md#1210-make-a-nightly-backup-and-restore-it-into-empty-databases)

<a id="b-1-06"></a>

**`Clone or fetch fails` / `pinned Git object absent`** — **sim, cabled, OTA**

**Likely cause.** The remote is inaccessible or the offline cache lacks the pinned commit or submodule objects. **Fix and gate.** Compare the expected revision and cache contents. Restore the required objects from the approved offline source. [§0.2.3](00-before-you-begin.md#023-why-ignored-secrets-still-need-care), [§4.2](04-ran-software-and-rfsim.md#42-restore-the-pinned-source-without-losing-existing-work)

<a id="b-1-07"></a>

**`Command not found` / `missing envsubst, Helm or package import`** — **sim, cabled, OTA**

**Likely cause.** The tool is absent or the current shell and interpreter cannot find it. **Fix and gate.** Check the documented binary and interpreter paths. Install the required package for that host or enter the chapter's environment. [§0.5.3](00-before-you-begin.md#053-select-permission-according-to-the-task-and-host), [§2.5](02-lab-foundation.md#25-generate-the-site-profile-from-the-book-variables), [§3.3](03-5g-core.md#33-prepare-the-first-core-configuration-metrics-and-budgets)

<a id="b-1-08"></a>

**`Compiler killed` / `cc1 killed`** — **sim, cabled, OTA**

**Likely cause.** Parallel compilation exhausted memory in the recorded build. An old executable can remain after a failed attempt. **Fix and gate.** Check kernel memory evidence, reduce the build concurrency and verify the resulting binary and libraries. [§4.3](04-ran-software-and-rfsim.md#43-build-both-modems-and-check-their-libraries), [§6.3](06-physical-gnb-on-any-sdr.md#63-install-the-host-driver-and-select-the-oai-build), [§7.8](07-software-ue-self-test.md#78-apply-only-missing-patches-and-rebuild-the-ue)

<a id="b-1-09"></a>

**`Connection refused on SSH forward` / `local port already in use`** — **sim, cabled, OTA**

**Likely cause.** The forward ended, was opened on a different host, or lost its local listener to a port conflict. **Fix and gate.** Check the current listener and tunnel owner. Bring up the documented loopback forward again and repeat the service check. [§2.9](02-lab-foundation.md#29-add-the-workstation-and-optionally-a-second-node), [§3.6](03-5g-core.md#36-reach-the-webui-and-enter-sim1-field-by-field), [§11.5](11-multi-site-and-high-availability.md#115-recover-a-site-when-outbound-udp-fails)

<a id="b-1-10"></a>

**`Different lab.env values across hosts` / `empty variable` / `RAN_IF empty`** — **sim, cabled, OTA**

**Likely cause.** A shell may have stale exports. The RAN interface discovery also needs a working route on the RAN host. **Fix and gate.** Load the reviewed file in the correct terminal and compare only the named public fields. Establish the route before rendering the profile. [§0.3.2](00-before-you-begin.md#032-root-commands-and-the-environment-boundary), [§2.5](02-lab-foundation.md#25-generate-the-site-profile-from-the-book-variables)

<a id="b-1-11"></a>

**`Existing output directory` / `STOP reports that the destination exists`** — **sim, cabled, OTA**

**Likely cause.** An earlier run already owns the evidence path. **Fix and gate.** Preserve its recovery state and use a fresh directory for a different attempt. [§3.7.3](03-5g-core.md#373-prepare-a-simulated-core-acceptance-path-with-ueransim), [§6.14.2](06-physical-gnb-on-any-sdr.md#6142-generate-and-check-a-tdd-configuration), [§7.14](07-software-ue-self-test.md#714-diagnose-the-first-failed-boundary-and-stop-cleanly)

<a id="b-1-12"></a>

**`Failed sign-in` / `command refused` / `NOT RUN`** — **sim, cabled, OTA**

**Likely cause.** An agent may lack a working login, host access or permission. A summary without gate output leaves the result unknown. **Fix and gate.** Record the blocked command and its boundary. Have the authorised operator run the relevant chapter gate and preserve the output. [§0.5.3](00-before-you-begin.md#053-select-permission-according-to-the-task-and-host), [§0.6.4](00-before-you-begin.md#064-preserve-results-without-rewriting-history)

<a id="b-1-13"></a>

**`Illegal instruction`** — **sim, cabled, OTA**

**Likely cause.** The selected archive may require CPU instructions available only on the build host. **Fix and gate.** Compare CPU flags to the bundle's baseline and select the compatible artefact. [§2.10](02-lab-foundation.md#210-prepare-the-ran-host-without-starting-a-transmitter), [§4.5](04-ran-software-and-rfsim.md#45-choose-a-portable-bundle-when-compiling-here-is-unsuitable)

<a id="b-1-14"></a>

**`Listener or CPU consumer unexplained` / `suspected compromised host`** — **sim, cabled, OTA**

**Likely cause.** The machine differs from its reviewed baseline. **Fix and gate.** Keep the console available and follow the host investigation or clean rebuild procedure. [§2.6](02-lab-foundation.md#26-harden-access-before-installing-the-cluster), [§12.11](12-operations-monitoring-and-troubleshooting.md#1211-review-access-rotate-credentials-and-rehearse-a-clean-rebuild)

<a id="b-1-15"></a>

**`Malformed entry (Suite)`** — **sim, cabled, OTA**

**Likely cause.** The APT source entry was split across lines. Fault P2. **Fix and gate.** Write the repository entry on one line and rerun the package-source check. [§2.7](02-lab-foundation.md#27-prepare-each-kubernetes-node)

<a id="b-1-16"></a>

**`netplan generate fails` / `netplan try loses remote connection`** — **sim, cabled, OTA**

**Likely cause.** A syntax error or wrong address/interface can prevent generation or remove the active route. **Fix and gate.** Repair the reviewed file at the console, retain the rollback option and prove the new route before confirming. [§2.2](02-lab-foundation.md#22-install-the-os-and-establish-host-identity)

<a id="b-1-17"></a>

**`No selected NTP source` / `Leap status other than Normal`** — **sim, cabled, OTA**

**Likely cause.** The configured time service may be blocked or unreachable. **Fix and gate.** Use the approved reachable time service in lab.env. Confirm a selected source and normal leap status. For a physical 7.2x timing fault see §6.16.2 instead. [§2.3](02-lab-foundation.md#23-prove-internet-access-dns-and-time-synchronisation)

<a id="b-1-18"></a>

**`NOT FOUND in shared-library listing` / `wrong liboai_device.so backend`** — **sim, cabled, OTA**

**Likely cause.** The archive or native build is incomplete, or the generic runtime link points to a different device module. **Fix and gate.** Compare the binary, build cache, selected library and dependencies. Use the documented family link procedure while the modem is stopped. [§4.3](04-ran-software-and-rfsim.md#43-build-both-modems-and-check-their-libraries), [§4.5](04-ran-software-and-rfsim.md#45-choose-a-portable-bundle-when-compiling-here-is-unsuitable), [§6.3](06-physical-gnb-on-any-sdr.md#63-install-the-host-driver-and-select-the-oai-build)

<a id="b-1-19"></a>

**`Package downloads stall`** — **sim, cabled, OTA**

**Likely cause.** The selected mirror or IPv6 path stalled in fault T7. **Fix and gate.** Compare DNS and routes. Use the bounded IPv4 test in the chapter to distinguish address-family selection from a package-signature issue. [§2.3](02-lab-foundation.md#23-prove-internet-access-dns-and-time-synchronisation)

<a id="b-1-20"></a>

**`Patch does not apply` / `hunk context mismatch` / `already patched`** — **sim, cabled, OTA**

**Likely cause.** The base, enclosing function or snapshot state differs from the carrier's expected context. **Fix and gate.** Compare the source pin and forward/reverse checks. Reconstruct in a clean tree when needed and repeat the full build gate. [§4.2](04-ran-software-and-rfsim.md#42-restore-the-pinned-source-without-losing-existing-work), [§4.4](04-ran-software-and-rfsim.md#44-use-the-same-patch-workflow-in-every-later-chapter), [§7.8](07-software-ue-self-test.md#78-apply-only-missing-patches-and-rebuild-the-ue)

<a id="b-1-21"></a>

**`Permission denied (publickey)` / `locked out`** — **sim, cabled, OTA**

**Likely cause.** The password-only rejection is an expected hardening result. The same text during the required key login points to the user, key, permissions or effective SSH policy. **Fix and gate.** Keep the console open. Correct the intended key login and prove it in a second terminal. [§2.6](02-lab-foundation.md#26-harden-access-before-installing-the-cluster), [§12.11](12-operations-monitoring-and-troubleshooting.md#1211-review-access-rotate-credentials-and-rehearse-a-clean-rebuild)

<a id="b-1-22"></a>

**`Private configuration already tracked`** — **sim, cabled, OTA**

**Likely cause.** A private value entered version history before the ignore rule applied. **Fix and gate.** Use the incident and credential procedure for that value. Confirm subsequent evidence is sanitised. [§0.2.3](00-before-you-begin.md#023-why-ignored-secrets-still-need-care), [§0.6.4](00-before-you-begin.md#064-preserve-results-without-rewriting-history), [§12.11](12-operations-monitoring-and-troubleshooting.md#1211-review-access-rotate-credentials-and-rehearse-a-clean-rebuild)

<a id="b-1-23"></a>

**`Rendered directory missing` / `rendered profile still contains a template field`** — **sim, cabled, OTA**

**Likely cause.** A fresh checkout lacks generated files by design. A failed render or direct use of a template can also leave unresolved fields. **Fix and gate.** Generate the site profile from current lab.env and review the rendered output before applying it. [§0.2.3](00-before-you-begin.md#023-why-ignored-secrets-still-need-care), [§2.5](02-lab-foundation.md#25-generate-the-site-profile-from-the-book-variables), [§3.2.5](03-5g-core.md#325-the-inherited-pcf-and-mongodb-settings), [§9.3](09-ims-vonr-vinr-and-sms.md#93-read-the-ims-deployment-before-applying-it)

<a id="b-1-24"></a>

**`Stale remote command or build has no work after an edit`** — **sim, cabled, OTA**

**Likely cause.** The command or build came from a different revision or directory. **Fix and gate.** Compare Git revisions, the build directory and the executable in use. [§0.2.3](00-before-you-begin.md#023-why-ignored-secrets-still-need-care), [§4.4](04-ran-software-and-rfsim.md#44-use-the-same-patch-workflow-in-every-later-chapter), [§7.8](07-software-ue-self-test.md#78-apply-only-missing-patches-and-rebuild-the-ue)

<a id="b-1-25"></a>

**`Unable to resolve host`** — **sim, cabled, OTA**

**Likely cause.** The local hostname has no matching hosts entry, often because cloud-init rewrites it. Fault P1. **Fix and gate.** Correct the local mapping and its cloud-init ownership. Check resolution before retrying the privileged action. [§2.2](02-lab-foundation.md#22-install-the-os-and-establish-host-identity)

<a id="b-1-26"></a>

**`Unsupported distribution` / `unsupported OS`** — **sim, cabled, OTA**

**Likely cause.** The core role does not support that OS, or OAI's distribution allow-list does not include the detected release. **Fix and gate.** Use the supported core OS or check the reviewed build-helper change for the source pin. [§2.7](02-lab-foundation.md#27-prepare-each-kubernetes-node), [§4.3](04-ran-software-and-rfsim.md#43-build-both-modems-and-check-their-libraries)

## B.2 Kubernetes

<a id="b-2-01"></a>

**`API certificate error` / `local proxy healthy with no ready API backend`** — **sim, cabled, OTA**

**Likely cause.** The cluster entry, CA, backend list or peer route is wrong, or the API backend is unready. **Fix and gate.** Check the selected kubeconfig and backend/API readiness. Preserve certificate verification. [§2.9](02-lab-foundation.md#29-add-the-workstation-and-optionally-a-second-node), [§11.7](11-multi-site-and-high-availability.md#117-convert-the-primary-and-join-two-more-control-planes)

<a id="b-2-02"></a>

**`Calico InternalIP stale or wrong` / `pod network overlaps underlay`** — **sim, cabled, OTA**

**Likely cause.** Calico may select the wrong interface or retain an address from before a node change. An overlapping pool diverts traffic. Fault P7. **Fix and gate.** Use the reviewed non-overlapping plan and NodeInternalIP selection. Recheck the Calico process after the documented address-change recovery. [§1.10](01-architecture-and-planning.md#110-check-the-planning-values-without-contacting-the-network), [§2.8](02-lab-foundation.md#28-initialise-the-single-server-cluster), [§11.7](11-multi-site-and-high-availability.md#117-convert-the-primary-and-join-two-more-control-planes)

<a id="b-2-03"></a>

**`Cluster guard rejects the context`** — **sim, cabled, OTA**

**Likely cause.** The selected context, profile or node differs from the intended cluster. **Fix and gate.** Compare cluster identity and node addresses to the reviewed profile before creating or changing resources. [§3.4](03-5g-core.md#34-install-the-core-and-understand-every-deployment-action), [§11.7](11-multi-site-and-high-availability.md#117-convert-the-primary-and-join-two-more-control-planes)

<a id="b-2-04"></a>

**`ConfigMap loses Helm ownership`** — **sim, cabled, OTA**

**Likely cause.** Replacing the whole object removed the labels or annotations expected by the release. Fault O6. **Fix and gate.** Restore ownership and apply the reviewed change through values or a patch. [§3.8.2](03-5g-core.md#382-the-core-rebinder-idea)

<a id="b-2-05"></a>

**`Expected pods remain Pending` / `persistent volume claim Pending`** — **sim, cabled, OTA**

**Likely cause.** Scheduling can be blocked by taints, resources, storage class or disk/node placement. **Fix and gate.** Read pod and claim events, confirm class and eligible nodes, then recheck binding and readiness. [§2.8](02-lab-foundation.md#28-initialise-the-single-server-cluster), [§3.4](03-5g-core.md#34-install-the-core-and-understand-every-deployment-action), [§9.3](09-ims-vonr-vinr-and-sms.md#93-read-the-ims-deployment-before-applying-it), [§11.8](11-multi-site-and-high-availability.md#118-install-two-replica-storage-and-migrate-the-four-claims), [§12.2](12-operations-monitoring-and-troubleshooting.md#122-deploy-monitoring-on-the-selected-cluster)

<a id="b-2-06"></a>

**`EXTERNAL-IP pending` / `LoadBalancer address allocated but unreachable`** — **sim, cabled, OTA**

**Likely cause.** Allocation depends on the controller and pool, while reachability depends on the speaker, an endpoint and the LAN or routed advertisement. **Fix and gate.** Check those boundaries in order. A service address before deployment need not answer ping. [§2.8](02-lab-foundation.md#28-initialise-the-single-server-cluster), [§2.11](02-lab-foundation.md#211-pass-the-direct-lan-transport-gate-option-b), [§3.4](03-5g-core.md#34-install-the-core-and-understand-every-deployment-action), [§10.5](10-oran-near-rt-ric-and-e2.md#105-deploy-the-monitor-only-ric-in-kubernetes), [§12.2](12-operations-monitoring-and-troubleshooting.md#122-deploy-monitoring-on-the-selected-cluster)

<a id="b-2-07"></a>

**`Headless Service has no endpoints`** — **sim, cabled, OTA**

**Likely cause.** The selector or backing pods are wrong or missing. **Fix and gate.** Compare the selector with the target pods and inspect their readiness. Confirm resolution to current endpoints. [§3.4](03-5g-core.md#34-install-the-core-and-understand-every-deployment-action), [§3.5](03-5g-core.md#35-pass-the-core-and-transport-gates), [§9.4](09-ims-vonr-vinr-and-sms.md#94-deploy-ims-and-establish-two-pfcp-associations)

<a id="b-2-08"></a>

**`ImagePullBackOff`** — **sim, cabled, OTA**

**Likely cause.** The intended image is unavailable under that reference or the pull policy cannot use the imported image. **Fix and gate.** Verify the approved image, local import and pull policy on the scheduled node. Repeat the readiness gate. [§3.4](03-5g-core.md#34-install-the-core-and-understand-every-deployment-action), [§3.7.5](03-5g-core.md#375-send-packets-through-the-upf-measure-and-remove-the-test)

<a id="b-2-09"></a>

**`kubeadm join syntax error`** — **sim, cabled, OTA**

**Likely cause.** Literal placeholders or stale bootstrap values were supplied. Fault P4. **Fix and gate.** Generate a current join command on the intended control plane and preserve it privately. [§2.9](02-lab-foundation.md#29-add-the-workstation-and-optionally-a-second-node), [§11.7](11-multi-site-and-high-availability.md#117-convert-the-primary-and-join-two-more-control-planes)

<a id="b-2-10"></a>

**`kubectl localhost:8080 refused`** — **sim, cabled, OTA**

**Likely cause.** The invoking user has no usable kubeconfig. Fault P3. **Fix and gate.** Install or select the correct protected configuration. Verify that the context resolves to the expected cluster. [§2.9](02-lab-foundation.md#29-add-the-workstation-and-optionally-a-second-node)

<a id="b-2-11"></a>

**`MetalLB wait rejected`** — **sim, cabled, OTA**

**Likely cause.** The timeout had no time unit in fault P5. **Fix and gate.** Use the documented duration, such as `--timeout=120s`, and verify readiness afterwards. [§2.8](02-lab-foundation.md#28-initialise-the-single-server-cluster)

<a id="b-2-12"></a>

**`Migration aborts with unquiesced writers` / `original replicas still zero`** — **sim, cabled, OTA**

**Likely cause.** An old selector counted monitoring pods as writers, or an interrupted migration left workloads down. **Fix and gate.** Use the corrected writer selection and preserve the lock, state and source claim. Reconcile writer counts before resuming. [§11.8](11-multi-site-and-high-availability.md#118-install-two-replica-storage-and-migrate-the-four-claims)

<a id="b-2-13"></a>

**`Migration copy count mismatch`** — **sim, cabled, OTA**

**Likely cause.** The copied dataset differs or a writer changed the source. **Fix and gate.** Keep writers quiesced and retain the original claim. Investigate before switching storage. [§11.8](11-multi-site-and-high-availability.md#118-install-two-replica-storage-and-migrate-the-four-claims), [§12.10](12-operations-monitoring-and-troubleshooting.md#1210-make-a-nightly-backup-and-restore-it-into-empty-databases)

<a id="b-2-14"></a>

**`Mount fails for RIC Job or Deployment`** — **sim, cabled, OTA**

**Likely cause.** Volume path, placement, access or build identity is wrong. **Fix and gate.** Check that the Job and Deployment use compatible paths and land on the intended node. [§10.5](10-oran-near-rt-ric-and-e2.md#105-deploy-the-monitor-only-ric-in-kubernetes)

<a id="b-2-15"></a>

**`Node NotReady` / `swap still enabled` / `container runtime missing`** — **sim, cabled, OTA**

**Likely cause.** Runtime prerequisites or the pod network are incomplete. **Fix and gate.** Check the runtime journal, swap, kubelet and Calico Installation and pod events before admitting workloads. [§2.7](02-lab-foundation.md#27-prepare-each-kubernetes-node), [§2.8](02-lab-foundation.md#28-initialise-the-single-server-cluster)

<a id="b-2-16"></a>

**`Pod DNS fails across nodes`** — **sim, cabled, OTA**

**Likely cause.** Host filtering may admit node-LAN traffic while excluding pod/service sources, or DNS replicas may be inaccessible. **Fix and gate.** Check the reviewed ranges and actual DNS placement. Repeat a query across nodes. [§2.6](02-lab-foundation.md#26-harden-access-before-installing-the-cluster), [§11.9](11-multi-site-and-high-availability.md#119-place-workloads-spread-dns-and-open-longhorn-locally)

<a id="b-2-17"></a>

**`Quorum, leader or cluster-ID check fails` / `one voter missing`** — **sim, cabled, OTA**

**Likely cause.** A peer, route or storage dependency is unavailable or the member list is inconsistent. **Fix and gate.** Check voting endpoints and API readiness. Use the loss-and-recovery procedure and verify membership before moving workloads. [§11.7](11-multi-site-and-high-availability.md#117-convert-the-primary-and-join-two-more-control-planes), [§11.10](11-multi-site-and-high-availability.md#1110-drill-loss-failover-rebuild-and-failback)

<a id="b-2-18"></a>

**`Volume has one live replica` / `replica rebuild stalls`** — **sim, cabled, OTA**

**Likely cause.** The storage system has lost redundancy or cannot rebuild on eligible storage. **Fix and gate.** Inspect replica placement, rebuild state and disk health. Follow the failback gate before declaring the drill complete. [§11.8](11-multi-site-and-high-availability.md#118-install-two-replica-storage-and-migrate-the-four-claims), [§11.10](11-multi-site-and-high-availability.md#1110-drill-loss-failover-rebuild-and-failback)

## B.3 Core

<a id="b-3-01"></a>

**`AMF abort ran_ue` / `nsmf-handler.c:628`** — **sim, cabled, OTA**

**Likely cause.** The fault register attributes O13 to an SM-context update race in Open5GS 2.7.5. **Fix and gate.** Keep previous AMF logs and restart evidence. Evaluate an upstream fix against the pinned deployment before changing versions. [§3.8.2](03-5g-core.md#382-the-core-rebinder-idea)

<a id="b-3-02"></a>

**`AMF requests an obsolete SMF address` / `reactivation failed` / `Service Request every 10 s`** — **sim, cabled, OTA**

**Likely cause.** After SMF replacement, Open5GS 2.7.5 AMF can retain session contexts bound to the old pod address. Fault O12. **Fix and gate.** Verify the new SMF and PFCP first. In the maintenance window restart AMF, then the affected gNB, and prove fresh registration and packets. [§3.8.2](03-5g-core.md#382-the-core-rebinder-idea), [§9.4](09-ims-vonr-vinr-and-sms.md#94-deploy-ims-and-establish-two-pfcp-associations), [§12.8](12-operations-monitoring-and-troubleshooting.md#128-run-the-daily-preflight-stop-and-ordered-recovery)

<a id="b-3-03"></a>

**`Chart 2.2.9 not found`** — **sim, cabled, OTA**

**Likely cause.** The tutorial pin was superseded. Fault O1. **Fix and gate.** Use the vendored 2.3.4 chart and validate the values against its actual templates. Unknown Helm keys can have no effect. [§3.2](03-5g-core.md#32-read-and-render-the-values-contract), [§3.4](03-5g-core.md#34-install-the-core-and-understand-every-deployment-action)

<a id="b-3-04"></a>

**`Cleanup token mismatch` / `synthetic subscriber already exists`** — **sim**

**Likely cause.** The run cannot prove ownership of the current subscriber record. **Fix and gate.** Preserve the record. Use a different synthetic suffix or reconcile the test ownership before deleting anything. [§3.7.3](03-5g-core.md#373-prepare-a-simulated-core-acceptance-path-with-ueransim), [§3.7.5](03-5g-core.md#375-send-packets-through-the-upf-measure-and-remove-the-test)

<a id="b-3-05"></a>

**`Data-layer network functions crash-loop on first boot`** — **sim, cabled, OTA**

**Likely cause.** MongoDB was still initialising in fault O2. A Pending claim has a different cause. **Fix and gate.** Confirm storage binding and database readiness, then reassess the dependent pods. [§3.4](03-5g-core.md#34-install-the-core-and-understand-every-deployment-action), [§3.5](03-5g-core.md#35-pass-the-core-and-transport-gates)

<a id="b-3-06"></a>

**`DNN_NOT_SUPPORTED_OR_NOT_SUBSCRIBED` / `DNN_NOT_SUPPORTED` / `DNN Not Supported OR Not Subscribed in the Slice`** — **sim, cabled, OTA**

**Likely cause.** The requested DNN or the session-level slice disagrees with the advertisement or subscription. Fault U3 included a UE core dump. **Fix and gate.** Compare UE request, advertised slice, subscriber and SMF profiles. For UERANSIM reproduce the entire session entry. Retry one explicit session. [§3.7.4](03-5g-core.md#374-deploy-register-and-establish-one-simulated-packet-session), [§7.4](07-software-ue-self-test.md#74-write-the-subscriber-and-mandatory-pdu-session-configuration), [§8.9](08-sims-and-commercial-handsets.md#89-prepare-the-phones-settings-without-treating-a-menu-as-proof)

<a id="b-3-07"></a>

**`Field 'address' is missing`** — **sim**

**Likely cause.** UERANSIM's entrypoint could not resolve the short AMF name across namespaces. Fault U1. **Fix and gate.** Use the rendered AMF Service FQDN and check the resolved address before repeating the acceptance run. [§3.7.4](03-5g-core.md#374-deploy-register-and-establish-one-simulated-packet-session)

<a id="b-3-08"></a>

**`Field 'type' is missing`** — **sim**

**Likely cause.** A Helm list override replaced sibling fields inside the UERANSIM entry. Fault U4. **Fix and gate.** Reproduce the complete list item at the consuming schema and check the rendered result. [§3.7.4](03-5g-core.md#374-deploy-register-and-establish-one-simulated-packet-session)

<a id="b-3-09"></a>

**`IMS peer disappears` / `no P-CSCF key` / `smf.config.subnetList/mtu ignored`** — **sim, cabled, OTA**

**Likely cause.** The chart cannot express every SMF field through its convenience keys. The first-core overlay also intentionally removes the future IMS peer. **Fix and gate.** Use the full custom SMF body and the IMS-enabled render at the Chapter 9 stage. Review effective settings and both peers. [§3.2.2](03-5g-core.md#322-the-complete-smf-configuration), [§3.3](03-5g-core.md#33-prepare-the-first-core-configuration-metrics-and-budgets), [§9.4](09-ims-vonr-vinr-and-sms.md#94-deploy-ims-and-establish-two-pfcp-associations)

<a id="b-3-10"></a>

**`Metrics Service exists` / `SMF listener missing`** — **sim, cabled, OTA**

**Likely cause.** The Service can exist while the SMF configuration lacks a metrics listener. **Fix and gate.** Check and restore the reviewed metrics settings in the effective SMF body. Verify a fresh scrape and sample. [§3.3](03-5g-core.md#33-prepare-the-first-core-configuration-metrics-and-budgets), [§3.8](03-5g-core.md#38-change-names-and-recover-peers-in-the-right-order), [§11.10](11-multi-site-and-high-availability.md#1110-drill-loss-failover-rebuild-and-failback)

<a id="b-3-11"></a>

**`mongosh missing` / `wrong subscriber input path`** — **sim, cabled, OTA**

**Likely cause.** The running database image differs from the kit or the local request file was selected incorrectly. **Fix and gate.** Check image identity and the private input path before retrying against existing records. [§3.7.2](03-5g-core.md#372-where-open5gs-dbctl-fits)

<a id="b-3-12"></a>

**`No Heartbeat from UPF` / `No UPF available` / `restored/restarted loop` / `T3510`** — **sim, cabled, OTA**

**Likely cause.** The recorded PFCP instability came from the ClusterIP translation path over UDP. Fault O4 recurred on the IMS UPF in I1. **Fix and gate.** Use the headless Service with published endpoints and the correct PFCP advertisement. Verify the current pod address and one stable association to each installed UPF. Recover UPF and SMF before AMF and affected gNB when the session context has changed. [§3.5](03-5g-core.md#35-pass-the-core-and-transport-gates), [§3.8.2](03-5g-core.md#382-the-core-rebinder-idea), [§9.4](09-ims-vonr-vinr-and-sms.md#94-deploy-ims-and-establish-two-pfcp-associations), [§12.8](12-operations-monitoring-and-troubleshooting.md#128-run-the-daily-preflight-stop-and-ordered-recovery)

<a id="b-3-13"></a>

**`PCF refuses call QoS (403)`** — **sim, cabled, OTA**

**Likely cause.** The IMS subscription lacks the required 5QI 1/2 PCC rules. Fault O15. **Fix and gate.** Check the subscriber's IMS entry and the N5 request before changing call credentials. Verify policy and the resulting flow changes. [§3.7](03-5g-core.md#37-provision-all-three-subscriptions-once-ready-for-n5), [§9.5](09-ims-vonr-vinr-and-sms.md#95-provision-the-ims-identities-and-prove-discovery), [§9.10](09-ims-vonr-vinr-and-sms.md#910-second-and-third-modes-register-phones-then-call)

<a id="b-3-14"></a>

**`PFCP associated absent` / `sessions time out`** — **sim, cabled, OTA**

**Likely cause.** A continuously restored or absent association can block packet-session rules. An association to a stale address gives a similar result. **Fix and gate.** Use direct headless lookup and verify that the stable associated address is the current internet or IMS UPF pod. [§3.4](03-5g-core.md#34-install-the-core-and-understand-every-deployment-action), [§3.5](03-5g-core.md#35-pass-the-core-and-transport-gates), [§9.4](09-ims-vonr-vinr-and-sms.md#94-deploy-ims-and-establish-two-pfcp-associations)

<a id="b-3-15"></a>

**`Placeholder slice 0x111111` / `second UE session rejects selected slice`** — **sim, cabled, OTA**

**Likely cause.** Reference placeholders or a one-slice advertisement are still active. Faults O3 and X12. **Fix and gate.** Compare the core, gNB, UE and subscriber at each layer. Set every intended slice in the relevant lists. [§3.2](03-5g-core.md#32-read-and-render-the-values-contract), [§3.7.4](03-5g-core.md#374-deploy-register-and-establish-one-simulated-packet-session)

<a id="b-3-16"></a>

**`Registration accepted` / `session rejected after restart`** — **sim, cabled, OTA**

**Likely cause.** A stale PFCP association can outlive a process restart. Fault O5 records a recovery interval of about four minutes. **Fix and gate.** Observe association recovery at the current endpoint and repeat the session gate after it stabilises. [§3.5](03-5g-core.md#35-pass-the-core-and-transport-gates), [§3.8.2](03-5g-core.md#382-the-core-rebinder-idea)

<a id="b-3-17"></a>

**`Registration complete but not stable` / `old endpoint cached after rollout`** — **sim, cabled, OTA**

**Likely cause.** Readiness alone does not show that DNS, PFCP or the AMF's cached session uses the current peer. **Fix and gate.** Inspect current resolution and both association identities. Repeat an actual subscriber gate after the ordered recovery. [§3.8.2](03-5g-core.md#382-the-core-rebinder-idea), [§11.9](11-multi-site-and-high-availability.md#119-place-workloads-spread-dns-and-open-longhorn-locally), [§12.8](12-operations-monitoring-and-troubleshooting.md#128-run-the-daily-preflight-stop-and-ordered-recovery)

<a id="b-3-18"></a>

**`SCTP passes but NG Setup fails`** — **sim, cabled, OTA**

**Likely cause.** A generic association proves transport only. gNB identity, advertised PLMN, TAC or AMF state can block the NGAP procedure. **Fix and gate.** Compare both endpoints and their current configuration. Require a setup response from the intended AMF. [§3.5](03-5g-core.md#35-pass-the-core-and-transport-gates), [§6.12](06-physical-gnb-on-any-sdr.md#612-require-core-setup-scheduler-progress-and-an-observed-ssb), [§12.12](12-operations-monitoring-and-troubleshooting.md#1212-capture-first-then-test-one-boundary)

<a id="b-3-19"></a>

**`Session up but no traffic` / `gateway ping fails`** — **sim, cabled, OTA**

**Likely cause.** Fault O9 was an unreachable pod address advertised on N3. Other candidates include missing N4 state, a downlink route or filtering. **Fix and gate.** Compare advertised UPF address against the reachable Service, check UDP 2152 and tunnel identifiers in both directions, then verify PFCP and return routing. [§3.5](03-5g-core.md#35-pass-the-core-and-transport-gates), [§4.9](04-ran-software-and-rfsim.md#49-prove-subscriber-packets-then-stop-only-this-test), [§11.2](11-multi-site-and-high-availability.md#112-make-one-outbound-only-backhaul-work), [§12.12](12-operations-monitoring-and-troubleshooting.md#1212-capture-first-then-test-one-boundary)

## B.4 Transport

<a id="b-4-01"></a>

**`Antenna-side test passes but site loses both N2 and N3`** — **sim, cabled, OTA**

**Likely cause.** The backhaul, hub route owner or core may be unavailable. A tunnel-address ping tests only the hub. **Fix and gate.** Probe the named service routes in each direction and inspect hub/worker policy before changing the cell. [§11.2](11-multi-site-and-high-availability.md#112-make-one-outbound-only-backhaul-work), [§11.5](11-multi-site-and-high-availability.md#115-recover-a-site-when-outbound-udp-fails), [§11.6](11-multi-site-and-high-availability.md#116-separate-the-ha-node-mesh-from-the-site-hubs)

<a id="b-4-02"></a>

**`Capture empty` / `no packets in an open session` / `dumpcap leaves no file`** — **sim, cabled, OTA**

**Likely cause.** The selected interface, network namespace, link format, permissions or filter may exclude the expected frames. **Fix and gate.** Compare source binding and interface with the chapter's capture point. Confirm the restarted interface before collecting a fresh trace. [§6.11.3](06-physical-gnb-on-any-sdr.md#6113-stop-the-watchdog-before-its-modem), [§7.13](07-software-ue-self-test.md#713-read-the-statistics-and-packet-watcher-without-overstating-them), [§12.12](12-operations-monitoring-and-troubleshooting.md#1212-capture-first-then-test-one-boundary)

<a id="b-4-03"></a>

**`Handshake absent` / `no answer from the hub`** — **sim, cabled, OTA**

**Likely cause.** Endpoint, public-key pairing, route or outbound UDP policy can block WireGuard. **Fix and gate.** Confirm peer and transport from the site console. Use the documented SSH-backed fallback only after distinguishing policy from misconfiguration. [§2.12](02-lab-foundation.md#212-build-the-wireguard-transport-option-a), [§11.3](11-multi-site-and-high-availability.md#113-prepare-allocate-enrol-and-publish-the-site), [§11.5](11-multi-site-and-high-availability.md#115-recover-a-site-when-outbound-udp-fails)

<a id="b-4-04"></a>

**`Idle N2 dropped after minutes`** — **sim, cabled, OTA**

**Likely cause.** The recorded idle SCTP conntrack timeout was 210 seconds. Fault O10. **Fix and gate.** Check the configured 432000-second timeout on each relevant cluster node and repeat the idle association gate. [§2.7](02-lab-foundation.md#27-prepare-each-kubernetes-node), [§3.5](03-5g-core.md#35-pass-the-core-and-transport-gates)

<a id="b-4-05"></a>

**`Implausible pcap or RTP timings` / `excessive jitter`** — **sim, cabled, OTA**

**Likely cause.** A reader may interpret nanosecond pcap timestamps as microseconds. Capture loss and bad time correlation can also distort the result. Faults M2 and M4. **Fix and gate.** Inspect file magic, timestamp precision and capture drops. Align UTC before comparing events and use the supported decoder. [§7.13](07-software-ue-self-test.md#713-read-the-statistics-and-packet-watcher-without-overstating-them), [§9.11](09-ims-vonr-vinr-and-sms.md#911-capture-the-call-and-use-the-media-tools-honestly), [§12.12](12-operations-monitoring-and-troubleshooting.md#1212-capture-first-then-test-one-boundary)

<a id="b-4-06"></a>

**`Key files not written`** — **sim, cabled, OTA**

**Likely cause.** The shell performed redirection outside the privileged step. Fault T3. **Fix and gate.** Use the chapter's protected helper or privileged write path. Confirm permissions and public-file transfer without printing private material. [§2.12](02-lab-foundation.md#212-build-the-wireguard-transport-option-a)

<a id="b-4-07"></a>

**`Large payloads hang` / `small packets pass`** — **sim, cabled, OTA**

**Likely cause.** Outer GTP-U and WireGuard overhead reduced the usable payload. Fault T6. **Fix and gate.** Test non-fragmenting sizes in both directions. The recorded tunnel used a 1340-byte UE MTU with a 1420-byte WireGuard interface. The default direct LAN uses a 1400-byte UE MTU. [§2.12](02-lab-foundation.md#212-build-the-wireguard-transport-option-a), [§4.9](04-ran-software-and-rfsim.md#49-prove-subscriber-packets-then-stop-only-this-test), [§11.2](11-multi-site-and-high-availability.md#112-make-one-outbound-only-backhaul-work)

<a id="b-4-08"></a>

**`ncat missing in netshoot`** — **sim, cabled, OTA**

**Likely cause.** That image did not contain the assumed tool. Fault P6. **Fix and gate.** Use the documented socat SCTP test and require the peer's echoed data. [§2.9](02-lab-foundation.md#29-add-the-workstation-and-optionally-a-second-node)

<a id="b-4-09"></a>

**`No link light` / `route goes via gateway instead of directly to AMF`** — **sim, cabled, OTA**

**Likely cause.** The physical link or RAN address/prefix is wrong, or an old tunnel owns the route. **Fix and gate.** Check the wired interface, switch and route selection before changing Service configuration. [§2.1](02-lab-foundation.md#21-cable-and-address-the-lab), [§2.11](02-lab-foundation.md#211-pass-the-direct-lan-transport-gate-option-b)

<a id="b-4-10"></a>

**`No UDP reply` / `NO_REPLY_OR_LOOKUP_ERROR` / `UNEXPECTED_REPLY`** — **sim, cabled, OTA**

**Likely cause.** The target did not return the expected reply on this probe. DNS, UDP policy, the responder or the route can be responsible. **Fix and gate.** Read each probe result separately. Check the intended source, resolver and protocol before drawing a transport-wide conclusion. [§2.3](02-lab-foundation.md#23-prove-internet-access-dns-and-time-synchronisation), [§11.5](11-multi-site-and-high-availability.md#115-recover-a-site-when-outbound-udp-fails)

<a id="b-4-11"></a>

**`Only uplink flows` / `replies vanish on return path`** — **sim, cabled, OTA**

**Likely cause.** The site's AllowedIPs omitted the reply source or the worker had no route to the site tunnel. Faults T4 and T5. **Fix and gate.** Compare the actual inner source and the worker's route to the site prefix. Persist the route and allow only the approved ranges. [§2.12](02-lab-foundation.md#212-build-the-wireguard-transport-option-a), [§11.2](11-multi-site-and-high-availability.md#112-make-one-outbound-only-backhaul-work), [§11.6](11-multi-site-and-high-availability.md#116-separate-the-ha-node-mesh-from-the-site-hubs)

<a id="b-4-12"></a>

**`SCTP association never completes` / `SCTP to AMF never comes up`** — **sim, cabled, OTA**

**Likely cause.** Fault O7 used Local external traffic policy with the tunnel and pod on different nodes. Missing SCTP support, route, pool and filters can give the same symptom. **Fix and gate.** Check association traffic on both ends and use the reviewed Cluster policy for that topology. A TCP connection cannot prove SCTP. [§2.9](02-lab-foundation.md#29-add-the-workstation-and-optionally-a-second-node), [§3.5](03-5g-core.md#35-pass-the-core-and-transport-gates), [§6.12](06-physical-gnb-on-any-sdr.md#612-require-core-setup-scheduler-progress-and-an-observed-ssb)

<a id="b-4-13"></a>

**`Socket bind fails on tunnel address`** — **sim, cabled, OTA**

**Likely cause.** The process can be in a VM or namespace which does not own the tunnel address. Fault T1 used Docker Desktop. **Fix and gate.** Run in the documented host/native network environment and verify the address exists there first. [§2.12](02-lab-foundation.md#212-build-the-wireguard-transport-option-a), [§11.2](11-multi-site-and-high-availability.md#112-make-one-outbound-only-backhaul-work)

<a id="b-4-14"></a>

**`Tunnel up, nothing routed` / `rt_tables missing`** — **sim, cabled, OTA**

**Likely cause.** WireGuard was up but the policy-route setup lacked the routing-table names file. Fault T2. **Fix and gate.** Restore the documented OS-specific file or symlink and verify the active policy and route as well as the handshake. [§2.12](02-lab-foundation.md#212-build-the-wireguard-transport-option-a)

<a id="b-4-15"></a>

**`Wrong interface after restart`** — **sim, cabled, OTA**

**Likely cause.** A recreated interface or pod changed address or namespace. Fault M3. **Fix and gate.** Rediscover the live endpoint and bind the new probe to it before using an older capture or label. [§7.13](07-software-ue-self-test.md#713-read-the-statistics-and-packet-watcher-without-overstating-them), [§11.4](11-multi-site-and-high-availability.md#114-bring-up-two-cells-verify-traffic-and-calls-and-operate-them), [§12.12](12-operations-monitoring-and-troubleshooting.md#1212-capture-first-then-test-one-boundary)

## B.5 Radio

![Figure B-2: O-DU and O-RU share a fronthaul timing reference](images/diagrams/ch06-oran72.svg)

*Figure B-2: The split 7.2x timing path. Diagnose the external clock and Ethernet fronthaul separately from the core-facing path.*

<a id="b-5-01"></a>

**`17,000 RX overruns on n78` / `TDD overruns`** — **cabled, OTA**

**Likely cause.** Fault R3 occurred in the bladeRF TDD switching/timing path. A successful FDD run uses separate frequency paths and leaves this behaviour untested. **Fix and gate.** Prove the band and TDD pattern in rfsim first, then check switching, host and driver using the physical gate. Use the demonstrated FDD baseline to isolate the difference. [§4.9.2](04-ran-software-and-rfsim.md#492-validate-a-complete-n78-tdd-variant-in-rfsim), [§6.14](06-physical-gnb-on-any-sdr.md#614-fdd-or-tdd-configure-a-tdd-cell), [§6.17](06-physical-gnb-on-any-sdr.md#617-keep-the-ranradio-fault-history-beside-the-bench)

<a id="b-5-02"></a>

**`480M` / `Device does not operate at max speed` / `no SuperSpeed`** — **cabled, OTA**

**Likely cause.** A USB 2 link cannot sustain the intended sample stream. A cable, hub or port can force fallback. **Fix and gate.** Check topology and negotiate the required USB mode before opening the device. [§2.10](02-lab-foundation.md#210-prepare-the-ran-host-without-starting-a-transmitter), [§6.5.1](06-physical-gnb-on-any-sdr.md#651-a-clock-fault-that-looked-like-software), [§11.4](11-multi-site-and-high-availability.md#114-bring-up-two-cells-verify-traffic-and-calls-and-operate-them)

<a id="b-5-03"></a>

**`Attenuator hot or rated below carrier` / `near damage limit`** — **cabled**

**Likely cause.** The fixed pad may be dissipating too much power or operating outside its specified band. **Fix and gate.** Stop TX. Check input power and rating for each pad in both directions, then recalculate the path and verify the receiver working range. [§1.8.7](01-architecture-and-planning.md#187-test-modes), [§6.13.2](06-physical-gnb-on-any-sdr.md#6132-build-a-cabled-conducted-bench), [§7.11](07-software-ue-self-test.md#711-second-pass-conducted-fdd-paths-and-gain-calibration)

<a id="b-5-04"></a>

**`Band absent from nr_bandtable[]` / `SSB SCS shown as -`** — **sim, cabled, OTA**

**Likely cause.** A band may be absent in the pin, or that row has no SSB raster. SUL carries uplink only. The table and synchronisation entries answer different questions. **Fix and gate.** Check the selected band in the pinned source and the available SSB spacings. Choose a supported two-way plan. SDL and SUL require a compatible anchor. [§5.3.5](05-spectrum-survey-and-radio-planning.md#535-every-nr-band-fr1-fr2-sdl-sul-shared-and-satellite), [§5.8.5](05-spectrum-survey-and-radio-planning.md#585-plan-a-cell-in-any-band-with-ch05-bandspy), [§6.15](06-physical-gnb-on-any-sdr.md#615-any-band-what-your-radio-can-reach-and-fr2-millimetre-wave)

<a id="b-5-05"></a>

**`bladeRF inoperable after firmware update` / `version query times out`** — **cabled, OTA**

**Likely cause.** The historical FPGA and firmware were incompatible. Loss of power, missing autoload or a dark D1 clock fault can also leave a board silent. **Fix and gate.** Verify the idle board, image/model pairing, enumeration and clock/power chain. Follow the matching image procedure for that board. [§6.4](06-physical-gnb-on-any-sdr.md#64-identify-the-board-then-provision-matching-images), [§6.5.1](06-physical-gnb-on-any-sdr.md#651-a-clock-fault-that-looked-like-software), [§6.17](06-physical-gnb-on-any-sdr.md#617-keep-the-ranradio-fault-history-beside-the-bench)

<a id="b-5-06"></a>

**`Capture overflow` / `quiet survey outside supported tuning range`** — **cabled, OTA**

**Likely cause.** An unsupported tuner setting or sample drops can make an otherwise busy frequency look quiet. **Fix and gate.** Verify instrument coverage and intact sample counts before interpreting signal absence. [§5.5.3](05-spectrum-survey-and-radio-planning.md#553-rtl_power-inexpensive-reception-within-tuner-limits), [§5.5.4](05-spectrum-survey-and-radio-planning.md#554-uhd-discovery-live-fft-and-a-usrp-sample-file), [§5.7.1](05-spectrum-survey-and-radio-planning.md#571-understand-the-wrappers-control-flow)

<a id="b-5-07"></a>

**`CLIPPING: lower --gain` / `flat spectrum at high level` / `spurs grow with gain`** — **cabled, OTA**

**Likely cause.** The receiver may be saturating, or digital scaling or AGC may be hiding the real signal. **Fix and gate.** Check peak samples and manual gain. With TX stopped, add properly rated conducted attenuation or choose a lower receive gain and retain comparable captures. [§5.4](05-spectrum-survey-and-radio-planning.md#54-establish-the-receive-arrangement-and-choose-gain), [§5.5.2](05-spectrum-survey-and-radio-planning.md#552-hackrf_sweep-a-fast-wide-range-survey), [§5.6.3](05-spectrum-survey-and-radio-planning.md#563-prove-the-survey-chain-in-three-test-modes-before-you-trust-it), [§6.9](06-physical-gnb-on-any-sdr.md#69-set-digital-level-tx-gain-and-rx-gain-separately)

<a id="b-5-08"></a>

**`Continuous reported for a known TDD carrier` / `everything bursty` / `period twice expected`** — **cabled, OTA**

**Likely cause.** The capture may contain no adjacent noise floor or have missing samples. Weak irregular UL or too long a window can disguise the true period. **Fix and gate.** Use wider coverage or the documented noise estimate, inspect the time plot and verify the tool's period against the repeated DL, switching and UL intervals. [§5.7.2](05-spectrum-survey-and-radio-planning.md#572-survey-a-tdd-band-bursts-duty-cycle-and-synchronisation)

<a id="b-5-09"></a>

**`Everything worse than OTA on the conducted bench` / `second direction breaks the link`** — **cabled**

**Likely cause.** Direct RF coupling can bypass pads. Adding the second direction can reveal overload or shared USB, CPU or supply contention. **Fix and gate.** Stop transmitters, check isolation and budgets for each direction, then check the physical hosts and paths one at a time. [§6.6](06-physical-gnb-on-any-sdr.md#66-build-an-fdd-rf-front-end), [§6.13.2](06-physical-gnb-on-any-sdr.md#6132-build-a-cabled-conducted-bench), [§7.11](07-software-ue-self-test.md#711-second-pass-conducted-fdd-paths-and-gain-calibration)

<a id="b-5-10"></a>

**`Extra centre spike` / `quiet notch treated as a candidate`** — **cabled, OTA**

**Likely cause.** Receiver DC follows receiver tuning. Transmitter LO feedthrough follows the transmit carrier. A masked gap can resemble a clear interval. **Fix and gate.** Compare offset tunings and keep only fully covered bins. Preserve the original observations. [§5.4](05-spectrum-survey-and-radio-planning.md#54-establish-the-receive-arrangement-and-choose-gain), [§5.5.1](05-spectrum-survey-and-radio-planning.md#551-soapy_power-one-sweep-interface-several-devices), [§5.10.2](05-spectrum-survey-and-radio-planning.md#5102-read-real-probe-output-line-by-line)

<a id="b-5-11"></a>

**`FR2 reference works in rfsim` / `hardware cannot tune`** — **cabled, OTA**

**Likely cause.** A device may tune an intermediate frequency only. The FR2 conversion, phased array or beam chain is missing. **Fix and gate.** Check both centre and edges plus instantaneous bandwidth against the selected radio. Use the FR2 rfsim reference for software isolation and §6.16 for an O-RU alternative. No physical FR2 run is recorded. [§4.9.3](04-ran-software-and-rfsim.md#493-run-an-fr2-n257-reference-against-the-core-without-mmwave-hardware), [§6.15](06-physical-gnb-on-any-sdr.md#615-any-band-what-your-radio-can-reach-and-fr2-millimetre-wave), [§8.7](08-sims-and-commercial-handsets.md#87-match-the-handset-and-radio-to-any-selected-nr-band)

<a id="b-5-12"></a>

**`High SNR with many CRC errors` / `strong RX with poor decoding`** — **cabled, OTA**

**Likely cause.** Excess input or distorted transmitted samples can yield a strong reading with bad decoding. **Fix and gate.** Stop first and check receiver compression, rated loss and transmitter clipping. Recheck UL and DL separately. [§5.4](05-spectrum-survey-and-radio-planning.md#54-establish-the-receive-arrangement-and-choose-gain), [§6.6](06-physical-gnb-on-any-sdr.md#66-build-an-fdd-rf-front-end), [§6.13.2](06-physical-gnb-on-any-sdr.md#6132-build-a-cabled-conducted-bench), [§7.11](07-software-ue-self-test.md#711-second-pass-conducted-fdd-paths-and-gain-calibration)

<a id="b-5-13"></a>

**`Jump in frame counter`** — **cabled, OTA**

**Likely cause.** The O-RU and O-DU clocks disagree. Repeated jumps are an S-plane failure in the upstream example. **Fix and gate.** Verify PTP domain, grandmaster, NIC hardware timestamps, boundary clock and both clock processes. Confirm that the logs stop jumping and fronthaul counters progress. The rfsim twin has no S-plane. [§6.16.2](06-physical-gnb-on-any-sdr.md#6162-prepare-the-o-du-host), [§6.16.6](06-physical-gnb-on-any-sdr.md#6166-start-the-o-du-and-read-the-fronthaul-counters)

<a id="b-5-14"></a>

**`Manual RX gain only` / `no calibration tables`** — **cabled, OTA**

**Likely cause.** The driver uses manual gain. Missing analogue/DC corrections are a separate calibration issue in R5. **Fix and gate.** Calibrate the correct idle board using the documented LMS/DC steps and compare tables by board identity. [§6.5](06-physical-gnb-on-any-sdr.md#65-prove-usb-power-topology-and-calibration), [§6.17](06-physical-gnb-on-any-sdr.md#617-keep-the-ranradio-fault-history-beside-the-bench)

<a id="b-5-15"></a>

**`MCS stuck at 0, BLER 3–7%` / `strong signal and low MCS`** — **cabled, OTA**

**Likely cause.** The recorded combination in fault R9 used clipping-prone digital backoff and low RX gain. In other tests a weak or interfered path can give a similar result. **Fix and gate.** Review digital backoff, analogue gain and actual received levels separately. For TDD confirm current directional opportunities before interpreting averages. [§6.9](06-physical-gnb-on-any-sdr.md#69-set-digital-level-tx-gain-and-rx-gain-separately), [§6.17](06-physical-gnb-on-any-sdr.md#617-keep-the-ranradio-fault-history-beside-the-bench), [§7.13](07-software-ue-self-test.md#713-read-the-statistics-and-packet-watcher-without-overstating-them)

<a id="b-5-16"></a>

**`mixed power units` / `no fully covered output bins`** — **cabled, OTA**

**Likely cause.** Incomparable inputs were combined or there are holes at the bin/capture edges. **Fix and gate.** Split by unit and acquisition settings. Overlap capture tunings and check coverage before ranking channels. [§5.6.2](05-spectrum-survey-and-radio-planning.md#562-read-the-three-outputs-and-recognise-their-limits)

<a id="b-5-17"></a>

**`ModuleNotFoundError: SoapySDR` / `native discovery works but Soapy fails`** — **cabled, OTA**

**Likely cause.** The Python binding or module for the selected device is absent in that environment. **Fix and gate.** Verify module/library discovery and import in the same interpreter on the host doing the survey. [§5.5.1](05-spectrum-survey-and-radio-planning.md#551-soapy_power-one-sweep-interface-several-devices), [§5.5.6](05-spectrum-survey-and-radio-planning.md#556-limesdr-native-discovery-and-the-common-receive-path), [§5.6.3](05-spectrum-survey-and-radio-planning.md#563-prove-the-survey-chain-in-three-test-modes-before-you-trust-it)

<a id="b-5-18"></a>

**`No devices found` / `television driver claims SDR`** — **cabled, OTA**

**Likely cause.** Permissions, selector, native library or driver ownership can hide the device. **Fix and gate.** Check device documentation and discovery on an idle board using the chapter's driver path. [§5.5.1](05-spectrum-survey-and-radio-planning.md#551-soapy_power-one-sweep-interface-several-devices), [§5.5.3](05-spectrum-survey-and-radio-planning.md#553-rtl_power-inexpensive-reception-within-tuner-limits), [§6.4](06-physical-gnb-on-any-sdr.md#64-identify-the-board-then-provision-matching-images)

<a id="b-5-19"></a>

**`No FDD candidates despite clear DL` / `occupancy falls after failed capture`** — **OTA**

**Likely cause.** The paired UL may be busy or under-sampled. Missing epochs can bias occupancy downwards. **Fix and gate.** Inspect both bands and the observation counts. For TDD, inspect the shared range and its time structure. [§5.6.2](05-spectrum-survey-and-radio-planning.md#562-read-the-three-outputs-and-recognise-their-limits), [§5.7.1](05-spectrum-survey-and-radio-planning.md#571-understand-the-wrappers-control-flow)

<a id="b-5-20"></a>

**`No signal at all` / `no SSB on physical receive path`** — **cabled, OTA**

**Likely cause.** The RF route may be open, tuned wrongly or blocked by the front end. **Fix and gate.** Check both path endpoints and band coverage. In FDD use the paired path. In TDD check the shared carrier and switching. [§6.6](06-physical-gnb-on-any-sdr.md#66-build-an-fdd-rf-front-end), [§6.12](06-physical-gnb-on-any-sdr.md#612-require-core-setup-scheduler-progress-and-an-observed-ssb), [§7.11](07-software-ue-self-test.md#711-second-pass-conducted-fdd-paths-and-gain-calibration)

<a id="b-5-21"></a>

**`No signal` / `no tone visible` / `writeStream error` / `tone in wrong bin`** — **cabled**

**Likely cause.** An open cable, wrong port/channel, failed sample stream, inadequate gain or inaccurate oscillator can hide or move the tone. **Fix and gate.** Confirm the rated path and stream on both ends. Use the independent reference check for a large offset before changing the gain. [§5.6.3](05-spectrum-survey-and-radio-planning.md#563-prove-the-survey-chain-in-three-test-modes-before-you-trust-it), [§6.6](06-physical-gnb-on-any-sdr.md#66-build-an-fdd-rf-front-end)

<a id="b-5-22"></a>

**`no SSB found` / `--fs must be a multiple of 3.84e6`** — **cabled, OTA**

**Likely cause.** The survey probe may see no complete SSB at the selected tuning or the sample rate may violate its processing assumptions. **Fix and gate.** Check the live scheduler, RF path, raster and capture geometry. Use a compatible recording/probe for that band and SSB spacing. [§5.10.1](05-spectrum-survey-and-radio-planning.md#5101-follow-the-complete-probe-path), [§5.10.3](05-spectrum-survey-and-radio-planning.md#5103-use-another-receiver-without-pretending-capture-is-generic), [§6.12](06-physical-gnb-on-any-sdr.md#612-require-core-setup-scheduler-progress-and-an-observed-ssb)

<a id="b-5-23"></a>

**`O-RU damage or alarms after power change`** — **cabled, OTA**

**Likely cause.** The configured transmit scaling may exceed the vendor limit. **Fix and gate.** Stop and restore the reviewed vendor setting. Recheck scaling, the RF path and ratings before trying again. [§6.16.1](06-physical-gnb-on-any-sdr.md#6161-hardware-you-need), [§6.16.6](06-physical-gnb-on-any-sdr.md#6166-start-the-o-du-and-read-the-fronthaul-counters)

<a id="b-5-24"></a>

**`ptp4l never reaches SLAVE` / `rms jumps`** — **cabled, OTA**

**Likely cause.** Wrong domain, unsuitable timestamping, competing time service or missing timing/kernel settings can prevent stable lock. **Fix and gate.** Inspect the tutorial's PTP process and timestamping checks, then prove lock and stable offset before diagnosing radio access. [§6.16.2](06-physical-gnb-on-any-sdr.md#6162-prepare-the-o-du-host)

<a id="b-5-25"></a>

**`Received Time doesn't correspond to the time we think it is`** — **cabled, OTA**

**Likely cause.** A repeat of the slot/frame mismatch shown upstream means the packet time and the O-DU's local clock disagree. **Fix and gate.** Check PTP and the O-RU's synchronisation source before changing RF parameters. Compare both clocks and the counter history afterwards. [§6.16.2](06-physical-gnb-on-any-sdr.md#6162-prepare-the-o-du-host), [§6.16.6](06-physical-gnb-on-any-sdr.md#6166-start-the-o-du-and-read-the-fronthaul-counters)

<a id="b-5-26"></a>

**`Unequal per-port counters`** — **cabled, OTA**

**Likely cause.** One or more eAxC streams may be losing packets through a queue, path MTU or timing issue. **Fix and gate.** Compare port and stream counters, ring configuration, end-to-end MTU and core isolation. [§6.16.6](06-physical-gnb-on-any-sdr.md#6166-start-the-o-du-and-read-the-fronthaul-counters)

<a id="b-5-27"></a>

**`USB disconnect` / `gNB board drops off USB` / `opening a board kills the gNB`** — **cabled, OTA**

**Likely cause.** Heat or supply sag caused drops under load in R11. In R12 a utility opened the owned board and reset USB. **Fix and gate.** Check cooling, supply, hub and cable. Restore exclusive device ownership before a fresh test. [§0.4](00-before-you-begin.md#04-agree-the-safety-boundaries-before-powering-a-radio), [§6.5.1](06-physical-gnb-on-any-sdr.md#651-a-clock-fault-that-looked-like-software), [§6.9](06-physical-gnb-on-any-sdr.md#69-set-digital-level-tx-gain-and-rx-gain-separately), [§6.17](06-physical-gnb-on-any-sdr.md#617-keep-the-ranradio-fault-history-beside-the-bench)

<a id="b-5-28"></a>

**`Wrong frequency after measurement` / `nominal channel edge outside band`** — **sim, cabled, OTA**

**Likely cause.** A valid occupied grid can still place a nominal channel edge outside its permitted interval. **Fix and gate.** Check both nominal edges against the selected band and site authorisation before adopting the plan. [§5.3.5](05-spectrum-survey-and-radio-planning.md#535-every-nr-band-fr1-fr2-sdl-sul-shared-and-satellite), [§5.8.4](05-spectrum-survey-and-radio-planning.md#584-work-a-tdd-example-n78-at-30-khz), [§5.8.5](05-spectrum-survey-and-radio-planning.md#585-plan-a-cell-in-any-band-with-ch05-bandspy)

<a id="b-5-29"></a>

**`Zero RX counters` / `rx counters near 0, all PUSCH/PRACH 0`** — **cabled, OTA**

**Likely cause.** In the OAI tutorial this means no useful packets from the O-RU. Wrong DU MAC, VLAN or inactive carrier is plausible. **Fix and gate.** Verify activation and mirror the fronthaul switch port. Inspect destination MAC and VLAN before changing the air-interface tuple. [§6.16.6](06-physical-gnb-on-any-sdr.md#6166-start-the-o-du-and-read-the-fronthaul-counters), [§12.9](12-operations-monitoring-and-troubleshooting.md#129-repair-msg3-parsing-and-monitor-a-stalled-scheduler)

## B.6 OAI gNB

The launcher calls the same modem in each mode. In the split-8 bladeRF branch, the kit maps the serial, TX attenuation and RX gain to these OAI options. Its watchdog then looks for the frame, setup and shutdown markers. See [§6.11.3](06-physical-gnb-on-any-sdr.md#6113-stop-the-watchdog-before-its-modem), [§12.9](12-operations-monitoring-and-troubleshooting.md#129-repair-msg3-parsing-and-monitor-a-stalled-scheduler).

```bash
RF_ARGS=(--RUs.[0].sdr_addrs "*:serial=$GNB_SERIAL" --RUs.[0].att_tx "$TX_ATT" --RUs.[0].max_rxgain "$RXGAIN")
```

This is an excerpt from the launcher. The local names on the right are assigned by the script from the selected device and flags. The hardware launch fragments in Table B-1 use the book variables.

<a id="b-6-01"></a>

**`Abort on transform size`** — **sim, cabled, OTA**

**Likely cause.** The `-E` flag selected three-quarter sampling in fault R2. **Fix and gate.** Remove it for the documented waveform and recheck the transform and sample-rate pairing. [§6.17](06-physical-gnb-on-any-sdr.md#617-keep-the-ranradio-fault-history-beside-the-bench)

<a id="b-6-02"></a>

**`AMF state = 0` / `Received SCTP SHUTDOWN EVENT`** — **sim, cabled, OTA**

**Likely cause.** The state line can appear during reconnection. The SCTP shutdown event is direct evidence of loss of the association, followed by a potential reconnect. **Fix and gate.** Correlate the shutdown and the next `Received NGSetupResponse from AMF`. Check transport and AMF before changing RF. [§6.11.3](06-physical-gnb-on-any-sdr.md#6113-stop-the-watchdog-before-its-modem), [§6.12](06-physical-gnb-on-any-sdr.md#612-require-core-setup-scheduler-progress-and-an-observed-ssb), [§12.8](12-operations-monitoring-and-troubleshooting.md#128-run-the-daily-preflight-stop-and-ordered-recovery)

<a id="b-6-03"></a>

**`Assertion (req_drb->numQosFlow2Setup == 1)` / `can only handle one QoS Flow per DRB` / `DevAssert(nb_qos == 1)`** — **sim, cabled, OTA**

**Likely cause.** The older bearer setup and modify path assumed one flow, which breaks multi-flow reconnects or voice/video changes. Faults D3 and D7. **Fix and gate.** Verify the reviewed multi-flow patch in both CU-UP and RRC, then exercise fresh setup, change, release and reconnect in that order. [§9.7](09-ims-vonr-vinr-and-sms.md#97-patch-two-add-release-and-report-media-qos-flows-correctly)

<a id="b-6-04"></a>

**`Assertion (res.result.encoded > 0)` / `failed to encode NGAP msg` / `PDU Session Modify successful then exit`** — **sim, cabled, OTA**

**Likely cause.** A duplicate AMF UE identifier allocation left an empty information element in the response. Fault D5. **Fix and gate.** Use the verified single-allocation fix in `ngap_gNB_pdusession_modify_resp()` and check the running artefact through the next modify response. [§9.7](09-ims-vonr-vinr-and-sms.md#97-patch-two-add-release-and-report-media-qos-flows-correctly)

<a id="b-6-05"></a>

**`Cell advertised as barred` / `no NGSetupResponse`** — **sim, cabled, OTA**

**Likely cause.** Fault O8 followed failed N2 transport. Other possible causes include AMF readiness or PLMN/TAC mismatch. **Fix and gate.** Prove SCTP and NG Setup. Use the selected band's own system information and inspect the actual cell before changing subscriber data. [§3.5](03-5g-core.md#35-pass-the-core-and-transport-gates), [§6.12](06-physical-gnb-on-any-sdr.md#612-require-core-setup-scheduler-progress-and-an-observed-ssb)

<a id="b-6-06"></a>

**`Command line parameters for OAI UE:`** — **sim, cabled, OTA**

**Likely cause.** This is the authoritative UE waveform tuple for the running gNB. An old log or a copied reference can refer to a different cell. **Fix and gate.** Match flags from this run before interpreting failed acquisition. In FDD verify the signed UL offset, and in TDD use the common carrier and selected timing. [§6.12](06-physical-gnb-on-any-sdr.md#612-require-core-setup-scheduler-progress-and-an-observed-ssb), [§6.13.1](06-physical-gnb-on-any-sdr.md#6131-run-your-rendered-configuration-as-an-rfsim-twin), [§7.3](07-software-ue-self-test.md#73-derive-ue-flags-for-the-selected-band-then-work-the-examples), [§10.2](10-oran-near-rt-ric-and-e2.md#102-estimate-the-resource-and-measurement-budget-for-your-band)

<a id="b-6-07"></a>

**`Could not encode CellGroup` / `re-establishment disabled, falling back to RRC setup`** — **sim, cabled, OTA**

**Likely cause.** The recorded recovery branch tried to encode a broken bearer state. Fault R15. The fallback warning indicates the patched path takes fresh setup. **Fix and gate.** Check `rrc_handle_RRCReestablishmentRequest()` and the selected binary. Expect a fresh connection and repeat gates after interrupted service. [§8.8](08-sims-and-commercial-handsets.md#88-review-the-gnb-re-establishment-fallback-and-rebuild-only-if-needed)

<a id="b-6-08"></a>

**`F1 setup fails with two PLMN entries` / `gNB waits for F1`** — **sim, cabled, OTA**

**Likely cause.** Fault R14 used two PLMN entries on this path. Copying a DU-only reference wholesale also leaves it waiting for its central unit. **Fix and gate.** Use one PLMN per cell in this deployment. For standalone simulation use the monolithic base and preserve local RRC/MAC handling. [§4.9.2](04-ran-software-and-rfsim.md#492-validate-a-complete-n78-tdd-variant-in-rfsim), [§6.7.5](06-physical-gnb-on-any-sdr.md#675-read-the-ru-simulator-security-and-log-blocks)

<a id="b-6-09"></a>

**`FDD band with a leftover TDD block` / `TDD pattern ... slots do not add up`** — **sim, cabled, OTA**

**Likely cause.** OAI derives duplex from the band. An FDD band drops the leftover block. A TDD pattern must fit the chosen period and spacing. **Fix and gate.** Choose the intended band first. For TDD recompute the DL/UL/guard symbols and use the unpaired PRACH table. For FDD use the paired table and remove the leftover block. [§6.14.1](06-physical-gnb-on-any-sdr.md#6141-how-oai-decides-fdd-or-tdd-and-what-changes-in-the-file), [§6.14.2](06-physical-gnb-on-any-sdr.md#6142-generate-and-check-a-tdd-configuration)

<a id="b-6-10"></a>

**`gNB exits on an unrecognised option` / `both peers wait on 4043` / `Trying to connect to 127.0.0.1:4043`** — **sim**

**Likely cause.** The option syntax is old or both RF simulator peers started as clients. Faults X4/X5. **Fix and gate.** Use the list form and force the gNB server with `--rfsimulator.[0].serveraddr server`. Keep the UE as a client and check the listener before access. [§4.8.1](04-ran-software-and-rfsim.md#481-what-each-line-proves), [§6.13.1](06-physical-gnb-on-any-sdr.md#6131-run-your-rendered-configuration-as-an-rfsim-twin), [§7.10](07-software-ue-self-test.md#710-first-pass-simulated-samples-noise-and-several-ues)

<a id="b-6-11"></a>

**`gNB ID reused` / `one site disappears when another joins`** — **sim, cabled, OTA**

**Likely cause.** Two gNBs used the same core-facing identity. **Fix and gate.** Stop the test copy and correct local/test and registered site identities before reconnecting. [§4.7](04-ran-software-and-rfsim.md#47-agree-a-quiet-live-core-test-window), [§7.1](07-software-ue-self-test.md#71-understand-why-the-software-ue-comes-before-phones), [§11.1](11-multi-site-and-high-availability.md#111-plan-the-sites-identity-and-band)

<a id="b-6-12"></a>

**`gNB process alive, no Frame.Slot` / `SSB stops` / `repeated gnb_N.log files`** — **sim, cabled, OTA**

**Likely cause.** R16 had an unresolved scheduler stall. A watchdog can also restart a process when the expected log marker is missing. **Fix and gate.** Keep the failed log, check the executable and actual scheduler/SSB progress. On 7.2x also inspect timing and RX windows. Repeat the same gate after recovery. [§6.11.3](06-physical-gnb-on-any-sdr.md#6113-stop-the-watchdog-before-its-modem), [§6.12](06-physical-gnb-on-any-sdr.md#612-require-core-setup-scheduler-progress-and-an-observed-ssb), [§6.17](06-physical-gnb-on-any-sdr.md#617-keep-the-ranradio-fault-history-beside-the-bench), [§12.9](12-operations-monitoring-and-troubleshooting.md#129-repair-msg3-parsing-and-monitor-a-stalled-scheduler)

<a id="b-6-13"></a>

**`hung (no scheduler output for 15 s)` / `log flood`** — **sim, cabled, OTA**

**Likely cause.** The launcher found no scheduler marker or the log grew past its watchdog threshold. A repeating parser line is one possible explanation. **Fix and gate.** Check the actual reason and log progression against the air or simulator observation. Inspect the repeating line before relying on a restart. [§6.11.3](06-physical-gnb-on-any-sdr.md#6113-stop-the-watchdog-before-its-modem), [§12.9](12-operations-monitoring-and-troubleshooting.md#129-repair-msg3-parsing-and-monitor-a-stalled-scheduler)

<a id="b-6-14"></a>

**`Invalid HARQ PID -1` / `PHR without an UL HARQ process (Msg3), ignored`** — **sim, cabled, OTA**

**Likely cause.** The first signature can repeat when the unpatched parser reprocesses the same control element. The second is the patched handling of a report without a grant context. **Fix and gate.** Check the running build and verify that the parser advances and frame logs continue after re-access. [§12.9](12-operations-monitoring-and-troubleshooting.md#129-repair-msg3-parsing-and-monitor-a-stalled-scheduler)

<a id="b-6-15"></a>

**`Invalid or out-of-grid PRACH, CORESET or SSB assertion` / `PDSCH is overlapping CORESET`** — **sim, cabled, OTA**

**Likely cause.** Grid, offset or access settings disagree. Fault R13 used index 0 in the historical cell. **Fix and gate.** Plan the complete band tuple with §5.8.5. In FDD choose paired PRACH and a fitted control region. In TDD use an available UL opportunity and the unpaired table. The recorded n1 tuple used index 7. [§5.8.4](05-spectrum-survey-and-radio-planning.md#584-work-a-tdd-example-n78-at-30-khz), [§6.7.5](06-physical-gnb-on-any-sdr.md#675-read-the-ru-simulator-security-and-log-blocks), [§6.13.1](06-physical-gnb-on-any-sdr.md#6131-run-your-rendered-configuration-as-an-rfsim-twin), [§6.14.2](06-physical-gnb-on-any-sdr.md#6142-generate-and-check-a-tdd-configuration)

<a id="b-6-16"></a>

**`late or slot warnings` / `UE loses sync`** — **sim, cabled, OTA**

**Likely cause.** The host may be struggling to meet the active slot cadence. The n257 example at numerology 3 uses 125 µs slots. **Fix and gate.** Reduce competing load and check actual modem progress. Simulation can run below real time. For physical 7.2x, check S-plane lock and receive windows as well. [§6.10](06-physical-gnb-on-any-sdr.md#610-give-the-waveform-predictable-cpu-time), [§6.15.3](06-physical-gnb-on-any-sdr.md#6153-run-an-fr2-cell-in-the-simulator), [§7.10](07-software-ue-self-test.md#710-first-pass-simulated-samples-noise-and-several-ues)

<a id="b-6-17"></a>

**`Log repeating a PHR/HARQ line` / `Msg3 parser stalls`** — **sim, cabled, OTA**

**Likely cause.** The Msg3 PHR path could continue without advancing the input when the required HARQ context was unavailable. **Fix and gate.** Check the source and running binary for `gnb-msg3-phr-loop.patch`. Retain a bounded log and prove continued scheduler progress. [§12.9](12-operations-monitoring-and-troubleshooting.md#129-repair-msg3-parsing-and-monitor-a-stalled-scheduler)

<a id="b-6-18"></a>

**`lost the AMF 90 s ago and OAI did not reconnect` / `no NG Setup with the AMF 2 min after the start`** — **sim, cabled, OTA**

**Likely cause.** The kit watchdog has a timer for a lost or never-established association. The precise message distinguishes the history. **Fix and gate.** Compare the relevant SCTP and NGAP sequence against endpoint and routing changes. Require a fresh NGSetupResponse. [§3.5](03-5g-core.md#35-pass-the-core-and-transport-gates), [§6.11.3](06-physical-gnb-on-any-sdr.md#6113-stop-the-watchdog-before-its-modem), [§12.8](12-operations-monitoring-and-troubleshooting.md#128-run-the-daily-preflight-stop-and-ordered-recovery)

<a id="b-6-19"></a>

**`nrarfcn ... is not on the channel raster for step size 20`** — **sim, cabled, OTA**

**Likely cause.** OAI may print this when converting an SSB or Point A. Their grids differ from the carrier-centre channel raster. **Fix and gate.** Check which field produced the line. Correct an invalid centre with the band planner and verify synchronisation and Point A separately. [§5.8.5](05-spectrum-survey-and-radio-planning.md#585-plan-a-cell-in-any-band-with-ch05-bandspy), [§6.13.1](06-physical-gnb-on-any-sdr.md#6131-run-your-rendered-configuration-as-an-rfsim-twin)

<a id="b-6-20"></a>

**`point A ... not representable` / `no SSB raster point fits inside this grid`** — **sim, cabled, OTA**

**Likely cause.** The calculated grid edge cannot be encoded, or none of the band/spacing's SSB positions fits the grid with valid offsets. **Fix and gate.** Move by an allowed channel step or revise grid width. Recheck nominal edges and the independently selected SSB raster before launching. [§5.8.5](05-spectrum-survey-and-radio-planning.md#585-plan-a-cell-in-any-band-with-ch05-bandspy), [§5.8.6](05-spectrum-survey-and-radio-planning.md#586-a-raster-compliant-replacement-for-our-own-n1-tuple)

<a id="b-6-21"></a>

**`QoS flow not found` / `new downlink flow stays buffered`** — **sim, cabled, OTA**

**Likely cause.** The older modify path only updated known flows. The response omitted the new QFI and the core left its FAR buffering. Fault D2. **Fix and gate.** Verify the add/map and response-list changes. Follow the listed QFI to the UPF forwarding action. [§9.7](09-ims-vonr-vinr-and-sms.md#97-patch-two-add-release-and-report-media-qos-flows-correctly)

<a id="b-6-22"></a>

**`Release response unencodable` / `Unhandled optional IE`** — **sim, cabled, OTA**

**Likely cause.** The old modify decoder dropped the release list and expected a NAS PDU. Its response could also include an empty list that requires at least one entry. Faults D4 and D6. **Fix and gate.** Check release handling, transfer decoding independent of NAS, and omission of the add/modify list for pure release. [§9.7](09-ims-vonr-vinr-and-sms.md#97-patch-two-add-release-and-report-media-qos-flows-correctly)

<a id="b-6-23"></a>

**`RU 0 RF started` / `BLADERF: Initializing device done`** — **cabled, OTA**

**Likely cause.** These are startup milestones. Without them, device selection, opening or initialisation may have failed. Neither line establishes a decodable SSB. **Fix and gate.** Compare the backend log and physical device gate, then require progressing frames and independent RF observation. [§6.4](06-physical-gnb-on-any-sdr.md#64-identify-the-board-then-provision-matching-images), [§6.11.3](06-physical-gnb-on-any-sdr.md#6113-stop-the-watchdog-before-its-modem), [§6.12](06-physical-gnb-on-any-sdr.md#612-require-core-setup-scheduler-progress-and-an-observed-ssb)

<a id="b-6-24"></a>

**`SDAP layer is enabled`** — **sim, cabled, OTA**

**Likely cause.** This startup milestone signals the configured SDAP function. It does not establish the correct header handling or QFI-to-bearer mapping of a later session. **Fix and gate.** Compare bearer configuration and actual packets for the intended service, particularly if setup works and media fails. [§6.7.5](06-physical-gnb-on-any-sdr.md#675-read-the-ru-simulator-security-and-log-blocks), [§6.12](06-physical-gnb-on-any-sdr.md#612-require-core-setup-scheduler-progress-and-an-observed-ssb), [§9.7](09-ims-vonr-vinr-and-sms.md#97-patch-two-add-release-and-report-media-qos-flows-correctly)

<a id="b-6-25"></a>

**`STOP: a supplementary-uplink band carries no SSB`** — **sim, cabled, OTA**

**Likely cause.** An SUL-only entry carries no downlink synchronisation reference. **Fix and gate.** Plan the compatible downlink anchor and verify each leg's radio reach. [§5.3.5](05-spectrum-survey-and-radio-planning.md#535-every-nr-band-fr1-fr2-sdl-sul-shared-and-satellite), [§5.8.5](05-spectrum-survey-and-radio-planning.md#585-plan-a-cell-in-any-band-with-ch05-bandspy)

<a id="b-6-26"></a>

**`STOP: ... nr_common.c not found` / `STOP: n… has no … kHz SSB entry`** — **sim, cabled, OTA**

**Likely cause.** The tree path is wrong or the selected band and SSB spacing have no matching entry. **Fix and gate.** Check the documented OAI source path and use a spacing the synchronisation table accepts. [§5.3.5](05-spectrum-survey-and-radio-planning.md#535-every-nr-band-fr1-fr2-sdl-sul-shared-and-satellite), [§5.8.5](05-spectrum-survey-and-radio-planning.md#585-plan-a-cell-in-any-band-with-ch05-bandspy)

<a id="b-6-27"></a>

**`TASK_NGAP … segfault at 8`** — **sim, cabled, OTA**

**Likely cause.** On user-plane reactivation a setup transfer could omit its NAS PDU. The original code dereferenced the absent field. Fault D1. **Fix and gate.** Check the guard in `ngap_gNB_handle_pdusession_setup_request()` and the deployed binary. Retest setup through the later response. [§9.6](09-ims-vonr-vinr-and-sms.md#96-patch-one-permit-pdu-session-setup-without-nas-pdu)

<a id="b-6-28"></a>

**`Timestamp error: Requested timestamp … is in the past`** — **cabled, OTA**

**Likely cause.** The quoted hardware error was linked to a host throttled to about 400 MHz in fault R10. **Fix and gate.** Check the supply, clock, affinity and competing tasks, then verify scheduling and sample continuity. [§2.10](02-lab-foundation.md#210-prepare-the-ran-host-without-starting-a-transmitter), [§6.10](06-physical-gnb-on-any-sdr.md#610-give-the-waveform-predictable-cpu-time), [§6.15.3](06-physical-gnb-on-any-sdr.md#6153-run-an-fr2-cell-in-the-simulator)

<a id="b-6-29"></a>

**`Wrong band after render` / `wrong MNC length` / `missing Lime register file`** — **sim, cabled, OTA**

**Likely cause.** Profile order, string-to-number handling or the device-specific input is wrong. **Fix and gate.** Stop at preflight and compare the operative rendered fields and actual selected device path. Preserve two- or three-digit MNC intent. [§6.8.1](06-physical-gnb-on-any-sdr.md#681-move-the-carrier-without-breaking-the-grid), [§7.10](07-software-ue-self-test.md#710-first-pass-simulated-samples-noise-and-several-ues)

## B.7 UE

<a id="b-7-01"></a>

**`1.5 MHz RF filter` / `Clamping bandwidth to 1500000 Hz` / `Set RX0 bandwidth 0` / `Set TX0 bandwidth 0`** — **cabled, OTA**

**Likely cause.** The UE left the requested RF bandwidth unset and bladeRF clamped it. Fault R6. **Fix and gate.** Verify that `nrue_init_openair0()` fills RX and TX widths and that the deployed binary reports the intended passband. [§5.5.5](05-spectrum-survey-and-radio-planning.md#555-bladerf-cli-capture-with-the-kits-known-command-sequence), [§7.5](07-software-ue-self-test.md#75-patch-one-initialise-the-ue-rf-bandwidth)

<a id="b-7-02"></a>

**`4-Step RA procedure succeeded` / `CBRA: Contention Resolution is successful.`** — **sim, cabled, OTA**

**Likely cause.** This milestone means access contention was resolved. If missing after a preamble, inspect the response and Msg3 rather than assuming the subscriber was rejected. **Fix and gate.** Correlate access messages before reading RRCSetup and NAS. In TDD confirm later scheduled UL slots in addition to PRACH. [§6.14.3](06-physical-gnb-on-any-sdr.md#6143-validate-the-tdd-cell-in-the-simulator-first), [§7.9](07-software-ue-self-test.md#79-use-this-one-start-observe-packet-test-and-stop-procedure)

<a id="b-7-03"></a>

**`Bad constructed NAS message`** — **sim**

**Likely cause.** UERANSIM 3.2.6 hit a multi-UE NAS race in fault U5. **Fix and gate.** Use one UE per process and repeat the core-only run with separate identities. [§3.7.4](03-5g-core.md#374-deploy-register-and-establish-one-simulated-packet-session), [§4.10](04-ran-software-and-rfsim.md#410-understand-the-ueransim-alternative)

<a id="b-7-04"></a>

**`Cell Detected absent` / `Failed to detect SSS after PSS`** — **sim, cabled, OTA**

**Likely cause.** The UE may have the wrong frequency/grid/start, or the physical path may have inadequate signal quality. The recorded low SSS metric was an OTA observation. **Fix and gate.** Use the gNB's `Command line parameters for OAI UE:` from the current run. On a physical path inspect bandwidth, levels and interference. In TDD verify the selected shared carrier and SSB settings. [§6.13.1](06-physical-gnb-on-any-sdr.md#6131-run-your-rendered-configuration-as-an-rfsim-twin), [§7.3.3](07-software-ue-self-test.md#733-radio-reach-is-an-intersection-not-a-band-flag), [§7.12](07-software-ue-self-test.md#712-third-pass-the-ota-bladerf-example)

<a id="b-7-05"></a>

**`Cell Detected but no SIB1 decoded` / `MIB but no SIB1` / `SIB1 repeatedly NACKs`** — **sim, cabled, OTA**

**Likely cause.** A wrong control grid, SSB start or CORESET can cause this in every mode. In the recorded n1 OTA case an external carrier buried scheduled SIB1 resources. **Fix and gate.** Compare the emitted flags and plan control/data resources. Use the relevant FDD or TDD plan and measure the full receive allocation in OTA. [§5.9](05-spectrum-survey-and-radio-planning.md#59-case-study-a-synchronised-phone-with-unreadable-sib1), [§6.12](06-physical-gnb-on-any-sdr.md#612-require-core-setup-scheduler-progress-and-an-observed-ssb), [§6.13.1](06-physical-gnb-on-any-sdr.md#6131-run-your-rendered-configuration-as-an-rfsim-twin), [§7.9](07-software-ue-self-test.md#79-use-this-one-start-observe-packet-test-and-stop-procedure)

<a id="b-7-06"></a>

**`Cell selection failure, no suitable or acceptable cell found`** — **sim**

**Likely cause.** The UERANSIM chart set GNB_HOSTNAME while the consumer read GNB_IP. Fault U2. **Fix and gate.** Confirm GNB_IP at the UE and that it reaches the gNB Service. Carry the reviewed setting through reinstalls. [§3.7.4](03-5g-core.md#374-deploy-register-and-establish-one-simulated-packet-session)

<a id="b-7-07"></a>

**`Channel model ... not found` / `no telnet listener` / `no fresh stats`** — **sim**

**Likely cause.** The role-specific channel descriptor, loaded library, listener or statistics writer may be absent. **Fix and gate.** Compare `chanmod` configuration and descriptors for each role, check separate loopback Telnet endpoints, then read back the setting and inspect a fresh statistics sample. [§4.9.1](04-ran-software-and-rfsim.md#491-add-a-receive-side-channel-model-and-sweep-noise), [§7.10](07-software-ue-self-test.md#710-first-pass-simulated-samples-noise-and-several-ues)

<a id="b-7-08"></a>

**`Gateway replies but onward target fails` / `ping only works without -I`** — **sim, cabled, OTA**

**Likely cause.** The unbound probe may have used the host/pod network. Beyond-UPF failure suggests N6 routing, source translation, return path or responder policy. **Fix and gate.** Bind the probe to the actual UE tunnel and require the intended destination and response. Follow the path beyond the gateway only after the bound gateway probe works. [§3.7.5](03-5g-core.md#375-send-packets-through-the-upf-measure-and-remove-the-test), [§4.9](04-ran-software-and-rfsim.md#49-prove-subscriber-packets-then-stop-only-this-test), [§7.9](07-software-ue-self-test.md#79-use-this-one-start-observe-packet-test-and-stop-procedure)

<a id="b-7-09"></a>

**`GSCN: 0 in Cell Detected`** — **sim**

**Likely cause.** A forced SSB position can be used without a raster scan. The sample test printed this while reaching RRCSetup. **Fix and gate.** Read the supplied SSB start and gNB tuple, then check SIB1 and the access milestone before diagnosing frequency placement. [§6.14.3](06-physical-gnb-on-any-sdr.md#6143-validate-the-tdd-cell-in-the-simulator-first), [§7.3](07-software-ue-self-test.md#73-derive-ue-flags-for-the-selected-band-then-work-the-examples)

<a id="b-7-10"></a>

**`Iperf fails with ping working`** — **sim, cabled, OTA**

**Likely cause.** The data test program, listener, port, packet size, source binding or offered-load path differs from ping. **Fix and gate.** Check the expected executable and destination listener, source binding and MTU before comparing delivered rates. [§3.7.5](03-5g-core.md#375-send-packets-through-the-upf-measure-and-remove-the-test), [§7.9](07-software-ue-self-test.md#79-use-this-one-start-observe-packet-test-and-stop-procedure)

<a id="b-7-11"></a>

**`Msg1 generated but no PRACH detected` / `silent PRACH`** — **sim, cabled, OTA**

**Likely cause.** R6 used a power value where the UE needed linear amplitude. Physical routes can also lose the UL. TDD must use an actual uplink occasion. **Fix and gate.** Check `generate_nr_prach()`, the binary and access timing. For FDD check the paired reverse frequency/path, and for TDD check the UL slot and switching before adjusting levels. [§6.13.2](06-physical-gnb-on-any-sdr.md#6132-build-a-cabled-conducted-bench), [§7.7](07-software-ue-self-test.md#77-patch-three-scale-prach-with-linear-amplitude), [§7.11](07-software-ue-self-test.md#711-second-pass-conducted-fdd-paths-and-gain-calibration)

<a id="b-7-12"></a>

**`Msg3 then UE aborts` / `random access fails after Msg3`** — **sim, cabled, OTA**

**Likely cause.** Fault X6 used an insufficient processing interval. A gNB parser stall can also interrupt this stage. **Fix and gate.** Verify the reference `min_rxtxtime = 6` where required and inspect the corresponding gNB log for the later Msg3/PHR path. [§4.8.1](04-ran-software-and-rfsim.md#481-what-each-line-proves), [§7.7](07-software-ue-self-test.md#77-patch-three-scale-prach-with-linear-amplitude), [§7.10](07-software-ue-self-test.md#710-first-pass-simulated-samples-noise-and-several-ues), [§12.9](12-operations-monitoring-and-troubleshooting.md#129-repair-msg3-parsing-and-monitor-a-stalled-scheduler)

<a id="b-7-13"></a>

**`No PDU sessions to request configured` / `registration but no session`** — **sim, cabled, OTA**

**Likely cause.** The binary loaded no matching `uicc0.pdu_sessions` entry. A session request that is present but rejected is a different boundary. **Fix and gate.** Confirm the `-O` file and non-empty session list. Match DNN and slice privately and check the subsequent request. [§4.6](04-ran-software-and-rfsim.md#46-prepare-an-rf-simulator-pair-and-a-subscriber-request), [§7.4](07-software-ue-self-test.md#74-write-the-subscriber-and-mandatory-pdu-session-configuration), [§8.6](08-sims-and-commercial-handsets.md#86-match-the-core-then-prove-each-cards-subscriber-with-a-software-sim)

<a id="b-7-14"></a>

**`No TUN` / `TUN in wrong pool`** — **sim, cabled, OTA**

**Likely cause.** PDU acceptance, configured-session matching or interface creation could have failed. The wrong pool suggests a different DNN or SMF selection. **Fix and gate.** Check the accepted session and privilege error, then inspect the resulting address and bound gateway test. [§4.9](04-ran-software-and-rfsim.md#49-prove-subscriber-packets-then-stop-only-this-test), [§7.9](07-software-ue-self-test.md#79-use-this-one-start-observe-packet-test-and-stop-procedure), [§8.12](08-sims-and-commercial-handsets.md#812-read-the-registration-pdu-and-browsing-gates-in-order)

<a id="b-7-15"></a>

**`PDUEstAccept absent` / `PDUEstReq absent` / `empty NAS scanner output`** — **sim, cabled, OTA**

**Likely cause.** The UE may have no configured request, the core may reject it, or the capture parser may miss encrypted, fragmented or differently framed NAS. **Fix and gate.** First corroborate the request and response in UE and core logs. Compare the actual capture link type, direction and security settings before deciding that no signalling occurred. [§7.4](07-software-ue-self-test.md#74-write-the-subscriber-and-mandatory-pdu-session-configuration), [§8.12](08-sims-and-commercial-handsets.md#812-read-the-registration-pdu-and-browsing-gates-in-order), [§12.12](12-operations-monitoring-and-troubleshooting.md#1212-capture-first-then-test-one-boundary)

<a id="b-7-16"></a>

**`Received NR_RRCSetup` / `Received RRCSetupComplete` / `Registration complete`** — **sim, cabled, OTA**

**Likely cause.** These are distinct positive milestones for setup delivery, radio connection completion and core access. The last one does not establish a PDU session. **Fix and gate.** Locate the first missing milestone in both logs, then confirm the explicit session and source-bound packets. [§4.8.1](04-ran-software-and-rfsim.md#481-what-each-line-proves), [§6.14.3](06-physical-gnb-on-any-sdr.md#6143-validate-the-tdd-cell-in-the-simulator-first), [§8.12](08-sims-and-commercial-handsets.md#812-read-the-registration-pdu-and-browsing-gates-in-order)

<a id="b-7-17"></a>

**`RRCSetup without registration` / `Registration Reject`** — **sim, cabled, OTA**

**Likely cause.** Radio access worked, but the NAS and core identities, authentication or provisioning may disagree. **Fix and gate.** Follow the first missing NAS milestone. Compare the private subscription with the actual chosen PLMN, TAC and session configuration. [§4.8.1](04-ran-software-and-rfsim.md#481-what-each-line-proves), [§7.9](07-software-ue-self-test.md#79-use-this-one-start-observe-packet-test-and-stop-procedure), [§8.12](08-sims-and-commercial-handsets.md#812-read-the-registration-pdu-and-browsing-gates-in-order)

<a id="b-7-18"></a>

**`Second UE fails` / `simultaneous RA fails` / `RA fails after saturation`** — **sim**

**Likely cause.** Faults X12–X14 cover a slice-list error, identical preambles in an ideal channel and a broken simulator timeline after saturation. **Fix and gate.** Use distinct matched subscribers and namespaces. Stagger starts. Keep the failed evidence and restart only the agreed simulator pair when its timeline needs resetting. [§7.10](07-software-ue-self-test.md#710-first-pass-simulated-samples-noise-and-several-ues)

<a id="b-7-19"></a>

**`SIB1 decoded`** — **sim, cabled, OTA**

**Likely cause.** This positive gate shows acquisition of access information. If no later access follows, inspect the uplink access timing and path. **Fix and gate.** Check for Msg1 and its response. For TDD require an uplink PRACH occasion in the pattern, and for paired FDD check the separate uplink frequency. [§6.13.1](06-physical-gnb-on-any-sdr.md#6131-run-your-rendered-configuration-as-an-rfsim-twin), [§6.14.3](06-physical-gnb-on-any-sdr.md#6143-validate-the-tdd-cell-in-the-simulator-first), [§7.9](07-software-ue-self-test.md#79-use-this-one-start-observe-packet-test-and-stop-procedure)

<a id="b-7-20"></a>

**`SSB extends beyond buffer boundary`** — **sim, cabled, OTA**

**Likely cause.** The old search gave a one-frame buffer length even when more frames were available. Fault R6. **Fix and gate.** Verify the remaining-frame length in `nr_scan_ssb()`, the configured SSB placement and the deployed executable. [§7.6](07-software-ue-self-test.md#76-patch-two-allow-an-ssb-to-cross-a-buffered-frame-edge)

<a id="b-7-21"></a>

**`UE retune stalls stream`** — **cabled, OTA**

**Likely cause.** Hardware frequency-offset correction stalled streaming in fault R7. **Fix and gate.** Verify the actual UE flags and use the documented digital correction path, `--cont-fo-comp 1`. [§7.3](07-software-ue-self-test.md#73-derive-ue-flags-for-the-selected-band-then-work-the-examples), [§7.12](07-software-ue-self-test.md#712-third-pass-the-ota-bladerf-example), [§6.17](06-physical-gnb-on-any-sdr.md#617-keep-the-ranradio-fault-history-beside-the-bench)

<a id="b-7-22"></a>

**`UE statistics file cannot be written` / `nrL1_UE_stats-0.log`** — **sim, cabled, OTA**

**Likely cause.** The running UE lacks write access to the working directory it uses for its stats file. **Fix and gate.** Start from the documented writable evidence directory and recheck the exact deployed process. [§4.9.3](04-ran-software-and-rfsim.md#493-run-an-fr2-n257-reference-against-the-core-without-mmwave-hardware), [§7.9](07-software-ue-self-test.md#79-use-this-one-start-observe-packet-test-and-stop-procedure)

<a id="b-7-23"></a>

**`waiting for a SIM` / `UE binary was never built`** — **sim**

**Likely cause.** The planned software UE target was missing. Fault M1 was a test dependency failure. **Fix and gate.** Build and check both modems. Use the software subscriber profile for rfsim. [§4.3](04-ran-software-and-rfsim.md#43-build-both-modems-and-check-their-libraries), [§7.8](07-software-ue-self-test.md#78-apply-only-missing-patches-and-rebuild-the-ue)

<a id="b-7-24"></a>

**`yaml-cpp build errors`** — **sim**

**Likely cause.** The recorded UERANSIM build with GCC 15 lost transitive includes. Fault U6. **Fix and gate.** Use the documented Ubuntu 22.04 build environment for that source and check both generated programs. [§3.7.3](03-5g-core.md#373-prepare-a-simulated-core-acceptance-path-with-ueransim), [§4.10](04-ran-software-and-rfsim.md#410-understand-the-ueransim-alternative)

## B.8 SIM and phone

<a id="b-8-01"></a>

**`6a82` / `DF.5GS cannot be created`** — **sim, cabled, OTA**

**Likely cause.** File absent or blocked by card application security. Fault H5. Studio's synthetic card and real cards can expose different capabilities. **Fix and gate.** Review the inventory and card profile. The null-scheme test has no DF.5GS creation prerequisite. [§8.1](08-sims-and-commercial-handsets.md#81-understand-the-card-applications-and-files-before-changing-anything), [§8.3](08-sims-and-commercial-handsets.md#83-prepare-pysim-and-make-a-read-only-card-inventory), [§8.5](08-sims-and-commercial-handsets.md#85-programme-the-test-plmn-with-the-kit-script-then-read-back)

<a id="b-8-02"></a>

**`ADM1 rejected` / `wrong ADM` / `retry count unknown`** — **cabled, OTA**

**Likely cause.** Fault H4 involved an ASCII ADM transform. Wrong encoding, credential, reference or exhausted retries also matters. **Fix and gate.** Stop card operations. Verify the vendor's format and remaining attempts privately with the custodian before using the reviewed authentication path. [§8.3](08-sims-and-commercial-handsets.md#83-prepare-pysim-and-make-a-read-only-card-inventory), [§8.4](08-sims-and-commercial-handsets.md#84-rehearse-every-sim-studio-screen-without-a-card), [§8.5](08-sims-and-commercial-handsets.md#85-programme-the-test-plmn-with-the-kit-script-then-read-back)

<a id="b-8-03"></a>

**`APN disappears` / `No data after attach`** — **cabled, OTA**

**Likely cause.** The handset stores the APN per SIM/PLMN. Fault H3 followed a PLMN change. **Fix and gate.** Select the correct SIM and add the documented data APN for the current PLMN. Check session acceptance and browsing independently. [§8.9](08-sims-and-commercial-handsets.md#89-prepare-the-phones-settings-without-treating-a-menu-as-proof), [§8.12](08-sims-and-commercial-handsets.md#812-read-the-registration-pdu-and-browsing-gates-in-order)

<a id="b-8-04"></a>

**`Authentication mismatch` / `sync failure` / `rejected credential`** — **sim, cabled, OTA**

**Likely cause.** A key, derived operator parameter or authentication mode may disagree. A genuine sync failure also needs a verified AUTS. **Fix and gate.** Compare private inputs at both ends. Validate AUTS before changing sequence state and reread the earliest failed gate. [§8.2](08-sims-and-commercial-handsets.md#82-understand-authentication-and-why-a-verified-sync-failure-matters), [§8.6](08-sims-and-commercial-handsets.md#86-match-the-core-then-prove-each-cards-subscriber-with-a-software-sim), [§8.13](08-sims-and-commercial-handsets.md#813-diagnose-the-first-failed-boundary-and-preserve-the-evidence)

<a id="b-8-05"></a>

**`Card reader busy` / `no reader` / `smartcard import missing`** — **cabled, OTA**

**Likely cause.** Another application owns the reader, PC/SC is unavailable, access is missing, or the Python binding is in another environment. **Fix and gate.** Close the other reader tool, check local PC/SC access, and use the documented Python environment and read-only inventory. [§8.3](08-sims-and-commercial-handsets.md#83-prepare-pysim-and-make-a-read-only-card-inventory)

<a id="b-8-06"></a>

**`Correct IMSI but wrong home PLMN`** — **cabled, OTA**

**Likely cause.** The MNC length or selector files may still be set for the previous profile. **Fix and gate.** Read back EF.AD and the PLMN selectors. Update only the reviewed supported fields. [§8.1](08-sims-and-commercial-handsets.md#81-understand-the-card-applications-and-files-before-changing-anything), [§8.5](08-sims-and-commercial-handsets.md#85-programme-the-test-plmn-with-the-kit-script-then-read-back)

<a id="b-8-07"></a>

**`Handset sees nothing on n78` / `sees other 5G but not this cell`** — **cabled, OTA**

**Likely cause.** R4 used antennas outside their range. SA/NSA, regional band support, cell broadcast or a missing UL path can also prevent listing or access. **Fix and gate.** Check the device profile and both physical paths. On TDD confirm matching slot timing and switching. On paired FDD verify both band edges. [§5.1](05-spectrum-survey-and-radio-planning.md#51-choose-the-intersection-of-what-is-possible-and-permitted), [§6.14](06-physical-gnb-on-any-sdr.md#614-fdd-or-tdd-configure-a-tdd-cell), [§8.7](08-sims-and-commercial-handsets.md#87-match-the-handset-and-radio-to-any-selected-nr-band)

<a id="b-8-08"></a>

**`NR only setting disappears or network mode reverts`** — **cabled, OTA**

**Likely cause.** The recorded phone resets the service-menu setting on reboot. Fault H2. **Fix and gate.** Reapply the documented setting where supported and read it back. Confirm the call setting separately. [§8.9](08-sims-and-commercial-handsets.md#89-prepare-the-phones-settings-without-treating-a-menu-as-proof)

<a id="b-8-09"></a>

**`Partial apply` / `control disabled` / `fake core push offered`** — **sim, cabled, OTA**

**Likely cause.** A card can lack a capability or accept only some of the proposed writes. Studio can be operating on a synthetic card or offline preview. **Fix and gate.** Keep the snapshot, reread confirmed changes and verify the selected target before retrying only the remaining reviewed work. [§8.4](08-sims-and-commercial-handsets.md#84-rehearse-every-sim-studio-screen-without-a-card), [§8.5](08-sims-and-commercial-handsets.md#85-programme-the-test-plmn-with-the-kit-script-then-read-back)

<a id="b-8-10"></a>

**`Phone re-registers every ~2 min` / `then loses service`** — **cabled, OTA**

**Likely cause.** The AMF gave the UE a temporary identity built from the first, mismatched GUAMI PLMN in fault O11. **Fix and gate.** Order the actual cell PLMN first and apply the approved core recovery. Verify stability after registration. [§3.8](03-5g-core.md#38-change-names-and-recover-peers-in-the-right-order), [§8.11](08-sims-and-commercial-handsets.md#811-run-the-authorised-over-the-air-phone-test)

<a id="b-8-11"></a>

**`Phone silent after cell outage` / `no access after restart`** — **cabled, OTA**

**Likely cause.** Handset scanning backoff delayed access in fault H6. **Fix and gate.** Confirm the cell is stable, then use the documented airplane-mode toggle and look for fresh access. [§8.11](08-sims-and-commercial-handsets.md#811-run-the-authorised-over-the-air-phone-test), [§8.13](08-sims-and-commercial-handsets.md#813-diagnose-the-first-failed-boundary-and-preserve-the-evidence)

<a id="b-8-12"></a>

**`Phone works only with shield-box lid open`** — **cabled**

**Likely cause.** The enclosure coupling or isolation may differ from the expected two-direction budget, or an outside cell may influence the result. **Fix and gate.** Stop the RF test and verify containment, coupling and both paths with the enclosure configured for the test. [§1.8.7](01-architecture-and-planning.md#187-test-modes), [§8.10](08-sims-and-commercial-handsets.md#810-conducted-phone-test-calculate-both-directions-before-coupling)

<a id="b-8-13"></a>

**`Xiaomi never sends PRACH` / `phone never sends PRACH`** — **cabled, OTA**

**Likely cause.** Fault H1 was a carrier-policy gate on the previous PLMN. Unreadable SIB1, unsupported SA/band or an inadequate UL can look similar. **Fix and gate.** Check MIB and SIB1 first, then the approved test PLMN profile and phone support. Check the physical uplink before changing authentication values. [§5.9](05-spectrum-survey-and-radio-planning.md#59-case-study-a-synchronised-phone-with-unreadable-sib1), [§8.7](08-sims-and-commercial-handsets.md#87-match-the-handset-and-radio-to-any-selected-nr-band), [§8.9](08-sims-and-commercial-handsets.md#89-prepare-the-phones-settings-without-treating-a-menu-as-proof)

## B.9 IMS

<a id="b-9-01"></a>

**`403 during call setup` / `N5 succeeds but downlink media absent`** — **sim, cabled, OTA**

**Likely cause.** A 403 can mean missing PCC rules. After N5 succeeds the new QFI can still be absent from the gNB response, leaving downlink buffered. **Fix and gate.** Trace policy, response QFIs and the UPF forwarding action. Update the specific failed layer. [§9.5](09-ims-vonr-vinr-and-sms.md#95-provision-the-ims-identities-and-prove-discovery), [§9.7](09-ims-vonr-vinr-and-sms.md#97-patch-two-add-release-and-report-media-qos-flows-correctly), [§9.9](09-ims-vonr-vinr-and-sms.md#99-first-mode-investigate-ims-over-two-simulated-ues), [§9.10](09-ims-vonr-vinr-and-sms.md#910-second-and-third-modes-register-phones-then-call)

<a id="b-9-02"></a>

**`415 on SMS` / `MT 404/480` / `sent forever`** — **sim, cabled, OTA**

**Likely cause.** Content type or payload may be wrong, the destination may lack a contact, or RP-ACK matching may be incomplete. **Fix and gate.** Check the failing SIP/SMS boundary. Keep queued content, refresh the contact and check the corresponding relay acknowledgement. [§9.12](09-ims-vonr-vinr-and-sms.md#912-deploy-the-smsc-and-follow-an-sms-from-sender-to-receiver)

<a id="b-9-03"></a>

**`AKA challenge reached the IMS tunnel` / `registration remains UNPROVED`** — **sim**

**Likely cause.** SIP reachability and challenge delivery were demonstrated. The radio-free full AKA and call path has separate evidence requirements. **Fix and gate.** Verify the challenged request followed the intended IMS tunnel. Treat protected registration and media as subsequent gates. [§9.9](09-ims-vonr-vinr-and-sms.md#99-first-mode-investigate-ims-over-two-simulated-ues)

<a id="b-9-04"></a>

**`All packets labelled DL` / `RTP (well-formed) count missing or zero`** — **sim, cabled, OTA**

**Likely cause.** An outer-address heuristic, time filter or minimum packet count can hide traffic or classify it incorrectly. **Fix and gate.** Check current outer addresses and capture window. Confirm streams with a full decoder before interpreting the heuristic. [§9.11](09-ims-vonr-vinr-and-sms.md#911-capture-the-call-and-use-the-media-tools-honestly), [§12.12](12-operations-monitoring-and-troubleshooting.md#1212-capture-first-then-test-one-boundary)

<a id="b-9-05"></a>

**`Calls connect, no audio` / `RTP/RTCP time-out` / `Invalid packet [IP version:8]`** — **sim, cabled, OTA**

**Likely cause.** In D8 a leftover SDAP octet made the UPF read version 8. The recorded phone cleared the call after 20 seconds of no media. **Fix and gate.** Verify `nr_sdap_get_role()` and the transmit/receive bearer header handling. Confirm valid IP and both media directions. [§9.7](09-ims-vonr-vinr-and-sms.md#97-patch-two-add-release-and-report-media-qos-flows-correctly), [§9.10](09-ims-vonr-vinr-and-sms.md#910-second-and-third-modes-register-phones-then-call), [§9.11](09-ims-vonr-vinr-and-sms.md#911-capture-the-call-and-use-the-media-tools-honestly)

<a id="b-9-06"></a>

**`ConfigMap route/ copied as dangling link`** — **sim, cabled, OTA**

**Likely cause.** A recursive copy retained links into the projected volume. Fault I3. **Fix and gate.** Use the documented dereferencing `cp -rL` into the preparatory volume and inspect the resulting file tree. [§9.3](09-ims-vonr-vinr-and-sms.md#93-read-the-ims-deployment-before-applying-it)

<a id="b-9-07"></a>

**`HTTP 404 from PyHSS` / `NAPTR succeeds but A fails`** — **sim, cabled, OTA**

**Likely cause.** The requested identity is absent, or discovery reached service selection without a live DNS target. **Fix and gate.** Compare the private record for 404. For DNS, trace NAPTR, SRV, alias, address and headless endpoint separately. [§9.5](09-ims-vonr-vinr-and-sms.md#95-provision-the-ims-identities-and-prove-discovery)

<a id="b-9-08"></a>

**`IMS PDU sessions deleted` / `old IMS UPF peer`** — **sim, cabled, OTA**

**Likely cause.** The IMS PFCP path traversed a translating Service in fault I1, or the SMF retained an old association. **Fix and gate.** Restore direct headless discovery. Re-establish PFCP before the ordered SMF, AMF and gNB recovery. [§3.5](03-5g-core.md#35-pass-the-core-and-transport-gates), [§9.4](09-ims-vonr-vinr-and-sms.md#94-deploy-ims-and-establish-two-pfcp-associations)

<a id="b-9-09"></a>

**`INVITE arrives but called identity 404` / `no INVITE reaches P-CSCF`** — **sim, cabled, OTA**

**Likely cause.** The caller may lack provisioning or phone support. At the proxy a missing identity, alias or current contact can return 404. **Fix and gate.** Verify the caller's registration and advertised capability, then trace the intended called alias and serving leg. [§9.5](09-ims-vonr-vinr-and-sms.md#95-provision-the-ims-identities-and-prove-discovery), [§9.10](09-ims-vonr-vinr-and-sms.md#910-second-and-third-modes-register-phones-then-call)

<a id="b-9-10"></a>

**`INVITEs to the S-CSCF lost`** — **sim, cabled, OTA**

**Likely cause.** The dual-homed P-CSCF chose the UE-side source on the core-facing leg. Fault I2. **Fix and gate.** Check the actual socket/source in the trace. Verify the reviewed `route[PIN_SOCKET]` rule for both directions. [§9.3](09-ims-vonr-vinr-and-sms.md#93-read-the-ims-deployment-before-applying-it)

<a id="b-9-11"></a>

**`m=video 0` / `voice works but initial video rejected` / `5GSM causes #84/#44`** — **sim, cabled, OTA**

**Likely cause.** The recorded pair rejected incompatible video SDP and did not support adding/removing video mid-call in the tested path. **Fix and gate.** Compare the full offer after normalisation with the capabilities of the actual phone pair. Test a fresh call started as video. [§9.8](09-ims-vonr-vinr-and-sms.md#98-normalise-the-video-offer-for-the-recorded-phone-pair), [§9.10](09-ims-vonr-vinr-and-sms.md#910-second-and-third-modes-register-phones-then-call)

<a id="b-9-12"></a>

**`No answer to optional SMS service` / `ordinary SMS works`** — **sim, cabled, OTA**

**Likely cause.** The service endpoint, role or queue may be failing after ordinary SMS transport worked. **Fix and gate.** Inspect the optional service's current route and queue. Keep the ordinary SMS proof separate. [§9.12](09-ims-vonr-vinr-and-sms.md#912-deploy-the-smsc-and-follow-an-sms-from-sender-to-receiver), [§9.16](09-ims-vonr-vinr-and-sms.md#916-optional-a-short-assistant-conversation-over-sms)

<a id="b-9-13"></a>

**`No mobile-originated SMS` / `no welcome message` / `broadcast done but waiting`** — **sim, cabled, OTA**

**Likely cause.** IMS contact, SMS capability or routing rules may be absent. For welcome messages also check the SMSC registry’s cell ID lookup, the AMF log parser and the daily deduplication key. **Fix and gate.** Prove ordinary MO and MT, then check queue, configured destination and acknowledgement. SMS broadcasts queue subscriber messages. [§9.12](09-ims-vonr-vinr-and-sms.md#912-deploy-the-smsc-and-follow-an-sms-from-sender-to-receiver), [§9.13](09-ims-vonr-vinr-and-sms.md#913-reach-ops-edit-welcome-messages-groups-and-sms-broadcasts)

<a id="b-9-14"></a>

**`NRF Not allowed nf-type[AF]`** — **sim, cabled, OTA**

**Likely cause.** Fault I7 records a missing AF profile allowance. Routing still worked in the recorded deployment. **Fix and gate.** Keep it as an open observation. Diagnose an actual N5 routing failure with its request and response. [§9.3](09-ims-vonr-vinr-and-sms.md#93-read-the-ims-deployment-before-applying-it), [§9.5](09-ims-vonr-vinr-and-sms.md#95-provision-the-ims-identities-and-prove-discovery)

<a id="b-9-15"></a>

**`PCF cannot parse termination-notify reply`** — **sim, cabled, OTA**

**Likely cause.** Fault I6 attributes the open report to a P-CSCF callback URL lacking a path. **Fix and gate.** Check the callback URL and actual reply before applying a path change. The register treats the observed error as cosmetic. [§9.3](09-ims-vonr-vinr-and-sms.md#93-read-the-ims-deployment-before-applying-it), [§9.7](09-ims-vonr-vinr-and-sms.md#97-patch-two-add-release-and-report-media-qos-flows-correctly)

<a id="b-9-16"></a>

**`P-CSCF ignores SIGTERM` / `registrations absent after proxy restart`** — **sim, cabled, OTA**

**Likely cause.** The image entrypoint handled termination differently in I5. Restart can also discard the proxy's current contacts. **Fix and gate.** Use the documented service recovery and verify process exit and renewed registration on both endpoints. Confirm the container process tree before using the historical SIGINT workaround. [§9.4](09-ims-vonr-vinr-and-sms.md#94-deploy-ims-and-establish-two-pfcp-associations), [§9.10](09-ims-vonr-vinr-and-sms.md#910-second-and-third-modes-register-phones-then-call)

<a id="b-9-17"></a>

**`P-CSCF N5 rejected by SCP` / `no User-Agent`** — **sim, cabled, OTA**

**Likely cause.** The N5 requester omitted the required AF User-Agent in fault I4. **Fix and gate.** Inspect the configured User-Agent and repeat the policy request. [§9.3](09-ims-vonr-vinr-and-sms.md#93-read-the-ims-deployment-before-applying-it), [§9.5](09-ims-vonr-vinr-and-sms.md#95-provision-the-ims-identities-and-prove-discovery)

<a id="b-9-18"></a>

**`pws_file unknown` / `no watcher` / `unusable content`** — **sim, cabled, OTA**

**Likely cause.** The gNB may lack the SIB8 patch, have an empty option or reject malformed warning input. **Fix and gate.** Check the deployed binary and option, validate file permissions and content, then prove advertised scheduling and actual UE decoding. [§9.14](09-ims-vonr-vinr-and-sms.md#914-patch-three-broadcast-a-warning-in-sib8), [§9.15](09-ims-vonr-vinr-and-sms.md#915-verify-cell-broadcast-in-simulation-then-shield-boxes-then-ota)

<a id="b-9-19"></a>

**`SIB8 encoded but receiver silent` / `old warning persists after disable or outage`** — **sim, cabled, OTA**

**Likely cause.** UE system-information acquisition or handset policy may hide a valid warning. Outage can leave the last accepted file in place. **Fix and gate.** Check the current site and enable state, SIB1 scheduling and UE reception separately. Verify removal of the old information after a deliberate disable. [§9.14](09-ims-vonr-vinr-and-sms.md#914-patch-three-broadcast-a-warning-in-sib8), [§9.15](09-ims-vonr-vinr-and-sms.md#915-verify-cell-broadcast-in-simulation-then-shield-boxes-then-ota)

<a id="b-9-20"></a>

**`UL GTP-U still QFI 1` / `per-flow UL policing absent`** — **sim, cabled, OTA**

**Likely cause.** D9 remains open. Tagging uses the default flow in the recorded path. **Fix and gate.** Keep the limitation visible and verify UL flows directly. Passing DL media does not establish per-flow UL policing. [§9.7](09-ims-vonr-vinr-and-sms.md#97-patch-two-add-release-and-report-media-qos-flows-correctly)

## B.10 RIC

<a id="b-10-01"></a>

**`Assertion … Trying to extract a key not found in the tree`** — **sim, cabled, OTA**

**Likely cause.** A late confirmation or duplicate removal can outlive its pending request-map entry. **Fix and gate.** Verify the reviewed FlexRIC/XApp pending-event and delete-race changes. Compare the offline regression gate with a separate runtime check. [§10.4](10-oran-near-rt-ric-and-e2.md#104-build-an-e2-agent-that-tolerates-loss-of-the-ric), [§10.11](10-oran-near-rt-ric-and-e2.md#1011-verify-that-the-cell-survives-losing-the-ric)

<a id="b-10-02"></a>

**`Connected E2 nodes = 0` / `xApp exits with no nodes`** — **sim, cabled, OTA**

**Likely cause.** No current E2 node has settled, or the controller is replacing an old node generation. **Fix and gate.** Check E2 Setup and use the wrapper's wait/subscription behaviour. Verify a fresh indication from the new node. [§10.6](10-oran-near-rt-ric-and-e2.md#106-connect-the-gnb-and-read-its-first-kpm-indications), [§10.11](10-oran-near-rt-ric-and-e2.md#1011-verify-that-the-cell-survives-losing-the-ric)

<a id="b-10-04"></a>

**`DRB.PdcpSduVolumeUL/DL 0` / `PDCP volume 0`** — **sim, cabled, OTA**

**Likely cause.** The counter reports whole megabits, so a small transfer can round down. Fault X9. **Fix and gate.** Compare a fresh rate and its interval, and retain direct packet evidence for small transfers. [§10.7](10-oran-near-rt-ric-and-e2.md#107-follow-the-measurements-through-prometheus-and-grafana)

<a id="b-10-05"></a>

**`E2 SETUP-REQUEST absent` / `healthy RIC but unreachable SCTP Service`** — **sim, cabled, OTA**

**Likely cause.** SCTP path, peer address, port, service forwarding or local plug-ins can block setup. **Fix and gate.** Check the E2 SCTP route, loaded model directory and current peer. Use live indications as the second gate. [§10.4](10-oran-near-rt-ric-and-e2.md#104-build-an-e2-agent-that-tolerates-loss-of-the-ric), [§10.5](10-oran-near-rt-ric-and-e2.md#105-deploy-the-monitor-only-ric-in-kubernetes), [§10.6](10-oran-near-rt-ric-and-e2.md#106-connect-the-gnb-and-read-its-first-kpm-indications)

<a id="b-10-06"></a>

**`FlexRIC build fails with GCC 15` / `CMake 4 minimum policy` / `SCTP module missing`** — **sim, cabled, OTA**

**Likely cause.** The compiler, CMake policy or kernel transport support differs from the expected build. Faults X1–X3. **Fix and gate.** Use GCC 13, the documented minimum policy setting and matching SCTP dependencies. Verify actual linked artefacts. [§10.3](10-oran-near-rt-ric-and-e2.md#103-build-the-matching-flexric-controller-plug-ins-and-monitor), [§10.5](10-oran-near-rt-ric-and-e2.md#105-deploy-the-monitor-only-ric-in-kubernetes)

<a id="b-10-07"></a>

**`gNB divide error with a second xApp`** — **sim, cabled, OTA**

**Likely cause.** Fault X11 reported a zero interval with two subscriptions in the tested build. **Fix and gate.** Keep one subscription per node and repeat monitoring before testing multiple clients. [§10.6](10-oran-near-rt-ric-and-e2.md#106-connect-the-gnb-and-read-its-first-kpm-indications)

<a id="b-10-08"></a>

**`HEALTHY E2 setup but no reports` / `KPM subscribes but reports nothing`** — **sim, cabled, OTA**

**Likely cause.** There may be no current UE traffic. Fault X7 encoded an S-NSSAI filter in one byte instead of four. The stock monitor may intentionally filter to SD 1. **Fix and gate.** Check live UE traffic/slice and matching service-model versions. Verify the four-byte filter and a current indication. [§10.6](10-oran-near-rt-ric-and-e2.md#106-connect-the-gnb-and-read-its-first-kpm-indications), [§10.7](10-oran-near-rt-ric-and-e2.md#107-follow-the-measurements-through-prometheus-and-grafana)

<a id="b-10-09"></a>

**`KPM latency implausibly large`** — **sim, cabled, OTA**

**Likely cause.** The historical collection-start timestamp was zero. Fault X10. **Fix and gate.** Use the appropriate custom metric and validated clock pair for that interval. Preserve the printed metric as evidence of the measurement issue. [§10.7](10-oran-near-rt-ric-and-e2.md#107-follow-the-measurements-through-prometheus-and-grafana)

<a id="b-10-10"></a>

**`No e2_agent configuration` / `missing near_ric_ip_addr or sm_dir`** — **sim, cabled, OTA**

**Likely cause.** The patched agent tolerates an unavailable controller but still requires local configuration and model libraries. **Fix and gate.** Check both required fields and the build's matching model directory before running without a controller. [§10.4](10-oran-near-rt-ric-and-e2.md#104-build-an-e2-agent-that-tolerates-loss-of-the-ric)

<a id="b-10-11"></a>

**`No E2AP dissector`** — **sim, cabled, OTA**

**Likely cause.** Fault X8 used a packet payload protocol identifier of zero, preventing automatic decode. **Fix and gate.** Ask the decoder to treat the SCTP flow as E2AP and verify decoded fields against the endpoints. [§10.6](10-oran-near-rt-ric-and-e2.md#106-connect-the-gnb-and-read-its-first-kpm-indications), [§10.7](10-oran-near-rt-ric-and-e2.md#107-follow-the-measurements-through-prometheus-and-grafana)

<a id="b-10-13"></a>

**`Successfully subscribed to RAN_FUNC_ID 2` / `DRB.UEThpUl absent` / `RRU.PrbTotUl absent`** — **sim, cabled, OTA**

**Likely cause.** The subscription can succeed before the first measurement is produced. Subscriber activity, filter identity and sample recency still matter. **Fix and gate.** Require a current indication and a corresponding sample at the exporter. For TDD compare only the available uplink opportunity. [§10.6](10-oran-near-rt-ric-and-e2.md#106-connect-the-gnb-and-read-its-first-kpm-indications), [§10.7](10-oran-near-rt-ric-and-e2.md#107-follow-the-measurements-through-prometheus-and-grafana)

## B.11 Monitoring

<a id="b-11-01"></a>

**`401 on webhook` / `download 401` / `Ops login 401`** — **sim, cabled, OTA**

**Likely cause.** The listener may use a different credential or Secret revision, or the client reached the wrong endpoint. **Fix and gate.** Identify which service returned the response. Compare its active credential reference privately and verify a fresh authenticated request. [§9.13](09-ims-vonr-vinr-and-sms.md#913-reach-ops-edit-welcome-messages-groups-and-sms-broadcasts), [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages), [§12.7](12-operations-monitoring-and-troubleshooting.md#127-operate-every-ops-page), [§12.10](12-operations-monitoring-and-troubleshooting.md#1210-make-a-nightly-backup-and-restore-it-into-empty-databases)

<a id="b-11-02"></a>

**`403 on valid Ops form` / `browser error after POST`** — **sim, cabled, OTA**

**Likely cause.** Origin or forwarded Host can fail validation. A lost response can also conceal a completed write. **Fix and gate.** Check the reviewed access path and read back state before retrying the action. [§12.7](12-operations-monitoring-and-troubleshooting.md#127-operate-every-ops-page)

<a id="b-11-03"></a>

**`AiFunctionDown`** — **sim, cabled, OTA**

**Likely cause.** The separately monitored optional assistant deployments have fewer available replicas than configured. **Fix and gate.** Review that optional workload separately. The phone-critical rules stay independent. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-04"></a>

**`Alert fires in light but is absent in Grafana`** — **sim, cabled, OTA**

**Likely cause.** The two Prometheus instances have different duties and the dashboard may query the full instance. **Fix and gate.** Verify the intended evaluator and inspect its active rule and event. [§11.10](11-multi-site-and-high-availability.md#1110-drill-loss-failover-rebuild-and-failback), [§12.3](12-operations-monitoring-and-troubleshooting.md#123-open-the-operator-views-and-read-every-dashboard), [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-05"></a>

**`Alert firing without delivery` / `queued but undelivered`** — **sim, cabled, OTA**

**Likely cause.** Inhibition, silence, group wait, webhook failure, broken IMS registration or missing acknowledgement can suppress delivery. **Fix and gate.** Follow evaluator, notification router, webhook and SMS acknowledgement in order. Check whether the alert shares the failed path. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-06"></a>

**`BackupMirrorStale`** — **sim, cabled, OTA**

**Likely cause.** Enabled site mirror lacks verified eligible copy within 50 h, 5 min. **Fix and gate.** Check token file permissions, mirror connectivity, disk and hash. The expression prefers a positive last-success over enabled time. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-07"></a>

**`BackupMissing`** — **sim, cabled, OTA**

**Likely cause.** CronJob absent, or success/creation timestamp older than 26 h, 5 min. **Fix and gate.** Check Job/init state, schedule, source changes and destination. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-08"></a>

**`Blank Sites page` / `API site absent` / `wrong site label`** — **sim, cabled, OTA**

**Likely cause.** Registry names, generated targets or selected dashboard filters differ. **Fix and gate.** Compare the current registry, rendered targets and selected site. Verify the expected row before changing a gNB. [§9.15](09-ims-vonr-vinr-and-sms.md#915-verify-cell-broadcast-in-simulation-then-shield-boxes-then-ota), [§11.4](11-multi-site-and-high-availability.md#114-bring-up-two-cells-verify-traffic-and-calls-and-operate-them), [§12.7](12-operations-monitoring-and-troubleshooting.md#127-operate-every-ops-page)

<a id="b-11-09"></a>

**`CampusCloudLinkDown`** — **sim, cabled, OTA**

**Likely cause.** The on-premises overlay link handshake is 0 or over 180 s old, 3 min. **Fix and gate.** Check the front-door backup peer. In the Alertmanager overlay for the on-premises profile this goes to the infrastructure-only receiver. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-10"></a>

**`CampusIpConflict`** — **sim, cabled, OTA**

**Likely cause.** Host conflict gauge 1, no effective hold. **Fix and gate.** Check the interface and IP ownership from console. Retain the expected address owner. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-11"></a>

**`CampusUdpEgressDegraded`** — **sim, cabled, OTA**

**Likely cause.** Egress/guard reports failure or its timestamp is over 90 s old, 1 min. **Fix and gate.** Compare guard freshness and approved outbound UDP path. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-12"></a>

**`CellNotAtAMF`** — **cabled, OTA**

**Likely cause.** Physical process up and NG gauge 0, 3 min. **Fix and gate.** Check SCTP and AMF count, then recover association using section 12.8. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-13"></a>

**`CellOffAir`** — **cabled, OTA**

**Likely cause.** Reachable non-mobile site and physical gauge 0, 5 min. **Fix and gate.** Check launcher and planned maintenance. Simulation alone deliberately leaves the physical gauge at 0. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-14"></a>

**`CloudBackupUnavailable`** — **sim, cabled, OTA**

**Likely cause.** The on-premises overlay’s cloud-host exporter or hub scrape is down, 5 min. **Fix and gate.** Inspect the backup/front-door route. The on-premises profile uses the same separate receiver. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-15"></a>

**`ClusterMemberDown`** — **sim, cabled, OTA**

**Likely cause.** Node Ready=true condition gauge 0, 45 s. **Fix and gate.** Follow Chapter 11's membership and failover gate. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-16"></a>

**`CoreFunctionDown`** — **sim, cabled, OTA**

**Likely cause.** Available below desired Deployment replicas in open5gs/ims, 2 min. **Fix and gate.** Read events, placement, state and dependency gates. A Deployment intentionally scaled to zero does not satisfy this comparison. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-17"></a>

**`CoreInternetDown`** — **sim, cabled, OTA**

**Likely cause.** Maximum of all extant UPF N6 path-up gauges is 0, 3 min. **Fix and gate.** Check UPF routes/firewall and the data-network test endpoints. Separate intentional offline operation. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-18"></a>

**`CoreNGUnavailable` / `CriticalTargetDown`** — **sim, cabled, OTA**

**Likely cause.** A core-gNB measure can be zero/absent or an expected scrape can be down. Missing metrics once gave false alerts. **Fix and gate.** Verify the label, evaluator, real AMF association and target endpoint independently. Test notification with a controlled case. [§11.10](11-multi-site-and-high-availability.md#1110-drill-loss-failover-rebuild-and-failback), [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-19"></a>

**`CoreNodeCpuOutsideKubernetes`** — **sim, cabled, OTA**

**Likely cause.** Host busy time less actual container CPU still exceeds three cores, 30 min. **Fix and gate.** Inspect host workload privately. Join host `instance` through `node_uname_info` before subtracting cAdvisor by `node`. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-20"></a>

**`CoreNodeDiskLow`** — **sim, cabled, OTA**

**Likely cause.** Root filesystem available/size below 0.10, 10 min. **Fix and gate.** Check actual root/PV use, logs and retention. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-21"></a>

**`CorePodRestarting`** — **sim, cabled, OTA**

**Likely cause.** Container restart counter increases in a core namespace within 15 min. **Fix and gate.** Read prior container log and termination reason. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-22"></a>

**`CriticalDeploymentUnavailable`** — **sim, cabled, OTA**

**Likely cause.** Available count <1 for a listed core/IMS/Ops/Alertmanager deployment, 45 s. **Fix and gate.** Check placement, pod events, dependencies and recovery state. Unlike the full rule this does not compare desired state. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-23"></a>

**`CriticalStatefulSetUnavailable`** — **sim, cabled, OTA**

**Likely cause.** Open5GS stateful workload has <1 ready replica, 45 s. **Fix and gate.** Check database health, PVC attachment, cluster quorum and placement. A **StatefulSet** associates pods with stable identities/storage. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-24"></a>

**`CriticalStateUnavailable`** — **sim, cabled, OTA**

**Likely cause.** Ops Mongo or PyHSS gauge 0, 45 s. **Fix and gate.** Check each selected store and path without writing subscriber data. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-25"></a>

**`Dashboard empty with HTTP success` / `Targets changed but Grafana did not`** — **sim, cabled, OTA**

**Likely cause.** The time range, label selection, data source or dashboard provisioning differs from the queried data. **Fix and gate.** Inspect the relevant raw series and last sample before editing the dashboard. [§12.1](12-operations-monitoring-and-troubleshooting.md#121-follow-a-measurement-through-the-system), [§12.3](12-operations-monitoring-and-troubleshooting.md#123-open-the-operator-views-and-read-every-dashboard)

<a id="b-11-26"></a>

**`Database unavailable` / `Ops stuck at startup` / `IMS provisioning FAILED`** — **sim, cabled, OTA**

**Likely cause.** Ops dependencies, database access or PyHSS can be unavailable while data provisioning still works. **Fix and gate.** Identify the failing dependency and read the successful records before retrying IMS or changing subscribers. [§9.13](09-ims-vonr-vinr-and-sms.md#913-reach-ops-edit-welcome-messages-groups-and-sms-broadcasts), [§12.2](12-operations-monitoring-and-troubleshooting.md#122-deploy-monitoring-on-the-selected-cluster), [§12.7](12-operations-monitoring-and-troubleshooting.md#127-operate-every-ops-page)

<a id="b-11-27"></a>

**`day already published` / `source counts changed`** — **sim, cabled, OTA**

**Likely cause.** The backup slot already contains a completed day, or writers altered the source during the logical backup. **Fix and gate.** Keep the previous good copy. Use the published day or a fresh quiet interval and verify the counts and restore. [§12.10](12-operations-monitoring-and-troubleshooting.md#1210-make-a-nightly-backup-and-restore-it-into-empty-databases)

<a id="b-11-28"></a>

**`Down target` / `empty target list` / `no probe series`** — **sim, cabled, OTA**

**Likely cause.** Scrape access can fail after discovery, and missing labels or stale registry can prevent discovery entirely. **Fix and gate.** Inspect target state and last error, compare label matching and check the service/site route. Keep absent distinct from zero. [§10.7](10-oran-near-rt-ric-and-e2.md#107-follow-the-measurements-through-prometheus-and-grafana), [§12.1](12-operations-monitoring-and-troubleshooting.md#121-follow-a-measurement-through-the-system), [§12.3](12-operations-monitoring-and-troubleshooting.md#123-open-the-operator-views-and-read-every-dashboard), [§12.12](12-operations-monitoring-and-troubleshooting.md#1212-capture-first-then-test-one-boundary)

<a id="b-11-29"></a>

**`Flat UPF panel during busy session` / `UE counters read 0`** — **sim, cabled, OTA**

**Likely cause.** The selected DNN/interface may differ, or no current UE report matches the filter. A quiet period can legitimately yield zero. **Fix and gate.** Check the actual subscriber packets, timestamps and labels. If E2 is healthy while a 7.2x cell is silent, check §6.16 before inferring traffic from E2. [§10.7](10-oran-near-rt-ric-and-e2.md#107-follow-the-measurements-through-prometheus-and-grafana), [§12.1](12-operations-monitoring-and-troubleshooting.md#121-follow-a-measurement-through-the-system), [§12.5](12-operations-monitoring-and-troubleshooting.md#125-drive-the-dashboards-in-a-quiet-test-window)

<a id="b-11-30"></a>

**`GnbLogFlood`** — **sim, cabled, OTA**

**Likely cause.** Site exporter reads more than 1,000,000 log bytes/s over 2 min, held 1 min. **Fix and gate.** Preserve a bounded tail and disk statistics, then check repeated lines and the patch. The watchdog can recover before this fires. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-31"></a>

**`GnbRestarted`** — **sim, cabled, OTA**

**Likely cause.** Positive change in watchdog restart gauge over 10 min. **Fix and gate.** Compare adjacent logs. Identify the reason before treating the restart as a fix. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-32"></a>

**`High MAC rate with low delivered rate` / `large estimated radio latency`** — **sim, cabled, OTA**

**Likely cause.** MAC rates, delivered payload and inferred timing cover different boundaries. Retransmissions or mismatched probes can skew the comparison. **Fix and gate.** Use source-bound probes and the same time window. Separate idle/connected observations. Compare TDD's actual UL grants and wait with FDD's separate UL carrier. [§12.4](12-operations-monitoring-and-troubleshooting.md#124-account-for-latency-and-set-a-directional-kpi-baseline), [§12.5](12-operations-monitoring-and-troubleshooting.md#125-drive-the-dashboards-in-a-quiet-test-window)

<a id="b-11-33"></a>

**`ImsNotAnswering`** — **sim, cabled, OTA**

**Likely cause.** A SIP OPTIONS target has no answering probe, 3 min. **Fix and gate.** Check that specific CSCF and routing. An error reply still demonstrates a reachable SIP process. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-34"></a>

**`MonitoringTargetDown`** — **sim, cabled, OTA**

**Likely cause.** Scrape of a listed hub, Ops, SMS, path, NF, log, alert or RIC job reads 0, 5 min. **Fix and gate.** Read Targets' last error. Discovery removal is a distinct fault. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-35"></a>

**`New Grafana account fails` / `old credentials still accepted`** — **sim, cabled, OTA**

**Likely cause.** The running pod can reference an older Secret or restored application state can supersede bootstrap input. **Fix and gate.** Check the current pod and configuration owner. Repeat the documented login and recovery gate with the intended account. [§12.11](12-operations-monitoring-and-troubleshooting.md#1211-review-access-rotate-credentials-and-rehearse-a-clean-rebuild)

<a id="b-11-36"></a>

**`NoGnbAtAmf`** — **sim, cabled, OTA**

**Likely cause.** `max(gnb)==0`, 15 min. **Fix and gate.** Confirm it has a sample. Look for planned stop or a failed N2 gate. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-37"></a>

**`PathLatencyHigh`** — **sim, cabled, OTA**

**Likely cause.** Site tunnel p95 >150 ms, 10 min. **Fix and gate.** Compare raw probes, both directions, link load and fallback state. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-38"></a>

**`PathLossHigh`** — **sim, cabled, OTA**

**Likely cause.** Site tunnel or hub-to-site loss >5%, 10 min. **Fix and gate.** Compare actual user packets; locate the first dropping segment. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-39"></a>

**`RadioOverruns`** — **cabled, OTA**

**Likely cause.** RX error count grows above 0.5/s over 5 min, held 10 min. **Fix and gate.** Check SDR driver, sample rate, USB bus or the O-RU fronthaul and timing. For TDD isolate switching. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-40"></a>

**`RegistrationFailures`** — **sim, cabled, OTA**

**Likely cause.** More than five initial failures in 15 min. **Fix and gate.** Count attempts/retries by private test identity and read the reject category. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-41"></a>

**`RemoteWorkerDown (NotReady)`** — **sim, cabled, OTA**

**Likely cause.** Enrolled compute node lacks a matching Ready=true sample, 10 min. **Fix and gate.** Check node and mesh from the surviving control plane. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-42"></a>

**`RemoteWorkerDown (PeerMissing)`** — **sim, cabled, OTA**

**Likely cause.** Expected handshake series explicitly 0, 10 min. **Fix and gate.** Check peer enrolment and present tunnel status. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-43"></a>

**`RemoteWorkerDown (WireGuard)`** — **sim, cabled, OTA**

**Likely cause.** Positive handshake stamp is at least 600 s old, no further hold. **Fix and gate.** Check peer/path while keeping node readiness evidence. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-44"></a>

**`Restore timeout` / `wrong private identity` / `missing age package`** — **sim, cabled, OTA**

**Likely cause.** The scratch workload, offline dependency or encryption recipient does not match the restore inputs. **Fix and gate.** Verify the recipient privately, keep the ciphertext and compare scratch placement, image and memory before a separate restore attempt. [§12.10](12-operations-monitoring-and-troubleshooting.md#1210-make-a-nightly-backup-and-restore-it-into-empty-databases)

<a id="b-11-45"></a>

**`RicRestarting`** — **sim, cabled, OTA**

**Likely cause.** More than two restarts of a RIC/exporter container in 15 min. **Fix and gate.** Check previous log and E2 re-association. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-46"></a>

**`Rollout ready but old queries` / `tunnel-only panel empty on LAN`** — **sim, cabled, OTA**

**Likely cause.** Mounted files may not have reloaded, or the selected transport provides no tunnel observation. **Fix and gate.** Check reload/rule health and query the correct LAN/site path. [§12.2](12-operations-monitoring-and-troubleshooting.md#122-deploy-monitoring-on-the-selected-cluster), [§12.3](12-operations-monitoring-and-troubleshooting.md#123-open-the-operator-views-and-read-every-dashboard)

<a id="b-11-47"></a>

**`SchedulerStalled`** — **cabled, OTA**

**Likely cause.** Physical process up, scheduler gauge 0, 2 min. **Fix and gate.** Check log timestamps, log selection and actual frame progress. Use section 12.9. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-48"></a>

**`SiteCpuThrottled`** — **cabled, OTA**

**Likely cause.** Physical modem up and average clock below 1,000 MHz, 5 min. **Fix and gate.** Check charger, temperature and clock, then correlate missed deadlines. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-49"></a>

**`SiteDiskLow`** — **sim, cabled, OTA**

**Likely cause.** Site root free bytes below 5 × 10⁹, 10 min. **Fix and gate.** Check capture sizes and retention. Archive incident evidence before pruning. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-50"></a>

**`SiteLogShippingFailing`** — **sim, cabled, OTA**

**Likely cause.** Log sender gauge 0 at a non-mobile site, 15 min. **Fix and gate.** Check Loki path, push error and readiness. Preserve local evidence. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-51"></a>

**`SiteRebooted`** — **sim, cabled, OTA**

**Likely cause.** Boot-time value changes within 10 min. **Fix and gate.** Correlate host journal, planned actions and power. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-52"></a>

**`SiteUnreachable`** — **sim, cabled, OTA**

**Likely cause.** Non-mobile site backhaul gauge 0, 3 min. **Fix and gate.** Check power, hub-to-site route, peer and console. An absent peer series differs from 0. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-53"></a>

**`StationBuildMismatch`** — **cabled, OTA**

**Likely cause.** Physical process up and bundle release differs from pin, 5 min. **Fix and gate.** Compare `BUILD_INFO` and the reviewed bundle pin. Upgrade in a window. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-54"></a>

**`Test server reachable before UE attach`** — **sim, cabled, OTA**

**Likely cause.** The probe used the host LAN or some other path that bypassed the subscriber session. **Fix and gate.** Bind to the subscriber's actual interface and correlate received traffic after PDU acceptance. [§12.5](12-operations-monitoring-and-troubleshooting.md#125-drive-the-dashboards-in-a-quiet-test-window)

<a id="b-11-55"></a>

**`TunnelFallbackNotReady`** — **cabled, OTA**

**Likely cause.** Fallback installed, readiness 0, physical cell up, 30 min. **Fix and gate.** Inspect fallback status, approved SSH route and relay service. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-56"></a>

**`TunnelFallbackStopped`** — **cabled, OTA**

**Likely cause.** Installed seen in last day, now 0 with physical cell up, 15 min. **Fix and gate.** Check stale state file, service log and deliberate disablement. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

<a id="b-11-57"></a>

**`TunnelOnTcpFallback`** — **cabled, OTA**

**Likely cause.** Live physical cell and TCP transport 1, 30 min. **Fix and gate.** Check upstream UDP and observe normal fallback/recovery. [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages)

## B.12 Alphabetical master list

Each link opens the entry with its cause, action and chapter gate.

### 0–9 and flags

- [`1.5 MHz RF filter`](#b-7-01) — UE · cabled, OTA
- [`17,000 RX overruns on n78`](#b-5-01) — Radio · cabled, OTA
- [`400 MHz under load`](#b-1-01) — Host · cabled, OTA
- [`401 on webhook`](#b-11-01) — Monitoring · sim, cabled, OTA
- [`403 during call setup`](#b-9-01) — IMS · sim, cabled, OTA
- [`403 on valid Ops form`](#b-11-02) — Monitoring · sim, cabled, OTA
- [`415 on SMS`](#b-9-02) — IMS · sim, cabled, OTA
- [`480M`](#b-5-02) — Radio · cabled, OTA
- [`4-Step RA procedure succeeded`](#b-7-02) — UE · sim, cabled, OTA
- [`5GSM causes #84/#44`](#b-9-11) — IMS · sim, cabled, OTA
- [`6a82`](#b-8-01) — SIM and phone · sim, cabled, OTA

### A

- [`Abort on transform size`](#b-6-01) — OAI gNB · sim, cabled, OTA
- [`ADM1 rejected`](#b-8-02) — SIM and phone · cabled, OTA
- [`AiFunctionDown`](#b-11-03) — Monitoring · sim, cabled, OTA
- [`AKA challenge reached the IMS tunnel`](#b-9-03) — IMS · sim
- [`Alert fires in light but is absent in Grafana`](#b-11-04) — Monitoring · sim, cabled, OTA
- [`Alert firing without delivery`](#b-11-05) — Monitoring · sim, cabled, OTA
- [`All packets labelled DL`](#b-9-04) — IMS · sim, cabled, OTA
- [`already patched`](#b-1-20) — Host · sim, cabled, OTA
- [`AMF abort ran_ue`](#b-3-01) — Core · sim, cabled, OTA
- [`AMF requests an obsolete SMF address`](#b-3-02) — Core · sim, cabled, OTA
- [`AMF state = 0`](#b-6-02) — OAI gNB · sim, cabled, OTA
- [`Antenna-side test passes but site loses both N2 and N3`](#b-4-01) — Transport · sim, cabled, OTA
- [`API certificate error`](#b-2-01) — Kubernetes · sim, cabled, OTA
- [`API site absent`](#b-11-08) — Monitoring · sim, cabled, OTA
- [`APN disappears`](#b-8-03) — SIM and phone · cabled, OTA
- [`Assertion (req_drb->numQosFlow2Setup == 1)`](#b-6-03) — OAI gNB · sim, cabled, OTA
- [`Assertion (res.result.encoded > 0)`](#b-6-04) — OAI gNB · sim, cabled, OTA
- [`Assertion … Trying to extract a key not found in the tree`](#b-10-01) — RIC · sim, cabled, OTA
- [`Attenuator hot or rated below carrier`](#b-5-03) — Radio · cabled
- [`Authentication mismatch`](#b-8-04) — SIM and phone · sim, cabled, OTA
- [`AVX2 absent`](#b-1-02) — Host · sim, cabled, OTA

### B

- [`BackupMirrorStale`](#b-11-06) — Monitoring · sim, cabled, OTA
- [`BackupMissing`](#b-11-07) — Monitoring · sim, cabled, OTA
- [`Bad constructed NAS message`](#b-7-03) — UE · sim
- [`Band absent from nr_bandtable[]`](#b-5-04) — Radio · sim, cabled, OTA
- [`BLADERF: Initializing device done`](#b-6-23) — OAI gNB · cabled, OTA
- [`bladeRF inoperable after firmware update`](#b-5-05) — Radio · cabled, OTA
- [`Blank Sites page`](#b-11-08) — Monitoring · sim, cabled, OTA
- [`Boot does not reach Linux after power returns`](#b-1-03) — Host · sim, cabled, OTA
- [`both peers wait on 4043`](#b-6-10) — OAI gNB · sim
- [`broadcast done but waiting`](#b-9-13) — IMS · sim, cabled, OTA
- [`browser error after POST`](#b-11-02) — Monitoring · sim, cabled, OTA

### C

- [`Cache or source dependency missing`](#b-1-04) — Host · sim, cabled, OTA
- [`Calico InternalIP stale or wrong`](#b-2-02) — Kubernetes · sim, cabled, OTA
- [`Calls connect, no audio`](#b-9-05) — IMS · sim, cabled, OTA
- [`CampusCloudLinkDown`](#b-11-09) — Monitoring · sim, cabled, OTA
- [`CampusIpConflict`](#b-11-10) — Monitoring · sim, cabled, OTA
- [`CampusUdpEgressDegraded`](#b-11-11) — Monitoring · sim, cabled, OTA
- [`can only handle one QoS Flow per DRB`](#b-6-03) — OAI gNB · sim, cabled, OTA
- [`Capture empty`](#b-4-02) — Transport · sim, cabled, OTA
- [`Capture overflow`](#b-5-06) — Radio · cabled, OTA
- [`Card reader busy`](#b-8-05) — SIM and phone · cabled, OTA
- [`CBRA: Contention Resolution is successful.`](#b-7-02) — UE · sim, cabled, OTA
- [`cc1 killed`](#b-1-08) — Host · sim, cabled, OTA
- [`Cell advertised as barred`](#b-6-05) — OAI gNB · sim, cabled, OTA
- [`Cell Detected absent`](#b-7-04) — UE · sim, cabled, OTA
- [`Cell Detected but no SIB1 decoded`](#b-7-05) — UE · sim, cabled, OTA
- [`CellNotAtAMF`](#b-11-12) — Monitoring · cabled, OTA
- [`CellOffAir`](#b-11-13) — Monitoring · cabled, OTA
- [`Cell selection failure, no suitable or acceptable cell found`](#b-7-06) — UE · sim
- [`changed sealed output`](#b-1-05) — Host · sim, cabled, OTA
- [`Channel model ... not found`](#b-7-07) — UE · sim
- [`Chart 2.2.9 not found`](#b-3-03) — Core · sim, cabled, OTA
- [`Checksum mismatch`](#b-1-05) — Host · sim, cabled, OTA
- [`Clamping bandwidth to 1500000 Hz`](#b-7-01) — UE · cabled, OTA
- [`Cleanup token mismatch`](#b-3-04) — Core · sim
- [`CLIPPING: lower --gain`](#b-5-07) — Radio · cabled, OTA
- [`Clone or fetch fails`](#b-1-06) — Host · sim, cabled, OTA
- [`CloudBackupUnavailable`](#b-11-14) — Monitoring · sim, cabled, OTA
- [`Cluster guard rejects the context`](#b-2-03) — Kubernetes · sim, cabled, OTA
- [`ClusterMemberDown`](#b-11-15) — Monitoring · sim, cabled, OTA
- [`CMake 4 minimum policy`](#b-10-06) — RIC · sim, cabled, OTA
- [`Command line parameters for OAI UE:`](#b-6-06) — OAI gNB · sim, cabled, OTA
- [`Command not found`](#b-1-07) — Host · sim, cabled, OTA
- [`command refused`](#b-1-12) — Host · sim, cabled, OTA
- [`Compiler killed`](#b-1-08) — Host · sim, cabled, OTA
- [`ConfigMap loses Helm ownership`](#b-2-04) — Kubernetes · sim, cabled, OTA
- [`ConfigMap route/ copied as dangling link`](#b-9-06) — IMS · sim, cabled, OTA
- [`Connected E2 nodes = 0`](#b-10-02) — RIC · sim, cabled, OTA
- [`Connection refused on SSH forward`](#b-1-09) — Host · sim, cabled, OTA
- [`container runtime missing`](#b-2-15) — Kubernetes · sim, cabled, OTA
- [`Continuous reported for a known TDD carrier`](#b-5-08) — Radio · cabled, OTA
- [`control disabled`](#b-8-09) — SIM and phone · sim, cabled, OTA
- [`CoreFunctionDown`](#b-11-16) — Monitoring · sim, cabled, OTA
- [`CoreInternetDown`](#b-11-17) — Monitoring · sim, cabled, OTA
- [`CoreNGUnavailable`](#b-11-18) — Monitoring · sim, cabled, OTA
- [`CoreNodeCpuOutsideKubernetes`](#b-11-19) — Monitoring · sim, cabled, OTA
- [`CoreNodeDiskLow`](#b-11-20) — Monitoring · sim, cabled, OTA
- [`CorePodRestarting`](#b-11-21) — Monitoring · sim, cabled, OTA
- [`Correct IMSI but wrong home PLMN`](#b-8-06) — SIM and phone · cabled, OTA
- [`Could not encode CellGroup`](#b-6-07) — OAI gNB · sim, cabled, OTA
- [`CriticalDeploymentUnavailable`](#b-11-22) — Monitoring · sim, cabled, OTA
- [`CriticalStatefulSetUnavailable`](#b-11-23) — Monitoring · sim, cabled, OTA
- [`CriticalStateUnavailable`](#b-11-24) — Monitoring · sim, cabled, OTA
- [`CriticalTargetDown`](#b-11-18) — Monitoring · sim, cabled, OTA

### D

- [`Dashboard empty with HTTP success`](#b-11-25) — Monitoring · sim, cabled, OTA
- [`Database unavailable`](#b-11-26) — Monitoring · sim, cabled, OTA
- [`Data-layer network functions crash-loop on first boot`](#b-3-05) — Core · sim, cabled, OTA
- [`day already published`](#b-11-27) — Monitoring · sim, cabled, OTA
- [`DevAssert(nb_qos == 1)`](#b-6-03) — OAI gNB · sim, cabled, OTA
- [`Device does not operate at max speed`](#b-5-02) — Radio · cabled, OTA
- [`DF.5GS cannot be created`](#b-8-01) — SIM and phone · sim, cabled, OTA
- [`Different lab.env values across hosts`](#b-1-10) — Host · sim, cabled, OTA
- [`DNN_NOT_SUPPORTED`](#b-3-06) — Core · sim, cabled, OTA
- [`DNN_NOT_SUPPORTED_OR_NOT_SUBSCRIBED`](#b-3-06) — Core · sim, cabled, OTA
- [`DNN Not Supported OR Not Subscribed in the Slice`](#b-3-06) — Core · sim, cabled, OTA
- [`download 401`](#b-11-01) — Monitoring · sim, cabled, OTA
- [`Down target`](#b-11-28) — Monitoring · sim, cabled, OTA
- [`DRB.PdcpSduVolumeUL/DL 0`](#b-10-04) — RIC · sim, cabled, OTA
- [`DRB.UEThpUl absent`](#b-10-13) — RIC · sim, cabled, OTA
- [`dumpcap leaves no file`](#b-4-02) — Transport · sim, cabled, OTA

### E

- [`E2 SETUP-REQUEST absent`](#b-10-05) — RIC · sim, cabled, OTA
- [`empty NAS scanner output`](#b-7-15) — UE · sim, cabled, OTA
- [`empty target list`](#b-11-28) — Monitoring · sim, cabled, OTA
- [`empty variable`](#b-1-10) — Host · sim, cabled, OTA
- [`everything bursty`](#b-5-08) — Radio · cabled, OTA
- [`Everything worse than OTA on the conducted bench`](#b-5-09) — Radio · cabled
- [`excessive jitter`](#b-4-05) — Transport · sim, cabled, OTA
- [`Existing output directory`](#b-1-11) — Host · sim, cabled, OTA
- [`Expected pods remain Pending`](#b-2-05) — Kubernetes · sim, cabled, OTA
- [`EXTERNAL-IP pending`](#b-2-06) — Kubernetes · sim, cabled, OTA
- [`Extra centre spike`](#b-5-10) — Radio · cabled, OTA

### F

- [`F1 setup fails with two PLMN entries`](#b-6-08) — OAI gNB · sim, cabled, OTA
- [`Failed sign-in`](#b-1-12) — Host · sim, cabled, OTA
- [`Failed to detect SSS after PSS`](#b-7-04) — UE · sim, cabled, OTA
- [`failed to encode NGAP msg`](#b-6-04) — OAI gNB · sim, cabled, OTA
- [`fake core push offered`](#b-8-09) — SIM and phone · sim, cabled, OTA
- [`FDD band with a leftover TDD block`](#b-6-09) — OAI gNB · sim, cabled, OTA
- [`Field 'address' is missing`](#b-3-07) — Core · sim
- [`Field 'type' is missing`](#b-3-08) — Core · sim
- [`flat spectrum at high level`](#b-5-07) — Radio · cabled, OTA
- [`Flat UPF panel during busy session`](#b-11-29) — Monitoring · sim, cabled, OTA
- [`FlexRIC build fails with GCC 15`](#b-10-06) — RIC · sim, cabled, OTA
- [`FR2 reference works in rfsim`](#b-5-11) — Radio · cabled, OTA
- [`--fs must be a multiple of 3.84e6`](#b-5-22) — Radio · cabled, OTA

### G

- [`gateway ping fails`](#b-3-19) — Core · sim, cabled, OTA
- [`Gateway replies but onward target fails`](#b-7-08) — UE · sim, cabled, OTA
- [`gNB board drops off USB`](#b-5-27) — Radio · cabled, OTA
- [`gNB divide error with a second xApp`](#b-10-07) — RIC · sim, cabled, OTA
- [`gNB exits on an unrecognised option`](#b-6-10) — OAI gNB · sim
- [`gNB ID reused`](#b-6-11) — OAI gNB · sim, cabled, OTA
- [`GnbLogFlood`](#b-11-30) — Monitoring · sim, cabled, OTA
- [`gNB process alive, no Frame.Slot`](#b-6-12) — OAI gNB · sim, cabled, OTA
- [`GnbRestarted`](#b-11-31) — Monitoring · sim, cabled, OTA
- [`gNB waits for F1`](#b-6-08) — OAI gNB · sim, cabled, OTA
- [`GSCN: 0 in Cell Detected`](#b-7-09) — UE · sim

### H

- [`Handset sees nothing on n78`](#b-8-07) — SIM and phone · cabled, OTA
- [`Handshake absent`](#b-4-03) — Transport · sim, cabled, OTA
- [`hardware cannot tune`](#b-5-11) — Radio · cabled, OTA
- [`Headless Service has no endpoints`](#b-2-07) — Kubernetes · sim, cabled, OTA
- [`HEALTHY E2 setup but no reports`](#b-10-08) — RIC · sim, cabled, OTA
- [`healthy RIC but unreachable SCTP Service`](#b-10-05) — RIC · sim, cabled, OTA
- [`High MAC rate with low delivered rate`](#b-11-32) — Monitoring · sim, cabled, OTA
- [`High SNR with many CRC errors`](#b-5-12) — Radio · cabled, OTA
- [`HTTP 404 from PyHSS`](#b-9-07) — IMS · sim, cabled, OTA
- [`hung (no scheduler output for 15 s)`](#b-6-13) — OAI gNB · sim, cabled, OTA
- [`hunk context mismatch`](#b-1-20) — Host · sim, cabled, OTA

### I

- [`Idle N2 dropped after minutes`](#b-4-04) — Transport · sim, cabled, OTA
- [`Illegal instruction`](#b-1-13) — Host · sim, cabled, OTA
- [`ImagePullBackOff`](#b-2-08) — Kubernetes · sim, cabled, OTA
- [`Implausible pcap or RTP timings`](#b-4-05) — Transport · sim, cabled, OTA
- [`ImsNotAnswering`](#b-11-33) — Monitoring · sim, cabled, OTA
- [`IMS PDU sessions deleted`](#b-9-08) — IMS · sim, cabled, OTA
- [`IMS peer disappears`](#b-3-09) — Core · sim, cabled, OTA
- [`IMS provisioning FAILED`](#b-11-26) — Monitoring · sim, cabled, OTA
- [`Invalid HARQ PID -1`](#b-6-14) — OAI gNB · sim, cabled, OTA
- [`Invalid or out-of-grid PRACH, CORESET or SSB assertion`](#b-6-15) — OAI gNB · sim, cabled, OTA
- [`Invalid packet [IP version:8]`](#b-9-05) — IMS · sim, cabled, OTA
- [`INVITE arrives but called identity 404`](#b-9-09) — IMS · sim, cabled, OTA
- [`INVITEs to the S-CSCF lost`](#b-9-10) — IMS · sim, cabled, OTA
- [`Iperf fails with ping working`](#b-7-10) — UE · sim, cabled, OTA

### J

- [`Jump in frame counter`](#b-5-13) — Radio · cabled, OTA

### K

- [`Key files not written`](#b-4-06) — Transport · sim, cabled, OTA
- [`KPM latency implausibly large`](#b-10-09) — RIC · sim, cabled, OTA
- [`KPM subscribes but reports nothing`](#b-10-08) — RIC · sim, cabled, OTA
- [`kubeadm join syntax error`](#b-2-09) — Kubernetes · sim, cabled, OTA
- [`kubectl localhost:8080 refused`](#b-2-10) — Kubernetes · sim, cabled, OTA

### L

- [`large estimated radio latency`](#b-11-32) — Monitoring · sim, cabled, OTA
- [`Large payloads hang`](#b-4-07) — Transport · sim, cabled, OTA
- [`late or slot warnings`](#b-6-16) — OAI gNB · sim, cabled, OTA
- [`Leap status other than Normal`](#b-1-17) — Host · sim, cabled, OTA
- [`Listener or CPU consumer unexplained`](#b-1-14) — Host · sim, cabled, OTA
- [`LoadBalancer address allocated but unreachable`](#b-2-06) — Kubernetes · sim, cabled, OTA
- [`local port already in use`](#b-1-09) — Host · sim, cabled, OTA
- [`local proxy healthy with no ready API backend`](#b-2-01) — Kubernetes · sim, cabled, OTA
- [`locked out`](#b-1-21) — Host · sim, cabled, OTA
- [`log flood`](#b-6-13) — OAI gNB · sim, cabled, OTA
- [`Log repeating a PHR/HARQ line`](#b-6-17) — OAI gNB · sim, cabled, OTA
- [`lost the AMF 90 s ago and OAI did not reconnect`](#b-6-18) — OAI gNB · sim, cabled, OTA

### M

- [`Malformed entry (Suite)`](#b-1-15) — Host · sim, cabled, OTA
- [`Manual RX gain only`](#b-5-14) — Radio · cabled, OTA
- [`MCS stuck at 0, BLER 3–7%`](#b-5-15) — Radio · cabled, OTA
- [`MetalLB wait rejected`](#b-2-11) — Kubernetes · sim, cabled, OTA
- [`Metrics Service exists`](#b-3-10) — Core · sim, cabled, OTA
- [`MIB but no SIB1`](#b-7-05) — UE · sim, cabled, OTA
- [`Migration aborts with unquiesced writers`](#b-2-12) — Kubernetes · sim, cabled, OTA
- [`Migration copy count mismatch`](#b-2-13) — Kubernetes · sim, cabled, OTA
- [`missing age package`](#b-11-44) — Monitoring · sim, cabled, OTA
- [`missing envsubst, Helm or package import`](#b-1-07) — Host · sim, cabled, OTA
- [`missing Lime register file`](#b-6-29) — OAI gNB · sim, cabled, OTA
- [`missing near_ric_ip_addr or sm_dir`](#b-10-10) — RIC · sim, cabled, OTA
- [`mixed power units`](#b-5-16) — Radio · cabled, OTA
- [`ModuleNotFoundError: SoapySDR`](#b-5-17) — Radio · cabled, OTA
- [`mongosh missing`](#b-3-11) — Core · sim, cabled, OTA
- [`MonitoringTargetDown`](#b-11-34) — Monitoring · sim, cabled, OTA
- [`Mount fails for RIC Job or Deployment`](#b-2-14) — Kubernetes · sim, cabled, OTA
- [`Msg1 generated but no PRACH detected`](#b-7-11) — UE · sim, cabled, OTA
- [`Msg3 parser stalls`](#b-6-17) — OAI gNB · sim, cabled, OTA
- [`Msg3 then UE aborts`](#b-7-12) — UE · sim, cabled, OTA
- [`MT 404/480`](#b-9-02) — IMS · sim, cabled, OTA
- [`m=video 0`](#b-9-11) — IMS · sim, cabled, OTA

### N

- [`N5 succeeds but downlink media absent`](#b-9-01) — IMS · sim, cabled, OTA
- [`NAPTR succeeds but A fails`](#b-9-07) — IMS · sim, cabled, OTA
- [`native discovery works but Soapy fails`](#b-5-17) — Radio · cabled, OTA
- [`ncat missing in netshoot`](#b-4-08) — Transport · sim, cabled, OTA
- [`near damage limit`](#b-5-03) — Radio · cabled
- [`netplan generate fails`](#b-1-16) — Host · sim, cabled, OTA
- [`netplan try loses remote connection`](#b-1-16) — Host · sim, cabled, OTA
- [`new downlink flow stays buffered`](#b-6-21) — OAI gNB · sim, cabled, OTA
- [`New Grafana account fails`](#b-11-35) — Monitoring · sim, cabled, OTA
- [`no access after restart`](#b-8-11) — SIM and phone · cabled, OTA
- [`no answer from the hub`](#b-4-03) — Transport · sim, cabled, OTA
- [`No answer to optional SMS service`](#b-9-12) — IMS · sim, cabled, OTA
- [`no calibration tables`](#b-5-14) — Radio · cabled, OTA
- [`No data after attach`](#b-8-03) — SIM and phone · cabled, OTA
- [`Node NotReady`](#b-2-15) — Kubernetes · sim, cabled, OTA
- [`No devices found`](#b-5-18) — Radio · cabled, OTA
- [`No e2_agent configuration`](#b-10-10) — RIC · sim, cabled, OTA
- [`No E2AP dissector`](#b-10-11) — RIC · sim, cabled, OTA
- [`No FDD candidates despite clear DL`](#b-5-19) — Radio · OTA
- [`no fresh stats`](#b-7-07) — UE · sim
- [`no fully covered output bins`](#b-5-16) — Radio · cabled, OTA
- [`NoGnbAtAmf`](#b-11-36) — Monitoring · sim, cabled, OTA
- [`No Heartbeat from UPF`](#b-3-12) — Core · sim, cabled, OTA
- [`no INVITE reaches P-CSCF`](#b-9-09) — IMS · sim, cabled, OTA
- [`No link light`](#b-4-09) — Transport · sim, cabled, OTA
- [`nominal channel edge outside band`](#b-5-28) — Radio · sim, cabled, OTA
- [`No mobile-originated SMS`](#b-9-13) — IMS · sim, cabled, OTA
- [`no NGSetupResponse`](#b-6-05) — OAI gNB · sim, cabled, OTA
- [`no NG Setup with the AMF 2 min after the start`](#b-6-18) — OAI gNB · sim, cabled, OTA
- [`no packets in an open session`](#b-4-02) — Transport · sim, cabled, OTA
- [`no P-CSCF key`](#b-3-09) — Core · sim, cabled, OTA
- [`No PDU sessions to request configured`](#b-7-13) — UE · sim, cabled, OTA
- [`no probe series`](#b-11-28) — Monitoring · sim, cabled, OTA
- [`no reader`](#b-8-05) — SIM and phone · cabled, OTA
- [`NO_REPLY_OR_LOOKUP_ERROR`](#b-4-10) — Transport · sim, cabled, OTA
- [`No selected NTP source`](#b-1-17) — Host · sim, cabled, OTA
- [`No signal`](#b-5-21) — Radio · cabled
- [`No signal at all`](#b-5-20) — Radio · cabled, OTA
- [`no SSB found`](#b-5-22) — Radio · cabled, OTA
- [`no SSB on physical receive path`](#b-5-20) — Radio · cabled, OTA
- [`no SSB raster point fits inside this grid`](#b-6-20) — OAI gNB · sim, cabled, OTA
- [`no SuperSpeed`](#b-5-02) — Radio · cabled, OTA
- [`no telnet listener`](#b-7-07) — UE · sim
- [`NOT FOUND in shared-library listing`](#b-1-18) — Host · sim, cabled, OTA
- [`no tone visible`](#b-5-21) — Radio · cabled
- [`NOT RUN`](#b-1-12) — Host · sim, cabled, OTA
- [`No TUN`](#b-7-14) — UE · sim, cabled, OTA
- [`No UDP reply`](#b-4-10) — Transport · sim, cabled, OTA
- [`No UPF available`](#b-3-12) — Core · sim, cabled, OTA
- [`no User-Agent`](#b-9-17) — IMS · sim, cabled, OTA
- [`no watcher`](#b-9-18) — IMS · sim, cabled, OTA
- [`no welcome message`](#b-9-13) — IMS · sim, cabled, OTA
- [`nrarfcn ... is not on the channel raster for step size 20`](#b-6-19) — OAI gNB · sim, cabled, OTA
- [`NRF Not allowed nf-type[AF]`](#b-9-14) — IMS · sim, cabled, OTA
- [`nrL1_UE_stats-0.log`](#b-7-22) — UE · sim, cabled, OTA
- [`NR only setting disappears or network mode reverts`](#b-8-08) — SIM and phone · cabled, OTA
- [`nsmf-handler.c:628`](#b-3-01) — Core · sim, cabled, OTA

### O

- [`occupancy falls after failed capture`](#b-5-19) — Radio · OTA
- [`old credentials still accepted`](#b-11-35) — Monitoring · sim, cabled, OTA
- [`old endpoint cached after rollout`](#b-3-17) — Core · sim, cabled, OTA
- [`old IMS UPF peer`](#b-9-08) — IMS · sim, cabled, OTA
- [`old warning persists after disable or outage`](#b-9-19) — IMS · sim, cabled, OTA
- [`one site disappears when another joins`](#b-6-11) — OAI gNB · sim, cabled, OTA
- [`one voter missing`](#b-2-17) — Kubernetes · sim, cabled, OTA
- [`Only uplink flows`](#b-4-11) — Transport · sim, cabled, OTA
- [`opening a board kills the gNB`](#b-5-27) — Radio · cabled, OTA
- [`Ops login 401`](#b-11-01) — Monitoring · sim, cabled, OTA
- [`Ops stuck at startup`](#b-11-26) — Monitoring · sim, cabled, OTA
- [`ordinary SMS works`](#b-9-12) — IMS · sim, cabled, OTA
- [`original replicas still zero`](#b-2-12) — Kubernetes · sim, cabled, OTA
- [`O-RU damage or alarms after power change`](#b-5-23) — Radio · cabled, OTA

### P

- [`Package downloads stall`](#b-1-19) — Host · sim, cabled, OTA
- [`Partial apply`](#b-8-09) — SIM and phone · sim, cabled, OTA
- [`Patch does not apply`](#b-1-20) — Host · sim, cabled, OTA
- [`PathLatencyHigh`](#b-11-37) — Monitoring · sim, cabled, OTA
- [`PathLossHigh`](#b-11-38) — Monitoring · sim, cabled, OTA
- [`PCF cannot parse termination-notify reply`](#b-9-15) — IMS · sim, cabled, OTA
- [`PCF refuses call QoS (403)`](#b-3-13) — Core · sim, cabled, OTA
- [`P-CSCF ignores SIGTERM`](#b-9-16) — IMS · sim, cabled, OTA
- [`P-CSCF N5 rejected by SCP`](#b-9-17) — IMS · sim, cabled, OTA
- [`PDCP volume 0`](#b-10-04) — RIC · sim, cabled, OTA
- [`PDSCH is overlapping CORESET`](#b-6-15) — OAI gNB · sim, cabled, OTA
- [`PDUEstAccept absent`](#b-7-15) — UE · sim, cabled, OTA
- [`PDUEstReq absent`](#b-7-15) — UE · sim, cabled, OTA
- [`PDU Session Modify successful then exit`](#b-6-04) — OAI gNB · sim, cabled, OTA
- [`per-flow UL policing absent`](#b-9-20) — IMS · sim, cabled, OTA
- [`period twice expected`](#b-5-08) — Radio · cabled, OTA
- [`Permission denied (publickey)`](#b-1-21) — Host · sim, cabled, OTA
- [`persistent volume claim Pending`](#b-2-05) — Kubernetes · sim, cabled, OTA
- [`PFCP associated absent`](#b-3-14) — Core · sim, cabled, OTA
- [`phone never sends PRACH`](#b-8-13) — SIM and phone · cabled, OTA
- [`Phone re-registers every ~2 min`](#b-8-10) — SIM and phone · cabled, OTA
- [`Phone silent after cell outage`](#b-8-11) — SIM and phone · cabled, OTA
- [`Phone works only with shield-box lid open`](#b-8-12) — SIM and phone · cabled
- [`PHR without an UL HARQ process (Msg3), ignored`](#b-6-14) — OAI gNB · sim, cabled, OTA
- [`ping only works without -I`](#b-7-08) — UE · sim, cabled, OTA
- [`pinned Git object absent`](#b-1-06) — Host · sim, cabled, OTA
- [`Placeholder slice 0x111111`](#b-3-15) — Core · sim, cabled, OTA
- [`Pod DNS fails across nodes`](#b-2-16) — Kubernetes · sim, cabled, OTA
- [`pod network overlaps underlay`](#b-2-02) — Kubernetes · sim, cabled, OTA
- [`point A ... not representable`](#b-6-20) — OAI gNB · sim, cabled, OTA
- [`Private configuration already tracked`](#b-1-22) — Host · sim, cabled, OTA
- [`ptp4l never reaches SLAVE`](#b-5-24) — Radio · cabled, OTA
- [`pws_file unknown`](#b-9-18) — IMS · sim, cabled, OTA

### Q

- [`QoS flow not found`](#b-6-21) — OAI gNB · sim, cabled, OTA
- [`queued but undelivered`](#b-11-05) — Monitoring · sim, cabled, OTA
- [`quiet notch treated as a candidate`](#b-5-10) — Radio · cabled, OTA
- [`quiet survey outside supported tuning range`](#b-5-06) — Radio · cabled, OTA
- [`Quorum, leader or cluster-ID check fails`](#b-2-17) — Kubernetes · sim, cabled, OTA

### R

- [`RadioOverruns`](#b-11-39) — Monitoring · cabled, OTA
- [`RA fails after saturation`](#b-7-18) — UE · sim
- [`random access fails after Msg3`](#b-7-12) — UE · sim, cabled, OTA
- [`RAN_IF empty`](#b-1-10) — Host · sim, cabled, OTA
- [`reactivation failed`](#b-3-02) — Core · sim, cabled, OTA
- [`Received NR_RRCSetup`](#b-7-16) — UE · sim, cabled, OTA
- [`Received RRCSetupComplete`](#b-7-16) — UE · sim, cabled, OTA
- [`Received SCTP SHUTDOWN EVENT`](#b-6-02) — OAI gNB · sim, cabled, OTA
- [`Received Time doesn't correspond to the time we think it is`](#b-5-25) — Radio · cabled, OTA
- [`re-establishment disabled, falling back to RRC setup`](#b-6-07) — OAI gNB · sim, cabled, OTA
- [`Registration accepted`](#b-3-16) — Core · sim, cabled, OTA
- [`registration but no session`](#b-7-13) — UE · sim, cabled, OTA
- [`Registration complete`](#b-7-16) — UE · sim, cabled, OTA
- [`Registration complete but not stable`](#b-3-17) — Core · sim, cabled, OTA
- [`RegistrationFailures`](#b-11-40) — Monitoring · sim, cabled, OTA
- [`Registration Reject`](#b-7-17) — UE · sim, cabled, OTA
- [`registration remains UNPROVED`](#b-9-03) — IMS · sim
- [`registrations absent after proxy restart`](#b-9-16) — IMS · sim, cabled, OTA
- [`rejected credential`](#b-8-04) — SIM and phone · sim, cabled, OTA
- [`Release response unencodable`](#b-6-22) — OAI gNB · sim, cabled, OTA
- [`RemoteWorkerDown (NotReady)`](#b-11-41) — Monitoring · sim, cabled, OTA
- [`RemoteWorkerDown (PeerMissing)`](#b-11-42) — Monitoring · sim, cabled, OTA
- [`RemoteWorkerDown (WireGuard)`](#b-11-43) — Monitoring · sim, cabled, OTA
- [`Rendered directory missing`](#b-1-23) — Host · sim, cabled, OTA
- [`rendered profile still contains a template field`](#b-1-23) — Host · sim, cabled, OTA
- [`repeated gnb_N.log files`](#b-6-12) — OAI gNB · sim, cabled, OTA
- [`replica rebuild stalls`](#b-2-18) — Kubernetes · sim, cabled, OTA
- [`replies vanish on return path`](#b-4-11) — Transport · sim, cabled, OTA
- [`restored/restarted loop`](#b-3-12) — Core · sim, cabled, OTA
- [`Restore timeout`](#b-11-44) — Monitoring · sim, cabled, OTA
- [`retry count unknown`](#b-8-02) — SIM and phone · cabled, OTA
- [`RicRestarting`](#b-11-45) — Monitoring · sim, cabled, OTA
- [`rms jumps`](#b-5-24) — Radio · cabled, OTA
- [`Rollout ready but old queries`](#b-11-46) — Monitoring · sim, cabled, OTA
- [`route goes via gateway instead of directly to AMF`](#b-4-09) — Transport · sim, cabled, OTA
- [`RRCSetup without registration`](#b-7-17) — UE · sim, cabled, OTA
- [`RRU.PrbTotUl absent`](#b-10-13) — RIC · sim, cabled, OTA
- [`RTP/RTCP time-out`](#b-9-05) — IMS · sim, cabled, OTA
- [`RTP (well-formed) count missing or zero`](#b-9-04) — IMS · sim, cabled, OTA
- [`rt_tables missing`](#b-4-14) — Transport · sim, cabled, OTA
- [`RU 0 RF started`](#b-6-23) — OAI gNB · cabled, OTA
- [`rx counters near 0, all PUSCH/PRACH 0`](#b-5-29) — Radio · cabled, OTA

### S

- [`SchedulerStalled`](#b-11-47) — Monitoring · cabled, OTA
- [`SCTP association never completes`](#b-4-12) — Transport · sim, cabled, OTA
- [`SCTP module missing`](#b-10-06) — RIC · sim, cabled, OTA
- [`SCTP passes but NG Setup fails`](#b-3-18) — Core · sim, cabled, OTA
- [`SCTP to AMF never comes up`](#b-4-12) — Transport · sim, cabled, OTA
- [`SDAP layer is enabled`](#b-6-24) — OAI gNB · sim, cabled, OTA
- [`second direction breaks the link`](#b-5-09) — Radio · cabled
- [`Second UE fails`](#b-7-18) — UE · sim
- [`second UE session rejects selected slice`](#b-3-15) — Core · sim, cabled, OTA
- [`sees other 5G but not this cell`](#b-8-07) — SIM and phone · cabled, OTA
- [`sent forever`](#b-9-02) — IMS · sim, cabled, OTA
- [`Service Request every 10 s`](#b-3-02) — Core · sim, cabled, OTA
- [`session rejected after restart`](#b-3-16) — Core · sim, cabled, OTA
- [`sessions time out`](#b-3-14) — Core · sim, cabled, OTA
- [`Session up but no traffic`](#b-3-19) — Core · sim, cabled, OTA
- [`Set RX0 bandwidth 0`](#b-7-01) — UE · cabled, OTA
- [`Set TX0 bandwidth 0`](#b-7-01) — UE · cabled, OTA
- [`SIB1 decoded`](#b-7-19) — UE · sim, cabled, OTA
- [`SIB1 repeatedly NACKs`](#b-7-05) — UE · sim, cabled, OTA
- [`SIB8 encoded but receiver silent`](#b-9-19) — IMS · sim, cabled, OTA
- [`silent PRACH`](#b-7-11) — UE · sim, cabled, OTA
- [`simultaneous RA fails`](#b-7-18) — UE · sim
- [`SiteCpuThrottled`](#b-11-48) — Monitoring · cabled, OTA
- [`SiteDiskLow`](#b-11-49) — Monitoring · sim, cabled, OTA
- [`SiteLogShippingFailing`](#b-11-50) — Monitoring · sim, cabled, OTA
- [`SiteRebooted`](#b-11-51) — Monitoring · sim, cabled, OTA
- [`SiteUnreachable`](#b-11-52) — Monitoring · sim, cabled, OTA
- [`small packets pass`](#b-4-07) — Transport · sim, cabled, OTA
- [`smartcard import missing`](#b-8-05) — SIM and phone · cabled, OTA
- [`smf.config.subnetList/mtu ignored`](#b-3-09) — Core · sim, cabled, OTA
- [`SMF listener missing`](#b-3-10) — Core · sim, cabled, OTA
- [`Socket bind fails on tunnel address`](#b-4-13) — Transport · sim, cabled, OTA
- [`source counts changed`](#b-11-27) — Monitoring · sim, cabled, OTA
- [`spurs grow with gain`](#b-5-07) — Radio · cabled, OTA
- [`SSB extends beyond buffer boundary`](#b-7-20) — UE · sim, cabled, OTA
- [`SSB SCS shown as -`](#b-5-04) — Radio · sim, cabled, OTA
- [`SSB stops`](#b-6-12) — OAI gNB · sim, cabled, OTA
- [`stale build.ninja`](#b-1-04) — Host · sim, cabled, OTA
- [`Stale remote command or build has no work after an edit`](#b-1-24) — Host · sim, cabled, OTA
- [`StationBuildMismatch`](#b-11-53) — Monitoring · cabled, OTA
- [`STOP: a supplementary-uplink band carries no SSB`](#b-6-25) — OAI gNB · sim, cabled, OTA
- [`STOP: n… has no … kHz SSB entry`](#b-6-26) — OAI gNB · sim, cabled, OTA
- [`STOP: ... nr_common.c not found`](#b-6-26) — OAI gNB · sim, cabled, OTA
- [`STOP reports that the destination exists`](#b-1-11) — Host · sim, cabled, OTA
- [`strong RX with poor decoding`](#b-5-12) — Radio · cabled, OTA
- [`strong signal and low MCS`](#b-5-15) — Radio · cabled, OTA
- [`Successfully subscribed to RAN_FUNC_ID 2`](#b-10-13) — RIC · sim, cabled, OTA
- [`suspected compromised host`](#b-1-14) — Host · sim, cabled, OTA
- [`swap still enabled`](#b-2-15) — Kubernetes · sim, cabled, OTA
- [`sync failure`](#b-8-04) — SIM and phone · sim, cabled, OTA
- [`synthetic subscriber already exists`](#b-3-04) — Core · sim

### T

- [`T3510`](#b-3-12) — Core · sim, cabled, OTA
- [`Targets changed but Grafana did not`](#b-11-25) — Monitoring · sim, cabled, OTA
- [`TASK_NGAP … segfault at 8`](#b-6-27) — OAI gNB · sim, cabled, OTA
- [`TDD overruns`](#b-5-01) — Radio · cabled, OTA
- [`TDD pattern ... slots do not add up`](#b-6-09) — OAI gNB · sim, cabled, OTA
- [`television driver claims SDR`](#b-5-18) — Radio · cabled, OTA
- [`Test server reachable before UE attach`](#b-11-54) — Monitoring · sim, cabled, OTA
- [`then loses service`](#b-8-10) — SIM and phone · cabled, OTA
- [`Timestamp error: Requested timestamp … is in the past`](#b-6-28) — OAI gNB · cabled, OTA
- [`tone in wrong bin`](#b-5-21) — Radio · cabled
- [`Trying to connect to 127.0.0.1:4043`](#b-6-10) — OAI gNB · sim
- [`TUN in wrong pool`](#b-7-14) — UE · sim, cabled, OTA
- [`TunnelFallbackNotReady`](#b-11-55) — Monitoring · cabled, OTA
- [`TunnelFallbackStopped`](#b-11-56) — Monitoring · cabled, OTA
- [`tunnel-only panel empty on LAN`](#b-11-46) — Monitoring · sim, cabled, OTA
- [`TunnelOnTcpFallback`](#b-11-57) — Monitoring · cabled, OTA
- [`Tunnel up, nothing routed`](#b-4-14) — Transport · sim, cabled, OTA

### U

- [`UE binary was never built`](#b-7-23) — UE · sim
- [`UE counters read 0`](#b-11-29) — Monitoring · sim, cabled, OTA
- [`UE loses sync`](#b-6-16) — OAI gNB · sim, cabled, OTA
- [`UE retune stalls stream`](#b-7-21) — UE · cabled, OTA
- [`UE statistics file cannot be written`](#b-7-22) — UE · sim, cabled, OTA
- [`UL GTP-U still QFI 1`](#b-9-20) — IMS · sim, cabled, OTA
- [`Unable to resolve host`](#b-1-25) — Host · sim, cabled, OTA
- [`Unequal per-port counters`](#b-5-26) — Radio · cabled, OTA
- [`UNEXPECTED_REPLY`](#b-4-10) — Transport · sim, cabled, OTA
- [`Unhandled optional IE`](#b-6-22) — OAI gNB · sim, cabled, OTA
- [`Unsupported distribution`](#b-1-26) — Host · sim, cabled, OTA
- [`unsupported OS`](#b-1-26) — Host · sim, cabled, OTA
- [`unusable content`](#b-9-18) — IMS · sim, cabled, OTA
- [`USB disconnect`](#b-5-27) — Radio · cabled, OTA

### V

- [`version query times out`](#b-5-05) — Radio · cabled, OTA
- [`voice works but initial video rejected`](#b-9-11) — IMS · sim, cabled, OTA
- [`Volume has one live replica`](#b-2-18) — Kubernetes · sim, cabled, OTA

### W

- [`waiting for a SIM`](#b-7-23) — UE · sim
- [`writeStream error`](#b-5-21) — Radio · cabled
- [`wrong ADM`](#b-8-02) — SIM and phone · cabled, OTA
- [`Wrong band after render`](#b-6-29) — OAI gNB · sim, cabled, OTA
- [`Wrong frequency after measurement`](#b-5-28) — Radio · sim, cabled, OTA
- [`Wrong interface after restart`](#b-4-15) — Transport · sim, cabled, OTA
- [`wrong liboai_device.so backend`](#b-1-18) — Host · sim, cabled, OTA
- [`wrong MNC length`](#b-6-29) — OAI gNB · sim, cabled, OTA
- [`wrong private identity`](#b-11-44) — Monitoring · sim, cabled, OTA
- [`wrong site label`](#b-11-08) — Monitoring · sim, cabled, OTA
- [`wrong subscriber input path`](#b-3-11) — Core · sim, cabled, OTA

### X

- [`xApp exits with no nodes`](#b-10-02) — RIC · sim, cabled, OTA
- [`Xiaomi never sends PRACH`](#b-8-13) — SIM and phone · cabled, OTA

### Y

- [`yaml-cpp build errors`](#b-7-24) — UE · sim

### Z

- [`Zero RX counters`](#b-5-29) — Radio · cabled, OTA

## B.13 Sources

- Chapters 0–12, especially the fault gates in [Chapter 12](12-operations-monitoring-and-troubleshooting.md), [Appendix A](appendix-a-patch-series.md).
- Launcher and watchdog markers in [`ran/scripts/5g-up.sh`](../ran/scripts/5g-up.sh) and [`ran/scripts/5g-down.sh`](../ran/scripts/5g-down.sh). The Msg3 diagnostic is in the [PHR parser patch](../ran/oai/patches/gnb-msg3-phr-loop.patch).
- The OAI checkout contains `radio/rfsimulator/README.md`, `common/utils/nr/nr_common.c` and `doc/ORAN_FHI7.2_Tutorial.md`. See [§6.16](06-physical-gnb-on-any-sdr.md#616-o-ran-72x-fronthaul-radios-o-ru) for the pinned tutorial and physical setup.

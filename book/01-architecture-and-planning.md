# Chapter 1 — What you are building, and planning it

```bash
# on every machine used for this chapter
source ~/lab.env      # every terminal, every host, every chapter
```

**At the end of this chapter:** you will have a design you can explain, an address and identity plan, a deployment choice and an equipment list. You will know which event must happen before a phone can send its first packet, and where a failure belongs. The book's default is option B: one core server and a separate radio host on an isolated **LAN (Local Area Network)**, the network inside the lab.

**Time needed:** reserve one day for the first design review and equipment inventory. Treat this as a planning allowance, not a measured completion time. Procurement, site access and written spectrum authorisation can take longer than configuration. Section 1.9 gives a staged time and budget plan.

**Hardware needed:** a **workstation**, the administration computer, for inspecting the kit and recording the plan. Have proposed core-server and radio-host specifications, router address reservations, radio and antenna specifications, and the intended phone models available. This chapter's commands need no **SDR (software-defined radio)** connection. An SDR converts between software-generated digital samples and radio signals. They need no **root**, the system administrator account, and no running mobile core.

**Depends on:** [Chapter 0](00-before-you-begin.md), including its kit, variable-file, safety and evidence rules. Hardware-specific serials and frequencies remain unresolved until their discovery chapters. Do not turn on a transmitter to answer an architectural question.

**Test modes.** A **test mode** selects the link between the **gNB (next-generation Node B)**, the base station, and **UE (User Equipment)**, the subscriber device. **Simulated** means software substitutes for that link. **Conducted** means signals pass through protected cables, or through coupling antennas inside a screened phone enclosure. **OTA (over the air)** means intentionally radiating through antennas. **RF (radio frequency)** means the physical signal. **FDD (Frequency Division Duplex)** separates uplink and downlink frequencies; **TDD (Time Division Duplex)** separates their times. Our band n1 cell is FDD. The n78 reference is TDD. Sections 1.8.6 and 1.8.7 develop both decisions.

**OAI (OpenAirInterface)** is the radio implementation. **UERANSIM** supplies a simulated base station and subscriber for core tests without a physical radio layer. **SDR (software-defined radio)** is programmable radio hardware. **PHY (physical layer)** generates and decodes the waveform. A **gain** raises a signal level; **attenuation** lowers it; **backoff** reduces digital transmit amplitude. The cabled variables are deliberately unset until the human measures a protected chain in section 1.8.7. UERANSIM variables are defined in section 3.7.3. We have not run a cabled test in our lab.

Table 1-1: Test modes. Commands are the explicit differences to apply later, after the named chapter's gates.

| Mode | What you need | What changes in the commands (flags, gains, config file) | Proves | Does not prove |
|---|---|---|---|---|
| Simulated | Core and Linux compute; OAI or UERANSIM; no radio | OAI gNB/UE add `--rfsim`; gNB adds `'--rfsimulator.[0].serveraddr' server`, UE uses `127.0.0.1`; test IDs are `$RFSIM_GNB_ID` / `$RFSIM_NR_CELL_ID`. UERANSIM instead uses `helm install "$UERANSIM_RELEASE" "$KIT/cloud/ueransim/chart"` with section 3.7.3's generated inputs. | Core registration and packet sessions; OAI additionally processes radio samples. | RF, real-time streaming, enclosure isolation or a commercial phone. |
| Cabled / conducted | Two SDRs or a screened phone, protected paths in both directions | Remove `--rfsim` and all simulator-address flags; on this bladeRF backend select gNB `'--RUs.[0].sdr_addrs' "*:serial=$SDR_SERIAL"` and UE `--usrp-args "*:serial=$UE_SDR_SERIAL"`; calibrated `$CABLED_TX_ATT`, `$CABLED_RX_GAIN`, `$CABLED_UE_TX_GAIN`, `$CABLED_UE_RX_GAIN` replace OTA gains. | Real PHY, driver, sample transfer and timing in the connected path. | Site coverage, external interference or handset behaviour beyond the tested device. |
| Over the air | Written site authority, surveyed spectrum and suitable antenna/filter chain | Keep hardware selection; use Chapter 6's `5g-up --tx-att "$TX_ATT" --rxgain "$RX_GAIN" --backoff "$TX_BACKOFF_DB"`. The authorised gains and antenna chain replace cabled settings. | Actual radio link and coverage under measured conditions. | Universal performance, another band or another duplex mode. |

## 1.1 A mobile network, from the phone outwards

**What we are doing.** We are assigning a purpose to each part of the system before choosing machines. A **mobile network** connects devices over radio, identifies and authenticates subscribers, establishes packet services, and keeps track of where a device can be reached. A **subscriber** is an identity with permission to use those services. The handset, the subscriber identity and the radio channel are different things. A working handset can carry a misconfigured card; a correctly provisioned subscriber can be outside coverage.

**5G (fifth-generation mobile networking)** is the mobile generation built here. **NR (New Radio)** is its radio technology. A **UE (User Equipment)** is a subscriber device: a phone, tablet or software implementation. A **cell** is the radio coverage and broadcast identity offered by a base station. The word does not imply a particular circular area. Reflections, antenna patterns, interference and receiver sensitivity all affect who can use it.

The **RAN (Radio Access Network)** handles the phone's radio connection and the timed work of sending and receiving its data. The **core network**, called the **5GC (5G Core)** here, handles access, subscriber authentication, session establishment, policy and packet forwarding towards data services. The RAN is not a Wi-Fi access point in front of a generic router. It exchanges mobile-specific signalling with the core and establishes per-device packet tunnels. A **tunnel** carries one packet inside another so that the transport network can deliver it between tunnel endpoints.

**Why.** Separating those jobs explains why a phone may see a cell but fail to register, register but lack data, or browse successfully while calls fail. Each result proves a different set of functions. The network icon is not a universal gate. The book checks broadcasting, radio access, registration, packet service, multimedia registration and calls separately.

### 1.1.1 Standalone and Non-Standalone

**SA (Standalone)** means an NR access network connected to a 5G core. This book builds that path. **NSA (Non-Standalone)** is a deployment in which 5G radio depends on another radio/core arrangement, commonly a 4G anchor for control. **4G (fourth-generation mobile networking)** and **LTE (Long Term Evolution)** name the preceding generation and its radio technology. You do not build an LTE anchor or a 4G packet core as a hidden prerequisite here.

The distinction matters when buying a phone. A handset advertised as “5G” may support NR data only through particular operator combinations or may have SA disabled by its **firmware**, the software supplied for the device's internal operation. A **modem** implements the mobile communication functions. Its **band** list, the frequency ranges it supports, its SA support, its software region and the subscriber profile all matter. A **SIM (Subscriber Identity Module)** holds the subscriber identity and authentication material. The later handset chapter uses verified models and settings; the word “5G” on a retail box is not sufficient evidence.

A **gNB (next-generation Node B)** is the 5G base station. **OAI (OpenAirInterface)** supplies the gNB and the optional software UE used in this book. **Open5GS** supplies the 5G core implementation, pinned here to version 2.7.5. These are separate projects, communicating through specified interfaces. Running both from open source does not remove the need to check their expectations at those interfaces.

### 1.1.2 Central, distributed and radio units

In Open RAN a gNB is commonly described as a **CU (Central Unit)**, **DU (Distributed Unit)** and **RU (Radio Unit)**. 3GPP TS 38.401 defines the first two and the F1 interface between them; the RU comes from the lower-layer split of section 1.1.3, which O-RAN specifies as 7.2x. The CU handles higher radio protocols and connection control. The DU handles lower radio protocols and time-sensitive scheduling and processing. The RU handles radio-facing work and RF conversion. **RF (radio frequency)** refers to the electromagnetic signal used by the air link. These are logical divisions. They need not be three separate boxes in a first lab build.

The CU can itself have a control part, **CU-CP (Central Unit Control Plane)**, and a user-data part, **CU-UP (Central Unit User Plane)**. The **control plane** carries instructions and state changes: attach, authenticate, establish a bearer, release a flow. The **user plane** carries the subscriber's application packets. A **bearer** is a configured transport relationship for carrying a class of radio traffic. CU separation helps larger networks place control and high-volume packet processing differently; it is not an extra pair of servers required by this chapter.

In our first physical setup, one OAI process arrangement on the RAN host supplies the baseband functions and a USB SDR supplies the radio hardware. **Baseband** is the digital representation and processing of the signal before or after conversion to radio frequency. **USB (Universal Serial Bus)** is the local peripheral link carrying samples and device control. We do not initially deploy a networked O-RAN RU.

### 1.1.3 Functional splits: what crosses the cable?

A **functional split** locates the boundary between two processing units. 3GPP TR 38.801 lists eight options across the whole stack. Option 2, between PDCP and RLC, is the **higher-layer split**: the CU–DU boundary carried by F1. Options 6 to 8, including O-RAN's 7.2x, are **lower-layer splits** between the DU and the RU. **Split 8** places the boundary at the time-domain samples, so the whole physical layer, lower PHY included, sits above it. Commercial networks carry split 8 over **CPRI (Common Public Radio Interface)** fibre between a baseband unit and a remote radio head. That is the useful description of this book's host-plus-SDR arrangement: digital **I/Q (in-phase and quadrature)** samples cross the host/radio boundary, and RF conversion happens on the radio side. The SDR's own FPGA and driver perform hardware-specific work too. **FPGA (field-programmable gate array)** means programmable digital logic. “Split 8” here explains the processing boundary; it does not claim the bladeRF USB protocol is a standard interoperable fronthaul interface.

**Fronthaul** is the transport between distributed baseband work and a radio unit. **O-RAN 7.2x** is a different functional split within the physical layer, placing selected lower physical processing in the RU and higher physical processing in the DU. Its fronthaul carries frequency-domain radio data and associated control, rather than simply exposing this book's USB sample stream. **Frequency domain** describes a signal by its frequency components. The exact processing allocation, compression and timing depend on the RU category and implementation. Buying an O-RAN RU therefore changes timing, networking, synchronisation and software integration requirements; it is not a drop-in USB-radio upgrade.

An **O-RU (O-RAN Radio Unit)** is that radio-side unit; an **O-DU (O-RAN Distributed Unit)** supplies the distributed processing on the other side. OAI's `fhi_72` library connects the O-DU to a compatible split-7.2x O-RU. Treat it as a third radio choice alongside bladeRF-class and USRP-class split-8 SDRs. Section 1.8.9 budgets its timing and transport prerequisites; [section 6.16](06-physical-gnb-on-any-sdr.md#616-o-ran-72x-fronthaul-radios-o-ru) owns the procedure. We have never run a physical 7.2x O-RU. The n77 reference converted to an RF-simulator twin reached the radio-connection setup message on loopback; that result exercised neither the fronthaul nor the O-RU.


**Open RAN** is the broader idea of opening radio-network implementation and interfaces so components and software can be developed and combined beyond one vertically integrated supplier. **O-RAN** is the specification and architecture work that adds particular open interfaces, management and intelligent-control concepts. The names are related but not synonymous with “any open-source gNB”. This book uses an open-source RAN and adds an O-RAN-style E2 controller layer; it does not claim that every interface in the first lab is an O-RAN fronthaul interface.

A **RIC (RAN Intelligent Controller)** hosts applications that observe, and where supported control, radio behaviour. The **near-RT RIC (near-real-time RAN Intelligent Controller)** works on a timescale above the immediate physical scheduling loop. **E2** is its interface to an **E2 node**, a RAN component with an E2 agent. An **xApp** is an application using the near-RT RIC to consume measurements or request supported controls. Chapter 10 first treats telemetry as the acceptance target; adding a controller does not remove the gNB's responsibility to meet radio deadlines.

The diagram previews two core roles defined fully in section 1.3: **AMF (Access and Mobility Management Function)** manages access and mobility, while **UPF (User Plane Function)** forwards subscriber packets. **N2** is the gNB/AMF control relationship; **N3** is the gNB/UPF user-packet relationship. Section 1.2 explains their protocols. A **Service address** is a stable Kubernetes entry point, separate from the server's own address. **Kubernetes** is the container-workload manager used on that server. **IMS (IP Multimedia Subsystem)** supplies the call and message services developed in section 1.5.

![Figure 1-1: The default lab and its real interfaces](images/diagrams/ch01-overall-architecture.svg)

*Figure 1-1: A separate RAN host reaches the AMF, the two UPFs and the near-RT RIC through reserved lab addresses. Service addresses are different from the core server's own address. The diagram uses lab.env defaults.*

The practical lesson is to label both the function and the machine. “AMF is on the core server” describes placement. “The gNB reaches AMF N2 at `$AMF_N2_IP`” describes connectivity. “The pod behind that address changed” describes runtime state. Those statements can all be true at once and require different checks.

### 1.1.4 Where the CU, DU and RU run in this build

**What we are doing.** We are pinning each O-RAN unit to a real process, configuration block and machine in this kit, so that “the DU” or “the RU” always names something you can inspect. **Lower PHY** is the radio-facing part of the physical layer. It converts between frequency-domain symbols and time-domain samples, with an inverse **FFT (Fast Fourier Transform)** on transmit and an FFT on receive, the core step of **OFDM (Orthogonal Frequency Division Multiplexing)**, the NR waveform, and keeps the sample timing. **Upper PHY** is the rest of the physical layer: channel coding, modulation and mapping data onto radio resources. A **monolithic gNB** runs the CU and DU functions in one process, with no network interface between them. **F1** is the standard interface between a CU and a DU. **F1AP (F1 Application Protocol)** is its control protocol. **E1** is the interface between a CU-CP and a CU-UP.

**Why.** CU, DU and RU name functions, not boxes. In this build one program performs nearly all of them. A report that “the DU stopped” therefore means that `nr-softmodem` stopped, and the cell, N2, N3 and E2 stopped with it. Knowing the mapping tells you what one restart affects and where to look first. One naming caution: in pure split-8 terms the lower PHY belongs to the host's baseband and the radio unit is RF hardware alone. OAI calls its host-side lower PHY an "RU" (the `RUs` block), and this book follows OAI's naming. Table 1-2's "RU, software part" therefore means OAI's lower-PHY code, not a function of the SDR.

Figure 1-2 and Table 1-2 show the placement for the book's default build:

- **CU and DU.** Both run inside one OAI `nr-softmodem` process on the RAN host. The pinned OAI tree's `doc/F1AP/F1-design.md` explains that the F1 code is always compiled in. In a monolithic gNB, the RRC and the MAC exchange the same F1 messages as direct function calls, without encoding them or opening a socket. The gNB file records this choice in its `MACRLCs` block. `tr_n_preference = "local_RRC"` says the MAC's northern peer, the RRC, is in the same process. `tr_s_preference = "local_L1"` says its southern peer, the physical layer, is local too. A DU-only file says `tr_n_preference = "f1"` instead. `doc/E1AP/E1-design.md` describes the same arrangement for E1: CU-CP and CU-UP messages are function calls unless the CU-UP runs separately.
- **RU.** The RU has two parts. Its software part is OAI's RU code in the same process, configured by the `RUs` block. `local_rf = "yes"` means the radio is attached to this host. This code performs lower PHY on the host's processor. Its hardware part is the SDR board and the RF chain. The board converts samples to and from radio frequency; the filters, amplifiers and antenna carry the signal. The USB cable between the two parts is section 1.1.3's split-8 boundary.
- **Simulated mode.** The RF simulator replaces the SDR, cables and air. The UE and gNB exchange samples over TCP port 4043. The CU, DU and RU software stay the same. That is why simulation is a fair rehearsal of everything above the samples, and no evidence at all about the radio hardware.
- **E2 agent.** When OAI is built with `E2_AGENT=ON` (Chapter 10), the agent is linked into the same `nr-softmodem`. The whole monolithic gNB is therefore one E2 node. Its `e2_agent` block names the RIC's address.
- **Near-RT RIC.** FlexRIC runs on the core server's Kubernetes cluster in namespace `ric`, at `$RIC_E2_IP` on SCTP port 36421. Its xApps run beside it in the same pod. Chapter 10 deploys it.
- **5G core.** Open5GS is not part of the O-RAN architecture. It runs on the core server in namespace `open5gs`. The CU reaches the AMF over N2 and the UPF over N3.
- **Not deployed.** This build has no **SMO (Service Management and Orchestration)**, **non-RT RIC (non-real-time RAN Intelligent Controller)**, **O1** management interface or **A1** policy interface. Section 10.1.1 explains them. Chapter 12's monitoring stack watches the network, but it does not speak O1 and cannot send A1 policy.

![Figure 1-2: Where the CU, DU, RU and RIC run in this build](images/diagrams/ch01-oran-units-in-our-build.svg)

*Figure 1-2: One nr-softmodem process holds the CU, the DU and the RU software. The SDR and RF chain complete the RU. F1 and E1 stay inside the process. The core and the near-RT RIC run on the core server.*

Table 1-2: Where each O-RAN unit and interface runs in this build.

| Unit or interface | What it does | Where it runs here | How to see it |
|---|---|---|---|
| CU-CP | RRC; NGAP towards the AMF | Inside `nr-softmodem` on the RAN host | The N2 association to `$AMF_N2_IP`, SCTP port 38412 |
| CU-UP | SDAP and PDCP; GTP-U towards the UPF | Inside the same process | N3 packets to `$UPF_N3_IP`, UDP port 2152 |
| E1 (CU-CP to CU-UP) | Sets up bearers between the two CU halves | Function calls inside the process | No separate `nr-cuup` process exists |
| F1 (CU to DU) | Carries RRC messages and user data between CU and DU | Function calls inside the process | `MACRLCs` block: `tr_n_preference = "local_RRC"`; nothing listens on SCTP port 38472 |
| DU | RLC; MAC and scheduler; upper PHY | Inside the same process | `MACRLCs` and `L1s` blocks; `tr_s_preference = "local_L1"` |
| RU, software part | Lower PHY: IFFT/FFT, OFDM symbols, sample timing | Inside the same process, on the host processor | `RUs` block: `local_rf = "yes"` |
| RU, hardware part | Sample conversion, RF, filtering, amplification, antenna | SDR board on USB, plus the RF chain | `bladeRF-cli -p`, or the family tool in Chapter 6 |
| Fronthaul | Carries samples between the RU's two parts | USB cable (split 8); TCP port 4043 in simulation | Not O-RAN Open Fronthaul; that needs a 7.2x O-RU (section 6.16) |
| E2 node and agent | Offers measurements and controls to the RIC | Linked into `nr-softmodem` when built with `E2_AGENT=ON` | `e2_agent` block |
| Near-RT RIC and xApps | Accepts E2 setup; relays subscriptions and reports | Core server, namespace `ric`, `$RIC_E2_IP` SCTP port 36421 | `kubectl -n ric get pods` (Chapter 10) |
| SMO, non-RT RIC, O1, A1 | Lifecycle management and long-term policy | Not deployed | — |
| 5G core (not O-RAN) | AMF, SMF, UPF and the other core functions | Core server, namespace `open5gs` | `kubectl -n open5gs get pods` (Chapter 3) |

**See it yourself.** These read-only checks work later in the book. Do them when you reach the named chapter.

1. After section 2.5 has rendered your site, read the split settings in the generated gNB file:

   ```bash
   # on the core server, after section 2.5
   source ~/lab.env
   grep -E 'tr_s_preference|tr_n_preference|local_rf|near_ric_ip_addr' "$GNB_CONF"
   ```

   You should see:

   ```text
     tr_s_preference             = "local_L1";
     tr_n_preference             = "local_RRC";
     tr_n_preference       = "local_mac";
     local_rf       = "yes"
     near_ric_ip_addr = "127.0.0.1";
   ```

   The first two lines are the `MACRLCs` block: no F1 socket, so the CU and DU share the process. The third is the `L1s` block: the physical layer's northern peer is the local MAC. The fourth is the `RUs` block. The last is the base file's E2 placeholder; Chapter 10 writes the RIC's address into a copy.

2. While Chapter 4's simulated gNB runs, count the processes and their signalling associations:

   ```bash
   # on the RAN host, observer terminal, while the section 4.8 gNB runs
   pgrep -ax nr-softmodem
   sudo ss --sctp -anp | grep -E ':38412|:38472' || true
   ```

   You should see one `nr-softmodem` row. The second command should show an association to `$AMF_N2_IP` port 38412 whose process field names `nr-softmodem`, and nothing on port 38472. OAI's F1-C port is 38472 (`F1AP_PORT_NUMBER` in `openair2/F1AP/f1ap_default_values.h`). Its absence confirms that F1 never left the process.

**Splitting the CU and DU.** The same software can run the CU and DU as separate processes. The pinned tree's `doc/F1AP/F1-design.md`, section “How to run”, starts one `nr-softmodem` with `ci-scripts/conf_files/gnb-cu.sa.band78.106prb.conf` as the CU. It starts a second with `ci-scripts/conf_files/gnb-du.sa.band78.106prb.rfsim.conf --rfsim` as the DU. F1-C then runs over SCTP port 38472 and F1-U over GTP-U. `doc/E1AP/E1-design.md` splits the CU further: the CU-UP runs as its own `nr-cuup` executable. To use either with this core, change the files' AMF address, PLMN, tracking area and slice to the lab values, as section 4.6 does for the monolithic file.

> **Not verified in our lab:** We have not run an F1 or E1 split. After Chapter 4, confirm F1 Setup in both the CU and DU logs, then repeat Chapter 4's registration and ping gates.

> **With an AI agent.** Ask for a read-only mapping of your own host, not a redesign.
>
> ```text
> Map the CU, DU and RU functions to processes and configuration blocks on
> this RAN host. Read only $GNB_CONF and the output of pgrep -ax nr-softmodem.
> Quote the MACRLCs, L1s, RUs and e2_agent lines you rely on. Do not start,
> stop or restart a modem, and do not edit any configuration file.
> ```
>
> Check its quoted lines against step 1 above yourself. An agent that reports a “DU process” separate from `nr-softmodem` in this build has misread the configuration.

## 1.2 Planes, reference points and protocol stacks

**What we are doing.** We are learning the names written on the arrows in Figure 1-1. A **reference point** is a named relationship between network functions. A **protocol** defines messages and rules used by communicating peers. A **port** identifies a transport endpoint within an IP address. It is not an RF frequency or a physical socket on a board.

**IP (Internet Protocol)** addresses packets across networks. **UDP (User Datagram Protocol)** carries independent datagrams without establishing a reliable byte stream. **TCP (Transmission Control Protocol)** supplies a reliable ordered byte stream. **SCTP (Stream Control Transmission Protocol)** supplies reliable message transport with associations and multiple streams. An **association** is SCTP's relationship between communicating endpoints. A firewall that allows TCP and UDP does not therefore allow SCTP.

**Why.** A reachable server address says little about a particular service. The wrong transport, an unreachable advertised address or a return-path error can break the network even when ordinary shell access works. Knowing which protocol crosses which boundary makes captures and firewall rules meaningful. It also prevents opening every port in response to one failed association.

### 1.2.1 The named interfaces

**Uu** is the air interface between UE and gNB. It carries radio control and user data on a configured channel. It is not an Ethernet cable and does not use a LAN port number. **N1** is the logical UE-to-AMF signalling relationship. Its **NAS (Non-Access Stratum)** messages are carried over the radio and forwarded by the gNB. There is no direct N1 IP socket from an unregistered phone to the AMF.

**N2** connects the gNB to the AMF for control. **NGAP (Next Generation Application Protocol)** runs over SCTP, using AMF destination port 38412 in this kit. It carries gNB setup, UE context and session-resource procedures, and can transport NAS messages. When the radio program connects to the AMF, it has established a network-side relationship; that alone does not prove that a UE has found the cell.

**N3** connects the gNB to a UPF for user packets. **GTP-U (GPRS Tunnelling Protocol, User Plane)** encapsulates user traffic over UDP port 2152. **GPRS (General Packet Radio Service)** is the historical packet-service name retained in the protocol expansion. The packet inside GTP-U contains the UE's address; the outer IP packet contains the gNB and UPF transport addresses. A **TEID (Tunnel Endpoint Identifier)** identifies a tunnel endpoint within GTP-U. These identities are not interchangeable with the subscriber's IMSI.

**N4** connects SMF and UPF. **PFCP (Packet Forwarding Control Protocol)** uses UDP port 8805 to install and manage packet-handling state. It tells the UPF which packets to identify and what to do with them. A UE's application packets do not travel through the SMF as a consequence. The SMF controls the forwarding function rather than becoming its data path.

**N6** connects the UPF to the chosen data network: an internet-facing path for one service, the IMS environment for another. N6 is a reference point, not one universal application protocol or port. **N5** connects an **AF (Application Function)** to the policy function. In our IMS path, the phone-facing call proxy acts as the AF and asks for call-related policy over N5. The **SBI (Service-Based Interface)** is the service API style used among 5G core control functions. **API (application programming interface)** means a defined programmatic service interface. The core uses **HTTP/2 (Hypertext Transfer Protocol version 2)** for these service exchanges; the kit commonly configures port 7777 internally. That is a deployment choice, not a reason to expose every function to the lab LAN.

E2 connects the gNB's E2 agent to the near-RT RIC. The FlexRIC deployment in this kit exposes SCTP port 36421 at `$RIC_E2_IP`. **FlexRIC** is the RIC implementation taken from the OAI source tree. E2 is neither the core signalling interface N2 nor the RU fronthaul. Losing E2 telemetry should not be treated as evidence that the AMF is unreachable. Chapter 10 checks those paths independently.

The port values are checked in the vendored chart's AMF, SMF and UPF `values.yaml` files and the RIC deployment material. A **chart** is a package of Kubernetes templates; **Helm** is the tool that renders and manages such packages. A **vendored** dependency is copied into the kit so the build does not depend solely on a changing upstream registry. The core chart is 2.3.4; its application version is Open5GS 2.7.5. Chart and application version numbers are different quantities.

### 1.2.2 The radio control stack

A **stack** is a set of protocol layers in which each layer uses the services below it. **RRC (Radio Resource Control)** manages the UE's radio connection with the gNB. RRC configures radio resources and carries some NAS messages, but the gNB does not become the endpoint for NAS authentication. **PDCP (Packet Data Convergence Protocol)** provides functions including sequence handling and security appropriate to its bearer. **RLC (Radio Link Control)** handles radio-link segmentation and reassembly, with retransmission behaviour depending on its mode. **MAC (Medium Access Control)** multiplexes traffic and coordinates access to scheduled radio resources. **PHY (physical layer)** converts information into timed radio symbols and recovers it from received samples.

On the control plane, a NAS message has UE and AMF endpoints. Across Uu it is conveyed inside RRC over the relevant lower radio layers. At the gNB, the RRC part terminates and NAS can be forwarded inside NGAP across N2. That is why a capture on the gNB/core link can reveal registration procedures without containing the complete radio waveform. Conversely, a PHY timing error is not normally visible as an HTTP error in the core.

Some initial radio messages use simplified paths before full bearers exist. Do not read a steady-state stack picture as a literal encoding diagram for every initial access message. The sequence in section 1.4 introduces those stages in order.

### 1.2.3 The user-data stack

The radio user plane adds **SDAP (Service Data Adaptation Protocol)** above PDCP. SDAP maps a **QoS (Quality of Service)** flow to an appropriate **DRB (Data Radio Bearer)**. A **PDU (Protocol Data Unit)** is a message or packet unit at a protocol layer; a **PDU session** is the UE's packet-service association with a selected data network. A QoS flow is a packet treatment class within that session. A DRB is its radio-side transport relationship. A **QFI (QoS Flow Identifier)** labels the flow; a **5QI (5G QoS Identifier)** identifies a standardised QoS characteristic set. These labels are not IP addresses and do not themselves create a separate physical channel.

User packets pass through SDAP, PDCP, RLC, MAC and PHY across Uu. The gNB connects the radio bearer to N3, where GTP-U carries the packet to the UPF. The UPF removes that encapsulation and forwards according to N4-installed rules towards N6. The reverse path does the corresponding work for downlink packets. **Uplink** is UE towards network; **downlink** is network towards UE.

![Figure 1-3: Control-plane and user-plane protocol endpoints](images/diagrams/ch01-protocol-stacks.svg)

*Figure 1-3: NAS has UE/AMF endpoints, RRC has UE/gNB endpoints, and user packets reach the UPF through GTP-U. PFCP controls the forwarding path without carrying the user's application stream.*

This distinction became practical during calls. The fault register records voice packets with a stray SDAP header still in front of the inner IP packet; the UPF rejected them because they no longer started with the expected IP header. Successful call signalling had not proved a valid media path. Chapter 9 examines the actual patch where it is needed; this introductory chapter does not apply it or claim that every silent call has the same fault.

### 1.2.4 Authentication, integrity and confidentiality differ

**Authentication** establishes that the subscriber and network possess the expected credentials. **Integrity protection** detects unauthorised changes to signalling. **Ciphering** conceals content from observers. These are separate properties. Registering a test subscriber does not prove that all captured traffic is confidential.

In some of our lab captures, `tools/n2nas.py` relies on **NEA0 (the null 5G NAS ciphering algorithm)** to read NAS. That is a lab configuration fact, not a production-security recommendation or a promise that your capture will always decode. The selected algorithms must be checked during later security procedures. Packet captures can expose identities, addresses, call metadata and user payloads even when some layers are protected. Keep them private until deliberately sanitised.

## 1.3 The core functions and why each exists

**What we are doing.** We are giving every core component a job. A **network function** is a logical service responsible for a defined part of mobile-network behaviour. In this deployment, Kubernetes runs functions as container workloads. A **pod** is a group of containers sharing a network identity and other resources. A **namespace** is a Kubernetes naming and administrative grouping. Core workloads are in `open5gs`; multimedia workloads are in `ims`; monitoring is in `monitoring`; the RIC is in `ric`.

**Why.** Fourteen similarly named processes can look like unnecessary complexity when you only want one phone to browse. The separation lets access control, subscriber state, session control, policy and forwarding evolve independently. It also creates dependencies. A healthy packet-forwarding process cannot authenticate a subscriber if the data services it depends on are unavailable. Understanding the roles stops you restarting the wrong component.

### 1.3.1 Access, authentication and subscriber data

**AMF (Access and Mobility Management Function)** is the UE's core access and mobility anchor. It terminates N1 NAS, handles registration and reachability, and talks to gNBs over N2. It coordinates authentication and security context establishment, then routes session-management requests towards the appropriate SMF. It does not forward normal web or voice packets. The lab exposes its NGAP service at `$AMF_N2_IP`; the AMF's own pod address is a different, changeable address.

A phone's mobility state and its packet-session state are related but distinct. The AMF can know that a UE is registered while the SMF has no usable session for it. In the fault history, restarting SMF left AMF state referring to the previous SMF pod. The symptom was repeated service requests with dead data. The later restart procedure therefore coordinates SMF and AMF rather than treating each restart as an isolated health operation.

**AUSF (Authentication Server Function)** provides the authentication service used during registration. It participates in the challenge/response process with the AMF and subscriber-data side. It exists so that access management does not need to implement all subscriber authentication logic itself. A NAS authentication exchange crosses the AMF but depends on the AUSF and data functions behind it.

**UDM (Unified Data Management)** exposes subscriber-management services and authentication-related subscriber logic. It represents what this subscriber is allowed to use, rather than being the high-volume packet-forwarding path. **UDR (Unified Data Repository)** provides the persistent-data service used by subscriber and policy functions. Separating management logic from repository access allows one data service to support multiple consumers without making every consumer a direct database editor.

**MongoDB** is the document database used by Open5GS for stored subscriber and related data. A **database** stores structured persistent information; a **document** here is a database record, not a book chapter. The UDR is a mobile-network function; MongoDB is the storage engine underneath parts of that design. They are not alternative names for one process. Losing the database can prevent new authentication and session work even if an existing user-plane tunnel briefly continues to carry packets.

**WebUI (web user interface)** is Open5GS's browser-based subscriber administration application. It is an operator tool, not a 3GPP forwarding or authentication function. **3GPP (3rd Generation Partnership Project)** is the standards partnership defining the mobile architecture and protocols used here. The WebUI can create records; it cannot by itself programme the corresponding SIM card. Chapter 3 owns its actual access, login and subscriber procedure. This chapter does not ask you to open it, so there is no unconfigured GUI login to perform during planning.

### 1.3.2 Sessions and packet forwarding

**SMF (Session Management Function)** establishes, modifies and releases a UE's **PDU (Protocol Data Unit)** sessions. A **PDU session** associates the UE with a selected data network and its session parameters. The SMF selects a UPF, manages addressing and packet policy for the session, and uses N4 PFCP to configure forwarding. It also supplies session information, including the IMS proxy address where needed, back towards the UE through the AMF.

The SMF's configuration must agree with subscriber entitlements. A configured address pool is not sufficient if the subscriber requests a DNN absent from its subscription or the slice is inconsistent. The SMF is also where the two service paths become concrete in this lab: `internet` selects the ordinary data UPF; `ims` selects the multimedia UPF. A **DNN (Data Network Name)** identifies that requested data service. It is not necessarily a DNS hostname that the phone resolves.

**UPF (User Plane Function)** receives and sends the user's packets. It terminates N3 GTP-U, identifies packet flows and applies the forwarding or buffering state installed by the SMF. The lab has two UPF roles: the internet UPF exposed at `$UPF_N3_IP`, and the IMS UPF exposed at `$IMS_UPF_N3_IP`. They can run on the same core server while remaining separate packet-service endpoints.

The ordinary data UPF uses **NAT (Network Address Translation)** in the kit's baseline internet egress path so private UE addresses can reach upstream networks. NAT rewrites addresses and sometimes ports. The IMS path deliberately preserves UE addressing between its phone-facing gateway/proxy and the multimedia services. Treat that as a service-specific design. Applying a blanket internet-NAT recipe to IMS can break how the call proxy reaches the phone.

PFCP peers in this kit use **headless Services**, Kubernetes Services without the usual shared virtual ClusterIP. **ClusterIP** is the stable virtual address normally assigned to an internal Service. DNS for the headless service resolves the UPF endpoints directly. The fault register ties repeated PFCP recovery loops to translating PFCP through a ClusterIP. A stable association should be with the UPF endpoint, not accidentally sustained by a service-NAT path. Chapter 3 shows the exact service objects and gate.

### 1.3.3 Discovery, routing, policy and slice selection

**NRF (Network Repository Function)** is the core's directory of network-function registrations and service information. Functions register their availability and consumers discover service producers. It exists because a function's current endpoint can change and a larger network may have more than one producer of a service. A DNS lookup finds an address; NRF discovery adds mobile-service identity and capability. They solve related but different problems.

**SCP (Service Communication Proxy)** routes service-based signalling between core functions where configured. It provides an intermediate point for indirect communication instead of requiring every consumer to handle every producer directly. This kit has both direct and proxied paths in its configuration. Do not assume every SBI request must traverse SCP simply because the process is deployed. In the IMS N5 work, the proxy also checks request identity details; the sources record that the AF User-Agent mattered.

**PCF (Policy Control Function)** decides policy for access and sessions using subscriber and application information. Policy includes the rules that lead to differentiated treatment of call traffic. An IMS application asking for a voice flow does not directly edit the UPF or radio scheduler. The request reaches PCF, policy is supplied to session management, and the SMF and RAN signalling establish the corresponding resources. **PCC (Policy and Charging Control)** rules express the relevant packet and QoS treatment; the word “charging” does not mean this lab deploys a commercial billing system.

**BSF (Binding Support Function)** stores or exposes bindings that help an application locate the policy function responsible for a particular session. It exists because knowing a UE address is not, in a general deployment, the same as knowing which PCF owns the session. A single lab PCF can make that distinction easy to overlook. Learning the role prevents confusing a binding lookup with subscriber authentication.

**NSSF (Network Slice Selection Function)** supports selection of network-slice information for a request. A **slice** is a logical selection of network service characteristics and associated resources. It is not automatically a separate physical network or a guaranteed percentage of radio capacity. The selected slice must be supported consistently by the subscriber, access configuration and core. The default book uses one slice; historical kit configurations include extra testing entries that are not a requirement for the first phone.

### 1.3.4 Border protection and deliberately unused features

**SEPP (Security Edge Protection Proxy)** protects service-based signalling at an inter-operator boundary, particularly roaming relationships. **Roaming** allows a subscriber of one network to use another network's access with an agreed relationship between operators. This isolated lab does not establish such a roaming interconnect. SEPP can be enabled by the packaged chart without being on the successful single-lab registration path. A deployed process is not evidence that its external feature has been configured or tested.

The core chart also contains older-generation components. The site template disables its 4G **MME (Mobility Management Entity)**, 4G subscriber HSS and **PCRF (Policy and Charging Rules Function)**, among other 4G gateway roles. Do not enable them to cure an NR SA problem. The **HSS (Home Subscriber Server)** used later by IMS is a separate multimedia authentication/subscription role implemented here by PyHSS; it is not a reason to turn on the chart's disabled 4G HSS.

The practical inventory for Open5GS in this edition is AMF, SMF, UPF, NRF, SCP, AUSF, UDM, UDR, PCF, BSF, NSSF and SEPP, with WebUI and MongoDB supporting administration and storage. The second UPF belongs to the IMS deployment. All have a reason to exist, but not every request touches every function. Troubleshooting works by tracing the procedure that failed, rather than insisting that all boxes must appear in one packet trace.

## 1.4 From cell search to the first packet

**Duplex context.** The sequence below applies first in simulation, then on a protected conducted path, then on authorised air. In our n1 FDD example, downlink and uplink use their paired frequencies concurrently. In an n78 TDD example, the same procedures must fit the announced DL/UL pattern, with access and feedback in valid uplink resources. The logical core messages do not change merely because the duplex mode changes. Section 1.8.6 explains the slot/symbol mechanics.

**What we are doing.** We are following one fresh UE through initial access and a packet session. This is the ordinary contention-based four-message access path used for the explanation, not an exhaustive trace of all optional standards procedures. **Contention** means multiple UEs can initially choose the same access opportunity. A **fresh** UE here has no reusable connection context that would replace the illustrated setup with a resume or re-establishment procedure.

**Why.** A phone that never tries random access has not yet tested subscriber authentication. A UE that completes registration has not necessarily established a data session. Separating these milestones gives each later chapter a gate and keeps fault diagnosis on the right side of the boundary.

### 1.4.1 Find a signal and read the cell's public information

The UE first searches allowed frequencies and looks for synchronisation signals. **PSS (Primary Synchronisation Signal)** and **SSS (Secondary Synchronisation Signal)** help it acquire timing and identify the physical cell. **PCI (Physical Cell Identity)** is the radio identity derived from that synchronisation. It is not the full globally significant cell identity and cannot uniquely identify every cell in a multi-site network.

**PBCH (Physical Broadcast Channel)** carries the **MIB (Master Information Block)**, a small collection of essential cell information. PSS, SSS and PBCH form the **SSB (Synchronisation Signal/PBCH Block)**. The UE must discover and decode that block before it can read the rest of the initial access information. Seeing a spectral peak with a receiver does not prove that the peak contains a decodable SSB.

The MIB supplies information needed to locate and decode further control, including the initial control-resource arrangement. **CORESET (Control Resource Set)** identifies resources used for downlink control. **CORESET#0** is the initial set involved in acquiring system information. The book's example uses `CORESET0_INDEX=7`; the fault register records an OAI assertion with index 0 in the chosen configuration. That is a parameter relationship to preserve during the default build, not a rule that index 7 is correct for every possible cell.

The UE then obtains **SIB1 (System Information Block 1)**. SIB1 advertises access information including network identity, tracking area and random-access configuration. A **PLMN (Public Land Mobile Network)** is the MCC/MNC pair identifying the mobile network; **MCC (Mobile Country Code)** and **MNC (Mobile Network Code)** are its two code fields. A **TAC (Tracking Area Code)** identifies the cell's tracking area. The UE decides whether the cell is suitable for its subscription and current selection policy.

This explains a real fault distinction. We received a usable synchronisation signal while a nearby interfering carrier disrupted the initial system information. Moving to a surveyed authorised channel resolved that particular case. Detecting an SSB was therefore necessary but insufficient. Another case involved a commercial handset that did not send any access preamble under the earlier network identity; changing core passwords would not have helped that stage.

### 1.4.2 Random access: Msg1 through Msg4

**PRACH (Physical Random Access Channel)** carries the initial access preamble. A **preamble** is a known signal pattern that lets the gNB detect an attempted access before it has assigned the UE a normal scheduled uplink resource.

1. **Msg1:** the UE transmits a selected PRACH preamble in an allowed opportunity. At this instant it has not authenticated with the core. The gNB detects an arrival and estimates timing. No PRACH at all can point to cell selection, phone policy, downlink decoding or the physical uplink path, depending on what has already been observed.
2. **Msg2:** the gNB sends a **RAR (Random Access Response)**. It supplies **timing advance**, a correction that makes the UE's later uplink arrive at the right time, and an **uplink grant**, permission to use specified time/frequency resources. It also supplies a temporary radio identifier. A preamble detected without a usable response does not complete access.
3. **Msg3:** the UE uses that grant to send its initial scheduled message, ordinarily including an RRC setup request on this path. The gNB now needs to decode actual uplink data rather than just detect a known pattern. A problem here can involve timing, gain, scheduling or interference even when Msg1 was detected.
4. **Msg4:** the network resolves contention and advances RRC establishment for the successful UE. The downlink may carry the RRC setup as part of this initial exchange. If two UEs chose the same initial opportunity, this step establishes which attempt succeeded. Retries and backoff are normal parts of access; a sustained failure pattern needs investigation rather than arbitrary power increases.

The real configuration sets `prach_ConfigurationIndex = 98` for the example cell. This is a standards table index that determines access opportunities with the other radio parameters, not an arbitrary retry counter. Chapter 6 owns the full configuration and source context. The first lab uses one PLMN per cell because the deployed OAI path does not support the attempted multi-entry cell configuration in the fault record.

### 1.4.3 Establish RRC and register with the core

After RRC setup, the UE sends **RRCSetupComplete**, which can carry its initial NAS registration request. The gNB forwards the NAS payload to the AMF inside an NGAP initial UE message. RRC is the radio connection; NAS registration is the core relationship. The gNB and AMF must already have completed their own NG setup for this forwarding path to work.

The subscriber's permanent identity is the **SUPI (Subscription Permanent Identifier)**; an IMSI is the permanent identity form used by these example subscribers. **IMSI (International Mobile Subscriber Identity)** is a decimal subscriber identifier whose prefix includes MCC and MNC. A **SUCI (Subscription Concealed Identifier)** is the form used to present the subscription identity with a concealment scheme. The local card history includes successful lab use without newer card file structures, with a null concealment scheme. Do not infer production-grade identity privacy merely from the presence of a field labelled SUCI.

**5G-AKA (5G Authentication and Key Agreement)** lets UE and network demonstrate knowledge derived from subscriber credentials and establish key material. The AMF coordinates the exchange with AUSF and the subscriber-data functions. The network sends a challenge; the SIM's authentication application checks the network authentication information and computes its response. The network checks the response. The long-term secret itself is not sent over the air as the authentication response.

A **SIM (Subscriber Identity Module)** holds identity and authentication material; a **USIM (Universal Subscriber Identity Module)** is the subscriber application used by modern mobile service. A programmable card must contain values that agree with the core's subscriber record. A mismatch cannot be cured by increasing radio gain. Conversely, an absent access preamble is too early to blame on the cryptographic response unless a prior observation shows the phone has actually reached authentication.

The NAS **security mode** procedure selects and activates the agreed signalling security context. The RRC security procedure separately protects the radio signalling context as configured. Their endpoints and keys are related but their messages are not the same transaction. The network then sends registration acceptance with permitted service and temporary identity information, and the UE completes registration. A **5G-GUTI (5G Globally Unique Temporary UE Identity)** lets the network address a UE without repeatedly presenting its permanent identity.

The AMF's **GUAMI (Globally Unique AMF Identifier)** forms part of that temporary identity. The fault register records a phone repeatedly re-registering when the first configured GUAMI belonged to a different PLMN from the cell. The kit therefore puts the cell's PLMN first. It is a concrete example of a failure after initial access, despite radio operation being good enough to exchange registration messages.

### 1.4.4 Establish a PDU session and send a packet

Next the UE requests a PDU session with a DNN and slice selection. **S-NSSAI (Single Network Slice Selection Assistance Information)** comprises **SST (Slice/Service Type)** and, where used, **SD (Slice Differentiator)**. The default is SST 1 and SD `000001`. An allowed slice is not a promise that radio resources have already been reserved for every application.

The AMF selects or reaches an SMF, which checks the subscription and DNN, selects the correct UPF and establishes forwarding state over N4. The SMF supplies session information towards the UE and the gNB. The AMF carries the gNB resource request over N2; the gNB configures the necessary radio bearer with the UE and returns its tunnel information. The core and gNB must agree on both directions of N3. This is why an unreachable UPF advertisement can allow apparently successful setup while the first packets disappear.

The UE receives an IP address from `$INTERNET_POOL` for `internet`. An IMS session, when requested and provisioned, uses `$IMS_POOL` and receives `$PCSCF_IP` as its call-service proxy information. **IP address** identifies a packet endpoint; it is not the SIM's subscriber identity. A new session or different DNN can give the same subscriber a different IP address.

The first application packet then crosses Uu, is delivered by the gNB into GTP-U on N3, reaches the selected UPF, and leaves towards N6 according to the installed rules. A response must return through the corresponding routing, UPF tunnel and radio bearer. A web page additionally needs a working **DNS (Domain Name System)** resolver and the relevant application transport. A ping of a numeric address and a browser request test different dependencies. **ICMP (Internet Control Message Protocol)** supplies diagnostic messages including the echo exchange used by ping.

![Figure 1-4: A fresh phone reaches its first data packet](images/diagrams/ch01-attach-sequence.svg)

*Figure 1-4: A schematic successful sequence, not a timed packet trace. Optional identity exchanges, retries and implementation-dependent message grouping are omitted. RRC and NAS security have different endpoints.*

> **Not verified in our lab:** For a trace comparison, check message order and optional exchanges against the initial-registration and four-step random-access procedures in your 3GPP release.

At each milestone ask what has actually been proved. SSB decoding proves synchronisation and essential broadcast decoding. SIB1 proves the next public access information was recovered. Msg3 decoding proves a scheduled uplink message arrived. Registration proves the core accepted the subscriber. Session establishment proves a packet service was configured. A returned packet proves a particular two-way data path. An IMS call later adds several more dependencies. This sequence is the reason the book's gates are narrow and ordered.

## 1.5 Add calls, messages and radio telemetry to the picture

**What we are doing.** We are placing multimedia and RAN observation on top of the basic registered data service. **IMS (IP Multimedia Subsystem)** provides registration and session control for telephone-style services over IP. **VoNR (Voice over New Radio)** is voice service using NR access and the associated mobile/IMS service path. **ViNR (Video over New Radio)** is the corresponding video-call path described in this book. Neither is created by the presence of a browser connection alone.

**Why.** A data-only network can feel finished until the phone tries to find its call proxy, authenticate to IMS or negotiate media. The fault history includes calls whose signalling completed while the media packets were unusable. We plan both control and media paths now so the later troubleshooting is an investigation rather than a redesign.

### 1.5.1 Three call-control functions and their subscriber service

**CSCF (Call Session Control Function)** names a family of IMS call-control roles. **P-CSCF (Proxy CSCF)** is the phone's first IMS proxy. The UE learns its address as part of the IMS packet-service configuration and sends registration and call signalling through it. In this design, `$PCSCF_IP` equals `$IMS_GW`: both are `10.46.0.1` with the distributed defaults. That equality is deliberate because the IMS UPF, P-CSCF and media relay share a pod network namespace. A **network namespace** is an operating-system isolation boundary containing a network stack and interfaces. Sharing it lets those containers use the phone-facing gateway directly.

**I-CSCF (Interrogating CSCF)** is the IMS entry/lookup role that helps find the serving call-control function for a subscriber. **S-CSCF (Serving CSCF)** maintains IMS registration and applies the service-routing logic for the subscriber. The first proxy, the lookup role and the serving role have different jobs even when a small lab runs each in one container. Successful P-CSCF reachability does not prove the subscriber is registered at S-CSCF.

**HSS (Home Subscriber Server)** supplies the IMS subscription and authentication information. This deployment uses **PyHSS**, the HSS implementation in the kit's IMS stack. The 5G core's UDM/UDR subscriber data and the IMS HSS data must agree about the intended subscriber, but they are separate stores and service relationships. Provisioning the Open5GS record alone does not create the IMS record. The kit's provisioning tool deliberately covers both sides in the later subscriber procedure.

**Kamailio** is the SIP server software used for the P/I/S-CSCF roles. **SIP (Session Initiation Protocol)** carries registration, call setup, modification and termination signalling. **Diameter** is a signalling protocol used between the IMS call-control and subscriber-service roles. Those Diameter exchanges are not the same as 5G core SBI requests. **MySQL** is the relational database used for the IMS/PyHSS storage in this kit. A **relational database** organises data into related tables. It is separate from the Open5GS MongoDB store and therefore needs its own backup and recovery plan.

The **IMS domain** names this multimedia service. With the lab identity it is `$IMS_DOMAIN`, `ims.mnc001.mcc001.3gppnetwork.org`. The two-digit MNC is padded to three digits in that domain name. The dedicated IMS DNS service uses `$IMS_DNS_CLUSTER_IP` inside Kubernetes. That does not make the IMS namespace a publicly delegated internet service, and it is not a reason to change every host's general DNS resolver to an internal cluster address.

### 1.5.2 Signalling establishes media; it does not carry it

An IMS-capable phone registers using SIP, then a call uses an invitation and negotiated **SDP (Session Description Protocol)** information to describe codecs, addresses and media. A **codec** encodes and decodes voice or video. **RTP (Real-time Transport Protocol)** carries the resulting media packets; **RTCP (RTP Control Protocol)** supplies related reporting and control. SIP messages are the conversation about the call. RTP packets are the voice or video stream. A successful SIP response is not proof that both RTP directions work.

**RTPEngine** is the media relay used alongside the P-CSCF in this kit. It participates in handling the negotiated media path. The `ims-core` pod combines the IMS UPF, P-CSCF and RTPEngine so their phone-facing traffic has the expected address context. The sources emphasise that this path preserves real UE addresses rather than applying ordinary internet egress NAT. Route selection on the proxy's core-facing side still matters; a source-address mistake once sent larger SIP messages along an unusable path.

For call policy, the P-CSCF acts as the AF on N5. It asks the PCF for an application session. The subscriber's IMS PCC rules must permit the voice/video treatment. PCF and SMF cause a QoS change, then AMF asks the gNB to modify session resources. The gNB must acknowledge the correct flows and configure the radio mapping. The baseline subscriber design uses 5QI 5 for IMS signalling and rules for 5QI 1 voice and 5QI 2 video. These are policy categories; they do not guarantee a usable audio waveform, matching codecs or uncongested RF resources by themselves.

This is why Chapter 9 introduces a series of actual OAI fixes instead of assuming that a successful data attach proves every session-modification procedure. Here we only identify that dependency. The exact changes, their functions and their tests belong at the step where they are applied. Do not pre-emptively edit a running radio source tree while reading this overview.

### 1.5.3 The SMS path in this kit

**SMS (Short Message Service)** is the phone's short-message service. This kit carries it **over IMS**, rather than assuming every possible 5G SMS transport is enabled. **SMSC (Short Message Service Centre)** is the store-and-forward message service. The local `cloud/sms/smsc.py` header gives the actual originating route: phone → P-CSCF → S-CSCF → SMSC. SIP `MESSAGE` carries an SMS payload. The SMSC acknowledges, queues it, and sends the terminating message through S-CSCF → P-CSCF → the destination phone.

The payload uses **RP-DATA (Relay Protocol Data)** for the message and **RP-ACK (Relay Protocol Acknowledgement)** for its protocol acknowledgement. **MO (mobile-originated)** means sent by a phone; **MT (mobile-terminated)** means delivered to a phone. A SIP acknowledgement and a delivered handset message are different observations. A queued message for an unregistered destination is not proof that a radio packet reached it.

The service stores messaging state in MongoDB and observes IMS registration information. The exact header lines include `SIP udp/tcp 5060 MESSAGE from the S-CSCF` and `udp/tcp 7090 third-party REGISTER`. These are source declarations, not logs from a running service. Chapter 9 checks the registration, acknowledgement and delivery stages on the actual lab. Do not add optional application services or message broadcasts as part of this planning chapter.

### 1.5.4 What the near-RT RIC adds, and what it does not prove

The RIC receives **E2AP (E2 Application Protocol)** messages from the gNB's E2 agent. A **service model** describes the measurements or controls carried over that interface. **KPM (Key Performance Measurement)** is the measurement service model used for selected performance counters. A **subscription** asks for defined reports. The xApp must request measurements the node actually provides, with a compatible slice filter and encoding. Being connected over SCTP proves neither that a subscription succeeded nor that meaningful measurements are arriving.

Start with monitoring-only xApps. Their evidence should show an E2 association, one correctly identified node, a successful subscription and fresh reports. A stale database or a counter left over from a disconnected UE is not fresh telemetry. Some reports are absent when no UE is attached; “no report” is therefore not enough to decide whether the E2 association is up. The local RIC exporter explicitly treats connection state and measurements as separate observations.

The source documents disagree about a later RIC operational snapshot: one guide says it was parked after subscription crashes; the current-state page records it running again with a stable cell and the race still open. Use the latter as the current recorded state, without claiming that an unresolved race is fixed. Chapter 10 must check the actual build and runtime gates. The architecture is a target and the known issue is a limitation; neither statement licenses changing live RIC replicas during planning.

## 1.6 Deployment choices and the address plan

**What we are doing.** We are choosing where functions run and how addresses distinguish machines, services and subscriber packets. **LAN (Local Area Network)** is the network inside the lab. A **subnet** is an address range sharing a network prefix. **CIDR (Classless Inter-Domain Routing)** writes the network as an address and prefix length, such as `/24`. A **router** forwards packets between networks; a **gateway** is the router or packet endpoint selected for that onward path.

**Why.** The same mobile functions can run locally or at a remote site, but the transport assumptions differ. Copying a cloud tunnel address into a local-radio configuration produces a system that may compile perfectly and route nowhere. Addressing also affects failure recovery: an external service address can remain stable while the pod behind it changes. Planning those layers separately avoids treating every address as another physical machine.

The A–D placement choice and the radio choice are independent. Any option must separately provide either the selected split-8 SDR path or the split-7.2x O-DU/O-RU path of section 1.8.9. The latter adds a local fronthaul timing network; moving the core to another machine does not supply it. N2/N3 still connect to the same planned AMF/UPF roles. Keep the radio and its time-sensitive processing close enough to meet their actual transport requirements, even when the core is remote. Chapter 6 sections 6.13–6.16 separate test mode, duplex, band reach and 7.2x commissioning.

### 1.6.1 Option A: remote cloud core with WireGuard

Option A in [Chapter 2](02-lab-foundation.md#212-build-the-wireguard-transport-option-a) places the core on remote virtual machines. A **VM (virtual machine)** is an operating-system instance running on virtualised hardware. The radio remains at the authorised physical site. **WireGuard** provides an encrypted IP tunnel between the RAN-side transport and the core-side hub. The outer transport can pass through ordinary networks that would otherwise block or mishandle SCTP.

This arrangement separates radio-site operation from core hosting. It allows centrally maintained services and a radio site that needs only outbound tunnel access. Its costs are dependency on the external link, extra latency, routing and key management, and a smaller packet-size budget. **Latency** is elapsed time across a path; **RTT (round-trip time)** is the time for a request and its response. Never substitute a latency from our earlier site for a measurement of yours.

The kit's historical remote path needed a smaller UE MTU than the book's LAN default because packets were encapsulated inside GTP-U and a tunnel. **MTU (maximum transmission unit)** limits packet size on an interface. Encapsulation consumes some of that budget. Merely reaching the tunnel endpoint with a short ping does not prove that larger user packets fit. [Section 2.12](02-lab-foundation.md#212-build-the-wireguard-transport-option-a) gives the initial WireGuard alternative; Chapter 11 adds the distributed routing/resilience plan. Neither silently reuses an old public address or tunnel key.

### 1.6.2 Option B: an on-premises LAN, with one core server

**On-premises** means the core machines are physically on the organisation's site. Option B puts the core and RAN hosts on the lab LAN. There is no remote tunnel in their N2/N3 path. This is the book's first-build default: one core server at `$CORE_NODE_IP` and a distinct RAN host at `$RAN_HOST_IP`. The core server is both the **control-plane node**, running cluster coordination, and a **worker**, running application workloads.

**Kubernetes** manages container workloads across nodes. **kubeadm** initialises and joins the cluster; **containerd** runs the containers; **Calico** provides the pod networking used here; **MetalLB** assigns and announces selected external Service addresses. **local-path** is the initial storage provisioner, placing persistent data on the single server's local disk. A **storage provisioner** creates storage for a workload according to its requested storage class. These are distinct tools, not a single opaque installer.

The advantage is a short, understandable transport path with fewer moving parts. The trade-off is that losing the single core server loses its services until it is recovered. A backup improves recoverability; it does not make the server continuously available. Chapter 2 configures this baseline, including allowing workloads on the single control-plane node. Do not interpret the optional `$CORE2_NODE_IP` reservation as an already required worker.

The kit's LAN example assigns workloads to a separate second server. The book's single-server profile must set the renderer's worker name and address equal to the first server's values. `CORE_NODE_NAME`/`CORE_NODE_IP` in `lab.env` are the public source values; profile keys such as `CP_NODE_IP` are the renderer's input schema, not new environment names for the reader to improvise. That translation must be explicit before rendering.

### 1.6.3 Option C: one machine for core and gNB

Option C puts the cluster and radio software on the same machine. It can suit a portable demonstration or a temporary constrained lab. It reduces machine count and cabling but combines two demanding resource patterns: cluster background work and a gNB with tight execution deadlines. A database backup or image extraction can compete with radio processing at exactly the wrong moment.

The deployment guide recommends at least 12 physical cores and 32 **GB (gigabytes)** of RAM for this option, with dedicated fast cores for OAI. A GB is a decimal billion bytes. **RAM (random-access memory)** is working memory. A **physical core** is a processor execution core; a hardware thread is not an independent replacement for one when planning real-time capacity. Keep the radio-facing address on a real configured host interface. The guide specifically warns against simply replacing every address with `127.0.0.1`: MetalLB exposure and packet endpoints still need a coherent reachable plan.

A **CPU (central processing unit)** executes the host's instructions. Use explicit CPU placement and measured headroom if you choose C. **CPU affinity** restricts where a process runs. A **governor** is the processor frequency policy. Neither affinity nor a `performance` governor overcomes an underpowered laptop or an unsuitable USB path. The book's default keeps the core and gNB separate so those resource boundaries are easier to diagnose.

### 1.6.4 Option D: distributed high availability

**HA (high availability)** means arranging a service to continue or recover across defined failures, with evidence for the actual failure cases. Option D distributes the control plane, workload placement, storage copies and transport responsibilities. The current-state record describes a primary server, a second compute/radio-capable machine and a lightweight remote control-plane voter. This is the extension in Chapter 11, rather than a prerequisite for the first cell.

**etcd** stores Kubernetes' coordination state. A **voter** participates in its agreement process. A **quorum** is the majority needed to make progress. Three healthy voting members can retain a majority after one loss; two voting members cannot retain a majority after either loss. That arithmetic concerns the control-plane state. It does not automatically replicate subscriber databases, supply working N3 routes or keep an affected radio on air.

**Longhorn** supplies the replicated storage introduced only in Chapter 11. A **replica** is a maintained copy. Workload placement decides which surviving machine is permitted to run a service. Transport hubs and routes decide whether sites can reach it. These mechanisms must work together. A pod moved to another node with an empty or unavailable database is not a successful service failover. **Failover** means switching service responsibility after failure; **failback** means moving it back after recovery.

The current-state record distinguishes completed configuration from open drills. It records three-member control-plane health and replicated volumes, but leaves parts of routing redundancy, storage recovery and physical power-loss validation open. Do not quote an availability percentage or guaranteed recovery time from that status. Chapter 11 must measure it with fresh UE registration and service tests, not only a green workload list.

![Figure 1-5: Four deployment choices and their failure boundaries](images/diagrams/ch01-deployment-options.svg)

*Figure 1-5: Options A–D retain the mobile interfaces but change transport and failure dependencies. B is the book's default; D requires separate quorum, storage, routing and recovery gates.*

### 1.6.5 Physical host addresses on the default LAN

The whole LAN is `$LAB_CIDR`, `10.10.0.0/24`, with prefix length `$LAB_PREFIX`, 24. Its router is `$LAB_GW`, `10.10.0.1`. `$LAB_DNS` is also `10.10.0.1` in the example because the lab router provides name resolution. **DNS resolver** means the service that answers or forwards name queries. If your router does not provide it, Chapter 2 must select a resolver actually reachable under the local network policy; copying an external resolver from an old deployment is not a reliable fix.

`$CORE_NODE_IP`, `10.10.0.11`, belongs to the physical core server named `$CORE_NODE_NAME`, `core1`. `$CORE2_NODE_IP`, `10.10.0.12`, reserves the optional future server named `$CORE2_NODE_NAME`, `core2`. `$RAN_HOST_IP`, `10.10.0.50`, belongs to `$RAN_HOST_NAME`, `ran1`. `$UE_HOST_IP`, `10.10.0.60`, reserves a possible second PC for the software-UE test; it may deliberately equal the RAN host address if the later test design uses one computer. `$WORKSTATION_IP`, `10.10.0.100`, belongs to your administration computer.

**DHCP (Dynamic Host Configuration Protocol)** automatically leases host addresses. Reserve the fixed host addresses and the MetalLB range outside its dynamic allocation range, and check for other manually configured devices too. “Outside DHCP” does not prove “unused”. The router's lease and reservation configuration is the source of administrative authority; a silent ping is not enough to allocate an address that a powered-off device owns.

`$RAN_IF` is discovered from the route to `$CORE_NODE_IP` when `lab.env` is sourced. A **NIC (network interface controller)** is the host's physical or virtual network adapter. Interface names are hardware-dependent. Confirm the actual route after Chapter 2 establishes the LAN. Avoid copying an old `eno1`, `eth0` or tunnel-interface name into the new plan. A host's correct IP and an incorrect capture interface can produce a misleadingly empty recording.

### 1.6.6 Stable service addresses are not extra servers

`$METALLB_RANGE`, `10.10.0.240-10.10.0.250`, reserves eleven LAN addresses for selected Services. In the default Layer-2 LAN arrangement, MetalLB announces ownership so a client can reach the service address through the cluster. **Layer 2** is the local-link part of networking; **ARP (Address Resolution Protocol)** maps a local IPv4 address to its link-layer destination. A **Service** supplies a stable entry point for changing pod endpoints. Not every service address is an additional operating-system interface you configure by hand.

`$AMF_N2_IP`, `10.10.0.241`, exposes SCTP 38412. `$UPF_N3_IP`, `10.10.0.242`, exposes internet GTP-U UDP 2152. `$IMS_UPF_N3_IP`, `10.10.0.243`, exposes the IMS GTP-U endpoint on the same UDP port. Both UPFs can share a server without sharing the same external address. The UPF must advertise the reachable N3 address to the RAN, rather than assuming its internal pod address is reachable from the LAN.

The later operational reservations are `$GRAFANA_IP`, `10.10.0.244`, for the Grafana dashboard service at port 3000; `$OPS_IP`, `10.10.0.245`, for the operations web application at port 80; `$LOKI_IP`, `10.10.0.246`, for the log service at port 3100; `$RIC_E2_IP`, `10.10.0.247`, for E2 SCTP 36421; `$BACKUP_MIRROR_IP`, `10.10.0.248`, for the protected backup mirror; and `$PROMETHEUS_IP`, `10.10.0.249`, for the measurements service at port 9090. **Grafana** displays dashboards; **Loki** stores/query-serves logs; **Prometheus** collects and queries time-series measurements. Reserving their addresses is not deploying them or granting unauthenticated access.

The range endpoints `.240` and `.250` remain available within the reserved pool unless another documented assignment uses them. Do not assign them casually to ordinary hosts. Chapter 12 owns actual dashboard access and its credential procedure. No browser interface is used in this chapter; service names and ports here are planning information, not instructions to visit an uninstalled login page.

### 1.6.7 Pods, internal Services and UE addresses

`$POD_CIDR`, `10.244.0.0/16`, is for pod addresses. `$SERVICE_CIDR`, `10.96.0.0/12`, is for cluster-internal virtual Service addresses. These ranges are not additional slices of the physical LAN. Calico supplies the pod network; Kubernetes Service handling supplies the virtual entry points. `$IMS_DNS_CLUSTER_IP`, `10.96.53.53`, is a deliberately fixed address inside the Service range for IMS DNS. A phone does not use it as an ordinary LAN gateway.

`$INTERNET_POOL`, `10.45.0.0/16`, is for UE addresses on the `internet` DNN; `$INTERNET_GW`, `10.45.0.1`, is its UPF-side gateway. `$IMS_POOL`, `10.46.0.0/16`, is for UE addresses on the `ims` DNN; `$IMS_GW` and `$PCSCF_IP`, both `10.46.0.1`, are the phone-facing IMS gateway/proxy address. These are service addresses within the UPF-side networking, not values to place on your workstation's Ethernet interface.

A `/16` allocation is an address-space choice, not a supported subscriber-capacity claim. Processor capacity, radio resources, application state and software limits determine the usable scale. Do not infer tens of thousands of simultaneous phones from the size of a pool. Do not route all UE addresses blindly into a shared organisational network; the internet and IMS egress behaviours differ deliberately.

`$UE_MTU=1400` belongs to the baseline LAN path. On an encapsulated path, count the complete outer headers and test the largest intended packet without hiding fragmentation. The book's future tunnel plan must revisit that budget. An MTU change only on the gNB host will not necessarily change the MTU announced to the UE by SMF.

![Figure 1-6: Keep physical, Service, pod and subscriber addresses separate](images/diagrams/ch01-address-plan.svg)

*Figure 1-6: The MetalLB pool sits inside the lab LAN but outside its dynamic allocation. Pod, internal-Service and the two UE pools are separate non-overlapping address spaces. The P-CSCF intentionally shares the IMS gateway address.*

### 1.6.8 The pod map: what runs where on the core server, and how it is reached

Sections 1.6.6 and 1.6.7 reserved the addresses. This section shows what sits behind each one. "Is the AMF up?" has four different answers, depending on which object you test. A Running pod, a Service with a virtual address, a ready endpoint behind that Service, and a MetalLB address announced on the LAN are separate facts. Each can be true while the next is false.

A **container image** is the packaged filesystem and metadata for one program. A **container** runs it. A **pod** is Kubernetes' smallest scheduled unit: one or more containers sharing one network namespace, and therefore one pod address. A **Deployment** keeps a stated number of identical pods running and replaces any that fail. A **DaemonSet** runs one copy on every node. `calico-node`, `kube-proxy`, MetalLB's `speaker` and `node-exporter` are DaemonSets. The **kubelet** is the agent on each node that starts and watches pods. A **static pod** is one the kubelet starts from a file on the node rather than through the API. kubeadm runs the API server, etcd, the scheduler and the controller manager this way. A **CronJob** creates a short-lived Job on a schedule. An **endpoint** is the current pod address and port behind a Service. Chapter 3 section 3.1 repeats the container, pod, node and namespace definitions where they are first used. Figure 1-7 and Table 1-3 place every workload the book installs on the core server.

![Figure 1-7: The core server as Kubernetes runs it](images/diagrams/ch01-pods-and-addresses.svg)

*Figure 1-7: The default single-server build after Chapter 12. Orange pods have a MetalLB LAN address. The gNB is not a pod: it reaches the AMF, both UPFs and the RIC through their LAN addresses. Real pod names add a generated suffix.*

Table 1-3: Workloads on the core server, the Services in front of them and the chapter that installs them. Namespaces are fixed names; `<nf>` stands for each core function.

| Namespace | Workloads | Reached through | Installed in |
|---|---|---|---|
| `open5gs` | 14 Deployments: `open5gs-amf`, `-ausf`, `-bsf`, `-mongodb`, `-nrf`, `-nssf`, `-pcf`, `-scp`, `-sepp`, `-smf`, `-udm`, `-udr`, `-upf`, `-webui` | LoadBalancer `open5gs-amf-ngap` at `$AMF_N2_IP`, SCTP 38412, and `open5gs-upf-gtpu` at `$UPF_N3_IP`, UDP 2152. ClusterIP `open5gs-<nf>-sbi` on TCP 7777, `open5gs-mongodb` on 27017 and the metrics Services on 9090. Headless `open5gs-upf-pfcp` on UDP 8805 | Chapter 3 |
| `ims` | `ims-core` (containers `upf`, `pcscf`, `rtpengine`), `ims-icscf`, `ims-scscf`, `ims-pyhss`, `ims-mysql`, `ims-dns`, `netlabs-smsc`. From Chapter 12, the `netlabs5g-backup-mirror` Deployment and the nightly `netlabs5g-backup` CronJob | LoadBalancer `ims-upf-gtpu` at `$IMS_UPF_N3_IP`, UDP 2152, and `netlabs5g-backup-mirror` at `$BACKUP_MIRROR_IP`, TCP 8088. ClusterIP `ims-dns` pinned at `$IMS_DNS_CLUSTER_IP` and `ims-mysql` on 3306. Headless `ims-pcscf`, `ims-icscf`, `ims-scscf`, `ims-pyhss`, `ims-smsc` and `ims-upf-pfcp` | Chapters 9 and 12 |
| `ric` | `nearrt-ric` (containers `ric`, `xapp-kpm`, `xapp-ran`, `exporter`) | LoadBalancer `nearrt-ric-e2` at `$RIC_E2_IP`, SCTP 36421. ClusterIP `nearrt-ric-metrics` on 9590 | Chapter 10 |
| `monitoring` | `prometheus`, `grafana`, `loki`, `alloy`, `alertmanager`, `kube-state-metrics`, `netlabs5g-ops`, `netlabs5g-hub-exporter`, `netlabs5g-path-prober`; DaemonSet `node-exporter` | LoadBalancer `grafana` at `$GRAFANA_IP`, `prometheus` at `$PROMETHEUS_IP`, `netlabs5g-ops-web` at `$OPS_IP` and `loki-push` at `$LOKI_IP`. The rest are ClusterIP or headless | Chapter 12 |
| `kube-system` | Static pods `kube-apiserver-core1`, `etcd-core1`, `kube-scheduler-core1` and `kube-controller-manager-core1`; DaemonSet `kube-proxy`; Deployment `coredns`, two replicas | The API server on `$CORE_NODE_IP`, TCP 6443. The cluster DNS Service `kube-dns` | Chapter 2 |
| `calico-system`, `tigera-operator` | DaemonSets `calico-node` and `csi-node-driver`; Deployments `calico-typha` and `calico-kube-controllers`. `tigera-operator` installs and updates them | Not a client destination. They supply the pod network, `$POD_CIDR` | Chapter 2 |
| `metallb-system` | Deployment `controller`; DaemonSet `speaker` | Not a client destination. `controller` assigns `$METALLB_RANGE`; `speaker` answers ARP for the assigned addresses | Chapter 2 |
| `local-path-storage` | Deployment `local-path-provisioner` | Not a client destination. It creates the node-local volumes for MongoDB, MySQL, the SMSC, Prometheus, Grafana, Loki and Ops | Chapter 2 |
| `ran` | None in the default build | Reserved. Chapter 2 runs its temporary SCTP test pods here | Chapter 2 |
| `longhorn-system` | Longhorn manager, engine, CSI and UI pods | Replicated volumes for option D | Chapter 11 only |

Kubernetes gives four kinds of address, and each answers a different question. Table 1-4 summarises them.

Table 1-4: The four kinds of address on the core server, with what changes each one.

| Kind | Range | Who can use it | Changes when | Example |
|---|---|---|---|---|
| Pod address | `$POD_CIDR`, `10.244.0.0/16` | Other pods and the node | The pod is replaced: a crash, restart, upgrade or move | The NRF pod's own address |
| ClusterIP Service | `$SERVICE_CIDR`, `10.96.0.0/12` | Pods, by name through CoreDNS, and the node | The Service is deleted and recreated | `open5gs-nrf-sbi` |
| Headless Service | None of its own; DNS returns the pod addresses | Pods, by name | It follows the pod | `open5gs-upf-pfcp`, `ims-pcscf` |
| LoadBalancer (MetalLB) | `$METALLB_RANGE` | Any LAN host, including the RAN host and your workstation | Only when you change the values or the pool | `$AMF_N2_IP` |

**CoreDNS** answers the cluster's name queries. A short name such as `open5gs-nrf-sbi` resolves inside its own namespace. From another namespace use `<service>.<namespace>`, or the full name `<service>.<namespace>.svc.cluster.local`; section 3.7.4 describes fault U1, which came from a short AMF name used across namespaces. **kube-proxy** programs the node's packet rules so a ClusterIP or LoadBalancer address reaches a current endpoint. It changes the destination address on the way. Most HTTP/2 service calls do not care. PFCP did: the SMF lost the UPF through a ClusterIP, so the kit uses a headless Service for N4 (section 3.4 and Figure 3-2). The IMS uses headless Services for its SIP and Diameter peers for a related reason. SIP writes its peers' addresses into the messages themselves, in headers such as Via, Record-Route and Path, so a name such as `pcscf.<ims domain>` must resolve to the address the P-CSCF actually uses.

A registration crosses all four kinds:

1. The gNB on `$RAN_HOST_IP` opens SCTP to `$AMF_N2_IP`:38412, a LoadBalancer address. MetalLB attracts the packet to `core1`, and kube-proxy forwards it to the AMF pod's current address.
2. The AMF discovers the AUSF and the UDM through the NRF at `open5gs-nrf-sbi:7777`, a ClusterIP Service. The SMF sends its service requests through the SCP at `open5gs-scp-sbi:7777`.
3. The UDM asks the UDR, which reads the subscriber from `open5gs-mongodb:27017`, another ClusterIP Service.
4. For the PDU session, the SMF reaches the UPF over PFCP at `open5gs-upf-pfcp`. This headless name returns the UPF pod's own address.
5. The UPF's advertised N3 address, `$UPF_N3_IP`:2152, travels from the SMF through the AMF to the gNB. The gNB then sends the subscriber's packets to that LoadBalancer address.

The phone's own address, from `$INTERNET_POOL`, never appears on the LAN. It lives on the tunnel interface inside the UPF pod (section 1.6.7).

Two consequences guide every later chapter. First, never write a pod address into a configuration file. Use Service names inside the cluster and the `lab.env` LoadBalancer addresses outside it. Second, a check names its layer. `kubectl get pods` proves workloads; `kubectl get endpoints` proves a Service has a ready pod; `kubectl get svc` proves an address was assigned; a connection from the RAN host proves the LAN path. Section 3.5 runs all four.

### 1.6.9 Why Kubernetes, rather than hand-installed packages

Open5GS runs perfectly well without Kubernetes. Its Ubuntu packages install each network function as a **systemd** service, such as `open5gs-amfd`, `open5gs-smfd` and `open5gs-upfd`, with MongoDB as `mongod`. Out of the box every function is configured for one computer, each on its own loopback address. The quickstart lists the AMF's NGAP on `127.0.0.5`, the UPF's GTP-U on `127.0.0.7`, the NRF on `127.0.0.10` and the SCP on `127.0.0.200`. For an external gNB, you change the AMF's NGAP and the UPF's GTP-U bind addresses in `amf.yaml` and `upf.yaml` to reachable host addresses, then restart those services. For learning one core on one laptop, that path has fewer layers, and we recommend it to anyone who only needs Open5GS.

This book runs more than the core. The core server also carries a second UPF, an IMS built from Kamailio, PyHSS and MySQL, an SMSC, FlexRIC, a monitoring stack and backups. Option D spreads them across up to three machines. Table 1-5 compares the jobs that decide the choice.

Table 1-5: The same operational jobs with hand-installed packages and with this kit's Kubernetes build.

| Job | Packages and systemd on one host | Kubernetes in this kit |
|---|---|---|
| Install the core | Install the packages, then edit one configuration file per function | One `helm install` from one reviewed values file (section 3.4) |
| Find a peer function | Each file holds its peers' fixed addresses | Service names that follow the pod |
| Admit an external gNB | Rebind the AMF and UPF to host addresses | MetalLB assigns `$AMF_N2_IP` and `$UPF_N3_IP` |
| Run a second UPF for IMS | Both want UDP 2152: add a host address and keep the two bindings apart | A second LoadBalancer address, `$IMS_UPF_N3_IP` |
| Combine software from several projects | Open5GS, Kamailio, PyHSS, MySQL, FlexRIC and the monitoring tools share one system's libraries and ports | Each pod carries its own pinned image and its own address |
| Recover from a crash or a start-order race | systemd restarts the unit if its policy says so | The Deployment restarts it with back-off; fault O2's start-order restarts settle without an operator |
| Bound resources | Per-unit limits you write yourself | Requests and limits in the values (section 3.3) |
| Change and undo | Edit in place; keep your own copies | `helm upgrade` from a diffed values file; `helm rollback` to the previous revision |
| Observe | `systemctl` and `journalctl`, service by service | `kubectl` across all namespaces; Prometheus and Alloy discover new pods by themselves |
| Remove a test | Stop and remove each piece | Delete its dedicated namespace (section 3.7.5) |
| Survive a lost server | Rebuild the host | Pods are rescheduled onto a surviving node (Chapter 11), provided their data is replicated |

Kubernetes is not free, and the costs fall in predictable places:

- **More components, more failure modes.** The API server, etcd, Calico, kube-proxy, CoreDNS and MetalLB can each fail. A symptom on N2 may belong to the cluster rather than to Open5GS. Section 2.8's MetalLB exclusion label and fault O7's `externalTrafficPolicy: Local` are both cluster faults with radio-looking symptoms.
- **Telecom protocols are second-class citizens.** Kubernetes Services were designed around TCP and HTTP. SCTP needs the kernel module on every node, PFCP needs a headless Service, and SIP needs addresses that survive translation.
- **Overhead.** The control plane, the pod network and the monitoring stack consume processor time and memory that a package install would not. Size the core server for the cluster as well as the functions (section 1.8.1).
- **State is the hard part.** A pod can be rescheduled in seconds; its database cannot follow unless its volume is replicated. Replicated storage adds its own recovery procedures, and section 1.6.4 records its power-loss validation as still open.
- **The gNB stays outside.** `nr-softmodem` needs dedicated cores, a strict sample schedule and direct USB access to the SDR. A container could provide those, but only with CPU pinning, device passthrough and real-time tuning, for no gain in a one-cell lab. The book therefore runs the gNB directly on the RAN host (section 1.1.4) and keeps Kubernetes for the core server.

## 1.7 Network identity: PLMN, tracking area, slice and DNN

**What we are doing.** We are agreeing the strings and numbers that must mean the same thing to the phone, SIM, gNB, AMF, session manager and IMS. An **identity plan** records those relationships so that a later configuration edit changes a whole consistent set instead of one isolated field.

**Why.** Radio visibility is only the first invitation. A phone decides whether to attempt the network, then the core decides whether the request is allowed. Some failures occur before authentication starts. Others occur when the network returns an inconsistent temporary identity. The testbed met both, so identity is part of planning rather than an afterthought in SIM programming.

### 1.7.1 Use the test PLMN deliberately

A **PLMN (Public Land Mobile Network)** is one operator's mobile network. Its identity has two parts: the **MCC (Mobile Country Code)**, three digits naming a country, and the **MNC (Mobile Network Code)**, two or three digits naming a network within it. MCC `001` with MNC `01` is reserved for test networks, so it collides with no real operator. The book uses `$MCC=001` and `$MNC=01`, conventionally written **001/01**, as its test PLMN. The two-digit MNC length is part of the plan. Preserve leading zeroes in shell strings, subscriber records and domain generation. A configuration field that accepts an integer can need a separate MNC-length field. Do not make all representations look identical by stripping zeroes indiscriminately.

The handset evidence supports this practical choice: the Xiaomi 17 did not send PRACH for the earlier commercial identity but did attach using the test identity. Handset carrier policy determined whether that phone attempted access. That is a verified behaviour for that model and configuration, not proof that every commercial phone accepts every test SIM. Buy or borrow a model with a demonstrated SA path and retain time for its firmware settings.

A **commercial handset** is a retail phone or tablet, as opposed to a software UE. **Carrier policy** is device software behaviour selected by network/subscriber identity and vendor configuration. A supported radio band alone does not remove that policy. Chapter 8 deals with per-SIM data/call settings, APN creation and the relevant model-specific controls. **APN (Access Point Name)** is the phone setting label often used for the requested packet-service name; for the book's ordinary data service it must request `$DNN_INTERNET`.

001/01 is not spectrum permission. It also does not justify using a commercial operator's real subscriber credentials. The example `$SIM1_IMSI`, `$SIM2_IMSI` and `$SIM3_IMSI` identify two phones and a separate software UE. **MSISDN (Mobile Station International Subscriber Directory Number)** supplies the associated dialling identity; `$SIM1_MSISDN` and `$SIM2_MSISDN` are the phone numbers used by the lab. Keep real subscriber identifiers out of shared evidence even if the credentials remain secret.

### 1.7.2 Tracking area and cell identity

`$TAC=1` is the initial tracking-area code. It must agree between the cell and AMF's supported area list. A tracking area lets the core manage reachability without treating every movement as a new permanent subscriber identity. TAC is not the PCI. `$GNB_ID`, `$NR_CELL_ID` and `$PCI` identify different aspects of the access network: the gNB, its NR cell and its physical synchronisation identity respectively.

For the first cell keep the distributed defaults. Later sites need distinct allocated gNB and cell identities, and an intentional PCI/frequency plan. Two co-located cells using the same channel can interfere even if their logical identifiers differ. Chapter 11 allocates site identities through the registry rather than allowing every site operator to reuse the first example unchanged.

`$NETWORK_NAME` is a human-readable display label. It does not replace the PLMN in authentication or selection. Change it to your own lab label when preparing the profile, but do not treat a changed screen label as proof that the cell, subscriber and core identities agree. `$GNB_NAME` is likewise an operational label, not a licence or a cryptographic identity.

### 1.7.3 One initial slice and two data networks

The initial slice is `$SST=1`, `$SD=000001`. SD is a six-hexadecimal-digit representation. The same value can appear as `000001`, `0x000001` or integer 1 according to the consuming file's schema. **Schema** means the permitted structure and types of a configuration. Preserve the type required by the target, rather than copying a quoted string into a field that expects a number. The renderer and later chapter diffs must make those conversions visible.

The subscription and core must permit the requested slice, and the gNB must advertise it. A second historic slice in the packaged test values is not a requirement to build two services or reserve half the radio for each. A slice identifier and an enforceable radio-resource policy are different things. Chapter 10 explains what a supported controller can measure or influence.

Use `$DNN_INTERNET=internet` and `$DNN_IMS=ims`. The first supplies ordinary packet service, including browsing. The second supplies the IMS phone-facing path. Both can belong to the same slice and subscriber while using different UPFs and address pools. Do not create an arbitrary `ims` APN by copying a phone screenshot from another operator; Chapter 8 and Chapter 9 establish what the tested handset requests and what the core provisions.

The IMS domain must remain consistent with MCC/MNC. For 001/01, `$IMS_DOMAIN` is `ims.mnc001.mcc001.3gppnetwork.org`. The kit renderer derives that string from the profile's code values. Changing `MNC` in an already sourced terminal does not regenerate DNS zones, subscriber identities, SIM files or call-control configuration. Plan identity changes as coordinated changes with a maintenance window and later gates.

### 1.7.4 Every identifier at a glance: what it is, where it lives, who checks it

**What we are doing.** We are listing every identifier and key that a reader meets in this book in one place, with its format, its lab value, where it is stored and which function checks it. Later chapters define each one again where it is used; this section is the map.

**Why.** Most attach failures that are not radio failures are identity disagreements. The same identity is written differently in different files. One value has two meanings (AMF). Two different identities share one abbreviation (TAC). Identifiers that look alike, such as IMSI, ICCID and MSISDN, are checked by different parties or by nobody. Knowing which function checks which value tells you where to look when a phone is refused.

**How an IMSI is built.** An **IMSI (International Mobile Subscriber Identity)** is the PLMN followed by an **MSIN (Mobile Subscription Identification Number)**, the subscriber's number within that network, with at most 15 digits in total. SIM1's default IMSI splits like this:

```text
001        01        0000000101
MCC        MNC       MSIN
\_ PLMN 001/01 _/
\________ IMSI 001010000000101 (SUPI imsi-001010000000101) ________/
```

Nothing inside those 15 digits marks where the MNC ends. A phone learns the MNC length from the SIM's `EF.AD` file, and the gNB from its `mnc_length` field. That is why a wrong `mnc_len` on the SIM silently turns 001/01 into 001/010, and a gNB with `mnc = 1; mnc_length = 3;` broadcasts 001/001.

**SUPI, SUCI and GUTI.** In 5G the permanent subscriber identity is the **SUPI (Subscription Permanent Identifier)**. In this lab it is the IMSI, written `imsi-001010000000101` in core logs. Before registration, a phone sends the **SUCI (Subscription Concealed Identifier)** instead. The SUCI holds the PLMN in plain digits and the MSIN either encrypted with the home network's public key or, with the **null scheme** this lab uses, in plain digits. After registration the AMF gives the phone a **5G-GUTI (5G Globally Unique Temporary Identifier)**. It is built from a **GUAMI (Globally Unique AMF Identifier)**, made of the PLMN, an 8-bit AMF Region ID, a 10-bit AMF Set ID and a 6-bit AMF Pointer, plus a 32-bit **5G-TMSI (5G Temporary Mobile Subscriber Identity)**. Phones use the GUTI on later contacts so that the permanent identity is not resent. Section 3.2.3 explains why the AMF's first GUAMI must carry the cell's PLMN.

Table 1-6: Identifiers and keys in this build. Values are the lab.env defaults; real cards and subscribers carry their own.

| Identifier | What it identifies | Format | Lab value | Stored in | Checked by |
|---|---|---|---|---|---|
| MCC | Country part of the network code | 3 decimal digits | `$MCC` = `001` | Inside the IMSI; gNB `plmn_list`; AMF lists; phone APN | Phone (network selection), gNB, AMF |
| MNC | Network within the country | 2 or 3 digits; the length is part of the value | `$MNC` = `01`, length 2 | As MCC, plus the SIM's `EF.AD` length and the gNB's `mnc_length` | Phone, gNB, AMF |
| PLMN ID | One mobile network | MCC + MNC | `001/01` | Everywhere above | Phone, gNB, AMF |
| MSIN | The subscriber within the network | Rest of the IMSI: 10 digits after a 2-digit MNC | `0000000101` for SIM1 | SIM; core subscriber record | UDM, through the IMSI |
| IMSI / SUPI | The subscription, permanently | Up to 15 digits; SUPI `imsi-` + IMSI | `$SIM1_IMSI`, `$SIM2_IMSI`, `$SIM3_IMSI` | SIM `EF.IMSI`; core record; OAI UE `uicc0.imsi` | AUSF and UDM (authentication) |
| SUCI | The SUPI as sent before registration | Scheme ID, PLMN, concealed or plain MSIN | Null scheme: MSIN in plain digits | Calculated by the phone or SIM | UDM, whose SIDF turns it back into the SUPI |
| 5G-GUTI | The subscriber, temporarily | GUAMI + 32-bit 5G-TMSI | AMF Region `2`, Set `1` (section 3.2.3) | AMF; the phone's memory | AMF |
| ICCID (Integrated Circuit Card Identifier) | The physical card | Usually 19 or 20 digits, starting `89`, last digit a Luhn check digit; printed on the card | None; read it with pySim (section 8.3) | SIM `EF.ICCID`; the card's printing | Not the 5G core; inventory only here (billing and eSIM systems do use it) |
| MSISDN | The dialling number | International format, up to 15 digits | `$SIM1_MSISDN` = `100101` | Core record; optional SIM copy | IMS and SMSC, for calls and SMS |
| IMEI / IMEISV (PEI) | The phone hardware | 15 digits (8-digit Type Allocation Code, 6-digit serial, check digit); IMEISV has a 2-digit software version instead of the check digit | Not configured | The phone | AMF may request it; not used for access here |
| K (Ki) | The subscriber's secret key | 128 bits, 32 hex digits | `$SIM_K` (public test value) | SIM secure storage, not readable; core record | AUSF/UDM with the SIM (5G-AKA) |
| OPc | Operator key combined with K | 128 bits, 32 hex digits | `$SIM_OPC` (public test value) | SIM; core record | AUSF/UDM with the SIM |
| AMF (Authentication Management Field) | A field inside the authentication token | 16 bits, 4 hex digits | `$SIM_AMF` = `8000` | Core record; SIM | The core writes it into the token; the SIM checks it during AKA |
| SQN | Freshness counter that blocks replayed challenges | 48 bits | Advances with each authentication | SIM; core record | SIM and UDM; a mismatch triggers resynchronisation |
| ADM, PIN, PUK | Card administration code; user unlock code; unblock code | ADM 8 bytes; PIN 4–8 digits; PUK 8 digits | From the card vendor; private | The card | The card itself |
| TAC | Tracking area | 24 bits | `$TAC` = `1` | gNB `tracking_area_code`; AMF `taiList` | AMF |
| TAI | Tracking area, globally | PLMN + TAC | `001/01`, TAC 1 | — | AMF |
| gNB ID | The base station | 22 to 32 bits | `$GNB_ID` = `0xe00`; simulated test gNB `0xe0f` | gNB `gNB_ID` | AMF (NG Setup) |
| NR Cell Identity (NCI) | The cell | 36 bits; by design its leading bits are the gNB ID | `$NR_CELL_ID` = `12345678` (see the warning below) | gNB `nr_cellid`; broadcast in SIB1 | Phone; AMF (location reports) |
| PCI | The cell's number in its synchronisation signals | 0 to 1007 | `$PCI` = `0` | gNB `physCellId` | Phone (cell search) |
| S-NSSAI | The slice | SST 8 bits + SD 24 bits | `$SST` = `1`, `$SD` = `000001` | gNB `snssaiList`; AMF `plmnList`; subscriber; UE request | AMF, NSSF, SMF |
| DNN | The data network | Text | `internet`, `ims` | Subscriber; SMF; phone APN; OAI UE `dnn` | SMF |
| IMPI / IMPU | IMS private and public identities | `IMSI@domain`; `sip:` and `tel:` addresses | Domain `$IMS_DOMAIN` | ISIM; PyHSS (Chapter 9) | S-CSCF |
| SPN / network name | Text shown on the phone | Text | `$NETWORK_NAME` | SIM `EF.SPN`; AMF network name | Nobody; display only |

Four warnings come straight from this table:

- **AMF has two meanings.** The 4-hex-digit Authentication Management Field (`8000`) is unrelated to the Access and Mobility Management Function at `$AMF_N2_IP`. Write the full name when it matters.
- **The default gNB ID and cell identity do not line up.** By design the NCI starts with the gNB ID. `lab.env` keeps OAI's sample `nr_cellid = 12345678`, which is `0xBC614E` and does not start with `0xe00`. OAI leaves the two independent and Open5GS accepts it, so the lab works. A bit-level check will therefore disagree. When you plan a real network, build the NCI from the gNB ID followed by a local cell number.
- **TAC has two meanings.** The Tracking Area Code (`1`) is unrelated to the 8-digit Type Allocation Code at the start of an IMEI, which identifies the phone model.
- **ICCID, IMSI and MSISDN are three different numbers.** The ICCID names the plastic card; the core never sees it. The IMSI names the subscription; the core authenticates it. The MSISDN is the dialling number; only IMS and SMS use it. Changing one never changes the others.

Table 1-7: One PLMN, many spellings. Each file has its own type rules; copying one file's spelling into another breaks it.

| Where | How 001/01 is written |
|---|---|
| `lab.env` | `MCC=001`, `MNC=01` (shell strings; leading zeros kept) |
| Open5GS Helm values | `plmn_id: {mcc: "001", mnc: "01"}` (quoted strings) |
| OAI gNB file | `mcc = 1; mnc = 1; mnc_length = 2;` (integers, plus an explicit length) |
| SIM card | IMSI digits beginning `00101` in `EF.IMSI`, with `mnc_len` 2 in `EF.AD` |
| OAI UE file | `imsi = "001010000000103";` (the whole IMSI as a string) |
| Phone APN screen | MCC `001`, MNC `01` |
| IMS domain | `ims.mnc001.mcc001.3gppnetwork.org` (MNC padded to three digits) |

**Check.** These read-only checks need only `lab.env`, and for the second, section 2.5's rendered files.

1. Split SIM1's IMSI into its parts, and confirm it starts with the lab PLMN:

   ```bash
   # on any host with lab.env
   source ~/lab.env
   printf 'MCC=%s MNC=%s MSIN=%s\n' "${SIM1_IMSI:0:3}" "${SIM1_IMSI:3:${#MNC}}" "${SIM1_IMSI:$((3 + ${#MNC}))}"
   test "${SIM1_IMSI:0:$((3 + ${#MNC}))}" = "$MCC$MNC" &&
     printf '%s\n' 'PASS: SIM1 IMSI starts with the lab PLMN'
   ```

   You should see:

   ```text
   MCC=001 MNC=01 MSIN=0000000101
   PASS: SIM1 IMSI starts with the lab PLMN
   ```

2. After section 2.5, read the gNB's spelling of the same PLMN:

   ```bash
   # on the core server, after section 2.5
   grep -E 'plmn_list|tracking_area_code|gNB_ID|nr_cellid|physCellId' "$GNB_CONF"
   ```

   You should see:

   ```text
       gNB_ID    =  0xe00;
       tracking_area_code  =  1;
       plmn_list = ({ mcc = 1; mnc = 1; mnc_length = 2; snssaiList = ({ sst = 1; sd = 1; }) });
       nr_cellid = 12345678L;
         physCellId                                                    = 0;
   ```

   The gNB file writes MCC `001` as the integer `1` and relies on `mnc_length = 2` to restore the MNC's two digits. The slice's SD `000001` appears as `sd = 1`.

**If it goes wrong.** An IMSI that does not start with `$MCC$MNC` belongs to another network; the phone may never select the cell. A gNB `mnc_length` of 3 for a two-digit MNC makes the cell advertise a different PLMN. A phone that registers and then keeps re-registering may hold a GUTI from the wrong PLMN (section 3.2.3). `Authentication failure` with the correct IMSI points to K, OPc or the SQN, not to the ICCID or MSISDN (section 8.2).

> **With an AI agent.** Identity checks suit an agent well, provided it sees no secrets.
>
> ```text
> Compare the PLMN, MNC length, TAC, slice and DNN across these files:
> ~/lab.env, $GNB_CONF and the rendered Open5GS values. Report each value as
> each file spells it, and any disagreement. Do not read secrets/, SIM key
> files or subscriber records, and do not edit anything.
> ```
>
> Check its comparison against Table 1-7 yourself. Never give an agent K, OPc, ADM, PIN or PUK values. Give it the variable names instead.

## 1.8 Hardware: buy for the timing and the complete RF chain

**What we are doing.** We are turning the design into an equipment inventory. **Sizing** means allocating compute, memory, storage, interfaces and power for the actual workload. An **SDR (software-defined radio)** is hardware whose waveform is substantially generated or interpreted by software. Its advertised frequency range is only one part of a usable radio chain.

**Why.** The original lab progressed with reused servers, workstations and a laptop, but reuse exposed limits in power, USB layout, cooling and storage. A cheap board is not a cheap system if the host cannot meet its sample deadlines or the only antenna does not cover the band. Plan the entire path from database disk to antenna connector.

### 1.8.1 The core server

For option B, the deployment guide recommends at least eight cores, 16 GB RAM, an **SSD (solid-state drive)** and **1 GbE (one-gigabit Ethernet)**. Those are a baseline recommendation from the kit, not a measured capacity guarantee for every feature in the book. Multimedia containers, database startup, monitoring, image loading and backups add demands beyond a quiet one-phone data session. More headroom is valuable if you intend to keep long log histories or explore Chapter 11.

Do not size only from the sum of small idle-process readings. The current-state record notes an AMF peak of 1530 MiB and a P-CSCF footprint around 1.3 GiB in its default configuration. **MiB (mebibyte)** and **GiB (gibibyte)** are binary memory units. A generic 256 MiB cap would therefore fail those observed cases. A **resource request** tells Kubernetes what capacity to reserve for scheduling; a **resource limit** constrains consumption. Requests are not a guarantee that total simultaneous limits fit in RAM.

Use reliable storage and enough space for databases, container images, build/cache artefacts if retained, logs and a protected restore copy. Do not confuse a second partition with an off-host backup. A **backup** is a recoverable copy kept to restore lost or damaged state; a **restore test** verifies it can actually recover the required data. The initial local-path design binds persistent data to the single server. Chapter 11 adds replicated storage only after the simpler path is understood.

Provide a wired lab connection, console/recovery access and a power plan. A **UPS (uninterruptible power supply)** can bridge some power interruptions, within its rating and runtime. A server with two supply modules is not power-redundant if only one has AC power. The current-state notes identify precisely that sort of physical limitation and an outstanding boot-prompt issue. Remote reboot is not a safe test until someone has verified the machine can boot unattended and can recover it physically if needed.

### 1.8.2 The RAN host

The kit's RAN baseline is x86-64 with **AVX2 (Advanced Vector Extensions 2)** and at least four fast cores; its more demanding single-box sizing gives OAI roughly six to eight fast cores of its own. **x86-64** is the processor architecture; AVX2 provides vector instructions used by the signal-processing implementation. **Vector instructions** operate on several values in one instruction. Do not assume a small ARM board or a VM exposing limited CPU features can run the pinned binary unchanged.

Fast cores and sustained clock matter more than a large thread count on a marketing sheet. The radio processes samples against recurring deadlines. **Real-time** here means that missing a deadline can invalidate the signal even if the average CPU utilisation looks acceptable. **Throttling** reduces processor speed because of thermal, power or policy constraints. A quiet, cool machine can still be power-limited by its supply.

The 68 **W (watt)** dock incident is the concrete example: all processor cores were constrained to 400 **MHz (megahertz)** and the gNB produced timestamp errors. A watt measures power; a MHz is a million cycles per second. The full-power charger restored the intended operating conditions for that host. A governor setting did not override the inadequate supply condition. Budget the actual charger, cooling and stable mains arrangement, not only the laptop. On a shared core/radio machine, assign cores deliberately and measure under load.

Provide the USB mode and topology the SDR needs. **USB 3** is the high-speed USB generation used by the bladeRF sample path in this build. A **root hub** is the host controller's upstream USB hub; two visible sockets can share the same controller resources. Plan a suitable root path per board, short sound cables, adequate power and strain relief. A “blue port” is an observation from the old hardware, not a universal protocol test. Chapter 6 verifies negotiated speed with `lsusb -t` on the actual machine.

The kit contains builds for several Linux distributions, but the pinned source and dependencies remain the authority. A **kernel** is the operating-system component managing hardware and scheduling. Its configuration must support SCTP and the selected device access. Do not buy a host on the assumption that every distribution, kernel and third-party driver combination has been validated. Chapter 4 establishes the build and simulated radio gate before physical hardware enters the path.

### 1.8.3 SDR families: a preview, not a compatibility promise

The recorded physical build uses a bladeRF1 x40 with the native OAI driver. **bladeRF** is one SDR family; **USRP (Universal Software Radio Peripheral)** and **LimeSDR** are other families covered as planning alternatives. They differ in supported bands, sample transport, clocking, channel count, host libraries, FPGA requirements and driver maturity. Chapter 6 owns the exact tested commands and limitations for the selected family.

Keep three procurement routes visible: a bladeRF-class split-8 SDR, a USRP-class split-8 SDR, or a compatible O-RU driven by OAI `fhi_72`. LimeSDR is another split-8 implementation, with its own build limitations in Chapter 6. Section 1.8.8 checks each radio's frequency reach; section 1.8.9 explains why the O-RU route needs a different host/network budget. An O-RU model's supported band, bandwidth and duplex mode are procurement constraints just as an SDR's tuner limits are.

For each proposed board, check full-duplex operation for the intended band, required sample rate, host connection, receive/transmit frequency coverage, supported OAI driver and library version, and power/cooling. **Full duplex** means transmitting and receiving concurrently. **FDD (Frequency Division Duplex)** separates downlink and uplink frequencies; **TDD (Time Division Duplex)** separates them in time. A radio that tunes to a frequency does not thereby implement all required switching or streaming behaviour for a selected duplex mode. The fault register records trouble with one TDD driver path and a move to the FDD path used by this edition.

The example cell uses band n1 FDD with **SCS (subcarrier spacing)** of 15 **kHz (kilohertz)** and 52 **PRBs (Physical Resource Blocks)** in a nominal 10 MHz channel, sampled at 15.36 million complex samples per second. One kHz is a thousand cycles per second. **Numerology** selects the NR subcarrier-spacing family; `$NUMEROLOGY=0` corresponds to this 15 kHz example. A PRB contains 12 subcarriers. Multiplying 52 by 12 by 15 kHz gives 9.36 MHz of resource-grid width; the nominal channel is 10 MHz because channel planning includes guard space. The short comment in `lab.env` is shorthand and must not be read as the dimensionally incorrect expression “52 times 15 kHz equals 10 MHz”.

`$DL_FREQ_HZ` and `$UL_OFFSET_HZ` describe the example carrier centre and paired uplink offset. Their defaults describe downlink 2164.85 MHz and uplink 1974.85 MHz, separated by 190 MHz. **MHz (megahertz)** means a million cycles per second; **Hz (hertz)** is one cycle per second. `$SSB_ARFCN`, `$DL_POINTA_ARFCN` and `$UL_POINTA_ARFCN` describe frequency references in **ARFCN (Absolute Radio Frequency Channel Number)** form: 432970, 432034 and 394034 respectively for this example. **Point A** anchors the radio resource grid. The SSB frequency reference and carrier-centre description are not interchangeable fields. Chapter 5 makes a measured, authorised choice; Chapter 6 reconciles every related radio parameter. Do not transmit the example channel just because its values are complete.

For TDD n78 the UL/DL frequency grid is shared, so the FDD -190 MHz offset is replaced by zero, and an explicit time pattern is required. Section 4.9.2's separate simulation example uses 30 kHz/106 PRB; it is not a small band-name edit to this 15 kHz/52-PRB file. Its success would still leave switching, containment, neighbour timing and antenna coverage to conducted/OTA hardware checks.


### 1.8.4 Antennas, attenuation, phones and cards

Buy antennas that cover both intended directions of the FDD band, with compatible connectors, known gain and a mounting plan. **Antenna gain** describes directional concentration relative to a reference; it contributes to radiated power and exposure calculations. A wide advertised range does not prove acceptable performance at every frequency. Account for cable loss, connector loss and the authorised radiated-power limit.

For cabled tests, obtain 50-ohm coaxial cables, terminations and attenuators with appropriate frequency, power and input ratings. A **termination** absorbs a transmitter's output without deliberately radiating it. A **50-ohm** chain matches the impedance expected by this equipment. Never connect a transmitter directly to a receiver without the calculated attenuation. A variable gain setting is not a substitute for protecting the receiver against the maximum plausible output during startup or an error. Plan the complete bidirectional path, not only the downlink.

One SDR is enough for the physical gNB. A second compatible board enables the Chapter 7 software-UE test and can serve receive-only survey tasks when correctly assigned. Keep its `$UE_SDR_SERIAL` distinct from `$SDR_SERIAL`. Assigning a label in a spreadsheet does not stop a program opening the wrong device; Chapter 6 uses actual idle-device enumeration. Never probe the board while a gNB owns it.

Have two suitable commercial devices for phone-to-phone voice/video verification. The record includes a Xiaomi 17 and a Samsung Galaxy Tab SM-X216B. Their successful history is useful evidence, not a guarantee for every firmware release or regional variant. Confirm SA, the selected NR band, IMS/voice support and the intended card format. Reserve a separate subscriber identity for the software UE so it cannot displace a live phone's registration.

Use programmable test cards supplied with the credentials and documented write capabilities needed for the later procedure, plus a compatible **PC/SC (Personal Computer/Smart Card)** reader. **pySim** is the card tooling inspected for this kit. It can read and modify supported card files when the required access is available; an ordinary operator-issued SIM is not thereby programmable. A wrong administration-code attempt can reduce a retry counter. Do not trial likely codes or let an agent guess them. Chapter 8 starts with a read and a protected record before any write.

### 1.8.5 What our lab looked like

The simplest useful description is a server running the core and multimedia workloads, a laptop or desktop next to a USB SDR, suitable antennas or a controlled cabled path, and two test devices. Later, a second compute/radio-capable machine supplied another site and part of the resilience design, while a lightweight remote machine served as a transport/control-plane participant. The administration laptop did not become an unlimited spare cluster worker merely because it could reach everything.

This matters because the build was not discovered only on a large integrated appliance. Ordinary machines exposed ordinary limits: an insufficient charger, USB links negotiating the wrong mode, thermal stress, mismatched antenna coverage and storage tied to one host. The remedies are reproducible planning and checks, not a claim that the same equipment list will behave identically in every room.

Use the Chapter 2 bench layout. Put the core server and the RAN host on the lab switch. Place the SDR beside the RAN host and connect it to that host's planned USB 3 port. Use the RAN host's full-power charger and keep two test devices nearby. At the SDR, fit the band-appropriate antennas for the authorised OTA mode or label the rated cabled paths as described in section 1.8.7. Keep unused transmit ports on rated 50-ohm loads.

### 1.8.6 Duplex: FDD or TDD

**What we are doing.** We are deciding how a cell supports conversations in both directions. **Duplexing** is the arrangement that lets downlink, from network to UE, and uplink, from UE to network, share the radio system. It does not mean a phone always sends the same number of bits that it receives. A downloaded video still needs uplink acknowledgements and control. A camera sending video still needs downlink grants and feedback. Both directions must work even when the application appears one-way.

**Paired spectrum** allocates two related frequency ranges, one per direction. FDD uses this arrangement. Our n1 example has downlink centre `$DL_FREQ_HZ=2164850000` Hz and uplink centre `2164850000 + (-190000000) = 1974850000` Hz. Those are separate signals, 190 MHz apart. They can be active at the same instant. A **duplexer** is a frequency-selective component separating the two bands at a shared antenna. Separate antennas can also be used, but they still require adequate isolation so the local transmitter does not overwhelm its own receiver.

**Unpaired spectrum** provides one frequency block used in both directions at different times. TDD uses that arrangement. The gNB transmits during downlink resources and receives during uplink resources; the UE does the reverse. The entire cell follows the announced pattern. Setting a band number alone does not schedule those direction changes. A TDD configuration needs a coherent frequency grid, time pattern, random-access opportunities and processing/feedback timing.

Table 1-8: Band examples for duplex choice. These names identify standard band arrangements, not authority to transmit in those bands at your site.

| Arrangement | Band examples | Main planning consequence |
|---|---|---|
| FDD, paired | n1, n3, n7, n28 | Reserve and survey both paired directions; check simultaneous radio streaming and front-end isolation. |
| TDD, unpaired | n77, n78, n40, n41 | Reserve and survey the shared block; choose direction pattern, switching margin and neighbouring-network synchronisation. |

**Why.** A lab can have a core that accepts subscribers and a radio that tunes to the proposed frequency, yet no usable cell. Fault R3 records about 17,000 receive overruns on our n78 bladeRF trial; the consolidated account says more than seventeen thousand. An **RX overrun** means receive samples were not delivered/consumed as required. The fault register attributes that trial to TDD switching on that driver path. The available antennas also did not cover 3.6 GHz, fault R4. Those are two separate reasons the trial did not establish n78 handset interoperability. Our later n1 FDD stream ran cleanly for a documented 150-second check. That is why this book's demonstrated physical baseline is n1 FDD. It is not evidence that all bladeRF models or drivers fail TDD, and it is not a successful n78 result.

**Slots, symbols and the switching interval.** A **symbol** is one timed unit of the multicarrier waveform. **OFDM (Orthogonal Frequency Division Multiplexing)** carries parallel subcarriers in each symbol. A **cyclic prefix** is the repeated portion added to help reception in delayed paths. With the normal prefix used in these examples, a **slot** contains 14 symbols. **Numerology** selects subcarrier spacing and slot duration. Our n1 example uses 15 kHz spacing, numerology 0, with 1 ms slots. The n78 reference uses 30 kHz spacing, numerology 1, with 0.5 ms slots. A **frame** lasts 10 ms; a **subframe** lasts 1 ms. Do not equate a slot with a millisecond after changing numerology.

The reference n78 pattern has a 5 ms period, ten slots at 30 kHz. It contains seven full downlink slots, a **special slot** with mixed direction and switching time, then two full uplink slots: `DDDDDDDSUU`. Within the special slot, six symbols are downlink, four are reserved between directions and four are uplink. The **guard period** is the interval that lets previous transmissions clear and the RF chain switch before the next direction is received. It must cover the actual equipment and propagation constraints. It cannot be recovered for user traffic merely by labelling it “unused”.

![Figure 1-8: FDD frequency pairs and TDD time allocation](images/diagrams/ch01-fdd-vs-tdd.svg)

*Figure 1-8: Our n1 frequencies occupy separate paired paths. The n78 reference's 5 ms pattern is seven downlink slots, one special slot and two uplink slots. Colours distinguish directions and the guard interval, not measured traffic.*

Count the reference's resources explicitly. There are `10 × 14 = 140` symbols. Downlink has `7 × 14 + 6 = 104`; uplink has `2 × 14 + 4 = 32`; guard has `14 - 6 - 4 = 4`. Thus the time fractions are `104/140 = 74.29%`, `32/140 = 22.86%` and `4/140 = 2.86%`. This is a symbol allocation, not a promised data-rate split. Synchronisation, broadcast, control, reference signals, error coding and retransmissions consume capacity too. The pattern comes from both OAI reference files used in section 4.9.2, rather than a pattern invented to match a desired throughput.

**Neighbours and synchronisation.** **Synchronisation** means aligning the relevant time references. Nearby TDD networks need compatible frame boundaries and direction patterns, including the transition. Otherwise a powerful neighbouring gNB can transmit downlink while our gNB is trying to hear a much weaker UE uplink. That is **cross-link interference**, interference between opposite link directions. Sharing a clock while using incompatible slot patterns is insufficient. Sharing a pattern while drifting in time is also insufficient. Coordinate with the responsible network operators through the site's authorised process. A single simulated cell tests neither that coordination nor the accuracy of a physical clock source.

**Capacity, latency and feedback.** **Capacity** is the traffic the scheduled resources can carry under specified conditions. FDD offers concurrent frequency resources in both directions; it does not require the same utilisation or application rate in each. TDD permits a larger downlink allocation when downloads dominate, but that removes time from uplink or guard resources. An uplink-heavy experiment may need a different pattern. More nominal channel width alone does not tell you which application direction improves.

**Latency** is elapsed time along a defined path. A packet can wait for the next permitted direction in TDD. Control responses must wait too. **HARQ (Hybrid Automatic Repeat Request)** combines error coding with feedback and retransmission. An **ACK (acknowledgement)** reports successful reception; a **NACK (negative acknowledgement)** asks for another attempt. A downlink block needs an available uplink feedback opportunity after UE processing; an uplink block needs appropriately timed grants and later retransmission opportunities. OAI and the UE must agree on these relationships. A simulated cell can therefore synchronise but fail access or stall data because its timing is inconsistent. There is no defensible universal “TDD adds this many milliseconds” number here; it depends on pattern, scheduling, numerology, processing and retransmissions. Measure both traffic directions and record the pattern with the result.

**Radio requirements.** FDD requires **full-duplex streaming**, simultaneous transmit and receive sample transfer at the chosen rates, plus RF isolation. Check the complete path: board channels and converters, host bus, driver buffering, processor deadlines, filters and antenna arrangement. A board advertised as transmit/receive capable may not sustain the required concurrent streams. TDD needs fast, predictable TX/RX switching and timestamp alignment to the configured slot/symbol boundary. A shared antenna may need a switch rather than an FDD duplexer, but switching logic and settling time become critical. Two physically separate cabled paths do not remove TDD scheduling or driver timing. Simulation passes through neither hardware constraint; a conducted test exercises them without needing a coverage experiment.

**Handset support.** A phone must support the actual band in SA operation and the configured channel/numerology, as well as the subscriber identity and services. **Band support** means more than a marketing statement that the phone is “5G”. Check the exact regional model's capability documentation, then demonstrate it in the screened or authorised test. A phone that works on n1 does not thereby work on n78. An n78 phone does not thereby support our n1 pairing. Carrier policy can still prevent access even when the frequency hardware is suitable, as Chapter 8 explains. Record the exact model and software version privately with the test; publish only sanitised device descriptions.

**How to choose.** First choose among the spectrum arrangements actually available to the site, rather than among radios already in a shopping basket. Then check the phone, front end, driver and compute path. For paired authority and demonstrated hardware, n1 FDD is this book's conservative baseline. For an authorised unpaired block, TDD is a valid design direction, but treat switching, neighbour timing and phone support as independent open gates. Validate the entire n78 configuration in rfsim first, then on a calculated conducted path, then OTA after the survey. Do not translate n1 to n78 by changing only `$NR_BAND` and setting the FDD offset to zero.

This choice extends beyond those two examples. Section 1.8.8 covers one-direction supplementary bands and higher-frequency bands. Use Chapter 5 section 5.3.5 for the complete source-derived list and section 5.8.5 for the any-band planner. Chapter 6 section 6.14 explains OAI's band-derived duplex decision, the paired/unpaired random-access tables and removal of a leftover TDD block from an FDD configuration. Its section 6.13 supplies the three-mode commissioning procedure, section 6.15 checks radio reach, and section 6.16 adds the O-RU's timing requirements.

> **With an AI agent.** Give it the two OAI reference configurations, the public band/phone specifications and your proposed direction requirements. Keep permission read-only.
>
> ```text
> Compare n1 FDD with this n78 TDD plan. Recompute slot/symbol allocation,
> identify the guard interval and list the SDR streaming/switching and phone
> support gates. Separate the failed n78 trial from the successful FDD record.
> Do not choose an authorised frequency, alter lab.env, operate hardware or
> contact neighbouring networks. Return source anchors and unverified items.
> ```
>
> The human verifies the actual spectrum rights, neighbour agreement and hardware/handset evidence.

### 1.8.7 Test modes

**What we are doing.** We are buying and validating the path appropriate to each evidence level. A **coaxial cable** carries RF between an inner conductor and surrounding screen. **SMA (SubMiniature version A)** names the threaded connector family used on many lab RF parts; check the actual connector and gender rather than forcing an adapter. A **DC block** passes RF while preventing a direct-current path. A **splitter/combiner** divides or joins RF paths with specified loss, matching, isolation and power limits. A **coupling antenna** transfers the screened field to a phone inside an **RF shield box**. None of these names is itself a rating.

**Why.** Simulation is the first complete software gate, conducted work isolates hardware from the room, and OTA adds the room and outside networks. Each new mode introduces an uncertainty deliberately. If a software UE cannot establish a session in rfsim, a higher-power radio will not fix the core configuration. If it passes rfsim but misses hardware sample deadlines, a phone in a different room is a poor first diagnostic. If conducted works but OTA fails, antennas, interference and propagation become useful suspects. The sources contain UERANSIM core tests, OAI rfsim tests and OAI UE/phone OTA tests; they contain no cabled run.

![Figure 1-9: Three UE-to-gNB paths with common core gates](images/diagrams/ch01-test-modes.svg)

*Figure 1-9: Substitute the radio path while retaining NG Setup, registration, packet-session and bound-traffic gates. Phone containment replaces accessible UE connectors with coupling antennas inside a shield box. The conducted path is a proposed method, not a reported lab run.*

**Before you start.** Pass Chapter 0's safety planning. Have the selected FDD or TDD arrangement, the actual number of active TX/RX ports, manufacturer's output/damage/working limits and a means of measuring or conservatively bounding output at each proposed gain. **Power rating** is the permitted dissipation or input under stated conditions, not the attenuation value. **RSRP (Reference Signal Received Power)** is the measured power associated with the cell's reference signals. **SNR (Signal-to-Noise Ratio)** compares received signal with noise. Both help calibration, but a software reading is not protection against receiver damage before the software starts.

Table 1-9: Conducted bill of parts for an initial one-channel gNB and one-channel software UE. Multiply paths for additional independent ports. Obtain quotations for parts that cover the required frequencies and ratings.

| Item | Initial quantity / purpose | Specification to record before purchase |
|---|---|---|
| 50-ohm SMA coax and necessary adapters | Two complete FDD direction paths; enough short links for each pad and block | Both actual frequencies, connector gender, insertion loss, cable power and mechanical strain. TDD parts cover its one shared band. |
| Fixed attenuators | A rated cascade in **each** TX-to-RX path, with enough extra loss for a safe starting point | Attenuation tolerance versus frequency, peak/average input rating, maximum dissipation, matching and connector rating. Use the calculation below, not a universal pad count. |
| DC blocks | One per path where the connected equipment's DC/bias arrangement requires isolation | RF frequency range, voltage rating, insertion loss and power handling. Check manuals; do not defeat a required bias feed accidentally. |
| 50-ohm loads | One for every unused active or potentially active RF port | Frequency range, power rating and connector. A dust cap is not a load. |
| Splitters/combiners or switches | Only when the port arrangement needs shared paths, especially TDD or phone coupling | Insertion loss and port isolation at the actual band, sum input power, unused-port termination and switching timing/control. Never rely on nominal split loss for protection. |
| RF shield box with coupling antennas | One for each simultaneously active phone requiring containment | Isolation at both n1 frequencies or the n78 block, feedthrough filtering, closed-lid operation, repeatable phone position, antenna coverage, leakage verification method. |
| RF level-measurement path | A suitable instrument or a documented conservative bound for every transmitter setting | Input protection, calibration, bandwidth and peak measurement method. Include instrument pads/couplers in its own safety budget. |

**Steps.**

1. **Simulated:** buy no RF parts to pass sections 3.7.3–3.7.5 and 4.6–4.9. Use one unique software subscriber, then the OAI sample path. UERANSIM bypasses PHY, so its success is a core acceptance milestone. OAI's `--rfsim` processes the waveform but does not impose the SDR clock's real-time deadlines. Use the n1 FDD reference first; section 4.9.2 supplies the n78 TDD extension with a separate configuration. Neither simulator tests a handset's actual antenna, firmware or carrier policy. UERANSIM also does not supply OAI's E2 controller agent.

2. **Cabled / conducted:** compute both direction budgets before assigning gains. Use the worst credible output at a given setting, the minimum guaranteed attenuation after tolerance, and the receiver's most restrictive bound. For one illustrative DL path, assume measured TX output 0 dBm, two 30 dB pads, and measured cable/block loss 2 dB. Then `P_RX_DL = 0 - 30 - 30 - 2 = -62 dBm`. For an illustrative UL source bounded at +10 dBm through that chain, `P_RX_UL = +10 - 30 - 30 - 2 = -52 dBm`. If the receiver's documented working interval were -90 to -30 dBm and its damage bound were -10 dBm, those example values would lie inside that assumed working range and 52/42 dB below damage respectively. These assumed limits are not bladeRF or phone specifications. Replace every input with evidence for the actual devices before use.

   Check the first pad's dissipation too. Convert power using `P_mW = 10^(P_dBm/10)`. At +10 dBm, input is 10 mW. After a 30 dB pad, output is `10/1000 = 0.01 mW`; the pad dissipates `10 - 0.01 = 9.99 mW`. A quoted 0.25 W pad is 250 mW at its specified conditions, comfortably above that illustrative average dissipation, but peak power, temperature derating and mismatch still require checking. At +30 dBm the source is 1000 mW, so the same first pad would dissipate about 999 mW and would exceed a 0.25 W rating. Putting another pad downstream cannot rescue an overloaded first pad. The number printed “30 dB” says nothing about this wattage.

   > **Not verified in our lab:** Check both directions against your equipment ratings and measure the receive levels on your first conducted run.

   For a shield-box phone path, extend the arithmetic with measured coupling loss and every splitter/combiner/feedthrough loss. Use `P_RX = P_TX - fixed attenuation - cable/block loss - coupling loss` when coupling loss is expressed as a positive loss. Do the reverse phone-to-gNB budget using the maximum phone TX output, not a hoped-for idle level. Phone placement changes coupling, and a phone can raise power during access. If combining sources, account for the sum power at shared components and the worst leakage into another receiver. With TDD, a time-average duty cycle does not reduce the peak input when its transmit slot occurs.

   With both transmitters off, lay out two labelled FDD paths. Run **DL** from gNB TX through the rated fixed attenuators to UE RX. Run **UL** from UE TX through its own rated attenuators to gNB RX. Put the first pad near each TX port and check the attenuation and power rating printed on each pad against the budget. Use compatible 50-ohm coax and adapters, fit DC blocks where the equipment manuals require them, and terminate unused RF ports with rated 50-ohm loads. For the phone option, label the path through the filtered shield-box feedthrough to the internal coupling antenna and close the lid before the test.

3. Start calibration with the largest planned fixed attenuation, correctly rated and already connected, and the lowest reviewed TX setting. Follow section 0.4.1's power order. Read RSRP/SNR, synchronisation and errors without adjusting several controls at once. Stop transmitters before changing fixed pads. Decrease attenuation in recorded increments only until stable decoding and useful headroom coexist; record each input level and response. If the receiver saturates or the calculated upper bound is approached, stop and restore more attenuation. If it does not synchronise, check port direction, band, grid, TDD pattern and clocks before removing protection. Record separate DL and UL results. A downlink-only synchronisation screenshot cannot close the UL gate.

4. Put the resulting measured settings in your own `~/lab.env`. Empty defaults deliberately prevent blind use of an arbitrary number:

   ```bash
   # on the RAN host; only after the human completes and records the conducted budget
   source ~/lab.env
   : "${CABLED_TX_ATT:=}"
   : "${CABLED_RX_GAIN:=}"
   : "${CABLED_UE_TX_GAIN:=}"
   : "${CABLED_UE_RX_GAIN:=}"
   export CABLED_TX_ATT CABLED_RX_GAIN CABLED_UE_TX_GAIN CABLED_UE_RX_GAIN
   test -n "$CABLED_TX_ATT" && test -n "$CABLED_RX_GAIN" &&
     test -n "$CABLED_UE_TX_GAIN" && test -n "$CABLED_UE_RX_GAIN" &&
     printf '%s\n' 'PASS: measured conducted gain settings supplied'
   ```

   You should see:

   ```text
   PASS: measured conducted gain settings supplied
   ```

   Without measured assignments the block returns non-zero and prints no PASS. Enter the measured numbers in `~/lab.env`, then source it again; this chapter supplies no guessed numeric gain. The four settings mean gNB transmit attenuation, gNB receive gain, software-UE transmit gain and software-UE receive gain. They are driver controls whose mapping to dBm must be measured; they are not receiver input powers. The installed launcher uses `--tx-att` and `--rxgain`, whereas the UE parser uses `--ue-txgain` and `--ue-rxgain`. On the kit's bladeRF path, the launcher describes TX gain as `73 - TX_ATT`; that relation still does not calibrate output power.

5. **Over the air:** retain the successful software and core configuration, then apply Chapters 5–7's authorised RF chain, host and radio gates. The gNB launcher command is the one in Table 1-1; it does more than open a radio, so read its source and the Chapter 6 adapter before using it. Cabled and OTA use the same physical backend; cable removal is not a software flag. FDD retains two frequency directions and isolation; TDD retains the validated slot pattern and adds physical switching and neighbour timing. With phones, repeat registration, packet sessions and bound-service checks on the exact model. Neither a different band's result nor a simulator throughput is a substitute.

**Check.** The plan must identify which mode closes each gate, and list the evidence still absent. Conducted hardware acceptance needs two checked budgets, rated components, containment/leakage inspection, recorded gains, stable sample processing, UE registration and actual two-direction traffic through the UPF. **UPF (User Plane Function)** is the core's subscriber-packet forwarder. Mark conducted “not run” until those records exist. OTA acceptance additionally needs written authority, the survey and actual antenna-path evidence. The planning command above checks only that settings are present; it certifies none of the physical observations.

**If it goes wrong.** A pad becomes hot: disable TX, recalculate dissipation at its input and check actual output and rating. Good DL but no UL: inspect the reverse budget and ports, then access/timing logs. A phone works with the lid open only: do not continue radiating; fix the enclosure coupling and isolation procedure while transmitters are inactive. TDD overruns after a successful FDD run: retain that as a separate driver/timing failure, as faults R3/R4 taught us, rather than weakening attenuation. Missing quotations: explicitly defer physical procurement and continue simulation.

> **With an AI agent.** Supply public datasheets, the selected duplex mode, recorded output measurements and the proposed bill of parts. Allow only planning-file edits.
>
> ```text
> Calculate worst-case DL and UL receiver inputs, first-pad dissipation and
> shared-port exposures for this conducted chain. Explain every assumption,
> component rating and calibration gate. Keep all unmeasured values marked.
> Do not operate devices, change gain/frequency, transmit, purchase parts or
> join the live AMF. Return the full calculation and missing measurements;
> require the human to check the physical chain and leakage before launch.
> ```
>
> Accept arithmetic and source anchors. The human checks ratings, connectors, gain calibration, containment and the actual traffic gates.

### 1.8.8 Which band? FR1, FR2 and the band classes

**What we are doing.** We are selecting a band through `$NR_BAND`, then checking whether the whole system can use it. **FR1 (Frequency Range 1)** is NR's lower frequency range from 410 MHz to 7.125 **GHz (gigahertz)**; one GHz is a billion cycles per second. **FR2 (Frequency Range 2)** contains the higher-frequency NR bands, including n257–n262. Section 5.3 gives the FR2-1 and FR2-2 limits. **mmWave (millimetre wave)** is the common name for this radio class, including the approximately 28 GHz examples even though their wavelength is slightly longer than a centimetre. Frequency range and duplex class answer different questions: FR1 includes FDD, TDD and supplementary bands; the terrestrial FR2 examples here are TDD. FR2 does not mean “any TDD cell”.

**Why.** n1 is our historical physical example; n78 is the TDD teaching example. Neither is a requirement for another lab. The useful selection is the intersection of **authorised spectrum**, **OAI implementation**, **radio/front-end reach** and **handset SA capability**. An empty intersection means changing the plan before buying hardware. A printed band number proves only that the source recognises that entry. The full table belongs to [section 5.3.5, Table 5-1](05-spectrum-survey-and-radio-planning.md#535-every-nr-band-fr1-fr2-sdl-sul-shared-and-satellite); the frequency/grid procedure belongs to [section 5.8.5](05-spectrum-survey-and-radio-planning.md#585-plan-a-cell-in-any-band-with-ch05-bandspy). This section supplies the purchasing and deployment decision, rather than another copy of that table.

**Before you start.** Use the public planning values and exact candidate model specifications. The source-inspection command below requires Chapter 4's restored OAI tree; until then source support is an open gate. No live-core window or hardware access is needed for this planning check.

**Steps.**

1. **Start with the variable and the source.** For a proposed band `b = NR_BAND`, obtain every row for `b` from `common/utils/nr/nr_common.c::nr_bandtable[]`. Its columns are band, UL minimum/maximum, DL minimum/maximum, UL/DL channel-number steps, UL/DL reference channel numbers, and channel raster. Frequencies in this C table are in kHz, so divide them by 1,000 for MHz. A **channel raster** is the permitted spacing/alignment of channel-reference frequencies. A **synchronisation raster** is the separate set of SSB reference positions a UE searches. The neighbouring `sync_raster[]` supplies those positions and their permitted SSB spacings; **GSCN (Global Synchronisation Channel Number)** numbers them. Neither raster is the carrier's channel bandwidth.

For any candidate, first classify the non-zero direction ranges. Two distinct non-zero ranges describe a paired FDD arrangement; equal non-zero ranges describe TDD; a missing UL range is SDL; a missing DL range is SUL. **SDL (Supplementary Downlink)** adds downlink resources to a supported serving arrangement. **SUL (Supplementary Uplink)** adds an uplink, often at a lower frequency, to a supported serving arrangement. They do not independently supply the two-way initial-access cell built in this book. An **anchor** is the serving carrier/connection supplying the complementary control and access relationship. Do not put a zero-frequency “uplink” into a standalone SDL file, or invent an SSB for a SUL-only band.

For ordinary paired planning, write `f_UL = f_DL + Δf`, where `Δf` is the **signed duplex offset**, in the same units. Derive it from the selected band's paired mapping, not from n1's negative offset. For TDD write `f_UL = f_DL`, then plan the direction pattern and switching guard. For a nominal channel width `B`, require `f_c - B/2` and `f_c + B/2` to lie inside the authorised allocation and the applicable band in **each** direction. Also check the occupied resource grid: `B_grid = 12 × N_PRB × SCS_KHZ × 1,000` Hz. The nominal channel must provide the prescribed guards around that grid. Some bands have asymmetric direction ranges or additional combination restrictions; subtracting the two lower edges does not prove that every DL channel has a corresponding usable UL channel. Chapter 5's planner checks its source tables and grid arithmetic; standards, permitted bandwidths and the site's allocation remain independent checks.

After Chapter 4 has restored the source, inspect your selected band without opening a radio:

```bash
# on your workstation or the RAN host; source inspection only
source ~/lab.env
python3 "$KIT/book/tools/ch05-bands.py" band "$NR_BAND"
```

You should see with the supplied n1 default:

```text
n1: FR1, FDD
  UL 1920-1980 MHz   DL 2110-2170 MHz
  channel raster 100 kHz: DL N_REF from 422000 step 20   UL N_REF from 384000 step 20
  SSB 15 kHz: GSCN 5279..5419 step 1  (SS_REF 2112.050..2167.450 MHz)
```

**N_REF** is the channel-reference number, while **SS_REF** is the SSB reference frequency. This is actual offline tool output for the local source, not a radio observation. Inside `book/tools/ch05-bands.py`, `parse_bandtable()` reads ten integers per row, `classify()` checks for absent directions before comparing the two ranges, and `cmd_band()` prints the selected rows and matching SSB entries. Its real selection line is `rows = [e for e in merged(bands, sync) if e['band'] == a.band]`. If there is no row it stops rather than silently substituting a nearby band. Chapter 5 explains the tool fully. The short manual equivalent is to find `nr_bandtable[]`, read all rows whose first integer equals your band, then find its entries in `sync_raster[]`; do not confuse the row's final raster field with data SCS.

**Check.** Match the printed band, both direction ranges, raster and SSB spacing against those C rows. If Chapter 4 has not yet restored `$OAI_DIR`, mark source support as an open purchasing dependency and return to this check afterwards. No source file means this check has not passed. It requires no modem, core connection or frequency/gain change. The complete simulated, conducted and OTA gates remain in section 6.13.

**Examples after the method.** The local n1 row is:

```c
{1,    1920000,  1980000,  2110000,  2170000, 20, 20,  384000,  422000, 100},
```

Its lower-edge difference is `1920 - 2110 = -190 MHz`. The low-band n28 row gives UL 703–748 MHz and DL 758–803 MHz, so its ordinary paired offset is `703 - 758 = -55 MHz`; see section 5.8.7's worked 15 kHz example. n41's equal 2496–2690 MHz ranges and n77's equal 3300–4200 MHz ranges are TDD, just as n78's 3300–3800 MHz ranges are. Their widths, synchronisation raster and patterns still differ. Section 5.8.8 works n41, while section 4.9.2 retains the complete n78 reference. OAI also ships band66 FDD and band41/band77 TDD configurations under `targets/PROJECTS/GENERIC-NR-5GC/CONF/`. A reference for another band supplies a coherent starting point, not permission to skip section 6.14's duplex check.

For supplementary examples, n75 has DL 1432–1517 MHz and zero UL fields; n76 has DL 1427–1432 MHz and zero UL fields. n80–n84 and n86 have only UL ranges in this source. Be precise about that sequence: n85 is FDD, not SUL. A supplementary band needs a supported combination with its anchor on the phone and network. This book's single-cell recipe does not establish such combinations. Record them as separate implementation work rather than promising a first standalone call from a one-direction band row.

**Licensed, shared and unlicensed are access regimes.** A **licence** grants specified spectrum use under conditions. **Shared spectrum** allows more than one authorised user under a coordination regime. **Unlicensed spectrum** means operation under general rules rather than an individual exclusive licence; power, channel access, equipment and site conditions still apply. These categories are independent of FDD/TDD and differ by jurisdiction. The band and power you transmit at must be authorised for your site by your national regulator; get that in writing first.

The table contains n46 at 5150–5925 MHz, n48 at 3550–3700 MHz, n96 at 5925–7125 MHz and n102 at 5925–6425 MHz. **NR-U (NR in Unlicensed spectrum)** is relevant to the 5/6 GHz examples; **CBRS (Citizens Broadband Radio Service)** names the shared-access framework associated with n48 in one jurisdiction. **LBT (Listen Before Talk)** checks channel availability before transmission where required. A Wi-Fi receiver supporting 6 GHz is not evidence of NR n96 support. Nor is n48 merely a renamed licence-free n78. Local access rules and implemented coexistence procedures must both be established.

**Propagation, cell size and penetration.** **Propagation** is how radio energy travels through the environment. **Wavelength** is `λ = c/f`, with the speed of light approximated as `c = 3 × 10^8 metres/second`. **Free-space path loss** is the spreading loss of an unobstructed ideal path; at equal distance and equal antenna gains, changing frequency from `f1` to `f2` changes it by `20 log10(f2/f1)` dB. For example, 28 GHz compared with 2.1 GHz gives `20 log10(28/2.1) = 22.50 dB` more loss under those assumptions. **Penetration loss** is additional loss through a material; **blockage** is obstruction of the useful path. Materials, angle, reflections and antenna gain matter, so this calculation is not a wall-loss model or a promised coverage radius.

Lower FR1 bands often support a wider useful coverage area and easier indoor penetration for comparable deployment conditions. They need larger antenna elements for the same wavelength fraction. Higher FR1 and FR2 can provide wide channels, but require a tighter link budget and more careful placement. FR2's short wavelength permits many antenna elements in a small area. A **phased array** controls their relative phases to concentrate energy into a **beam**, a directional coverage pattern. **Beam management** finds, measures, selects and tracks usable beams as devices move or paths become blocked. Narrower beams can recover link gain but introduce acquisition and tracking obligations. Cell size therefore comes from a measured bidirectional link budget and coverage test, including the UE's uplink, rather than the label “5G” or a frequency alone.

![Figure 1-10: Frequency ranges and example bands on a logarithmic axis](images/diagrams/ch01-bands.svg)

*Figure 1-10: Equal frequency ratios occupy equal distances. The FR1 examples include paired n1/n28, TDD n78 and 5/6 GHz bands; FR2 examples include n257/n260. Bars use OAI's raster-edge values. n259/n262 are named separately because this pin has no rows for them. Gaps do not imply available spectrum.*

**Radio reach is two edges plus width, driver and duplex.** Start with the candidate radio's guaranteed tuning interval `[f_min, f_max]`. Require every active UL and DL nominal channel edge to lie inside that interval, with the manufacturer's usable margins. Then require enough instantaneous bandwidth, sustained sample transport and a working OAI backend. A centre-frequency tune alone cannot pass this check. For n1 FDD check both paired frequencies and concurrent streaming; for n78 and other TDD bands check switching/timestamp behaviour and the full pattern. Chapter 6 Table 6-15 is the detailed comparison; the following ranges are procurement starting points, not measurements from our lab:

- The **bladeRF 1 x40/x115 class**, including our physical x40, spans approximately 300 MHz–3.8 GHz. It reaches the n28/n8/n1/n41/n48 ranges and n78's frequencies, but only the part of n77 below 3.8 GHz. It cannot reach n79, n46 or the 6 GHz bands. Its approximately 28 MHz instantaneous width cannot carry the 40 MHz/106-PRB n78 reference even where its centre is tunable. Frequency reach does not overturn our failed TDD driver trial.
- The **bladeRF 2.0 micro class** spans approximately 47 MHz–6 GHz. It reaches the listed lower FR1 examples, all n77/n78/n79 and n46 in frequency. It reaches only the lowest part of n96/n102, not their complete 6 GHz spans, and none of n104's 6425–7125 MHz range. Its approximately 56 MHz instantaneous width is a separate limit on channel selection.
- The **USRP B2xx class** is approximately 70 MHz–6 GHz with approximately 56 MHz instantaneous width: the same upper-band limitations apply. **N310** and **X310 with a UBX-160 daughterboard** also reach about 6 GHz, with different channel widths/transport. A **daughterboard** is the fitted RF module; an X3xx chassis name alone does not specify reach. **X410** reaches about 7.2 GHz and can encompass the source table's FR1 ranges through 7.125 GHz, including n96/n102/n104, subject to width, margins, mode and driver support. None of these bare radios reaches FR2 directly.
- **LimeSDR USB** reaches approximately 3.8 GHz and has the same frequency ceiling consequences as bladeRF 1; **LimeSDR Mini** reaches approximately 3.5 GHz. The latter can reach a lower portion of n78, but cannot reach its 3.6192 GHz reference or n48's 3.55 GHz lower edge. Their instantaneous widths and OAI build limitations differ; Chapter 6 must clear those independently.
- A **7.2x O-RU** has the band, width and duplex capability of its particular model. An n78 O-RU is not a general-purpose 700 MHz–28 GHz tuner. Select a compatible **Category A** unit, the category retaining **precoding**, stream-to-antenna mapping, on the DU side, and the required timing/fronthaul system through section 1.8.9 and Chapter 6 section 6.16. A dedicated FR2 unit is a possible hardware architecture, not a validated FR2/OAI combination in our lab.

> **Not verified in our lab:** Check usable tuning limits and instantaneous bandwidth, including edge margins, in the vendor manual for your exact radio and revision.

**What FR2 additionally needs.** The local table contains n257, n258, n260 and n261, with 60/120 kHz channel-raster rows and 120/240 kHz SSB entries in `sync_raster[]`. The n257 exercise uses 120 kHz data SCS; it does not turn the channel-raster column into a universal SCS list. Standard-only n259, approximately 39.5–43.5 GHz, and n262, approximately 47.2–48.2 GHz, are in FR2 but absent from this OAI pin. Do not invent C rows or claim those two can run unchanged.

Physical FR2 needs either an external **up/down-converter**, translating an SDR's **IF (intermediate frequency)** to/from the final RF carrier, or a dedicated FR2 radio unit, together with suitable phased arrays and beam management. All cables, losses, filters, instruments and enclosures must cover the final frequency too. The real OAI hardware-chain example is `targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band257.u3.32prb.usrpx410.conf`; its X410 name does not mean the X410 itself tunes to 28 GHz. It includes a commented `#if_freq = 2650000000L;`. Section 6.15 explains the IF conversion path and why a particular converter's plan still needs engineering.

For learning, physical FR2 equipment is unnecessary. OAI ships `ci-scripts/conf_files/gnb.sa.band257.u3.66prb.rfsim.conf`, used in section 4.9.3 and section 6.15.3. **Simulated:** that cell can exercise the 120 kHz waveform and initial access without emitting RF. **Cabled / conducted:** a physical FR2 chain needs suitable converters/radios, frequency-rated attenuation, both-direction budgets and a beam-aware shielded coupling arrangement for phones. **Over the air:** add authorised FR2 spectrum and measured beam/blockage/coverage behaviour. The simulator does not prove those physical properties.

> **Not verified in our lab:** Confirm the FR2 converter or radio, containment and beam behaviour on your own hardware before relying on the simulated result.

OAI's `doc/analog_beamforming.md` explains beam duration, concurrent beams and beam indices, and says the RU implementation is work in progress. Treat a documented configuration as evidence of software support at that boundary, not a procurement guarantee for an arbitrary array or O-RU. Chapter 6 section 6.15 owns this hardware detail; section 6.16 owns split 7.2x.

**Handset support closes another intersection.** Record the exact model/region code and modem software version. Obtain its supported **SA band list**, not just its NSA combinations or chipset's theoretical range. Match `$NR_BAND`, channel width, SCS and enabled firmware policy. For SDL/SUL also require the supported anchor/combination. For FR2 require the variant's actual mmWave modules and the chosen band; two phones with the same retail family name can have different RF hardware. Chapter 8 section 8.7 owns the device check. A supplier's documented capability is the purchasing gate; a screened or authorised attachment with traffic is the operational gate. Simulation cannot certify a commercial handset.

The table also knows **NTN (Non-Terrestrial Network)** satellite bands n254/n255/n256. OAI supplies `gnb.sa.band254.ntn.mu1.24prb.rfsim.conf`, `gnb.sa.band255.ntn.mu0.25prb.rfsim.conf` and `gnb.sa.band256.ntn.mu0.25prb.rfsim.conf` in its reference directory. Satellite delay, motion-induced frequency shift and timing need a separate plan; terrestrial frequency reach alone does not validate NTN. Those are available starting points, not additional acceptance runs asserted here.

**If it goes wrong.** A missing band row stops this version's implementation check. An SDL/SUL row stops the independent two-way-cell recipe. A radio reaching the centre but not both edges fails procurement. A TDD reference wider than the radio's instantaneous bandwidth fails even if its tune range passes. A phone listing a band only for NSA leaves SA compatibility open. Resolve the first failed intersection before choosing higher power or ordering more copies of the same incompatible equipment.

> **With an AI agent.** Give it the public band proposal, exact model specifications, the two OAI tables and Chapter 5's planner. Permit read-only source inspection and offline arithmetic.
>
> ```text
> Check NR_BAND against nr_bandtable[] and sync_raster[] in OAI. Show all
> matching rows, duplex class, both nominal channel edges and the source's
> missing-band limits. Compare the complete radio tuning/width/driver path
> and the exact phone variant's SA list. Distinguish FR1 FDD/TDD/SDL/SUL,
> shared/unlicensed bands and FR2. Do not edit lab.env, operate a radio,
> start a modem, choose spectrum authority or invent a hardware result.
> Return the source-backed intersections and unresolved evidence.
> ```
>
> The human confirms the source-row gate, equipment manuals, phone capability and written site authority. Simulation, conducted and OTA results remain separately labelled.

### 1.8.9 Plan a split-7.2x O-RU as a third radio option

**What we are doing.** We are costing an OAI `fhi_72` O-DU and compatible O-RU as a complete radio system. The **C-plane (control plane)** describes radio resources; the **U-plane (user plane)** transports their frequency-domain I/Q data; the **S-plane (synchronisation plane)** supplies timing; and the **M-plane (management plane)** provisions the unit. These fronthaul planes are distinct from N2/N3 towards the core and E2 towards the RIC. A working E2 association does not prove a synchronised O-RU.

**Why.** An O-RU can provide an integrated RF front end, its own lower-PHY processing and Ethernet fronthaul instead of USB sample transport. In exchange it adds timing and packet-delivery deadlines, specialised host/NIC configuration, vendor firmware/configuration compatibility and a larger equipment budget. Choose it because those capabilities fit the deployment, with their costed prerequisites. Reusing a cheap USB-radio host and an ordinary LAN switch is not a complete 7.2x plan.

The local authority is `$OAI_DIR/doc/ORAN_FHI7.2_Tutorial.md`, whose prerequisite text says: “The NIC card should support hardware PTP time stamping.” It says its tested arrangement uses an external grandmaster and a switch as a boundary clock. That is **LLS-C3**, the lower-layer-split timing arrangement used in the tutorial. **PTP (Precision Time Protocol)** exchanges timing messages; a **grandmaster** supplies the network's reference time; **hardware timestamps** record packet timing in the NIC rather than after variable software delays. A **boundary clock** follows upstream time and serves it again on other switch ports. A **PTP-aware switch** provides that timing function. OAI's tutorial requires S-plane synchronisation; ordinary host clock synchronisation for the core does not replace it.

Plan a **DPDK (Data Plane Development Kit)** capable NIC, with hardware PTP timestamps and an appropriate driver/firmware combination, on the O-DU host. DPDK provides direct packet processing for this fronthaul path. Reserve the fronthaul port, suitable optics/cables and switch capacity separately from the management/core-facing link. Budget the grandmaster, its reference source, a PTP-aware boundary-clock switch and the O-RU's timing support. The variables `$FH_IF`, `$FH_PTP_DOMAIN`, `$FH_MTU` and `$FH_VLAN` record interface, clock-domain and transport choices; their example values are not vendor commissioning data. Chapter 6 section 6.16 discovers/configures the actual values.

The host needs a **realtime kernel**, an operating-system kernel configured for predictable scheduling latency, **isolated cores**, processor cores protected from unrelated work, and **hugepages**, large memory pages reserved for the packet-processing workload. Plan CPU placement for the OAI, fronthaul and kernel threads together. `$FH_ISOL_CPUS`, `$FH_HOUSE_CPUS` and `$FH_THREAD_POOL` are planning inputs to review on the actual topology, not a reason to copy the tutorial's core numbers blindly. Hardware timestamps do not rescue a process that misses its packet deadlines, and ample ordinary RAM does not establish hugepage allocation. Do not apply kernel/boot/NIC-binding changes from this planning chapter; section 6.16 provides their procedure and gates.

OAI supports **Category A** here: a radio category in which **precoding**, mapping transmit streams to antenna signals, remains on the DU side. A Category B label or a “massive MIMO” sales description does not establish compatibility with this implementation. Choose the precise O-RU model, supported band, width, duplex mode, firmware and reference file before ordering. FDD still needs the correct paired paths and isolation; TDD, including n78/n77, still needs direction-pattern agreement and synchronisation with neighbours. PTP clock alignment and a compatible TDD pattern are separate requirements. A unit built for n78 cannot be assumed to provide n1 FDD or FR2 merely because all use 7.2x.

**Cost and complexity.** For a bladeRF-class split-8 option, cost the board, USB/power path, host and complete RF chain. For a USRP-class option, add the selected daughterboard, sample transport and clock/reference hardware it needs. For the 7.2x option, replace those radio-specific lines with the O-RU, DPDK/PTP NIC, optics, grandmaster/reference, boundary-clock switch, suitable O-DU host, timing commissioning and vendor integration effort. Add the same authorised-spectrum, handset, RF protection and recovery requirements to all three. Obtain itemised landed quotations. The trade-off is integrated radio capability against more infrastructure and engineering, not a quoted guaranteed saving.

Commission in the required order. **Simulated:** section 6.13.1's adapter turns the selected O-RU reference into a local rfsim twin; this checks the cell while removing `fhi_72`, so it proves no DPDK/PTP/fronthaul behaviour. **Cabled / conducted:** commission the actual timing and fronthaul path under section 6.16, then protect each RF direction using the O-RU's maximum credible output, rated attenuation and receiver limits; use a shield box for phones. Repeat section 1.8.7's arithmetic with this unit's power and frequency ratings. **Over the air:** add the surveyed, authorised antenna/beam deployment and retain the same timing and packet gates. Monitoring now includes PTP lock/offset and fronthaul timing/delivery counters as well as UE/core service results; Chapter 6 section 6.16 explains their source-backed interpretation.

We have never run a physical 7.2x O-RU. The n77 rfsim twin's RRCSetup result validates only the simulated cell path. Keep those hardware and timing gates open in the plan, with an owner and procurement evidence, before presenting the option as a deployable replacement.

> **With an AI agent.** Supply the local OAI tutorial, chosen model/firmware specifications, proposed NIC/clock/switch and public host inventory. Allow a local planning draft and read-only inspection.
>
> ```text
> Cost the complete fhi_72 Category A O-DU/O-RU path from the supplied
> quotations. Check band/duplex/width, DPDK NIC and hardware PTP timestamps,
> LLS-C3 grandmaster/boundary-clock switch, realtime kernel, isolated cores
> and hugepages. Separate simulated-twin evidence from physical timing and
> fronthaul gates. Point implementation work to Chapter 6 section 6.16.
> Do not bind a NIC, change boot settings, configure an O-RU or transmit.
> ```
>
> The human reviews the complete bill, band capability and timing prerequisites. No quote or source description substitutes for the physical Check in Chapter 6.

## 1.9 A time and budget plan with gates

**What we are doing.** We are allocating work and spending in the order that uncertainties can be removed. A **budget** records equipment, recurring services and effort, including what is already owned. A **contingency** is reserved capacity for an identified uncertainty, rather than a hidden claim that everything will work first time.

**Why.** Buying the most expensive component first can leave the actual blocker untouched. A second radio is useful for an independent air-link check, but it does not replace spectrum authority. A large server does not make a handset accept a PLMN. A cloud subscription does not make an unprotected receiver safe. Stage purchases and work around the gates that determine whether each item is needed.

**Before you start.** Read sections 1.1–1.8, choose option B unless you have a documented reason for another option, and have the Chapter 0 safety responsibilities agreed. Obtain local quotations that confirm prices, stock, lead times, shipping and taxes.


**Steps.**

1. Allocate a design and foundation stage. Complete these first two chapters, secure the router/address reservations, inventory the hosts and recoverability, and obtain written spectrum authority before on-air work. Allow distinct sessions for Chapter 2 host hardening and cluster networking, then Chapter 3 core installation. Keep a recovery path available while changing remote access. The output is a checked platform and core, not merely a shopping receipt.

2. Allocate a radio-software stage before physical transmission. Build and test the Chapter 4 RF-simulation path with its unique software-UE subscriber. This separates compilation and core integration from RF and handset policy. Do not connect that test to a live AMF without the Chapter 0 etiquette check and human agreement. A simulator removes physical radiation; it does not remove network-side effects.

3. Allocate separate survey and physical-radio stages. Chapter 5 establishes the authorised frequency choice and interference evidence. Chapter 6 establishes power, USB, host timing, device configuration and a real cell. Chapter 7 then checks it with the second SDR and software UE. Keep time for cable, connector, supply or cooling changes. Do not make the schedule depend on a phone being your only radio diagnostic instrument.

4. Allocate subscriber and service stages. Chapter 8 handles card capability, protected programming and commercial handset registration/data. Chapter 9 adds IMS, voice, video and SMS with two devices. Plan time for handset settings, codec negotiation and the OAI fixes at their appropriate steps. A first successful call is a milestone, not proof that a later reattach, hang-up or second flow is correct.

5. Allocate telemetry, resilience and operations stages. Chapter 10 verifies E2 reporting independently of basic service. Chapter 11 is optional expansion work with additional hardware, replicated storage, routing and failure drills. Chapter 12 supplies the ongoing observation and recovery procedures. Keep a final recovery session: verify backups, restored subscriber state and a repeatable launch path. The build is more useful when another operator can recover it from your evidence.

For a first-time team, reserve several working weeks across those stages, plus procurement and authorisation lead time. This is deliberately an allowance rather than a historical duration reconstructed from dated milestones. If only the core and simulator are needed initially, they form a useful stopping point. Do not compress the RF approval or failing gates to meet a demonstration date. Assign a person and a completion condition to each stage, then adjust the calendar from observed progress.

For equipment cost, list the base option B quantities first: one suitable core server, one suitable RAN host, one lab router/switch path, one gNB SDR, its power/data/RF chain, suitable antennas or a rated cabled chain, a card reader, programmable cards and two suitable handsets for calls. Add the second SDR and possibly second host for the independent UE test. Record reused equipment as zero new purchase cost while still checking whether its charger, storage, cooling or network interface needs replacement.

Then list the easy-to-forget costs: matching coax and adapters, attenuators and loads, powered USB hardware if required, the full-power laptop supply, storage for images/captures/backups, shipping, import charges and replacement margin. For option A add remote hosting, connectivity and off-site administration. For option D add a second storage-capable compute node, a third voting location/transport role, replicated-storage capacity, power resilience and physical recovery access. These are planning categories, not a claim that the optional nodes already exist in `lab.env`.

Calculate total new cost as the sum of each quoted quantity times its landed unit cost, plus recurring service costs for the planned period and explicitly listed contingency items. Record the currency and quotation validity beside each input. Use current local quotations for the equipment in Appendix D.

Apply section 1.8.8's band intersection before accepting any radio/phone quotation. For FR2, include the converter or dedicated radio, array, suitable survey instrument and beam-management integration. For the third radio option, use section 1.8.9's O-RU/NIC/timing-network/host bill in place of the split-8 board path. Record the selected `$NR_BAND`, FDD/TDD or supplementary arrangement, source support and exact handset variant beside the cost. A quotation for a band-incompatible radio remains an unresolved dependency regardless of price.

**Check.** The plan passes when every required item has an owner and a source, every pending purchase has a quotation or an explicit unresolved status, every host meets its proposed role, and every stage has an acceptance gate and recovery owner. A zero-priced unknown is not a completed budget line. An unapproved frequency is an open dependency that blocks transmission, even if the rest of the schedule is green.

**If it goes wrong.** If cost exceeds the budget, retain the core/simulator milestone and defer physical or HA expansion deliberately. If a reused host lacks AVX2 or sustained power, change the equipment plan before compiling repeatedly. If a handset's SA/IMS behaviour is unconfirmed, borrow a demonstrated device or keep that purchase explicitly at risk. If the programme is slipping, reduce optional scope rather than combining two unresolved gates into one test.

> **With an AI agent.** Give the agent public specifications, sanitised quotations, the chosen deployment and this chapter. Use read-only access or allow edits only to an agreed local planning copy.
>
> ```text
> Review this option-B equipment and work plan. Identify missing complete-chain
> items, unsupported capacity assumptions and stages without gates or recovery
> owners. Use only supplied quotations; do not invent prices or lead times.
> Do not contact vendors, buy anything, configure hosts, open hardware or
> change the live core. Return the unresolved dependencies and evidence needed
> to close each. Treat spectrum authority and physical safety as human checks.
> ```
>
> The human verifies the quotations, equipment ratings, actual inventory and permission to use the site.

## 1.10 Check the planning values without contacting the network

**What we are doing.** We are checking the internal consistency of the public address and identity plan using Python's standard library. A **static check** inspects values without exercising the running network. It can detect overlap or an impossible reservation; it cannot tell whether a powered-off device already owns an address or whether the DHCP server agrees.

**Why.** The fault register's P7 entry records an avoided pod-network/underlay overlap. The lesson is to reject conflicting address plans before installing a networking plugin. **Underlay** is the network connecting hosts beneath the pod or tunnel networks. An **overlap** means two planned address spaces claim some of the same addresses. Packets then have ambiguous destinations or take unintended routes.

**Before you start.** Pass Chapter 0's `lab.env` checks on the workstation. This check uses no secrets, sudo, network sockets or SDR device. The role plan must still say one core server for option B. A second core reservation is allowed; it is not silently promoted into a deployed node.

**Steps.**

1. Run the complete validation below. It intentionally prints only a small result, rather than dumping all exported values.

   ```bash
   # on your workstation
   source ~/lab.env
   python3 - <<'PY'
   import ipaddress
   import itertools
   import os
   import re

   names = ['LAB_CIDR', 'POD_CIDR', 'SERVICE_CIDR', 'INTERNET_POOL', 'IMS_POOL']
   networks = {name: ipaddress.ip_network(os.environ[name]) for name in names}
   for left, right in itertools.combinations(names, 2):
       if networks[left].overlaps(networks[right]):
           raise SystemExit(f'STOP: {left} overlaps {right}')
   if networks['LAB_CIDR'].prefixlen != int(os.environ['LAB_PREFIX']):
       raise SystemExit('STOP: LAB_PREFIX disagrees with LAB_CIDR')
   start, end = map(ipaddress.ip_address, os.environ['METALLB_RANGE'].split('-'))
   if start > end or start not in networks['LAB_CIDR'] or end not in networks['LAB_CIDR']:
       raise SystemExit('STOP: invalid MetalLB range for this LAN')
   service_names = ['AMF_N2_IP', 'UPF_N3_IP', 'IMS_UPF_N3_IP', 'GRAFANA_IP',
                    'OPS_IP', 'LOKI_IP', 'RIC_E2_IP', 'BACKUP_MIRROR_IP',
                    'PROMETHEUS_IP']
   services = [ipaddress.ip_address(os.environ[name]) for name in service_names]
   if len(set(services)) != len(services):
       raise SystemExit('STOP: service addresses must be distinct')
   for address in services:
       if not start <= address <= end:
           raise SystemExit('STOP: a service address is outside the MetalLB range')
   host_names = ['LAB_GW', 'CORE_NODE_IP', 'CORE2_NODE_IP', 'RAN_HOST_IP',
                 'UE_HOST_IP', 'WORKSTATION_IP']
   hosts = {name: ipaddress.ip_address(os.environ[name]) for name in host_names}
   for name, address in hosts.items():
       if address not in networks['LAB_CIDR'] or start <= address <= end:
           raise SystemExit(f'STOP: {name} conflicts with the LAN/service plan')
       if address in (networks['LAB_CIDR'].network_address, networks['LAB_CIDR'].broadcast_address):
           raise SystemExit(f'STOP: {name} is not a usable host address')
   for left, right in itertools.combinations(host_names, 2):
       if hosts[left] == hosts[right] and {left, right} != {'RAN_HOST_IP', 'UE_HOST_IP'}:
           raise SystemExit(f'STOP: {left} and {right} unexpectedly share an address')
   if ipaddress.ip_address(os.environ['IMS_DNS_CLUSTER_IP']) not in networks['SERVICE_CIDR']:
       raise SystemExit('STOP: IMS DNS is outside the Service range')
   for gateway, pool in [('INTERNET_GW', 'INTERNET_POOL'), ('IMS_GW', 'IMS_POOL')]:
       address = ipaddress.ip_address(os.environ[gateway])
       if address not in networks[pool] or address in (networks[pool].network_address, networks[pool].broadcast_address):
           raise SystemExit(f'STOP: {gateway} is not usable in {pool}')
   if os.environ['PCSCF_IP'] != os.environ['IMS_GW']:
       raise SystemExit('STOP: this book expects P-CSCF on the IMS gateway address')
   if not re.fullmatch(r'[0-9]{3}', os.environ['MCC']):
       raise SystemExit('STOP: MCC must keep three decimal digits')
   if not re.fullmatch(r'[0-9]{2,3}', os.environ['MNC']):
       raise SystemExit('STOP: MNC must keep two or three decimal digits')
   if not re.fullmatch(r'[0-9A-Fa-f]{6}', os.environ['SD']):
       raise SystemExit('STOP: SD must keep six hexadecimal digits')
   expected_domain = f'ims.mnc{os.environ["MNC"].zfill(3)}.mcc{os.environ["MCC"]}.3gppnetwork.org'
   if os.environ['IMS_DOMAIN'] != expected_domain:
       raise SystemExit('STOP: IMS domain disagrees with MCC/MNC')
   if os.environ['DNN_INTERNET'] == os.environ['DNN_IMS']:
       raise SystemExit('STOP: the two data services must have distinct DNNs')
   print('PASS: address spaces do not overlap')
   print('PASS: host and service reservations are internally consistent')
   print('PASS: identity strings and IMS domain are internally consistent')
   print('NOT TESTED: DHCP exclusions, reachability, hardware or spectrum authority')
   PY
   ```

   `ipaddress` parses addresses according to their actual prefix lengths. `combinations` checks each pair once. The script allows the documented shared RAN/software-UE host case but rejects accidental host/service address collisions. It checks code-string formats without turning a two-digit MNC into an ambiguous integer. It never reads SIM credentials and never sends a packet.

   You should see with the supplied defaults:

   ```text
   PASS: address spaces do not overlap
   PASS: host and service reservations are internally consistent
   PASS: identity strings and IMS domain are internally consistent
   NOT TESTED: DHCP exclusions, reachability, hardware or spectrum authority
   ```

2. Reconcile that static result with the human plan. Ask the lab-network owner to confirm DHCP exclusions and manually assigned addresses. Check that no existing host route, tunnel or organisational range collides with the plan. Assign discovery of the actual RAN NIC to Chapter 2, idle SDR serials to Chapter 6, the frequency choice to Chapter 5 and card-specific credentials/capability to Chapter 8. Those are distinct open gates, not defects hidden by this script.

3. Record the plan alongside the chosen kit revision using the Chapter 0 evidence method. Keep quotations and site authorisation in their appropriate private records. Do not paste them wholesale into an agent session. If a value changes, rerun this static check and review every consuming configuration at its later render/deployment step.

**Check.** Require all three PASS lines and the explicit NOT TESTED qualification, then independently confirm the DHCP and ownership records. Have another person explain the N2, N3, N4, N6 and IMS paths from the diagram using the variable names. If they cannot distinguish the core node's address from AMF N2, improve the plan before installing the core.

**If it goes wrong.** An overlap means revise the plan before creating the cluster; do not install a second network plugin to work around it. A service/host collision means repair the reservation, not hide the check. A changed MCC/MNC with an old IMS domain means the identity change is incomplete. A static PASS followed by no real route in Chapter 2 means the address arithmetic was correct but the network has not been established. Keep those conclusions separate.

> **With an AI agent.** Give it `book/lab.env`, the actual public static-check output and the selected deployment description. Use read-only permission.
>
> ```text
> Audit this option-B plan against the kit sources and the supplied static
> gate output. Explain what each address family is for and trace one control
> message and one user packet. Do not contact hosts, source a site profile,
> generate deployment output, read secrets or open hardware. List unresolved
> DHCP, NIC, SDR and spectrum checks separately. A static PASS is not a
> reachability or authorisation result. Quote actual source anchors.
> ```
>
> Accept the actual gate output and a source-backed explanation. The human confirms network ownership, equipment and site permission.

## 1.11 Chapter gates and terms introduced

Before installing the foundation, confirm the following:

- You can explain RAN/core separation, SA, the host/SDR split and why E2 is a separate controller interface.
- You can trace NAS registration and an application packet without sending user traffic through AMF or SMF.
- You have chosen option B with one core server, or recorded the additional prerequisites of an alternative.
- The static address/identity gate passes, and the lab-network owner has confirmed reservations and DHCP exclusions.
- You can name the namespace, workload, Service and address kind behind each endpoint the gNB or your workstation uses (Figure 1-7, Tables 1-3 and 1-4), and say why the gNB stays outside Kubernetes.
- You have preserved the default identity relationships or recorded every coordinated change required.
- Equipment, power, RF-chain ratings, card capability and handset support have owners and evidence requirements.
- The staged time/budget plan identifies unresolved purchases and written authority as dependencies.
- The plan starts simulated, then conducted, then authorised OTA; each mode's unproven claims remain explicit.
- FDD/TDD choice includes spectrum pairing, both-direction demand, handset support, streaming/switching and neighbour timing.
- The chosen `$NR_BAND` was checked against OAI's rows and Chapter 5 section 5.3.5; the planner hand-off is section 5.8.5, not a band-number-only edit.
- FR1 FDD/TDD/SDL/SUL and shared/unlicensed access requirements are distinguished; a supplementary-only band is not treated as the first two-way cell.
- Radio reach covers both nominal channel edges, instantaneous bandwidth, transport/backend and duplex; the exact handset variant supports the chosen band in SA.
- FR2 has either a simulation-only milestone or a separately costed converter/radio, array, beam-management and measurement plan; no FR2 hardware success is claimed.
- The radio choice includes bladeRF-class, USRP-class split-8 and compatible Category A 7.2x O-RU alternatives. The O-RU option includes hardware PTP timestamps, DPDK NIC, LLS-C3 timing network, realtime kernel, isolated cores and hugepages; section 6.16's physical gates remain open.
- Conducted procurement includes every TX-to-RX path, receiver bounds, first-pad dissipation, terminations, coupling and leakage checks.
- No cabled run is claimed; measured gain settings remain empty until calibration closes their gate.
- No static check has been mistaken for a live-network, hardware, legal or availability result.

**Terms introduced in this chapter.**

- Mobile network; subscriber; UE; cell — radio/subscriber service system; permitted identity; subscriber device; base-station radio service and coverage.
- 5G; NR; SA; NSA; 4G; LTE — mobile generation; its radio; Standalone; dependent deployment; preceding generation; its radio technology.
- RAN; 5GC; gNB; OAI; Open5GS — radio-access system; 5G core; base station; radio implementation; core implementation.
- CU; DU; RU; CU-CP; CU-UP — central, distributed and radio units; central control and user-data divisions.
- Control plane; user plane; bearer — signalling/state; application packets; configured traffic relationship.
- RF; baseband; I/Q; FPGA; SDR — radio-frequency signal; digital signal representation; complex-sample components; programmable logic; software-defined radio.
- Functional split; split 8; fronthaul; O-RAN 7.2x — processing boundary; sample/RF-side split; DU/RU transport; split within physical processing.
- Lower PHY; upper PHY; FFT; IFFT; CPRI; higher-layer split; lower-layer split; monolithic gNB; F1; F1AP; E1 — radio-facing physical-layer work; coding, modulation and resource mapping; receive-side frequency/time conversion; its transmit-side inverse; split-8 fronthaul protocol; CU–DU split; DU–RU split; CU and DU in one process; CU/DU interface; its control protocol; CU-CP/CU-UP interface.
- SMO; non-RT RIC; O1; A1 — lifecycle management and orchestration; long-term controller inside it; its management interface; its policy interface to the near-RT RIC.
- Frequency domain; Open RAN; O-RAN — frequency-component representation; open radio-implementation approach; specified architecture/interfaces and control work.
- RIC; near-RT RIC; E2; E2 node; xApp; FlexRIC — radio controller; near-real-time controller; RAN/controller interface; participating RAN component; controller application; selected implementation.
- Reference point; protocol; port; stack — named function relationship; message rules; transport endpoint number; protocol-layer arrangement.
- IP; UDP; TCP; SCTP; association — packet protocol; datagrams; reliable byte stream; reliable message transport; SCTP peer relationship.
- Uu; N1; N2; N3; N4; N5; N6; SBI — air interface; UE/AMF signalling; gNB/AMF control; gNB/UPF data; SMF/UPF control; application/policy relationship; UPF/data-network relationship; service APIs.
- NAS; NGAP; GTP-U; GPRS; PFCP; HTTP/2; API — UE/core control; gNB/core control; user tunnel protocol; historical name retained in GTP; forwarding control; service transport; programmatic interface.
- Tunnel; TEID; encapsulation — packet-in-packet transport; tunnel endpoint identifier; adding an outer protocol wrapper.
- RRC; PDCP; RLC; MAC; PHY; SDAP — radio control; packet convergence; radio-link handling; medium access; physical signalling; QoS-to-bearer mapping.
- QoS; DRB; QFI; 5QI; uplink; downlink — packet treatment; radio data bearer; flow label; QoS category; UE-to-network; network-to-UE.
- Authentication; integrity; ciphering; NEA0 — credential proof; change detection; confidentiality; null NAS ciphering algorithm.
- Network function; namespace; pod; database; document — logical mobile service; Kubernetes grouping; shared-network container group; persistent store; stored MongoDB record.
- AMF; AUSF; UDM; UDR — access/mobility manager; authentication service; subscriber-management logic; data-repository service.
- SMF; UPF; PDU; PDU session; DNN — session manager; packet forwarder; protocol unit; packet-service association; data-network selector.
- NRF; SCP; PCF; PCC; BSF; NSSF; slice — service directory; signalling proxy; policy function; policy/charging rules; policy-binding lookup; slice selector; logical service selection.
- SEPP; roaming; 3GPP; WebUI; MongoDB — inter-operator protection proxy; inter-network subscriber use; mobile standards partnership; administration application; document database.
- MME; PCRF; HSS — older access manager; older policy function; subscriber service used separately by IMS here.
- ClusterIP; headless Service; NAT — virtual internal Service address; endpoint-resolving Service; address/port translation.
- PSS; SSS; PBCH; SSB; MIB; SIB1 — synchronisation signals; broadcast channel; synchronisation/broadcast block; essential information; initial access information.
- PCI; CORESET; PRACH; preamble; RAR — physical cell identity; control resources; access channel; initial known signal; access response.
- Contention; timing advance; uplink grant; RRCSetupComplete — competing initial access; arrival-time correction; scheduled transmit permission; radio-setup completion message.
- PLMN; MCC; MNC; TAC; IMSI; SUPI; SUCI — network identity; country/network codes; tracking-area code; subscriber identity; permanent subscription identity; concealed subscription form.
- SIM; USIM; 5G-AKA; security mode; GUAMI; 5G-GUTI — subscriber module/application; authentication/key agreement; security activation; AMF identity; temporary UE identity.
- MSIN; ICCID; 5G-TMSI; null scheme; IMEI; IMEISV; PEI; Type Allocation Code; NCI; TAI; K; OPc; Authentication Management Field; SQN; ADM; PIN; PUK — subscriber number within the PLMN; physical card identity; AMF-assigned temporary number; unconcealed SUCI scheme; phone hardware identity; with software version; 5G device identity; IMEI model prefix; NR cell identity; PLMN plus TAC; subscriber key; operator key; authentication-token field; freshness counter; card administration code; user unlock code; unblock code.
- S-NSSAI; SST; SD; schema; APN; MSISDN; carrier policy — slice selection; service type; differentiator; configuration structure/types; phone service-name setting; dialling number; identity-dependent handset behaviour.
- IMS; VoNR; ViNR; CSCF; P/I/S-CSCF — multimedia subsystem; NR voice/video; call-control family; proxy, interrogating and serving roles.
- PyHSS; Kamailio; SIP; Diameter; MySQL — IMS subscriber implementation; SIP server; session signalling; subscriber signalling; relational database.
- SDP; codec; RTP; RTCP; RTPEngine — media description; media encoder/decoder; media transport; media reporting; relay implementation.
- SMS; SMSC; RP-DATA; RP-ACK; MO; MT — short messages; message centre; payload/acknowledgement; phone-originated/terminated.
- E2AP; service model; KPM; subscription; telemetry — E2 messages; report/control schema; performance measurements; request for reports; observed operational measurements.
- LAN; subnet; CIDR; router; gateway; DHCP; NIC; ARP; Layer 2 — local network; prefix range; notation; packet forwarder; onward endpoint; address leasing; adapter; local address mapping; link layer.
- DNS; resolver; ICMP; RTT; latency; MTU — name service; query service; diagnostic protocol; round-trip time; elapsed path time; packet-size limit.
- VM; on-premises; control-plane node; worker — virtual computer; locally hosted; cluster coordinator; workload node.
- Kubernetes; kubeadm; containerd; Calico; MetalLB; Service; Helm; chart; vendored — workload manager; cluster bootstrapper; runtime; pod network; external-address implementation; stable endpoint; template package tool; package; locally supplied dependency.
- Container image; Deployment; DaemonSet; kubelet; static pod; CronJob; endpoint; LoadBalancer Service; CoreDNS; kube-proxy; systemd — packaged program filesystem; pod-maintaining controller; one-pod-per-node controller; node agent; kubelet-started pod; scheduled Job; current pod address behind a Service; Service with an external address; cluster name service; Service forwarding rules; Linux service manager.
- local-path; storage provisioner; Longhorn; replica — local storage implementation; storage creator; replicated-storage implementation; maintained copy.
- HA; etcd; voter; quorum; failover; failback — failure-resilient design; coordination store; agreement member; majority; service transfer after failure; return after recovery.
- Sizing; RAM; GB; CPU; physical core; CPU affinity; governor; real-time; throttling — capacity planning; working memory; decimal billion bytes; processor; processor core; execution placement; clock policy; deadline-dependent work; reduced speed.
- x86-64; AVX2; vector instruction; kernel; SSD; GbE; MiB/GiB; UPS — processor architecture/features; parallel-data instruction; OS core; solid-state storage; Ethernet rate; binary memory units; backup power.
- USB; USB 3; root hub; FDD; TDD; full duplex — peripheral link; required generation; controller hub; frequency/time-separated duplex; simultaneous transmit/receive.
- SCS; PRB; numerology; ARFCN; Point A — subcarrier spacing; radio block; spacing family; frequency-channel number; grid frequency anchor.
- Hz; kHz; MHz; W — cycles per second; a thousand cycles per second; a million cycles per second; watt, the power unit.
- Antenna gain; termination; 50-ohm; PC/SC; pySim — directional RF factor; matched load; impedance; card-reader interface; card tooling.
- Backup; restore test; resource request/limit — recoverable copy; demonstrated recovery; scheduling reservation/consumption constraint.
- Budget; contingency; static check; underlay; overlap — spending plan; reserved uncertainty allowance; non-runtime validation; host transport network; conflicting address spaces.

- Duplexing; paired/unpaired spectrum; duplexer — separation of link directions; two related frequency blocks/one shared block; frequency-selective TX/RX separator.
- OFDM; cyclic prefix; symbol; slot; frame; subframe — multicarrier waveform; repeated symbol prefix; waveform time unit; 14-symbol normal-prefix interval; 10 ms interval; 1 ms interval.
- Special slot; guard period; cross-link interference — mixed-direction slot; switching/clearance time; opposite-direction interference between networks.
- Capacity; HARQ; ACK; NACK — schedulable traffic under stated conditions; coding with feedback/retransmission; reception success/failure feedback.
- Coaxial cable; SMA; DC block; splitter/combiner; shield box; coupling antenna — screened RF cable; connector family; DC isolation; RF path division/joining; screened enclosure; contained phone coupling.
- Fixed attenuator; power rating; dBm; RSRP; SNR; RX overrun — specified loss; permitted input/dissipation; power relative to 1 mW; reference-signal power; signal/noise ratio; missed receive samples.
- FR1; FR2; GHz; mmWave — lower/higher NR frequency ranges; a billion hertz; common name for the higher-frequency radio class.
- Channel raster; synchronisation raster; GSCN; N_REF; SS_REF — channel alignment; SSB search positions; their numbering; channel-reference number; SSB reference frequency.
- SDL; SUL; anchor; signed duplex offset — supplementary downlink/uplink; complementary serving relationship; uplink minus downlink frequency.
- Shared spectrum; unlicensed spectrum; NR-U; CBRS; LBT — coordinated access; general-rule access; unlicensed NR; a shared-access framework; channel sensing before transmission.
- Propagation; wavelength; free-space path loss; penetration loss; blockage — energy travel; spatial period; ideal spreading loss; material loss; path obstruction.
- Phased array; beam; beam management; up/down-converter; IF; daughterboard; NTN — phase-controlled antennas; directional coverage; beam selection/tracking; RF frequency translator; intermediate frequency; fitted RF module; non-terrestrial network.
- O-RU; O-DU; fhi_72; Category A; precoding — O-RAN radio/distributed units; OAI's 7.2x interface library; DU-side-precoding radio category; stream-to-antenna mapping.
- C/U/S/M fronthaul planes; PTP; grandmaster; hardware timestamps; boundary clock; LLS-C3 — resource/data/timing/management paths; precision timing protocol; reference time source; NIC-recorded timing; timing relay; external-grandmaster split timing arrangement.
- DPDK; realtime kernel; isolated cores; hugepages — direct packet-processing library; predictable-latency OS kernel; reserved processors; large reserved memory pages.

## 1.12 Sources and where we go next

- See [`lab.env`](lab.env), the [Open5GS chart](../cloud/open5gs/chart/), the [core values template](../cloud/open5gs/values/5gSA-values.yaml.tmpl), the [PFCP Service](../cloud/open5gs/services/upf-pfcp-headless.yaml) and the [UERANSIM chart](../cloud/ueransim/chart/). The following chapters cite the radio, IMS and RIC implementation files where they are used.

- The pod map in section 1.6.8 comes from the kit's manifests: the [Open5GS chart](../cloud/open5gs/chart/) with the 14 Deployments that section 3.5 requires, [`cloud/ims/`](../cloud/ims/), [`cloud/sms/manifests.yaml`](../cloud/sms/manifests.yaml), [`cloud/ric/ric.yaml`](../cloud/ric/ric.yaml), [`cloud/monitoring/manifests/`](../cloud/monitoring/manifests/) and [`cloud/backup/backup.yaml`](../cloud/backup/backup.yaml). Our running cluster was checked read-only against the same names.
- Kubernetes documentation: [Service](https://kubernetes.io/docs/concepts/services-networking/service/) (ClusterIP, headless and LoadBalancer types) and [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).
- Open5GS [quickstart guide](https://open5gs.org/open5gs/docs/guide/01-quickstart/), sections 4 and 6: the default loopback addresses, the `amf.yaml` and `upf.yaml` bind changes for an external gNB, and the systemd service names.
- OAI tag 2026.w11 (commit `c1462838`): `radio/rfsimulator/README.md`, `common/utils/nr/nr_common.c`, `doc/analog_beamforming.md`, `doc/ORAN_FHI7.2_Tutorial.md` and the n257 references. The n78 references are `gnb.sa.band78.fr1.106PRB.usrpb210.conf` and `gnb-du.sa.band78.106prb.rfsim.pci0.conf` in `targets/PROJECTS/GENERIC-NR-5GC/CONF/`.

Next, Chapter 2 — Lab foundation: machines, OS, cluster and transport — turns the chosen option B plan into configured hosts and a working cluster. Take the address reservations, single-server decision and unresolved-item list with you. Pass the foundation gates before installing subscriber services or trying a radio.

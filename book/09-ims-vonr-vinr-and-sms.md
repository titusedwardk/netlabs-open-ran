# Chapter 9 — IMS, VoNR, ViNR and SMS

```bash
# on every host, in every terminal
source ~/lab.env      # every terminal, every host, every chapter
```

At the end you will have **IMS (IP Multimedia Subsystem)**, the service system that registers multimedia identities and routes calls and messages; **VoNR (Voice over New Radio)**, voice calls carried through a **5G (fifth-generation mobile system)** radio access network; **ViNR (Video over New Radio)**, the corresponding video-call service; and **SMS (Short Message Service)** between your test subscribers. **NR (New Radio)** is the 5G radio technology. You will also understand why a connected call can have no media, why a message marked “sent” is not yet delivered, and why cell broadcast is a separate mechanism. The phone-free IMS application experiment has explicit unfinished gates; the recorded handset calls do not establish those gates for it.

**Time needed:** allow two working days for reading, reviewing source, deploying and testing an already working lab; allow more for a new phone model or the unqualified software IMS client. This is a planning allowance, not a measured installation time. **Hardware needed:** the Chapter 2 core server and workstation; a RAN host, meaning the computer running the **RAN (Radio Access Network)**; two separate Linux UE hosts for the simulated call experiment; or two prepared phones for physical tests. **UE (User Equipment)** means a subscriber device, including OAI's software modem. **OAI (OpenAirInterface)** supplies that modem and the **gNB (next-generation Node B)**, the 5G base station. Simulated testing needs no radio. Physical testing uses either Chapter 6's **SDR (Software-Defined Radio)**, whose waveform processing runs substantially in host software, or its **O-RU (O-RAN Radio Unit)** alternative. **O-RAN (Open Radio Access Network)** names the architecture with specified open interfaces between radio components.

**Dependencies:** Chapters 0–3 for variables, host access, cluster and subscriber preparation; Chapter 4 for the pinned OAI build; Chapter 5 for a valid band/grid; Chapter 6 sections 6.13–6.16 for test modes, duplex and radio alternatives; Chapter 7 for software UE session gates; Chapter 8 for physical SIMs and handset data. A **SIM (Subscriber Identity Module)** holds subscriber credentials. Do not put the same subscriber in a running phone and software UE simultaneously. Open5GS is the core software, here version 2.7.5; Kubernetes 1.30.14 runs its containers. A **container** packages a process and its dependencies; a **pod** groups containers sharing network resources; a Kubernetes **namespace** groups API objects administratively.

For the table, **rfsim** is OAI's radio-sample simulator and **nrUE** its software UE executable. A **PDU (Protocol Data Unit) session** connects the UE to a packet service selected by a **DNN (Data Network Name)**. **IMS-AKA (IMS Authentication and Key Agreement)** authenticates the multimedia subscription using SIM-derived responses. **N5** is the application-to-policy interface; **QoS (Quality of Service)** is traffic treatment and a **QoS flow** its unit within a session. **GBR (Guaranteed Bit Rate)** is a requested guaranteed-rate traffic class. **FR2 (Frequency Range 2)** names the high-frequency NR range. The sections below unpack each mechanism. **RF (Radio Frequency)** means the physical signal; an **RF shield box** encloses the phone and coupling antenna. **OTA (Over The Air)** means open-antenna operation; **conducted** means a cabled RF path.

Table 9-1: Test modes, in the order to use them. Flag fragments below are exact; the complete preparation/start procedure is in section 9.9 or Chapter 6.

| Mode | What you need | What changes in the commands | Proves | Does not prove |
|---|---|---|---|---|
| Simulated | Pinned OAI gNB/nrUE, Chapter 3 core, two separate UE hosts and a qualified IMS client | gNB `--rfsim '--rfsimulator.[0].serveraddr' server '--gNBs.[0].min_rxtxtime' 6`; UE `--rfsim '--rfsimulator.[0].serveraddr' "$RAN_HOST_IP"`; test identities `$RFSIM_GNB_ID`/`$RFSIM_NR_CELL_ID`; UE session `dnn = "ims"` | Real OAI radio-protocol software, IMS tunnel, and, after the application gates pass, registration/call/SMS and N5 flow modification | Physical timing, phone firmware, RF, or a completed IMS-AKA application merely because nrUE attached |
| Cabled / conducted | Prepared gNB radio, attenuators, coax and both phones inside RF shield boxes | Remove simulator flags. The Chapter 6 launcher uses `--tx-att "$CABLED_TX_ATT" --rxgain "$CABLED_RX_GAIN" --backoff "$TX_BACKOFF_DB"`; retain the reviewed hardware selector. No nrUE command runs on a phone | Handset and real physical-layer operation in a contained path, after calibration | OTA coverage or zero leakage |
| Over the air | Authorised spectrum, Chapter 5 survey, suitable antennas, prepared phones and radio | Same hardware launcher/configuration; replace the two conducted settings with `--tx-att "$TX_ATT" --rxgain "$RX_GAIN"`; retain `--backoff "$TX_BACKOFF_DB"` | The handset VoNR/ViNR path recorded in our lab | Other phones/bands, TDD hardware, dedicated GBR radio scheduling, or FR2 hardware |

**RF (Radio Frequency)** means the physical electromagnetic signal. **Conducted** means carrying it through cables rather than open antennas; an **RF shield box** encloses a phone and a coupling antenna. **OTA (Over The Air)** uses open antennas. The cabled settings are deliberately empty in `lab.env`; do not fill them by copying OTA gains.

> **Not verified in our lab:** Confirm the handset coupling, protected power levels and service on your first cabled run.

For an O-RU, use the Chapter 6 section 6.16 hardware launcher, not the split-8 SDR arguments above. Its host-side **O-DU (O-RAN Distributed Unit)** runs the corresponding base-station processing. **Split 8** carries time-domain samples between host and radio; **split 7.2x** divides physical-layer processing and carries **fronthaul**, the host–radio transport. Its **C-plane** controls radio resources, **U-plane** carries user-related radio data, **S-plane** supplies synchronisation and **M-plane** manages the radio. OAI's tutorial supports **Category A**, the radio category with **precoding**, applying transmit weights, on the DU side, here. **PTP (Precision Time Protocol)** timing, **DPDK (Data Plane Development Kit)** packet processing, the network card and isolated processor cores are part of that radio's gates. IMS still uses the same core interfaces explained in section 9.2. We have not run a physical 7.2x O-RU; its n77 simulator twin reached RRCSetup, the initial radio-connection response, in Chapter 6.

## 9.1 Understand what registers, what rings and what carries sound

**What we are doing.** Separate subscriber access, service signalling and media delivery. **IP (Internet Protocol)** addresses packets. A **PDU (Protocol Data Unit)** is a unit of protocol data; a **PDU session** connects a UE to a packet service. A **DNN (Data Network Name)** selects that service. Chapter 8's `internet` session is not an IMS registration. The `ims` session gives the phone an address from `$IMS_POOL` and reachability to `$PCSCF_IP`, both distinct from the internet pool.

**Why.** A phone can browse with IMS absent. A call can ring with a broken return media path. A successful IMS registration does not prove a media codec match or a working dynamic QoS change. These are separate boundaries, so test them separately in simulated, conducted and OTA modes. The upper-layer procedure is the same for **FDD (Frequency Division Duplex)**, separate uplink/downlink frequencies, and **TDD (Time Division Duplex)**, one frequency with direction divided in time. Their radio timing differs, as section 9.2 explains.

### 9.1.1 SIP and the three call-control functions

**SIP (Session Initiation Protocol)** is the request/response protocol that registers an address and creates, changes or ends a call. A SIP **URI (Uniform Resource Identifier)** names an identity, such as `sip:` plus `$SIM1_MSISDN@$IMS_DOMAIN`. An **IMSI (International Mobile Subscriber Identity)** identifies the subscription; an **MSISDN (Mobile Station International Subscriber Directory Number)** is its dialling number. They are not interchangeable, although PyHSS provisions aliases for both. An **IMPI (IMS Private Identity)** is the authentication identity, normally IMSI plus realm here; an **IMPU (IMS Public Identity)** is a reachable service identity. A **realm** identifies the authentication domain. Use `$IMS_DOMAIN`, not a public operator's domain.

A `REGISTER` request establishes a contact binding, the current route to an identity. `INVITE` starts a session offer. SIP replies include `401 Unauthorized` for an authentication challenge, `180 Ringing`, `183 Session Progress` for early progress, and `200 OK` for a successful final result. These labels are protocol meanings, not a fabricated capture of every step in our calls. `ACK` acknowledges an accepted INVITE, `BYE` ends an established dialog, and `CANCEL` stops a pending attempt. A **dialog** is the continuing relationship identified by call identifiers and tags. `UPDATE` and a **re-INVITE**, another INVITE within that relationship, can renegotiate it. `PRACK` acknowledges reliably transmitted provisional responses. A client must implement the actual exchanges it receives; a toy script that sends INVITE and waits only for 200 is insufficient evidence of IMS interoperability.

The **P-CSCF (Proxy Call Session Control Function)** is the UE's first SIP proxy. It learns the UE contact, establishes the signalling security association where negotiated, anchors media through RTPEngine, and acts as an application function towards policy control. The **I-CSCF (Interrogating CSCF)** locates the serving function using subscriber information. The **S-CSCF (Serving CSCF)** authenticates registrations, stores registered identities and applies service-routing rules. **Kamailio** is the SIP server used for all three roles, with a different configuration and port for each. **HSS (Home Subscriber Server)** supplies IMS subscriber profiles and authentication vectors; **PyHSS** is the implementation used here. This HSS does not replace Open5GS's access-subscription functions.

**Diameter** is the request/answer protocol between the CSCFs and HSS. **Cx** is its IMS subscriber/authentication interface. The I-CSCF listens on SIP 4060 and Diameter 3869, S-CSCF on SIP 6060 and Diameter 3870, and PyHSS on Diameter 3875. The P-CSCF's UE-facing SIP entry is 5060 before security negotiation. **UDP (User Datagram Protocol)** sends independent datagrams; **TCP (Transmission Control Protocol)** supplies a reliable byte stream. Both are enabled for the SIP listeners. Large SIP messages may switch to TCP. That exposed the wrong-source-socket fault described in section 9.3.

### 9.1.2 SDP, media and codecs

**SDP (Session Description Protocol)** is the body describing offered media addresses, ports and formats. It is carried inside SIP; it does not carry the sound itself. An `m=audio` line proposes an audio stream, `m=video` proposes video, `a=rtpmap` binds a payload number to a format, and `a=fmtp` supplies format parameters. A video port of zero, `m=video 0`, rejects/disables that media component. Payload numbers identify formats within the negotiation; a dynamic number such as 115 is not universally “H.264 High”.

**RTP (Real-time Transport Protocol)** carries the timestamped, sequenced audio/video packets. **RTCP (RTP Control Protocol)** carries reports/control associated with RTP. A **codec** encodes and decodes media. **AMR-WB (Adaptive Multi-Rate Wideband)** is the voice codec in the recorded calls; its RTP timestamp clock is 16 kHz. **H.264**, also called AVC, is the recorded video codec; its RTP clock is 90 kHz. These clocks describe timestamp units, not packet rates or RF frequencies. **H.265**, or HEVC, is another video codec offered by one phone but removed by our specific interoperation workaround.

An H.264 **profile** selects coding-tool constraints, while a **level** bounds decoder workload such as picture processing and bitrate. **Baseline**, **Constrained Baseline** and **High** describe different profile/tool combinations. The hexadecimal `profile-level-id` has three octets: profile identification, constraint flags and level identification. In our workaround `42C01F` becomes `428016`: `0x42` is retained, constraint flags change from `0xC0` to `0x80`, and level identification changes from `0x1F` (31) to `0x16` (22). This is more than changing a printed decimal level. **SPS (Sequence Parameter Set)** carries coded-stream parameters; `sprop-parameter-sets` embeds parameter sets in SDP. An embedded SPS contradicting the rewritten offer can still make the receiver reject video. Section 9.8 reproduces the exact four-part route.

**RTPEngine** is the media relay controlled by the P-CSCF. It rewrites negotiated endpoints and forwards media on `$IMS_GW`, ports 49000–50000; its control socket is UDP 2223. Our configuration does not establish that it transcodes every incompatible codec. **Transcoding** means decoding one format and encoding another. Rewriting SDP does not itself turn High-profile encoded pictures into Baseline pictures. The recorded success is for the tested phones responding to the changed negotiation.

### 9.1.3 Authentication and signalling security

**IMS-AKA (IMS Authentication and Key Agreement)** authenticates the IMS subscriber using a challenge and SIM-derived response. **K** is the long-term subscriber key, **OPc** the operator-specific derived authentication constant, and **SQN (Sequence Number)** the freshness counter. Their values stay in protected input files. The public example keys already in `lab.env` are only for this isolated lab. An IMS challenge supplies **RAND**, a random challenge, and **AUTN**, an authentication token. The UE checks network authenticity/freshness and derives **RES**, its response, plus **CK/IK**, cipher/integrity key material. PyHSS and the SIM must agree. Access authentication in Chapter 8 and this SIP registration are separate exchanges even when they use the same provisioned subscription.

**IPsec (IP Security)** provides network-layer security associations. **ESP (Encapsulating Security Payload)** carries protected traffic; **integrity** detects unauthorised modification and **encryption** hides contents. The P-CSCF config explicitly prefers `"null"` encryption. The recorded phones used ESP with null encryption, which allowed SIP inspection in private N3 captures. That does not mean no integrity protection or that all ESP is readable. Never publish raw security headers or authentication vectors. Ports 5100 and 6100, with ten configured connections, belong to this P-CSCF's negotiated IPsec sockets; ordinary SIP remains on 5060. **XFRM** is Linux's framework for IPsec state/policy.

A generic SIP username/password client is not automatically an IMS-AKA client. In `src/scscf/scscf.cfg`, `REG_AUTH_DEFAULT_ALG` is `"HSS-Selected"`; in `kamailio_scscf.cfg:730–760`, `route[REGISTER]` uses `$aa`, the requested authentication algorithm, and falls back to MD5 when it is absent. **MD5 Digest** is a challenge/response scheme and is not evidence of SIM authentication. Do not weaken the deployed HSS or remove security checks to make a desktop client appear to pass. Section 9.9 gives the evidence needed to qualify one.

### 9.1.4 DNS is part of registration

**DNS (Domain Name System)** resolves service names. A **NAPTR (Naming Authority Pointer)** record chooses a service/transport; an **SRV (Service)** record gives priority, weight, port and target; an **A record** maps a name to an IPv4 address; a **CNAME (Canonical Name)** aliases another name. **IPv4** is the four-octet IP address format used in this lab. The `ims_zone` source contains:

```text
@ 1D IN NAPTR 100 10 "s" "SIP+D2T" "" _sip._tcp.IMS_DOMAIN.
@ 1D IN NAPTR 100 10 "s" "SIP+D2U" "" _sip._udp.IMS_DOMAIN.
_sip._udp               1D SRV 0 0 4060 icscf
_sip._tcp               1D SRV 0 0 4060 icscf
icscf                   1D IN CNAME ims-icscf.ims.svc.cluster.local.
```

`IMS_DOMAIN` is an upstream template token, replaced at start-up with `$IMS_DOMAIN`; do not enter that literal as your domain. NAPTR order/preference are 100/10 here; the `s` flag points to SRV processing. Both transport paths lead to the I-CSCF. Each CSCF/HSS name aliases a headless Kubernetes Service whose DNS answer supplies the current pod A record. The DNS server is **BIND**, listening through the fixed Service `$IMS_DNS_CLUSTER_IP:53`, over UDP and TCP. It forwards other lookups to cluster DNS at the kubeadm default 10.96.0.10. If your cluster DNS differs, that is a configuration change to review, not a phone-band problem. The phone obtains the P-CSCF address through session configuration; that does not eliminate the servers' DNS dependencies.

## 9.2 Follow policy to the radio bearer, in any band

**What we are doing.** Relate a media stream to its requested packet treatment and the radio's actual implementation. **QoS (Quality of Service)** describes packet treatment. A **QoS flow** is the unit of differentiated treatment within a PDU session. **QFI (QoS Flow Identifier)** labels one such flow; **5QI (5G QoS Identifier)** names its treatment category. QFI 2 does not mean 5QI 2. In a recorded voice call QFI 2 carried 5QI 1; video QFI 3 carried 5QI 2.

**Why.** We initially had multiple failures behind apparently successful calls. Policy created flows, but the gNB failed to store/report them, then failed to encode the response, then corrupted media headers. Trace the whole chain before claiming QoS.

**AMF (Access and Mobility Management Function)** manages access/mobility and forwards core/radio signalling. **SMF (Session Management Function)** manages PDU sessions. **UPF (User Plane Function)** forwards their data. **PCF (Policy Control Function)** authorises policy. **AF (Application Function)** supplies application media requirements; the P-CSCF takes that role. **N5** is AF–PCF policy authorisation. **Rx** is the older Diameter application-policy interface. Open5GS 2.7.5's PCF does not provide the Rx path needed here, so our P-CSCF enables N5, not Rx. Enabling an Rx module alone cannot create an interface the PCF lacks.

**NRF (Network Repository Function)** supports service registration/discovery; **SCP (Service Communication Proxy)** routes core service requests. N5 requests use HTTP service calls via the SCP on 7777, and the P-CSCF listens on its pod address:7777 for callbacks. **HTTP (Hypertext Transfer Protocol)** carries those requests. The source requires `modparam("http_client", "useragent", "AF")`; without that User-Agent, the SCP rejected the P-CSCF. A **callback** is a later request to the application following its original request.

**PCC (Policy and Charging Control)** rules authorise requested media treatment. The subscriber's `ims` default flow is 5QI 5 for signalling, with **ARP (Allocation and Retention Priority)** 1. Voice rules request 5QI 1, ARP 2; video requests 5QI 2, ARP 4. **GBR (Guaranteed Bit Rate)** is a requested guaranteed-rate traffic class; **GFBR (Guaranteed Flow Bit Rate)** and **MFBR (Maximum Flow Bit Rate)** are flow-level rates. The provisioner supplies voice GBR/maximum 128/128 kbit/s and video 1024/2048 kbit/s in each direction. These are configured policy envelopes, not measured codec rates. The IMS default signalling flow is not itself a GBR voice bearer.

**N2** carries gNB–AMF **NGAP (NG Application Protocol)** signalling over **SCTP (Stream Control Transmission Protocol)** port 38412. **NAS (Non-Access Stratum)** is UE/core signalling transported through the RAN. **N3** carries gNB–UPF data in **GTP-U (GPRS Tunnelling Protocol, User plane)** over UDP 2152. **N4** carries SMF–UPF **PFCP (Packet Forwarding Control Protocol)** over UDP 8805. PFCP installs a **PDR (Packet Detection Rule)** identifying traffic and a **FAR (Forwarding Action Rule)** determining its forwarding/buffering action. The **downlink (DL)** goes towards the UE; **uplink (UL)** goes from it.

The PCF authorises media from SDP; the SMF updates session rules, asks the AMF to send PDU Session Resource Modify, and the gNB signals the UE by **RRC (Radio Resource Control)** reconfiguration. The reply must identify the successfully added/modified QFIs. Our fault record shows the SMF retaining DL buffering when that list omitted the new QFI. A successful SIP exchange without this complete response is insufficient.

A **DRB (Data Radio Bearer)** carries radio user data. **SDAP (Service Data Adaptation Protocol)** maps QoS flows onto DRBs and supplies the configured header. **PDCP (Packet Data Convergence Protocol)** is the next radio user-data layer, handling functions including sequencing/security. Our patch maps several flows onto the IMS session's existing single DRB. It does not create a dedicated voice/video GBR DRB. UL GTP-U still uses default QFI 1 here; the source chooses `req_drb->qosFlows[0].qfi`. Thus a graph showing separate QFIs is not proof of separate radio scheduling or correct per-flow UL policing.

![Figure 9-1: IMS components and their real cluster interfaces](images/diagrams/ch09-ims-cluster.svg)
*Figure 9-1: IMS shares one pod network for its UPF, P-CSCF and media relay. The internet UPF remains separate; the stable N3 address is not the headless N4 endpoint.*

![Figure 9-2: A call authorises media through N5 and adds a radio QoS flow](images/diagrams/ch09-call-qos.svg)
*Figure 9-2: The simplified voice sequence emphasises the response that releases DL buffering. Exact SIP provisional/precondition ordering depends on the endpoints.*

**Before you start.** Have the Chapter 5 band plan and Chapter 6 hardware/timing procedure. **3GPP (3rd Generation Partnership Project)** publishes mobile-network standards; **TS (Technical Specification)** identifies one of those documents. No new transmitter or core session starts while reviewing this section.

**Steps.** First review the band-variable method below. Then calculate both conducted directions and write down the actual radio timing. The human performs any physical calibration through Chapter 6's supervised procedure, in simulated, conducted and OTA order.

### 9.2.1 Start with the selected band, then the examples

The method starts with `$NR_BAND`: take UL/DL edges and raster from OAI `common/utils/nr/nr_common.c`, `nr_bandtable[]`; choose an OAI reference for the band/grid; adapt it with section 6.13.1; take UE flags from the running gNB's `Command line parameters for OAI UE: ...` line. **NR (New Radio)** is the 5G radio technology. A **raster** is an allowed frequency grid. **SCS (Subcarrier Spacing)** is spacing between adjacent waveform subcarriers; **numerology** is its index, with SCS = 15 × 2^μ kHz. **PRB (Physical Resource Block)** is twelve subcarriers over the defined radio time resource. Do not change only `--band` and keep another band's frequencies, random access and grid.

See Table 5-1 and sections 5.8.5–5.8.9 for the complete method and examples: low-band n28 FDD, our n1 FDD, n41/n77/n78 TDD, and n257. The n1 historical cell is 52 PRB at 15 kHz; section 5.8.6 supplies its raster-compliant replacement, whose UE SSB start is 202. **SSB (Synchronisation Signal Block)** carries synchronisation/broadcast signals; its UE start flag is not an absolute frequency. The n78 reference uses 106 PRB at 30 kHz, with UE `-C 3619200000 --CO 0 --ssb 516`. `--CO` is UL-minus-DL frequency offset. n1 requires a paired negative offset; TDD uses zero. Chapter 6 section 6.14 explains OAI's band-derived duplex, `get_frame_type()` and FDD removal of a leftover TDD block in `fix_scc()`.

**FR1 (Frequency Range 1)** includes paired FDD, unpaired TDD, **SDL (Supplementary Downlink)** and **SUL (Supplementary Uplink)** bands. SDL n75/n76 and SUL bands such as n80–n84/n86 are additional directional resources; they cannot alone carry this two-way standalone registration/call exercise. n85 has paired UL/DL entries in this pin: do not label the entire n80–n86 number range SUL. Shared/unlicensed n46, n48, n96 and n102 still need the applicable access/coexistence and authorisation arrangements. **NR-U** means NR operation in unlicensed spectrum; **CBRS (Citizens Broadband Radio Service)** names the shared-access regime associated with n48 in its relevant region. A table entry does not establish implementation of spectrum coordination or listen-before-talk. Those are separate gates. The table extends FR1 to 7.125 GHz; radio reach and phone support must cover the actual occupied channel, not just its centre.

**FR2 (Frequency Range 2)** includes **mmWave (millimetre-wave)** radio bands. n257/n258/n260/n261 are in this OAI table, while n259/n262 are not. The reference `ci-scripts/conf_files/gnb.sa.band257.u3.66prb.rfsim.conf` can be simulated without mmWave equipment: Chapter 6 reached RRCSetup using `-C 27975360000 --numerology 3 --ssb 48`, 66 PRB. FR2 supports 120 kHz data-grid examples and 120/240 kHz SSB choices in the broader specification; do not infer every combination from this one file. The separate hardware reference is `targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band257.u3.32prb.usrpx410.conf`, requiring its X410-based external radio chain. `doc/analog_beamforming.md` explains **beamforming**, directing antenna-array energy, and incomplete split-mode support.

> **Not verified in our lab:** Check n259 and n262 against the TS 38.101-2 release you follow and confirm support in your OAI build. Verify IMS on your FR2 radio and handset before relying on it.

For radio reach, Chapter 6 Table 6-15 is the procurement gate: bladeRF 2.0 nominally covers 47 MHz–6 GHz and B2xx 70 MHz–6 GHz, so neither covers all n96/n102 or direct FR2. N310 and X310 with UBX-160 also have a cited 6 GHz upper reach; their different channel widths do not extend that RF edge. X410 reaches 7.2 GHz, covering the upper FR1 tuning range but not direct FR2. LimeSDR USB's cited reach is up to 3.8 GHz, while Mini's is 3.5 GHz: the USB reaches the nominal n78 upper edge while the Mini covers only part of n78. Neither covers all of n77 or the higher bands. Our bladeRF 1 is a different model, nominally 300 MHz–3.8 GHz; it reaches low FR1/n1 and part of n77, not n46/n79/n96/n102 or direct FR2. Do not apply the 2.0 range to it. These are provisional specifications for the models listed in Chapter 6. Every class still needs model-specific bandwidth, duplex, driver and antenna verification. FR2 needs frequency converters or a dedicated FR2 radio, appropriate arrays and beam control. An O-RU supports its stated band/radio profile, not every band a host configuration can name; use section 6.16 for Category A, timing and transport gates. **NTN (Non-Terrestrial Network)** satellite references for n254/n255/n256 add delay/Doppler considerations; their presence does not prove NTN voice latency or this kit's IMS operation over satellite. Inspect the phone's exact regional model and supported standalone bands as in Chapter 8 before a physical test. All bands require site-specific spectrum/power authorisation in writing from the national regulator.

### 9.2.2 Budget the shield-box path and record timing

Use this arithmetic separately for DL and UL: receiver input dBm = transmitter output dBm − cable loss dB − fixed attenuation dB − coupling loss dB. **dBm** expresses power relative to one milliwatt; **dB** expresses a ratio. With explicitly assumed DL output +10 dBm, 2 dB cables, 60 dB fixed pads and 20 dB coupling loss, input is +10 − 2 − 60 − 20 = −72 dBm. With assumed phone UL maximum +23 dBm and the same losses, the gNB input is +23 − 20 − 60 − 2 = −59 dBm. These assumed powers/losses are calculation inputs, not measurements or universal damage limits. Coupling loss changes with phone position and frequency. Check the actual receiver operating/damage specifications, attenuator rating and peak-power margin before connecting anything. Never connect TX directly to RX.

Simulated mode has no RF budget: TCP 4043 carries sample streams, and the Chapter 7 noise model is not a calibrated dBm receiver input. In conducted mode, assemble with transmitters stopped, use maximum reviewed attenuation, close both boxes, measure leakage, then let the human start the authorised test and step down attenuation while watching **RSRP (Reference Signal Received Power)** and **SNR (Signal-to-Noise Ratio)**. Fill `$CABLED_TX_ATT`/`$CABLED_RX_GAIN` from that calibration. Phone transmit power remains controlled by the modem/network; `$CABLED_UE_TX_GAIN`/`$CABLED_UE_RX_GAIN` apply only when replacing the phones with SDR UEs. FDD needs separate frequency-appropriate DL/UL coupling paths or a reviewed duplexer arrangement. TDD needs switching-compatible coupling/combining, suitable isolation and timing. OTA substitutes authorised antennas/gains and repeats the same call/media gates. A shield box does not remove responsibility for its leakage.

For TDD, record the actual slot pattern beside call metrics. A **slot** is a radio scheduling interval, 1/2^μ milliseconds here. The Chapter 6 n78 example's DDDDDDDSUU pattern has ten slots in 5 ms; its mixed slot reserves six DL symbols, four guard symbols and four UL symbols. A guard interval allows direction switching. UL voice packets may wait for an UL opportunity even when their average bitrate is small. **SR (Scheduling Request)** asks the gNB for UL resources. In `openair2/LAYER2/NR_MAC_gNB/nr_radio_config.c`, `set_SR_periodandoffset()` chooses SR timing with the UL slot structure; inspect its actual period and offset rather than asserting voice always has a particular latency. In this source the FDD branch sets SR offset to slot 1; at 15 kHz the first selection is `sl10`, ten 1 ms slots, so the configured SR period is 10 ms. For the n78 reference, `get_first_ul_slot(fs, true)` includes the mixed slot: DDDDDDDSUU first permits UL at index 7, selects `sl10`, and ten 0.5 ms slots give 5 ms. These are source-derived scheduling values, not measured call latency; confirm the actual RRC configuration for another pattern/numerology. Shorter slots do not guarantee shorter application delay if SR/grants or radio processing are delayed. Rfsim wall time also depends on processor capacity. For a 7.2x O-RU include PTP lock and fronthaul counters with these observations; USB-only diagnostics do not apply to that path.

**Check.** Your band/reference, occupied grid, supported phone/radio chain, both conducted budgets and actual FDD/TDD timing are written down. Empty conducted gains remain a failed physical-start gate. A simulator configuration is not evidence for a physical radio chain.

**If it goes wrong.** Unsupported band direction → SDL/SUL need a compatible two-way arrangement, not a renamed n1 file. Plausible centre but unusable channel → check the whole occupied width and driver. TDD delay/overruns → pattern, SR, switching and processor timing before changing IMS policy. An O-RU timing failure additionally needs its PTP/fronthaul checks.

> **With an AI agent.** Give the agent public band/reference settings and assumed/measured budget inputs. Permit calculations/source review only.
>
> ```text
> Check this band-variable IMS radio plan against nr_bandtable[] and the
> complete OAI reference. Separate FDD/TDD/SDL/SUL, SDR reach and simulator
> capability. Recompute both shield-box budgets and SR timing. Do not probe
> a radio, assign unmeasured gains or start any transmitter.
> ```
>
> The human independently verifies hardware limits and the physical-start gate.

## 9.3 Read the IMS deployment before applying it

**What we are doing.** Inspect the rendered IMS directory created in section 2.5 and understand every configuration family's role. A **ConfigMap** stores configuration data in Kubernetes. A **Deployment** maintains replaceable pods. A **Service** supplies stable discovery/reachability. A **headless Service**, `clusterIP: None`, returns endpoint addresses without a translating virtual IP. A **PVC (PersistentVolumeClaim)** requests persistent storage. **MySQL** stores CSCF/PyHSS relational data; **MongoDB** stores the Open5GS subscribers and later messaging state. They serve different applications.

**Why.** `cloud/ims/README.md` retains stage-one prose saying no N5 and calling PFCP a ClusterIP. The current files say otherwise. Read the source that will run. A rendered configuration, an applied ConfigMap and a running process are three different states.

**Before you start.** Chapter 3's single-server core passes. The current deployment uses `local-path` storage, not Chapter 11's Longhorn conversion. No UE is attached during disruptive installation. Simulated mode still joins the live core; reserve its test identities and maintenance window. For conducted and OTA, stop the physical cell under human supervision before core restarts. FDD/TDD have identical IMS manifest content.

**Steps.**

1. List and inspect configuration without printing credentials:

```bash
# on the core server
find "$KIT/rendered/$SITE/ims" -maxdepth 2 -type f -not -name '*.env' -not -name '*.key' | sort
rg -n 'clusterIP: None|ims-upf-pfcp|cp -rL|PORT_MIN|PORT_MAX|nodeSelector' \
  "$KIT/rendered/$SITE/ims/20-backend.yaml" \
  "$KIT/rendered/$SITE/ims/25-cscf.yaml" \
  "$KIT/rendered/$SITE/ims/30-ims-core.yaml"
```

You should see these source field criteria, not a claim of running pods:

```text
ims-upf-pfcp has clusterIP: None
P-CSCF copies with cp -rL
RTPEngine PORT_MIN 49000 and PORT_MAX 50000
nodeSelector refers to the intended lab node after rendering/placement
```

2. Follow the files in application order. `00-namespace.yaml` creates `ims` and `ims-env`. That shared map supplies MCC/MNC, DNS/MySQL names, relay address and Diameter ports. **MCC (Mobile Country Code)** and **MNC (Mobile Network Code)** form the **PLMN (Public Land Mobile Network)** identity. `10-configmaps.yaml` is generated, never the editing source. `20-backend.yaml` creates MySQL storage, DNS, PyHSS and their Services. Its seed container copies the image's initial MySQL data into an empty PVC. `25-cscf.yaml` creates separate I-/S-CSCF pods with headless SIP/Diameter discovery. `30-ims-core.yaml` deliberately groups UPF, P-CSCF and RTPEngine into one pod network.

3. Understand the generated maps. `gen-configmaps.py` declares `COMPONENTS = ["dns", "pyhss", "icscf", "scscf", "pcscf", "rtpengine", "ims-upf"]` and uses `key = rel.replace(os.sep, "_")`. A key cannot contain `/`, so `route/mo.cfg` becomes `route_mo.cfg`. The P-CSCF volume's `items` maps it back to `route/mo.cfg`. The container's exact command is:

```bash
cp -rL /mnt/pcscf-cm/. /mnt/pcscf/ && exec /kamailio_init.sh
```

This is quoted container source, not a host command to run. `-r` copies directories, `-L` follows ConfigMap symlinks, `.` includes the complete directory, and `exec` replaces the shell with the entrypoint. The writable **emptyDir**, temporary pod-local storage, receives ordinary files. Without `-L`, the old copy left a dangling `route/` link and Kamailio could not load its routes. Regenerate maps after editing the source files; restart only the affected process after reviewing the consequence.

Table 9-2: Configuration files below `cloud/ims/src/`, with their operational purpose. Paths remain the same under the rendered copy.

| Files | What to understand before editing |
|---|---|
| `dns/ims_zone`, `named.conf`, `dns_init.sh` | NAPTR/SRV/CNAME hierarchy, fixed DNS Service, cluster forwarder and token substitution before BIND starts. The init script still attempts unused legacy zone substitutions; inspect actual BIND start success rather than treating each legacy warning as failure. |
| `pyhss/config.yaml`, `pyhss_init.sh` | Bind/realm, Cx port, MySQL/Redis connection and profile paths. **Redis** holds supporting in-memory state. Init creates the database user, substitutes runtime values, starts Redis/API/Diameter/HSS services with spacing. SQL echo is enabled in this lab source: logs can contain sensitive values. |
| `pyhss/default_ifc.xml`, `default_sh_user_data.xml` | **iFC (Initial Filter Criteria)** selects application-server routing. Priority 11 copies REGISTER to SMSC:7090; priority 20 sends originating MESSAGE to SMSC:5060. The Sh template is supporting subscriber data; it is not a second SMS transport. |
| `icscf/icscf.cfg`, `icscf.xml`, `kamailio_icscf.cfg`, `icscf_init.sh` | Listener/realm switches; Diameter peer settings; actual SIP routing; database seeding, trusted IMS domain and S-CSCF selection before launching Kamailio. |
| `scscf/scscf.cfg`, `scscf.xml`, `kamailio_scscf.cfg`, `scscf_init.sh` | HSS-selected authentication, listener and features; Cx peers; registrar/originating/terminating routes; schema creation and runtime substitution. `CxDataType_Rel6.xsd`, `Rel7.xsd`, `Rel8.xsd` define accepted subscriber-profile XML shapes; Rel7 is selected by `user_data_xsd`. |
| `pcscf/pcscf.cfg`, `pcscf.xml`, `kamailio_pcscf.cfg`, `pcscf_init.sh` | UE/pod listeners, IPsec and N5 feature switches; legacy Diameter peer config; module parameters plus PIN_SOCKET/SDP routes; database/schema setup and environment substitution. `tls.cfg` is the optional **TLS (Transport Layer Security)** configuration; TLS listeners are disabled here. |
| `pcscf/route/register.cfg`, `mo.cfg`, `mt.cfg`, `rtp.cfg` | Pending/accepted registration and N5 signalling policy; **MO (Mobile Originated)** call handling; **MT (Mobile Terminated)** handling; RTPEngine control. Media authorisation parses SDP replies and creates/patches/deletes application sessions. |
| `pcscf/route/websocket.cfg`, `xmlrpc.cfg`; both `dispatcher.list` files | Optional browser transport and management routes, and destination lists for optional dispatch. **WebSocket** is a persistent browser connection; **XML-RPC** is a remote procedure-call format. Their presence in the map does not enable every feature flag. |
| `ims-upf/upf.yaml`, `tun-create.sh` | N4 advertises the headless PFCP name; N3 advertises `$IMS_UPF_N3_IP`; the `ims` pool uses `ogstun2`. Init creates/raises the tunnel and assigns `$IMS_GW` with the pool prefix. No masquerading or forwarding is added. |
| `rtpengine/rtpengine_init.sh` | Builds command options from interface, table, ports and TOS. `TABLE=-1` selects userspace forwarding. Legacy route/module attempts exist in the entrypoint; shared-pod addressing supplies the actual local UE path. Confirm the running relay's listener rather than requiring a kernel module. |
| `UPSTREAM_COMMIT`, `LICENSE.docker_open5gs`, `IMAGE_DIGESTS.txt` | Adaptation provenance, retained upstream licence and image references. Moving `master` image tags are not immutable build proof; retain the delivered image digests in the lab's build record. |

`src/pcscf/pcscf.cfg` enables `WITH_NAT` and `FORCE_RTPRELAY` for SIP/media handling. Those module names do not mean the IMS UPF performs IP masquerading. **NAT (Network Address Translation)** rewrites packet addresses/ports; this pod deliberately preserves UE source addresses. `ogstun2` is a Linux **TUN**, an IP packet interface. P-CSCF and relay bind its gateway address directly. The internet UPF's forwarding policy remains a separate path.

4. Read the socket fix in `kamailio_pcscf.cfg`, `route[PIN_SOCKET]`, around 836:

```text
route[PIN_SOCKET] {
    if ($Ri == "UE_SIDE_IP") {
        $fs = "udp:CORE_SIDE_IP:5060";
    } else if ($fs == $null || $(fs{s.select,1,:}) != "UE_SIDE_IP") {
        $fs = "udp:UE_SIDE_IP:5060";
    }
}
```

`$Ri` is the receive address; `$fs` selects the send socket. These uppercase tokens are Kamailio substitution names, not new shell variables. `pcscf.cfg` maps UE_SIDE_IP to `$PCSCF_IP` and CORE_SIDE_IP to the pod IP. Traffic arriving from the UE side needs the pod-side source towards the CSCFs. Return traffic needs the UE side unless an IPsec forwarding socket is already chosen. The route fixes the recorded loss of large TCP INVITEs sent towards the core from 10.46.0.1. `mhomed=1` alone did not prevent that failure.

**Check.** The rendered path has all five manifest stages; headless PFCP and socket/copy fixes match the source; identity, pool and node values match `lab.env`. A source inspection passes only this review gate. The next section proves deployment.

**If it goes wrong.** Missing rendered directory → return to section 2.5; do not deploy historical addresses from `cloud/ims` directly. Stale generated map → edit `src/`, regenerate, review. Pending MySQL PVC/pod → inspect local-path and node placement, not the phone's APN. A missing **APN (Access Point Name)**, the handset's data-service setting corresponding here to a DNN, is diagnosed only after the servers run.

> **With an AI agent.** Give the core-role agent the rendered non-secret addressing fields, `gen-configmaps.py`, manifests and route names. Allow read-only review or edits in its own worktree; no cluster writes, credential dumps or radio starts.
>
> ```text
> Trace every IMS config family to its mount and entrypoint. Explain the
> shared ogstun2 namespace, PIN_SOCKET, cp -rL, headless PFCP and N5 flag.
> Report stale prose separately from executable settings. Show a sanitised
> diff and the section 9.3 gate; do not read secrets or deploy anything.
> ```
>
> The human reviews all proposed files and repeats the rendered-value check.

## 9.4 Deploy IMS and establish two PFCP associations

**What we are doing.** Install the reviewed IMS workloads, then restore the IMS UPF peer intentionally deferred in Chapter 3. An **association** is the PFCP relationship between SMF and a UPF; two distinct UPFs require two associations. **kube-proxy** implements Kubernetes Service packet forwarding, including address translation for ordinary ClusterIP Services.

**Why.** The IMS PFCP Service originally translated packets through kube-proxy. Heartbeats broke, the SMF removed IMS sessions, and calls/data disappeared. The repair was headless PFCP. The SMF resolves that headless name only at start-up in this deployment. An `ims-core` replacement changes its pod address; restart SMF afterwards. Open5GS 2.7.5's AMF then retains contexts pointing at the old SMF address unless AMF is restarted too. Fault O12 produced Service Requests every ten seconds with “reactivation failed”. The recovery order is SMF → AMF → gNB, with endpoint readiness first.

**Before you start.** Review attached UEs and agree an empty maintenance window. Simulated: stop only the agreed test UEs/gNB; do not assume simulated means isolated from the core. Conducted: phones disconnected from service, boxes retained closed, physical cell stopped by its human operator. OTA: same service interruption, then an authorised human restart. Band/duplex settings do not change in this section. For a 7.2x cell preserve the section 6.16 restart/timing gate. Have the trusted offline images available; these commands do not promise first installation can download anything without a network.

**Steps.**

1. Check the intended cluster and recent AMF activity privately:

```bash
# on the core server
kubectl config current-context
kubectl get nodes -o wide
kubectl -n open5gs logs deploy/open5gs-amf --since=5m --tail=120
```

You should see the intended lab context/nodes. Logs require human review for active subscriptions and sessions; no grep of recent lines proves nobody is attached. Cross-check the Chapter 8/12 subscriber/session observations and stop if ownership is uncertain. Do not paste raw identities into an agent prompt.

2. During the agreed window deploy the rendered directory:

```bash
# on the core server
"$KIT/cloud/ims-deploy.sh" "$KIT/rendered/$SITE"
```

You should see the script apply namespace/maps/backend/CSCF/core resources, wait for all IMS pods, list the IMS N3 Service, and complete SMF then AMF rollouts. It ends by asking for a gNB restart. Do that once, after step 4. Internally it runs `python3 gen-configmaps.py`, applies `00-namespace.yaml 10-configmaps.yaml 20-backend.yaml 25-cscf.yaml 30-ims-core.yaml`, and waits `--timeout=900s`. It sources `cloud/k8s-base/deploy-common.sh`, which validates the cluster against the selected rendered profile and applies placement transformation. Do not bypass that check by falling back to an unrelated profile. The complete five-file loop is the manual equivalent; it still needs map regeneration, placement review, readiness and restart order.

This first invocation may still show only the internet PFCP peer, because Chapter 3 deliberately removed the absent IMS peer. That is an intermediate state, not the final gate. Avoid re-running the wrapper merely to see another restart.

3. Prepare the values change in a new file, inspect it and make it authoritative:

```bash
# on the core server
umask 077
set -o noclobber
python3 "$KIT/book/tools/ch03-prepare-values.py" --with-ims \
  "$KIT/rendered/$SITE/open5gs/5gSA-values.yaml" > "$HOME/ch09-values.yaml"
diff -u "$KIT/rendered/$SITE/open5gs/5gSA-values.yaml" "$HOME/ch09-values.yaml"
```

You should see a values diff whose intended addition is:

```yaml
# under smf.customOpen5gsConfig.smf.pfcp.client.upf
- address: ims-upf-pfcp.ims.svc.cluster.local
  dnn:
  - ims
```

`diff` exits 1 when differences exist; that is expected for this comparison. Any other unexpected change needs review before continuing. The helper preserves Chapter 3's metrics/budget/address overlay. The SMF's `parameter.no_pfcp_rr_select: true` prevents choosing a non-matching UPF as fallback; its session pools and `p-cscf` announcement must still match `$IMS_POOL`, `$IMS_GW` and `$PCSCF_IP`. Do not move IMS onto the internet UPF to suppress a resolution failure.

```bash
# on the core server, after reviewing the values diff
install -m 600 "$HOME/ch09-values.yaml" "$KIT/rendered/$SITE/open5gs/5gSA-values.yaml"
helm template open5gs "$KIT/cloud/open5gs/chart" -n open5gs \
  -f "$KIT/rendered/$SITE/open5gs/5gSA-values.yaml" > "$HOME/ch09-core-manifest.yaml"
kubectl diff -n open5gs -f "$HOME/ch09-core-manifest.yaml"
```

You should see rendered resources and the proposed live-resource differences. `kubectl diff` also returns 1 for differences. Review ConfigMaps and pod-template hashes because an apply can trigger rollouts. The chart is the vendored 2.3.4 chart; do not fetch/update dependencies. Apply the approved result using the kit's existing-release path:

```bash
# on the core server, during the same maintenance window
"$KIT/cloud/open5gs/deploy.sh" "$KIT/rendered/$SITE" --apply
kubectl -n open5gs rollout restart deploy/open5gs-smf
kubectl -n open5gs rollout status deploy/open5gs-smf --timeout=180s
kubectl -n open5gs rollout restart deploy/open5gs-amf
kubectl -n open5gs rollout status deploy/open5gs-amf --timeout=180s
```

You should see:

```text
applied; restart only the NFs whose ConfigMaps changed (SMF => then AMF => then gNB)
```

Then both rollouts must finish. `deploy.sh --apply` calls `helm template ... | kubectl apply`, avoiding a Helm upgrade's unwanted Service recreation. It does not advance Helm's stored release revision. Explicit restarts above load the new configuration in the intended order even if configuration hashes already caused replacements. Record any earlier restart; do not call this a transactional, interruption-free operation.

4. Prove the endpoint and associations, then let the human restart the selected gNB using the already reviewed Chapter 6/7 launcher. Simulator uses the test configuration and `--rfsim`; conducted uses calibrated gains/closed boxes; OTA uses authorised gains/antennas. Do not issue a broad process kill on a multi-role host.

```bash
# on the core server
kubectl -n ims get pods -o wide
kubectl -n ims get svc ims-upf-pfcp -o jsonpath='{.spec.clusterIP}{"\n"}'
kubectl -n ims get endpoints ims-upf-pfcp -o wide
kubectl -n ims get svc ims-upf-gtpu -o wide
kubectl -n open5gs logs deploy/open5gs-smf --since=5m | rg 'PFCP associated|restor|No UPF'
```

You should see:

```text
None
```

That line is the headless Service's clusterIP. Also require one ready `ims-core` pod, its endpoint address on PFCP 8805, N3 external address equal to $IMS_UPF_N3_IP, and two `PFCP associated` events against distinct current UPF pod addresses. These are field criteria, not invented full log lines. Wait beyond the initial exchange: repeated “restored” cycles, lost heartbeats or `No UPF` fail the gate. Count endpoints and correlate both peers; two repeated messages for the same peer are not two associations.

**Check.** IMS workloads ready, correct headless N4 endpoint, correct N3 external address, two stable current PFCP associations, AMF restarted after the last SMF replacement, and the selected gNB's NG Setup/session gates repeated. Fresh `ims-core` recreation later repeats this dependency chain.

**If it goes wrong.** PFCP flaps → check `clusterIP: None` and endpoint, not a firewall hole through another translating Service. New IMS pod but old SMF peer → restart SMF after DNS/endpoints exist. Data dead after SMF restart → AMF contexts are stale; restart AMF then the agreed gNB. P-CSCF-only restart → section 9.10 registration recovery, without gratuitously replacing its UPF pod.

> **With an AI agent.** Supply sanitised peer addresses, manifest diff and rollout order to the core agent. It may prepare/review files and read approved logs. The human checks attached users and approves this concrete deployment window before writes; the RAN agent never starts a transmitter itself.
>
> ```text
> Review this IMS/core change against section 9.4. Show the exact rendered
> resource diff, all restart effects, headless endpoint and the two distinct
> PFCP associations. Do not infer zero users from a short log window. Wait
> for the agreed maintenance decision before applying; never restart a radio.
> ```
>
> Accept the actual association/rollout outputs, not “IMS looks healthy”.

## 9.5 Provision the IMS identities and prove discovery

**What we are doing.** Add HSS authentication and service profiles for the Chapter 3 subscriptions. **AUC (Authentication Centre)** is PyHSS's authentication record. Its `SUBSCRIBER` and `IMS_SUBSCRIBER` records link the access identity, dialling number, services and serving CSCF. A **REST API (Representational State Transfer Application Programming Interface)** exposes resource operations over HTTP; PyHSS uses port 8080 inside the cluster.

**Why.** Open5GS registration does not populate PyHSS automatically. Missing IMS PCC rules make PCF return 403 even when SIP authentication works. A wrong MSISDN alias makes incoming calls/SMS fail despite an IMSI registration.

**Before you start.** Section 9.4 passes. Chapter 3 section 3.7 already created both session permissions and the 5QI 1/2 PCC rules. Do not blindly re-run its replacement provisioner: it resets the access SQN to zero and replaces documents. Reserve SIM1/SIM2 for simulation or their phones for conducted/OTA, never both. There is no FDD/TDD difference in subscriber credentials.

**Steps.**

1. Prepare an owner-only input from the public lab values without printing key material:

```bash
# on the core server
umask 077
python3 - <<'PY'
import json, os
from pathlib import Path
out = Path.home() / 'ch09-provision'
out.mkdir(mode=0o700)
docs = [{'imsi': os.environ[f'SIM{i}_IMSI'],
         'security': {'k': os.environ['SIM_K'], 'opc': os.environ['SIM_OPC'],
                      'amf': os.environ['SIM_AMF']}} for i in (1, 2, 3)]
with (out / 'subscribers.ejson').open('x') as f:
    json.dump(docs, f)
print('PASS: private PyHSS input created; keys not printed')
PY
python3 "$KIT/rendered/$SITE/ims/provision-pyhss.py" \
  "$HOME/ch09-provision/subscribers.ejson" \
  "$SIM1_IMSI=$SIM1_MSISDN" "$SIM2_IMSI=$SIM2_MSISDN" "$SIM3_IMSI=$SIM3_MSISDN"
```

You should see:

```text
PASS: private PyHSS input created; keys not printed
```

The provisioner then reports APN `internet` and `ims` as created/existing, and each requested AUC/SUBSCRIBER/IMS_SUBSCRIBER as created/existing. Database IDs are allocated, so do not copy a fabricated fixed ID. Inspect identities privately against `lab.env`. Its `api()` uses `kubectl exec -i ... curl ... --data-binary @-`, with JSON on standard input rather than command-line secrets. `ensure_apn()` creates missing APNs. AUC creation uses `sqn: 0`; existing records are left alone. IMS records point at `sip:scscf.$IMS_DOMAIN:6060` and `default_ifc.xml`. Existing-but-wrong records are not repaired by an “exists” result; reconcile them through the reviewed API/administration workflow instead of deleting authentication state casually.

2. Prove discovery using the DNS image's tools:

```bash
# on the core server
kubectl -n ims exec deploy/ims-dns -- dig +short "@$IMS_DNS_CLUSTER_IP" "$IMS_DOMAIN" NAPTR
kubectl -n ims exec deploy/ims-dns -- dig +short "@$IMS_DNS_CLUSTER_IP" "_sip._udp.$IMS_DOMAIN" SRV
kubectl -n ims exec deploy/ims-dns -- dig +short "@$IMS_DNS_CLUSTER_IP" "scscf.$IMS_DOMAIN" A
kubectl -n ims exec deploy/ims-dns -- dig +short "@$IMS_DNS_CLUSTER_IP" "hss.$IMS_DOMAIN" A
```

You should see the two SIP+D2T/SIP+D2U NAPTR entries, SRV port 4060 targeting the I-CSCF, and current S-CSCF/HSS pod addresses after CNAME resolution. TTLs, ordering and pod addresses vary.

> **Not verified in our lab:** Confirm that the deployed DNS image includes `dig`. If it is absent, use an available DNS query tool with the same names and record types.

3. Check each IMS record without exposing AUC keys. This local-in-pod lookup returns the IMS service profile, not the AUC record:

```bash
# on the core server
kubectl -n ims exec deploy/ims-pyhss -c pyhss -- \
  curl -fsS "http://127.0.0.1:8080/ims_subscriber/ims_subscriber_msisdn/$SIM1_MSISDN"
```

You should see the SIM1 IMSI/MSISDN, `default_ifc.xml` and the intended S-CSCF realm/URI. Repeat by substituting `$SIM2_MSISDN` then `$SIM3_MSISDN` in that exact command. Keep raw identity output private. PyHSS's lab API configuration permits sensitive AUC retrieval and SQL echo; do not expose port 8080 through a public Service or share broad PyHSS logs.

**Check.** All three identity/alias profiles exist and DNS resolves the intended current pods. The subscriber IMS default is 5QI 5 and its voice/video PCC templates exist from Chapter 3. Registration itself is still a later gate.

**If it goes wrong.** HTTP 404 → missing/incorrect identity; compare the requested variable to the provisioned record. NAPTR succeeds but A fails → check headless endpoints and the cluster DNS forwarder. PCF 403 during a call → inspect PCC rule presence before changing SIP passwords. Authentication resynchronisation is separate from missing aliases; do not repeatedly reset SQN.

> **With an AI agent.** Give only the provisioning script, field names and sanitised created/existing outcomes. The human runs credential-bearing provisioning privately.
>
> ```text
> Explain the PyHSS create-versus-existing behaviour and check my redacted
> aliases, S-CSCF realm, DNS chain and IMS PCC templates. Do not request K,
> OPc, AUC JSON or SQL logs. Report the exact first failing provisioning gate.
> ```
>
> The human verifies every intended identity against its own protected input.

## 9.6 Patch one: permit PDU Session Setup without NAS-PDU

**What we are doing.** Review `ran/oai/patches/gnb-pdusession-nas-pdu-optional.patch` against `openair3/NGAP/ngap_gNB_handlers.c`, `ngap_gNB_handle_pdusession_setup_request()`. A **NULL pointer** names no object; dereferencing it reads invalid memory. An **IE (Information Element)** is one protocol field.

**Why.** The real fault is recorded as `TASK_NGAP … segfault at 8`. The ellipsis is the fault register's abbreviation, not a complete kernel log. When IMS DL traffic reactivates a session's user plane, the AMF can send PDU Session Resource Setup without the per-session NAS-PDU. The transfer remains valid. Dereferencing `item_p->pDUSessionNAS_PDU->size` before testing the pointer crashed the gNB. This failure concerns Setup, not the distinct Modify decoder below.

**Before you start.** Chapter 4's reviewed snapshot usually already contains this change. Do not apply it twice. Source line numbers below refer to the patched tree; patch hunk coordinates describe its earlier base. Use function/anchor names as well as numbers. No simulated, conducted or OTA modem is rebuilt/replaced while running.

**Steps.**

1. Locate the S-NSSAI assignment followed by the NAS copy, around current lines 995–1006. **S-NSSAI (Single Network Slice Selection Assistance Information)** selects a network slice. Before:

```c
msg->pdusession[i].nssai = decode_ngap_nssai(&item_p->s_NSSAI);
msg->pdusession[i].nas_pdu = create_byte_array(item_p->pDUSessionNAS_PDU->size, item_p->pDUSessionNAS_PDU->buf);
bool ret = decodePDUSessionResourceSetup(&msg->pdusession[i].pdusessionTransfer, item_p->pDUSessionResourceSetupRequestTransfer);
```

After, retaining that surrounding transfer decode:

```c
msg->pdusession[i].nssai = decode_ngap_nssai(&item_p->s_NSSAI);
// PDU Session NAS-PDU is optional (TS 38.413 9.2.1.1), e.g. absent when the SMF re-activates the user plane
if (item_p->pDUSessionNAS_PDU) {
  msg->pdusession[i].nas_pdu = create_byte_array(item_p->pDUSessionNAS_PDU->size, item_p->pDUSessionNAS_PDU->buf);
}
bool ret = decodePDUSessionResourceSetup(&msg->pdusession[i].pdusessionTransfer, item_p->pDUSessionResourceSetupRequestTransfer);
```

The `if` checks presence before both dereferences. `create_byte_array()` still copies a present NAS PDU. Absence leaves the existing empty representation for RRC, which already skips empty NAS. The mandatory setup transfer is decoded in either case. Do not move that decode into the new conditional.

2. In the human-reviewed, idle OAI source/build checkout, classify applicability:

```bash
# on the RAN host; source checks only
cd "$OAI_DIR"
git apply --reverse --check "$KIT/ran/oai/patches/gnb-pdusession-nas-pdu-optional.patch"
```

You should see no output and exit status zero if the exact patch is already present. If that check fails, inspect the function and run `git apply --check` for the forward direction. Only if the forward check succeeds and the human has reviewed it, apply:

```bash
# on the RAN host; only for a missing, reviewed patch in an idle checkout
cd "$OAI_DIR"
git apply --check "$KIT/ran/oai/patches/gnb-pdusession-nas-pdu-optional.patch" && \
  git apply "$KIT/ran/oai/patches/gnb-pdusession-nas-pdu-optional.patch"
git diff --check
```

You should see no error. If neither direction passes, stop and reconcile the source; do not use a forced apply or treat all reverse failures as absence. No `git commit` is required by this chapter's local review.

3. Rebuild after reviewing all pending Chapter 9 source changes, using section 9.7's common build command. For simulated verification first, trigger the inactive-session reactivation case in section 9.9; conducted then OTA repeat with registered phones and a real downlink call/message. FDD and TDD carry the same NGAP case, though their access timing differs. The O-RU alternative changes no NULL guard.

**Check.** Source contains the guard, build succeeds, and an observed Setup request lacking NAS-PDU completes without the TASK_NGAP crash. An ordinary setup with NAS-PDU does not exercise this branch.

> **Not verified in our lab:** Confirm the phone-free reactivation with a decoded Setup request that has no NAS-PDU. Record the Setup outcome separately from QoS Modify.

**If it goes wrong.** Same crash after editing → verify the running binary/build path and source provenance. Forward/reverse mismatch → inspect the surrounding handler and Chapter 4 snapshot, not a repeated patch attempt. New session fails without a crash → inspect transfer/N3 configuration separately.

> **With an AI agent.** Give the RAN agent this single patch and handler context. Allow source diff/checks in its own worktree; human approves build/replacement and performs runtime tests.
>
> ```text
> Review the Setup NAS-PDU NULL guard line by line. Show patch status and
> explain why mandatory transfer decode remains outside the guard. Do not
> start a modem, touch hardware or call an ordinary Setup a no-NAS test.
> ```
>
> Require the decoded missing-NAS case and actual crash-free gate output.

## 9.7 Patch two: add, release and report media QoS flows correctly

**What we are doing.** Review `gnb-pdusession-modify-qos-flows.patch`, the complete D2–D8 series carried in one patch. **CU-CP (Central Unit Control Plane)** controls the split gNB; **CU-UP (Central Unit User Plane)** handles its user packets; **E1** connects those functions. The same functions execute in our combined deployment. **ASN.1 (Abstract Syntax Notation One)** defines message structures; **APER (Aligned Packed Encoding Rules)** is their binary encoding here. A **sequence** is an ordered list of encoded items, not the subscriber SQN.

**Why.** This was a chain of faults, not one assertion to disable. The pre-patch code updated only existing QFIs; asserted one QoS entry; failed to decode release requests; populated invalid/incorrect response lists; allocated the AMF identity IE twice; asserted one flow again on CU-UP reconnect; and chose SDAP header handling from a missing new-QFI entry. Fixing the first crash merely exposed the next boundary.

The fault register records `QoS flow not found`, `Unhandled optional IE`, and the response assertion `failed to encode NGAP msg`. The local captured gNB logs contain the literal `failed to encode NGAP msg` and `can only handle one QoS Flow per DRB`. Connected calls then failed with the phone's recorded `RTP/RTCP time-out` after 20 seconds, while the UPF reported `Invalid packet [IP version:8]`. Those last quoted symptoms come from the fault register/session notes; we do not invent a complete packet trace around them. A retained SDAP byte `0x82` through `0x89` before IPv4's `0x45` made the UPF read the high nibble 8 as an IP version.

**Before you start.** Section 9.6 source review passes. The Chapter 4 snapshot may already contain this whole patch. All file paths below are relative to `$OAI_DIR`. In the patched source, look for: `pdusession_transfer_t` at `openair2/COMMON/ngap_messages_types.h:200–210`; `rrc_pdu_session_param_t` at `openair2/RRC/NR/nr_rrc_defs.h:119–127`; `trigger_bearer_setup()` near 427; `nr_rrc_get_pdusession_drb()` and `nr_rrc_update_qos()` at `rrc_gNB_NGAP.c:938–1002`; `rrc_gNB_send_NGAP_PDUSESSION_MODIFY_RESP()` near 1113–1143; `add_qos()` at `rrc_gNB_radio_bearers.c:58–77`; `e1_bearer_context_setup()` at `cucp_cuup_handler.c:192–223`; Modify decode at `ngap_gNB_handlers.c:1163–1203` and `1280–1293`; response encoding at `ngap_gNB_pdu_session_management.c:210–258`; and SDAP role/uses at `nr_sdap_entity.c:81–94`, `120–125`, `232–247`. A line range is location context, not a promise that a different checkout has identical numbering.

**Steps.**

1. Read the complete unified diff below. A leading minus removes a line, plus adds it, and an unchanged line supplies context. Hunk coordinates refer to the patch's base/result, while the function anchors above locate the patched source. Do not copy only the assertion removals.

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

2. Follow each changed group to its consequence:

   - `nb_qos_release` counts requested releases and `qos_release[]` stores their identifiers. The added `NGAP_QosFlowWithCauseItem.h` include provides the decoder's item type. The count checks retain bounded storage; removing a one-flow restriction does not mean unlimited flows.
   - CU-UP keeps `numDRB2Setup == 1`. Only `numQosFlow2Setup == 1` changes to the inclusive 1..MAX_QOS_FLOWS range, with a diagnostic that prints count and DRB. `resp_drb->numQosFlowSetup` and its existing loop already describe multiple mapped flows. The existing `req_drb->qosFlows[0].qfi` still supplies the UL tunnel label: this is why D9 remains open.
   - `nb_qos_mod`/`qos_mod[]` remember this transaction's successful additions/updates, separately from the session's complete QoS list. They are reset before updating and after responding. Without this distinction a release-only request could accidentally report every old flow as modified.
   - `trigger_bearer_setup()` still requires a non-empty QoS list, then assigns every stored flow to the created session DRB. This is necessary after reconnect when the core sends signalling plus media together. `nr_rrc_get_pdusession_drb()` first searches existing flow mappings, then the UE DRB list for the matching session; zero means no bearer found. The normal runtime gate must show a non-zero mapped DRB. The helper does not manufacture a bearer if session state is already inconsistent.
   - `nr_rrc_update_qos()` changes from update-only to add/update/release. It finds each incoming QFI. Existing entries keep their mapping and receive new QoS parameters. Missing entries are appended with `add_qos()`, assigned the existing DRB and logged. Allocation/list exhaustion logs a failure and skips that QFI; only successful entries reach `qos_mod[]`. Release identifiers find/erase existing entries; missing ones warn rather than crashing. The list count and identifier have different purposes.
   - `nr_rrc_update_pdusession()` frees the old NAS byte array before taking the new one. It deliberately removes assignments to session type, N3 endpoint and S-NSSAI: a Modify transfer does not carry those Setup fields. Copying zero/default fields would destroy valid stored context. The caller now passes UE/session so the DRB lookup and per-transaction response set have their required context.
   - `rrc_gNB_send_NGAP_PDUSESSION_MODIFY_RESP()` fills response QFIs from `qos_mod[]` only. Its “PDU Session Modify successful” log precedes encoding/sending by NGAP; it is not proof that the SMF received a valid response. The encoder and captured successful outcome must pass too.
   - `add_qos()` keeps its MAX_QOS_FLOWS limit and append verification, removing only the assertion that the resulting list contains exactly one element. The comment describes the implemented shared-DRB mapping, not a new GBR scheduler.
   - `nr_sdap_get_role()` first uses a non-zero exact mapping for the same DRB. Otherwise it scans flows on that bearer for non-zero role bits; zero is its final fallback. Both TX and RX use this function. RX passes the actual received bearer, `pdcp_entity`; TX passes the resolved DRB. **TX/RX** mean transmit/receive. Header presence is a bearer property; a newly added media QFI must not cause a different header format on that bearer. The original one-octet SDAP parsing/offset code remains.
   - Modify decoding now bounds add/modify counts, recognises `QosFlowToReleaseList`, stores each release QFI, and warns/continues for other unsupported optional IEs. It does not implement those unsupported fields. The outer handler copies NAS only if present but always decodes the mandatory transfer. This is distinct from the Setup NULL guard.
   - `asn1cSequenceAdd()` already allocates and appends the AMF identity IE. Removing the following `calloc` and second `asn1cSeqAdd()` leaves exactly one populated IE. The prior empty allocation could never encode. Separately, the response's optional add/modify list is allocated only for a positive count because an included empty list violates its minimum size. Absence is the supported release-only response shape.

3. Classify and apply only a missing complete patch:

```bash
# on the RAN host; first try the already-applied check
cd "$OAI_DIR"
git apply --reverse --check "$KIT/ran/oai/patches/gnb-pdusession-modify-qos-flows.patch"
```

You should see no output and exit zero when the exact patch is present. Otherwise inspect the functions and run the forward check. After reviewing a missing patch:

```bash
# on the RAN host; idle source checkout, missing patch only
cd "$OAI_DIR"
git apply --check "$KIT/ran/oai/patches/gnb-pdusession-modify-qos-flows.patch" && \
  git apply "$KIT/ran/oai/patches/gnb-pdusession-modify-qos-flows.patch"
git diff --check
```

You should see no apply/whitespace errors. A partial implementation is a reconciliation task, not permission to ignore rejected hunks. Review the source diff line by line with the Chapter 4 inventory. No radio library switch is needed for these protocol fixes.

4. Rebuild the reviewed changes in the already configured Chapter 4 build directory. `ninja` is the build tool; `-j` bounds concurrent build jobs:

```bash
# on the RAN host; all affected modems stopped under human control
ninja -C "$OAI_BUILD" -j "$BUILD_JOBS" nr-softmodem nr-uesoftmodem
test -x "$OAI_BUILD/nr-softmodem" && test -x "$OAI_BUILD/nr-uesoftmodem"
```

You should see successful build completion and both executable checks exit zero. Build progress/job counts vary; do not require a fabricated fixed final count. An old build configured without either target must return to Chapter 4. Do not build over a running binary. Source D1/D2–D8 already present but a stale binary running is a different fault. Retain the reviewed source state and new binary checksum privately as Chapter 4 teaches.

5. Validate in mode order: simulated section 9.9, conducted shield-box calls, then OTA section 9.10. The same patch runs on n1 FDD or an adapted TDD cell. Require add, successful response, media in both directions, then release. A voice-plus-video start exercises several flows; reconnecting with existing media exercises the CU-UP list path. Obtain explicit human agreement for reconnect/disruption tests. The 7.2x radio path uses the same CU functions, plus its section 6.16 timing gate.

**Check.** These are real sanitised capture lines, not fixed values for every future allocation:

```text
[NR_RRC] Added QoS flow QFI=2 (5QI 1) to PDU session 1, mapped to DRB 1
[NR_RRC] Added QoS flow QFI=3 (5QI 2) to PDU session 1, mapped to DRB 1
[NR_RRC] Releasing QoS flow QFI=2 of PDU session 1
```

Also require `PDU Session Modify successful`, a captured successful NGAP response containing the new QFI for add/modify, absence of an empty add/modify list for pure release, and two-way media with no malformed inner packets. Section 9.11 supplies the capture commands. QFI/session/DRB numbers may differ. The original offline ASN.1 test recorded in the fault register changed encoded failure −1 to encodable/decodable add, add-two and release variants; that historical test is not a replacement for this binary's runtime gate.

**If it goes wrong.** “successful” then encoder assertion → check the duplicate-IE fix and actual binary. Reconnect assertion → check both RRC and CU-UP list restrictions. DL stays buffered → inspect response QFIs and policy/SMF state. Twenty-second media timeout and IP version 8 → inspect SDAP header removal/insertion, not internet NAT. UL still QFI 1 → known D9, not evidence the entire patch failed. No dedicated GBR DRB and ignored GFBR/MFBR in this mapping remain limitations.

![Figure 9-3: Several QoS flows share one IMS DRB and one header policy](images/diagrams/ch09-qfi-drb-sdap.svg)
*Figure 9-3: Header presence follows the DRB. The new media flow does not receive its own radio bearer; UL GTP-U's default-QFI limitation remains visible.*

> **With an AI agent.** Give the RAN agent the whole patch, inventory D2–D8 and sanitised failure/media counts. Permit isolated source review/build preparation; the human reviews before rebuilding and starts each authorised runtime test.
>
> ```text
> Trace every hunk of gnb-pdusession-modify-qos-flows.patch from decode to
> stored QFIs, response encoding, reconnect and SDAP. Show what remains
> one-DRB/default-QFI. Require decoded add/release responses and two-way
> uncorrupted media; do not treat a success log before encoding as the gate.
> ```
>
> Verify both packet directions yourself; do not accept assertion removal alone.

## 9.8 Normalise the video offer for the recorded phone pair

**What we are doing.** Check the P-CSCF's existing `route[SDP_NORMALIZE_VIDEO]`, at `cloud/ims/src/pcscf/kamailio_pcscf.cfg:1217–1235`, in the rendered copy. **Interoperation** means two implementations agree on usable behaviour. This route targets one recorded offer pattern, not every H.264 offer.

**Why.** The Samsung Galaxy Tab SM-X216B answered the Xiaomi offer with `m=video 0`. The offer included H.265, H.264 High, and Constrained Baseline level 3.1 at `b=AS:2158`, with embedded parameters declaring a larger picture. The phone then cancelled with “Media bearer loss”. All four changes below were needed: profile/level, codec pruning, bandwidth cap and parameter-set removal. The notes record two-way video after the final version. **b=AS** is SDP's application-specific bandwidth field, expressed here in kbit/s; it is not the RTP bitrate measured from a capture.

**Before you start.** Registration, N5 and source/binary gates pass. Simulated: a qualified client offers the same SDP pattern and logs its actual encoder behaviour; this test remains unproved. Conducted: both phones in calibrated closed boxes. OTA: the recorded phone-model path, with authorisation. The rewrite is independent of band/FDD/TDD; available radio capacity and timing are not.

**Steps.**

1. Compare the rendered source with this exact config text. It includes the real line break inside the final logging string:

```text
route[SDP_NORMALIZE_VIDEO] {
	if ((is_method("INVITE") || is_method("UPDATE")) && has_body("application/sdp") && search_body("profile-level-id=42[Cc]01[Ff]")) {
		# v1: H.264 Constrained Baseline level 3.1 -> Baseline level 2.2 (what the Samsung itself offers)
		subst_body("/profile-level-id=42C01F/profile-level-id=428016/gi");
		# v2: make the offer look like the Samsung's own: H.264 Baseline only, <= 384 kbit/s
		subst_body("/b=AS:2158/b=AS:384/g");
		# v3: drop the optional sprop-parameter-sets: the Xiaomi's embedded SPS says 720x1280 @ level 3.1 and the
		#     Samsung still declined v2 because of it; parameter sets are also sent in-band in the RTP stream
		subst_body("/;sprop-parameter-sets=[^;[:space:]]*//g");
		msg_apply_changes();
		sdp_remove_codecs_by_name("H265");
		if (search_body("a=fmtp:116 profile-level-id=640C1F") && search_body("a=fmtp:115 profile-level-id=640C1F")) {
			sdp_remove_codecs_by_id("116,115");
		}
		msg_apply_changes();
		xnotice("SDP_NORMALIZE_VIDEO v3: H.264 CB 3.1 -> B 2.2, sprop removed, H.265 + High removed, video b=AS 384 ($ci)
");
	}
}
```

The outer condition limits the route to INVITE/UPDATE carrying SDP and the specified profile signature. The first substitution ignores case and changes the entire three-octet profile-level value. The second changes only the literal 2158 bandwidth: it is not a general limiter of all possible `b=AS` values. The third removes a semicolon-prefixed parameter until the next semicolon/whitespace. `msg_apply_changes()` materialises body edits before codec processing. H265 removal operates by codec name. IDs 116/115 are removed only if both matching High-format lines are found; blindly deleting those IDs in another offer is wrong. The second materialisation makes subsequent N5/RTPEngine processing see the new body. The final notice records the route, with `$ci` the Call-ID; keep raw identifiers private.

2. Verify the route is called at the start of `route[MO]` and `route[MO_indialog]` in `src/pcscf/route/mo.cfg`. Editing a route with no call site changes nothing. Do not add this already-present route a second time. If correcting a missing/stale rendered file, show the exact before/after diff, regenerate and apply its maps:

```bash
# on the core server; after reviewing an actual source correction
cd "$KIT/rendered/$SITE/ims"
python3 gen-configmaps.py
kubectl apply -f 10-configmaps.yaml
```

You should see `wrote` followed by the rendered `10-configmaps.yaml` path, then ConfigMap created/configured/unchanged statuses. Applying maps does not reload a process that copied them on start-up.

3. Restart only P-CSCF during a call-free window. The recorded image ignores SIGTERM. The source workaround `kill -INT 8` assumes a particular process ID; verify it rather than sending a signal to an unchecked PID:

```bash
# on the core server; read-only process check first
kubectl -n ims exec deploy/ims-core -c pcscf -- ps -eo pid,comm,args
```

You should see the actual Kamailio master and invocation. Only when the inspected image really has the expected master at PID 8, the documented restart is:

```bash
# on the core server; human-approved P-CSCF restart, checked PID only
kubectl -n ims exec deploy/ims-core -c pcscf -- kill -INT 8
kubectl -n ims get pods
```

You should see container restart/recovery in the same pod, not a new `ims-core` endpoint. A full `rollout restart deploy/ims-core` is different: it recreates UPF and requires section 9.4's SMF → AMF → gNB recovery. After either P-CSCF restart, refresh both IMS registrations before calls.

**Check.** In each mode obtain a fresh initial video call in each direction. Inspect offers after the P-CSCF: 428016, no targeted H265/High formats, `b=AS:384`, no stale `sprop-parameter-sets`. Require accepted non-zero video ports, two-way pictures/audio and section 9.11's media gate. The logged route notice alone proves neither decoding nor the actual stream profile. The recorded pair worked after all four edits; do not turn that observation into a decoder specification for every Samsung device.

**If it goes wrong.** Still `m=video 0` → inspect the complete resulting offer and parameter sets, not just one profile string. Wrong payload removed → the offer differs; review a new conditional workaround. Registration lost after restart → refresh it before interpreting call failure. Adding/removing video mid-call remains rejected by both tested phones with recorded 5GSM causes #84/#44; **5GSM (5G Session Management)** is the UE/core session signalling. Start the call as video for this chapter's accepted path.

> **With an AI agent.** Supply sanitised before/after SDP, the route and call sites. Allow a draft config diff only; the human decides the restart and repeats both-direction video tests.
>
> ```text
> Audit all four SDP edits and their ordering before N5/RTPEngine. Explain
> literal bitrate/payload assumptions. Do not promise transcoding, broaden
> the rule to every codec, restart a pod or publish Call-IDs/authentication.
> Show the actual changed offer and the registration/media gate outputs.
> ```

## 9.9 First mode: investigate IMS over two simulated UEs

**What we are doing.** Prepare two OAI nrUE instances requesting `ims`, then qualify a SIP application bound to each UE tunnel. **rfsim** is OAI's TCP sample simulator; it runs the radio protocol stack without RF. **UERANSIM** is a separate core-testing simulator without a physical layer and cannot exercise OAI's gNB patches. Chapter 3's UERANSIM throughput result is not an IMS-AKA or OAI SDAP result.

**Why.** The source proves simulator access and packet-session machinery. It does not provide a tested end-to-end IMS-AKA client, two-rfsim-UE call or IMS SMS scenario. **pjsua** is a PJSIP-based SIP user agent, **baresip** another SIP client and **SIPp** a programmable SIP scenario tool. Their names alone establish neither the compiled authentication features nor the IMS behaviour required here.

**Before you start.** Reserve SIM1 and SIM2 and disconnect their phones. Use two separate Linux UE hosts, `$UE_HOST_IP` and `$WORKSTATION_IP`, with OAI binaries and identical `lab.env` settings; they must be distinct hosts for this procedure. Multiple nrUEs otherwise both create `oaitun_ue1`, the tunnel interface. A **network namespace** can isolate interfaces on one host, but Chapter 7 explains why the upstream multi-UE helper's private addressing/firewall edits must not be run unchanged. Check simulator/core coexistence with the human even though no transmitter runs. `--rfsim` exchanges samples on TCP 4043; firewall/route reachability between these hosts is still required.

**Steps.**

1. Prepare your selected-band twin first, then IMS UE files:

```bash
# on the RAN host; creates new files only
python3 "$KIT/book/tools/ch06-adapt-reference.py" --mode rfsim \
  "$GNB_CONF" "$HOME/ch09-twin.conf"
python3 "$KIT/book/tools/ch09-prepare-ues.py" prepare "$HOME/ch09-sim" \
  --gnb-source "$HOME/ch09-twin.conf"
stat -c '%a %n' "$HOME/ch09-sim" "$HOME/ch09-sim/ue-sim1.conf"
```

You should see Chapter 6's grid check, Chapter 7's prepared-files messages, then:

```text
PASS: three private UE configurations request ims; no SIP client or modem started
```

Modes must be 700 for the directory and 600 for the file. The helper imports Chapter 7's validated preparation, including distinct test IDs, core binds, grid checks, private directories and noise models. It replaces exactly one `dnn = "internet";` with `dnn = "ims";` in each prepared UE. It leaves the session identifier 1, IPv4 type and `$SST/$SD` unchanged. **SST (Slice/Service Type)** and **SD (Slice Differentiator)** identify this lab's slice. SIM3's file is available for a single-UE diagnosis but is not started in the two-phone-identity experiment. **AWGN (Additive White Gaussian Noise)** is the selected simple noise model; its −50 model setting is not measured received power.

For another band, repeat this preparation from that band's complete adapted reference, as sections 6.14–6.15 teach. n78 and n257 examples keep their TDD grids; do not replace them with the n1 grid. In particular FR2 simulation needs no mmWave SDR. The recorded n78/n257/n77-twin results stop at RRCSetup; their extension to IMS requires a separate IMS test.

2. Start only the reviewed simulator gNB, in its own foreground terminal:

```bash
# on the RAN host, after the agreed live-core check
bash "$HOME/ch09-sim/gnb-command.sh"
```

The wrapper uses `--rfsim`, the indexed server address `server`, `min_rxtxtime 6`, the checked test identities and a private `gnb.log`. No normal terminal output is expected while it runs. Wait for its actual printed UE tuple, then extract checked commands in a second terminal:

```bash
# on the RAN host, observer terminal
python3 "$KIT/book/tools/ch09-prepare-ues.py" flags "$HOME/ch09-sim" \
  --gnb-log "$HOME/ch09-sim/gnb.log"
```

You should see `PASS: UE flags agree with gNB log and prepared cell:` followed by numeric waveform flags, then three UE command files written. This does not evaluate the log as shell code. For the compliant n1 grid the SSB start is 202; for n78 it is 516; for the n257 reference it is 48. Use the checked output, not these numbers on a different grid.

3. Copy SIM1's private config/wrapper to the UE host and SIM2's to the Linux workstation. The wrappers find their own parent directory and use writable working directories for `nrL1_UE_stats-0.log`:

```bash
# on the RAN host
ssh "$LAB_USER@$UE_HOST_IP" 'umask 077; mkdir "$HOME/ch09-sim" && mkdir "$HOME/ch09-sim/ue-sim1-work"'
scp "$HOME/ch09-sim/ue-sim1.conf" "$HOME/ch09-sim/ue-sim1-command.sh" \
  "$LAB_USER@$UE_HOST_IP:ch09-sim/"
ssh "$LAB_USER@$WORKSTATION_IP" 'umask 077; mkdir "$HOME/ch09-sim" && mkdir "$HOME/ch09-sim/ue-sim2-work"'
scp "$HOME/ch09-sim/ue-sim2.conf" "$HOME/ch09-sim/ue-sim2-command.sh" \
  "$LAB_USER@$WORKSTATION_IP:ch09-sim/"
```

You should see successful new directory creation/transfers; stop on an existing destination rather than overwriting a run. Start SIM1 and wait for its session/address gate before SIM2, avoiding simultaneous ideal-channel random-access collisions:

```bash
# on the UE host
source ~/lab.env
bash "$HOME/ch09-sim/ue-sim1-command.sh"
```

```bash
# on the Linux workstation
source ~/lab.env
bash "$HOME/ch09-sim/ue-sim2-command.sh"
```

You should see each foreground wrapper remain running with a private log. In each host's observer terminal:

```bash
# on each software UE host
source ~/lab.env
ip -4 -o addr show dev oaitun_ue1
ip route get "$PCSCF_IP"
ping -I oaitun_ue1 -c 4 "$PCSCF_IP"
```

Require two distinct IMS-pool addresses, the P-CSCF route through each tunnel, successful bound replies and separate gNB/core contexts. ICMP is the protocol used by ping. An unreachable ping can be filtering; a successful tunnel-bound SIP challenge below is a more application-specific reachability check. An internet-pool address means the wrong DNN. Do not add a host-LAN route around the tunnel to make this pass.

4. Probe the AKA challenge from each IMS tunnel. This helper reads no keys and does not complete registration:

```bash
# on the UE host, SIM1 observer terminal
python3 "$KIT/book/tools/ch09-sip-probe.py" --sim 1
```

```bash
# on the Linux workstation, SIM2 observer terminal
python3 "$KIT/book/tools/ch09-sip-probe.py" --sim 2
```

The expected protocol criteria, not a recorded result, are a SIP 401 with an AKA algorithm and:

```text
PASS: AKA challenge reached the IMS tunnel; registration remains UNPROVED
```

The helper discovers the sole `$IMS_POOL` address on `oaitun_ue1`, checks `ip route get ... from ...` uses that tunnel, binds a UDP socket to that IP:5062, and sends one initial REGISTER to `$PCSCF_IP:5060`. Its empty Digest header explicitly requests `AKAv1-MD5`, preventing the S-CSCF's missing-algorithm MD5 fallback. The contact includes `+g.3gpp.smsip`, the IMS SMS capability tag. It prints only reply status and algorithm; the challenge's nonce/vector stays out of the console. It neither answers RAND/AUTN nor installs IPsec, places a call or sends a message. A timeout/403/MD5 challenge fails this narrow probe and requires private SIP/CSCF inspection.

> **Not verified in our lab:** Confirm that the deployed IMS images accept the one-shot challenge probe. Use a qualified IMS client if the security negotiation or headers require it.

5. Qualify the full application before calling it an IMS test. Inspect installed client identity/help without assuming a feature:

```bash
# on each software UE host; discovery only
command -v pjsua || true
command -v baresip || true
command -v sipp || true
```

No output means no candidate installed. These commands neither install nor run a client. Obtain/build a reviewed offline client bundle separately. Do not invent an installation package/flag unsupported by this source set. For pjsua/baresip require an actual IMS-AKA implementation or SIM/Milenage integration, IMS route/contact support and the negotiated security mode. **Milenage** is the SIM authentication algorithm family used with K/OPc. For SIPp require a build with AKA support and a scenario capable of the real challenge plus IMS dialog/precondition flow. Verify whether its authentication input accepts OPc or only **OP**, the operator constant before derivation; never put OPc into an OP field. A “SIPp supports AKA” claim without that check is inadequate.

The accepted client must read protected credentials from a file, bind SIP and media to the tunnel address supplied by nrUE's `$DNN_IMS` session, use `$IMS_DOMAIN` as realm, register both IMSI and provisioned public identity aliases correctly, retain `Service-Route`/Path, and negotiate the security association the P-CSCF requires. Binding only SIP while RTP uses the host LAN invalidates the experiment. Record the exact executable checksum, build options, configuration, flags and scenario with the new evidence.

6. With that qualified client, complete these three transactions in order. They are acceptance requirements, not commands claimed to have run:

   - **Register:** respond correctly to the AKA challenge on both tunnel addresses; complete any required IPsec security agreement; obtain SIP 200 and `state: registered` for both IMPUs using section 9.10's exact S-CSCF command. An OPTIONS 200 or one 401 is not registration.
   - **Call:** on SIM1 invite `$SIM2_MSISDN` through the P-CSCF, offering a supported codec and real tunnel media ports; answer on SIM2; keep two-way RTP/RTCP running for longer than the recorded twenty-second fault boundary; end the dialog; reverse caller/callee. Require P-CSCF `N5 QoS Session successfully created`, SMF policy/NGAP Modify evidence, the gNB's flow-add and successful response, then release. Sending packets directly to an unregistered S-CSCF bypasses the required application path. N5 normally derives media from replies/SDP in `route/mo.cfg`; a synthetic INVITE never answered is insufficient to exercise it.
   - **SMS:** send SIP MESSAGE with `Content-Type: application/vnd.3gpp.sms` and binary RP-DATA containing SMS-SUBMIT to the other public number; receive RP-ACK and the recipient's MT delivery/RP-ACK. **RP (Relay Protocol)** supplies SMS relay acknowledgements, and **TPDU (Transfer Protocol Data Unit)** is the embedded SMS payload. Ordinary `text/plain` MESSAGE is rejected with 415 by `smsc.py`; a generic instant-message command is not an IMS SMS test. Section 9.12 describes the full delivery gate. Reverse direction too.

7. Exercise D1 separately: keep IMS registration, allow the UE/core access context to enter a genuinely inactive user-plane state, then originate a downlink call/message. Retain decoded Setup showing NAS-PDU absent and continuing service. Record how inactivity was established; do not invent an inactivity timer or forcibly tear down a live phone. N5 Modify itself is a different NGAP procedure and cannot prove D1 merely because the same call caused it. Simulator timeouts and CPU load can affect the experiment; preserve first-failure logs rather than repeatedly restarting the live core.

**Check.** Radio-only preparation/challenge can pass independently. Full simulated acceptance requires both registrations, two-direction calls, decoded N5/NGAP add/release, no-NAS reactivation and two-way SMS including RP acknowledgements, all through two distinct `ims` tunnels. Until those observations exist mark the simulated application gate **not yet passed**. The qualification gap is deliberately visible instead of a fake password-client success.

**If it goes wrong.** No tunnel → return to Chapter 7 session/access. Correct tunnel but no AKA → inspect algorithm/security/discovery. Register succeeds but no N5 → inspect SDP reply handling and PCC rules. N5 succeeds but DL absent → response QFI/FAR gate. Broken media → SDAP and section 9.11, not a client password change. Restore physical SIM ownership only after both software UEs have stopped. Conducted and OTA are the next modes, not implicit results of this section. SIB8 reception needs no IMS-AKA client: sections 9.14–9.15 test it directly with nrUE.

> **With an AI agent.** Give separate core/RAN-role agents source plus redacted protocol fields; one agent per role, no shared-file editing. Only the human allocates SIM identities and starts approved core-connected processes.
>
> ```text
> Qualify a phone-free IMS client against our exact P-CSCF/PyHSS source.
> Keep IMS-AKA, security agreement, Service-Route, tunnel-bound media and
> binary RP-DATA distinct. Show missing capabilities and exact reviewed
> commands before a supervised run. Do not weaken authentication or claim
> REGISTER/call/SMS from an OPTIONS or challenge. Require all section 9.9 gates.
> ```
>
> Keep key files out of prompts. A sandboxed author can prepare/review, while the human executes network/runtime steps and returns only sanitised evidence.

## 9.10 Second and third modes: register phones, then call

**What we are doing.** Enable the handset IMS controls, confirm registration and make initial voice/video calls. **VoLTE (Voice over Long-Term Evolution)** is packet voice on the earlier LTE system; many phone menus retain that name even for related IMS provisioning on 5G.

**Why.** Our Xiaomi initially refused an MO call before sending anything to the network. The repair was handset selection/provisioning, not a gNB source change. P-CSCF location/security state is in memory: a restarted proxy invalidates assumptions about phone reachability even if an old S-CSCF record still says registered.

**Before you start.** Simulated: use the qualified application gates of section 9.9; no phone-menu equivalent is asserted. Conducted: phones in closed shield boxes, power budget/calibration passed, `$CABLED_*` set by measurement. OTA: Chapter 5 authorisation/survey and Chapter 8 handset data gates passed. n1 FDD is our recorded example; for TDD retain Chapter 6's full pattern/PRACH/access validation and record SR/slot timing. For any other band use its supported phone variant, not a forced n1 setting. A 7.2x O-RU also needs its PTP/C/U-plane gate; it changes no handset IMS identity.

**Steps.**

1. Use section 8.9 steps 2 and 3 to open the handset's SIM settings. Check that the test SIM is selected for both calls and mobile data. In that subscription's settings, enable the available **VoLTE**, **VoNR** and **video calling** controls. The exact wording varies by Android version. On the Xiaomi, open the dialler and enter `*#*#4636#*#*`. In **Phone information** for the test SIM, verify **VoLTE provisioned** is enabled where available and the preferred network type shows **NR only**. Recheck after reboot. The recorded `*#*#86583#*#*` carrier-check toggle was part of the MO-call repair on that firmware. Record the exact model and firmware, which controls were available, and their final state. Keep the `internet` APN from Chapter 8. The carrier or modem configuration usually requests the separate `ims` service.

On the Samsung Galaxy Tab enable its supported voice/video features for the test SIM, keeping the tested standalone network selection. Menu names depend on firmware. Check Chapter 8's model/region gates if a control is absent; do not claim every tablet variant can make cellular calls. With Wi-Fi disabled, repeat the internet-data gate separately; successful voice does not prove it.

2. After a P-CSCF restart refresh each phone's IMS registration. The Samsung in our notes re-registered after about two minutes; the Xiaomi required an airplane-mode toggle. Prefer one deliberate human toggle after the cell is stable, since repeated RAN restarts triggered scanning backoff. **Airplane mode** disables the phone's radios until re-enabled. In conducted mode perform the toggle while preserving the shield-box setup; OTA toggling is part of the authorised physical test.

3. Check both identities from the core:

```bash
# on the core server
kubectl -n ims exec deploy/ims-scscf -- \
  kamcmd ulscscf.showimpu "sip:$SIM1_IMSI@$IMS_DOMAIN"
kubectl -n ims exec deploy/ims-scscf -- \
  kamcmd ulscscf.showimpu "sip:$SIM2_IMSI@$IMS_DOMAIN"
kubectl -n ims exec deploy/ims-core -c pcscf -- kamcmd ulpcscf.status
```

**kamcmd** sends management requests to Kamailio. You should see this state in each identity result:

```text
state: registered
```

Inspect actual contacts privately and require current P-CSCF contacts too. `ulpcscf.status` is a count/status check, not proof which two phones are present; correlate fresh REGISTER traffic and S-CSCF identity results. Do not publish the complete location database. The **IMS-VoPS (IMS Voice over Packet-Switched access)** indication tells the UE the network supports IMS voice. Our Open5GS 2.7.5 AMF already advertised IMS-VoPS-3GPP=1 in Registration Accept; no speculative `amf.yaml` switch is required. The notes record the feature IE as `0x21` with bytes `01 00`. Confirm in an actual decoded NAS Registration Accept if the handset does not attempt IMS; searching arbitrary packet hex for those bytes is not a decoder.

4. Start the fresh section 9.11 capture. On phone 1 dial the plain digits displayed by:

```bash
# on your workstation; display test dialling numbers only
printf 'Phone 1: %s\nPhone 2: %s\n' "$SIM1_MSISDN" "$SIM2_MSISDN"
```

You should see:

```text
Phone 1: 100101
Phone 2: 100102
```

Use the other phone's number without `+` or a country prefix. Answer, speak and listen in both directions, keep the call beyond the historical twenty-second failure boundary and hang up. Repeat in the other direction. Start a separate call from the dialler's **Video call** control and answer it on the other handset. The exact wording varies by Android version. Both screens should show the same active call with advancing timers. Move a neutral object in view of each camera in turn and check that the other phone displays that motion. Confirm two-way audio, retain the section 9.11 media evidence with the run's test mode, then repeat with the other phone as caller.

**Check.** Both fresh registrations, call answer/audio/video in both directions, gNB flow add/Modify/release, and section 9.11's uncorrupted two-way media. Conducted and OTA keep separate evidence. “5G” in the status bar or a running call timer is not this gate. We have recorded OTA handset calls; no cabled call is claimed.

**If it goes wrong.** No INVITE reaches P-CSCF → call SIM/VoLTE provisioning/carrier check first. INVITE arrives but called identity 404 → aliases/registration. PCF 403 → IMS PCC rules. Voice works, initial video rejected → compare normalised SDP and phone capability. Drop at twenty seconds → media/SDAP, not just ringing. Proxy restart → refresh both contacts; full pod replacement → section 9.4 restart chain.

> **With an AI agent.** Give the agent sanitised REGISTER/INVITE status, QFI events and phone model/settings. It may correlate logs read-only; the human owns phone toggles, calls and radio state.
>
> ```text
> Locate the first failed handset gate: no MO signalling, registration,
> called alias, N5, NGAP response or two-way media. Keep conducted and OTA
> evidence separate. Do not change gains, reset SIM counters or restart
> core/radio services. Show the supporting lines and next discriminating check.
> ```

## 9.11 Capture the call and use the media tools honestly

**What we are doing.** Capture N2/N3 packets and inspect flow modification plus media. A **pcap (packet capture)** is a file of timestamped packet observations. **RTT (Round-Trip Time)** measures a request/response interval; **jitter** measures variation in media arrival timing. A capture is evidence at its observation point, not a universal measurement of handset playout quality.

**Why.** `tools/n3rtp.py` and `tools/volte_metrics.py` were written for a raw-IP tunnel capture with one hard-coded RAN address and IMS prefix. Ethernet/“any”-interface captures have link-layer headers first. A LAN capture analysed unchanged can silently mislabel both directions. The metrics tool also originally selects today's date. Nanosecond timestamps were once read as microseconds, producing implausible timings. Read both tools before accepting a number.

**Before you start.** Simulated: both actual IMS applications/tunnels, or label this as radio-only evidence. Conducted: the calibrated call pair. OTA: the authorised call pair. Keep each mode in a new directory; the example below is one experiment only. Label band, FDD/TDD, TDD pattern/SR, radio backend and versions in the private run note. A 7.2x run also retains PTP/fronthaul evidence. **TCP/IP fragmentation** splits a packet across network packets; these small Python analysers do not reassemble everything.

**Steps.**

1. On the RAN host observe the actual core-facing interface, then capture. These are human-run commands; they start packet observation, not a radio:

```bash
# on the RAN host
umask 077
mkdir "$HOME/ch09-call"
ip route get "$AMF_N2_IP"
ip route get "$IMS_UPF_N3_IP"
sudo tcpdump -i "$RAN_CAPTURE_IF" -s 0 -U -w "$HOME/ch09-call/n2n3.pcap" \
  'sctp port 38412 or udp port 2152'
```

You should see tcpdump's listener/interface information. Make the agreed call(s), including hang-up, then Ctrl-C this capture only. Its summary must show captured packets; retain any reported drops as a measurement limitation. `-s 0` requests complete packets and `-U` writes packet-buffered output. Do not use a wide capture of management credentials or overwrite an earlier run. In simulation N3 still crosses the RAN/core interface; a capture of rfsim TCP alone cannot show N5-created QFIs on N3.

2. Convert link headers into a **new** raw-IP pcap using Chapter 7’s converter:

```bash
# on the RAN host
python3 "$KIT/book/tools/ch07-pcap-raw.py" \
  "$HOME/ch09-call/n2n3.pcap" "$HOME/ch09-call/n2n3-raw.pcap"
```

You should see `PASS: RAW IPv4 output header ready; input unchanged` and a positive converted IPv4 count. The converter accepts little-endian classic pcap with Ethernet, Linux cooked v1/v2 or RAW link type, strips link headers and preserves timestamps. It refuses an existing target. **pcapng** is a different container format; do not rename it `.pcap` and expect these parsers to understand it.

3. Understand `n3rtp.py`: it skips the global header, reads packet records, selects recent packets using current epoch seconds minus its second argument, checks outer IPv4/UDP port 2152, walks GTP extension headers and classifies direction by the original tunnel address. It counts high-port UDP inner packets within the IMS prefix. Its output label “RTP (well-formed)” is broader than a complete RTP validation: it does not check all RTP fields and can include RTCP/high-port media-like packets. The malformed counter checks a non-IPv4 first nibble, catching the historical stray SDAP octet; it is not a universal packet validator.

The original usage is `python3 tools/n3rtp.py` followed by a raw pcap path and seconds back, often 15. For this book's direct LAN use the adapter, whose replay window ends at the final capture packet instead of the current wall clock:

```bash
# on the RAN host
python3 "$KIT/book/tools/ch09-media.py" n3rtp \
  "$HOME/ch09-call/n2n3-raw.pcap" --seconds-back 15 --replay
```

You should see two output labels:

```text
RTP (well-formed):
malformed (non-IPv4 payload): none
```

The first line continues with actual non-zero per-UE/direction/QFI counts; it must not say `none` during an active-media interval. If the final 15 seconds contain only hang-up silence, extend `--seconds-back` to 120 and record the changed window. For live recent-packet behaviour omit `--replay`; an old capture then correctly produces no recent media. Do not call that absence a lost historical call.

4. Understand `volte_metrics.py`: it recognises microsecond/nanosecond pcap magic, reads SCTP DATA chunks, looks for NGAP procedure 26 and pairs a DL initiating message with the nearest eligible successful UL response within three seconds. It does not match every transaction by fully decoded UE/session identifiers. Concurrent procedures can be mispaired; validate significant Modify timings with a full decoded trace. Its SIP extraction searches readable inner traffic for request/status lines and Call-ID/CSeq/Reason; it does not fully reassemble every TCP/ESP message. Its RTP classifier checks version bits and excludes usual RTCP packet types, then keeps flows of at least 50 packets.

For each retained flow it extends 16-bit sequence wrap, estimates lost sequence numbers, and calculates RFC 3550-style interarrival jitter with `J += (abs(D) - J) / 16`. The script chooses 90 kHz versus 16 kHz by packet-size heuristic, not negotiated payload mapping. Its `kbps` includes inner IP packet lengths, so it is not pure codec payload rate. Out-of-order packets, duplicates, timestamp wrap, fragmentation, capture drops and changed codecs require a more complete decoder before publication. Never copy the historic metric as the expected output of a new call.

The original invocation accepts raw pcap, start `HH:MM:SS` and end `HH:MM:SS`, selecting today's local date. The adapter instead chooses the capture's own single date and the full day, keeping the original algorithm:

```bash
# on the RAN host
set -o noclobber
python3 "$KIT/book/tools/ch09-media.py" volte_metrics \
  "$HOME/ch09-call/n2n3-raw.pcap" > "$HOME/ch09-call/metrics.json"
python3 -m json.tool "$HOME/ch09-call/metrics.json"
```

You should see valid JSON with keys `window`, `sip`, `modify`, `rtp`, `malformed` and `ngap_counts`. Require actual two-direction media records, voice/video QFIs on DL, completed Modify observations and an empty `malformed` object. Raw JSON contains endpoint/Call-ID information; redact before sharing. A valid JSON object with empty media arrays is not a passing call.

`ch09-media.py` uses `$RAN_HOST_IP` and `$IMS_POOL` for the original hard-coded classifiers. It validates classic RAW IPv4 and the expected GTP extension shape, rejects fragments and cross-midnight metric windows, and refuses non-/16 IMS pools because the original prefix algorithm is not general. It executes the original source with those narrow adaptations in memory; it changes neither the analyser files nor capture bytes. It does not fix the metrics heuristics. A changed original source anchor requires review. For WireGuard or another observation point, the outer source may differ from `$RAN_HOST_IP`; do not use the LAN adapter until the direction identity is reviewed for that path.

5. Correlate logs while the call is actually active:

```bash
# on the core server
kubectl -n ims logs deploy/ims-core -c pcscf --since=5m | \
  rg 'N5 QoS Session|SDP_NORMALIZE_VIDEO'
kubectl -n open5gs logs deploy/open5gs-smf --since=5m | \
  rg -i 'qos|qfi|modify|policy'
```

```bash
# on the RAN host, simulator example; use the selected run's actual log for hardware
rg 'Added QoS flow QFI=|PDU Session Modify successful|Releasing QoS flow|Assertion' \
  "$HOME/ch09-sim/gnb.log"
```

You should see current call-related policy/QoS events and gNB add/success/release in order. SMF log phrasing depends on its build/log level; the pattern is a search, not a fabricated expected SMF sentence. The source-backed P-CSCF success stem is `N5 QoS Session successfully created`. Inspect actual decoded NGAP/FAR outcomes where a heuristic/log leaves uncertainty. Missing readable SIP under encrypted ESP is a parser limitation, not proof no SIP occurred.

**Check.** Non-zero two-way media, no historical SDAP-prefix corruption, decoded successful Modify for the added QFI, release after hang-up and human two-way audio/video. The lab report records 394 ms median post-dial delay and 42 ms median Modify time over 47 procedures; those are historical observations on the recorded path, not a threshold or a prediction for another band/TDD pattern. The source report also records RTP loss no greater than 0.22% across its 22 streams. Recompute a new run with correct capture format/date and state all heuristic limits.

**If it goes wrong.** Empty recent counts → time window first. All packets labelled DL → wrong outer-source classifier. Non-IP payload with leading 8 → SDAP patch/binary. Excessive jitter → timestamp precision, capture drops and heuristic clock before radio tuning. A short flow omitted from metrics → its 50-packet filter, not necessarily absent media. Capture fragments/unsupported shape → use a reviewed full decoder; do not suppress the adapter refusal.

> **With an AI agent.** Give only redacted derived counts/metrics, source algorithms and accepted decoded fields. Allow offline analysis in its own worktree; raw captures stay protected.
>
> ```text
> Audit capture link type, timestamp precision, date/window, outer-source
> direction and media-clock heuristic before interpreting these metrics.
> Separate a classifier count from full RTP validation. Show two-way media,
> malformed count and decoded Modify/release evidence; preserve original files.
> ```

## 9.12 Deploy the SMSC and follow an SMS from sender to receiver

**What we are doing.** Run our **SMSC (Short Message Service Centre)** as an IMS application server: it accepts, queues and delivers SMS, including retry when a recipient is unavailable. **Store-and-forward** means retaining accepted content until delivery is possible. The data lives in MongoDB database `netlabs_messaging`, alongside but separate from database `open5gs`.

**Why.** A SIP MESSAGE response acknowledges the SIP transaction, not necessarily the SMS's complete end-to-end delivery. Our service sends RP acknowledgements and tracks MT acknowledgement separately. It does not implement SMS over NAS: the recorded Open5GS 2.7.5 deployment has no **SMSF (SMS Function)** for that path. Both recorded phones advertised `+g.3gpp.smsip` in IMS REGISTER.

**Before you start.** IMS namespace, DNS, PyHSS iFC and registered identities pass. Simulated mode requires section 9.9's binary SMS-capable client, not a plain SIP text client. Conducted then OTA use the same phone messaging app with their respective radio prerequisites. Duplex changes delivery timing through access, not SMS encoding or HSS identity. Images and the cached `pymongo==4.10.1` dependency must already be available offline; **pymongo** is the Python MongoDB driver. Its first-install init container otherwise runs pip, Python's package installer, which cannot succeed without a supplied package source/cache.

**Steps.**

1. Read `cloud/sms/deploy.sh`. It runs offline SMSC and optional-assistant tests before packaging code into ConfigMap `netlabs-smsc-app`. It includes `smsc.py`, `netlabs_ai.py`, `emergency_broadcast.py`, the policy dependency and `netprobe.py`. These imports do not enable an assistant without its configured endpoint. It applies `manifests.yaml`, restarts `netlabs-smsc`, waits up to 300 seconds and tails its log. Its fallback SSH host is a historical default; run on the core where kubectl works. Bind its profile explicitly using the script's existing input interface:

```bash
# on the core server, during the agreed service installation window
cd "$KIT"
env NETLABS5G_SITE="$KIT/rendered/$SITE" "$KIT/cloud/sms/deploy.sh"
```

`NETLABS5G_SITE` is the deploy wrapper's compatibility bridge to the existing `$KIT/$SITE` profile, not an additional lab value to maintain. You should see the `[sms]` stage labels `offline tests`, `ConfigMap netlabs-smsc-app`, `manifests` and a successful Deployment rollout. The script's final printed web address is historical; reach this book's app at `$OPS_IP`, not that literal banner. `--ims` additionally regenerates/applies the DNS/PyHSS maps and restarts those two deployments. We already deployed the correct rendered maps in section 9.4, so it is unnecessary here; its ordinary cloud branch uses the unrendered IMS source and is unsuitable for a customised identity. This is why passing the rendered profile matters, but does not magically render every script's optional branch.

2. Understand `manifests.yaml`. The single SMSC replica uses a **ServiceAccount**, its API identity, with **RBAC (Role-Based Access Control)** permissions only to get/list AMF pods/read logs and read the named site-registry ConfigMap. The `netlabs-smsc-deps` PVC caches Python dependencies. Non-root user 10001 runs the service. Its headless `ims-smsc` Service exposes UDP/TCP 5060 for SMS, UDP/TCP 7090 for third-party REGISTER, and HTTP 9200 for health/metrics. Readiness calls `/healthz`; readiness does not prove delivery. The manifest's `$IMS_DOMAIN` default matches the book defaults; a non-default domain needs an explicit reviewed manifest change because this source is not a universal domain renderer.

3. Check the service without exporting it publicly:

```bash
# on the core server
kubectl -n ims get pods -l app.kubernetes.io/name=netlabs-smsc
kubectl -n ims get endpoints ims-smsc
kubectl -n ims exec deploy/netlabs-smsc -- python3 -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:9200/healthz").read().decode(), end="")'
```

You should see a ready SMSC pod, its endpoint ports and:

```text
ok
```

4. Refresh IMS registrations so S-CSCF obtains the new iFC. Simulated: re-register the qualified client. Conducted: one human phone registration refresh in each closed box. OTA: one deliberate airplane toggle after a stable cell. iFC priority 11 copies REGISTER to SMSC:7090 so it knows when to retry waiting messages; priority 20 routes originating MESSAGE without a `Server` header to SMSC:5060. Outgoing SMSC MESSAGE includes `Server: netlabs-smsc`, preventing routing back into the same originating service.

5. Send a short benign text from SIM1 to `$SIM2_MSISDN`, then reverse direction. In `smsc.py`, `on_sip()` rejects a non-`application/vnd.3gpp.sms` body with `415 Unsupported Media Type`, otherwise answers `202 Accepted` before `on_rp()` processes it. MO carries RP-DATA(SMS-SUBMIT). The service identifies the sender from the trusted **P-Asserted-Identity**, a network-asserted SIP identity, with a From fallback; `route_mo()` checks the destination and queues a message or returns an unallocated-number cause. It sends its own RP-ACK/RP-ERROR MESSAGE back. Do not inject a forged asserted identity directly into the SMSC as a substitute for the IMS path.

MT uses `uac_message()` through S-CSCF:6060 with the recipient's public number in the request URI and `Route` header selecting S-CSCF. `deliver()` wraps SMS-DELIVER in RP-DATA. A SIP 200/202 moves a part to `sent`; only RP-ACK moves it to `delivered` or starts the next part. Parts go one at a time. The default acknowledgement timeout is 30 seconds; missing acknowledgement causes retries, and common unavailable statuses enter `waiting`, retried on registration or after the ten-minute retry interval. Observe a waiting recipient case only with the human's agreement, preserving the accepted SMS until it is delivered.

**Check.** Ready/health plus both phone inboxes and the Ops `Recent messages` entries with `delivered`, not merely `queued`, `sending` or `sent`. Correlate SIP MESSAGE, RP acknowledgement and final delivery privately. The notes establish deployed service/discovery and OPTIONS routing; they are not a blanket claim that every handset/long-message case passed.

> **Not verified in our lab:** Retain MO, MT and RP-ACK evidence for both test numbers in each mode you commission. Record long-message and retry results separately.

**If it goes wrong.** Healthy but no MO → IMS registration, SMS capability tag and iFC. 415 → wrong content type/payload, not missing NAT. MT 404/480 → alias/contact absent; leave queued content intact, refresh registration. `sent` forever → inspect RP-ACK matching and SMS part handling. No network during fresh dependency install → supply trusted offline dependencies; repeated pod restarts do not manufacture the package.

> **With an AI agent.** Give the core agent the scripts, manifests and sanitised status transitions. Allow offline tests/read-only diagnosis first; human approves deployment and sends the texts.
>
> ```text
> Trace this SMS from MO RP-DATA through queueing to MT RP-ACK. Distinguish
> SIP acceptance, sent and delivered. Check DNS/iFC/registration before
> changing routing. Show health plus final inbox/delivery evidence; never
> print message bodies, authentication material or subscriber databases.
> ```

## 9.13 Reach Ops, edit welcome messages, groups and SMS broadcasts

**What we are doing.** Open the **Ops web app**, the kit's administration interface, at `http://$OPS_IP/messages`. **HTTP Basic authentication** sends a username/password with requests; keep this lab HTTP access on the trusted LAN or use the SSH tunnel below. There is a browser login challenge, not a separate HTML login page.

**Why.** Messages, groups and per-site text are stored as settings rather than changed in source code. A screenshot shows where a control is, while delivery evidence shows whether its action completed. The monitoring stack is developed in Chapter 12, so this section supplies a bounded Ops-only bootstrap for readers who have not installed it yet.

**Before you start.** SMSC passes. The existing `monitoring` namespace comes from Chapter 2. Preserve any existing Ops/registry installation: inspect it first; do not replace a multi-site registry with a one-site example. Simulated, conducted and OTA all use the same web page, but sends go through that mode's actual registered endpoints. FDD/TDD and SDR/O-RU do not change the page; radio gates still precede delivery.

**Steps.**

1. Inspect whether Ops already exists:

```bash
# on the core server
kubectl -n monitoring get deploy netlabs5g-ops
kubectl -n monitoring get cm netlabs5g-sites
kubectl -n monitoring get svc netlabs5g-ops-web
```

Existing ready resources using `$OPS_IP` proceed to step 4. `NotFound` for a new installation is the trigger for the following bootstrap, not a reason to delete unrelated monitoring objects.

```bash
# on the core server; offline preparation only
python3 "$KIT/book/tools/ch09-prepare-ops.py" "$HOME/ch09-ops"
```

You should see:

```text
PASS: minimal Ops manifests prepared; no credentials read and nothing deployed
NEXT: preserve any existing registry; review manifests, create login Secret privately, then apply
```

The helper reports a lookup limit when the cell ID prefix differs from the gNB ID. For welcome SMS, configure the SMSC lookup in step 5. The helper reads `cloud/monitoring/manifests/60-ops.yaml`, writes a new private `ops.yaml` and one-site `registry.json`, adds the application ConfigMap and `monitoring` namespace, substitutes the web Service address with `$OPS_IP`, Grafana URL with `$GRAFANA_IP`, adds `$IMS_DOMAIN`, and makes the not-yet-installed alert token Secret optional. It substitutes optional assistant administrator defaults with `$SIM1_MSISDN/$SIM2_MSISDN`, avoiding historical defaults. It starts nothing. Its original→prepared changes are a Service annotation value, one environment URL, one environment entry and `secretKeyRef.optional: true`; Chapter 12 restores alert integration explicitly. The application/PVC/port/readiness arrangement remains the source's one-replica Ops deployment. Review generated YAML locally; it contains application source, not login secrets.

2. Create a private login Secret if none exists. The kit's full monitoring installer generates user `admin` and a random password, saved privately by that installer. There is no universal Ops password. This minimal path asks the human for a new password without echoing it, then passes it through standard input to kubectl. Save it in the human's password manager; never paste it into an agent prompt:

```bash
# on the core server; human enters a fresh password privately
python3 - <<'PY'
import getpass, json, subprocess
password = getpass.getpass('New Ops password (store privately): ')
if not password or password != getpass.getpass('Repeat Ops password: '):
    raise SystemExit('STOP: empty or mismatched password')
secret = {'apiVersion': 'v1', 'kind': 'Secret',
          'metadata': {'name': 'netlabs5g-ops-auth', 'namespace': 'monitoring'},
          'stringData': {'user': 'admin', 'password': password}}
subprocess.run(['kubectl', 'create', '-f', '-'], input=json.dumps(secret), text=True, check=True)
PY
```

You should see only the hidden prompts and Secret creation status. `create` refuses an existing Secret. For a deliberate later password rotation use the same privately constructed object with `kubectl apply -f -`, after reviewing the maintenance action, then restart/wait for `deploy/netlabs5g-ops`; its environment is loaded at process start. Do not rotate merely because you do not know another administrator's password. No real credential is printed here.

3. If no registry exists, create it once; then apply reviewed Ops manifests:

```bash
# on the core server; registry create only when absent
kubectl -n monitoring create configmap netlabs5g-sites \
  --from-file="registry.json=$HOME/ch09-ops/registry.json"
kubectl diff -f "$HOME/ch09-ops/ops.yaml"
```

You should see ConfigMap creation and a reviewable proposed resource diff. Diff status 1 means differences. After the human reviews that proposal:

```bash
# on the core server; reviewed minimal deployment
kubectl apply -f "$HOME/ch09-ops/ops.yaml"
kubectl -n monitoring rollout status deploy/netlabs5g-ops --timeout=300s
kubectl -n monitoring get svc netlabs5g-ops-web -o wide
```

Require successful rollout and external address `$OPS_IP`, port 80. The initial dependency cache has the same offline pymongo constraint as SMSC. The helper does not install Prometheus/Grafana or promise their links already work. The full `cloud/monitoring/deploy.sh` builds dashboards, registry, secrets and the entire monitoring stack and restarts several services; leave that larger installation to Chapter 12, carrying forward this authoritative login/registry and book addresses.

4. From the workstation on the lab LAN, open the URL printed by:

```bash
# on your workstation
printf 'Ops: http://%s/messages\n' "$OPS_IP"
curl -s -o /dev/null -w '%{http_code}\n' "http://$OPS_IP/messages"
```

You should see the URL and HTTP `401` before login. Enter `admin` and your privately created/generated password in the browser prompt. An optional encrypted management route is:

```bash
# on your workstation; keep this SSH session open
ssh -N -L "8089:$OPS_IP:80" "$LAB_USER@$CORE_NODE_IP"
```

Open `http://127.0.0.1:8089/messages` locally and authenticate there. **SSH (Secure Shell)** is the encrypted remote-access protocol; `-L` forwards a local port through it, `-N` requests no remote command. The core must reach the Ops Service. Do not put a password in the URL.

In a fresh browser session, check that the address is the lab Ops address or the loopback forward. The browser opens its own Basic authentication dialogue with the realm **netLabs!UG-5G Ops** and fields for **Username** and **Password**. Enter `admin` and the private Ops password configured above, then submit the dialogue. The **Messages** page should load and show the **Per cell** controls.

5. Under **Per cell**, set the display name, welcome checkbox and welcome text, then **Save** for that site. `{cell}`, `{site}`, `{msisdn}`, `{name}`, `{date}` and `{time}` are template placeholders displayed by the app, not shell variables. Set harmless lab text. **Sender and defaults** supplies an alphanumeric sender up to eleven characters and default welcome/broadcast texts; individual cells can override them. Contact names are optional labels; use generic test labels, not people's names in book evidence.

   The welcome mechanism follows AMF logs with its restricted API identity: `InitialUEMessage`, `CellID[...]`, then a matching subscriber line within the parser's short window. `on_attach()` stores location and uses an atomic unique key `imsi|site|date`, so the welcome is once per line/site/calendar day in UTC. It is not triggered by every IMS REGISTER. The SMSC function `site_of()` uses the upper bits of the cell ID as its key. Both default cell IDs, `NR_CELL_ID=12345678` and `RFSIM_NR_CELL_ID=12345679`, shift right by eight bits to 48225 (`0xbc61`). Make an SMSC-only copy of the Ops registry JSON, including its top-level `sites` list. In the entry for `$SITE`, set `gnb_id` to the JSON string `"0xbc61"`. This makes both cell IDs resolve to the same site and share the daily welcome limit. For different cell IDs, derive the key with `printf "0x%x\n" "$((NR_CELL_ID >> 8))"` and ensure each lookup key is unique.

   Store the copy under key `registry.json` in a separate ConfigMap named `netlabs5g-smsc-sites` in the `monitoring` namespace. In the SMSC manifest, change the `netlabs-smsc-sites` Role’s ConfigMap `resourceNames` entry to `netlabs5g-smsc-sites` and set the `netlabs-smsc` Deployment’s `REGISTRY` value to `k8s:monitoring/netlabs5g-smsc-sites/registry.json`. Apply the reviewed SMSC manifest in your test window and wait for rollout of `deploy/netlabs-smsc` in namespace `ims`. Keep the actual `$GNB_ID` and shared `netlabs5g-sites` registry intact for Ops and monitoring. In the SMSC-only registry, keep the other entries this SMSC serves and ensure each lookup key appears once. Use this reviewed manifest on later SMSC deployments.

6. Under **Group numbers**, create a group using an unused 3–8-digit number, name and members from `$SIM1_MSISDN/$SIM2_MSISDN`; the page checks it does not belong to a subscriber line. The form's example 2001 is a suggested group number, not an assigned lab identity: use it only if free. Members text that number. `JOIN`, `LEAVE` and `WHO`, optionally prefixed by `#`, are commands in `group_message()`. Open groups accept JOIN; a closed group needs administrative membership. Normal group text fans out as `Name: text` to the other members, not back to the sender.

7. Under **Send a broadcast SMS**, choose **Everyone**, a site's lines last seen within six hours, or a group. Enter benign text and click **Send** once. This creates a `jobs` record; `run_jobs()` queues a separate SMS for each selected line. A job marked `done` means fan-out queueing completed, not that every handset received its SMS. Read each recipient's `delivered` status. A stale last-seen site is not a live radio-location assertion. Conducted/OTA sends need the human's agreed physical test window; simulated sends require registered binary-SMS clients.

**Check.** Correct URL and login; saved site/default/group values survive reload; both intended test recipients see their SMS and `Recent messages` shows `delivered`. Welcome additionally requires the SMSC to resolve the cell ID to the expected site. Use a test subscription without a welcome record for that site and day, then confirm handset receipt on its first attach.

**If it goes wrong.** HTTP 401 → login/Secret, not IMS. Page says database unavailable → Ops Mongo access. Group rejects number → number belongs to a line or invalid format. Welcome absent → map/parser/daily key before changing phone. Broadcast `done` but messages waiting → registration/MT gate. Never turn a per-subscriber broadcast into a claimed cell-wide SIB8 alert.

> **With an AI agent.** Give the agent the shared and SMSC-only registry structures, the active NR cell IDs, redacted page state and queue counts. It may prepare the minimal bootstrap/diff; the human enters credentials, approves deployment and sends messages.
>
> ```text
> Review the Ops bootstrap and preserve the existing registry/login. Check
> the explicit cell-ID mapping discrepancy. Explain saved, queued, sent,
> delivered and broadcast-job done separately. Do not send any message,
> read a login Secret or use a screenshot as proof of handset delivery.
> ```

## 9.14 Patch three: broadcast a warning in SIB8

**What we are doing.** Review `gnb-cell-broadcast-sib8.patch`. **Cell broadcast** sends one cell-wide system-information message rather than delivering a separate SMS to each subscription. **PWS (Public Warning System)** names this warning service; **CMAS (Commercial Mobile Alert System)** is the warning family represented here by SIB8. **ETWS (Earthquake and Tsunami Warning System)** is another warning family mentioned in source comments; the actual added payload path here is SIB8. **SIB1 (System Information Block 1)** advertises cell access and other-system-information scheduling; **SIB8** carries the warning identifier, serial and contents. **Paging** is radio notification used to alert devices to relevant events; this patch must not be credited with paging behaviour it does not implement.

**Why.** SMS requires subscriber routing and a reachable IMS registration. A system-information warning is a different cell function and must be tested without claiming an SMSC job sent it. The source notes proposed warning paging; the actual patch does not modify the paging scheduler/short-message code. It schedules SIB8 and updates SIB1. Do not promise that every already-camped phone instantly displays an updated warning.

**Before you start.** [Appendix A](appendix-a-patch-series.md) lists this addition after the snapshot. The pre-patch source lacks `nr_pws.c`. Locate the existing SIB handling in top-level `CMakeLists.txt:1266–1275`; `openair2/GNB_APP/MACRLC_nr_paramdef.h` around its descriptors/indices ending at 42; `RCconfig_nr_macrlc()` in `gnb_config.c:1582`; `nr_mac_configure_other_sib()` in `config.c:913–982`; declarations in `mac_proto.h:60–63`; `gNB_MAC_INST` in `nr_mac_gNB.h:893` and near 990; and UE `nr_decode_SI()` in `rrc_UE.c:294–340`. The adding patch below is the full initial source for absent `nr_pws.c`.

**Steps.**

1. Read the complete before/after diff. **CMake** is the build-configuration system listing source files for compilation. **GSM (Global System for Mobile Communications)** supplies the reused seven-bit SMS alphabet; **UCS-2 (Universal Character Set, two-byte form)** supplies another text encoding. **ASCII (American Standard Code for Information Interchange)** is the basic character subset the new UE UCS-2 logger renders directly. **DCS (Data Coding Scheme)** tells the receiver which text encoding is in use. A warning **serial number** identifies warning scope/message/update, not a radio board serial.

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

2. Explain every changed group before applying:

   - CMake adds `nr_pws.c` beside the other MAC scheduler sources, making its functions linkable. The context also names `nr_ul_slicing.c`, present in the snapshot but absent from the smaller Chapter 4 patches-only route. Do not interpret an installer's final zero status as all hunks applied; that mismatch was reproduced in the inventory.
   - `MACRLC_nr_paramdef.h` adds the option string, help text, string descriptor with default empty, index 43 and matching validation-array entry. These parallel structures must stay aligned. A different optional series also claims index 43; integrate deliberately rather than layering both blindly.
   - `RCconfig_nr_macrlc()` reads the configured string, checks it is non-empty, duplicates it for persistent storage and starts the watcher. Empty means disabled. Copying the string avoids retaining a temporary parser pointer.
   - `nr_mac_gNB.h` defines active state, 16-bit message/serial IDs, one-byte DCS, bounded `1 + 3 * 83` contents and length; it adds file/state fields to the MAC instance. `mac_proto.h` supplies both function declarations. They are internal state, not a new core network interface.
   - `nr_mac_configure_other_sib()` counts the warning as an extra SIB, sizes the SIB list accordingly, appends SIB8 and advertises index 8. It frees old SIB1 scheduling before rebuilding. If no other SIB remains, it removes that scheduling pointer, re-encodes SIB1 and clears both other-SIB lengths; leaving stale lengths would keep old warning data schedulable.
   - `hexval()` recognises hex digits and rejects others; `unhex()` converts pairs within the output bound. `pws_parse()` clears state, opens the file, splits `key=value` fields and parses enablement, IDs, DCS and bounded CB data. It requires one to three pages, exactly `1 + 83 * pages` octets and message ID at least 4352, otherwise clears/turns off the warning and optionally logs unusable content. It is a compact lab parser, not a complete validation of every warning-category/Unicode rule.
   - `nr_pws_add_sib8()` allocates the ASN.1 structure, writes identifiers high octet first, declares one final segment with segment number zero, copies CB contents/DCS and appends a SIB8 choice to system information. The page count is inside that one warning segment; three pages are not three independently numbered radio segments.
   - `pws_thread()` sleeps five seconds per poll, waits for cell setup, detects file presence/time/size changes, parses a candidate and takes the scheduler lock before replacing state/rebuilding SI. The lock protects the shared schedule. It releases that lock before logging the new state. Missing/unusable content disables broadcasting. A vanished file is detected after a previously existing one; unchanged metadata is not re-parsed every poll. `nr_pws_start()` creates/detaches the watcher thread only for a non-empty path.
   - UE `log_sib8()` reads bounded page records, prints GSM seven-bit characters or an ASCII-only rendering of UCS-2 and logs identifiers/DCS/text. Non-ASCII UCS-2 becomes `?`; do not promise complete international text display or extended-alphabet correctness. `nr_decode_SI()` already recognised SIB8, set validity and started its timer; the added call logs its content. The unpatched UE is not “unable to decode SIB8”. Neither version becomes an Android warning UI.

3. On an idle reviewed source checkout, classify this patch with reverse check first, then forward check if missing. Apply only when forward check passes:

```bash
# on the RAN host; source check, not a radio start
cd "$OAI_DIR"
git apply --reverse --check "$KIT/ran/oai/patches/gnb-cell-broadcast-sib8.patch"
```

You should see no output/zero status if already applied. A missing patch requires successful forward check and human review before:

```bash
# on the RAN host; missing complete patch in the Chapter 4 snapshot route only
cd "$OAI_DIR"
git apply --check "$KIT/ran/oai/patches/gnb-cell-broadcast-sib8.patch" && \
  git apply "$KIT/ran/oai/patches/gnb-cell-broadcast-sib8.patch"
git diff --check
ninja -C "$OAI_BUILD" -j "$BUILD_JOBS" nr-softmodem nr-uesoftmodem
```

You should see successful application/build, with `nr_pws.c` in the compiled source set and rebuilt UE logging too. If context fails, inspect the snapshot/descriptor index first. Do not delete another feature's parameter to force index 43.

> **Not verified in our lab:** Compile the reviewed gNB and UE source and require a decoded warning in rfsim before accepting the feature.

4. For an explicit encoded-byte dump during the simulator experiment, optionally add this temporary diagnostic in `config.c`, `nr_mac_configure_other_sib()`, immediately after the two `other_sib_bcch_length` assignments and before freeing `sysInfo`. This is additional diagnostic instrumentation, not part of the distributed patch:

```diff
   cc->other_sib_bcch_length[1] = encode_sysinfo_ie(sysInfov17, cc->other_sib_bcch_pdu[1], sizeof(cc->other_sib_bcch_pdu[1]));
+  if (num_pws)
+    log_dump(NR_MAC, cc->other_sib_bcch_pdu[0], cc->other_sib_bcch_length[0], LOG_DUMP_CHAR, "[PWS] encoded SI:\n");
 
   ASN_STRUCT_FREE(asn_DEF_NR_SystemInformation_IEs, sysInfo);
```

The condition limits it to active warning builds. The buffer is exactly the encoded ordinary SI payload and the length is its encoded byte count; `LOG_DUMP_CHAR` prints its bytes, not a pointer value. OAI `encode_sysinfo_ie()` in `nr_radio_config.c:2723–2734` wraps the SIB list and calls `encode_SIB_NR()`; the latter's `uper_encode_to_buffer()` result is bounded and checked at 3083–3090. **UPER (Unaligned Packed Encoding Rules)** is this radio-message encoding. Retain this diagnostic diff in a distinct experimental build record and rebuild as above; do not silently change the released patch or reclassify an old run.

> **Not verified in our lab:** Build the optional encoded-SI diagnostic and compare its dump with nrUE’s decoded SIB8 and the received text.

**Check.** New file, declarations/descriptors and build source agree; runtime watcher reports an encoded SI payload; UE receives the warning's actual identifier/serial/content. The expected source log stems are `[PWS] watching`, `[PWS] SIB8 on:` and `SIB8 public warning:`. They are not existing captured results. A rebuilt gNB without rebuilt UE can broadcast successfully but lack the new text log.

**If it goes wrong.** Unknown `pws_file` → wrong/unpatched binary or wrong list path. No watcher → empty option. “unusable content” → page length/DCS/input file. Existing old SI after disable → check the clearing branch. Phone stays silent → alert policy, camped state or missing paging/update path; do not claim that all subscribers ignored an IMS message. This local-file lab implementation is not a core **CBC (Cell Broadcast Centre)** or a full NGAP Write-Replace Warning service.

> **With an AI agent.** Give the RAN agent the complete patch, descriptor arrays, optional diagnostic and inventory. It may rehearse source-only application in a disposable tree; human reviews any build and starts every runtime/radio test.
>
> ```text
> Audit SIB8 from file parser through scheduler lock, SIB1 scheduling,
> UPER bytes and UE decode. Check index-43 conflicts and the missing
> paging implementation. Show every before/after hunk and separate source
> applicability, successful build and received-warning evidence. Never transmit.
> ```

## 9.15 Verify cell broadcast in simulation, then shield boxes, then OTA

**What we are doing.** Use `ran/site/netlabs5g-pws.py` to encode a benign exercise warning, then connect the Ops setting to that file. The default message identifier 4381 is the exercise category in these sources. Phones may require test/exercise alerts enabled; choose no real emergency category to make an unverified warning more visible.

**Why.** A `cb_enabled` checkbox does not prove radio transmission, and successful gNB encoding does not prove a handset displayed it. We need generation, scheduling, reception and display as separate gates. Changing the content/serial may not alert an already-camped phone without notification behaviour beyond this patch.

**Before you start.** Section 9.14 source/build gate passes. Simulated is always first and needs no IMS client or RF. Conducted uses both prepared phones inside closed calibrated boxes. OTA needs the authorised human/site window and controlled benign text. Cell broadcast reaches only devices camped on this cell and permitted by their alert policy; a phone served by another network is not reached by our SIB8. A 7.2x radio needs Chapter 6's timing/transport gates before testing the same SI scheduling. FDD/TDD share warning encoding but have different available broadcast opportunities.

**Steps.**

1. Run the encoder's offline self-test and make a new local fixture:

```bash
# on the RAN host; offline, no modem starts
python3 "$KIT/ran/site/netlabs5g-pws.py" --selftest
umask 077
mkdir "$HOME/ch09-pws"
python3 - <<'PY'
import importlib.util, os
from pathlib import Path
path = Path(os.environ['KIT']) / 'ran/site/netlabs5g-pws.py'
spec = importlib.util.spec_from_file_location('ch09_pws', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
text = module.render({'enabled': True, 'message_identifier': 4381,
                      'serial': 1, 'site': os.environ['SITE'],
                      'text': 'Private 5G lab exercise. No action required.'})
with (Path.home() / 'ch09-pws/pws.conf').open('x') as f:
    f.write(text)
print('PASS: exercise warning file written; nothing transmitted')
PY
```

You should see the built-in three tests finish `OK` and the exact PASS line. These exercise encoding, not radio reception. `cb_data()` uses GSM seven-bit where possible (DCS 0x0F), otherwise UCS-2/UTF-16 big-endian bytes (DCS 0x48), at most three 82-octet pages, each followed by a used-length octet after the initial page count. GSM seven-bit can fit 93 basic septets per page; an extension character consumes extra septets. UCS-2 page capacity is 41 two-byte units. **UTF-16** is the encoding whose surrogate pairs can represent characters outside one two-byte unit; the implementation's Unicode/page-edge behaviour needs independent checking for complex text. `serial16()` combines cell-wide normal-display scope, message code and update bits. `write_atomic()` writes a temporary file then uses `os.replace()`, preventing readers seeing a half-written warning.

2. Stop any existing simulated pair under its agreed ownership, then start the new simulator experiment with the indexed MAC option. Its config is the checked band-variable twin from section 9.9:

```bash
# on the RAN host; human starts the agreed simulated cell
mkdir "$HOME/ch09-pws/gnb-work"
cd "$HOME/ch09-pws/gnb-work"
sudo "$OAI_BUILD/nr-softmodem" --loader.shlibpath "$OAI_BUILD" \
  -O "$HOME/ch09-sim/gnb.conf" --rfsim \
  '--rfsimulator.[0].serveraddr' server '--gNBs.[0].min_rxtxtime' 6 \
  '--MACRLCs.[0].pws_file' "$HOME/ch09-pws/pws.conf" \
  > "$HOME/ch09-pws/gnb.log" 2>&1
```

You should see no foreground terminal output; inspect the private log from another terminal. Require watcher/start and SIB8-on source stems, non-zero SI length, and the optional encoded dump if instrumented. Reconfirm the running gNB's printed UE tuple matches the checked tuple before starting its software UE. For n1 this is the chosen FDD grid; n78/n257 use their complete TDD references rather than this command silently changing their band.

3. Use SIM3's unused prepared UE wrapper for the broadcast decoder, with the human reserving that identity. Before its first start, append this exact new group to its otherwise group-free logging configuration:

```bash
# on the RAN host; prepare UE logging before any UE starts
printf '\nlog_config = { ASN1_debug = 1; };\n' >> "$HOME/ch09-sim/ue-sim3.conf"
bash "$HOME/ch09-sim/ue-sim3-command.sh"
```

The before state has no `log_config` group; after it has the single group shown. Do not append a duplicate group on a repeat. The UE wrapper uses a writable working directory and a private `ue-sim3.log`; observe it from another terminal. `common/utils/LOG/log.h` names the flag ASN1 and format `%s_debug`; `log.c:407–419` reads it under `log_config`. In `rrc_UE.c:2043–2045`, `DEBUG_ASN1` enables an **XER (XML Encoding Rules)** representation of the decoded BCCH message. **BCCH (Broadcast Control Channel)** carries this radio system information. This decoded XML is complementary to the gNB's encoded bytes, not the same file format.

```bash
# on the RAN host, observer terminal
rg '\[PWS\]|encoded SI' "$HOME/ch09-pws/gnb.log"
rg 'Found SIB8|SIB8 public warning|warningMessageSegment|messageIdentifier|serialNumber' \
  "$HOME/ch09-sim/ue-sim3.log"
```

You should see the source-backed stem `Found SIB8`, and on the patched UE `SIB8 public warning:` with identifier 4381 and the benign text. Compare serial/DCS/content to the generated file; do not hard-code a guessed encoded byte string. Even without the added `log_sib8()`, nrUE has the SIB8 switch/validity path and the ASN.1 dump can show received fields. If reception cannot be achieved, retain the gNB's non-zero encoding/dump and decode that payload with the matching OAI ASN.1 library in a separate reviewed offline decoder; label reception **unproved**.

4. Connect Ops after the offline fixture passes. On `/messages`, edit the selected cell's benign text, select exercise category, enable its cell-broadcast checkbox and save. Leave **New serial number each day** according to the intended repeat policy. The Ops `pws_json()` response is deliberately public lab broadcast content, without authentication, while management writes require login. It uses a small content hash/update space; distinct changes can collide, so verify actual serial and displayed update behaviour rather than assuming every text edit produces a novel warning.

```bash
# on the RAN host; queries the selected site's public warning, writes only a local file
python3 "$KIT/ran/site/netlabs5g-pws.py" --ops "http://$OPS_IP" \
  --site "$SITE" --out "$HOME/ch09-pws/from-ops.conf" --once
```

You should see `netlabs5g-pws:` identify the selected site's `/api/pws/` path and the chosen local output, followed by `updated: enabled=1` for a first enabled response. A 404 means the site is absent from the registry. In normal continuous operation omit `--once`; the agent polls every 60 seconds by default. The gNB watcher polls the resulting file every five seconds. Those intervals add control propagation delay; they are not radio latency measurements.

For the next simulator run change only the `pws_file` argument to `"$HOME/ch09-pws/from-ops.conf"`, using a new log/directory. In a commissioned physical site the source template stores `pws_file = "/var/lib/netlabs5g/pws.conf";`; use the human-reviewed site agent/service and permissions from the site procedure, with this same `$OPS_IP/$SITE` selection. A dashboard outage keeps the last file, and therefore can keep the last warning active. Disabling a checkbox without a successful fetch is not proof of withdrawal. Require the site file's disabled state and gNB `[PWS] SIB8 off` observation. Manually removing/replacing the lab warning file is an explicit local operator action, not an agent's silent recovery.

5. Repeat reception with conducted phones, then OTA phones. Remove `--rfsim`/simulator arguments and use the already reviewed Chapter 6 hardware launcher with measured `$CABLED_TX_ATT/$CABLED_RX_GAIN`, then authorised `$TX_ATT/$RX_GAIN`. The only new gNB setting is the same `MACRLCs[0].pws_file` path; preserve that band's grid and FDD/TDD timing. For 7.2x use section 6.16's O-DU/O-RU launcher, not SDR serial flags. Begin with the warning active before the test phone selects the cell. Enable exercise/test alerts if the handset exposes the option and record the setting. The exact wording varies by Android version. Open the handset's public-warning notification when it appears. Check that the displayed category, where shown, identifies an exercise and that the body matches the benign text saved for the selected cell in step 4. Record the category, text, band, test mode and broadcast serial. Count reception only when the handset displays the public warning. Keep the exercise category throughout the test.

   > **Not verified in our lab:** Confirm reception, display, update and withdrawal in an authorised OTA test with your handset. Repeat in the protected fixture to verify the conducted path.

![Figure 9-4: SMS fan-out and cell broadcast use different delivery paths](images/diagrams/ch09-sms-and-broadcast.svg)
*Figure 9-4: An SMS job queues one message per line. The public-warning path writes one local file and broadcasts SIB8; neither a queue count nor the checkbox proves reception.*

**Check.** Simulator: encoded SI dump and/or decoded matching received SIB8, plus patched text log where available. Conducted then OTA: actual phone display with category/settings recorded, and a separately observed disable/withdrawal path. A missing display is a recorded failed/unfinished gate. No CBC, emergency-service certification or instant notification to all already-camped devices is claimed.

**If it goes wrong.** API site absent → registry name. API disabled → checkbox/save. File enabled but gNB silent → option/binary/path/read permission. gNB encoding but no UE reception → SIB1 scheduling, actual UE SI acquisition and source/binary match. UE receives but phone silent → device alert policy/camping/category. Old warning persists after dashboard outage → last-file retention. Preserve first-failure evidence and stop the experiment cleanly; never broaden radio coverage to diagnose a software gate.

> **With an AI agent.** Give sanitised public warning content, encoder output length, serial/category and source-backed log stems. Permit offline encoding/source review only until the human schedules each runtime mode.
>
> ```text
> Trace this exercise warning from Ops JSON to atomic file, MAC poll,
> SIB1 scheduling, encoded SI and UE SIB8. Separate generated, broadcast,
> received and displayed. Explain last-file retention and absent paging
> changes. Do not transmit, change category or fabricate a phone alert.
> ```

## 9.16 Optional: a short assistant conversation over SMS

**What we are doing.** Use the optional netlabsAI service after ordinary SMS already passes. **AI (Artificial Intelligence)** here means software generating answers from a model and permitted context. It is an application behind the SMSC, not an extra radio protocol.

**Why.** A working SMS transport can carry questions and paged replies without a phone data app. Keep its deployment separate from proving voice/SMS. `cloud/sms/netlabs_ai.py` accepts a configured service endpoint, sends a request asynchronously and queues replies through the same SMSC. Its source currently defaults to eight SMS parts per reply page, while `docs/11-sms-ai.md` still describes three; the configured runtime value is authoritative.

**Before you start.** Both-way ordinary SMS passes. Simulated requires the qualified binary SMS client; conducted and OTA use their registered phones and existing radio gates. No band/duplex or radio gain changes belong here. The optional backend and policy must be installed by its own reviewed procedure; this chapter does not start a model or configure network access.

**Steps.** If the authorised backend is already configured, text service number 10001 with `HELP`, then a harmless question. `MORE` retrieves the next page where `[MORE]` is shown; `RESET` clears the conversation state. First review the roles on Ops → Messages so the intended test numbers, rather than historical defaults, have the intended permissions. Avoid questions containing private subscriber or credential material.

`cloud/sms/emergency_broadcast.py` is a deterministic SMS broadcast command handler, despite its filename: it does **not** generate SIB8. It checks policy, fixes a recipient list, asks for YES within two minutes, rechecks permission/quota, and publishes a durable SMS fan-out job. NO cancels. Its compare-and-set state and stable job IDs prevent repeated confirmation creating another send. This is distinct from an AI model choosing recipients. For this optional smoke test do not send a broadcast; a question/HELP is sufficient.

**Check.** The inbound question and returned answer appear in the same 10001 thread, with final SMS delivery states. Model failure does not invalidate an already proven SMS transport.

> **Not verified in our lab:** Repeat the assistant smoke test with your selected backend, page-size and role settings.

**If it goes wrong.** No ordinary SMS → section 9.12. SMS works but no answer → endpoint/role/queue diagnosis, without changing the RAN. Documentation/page count differs → inspect runtime `AI_PAGE_PARTS`, a service setting, rather than assuming a phone lost parts.

> **With an AI agent.** Give source and redacted queue/error status only. Allow read-only analysis; the human sends the test text.
>
> ```text
> Separate SMS delivery from optional answer generation. Check runtime
> endpoint, role and page-size behaviour without fetching private messages,
> changing permissions, invoking a broadcast or restarting radio/core services.
> ```

## 9.17 Chapter gates, terms and hand-off

Treat every unchecked item as unfinished work, especially the explicit experimental modes. Do not replace a failed gate with the existence of a configuration file.

- [ ] Selected band/grid and FDD/TDD timing come from the reviewed Chapter 5/6 plan; each run records its mode. O-RU runs also retain section 6.16 timing/transport evidence.
- [ ] Rendered IMS files, headless N4 endpoint, N3 address and two distinct stable PFCP associations agree with `lab.env`.
- [ ] Every SMF replacement is followed by AMF then the agreed gNB recovery; every P-CSCF restart is followed by fresh IMS contacts.
- [ ] IMS aliases/authentication profiles and voice/video PCC templates exist without exposing credentials.
- [ ] D1 and the complete D2–D8 source/binary fixes are reviewed; optional SIB8 is separately identified and built.
- [ ] Both identities are registered; initial voice/video calls work both directions with N5 add/Modify/release, human media checks and no detected SDAP-prefix corruption.
- [ ] Simulated IMS client qualification, two-UE call/SMS and no-NAS reactivation have distinct pass or pending results. Cabled gains/results remain untested until actually calibrated/run.
- [ ] Capture direction, format, date, precision and parser limitations are recorded with any quoted metric.
- [ ] SMS shows final RP-acknowledged delivery in both directions; group/broadcast queueing is distinguished from recipient delivery.
- [ ] Welcome mapping matches the actual cell-ID plan; the book-default mismatch is reconciled before claiming a welcome gate.
- [ ] SIB8 generation/encoding, reception and phone display/withdrawal are distinct observed gates; missing paging behaviour stays visible.
- [ ] Original evidence is retained privately and unchanged; shared extracts/screenshots contain only sanitised lab values.

### 9.17.1 Terms introduced in this chapter

- IMS; VoNR; ViNR; SMS — multimedia service subsystem; voice/video over NR; short messages.
- 5G; NR; OAI; gNB; RAN; UE — fifth-generation mobile system; New Radio; OpenAirInterface; base station; radio access network; subscriber device.
- SIM; IMSI; MSISDN; MCC; MNC; PLMN — subscriber module; subscription identity; dialling number; country/network codes; their network identity.
- IMPI; IMPU; realm; URI — IMS private/public identities; authentication domain; resource identifier.
- IP; IPv4; UDP; TCP; SCTP; ICMP — packet addressing; four-octet addressing; datagrams; reliable stream; access-signalling transport; network control messages used by ping.
- SIP; dialog; REGISTER; INVITE; ACK; BYE; CANCEL; PRACK; UPDATE; re-INVITE — session signalling, its continuing call relationship and registration/call/control methods.
- SDP; RTP; RTCP; payload number; codec — session description; sequenced media; media reports/control; negotiated media-format label; media encoder/decoder.
- AMR-WB; H.264/AVC; H.265/HEVC — wideband audio codec; two video coding families.
- Profile; level; Baseline; Constrained Baseline; High; SPS; b=AS — codec-tool set; decoder-workload bound; H.264 profiles; sequence parameters; SDP bandwidth field.
- RTPEngine; transcoding; interoperation — media relay; format conversion; different implementations working together.
- P-/I-/S-CSCF; Kamailio; HSS; PyHSS; AUC — first/interrogating/serving call functions; SIP server; IMS subscriber server; its implementation; authentication record.
- Diameter; Cx; REST API; HTTP; callback — subscriber protocol/interface; resource API; web request protocol; later service notification.
- DNS; NAPTR; SRV; A; CNAME; BIND — name service; service/transport selection; port/target record; IPv4 record; alias; DNS implementation.
- IMS-AKA; Milenage; K; OP; OPc; SQN; RAND; AUTN; RES; CK/IK — IMS authentication; algorithm family; long-term/operator/derived constants; freshness counter; challenge/token/response; session key material.
- MD5 Digest; IPsec; ESP; integrity; encryption; XFRM; TLS — challenge scheme; network security; its packet encapsulation; tamper detection; confidentiality; Linux security framework; transport security.
- PDU; PDU session; DNN; APN; NAS; NGAP; IE — protocol unit; subscriber packet association; service names; UE/core signalling; gNB/core protocol; message field.
- AMF; SMF; UPF; PCF; AF; NRF; SCP — access, session, forwarding, policy, application, discovery and service-proxy functions.
- N2; N3; N4; N5; Rx — access signalling; radio user data; UPF control; application policy; older Diameter policy interface.
- PFCP; association; PDR; FAR; GTP-U; UL; DL — forwarding-control protocol/peer relation/rules; user tunnel protocol; uplink/downlink.
- QoS; QoS flow; QFI; 5QI; PCC; ARP; GBR; GFBR; MFBR — traffic treatment/unit/label/category; policy rules; admission priority; guaranteed-rate class and guaranteed/maximum flow rates.
- DRB; SDAP; PDCP; RRC; CU-CP; CU-UP; E1 — radio data bearer; flow mapping; packet convergence; connection control; central control/user functions; their interface.
- ASN.1; APER; UPER; XER; sequence; NULL pointer — message definitions/encoding forms; ordered list; absent object reference.
- Kubernetes; namespace; pod; container; ConfigMap; Deployment; Service; headless Service; PVC; emptyDir — workload platform and its configuration, discovery and storage objects.
- MySQL; MongoDB; Redis; pymongo; pip; RBAC; ServiceAccount — data stores, Python database/package tools, authorisation and workload API identity.
- NAT; kube-proxy; TUN; HTTP Basic authentication; SSH; LAN; UTC — address translation; Service forwarding; virtual IP interface; web login scheme; encrypted remote access; local network; time reference; UTC+3.
- SDR; RF; simulated/rfsim; conducted; shield box; OTA — software radio; physical signal; sample simulation; cabled RF; shielded phone enclosure; open-antenna operation.
- Split 8; split 7.2x; O-RAN; O-DU; O-RU; C/U/S/M planes; Category A — radio-processing boundaries, open architecture, distributed/radio units, control/data/timing/management planes and supported radio category.
- PTP; DPDK; FDD; TDD; band; raster; SCS; numerology; PRB; SSB — timing/packet technologies; frequency/time duplex; spectrum allocation; allowed grid; subcarrier spacing/index; resource block; synchronisation block.
- FR1; FR2; mmWave; SDL; SUL; NR-U; CBRS; NTN; beamforming — radio ranges; high-frequency radio; supplementary directions; unlicensed/shared regimes; satellite access; directional array operation.
- dBm; dB; RSRP; SNR; slot; guard interval; SR — power/ratio units; reference power; signal/noise ratio; scheduling unit; switching gap; uplink resource request.
- AWGN; UERANSIM; pjsua; baresip; SIPp; network namespace — noise model; core simulator; candidate SIP applications; isolated Linux network context.
- pcap; pcapng; fragmentation; RTT; jitter; checksum; gate — capture containers; split packets; response time; arrival variation; content fingerprint; required evidence boundary.
- IMS-VoPS; VoLTE; 5GSM; airplane mode — IMS voice support indication; LTE voice; session signalling; device radio disable/enable control.
- SMSC; store-and-forward; MO; MT; RP; RP-ACK; TPDU; iFC; P-Asserted-Identity — message centre/queueing; originated/terminated direction; SMS relay/acknowledgement/payload; service-routing rules; trusted SIP identity.
- PWS; CMAS; ETWS; SIB1; SIB8; SI; BCCH; paging; CBC — warning systems, access/warning information blocks, system information, broadcast channel, radio notification and warning centre.
- DCS; CB data; GSM seven-bit; UCS-2; UTF-16; ASCII; warning serial — text coding indicator/content/encodings and warning identity/update number.
- CMake; Ninja; unified diff; AI; WebSocket; XML-RPC; 3GPP; TS — build tools; before/after patch; answer-generating software; optional transports; standards organisation and technical specification.

### 9.17.2 Sources and verification limits

See the [IMS source](../cloud/ims/src/), the [SMS deployer](../cloud/sms/deploy.sh) and the relevant OAI patches in [Appendix A](appendix-a-patch-series.md).

OAI references include the patches in [Appendix A](appendix-a-patch-series.md), `nr_bandtable[]`, the FR2 reference configurations, `doc/analog_beamforming.md`, `doc/ORAN_FHI7.2_Tutorial.md`, scheduling-request timing, system-information encoding and the UE ASN.1 and SIB8 code.

### 9.17.3 Where we go next

[Chapter 10 — The O-RAN layer: near-RT RIC and E2](10-oran-near-rt-ric-and-e2.md) adds radio telemetry and control. Carry forward a stable cell, reviewed binaries and explicitly labelled call/media gates. Its controller observations complement these service tests; they do not replace registered identities, valid NGAP responses or packets reaching both endpoints.

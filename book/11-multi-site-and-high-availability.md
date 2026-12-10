# Chapter 11 — Scaling out: multi-site gNBs and a high-availability core

```bash
# on your workstation, the core server and each RAN host
source ~/lab.env      # every terminal, every host, every chapter
```

You will have two separately identified **gNBs (next-generation Node Bs)**, the base stations of a 5G **RAN (Radio Access Network)**, attached to one core. You will be able to follow a packet from either site and measure what happens when a core machine is drained. **High availability (HA)** here means the surviving machines can restore service after one failure. Expect an interruption while single-instance services restart and a **UE (User Equipment)**, such as a phone or software modem, registers again.

Allow one session to enrol and test both sites, one maintenance window for the three-node conversion and storage migration, and another window for the failure rehearsals. Back up and test recovery beforehand. Start with two Linux site hosts, the core server and a workstation. For HA, add a second storage-capable host, which can also be the gNB PC, and a small third voting host with independent reachability. Virtual machines can take all three cluster roles in the first rehearsal. They can validate the procedure but cannot model a common power or hypervisor failure. Physical tests add radios and their timing, conducted RF fixtures or authorised antennas. Start from Chapters 0–4, use Chapters 5–7 for a radio plan and software UE, Chapter 8 for handsets, Chapter 9 for calls and messaging, and Chapter 10 if you want radio telemetry to the controller.

**Test modes.** OpenAirInterface (**OAI**) supplies the gNB and software UE. Its **RF simulator (rfsim)** exchanges **IQ (in-phase and quadrature)** sample pairs, the two coordinates of a complex waveform, over **TCP (Transmission Control Protocol)** port 4043. **RF (radio frequency)** means the physical radio signal. **SDR (software-defined radio)** means a radio whose baseband waveform is processed in software. **OTA (over the air)** means a signal travels between antennas. **UERANSIM** is a software gNB/UE model that sends core signalling and data with no radio physical layer. The **physical layer (PHY)** sends and receives encoded waveform samples. Use Chapter 3's separate UERANSIM identity and PLMN for a core-only test.

Table 11-1: Test modes. Keep the site tunnel, N2/N3 destinations, subscriber service and acceptance traffic the same across passes.

| Mode | What you need | What changes in the commands | Proves | Does not prove |
|---|---|---|---|---|
| Simulated | Two OAI site hosts, one software UE per site, core; no SDR | `nr-softmodem -O "$GNB_CONF" --rfsim '--rfsimulator.[0].serveraddr' server` and `nr-uesoftmodem -O "$UE_CONF" "${UE_FLAGS[@]}" --rfsim '--rfsimulator.[0].serveraddr' 127.0.0.1` when UE and gNB share a host. Use refreshed flags from the gNB and distinct test identities. Enrolled reference n1 also has `5g-up --rfsim --no-pcap`. UERANSIM instead uses Chapter 3's chart and core-only test PLMN. | Separate gNB registrations, software radio attachment, subscriber packet path, core recovery | Hardware timing, cable or antenna path, real-phone interoperation |
| Cabled / conducted | Two SDRs and measured 50-ohm coax paths with fixed attenuators, or a handset in an RF shield box with a coupler | Drop both `--rfsim` and indexed server flags. For the kit bladeRF launch use `5g-up --serial "$SDR_SERIAL" --tx-att "$CABLED_TX_ATT" --backoff "$TX_BACKOFF_DB" --rxgain "$CABLED_RX_GAIN"`. The software UE uses `--usrp-args "$UE_SDR_ADDRS" --ue-txgain "$CABLED_UE_TX_GAIN" --ue-rxgain "$CABLED_UE_RX_GAIN"` with its driver selector. Use a radio reference configuration for hardware. | Actual baseband, driver, timing, N2/N3 recovery under live PHY load and shielded phone behaviour if used | Field coverage or coexistence. Measurements depend on the fixture and its leakage. |
| Over the air | Surveyed authorised spectrum, approved RF chain, antennas and permitted test devices | Same physical configuration and driver selectors. Change gNB flags to `--tx-att "$TX_ATT" --backoff "$TX_BACKOFF_DB" --rxgain "$RX_GAIN"` and UE to `--ue-txgain "$UE_TX_ATT" --ue-rxgain "$UE_RX_GAIN"`. For a handset, enable its cellular connection at the authorised site instead of running a software UE. | End-to-end behaviour at the actual site including interference and field timing | Coverage or authorisation anywhere else |

**N2** carries control messages between a gNB and the **AMF (Access and Mobility Management Function)**, the core function that handles registration and mobility. **N3** carries user packets between a gNB and the **UPF (User Plane Function)**, the core's packet forwarder. Per-site RF stays local in all three modes. A **backhaul** is the IP path between the gNB and the core. A **fronthaul** is the link between radio processing and the radio. A **split-8 SDR** carries time-domain samples to the radio. An **O-RAN 7.2x O-RU (Open Radio Unit)** is a second physical option in the **Open Radio Access Network (O-RAN)** architecture. Its local Ethernet fronthaul carries frequency-domain samples and scheduling instructions. Chapter 6 §6.16 shows OAI's Category A `fhi_72` integration. These choices change the site launch and acceptance measurements. They leave the logical N2/N3 test the same.

## 11.1 Plan the sites, identity and band

**What we are doing.** Choose which machines count as radio sites and which machines run the core. A site can be fixed next to a repeatable RF fixture or moved to a different permitted location. A **PLMN (Public Land Mobile Network)** is the network identity, a country code (**MCC**, Mobile Country Code) and network code (**MNC**, Mobile Network Code). A **TAC (Tracking Area Code)** names a group of cells in that PLMN. A **TAI (Tracking Area Identity)** combines PLMN and TAC. A **GUAMI (Globally Unique AMF Identifier)** combines the PLMN and AMF region, set and pointer. The core advertises the GUAMI and serves a list of TAIs. A **slice** is a logical service selection identified here by **SST (Slice/Service Type)** and **SD (Slice Differentiator)**.

**Why.** Two sites extend where we can use the same subscriptions. They also let us check calls over two independent access paths. The shared core is still one failure domain until we replicate the dependencies it needs. Two radios sharing a frequency in one room can interfere. Our overlapping co-channel trial recorded 177 failed random-access attempts per minute and no attachment. **Random access** is the initial attempt to establish synchronisation and gain permission to send on a cell.

**Before you start.** Chapter 3's core must be healthy. Have the Chapter 5 worksheet and a Chapter 4 build or verified portable bundle. A portable build packages libraries with the executable. A site host from the kit's supported Debian-family systems needs x86-64, **AVX2** vector CPU instructions, and glibc 2.35 or newer. **glibc** is the C runtime against which the portable executable was built. Four fast CPUs are the installer warning threshold. Use a separate host per site for the rehearsal. The stock launcher stops other processes of the same modem name on its host.

**Steps.**

1. Assign identities before any attach. A **gNB ID** identifies a base station in the PLMN. An **NCI (NR Cell Identity)** identifies a cell within the PLMN. **NR (New Radio)** is the 5G radio interface. A **PCI (Physical Cell ID)** distinguishes signals a receiver can hear. The kit uses a 28-bit gNB ID and the eight low bits of a 36-bit NCI for its local cell number. The example local cell number is 1. This convention gives `(0xe01 << 8) | 1 = 917761`. The registry allocates it for new sites. Preserve the established identities of existing cells. Use one reserved test gNB ID and NCI **per simulated site**, distinct from all physical and portable-test IDs. Use one subscription per concurrently running UE.

   Table 11-2: Identities in a mixed-duplex network.

   | Value | Rule across sites | Where to check |
   |---|---|---|
   | Tunnel IP, gNB ID, NCI, site name | Unique for every active site; include simulated identities in the inventory | `sites/registry.json`, adapted config, AMF and hub |
   | PCI | Allocate a distinct number in this exercise. A receiver in overlapping co-channel coverage must be able to distinguish the cells. PCI is a local radio identity, bounded 0–1007. | Each `physCellId` and §5.8 plan |
   | PLMN, GUAMI and TAC | Keep the book PLMN and the common AMF GUAMI. FDD and TDD may use the same TAC. Add each deliberately different TAC to the AMF TAI list before use. | Core served identity, gNB `plmn_list` and `tracking_area_code` |
   | Slice and **DNN (Data Network Name)** | Keep the same authorised slice and subscriber session names. A DNN selects a packet network such as `internet` or `ims`. | Chapter 3 core and subscription values |
   | Band, carrier, bandwidth, duplex timing | Choose independently per site. Nearby co-channel TDD neighbours need compatible timing and slot use so a neighbour’s powerful DL does not mask your weak UL. FDD uses paired frequencies. | Chapter 5 worksheet and Chapter 6 checked config |

2. Plan with the band as an input. **FDD (Frequency Division Duplex)** uses distinct downlink (**DL**, cell to UE) and uplink (**UL**, UE to cell) frequencies. **TDD (Time Division Duplex)** changes direction in time on one carrier. **SDL (Supplementary Downlink)** and **SUL (Supplementary Uplink)** are one-direction resources. Pair them with a supported serving cell and a UE feature that implements the combination. A row in a frequency table is no evidence that an SDL or SUL entry can form an independent bidirectional cell.

   ```bash
   # on the RAN host
   python3 "$KIT/book/tools/ch05-bands.py" band "$NR_BAND"
   ```

   You should see:

   ```text
   n1: FR1, FDD
   ```

   That first line is for the book's default `NR_BAND`. Require the selected band's row and its transmit directions. The source is `nr_bandtable[]` in `$OAI_DIR/common/utils/nr/nr_common.c` around line 186. It gives the UL/DL edges and channel step. **FR1 (Frequency Range 1)** includes low, mid and upper sub-7.125 GHz ranges. **FR2 (Frequency Range 2)** includes mmWave (millimetre-wave) bands n257–n262. Use Table 5-1 in §5.3.5 and the planner in §§5.8.5–5.8.9. Cross-check FR1 and FR2 against the respective 3GPP TS 38.101-1 and -2 rules as explained there. **3GPP** is the partnership that publishes the cellular specifications. For entries absent from the pinned sources, confirm their release, raster and equipment support before ordering radios.

   Pick an authorised centre within the selected band and on its channel **raster**, the set of allowed frequency grid points. Recover the spectrum edges by adding and subtracting half the nominal channel bandwidth. The occupied subcarrier grid has width `12 × PRB count × SCS`, where a **PRB (Physical Resource Block)** contains twelve subcarriers and **SCS (Subcarrier Spacing)** is the frequency gap between them. For a symmetric grid, point A is the centre minus half that grid width. **Point A** is the frequency origin for resource numbering. Derive UL from the band pairing for FDD, or from the shared TDD carrier and its UL carrier grid. Plan the **SSB (Synchronisation Signal Block)** on its own raster and derive both its offset and the initial access control location (**CORESET#0**, Control Resource Set zero). Pick a **PRACH (Physical Random Access Channel)** index from the correct paired, unpaired or FR2 table and confirm its occasions reach usable UL symbols. Convert to **NR-ARFCNs (Absolute Radio Frequency Channel Numbers)** with Chapter 5's piecewise frequency conversion. For TDD, check the DL, special and UL slots, the guard symbols and the timing-advance offset, which controls how early the UE sends to align at the cell. For FDD remove the TDD schedule. In `common/utils/nr/nr_common.c`, `get_frame_type()` calls `get_delta_duplex()` and chooses TDD for zero spacing and FDD otherwise. In `openair2/GNB_APP/gnb_config.c`, `fix_scc()` processes the SSB map and discards a leftover TDD block on FDD. The band-table classification and the complete serving-cell configuration still matter for one-direction bands.

   For a low FDD worked plan, see §5.8.7 n28. For the raster-compliant n1 FDD twin, §5.8.6 uses 2164.80 MHz DL, 1974.80 MHz UL, SSB 432990 and point A 432024/394024. The older kit site renderer centres the n1 carrier on the SSB at 2164.85 MHz in the historical configuration. It ran, and its centre falls between n1 channel-raster points. For mid-band TDD use the n78 106-PRB reference in §6.14 or the n41 example in §5.8.8. OAI also ships FR1 examples for n41, n66 and n77 under `targets/PROJECTS/GENERIC-NR-5GC/CONF/`, for instance `gnb.sa.band41.fr1.52PRB.usrpb210.conf`, `gnb.sa.band66.u0.25prb.rfsim.conf` and `gnb.sa.band77.106prb.fhi72.4x4-vvdn.conf`. Shared n48 (CBRS, Citizens Broadband Radio Service) and unlicensed/shared n46, n96 and n102 need a local access regime and device support check. A tuning range by itself supplies neither access permission nor channel access behaviour.

   For FR2, use the Chapter 5 n257 example and the 120 kHz data grid with the selected 120 or 240 kHz SSB grid. `ci-scripts/conf_files/gnb.sa.band257.u3.66prb.rfsim.conf` is a no-hardware FR2 reference. `targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band257.u3.32prb.usrpx410.conf` names an X410 hardware chain. The X410 itself does not tune directly to the example's n257 RF frequency. The same directory contains n261 positioning examples and the **NTN (Non-Terrestrial Network)** rfsim references `gnb.sa.band254.ntn.mu1.24prb.rfsim.conf`, `gnb.sa.band255.ntn.mu0.25prb.rfsim.conf` and `gnb.sa.band256.ntn.mu0.25prb.rfsim.conf`. Read the selected NTN timing and propagation settings before adapting it. `doc/analog_beamforming.md` explains the limited number of concurrent radio beams and the sample simulator example. We reached RRCSetup in loopback for n257; no physical FR2 run is recorded.

3. Select the physical chain only after the simulated plan. The approximate tuning envelope in Table 6-15 is a first filter. The whole UL and DL channel and the external filters must fit. A **phased array** steers a beam by controlling the relative phases of its elements. A dedicated FR2 O-RU or mmWave up/down-converter with an appropriate array and **beam management**, the selection and maintenance of a usable beam, is needed for a real FR2 cell.

   Table 11-3: Typical tuning envelopes to compare with the entire selected band.

   | Radio family | Reach and limitations |
   |---|---|
   | bladeRF 1 x40 | About 300 MHz–3.8 GHz. Many low and mid FR1 bands including n1, n28, n41 and the in-range part of n78. Neither n46 nor the upper FR1 bands fit. Verify timed switching, bandwidth and full-duplex isolation. |
   | bladeRF 2.0 | About 47 MHz–6 GHz. Covers more FR1 including n46 and n48 by frequency. It reaches portions of the higher 6 GHz allocations only where their actual channel fits below its ceiling. |
   | USRP B2xx | About 70 MHz–6 GHz, with a similar upper-edge limitation. Check the exact device, port choices and data transport at the selected sample rate. |
   | USRP N3xx and X3xx | Use the installed model or daughterboard's published limits and §6.15. The wideband N310 class can reach n46 and n48, subject to its frequency and bandwidth ceiling. X3xx reach is daughterboard-specific. |
   | USRP X410 | About 7.2 GHz upper tuning edge, so n96/n102 can be in range by frequency. Direct FR2 tuning is outside this range. |
   | LimeSDR | About 3.8 GHz upper edge on the LimeSDR USB class. Many low and mid FR1 bands fit. Check the legacy OAI backend and actual model as in Chapter 6. |
   | O-RAN 7.2x O-RU | Specify its actual band, carrier bandwidth, duplex, clock and beam/port capabilities. An FR1 O-RU does not become an FR2 one by editing an OAI reference. Follow §6.16 and the OAI tutorial for vendor-specific integration. |

   When buying a phone or choosing a lab handset, check the exact model and region's supported NR bands and **SA (Standalone)** combinations, where 5G uses a 5G core without a 4G anchor. A band menu by itself does not prove SA support. Apply the same local spectrum requirements to every band and site. The band and power you transmit at must be authorised for your site by your national regulator. Get that in writing first.

**Check.** Before assigning a site to a real carrier, require the Chapter 5 grid/raster evidence, a recorded supported UE and radio combination, a receiver-input calculation from §11.4 and a dedicated test SIM for each live UE. For rfsim, require a per-site ID list and a matched configuration pair. For the conducted pass, require the RF path worksheet and isolation evidence. For the OTA pass, require the local survey and authorisation. The shared identity and core destinations match in all three passes.

**If it goes wrong.** A site registering can make another disappear when it reuses an active gNB ID. Stop the test copy, look up both identities in the registry, and correct its test identity before reconnecting. If two nearby cells on the same channel have many failed random-access attempts, isolate one in rfsim, then on the bench. Work through the UL path and the TDD slot timing or FDD RF isolation before interpreting it as a core issue.

> **With an AI agent.** Give the agent the public cell plan and the output of the band helper. Permit local source reads and calculations only.
>
> ```text
> Compare both site plans with OAI nr_bandtable and the Chapter 5 worksheets. Show the identity collision check, raster arithmetic, and how PRACH and slot settings differ. Show which duplex, band and hardware claims still need testing. Return those checks before I start a modem.
> ```

## 11.2 Make one outbound-only backhaul work

**What we are doing.** A **hub-and-spoke** network gives each site an encrypted link to a common hub. **WireGuard** is the protocol and Linux virtual network interface that carries an IP packet inside an authenticated **UDP (User Datagram Protocol)** datagram. A **peer** is a WireGuard endpoint identified by its public key. **NAT (Network Address Translation)** rewrites addresses or ports at a network edge. A site behind NAT can initiate outbound WireGuard traffic to the hub. It needs neither an inbound port mapping nor a permanently reserved underlay address. The **underlay** is the ordinary network that carries the tunnel packets. At least one hub endpoint has to be reachable, either on a lab network or at an approved public ingress.

**Why.** N2 uses **SCTP (Stream Control Transmission Protocol)**, a message-oriented transport used here for **NGAP (Next Generation Application Protocol)**. N3 uses **GTP-U (GPRS Tunnelling Protocol for the user plane)** over UDP. One WireGuard transport gives both paths the same stable site source address without exposing SCTP 38412 or GTP-U 2152 to the public network. A separate return route is necessary if the UPF runs on another node. A private IP is a routing boundary. The services listening on it still need firewall policy.

**Before you start.** First build Chapter 2 §2.12's WireGuard Option A with a lab-specific hub. With the hub on the core server we can start from the same core Service addresses used in Chapter 3. The join site must use a distinct underlay that does not overlap the protected destinations. Use the separate routed service range later in HA. Initialise a **fresh** kit branch/checkout for your own lab's registry. If you already run sites, merge public fields by review and retain all existing peer identities. Never replace a live inventory with an empty one.

![Figure 11-1: Sites reach one core through a WireGuard hub](images/diagrams/ch11-site-backhaul.svg)

*Figure 11-1: A WireGuard hub carries N2 and N3 for multiple sites. The TCP relay is an alternative outer path with the same inner IPs.*

**Steps.**

1. Load the additional chapter defaults after sourcing `lab.env`. Put them there for later terminals. The addresses in the example only describe the isolated lab. On a real outbound-only network change the hub endpoint to the stable reachable address approved for that ingress. Get it from the hub's network administrator. `ip -br -4 addr` on the hub tells you which addresses the host owns. A public address on a NAT gateway may be different.

   ```bash
   # on your workstation, the core server and each RAN host
   : "${HUB_TUNNEL_CIDR:=10.200.0.0/24}" "${MESH_CIDR:=10.202.0.0/24}"
   : "${SERVICE_ROUTED_CIDR:=10.201.0.0/24}" "${HA_POD_CIDR:=10.245.0.0/16}"
   : "${HUB_ENDPOINT_IP:=$CORE_NODE_IP}" "${NETLABS5G_HUB:=$LAB_USER@$CORE_NODE_IP}"
   : "${CH11_RELAY_USER:=$LAB_USER}"
   : "${CH11_SITE_A:=site-a}" "${CH11_SITE_B:=site-b}" "${CH11_NO_RIC_IP:=10.10.0.250}"
   : "${CH11_SIM_A_IMSI:=$SIM3_IMSI}" "${CH11_SIM_B_IMSI:=$SIM2_IMSI}"
   : "${CH11_SIM_B_GNB_ID:=0xe10}" "${CH11_SIM_B_NR_CELL_ID:=921601}"
   : "${CH11_ADMIN_TUNNEL_IP:=$WG_CLIENT_IP}" "${CH11_WORK:=$HOME/ch11}"
   export HUB_TUNNEL_CIDR MESH_CIDR SERVICE_ROUTED_CIDR HA_POD_CIDR HUB_ENDPOINT_IP NETLABS5G_HUB CH11_RELAY_USER
   export CH11_SITE_A CH11_SITE_B CH11_NO_RIC_IP CH11_SIM_A_IMSI CH11_SIM_B_IMSI
   export CH11_SIM_B_GNB_ID CH11_SIM_B_NR_CELL_ID CH11_ADMIN_TUNNEL_IP CH11_WORK
   install -d -m 700 "$CH11_WORK"
   test -d "$CH11_WORK" && printf 'PASS: chapter work directory exists\n'
   ```

   You should see:

   ```text
   PASS: chapter work directory exists
   ```

   Keep the second simulated subscription reserved and take its physical test SIM offline for that rehearsal. In the HA variant the kit's calculators currently assume the default hub, mesh and routed service ranges. Declaring a different value in the chapter does not change those constants. The fixed ranges are visible in `core/hub/topology.py` and `ran/site/hub_watchdog.py`. The mesh is for cluster nodes only. The pod network carries workloads. The service network named by `SERVICE_CIDR` is Kubernetes' internal service range. The **routed service range** instead holds stable externally consumed addresses for the AMF, UPFs and services such as monitoring. Check every pair for overlap, including both ends' underlays and the UE pools. **CIDR (Classless Inter-Domain Routing)** writes an address range as an address and prefix length. A `/32` is one IPv4 address. You can leave the workstation on the core LAN and use its tunnel address as the source only if it has a real, independently authorised tunnel peer with that address. Never enrol a site on top of the workstation's peer key.

2. Seed the fresh registry and review it before installation. **JSON (JavaScript Object Notation)** is the structured text used by the registry. It holds public peer identities and routing decisions, not private key material. `ch11-profile.py registry` fills core addresses, identities, ranges and a loopback relay profile from the lab variables. Empty `sites`, `nodes` and `clients` avoid inheriting another lab's peers. The initial empty public fields are filled by collecting public identities from their owners.

   ```bash
   # on your workstation, in a fresh lab clone
   cd "$KIT" || exit 1
   python3 book/tools/ch11-profile.py registry > "$CH11_WORK/registry.json" &&
     python3 -m json.tool "$CH11_WORK/registry.json" >/dev/null &&
     printf 'PASS: candidate registry parses\n'
   ```

   You should see:

   ```text
   PASS: candidate registry parses
   ```

   Review the candidate against the empty registry supplied in the kit. It should have your core's tunnel IP and endpoint and no enrolled peers. Preserve or explicitly inventory any Chapter 2 peer that is already in use. Test the hub's address and listening port first. Then install the candidate and configure the existing interface. `hub-setup` assumes `wg0` on the single legacy hub.

   ```bash
   # on your workstation, after reviewing the public-only registry replacement
   install -m 644 "$CH11_WORK/registry.json" "$KIT/sites/registry.json"
   cd "$KIT" || exit 1
   python3 core/site-admin.py hub-setup
   python3 core/site-admin.py list
   ```

   You should see:

   ```text
   registry updated: sites/registry.json
   ```

   This is the prefix of the registry update line. In `core/site-admin.py`, `hub()` copies `core/hub/wg-hub.sh` and runs it over SSH with a terminal so the human can answer sudo. `hub("setup")` returns `SERVER_PUBKEY`. The client stores only that public key in `core.wg_server_pubkey`. The hub script takes a lock, takes a backup before file edits, enables IPv4 forwarding and persists the tunnel-facing forwarding hook. Its site-to-site rule is `-i "$IF" -o "$IF" -j ACCEPT` in the FORWARD chain. That allows explicitly authorised spoke-to-spoke routing, so retain separate restrictions for administrative accounts. `save()` writes a temporary JSON file and uses `os.replace()` to exchange it atomically. The follow-up cluster sync is best effort. With a separate hub and API host, render the ConfigMap with `cloud/monitoring/sync-sites.py` and apply it through the verified cluster context. `core/site-sync.sh` instead updates a remote Git checkout.

   When the core and hub are on separate hosts on a LAN, the return path on the worker must route the spoke CIDR via the hub. Read `cloud/k8s-base/worker-route.sh` before using it. It defaults to the historical topology. A manual equivalent for the live route with the lab variables is:

   ```bash
   # on the core worker whose next hop to the tunnel is the core server
   sudo ip route replace "$HUB_TUNNEL_CIDR" via "$CORE_NODE_IP"
   ip route show "$HUB_TUNNEL_CIDR"
   ```

   You should see:

   ```text
   10.200.0.0/24 via 10.10.0.11
   ```

   The route line may end with the device. Persist that route using the worker's network manager or the reviewed worker helper. Skip this route on a worker that is itself the hub. A loop toward the hub on the hub would break return traffic. The same reasoning holds if a service replies from a pod address after forwarding. At the site, **AllowedIPs** selects the outgoing peer and filters incoming decrypted sources. At the hub each peer gets one exact site `/32`. Avoid overlapping site routes, core service destinations, pod source ranges and local addresses. If a broad LAN route overlaps, you may enrol with narrower reachable destinations. A `/32` inside the site's actual local subnet still overlaps, and enrolment will refuse it. Renumber the underlay or use a distinct routed core service range. Do not route all internet traffic through the site tunnel to mask a collision.

3. Advance in mode order. **Simulated:** approve a quiet AMF window, and prove the ordinary WireGuard and SCTP path in §11.3 before using an enrolled rfsim gNB and UE. On the lab's FDD example both N2 and N3 bind the same tunnel address even though the RF directions have different frequencies. On the TDD example the bind is identical and only the waveform is time-shared. **Cabled:** repeat the same route gates from the conducted site, then prove a PDU session after calibration. A **PDU session (Protocol Data Unit session)** assigns the UE a packet path and possibly an IP address. **OTA:** repeat from the actual host and authorised LAN, then prove both directions of N3 with the UE. A 7.2x site uses exactly this backhaul beyond the gNB. Keep its timing and fronthaul interfaces separate and follow §6.16.

**Check.** Keep the single hub and its own console session available. Verify the hardware-independent paths, including both directions, before using any handset power changes to diagnose them.

```bash
# on the hub
sudo wg show wg0 latest-handshakes | awk '{print "peer handshake timestamp:", $2}'
sysctl net.ipv4.ip_forward
```

You should see:

```text
net.ipv4.ip_forward = 1
```

Require a recent nonzero handshake for each enrolled site after it sends traffic. WireGuard defaults to the most specific matching prefix when selecting a peer. A public key installed on the wrong interface or bound to the wrong `/32` is a fail even if the interface shows up.

**If it goes wrong.** Appendix B lists uplink-only symptoms and checks under fault T4. Check the downlink source against the site's AllowedIPs, then the worker route (T5). For large payloads failing while small packets pass (T6), test **MTU (Maximum Transmission Unit)**, the largest packet size the path carries without fragmentation in this test. The tunnel example used a 1340-byte UE MTU with a 1420-byte WireGuard interface. Carry the visible value through both session configuration and a non-fragmenting test. The LAN book default is 1400. Treat path overhead and measured success as separate gates.

> **With an AI agent.** Give your workstation agent the public address plan, routes and redacted handshake timestamps. Permit read-only checks plus creation of a candidate diff.
>
> ```text
> Trace N2 and downlink N3 separately for both sites. Show peer selection and the expected return source, every CIDR overlap, and the exact probe for each path. Use only the public registry fields. Do not infer a live handshake from an enabled service.
> ```

## 11.3 Prepare, allocate, enrol and publish the site

**What we are doing.** **Enrolment** installs the site's stable identity and hub public information. A **public key** identifies the tunnel endpoint to another machine. Its corresponding private key proves ownership and stays on its host. An **enrolment token** in this kit is a prefixed Base64 representation of fields the site needs. **Base64** is a way of writing bytes using text characters. The token is neither encrypted nor signed. Pass it through a trusted administrative channel so another sender cannot substitute their hub endpoint or key.

**Why.** The central allocation avoids duplicate gNB and tunnel identities. The readiness tests distinguish a path failure from a configuration failure. Once, a remote site updated its checkout and still had no `netlabs5g-site bladerf` command. The admin's branch was 13 commits ahead of the shared branch. The remote command depended on code that had never been pushed.

**Before you start.** Have a reserved address, a supported host and Chapter 2's key-only access to the hub. Check for attached UEs and get the core operator's agreement before joining a gNB even during simulation. Keep a console on the new site during any tunnel restart. Set `CH11_SITE_NAME` to the site being installed. The second site uses the same procedure with its own key and name.

**Steps.**

1. Prepare the site beginning with no connected radio. The commands below choose the Chapter 4 native build. If you install the portable bundle, verify the companion SHA-256 file **before** passing `--bundle`. **SHA-256** is a cryptographic digest used here to check that bytes match a reviewed artefact. The `prepare` download branch verifies its downloaded checksum; the supplied-file branch calls `install_bundle` without the same checksum gate. `--source` builds the bundle using Docker, a container runtime. Copy the release artefacts and expected digest through a trusted channel.

   ```bash
   # on the first RAN host; on the second set CH11_SITE_NAME to "$CH11_SITE_B"
   : "${CH11_SITE_NAME:=$CH11_SITE_A}"
   export CH11_SITE_NAME
   cd "$KIT" || exit 1
   test -x "$OAI_BUILD/nr-softmodem" &&
     sudo ran/site/bootstrap.sh prepare --site "$CH11_SITE_NAME"        --oai-build "$OAI_BUILD" --no-bladerf-flash
   ```

   You should see:

   ```text
   installed: 5g-up, 5g-down, netlabs5g-site (this script)
   PREPARED. This site's tunnel public key (not secret - send it to the network admin):
   ```

   These are message fragments; retain the public key privately. The local flow of `prepare()` in `ran/site/bootstrap.sh` is:

   - `. /etc/os-release`, `uname -m`, `ldd --version` and `grep -qw avx2 /proc/cpuinfo` gate the package family, binary architecture, glibc floor and CPU feature, in order. A thread count below four is a warning.
   - `groupadd -f plugdev; groupadd -r -f wireshark` creates access groups before configuring the capture package. `dpkg --configure -a` tries to finish a previous interrupted package operation. `apt-get` installs the network, capture and runtime dependencies. The normal caller is added to those groups. Start a new login to receive them.
   - `modprobe sctp` loads the N2 kernel transport. The `sctp` line in `/etc/modules-load.d/netlabs5g-sctp.conf` repeats this at boot. The native path checks for an executable. The bundle path stages an archive under `/opt/netlabs5g/oai.new`, checks the expected build and library directories, installs it to `/opt/netlabs5g/oai`, checks dynamic libraries with `ldd` and installs the bundled bladeRF tools/device rules. `--no-bladerf-flash` selects the status path. Leave the hardware disconnected for simulation.
   - The exact key operations are `(umask 077; wg genkey > "$KEY")` if the key is missing, then `wg pubkey < "$KEY" > "/etc/wireguard/$WG_IF.pub"`. The restrictive creation mask applies before generating the private key. The public file can be read and verified locally. Reusing the private file after a retry preserves the peer identity.
   - `/etc/netlabs5g/local.env` records `REPO`, `OAI_BUILD` and `GNB_SERIALS`. The final three links in `/usr/local/bin` refer to the checkout's startup, shutdown and management scripts. Update the checkout only through a reviewed distribution step because a root service uses code reachable through those links.

   **Simulated:** stop here with radios disconnected, then run the enrolment gate. **Cabled:** after the simulated gate, prepare the physical radio as in §§6.3–6.6 with the matched driver, firmware and fixture. The installer can invoke `ran/bladerf/provision.py` by default, so keep the explicit no-flash option until a human approves programming. **OTA:** repeat the host and radio readiness checks at the actual site after its survey. For a 7.2x site, complete §6.16 instead of USB firmware preparation. In both physical modes use the site's supported FDD pair or its TDD switch timing. Enrolment values do not choose the timing.

2. Add the public identity on the admin machine. The key prompt expects only the content of `/etc/wireguard/netlabs5g.pub` collected from the site. Verify its origin with that operator. The legacy single-hub path is shown first. If two legacy hubs are active, `add` refuses the live incremental operation. Use `add --offline`, then the topology plan and both hub reconciliations in §11.6. Offline allocation only checks the registry, so account for all live addresses first.

   ```bash
   # on your workstation; select the same site name used at prepare
   cd "$KIT" || exit 1
   : "${CH11_SITE_NAME:=$CH11_SITE_A}"
   read -r -p 'Verified site WireGuard public key: ' CH11_SITE_PUBLIC_KEY
   python3 core/site-admin.py add "$CH11_SITE_NAME" "$CH11_SITE_PUBLIC_KEY"
   python3 core/site-admin.py list
   ```

   You should see:

   ```text
   === ENROLLMENT TOKEN for site-a ===
   ```

   Check that the row is unique and that the AMF in the token belongs to this lab. The important lines in `core/site-admin.py` are `gnb_id = max((int(s["gnb_id"], 16) for s in sites), default=0) + 1` and `"nr_cellid": (gnb_id << 8) | 1`. The first grows from the largest existing ID; an empty registry begins at 1. The second places local cell 1 in the low eight bits. The default PCI is the first unused integer. An explicit duplicate yields a warning; review even if the tool permits it. `candidate_ips()` excludes addresses in the registry and sends candidates from `.2–.99` to `wg-hub.sh`. The live hub checks existing assignments before picking one, adds the peer with `wg set` and keeps the peer in the boot configuration. A duplicate name/key exits before adding a second gNB. Use `token` to reprint an existing station's token. `--tac` changes the cell's tracking area, so ensure it is served by the AMF before NG Setup. `--dl-mhz` affects the kit's n1 template calculation only.

   If the hub step succeeded and the registry update failed, inspect the hub peer and recover the exact mapping before retrying. A new allocation would split the live and durable records. A generated legacy token also carries older monitoring endpoints. Before transfer, rewrite just those fields from the lab defaults:

   ```bash
   # on your workstation
   set -o pipefail
   python3 "$KIT/core/site-admin.py" token "$CH11_SITE_NAME" |
     python3 "$KIT/book/tools/ch11-profile.py" token > "$CH11_WORK/$CH11_SITE_NAME.token"
   test -s "$CH11_WORK/$CH11_SITE_NAME.token" && printf 'PASS: book-addressed enrollment token exists\n'
   ```

   You should see:

   ```text
   PASS: book-addressed enrollment token exists
   ```

   The helper checks the token's character set and that its AMF matches `AMF_N2_IP`. It leaves the site identity and WireGuard endpoint alone. It supplies `RIC_IP`, `NETLABS5G_OPS`, `LOKI_URL` and `PROBE_CORE_LAN` using the selected lab services and tunnel hub. The kit also embeds its own historical AllowedIPs; override that field at enrolment with the confirmed lab routes. Store or transfer this token through the admin channel. Avoid putting the public keys or token payload into evidence.

3. Distribute the revision **before sending remote-site commands**. A **commit** records a reviewed set of file changes in Git. A **push** sends that revision to the central repository. The operator checks `git status -sb`, reviews the complete diff and staged files, commits the registry and any scripts/release-pin changes, and pushes to the lab's approved private remote. This order matters even when another machine could run a command against a copied token. A **fast-forward** moves the branch pointer to a descendant commit without creating a merge commit. Confirm that the site can fast-forward to the exact published revision. A root service will execute the site's checkout, so protect and review the branch. Exclude SIM material, private keys and capture files from the staged diff.

   ```bash
   # on your workstation, after the operator has committed and pushed the approved revision
   git -C "$KIT" fetch origin
   test "$(git -C "$KIT" rev-parse HEAD)" = "$(git -C "$KIT" rev-parse '@{upstream}')" &&
     git -C "$KIT" rev-parse HEAD
   ```

   You should see:

   ```text
   the one full Git object ID you will send with the site instructions
   ```

   Require the current branch's upstream on the approved remote to be that published commit. Use the matching branch on the site. If a site checkout is dirty, keep its changes for review rather than forcing the update.

   ```bash
   # on the RAN host, at the console, after your workstation's publication gate
   cd "$KIT" || exit 1
   test -z "$(git status --porcelain)" && git pull --ff-only && git rev-parse HEAD
   ```

   You should see the same full object ID. The output is instance-specific. A failed pull or different ID stops the enrolment.

4. Enrol without autostart. This is the same transport setup for all modes. Use a simulated site first, cabled site next and OTA site last. Use the exact lab routes for this core. In the HA pass use `SERVICE_ROUTED_CIDR` and `HA_POD_CIDR` as described in §11.6.

   ```bash
   # on the RAN host, after copying the lab-addressed token through the admin channel
   read -rs -p 'Enrollment token: ' CH11_TOKEN; printf '\n'
   sudo netlabs5g-site enroll "$CH11_TOKEN"      --allowed-ips "$HUB_TUNNEL_CIDR,$LAB_CIDR,$POD_CIDR"
   unset CH11_TOKEN
   sudo netlabs5g-site status
   ```

   You should see:

   ```text
   checking the path to the core
   hub 10.200.0.1 answers
   AMF 10.10.0.241 SCTP ok
   ```

   The hub and AMF lines are the expected status fragments for the lab defaults. Status may also show the public key and radio serial; keep the raw terminal private. Inside `enroll()`, `base64 -d` recovers the field file into a temporary file. `grep -Evq '^[A-Z][A-Z0-9_]*=[A-Za-z0-9.:/+=,_-]*$'` rejects shell metacharacters before sourcing it. The next loop checks required variables are present. The Python overlap test examines every attached IPv4 network except loopback and the current site interface. Review the saved routes too. `Address = $WG_CLIENT_IP/24` gives the interface its lab address. `PostUp = wg set %i private-key $KEY` reads the existing key locally after interface creation. The INPUT hook accepts from the authenticated tunnel, with an inverse `PostDown` deletion. The peer block sets the hub's key and endpoint, installs the chosen AllowedIPs and sends a keepalive every 25 seconds to refresh NAT state. `systemctl enable` makes this persistent. `restart` puts it live. The script saves identity and interfaces in `/etc/netlabs5g/site.env`, renders the gNB, probes the hub, binds a Python SCTP socket to the site IP, then tests AMF 38412. The raw socket closes without sending NGAP. A warning on SCTP is nonfatal to enrolment, so rely on the gate above.

   In `ran/site/render-gnb-conf.sh` look for `export $(python3 "$HERE/nr-arfcn.py" "$DL_MHZ")`. The n1 helper snaps the requested centre to the sync raster and computes SSB and point A for 52 PRB at 15 kHz. The renderer preserves MNC length separately from its numeric value, turns the SD into hex-derived decimal, then uses strict template substitution. In `ran/site/gnb-site.conf.tmpl`, `gNB_ID`, `nr_cellid` and `physCellId` come from enrolment. `GNB_IPV4_ADDRESS_FOR_NG_AMF` and `GNB_IPV4_ADDRESS_FOR_NGU` both use the tunnel IP. `GNB_PORT_FOR_S1U = 2152` sets the user-plane UDP port. `dl_frequencyBand = 1`, `ul_frequencyBand = 1`, `bands = [1]` and PRACH index 98 are n1-specific. The kit renderer has no TDD input. For n78 or a different FDD/TDD band, select and adapt a complete reference as in §11.4 before starting the cell.

5. Enable remote access once the site works at its console. **SSH (Secure Shell)** authenticates an admin and encrypts the terminal. Carry the normal admin account's verified public key to the site. Run this at the site console and keep it open until the new SSH path works.

   ```bash
   # on the RAN host as the normal admin user
   read -r -p 'Verified admin SSH public key: ' CH11_ADMIN_SSH_KEY
   sudo netlabs5g-site admin-ssh "$CH11_ADMIN_SSH_KEY" --from "$CH11_ADMIN_TUNNEL_IP"
   unset CH11_ADMIN_SSH_KEY
   ```

   You should see the status line beginning `SSH on: from`, followed by the authorised tunnel address. `admin_ssh()` appends only a missing key, sets the user's directory/file modes, writes `/etc/ssh/sshd_config.d/10-netlabs5g.conf` with the following four effective lines and tests the syntax with `sshd -t` before restarting. If the check fails it restores the previous configuration text.

   ```bash
   # on the RAN host; show the intended change, with the lab admin and tunnel source substituted
   printf '%s\n' 'PasswordAuthentication no' 'KbdInteractiveAuthentication no' 'PermitRootLogin no' \
     "AllowUsers $LAB_USER@$CH11_ADMIN_TUNNEL_IP"
   ```

   The first two lines remove password and interactive mechanisms. The third excludes remote root login. The fourth constrains the account and source. The default admin tunnel source is `WG_CLIENT_IP` from §2.12. Give the workstation its own real route and peer at that address. For the command below, get the target from `site-admin.py list` and verify the site's SSH host fingerprint at its console before trusting it. Use the same test first with the simulated site, then with the cabled site, then from the authorised field site. Take the console path for commands that change the tunnel itself.

   ```bash
   # on your workstation, using the authorised tunnel
   read -r -p 'Site tunnel IPv4 address from the registry: ' CH11_SITE_IP
   ssh -o BatchMode=yes "$LAB_USER@$CH11_SITE_IP" 'id -un'
   ```

   You should see:

   ```text
   labuser
   ```

   Verify the result equals `LAB_USER`. A second terminal over the tunnel is the gate. SSH access still requires the operator to authorise sudo when a deployment changes the site. Scope access to port 22 and the admin peer. If a change requires dropping the only link, use the console.

**Check.** Record the published Git revision, site name, unique tunnel IP/ID/NCI/PCI, first recent handshake and `SCTP ok` for each site before trying a UE. If enrolment returns success after a warning, repair the warning before moving on. The common gate stays the same for FDD and TDD. The next section proves the corresponding physical-layer route all the way to the UE.

**If it goes wrong.** If `no answer from the hub` appears, confirm the public key and the peer's route before diagnosing the AMF. A local subnet overlap usually needs a distinct lab range. If the site's outbound UDP path fails after those gates, the installation may have written the tunnel and identity before exiting. Continue at the console with §11.5. If the alias resolves to an address that cannot reach the site, use the known tunnel IP and source restriction first. The kit's `remove` revokes the peer in the legacy case. Offline removal requires explicitly removing the authorised key at **both** hubs and reconciling them. Stop the gNB and confirm the correct site's identity before revoking anything.

> **With an AI agent.** Give it the public field names, working branch and redacted status. Permit only a local candidate and read-only checks in the approved time window.
>
> ```text
> Compare the installed site command revision, branch upstream and the registry allocation. Show the site's non-secret IDs, route and SCTP gate. Do not collect token payloads, private keys or passwords. I will run enrollment at the console and approve any change to peers.
> ```

## 11.4 Bring up two cells, verify traffic and calls, and operate them

**What we are doing.** Use the same registration and packet gates on two independently enrolled cells. An **RRC (Radio Resource Control)** connection is the radio signalling relationship between UE and gNB. **NG Setup** is the initial application-level arrangement between gNB and AMF. The UE then registers and establishes its PDU session. **IMS (IP Multimedia Subsystem)** is the service network for calls and messages. **VoNR (Voice over New Radio)** and **ViNR (Video over New Radio)** use IMS over the 5G packet path. **SIP (Session Initiation Protocol)** sets up the session. **RTP (Real-time Transport Protocol)** carries media. **Xn** is a gNB-to-gNB interface for work such as connected-mode handover, which moves a live UE connection to another cell.

**Why.** A scheduler that prints frame numbers is proof of local processing, and an NG Setup response is proof of control-plane communication. Only a subscriber packet exchange proves both directions of the UE path. A cross-site call normally takes two legs through the core: UE A → gNB A → site A tunnel → IMS UPF → media relay → IMS UPF → site B tunnel → gNB B → UE B. The **P-CSCF (Proxy Call Session Control Function)** is the UE's IMS-facing SIP proxy. **RTPEngine** is its media relay. The **S-CSCF (Serving Call Session Control Function)** manages SIP registration and routing. **N5** is the application-to-policy interface. Chapter 9 shows how IMS uses it to request media flows on both legs. The call uses two backhaul legs. It does not require Xn. Idle reselection is a phone choosing another already advertised cell while idle. Same PLMN/TAC makes the registration-area configuration consistent. Actual reselection still depends on viable signals and broadcast settings. A phone call at two stationary sites is no evidence of connected handover.

**Before you start.** Require both site transport gates and distinct subscriber identities. For core-only acceptance use the Chapter 3 UERANSIM chart on its reserved PLMN. Keep the two OAI rfsim experiments separate by host; scope each UE's TCP 4043 connection to its own gNB. Avoid exposing that listener to other stations. For mature stations use an agreed maintenance window. Preserve the existing config and log before replacing a renderer output.

**Steps.**

1. **Simulated.** Run the separate portable acceptance on each enrolled host before starting a test UE. For the single-host Docker network mode, use a native Linux Docker engine. `--network host` shares the site's kernel routing table; the Windows/macOS desktop virtual machine is a different path. Ask the core operator to reserve the bundle test IDs, `0xef0` through `0xef5`, and verify that no other host is running this test. Assign `OAI_BUNDLE` to the verified file staged by Chapter 4. Reserve a fresh output directory for each site because the test writes `test-distro-0.log` beside the bundle.

   ```bash
   # on the stopped and enrolled RAN host; live-AMF quiet window already agreed
   ip -4 route get "$AMF_N2_IP"
   test "$(ip -4 route get "$AMF_N2_IP" | awk '{for (i=1;i<NF;i++) if ($i=="dev") print $(i+1)}')" = netlabs5g &&
     bash "$KIT/book/tools/ch11-portable.sh" --live-amf-ok ubuntu:24.04
   ```

   You should see:

   ```text
   === ubuntu:24.04
   RESULT PASS: NG Setup, scheduler, >=180 s alive with unreachable RIC, no UEs
   ```

   **RIC (RAN Intelligent Controller)** here is Chapter 10's optional near-real-time controller. Its **E2** interface carries radio data and control messages. Reserve `CH11_NO_RIC_IP` as a reachable-route address with no listening RIC for the unavailable-RIC check. The chapter wrapper copies the stock scripts and n1 template into a temporary tree. It replaces the two legacy endpoint literals only in `test-in-container.sh`, after checking each occurrence count and reading lab addresses. It runs `ran/oai/portable/test-distros.sh` with `--docker` and the explicit live-AMF flag. `test-distros.sh` checks that the bundle has exactly one matching SHA-256 row. The inner test reads the site source from `ip -4 route get`. `GNB_ID=$((0xef0 + INDEX))`, `NR_CELLID=$(((0xef0 + INDEX) * 256 + 1))` and `PCI=$((900 + INDEX))` allocate an identity **per image in one run**. Its `nr-softmodem` command uses `--rfsim --rfsimulator.[0].serveraddr server` and explicitly waits for `Received NGSetupResponse`. After NG Setup it checks the process for another 180 seconds and demands scheduler evidence with `Frame.Slot`. The default six-image matrix is sequential. The cluster Job mode can exercise additional RIC behaviour; the site run tests the **site** path in Docker mode. Neither run starts a UE. Reusing its indexes simultaneously at another site would collide.

   > **Not verified in our lab:** Repeat the portable Docker wrapper on both enrolled sites. The recorded six-image run used the original endpoint addresses.

   Now prepare a distinct simulated identity and waveform per site. The first site uses the compliant FDD n1 tuple if it selects the default plan; the second can use the n78 TDD reference. For an arbitrary band set `CH11_REFERENCE` to your complete, checked candidate from Chapters 5–6. The lab selector below permits an explicit reference to take precedence. The adapter will not derive a new TDD configuration from an n1 frequency override.

   ```bash
   # on each RAN host, for local OAI source and simulator build
   set -a; . /etc/netlabs5g/site.env; set +a
   GNB_CONF="$CH11_WORK/$SITE_NAME-rfsim.conf"
   CH11_N1_ARGS=()
   if [ "$SITE_NAME" = "$CH11_SITE_B" ]; then
     export RFSIM_GNB_ID="$CH11_SIM_B_GNB_ID" RFSIM_NR_CELL_ID="$CH11_SIM_B_NR_CELL_ID"
     : "${CH11_REFERENCE:=$OAI_DIR/targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band78.fr1.106PRB.pci0.rfsim.conf}"
   else
     if [ -z "${CH11_REFERENCE:-}" ]; then
       CH11_REFERENCE=/etc/netlabs5g/gnb.conf
       CH11_N1_ARGS=(--compliant-n1)
     fi
   fi
   python3 "$KIT/book/tools/ch11-profile.py" radio rfsim "$CH11_REFERENCE" "${CH11_N1_ARGS[@]}" > "$GNB_CONF" &&
     test -s "$GNB_CONF" && printf 'PASS: simulated site config written\n'
   ```

   You should see:

   ```text
   PASS: simulated site config written
   ```

   The adapter takes the site's PLMN/TAC/slice, AMF address and N2/N3 source from enrolment. It inserts the selected simulation IDs and allocated PCI. For the default FDD path it changes SSB and points A from 432970/432034/394034 to 432990/432024/394024. The old position centred the grid on the SSB. In the replacement the centre moves to the channel raster, and the SSB moves to a compatible synchronisation-grid point. The FDD UL remains 190 MHz lower. For the n78 path the verified reference supplies the 106-PRB 30 kHz grid, TDD pattern and unpaired random-access index as a unit. Read §6.14 for the fields and the 5 ms example. The Chapter 6 adapter uses list form `rfsimulator = ({ ... });` with port 4043. It removes `fhi_72` and builds a local radio-unit block when the input was a 7.2x config. It also removes optional E2, which Chapter 10 can add deliberately. A rfsim twin proves the model independently of USB or a fronthaul clock.

   ```bash
   # on each RAN host; separate terminal for each simulated gNB
   . /etc/netlabs5g/site.env
   cd "$CH11_WORK" || exit 1
   test -s "$CH11_WORK/$SITE_NAME-rfsim.conf" &&
     sudo "$OAI_BUILD/nr-softmodem" -O "$CH11_WORK/$SITE_NAME-rfsim.conf"        --rfsim '--rfsimulator.[0].serveraddr' server \
       > "$CH11_WORK/$SITE_NAME-gnb.log" 2>&1
   ```

   In a second terminal read `grep -aE 'Received NGSetupResponse|Command line parameters for OAI UE:' "$CH11_WORK/$SITE_NAME-gnb.log"` after loading the site name. You should see both literal markers in that run. OAI's `config_common()` in `openair2/LAYER2/NR_MAC_gNB/config.c`, around the `carr_ul` and `prb_offset` calculations at lines 735–760, derives carrier centres from its configuration and prints the exact UE arguments. It emits `--CO` (UL offset in Hz) when the DL and UL frequencies differ; the TDD branch omits it, leaving zero. It obtains `--ssb` from `12 * prb_offset + sc_offset`. The gNB log is the authority for this build. The compliant n1 tuple reached RRCSetup in loopback with `--ssb 202`. The n78 reference reached it with `-C 3619200000 --ssb 516`. The n257 66-PRB loopback reached it with `-C 27975360000 --numerology 3 --ssb 48`. The n77 twin from the VVDN 7.2x config reached it with `-C 4049760000 --ssb 516`. Those loopback results are waveform evidence. The two remote-site simultaneous attachment and drill traffic require their own evidence.

   > **Not verified in our lab:** Run two rfsim UEs simultaneously and retain the session and packet results for both sites using your tunnel and identity plan.

   Prepare the UE in a **writable working directory** because OAI writes `nrL1_UE_stats-0.log` there. Use Chapter 7 §7.4 for the software subscriber file and §7.9's audited UE flags. Here is the minimal internet-session file for the lab's public test subscription. Do not log or reuse actual private SIM materials. Select the first site's SIM3 or the second site's reserved SIM2. Use the flags exactly as displayed by that site's current gNB and review them before entering them at the prompt. No shell evaluation is required.

   ```bash
   # on each RAN host running its own simulated UE; use a newly allocated test subscription if changing sites
   . /etc/netlabs5g/site.env
   CH11_SIM_IMSI=$CH11_SIM_A_IMSI
   [ "$SITE_NAME" != "$CH11_SITE_B" ] || CH11_SIM_IMSI=$CH11_SIM_B_IMSI
   install -d -m 700 "$CH11_WORK/$SITE_NAME-ue"
   cd "$CH11_WORK/$SITE_NAME-ue" || exit 1
   umask 077
   UE_CONF="$PWD/ue.conf"
   cat > "$UE_CONF" <<EOF_UE
uicc0 = {
  imsi = "$CH11_SIM_IMSI";
  key = "$SIM_K";
  opc = "$SIM_OPC";
  amf = "$SIM_AMF";
  pdu_sessions = ({ id = 1; type = "IPv4"; dnn = "$DNN_INTERNET";
    nssai_sst = $SST; nssai_sd = 0x$SD; });
};
EOF_UE
   flags=$(sed -n 's/.*Command line parameters for OAI UE: //p' "$CH11_WORK/$SITE_NAME-gnb.log" |
     sed $'s/\033\\[[0-9;]*m//g' | tail -1)
   [ -n "$flags" ] || exit 1
   printf '%s\n' "$flags"
   read -r -a UE_FLAGS <<< "$flags"
   sudo "$OAI_BUILD/nr-uesoftmodem" -O "$UE_CONF" "${UE_FLAGS[@]}" \
     --ue-fo-compensation --cont-fo-comp 1 --rfsim '--rfsimulator.[0].serveraddr' 127.0.0.1 \
     > ue.log 2>&1
   ```

   The UICC stanza holds a software identity, authentication fields and one IPv4 session on the authorised slice and DNN. **UICC (Universal Integrated Circuit Card)** is the physical or emulated card that holds subscription data. The final flags tell OAI to compensate for frequency offset, run the simulator and use its local TCP listener. In the next terminal `ip -4 -br addr show oaitun_ue1` should display a live tunnel interface with an address from `INTERNET_POOL`. Require RRC progression, a fresh AMF registration and the packet gate below. A Core-only UERANSIM run can isolate the UPF path, but it cannot establish OAI sample exchange, RRC or commercial IMS.

2. **Cabled.** Conducted testing joins radio ports through 50-ohm **coax (coaxial transmission line)**, with fixed **attenuators**, components that reduce signal power. Never directly join a transmitter and receiver. Measure or calculate both directions. **dBm** is power relative to 1 mW. **dB** is a ratio of powers. The calculation in each direction is:

   ```text
   input (dBm) = maximum enabled TX output (dBm)
                 − fixed attenuators (dB) − cable/filter/coupler losses (dB)

   example DL:  +0 dBm − 60 dB − 2 dB = −62 dBm
   example UL: −10 dBm − 50 dB − 2 dB = −62 dBm
   ```

   Those are arithmetic examples only. Check both minimum and maximum loss across the full selected band. For safety use the minimum possible path loss, the highest possible enabled output, power tolerance and the lowest receiver damage limit specified by its vendor. The workable input must also sit inside the receiver's usable range, well below compression or overload. **Compression** means the receiver no longer responds proportionally to increasing input. Keep both chains protected against accidental maximum-power emission on boot or an opposite-direction transmitter. A TDD same-frequency setup needs a rated splitter/combiner or separate paths with sufficient isolation through the switching transitions. FDD n1 needs a paired DL and UL path and adequate simultaneous leakage rejection. Terminate unused ports with the required impedance. An **RF shield box** reduces leakage from a phone with no coax connector. A coupling antenna inside the box creates an indirect wanted path that must be measured and included in both budgets. Treat enclosure leakage as regulated RF.

   Start with the largest attenuation. Begin low transmit output with the gain calculated for your fixture. Decrease attenuation in known steps with transmitters stopped between physical changes. Observe **RSRP (Reference Signal Received Power)** and **SNR (Signal-to-Noise Ratio)**, and the PRACH response and absence of overload at each step. Stop when the link is stable within the documented receive range. The flags are device settings, not calibrated dBm values. Fill both pairs of `CABLED_*` variables from that worksheet.

   > **Not verified in our lab:** Confirm the protected paths, portable modem timing and packet service at both sites on the first cabled run.

   For an enrolled bladeRF site on the authorised compliant n1 plan, make a candidate and compare it while stopped. In this mode the helper sets the enrolled gNB ID/NCI and uses the selected ordinary radio block. In that file only the n1 SSB and point-A tuple and the applied identity/address values change; inspect the optional E2 removal and add Chapter 10's E2 block back if this run needs it. Use `diff -u` from the original to the candidate. A complete non-n1 reference retains its reviewed waveform fields and radio. Use §6.11, §6.14 and §6.16 for the appropriate direct launch and selectors. For an O-RU, keep both the vendor-specified timing system and the protected RF path at its antenna-side ports or coupler. A conducted method that needs access to an internal antenna port must be supported by the radio.

   ```bash
   # on the stopped RAN host, after approving the grid
   set -a; . /etc/netlabs5g/site.env; set +a
   CH11_CELL_RUN=$(mktemp -d "$CH11_WORK/cabled.XXXXXX")
   cp -- "$GNB_CONF" "$CH11_CELL_RUN/before.conf"
   python3 "$KIT/book/tools/ch11-profile.py" radio radio "$CH11_CELL_RUN/before.conf" --compliant-n1 \
     > "$CH11_CELL_RUN/candidate.conf" || exit 1
   diff -u "$CH11_CELL_RUN/before.conf" "$CH11_CELL_RUN/candidate.conf"
   ```

   You should see the intended SSB, point-A and identity/address changes and the optional E2 removal. `diff` exits 1 on differences. Inspect the complete candidate and use `sudo install -m 644 "$CH11_CELL_RUN/candidate.conf" "$GNB_CONF"` only after accepting the diff. The installed file must compare bit-for-bit with the candidate. The following command opens the physical radio.

   ```bash
   # on the RAN host next to the calibrated n1 bladeRF fixture; operator present
   export TRANSPORT=wireguard
   : "${CABLED_TX_ATT:?fill the conducted downlink budget first}" "${CABLED_RX_GAIN:?fill the conducted uplink budget first}"
   5g-up --serial "$SDR_SERIAL" --tx-att "$CABLED_TX_ATT" \
     --backoff "$TX_BACKOFF_DB" --rxgain "$CABLED_RX_GAIN"
   ```

   You should see the launcher's `on air` and `AMF connected` fragments, even in a shielded setup. That string means the physical driver path is running with NG Setup. It does not measure radiated power. On the UE host use the same frequency and subscriber arguments as derived from this gNB log, drop `--rfsim` and its indexed flag, and use:

   ```bash
   # on the software UE host, in its writable work directory
   : "${CABLED_UE_TX_GAIN:?fill the conducted uplink budget first}" "${CABLED_UE_RX_GAIN:?fill the conducted downlink budget first}"
   case "$SDR_TYPE" in
     bladerf) UE_SDR_ADDRS="${UE_SDR_ADDRS:-*:serial=$UE_SDR_SERIAL}" ;;
     usrp) UE_SDR_ADDRS="${UE_SDR_ADDRS:-serial=$UE_SDR_SERIAL}" ;;
     *) exit 1 ;;
   esac
   sudo "$OAI_BUILD/nr-uesoftmodem" -O "$UE_CONF" "${UE_FLAGS[@]}" \
     --ue-fo-compensation --cont-fo-comp 1 --usrp-args "$UE_SDR_ADDRS" \
     --ue-txgain "$CABLED_UE_TX_GAIN" --ue-rxgain "$CABLED_UE_RX_GAIN"
   ```

   You should see a current UE address on `oaitun_ue1` after registration and the session request. For a handset, use Chapter 8's closed-box procedure and the correct model/band settings. Keep the box closed while the transmitter or phone may be active. If the TDD UE fails only when the real radio is selected, check the RF switching and timing against the selected TDD slots. The lab's bladeRF n78 trial recorded over 17,000 RX overruns. A working simulator TDD run does not resolve that physical fault.

3. **OTA.** Run Chapter 5 §5.6's survey at each site and, for TDD, §5.7.2's duty observation. For authorised antennas use the same flags with `TX_ATT` and `RX_GAIN`; use `UE_TX_ATT` and `UE_RX_GAIN` on the UE. Verify the same registration and packet gates from both sites. For shielded and OTA handsets use separate approved SIMs and repeat the sequence with the right network selection. In O-RAN 7.2x the **O-DU (Open Distributed Unit)** performs the upper radio processing. Its `fhi_72` NIC uses **DPDK (Data Plane Development Kit)** for packet processing. The NIC needs hardware **PTP (Precision Time Protocol)** timestamps; isolated cores limit contention. The **C-plane** carries scheduling control, **U-plane** carries samples, **S-plane** distributes clock synchronisation, and **M-plane** manages the radio. The OAI tutorial `doc/ORAN_FHI7.2_Tutorial.md` requires S-plane sync, describes `ptp4l` and `phc2sys`, and records external grandmaster and boundary-clock testing. A **grandmaster** supplies the reference clock. A **boundary clock** terminates and redistributes timing at a switch. Follow §6.16 for vendor-specific parameters, time windows, PTP and Category A behaviour. Keep the fronthaul local to the site; this backhaul is no substitute.

4. Test end to end in the same order. **Simulated:** from each UE run a bound probe after the session is up. To exercise SIP discovery use Chapter 9 §9.9. Full software IMS requires an independently qualified **AKA (Authentication and Key Agreement)** client with **IPsec (Internet Protocol Security)** support. A SIP challenge probe cannot register, ring or carry media. **Cabled:** from each software UE use the same packet probe or from each shielded handset try data and fresh IMS registration. Place a call across the boxes with SIM1/SIM2. **OTA:** register the test phones at separate authorised sites, and dial the other test number from `SIM1_MSISDN`/ `SIM2_MSISDN`. First test voice, then video and SMS. Confirm receipt audibly or on the device. The FDD/TDD mix changes cell capacity and scheduling delay, while SIP and N3 traversal are the same.

   ```bash
   # on each software UE host in modes 1 and 2, and on the software UE if used in mode 3
   ip -4 -br addr show oaitun_ue1
   ping -n -I oaitun_ue1 -c 5 -W 2 "$INTERNET_GW"
   ```

   You should see a test address in the internet pool and `0% packet loss`. If forwarding to the gateway's local echo is disabled, use the authorised test sink from Chapter 7. Test one larger non-fragmenting payload calculated as `UE_MTU - 28` bytes for IPv4 ping. On the core, count current NGAP associations rather than old log entries:

   ```bash
   # on the core server
   kubectl -n open5gs logs deploy/open5gs-amf --since=10m | grep -F 'Number of gNBs'
   ```

   You should see the latest association-count line reach two when these are the only registered stations. Correlate the two unique gNB IDs, tunnel IPs and UE addresses. The source records successful OTA voice and video calls across two sites, with zero measured loss across six RTP streams. The second station's local pcap was empty, so do not claim complete dual-sided packet capture. A **pcap** is a packet capture file. With a reviewed local N3 capture, the analysis command is:

   ```bash
   # on the RAN host after the just-completed call; keep the capture private
   read -r -p 'Full path to this run’s N2/N3 pcap: ' CH11_N3_CAPTURE
   . /etc/netlabs5g/site.env
   test -s "$CH11_N3_CAPTURE" &&
     RAN_HOST_IP="$WG_CLIENT_IP" python3 "$KIT/book/tools/ch09-media.py" n3rtp "$CH11_N3_CAPTURE" --seconds-back 120
   ```

   You should see output beginning `RTP (well-formed):` with traffic both ways in the chosen capture interval. The helper begins by comparing the outer source with a fixed historical tunnel address. For the book lab, use Chapter 9’s wrapper and give it the tunnel source as `RAN_HOST_IP` and the IMS pool from `IMS_POOL` before using its result. An empty capture proves a capture failure. It cannot certify zero loss.

5. Add supervised autostart and then demonstrate restart. **systemd** manages services and can start them at boot. First run the simulated mode in an enrolled test site with a reviewed simulator config and unique test identity installed at `/etc/netlabs5g/gnb.conf`. Keep a backup. Use `autostart on --rfsim --no-pcap`. The stock renderer's rfsimulator list already sets the gNB to server; the stock launcher passes only `--rfsim` on its simulator branch. For the conducted mode pass `--no-pcap --tx-att "$CABLED_TX_ATT" --backoff "$TX_BACKOFF_DB" --rxgain "$CABLED_RX_GAIN"` with the fixed serial and protected fixture; rehearse without radiating. For OTA, use `--no-pcap --tx-att "$TX_ATT" --backoff "$TX_BACKOFF_DB" --rxgain "$RX_GAIN"` and the authorised physical setup. Turn off autostart and stop the running modem before changing mode. Restore the enrolled physical ID when returning from a simulated candidate. Use Chapter 6's launcher adaptation for other supported SDRs. The 7.2x native process needs a separate reviewed boot sequence for the O-RU, fronthaul NIC and PTP-ready dependencies; the stock bladeRF unit cannot stand in for that sequence.

   ```bash
   # on the simulated enrolled RAN host; initial test with the operator present
   sudo netlabs5g-site autostart on --rfsim --no-pcap
   sudo netlabs5g-site autostart status
   sudo journalctl -u netlabs5g-gnb -n 30 -o cat --no-pager
   ```

   You should see `enabled`, `active`, and a fresh `up (RF simulator)` entry including `AMF connected`. `autostart_setup()` writes `/etc/systemd/system/netlabs5g-gnb.service`. `After` orders it behind network and tunnel, and `Wants` asks systemd to start those dependencies. `ExecStart` calls the launcher as root. `KillSignal=SIGINT` and `KillMode=mixed` let it close the modem and capture processes, with a bounded stop. `Restart=always`, `RestartSec=15` and `StartLimitIntervalSec=0` restart it after failures without a retry ceiling. A tmpfiles policy removes aged captures after 30 days. It masks sleep while unattended, may change supported Dell firmware power recovery and checks NetworkManager's autoconnect and all-users settings. Review those host effects in advance. The launcher retries on process exit, scheduler stall, persistent NG loss or no initial NG Setup. The background service was added after a crash recovery stalled at an interactive sudo prompt. Automatic restart can re-enable a radio; verify shutdown and unit state before changing cables or mode.

6. Upgrade only after the commit-and-push gate and with rollback assets available. Verify the required bundle's matching digest and pin. In `push-upgrade.sh`, the local cleanliness checks and bundled `release=` comparison run before sending any refs. The script is for a portable-bundle site whose `local.env` selects `/opt/netlabs5g/oai/build`. If `prepare --oai-build` selected a native executable, the upgrade does not change that local selection. Use a reviewed native build update or switch the local selection while stopped, then verify it before launching. For a portable-bundle site, the script uses a key-only SSH alias, checks the remote working tree twice, pushes the exact commit to `refs/remotes/laptop/main`, fast-forwards and compares the resulting hash. It then copies the archive to the site and calls `netlabs5g-site upgrade --bundle` with a narrowly scoped sudo rule if the site administrator has explicitly granted it. Avoid an unattended root upgrade from a user-writable checkout unless you control and trust that account and its scripts. An interactive site-console upgrade avoids the temporary sudoers grant.

   ```bash
   # on the simulated RAN host; after the publication and checkout checks, portable-bundle site only
   sudo netlabs5g-site upgrade --bundle "$OAI_BUNDLE"
   sudo netlabs5g-site status
   ```

   You should see `gnb.conf re-rendered from the current template` and the installed build details. `upgrade()` verifies against `ran/oai/portable/SHA256SUMS` for a copied file, installs the executable and libraries, regenerates the n1 config, reinstalls monitoring and restarts the service if enabled. It overwrites manually adapted `gnb.conf`. For an any-band site save its reference and render the replacement explicitly, with autostart disabled during the swap. Confirm that the bundle actually contains the hardware driver needed by that site. For simulated mode, check with the current run's simulator journal and a fresh UE; `push-upgrade.sh` checks `on air` and `netlabs5g_gnb_up == 1`, which excludes rfsim. For conducted mode use the same interactive upgrade first, repeat the approved fixture setup, and use its fresh conducted UE gate. For OTA mode, after site alias and operational approval:

   ```bash
   # on your workstation; OTA enrolled bladeRF site, already on managed autostart
   bash "$KIT/ran/site/push-upgrade.sh" "$CH11_SITE_NAME" "$OAI_BUNDLE"
   ```

   You should see:

   ```text
   verified: service active, fresh on-air journal entry, cells-on-air = 1
   ```

   A conducted bladeRF site using the same stock service can use that push command after its fixture is safely prepared for a restart, but the script's phrase `on air` cannot distinguish a coax load from an antenna. Close the maintenance window only after the UE session and packet probe pass in the chosen mode. Remove the temporary sudo grant.

**Check.** On each site, read the site exporter from the authorised tunnel. An **exporter** exposes metrics in a format that **Prometheus**, the monitoring database and collector, can scrape. In `monitor()`, `ExecStart` gives it the user's captures and the service capture directory. The exporter binds the enrolled address on TCP 9110. A separate **PWS (Public Warning System)** service polls warning content for Chapter 9's compatible cells. The site registry ConfigMap supplies exporter targets and the Ops app's site list. `netlabs5g_build_info` reports build/release identifiers. `netlabs5g_gnb_up` counts physical modem processes with the RF simulator excluded. For 7.2x, add local PTP lock, fronthaul timing misses and link/error counters from §6.16. A process-count gauge gives no evidence that the radio was synchronised. Review NG Setup, a fresh UE packet exchange and site reachability alongside it.

```bash
# on your workstation, through the authorised tunnel
curl -fsS "http://$CH11_SITE_IP:9110/metrics" |
  awk '/^netlabs5g_(build_info|gnb_up)(\{| )/ {print $1, $NF}'
```

You should see `netlabs5g_build_info` with sample value 1. The physical-cell-up sample should be 1 for the running physical example. In simulation an up scrape and fresh NG/PDU evidence take precedence over the OTA-only gauge. Open Grafana by the Chapter 12 lab address, or use the Chapter 12 local port-forward from the cluster for a routed deployment. Select **Cells and backhaul**. For Ops, use the authorised lab service at `OPS_IP` and Chapters 9 and 12's HTTP Basic Authentication. Enter the site's provisioned username and password. Open **Sites** to verify the registered names and compare each tunnel state to the journal. When the app is temporarily unavailable under failure, use the lights-on metrics and read-only CLI gates below.

**If it goes wrong.** A new exporter may be healthy while the rendered targets are stale. Run `python3 "$KIT/core/site-admin.py" sync` where that hub's SSH account can apply to the intended cluster, or use the local cluster sync. Retry the three stages in order: transport, modem and UE. A gNB that restarts with `Device does not operate at max speed` was once on USB 2; verify its USB 3 connection with the Chapter 6 device gate. For a 7.2x radio that registers N2 and never completes radio access, check both directions of the local fronthaul and PTP lock before changing AllowedIPs. If the site is healthy but a phone cannot call, inspect both legs' IMS registration and the Chapter 9 call procedure before investigating handover.

> **With an AI agent.** Give one site-role agent the redacted current log markers, band worksheet and matching build metadata. Give the core-role agent the AMF association and authorised UE results.
>
> ```text
> Trace these two sites from build and NG Setup to a fresh subscriber packet in each direction. Match each OAI UE flag against its own gNB log and annotate the FDD or TDD tuple. Show which site metric excludes rfsim. Do not start or stop a modem or enable boot launch. Return the evidence for each boundary so I can compare it with the probes.
> ```

## 11.5 Recover a site when outbound UDP fails

**What we are doing.** Run WireGuard over an approved outbound SSH/TCP connection if the site cannot send UDP to its hub. A **relay** carries bytes or datagrams between transports. WireGuard still authenticates and encrypts the inner packets. Only the outer transport changes. A **handshake** is the key agreement that lets peers exchange authenticated packets.

**Why.** In the lab, multiple stations lost handshakes together during a temporary UDP egress problem. Some inbound UDP still arrived. It made WireGuard roam back to the broken direct endpoint. Later samples found different policies on wired and wireless networks. One failed external DNS or time probe does not prove UDP is unavailable. Check the exact endpoint and compare more than one approved UDP service. **Head-of-line blocking** means a lost TCP segment must be recovered before later bytes can be delivered. Keep direct UDP when stable and record delay, loss and MTU again after a move.

**Before you start.** Have console access and the expected hub peer identity. The hub must be permitted to accept the outbound site's SSH connection. Verify its public host key at its console and record only the key type and public value in `core.tcp_fallback.host_key` for the cloud hub or the corresponding named hub profile. The SSH account in `tcp_fallback.user` must match where its constrained public-key line is actually installed. The legacy cloud authoriser edits the SSH account's own `authorized_keys` and runs Python over that login. If using a separate forwarding-only account, have the hub administrator install the equivalent restricted line locally for that account. The site installer reads the public registry from its published checkout. For the legacy command shown below, the stock authoriser needs the same ordinary account in `CH11_RELAY_USER` and `NETLABS5G_HUB`. Scope the issued key with the authoriser’s restrictions.

**Steps.**

1. Verify where the fallback is hosted. In the legacy Kubernetes-hosted hub case, `cloud/tunnel-tcp/deploy.sh` unit-tests the controller, creates a ConfigMap containing `udp_over_tcp.py`, and starts one host-network relay from `cloud/tunnel-tcp/relay.yaml`. **Host networking** makes the pod share the host's network namespace. Use its loopback check `ss -Htln 'sport = :51822'`; expected listener is `127.0.0.1:51822`. The manifest couples placement to the legacy hub node. For an independent hub or HA use the host relay described in `docs/16-distributed/05-retire-cloud-cluster.md`. That lets the bridge work through API loss. Run one site relay listener on 51822. Run the mesh listener independently on 51832. The legacy deploy script refuses `PLACEMENT=distributed`. Use the appropriate relay for the actual host.

   For a fresh voter hosting only the site relay, reuse the host-unit template without running the old-cluster migration. Verify 51822 is free and WireGuard is already listening on the selected `WG_PORT`. Use the existing upgrade runbook for a hub that already has a site relay.

   ```bash
   # on the fresh hub, after the relay and account review
   python3 "$KIT/book/tools/ch11-profile.py" relay > "$CH11_WORK/netlabs5g-tcp-relay.service" || exit 1
   sudo install -d -m 755 /usr/local/lib/netlabs5g-relay
   sudo install -m 644 "$KIT/ran/site/udp_over_tcp.py" /usr/local/lib/netlabs5g-relay/udp_over_tcp.py
   sudo systemd-analyze verify "$CH11_WORK/netlabs5g-tcp-relay.service" || exit 1
   sudo install -m 644 "$CH11_WORK/netlabs5g-tcp-relay.service" /etc/systemd/system/netlabs5g-tcp-relay.service
   sudo systemctl daemon-reload
   sudo systemctl enable --now netlabs5g-tcp-relay.service
   ss -Htln 'sport = :51822'
   ```

   You should see a listener on `127.0.0.1:51822`. The helper renders `relay_unit()` from `cloud/tunnel-tcp/retire-cloud.py` with the site relay port and WireGuard port. Its new unit uses `DynamicUser=yes` for an unprivileged service identity, a loopback-only `ExecStart`, restricted filesystem access and automatic restart. This step installs no server key or SSH authorisation. A host with an existing relay pod must first bridge that managed service in its maintenance window, not start a second listener.

2. On a prepared site with a populated tunnel interface, activate the controller. Start in auto for a normal intermittent path. For a deliberate test or an approved TCP-only access network add `--tcp-only`. The command prints the dedicated **SSH client public key** for authorisation. While it is being authorised the service can retry and the site path may pause. The following authoriser commands apply to a legacy hub login where the fallback account uses that same authorised key file. For the local separated hub-account implementation, `core/hub/authorize-campus.sh` takes the site name and a file containing that public key.

   ```bash
   # on the RAN host, locally, with the enrolled tunnel already present
   sudo netlabs5g-site tunnel-tcp on --tcp-only
   ```

   You should see the status line beginning `TCP fallback on (tcp) for netlabs5g:` followed by the public-key handoff. Verify the published script revision before the site runs it.

   ```bash
   # on your workstation, after verifying the relay account and public key
   read -r -p 'Verified relay client public key: ' CH11_RELAY_PUBLIC_KEY
   "$KIT/cloud/tunnel-tcp/authorize.sh" "$CH11_SITE_NAME" "$CH11_RELAY_PUBLIC_KEY"
   "$KIT/cloud/tunnel-tcp/authorize.sh" --apply "$CH11_SITE_NAME" "$CH11_RELAY_PUBLIC_KEY"
   unset CH11_RELAY_PUBLIC_KEY
   ```

   You should see a preview naming relay `127.0.0.1:51822`, then `authorized site-a` for the first site. If the preview names a different SSH account or hub, stop. The key is constrained by `restrict,port-forwarding,permitopen="127.0.0.1:51822",permitlisten="127.0.0.1:1",command="/bin/false"`. This permits a local forward to the relay. It prevents a shell, terminal allocation, agent/X11 forwarding and usable remote forwards. The human keeps a separate SSH login for administration.

3. Follow the actual parcel. `ran/site/udp_over_tcp.py` writes `struct.pack("!H", len(datagram)) + datagram`. The unsigned two-byte value is sent most significant byte first. TCP provides a byte stream, so `Deframer` accumulates split reads and emits complete UDP datagrams. Each hub TCP stream gets its own loopback UDP socket to the real WireGuard listener. Replies to that socket go back through the same stream. The relay drops new packets if a stream is closing or has more than its 2 MiB write-buffer threshold.

   `bootstrap.sh` creates `/etc/netlabs5g/tcp-tunnel.json`, a pinned host key file and a limited systemd service. In `ran/site/tcp_tunnel.py`, `Ssh.command()` supplies `-N -T`, a dedicated identity, strict host key verification and a local `-L` forward. The host port is SSH 22 by default. An outer WireGuard packet goes to site UDP loopback 51821, is framed, reaches hub TCP loopback 51822 through SSH, then goes to hub UDP 51820. The direct peer may roam after receiving an authenticated packet. `Firewall.block()` suppresses packets from the configured direct hub while TCP is in charge to avoid that silent drift. `Controller` checks handshake age and ping. Auto mode probes direct UDP periodically, pauses the relay during a recovery trial, and backs off after a failure. `off` restores the original endpoint and removes the direct-path block. The outer SSH session's health by itself is no proof of WireGuard or N3 recovery.

4. **Simulated:** run the per-site rfsim NG and UE packet gate during the path change. Observe losses and first restored packet. **Cabled:** with the same FDD separate paths or TDD protected switching path as §11.4, repeat without changing gains. **OTA:** repeat with the authorised site and an active test UE. For 7.2x use the Chapter 6 fronthaul gate separately. An uplink stall at a TDD site can also be a slot or RF-switch fault, so correlate the transport timestamps before blaming either layer. In all three modes test the return direction and one near-MTU payload.

**Check.**

```bash
# on the RAN host, locally
sudo netlabs5g-site tunnel-tcp status
sudo netlabs5g-site status
```

You should see `netlabs5g-tunnel-tcp active`, a state with `"transport": "tcp"` in the forced case, a recent handshake and `SCTP ok`. Require the UE packet check again. In auto mode, after the direct path recovers, look for `"transport": "udp"` followed by the same application gate. The site exporter publishes path state, handshake age and switch count. A fallback restarting repeatedly is a different problem from a healthy connection on TCP.

**If it goes wrong.** If the control service is active with a failed SSH forward, check locally that the key was installed for the configured login, the host key is pinned and the loopback relay is listening. If site-sourced packets cannot get back even after a fresh handshake, check AllowedIPs and the worker return route. If the fallback auto-probe temporarily chooses direct UDP during an outage, retain the state and transport timestamps. Use the explicit TCP-only mode for the test rather than cycling the modem.

> **With an AI agent.** Give it sanitised relay state, handshake ages and the latest packet-loss intervals. Allow source reads and read-only logs.
>
> ```text
> Trace the active site-to-hub transport from the running state fields, including the SSH port, loopback relay and direct WireGuard peer. Identify the first failing gate and show which source code owns it. Do not install authorisations or restart any transport. I verify the peer identity and application probes.
> ```

## 11.6 Separate the HA node mesh from the site hubs

**What we are doing.** **Kubernetes** schedules and runs the core software in **pods**, its units of deployment. A **node** is a machine registered with Kubernetes. The **control plane** manages desired cluster state. **etcd** is the replicated database for that state. **Stacked etcd** puts one etcd member beside each Kubernetes API server. The **API (Application Programming Interface)** is the control-plane endpoint that administrators and kubelets use. A **voter** participates in etcd decisions. **Quorum** is the majority required to agree a change. With three voters it is `floor(3/2) + 1 = 2`. Three members survive one lost member. With two remaining members the cluster has no spare vote. Three machines on one supply or uplink still share a failure domain.

**Why.** The radio-site network exposes only selected services. The stable WireGuard node mesh is a separate three-node network for Kubernetes node identities, etcd replication and pod tunnelling. `kubelet` manages pods on its own node. An **HAProxy** instance on each node gives that node a local load-balanced API endpoint at `127.0.0.1:7443`. A **loopback** address belongs to the host itself. Clients on a workstation need an approved management path or must run commands on a node. A **VIP (Virtual IP)** is an IP that can move between hosts. The API design uses the common name `api.netlabs5g.internal` mapped to local loopback instead of a shared floating VIP. The core services still use their own routed stable addresses.

**Before you start.** This is a separate topology from the initial single-hub LAN lab. Prepare a Chapter 2/3 primary with the HA pod CIDR and routed service addresses **before** its cluster is initialised. The live conversion preserves the pod CIDR and verifies the stored cluster identity. It cannot simply change the pod CIDR of a running LAN cluster. For an existing Chapter 2 default installation, schedule a reviewed backup/restore to a separate routed footprint first. Keep both endpoints available for validation and rollback. The rollout tools still key on their repository's role names and mesh IPs. Use the kit-compatible identifiers in these role variables when following that path. They name lab nodes here. Existing lab names require corresponding kit parameterisation before the fixed-name commands can be used. The commands assume Kubernetes 1.30.14 and a clean new gNB node and voter. Do not reset a former cluster before archiving and testing its data and provisioning an independent host relay if its sites still use it.

![Figure 11-2: Three stacked members, local API balancers and two data replicas](images/diagrams/ch11-ha-topology.svg)

*Figure 11-2: Each node's local API balancer reaches the same three stacked members over the node mesh. Longhorn data lives on two nodes.*

**Steps.**

1. Load these defaults and plan the HA lab. Change incoming endpoint addresses to match the host's routable addresses; `ip -br -4 addr` shows local assignments. A voter that sits behind public NAT can have different private LAN and ingress addresses. The on-site hosts must be able to reach its approved SSH ingress. The bench default below places the voter at a separate lab address. The kit calls its on-premises placement profile `campus`.

   ```bash
   # on your workstation, the core server and each HA node
   HA_KIT_NAMES=$(python3 "$KIT/book/tools/ch11-profile.py" names) || exit 1
   read -r HA_KIT_PRIMARY HA_KIT_GNB HA_KIT_VOTER <<< "$HA_KIT_NAMES"
   : "${HA_PRIMARY_NODE:=$HA_KIT_PRIMARY}" "${HA_GNB_NODE:=$HA_KIT_GNB}" "${HA_VOTER_NODE:=$HA_KIT_VOTER}"
   : "${HA_PRIMARY_MESH_IP:=10.202.0.1}" "${HA_GNB_MESH_IP:=10.202.0.2}" "${HA_VOTER_MESH_IP:=10.202.0.3}"
   : "${HA_VOTER_LAN_IP:=10.10.0.13}" "${HA_CONTEXT:=campus}" "${HA_SITE:=myha}"
   : "${HA_KUBECONFIG:=/etc/netlabs5g/ch11-admin.conf}"
   export HA_PRIMARY_NODE HA_GNB_NODE HA_VOTER_NODE HA_PRIMARY_MESH_IP HA_GNB_MESH_IP HA_VOTER_MESH_IP
   export HA_VOTER_LAN_IP HA_CONTEXT HA_KUBECONFIG HA_SITE
   ```

   The helper reads only the role names from the kit’s public HA example. The expected effect is exported node identity and management variables in each shell. `HA_CONTEXT` selects the intended named cluster connection. A **kubeconfig** is the local file defining those connections and authentication. Do not check it into Git. Choose and verify the HA profile when building the primary:

   ```bash
   # on the primary, from the original Chapter 2 LAN lab.env values
   # Set HUB_ENDPOINT_IP to the approved voter ingress first (HA_VOTER_LAN_IP on the bench).
   python3 "$KIT/book/tools/ch11-profile.py" routed > "$CH11_WORK/routed.profile" &&
     bash -n "$CH11_WORK/routed.profile" &&
     printf 'PASS: routed profile generated for %s\n' "$HA_SITE"
   ```

   You should see `PASS: routed profile generated for myha`. The Chapter 2 profile generator expects its MetalLB pool to lie within the LAN, so keep its input values when generating the routed candidate. The Chapter 11 helper reuses that generator for the base, checks all eight networks for overlaps and then replaces the placement and address fields. In the candidate, `CP_NODE_NAME` and `WORKER_NODE_NAME` are both the selected primary for the initial single-node cluster, with its original LAN IP. The candidate sets the HA pod CIDR, `CLUSTER_LOCATION=campus` and `PLACEMENT=campus` for the kit’s initial routed render, and `TRANSPORT=wireguard`. It gives the RAN the selected tunnel address, sets `RAN_CAPTURE_IF=netlabs5g` and budgets `UE_MTU=1340`. It sets the routed MetalLB pool to offsets 240–250 of `SERVICE_ROUTED_CIDR` and the core/monitoring addresses to offsets 241–249. Review these substitutions against the original profile.

   ```bash
   # on the primary after reviewing the candidate; use a new HA_SITE
   cd "$KIT" || exit 1
   test ! -e "$KIT/site/$HA_SITE.env" || exit 1
   install -m 600 "$CH11_WORK/routed.profile" "$KIT/site/$HA_SITE.env"
   bash "$KIT/scripts/render.sh" "$KIT/site/$HA_SITE.env"
   export SITE="$HA_SITE" NETLABS5G_SITE="$KIT/site/$HA_SITE.env"
   ```

   You should see `rendered myha` followed by the output directory and generated paths. Use that selected profile for the Chapter 2/3 commands. The renderer accepts `METALLB_ANNOUNCE=none`. **MetalLB** allocates the stable IP addresses for external Kubernetes Services. With this setting it does not issue the LAN's usual link-layer advertisement. **ARP (Address Resolution Protocol)** would otherwise map the service IP to a LAN interface address. The routed design uses tunnels and **kube-proxy**, Kubernetes' Service forwarding component. Its IPv4 rules in the **iptables** packet filter apply **DNAT (destination network address translation)** in PREROUTING to traffic entering a node and in OUTPUT to traffic sent by a process on the node. A site packet for a service address enters the active hub, uses an eligible cluster node's proxy rules and reaches the ready pod behind the Service. Set `externalTrafficPolicy: Cluster` on the routed services so endpoints on another node are eligible. A route to the IP gives no evidence of SCTP/GTP delivery. On an ordinary LAN client, the unadvertised IP should not respond as a LAN neighbour.

   Use these same HA service variables in fresh site terminals during cutover. Keep the two sets of service values explicit in `lab.env`. To load the HA values temporarily where the render is available, source `"$KIT/rendered/$HA_SITE/env.sh"` after `~/lab.env`. At the separate site transfer the reviewed HA address variables with the published enrolment instructions. In the profile also set the primary's render source to the intended primary placement and initialise one clean control plane under `HA_PRIMARY_NODE` per Chapter 2. Deploy the routed core, IMS and monitoring per Chapters 3/9/12 before the HA conversion. The kit's current-state documentation records these routed service addresses and the distinct `10.245.0.0/16` pod range. Start the first validation without RF. In a real migration a legacy LAN service set and routed set can coexist during testing only if every address, route and selected cluster is unambiguous. Promote sites one at a time.

2. Build the node mesh. The helper adds three public `cluster_nodes` rows to a copy of the lab's registry. For the private bench set `HUB_ENDPOINT_IP="$HA_VOTER_LAN_IP"` in the HA profile. For public access set it to the approved voter ingress before rendering the HA registry. Preserve and review the previous site-hub profile during any separate site migration. The voter's mesh TCP target reads its SSH endpoint and account from `core.tcp_fallback`. In a new HA build seed the cloud `core` profile's WireGuard endpoint and fallback SSH endpoint with the voter ingress. Use `SITE_ALLOWED_IPS` and tunnel IPs according to the book and the published hub plan. Return path moves only after its new hub is ready.

   ```bash
   # on your workstation in the HA lab clone
   python3 "$KIT/book/tools/ch11-profile.py" mesh "$KIT/sites/registry.json" > "$CH11_WORK/mesh-registry.json"
   python3 -m json.tool "$CH11_WORK/mesh-registry.json" >/dev/null &&
     printf 'PASS: three-member mesh candidate parses\n'
   ```

   You should see `PASS: three-member mesh candidate parses`. The new lines are a node `name`, `role`, `mesh_ip`, `lan_endpoint` for UDP 51830, `transport`, `mesh_pubkey` and `ssh_host_key` per node. Underlay addresses come from the operator's variables. Private keys stay on the nodes. Review and publish the registry candidate before using it with the remote scripts. On each member, set `HA_NODE` to that member's planned name.

   ```bash
   # on each HA node, after the checked registry with cluster_nodes is distributed
   cd "$KIT" || exit 1
   : "${HA_NODE:=$(hostname -s)}"
   bash core/hub/mesh-setup.sh "$HA_NODE"
   sudo bash core/hub/mesh-setup.sh "$HA_NODE" --collect-keys
   ```

   You should see `Mesh PUBLIC key:` and `SSH host PUBLIC key:`. Enter those verified public values into the matching row, replacing the two empty strings. On each initiator to the voter there is also a mesh SSH client public key. Authorise it at the voter's independent SSH relay. Use `cloud/tunnel-tcp/authorize.sh --mesh` to preview and `--mesh --apply` for the legacy hub login. Its tag and allowed destination are distinct from the site relay. Keep a working console login. Publish the verified key fields before apply. At the voter use the SSH alias/target in `NETLABS5G_HUB` that reaches its approved authorisation account.

   ```bash
   # on each HA node, after public-key collection, authorisation and pull
   sudo bash "$KIT/core/hub/mesh-setup.sh" "$HA_NODE" --apply
   ip -4 route show dev netlabs-mesh
   ```

   You should see the line ending `mesh reconciled; only mesh /32 routes installed` and two peer routes. In `core/hub/mesh-reconcile.py`, `plan()` iterates over the other members, builds one `allowed_ips` entry per member, and selects direct UDP for the two on-site hosts. A peer to the voter uses the separate TCP relay. The cloud host's `netlabs-mesh-relay.service` runs before Kubernetes and listens on `127.0.0.1:51832`, feeding WireGuard UDP 51830. The on-site initiator's UDP and TCP loopback ports are 52000 and 53000 plus the remote mesh address's last octet. An underlay address change after an unreserved **DHCP (Dynamic Host Configuration Protocol)** lease requires reviewing the endpoint record and reapplying the relevant plan. The overlay IP remains the node identity. The kit recorded about 0.5 ms between its two direct mesh peers and about 11 ms to the remote voter via its TCP relay. Measure from each of your nodes. Shared uplink/metro latency and packet loss can hurt etcd writes.

3. Reconcile the site hubs with the routed deployment. Stage the routed profiles and the hub and site plans below before changing the legacy configuration. Its initial pair is a cloud hub at `WG_SERVER_IP` and a primary hub at `.100`. The optional second local hub is `.101`. Reconcile the two deployed hub plans before moving any site. Keep site and mesh identity at the gNB node separate. A mesh peer owns its node `/32` in `MESH_CIDR`; a site peer has a different address in `HUB_TUNNEL_CIDR`. With three hubs, the gNB host can also have its own `netlabs-hub` interface and key. These serve different routes. A local gNB may use its site's address to bind N2/N3 while reaching service VIPs through local kube-proxy OUTPUT.

   For a new primary hub following the legacy two-hub build, the relevant changes are the public `campus_hub` entry with `wg_server_ip` at the reserved primary hub address and `wg_interface_on_hub: "netlabs5g"`, its UDP endpoint and SSH relay fields, a pinned key, and `amf_n2_ip` from `AMF_N2_IP`. The legacy local installer `core/hub/campus-setup.sh` sets forwarding and loose **reverse-path filtering** (checks whether an incoming source has a return route, permitting asymmetric paths in mode 2), writes `Table = off` so a peer's policy-only default never becomes a host default, and creates a separate loopback SSH relay and outbound client to cloud. Collect both public identities at the primary console, match the registry, and authorise its outbound relay key. Before running the legacy installer on a new network, review its fixed SSH source test and role setup with the node-harden profile. If they do not match your policy follow the mesh/hub tools' explicit profiles instead of opening a broad incoming port.

   For the optional distributed upgrade, the named `hubs` list inherits `core` and `campus_hub` as public profiles. Add the second local hub, mark `distributed_hubs: true`, and set `campus_hubs` to the reviewed two local names. Replace each eligible external site's single primary assignment with `primary_hub` and, where used, `secondary_hub`. Set `core: campus` to choose the routed AMF independently of the hub the site contacts. Test the plans offline first.

   ```bash
   # on your workstation, after the completed two-local-hub candidate is recorded
   cd "$KIT" || exit 1
   python3 core/site-admin.py set-site "$CH11_SITE_NAME" --primary-hub "$HA_PRIMARY_NODE" \
     --secondary-hub "$HA_GNB_NODE" --core campus
   python3 core/site-admin.py hub-plan all > "$CH11_WORK/hub-plan.json"
   ```

   You should see `Preview only; repeat with --apply to persist locally.` The second command saves the currently recorded plan, before the site change. The site-specific preview prints token material and proposed site instructions. Leave that private. Apply the same `set-site` command with `--apply` to write the revised registry locally. Recreate `hub-plan.json` from the revised registry. Run `core/site-admin.py validate` and require `registry and all enabled hub site /32 ownership plans valid`. Review every site's one-owner route on each hub. A routed site `/32` goes through its direct owner or via its primary hub. The cloud hub's mover can move service ranges and eligible remote site `/32`s together. Distribute the common revision before applying any host changes. On each hub set `CH11_HUB_NAME` to its own hub name from that plan (`cloud` for the public site hub):

   ```bash
   # on each hub, at its own console
   : "${CH11_HUB_NAME:=cloud}"
   bash "$KIT/core/hub/hub-setup.sh" "$CH11_HUB_NAME"
   sudo bash "$KIT/core/hub/hub-setup.sh" "$CH11_HUB_NAME" --apply
   ```

   You should see a plan for that interface and peer ownership. Require the same planned `/32` owners in `wg show` and in the live routes after apply. The distributed installer can remove peers absent from the reviewed inventory. Back up the old configuration and retain console access. The new local hub-to-cloud transport uses separate loopback ports 51921/52921 and authorises its printed SSH client public key for the site relay, without the `--mesh` flag. Do not re-run the older single-node hub installer after migration.

   An external site first enrols its ordinary identity. Use `--allowed-ips "$HUB_TUNNEL_CIDR,$SERVICE_ROUTED_CIDR,$HA_POD_CIDR"` for the routed profile. `sudo netlabs5g-site dual-hub "$CH11_SITE_NAME"` previews the new site state; with `--apply` it preserves the site identity and installs the two peers and the watchdog. A gNB on a hub node retains its site address and follows the local output path. It does not install the external site's watchdog. Use `site-admin.py commands` for the exact endpoint changes the kit generates after checking the matching registry. Reapply the any-band reference after any upgrade/enrolment that rewrites the n1 template. Verify the site plan's FDD or TDD region, including the separate grid for n78.

   In `ran/site/hub_watchdog.py`, `hub_probe()` checks the peer's dedicated tunnel `/32` by ping or TCP 22. `service_probe()` tries the AMF destination and falls back to SCTP protocol number 132, so a TCP refusal alone cannot trigger failover. `Decision.tick()` requires three consecutive bad rounds before switching to a healthy alternate; it requires six healthy primary rounds and a working service before switching back. Its hold is 60 seconds and the default pause between rounds is five seconds **plus** probe time. A global AMF outage permits one alternate-route trial and suppresses repeated movement until the service recovers or the active path itself fails. `commands()` strips movable ranges from both peers before granting them to one, under an install/reconcile lock. `move()` restores main-table interface routes. The persisted boot state starts with the primary. The state file in `/run/netlabs5g/` reports active hub, peer health and AMF reachability. These dual-hub routes and automatic switches remain live verification items.

**Check.** On each node, ping both other mesh IPs with the 1420-byte budget. IPv4 uses 20 header bytes and ping's ICMP echo uses another eight, leaving 1392 for the payload.

```bash
# on each HA node
for ip in "$HA_PRIMARY_MESH_IP" "$HA_GNB_MESH_IP" "$HA_VOTER_MESH_IP"; do
  ping -n -c 3 -W 2 -M do -s 1392 "$ip" || break
done
```

You should see three successful summaries with `0% packet loss`, including the local check. Confirm each remote route is through `netlabs-mesh`, both handshakes are recent and the ordinary underlay default is unchanged. Observe live counters on the ingress node's NAT rules with `sudo iptables -t nat -nvL KUBE-SERVICES`. From a site check routed Prometheus at `http://$PROMETHEUS_IP:9090/-/ready` with `curl -fsS --max-time 10`. Require DNAT counters to increase when the site makes a request and also check the local gNB-node OUTPUT path. **Simulated:** attach a unique rfsim gNB and UE, record SCTP then N3 and try one authorised route switch from the console. **Cabled:** use the protected fixture and exactly repeat those probes. **OTA:** use a handset or software UE at the surveyed site. Verify the 7.2x fronthaul locally before judging its backhaul. Deliberately test hub loss, one core service loss and recovery as separate events. A real hub-host loss has a larger blast radius than a single dropped path.

> **Not verified in our lab:** Check routed DNAT, SCTP and N3 traffic and watchdog recovery on each path you enable. For dual hubs, verify route movement in both directions and service recovery at each site.

**If it goes wrong.** If cloud-pair mesh handshakes fail while direct UDP works, check whether the SSH authorisation targets 51832 and the endpoint is correct. If the AMF is down on both paths, let the route owner settle and inspect the AMF and both UPFs. A ping to the hub only reaches the hub's tunnel address. For site GTP-U downlink after a node's firewall change, include the approved source ranges and UDP 2152 in the gNB-node policy. Inspect the managed host table and counters. Avoid flushing the cluster's firewall rules.

> **With an AI agent.** Give it the lab address plan, sanitised per-peer route plans and the redacted ping/health output. Allow only plan and evidence review.
>
> ```text
> Check that node-mesh routes carry only peer /32s and that every site /32 has one hub owner. List the ingress and local OUTPUT service checks. Read hub_watchdog.py and distinguish path failure, AMF outage and planned failback. Show the exact gate outputs I must collect for all three test modes.
> ```

## 11.7 Convert the primary and join two more control planes

**What we are doing.** `kubeadm` is the cluster bootstrap tool. **Calico** supplies pod networking. **VXLAN (Virtual Extensible LAN)** encapsulates pod frames for delivery between nodes. **TLS (Transport Layer Security)** authenticates and encrypts the API and etcd connections. A **CA (Certificate Authority)** signs the cluster's certificates. An etcd **learner** receives replicated state before voting.

**Why.** Preserve the original cluster's identity and data while moving its API and etcd addresses to the mesh. The kit initially used an unverified HAProxy health check. An old cluster's API returned `/readyz` and became a backend. Pin the current cluster CA and omit any joiner's backend until that node is an accepted member.

**Before you start.** Require the appropriate one-member HA footprint, both mesh /32 paths on every node, console access, protected etcd and application backups and a tested restore. Have all critical container images staged on both data nodes. Review role firewalls using `cloud/k8s-base/node-harden.sh --preview` with a local public-only profile and the Chapter 2 admin public-key file. On the primary use role `campus-primary` with `HA_MESH=1`. Use `gnb-node` and `voter` on the new hosts. After a console-approved apply, verify a new SSH connection before closing the first. Permit API 6443 and etcd client/peer 2379/2380 over the trusted mesh; restrict kubelet 10250 to approved sources. Never test for readiness by exposing these ports on the uplink. Stage kubeadm, kubelet, containerd and Calico prerequisites on both joiners with `node-prep.sh`; do not reinitialise the primary. Simulate first in VMs or with disconnected radios and local rfsim UEs. For the conducted and OTA passes keep the respective fixture/authorisation and baseline from §11.4. Schedule any active UE interruption.

**Steps.**

1. Prepare each node's load balancer. Install an independently reviewed HAProxy package from the local OS package metadata and record the exact installed version. On both joiners copy the primary's **public** CA to `$CH11_WORK/cluster-ca.crt` and verify its SHA-256 out of band. Install it with `sudo install -m 644 "$CH11_WORK/cluster-ca.crt" /etc/netlabs5g/cluster-ca.crt` after creating the directory. No private CA key is copied for this check. The bootstrap public CA ensures the health checker verifies the expected API before membership.

   ```bash
   # on each HA node after installing its reviewed HAProxy package and public CA
   export HA_HAPROXY_VERSION="$(dpkg-query -W -f='${Version}' haproxy)"
   test -n "$HA_HAPROXY_VERSION" || exit 1
   python3 "$KIT/book/tools/ch11-profile.py" ha > "$CH11_WORK/ha.json"
   sudo install -d -m 755 /etc/netlabs5g
   sudo install -m 600 "$CH11_WORK/ha.json" /etc/netlabs5g/ha.json
   sudo bash "$KIT/cloud/k8s-base/ha/api-lb.sh" --node "$HA_NODE"
   ```

   You should see `bind 127.0.0.1:7443` and just the primary server line including `verify required ca-file`. The chapter helper outputs `"lb": false` for both joiners in this initial profile. Do not proceed if the preview says `verify none`. `api-lb.py` validates the package version, probes the local mesh and asks `haproxy -c` to check the staged config before replacing it. Its managed hosts entry maps the common API name to loopback. The service has its own config, health check and service unit. `option httpchk GET /readyz` and `http-check expect status 200` test backend readiness. The client connection remains TCP/TLS to the selected API server. The loopback check does not make the port a public service.

   ```bash
   # on each HA node after verifying the preview
   sudo bash "$KIT/cloud/k8s-base/ha/api-lb.sh" --node "$HA_NODE" --apply &&
     sudo bash "$KIT/cloud/k8s-base/ha/api-lb.sh" --node "$HA_NODE" --check
   ```

   You should see:

   ```text
   PASS mesh and loopback LB
   ```

2. Move Calico to the mesh settings while still one member, with the console and rollback ready. The `calico.py` plan sets `nodeAddressAutodetectionV4.kubernetes: NodeInternalIP`, `encapsulation: VXLAN` in the operator installation, `vxlanMode: Always` and `ipipMode: Never` on the matching pool, and `mtu: 1370`. **IP-in-IP** is a competing encapsulation mode. For IPv4 the relevant overhead is 50 bytes (outer IP, UDP, VXLAN and the inner Ethernet header). Thus `1420 - 50 = 1370` on the 1420 mesh MTU. Preserve the Calico spec backup. Pod interfaces created before this change may keep old settings until recreated.

   ```bash
   # on the primary, before the first join
   cd "$KIT" || exit 1
   sudo bash cloud/k8s-base/ha/calico-mesh.sh
   sudo bash cloud/k8s-base/ha/calico-mesh.sh --apply
   sudo kubectl --kubeconfig=/etc/kubernetes/admin.conf -n calico-system \
     rollout status ds/calico-node --timeout=300s
   ```

   You should see a successfully rolled-out Calico DaemonSet. A **DaemonSet** runs selected pods per node. Inspect both the pool and the operator's `Installation` object and test cross-node pod paths after joining.

3. Convert the one healthy primary. `convert.py` verifies kubeadm version, the Kubernetes objects and exactly one local etcd member whose existing peer URL uses the recorded LAN IP. It validates a proposed kubeadm config, saves a root-only snapshot and the relevant files, commits the peer-URL update while the old etcd listener is alive, then regenerates the etcd/API leaf certificates with mesh addresses and the shared API domain. `wait()` gates etcd before changing the API and gates the API before replacing kubeconfigs. It restarts kubelet with the mesh IP, updates kubeadm and kube-proxy/discovery and records the backup phase. The original Kubernetes CA and etcd history carry forward. If the conversion stops, preserve the exact backup printed by the tool. Use the documented single-member rollback only before joining any other member.

   ```bash
   # on the primary; check the test UE window before apply
   sudo bash "$KIT/cloud/k8s-base/ha/convert-to-ha.sh" --node "$HA_PRIMARY_NODE"
   sudo bash "$KIT/cloud/k8s-base/ha/convert-to-ha.sh" --node "$HA_PRIMARY_NODE" --apply
   ```

   You should see `PASS API via local LB`, then a private join-material prompt/output and `Conversion complete.` Run from an unrecorded terminal. A certificate upload expires after two hours, and the join token after ten minutes. Issue new credentials when needed. Never send a join secret to an agent or save it in the registry.

4. Join the gNB node, then the voter, one at a time. Run `join-control-plane.sh --node "$HA_PRIMARY_NODE" --issue-credentials --apply` as root on the primary when fresh material is needed. At each destination `--role=gnb-node` or `--role=voter` must agree with `ha.json`. Set the current host's role in `HA_ROLE` before the block. Check the OS resolver file and `/etc/default/kubelet` first. In the rollout a Debian voter inherited a path under `/run/systemd/resolve` that did not exist. Calico pod creation failed and its etcd learner never started. For that Debian layout the reviewed node-local kubelet override is `--resolv-conf=/etc/resolv.conf`. Check that the file resolves the required names. In a partial join inspect membership before any rejoin or cleanup. Never delete an etcd member by guess.

   ```bash
   # on the joiner, first the gNB PC, later the voter
   : "${HA_ROLE:=gnb-node}"    # set to voter on that host
   sudo bash "$KIT/cloud/k8s-base/ha/join-control-plane.sh" --node "$HA_NODE" --role "$HA_ROLE"
   sudo bash "$KIT/cloud/k8s-base/ha/join-control-plane.sh" --node "$HA_NODE" --role "$HA_ROLE" --apply
   ```

   You should see the hidden paste prompt and the line ending `is a healthy stacked control-plane member; total members=2`, then `total members=3` on the voter. The join parser accepts only the expected endpoint and recognised credential flags. It feeds the join config over stdin. The local API advertises the destination's mesh IP. The post-join gate checks pod/API health and etcd member status. The small cloud voter has `netlabs5g.io/voter=true:NoSchedule`. A **taint** repels pods without a matching **toleration**. The three voting roles remain equal for quorum. The voter gets no subscriber-data replica and no failover core pod.

5. Re-render `ha.json` on all three with `ch11-profile.py ha --joiners-ready`. This removes the `lb: false` selector for each accepted joiner. Repeat the CA-verified preview, install and apply in step 1. A new control-plane join does not edit other nodes' balancers automatically. Keep the gNB PC's CPUs and memory available for the radio. The reviewed `gnb-cpu.sh` sample in `cloud/k8s-base/ha/cpu.example.json` splits the original 20 logical CPUs as gNB 8–15 versus cluster 0–7,16–19. Discover the real topology with `lscpu -e=CPU,CORE,SOCKET,ONLINE`. Allocate and check matched `AllowedCPUs` and memory reservations. The helper restarts kubelet, containerd and the gNB on apply. It needs `--check` afterward. The recorded gNB was a split-8 SDR host. A 7.2x node has §6.16's extra PTP, DPDK, fronthaul NIC and isolated core requirements. Test its S-plane and real load before accepting it as a failover host. Cabled and OTA FDD need continuous full-duplex timing. TDD needs the scheduled direction changes under the same storage and cluster load.

**Check.** Run this from all three nodes after join. Also verify the service routes from §11.6. Create a private named context for the subsequent kit commands without changing kubeadm's own `admin.conf`.

```bash
# on each HA node
sudo bash "$KIT/cloud/k8s-base/ha/check.sh" --node "$HA_NODE"
sudo install -m 600 /etc/kubernetes/admin.conf "$HA_KUBECONFIG"
HA_OLD_CONTEXT=$(sudo kubectl --kubeconfig "$HA_KUBECONFIG" config current-context)
if [ "$HA_OLD_CONTEXT" != "$HA_CONTEXT" ]; then
  sudo kubectl --kubeconfig "$HA_KUBECONFIG" config rename-context "$HA_OLD_CONTEXT" "$HA_CONTEXT"
fi
sudo kubectl --kubeconfig "$HA_KUBECONFIG" --context "$HA_CONTEXT" get --raw /readyz
```

You should see:

```text
PASS healthy voting endpoints=3/3; quorum=2; one leader; one cluster; API ready
ok
```

**Simulated:** repeat the separate NG registration and UE traffic using both test sites. **Cabled:** qualify sustained timing and PDU traffic on the calibrated fixture, with growth in disk and CPU usage measured. **OTA:** repeat the baseline data/IMS gates on the authorised cells. Run only the maintenance window's approved mode. The cluster check accepts only matching identities; use its `--allow-one-down` variant only during the failover drill.

**If it goes wrong.** A healthy local proxy and no API backend usually means a peer route, stale CA or backend readiness issue. Inspect the rendered backend list. A Calico pod can retain its address from process start after a node changes InternalIP. In the rollout the fix was a restart and a recheck for the mesh address. Recreate pre-MTU workloads after their service migration. If the gNB's schedule stalls after adding workloads, measure the applied CPU sets and the actual process affinities.

> **With an AI agent.** Give it the reviewed public config, derived node addresses and gated status output. Allow local review, dry runs and redacted diagnostics. Keep join credentials at the private terminal.
>
> ```text
> Review the CA-verified HAProxy backends, the one-member conversion gate and the join order. Check that API and etcd stay mesh-only and determine whether the failed system is still a learner. Give me the exact next read-only gate. I issue credentials and make live changes.
> ```

## 11.8 Install two-replica storage and migrate the four claims

**What we are doing.** A **PVC (PersistentVolumeClaim)** asks Kubernetes for persistent storage. A **PV (PersistentVolume)** is the bound storage object. A **StorageClass** defines how to provision it. The Chapter 3 local-path PV lives on a node's disk. **Longhorn** mirrors a block volume to multiple disk locations; this lab uses version 1.7.2. A **replica** is a volume copy. **CSI (Container Storage Interface)** gives Kubernetes a driver API for attaching volumes. **Fencing** here means stopping writers and, during physical failover, confirming the failed writer cannot still write. It protects the single live copy from conflicting updates.

**Why.** An intact etcd quorum can schedule a pod but cannot move a node-local database disk. Store MongoDB and MySQL state on the two storage nodes. Move the SMSC and Ops dependency caches as well so the replacement can start without downloading packages. The **SMSC (Short Message Service Centre)** handles messages. Its durable messages and most Ops state are in MongoDB; the SMSC/Ops claims cache dependencies. **PyHSS** serves IMS subscriber information backed here by MySQL. Keep the old local-path bindings for a rollback. Separate encrypted recovery copies also protect against operator error or simultaneous loss of both disks. See [§12.6](12-operations-monitoring-and-troubleshooting.md#126-test-every-alert-and-follow-two-messages) for the `LonghornVolumeDegraded` and `LonghornVolumeFaulted` alerts.

**Before you start.** Stage the exact chart and its independently reviewed digest, required images on the two data nodes and the digest-pinned copy helper from the storage runbook. Take and restore-test encrypted application backups. Freeze updates, autoscalers and Git-based deployers for the window. Stop outside writers. Run the preview and practise on disposable data first. In simulation monitor from both rfsim UEs during maintenance, then reconnect. For conducted and OTA use §11.4's calibrated or authorised setup only in the later acceptance windows. The FDD/TDD selection affects the radio test but has no effect on database-file format. Avoid interrupting a live voice session.

**Steps.**

1. Prepare the disk on each data node. Stage `open-iscsi` and `nfs-common` through your approved OS channel. **iSCSI** carries block storage over IP. **NFS** provides file sharing over a network. Linux multipath groups paths to external disks; exclude Longhorn's virtual disk identifiers from that grouping. The helper persists `iscsi_tcp`, `dm_crypt` and `nfs` in `/etc/modules-load.d/netlabs-longhorn.conf`. It adds a vendor/product and `^IET_.*` blacklist in `/etc/multipath/conf.d/netlabs-longhorn.conf` while keeping other rules. It enables `iscsid`, checks the effective multipath config, persistent ext4/xfs disk and ≥25% free space. Reserve another 10 GiB per Longhorn disk in its scheduling spec. Only the two data nodes may receive the storage label and Longhorn tags.

   ```bash
   # on each storage node, use the same HA_ROLE as that node's cluster record
   : "${HA_ROLE:=primary}"    # set to gnb-node on the second data node
   sudo bash "$KIT/cloud/storage/longhorn/prep-longhorn-node.sh" --role="$HA_ROLE"
   sudo bash "$KIT/cloud/storage/longhorn/prep-longhorn-node.sh" --role="$HA_ROLE" --apply
   sudo bash "$KIT/cloud/storage/longhorn/prep-longhorn-node.sh" --role="$HA_ROLE" --check
   ```

   You should see `PASS: local host prerequisites; attest both nodes to install.sh --prerequisites-checked` on both. The voter remains outside this procedure.

2. Install from the staged Helm chart. **Helm** renders and manages a set of Kubernetes resources called a chart. The chart digest below is the rollout's pin for its specific file. On a connected staging machine, pull it from the public Longhorn Helm repository:

   ```bash
   mkdir -p "$HOME/staged"
   helm pull longhorn --repo https://charts.longhorn.io --version 1.7.2 \
     --destination "$HOME/staged"
   ```

   Transfer the file to the primary and compare its checksum. For a deliberately re-staged artefact of the same version, require its independently reviewed SHA-256. Capture the preview and the actual readiness on both disks.

   ```bash
   # on the primary
   : "${HA_LONGHORN_CHART:=$HOME/staged/longhorn-1.7.2.tgz}"
   : "${HA_LONGHORN_SHA256:=863c011cdc37dd0ad95595ed52b5ac43ef1394fa6012e607397f86e6b682be6a}"
   printf '%s  %s\n' "$HA_LONGHORN_SHA256" "$HA_LONGHORN_CHART" | sha256sum -c -
   sudo kubectl --kubeconfig "$HA_KUBECONFIG" --context "$HA_CONTEXT" label nodes \
     "$HA_PRIMARY_NODE" "$HA_GNB_NODE" netlabs5g.io/storage=true --overwrite
   cd "$KIT" || exit 1
   HA_LH=(python3 cloud/storage/longhorn/manage.py install --context "$HA_CONTEXT"
     --chart "$HA_LONGHORN_CHART" --chart-sha256 "$HA_LONGHORN_SHA256"
     --nodes "$HA_PRIMARY_NODE" "$HA_GNB_NODE" --prerequisites-checked)
   "${HA_LH[@]}" --dry-run
   sudo env KUBECONFIG="$HA_KUBECONFIG" "${HA_LH[@]}" --apply
   ```

   You should see the chart file marked `OK` and the installer line starting `Installed. Gate migration on two schedulable disks`. The installer verifies chart name, chart version and app version, confirms the exact two ready nodes with the storage label, installs the reviewed values and tags their Longhorn Node and disk `netlabs5g-storage`. The class's `numberOfReplicas: '2'` and its node and disk tag selectors place one copy on each data machine. **Anti-affinity** keeps copies on distinct nodes and disks. `allowVolumeCreationWithDegradedAvailability: false` requires a healthy initial placement. `reclaimPolicy: Retain` preserves the underlying volume when its claim is released. `replicaAutoBalance: disabled` prevents automatic rebalancing merely for preference. Local-path stays the default. Current values set a 60-second replica replenishment wait, two concurrent replica rebuilds per node and `staleReplicaTimeout: '2880'` minutes. The two timers have different purposes. The replenishment wait governs when to try a replacement; the stale timeout controls retention of unusable copies. Provision a disposable two-copy volume, mount and exercise it on both eligible nodes in sequence, then check its complete replica list before starting the first real copy.

   > **Not verified in our lab:** Mount the disposable two-copy volume on each data node in turn and verify attach, detach and replica health before migrating any claim.

3. Migrate one claim at a time. Use the source PVC state from the live workload, not a blind redeploy from an old Helm file. Expected database/caches are defined in `cloud/storage/pvc-plan.json`: `open5gs/open5gs-mongodb`, `ims/ims-mysql-data`, `ims/netlabs-smsc-deps` and `monitoring/netlabs5g-ops-deps`. Each destination adds `-replicated`. Use the rollout's root-only helper reference or the equivalent reviewed digest name. Containerd must have this name available by digest in its `k8s.io` namespace. The rollout's phase D1 added an explicit alias for the imported tag because the copy helper reached `ImagePullBackOff` with the digest name alone.

   ```bash
   # on the primary, with the reviewed copy image already imported and tagged by digest
   : "${HA_HELPER_REF_FILE:=/var/lib/netlabs5g/pvc-helper.ref}"
   : "${HA_MIGRATION_DIR:=/var/lib/netlabs5g/storage-migrations}"
   HA_HELPER_IMAGE=$(sudo cat "$HA_HELPER_REF_FILE")
   cd "$KIT" || exit 1
   for workload in mongodb mysql smsc ops; do
     python3 cloud/storage/migrate-pvc.py "$workload" --context "$HA_CONTEXT" --dry-run
   done
   ```

   You should see four `PREVIEW:` lines and `Preview is offline.` The tool still requires a separate apply and the human attestation that writers are fenced. Start with MongoDB. Repeat the apply block three more times with `HA_MIGRATE_WORKLOAD` set in turn to `mysql`, `smsc` and `ops`, after accepting the previous result and rechecking writers and backups.

   ```bash
   # on the primary in the controlled outage window
   : "${HA_MIGRATE_WORKLOAD:=mongodb}"
   sudo env KUBECONFIG="$HA_KUBECONFIG" python3 "$KIT/cloud/storage/migrate-pvc.py" \
     "$HA_MIGRATE_WORKLOAD" --state-dir "$HA_MIGRATION_DIR" --context "$HA_CONTEXT" \
     --helper-image "$HA_HELPER_IMAGE" --writers-fenced --apply
   ```

   You should see `PASS: full checksums and record counts match; workload uses` followed by the new claim and original PV retention. For the two cache claims logical database counts are inapplicable. The line is a shared success message.

   Read `migrate()` and `resume()` in `migrate-pvc.py` before executing. The script locks all migrations together and refuses unfinished records. It records source binding and controller identities, sets the old PV to Retain, suspends relevant CronJobs, scales application writers down and checks for remaining pods. A **CronJob** launches recurring work. Wait for terminating writers to exit before the baseline. Count logical database records before stopping that database. `counts()` calls the selected Mongo shell or the kit MySQL counter. Preserve their sensitive outputs privately. Then stop the source controller, create a matching destination PVC, and mount source read-only and destination read-write in one helper pod pinned to the source node. The copy is:

   ```bash
   # in the migration helper pod; exact kit copy line, executed by migrate-pvc.py
   rsync -aHAXS --numeric-ids --checksum --delete /source/ /target/
   ```

   `-a` is archive mode, preserving directory structure and ordinary metadata. `-H` preserves hard links, `-A` access-control lists, `-X` extended attributes, and `-S` sparse file layouts. `--numeric-ids` preserves ownership numbers across containers. `--checksum` compares file contents. `--delete` makes the destination match the source, including removing extra destination files. The command must point only at the staged destination. A successful copy command can be silent. Compare the source and target checksums, byte counts and file totals before accepting it. Then the Python verifier compares file count, byte totals and a deterministic tree SHA-256 over file content and reviewed metadata/links/xattrs. The tool confirms distinct healthy replicas and saves `swap-intent` before a tested JSON patch replaces the old named claim with the new one in the intended Deployment. It uses Kubernetes' resource version to detect races. After mounting the new claim, it restores the database first, then compares logical counts and restores remaining writers and jobs. All writers are scaled back before sequential readiness checks; this allows SMF and UPF to start together.

   **SMF (Session Management Function)** controls PDU sessions and communicates with UPF over **N4**, using **PFCP (Packet Forwarding Control Protocol)**. During rollout an alphabetical one-at-a-time start stalled SMF waiting for the headless UPF name. The revised tool starts dependent writers in parallel. It retries resource-version races and can finish a record already in verified `swapped` phase with `--resume --apply --writers-fenced`. For a recorded earlier phase, inspect the state before rollback. A completed or possibly-swapped destination can have newer writes. Back it up and examine its ledger before using `--rollback --discard-destination-writes --apply` with the confirmed context, fence and state directory. Retain the original and new PVCs. Repeated starts through the wrong state directory lose that safety gate.

**Check.** With the HA context, list `pvc` in `open5gs`, `ims` and `monitoring`, and `kubectl -n longhorn-system get volumes.longhorn.io` through that context. Require four accepted new claims, each bound to the reviewed StorageClass, an accepted checksum/count record and both live replicas on different eligible hosts. Longhorn healthy status is a summary. Verify placement and replica state in §11.9 as well. Simulated UEs must establish fresh PDU sessions across both sites. Then repeat with the cabled pair, then authorised OTA. If IMS is included, prove fresh registrations and a real message or call with the appropriate endpoint. Use Chapter 6 §6.16's timing gate for a 7.2x physical pass.

**If it goes wrong.** A migration aborted twice because monitoring pods were counted as writers. The fixed `_unquiesced()` checks only configured writer Deployment selectors in monitoring. An interrupted startup left original replicas at zero; the state lock and unfinished-record guard prevent treating that as the initial healthy workload. Keep the source claim and state file. A copy that reports a count mismatch preserves writers at zero awaiting review. Restore counts before resuming service, regardless of what the RF cell reports.

> **With an AI agent.** Allow a copy-plan review and redacted record-phase, hash equality and readiness checks. Keep backups and actual subscriber records private.
>
> ```text
> Review the four claims, exact copy flags, source and destination identities, database count gates and recoverable migration phases. Identify which failure happened and the safest read-only confirmation. Do not unfreeze writers, apply a claim swap, or remove a PV.
> ```

## 11.9 Place workloads, spread DNS and open Longhorn locally

**What we are doing.** **Placement** controls which node can run a pod and which eligible node Kubernetes should prefer. A **Deployment** manages interchangeable pods. A **StatefulSet** gives its pods stable identities. A **headless Service** publishes the addresses of its ready endpoints, rather than giving them one load-balanced address. **CoreDNS** is the cluster's DNS resolver. **DNS (Domain Name System)** maps names to addresses.

**Why.** The gNB PC has enough room for the critical services only with disciplined placement and tested load. A normal RollingUpdate can create overlapping pods. **Recreate** replaces old Deployment pods before bringing up new ones during a rollout. Where a volume mount or network function must be single-instance, this is the chosen strategy. It makes a break visible, and it does not fence a lost node or in itself prove runtime continuity. Well-placed CoreDNS can keep headless service resolution working during a node loss.

![Figure 11-3: Placement and recovery of traffic after loss of one node](images/diagrams/ch11-failover.svg)

*Figure 11-3: Keep heavy workloads on the primary. Recover critical workloads on the second data node and verify the UPF, registration and user packet path.*

**Before you start.** Accept the storage migration and keep the originals. Verify quorum, CA, and a working routed N2/N3 path. Stage the images and cached dependencies before losing the primary. Run §11.4's simulated baseline and keep the other two modes for later validation. Cluster headroom depends on the chosen cell's required sample rate, FDD concurrent UL/DL or TDD switching, as well as a 7.2x deployment's dedicated fronthaul/timing cores.

**Steps.**

1. Read `cloud/k8s-base/placement.py` before rendering. In `pod_placement()`, the required role list for `critical` is primary and gNB node. Its preferred role is primary with weight 100. The two `tolerationSeconds: 30` entries handle `node.kubernetes.io/not-ready` and `node.kubernetes.io/unreachable` with `NoExecute`. The 30 seconds run from the taint taking effect. Time to detect the fault, evict and fence, attach, schedule, start and test all comes in addition. `primary-only` restricts to the primary. `cloud-only` restricts to the voter and adds the specific voter toleration.

   Table 11-4: Workloads and recovery boundaries in the distributed renderer.

   | Class | Example work | Behaviour on primary loss |
   |---|---|---|
   | Critical | Open5GS, both UPFs, MongoDB, IMS including MySQL, SMSC, Ops, core-rebinder, light Prometheus and Alertmanager | Eligible to restart on the gNB node. Database/cache claims use the two data copies. |
   | Primary-only | Full Prometheus, Grafana, Loki, RIC, and the primary-disk backup mirror | Wait for the original node. Keep encrypted recovery material available elsewhere. |
   | Cloud-only | Hub exporter and optional public status site | Stay on the voter. Its separately provisioned host relays remain available independently of a Kubernetes pod. |

   The core memory overrides include an AMF request of 128 MiB and a limit of 2 GiB. The default 256 MiB network function limit was too low for a measured AMF peak of 1530 MiB. **MiB** and **GiB** use powers of 1024. Measure actual simultaneous demand during storage rebuild, IMS startup and RF load. The recorded rollout kept the default Kamailio IMS memory profile. The lean profile can reduce reservation and change runtime parameters, so qualify it separately before applying it.

2. Render the workloads from the current core resources and the Chapters 3/9 rendered profile. The distributed tool accepts Deployments, StatefulSets, PVCs and Services from core. It strips live resource versions and status. `--accepted-storage-migration` omits PVC declarations and rewrites relevant references to the accepted claims. It preserves the existing Secret and ConfigMap contents outside that input. Keep the artefacts private until reviewed.

   ```bash
   # on the primary
   : "${HA_IMS_RENDER:=$KIT/rendered/$SITE/ims}"
   HA_RUN=$(mktemp -d "$CH11_WORK/placement.XXXXXX")
   sudo kubectl --kubeconfig "$HA_KUBECONFIG" --context "$HA_CONTEXT" -n open5gs \
     get deployments,statefulsets,persistentvolumeclaims,services -o json > "$HA_RUN/core.json"
   HA_DEPLOY=(python3 "$KIT/cloud/monitoring/distributed/deploy.py" --context "$HA_CONTEXT"
     --render-dir "$HA_RUN/render" --ims-dir "$HA_IMS_RENDER" --core-manifest "$HA_RUN/core.json"
     --accepted-storage-migration)
   "${HA_DEPLOY[@]}"
   ```

   You should see `Rendered` with an artefact count and that output path. Review all workload selectors, claim names, Service and image fields. The optional `--include-cloud` adds the cloud hub exporter after the voter is accepted. Verify its namespaces/configs exist. Apply with `sudo env KUBECONFIG="$HA_KUBECONFIG" "${HA_DEPLOY[@]}" --apply` only after the quiet-window and artefact checks. `deploy.py` checks the node labels, addresses and taint, checks the migrated claims and asks the API to dry-run every object before applying any. The public site's assets are server-side applied with their field manager to avoid an oversized client-side apply annotation. You should see `Applied. Run rollout checks and the gated failover drill`. During startup, a ready pod is only one part of the service gate.

3. Verify rebinding. In `cloud/monitoring/distributed/rebinder.py`, `fingerprint()` builds an ordered pair of ready addresses from `open5gs/open5gs-upf-pfcp` and `ims/ims-upf-pfcp`. Each must have exactly one ready address. No address or two addresses makes the sample ineligible. The controller compares two observations five seconds apart, hashes the pair and sets the template annotation `netlabs5g.io/pfcp-peers` on SMF first. It waits for that generation and one updated, available SMF before marking AMF. A changed template creates a rollout. This is useful because Open5GS 2.7.5 resolves configured PFCP peers at startup. The annotation makes repeat controller starts settle without repeated restarts if the endpoints have not changed. On network or API error it logs `core-rebinder: API/peer unavailable; retrying` without payloads. Check the two live **PFCP associations**, the peer relationships on N4, after the annotation settles. A hash alone is not that check. If fresh registration fails with cause 90 after a move, the lab once found a stale **SCP (Service Communication Proxy)** endpoint cache. Inspect the request path to the **AUSF (Authentication Server Function)** and **UDM (Unified Data Management)** before considering an approved SCP restart and fresh UE probe.

4. Spread CoreDNS before losing a data node. The rollout applies required pod anti-affinity on `kubernetes.io/hostname` against `k8s-app=kube-dns` and the same 30-second taint tolerations. **Pod anti-affinity** places matching pods on different hosts. Keep at least two eligible DNS hosts. A **strategic merge patch** updates the specified fields and uses Kubernetes merge rules for lists. Save the Deployment first and compare the before and after lists. Use step 0 of the drill in §11.10, or the exact relevant patch for a clean book cluster:

   ```bash
   # on an HA node, after the quorum baseline
   K=(sudo kubectl --kubeconfig "$HA_KUBECONFIG" --context "$HA_CONTEXT")
   "${K[@]}" -n kube-system get deploy coredns -o yaml > "$HA_RUN/coredns-before.yaml"
   "${K[@]}" -n kube-system patch deploy coredns --type strategic -p '{
     "spec":{"template":{"spec":{
       "affinity":{"podAntiAffinity":{"requiredDuringSchedulingIgnoredDuringExecution":[
         {"labelSelector":{"matchLabels":{"k8s-app":"kube-dns"}},"topologyKey":"kubernetes.io/hostname"}
       ]}},
       "tolerations":[
         {"key":"CriticalAddonsOnly","operator":"Exists"},
         {"key":"node-role.kubernetes.io/control-plane","effect":"NoSchedule"},
         {"key":"node.kubernetes.io/not-ready","operator":"Exists","effect":"NoExecute","tolerationSeconds":30},
         {"key":"node.kubernetes.io/unreachable","operator":"Exists","effect":"NoExecute","tolerationSeconds":30}
       ]
     }}}}'
   "${K[@]}" -n kube-system rollout status deploy/coredns --timeout=180s
   "${K[@]}" -n kube-system get pods -l k8s-app=kube-dns -o wide
   ```

   You should see a successful rollout and two ready DNS pods with different node names. The critical addon and control-plane tolerations permit suitable nodes. The patch does not add the voter-specific taint toleration. Compare with any site-specific tolerations before applying. **Simulated:** during DNS rollout keep a rfsim UE data probe and issue a fresh DNS query from a trusted cluster pod. **Cabled:** run the same gate with the fixture closed or terminated. **OTA:** repeat with the authorised field site and approved traffic.

5. Inspect Longhorn in the browser over a local port-forward. A **port-forward** binds a local socket and sends connections through an authenticated API stream to the Service. On an HA node use the kubeconfig for this cluster. From a workstation, use the same node via SSH and forward its loopback port only. On the workstation set the management target from the approved SSH route to the surviving node, for example the Chapter 2 isolated LAN target. Keep both sessions open while inspecting.

   ```bash
   # on the surviving HA node
   sudo kubectl --kubeconfig "$HA_KUBECONFIG" --context "$HA_CONTEXT" \
     -n longhorn-system port-forward svc/longhorn-frontend 8080:80
   ```

   You should see:

   ```text
   Forwarding from 127.0.0.1:8080 -> 8000
   ```

   The right-hand port shown is the frontend pod target. If it differs, inspect the Service target for your staged chart. On the node's browser open `http://127.0.0.1:8080`. On your workstation, use the next command to reach the node's listener. Set `HA_SSH_TARGET` to the approved SSH alias when the node is off your LAN.

   ```bash
   # on your workstation
   : "${HA_SSH_TARGET:=$LAB_USER@$CORE_NODE_IP}"
   ssh -NT -o ExitOnForwardFailure=yes -L 8080:127.0.0.1:8080 "$HA_SSH_TARGET"
   ```

   The SSH terminal stays open after establishing the forward. A workstation browser opening `http://127.0.0.1:8080` should show the Longhorn dashboard. The kit's frontend Service is cluster-internal and the port-forward supplies the access boundary. There is no kit Longhorn UI login/password to change. Do not bind the forward to an untrusted interface or publish the Service. Treat browsing as inspection during these exercises.

   Open **Volume**, compare the four critical volume entries with the PV names behind the claims, and select an individual volume to inspect where its two replicas live. A PVC name and its volume handle are different. Cross-check with `kubectl` before using a health colour as the sole gate.

   In **Volume**, click the test volume's name. In its detail view check that **State** is **Attached**, **Robustness** is **Healthy** and the attachment points to the expected workload node. Under **Replicas**, check both rows. Each should be running, with a different data-node name. Check the individual rows against the command output for the same volume handle.

   Open **Node**, check the two schedulable Longhorn nodes and expand their disk rows. The cloud voter should carry no scheduled data replica.

**Check.** Inspect replicas and deployed core status through the HA kubeconfig. Use current attachment nodes and real PFCP logs, then a fresh UE packet test in mode order.

```bash
# on the primary or surviving HA node
K=(sudo kubectl --kubeconfig "$HA_KUBECONFIG" --context "$HA_CONTEXT")
"${K[@]}" -n longhorn-system get replicas.longhorn.io \
  -o custom-columns=NAME:.metadata.name,VOLUME:.spec.volumeName,NODE:.spec.nodeID,FAILED:.spec.failedAt,STATE:.status.currentState
"${K[@]}" -n open5gs rollout status deploy/open5gs-amf --timeout=180s
"${K[@]}" -n open5gs rollout status deploy/open5gs-smf --timeout=180s
"${K[@]}" -n open5gs logs deploy/open5gs-smf --since=10m | grep -F 'PFCP associated'
```

You should see two running, unfailed replica rows per attached critical volume on the two different data nodes, successful rollouts and association evidence for both current UPF endpoints. The actual node and endpoint values come from your inventory and logs. Require both sites' fresh subscriber traffic. A pod scheduled on the preferred node can stay on the second node if the preferred one recovers; preference is evaluated at scheduling time. Failback is deliberate.

**If it goes wrong.** A missing UI listener may be an API or authentication problem, a name mismatch, or no ready frontend pod. Test `/readyz` and the Service's endpoints on the selected cluster before changing browser settings. If repeated registration fails but all Deployments are ready, check current DNS responses, both PFCP associations and stale service endpoint caches. During a partial outage the full monitoring stack may legitimately be absent.

> **With an AI agent.** Allow read-only analysis of rendered workloads, redacted endpoint transitions and volume replica states. Do not include full deployment Secrets or database records.
>
> ```text
> Verify role placement, Recreate strategy, CoreDNS spread and the two-copy data gate. Trace the rebinder's SMF-before-AMF rollout, then require fresh PFCP and UE packet evidence. Show which checks would fail in each mode and leave all changes to the operator.
> ```

## 11.10 Drill loss, failover, rebuild and failback

**What we are doing.** **Failover** recovers critical work on a surviving node. **Failback** moves it to the preferred node after recovery. **Cordon** marks a node unschedulable for ordinary new pods. **Drain** evicts its ordinary pods, while the host and its static control-plane pods can continue running. A **static pod** is managed from a local kubelet manifest. **Eviction** is removal through the Kubernetes scheduling and disruption rules. `--ignore-daemonsets` leaves DaemonSets, and `--delete-emptydir-data` permits losing temporary pod-local data. Abrupt power loss is a separate test.

**Why.** API quorum, storage redundancy, pod availability, site reachability and restored UE traffic each have a distinct recovery time. A standby drain can leave core service running while destroying storage redundancy. In our observed first drill all four standby copies remained failed after the node returned. The reported condition was `ReplicaSchedulingFailure`. The old copies were considered non-reusable, and strict anti-affinity prevented adding a fresh copy on that same node while the failed one still occupied its slot.

**Before you start.** Record the expected blast radius, a stop condition, a known-good rollback, a console on each affected host and an independent observer. Require three healthy voters, two live replicas per volume, CoreDNS on two nodes, routed service acceptance, enough capacity and recent encrypted restore-tested backups. Keep the two other members and storage path healthy through each single-node exercise. Freeze external writers for count equality and use the `internet` DNN’s echo probes as read-only traffic. Calls and SMS can change durable records. If testing them concurrently, identify and account for each new record instead of treating any count change as safe. Recreate the experiment after returning to baseline in each mode.

**Steps.**

1. Arm traffic for every drill. **Simulated:** bring up both test IDs in §11.4 and one distinct software UE per site. For a pure power-loss experiment keep at least one rfsim site on a machine other than the failing node. Run a continuous packet probe from each UE with timestamps. A core-only UERANSIM probe can be a third control. **Cabled:** repeat with the calibrated fixtures or approved shielded phones, measuring the same destination and retaining recent registration/packet evidence. **OTA:** repeat with authorised cells and a test handset or software UE. For TDD agree on corresponding UL/DL scheduling and record the baseline under the same load. For FDD keep paired runs and full-duplex timing the same. For 7.2x also record PTP readiness and fronthaul error state. A cluster drain does not stop the host gNB process. If the gNB's entire host is powered off, its own cell goes away independently of core recovery. Record these as separate observations.

   ```bash
   # on each software UE host, in the selected mode
   CH11_TRAFFIC_LOG=$(mktemp "$CH11_WORK/traffic.XXXXXX")
   ping -D -n -O -i 1 -I oaitun_ue1 "$INTERNET_GW" | tee "$CH11_TRAFFIC_LOG"
   ```

   You should see timestamped replies with increasing `icmp_seq=` before injection. Leave this running across the outage. If OAI's UE drops the tunnel permanently after core loss, record the time, restart only that test UE and mark the intervention. For a phone, record the handset's successful local page/traffic probe and IMS registration separately. Record a fresh result after intervention instead of overwriting the first run's evidence.

2. Interpret the exact rollout control flow before executing. Use the explicit commands below on the intended Kubernetes context and save evidence for each drill. Require a healthy storage wait and a successful deployment before asking for failback. In this chapter accept each gate before starting the next phase.

   - **Step 0, DNS.** The precheck lists unavailable critical Deployments, storage and the `gnb` metric. It waits for volumes to be healthy. It saves the CoreDNS Deployment and applies the spread and 30-second tolerations described in §11.9. Require two ready DNS pods on different nodes and the same packet status from the mode in step 1. A rollout is a real change. Check DNS from a test pod while traffic continues.
   - **Step 1, standby drained.** The script takes a baseline storage snapshot on primary including four volume identities and counts. It cordons and drains the gNB node in the background. It samples unavailable Deployments during and after drain, checks the AMF metric and volume state, compares counts, then uncordons. **Simulated:** use two rfsim traffic logs through step 1. **Cabled:** keep the gNB and fixture running and compare the same traffic. **OTA:** confirm the field cell remains attached and test a packet throughout. The expected workload outcome is primary stays active. Radio and replica state are separate acceptance results.

     ```bash
     # on the primary with all baseline checks accepted
     K=(sudo kubectl --kubeconfig "$HA_KUBECONFIG" --context "$HA_CONTEXT")
     "${K[@]}" cordon "$HA_GNB_NODE"
     "${K[@]}" drain "$HA_GNB_NODE" --ignore-daemonsets --delete-emptydir-data --timeout=180s
     "${K[@]}" uncordon "$HA_GNB_NODE"
     "${K[@]}" -n longhorn-system get volumes.longhorn.io
     ```

     You should see the node drain and then uncordon. Require the four original volume handles, their primary attachment and accepted record counts, then re-established two-copy redundancy before moving on. On a real one-node power-loss exercise from a survivor, also run `ha/check.sh --allow-one-down --node "$HA_NODE"` and require quorum 2. In a normal drain the control plane can remain 3/3. In the recorded standby drill the core stayed on primary. Replica recovery failed and required the repair below.
   - **Step 2, primary drained.** The rollout invokes `cloud/monitoring/distributed/failover-drill.py` with a hook. A **hook** is an executable status check the parent invokes. The original checks fresh AMF `Registration complete` and a fresh P-CSCF REGISTER/IPsec completion marker in the new logs. **IPsec** protects the UE's IMS signalling on that leg. The drill times critical pods off primary, a fresh positive AMF `gnb` metric, PFCP associations to **both current UPF endpoints**, IMS readiness and hook success. It writes private timing JSON. The script's timing starts before cordon and samples during drain. The printed timing is the first observation. Radio retry and operator reaction are included where applicable.

     **Simulated:** run the stock tool with no hook for a data-only rehearsal. This reports incomplete by design. Record restored PDU traffic and AMF registration separately, and never label its output a full IMS pass. For a full simulated pass, supply a qualified Chapter 9 software client and an executable that checks that client's fresh 5G and IMS registration. **Cabled:** use the same instrumented software path or shielded handset with a fresh IMS registration hook. **OTA:** use the authorised handset test with Chapter 9's registration, voice or video and SMS checks. Set `HA_UE_HOOK` only after reviewing the hook against the current test subscription and start time. For review of the lab phone hook, see the exact heredoc in `phase-drills.sh`; tighten the check to the intended UE and matching run if other subscribers may register. Export `DRILL_START` into the execution so the logs are fresh. A hook must return 0 only for the approved new IMS and core registration.

     ```bash
     # on the surviving gNB node, with primary workloads Ready before starting
     python3 "$KIT/cloud/monitoring/distributed/failover-drill.py" --context "$HA_CONTEXT"
     HA_RUN=$(mktemp -d "$CH11_WORK/primary-drill.XXXXXX")
     HA_HOOK_ARGS=()
     if [ -n "${HA_UE_HOOK:-}" ]; then HA_HOOK_ARGS=(--ue-hook "$HA_UE_HOOK"); fi
     export DRILL_START="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
     sudo env KUBECONFIG="$HA_KUBECONFIG" DRILL_START="$DRILL_START" \
       python3 "$KIT/cloud/monitoring/distributed/failover-drill.py" --context "$HA_CONTEXT" \
       --execute --mode drain --report "$HA_RUN/report.json" "${HA_HOOK_ARGS[@]}"
     ```

     You should see the preview before any cluster action. During execution expect the recorded stage names, including `critical_pods_off_primary`, `amf_ng_up`, `pfcp_both_associated` and `ims_ready`. Full acceptance needs `ue_registered`, `"complete": true`, a zero drain exit code, both UE traffic logs and the storage count result. Without the hook the tool will continue until its timeout. Read the partial result without claiming completion. The data-only rehearsal is still useful to measure NG Setup and first restored data. The estimated one-to-three-minute gap in the rollout is a plan, not a measured primary failover time.

     > **Not verified in our lab:** During the primary drain and subsequent failback, record fresh UE and IMS registration, restored N3 traffic and recovery timings.
   - **Step 3, failback.** Uncordon the primary, wait for three healthy voters and verify two replicas per critical volume, then restart the deliberately reviewed critical Deployment set. The rollout discovers the Deployment set by the `gnb-node` affinity in Open5GS, IMS and monitoring. Restarting them together can interrupt service again. A preference does not preempt a healthy running pod. Keep the surviving gNB PC prepared until the workloads return and the network gates pass. **Simulated:** repeat both fresh data/registration checks after failback. **Cabled:** repeat at the original fixture gains. **OTA:** check the same field-device services, including a fresh IMS registration. Require that each relevant owner returns to its intended node, both current UPFs have PFCP, and the relevant traffic recovers. The stock script's pass text is not a replacement for those checks.

     ```bash
     # on the survivor, after confirming the primary is repaired
     K=(sudo kubectl --kubeconfig "$HA_KUBECONFIG" --context "$HA_CONTEXT")
     "${K[@]}" uncordon "$HA_PRIMARY_NODE"
     sudo bash "$KIT/cloud/k8s-base/ha/check.sh" --node "$HA_GNB_NODE"
     for ns in open5gs ims monitoring; do
       "${K[@]}" -n "$ns" get deploy -o json | python3 -c '
     import json, sys
     for deployment in json.load(sys.stdin)["items"]:
         if "gnb-node" in json.dumps(deployment["spec"]["template"]["spec"].get("affinity", {})):
             print(sys.argv[1] + "/" + deployment["metadata"]["name"])
     ' "$ns"
     done > "$HA_RUN/failback-deployments"
     cat "$HA_RUN/failback-deployments"
     ```

     You should see the quorum check at 3/3 and the expected namespaced critical Deployments. Verify the two replicas of each volume using §11.9 before accepting the list. After its human review and a second approved quiet window:

     ```bash
     # on the surviving node, after approving a second interruption
     while IFS=/ read -r ns deployment; do
       "${K[@]}" -n "$ns" rollout restart "deploy/$deployment" || break
     done < "$HA_RUN/failback-deployments"
     "${K[@]}" -n open5gs get pods -o wide
     "${K[@]}" -n ims get pods -o wide
     ```

     Require fresh ready pods on the preferred node. Accept the packet and registration gates before declaring failback complete. A failed restart or a missing Deployment needs diagnosis before starting another outage.

3. Deal with the replica fault before testing anything that could lose the primary. In the recorded drill the operator fetched the node, `failedAt` and current state of each named replica; it deleted only those on the gNB node with a failure timestamp and a state other than running. It then polled for four healthy volumes. In our lab the four replicas remained failed for about two hours and recovered to two copies in 45 seconds after the targeted repair. The replenishment wait was then shortened and rebuild concurrency set to two. The StorageClass still declares a 48-hour stale timeout. No evidence says a shorter replenishment wait alone prevents recurrence.

   For a new occurrence, capture the complete replicas table from §11.9 and compare against the affected volume. Read the failing replica's PVC/volume association and Longhorn condition. Confirm that the healthy authoritative replica is attached and running on the primary, there is a current backup and the returning node/disk is schedulable and has space. If Longhorn needs a new copy and a technician approves this exact repair, select only the reviewed failed, stopped resource in the isolated cluster. Re-fetch its properties immediately before the operation. Never remove the sole healthy/authoritative copy. Rebuild one reviewed batch at a time, verify it and repeat the packet and workload checks before continuing. After rebuilding, stop if the Longhorn state and replica count disagree. The observed symptom and repair are specific to that rollout, so take fresh evidence if a later version behaves differently. **Simulated** catch the issue with rfsim traffic baseline and replicas recorded together. **Cabled** repeat with live PHY workload when the fixture is protected. **OTA** record simultaneous physical cell and disk rebuild load without opening a second failure window.

4. Rehearse a true one-member loss separately. The production-strength test is loss of the primary while two other voters remain. On the survivor start the drill tool in `--mode observe-poweroff`. The tool observes and does not power off a machine. Record the exact loss time separately. The operator handles the power action from a tested console and confirms the primary is physically fenced. A network partition can leave a writer alive. Never force-detach a volume from an unfenced writer. For the separate storage gate, `cloud/storage/failover-drill.py baseline` records IDs and logical counts with `--check --writers-fenced`; `verify` also requires `--primary-fenced` and checks that all four accepted claims are attached on the gNB node with preserved counts. Use a fresh `--record` path and the reviewed `--primary` and `--gnb-node` variables.

   ```bash
   # on the surviving gNB node, start while the primary is Ready and writes are fenced
   HA_POWER_RUN=$(mktemp -d "$CH11_WORK/power-drill.XXXXXX")
   HA_STORAGE_DRILL=(python3 "$KIT/cloud/storage/failover-drill.py"
     --context "$HA_CONTEXT" --primary "$HA_PRIMARY_NODE" --gnb-node "$HA_GNB_NODE"
     --record "$HA_POWER_RUN/baseline.json" --writers-fenced --check)
   sudo env KUBECONFIG="$HA_KUBECONFIG" "${HA_STORAGE_DRILL[@]}" baseline
   ```

   You should see `Baseline recorded. Keep writes fenced`. Keep this shell with the baseline path. Run the observer from step 2 on the survivor in another terminal with `--mode observe-poweroff` and a new report. Only after confirming the authorised primary really is powered off, and Kubernetes marks it non-Ready, run:

   ```bash
   # on the surviving gNB node, after confirming the primary is physically fenced
   sudo bash "$KIT/cloud/k8s-base/ha/check.sh" --node "$HA_GNB_NODE" --allow-one-down
   sudo env KUBECONFIG="$HA_KUBECONFIG" "${HA_STORAGE_DRILL[@]}" verify --primary-fenced
   ```

   You should see `PASS healthy voting endpoints=2/3` and `PASS: all four critical claims attached on gnb-node; MongoDB/PyHSS counts match.` **Simulated:** prove recovery with the surviving rfsim pairs before conducting real-node/radio load. **Cabled:** test one same failure with the protected radio on a surviving host. **OTA:** repeat only in its own maintenance window, using a surviving authorised cell and the handset registration hook. Record FDD/TDD and hardware timing independently of the power failure.

   > **Not verified in our lab:** Confirm the failed node is fenced and retain the surviving service and storage checks during a controlled power-loss drill.

**Check.** Record first loss and restored times for node/API, critical pods, database attach and stable replica count, fresh NG and PFCP, UE registration and first successful packet, then IMS registration and application success. Accept only evidence from the current run. During a hard failure require the HA check's `PASS healthy voting endpoints=2/3; quorum=2; one leader; one cluster; API ready`. After recovery require 3/3 and two independently healthy copies again. Verify the same volume identities and logical counts, or a reconciled record of intentional writes. The two restored sites must still have separate identities and packet paths.

**If it goes wrong.** Alert on loss of a voter or disagreement about leader/cluster even if the API remains up, backup age, a critical volume on one live replica and stalled replica rebuild, DNS concentration/unreachability, one or both PFCP peers absent, SMF/AMF rebinder looping, lost current gNB associations, missing exporter targets, repeated tunnel moves and failure of a fresh subscriber traffic probe. The light stack evaluates `CriticalTargetDown` when a scrape stays down for 45 seconds and `CoreNGUnavailable` when the AMF gNB metric stays at zero or absent for two minutes. Chapter 12 covers delivery through Alertmanager, which groups and routes notifications. It does not automatically measure your two test UEs. The rollout lacked Longhorn replica scraping; add and validate that alert as part of Chapter 12 integration. Until then inspect the replica table during every drill. Missing core metrics once caused false alerts after rollout. Restore the specific metrics endpoint and its Service, then verify the scrape and a genuine positive sample. A primary-only dashboard being down does not itself mean the AMF is down.

> **With an AI agent.** Hand it sealed per-run reports, redacted logs, accepted baseline counts and a timeline of operator interventions. Allow read-only analysis of these files.
>
> ```text
> For each drill compare the single injected failure with quorum, replicas, placement, PFCP, fresh registration and first successful packet at each site. Flag missing or stale evidence. Separate measured time from the runbook's forecast. Do not drain, reboot, delete a replica, force-detach or start a radio.
> ```

## 11.11 Chapter gates, terms and hand-off

- [ ] Simulated cells used distinct gNB IDs, NCIs, PCIs, subscriptions and peer addresses. Each site passed NG Setup, RRC, PDU and traffic gates.
- [ ] The cabled budgets and closed fixture were verified, and the OTA passes were authorised and surveyed. Record mode-specific evidence and skip physical passes when the prerequisites are unavailable.
- [ ] The site registry and code revision were published before remote commands. Runbooks and monitored identities agree.
- [ ] Direct UDP or approved TCP fallback passed both directions. Any dual-hub move has its own measured evidence.
- [ ] All three stacked voters and node-local API proxies passed. Pod MTU, CoreDNS spread, placement and both storage copies were checked.
- [ ] Four claims were accepted with checksum, count and replica evidence. Originals and backups remain available for recovery.
- [ ] Drill evidence records the exact failure injected and the observed recovery. The next drill starts only after restoring redundancy.

**Terms introduced in this chapter.**

- 3GPP — the partnership that publishes cellular specifications.
- AllowedIPs — the WireGuard peer's outgoing selection and incoming decrypted-source filter.
- AMF, AUSF, SMF, SCP, UDM, UPF — network functions for access, authentication, sessions, service proxying, subscriber management and packet forwarding.
- API, TLS, CA, kubeconfig — service interface, protected connection, signing authority and cluster connection configuration.
- ARP, CIDR, DHCP, DNAT, IP-in-IP, MTU, NAT, VXLAN — neighbour discovery, prefix notation, dynamic addressing, destination translation, IP encapsulation, packet-size limit, address translation and a packet overlay.
- AVX2, glibc, OAI, SDR — CPU instructions, C runtime, OpenAirInterface software and software-defined radio.
- Backhaul, fronthaul, split-8, O-RAN 7.2x, O-DU, O-RU — core connection, local radio connection, time-domain sample split, frequency-domain radio split, processing unit and radio unit.
- Base64, JSON, SHA-256 — text encoding, structured data format and cryptographic digest.
- C/U/S/M planes, DPDK, PTP, grandmaster and boundary clock — fronthaul control, samples, time and management, fast packet processing and the components of timing distribution.
- Commit, push, fast-forward — record, publish and advance a Git revision with common history.
- Cordoning, draining, eviction, fencing, failover, failback — mark unschedulable, evacuate, remove, isolate writers, recover elsewhere and return workloads.
- CoreDNS, DNS, headless Service, kube-proxy, MetalLB, VIP — cluster resolver, naming system, endpoint-publishing service, packet forwarder, external address allocator and virtual IP.
- CPU reservation, role, taint, toleration, placement, anti-affinity — capacity planning and rules defining where pods and replicas can run.
- CSI, Helm, Longhorn, PVC, PV, StorageClass, replica — storage interface, chart manager, storage system, claim, volume, provisioning policy and copy.
- dB, dBm, coax, attenuator, RSRP, SNR, RF shield box, compression — relative and absolute power, cable, loss component, signal indicators, leakage enclosure and overload behaviour.
- DNN, PDU session, PLMN, MCC, MNC, TAC, TAI, GUAMI, slice, SST, SD — core service and identity selections and their component fields.
- FDD, TDD, SDL, SUL, UL, DL, FR1, FR2, NTN, mmWave, phased array — radio directions, band classes, satellite radio, millimetre waves and beam steering.
- gNB ID, NCI, PCI, timing advance, NR-ARFCN, PRB, SCS, point A, SSB, CORESET#0, PRACH, random access — cell identities and the coordinates, signals and actions that let a UE acquire the cell.
- GTP-U, NGAP, N2, N3, N4, N5, PFCP, SCTP, TCP, UDP, Xn — interfaces and transport protocols for the control and packet paths.
- HA, stacked etcd, quorum, voter, learner, HAProxy, loopback — service recovery design, replicated control state, majority, member types, local balancer and host-only address.
- Handshake, hub-and-spoke, relay, WireGuard, SSH, underlay, reverse-path filtering — tunnel topology, packet carriage and access checks.
- IMS, IPsec, SIP, RTP, P-CSCF, S-CSCF, RTPEngine, PyHSS, SMSC, VoNR, ViNR — signalling protection, call/message functions and media delivery.
- IQ, RRC, rfsim, RIC, E2, UE, UICC, UERANSIM, OTA, SA — samples, radio control, test modes, controller/interface, device, subscriber card and Standalone service.
- iSCSI, NFS, multipath — block transport, file sharing and related disk-path management.
- Prometheus, Grafana, exporter, pcap — metric collection, visualisation, exposure endpoint and packet capture.
- Kubernetes node, pod, Deployment, StatefulSet, DaemonSet, CronJob, static pod, Recreate — workload units, controllers, schedules and a replacement strategy.

**Sources.** See the hub tools under `core/`, site enrolment under `ran/site/`, the registry in `sites/registry.json` and the OAI reference configurations for the selected radio.

**Where we go next.** Chapter 12 turns these readiness and recovery measurements into ongoing monitoring, alerts and a fault playbook.

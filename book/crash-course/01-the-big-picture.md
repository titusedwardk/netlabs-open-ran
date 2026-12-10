# Lesson 1 — The big picture: 5G SA and O-RAN in one sitting

**You will have:** a working model of a 5G standalone network, the names on every arrow, a map of where each O-RAN unit runs in this testbed, and a map of the Kubernetes pods on the core server and the addresses that reach them.

**Time:** about two and a half hours of reading. No commands.

**Go deeper:** manual Chapter 1.

## 1.1 Three parts: the phone, the radio network and the core

A mobile network has three parts.

- The **UE (User Equipment)** is the subscriber's device: a phone, or a software phone such as OAI's `nr-uesoftmodem`. Its **SIM (Subscriber Identity Module)** holds the subscriber's identity and secret key.
- The **RAN (Radio Access Network)** is the base station and its radio. In 5G the base station is a **gNB (next-generation Node B)**. It handles the radio link and the strictly timed work of sending and receiving data.
- The **5GC (5G Core)** decides who may use the network, sets up data sessions and forwards the subscriber's packets to the internet or another data network.

**SA (Standalone)** means the 5G radio (**NR, New Radio**) connects to a 5G core with no 4G anchor. That is what this testbed builds. In this kit, **OAI (OpenAirInterface)** provides the gNB and the software UE, and **Open5GS** 2.7.5 provides the core. They are separate projects that meet at standard interfaces.

## 1.2 The core functions you will meet

The core is a set of small programs called **network functions (NFs)**. Each runs as a container on Kubernetes in namespace `open5gs`.

Table 1-1: The core network functions in this kit.

| Function | Full name | What it does here |
|---|---|---|
| AMF | Access and Mobility Management Function | Talks to the gNB; registers phones; tracks where they are |
| SMF | Session Management Function | Creates data sessions and tells the UPF how to forward them |
| UPF | User Plane Function | Forwards the subscriber's packets; the only kind of NF on the user-data path (this lab runs two UPFs) |
| AUSF | Authentication Server Function | Checks the phone's authentication answer, which the AMF relays, and derives the session keys; the UDM generates the challenge |
| UDM / UDR | Unified Data Management / Repository | Hold the subscriber profiles (stored in MongoDB) |
| NRF | Network Repository Function | The directory where NFs register and find each other |
| PCF | Policy Control Function | Decides quality-of-service policy, used later for voice |
| NSSF | Network Slice Selection Function | Chooses a network slice |
| SCP | Service Communication Proxy | Routes requests between NFs |
| BSF, SEPP | Binding Support Function / Security Edge Protection Proxy | Present in the chart; minor roles in this lab |
| WebUI | Open5GS web interface | Lets you view and add subscribers in a browser |

You need to remember three: the **AMF** (control), the **SMF** (sessions) and the **UPF** (packets). Most first faults sit at one of them.

## 1.3 The interfaces: the names on the arrows

A **reference point** is a named link between two functions. Learn these eight; logs and captures use them constantly.

Table 1-2: The interfaces used in this testbed.

| Name | Between | Protocol and port | Carries |
|---|---|---|---|
| Uu | UE and gNB | The radio link (or simulated samples) | Everything the phone sends and receives |
| N1 | UE and AMF | NAS messages, carried inside Uu and N2 | Registration and session requests |
| N2 | gNB and AMF | NGAP over SCTP, port 38412 | Control: gNB setup, UE context |
| N3 | gNB and UPF | GTP-U over UDP, port 2152 | The subscriber's packets, in a tunnel |
| N4 | SMF and UPF | PFCP over UDP, port 8805 | Forwarding rules |
| N6 | UPF and data network | Plain IP | Packets to the internet or to IMS |
| SBI | Between core NFs | HTTP/2, port 7777 inside the cluster (Open5GS's default, not a 3GPP number) | Service requests between NFs |
| E2 | gNB and near-RT RIC | E2AP over SCTP, port 36421 (FlexRIC's default; other RICs use other ports) | Measurements and controls (Lesson 6) |

**SCTP (Stream Control Transmission Protocol)** is a reliable message transport, like TCP but message-based. Firewalls that allow TCP and UDP often block it. **GTP-U (GPRS Tunnelling Protocol, User Plane)** wraps each subscriber packet in an outer UDP packet between the gNB and the UPF.

![Figure 1-1: The default lab and its real interfaces](../images/diagrams/ch01-overall-architecture.svg)

*Figure 1-1: The RAN host reaches the AMF, the two UPFs and the near-RT RIC at fixed lab addresses on the core server. The diagram uses the lab.env defaults.*

## 1.4 From power-on to the first packet

Every attach follows the same order. When something fails, find the first step that did not happen.

1. **The cell broadcasts.** The gNB sends a **synchronisation signal block (SSB)** and system information (**MIB**, then **SIB1**) that names the network.
2. **Random access.** The phone picks the cell and sends a preamble (**Msg1**). The gNB answers (**Msg2**), the phone identifies itself (**Msg3**) and the gNB resolves any collision (**Msg4**).
3. **RRC setup.** **RRC (Radio Resource Control)** is the radio control link between phone and gNB. It starts inside random access: Msg3 carries the phone's `RRCSetupRequest` and Msg4 carries the gNB's `RRCSetup`. The phone answers `RRCSetupComplete` and is in `RRC_CONNECTED`.
4. **Registration.** The phone sends a Registration Request to the AMF (N1, carried over Uu and N2).
5. **Authentication.** The AMF, AUSF and UDM run **5G-AKA**: both sides prove they share the SIM's secret key, without sending it.
6. **Security and accept.** Ciphering and integrity protection start; the AMF sends Registration Accept.
7. **PDU session.** The phone asks for a data session on a **DNN (Data Network Name)**, here `internet`. The SMF picks an address from `10.45.0.0/16` and programmes the UPF over N4.
8. **Packets.** Data flows phone → gNB → N3 → UPF → N6 → internet, and back.

![Figure 1-2: From cell search to the first packet](../images/diagrams/ch01-attach-sequence.svg)

*Figure 1-2: A schematic successful sequence, not a timed trace. Each step must succeed before the next can start. In full, the SMF talks to the UPF twice: it creates the session before the gNB is asked to set up resources, then gives the UPF the gNB's downlink tunnel address afterwards.*

A cell can broadcast while registration fails; a phone can register while data fails. Each step proves different things, so check them separately.

## 1.5 O-RAN in one page: CU, DU, RU and the RIC

In Open RAN, a gNB is commonly divided into three logical units. 3GPP itself defines two, the CU and the DU (TS 38.401); the RU comes from splitting the radio end further.

- The **CU (Central Unit)** runs the upper protocols: **RRC**, **PDCP (Packet Data Convergence Protocol)**, which handles ciphering, integrity protection, header compression and in-order delivery, and **SDAP (Service Data Adaptation Protocol)**, which maps the core's QoS flows onto data radio bearers. SDAP carries user data only; RRC and SDAP both sit directly on PDCP. It talks to the core over N2 and N3. It can be divided again into a control half, the **CU-CP**, and a user-data half, the **CU-UP**, joined by the **E1** interface.
- The **DU (Distributed Unit)** runs the time-critical layers: **RLC (Radio Link Control)**, the **MAC (Medium Access Control)** with its **scheduler**, which decides who transmits on which resources, and the **upper PHY** (coding and modulation). The CU and DU are joined by the **F1** interface.
- The **RU (Radio Unit)** converts samples to radio waves and drives the antenna. In O-RAN split 7.2x it also runs the **lower PHY**, which converts between frequency-domain symbols and time-domain samples: an inverse **FFT (Fast Fourier Transform)** on transmit and an FFT on receive.

A **functional split** is where you cut the processing chain. 3GPP lists eight options (TR 38.801). The **higher-layer split**, option 2, is the CU–DU cut, F1. The **lower-layer splits**, options 6 to 8 including O-RAN's 7.2x, cut between the DU and the RU. Two lower-layer splits matter here:

- **Split 8.** The cut is at the raw time-domain samples, so the whole PHY, upper and lower, runs before the cut. Commercial networks carry it over CPRI fibre between a baseband unit and a remote radio head. Here a USB **SDR (software-defined radio)** only converts samples to and from radio. This testbed uses split 8.
- **O-RAN split 7.2x.** The RU does the lower PHY itself, and the DU sends it frequency-domain data over Ethernet (**Open Fronthaul**), with precise network timing. This needs an O-RAN radio unit (**O-RU**). Manual section 6.16 covers it; we have not run one.

**O-RAN** also adds intelligent controllers:

- The **near-RT RIC (near-real-time RAN Intelligent Controller)** works on a 10 ms to 1 s timescale. Its applications are **xApps**. It talks over **E2** to **E2 nodes**: a CU, a DU or a whole gNB, never the RU.
- The **non-RT RIC** works above 1 s, inside the **SMO (Service Management and Orchestration)**. Its applications are **rApps**. It sends policy to the near-RT RIC over **A1**, and the SMO manages network functions over **O1**.

## 1.6 Where each unit runs in this testbed

This is the part most courses skip. In this build there is no separate CU box or DU box. One OAI program, `nr-softmodem`, runs the CU, the DU and the software half of the RU together on the RAN host. This is called a **monolithic gNB**. OAI still uses F1 and E1 messages inside the program, but as function calls, not network links.

![Figure 1-3: Where the CU, DU, RU and RIC run in this build](../images/diagrams/ch01-oran-units-in-our-build.svg)

*Figure 1-3: One nr-softmodem process holds the CU, the DU and the RU software. The SDR and RF chain complete the RU. The core and the near-RT RIC run on the core server.*

Table 1-3: Each O-RAN unit and where it runs.

| Unit | Runs in | You can see it in |
|---|---|---|
| CU (CU-CP and CU-UP) | `nr-softmodem` on the RAN host | The N2 link to the AMF and the N3 link to the UPF |
| F1 and E1 | Function calls inside `nr-softmodem` | `tr_n_preference = "local_RRC"` in the gNB file's `MACRLCs` block |
| DU | `nr-softmodem` on the RAN host | `MACRLCs` block (`tr_s_preference = "local_L1"`) and `L1s` block (`tr_n_preference = "local_mac"`) |
| RU, software part | `nr-softmodem`, on the host processor | `RUs` block; `local_rf = "yes"` |
| RU, hardware part | The SDR board and its RF chain and antenna | `bladeRF-cli -p` shows the board |
| Fronthaul | The USB cable; TCP port 4043 in simulation | Not O-RAN Open Fronthaul |
| E2 agent | Linked into `nr-softmodem` (built with `E2_AGENT=ON`) | `e2_agent` block |
| Near-RT RIC and xApps | FlexRIC on the core server, namespace `ric`, `10.10.0.247` | `kubectl -n ric get pods` |
| SMO, non-RT RIC, O1, A1 | Not deployed | — |
| 5G core | Open5GS on the core server, namespace `open5gs` | `kubectl -n open5gs get pods` |

Two consequences matter in practice:

- **One restart stops everything.** Stopping `nr-softmodem` stops the CU, the DU and the cell together.
- **Simulation is a fair rehearsal.** In simulation the RF simulator replaces only the SDR and the air. The CU, DU and RU software are the same as on air.

**A note on the word RU.** In pure split-8 terms the whole PHY, lower PHY included, runs on the host, and the radio unit is the RF hardware alone. OAI calls its host-side lower PHY an "RU" (the `RUs` block), and this course follows OAI's naming. So "RU, software part" means OAI's lower-PHY code, not a function of the SDR.

Lesson 4 shows you these blocks in your own files. Manual section 1.1.4 has the full table and the commands to split the CU and DU into separate processes.

## 1.7 Inside the core server: namespaces, pods and Services

Everything on the core server runs on **Kubernetes**. The gNB does not; it runs directly on the RAN host. Six words cover what you will see:

- A **container** is one program packaged with everything it needs. The package is a **container image**.
- A **pod** is one or more containers that share one network address. Most pods here hold one container.
- A **Deployment** keeps a pod running. If the pod dies, Kubernetes makes a new one.
- A **namespace** is a named group of pods, such as `open5gs`.
- A **node** is a machine in the cluster. This build has one: the core server, `core1`.
- A **Service** is a fixed name, and usually a fixed address, in front of a pod.

![Figure 1-4: The core server as Kubernetes runs it](../images/diagrams/ch01-pods-and-addresses.svg)

*Figure 1-4: Each chip is one pod. Orange pods have a fixed LAN address that the gNB or your browser uses. The gNB stays outside the cluster.*

Table 1-4: The namespaces and pods on the core server.

| Namespace | Pods | What they do | Added in |
|---|---|---|---|
| `open5gs` | `amf`, `smf`, `upf`, `nrf`, `scp`, `ausf`, `udm`, `udr`, `pcf`, `nssf`, `bsf`, `sepp`, `mongodb`, `webui` | The core functions of Table 1-1, their subscriber database and the WebUI | Lesson 3 |
| `ims` | `ims-core` (the IMS UPF, the P-CSCF and the media relay in one pod), `ims-icscf`, `ims-scscf`, `ims-pyhss`, `ims-mysql`, `ims-dns`, `netlabs-smsc`, `netlabs5g-backup-mirror` | Voice calls, SMS and the nightly database backups | Lesson 7 |
| `ric` | `nearrt-ric` (the RIC, two xApps and a metrics exporter in one pod) | The near-RT RIC | Lesson 6 |
| `monitoring` | `prometheus`, `grafana`, `loki`, `alloy`, `alertmanager`, `kube-state-metrics`, `node-exporter`, `netlabs5g-ops`, `netlabs5g-hub-exporter`, `netlabs5g-path-prober` | Measurements, logs, alarms and the Ops web page | Lesson 7 |
| `kube-system` | `kube-apiserver`, `etcd`, `kube-scheduler`, `kube-controller-manager`, `kube-proxy`, `coredns` | Kubernetes itself: its API, its state store, pod placement, Service forwarding and name lookup | Lesson 2 |
| `calico-system` | `calico-node`, `calico-typha`, `calico-kube-controllers` | Gives each pod an address and routes between pods. `tigera-operator` installs it | Lesson 2 |
| `metallb-system` | `controller`, `speaker` | Hands out the LAN addresses `10.10.0.240`–`250` and answers for them on the LAN | Lesson 2 |
| `local-path-storage` | `local-path-provisioner` | Creates disk space on `core1` for pods that keep data | Lesson 2 |
| `ran` | None | Reserved. The gNB runs outside the cluster in this build | Lesson 2 |

Real pod names add a random suffix, such as `open5gs-amf-5c9d7b-x2k4q`. The suffix changes every time the pod is replaced.

**Four kinds of address.** Most first faults on the core server come from using the wrong one.

1. **Pod address**, in `10.244.0.0/16`. Calico gives every pod its own address. A replaced pod gets a new one, after a crash, a restart or an upgrade. Never write a pod address into a configuration file.
2. **Service name and ClusterIP**, in `10.96.0.0/12`. A Service has a stable name and a stable virtual address. **CoreDNS** turns the name into that address, and **kube-proxy** forwards traffic to whichever pod is current. The core functions find each other this way. The SMF's configuration says `http://open5gs-scp-sbi:7777`, never an address. A short name works inside its own namespace. From another namespace, add the namespace: `open5gs-amf-ngap.open5gs`.
3. **Headless Service.** This kind has no virtual address; its name returns the pod's own address. It is used where the peer must see the real address: PFCP between the SMF and the UPF (`open5gs-upf-pfcp`), and SIP and Diameter inside the IMS. We learnt this the hard way. Through a ClusterIP, PFCP heartbeats failed and the SMF kept losing the UPF.
4. **LoadBalancer address**, from `10.10.0.240`–`250`. Pod and Service addresses work only inside the cluster. The gNB and your browser are outside it. **MetalLB** gives selected Services a fixed address on the lab LAN and answers for it from `core1`. That is why the gNB file can name `10.10.0.241` for the AMF for good, even though the AMF pod and its address change.

The phones' own addresses, `10.45.0.0/16` and `10.46.0.0/16`, are a fifth range. They live inside the UPF pods, not on the LAN (Lesson 2, Table 2-1).

**Follow one registration through the four kinds:**

1. The gNB on `ran1` opens SCTP to `10.10.0.241:38412`, a LoadBalancer address. MetalLB and kube-proxy deliver it to the AMF pod's current pod address.
2. The AMF asks the NRF, at the Service name `open5gs-nrf-sbi:7777`, where the AUSF and UDM are.
3. The UDM asks the UDR, and the UDR reads the subscriber from `open5gs-mongodb:27017`, another Service name.
4. For the data session, the SMF programs the UPF over PFCP. It uses `open5gs-upf-pfcp`, a headless Service, so it reaches the UPF pod's own address.
5. The UPF's N3 address, `10.10.0.242:2152`, reaches the gNB through the SMF and the AMF. The gNB sends the phone's packets there, to a LoadBalancer address again.

Lesson 3 shows each kind on your own cluster. Manual sections 1.6.6 to 1.6.9 have the full address plan.

## 1.8 Why Kubernetes, rather than installing the packages by hand

You can run Open5GS without Kubernetes. Its Ubuntu packages install each function as a **systemd** service (`open5gs-amfd`, `open5gs-smfd`, `open5gs-upfd` and so on), with MongoDB as one more. Everything runs on one machine. Out of the box, each function listens on its own loopback address: the AMF on `127.0.0.5`, the UPF on `127.0.0.7` and the NRF on `127.0.0.10`. A gNB on another machine cannot reach those. You must change the AMF and UPF addresses in `amf.yaml` and `upf.yaml` to a real one, then restart both services. That is a good way to learn Open5GS on one laptop. This kit runs much more than the core, on up to three machines, and that is where Kubernetes pays.

Table 1-5: The same jobs, by hand and on Kubernetes.

| Job | By hand: packages and systemd | On Kubernetes, in this kit |
|---|---|---|
| Install the core | Install the packages, then edit a configuration file for each function | One `helm install` from one values file (Lesson 3) |
| Find another function | Each file holds the other functions' fixed addresses | Names such as `open5gs-nrf-sbi`, which follow the pod |
| Let the gNB in | Edit the AMF and UPF to listen on the host's LAN address | MetalLB gives each a fixed LAN address |
| Run two UPFs, one for internet and one for IMS | Both want UDP port 2152, so you add a second host address and keep the two files apart | Each gets its own LAN address: `.242` and `.243` |
| Mix software | Open5GS, Kamailio (IMS), PyHSS, MySQL, FlexRIC and the monitoring tools share one system's libraries | Each pod carries its own pinned image |
| A function crashes, or starts before its database | systemd restarts it, if its unit says so | Kubernetes restarts it until its database is ready; the core settles by itself after a cold start |
| Cap memory | You set a limit on each unit yourself | Limits in the values file (Lesson 3) |
| Change, then undo | Edit files in place and keep your own copies | `helm upgrade`, then `helm rollback` to the previous release |
| See health and logs | `systemctl` and `journalctl`, one service at a time | `kubectl get pods` and `kubectl logs` for everything; Prometheus and Loki find new pods by themselves |
| Remove a test cleanly | Stop and delete each piece | Delete its namespace |
| Survive a dead server | Rebuild it | Pods restart on another node (manual Chapter 11; needs replicated storage) |

**What Kubernetes costs.**

- **More to learn, and more parts.** The API server, etcd, Calico, kube-proxy, CoreDNS and MetalLB can each fail. A fault may be in Kubernetes rather than in the 5G software. The MetalLB node label in Lesson 2 is one example.
- **Telecom protocols need care.** Kubernetes was built for web traffic. SCTP needs a kernel module on the node, and PFCP needed a headless Service.
- **It uses resources.** The control plane, Calico and monitoring take CPU and memory that a bare install would not. That is part of why the core server needs 8 cores and 16 GB (Lesson 0).
- **Stored data is the weak point.** A pod can move in seconds, but its database cannot, unless the storage is replicated. Replicated storage brings its own failures after power cuts (manual Chapter 11).
- **The gNB stays outside.** It needs dedicated CPU cores on a strict schedule and direct access to the USB SDR. A container could give it both, but that adds tuning and gains little for one cell. So `nr-softmodem` runs directly on the RAN host.

## 1.9 Identities: MCC, MNC, IMSI, ICCID and the rest

Most attach failures that are not radio faults are identity mismatches. Learn these well.

**The network code.** A **PLMN (Public Land Mobile Network)** is one operator's network. Its identity is an **MCC (Mobile Country Code)**, three digits naming a country, plus an **MNC (Mobile Network Code)**, two or three digits naming a network in that country. `001/01` is reserved for test networks, which is why this lab uses it: it clashes with no real operator, and the phones we tested accept it. The MNC's **length** is part of the value: `01` and `010` are different networks.

**The subscriber.** An **IMSI (International Mobile Subscriber Identity)** is the PLMN followed by the **MSIN (Mobile Subscription Identification Number)**, the subscriber's number inside that network. It has at most 15 digits:

```text
001        01        0000000101
MCC        MNC       MSIN
\_ PLMN 001/01 _/
\________ IMSI 001010000000101 = SIM1 ________/
```

Nothing in the digits shows where the MNC ends. The phone reads the MNC length from the SIM's `EF.AD` file, and the gNB from its `mnc_length` setting.

**5G names for the subscriber.** The permanent identity is the **SUPI (Subscription Permanent Identifier)**, here the IMSI, written `imsi-001010000000101` in core logs. Before registration the phone sends a **SUCI (Subscription Concealed Identifier)**: the PLMN in clear and the MSIN encrypted with the network's public key. This lab uses the **null scheme**, which sends the MSIN in clear. After registration the AMF hands out a temporary **5G-GUTI (5G Globally Unique Temporary Identifier)**, so the permanent identity need not be sent again. The GUTI is the AMF's identity (the **GUAMI**: PLMN plus AMF Region, Set and Pointer) plus a 32-bit **5G-TMSI**.

**Three numbers people confuse.**

- The **ICCID (Integrated Circuit Card Identifier)** names the plastic card. It is printed on the card, is usually 19 or 20 digits starting `89`, and ends in a check digit. Nothing in the network checks it; it is for your inventory.
- The **IMSI** names the subscription. The core authenticates it.
- The **MSISDN (Mobile Station International Subscriber Directory Number)** is the phone number. Only calls and SMS use it (Lesson 7).

Changing one never changes the others. The phone's own hardware identity is different again: the **IMEI (International Mobile Equipment Identity)**, 15 digits, which the network does not use for access in this lab.

Table 1-6: Every identifier and key you will meet, with the lab.env defaults.

| Identifier | What it identifies | Lab value | Lives in | Checked by |
|---|---|---|---|---|
| MCC / MNC (PLMN) | The network | `001` / `01` (`$MCC`, `$MNC`) | SIM (inside the IMSI, plus `EF.AD`), gNB file, core, phone APN | Phone, gNB, AMF |
| MSIN | The subscriber within the network | `0000000101` for SIM1 | SIM, core | Core, via the IMSI |
| IMSI / SUPI | The subscription | `$SIM1_IMSI` `001010000000101`, SIM2 `...102`, SIM3 `...103` | SIM `EF.IMSI`, core record, OAI UE file | AUSF and UDM |
| SUCI | The SUPI as sent before registration | Null scheme: MSIN in clear | Calculated by the phone | Turned back into the SUPI by the UDM's SIDF |
| 5G-GUTI | The subscriber, temporarily | From the AMF's first GUAMI (region 2, set 1) | AMF, the phone's memory | AMF |
| ICCID | The physical card | Read it from the card | SIM `EF.ICCID`, printed on the card | Not the 5G core; here it is only for inventory (billing and eSIM systems do use it) |
| MSISDN | The phone number | `$SIM1_MSISDN` `100101` | Core record | IMS and SMS |
| IMEI | The phone hardware | Not configured | The phone | Not used for access here |
| K and OPc | The secret key, and the operator key derived from it (OPc = f(K, OP)), 32 hex digits each | `$SIM_K`, `$SIM_OPC` (public test values) | SIM (unreadable) and core | The SIM and the core, during 5G-AKA |
| AMF field | A 4-hex-digit field in the authentication token | `8000` | SIM and core | The core puts it in the token; the SIM checks it |
| SQN | Counter that stops replayed challenges | Advances with each 5G-AKA run | SIM and core | SIM and core |
| ADM, PIN, PUK | Card admin code; user PIN; unblock code | From the card vendor; private | The card | The card |
| TAC (and TAI) | Tracking area (TAI = PLMN + TAC) | `1` | gNB file, AMF | AMF |
| gNB ID | The base station | `0xe00` (`0xe0f` for the simulated gNB) | gNB file | AMF |
| NR Cell Identity | The cell, 36 bits; by design its leading bits are the gNB ID | `12345678` (see the note below) | gNB file, broadcast in SIB1 | Phone, AMF |
| PCI | The cell's number in its sync signals, 0–1007 | `0` | gNB file | Phone |
| S-NSSAI (SST/SD) | The network slice | `1` / `000001` | gNB file, core, subscriber, UE request | AMF, SMF |
| DNN | The data network | `internet`, `ims` | Subscriber, SMF, phone APN | SMF |
| SPN / network name | Text shown on the phone | `$NETWORK_NAME` | SIM, AMF | Nobody; display only |

**Two traps in the names.** “AMF” means both the Access and Mobility Management Function and the Authentication Management Field (`8000`). “TAC” means both the Tracking Area Code and the Type Allocation Code, the first eight digits of an IMEI.

**The gNB ID and the cell identity do not line up here.** By design the NR Cell Identity starts with the gNB ID. Our defaults keep OAI's sample values: `nr_cellid = 12345678` is `0xBC614E`, which does not start with `0xe00`. OAI leaves the two independent and Open5GS accepts it, so the lab works. If you check the bits, that is why they disagree. In a network you plan for real, build the cell identity from the gNB ID followed by a local cell number.

**One value, many spellings.** Each file has its own type rules, so 001/01 looks different in each:

Table 1-7: How the PLMN 001/01 is written in each place.

| Where | Written as |
|---|---|
| `lab.env` | `MCC=001`, `MNC=01` |
| Open5GS values | `mcc: "001", mnc: "01"` (quoted strings) |
| OAI gNB file | `mcc = 1; mnc = 1; mnc_length = 2;` (integers plus a length) |
| SIM card | IMSI beginning `00101` in `EF.IMSI`, `mnc_len` 2 in `EF.AD` |
| OAI UE file | `imsi = "001010000000103";` |
| Phone APN | MCC `001`, MNC `01` |
| IMS domain | `ims.mnc001.mcc001.3gppnetwork.org` (MNC padded to three digits) |

Never copy one file's spelling into another. Leading zeros dropped from a string field, or a wrong `mnc_length`, quietly creates a different network.

**Try it.** Split SIM1's IMSI with plain shell:

```bash
# on any machine with lab.env
source ~/lab.env
printf 'MCC=%s MNC=%s MSIN=%s\n' "${SIM1_IMSI:0:3}" "${SIM1_IMSI:3:${#MNC}}" "${SIM1_IMSI:$((3 + ${#MNC}))}"
```

You should see `MCC=001 MNC=01 MSIN=0000000101`.

The core, the gNB, the SIM and the phone must agree on the PLMN (with its MNC length), the slice and the DNN, and the SIM's IMSI, K and OPc must match the core's record. Manual section 1.7.4 has the full table with formats.

## 1.10 Three test modes, two duplex modes

Every RAN step in the manual exists in three **test modes**:

- **Simulated.** Software replaces the radio link. Nothing transmits. Lessons 3, 4 and 6.
- **Cabled (conducted).** Real radios joined by cables and attenuators, or a phone in a shielded box.
- **Over the air (OTA).** Real antennas. Only with written authorisation.

**FDD (Frequency Division Duplex)** sends uplink and downlink on two separate frequencies. **TDD (Time Division Duplex)** shares one frequency and takes turns. The lab cell is band **n1**, which is FDD: downlink 2164.85 MHz, uplink 1974.85 MHz, 10 MHz wide. The manual also builds an **n78** TDD cell in simulation.

## 1.11 Check yourself

1. A phone shows full signal bars but no data. Which steps in section 1.4 have certainly worked, and which have not?
2. Which interface would you capture to see a Registration Request, without a radio receiver?
3. Your gNB log says it connected to the AMF, but no phone registers. Is the fault on N2 or N3?
4. In this testbed, which process must you restart to restart the DU?
5. Which O-RAN interface carries KPM measurements, and what port does it use?
6. You move a SIM card from one phone to another. Which of ICCID, IMSI, MSISDN and IMEI change?
7. A gNB file has `mcc = 1; mnc = 1; mnc_length = 3;`. Which PLMN does the cell broadcast, and will SIM1 register?
8. The AMF pod crashed and came back with a new pod address. What must you change in the gNB file?
9. Why is `open5gs-upf-pfcp` a headless Service, when most Services have a ClusterIP?

**Answers.** (1) Only the broadcast is certain: the bars measure the cell's sync signals, and a phone shows them even when idle or on emergency-only service. If it also shows the network name and a 5G icon, registration probably worked too. The PDU session, N3/N6 forwarding or the phone's data settings are unproven. (2) N2: NAS messages travel inside NGAP between gNB and AMF. (3) Neither is proven faulty: N2 works. Look at the broadcast, random access, RRC and registration steps, and at identity mismatches. (4) `nr-softmodem`, which also restarts the CU and the RU software. (5) E2, SCTP port 36421. (6) Only the IMEI: it belongs to the phone. The ICCID and IMSI travel with the card, and the MSISDN is tied to the IMSI in the core. (7) 001/001, a different network from SIM1's 001/01, so SIM1's phone will not select it. Set `mnc_length = 2`. (8) Nothing. The gNB uses `10.10.0.241`, the MetalLB address, which stays put while the pod behind it changes. (9) PFCP must reach the UPF pod's own address. Through a ClusterIP its heartbeats failed and the SMF kept losing the UPF.

> **With an AI agent.** Ask an agent to quiz you: “Ask me ten questions on the 5G SA attach sequence, the CU, DU and RU placement and the pod map in this lesson, one at a time, and correct my answers using only this lesson's text.” Agents are good tutors for vocabulary. Check any claim about this testbed against the tables above, not against the agent's general knowledge.

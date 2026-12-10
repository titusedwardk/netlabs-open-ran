# Chapter 3 — The 5G core: Open5GS on Kubernetes

```bash
# on every host, in every terminal used for this chapter
source ~/lab.env      # every terminal, every host, every chapter
```

**At the end of this chapter:** you will have Open5GS 2.7.5 running in the `open5gs` namespace, stable packet-forwarding control, a core signalling endpoint reachable from the radio host, and three test subscribers. Each subscriber will already have the internet and multimedia-service subscription and call-policy records needed later. The multimedia subsystem itself is installed in Chapter 9. You will also know how to inspect the core without mistaking a running container for a working mobile network.

**Time needed:** allow a day for reading, reviewing the generated configuration, installing the core and completing the subscriber exercises. This is a planning allowance, not a measured deployment time. Obtaining trusted deployment software and container images for an offline machine can take additional preparation. Reserve an uninterrupted three-minute observation for the forwarding-control gate.

**Hardware needed:** the core server and administration workstation prepared in Chapter 2, their lab network, and the separate RAN host for the transport check. No radio, card reader or handset is needed. **RAN (Radio Access Network)** means the base-station side of the mobile network. A **host** is a computer; the **workstation** is your administration computer. The book's default remains one core server on the isolated lab **LAN (Local Area Network)**.

**Depends on:** Chapters 0–2. In particular, pass section 2.5's profile/render gate, section 2.8's cluster gate, section 2.9's workstation access gate if using the cluster client there, and section 2.11's direct-LAN route gate. For the optional tunnel arrangement, retain section 2.12's selected packet-size limit instead. Commands below are reader commissioning instructions. They were not executed against a live core while this chapter was written offline.

**Test modes.** **Simulated** means software replaces the UE/base-station radio path. **UERANSIM** is the simulator used for this chapter's core acceptance: it implements a software **UE (User Equipment)** and **gNB (next-generation Node B)**, the subscriber and base-station roles, but no radio **PHY (physical layer)**. **OAI (OpenAirInterface)** supplies the waveform-level simulator used next in Chapter 4. **Conducted** means real radio signals run through attenuated cables or a screened phone enclosure. **OTA (over the air)** means antennas radiate into the environment. **FDD (Frequency Division Duplex)** uses separate frequencies for the two directions; **TDD (Time Division Duplex)** uses separate times. Our hardware baseline is band n1 FDD; Chapter 4's n78 TDD variant leaves this core acceptance unchanged.

**SDR (software-defined radio)** is radio hardware driven substantially by software. **RF (radio frequency)** means the physical signal. **iperf3** generates and receives a measured traffic stream; **gain** controls signal level, **attenuation** reduces it and **backoff** reduces digital transmit amplitude.

Table 3-1: Test modes for core acceptance and its later physical repetition. UERANSIM needs no physical RAN, radio licence or SDR.

| Mode | What you need | What changes in the commands (flags, gains, config file) | Proves | Does not prove |
|---|---|---|---|---|
| Simulated | Chapter 2 cluster and the vendored `cloud/ueransim/chart` image/dependencies | Sections 3.7.3–3.7.5 install the local chart with one UE process; `ping -I uesimtun0` and `iperf3 -B "$UERANSIM_UE_IP"` force subscriber traffic. OAI's separate Chapter 4 path adds `--rfsim`. | Authentication, registration, packet-session control and real forwarding through the core. | OAI PHY, SDR timing, RF or handset interoperability. |
| Cabled / conducted | Chapter 6 gNB plus Chapter 7 software UE, or screened phone; protected RF paths | Retire the UERANSIM release first. Hardware OAI removes `--rfsim`/simulator-address flags, uses gNB `'--RUs.[0].sdr_addrs' "*:serial=$SDR_SERIAL"` and UE `--usrp-args "*:serial=$UE_SDR_SERIAL"`, and calibrated cabled gains. OAI ping becomes `ping -I oaitun_ue1 "$INTERNET_GW"`; bind iperf to that interface's assigned address. | Core acceptance with the actual radio/driver path. | OTA coverage and external interference. |
| Over the air | Authorised and surveyed site, suitable antennas and supported phone/UE | Same hardware backend; Chapter 6 uses `5g-up --tx-att "$TX_ATT" --rxgain "$RX_GAIN" --backoff "$TX_BACKOFF_DB"`. Authorised gains/antenna chain replace conducted settings. | Core service through the tested physical cell and device. | Another site's RF performance or another duplex configuration. |

Section 1.8.7 gives both-direction budgets, component ratings, empty-until-measured cabled gain variables and calibration. Its illustrative `0 dBm - 60 dB - 2 dB = -62 dBm` is an assumed calculation, not our measured receiver input. No conducted run is recorded.

## 3.1 Understand the functions before installing them

**What we are doing.** We are building a **5GC (5G Core)**, the subscriber, access, session, policy and packet-forwarding part of a **5G (fifth-generation mobile)** network. **Open5GS** is the open-source implementation used here. **SA (Standalone)** means that the 5G radio connects to a 5G core without a 4G anchor. A **UE (User Equipment)** is a subscriber device: a phone, tablet or software UE. A **gNB (next-generation Node B)** is its 5G base station.

A **network function (NF)** is a logical service with a particular mobile-network responsibility. Open5GS supplies separate NF programs. **Kubernetes** manages their container workloads. A **container** is an isolated process environment sharing its host's kernel; a **container image** is the packaged filesystem and metadata used to create it. A **pod** is Kubernetes' group of containers sharing networking and other resources. A **node** is a cluster machine. A **namespace** groups Kubernetes object names and administration; `open5gs` is the namespace here.

**Why.** The core has several success boundaries. A phone can register while session creation fails. A session can exist while packets cannot reach the advertised UPF. A phone can browse while call policy is absent. Understanding which function owns each boundary lets us test it directly. Restarting every pod whenever one gate fails discards useful evidence and can introduce a second failure.

### 3.1.1 Access, identity and persistent subscriber data

The **AMF (Access and Mobility Management Function)** manages UE registration, reachability and mobility. **Registration** establishes the UE's access relationship with the core. **N1** is the logical UE–AMF signalling relationship. Its **NAS (Non-Access Stratum)** messages travel through the gNB; an unregistered phone does not open an ordinary IP connection straight to AMF. **N2** is gNB–AMF control signalling. **NGAP (Next Generation Application Protocol)** carries it over **SCTP (Stream Control Transmission Protocol)**, a reliable message transport, to destination port 38412. An SCTP **association** is the transport relationship between peers.

The **AUSF (Authentication Server Function)** provides authentication services. **Authentication** proves possession of the expected subscriber credentials. **UDM (Unified Data Management)** supplies subscriber-management and authentication-related logic. **UDR (Unified Data Repository)** exposes the stored subscriber/policy data service. **MongoDB** is the document database beneath Open5GS's persistent records. A database **document** is a structured record; a **collection** groups documents. `open5gs.subscribers` holds subscriptions. The UDR is an NF, whereas MongoDB is a storage engine. They are not interchangeable names.

**WebUI (web user interface)** is the browser application for administering those records. It is not an NF carrying the phone's application traffic. Creating a WebUI subscriber does not programme a card, and displaying that record proves neither authentication nor radio coverage. A **SIM (Subscriber Identity Module)** carries the corresponding subscriber identity and authentication material. Chapter 8 programmes and verifies the actual cards.

The database also contains WebUI account records in `accounts`. A **subscriber** is an identity authorised to use the network. Subscriber authentication keys and operator login passwords serve different purposes. Do not change subscriber authentication material to change the WebUI password. MongoDB's persistent storage must survive replacement of the pod. A **PVC (PersistentVolumeClaim)** requests that storage; a **StorageClass** selects its provisioner. Chapter 2 installed **local-path**, the provisioner which creates storage on one node. This chapter does not turn that disk into replicated storage. Chapter 11 addresses node failure and migration.

### 3.1.2 Sessions, forwarding and discovery

The **SMF (Session Management Function)** creates and controls **PDU (Protocol Data Unit) sessions**, the UE's packet-service associations with selected data networks. The **UPF (User Plane Function)** forwards the application packets. The **control plane** manages state and instructions; the **user plane** carries application data. The SMF controls the UPF rather than forwarding each web packet through itself.

**N4** is SMF–UPF control. **PFCP (Packet Forwarding Control Protocol)** uses **UDP (User Datagram Protocol)** port 8805 for association, heartbeats and packet-handling rules. UDP carries independent datagrams. A **heartbeat** checks that a peer remains reachable. **N3** is gNB–UPF user traffic. **GTP-U (GPRS Tunnelling Protocol, User Plane)** encapsulates it over UDP 2152; **GPRS (General Packet Radio Service)** is the historical name retained in the expansion. **Encapsulation** wraps an inner packet in outer protocol headers. **N6** is UPF–data-network connectivity; it is not one universal application port.

The **NRF (Network Repository Function)** registers NF profiles and answers discovery requests. A **profile** describes an NF's identity, supported services and endpoints. **SBI (Service-Based Interface)** is the core's service API style; an **API (application programming interface)** defines programmatic requests and responses. Here these exchanges use **HTTP/2 (Hypertext Transfer Protocol version 2)**, commonly on internal port 7777. **TCP (Transmission Control Protocol)** provides the reliable byte-stream transport below HTTP. **SCP (Service Communication Proxy)** routes service requests and can handle delegated discovery through NRF.

The actual configuration is mixed, deliberately. AMF's `sbi.client.nrf.enabled` is true and its SCP client is false: it talks directly to NRF. SMF's complete custom configuration points at `http://open5gs-scp-sbi:7777`. The chart's SCP configuration points to NRF. Other default service-based NFs commonly use SCP. Do not impose one imagined route on every function. Read each rendered configuration. NRF registrations are service discovery, not a count of attached phones.

A Kubernetes **Service** gives a stable name and access abstraction for pod endpoints. **DNS (Domain Name System)** resolves names. Kubernetes DNS lets `open5gs-scp-sbi` resolve inside the same namespace. A **ClusterIP** Service normally supplies a virtual cluster-internal address. A **headless Service** has `clusterIP: None`; DNS returns endpoint addresses instead. That difference is decisive for PFCP in section 3.4.

### 3.1.3 Policy, slicing and deliberately idle functions

The **PCF (Policy Control Function)** makes policy decisions for sessions. The **BSF (Binding Support Function)** supplies session/policy binding information. The **NSSF (Network Slice Selection Function)** supports selection of a **network slice**, a logically selected service grouping. A slice identifier does not itself reserve radio capacity. **SEPP (Security Edge Protection Proxy)** protects inter-network service signalling in roaming arrangements. The root chart enables SEPP by default; it can therefore appear among the pods even though this isolated lab does not build roaming.

The **IMS (IP Multimedia Subsystem)** provides phone call and multimedia signalling in Chapter 9. Its **P-CSCF (Proxy Call Session Control Function)** is the phone-facing proxy. It also acts as an **AF (Application Function)**, supplying application requirements to PCF through **N5**, the AF–PCF policy relationship. **PCC (Policy and Charging Control)** rules describe permitted traffic treatment. The IMS subscription needs two media PCC rules before calls are attempted. Ordinary internet access does not exercise them.

![Figure 3-1: Open5GS functions and the lab interfaces](images/diagrams/ch03-core-interfaces.svg)

*Figure 3-1: SBI stays inside Kubernetes. MetalLB exposes AMF N2 at 10.10.0.241 and internet N3 at 10.10.0.242. IMS N3 at 10.10.0.243 is reserved for Chapter 9. N4 uses direct pod endpoints; N6 has different internet and IMS behaviour.*

**MetalLB** supplies external addresses for Kubernetes **LoadBalancer** Services on this LAN. Its addresses are service destinations, not new physical servers. **IP (Internet Protocol)** addresses the packets. The server is `$CORE_NODE_IP`; the AMF service is `$AMF_N2_IP`. A **port** selects a transport endpoint within an address. A **CIDR (Classless Inter-Domain Routing)** prefix such as `10.244.0.0/16` describes an address range. Pod addresses come from `$POD_CIDR` and can change when pods are replaced. They must not be copied into a permanent RAN configuration.

> **With an AI agent.** Give it the public values template, the chart and Figure 3-1. Read-only source access is enough for this explanation.
>
> ```text
> Trace UE registration, an internet packet and a future IMS policy request through the named Open5GS functions. Identify each interface, transport, port and address family from local configuration. Explain direct NRF versus SCP discovery. Do not contact the cluster, inspect subscriber records, restart anything or run a gNB. Return source paths and any unconfirmed link in the trace.
> ```
>
> You should be able to explain why neither AMF nor SMF forwards each web packet before accepting the diagram.

## 3.2 Read and render the values contract

**What we are doing.** We are tracing the kit's **template**, a configuration containing replacement fields, through **rendering**, substitution of concrete site values. **Helm** renders and manages Kubernetes resource packages. A **chart** is such a package; a **release** is its installed instance. **YAML** is the indentation-based configuration format used here. Helm **values** are inputs to chart templates, not necessarily literal Open5GS configuration keys.

**Why.** `cloud/open5gs/chart/Chart.yaml` says `version: 2.3.4` and `appVersion: 2.7.5`. Chart and application versions are different. We **vendor** the chart by keeping its templates and subcharts in the kit. That lets us review exactly what keys it consumes and render without fetching a chart registry. Fault O1 came from a tutorial's unavailable chart version. Fault O14 came from setting keys bypassed by a full custom configuration. Neither is solved by guessing another spelling.

Vendoring the chart does not archive its container images. Some MongoDB image tags remain mutable. A **tag** is an image label; a **digest** identifies content. `images/images.lock` records digest references, and [Chapter 12](12-operations-monitoring-and-troubleshooting.md) explains archive loading on every node. Use the reviewed image set for this edition; a fresh pull of `latest` is not a reproducible substitute. The WebUI init container separately uses `bitnamilegacy/mongodb:4.4.1`; do not assume its presence means the main MongoDB container uses that same image.

**Before you start.** The profile from section 2.5 exists at `$KIT/site/$SITE.env`, generated from the book variables. Do not substitute the historical as-built profile. The profile maps `$CORE_NODE_NAME` and `$CORE_NODE_IP` to the kit's control-plane names and maps the single worker role to that same server. **Control plane**, in this Kubernetes context, means the cluster-management components, distinct from mobile-network signalling. The renderer's internal field names are a file schema, not new book environment variables.

**Steps.**

1. Inspect the two versions and render the trusted profile. **Source** means execute shell text in the current shell; source only your reviewed `lab.env`. The renderer executes its profile too. This command replaces the site's generated directory, so perform it before the later chapter overlay and do not keep unique edits there.

```bash
# on the core server
source ~/lab.env
cd "$KIT"
sed -n '/^appVersion:/p;/^version:/p' cloud/open5gs/chart/Chart.yaml
scripts/render.sh "site/$SITE.env"
```

You should see:

```text
appVersion: 2.7.5
version: 2.3.4
```

The renderer then prints `rendered mylab ->` followed by the generated absolute path for the defaults and a file listing. Those paths vary with `$KIT` and `$SITE`. Its source contains these real lines, shown for reading:

```bash
set -a; . "$SITE"; set +a
r() { envsubst "$VARS" < "$1" > "$2"; }
r "$ROOT/cloud/open5gs/values/5gSA-values.yaml.tmpl"    "$OUT/open5gs/5gSA-values.yaml"
```

`set -a` exports profile assignments to child processes; `envsubst` replaces only the variables in the script's explicit allowlist. The renderer also has outside DNS fallback defaults, which are not resolver recommendations. Chapter 2's profile generator sets both internal fields `UE_DNS` and `UE_DNS_SECONDARY` from `$LAB_DNS`, so the book render uses the lab router. Loading `lab.env` alone without generating that profile would not establish this mapping.

2. Read the entire rendered values file locally. It contains no subscriber keys:

```bash
# on the core server
cat "$KIT/rendered/$SITE/open5gs/5gSA-values.yaml"
```

You should see the following effective YAML for unmodified LAN defaults, before section 3.3's additions. Comments have been omitted here; every active block is retained. Historical test-network constants are labelled in the explanation below. These are outputs to compare, not a second file to maintain.

```yaml
hss:
  enabled: false
mme:
  enabled: false
pcrf:
  enabled: false
smf:
  config:
    pcrf:
      enabled: false
  customOpen5gsConfig:
    logger:
      level: info
    global:
      parameter:
        no_pfcp_rr_select: true
    smf:
      sbi:
        server:
          - dev: eth0
            port: 7777
        client:
          scp:
            - uri: http://open5gs-scp-sbi:7777
      pfcp:
        server:
          - dev: eth0
        client:
          upf:
            - address: open5gs-upf-pfcp
              dnn: [internet]
            - address: ims-upf-pfcp.ims.svc.cluster.local
              dnn: [ims]
      gtpc:
        server:
          - dev: eth0
      gtpu:
        server:
          - dev: eth0
      session:
        - subnet: 10.45.0.0/16
          gateway: 10.45.0.1
          dnn: internet
        - subnet: 10.46.0.0/16
          gateway: 10.46.0.1
          dnn: ims
      dns:
        - 10.10.0.1
        - 10.10.0.1
      p-cscf:
        - 10.46.0.1
      mtu: 1400
      ctf:
        enabled: auto
sgwc:
  enabled: false
sgwu:
  enabled: false
amf:
  config:
    sbi:
      client:
        nrf:
          enabled: true
        scp:
          enabled: false
    guamiList:
      - plmn_id: {mcc: "001", mnc: "01"}
        amf_id: {region: 2, set: 1}
      - plmn_id: {mcc: "999", mnc: "70"}
        amf_id: {region: 2, set: 1}
    taiList:
      - plmn_id: {mcc: "001", mnc: "01"}
        tac: [1]
      - plmn_id: {mcc: "999", mnc: "70"}
        tac: [1]
    plmnList:
      - plmn_id: {mcc: "001", mnc: "01"}
        s_nssai:
          - {sst: 1, sd: "0x000001"}
      - plmn_id: {mcc: "999", mnc: "70"}
        s_nssai:
          - {sst: 1, sd: "0x000001"}
          - {sst: 1, sd: "0x000002"}
nrf:
  config:
    servingList:
      - plmn_id: {mcc: "001", mnc: "01"}
      - plmn_id: {mcc: "999", mnc: "70"}
nssf:
  config:
    nsiList:
      - {uri: "", sst: 1, sd: "0x000001"}
      - {uri: "", sst: 1, sd: "0x000002"}
webui:
  ingress:
    enabled: false
populate:
  enabled: false
upf:
  config:
    upf:
      pfcp:
        dev: eth0
        advertise: open5gs-upf-pfcp
      gtpu:
        dev: eth0
        advertise: 10.10.0.242
    subnetList:
      - subnet: 10.45.0.0/16
        gateway: 10.45.0.1
        dnn: internet
        dev: ogstun
        mask: 16
        createDev: true
        enableNAT: true
```

3. Work through every block before installing it. The following subsections explain all active leaves; indentation associates each leaf with the function that consumes it.

### 3.2.1 Disable the unused 4G functions

`hss.enabled: false`, `mme.enabled: false`, `pcrf.enabled: false`, `sgwc.enabled: false` and `sgwu.enabled: false` disable the chart's **4G (fourth-generation mobile)** functions. **HSS (Home Subscriber Server)** is the older-generation subscriber service; **MME (Mobility Management Entity)** manages **LTE (Long Term Evolution)**, the 4G radio technology; **PCRF (Policy and Charging Rules Function)** is the older policy function; **SGW-C/SGW-U (Serving Gateway Control/User Plane)** are split serving-gateway functions. Their presence in a combined chart does not make them prerequisites for SA.

`smf.config.pcrf.enabled: false` also remains necessary. The SMF Deployment template reads it to decide whether to expose the older Diameter-related port and configuration. **Diameter** is the signalling protocol used by several older mobile interfaces. Supplying `customOpen5gsConfig` bypasses the SMF configuration-file template, but does not bypass the Deployment template. A **Deployment** is the controller maintaining replaceable application pods. This is why removing apparently redundant values without reading both templates can change behaviour.

### 3.2.2 The complete SMF configuration

`smf.customOpen5gsConfig` is the entire `smf.yaml` body. In `cloud/open5gs/chart/charts/open5gs-smf/templates/configmap.yaml`, the real choice is:

```text
    {{- if .Values.customOpen5gsConfig }}
    {{ toYaml .Values.customOpen5gsConfig | nindent 4 }}
    {{- else }}
{{ tpl (.Files.Get "resources/config/smf.yaml") . | indent 4 }}
```

A **ConfigMap** is a Kubernetes object storing non-secret configuration. `toYaml` serialises the supplied object; `nindent 4` indents it beneath the ConfigMap key. Only the `else` branch renders the chart's normal `smf.config.*` fields. Therefore changing `smf.config.mtu` or `smf.config.subnetList` will not change this installed SMF. Set the leaves inside the custom body. The normal template has one UPF client entry and no active configurable P-CSCF list; this custom body supplies both required extensions.

`logger.level: info` selects informational logging. `global.parameter.no_pfcp_rr_select: true` prevents fallback selection of a UPF whose DNN list does not match the request. **DNN (Data Network Name)** names a requested packet service. The book uses `$DNN_INTERNET=internet` and `$DNN_IMS=ims`. The kit currently hard-codes those two strings in several files: changing the environment names alone does not rename the service throughout the system.

Under `smf.sbi.server`, `dev: eth0` selects the pod interface and `port: 7777` the listening port. This `eth0` is inside the pod, not your physical `$CORE_IF`. `client.scp` is a list because the configuration supports peer entries; `uri` is the service address for SCP. A **URI (Uniform Resource Identifier)** names that endpoint. Its `http` scheme and port describe the internal lab service; do not expose it as an unauthenticated public management API.

`pfcp.server` binds SMF's local PFCP endpoint to the pod interface. `pfcp.client.upf` names each controlled UPF and restricts it with `dnn`. The short internet name resolves in `open5gs`. The **FQDN (fully qualified domain name)** `ims-upf-pfcp.ims.svc.cluster.local` names the future Service in namespace `ims`. The name remains stable; its resolved pod address can change. Section 3.3 removes that future peer until it actually exists, while keeping all remaining IMS preparation.

`gtpc.server` binds **GTP-C (GPRS Tunnelling Protocol, Control Plane)**, and `gtpu.server` binds GTP-U, to `eth0`. GTP-C is retained configuration for Open5GS's combined role; it does not mean this chapter deploys an LTE access network. The chart's SMF port defaults include UDP 2123 for GTP-C and UDP 2152 for GTP-U. A configured socket is not evidence of user traffic crossing it.

Each `session` item associates a pool, gateway and DNN. A **pool** is an address range available to UEs; a **gateway** is the UPF-side address associated with that range. `10.45.0.0/16` with `10.45.0.1` belongs to internet. `10.46.0.0/16` with `10.46.0.1` belongs to IMS. These are `$INTERNET_POOL`, `$INTERNET_GW`, `$IMS_POOL` and `$IMS_GW`. They are neither LAN host addresses nor ClusterIPs. A `/16` pool does not promise that many simultaneous users.

The two `dns` entries advertise resolvers to the UE. Chapter 2 intentionally supplies `$LAB_DNS` twice because the baseline has one known resolver, not two independently available ones. This is explicit duplication, not DNS redundancy. Later data tests must prove reachability from a UE session; successful DNS on the core host alone is insufficient.

`p-cscf` advertises the phone-facing IMS proxy address through **PCO (Protocol Configuration Options)**, configuration information delivered during session establishment. The template uses `${IMS_GW}` here. The book additionally names that address `$PCSCF_IP`; the helper requires the two values to agree. Advertising the P-CSCF does not create it. It becomes usable after Chapter 9 installs the IMS UPF and proxy sharing the IMS gateway address.

`mtu: 1400` sets the UE's **MTU (Maximum Transmission Unit)**, the largest IP packet offered without fragmentation at that layer. The LAN default is `$UE_MTU=1400`. Chapter 2's WireGuard option uses 1340 because GTP-U plus the encrypted tunnel consumes extra space. **WireGuard** is that encrypted IP tunnel. Fault T6 was large packets hanging with the larger value on the tunnel path. Do not change only a host Ethernet MTU and assume the UE announcement changed too.

`ctf.enabled: auto` leaves **CTF (Charging Trigger Function)** behaviour on the Open5GS automatic setting. It is not the bit-rate control for the subscriber. Subscriber AMBR and QoS live in the database. This lab does not configure a billing service here; do not invent a charging requirement to make a phone browse.

### 3.2.3 Network identity and the first GUAMI

FDD n1 and TDD n78 select radio frequencies and timing at the RAN, not a different subscriber database or packet core. Keep PLMN/TAC/slice/DNN consistent in either case. The 999/70 UERANSIM test below is a deliberately separate test PLMN; it is not a TDD requirement and must not become an extra PLMN in the n1 or n78 OAI cell.

A **PLMN (Public Land Mobile Network)** identity combines **MCC (Mobile Country Code)** and **MNC (Mobile Network Code)**. Preserve `$MCC=001` and `$MNC=01` as strings here. Two-digit and three-digit MNCs are different identities. `guamiList`, `taiList` and `plmnList` are chart value names. The AMF template converts them respectively into `amf.guami`, `amf.tai` and `amf.plmn_support`.

A **GUAMI (Globally Unique AMF Identifier)** identifies an AMF within a PLMN. Each entry carries `plmn_id` and `amf_id`. The template sets `region: 2` and `set: 1`; these are fixed kit AMF identifiers, not the tracking area or slice. Retain them for this one-AMF build. **The first entry must be the cell's PLMN.** The second, `999/70`, is a historical **UERANSIM** software gNB/UE test network. It is retained for kit compatibility, not broadcast as an extra PLMN by the book's first cell.

A **5G-GUTI (5G Globally Unique Temporary Identifier)** is the temporary identity assigned during registration. The local fault evidence records Open5GS 2.7.5 constructing it from the first configured GUAMI. With another PLMN first while the cell broadcast the test PLMN, the Xiaomi 17 received a foreign-PLMN temporary identity, re-registered about every two minutes, then lost service. Fault O11 and the attach note independently record this. Merely adding the correct PLMN somewhere later in the list did not fix the ordering problem.

Do not generalise that observation into a timer setting: two minutes is the recorded symptom, not a timeout we configure. The repair is the list order. Do not “solve” it by making the gNB broadcast two PLMNs; the kit's **OAI (OpenAirInterface)** radio implementation configures this cell for one. The first GUAMI, cell PLMN and subscriber identity plan must remain consistent when you change a site.

A **TAI (Tracking Area Identity)** combines PLMN with **TAC (Tracking Area Code)**. `taiList` permits TAC `$TAC=1` for the lab PLMN; its extra historical network also has TAC 1. The list notation `[1]` is a YAML sequence. It is not an instruction to use TAC 1 for every future site. Chapter 11 allocates additional site identities.

**NSSAI (Network Slice Selection Assistance Information)** carries slice-selection information; an **S-NSSAI (Single NSSAI)** identifies one slice using **SST (Slice/Service Type)** and optional **SD (Slice Differentiator)**. `plmnList` declares the supported S-NSSAI for each PLMN. Our entry uses `$SST=1` and `$SD=000001`, written `"0x000001"` in the chart values. The `0x` prefix denotes **hexadecimal** notation, representing a number with digits 0–9 and letters A–F. The database/WebUI uses the six digits without that prefix. Preserve the intended representation at each boundary.

The extra test PLMN has SDs `000001` and `000002`. `nrf.config.servingList` declares both served PLMNs to NRF. `nssf.config.nsiList` contains the two historical slice entries; **NSI (Network Slice Instance)** means an instantiated slice context. An empty `uri` selects the NSSF template's default `http://open5gs-nrf-sbi:7777`; the template renders each entry into `nssf.sbi.client.nsi` with its `s_nssai`. It is not an unresolved shell placeholder or an empty runtime endpoint. This first lab needs only SD `000001`; the second entry does not establish a second working radio slice or reserve half the bandwidth.

The kit’s control-plane engineering note describes a version-specific detail. Open5GS 2.7.5 already sets **IMS VoPS (IMS Voice over Packet-Switched service)** support in its Registration Accept, the AMF's message accepting UE registration. The note identifies `gmm-build.c` in Open5GS as the implementation and says this version has no `network_feature_support_5gs` YAML key. We therefore add no guessed voice-support flag to the AMF values. That capability indication does not install IMS or prove that a call will work. The two-DNN subscription, P-CSCF announcement, separate IMS UPF, media policy and later radio/IMS checks are still required.

### 3.2.4 WebUI, population and the internet UPF

`webui.ingress.enabled: false` disables the chart's **Ingress**, an HTTP routing resource used to expose web applications. We deliberately reach the WebUI over a loopback port-forward or authenticated SSH tunnel. `populate.enabled: false` suppresses the tutorial's automatic subscriber population. The source comment names `provision.sh`, but the executable in this kit is `cloud/subscribers/provision.py`. Use the Python path in this chapter. An empty subscriber database after installation is expected.

`upf.config.upf.pfcp.dev: eth0` selects the PFCP interface. `advertise: open5gs-upf-pfcp` supplies its advertised identity. **Advertise** here means tell a peer which address/name represents this function; it does not bind that name to a physical **NIC (network interface controller)**, the host's network adapter. The headless Service makes the name resolve to the pod endpoint. `gtpu.dev: eth0` is the local N3 socket interface, while `gtpu.advertise: 10.10.0.242` announces `$UPF_N3_IP` to the RAN. Fault O9 was a working session with no traffic because UPF advertised an unreachable pod address instead of the reachable MetalLB address.

`upf.config.subnetList` has only the internet pool. The future IMS pool belongs to the separate IMS UPF, not a second NAT interface on this internet UPF. `subnet`, `gateway` and `dnn` select internet addressing. `dev: ogstun` names the **TUN (network tunnel)** virtual interface used to exchange IP packets between UPF and the Linux networking stack. `mask: 16` supplies its prefix length. `createDev: true` instructs the chart entrypoint to create it; `enableNAT: true` enables **NAT (Network Address Translation)** for internet egress.

In `cloud/open5gs/chart/charts/open5gs-upf/resources/k8s-entrypoint.sh`, the real templated lines include:

```bash
ip tuntap add name {{ .dev }} mode tun
ip link set {{ .dev }} up
ip link set dev {{ .dev }} txqueuelen 4096
ip addr add {{ .gateway }}/{{ .mask }} dev {{ .dev }};
sysctl -w net.ipv4.ip_forward=1;
iptables -t nat -A POSTROUTING -s {{ .subnet }} ! -o {{ .dev }} -j MASQUERADE;
```

This is source text, not a Bash block to execute on the host. The first four lines create, enable, queue and address the pod's tunnel interface. `sysctl` changes a kernel setting inside that network context to permit forwarding. `iptables` adds a post-routing rule: packets sourced from the UE pool and leaving somewhere other than the tunnel interface are **masqueraded**, a source-address translation using the outgoing interface. Return packets can then follow the recorded translation back to the UE. The queue length 4096 is the chart's setting, not a throughput measurement.

The UPF config template omits `mask`, `createDev` and `enableNAT` from Open5GS's `session` entries; those leaves drive the shell entrypoint. This distinction explains why copying them into a hand-written `upf.yaml` does not reproduce the Linux setup. IMS deliberately has no equivalent internet NAT: its P-CSCF and media relay must communicate with phones on their real IMS-pool addresses.

### 3.2.5 The inherited PCF and MongoDB settings

The site template has no `pcf:` block. That means it inherits the enabled PCF from `cloud/open5gs/chart/values.yaml`; it does not mean that policy is disabled. In the PCF subchart's `values.yaml`, `config.logLevel` is `info`, the NRF client is disabled and the SCP client is enabled. The configuration template consequently sends service requests through `http://open5gs-scp-sbi:7777`. Section 3.3 additionally enables its metrics listener and assigns resources without replacing this service-routing configuration.

PCF's `resources/config/pcf.yaml` contains a long commented example headed `Locally configured policy`. Its introductory comment says that MongoDB is unnecessary if that local policy is used. Every `policy:` line in that example is commented out. We leave it that way: this lab stores individual subscriber policy in MongoDB. Uncommenting a generic local policy would change the policy source and could hide missing subscriber records rather than repair them. The live failure O15 concerned the subscriber's IMS session rules, so that is the record we provision and inspect in section 3.7.

The PCF Deployment supplies its database URI through its existing `DB_URI` process setting. This URI names MongoDB and the database to open. The actual fallback source in `cloud/open5gs/chart/charts/open5gs-pcf/templates/deployment.yaml`, directly beneath `- name: DB_URI`, is:

```text
              {{- if .Values.dbURI }}
              value: {{ .Values.dbURI }}
              {{- else  }}
              value: {{ printf "mongodb://%s/open5gs" (include "common.names.dependency.fullname" (dict "chartName" "mongodb" "chartValues"  .Values.mongodb "context" $)) }}
              {{- end }}
```

The default `dbURI` is an empty string, so the `else` branch constructs `mongodb://open5gs-mongodb/open5gs` for this release. This is internal process configuration, not an additional lab variable to maintain. The database Service uses TCP 27017. UDR and WebUI use the same release database through their own Deployment settings. MongoDB is enabled once at the root chart; the disabled nested MongoDB dependencies in PCF and UDR prevent extra databases from being created for each NF.

The root chart also sets `mongodb.auth.enabled: false`. The isolated baseline therefore has no database username/password in that URI. Keep the database cluster-internal; the workstation uses the WebUI's forwarded service, not an externally published MongoDB port. Changing the WebUI administrator password does not turn on MongoDB authentication. A later database-authentication change must update every consuming URI together and is outside this first-core procedure.

The MongoDB subchart defaults to `architecture: standalone` and `useStatefulSet: false`, so its workload is a Deployment named `open5gs-mongodb`. That is why the provisioner uses `exec deploy/open5gs-mongodb`. A **StatefulSet** is Kubernetes' controller for pods with stable per-replica identities and storage relationships; it is supported by the chart but is not selected here. The separately requested persistent volume preserves the database when this Deployment replaces its pod. It cannot preserve data after loss of the node-local disk; that remains the Chapter 11 storage boundary.

**Check.** Compare the rendered data mechanically before changing anything in the cluster:

```bash
# on the core server
python3 - <<'PY'
import os, pathlib, yaml
v = yaml.safe_load((pathlib.Path(os.environ['KIT']) / 'rendered' /
                    os.environ['SITE'] / 'open5gs/5gSA-values.yaml').read_text())
e = os.environ
assert v['amf']['config']['guamiList'][0]['plmn_id'] == {'mcc': e['MCC'], 'mnc': e['MNC']}
assert v['amf']['config']['taiList'][0]['tac'] == [int(e['TAC'])]
assert v['amf']['config']['plmnList'][0]['s_nssai'] == [{'sst': int(e['SST']), 'sd': '0x' + e['SD']}]
s = v['smf']['customOpen5gsConfig']['smf']
assert s['dns'] == [e['LAB_DNS'], e['LAB_DNS']]
assert s['mtu'] == int(e['UE_MTU']) and s['p-cscf'] == [e['PCSCF_IP']]
assert v['upf']['config']['upf']['gtpu']['advertise'] == e['UPF_N3_IP']
assert v['populate']['enabled'] is False
print('PASS: rendered identity, DNS, MTU, P-CSCF, N3 and population settings')
PY
```

You should see:

```text
PASS: rendered identity, DNS, MTU, P-CSCF, N3 and population settings
```

**If it goes wrong.** An unresolved `${...}` means render/profile failure, not something Helm should repair. Wrong DNS means the Chapter 2 mapping was missed. Wrong slice notation needs correction at the consuming schema. A future IMS DNS name without an installed peer is addressed next. Do not deploy just because YAML parses; valid syntax can still describe the wrong network.

> **With an AI agent.** Supply the public template, chart templates, Chapter 2 profile helper and this section. Use read-only access; give it no live subscriber records.
>
> ```text
> Trace every active leaf of 5gSA-values.yaml.tmpl to its consuming chart template or UPF entrypoint. Verify the first GUAMI, the book DNS mapping, the custom SMF bypass and the two distinct UPF roles. Show the rendered-value gate output. Do not deploy, read secrets, run a gNB or replace the profile with as-built values.
> ```
>
> Review the actual output yourself. If the agent cannot run Python/PyYAML locally, run the gate and return only its public result.

## 3.3 Prepare the first-core configuration, metrics and budgets

**What we are doing.** We are adding a small, reproducible chapter **overlay**, an explicit modification of generated values. It defers the absent IMS PFCP peer, enables measurements, preserves the network name and Service fixes in values, and gives the main containers resource budgets. It does not install IMS, select distributed placement or change storage classes.

**Why.** The full kit template assumes both UPFs exist. The repository README records that a headless UPF name has no DNS answer with zero endpoints and that SMF can abort until it resolves. Installing the full two-peer template before Chapter 9 therefore creates a bootstrap dependency. We remove only that not-yet-installed client entry for now. Subscriber permissions, both session pools and the P-CSCF announcement remain ready for later use. This is a staged build, not a reason to point `ims` at the internet UPF.

The base template also leaves metrics disabled and NF resource dictionaries empty. Pretending it already contains the later operational tuning would conceal configuration drift. **Metrics** are numerical measurements exported by a process; **Prometheus** collects such measurements and **Grafana** displays them in dashboards in Chapter 12. A resource **request** influences Kubernetes scheduling; a **limit** bounds consumption. **OOM (out of memory)** termination means the process exceeded an available or imposed memory boundary. An arbitrary low memory cap can restart the AMF and interrupt every attached user.

**Before you start.** Pass section 3.2. Keep the cluster empty of UEs during this first install. Have Python 3 and **PyYAML**, Python's YAML parser, from Chapter 2. Have a trusted Helm 3 executable and the edition's image set installed or locally available. The source history records Helm 3.21.3; the kit guide requires at least 3.8 for its earlier registry workflow, although this vendored chart needs no chart download. Do not run `helm dependency update`: its subcharts are already present and updating them changes the reviewed package.

> **Not verified in our lab:** Check the Helm 3 executable against the distributor’s published checksum, including for an offline copy. Require a successful render of the vendored chart before deployment.

**Steps.**

1. Check the client and inspect the release list before installation:

```bash
# on the core server
helm version
kubectl get nodes -o wide
kubectl get storageclass
helm list -n open5gs
```

You should see these field criteria; version/build metadata and table formatting vary:

```text
Helm reports a version 3 client.
The intended lab nodes are Ready.
local-path is the default StorageClass.
The Helm release list contains no open5gs release for a fresh build.
```

A **Ready** node has passed Kubernetes' node readiness condition. If a release already exists, stop treating this as a fresh install. Section 3.8 describes reviewed changes to an existing core. Do not uninstall a live release to make the initial condition true.

2. Generate the overlay into a temporary file, inspect its difference, then replace only the generated values file. `book/tools/ch03-prepare-values.py` reads that one YAML input and named public environment values; it makes no network calls. Its default removes the IMS peer; `--with-ims` restores it later. It refuses changed DNN names or a P-CSCF address different from the template's IMS gateway.

```bash
# on the core server
cd "$KIT"
python3 book/tools/ch03-prepare-values.py \
  "rendered/$SITE/open5gs/5gSA-values.yaml" > "/tmp/ch03-${SITE}-values.yaml" || exit 1
diff -u "rendered/$SITE/open5gs/5gSA-values.yaml" "/tmp/ch03-${SITE}-values.yaml" || { test "$?" -eq 1 || exit 1; }
install -m 600 "/tmp/ch03-${SITE}-values.yaml" "rendered/$SITE/open5gs/5gSA-values.yaml" || exit 1
rm "/tmp/ch03-${SITE}-values.yaml"
```

You should see:

```text
A unified YAML diff: the future IMS PFCP client is removed, while metrics,
network name, Service settings and explicit resources are added.
```

This is a description of the required changes, not a captured diff. The exact functional changes follow below. `diff` exits 1 when files differ; that is expected here, rather than a failed comparison command. PyYAML also changes formatting and quoting. Compare parsed values as well as text. Do not accept a change in PLMN, pools, DNS, MTU or N3 address merely because the diff is long. The helper is the maintained recipe for these generated edits; every future `render.sh` must be followed by it before applying the values.

The exact functional removal is inside `smf.customOpen5gsConfig.smf.pfcp.client.upf`. Search for that path; its before and after are:

```diff
             - address: open5gs-upf-pfcp
               dnn: [internet]
-            - address: ims-upf-pfcp.ims.svc.cluster.local
-              dnn: [ims]
```

No other IMS session settings are deleted. The helper adds this Open5GS listener inside the same custom `smf` mapping:

```yaml
metrics:
  server:
    - dev: eth0
      port: 9090
```

`metrics` enables the SMF exporter, `server` contains its listening endpoints, `dev` selects the pod interface and `port` is the metrics port. The helper also sets `amf.metrics.enabled`, `smf.metrics.enabled`, `upf.metrics.enabled` and `pcf.metrics.enabled` to true. For AMF, UPF and PCF, chart templates insert their metrics configuration. For SMF, the flag creates the metrics Service but cannot insert a listener into the bypassed custom body; both changes are required. Leave ServiceMonitor and other optional monitoring integrations at their chart defaults until Chapter 12 installs the collector stack. A **ServiceMonitor** is a monitoring extension describing how a collector should scrape a Service; it is not necessary merely to expose `/metrics`.

The helper sets `amf.config.networkName` from `$NETWORK_NAME`. The base chart otherwise defaults to `Gradiant`. This leaf renders `amf.network_name.full`; the separate name script in section 3.8 can set both full and short strings. A display name is not an authentication or selection identity.

The Service values added by the helper are these, with the lab defaults shown:

```yaml
amf:
  services:
    ngap:
      type: LoadBalancer
      externalTrafficPolicy: Cluster
      annotations:
        metallb.universe.tf/loadBalancerIPs: 10.10.0.241
upf:
  services:
    gtpu:
      type: LoadBalancer
      externalTrafficPolicy: Cluster
      annotations:
        metallb.universe.tf/loadBalancerIPs: 10.10.0.242
    pfcp:
      type: ClusterIP
      clusterIP: None
```

These merge into the existing `amf` and `upf` mappings; do not create duplicate YAML keys by pasting them beneath an existing second copy. `type` requests external service allocation for N2 and N3. The annotation pins each MetalLB address. `externalTrafficPolicy: Cluster` allows forwarding to a pod on another node. `pfcp.type: ClusterIP` with the string `None` is how this chart renders a headless Service; it does not allocate a virtual ClusterIP. Its Service template already sets `publishNotReadyAddresses: true`. Keeping these settings in values prevents the ordinary chart render from undoing the Service repairs on a later apply.

3. Review the budgets. The helper applies these main-container values, taken from `cloud/k8s-base/placement.py`, function `resource_budget()`. They are explicit starting budgets from the kit's later deployment, not measurements of your server or performance guarantees.

Table 3-2: Main-container requests and limits applied by the chapter helper.

| Workload | CPU request / limit | Memory request / limit |
|---|---|---|
| AMF | 50m / 1 | 128Mi / 2Gi |
| Internet UPF | 100m / 1 | 96Mi / 384Mi |
| MongoDB | 200m / 1500m | 384Mi / 1Gi |
| Each other enabled NF, and WebUI | 50m / 500m | 64Mi / 256Mi |

A **CPU (central processing unit)** executes instructions; Kubernetes measures CPU allocations in cores, with `m` meaning one thousandth of a core. `50m` is 0.05 core. **MiB (mebibyte)** is 1,048,576 bytes; **GiB (gibibyte)** is 1,024 MiB. Kubernetes writes their units `Mi` and `Gi`. A request is not an additional fixed allocation on top of a limit. The normal NF requests total far less than their possible simultaneous maximum consumption, so plan for host and cluster overhead too.

For example, the base AMF subchart has `resources: {requests: {}, limits: {}}`, written over three mappings in its values file. The helper replaces that empty budget with this exact mapping. `requests.cpu` and `requests.memory` describe scheduling needs; `limits.cpu` and `limits.memory` bound consumption. Table 3-2 supplies the corresponding four leaves for every other enabled main container.

```yaml
resources:
  requests:
    cpu: 50m
    memory: 128Mi
  limits:
    cpu: '1'
    memory: 2Gi
```

The kit records AMF memory usually in the tens of MiB but with a peak at 1530 MiB. That is why its limit is 2Gi instead of the generic 256Mi. Do not replace it with a blanket 256Mi cap to make the resource table look uniform. The base MongoDB subchart uses a `small` resource preset when explicit resources are absent; our explicit MongoDB resources take precedence. Its log-directory init container inherits those resources, while the WebUI's admin-init and UPF's tun-create containers have no equivalent budget setting in their templates. Therefore Table 3-2 is not a claim that every init container is limited.

These settings do not configure the later P-CSCF, whose memory use has a separate large budget in the source. Do not copy UPF's limit onto a combined IMS pod. If an NF exceeds its limit, preserve the restart and previous-log evidence, then review actual usage and the budget. Increasing a limit without checking total node capacity can move the failure elsewhere.

4. Render the final chart locally for review. This operation reads files and writes a local manifest; it does not contact the cluster:

```bash
# on the core server
helm template open5gs "$KIT/cloud/open5gs/chart" -n open5gs \
  -f "$KIT/rendered/$SITE/open5gs/5gSA-values.yaml" > "/tmp/ch03-${SITE}-manifest.yaml" || exit 1
python3 - <<'PY'
import os, pathlib, yaml
v = yaml.safe_load((pathlib.Path(os.environ['KIT']) / 'rendered' /
                    os.environ['SITE'] / 'open5gs/5gSA-values.yaml').read_text())
s = v['smf']['customOpen5gsConfig']['smf']
assert s['pfcp']['client']['upf'] == [{'address': 'open5gs-upf-pfcp', 'dnn': ['internet']}]
assert s['metrics']['server'] == [{'dev': 'eth0', 'port': 9090}]
assert v['upf']['services']['pfcp']['clusterIP'] == 'None'
assert v['amf']['config']['networkName'] == os.environ['NETWORK_NAME']
assert v['amf']['resources']['limits']['memory'] == '2Gi'
for nf in ('amf', 'smf', 'upf', 'pcf'):
    assert v[nf]['metrics']['enabled'] is True
print('PASS: first-core overlay, metrics, name and AMF budget')
PY
```

You should see:

```text
PASS: first-core overlay, metrics, name and AMF budget
```

Also open the manifest and require an SMF ConfigMap with one PFCP client, both session pools, the correct P-CSCF/MTU/DNS, metrics listeners and Services, headless PFCP, pinned N2/N3 and expected resource fields. `helm template` success alone proves template/schema acceptance, not application startup. Keep this non-secret render with your review evidence. **Manifest** means the structured declarations sent to Kubernetes.

**Check.** Both the section 3.2 public-value gate and this overlay gate must pass. Helm must return zero and produce a nonempty reviewed manifest. Use the expected node names, `local-path` and archived image references to inspect it before installation. If you cannot run Helm here, this gate is pending; do not replace it with “the helper ran”.

**If it goes wrong.** A missing Helm executable needs the trusted installation procedure above. Missing PyYAML needs the Chapter 2 package prerequisite. An unresolved-field STOP means the template was passed directly instead of its rendered output. If the IMS peer disappears again in Chapter 9, check whether the helper was rerun without `--with-ims`. If the metrics Service exists but SMF has no listener, inspect the custom body rather than adding another Service.

> **With an AI agent.** Give it the public generated values and helper, `resource_budget()` and chart templates. Permit edits only in its own worktree and offline rendering. Before any build or deployment, require a human-reviewed diff.
>
> ```text
> Review the Chapter 3 overlay against the vendored chart. Prove that it defers only the future IMS PFCP peer, retains both pools, enables the custom SMF metrics listener, and renders persistent headless/pinned Services. Explain each resource budget and the AMF exception. Show both configuration gate outputs and the rendered manifest. No kubectl writes, restarts, secrets or radio operations.
> ```
>
> The human checks the final manifest and image availability. An offline agent reports a Helm or image check as NOT RUN when it lacks the tool or archive.

## 3.4 Install the core and understand every deployment action

**What we are doing.** We are installing the `open5gs` release, then verifying the PFCP and external Service repairs performed by `cloud/open5gs/deploy.sh`. The **kube-proxy** component implements Kubernetes Service forwarding. **Conntrack (connection tracking)** records flows for translation and filtering. Both become part of the path when UDP goes through a normal Service virtual address.

**Why.** Fault O4 was a real failure at this boundary. The SMF repeatedly treated the UPF as restarted, destroyed associations and dropped sessions. The historical report quotes `No Heartbeat from UPF`, `No UPF available`, `PFCP de-associated`, `ERROR: PFCP restoration` and `PFCP[REQ] has already been associated`. Its diagnosis was the Service UDP NAT/conntrack reply path. A headless PFCP Service removed that translation. The same class of failure later affected IMS, so the fix applies to both UPFs when installed.

This is the recorded mechanism and remedy for this kit, not a claim that every possible Kubernetes/PFCP implementation always fails through NAT. We preserve the known-good direct endpoint path rather than depending on a translated arrangement we have already seen break.

**Before you start.** Pass section 3.3, verify the current Kubernetes context is the intended lab, and arrange the first install while no test users are served. A **context** selects cluster, account and namespace for `kubectl`. On an existing network, check attached UEs and obtain the human operator's maintenance agreement before any restart; a zero-looking dashboard is not permission. The **AI (artificial intelligence) agent** rules in Chapter 0 apply to simulated gNBs too.

**Steps.**

1. Review context and run the kit wrapper as your ordinary administrator account. `kubectl` is Kubernetes' command-line client. It authenticates with the Chapter 2 configuration; there is no need to run it under `sudo` and accidentally select root's different configuration.

```bash
# on the core server
source ~/lab.env
cd "$KIT"
kubectl config current-context
kubectl get nodes -o wide
cloud/open5gs/deploy.sh "rendered/$SITE"
```

You should see Helm install output for release `open5gs`, Service deletion/creation or patch messages, successful UPF and SMF rollouts, and readiness results. Exact generated pod names and timings vary. The script finally prints this literal message:

```text
GATE: expect 'PFCP associated' against a POD IP and then silence:
```

That message announces a gate; it is not the gate's result. The script waits only 20 seconds before a short log query, so section 3.5 still requires the full three-minute observation.

2. Read the wrapper in execution order. These are source excerpts, not extra commands to repeat after installation:

```bash
set -euo pipefail
. "$OUT/env.sh"
k() { kubectl "$@"; }
. "$HERE/../k8s-base/deploy-common.sh"
VALUES="$OUT/open5gs/5gSA-values.yaml"
```

`set -e` stops ordinary failed commands, `-u` rejects unset variables and `pipefail` propagates failed pipeline stages. `HERE` is the wrapper directory; `OUT` is the absolute directory resolved from the first argument. Failure to supply a valid directory stops execution. The wrapper first has a special `PLACEMENT=distributed` branch: `--render` uses the distributed post-renderer, while other invocations direct the operator to the distributed migration deployer and exit 2. We do not select that branch in this single-server chapter.

Next the wrapper sources `env.sh`, defines its local `k()` helper, and sources `deploy-common.sh`. That shared file chooses the profile, clears selected old placement/identity fields, reloads the trusted profile and calls `cluster-guard.py` against `kubectl get nodes -o json`. The guard checks the intended node names, addresses and pod CIDR before mutations. `NETLABS5G_SITE` can override that internal selection; do not leave a stale override in your shell. Our explicit rendered-directory argument is the intended profile source. A guard rejection is a stop, not an invitation to bypass the guard or try another cluster context.

`VALUES` points at the exact generated YAML we reviewed. The wrapper's existing-release branch is:

```bash
if [ "${2:-}" = "--apply" ]; then
  helm template open5gs "$HERE/chart" -n open5gs -f "$VALUES" | kubectl apply -n open5gs -f -
  echo "applied; restart only the NFs whose ConfigMaps changed (SMF => then AMF => then gNB)"; exit 0
fi
```

`helm template` renders declarations; `kubectl apply -f -` reads them from standard input and reconciles them with the cluster. **Standard input** is a program's input stream. This branch exits before the later Service repairs and restarts. It is not identical to the install path. The overlay preserves the Service choices in the chart values, but still inspect them after every apply. Changes to pod-template hashes can also trigger rollouts during apply; section 3.8 requires a maintenance window rather than promising that every restart waits for a later manual command.

The first-install command is the real line:

```bash
helm install open5gs "$HERE/chart" -n open5gs --create-namespace -f "$VALUES"
```

`open5gs` is the release name; the local directory is the chart; `-n` selects the namespace; `--create-namespace` permits creating it if needed; `-f` supplies the reviewed values. It installs all enabled workloads, not one NF at a time in alphabetical order. The NRF/SCP/database dependencies can initially retry while peers start. Fault O2 records data-dependent functions briefly restarting while MongoDB initialised and then recovering. Persistent restart growth after readiness is a different result and must be investigated.

3. Understand the PFCP replacement. Immediately after Helm install, the wrapper executes:

```bash
kubectl -n open5gs delete svc open5gs-upf-pfcp --ignore-not-found
kubectl apply -f "$HERE/services/upf-pfcp-headless.yaml"
```

Kubernetes does not generally let an existing Service's allocated cluster IP be changed into `None` by an ordinary patch. The wrapper deletes and recreates it. The overlay already asks Helm for a headless service, but the wrapper still performs its unconditional replacement. Expect a brief DNS interruption during first installation. The complete active manifest in `cloud/open5gs/services/upf-pfcp-headless.yaml` is:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: open5gs-upf-pfcp
  namespace: open5gs
spec:
  clusterIP: None
  publishNotReadyAddresses: true
  selector:
    app.kubernetes.io/instance: open5gs
    app.kubernetes.io/name: upf
  ports:
    - {name: pfcp, port: 8805, targetPort: 8805, protocol: UDP}
```

`apiVersion` and `kind` identify the Kubernetes resource type. `metadata` names and scopes it. `clusterIP: None` removes the virtual-address NAT path. `publishNotReadyAddresses: true` publishes pod addresses during startup too, because the UPF resolves its own advertised name before readiness. It does not create an address when no pod exists. `selector` matches the release and UPF labels; a mistyped selector yields no endpoints. The single port names PFCP, maps UDP 8805 to the same pod port, and creates no external load balancer.

![Figure 3-2: Why PFCP uses a headless Service](images/diagrams/ch03-pfcp-headless.svg)

*Figure 3-2: A normal Service adds virtual-address translation to N4. The headless name resolves directly to the UPF pod, preserving the tested UDP 8805 peer path. Publishing not-ready addresses solves startup self-resolution, not later address caching.*

Without `publishNotReadyAddresses`, the report records `getaddrinfo(0:open5gs-upf-pfcp:8805) failed` followed by a fatal assertion in `ogs_pfcp_context_parse_config`. The name could not resolve because its endpoint was not ready yet. Keep the advertised name, headless Service and startup publication together; changing only one is an incomplete repair.

4. Follow N2/N3 exposure. The wrapper passes its profile addresses into `services/expose-n2-n3.sh`. That script requires both variables, patches `open5gs-amf-ngap` and `open5gs-upf-gtpu`, then prints them. Each JSON merge patch sets these real keys:

```json
{
  "metadata": {"annotations": {"metallb.universe.tf/loadBalancerIPs": "10.10.0.241"}},
  "spec": {"type": "LoadBalancer", "externalTrafficPolicy": "Cluster"}
}
```

The example is the AMF patch rendered with `$AMF_N2_IP`; the UPF patch uses `$UPF_N3_IP`. A **merge patch** changes the supplied fields while retaining other fields. The actual script interpolates the variables into its patch argument. It does not alter the ports created by the chart. AMF remains SCTP 38412; UPF remains UDP 2152.

`externalTrafficPolicy: Local` caused O7 when traffic arrived on a node that did not host the destination pod. `Cluster` permits the cross-node forwarding. It remains the book setting on one server, avoiding a silent behaviour change when adding a second node later. This is separate from N4 headlessness: externally reachable N2/N3 use load balancers, while PFCP avoids Service NAT internally.

The short manual equivalent is the two merge patches below. Use this block only when repairing the exposure after inspecting current state; it reproduces `expose-n2-n3.sh` without depending on its local shell functions:

```bash
# on the core server; only if repairing the exposure after reviewing current state
source ~/lab.env
kubectl -n open5gs patch svc open5gs-amf-ngap --type=merge -p \
  "{\"metadata\":{\"annotations\":{\"metallb.universe.tf/loadBalancerIPs\":\"$AMF_N2_IP\"}},\"spec\":{\"type\":\"LoadBalancer\",\"externalTrafficPolicy\":\"Cluster\"}}" || exit 1
kubectl -n open5gs patch svc open5gs-upf-gtpu --type=merge -p \
  "{\"metadata\":{\"annotations\":{\"metallb.universe.tf/loadBalancerIPs\":\"$UPF_N3_IP\"}},\"spec\":{\"type\":\"LoadBalancer\",\"externalTrafficPolicy\":\"Cluster\"}}" || exit 1
kubectl -n open5gs get svc open5gs-amf-ngap open5gs-upf-gtpu
```

You should see these Service fields after the patch confirmations:

```text
open5gs-amf-ngap: LoadBalancer, external address 10.10.0.241, SCTP 38412.
open5gs-upf-gtpu: LoadBalancer, external address 10.10.0.242, UDP 2152.
```

These are the defaults' field criteria, not a literal reproduction of kubectl's table. Running this does not repair a wrong UPF `gtpu.advertise`; check that configuration separately.

5. Finish the installation restart sequence. These are the wrapper's real final actions:

```bash
kubectl -n open5gs rollout restart deploy/open5gs-upf && kubectl -n open5gs rollout status deploy/open5gs-upf --timeout=180s
kubectl -n open5gs rollout restart deploy/open5gs-smf && kubectl -n open5gs rollout status deploy/open5gs-smf --timeout=180s
kubectl -n open5gs wait --for=condition=ready pod --all --timeout=600s
```

A **rollout** replaces pods to match a Deployment's desired template. `rollout restart` changes that template; `rollout status` waits for completion. `&&` ensures the wait runs after the restart request succeeds. UPF goes first so the recreated PFCP name has its endpoint and advertised identity. SMF goes next so it resolves that endpoint at startup. The final `wait` requires readiness across the namespace. Its ten-minute timeout is a commissioning bound, not a promise of how long startup takes.

The wrapper's final log pipeline filters `PFCP associated|restor|No UPF` and ends `|| true`. That last expression prevents an empty grep result from failing the script, but also means the wrapper does not enforce a full healthy log gate. Check the real exit status of earlier actions and perform the independent observation next. A successful script exit is necessary, not sufficient.

**Check.** Require installation and both rollouts to finish successfully. Check the actual Service state now:

```bash
# on the core server
kubectl -n open5gs get svc open5gs-amf-ngap open5gs-upf-gtpu open5gs-upf-pfcp
kubectl -n open5gs get svc open5gs-amf-ngap open5gs-upf-gtpu \
  -o custom-columns=NAME:.metadata.name,POLICY:.spec.externalTrafficPolicy
kubectl -n open5gs get svc open5gs-upf-pfcp \
  -o jsonpath='{.spec.clusterIP}{" "}{.spec.publishNotReadyAddresses}{"\n"}'
kubectl -n open5gs get endpoints open5gs-upf-pfcp
```

You should see the external addresses `$AMF_N2_IP` and `$UPF_N3_IP`, with SCTP 38412 and UDP 2152 respectively; both policy rows must say `Cluster`. PFCP must report:

```text
None true
```

Its endpoints must contain the current internet UPF pod address and port 8805. Compare it with `kubectl -n open5gs get pods -o wide`; do not compare against an old copied pod address. Continue only when section 3.5 passes too.

**If it goes wrong.** `EXTERNAL-IP` pending needs MetalLB pool, advertisement and endpoint checks from Chapter 2. A headless service with no endpoints needs selector, pod and readiness inspection; publicising unready endpoints does not create a missing pod. A cluster guard failure means wrong context/profile/node facts. `ImagePullBackOff` needs the correct image/archive and pull-policy investigation. A bound PVC with MongoDB still initialising can recover as O2 did; a Pending PVC cannot be fixed by repeatedly restarting UDR.

> **With an AI agent.** Give the core-role agent the reviewed manifest, public service output and wrapper. Keep its initial task read-only. A human runs the install; a later live repair requires attached-UE checks and maintenance agreement.
>
> ```text
> Explain deploy.sh in execution order, including deploy-common's guard, the --apply early exit, Service replacement, Cluster policy, UPF then SMF and the weak final grep. Inspect current public Service/endpoints state. Do not install, restart, delete a Service or start a test gNB. Return the exact failed gate and smallest proposed repair for review.
> ```
>
> If the agent lacks cluster access, run the named read-only commands yourself and paste sanitised output. Do not give it general root access to work around that limit.

## 3.5 Pass the core and transport gates

**What we are doing.** We are proving pod readiness, NF discovery, stable PFCP and a real SCTP listener at the external AMF address. These are separate gates. They still do not prove a UE can authenticate or send packets: the first end-to-end exercise is Chapter 4.

**Why.** A pod can be `Running` while its container is not ready. An NF can listen without registering. A UPF association can succeed once and then flap. A route can exist while `externalTrafficPolicy: Local` discards the actual packets. Testing each boundary prevents later radio symptoms being blamed on the wrong layer.

**Before you start.** Section 3.4 completed without error. No one is deploying, restarting or changing subscriber state during the observation. On a previously used core, agree the check with its human operator. The SCTP test opens and closes a transport association; it sends no NGAP setup and starts no radio.

**Steps.**

1. Inspect pods, storage and AMF logs:

```bash
# on the core server
kubectl -n open5gs get pods -o wide
kubectl -n open5gs get pvc
kubectl -n open5gs logs deploy/open5gs-amf | grep -i nrf
```

You should see these status fields and events:

```text
Every expected core pod: Running, with all ordinary containers ready.
MongoDB persistent volume claim: Bound.
AMF log: successful NRF registration and notifications/discovery of peer NFs.
```

These are acceptance criteria, not a startup transcript. Do not demand the historical tutorial's fifteen pods: it included `populate`, which this book disables. The base chart still enables SEPP. Inspect the names rather than accepting a total alone. The AMF output must show successful registration/discovery activity, including its NF registration and notifications about available services, rather than only connection failures or retry messages. The historical core report identifies UDM, NSSF, SMF and PCF notifications as part of this evidence.

The historical report confirms those events but does not supply a complete startup transcript. These are event criteria to check in your actual output, rather than invented log lines. Save the actual relevant lines privately and sanitise instance identifiers before sharing. If the current container has lost startup output, do not restart it merely to produce a nicer screenshot; inspect retained logs with the operator or repeat this commissioning gate in an agreed window.

2. Require one internet PFCP association against the current endpoint, then three quiet minutes. The following reads cluster state and logs only. It also refuses to pass if pods are replaced or their restart counters change during the interval. A pod **UID (unique identifier)** distinguishes successive pods even if their names appear similar.

```bash
# on the core server; allow the full three-minute observation to finish
python3 - <<'PY'
import datetime, ipaddress, json, os, re, subprocess, time

def k(*args):
    return subprocess.check_output(['kubectl', '-n', 'open5gs', *args], text=True, timeout=30)
def snapshot():
    deployments = {d['metadata']['name']: d for d in
                   json.loads(k('get', 'deploy', '-o', 'json'))['items']}
    assert required <= deployments.keys(), 'STOP: missing expected Deployment'
    for name in required:
        d = deployments[name]
        status = d.get('status', {})
        assert d['spec'].get('replicas', 1) == 1, 'STOP: require one replica per core Deployment'
        assert status.get('observedGeneration', 0) >= d['metadata']['generation'], 'STOP: rollout not observed'
        assert all(status.get(field, 0) == 1 for field in
                   ('updatedReplicas', 'readyReplicas', 'availableReplicas')), 'STOP: core Deployment not ready'
    items = json.loads(k('get', 'pods', '-o', 'json'))['items']
    assert items, 'STOP: no pods'
    result = {}
    for pod in items:
        assert not pod['metadata'].get('deletionTimestamp'), 'STOP: terminating pod'
        assert pod['status']['phase'] == 'Running', 'STOP: non-Running pod'
        statuses = pod['status'].get('containerStatuses', [])
        assert len(statuses) == len(pod['spec']['containers']) and all(c['ready'] for c in statuses), 'STOP: unready container'
        result[pod['metadata']['uid']] = sorted((c['name'], c['restartCount']) for c in statuses)
    return result

def upf_peer():
    obj = json.loads(k('get', 'endpoints', 'open5gs-upf-pfcp', '-o', 'json'))
    addresses = {a['ip'] for s in obj.get('subsets', []) for a in s.get('addresses', [])}
    assert len(addresses) == 1, 'STOP: require exactly one ready internet UPF endpoint'
    peer = addresses.pop()
    assert ipaddress.ip_address(peer) in ipaddress.ip_network(os.environ['POD_CIDR']), 'STOP: peer outside pod pool'
    return peer

required = {'open5gs-' + n for n in ('amf', 'ausf', 'bsf', 'mongodb', 'nrf', 'nssf', 'pcf', 'scp', 'sepp', 'smf', 'udm', 'udr', 'upf', 'webui')}
initial, peer = snapshot(), upf_peer()
logs = k('logs', 'deploy/open5gs-smf')
associated = re.findall(r'PFCP associated \[([0-9.]+)\]:8805', logs)
assert associated and associated[-1] == peer, 'STOP: no association with current internet UPF'
print('PASS: all expected core pods Running and ready', flush=True)
print('PASS: PFCP associated with current internet UPF pod endpoint', flush=True)
since = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
print('Observing PFCP and pod stability for 180 seconds...', flush=True)
for _ in range(18):
    time.sleep(10)
    assert snapshot() == initial and upf_peer() == peer, 'STOP: pod/restart/endpoint changed; repeat after recovery'
new = k('logs', 'deploy/open5gs-smf', '--since-time=' + since)
assert not re.search(r'PFCP|restor|restarted|No UPF|No Heartbeat', new, re.I), 'STOP: PFCP activity/fault during quiet window; inspect logs'
print('PASS: three minutes without PFCP churn or pod restarts')
PY
```

You should see:

```text
PASS: all expected core pods Running and ready
PASS: PFCP associated with current internet UPF pod endpoint
Observing PFCP and pod stability for 180 seconds...
PASS: three minutes without PFCP churn or pod restarts
```

The last line must arrive after observation, not immediately. The `required` set names all fourteen expected Deployments: twelve NFs, MongoDB and WebUI. Before inspecting pods, every snapshot requires each Deployment to desire one replica and report one updated, ready and available replica at its observed generation. That prevents an empty or scaled-down workload from disappearing behind an otherwise green pod list. A **generation** counts desired-state changes; its observed value shows that the controller has processed that revision. The pod snapshot then checks all containers and records their UIDs and restart counters. Keeping the same snapshot throughout the window rules out a replacement pod silently taking the old pod's place.

This gate deliberately requires a quiet initial core with only the internet peer. Chapter 9 expands the association check to both peers. It searches a documented `PFCP associated [address]:8805` fragment and compares the address to Kubernetes' present endpoint instead of inventing a pod address for the book. A STOP or Python assertion is a failed gate. Do not remove an assertion to make it pass.

The script uses wall-clock timestamps for log selection and a sequence of waits for observation. Chapter 2's time synchronisation matters here. If clocks are wrong or logs are truncated, repair the evidence conditions first. One genuine UPF restart can legitimately cause one restoration cycle during recovery; start this quiet window after that recovery, not across an intentional restart.

3. Test the advertised N2 destination from the RAN machine. The kernel SCTP module was prepared in section 2.10. This Python socket uses Linux's SCTP protocol number 132 and a five-second connection timeout. It closes the test association immediately without claiming a gNB registration.

```bash
# on the RAN host
source ~/lab.env
python3 - <<'PY'
import os, socket
with socket.socket(socket.AF_INET, socket.SOCK_STREAM, 132) as connection:
    connection.settimeout(5)
    connection.connect((os.environ['AMF_N2_IP'], 38412))
print('PASS: SCTP connection to AMF_N2_IP:38412 from the RAN host')
print('NOT TESTED: NG Setup, UE registration or user traffic')
PY
```

You should see:

```text
PASS: SCTP connection to AMF_N2_IP:38412 from the RAN host
NOT TESTED: NG Setup, UE registration or user traffic
```

A successful connection proves the path to the Service's SCTP listener at `$AMF_N2_IP:38412`. It does not make a host socket appear at that address in the server's `ss` output: the Service can forward into a pod. MetalLB service addresses also need not answer ping. Do not replace this test with a TCP probe to the same number or an ICMP echo.

**Check.** Require the pod/storage observations, successful AMF NRF registration evidence, all four PFCP observation messages and the RAN SCTP PASS. Retain the explicit NOT TESTED qualification. No UE traffic gate is claimed yet.

**If it goes wrong.** Repeated `restored`/`restarted`, `No Heartbeat from UPF` or `No UPF available` is O4 until the N4 path is checked. Verify headlessness, advertised name, endpoint and restart order. An idle N2 association dying after minutes is O10: review the Chapter 2 SCTP conntrack timeout on every cluster node. SCTP never connecting suggests O7, missing SCTP support, MetalLB or a route/filter problem. On the WireGuard option, also inspect the return routes and ingress source allowlist from section 2.12. Do not reinstall the whole core to diagnose one service path.

> **With an AI agent.** Give the core-role agent sanitised pod, endpoint and selected AMF/SMF lines. The RAN-role agent may review the transport result. Neither gets restart authority merely because it found a fault.
>
> ```text
> Analyse the Chapter 3 gate outputs. Distinguish pod readiness, NRF discovery, PFCP endpoint identity and external SCTP reachability. Preserve the three-minute observation and actual exit status. Quote only observed messages. Propose one discriminating read-only check for the first failed gate; do not restart, apply configuration, join a gNB or access SIM secrets.
> ```
>
> You run any inaccessible live check and verify elapsed observation yourself. An agent's “healthy” summary cannot substitute for these outputs.

## 3.6 Reach the WebUI and enter SIM1 field by field

**What we are doing.** We are reaching the subscriber administration GUI and creating the first test subscription. A **GUI (graphical user interface)** presents forms and buttons. An **IMSI (International Mobile Subscriber Identity)** identifies a subscription; **MSISDN (Mobile Station International Subscriber Directory Number)** is its dialling identity. The book uses `$SIM1_IMSI=001010000000101` and `$SIM1_MSISDN=100101`. Treat identity fields as strings so leading zeroes survive.

**Why.** A reader should be able to see and understand a subscriber before automating creation of three. The form exposes several different controls named AMF, priority or bandwidth. They are not all the same thing. The subsequent script is the authoritative way to reproduce the complete subscription, including the IMS call rules, consistently.

**Before you start.** Pass section 3.5. Use only the public test credentials from `lab.env` in this exercise. Once you substitute real SIM material, perform the credential entry privately without an agent prompt, screen recording or shared terminal history. The captured figures use test data and show intermediate forms; they are not all completed configurations.

**Steps.**

1. Choose one access route. If the workstation's `kubectl` already reaches the cluster through section 2.9's verified configuration, run:

```bash
# on your workstation; leave this terminal open
source ~/lab.env
export KUBECONFIG="$HOME/.kube/ch02-lab"
kubectl -n open5gs port-forward --address 127.0.0.1 svc/open5gs-webui 9999:9999
```

You should see:

```text
Forwarding from 127.0.0.1:9999 -> 9999
```

`KUBECONFIG` is kubectl's standard client-configuration selector. Chapter 2 created this file and pointed it through the workstation's local API tunnel on port 16443. Keep that Chapter 2 SSH tunnel running too. Set the selector in this terminal; another terminal's export does not carry across automatically. The core-server route in step 2 uses the core's existing client configuration and needs no workstation API tunnel.

**Port forwarding** maps a local TCP port to the selected service port. Open `http://127.0.0.1:9999` in the workstation browser. **Loopback** means that machine's own local networking; `127.0.0.1` in the workstation browser does not refer to the core server. Each page request can add a `Handling connection for 9999` line. Keep the forwarding process running; Ctrl-C ends it.

2. If `kubectl` is only configured on the core, first run this in a core terminal:

```bash
# on the core server; leave this terminal open
source ~/lab.env
kubectl -n open5gs port-forward --address 127.0.0.1 svc/open5gs-webui 9999:9999
```

You should see:

```text
Forwarding from 127.0.0.1:9999 -> 9999
```

This line is now on the core. In a separate workstation terminal establish the **SSH (Secure Shell)** tunnel, an authenticated encrypted connection carrying the local forwarding:

```bash
# on your workstation; leave this second terminal open
source ~/lab.env
ssh -i "$HOME/.ssh/ch02-admin" -o IdentitiesOnly=yes -o ExitOnForwardFailure=yes \
  -N -L 127.0.0.1:9999:127.0.0.1:9999 "$LAB_USER@$CORE_NODE_IP"
```

You should see:

```text
```

Successful forwarding is silent after any local key-unlock prompt; the process stays running. `-N` runs no remote command; `-L` binds workstation loopback port 9999 and connects to core loopback 9999 through SSH; `ExitOnForwardFailure` rejects a failed bind. Use the Chapter 2 administrator identity and verify the core host key as there. The same browser URL now works. Do not run both access methods on the same workstation port simultaneously, and do not add `--address 0.0.0.0` to expose subscriber administration to the whole LAN.

![Figure 3-3: The Open5GS WebUI login page](images/screens/ch03-webui-login.png)

*Figure 3-3: Open http://127.0.0.1:9999 on the workstation after establishing one of the two forwarding routes. The screenshot uses the initial administrator account.*

3. Log in as `admin` with the factory test password `1423`, then change it before entering any non-test material. This default is confirmed by `cloud/open5gs/chart/charts/open5gs-webui/resources/add_admin.sh`: it checks `db.accounts.find()` and inserts the default account only when the collection is empty. Its password hash is part of that bootstrap script. Recreating a WebUI pod does not normally reset an existing account, because the database persists.

In the left menu choose **Account**. Find the row with username `admin` and role `admin`, then click its pencil icon to open **Edit Account**. Enter the same new, unique password from your password manager in the masked **Password** and **Confirm Password** fields. Click **SAVE** and check that the dialogue closes and the WebUI reports that the account was updated. Use the user icon in the upper-right corner to sign out. Sign in with the new password and confirm separately that `1423` is rejected. Retain at least one working administrator account. Keep the new password in your private password manager. [Open5GS account form source](https://github.com/open5gs/open5gs/blob/main/webui/src/components/Account/Edit.js)

> **Not verified in our lab:** Check the account, password and sign-out controls in your Open5GS 2.7.5 WebUI and verify the new login.

![Figure 3-4: The WebUI subscriber list](images/screens/ch03-webui-subscriber-list.png)

*Figure 3-4: The Subscriber view has search and a red plus button. The list shows provisioned test identities; a fresh installation is empty.*

The `999/70` identities visible in the tutorial list belong to UERANSIM's in-cluster acceptance network. **PLMN (Public Land Mobile Network)** is the network identity formed by **MCC (Mobile Country Code)** and **MNC (Mobile Network Code)**. Those records are not extra physical SIMs that you need to copy into a phone, and they do not change the book's `001/01` handset cell. The kit intentionally disables automatic tutorial population. Sections 3.7.3–3.7.5 create one new synthetic `999/70` subscriber for a bounded test and remove that owned record afterwards. Use `$SIM1_IMSI`/`$SIM2_IMSI`/`$SIM3_IMSI` for the three earlier subscriptions; do not reuse a historical screenshot identity as a test UE.

4. Return to **Subscriber**. Search for the SIM1 IMSI before clicking plus. If it already exists, open and inspect it rather than creating a duplicate. The pencil edits; the bin deletes; the close icon dismisses the detail dialogue box. Do not test the bin on an active subscriber. Creating a second record with the same identity is not a safe way to update the first.

![Figure 3-5: A subscription contains slice, sessions and policy](images/diagrams/ch03-subscriber-model.svg)

*Figure 3-5: One subscriber owns security and UE-wide AMBR. Its default slice contains two DNN sessions. The IMS session has two media PCC templates, filled dynamically through N5 later; these are not additional subscribers or additional DNNs.*

5. Click the red plus to open **Create Subscriber**. Fill the identity and security fields as follows. **K**, sometimes called **Ki**, is the 128-bit long-term authentication key. **OP (Operator Variant Algorithm Configuration Field)** is an input to the authentication algorithm; **OPc** is its subscriber-specific derived operator value. The form's **USIM (Universal Subscriber Identity Module) Type** selector chooses which representation you are providing. Select **OPc** for `$SIM_OPC`; entering OPc while selecting OP produces different authentication calculations.

The security **AMF (Authentication Management Field)** is a two-byte authentication parameter, unrelated to the Access and Mobility Management Function despite sharing letters. Its value here is `$SIM_AMF=8000`. **SQN (sequence number)** is the authentication freshness counter maintained by card and network. The new script-created database record starts at zero; after authentication it can advance or resynchronise. Do not reset SQN on a live subscription to make a screenshot look like a fresh one.

Table 3-3: SIM1 identity and security fields; values come from the public test environment.

| Form field | What to enter | Reason |
|---|---|---|
| IMSI | `$SIM1_IMSI` → `001010000000101` | Exact identity, including leading zeroes |
| MSISDN, added with the blue plus | `$SIM1_MSISDN` → `100101` | Dialling identity for Chapter 9 |
| Subscriber Key, K | `$SIM_K` → `465B5CE8B199B49FAA5F0A2EE238A6BC` | Public test key, 32 hexadecimal digits |
| AMF | `$SIM_AMF` → `8000` | Authentication field, not an NF identifier |
| USIM Type | `OPc` | Matches the supplied derived operator value |
| Operator Key | `$SIM_OPC` → `E8ED289DEBA952E4283B54E88E6183CA` | Public test OPc, 32 hexadecimal digits |
| SQN, if editable in this form | `0` for a newly created test record | Network-side initial counter; script sets it explicitly |

The captured creation form does not expose SQN in its top portion; its detail view displays it. Do not invent a required SQN input if your creation form has none. The database check must confirm that the field exists, while its later value is runtime state. In this notation, 32 hex digits encode 16 bytes, or 128 bits. Copy the entire public value, not the shortened label in a screenshot inventory.

![Figure 3-6: Create Subscriber identity and security fields](images/screens/ch03-webui-create-subscriber-1.png)

*Figure 3-6: The SIM1 test form shows IMSI, K, authentication AMF, OPc selection and UE-AMBR controls. Add the MSISDN using the blue plus; the screenshot is not a substitute for the full values in Table 3-3.*

6. Set subscriber-wide rate and permission fields. **AMBR (Aggregate Maximum Bit Rate)** limits aggregate non-guaranteed traffic at its specified scope. **Uplink** is UE towards network; **downlink** is network towards UE. Set UE-AMBR downlink and uplink to `1` with unit `Gbps`, meaning one billion bits per second. This is a subscription ceiling, not measured radio throughput or a reservation of that capacity. The script stores the equivalent `1000000000` with unit `0`, meaning bits per second.

Choose `SERVICE_GRANTED` for subscriber status. Keep operator-determined barring at numeric `0`, as the kit script does. **Barring** is an operator restriction on service access. The screenshot's wording for numeric zero can be confusing; the stored code, not an interpretation of its dropdown sentence, must agree with the provisioning script. Do not select another code in an attempt to translate the label yourself.

7. In **Slice Configurations**, select SST `$SST=1`, type SD `$SD=000001` and tick **Default S-NSSAI**. A blank SD is a different subscription from the specified SD. The existing capture below deliberately shows the control layout before that field was completed. Enter six hex digits, without the `0x` used in AMF YAML. One default slice is sufficient for this chapter.

![Figure 3-7: Slice and session controls in the creation form](images/screens/ch03-webui-create-subscriber-2.png)

*Figure 3-7: The slice form shows an empty SD field. Complete it with 000001 before saving. The first session is internet; add the separate ims session below it.*

8. Under this same slice, configure **DNN/APN** `internet`. **APN (Access Point Name)** is the older service-name label still used by phone settings and this form. Set type `IPv4v6`, meaning the subscription permits IP version 4 and version 6. The kit's session type code is 3. The actual pools in this chapter supply IPv4; selecting IPv4v6 does not create an IPv6 pool or prove IPv6 connectivity. The phone's later IPv4-only data setting can use the IPv4 part.

**QoS (Quality of Service)** describes traffic treatment. **5QI (5G QoS Identifier)** identifies a QoS characteristic set; **QCI (QoS Class Identifier)** is the older label shown alongside it in the interface. Set the internet default to 5QI 9. **ARP (Allocation and Retention Priority)** controls admission/pre-emption decisions, not the scheduler's ordinary packet priority. Set ARP priority level 8, capability Disabled and vulnerability Enabled, matching the script's stored values 1 and 2 respectively. **Pre-emption capability** means permission to displace lower-priority allocation; **pre-emption vulnerability** means permission to be displaced. A smaller priority-level number represents a stronger admission priority.

Set internet Session-AMBR to 1 Gbps in each direction too. UE-AMBR and Session-AMBR have different scopes even when both happen to be equal. Leave fixed UE and SMF addresses blank; dynamic allocation is intended. A fixed SMF IP here would defeat the changing-pod design. Do not type `$AMF_N2_IP`, `$INTERNET_GW` or a MetalLB address into the UE's fixed-address field.

![Figure 3-8: Internet session QoS and AMBR controls](images/screens/ch03-webui-create-subscriber-3.png)

*Figure 3-8: The form shows 5QI, ARP and Session-AMBR. Set vulnerability Enabled to match provision.py; the form shows Disabled. Values in the instructions and final database gate govern the saved record.*

![Figure 3-9: Address overrides and PCC controls](images/screens/ch03-webui-create-subscriber-4.png)

*Figure 3-9: Leave fixed address overrides empty. The PCC plus controls are used for the IMS session's media templates, not for the internet session.*

9. In the SIM1 editor, find **Slice Configurations** for SST `1` and SD `000001`. Use the plus under **Session Configurations** to add a second session inside that slice. If `ims` already exists, use its existing fields. In **DNN/APN** enter `$DNN_IMS` (`ims`). Select **Type** `IPv4v6`, **5QI/QCI** `5`, **ARP Priority Level** `1`, **Capability** `Disabled` and **Vulnerability** `Enabled`. In **Session-AMBR Downlink** and **Session-AMBR Uplink**, enter `1` and select **Gbps** in each **Unit** field. These values apply to the default IMS signalling session.

Use the plus under the IMS session's **PCC Rules** to add each of the two rules in Table 3-4. Set **5QI/QCI**, **ARP Priority Level**, **Capability** and **Vulnerability** on each. **GBR (Guaranteed Bit Rate)** is the requested guaranteed rate. **MBR (Maximum Bit Rate)** is a maximum for that flow. Enter the table's values in **GBR Downlink**, **GBR Uplink**, **MBR Downlink** and **MBR Uplink**. Set the **Unit** alongside each to **Kbps** (thousands of bits per second). Leave each flow list empty and use the subscriber form's **SAVE** button in step 10. [Open5GS subscriber form source](https://github.com/open5gs/open5gs/blob/main/webui/src/components/Subscriber/Edit.js)

Table 3-4: IMS media PCC templates matching provision.py exactly.

| Rule | 5QI | ARP priority | Capability / vulnerability | GBR DL and UL | MBR DL and UL | Flows |
|---|---|---|---|---|---|---|
| Voice | 1 | 2 | Enabled / Disabled | 128 Kbps | 128 Kbps | Empty |
| Video | 2 | 4 | Enabled / Enabled | 1024 Kbps | 2048 Kbps | Empty |

A **flow filter** identifies packet direction and address/port criteria. Keep each rule's flow list empty: N5 supplies the negotiated media details at call time. Do not put guessed phone addresses or ports into a permanent subscription. Internet has an empty PCC rule list; IMS has these two rules. Section 3.7 explains why PCF needs the templates before a call.

> **Not verified in our lab:** In your Open5GS 2.7.5 WebUI, confirm the session and PCC controls, rate units and whether a rule saves with an empty flow list. Check the saved record with section 3.7’s database gate.

10. Click **SAVE**. In **Subscriber**, search for `$SIM1_IMSI` again and open its card. The record should show `$SIM1_IMSI` and `$SIM1_MSISDN` (defaults `001010000000101` and `100101`) and the default slice SST `1` / SD `000001`. Under that slice look for `internet` with 5QI `9` and ARP `8`, and `ims` with 5QI `5` and ARP `1`. Both should show `IPv4v6` and Session-AMBR of `1 Gbps` or its equivalent in each direction. Confirm that the `ims` entry shows both PCC rules from Table 3-4. Use the pencil to reopen the saved editor and check any fields that the detail view omits, including the empty flow lists. Figure 3-10 shows the detail view with only the internet session and an advancing SQN.

![Figure 3-10: The subscriber detail dialogue box](images/screens/ch03-webui-subscriber-detail.png)

*Figure 3-10: SIM1 detail with SST 1, SD 000001 and internet QoS. The SQN is runtime state. Complete ims and its policy before considering the subscription ready for Chapter 9.*

**Check.** The workstation reaches the login page through a loopback-only forwarding route, the new administrator password works and `1423` fails, and SIM1's saved record passes the WebUI read-back in step 10. Keep password verification private. Run section 3.7's database gate after provisioning the remaining two subscribers. It checks the stored values beyond what fits in one dialogue box. Use section 3.5's log and transport gates to verify NF readiness.

**If it goes wrong.** Connection refused on workstation loopback usually means the forward or tunnel ended, or it was started on the wrong machine. A local port collision needs the other use of port 9999 stopped deliberately, not a public bind. A failed initial login on an existing database can mean the password was already changed; do not delete `accounts` as a reset shortcut. Authentication failure after later radio attachment needs private verification of IMSI, key, OPc/OP selection and card-side settings. Do not paste a database dump into an agent to ask which key is wrong.

> **With an AI agent.** Give it the public form/schema instructions and screenshots, never real keys or the new administrator password. Let it compare field names and explain mismatches. The human performs secret-bearing form work and owns subscriber writes.
>
> ```text
> Review my sanitised subscriber field checklist against provision.py. Check OPc versus OP, authentication AMF versus the NF, SD formatting, both DNNs, default QoS, ARP and the two empty-flow PCC templates. Do not log in, read a credential file, submit a subscriber or print secret values. Identify any form field whose label is not confirmed by the supplied screenshots.
> ```
>
> You verify the saved record and login change yourself. A filled form before SAVE is not database evidence.

## 3.7 Provision all three subscriptions once, ready for N5

**What we are doing.** We are creating the same complete subscription for SIM1, SIM2 and the separate software UE identity SIM3 using `cloud/subscribers/provision.py`. The input is a private **JSON (JavaScript Object Notation)** file. JSON objects contain named fields; an array contains a list of objects. We then query MongoDB without dumping security values.

**Why.** The WebUI teaches the schema, but a repeatable file prevents forgetting the second DNN or a nested PCC rule. Fault O15 was PCF refusing call QoS with status 403 because IMS media PCC templates were absent. Provisioning internet alone would allow browsing while leaving Chapter 9 a hidden subscriber repair. We prepare all three identities now, while their authentication counters and sessions are unused.

**Before you start.** The core gates pass. SIM1's manual exercise is complete or intentionally skipped in favour of this authoritative scripted route. The provisioner replaces existing records, so agree any overwrite before running it. Never run it casually against attached subscribers: it resets SQN to zero and replaces the complete subscription. In this first-build sequence, no real card has yet been used. The private file belongs to the human operator, not the agent's prompt context.

**Steps.**

1. Build `secrets/subscribers.json` using only the loaded book values. The structure is based on `secrets.example/subscribers.json`; do not copy its historical example identities or card annotations. The following writes no key to standard output or a command argument, refuses to overwrite an existing file and sets private directory/file modes. A **file mode** specifies owner, group and other-user permissions; 700 restricts the directory to its owner and 600 restricts file read/write likewise. `umask 077` prevents newly created files being accessible to other users.

```bash
# on the core server, in a private human-controlled terminal
source ~/lab.env
cd "$KIT"
umask 077
python3 - <<'PY'
import json, os, pathlib, re
root = pathlib.Path(os.environ['KIT']) / 'secrets'
if root.is_symlink():
    raise SystemExit('STOP: secrets directory must not be a symlink')
root.mkdir(mode=0o700, exist_ok=True)
root.chmod(0o700)
for key in ('SIM_K', 'SIM_OPC'):
    if not re.fullmatch(r'[0-9a-fA-F]{32}', os.environ[key]):
        raise SystemExit('STOP: invalid key length/format; inspect privately')
records = [dict(imsi=os.environ[f'SIM{i}_IMSI'], msisdn=os.environ[f'SIM{i}_MSISDN'],
                k=os.environ['SIM_K'], opc=os.environ['SIM_OPC'], amf=os.environ['SIM_AMF'],
                sst=int(os.environ['SST']), sd=os.environ['SD'], ims=True) for i in (1, 2, 3)]
with (root / 'subscribers.json').open('x', encoding='utf-8') as output:
    json.dump(records, output, indent=2)
    output.write('\n')
(root / 'subscribers.json').chmod(0o600)
print('PASS: private three-subscriber input created; contents not printed')
PY
stat -c '%a %n' secrets secrets/subscribers.json
git check-ignore --no-index secrets/subscribers.json
```

You should see:

```text
PASS: private three-subscriber input created; contents not printed
700 secrets
600 secrets/subscribers.json
secrets/subscribers.json
```

If the file already exists, the exclusive `open('x')` fails. Inspect it privately and reconcile the intended subscribers rather than deleting it to satisfy the exercise. Git's ignore rule is not encryption and does not remove an already tracked secret. **Git** is the version-control tool used for the kit; an **ignore rule** excludes matching untracked files from normal additions.

For the unchanged public test defaults, the created JSON is exactly this data, ignoring indentation. This printed example is safe only because every key is the published test key in `book/lab.env`; do not reproduce your private replacement values in chapter notes.

```json
[
  {"imsi":"001010000000101","msisdn":"100101","k":"465B5CE8B199B49FAA5F0A2EE238A6BC","opc":"E8ED289DEBA952E4283B54E88E6183CA","amf":"8000","sst":1,"sd":"000001","ims":true},
  {"imsi":"001010000000102","msisdn":"100102","k":"465B5CE8B199B49FAA5F0A2EE238A6BC","opc":"E8ED289DEBA952E4283B54E88E6183CA","amf":"8000","sst":1,"sd":"000001","ims":true},
  {"imsi":"001010000000103","msisdn":"100103","k":"465B5CE8B199B49FAA5F0A2EE238A6BC","opc":"E8ED289DEBA952E4283B54E88E6183CA","amf":"8000","sst":1,"sd":"000001","ims":true}
]
```

`imsi` selects the database identity; `msisdn` supplies its lab dialling number; `k`, `opc` and `amf` supply security inputs. `sst` is numeric but `sd` is a six-character string. `ims: true` asks the provisioner to include the IMS DNN and its rules. SIM3 stays a software UE identity, even if that UE never needs to make a call; do not put it in a phone and simultaneously start a software UE with the same identity.

2. Provision Open5GS now, without calling the absent IMS subscriber server:

```bash
# on the core server, with the human's permission for these subscription writes
cd "$KIT"
python3 cloud/subscribers/provision.py secrets/subscribers.json --no-ims
```

You should see these literal messages among any MongoDB shell output:

```text
open5gs: 001010000000101 ok
open5gs: 001010000000102 ok
open5gs: 001010000000103 ok
```

These are generated by the kit script, not captured authentication events. Require a zero exit status and the database gate below. The option name is easy to misunderstand: `--no-ims` suppresses the **PyHSS**, the IMS subscriber/authentication server, provisioning subprocess. It does **not** remove the IMS DNN or PCC rules from Open5GS when the record has `ims: true`. Chapter 9 will provision PyHSS after it exists; that later task must avoid resetting live Open5GS counters as an incidental side effect.

3. Read what the script writes. These real function calls define the default sessions and media rules:

```python
sessions = [session("internet", 9, 8, [])]
if s.get("ims", True):
    sessions.append(session("ims", 5, 1, [pcc(1, 2, 2, 1, 128, 128), pcc(2, 4, 2, 2, 1024, 2048)]))  # ARP cap/vul as live: 2/1 voice, 2/2 video
```

`session(name, qi, prio, pcc)` returns a document with `type: 3`, default QoS index, ARP priority, capability 1, vulnerability 2, the shared AMBR and the supplied rule list. `pcc(qi, prio, cap, vul, gbr, mbr)` supplies each rule's QoS, two-direction GBR/MBR with unit 1, and `flow: []`. Its numeric capability/vulnerability values match Tables 3-2 and 3-3. Do not infer those values from the shortened function name; read the returned dictionary.

The top-level document sets `schema_version: 1`, IMSI and MSISDN array, one default slice, security with `op: None`, UE AMBR, `access_restriction_data: 32`, `network_access_mode: 0`, `subscriber_status: 0`, `operator_determined_barring: 0`, `subscribed_rau_tau_timer: 12`, and `__v: 0`. The empty `mme_host`, `mm_realm` and `purge_flag` arrays are schema fields retained by this combined Open5GS database model. They do not enable an MME we disabled earlier. The timer field is part of the stored compatibility schema, not the cause or fix for O11's two-minute re-registration.

Each write uses `db.subscribers.replaceOne` with `{upsert:true}`. **Upsert** means insert if the matching identity is absent, otherwise replace it. Replacement discards manual fields omitted by the script; it is not a merge preserving previous edits. The security object adds `sqn: Long.fromNumber(0)`, a MongoDB 64-bit integer representation of zero. This is why a repeated successful run is not operationally harmless on an already authenticated SIM.

The script runs `kubectl -n open5gs exec -i deploy/open5gs-mongodb -c mongodb -- mongosh --quiet open5gs`, passing generated JavaScript on standard input. **Exec** runs a command in a selected container; **mongosh** is the MongoDB shell. The credentials are in that input, not process arguments. Do not enable shell tracing, log input streams or paste the file into an agent to inspect it. The file's private permissions do not protect it from every process running as your account, so keep access deliberate.

Without `--no-ims`, it selects IMS-enabled entries with MSISDNs, creates a mode-600 temporary JSON file, invokes `cloud/ims/provision-pyhss.py` with identity/number mappings, and deletes the temporary file in a `finally` block. It is not a transaction spanning both databases: Open5GS writes can have succeeded before a PyHSS failure. The no-IMS option avoids that known missing-service dependency in this chapter.

4. Verify stored records without printing them. First check basic database availability and the exact test count:

```bash
# on the core server
kubectl -n open5gs exec deploy/open5gs-mongodb -c mongodb -- \
  mongosh --quiet open5gs --eval 'db.runCommand({ping:1}).ok'
kubectl -n open5gs exec deploy/open5gs-mongodb -c mongodb -- \
  mongosh --quiet open5gs --eval 'db.subscribers.countDocuments()'
python3 "$KIT/book/tools/ch03-check-subscribers.py"
```

You should see, for a fresh database containing only the three book identities:

```text
1
3
PASS: SIM1 identity, security structure, slice, two DNNs and N5 PCC
PASS: SIM2 identity, security structure, slice, two DNNs and N5 PCC
PASS: SIM3 identity, security structure, slice, two DNNs and N5 PCC
NOT TESTED: SIM key equality, radio attach, user traffic or IMS registration
```

The helper checks uniqueness per identity, status, dialling number, key/OPc structure and authentication AMF, default slice, two session types and AMBR values, default QoS/ARP, both media PCC rates/ARP and empty flow lists. It also rejects duplicate identities or dialling numbers in the book variables. It compares rates after converting their stored unit: `1` with unit `3` and `1000000000` with unit `0` both mean 1 Gbps. Thus the WebUI's units and the provisioner's units can pass the same check without rewriting an equivalent record. The PCF template documents units 0–4 as **bps (bits per second)**, Kbps, **Mbps (megabits per second)**, Gbps and **Tbps (terabits per second)**; each step is a factor of 1000. A megabit is a million bits; a terabit is a trillion bits. An incorrect unit still fails even when its displayed number looks right.

The helper permits SQN to advance by requiring its presence rather than forcing it back to zero. It does not compare the private card's actual key to the database key. No stored key, OPc, SQN or full document is printed. It bounds the database subprocess at 90 seconds; an inaccessible query is a failed check. Additional intentional subscribers make the total exceed three; that needs an inventory explanation, not deletion to satisfy the example.

Reload the WebUI Subscriber list and inspect SIM1–SIM3. Use the same database checks for records created by script or in the WebUI. A count alone cannot prove the nested PCC rules exist. Conversely, a correct PCC rule document cannot prove a phone has completed authentication.

### 3.7.1 Why the two DNNs and empty PCC filters matter

The internet and IMS sessions are separate packet-service associations within one subscription/slice. Internet uses `10.45.0.0/16` through the NAT internet UPF. IMS later uses `10.46.0.0/16` through the IMS UPF, with P-CSCF at `$PCSCF_IP`. One subscriber can therefore have two UE IP addresses, one per DNN. Do not make two subscribers with the same IMSI to represent them.

The default IMS 5QI 5 carries signalling. A voice call needs policy for 5QI 1, and a video call policy for 5QI 2. In this Open5GS version the IMS design uses N5 rather than the older Rx interface. **Rx** is the older application-to-policy Diameter interface; the kit's IMS notes state that this PCF has no Rx implementation. The P-CSCF acts as AF and submits media requirements to PCF. PCF uses the subscriber's IMS PCC templates to authorise them. The recorded missing-template outcome was 403, not a broken radio link.

**SDP (Session Description Protocol)** describes negotiated media addresses, ports and formats. Those are known at call setup, so the subscription's media `flow` arrays stay empty. N5 supplies the actual flows. PCF's decision reaches SMF, which updates UPF rules and sends the session-resource modification through AMF to the gNB. A **QFI (QoS Flow Identifier)** labels a flow within a PDU session; it is not the 5QI and must not be entered as a subscriber-wide identifier. A **DRB (Data Radio Bearer)** is the radio transport relationship carrying mapped traffic. The kit's later OAI implementation maps these flows to the session's bearer; a PCC record alone does not promise a dedicated radio GBR bearer or working uplink per-flow policing.

The engineering report also qualifies the stored media rates: PCF uses those bit rates as fallbacks when SDP supplies no bandwidth line beginning `b=`. Therefore Table 3-4 reproduces the required subscriber policy; it is not proof that every call is assigned exactly those rates or that the radio can guarantee them. Chapter 9 must inspect the actual negotiated media, N5 decision and resulting QoS flow. This separates three facts that are easy to confuse: permission in the database, policy selected for a particular call, and packets carried successfully by that flow.

The local OAI source corroborates that boundary. In `$OAI_DIR/openair2/RRC/NR/rrc_gNB_NGAP.c`, function `nr_rrc_update_qos()`, around lines 955–991 of the deployed tree, the new-flow branch calls `nr_rrc_get_pdusession_drb()`, adds the QoS entry and assigns `qos->drb_id = drb_id`. It uses the session's existing DRB. A core policy document cannot change that radio implementation by itself.

OAI is the radio implementation built in Chapter 4. Its session-modification and packet-handling fixes belong there and in Chapter 9, not in a core chart patch. This chapter presents no OAI source patch. The core's promise at this point is that the subscription permits the policy, not that an unbuilt radio can execute it. Carry the complete policy gate forward so Chapter 9 can diagnose signalling and media without rediscovering a missing database rule.

### 3.7.2 Where open5gs-dbctl fits

`open5gs-dbctl` is a command-line subscriber administration tool used in the historical tutorial. The vendored root values identify image `gradiant/open5gs-dbctl:0.10.3`, and the history records commands `add`, `add_ue_with_apn` and `add_ue_with_slice`. The slice form takes IMSI, K, OPc, APN, SST and SD in that order. It is useful for simple tutorial identities, but it is not this chapter's complete IMS/PCC provisioner.

There is no `open5gs-populate` deployment in our build because population is disabled. Consequently, blindly copying the history's `kubectl exec ... open5gs-populate` command will fail. Do not enable a tutorial populate workload simply to obtain a shell on a live core. It can introduce tutorial subscribers and another image dependency. The scripted path above uses the installed database container instead.

For understanding the old interface, this is the history's complete test-only pattern expressed with book values. It is an alternative for an already authorised tutorial environment with a populate container, not an extra action in this chapter:

```bash
# on the core server; PUBLIC TEST KEYS ONLY, and only if a reviewed populate deployment already exists
kubectl -n open5gs exec deploy/open5gs-populate -- \
  open5gs-dbctl add_ue_with_slice "$SIM3_IMSI" "$SIM_K" "$SIM_OPC" "$DNN_INTERNET" "$SST" "$SD"
```

You should see an acknowledged database write in that historical environment. The report records this result field:

```text
acknowledged: true
```

It also records cosmetic `EACCES` history-file warnings. On our intended build, the missing deployment is expected, so do not run this block as an acceptance gate. The tool exposes key arguments to process inspection and creates only the simple subscription described by that subcommand. Use the private-file provisioner for the actual build, and never use this argument-based example after replacing the public test keys.

**Check.** Require private file modes/ignore behaviour, successful provisioner exit, MongoDB ping and the three detailed helper PASS lines. Keep the NOT TESTED line. If you used the manual WebUI route, compare its result to the same schema before accepting it. Chapter 9 receives already provisioned two-DNN Open5GS subscribers; PyHSS provisioning remains an explicit later dependency.

**If it goes wrong.** Wrong argument path is a local file issue. `mongosh` missing means the running MongoDB image differs from the expected kit environment; investigate image references rather than copying credentials into another tool. An Open5GS success followed by IMS failure often means `--no-ims` was omitted before PyHSS existed; inspect the successful records before retrying anything. Missing 5QI 1/2 rules is O15. A live subscriber's SQN/key mismatch must be handled privately with the SIM custodian; do not repeatedly replace records until authentication happens to work.

> **With an AI agent.** Supply only the public example schema, provisioner source and helper PASS/STOP messages. The human creates and supplies the real private file locally; the agent does not read it as part of ordinary book assistance.
>
> ```text
> Audit provision.py and ch03-check-subscribers.py using synthetic public test data. Explain replaceOne/upsert, SQN reset, --no-ims semantics, both default sessions and each PCC rule. Do not read secrets, print key values, write the live database or rerun provisioning. Show the helper's actual result, or give the human the exact command if cluster access is unavailable.
> ```
>
> The human verifies private input ownership, authorises the one-time write and later verifies card-side authentication. Source review cannot establish secret equality.

### 3.7.3 Prepare a simulated core acceptance path with UERANSIM

**What we are doing.** We are proving the core with no physical RAN at all. UERANSIM still has a process called a gNB: it sends real N2 messages and real N3 packets, while substituting a software radio-link protocol between its gNB and UE. It has no OAI waveform processing, RF converters, sample clocks or physical antenna. This removes hardware uncertainty before Chapter 4. The **test PLMN** here is `999/70`, already supported by section 3.2's AMF and NRF values. The physical handset PLMN remains `$MCC/$MNC`, normally `001/01`.

**MSIN (Mobile Subscription Identification Number)** is the subscriber-number part after MCC and MNC in an IMSI. The chart calls its ten-digit suffix `ues.initialMSISDN`, but in `chart/resources/ue.yaml` it is concatenated into the permanent identity:

```yaml
supi: 'imsi-{{ .Values.mcc }}{{ .Values.mnc }}{{ .Values.ues.initialMSISDN }}'
```

That misleading chart name is not a request to assign a telephone number. Our new test record has no MSISDN and no IMS subscription. It requests only the internet DNN on `$SST/$SD`. The helper uses the same public `$SIM_K` and `$SIM_OPC` inputs as the book, without printing them. The normal three SIM records are not edited. The synthetic suffix below is a new public book example, not a copied identity from our private deployment.

**Why.** The historical in-cluster acceptance measured **562 Mbit/s** with a 30-second iperf3 test and **18.1 ms** mean round-trip time for five Internet pings. **Mbit/s** means millions of bits per second; **ms** means milliseconds. Those are our results, recorded in `docs/history/text/part3-report.md` and the changelog, not minimums or promises for the reader. The throughput target was an in-cluster server; the latency target was an external resolver. They were different paths. Neither result measures RF throughput, TDD switching or phone performance.

**Before you start.** Pass sections 3.5 and 3.7. Have Python's YAML module from section 3.3, Helm and kubectl, the chart's vendored `common` dependency and its `gradiant/ueransim:3.2.6` image already available on candidate nodes. **iperf3** is a traffic generator/receiver for measuring a defined path's transport rate. The history confirms its use, but check that the exact cached image includes it. Do not fetch dependencies or images implicitly on an isolated host. Do not use `remote-worker-values.yaml`: it intentionally starts no gNB and no UE.

Before joining the live AMF, inspect current UE activity and agree the quiet test window with the human operator, using Chapter 4 section 4.7's live-core checks. A fresh core with no external gNBs is the simplest first use. Use the reserved `$RFSIM_GNB_ID` only if no other test uses it. Stop the OAI rfsim pair before this test; stop UERANSIM before that pair. A namespace separates object names, not AMF peer identities or core capacity. Keep one core instance and do not reorder its GUAMI entries to suit this short test: the `001/01` handset PLMN stays first. The source history warns that a secondary-PLMN UE can receive a first-PLMN temporary identity and re-register. If that happens, retain the trace and stop the acceptance attempt; do not silently present it as sustained stability.

**Steps.**

1. **Simulated:** define the acceptance-only variables in your `~/lab.env`, then load them. Use the defaults below for this test.

   ```bash
   # on the core server; persist these acceptance-only assignments in ~/lab.env
   source ~/lab.env
   : "${UERANSIM_MCC:=999}"
   : "${UERANSIM_MNC:=70}"
   : "${UERANSIM_MSIN:=0000000901}"
   : "${UERANSIM_NS:=ch03-acceptance}"
   : "${UERANSIM_RELEASE:=ch03-ueransim}"
   : "${UERANSIM_UE_IP:=}"
   : "${UERANSIM_IPERF_IP:=}"
   export UERANSIM_MCC UERANSIM_MNC UERANSIM_MSIN UERANSIM_NS UERANSIM_RELEASE
   export UERANSIM_UE_IP UERANSIM_IPERF_IP
   umask 077
   python3 "$KIT/book/tools/ch03-ueransim-prepare.py"
   stat -c '%a' "$HOME/ch03-ueransim" "$HOME/ch03-ueransim/values.yaml"
   ```

   You should see:

   ```text
   PASS: private single-UE inputs prepared; no cluster contacted
   700
   600
   ```

   The helper refuses an existing output directory. Preserve it under a new private run name after its teardown; do not overwrite an unresolved run. Its `need()` checks formats without echoing credentials. It fixes this exercise to `999/70`, checks the authentication AMF value against the template's literal `8000`, and rejects shared namespaces. It reads the image reference from the chart's own values rather than inventing another traffic image. `IfNotPresent` uses an already cached image; it does not magically supply an absent one.

2. Read the source of both new helpers and the chart before applying their output. The decisive chart lines in `templates/ues-deployment.yaml` are:

   ```yaml
   env:
     - name: GNB_HOSTNAME
       value: {{ template "common.names.fullname" . }}
   args:
     - ue
     - -n
     - {{ .Values.ues.count | quote }}
   ```

   In `resources/ue.yaml`, however, `gnbSearchList` reads `${GNB_IP}`. The post-renderer, a program that modifies Helm's generated resources before installation, adds the variable actually read and initially stops the UE:

   ```python
   obj['spec']['replicas'] = 0
   variables.append(dict(name='GNB_IP', value=release))
   ```

   The added line is inside the UE Deployment's container environment. The replica line is inside its Deployment specification. `fullnameOverride` makes the gNB's Service name exactly `$UERANSIM_RELEASE`, so the injected name resolves within the dedicated namespace. This incorporates fault U2's workaround into each install/upgrade rather than depending on a forgotten later `kubectl set env`. The UE's real argument list must be exactly `['ue', '-n', '1']`. Fault U5 is `Bad constructed NAS message` with several UEs in one process. Keep `ues.count: 1`; scaling means additional deliberately allocated single-UE processes, not changing this count.

3. Review the generated identity correction. `cloud/ueransim/chart/resources/gnb.yaml` starts with:

   ```yaml
   nci: '0x0000000100'
   idLength: 32
   ```

   The post-renderer replaces those two lines in the gNB ConfigMap's `gnb.yaml` data. With the book defaults they become:

   ```yaml
   nci: '0x00000e0f4f'
   idLength: 28
   ```

   **NCI (NR Cell Identity)** is the 36-bit cell identifier; `idLength` chooses how many high bits identify the gNB. The calculation is `NCI = (RFSIM_GNB_ID << 8) | (RFSIM_NR_CELL_ID & 255)`. **Bit shift** moves the gNB value into the upper 28 bits; **bit mask** keeps the low eight cell bits. Here the gNB is `0xe0f`, and the low cell byte is `0x4f`. The resulting UERANSIM NCI is derived from the two reserved inputs; it is not numerically equal to OAI's complete `$RFSIM_NR_CELL_ID`. This explicit packing avoids claiming two independent identities can both be copied literally into one packed field. Verify that neither the gNB ID nor derived NCI collides with any existing site. Changing the release name alone does not allocate a new gNB identity.

4. Review the generated subscriber scripts in `~/ch03-ueransim` privately; never display their keys in an agent prompt or shared transcript. Their schema follows `cloud/subscribers/provision.py`: `schema_version: 1`, an internet session of type 3 in the stored core schema, 5QI 9/ARP 8, the selected slice and the public authentication inputs. The UE itself requests IPv4. Type 3 permits IPv4v6 in the subscription; that does not force the UE to request both. `Long.fromNumber(0)` initialises the authentication sequence state. This is a new identity; do not reset an existing subscriber's sequence counter.

   The kit provisioner's key write is `db.subscribers.replaceOne(..., {upsert:true})`, which can replace existing subscriptions. For this acceptance test we deliberately use `insertOne`, after rejecting any existing IMSI. The new document also has `book_ch03_acceptance`, a random **ownership token**, a value identifying this one prepared run. Cleanup matches both IMSI and that token. The generator places its JSON `selector` inside `db.subscribers.deleteOne(...)`, followed by a requirement that exactly one record was deleted. It never deletes all `999/70` records, all test records or the book's normal three subscriptions. MongoDB access still needs the human's permission for this one subscription write.

5. **Cabled / conducted:** prepare the core and normal SIM3 subscription exactly as earlier in this chapter, but leave the UERANSIM release absent. Use Chapters 6 and 7's protected two-SDR path, or a shield-box phone, after section 1.8.7's budgets and calibration. There is no “cabled UERANSIM” flag: its missing PHY cannot be replaced by coax. FDD n1 needs both separated paths; TDD n78 needs its validated pattern and hardware switch timing. **Over the air:** use the same core gates and normal subscriber through the authorised Chapter 6/7/8 cell after Chapter 5. Do not deploy a second simulated UE with the identity of the active hardware UE.

**Check.** Before deploying anything, require the helper's PASS, private file modes, one UE argument, correct PLMN/session slice, distinct gNB/NCI and a quiet-window agreement. Inspect the chart's two slices in the core values but use only `$SST/$SD` here. No key-bearing file may enter shared output. This is a configuration gate, not an attach result.

**If it goes wrong.** Existing output directory: recover its teardown state before preparing another. Existing subscriber: choose a new synthetic suffix in `~/lab.env` and render a fresh run; never overwrite the found record. Missing chart dependency: obtain the approved offline artefact; do not add a network dependency update to this procedure. `999/70` absent from core configuration: stop and reconcile the reviewed section 3.2 values during maintenance. Do not change the main physical cell to `999/70` or add a second PLMN to that OAI cell.

> **With an AI agent.** Give it public chart sources, the two helpers and sanitised structure-only output. Allow isolated helper edits; no cluster writes.
>
> ```text
> Audit this single-UE UERANSIM acceptance preparation. Trace GNB_IP,
> packed NCI/idLength, both slice locations, one UE per process and the
> insert-only/owned-delete subscriber scripts. Do not read key-bearing output,
> deploy, contact the core, reorder GUAMIs or overwrite any subscriber.
> Show source anchors, complete diffs and offline checks; list runtime gates
> that the human must execute during the agreed test window.
> ```
>
> The human reviews the private inputs, identity inventory and actual gates before permitting deployment.

### 3.7.4 Deploy, register and establish one simulated packet session

**What we are doing.** We are starting the software gNB first, then its single UE, and testing registration separately from a **PDU session**, the subscriber's packet-service association. The dedicated namespace contains only this experiment. The core remains in `open5gs`. The deployment does not restart AMF, SMF or UPF.

**Why.** Fault U1 arose from using a short AMF Service name in a different namespace. The kit's historical values solve it with `open5gs-amf-ngap.open5gs.svc.cluster.local`. This exercise uses the already checked `$AMF_N2_IP` value through `amf.ip`, which the gNB Deployment template selects before `amf.hostname`. That deliberately tests the same exposed N2 endpoint the later RAN host will use. It remains an in-cluster gNB; it does not prove the external RAN host's N2 route. Keep section 3.5's external transport gate too.

**Before you start.** Section 3.7.3 passes, the operator has checked active UEs at every live site, the reserved test IDs are free and the bounded window is active. Have the namespace and release absent. A pre-existing namespace is not permission to use it. The generated manifest and Helm release contain public test key material inside a ConfigMap/Helm state; keep cluster access restricted and remove the namespace after the run. These examples use only the public test keys, never production credentials.

**Steps.**

1. **Simulated:** check availability, insert only the owned subscriber, then create the dedicated namespace. Each block stops on an unexpected collision; do not bypass it by deleting a found object.

   ```bash
   # on the core server; human-approved acceptance window
   source ~/lab.env
   if kubectl get namespace "$UERANSIM_NS" >/dev/null 2>&1; then
     printf '%s\n' 'STOP: acceptance namespace already exists'
     false
   else
     kubectl get namespaces >/dev/null &&
       printf '%s\n' 'PASS: API reachable; proposed namespace absent'
   fi
   ```

   You should see:

   ```text
   PASS: API reachable; proposed namespace absent
   ```

   If the API is unreachable, absence has not been established. Continue only after the actual PASS. Then run the insert/check scripts through standard input; keys stay out of command arguments:

   ```bash
   # on the core server; insert the one new public test subscriber
   kubectl -n open5gs exec -i deploy/open5gs-mongodb -c mongodb --      mongosh --quiet open5gs < "$HOME/ch03-ueransim/subscriber-add.js" &&
   kubectl -n open5gs exec -i deploy/open5gs-mongodb -c mongodb --      mongosh --quiet open5gs < "$HOME/ch03-ueransim/subscriber-check.js" &&
   kubectl create namespace "$UERANSIM_NS"
   ```

   You should see these helper-generated fragments, followed by Kubernetes' namespace-created line:

   ```text
   PASS: one owned acceptance subscriber inserted
   PASS: one owned acceptance subscriber present
   ```

   If insertion succeeds but a later operation fails, retain the prepared directory and use section 3.7.5's owned cleanup. Do not rerun the insert as an update.

2. Render privately before installation. The post-renderer is executable in the kit. It emits YAML only on standard output; failures go to standard error and return non-zero.

   ```bash
   # on the core server
   umask 077
   set -o pipefail
   set -o noclobber
   helm template "$UERANSIM_RELEASE" "$KIT/cloud/ueransim/chart"      --namespace "$UERANSIM_NS" --values "$HOME/ch03-ueransim/values.yaml"      --post-renderer "$KIT/book/tools/ch03-ueransim-post-render.py"      > "$HOME/ch03-ueransim/manifest.yaml" &&
   kubectl apply --dry-run=server -f "$HOME/ch03-ueransim/manifest.yaml"      > "$HOME/ch03-ueransim/server-validation.txt" &&
   printf '%s\n' 'PASS: chart rendered and API accepted a dry run'
   ```

   You should see:

   ```text
   PASS: chart rendered and API accepted a dry run
   ```

   Read the manifest privately to verify the four changes described above: assigned identity, `GNB_IP`, one UE process and UE replicas zero. A **dry run** asks the API to validate without storing resources. It does not start a container or check an image's executable contents.

3. Install the same inputs. Do not add `--debug`, which could print credentials. `--wait` here waits for the gNB; the UE deliberately has zero replicas.

   ```bash
   # on the core server
   helm install "$UERANSIM_RELEASE" "$KIT/cloud/ueransim/chart"      --namespace "$UERANSIM_NS" --values "$HOME/ch03-ueransim/values.yaml"      --post-renderer "$KIT/book/tools/ch03-ueransim-post-render.py"      --wait --timeout 180s &&
   kubectl -n "$UERANSIM_NS" rollout status "deploy/$UERANSIM_RELEASE" --timeout=180s
   kubectl -n "$UERANSIM_NS" logs "deploy/$UERANSIM_RELEASE"      > "$HOME/ch03-ueransim/gnb.log"
   rg -o 'SCTP connection established|NG Setup procedure is successful'      "$HOME/ch03-ueransim/gnb.log"
   ```

   You should see the historical success fragments:

   ```text
   SCTP connection established
   NG Setup procedure is successful
   ```

   Require both and successful rollout. The Part 3 report records both messages. The gNB process being Running alone is insufficient. The UE cannot register yet because its replica count is zero.

4. Start the one UE and observe its progress:

   ```bash
   # on the core server
   kubectl -n "$UERANSIM_NS" scale "deploy/$UERANSIM_RELEASE-ues" --replicas=1 &&
   kubectl -n "$UERANSIM_NS" rollout status "deploy/$UERANSIM_RELEASE-ues" --timeout=180s
   kubectl -n "$UERANSIM_NS" logs "deploy/$UERANSIM_RELEASE-ues"      > "$HOME/ch03-ueransim/ue.log"
   rg -o 'Initial Registration is successful|MM-REGISTERED/NORMAL-SERVICE'      "$HOME/ch03-ueransim/ue.log"
   kubectl -n "$UERANSIM_NS" exec "deploy/$UERANSIM_RELEASE-ues" --      ip -4 -o address show dev uesimtun0
   ```

   You should see `Initial Registration is successful` and/or the recorded state `MM-REGISTERED/NORMAL-SERVICE`, then an IPv4 address on `uesimtun0` belonging to `$INTERNET_POOL`. These are historical state fragments, not a fabricated assigned IP. Allow startup to complete and take a new, separately named log copy if the first one is premature; do not overwrite the earlier copy with noclobber disabled. Registration and a tunnel address are different gates. The next section checks the address and actual packets.

5. **Cabled / conducted:** stop and remove this simulated acceptance first, then repeat the same core-state observations while Chapter 7's protected OAI UE registers; use `oaitun_ue1` and the normal SIM3 record. **Over the air:** repeat with the authorised physical OAI UE or Chapter 8's phone after the same cleanup. No UERANSIM flag changes it into a real radio. For FDD n1 retain the separate UL frequency; for TDD n78 use the validated complete pattern and matching UE settings. The core's registration/session meanings stay the same in all three modes.

**Check.** Require successful gNB NG Setup, successful UE registration, one tunnel address in the internet pool, no core restart caused by the test, and exactly one running test UE process. Use `kubectl -n "$UERANSIM_NS" exec "deploy/$UERANSIM_RELEASE-ues" -- ps -ef` privately to check the one `nr-ue` process and its `-n 1` argument. Process columns and wrappers vary; count the actual UE executable, not every matching shell command. Pod readiness alone is not this gate.

**If it goes wrong.** `Field 'address' is missing`: U1, inspect the non-secret AMF address and image entrypoint substitution. `Cell selection failure, no suitable or acceptable cell found`: U2, confirm `GNB_IP` reaches the gNB Service; do not edit the mounted read-only ConfigMap in the running container. `DNN_NOT_SUPPORTED_OR_NOT_SUBSCRIBED`: U3, compare both top-level and session `$SST/$SD`, DNN and subscriber. `Field 'type' is missing`: U4, the entire `ues.apnList` entry was not reproduced. `Bad constructed NAS message` with multiple UEs: U5, return to one UE per process. Session timeout with PFCP flapping: re-open section 3.5's forwarding-control gate; do not restart the live core without a new maintenance decision. If AMF was restarted, UERANSIM may need its own gNB restarted in this window to recreate N2; retain that failure and cause in evidence.

> **With an AI agent.** Give it sanitised gNB/UE state fragments and the chart/post-renderer sources. Read-only cluster observation is sufficient after the human authorises that scope.
>
> ```text
> Find the first failing UERANSIM gate: chart validation, NG Setup,
> registration or PDU/tunnel creation. Match U1–U5 against the exact local
> templates and supplied logs. Do not read subscriber secrets, overwrite
> records, scale workloads, restart core functions or deploy another gNB.
> Show actual gate output and the smallest proposed correction for review.
> ```
>
> The human starts or stops the test and checks current service impact. A sandboxed agent reports NOT RUN if it cannot reach the cluster.

### 3.7.5 Send packets through the UPF, measure and remove the test

**What we are doing.** We are proving that application packets traverse the subscriber tunnel and the real UPF, then removing the temporary workload and only its owned subscriber. A **TUN interface** carries IP packets between Linux and a user-space program. `uesimtun0` is the interface UERANSIM creates for the first UE. Binding a tool to this path prevents ordinary pod connectivity from being mistaken for mobile service.

**Why.** A pod can reach the core server by its normal `eth0` route even when the subscriber user plane is broken. An interface-bound ping and a source-bound throughput test ask a different question. **RTT (round-trip time)** measures a request and response; **ICMP (Internet Control Message Protocol)** echo is what `ping` sends. **TCP (Transmission Control Protocol)** carries iperf3's default reliable data stream; its performance depends on host scheduling, buffers, path and load. Record the endpoints with every result. Our earlier 18.1 ms was an Internet RTT, not the internal gateway's latency, and our 562 Mbit/s was in-cluster throughput, not a TDD or FDD cell capacity.

**Before you start.** Section 3.7.4 passes and the test window remains active. Keep the private prepared directory, including its owned-delete script, until cleanup succeeds. Use one UE only. Confirm the cached image contains `iperf3` before starting the traffic pod; a missing executable blocks this measurement, not the earlier ping gate.

**Steps.**

1. **Simulated:** discover and validate the assigned UE address rather than copying the historical result:

   ```bash
   # on the core server
   export UERANSIM_UE_IP=$(kubectl -n "$UERANSIM_NS" exec "deploy/$UERANSIM_RELEASE-ues" --      ip -4 -o address show dev uesimtun0 | awk '{split($4,a,"/"); print a[1]}')
   python3 - <<'PYCODE'
   import ipaddress, os
   address = ipaddress.ip_address(os.environ['UERANSIM_UE_IP'])
   if address not in ipaddress.ip_network(os.environ['INTERNET_POOL']):
       raise SystemExit('STOP: test UE is outside INTERNET_POOL')
   print('PASS: simulated UE address is in INTERNET_POOL')
   PYCODE
   kubectl -n "$UERANSIM_NS" exec "deploy/$UERANSIM_RELEASE-ues" --      ping -n -c 5 -W 2 -I uesimtun0 "$INTERNET_GW"
   kubectl -n "$UERANSIM_NS" exec "deploy/$UERANSIM_RELEASE-ues" --      ping -n -c 5 -W 2 -I uesimtun0 "$CORE_NODE_IP"
   ```

   You should see:

   ```text
   PASS: simulated UE address is in INTERNET_POOL
   ```

   Both pings must then report five replies and `0% packet loss`, with successful exit status. Ping implementations differ between `received` and `packets received`; accept the actual five-of-five summary, not a copied timestamp. The first target is the subscriber gateway; the second exercises onward forwarding/N6 to the core node. Do not use a ping to `$AMF_N2_IP` as a mobile-data gate: that is a signalling Service, not the subscriber gateway.

2. Check the traffic generator and start a server in the same dedicated namespace. It runs in a separate pod, outside the UE's network namespace, so a source-bound client must traverse the user-plane path to reach it.

   ```bash
   # on the core server
   kubectl -n "$UERANSIM_NS" exec "deploy/$UERANSIM_RELEASE-ues" --      sh -c 'command -v iperf3' &&
   kubectl apply -f "$HOME/ch03-ueransim/iperf.yaml" &&
   kubectl -n "$UERANSIM_NS" wait --for=condition=Ready "pod/$UERANSIM_RELEASE-iperf" --timeout=120s
   export UERANSIM_IPERF_IP=$(kubectl -n "$UERANSIM_NS" get "pod/$UERANSIM_RELEASE-iperf"      -o jsonpath='{.status.podIP}')
   test -n "$UERANSIM_IPERF_IP" &&
     printf '%s\n' 'PASS: separate in-cluster iperf target has an address'
   ```

   You should see an executable path for iperf3, Kubernetes' successful pod wait, and:

   ```text
   PASS: separate in-cluster iperf target has an address
   ```

   The generated `iperf.yaml` uses the chart's image with `command: [iperf3]` and `args: [-s, -p, '5201']`. It adds no image source. **Port 5201** is the chosen iperf control/data endpoint. The pod's name is derived from `$UERANSIM_RELEASE`; it is removed with the dedicated namespace later. If `command -v` fails, stop before creating this server and obtain an approved offline image with iperf3 through the artefact process. Do not install tools inside a running UE and call that a reproducible image.

3. Measure 30 seconds in each direction, sequentially, with the UE source address bound explicitly:

   ```bash
   # on the core server
   set -o noclobber
   kubectl -n "$UERANSIM_NS" exec "deploy/$UERANSIM_RELEASE-ues" --      iperf3 -B "$UERANSIM_UE_IP" -c "$UERANSIM_IPERF_IP" -p 5201 -t 30 -J      > "$HOME/ch03-ueransim/iperf-ul.json" &&
   kubectl -n "$UERANSIM_NS" exec "deploy/$UERANSIM_RELEASE-ues" --      iperf3 -B "$UERANSIM_UE_IP" -c "$UERANSIM_IPERF_IP" -p 5201 -t 30 -R -J      > "$HOME/ch03-ueransim/iperf-dl.json"
   python3 - <<'PYCODE'
   import json, os, pathlib
   root = pathlib.Path.home() / 'ch03-ueransim'
   for direction in ('ul', 'dl'):
       result = json.loads((root / ('iperf-' + direction + '.json')).read_text())
       if result.get('error'):
           raise SystemExit('STOP: iperf reported an error')
       if any(x['local_host'] != os.environ['UERANSIM_UE_IP'] for x in result['start']['connected']):
           raise SystemExit('STOP: iperf used a non-UE source')
       if not result['start']['connected'] or result['end']['sum_received']['bytes'] <= 0:
           raise SystemExit('STOP: no subscriber traffic received')
   print('PASS: both iperf directions used the UE source and received bytes')
   PYCODE
   ```

   You should see:

   ```text
   PASS: both iperf directions used the UE source and received bytes
   ```

   `-B` binds the source; `-c` selects the server; `-t` selects duration; `-R` reverses data direction while the UE still creates the connection; `-J` writes machine-readable **JSON (JavaScript Object Notation)**. Inspect sender/receiver rates and retransmissions in the retained JSON, not a target number in the book. There is no requirement to reach our historical 562 Mbit/s. A timeout, zero received bytes or the pod's ordinary address as local source fails the user-plane gate. Retain failed files too; reruns get new names.

4. **Cabled / conducted:** after retiring this release, repeat the same bound-packet and source-bound iperf method with the Chapter 7 OAI UE address on `oaitun_ue1`, using the measured protected path. **Over the air:** repeat through the authorised cell, retaining the same endpoints for a useful comparison. Physical n1 FDD can stream concurrently; physical n78 TDD restricts each direction to its configured slots. Record that pattern and the test direction beside throughput and RTT. Do not compare a `-R` result with a forward result as though only attenuation changed. Phones require a demonstrably equivalent subscriber-bound application test in Chapter 8; a workstation's normal ping is not phone traffic.

5. Stop the UE first, then remove the release and its namespace. Capture any additional logs under new private names before teardown. These commands affect only the prepared test names; confirm them against `run.json` before execution:

   ```bash
   # on the core server; end of the agreed acceptance window
   kubectl -n "$UERANSIM_NS" scale "deploy/$UERANSIM_RELEASE-ues" --replicas=0 &&
   kubectl -n "$UERANSIM_NS" rollout status "deploy/$UERANSIM_RELEASE-ues" --timeout=120s &&
   helm uninstall "$UERANSIM_RELEASE" --namespace "$UERANSIM_NS" --wait --timeout 180s &&
   kubectl delete namespace "$UERANSIM_NS" --wait=true --timeout=180s
   kubectl -n open5gs exec -i deploy/open5gs-mongodb -c mongodb --      mongosh --quiet open5gs < "$HOME/ch03-ueransim/subscriber-remove.js" &&
   kubectl -n open5gs exec -i deploy/open5gs-mongodb -c mongodb --      mongosh --quiet open5gs < "$HOME/ch03-ueransim/subscriber-absent.js"
   ```

   You should see the release-uninstalled/namespace-deleted responses for your names and:

   ```text
   PASS: one owned acceptance subscriber removed
   PASS: owned acceptance subscriber absent
   ```

   Stop if a cleanup command fails. Do not delete the prepared directory or broaden the MongoDB selector to compensate. After a partial install without a Helm release, inspect `helm list --namespace "$UERANSIM_NS"` and `kubectl -n "$UERANSIM_NS" get all`; the human can remove only this dedicated namespace after confirming its ownership. Run the owned-delete script only after its UE is gone. A completed owned deletion is not meant to be rerun; its check script is the safe repeatable absence test.

6. Verify removal and seal the evidence:

   ```bash
   # on the core server
   if kubectl get namespace "$UERANSIM_NS" >/dev/null 2>&1; then
     printf '%s\n' 'STOP: acceptance namespace remains'
     false
   else
     kubectl get namespaces >/dev/null &&
       printf '%s\n' 'PASS: API reachable; acceptance namespace absent'
   fi
   kubectl -n open5gs logs deploy/open5gs-amf --since=3m      > "$HOME/ch03-ueransim/amf-after.log"
   kubectl -n open5gs logs deploy/open5gs-smf --since=3m      > "$HOME/ch03-ueransim/smf-after.log"
   ( cd "$HOME/ch03-ueransim" && sha256sum gnb.log ue.log iperf-ul.json iperf-dl.json        amf-after.log smf-after.log > SHA256SUMS )
   ```

   You should see `PASS: API reachable; acceptance namespace absent`. Review the private core logs and current operator view for released test contexts, stable PFCP and unaffected existing users. Force-removing a pod is not proof that AMF already discarded its context; allow normal peer/context cleanup and inspect rather than restarting the live AMF to clear a counter. The checksum command prints nothing on success and creates a fresh manifest. If measurements failed, hash the actual retained files with the Chapter 0 evidence method; do not create fake successful JSON to satisfy this list. Private configuration and core logs may contain subscriber data; keep them private and publish a separately sanitised evidence copy.

**Check.** Acceptance has separate marks for registration, one pool address, gateway ping, onward ping, UL iperf, DL iperf and cleanup. Require successful commands, bound source verification, non-zero received bytes, no remaining namespace/release, absence of the owned subscriber and a stable core after the window. Report actual rates and RTT with endpoints, duration, direction and mode. Compare with the historical 562 Mbit/s/18.1 ms only as context. No cabled or OTA success is claimed by this simulated check.

> **Not verified in our lab:** On your Chapter 3 core, confirm that the cached image provides iperf3 and that one UE registers on the secondary PLMN without repeated re-registration. Run both traffic directions and verify cleanup.

**If it goes wrong.** Ping works without `-I` but fails with it: you tested the pod path before; inspect session/N3/N4 instead of claiming success. Gateway replies but onward target fails: inspect UPF forwarding/NAT and routing, without changing UE keys. Iperf fails while pings work: check executable, TCP 5201 reachability, server readiness, MTU and source binding. `ImagePullBackOff`: the approved offline image is absent or does not match the reference; fix the artefact supply, not the core. Cleanup token mismatch: preserve the record and investigate ownership; never delete all tutorial subscribers. A new core fault during teardown is an incident to inspect, not a reason to erase the failure evidence.

> **With an AI agent.** Provide sanitised JSON, bound-ping summaries and teardown output. Permit read-only analysis; keep raw key-bearing files and private core logs out of the prompt.
>
> ```text
> Assess our UERANSIM acceptance evidence. Check source binding, endpoints,
> direction, duration, non-zero received bytes and owned cleanup. Treat
> 562 Mbit/s and 18.1 ms as historical results, not gates. Do not run traffic,
> deploy, restart the core, edit sealed evidence or broaden delete selectors.
> Return the actual passed/failed gates and any remaining test contexts.
> ```
>
> The human verifies the physical/live-network state, completes cleanup and accepts the exact Check output.

## 3.8 Change names and recover peers in the right order

**What we are doing.** We are establishing the maintenance rule for configuration and endpoint changes. A **restart** replaces a running process/pod, potentially invalidating its peers' stored state. A **maintenance window** is an agreed period for service interruption. **Configuration drift** means reviewed files and running settings no longer describe the same intended state.

**Why.** The SMF resolves configured headless UPF names at startup. Updating DNS after a UPF replacement does not update its already resolved peer. Open5GS 2.7.5's AMF can also retain session contexts bound to a dead SMF pod. Fault O12 was dead data with a Service Request about every ten seconds and `reactivation failed`; a flight-mode toggle could recover the phone, but the core repair was AMF restart after SMF, followed by gNB reconnection. Do not wait for every handset owner to discover that workaround.

**Before you start.** On a live core, inspect current AMF/SMF activity with the operator and ask the human before any restart or test gNB connection. Do not treat subscription count as attached-UE count. Use Chapter 12's monitoring once installed, and current logs/active-test inventory beforehand. A denied maintenance window is not permission to try the restart through another host or agent.

**Steps.**

1. Keep names in the reviewed values. Section 3.3 already sets the full name from `$NETWORK_NAME`. `cloud/open5gs/set-network-name.sh` is the short operational repair for an installed AMF. Run it on the core where `kubectl` works, explicitly passing the book name to both of the script's internal parameters. `FULL` and `SHORT` are that script's existing input names, not extra reader configuration; both derive only from `$NETWORK_NAME`:

```bash
# on the core server; read-only server validation first
FULL="$NETWORK_NAME" SHORT="$NETWORK_NAME" \
  "$KIT/cloud/open5gs/set-network-name.sh" --dry-run
```

You should see a diff followed by:

```text
[network-name] patch validated by the API server (dry run): nothing changed
```

If both names already agree, the script instead reports `already set to` followed by those names and exits without a diff. A **dry run** validates a proposed operation without applying it; this script uses the API server for that validation. A server error is a failed check, not an invitation to omit validation.

The script fetches ConfigMap `open5gs-amf`, reads its `amf.yaml`, finds `network_name` with a regular expression or inserts it immediately under `amf:`, and uses JSON quoting to produce safe YAML strings. It shows a diff, then either server-validates or backs up the current ConfigMap under `~/backups/network-name-.../` and merge-patches its data. Labels and ownership metadata remain intact, avoiding O6's lost Helm ownership. `--restart` additionally restarts AMF, waits up to 180 seconds and tells you to restart gNBs. Without it, the new data waits for AMF's next restart.

These are the script's key source lines, shown for reading. The first is inside its Python transformation; the second is the Bash patch operation after the backup:

```python
block = "  network_name:\n    full: %s\n    short: %s\n" % (q(os.environ["FULL"]), q(os.environ["SHORT"]))
```

```bash
k -n open5gs patch cm open5gs-amf --type merge --patch-file=/dev/stdin <<<"$new" >/dev/null && say "patched (backup ~/backups/network-name-$TS/)"
```

`q()` is defined as `json.dumps`, so names containing punctuation become quoted YAML strings. `block` places full and short names two indentation levels under `amf`. The patch reads its JSON from standard input rather than reconstructing it through remote-shell word splitting. Only the ConfigMap's supplied data key changes. The timestamped backup and displayed diff let the operator compare and recover the previous configuration; neither restarts the process by itself.

Do not invoke the write simply to complete an example when the name already agrees. If a short-name change is required, review its diff and obtain maintenance permission, then run:

```bash
# on the core server, during the agreed maintenance window
FULL="$NETWORK_NAME" SHORT="$NETWORK_NAME" \
  "$KIT/cloud/open5gs/set-network-name.sh" --restart
```

You should see these completion criteria:

```text
The script identifies its backup and reports the ConfigMap patch.
The AMF Deployment finishes its rollout successfully.
The script instructs you to restart every gNB after the AMF restart.
```

If the names were already set, the script exits before requesting a restart; do not invent an extra restart to obtain the listed messages. Before any future chart apply, preserve the full name in `amf.config.networkName`. If you also need the short field to survive chart rendering, add it to a reviewed custom AMF configuration or extend the chart template with review; this chart's normal template exposes only the full-name leaf. A phone may still display its SIM service-provider name instead of the network-supplied name, so screen text is not a PLMN or authentication gate.

2. Understand the metrics repair helper without unnecessarily restarting a correctly prepared core:

```bash
# on the core server; inspection/validation only
"$KIT/cloud/monitoring/open5gs-metrics/enable-metrics.sh" --dry-run
kubectl -n open5gs get svc open5gs-amf-metrics open5gs-smf-metrics \
  open5gs-upf-metrics open5gs-pcf-metrics
```

You should see these message fragments for all four NFs after our overlay:

```text
metrics already configured
(dry run, valid)
dry run only: nothing changed
```

The first describes each ConfigMap; the second describes its corresponding Service validation; the last completes the run. A missing listener produces a proposed diff instead and needs reconciliation with the reviewed values. The Services expose TCP 9090 internally. The script's `patch_cm()` function locates each NF section in its ConfigMap and inserts a `metrics.server` listener only when absent. Its `svc()` function creates the corresponding Service with Helm-adoptable labels/annotations and a `/metrics` path annotation. Normal prepare mode backs up ConfigMaps under `~/backups/metrics-.../`, patches them and creates Services without restarting.

The source loop is short enough to show completely:

```bash
for nf in amf smf upf pcf; do
  patch_cm open5gs "open5gs-$nf" "$nf.yaml" "$nf"
  svc open5gs "open5gs-$nf-metrics" "{\"app.kubernetes.io/instance\":\"open5gs\",\"app.kubernetes.io/name\":\"$nf\"}"
done
```

Each iteration supplies the namespace, ConfigMap, configuration-file key and root NF section to `patch_cm()`. It then creates a Service selecting that release's particular NF labels. The script does not expose every NF's port 9090 through one shared selector. In the Python transformation inside `patch_cm()`, the inserted text is exactly `  metrics:` followed by `    server:`, `    - dev: eth0` and `      port: 9090`, each on its own line. Existing metrics sections are left alone; the helper does not prove that an already present section has the correct interface or port. Our rendered-value review remains necessary.

`--restart` changes that into disruptive work: it restarts UPF → SMF → PCF → AMF, waiting for each. `--with-ims-upf` also patches the IMS UPF and can restart the combined `ims-core` pod, dropping IMS registrations. Those are later maintenance operations, not required commands here. Keep the values overlay authoritative; a one-off live ConfigMap patch otherwise disappears at the next render/apply. A port-9090 Service without a listener is not working metrics, and working metrics without a collector do not create a dashboard.

3. For a reviewed values change on an existing core, re-render the profile, reapply the chapter helper with the correct stage, inspect the complete manifest and use the kit's apply path during maintenance. Do not copy these mutation commands into a read-only diagnosis:

```bash
# on the core server, only after review and maintenance approval
"$KIT/cloud/open5gs/deploy.sh" "$KIT/rendered/$SITE" --apply
```

You should see apply results followed by this literal script message:

```text
applied; restart only the NFs whose ConfigMaps changed (SMF => then AMF => then gNB)
```

The source explicitly avoids a real `helm upgrade` because it can recreate tuned Services and restart NRF/UPF through config hashes. Applying rendered Deployments can also change hashes and trigger rollouts, so inspect the desired/current pod templates before executing it. The message is guidance, not a guarantee of zero disruption or a transaction across the functions. Helm's stored release revision is not updated by plain `kubectl apply`.

4. After a UPF has actually been recreated, wait for its new endpoint, then restart SMF → AMF → gNB in that order. If the UPF configuration itself changed, restart/wait for UPF first. These are the core-side manual commands for the approved recovery:

```bash
# on the core server, during the agreed maintenance window
kubectl -n open5gs rollout status deploy/open5gs-upf --timeout=180s || exit 1
kubectl -n open5gs get endpoints open5gs-upf-pfcp
```

You should see a successful UPF rollout and its current pod endpoint on UDP 8805. Compare that endpoint with the current UPF pod address as in section 3.4. Stop if it is missing or disagrees. For an IMS UPF change in Chapter 9, wait for `ims-core` and its headless endpoint too before SMF starts. A headless name with no endpoint can abort SMF startup. Only after that endpoint gate passes, run:

```bash
# on the core server, in the same agreed maintenance window
kubectl -n open5gs rollout restart deploy/open5gs-smf || exit 1
kubectl -n open5gs rollout status deploy/open5gs-smf --timeout=180s || exit 1
kubectl -n open5gs rollout restart deploy/open5gs-amf || exit 1
kubectl -n open5gs rollout status deploy/open5gs-amf --timeout=180s || exit 1
```

You should see these results in order:

```text
SMF restart accepted; SMF rollout completes successfully.
AMF restart accepted; AMF rollout completes successfully.
```

These are status criteria rather than a fabricated rollout transcript. Each `|| exit 1` stops this command sequence if the preceding operation fails, so a failed SMF wait cannot fall through into an AMF restart.

The human on the RAN host then uses the agreed `5g-down` / `5g-up` launcher procedure from Chapters 4 and 6, with the current radio safety and service-impact gates. A newer kit gNB can re-establish NG after AMF returns; inspect reconnection before forcing another restart. The conservative recovery dependency remains SMF first, AMF second, gNB reconnected last. Verify the outcome, rather than repeatedly bouncing a phone that may enter scanning backoff.

### 3.8.1 Carrying the deferred IMS peer into Chapter 9

After Chapter 9 installs IMS and `ims-upf-pfcp.ims.svc.cluster.local` has its endpoint, regenerate the chapter overlay with `ch03-prepare-values.py --with-ims`. The flag restores precisely the second PFCP client entry removed in section 3.3. Render/review/apply it using the maintenance procedure, then restart SMF → AMF and confirm gNB reconnection. Expect two stable PFCP associations, one to the internet UPF pod and one to the IMS-core pod. Merely deploying IMS does not restore the client entry in our staged values.

The existing `cloud/ims-deploy.sh` waits for IMS readiness and restarts SMF then AMF, but does not itself rewrite the Open5GS values. Chapter 9 must coordinate that wrapper with restoration/application of this peer. It must also populate PyHSS from the existing private input without casually replacing active Open5GS subscriptions. These are explicit hand-off requirements, not reasons to deploy IMS out of order now.

### 3.8.2 The core-rebinder idea

The later **core-rebinder** controller watches the internet and IMS headless endpoint sets. In `cloud/monitoring/distributed/rebinder.py`, `fingerprint()` requires exactly one address for each UPF, then hashes the pair. The main loop requires two successive equal observations, five seconds apart. `reconcile()` annotates the SMF pod template with that signature first, waits for the Deployment's observed generation, updated replica and available replica, and only then annotates AMF. These are real source decisions, not a generic “restart everything” loop.

An empty or ambiguous endpoint set produces no signature, preventing a restart against a missing peer. The deterministic annotation means a controller restart does not automatically repeat a completed rollout. It does not restart gNBs directly, and it does not constitute proof of uninterrupted sessions. Chapter 11 covers deployment, permissions and failure testing. Do not install it here: its two-peer requirement is intentionally unmet before IMS exists.

**Check.** After any actual maintenance, repeat section 3.4's Service checks and section 3.5's three-minute PFCP/AMF/SCTP gates. Once IMS is installed, use Chapter 9's expanded two-peer association check in place of the first-core-only association check. If radios are already in service, require current gNB/UE recovery under the later chapters too. Check the name from the running ConfigMap and the retained values, not only a phone label. For metrics, require both the config listener and Service; Chapter 12 will add collector/target checks.

**If it goes wrong.** O6: restore ownership metadata through reviewed patches and values, not replacement of the whole ConfigMap from an unlabelled file. O12: stale AMF session context needs the ordered recovery. O5: the fault register records stale PFCP association state lasting about four minutes after a restart; inspect association recovery rather than adding more restarts inside that wait. O13: the register records an AMF assertion in `nsmf-handler.c:628` around an SM-context update race. Preserve previous logs and restart evidence; this chapter does not claim an OAI patch fixes that Open5GS defect or promise an unverified version upgrade as the immediate remedy.

> **With an AI agent.** The core agent may prepare a bounded change in its own worktree; the human reviews the diff before build or deployment. Do not give a RAN agent independent permission to repair a core refusal.
>
> ```text
> Prepare a maintenance proposal for this observed endpoint/config change. Show current attached-UE evidence, the exact values/ConfigMap diff, any automatic pod-template rollout, the UPF readiness dependency, SMF then AMF ordering and gNB reconnection check. Do not execute writes or restarts until the human agrees. Never edit sealed results; record a new run with actual gate output and failures.
> ```
>
> If an agent is sandboxed without network access, it drafts and reviews only. You run the authorised host operations and supply sanitised evidence. Before another site uses commands depending on a kit change, an authorised maintainer must review and distribute a committed revision.

## 3.9 Chapter gates, terms and hand-off

Tick only what you observed. The chapter prepares a core and subscriptions; Chapter 4 supplies the first UE session proof.

- The site profile and rendered values match `lab.env`; cell PLMN is first in GUAMI, with TAC 1 and SST 1 / SD 000001 for the defaults.
- The reviewed first-core overlay defers only the absent IMS PFCP peer and retains the two session pools, P-CSCF, DNS, MTU and future IMS policy.
- Helm rendered the vendored chart successfully; image availability and explicit resource budgets were reviewed before installation.
- All expected core workloads are Running and ready, MongoDB storage is Bound, and AMF logs show successful NRF registration/discovery.
- Internet PFCP is headless with startup address publication; its current pod endpoint matches the SMF association and remains quiet for three minutes without restarts.
- N2/N3 have the planned MetalLB addresses and Cluster traffic policy; UPF advertises the reachable N3 address.
- The RAN host connects over SCTP to `$AMF_N2_IP:38412`, without claiming NG Setup or UE registration.
- The workstation reaches WebUI by loopback forwarding, the administrator password was changed and the old default is rejected.
- The private subscriber input is mode 600, ignored by Git and provisioned deliberately; all three detailed MongoDB subscription gates pass.
- Every subscription has internet and ims, correct default QoS/ARP and the two empty-flow media PCC templates. Actual SIM key equality and IMS registration remain later gates.
- Maintenance ownership and SMF → AMF → gNB reconnection dependencies are understood.

- [ ] The core-only UERANSIM acceptance was either completed with separate registration/traffic/teardown evidence, or explicitly marked NOT RUN.
- [ ] Its dedicated namespace/release and owned subscriber were removed; the live core was left stable.
- [ ] Simulation results were not reported as cabled, OTA, FDD/TDD PHY or handset performance.

### 3.9.1 Terms introduced in this chapter

- 5G; 5GC; SA — fifth-generation mobile networking; its core; Standalone access using a 5G core without a 4G anchor.
- Host; workstation; LAN — a computer; the administration computer; the local lab network.
- RAN; gNB; UE — Radio Access Network; 5G base station; subscriber device or software equivalent.
- Open5GS; OAI; UERANSIM — this core implementation; OpenAirInterface radio software; software gNB/UE simulator retained in the historical kit configuration.
- NF; control plane; user plane — logical network service; state/signalling functions; application-packet path.
- AMF; AUSF; UDM; UDR — access/mobility manager; authentication server; subscriber-management logic; subscriber-data repository service.
- SMF; UPF — session manager; packet-forwarding function controlled by it.
- NRF; SCP — NF profile registry/discovery function; service-communication proxy.
- PCF; BSF; NSSF; SEPP — policy function; policy-binding support; slice selection; inter-network signalling protection.
- HSS; MME; PCRF; SGW-C/SGW-U — older subscriber server; LTE mobility manager; older policy function; serving-gateway control/user functions disabled here.
- IMS; IMS VoPS; P-CSCF; AF; PyHSS — multimedia subsystem; its packet-switched voice-support indication; phone-facing call proxy; application policy requester; later IMS subscriber/authentication server.
- N1; NAS — logical UE–AMF relationship; its Non-Access Stratum signalling.
- N2; NGAP — gNB–AMF control interface; Next Generation Application Protocol carried on it.
- N3; N4; N5; N6 — gNB–UPF packets; SMF–UPF control; AF–PCF policy; UPF–data-network connectivity.
- SCTP; association — reliable message transport; its endpoint relationship.
- UDP; TCP; port — datagram transport; reliable stream transport; numbered transport endpoint.
- PFCP; heartbeat — forwarding-control protocol on N4; peer-liveness exchange.
- GTP-U; GTP-C; GPRS — user-packet tunnel protocol; its control-plane relative; historical General Packet Radio Service name.
- SBI; API; HTTP/2 — service-based core interface style; programmatic service contract; HTTP protocol version used for its exchanges.
- IP; IPv4v6; CIDR; encapsulation — packet-addressing protocol; subscription permitting versions 4 and 6; address-range notation; wrapping an inner packet in outer headers.
- DNS; FQDN; URI — name-information system; complete domain name; endpoint/resource identifier.
- Kubernetes; node; namespace — container-workload manager; member machine; administrative naming scope.
- Container; container image; pod — isolated process environment; its packaged filesystem/metadata; shared-network container group.
- Deployment; StatefulSet; rollout; restart; UID; generation — replaceable-pod controller; controller for stable pod identities/storage; replacement sequence; process/pod replacement; unique object identifier; desired-state revision counter.
- Service; ClusterIP; headless Service — stable pod-access abstraction; virtual internal Service address; discovery returning endpoint addresses without that virtual IP.
- LoadBalancer; MetalLB; Ingress — external-address Service type; its LAN implementation; HTTP-routing resource.
- kube-proxy; conntrack — Service-forwarding component; kernel flow-state tracking.
- NAT; masquerade; TUN — address translation; outgoing-interface source translation; virtual IP-packet tunnel interface.
- PVC; StorageClass; local-path — persistent storage request; provisioning policy; node-local volume provisioner.
- Helm; chart; release; vendor — resource-package manager; templates/package; named installation; retain reviewed dependency source in the kit.
- Tag; digest — image version label; content identity.
- YAML; JSON; template; rendering — indentation-based configuration; structured object notation; parameterised input; generation of concrete output.
- Values; overlay; manifest; ConfigMap — chart inputs; explicit input modification; Kubernetes declaration; non-secret configuration object.
- Source; export; standard input — execute text in the current shell; pass assignments to child processes; program input stream.
- Context; kubectl; KUBECONFIG; exec; mongosh — cluster/account selection; Kubernetes client; its client-configuration file selector; command in a container; MongoDB shell.
- MongoDB; document; collection; upsert — document database; record; record grouping; insert-or-replace when matching a selector.
- WebUI; GUI; loopback; port forwarding; SSH — browser administration app; graphical interface; host-local networking; local-to-service mapping; authenticated encrypted remote access.
- Subscriber; registration; authentication — authorised identity; UE access relationship; proof of credential possession.
- SIM; USIM; IMSI; MSISDN — subscriber module; its modern application type; permanent subscriber identity; dialling identity.
- 4G; LTE; NIC — fourth-generation mobile networking; its Long Term Evolution radio technology; network interface controller/adapter.
- K/Ki; OP; OPc; authentication AMF; SQN — long-term key; operator algorithm input; derived operator value; two-byte authentication field; freshness sequence counter.
- PLMN; MCC; MNC; hexadecimal — mobile-network identity; its country-code part; its network-code part; base-16 notation using 0–9 and A–F.
- GUAMI; 5G-GUTI — globally unique AMF identifier; temporary UE identity containing the chosen AMF identity.
- TAI; TAC — PLMN plus tracking-area identity; its tracking-area code.
- Slice; NSSAI; S-NSSAI; SST; SD; NSI — logical service selection; selection-assistance information; one slice identifier; service type; differentiator; slice instance.
- DNN; APN; PDU session — requested data-network name; older access-point label; UE packet-service association with a data network.
- Pool; gateway; advertise; PCO — assignable address range; UPF-side network address; announce a peer endpoint/identity; protocol configuration options sent to UE.
- MTU; WireGuard — maximum packet size at the relevant layer; encrypted transport tunnel used in the alternative network path.
- QoS; 5QI; QCI; QFI; DRB — traffic treatment; 5G characteristic identifier; older class identifier; per-session flow identifier; radio bearer carrying mapped traffic.
- ARP; pre-emption capability/vulnerability — admission/retention priority; permission to displace/be displaced.
- AMBR; GBR; MBR — aggregate non-guaranteed rate ceiling; guaranteed flow rate; maximum flow rate.
- PCC; flow filter; SDP — policy/charging rule; packet-matching criteria; negotiated media description.
- CTF; Diameter; Rx — charging-trigger behaviour; mobile signalling protocol; older application-to-policy interface.
- Uplink; downlink; bps; Kbps; Mbps; Gbps; Tbps — UE-to-network direction; reverse direction; bits/s; thousand, million, billion and trillion bits/s respectively.
- Metrics; Prometheus; Grafana; ServiceMonitor — numerical observations; collector; dashboard application; collector Service-scraping declaration.
- CPU; request; limit; MiB/GiB; OOM — processor; scheduling allocation request; consumption boundary; binary memory units; out-of-memory termination.
- Git; ignore rule; file mode; umask — version control; normal-add exclusion; access permissions; default permission mask.
- Merge patch; dry run; configuration drift — partial object change; validation without application; disagreement between reviewed and running settings.
- Maintenance window; core-rebinder; AI agent — agreed interruption period; endpoint-driven ordered recovery controller; automated coding assistant under human-defined permissions.

- Gain; attenuation; backoff — signal-level control; level reduction; digital amplitude reduction.
- UERANSIM; test mode; conducted; OTA — core-test simulator without PHY; chosen UE/gNB path; contained physical RF path; radiated path.
- FDD; TDD; PHY; RF; SDR — frequency/time-separated duplex; waveform layer; radio-frequency signal; software-defined radio.
- MSIN; NCI; idLength; bit shift; bit mask — subscriber suffix; NR cell identity; gNB identity bit width; movement of bits; selection of bits.
- Post-renderer; ownership token; dry run — generated-manifest transformer; run-specific deletion guard; API validation without storing resources.
- TUN; iperf3; RTT; Mbit/s; ms; JSON — user-space packet interface; traffic measurement tool; round-trip time; million bits per second; millisecond; structured text notation.

### 3.9.2 Sources and verification limits

- Core configuration and deployment in [`5gSA-values.yaml.tmpl`](../cloud/open5gs/values/5gSA-values.yaml.tmpl), [`render.sh`](../scripts/render.sh), [`deploy.sh`](../cloud/open5gs/deploy.sh), [`deploy-common.sh`](../cloud/k8s-base/deploy-common.sh), [`cluster-guard.py`](../cloud/k8s-base/cluster-guard.py), the [vendored chart](../cloud/open5gs/chart/), its AMF/SMF/UPF/PCF configuration and Service templates, the UPF entrypoint, [PFCP manifest](../cloud/open5gs/services/upf-pfcp-headless.yaml), [exposure helper](../cloud/open5gs/services/expose-n2-n3.sh), [network-name helper](../cloud/open5gs/set-network-name.sh), [metrics helper](../cloud/monitoring/open5gs-metrics/enable-metrics.sh), [subscriber provisioner](../cloud/subscribers/provision.py), example subscriber JSON structure, [resource-budget function](../cloud/k8s-base/placement.py), [IMS deploy wrapper](../cloud/ims-deploy.sh) and [rebinder source](../cloud/monitoring/distributed/rebinder.py).


- `cloud/open5gs/tests/test_distributed.py` covers placement, PVC transformations, budgets and offline post-rendering, plus actual vendored Helm rendering when Helm is installed.

- Deployed OAI source `openair2/RRC/NR/rrc_gNB_NGAP.c`, function `nr_rrc_update_qos()`.

- Simulated core acceptance in `cloud/ueransim/chart/{Chart.yaml,values.yaml,resources/gnb.yaml,resources/ue.yaml}`, the gNB and UE Deployment and ConfigMap templates and `cloud/subscribers/provision.py`.

### 3.9.3 Where we go next

[Chapter 4 — RAN software and a first test without a radio](04-ran-software-and-rfsim.md) builds the pinned OAI software and uses RF simulation, software replacement of the physical radio link, for the first end-to-end UE session. Carry forward the AMF service address, the stable internet UPF association, the exact identity/slice/DNN plan and the separate SIM3 identity. A successful Chapter 3 supplies the prerequisites for that experiment; only the later registration and traffic gates prove the entire path.

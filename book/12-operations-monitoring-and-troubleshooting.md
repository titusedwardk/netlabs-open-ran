# Chapter 12 — Operations, monitoring and troubleshooting

At the end you will be able to tell where a subscriber's packets stopped, see a failure turn into an alert and follow that alert to the message queue, and demonstrate that a nightly backup restores into empty databases. You will also know how to stop the cell safely, preserve the evidence before a restart, and recognise the OAI fault that once filled a log while the modem process was still running.

Allow a day for the monitoring deployment, dashboard walk-through and first restore exercise. Book a separate maintenance window for core and radio recovery. Allow one night to verify scheduling and a full day of samples for the 24-hour availability panels. You need the Chapter 2 core server and workstation, a Chapter 3 **5G core** (network functions that authenticate and route subscriber traffic), and the Chapter 4 **OAI (OpenAirInterface)** software build. An isolated software drill uses no radio hardware. Chapters 5–8 supply the physical radio and subscriber procedures, Chapter 9 supplies the message service, Chapter 10 supplies radio-controller measurements, and Chapter 11 supplies multi-site backhaul and the high-availability variant. **High availability (HA)** keeps selected services working when an individual node fails. Keep offline archive media and an offline backup identity available.

```bash
# on every host, in every terminal used in this chapter
source ~/lab.env      # every terminal, every host, every chapter
```

**Test modes.** A **gNB (next-generation Node B)** is the 5G base station. A **UE (user equipment)** is the handset or software modem. The **RAN (radio access network)** joins them to the core. **NR (New Radio)** is the 5G air interface. **RF (radio frequency)** is a frequency used for the radio waveform. **SDR (software-defined radio)** is a device that converts digital samples to/from radio signals. **FDD (frequency-division duplex)** uses separate downlink and uplink frequencies. **TDD (time-division duplex)** uses scheduled downlink and uplink time on shared spectrum. **DL** goes from the gNB to UE and **UL** goes from UE to gNB. **IQ (in-phase and quadrature)** samples are the pairs of numbers that encode a waveform. **TCP (Transmission Control Protocol)** carries an ordered stream of bytes. **OTA (over the air)** means the link uses antennas. The commands below assume the Chapter 7 pair and the bladeRF case for the physical examples. A **PRB (physical resource block)** is a group of 12 adjacent subcarriers. A **subcarrier** is one tone in the waveform. The common starting point is the selected grid, the gNB's actual **SSB (synchronisation signal block)** command-line hint, and a writable UE working directory.

Table 12-1: Test modes and the command changes.
| Mode | What you need | What changes in the commands | Proves | Does not prove |
|---|---|---|---|---|
| Simulated | OAI `rfsim` transfers IQ samples over TCP 4043. Use the separate UERANSIM protocol simulator for the Chapter 3 core-only check. | gNB `nr-softmodem -O "$HOME/ch12-sim/gnb.conf" --rfsim '--rfsimulator.[0].serveraddr' server`; UE `nr-uesoftmodem -O "$HOME/ch12-sim/ue-sim3.conf" --rfsim '--rfsimulator.[0].serveraddr' 127.0.0.1` plus its actual waveform flags. The config uses test IDs and `rfsimulator = ( { ... } );`. UERANSIM uses the in-cluster chart and `$UERANSIM_*` variables. | Real OAI access, simulated signal degradation, packet sessions, core, controller and monitoring. UERANSIM independently checks the core. | Physical receive power, radio clocks, USB transfer or handset behaviour. |
| Cabled / conducted | 50-ohm coax and fixed attenuators, FDD paths in both directions, reviewed TDD switching or splitter/combiner, an RF shield box with coupling antennas for a phone. | Use the hardware configuration, omit both simulator flags, and use gNB `5g-up --serial "$SDR_SERIAL" --tx-att "$CABLED_TX_ATT" --rxgain "$CABLED_RX_GAIN" --backoff "$TX_BACKOFF_DB"`. UE adds `--usrp-args "*:serial=$UE_SDR_SERIAL" --ue-txgain "$CABLED_UE_TX_GAIN" --ue-rxgain "$CABLED_UE_RX_GAIN"` to the hardware-config and grid arguments. A phone has no modem command. | Physical signal processing, radio driver, clocks, and access with repeatable path loss. | Real antenna coverage, interference, mobility or the OTA link budget. |
| Over the air | Band-matched antennas, the Chapter 5 survey and authorisation for the site, band and transmit power. | Use the same hardware config and flags, substituting `"$TX_ATT"`, `"$RX_GAIN"`, `"$UE_TX_ATT"` and `"$UE_RX_GAIN"`. For an O-RAN 7.2x radio use section 6.16's dedicated config and `--thread-pool "$FH_THREAD_POOL" --sa`; the bladeRF selector/gain flags belong to the split-8 SDR. | The actual installation, including antennas, the site and the selected UE. | Other sites or bands, different phone variants, or 24-hour reliability from a short run. |

For any band, record both the band and the mode in the evidence. `nr_bandtable[]` in `$OAI_DIR/common/utils/nr/nr_common.c` is the installed version's band source. Chapter 5 section 5.3.5, Table 5-1, shows the complete inspection method. Select the band and its valid directions and channel raster first. A **raster** specifies the permitted tuning grid. **FR1 (Frequency Range 1)** includes paired FDD, unpaired TDD, **SDL (supplementary downlink)** and **SUL (supplementary uplink)**. The last two have only the named direction and need a supported primary carrier for a bidirectional service. Log the primary and supplement separately. Shared/unlicensed examples are n46 in the 5 GHz range, n48 in shared 3.5 GHz spectrum, and n96/n102 in 6 GHz spectrum. The in-tree n96 row reaches 7.125 GHz. Sharing rules and equipment approval still apply. **FR2 (Frequency Range 2)** covers millimetre-wave bands including n257–n262 in the chapter's planning scope. The checkout has rows for n257, n258, n260 and n261. Confirm n259/n262 in the applicable TS 38.101-2 edition and the reader's installed OAI before treating either as supported. Apply the same standard check against TS 38.101-1 for FR1.

Section 5.8.5 plans the band first and sections 5.8.6–5.8.9 work compliant n1, low-band n28, mid-band n41 and FR2 n257. The OAI `targets/PROJECTS/GENERIC-NR-5GC/CONF/` directory carries the n41 B210, n66 X300 and n77 N300 references. For **NTN (non-terrestrial network)** the table describes n254/n255/n256. The same reference directory has `gnb.sa.band254.ntn.mu1.24prb.rfsim.conf`, `gnb.sa.band255.ntn.mu0.25prb.rfsim.conf` and `gnb.sa.band256.ntn.mu0.25prb.rfsim.conf`. These references exercise configured satellite propagation without an actual satellite link. The checkout also has the n254 geostationary and low-orbit simulator examples in `ci-scripts/conf_files/`. The exact FR2 simulator reference is `ci-scripts/conf_files/gnb.sa.band257.u3.66prb.rfsim.conf`. The distinct hardware reference is `targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band257.u3.32prb.usrpx410.conf`. The FR2 worked example has 120 kHz data subcarrier spacing. The band-table companion synchronisation rows include 120 and 240 kHz SSB spacing for the supported FR2 entries. The X410 needs appropriate frequency conversion and antennas for FR2. Pair the front end with the beam procedure in OAI's `doc/analog_beamforming.md`. A **phased array** steers its combined signal through relative phase adjustments. We have loopback n257 access evidence through `RRCSetup` and no physical FR2 run. The same reference directory contains `gnb0.prs.band261.fr2.64PRB.usrpx310.conf` and `gnb1.prs.band261.fr2.64PRB.usrpx310.conf`. **PRS (positioning reference signal)** supports timing measurements for positioning. These files are positioning examples rather than evidence of a phone attachment.

> **Not verified in our lab:** Run the traffic and monitoring gates on your selected NTN reference cell before using its KPI baseline.

For receiver and transmitter reach, intersect **both** band directions with the device's full tuned ranges, analogue filtering, antenna/coupler bandwidth, sample transport, driver's duplex timing and the limits of the chosen installation. Range alone is a screening test. The first-generation bladeRF x40/x115 in the recorded lab had a nominal 300 MHz–3.8 GHz span, reaching the frequencies of the n1 pair and n78 on paper. It cannot reach n46 or the 6 GHz bands. The bladeRF 2.0 has a nominal 47 MHz–6 GHz span and the USRP B2xx 70 MHz–6 GHz, reaching low FDD and mid TDD examples, but both stop within n96 and n102 and cannot span all of those bands. The LimeSDR USB reaches nominally 3.8 GHz, including n1 and n78 on paper. The Mini reaches nominally 3.5 GHz, so it covers n1 but only the low portion of n78. Both fall short of n46 and the 6 GHz bands. The X410 reaches 7.2 GHz and covers the high FR1 frequency range; The N310 and an X310 fitted with UBX-160 reach 6 GHz according to Table 6-15, so they reach n46 and n48 but only the low part of n96 and n102. Check the actual front end on X300/N300-family systems. For an O-RU, check the exact band, channel width and supported duplex on the installed model. None of these native spans reaches FR2. A dedicated FR2 **O-RU (O-RAN Radio Unit)** or an external up/down-converter and suitable array supplies that range. A 7.2x O-RU performs the lower signal processing remotely. Its **O-DU (O-RAN Distributed Unit)** exchanges frequency-domain data with it across Ethernet **fronthaul**. A split-8 SDR exchanges time-domain samples with the host. Sections 6.15 and 6.16 distinguish radio reach, clocks, packet deadlines and OAI support. On a phone match the manufacturer's supported-band list to the precise regional model and confirm actual attachment on the selected carrier as in Chapter 8.

For a conducted run compute each direction at the receive connector. **dBm** is power relative to 1 mW and **dB** is a ratio. Use the maximum measured or specified conducted transmit output for the exact gain, frequency and waveform. As arithmetic only, +5 dBm transmit output − 35 dB fixed attenuation − 5 dB aggregate cable/connector loss = −35 dBm at the receiver; the reverse example +2 − 40 − 2 = −40 dBm. The two input powers are illustrations, with no implicit safe range. In a phone enclosure include the **coupling loss** between its antenna and the fixture antenna and allow for the phone's maximum transmit power in the reverse budget. Check attenuator power ratings, receiver damage limits, and linear working range in each direction. Begin with maximum reviewed loss, then reduce it one step at a time while watching receiver reference power and noise. Never connect TX directly to RX. FDD normally has separate directional paths; TDD needs a duplex-safe shared fixture with verified isolation in both switching states or separate suitably protected paths. A 7.2x radio changes the measurement point to the O-RU RF port and retains its own calibrated power procedure. Record actual fixture loss and only then set `CABLED_TX_ATT`, `CABLED_RX_GAIN`, `CABLED_UE_TX_GAIN` and `CABLED_UE_RX_GAIN` in `~/lab.env`.

> **Not verified in our lab:** Confirm both power budgets, gains and sample continuity on the first protected cabled run.

## 12.1 Follow a measurement through the system

**What we are doing.** We follow three kinds of evidence. **HTTP (Hypertext Transfer Protocol)** is the request-and-response protocol used for the metric and log APIs. A **metric** is a numerical sample over time. Its **labels** identify dimensions such as site, direction or function. A **counter** normally increases until reset, a **gauge** can move up and down, and a **histogram** counts samples within cumulative buckets. A **log** is a timestamped message. A **packet capture (pcap)** is a file of observed packets and timestamps. Keep all three, so that a dashboard spike can be traced to its event and then to the network boundary that saw it.

**Why.** A successful **scrape**, an HTTP read of a metrics endpoint by **Prometheus**, proves the endpoint answered. It says little about whether a subscriber received a reply. A **target** is one scrape endpoint. An **exporter** translates software or machine state into scrapeable metrics. **PromQL (Prometheus Query Language)** selects and combines time series, which are sequences sharing a metric name and exact label set. **Grafana** displays those queries as panels on dashboards. It also queries **Loki**, the log store, using **LogQL**, Loki's query language. **Alloy** reads container logs and ships them with Kubernetes labels. **Alertmanager** groups and routes notifications from Prometheus. The kit routes them to the **Ops** administration app, which queues **SMS (Short Message Service)** messages through the **SMSC (SMS Centre)**.

![Figure 12-1: Monitoring data flow from targets and logs to queries and SMS](images/diagrams/ch12-monitoring-flow.svg)

*Figure 12-1: Prometheus pulls time series. Alloy and the site exporter push logs. Alertmanager calls Ops, which queues a message for the SMSC.*

**Before you start.** Have the Chapter 2 and 3 topology to hand. Run the observation commands after deployment in sections 12.2–12.3 and use section 12.5 to generate a fresh test event in the selected mode.

**Steps.**

1. Map each scrape to the question it can answer. **Kubernetes** schedules containers in **pods** and groups their resources in **namespaces**. A **Service** gives pods a stable endpoint. A **Deployment** manages replicas of a pod template, and a **DaemonSet** schedules a pod on each eligible node. **cAdvisor** is the container-resource metrics endpoint inside the **kubelet**, the node agent. **kube-state-metrics** reads the Kubernetes API, so it reports configuration and object state. `node-exporter` reads the host's own CPU, network and filesystem counters. Their values refer to different scopes, which matters when subtracting container CPU use from host use. A **network function (NF)** is a component of the 5G core. The **AMF (Access and Mobility Management Function)** handles registrations and gNB association, the **SMF (Session Management Function)** establishes packet sessions, the **UPF (User Plane Function)** forwards their traffic, and the **PCF (Policy Control Function)** makes policy decisions. A **PDU (Protocol Data Unit) session** is the UE's packet-data connection to a data network. **IMS (IP Multimedia Subsystem)** provides operator voice/video and messaging. A **DNN (Data Network Name)** selects the network, here `$DNN_INTERNET` or `$DNN_IMS`.

   Table 12-2: Collection jobs, observations and first checks.
   | Target | What it measures | First check |
   |---|---|---|
   | `prometheus` | The scraper itself. Default scrape and evaluation are both 15 s in `manifests/10-prometheus.yaml`. | `up{job="prometheus"}` is 1. A rule's evaluation interval can override the default. |
   | `kubelet-cadvisor` | Per-pod CPU, working-set memory and receive/transmit bytes. Scrapes HTTPS `/metrics/cadvisor` with service account credentials. The stock trust setting skips certificate verification. | Query `container_network_receive_bytes_total{interface="ogstun"}`. The internet UPF uses `ogstun`, IMS uses `ogstun2` in `ims-core`. The native N3 volume counters are compiled out in this Open5GS version. |
   | `node-exporter` | Root filesystem, host CPU modes, NIC errors/drops, boot and textfile metrics. Port 9100. A **NIC** is a network interface controller. | Confirm node labels and compare with the selected host, particularly after a relocation. |
   | `kube-state-metrics` | Pod readiness, desired/available replicas, restart counters, node readiness and CronJob timestamps. Port 8080. | Compare `kube_deployment_status_replicas_available` with the desired count for the same namespace/deployment. |
   | `open5gs` | AMF, SMF, UPF, PCF and optional IMS UPF metrics. Endpoint discovery retains named `metrics` or `http-metrics` ports. | In Targets look for `nf` labels `amf`, `smf`, `upf`, `pcf`, and `ims-upf` if provisioned. |
   | `sites` | Site exporter at port 9110. It scans OAI process arguments, tails `run_*/gnb_*.log`, reads per-UE radio statistics and runs probes. | Check target reachability, newest run and emulator versus physical gauges separately. |
   | `hub` | Backhaul counters, handshake age, reachability, probes and a capacity listener. The hub exporter at 9586 reads the WireGuard interface with a privileged host pod. **WireGuard** is an encrypted IP tunnel. | On a routed site compare registry/peer and paths. On a direct LAN an absent WireGuard peer series is expected. |
   | `path-prober` | 9587, UPF-side measurements. Enters the UPF's network namespace, the isolated context holding its routes and interfaces. Watches SMF state for subscriber IPs and reads SMSC locations. | Check `netlabs5g_path_up{vantage="upf"}`. If no UE rows appear, check a current session and the assigned DNN/UPF first. |
   | `ops`, `sms` | Ops subscriber counts and database reachability at 8080, SMSC queue and UE location at 9200. The SMSC's SIP probe exporter tests IMS. **SIP (Session Initiation Protocol)** sets up IMS applications and calls. | A SIP `OPTIONS` reply proves a signalling endpoint answered. It can be an error code and still prove reachability. |
   | `ric`, `e2` | **RIC (RAN Intelligent Controller)** supplies data/control over **E2**, its interface to the RAN. The in-cluster RIC exporter and the optional controller exporter are separate jobs. | Compare current E2 association to last indication and exporter health. Only configure an optional controller target where Chapter 10's exporter is listening. |
   | `loki`, `alertmanager` | A selected set of ingestion and notification counters. | Check Loki readiness and use a real LogQL query. Check Alertmanager's UI and webhook failures separately. |

2. Distinguish transport from scheduling and from a usable session. Site exporter source `ran/site/netlabs5g-exporter.py` implements these checks in `gnb_processes()`, `Cell.feed()` and `render()`. These are the key lines:

   ```python
   if b"--rfsim" in argv or b"--vrtsim" in argv: emu += 1
   alive = int(up and c.last_tick and now - c.last_tick < 10)
   ```

   The first condition classifies emulated modem processes. A cabled SDR is classified with physical cells even though the fixture contains its RF. The second line requires the physical gauge and a `Frame.Slot` marker seen in the last ten seconds. **MAC (Medium Access Control)** is the radio layer that schedules traffic and parses these reports. Upstream OAI reports the radio frame and slot rather than incrementing a Prometheus counter itself. The site exporter stamps the observation when reading the file, so check freshness and that it has finished catching up. The gNB's **NG Setup** exchanges identify the cell with the AMF. `Cell.feed()` tracks `Received NGSetupResponse`, shutdown, random-access attempts and failures, and connected radio contexts. **RRC (Radio Resource Control)** configures the UE's radio connection. The process can remain present when scheduling and broadcasting stop, or continue scheduling after AMF state is lost. The AMF count `gnb` can disagree with site counts and is an independent witness.

3. Verify the collection fundamentals before interpreting a panel. Use the Prometheus browser query input from section 12.3. Enter these one at a time.

   ```text
   up
   max(gnb)
   sum(rate(container_network_receive_bytes_total{namespace="open5gs",interface="ogstun"}[2m])) * 8
   sum(increase(fivegs_amffunction_rm_reginitsucc[15m]))
   ```

   You should see labelled 0/1 scrape samples for `up`, an AMF association count if metrics are enabled, bits per second on the named UPF interface after there are enough samples, and a registration counter increase after a fresh attach. `rate` estimates per-second growth and handles counter resets. `increase` estimates total change in the window. Bytes contain eight bits. `sum` aggregates the returned series, `max` picks the largest and `by (...)` keeps selected labels when aggregating. If a series is absent the query can return an empty vector. An **instant vector** is the set of label/value samples at one evaluation time. An empty set is a different observation from a reported zero. Keep denominators explicit for ratios. In Open5GS 2.7.5 the SMF publishes a total and per-slice `pdusessioncreationreq` series. Filter with `{snssai!=""}` on the requests before comparing to successes or they can be counted twice. **S-NSSAI (Single Network Slice Selection Assistance Information)** identifies the requested service slice.

**Check.** `up` answers for every commissioned target, and the correct NF, interface, site and direction appear in your queries. Reject a green panel if you cannot trace it back to its current source. A **7.2x** site keeps these core and host checks and adds section 12.9's fronthaul measurements.

**If it goes wrong.** A down target in a live job → check its last scrape error and the Service or site route. An empty target list → check discovery, labels or the site registry, rather than restarting an exporter. A healthy scrape with an old value → inspect the source's last observation. A flat UPF traffic panel during a busy PDU session → inspect the interface label and confirm the selected DNN.

> **With an AI agent.** Give it the manifest and an exported, sanitised target list. Use read-only access.
>
> ```text
> Map each commissioned target to one raw series and one panel. Report missing targets
> separately from failed scrapes. Show the query and sample labels for each claim.
> ```
>
> Verify the response against Prometheus Targets yourself. Keep log payloads and subscriber labels private.

## 12.2 Deploy monitoring on the selected cluster

**What we are doing.** Install the objects that run collection, storage, queries, logs, Ops and alerts. A **manifest** declares Kubernetes resources. A **ConfigMap** stores configuration or source text. A **Secret** stores access-controlled credentials. A **PVC (PersistentVolumeClaim)** asks the cluster for storage that outlives a pod. A **rollout** starts the new pod template and waits for its workload to be ready.

**Why.** The kit's deployment order matters. Prometheus can reload only after its mounted files match the current ConfigMap. Grafana is provisioned from files, so a dashboard edit in the browser will not become an update to the kit. Keep the book LAN overlay separate from the original routed manifests.

**Before you start.** The current Kubernetes context is the cluster from Chapter 2 or Chapter 11. Check the core baseline before making changes. Keep your Chapter 9 Ops login and registry. A single LAN install uses the rendered profile in `$KIT/rendered/$SITE`; `netlabs5g.io/location=cloud` is its compatibility label. A distributed Chapter 11 installation already uses an explicit role/placement decision. It needs its own rendered procedure instead of the LAN stage below. Images, the Ops dependency cache and working storage must be available. On a fully isolated cluster inspect container commands for package installation as well as image names.

**Steps.**

1. Inspect the cluster and stage the LAN copy. This copies Chapter 9's registry data from its ConfigMap, not credentials. If this is a fresh install without that ConfigMap, prepare `registry.json` as in Chapter 9 section 9.13 first and copy that reviewed file to the new directory. Where the registry already contains a LAN target, the tool preserves it. For a newly added Chapter 9 site row it supplies `wg_ip=$RAN_HOST_IP` and `pci=$PCI`. The older field name `wg_ip` doubles as the scrape address. Verify the existing site entry matches the LAN and that there is exactly one row per site. A true tunnel registry remains on the Chapter 11 route.

   ```bash
   # on the core server; read-only cluster inspection and private file preparation
   umask 077
   kubectl config current-context
   kubectl get nodes -L netlabs5g.io/location
   mkdir "$HOME/ch12-monitoring"
   kubectl -n monitoring get cm netlabs5g-sites \
     -o jsonpath='{.data.registry\.json}' > "$HOME/ch12-monitoring/registry.json"
   python3 "$KIT/book/tools/ch12-stage-lan.py" "$HOME/ch12-monitoring/stage" \
     "$HOME/ch12-monitoring/registry.json"
   python3 "$HOME/ch12-monitoring/stage/cloud/monitoring/sync-sites.py" |
     python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["targets.json"])'
   ```

   You should see:

   ```text
   Staged monitoring and backup for core1
   ```

   Read the emitted targets and check that the intended LAN RAN host ends in `:9110`; check its `site`, `gnb_id` and `pci` labels. The helper copies only public code/manifests to a new mode-0700 directory and checks known source strings before replacing them. The two deployment scripts still run the kit's normal guard and rollout. Review the exact changes locally:

   ```bash
   # on the core server; compare staged source with kit source
   diff -ru "$KIT/cloud/monitoring/manifests" \
     "$HOME/ch12-monitoring/stage/cloud/monitoring/manifests"
   diff -u "$KIT/cloud/backup/deploy.sh" \
     "$HOME/ch12-monitoring/stage/cloud/backup/deploy.sh"
   ```

   A diff returns 1 when files differ. Expect the Grafana, Ops, Loki and backup Service address substitutions. In `10-prometheus.yaml` it adds the Service annotation `metallb.universe.tf/loadBalancerIPs` using `$PROMETHEUS_IP`, `type: LoadBalancer` and `externalTrafficPolicy: Cluster`. **MetalLB** announces Kubernetes Service addresses on the lab network. The traffic policy allows forwarding to a pod on another node. The optional controller scrape points at `$RAN_HOST_IP:9111`; record it as optional until the Chapter 10 workflow runs there. The hub and backup node selectors use `$CORE_NODE_NAME`, the hub capacity bind uses `$CORE_NODE_IP`, and Ops receives `IMS_DOMAIN` for its IMS links and subscriber records. The dashboard generator uses the reviewed site names and their count for the public panel. The staged backup deploy keeps the on-premises profile’s `campus_host.yml` rules in the rule ConfigMap and renders the station release selector before applying it. All these changes are in the stage. Keep the source used for the running install next to the profile you used to render it.

   > **Not verified in our lab:** Validate the rendered LAN stage against your API server, then check the live rollout before accepting it.

2. Run the LAN deployment in the agreed window. The compatibility settings on the command line belong to the kit scripts. The credential file location below is private and persistent across stages. If Chapter 9 already created Ops credentials, retain the original password entry in your password manager. The script finds the existing Secret and deliberately leaves it in place.

   ```bash
   # on the core server; human-approved deployment
   umask 077
   NETLABS5G_SITE="$KIT/rendered/$SITE" \
     MONITORING_CREDENTIALS="$HOME/ch12-monitoring/login" \
     bash "$HOME/ch12-monitoring/stage/cloud/monitoring/deploy.sh"
   ```

   You should see these stage labels and the reload line among the resource and rollout results:

   ```text
   [monitoring] dashboards
   [monitoring] login secrets
   [monitoring] config maps
   [monitoring] manifests
   [monitoring] reload code and config
   prometheus config reload: OK
   ```

   The script's key lines show why to wait and how the objects connect:

   ```bash
   python3 "$HERE/rules/render-alerts.py" > "$RULES/alerts.yml"
   cm prometheus-rules "$HERE/rules/recording.yml" "$RULES/alerts.yml" "$HERE/rules/campus_host.yml" | k apply -f - >/dev/null
   python3 "$HERE/sync-sites.py" | k apply -f - >/dev/null
   [ "$have" = "$want" ] && break; sleep 5
   ```

   `cm` builds a ConfigMap from file basenames and their contents. `render-alerts.py` requires one release pin in `ran/site/bootstrap.sh` and replaces `__OAI_RELEASE__`. `sync-sites.py` writes the registry and `targets.json` together. The final line is inside the 36-attempt loop comparing SHA-256 hashes of the desired and mounted files. **SHA-256** produces a fingerprint of bytes. Reloading earlier would reload the old file; `--web.enable-lifecycle` enables the `/-/reload` handler. Dashboard ConfigMaps use replace/create because the last-applied annotation would grow beyond the annotation size limit. The script restarts the hub, prober, Ops, Alertmanager and Alloy, and Grafana if its data-source ConfigMap changed. Prometheus keeps time series on a 20 GiB claim with 60-day and 18 GB retention limits; whichever limit is reached first constrains history. The manifest files are ordered `10` Prometheus, `20` node-exporter, `30` kube-state-metrics, `40` Grafana, `50` hub exporter, `55` path prober, `60` Ops, `70` Alertmanager, `80` Loki, `85` Alloy. The original cloud deploy's final banner and playlist code use a historical address unless staged. A failed playlist creation does not prove a failed Grafana rollout.

3. On a Chapter 11 distributed cluster, use its accepted storage migration and placement commands. `PLACEMENT=distributed` dispatches to `cloud/monitoring/distributed/deploy.py`. It can render before `--apply`, rejects unidentified nodes or unaccepted storage, and dry-runs all output artefacts first. Its configuration sets full Prometheus to collect history without routing alerts and deploys **prometheus-light** for critical evaluation. Light scrapes fixed AMF, SMF, UPF, IMS UPF, Ops, SMSC, kube-state-metrics and Alertmanager targets. It runs with 15 s evaluations, a 5 s scrape timeout, and two hours or 128 MB of retention on an `emptyDir` volume, which is rebuilt with the pod. Light, Ops and Alertmanager are placed with critical services. Full Prometheus, Grafana, Loki and Alloy are primary-only. The hub exporter belongs to the voter location in the distributed topology. Check that the primary cannot also notify while the fallback is active. An available light scrape target does not promise a particular handset can receive SMS during failure.

4. Enable core metrics if the Chapter 3 deployment has not done so. **Dry-run** asks the API to validate the proposed change without storing it. The metrics script contains the actual fragment added under each NF section:

   ```yaml
   metrics:
     server:
     - dev: eth0
       port: 9090
   ```

   `dev` selects the pod interface, `port` opens the exporter listener. A metrics Service selects the NF and exposes that port under the name `metrics`. The patch changes the relevant ConfigMap data key in place and preserves Helm metadata. **Helm** packages Kubernetes deployments as charts. The durable values need `metrics.enabled` for the NF Services and the same block in any full custom configuration used by the chart. In a private terminal:

   ```bash
   # on the core server; validate and inspect the diff first
   bash "$KIT/cloud/monitoring/open5gs-metrics/enable-metrics.sh" --dry-run --with-ims-upf
   ```

   You should see `patch validated by the API server (dry run)` when a config change is needed, or `metrics already configured`, then `dry run only: nothing changed`. If the IMS UPF is out of scope omit `--with-ims-upf`. When the missing metrics warrant a scheduled restart, finish evidence collection and stop the selected modem in the relevant order. **Simulated:** end the UE and gNB, or delete just the reserved UERANSIM test release after recording it. **Conducted:** end the shielded/terminated test with safe fixture intact. **OTA:** give users advance notice and stop the authorised cell. The FDD and TDD restart order is the same; retain distinct tuning/SCS/pattern settings, and 7.2x timing must pass again before its RF service resumes.

   ```bash
   # on the core server; human-approved maintenance, with the IMS UPF present
   bash "$KIT/cloud/monitoring/open5gs-metrics/enable-metrics.sh" --restart --with-ims-upf
   ```

   The script saves ConfigMaps in a private backup directory (which can contain sensitive config), adds metric Services, waits for each rollout, and restarts IMS first when requested, then UPF → SMF → PCF → AMF. You should see `restarting (order: UPF -> SMF -> PCF -> AMF)` and successful rollouts. A restart of `ims-core` disrupts existing IMS registrations. Resume via section 12.5 and use section 12.8's order on a recovery.

5. For Chapter 11 enrolled sites, `sudo netlabs5g-site monitor` writes the `netlabs5g-exporter` and public-warning units, installs the capture search paths, reloads systemd and enables/restarts both services. For a direct lab LAN, use the exporter from a foreground terminal and point its capture directory at the chosen test. Start it only when no other exporter owns that bind. **systemd** is the host service manager.

   ```bash
   # on the RAN host; local foreground exporter, no modem starts
   LOKI_URL="http://$LOKI_IP:3100" NETLABS5G_OPS="http://$OPS_IP" \
     PROBE_CORE_LAN="worker=$CORE_NODE_IP" \
     python3 "$KIT/ran/site/netlabs5g-exporter.py" --listen "$RAN_HOST_IP:9110" \
     --site "$SITE" --captures "$HOME/ch12-captures,$HOME/captures"
   ```

   You should see the listener address and capture roots in the start banner. The same one command follows whichever approved mode is active. It searches `run_*` directories by modification time and picks the newest `gnb_*.log` inside the newest run. Use only the active run directory tree. For simulated runs keep the physical process stopped; otherwise the process gauge and capture scan can refer to different modems. On a supervised modern site `sudo netlabs5g-site monitor` is the persistent route listed in Chapter 11. Use section 12.9 for 7.2x additions.

**Check.** On the core server and workstation use the corresponding gates:

```bash
# on the core server
kubectl -n monitoring get deploy,ds,pvc,svc
kubectl -n monitoring exec deploy/prometheus -- wget -q -O- http://127.0.0.1:9090/-/ready
# on your workstation, after applying the LAN stage
curl -fsS "http://$PROMETHEUS_IP:9090/-/ready"
curl -fsS "http://$RAN_HOST_IP:9110/metrics" | rg '^netlabs5g_(site_info|gnb_up|gnb_emulation_up)'
```

You should see `Prometheus Server is Ready.`, the requested Service addresses, bound claims, ready workloads and the site gauges. `site_info` may contain private labels. Count them locally. In simulation require the emulation gauge to read 1 once started, physical up to read 0 and the AMF association count to rise. In conducted and OTA require the physical gauge and fresh scheduler evidence. Check each target in section 12.3.

**If it goes wrong.** Pending Service → verify the address pool, advertisement and route. Pending claim → check storage class and placement. Rollout ready but old queries → compare mounted and desired config, inspect reload status and rule health. Ops stuck at startup → check dependency-cache readiness and database access. LAN installation has no tunnel peer → reach the site metrics on the LAN and use an actual measured LAN path; a tunnel-only panel may remain empty.

> **With an AI agent.** Allow read-only inspection plus writes to a staging directory. Give it the sanitised registry, rendered profile field names, deployment sources and the checks.
>
> ```text
> Show the staged address and placement diff, which jobs discover which targets, and
> whether any existing Secret or registry data would be replaced. Return rollout and
> readiness checks for the human to run.
> ```
>
> Review and run the rollout yourself. Check for attached UEs before any core restart.

## 12.3 Open the operator views and read every dashboard

**What we are doing.** Reach the services from the workstation and follow one test through the nine operations dashboards. A **dashboard** collects charts, tables and status panels for a related set of measurements. Read the E2-control and public companion dashboards as well. A **data source** is Grafana's connection to a query backend. A **dashboard variable** filters panels with the chosen label, for example a named site. A **service-level objective (SLO)** is a stated target over an interval. Its indicator can have gaps when the measuring service is missing.

**Why.** Start in Targets for missing data, then use dashboards to ask a question at the appropriate boundary. A hundred per cent success tile with one request says something different from the same figure with a hundred requests. A panel filtered to yesterday will not show your new packets.

**Before you start.** Section 12.2 passes. Open the GUIs on the isolated admin LAN or forward only to workstation loopback. **GUI (graphical user interface)** is the browser view. A **port-forward** makes a local TCP port reach a Kubernetes Service through the authenticated API. An **SSH (Secure Shell) tunnel** carries a local TCP connection to the core over an encrypted management link.

**Steps.**

1. Ask the workstation to print the addresses it should use:

   ```bash
   # on your workstation
   printf 'Grafana http://%s:3000\nPrometheus http://%s:9090/targets\nOps http://%s/\n' \
     "$GRAFANA_IP" "$PROMETHEUS_IP" "$OPS_IP"
   ```

   You should see three URLs using your lab service addresses. Sign in to Grafana with the named login from the install. The deployer initially generates a different password for each app with username `admin`. The private file is mode 0600; the original installer uses its private `monitoring.env` and the LAN stage uses `~/ch12-monitoring/login`. No default password is printed here. On a later install the file may have no entry for an already-created Secret. Use the keeper's credentials. Grafana's running administrator password lives in its database after initialisation. Rotate it in the authenticated account settings and update the password manager. Changing only the bootstrap Secret does not reliably change a stored account. Give a routine viewer a viewer account. For Ops auth rotation see section 12.11.

2. For a cluster without direct service access, open only the forward you need. With Kubernetes access on the workstation run one command per terminal:

   ```bash
   # on your workstation; use separate terminals, each open while the browser is open
   kubectl -n monitoring port-forward svc/grafana 3000:3000 --address 127.0.0.1
   kubectl -n monitoring port-forward svc/prometheus 9090:9090 --address 127.0.0.1
   kubectl -n monitoring port-forward svc/alertmanager 9093:9093 --address 127.0.0.1
   kubectl -n monitoring port-forward svc/netlabs5g-ops 8089:8080 --address 127.0.0.1
   ```

   You should see `Forwarding from 127.0.0.1:` followed by the selected local port. Open `http://127.0.0.1:3000`, `:9090/targets`, `:9093` or `:8089` in the workstation browser. If only the core server has API access, run the same forwards on it and tunnel the selected ports:

   ```bash
   # on your workstation; leave the core-side forwards and this tunnel open
   ssh -N -L 3000:127.0.0.1:3000 -L 9090:127.0.0.1:9090 \
     -L 9093:127.0.0.1:9093 -L 8089:127.0.0.1:8089 "$LAB_USER@$CORE_NODE_IP"
   ```

   SSH is normally silent. Reopen the local pages to prove it. The kit's Prometheus and Alertmanager Services have no individual GUI login. The LAN Prometheus address exposes its API, including lifecycle controls. Keep it on the authorised isolated management network. Alertmanager is cluster-only by default. In the distributed setup add a separate `kubectl -n monitoring port-forward svc/prometheus-light 9190:9090 --address 127.0.0.1`, and use `http://127.0.0.1:9190/alerts` for the rules that notify. Loki's port 3100 is ingestion/API. Its operator view is Grafana **Explore** with the Loki data source.

3. Open Prometheus **Status → Targets** and confirm the active target labels, last scrape and error. Open **Alerts** for pending and firing rules. Use the query page in Table view for current labels and Graph view for changing values. Repeat `up`, `netlabs5g_ran_cell_throughput_bps` and `netlabs5g_path_rtt_last_ms` while running section 12.5. The latter is the last round trip (request plus reply), in milliseconds. The first RAN query needs E2 indications. Empty target discovery and a discovered target with `up=0` require different fixes.

   For the distributed evaluator, open `http://127.0.0.1:9190/alerts` through the light forward in step 2. Find the `distributed-critical` rule group and expand **CoreNGUnavailable**. The rule shows `severity=critical` and a two-minute hold. Expect **Inactive** while a gNB is associated and the metric is current. In the isolated section 12.6 drill, look for **Pending** during the hold, then **Firing** if the condition persists through the next evaluation.

4. Select the folder and a range containing your run. The names below are the panels' visible titles. In `cloud/monitoring/dashboards/`, the JSON filenames follow the dashboard UID (unique identifier), starting with `netlabs5g-`. `gen_dashboards.py` defines the queries, units, row headings and links. A **row** groups panels. The captures had no attached phone. Zero counters are consistent with that state. Event markers let you compare alert activity, a host reboot, a cell start/stop and a core pod restart against the time series from the same interval. Use section 12.5 to drive them.

   ### 12.3.1 Network overview

   - **Health.** **Alerts firing** counts firing series on the data-source Prometheus. **Phone ↔ internet round trip, per site** sums the estimated parts. **Bottleneck per site** keeps whichever part has the largest value, including ties. Check whether the radio contribution exists before drawing a conclusion.
   - **Now.** **gNBs at the AMF** is `max(gnb)`. **Cells on air (sites)** counts physical process gauges. **Sites reachable** sums `kind=site` backhaul state. **Cells not at the AMF** subtracts the AMF count from the physical plus emulation counts, clamped at zero. It is a count comparison, so check individual site rows to locate the loss. **UEs connected (RAN)** is the AMF's RAN context count. **UEs on cells** comes from scheduler statistics. **PDU sessions** counts SMF session state. **QoS flows** counts configured treatment flows. **QoS (quality of service)** specifies how packets get treated. **Viewer PCs** counts registered viewing clients, **Subscribers** counts Open5GS records and **IMS profiles** counts the IMS database records. **UE registrations (1 h)** and **Registration failures (1 h)** count recent initial outcomes. **Core pods not ready** counts false Ready states. **Core restarts (24 h)** counts container restart increments in the two core namespaces.
   - **Traffic.** **User plane at the UPFs** graphs both directions for `ogstun` and `ogstun2`. **Backhaul per site (at the hub)** converts tunnel RX/TX counters to bits/s. **Radio throughput per cell (MAC)** does the same for scheduler bytes. **UEs per cell** is the site exporter count.
   - **Sites.** The table combines reachability, average round trip, loss, handshake age, modem state, NG Setup, scheduler, UE count and minimum CPU MHz. **CPU (central processing unit)** is the host processor. **MHz** means a million cycles per second.
   - **Signalling.** **Registrations (per min)** compares initial requests, successes, mobility requests and failures. **PDU sessions (per min)** compares creation attempts, successes and failures. **Paging and N5 policy (per min)** plots requests to wake idle UEs, successful paging and policy requests from IMS. **N5** joins an application function to the PCF.

   ### 12.3.2 Core network functions

   - **AMF.** **gNBs**, **UEs (RAN context)** and **AMF sessions** are current context gauges, while **Registered subscribers** counts network registrations rather than provisioned records. **Auth rejects (24 h)** and **Auth failures (24 h)** count two different instrumented outcomes. **Registrations by type (per min)** shows initial, mobility and periodic attempts and successes. **Authentication and configuration update (per min)** separates authentication requests/rejects from configuration signalling. Check whether a single test attach created multiple procedures before treating any chart as distinct subscribers.
   - **SMF / PCF.** **UEs active (SMF)** counts active SMF contexts. **PDU sessions** and **QoS flows** are gauges with a companion **PDU sessions and QoS flows** history. **PFCP (Packet Forwarding Control Protocol)** programs packet handling on the UPF over **N4**, its control interface with the SMF. **PFCP peers (SMF)** counts SMF associations. **PCF SM sessions** counts session-policy associations. **N4 establishment failures (24 h)** tallies failed UPF setup transactions. **N5 / policy (per min)** shows session-policy requests/successes and access/mobility policy requests. IMS call/session actions drive some policy series.
   - **UPF.** **User plane per UPF** shows the two tunnel interfaces by direction. **UPF sessions and PFCP** groups session and peer gauges by NF. **Pods.** **CPU by pod** shows processor-seconds per second (effective cores), **Memory by pod** shows working sets (the collector's active memory estimate), and **Pod readiness and restarts** shows ready state alongside increments in a separate counter.

   ### 12.3.3 Cells and backhaul

   - **State.** **gNB**, **NG to AMF**, **Scheduler**, **Backhaul** and **UEs** are separate checks. **RTT (round-trip time)** is elapsed request-and-reply time. **RTT (avg)** is mean tunnel RTT. **Watchdog restarts** counts log files after the initial one in the current launcher run. **CPU clock (min)** is the site's lowest reported core frequency. **Station builds** lists release, build revision and features from build info. **Tunnel path** maps fallback state to a display value so you can distinguish UDP, TCP fallback and an unconfigured service.
   - **Backhaul.** **Backhaul throughput**, **Backhaul round-trip time** and **Backhaul loss and handshake age** cover traffic, probe timing, missing replies and tunnel state. **UDP (User Datagram Protocol)** carries independent datagrams. TCP fallback carries the tunnel over a reliable ordered stream and can increase delay and variation. The site-to-hub view and UPF-side view answer different questions.
   - **Radio (cell).** **Radio throughput (MAC)** plots DL and UL scheduler bytes; **Connected UEs** is the latest live count; **Random access and connections (per min)** compares detected access attempts, failures and RRC connections. **Random access** is the procedure a UE uses to acquire its first radio resources.
   - **Per UE.** **RSRP (UE-reported)** is reference-signal received power, ordinarily in dBm. **PUSCH SNR (gNB)** is the gNB's signal-to-noise ratio on the **Physical Uplink Shared Channel**. **BLER (block error rate)** is the estimated fraction of transport blocks with errors. **MCS (modulation and coding scheme)** is the index selecting bit mapping and protection. **Per-UE throughput (MAC)** is differentiated per UE. **Host CPU clock and load** plots frequencies and scaled one-minute load. Read that scale as the query defines it, not as a host percentage. The exporter intentionally gates per-UE radio series on a live physical process and fresh markers. For a simulated cell use the modem logs and E2 data where available. Cabled and OTA values can legitimately differ at identical channel settings.

   ### 12.3.4 RAN (E2)

   - **Near-RT RIC.** A **near-real-time RIC** consumes telemetry and may control near-real-time RAN behaviour. An **xApp** runs against it. **E2 nodes connected** counts the monitor's attached nodes; **Cells on air** is the physical site-exporter count; **E2 associations** is the RIC association gauge; **RIC exporter** is its scrape status; **xApp databases** takes the minimum of the database-up indications; **RIC restarts (1 h)** counts RIC container restarts. **E2 connection per cell** plots `1 - connected`, so the failure state is the visible high value. **Cells** pairs the E2 and physical gauges with the age (current time less the most recent indication).
   - **Cell.** **Phones in the cell** counts radio contexts, including software UEs if their node is mapped. **Throughput** shows DL/UL cell and slice rates. **PRB use (slice 1/1, KPM)** shows reported resource utilisation. A PRB spans 12 subcarriers over the scheduling grid. **KPM (Key Performance Measurement)** is an E2 service model. **CQI (channel quality indicator)** summarises link quality. **CQI per phone** shows the value reported for a radio context. **MCS (modulation and coding scheme)** selects an encoding and modulation combination. **BLER (block error rate)** is the reported fraction of blocks received in error. **MCS per phone** and **BLER per phone** show both directions. **RLC buffer per phone** shows queued data at **RLC (Radio Link Control)**. An ideal simulator can keep CQI/MCS high even if CPU capacity limits wall-clock throughput. Use the noisy repeat to exercise the trend. A TDD UL plateau can reflect its share of slots.

   ### 12.3.5 Phones

   - **Now.** **Identity and location** joins configured subscriber identity and last-known cell. **IMSI (International Mobile Subscriber Identity)** identifies a mobile subscription. **MSISDN** is the subscriber's diallable telephone number. These labels are private. **PDU sessions** lists known DNN/IP pairs. **Round trip (median)** shows the typical connected delay. **Wake-up (1st echo)** is the first probe delay, which can include paging and scheduling. **Loss** is the lost-replies fraction in the phone window. Last-known location can be stale after detach.
   - **Over time.** **Round trip from the UPF** shows median, 95th percentile and wake-up; **Round trip distribution** shows sample buckets. A **percentile** gives a value below which a specified fraction of samples falls. **AMF / SMF / PCF / IMS lines with this IMSI** is a log filter in the last row. Use only a test identity in shared captures. A lab software session drives a reachability series when mapped to the site and allowed to reply. The IMS location series requires its own SMSC/IMS evidence.

   ### 12.3.6 Network paths and latency

   - **Where the time goes.** **Latency budget per site: phone ↔ internet round trip, by part** stacks the six recorded parts, and **Bottleneck and total per site** compares the largest part with their sum. **Path strip** gives tiles for **LAN**, **Internet**, **Hub→core**, **UPF pod**, **Radio**, **N6** and **Phone ↔ internet**. Section 12.4 gives the exact subtraction and missing-part rules.
   - **Round trips by segment.** The **Site → gateway, hub, core node, UPF pod (median)** and **Same, 95th percentile** panels use the named segments and two summaries. The **Site LAN / Wi-Fi round trip distribution**, **Tunnel (site → hub) round trip distribution** and **Phone round trip distribution (UPF → phone)** panels display bucket increments. **Packet loss by segment** compares site, hub and UPF probes. **Site's own internet vs the core's (median)** compares different vantage points, useful when only one upstream loses packets.
   - **Internet path hop by hop.** **Path to the hub's public address** and **Path to the site's internet probe target** show router replies and per-hop times. A router can deprioritise its own reply while forwarding traffic normally. Inspect downstream delivery before attributing loss.
   - **Site network.** **Network in use** shows interface, connection type, gateway and peer endpoint metadata. **Wi-Fi signal** applies only to wireless network uplinks. **Interface errors and drops (per min)** differentiates their counters. **Tunnel capacity up (site → hub)**, **Tunnel capacity down (hub → site)** and **Capacity tests** show the periodic transport benchmarks. **Hub view: hub → site round trip and loss** gives hub-to-site median delay and loss. Capacity concerns the network path, with no inference about the cell's modulation.
   - **Phones and IMS.** **Phones: connected round trip and wake-up time** joins test-line labels onto median, 95th percentile, loss and wake-up. **Phone round trip (median)** and **Phone wake-up time** show history separately. **SIP OPTIONS round trip from the SMSC (median)** measures signalling. **Hub → core node and pods (median)** gives administrator-side reachability. **UPF → sites over the user plane (median)** supplies a separate path reference.

   ### 12.3.7 Service levels

   **Per site** averages recorded physical-cell up, backhaul up and latency-objective booleans. **Registration success** and **PDU session success** divide counts of successes by attempts. A zero denominator cannot establish a success percentage. **Core pod restarts** counts increments. The **Cells on air (daily share)**, **Sites reachable (daily share)** and **Latency objective met (daily share)** histories use one-day windows. The recorded objective is tunnel p95 strictly below 100 ms. It is distinct from the high-latency alert threshold. A simulated cell intentionally does not count toward physical-cell availability.

   ### 12.3.8 Alerts and events

   **Firing** and **Critical** count current alerts. **Alert SMS sent (24 h)** and **Alert SMS failed (24 h)** read Alertmanager notification counters, which count webhook notification activity/failures. Verify actual delivery in Ops. **Firing now** is a breakdown by alert name, severity and resource. **Alerts over time**, **Cells on air** and **Backhaul (site reachable)** correlate persistent state with outages. **Site reboots / power cuts**, **gNB watchdog restarts** and **Core pod restarts** detect a change in the last 5, 10 and 10 minutes respectively. Screen a routine planned restart out of the incident narrative using the maintenance record. In the distributed topology review the light instance's Alerts page separately.

   ### 12.3.9 Logs

   **Log lines per second** groups site streams by source and core streams by app. **Errors, rejects and radio trouble (per min)** counts matches for the query's patterns. **gNB log** removes `Frame.Slot` chatter on that panel only. **5g-up and the watchdog (sites running the cell as a service)** relies on the service journal. **Core network functions** and **IMS and SMS** are separate namespaces. Choose **site**, **app** and **search** together. A red error string can be an incidental rejected request; read adjacent entries.

   ### 12.3.10 RAN control (E2) and public overview

   In **RAN control (E2)**, **Cells on air**, **Emulated cells** and **gNBs at the AMF** describe different populations. **E2 agents** counts connected agents and **xApps live** takes the recent maximum by site and mode. **RAN slots per ms** is progression against wall time, so compare to the numerology and simulator pacing. **Deadline misses** counts controller misses. **Delivered uplink PRBs per slot, and requested quota** compares measured resource use with the requested scheduling share; **Uplink bytes per slot** shows the resulting data. **Control actions per minute** plots requests and timeouts. **Control ACK time (xApp call to acknowledgement)** measures request-to-acknowledgement time, and **Telemetry age at the xApp** measures freshness. **ACK** is an acknowledgement, not proof that resource allocation has changed. Section 12.4 explains directional duty cycle.

   The **public overview** is a Grafana view with aggregate data. **Cells on air** combines per-site physical process and NG state and checks that all expected sites returned a state. **Registered devices**, **Registration success (24 h)** and **Session success (24 h)** aggregate core results. **Availability per site (24 h)** needs 1,440 one-minute evaluations in 24 hours. **Backhaul round trip per site** translates site labels to the configured display names. **User-plane throughput** sums receive and transmit rates on both UPF tunnel interfaces. Query it locally before publishing anything. The chart's label “public” does not itself configure public access.

5. Query Loki using **Explore → Loki**. The **stream selector** matches indexed labels before the filter scans line text. `|=` is literal containment, `!=` excludes text, and `|~` is a regular-expression filter. A **regular expression** selects text by pattern. A **recording rule** periodically stores an expression result as a new named time series. Use a short range first.

   ```text
   {namespace="open5gs"} |= "Registration"
   {job="netlabs5g-site", source="gnb"} |= "NGSetupResponse" != "Frame.Slot"
   sum by (app) (count_over_time({job="netlabs5g-core",namespace="open5gs"} |~ "(?i)error|reject|fail" [5m]))
   ```

   You should see matching lines after an attach and one event-count series per reporting app for the third query. The source file `85-alloy.yaml` discovers the selected namespaces through the Kubernetes API and labels the streams `job=netlabs5g-core`. `netlabs5g-exporter.py` sends site logs directly to Loki's `/loki/api/v1/push`, with a per-second limit and a bounded queue. It suppresses old catch-up lines and separates `source=gnb` from the launcher journal. The default site send limit is 200 lines per second and Loki configures 720 hours of retention. A healthy log rate is not a guarantee that every flood line was stored. Read the original private file for root-cause work. If log followers on one node all fail together, check the host's **inotify**, Linux's file-change notification facility, and the deployment's journal before changing its limits.

**Check.** The data-source health, real sample, recent raw query and corresponding dashboard agree. Test at least one query on Prometheus and one in Explore. For empty panels write down which job or protocol event is absent.

**If it goes wrong.** A change visible in Targets but absent from Grafana → check data source, time range, site/mode selection, and file provisioning. An HTTP success with an empty result → check labels and last observed traffic. An alert fires in light but not Grafana → the default datasource is full Prometheus, whose history and alerting roles differ in distributed mode.

> **With an AI agent.** Give it the JSON and synthetic or sanitised query output, with no GUI login. Ask:
>
> ```text
> Compare each panel's expression, source, labels, unit and window to one pasted sample.
> Explain each empty panel and propose the smallest re-test that produces its input.
> ```
>
> Check the latest row and unit in the live GUI yourself.

## 12.4 Account for latency and set a directional KPI baseline

**What we are doing.** A **KPI (key performance indicator)** is a measurement used to judge a system. Calculate a resource ceiling for the selected band before interpreting a chart of throughput. For delay, compare the six measured parts in the kit's latency budget against the actual route.

**Why.** The packet that reaches the internet traverses several interfaces with their own queues and processing. A single long round trip cannot tell you which interface is slow. For throughput, the same instantaneous radio quality can give different sustained rates when a TDD pattern allocates fewer uplink symbols.

**Before you start.** Keep the selected band, grid, mode, endpoint, offered load and test direction in the run record. **SCS (subcarrier spacing)** is the separation of adjacent tones in the grid. **Numerology**, written μ, gives SCS as 15 × 2^μ kHz and slot duration as 1/2^μ ms for the examples. A **symbol** occupies one time position inside a slot, and a **resource element** is one tone by one symbol. **Normal cyclic prefix** is the ordinary repeated guard at each symbol boundary, yielding 14 symbols per slot in these examples. The TDD **guard symbols** in a mixed slot are separate unused scheduling positions for changing direction.

**Steps.**

1. For band B, read the usable DL and UL directions and carrier spacings from the configured grid after checking `nr_bandtable[]` and section 5.8.5. OAI derives FDD or TDD from the band in `get_frame_type()`. In FDD, `fix_scc()` discards a stale TDD block. In TDD, retain the pattern and unpaired PRACH index appropriate to that grid. See section 6.14. For a direction d use its own PRB count, spacing, number of symbols per slot, scheduled layers `v_d` and bits per modulation symbol `Qm_d`. The code rate `R_d` is the information fraction after error coding. A **layer** is an independent spatial stream. Derive the share `f_d` from the active duplex/pattern, then use:

   ```text
   slots/s              = 1000 × (SCS_kHz / 15)
   f_d for paired FDD   = 1 on each active carrier if counted across all slots
   f_d for TDD          = (full_d_slots × symbols_per_slot + mixed_d_symbols)
                          / (period_slots × symbols_per_slot)
   useful-grid ceiling  = PRB_d(B,SCS) × 12 × symbols_per_slot × slots/s × f_d × v_d × Qm_d × R_d
   scenario payload     = useful-grid ceiling × η_d
   ```

   Band enters through allowed grid, numerology, bandwidth, direction and pattern, and through the obtainable working link and layer count. In SDL or SUL, compute only the enabled direction for that carrier. The other direction has zero contribution from this carrier. Add rates only for carriers and layers the running cell and UE can use together. Shared and unlicensed carriers may have further access-time constraints. `η_d` is a stated additional utilisation/overhead factor between 0 and 1. The first rate ignores schedulable-resource losses from control and reference signals, allocation restrictions, protocol headers and retransmissions. The second is a scenario, with no measured efficiency implied. **Mbit/s** is a million bits per second. The bit ceiling is a simple engineering envelope, with no claim that an MCS index realises the exact chosen code rate.

   Table 12-3: Computed single-layer payload ceilings and a sensitivity range. Use 64-QAM (six bits/symbol), code rate 3/4 and η = 0.70–0.90 in both directions.
   | Example grid | Directional symbol share | Ceiling DL / UL, Mbit/s | Scenario DL / UL, Mbit/s |
   |---|---|---|---|
   | n1 FDD, 52 PRB, 15 kHz, 1,000 slots/s | 1 / 1 | 39.31 / 39.31 | 27.52–35.38 / 27.52–35.38 |
   | n78 TDD, 106 PRB, 30 kHz, 2,000 slots/s | 104/140 / 32/140 | 119.06 / 36.63 | 83.34–107.15 / 25.64–32.97 |
   | FR2 n257 TDD, 66 PRB, 120 kHz, 8,000 slots/s | 104/140 / 32/140 | 296.52 / 91.24 | 207.57–266.87 / 63.87–82.11 |

   **QAM (quadrature amplitude modulation)** uses different amplitude/phase combinations as symbols. The table gives calculated rates. For n1, the first calculation is 52 × 12 × 14 × 1,000 × 6 × 0.75 = 39,312,000 bits/s. For n78 the B210 reference uses index 6, a 5 ms period and ten slots at μ=1. Seven DL slots, one mixed slot and two UL slots give `7×14+6=104` DL symbols and `2×14+4=32` UL symbols. Four of 140 are guard. The FR2 simulator reference selects index 3, 1.25 ms, so ten slots at μ=3 with the same counts yield the same fractions. For example its UL computation is 66 × 12 × 14 × 8,000 × 32/140 × 6 × 0.75 = 91,238,400 bits/s. A different FR2 pattern or numerology changes the factors. Do not copy the hardware reference's 32-PRB grid into this row.

   Idle packet rate should be near zero for the selected test flow, while the radio continues broadcasts and scheduling. For a clean loaded test expect the correct direction to rise from idle, growing MAC/UPF byte counters, one fresh session for one test subscription, and no unexplained losses on the local gateway check. In our n1 fault register, MCS stuck at 0 with 3–7% BLER accompanied DAC clipping and low RX gain. **DAC (digital-to-analogue converter)** turns samples into voltage. That combination is a diagnostic clue from R9, distinct from a healthy target range. For either band compare BLER and MCS at the same load and measured signal quality, and plot the actual range by direction. There is no accepted cabled RSRP/SNR/gain baseline. The n78 trial on bladeRF had more than 17,000 overruns, so a time-rule equation cannot certify its scheduler. For n78, UL grants, retransmissions and feedback have fewer opportunities and can wait across several DL slots. In the reference there are only 32 UL symbols per 5 ms. Its shorter slots do not guarantee lower median or tail RTT. In n1 each direction has a carrier throughout the period. **HARQ (hybrid automatic repeat request)** uses retransmissions and combining to recover decoding failures. Record HARQ rounds, relevant timers and UE idle/connected state with any observed delay.

   > **Not verified in our lab:** Measure the BLER, MCS, SNR, RSRP, throughput and RTT distributions under matched loads for the n1, n78 and simulated n257 configurations you use.

   For comparison, a recorded n1 over-the-air call session produced the following distribution. **p10** is the tenth percentile and **p90** is the ninetieth. RSRP had p10 −93 dBm, median −86 dBm and p90 −80 dBm. The median gNB-measured UL PUSCH SNR was 20.5 dB. **PUSCH (Physical Uplink Shared Channel)** carries scheduled UL data. DL/UL p90 MCS was 27/14, and p90 BLER was 6.9%/10.5%. Peak per-UE MAC traffic was 24.6/9.9 Mbit/s over 1.28-second DL/UL windows. A second run reached 23.6/8.1 by the same method. The rates are measured short-window MAC peaks, with a different scope from the payload scenario in Table 12-3. The report's test geometry, actual radio and offered traffic are part of the observation. Use the range to check whether a comparable n1 run looks plausible. Keep n78 and n257 ranges separate until measured. In a clean simulation run compare the modelled indicators as relative trends and retain the load and channel settings.

2. Trace the latency segments on the dashboard. **N2** is signalling from the gNB to AMF over **NGAP (Next Generation Application Protocol)** and **SCTP (Stream Control Transmission Protocol)**. **N3** carries subscriber packets to the UPF over **GTP-U (GPRS Tunnelling Protocol, user plane)** and UDP. **N6** is the UPF's interface to the chosen data network. **ICMP (Internet Control Message Protocol)** echo probes give a request/reply time. The **vantage point** is where a probe originates.

   ![Figure 12-2: Latency budget measurement points](images/diagrams/ch12-latency-budget.svg)

   *Figure 12-2: The latency budget combines measured round trips from several vantage points. The WireGuard branch applies to a tunnel deployment.*

   Open the query page from section 12.3 and evaluate:

   ```text
   netlabs5g:path_rtt_ms:p50_5m
   netlabs5g:path_rtt_ms:p95_5m
   netlabs5g:latency_budget_ms
   count by (site) (netlabs5g:latency_budget_ms)
   netlabs5g:latency_bottleneck
   ```

   You should see the six part labels only for a site where the corresponding inputs are present. Use the count next to the sum. The raw histogram queries use `histogram_quantile` on rates over the cumulative bucket label `le` (less than or equal). `p50` is the median and `p95` samples the high tail. The UPF phone loop runs every five minutes by default, and the UE quantiles actually use 15 minutes despite the common rule name suffix. A six-echo train records the first as wake-up and uses later echoes for the connected histogram. The site and hub probe continuously; `PROBE_INTERVAL` defaults to 30 s on the site. A lost probe increments sent/lost counters and contributes no successful RTT.

   Under `cloud/monitoring/rules/recording.yml`, the six part values are:

   1. Site to LAN gateway median. It covers the site's local link.
   2. Site to tunnel hub minus part 1. The rule falls back to zero LAN subtraction if that series is missing. WireGuard path includes underlay delay and encapsulation.
   3. Site to the core node tagged `target="worker"` minus site-to-tunnel RTT. Chapter 12's LAN example assigns that alias to the core server for its direct core-lan probe, but has no tunnel measurement to subtract.
   4. Site to UPF pod tagged `target="upf"` minus site-to-core-node RTT. Pod networking and routes affect this difference. Both probes have to exist.
   5. Median across the site's UPF-to-UE measured medians minus UPF-to-site RTT. Its label says “gNB + air”, but it can include queueing, signalling, modem pacing and terminal response. An emulated path is still an estimate from those probes. The UPF prober joins a site from SMSC location. If the UE has no location association, the per-UE sample can exist with an empty site label and there is no correctly joined radio budget.
   6. UPF-to-N6 median for the rule's selected internet reference. The rule broadcasts that result to sites with a tunnel series. Lack of upstream Internet in an isolated lab means this cannot be used to infer a fault in the local packet session.

   Subtractions use `clamp_min(..., 0)` so noise that makes an adjacent path faster cannot create negative components. The sum is a planning estimate built from independent medians and can silently sum fewer than six parts. Keep the raw RTTs beside it. Do not add p95 figures and call the result an end-to-end p95.

3. Compare in order. **Simulated:** hold the grid and offered traffic fixed and repeat Chapter 7's named channel-model noise sweep. Software process scheduling can affect delay. Use a routed test if tunnel metrics are needed. **Conducted:** perform the two protected paths, hold attenuation stable, and measure both directions before changing one block. **OTA:** retain survey and location data, device capabilities and authorised operating levels. For 7.2x run the separate fronthaul gate in section 12.9. Packets to the same UE can see different tails in connected and idle states, and the FDD and TDD comparisons must retain that state.

**Check.** Write down the calculated ceiling and compare only like layer, direction, interval and load. For the selected site, identify which budget parts actually exist and compare the browser values to the source RTTs. Any number above the single-layer envelope means another assumption, source, timescale or aggregation was used.

**If it goes wrong.** Large estimated radio part with ordinary modulation → compare wake-up and connected observations and check whether the site join and subtraction are valid. High tunnel timing with clean radio → compare both probe directions and the route before touching gain. Higher peaks but worse UL timing on n78 → check the active UL pattern and grants before looking for a core fault.

> **With an AI agent.** Hand over the sanitised grid fields, mode, percentile samples and raw dashboard query.
>
> ```text
> Recompute both directional rates and the six latency parts with units. Mark missing
> probe inputs and any comparison that crosses different windows or protocol layers.
> ```
>
> Check the time pattern and observed direction profile yourself before accepting the conclusion.

## 12.5 Drive the dashboards in a quiet test window

**What we are doing.** Establish an idle baseline, create a small known load, degrade one component and restore it. We collect before/after samples and event times. An **interface-bound ping** sends through the selected modem interface rather than the host's ordinary LAN.

**Why.** The egress test, the radio counters and the core registration counters respond at different stages. The purpose is to make their expected differences observable. A software-only drill exercises nearly all collection paths. A private dashboard supplied with genuine observed telemetry should still show a missing physical signal as missing.

**Before you start.** Sections 12.2–12.4 pass. Approve the live-core window with the human operator and check existing attachments in Prometheus. Stop the physical modem on the test host before using the simulator. Use test IDs and distinct reserved subscriptions. The same GTP-U port cannot be reused by separate modems on the same bind. Chapter 7's multi-UE exercise uses a writable working directory for each UE because OAI writes `nrL1_UE_stats-0.log` there. **PLMN (Public Land Mobile Network)** is the country/network identity. Core-only Chapter 3 UERANSIM uses its own test PLMN and one UE per process. The recorded Chapter 3 core-only acceptance measured 562 Mbit/s on iperf3 and 18.1 ms for the ping round trip. Keep that result with the core-only report. It is independent of the Chapter 12 radio-grid estimates. For a 7.2x site the simulator uses the configuration twin before the physical O-RU.

**Steps.**

1. **Simulated.** Make a fresh twin and prepare a Chapter 7 run with its real log. The helper sequence below uses the direct-LAN profile. For a tunneled Chapter 11 drill use section 11.4’s simulated-site configuration and UE procedure, then point the exporter at that run. Chapter 7’s LAN helper rejects a tunnel bind. The second command checks/renders the per-mode files. The symlink lets the foreground site exporter find the live gNB log in its usual layout while preserving the original file. Use separate terminals for modem and observers.

   ```bash
   # on the RAN host; prepare in a fresh workspace
   umask 077
   mkdir "$HOME/ch12-twin"
   python3 "$KIT/book/tools/ch06-adapt-reference.py" --mode rfsim \
     "$GNB_CONF" "$HOME/ch12-twin/gnb.conf"
   python3 "$KIT/book/tools/ch07-prepare.py" "$HOME/ch12-sim" --mode simulated \
     --gnb-source "$HOME/ch12-twin/gnb.conf"
   mkdir -p "$HOME/ch12-captures/run_sim"
   ln -s "$HOME/ch12-sim/gnb.log" "$HOME/ch12-captures/run_sim/gnb_1.log"
   bash "$HOME/ch12-sim/gnb-command.sh"
   ```

   You should see `CHECK PASSED: grid, SSB offsets and duplex pattern are consistent` and `PASS: simulated files prepared` with the actual band, numerology, resource blocks and SSB start. The running gNB writes the log, including the indexed RF simulator server option, with `min_rxtxtime=6` from the Chapter 7 preparation. The exporter only follows the newest run. Use a fresh dedicated capture tree with no competing physical run, or confirm that `run_sim` is selected. The loopback form in Table 12-1 is useful for a manually launched same-host UE. The wrapper sends to `$RAN_HOST_IP` so a separate UE host can also use it. For a different band, pass your complete Chapter 5/6 candidate as the source of the first command. For the examples use the compliant n1 candidate from section 5.8.6, the n78 B210 reference named in section 6.14, or the n257 simulator reference named above. For the O-RU example start with section 6.16’s n77 twin procedure. Keep separate work directories for each comparison.

   ```bash
   # on the RAN host; observer and then UE terminal
   ss -ltn '( sport = :4043 )'
   rg -a -o 'Received NGSetupResponse from AMF|Command line parameters for OAI UE:.*' "$HOME/ch12-sim/gnb.log"
   python3 "$KIT/book/tools/ch07-prepare.py" "$HOME/ch12-sim" \
     --ue-from-log "$HOME/ch12-sim/gnb.log"
   bash "$HOME/ch12-sim/ue-sim3-command.sh"
   ```

   You should see a listener, `Received NGSetupResponse from AMF` and the actual `Command line parameters for OAI UE: ...` line. Follow the printed hint through the helper's consistency check. It treats numeric flags as data, verifies frequencies/width/numerology and emits complete commands in private files. The compliant n1 example printed `--ssb 202`; the n78 TDD 106-PRB example printed `-C 3619200000 --ssb 516`, with 30 kHz numerology and zero UL frequency offset. The n257 66-PRB twin printed `-C 27975360000 --numerology 3 --ssb 48`. The n77 twin of the 7.2x reference printed `-C 4049760000 --ssb 516`. Recorded loopback evidence reaches `RRCSetup` for these examples. Require a fresh registration, session and gateway traffic for this drill. An initial setup alone does not show subscriber traffic. For several UEs stagger starts as in section 7.10 and use its separate hosts or qualified network-namespace arrangement. Attach distinct public test identities. Never start the same SIM in hardware and software together.

2. **Conducted.** Use the same waveform and approved configuration for the physical modem, the Table 12-1 gain flags, the closed phone shield box or the two SDR paths, and the Chapter 6/7 power gate. Require real sample continuity before traffic. For an O-RU, keep the section 6.16 config and 12.9 fronthaul gate; conduct from its RF ports or a suitable coupled enclosure. In n78 the shared-direction timing and guard symbols remain active.

3. **OTA.** Use the authorised physical settings with the antennas and surveyed carrier. Use one test phone or the OAI UE as in Chapters 7–8. The O-RU uses its dedicated procedure in place of the SDR launcher. For TDD verify UL and DL opportunities and actual SSB/PRACH behaviour before comparing registration attempts. For FDD use the chosen pair of UL/DL frequencies. **PRACH (Physical Random Access Channel)** carries early UE access transmissions.

4. Generate traffic in that order for each variant. On a software UE, capture the interface and ping. Use the first UE's local tunnel name shown below. For further UEs follow the names in their namespaces or on their own hosts. Conducted and OTA phones use the Chapter 8 application/controlled-server test instead of the shell commands.

   ```bash
   # on the software UE host, after the session is up
   ip -br -4 addr show dev oaitun_ue1
   ping -I oaitun_ue1 -c 60 -W 2 "$INTERNET_GW"
   ```

   You should see an address in `$INTERNET_POOL` and an actual summary with 60 transmitted and 60 received on a passing isolated gateway run. The ping is a reachability check, not a saturation test. For calibration compare **RSRP (Reference Signal Received Power)**, the power measured from designated radio reference symbols, with **SNR (signal-to-noise ratio)**, the relative usable signal level. The cabled fixture makes these values repeatable if its loss is stable. In OTA they vary with interference, position and antenna geometry. Inside rfsim they are model/implementation quantities without a calibrated RF connector. For a directionally loaded graph, run a test server on the core if it is reachable from the UE session under your routing policy. **iperf3** generates and measures test traffic. Install from your approved offline source if needed, and stop the listener as soon as measurement ends.

   ```bash
   # on the core server, isolated from general access
   iperf3 -s -B "$CORE_NODE_IP"
   # on the software UE host, after confirming the actual tunnel address
   iperf3 -c "$CORE_NODE_IP" -B "$(ip -o -4 addr show dev oaitun_ue1 | awk '{split($4,a,"/");print a[1];exit}')" -t 60
   iperf3 -c "$CORE_NODE_IP" -B "$(ip -o -4 addr show dev oaitun_ue1 | awk '{split($4,a,"/");print a[1];exit}')" -t 60 -R
   ```

   You should see a connected stream and sender/receiver summaries in two tests, initially uplink, then downlink with `-R`. A bind address is necessary but not sufficient when host policy routing is customised. Check `ip route get "$CORE_NODE_IP" from "$(ip -o -4 addr show dev oaitun_ue1 | awk '{split($4,a,"/");print a[1];exit}')"` and confirm N3 counters move. If the core node address is disallowed for subscriber traffic, use the isolated test service from Chapter 3 section 3.7.5 and record its discovered endpoint. A command failure is an experiment result. Do not allow the host LAN connection to substitute for that result.

5. Walk the dashboard sequence while the packets flow. On **Overview**, **Core** and **public overview** compare AMF registrations and UPF bits/s against the baseline. **Sites** shows the source labels and emulation/physical distinction described in section 12.1. A physical gauge stays zero for simulation by design. The site exporter multiplies its NG Setup flag by physical-up and only publishes the per-UE radio gauges while its physical scheduler gate is true. Expect those site RSRP, SNR, power headroom, MCS and BLER panels to be empty in a simulator-only scrape. Its parser can still contribute cumulative MAC bytes and scheduler ticks. Use the simulator log and the E2 monitor for modelled link quality in that run. For **RAN (E2)** load the Chapter 10 E2-enabled simulated gNB, E2 association, matching registry mapping for its reserved ID and monitor xApps. The generic twin removes inherited E2 configuration. Apply Chapter 10's explicit options to the test variant and check its association before treating a missing KPM or CQI panel as a network failure. For **RAN control (E2)** use the Chapter 10 controller and controlled UL traffic to produce per-tenant PRBs and control timing. Record logical slots and wall time separately. For **Phones**, use the selected test number, UE packet address and documented IMS registration if available. Wait through the prober interval and check whether the UE answers echo. For **Paths**, run the same test via an enrolled tunnel when exercising the tunnel capacity, hub, loss, and availability panels. LAN-only cannot produce a real tunnel or Wi-Fi observation for a wired site. For **Service levels**, move the time selector from idle to the attach and use at least a full day for the public availability window. For **Logs**, capture the registration query and then an intentional test-only reconnect. For **Alerts and events**, run section 12.6 and place the range around the alert. Conducted/OTA use the same queries and gates, with physical metrics visible when their prerequisites pass. A full quiet simulated run can also demonstrate which panels intentionally stay empty. To exercise the display transitions without turning on a radio, keep a short range for the attach and load, extend it to the alert window for Alerts and events, then use the 24-hour time selector for Service levels. For E2, use the supported Chapter 10 monitor and controller exercises in their respective isolated runs. For route changes in Network paths and latency keep the UE and grid fixed, change only the tested backhaul, then compare its tunnel and UPF-vantage series. In Phones, a test UE reachable by the prober lets you compare a first echo after idle with the later echoes in the same train. The subscriber-interface check stays separate from the first-echo timing. Leave unavailable hardware series visibly empty and exercise their precise alert expressions with step 12.6.2.

   > **Not verified in our lab:** Record a full baseline, degradation and recovery cycle with the dashboard and each optional E2, tunnel or IMS workload you enable.

6. Degrade once, recover once. **Simulated:** repeat with Chapter 7's controlled noise on the receiver or stop only the isolated test modem for the `NoGnbAtAmf` hold. Use separate files for the second run and make sure no other gNB remains if testing that alert. **Conducted:** use an approved, small additional attenuation step to degrade a healthy path. Use the rule fixtures for states that would require a real hardware fault. **OTA:** finish the agreed traffic sample then stop the test cell rather than creating interference. For TDD use the same configured pattern in baseline and degraded samples. For a 7.2x path use section 12.9's observations and leave real timing disruptions to a separate hardware exercise. In all modes restore the known-good run and verify a fresh registration and interface-bound traffic.

7. **Simulated.** Run a **fresh-registration probe**, a scheduled test that starts a new subscriber session from an empty UE process and sends real packets through it. **UERANSIM** replaces the RF link with a local software protocol. Its simulated gNB still sends real **NGAP (NG Application Protocol)** over **SCTP (Stream Control Transmission Protocol)** to the live AMF on **N2**, the access signalling interface. A new single UE then authenticates, requests an IPv4 PDU session on `$DNN_INTERNET`, and sends three **ICMP (Internet Control Message Protocol)** echo requests through its **TUN** device, a virtual layer-three network interface. On **N3** the gNB carries those packets to the UPF using **GTP-U (GPRS Tunnelling Protocol, user plane)**. On **N6** the UPF forwards them to the data network. The default target is `$LAB_GW`, beyond the UPF. A successful ping to `$INTERNET_GW` alone can terminate on the UPF itself, before N6 forwarding. The test does not depend on a public ping target. Confirm that the chosen target answers from the subscriber network and observes the intended return route or source translation.

   A component can accept scrapes, a gNB can remain associated and old subscriber flows can keep working even when every new registration fails. This probe opens fresh state and includes traffic in its definition of success. It sends normal de-registration to release that state before stopping both processes. A longer-running Kubernetes Deployment keeps a scrape endpoint available between runs. Prometheus pulls from it without an extra Pushgateway process, job credentials or explicit deletion of pushed samples. One worker and one unprivileged metrics container share a result file in the pod's `emptyDir`. The worker replaces it atomically after cleanup so the exporter reads one complete result, with the previous last-success timestamp retained if the latest run failed. Because the result stays with the pod, a replacement pod starts with no local result. Section 12.6 checks recent Prometheus history across replacements.

   ![Figure 12-3: Fresh-registration probe from simulator to data network and alert](images/diagrams/ch12-registration-probe.svg)

   *Figure 12-3: The short-lived UERANSIM gNB and UE share a pod. Subscriber traffic crosses N3 and N6. The persistent exporter reports the last completed result to the selected Prometheus.*

   Before enabling a job, repeat Chapter 3 sections 3.7.3–3.7.5 in a quiet window and clear that acceptance deployment. Announce the first probe, its schedule and its reserved identity to all operators. With section 12.3's Prometheus, run `max(ran_ue)` and `max(gnb)` and check active IMS calls and attached UEs with the site owners. An empty series means unavailable evidence. A zero is one observation at one scrape and can coexist with idle subscribers. Proceed only after the human operator has checked the actual activity and agreed to one extra association and registration. Use the existing core PLMN for UERANSIM, `$UERANSIM_MCC/$UERANSIM_MNC`, and the Internet-only subscription shape from Chapter 3. Keep the handset PLMN and the AMF's configured identities and order as they were.

   Prepare offline. **MSIN (Mobile Subscription Identification Number)** is the trailing subscriber-number field of the permanent subscriber identity, the **IMSI (International Mobile Subscriber Identity)**. The default probe MSIN is `$UERANSIM_MSIN` plus one, padded back to ten digits. The default gNB ID is `$RFSIM_GNB_ID + 0x100`. Review both against the lab's allocations, including other simulated and physical sites. The two defaults separate the probe from the book's known Chapter 3 and Chapter 4 identities. The numeric defaults do not reserve identifiers in another site's inventory. Set the override in `~/lab.env` if your inventory already uses either one.

   ```bash
   # on the core server; offline rendering with the vendored chart and local Helm
   source ~/lab.env
   : "${CH12_PROBE_MSIN:=}"
   : "${CH12_PROBE_GNB_ID:=}"
   : "${CH12_PROBE_PERIOD_MINUTES:=15}"
   : "${CH12_PROBE_TARGET:=$LAB_GW}"
   export CH12_PROBE_MSIN CH12_PROBE_GNB_ID CH12_PROBE_PERIOD_MINUTES CH12_PROBE_TARGET
   python3 "$KIT/book/tools/ch12-registration-probe.py" --selftest &&
   sh -n "$KIT/book/tools/ch12-registration-probe-worker.sh" &&
   python3 "$KIT/book/tools/ch12-registration-probe.py" --dry-run "$HOME/ch12-registration"
   ```

   You should see, with the book defaults:

   ```text
   PASS: probe selftest (stage, freshness, duration and stopped workload)
   PASS: rendered stopped Deployment and one-shot Job; gNB UERANSIM-gnb-999-70-3855, period 900s; no cluster contacted
   ```

   `--selftest` checks the result reader, every failure stage, last-success preservation and the stopped workload shape. The shell syntax check is silent on success. `--dry-run` uses Chapter 3's `ch03-ueransim-prepare.py` and `ch03-ueransim-post-render.py` in a temporary home directory. In the latter, search for the replacement list containing `(gid << 8) | (cid & 255)` and `('idLength', '28')`. It puts the 28-bit gNB ID in the upper bits of the 36-bit cell identity and keeps an eight-bit cell suffix. The probe asks the helper for the next rfsim cell suffix and supplies its distinct gNB ID. In UERANSIM v3.2.6, `src/gnb.cpp`, the gNB name starts with `"UERANSIM-gnb-"` and ends in `std::to_string(result->getGnbId())`. The value printed by the renderer is the name that `src/gnb/ngap/interface.cpp` puts in `RANNodeName`. The Deployment's Kubernetes name serves a different purpose.

   The renderer extracts only the chart's gNB/UE configuration and the pinned `docker.io/gradiant/ueransim:3.2.6` image from the rendered resources. It keeps the chapter's single IPv4 session, the slice, the AMF endpoint and the book's public test keys. The Chapter 3 helper currently requires `DNN_INTERNET=internet`. It builds an insert-only Mongo document for this IMSI, without a phone number or IMS profile. The prepared scripts can check and remove only the record they own. Review them privately. The renderer accepts the book's public test key pair, with no real SIM or IMS secret needed. The prepared directory is private and also contains key-bearing Kubernetes Secret input. Keep it out of Git, logs, screenshots and shared manifests. A Kubernetes **Secret** holds sensitive data for authorised consumers. Review the generated object names without printing their contents.

   The two local radio-link addresses in the chart become loopback. The other two gNB bind addresses, on N2 and N3, are replaced by the pod IPv4 address. N2 goes to `$AMF_N2_IP:38412`. N3 returns to the pod address, so verify the UPF can route back to the pod network in the selected placement. The worker uses the chart's privileged UE model because it creates a TUN device and routes. The privilege belongs only to the UERANSIM container. The pod runs without host networking or a Kubernetes API token. The Python 3.12 metrics container, from the same base image used by the kit's path prober, runs as an unprivileged user. `imagePullPolicy: Never` makes either missing image fail locally. Ensure both are staged on candidate nodes using the Chapter 2/11 image procedure.

   > **Not verified in our lab:** Check the staged image for `nr-gnb`, `nr-ue`, `nr-cli`, `timeout -k`, `ip` and interface-bound ping. Confirm TUN access on the actual container runtime.

   The worker's key lines in `book/tools/ch12-registration-probe-worker.sh` are:

   ```sh
   timeout -k 1 43 nr-gnb -c gnb.yaml > gnb.log 2>&1 &
   timeout -k 1 33 nr-ue -c /inputs/ue.yaml > ue.log 2>&1 &
   timeout 5 ping -n -I uesimtun0 -c 3 -W 1 "$PROBE_TARGET" > ping.log 2>&1 || return 1
   timeout 2 nr-cli "$PROBE_SUPI" --exec 'deregister normal' > deregister.log 2>&1 &&
       wait_for 'De-registration is successful' ue.log "$ue" "$((start + 40))"
   ```

   The actual script starts the UE only after NG Setup, and ping only after registration, a PDU session accept, and the tunnel-up log. The four negative stages are `ng_setup`, `registration`, `pdu_session` and `traffic`. `-n` prevents name lookups, `-I uesimtun0` binds the test to subscriber traffic, `-c 3` sends three requests and `-W 1` waits a second for a reply. The worker also requires all three replies in ping's summary. The two process limits use seconds and include a one-second forced-stop backstop. The stage deadlines measured from launch are 10 s for NG Setup, 22 s for registration and 29 s for a usable tunnel. The remaining time is for the pings and de-registration. The CLI command is defined in UERANSIM `src/lib/app/cli_cmd.cpp`. The acknowledgement is logged by `src/ue/nas/mm/dereg.cpp`. The other success fragments come from `src/gnb/ngap/interface.cpp`, `src/ue/nas/mm/register.cpp`, `src/ue/nas/sm/establishment.cpp` and `src/ue/app/task.cpp`. A cleanup failure after otherwise successful traffic yields stage `registration`. An earlier failed stage stays visible even if its cleanup is incomplete. The processes are still stopped in both cases. Raw logs in the pod are private. The normal Kubernetes log only reports the bounded result.

   Validate and create the stopped Deployment and Service. Then insert exactly one new subscriber. Each command must succeed before you continue:

   ```bash
   # on the core server; after operator approval and identity review
   kubectl create --dry-run=server -f "$HOME/ch12-registration/deployment.yml" -o name &&
   kubectl create -f "$HOME/ch12-registration/deployment.yml" -o name &&
   kubectl -n open5gs exec -i deploy/open5gs-mongodb -c mongodb -- \
     mongosh --quiet open5gs < "$HOME/ch12-registration/subscriber-add.js" &&
   kubectl -n open5gs exec -i deploy/open5gs-mongodb -c mongodb -- \
     mongosh --quiet open5gs < "$HOME/ch12-registration/subscriber-check.js"
   ```

   You should see:

   ```text
   configmap/netlabs5g-registration-probe
   secret/netlabs5g-registration-probe
   deployment.apps/netlabs5g-registration-probe
   service/netlabs5g-registration-probe
   PASS: one owned acceptance subscriber inserted
   PASS: one owned acceptance subscriber present
   ```

   The four object names appear for validation and creation. The Deployment specifies zero replicas. If the subscriber already exists, stop and resolve the collision. Never reset an existing subscriber's sequence counter to make this test pass. The probe and the old Chapter 3 acceptance subscriber have different identities.

   Apply and verify the probe-inclusive counting rules from section 12.6 before allowing even a one-shot connection. **UTC (Coordinated Universal Time)** is the common clock used for the slot. The worker opens a run only in the first three seconds of an aligned period, limits its modem processes to about 45 seconds from launch under normal scheduling, and retains the last-used slot in the pod to avoid starting twice on a container restart. At the default 15 minutes the slots begin at :00, :15, :30 and :45 on a synchronised clock. The one-shot Job waits for the same slot, so arrange a test window that includes one. Verify clock sync on the worker node and evaluator. This Job and the Deployment use the same reserved identity. Only one can be active. The Job uses `restartPolicy: Never`, zero retries and a deadline of one period plus 180 seconds to cover scheduling and cleanup. Keep the Deployment at zero and wait for any prior probe pod to terminate before creating the one-shot Job.

   ```bash
   # on the core server; leave the periodic Deployment at zero
   kubectl -n monitoring get deploy netlabs5g-registration-probe -o jsonpath='{.spec.replicas}{"\n"}'
   kubectl -n monitoring get pods -l app=netlabs5g-registration-probe
   kubectl create --dry-run=server -f "$HOME/ch12-registration/once.yml" -o name &&
   kubectl create -f "$HOME/ch12-registration/once.yml" -o name &&
   kubectl -n monitoring logs -f job/netlabs5g-registration-probe-once --pod-running-timeout=180s
   ```

   You should see `0` for desired replicas, no Deployment pods, then the Job name twice. For the run itself, expect these script-generated lines, with the measured number of seconds appended:

   ```text
   Probe de-registration acknowledged
   Probe result: success=1 stage=ok duration_seconds=
   ```

   Require a completed Job and no remaining probe gNB association. The Job doesn't expose a Service. Read and retain its result before enabling the periodic endpoint. A fail result reports its first failed phase, and this Job exits unsuccessfully. Locate the finished pod's status and retain its sanitised output before deleting the Job. Use the same Job definition for a later manual run only after the old Job and all periodic pods have ended.

   > **Not verified in our lab:** Complete one manual and one scheduled probe run with three N6 echo replies each and the AMF count returning to baseline after each run.

   ```bash
   # on the core server; after the acknowledged, successful one-shot
   kubectl -n monitoring wait --for=condition=complete job/netlabs5g-registration-probe-once --timeout=30s &&
   kubectl -n monitoring delete job netlabs5g-registration-probe-once --wait=true &&
   kubectl -n monitoring scale deploy/netlabs5g-registration-probe --replicas=1 &&
   kubectl -n monitoring rollout status deploy/netlabs5g-registration-probe --timeout=180s
   ```

   You should see `condition met`, the Job deletion, a scaled Deployment and a successful rollout. In an experiment, suspend the automatic join using one command:

   ```bash
   # on the core server; suspend until the operator explicitly resumes it
   kubectl -n monitoring scale deploy/netlabs5g-registration-probe --replicas=0
   ```

   Wait for the pod to disappear before starting a conflicting experiment. The Prometheus alert expressions recognise desired replicas of zero using kube-state-metrics. A lost target with a desired replica remains a fault. An explicitly suspended probe provides no current registration evidence. Resume with `--replicas=1` once the operator approves. Keep only one replica, including during an update. `strategy: Recreate` makes Kubernetes remove the old deployment pod before replacing it during a rollout. Use the same period in the worker and in both evaluator rule renderings. The renderer accepts whole periods from 2 to 55 minutes. This leaves clean scrape time between slots and keeps the longest freshness window within the light evaluator's two-hour retention. To change it, suspend the probe, stop any one-shot Job, re-render workload and rules for the new period and confirm the active rule before resuming. Keep the default period for the book fixture.

   To see the exporter directly, leave the following forward running in one workstation terminal. It connects to the internal Service through Kubernetes and listens on workstation loopback only:

   ```bash
   # on your workstation; after the periodic pod is Ready
   kubectl -n monitoring port-forward svc/netlabs5g-registration-probe 9588:9588
   ```

   You should see `Forwarding from 127.0.0.1:9588 -> 9588`. With another workstation terminal, read the numeric result after the next slot has finished:

   ```bash
   # on your workstation; use the existing loopback forward
   curl -fsS http://127.0.0.1:9588/metrics | awk '/^netlabs5g_probe_/'
   ```

   You should see three samples on a passing run:

   ```text
   netlabs5g_probe_registration_success{stage="ok"} 1
   netlabs5g_probe_last_success_timestamp_seconds
   netlabs5g_probe_duration_seconds
   ```

   The second sample includes a positive **Unix timestamp**, seconds since the epoch. The third includes elapsed seconds, from launch through cleanup. Compare timestamp age using `time() - netlabs5g_probe_last_success_timestamp_seconds` in Prometheus. Require a fresh success observed through the evaluator, not merely a target `UP`, before accepting the scheduled deployment. Before the first run the exporter reports `stage="waiting"` and zero timestamp. After failure `success=0` and the stage changes without advancing last success. A sudden exporter restart can return `waiting` until the next slot. A past success or an exporter scrape is insufficient evidence that a new registration just passed.

8. **Cabled / conducted.** Leave the automated check as the core-only control. There is no cabled setting for it. For the radio path repeat step 2 above with the two protected coax paths, or the closed RF shield box for a phone, and the power-budget arithmetic in Table 12-1's accompanying text and section 6.13.2. Use the explicit cabled gains only after calibration. Start from your selected band, then compare n1 FDD's separate paths with n78 TDD's timed UL/DL on a shared carrier. For a 7.2x O-RU also check the S-plane lock and C/U-plane counters in sections 6.16 and 12.9. The core-only gauge and the conducted measurements answer separate questions.

9. **Over the air.** Use step 3 above and Table 12-1's hardware command with the authorised OTA gains, antennas and the Chapter 5 survey. Check the actual selected band and duplex pattern before comparing access and packet delay. Use sections 6.15–6.16 to check radio reach and O-RU timing, and retain section 12.9's independent evidence for 7.2x. The probe stays simulated in this mode too. A passing probe while OTA registration fails shifts attention towards the selected cell, its access path and subscriber profile. It does not exercise the authorised band, FDD's paired carriers or TDD's switch timing.

**Check.** Keep a timestamped record with idle, active, degraded and recovered windows, and the first changed metric in each. Require `gnb` to track authorised associations, the intended session and UPF traffic to agree, and RAN metrics to match their mode's semantics. Allow for scrape and rule windows. Evaluate current gauges separately from historical panels. For the probe separately require an acknowledged one-shot de-registration, process exit, the AMF baseline restored by the first clean scrape and a fresh scheduled success on the chosen evaluator.

**If it goes wrong.** Test server works before UE attach → the host LAN path influenced the trial. A high MAC rate with low delivered rate → compare retransmissions, captures and core/tunnel traffic. Missing IMS handset location in the software run → use the actual session series, then test the radio-free IMS client separately. Chapter 9 identifies its current evidence limits.

Probe stays `waiting` → check the UTC slot, desired replicas, image and pod events before interpreting the service. `ng_setup` → check the AMF address, SCTP and the Chapter 3 test PLMN. `registration` → check the reserved owned subscriber, public test credentials, slice and de-registration acknowledgement. A repeat registration after a temporary identity assignment warrants the Chapter 3 secondary-PLMN check. `pdu_session` → check `$DNN_INTERNET`, SMF and N4, then the TUN device. `traffic` → follow the UE tunnel, N3 return to the pod IP, UPF N6 route and target's echo policy. A host ping checks a different path. Probe association outlasts the 75-second fence → scale to zero and retain the AMF evidence before starting it again.

> **With an AI agent.** Give it the sanitised command hint, query definitions, mode and four bounded observation windows. Read-only.
>
> ```text
> Locate the first changed series in each interval and show the raw samples. Separate
> empty data, a measured zero, a threshold crossing, and an actual recovered session.
> ```
>
> Start and stop tests yourself and inspect the active bind and the test subscriber privately.

## 12.6 Test every alert and follow two messages

**What we are doing.** A rule evaluates an expression regularly. It is **pending** during its `for` hold and **firing** when the condition remains true long enough. **Resolved** means the previously active condition cleared. A **webhook** is an HTTP request sent to another service when an event occurs. **Inhibition** suppresses matched downstream notifications during another alert. A **silence** temporarily mutes notifications selected by its labels.

**Why.** A short independent failure need not page an admin. Conversely, absence of a metric can prevent a comparison with zero from firing. We test the exact expressions, then the actual dispatch path. Use synthetic time series for failures that would interrupt infrastructure or require real radios.

**Before you start.** Use an isolated monitoring instance and controlled recipients for a sending drill. Keep the rule version, active Prometheus role and alert history. Open Grafana, Prometheus and Alertmanager with section 12.3.

**Steps.**

1. Read the rules. Durations missing below mean the rule has no additional hold. **Ready** is Kubernetes' reported ability of a node or pod to serve. **SIP OPTIONS** asks an IMS endpoint for a signalling reply. **WireGuard handshake age** is calculated from the last successful exchange with the peer. The firing inputs below double as a fault injection specification for a software-only drill. The fixture generator supplies each input locally and tests the deployed expressions, including the protected AMF counts when the probe is enabled.

   Table 12-4: Full Prometheus alerts in `alerts.yml`, `campus_host.yml`, the on-premises profile overlay, and the optional Chapter 12 rule groups.
   | Alert | Firing input and hold | Operator action |
   |---|---|---|
   | StationBuildMismatch | Physical process up and bundle release differs from pin, 5 min | Compare `BUILD_INFO` and the reviewed bundle pin. Upgrade in a window. |
   | SiteUnreachable | Non-mobile site backhaul gauge 0, 3 min | Check power, hub-to-site route, peer and console. An absent peer series differs from 0. |
   | CellOffAir | Reachable non-mobile site and physical gauge 0, 5 min | Check launcher and planned maintenance. Simulation alone deliberately leaves the physical gauge at 0. |
   | CellNotAtAMF | Physical process up and NG gauge 0, 3 min | Check SCTP and AMF count, then recover association using section 12.8. |
   | SchedulerStalled | Physical process up, scheduler gauge 0, 2 min | Check log timestamps, log selection and actual frame progress. Use section 12.9. |
   | E2NodeDown | Physical process up and an E2 series at 0 for its site, 10 min | Check registry mapping, SCTP 36421, RIC and agent. A missing series can prevent firing. |
   | GnbRestarted | Positive change in watchdog restart gauge over 10 min | Compare adjacent logs. Identify the reason before treating the restart as a fix. |
   | GnbLogFlood | Site exporter reads more than 1,000,000 log bytes/s over 2 min, held 1 min | Preserve a bounded tail and disk statistics, then check repeated lines and the patch. The watchdog can recover before this fires. |
   | SiteRebooted | Boot-time value changes within 10 min | Correlate host journal, planned actions and power. |
   | SiteDiskLow | Site root free bytes below 5 × 10⁹, 10 min | Check capture sizes and retention. Archive incident evidence before pruning. |
   | SiteCpuThrottled | Physical modem up and average clock below 1,000 MHz, 5 min | Check charger, temperature and clock, then correlate missed deadlines. |
   | RadioOverruns | RX error count grows above 0.5/s over 5 min, held 10 min | Check SDR driver, sample rate, USB bus or the O-RU fronthaul and timing. For TDD isolate switching. |
   | SiteLogShippingFailing | Log sender gauge 0 at a non-mobile site, 15 min | Check Loki path, push error and readiness. Preserve local evidence. |
   | TunnelOnTcpFallback | Live physical cell and TCP transport 1, 30 min | Check upstream UDP and observe normal fallback/recovery. |
   | TunnelFallbackNotReady | Fallback installed, readiness 0, physical cell up, 30 min | Inspect fallback status, approved SSH route and relay service. |
   | TunnelFallbackStopped | Installed seen in last day, now 0 with physical cell up, 15 min | Check stale state file, service log and deliberate disablement. |
   | PathLatencyHigh | Site tunnel p95 >150 ms, 10 min | Compare raw probes, both directions, link load and fallback state. |
   | PathLossHigh | Site tunnel or hub-to-site loss >5%, 10 min | Compare actual user packets; locate the first dropping segment. |
   | CoreInternetDown | Maximum of all extant UPF N6 path-up gauges is 0, 3 min | Check UPF routes/firewall and the data-network test endpoints. Separate intentional offline operation. |
   | ImsNotAnswering | A SIP OPTIONS target has no answering probe, 3 min | Check that specific CSCF and routing. An error reply still demonstrates a reachable SIP process. |
   | RemoteWorkerDown (NotReady) | Enrolled compute node lacks a matching Ready=true sample, 10 min | Check node and mesh from the surviving control plane. |
   | RemoteWorkerDown (WireGuard) | Positive handshake stamp is at least 600 s old, no further hold | Check peer/path while keeping node readiness evidence. |
   | RemoteWorkerDown (PeerMissing) | Expected handshake series explicitly 0, 10 min | Check peer enrolment and present tunnel status. |
   | CoreNodeCpuOutsideKubernetes | Host busy time less actual container CPU still exceeds three cores, 30 min | Inspect host workload privately. Join host `instance` through `node_uname_info` before subtracting cAdvisor by `node`. |
   | CoreFunctionDown | Available below desired Deployment replicas in open5gs/ims, 2 min | Read events, placement, state and dependency gates. A Deployment intentionally scaled to zero does not satisfy this comparison. |
   | AiFunctionDown | Explicitly excluded optional application deployments have fewer replicas than desired, 2 min | Review that optional workload separately. The phone-critical rules stay independent. |
   | CorePodRestarting | Container restart counter increases in a core namespace within 15 min | Read prior container log and termination reason. |
   | NoGnbAtAmf | `max(gnb)==0` or the outside-slot count is zero with the probe overlay, 15 min | Confirm it has a sample. Look for planned stop or a failed N2 gate. |
   | RegistrationFailures | More than five initial failures in 15 min | Count attempts/retries by private test identity and read the reject category. |
   | CoreNodeDiskLow | Root filesystem available/size below 0.10, 10 min | Check actual root/PV use, logs and retention. |
   | MonitoringTargetDown | Scrape of a listed hub, Ops, SMS, path, NF, log, alert or RIC job reads 0, 5 min | Read Targets' last error. Discovery removal is a distinct fault. |
   | RicRestarting | More than two restarts of a RIC/exporter container in 15 min | Check previous log and E2 re-association. |
   | BackupMissing | CronJob absent, or success/creation timestamp older than 26 h, 5 min | Check Job/init state, schedule, source changes and destination. |
   | BackupMirrorStale | Enabled site mirror lacks verified eligible copy within 50 h, 5 min | Check token file permissions, mirror connectivity, disk and hash. The expression prefers a positive last-success over enabled time. |
   | CampusIpConflict | Host conflict gauge 1, no effective hold | Check the interface and IP ownership from console. Retain the expected address owner. |
   | CampusUdpEgressDegraded | Egress/guard reports failure or its timestamp is over 90 s old, 1 min | Compare guard freshness and approved outbound UDP path. |
   | CampusCloudLinkDown | The on-premises overlay link handshake is 0 or over 180 s old, 3 min | Check the front-door backup peer. In the Alertmanager overlay for the on-premises profile this goes to the infrastructure-only receiver. |
   | CloudBackupUnavailable | The on-premises overlay’s cloud-host exporter or hub scrape is down, 5 min | Inspect the backup/front-door route. The on-premises profile uses the same separate receiver. |
   | LonghornVolumeDegraded | Robustness 2 for 10 min, warning | Identify the affected claim and its remaining healthy copy. Check node/disk state, scheduling eligibility and rebuild progress. |
   | LonghornVolumeFaulted | Robustness 3 for 1 min, critical | Check service availability and data safety. Follow Chapter 11 recovery with the operator. |
   | LonghornScrapeUnavailable | Any manager scrape fails, no target exists, or fewer targets are visible than the manager DaemonSet expects, for 2 min | Check per-manager Targets, DNS, endpoints and kube-state-metrics. |
   | RegistrationProbeScrapeUnavailable | Probe scrape absent or down for 2 min, while not explicitly scaled to zero | Check worker/image status, Service endpoints and metrics container. |
   | FreshRegistrationFailing | No passing registration and traffic result for 35 min with the default 15-minute cadence | Read the failure stage and work the first failing boundary in 12.5. |

   Table 12-5: Distributed prometheus-light critical alerts.
   | Alert | Firing input and hold | Operator action |
   |---|---|---|
   | CriticalTargetDown | Any configured `up==0`, 45 s. With the Chapter 12 overlay the new jobs have their own scrape alerts. | Inspect expected scrape and the critical Service endpoints. |
   | CriticalStateUnavailable | Ops Mongo or PyHSS gauge 0, 45 s | Check each selected store and path without writing subscriber data. |
   | CoreNGUnavailable | AMF gNB count 0 or absent on the light AMF job, 2 min. The probe overlay uses the outside-slot count for the zero branch. | Distinguish failed scrape from loss of association. Check N2 and actual attachments. |
   | CriticalDeploymentUnavailable | Available count <1 for a listed core/IMS/Ops/Alertmanager deployment, 45 s | Check placement, pod events, dependencies and recovery state. Unlike the full rule this does not compare desired state. |
   | CriticalStatefulSetUnavailable | Open5GS stateful workload has <1 ready replica, 45 s | Check database health, PVC attachment, cluster quorum and placement. A **StatefulSet** associates pods with stable identities/storage. |
   | ClusterMemberDown | Node Ready=true condition gauge 0, 45 s | Follow Chapter 11's membership and failover gate. |

2. Rehearse every firing input without starting a modem. **promtool** is Prometheus' configuration/rule test program. Use the same release as the deployment, from the pinned binary or image. Both manifests pin `prom/prometheus:v3.15.0`. The generator puts each condition in an independent test, asserts a firing series, and includes a mobile-site exclusion and the ageing CronJob branch. It reads rule sources and emits only local files. It uses the rules rendered for the on-premises profile to include two overlay alerts, irrespective of your normal cluster profile. It injects the two derived path-series inputs directly. Use the existing `budget_test.yml` separately to check recording rules.

   ```bash
   # on your workstation; offline evaluation, with promtool on PATH
   python3 "$KIT/book/tools/ch12-alert-fixtures.py" "$HOME/ch12-alert-rules"
   cd "$HOME/ch12-alert-rules"
   promtool test rules full.test.yml light.test.yml ch12-longhorn-rules_test.yml
   # on your workstation; existing recording and rule fixtures
   cd "$KIT/cloud/monitoring/rules"
   promtool test rules budget_test.yml alerts_test.yml
   ```

   If `promtool` is not installed, run the same tests from the pinned image instead. Docker mounts the fixture directory read-only and runs promtool as your own user:

   ```bash
   # on your workstation; same tests, promtool from the pinned image
   cd "$HOME/ch12-alert-rules"
   docker run --rm -u "$(id -u)" -v "$PWD:/w:ro" -w /w \
     --entrypoint promtool prom/prometheus:v3.15.0 \
     test rules full.test.yml light.test.yml ch12-longhorn-rules_test.yml
   ```

   You should see `full: 42 cases` and `light: 9 cases` from generation. The generator copies the standalone Longhorn/probe fixture and applies the protected gNB expressions to the generated full/light packs. Require `SUCCESS` for each tested file. The generator's essential expression is `count(ALERTS{...}) or vector(0)`. It evaluates after each selected window and retains `reason` for the three RemoteWorkerDown cases. One fixture is longer than two days of synthetic time. It finishes without waiting two days. A successful rule unit test establishes the evaluation, not an Alertmanager webhook or physical fault. The five kit fixtures passed with promtool v3.15.0. The new tests cover protected gNB counts, both Longhorn severity levels, scrape disappearance, the freshness threshold, changing failure stages and recovery. With the pinned tool the kit fixtures (`alerts_test.yml`, `budget_test.yml`, `campus_host_test.yml`, `host_cpu_test.yml`, `remote_worker_test.yml`) print `SUCCESS`. The freshness alert uses twice the configured period plus five minutes. At the default cadence that is 2 × 15 + 5 = 35 minutes. It compares `time()` with the most recent success timestamp available in that window, using the historic scrape presence for a new job's grace period. Its annotation queries the current failed stage separately, so a move from registration to PDU failure does not reset freshness. The scrape alert covers a job that cannot deliver a result. The fixture exercises the book defaults.

3. Check the actual notification path. The Alertmanager manifest's key lines are:

   ```yaml
   group_by: [alertname, site]
   group_wait: 30s
   group_interval: 5m
   repeat_interval: 12h
   ```

   These mean wait after the first event to group it, wait again before updates for that group, and repeat still-firing groups after 12 hours. The receiver submits at most 20 alerts per payload, `send_resolved: true`, to `http://netlabs5g-ops.monitoring.svc:8080/api/alertmanager` with a bearer token read from the mounted Secret. A **bearer token** authorises whoever presents the secret value. Ops checks it, stores alert records, and with configured recipients inserts a job of kind `alert`, target `lines:` plus those numbers. SMSC consumes that job. A `SiteUnreachable` can inhibit listed site alerts for the same site; `CoreFunctionDown` inhibits several dependent symptoms. An alert may therefore be firing in Prometheus and legitimately absent from received SMS. A warning in the rules can still notify in the full stack: the default receiver has no severity filter. Alertmanager's storage uses `emptyDir`; after its pod restarts, re-check silences and notification state.

   Open **Messages** at `http://$OPS_IP/messages` on the lab LAN, or `http://127.0.0.1:8089/messages` through the section 12.3 forward. In **Alert SMS (from Prometheus / Alertmanager)** enter only the approved test line in **Send alerts to (MSISDNs, comma-separated)**, for example `$SIM1_MSISDN` (`100101`) if reserved for this test. In **Sender name (up to 11 letters/digits)** enter the agreed sender, such as the default `netLabsOps`. **Save** stores the settings. **Save and send a test alert** stores them and queues a test message. Check the banner for `Test alert queued to` followed by the intended number, then verify the job and delivery separately.

   - **Simulated:** with the core isolated, first make a real test PDU session per section 12.5. Use **Save and send a test alert** in Ops. This bypasses Prometheus and Alertmanager. Next stop the last simulation gNB, wait 15 minutes plus evaluation/group delay for `NoGnbAtAmf`, or 2 minutes plus those delays for light's `CoreNGUnavailable`. Look at firing state, webhook/API status and the pending job. Restart the simulated cell, verify the recovered series and require the resolved `OK again:` job after grouping. If the SMS recipient used the affected cell, availability may only return after recovery. Plain OAI UE and UERANSIM are data-path tools. For a fully radio-free handset-equivalent receipt you need Chapter 9 section 9.9's qualified IMS client that negotiates IMS authentication and handles binary SMS and its relay acknowledgement. The book has no verified such client setup. Read queue/job state without RF and record the delivery gap if that client is unavailable.
   - **Conducted:** keep the approved test receiver registered in its closed fixture. Repeat the test-send and controlled firing/resolved sequence with the corresponding start/stop procedure or a separate isolated delivery cell. Where attenuation is a chosen degradation, keep it within the approved margin and use fixture rules for physical failures.

     > **Not verified in our lab:** Confirm receipt of the test, firing and resolved messages on a registered handset in the protected fixture.
   - **OTA:** use an authorised cell, an agreed recipient and a planned stop for the same test. Keep the recipient able to register on recovery. Check the actual message and acknowledge delivery privately. FDD and TDD both use NG for this test; packet access timing and delay during reacquisition may differ. An O-RU resumes only after fronthaul lock and its packet counters pass.

   On the default LAN evaluator, the following reads its current firing or pending series without accessing alert-recipient data. On the distributed variant use the forwarded 9190 endpoint and query `CoreNGUnavailable` instead.

   ```bash
   # on your workstation, isolated live full-Prometheus test
   curl -fsSG "http://$PROMETHEUS_IP:9090/api/v1/query" \
     --data-urlencode 'query=ALERTS{alertname="NoGnbAtAmf"}' |
     python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["status"]=="success"; print([s["metric"]["alertstate"] for s in d["data"]["result"]])'
   ```

   You should see `[]` at baseline, `['pending']` during the hold, `['firing']` after the hold, and then `[]` once the next evaluation sees recovery. Alertmanager can send the notification later because of grouping. Use its UI and the job independently.

4. Add the storage and registration rule groups to exactly one evaluator. **Longhorn** is the replicated block-storage system from section 11.8. A **replica** is one full storage copy. A **rebuild** recreates a usable copy from a surviving copy. **Volume robustness** describes the copy/availability condition. **Volume state** describes the lifecycle condition, such as attached or detached. An attached volume can be degraded. In our lab a volume ran on one copy for about 15 hours and no replica alert fired. A successful database query can coexist with that loss of redundancy.

   The installer `cloud/storage/longhorn/manage.py` sets `VERSION = '1.7.2'` and stages a local Helm chart. The checked-in `storageclass.yaml` contains `numberOfReplicas: '2'`, tagged storage selectors and `reclaimPolicy: Retain`. The class `netlabs-replicated` is the one used for the migrated Open5GS MongoDB and PyHSS data in the [Chapter 11 storage procedure](11-multi-site-and-high-availability.md). The kit's `values.yaml` uses these lines:

   ```yaml
   concurrentReplicaRebuildPerNodeLimit: 2
   replicaReplenishmentWaitInterval: 60
   ```

   The first line limits concurrent rebuilds on a node. The second is the interval, in seconds, before replenishing a failed replica under the configured policy. Brief degradation while a restarted node reappears and its copy rebuilds is expected. Ten minutes leaves space for that normal transition. A volume still degraded after that hold needs investigation. The hold neither measures rebuild progress nor promises every legitimate rebuild will finish within ten minutes. Faulted means availability is at risk now, so the rule holds for only one minute.

   The Longhorn manager backend Service exposes Prometheus metrics on TCP 9500 at `/metrics`. The v1.7.2 names and encoding used here are `longhorn_volume_robustness` (0 unknown, 1 healthy, 2 degraded, 3 faulted), `longhorn_volume_state`, `longhorn_node_status` and `longhorn_disk_status`. The state and node/disk series are diagnostic inputs and do not drive the volume alerts. [Longhorn 1.7.2 monitoring](https://longhorn.io/docs/1.7.2/monitoring/).

   > **Not verified in our lab:** Confirm the Service port and the metric names, labels and robustness values against the Longhorn 1.7.2 documentation and the running manager’s `/metrics` output.

   If you need to confirm the metric vocabulary before loading the rules, forward a backend port on your workstation. The sampled manager may only expose a subset of the attached volumes. Step 6 checks all discovered managers.

   ```bash
   # on your workstation; existing Longhorn backend, loopback only
   kubectl -n longhorn-system port-forward svc/longhorn-backend 9500:9500
   ```

   You should see `Forwarding from 127.0.0.1:9500 -> 9500`. In another terminal:

   ```bash
   # on your workstation; inspect help and type, without dumping private volume labels
   curl -fsS http://127.0.0.1:9500/metrics |
     awk '/^# (HELP|TYPE) longhorn_(volume_robustness|volume_state|node_status|disk_status) /'
   ```

   Require the expected names and gauge type for robustness, then cross-check a known attached volume against the Longhorn UI. If the names or encoding disagree, stop at the version gate and review the pinned metrics before loading the alert. Stop the forward after checking.

   A single service address can select a different manager on each request. We use a **headless Service**, with no shared virtual IP, for every backend manager. It copies the existing backend Service's pod selector and TCP 9500 target port. A DNS **SRV record** advertises each named service endpoint's host and port. Prometheus resolves `_metrics._tcp.ch12-longhorn-metrics.longhorn-system.svc.cluster.local.` in the book's `cluster.local` DNS domain and scrapes each answer directly. This works on the light evaluator without adding Kubernetes discovery privileges. Read the source Service first, then create and check the peer-specific discovery Service. Skip this block on a single-server installation without Longhorn and omit `--longhorn` in the render steps.

   ```bash
   # on the core server; read the pinned chart's Service and render a separate one
   set -o pipefail
   umask 077
   kubectl -n longhorn-system get svc longhorn-backend -o json |
     python3 "$KIT/book/tools/ch12-longhorn-monitoring.py" --service > "$HOME/ch12-longhorn-service.json" &&
   kubectl apply --dry-run=server -f "$HOME/ch12-longhorn-service.json" -o name &&
   kubectl apply -f "$HOME/ch12-longhorn-service.json" -o name &&
   kubectl -n longhorn-system get endpointslices \
     -l kubernetes.io/service-name=ch12-longhorn-metrics
   ```

   You should see `service/ch12-longhorn-metrics` twice and endpoint records for each ready storage manager. Compare the count to the desired manager DaemonSet count. Do not switch to one load-balanced endpoint to hide partial discovery.

   **New LAN stage.** In the section 12.2 staging command, after the reviewed registry argument add `--longhorn --probe` for both options. These are independent explicit choices. Omit `--probe` until the scheduled probe has been commissioned and the shared cadence is set, or use the option while the new probe Deployment has desired replicas zero. The stager writes the following changes inside the staging directory:

   - In `cloud/monitoring/manifests/10-prometheus.yaml`, under `scrape_configs:`, it adds `job_name: longhorn` and/or `job_name: registration-probe`. The first uses the per-manager SRV name above. The second has a single static target, `netlabs5g-registration-probe.monitoring.svc:9588`. Both read `/metrics`. The storage option adds `longhorn-system` to the kube-state-metrics namespace filter so Prometheus can compare discovered managers with the manager DaemonSet's desired pod count.
   - In `cloud/monitoring/rules/alerts.yml`, the probe option replaces `max(gnb)` in `NoGnbAtAmf` with the clean-sample expression in step 5. The 15-minute hold stays.
   - The deployer's `cm prometheus-rules` line takes the extra rules file after `campus_host.yml`. Its reload checksum and pod-side `cat` both include the same new file. The backup deployer also keeps the extra ConfigMap key. This prevents a staged backup reinstall from deleting the monitoring additions. The existing `rule_files: [/etc/prometheus/rules/*.yml]` glob loads the new file from the mounted ConfigMap. Review the staged diffs per section 12.2, then use that section's deployment command. Expect a successful reload and rule file parity.

   **Existing evaluator.** On an established LAN use the narrow update below. On Chapter 11 distributed placement, use the same sequence for `prometheus-light`, the evaluator that actually alerts, rather than applying the LAN stage. In the chooser below the label is from the kit manifest. If a different evaluator is selected than planned, stop. Keep that profile's original Prometheus and rule data in private files for recovery and save the exact new render. On a Longhorn-only install remove `--probe` from the render and create test data only for storage. On a probe-only install remove `--longhorn`. On an existing combined install the tool keeps an already enabled group. It recognises the original and previously rendered AMF expressions and fails if a custom expression needs review. The merge patches preserve unrelated ConfigMap keys. `resourceVersion` ensures an intervening write to a ConfigMap is reported as a conflict. If any apply fails, reread both objects and regenerate in a new private directory.

   ```bash
   # on the core server; source the same cadence as in 12.5 before rendering
   set -o pipefail
   umask 077
   CH12_EVALUATOR=prometheus
   CH12_LIGHT_FLAG=()
   kubectl -n monitoring get deploy -l app=prometheus-light -o name
   if [ "$(kubectl -n monitoring get deploy -l app=prometheus-light -o name)" = deployment.apps/prometheus-light ]; then
     CH12_EVALUATOR=prometheus-light
     CH12_LIGHT_FLAG=(--light)
   fi
   printf 'Evaluator: %s\n' "$CH12_EVALUATOR"
   kubectl -n monitoring get cm "$CH12_EVALUATOR-config" "$CH12_EVALUATOR-rules" -o json \
     > "$HOME/ch12-evaluator-before.json" &&
   python3 "$KIT/book/tools/ch12-longhorn-monitoring.py" --patch-dir "$HOME/ch12-evaluator-patches" \
     "${CH12_LIGHT_FLAG[@]}" --longhorn --probe < "$HOME/ch12-evaluator-before.json"
   ```

   You should see `Evaluator: prometheus` or `Evaluator: prometheus-light` as planned, followed by `PASS: two reviewable Prometheus merge patches`. In the config patch review `data.prometheus.yml`. In the rules patch review the new key `ch12-longhorn-rules.yml` and the AMF expression change in `alerts.yml` or `critical.yml` if enabling the probe. In light, under `CriticalTargetDown`, the overlay changes `expr: up == 0` to `expr: up{job!~"longhorn|registration-probe"} == 0`. The two new jobs use their own scrape alerts, including the probe suspension check. Then validate both patches before applying either:

   ```bash
   # on the core server; use the evaluator selected above
   (
     set -e
     for CH12_MAP in "$CH12_EVALUATOR-config" "$CH12_EVALUATOR-rules"; do
       kubectl -n monitoring patch cm "$CH12_MAP" --type=merge \
         --patch-file "$HOME/ch12-evaluator-patches/$CH12_MAP.json" --dry-run=server -o name
     done
     for CH12_MAP in "$CH12_EVALUATOR-config" "$CH12_EVALUATOR-rules"; do
       kubectl -n monitoring patch cm "$CH12_MAP" --type=merge \
         --patch-file "$HOME/ch12-evaluator-patches/$CH12_MAP.json" -o name
     done
   )
   ```

   You should see the two selected ConfigMap names for each pass. Wait for the mounted files to match before reloading. The next block uses `jq -j` to write each replacement as raw text, with no added newline. `cmp -s` compares those bytes with the corresponding file inside the deployment. This catches `kubectl apply` succeeding while the pod is still using an older projection. Allow a few minutes for the kubelet. Re-run the block if a comparison fails. Do not reload early.

   ```bash
   # on the core server; confirm the on-disk config and all changed rule files, then reload
   (
     set -e -o pipefail
     for CH12_MAP in "$CH12_EVALUATOR-config" "$CH12_EVALUATOR-rules"; do
       CH12_MOUNT="/etc/prometheus/${CH12_MAP##*-}"
       CH12_PATCH="$HOME/ch12-evaluator-patches/$CH12_MAP.json"
       for CH12_KEY in $(jq -r '.data | keys[]' "$CH12_PATCH"); do
         kubectl -n monitoring exec "deploy/$CH12_EVALUATOR" -- cat "$CH12_MOUNT/$CH12_KEY" |
           cmp -s - <(jq -j --arg key "$CH12_KEY" '.data[$key]' "$CH12_PATCH")
         printf 'PASS: mounted %s\n' "$CH12_KEY"
       done
     done
     kubectl -n monitoring exec "deploy/$CH12_EVALUATOR" -- \
       promtool check config /etc/prometheus/config/prometheus.yml
     kubectl -n monitoring exec "deploy/$CH12_EVALUATOR" -- \
       wget -q -O- --post-data= http://127.0.0.1:9090/-/reload
     kubectl -n monitoring exec "deploy/$CH12_EVALUATOR" -- \
       wget -q -O- http://127.0.0.1:9090/api/v1/status/runtimeinfo |
       jq -e '.data.reloadConfigSuccess'
   )
   ```

   You should see one `PASS: mounted` for every changed file, promtool's `SUCCESS`, and `true` for the reload. On distributed placement apply this overlay again after the kit redeploys its light ConfigMaps. On LAN use the option-enabled staged deployers for future monitoring or backup installation. Recheck the active rules after either operation. While the probe is enabled, a redeploy without the protected AMF count would reintroduce the masking problem.

5. Prove that a successful probe cannot conceal a real gNB outage. Open5GS adds the association to `gnb` and the UE context to `ran_ue`. Those two gauges describe all peers. The full `NoGnbAtAmf` and light `CoreNGUnavailable` are the two kit alert rules using either raw gauge. Neither rule can identify the gNB from the count. `CellNotAtAMF` and `CellOffAir` use the site exporter, so the in-cluster probe does not count as an enrolled site.

   We keep each association short and retain the existing alert holds, 15 minutes full and two minutes light. A short association could still reset an in-progress hold. To carry it through that blip, both evaluators use the latest clean AMF sample. Find `expr: max(gnb) == 0` under `NoGnbAtAmf` in `cloud/monitoring/rules/alerts.yml`. The default probe overlay changes it to:

   ```yaml
   expr: max(last_over_time((gnb unless (timestamp(gnb) % 900 < 75))[2m:5s])) == 0
   ```

   In `cloud/monitoring/distributed/light.yaml` the old expression uses `gnb{job="open5gs-amf"}`. The light patch uses the same selector in both sides of the `unless` and keeps `or absent(gnb{job="open5gs-amf"})`. This preserves its missing-input behaviour. The **subquery**, the square bracket expression with `2m:5s`, looks back two minutes at five-second resolution. `timestamp` here reads each raw sample's actual scrape time. Taking the remainder modulo the probe's 900-second period finds the phase of that scrape. `unless` drops samples from the first 75 seconds of every aligned period, which covers the run and an allowance for AMF cleanup and clock alignment. `last_over_time` carries the most recent remaining sample per source through that gap. `max` then combines the source counts as before. Both holds exceed the 75-second exclusion. A real outage or recovery that begins inside the slot is first observed after the exclusion. Confirm after each of the first few runs that the association returned to baseline by the first outside-slot scrape. If it did not, suspend the probe and check clocks, runtime, AMF cleanup and the actual rule period. Suspend it before changing the host clock or doing any unscheduled UERANSIM work with its identity.

   In the generated dashboards, **Network Overview**, **Core Network Functions** and **RAN Control (E2)** display `max(gnb)`. Overview and Core also display `max(ran_ue)`. Overview's **Cells not at the AMF** subtracts the raw AMF count from enrolled physical and emulated up gauges. The extra probe can briefly make that difference zero too. Use each site row and the protected count for outage decisions. For an outage-facing Grafana copy, open each gNB panel's edit view, replace `max(gnb)` with `max(last_over_time((gnb unless (timestamp(gnb) % 900 < 75))[2m:5s]))` (replace 900 with the configured seconds), and label it as the outside-slot count. In **Cells not at the AMF** replace only the `max(gnb)` term with that expression. Keep raw `ran_ue` as all AMF contexts, including the probe. The AMF can retain UE context state beyond the association, so use the per-site UE panel for physical activity. The monitoring audit's count comparison similarly reads `max(gnb)`; run it outside the excluded slot and check individual site associations. Saving an edited Grafana copy does not replace a provisioned dashboard on disk. Preserve the query in the operator's own dashboard if you use it regularly.

   The generated full and light fixtures inject a probe-only spike during an outage. At the next evaluations the protected series continues to see zero, the existing holds expire, and a second spike leaves the alarms firing. They also test a healthy gNB with the same spikes and a real association returning after outage. That proves the queries on synthetic samples. The light fixture also shows that the new jobs have their own alert path while core targets retain the catch-all. The first live probe window must separately verify the timing assumption in the actual AMF.

6. Inspect and safely exercise the new alerts. On the chosen evaluator open **Status → Targets** as in section 12.3. Use `http://$PROMETHEUS_IP:9090/targets` on the lab LAN or `http://127.0.0.1:9190/targets` through the light forward. Expand `longhorn` and `registration-probe` if enabled. Check that every expected manager and the enabled probe have **Health** `UP`. Each endpoint should end in `/metrics`, with a recent **Last Scrape** and an empty **Error** column. A suspended probe can show `DOWN` with zero desired replicas. During commissioning select the following queries individually. Use the relevant ones when only one add-on is enabled.

   ```text
   up{job=~"longhorn|registration-probe"}
   kube_daemonset_status_desired_number_scheduled{namespace="longhorn-system",daemonset="longhorn-manager"}
   longhorn_volume_robustness{job="longhorn"}
   longhorn_volume_state{job="longhorn"}
   netlabs5g_probe_registration_success{job="registration-probe"}
   time() - netlabs5g_probe_last_success_timestamp_seconds{job="registration-probe"}
   ALERTS{alertname=~"Longhorn.*|FreshRegistrationFailing|RegistrationProbeScrapeUnavailable"}
   ```

   You should see a value of 1 for each expected scrape, manager count equal to the desired DaemonSet count, healthy active volumes at robustness 1 and a recent `stage="ok"` probe result when scheduled. Require a matching series for each expected attached volume. No returned series, an unknown robustness value and a target that fails to export volume samples all need investigation. The missing-scrape rule does not interpret a missing individual volume as healthy. Between healthy drills the alert query has no firing series for these groups.

   - **Simulated.** Use the step 2 promtool tests for degraded, faulted, missing scrape, stale fresh-registration result, named failure stage, and recovery. No storage nodes, core sessions or radios are required. In a separately approved live core-only window, one UERANSIM test run from section 12.5 shows current traffic and leaves no gNB process running. To see the failure alert without touching a subscriber or core function, use a disposable probe release on an isolated acceptance core and set `$CH12_PROBE_TARGET` to a reviewed non-answering address beyond its N6. Retain the same peer ID allocation and observe `traffic`, unchanged last success, then the overdue alert. Restore the good target and require the next slot to clear it. Prefer the fixture on a shared core.
   - **Cabled / conducted.** A Longhorn rehearsal is the same storage operation with any lab radios idle. If you also need to observe a concurrent test session, use the isolated and protected section 12.5 conducted drill, its stated power arithmetic and independent timing gate. The automated probe supplies no measurement of the coax, shield box, RF path or O-RU.
   - **Over the air.** The same storage and core checks apply. Do the storage-only drill with no transmission required. Only add a concurrent authorised test session after agreeing the extra load and checking Chapter 5 and section 12.5. For FDD n1 and TDD n78, the storage rule is identical. The measured delays of a concurrent radio test can differ with the band and UL/DL pattern. For 7.2x use the timing and packet views in sections 6.16 and 12.9.

   For the live storage drill use only a mounted disposable volume on two clearly identified data nodes during an agreed window. Arrange a scratch-only Longhorn disk on each node and a scratch StorageClass with two copies on those disks. Confirm the two disks have no production replica and their selectors exclude other volumes. Run the Chapter 11 disposable attach/rebuild check before fault injection. A Kubernetes **cordon** marks a node unschedulable for new pods. Cordon alone does not stop an existing Longhorn replica. Do not drain, power off or stop a shared manager or instance manager to exercise one alert. Use Longhorn's per-disk scheduling switch on one scratch-only disk and the per-replica removal control for this test volume. That stops one selected copy and temporarily prevents it from being rebuilt on that disk. Do not enable eviction. If there is no isolated pair of scratch disks, use the fixture or move this drill to a disposable cluster.

   Tag only those two scratch disks `ch12-scratch` with the Longhorn Node view from section 11.9. Keep their existing tags. In `book/tools/ch12-longhorn-scratch.yml` the StorageClass requires both the kit's data node tag and this scratch disk tag, and asks for two copies. It is non-default. Its PVC requests 1 GiB for the disposable filesystem. Its pod uses the staged monitoring Python image without pulling or accessing the Kubernetes API. It writes the sentinel once and keeps the volume mounted for the test. On a dedicated rehearsal cluster the two scratch-only disks may be its only storage pool. Create the scratch objects only after inspecting disk placement and confirming eligibility.

   ```bash
   # on the core server; after confirming two isolated tagged disks with space
   kubectl create --dry-run=server -f "$KIT/book/tools/ch12-longhorn-scratch.yml" -o name &&
   kubectl create -f "$KIT/book/tools/ch12-longhorn-scratch.yml" -o name &&
   kubectl -n monitoring wait --for=condition=Ready pod/ch12-longhorn-scratch --timeout=180s &&
   kubectl -n monitoring exec ch12-longhorn-scratch -- cat /data/sentinel
   ```

   You should see the scratch class, claim and pod names, then `condition met` and `ch12-storage-sentinel`. Do not trust readiness alone. The next gate checks Longhorn's exact claim ownership and placement.

   Read through the chain from claim to **PV (PersistentVolume)**, the Kubernetes object representing provisioned storage, and its CSI volume handle, the ID used by Longhorn. **CSI (Container Storage Interface)** is the cluster's interface to the storage driver.

   ```bash
   # on the core server; read-only check of the disposable claim and exactly its replicas
   CH12_TEST_PV=$(kubectl -n monitoring get pvc ch12-longhorn-scratch -o jsonpath='{.spec.volumeName}') &&
   CH12_TEST_VOL=$(kubectl get pv "$CH12_TEST_PV" -o jsonpath='{.spec.csi.volumeHandle}') &&
   test -n "$CH12_TEST_VOL" &&
   kubectl -n longhorn-system get volumes.longhorn.io "$CH12_TEST_VOL" \
     -o custom-columns=VOLUME:.metadata.name,STATE:.status.state,ROBUSTNESS:.status.robustness,ATTACHED_TO:.status.currentNodeID &&
   kubectl -n longhorn-system get replicas.longhorn.io -o json |
     jq --arg volume "$CH12_TEST_VOL" '.items[] | select(.spec.volumeName == $volume) |
       {replica: .metadata.name, node: .spec.nodeID, disk: .spec.diskID, state: .status.currentState}'
   ```

   Require one volume, `attached` and `healthy`, and exactly two running replicas on different scratch disks. Confirm the writable scratch pod can still read its sentinel file. Open Longhorn locally as in section 11.9. In **Node** find the scratch disk on the node away from the test pod. Disable scheduling for only that disk. In **Volume** open the exact volume handle from the command. In its replica list remove only the selected remote scratch replica. Keep the other copy and test writer up.

   > **Not verified in our lab:** Confirm that the v1.7.2 disk scheduling control keeps the selected scratch replica from rebuilding for the full alert window and permits rebuild after scheduling is restored.

   Refresh the target and robustness query. Require `2` for this exact volume, then pending and firing after ten continuous minutes plus scrape/evaluation delay. If a replacement begins to rebuild sooner, let the test recover and check the scratch selector and disk before any repeat. Do not remove the last copy or attempt to fault a live volume. Re-enable the chosen scratch disk's scheduling after recording the warning. Observe rebuild, robustness `1`, two healthy copies on distinct nodes, the original sentinel readable with the same `kubectl exec` command, and the alert cleared. Delete only approved scratch objects through Chapter 11's cleanup gate. The storage class's Retain policy may leave a scratch PV and Longhorn volume for separate deliberate cleanup.

   On the evaluator chosen above, open **Alerts** (`/alerts`) and expand the rule for the drill you ran.

   - **Longhorn storage drill:** Expand **LonghornVolumeDegraded** under `netlabs-longhorn`. Check the `10m` hold. The same instance should go from **Pending** to **Firing** with `severity=warning` and `volume`, `pvc` and `pvc_namespace` matching the disposable storage. Its summary should say the volume is running on fewer replicas than configured.
   - **Isolated registration drill:** Expand **FreshRegistrationFailing** under `netlabs-registration-probe`. When the last successful probe is overdue, expect a **Firing** instance with `severity=warning` and a `stage` annotation matching the latest measured failure. For the non-answering data target in this step, expect `stage=traffic`. After restoring the target, check that a fresh successful run clears the alert.

   Follow the event into Alertmanager, then Ops, the SMSC test job and delivery using step 3. There is no severity filter in the default Ops receiver, so a warning reaches the agreed test recipients like the other warnings. In distributed mode trace from light only. Retain the firing and cleared timestamps, and check the separate resolved message after the grouping interval. Neither fixture tests nor changing a gauge in Grafana sends an SMS.

**Check.** Verify a fixture result, live rule state, the Alertmanager notification, the correctly addressed Ops/SMSC job and delivery as separate observations. A webhook request success proves neither recipient configuration nor the radio path. Restore the previous test recipients and clear any test-only silences. Require the healthy session and resolved alert. For the new rules require the selected evaluator's mounted-file parity, successful reload, all expected Longhorn manager scrapes and the enabled probe scrape UP. For a live storage test require 1 → 2 → 1 on the disposable volume, two healthy copies again and clear/resolved observations. For a live registration test require fresh success, the actual measured stage on failure, and correct AMF outage accounting.

**If it goes wrong.** No alert → check expression labels, missing versus zero, duration, active evaluator and both discovery/replicas. Firing without notification → check inhibition, silences, group wait and webhook failure counter. HTTP 401 from webhook → check both mounts reference the same token and the app actually loaded it. Queued but undelivered → check current IMS registration, destination/policy and the acknowledgement. If both the core and the SMS transport depend on the failed site, this alert path can go quiet at the same time as the service.

Longhorn job missing → inspect the headless Service selection, EndpointSlices and DNS discovery before treating volume health as known. One manager missing → compare the scrape count and the manager DaemonSet's desired count, and confirm the kube-state-metrics filter retained `longhorn-system`. Target UP with no volume series → inspect the backend's metric names/version and the exact volume's state. Degraded test never fires → check the time in robustness 2 and whether the second copy rebuilt early. Probe UP with stale success → choose the stage from the alert and follow section 12.5. Probe alert stays quiet after deletion → check active rules, scrape presence, suspension gauge and evaluation timing. Full/light outage alert clears inside a probe slot → compare sample timestamps, active rule, cadence, and AMF cleanup with the fixture. Suspend the probe while you correct them.

> **With an AI agent.** Give repository rules and generated fixtures with local test permissions only. Ask:
>
> ```text
> Check each firing case against the exact expression, duration and label joins.
> Verify the protected AMF rules against probe-only spikes and real recovery.
Review offline Longhorn fixtures, the scrape overlay, worker deadlines and
stage labels. Show exact promtool output and diff. Do not read probe Secrets,
join the AMF, change storage state, send a message, or operate a radio.
> ```
>
> The human selects recipients, pushes test buttons, and confirms receipt.

## 12.7 Operate every Ops page

**What we are doing.** Inspect network records and message queues through the Ops app. **HTTP Basic authentication** sends credentials with each authenticated request. **Same-origin** checks compare the requesting browser origin to the request host before a form write. **MongoDB** stores mobile and messaging records, and **PyHSS** supplies the IMS Home Subscriber Server, which stores profiles in **MySQL**, a relational database.

**Why.** Ops distinguishes provisioned identities from currently registered ones. It can write both stores, but these are separate operations; a 5G subscriber can be valid even if IMS creation fails. Test a page and a write independently.

**Before you start.** A keeper supplied the credentials. Connect by section 12.3, using `http://$OPS_IP` on the management LAN or workstation loopback 8089. The browser's Basic Auth challenge is the login page. Use disposable public test records for writes.

**Steps.**

1. Observe the expected authentication and health responses without providing credentials:

   ```bash
   # on your workstation
   curl -s -o /dev/null -w '%{http_code}\n' "http://$OPS_IP/"
   curl -fsS "http://$OPS_IP/healthz"
   ```

   You should see:

   ```text
   401
   ok
   ```

   On a forwarded connection use the loopback URL. `/healthz` checks whether the application can serve that request. `/metrics`, `/api/probe-targets` and the per-site warning endpoint `/api/pws/` are available without the human login. The metrics and pod-address list may expose internal data. Keep the service in the management trust boundary.

   In a fresh private browser window open `http://$OPS_IP/` on the management LAN or `http://127.0.0.1:8089/` through the forward. Check the address and the browser's Basic Auth dialogue for **netLabs!UG-5G Ops**. Enter the configured Ops username (`admin` by default) and private password in the **Username** and **Password** fields. Submit the dialogue and check that **Overview** opens.

2. **Overview** `/` gives counts of Open5GS subscribers, checked IMS profiles and enrolled sites, plus a Grafana link. Open it first to see whether all stores answer. **Sites** `/sites` is the registry view: site, tunnel/scrape address, gNB ID, NR cell ID, cell parameters and state of enrolment. Use Grafana for live scheduler or tunnel state. **PCI (physical cell identity)** identifies the radio cell on the air interface and **TAC (tracking area code)** identifies its tracking area. The site registry and the target ConfigMap have priorities described in Chapter 11 and section 12.2.

3. Open **Subscribers** (`/subscribers`) and click the IMSI link for the reserved Chapter 3 test subscriber. On `/subscribers/$SIM1_IMSI`, check for its test IMSI and MSISDN, SST `1` / SD `000001`, and the **AMF field**. In the **DNN** and **Default QoS** columns, expect `internet` with 5QI `9` and ARP `8`, and `ims` with 5QI `5` and ARP `1`. The **PCC rules (N5)** column should show 5QI `1` and `2` for `ims`. If provisioned, the **IMS profile** line shows the IMS number and S-CSCF. Authentication keys are omitted. The **Delete subscriber** button is below the detail card. Leave it untouched during inspection. A confirmed deletion removes the Open5GS record and attempts IMS authentication and profile deletion. **AUC (Authentication Centre)** stores authentication state. A destructive action must be reviewed in both stores. Retain a verified backup and never use an enrolled phone subscription for a demonstration delete.

4. Open **New subscriber** `/subscribers/new`. Enter a free Chapter 3 test IMSI, its number and the matching public test K and OPc. **K** is the shared subscriber authentication key; **OPc** is the operator-derived authentication constant; the form field **AMF** is a four-hex-digit authentication-management field and is unrelated to the core server address. **SST (slice/service type)** and **SD (slice differentiator)** select a slice and must match the configured core. Check **IMS profile** only when the number and service are intended for IMS. Leave both authentication fields blank only for newly programmed cards where you can retain the once-shown generated values in the approved manager. The form validates digit/hex widths, refuses duplicate IMSIs and commits to Mongo first. If IMS fails, inspect the failed second write before any replacement. There is no in-place edit page in this source. Verify new creation by reopening the list/detail; use the Chapter 3 and Chapter 9 Gate checks to prove actual usability.

5. Open **Messages** `/messages`. Walk the per-cell welcome and **cell broadcast** cards (one-to-many warnings), sender/defaults, broadcast target form, groups, contact names, recent messages and welcome-send history. Section 9.13 covers the field-by-field procedure. **SIB8 (System Information Block 8)** carries public warning content. Changes to its settings can persist in a site file; verify the gNB actually receives a withdrawal. Groups fan out to listed lines; a job marked done only says the fan-out was queued. Contact names affect group display. The separate Alert SMS card controls admin recipients/sender and test message. Recent messages and welcome-send history record different operations. Use a synthetic benign message with a test line and compare **queued**, **sent** and **delivered** states. If the installation shows the optional Chapter 9 message-application policy card, its scope is that service's recipient permissions and limits. It is separate from alert authority.

   For the live post-change check **simulated** use the public test software UE and qualified IMS client for messaging. **Conducted** use the controlled test phone in the shield fixture, then **OTA** use an authorised test phone. Only the selected test line gets a test message. FDD/TDD change scheduling opportunities but retain the same subscriber, paging, registration and delivery gates. With an O-RU require section 12.9 first. **VoNR/ViNR (Voice/Video over New Radio)** are the Chapter 9 voice/video services.

**Check.** All paths above display in the authenticated browser. A subscriber is present exactly once in the intended stores, test alerts appear in history, and any changes were confirmed through their actual media/session/delivery gate.

**If it goes wrong.** 401 with expected login → re-check the local address and saved account. 403 on a valid form → check forwarded Host and browser origin. Blank Sites page → inspect registry availability and row names. “IMS provisioning FAILED” → inspect PyHSS before changing the working data subscription. A browser error or missing reply after a POST warrants a read-back before retrying.

> **With an AI agent.** Give the code and synthetic test records only. Ask:
>
> ```text
> Review GET and POST routes and list affected stores and independent success gates.
> Explain how to verify the test record without printing any authentication values.
> ```
>
> Use read-only permissions. The human saves, sends or deletes, then reads back the selected record.

## 12.8 Run the daily preflight, stop and ordered recovery

**What we are doing.** Keep a private run record and test readiness before a restart. Use a fresh observation after each recovery step. A **health check** measures a selected capability. The end-to-end gate is still a fresh session and delivered packet.

**Why.** A restart invalidates state on other peers. Fault O12 left AMF session contexts bound to an obsolete SMF pod address. The AMF reported `Cannot receive SBI message`, and the phone sent a Service Request about every ten seconds. **SBI (service-based interface)** is the HTTP-based interface between core functions. Recovery needed SMF, then AMF, then a fresh gNB association. The phone may also delay scanning after a cell restart. One handset took about five and a half minutes without intervention in the documented case.

**Before you start.** Know who owns the window. Retain symptoms before resetting anything. The RAN launcher uses process-name-wide signals and can affect multiple local jobs. Use it only on the host reserved for that cell, or stop the exact foreground run from its terminal.

**Steps.**

1. In the morning check core readiness and look at current associations, readiness, Alertmanager and backup age. Use:

   ```bash
   # on the core server
   kubectl get nodes
   kubectl -n open5gs get deploy,pod,svc
   kubectl -n open5gs logs deploy/open5gs-amf --tail=80
   kubectl -n open5gs logs deploy/open5gs-smf --tail=80
   kubectl -n ims get cronjob netlabs5g-backup
   ```

   You should see Ready nodes and the desired available replicas, and the last scheduled run where one exists. Inspect AMF and SMF logs privately. A restarted pod can require `kubectl logs --previous` against its actual container. Check `max(gnb)`, `max(ran_ue)` and PFCP peers; tell the operator what is attached before any stop.

2. Start with the matching mode, in order. **Simulated:** the prepared run in section 12.5. Stop UE then gNB with Ctrl-C in their owning terminals. For core-only UERANSIM use Chapter 3's release-stop procedure. **Conducted:** use the protected setup and approved `$CABLED_*` flags. **OTA:** use approved antennas and these bladeRF flags from the kit. Both physical modes require the full-power host supply, correct references and a steady CPU clock. A 7.2x unit follows Chapter 6 section 6.16 and the physical timing gate below, then its owning service/terminal stop. FDD tracks both frequencies. For TDD verify the airtime pattern and switching before treating the initial “started” event as a pass.

   ```bash
   # on the RAN host; human, selected OTA bladeRF run only
   5g-up --serial "$SDR_SERIAL" --tx-att "$TX_ATT" --rxgain "$RX_GAIN" --backoff "$TX_BACKOFF_DB"
   # on the same dedicated RAN host; human-approved end of this run
   5g-down
   ```

   You should see `gNB #1 on air` and `AMF connected` on the passing launcher, and its run capture path. The wrapper sets indexed radio gains and retains the real log. `5g-down.sh` signals the watchdog before the modem so the watchdog cannot bring it back. If a persistent `netlabs5g-gnb` unit manages the process, the human stops that unit with `sudo systemctl stop netlabs5g-gnb` to stop supervised restart. Confirm no listener/process for this run. An overheated or dropping bladeRF is investigated with cooling, power distribution and a reviewed TX attenuation change in the next run. The kit's `--tx-att 6` reduces requested gain by 6 dB from its `--tx-att 0` setting; do not transfer that setting to an O-RU or the cabled fixture.

3. Recover in dependency order during the window. UPF reachability and named **headless Service** are prerequisites for the SMF. Headless means the Service resolves to endpoints rather than a virtual ClusterIP. If the IMS UPF pod was recreated, wait for it first, restart SMF, wait for PFCP association, then restart AMF, then re-establish gNB/UE state. After any SMF restart assume address-bound AMF state may be stale. If only AMF was restarted, resume at the gNB re-association. Allow the SMF/UPF time to rebuild an association before testing subscribers. If the connection recovers on its own, require fresh NG Setup from the current instance before deciding whether to restart the gNB. Our older deployed build could continue transmitting without a usable association. The launcher also detects a lost NG event that stays unrecovered for 90 seconds.

   ```bash
   # on the core server; human-authorised recovery after IMS UPF is ready, or after Internet UPF repair
   kubectl -n open5gs rollout restart deploy/open5gs-smf
   kubectl -n open5gs rollout status deploy/open5gs-smf --timeout=180s
   kubectl -n open5gs logs deploy/open5gs-smf --tail=80
   # after confirming fresh PFCP association with each required UPF
   kubectl -n open5gs rollout restart deploy/open5gs-amf
   kubectl -n open5gs rollout status deploy/open5gs-amf --timeout=180s
   ```

   You should see each `successfully rolled out` and successful PFCP association evidence before moving on. If SMF was already restarted and its PFCP gates pass, skip the SMF restart. In **simulation** restart the owned gNB or replace only the test UERANSIM gNB pod after verifying scope. In **conducted** restart the approved protected cell, then the software UE or refresh the test phone. In **OTA** do the same with the approved configuration. For a phone, toggle airplane mode after the core/cell recover to force a rescan. Reapply the supported **NR only** test setting after a reboot if Chapter 8 establishes it for that phone. Reset the test handset to its normal settings at the end. Preserve the grid and duplex selection through all recovery steps.

4. Record the workload and Service inventory after a live change. Use the reviewed Kubernetes context. The kit helper stores names, selectors, ports, resource limits and storage requests in a new private directory. It omits pod environment values and ConfigMaps.

   ```bash
   # on the core server or workstation with the reviewed cluster context
   kubectl config current-context
   KUBE_CONTEXT="$(kubectl config current-context)" \
     bash "$KIT/scripts/snapshot-live.sh" "$HOME/ch12-inventory"
   python3 -m json.tool "$HOME/ch12-inventory/open5gs.json" >/dev/null
   python3 -m json.tool "$HOME/ch12-inventory/ims.json" >/dev/null
   ```

   Expect `Saved private object inventory` and two valid JSON files. Keep these with your private run notes. Record the kit Git revision and deployment changes separately because the inventory contains only selected live fields.

5. Verify binary provenance. An image **tag** is a name that can point to different content over time; a **digest** is content-addressed. `images/images.lock` currently has 35 rows, of which 29 are marked for archive. Check the selected image references against the manifest versions you deploy. Inspect the actual release asset inventory before claiming coverage.

   ```bash
   # on an authorised cache-building workstation with registry access
   bash "$KIT/images/save-images.sh" "$HOME/5g-images"
   # on every offline cluster node after transferring the verified release archive
   bash "$KIT/images/load-images.sh" "$HOME/5g-images"
   ```

   You should see `saved` or `have` from the archive script, then checksum `OK` lines, `import` messages and image names on the receiving nodes. The archive script pulls a digest with `docker pull -q --platform linux/amd64 "$ref"`, re-tags the image to its original runtime name, then `docker save "$name" | zstd ...`. **zstd** compresses the tar stream. It splits large artefacts below the release asset limit and writes `SHA256SUMS`. Use a clean archive directory for a new lock; the script skips a name already present. The reader runs `sha256sum -c SHA256SUMS`, reassembles split streams and uses `sudo ctr -n k8s.io images import -` to load the **containerd** runtime's Kubernetes namespace. Importing into Docker alone cannot satisfy this cluster. Ensure the manifest's exact reference and `imagePullPolicy: IfNotPresent` suit the approved offline deployment. Check new images and packages, including backup's `apk add` and Python dependency caches, separately. For modem binaries use the checked portable bundle or the specific native build from Chapter 4. Portable and native bundles have different processor and library assumptions; record the E2 feature and exact patch set. Never use a captured subscriber packet as a portable test artefact without sanitisation.

**Check.** Core functions and required PFCP peers agree, gNB association is fresh, frame/slot advances, the correct session carries bound traffic and the monitor returns to its healthy state. When stopped, the selected modem and its capture have ended. The reviewed source and verified image inventory follow the deployment.

**If it goes wrong.** AMF requests an obsolete SMF address → follow the ordered recovery. UERANSIM gNB absent after AMF restarts → recreate only that test pod. PFCP flaps → verify headless resolution and N4 reachability before changing the radio. A live process with no frames → section 12.9.

> **With an AI agent.** Give it sanitised readiness and previous/current log snippets with timestamps. Read-only.
>
> ```text
> Identify the changed dependency and produce an ordered recovery with gates. Show
> which peer keeps stale state and how to prove each association is fresh.
> ```
>
> The operator schedules, restarts and verifies each mode.

## 12.9 Repair Msg3 parsing and monitor a stalled scheduler

**What we are doing.** Review and apply the checked kit patch and test the watchdog decisions separately. **Msg3** is the UE's scheduled uplink in four-step random access. A **PHR (Power Headroom Report)** is a **MAC control element (CE)** that reports transmit headroom. A **HARQ process ID** indexes one retransmission context. The Msg3 handler passes a negative sentinel where ordinary UL parsing expects that context. **SIB1 (System Information Block 1)** carries initial access information. A scheduler failure can stop SSB and SIB1 even while the process remains listed.

**Why.** The recorded Msg3 PHR failure stopped uplink processing and repeated `Invalid HARQ PID -1`. The log grew to 3.3 GB in under a minute and the shell watchdog grew to roughly 5.4 GB before the system killed it for memory exhaustion. The service restarted the cell. The outage was about a minute, correlated using the timestamped AMF observations. The bare gNB log could not establish the interval by itself. A separate R16 hang was observed with a live process and no SSB, around a core restart; the underlying cause was unresolved.

**Before you start.** Identify the binary actually used by the launcher. Use Chapter 4's checkout and compiled dependencies. Changes are reviewed with the modem stopped and the original bundle retained. **PHY (physical layer)** performs the waveform coding and processing. The MAC branch runs above the PHY, regardless of whether samples reach it from rfsim, an SDR or a 7.2x O-RU.

**Steps.**

1. Locate `openair2/LAYER2/NR_MAC_gNB/gNB_scheduler_ulsch.c`. In base `c1462838`, `nr_process_mac_pdu()` starts at line 367, its remaining-length loop at 401 and the PHR case at 539. The patch hunk is anchored at old line 538. At 641–642 the parser advances by the decoded subheader and element length:

   ```c
   pduP += (mac_subheader_len + mac_len);
   pdu_len -= (mac_subheader_len + mac_len);
   ```

   At lines 906 and 921 `nr_rx_ra_sdu()` calls the parser with final argument `-1`; ordinary scheduled reception at 1036 supplies `harq_pid`. Before the change, `continue` in the switch case targeted the surrounding `while`. It therefore skipped both lines above. The current subheader was decoded again while the remaining length and pointer stayed constant. The exact functional change is:

   ```diff
    case UL_SCH_LCID_SINGLE_ENTRY_PHR:
      if (harq_pid < 0) {
   -    LOG_E(NR_MAC, "Invalid HARQ PID %d\n", harq_pid);
   -    continue;
   +    LOG_W(NR_MAC, "UE %04x: PHR without an UL HARQ process (Msg3), ignored\n", UE->rnti);
   +    break;
      }
      NR_sched_pusch_t *sched_pusch = &sched_ctrl->ul_harq_processes[harq_pid].sched_pusch;
   ```

   The shipped hunk also adds a comment explaining why loop progress had stopped. The warning names the temporary radio context by its **RNTI (Radio Network Temporary Identifier)**. The switch-level `break` reaches the shared pointer advance. It does not index the negative slot and it leaves parsing of remaining elements possible. An ordinary nonnegative HARQ report still takes the existing `sched_pusch` path, reads the CE beginning at `pduP[mac_subheader_len]` and normalises/report its power fields. Review one change, not a blanket transformation of every `continue`.

2. Check the patch in both directions, apply only if missing and rebuild the tracked target. `ran/oai/get-oai.sh` has the line `git apply "$HERE/patches/gnb-msg3-phr-loop.patch"` in its normal patch route. Earlier local snapshot variants may lack it. Keep the patch provenance of the binary you deploy.

   ```bash
   # on the RAN host, idle reviewed checkout and existing build; no modem starts
   git -C "$OAI_DIR" rev-parse --short HEAD
   if git -C "$OAI_DIR" apply --reverse --check "$KIT/ran/oai/patches/gnb-msg3-phr-loop.patch" 2>/dev/null; then
     printf '%s\n' 'Msg3 PHR patch already present'
   else
     git -C "$OAI_DIR" apply --check "$KIT/ran/oai/patches/gnb-msg3-phr-loop.patch" &&
       git -C "$OAI_DIR" apply "$KIT/ran/oai/patches/gnb-msg3-phr-loop.patch"
   fi &&
   rg -n 'PHR without an UL HARQ process' "$OAI_DIR/openair2/LAYER2/NR_MAC_gNB/gNB_scheduler_ulsch.c" &&
   cmake --build "$OAI_BUILD" --target nr-softmodem -j "$BUILD_JOBS" &&
   sha256sum "$OAI_BUILD/nr-softmodem"
   ```

   You should see the source warning line, a successful target build or Ninja's `no work to do`, and a new evidence record of the chosen executable digest. If both patch checks fail, compare the source/hunk including nearby changes. A different branch may have moved or already independently fixed the function. Portable site installations need a reviewed rebuilt bundle and Chapter 11's update workflow before they run this code. The earlier fix worked with the deployed source; keep combined patch checkout/build validation from [Appendix A](appendix-a-patch-series.md).

   > **Not verified in our lab:** Verify each deployed binary variant with the cumulative patch set rebuilt from clean pinned source.

3. Exercise normal re-attachment in mode order. **Simulated:** the vulnerable parser is shared, so it could receive the condition through a suitable PHY input in principle. Stock rfsim with the stock OAI UE does not generate it on ordinary Msg3 in this source. In `openair2/LAYER2/NR_MAC_UE/nr_ue_scheduler.c` around 2598, the access branch calls `nr_get_Msg3_MsgA_PUSCH_payload()`; at 2630 ordinary data goes to `nr_ue_get_sdu()` and the CE-building path. In `nr_ra_procedures.c` at 1081, the access builder uses the cached access payload or fills a C-RNTI or RLC payload and padding. `nr_ue_procedures.c:nr_write_ce_ulsch_pdu()` at 4150 writes ordinary uplink PHR separately. Adding channel noise does not create a valid PHR in the access message. Verify the patched build on normal sector access and use the synthetic watchdog check below for stall/flood. **Conducted:** retest ordinary access under the known shielded/protected link, watching frame progress. **OTA:** perform authorised reconnects with reserved UEs and compare the same observations. If the new warning occurs in a normal observed run, require continued progress, bounded logging and successful subsequent traffic. Preserve only a private bounded slice of the log. FDD and TDD reach the same MAC branch once Msg3 is decoded, with different opportunities for receiving it.

   > **Not verified in our lab:** Confirm Msg3 handling during a normal isolated run that exhibits the condition. The synthetic check exercises the parser decision without reproducing it over the radio.

4. Test the launcher logic locally. In `ran/scripts/5g-up.sh`, `scan_log()` reads at most the last 2 MiB per look and keeps up to 20 progress/association markers. It records the actual file size change. `gnb_ok()` checks process, last scheduler marker, lost NG and initial NG, then flood. The normal loop sleeps five seconds. Two successive increases over 10,485,760 bytes trigger the fast guard. Twelve increases over five times the configured bytes/s threshold trigger the slow guard. The default is 102,400 bytes/s. A gap of 15 s in progress can win before the log guard. The kit records the repeated line from a bounded tail. The following harness extracts only these functions, stubs the process and time, and uses a sparse file. A **sparse file** represents unwritten ranges without allocating data blocks for them. It never starts a modem:

   ```bash
   # on the RAN host or workstation; local synthetic test
   bash "$KIT/book/tools/ch12-watchdog-check.sh"
   ```

   You should see:

   ```text
   PASS: hung (no scheduler output for 15 s)
   PASS: log flood (> 2 MB/s for 10 s)
   PASS: log flood (> 100 KB/s for 60 s)
   ```

   A real supervised stall drill can pause the sole isolated simulator process by its verified exact PID in a disposable instance. **PID (process identifier)** is the operating system’s number for a running process. Use the site's launcher only with the indexed-server/list-form config and the isolated modem process. The base launcher's `--rfsim` branch supplies only `--rfsim`, so the prepared file itself must specify server. `gnb_ok()` will return the stall reason, and the main loop logs `restarting it (log kept:`, kills the old process and opens a new log. The decision fixture covers when the watchdog triggers. Conducted and OTA checks observe actual frames under the relevant approved mode; use the synthetic check instead of intentionally freezing a live radio.

   > **Not verified in our lab:** In the isolated stall drill, verify child replacement and a fresh UE session after the watchdog restart.

5. Add O-RAN 7.2x runtime checks. Chapter 6 section 6.16 and OAI `doc/ORAN_FHI7.2_Tutorial.md` describe the supported Category A O-RU, fronthaul transport and required isolated cores. **C-plane** tells the O-RU what to send/receive, **U-plane** carries radio data, **S-plane** distributes timing, and **M-plane** manages equipment. **PTP (Precision Time Protocol)** synchronises clocks to a **grandmaster**, the reference clock. `ptp4l` aligns the NIC hardware clock to PTP. `phc2sys` aligns the selected system/hardware clocks. **RMS (root mean square)** summarises the size of offsets. **DPDK (Data Plane Development Kit)** can let user-space code own a NIC queue. The kernel's drop counters may then miss that dataplane. A **VF (virtual function)** is a NIC function allocated to a consumer.

   ```bash
   # on the O-DU host; read-only checks after the Chapter 6 setup
   journalctl -u ptp4l -u phc2sys --since '10 minutes ago' --no-pager
   ip -s link show dev "$FH_IF"
   sudo ethtool -S "$FH_IF"
   ```

   You should see the configured clock state and offset observations in the service logs, plus RX/TX packets and errors/drops for a kernel-visible interface. The named driver counters from `ethtool -S` vary by NIC. Read them twice across a known traffic interval and compare cumulative differences. Confirm units and actual accepted threshold from the enrolled radio/timing profile. Look in the gNB log for the `[o-du 0][rx ...][tx ...]` family emitted by `radio/fhi_72/oaioran.c` around lines 490–511. The log records cumulative RX/TX, differences from the previous counters in the fields labelled `pps`, byte rate converted to kbps, total messages and separate per-antenna PUSCH/PRACH lines. The conditional `(*frame & 0x7f) == 0 && *slot == 0` selects slot zero of every 128th frame, normally a 1.28-second interval. Use measured intervals for rates. For timing-window rejects query the O-RU or xRAN counters separately. The tutorial’s M-plane example exposes `RX_ON_TIME`, `RX_EARLY` and `RX_LATE`, plus `RX_ON_TIME_C`, `RX_EARLY_C` and `RX_LATE_C` for the control plane. That packet summary formatter has none of those fields. An early packet arrived before its accepted scheduling window and a late packet missed the far boundary. For TDD compare rates against known DL/UL allocation before attributing an RX or TX asymmetry to loss. Collect port/VF errors and drops from the driver or DPDK extended statistics if kernel reads are incomplete. Continuous counters alone still need successful RRC/PDU/traffic gates.

   A proposed exporter can read the timing journal into node-exporter's textfile directory, with last sample timestamp, offset and RMS in seconds. Use labelled cumulative counters from available xRAN/DPDK or vendor telemetry for early/late and NIC drops per direction. Alert on stale timing samples, loss of lock, persistent threshold excursions and sustained new drops/late/early counts while the corresponding cell is active. Tune the thresholds on design limits and a validated healthy run. **Simulated** the n77 twin proves protocol gates but gives no PTP, fronthaul or NIC sample. **Conducted** collect timing and counters with the protected RF path. **OTA** keep them alongside actual TDD slot-direction KPIs. An FDD O-RU profile still needs its own clock and packet deadlines.

   > **Not verified in our lab:** Confirm exporter access, metric names and units, and timing thresholds with your O-RU documentation and a healthy fronthaul run before enabling alerts.

**Check.** Confirm the exact binary digest and source hunk, pass all three harness outputs, and record continued scheduler progress and a fresh PDU session with the chosen mode. Where available use an independent receiver or UE to confirm SSB and SIB1. For 7.2x also require timing lock and advancing, healthy fronthaul counters.

**If it goes wrong.** Log repeating a PHR/HARQ line → inspect the real build identity and keep a bounded sample before stopping. Process present, no `Frame.Slot` → inspect scheduler/host errors and the actual SSB. Recent file but wrong gNB → fix capture selection. SSB present but SIB1 unreadable → inspect the RF/control grid, not just the watcher. On 7.2x inspect timing and receive window counters even if the process accepted its config.

> **With an AI agent.** Give it the public patch, enclosing source and redacted evidence. Permit local static checks and the synthetic harness.
>
> ```text
> Trace the Msg3 caller, the negative-HARQ branch and both pointer updates.
> Distinguish ordinary simulator access from the recorded parser condition.
> Show the harness output and the exact binary provenance check.
> ```
>
> The human approves source changes, deploys the rebuilt executable and observes any physical test.

## 12.10 Make a nightly backup and restore it into empty databases

**What we are doing.** A **logical backup** contains database records and schema in a portable format. A **dump** is the program output carrying that data. A Kubernetes **CronJob** creates a Job on a schedule. This Job collects three dumps and uses **age**, a file-encryption tool with separate public and private keys. The **recipient** is the public key used to encrypt. The **identity** is the private key needed to decrypt. A **mirror** is a second copy served or stored separately from the original. **Ciphertext** is the encrypted output. A **restore check** imports it into separate empty databases and compares restored counts with the backup catalogue.

**Why.** Replication in Chapter 11 preserves service when storage fails. A mistaken delete can replicate to every member. A backup provides an earlier point to recover. The age identity must survive the loss of the whole cluster, including the core server's disk. A green CronJob proves that the job ran. Reading, authenticating, decrypting and importing the three dumps tests different failure points.

**Before you start.** Sections 12.2 and 12.8 pass, both source databases are healthy, and the Chapter 2 Kubernetes network policy implementation is active. Verify room on the core host for two weeks of ciphertext and room on an approved scratch node for the parallel, RAM-backed database containers. Check that you can open the backup endpoint only from the approved management LAN or tunnel. Keep a secure copy of the identity on separate media. Use the LAN stage for the default build. On Chapter 11's distributed cluster retain its documented backup placement and use the primary's enrolled endpoint, with `BACKUP_MIRROR_IP` set to that chosen service address. The change belongs in your local `~/lab.env`. Backups include subscriber and messaging records, with the corresponding retention and access requirements.

**Steps.**

1. Generate an identity directly to your approved removable medium. Mount that medium, make a private directory on it, and enter that directory in the prompt. For an existing installation use its established identity and regenerate its public recipient. Running the key generation command against an existing filename must fail. Preserve every identity still needed by retained backups.

   ```bash
   # on your workstation, offline key-generation terminal
   umask 077
   read -r -p 'Absolute path of the private directory on approved offline media: ' ch12_identity_dir
   findmnt -T "$ch12_identity_dir"
   ```

   You should see the mounted source device and target. Confirm they identify the approved medium. Stop here if the path resolves to the workstation root or home filesystem. Then generate once:

   ```bash
   # on your workstation, same private terminal
   age-keygen -o "$ch12_identity_dir/netlabs-backup.key"
   install -d -m 700 "${XDG_CONFIG_HOME:-$HOME/.config}/netlabs5g"
   age-keygen -y "$ch12_identity_dir/netlabs-backup.key" \
     > "${XDG_CONFIG_HOME:-$HOME/.config}/netlabs5g/backup-recipient.pub"
   grep -c '^age1[023456789acdefghjklmnpqrstuvwxyz]\{58\}$' \
     "${XDG_CONFIG_HOME:-$HOME/.config}/netlabs5g/backup-recipient.pub"
   ```

   You should see `1` from the last command. This is the kit's X25519 recipient format, a public-key type supported by age. The generator displays the public key only. For a deploy from the core, transfer just the public file to the same location on the core as the deploy operator, for example:

   ```bash
   # on your workstation, if the LAN stage is on the core server
   ssh "$LAB_USER@$CORE_NODE_IP" 'install -d -m 700 "${XDG_CONFIG_HOME:-$HOME/.config}/netlabs5g"'
   ssh "$LAB_USER@$CORE_NODE_IP" 'umask 077; cat > "${XDG_CONFIG_HOME:-$HOME/.config}/netlabs5g/backup-recipient.pub"' \
     < "${XDG_CONFIG_HOME:-$HOME/.config}/netlabs5g/backup-recipient.pub"
   ```

   Both commands should exit zero. Verify the public file matches on both sides using `sha256sum` and disconnect the private medium until step 5. Generate a new recipient only as part of a rotation that also tests newly encrypted backups.

2. Deploy the schedule and read-only mirror. Repository code in `cloud/backup/deploy.sh` creates `backup-age-recipient` and `backup-code` ConfigMaps in `ims`, and creates the mirror Secret only when absent. Its function `site_manifest` renders the selected site profile. These are the apply gates:

   ```bash
   site_manifest "$HERE/backup.yaml" | k apply --dry-run=server -f - >/dev/null
   site_manifest "$HERE/backup.yaml" | k apply -f -
   k -n ims rollout status deploy/netlabs5g-backup-mirror --timeout=180s
   ```

   Server dry-run asks the API to validate without saving. The next line saves. The final line waits for the mirror. The script also reinstalls the Prometheus rules ConfigMap, applies kube-state-metrics to expose CronJob state and rolls Prometheus. Use the staged copy on the LAN so the station pin and the rules in `campus_host.yml` for the on-premises profile stay in that ConfigMap. Use a window because the full metrics evaluator restarts. The deploy script places the generated download token in a mode-0600 file on the machine that ran it. If the Secret already exists it retains the token and may have no corresponding new file. Use the keeper's existing copy.

   ```bash
   # on the core server, using the reviewed LAN staging tree from section 12.2
   kubectl config current-context
   NETLABS5G_SITE="$KIT/rendered/$SITE" \
     bash "$HOME/ch12-monitoring/stage/cloud/backup/deploy.sh"
   kubectl -n ims get cronjob/netlabs5g-backup
   kubectl -n ims get svc/netlabs5g-backup-mirror
   ```

   You should see that the mirror rolled out, the schedule is `0 2 * * *` and the Service has your mirror address on TCP port 8088. This schedule means 02:00 daily in the `Etc/UTC` time zone in the manifest. `concurrencyPolicy: Forbid` prevents overlapping scheduled runs. The starting deadline is 3,600 seconds, the Job active deadline is 3,600 seconds, and `backoffLimit: 0` prevents a Kubernetes retry in the same Job. A finished Job is eligible for cleanup after 86,400 seconds. Separately, the catalogue retains 14 published days.

3. Run the Job once on a day without a published snapshot. Do this in a quiet window. If today is already published, use that day for the restore rather than producing a duplicate. Stop subscription provisioning and avoid changing application records during the dump.

   ```bash
   # on the core server, confirmed context, no backup job running
   kubectl -n ims get jobs
   kubectl -n ims get pods -l app=netlabs5g-backup
   kubectl -n ims create job --from=cronjob/netlabs5g-backup "backup-first-$(date -u +%Y%m%d%H%M%S)"
   ```

   The suffix gives each attempt its own Job name. Copy the exact name from the create output into the next prompt. This lets you follow the intended Job even if another completed Job remains listed.

   ```bash
   # on the core server, after create, inspect the operator-selected Job
   kubectl -n ims get jobs --sort-by=.metadata.creationTimestamp
   read -r -p 'Exact backup Job name from the create output: ' ch12_job
   kubectl -n ims wait --for=condition=complete "job/$ch12_job" --timeout=900s
   kubectl -n ims logs "job/$ch12_job" -c publish
   sudo ls -1 /var/lib/netlabs5g-backup
   ```

   You should see the condition met and `index.json` plus the new day directory in the listing. The publisher is quiet on success. The day is computed in the catalogue's configured time zone. The completed job trace is independent of the catalogue's current list, since older entries are pruned. If the wait expires, inspect the Pod with label `job-name=$ch12_job`. An **init container** must complete before the next container starts. Go through `start`, `mongo`, `mysql` and `encrypt` in order, then `publish`. A wait timeout while the container is making progress is a reason to observe it again before retrying.

   Inside the image, `dump-mongo.sh` calls `mongodump --uri "$uri" --db "$db" --archive --gzip --numParallelCollections=1` for `open5gs` and `netlabs_messaging`. `--archive` combines the dump into one stream and `--gzip` compresses it. `dump-mysql.sh` first requires version 8.0 and checks table engines. **InnoDB** supports a transaction snapshot. The script uses `--single-transaction --quick` for `ims_hss_db` so the reader can stream rows from a consistent transaction, and collects table counts before and after. Use the optional Secret `backup-mysql-auth`, with keys `user` and `password`, if you harden the MySQL login. It is read on the next Job. It must match a dump-capable database account. The Mongo script uses the kit's in-cluster service URI. Review its access policy and permissions before imposing a new authentication requirement.

   `/ram` is a Kubernetes memory-backed `emptyDir`, which exists only for this pod. The two Mongo archives and the MySQL SQL dump start there as plaintext. These are the key loop lines of `encrypt.sh`:

   ```sh
   for name in open5gs.archive.gz netlabs_messaging.archive.gz pyhss.sql; do
     age -r "$(cat /recipient/recipient)" -o "$stage/$name.age" "/ram/$name"
     chmod 644 "$stage/$name.age"
     rm "/ram/$name"
   done
   ```

   The output is placed in a pending directory unique to the pod under the **hostPath**, a mount backed by a host directory. The mirror can later read the encrypted files with its non-root account. The plaintext files are removed as each encryption succeeds. The published manifest contains filenames, sizes, SHA-256, database versions, duration and counts. It contains no rows or authentication fields. Keep even the catalogue inside the management network. `catalog.py` refuses count drift, a pre-existing day, empty ciphertext and broken metadata. It publishes the completed directory via rename and writes an updated index, then prunes. Counts can miss a concurrent edit that leaves cardinality unchanged. Keep the quiet window and use application-level verification after a real restore. The manifest uses `apk add --no-cache age` in the encrypt init container. An air-gapped deployment requires a reviewed local package source or a pinned image with age already installed. Check that dependency before scheduling backups.

   > **Not verified in our lab:** Run the backup and restore with the approved offline age package or derived image before scheduling it.

4. Set up a ciphertext-only site mirror. First place the mirror token at the root-owned path below, using your approved encrypted transfer. Use `sudo install -m 600 -o root -g root` from the received protected file. Remove the transfer copy after checking the destination. The bearer token authorises copying ciphertext. It does not decrypt it. Keep it off command arguments, shell transcripts and GUI screenshots. The HTTP endpoint accepts only `/index.json`, a listed day's `manifest.json` and approved `.age` paths. `mirror.py` checks the bearer token with `hmac.compare_digest` and rejects symlinks. It provides neither plaintext nor a general-purpose file service. SHA-256 verifies sizes/content against the catalogue, while age verifies ciphertext under the recipient key during decryption. Use a protected tunnel or isolated network for HTTP so observers cannot copy the bearer token.

   ```bash
   # on the enrolled site, with the protected token installed
   sudo stat -c '%a %U %n' /etc/netlabs5g/backup-mirror.token
   sudo netlabs5g-site backup-mirror on "http://$BACKUP_MIRROR_IP:8088" /etc/netlabs5g/backup-mirror.token
   sudo netlabs5g-site backup-mirror status
   ```

   You should see `600 root` in the ownership result and a configured mirror timer/status. The site route runs at 03:30 local schedule time with up to 15 minutes of random delay and retains 30 days. The downloader caps at 512 KiB/s and the service is nice 19, capped to 10% CPU and 256 MiB. It verifies expected size and SHA-256 before publishing a day. Existing copies survive a failed download. On Chapter 11's gNB node or voter follow its `cloud/backup/node-mirror-setup.sh` procedure. That path uses a different timer which starts after boot and repeats at 15-minute intervals. Watch the exporter's last success timestamp and backup bytes in section 12.6. Use failure fixtures for the two backup alerts. Do not withhold a real backup for 26 or 50 hours merely to exercise a rule.

5. Restore a selected complete day, including at least one drill from a second physical copy. For the first read via the authenticated mirror from the workstation. Have the age identity medium mounted as in step 1 and the keeper's mirror token file available to the operator. Verify the explicitly selected context and scratch node. Enter the published day from step 3. When working from a separate verified ciphertext archive, pass `--backup-dir` with the directory containing the date directories. This mode requires no mirror token.

   ```bash
   # on your workstation with the approved Kubernetes context and identity media
   kubectl config current-context
   kubectl get node "$CORE_NODE_NAME"
   read -r -p 'Published backup day (YYYY-MM-DD): ' ch12_day
   read -r -p 'Absolute path of the private directory on approved offline media: ' ch12_identity_dir
   NETLABS5G_SITE="$KIT/rendered/$SITE" bash "$KIT/cloud/backup/restore.sh" \
     --context "$(kubectl config current-context)" --scratch-node "$CORE_NODE_NAME" \
     --day "$ch12_day" --identity "$ch12_identity_dir/netlabs-backup.key" \
     --token-file "${XDG_CONFIG_HOME:-$HOME/.config}/netlabs5g/backup-mirror.token" \
     --url "http://$BACKUP_MIRROR_IP:8088"
   kubectl get ns | awk '/^backup-check-/ {print}'
   ```

   If you generated the mirror token on the core, obtain the keeper-approved copy on the workstation before running this step. Use the same private path selected by the command and ensure the file is mode 0600. Use a private transfer over the secured management connection.

   You should see a header `Collection / table` with `Expected`, `Restored` and `Result`, a nonempty set of `PASS` rows, and:

   ```text
   [restore-check] counts match; deleting scratch namespace
   ```

   There should be no newly left-over scratch namespace. Check the restore command's own exit status before going on to other commands. If a cleanup fails, copy the exact name from the cleanup output and delete only that completed drill's namespace after confirming ownership. The restore command downloads/integrity-checks the three files first. `restore_check.py` constructs a fresh `backup-check-*` namespace's pods with a deny-ingress and deny-egress **NetworkPolicy**, RAM volumes, no API token and databases listening on loopback. `restore.sh` waits first for the pods and then for actual process queries to pass. A key line in the Mongo loop is:

   ```sh
   age --decrypt -i "$identity" "$work/$day/$db.archive.gz.age" \
     | k -n "$namespace" exec -i mongo -- mongorestore --host=127.0.0.1 --archive --gzip --stopOnError >/dev/null
   ```

   Only ciphertext goes in the workstation's temporary directory alongside the count results. Plaintext goes straight into the scratch import stream. A corresponding pipe imports SQL using `mysql --binary-mode`. The final comparison tests the union of source and restored table/collection names, so a missing name fails even if its expected count is zero. Both the scratch namespace and the private temporary directory are cleaned up by the exit trap. The current kit has a separate explicit promotion path, `--restore --target … --context …` and `restore-live.sh`, with a stopped-core requirement. Reserve it for the monitored recovery procedure, with a validated independent copy and reviewed target state. The drill above uses default check mode.

**Check.** Require one scheduled nightly success, a verified remote or offline copy of the exact same day, every scratch count equal, and successful scratch cleanup. Remove the identity media afterwards. In Prometheus evaluate `time() - kube_cronjob_status_last_successful_time{namespace="ims",cronjob="netlabs5g-backup"}` and `netlabs5g_backup_last_success_timestamp_seconds` by site. Require the intended CronJob and an age below 26 hours after the schedule has run, plus a positive and current success stamp on each enabled mirror. Store the private restore-check report with the day, core and scratch node, elapsed time, and whether you tested the original or the second copy.

**If it goes wrong.** `day already published` → use the already completed day or schedule tomorrow's attempt. Source counts changed → find the active writer, use a quiet interval, and keep the previous good copy. Download 401 → compare the active token and client placement privately. Checksum mismatch → isolate that copy, fetch from an independent verified source and compare. Missing age package → repair the offline package/image prerequisite. Wrong private identity → use the identity for that recipient, without deleting available ciphertext. Restore timeout → check scratch placement, image or memory status before trying again.

> **With an AI agent.** Give it the public backup code, Job conditions, redacted init-container errors and the count-comparison result. Permit local source reading and fixture tests.
>
> ```text
> Trace the failed backup stage from the Job condition and code. Verify that the
> proposed check uses a new scratch namespace and exits on a count mismatch.
> Show the exact gate without displaying identity, token, or subscriber values.
> ```
>
> Run the key, transfer and restore commands yourself and compare the results.

## 12.11 Review access, rotate credentials and rehearse a clean rebuild

**What we are doing.** **Hardening** reduces what is reachable and who can change it. **Least privilege** gives an account only the actions it needs. **Rotation** replaces a credential at its issuer and consumers, verifies the replacement and revokes the old credential. An **audit** compares actual state to the accepted configuration. A **rebuild** installs a fresh trusted system, restores selected verified data, and re-establishes service and authorisation.

**Why.** The kit's admin endpoints can change subscriber records and send SMS. Its telemetry, backups and database ports also reveal or store sensitive state. Password SSH on a reachable host is routinely guessed within days. The rebuild runbook starts with key-only access and a known-good baseline before reconnecting the test network. A healthy dashboard alone cannot establish host trust.

**Before you start.** Take section 12.10's verified second copy and keep a console path to each server before changing SSH or firewall policy. Keep the live-core owner and credential keeper in the window. Know the approved management sources and roles from Chapter 2 and, when using separate nodes, Chapter 11. Use the documented inventory to identify the relevant issuer and every consumer.

**Steps.**

1. Review effective access on every node. A **listener** is a socket through which a program receives new connections. Use the kit host audit from the elected admin console. Compare addresses, processes and ports with your reviewed role policy, including direct LAN Services, hub tunnels and any exceptions for forwards. Read the output privately.

   ```bash
   # on each trusted host, at the administrative console
   sudo sshd -T | rg '^(passwordauthentication|kbdinteractiveauthentication|permitrootlogin|pubkeyauthentication) '
   sudo ss -lntup
   sudo nft list ruleset
   sudo bash "$KIT/cloud/k8s-base/node-audit.sh"
   ```

   You should see `passwordauthentication no`, `kbdinteractiveauthentication no`, `permitrootlogin no` and `pubkeyauthentication yes` for the reviewed configuration. The role and installed policy determine the listener and firewall outputs. Require the audit to exit zero and account for every warning and baseline difference before acceptance. Context-dependent SSH rules are checked with the actual client/user combination if present. From the workstation, prove a second key session while the console is open, then confirm that password authentication is denied:

   ```bash
   # on your workstation, using the approved console-backed test window
   ssh -o BatchMode=yes -o PreferredAuthentications=publickey "$LAB_USER@$CORE_NODE_IP" true
   ssh -o PubkeyAuthentication=no -o KbdInteractiveAuthentication=no \
     -o PreferredAuthentications=password -o NumberOfPasswordPrompts=0 "$LAB_USER@$CORE_NODE_IP" true
   ```

   The first exits zero. The second should fail with `Permission denied` and show only approved method(s). A timeout is evidence about reachability. Inspect database endpoint exposure and apply role-scoped access from the earlier chapters. Remember that Grafana administrative access, the Prometheus lifecycle API, Alertmanager, Loki writes, Ops and the mirror endpoint each have a different trust scope. Monitor API permissions and package updates along with SSH. Limit credentials and unsanitised logs to their operator context.

2. Rotate the Grafana account through its authenticated settings. Verify the new login in a separate browser session and update the keeper's copy. Review the Grafana bootstrap Secret separately if you expect a rebuild. Ops reads its Basic credentials from the Secret `netlabs5g-ops-auth` through environment variables at process start. The alert webhook bearer comes from `netlabs5g-alert-token` in Ops' environment and the same named Secret mounted as a file in Alertmanager. Roll both during one alert maintenance window. The following command creates high-entropy hexadecimal values in a private temporary shell scope and patches only the relevant Secret fields. Disable shell tracing before running it. Use the same private terminal to store the newly generated Ops password in the credential manager. Kubernetes **Secret** fields still need access controls at the API and in backups.

   ```bash
   # on the trusted core server, verified context, approved alert and login rotation
   (
     set +x
     set -euo pipefail
     umask 077
     mkdir "$HOME/ch12-rotation"
     openssl rand -hex 24 | tr -d '\n' > "$HOME/ch12-rotation/ops-password"
     openssl rand -hex 32 | tr -d '\n' > "$HOME/ch12-rotation/alert-token"
     python3 -c 'import json,sys; print(json.dumps({"stringData":{"password":sys.stdin.read()}}))' \
       < "$HOME/ch12-rotation/ops-password" |
       kubectl -n monitoring patch secret netlabs5g-ops-auth --type=merge --patch-file=/dev/stdin
     python3 -c 'import json,sys; print(json.dumps({"stringData":{"token":sys.stdin.read()}}))' \
       < "$HOME/ch12-rotation/alert-token" |
       kubectl -n monitoring patch secret netlabs5g-alert-token --type=merge --patch-file=/dev/stdin
     kubectl -n monitoring rollout restart deploy/netlabs5g-ops deploy/alertmanager
     kubectl -n monitoring rollout status deploy/netlabs5g-ops --timeout=180s
     kubectl -n monitoring rollout status deploy/alertmanager --timeout=180s
   )
   ```

   `umask` keeps the directory and files private. `tr` removes the generator's terminating newline so the complete credential fits both consumers' expectations. Each Python line reads a value from standard input, emits a JSON merge patch and passes it to the API without a password in the process command line. The patches preserve other keys, such as the Ops username. Expect two `patched` responses and two successful rollouts. Copy the password into the approved keeper without printing it in a shared terminal. After successful login and webhook tests, dispose of the private transfer copies per your lab procedure. Alertmanager loses its in-memory silence and notification state on pod replacement, so recheck the alert window and configuration. Check the old login fails and use section 12.6 for the fresh webhook. For that exercise use **simulated**, then **conducted** and **OTA** under the same isolation and mode rules, preserving the FDD carrier pair or TDD direction pattern. For a 7.2x cell require section 12.9 at physical bring-up.

   > **Not verified in our lab:** Verify both consumers accept the rotated credential and repeat the live webhook test.

3. Rotate the remaining credentials at their actual owners. For SSH, add the new public key to the named roles, prove a second session, then remove the retired key from every server and check access again. For WireGuard, rotate hub and site keys, redistribute the corresponding public keys, then re-enrol by Chapter 11 and check each handshake and N2 route. Regenerate management/API credentials and the kubeconfig at their issuer as applicable. For the backup bearer, change the mirror Secret and every authorised pull client together and rerun a verified second-copy download. For age, keep the previous offline decryption identity for still-retained days, use step 12.10.1 to enrol a new public recipient, and test a new backup with its new identity. For subscribers, pair new SIM authentication material with its provisioned record on both stores according to Chapters 8 and 9. Changing only a PLMN, telephone number or subscriber identity does not replace the card authentication key. Never migrate an old credential into a new trust boundary just to make an early test pass.

4. Audit the monitoring wiring. Check the scrape status and error for each target, query each panel through its own data source, verify Grafana and Ops routes, and compare the live site ConfigMap with the reviewed registry. The following requests read live state from the LAN.

   ```bash
   # on your workstation, direct LAN; keep output private
   curl -fsS "http://$GRAFANA_IP:3000/api/health"
   curl -fsS "http://$PROMETHEUS_IP:9090/api/v1/targets?state=active" |
     python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["status"]=="success"; [print(t["labels"]["job"],t["labels"].get("site",t["labels"].get("nf","")),t["health"],t["lastError"]) for t in d["data"]["activeTargets"]]'
   curl -fsS "http://$OPS_IP/healthz"
   # on the core server, reviewed registry from the LAN stage
   kubectl -n monitoring get cm netlabs5g-sites -o json |
     python3 -c 'import json,sys; d=json.load(sys.stdin)["data"]; r=json.load(open(sys.argv[1])); assert json.loads(d["registry.json"])==r; print("registry matches"); print(d["targets.json"])' \
     "$HOME/ch12-monitoring/stage/sites/registry.json"
   ```

   Expect Grafana's database health `ok`, a row per active scrape, Ops `ok` and `registry matches`. Evaluate panel queries in their own backends using section 12.3, check working links and every Ops route using section 12.7, and spot-check `netlabs5g_site_info`, `max(gnb)`, `sum(netlabs5g_gnb_up)` and `sum(netlabs5g_gnb_emulation_up)` for the selected mode and the enrolled population. Configuration for optional paths can produce expected gaps. Keep actual evidence of the required paths, including a fresh RAN read-back in mode order as in section 12.5.

5. Rehearse this rebuild sequence on trusted clean hosts. If a system is suspect, isolate it and protect the known-good copies. Prepare the new hosts and restricted firewall from the console, establish key-only SSH and a reviewed baseline, then apply Chapter 2's cluster and transport gates. Rebuild in dependency order: base networking and storage, databases, Open5GS, IMS/SMSC, then monitoring/backup and optional RIC. Import only reviewed content using the confirmed restore path, then verify counts, re-provision or rotate credentials, and re-enrol the transport. Keep old cluster credentials and runtime state out of the new installation. Have the operator check AMF-to-gNB association and data first with the simulator, next with a conducted link and then OTA. Add one authorised site at a time. For FDD verify both carrier directions. For TDD verify the configured UL/DL pattern and the scheduling gate. For 7.2x also prove timing and counter health before accepting traffic. Return voice, video and SMS only after their individual Chapter 9 gates. Record the reviewed source revision and retest the backup schedule.

**Check.** Require the intended key-only login, scoped listeners, reviewed audit results, a verified backup, replacement credentials working at each consumer, and explicit revocation of each retired credential. Verify fresh service using a reserved subscriber on the rebuilt system before reconnecting routine users.

**If it goes wrong.** Locked out → use the pre-tested console and fix effective SSH policy there. Audit sees an unexplained listener or CPU consumer → stop at the host gate and investigate with a trusted operator. After a deployment the app still accepts old credentials → check the actual pod, Secret reference and restart. New Grafana account fails after recovery → determine whether it is reading restored Grafana state or initialising from its bootstrap Secret. Never loosen the firewall merely to make an audit pass.

> **With an AI agent.** Supply only policy, public manifests and redacted audit output. Permit local analysis of code and config. Keep private keys, authentication values and the host console with the operator.
>
> ```text
> Inventory SSH, cluster, Ops, alerting and backup credential consumers from the
> configuration. Identify the checks that prove new access and retired access.
> List unexpected listeners and rule differences without exposing private values.
> ```
>
> The operator makes the changes and verifies the exact login, target and service gates.

## 12.12 Capture first, then test one boundary

**What we are doing.** A **gate** is an observation that must pass before testing the next boundary. A **capture filter** selects packets as they are recorded. **N2** carries **NGAP (Next Generation Application Protocol)** between gNB and AMF on **SCTP (Stream Control Transmission Protocol)** port 38412. It carries **NAS (Non-Access Stratum)** signalling between UE and core. **N3** carries **GTP-U (GPRS Tunnelling Protocol, user plane)** in **UDP (User Datagram Protocol)** port 2152 between gNB and UPF. N4 carries PFCP on UDP port 8805, by which the SMF installs packet-processing rules in the UPF. **N6** takes packets from the UPF towards the selected data network.

**Why.** Establish the last good boundary before restarting. A missing NAS request and a successful PDU session with no downstream packets need different fixes. A restart can briefly cure both and erase the clue. Compare one new variable per run, use separate output files, and restore the original setting if it fails to improve the specific gate. A configuration change at both ends can otherwise obscure the cause.

**Before you start.** Name one reproducible action and its success case. Use a reserved subscriber, isolated captures, common UTC timestamps and a private output directory. Know what else shares the interface, modem, core and recipient. Capture only on an authorised host and record losses reported by the recorder itself. Packet paths can include subscriber identifiers, DNS queries and application content. Apply Chapter 0's sanitising rules before sharing excerpts. Use the decision tree to find the first missing observation.

![Figure 12-4: Troubleshooting decision tree from the process to the media path](images/diagrams/ch12-troubleshooting-tree.svg)

*Figure 12-4: Locate the first failed boundary. Keep the original packet file and change one variable before the next run.*

**Steps.**

1. Write the evidence record before touching a running process. Include UTC start time, affected site/test UE, selected band and duplex/pattern, a privately recorded test identifier, build reference, exact symptom, and the last known passing gate. **UTC (Coordinated Universal Time)** is the common clock reference here. Record reported clock synchronisation on each participating host. Set the Grafana time range to cover the incident and collect the AMF, SMF and site logs with their existing timestamps. Combine these with the capture times. Ordinary OAI text lines may have no timestamps. A scheduler marker can give logical time without proving wall time. Record that limitation.

   ```bash
   # on the RAN host, one new directory per observation
   umask 077
   mkdir "$HOME/ch12-fault"
   date -u +%FT%TZ | tee "$HOME/ch12-fault/start-utc.txt"
   ip -o route get "$AMF_N2_IP"
   ip -o route get "$UPF_N3_IP"
   printf 'capture interface from lab.env: %s\n' "$RAN_CAPTURE_IF"
   ```

   You should see a UTC timestamp and the expected interface after `dev` on both routes. If NG and N3 go out different interfaces, capture each independently. Set `RAN_CAPTURE_IF` from the routing result for each capture terminal. For WireGuard capture on the interface with the **inner** N2/N3 packets, before tunnel encryption. For a same-host gNB and core, use the actual loopback or virtual interface from the route. The box running the UE may still have its own LAN route, so prove the packet crossed N3. For 7.2x, N2 and N3 still use the core-facing interface. The `FH_IF` NIC is the O-RU fronthaul and needs section 12.9's separate evidence.

2. Start the capture before the test. `dumpcap` is the recorder and uses a filter before writing. It does not need `tshark`, the command-line protocol analysing tool, to record packets. The launcher may already have a suitable capture. Its exact output redirection is:

   ```bash
   sudo dumpcap -q -i "$CAP_IF" -f "sctp port 38412 or udp port 2152" -F pcap -w - > "$RUN/n2n3.pcap" 2>/dev/null & CAP_PIDS+=($!)
   ```

   It captures on the selected interface, picks N2/SCTP and N3/UDP, selects classic pcap, writes to standard output, sends that stream to the run file, and remembers the recorder PID. Its errors are hidden by the redirection. Use an independent foreground recording when you need the missing interface or the actual recorder status. The shell opens the output file as your user before `sudo` starts the recorder. The exclusive output scope keeps an earlier observation intact.

   ```bash
   # on the RAN host, only when there is no suitable owned capture
   ( set -o noclobber
     sudo dumpcap -i "$RAN_CAPTURE_IF" -f 'sctp port 38412 or udp port 2152' \
       -a duration:120 -F pcap -w - > "$HOME/ch12-fault/n2n3.pcap"
   )
   ```

   You should see the capture start on the intended interface and a nonzero packet count after the test. `-a duration:120` stops this recorder after two minutes. Ctrl-C in this terminal ends it earlier. During the recording use these mode-specific probes in order:

   1. **Simulated.** Start the twin in section 12.5 with the simulator server flag and a reserved software subscriber. Capture N2/N3 on the gNB-to-core route. RFsim TCP 4043 sees samples, so its packets cannot substitute for N2/N3. With UERANSIM for core-only investigation use its in-cluster route and a dedicated Chapter 3 subscriber. To distinguish failure before core access, inspect both software modem logs.
   2. **Conducted.** Keep the protected cabled paths or closed shield box and Table 12-1's approved gains. For a controlled test repeat the same registration and ping or call as in simulation. Require clock/sample continuity first. For 7.2x confirm the PTP and C/U-plane gates from section 12.9.

      > **Not verified in our lab:** Confirm the first cabled capture against the fixture’s clock and sample gates and the same traffic gates as in simulation.
   3. **OTA.** Repeat with the authorised cell and exact antennas/fixture removal recorded. Inspect the survey and receive power if access fails. Use the same test subscriber and service where available.

   For FDD confirm both paired directions. For TDD verify that the gNB and UE agree on the band, spacing, random-access configuration and direction pattern. A short recording can catch several scheduling periods yet miss a registration attempt. Wait for the planned UE attach/retry or repeat the attempt once under observation.

3. Check format, retain the original and analyse a new raw-IPv4 copy. `pcapng` is a different packet archive format. The four-byte **magic number** identifies the file encoding and fractional timestamp units. On a little-endian capture host, nanosecond classic pcap begins with `4d 3c b2 a1` and microsecond classic pcap with `d4 c3 b2 a1`. A nanosecond is one thousandth of a microsecond.

   ```bash
   # on the RAN host once the capture is closed; use the owned run's file path if reusing it
   od -An -N4 -tx1 "$HOME/ch12-fault/n2n3.pcap"
   sha256sum "$HOME/ch12-fault/n2n3.pcap" > "$HOME/ch12-fault/SHA256SUMS"
   python3 "$KIT/book/tools/ch07-pcap-raw.py" \
     "$HOME/ch12-fault/n2n3.pcap" "$HOME/ch12-fault/n2n3-raw.pcap"
   python3 "$KIT/tools/n2nas.py" "$HOME/ch12-fault/n2n3-raw.pcap" 0 0
   ```

   You should see one of the two byte patterns, `PASS: RAW IPv4 output header ready; input unchanged`, and a positive converted IPv4 packet count. `ch07-pcap-raw.py` removes Ethernet or Linux-cooked link headers and preserves the packet timestamps in a new file. For `n2nas.py` the second argument is the earliest Unix epoch second, with 0 reading the whole file. The third is the number of following payload bytes to print as hex. Using 0 omits that payload display. The raw pcap still contains the bytes and remains private.

   `n2nas.py` reads SCTP DATA chunks and scans for readable NAS message-type bytes. It recognises `RegReq`, `RegAccept`, `RegComplete` and may print `PDUEstReq` or `PDUEstAccept` under NAS transport. It recognises classic little-endian nanosecond and microsecond captures. **NEA0** is the test null NAS cipher, meaning no confidentiality encryption of the protected NAS body. Heuristic scanning can find coincidental bytes and does not perform full NGAP/NAS decoding, fragment reassembly or identity correlation. Use the AMF log and packet direction together. An empty result may mean encrypted NAS, wrong link type, wrong interface, or genuinely no request. An accepted registration alone does not demonstrate a PDU session.

4. Look deeper only at the failed boundary. These optional tools run on the retained packet or log evidence:

   - `tools/decode-n4n3.py` reads a classic little-endian raw-IP or simple Ethernet pcap from the UPF vantage point. It prints PFCP session establishment/modification/deletion and selected **IEs (information elements)**. A **PDR (Packet Detection Rule)** identifies traffic, a **FAR (Forwarding Action Rule)** tells the UPF what to do with it, and a **QER (QoS Enforcement Rule)** controls its treatment. QoS refers to the agreed handling of traffic. **QFI (QoS Flow Identifier)** identifies the QoS flow within a session. **TEID (Tunnel Endpoint Identifier)** identifies a tunnel endpoint. The script also tallies GTP-U by endpoint, TEID and QFI. It ignores PFCP heartbeats in the session printout. Its direction label is a historical WireGuard heuristic. In a different topology use the outer source/destination against your actual gNB and UPF addresses. It always divides the fractional timestamp by 1,000,000, so use microsecond capture timestamps for timeline work with this tool. The following command captures at the IMS UPF pod's shared network interface by using the `pcscf` container. Confirm that this image has the tools and that the intended traffic goes through `eth0`. The default Internet UPF is a separate endpoint.

     ```bash
     # on the core server, operator-approved isolated IMS test
     kubectl -n ims exec deploy/ims-core -c pcscf -- sh -c 'command -v tcpdump && command -v timeout'
     umask 077
     mkdir "$HOME/ch12-n4"
     kubectl -n ims exec deploy/ims-core -c pcscf -- timeout -s INT 90 \
       tcpdump --time-stamp-precision=micro -i eth0 -s 0 -U -w - 'udp port 8805 or udp port 2152' \
       > "$HOME/ch12-n4/n4n3.pcap"
     od -An -N4 -tx1 "$HOME/ch12-n4/n4n3.pcap"
     python3 "$KIT/tools/decode-n4n3.py" "$HOME/ch12-n4/n4n3.pcap"
     ```

     The tool check prints both executable paths. Run the agreed session or media action while this capture is open. The inner `timeout` can end with status 124 at its time limit, so check the final file and packet summary. The pcap should start `d4 c3 b2 a1` on a little-endian writer. Expect a session message such as `SessEstabReq` if the session was initiated there, followed by the `GTP-U packets (direction, src, dst, TEID, QFI): count` heading and one or more tuples if packets flowed. If the filter or capture cannot run in this container, use the authorised capture point from Chapter 9. Compare both forwarding directions and endpoint ownership.

     > **Not verified in our lab:** Confirm the capture executable and supported timeout and timestamp options in your staged IMS image.
   - `tools/n3rtp.py` tallies media candidates on the IMS UE subnet and non-IPv4 inner data, including the symptom of an extra **SDAP (Service Data Adaptation Protocol)** octet before the IP header. **RTP (Real-time Transport Protocol)** carries media inside UDP. This older helper does not fully validate an RTP header. Its label `RTP (well-formed)` comes from a structural and port heuristic. The original command takes raw pcap and seconds back from the current clock. Its source hardcodes the old gNB IP. Use Chapter 9's adapter, which adapts the lab address and optionally computes the window from the last packet. A count of zero during a data-only simulation is expected because there was no IMS call.

     ```bash
     # on the RAN host or workstation where the authorised raw pcap is stored
     python3 "$KIT/book/tools/ch09-media.py" n3rtp "$HOME/ch12-fault/n2n3-raw.pcap" --seconds-back 90 --replay
     ```

     You should see `RTP (well-formed):` and `malformed (non-IPv4 payload):`. Confirm the selected observation covers the call itself, and compare UL and DL tuples with the SIP signalling and the Chapter 9 media checks. SIP signalling opens and tears down the call. A connected call with a populated counter in only one direction is a useful lead.
   - `tools/oai_ue_stats.py` reads a gNB log and summarises measurements per RNTI. Its arguments are the gNB log, run start, window start, and window end, the last three in `HH:MM:SS` on the same day. Its reconstruction adds 8 seconds to the assumed run start and then 1.28 seconds per `Frame.Slot` line. In a stalled or accelerated simulation that is no substitute for observed wall time. A wrap across midnight invalidates this window selector. Use a bounded single-modem log and at least three samples. A **MAC byte counter** on the gNB measures scheduled/transferred bytes at that layer and includes a different scope from application payload.

     ```bash
     # on the RAN host after the observed run; select the exact log and times from the private record
     read -r -p 'Absolute path to the observed gNB log: ' ch12_gnb_log
     read -r -p 'Run start, window start, window end (HH:MM:SS, separated by spaces): ' ch12_run_start ch12_window_start ch12_window_end
     python3 "$KIT/tools/oai_ue_stats.py" "$ch12_gnb_log" "$ch12_run_start" "$ch12_window_start" "$ch12_window_end"
     ```

     You should see `RNTI`, sample count, out-of-sync count, range/average for RSRP, UL SNR, PH, DL/UL MCS and BLER, and a MAC byte difference if at least two samples had MAC counters. Compare just the same direction, load and mode. With a counter reset, an end-minus-start difference can be meaningless. It does not produce a true per-application rate.
   - `tools/watch_ue.py` follows **new** records of a growing raw IPv4 capture from end of file. It scans N2 with a NAS heuristic for all visible UEs. It filters N3 by the actual selected subscriber's two assigned addresses, then prints SIP, DNS and selected other activity. **DNS (Domain Name System)** resolves names to network addresses. The script stops about 25 seconds after the first matching outgoing INVITE or at its time limit. Run Chapter 7 section 7.13's converter with `--follow` in a separate terminal first. Keep both commands on the same approved capture and trigger the action only after the watcher opens. For two addresses on a software UE, read them from its tunnel interfaces and cross-check the corresponding SMF DNN/session logs. For the phone, get the address pair from its private Chapter 9 session evidence, not a previous run.

     ```bash
     # on the RAN host, once the authorised test capture is being written
     python3 "$KIT/book/tools/ch07-pcap-raw.py" "$HOME/ch12-fault/n2n3.pcap" \
       "$HOME/ch12-fault/n2n3-live-raw.pcap" --follow
     # on the RAN host, another terminal, only for an IMS-capable test subscriber
     read -r -p 'Current IMS and internet session IPv4 addresses, separated by a space: ' ch12_ims_addr ch12_data_addr
     python3 "$KIT/tools/watch_ue.py" "$HOME/ch12-fault/n2n3-live-raw.pcap" "$ch12_ims_addr" "$ch12_data_addr" 2
     ```

     You should see `watching` with the selected file and addresses. For a placed call expect `N3  UL SIP INVITE` and look for the reply. A data exercise may show an UL DNS query. If the output says `NO INVITE from the handset in the window`, establish whether a call was attempted on the IMS session at all. Stop the follower after the bounded sample, keep it as a derivative, and compare the input hash after its writer has closed. Do the physical modes only after their radio or fronthaul checks. For n78 align interpretation of the gap between UL and DL with the configured slot opportunities. For n1 independently follow both directions of the frequency pair. These parsers do not infer duplex from packets.

5. Pick the first failing item from the table. Give yourself exactly one falsifiable prediction, for example, “After fixing the UPF advertised route, N3 packets with this TEID will pass in both directions.” Take a new bounded capture before the change. Keep the old file. Verify the successful boundary and the next one before returning to the end-to-end test. The list is drawn from the kit's fault register and includes radio, core, traffic and observation failures. It is an ordered triage selection, with no claim about frequency of occurrence.

   Table 12-6: Thirty kit faults and pitfalls with the first check or repair, grouped by layer.
   | Layer / fault | Symptom | Cause from the kit | Fix or next gate | Chapter |
   |---|---|---|---|---|
   | Platform P3 | kubectl tries localhost:8080 | Missing kubeconfig | Restore the approved user kubeconfig and confirm the intended context | 2 |
   | Platform P7 | Potential node/pod networking overlap caught during planning | Default Calico pool conflicts with an underlay | Pick the planned distinct pod CIDR before building | 2, 11 |
   | Platform R10 | `Timestamp … in the past` flood | CPU stuck at low clock in the reported supply state | Verify correct power and steady CPU clock before timing tests | 6, 12 |
   | Transport O7 | N2 SCTP association never completes | Service traffic policy Local while the path and endpoint are on different nodes | Use the reviewed Cluster policy and re-test NG Setup | 3, 11 |
   | Transport O10 | N2 disappears after minutes of idle | Established SCTP connection-tracking timeout on the host | Check the approved timeout on every relevant node | 2, 3 |
   | Transport T4 | Only uplink traverses the tunnel | Return sources excluded by WireGuard AllowedIPs | Confirm the correct peer source ranges and inbound replies | 2, 11 |
   | Transport T5 | Return packets disappear at the worker | No route back to site/tunnel network | Install the planned persistent return route and re-test | 11 |
   | Transport T6 | Small packets work and larger packets hang | Effective **MTU (maximum transmission unit)** reduced by GTP-U and WireGuard headers | Measure supported size and use the tested smaller UE MTU for that path | 2, 7, 11 |
   | Radio R2 | Modem abort on transform size | `-E` selected three-quarter sampling for an unsuitable profile | Drop `-E` for the reported setup and verify sample/grid match | 6 |
   | Radio R3 | More than 17,000 RX overruns on n78 trial | TDD switching/driver limit in the tested bladeRF arrangement | Check sample continuity and supported switching, or qualify another radio/band | 5, 6 |
   | Radio R4 | Handset cannot see n78 | Antennas lack the 3.6 GHz coverage for that experiment | Match the entire RF path to the planned band | 5, 6 |
   | Radio R8 | SIB1 cannot be decoded | In-band interference on early control resources at the tested carrier | Survey both directions and use a coherent, quiet authorised carrier | 5, 6 |
   | Radio R9 | MCS 0 with 3–7% BLER | Clipping with the tested low digital backoff and low RX gain | Recheck backoff and receive calibration on the reproduced setup | 6, 7 |
   | Radio R11 | bladeRF drops off USB | Suspected heat/power sensitivity at high TX gain | Check cooling/power and qualified attenuation, then continuity | 6, 12 |
   | Radio R12 | Opening a board kills the gNB | Probe resets USB | Inspect board inventory while the modem is stopped | 6 |
   | Radio R13 | `PDSCH is overlapping CORESET` | Initial control grid overlaps with the reported index | Verify the selected SSB/CORESET grid. The n1 example uses index 7 | 5, 6 |
   | Radio R16 | Process present, no SSB | Scheduler stalled, underlying cause unresolved in the recorded case | Preserve a bounded log, check `Frame.Slot`, then supervised recovery | 6, 12 |
   | Access X5 | Simulator gNB and UE both wait for TCP 4043 | Inherited server address set both up as clients | Use list syntax and indexed server flag on gNB, then check listener | 4, 6, 7 |
   | Access H1 | Phone sends no PRACH | Carrier-profile gate for the earlier home network identity | Verify phone/SIM profile and the Chapter 8 test PLMN | 8 |
   | Access H3 | Data absent after attach | APN saved under a different MCC/MNC | Select the `internet` APN for the test subscriber and verify PDU setup | 8 |
   | Access H6 | Phone silent after cell outage | Scanning backoff | Verify recovered cell first, then refresh the test handset's scan | 8, 12 |
   | Core O4 | Sessions time out and PFCP flaps | PFCP through a virtual Service path disrupted heartbeats | Check headless resolution and fresh associations after UPF/SMF recovery | 3, 12 |
   | Core O9 | Session up, no traffic | UPF advertised an unreachable pod address | Verify N3 advertise address is reachable and both tunnels carry data | 3 |
   | Core O11 | Phone re-registers about every two minutes | First GUAMI produced a temporary identity for a different PLMN | Use the cell PLMN first in the AMF GUAMI list and retest | 3, 8 |
   | Core O12 | Ten-second Service Requests after SMF replacement | AMF kept session state for the old SMF pod IP | Wait for SMF/PFCP, then restart AMF and re-associate gNB | 3, 12 |
   | Core U5 | `Bad constructed NAS message` with five UEs | Multi-UE NAS race in the tested UERANSIM 3.2.6 process | Run one UE per process with distinct identities and verify session/interface bindings | 3, 4 |
   | IMS I1 | IMS sessions deleted following PFCP trouble | ClusterIP used for PFCP to the IMS UPF | Restore the headless route, then recover SMF, AMF and gNB in order | 9, 12 |
   | IMS D8 | Calls connect, no audio, media timeout | Unexpected extra SDAP octet at the UPF | Verify QFI/SDAP direction in the trace and the Chapter 9 patch | 9 |
   | E2 X7 | KPM subscribes but reports nothing | Incorrect one-byte slice identity handling | Verify the four-byte encoding change and capture valid indications | 10 |
   | Evidence M4 | Implausible media timings | Nanosecond capture read with microsecond conversion | Inspect magic and use a tool that handles the declared units | 7, 9, 12 |

   **CORESET (Control Resource Set)** is the radio grid area carrying downlink control. **PDSCH (Physical Downlink Shared Channel)** carries scheduled downlink data. An **APN (Access Point Name)** is the phone's data-network profile, which selects the 5G DNN. **MCC/MNC (mobile country/mobile network code)** are the two parts of a PLMN. **GUAMI (Globally Unique AMF Identifier)** identifies the AMF and includes the PLMN. A **connection-tracking timeout** defines how long a host retains firewall or translation state for an idle flow.

**Check.** Require a time-bounded original file and fingerprint, the first absent or degraded gate, a justified single change, and a fresh passing capture/test. For a core-only control require a fresh PDU session and bound packets. For simulator, conducted and OTA runs record that gate in the appropriate mode. For an IMS fault require registration, signalling and both media directions. Compare playback/receipt with the transport evidence when that is the service under investigation. Keep the FDD pair or TDD pattern and any physical fronthaul lock in the accepted record.

**If it goes wrong.** No packets in a file with an open session → check capture interface, namespace and filter before changing RF. Positive N2 but no N3 → correlate session acceptance, advertised address, TEIDs and bound packet source. No probe series → confirm scrape and label matching before treating it as a zero. A syntactically valid capture with implausible durations calls for the magic and clock check before any performance conclusion.

> **With an AI agent.** Provide the small sanitised excerpt, recording format, chosen profile and failed gate. Permit local parsing of the scrubbed derivative. Preserve the original with the operator.
>
> ```text
> Trace the selected test from cell search to its first missing boundary.
> Check link type, timestamp resolution and label scope. Give the single next
> observation that would distinguish the two remaining explanations.
> ```
>
> Choose and verify the next experiment yourself. Give no network change or transmitter permissions.

## 12.13 Chapter gates, terms and hand-off

- [ ] The target list gives fresh scrapes for every required endpoint. Exercise each configured Grafana panel with known traffic or its documented prerequisite, and use Loki Explore for the same event.
- [ ] Record idle, active, degraded and recovered samples in simulation. Keep physical mode acceptance, duplex and the selected waveform separate in the run notes.
- [ ] Every checked rule has a firing fixture. A controlled live alarm drives Alertmanager, the test-only Ops/SMSC job and the resolved job. Record which delivery modes passed.
- [ ] When Longhorn monitoring is enabled, each manager target is UP and the expected volumes publish robustness. The offline cases pass. Record pending, firing, Ops/SMSC dispatch and recovery for the agreed disposable-volume drill, or record that only the fixture was exercised.
- [ ] When the registration probe is enabled, its identity is reserved, the manual and scheduled runs pass through N6 and de-register, and suspend/resume works. Both AMF rules pass the probe-only contamination cases. The selected evaluator reports fresh success or the correct overdue stage.
- [ ] An independent encrypted copy restores into temporary databases, every required row passes and the scratch namespace disappears.
- [ ] The selected SSH and role-access gates pass. Retired credentials fail and replacement credentials work on each consumer.
- [ ] The exact gNB binary contains the reviewed Msg3 fix. Watchdog decision tests pass. N2/N3 evidence and the normal access gate survive a planned recovery.
- [ ] The reviewed snapshot, image lock and actual artefact inventory agree.

Use this chapter for the daily operating order, image archives, monitoring and backups. Use [Appendix B](appendix-b-symptom-index.md) to start from a symptom. For exact deployed logic read the [monitoring manifests and services](../cloud/monitoring/), [backup code](../cloud/backup/), [RAN launcher](../ran/scripts/5g-up.sh) and [Msg3 patch](../ran/oai/patches/gnb-msg3-phr-loop.patch). Use the OAI checkout for `nr_bandtable[]`, `doc/analog_beamforming.md`, `doc/ORAN_FHI7.2_Tutorial.md` and the source context in section 12.9.

### 12.13.1 Terms introduced in this chapter

- **5G core, network function (NF)** — subscriber and traffic system, and one component within it.
- **AMF, SMF, UPF, PCF** — access/mobility, session management, user-plane forwarding and policy functions.
- **OAI, gNB, UE, RAN, NR, PHY** — OpenAirInterface software, base station, subscriber device, radio access network, New Radio interface and waveform-processing layer.
- **FDD, TDD, DL, UL, SDL, SUL** — paired frequencies, shared-time duplex, downlink, uplink and one-direction supplementary carriers.
- **RF, SDR, OTA, IQ, TCP** — radio frequency, software-defined radio, over the air, waveform sample components and ordered stream transport.
- **FR1, FR2, NTN, raster, phased array** — frequency ranges, non-terrestrial network, permitted tuning grid and antenna elements steering together.
- **O-RU, O-DU, split-8, 7.2x, fronthaul** — radio unit, distributed processing unit, alternate functional splits and radio-side transport.
- **dBm, dB, coupling loss** — power relative to 1 mW, ratio in decibels and loss between coupling antennas.
- **SCS, numerology, PRB, symbol, resource element** — tone spacing, numerology index, resource block of 12 tones, time position and tone-symbol unit.
- **Normal cyclic prefix, guard symbols, QAM, layer, code rate** — repeated waveform guard, unused scheduling positions, modulation, spatial stream and information fraction.
- **KPI, Mbit/s, SLO** — measured performance indicator, million bits per second and service-level objective.
- **SSB, SIB1, SIB8, PRS, PRACH, Msg3** — synchronisation block, access system information, warning system information, positioning reference signal, random access channel and third access message.
- **PLMN, MCC, MNC, PCI, TAC** — public mobile network ID, its country and network components, physical cell identity and tracking area code.
- **PDU session, DNN, APN, SST, SD, GUAMI** — UE data connection, data network name, handset data profile, slice type, slice differentiator and AMF identity.
- **IMSI, MSISDN, K, OPc, authentication AMF field, AUC** — subscription identity, telephone number, subscriber key, derived authentication constant, authentication-management value and authentication centre.
- **RNTI, MAC, CE, PHR, PH, HARQ** — radio identifier, scheduler/protocol layer, control element, power headroom report, power headroom and error-recovery process.
- **RSRP, SNR, CQI, BLER, MCS, DAC** — reference signal power, signal-to-noise ratio, channel quality index, block error rate, modulation and coding scheme and digital-to-analogue converter.
- **PUSCH, PDSCH, CORESET** — uplink and downlink shared channels and the downlink control grid.
- **E2, RIC, KPM, xApp, tenant** — RAN-controller interface, RAN intelligent controller, performance measurements, RIC app and separately identified user group/application.
- **PTP, grandmaster, RMS, DPDK, VF, NIC** — time protocol, reference clock, root mean square, user-space packet toolkit, virtual network function and network interface controller.
- **C-, U-, S- and M-planes** — fronthaul control, user samples, timing and management.
- **Metric, time series, label, counter, gauge, histogram** — sample, ordered samples keyed by dimensions, dimension, accumulated value, current value and cumulative sample ranges.
- **Prometheus, scrape, target, exporter, PromQL, recording rule** — metrics system, HTTP read, selected endpoint, metrics translation service, metrics query language and query saved as a series.
- **Grafana, dashboard, dashboard variable, data source, GUI** — query application, collection of panels, filter selector, backend connection and graphical interface.
- **Log, Loki, Alloy, LogQL, Explore** — timestamped event, log store, log shipper, log query language and Grafana query screen.
- **Alertmanager, prometheus-light, promtool** — notification router, separate critical evaluator and rule-test command.
- **Pending, firing, resolved, inhibition, silence** — qualifying, active, cleared, automatically muted and manually muted notification states.
- **Webhook, bearer token, Ops, SMS, SMSC** — event HTTP request, secret granting access to its presenter, admin app, text message service and its centre.
- **Kubernetes, namespace, pod, Deployment, DaemonSet, StatefulSet** — container orchestration, resource partition, running unit and three controllers for replicas, per-node pods and identity-preserving replicas.
- **Service, headless Service, NetworkPolicy, MetalLB** — endpoint abstraction, direct endpoint discovery, pod network restrictions and LAN service address announcement.
- **ConfigMap, Secret, kubelet, kube-state-metrics, node-exporter, cAdvisor** — config and credential objects, node agent and exporters for cluster objects, hosts and containers.
- **Ready, persistent volume claim, emptyDir, hostPath** — reported readiness, storage request, pod-lifetime mount and host-backed mount.
- **HTTP, HTTP Basic authentication, same-origin, SSH, port-forward** — web protocol, credential transport, browser origin validation, encrypted management access and forwarded local connection.
- **MongoDB, PyHSS, MySQL, InnoDB, IMS, VoNR, ViNR** — document database, home subscriber service, relational database, transaction engine, multimedia subsystem and voice/video over NR.
- **CronJob, init container, logical backup, dump, mirror, restore check** — scheduled job, ordered preparatory container, portable dataset, export, separate copy and test import.
- **age, public recipient, private identity, ciphertext, SHA-256** — encryption tool, encryption key, decryption key, encrypted bytes and content fingerprint.
- **Hardening, least privilege, rotation, audit, rebuild, listener** — reduction of access, minimum rights, credential replacement, state comparison, fresh installation and receiving socket.
- **High availability, WireGuard, handshake** — service continuity during failure, encrypted tunnel and peer establishment.
- **Image tag, digest, zstd, containerd** — mutable reference, content identity, compression tool and container runtime.
- **Packet capture, pcapng, magic number, UTC, capture filter** — recorded packets, alternate capture format, file signature, common time reference and packet selection.
- **NGAP, SCTP, NAS, SBI** — gNB/core application signalling, message transport, UE/core signalling and core service API.
- **N2, N3, N4, N6, UDP, GTP-U, PFCP, NEA0** — gNB signalling, gNB user plane, UPF control and data-network interfaces, datagrams, user tunnel, forwarding control and null NAS cipher.
- **IE, PDR, FAR, QER, QoS, QFI, TEID, MTU** — information element, traffic match, forwarding action, enforcement rule, traffic treatment, QoS-flow ID, tunnel ID and largest transmissible unit.
- **SDAP, SIP, RTP, DNS** — QoS flow mapping, multimedia signalling, media transport and name resolution.
- **RTT, p10, p50, p90, p95, le** — round trip, four percentiles including the median, and cumulative bucket bound.
- **Longhorn, replica, rebuild** — replicated block storage, one full data copy and recreation from an intact copy.
- **Volume robustness, volume state, PV, CSI** — copy and availability condition, attachment lifecycle, provisioned storage object and container storage driver interface.
- **DNS SRV record, cordon** — advertised service endpoint and port, and marking a Kubernetes node unschedulable for new pods.
- **UERANSIM, fresh-registration probe, MSIN** — software radio-link simulator, recurring new session and traffic test, and subscriber-specific suffix of the IMSI.
- **ICMP, TUN, Unix timestamp** — network control protocol used by ping, virtual layer-three interface and seconds since the Unix epoch.
- **PromQL subquery, UTC** — expression evaluated at multiple historical points, and shared time reference used for the probe fence.
- **Sparse file, PID, gate** — file with unallocated ranges, running process identifier and condition for proceeding.

### 12.13.2 Where we go next

Use Appendix A to identify the patch set for a rebuilt modem, Appendix B to look up a symptom, and Appendix E to retain the site, path and power-budget evidence. Keep the final run record with its image inventory and restore result. In the next incident start at the first boundary that no longer matches that record.

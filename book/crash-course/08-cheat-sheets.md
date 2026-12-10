# Lesson 8 — Cheat sheets

Keep this lesson open while you work. Every value is a `lab.env` default; change `lab.env`, not the commands.

## 8.1 Addresses and ports

Table 8-1: Machines, service addresses and ports.

| What | Address and port | Variable |
|---|---|---|
| Core server `core1` | `10.10.0.11` | `CORE_NODE_IP` |
| RAN host `ran1` | `10.10.0.50` | `RAN_HOST_IP` |
| AMF, N2 (NGAP) | `10.10.0.241`, SCTP 38412 | `AMF_N2_IP` |
| Internet UPF, N3 (GTP-U) | `10.10.0.242`, UDP 2152 | `UPF_N3_IP` |
| IMS UPF, N3 | `10.10.0.243`, UDP 2152 | `IMS_UPF_N3_IP` |
| Grafana | `10.10.0.244`, TCP 3000 | `GRAFANA_IP` |
| Ops | `10.10.0.245`, TCP 80 | `OPS_IP` |
| Loki | `10.10.0.246`, TCP 3100 | `LOKI_IP` |
| Near-RT RIC, E2 | `10.10.0.247`, SCTP 36421 | `RIC_E2_IP` |
| Backup mirror | `10.10.0.248`, TCP 8088 | `BACKUP_MIRROR_IP` |
| Prometheus | `10.10.0.249`, TCP 9090 | `PROMETHEUS_IP` |
| RF simulator | gNB listens on TCP 4043 | — |
| UPF to SMF, N4 (PFCP) | UDP 8805, inside the cluster | — |
| F1-C (only in a CU/DU split) | SCTP 38472, the 3GPP standard port | — |
| Internet UE pool and gateway | `10.45.0.0/16`, `10.45.0.1` | `INTERNET_POOL`, `INTERNET_GW` |
| IMS UE pool, P-CSCF | `10.46.0.0/16`, `10.46.0.1` | `IMS_POOL`, `PCSCF_IP` |

Table 8-2: Identities.

| What | Value |
|---|---|
| PLMN (MCC/MNC) | MCC `001`, MNC `01` (2 digits), written `001/01`; UERANSIM tests use `999/70` |
| IMSI = MCC + MNC + MSIN | SIM1 `001010000000101`, SIM2 `...102` (phones), SIM3 `...103` (software UE only) |
| SUPI | `imsi-` + IMSI, as in core logs |
| MSISDN (phone numbers) | SIM1 `100101`, SIM2 `100102`, SIM3 `100103` |
| ICCID | Printed on each card; read with `sim/read-all.pysh`; not used by the network |
| K, OPc, AMF field | Public test values `$SIM_K`, `$SIM_OPC`, `8000` |
| SIM `EF.AD` | `mnc_len` 2 |
| GUAMI (first entry) | PLMN `001/01`, AMF Region 2, Set 1 |
| TAC / TAI | TAC `1`; TAI = PLMN `001/01` + TAC `1` |
| Slice (S-NSSAI) | SST `1`, SD `000001` |
| DNNs | `internet`, `ims` |
| gNB IDs | `0xe00` lab gNB; `0xe0f` simulated test gNB |
| NR Cell Identity, PCI | `12345678`, `0` (OAI's sample NCI; it does not start with the gNB ID, see Lesson 1, section 1.9) |
| IMS domain | `ims.mnc001.mcc001.3gppnetwork.org` |
| Lab cell | Band n1 FDD, 15 kHz, 52 PRB (10 MHz), DL 2164.85 MHz, UL 1974.85 MHz |
| Software versions | Open5GS 2.7.5 (chart 2.3.4); Kubernetes 1.30.14; OAI `2026.w11` (`c1462838`); FlexRIC `6a595d8b` |

## 8.2 Commands by task

```bash
# on the core server: is the core healthy?
kubectl -n open5gs get pods -o wide
kubectl -n open5gs get svc open5gs-amf-ngap open5gs-upf-gtpu
kubectl -n open5gs logs deploy/open5gs-smf | grep 'PFCP associated'

# on the core server: every pod, and which pod is behind a Service name
kubectl get pods -A -o wide
kubectl -n open5gs get endpoints open5gs-nrf-sbi

# on the core server: what is the AMF doing?
kubectl -n open5gs logs deploy/open5gs-amf --since=5m

# on the core server: how many subscribers?
kubectl -n open5gs exec deploy/open5gs-mongodb -c mongodb -- \
  mongosh --quiet open5gs --eval 'db.subscribers.countDocuments()'

# on the RAN host: can I reach the AMF over SCTP?
ip route get "$AMF_N2_IP"
sudo ss --sctp -anp | grep ':38412' || true

# on the RAN host: did the simulated gNB connect to the AMF?
grep -a -o 'Received NGSetupResponse from AMF' "$HOME/ch04-rfsim/gnb.log"

# on the RAN host: does the software UE have data?
ip -4 address show dev oaitun_ue1
ping -n -c 4 -W 2 -I oaitun_ue1 "$INTERNET_GW"

# on the RAN host: which processes hold the CU, DU and RU?
pgrep -ax nr-softmodem
grep -E 'tr_s_preference|tr_n_preference|local_rf' "$HOME/ch04-rfsim/gnb.conf"

# on the RAN host: start and stop a real cell (authorised only)
taskset -c "$GNB_CPUS" "$HOME/.local/bin/5g-up" --plmn 00101 --serial "$SDR_SERIAL" \
  --tx-att "$TX_ATT" --backoff "$TX_BACKOFF_DB" --rxgain "$RX_GAIN"
5g-down

# on the core server: is the RIC receiving reports?
kubectl -n ric logs deployment/nearrt-ric -c xapp-kpm --tail=50
```

## 8.3 The faults you are most likely to meet

Table 8-3: Symptom, likely cause and first check. Manual Appendix B lists every symptom we recorded.

| Symptom | Likely cause | First check |
|---|---|---|
| Core pods crash-loop on first install | MongoDB still starting | Wait, then `kubectl -n open5gs get pods`; check the volume claim is `Bound` |
| AMF or UPF service has no external address | MetalLB pool, or the node's exclusion label | `kubectl -n metallb-system get pods`; Lesson 2, section 2.7 |
| `PFCP associated` repeating | SMF loses the UPF | `open5gs-upf-pfcp` must be headless (`CLUSTER-IP None`) |
| gNB never logs `NGSetupResponse` | N2 blocked, or PLMN, TAC or slice mismatch | SCTP test from Lesson 3, section 3.5; compare `gnb.conf` with the core |
| gNB and UE both wait on port 4043 | Simulator server and client roles swapped | gNB `serveraddr server`; UE `127.0.0.1` |
| Random access fails after Msg3 (in rfsim) | Receive-to-transmit time too short | `'--gNBs.[0].min_rxtxtime' 6`. On real radios, check uplink power and timing first |
| Registration rejected | IMSI, K, OPc or slice differ from the subscriber record | Compare the UE config or SIM with the record |
| `DNN_NOT_SUPPORTED_OR_NOT_SUBSCRIBED` | DNN or slice in the request is not subscribed | Phone APN `internet` for `001/01`; UE `dnn` and `nssai_sd` |
| `no PDU sessions to request configured` | The UE config has no session list | The `pdu_sessions` entry in `ue.conf` |
| Session accepted, no ping | N3 (UDP 2152) or PFCP rules | Ping `INTERNET_GW` first, then beyond; check PFCP |
| Phones send a Service Request every 10 s after a core restart | AMF holds the old SMF address | Restart AMF after SMF, then let the gNB reconnect |
| gNB timestamp errors on a laptop | CPU throttled by a weak power supply | Full-power charger; performance governor |
| Phone synchronises but never registers | SIB1 under interference | Survey again; move the carrier (manual section 5.9) |
| E2 setup fails | E2AP or KPM version mismatch | Both builds use `E2AP_V2` and `KPM_V2_03` |

## 8.4 Glossary

- **5G-GUTI** — The temporary identity the AMF gives a registered phone: the GUAMI plus a 32-bit 5G-TMSI.
- **5GC** — The 5G core network.
- **A1** — The policy interface from the non-RT RIC to the near-RT RIC. Not deployed here.
- **ADM, PIN, PUK** — The card's administration code (needed to programme it), the user PIN, and the PIN unblocking code.
- **AMF** — Access and Mobility Management Function: registers phones and talks to the gNB over N2. In SIM and subscriber records, “AMF” is also the Authentication Management Field (`8000`), which is unrelated.
- **APN / DNN** — The name of the data network a session reaches (`internet`, `ims`). Phones call it an APN.
- **ClusterIP** — A Service's stable virtual address inside the cluster, in `10.96.0.0/12`. kube-proxy forwards it to the current pod.
- **Container, image** — One program packaged with everything it needs; the package itself.
- **CoreDNS** — The cluster's name service: turns Service names into addresses.
- **CU, CU-CP, CU-UP** — Central Unit, and its control and user-data halves: RRC, PDCP and SDAP.
- **Deployment** — The Kubernetes object that keeps a pod running and replaces it if it dies.
- **DU** — Distributed Unit: RLC, MAC and scheduler, upper PHY.
- **E1** — The interface between CU-CP and CU-UP.
- **E2, E2 node, E2SM** — The RAN-to-RIC interface; the RAN component that offers functions over it; a service model defining one kind of function.
- **EF.AD** — The SIM file whose `mnc_len` tells the phone whether the MNC has two or three digits.
- **F1** — The interface between CU and DU. Inside `nr-softmodem` in this build.
- **FDD / TDD** — Separate uplink and downlink frequencies / one frequency shared in time.
- **FlexRIC** — The near-RT RIC implementation used here.
- **Fronthaul** — The link between the DU side and the RU: USB in split 8, Ethernet in O-RAN 7.2x.
- **gNB** — The 5G base station.
- **GTP-U** — The tunnel protocol carrying user packets on N3 (UDP 2152).
- **GUAMI** — The AMF's global identity: PLMN plus AMF Region, Set and Pointer.
- **Headless Service** — A Service with no ClusterIP; its name returns the pod's own address. Used for PFCP, SIP and Diameter.
- **Helm, chart, release, values** — The installer; its template package; one installed copy; the settings it fills in.
- **ICCID** — The number of the physical SIM card, printed on it; usually 19–20 digits starting `89`. Not used by the network.
- **IMEI** — The phone hardware's 15-digit identity; its first 8 digits are the Type Allocation Code.
- **IMS** — IP Multimedia Subsystem: the SIP network that provides calls and SMS.
- **IMSI** — The subscriber identity stored on the SIM.
- **K, OPc** — The SIM's secret key and derived operator key. Must match the core exactly.
- **KPM** — The E2 service model for key performance measurements.
- **Lower PHY / upper PHY** — The inverse FFT (transmit), the FFT (receive) and sample timing / coding, modulation and mapping onto resource elements. Split 7.2x puts the lower PHY in the O-RU; at split 8 both run on the host.
- **MAC, RLC, PDCP, SDAP, RRC** — The radio protocol layers above the PHY. MAC, RLC and PDCP stack bottom to top; SDAP (user data) and RRC (control) sit side by side on PDCP.
- **MCC, MNC** — Mobile Country Code (3 digits) and Mobile Network Code (2 or 3 digits); together the PLMN.
- **MetalLB, LoadBalancer** — Gives selected Services a fixed lab-LAN address (`10.10.0.240`–`250`) that machines outside the cluster can reach.
- **Monolithic gNB** — CU and DU in one process with no network interface between them.
- **MSIN** — The subscriber's number within the network: the IMSI after the MCC and MNC.
- **MSISDN** — The subscriber's phone number. Used by calls and SMS, not by registration.
- **Namespace** — A named group of Kubernetes objects, such as `open5gs` or `ims`.
- **Near-RT RIC** — The controller working between 10 ms and 1 s; hosts xApps.
- **NG Setup** — The gNB introducing itself to the AMF over N2.
- **NGAP** — The N2 protocol, over SCTP port 38412.
- **Node** — A machine in the Kubernetes cluster. The default build has one, `core1`.
- **Non-RT RIC, rApp** — The slower controller inside the SMO, and its applications. Not deployed here.
- **NR** — New Radio, the 5G radio technology.
- **NR Cell Identity (NCI)** — The cell's 36-bit identity, broadcast in SIB1; its leading bits are the gNB ID.
- **O-RU, O-DU, 7.2x** — O-RAN radio and distributed units, and the split between them inside the PHY.
- **O1** — The SMO's management interface. Not deployed here.
- **OAI** — OpenAirInterface: the gNB (`nr-softmodem`) and software UE (`nr-uesoftmodem`).
- **PCI** — Physical Cell Identity, 0–1007, carried in the cell's synchronisation signals.
- **PDU session** — A UE's data connection to one DNN.
- **PFCP** — The N4 protocol the SMF uses to programme the UPF.
- **PLMN** — The network code, MCC plus MNC; `001/01` is the test network.
- **Pod** — One or more containers sharing one network address. Its address, in `10.244.0.0/16`, changes whenever it is replaced.
- **RF simulator (rfsim)** — OAI's sample transport over TCP, replacing the radio.
- **RU** — Radio Unit: lower PHY plus the radio hardware.
- **S-NSSAI (SST, SD)** — A network slice: its type and differentiator.
- **SA** — Standalone: 5G radio with a 5G core and no 4G anchor.
- **SCTP** — The message transport used by N2 and E2.
- **SDR** — Software-defined radio: here, the RU's hardware part.
- **Service** — A stable name, and usually a stable address, in front of one or more pods.
- **SIB1** — The system information that tells phones how to access the cell.
- **SMF** — Session Management Function: creates sessions and programmes the UPF.
- **SMO** — Service Management and Orchestration. Not deployed here.
- **Split 8** — The cut at raw samples: all processing on the host, conversion in the SDR.
- **SQN** — The authentication sequence number that stops replayed challenges; a mismatch triggers resynchronisation.
- **SSB** — The synchronisation signal block a phone finds first.
- **SUPI, SUCI** — The permanent 5G subscriber identity (here the IMSI), and its concealed form sent before registration.
- **TAC, TAI** — Tracking Area Code; Tracking Area Identity (PLMN plus TAC). Not the IMEI's Type Allocation Code.
- **UE** — User Equipment: a phone or software UE.
- **UERANSIM** — A simulated gNB and UE for testing the core without a radio layer.
- **UPF** — User Plane Function: forwards the subscriber's packets.
- **xApp** — An application on the near-RT RIC.

## 8.5 Where to go from here

- **Build the real cell:** manual Chapters 5 to 8, in order.
- **Understand a log line:** manual Chapter 4, section 4.8.1, maps each attach message to its source code.
- **Change band or duplex:** manual sections 5.8 and 6.14, and the n78 TDD and FR2 simulations in section 4.9.
- **Split the CU and DU:** manual section 1.1.4.
- **Look up a symptom:** manual Appendix B.
- **Look up a term:** manual Appendix C.
- **Read a patch:** manual Appendix A.

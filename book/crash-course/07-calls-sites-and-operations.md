# Lesson 7 — Calls, more sites and day-to-day operations

**You will have:** a map of the three larger parts of the testbed (voice and SMS, more sites with high availability, and monitoring and operations), the order to build them in, and the few rules that prevent most outages.

**Time:** an hour to read. Building each part takes one to several days.

**Go deeper:** manual Chapters 9, 11 and 12.

## 7.1 Voice, video and SMS over IMS

**What it is.** 5G voice is an application, but one that needs help from the radio and the core. The call itself is SIP signalling and voice packets, made through the **IMS (IP Multimedia Subsystem)** using **SIP (Session Initiation Protocol)**. **VoNR (Voice over NR)** is a voice call carried this way over a 5G cell. The phone opens a second PDU session, on DNN `ims`, with an address from `10.46.0.0/16`, and registers with the IMS. For each call the core then adds a dedicated QoS flow for the voice (5QI 1), next to the flow for IMS signalling (5QI 5), and the gNB must carry both on suitable radio bearers. That is why the gNB needs patches below.

**The parts, in namespace `ims`** (manual section 9.3):

- **P-CSCF** at `10.46.0.1`: the phone's first SIP contact. It asks the core's PCF for voice-quality treatment over the **N5** interface.
- **I-CSCF** and **S-CSCF**: find the subscriber and run the call logic. All three CSCFs are **Kamailio**.
- **PyHSS**: the IMS subscriber database.
- **A second UPF** for the `ims` DNN, at `10.10.0.243`.
- **An SMSC** for SMS over IMS, and the **Ops** web app at `10.10.0.245` for messages, groups and broadcasts.

**The order** (manual Chapter 9):

1. Deploy IMS, and check that the SMF now has **two** PFCP associations, one per UPF (section 9.4).
2. Provision the IMS identities for SIM1 to SIM3 (section 9.5).
3. Apply two OAI gNB patches. One stops the gNB crashing when the core reactivates an idle session with a PDU Session Resource Setup that carries no NAS message (NGAP allows that); the other adds and releases the voice-quality flows correctly (sections 9.6 and 9.7). Without them, calls set up and then fail.
4. Test IMS with two simulated UEs, then register two phones and call (sections 9.9 and 9.10).
5. Capture a call and check the media both ways. Signalling that works proves nothing about sound (section 9.11).

**A fault worth knowing.** In our lab, calls connected but voice packets were dropped at the UPF. A stray **SDAP** header still sat in front of each inner IP packet. Successful call signalling had not proved a valid media path (manual section 1.2.3 and Chapter 9).

**Cell broadcast.** The kit's third gNB patch broadcasts a public warning message (**CMAS**, part of the PWS warning system) in **SIB8**, edited from the Ops page (manual sections 9.14 and 9.15).

## 7.2 More sites and high availability

**More cells.** Each extra site is a RAN host with its own SDR and its own gNB ID, joined to the same core. The kit's flow is **prepare → allocate → enrol → publish** (manual section 11.3): the site gets a profile and a unique identity, then reaches the core over an outbound-only tunnel. Outbound-only matters on networks that refuse incoming connections (manual section 11.2). Each cell must use a unique gNB ID and cell identity. Its frequency must be planned so it does not interfere with the others, and its PCI must differ from every neighbour it can be heard with: two cells on one frequency with the same PCI collide however carefully the radio is planned.

**High availability.** The single-server cluster from Lesson 2 stops if that server stops. Manual sections 11.6 to 11.10 grow it into three control-plane members over a private node mesh, add **Longhorn** storage with two copies of each database, place the core so it can fail over, and drill a failover and failback.

**A fault worth knowing.** With exactly two storage nodes and strict rules that forbid two copies on one node, a power cut can leave a volume with one failed copy and nowhere to rebuild it. MongoDB then never starts, and every registration is rejected. We met this after the manual was written, so it is not in Chapter 11. After any power cut, check volume health before anything else:

```bash
# on the core server, Chapter 11 cluster only
kubectl -n longhorn-system get volumes.longhorn.io
```

Every volume in use should show state `attached` and robustness `healthy`. Chapter 12's `LonghornVolumeDegraded` and `LonghornVolumeFaulted` alerts flag the problem.

## 7.3 Monitoring

Table 7-1: The operator views and their addresses.

| View | Address | What it shows |
|---|---|---|
| Prometheus | `http://10.10.0.249:9090` | Metrics from the core, the gNB, the RIC and the nodes |
| Grafana | `http://10.10.0.244:3000` | Dashboards built on those metrics |
| Loki | `http://10.10.0.246:3100` | Collected logs, searched from Grafana |
| Ops | `http://10.10.0.245` | The lab's own page: cells, UEs, messages, broadcasts |

Manual Chapter 12 deploys these, walks through every dashboard, sets a latency baseline for each segment, and tests every alert, including messages sent to an operator's phone. It also adds a **fresh-registration probe**: every 15 minutes a short-lived UERANSIM UE registers and sends packets, so a broken core raises an alert before a user notices.

**A rule for dashboards.** A metric can say a gNB is connected while no phone can attach. Always end a check with a fresh registration and a delivered packet.

## 7.4 The daily routine and the restart order

1. **Morning check** (manual section 12.8):

   ```bash
   # on the core server
   kubectl get nodes
   kubectl -n open5gs get deploy,pod,svc
   kubectl -n open5gs logs deploy/open5gs-amf --tail=80
   kubectl -n open5gs logs deploy/open5gs-smf --tail=80
   ```

   Look for Ready nodes, all core pods available, and one PFCP association per UPF. Find out what is attached before you stop anything.

2. **Recovery order.** The functions remember each other's addresses, so restart them in dependency order:

   **UPF ready → SMF → wait for PFCP association → AMF → gNB → UE.**

   After an SMF restart, the AMF can keep sessions bound to the old SMF address. Phones then send a Service Request about every ten seconds and get nowhere. Restarting the AMF after the SMF, then letting the gNB reconnect, clears it.

3. **Stop the RAN cleanly.** On air use `5g-down`, which stops the watchdog before the modem. In simulation, Ctrl-C the UE, then the gNB, in their own terminals.

4. **Back up nightly and test the restore** (manual section 12.10). An untested backup is a hope, not a backup.

5. **Capture first, then change one thing** (manual section 12.12). Keep the original capture and logs from a failure, and change one variable before the next run.

## 7.5 Security in one paragraph

Key-only SSH from Lesson 2 is the minimum. Add host firewalls and limited source addresses on top. Expose no core or dashboard port to the internet. Keep SIM keys, ADM codes, kubeconfigs and private keys out of git, chat and screenshots. Manual section 12.11 reviews access and rehearses a clean rebuild.

> **With an AI agent.** Operations is where an agent saves the most time and can do the most harm. Give a core-side agent read-only access for the morning check, and ask it to summarise attached UEs, PFCP associations, restarts and alerts. Keep every restart, scale, delete and deploy as a human decision, made after checking attached phones. Manual section 0.5 has a complete instruction file that sets these limits.

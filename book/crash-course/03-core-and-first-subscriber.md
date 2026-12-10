# Lesson 3 — The core and a first subscriber

**You will have:** Open5GS 2.7.5 running on Kubernetes, the AMF and UPF on their fixed LAN addresses, three subscribers in the database, and a simulated phone (UERANSIM) that registers and pings through the core.

**Time:** half a day.

**Needs:** Lesson 2's gate passed.

**Go deeper:** manual Chapter 3.

## 3.1 What you are installing

The kit carries a copy of the Open5GS **Helm chart**, version 2.3.4, which installs Open5GS 2.7.5. A **chart** is a package of Kubernetes templates; **Helm** fills them in from a **values file** and installs them as a **release**. Lesson 2's render already produced the values file from your site profile: `rendered/$SITE/open5gs/5gSA-values.yaml`. It sets the PLMN, slice, DNNs, address pools and DNS, and turns off the 4G-only functions.

This lesson adds a small overlay to that file, installs the chart, and proves the core in three steps: the pods, the AMF and UPF addresses, and a simulated phone.

## 3.2 Install Helm

```bash
# on the core server
HELM_VERSION=v3.16.4
cd /tmp
curl -fsSLO "https://get.helm.sh/helm-${HELM_VERSION}-linux-amd64.tar.gz"
curl -fsSLO "https://get.helm.sh/helm-${HELM_VERSION}-linux-amd64.tar.gz.sha256sum"
sha256sum -c "helm-${HELM_VERSION}-linux-amd64.tar.gz.sha256sum"
tar -xzf "helm-${HELM_VERSION}-linux-amd64.tar.gz" linux-amd64/helm
sudo install -m 755 linux-amd64/helm /usr/local/bin/helm
helm version --short
```

You should see `helm-v3.16.4-linux-amd64.tar.gz: OK`, then a version beginning `v3.16.4`. The checksum line proves the download is the file Helm published. We rendered this chart with Helm 3.16.4.

## 3.3 Prepare the values

`ch03-prepare-values.py` adds what the first core needs: metrics ports, the network name, fixed MetalLB addresses for the AMF (`10.10.0.241`) and the UPF (`10.10.0.242`), memory budgets, and the removal of the IMS UPF until voice is added (Lesson 7).

```bash
# on the core server
source ~/lab.env
cd "$KIT"
python3 book/tools/ch03-prepare-values.py \
  "rendered/$SITE/open5gs/5gSA-values.yaml" > "/tmp/ch03-${SITE}-values.yaml" || exit 1
diff -u "rendered/$SITE/open5gs/5gSA-values.yaml" "/tmp/ch03-${SITE}-values.yaml" || { test "$?" -eq 1 || exit 1; }
install -m 600 "/tmp/ch03-${SITE}-values.yaml" "rendered/$SITE/open5gs/5gSA-values.yaml" || exit 1
rm "/tmp/ch03-${SITE}-values.yaml"
```

You should see a unified diff. Read it: it removes the IMS PFCP client and adds metrics, the network name, the two `LoadBalancer` services with their fixed addresses, and resource limits.

## 3.4 Install the core

```bash
# on the core server
source ~/lab.env
cd "$KIT"
kubectl config current-context
cloud/open5gs/deploy.sh "rendered/$SITE"
```

`deploy.sh` runs `helm install open5gs` with your values, which carry the AMF and UPF load-balancer addresses. It then replaces the UPF's PFCP service with a **headless** one, so the SMF talks to the UPF pod directly. It restarts the UPF and then the SMF, in that order, and waits for every pod. It ends with:

```text
GATE: expect 'PFCP associated' against a POD IP and then silence:
```

followed by the SMF's recent PFCP lines.

**PFCP** is the N4 protocol from Lesson 1. The SMF must form exactly one association with the UPF and keep it.

## 3.5 Check the core

1. Every pod running, and the fixed addresses in place:

   ```bash
   # on the core server
   kubectl -n open5gs wait --for=condition=ready pod --all --timeout=600s
   kubectl -n open5gs get pods -o wide
   kubectl -n open5gs get svc open5gs-amf-ngap open5gs-upf-gtpu
   kubectl -n open5gs logs deploy/open5gs-smf | grep 'PFCP associated'
   ```

   You should see every pod `Running` and ready, `open5gs-amf-ngap` with external address `10.10.0.241` (SCTP 38412), `open5gs-upf-gtpu` with `10.10.0.242` (UDP 2152), and a `PFCP associated` line naming a pod address in `10.244.0.0/16`.

2. The RAN host can reach the AMF over SCTP:

   ```bash
   # on the RAN host
   source ~/lab.env
   python3 - <<'PY'
   import os, socket
   with socket.socket(socket.AF_INET, socket.SOCK_STREAM, 132) as connection:
       connection.settimeout(5)
       connection.connect((os.environ['AMF_N2_IP'], 38412))
   print('PASS: SCTP connection to AMF_N2_IP:38412 from the RAN host')
   PY
   ```

   You should see `PASS: SCTP connection to AMF_N2_IP:38412 from the RAN host`. Protocol number 132 is SCTP.

3. See the four kinds of address from Lesson 1 section 1.7 on your own cluster:

   ```bash
   # on the core server
   kubectl get pods -A -o wide
   kubectl -n open5gs get svc open5gs-nrf-sbi open5gs-upf-pfcp open5gs-amf-ngap
   kubectl -n open5gs get endpoints open5gs-nrf-sbi
   ```

   You should see:

   - **Pods.** The namespaces of Lesson 1 Table 1-4 that exist so far: `open5gs` and the Kubernetes ones. `ims`, `ric` and `monitoring` come later. Every pod is on node `core1`. Most pod addresses are in `10.244.0.0/16`. The control-plane pods, `kube-proxy`, `calico-node`, `calico-typha`, `speaker` and `tigera-operator` show `10.10.0.11` instead, because they use the node's own network.
   - **Services.** `open5gs-nrf-sbi` is `ClusterIP` with an address in `10.96.0.0/12` and port `7777/TCP`. `open5gs-upf-pfcp` is `ClusterIP` with `CLUSTER-IP` `None`: headless. `open5gs-amf-ngap` is `LoadBalancer` with `EXTERNAL-IP` `10.10.0.241` and ports `38412:<number>/SCTP`. The second number is a node port that Kubernetes opens as well; this build does not use it.
   - **Endpoints.** One entry for `open5gs-nrf-sbi`: the NRF pod's own address with `:7777`. It is the same address as the `open5gs-nrf-…` row in the pod list. The Service name stays; this entry follows the pod.

4. **Optional:** watch a pod address change while the Service stays. Do this only on your own lab, with nobody using the WebUI. The WebUI is on no phone's signalling or data path.

   ```bash
   # on the core server
   kubectl -n open5gs get svc,endpoints open5gs-webui
   kubectl -n open5gs rollout restart deployment/open5gs-webui
   kubectl -n open5gs rollout status deployment/open5gs-webui --timeout=180s
   kubectl -n open5gs get svc,endpoints open5gs-webui
   ```

   You should see `deployment "open5gs-webui" successfully rolled out`. The endpoint address normally changes, but the Service's `CLUSTER-IP` does not. That is what a Service is for.

**If it fails.** Pods crash-looping on first boot usually means MongoDB was still starting; wait and look again. A `Pending` pod with an unbound volume claim is a storage problem: check `kubectl get storageclass`. No external address on the services means the MetalLB pool or the node label from Lesson 2 step 2.7. PFCP association lines repeating over and over mean the SMF keeps losing the UPF: check that `open5gs-upf-pfcp` is headless (`kubectl -n open5gs get svc open5gs-upf-pfcp` shows `CLUSTER-IP None`). Manual section 3.5 has a three-minute stability test.

## 3.6 Add three subscribers

A subscriber record holds the IMSI, the secret key K, the derived operator key OPc and the allowed slice and DNNs. The core authenticates a SIM only if these match the SIM exactly. The book uses the public Open5GS test keys from `lab.env`, never real ones.

1. Write the private input file. It lives in the kit's `secrets/` folder, which git ignores:

   ```bash
   # on the core server, in a private terminal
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
   ```

2. Write them into the core's database and check them:

   ```bash
   # on the core server
   cd "$KIT"
   python3 cloud/subscribers/provision.py secrets/subscribers.json --no-ims
   python3 "$KIT/book/tools/ch03-check-subscribers.py"
   ```

   You should see `open5gs: 001010000000101 ok` and the same for `...102` and `...103`, then three `PASS: SIM... identity, security structure, slice, two DNNs and N5 PCC` lines. `ims=True` in the file gives each subscriber the `ims` DNN and its voice policy rules in Open5GS now, ready for Lesson 7. `--no-ims` only skips the IMS's own subscriber database, PyHSS, which is not installed yet.

   SIM1 and SIM2 are for phones (Lesson 5). **SIM3 is the software UE's identity** in Lesson 4. Never put SIM3's values into a physical card.

3. Optional: look at them in the browser. On the core server run `kubectl -n open5gs port-forward --address 127.0.0.1 svc/open5gs-webui 9999:9999`. On your workstation run `ssh -i ~/.ssh/ch02-admin -N -L 127.0.0.1:9999:127.0.0.1:9999 "$LAB_USER@$CORE_NODE_IP"`, then open `http://127.0.0.1:9999`. Manual section 3.6 walks through every field.

## 3.7 Prove the core with a simulated phone (UERANSIM)

**UERANSIM** is a software gNB and UE that speaks only the protocols the core sees, with no real radio layer. It is the quickest way to prove the core end to end. It uses its own test network, PLMN `999/70`, which the core also serves, so it never collides with your real subscribers.

1. Prepare the private inputs. The script builds a values file for one gNB and one UE, and a subscriber record with the public test keys:

   ```bash
   # on the core server
   source ~/lab.env
   umask 077
   python3 "$KIT/book/tools/ch03-ueransim-prepare.py"
   ```

   You should see `PASS: private single-UE inputs prepared; no cluster contacted`.

2. Add the test subscriber and create the test namespace:

   ```bash
   # on the core server
   kubectl -n open5gs exec -i deploy/open5gs-mongodb -c mongodb -- \
     mongosh --quiet open5gs < "$HOME/ch03-ueransim/subscriber-add.js" &&
   kubectl -n open5gs exec -i deploy/open5gs-mongodb -c mongodb -- \
     mongosh --quiet open5gs < "$HOME/ch03-ueransim/subscriber-check.js" &&
   kubectl create namespace "$UERANSIM_NS"
   ```

   You should see `PASS: one owned acceptance subscriber inserted` and `PASS: one owned acceptance subscriber present`.

3. Install the simulated gNB. The post-renderer fixes the chart's identity and address handling for this lab:

   ```bash
   # on the core server
   helm install "$UERANSIM_RELEASE" "$KIT/cloud/ueransim/chart" \
     --namespace "$UERANSIM_NS" --values "$HOME/ch03-ueransim/values.yaml" \
     --post-renderer "$KIT/book/tools/ch03-ueransim-post-render.py" \
     --wait --timeout 180s &&
   kubectl -n "$UERANSIM_NS" rollout status "deploy/$UERANSIM_RELEASE" --timeout=180s
   kubectl -n "$UERANSIM_NS" logs "deploy/$UERANSIM_RELEASE" | \
     grep -o -E 'SCTP connection established|NG Setup procedure is successful'
   ```

   You should see:

   ```text
   SCTP connection established
   NG Setup procedure is successful
   ```

   **NG Setup** is the gNB introducing itself to the AMF over N2.

4. Start the simulated UE. The chart created it with zero copies, so the gNB is checked first:

   ```bash
   # on the core server
   kubectl -n "$UERANSIM_NS" scale "deploy/$UERANSIM_RELEASE-ues" --replicas=1 &&
   kubectl -n "$UERANSIM_NS" rollout status "deploy/$UERANSIM_RELEASE-ues" --timeout=180s
   kubectl -n "$UERANSIM_NS" logs "deploy/$UERANSIM_RELEASE-ues" | \
     grep -o -E 'Initial Registration is successful|MM-REGISTERED/NORMAL-SERVICE'
   kubectl -n "$UERANSIM_NS" exec "deploy/$UERANSIM_RELEASE-ues" -- \
     ip -4 -o address show dev uesimtun0
   ```

   You should see `Initial Registration is successful` (or the state `MM-REGISTERED/NORMAL-SERVICE`), then an address in `10.45.0.0/16` on `uesimtun0`, the UE's tunnel interface. If the first log read is empty, wait a few seconds and read again.

5. Send packets through the UPF. `-I uesimtun0` forces the ping through the subscriber's tunnel; without it the ping would take the pod's normal network and prove nothing:

   ```bash
   # on the core server
   kubectl -n "$UERANSIM_NS" exec "deploy/$UERANSIM_RELEASE-ues" -- \
     ping -n -c 5 -W 2 -I uesimtun0 "$INTERNET_GW"
   kubectl -n "$UERANSIM_NS" exec "deploy/$UERANSIM_RELEASE-ues" -- \
     ping -n -c 5 -W 2 -I uesimtun0 "$CORE_NODE_IP"
   ```

   You should see five replies to each, with `0% packet loss`. The first target is the UPF's subscriber-side gateway; the second is beyond it, through N6.

6. Remove the test. UE first, then the release, the namespace and the test subscriber:

   ```bash
   # on the core server
   kubectl -n "$UERANSIM_NS" scale "deploy/$UERANSIM_RELEASE-ues" --replicas=0 &&
   kubectl -n "$UERANSIM_NS" rollout status "deploy/$UERANSIM_RELEASE-ues" --timeout=120s &&
   helm uninstall "$UERANSIM_RELEASE" --namespace "$UERANSIM_NS" --wait --timeout 180s &&
   kubectl delete namespace "$UERANSIM_NS" --wait=true --timeout=180s
   kubectl -n open5gs exec -i deploy/open5gs-mongodb -c mongodb -- \
     mongosh --quiet open5gs < "$HOME/ch03-ueransim/subscriber-remove.js" &&
   kubectl -n open5gs exec -i deploy/open5gs-mongodb -c mongodb -- \
     mongosh --quiet open5gs < "$HOME/ch03-ueransim/subscriber-absent.js"
   ```

   You should see `PASS: one owned acceptance subscriber removed` and `PASS: owned acceptance subscriber absent`.

**If it fails.** `Field 'address' is missing`: UERANSIM could not resolve the AMF name; check the rendered AMF address in `values.yaml`. `Cell selection failure`: the UE cannot reach the gNB service. `DNN_NOT_SUPPORTED_OR_NOT_SUBSCRIBED`: the slice or DNN in the UE request differs from the subscriber record. Registration works but no ping: go back to the PFCP check in section 3.5. Manual section 3.7.4 lists all five faults we hit.

## 3.8 Gate

- All `open5gs` pods ready; AMF at `10.10.0.241`, UPF at `10.10.0.242`.
- One stable PFCP association.
- Three subscribers provisioned.
- UERANSIM registered, pinged through `uesimtun0`, and was removed.

> **With an AI agent.** A read-only agent on the core server is useful here. Let it run `kubectl get` and `kubectl logs`, but not `apply`, `delete`, `scale` or `rollout restart`. Ask: “Find the first failing gate in Lesson 3 from these outputs, quote the log line, and propose one read-only check.” Never let it read `secrets/subscribers.json`.

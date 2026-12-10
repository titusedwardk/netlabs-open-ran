# Lesson 6 — The O-RAN part: a near-RT RIC, E2 and an xApp

**You will have:** a FlexRIC near-RT RIC running on the core server, your simulated gNB connected to it over E2, and an xApp receiving per-UE measurements, with the cell still working when the RIC goes away.

**Time:** half a day.

**Needs:** Lessons 3 and 4 passed. No radio.

**Go deeper:** manual Chapter 10.

## 6.1 What E2 does

The **near-RT RIC** is a controller beside the RAN. **xApps** run on it. The gNB's **E2 agent** connects to the RIC over **E2** (SCTP port 36421) and offers **RAN functions**, each described by an **E2 service model (E2SM)**:

- **E2SM-KPM** (Key Performance Measurement): standard measurements such as uplink throughput per UE (`DRB.UEThpUl`) and resource-block use (`RRU.PrbTotUl`).
- **E2SM-RC** (RAN Control): standard control actions.
- FlexRIC's own models: MAC, RLC, PDCP, GTP, SLICE and TC statistics and controls.

The exchange has four steps:

1. **E2 Setup.** The gNB connects and lists its functions.
2. **Subscription.** An xApp asks for a function, a trigger (for example once a second) and the data to report.
3. **Indication.** The gNB sends reports; the RIC passes them to the xApp.
4. **Control** (optional). The xApp asks for a change, and must then check that it happened.

A phone's packets never pass through the RIC. E2 is a side path, so the cell must keep working if the RIC fails (section 6.6).

**In this build** (Lesson 1, section 1.6): the E2 agent is linked into the same `nr-softmodem` that holds the CU, DU and RU software, so the whole gNB is one **E2 node**. FlexRIC runs on the core server in namespace `ric` at `10.10.0.247`, with its KPM xApp in the same pod. There is no SMO or non-RT RIC, so no A1 policy and no O1 management.

## 6.2 Build FlexRIC's service models on the RAN host

The gNB loads the service models as shared libraries, and they must come from the same FlexRIC version as the RIC. FlexRIC is pinned inside the OAI tree at commit `6a595d8b`. Ubuntu 24.04's default compiler is GCC 13, which the build names explicitly.

```bash
# on the RAN host
source ~/lab.env
sudo apt-get install -y gcc-13 g++-13 libsctp-dev libsqlite3-dev
test ! -e "$HOME/ch10-flexric" &&
  git clone --no-checkout "$OAI_DIR/openair2/E2AP/flexric" "$HOME/ch10-flexric" &&
  git -C "$HOME/ch10-flexric" checkout --detach 6a595d8b243601b7148f60b5cb2cec47658e58c5
cd "$HOME/ch10-flexric" || exit
patch --batch --forward -p0 examples/xApp/c/monitor/xapp_kpm_moni.c \
  < "$KIT/ran/oai/patches/xapp_kpm_moni-snssai-filter.patch"
for patch_file in flexric-netlabs-ric.patch flexric-ric-e2-node-replace.patch; do
  git apply --check "$KIT/ran/ric/patches/$patch_file" &&
    git apply "$KIT/ran/ric/patches/$patch_file"
done
cmake -S "$HOME/ch10-flexric" -B "$HOME/ch10-flexric/build" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=gcc-13 -DCMAKE_CXX_COMPILER=g++-13 \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DXAPP_MULTILANGUAGE=OFF \
  -DE2AP_VERSION=E2AP_V2 -DKPM_VERSION=KPM_V2_03 -DXAPP_DB=SQLITE3_XAPP -DUNIT_TEST=FALSE \
  -DCMAKE_INSTALL_PREFIX="$HOME/ch10-flexric/install" -DCMAKE_INSTALL_LIBDIR=lib &&
cmake --build "$HOME/ch10-flexric/build" --parallel "$BUILD_JOBS" --target \
  nearRT-RIC xapp_kpm_moni xapp_gtp_mac_rlc_pdcp_moni \
  mac_sm rlc_sm pdcp_sm gtp_sm slice_sm tc_sm kpm_sm rc_sm &&
cmake --install "$HOME/ch10-flexric/build"
find "$HOME/ch10-flexric/install/lib/flexric/" -maxdepth 1 -name '*.so' | wc -l
```

You should see `8`: one library per service model. The first patch makes the KPM xApp filter on your slice (1, 0x000001). The other two are the kit's RIC fixes, including replacing an E2 node that reconnects (manual section 10.3).

## 6.3 Build a gNB with the E2 agent

Build a second copy of the gNB with `E2_AGENT=ON`, in its own directory, so Lesson 4's build stays untouched. Two kit patches first make the agent survive a missing or failed RIC instead of stopping the gNB:

```bash
# on the RAN host
source ~/lab.env
(
  set -e
  cd "$OAI_DIR/openair2/E2AP/flexric"
  for patch_file in gnb-e2-no-ric.patch gnb-e2-agent-robust.patch; do
    if git apply --check "$KIT/ran/oai/patches/$patch_file"; then
      git apply "$KIT/ran/oai/patches/$patch_file"
      printf 'applied %s\n' "$patch_file"
    elif git apply --reverse --check "$KIT/ran/oai/patches/$patch_file"; then
      printf 'already present %s\n' "$patch_file"
    else
      exit 1
    fi
  done
)
cmake -S "$OAI_DIR" -B "$HOME/ch10-oai-e2-build" -GNinja \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=gcc-13 -DCMAKE_CXX_COMPILER=g++-13 \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DE2_AGENT=ON \
  -DE2AP_VERSION=E2AP_V2 -DKPM_VERSION=KPM_V2_03 &&
cmake --build "$HOME/ch10-oai-e2-build" --parallel "$BUILD_JOBS" \
  --target nr-softmodem nr-uesoftmodem rfsimulator ldpc ldpc_orig dfts coding params_libconfig params_yaml
grep -E '^(E2_AGENT|E2AP_VERSION|KPM_VERSION):' "$HOME/ch10-oai-e2-build/CMakeCache.txt"
```

You should see `applied` (or `already present`) for both patches, then:

```text
E2_AGENT:BOOL=ON
E2AP_VERSION:STRING=E2AP_V2
KPM_VERSION:STRING=KPM_V2_03
```

The E2 versions must match the RIC's, or E2 Setup fails.

This build is for simulation. It compiles the RF simulator but no SDR driver, so it cannot drive your Lesson 5 radio. To run the E2 gNB on air later, add your SDR's driver library to the `--target` list (`oai_bladerfdevif` for a bladeRF, `oai_usrpdevif` for a USRP); `--loader.shlibpath` then finds it in the same folder. `nr-uesoftmodem` is built only to keep the two builds alike: section 6.5 runs Lesson 4's UE.

## 6.4 Deploy the RIC on the core server

The kit builds FlexRIC inside the cluster and runs it as deployment `nearrt-ric` in namespace `ric`, with a LoadBalancer service at `$RIC_E2_IP` for E2. The KPM xApp runs as a second container in the same pod.

```bash
# on the core server
source ~/lab.env
kubectl config current-context
umask 077
mkdir "$HOME/ch10-ric-render" &&
  bash "$KIT/book/tools/ch10-stage-ric.sh" --render "$HOME/ch10-ric-render" &&
  python3 "$KIT/book/tools/ch10-config.py" cluster "$HOME/ch10-ric-render"
```

You should see `PASS: RIC manifest staged for core1, 10.10.0.247:36421/SCTP`. Then stage the build and apply:

```bash
# on the core server
bash "$KIT/book/tools/ch10-stage-ric.sh"
(
  set -e
  cd "$HOME/ch10-ric-render"
  kubectl create namespace ric --dry-run=client -o yaml | kubectl apply -f -
  kubectl apply --dry-run=server -f lab-configmaps.json -f lab-ric.yaml
  kubectl apply -f lab-configmaps.json -f lab-ric.yaml
  kubectl -n ric rollout status deployment/nearrt-ric --timeout=300s
)
kubectl -n ric get svc nearrt-ric-e2 \
  -o jsonpath='E2 service: {.status.loadBalancer.ingress[0].ip}:{.spec.ports[0].port}/{.spec.ports[0].protocol}{"\n"}'
```

You should see `deployment "nearrt-ric" successfully rolled out` and:

```text
E2 service: 10.10.0.247:36421/SCTP
```

Manual section 10.5 explains each staging step and each of the pod's containers.

## 6.5 Connect the simulated gNB and read KPM reports

1. Add an `e2_agent` block, pointing at the cluster RIC, to a copy of Lesson 4's gNB file:

   ```bash
   # on the RAN host
   source ~/lab.env
   umask 077
   python3 "$KIT/book/tools/ch10-config.py" gnb "$HOME/ch04-rfsim/gnb.conf" "$HOME/ch04-rfsim/e2.conf" \
     --ric cluster --models "$HOME/ch10-flexric/install/lib/flexric"
   ```

   You should see `PASS: E2 configuration staged for 10.10.0.247:36421`.

2. Agree a quiet window on the core as in Lesson 4, section 4.5. Start the E2 gNB in the gNB terminal:

   ```bash
   # on the RAN host, gNB terminal
   source ~/lab.env
   umask 077
   set -o noclobber
   cd "$HOME/ch04-rfsim"
   sudo "$HOME/ch10-oai-e2-build/nr-softmodem" --loader.shlibpath "$HOME/ch10-oai-e2-build" \
     -O "$HOME/ch04-rfsim/e2.conf" --rfsim '--rfsimulator.[0].serveraddr' server \
     '--gNBs.[0].min_rxtxtime' 6 > "$HOME/ch04-rfsim/gnb-e2.log" 2>&1
   ```

   `--loader.shlibpath` makes it load the simulator and other modules from the E2 build, not Lesson 4's.

3. Start the UE exactly as in Lesson 4, step 4.6.3, but write to a new log, `"$HOME/ch04-rfsim/ue-e2.log"`. Check registration and ping through `oaitun_ue1` as in section 4.7.

4. On the core server, read the RIC and the xApp:

   ```bash
   # on the core server
   kubectl -n ric logs deployment/nearrt-ric -c ric --tail=100 | \
     grep -E 'E2 SETUP-REQUEST|SETUP-RESPONSE|Registered E2 nodes'
   kubectl -n ric logs deployment/nearrt-ric -c xapp-kpm --tail=200 | \
     grep -E 'Connected E2 nodes|KPM subscription filtering|Successfully subscribed|DRB.UEThpUl|RRU.PrbTotUl'
   ```

   You should see the E2 setup in the RIC log, and in the xApp log:

   ```text
   Connected E2 nodes = 1
   [xApp]: KPM subscription filtering on S-NSSAI (1, 0x000001)
   [xApp]: Successfully subscribed to RAN_FUNC_ID 2
   ```

   followed by repeating report lines such as `DRB.UEThpUl = ... [kbps]` and `RRU.PrbTotUl = ... [%]`. Their values follow your traffic. Run a longer ping, or `iperf3` as in manual section 10.6, and watch them change. RAN function 2 is KPM in this build.

5. Stop the UE, then the gNB, as in Lesson 4.

> **Not verified in our lab:** The manual's route (section 10.6) builds the E2 gNB file from Chapter 6's simulated twin. This shortcut applies the same `ch10-config.py` to Lesson 4's file instead. Confirm the E2 setup and KPM lines above before relying on it.

**If it fails.** No E2 setup: check the route from the RAN host to `10.10.0.247` and that the service shows SCTP 36421. Setup fails: the E2AP or KPM versions differ between the gNB build and the RIC. Subscribed but no reports: the xApp's slice filter does not match the UE's session; SIM3 uses slice 1/000001. The xApp must also see an active UE with a bearer.

## 6.6 Prove the cell survives losing the RIC

The point of the two agent patches in section 6.3: a controller fault must not take the cell down. With the gNB and UE running, scale the RIC to zero, check that the UE still pings, then scale it back:

```bash
# on the core server, inside the agreed window
kubectl -n ric scale deployment/nearrt-ric --replicas=0
```

```bash
# on the RAN host, observer terminal
ping -n -c 10 -W 2 -I oaitun_ue1 "$INTERNET_GW"
pgrep -ax nr-softmodem
```

```bash
# on the core server
kubectl -n ric scale deployment/nearrt-ric --replicas=1
kubectl -n ric rollout status deployment/nearrt-ric --timeout=300s
```

You should see the ping continue with no loss and `nr-softmodem` still running while the RIC is down. After the RIC returns, repeat the xApp log check from section 6.5 step 4. You should see `Connected E2 nodes = 1` again and fresh reports. Expect no KPM reports during the outage.

> **Not verified in our lab:** Manual section 10.11 runs this test with a private RIC in a foreground terminal, stopped with Ctrl-C. Scaling the cluster deployment to zero is the same loss as seen from the gNB, but confirm the gNB's continuity and the fresh E2 setup yourself. On a shared core, agree the monitoring gap with its owner first.

## 6.7 Where to go next: control

Monitoring is the safe first use of a RIC. Treat any control action as a claim that needs its own measurement: an acknowledged request is not proof that the scheduler changed.

> **With an AI agent.** RIC logs are long and repetitive, which makes them good agent material. Give an agent the RIC and xApp logs (they hold no SIM secrets) and ask: “Which of E2 setup, subscription and indication happened, and which is the first missing step?” Do not let it scale or restart the RIC on a core that phones use.

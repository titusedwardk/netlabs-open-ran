# Lesson 4 — An OAI gNB and UE in simulation

**You will have:** OpenAirInterface built from the pinned source with the kit's patches; an OAI gNB and software UE exchanging radio samples over the RF simulator; a registered subscriber with a data session; packets through your core; and the CU, DU and RU located in your own running gNB.

**Time:** half a day, most of it compiling.

**Needs:** Lesson 3's gate passed.

**Go deeper:** manual Chapter 4.

## 4.1 What you are building

OAI gives you two programs:

- **`nr-softmodem`** is the gNB: the CU, the DU and the RU software in one process (Lesson 1, section 1.6).
- **`nr-uesoftmodem`** is a software UE: a phone in a program, with a SIM described in a config file.

Both normally drive an SDR. With `--rfsim` they load the **RF simulator** instead, `librfsimulator.so`, and exchange the same digital samples over a TCP socket on port 4043. Everything above the samples is the real protocol stack: random access, RRC, registration, the PDU session and the N2 and N3 links to your core. Only the radio hardware and the air are missing.

The kit pins OAI tag `2026.w11`, commit `c1462838`, and adds a small set of patches for faults we hit (manual Appendix A).

## 4.2 Get the pinned source with the kit's patches

```bash
# on the RAN host
source ~/lab.env
test ! -e "$OAI_DIR" &&
  bash "$KIT/ran/oai/get-oai.sh" "$OAI_DIR"
```

`get-oai.sh` clones OAI from its public GitLab, checks out the pinned commit and applies the kit's patches. You should see lines such as `exact deployed tree restored` and one `applied ...` line per patch.

Confirm the tree is exactly the pin:

```bash
# on the RAN host
python3 - <<'PY'
import os, pathlib, subprocess
p = pathlib.Path(os.environ['KIT']) / 'ran/oai/BASE_COMMIT'
expected = p.read_text().strip()
actual = subprocess.check_output(['git', '-C', os.environ['OAI_DIR'], 'rev-parse', 'HEAD'], text=True).strip()
assert actual == expected, 'STOP: wrong OAI base'
assert actual.startswith(os.environ['OAI_COMMIT']), 'STOP: lab.env pin disagrees'
print('PASS: full OAI base matches the kit pin')
PY
```

You should see `PASS: full OAI base matches the kit pin`.

## 4.3 Build both modems

1. Install the bladeRF driver library at its pinned version. The build links the bladeRF radio module now, so Lesson 5 needs no rebuild. Keep any radio unplugged:

   ```bash
   # on the RAN host
   test ! -e "$HOME/ch04-libbladerf-source" &&
     sudo bash "$KIT/ran/bladerf/build-libbladerf.sh" "$HOME/ch04-libbladerf-source"
   ```

   You should see a build, then a version containing `2.6.0-git-fcf94233`.

2. Install OAI's dependencies and build the gNB and the UE. `BUILD_JOBS` is 8: more parallel compile jobs ran out of memory on a 16 GB host.

   ```bash
   # on the RAN host
   source ~/lab.env
   cd "$OAI_DIR/cmake_targets"
   ./build_oai -I &&
     ./build_oai --gNB --nrUE -w BLADERF --ninja \
       --build-tool-opt "-j$BUILD_JOBS" --cmake-opt -DE2_AGENT=OFF &&
     cmake --build "$OAI_BUILD" --target nr-softmodem nr-uesoftmodem -j "$BUILD_JOBS"
   ```

   `-I` installs build dependencies with `sudo`. `-w BLADERF` builds the bladeRF device module; the RF simulator module is built as well. `E2_AGENT=OFF` leaves out the RIC agent for now; Lesson 6 builds a second copy with it.

3. Check the results:

   ```bash
   # on the RAN host
   test -x "$OAI_BUILD/nr-softmodem" &&
     test -x "$OAI_BUILD/nr-uesoftmodem" &&
     test -r "$OAI_BUILD/librfsimulator.so" &&
     test -r "$OAI_BUILD/liboai_bladerfdevif.so" &&
     printf '%s\n' 'PASS: both modems and both device backends exist'
   ```

   You should see `PASS: both modems and both device backends exist`.

**If it fails.** A killed compiler means memory: lower `BUILD_JOBS`. `build_oai` refusing your distribution means you are not on Ubuntu 22.04 or 24.04 (manual section 4.3 shows the one-line patch for 26.04). If compiling here is impractical, manual section 4.5 uses a pre-built portable bundle.

## 4.4 Render the simulator pair

```bash
# on the RAN host
source ~/lab.env
umask 077
python3 "$KIT/book/tools/ch04-render-rfsim.py"
```

You should see `PASS: gnb.conf and private ue.conf rendered; no process started`.

The script writes two files to `~/ch04-rfsim/`:

- **`gnb.conf`** is the lab gNB's file with a test identity (`gNB_ID = 0xe0f`, so it can never be mistaken for a real cell), your AMF address, the RAN host's N2 and N3 address, and an RF simulator **server** block.
- **`ue.conf`** holds SIM3's IMSI and the public test keys, one PDU session request for DNN `internet` on slice 1/000001, and an RF simulator **client** block pointing at `127.0.0.1`.

The gNB is the server and the UE the client. Getting these roles backwards leaves both waiting for each other.

## 4.5 Agree a quiet window

A simulated gNB still connects to the real AMF. If phones use this core, check for attached phones and agree a test window with the core's owner first. On a core only you use, look at the pods and carry on:

```bash
# on the core server
kubectl -n open5gs get pods
kubectl -n open5gs logs deploy/open5gs-amf --since=5m | tail -20
```

## 4.6 Start the gNB, then the UE

Open three terminals on the RAN host: **gNB**, **UE** and **observer**. Run `source ~/lab.env` in each.

1. Start the gNB. Its output goes to a private log; the terminal stays busy while it runs:

   ```bash
   # on the RAN host, gNB terminal
   source ~/lab.env
   umask 077
   set -o noclobber
   cd "$OAI_BUILD"
   sudo ./nr-softmodem -O "$HOME/ch04-rfsim/gnb.conf" --rfsim \
     '--rfsimulator.[0].serveraddr' server \
     '--gNBs.[0].min_rxtxtime' 6 \
     > "$HOME/ch04-rfsim/gnb.log" 2>&1
   ```

   `-O` chooses the config file. `--rfsim` loads the simulator. `min_rxtxtime 6` gives the UE enough time between receiving and answering; without it, access failed after Msg3.

2. In the observer, wait for the gNB to listen and to finish NG Setup with the AMF:

   ```bash
   # on the RAN host, observer terminal
   ss -ltn 'sport = :4043'
   grep -a -o 'Received NGSetupResponse from AMF' "$HOME/ch04-rfsim/gnb.log"
   ```

   You should see a listener on port 4043 and:

   ```text
   Received NGSetupResponse from AMF
   ```

   Repeat the `grep` after a few seconds if it is empty. Do not start a second gNB.

3. Start the UE with the cell's frequency settings from `lab.env`:

   ```bash
   # on the RAN host, UE terminal
   source ~/lab.env
   umask 077
   set -o noclobber
   cd "$OAI_BUILD"
   sudo ./nr-uesoftmodem -O "$HOME/ch04-rfsim/ue.conf" --rfsim \
     -r "$N_PRB" --numerology "$NUMEROLOGY" --band "$NR_BAND" \
     -C "$DL_FREQ_HZ" --CO "$UL_OFFSET_HZ" --ssb "$RFSIM_SSB_START" \
     '--rfsimulator.[0].serveraddr' 127.0.0.1 \
     > "$HOME/ch04-rfsim/ue.log" 2>&1
   ```

   `-r 52` resource blocks, numerology 0 (15 kHz spacing), band 1, downlink 2164.85 MHz and an uplink offset of −190 MHz describe the lab's n1 FDD cell. `--ssb` gives the position of the synchronisation block. The UE needs `sudo` to create its tunnel interface.

4. In the observer, follow the attach from Lesson 1, section 1.4:

   ```bash
   # on the RAN host, observer terminal
   grep -a -o -E 'Received RRCSetupComplete \(RRC_CONNECTED reached\)' "$HOME/ch04-rfsim/gnb.log"
   grep -a -o -E 'Received Registration Accept with result [A-Za-z0-9 -]+|Send NAS_UPLINK_DATA_REQ message\(RegistrationComplete\)|requested PDU session ID [0-9]+ type [0-9]+ NSSAI [0-9.]+ DNN [A-Za-z0-9._-]+|Received PDU Session Establishment Accept in DL NAS Transport|no PDU sessions to request configured' "$HOME/ch04-rfsim/ue.log"
   ```

   You should see all of these, in roughly this order:

   ```text
   Received RRCSetupComplete (RRC_CONNECTED reached)
   Received Registration Accept with result 3GPP
   Send NAS_UPLINK_DATA_REQ message(RegistrationComplete)
   requested PDU session ID 1 type 1 NSSAI 1.1 DNN internet
   Received PDU Session Establishment Accept in DL NAS Transport
   ```

   `no PDU sessions to request configured` must **not** appear. We print only the matching fragments because the UE's start-up log also prints its keys.

## 4.7 Send packets, then stop

1. Check the UE's tunnel address and ping through it:

   ```bash
   # on the RAN host, observer terminal
   source ~/lab.env
   ip -4 address show dev oaitun_ue1
   ping -n -c 4 -W 2 -I oaitun_ue1 "$INTERNET_GW"
   ping -n -c 4 -W 2 -I oaitun_ue1 "$CORE_NODE_IP"
   ```

   You should see an address in `10.45.0.0/16` on `oaitun_ue1`, then `4 received` and `0% packet loss` for each ping. The first ping proves the path to the UPF; the second proves forwarding beyond it. The packets travel UE stack → simulated samples → gNB → N3 → UPF → N6.

2. **See the CU, DU and RU in your gNB** while it still runs:

   ```bash
   # on the RAN host, observer terminal
   grep -E 'tr_s_preference|tr_n_preference|local_rf' "$HOME/ch04-rfsim/gnb.conf"
   pgrep -ax nr-softmodem
   sudo ss --sctp -anp | grep -E ':38412|:38472' || true
   ```

   You should see:

   ```text
     tr_s_preference             = "local_L1";
     tr_n_preference             = "local_RRC";
     tr_n_preference       = "local_mac";
     local_rf       = "yes"
   ```

   followed by one `nr-softmodem` process, and one SCTP association to `10.10.0.241` port 38412 owned by `nr-softmodem`. Nothing uses port 38472, the standard F1-C port (3GPP TS 38.472). This is the whole of Lesson 1's map in three commands. The CU's N2 link is the association to the AMF. The DU's MAC sits between a local RRC and a local L1, so F1 stays inside the process. The RU software is local, and the simulator replaces its hardware part.

3. Stop the test. Press **Ctrl-C** in the UE terminal first and wait for the prompt, then Ctrl-C in the gNB terminal. Check that nothing is left:

   ```bash
   # on the RAN host, observer terminal
   pgrep -ax nr-uesoftmodem || true
   pgrep -ax nr-softmodem || true
   ss -ltn 'sport = :4043'
   ```

   You should see no modem processes and no listener. Avoid `pkill -f`: its pattern can match your own shell.

**If it fails.** Both programs waiting on port 4043: the server and client roles are swapped. No `NGSetupResponse`: check N2 (Lesson 3, section 3.5, step 2) and that the PLMN, TAC and slice in `gnb.conf` match the core. Failure right after Msg3: check `min_rxtxtime 6`. Registration rejected: compare SIM3's IMSI and keys with the subscriber record. Session accepted but no ping: N3 (UDP 2152 to `10.10.0.242`) or the PFCP association. Manual section 4.8 maps every log line to its source code.

## 4.8 Gate

- `Received NGSetupResponse from AMF` in the gNB log.
- Registration accepted and a PDU session accepted in the UE log.
- Both pings through `oaitun_ue1` with no loss.
- Both modems stopped cleanly.

You now have a complete 5G SA network in software. Everything that follows changes one part at a time: the radio (Lesson 5), the controller (Lesson 6) or the services (Lesson 7).

**Optional next steps in simulation** (manual section 4.9): add a noise channel model and watch registration fail as noise rises; run an n78 TDD cell; run an FR2 (millimetre-wave) n257 cell. None of these needs a radio.

> **With an AI agent.** Run the modems yourself; give the agent only the matched log fragments from step 4.6.4, never the raw UE log, which prints the SIM keys. Ask: “Which attach step is the first one missing, and which single read-only check would confirm why?” Let it read `gnb.conf`, but not edit it while a modem runs.

# Lesson 5 — Real radio, SIM cards and a phone

**You will have:** the route from your simulated network to a real cell: a surveyed and authorised frequency, an SDR as the RU's hardware part, a cabled test, programmed SIM cards and a commercial phone registering and browsing.

**Time:** days to weeks. Authorisation, procurement and the spectrum survey take longer than the configuration.

**Needs:** Lesson 4's gate passed; written authorisation for the band and power before step 5.6.

**Go deeper:** manual Chapters 5 (spectrum), 6 (SDR gNB), 7 (cabled self-test) and 8 (SIMs and phones). This lesson is a guided map: it gives the order, the key commands and the gates, and sends you to the manual for each procedure.

## 5.1 The order that works

1. **Get permission.** The band and power you transmit at must be authorised for your site by your national regulator. Get that in writing first.
2. **Survey the spectrum** (receive only) and choose a clean frequency.
3. **Install the SDR**, identify it and match its firmware to the driver.
4. **Run your real cell as a simulated twin**, to prove the configuration before any RF.
5. **Cabled test**: two SDRs joined by cables and attenuators, nothing radiated.
6. **Over the air** with an OAI UE, then with a phone.

Each step changes one thing. If you skip one, the next failure has several possible causes instead of one.

## 5.2 Survey before you transmit

**Why.** Your cell needs a quiet channel. In our lab, other carriers occupied part of the n1 downlink band. A phone synchronised to our cell but could not read its **SIB1** (the system information that names the network), because SIB1 sat on top of an outside signal (manual section 5.9).

**How.** Manual Chapter 5 sweeps the candidate band with a receive-only tool (`soapy_power`, `hackrf_sweep`, `rtl_power`, UHD or `bladeRF-cli`), repeats the sweep through the day, and ranks the quiet intervals with the kit's analyser. It surveys the uplink band too. Then it turns the chosen interval into cell numbers: the **NR-ARFCN** (the channel number), the SSB position, **point A** (the grid's reference frequency) and the **CORESET#0** index. `ch05-bands.py` plans a cell in any band. The lab cell's numbers are in `lab.env`: band n1, 10 MHz, downlink 2164.85 MHz.

## 5.3 Choose and install the radio

This testbed uses **split 8**, so an SDR that streams samples over USB can be the RU's hardware part, if OAI has a driver for it (UHD for USRPs, libbladeRF for bladeRFs and so on) and it can carry the cell. Manual section 6.2 checks:

- **Bandwidth and sample rate.** The lab cell needs 15.36 million samples per second in each direction.
- **Frequency range.** It must cover both your downlink and uplink frequencies.
- **Full duplex with timestamps.** It must transmit and receive at the same time, with hardware timestamps that keep the two sample streams aligned.
- **USB 3 and power.** A SuperSpeed link (`5000M` in `lsusb -t`) and a stable supply.
- **A clean clock.** A stable on-board oscillator (TCXO or VCTCXO), or an external 10 MHz reference.

The book's worked radio is a **bladeRF 2.0 micro (xA4 or xA9)**, with a USRP B210 and LimeSDR as alternatives. The bladeRF library was built in Lesson 4.

1. Plug the board in, identify it and record its serial in `lab.env`:

   ```bash
   # on the RAN host
   bladeRF-cli -p
   export SDR_SERIAL=$(bladeRF-cli -p | awk '/Serial:/ {print $2; exit}')
   printf 'SDR_SERIAL=%s\n' "$SDR_SERIAL"
   lsusb -t
   ```

   Put the printed serial into `~/lab.env` in place of `CHANGE_ME_GNB_SERIAL`. `lsusb -t` must show the board on a `5000M` (or faster) link, not `480M`.

2. Match the board's images to the driver: manual section 6.4. Our working pair was **firmware 2.6.0** with **FPGA 0.16.0**.

3. Prove power and calibration: manual section 6.5. A board whose clock chip lost power looked exactly like a software fault (manual section 6.5.1).

## 5.4 Render the real cell and prove it in simulation first

The lab gNB file (`$GNB_CONF`, rendered in Lesson 2) already holds the n1 cell. To change frequency, change all the linked numbers together with `ch06-render.py`. Manual section 6.8.1 shows how to move the carrier without breaking the grid.

Before any RF, run **your exact radio configuration** as a simulated twin (manual section 6.13.1). It is the Lesson 4 procedure with your real cell file. If the twin cannot register a UE, the radio will not either, and you have found the fault without transmitting.

## 5.5 Gains: three separate controls

Table 5-1: The three level controls and their lab.env variables.

| Control | Variable | Default | Meaning |
|---|---|---|---|
| Transmit attenuation | `TX_ATT` | `0` | Analogue TX gain reduction. On a bladeRF, OAI sets TX gain to the board's maximum, as libbladeRF reports it, minus `TX_ATT`. The kit's `5g-up` prints 73 − `TX_ATT`, assuming a 73 dB maximum; read the real value from the gNB log line `Get TX gain:` |
| Receive gain | `RX_GAIN` | `40` | Analogue RX gain |
| Digital backoff | `TX_BACKOFF_DB` | `27` | Digital level below full scale; less than 27 dB clipped the bladeRF's converter |

On a cable bench you replace these with measured values (`CABLED_TX_ATT`, `CABLED_RX_GAIN` and so on) from a written power budget. Too much power on a cable can destroy a receiver: always put enough attenuation in the path (manual section 7.11).

## 5.6 Start the real cell

The kit's launcher `5g-up` checks the CPU speed, the USB link and the board, starts packet captures, then starts and supervises `nr-softmodem`. Its partner `5g-down` stops the watchdog before the modem, so the modem is not restarted while you stop it. Install the links and check the launcher's syntax:

```bash
# on the RAN host; installation only, nothing starts
mkdir -p "$HOME/.local/bin"
test ! -e "$HOME/.local/bin/5g-up" &&
  ln -s "$KIT/ran/scripts/5g-up.sh" "$HOME/.local/bin/5g-up"
test ! -e "$HOME/.local/bin/5g-down" &&
  ln -s "$KIT/ran/scripts/5g-down.sh" "$HOME/.local/bin/5g-down"
export PATH="$HOME/.local/bin:$PATH"
bash "$HOME/.local/bin/5g-up" --check && printf 'PASS: launcher syntax checked\n'
```

Then, **only with your authorisation, a surveyed frequency, the antenna and filter chain connected, and the core owner's agreement:**

```bash
# on the RAN host; HUMAN START: the transmitter begins here
source ~/lab.env
taskset -c "$GNB_CPUS" "$HOME/.local/bin/5g-up" \
    --plmn 00101 --serial "$SDR_SERIAL" \
    --tx-att "$TX_ATT" --backoff "$TX_BACKOFF_DB" --rxgain "$RX_GAIN"
```

You should see the pre-flight checks pass, then a banner containing `gNB #1 on air:` and `AMF connected`. Stop it with `5g-down`. Manual section 6.11 explains each check, and section 6.12 confirms the cell with an independent receiver.

**Where the units are now.** The CU, DU and RU software are the same `nr-softmodem` as in Lesson 4. The RU's hardware part is now the bladeRF, its filters and the antenna, joined over USB.

## 5.7 Cabled self-test with an OAI UE

Before a phone, prove the radio with a second SDR running `nr-uesoftmodem`, joined to the gNB by cables and attenuators (manual Chapter 7). It is Lesson 4's procedure with real samples: the same registration, session and `oaitun_ue1` ping gates. On real radios the OAI UE needs three small patches, for its RF bandwidth, an SSB crossing a frame edge and the PRACH amplitude (manual sections 7.5 to 7.8). It proves the PHY, the drivers, the sample transfer and the timing, without radiating.

Band n1 is FDD, so the bench needs two separate attenuated paths: gNB TX to UE RX, and UE TX to gNB RX (manual section 7.11). Never join two TX ports.

> **Not verified in our lab:** We have not run the cabled bench. Compute and measure its power budget in both directions before connecting anything (manual section 7.11).

## 5.8 SIM cards

A phone needs a **programmable test SIM** whose IMSI, K and OPc match a subscriber in your core. The manual uses sysmocom **SJA2**-class cards. Lesson 1, section 1.9, explains each identifier.

**What is on the card.** A SIM is a small file system. The files that matter here:

Table 5-2: The card files and values this lab uses.

| File or value | Holds | Readable? | Notes |
|---|---|---|---|
| `EF.ICCID` | The card's ICCID, also printed on the plastic | Yes | Inventory only; keep it out of photos you share |
| `EF.IMSI` | The IMSI: MCC + MNC + MSIN | Yes | Must start with `00101` for this lab |
| `EF.AD` | Administrative data, including `mnc_len` | Yes | Must say `mnc_len` 2 for `001/01`, or the phone sees `001/010`. The kit script does not change it |
| `EF.SPN` | Service provider name shown on the phone | Yes | Display only |
| `EF.HPLMNwAcT`, `EF.OPLMNwAcT`, `EF.PLMNwAcT` | Home and preferred networks, with radio technologies | Yes | The kit script sets the first entry to `001/01` |
| `EF.FPLMN` | Networks the phone has marked forbidden | Yes | Read it when a phone refuses to select the cell. If `001/01` is listed, note why it was rejected, then clear the entry (fill it with `ff` bytes; the PIN is enough for this file) and restart the phone |
| `EF.MSISDN` (optional) | A copy of the phone number | Yes | Changing it does not change the number the core uses |
| K, OPc | Secret key and derived operator key | **No** | Written once by the vendor or with ADM; must equal the core record |
| ADM, PIN, PUK | Admin code; user PIN; unblock code | **No** | From the vendor's card letter. Each wrong ADM try uses up one of a few attempts; when they run out the card cannot be programmed again |

1. **Read the card first, change nothing.** Install **pySim** (manual section 8.3), insert the card in a USB smart-card reader, and run the kit's read-only script. It reads the ICCID, IMSI, `EF.AD`, SPN, the PLMN lists, the forbidden list, the saved locations and the service table:

   ```bash
   # on your workstation, with the card in the reader
   source ~/lab.env
   umask 077
   mkdir -m 700 "$HOME/ch08-card1"
   cd "$PYSIM_DIR"
   .venv/bin/python pySim-shell.py -p 0 --noprompt \
     --script "$KIT/sim/read-all.pysh" > "$HOME/ch08-card1/before.txt" 2>&1
   ```

   Read `before.txt` privately. Note the ICCID (your label for this card), the current IMSI and `"mnc_len"`. Keep the file: it is your record of the card before any change.

2. **Programme the test PLMN `001/01`**, with the kit's `sim/program-test-plmn.py` or the **SIM Studio** GUI (manual sections 8.4 and 8.5). The script writes `EF.IMSI`, the SPN and the first entry of the three PLMN lists, and resets the saved locations so the phone forgets other networks. It does **not** change `EF.AD` or the keys. Check before you start that `mnc_len` is already 2, and that the K and OPc on the card are the ones in your subscriber record. Read the card again afterwards and compare.
3. **Prove the subscriber with a software twin.** Put the card's IMSI, K and OPc into an OAI UE config and register it in simulation before the card goes near a phone (manual section 8.6). If the twin fails, the phone will fail. Keep the card out of every phone while its twin runs: two devices with one IMSI confuse the core.

Never write a card's ADM code, K or OPc into a chat, a prompt or a file that git tracks.

## 5.9 The phone

1. **Check the phone supports your band in SA mode** (manual section 8.7). Many phones sold as “5G” support SA only in certain bands or regions.
2. **Set it up** (manual section 8.9):
   - Select the test SIM for mobile data and calls.
   - Choose **NR only** where offered. On many Android phones it is under `*#*#4636#*#*` → **Phone information** → **Set Preferred Network Type**.
   - Create an **APN**: name `netLabs!UG-5G` (your `$NETWORK_NAME`), APN `internet`, MCC `001`, MNC `01`, APN type `default,supl`, protocol **IPv4**.
3. **Conducted first** if you have an RF shield box (manual section 8.10), then **over the air** (manual section 8.11).
4. **Read the gates in order** (manual section 8.12): RRC setup in the gNB log, then registration complete in the AMF log, then the PDU session in the SMF log, then real traffic from the phone.

Table 5-3: The first phone faults we hit, and where to look.

| Symptom | Likely cause | Look at |
|---|---|---|
| Phone sees no cell | Band or SA not supported; wrong frequency | Manual sections 8.7 and 6.12 |
| No random access (no PRACH) at all | Phone policy for that PLMN, or band | Use test PLMN `001/01`; manual section 8.9 |
| Phone synchronises but never registers | SIB1 unreadable under interference; uplink or PRACH too weak; `001/01` listed in the SIM's `EF.FPLMN`; wrong `EF.AD` MNC length | Manual sections 5.9 and 8.6; Table 5-2 |
| Registration rejected | IMSI, keys or slice differ between SIM and core | Manual section 8.6 |
| `DNN Not Supported OR Not Subscribed in the Slice` | APN missing or wrong for `001/01` | Fix the APN; manual section 8.9 |
| NR-only setting lost after reboot | Phone firmware resets it | Set it again after each reboot |

> **With an AI agent.** This lesson is where agents must be held back. An agent never starts a transmitter, changes frequency, gain or power, or flashes SDR firmware without you present and agreeing to that exact action. Use one to check a frequency plan (“check these ARFCN, point A and SSB values against the band and raster rules, without touching any radio”) or to read a failing log. Do the radio and SIM steps yourself.

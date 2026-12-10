# Chapter 8 — SIM cards and commercial handsets

```bash
# on every host used in this chapter
source ~/lab.env      # every terminal, every host, every chapter
```

**At the end of this chapter:** two programmable subscriber cards will have a checked identity, known authentication material and matching core subscriptions. Each subscriber will first pass a software test. A commercial phone will then register and browse using its own mobile data. You will be able to distinguish a card problem from a phone policy, radio connection, registration or data-session problem.

**Time needed:** allow two working days, including the **GUI (Graphical User Interface)** rehearsal, private credential checks and controlled phone tests. This is a planning allowance, not a measured duration. Obtaining documented card credentials, a compatible handset variant or spectrum authority can take longer.

**Hardware needed:** a workstation; a compatible smart-card reader and programmable cards for the physical-card stage; the Chapter 6 radio installation; and phones whose exact regional variants support your chosen band in standalone mode. Simulation needs no reader, card, phone or radio. The conducted alternative needs a characterised shield box, coupling antennas, cables and attenuators. Never use an operator-issued card as an experimental programmable card.

**Depends on:** Chapters 0–3 for safe working, networking and subscribers; Chapter 4 for both built modems; Chapter 5 for the band plan; Chapter 6 for the physical cell or its simulator twin; and Chapter 7 for a working software subscriber. Keep Chapter 3's subscriber records; this chapter does not require resetting their authentication counters.

**Test modes.** **SIM (Subscriber Identity Module)** is the familiar name for the subscriber card; section 8.1 separates the card from its applications. A **gNB (next-generation Node B)** is the base station for **5G (fifth-generation mobile networking)**. A **UE (User Equipment)** is a subscriber device, including a phone or software modem. **RAN (Radio Access Network)** connects it to the **core**, the network functions providing authentication and packet services. **OAI (OpenAirInterface)** is our radio software. **RF (radio frequency)** means the physical radio signal. **SDR (software-defined radio)** converts between those signals and software samples. **FDD (Frequency Division Duplex)** uses separate downlink and uplink frequencies; **TDD (Time Division Duplex)** alternates directions on one frequency. Downlink is towards the UE; uplink is towards the gNB. A **band** is a designated radio-frequency range. Our physical example is FDD n1; n78 is the TDD example, not the only alternative.

Table 8-1: Test modes, in the order to attempt them. These are exact command differences; the full commands and gates follow.

| Mode | What you need | What changes in the commands (flags, gains, config file) | Proves | Does not prove |
|---|---|---|---|---|
| Simulated | OAI gNB and UE, core, matching software subscriber; Studio fake card for programming practice | gNB: `"$OAI_BUILD/nr-softmodem" -O "$HOME/ch08-sim1/gnb.conf" --rfsim '--rfsimulator.[0].serveraddr' server`; UE adds `--rfsim '--rfsimulator.[0].serveraddr' "$RAN_HOST_IP"` to its band/grid flags. Studio adds `--fake=sysmo-sja2,sysmo-sja5,eastcompeace,generic`. No radio gain flags. | Subscriber/core consistency, OAI signalling and packet sessions; fake Studio proves its rehearsal workflow. | Physical-card contents, reader compatibility, phone carrier policy, RF or hardware timing. |
| Cabled / conducted | Phone inside an RF shield box, internal coupling antennas, protected paths to the real radio | Remove `--rfsim` and simulator-address flags. With the Chapter 6 launcher: `5g-up --tx-att "${CABLED_TX_ATT:?complete the power budget}" --rxgain "${CABLED_RX_GAIN:?calibrate receive gain}" --backoff "$TX_BACKOFF_DB"`. Phone replaces OAI UE; no UE command or phone gain flag exists. | Real phone/card interoperability and physical-layer timing within the characterised coupled path. | Site coverage, outdoor interference, or perfect shielding. |
| Over the air | Authorised band/power/site, surveyed channel, suitable antenna chain | Same Chapter 6 hardware/configuration selection; use `5g-up --tx-att "$TX_ATT" --rxgain "$RX_GAIN" --backoff "$TX_BACKOFF_DB"`. Phone settings and core subscription stay the same as conducted. | The real phone link in the measured environment. | Another band, regional phone variant or site. |

**Conducted** means a protected cable path; a phone's last centimetres remain wireless inside the enclosure. An **RF shield box** is a screened enclosure with internal coupling antennas. **OTA (over the air)** means intentional radiation through the site's antenna system. **Gain** increases signal level; **attenuation** reduces it; digital **backoff** reduces waveform amplitude before conversion. RF simulation emits no RF and requires no transmitting-spectrum licence. No conducted phone run is recorded.

A **7.2x O-RU (O-RAN radio unit)** is a first-class physical-radio alternative to the split-8 SDR. **O-RAN** names the open radio-access architecture; a **functional split** places parts of radio processing on different devices. Use section 6.16's `fhi_72` procedure for that radio, not SDR device/gain flags. It requires **PTP (Precision Time Protocol)** timing, a **DPDK (Data Plane Development Kit)** packet-processing network interface, isolated processor cores, and the control/user/synchronisation/management planes, abbreviated **C/U/S/M**. OAI's cited tutorial supports Category A radios, with the relevant precoding in the distributed unit. We have not operated a physical 7.2x O-RU; its n77 simulator twin reached **RRC (Radio Resource Control)** setup, the creation of the radio control connection. The phone/card/core checks below apply equally, but rfsim does not test its timing plane or Ethernet fronthaul.

## 8.1 Understand the card, applications and files before changing anything

**What we are doing.** Build a map of what can change, what remains secret and what the phone actually reads. A **UICC (Universal Integrated Circuit Card)** is the secure smart-card platform. A **USIM (Universal Subscriber Identity Module)** is its application for mobile subscription identity and authentication. An **ISIM (IP Multimedia Services Identity Module)** is its application for multimedia-service identities and authentication. One UICC can contain both applications. A card advertised as “5G” is not proof that its files, algorithms and your phone's policy match this lab.

**Why.** Changing the displayed network name does not change the subscription. Changing the subscription identity does not change the secret key. Turning on a service bit cannot create a missing file. Those distinctions prevented us from treating absent 5G-specific files as the cause of a phone that never attempted radio access.

### 8.1.1 Identity is structured text, not an integer

A **PLMN (Public Land Mobile Network)** identity combines the three-digit **MCC (Mobile Country Code)** and a two- or three-digit **MNC (Mobile Network Code)**. The isolated book network uses `$MCC/$MNC`, default `001/01`. Keep leading zeros. An **IMSI (International Mobile Subscriber Identity)** combines that prefix with an **MSIN (Mobile Subscription Identification Number)**. The book's SIM1 and SIM2 use `$SIM1_IMSI` and `$SIM2_IMSI`; SIM3 remains the separate Chapter 7 software-test identity. A software clone of SIM1 in this chapter is deliberately SIM1, so its physical phone must be off or without that card while the clone runs.

A **SUPI (Subscription Permanent Identifier)** is the permanent 5G subscriber identifier; this lab uses the IMSI form. A **SUCI (Subscription Concealed Identifier)** carries a representation of that identity for initial registration. A non-null protection scheme conceals the subscriber-specific portion using the home network's public key. The **null scheme** provides no such concealment. A working null-scheme lab registration is not evidence that a deployed private network protects permanent identities.

[Section 1.7.4](01-architecture-and-planning.md#174-every-identifier-at-a-glance-what-it-is-where-it-lives-who-checks-it) lists every identifier and key, with its format, where it is stored and which function checks it. An **ICCID (Integrated Circuit Card Identifier)** identifies the physical card inventory item. It is not the IMSI, and it is not the phone number. An **MSISDN (Mobile Station International Subscriber Directory Number)** is the subscriber's dialling number; the book defaults are `$SIM1_MSISDN` and `$SIM2_MSISDN`. Reading or editing its optional card copy does not provision routing or a core subscriber.

**NR (New Radio)** is the 5G radio technology. **SA (Standalone)** means NR attaches directly to a 5G core. **NSA (Non-Standalone)** uses an LTE anchor; **LTE (Long Term Evolution)** is the earlier radio system. A specification saying “5G n1” may describe an NSA combination and say nothing about n1 SA. Card identity, band support and SA policy are independent gates.

### 8.1.2 The public file tree

An **MF (Master File)** is the card's top-level directory. An **ADF (Application Dedicated File)** is an application's root. A **DF (Dedicated File)** groups files. An **EF (Elementary File)** stores one type of data. Dotted names are pySim's symbolic names; hexadecimal file identifiers are the card's selectors. A **byte** is eight bits; **hexadecimal**, or hex, represents each byte with two base-16 digits.

![Figure 8-1: Files relevant to a phone subscription](images/diagrams/ch08-sim-files.svg)

*Figure 8-1: Public file map. Authentication secrets are not ordinary reportable files; optional applications and directories depend on the actual card.*

Table 8-2: Files to inspect and why. Underscores in prose and dots in shell paths refer to the same named files.

| File / application path | Meaning and consequence |
|---|---|
| `MF/EF.ICCID` | Physical inventory identity. Keep it private in photographs and reports. |
| `MF/ADF.USIM/EF.IMSI` | IMSI, encoded as decimal digits packed into nibbles. A nibble is four bits. The phone derives its home identity from this and administrative information. |
| `MF/ADF.USIM/EF.AD` | Administrative data; `mnc_len` specifies two versus three MNC digits. pySim's `EF_AD` class places it in the low nibble of the fourth byte. A stale length can make an IMSI intended for `001/01` look like `001/010`. Preserve the other administrative fields. |
| `MF/ADF.USIM/EF.SPN` | **SPN (Service Provider Name)** and its display conditions. Useful for recognising the test SIM; it is not the broadcast PLMN or a band-unlock mechanism. |
| `MF/ADF.USIM/EF.HPLMNwAcT` | Home-PLMN selector with access technology. **HPLMN** is the home PLMN; **AcT** means access technology. |
| `MF/ADF.USIM/EF.OPLMNwAcT` | Operator-controlled preferred PLMN list with technologies. Its first entry is changed by the kit script; later entries remain. |
| `MF/ADF.USIM/EF.PLMNwAcT` | User-controlled PLMN selector with technologies. The kit also changes its first entry. |
| `MF/ADF.USIM/EF.FPLMN` | **FPLMN (Forbidden PLMN)** list: networks the card/phone has recorded as forbidden. Read it when selection fails; do not routinely clear evidence before understanding the rejection. |
| `MF/ADF.USIM/EF.EHPLMN`, if present | Equivalent home networks. The CLI programming script does not change this file. One of our card classes did not provide it. |
| `MF/ADF.USIM/EF.LOCI`, `EF.PSLOCI`, `EF.EPSLOCI` | Saved location/registration state for legacy circuit, packet and evolved-packet systems. The script resets these to “not updated” for the new PLMN. These are local records, not registrations sent to the core. |
| `MF/ADF.USIM/EF.UST` | **UST (USIM Service Table)**: bits advertising services supported by the application. File length bounds the service numbers it can represent. |
| `MF/ADF.USIM/DF.5GS/EF.SUCI_Calc_Info` | **5GS (5G System)** directory and SUCI calculation information: public protection schemes and home-network public keys. Support depends on the application and service configuration. |
| `MF/ADF.ISIM/EF.IMPI`, `EF.IMPU`, `EF.DOMAIN` | Private multimedia identity, public multimedia identities, and home domain. These prepare Chapter 9; they do not provide packet data by themselves. |

**UTRAN (UMTS Terrestrial Radio Access Network)**, **E-UTRAN (Evolved UTRAN)**, **NG-RAN (Next Generation RAN)** and **GSM (Global System for Mobile Communications)** are access technologies represented in the selector files. The script writes the technology mask `c8c0`. Its source describes that mask as enabling these technologies, including NG-RAN. It does not turn a GSM-only card into a USIM or make a phone support an unavailable band.

The local pySim source `pySim/ts_31_102.py` names service 122 “5GS Mobility Management Information”, 123 “5G Security Parameters”, 124 “Subscription identifier privacy support”, and 125 “SUCI calculation by the USIM”. The SJA2-class card in our notes lacked `DF.5GS`; its application security rules rejected file creation even after legitimate administration verification. Leave services 122–125 off on that card. Our other test-card class had a 12-byte UST: `12 × 8 = 96` services, so those four numbers could not even fit. Neither limitation prevented the observed null-scheme phone attachment.

For ISIM, **IMPI (IMS Private User Identity)** is the private authentication identity; **IMPU (IMS Public User Identity)** is a public address; **IMS (IP Multimedia Subsystem)** supplies calls and messaging. **IP (Internet Protocol)** carries packets. The home domain is `$IMS_DOMAIN`, default `ims.mnc001.mcc001.3gppnetwork.org`; the MNC is padded to three digits in this domain even though the SIM's MNC length is two. A **P-CSCF (Proxy Call Session Control Function)** is the phone's first IMS signalling proxy; its address is `$PCSCF_IP`. Chapter 9 supplies the complete identity and service procedure. Do not manufacture an ISIM application where the card has none.

### 8.1.3 Choose a card by capability and documented ownership

Programmable SJA2/SJA5-class cards expose documented administrative operations; the inspected Studio profiles distinguish their capabilities. SJA5 supports additional 5G files and TUAK controls in that implementation. **TUAK** is another authentication algorithm family, separate from Milenage. Generic programmable USIMs and vendor-specific test cards may have different file sets, key formats and access rules. “Generic” is not permission to send another vendor's commands.

Our sources record a programmable SJA2-class card and another vendor's test USIM. Their authentication material was checked privately and their network identity changed. They do not establish that every card of either class permits secret-key writes. Studio deliberately disables the second vendor's unproven key-write controls. Obtain the card's documented administrative credential and supported commands before buying or changing it. A commercial operator's card usually restricts these operations; it is not the substitute to experiment on.

## 8.2 Understand authentication and why a verified sync failure matters

**What we are doing.** Follow **5G-AKA (5G Authentication and Key Agreement)**, the challenge-response procedure that proves subscription knowledge and derives session keys. It is independent of FDD versus TDD: our n1 and the n78 example change the physical channel, not the card/core secret agreement. The same principle applies throughout **FR1 (Frequency Range 1)**, the lower NR range, and **FR2 (Frequency Range 2)**, the higher range used for millimetre-wave examples. Section 8.7 matches these ranges to actual radios and phones.

**Why.** A phone can see a cell with no valid subscription. Conversely, a correct key cannot make an unsupported phone transmit. Diagnose the boundary that failed rather than repeatedly writing card secrets.

### 8.2.1 K, OP, OPc, AMF and SQN

**K**, also called **Ki** in these tools, is the long-term subscriber authentication key. **OP (Operator Variant Algorithm Configuration Field)** is the operator parameter for **Milenage**, the AES-based authentication algorithm family used here. **AES (Advanced Encryption Standard)** is the block cipher underlying it. **OPc** is the derived operator parameter specific to a K/OP combination. Both are 16 bytes, conventionally 32 hex digits. They are not interchangeable input labels.

The Studio implementation, `crypto/milenage.py::derive_opc()`, gives the exact relation:

```text
OPc = AES-128(K, OP) XOR OP
```

**XOR (exclusive OR)** combines corresponding bits, producing one when they differ. Supplying an OP value in a field labelled OPc generally gives a different algorithm result. With OPc stored, no OP is required for this lab's authentication calculation. We use the public isolated-test inputs `$SIM_K` and `$SIM_OPC`; they are already in `lab.env`. Never substitute a real credential in prose, a screenshot, a command argument or an agent prompt.

**AMF (Authentication Management Field)** here is a two-byte authentication field, `$SIM_AMF`, default `8000`. It is not the **AMF (Access and Mobility Management Function)**, the core function that handles registration and mobility. Write the full meaning when ambiguity matters. The authentication field participates in the authentication token; changing it is not a way to fix a core address.

**SQN (Sequence Number)** is the freshness counter used to reject replayed challenges. Card and network maintain related state; they need a valid freshness relationship, not a permanent human-enforced equality after every operation. **Replay** means reusing an old message. A local AKA test can advance the card state. Replacing a database record with SQN zero after it has authenticated can create a synchronisation problem even when K/OPc remain correct.

**ADM (Administrator credential)** authorises protected card management operations. It is separate from K. **PIN (Personal Identification Number)** controls user access; **PUK (PIN Unblocking Key)** recovers a blocked PIN where supported. These credentials have limited attempt counters. Wrong format is still a wrong attempt. A blocked administrative credential can make a card permanently unprogrammable. There is no chapter step that guesses a credential, tries all formats or repeatedly sends verification until it works.

### 8.2.2 The exchange, one decision at a time

The **AUSF (Authentication Server Function)** handles authentication service. The **UDM (Unified Data Management)** supplies subscriber authentication data. A **serving network** is the network requesting access authentication; a **home network** owns the subscription. The UE's **ME (Mobile Equipment)** is the phone/modem outside the UICC. **NAS (Non-Access Stratum)** is the UE/core signalling carried through the gNB. The gNB transports the exchange; it does not receive K.

![Figure 8-2: Authentication without sending K](images/diagrams/ch08-5g-aka.svg)

*Figure 8-2: 5G-AKA roles and decisions. RAND, AUTN, responses and derived keys are protocol material, not values to paste into troubleshooting reports.*

1. The UE begins registration with a temporary identity if usable, otherwise with its SUCI. The home network resolves the subscriber. With the null scheme this gives no cryptographic identity concealment.
2. The home authentication side creates **RAND**, a random challenge, and **AUTN (Authentication Token)**. Milenage computes **MAC-A**, the network-authentication message code; **AK (Anonymity Key)** conceals the SQN field within AUTN. The token structure in Studio's `crypto/aka.py::generate_vector()` is `(SQN XOR AK) || AMF || MAC-A`, where `||` means concatenate bytes.
3. The AMF network function relays Authentication Request containing RAND/AUTN. The USIM recomputes the authentication code using K/OPc. A valid code authenticates the network's knowledge. Only then should freshness be treated as an authenticated SQN decision.
4. If freshness is acceptable, Milenage produces **RES (Response)**, **CK (Cipher Key)** and **IK (Integrity Key)**. **Integrity** detects unauthorised message modification; ciphering provides confidentiality. The equipment derives the 5G-specific **RES\*** from the response and serving-network context. The core compares the corresponding expected/hashed values, including **XRES\*** and **HXRES\***, rather than treating a bare legacy RES as the complete 5G check.
5. The serving side checks the hashed response and the home authentication side verifies the expected response. A key hierarchy derives authentication and access keys, including **K_AUSF**, **K_SEAF (Security Anchor Function key)** and **K_AMF**, binding subsequent security to the authenticated context. The application-visible “AKA test” is a card/vector consistency test; it does not execute this complete live-core hierarchy.
6. The core and UE select NAS security, exchange Security Mode Command/Complete, finish Registration Accept/Complete, and separately establish a packet session. A successful card test is not registration; registration is not data service.

If the token authenticates but freshness fails, the USIM can return **AUTS (Authentication Synchronisation token)**. Its concealed SQN is authenticated using **MAC-S**, the resynchronisation authentication code, and **AK\***, the resynchronisation anonymity key. Studio's `resync_sqn()` first recovers a candidate SQN, calculates `f1star(..., AMF=0000)`, and rejects the recovery unless MAC-S verifies. A valid AUTS MAC-S against a known challenge is strong evidence that the candidate K/OPc and algorithm agree with the card. A generic log saying “synchronisation failure” alone is not that proof. Do not respond by rewriting K or setting every counter to zero.

The Studio Milenage code and vector test cover the USIM calculation. The serving and home network derivation follows the 5G-AKA procedure.

> **Not verified in our lab:** Check the full 5G-AKA derivation and message order against your release of 3GPP TS 33.501. The Studio test checks the USIM vector.

## 8.3 Prepare pySim and make a read-only card inventory

**What we are doing.** Use **pySim**, the local Python card tooling, through **PC/SC (Personal Computer/Smart Card)**, the host's smart-card interface. **pcscd** is the PC/SC service daemon. A **venv (Python virtual environment)** keeps Python dependencies separate from the operating system. Reading the public files comes before any credential verification or programming.

**Why.** Our workstation’s system Python lacked `pyscard`, the Python PC/SC binding. The working tools were in `~/pysim/.venv`. A reader problem is not diagnosed by sending ADM. pySim also accepts the ADM argument through a hex/decimal parser; arbitrary alphabetic ASCII is not automatically a safe `verify_adm` input.

**Before you start.** Obtain Osmocom pySim at revision `2761d16` and the dependencies for your **OS (Operating System)**, the software platform managing the host. Define these two path variables in your `~/lab.env`.

```bash
# on your workstation
: "${PYSIM_DIR:=$HOME/pysim}"
: "${SIM_STUDIO_DIR:=$HOME/netlabs-sim-studio}"
export PYSIM_DIR SIM_STUDIO_DIR
```

**Steps.**

1. Prepare pySim on your workstation. Use the following checkout if `$PYSIM_DIR` is new:

```bash
git clone https://gitea.osmocom.org/sim-card/pysim.git "$PYSIM_DIR"
git -C "$PYSIM_DIR" checkout 2761d16
```

On a connected workstation, install the OS packages and create the venv using the commands below, then run
`"$PYSIM_DIR/.venv/bin/python" -m pip install -r "$PYSIM_DIR/requirements.txt"` and
`"$PYSIM_DIR/.venv/bin/python" -m pip install --no-deps -e "$PYSIM_DIR"`.
Use the wheel procedure below on a disconnected workstation. Check the prepared environment without connecting a reader:

```bash
# on your workstation
cd "$PYSIM_DIR"
.venv/bin/python - <<'PY'
import smartcard, pySim, Cryptodome.Cipher.AES
print('PASS: card and authentication libraries import; no reader opened')
PY
```

You should see:

```text
PASS: card and authentication libraries import; no reader opened
```

For a fresh installation, the pySim README names `pcscd`, `libpcsclite-dev`, Python and pyscard dependencies; Studio's Linux notes add the `libccid` reader driver. **CCID (Chip Card Interface Device)** is a common USB reader interface. **USB (Universal Serial Bus)** connects the reader to the host. On a prepared Debian/Ubuntu package cache, the human installs them with:

```bash
# on your workstation; human installation
sudo apt install pcscd libpcsclite-dev libccid python3-venv python3-pip
sudo systemctl enable --now pcscd.socket
cd "$PYSIM_DIR"
python3 -m venv .venv
```

You should see: the package manager reports the requested packages installed, and venv creation exits successfully without normal output. Do not recreate an existing working venv. The exact package-version transcript depends on the distribution.

> **Not verified in our lab:** Confirm the offline package cache and complete wheel set on your target OS and Python version before connecting the reader.

The checkout's `requirements.txt` contains Git dependency URLs, so `pip --no-index -r requirements.txt` is **not** an offline installation recipe. Have the environment custodian supply a wheel archive containing the complete reviewed dependency closure, including the Git-built packages. A **wheel** is an installable Python package archive. Place only those reviewed wheels in `$HOME/sim-wheels`, then use:

```bash
# on your workstation; only for a new environment and a complete local wheel set
cd "$PYSIM_DIR"
.venv/bin/python -m pip install --no-index --no-deps "$HOME"/sim-wheels/*.whl
.venv/bin/python -m pip install --no-deps --no-build-isolation -e "$PYSIM_DIR"
.venv/bin/python -m pip check
```

You should see, for the final command:

```text
No broken requirements found.
```

`--no-deps` prevents dependency resolution from fetching the direct Git references. It also means missing transitive dependencies will not be filled automatically. The wheel set must include the build tooling needed by the local editable installation. **Editable** means imports use the local checkout. Studio’s pySim revision is `2761d16`; a new checkout or another Python version needs its own compatibility check.

2. **Simulated:** practise the file views and writes on Studio's fake card in section 8.4. There is no physical read-back in that mode. **Conducted:** physical-card work is identical whether the future phone is shielded or not; keep the gNB stopped and card out of the phone. **OTA:** use the same read-only procedure, still with the transmitter stopped. Card programming itself needs no RF in any mode.

3. Insert one owned test card into one compatible reader. Close Studio and other card tools. The kit uses PC/SC reader index `0`; disconnect other readers so that index is unambiguous. Run the public inventory in a private terminal:

```bash
# on your workstation
source ~/lab.env
umask 077
mkdir -m 700 "$HOME/ch08-card1"
cd "$PYSIM_DIR"
set -o noclobber
.venv/bin/python pySim-shell.py -p 0 --noprompt \
  --script "$KIT/sim/read-all.pysh" > "$HOME/ch08-card1/before.txt" 2>&1
```

You should see: no terminal output because both streams go to the private file. Inspect that file locally. `mkdir` and `noclobber` deliberately refuse to reuse an old evidence destination. A subsequent card uses `ch08-card2`, not an overwritten SIM1 record.

The real `sim/read-all.pysh` begins:

```text
select MF/EF.ICCID
read_binary_decoded
select MF/ADF.USIM/EF.IMSI
read_binary_decoded
select MF/ADF.USIM/EF.AD
read_binary_decoded
```

It then reads SPN decoded, the three PLMN-with-technology files raw, FPLMN, LOCI, PSLOCI, EPSLOCI and UST. **Decoded** means interpreted named fields; **raw** means their stored bytes. `select` navigates; `read_binary` reads bytes; `read_binary_decoded` invokes the known file decoder. None verifies ADM, PIN or an AKA challenge. These are safe read-only starting commands on an unmodified supported card. A protected read may fail; do not supply a PIN merely to make the inventory look complete.

**Check.** Privately establish that the selected physical card is the intended inventory item, IMSI and SPN are readable, EF_AD's `mnc_len` is known, and each optional-file error is understood. The expected decoded EF_AD field for the default lab is `"mnc_len": 2`. Existing vendor IMSI/SPN values are intentionally not reproduced. Keep the before file; it is public-state recovery context, not a backup of K, OPc, ADM or inaccessible files.

**If it goes wrong.** No reader → check PC/SC service/driver and local-user access. Reader busy → close the other tool. Missing `smartcard` import → use the venv, not system Python. File-not-found status `6a82` → inspect the card's real capabilities; do not try to create `DF.5GS`. Wrong ADM has no place in this read-only gate. Do not run the GUI routinely as root or make reader devices world-writable to bypass an access problem.

> **With an AI agent.** Supply `read-all.pysh`, the import check, card model and a sanitised list of present/missing files. Use read-only permissions. Keep the inventory and vendor material private.
>
> ```text
> Review sim/read-all.pysh and my sanitised file-presence checklist. Explain
> EF_AD MNC length and optional-file failures. Do not open credential files,
> connect a reader, verify ADM/PIN, send APDUs or run a transmitter. Show the
> library import gate and identify any read whose absence blocks programming.
> ```
>
> The human reads the card and verifies the private identity and file map.

## 8.4 Rehearse every SIM Studio screen without a card

**What we are doing.** Use **SIM Studio**, the netLabs!UG desktop GUI, to learn read → queue → review → apply → verify. It uses pySim as a library. A **fake card** is an in-memory implementation replacing physical-card access. A **vault** is optional encrypted credential storage. A **snapshot** records readable public card state; it is not a secret-key backup.

**Why.** Studio’s screenshots use the synthetic SJA5 profile. Practise the workflow in fake mode before authorising an irreversible credential operation. **Fake mode replaces only the card service:** SSH provisioning can still reach a real core.

**Before you start.** This optional walkthrough needs a separately supplied SIM Studio source release. Continue at section 8.5 with the kit's pySim commands if you are building from the zip alone. If you have Studio, read its `README.md`, `docs/user-guide.md` and `docs/hardware-validation.md`. The steps below run from the Linux source checkout. Check the README for installer availability and the hardware checklist for your platform, reader and card.

**Steps.**

1. Start the isolated desktop demo on your workstation, not a browser. There is no web URL, login page or default account password. Access is your local desktop session; the vault has its own passphrase. No tunnel or port-forward is required. The application data override below is a new book variable; keep it in your private lab configuration when using the demo.

```bash
# on your workstation, in its local desktop terminal
source ~/lab.env
: "${PYSIM_DIR:=$HOME/pysim}"
: "${SIM_STUDIO_DIR:=$HOME/netlabs-sim-studio}"
: "${NETLABS_SIM_STUDIO_HOME:=$HOME/ch08-studio-demo}"
export PYSIM_DIR SIM_STUDIO_DIR NETLABS_SIM_STUDIO_HOME
umask 077
cd "$SIM_STUDIO_DIR"
PYTHONPATH=src .venv/bin/python -m netlabs_sim_studio.gui.app \
  --fake=sysmo-sja2,sysmo-sja5,eastcompeace,generic
```

You should see: the splash window followed by the desktop application, with fake readers on Card. Terminal silence is not a gate. Do not infer a physical reader connection from a fake reader's name. For a fresh source install into a dependency-complete Studio venv, `"$SIM_STUDIO_DIR/.venv/bin/python" -m pip install --no-deps --no-build-isolation -e "$SIM_STUDIO_DIR"` installs the local package without fetching the pySim Git dependency; first run section 8.3's offline dependency preparation for that environment. The source declares Python ≥3.12. It records a development Python 3.14/PySide6 6.12 environment and a Python 3.12 release target; do not silently mix their wheel sets.

![Figure 8-3: Studio starts locally](images/screens/ch08-simstudio-splash.png)

*Figure 8-3: The Studio launch screen. Studio is a local desktop program, not a core web console.*

2. **Card:** choose a fake reader and **Connect**. **Refresh readers** refreshes the list; **Read all files · Ctrl+R** refreshes public state. Inspect **ATR (Answer to Reset)**, the card's public reset-identification bytes, detected profile, applications and capability explanations. A profile override cannot override card security. **Probe proprietary files (read-only)** performs bounded file-selection metadata probes for the supported vendor profile. It neither reads keys nor proves key writability.

![Figure 8-4: Card and reader](images/screens/ch08-simstudio-00-card.png)

*Figure 8-4: Reader selection, Connect and public card information on the simulated SJA5 profile.*

![Figure 8-5: Card capabilities](images/screens/ch08-simstudio-00-card-bottom.png)

*Figure 8-5: The lower Card view explains capabilities and the limited vendor-file probe.*

3. **Overview:** read identity, home PLMN, SPN, location states, services, ISIM and available 5G data. A red rejection state and “not updated” mean different things. Expand **File details** to see the public decoded/raw file information. **Export report…** saves public JSON or HTML, not secrets. **JSON (JavaScript Object Notation)** is a structured text format; **HTML (Hypertext Markup Language)** describes a page. Public reports still contain identifying information and need sanitising before sharing.

![Figure 8-6: Overview](images/screens/ch08-simstudio-01-overview.png)

*Figure 8-6: Overview groups identity and registration-state evidence. A network name is not an attach result.*

4. **Identity:** inspect IMSI, MSISDN, SPN/display condition, access classes, MNC length and capability-gated ICCID editing. An **access class** participates in access-control policy; it is not the radio band. Blank text means unchanged. Set the default lab MNC length to two only when the decoded card length conflicts. Use **Queue identity changes**. This makes a proposed plan; it writes nothing. Preserve the remaining EF_AD fields instead of replacing the entire file with a guessed value.

![Figure 8-7: Identity editor](images/screens/ch08-simstudio-02-identity.png)

*Figure 8-7: Check leading zeros and MNC length before queuing identity changes.*

5. **Network:** **Queue move to test PLMN** is the GUI's coordinated `001/01` preset. Enter the intended `$SIM1_IMSI` explicitly rather than accepting an unexpectedly preserved subscriber suffix. Its planner coordinates IMSI, SPN, supported selector entries, location resets and conflicting MNC length. This is broader than the kit CLI script in section 8.5. For another PLMN use the individual editors with your `lab.env` values; do not apply the fixed test preset unchanged. **Add network** and **Remove selected** edit the proposed list; **Queue selected network list** queues it. Technology controls cover UTRAN, E-UTRAN, NG-RAN and GSM while preserving extra known bits. **Queue location state reset** and **Queue forbidden PLMN list clear** are separate actions. Clear a forbidden entry only after resolving why it was forbidden.

![Figure 8-8: Network preset and selectors](images/screens/ch08-simstudio-03-network.png)

*Figure 8-8: The preset is specifically the isolated test PLMN; the individual editors support other lab plans.*

![Figure 8-9: Network-state reset controls](images/screens/ch08-simstudio-03-network-bottom.png)

*Figure 8-9: Queued resets affect stored card state. They do not send registration messages.*

6. Learn the shared **ADM**, **Pending changes** and **Snapshots…** controls with the fake card. **Hex** means eight bytes represented by 16 hex digits; **ASCII** means the documented eight characters; **ASCII upper-case** upper-cases the characters before transmission. **ASCII (American Standard Code for Information Interchange)** assigns character byte values. Choose the documented fake fixture format. The public fake fixture in the Studio README is not a credential to try on a real card. Its literal is deliberately not repeated here.

**Verify ADM once** sends one attempt. Acknowledge an unknown or three-or-fewer retry count only when you already know the credential and format; acknowledgement does not make guessing safe. **Fill from vault** fills known material where available. **Close** closes the dialog. A failed attempt is a stop gate.

In **Pending changes**, inspect the target card and each public old/new value. **Remove selected** discards an unwanted queued item. **Apply changes…** requests explicit application. Check each item's verified result and pre-write snapshot location. The engine snapshots public state before the first session write and stops on failure. Earlier writes may already have succeeded; there is no automatic rollback.

In **Snapshots…**, **Save current read as snapshot** saves the current public capture. **Compare** compares selected captures or a capture against a fresh read. **Queue restore from first snapshot** prepares supported public-file restoration on the same card. Review/apply it normally. It cannot restore keys, credentials, absent applications or vendor-specific side effects. Keyboard shortcuts are Ctrl+R to read, Ctrl+Return for pending changes, Ctrl+Shift+A for ADM, and Ctrl+Shift+S for snapshots.

![Figure 8-10: ADM format and attempt gate](images/screens/ch08-simstudio-qa-dialog-adm.png)

*Figure 8-10: Select the documented representation before one explicit verification; never cycle through formats.*

![Figure 8-11: Review before application](images/screens/ch08-simstudio-qa-dialog-review.png)

*Figure 8-11: The review dialog shows planned public differences and masks secret changes.*

![Figure 8-12: Public snapshots](images/screens/ch08-simstudio-qa-dialog-snapshots.png)

*Figure 8-12: Compare or queue a public restore. A snapshot does not contain recoverable authentication secrets.*

7. **Authentication:** select the supported algorithm and OP or OPc correctly. **Generate K** proposes fresh material; **Derive OPc from K + OP** performs the local derivation; **Fill from vault** retrieves credentials; **Save to vault** stores them without programming. **Show typed key material** deliberately reveals values; leave it off for shared sessions and screenshots. **Queue key change** makes a masked plan. For the book's isolated public-test pair, only programme `$SIM_K/$SIM_OPC` on a supported owned card after reviewing its exact capability and credential backup. Existing vendor-key cards can instead retain their keys, with matching private core/software inputs. The CLI identity script does not make either choice for you.

**Show advanced parameters** exposes Milenage rotations/constants, SQN and supported TUAK controls. **Read current authentication parameters**, after ADM verification, loads a private memory view. Proposed, current and standard parameters are separate. **Reset to standard** proposes defaults; it is not a write. **RES length (bytes)** on this screen differs from the AKA screen's bits. SJA2's implemented Milenage/XOR contexts and 2G COMP128 support are not SJA5 TUAK support. **COMP128** is a legacy 2G authentication family; **XOR authentication** is a simplified test algorithm, not this chapter's Milenage plan. Do not switch algorithms to silence a mismatch.

![Figure 8-13: Authentication editor](images/screens/ch08-simstudio-04-authentication.png)

*Figure 8-13: Algorithm, K and OP/OPc are separate choices; the example uses synthetic values.*

![Figure 8-14: Milenage advanced parameters](images/screens/ch08-simstudio-qa-authentication-constants.png)

*Figure 8-14: Current, standard and proposed constants must not be confused.*

![Figure 8-15: Sequence-number controls](images/screens/ch08-simstudio-qa-authentication-sqn.png)

*Figure 8-15: SQN controls are advanced credential state, not a routine reconnect fix.*

![Figure 8-16: TUAK capability](images/screens/ch08-simstudio-qa-authentication-tuak.png)

*Figure 8-16: TUAK controls belong to the supporting card/profile; this chapter keeps Milenage.*

8. **Services:** select UST, **IST (ISIM Service Table)** or **EST (Enabled Services Table)**; search by service number/name and check the proposed bits. The enabled count covers the whole table even while filtered. **Queue service table changes** proposes differences. Read dependency warnings. A 12-byte UST cannot represent service 122, and an SJA2 does not gain a 5GS directory from a tick box.

![Figure 8-17: Service tables](images/screens/ch08-simstudio-05-services.png)

*Figure 8-17: Service bits advertise real backed capabilities.*

![Figure 8-18: Service dependencies](images/screens/ch08-simstudio-05-services-bottom.png)

*Figure 8-18: The lower Services view includes the queue action and dependency context.*

9. **ISIM:** prepare IMPI, the IMPU list, domain and P-CSCF address. **Add identity** and **Remove selected** modify the proposed list; **Use test IMS domain** fills the default domain; **Queue ISIM changes** queues supported edits. Empty proposed fields/lists leave existing values unchanged. Follow Chapter 9 before applying identities: a plausible-looking string is not evidence that PyHSS, the IMS subscriber server, agrees. Missing ISIM files remain missing.

![Figure 8-19: ISIM identities](images/screens/ch08-simstudio-06-isim.png)

*Figure 8-19: Prepare multimedia identities for Chapter 9 without confusing them with the packet subscription.*

10. **5G / SUCI:** supporting cards can receive public SUCI protection configuration. Profile A uses X25519; Profile B uses secp256r1, two public-key cryptography choices. **Generate key pair** generates proposed material; **Use public key below** places the public key into the proposed configuration. Review the protection/key identifiers, routing indicator and **USIM computes SUCI** selection, then **Queue SUCI configuration**. A **routing indicator** helps the home network route identity handling. Only the public home-network key enters the card plan. **Reveal generated private key** exposes separate private core material; this GUI action does not install it into the core. Leave non-null SUCI provisioning for an end-to-end core-key plan. Do not change the already working null scheme merely because this page exists.

![Figure 8-20: 5G identity privacy](images/screens/ch08-simstudio-07-5g-suci.png)

*Figure 8-20: SJA5 fake-card SUCI controls. Public-card and private-core keys have different destinations.*

11. **PINs:** **Refresh status** reads the available status/count information; opening the tab does not verify a PIN. PIN1, PIN2 and **UPIN (Universal PIN)** have separate controls. **Verify PIN**, **Change PIN**, **Enable PIN**, **Disable PIN**, and **Unblock with PUK** are immediate operations with their own confirmation, not ordinary pending edits. Unknown counts remain unknown. Rehearse only on fake cards; do not “test” a real credential to discover whether it was right.

![Figure 8-21: PIN and unblock operations](images/screens/ch08-simstudio-08-pins.png)

*Figure 8-21: Each credential operation can consume an attempt; Refresh status is a distinct action.*

12. **AKA test:** enter the matching K/OPc, Milenage, SQN and authentication AMF, or **Fill from vault**. Match **RES length (bits)** to the card. **Run AKA test once** creates a challenge and compares the returned response and derived key fields locally. PASS is a card/vector match. A clean sync failure may show a recovered SQN only after AUTS authentication. History excludes credential/vector material and clears on removal. This immediate action can advance SQN; stop to review a failure rather than hitting Run repeatedly.

![Figure 8-22: Local AKA test inputs](images/screens/ch08-simstudio-09-aka-test.png)

*Figure 8-22: A local challenge checks authentication agreement; it contacts no mobile core by itself.*

![Figure 8-23: AKA results and history](images/screens/ch08-simstudio-09-aka-test-bottom.png)

*Figure 8-23: Inspect the classified result and any authenticated recovery guidance before another explicit challenge.*

13. **Core network:** **Fill from card** supplies public identity and, where available, unlocked-vault credentials. It does not extract unknown K from an ordinary public read. Set Data DNN to `$DNN_INTERNET` and slice to `$SST/$SD`. A **DNN (Data Network Name)** selects the packet service. A **slice** is a selected logical service context; **S-NSSAI (Single Network Slice Selection Assistance Information)** names it using **SST (Slice/Service Type)** and optional **SD (Slice Differentiator)**. Default values are `internet`, `1`, `000001`. **Include IMS session** adds the separate IMS service; **Provision IMS in PyHSS** requests a separate database target, deferred to Chapter 9.

Leave **Offline dry run · no network connection** checked. **Preview** displays the masked proposal without SSH and without reading an existing subscriber. **Push…** remains unavailable without the live preview. **Copy OAI uicc block** is an explicit secret-bearing clipboard export, cleared after 30 seconds by the app; clipboard managers may retain copies. The inspected `corenet/builders.py::build_oai_uicc()` exports legacy top-level `dnn`, `nssai_sst` and `nssai_sd`, with no `pdu_sessions` list or authentication AMF. Do not feed that clipboard block unchanged to this pinned OAI. Use the file generator in section 8.6. **uicc0** is OAI's configuration section for one software subscription, not a physical-card reader.

![Figure 8-24: Core subscriber inputs](images/screens/ch08-simstudio-10-core-network.png)

*Figure 8-24: Fill identity and service inputs, and keep the demo offline.*

![Figure 8-25: Core preview controls](images/screens/ch08-simstudio-10-core-network-bottom.png)

*Figure 8-25: Preview, Push and the secret-bearing OAI clipboard export have different effects.*

![Figure 8-26: Offline preview](images/screens/ch08-simstudio-qa-core-offline-preview.png)

*Figure 8-26: An offline masked preview is not a read of the deployed database.*

14. **Batch:** **Load CSV** reads a **CSV (Comma-Separated Values)** file whose rows match physical ICCIDs. Preserve leading zeros as text. **Prepare current card** queues only the connected matching row; **Verify ADM…** still requires an explicit known format and one attempt. Use normal review/apply and check verification before advancing. **Skip row** is a deliberate recorded decision; **Export results** writes the results without keys. **Push last verified card…** has its own live preview/confirmation. Optional credential columns or vendor files are private; use vault references where possible. Duplicate ICCIDs are rejected. There is no workflow that automatically verifies ADM on every insertion.

![Figure 8-27: Batch preparation](images/screens/ch08-simstudio-11-batch.png)

*Figure 8-27: Match the connected card to its row before preparing a plan.*

![Figure 8-28: Batch results](images/screens/ch08-simstudio-11-batch-bottom.png)

*Figure 8-28: Export verified/skipped results separately from private credential inputs.*

![Figure 8-29: Loaded synthetic batch](images/screens/ch08-simstudio-qa-batch-loaded.png)

*Figure 8-29: A batch loaded with synthetic cards.*

15. **Vault:** the large switch enables/disables encrypted storage. First enable asks for a new passphrase and confirmation; re-enabling retained storage asks for the existing one. **Unlock**, **Lock**, **Change passphrase**, **Export encrypted backup** and **Import encrypted backup** affect vault state, not the card. **Add entry**, **Edit selected…**, **Show selected…**, **Delete selected** and **Import vendor file** manage credentials. Showing/editing an existing entry requires reauthentication. Keep the passphrase separate from exported ciphertext. **Ciphertext** is encrypted stored data.

The default idle lock is five minutes; zero disables it. Turning Off locks and retains the encrypted file. **Turn off and delete vault file…** is a separate confirmed deletion, without a promise to erase SSD or backup copies. Real vendor imports still need owner validation. Never upload vendor output or decrypted entries to an agent. Changing a vault entry does not update a card or core record.

![Figure 8-30: Vault controls](images/screens/ch08-simstudio-12-vault.png)

*Figure 8-30: Optional encrypted storage is separate from card programming.*

![Figure 8-31: Vault entry operations](images/screens/ch08-simstudio-12-vault-bottom.png)

*Figure 8-31: Entry actions and encrypted backup controls require their own review.*

![Figure 8-32: Locked vault](images/screens/ch08-simstudio-qa-vault-locked.png)

*Figure 8-32: A locked vault cannot fill secrets.*

![Figure 8-33: Unlocked synthetic vault](images/screens/ch08-simstudio-qa-vault-unlocked.png)

*Figure 8-33: Unlocked entries remain masked in the ordinary table.*

![Figure 8-34: Disabled retained vault](images/screens/ch08-simstudio-qa-vault-off-retained.png)

*Figure 8-34: Off can retain identical encrypted storage; it is different from deletion.*

16. **Expert:** **Refresh file tree** refreshes the public file view; **Decoded**, **Raw hex** and **Access** select the displayed interpretation. **APDU (Application Protocol Data Unit)** is a card command/response unit. **Send read-only APDU** sends one command in the restricted mode; an arbitrary read can still require access permission. The log filter, **Copy log** and **Export log…** operate on masked logs, which may still contain public identifiers.

**Unlock unrestricted…** requires typing `I UNDERSTAND` and enables potentially modifying/blocking commands for the current session. **Lock mode** restores the restriction; changing cards also locks it. The engine's public snapshot cannot undo arbitrary vendor commands. There is no reason to unlock unrestricted mode for the normal book workflow. **Launch pySim-shell…** releases the GUI connection to a configured external terminal; **Reconnect** restores Studio access afterwards. It is disabled for fake cards. External pySim is outside Studio's review/masking/snapshot protections.

![Figure 8-35: Expert file view](images/screens/ch08-simstudio-13-expert.png)

*Figure 8-35: Read the public tree and access information before considering any direct command.*

![Figure 8-36: Expert console and logs](images/screens/ch08-simstudio-13-expert-bottom.png)

*Figure 8-36: The ordinary restricted console and external-shell controls.*

![Figure 8-37: Unrestricted warning](images/screens/ch08-simstudio-qa-expert-unrestricted.png)

*Figure 8-37: The unrestricted-mode warning on a simulated card.*

![Figure 8-38: Unrestricted console](images/screens/ch08-simstudio-qa-expert-unrestricted-bottom.png)

*Figure 8-38: Direct commands can bypass the normal planner. Lock the mode when finished.*

17. **Settings:** set System/Light/Dark theme, default MCC/MNC, SPN, IMS domain and pySim-shell path; choose **Save settings**. These change future forms, not the inserted card or core. **Open snapshot folder** opens the public capture directory. **About netLabs!UG SIM Studio**, also available from the sidebar, shows the version, pySim credit and bundled font licences. There is no Studio login password to change; change the vault passphrase through Vault and secure the workstation account normally.

![Figure 8-39: Settings](images/screens/ch08-simstudio-14-settings.png)

*Figure 8-39: Defaults are conveniences, not writes to a subscription.*

![Figure 8-40: Settings actions](images/screens/ch08-simstudio-14-settings-bottom.png)

*Figure 8-40: Save settings and snapshot-folder access in the lower view.*

![Figure 8-41: About](images/screens/ch08-simstudio-qa-dialog-about.png)

*Figure 8-41: Record the application version when reporting a problem.*

**Check.** In fake mode, change only SPN, review the old/new value, explicitly verify the documented fake credential once, apply, and read again. Require a verified result, the expected reread SPN, a pre-write snapshot and an unchanged physical world. Keep Core network offline throughout. **Simulated:** this proves rehearsal. **Conducted:** before transferring the workflow to a physical card, complete the owner's hardware-validation checklist with the transmitter stopped. **OTA:** the same physical-card checklist applies before antenna use. Neither physical route has been validated by these GUI screenshots.

**If it goes wrong.** Disabled control → read the capability explanation. Partial apply → retain the snapshot/result, reread and identify the writes that succeeded; do not repeat the entire plan blindly. Unknown retry count → stop and obtain vendor information before credential use. Fake core push offered → check Offline dry run and the real target selection. A saved vault or successful fake write does not establish a physical-card result.

> **With an AI agent.** Give the agent the Studio README, user guide, hardware checklist and your simulated card plan. Permit code inspection and fake tests with isolated app data and no network targets.
>
> ```text
> Audit the fake-card read/queue/review/apply/read-back sequence. Keep Core
> network offline. Do not open vendor files, unlock a real vault, access PC/SC,
> send SSH, verify a real credential or start RF. Explain partial writes and
> show the synthetic result and snapshot path. Do not call a fake result
> physical-card validation.
> ```
>
> The human owns the real-card identity, credential/attempt decision and read-back acceptance.

## 8.5 Programme the test PLMN with the kit script, then read back

**What we are doing.** Review and, only with a human owning the card, run `sim/program-test-plmn.py`. This is an alternative to Studio's coordinated Network plan, not an additional mandatory write after it. It changes public identity/selection/location files. It does not install authentication keys.

**Why.** Fault H4 cost an administrative attempt because the vendor's ASCII representation was handled incorrectly. Fault H5 was a missing directory whose creation the card forbade. Neither is solved by retrying the whole script. We also need to avoid the false assumption that changing an IMSI changes K/OPc or EF_AD.

**Before you start.** Keep section 8.3's inventory, a secure vendor credential record and a known ADM representation. Verify the card class and permitted operations. For default `001/01`, EF_AD must already say two MNC digits or have a separately reviewed Identity change. The target physical card must already contain the K/OPc intended for the core, or undergo a separate supported key plan. If two cards have different vendor keys, the shared `$SIM_K/$SIM_OPC` defaults cannot represent them simultaneously. Preserve those keys and use private per-card input handling; do not claim Chapter 3's shared-key fixture matches them.

**Steps.**

1. **Simulated:** use Studio fake mode, or inspect the script's dry run; a dry run itself opens no reader. **Conducted:** stop the radio and remove the physical card from the shielded phone before reader work. **OTA:** stop the radio and remove the card before the same work. The programming commands do not change with duplex or band; only subsequent phone/radio tests do.

2. The input schema comes from `secrets.example/sim-example.env`, but its historical identity and placeholder ADM are not safe copy/paste inputs. This is a simple assignment file read with `shlex`, not a shell script. There is no `export`, variable expansion or `source`. Build a private SIM1 input using the current lab values and a human-entered credential:

```bash
# on your workstation, private human terminal; no terminal recording or shell tracing
source ~/lab.env
python3 - <<'PY'
import getpass, json, os, pathlib, re, shlex
mode = input('Documented ADM mode (hex, ascii, ascii-upper): ').strip()
if mode not in ('hex', 'ascii', 'ascii-upper'):
    raise SystemExit('STOP: obtain the documented ADM format')
adm = getpass.getpass('Known ADM, entered once: ')
if mode == 'hex':
    valid = re.fullmatch(r'[0-9a-fA-F]{16}', adm)
else:
    valid = len(adm) == 8 and adm.isascii() and not any(c.isspace() for c in adm)
if not valid:
    raise SystemExit('STOP: credential representation does not match the documented mode')
fields = [('IMSI', os.environ['SIM1_IMSI']), ('MCC', os.environ['MCC']),
          ('MNC', os.environ['MNC']), ('SPN', os.environ['NETWORK_NAME']),
          ('ADM_MODE', mode), ('ADM', adm)]
p = pathlib.Path.home() / 'ch08-card1' / 'program.env'
fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, 'w') as f:
    f.write('\n'.join(k + '=' + shlex.quote(v) for k, v in fields) + '\n')
print('PASS: private programming input created; no card opened')
PY
```

You should see the format prompt, a hidden credential prompt and:

```text
PASS: private programming input created; no card opened
```

For SIM2 repeat in `ch08-card2` using `$SIM2_IMSI`, not a second copy of SIM1. `IMSI`, `MCC`, `MNC`, `SPN`, `ADM_MODE`, `ADM` are the script's file keys, not extra exported lab variables. K, OPc and authentication AMF are absent because this script never writes them. Never append a credential on the command line to save typing.

3. Inspect the dry run privately:

```bash
# on your workstation
cd "$PYSIM_DIR"
.venv/bin/python "$KIT/sim/program-test-plmn.py" \
  "$HOME/ch08-card1/program.env" --dry-run
```

You should see a masked `<ADM verify>` line and card-shell commands. For the default PLMN, the first selector update contains:

```text
select MF/ADF.USIM/EF.HPLMNwAcT
update_binary 00f110c8c0
```

That literal is the encoded public `001/01` fixture, not an instruction to replace another selected PLMN. `00f110` is the three-byte PLMN: the MNC's missing third digit is the filler nibble `f`. `c8c0` is the two-byte technology mask. The script applies the same five bytes to OPLMNwAcT and PLMNwAcT.

4. Read every change in the real script. Its input loop ignores blank/comment lines, splits once at `=`, and uses `shlex.split(v)[0]`. Use one properly quoted value per assignment. It does not perform comprehensive schema validation; review the dry-run plan rather than treating parsing as proof.

`imsi_ef(i)` packs decimal IMSI digits. The first byte is the encoded length. The next byte combines the first digit with an odd/even marker; later bytes hold swapped digit nibbles with `f` padding where required. `plmn(mcc, mnc)` pads a two-digit MNC with `F` and rearranges its digits into the three-byte PLMN encoding. These are encodings, not encryption.

The credential branches are real source lines:

```python
if env.get("ADM_MODE", "hex") == "ascii-upper":
    lines.append("apdu --expect-sw 9000 0020000A08" + env["ADM"].upper().encode().hex().upper())
elif env.get("ADM_MODE") == "ascii":
    lines.append(f"verify_adm {env['ADM']}")
else:
    lines.append(f"verify_adm --pin-is-hex {env['ADM']}")
```

`0020000A08` is the kit's raw card authentication command header/reference/length for the documented card case; the credential bytes follow it. `--expect-sw 9000` requires the successful **status word**, the card's two-byte response status. It is not a universal administrative reference for every card. `.upper()` changes ASCII characters before encoding; upper-casing a hex printout alone would not do that. The historical note describes pySim lower-casing the ASCII ADM; the current `do_verify_adm()` also parses the argument through `is_hexstr_or_decimal`. Therefore reproduce only the vendor-confirmed branch, not a general claim that all current pySim ASCII inputs are lower-cased.

After ADM, the script selects EF.IMSI and writes the packed identity. It loops through the three selector files and writes only their first five bytes. Its comment says “first record only”; these `update_binary` commands update the leading bytes, not an entire rebuilt list. Later preferred entries survive. The loop's `n` variable is unused. It does not touch EHPLMN, FPLMN, EF_AD, UST, ISIM or SUCI configuration.

The location-state lines are:

```python
lines += ["select MF/ADF.USIM/EF.LOCI", f"update_binary ffffffff{P}fffeff01",
          "select MF/ADF.USIM/EF.PSLOCI", f"update_binary ffffffffffffff{P}fffeff01",
          "select MF/ADF.USIM/EF.EPSLOCI", f"update_binary 0bf6ffffffffffffffffffff{P}fffe01",
          "select MF/ADF.USIM/EF.SPN",
          'update_binary_decoded \'{"rfu": 0, "hide_in_oplmn": false, "show_in_hplmn": false, "spn": "%s"}\'' % env.get("SPN", "TEST")]
```

`P` inserts the selected PLMN. The filler bytes clear old stored identity/location state; the final update-status values mark it not updated. The source and card notes identify this reset as clearing old rejection/location context. It does not register the phone and does not clear the separate forbidden list. **RFU (Reserved for Future Use)** is set to zero in the SPN object; both display booleans are false and the SPN comes from the input. This string interpolation is not a general-purpose safe JSON builder: keep SPN free of quotes/control characters, or use the reviewed GUI planner. `$NETWORK_NAME`'s public default meets that constraint.

The dry-run branch prints the plan with credential commands replaced by `<ADM verify>` and exits before invoking pySim. The write branch creates a temporary `.pysh` command file, runs the current venv Python with `pySim-shell.py -p 0 --noprompt --script`, captures output, filters certain lines, then calls `shred -u` on the temporary file. **Shred** attempts overwriting before deletion; it is not guaranteed secure erasure on modern storage. The code does not propagate `r.returncode` as its own exit code and does not print captured stderr. Its output filter is not a complete secret-sanitiser. A zero process exit or quiet terminal is consequently insufficient evidence of success.

5. Only after the owner has checked the target, credential, remaining attempts and exact dry-run changes, run one write in the private terminal:

```bash
# on your workstation; HUMAN CARD WRITE, once, after review
cd "$PYSIM_DIR"
.venv/bin/python "$KIT/sim/program-test-plmn.py" \
  "$HOME/ch08-card1/program.env"
set -o noclobber
.venv/bin/python pySim-shell.py -p 0 --noprompt \
  --script "$KIT/sim/read-all.pysh" > "$HOME/ch08-card1/after.txt" 2>&1
```

You should see: card-specific programming output followed by no terminal output from the redirected read. The exact success output depends on the card. Inspect `after.txt` locally and compare the public fields to the intended plan. The temporary generated script can expose credentials through error output; do not paste the raw terminal transcript into chat.

**Check.** Require all of: the same physical ICCID before/after; `$SIM1_IMSI`; EF_AD MNC length two for the defaults; `$NETWORK_NAME`; each first selector entry `00f110c8c0`; the intended “not updated” location state; and no unexplained failed command or unrelated-file change. Confirm separately that K/OPc were retained or changed by the chosen supported route. A public-file reread cannot prove those secrets. Use a verified AKA result or authenticated AUTS check, then section 8.6's software test and later physical attach. Keep the original before/after records private.

**If it goes wrong.** ADM rejected → stop immediately and review documented bytes/reference/format. Missing file → stop and adjust the plan for that card; do not repeatedly rerun the full script. Correct IMSI but wrong home PLMN → inspect EF_AD and selector lists. A failure halfway through → assume partial writes, reread, and restore only reviewed supported public fields. Neither the script nor a saved public snapshot can unbrick a blocked card.

> **With an AI agent.** Give it the script and example schema with all identifiers/credentials removed. Permit static review and a synthetic dry run, not card access.
>
> ```text
> Explain program-test-plmn.py line by line. Identify every file it writes,
> every file it leaves alone, ADM representation risks, partial-write behaviour
> and exit-status limitations. Use synthetic inputs only. Do not read program.env,
> connect PC/SC, authenticate or write a real card. Show the proposed public
> changes; the human will compare the private read-back.
> ```

## 8.6 Match the core, then prove each card's subscriber with a software SIM

**What we are doing.** Compare the card's intended identity/authentication/service inputs to the existing Chapter 3 subscription, then run that identity through OAI rfsim before touching a phone. A **PDU (Protocol Data Unit) session** associates the UE with a packet service. An **APN (Access Point Name)** is the handset setting corresponding here to the requested DNN. Registration can succeed while the packet-session request fails.

**Why.** This separates provisioning errors from handset policy and radio hardware. A wrong OPc, slice or DNN is easier to inspect when both UE and core logs are available. Physical-card SQN freshness remains a separate test. It does not prove the physical card matches the software file. The prior physical AKA/read-back gate supplies that independent evidence.

In `openair3/NAS/NR_UE/nr_nas_msg.c::derive_ue_keys()` at lines 622–651, the function derives the response from K/OPc and received challenge bytes; it does not reproduce the physical card's stored freshness window. The nearby comment about synchronising “NAS SQN” at line 382 concerns the NAS message counter, not the USIM AKA freshness counter. Therefore do not claim that a software twin passing registration proves the card's SQN is usable. Practise a stale-SQN local challenge with Studio's fake AKA screen, and require authenticated AUTS or a physical-card/phone authentication trace for the real state.

**Before you start.** Chapters 3, 4 and 7 pass. Stop the physical phone using the identity being simulated. Reserve `$RFSIM_GNB_ID/$RFSIM_NR_CELL_ID` and the test window; check for attached UEs and obtain the human's agreement before joining the live AMF. Use one simulated identity at a time. A separate gNB identity does not isolate the shared core from disruptive subscriber writes. **GUAMI (Globally Unique AMF Identifier)** identifies an AMF network-function instance; **5G-GUTI (5G Globally Unique Temporary UE Identity)** is the temporary identity it gives the UE. Keep the cell PLMN first in the Chapter 3 GUAMI list. Our fault O11 was repeated registration after the first GUAMI belonged to another PLMN.

**Steps.**

1. Confirm the existing records with Chapter 3's non-secret check:

```bash
# on the core server
source ~/lab.env
python3 "$KIT/book/tools/ch03-check-subscribers.py"
```

You should see:

```text
PASS: SIM1 identity, security structure, slice, two DNNs and N5 PCC
PASS: SIM2 identity, security structure, slice, two DNNs and N5 PCC
PASS: SIM3 identity, security structure, slice, two DNNs and N5 PCC
NOT TESTED: SIM key equality, radio attach, user traffic or IMS registration
```

**N5** is the IMS application-to-policy interface; **PCC (Policy and Charging Control)** rules describe authorised traffic treatment. The checker verifies their stored structure, not a call. That last output line matters. Privately compare the intended K/OPc with the stored values, or use the following equality-only query for SIM1. It sends the comparison inputs over standard input to the database container and prints no credentials:

```bash
# on the core server; private human terminal
python3 - <<'PY'
import json, os, subprocess
expected = {k: os.environ[v] for k, v in
            [('imsi','SIM1_IMSI'), ('k','SIM_K'), ('opc','SIM_OPC'), ('amf','SIM_AMF')]}
script = 'const e=' + json.dumps(expected) + ''';
const s=db.subscribers.findOne({imsi:e.imsi});
const same=(a,b)=>String(a).toLowerCase()===String(b).toLowerCase();
if(!s || !same(s.security.k,e.k) || !same(s.security.opc,e.opc) ||
   !same(s.security.amf,e.amf) || s.security.op) {
  print("STOP: authentication inputs differ"); quit(1);
}
print("PASS: intended software authentication inputs match SIM1 core record");
'''
subprocess.run(['kubectl','-n','open5gs','exec','-i','deploy/open5gs-mongodb',
                '-c','mongodb','--','mongosh','--quiet','open5gs'],
               input=script, text=True, check=True)
PY
```

You should see:

```text
PASS: intended software authentication inputs match SIM1 core record
```

Repeat with `SIM2_IMSI` and a SIM2 label for SIM2. This compares the intended software inputs, not unreadable card key files. Do not run a full `security` dump to make the check easier to share.

2. If records are genuinely absent in a fresh core, use section 3.7's generated private subscriber file and its command:

```bash
# on the core server; FIRST PROVISIONING ONLY, after reviewing the private file
python3 "$KIT/cloud/subscribers/provision.py" \
  "$KIT/secrets/subscribers.json" --no-ims
```

You should see the provisioner's `open5gs: ... ok` lines for the lab identities, followed by the Chapter 3 gate. This is a documented conditional branch, not a command to repeat after every phone failure. Its real key operations are `db.subscribers.replaceOne(..., {upsert:true})` and `sqn: Long.fromNumber(0)`. **Upsert** inserts or updates a matching record; here replacement also discards omitted fields. `--no-ims` skips the PyHSS subprocess; with `ims: true` it still creates the Open5GS IMS DNN and media policy. The script hard-codes session names `internet` and `ims`; changing only `$DNN_INTERNET` in lab.env does not change that implementation. For the book defaults the names agree. For another DNN, review the provisioner integration before any write.

3. Studio offers a reviewed SSH update route for existing subscribers. **SSH (Secure Shell)** is the encrypted remote command channel. Keep the fake demo offline. To prepare a separate real-use target, close Studio and use a different application-data directory. The following adds a target using lab variables and no site-specific aliases; it contacts no core:

```bash
# on your workstation; prepare only, before opening a real session
source ~/lab.env
: "${SIM_STUDIO_DIR:=$HOME/netlabs-sim-studio}"
export SIM_STUDIO_DIR
export NETLABS_SIM_STUDIO_HOME="$HOME/.local/share/netlabs-sim-studio"
cd "$SIM_STUDIO_DIR"
PYTHONPATH=src .venv/bin/python - <<'PY'
import os
from netlabs_sim_studio.corenet.targets import Target, load_targets, save_targets
items = load_targets()
if 'book-core' in items:
    raise SystemExit('STOP: book-core exists; review it instead of overwriting')
items['book-core'] = Target(name='book-core',
    host=os.environ['LAB_USER'] + '@' + os.environ['CORE_NODE_IP'],
    remote_command=('kubectl','-n','open5gs','exec','-i',
                    'deploy/open5gs-mongodb','-c','mongodb','--',
                    'mongosh','--quiet','open5gs'))
save_targets(items)
print('PASS: book-core target saved locally; no SSH sent')
PY
```

You should see:

```text
PASS: book-core target saved locally; no SSH sent
```

`core-targets.json` lives in the selected app-data directory. The built-in target templates describe another site and context; never select them blindly. `load_targets()` retains existing targets; the new `book-core` uses the Chapter 2 SSH user/core address and that user's already configured `kubectl`. The app builds `ssh -T -o BatchMode=yes -o ConnectTimeout=10` and quotes the remote argument list; subscriber data travels on standard input, not in SSH arguments. The reader must already have checked the server's host key and key-only login in Chapter 2. Do not disable host-key checking.

For a physical owner-led GUI session, remove `--fake` from section 8.4's launch command while keeping this real-use app directory. Connect/read the intended card, open **Core network**, select **book-core**, fill the checked identity/keys and `$DNN_INTERNET/$SST/$SD`. Leave **Include IMS session** on for the Chapter 3 subscription and **Provision IMS in PyHSS** off until Chapter 9. Preview offline first. After the human approves the target and quiet window, uncheck Offline dry run and choose **Preview** to read the deployed record. Inspect managed field differences, then **Push…**, explicitly confirming target and identity. Input/target/card changes invalidate the preview.

The `corenet/push.py::_mongo_script()` excludes existing `security.sqn` from `$set` and uses `$setOnInsert` for a new record's SQN. It rechecks freshness of managed fields. This differs materially from the kit replacement script. Do not call it transactionally safe across Open5GS and PyHSS; PyHSS multi-record operations can partially succeed.

> **Not verified in our lab:** Confirm the configured core target and verify the subscriber records after the first operator-led push from a physical card.

4. **Simulated:** prepare a software twin of SIM1 using the new helper. It imports Chapter 6's adapter, substitutes lab addressing/identity and reserved simulator IDs, validates against `nr_bandtable[]`, preserves the reference waveform, uses the list-form simulator block and writes a private UICC/session file. It checks that the occupied UL/DL grids fit the selected band, refuses an existing destination and starts nothing:

```bash
# on the RAN host
source ~/lab.env
umask 077
PYTHONDONTWRITEBYTECODE=1 python3 "$KIT/book/tools/ch08-prepare.py" \
  --sim 1 --gnb "$GNB_CONF" "$HOME/ch08-sim1"
```

You should see `PASS: SIM1 rfsim files prepared; no modem started`, then a `CHECK:` line with the selected grid. For a complete n78 TDD reference, the exact alternative is:

```bash
# on the RAN host; alternate simulation, not a second simultaneous cell
PYTHONDONTWRITEBYTECODE=1 python3 "$KIT/book/tools/ch08-prepare.py" \
  --sim 1 --gnb "$OAI_DIR/targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band78.fr1.106PRB.usrpb210.conf" \
  "$HOME/ch08-n78-sim1"
```

You should see:

```text
PASS: SIM1 rfsim files prepared; no modem started
CHECK: band n78 TDD; -r 106 --numerology 1 --band 78 -C 3619200000 --CO 0 --ssb 516
REQUIRED: compare UE flags with the gNB command-line-parameters log before starting the UE
```

For FR2 n257, use `--gnb "$OAI_DIR/ci-scripts/conf_files/gnb.sa.band257.u3.66prb.rfsim.conf"` and a new `ch08-n257-sim1` destination. The source-checked helper output is `-r 66 --numerology 3 --band 257 -C 27975360000 --CO 0 --ssb 48`. It corrects the CI reference's RU `bands = [261]` to `[257]`, agreeing with both serving-cell fields. The helper accepts complete reviewed FDD/TDD references, including other FR1 bands, and refuses a one-direction SDL/SUL standalone exercise or mixed SSB/carrier spacing requiring a separately reviewed UE command.

5. Inspect the private generated configuration without pasting it into a shared transcript. Its structure is the following shell-expandable example, which shows the exact OAI `uicc0` fields:

```bash
# on the RAN host; explanatory equivalent, writes a NEW private example only
umask 077
set -o noclobber
cat > "$HOME/ch08-sim1/uicc-example.conf" <<EOF_UICC
uicc0 = {
  imsi = "$SIM1_IMSI";
  key = "$SIM_K";
  opc = "$SIM_OPC";
  amf = "$SIM_AMF";
  pdu_sessions = ({ id = 1; type = "IPv4"; dnn = "$DNN_INTERNET";
                   nssai_sst = $SST; nssai_sd = 0x$SD; });
};
EOF_UICC
```

You should see: no terminal output and a new mode-600 example. The helper's actual `ue.conf` also includes the simulator's address/port block. `id = 1` identifies this PDU session; `type = "IPv4"` requests Internet Protocol version 4; the explicit list ensures the UE requests data after registering. OAI warns `no PDU sessions to request configured` if no sessions exist. The SD is hex here; in the database it is the string `000001`. Do not infer equivalence merely from removing leading zeros in a text editor.

6. Review `gnb-command.sh` and `ue-command.sh`. The helper derives frequency/SSB flags from the selected configuration rather than copying historical n1 flags. In outline its arithmetic is `centre = point_A + 6 × PRB × SCS` and `SSB_start = (SSB_reference − 120 × SCS − point_A) / SCS`. **PRB (Physical Resource Block)** is a group of 12 subcarriers; **SCS (Subcarrier Spacing)** is their separation. **Numerology** indexes SCS as `15 × 2^mu` kHz. The helper requires equal UL/DL grids and equal SSB/carrier spacing for this derivation. **SSB (Synchronisation Signal Block)** carries initial synchronisation/broadcast information. Point A is the reference frequency of the common resource grid.

Our historical n1 tuple uses SSB start 192. Section 5.8.6's raster-compliant n1 tuple uses 202. A **raster** is a permitted frequency grid. Neither value should override the selected file by habit. The actual gNB line `Command line parameters for OAI UE: ...` is the authority. For n1 FDD the uplink offset is negative; n78 TDD uses `--CO 0` and the complete Chapter 6 TDD slot/PRACH configuration. **PRACH (Physical Random Access Channel)** carries the initial access preamble. Do not change only `--band` to switch duplex.

7. Start the simulated gNB after the agreed live-core check, in its own terminal:

```bash
# on the RAN host; HUMAN starts this simulator test
bash "$HOME/ch08-sim1/gnb-command.sh"
```

You should see no ordinary terminal output: the foreground process writes its private `gnb.log`. In another terminal inspect only public markers:

```bash
# on the RAN host
rg -o 'Received NGSetupResponse|Command line parameters for OAI UE:.*' \
  "$HOME/ch08-sim1/gnb.log"
```

You should see `Received NGSetupResponse` and the UE parameter line. Compare all generated UE flags with that line before proceeding. The gNB explicitly uses `--rfsim '--rfsimulator.[0].serveraddr' server`; OAI reads `rfsimulator` as a list, and inherited group-form configuration otherwise caused a client/server deadlock. Samples travel over **TCP (Transmission Control Protocol)** port 4043. This run uses no SDR selection flags.

Then start the software UE:

```bash
# on the RAN host; second human-controlled terminal
bash "$HOME/ch08-sim1/ue-command.sh"
```

You should see no normal terminal output; the private UE log is `ue.log`. The scripts change to their own writable directory, required because the UE writes `nrL1_UE_stats-0.log`. They pass `--loader.shlibpath "$OAI_BUILD"` to locate OAI plug-ins there independently of that working directory; `common/utils/load_module_shlib.h` defines the `loader.shlibpath` option. Raw UE startup logs can contain IMSI, K, OPc and derived session keys. Keep the directory private and share only allowlisted observations. Apply section 8.12's registration/session gates and Chapter 7's `oaitun_ue1` address/packet gate. **TUN** is a virtual layer-3 network interface. With the simulator on this same RAN host:

```bash
# on the RAN host; after session establishment
ip -4 address show dev oaitun_ue1
ping -I oaitun_ue1 -c 4 "$INTERNET_GW"
```

You should see an address in `$INTERNET_POOL` and replies from `$INTERNET_GW`. Do not invent a fixed assigned address, latency or loss count. Stop the UE with Ctrl+C in its foreground terminal, then the gNB with Ctrl+C in its terminal. Confirm both processes ended using `pgrep -a -x nr-uesoftmodem` and `pgrep -a -x nr-softmodem`; success is no listed process for this isolated test. Never use global kill commands against a host shared with a live cell.

8. Repeat SIM2 with `--sim 2` and a fresh `ch08-sim2` directory. Run no simultaneous clone of an inserted physical SIM. **Conducted:** the subsequent equivalent is the physical phone in section 8.10; software flags disappear and the checked subscriber remains. **OTA:** section 8.11 uses the same card/core/service inputs with authorised antennas. Both physical modes require the human's radio permission. They cannot be inferred from the simulated result.

**Check.** For each SIM require intended authentication-input equality, the independent card-side evidence, simulated RRC connection, AMF registration, PDU acceptance, assigned internet-pool address and gateway packets. RRC manages the radio connection. A wrong OPc causes authentication failure; an out-of-date SQN can cause authenticated resynchronisation; a wrong slice/DNN causes registration/session selection failures. A passing shared-input comparison alone proves none of the card's internal state.

**If it goes wrong.** Authentication mismatch → stop at the private card/core check. Sync failure → validate AUTS before changing state. Registration but no session → check the `pdu_sessions` list and DNN/slice. Both simulators wait → force the gNB server and use the indexed list flag. Failed ping after PDU accept → follow Chapter 7's user-plane routing checks. Do not factory-reset a phone to repair a software reproduction.

> **With an AI agent.** Supply the helper, Chapter 6 adapter, public band/service plan and sanitised gate output. Permit file preparation and source review; the human owns core writes and process starts.
>
> ```text
> Prepare SIM1/SIM2 RF-simulator twins from my reviewed gNB configuration.
> Do not print UICC files or UE startup logs, contact MongoDB/SSH, start modems
> or access hardware. Show derived public flags, reserved test IDs, permissions
> and a diff of public configuration fields. Require the actual gNB parameter
> line, registration, PDU and packet gates before declaring a subscriber ready.
> ```

## 8.7 Match the handset and radio to any selected NR band

**What we are doing.** Match `$NR_BAND` to the exact phone variant's supported **NR SA band list**, and then to the radio, antenna/filter chain, channel plan and local authority. FR1 is NR's lower-frequency range, including newer allocations through 7.125 GHz. FR2 contains the millimetre-wave examples here; **mmWave** means millimetre-wave radio. **SDL (Supplementary Downlink)** supplies only downlink and **SUL (Supplementary Uplink)** only uplink in their band rows. They require an appropriate supported combination, not an independent two-way cell.

**Why.** The relevant intersection is `authorised band ∩ OAI implementation/configuration ∩ radio reach ∩ phone SA support ∩ usable RF chain`. A band in OAI's table is not a phone capability, and matching a tuning range is not an end-to-end modem validation. A regional model name alone is insufficient.

**Before you start.** Use section 5.3.5's complete Table 5-1 and sections 5.8.5–5.8.9's planner. The in-tree `common/utils/nr/nr_common.c::nr_bandtable[]` is the authority for this OAI pin's UL/DL edges and rasters. It is not a catalogue of certified phones or national spectrum rights. The band and power you transmit at must be authorised for your site by your national regulator; get that in writing first.

**Steps.**

1. Start with the selected variable, not a copied n1/n78 assumption:

```bash
# on the RAN host; source inspection only
source ~/lab.env
python3 "$KIT/book/tools/ch05-bands.py" band "$NR_BAND"
```

You should see the selected band, duplex and source-derived ranges/raster/SSB information. With the default n1, UL is 1920–1980 MHz and DL is 2110–2170 MHz. The n28 low-band FDD example uses UL 703–748 MHz and DL 758–803 MHz; it needs a matching low-band RF chain, not a frequency-offset copied from n1. n41/n77/n78 are TDD examples. Sections 6.14 and 7.3 explain why a whole TDD configuration, PRACH table and zero offset replace the paired-FDD arrangement.

2. Record the phone's full model/region code, modem/software version and supported **SA** bands from vendor specifications and available engineering menus. Look specifically for the selected band as SA, supported channel bandwidth/SCS and enabled regional policy. A menu's “NR available”, signal icon, chipset frequency range or NSA combination is not an SA band list. Retain the source/version privately. If the menu does not expose an SA list, use the exact variant's vendor documentation or a controlled known-compatible reference test; do not invent a diagnostic code.

For our n1 FDD cell, require n1 SA explicitly. Many market variants enable n78 SA while listing n1 only for NSA or limiting it through carrier policy. Treat that as a compatibility question to verify for the particular model, not a universal statement about a brand. The TDD n78 simulation is a useful software check but does not prove that a phone implements n78 SA.

3. Cover the rest of the plan with the same method. FR1 includes paired FDD, unpaired TDD, SDL and SUL. The shared/unlicensed examples n46, n48, n96 and n102 need both band support and the applicable access/coexistence regime. **NR-U** means NR in unlicensed spectrum; **CBRS (Citizens Broadband Radio Service)** is a shared-access framework associated with n48 in one jurisdiction. n46's 5 GHz operation is not ordinary Wi-Fi, and a phone with a 6 GHz Wi-Fi radio does not thereby support n96/n102 NR. Chapter 5 explains their ranges and caveats. Neither “unlicensed” nor “shared” makes every power/channel/site legal or proves this OAI build implements all access procedures.

FR2 requires an mmWave-capable regional phone variant and a working beam-aware radio chain. The FR2 bands considered here are n257–n262. This pin's band table contains n257, n258, n260 and n261, with separate raster rows; it does not contain n259 or n262. Do not add invented rows or claim they run on this version. Data at 120 kHz SCS and SSB at 120/240 kHz belong to the appropriate FR2 reference configuration, not arbitrary phone toggles. Few variants have the required mmWave hardware; regional variants carrying the same product-family name differ.

> **Not verified in our lab:** Check n259 and n262 in your release of TS 38.101-2 and confirm SA support in the vendor documentation for your exact handset variant and firmware.

OAI provides `targets/PROJECTS/GENERIC-NR-5GC/CONF/gnb.sa.band257.u3.32prb.usrpx410.conf` for an X410-based configuration and `ci-scripts/conf_files/gnb.sa.band257.u3.66prb.rfsim.conf` for simulation. An X410-labelled configuration does not make an unconverted X410 a 28 GHz transmitter. Section 6.15 covers up/down-converters, phased arrays and `doc/analog_beamforming.md`; the latter records partial split-mode support. We never ran physical FR2. The n257 rfsim RRCSetup evidence requires no mmWave hardware and is useful precisely because it is a software test.

The NTN examples n254/n255/n256 are **NTN (Non-Terrestrial Network)** satellite-related bands/configurations. OAI includes NTN rfsim references; their presence does not establish satellite service or ordinary phone support. Section 5.3.5 owns the complete band list, so keep the same source/version rather than reproducing a conflicting table here.

Table 8-3: Physical tuning reach, using Chapter 6 Table 6-15's classes. Reach is necessary, not proof of OAI driver, timing, bandwidth or phone compatibility.

| Radio class | Reach to compare with both edges of the reader's channel | Consequence for bands |
|---|---|---|
| bladeRF 2.0 | 47 MHz–6 GHz | Can tune n1/n28 and n41/n77/n78, n46/n48; cannot cover the full 6 GHz n96/n102 ranges or FR2. |
| USRP B2xx | 70 MHz–6 GHz | Same example band reach; 6 GHz ceiling excludes the full higher FR1 ranges and all direct FR2. |
| USRP X410 | To 7.2 GHz | Covers these FR1 frequency ranges, subject to the full waveform/backend checks; FR2 needs conversion or another radio. |
| LimeSDR class in Chapter 6 | To 3.8 GHz | n1/n28/n41/n48/n78 within tuning reach; only the lower part of n77; no n46, 6 GHz NR or direct FR2. The Chapter 6 OAI backend migration prerequisite still applies. |
| Dedicated 7.2x O-RU | Vendor's supported bands and RF ports | Select an actual band-capable Category A unit and follow section 6.16's timing/fronthaul procedure. An arbitrary O-RU is not wideband coverage of all NR. |
| FR2 converter/dedicated radio | Explicit mmWave range and beam system | Match the exact n257/n258/n260/n261 configuration and handset. None of the lower-frequency SDRs reaches these bands directly. |

4. **Simulated:** select the complete reviewed OAI reference, as in section 8.6, to test the chosen band without radiating. **Conducted:** use a shield/coupling/calibration system rated for that band; an FR1 shield fixture is not automatically an FR2 fixture. **OTA:** use the authorised surveyed channel and matching phone/radio hardware. For FDD, validate both paired frequencies. For TDD, validate switching/timing and the whole slot pattern; our failed n78 bladeRF trial is not a successful TDD phone result.

**Check.** Keep a written match between `$NR_BAND`, source band row, full cell tuple, exact phone SA-band evidence and physical radio/chain reach. Where the vendor evidence is absent, the honest result is “phone compatibility unconfirmed”, not “SIM broken”.

**If it goes wrong.** Sees other 5G but not this cell → compare SA/NSA and regional bands first. Downlink visible but no access → inspect uplink reach and selection policy. FR2 reference works in rfsim but hardware does not tune → identify the missing conversion/beam chain. An SDL/SUL-only row cannot supply the standalone two-way procedure used here.

> **With an AI agent.** Give it the band variable, source table, public cell plan and the exact variant's retained vendor specification.
>
> ```text
> Match this NR_BAND to the handset's explicit SA list and both radio-frequency
> paths. Distinguish FDD, TDD, SDL/SUL, shared/unlicensed and FR2 constraints.
> Report absent evidence and pin-specific missing bands. Inspect sources only;
> do not change frequencies, gains, phone policy or start a transmitter.
> ```

## 8.8 Review the gNB re-establishment fallback and rebuild only if needed

**What we are doing.** Check `ran/oai/patches/gnb-reestablishment-fallback.patch`, which changes `openair2/RRC/NR/rrc_gNB.c::rrc_handle_RRCReestablishmentRequest()`. **Re-establishment** attempts to recover an existing RRC connection after failure; fresh **RRC setup** builds a new connection. A **DRB (Data Radio Bearer)** carries user data. A **CellGroupConfig** describes radio bearer/cell-group configuration encoded for the UE.

**Why.** Fault R15 occurred after a phone released a PDU session and later requested re-establishment. The gNB asserted `Could not encode CellGroup` in `encode_cellgroup_config()`, taking the cell down. The patch is a service-interrupting workaround: fall back to fresh setup rather than reconstruct those bearers through the failing path. It is not a lossless recovery implementation.

**Before you start.** Chapter 4's pinned source, build and patch workflow applies. [Appendix A](appendix-a-patch-series.md) lists this patch in both the tracked snapshot and the baseline mail patch. Do not layer it twice. Inspect any local source diff before applying or building; stop the test radio and preserve other work.

**Steps.**

1. Inspect the exact patch and current source:

```bash
# on the RAN host; read only
source ~/lab.env
cat "$KIT/ran/oai/patches/gnb-reestablishment-fallback.patch"
sed -n '1499,1582p' "$OAI_DIR/openair2/RRC/NR/rrc_gNB.c"
sed -n '1690,1705p' "$OAI_DIR/openair2/RRC/NR/rrc_gNB.c"
sed -n '616,623p' "$OAI_DIR/openair2/LAYER2/NR_MAC_gNB/mac_rrc_dl_handler.c"
```

You should see the recognised-request handler, its fallback label and the encoder assertion. In the patched source, the lines are 1499 for the function, 1568 for `gNB_RRC_UE_t *UE`, 1570–1575 for the insertion and 1690–1704 for the fallback. The patch hunk starts at old line 1567; line numbers can shift, so find the function and exact anchor. The patch itself is:

```diff
@@ -1567,6 +1567,13 @@ static void rrc_handle_RRCReestablishmentRequest(gNB_RRC_INST *rrc,
   }
   gNB_RRC_UE_t *UE = &ue_context_p->ue_context;
 
+  /* Local change: always fall back to RRC setup. Re-establishing DRBs after the UE
+   * released one PDU session (e.g. its IMS session) asserts in encode_cellgroup_config()
+   * ("Could not encode CellGroup") and takes the whole gNB down. */
+  LOG_W(NR_RRC, "UE %d: re-establishment disabled, falling back to RRC setup\n", UE->rrc_ue_id);
+  ngap_cause = NGAP_CAUSE_RADIO_NETWORK_RELEASE_DUE_TO_NGRAN_GENERATED_REASON;
+  goto fallback_rrc_setup;
+
   if (!UE->as_security_active) {
```

The three comment lines explain the recorded trigger, not a general fix to the encoder. `LOG_W` emits the warning at warning level with the internal UE ID. The cause assignment selects a radio-network release generated by the access network. `goto` transfers to the existing setup fallback. The final blank line is formatting. The code below the insertion, including the security-active and bearer-recovery branches, is bypassed for requests reaching this anchor.

“Always” needs that scope: invalid identifiers, absent timing information and missing contexts already have earlier fallbacks or returns. The insertion requires a found context and is not a guarantee that every malformed request produces setup. At the fallback, OAI generates a 39-bit random identity, requests release of the old core UE context if present, creates a new context, activates **SRB1 (Signalling Radio Bearer 1)**, adds the serving cell and calls `rrc_gNB_generate_RRCSetup()`.

The separate encoder at `openair2/LAYER2/NR_MAC_gNB/mac_rrc_dl_handler.c:616` calls `uper_encode_to_new_buffer()` and line 620 asserts `encoded > 0` with the exact error `Could not encode CellGroup`. **ASN.1 (Abstract Syntax Notation One)** describes the protocol structure; **UPER (Unaligned Packed Encoding Rules)** encodes it. The workaround avoids the problematic recovery path; it does not remove that assertion or prove all possible CellGroup encodings are now valid.

2. Apply only when absent. This script checks both directions and refuses unexplained context rather than forcing a patch:

```bash
# on the RAN host; reviewed source mutation only, with the test cell stopped
if git -C "$OAI_DIR" apply --reverse --check \
    "$KIT/ran/oai/patches/gnb-reestablishment-fallback.patch"; then
  printf '%s\n' 'PASS: fallback patch already present; no application needed'
elif git -C "$OAI_DIR" apply --check \
    "$KIT/ran/oai/patches/gnb-reestablishment-fallback.patch"; then
  git -C "$OAI_DIR" apply "$KIT/ran/oai/patches/gnb-reestablishment-fallback.patch"
  printf '%s\n' 'PASS: fallback patch applied; review diff before building'
else
  printf '%s\n' 'STOP: patch state differs; inspect source and inventory'
  false
fi
git -C "$OAI_DIR" diff -- openair2/RRC/NR/rrc_gNB.c
```

You should see one of the stated PASS messages, or STOP. Git can also print diagnostics from the unsuccessful direction check. An empty `git diff` is possible when the baseline already committed the patch; use the reverse check and source text, not only a working-tree diff. Do not reset the tree to make the patch apply.

3. Build the existing Chapter 4 target after review:

```bash
# on the RAN host; offline source build, no radio start
cmake --build "$OAI_BUILD" --target nr-softmodem -j "$BUILD_JOBS"
strings "$OAI_BUILD/nr-softmodem" | \
  rg -F 're-establishment disabled, falling back to RRC setup'
```

You should see a successful build exit and the fallback format string in the binary. The exact progress transcript depends on the build generator. This proves the selected binary contains the code, not that a launcher using another packaged binary has been updated. For a portable installation, use Chapter 4's build/package/deployment route and inspect the actual `$OAI_BUILD` executed by Chapter 6.

4. **Simulated:** this request is representable. `NR_UE/rrc_UE.c::nr_rrc_ue_prepare_RRCReestablishmentRequest()` at lines 1933–1937 builds it; `nr_rrc_prepare_msg3_payload()` selects that payload for `RRC_CONNECTION_REESTABLISHMENT`. `nr_rrc_initiate_rrcReestablishment()` around 3258 starts recovery timers, and `nr_rrc_process_rrcsetup()` around 2155 handles setup as the answer. A controlled channel impairment can therefore be used to seek the branch while retaining gNB and UE state. Chapter 4's channel-model tools and OAI's `channel_simulation.md` describe changing model noise/path loss. There is no verified one-flag command here that guarantees this request. Killing/restarting the UE usually makes a new setup request; restarting the gNB discards the context this branch needs.

The runtime gate for a future rfsim impairment test is the actual re-establishment request, then the fallback warning, fresh setup and recovered PDU traffic. Static source capability is not a completed test.

**Conducted:** once the shield fixture is validated, repeat a human-controlled phone reconnect and look for the same warning if the phone sends that request. **OTA:** the recorded handset run contains the warning and subsequent setup, but do not force repeated site outages simply to produce it. FDD n1 versus TDD n78 changes the channel/timing procedure, not the RRC insertion. A 7.2x O-RU uses the same higher-layer logic; keep its synchronisation healthy while investigating RRC.

**Check.** Static gate: reverse-apply check, exact source insertion and rebuilt binary string. Observed runtime evidence from the stored lab log includes:

```text
[NR_RRC] UE 1: re-establishment disabled, falling back to RRC setup
```

A new runtime acceptance must also show fresh `RRC_CONNECTED reached`, registration/session recovery and continuing traffic without process death. Absence of a crash during a run with no re-establishment request is not branch coverage.

**If it goes wrong.** Patch already present → do not reapply. Warning absent → check the selected binary and whether a request reached the known-context branch. Another CellGroup assertion → preserve its stack/context; do not assume this narrow workaround covers it. Recovery interrupts service → expected cost of fresh setup; never present it as seamless handover.

> **With an AI agent.** Give the agent Appendix A, the patch and its two source excerpts, the current gNB build and the §8.8 runtime gate. Allow an isolated worktree diff or build after human review. Keep process and hardware control with the operator.
>
> ```text
> Review the fallback insertion line by line against rrc_handle_RRCReestablishmentRequest
> and encode_cellgroup_config. Distinguish earlier returns, known-context fallback
> and the unmodified assertion. Check whether my binary contains the warning.
> Do not apply twice, reset source, start modems or induce live outages. Show
> patch-state evidence and mark the unexercised rfsim trigger honestly.
> ```

## 8.9 Prepare the phone's settings without treating a menu as proof

**What we are doing.** Select the test SIM for data, request the intended standalone radio mode and create a fresh APN for the test PLMN. Prepare voice controls for Chapter 9. **VoLTE (Voice over LTE)** and **VoNR (Voice over NR)** are packet voice services on those radio systems; toggling them does not deploy IMS.

**Why.** Our Xiaomi sent no PRACH on a real-operator PLMN for which its configuration did not permit this lab behaviour. With test PLMN `001/01`, it attached without `DF.5GS`. This is evidence of a phone policy problem before authentication, not evidence that the absent directory broke AKA. APNs are stored per MCC/MNC: the internet APN from a different SIM/network was not the test SIM's data configuration. The Pixel later made IMS calls while its internet request failed, showing why voice and data require separate gates.

**Before you start.** Card/public-file/AKA checks and its software-twin session pass. The phone's exact variant passes section 8.7. Keep the software clone stopped before inserting its physical card. Power down for insertion where the device instructions require it. Do not change a live personal SIM or erase its APNs.

**Steps.**

1. **Simulated:** use section 8.6's explicit DNN/slice list; a fake Studio card cannot be inserted into a real phone. **Conducted:** place the phone in the validated shield fixture and use section 8.10's settings. **OTA:** use section 8.11's authorised cell. To prepare settings before either physical run, keep the cell stopped. Actual airplane-mode release or SIM insertion can make the phone scan/transmit, so the human chooses the physical test mode before enabling service.

2. On the Xiaomi example, open the mobile-network/SIM settings. Set the test SIM as the default for mobile data and calls, then enable mobile data. Reopen the settings and check that both choices show the test subscription. If using two SIMs, verify the displayed subscription. Where the firmware exposes the diagnostic menu, open the dialler and enter `*#*#4636#*#*`. In **Phone information**, select the test SIM's instance and set **Set Preferred Network Type** to **NR only**. Reopen that instance to confirm the value. This requests NR without an LTE anchor. Our Xiaomi reset the setting after reboot, so check it every time.

3. Use the matching path for your other test device. The exact wording varies by Android version and regional firmware.

   - **Samsung:** In **SIM manager**, select the test SIM for mobile data and calls where the device supports calls. In **Mobile networks**, choose the available 5G option for that subscription and enable an SA option if the firmware exposes one. Reopen both views to confirm the selected SIM and radio preference.
   - **Pixel:** Open **Network & Internet → SIMs → test subscription**, select it for mobile data and check the available preferred-network or SA controls. If the dialler exposes `*#*#4636#*#*`, open **Phone information** for the test SIM and check which network preference is actually selected. Select **NR only** if that option is offered for the lab test. If the diagnostic menu is absent, record that and use the supported preference in the SIM settings. A 5G preference can still allow NSA. Use section 8.12 to check attachment to the lab's SA cell.

4. In the test SIM settings from step 2 (Xiaomi) or step 3 (Samsung or Pixel), open **Access Point Names** (also labelled **APNs**). Use the add control to create a new entry. Set **Name** to `$NETWORK_NAME`, **APN** to `$DNN_INTERNET` (`internet`), **MCC** to `$MCC` (`001`), **MNC** to `$MNC` (`01`), **APN type** to `default,supl`, and **APN protocol** to **IPv4**. **SUPL (Secure User Plane Location)** is the location-service APN-type label used in the recorded phone recipe. Leave username, password and proxy unset unless your separately planned service requires them. Choose **Save** through the menu, return to the test SIM's APN list, then select the new entry and check that its selection indicator is on. On each handset, reopen the saved entry and verify `internet`, `001`/`01` with leading zeroes, `default,supl` and **IPv4**. The exact wording varies by Android version.

The Pixel's source-recorded error was exactly:

```text
DNN Not Supported OR Not Subscribed in the Slice
```

Its IMS working did not prove the internet DNN was requested correctly. Fix the APN for `001/01`, then inspect the requested DNN and session outcome. Do not respond by enabling another slice indiscriminately.

5. Reopen the test subscription's settings and enable the available **VoLTE**, **VoNR** and **video calling** controls for Chapter 9. The exact wording varies by Android version. Check that the test SIM is still selected for calls and data. In the recorded Xiaomi case, an outgoing call failed immediately without network signalling until the default calls SIM and provisioning controls agreed. On that firmware, check the test SIM's **VoLTE provisioned** state under **Phone information**, as in step 2. The recorded Xiaomi procedure used `*#*#86583#*#*` for the carrier-check toggle when switches were hidden. This action is firmware-specific. Record the resulting provisioning state and which controls were available. Use section 9.10 to verify IMS registration.

**Check.** Privately confirm the test subscription is selected for data/calls, its APN is saved and selected with `internet`/IPv4 for `001/01`, and the intended radio preference remains after reopening the menu. In simulated mode, the equivalent gate is the explicit UICC PDU list and passing session. In conducted/OTA modes, section 8.12 must still prove registration and traffic.

**If it goes wrong.** APN disappears → check the selected SIM and MCC/MNC ownership. NR-only disappears → reapply after reboot on the recorded Xiaomi firmware. No PRACH → investigate band/SA/carrier policy and the broadcast cell, not K. A call switch is absent → verify firmware support before trying undocumented codes. Voice service remains Chapter 9's separate acceptance.

> **With an AI agent.** Give it sanitised photographs, the exact model/firmware and the public PLMN/APN plan. The human operates the handset.
>
> ```text
> Compare my visible test-SIM settings with MCC/MNC 001/01, internet IPv4,
> data/calls selection and explicit SA-band evidence. Distinguish missing menus
> from failed registration. Do not guess engineering codes, read phone identifiers
> or change settings remotely. Show the fields I must check and the next log gate.
> ```

## 8.10 Conducted phone test: calculate both directions before coupling

**What we are doing.** Replace the external antenna path with shield-box coupling. **dBm** expresses absolute power relative to one milliwatt; **dB** expresses a power ratio/loss. A **50-ohm** cable/termination matches the nominal RF impedance. **RSRP (Reference Signal Received Power)** measures received reference-signal strength; **SNR (Signal-to-Noise Ratio)** measures signal relative to noise.

**Why.** Phones have no accessible lab RF connector. Connecting a gNB transmitter directly to a receiver can damage it. The shield box isolates the phone from outdoor networks while coupling the intended signal, but leakage through seams, feedthroughs and power/data cables remains radiation and remains subject to local rules.

**Before you start.** **Simulated:** complete section 8.6 first. **Conducted:** obtain measured radio output at the actual gain/backoff, attenuator power ratings, receiver operating/damage limits, cable/filter/coupler losses and enclosure isolation at the chosen band. **OTA:** if the box or band-specific coupling is unavailable, the alternative is the authorised procedure in section 8.11, not an uncalculated direct connection. No conducted gain or shield-box run is recorded.

![Figure 8-42: Shield-box power paths](images/diagrams/ch08-phone-shield.svg)

*Figure 8-42: Separate downlink/uplink budgets include cable and coupling losses. An enclosure does not make an unknown power level safe.*

**Steps.**

1. Write the symbolic budgets first:

```text
Phone DL input = gNB TX output − fixed attenuation − cable/filter loss − coupling loss
GNB UL input   = phone TX output − coupling loss − cable/filter loss − fixed attenuation
Leakage level  = relevant internal radiation level − measured enclosure isolation
```

Include every splitter, duplexer and termination path. **Coupling loss** is the measured loss between the internal fixture and phone antenna in its actual position. It depends on band, orientation and the phone's active antenna/beam. A constant borrowed from another phone is not a measurement. For the uplink use the maximum credible phone transmit power for the actual class/band/configuration, not a user-accessible “gain” slider.

2. The following numbers are arithmetic examples only, not measured outputs or recommended settings. If a measured gNB output were `0 dBm`, fixed attenuation `40 dB`, cable/filter loss `3 dB`, and measured coupling loss `25 dB`, then `0 − 40 − 3 − 25 = −68 dBm` at the phone. If the bounded phone output were `23 dBm` with the same losses, the reverse path would be `23 − 25 − 3 − 40 = −45 dBm` at the gNB receiver. Neither result is accepted until compared with the device's documented working and damage limits, allowing measurement uncertainty. This does not assert every phone's maximum is 23 dBm or either receiver's safe limit.

3. For FDD, use the Chapter 5 paired DL/UL frequencies and a fixture/filter arrangement that protects the gNB receiver from its own continuous transmitter. Our n1 frequencies differ by `$UL_OFFSET_HZ`; an n28 or n66 duplexer has different passbands. For TDD n78/n41/n77, the same carrier alternates direction, so any switching/combining arrangement must support the configured slot timing and isolation. Chapter 6 owns the RF-chain procedure. FR2 needs a characterised mmWave coupling/chamber/beam arrangement; a convenient FR1 box cannot be presumed suitable.

4. Start with the maximum reviewed external attenuation. Set `$CABLED_TX_ATT` and `$CABLED_RX_GAIN` only after the measured budget, leaving the deliberate empty defaults as stop guards. The book variables `$CABLED_UE_TX_GAIN/$CABLED_UE_RX_GAIN` apply to software UE SDRs, not phones. There is no equivalent phone command to copy. With a Chapter 6 SDR launcher already configured for the selected hardware, the human starts:

```bash
# on the RAN host; HUMAN, only with the reviewed and closed shield fixture
source ~/lab.env
5g-up --tx-att "${CABLED_TX_ATT:?complete the conducted budget}" \
  --rxgain "${CABLED_RX_GAIN:?complete receiver calibration}" \
  --backoff "$TX_BACKOFF_DB"
```

You should see the Chapter 6 startup/AMF gates. They do not prove enclosure isolation or phone access. Lower attenuation in reviewed small steps only while monitoring measured input, RSRP/SNR and receiver saturation, and remain well below documented damage limits in both directions. Record each setting and outcome. Do not search gains blindly while the phone transmits.

For a 7.2x O-RU, substitute section 6.16's vendor-rated RF ports/output control and fhi_72 launch. Its possible output power requires its own attenuator rating and calculation; `--tx-att` is not a universal O-RU power control. PTP/S-plane health and fronthaul C/U-plane delivery remain prerequisites.

**Check.** Require the signed-off bidirectional budget, measured leakage/isolation, no overload, and section 8.12's RRC/registration/PDU/browser gates with the lid closed. The claim is confined to this fixture, orientation, band and settings. We have not passed this physical gate in our sources.

**If it goes wrong.** Strong downlink but no uplink → inspect the reverse coupling/filter/budget and duplex timing. Opening the lid changes attachment → inspect isolation and external-network influence. Saturation despite attenuation → stop and remeasure the whole path. A successful simulator does not validate attenuator ratings.

> **With an AI agent.** Give it public rated limits and measured losses without device serials. Permit arithmetic and drawing review only.
>
> ```text
> Audit my downlink, uplink and leakage budgets, units, uncertainty and receiver
> limits. Check the FDD paired paths or TDD switching arrangement. Do not fill
> missing measurements with guesses, set gains, open radios or start RF.
> Show the arithmetic and list the physical checks the human must sign off.
> ```

## 8.11 Run the authorised over-the-air phone test

**What we are doing.** Use the Chapter 6 cell with the verified physical card and prepared phone. The SIM/core/DNN inputs remain those proven in simulation and, where available, the conducted fixture.

**Why.** This is the path our handset evidence actually covers: OAI on a bladeRF and an FDD n1 phone cell. It proves a concrete handset link in its environment. It does not establish a TDD phone result, universal n1 SA support or a conducted result.

**Before you start.** **Simulated:** both subscribers have passed section 8.6, and their software clones are stopped. **Conducted:** complete section 8.10 if using the shield-box route and retain its separate untested status where not performed. **OTA:** Chapter 5 survey, written site authority, Chapter 6 timing/radio gates, reviewed gains and section 8.9 settings must pass. Check attached UEs before starting/restarting the gNB; ask the human before affecting them. The human controls frequency, power and every transmitter start.

**Steps.**

1. Use the configured Chapter 6 launcher on the RAN host. Its installed `5g-up` comes from `ran/scripts/5g-up.sh`; Chapter 6's local adaptation makes its config/transport/hardware inputs agree with lab.env. Do not launch the historical script unadapted. Its real hardware argument line includes `--RUs.[0].sdr_addrs`, `--RUs.[0].att_tx` and `--RUs.[0].max_rxgain`; it sets digital backoff using `--L1s.[0].tx_amp_backoff_dB`. It also starts captures, checks hardware and can stop an existing modem. This is why it requires a quiet-window decision rather than casual execution.

```bash
# on the RAN host; HUMAN transmitter start after Chapter 6 gates
source ~/lab.env
5g-up --tx-att "$TX_ATT" --rxgain "$RX_GAIN" --backoff "$TX_BACKOFF_DB"
```

You should see the Chapter 6 startup message indicating the AMF connection and the run's log/capture directory. `Frame.Slot` must continue advancing. For a 7.2x O-RU use section 6.16's launch and check PTP/fronthaul health instead of assuming a bladeRF startup proves the same prerequisites.

2. With the physical card inserted and data SIM/APN verified, release airplane mode in the authorised test area. If necessary, toggle airplane mode once after saving APN/radio settings. **Airplane mode** disables the phone's radio connections; turning it off can immediately initiate a new scan/access attempt. Watch section 8.12's gates in order. Start with one phone and one card, then repeat with the second known subscriber. Do not swap identities while a clone or another phone is still registered with them.

3. Keep the cell stable. After repeated RAN restarts, our Xiaomi backed off scanning and went silent. One controlled airplane toggle renewed the attempt. Restarting the gNB again to “wake” it can prolong the problem and discard useful failure state. Wait for the chosen cell to be stable before asking the phone to retry.

**Check.** Require the complete section 8.12 sequence, then a page loaded through mobile data with Wi-Fi disabled. **Wi-Fi** is the separate wireless **LAN (Local Area Network)** path; leaving it on can make a broken mobile-data path appear healthy. Record model/firmware, selected band/duplex, subscription label and observed gates without personal identities or keys.

**If it goes wrong.** No access after restart → confirm stable cell and phone scanning state. Repeated registration → inspect the GUAMI PLMN order before blaming RF. Correct n78 software test but silent n78 phone → recheck its SA support and real TDD hardware/timing. Keep new results distinct from our historical n1 evidence.

> **With an AI agent.** Give it public selected-cell facts and allowlisted markers, not raw captures or UE startup logs.
>
> ```text
> Track the first failed boundary: cell broadcast, PRACH, RRC setup,
> authentication/registration, PDU session, then mobile-data browsing. Do not
> start/restart a modem, change power/frequency, operate the phone or edit core
> state. Show actual gate evidence and keep simulated/conducted/OTA claims separate.
> ```

## 8.12 Read the registration, PDU and browsing gates in order

**What we are doing.** Correlate gNB, core and packet evidence. **N2** carries gNB/core access signalling over **NGAP (NG Application Protocol)** and **SCTP (Stream Control Transmission Protocol)** port 38412. **N3** carries subscriber data between gNB and **UPF (User Plane Function)** using **GTP-U (GPRS Tunnelling Protocol, user plane)** over **UDP (User Datagram Protocol)** port 2152. **GPRS (General Packet Radio Service)** is the historical packet-service name retained in the tunnel protocol. **N4** controls UPF forwarding from the **SMF (Session Management Function)** using **PFCP (Packet Forwarding Control Protocol)**. Those Chapter 3 transport gates still apply.

**Why.** `RRC_CONNECTED reached` proves receipt of radio setup completion, not AKA, a session or Internet access. A PDU establishment acceptance still does not prove DNS, routing or phone APN selection. **DNS (Domain Name System)** resolves page names to network addresses. Keep the proofs separate.

**Before you start.** Have an authorised run and the exact logs/capture path recorded. **Simulated:** use the private `ch08-sim1/gnb.log` and software UE logs. **Conducted:** use the shielded phone run's gNB/core/capture evidence. **OTA:** use its separate Chapter 6 run directory. The observation commands below are the same; only the selected evidence source changes. Do not mix an earlier simulator registration with a current phone browser test.

![Figure 8-43: Registration and packet-session sequence](images/diagrams/ch08-registration-session.svg)

*Figure 8-43: Radio setup, core registration and user data have separate gates. Source log substrings are labelled only where the implementation actually emits them.*

**Steps.**

1. For the simulated run, extract the radio completion substring without copying a whole log:

```bash
# on the RAN host; substitute the explicitly recorded phone-run log for physical modes
rg -o 'Received RRCSetupComplete \(RRC_CONNECTED reached\)' \
  "$HOME/ch08-sim1/gnb.log"
```

You should see:

```text
Received RRCSetupComplete (RRC_CONNECTED reached)
```

This exact string exists in the stored handset capture and in `rrc_gNB.c:2268`, within `rrc_gNB_decode_dcch()`. A **RNTI (Radio Network Temporary Identifier)** identifies the UE on the radio connection; it can change on recovery and is not a permanent subscriber identifier.

2. On the core, examine the current AMF log privately and emit only the required marker:

```bash
# on the core server
kubectl -n open5gs logs deploy/open5gs-amf --since=10m | \
  rg -o 'Registration complete'
```

You should see, for a successful run with that logging enabled:

```text
Registration complete
```

The kit's step-by-step gate names that exact marker. Use your current AMF log as evidence and correlate it privately with the intended subscriber. Never take a line for another attached UE as this phone's gate.

> **Not verified in our lab:** Confirm the registration marker and its log level on the deployed AMF and correlate it privately with the intended subscriber.

3. Inspect PDU establishment and assigned address. The gNB source `rrc_gNB_NGAP.c::rrc_gNB_process_NGAP_PDUSESSION_SETUP_REQ()` logs `UE %d: received PDU Session Resource Setup Request` around line 878. `rrc_gNB_send_NGAP_PDUSESSION_SETUP_RESP()` logs `NGAP_PDUSESSION_SETUP_RESP: sending the message` around 833. A request alone is not acceptance. Require successful response/NAS PDU establishment acceptance and the internet address from the UE or SMF/UPF state. A phone may request `ims` separately; a failed IMS request before Chapter 9 does not automatically mean internet failed.

4. Capture N2 if the launcher did not already supply a classic capture. A **pcap (packet capture)** file stores captured packets. Use a new private observation directory and stop the capture with Ctrl+C after the controlled attempt:

```bash
# on the RAN host; capture only, does not start a modem
source ~/lab.env
umask 077
mkdir -m 700 "$HOME/ch08-observe"
set -o noclobber
sudo dumpcap -q -i "$RAN_CAPTURE_IF" -f 'sctp port 38412' \
  -F pcap -w - > "$HOME/ch08-observe/n2.pcap"
```

You should see no normal terminal output while capturing; after Ctrl+C retain the new file. `dumpcap` is the Wireshark capture utility; `-F pcap` requests the classic format. The launcher records N2/N3 together; either input works after link-header conversion. Capture only what the human authorised and keep packet payloads private.

5. The kit's `tools/n2nas.py` expects little-endian classic **raw IPv4 pcap**, with each packet starting at its IP header. It does not accept Ethernet headers or pcapng. Use the Chapter 7 converter on the new file:

```bash
# on the RAN host, after stopping capture
python3 "$KIT/book/tools/ch07-pcap-raw.py" \
  "$HOME/ch08-observe/n2.pcap" "$HOME/ch08-observe/n2-raw.pcap"
python3 "$KIT/tools/n2nas.py" "$HOME/ch08-observe/n2-raw.pcap" 0 0 | \
  awk '{print $1, $2, $3, $4}'
```

You should see the converter's `PASS: RAW IPv4 output header ready; input unchanged`, then its actual converted packet count. The NAS scanner prints timestamps, direction and message labels when it recognises them. Its source mappings include `RegReq`, `AuthReq`, `AuthResp`, `SecModeCmd`, `SecModeComplete`, `RegAccept`, `RegComplete`, and transport labels followed by `/PDUEstReq` or `/PDUEstAccept`. These are source-defined labels, not a fabricated captured transcript. Argument `0` includes all timestamps; the final `0` suppresses the default raw hex tail. The `awk` projection is an additional safeguard, not a full anonymiser for every possible future parser change.

The scanner walks IPv4 SCTP DATA chunks, looks for `7e 00` NAS message headers, and uses port 38412 to infer direction. It then searches NAS-transport tails for a session-management discriminator and known message type. This is a heuristic scanner, not a complete ASN.1/NGAP/NAS decoder. It does not reassemble all SCTP fragmentation, validate every encoding, decode a full DNN field or diagnose every reject cause. Correlate labels with Wireshark and core state when ambiguous. Do not claim a label alone proves the requested DNN's bytes.

The recorded N2 NAS was readable because **NEA0 (Null 5G NAS Encryption Algorithm)** was selected. That means no NAS ciphering; integrity may still be present. It does not mean no authentication, no radio security or that every later network will remain readable. Encrypted NAS defeats this clear-payload search. Packets can contain identities even with hex output suppressed; keep raw files private.

> **Not verified in our lab:** Retain a labelled NAS trace from your handset run and independently confirm the selected security algorithm and PDU session outcome.

6. Start the supplied temporary page on the core host. It needs no root and starts no radio. **HTTP (Hypertext Transfer Protocol)** is the browser's page-transfer protocol; this local test uses TCP port 8088.

```bash
# on the core server; temporary test service, human-controlled terminal
source ~/lab.env
python3 "$KIT/book/tools/ch08-page.py" --bind "$CORE_NODE_IP" --port 8088
```

You should see, for the default address:

```text
READY: HTTP test page on 10.10.0.11:8088; stop with Ctrl+C
```

The helper's `ThreadingHTTPServer((str(args.bind), args.port), Page)` listens only on the selected address. `Cache-Control: no-store` requests that the browser not cache the page; each response carries a fresh UTC timestamp. **UTC (Coordinated Universal Time)** is the common reference time. Its log suppresses client addresses and arbitrary request strings. Keep the temporary service on the lab network under Chapter 2's firewall policy; do not open it publicly. If host policy blocks the port, review the specific lab-subnet access rule with the human rather than disabling the firewall.

Turn Wi-Fi off and check that mobile data is on for the test SIM. Open the phone's browser and enter `http://10.10.0.11:8088/` for the default lab, substituting the actual `$CORE_NODE_IP` from lab.env if changed. A **browser** retrieves and displays web pages. Open **Testbed mobile-data check**, use **Reload** and check that **Fresh response generated at** shows a new UTC timestamp. The server should print a corresponding request line:

```text
PASS: GET / served; correlate this request with the phone reload
```

Corroborate that request with the phone's internet PDU session and new N3 traffic. Stop the page with Ctrl+C after both phones have been checked; the helper prints `Stopped HTTP test page`. This proves mobile packet-data browsing to the core host. External Internet reachability additionally requires Chapter 3's N6/routing/DNS gates and a fresh request to a human-approved external page; the local page does not claim that result. **N6** is the UPF's interface towards the data network.

**Check.** All four gates belong to the same attempt: gNB RRC completion; AMF Registration complete; internet PDU establishment plus assigned address; and fresh phone browsing over mobile data. In simulation replace the final phone check with the tunnel-address/gateway packet gate. In conducted and OTA modes require the physical phone/browser gate. Repeat for both physical cards and preserve mode/band/duplex labels.

**If it goes wrong.** RRC only → inspect authentication and core registration. Registration only → inspect DNN/slice and session request. Session only → inspect Chapter 3 N3/N4/routing/DNS. No parser output → verify classic raw-IP input, SCTP port, ciphering and scanner limits before deciding there was no NAS. None of these observations justifies publishing a credential-bearing capture.

> **With an AI agent.** Give it parser sources and allowlisted labels only. Keep real packet files, UE startup logs and private subscriber correlations local.
>
> ```text
> Explain the first failed gate using my sanitised RRC marker, NAS labels and
> session/address outcome. Distinguish parser absence from protocol absence,
> and NEA0 readability from integrity/authentication. Do not print packet hex,
> read raw credentials, start capture/transmitters or alter the core. Show the
> evidence supporting each accepted boundary and mark what remains unproved.
> ```

## 8.13 Diagnose the first failed boundary and preserve the evidence

**What we are doing.** Use the fault register's handset/core/radio symptoms without treating every failure as a SIM-key problem. A **gate** is the observation required before moving to the next boundary.

**Why.** A phone that sent no PRACH has not tested K. A registered Pixel with the wrong data DNN needs an APN correction. A gNB crash needs source/binary evidence, not repeated administrative attempts. Preserve the first failure before a retry changes state.

**Before you start.** Label the evidence **simulated**, **conducted**, or **OTA**, in that order in comparisons. Retain band/duplex and source versions. Use fresh observations for each retry and keep raw evidence private. FDD/TDD share the higher-layer fault sequence, but a TDD timing problem is not excluded by our FDD n1 success. For 7.2x also check S-plane lock, C/U-plane delivery and CPU/NIC health through section 6.16 before changing subscriber state.

**Steps.** Find the earliest missing gate in Table 8-4, apply only its reviewed fix, and repeat that gate. Do not proceed to voice merely because a phone displays “5G”.

Table 8-4: Source-backed faults and the next discriminating check.

| Symptom | Source-backed cause or limit | Fix / next gate |
|---|---|---|
| No PRACH on a real-operator identity | H1: Xiaomi carrier-configuration gating in the recorded setup | Use the isolated test `001/01` identity consistently; check exact SA band and broadcast cell. It is not a reason to impersonate another operator. |
| Silent after repeated outages | H6: phone scanning backoff | Stabilise the cell, then one human airplane toggle; observe a new access attempt. |
| Registration repeats, then service drops | O11: first GUAMI PLMN differed from the cell | Follow Chapter 3's cell-PLMN-first correction and controlled restart; do not change the card K. |
| Attached but no internet data | H3 / Pixel note: APN belongs to another MCC/MNC or unsupported DNN requested | Create/select internet IPv4 under the test subscription; check the actual PDU outcome. |
| One ADM attempt rejected | H4: wrong credential representation | Stop, verify vendor format/reference privately; no automatic retry. |
| No DF.5GS, creation rejected | H5: card application security and missing files | Leave unsupported UST services off; use supported null-scheme behaviour or a suitable different card. No repeated CREATE FILE. |
| `Could not encode CellGroup` on reconnect | R15: failing bearer reconstruction | Section 8.8 source/binary/fallback gates; preserve other assertion context if it differs. |
| `Invalid HARQ PID -1` floods the gNB log | Msg3 PHR loop in the source fault history | Stop the affected test and use Chapter 12's `gnb-msg3-phr-loop.patch` procedure. Do not reinterpret this as a data-APN rejection. |
| Authenticated AUTS but no successful AKA yet | Correct candidate algorithm/key agreement with SQN freshness mismatch, only if MAC-S verified | Follow authenticated resynchronisation; keep counters and do not reset K. |
| Simulator registration succeeds, phone remains silent | Simulation excludes phone policy and RF | Check SA regional bands, selected data SIM, scan state, signal and duplex timing before card writes. |

**HARQ (Hybrid Automatic Repeat Request)** manages radio retransmissions; **Msg3** is the third random-access message; **PHR (Power Headroom Report)** reports transmit-power margin. The Msg3 parser-loop patch belongs to Chapter 12, not this chapter's RRC insertion. No duplicate patch application is prescribed here.

**Check.** Accept a repair only when the failed boundary passes and all later gates are repeated for the same subscriber/mode. Store a new result; do not edit an earlier failure into a success. For conducted work retain the explicit untested flag until a real calibrated run exists.

**If it goes wrong.** More retries without new evidence → stop and review the earliest boundary. A rejected credential or unexpected counter → stop card operations. A source fix present but not observed → verify which binary/host actually runs. No software-only result can establish enclosure safety or regulatory permission.

> **With an AI agent.** Give it Table 8-4, the cited fault notes after sanitising, and only the minimum gate excerpt. Ask for a bounded diagnosis, not permission to repair everything.
>
> ```text
> Identify the earliest failed gate from this sanitised attempt. Separate card
> identity, AKA freshness, handset policy, RRC recovery and packet routing.
> Propose one discriminating read-only check and explain what result would
> change the diagnosis. Do not retry ADM/PIN, reset SQN, restart services or
> change RF. Preserve the original result and show uncertainty explicitly.
> ```

## 8.14 Chapter gates, terms and hand-off

The summary checklist is an evidence index, not a replacement for the checks:

- [ ] Public card inventory saved privately; correct physical card, IMSI and MNC length confirmed.
- [ ] Documented credentials/representations retained securely; no guessed attempt or unexplained counter change.
- [ ] Studio fake workflow rehearsed; every physical GUI action still subject to owner-led hardware acceptance.
- [ ] CLI or GUI public-file plan reviewed and read back; no assumption that identity programming wrote K/OPc.
- [ ] Card-side AKA agreement independently checked; any AUTS-based proof includes MAC-S validation.
- [ ] Core identity, authentication inputs, cell-first GUAMI, slice and internet/IMS DNNs agree without routine SQN replacement.
- [ ] SIM1 and SIM2 software twins each registered, established an internet session and passed packets; clones stopped before phones.
- [ ] Exact regional handset SA support matches the selected band and the complete radio chain.
- [ ] Fallback source/binary state verified; runtime claim distinguishes observed phone evidence from the unexercised simulator trigger.
- [ ] Conducted budgets/calibration/leakage reviewed if used; no unperformed cabled run claimed.
- [ ] Physical phone RRC, AMF registration, internet PDU/address and fresh mobile-data browsing passed in the recorded physical mode.
- [ ] Test processes/captures/page service stopped deliberately; raw evidence and credential files remain private.

### 8.14.1 Terms introduced in this chapter

- SIM — familiar subscriber-card term; distinguish it from the UICC and its applications.
- UICC; USIM; ISIM — secure card platform; mobile subscription application; IMS identity application.
- gNB; UE; RAN; core; OAI — base station; subscriber device; radio access network; subscriber/service network functions; radio software implementation.
- RF; SDR; OTA; conducted; shield box — radio signal; programmable radio hardware; external antenna transmission; protected cable/coupled path; screened phone enclosure.
- FDD; TDD; downlink; uplink — frequency-separated duplex; time-separated duplex; towards UE; towards gNB.
- Gain; attenuation; backoff; dB; dBm; 50 ohms — signal increase; loss; digital amplitude reduction; ratio unit; absolute power unit; nominal RF impedance.
- 7.2x O-RU; O-RAN; functional split — open-fronthaul radio; open RAN architecture; processing division between components.
- PTP; DPDK; C/U/S/M; fronthaul — precision timing; fast packet processing; control/user/synchronisation/management planes; distributed-unit/radio link.
- PLMN; MCC; MNC; IMSI; MSIN — network identity; country code; network code; permanent mobile subscriber identity; subscriber-number suffix.
- ICCID; MSISDN — physical-card inventory identity; subscriber dialling number.
- SUPI; SUCI; null scheme; ME — permanent 5G identity; concealed representation; unprotected identity scheme; equipment outside the UICC.
- NR; SA; NSA; LTE — 5G radio; standalone attachment; LTE-anchored attachment; earlier radio system.
- MF; ADF; DF; EF — master directory; application root; directory; data file.
- Byte; nibble; hexadecimal; decoded; raw — eight bits; four bits; base-16 notation; interpreted fields; stored bytes.
- SPN; HPLMN; OPLMN; FPLMN; EHPLMN; AcT — displayed provider name; home, operator-preferred, forbidden and equivalent-home networks; access technology.
- UTRAN; E-UTRAN; NG-RAN; GSM — legacy, evolved and next-generation access networks; older mobile radio system.
- UST; IST; EST; 5GS — USIM, ISIM and enabled service tables; 5G System.
- IMS; IP; IMPI; IMPU; P-CSCF — multimedia subsystem; packet protocol; private/public multimedia identities; first IMS signalling proxy.
- K/Ki; OP; OPc; Milenage; AES; XOR — long-term key; operator parameter; derived per-key parameter; authentication family; block cipher; exclusive-OR operation.
- Authentication AMF; network-function AMF — two-byte authentication field; access/mobility core function.
- SQN; replay; ADM; PIN; PUK; UPIN — freshness counter; reused old message; administrator credential; user credential; unblock credential; universal PIN.
- 5G-AKA; AUSF; UDM; serving/home network; NAS — authentication/key agreement; authentication function; subscriber-data function; requesting/owning networks; UE/core signalling.
- RAND; AUTN; RES/RES*; XRES*/HXRES* — challenge; network-authentication token; response/5G response; expected/hashed expected response.
- CK; IK; AK; MAC-A; integrity; ciphering — cipher/integrity/anonymity keys; network-authentication code; modification protection; confidentiality transformation.
- K_AUSF; K_SEAF; K_AMF — authentication, serving-anchor and access/mobility keys in the 5G hierarchy.
- AUTS; MAC-S; AK* — resynchronisation token; its authentication code; its anonymity key.
- TUAK; COMP128; XOR authentication — alternative authentication families/contexts, not interchangeable Milenage settings.
- OS; 5G — operating system; fifth-generation mobile networking.
- pySim; PC/SC; pcscd; pyscard; venv; wheel — card tooling; smart-card interface; host service; Python binding; isolated Python environment; installable package archive.
- CCID; USB; ASCII; RFU; status word — common reader interface; peripheral bus; character encoding; reserved field; card-response status.
- GUI; fake card; vault; snapshot; ciphertext — graphical interface; memory-only card; encrypted credential store; public-state capture; encrypted stored data.
- JSON; HTML; CSV; APDU — structured text; page markup; tabular text; card command/response unit.
- Access class; routing indicator; clipboard — access-policy class; identity-routing field; shared copy/paste storage.
- PDU session; APN; DNN; slice; S-NSSAI; SST; SD — packet service association; phone service setting; core service name; service context; slice identifier; service type; differentiator.
- N5; PCC; LAN — application-to-policy interface; policy/charging rules; local-area network.
- GUAMI; 5G-GUTI; SSH; upsert; PyHSS — AMF identity; temporary UE identity; encrypted remote channel; insert/update operation; IMS subscriber server.
- PRB; SCS; numerology; point A; SSB; raster; PRACH — resource block; subcarrier spacing; spacing index; grid reference; sync/broadcast block; frequency grid; random-access channel.
- TUN; FR1; FR2; mmWave; SDL; SUL — virtual IP interface; lower/higher NR ranges; millimetre-wave; supplementary downlink/uplink.
- NR-U; CBRS; NTN; beam management — unlicensed NR; shared-access framework; non-terrestrial networking; selecting/tracking directional radio beams.
- RRC; DRB; SRB1; CellGroupConfig; re-establishment; setup — connection control; data bearer; signalling bearer; radio configuration structure; connection recovery; fresh connection creation.
- ASN.1; UPER — protocol data notation; packed binary encoding rules.
- VoLTE; VoNR; SUPL; airplane mode; Wi-Fi — packet voice on LTE/NR; location-service APN label; radio-disable mode; separate wireless LAN connectivity.
- N2; N3; N4; N6 — access signalling; radio/user-plane tunnel; UPF control; data-network interface.
- NGAP; SCTP; UPF; GTP-U; GPRS; UDP; SMF; PFCP — access protocol; signalling transport; packet forwarding function; user tunnel; historical packet-service name; datagram transport; session function; forwarding-control protocol.
- DNS; pcap; NEA0; HTTP; UTC; browser — name resolution; capture format; null NAS cipher; page protocol; common reference time; page client.
- ViNR; SMS — video over NR; short-message service.
- RNTI; HARQ; Msg3; PHR; gate — temporary radio identity; retransmission control; third access message; transmit-power-margin report; required acceptance observation.

### 8.14.2 Sources and verification limits

Kit operator tools and schemas include [card inventory](../sim/read-all.pysh), [test PLMN programming](../sim/program-test-plmn.py), `secrets.example/sim-example.env`, [subscriber provisioning](../cloud/subscribers/provision.py), [NAS labels](../tools/n2nas.py) and the [RAN launcher](../ran/scripts/5g-up.sh).


pySim references include its README, dependency and setup files, `pySim/ts_31_102.py`, `ts_31_103.py`, `ts_51_011.py`, `utils.py` and `pySim-shell.py`. NetLabs!UG SIM Studio references include its README, user guide, hardware, release and Linux set-up guides, card profiles, core target and push code, and Milenage and AKA modules. See also 3GPP TS 33.501 for 5G-AKA.

OAI references include the re-establishment patch in [Appendix A](appendix-a-patch-series.md), `rrc_gNB.c`, `mac_rrc_dl_handler.c`, `NR_UE/rrc_UE.c`, `nr_bandtable[]`, the FR1 and FR2 configurations, simulator and channel documentation, `doc/analog_beamforming.md` and `doc/ORAN_FHI7.2_Tutorial.md`.

### 8.14.3 Where we go next

[Chapter 9 — IMS, VoNR, ViNR and SMS](09-ims-vonr-vinr-and-sms.md) adds the multimedia services. **ViNR (Video over NR)** carries video calling; **SMS (Short Message Service)** supplies short messages. Carry forward two distinct verified subscribers, private matching authentication material, the internet-data gate, the prepared `ims` DNN and `$IMS_DOMAIN/$PCSCF_IP`, and the actual handset models/settings. Fresh RRC setup after the workaround can interrupt sessions; keep that limitation visible when testing call recovery. Browsing is this chapter's finish line. Calls and messages need their own Chapter 9 gates.

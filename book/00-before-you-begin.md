# Chapter 0 — Before you begin

```bash
# on every machine, after installing the file in section 0.3
source ~/lab.env      # every terminal, every host, every chapter
```

**At the end of this chapter:** you will know how to follow the book, have the companion kit and the same lab variables on each machine, understand the safety boundaries, and have a practical way to work with an AI coding agent. Nothing in this chapter starts a radio or changes a running mobile network.

**Time needed:** allow half a day for reading, obtaining the kit, installing the variables and agreeing responsibilities. This is a planning allowance, not a measured installation time. For the complete first build, reserve several working weeks, including time for equipment delivery and written spectrum authorisation. Sections 0.1 and 1.9 explain how to budget that time without treating it as a performance promise.

**Hardware needed:** a Linux workstation with a terminal and somewhere to keep the kit; access to the future core server and radio host when installing their copies of `lab.env`. No radio, phone or **SIM (Subscriber Identity Module)**, the card holding subscriber identity and authentication material, is needed to pass this chapter's checks.

**Depends on:** no earlier chapter. You need basic Linux shell skills and permission to administer the machines you will use. Read [the book contents](README.md) alongside this chapter.

**Test modes.** A **test mode** is the physical or simulated path used between a **gNB (next-generation Node B)**, the 5G base station, and a **UE (User Equipment)**, the subscriber device. **RF (radio frequency)** means the physical radio signal. **OAI (OpenAirInterface)** is our radio-software implementation. Its **RF simulator**, selected with `--rfsim`, replaces the hardware sample path with software. **SDR (software-defined radio)** means a board whose waveforms are substantially generated and processed by software. **FDD (Frequency Division Duplex)** separates the two traffic directions in frequency; **TDD (Time Division Duplex)** separates them in time. Our physical cell uses FDD band n1; the TDD example uses band n78. Section 0.4.1 explains the decision before any hardware purchase.

**UERANSIM** is a software UE/gNB simulator for core tests without radio waveform processing. The **core** supplies subscriber and packet services. **USB (Universal Serial Bus)** is the computer-to-radio peripheral connection whose capacity simulation cannot prove.

Table 0-1: Test modes, in the order to attempt them. Flag fragments identify later commands; this table does not start equipment.

| Mode | What you need | What changes in the commands (flags, gains, config file) | Proves | Does not prove |
|---|---|---|---|---|
| Simulated | Linux hosts and the core; no SDR, licence or antenna | Chapter 4: both OAI modems add `--rfsim`; gNB adds `'--rfsimulator.[0].serveraddr' server`, UE uses `127.0.0.1`. Chapter 3 instead deploys the vendored UERANSIM chart. | Core configuration and packet sessions; OAI also executes waveform processing. | RF, hardware timing, USB capacity or commercial-phone behaviour. |
| Cabled / conducted | Two SDRs, or a phone in a shield box; rated coax, attenuation and terminations | Remove `--rfsim` and the simulator server flags; use `'--RUs.[0].sdr_addrs' "*:serial=$SDR_SERIAL"` on the gNB and `--usrp-args "*:serial=$UE_SDR_SERIAL"` on the UE for this bladeRF backend. Set measured cabled gains; see sections 1.8.7 and 4.10.1. | Real radio processing, driver and streaming behaviour within a bounded path. | Coverage, external interference or certified enclosure isolation. |
| Over the air | Authorised spectrum, band-appropriate antennas, survey and safe site | The same hardware selection flags; authorised antenna chain and calibrated OTA gains replace cabled attenuation/gains. | Actual propagation and interoperability for the tested conditions. | Another site's coverage, another phone or a different duplex mode. |

**Cabled / conducted** means carrying the signal through cables and attenuation rather than intentionally radiating it. **OTA (over the air)** means using antennas to radiate through the environment. A **shield box** is an RF-screened enclosure for a phone, whose internal coupling antennas join the cabled path. No conducted run is recorded in our sources. The book gives an engineering procedure and marks its untested settings. For TDD, do not copy the FDD frequency offset or assume that passing a continuous FDD stream proves direction-switching timing.

## 0.1 The reader, the route and the gates

**What we are doing.** We are establishing how to turn a collection of machines and software into a reproducible lab. A **private mobile network** is a network whose radio access and subscriber services are operated for a particular organisation or experiment. **5G (fifth-generation mobile networking)** is the generation used here. **SA (Standalone)** means that its 5G radio works with a 5G core, without relying on a 4G network for the connection. Chapter 1 builds that explanation from the beginning.

This book is for a motivated final-year engineering student who can use Linux but has not built a mobile network or a container cluster. An experienced engineer should also be able to find the exact configuration, source change and acceptance check without reconstructing our sessions. You do not need to understand radio scheduling, mobile authentication, packet tunnelling or Kubernetes before starting. We teach them where they first matter.

You should already be able to open a **terminal**, a text interface to a computer; use a **shell**, the program that interprets commands; move between directories with `cd`; list files; edit a text file; and distinguish a normal account from **root**, the account with system-wide administrative power. A **path** identifies a file or directory. `~` means your home directory. An absolute path starts at `/`; a relative path starts from your current directory. A **process** is a running program. A **service** is a managed, usually long-running process. These distinctions matter when a command must run on one host rather than another.

You should be willing to stop after a failed check. You do not need to memorise every command. You do need to notice whether it ran on the right machine, returned success, and proved the thing the book asked it to prove. A line ending in a backslash continues onto the next line. Copy the entire block. Do not add the words `You should see:` to a command. They introduce output, not another instruction.

**Why.** The kit's step-by-step guide gives the rule that governs the whole build: **fix a failing gate before moving on: nearly every expensive fault came from carrying two unknowns forward at once**. A **gate** is an observation that must pass before the next task. It removes one uncertainty. For example, building the radio program proves neither that the radio is powered properly nor that a phone will accept the network identity. We test those separately.

An apparently small failure often has a precise boundary. If the radio process has not connected to the core, changing a SIM is not the next useful experiment. If the phone has never transmitted its first access request, restarting every core function adds disruption without testing the most likely cause. A failed gate is information. Keep that information intact, identify the layer that owns it, and change one relevant thing.

### 0.1.1 How a section works

An actionable section uses seven labels. **What we are doing** names the result and defines new terms. **Why** explains the choice and the failure it prevents. **Before you start** lists the gates that must already pass. **Steps** gives the operations in order. **Check** supplies the acceptance evidence. **If it goes wrong** connects symptoms to causes and fixes. **With an AI agent** describes a bounded piece of work that software assistance can safely take on.

The words **You should see** introduce expected output. Some outputs are exact, such as a check that prints `PASS: lab variables loaded`. Others depend on hardware, installed versions or current process identifiers; the text says which fields matter. An example is not a licence to invent a result. Keep your actual output, including error messages and the exit status. A shell's **exit status** is the number a command returns: normally zero for success and non-zero for failure. A quiet command may have succeeded. A command that prints something plausible may still have failed.

Conceptual sections can omit Steps and Check. They teach a mechanism rather than asking you to change a machine. Their claims still have sources. A **Not verified in our lab** note tells you what to confirm in your own setup.

A **host** is a computer running part of the lab. Every command block identifies its host. Your **workstation** is the laptop or desktop from which you edit and administer the system. The **core server** runs the subscriber and packet services. The **RAN host** runs the radio software; **RAN (Radio Access Network)** is the part that connects phones over radio. Those can be different machines. A terminal connected to the core server does not execute commands on the workstation merely because you originally opened it there.

### 0.1.2 Read in dependency order

Chapter 1 establishes the design and shopping list. Chapter 2 prepares Linux, security, the lab network and the cluster. Chapter 3 installs the core. Chapter 4 builds the radio software and tests it with simulated radio samples. That first end-to-end test is deliberately before physical radio work. Chapters 5 and 6 survey and configure an authorised radio channel, then bring up a physical cell. Chapter 7 uses a second software radio as a test phone. Chapter 8 introduces programmable SIMs and commercial handsets. Chapter 9 adds calls and messages. Chapter 10 adds radio telemetry and the controller layer. Chapter 11 extends the single-server design to multiple sites and failure tolerance. Chapter 12 makes the result maintainable.

You can work through the whole book's software and service learning path first in simulation, with no radio licence and no SDR. Chapter 3 supplies core-only UERANSIM acceptance; Chapter 4 supplies OAI sample-level simulation. Keep the later physical survey, SDR, SIM-card and handset checks explicitly pending: a simulated subscriber does not demonstrate a particular phone. After software gates pass, repeat the applicable RAN and service exercises on a conducted path, then over the air only when authorised. The simulated, cabled and OTA routes are successive evidence levels, not three different cores to build. Simulation of calls or telemetry also requires implementations that actually support those features; UERANSIM's core test alone does not prove IMS or E2.

The appendices collect patches, symptoms, terms, equipment and worksheets. A **patch** is a recorded change to source text. It is not a mysterious binary fix: the chapter that needs one shows where it applies and why. A **cross-reference** points to a chapter or numbered section.

Do not allocate one afternoon for the entire book. Core setup can progress while equipment is being obtained, but spectrum approval and delivery are outside a shell's control. Give radio, SIM and voice work separate sessions, each ending with saved evidence. Keep a later session for recovery and monitoring rather than declaring completion after the first successful phone connection. The original fault register contains failures that appeared only after restarts, sustained load or a second application flow.

## 0.2 Obtain and understand the companion kit

**What we are doing.** We are unpacking the companion zip. It contains the book PDF, a ready-to-use Git working tree called `netlabs-ug-5g/`, and `netlabs-ug-5g.bundle`. A **repository** is a directory whose files and revisions are managed by **Git**. An **offline bundle** carries that same history in one file and can be cloned without a network connection. The kit contains the templates, scripts, charts and patches that the book uses.

**Before you start.** Install Git and unzip from your workstation's package manager. Free enough space for the checkout and the software downloads listed in the kit README. A **URL (Uniform Resource Locator)** identifies a resource. The historical variable name `KIT_GIT_URL` also accepts an absolute local bundle path.

**Steps.**

   **GitHub edition.** If you cloned https://github.com/titusedwardk/netlabs-open-ran to `~/netlabs-ug-5g`, the kit is already in place: continue at step 2.

1. Follow `START-HERE.md` in the zip. If you have already placed the kit at `~/netlabs-ug-5g`, continue at step 2. Otherwise unpack the edition on your workstation:

   ```bash
   read -r -p 'Absolute path to the companion zip: ' KIT_ZIP
   mkdir -p "$HOME/netlabs-open-ran"
   unzip -n "$KIT_ZIP" -d "$HOME/netlabs-open-ran"
   read -r -p 'Absolute path to the extracted edition directory (contains START-HERE.md): ' KIT_EDITION
   ```

   Choose **one** of the following commands. If `~/netlabs-ug-5g` already exists, inspect it first and use step 2 if it is the intended kit.

   ```bash
   test ! -e "$HOME/netlabs-ug-5g" &&
     mv -- "$KIT_EDITION/netlabs-ug-5g" "$HOME/netlabs-ug-5g"
   ```

   To recreate that checkout from the bundle instead:

   ```bash
   export KIT_GIT_URL="$KIT_EDITION/netlabs-ug-5g.bundle"
   git clone "$KIT_GIT_URL" "$HOME/netlabs-ug-5g"
   ```

2. Inspect the checkout without changing it.

   ```bash
   # on your workstation
   cd ~/netlabs-ug-5g
   git rev-parse --is-inside-work-tree
   git status --short
   test -r book/lab.env && test -r scripts/render.sh &&
     printf '%s\n' 'PASS: companion kit present'
   ```

   You should see:

   ```text
   true
   PASS: companion kit present
   ```

   A fresh checkout should put no changed files between those lines. If the publisher supplied a checkout with local changes, understand and record them before continuing. A **working tree** is the editable copy of tracked files. A clean working tree means its files agree with its checked-out revision; it says nothing about whether that revision is suitable for your hardware.

### 0.2.1 What each top-level directory is for

`cloud/` contains the cluster and application deployment material. Despite its historical name, it also serves the local LAN build. **LAN (Local Area Network)** means the network inside your lab. Here you find Kubernetes preparation, the Open5GS chart, **IMS (IP Multimedia Subsystem)** manifests for call and messaging services, storage, monitoring and backups. **Kubernetes** manages groups of application containers across machines. A **container** packages a program and its user-space dependencies. A **manifest** is a structured declaration of the resources the cluster should run. You will learn the details in Chapters 2 and 3; do not run deployment wrappers while only browsing the repository.

`core/` contains transport hubs and multi-site administration. It is not the Open5GS source tree. A **hub** is a transport endpoint through which remote sites reach the core. `sites/` contains the multi-site registry, the inventory that associates a site with its assigned network and cell identity. A registry is operational state. Do not let two parallel agents allocate values in it independently.

`ran/` contains the **gNB (next-generation Node B)**, the 5G base-station software and configuration material; OAI patches and source snapshots; radio preparation; launchers; site enrolment; and **RIC (RAN Intelligent Controller)** work, adding applications that observe or control supported RAN behaviour. **OAI (OpenAirInterface)** is the open-source radio implementation used here. An **SDR (software-defined radio)** is hardware whose transmitted and received waveforms are substantially generated or processed by software. Radio firmware, FPGA images and calibration material in this directory are hardware-specific. An **FPGA (field-programmable gate array)** is programmable digital logic on a board. Its image is not interchangeable with a Linux program.

`sim/` contains the card-reading instructions and test-network programmer. A **SIM (Subscriber Identity Module)** holds a subscriber's identity and authentication material; modern cards use applications with more specific names that Chapter 8 defines. `tools/` contains capture and log analysers. A **packet capture**, often stored as a **pcap** file, records packets observed at a network interface. These analysers have assumptions about capture format, addresses and time. Inspect those before treating a count as a measurement for a different deployment.

`site/` contains deployment profiles. A **profile** is a set of values for one deployment. `scripts/` contains repository-wide helpers, including the renderer and the live-state snapshot tool. A **snapshot** is a recorded copy of state at a point in the workflow. The snapshot helper contacts running systems; it is not part of the read-only tour in this chapter.

`images/` contains container-image locks and save/load helpers. A **container image** is the stored filesystem and metadata from which containers are created. A **digest** identifies content cryptographically, rather than relying only on a movable version label. Do not confuse this directory with `book/images/`, which holds this book's diagrams and requested illustrations.

`rendered/` is generated output. It may not exist in a fresh checkout. It appears after rendering a profile and is ignored by Git. `secrets.example/` holds example structures for local secret material. `secrets/`, which you will create privately when needed, holds actual credentials and must stay out of version control. Use Appendix B for symptoms and the chapter gates for acceptance checks.

### 0.2.2 From a site profile to rendered files

The flow is **site profile → renderer → generated files → reviewed deployment**. A **renderer** replaces template values and writes concrete configuration. It does not prove that the configuration will work. Figure 0-1 shows the important boundary: an output directory is not a running core.

The diagram previews **AMF (Access and Mobility Management Function)**, the core's access/mobility service, and **UPF (User Plane Function)**, its subscriber-packet forwarder. **N2** is the gNB/AMF control relationship; **N3** is the gNB/UPF packet relationship. **NGAP (Next Generation Application Protocol)** supplies N2 messages over **SCTP (Stream Control Transmission Protocol)**, a reliable message transport. **GTP-U (GPRS Tunnelling Protocol, User Plane)** carries N3 packets over **UDP (User Datagram Protocol)**, a datagram transport; **GPRS (General Packet Radio Service)** is the historical name retained in that expansion. **IP (Internet Protocol)** supplies packet addresses, and a **port** identifies a transport endpoint within an address. **RF (radio frequency)** identifies the physical radio signal, separate from those computer-network endpoints. Chapter 1 develops these distinctions.

![Figure 0-1: The profile-to-deployment boundary](images/diagrams/ch00-render-flow.svg)

*Figure 0-1: The profile supplies values; render.sh writes reviewable files. Deployment and radio operation happen later, behind separate gates.*

In [`scripts/render.sh`](../scripts/render.sh), these are real source lines:

```bash
set -a; . "$SITE"; set +a
OUT="$ROOT/rendered/$SITE_NAME"; rm -rf "$OUT"; mkdir -p "$OUT"/{k8s-base,open5gs,ran,wireguard}
r() { envsubst "$VARS" < "$1" > "$2"; }
```

These are excerpts for reading, not commands to paste independently. `set -a` exports assignments while the script sources the selected profile. Sourcing executes shell text, so a profile must be trusted code. The second line deletes the existing output directory for that site before regenerating it. Never make your only copy of a hand edit under `rendered/`. The function `r` reads a template, substitutes the explicitly listed variables and writes its output. **Standard input** and **standard output** are a program's normal input and output streams; `<` and `>` redirect them to files.

The script writes `k8s-base/`, `open5gs/5gSA-values.yaml`, an `ims/` manifest tree, `ran/gnb.conf`, optional WireGuard files, and `env.sh` under the selected output directory. **WireGuard** is the encrypted IP tunnel used for remote transport options. **IP (Internet Protocol)** supplies the packet addresses used on those networks. A **tunnel** carries packets inside another transport path. The local LAN path does not need that tunnel.

`lab.env` and a renderer profile are related but are not the same file format. The book uses `CORE_NODE_IP`; the profile uses `CP_NODE_IP`. The book uses `RAN_HOST_IP`; the renderer needs `RAN_NG_IP`. Its LAN example gives `WORKER_NODE_NAME=core2`; the book's default must put that role on `CORE_NODE_NAME`, the single server. The renderer also has a limited substitution list: it does not automatically apply every radio variable in `lab.env`. Chapter 2 must create the single-server profile, and Chapter 6 must apply and check the actual radio fields. Loading `lab.env` alone does not perform either translation.

For that reason, do not source `rendered/$SITE/env.sh` as a replacement for the book's variable file. Its vocabulary belongs to the helper scripts. [Section 2.5](02-lab-foundation.md#25-generate-the-site-profile-from-the-book-variables) creates the single-server profile and runs the renderer after its profile gate. Here we read its mechanism without running it or generating a misleading half-configured site.

### 0.2.3 Why ignored secrets still need care

The root [`.gitignore`](../.gitignore) contains these lines:

```text
/secrets/
*.key
*.pem
/rendered/
*.pcap
*.pcapng
/captures/
```

An **ignore rule** tells Git not to add matching untracked files by default. It does not encrypt them, remove already tracked copies or prevent a forced add. A directory permission also does not stop a process running as your account from reading it. Keep real authentication keys, SIM administration codes, private tunnel keys and passwords out of prompts, screenshots, transcripts and patches. An **ADM (administration credential)** permits protected card changes; a **PIN (personal identification number)** unlocks card use; a **PUK (PIN unblocking key)** can unblock the corresponding PIN under the card's rules. All require private handling. Do not use `env`, `set`, `cat ~/lab.env` or a subscriber-database dump as a convenient support bundle once your lab contains real secrets.

**Check.** Run the following from the checkout. It tests ignore behaviour without reading private contents or requiring the directory to exist.

```bash
# on your workstation
cd ~/netlabs-ug-5g
git check-ignore --no-index secrets/ch00-ignore-check
test -r README.md && test -r book/02-lab-foundation.md &&
  printf '%s\n' 'PASS: kit layout and ignore rule checked'
```

You should see:

```text
secrets/ch00-ignore-check
PASS: kit layout and ignore rule checked
```

**If it goes wrong.** A missing `rendered/` in a fresh checkout is normal. A clone failure needs transport or access repair, not root privileges. An unexpectedly tracked secret needs a security response; adding an ignore rule does not withdraw a leaked value. One of our remote sites lacked a new command because its checkout was behind the development checkout. Compare revisions before debugging the command itself.

> **With an AI agent.** Give the agent the README, `scripts/render.sh`, `site/local-lan.example.env` and this section, with read-only access. Do not grant access to live credentials or ask it to run a renderer merely to inspect the layout.
>
> ```text
> Explain this kit's profile-to-rendered flow using actual source lines. List
> which profile fields differ from book/lab.env and which radio fields the
> renderer leaves unchanged. Do not execute profiles, render, deploy, read
> secrets, contact hosts or alter files. Show the ignore-check command and
> its actual output if your sandbox permits it; otherwise say it was not run.
> ```
>
> Accept a source-backed explanation and the actual gate output. You still decide whether the clone came from the approved distributor.

## 0.3 Install and load lab.env on every host

**What we are doing.** We are installing the book's **environment file**, a shell file that assigns named values. An **environment variable** is a named string inherited by child processes. `export` makes a shell variable available to those processes. `source` executes a file in the current shell, so its assignments remain in that terminal.

**Why.** The book has one vocabulary for lab-specific addresses, identities, directories and radio settings. A command copied from an old session can look correct while still naming the previous core. Centralising those values makes a comparison possible. It does not synchronise machines automatically: you must install and maintain a copy on each host. Use the same public planning values, not a collection of similar-looking local variants.

**Before you start.** Pass section 0.2. On each machine, obtain the same reviewed kit revision at `~/netlabs-ug-5g`. If that machine does not yet exist, record this as a prerequisite for its Chapter 2 preparation. You cannot honestly mark that host checked from your workstation alone.

**Steps.**

1. Copy the distributed variable file on each host. `install` copies a file and sets its permissions. Mode `600` lets only its owner read and write it. The `test` prevents replacing an existing local file without review.

   ```bash
   # on your workstation, then independently on the core server and RAN host
   test ! -e ~/lab.env &&
     install -m 600 ~/netlabs-ug-5g/book/lab.env ~/lab.env
   source ~/lab.env
   ```

   You should see:

   ```text
   ```

   Success is quiet. If the file already exists, the copy is deliberately skipped and the first command returns non-zero. Compare public fields with the distributed file privately before deciding whether to keep or replace it. Do not overwrite real SIM credentials with public examples during a later rebuild.

2. Check only a whitelist of non-secret values.

   ```bash
   # on each host
   source ~/lab.env
   printf 'site=%s core=%s ran=%s plmn=%s/%s\n' \
     "$SITE" "$CORE_NODE_IP" "$RAN_HOST_IP" "$MCC" "$MNC"
   test -d "$KIT" && test -n "$SITE" && test -n "$CORE_NODE_IP" &&
     printf '%s\n' 'PASS: lab variables loaded'
   ```

   You should see, with unchanged defaults:

   ```text
   site=mylab core=10.10.0.11 ran=10.10.0.50 plmn=001/01
   PASS: lab variables loaded
   ```

   A **PLMN (Public Land Mobile Network)** is a mobile-network identity formed from two codes. `MCC` is the **Mobile Country Code**; `MNC` is the **Mobile Network Code**. Keep them as strings: the leading zeroes and the two-digit MNC length matter. Section 1.7 explains the identity plan.

3. Arrange for new interactive Bash terminals to load the file. **Bash** is the shell used for the book's commands. `~/.bashrc` is its per-user interactive startup file. First inspect whether the exact source line already exists, then add it only if needed.

   ```bash
   # on each host
   test -e ~/.bashrc || touch ~/.bashrc
   if ! grep -qxF 'source ~/lab.env' ~/.bashrc; then
     printf '\n%s\n' 'source ~/lab.env' >> ~/.bashrc
   fi
   bash -ic 'test -n "$CORE_NODE_IP" && printf "%s\n" "PASS: interactive shell loads lab.env"'
   ```

   You should see:

   ```text
   PASS: interactive shell loads lab.env
   ```

   A shell opened without a controlling terminal may also print job-control notices. The required line is the one above. The exact file addition is one line, `source ~/lab.env`, after the existing contents; there is no other before/after change. `grep -qxF` matches a complete literal line and avoids duplicate additions. `>>` appends; it does not replace the startup file. If `.bashrc` does not exist, create an empty file as your normal user before this step. Do not run it with root's home directory selected.

4. Continue to source the file explicitly at the start of each chapter and remote session. Non-interactive shells, services and scheduled jobs need their own deliberate configuration. Do not assume they read `.bashrc`. A changed value affects newly sourced shells; it does not rewrite a configuration file or change an already running process.

### 0.3.1 Every variable group and who resolves it

**Locations and names.** `KIT` is the checkout location; `SITE` selects the future site profile and output directory; `LAB_USER` is the administrative account created in Chapter 2. Keep the default location if you want to copy commands unchanged. `SITE` must be a simple local name, without `/`, spaces or shell syntax. It becomes part of a filesystem path. Do not let a third-party profile choose an arbitrary output path for the renderer's deletion command.

**Lab network.** `LAB_CIDR` is the lab subnet written in **CIDR (Classless Inter-Domain Routing)** notation: an address plus the number of network bits. `LAB_PREFIX` gives that prefix length separately. `LAB_GW` is the router that forwards traffic outside the subnet. `LAB_DNS` is the resolver used to look up hostnames; **DNS (Domain Name System)** maps names to information including addresses. `CORE_NODE_NAME` and `CORE_NODE_IP` identify the first core server; `CORE2_NODE_NAME` and `CORE2_NODE_IP` reserve the optional second server for Chapter 11. Merely defining them does not require a second server in the default build.

`RAN_HOST_NAME` and `RAN_HOST_IP` identify the radio host. `UE_HOST_IP` reserves a possible second computer for the software-phone test; **UE (User Equipment)** means the phone or software device using the network. `WORKSTATION_IP` names the administration workstation. In Chapter 2 confirm that the intended addresses are free and reserve them on the lab router. Do not put these defaults directly on a shared organisational network.

`RAN_IF` is the network interface used to reach the core. A **NIC (network interface controller)** is the physical or virtual network adapter. Its Linux name depends on the machine. This variable is computed each time you source the file, using `ip route get` and extracting the `dev` field. It may be empty before Chapter 2 creates the route. It will also differ between machines. That is expected; it becomes a radio-host gate before captures or gNB configuration use it. The discovery command is:

```bash
# on the RAN host after Chapter 2 has configured its LAN
ip -o route get "$CORE_NODE_IP"
printf 'RAN_IF=%s\n' "$RAN_IF"
```

You should see a route containing `dev` followed by the actual LAN interface, and the same interface after `RAN_IF=`. An exact name cannot be printed in advance. If it names a tunnel or a different adapter, investigate routing before editing the variable. That output is a future gate, not a requirement to have a working lab LAN before finishing this introductory reading.

**Cluster.** `K8S_VERSION` pins Kubernetes 1.30.14. `POD_CIDR` supplies addresses for **pods**, Kubernetes groups of containers sharing a network identity. `SERVICE_CIDR` supplies addresses for cluster **Services**, stable network entry points in front of pods. `METALLB_RANGE` reserves LAN addresses for **MetalLB**, the software that exposes selected Services on the lab network. These pools must not overlap the lab subnet, the UE pools or each other, except that the MetalLB range is intentionally part of the lab subnet. Section 1.6 distinguishes the address families.

`AMF_N2_IP`, `UPF_N3_IP` and `IMS_UPF_N3_IP` expose the mobile core's signalling and packet entry points. Their names become meaningful in Chapter 1. `GRAFANA_IP`, `OPS_IP`, `LOKI_IP`, `RIC_E2_IP`, `BACKUP_MIRROR_IP` and `PROMETHEUS_IP` reserve later dashboard, operations, log, controller, backup and measurement services. Reserving them now avoids accidental reuse. `IMS_DNS_CLUSTER_IP` is a fixed internal resolver address for the call-service domain. None is a second physical machine merely because it has an address.

**Network identity and sessions.** `MCC`, `MNC`, `TAC`, `SST` and `SD` define the mobile identity, tracking area and slice. A **tracking area** groups cells for mobility management; a **slice** identifies a logical service selection. `NETWORK_NAME` is the display label; change it to your own lab's label. `DNN_INTERNET` and `DNN_IMS` name the data services. A **DNN (Data Network Name)** selects a packet service. **IMS (IP Multimedia Subsystem)** supplies telephone registration, calls and the messaging path taught later.

`INTERNET_POOL` and `IMS_POOL` allocate UE addresses; `INTERNET_GW` and `IMS_GW` are the corresponding gateway addresses. `PCSCF_IP` is the phone-facing IMS proxy address and equals `IMS_GW` in this design. `IMS_DOMAIN` is the name used by the IMS service and must match the selected network identity. `UE_MTU` is the **MTU (maximum transmission unit)**, the largest packet offered at that interface without fragmentation. Keep the LAN default of 1400 until a measured transport budget justifies changing it. A remote tunnel path can require a smaller value; copying one old tunnel value into every deployment is not a plan.

**Test subscribers.** `SIM_K` and `SIM_OPC` are public test authentication values. `SIM_AMF` is the authentication-management field; it is not the core server's AMF function. `SIM1_IMSI` through `SIM3_IMSI` are the three example **IMSIs (International Mobile Subscriber Identities)**. `SIM1_MSISDN` through `SIM3_MSISDN` are their example dialling numbers; **MSISDN (Mobile Station International Subscriber Directory Number)** is the numbering identity used for calls. Phone 1, phone 2 and the software UE have separate identities. Do not test a software UE with a phone's live identity. Public example keys are suitable only for the isolated test network. Chapter 8 handles real cards and protected credentials; there is no reason to print either kind of key during this chapter's gate.

**Cell and samples.** `GNB_ID`, `GNB_NAME`, `NR_CELL_ID` and `PCI` identify the base station and cell. `NR_BAND`, `DUPLEX`, `SCS_KHZ`, `NUMEROLOGY`, `N_PRB` and `SAMPLE_RATE` describe the radio channel and waveform. `DL_FREQ_HZ`, `UL_OFFSET_HZ`, `SSB_ARFCN`, `DL_POINTA_ARFCN`, `UL_POINTA_ARFCN`, `SSB_SUBCARRIER_OFFSET` and `CORESET0_INDEX` describe its frequency references and initial control resources. **RF (radio frequency)** is the part of the electromagnetic spectrum used for radio communication. These are not generic permission to transmit at the example frequency. Chapter 5 chooses an authorised channel using a survey; Chapter 6 translates that choice into all the related fields. Changing only the carrier frequency is incomplete.

**Radio hardware.** `SDR_TYPE` selects the radio family. `SDR_SERIAL` identifies the gNB board; `UE_SDR_SERIAL` identifies the second board. Both distributed defaults explicitly say they must change. Chapter 6 uses `bladeRF-cli -p`, `uhd_find_devices` or `LimeUtil --find`, according to the chosen family, while the boards are idle and under human control. Do not run those probes on a radio already opened by a gNB. `TX_ATT`, `RX_GAIN` and `TX_BACKOFF_DB` are attenuation, receive gain and digital backoff settings. **Gain** changes signal level; **attenuation** reduces it; **backoff** reduces digital amplitude before conversion to a radio waveform. Their numerical scales are hardware-specific. A value safe for one chain is not a universal safe power.

**Build.** `OAI_DIR`, `OAI_TAG`, `OAI_COMMIT` and `OAI_BUILD` identify the OAI source version and build output. `GNB_CONF` points at the future rendered configuration. `BUILD_JOBS` is the book's intended parallel-compilation setting. The defaults pin tag 2026.w11, commit c1462838 and eight jobs. The source comment in `ran/oai/build.sh` records memory exhaustion with higher parallelism on a 16 **GB (gigabyte)** host; a GB is a decimal billion bytes. Its final build command is the following real source line, presented for inspection:

```bash
cmake --build ran_build/build --target nr-softmodem nr-uesoftmodem -j8
```

It currently hard-codes `-j8`; merely exporting a different `BUILD_JOBS` does not alter that wrapper. Chapter 4 must choose a source-checked invocation rather than pretending the wrapper consumes every variable. Do not build in this introductory chapter.

### 0.3.2 Root commands and the environment boundary

**sudo** runs an approved command with another user's privileges, normally root's. Its default policy filters the calling environment. Therefore a normal child process may inherit `CORE_NODE_IP`, while a command launched through sudo does not. `sudo -E` asks sudo to preserve the environment; the local policy may refuse. Preserving everything also sends much more context than the command needs.

Prefer an explicit whitelist when a later task needs root. This harmless demonstration prints one public value and changes no system configuration:

```bash
# on the core server; a human runs this when sudo access is available
source ~/lab.env
sudo env CORE_NODE_IP="$CORE_NODE_IP" \
  sh -c 'printf "core=%s\n" "$CORE_NODE_IP"'
```

You should see, apart from any local password prompt:

```text
core=10.10.0.11
```

The outer shell expands the quoted value before sudo runs. `env` sets that one variable for the child. The single-quoted script expands it only inside the child shell. No credential needs to be preserved. The equivalent environment-preserving form is `sudo -E sh -c 'printf "core=%s\n" "$CORE_NODE_IP"'`; use it only where the task and local sudo policy justify preserving the environment. Do not source your normal-user file through `sudo bash -c 'source ~/lab.env'`: `~` can refer to root's home there, and a root shell would execute the whole file as privileged code.

Redirection is another boundary. In `sudo command > file`, your original shell opens `file`; sudo does not make the redirection privileged. The troubleshooting register records this as fault T3. Later chapters use `sudo tee` or a deliberately reviewed privileged command when writing a protected system file. Neither trick is needed to install your own `~/lab.env`.

**Check.** On every available host, pass the public-value check and interactive-shell check above. Record which physical host produced each result. Do not demand that `RAN_IF`, the SDR serials or the chosen channel be final before their discovery chapters. Do demand that everyone agrees which fields remain unresolved.

**If it goes wrong.** An empty value usually means the shell did not source the file, used a different home directory, or ran through a filtered environment. A wrong value after editing usually means an old terminal has not sourced the revised file. Different addresses across hosts mean configuration drift; compare the named public fields, not full environment dumps. An empty `RAN_IF` before LAN setup is a dependency still to be completed, not a reason to guess `eth0`.

> **With an AI agent.** Give the agent the distributed `book/lab.env`, this section and the selected public outputs. Keep the installed file outside its workspace when real credentials have replaced examples.
>
> ```text
> Audit the public lab-variable plan against book/lab.env. Do not print or read
> live secret values. Explain fields that must change, fields deferred to later
> chapters, and the distinction between lab.env and the renderer's profile.
> Make no host changes. Return the exact public-value gate output, or state
> which host has not been checked. Do not infer success from another host.
> ```
>
> Use read-only permission. You verify the actual machine, account and public output before accepting the result.

## 0.4 Agree the safety boundaries before powering a radio

**What we are doing.** We are identifying who may energise equipment, authorise transmissions and interrupt network service. A **transmitter** creates an RF signal at an output connector. An **antenna** converts energy between a cable and a radiated electromagnetic wave. A **50-ohm load** is a termination intended to absorb RF energy while presenting the expected impedance, the electrical relationship between voltage and current at the port. An **attenuator** reduces RF power by a specified amount and dissipates energy as heat.

**Why.** Software cannot compensate for an open RF connector, an overloaded receiver, a weak power supply or an unauthorised frequency. A successful configuration check is not an equipment-safety check. Our fault register includes boards disappearing from USB and a machine missing real-time deadlines because its power source constrained the processor. Those failures looked like software trouble until the physical conditions were examined.

**Before you start.** Keep the SDR disconnected from any transmitting process. Have the equipment manuals, connector and power-supply ratings, an RF path drawing, and the identity of the person responsible for the site. A **rating** is a manufacturer's operating limit. Neither this chapter nor a public test-network identity grants permission to exceed one.

**Mode branches.** **Simulated:** keep SDRs unused and perform only software/core checks, using the FDD n1 or complete TDD n78 simulator configuration. **Cabled / conducted:** apply the physical-path checks below with protected DL/UL and containment, following section 0.4.1's power order. **Over the air:** add written site authority, survey, antenna/exposure checks and, for TDD, neighbour time/pattern coordination. No cabled success is claimed by this safety procedure.

**Steps.**

1. Establish the legal boundary in writing. The band and power you transmit at must be authorised for your site by your national regulator; get that in writing first. Include the place, allowed frequencies, bandwidth, power and any operating conditions. A **band** is a defined range of radio frequencies; **bandwidth** is the span occupied by a channel. Do not interpret quiet spectrum, a test SIM or low gain as authorisation. If approval is pending, continue with the core and the Chapter 4 RF simulator; **RF simulation** replaces the physical radio path with software sample transport.

2. Draw and inspect the RF path before transmission. Never transmit without an antenna or a suitably rated 50-ohm load/attenuator chain attached to the transmitting port. Match connectors without forcing them. Confirm the antenna covers the selected transmit band. When cabled testing connects a transmitter to a receiver, use calculated attenuation in every transmit path. A short cable by itself is not adequate attenuation. Compare maximum possible transmitter output, cable and attenuator losses, and the receiver's maximum input. Leave the safety margin required by the equipment documentation. Do not substitute an unsupported universal number of decibels for that calculation. A **decibel (dB)** expresses a ratio; an attenuator's dB rating says how much it reduces power, while its watt rating says how much power it can safely dissipate.

3. Plan distance and access. Put radiating antennas where people will not lean against them, handle them while transmitting or walk into the planned exposure boundary. Use the written authorisation, antenna gain and applicable exposure guidance to set separation. There is no single safe distance for every frequency, antenna and power. Mark the area and identify the person who can stop the transmitter immediately. Reduce power only through the later reviewed radio procedure; do not experiment with gain as a substitute for a safety assessment.

4. Check electrical and USB power. **USB (Universal Serial Bus)** carries control, sample data and often board power. Confirm the SDR's required supply voltage, current, polarity and approved power arrangement. Use appropriate cables, an adequate supply and cooling. A **brownout** is a supply-voltage drop that makes electronics reset or misbehave. A board can enumerate successfully and still brown out under sustained transmit load. A powered hub may help, but it must support the required USB data mode and the manufacturer's power arrangement. Do not improvise external supply connections or energise competing supply inputs without checking the board manual.

5. Give the RAN host its full-power supply. In our lab a 68 W **USB-C** dock, using the reversible USB connector format, left the laptop's CPU constrained to 400 MHz. The connector shape alone does not specify data speed or available power. **CPU (central processing unit)** is the processor executing the radio work; **MHz (megahertz)** means millions of cycles per second when describing its clock. **W (watt)** measures power. The register associates that condition with thousands of timestamp errors. Using the laptop's full-power 130 W charger addressed that particular constraint. This does not mean every laptop needs exactly 130 W. It means you must verify the rating and measured clock for the actual host rather than assuming that a charging icon proves full operating power.

6. Protect attached users. A UE can be connected while nobody is looking at its screen. Before restarting a core function, changing a shared configuration or running a test gNB against the live core, check current UE activity and ask the responsible human. A **live core** is one serving real ongoing tests or users, even if its addresses are private and the SIMs are test cards. An idle-looking dashboard is not authority to interrupt a call. Agree a maintenance window and a recovery owner before disruptive work.

![Figure 0-2: Separate the physical radio path from network signalling](images/diagrams/ch00-safety-boundaries.svg)

*Figure 0-2: N2 signalling and N3 packets use the LAN. RF energy follows a separate physical path with a human-controlled transmit gate. A cabled path needs calculated attenuation.*

The launcher does more than run a binary. In [`ran/scripts/5g-up.sh`](../ran/scripts/5g-up.sh), the option parser contains the real lines `--tx-att) TX_ATT="$2"; shift 2 ;;`, `--backoff) BACKOFF="$2"; shift 2 ;;` and `--rxgain) RXGAIN="$2"; shift 2 ;;`. It also attempts a performance power profile and starts packet captures. These are side effects, so do not run a launcher during a read-only audit, including merely to find out what its defaults do. The book's `5g-up` and `5g-down` names refer to launchers installed from `ran/scripts/` later. This chapter does not install or execute them.

**Check.** This is a human inspection gate, not a synthetic shell success message. Before any future transmission, the responsible human must confirm all of the following: written authority covers the actual settings and location; the correct port is terminated by the planned RF chain; cabled receiver input remains within rating; supplies and cooling are suitable; separation is established; and there is permission to affect the current network. Record unresolved items as blockers to transmission. You can continue non-radio preparation while they are unresolved.

**If it goes wrong.** A USB disconnect under transmit load has plausible power and heat causes; it is not proof that the core rejected the phone. Fault R11 records those symptoms. Fault R12 records that opening a bladeRF with `bladeRF-cli` while the gNB owns it resets USB and kills the gNB. Fault R4 records an antenna-band mismatch. Stop the affected activity and inspect the physical chain. Do not run more probes against an in-use board or increase power to overcome an unexplained failure.

> **With an AI agent.** The agent can review a written RF budget and list missing ratings. It cannot inspect a connector, measure exposure or decide whether the frequency is authorised. Give it read-only access to public manuals and the proposed configuration.
>
> ```text
> Review this proposed lab procedure for missing prerequisites. Do not open
> SDR devices, run a launcher, flash firmware, change frequency/gain/power,
> restart services or contact the live core. List the equipment ratings and
> human observations needed for the safety gate. Do not claim RF safety or
> legal authorisation from configuration values alone.
> ```
>
> Accept a list of evidence still needed. The human physically completes the Check; the agent does not sign it on their behalf.

### 0.4.1 Choose your test mode

**What we are doing.** We are choosing the lowest-risk path that can answer the current question. **Attenuation** reduces signal power. A **fixed attenuator** is a passive component with a specified reduction and power limit; its setting cannot be accidentally turned up by software. A **50-ohm** path has the nominal radio-system **impedance**, the relationship between voltage and current, expected by these ports. A **termination** or **load** absorbs energy at a port rather than leaving an open connector. **TX** means transmit; **RX** means receive. An **antenna** couples electrical energy to and from electromagnetic waves. These meanings apply to both directions, including a phone's transmissions.

**Why.** With no written site authorisation, choose simulated and properly contained cabled work only. That decision is not a claim that all screened equipment is exempt from every local rule. An imperfect shield box, an unfiltered USB lead or an open connector can leak RF. The band and power you transmit at must be authorised for your site by your national regulator; get that in writing before OTA work. Confirm the rules for leakage from conducted equipment too. If containment or its legal status is uncertain, stay simulated until it is resolved.

Simulation has the smallest hardware cost and avoids receiver damage. Conducted work adds real converters, sample clocks, drivers and real-time processing. It also adds procurement, rating checks, calibration effort and damage risk. A phone costs more effort to contain than an SDR with accessible ports: it needs a shield box with suitable coupling antennas, filtered feedthroughs, sufficient isolation at both frequencies, and a way to operate it without opening the lid while the cell runs. A cheap uncharacterised metal box cannot be budgeted as a proven RF enclosure. Section 1.8.7 lists the complete chain and explains how to obtain quotations.

**Before you start.** Read section 0.4's responsibilities. Have the proposed board/phone manuals, connector diagram, attenuator ratings, receiver working and damage limits, and the intended duplex mode. **dB (decibel)** is a logarithmic ratio; **dBm** is power relative to one milliwatt. A gain control is not a power meter. An attenuator's reduction in dB is distinct from its maximum permitted input in watts.

**Steps.**

1. **Simulated:** choose UERANSIM in section 3.7.3 for core-only questions, or the OAI pair in section 4.8 for radio-software questions. Neither command opens an SDR. Neither needs a radiating licence. For n1 FDD retain the paired frequency values; for n78 TDD use section 4.9.2's complete reference variant. Joining an existing core still needs a quiet test window and unique test identities. Write down the question and the acceptance gate before launching either simulator.

2. **Cabled / conducted:** draw a separate power budget from each transmitter to every possible receiver. FDD n1 normally has one downlink path and one uplink path. TDD n78 may use separate ports or a suitable splitter/combiner/switch network; its unused ports still need proper terminations. A splitter is not a protective attenuator or a guaranteed isolator. Never connect TX directly to RX, even with low software gain or a stopped application. A driver restart can restore an unexpected gain.

   For an explicitly hypothetical starting calculation, suppose a measured maximum TX output is 0 dBm, fixed pads total 60 dB and measured cable loss is 2 dB. Then `P_RX = 0 - 60 - 2 = -62 dBm`. If the other transmitter's measured maximum is +10 dBm through the same losses, its receiver sees `+10 - 60 - 2 = -52 dBm`. Neither number is our board's measured output or a universal safe input. Compare both with the actual receiver's working range and damage rating, including component tolerances, peaks and any amplifier. If those bounds are missing, do not connect the active system. Section 1.8.7 shows component dissipation and the calibration loop.

   > **Not verified in our lab:** Check the calculated receive levels against the limits of your exact equipment and measure them on your first conducted run.

3. **Over the air:** only after the Chapter 5 survey, written authority, Chapter 6 hardware gates and the human's transmit decision. Replace the cabled chain with the authorised filters, duplexing hardware and antennas. FDD needs isolation between simultaneous transmit and receive; TDD needs the correct switch timing and coordinated neighbouring patterns. Passing the cabled gate does not authorise radiation or prove neighbouring-network compatibility.

4. Before any conducted power-on, disable or stop both transmitters, disconnect their power as the equipment manual requires, fit the maximum planned fixed attenuation, check its direction and input rating, terminate every unused RF port and verify both complete paths. Attach cables with the equipment inactive. For a phone, put it in flight mode, place it inside the closed shield box and check feedthroughs before enabling the cell or the phone's cellular radio. The **power-on order** is receivers/measurement equipment ready first, then the gNB transmitter at the reviewed minimum setting, then the UE's access/transmit activity. With two SDRs, their processes may combine TX and RX, so launch the gNB only after its RX path and the idle UE's protected input are physically complete; then launch the UE. Never assume the UE waits for your ping before transmitting.

5. Watch the receive level and errors. Start with maximum attenuation and reduce it only in planned steps, with both transmitters disabled for each recabling. Keep the receive level below the working upper bound and well below damage, while seeking reliable decoding. If the lid must open or a cable must move, disable phone cellular activity and stop the UE, stop the gNB, confirm TX is inactive, then open or reconnect. Power-off reverses the transmit sequence; loads stay connected until transmitters are inactive. Do not remove a protective pad to see whether synchronisation improves.

**Check.** Record the selected mode, duplex choice, two-direction budget, unresolved hardware gates and the next permitted action. A simulation plan can pass without physical equipment. A conducted plan passes only when a human checks component ratings, maximum possible TX output, receiver limits, physical routing and containment; a calculation using assumed inputs alone does not pass. An OTA plan additionally requires the site-specific written authority and completed survey. There is no shell command that can certify those observations.

**If it goes wrong.** No spectrum authorisation means return to simulation or verified containment, not a shorter OTA test. No affordable shield box means keep phone interoperability pending and use the software UE. A high receive level means disable the transmitter and increase rated fixed attenuation; it does not mean increase RX gain. A silent receiver with an unknown budget means inspect cabling and measurement first. Fault R3's n78 receive overruns and R4's unsuitable antennas are independent failures: neither is repaired by removing attenuation. No cabled success is claimed for those faults.

> **With an AI agent.** Hand it public component specifications, the two-direction diagram and the proposed arithmetic. Allow read-only review and edits to a planning copy only.
>
> ```text
> Review our simulated → cabled → OTA test-mode plan for n1 FDD or n78 TDD.
> Check every possible TX-to-RX path, attenuation tolerance, power rating,
> receiver working/damage limit, enclosure leakage and power-on/off order.
> Separate measured inputs from assumptions. Do not operate a radio, change
> gain/frequency, contact the live core, buy parts or declare authorisation.
> Return missing evidence and a reproducible calculation. No cabled run is
> recorded in our sources. The human must inspect the physical chain.
> ```
>
> The human owns the physical and regulatory Check. An agent with no hardware access can review arithmetic and still cannot confirm a connected pad's rating.

## 0.5 Install agents and give each host a bounded instruction file

**What we are doing.** We are setting up optional **AI (artificial intelligence) coding agents**, programs that can read project context, suggest changes and sometimes execute commands. **CLI (command-line interface)** means an interface operated by typed commands. Claude Code and the OpenAI Codex CLI are examples. The network can be built without either. This section supplies an explicit operating contract if you choose to use them.

**Why.** Agents are particularly useful for large source trees and repetitive comparisons. They are also capable of making a plausible but wrong change quickly. Our working rules assign implementation and heavy source investigation to a bounded coding agent, while a human or separate reviewer examines the result and controls live access. This is a division of responsibilities, not a guarantee attached to a product name. If usage limits stop a job, record the unfinished state; do not silently move it to another account, model or less restricted host.

**Before you start.** Pass sections 0.2 and 0.3. Use your normal account. Have approved account access and an installation route for the agent. The installation commands below need network access. Do not install either tool as root merely to bypass a local write or authentication problem.

### 0.5.1 Installation and first checks

**Node.js** runs JavaScript programs outside a browser. **npm** is a package manager commonly distributed with Node.js. A **package manager** installs named software packages and their dependencies. For a user-scoped installation, the following route places executables beneath `~/.local`, separate from operating-system files. Use a supported Node.js/npm installation supplied by your machine administrator first.

> **Not verified in our lab:** Check the supported Node.js version, npm installation route and package names against the tool vendors’ installation documentation.

**Steps.**

1. On the workstation, inspect the prerequisites before downloading anything.

   ```bash
   # on your workstation; repeat on a host only if an agent will run there
   command -v node
   command -v npm
   node --version
   npm --version
   ```

   You should see two executable paths and two version identifiers. Their exact text depends on the supported installation you selected. If either command is missing, stop here and arrange its supported installation; the chapter does not assume a particular Linux distribution package is sufficiently recent.

2. Install only the tools you intend to use.

   ```bash
   # on your workstation; needs network access and approved account setup
   npm install --global --prefix "$HOME/.local" @anthropic-ai/claude-code
   npm install --global --prefix "$HOME/.local" @openai/codex
   ```

   You should see npm finish without an error and return exit status zero. Download counts, funding messages and progress bars are not acceptance evidence. On an offline host, use an administrator-approved offline distribution or keep the agent on the workstation and exchange reviewed text. Installing the CLI is not the same as having an offline model: normal service-backed sessions still need their approved network and account access.

3. Use the explicit paths for the first version and help checks. This avoids confusing an older executable earlier in the shell's **PATH**, the ordered list of directories searched for commands.

   ```bash
   # on the machine where you installed the tools
   "$HOME/.local/bin/claude" --version
   "$HOME/.local/bin/codex" --version
   "$HOME/.local/bin/claude" --help
   "$HOME/.local/bin/codex" --help
   ```

   You should see a version identifier from each tool and help describing the commands it actually supports. Do not expect a version number copied from an unrelated machine. Check the installed help for Codex's `--sandbox`, `--ask-for-approval` and `--cd` options and Claude Code's `--permission-mode` option.

4. Complete account sign-in privately. Codex help lists `codex login`; Claude Code presents its supported authentication workflow through the installed tool. Follow that workflow without recording the authentication terminal. Do not put passwords, account tokens or login responses into an agent prompt, the kit, a screenshot or the book's evidence folder. If an agent cannot authenticate on a remote host, use the workstation workflow instead of copying credential files between machines.


### 0.5.2 One complete instruction file, two recognised names

`CLAUDE.md` and `AGENTS.md` are project instruction files read by the corresponding agent tooling. They are ordinary Markdown text, not security boundaries. A Markdown **heading** labels a section; a list names parallel rules. An instruction file makes the lab facts visible and keeps the prohibition on live actions close to the code. It does not grant the agent root or prove that the machine is safe.

Use one primary agent for each host role: a workstation coordinator, a core/control agent, and a RAN agent when needed. A core agent must not reach around a denied command by asking the RAN agent to run it. Separate implementation workers may operate in isolated worktrees under the coordinator's file-ownership plan in section 0.6. They are not additional independent operators of the live host.

The following complete generator writes equivalent instruction files in the kit. It copies only named public values from the loaded environment, asks which role this host has, and refuses to overwrite existing instructions. This is a new-file operation: there is no previous body to replace. If either file already exists, review and incorporate the contract manually after reading the existing instructions. Do not discard an organisation's stronger rules.

```bash
# on each host where an agent will work
source ~/lab.env
python3 - <<'PY'
import os
from pathlib import Path

root = Path(os.environ['KIT']).expanduser()
with open('/dev/tty', 'r+') as terminal:
    terminal.write('Host role: workstation, core, or ran: ')
    terminal.flush()
    role = terminal.readline().strip()
if role not in {'workstation', 'core', 'ran'}:
    raise SystemExit('STOP: choose one of the three named host roles')
targets = [root / 'CLAUDE.md', root / 'AGENTS.md']
if any(path.exists() for path in targets):
    raise SystemExit('STOP: review existing instruction files before changing them')
public_names = '''KIT SITE LAB_USER LAB_CIDR LAB_GW LAB_DNS CORE_NODE_NAME
CORE_NODE_IP CORE2_NODE_NAME CORE2_NODE_IP RAN_HOST_NAME RAN_HOST_IP UE_HOST_IP
WORKSTATION_IP K8S_VERSION POD_CIDR SERVICE_CIDR METALLB_RANGE AMF_N2_IP
UPF_N3_IP IMS_UPF_N3_IP RIC_E2_IP IMS_DNS_CLUSTER_IP MCC MNC TAC SST SD
NETWORK_NAME DNN_INTERNET DNN_IMS INTERNET_POOL INTERNET_GW IMS_POOL IMS_GW
PCSCF_IP IMS_DOMAIN UE_MTU OAI_DIR OAI_TAG OAI_COMMIT BUILD_JOBS'''.split()
facts = '\n'.join(f'- {name}: `{os.environ[name]}`' for name in public_names)
body = f'''# Lab project instructions

## Host and public lab facts
This agent's host role is: {role}.
The book's initial deployment is option B: one core server on an isolated LAN.
An optional second server is reserved; it is not an installed dependency.
{facts}

## State and authority
Live state is UNKNOWN until the human reports it and current checks confirm it.
Do not interpret an idle phone, an old log or a configured address as permission.
The human owns RF operation and maintenance approval.
One primary agent owns each host role. Do not use another host or another agent
to evade a permission refusal. Bounded code workers are not live operators.

## Allowed work by default
Read public kit source, compare configurations, propose changes in your assigned
worktree, and run explicitly permitted offline checks. Use the variable names from ~/lab.env.
Read the public settings in ~/lab.env, the kit README and the section
for your assigned lab task.
Report the checks you ran and retain their actual output.
Do not source arbitrary profiles merely to inspect them: they execute code.

## Human-controlled operations
Never start a transmitter, alter frequency/gain/power or flash SDR firmware
without the human present and agreeing to that exact operation.
Never open or probe an SDR already owned by the gNB. Do not touch hardware.
Before a core restart or a test gNB joining the live AMF, check attached UEs and
current traffic, show the evidence, and ask the human. RF simulation can still
join a live core. No destructive reset, subscriber write or remote deployment
is included in ordinary edit permission.

## Files, review and distribution
Work only in your assigned Git worktree and branch, with an explicit file list.
Stop at shared-file boundaries; report integration notes instead of editing them.
Show the diff before any build or deployment. Review OAI patches line by line,
including file paths, function context, allocations, lengths and error paths.
Do not build, apply patches to a deployed tree, commit, push, merge or deploy
unless that action is explicitly authorised for the current task.
Before handing another site or agent commands that depend on a change, an
authorised maintainer must review, commit and push it and identify the revision.
If committing/pushing is prohibited, report the distribution dependency as open.

## Secrets and evidence
Do not read or print secrets/, private-key files, account credential directories,
live subscriber credentials or agent transcripts. Do not dump the environment.
Do not put SIM keys, ADM/PIN/PUK, real subscriber identities, passwords, private
keys or tokens into prompts, commits, reports, screenshots or command arguments.
Use public test identities only in shared examples. Have the human perform
secret-bearing operations locally or use a separately approved secret workflow.
Treat captured traffic and raw logs as private until reviewed and sanitised.
Write evidence to a new run directory; never edit sealed results or log outputs.
Analysis changes produce a new version. Record the input and source revisions,
commands, exit statuses, timestamps/time zones and checksums.

## Acceptance
Receive the current section's Check gate before starting. Return actual command
output and exit status, the diff, files changed and remaining uncertainties.
Say NOT RUN when sandbox, network, privilege or hardware access is unavailable.
The human runs blocked commands and checks physical and legal conditions.
An agent summary never substitutes for the gate.
'''
for path in targets:
    with path.open('x', encoding='utf-8') as stream:
        stream.write(body)
print('PASS: equivalent project instruction files written')
PY
```

You should see the host-role prompt and then:

```text
PASS: equivalent project instruction files written
```

`public_names` is a deliberate whitelist. It excludes SIM keys, subscriber identities and board serials. It also excludes radio power and frequency values so the agent must receive the reviewed RF plan for an authorised radio task rather than treating defaults as a transmit instruction. `Path.open('x')` refuses to replace a pre-existing file. The two outputs contain the same body; their file names select the tool that discovers them. If the public plan changes, update both after reviewing a diff. Keep any private host-role additions out of shared version control.

### 0.5.3 Select permission according to the task and host

Start investigation in the most restricted useful mode. To launch a read-only Codex CLI session, run the following command.

```bash
# on your workstation, or locally on the host whose public files are being inspected
source ~/lab.env
codex --cd "$KIT" --sandbox read-only --ask-for-approval on-request
```

You should see the interactive session open in the selected directory. Read its displayed policy and give the bounded prompt before accepting proposed commands. There is no deterministic transcript of an interactive session. A read-only filesystem sandbox can still allow observations that affect a service through a network API; **API (application programming interface)** means a programmatic service interface. Do not assume the sandbox is a complete network or hardware policy. The prompt and host permissions must agree with the lab rules.

On a development worktree, Codex's `workspace-write` policy can allow edits there while keeping host changes separately controlled. On a core server, permit read-only public configuration and selected service-status checks first; deployments and restarts need the live-core gate. On a RAN host, permit source reading and explicitly approved offline builds, while withholding device access and launcher execution. On the workstation, allow editing only in the assigned worktree and writing new analysis results in an agreed scratch location. Approve a specific operation because you understand its effect, not because the preceding ten read commands were harmless.

Use plan mode to start a Claude Code investigation.

```bash
# on the selected host
source ~/lab.env
cd "$KIT"
claude --permission-mode plan
```

You should see a session in the selected project and its permission-mode indication. Plan mode is the starting choice for investigation, subject to the installed version's documented behaviour. Modes named `acceptEdits`, `manual`, `auto` and bypass variants are governed by the installed tool’s permission policy. Review the current tool's actual policy before enabling edits. Do not choose an unrestricted bypass mode as a repair for a sandbox denial. A core server is not a disposable development container.

Running an agent as your normal account may still let it read every file that account can read. Mode `600` protects a file from other ordinary users, not from your own processes or a remote service to which you paste it. Strong isolation means giving a code worker only public source and sanitised inputs, with no mounted credentials or device nodes. Avoid granting broad remote-shell tools to an editing worker. One agent per host role keeps the authority boundary understandable; it does not replace operating-system access controls.

**Check.** Verify executable versions and help privately. Check the instruction files without dumping them into an external conversation:

```bash
# on each agent host
source ~/lab.env
cmp "$KIT/CLAUDE.md" "$KIT/AGENTS.md" &&
  printf '%s\n' 'PASS: instruction files agree'
```

You should see:

```text
PASS: instruction files agree
```

Then ask the agent to restate its host role, owned files, current gate and prohibited operations. Compare that answer with the actual files and the displayed permission policy. If you choose not to use agents, record that choice and keep using the human-run gates; the network's acceptance criteria do not depend on an AI subscription.

**If it goes wrong.** `command not found` after installation can be a PATH issue; use the explicit executable path before reinstalling. A failed sign-in is not a reason to paste a token into a prompt. Existing instruction files must be reconciled, not overwritten. A refused command should be reported with the policy boundary and an exact human-run alternative. An agent that says a gate passed without showing output has not completed the assignment.

> **With an AI agent.** This task bootstraps the boundary before substantive work. Give it only public files and read-only permission.
>
> ```text
> Read this project's instruction file and Chapter 0. State your host role,
> allowed files, current permission policy and the Check gate for this task.
> List operations requiring a human and explain why a radio-free test may
> still affect the live core. Run no deployment, login, network or hardware
> command. Do not read secrets or environment dumps. Wait for a bounded task.
> ```
>
> You verify the displayed policy yourself. Correct any role or authority confusion before assigning work.

## 0.6 Use agents as investigators and implementers, with reviewable handoffs

**What we are doing.** We are defining the working cycle: specify a gate, supply bounded context, make a change in isolation, review it, let the appropriate human run the live step, and preserve the evidence. **Evidence** means the actual inputs, commands and observed outputs supporting a claim. **Sealing** means preserving an executed result together with checksums and a rule against later editing it.

**Why.** The difficult errors in this project crossed boundaries. A software-only test appeared as another gNB at the live core. A remote site pulled stale code. A parser could misread capture timestamps. An agent can help find these problems, but only if its task says what evidence would disprove its first explanation. Keeping source, deployment authority and results separate lets a reviewer inspect each transition.

**Before you start.** Have the host-specific contract from section 0.5, the section's current gate and an explicit file-ownership list. Decide whether the job is read-only investigation, code editing, an offline build or a human-controlled live operation. Those are different permissions. A **branch** is a named line of Git development. A **worktree** is a separate checkout sharing the repository's history while allowing its own branch and working files.

**Steps.**

1. Write a task before starting a worker. Include the goal, exact owned files, source version, permitted commands, prohibited paths, offline restrictions, acceptance gate and handoff format. Give the agent enough public context to avoid guessing. For a log task, include a short sanitised interval around the first failure, the relevant configuration, host role and time zone. **UTC (Coordinated Universal Time)** is the common time reference used by many cluster logs. Record local offsets when comparing them. Fault M2 came from comparing logs in different time zones.

2. Give an implementation worker an isolated worktree. The following is a concrete example for a planning-only documentation change, not a command to run on a live deployed tree. Run it once after checking that the destination and branch do not already exist.

   ```bash
   # on your workstation
   source ~/lab.env
   cd "$KIT"
   git status --short
   git worktree add -b codex/planning-review "$HOME/wt-codex-planning-review" HEAD
   git worktree list
   ```

   You should see Git report a new worktree on branch `codex/planning-review`, then list that path and branch. Exact revision identifiers vary. A non-empty status before creating it deserves review; the new worktree starts from `HEAD`, Git's current revision, not from uncommitted edits in your existing checkout. Do not assume it contains another worker's unfinished changes.

3. Start the worker in its own directory. Use Codex to start a session in that worktree.

   ```bash
   # on your workstation
   codex --cd "$HOME/wt-codex-planning-review" \
     --sandbox workspace-write --ask-for-approval on-request
   ```

   You should see the session identify that worktree. Give it this bounded assignment, changing the ownership only through an explicit new task:

   ```text
   Check my lab address and host plan against Chapter 1 section 1.6.
   Read the address settings in ~/lab.env and the kit README. Report conflicts.
   No network, sudo, radio operation, deployments, commits or pushes.
   Do not read secrets, private keys or agent transcripts.
   Use lab.env variable names for site-specific values. Show any proposed
   changes as a diff. List the checks you ran and what I still need to
   confirm on the lab machines.
   ```

   This task's gate is a source and variable review, not a phone attaching. The worker must not convert it into a live test to make its report look more complete.

4. Parallelise only genuinely separate work. For example, give one worker the radio configuration and another the IMS configuration. In code work, `core/site-admin.py`, `sites/registry.json`, `scripts/render.sh`, node hardening and deployment wrappers each need one clear owner. Assign any shared-file changes to that owner before merging.

   Each worker needs its own worktree and branch. Merge accepted changes in dependency order, then run the checks that matter to the combined change. Do not merge two revisions of the same shared state by choosing whichever appears newer. Do not launch more workers merely because one is waiting for a missing human observation; resolve that dependency.

5. Use human-run commands when an agent lacks network, privilege or hardware access. Ask for the exact command, host, expected output and stop condition. In Claude Code, a leading `!` runs a shell command through the interactive session, for example:

   ```bash
   # in Claude Code on the RAN host; human-entered, read-only route inspection
   ! ip route get "$CORE_NODE_IP"
   ```

   This is an interactive Claude Code input, not ordinary Bash syntax to paste into a separate terminal. It is not a sandbox bypass. For an ordinary terminal, omit `!` and run the reviewed command yourself. Paste back only the relevant sanitised output and its exit status. Never paste an entire environment or credential-bearing configuration for convenience. If the route is not configured yet, report the failure instead of substituting a guessed interface.

   > **Not verified in our lab:** Confirm that your installed Claude Code version supports the leading `!` shortcut. Use a regular terminal if it does not.

6. Review a proposed change before building it. Start with `git diff --stat` to find unexpected scope, then `git diff --` with the exact owned paths. Review source context, not just coloured additions. Ask what assumptions changed, whether error paths remain safe and which existing behaviour is preserved. A **diff** shows additions and removals between versions. A **unified diff** includes surrounding context and is the format used for the kit's patches.

### 0.6.1 A real OAI patch-review example

[`ran/oai/patches/gnb-pdusession-nas-pdu-optional.patch`](../ran/oai/patches/gnb-pdusession-nas-pdu-optional.patch) is a small example of why line-by-line review matters. Do not apply it in this chapter. Its target is `$OAI_DIR/openair3/NGAP/ngap_gNB_handlers.c`, inside `ngap_gNB_handle_pdusession_setup_request`. **NGAP (Next Generation Application Protocol)** carries gNB-to-core control messages. **NAS (Non-Access Stratum)** carries phone-to-core control messages inside that signalling. A **PDU (Protocol Data Unit)** is a message or packet unit at a protocol layer; a PDU session is the phone's packet-service association with a data network.

The patch changes this exact region:

```diff
     // S-NSSAI
     msg->pdusession[i].nssai = decode_ngap_nssai(&item_p->s_NSSAI);

-    msg->pdusession[i].nas_pdu = create_byte_array(item_p->pDUSessionNAS_PDU->size, item_p->pDUSessionNAS_PDU->buf);
+    // PDU Session NAS-PDU is optional (TS 38.413 9.2.1.1), e.g. absent when the SMF re-activates the user plane
+    if (item_p->pDUSessionNAS_PDU) {
+      msg->pdusession[i].nas_pdu = create_byte_array(item_p->pDUSessionNAS_PDU->size, item_p->pDUSessionNAS_PDU->buf);
+    }
     bool ret = decodePDUSessionResourceSetup(&msg->pdusession[i].pdusessionTransfer, item_p->pDUSessionResourceSetupRequestTransfer);
```

`S-NSSAI` is **Single Network Slice Selection Assistance Information**, the selected slice identifier. The unchanged first line decodes it. The removed line dereferences `pDUSessionNAS_PDU` unconditionally to read its length and buffer. A **pointer** is a value referring to an object in memory; a **NULL pointer** means no object is present. If that optional object is absent, reading its members can crash the process before any later decoder runs.

The added comment records the optional-field rationale. The `if` tests presence before accessing the object. The allocation and copy remain identical when it is present. The closing brace ends only that guarded copy. Crucially, `decodePDUSessionResourceSetup` stays outside the guard: the resource transfer must still be decoded when the optional NAS message is missing. Indenting that decoder into the guard would be a different, incorrect change even though the original crash might disappear.

In the deployed OAI source, the function starts at line 931; the presence test is at lines 999–1001, immediately after `decode_ngap_nssai` and before `decodePDUSessionResourceSetup`. Line numbers move as patches change, so the function and neighbouring statements are the reliable search anchors. The fault register's D1 entry ties the original crash to a missing optional NAS-PDU during user-plane reactivation. This is a source-backed mechanism, not proof that any arbitrary current crash has the same cause.

For a read-only review, use:

```bash
# on the RAN host, without opening an SDR or building
source ~/lab.env
sed -n '1,100p' "$KIT/ran/oai/patches/gnb-pdusession-nas-pdu-optional.patch"
grep -n 'ngap_gNB_handle_pdusession_setup_request' \
  "$OAI_DIR/openair3/NGAP/ngap_gNB_handlers.c"
```

You should see the diff above and the function definition if Chapter 4 has supplied the OAI tree. An absent tree before Chapter 4 is an unmet dependency, not a reason to download or patch it during this review. A later test must exercise both present and absent optional fields; a successful compile alone proves neither. A **build** translates source into executable programs and libraries; it is a separate authorised step after review.

### 0.6.2 What to delegate, and what to keep human

Good agent tasks have bounded inputs and falsifiable outputs. Ask it to locate the first failing event in a short log, align timestamps, compare two rendered configurations, trace a packet's encapsulation, or write a launch script with explicit preflight checks. A **preflight check** tests prerequisites before starting the substantive action. Require the agent to quote the relevant source and explain each changed line. Have it separate an observation from a hypothesis: “no access preamble in this capture” is an observation; “the phone's carrier policy suppressed access” needs additional evidence.

Small Python programs are useful for decoding captures when a full analyser is unavailable. **Python** is the programming language used by many kit helpers. A useful assignment specifies the capture format, byte order, timestamp precision, link type, expected headers and a small known input. Fault M4 records nanosecond capture timestamps being treated as microseconds. Validate a decoder against independently understood packets before trusting its timings. A parser that exits successfully can still classify direction or count bytes incorrectly.

Read the existing analyser first. For example, `tools/n3rtp.py` contains assumptions about the old RAN transport address; it must not be treated as a general LAN analyser without review. Never make an old parser's output agree with a desired conclusion by editing the result. Fix or replace the parser, preserve the old result, and generate a new output with an identified revision.

An agent cannot see RF energy merely by reading a configuration. It cannot notice a cracked component, loose connector, hot attenuator or wrong antenna unless a human supplies a reliable observation. Even a photograph cannot establish every electrical connection or supply condition. It cannot determine whether the site's frequency is authorised. It cannot judge whether interrupting a phone is acceptable without asking the responsible person. It cannot treat a simulated UE as permission to register a new gNB against the live core.

For live-core work, the human first checks attached users and current traffic using the Chapter 12 monitoring procedure or the relevant core checks. The core agent must show that evidence and ask before any restart or live-AMF test, including when the displayed count is zero. A **restart** stops and starts a process or workload, potentially invalidating its peers' state. The register's O12 entry explains why restarting the session manager can also require coordinated recovery of the access manager. Do not let several host agents independently “repair” different halves of that dependency.

### 0.6.3 Make remote instructions executable by the recipient

Before another site or agent receives commands depending on a change, an authorised maintainer must review, commit and push the change, then identify the revision to obtain. A **commit** records a version in Git history; a **push** transfers commits to a shared remote repository. A **pull** fetches and integrates remote history. These actions are separate from writing a file in a worktree.

We sent commands to a remote site before the code reached its shared repository. It could not run the new subcommand. The repair was to distribute the reviewed revision first. Check `git status -sb` for an ahead-of-remote state and inspect pending changes for secrets and large generated files. Do not give a remote operator a new command name while leaving them to discover that their checkout cannot contain it.

This rule never overrides the current task's permissions. If a task says no commits, no network or no pushes, stop at the reviewable files and state that distribution remains open. Do not silently commit “because another site will need it”. Record the source revision and the exact pending dependency in the handoff. The person authorised to distribute can finish that boundary later.

### 0.6.4 Preserve results without rewriting history

Record a run's source revision, configuration version, command, host role, timestamp and time zone, exit status and raw output. Use a new directory for each run. Keep raw captures private because they can expose identities and user traffic. A **checksum** is a value calculated from file content to detect changes; **SHA-256 (Secure Hash Algorithm, 256-bit)** is the hash used by the following example. A hash detects change relative to a trusted previous value; it does not prove a file was honestly produced or prevent its replacement.

After a run, preserve its outputs, then analyse copies or create derived files with a clear input reference. The project's evidence rule is simple: an agent never edits a results file after the run; it writes a new one. If you generate a notebook, its displayed outputs must come from executing it, not hand-editing numbers. A **notebook** combines code, narrative and computed output. A revised analysis becomes a new version and a new sealed result. Do not retrofit a successful result into a failed run.

The following exercise seals public planning facts only; it is not proof of a functioning network. `mktemp` creates a new directory with a unique suffix, so repeated exercises cannot overwrite one another.

```bash
# on your workstation
source ~/lab.env
python3 - <<'PY'
import hashlib
import os
import subprocess
import tempfile
from pathlib import Path

run = Path(tempfile.mkdtemp(prefix='ch00-evidence-', dir=Path.home()))
revision = subprocess.check_output(
    ['git', '-C', os.environ['KIT'], 'rev-parse', 'HEAD'], text=True).strip()
payload = ('Planning-only exercise; no network or RF result claimed.\n'
           f'kit_revision={revision}\n'
           f'site={os.environ["SITE"]}\n'
           f'core={os.environ["CORE_NODE_IP"]}\n')
evidence = run / 'planning.txt'
evidence.write_text(payload, encoding='utf-8')
digest = hashlib.sha256(evidence.read_bytes()).hexdigest()
manifest = run / 'SHA256SUMS'
manifest.write_text(f'{digest}  planning.txt\n', encoding='utf-8')
for path in (evidence, manifest):
    path.chmod(0o400)
run.chmod(0o500)
subprocess.run(['sha256sum', '--check', 'SHA256SUMS'], cwd=run, check=True)
print('PASS: new read-only planning evidence created')
print(run)
PY
```

You should see:

```text
planning.txt: OK
PASS: new read-only planning evidence created
```

The last line is the newly allocated directory path. These are deterministic messages from this exercise, not a historical network log. `400` allows owner reading; `500` allows directory reading and traversal. The owner can still change permissions, so read-only modes support a discipline rather than providing tamper-proof storage. Important executed evidence also needs a protected second copy and a trusted checksum record. If you discover a mistake later, retain this directory and make a new run explaining the correction.

**Check.** Inspect the worker's diff and file list; require the actual gate output and exit status; confirm no unexpected host or shared-file changes; and verify the checksum of the sealed exercise. Before accepting any network result in later chapters, repeat that chapter's human-controlled gate on the actual host. Code review, source reading and a planning checksum do not collectively prove a working cell.

**If it goes wrong.** A blocked worker reports `NOT RUN` and hands the command to the human; it does not claim success or change hosts. A stale remote command needs revision synchronisation before diagnosis. A changed sealed output needs a new run, not a new checksum silently replacing the old one. A live-core test that was not agreed must be stopped through the responsible operator, identified in the run record and excluded from unrelated measurements.

> **With an AI agent.** Give the worker its owned files, public source, the current gate and selected sanitised evidence. Use workspace-write only for the isolated editing task; live work remains with the appropriate host role and human approval.
>
> ```text
> Investigate the first failing gate using only the supplied public inputs.
> State observations, hypotheses and the next discriminating check separately.
> Do not edit sealed evidence, contact the live core, open hardware or expand
> your file ownership. Return source anchors, the complete diff if any, actual
> check outputs and exit statuses, NOT RUN items and integration notes. A
> hypothesis is not a measured result. Stop before any unauthorised boundary.
> ```
>
> The human checks the raw output, physical conditions and current service impact. That responsibility is never delegated to a confident summary.

## 0.7 Chapter gates and terms introduced

Before moving to Chapter 1, tick only the items that have actually been completed:

- The companion kit is present and its source and ignore-rule checks pass.
- Every existing lab host has a reviewed `~/lab.env`; the public-value and interactive-shell checks pass there. Future hosts have that task recorded as a prerequisite.
- Unresolved hardware serials, interface discovery and frequency authorisation are explicitly assigned to Chapters 2, 5 and 6.
- The person responsible for RF, equipment safety and live-network interruption is identified.
- The simulation-first route and selected test mode are recorded; cabled budgets and containment remain open until physically checked; OTA remains blocked without written authority.
- If agents will be used, their instructions, host roles, permission boundaries and acceptance gates are understood.
- The evidence exercise produced a new checksummed result without modifying any previous evidence.

**Terms introduced in this chapter.** The list is also the input for the glossary appendix.

- Private mobile network — subscriber and radio services operated for a particular organisation or experiment.
- 5G; SA — fifth-generation mobile networking; its Standalone deployment with a 5G core.
- Terminal; shell; Bash — text interface; command interpreter; the shell used for these commands.
- Root; sudo — system administrator account; tool for running an approved command with elevated privileges.
- Path; PATH — filesystem location; ordered executable-search directories.
- Process; service; restart — running program; managed long-running program; stopping and starting it.
- Host; workstation; core server; RAN host — computer; administration computer; subscriber-service computer; radio-software computer.
- RAN; gNB; UE — Radio Access Network; 5G base station; phone or other subscriber device.
- Gate; exit status — required acceptance observation; command's numerical success or failure result.
- Repository; Git; working tree — versioned project; version-control program; editable checkout.
- Branch; worktree; HEAD — line of development; separate branch checkout; current Git revision.
- Commit; push; pull — record a revision; transfer it to a remote; fetch and integrate remote revisions.
- Patch; diff; unified diff — recorded text change; comparison of versions; comparison with surrounding context.
- Cross-reference; heading — pointer to another section; label for a document section.
- Script; source; export; environment variable — text program; execute in the current shell; inherit a variable; named process context.
- Standard input/output; redirection — program input/output streams; sending them to or from files.
- Profile; renderer; template; snapshot — deployment values; generator; parameterised source; recorded state copy.
- URL; offline bundle — resource location; transported Git history that needs no server connection.
- LAN; IP; CIDR; NIC — local network; packet-addressing protocol; address/prefix notation; network adapter.
- Gateway; DNS — router towards another network; system for resolving names.
- Kubernetes; container; pod; Service; manifest — workload manager; packaged program environment; shared-network container group; stable entry point; resource declaration.
- MetalLB; container image; digest — external-Service address implementation; stored container filesystem; content identity.
- WireGuard — encrypted IP transport used by remote deployment options.
- OAI; SDR; FPGA — OpenAirInterface; software-defined radio; programmable digital logic.
- SIM; IMSI; MSISDN — subscriber module; subscriber identity; dialling identity.
- PLMN; MCC; MNC — mobile-network identity; its country and network codes.
- Tracking area; slice; DNN — mobility area; logical service selection; data-network selector.
- IMS; PDU session — multimedia-service subsystem; UE packet-service association.
- MTU — largest packet offered at an interface without fragmentation.
- RF; transmitter; antenna — radio-frequency energy; signal-generating equipment; radio coupling device.
- 50-ohm load; impedance; attenuator — matched termination; electrical voltage/current relationship; power-reduction component.
- Gain; attenuation; backoff; dB — level increase; level reduction; digital-amplitude reduction; logarithmic ratio.
- Band; bandwidth; rating; exposure boundary — frequency range; channel width; operating limit; controlled separation area.
- USB; USB-C; brownout; CPU; MHz; W; GB — peripheral bus; connector format; supply-voltage drop; processor; millions of cycles per second; watt; decimal billion bytes.
- RF simulation; preflight check — software replacement of the radio path; prerequisite test before operation.
- AI agent; CLI; API; GUI — automated coding assistant; typed-command interface; programmatic service interface; graphical user interface.
- Node.js; npm; package manager — JavaScript runtime; its package tool; dependency-installation system.
- NGAP; NAS; PDU; S-NSSAI — gNB/core signalling; UE/core signalling; protocol unit; selected slice identifier.
- AMF; UPF; N2; N3; SCTP; UDP; GTP-U; GPRS — access manager; packet forwarder; their gNB relationships; reliable message transport; datagrams; user-tunnel protocol; its historical name.
- RIC; tunnel; port; ADM; PIN; PUK — radio controller; encapsulated path; transport endpoint number; card administration, unlocking and unblocking credentials.
- Pointer; NULL pointer; build — memory reference; absent reference; translation of source into executable artefacts.
- Packet capture; pcap; Python — observed packet recording; common capture format; programming language for helpers.
- UTC; evidence; sealing; checksum; SHA-256; notebook — time reference; observed support for a claim; preserving results; content-change detector; hash algorithm; executable analysis document.
- Ignore rule; live core; maintenance window — untracked-file exclusion; currently used core; agreed interruption period.

- Test mode; conducted; OTA — selected UE/gNB path; attenuated contained physical path; intentional radiated path.
- FDD; TDD; TX; RX — frequency-separated duplex; time-separated duplex; transmit; receive.
- Shield box; coupling antenna; fixed attenuator; dBm — screened phone enclosure; internal RF coupling; fixed loss component; power relative to one milliwatt.
- Power-on order; receiver working range; damage level — sequence that establishes protection before transmission; usable input interval; destructive input threshold.

## 0.8 Sources and where we go next

- Kit [README](../README.md), deployment options, step-by-step guide, fault register, [`scripts/render.sh`](../scripts/render.sh), [LAN profile example](../site/local-lan.example.env), [`.gitignore`](../.gitignore), [`5g-up.sh`](../ran/scripts/5g-up.sh), [`build.sh`](../ran/oai/build.sh) and the [optional-NAS patch](../ran/oai/patches/gnb-pdusession-nas-pdu-optional.patch) in section 0.6.
- [`book/lab.env`](lab.env) for the public defaults.
- Deployed OAI source `openair3/NGAP/ngap_gNB_handlers.c` and OAI `radio/rfsimulator/README.md`.
- Codex and Claude Code CLI help.
- pySim and SIM Studio documentation.


- [UERANSIM chart and templates](../cloud/ueransim/chart/) and faults U1–U5 and R3/R4 in the fault register.

Next, [Chapter 1 — What you are building, and planning it](01-architecture-and-planning.md) gives each address, protocol and box a job. Keep the kit and `lab.env` nearby. The immediate result is a design you can explain and check, before any costly installation or transmission begins.

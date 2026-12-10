# Lesson 0 — Start here

This crash course is the fast route through the netLabs!UG Open RAN 5G SA testbed. It gives you the mental model, the shortest command path that works, and a pointer to the full build manual (“the manual”) wherever you want more detail. The manual explains every line, every fault we hit and every test mode. This course keeps only what you need to learn quickly and get a network running.

**You will have, at the end:** a working **5G SA (Standalone)** network in simulation: a 5G core on Kubernetes, an OpenAirInterface base station and a software phone that registers and sends packets. You will know where each O-RAN unit (CU, DU, RU) lives in it, and the route to a real radio, a real phone and a RAN Intelligent Controller.

**Time:** plan two working days for Lessons 1–4 if the machines are ready. These are planning allowances, not measured times. Downloads and the OAI compile take most of it.

## 0.1 The route

Table 0-1: The lessons, what each gives you, and where the manual covers it in full.

| Lesson | You will have | Radio needed? | Manual chapters |
|---|---|---|---|
| 1. The big picture | The 5G SA and O-RAN model, where every unit runs here, and the Kubernetes pod map | No | 1 |
| 2. The lab in a day | Two hardened Ubuntu machines and a one-node Kubernetes cluster | No | 0, 2 |
| 3. The core and a first subscriber | Open5GS running, subscribers added, a simulated phone pinging through the core | No | 3 |
| 4. gNB and UE in simulation | OAI built; an OAI base station and software UE registered and sending packets | No | 4 |
| 5. Real radio, SIM and phone | The path to an SDR cell and a commercial phone, with the safety rules | Yes | 5, 6, 7, 8 |
| 6. The O-RAN part | A near-RT RIC receiving E2 measurements from your gNB | No (simulation) | 10 |
| 7. Calls, sites and operations | Voice and SMS, more sites, monitoring and the daily checks, in outline | Optional | 9, 11, 12 |
| 8. Cheat sheets | Commands, addresses, the top faults and a short glossary | No | Appendices B, C |

Lessons 1–4 need no radio at all. Do them first, even if your SDR is on the desk. Every later step reuses what they prove.

## 0.2 What you need

- **A core server.** x86-64, at least 8 cores, 16 GB RAM, an SSD and wired Ethernet (manual section 1.8.1).
- **A RAN host.** x86-64 with AVX2, at least four fast cores, 16 GB RAM and an SSD with at least 50 GB of space (manual section 1.8.2). AVX2 is a set of processor instructions the radio code needs. Our OAI builds took about 4 GB and needed the 16 GB to compile with eight parallel jobs.
- **A workstation** for SSH and the browser.
- **A lab LAN** with a router at `10.10.0.1`, so the book's default addresses work unchanged (manual section 2.1).
- **Ubuntu Server 24.04** on the core server and the RAN host (manual section 2.2).
- **Internet access** for packages, container images and the OAI source.
- **The companion zip** (`netlabs-open-ran-book-2026.12.zip`), which holds this course, the manual and the kit.

You can learn on one machine instead of two (manual section 1.6.3, option C), but the commands here assume the default two-machine layout.

## 0.3 Get the kit and load the variables

The **kit** is the git repository of scripts, charts and configuration that the book drives. **`lab.env`** is one file of shell variables holding every address, identity and name. Every command in this course uses those variables, so on the default lab the commands work unchanged once you have made the few settings in section 0.3.

1. Unpack the zip and put the kit in your home folder:

   ```bash
   # on your workstation
   read -r -p 'Absolute path to the companion zip: ' KIT_ZIP
   mkdir -p "$HOME/netlabs-open-ran"
   unzip -n "$KIT_ZIP" -d "$HOME/netlabs-open-ran"
   read -r -p 'Absolute path to the extracted edition directory (contains START-HERE.md): ' KIT_EDITION
   export KIT_GIT_URL="$KIT_EDITION/netlabs-ug-5g.bundle"
   git clone "$KIT_GIT_URL" "$HOME/netlabs-ug-5g"
   ```

   The bundle is the same repository as the zipped folder, in a form git can clone offline. Lesson 2 copies it to the core server and the RAN host once SSH works.

2. Install `lab.env` and load it in every shell:

   ```bash
   # on the workstation, then on the core server and the RAN host
   test ! -e ~/lab.env &&
     install -m 600 ~/netlabs-ug-5g/book/lab.env ~/lab.env
   grep -qxF 'source ~/lab.env' ~/.bashrc || printf '\n%s\n' 'source ~/lab.env' >> ~/.bashrc
   source ~/lab.env
   printf 'site=%s core=%s ran=%s plmn=%s/%s\n' \
     "$SITE" "$CORE_NODE_IP" "$RAN_HOST_IP" "$MCC" "$MNC"
   ```

   You should see:

   ```text
   site=mylab core=10.10.0.11 ran=10.10.0.50 plmn=001/01
   ```

3. Open `~/lab.env` and read the lines marked `>>> CHANGE`. Set `KIT_GIT_URL` to the bundle's absolute path, which you can print with `printf '%s\n' "$KIT_EDITION/netlabs-ug-5g.bundle"` in the same shell as step 1. Lesson 2 uses it. On the default lab LAN the only other values to set now are for your own network: `LAB_DNS` if your network blocks outside DNS, and `LAB_NTP` if it blocks outside time servers. The SDR serial waits until Lesson 5. You do not set the network interfaces: `lab.env` finds `CORE_IF` from the core server's default route and `RAN_IF` from the RAN host's route to the core. Lesson 2 checks both before it writes a network file. If a machine also has Wi-Fi, make sure they name the wired port.

## 0.4 Four rules that are not optional

1. **Never transmit without written authorisation.** The band and power you transmit at must be authorised for your site by your national regulator. Get that in writing first. Lessons 1–4 and 6 transmit nothing.
2. **Respect a live core.** A simulated gNB still joins the real AMF. Before you start a test gNB or restart a core function on a core that real phones use, check for attached phones and agree a quiet window with whoever owns it.
3. **Keep secrets out of shared places.** SIM keys, passwords and private keys never go into chat, prompts, screenshots or git. The book uses only the public Open5GS test keys.
4. **Pass each gate before moving on.** Every step ends with a check and the exact output to expect. If the output differs, stop and fix that step. Later steps cannot repair an earlier failure.

## 0.5 How to read the commands

- The first comment in each command block names the machine: `# on the core server`, `# on the RAN host` or `# on your workstation`.
- “You should see” shows the output that proves the step worked.
- Variables such as `$AMF_N2_IP` come from `~/lab.env`. Their defaults are listed in Lesson 8.
- “Manual §3.7” means section 3.7 of the full build manual, in the same zip.
- Copy commands from the Markdown files in the kit (`book/crash-course/`) or from the Word file. Some PDF viewers change dashes, quotes or spaces when you copy, and a changed `--` breaks a command.

> **With an AI agent.** An AI coding agent (Claude Code, Codex or similar) is a good tutor and reviewer for this course. Run it in read-only or plan mode first. Give it the lesson and the gate output, and ask it to explain the first failure. Do not let it start transmitters, restart a live core or read your `secrets/` folder. Manual Chapter 0 gives a complete instruction file for each machine.

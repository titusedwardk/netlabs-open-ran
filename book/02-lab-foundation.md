# Chapter 2 — Lab foundation: machines, OS, cluster and transport

```bash
# on every host, in every terminal
source ~/lab.env      # every terminal, every host, every chapter
```

At the end of this chapter you will have named, reachable, hardened machines and working networking and storage in **Kubernetes**, the system that manages container workloads. Its **cluster** is the group of managed machines. You will also have a checked path from the radio host to the future core. Nothing in this chapter transmits radio signals. The core applications arrive in Chapter 3. Building the radio software starts in Chapter 4.

Allow one working day for a first build, including installation and reading. This is a planning allowance, not a measured installation time. A slow package mirror, firmware work or a second node can extend it. You need a workstation, a router, an Ethernet switch, cables, a core server and a separate radio host. Have a monitor and keyboard, or a trusted remote console, available for each server. Keep the radio disconnected while installing the operating system. A second core server is optional. The kit recommends at least eight processor cores, 16 GB of memory, an **SSD (solid-state drive)** with no rotating disk, and gigabit Ethernet for the core; the radio needs fast **x86-64**, the 64-bit processor architecture used here, and **AVX2 (Advanced Vector Extensions 2)**, instructions for processing several arithmetic values together. A **GB (gigabyte)** is a decimal billion bytes; gigabit Ethernet carries up to a billion link bits per second before overhead. Section 2.10 explains those requirements.

Read [Chapter 0 — Before you begin](00-before-you-begin.md) and [Chapter 1 — What you are building, and planning it](01-architecture-and-planning.md) first. Their conventions and planning decisions apply, but this chapter defines its own terms so that it can also be used at the bench. Cross-references to later chapters use their titles rather than inventing subsection numbers before those chapters are assembled.

A **host** is a computer running an operating system. The **OS (operating system)** controls its processors, memory, disks and interfaces. Its **kernel** directly manages hardware and process resources. A **gate** is the required acceptance observation for a step; an **exit status** is a command's numeric success or failure result. A **workstation** is the computer from which you administer the lab. The **core** is the network software that authenticates devices and carries their sessions. The **RAN (Radio Access Network)** connects devices over radio to that core. The RAN host will run a **gNB (next-generation Node B)**, the 5G base station, using **OAI (OpenAirInterface)**, the radio software. A **UE (User Equipment)** is a phone, modem or software device using the mobile network. An **SDR (software-defined radio)** turns computer-generated samples into radio signals and received radio signals into samples.

The default build is deployment **Option B**: the core and RAN host share one isolated **LAN (Local Area Network)**. Section 2.12 gives the complete **Option A** alternative: a remote RAN host reaches the core through **WireGuard**, an encrypted IP tunnel. Do not build the later distributed cluster merely because the repository's current-state page describes it. Chapter 11 covers that expansion.

## 2.1 Cable and address the lab

**What we are doing.** Build a small network whose behaviour we control. A **router** forwards packets between networks. A **switch** forwards Ethernet frames between local ports. **Ethernet** is the wired link technology used here. An **IP (Internet Protocol) address** identifies an interface for packet delivery; this chapter uses its IPv4 form. A **subnet** is an address group that hosts can reach directly. **CIDR (Classless Inter-Domain Routing)** writes an address and prefix length together: `10.10.0.0/24`. Its `/24` fixes the first 24 address bits. A **route** selects where a packet is sent next. **ICMP (Internet Control Message Protocol)** carries diagnostic messages, including the echo requests/replies used by `ping`. A **gateway** is the router used to reach addresses outside the local subnet. **DNS (Domain Name System)** maps names to information including addresses; a **resolver** answers or forwards those queries. **DHCP (Dynamic Host Configuration Protocol)** leases host network configuration dynamically.

**Why.** Radio troubleshooting becomes much easier when the computer network is predictable. The kit's local example deliberately keeps node addresses and service addresses on one LAN. There is no **tunnel**, a path carrying one packet inside another, no remotely managed router and no dependency on an organisation's private address plan. A **Service**, in Kubernetes, is a stable network entry point for selected workloads; its details follow in section 2.8. A **pod** is the group of containers sharing a network identity that Kubernetes schedules. A **container** isolates a program's environment while sharing the host kernel. The lab router can use an existing Internet connection upstream while keeping the lab downstream separate. **NAT (Network Address Translation)** lets private source addresses share an upstream address. Internet access is needed for package and container-image downloads; it is not evidence that the private 5G network already works.

**Before you start.** Have the machines and cables from Chapter 1, the kit at `$KIT`, and `~/lab.env` on the workstation. A **shell** is the command interpreter; **source** executes a file in the current shell. **Export** makes a shell variable available to child programs. Thus `lab.env` must be a file you trust. Do not paste a stranger's environment file into a privileged terminal.

Two additional book variables record the router's DHCP interval. Add these assignments to `~/lab.env` on each host; they do not configure the router automatically:

```bash
# on each host
source ~/lab.env
: "${LAB_DHCP_START:=10.10.0.150}"
: "${LAB_DHCP_END:=10.10.0.199}"
export LAB_DHCP_START LAB_DHCP_END
```

You should see:

```text
No output; the two variables describe the planned dynamic-address interval.
```

**Steps.**

1. Connect the router's lab-side port to the switch. Connect the workstation, core server and RAN host to that switch. Connect the optional second server there too. Connect only the router's upstream port to the existing Internet network. Do not bridge the switch back to the upstream LAN with another cable. Label both ends of each Ethernet cable with its role. Mark the second server as optional and keep the upstream lead distinct from the lab switch leads. Route the power leads separately and trace them to the intended outlets or UPS feeds. Leave the SDR disconnected at this stage.

2. Give the router's lab interface `$LAB_GW/$LAB_PREFIX`. With the book defaults that is `10.10.0.1/24`. Its downstream network is `$LAB_CIDR`. Use the router's own installation instructions; this book cannot supply button names for an unspecified router. Its local DNS resolver must answer at `$LAB_DNS`, which defaults to the same address.

3. Reserve the addresses already present in `lab.env`: `$CORE_NODE_IP` for `$CORE_NODE_NAME`, `$CORE2_NODE_IP` for the optional `$CORE2_NODE_NAME`, `$RAN_HOST_IP` for `$RAN_HOST_NAME`, `$UE_HOST_IP` for the later software-UE computer, and `$WORKSTATION_IP` for your workstation. A **static address** is configured explicitly rather than borrowed for a limited time. The default addresses are respectively `.11`, `.12`, `.50`, `.60` and `.100` in the lab subnet. Do not use the `.60` address on another machine if Chapter 7 will use it.

4. Configure **DHCP (Dynamic Host Configuration Protocol)**, if wanted for visitors, to allocate only `$LAB_DHCP_START` through `$LAB_DHCP_END`. These default to `.150` through `.199` in the lab subnet; they never assign the fixed node addresses. If you change `$LAB_CIDR`, update both variables to a free interval inside your chosen subnet and apply that interval in the router. Keep **MetalLB**, the Kubernetes component that allocates external service addresses, entirely outside DHCP. `$METALLB_RANGE` defaults to `.240` through `.250`; no router, printer or workstation may own one of these addresses. A DHCP reservation inside that interval is still an overlap. Exclude the whole interval from dynamic allocation.

5. Give the workstation its `$WORKSTATION_IP/$LAB_PREFIX`, gateway `$LAB_GW` and resolver `$LAB_DNS` through its normal network settings. The core and RAN installation steps below use the same plan. Keep a local record of switch-port labels and cable destinations.

The diagram labels the future interfaces precisely. N2 is gNB-to-core control; N3 carries user packets. **SCTP (Stream Control Transmission Protocol)** is the message-oriented transport for **NGAP (Next Generation Application Protocol)**, the N2 control protocol. **GTP-U (GPRS Tunnelling Protocol, User Plane)** encapsulates N3 user packets; **GPRS (General Packet Radio Service)** is the historical name retained in that expansion. GTP-U uses **UDP (User Datagram Protocol)**, which carries individual datagrams. **TCP (Transmission Control Protocol)** supplies a reliable ordered byte stream instead. A **port** is a transport endpoint number: the kit uses SCTP 38412 for N2 and UDP 2152 for N3. **SSH (Secure Shell)** supplies encrypted remote administration on TCP 22. These labels describe traffic that later chapters establish, rather than proving any application is running now.

![Figure 2-1: Physical lab and default LAN address plan](images/diagrams/ch02-lab-layout.svg)
*Figure 2-1: One router and one switch carry the lab LAN. MetalLB addresses belong to services, not to extra computers. The core-facing **N2** control and **N3** user-data interfaces become active in Chapter 3.*

**Check.** From the workstation, after assigning its address:

```bash
# on your workstation
ip -4 route get "$LAB_GW"
ping -c 3 "$LAB_GW"
```

You should see:

```text
A route to the lab gateway through the workstation's wired interface, with source 10.10.0.100 for the defaults.
3 packets transmitted, 3 received, 0% packet loss
```

The first line describes fields to inspect; it is not a captured route from your machine. The ping summary is the success condition. Repeat the check after any cabling change. If your router intentionally disables ping, enable replies on its lab interface for this commissioning gate. Do not assume that an upstream router is your lab gateway merely because it answers.

**If it goes wrong.** No link light means check the cable, switch port and interface state before changing IP routes. Intermittent address conflicts mean compare static assignments and DHCP leases. A silent MetalLB address at this stage is expected: no application Service owns it yet. **ARP (Address Resolution Protocol)** asks which local Ethernet address should receive an IPv4 packet; the MetalLB speaker will answer that question later. It will not turn each service address into a general-purpose host that must answer ping.

> **With an AI agent.** Give the workstation agent the non-secret address plan and a typed cable inventory. Permit read-only inspection. Keep router credentials out of its prompt. Use:
>
> ```text
> Review the Chapter 2 LAN plan against book/lab.env. Check that fixed host addresses, the router, DHCP and the entire MetalLB range do not overlap. Show the route and ping gate output. Do not change a router, connect to hardware or start radio software. Report missing observations separately from failures.
> ```
>
> Accept an address-by-address comparison, not “network looks fine”. You verify the physical cables and router settings.

## 2.2 Install the OS and establish host identity

**What we are doing.** Install Linux, create the administrator and make addressing survive reboots. The **kernel** is the OS component that talks to devices and schedules work. A **hostname** is the machine's local name. **Netplan** describes Ubuntu network configuration in a text file. Its **YAML** format expresses nested settings by indentation. A **NIC (Network Interface Card)** is the network interface, including an integrated Ethernet controller. Its Linux name must be discovered, not guessed from another machine's screenshot.

**Why.** The supported OS depends on the role. `cloud/k8s-base/node-prep.sh` explicitly accepts Ubuntu 22.04/24.04 and Debian 12/13. For this book use Ubuntu Server 24.04 on the local core, or Debian 12 if you already administer Debian. The recorded core used Debian 12 for the original remote nodes and Ubuntu 24.04 for the later physical server. The recorded RAN laptop ran Ubuntu 26.04 with kernel 7.0. `docs/01-deployment-options.md` and the report source corroborate that combination. It is a RAN fact, not permission to put Kubernetes on Ubuntu 26.04 with the current node-preparation script.

`ran/site/bootstrap.sh` advertises Ubuntu 22.04/24.04/26.04 for the portable RAN bundle. Its actual `prepare()` checks the distribution family, x86-64, the C library version and AVX2; it is not a strict release-number whitelist. **glibc** is the GNU C library used by many Linux programs. The portable bundle requires glibc at least 2.35. **containerd** is the container runtime that starts and manages containers; it is separate from a virtual-machine hypervisor. Ubuntu 24.04 on both machines is a reasonable new-build choice because it avoids needing the radio build's Ubuntu 26.04 acceptance change. An **LTS (Long Term Support)** release is maintained for an extended period; that designation does not prove every kit script supports it.

The exact OAI change relevant here is in `ran/oai/snapshot/tracked-changes.diff`, in `cmake_targets/tools/build_helper`, function `check_supported_distribution()`. The deployed source at `$OAI_DIR/cmake_targets/tools/build_helper`, around lines 103–110, contains this context:

```diff
 check_supported_distribution() {
     local distribution=$(get_distribution_release)
     case "$distribution" in
-        "ubuntu24.04") return 0 ;;
+        "ubuntu24.04" | "ubuntu26.04") return 0 ;;
         "ubuntu22.04") return 0 ;;
         "debian11")    return 0 ;;
         "debian12")    return 0 ;;
```

`get_distribution_release()` joins the distribution name and version. The added alternative accepts that exact joined string. `return 0` means success in a shell function; `;;` ends the case branch. This does not install dependencies, repair compiler incompatibilities or change the kernel. `ran/oai/get-oai.sh` applies the snapshot in exact mode, and makes this substitution explicitly in `--patches-only` mode. Do not apply the whole snapshot here: Chapter 4 reviews its other changes and builds OAI. This chapter presents no other OAI patch.

**Before you start.** Identify the installation disk positively; OS installation erases the selected disk. Back up anything needed. Use installation media from the distribution's trusted release process and verify its published checksum using the procedure accompanying that media. Have local console access. Follow the distribution installer for disk and keyboard choices; do not copy a disk name from a different machine.

**Steps.**

1. Install Ubuntu Server 24.04 on the core and a supported Ubuntu release on the RAN host. Use `$CORE_NODE_NAME` and `$RAN_HOST_NAME` as their machine names. Create `$LAB_USER`, whose default is `labuser`, with an individual console password. A **console** is a local or trusted management connection that remains usable when networking breaks. The password is for console login and `sudo`, the tool that authorises selected commands as **root**, Linux's privileged administrator. Do not document the password. Select the **OpenSSH** server package if offered. OpenSSH implements **SSH (Secure Shell)**, authenticated encrypted remote access. Do not enable automatic radio start-up.

2. If the installer created another administrator, create the agreed account from the console before hardening:

```bash
# on each freshly installed machine, from its console
source ~/lab.env
sudo adduser "$LAB_USER"
sudo usermod -aG sudo "$LAB_USER"
getent passwd "$LAB_USER"
```

You should see:

```text
Interactive password/account questions if the user is new, followed by a passwd entry beginning labuser: for the defaults.
```

Skip `adduser` when the account already exists; do not create duplicate accounts. `usermod -aG` appends group membership. Log in as `$LAB_USER` and verify that `sudo -v` accepts the console password. Successful `sudo -v` normally produces no output. Put a trusted copy of the kit and `~/lab.env` in that account's home on each machine before continuing. Transfer reviewed files or clone using the repository access established in Chapter 0.

3. Discover the core NIC while its installer-provided connection still works. This chapter needs one additional host-specific variable, `$CORE_IF`. Store it in `~/lab.env` on every machine after discovering it on the core:

```bash
# on the core server
ip -br link
ip -4 route show default
: "${CORE_IF:=$(ip -o -4 route show default | sed -n 's/.* dev \([^ ]*\).*/\1/p' | head -n 1)}"
export CORE_IF
printf 'Core NIC: %s\n' "$CORE_IF"
test -n "$CORE_IF" && test -d "/sys/class/net/$CORE_IF"
```

You should see:

```text
An UP wired interface, a default route through the lab router, and Core NIC: followed by that interface's name.
```

The final test must exit zero. If several default routes exist, select the physical wired interface in `~/lab.env` yourself after comparing the cable and `ip -br link`. `RAN_IF` already exists in `lab.env`; on the RAN host its route-based discovery must likewise select the cable to the lab. An empty value is a failed discovery, not a valid YAML interface name.

4. On Ubuntu, inspect `/etc/netplan/` before adding a file. If an installer file already configures the same interface, edit that file or move it to a root-only backup directory outside `/etc/netplan/`; do not leave two competing YAML definitions. Preserve unrelated management interfaces. The following is the complete core file, `/etc/netplan/90-lab.yaml`, for a clean one-interface Ubuntu Server installation:

```bash
# on the core server, from its console
source ~/lab.env
test -n "$CORE_IF" && test -d "/sys/class/net/$CORE_IF" || exit 1
cat <<EOF | sudo tee /etc/netplan/90-lab.yaml >/dev/null
network:
  version: 2
  renderer: networkd
  ethernets:
    ${CORE_IF}:
      dhcp4: false
      addresses: [${CORE_NODE_IP}/${LAB_PREFIX}]
      routes:
        - to: default
          via: ${LAB_GW}
      nameservers:
        addresses: [${LAB_DNS}]
EOF
sudo chmod 600 /etc/netplan/90-lab.yaml
sudo netplan generate
sudo netplan try --timeout 120
```

You should see:

```text
netplan generate completes without an error.
netplan try asks you to confirm the configuration before its rollback timer expires.
```

Confirm only after another terminal can reach the server. `network.version: 2` selects Netplan's configuration format. `renderer: networkd` chooses the system service that implements it. `ethernets` contains wired interfaces. `dhcp4: false` prevents a DHCP lease from adding another IPv4 address. `addresses` installs the host address and subnet prefix. The default route sends non-local traffic to `$LAB_GW`. `nameservers.addresses` chooses the local resolver. A **resolver** answers name-to-address queries. The unquoted here-document delimiter deliberately expands the book variables before `tee` writes the file. `tee` is privileged because shell redirection alone would not be.

With defaults, the core's address entry becomes `addresses: [10.10.0.11/24]`. Do not write `$CORE_NODE_IP` literally into YAML. The expected file is a configuration for your machine, not a shell program.

5. On an Ubuntu RAN host attached to the default lab LAN, use the same complete file with these substitutions:

```bash
# on the RAN host, from its console
source ~/lab.env
test -n "$RAN_IF" && test -d "/sys/class/net/$RAN_IF" || exit 1
cat <<EOF | sudo tee /etc/netplan/90-lab.yaml >/dev/null
network:
  version: 2
  renderer: networkd
  ethernets:
    ${RAN_IF}:
      dhcp4: false
      addresses: [${RAN_HOST_IP}/${LAB_PREFIX}]
      routes:
        - to: default
          via: ${LAB_GW}
      nameservers:
        addresses: [${LAB_DNS}]
EOF
sudo chmod 600 /etc/netplan/90-lab.yaml
sudo netplan generate
sudo netplan try --timeout 120
```

You should see:

```text
The same confirmation request; the RAN address is 10.10.0.50/24 for the defaults.
```

On a desktop using **NetworkManager**, a different network configuration service, use `renderer: NetworkManager` rather than switching its existing interface to `networkd` accidentally. Check the existing Netplan renderer first. On Debian 12 Netplan is not guaranteed to be installed: configure the identical static address, prefix, gateway and DNS using the installer's existing network manager. Do not introduce Netplan alongside an active `/etc/network/interfaces` definition for the same NIC.

> **Not verified in our lab:** Confirm the Netplan workflow on your Ubuntu image. On Debian, check the static-address procedure for the network manager installed on your host.

For Option A, the remote RAN's existing Internet connection can remain on DHCP. Do not impose this lab LAN's gateway on a remote site. Its local subnet must not overlap the core LAN, pod, service or tunnel networks. Set `RAN_HOST_IP` to its actual local address and re-discover `RAN_IF`; the gNB itself will bind to the tunnel address.

6. Set hostnames explicitly if the installer did not. On the core run `sudo hostnamectl set-hostname "$CORE_NODE_NAME"`; on the RAN run `sudo hostnamectl set-hostname "$RAN_HOST_NAME"`. **systemd** is the Linux service manager; `hostnamectl` is its hostname management command. Success produces no output. Then update `/etc/hosts` on both machines using the following block. This local file provides names even before DNS is available:

```bash
# on the core server and then the RAN host
source ~/lab.env
sudo cp -a /etc/hosts /etc/hosts.ch02-before
sudo python3 - "$CORE_NODE_IP" "$CORE_NODE_NAME" "$RAN_HOST_IP" "$RAN_HOST_NAME" <<'PY'
from pathlib import Path
import socket, sys
p = Path('/etc/hosts')
rows = p.read_text().splitlines()
names = {sys.argv[2], sys.argv[4], socket.gethostname()}
kept = [r for r in rows if not (r.split('#', 1)[0].split()
        and names.intersection(r.split('#', 1)[0].split()[1:]))]
kept += ['127.0.1.1 ' + socket.gethostname(),
         sys.argv[1] + ' ' + sys.argv[2], sys.argv[3] + ' ' + sys.argv[4]]
p.write_text('\n'.join(kept) + '\n')
PY
hostnamectl --static
getent hosts "$(hostname)"
```

You should see:

```text
core1 on the core, or ran1 on the RAN, for the defaults.
A local hosts entry for the machine's own name; no “unable to resolve host” warning from sudo.
```

The script removes earlier entries for these names and writes an explicit loopback entry plus both lab addresses. It retains unrelated lines, including IPv6 localhost entries. Inspect `/etc/hosts.ch02-before` locally before running it again: that simple backup filename is replaced on a second run. If `cloud-init`, an image initialisation service, manages hosts, node preparation disables its `manage_etc_hosts` rewrite. On the RAN do the same explicitly if `/etc/cloud/cloud.cfg` contains `manage_etc_hosts: true`: change that exact line to `manage_etc_hosts: false`. This is fault P1's prevention.

**Check.** On each machine:

```bash
# on the core server and the RAN host
ip -br -4 address
ip -4 route get "$LAB_GW"
getent hosts "$CORE_NODE_NAME" "$RAN_HOST_NAME"
sudo -v
```

You should see:

```text
The address assigned to this machine, the intended wired route, and hosts entries for core1 and ran1 with the defaults.
No hostname-resolution warning; sudo authentication succeeds.
```

Reboot once through the OS's normal shutdown interface while the console is available, then repeat the gate. This proves persistence, not merely the current kernel state. Do not reboot a machine that already runs other people's sessions.

**If it goes wrong.** P1, `sudo` reporting `unable to resolve host`, means the hostname and local resolution disagree, often because cloud-init rewrote the file. Check both. An unexpected DHCP address means another network file still manages the NIC. A failed `netplan generate` is usually a syntax or indentation problem; fix that before applying. A remote connection lost during `netplan try` is precisely why the console and rollback timer are required.

> **With an AI agent.** Give one agent the core role and a separate agent the RAN role. Provide the existing network file and redacted interface/route output. Allow file drafting in its own worktree; let the human apply network changes from the console.
>
> ```text
> Draft the Chapter 2 static network file for this host using ~/lab.env. Show the existing configuration, the complete proposed file and every difference. Check the interface against ip -br link and the default route. Do not apply networking, reboot, access private keys or start the gNB. Return the exact post-reboot gate commands.
> ```
>
> Check the NIC yourself. An agent cannot infer which cable is safe to disconnect from a hostname.

## 2.3 Prove Internet access, DNS and time synchronisation

**What we are doing.** Check several independent network services and establish a common clock. **DNS (Domain Name System)** converts names into addresses. **UDP (User Datagram Protocol)** sends independent datagrams without establishing a byte stream. **TCP (Transmission Control Protocol)** provides an ordered, reliable byte stream. A **port** identifies a transport endpoint on a host. DNS normally uses UDP port 53, with TCP also available. **NTP (Network Time Protocol)** synchronises clocks, normally over UDP port 123. **Chrony** is the time-synchronisation software we use here. **UTC (Coordinated Universal Time)** is the shared time reference against which logs can be compared.

**Why.** Working web downloads do not prove UDP reachability. One failed DNS query does not prove that UDP is blocked. In one lab test, a wired network blocked outside DNS but answered NTP, STUN and QUIC probes. A wireless network blocked more of those services while still answering others. An earlier conclusion that all outbound UDP was blocked was too broad. The correct description names the segment, destination, service and observation. **STUN (Session Traversal Utilities for NAT)** lets an endpoint discover information about its translated UDP path. **QUIC** is a transport protocol carried over UDP, often on port 443. A reply from one is evidence about that path alone.

Log alignment matters because the RAN and core record different ends of the same event. NTP is not a precision frequency or sample-clock reference for an SDR. Those radio-timing questions belong in later chapters. Here we need sane OS clocks for logs, package verification and certificates. A **certificate** binds an identity to a public key under a trusted issuer; wildly wrong time can make a valid certificate appear expired or not yet valid.

**Before you start.** The address and gateway gate passes. Add this chapter's extra time-server variable to `~/lab.env` on every machine. Use the network's approved local NTP service if it provides one. The default below names an outside service; reachability must be tested:

```bash
# on each host
source ~/lab.env
: "${LAB_NTP:=ntp.ubuntu.com}"
export LAB_NTP
getent ahostsv4 archive.ubuntu.com
sudo apt-get update
sudo apt-get install -y dnsutils chrony
```

You should see:

```text
At least one IPv4 result for the archive name; apt completes without resolution, signature or download errors.
The dnsutils and chrony packages install successfully.
```

Do not copy the resolved outside addresses into the book or an issue. The local resolver is `$LAB_DNS`; if the upstream network forces a particular resolver, configure the router to forward to it and keep hosts using the lab resolver, or change `LAB_DNS` consistently. Do not bypass the network policy by substituting an arbitrary public resolver.

**Steps.**

1. Compare local DNS, an outside DNS service, and DNS over TCP. These are diagnostic requests, not resolver configuration changes:

```bash
# on the core server and the RAN host
dig @"$LAB_DNS" archive.ubuntu.com A +time=2 +tries=1
dig @dns.google archive.ubuntu.com A +time=2 +tries=1
dig @dns.google archive.ubuntu.com A +tcp +time=2 +tries=1
```

You should see:

```text
The local query has status: NOERROR and an answer section.
The outside UDP and TCP results may differ; record their actual status or timeout separately.
```

The local query is the gate. The outside comparisons are measurements, so a timeout is a recorded outcome, not the expected success line. `+time=2` limits the wait for a reply; `+tries=1` limits retries. `+tcp` deliberately changes the transport. The destination name `dns.google` itself must first resolve through the working system resolver. If that fails, you have not tested outside UDP at all.

> **Not verified in our lab:** Confirm that each external DNS, NTP or STUN endpoint still answers the probe before drawing conclusions about your network.

2. Probe two STUN services using an unprivileged Python socket. This sends a small binding request to each named service and validates the response type and transaction identifier. It does not send a random datagram and declare success merely because `send()` accepted it:

```bash
# on the core server and the RAN host
python3 - <<'PY'
import os, socket, struct
for host, port in [('stun.cloudflare.com', 3478), ('stun.l.google.com', 19302)]:
    transaction = os.urandom(12)
    request = struct.pack('!HHI12s', 1, 0, 0x2112A442, transaction)
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(3)
            sock.connect((host, port))
            sock.send(request)
            reply = sock.recv(2048)
        good = (len(reply) >= 20 and reply[:2] == b'\x01\x01'
                and reply[4:8] == request[4:8] and reply[8:20] == transaction)
        print(host, port, 'REPLY' if good else 'UNEXPECTED_REPLY')
    except OSError as error:
        print(host, port, 'NO_REPLY_OR_LOOKUP_ERROR', type(error).__name__)
PY
```

You should see:

```text
One labelled result for each service, either REPLY, UNEXPECTED_REPLY or NO_REPLY_OR_LOOKUP_ERROR.
```

This is a diagnostic matrix, not an all-pass test. Keep both outcomes even if only one responds. A connection-refused error, a lookup failure and a timeout are different observations. A genuine WireGuard handshake in section 2.12 remains the decisive test for that endpoint. QUIC was useful in our historical diagnosis, but this chapter does not pretend that an empty UDP/443 probe tests QUIC correctly.

3. Configure Chrony to use the chosen NTP source. First inspect the existing active source directives, then replace just those directives. Keep a backup. This command is for the distribution package's `/etc/chrony/chrony.conf`:

```bash
# on each host
sudo sed -n '/^[[:space:]]*\(pool\|server\|peer\|sourcedir\|confdir\)[[:space:]]/p' /etc/chrony/chrony.conf
sudo cp -a /etc/chrony/chrony.conf /etc/chrony/chrony.conf.ch02-before
sudo python3 - "$LAB_NTP" <<'PY'
from pathlib import Path
import sys
p = Path('/etc/chrony/chrony.conf')
rows = p.read_text().splitlines()
source_words = {'pool', 'server', 'peer', 'sourcedir', 'confdir'}
rows = ['# ch02 disabled: ' + r if r.split() and r.split()[0] in source_words else r
        for r in rows]
rows.append('server ' + sys.argv[1] + ' iburst')
p.write_text('\n'.join(rows) + '\n')
PY
sudo systemctl restart chrony
chronyc sources -v
chronyc tracking
```

You should see:

```text
A selected source marked ^* once synchronisation completes.
Leap status     : Normal
```

The exact source name, offset and polling interval vary. Do not invent an offset for your report. The source lines previously present are now comments beginning `# ch02 disabled:`. The new active line is `server` followed by your `LAB_NTP` and `iburst`, which requests a short initial burst of measurements. We also disable dynamically included sources so a working DHCP-supplied source cannot hide failure of the one we are commissioning. Other Chrony settings remain intact. Repeat the gate after a short wait if the source initially shows `^?`; repeated `^?` means the server has not become usable. Do not run competing time-synchronisation daemons to make the output look better.

**Check.** On all hosts:

```bash
# on each host
dig @"$LAB_DNS" archive.ubuntu.com A +time=2 +tries=1
chronyc tracking | sed -n '/Leap status/p'
chronyc sources -v
```

You should see:

```text
DNS status: NOERROR with an answer section.
Leap status     : Normal
A selected ^* source matching the chosen NTP service.
```

The DNS status wording above is a summary of the `dig` header, not a new log line. The gate requires local DNS, successful package downloads and a selected time source on every machine. The outside diagnostic probes can fail under a restrictive policy without blocking Option B. Keep the results for deciding Option A's transport.

**If it goes wrong.** Fault T7 records package downloads stalling through a mirror or IPv6 path. Compare DNS, route and `apt` errors first. A bounded diagnostic `sudo apt-get -o Acquire::ForceIPv4=true update` should complete if IPv6 selection was the problem; it should not be used to ignore signature errors. If DNS works only through `$LAB_DNS`, keep using that resolver. If NTP is blocked outside, choose an approved local time server, update `LAB_NTP`, repeat the source edit and show a real selected source. Changing time zones does not synchronise clocks.

> **With an AI agent.** Allow only named diagnostic probes and local configuration review, with no broad scans. Give it the sanitised per-service results and current source directives.
>
> ```text
> Diagnose these Chapter 2 DNS, NTP and STUN observations. Separate name lookup failures, timeouts and protocol replies. Do not generalise from one failed service to “UDP is blocked”. Draft the smallest resolver/time-source correction using ~/lab.env, show the before/after source directives, and require NOERROR plus a Chrony selected source before acceptance.
> ```
>
> You check the actual NTP source and repeat the gates. A sandboxed agent may need you to run these network commands and return redacted output.

## 2.4 Set firmware and power policy before remote operation

**What we are doing.** Review **firmware**, software stored in the machine that initialises hardware before Linux starts. The **BIOS (Basic Input/Output System)** or its newer **UEFI (Unified Extensible Firmware Interface)** implementation provides boot and power settings. A **PSU (Power Supply Unit)** converts mains power for the computer. **AC (Alternating Current)** here means the incoming mains supply. A **UPS (Uninterruptible Power Supply)** supplies temporary power through a mains interruption.

**Why.** A machine can recover from Linux failures and still stop before Linux starts. In one installation, a server had a second PSU installed but no AC connected and its “F1/F2 Prompt on Error” still enabled. That is an unresolved physical boot risk in the source, not a recovery test we have already passed. The generic lesson is to check both power feeds and disable an unattended stop-on-warning prompt while retaining real fault reporting.

Hardware **virtualisation** lets a computer run virtual machines, each with its own kernel. This bare-metal build does not need it enabled. A **container**, introduced more fully below, uses the host's kernel rather than emulating another computer. Do not spend an afternoon looking for a virtualisation switch as a prerequisite for containerd. The RAN does need a stable CPU performance policy. A **CPU (Central Processing Unit)** runs instructions; power-saving and thermal limits can change how much work it completes before a radio deadline.

**Before you start.** Have physical access, the machine's firmware manual, and permission for a planned shutdown. Do this before installing services. A firmware setting with a similar name on another model may have different semantics.

**Steps.**

1. In firmware, set **Restore on AC Power Loss**, **AC Recovery** or the equivalent to **Power On**. The kit gives this Dell example path: press **F2** at power-on, then open **Power Management → AC Behavior / AC Recovery**. Check your model's firmware manual for the corresponding control. “Last State” may leave a deliberately shut-down machine off after power returns. Record the displayed value.

2. On servers offering it, set “F1/F2 Prompt on Error” to **Disabled**. The source records the Dell path as **F2 → System BIOS → Miscellaneous Settings → F1/F2 Prompt on Error**. Treat this as the server-model example. Do not suppress a fan, disk or voltage alarm without investigating it. Disabling an interactive prompt does not fix a broken component.

3. If two PSUs are installed, connect and check both. Separate circuits or a suitable UPS arrangement provide useful resilience; two cords in the same failed power strip do not. Confirm the management controller reports the intended power state. Do not copy a management-controller address or equipment identifier into a public worksheet.

4. On the RAN host choose the vendor's performance-oriented CPU policy where offered, maintain cooling, and use the manufacturer's full-power supply. Linux's performance governor in section 2.10 is still required. Do not disable thermal protection. Leave hardware virtualisation at the existing supported setting; this chapter does not depend on it.

5. Save the firmware configuration and boot Linux. Verify the network gate from section 2.2. Arrange a supervised recovery test only while this is still an empty lab. Use the manufacturer's safe procedure; do not pull power during filesystem writes or reuse an unattended radio-start configuration from another machine.

   > **Not verified in our lab:** Confirm that your model retains **Power On** and **Disabled** after saving, then verify unattended boot with the manufacturer's recovery test.

**Check.** The human records both displayed firmware settings, both PSU states where applicable, and confirms a normal boot without an interactive error stop. Then:

```bash
# on the core server and the RAN host
hostnamectl --static
ip -4 route get "$LAB_GW"
```

You should see:

```text
The expected hostname and the same lab route that passed before the firmware work.
```

A software command cannot prove the error-prompt switch was changed. The photographs and supervised observation are part of this gate. The original server's open item remains open until its operator supplies that evidence.

**If it goes wrong.** A machine that never reaches Linux after a power interruption needs console inspection, not Kubernetes debugging. Check the firmware prompt, supply alarms and boot device. `ran/site/bootstrap.sh` has an `ac_power_on()` function that can write a supported Dell firmware attribute; this is hardware-specific. Its later autostart path calls that function. Do not run autostart now to obtain the firmware setting, because that path also enables the gNB service.

> **With an AI agent.** Give it redacted firmware observations and the relevant kit function. Permit explanation and a checklist, not firmware writes.
>
> ```text
> Review the Chapter 2 firmware checklist against these observations. Explain which checks require a human at the console. Do not run bootstrap autostart, change firmware, reboot or operate an SDR. Mark an unobserved power-recovery result as unverified and preserve the source's open-item status.
> ```
>
> The human owns every physical action and the recovery observation.

## 2.5 Generate the site profile from the book variables

**What we are doing.** Translate the book's variables into the kit's **site profile**, a trusted shell file containing deployment settings. **Rendering** substitutes those settings into templates, producing concrete configuration files. A **template** is an input file containing replaceable fields. The kit deliberately uses names such as `CP_NODE_IP`; the book uses `CORE_NODE_IP`. They are mapped here, not silently treated as interchangeable.

**Why.** `scripts/render.sh` starts with `set -a; . "$SITE"; set +a`, so it executes the profile and exports its assignments. It then builds `rendered/$SITE_NAME`. Its key line is `OUT="$ROOT/rendered/$SITE_NAME"; rm -rf "$OUT"; mkdir -p "$OUT"/{k8s-base,open5gs,ran,wireguard}`. Re-rendering replaces that directory. Edit the profile or source templates, not a generated file that the next render destroys. Keep credentials outside it.

**Before you start.** The LAN and DNS gates pass. Python 3, its **PyYAML** library for parsing/generating YAML, and `envsubst`, the variable substitution utility supplied by `gettext-base`, must be installed on the rendering host. This book's first cluster has one core server. The optional second node is added explicitly in section 2.9.

The following additional variables are necessary because `book/lab.env` does not yet define transport settings. Add them once to `~/lab.env` on every host, using these defaults for Option B. They also reserve a non-overlapping tunnel subnet; reserving it does not create a tunnel:

```bash
# on every host; persist these assignments in ~/lab.env
source ~/lab.env
: "${TRANSPORT:=lan}"
: "${METALLB_ANNOUNCE:=l2}"
: "${CP_PUBLIC_IP:=}"
: "${WG_SUBNET:=10.200.0.0/24}"
: "${WG_SERVER_IP:=10.200.0.1}"
: "${WG_CLIENT_IP:=10.200.0.2}"
: "${WG_PORT:=51820}"
export TRANSPORT METALLB_ANNOUNCE CP_PUBLIC_IP WG_SUBNET WG_SERVER_IP WG_CLIENT_IP WG_PORT
```

You should see:

```text
No output. The assignments establish defaults without changing interfaces or routes.
```

`CP_PUBLIC_IP` is empty for LAN mode. No real public address appears in this chapter. Section 2.12 obtains the endpoint privately for Option A. The kit variable names emitted by the helper are its required file schema; they do not become a second hand-maintained book variables file.

**Steps.**

1. Generate the profile from exported book settings. The helper validates the site name, disjoint private IPv4 networks, DHCP exclusion, the MetalLB interval, the tunnel endpoints/prefix/port and the pinned Kubernetes/service-subnet assumptions. It prints no subscriber or private-key material. It defaults the worker to the same machine as the control plane:

```bash
# on the core server
source ~/lab.env
sudo apt-get install -y gettext-base python3 python3-yaml openssh-client
cd "$KIT"
# Use the RAN's route result, not this core machine's automatically computed RAN_IF.
export RAN_IF=$(ssh "$LAB_USER@$RAN_HOST_IP" "ip -o route get '$CORE_NODE_IP'" | sed -n 's/.* dev \([^ ]*\).*/\1/p')
test -n "$RAN_IF" && test "$RAN_IF" != lo || exit 1
install -d -m 700 site
python3 book/tools/ch02-site-profile.py > "/tmp/ch02-${SITE}.profile" &&
  bash -n "/tmp/ch02-${SITE}.profile" &&
  install -m 600 "/tmp/ch02-${SITE}.profile" "site/$SITE.env" || exit 1
rm "/tmp/ch02-${SITE}.profile"
cat "site/$SITE.env"
```

You should see the complete file below with the defaults, except that `RAN_CAPTURE_IF` contains your discovered NIC name. The literal serial-change marker comes from the unmodified book environment and is deliberately unusable for a real radio. This chapter does not discover or operate an SDR:

```ini
# Generated by book/tools/ch02-site-profile.py; no private keys or SIM secrets.
SITE_NAME=mylab
TRANSPORT=lan
UNDERLAY_CIDR=10.10.0.0/24
CP_NODE_NAME=core1
CP_NODE_IP=10.10.0.11
WORKER_NODE_NAME=core1
WORKER_NODE_IP=10.10.0.11
CP_PUBLIC_IP=''
POD_CIDR=10.244.0.0/16
SERVICE_CIDR=10.96.0.0/12
METALLB_RANGE=10.10.0.240-10.10.0.250
METALLB_ANNOUNCE=l2
AMF_N2_IP=10.10.0.241
UPF_N3_IP=10.10.0.242
IMS_UPF_N3_IP=10.10.0.243
IMS_DNS_CLUSTER_IP=10.96.53.53
WG_SUBNET=10.200.0.0/24
WG_SERVER_IP=10.200.0.1
WG_CLIENT_IP=10.200.0.2
WG_PORT=51820
CLUSTER_LOCATION=cloud
RAN_NG_IP=10.10.0.50
RAN_CAPTURE_IF=eno1
GNB_SERIALS=CHANGE_ME_GNB_SERIAL
MCC=001
MNC=01
TAC=1
SST=1
SD=000001
INTERNET_POOL=10.45.0.0/16
INTERNET_GW=10.45.0.1
IMS_POOL=10.46.0.0/16
IMS_GW=10.46.0.1
UE_MTU=1400
UE_DNS=10.10.0.1
UE_DNS_SECONDARY=10.10.0.1
ADMIN_SSH_SOURCES=10.10.0.100/32
PUBLIC_WEB=0
PUBLIC_TCP_PORTS=''
```

`eno1` is an illustrative rendered result, not a NIC value to copy. The command temporarily replaces this shell's `RAN_IF` with the RAN machine's actual route result over SSH. Verify the RAN SSH host-key fingerprint at its console before accepting that first connection. Initial password authentication is still limited to the isolated lab during this bootstrap; section 2.6 installs keys and disables it. Do not change the route-discovery expression in every host's `lab.env` to the core's NIC name. This is a host-role trap worth checking explicitly. For a remote RAN without that management path, run `ip -o route get "$CORE_NODE_IP"` at its retained console and enter the printed NIC using `read -r -p 'RAN NIC from its route output: ' RAN_IF; export RAN_IF` in the rendering shell. Do not proceed with an empty result.

2. Understand every group before rendering. `SITE_NAME` derives from `SITE`; the filename and output directory must agree. `UNDERLAY_CIDR` comes from `LAB_CIDR`. An **underlay** is the physical or ordinary IP network carrying cluster traffic. `CP_NODE_*` maps the core hostname/address. `WORKER_NODE_*` deliberately repeats those values for a one-server cluster. A **worker** runs application workloads; one machine may be both worker and control plane.

`POD_CIDR` and `SERVICE_CIDR` reserve separate internal address spaces. `METALLB_RANGE`, its three core service addresses and the IMS DNS address pass through unchanged. **AMF (Access and Mobility Management Function)** manages access and mobility; its N2 endpoint will be `$AMF_N2_IP`. **UPF (User Plane Function)** forwards UE data; the internet and IMS UPFs use the two N3 addresses. **IMS (IP Multimedia Subsystem)** supplies the signalling and services for calls and messaging. No such application is running yet.

`CLUSTER_LOCATION=cloud` is a compatibility label, even on a physical local server. The stock MetalLB advertisement selects `netlabs5g.io/location: cloud`; changing that value to a friendlier name without changing the selector would stop announcements. `METALLB_ANNOUNCE=l2` retains that advertisement. The routed `none` mode is explained in section 2.8.

`RAN_NG_IP` maps `RAN_HOST_IP` in LAN mode and `WG_CLIENT_IP` in tunnel mode; it is the gNB's core-facing address. `RAN_CAPTURE_IF` maps `RAN_IF` or `wg0`, the interface used for packet captures. `GNB_SERIALS` maps `SDR_SERIAL`. The capture interface must describe the RAN machine, not the rendering machine.

`MCC (Mobile Country Code)` and `MNC (Mobile Network Code)` form the **PLMN (Public Land Mobile Network)** identity; keep the test `001/01`. `TAC (Tracking Area Code)` identifies the tracking area. `SST (Slice/Service Type)` and `SD (Slice Differentiator)` identify the selected logical network slice. This profile carries the Chapter 1 choices; Chapters 3 and 6 explain where the core and cell consume them. Quoted strings and shell assignments preserve leading zeroes. Do not perform arithmetic on them casually.

`INTERNET_POOL`/`INTERNET_GW` and `IMS_POOL`/`IMS_GW` supply the UE address pools and gateways. `UE_MTU` sets the UE packet-size ceiling. **MTU (Maximum Transmission Unit)** is the largest IP packet an interface/path is intended to carry without fragmentation at that layer. `UE_DNS` and `UE_DNS_SECONDARY` both derive from `LAB_DNS`; we deliberately override render.sh's outside-resolver defaults. Later UE data-plane gates must prove that resolver is reachable from the UE path. `ADMIN_SSH_SOURCES` derives from `WORKSTATION_IP/32`, one host address. The two `PUBLIC_*` fields keep optional web exposure disabled.

3. Run the actual renderer:

```bash
# on the core server
cd "$KIT"
scripts/render.sh "site/$SITE.env"
```

You should see:

```text
rendered mylab -> followed by the absolute rendered/mylab path for the defaults
A sorted file listing beginning with generated configuration paths.
```

Internally `envsubst "$VARS"` replaces only the explicitly listed template fields. The renderer derives `IMS_DOMAIN` from MCC/MNC. It copies the IMS manifest sources, substitutes addresses and identity settings, then runs `gen-configmaps.py`; a **ConfigMap** is a Kubernetes object carrying non-secret application configuration. It generates `ran/gnb.conf` from the kit's existing gNB configuration and replaces AMF, RAN address, PLMN and tracking-area fields. It preserves radio-frequency settings, which you must review in Chapters 5–6 before transmission. It does not render every radio variable in `lab.env`.

Finally it writes `env.sh` by selecting uppercase assignment lines from the profile and prepending `export`. It also appends the derived IMS domain. Assignments and quoting must therefore be valid shell syntax. `env.sh` is executable input when sourced; review the source profile.

**Check.** Check files and unresolved template fields without deploying:

```bash
# on the core server
cd "$KIT"
for f in k8s-base/calico-installation.yaml k8s-base/metallb-pool.yaml open5gs/5gSA-values.yaml ims/00-namespace.yaml ran/gnb.conf env.sh; do
  test -s "rendered/$SITE/$f" || exit 1
done
bash -n "rendered/$SITE/env.sh" || exit 1
if grep -n '\${' "rendered/$SITE/k8s-base/"*.yaml "rendered/$SITE/open5gs/5gSA-values.yaml"; then
  printf 'STOP: unresolved template field\n'; exit 1
fi
printf 'PASS: base render exists and has no unresolved template fields\n'
```

You should see:

```text
PASS: base render exists and has no unresolved template fields
```

Also compare the generated Calico pool, MetalLB pool and AMF/RAN addresses to `~/lab.env` locally. `wireguard/` exists but is empty for LAN mode. In Option A it contains two templates with intentionally unfilled private/public key fields; section 2.12 completes them outside the repository. `ims/` contains deployment sources, not evidence that IMS has been installed.

**If it goes wrong.** A missing `envsubst` requires `gettext-base`. A profile-helper STOP is a failed gate; do not bypass it by creating a partial profile. A wrong NIC in `env.sh` comes from rendering with the wrong machine's route-discovered `RAN_IF`. The renderer does not consume `SERVICE_CIDR` in `kubeadm init`: it relies on kubeadm's `10.96.0.0/12` default. The helper refuses another value rather than presenting an unsupported customisation. A future change must add `networking.serviceSubnet` to `cluster-init.sh` and be reviewed outside this chapter.

> **With an AI agent.** Give it `lab.env` with test identities only, the local example, renderer, templates and this helper. Allow changes only to its assigned profile draft. Do not hand it private runtime files.
>
> ```text
> Compare every field generated by ch02-site-profile.py with site/local-lan.example.env and scripts/render.sh. Show the complete non-secret profile, the variable mapping and the render gate. Confirm single-node worker settings, the RAN capture interface and the MetalLB selector label. Do not deploy or start a radio. Report settings the renderer ignores.
> ```
>
> You read the profile and generated addresses before approving later deployment commands.

## 2.6 Harden access before installing the cluster

**What we are doing.** Apply **hardening**, reducing unnecessary access and enforcing the access we intend. **SSH (Secure Shell)** provides encrypted remote login. **Public-key authentication** proves possession of a private key without sending that private key to the server. The matching public key is authorised on the server. A **fingerprint** is a compact cryptographic identifier used to compare a key through an independent channel. A **firewall** filters traffic according to explicit rules. **nftables** is the Linux packet-filtering framework used by this script.

**Why.** Password SSH on a reachable host is the usual way a lab machine is taken over, often within days of exposure. The access policy is built around key-only SSH, constrained network exposure and verified baselines. If a machine ever becomes suspect, follow the generic rebuild checklist: isolate a suspect machine, preserve evidence, reinstall from trusted media when possible, rotate exposed credentials, rebuild cluster identity and images, re-enrol peers, and repeat independent gates. Hardening an already suspect machine is not proof that it is trustworthy.

A **baseline** records reviewed initial state for later comparison. It does not automatically certify that state. A **Git worktree** is an editable checkout of a version-controlled project; a **diff** compares file versions. A **hash** detects changed file contents; it does not explain why a change occurred. Our script records fingerprints and hashes rather than copying key or scheduled-job contents into the baseline.

**Before you start.** Keep the console open. The `$LAB_USER` account exists, has a usable console password and can use `sudo`. The profile from section 2.5 is reviewed. Initial password-based access, if needed to install the first public key, happens only on the isolated lab LAN; disable it immediately after this step. Never expose that bootstrap SSH server through the upstream router.

**Steps.**

1. Generate a dedicated administrator key on the workstation if Chapter 0 has not already supplied one. The explicit filename avoids overwriting a default identity. If it exists, use it rather than rerunning key generation over it. Use a passphrase when prompted. A **passphrase** encrypts the private key on disk:

```bash
# on your workstation
source ~/lab.env
install -d -m 700 "$HOME/.ssh"
test -e "$HOME/.ssh/ch02-admin" || ssh-keygen -t ed25519 -f "$HOME/.ssh/ch02-admin" -C "$LAB_USER"
ssh-keygen -lf "$HOME/.ssh/ch02-admin.pub"
ssh-copy-id -i "$HOME/.ssh/ch02-admin.pub" "$LAB_USER@$CORE_NODE_IP"
scp -i "$HOME/.ssh/ch02-admin" "$HOME/.ssh/ch02-admin.pub" "$LAB_USER@$CORE_NODE_IP:ch02-admin-authorized_keys"
```

You should see:

```text
A public-key fingerprint, successful public-key installation, and a completed copy of the public-key file.
```

Compare the server's SSH host-key fingerprint with the console before accepting its first connection. A **host key** authenticates the server; the administrator key authenticates you. Do not treat the first remote prompt itself as independent verification. The private key stays on the workstation. The file copied to the server contains only the public key. For additional administrators, build a reviewed public-key list before hardening: the script replaces, rather than appends to, `authorized_keys`.

2. Run the hardening script on the core from its retained console. Do not use `--new-password`: the console password is already set, and that option prints a newly generated password once. Do not capture such output into book evidence:

```bash
# on the core server, from its console
source ~/lab.env
cd "$KIT"
cp "site/$SITE.env" "$HOME/ch02-public-profile"
sudo cloud/k8s-base/node-harden.sh --env "site/$SITE.env" \
  --admin-user "$LAB_USER" --authorized-keys "$HOME/ch02-admin-authorized_keys" \
  --role control-plane
```

You should see these literal script messages among package output:

```text
[harden] !!! TEST A NEW KEY LOGIN FROM A SECOND TERMINAL BEFORE CLOSING THIS CONSOLE !!!
```

The final message starts `[harden] ready: role=control-plane` and ends `root password locked, SSH passwords disabled`. Its interface name and source-dependent fields vary. Treat a non-zero exit or absence of the final message as incomplete hardening.

3. Understand the script in source order. The following walkthrough covers the active path and identifies the branches not used in this build. Read `$KIT/cloud/k8s-base/node-harden.sh` alongside it rather than reconstructing a smaller, weaker firewall from memory.

   * `set -euo pipefail` makes command failures, unset variables and failed pipeline stages stop the script. `set +x` disables command tracing. The fixed `PATH` and `LC_ALL=C` select known system commands and stable parsing. The script sources `node-state.sh`, which supplies baseline collectors. Its argument parser accepts the explicit admin user, public-key file, role and profile. The default admin is `user`, so our `--admin-user "$LAB_USER"` is essential.
   * The root check uses `$EUID`, the effective numeric user identity. The profile is sourced as trusted shell input. Command-line options override selected profile fields. It validates the admin name, rejects root as that administrator, validates ports and role, and requires administrator source networks for the core roles. CIDR parsing uses Python's `ipaddress`, not a permissive string substitution.
   * The parser also accepts `--preview` and `--apply`. For the ordinary control-plane/worker roles, omission of `--apply` still applies changes. Do not assume every kit script has a dry-run default. The HA roles preview by default, and use additional mesh restrictions; they belong to Chapter 11. The `remote-worker`, site-primary, gNB and voter branches impose different tunnel policies. They are not selected by our command. **HA (high availability)** describes arrangements designed to survive selected component failures; this first server is not one.
   * The key file must be nonempty and pass `ssh-keygen -lf`; every non-comment line is validated individually. The account must exist, have a non-root numeric identity and a real home. Without `--new-password`, `passwd -S` must report a usable console password. This script does not impose a password length/age policy or install a password-quality module. Choose a strong console password during installation; key-only SSH is a separate control.
   * The script reads the registry's admin-client interval, validates the private LAN/pod/service/tunnel networks, and discovers the physical default-route interface. Its `/sys/class/net/.../device` check rejects a tunnel-only or synthetic default interface on this path. A different IPv6 uplink aborts for review. Do not defeat that check by inventing a device path.
   * It creates `/var/lib/netlabs5g` with mode 700 and removes any prior success marker before changes. An existing loader-preload file triggers quarantine and a warning. That is an investigation condition on a supposed fresh machine, not a reason to declare the host clean and continue. It then installs OpenSSH server, nftables, unattended upgrades, Python and sudo from configured package sources.
   * It adds the administrator to the sudo group, rejects symlinked SSH directories/key files, creates the SSH directory with mode 700 and installs the authorised public-key list with mode 600. **File modes** specify owner/group/other access; 700 permits only the owner to traverse/read/write the directory, and 600 permits only the owner to read/write the file. It stages the copy so using the same source and destination cannot truncate the keys.

The core role writes `/etc/ssh/sshd_config.d/10-netlabs5g.conf` with these exact directives; the last field expands to `$LAB_USER`:

```text
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
PubkeyAuthentication yes
AllowUsers labuser
MaxAuthTries 3
LoginGraceTime 20
X11Forwarding no
AllowAgentForwarding no
AllowTcpForwarding local
```

`PasswordAuthentication` and keyboard-interactive authentication disable the two password-like remote paths. `PermitRootLogin` disallows remote root login. `PubkeyAuthentication` enables public-key login; `AllowUsers` limits accounts. `MaxAuthTries` limits attempts per connection and `LoginGraceTime` bounds unauthenticated connection lifetime. X11 forwarding, a graphical-session transport, is disabled. **Agent forwarding**, exposing the workstation's key agent to a remote host, is disabled. Local TCP forwarding remains allowed for intentional SSH tunnels such as the Kubernetes API tunnel below. It does not enable arbitrary remote `-R` forwarding.

   * `sshd -t` checks syntax. `check_sshd()` then inspects `sshd -T`, the effective configuration, including connection-specific checks for administrator sources. OpenSSH normally uses the first value for these scalar settings; merely writing a later drop-in is insufficient. The script also checks the exact allowed-user set. A conflicting image setting aborts before pretending that SSH is protected. If `ssh.service` is active, it reloads it; it does not disable Ubuntu's `ssh.socket`. It locks root's password. The console stays open until the independent login test below.
   * The firewall is generated into a temporary file, syntax-checked with `nft -c -f`, then installed as `/etc/nftables.d/netlabs5g-host.nft`. It owns only table `inet netlabs5g_host`. The key mechanism is `type filter hook prerouting priority -110; policy accept;`: inspect incoming traffic after connection tracking and before Kubernetes destination translation. **DNAT (Destination NAT)** changes the packet's destination to an internal endpoint. A filter applied only after DNAT could miss a publicly exposed service port.
   * For our ordinary core roles, packets from non-uplink interfaces are accepted. Established/related traffic and traffic whose connection state is not new are accepted. New traffic from the configured underlay, pod, service and WireGuard ranges is accepted. Necessary IPv6 neighbour discovery and path-MTU errors are permitted. Ping requests from elsewhere are rate-limited. The control-plane role permits WireGuard's UDP listening port. SSH is allowed from `ADMIN_SSH_SOURCES` and the registry's admin tunnel interval. Optional public web/extra TCP ports remain disabled. Remaining traffic hits the final `counter drop`.
   * This is a trusted-lab-subnet firewall, not per-workstation isolation inside that subnet. Because `$UNDERLAY_CIDR` is accepted before the explicit SSH allowlist, any host on that LAN can reach permitted listening services, including SSH; it still needs an authorised key. A `/32` admin setting restricts additional sources outside those trusted ranges. Keep the lab LAN isolated and do not claim this configuration isolates untrusted students on the same switch. Kubernetes service filtering is a different policy layer.
   * The script writes `netlabs5g-firewall.service`, a persistent early-boot oneshot service that loads only its own table. It enables and restarts that service. It does not flush Kubernetes/Calico rules. The site-primary/gNB branch removes UFW only after its new guard is live; our core branch does not disable a pre-existing UFW installation. **UFW (Uncomplicated Firewall)** is another firewall management tool. A fresh server should have one reviewed host policy; inspect any extra preinstalled policy before blaming cluster networking.
   * `/etc/apt/apt.conf.d/52netlabs5g-security` selects only the distribution's security origins for unattended upgrades. An **origin** identifies the package archive supplying an update. The script enables update timers and holds any already installed Kubernetes packages. It does not authorise unattended major cluster upgrades or automatic reboots. Node preparation applies the holds on a new machine.
   * Only if no baseline directory exists, `node_keys`, `node_cron` and `node_units` record key fingerprints/hashes, scheduled-job metadata/hashes and enabled service names. **Cron** schedules recurring jobs; a **systemd unit** describes a service or other managed resource. The original baseline is preserved on reruns. Finally the script writes the hardened timestamp and active role. A marker file means this script completed; later checks still matter.

4. In a second workstation terminal, force the intended identity and disable password fallback:

```bash
# on your workstation
ssh -i "$HOME/.ssh/ch02-admin" -o IdentitiesOnly=yes \
  -o PasswordAuthentication=no "$LAB_USER@$CORE_NODE_IP" 'printf "key-login-ok\n"'
ssh -o PubkeyAuthentication=no -o KbdInteractiveAuthentication=no \
  -o PreferredAuthentications=password "$LAB_USER@$CORE_NODE_IP"
```

You should see:

```text
key-login-ok
Permission denied (publickey).
```

The second command must fail without accepting a password. A private-key passphrase prompt in the first command is local key unlocking, not server password authentication. Also open an ordinary key session and run `sudo -v` there before closing the console.

5. For the default LAN RAN host, install the same public key and copy the reviewed public profile through the workstation. The core command above staged that profile in its administrator home:

```bash
# on your workstation
ssh-copy-id -i "$HOME/.ssh/ch02-admin.pub" "$LAB_USER@$RAN_HOST_IP"
scp -i "$HOME/.ssh/ch02-admin" "$HOME/.ssh/ch02-admin.pub" "$LAB_USER@$RAN_HOST_IP:ch02-admin-authorized_keys"
scp -i "$HOME/.ssh/ch02-admin" "$LAB_USER@$CORE_NODE_IP:ch02-public-profile" "/tmp/ch02-${SITE}.profile"
scp -i "$HOME/.ssh/ch02-admin" "/tmp/ch02-${SITE}.profile" "$LAB_USER@$RAN_HOST_IP:ch02-public-profile"
```

You should see:

```text
Successful public-key installation and three completed public-file transfers.
```

Then apply the non-hub policy from the RAN's retained console:

```bash
# on the RAN host, from its console
source ~/lab.env
sudo "$KIT/cloud/k8s-base/node-harden.sh" --env "$HOME/ch02-public-profile" \
  --admin-user "$LAB_USER" --authorized-keys "$HOME/ch02-admin-authorized_keys" --role worker
```

You should see:

```text
The second-terminal warning, then a ready message with role=worker and SSH passwords disabled.
```

This role selects the script's ordinary non-hub firewall path; it does not join the RAN to Kubernetes. Repeat both login tests against `$RAN_HOST_IP`. Do not run `node-prep.sh` on that separate RAN host.

> **Not verified in our lab:** Check package installation and both SSH login tests on your chosen Ubuntu 26.04 RAN image before closing the console.

**Check.** On the core, and on the RAN after its hardening:

```bash
# on each hardened host
sudo sshd -T | sed -n '/^passwordauthentication /p;/^kbdinteractiveauthentication /p;/^permitrootlogin /p;/^allowusers /p'
sudo nft list table inet netlabs5g_host
systemctl is-active netlabs5g-firewall.service
systemctl is-enabled unattended-upgrades.service apt-daily-upgrade.timer
sudo test -s /var/lib/netlabs5g/hardened && printf 'PASS: hardening marker exists\n'
```

You should see:

```text
permitrootlogin no
passwordauthentication no
kbdinteractiveauthentication no
allowusers labuser
active
enabled
enabled
PASS: hardening marker exists
```

The directive ordering can differ; the values must match. Between them and `active`, `nft` prints the actual table: inspect the trusted ranges, SSH sources and final drop. The two workstation login tests are part of the gate. A marker without those observations is insufficient.

**If it goes wrong.** A rejected key file means supply a genuine public-key file, not a private key or a copied fingerprint. Conflicting effective SSH settings must be fixed from the retained console. Do not restart SSH blindly or flush nftables. If later pods lose DNS across nodes, remember the source's real firewall lesson: accepting only node-LAN sources omitted pod/service sources and broke cross-node traffic. Restore the reviewed range policy, not an all-ports public allow. For suspected compromise, stop this build and use the generic rebuild checklist; do not approve unexplained baseline differences.

> **With an AI agent.** Give the core agent the script, profile and sanitised effective settings. Let it draft changes in its own worktree; the human runs privileged changes from the console. Never paste the private key, console password or full account database.
>
> ```text
> Review node-harden.sh for the control-plane role against this non-secret profile. Explain the authorised_keys replacement, effective SSH checks, prerouting guard and trusted-subnet scope. Show exact proposed changes before any apply. Require a new key-only login, failed password login and the firewall gate. Do not use --new-password, flush the ruleset or approve an unexplained baseline.
> ```
>
> Review every diff. The human retains console control and verifies both login paths.

## 2.7 Prepare each Kubernetes node

**What we are doing.** Prepare the core OS to run **Kubernetes**, the system that schedules and maintains container workloads. A container is a process environment with isolated views of resources, using the host kernel. A **Linux namespace** supplies an isolated view of kernel resources such as networking or process identifiers; it is distinct from Kubernetes' administrative namespace below. A **container image** is the packaged filesystem and execution metadata used to create it. **containerd** downloads and runs images through a runtime interface. A **cgroup (control group)** accounts for and limits groups of Linux processes. The **kubelet** is Kubernetes' agent on each node. **kubeadm** bootstraps and joins a cluster. **kubectl** is the administrator's command-line client.

**Why.** Containers do not remove host-kernel requirements. The network needs packet forwarding and SCTP; resource accounting needs a consistent cgroup manager; the cluster needs matching pinned versions. Fault O10 was an idle control connection dropped after minutes because connection tracking expired too quickly. Fix the foundation now rather than restarting the gNB later and hiding the cause.

**SCTP (Stream Control Transmission Protocol)** is a message-oriented transport protocol used here by **NGAP (Next Generation Application Protocol)**, the signalling protocol between gNB and AMF over **N2**, the RAN-to-core control interface. An SCTP **association** is the maintained transport relationship. **Connection tracking**, often called **conntrack**, records flow state in Linux so translation and filtering can recognise returning traffic. It is separate from the endpoint's own association state.

**Before you start.** Harden the machine and pass section 2.6. Use a node OS accepted by the script. Have Internet access to package archives, Kubernetes downloads and later image/manifests repositories. This node-preparation step is for the core server and any additional cluster node, not the separate radio host.

**Steps.**

1. Inspect and run the exact script:

```bash
# on every core cluster node
source ~/lab.env
cd "$KIT"
sudo cloud/k8s-base/node-prep.sh
```

You should see its literal final success line:

```text
node ready for kubeadm 1.30.14 (swap off, nft backend, systemd cgroups, pause 3.9)
```

Do not pass `--skip-harden-check` to get past an unprepared host. The script's version is assigned internally, so changing `K8S_VERSION` in your environment does not upgrade this installation.

2. Walk through its operations in source order:

   * `set -euo pipefail` stops on errors. `--preview` prints a description and returns before changes. Optional `--apply` is accepted, but ordinary invocation already mutates the host. The hardened marker is checked, followed by root and OS checks. The accepted cases are exactly `debian:12`, `debian:13`, `ubuntu:22.04`, `ubuntu:24.04`. Ubuntu 26.04 fails here by design.
   * `swapoff -a` disables **swap**, disk space used to hold pages moved out of RAM. The script checks `/proc/swaps` before deleting Ubuntu's `/swap.img` and its matching filesystem-table entry. It comments other swap entries in `/etc/fstab`, the file describing boot-time mounts, then checks again. Deleting an active swap file before `swapoff` succeeds would be unsafe. This build uses Kubernetes' no-swap foundation consistently rather than configuring an alternative swap policy.
   * `printf 'overlay\nbr_netfilter\nsctp\n' > /etc/modules-load.d/k8s-5g.conf` records three boot-loaded **kernel modules**, optional kernel components. `modprobe` loads each now. `overlay` supports layered filesystems for container storage. `br_netfilter` lets bridged packets participate in the relevant IP filtering path. `sctp` supplies the transport used by NGAP.
   * The script copies `sysctl/k8s.conf` and `sysctl/90-sctp-conntrack.conf` to `/etc/sysctl.d/`, then runs `sysctl --system`. A **sysctl** is a runtime kernel parameter with a persistent configuration mechanism. The bridge IPv4 and IPv6 filtering values are both `1`; `net.ipv4.ip_forward=1` allows routing. **Inotify**, the filesystem-change notification mechanism, has instance and watch limits set to `8192` and `1048576`. The source records “Too many open files” when the shared root-user watch resources were exhausted; those values are specific preventive settings, not a universal sizing formula.
   * The crucial line is `net.netfilter.nf_conntrack_sctp_timeout_established = 432000`. The source records the problematic established-state timeout as 210 seconds. `432000` seconds is five days. It extends the kernel's flow-state lifetime; it does not instruct the AMF to keep an abandoned subscriber forever, and it is not a replacement for protocol heartbeats. Set it on every cluster node because traffic can traverse different hosts. If `sysctl --system` reports an unknown SCTP conntrack key, the gate fails: inspect module availability, including `nf_conntrack` and `nf_conntrack_proto_sctp` on kernels that provide it, rather than ignoring the error.
   * For later remote/HA roles it additionally writes loose reverse-path filtering settings. **Reverse-path filtering** checks whether a source address appears reachable through an acceptable route; strict checks can reject legitimate asymmetric tunnel paths. That role branch is not used in the initial local core. The script also changes an existing cloud-init `manage_etc_hosts` directive to `false`, preventing fault P1.
   * The first package installation supplies containerd, secure archive/download tools, iptables/nftables, conntrack, routing/ping/diagnostic utilities, WireGuard tools, Python and CNI binaries. **iptables** is the older filtering interface; the **nft backend** lets its commands operate through nftables. `containernetworking-plugins` supplies useful basic plugins but is not the Calico installation itself.
   * `containerd config default > /etc/containerd/config.toml` creates a complete fresh runtime configuration. This overwrites that file; this is a fresh-node procedure, not a safe in-place custom-runtime migration. The exact change is `SystemdCgroup = false` to `SystemdCgroup = true`. Both the runtime and kubelet then use systemd-managed process groups. The script rewrites either the containerd 1.x `sandbox_image` field or the 2.x `sandbox` field to `registry.k8s.io/pause:3.9`, then checks the results. A **pod sandbox** holds the shared namespaces for a pod; `pause` is its small infrastructure image. Inspect the installed runtime version rather than inferring it from a comment about distribution packaging.
   * `update-alternatives --set iptables /usr/sbin/iptables-nft` and its IPv6 equivalent select the nft implementation. The script requires `iptables --version` to mention `nf_tables`. It copies `/usr/lib/cni/.` to `/opt/cni/bin/` to fill minimal-install gaps, then restarts and enables containerd. This is kube-proxy's iptables mode through the nft backend, not its newer native nft mode.
   * `apt_install()` fetches the v1.30 repository signing key, converts it with `gpg --dearmor`, writes a single unbroken repository line using `signed-by`, updates the package index and installs `kubelet`, `kubeadm`, `kubectl` at `1.30.14-*`. **APT** is the Debian/Ubuntu package-management system. **GPG (GNU Privacy Guard)** verifies signed archive metadata. `apt-mark hold kubelet kubeadm kubectl` prevents ordinary upgrades changing these packages. Do not replace the version with whatever happens to be newest.
   * A failed APT install aborts on Ubuntu and Debian 12. Debian 13 alone has a deliberate fallback for historical repository-key verification incompatibility: `binary_install()` downloads the exact three v1.30.14 binaries and published SHA-256 checksums, verifies each, and also downloads/verifies `crictl` 1.30.1. **SHA-256 (Secure Hash Algorithm, 256-bit)** is a cryptographic hash algorithm. `crictl` inspects the **CRI (Container Runtime Interface)** used between kubelet and the runtime. The fallback refuses to shadow installed Kubernetes packages, installs under `/usr/local/bin`, writes kubelet's systemd service/drop-in, and disables only its failed Kubernetes APT source. It never disables distribution signature verification. These downloaded binaries have no APT package to hold; their fixed version is checked directly.
   * The script checks exact kubeadm/kubelet/kubectl versions and that kubeadm expects pause 3.9. It chooses the host's resolver file: `/run/systemd/resolve/resolv.conf` when `systemd-resolved`, the Ubuntu resolver service, is active; otherwise `/etc/resolv.conf`. Its Python edit preserves other `KUBELET_EXTRA_ARGS`, removes old `--resolv-conf` arguments, rejects duplicate assignments and appends this node's correct path. This prevents a Debian node inheriting an Ubuntu-only resolver filename and failing to start pod sandboxes. Finally it enables kubelet. Before cluster initialisation the kubelet may restart while waiting for its generated configuration; that alone is not a failed node-preparation gate.

The short manual equivalent for the cgroup change is to generate the runtime's default file, change `SystemdCgroup` to true and restart containerd. Do not substitute that fragment for the full script: it omits signature checks, version pins, the resolver fix and protocol prerequisites. Likewise `sysctl -w` changes a live value only; the copied files make it persistent.

**Check.** On every cluster node:

```bash
# on every core cluster node
swapon --show
lsmod | grep -E '^(overlay|br_netfilter|sctp)[[:space:]]'
systemctl is-active containerd
sysctl net.netfilter.nf_conntrack_sctp_timeout_established
sysctl net.ipv4.ip_forward
grep 'SystemdCgroup = true' /etc/containerd/config.toml
kubeadm version -o short
kubelet --version
kubectl version --client -o json | python3 -c 'import json,sys; print(json.load(sys.stdin)["clientVersion"]["gitVersion"])'
apt-mark showhold
```

You should see:

```text
No swap rows.
Loaded module rows for overlay, br_netfilter and sctp; sizes and use counts vary.
active
net.netfilter.nf_conntrack_sctp_timeout_established = 432000
net.ipv4.ip_forward = 1
A SystemdCgroup = true line.
v1.30.14
Kubernetes v1.30.14
v1.30.14
kubeadm
kubectl
kubelet
```

The final three names apply to the packaged installation. A Debian 13 binary fallback must instead show the exact binary versions and reviewed service paths. Repeat the module/sysctl/runtime checks after the commissioning reboot. If a kernel builds a listed feature in rather than as a module, `lsmod` cannot list it; verify kernel configuration and functional support before recording that specific exception.

**If it goes wrong.** `unsupported OS` is a role/version mismatch; use a supported core OS. P2, APT reporting `Malformed entry (Suite)`, came from a line continuation pasted into a source-list entry; the script writes that entry as one line. A pinned-package failure is not permission to install a newer worker than the control plane. An unknown sysctl or remaining swap is a stop. A missing container runtime is diagnosed with its service journal before attempting `kubeadm init`.

> **With an AI agent.** Give it the node-preparation script, three sysctl files, OS/version output and redacted failures. Permit local review, not an unreviewed package-source replacement.
>
> ```text
> Audit this node-prep run against Chapter 2. Explain every host mutation and show the swap, module, sysctl, cgroup, version and hold gates. Do not skip hardening, disable archive verification, upgrade Kubernetes or rewrite existing containerd settings on a non-fresh host. Identify package versus binary-fallback installation explicitly.
> ```
>
> The human runs privileged commands and checks the raw outputs. A script's final success message alone is not acceptance.

## 2.8 Initialise the single-server cluster

**What we are doing.** Create the first **cluster**, a set of computers managed together by Kubernetes. A **node** is one cluster member. The **control plane** maintains cluster state and makes scheduling decisions. Its **API server** receives authenticated requests; an **API (Application Programming Interface)** is the structured interface through which software requests operations. **etcd** stores the cluster's state. The **scheduler** selects nodes for new workloads, and **controllers** repeatedly reconcile actual state with requested state.

A **pod** is the smallest Kubernetes scheduling unit: one or more containers sharing networking and selected storage. A **Deployment** maintains a requested set of replaceable application pods. A **Service** gives selected pods a stable way to be reached. **ClusterIP** is a Service address intended for cluster-internal use. **LoadBalancer** asks an external-address implementation, MetalLB here, for an externally reachable address. A **headless Service** has `clusterIP: None`; DNS returns endpoint addresses instead of a translating virtual address. Chapter 3 needs that property for its control-plane protocol between core functions.

A **namespace** groups and scopes Kubernetes objects. A **CNI (Container Network Interface)** is the plugin interface through which a runtime configures pod networking. **Calico** implements the pod networking used here. A **persistent volume (PV)** represents storage that outlives an individual pod; a **persistent volume claim (PVC)** requests it. A **StorageClass** selects how such storage is provisioned. **local-path** creates storage directories on a node; it does not replicate a database across servers. **Helm** packages related Kubernetes resources as a **chart**, with configurable values and a named installed **release**. Chapter 3 uses the vendored core chart, but this base-cluster script uses `kubectl apply` directly.

**Why.** Kubernetes supplies repeatable placement and lifecycle management, while the explicit network settings prevent two expensive classes of error: overlapping pod networks and control traffic sent through unsuitable address translation. The default pool in Calico's stock custom-resources example is not our pool. Fault P7 records the overlap hazard. Our rendered Installation sets `$POD_CIDR` explicitly.

![Figure 2-2: Kubernetes on one server and its service addresses](images/diagrams/ch02-kubernetes.svg)
*Figure 2-2: The API and node agents run the cluster; Calico connects pods, kube-proxy implements Service forwarding, and MetalLB supplies LAN service addresses. N4 stays on the internal pod path.*

**Before you start.** The core passes preparation and hardening; the rendered profile describes the same hostname and address. There is no old cluster to preserve. `cluster-init.sh` checks for `/etc/kubernetes/admin.conf` and skips `kubeadm init` when it exists; it is not an old-cluster migration tool. Do not delete that file just to force a retry.

**Steps.**

1. Run as `$LAB_USER`, not as root, because the script installs kubeconfig in the invoking user's home:

```bash
# on the core server
source ~/lab.env
cd "$KIT"
cloud/k8s-base/cluster-init.sh "rendered/$SITE"
```

You should see:

```text
kubeadm initialisation completes without a fatal error.
Calico, MetalLB, storage and namespace apply operations complete.
```

This describes required outcomes, not fabricated kubeadm logs. Wait for actual node/pod readiness below; an `apply` message proves only that the API accepted an object.

2. Read the script's temporary kubeadm configuration. It sets `localAPIEndpoint.advertiseAddress` to `CP_NODE_IP`, the registered node name to `CP_NODE_NAME`, and kubelet's `node-ip` to the same core address. The cluster name is `netlabs5g-$SITE_NAME`; Kubernetes is hard-coded to `v1.30.14`; `networking.podSubnet` is `$POD_CIDR`. The **service subnet** remains kubeadm's default as explained in section 2.5. Kube-proxy, the node component implementing Service forwarding, runs in `iptables` mode. The kubelet configuration uses the correct local resolver file. Its key execution line is `sudo kubeadm init --config "$CFG"` only when no admin configuration exists.

3. The script copies `/etc/kubernetes/admin.conf` to `~/.kube/config` and changes ownership to the invoking user. A **kubeconfig** contains the API endpoint, trust information and client credentials. Treat this particular administrator kubeconfig as a powerful credential. Then `cluster-guard.py` compares registered node names, InternalIP addresses and pod subnets against the profile. **InternalIP** is the node's advertised cluster-facing address. The guard prevents accidentally applying this lab's resources to a different cluster.

4. Calico's Tigera operator manifest is fetched at `v3.28.0`. An **operator** is a controller that manages another component's configuration/lifecycle. The script waits for the Installation **CRD (Custom Resource Definition)** to be established, then applies the rendered Installation. A CRD adds a new Kubernetes object type. Its actual pool settings are `blockSize: 26`, `cidr: $POD_CIDR`, `encapsulation: VXLANCrossSubnet`, `natOutgoing: Enabled`, `nodeSelector: all()`. **VXLAN (Virtual Extensible LAN)** encapsulates traffic between networks; `CrossSubnet` uses it when nodes are on different subnets. The `/26` block size divides the larger pod pool into allocation blocks. Outgoing NAT translates traffic leaving the relevant pod networks. Node-address autodetection uses `kubernetes: NodeInternalIP`, preventing a tunnel interface from being selected after a reboot and breaking cross-node routing.

5. For a one-node profile, `WORKER_NODE_NAME` equals `CP_NODE_NAME`, so the script runs `kubectl taint nodes --all node-role.kubernetes.io/control-plane- || true`. A **taint** repels pods unless they have a corresponding **toleration**, an explicit permission to be placed there. Removing this control-plane taint allows ordinary applications on our only node. The trailing minus means remove; it is part of the key syntax. `|| true` tolerates an already absent taint, but also means the script alone is not proof: inspect node state.

6. MetalLB `v0.14.8` is installed and its pods are waited on, then the rendered pool is applied. **L2 (Layer 2)** is the local Ethernet delivery layer. In L2 mode a MetalLB **speaker**, a node component, answers ARP for the service address. Ordinary LAN peers then send packets to that node; kube-proxy forwards them to application endpoints. The address need not be added manually to the NIC. The speaker does not itself implement AMF or UPF.

The initial LAN build uses `METALLB_ANNOUNCE=l2`. Our later routed deployment uses `none`: render.sh removes the L2Advertisement document and cluster-init deletes `default-l2` if present. MetalLB still allocates addresses, but the network must supply explicit routes or a separate routing mechanism to nodes that can forward those service packets. **Routing** forwards packets using IP routes rather than assuming every destination is a local Ethernet neighbour. Merely selecting `none` does not install those routes. Keep L2 for the one-switch build. Option A's original two-node core can also use L2 on its private underlay; a WireGuard tunnel does not automatically imply routed MetalLB mode. Chapter 11 handles the newer routed layout.

7. The script installs local-path `v0.0.28` and marks its StorageClass as default. A node failure can make its local data unavailable even if another node can run the pod. Replicated storage, **Longhorn**, arrives only in Chapter 11. Do not call this one-node arrangement highly available. It then creates exactly `open5gs`, `ran`, `ric`, `monitoring`, using dry-run YAML piped to apply. The IMS deployer later creates `ims`; it is not missing because this script failed.

8. On a single-server LAN build, remove the control-plane node's external-load-balancer exclusion label if present, and protect the kubeconfig's permissions:

```bash
# on the core server
kubectl label node "$CORE_NODE_NAME" node.kubernetes.io/exclude-from-external-load-balancers-
chmod 600 "$HOME/.kube/config"
kubectl get node "$CORE_NODE_NAME" --show-labels
```

You should see:

```text
The exclusion label is removed, or the client reports it was not present.
The node retains netlabs5g.io/location=cloud.
```

The stock L2Advertisement selects the location label. Its source comment also warns that MetalLB honours the exclusion label. Removing only the scheduling taint is not enough to establish that this node can announce services.

**Check.** Wait for the functional components:

```bash
# on the core server
kubectl wait --for=condition=Ready "node/$CORE_NODE_NAME" --timeout=300s
kubectl -n calico-system wait --for=condition=Ready pod --all --timeout=300s
kubectl -n metallb-system wait --for=condition=Ready pod --all --timeout=300s
kubectl -n kube-system rollout status deployment/coredns --timeout=180s
kubectl -n local-path-storage rollout status deployment/local-path-provisioner --timeout=180s
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get storageclass
kubectl get namespaces
kubectl get ippools.crd.projectcalico.org -o wide
```

You should see:

```text
core1 condition met, with the defaults.
Ready conditions and successful Deployment rollouts.
The expected node is Ready with InternalIP 10.10.0.11.
Normal pod addresses belong to 10.244.0.0/16; host-network components can show the node address.
local-path is the default StorageClass.
open5gs, ran, ric and monitoring exist.
The Calico pool CIDR is 10.244.0.0/16.
```

**Host networking** lets a pod use the node's network rather than its own pod address. Do not flag those legitimate node addresses as a Calico allocation error. All expected infrastructure pods must be ready, not merely created. Keep the explicit `s` suffix in timeout arguments; fault P5 was a rejected timeout without its unit.

**If it goes wrong.** NotReady before a functional CNI is not evidence of radio failure. Check Calico's Installation and pod events. A wrong InternalIP can send Calico to the wrong interface; preserve NodeInternalIP selection. If ordinary workloads remain Pending, inspect taints and resource availability. A LoadBalancer stuck Pending needs a functioning MetalLB controller and pool; an allocated address unreachable from the LAN needs the speaker, selector and ARP path checked. An absent IMS namespace is expected now.

> **With an AI agent.** Give it the profile, rendered base manifests and node/pod outputs. Allow read-only cluster inspection first. Applying fixes is a separate human-reviewed step.
>
> ```text
> Compare this fresh cluster with Chapter 2: node identity, Kubernetes version, Calico CIDR and NodeInternalIP, MetalLB pool/advertisement, scheduling taints, exclusion label and default local-path class. Show raw readiness gates and failed events. Do not reset the cluster, fetch a stock Calico pool, deploy Open5GS or infer readiness from apply output.
> ```
>
> You verify this is the intended empty cluster before any write.

## 2.9 Add the workstation and, optionally, a second node

**What we are doing.** Give the workstation authenticated API access, and optionally prove SCTP between pods on different nodes. This is a network gate, not an Open5GS deployment. A **bootstrap token** temporarily permits a new kubelet to join; a discovery **CA (Certificate Authority)** hash binds that bootstrap to the intended cluster's trust anchor.

**Why.** Fault P3 was `kubectl` trying `localhost:8080` because the user had no kubeconfig. Fault P4 was a join command copied with literal token/hash placeholders. Use the command generated by your own cluster, not an example credential. A ping between nodes alone does not prove SCTP between pods.

**Before you start.** Section 2.8 passes. The workstation has kubectl v1.30.14 installed through the same verified package/binary procedure as appropriate to its OS, without running node-prep on the workstation. It needs a client, not a kubelet or a cluster-node configuration. The optional second server has its own static address/hostname and has passed hardening and node preparation. Its NIC must be discovered there; do not reuse the core's NIC name blindly.

**Steps.**

1. In a dedicated workstation terminal, keep this forward running:

```bash
# on your workstation
source ~/lab.env
ssh -i "$HOME/.ssh/ch02-admin" -o IdentitiesOnly=yes -N \
  -L "127.0.0.1:16443:$CORE_NODE_IP:6443" "$LAB_USER@$CORE_NODE_IP"
```

You should see:

```text
No output; the authenticated SSH process stays running.
```

**Port forwarding** carries a local connection through SSH to the named remote destination. `127.0.0.1` is **loopback**, reachable only on the local machine. `-N` requests no remote command. Only the workstation's loopback port is listening. Do not add a wildcard bind.

2. In another workstation terminal, copy the fresh kubeconfig and change only that copy's connection endpoint and certificate name:

```bash
# on your workstation
source ~/lab.env
install -d -m 700 "$HOME/.kube"
(umask 077; scp -i "$HOME/.ssh/ch02-admin" "$LAB_USER@$CORE_NODE_IP:.kube/config" "$HOME/.kube/ch02-lab")
chmod 600 "$HOME/.kube/ch02-lab"
export KUBECONFIG="$HOME/.kube/ch02-lab"
kubectl config set-cluster "netlabs5g-$SITE" --server=https://127.0.0.1:16443 --tls-server-name="$CORE_NODE_IP"
kubectl get nodes
```

You should see:

```text
The cluster entry is updated.
The same Ready node list seen on the core.
```

`KUBECONFIG` is kubectl's standard client-setting variable, not a new lab address. Set it in each workstation terminal using this file. **TLS (Transport Layer Security)** authenticates/encrypts the API connection; `--tls-server-name` verifies the core's certificate identity while connecting to the local forward. Do not use `--insecure-skip-tls-verify`. This administrator copy is intentionally powerful; later use narrower access for other users. Do not paste its contents into an agent prompt.

3. If staying with one server, skip to Check. For two servers, change the generated profile's worker pair from the core pair to the second-node pair, then re-render:

```bash
# on the core server
cd "$KIT"
sed -i -e "s/^WORKER_NODE_NAME=.*/WORKER_NODE_NAME=$CORE2_NODE_NAME/" \
  -e "s/^WORKER_NODE_IP=.*/WORKER_NODE_IP=$CORE2_NODE_IP/" "site/$SITE.env"
scripts/render.sh "site/$SITE.env"
sudo kubeadm token create --print-join-command
```

You should see:

```text
The render completes, then a kubeadm join command containing the current API endpoint, a real bootstrap token and a real CA hash.
```

Treat that output as a credential and keep it private. On the second node run the exact printed command with `sudo` prefixed. This intentionally cannot be a literal published command: it contains fresh cluster credentials, and generating it is the safe way to obtain complete syntax. The output must contain no unfilled fields. The normal two-node profile passed to `cluster-init.sh` would print the same kind of join command at its end. We generated it explicitly because the initial profile was single-node.

After joining, label the second node and show its state:

```bash
# on the core server
kubectl label node "$CORE2_NODE_NAME" netlabs5g.io/location=cloud --overwrite
kubectl wait --for=condition=Ready "node/$CORE2_NODE_NAME" --timeout=300s
kubectl get nodes -o wide
```

You should see:

```text
The worker label is set, core2 condition met, and both expected nodes Ready with their planned InternalIP addresses.
```

The first node remains untainted because we began as a one-node cluster. That is valid for this lab; moving workload policy is a separate decision. Re-running the profile helper would reset the worker pair to one-node defaults, so preserve this deliberate profile change and review the diff before the next render.

4. With two nodes, run the cross-node SCTP test. The source uses `nicolaka/netshoot` and `socat`, a tool that connects two byte-stream endpoints. It explicitly records that `ncat` was missing in that image. The following creates disposable pods pinned to different nodes. The control-plane test pod includes the usual taint toleration so it also works with a freshly built two-node profile:

```bash
# on the core server
kubectl -n ran run ch02-s --restart=Never --image=nicolaka/netshoot \
  --overrides="$(python3 -c 'import json,sys; print(json.dumps({"spec":{"nodeName":sys.argv[1]}}))' "$CORE2_NODE_NAME")" -- sleep 3600
kubectl -n ran run ch02-c --restart=Never --image=nicolaka/netshoot \
  --overrides="$(python3 -c 'import json,sys; print(json.dumps({"spec":{"nodeName":sys.argv[1],"tolerations":[{"key":"node-role.kubernetes.io/control-plane","operator":"Exists","effect":"NoSchedule"}]}}))' "$CORE_NODE_NAME")" -- sleep 3600
kubectl -n ran wait --for=condition=Ready pod/ch02-s pod/ch02-c --timeout=180s
kubectl -n ran get pods ch02-s ch02-c -o wide
```

You should see:

```text
Both test pods are Ready, with ch02-s on core2 and ch02-c on core1 for the defaults.
```

The image name matches the kit's test, but is a mutable reference. Review/pin a trusted image digest before repeating this in a controlled build.

> **Not verified in our lab:** Confirm that the pinned netshoot image includes a build of `socat` with SCTP support.

In one core terminal run the echo listener:

```bash
# on the core server
kubectl -n ran exec ch02-s -- socat SCTP-LISTEN:38412,reuseaddr,fork EXEC:/bin/cat
```

You should see:

```text
No startup output; the listener stays running.
```

In a second core terminal send a known string and require its echo:

```bash
# on the core server
printf 'ch02-sctp-ok\n' | kubectl -n ran exec -i ch02-c -- timeout 8 \
  socat -t2 - "SCTP:$(kubectl -n ran get pod ch02-s -o jsonpath='{.status.podIP}'):38412" | grep -x 'ch02-sctp-ok'
```

You should see:

```text
ch02-sctp-ok
```

This is deliberately test output generated by the command, not an invented captured log. The server receives SCTP and `/bin/cat` echoes the payload. If either side lacks SCTP support, the string will not return. Stop the listener with Ctrl-C, then remove both test pods:

```bash
# on the core server
kubectl -n ran delete pod ch02-s ch02-c
```

You should see:

```text
Both named test pods are deleted.
```

**Check.** The workstation's `kubectl get nodes` must show the same cluster and Ready node set as the core. For two nodes, require the actual `ch02-sctp-ok` echo and placement evidence. For one node, record the cross-node test as not applicable; do not manufacture a cross-node PASS with two pods on the same machine.

**If it goes wrong.** A refused loopback API connection means the SSH forward is down or another local process owns port 16443. P3 means select the correct kubeconfig. A certificate error means inspect the copied cluster entry and intended certificate identity, not disable TLS. An SCTP failure requires checking both node modules, pod IPs, Calico and firewall ranges. Do not proceed to AMF troubleshooting with a failed generic SCTP test.

> **With an AI agent.** Let it inspect node names, pod placement and redacted errors. The human handles kubeconfig transfer and bootstrap tokens.
>
> ```text
> Verify the Chapter 2 workstation API path and optional cross-node SCTP test. Show node identities, pod placement and the actual echo result. Do not read or print kubeconfig credentials or join tokens. Do not disable TLS verification. Keep the test names confined to namespace ran and remove only those test pods afterwards.
> ```
>
> You confirm the two node placements and retain the echo gate output as a new evidence file rather than editing an earlier result.

## 2.10 Prepare the RAN host without starting a transmitter

**What we are doing.** Establish processor, kernel and USB prerequisites for later radio work. **AVX2 (Advanced Vector Extensions 2)** is an x86 processor instruction set that performs several arithmetic operations together. The radio software uses it for signal processing. A CPU **governor** chooses the frequency/performance policy. **Real-time** work must finish by a deadline; high average throughput alone is insufficient. A **slot** is a scheduled radio time interval. **USB (Universal Serial Bus)** connects the SDR; USB 3 provides the high-speed transport required for this sample stream.

**Why.** Fault R10 records thousands of “Timestamp … in the past” errors when a weak 68 W USB-C supply held the laptop CPU at 400 MHz. The full-power 130 W supply restored usable operation for that machine. Those are observed hardware facts, not a claim that every radio host needs exactly 130 W. The launcher tests for at least 1500 MHz under load; use the full-power supply appropriate to your own computer.

A genuine recorded warning in `captures/run_20260928_232744/gnb_1.log`, line 12171 after removing terminal colour escapes, is:

```text
[HW]     Timestamp error: Requested timestamp 10919607146 is in the past.
```

That line alone does not diagnose the charger: several timing failures can produce late samples. The source fault register supplies the charger diagnosis. Do not solve a timing warning by altering frequencies or gains before checking the machine.

**Before you start.** The host OS and key-only SSH gates pass. No gNB, automatic radio service or SDR utility is using a radio. Keep the SDR unplugged for processor tests if convenient. The **PHY (physical layer)** is the part of the radio stack performing waveform processing; its software build is Chapter 4's job.

**Steps.**

1. Check architecture and instructions:

```bash
# on the RAN host
source ~/lab.env
uname -m
uname -r
grep avx2 /proc/cpuinfo
grep -qw avx2 /proc/cpuinfo && printf 'PASS: AVX2 present\n'
nproc
```

You should see:

```text
x86_64
The installed kernel version; 7.0 was the recorded RAN kernel series, not a required replacement version.
CPU flag lines containing avx2.
PASS: AVX2 present
At least four available CPU threads for the minimum kit check.
```

A thread count is not a guarantee of adequate physical cores or sustained speed. The deployment-options source suggests roughly six to eight fast cores for the gNB in a combined-machine design. This chapter keeps core and RAN separate to avoid immediate CPU contention. Do not change `/proc/cpuinfo`; it reports what Linux sees.

2. Install only the transport and inspection prerequisites needed now. `wireguard-tools` supplies `wg` and `wg-quick`; `kmod` supplies `modprobe`; `util-linux` supplies `taskset`. Do not run the site's full prepare command merely to load SCTP: its default path can provision/flash connected bladeRF boards.

```bash
# on the RAN host
sudo apt-get update
sudo apt-get install -y wireguard-tools iproute2 iputils-ping kmod util-linux python3 usbutils
sudo modprobe sctp
printf 'sctp\n' | sudo tee /etc/modules-load.d/netlabs5g-sctp.conf >/dev/null
lsmod | grep '^sctp[[:space:]]'
```

You should see:

```text
A loaded sctp row after successful package installation and modprobe.
```

`ran/site/bootstrap.sh`, function `prepare()`, uses this same module and persistent filename. On Ubuntu, if `modprobe sctp` fails because the module is absent, its actual fallback is `apt-get install -y -q "linux-modules-extra-$(uname -r)"` followed by `modprobe sctp`. Have the human run that package command with `sudo` only after confirming a module-availability failure for the installed kernel. Its success condition remains a working SCTP module, not just an installed package name.

3. Select the performance policy without running `5g-up`:

```bash
# on the RAN host
if command -v powerprofilesctl >/dev/null && powerprofilesctl set performance; then
  powerprofilesctl get
else
  printf 'performance\n' | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor >/dev/null
  cat /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor
fi
```

You should see:

```text
performance
```

The fallback prints one `performance` line per exposed policy file. `powerprofilesctl` is the desktop power-profile service's client. The fallback writes the kernel's frequency-policy files directly. If neither interface exists, investigate the CPU driver and platform rather than recording a pass. The policy may need reapplying after reboot; the later launcher applies it at each start.

4. Reproduce only the launcher's CPU test, not its radio start. **MHz (megahertz)** means a million cycles per second. The kernel file used here reports kHz, so divide by 1000. `taskset` binds a process to a selected CPU; `timeout` bounds its lifetime:

```bash
# on the RAN host
python3 - <<'PY'
from pathlib import Path
import subprocess, time
p = Path('/sys/devices/system/cpu/cpu2/cpufreq/scaling_cur_freq')
if not p.is_file():
    raise SystemExit('STOP: CPU frequency file absent; obtain a platform-specific under-load measurement')
burn = subprocess.Popen(['taskset', '-c', '2', 'timeout', '2', 'sh', '-c', 'while :; do :; done'])
try:
    time.sleep(1)
    mhz = int(p.read_text()) // 1000
finally:
    burn.wait()
print('Measured CPU MHz:', mhz)
if mhz < 1500:
    raise SystemExit('STOP: below the launcher threshold; inspect charger, cooling and power limits')
print('PASS: CPU at least 1500 MHz under load')
PY
```

You should see:

```text
Measured CPU MHz: followed by the observed value
PASS: CPU at least 1500 MHz under load
```

In `ran/scripts/5g-up.sh`, lines 125–137, the actual pre-flight starts `taskset -c 2 timeout 2 sh -c 'while :; do :; done'`, samples after one second and requires `[ "$MHZ" -ge 1500 ]`. The launcher's check is skipped when that sysfs file is unreadable. Our commissioning gate refuses to turn that absence into a pass; obtain a platform-appropriate measurement. Neither a short test nor a performance governor proves sustained thermal stability. Later radio checks must still watch deadline misses and temperatures.

5. Inspect USB topology with the human at the machine:

```bash
# on the RAN host
lsusb -t
```

You should see:

```text
A USB topology tree. A connected high-speed radio must negotiate a SuperSpeed link, commonly shown as 5000M or higher, rather than 480M.
```

The command does not open or transmit with an SDR. An unplugged SDR cannot appear, so record the chosen port now and verify the negotiated link when connecting it in Chapter 6. A **root port** belongs directly to a host controller; multiple sockets on a hub still share its upstream capacity. Use a suitable powered hub when necessary, check its upstream speed and supply, and provide cooling. Fault R11 records a board dropping from USB at high transmit gain due to heat/power. Do not raise gain to test a supply in this chapter.

The actual low-latency preparation used in these scripts is modest: full power, performance policy, AVX2, SCTP and avoiding competing CPU work. `autostart_setup()` in `ran/site/bootstrap.sh` later masks sleep/hibernate targets, checks network auto-connect and calls `ac_power_on()`. Do not invoke it now: it also enables the gNB service. These two files do not install a special real-time kernel, isolate CPUs with boot parameters or promise a deterministic worst-case latency. Later combined-role deployments use explicit CPU partitioning; those settings are not prerequisites for this separate-host foundation.

**Check.** Require the AVX2 message, a loaded SCTP module, performance policy, a measured frequency at or above 1500 MHz, and a recorded suitable USB port/power arrangement. Repeat processor checks after reboot and after changing chargers. Radio operation is still prohibited at this point in the build sequence.

**If it goes wrong.** A CPU stuck near 400 MHz under load suggests the recorded charger/power-limit problem; unplug a weak charging dock and connect the correct supply. If that does not resolve it, check cooling and firmware limits. No AVX2 means choose another CPU or a separately validated software build; do not fake the capability check. A 480M USB link means change cable/port/topology before attempting radio sample streaming.

> **With an AI agent.** Give it only processor, governor, module and topology outputs. Permit these bounded software checks; do not permit launching or firmware operations.
>
> ```text
> Check this RAN host against Chapter 2 using the bounded CPU pre-flight only. Show AVX2, SCTP, governor and measured MHz. Explain any missing sysfs interface. Do not run 5g-up, bootstrap prepare/autostart, bladeRF-cli, change radio settings or flash firmware. The human will verify the supply and USB port.
> ```
>
> The human owns the radio and every future transmit decision. A sandbox without hardware access can review output; it cannot certify a cable or supply.

## 2.11 Pass the direct-LAN transport gate, Option B

**What we are doing.** Confirm the RAN's route towards the future AMF service. **N3** is the user-data interface between gNB and UPF. It carries **GTP-U (GPRS Tunnelling Protocol, User plane)** over UDP port 2152. N2 carries NGAP over SCTP port 38412. **N4** is the interface between **SMF (Session Management Function)**, which manages data sessions, and UPF; its **PFCP (Packet Forwarding Control Protocol)** uses UDP port 8805. Those names label the real paths in the diagrams; N4 stays inside the core network.

**Why.** For the default LAN build, the correct transport is the ordinary Ethernet path. There is no benefit in introducing tunnel keys, an endpoint firewall or an extra packet-size limit. A route lookup proves the local route decision, not the availability of an application that has not yet been deployed.

**Before you start.** The cluster and RAN preparation gates pass. Your profile says `TRANSPORT=lan`. `$AMF_N2_IP`, `$UPF_N3_IP` and `$IMS_UPF_N3_IP` are inside the excluded MetalLB range. Do not claim an SCTP AMF connection yet; Chapter 3 supplies the server process.

**Steps.**

1. Ask the RAN kernel how it would send an AMF packet:

```bash
# on the RAN host
source ~/lab.env
ip route get "$AMF_N2_IP"
ip route get "$UPF_N3_IP"
ip route get "$IMS_UPF_N3_IP"
```

You should see:

```text
Each destination uses the RAN's LAN NIC and source 10.10.0.50 for the default lab.
There is no wg0 path for these destinations in Option B.
```

2. Compare that NIC with `RAN_IF` and the profile's `RAN_CAPTURE_IF`. Keep `TRANSPORT=lan` when later sourcing the rendered environment for the launcher. Its source explicitly skips the WireGuard ping/restart block in LAN mode.

**Check.** `ip route get "$AMF_N2_IP"` must choose the intended LAN interface and source address. Record this as **route passed; AMF service pending Chapter 3**. The later AMF connection gate tests SCTP to a real Service; do not replace it with ping. There is nothing to run in section 2.12 for Option B.

**If it goes wrong.** A tunnel route left from an earlier experiment means inspect the existing tunnel's route claims before changing the profile. A route via the Internet gateway when the AMF should be local usually means the RAN address/prefix is wrong. An absent ARP response before the Service exists is not a failed route lookup. After deployment, an unreachable allocated service requires checking MetalLB advertisements and endpoint readiness.

> **With an AI agent.** Give it the three route outputs and non-secret profile. Permit read-only comparison.
>
> ```text
> Verify Option B's AMF and UPF routes against ~/lab.env. Show destination, interface and source for each. Do not start WireGuard or declare the AMF reachable before its SCTP service exists. Preserve the distinction between route selection and application readiness.
> ```
>
> You confirm the physical NIC and carry the pending application gate into Chapter 3.

## 2.12 Build the WireGuard transport, Option A

**What we are doing.** Configure **WireGuard**, an encrypted IP tunnel between the RAN and the core's tunnel node. A **peer** is an authenticated endpoint identified by its public key. **Encapsulation** puts one packet inside another. The original SCTP or GTP-U packet is carried inside ordinary UDP packets to the tunnel endpoint.

**Why.** Networks and NAT devices that handle web traffic well can mishandle native SCTP. WireGuard lets the RAN initiate a UDP path through NAT while the core needs one exposed UDP port. It does not make a UDP-blocking network magically work. Use the measurements in section 2.3 and an actual handshake. The TCP fallback is mentioned only here: Chapter 11 explains it. Do not add that fallback as an extra unknown during first commissioning.

**Before you start.** Skip this entire section for Option B. For Option A obtain the core's endpoint from its operator, confirm inbound UDP `$WG_PORT` is allowed there, and confirm return routing on the core LAN. The RAN's Internet-side subnet must not overlap the core's `$LAB_CIDR`, `$POD_CIDR`, `$SERVICE_CIDR` or `$WG_SUBNET`. On a remote RAN, `$LAB_GW` still describes the core lab's router; it is not a command to replace the remote site's default route. If this uses a separately hosted core, adjust the core node values in `~/lab.env` before rendering. Never copy the source documents' real endpoints.

![Figure 2-3: WireGuard carries N2 and N3 between the remote RAN and core](images/diagrams/ch02-wireguard.svg)
*Figure 2-3: WireGuard carries the inner SCTP/UDP paths over UDP 51820. Other core nodes need a return route through the tunnel node. The remote Internet-side address is deliberately unspecified.*

**Steps.**

1. Change the transport inputs in `~/lab.env` on all hosts. Use the defaults from section 2.5, set `TRANSPORT=wireguard` and `UE_MTU=1340`, and enter the privately obtained endpoint. The interactive command stores a value rather than publishing a fake address:

```bash
# on the core server, in a private terminal
source ~/lab.env
export TRANSPORT=wireguard
export UE_MTU=1340
read -r -p 'Core endpoint address or DNS name supplied by its operator: ' CP_PUBLIC_IP
export CP_PUBLIC_IP
test -n "$CP_PUBLIC_IP" || exit 1
cd "$KIT"
python3 book/tools/ch02-site-profile.py > "/tmp/ch02-${SITE}.profile" &&
  bash -n "/tmp/ch02-${SITE}.profile" &&
  install -m 600 "/tmp/ch02-${SITE}.profile" "site/$SITE.env" || exit 1
rm "/tmp/ch02-${SITE}.profile"
scripts/render.sh "site/$SITE.env"
```

You should see:

```text
A completed render including wireguard/wg0-server.conf and wireguard/wg0-client.conf.
```

Persist the endpoint and both changed settings in your private `~/lab.env` before the next terminal reload. The endpoint is a hostname or address only, with no port suffix; `$WG_PORT` supplies the port. The helper uses `$WG_CLIENT_IP` for `RAN_NG_IP` and `wg0` for capture. Preserve/reapply the second-worker pair if section 2.9 added it; the helper intentionally starts from one-server defaults. Transfer the reviewed non-secret generated files to the RAN's matching kit path. Do not print the complete profile into public evidence after adding a real endpoint.

2. Inspect the two rendered templates locally. Here is their complete functional content before keys are installed, expressed using the chapter's variables. These blocks explain the configuration; they are not files to paste with unexpanded shell variables or invented keys:

```ini
# server: /etc/wireguard/wg0.conf on the core tunnel node
[Interface]
Address = ${WG_SERVER_IP}/24
ListenPort = ${WG_PORT}
PrivateKey = supplied privately by ch02-wireguard.py
MTU = 1420

[Peer]
PublicKey = read from the verified RAN public-key file
AllowedIPs = ${WG_CLIENT_IP}/32
```

```ini
# client: /etc/wireguard/wg0.conf on the RAN host
[Interface]
Address = ${WG_CLIENT_IP}/24
PrivateKey = supplied privately by ch02-wireguard.py
MTU = 1420

[Peer]
PublicKey = read from the verified core public-key file
Endpoint = ${CP_PUBLIC_IP}:${WG_PORT}
AllowedIPs = ${WG_SUBNET}, ${LAB_CIDR}, ${POD_CIDR}
PersistentKeepalive = 25
```

The real templates are `$KIT/cloud/wireguard/wg0-server.conf.tmpl` and `wg0-client.conf.tmpl`. They contain key placeholders that our helper replaces in protected runtime files. They do not explicitly set MTU; the helper adds that one line in the Interface section to make the tested 1420-byte budget explicit. The client template uses the kit's `UNDERLAY_CIDR`, mapped from `LAB_CIDR` above. Both templates hard-code `/24` on their Interface address. Keep `WG_SUBNET` as the documented `/24`; a different prefix needs a reviewed template/helper change.

`AllowedIPs` has two jobs: it chooses which outgoing destinations use a peer, and it validates which inner source addresses are accepted from that peer. The server expects this RAN's single tunnel `/32`. The RAN must accept the tunnel subnet, core underlay and pod sources. Fault T4 was one-way data because valid replies came from a worker/pod address after Calico translation and the client's narrow list silently rejected them. Do not “tighten” the list to the hub's one tunnel address. `PersistentKeepalive = 25` maintains a NAT mapping by sending periodic authenticated traffic. It is not an NTP interval or an SCTP heartbeat.

3. Generate a private key locally on each endpoint. Do not generate both private keys on the workstation. Install the transport package on the core if necessary, then run the helper. It calls `wg genkey` with captured output, stores the private key root-only, and calls `wg pubkey` to emit only the public half:

```bash
# on the core tunnel node, then independently on the RAN host
source ~/lab.env
sudo apt-get install -y wireguard-tools
sudo python3 "$KIT/book/tools/ch02-wireguard.py" key > "$HOME/ch02-public.pub"
test -s "$HOME/ch02-public.pub" && printf 'PASS: local public-key file exists\n'
```

You should see:

```text
PASS: local public-key file exists
```

The private file is `/etc/wireguard/ch02-private.key`, mode 600 in a mode-700 directory. Do not open, paste or commit it. Repeating `key` reuses that protected local file and re-emits its public key; it does not rotate an active peer silently. The helper never prints private data, never brings up an interface and refuses to overwrite an existing `wg0.conf` in the configuration step. Fault T3 arose because `sudo` does not elevate a shell's `>` redirection. Here the privileged helper writes the private file internally; the unprivileged redirection receives public data only.

4. Exchange just the public files over independently verified SSH connections. For the default directly reachable lab demonstration, use the workstation as courier:

```bash
# on your workstation
source ~/lab.env
scp -i "$HOME/.ssh/ch02-admin" "$LAB_USER@$CORE_NODE_IP:ch02-public.pub" /tmp/ch02-core-public.pub
scp -i "$HOME/.ssh/ch02-admin" "$LAB_USER@$RAN_HOST_IP:ch02-public.pub" /tmp/ch02-ran-public.pub
scp -i "$HOME/.ssh/ch02-admin" /tmp/ch02-ran-public.pub "$LAB_USER@$CORE_NODE_IP:ch02-peer.pub"
scp -i "$HOME/.ssh/ch02-admin" /tmp/ch02-core-public.pub "$LAB_USER@$RAN_HOST_IP:ch02-peer.pub"
```

You should see:

```text
Four completed public-file transfers.
```

In a genuinely remote deployment the two private node addresses may not both be reachable from the workstation yet. Use each machine's retained console or existing verified management path to transfer these public files; do not expose SSH broadly or depend on the tunnel that is still being built. Compare each received public file with the originating endpoint locally over that independent channel. Public keys are not secrets, but this book still does not publish your keys. No private file crosses hosts.

5. On the core install from the server template, and on the RAN from the client template:

```bash
# on the core tunnel node
sudo python3 "$KIT/book/tools/ch02-wireguard.py" configure \
  --template "$KIT/rendered/$SITE/wireguard/wg0-server.conf" --peer-public "$HOME/ch02-peer.pub"
```

```bash
# on the RAN host
sudo python3 "$KIT/book/tools/ch02-wireguard.py" configure \
  --template "$KIT/rendered/$SITE/wireguard/wg0-client.conf" --peer-public "$HOME/ch02-peer.pub"
```

You should see on each:

```text
PASS: protected wg0.conf installed; interface remains stopped
```

The helper checks key encodings, requires exactly one key field of each kind, rejects unresolved template fields and writes the runtime config with exclusive creation and mode 600. It adds `MTU = 1420`; every other functional setting comes from the rendered template. Do not `cat` the installed file to prove installation. Its contents include the private key. Existing configs require local human review, not blind replacement.

6. On the tunnel node install the exact kernel settings from `cloud/k8s-base/sysctl/99-wg.conf`:

```bash
# on the core tunnel node
sudo cp "$KIT/cloud/k8s-base/sysctl/99-wg.conf" /etc/sysctl.d/99-wg.conf
sudo sysctl --system
sysctl net.ipv4.ip_forward net.ipv4.conf.all.rp_filter
```

You should see these values among the reload output and in the final query:

```text
net.ipv4.ip_forward = 1
net.ipv4.conf.all.rp_filter = 2
```

Forwarding carries packets beyond the tunnel node. `rp_filter=2` is loose source-route validation, allowing asymmetric routing when a valid route to the source exists through another interface. It does not install a route or authorise a WireGuard peer by itself.

7. Address fault T2 on the RAN before starting the tunnel. The fault register records a tunnel up but nothing routed because `/etc/iproute2/rt_tables` was missing. This file maps routing-table names to numbers. Preserve an existing local file; create the compatibility symlink only when absent:

```bash
# on the RAN host
sudo mkdir -p /etc/iproute2
if ! test -e /etc/iproute2/rt_tables; then
  test -f /usr/share/iproute2/rt_tables || exit 1
  sudo ln -s /usr/share/iproute2/rt_tables /etc/iproute2/rt_tables
fi
test -r /etc/iproute2/rt_tables && printf 'PASS: routing-table names file readable\n'
```

You should see:

```text
PASS: routing-table names file readable
```

A dangling symlink requires inspection; do not replace a hand-maintained routing-table file with `ln -sf` just because an older runbook did so. The simple routes here may not exercise every named-table code path, but the source fault's compatibility fix belongs in the foundation.

8. Start the endpoints and inspect the real route and authenticated traffic:

```bash
# on the core tunnel node, then on the RAN host
sudo systemctl enable --now wg-quick@wg0
systemctl is-active wg-quick@wg0
```

You should see:

```text
active
```

Then on the RAN:

```bash
# on the RAN host
ping -c 3 "$WG_SERVER_IP"
sudo wg show wg0 latest-handshakes
sudo wg show wg0 transfer
ip -d link show wg0
ip route get "$AMF_N2_IP"
```

You should see:

```text
3 packets transmitted, 3 received, 0% packet loss
A non-zero recent handshake timestamp for the intended peer.
Non-zero received and transmitted byte counters after the ping.
wg0 has mtu 1420.
The AMF route uses wg0 with source 10.200.0.2 for the defaults.
```

The `wg` commands also show public peer identifiers: inspect privately and redact them from shared evidence. A zero handshake timestamp means no successful handshake, even if the interface says active. A stale non-zero timestamp is not proof of current connectivity. The ping generates current traffic; compare timestamps/counters before and after if necessary.

9. If another core node runs workloads, give it the return route. Do not run this on the tunnel node itself:

```bash
# on each other core cluster node
source ~/lab.env
sudo env WG_SUBNET="$WG_SUBNET" CP_NODE_IP="$CORE_NODE_IP" "$KIT/cloud/k8s-base/worker-route.sh"
ip route get "$WG_CLIENT_IP"
systemctl is-enabled wg-return-route.service
```

You should see:

```text
A route for 10.200.0.0/24 via 10.10.0.11 for the default address plan.
The RAN tunnel address is routed via the core tunnel node, not the worker's Internet default route.
enabled
```

`worker-route.sh` requires root, validates a private IPv4 subnet and next-hop address, then writes `/etc/systemd/system/wg-return-route.service`. Its `ExecStart=/sbin/ip route replace $WG_SUBNET via $VIA` installs the route after the network is online. It enables/restarts that oneshot service so the route survives reboot. An optional `EXTRA_ROUTED_CIDRS` loop exists in the script, but this chapter does not use it. Fault T5 was the missing return route: a packet could reach a UPF while the reply escaped through another gateway. With only one core/tunnel node, this step is not applicable.

10. Keep the packet-size budget consistent. The outer Ethernet/IP path must carry WireGuard overhead. Inside the 1420-byte WireGuard interface, N3 carries a further IP/UDP/GTP-U envelope around the UE packet. The conservative tested setting is `UE_MTU=1340`, rather than the LAN's `1400`. Do not subtract one guessed fixed header size and ignore extension headers or another tunnel. The precise end-to-end budget depends on the actual path; fault T6 was large payloads hanging with 1400 inside this arrangement. Re-rendered core values now contain `mtu: 1340`; Chapter 3 deploys them. A working small ping does not validate that later user-data budget.

**Check.** Require a current authenticated handshake, bidirectional counters, successful hub-address ping, `wg0` MTU 1420, AMF route through `wg0`, and a persisted return route on every other core node. Check private key/config permissions without revealing contents:

```bash
# on each WireGuard endpoint
sudo stat -c '%a %U %n' /etc/wireguard/ch02-private.key /etc/wireguard/wg0.conf
```

You should see:

```text
600 root /etc/wireguard/ch02-private.key
600 root /etc/wireguard/wg0.conf
```

Record UE MTU 1340 as the selected configuration, with the end-to-end large-payload test pending the core and UE chapters. Do not ping MetalLB addresses as the tunnel gate: their silence does not establish a broken tunnel.

**If it goes wrong.** T2: inspect the routing-table names file. T3: private file creation belongs in the privileged helper, not an unprivileged redirection. T4: inspect the client's full inner-source allowlist. T5: inspect worker return routes. T6: inspect the rendered MTU and actual link MTU. No handshake requires checking endpoint, public-key pairing, UDP policy and current traffic; it is not an excuse to disable key authentication. If several peers fail together, repeat service-specific UDP probes before making a transport-wide claim. A confirmed restriction may justify Chapter 11's TCP fallback after the basic configuration has been checked.

> **With an AI agent.** Give it redacted route, interface, handshake-age and counter observations, plus the public templates. The human runs key/config installation. Never expose private-key files to an agent prompt or print them in evidence.
>
> ```text
> Review Option A against Chapter 2 using public templates and redacted observations only. Check endpoint reachability evidence, AllowedIPs in both directions, loose reverse-path filtering, other-node return routes, rt_tables and the 1420/1340 MTU plan. Do not open private-key files, replace an existing tunnel config, start a gNB or enable TCP fallback. Require current bidirectional tunnel evidence and list application gates still pending.
> ```
>
> You verify the independent public-key exchange and the actual handshake. The agent cannot infer a good key pairing from interface state alone.

## 2.13 Foundation checklist and hand-off

Tick only observed gates. A configuration value, an accepted manifest and a running application are different kinds of evidence.

- The isolated lab LAN has the router at `LAB_GW`, the planned static hosts, and a DHCP interval excluding the entire MetalLB range.
- The core and RAN retain their intended OS, hostname, static LAN settings where applicable, and local name resolution after reboot.
- Each host downloads packages through a working resolver and has a selected Chrony source. Outside UDP observations are recorded per service rather than generalised.
- The human checked AC recovery, error prompts, actual power feeds and the RAN supply. Any untested physical recovery remains explicitly unverified.
- Key-only SSH works from the workstation, password SSH is rejected, console/sudo access remains usable, and the host firewall/update policy is reviewed.
- Every cluster node has swap off, the required kernel features, forwarding, SCTP established timeout 432000, systemd cgroups and the exact Kubernetes 1.30.14 installation.
- The reviewed site profile maps book variables correctly, renders successfully, and preserves the RAN's own interface name. Generated files contain the intended pool and endpoint values.
- The cluster has the intended Ready nodes, Calico pool, MetalLB pool/advertisement and default local-path class. The one-node control-plane taint and load-balancer exclusion label do not prevent intended use.
- The workstation's kubeconfig reaches the same API through verified TLS. A two-node build additionally has a real cross-node SCTP echo, with test pods removed.
- The RAN has AVX2, SCTP, performance policy, measured CPU speed at least 1500 MHz, and a reviewed USB/power arrangement. No transmitter has been started.
- Option B has the correct direct AMF route. Option A instead has a current tunnel handshake, bidirectional traffic, the 1420/1340 MTU plan and persisted return routes where needed. AMF application connectivity and large UE packets remain later gates.

The following terms are the glossary input. Repeated definitions in the chapter make the relevant sections usable at the bench; the list collects them in one place.

### 2.13.1 Terms introduced in this chapter

- Host; workstation — a lab computer; the administration computer.
- SSD; GB; x86-64 — solid-state storage; decimal billion bytes; the 64-bit processor architecture used here.
- Route; ICMP; tunnel — next-hop choice; diagnostic-message protocol; path carrying packets inside packets.
- PyYAML; HA — Python YAML library; high availability under selected failures.
- OS; kernel — operating system; its hardware/resource-management core.
- Core — the mobile-network software handling subscriber access and sessions.
- RAN; gNB; OAI — Radio Access Network; 5G base station; OpenAirInterface radio implementation.
- UE; SDR — subscriber device; software-defined radio converting samples to and from radio signals.
- LAN; Ethernet — local network; the wired link technology used here.
- Router; switch — forwards IP packets between networks; forwards Ethernet frames within a local network.
- IP address; subnet; CIDR — interface packet address; directly reachable address group; address/prefix notation.
- Gateway; static address — router for non-local traffic; explicitly configured interface address.
- DHCP — Dynamic Host Configuration Protocol, which leases addresses dynamically.
- NAT; DNAT — address translation; destination-address translation specifically.
- ARP; L2 — IPv4 neighbour-address discovery; Ethernet's local delivery layer.
- DNS; resolver — name-information system; service answering name queries.
- UDP; TCP; port — datagram transport; reliable ordered-stream transport; transport endpoint number.
- NTP; Chrony; UTC — clock-synchronisation protocol; its implementation here; shared time reference.
- STUN; QUIC — protocol probing translated UDP paths; transport protocol carried over UDP.
- Shell; source; export — command interpreter; execute a file in that shell; pass a variable to child processes.
- Netplan; YAML; NIC — Ubuntu network-description system; indentation-based configuration format; network interface card.
- Hostname; hosts file — local machine name; local name-to-address mapping file.
- NetworkManager; systemd; systemd-resolved — network manager; service manager; local resolver service.
- OpenSSH; SSH — implementation and protocol for authenticated encrypted remote access.
- LTS; glibc — extended-support release designation; GNU C library used by compiled applications.
- Console; root; sudo — retained local/management access; privileged administrator; authorised privilege-elevation tool.
- Firmware; BIOS; UEFI — pre-OS machine software; older firmware interface; newer firmware interface.
- PSU; AC; UPS — power supply unit; mains alternating current; temporary backup power supply.
- Virtualisation — running virtual machines with their own operating-system kernels.
- CPU; AVX2; MHz — processor; vector arithmetic instruction set; millions of cycles per second.
- Governor; real-time; slot — CPU frequency policy; work with deadlines; scheduled radio time interval.
- PHY; USB; root port — waveform-processing layer; peripheral bus; port directly attached to a host controller.
- Site profile; template; rendering — trusted deployment assignments; parameterised input; generation of concrete files.
- Underlay — ordinary physical/IP network carrying cluster or tunnel traffic.
- ConfigMap — Kubernetes object holding non-secret configuration data.
- AMF — Access and Mobility Management Function, managing access and mobility.
- UPF — User Plane Function, forwarding UE data.
- IMS — IP Multimedia Subsystem, supplying calls and multimedia-service signalling.
- PLMN; MCC; MNC — mobile-network identity; its country-code and network-code parts.
- TAC — Tracking Area Code, identifying a mobility tracking area.
- SST; SD — Slice/Service Type and Slice Differentiator, identifying a logical slice selection.
- MTU — maximum IP packet size offered at a given interface/path layer without fragmentation there.
- Hardening; firewall; nftables — reducing unnecessary access; packet-filter policy; Linux filtering framework.
- Public-key authentication; fingerprint — proof of private-key possession; compact key identifier for comparison.
- Passphrase; host key — private-key encryption phrase; key authenticating an SSH server.
- Agent forwarding; port forwarding — exposing a local key agent remotely; carrying a selected connection through SSH.
- Baseline; hash; file mode — reviewed comparison state; content-change identifier; owner/group/other access permissions.
- Origin; unattended upgrades — package-archive source identity; automatic updates under a configured policy.
- Cron; systemd unit — recurring-job scheduler; managed service/resource description.
- Kubernetes; cluster; node — container-workload manager; managed machine group; one member.
- Container; container image — isolated process environment sharing the host kernel; packaged filesystem and metadata.
- Linux namespace — isolated view of selected kernel resources.
- GPRS — historical General Packet Radio Service name retained in GTP-U.
- containerd; CRI; crictl — container runtime; kubelet/runtime interface; runtime inspection client.
- cgroup; pod sandbox; pause — process resource-accounting group; shared pod namespace foundation; its infrastructure image.
- kubelet; kubeadm; kubectl — node agent; cluster bootstrap/join tool; administrator's API client.
- Swap; kernel module; sysctl — disk-backed memory paging; loadable kernel component; configurable kernel parameter.
- SCTP; association; conntrack — message-oriented transport; its peer relationship; kernel flow-state tracking.
- NGAP; N2 — gNB/core control protocol; interface carrying it to the AMF.
- N3; GTP-U — gNB/UPF data interface; its UDP tunnelling protocol.
- SMF; N4; PFCP — Session Management Function; its UPF control interface; forwarding-control protocol.
- Inotify — filesystem-change notification mechanism with per-user resource limits.
- iptables; nft backend — older filtering command interface; implementation using nftables internally.
- APT; GPG; SHA-256 — package manager; archive-signature tooling; cryptographic content-hash algorithm.
- Control plane; worker — components maintaining cluster state; node role running applications.
- API; API server; etcd — software request interface; cluster request endpoint; cluster-state store.
- Scheduler; controller — chooses nodes for pods; reconciles actual and requested state.
- Pod; Deployment — shared-network container group; controller maintaining replaceable application pods.
- Service; ClusterIP — stable pod-access abstraction; its cluster-internal virtual-address type.
- LoadBalancer; MetalLB; speaker — external-address Service type; its LAN implementation; address-announcing node component.
- Headless Service — Service whose DNS discovery returns endpoint addresses without a virtual ClusterIP.
- Namespace; CNI; Calico — object scope; container networking plugin interface; pod-network implementation.
- Operator; CRD — specialised reconciliation controller; extension defining a Kubernetes object type.
- VXLAN; encapsulation; routing — network encapsulation protocol; wrapping packets; forwarding using IP routes.
- InternalIP; host networking — node-advertised cluster address; pod use of a node's network.
- Taint; toleration — scheduling restriction; pod permission to accept that restriction.
- Service subnet — address space reserved for cluster-internal Service IPs.
- PV; PVC; StorageClass — persistent storage resource; request for it; provisioning policy.
- local-path; Longhorn — node-local volume provisioner; later replicated storage system.
- Helm; chart; release — resource-package tool; package; named installed instance.
- Kubeconfig; CA; TLS — API connection/credential file; certificate issuer; authenticated encrypted transport.
- Certificate; bootstrap token — identity/public-key binding; temporary node-join credential.
- Loopback; peer; WireGuard — host-local network path; authenticated tunnel endpoint; encrypted IP tunnel implementation.
- Reverse-path filtering — source-route validation that may reject asymmetric paths when configured strictly.
- Git; worktree; diff — version-control system; editable checkout; comparison of file versions.
- Gate; exit status — required acceptance observation; command's numerical success/failure result.

### 2.13.2 Sources and where we go next

- Foundation scripts and configuration in [`node-harden.sh`](../cloud/k8s-base/node-harden.sh), [`node-state.sh`](../cloud/k8s-base/node-state.sh), [`node-prep.sh`](../cloud/k8s-base/node-prep.sh), [`cluster-init.sh`](../cloud/k8s-base/cluster-init.sh), [`cluster-guard.py`](../cloud/k8s-base/cluster-guard.py), [`worker-route.sh`](../cloud/k8s-base/worker-route.sh), the [sysctl files](../cloud/k8s-base/sysctl/), [Calico template](../cloud/k8s-base/calico-installation.yaml.tmpl), [MetalLB template](../cloud/k8s-base/metallb-pool.yaml.tmpl), [WireGuard templates](../cloud/wireguard/), [LAN profile example](../site/local-lan.example.env), [`render.sh`](../scripts/render.sh), [`5g-up.sh`](../ran/scripts/5g-up.sh) and [`bootstrap.sh`](../ran/site/bootstrap.sh).


- Ubuntu build support in [`tracked-changes.diff`](../ran/oai/snapshot/tracked-changes.diff) and `check_supported_distribution()` in the deployed OAI `cmake_targets/tools/build_helper`.

Next is [Chapter 3 — The 5G core: Open5GS on Kubernetes](03-5g-core.md). Take forward the reviewed profile, rendered files, exact node list, selected transport and gate evidence. Chapter 3 can now test application behaviour on a foundation whose independent network and host prerequisites have been checked.

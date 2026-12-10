# Lesson 2 — The lab in a day

**You will have:** two Ubuntu machines on fixed addresses with the kit and `lab.env`, key-only SSH, a host firewall, and a one-node Kubernetes cluster on the core server with its load-balancer addresses ready for the core.

**Time:** most of a day, mainly OS installation and downloads.

**Needs:** Lesson 0 done on your workstation.

**Go deeper:** manual Chapter 2.

## 2.1 The address plan

The defaults below make every later command work unchanged. If your LAN differs, change `lab.env` once, before anything else.

Table 2-1: The default lab addresses.

| What | Address | Variable |
|---|---|---|
| Lab LAN | `10.10.0.0/24` | `LAB_CIDR` |
| Router, gateway and DNS | `10.10.0.1` | `LAB_GW`, `LAB_DNS` |
| Core server `core1` | `10.10.0.11` | `CORE_NODE_IP` |
| RAN host `ran1` | `10.10.0.50` | `RAN_HOST_IP` |
| Your workstation | `10.10.0.100` | `WORKSTATION_IP` |
| Router's DHCP pool | `10.10.0.150`–`199` | `LAB_DHCP_START`, `LAB_DHCP_END` |
| Load-balancer pool on the core | `10.10.0.240`–`250` | `METALLB_RANGE` |
| AMF (N2), internet UPF (N3) | `10.10.0.241`, `10.10.0.242` | `AMF_N2_IP`, `UPF_N3_IP` |
| Near-RT RIC (E2) | `10.10.0.247` | `RIC_E2_IP` |

The load-balancer pool must sit outside the router's DHCP pool. **MetalLB** gives Kubernetes services these fixed LAN addresses, so the gNB always finds the AMF at `10.10.0.241` even when the AMF's container moves.

## 2.2 Install Ubuntu on both machines

1. Install **Ubuntu Server 24.04** on the core server and on the RAN host. In the installer, create the user `labuser`, tick **Install OpenSSH server**, and accept DHCP networking for now.
2. On each machine's console, note its current address:

   ```bash
   # on each new machine, from its console
   ip -br -4 address
   ```

## 2.3 Put the kit and lab.env on each machine

From your workstation, copy the bundle and your `lab.env` to each machine and clone the kit there. Run this once for each machine, typing the address from step 2.2.

```bash
# on your workstation
source ~/lab.env
read -r -p 'Current address of the new machine: ' HOST
scp "$KIT_GIT_URL" ~/lab.env "$LAB_USER@$HOST:"
ssh -t "$LAB_USER@$HOST" 'sudo apt-get update && sudo apt-get install -y git &&
  git clone ~/netlabs-ug-5g.bundle ~/netlabs-ug-5g && chmod 600 ~/lab.env'
ssh "$LAB_USER@$HOST" 'grep -qxF "source ~/lab.env" ~/.bashrc || printf "\n%s\n" "source ~/lab.env" >> ~/.bashrc'
```

You should see the clone finish with no error. `ssh -t` gives `sudo` a terminal for its password.

## 2.4 Fix the addresses, names and time

1. Give the core server its fixed address. `netplan try` rolls back after 120 seconds unless you confirm, so a typo cannot lock you out:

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

   Confirm when asked. Before that, check that `echo "$CORE_IF"` names the wired port. Netplan merges every file in `/etc/netplan/`, so the installer's own file (`50-cloud-init.yaml` or `00-installer-config.yaml`) stays active too. If `ip -br -4 address` still shows a DHCP address beside `10.10.0.11` after you confirm, and the installer's file configures only this port, move it out of `/etc/netplan/` and run `sudo netplan try` again. If that file is `50-cloud-init.yaml`, first stop cloud-init from rewriting it at boot: `echo 'network: {config: disabled}' | sudo tee /etc/cloud/cloud.cfg.d/99-disable-network-config.cfg`.

   Then do the same on the RAN host with its own interface and address:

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

2. Set the host names and the hosts file on both machines. Run `sudo hostnamectl set-hostname core1` on the core server and `sudo hostnamectl set-hostname ran1` on the RAN host first. Then, on each:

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
   getent hosts "$CORE_NODE_NAME" "$RAN_HOST_NAME"
   ```

   You should see `core1` and `ran1` with their addresses.

3. Synchronise time on both machines. Kubernetes certificates and log comparisons need correct clocks:

   ```bash
   # on each host
   source ~/lab.env
   sudo apt-get install -y dnsutils chrony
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
   chronyc tracking | sed -n '/Leap status/p'
   ```

   You should see `Leap status     : Normal` once synchronisation completes.

**If it fails.** No DNS answers: your network may block outside resolvers; set `LAB_DNS` to the local resolver. No time source: set `LAB_NTP` to a local time server (manual section 2.3).

## 2.5 Generate the site profile and render the configuration

A **site profile** (`site/$SITE.env`) is the kit's own list of addresses and identities. `scripts/render.sh` turns it and the templates into ready-to-use files under `rendered/$SITE/`: the Kubernetes settings, the core's Helm values and the gNB configuration.

```bash
# on the core server
source ~/lab.env
sudo apt-get install -y gettext-base python3 python3-yaml openssh-client
cd "$KIT"
export RAN_IF=$(ssh "$LAB_USER@$RAN_HOST_IP" "ip -o route get '$CORE_NODE_IP'" | sed -n 's/.* dev \([^ ]*\).*/\1/p')
test -n "$RAN_IF" && test "$RAN_IF" != lo || exit 1
install -d -m 700 site
python3 book/tools/ch02-site-profile.py > "/tmp/ch02-${SITE}.profile" &&
  bash -n "/tmp/ch02-${SITE}.profile" &&
  install -m 600 "/tmp/ch02-${SITE}.profile" "site/$SITE.env" || exit 1
rm "/tmp/ch02-${SITE}.profile"
scripts/render.sh "site/$SITE.env"
```

The `ssh` asks the RAN host which interface faces the core, because the capture settings need the RAN host's name for it, not the core's.

You should see a line beginning `rendered mylab ->`, followed by a list of generated files. Check that nothing was left unfilled:

```bash
# on the core server
cd "$KIT"
for f in k8s-base/calico-installation.yaml k8s-base/metallb-pool.yaml open5gs/5gSA-values.yaml ran/gnb.conf env.sh; do
  test -s "rendered/$SITE/$f" || exit 1
done
if grep -n '\${' "rendered/$SITE/k8s-base/"*.yaml "rendered/$SITE/open5gs/5gSA-values.yaml"; then
  printf 'STOP: unresolved template field\n'; exit 1
fi
printf 'PASS: base render exists and has no unresolved template fields\n'
```

You should see:

```text
PASS: base render exists and has no unresolved template fields
```

## 2.6 Lock down SSH before installing anything else

**Why.** Hosts that accept password SSH are scanned and guessed continuously. The kit's `node-harden.sh` switches SSH to keys only, allows logins only from your workstation and installs a host firewall.

1. Make an SSH key on your workstation and install it on the core server:

   ```bash
   # on your workstation
   source ~/lab.env
   install -d -m 700 "$HOME/.ssh"
   test -e "$HOME/.ssh/ch02-admin" || ssh-keygen -t ed25519 -f "$HOME/.ssh/ch02-admin" -C "$LAB_USER"
   ssh-copy-id -i "$HOME/.ssh/ch02-admin.pub" "$LAB_USER@$CORE_NODE_IP"
   scp -i "$HOME/.ssh/ch02-admin" "$HOME/.ssh/ch02-admin.pub" "$LAB_USER@$CORE_NODE_IP:ch02-admin-authorized_keys"
   ```

2. Harden the core server **from its console**, so a mistake cannot lock you out:

   ```bash
   # on the core server, from its console
   source ~/lab.env
   cd "$KIT"
   cp "site/$SITE.env" "$HOME/ch02-public-profile"
   sudo cloud/k8s-base/node-harden.sh --env "site/$SITE.env" \
     --admin-user "$LAB_USER" --authorized-keys "$HOME/ch02-admin-authorized_keys" \
     --role control-plane
   ```

   The script prints `[harden] !!! TEST A NEW KEY LOGIN FROM A SECOND TERMINAL BEFORE CLOSING THIS CONSOLE !!!`. Do exactly that:

   ```bash
   # on your workstation
   ssh -i "$HOME/.ssh/ch02-admin" -o IdentitiesOnly=yes \
     -o PasswordAuthentication=no "$LAB_USER@$CORE_NODE_IP" 'printf "key-login-ok\n"'
   ```

   You should see `key-login-ok`.

3. Repeat for the RAN host as a worker:

   ```bash
   # on your workstation
   ssh-copy-id -i "$HOME/.ssh/ch02-admin.pub" "$LAB_USER@$RAN_HOST_IP"
   scp -i "$HOME/.ssh/ch02-admin" "$HOME/.ssh/ch02-admin.pub" "$LAB_USER@$RAN_HOST_IP:ch02-admin-authorized_keys"
   scp -i "$HOME/.ssh/ch02-admin" "$LAB_USER@$CORE_NODE_IP:ch02-public-profile" "/tmp/ch02-${SITE}.profile"
   scp -i "$HOME/.ssh/ch02-admin" "/tmp/ch02-${SITE}.profile" "$LAB_USER@$RAN_HOST_IP:ch02-public-profile"
   ```

   ```bash
   # on the RAN host, from its console
   source ~/lab.env
   sudo "$KIT/cloud/k8s-base/node-harden.sh" --env "$HOME/ch02-public-profile" \
     --admin-user "$LAB_USER" --authorized-keys "$HOME/ch02-admin-authorized_keys" --role worker
   ```

   `--role worker` is only the script's firewall profile for a lab-LAN host. It trusts the lab LAN and the cluster ranges, so the UPF's downlink packets reach the gNB, allows key-only SSH, and drops other new connections. It does not make the RAN host a Kubernetes worker, and it opens no Kubernetes ports.

   Test a key login to the RAN host from the workstation in the same way before closing the console.

## 2.7 Build the Kubernetes cluster on the core server

**Kubernetes** runs the core's network functions as containers and restarts them when they fail. The kit pins version 1.30.14 with **Calico** for pod networking, **MetalLB** for LAN addresses and **local-path** for storage.

1. Prepare the node. The script turns swap off, loads the SCTP and bridge modules, installs containerd and the pinned Kubernetes packages, and holds them at that version:

   ```bash
   # on the core server
   source ~/lab.env
   cd "$KIT"
   sudo cloud/k8s-base/node-prep.sh
   ```

   You should see:

   ```text
   node ready for kubeadm 1.30.14 (swap off, nft backend, systemd cgroups, pause 3.9)
   ```

2. Create the cluster and install Calico, MetalLB, storage and the lab namespaces:

   ```bash
   # on the core server
   source ~/lab.env
   cd "$KIT"
   cloud/k8s-base/cluster-init.sh "rendered/$SITE"
   kubectl label node "$CORE_NODE_NAME" node.kubernetes.io/exclude-from-external-load-balancers-
   chmod 600 "$HOME/.kube/config"
   ```

   The label removal matters on a single-node cluster. kubeadm puts this label on the control-plane node, and MetalLB does not announce service addresses from a node that carries it. On a one-node cluster that node is the only one there is. If `kubectl label` reports that the label was not found, that is fine.

3. Wait for everything to be ready:

   ```bash
   # on the core server
   kubectl wait --for=condition=Ready "node/$CORE_NODE_NAME" --timeout=300s
   kubectl -n calico-system wait --for=condition=Ready pod --all --timeout=300s
   kubectl -n metallb-system wait --for=condition=Ready pod --all --timeout=300s
   kubectl -n kube-system rollout status deployment/coredns --timeout=180s
   kubectl get nodes -o wide
   kubectl get namespaces
   kubectl get storageclass
   ```

   You should see `core1` Ready with internal address `10.10.0.11`, the namespaces `open5gs`, `ran`, `ric` and `monitoring`, and `local-path` as the default storage class.

## 2.8 Prepare the RAN host

The RAN host does not join the cluster in this build. It needs AVX2, the SCTP module and full CPU speed:

```bash
# on the RAN host
source ~/lab.env
grep -qw avx2 /proc/cpuinfo && printf 'PASS: AVX2 present\n'
sudo apt-get update
sudo apt-get install -y iproute2 iputils-ping kmod util-linux python3 usbutils
sudo modprobe sctp
printf 'sctp\n' | sudo tee /etc/modules-load.d/netlabs5g-sctp.conf >/dev/null
lsmod | grep '^sctp[[:space:]]'
if command -v powerprofilesctl >/dev/null && powerprofilesctl set performance; then
  powerprofilesctl get
else
  printf 'performance\n' | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor >/dev/null
  cat /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor
fi
ip route get "$AMF_N2_IP"
```

You should see `PASS: AVX2 present`, an `sctp` row, `performance`, and a route to `10.10.0.241` through the LAN interface with source `10.10.0.50`. The `sctp` setting survives a reboot; the performance setting does not. Repeat it after each boot. It works only on real hardware: a virtual machine usually has no `cpufreq` files.

**Why the CPU matters.** The gNB must produce samples on a strict schedule. A laptop on an underpowered charger once ran all its cores at 400 MHz, and the gNB failed with timestamp errors. Use the full-power supply and the performance setting (manual section 2.10).

## 2.9 Gate

- Both machines answer key-only SSH, and password login is refused.
- `kubectl get nodes` shows `core1` Ready.
- The RAN host routes to `$AMF_N2_IP` over the LAN and has SCTP loaded.

> **With an AI agent.** This lesson is mostly typing at consoles, which an agent cannot do for you. Use one to read a failing script's output: paste the last 40 lines of `node-prep.sh` or `cluster-init.sh` output and ask for the first error and its cause. Do not give an agent root on a machine you are hardening, and never paste the private key `~/.ssh/ch02-admin`.

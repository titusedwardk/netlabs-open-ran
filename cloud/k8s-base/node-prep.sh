#!/usr/bin/env bash
# Prepare a Debian 12-13 / Ubuntu 22.04-24.04 node for Kubernetes 1.30 + 5G (run as root on EVERY node).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
SKIP_HARDEN=0; K8S_VERSION=1.30.14; PAUSE_IMAGE=registry.k8s.io/pause:3.9
if [ "${1:-}" = --preview ]; then
  echo 'Preview: swap off; systemd cgroups/containerd; pinned kubeadm/kubelet/kubectl 1.30.14; CNI/WireGuard prerequisites; apt network access required on the host. No mutation.'
  exit 0
fi
if [ "${1:-}" = --apply ]; then shift; fi
# kubeadm v1.30 uses pause:3.9 (cluster-images.sh pulls the reviewed images.lock).
case "${1:-}" in
  --skip-harden-check) SKIP_HARDEN=1; shift ;;
esac
[ $# -eq 0 ] || { echo "usage: node-prep.sh [--skip-harden-check]" >&2; exit 2; }
if [ "$SKIP_HARDEN" = 0 ] && [ ! -f /var/lib/netlabs5g/hardened ]; then
  echo "Run cloud/k8s-base/node-harden.sh from the console first (or explicitly use --skip-harden-check)." >&2
  exit 1
fi
declare -F am_root >/dev/null || am_root() { [ "$EUID" = 0 ]; }
am_root || { echo "must run as root" >&2; exit 1; }
declare -F node_os >/dev/null || node_os() { . /etc/os-release; }
node_os
case "$ID:$VERSION_ID" in debian:12|debian:13|ubuntu:22.04|ubuntu:24.04) ;; *) echo 'unsupported OS (Debian 12/13 or Ubuntu 22.04/24.04 required)' >&2; exit 1 ;; esac
swapoff -a
# Never delete the Ubuntu swap file or fstab entry until swapoff succeeded.
[ "$(wc -l < /proc/swaps)" -eq 1 ] || { echo "swap is still enabled" >&2; exit 1; }
sed -i '\#^[[:space:]]*/swap[.]img[[:space:]]#d' /etc/fstab
rm -f /swap.img
sed -i '/[[:space:]]swap[[:space:]]/ s/^/#/' /etc/fstab
[ "$(wc -l < /proc/swaps)" -eq 1 ] || { echo 'swap is still enabled' >&2; exit 1; }
printf 'overlay\nbr_netfilter\nsctp\n' > /etc/modules-load.d/k8s-5g.conf
modprobe overlay; modprobe br_netfilter; modprobe sctp
cp "$HERE/sysctl/k8s.conf" "$HERE/sysctl/90-sctp-conntrack.conf" /etc/sysctl.d/
ACTIVE_ROLE=/var/lib/netlabs5g/role
[ -f "$ACTIVE_ROLE" ] || ACTIVE_ROLE=/var/lib/netlabs5g/baseline/role
if [ -f "$ACTIVE_ROLE" ] && [[ $(cat "$ACTIVE_ROLE") =~ ^(remote-worker|campus-primary|gnb-node|voter)$ ]]; then
  printf 'net.ipv4.conf.all.rp_filter = 2\nnet.ipv4.conf.default.rp_filter = 2\n' > /etc/sysctl.d/99-remote-worker.conf
fi
sysctl --system >/dev/null
# cloud images: stop cloud-init rewriting /etc/hosts (fault P1)
[ -f /etc/cloud/cloud.cfg ] && sed -i 's/^manage_etc_hosts:.*/manage_etc_hosts: false/' /etc/cloud/cloud.cfg || true
if [ -f /etc/apt/sources.list.d/kubernetes.list.disabled ]; then
  rm -f /etc/apt/sources.list.d/kubernetes.list
fi
apt-get update && apt-get install -y containerd apt-transport-https ca-certificates curl gpg iptables nftables conntrack iproute2 iputils-ping ethtool socat ebtables kmod util-linux openssh-client wireguard-tools python3 containernetworking-plugins
mkdir -p /etc/containerd && containerd config default > /etc/containerd/config.toml
sed -i 's/SystemdCgroup = false/SystemdCgroup = true/' /etc/containerd/config.toml
# containerd 1.x: sandbox_image = "..."; containerd 2.x (Ubuntu 24.04 ships 2.2): pinned_images sandbox = '...'.
sed -i "s#sandbox_image = .*#sandbox_image = \"$PAUSE_IMAGE\"#" /etc/containerd/config.toml
sed -i "s#^\([[:space:]]*\)sandbox = .*#\1sandbox = '$PAUSE_IMAGE'#" /etc/containerd/config.toml
grep -q 'SystemdCgroup = true' /etc/containerd/config.toml
grep -Eq "^[[:space:]]*(sandbox_image|sandbox) = [\"']$PAUSE_IMAGE[\"']" /etc/containerd/config.toml \
  || { echo "containerd sandbox image is not $PAUSE_IMAGE" >&2; exit 1; }
# kube-proxy/Calico use iptables on the nft backend, not kube-proxy's newer native nft mode.
update-alternatives --set iptables /usr/sbin/iptables-nft
update-alternatives --set ip6tables /usr/sbin/ip6tables-nft
iptables --version | grep -q nf_tables
conntrack -V
# Calico installs its own CNI; Debian's loopback/host-local binaries fill netinst gaps.
install -d /opt/cni/bin
cp -a /usr/lib/cni/. /opt/cni/bin/

systemctl restart containerd && systemctl enable containerd
# Debian 13 sqv can reject the historical v1.30 repository signing key. Never disable verification.
# node_os above populated ID/VERSION_ID before any host mutations.
binary_install() {
  local arch stage binary digest
  local cri_version=1.30.1
  arch=$(dpkg --print-architecture)
  case "$arch" in amd64|arm64) ;; *) echo "unsupported arch: $arch" >&2; exit 1 ;; esac
  stage=$(mktemp -d)
  binary_stage=$stage
  trap 'rm -rf -- "${binary_stage:-}"' EXIT
  for binary in kubelet kubeadm kubectl; do
    curl -fL --retry 3 "https://dl.k8s.io/release/v$K8S_VERSION/bin/linux/$arch/$binary" -o "$stage/$binary"
    digest=$(curl -fsSL --retry 3 "https://dl.k8s.io/release/v$K8S_VERSION/bin/linux/$arch/$binary.sha256")
    [[ $digest =~ ^[0-9a-f]{64}$ ]] || { echo 'invalid published SHA-256' >&2; exit 1; }
    printf '%s  %s\n' "$digest" "$stage/$binary" | sha256sum -c -
  done
  # kubeadm's manual install also needs crictl (the apt path gets cri-tools as a dependency).
  curl -fL --retry 3 "https://github.com/kubernetes-sigs/cri-tools/releases/download/v$cri_version/crictl-v$cri_version-linux-$arch.tar.gz" -o "$stage/crictl.tar.gz"
  digest=$(curl -fsSL --retry 3 "https://github.com/kubernetes-sigs/cri-tools/releases/download/v$cri_version/crictl-v$cri_version-linux-$arch.tar.gz.sha256" | awk '{print $1}')
  [[ $digest =~ ^[0-9a-f]{64}$ ]] || { echo 'invalid crictl SHA-256' >&2; exit 1; }
  printf '%s  %s\n' "$digest" "$stage/crictl.tar.gz" | sha256sum -c -
  tar -xzf "$stage/crictl.tar.gz" -C "$stage" crictl
  # Refuse to shadow packaged Kubernetes; this fallback is for a clean trixie netinst.
  for binary in kubelet kubeadm kubectl; do
    if dpkg-query -W -f='${Status}' "$binary" 2>/dev/null | grep -qx 'install ok installed'; then
      echo "packaged $binary exists; resolve package path before binary fallback" >&2; exit 1
    fi
  done
  for binary in kubelet kubeadm kubectl crictl; do
    install -m 755 "$stage/$binary" "/usr/local/bin/$binary"
  done
  cat > /etc/systemd/system/kubelet.service <<'UNIT'
[Unit]
Description=kubelet (pinned Kubernetes 1.30.14)
Wants=network-online.target
After=network-online.target containerd.service
[Service]
ExecStart=/usr/local/bin/kubelet
Restart=always
StartLimitInterval=0
RestartSec=10
[Install]
WantedBy=multi-user.target
UNIT
  mkdir -p /etc/systemd/system/kubelet.service.d
  cat > /etc/systemd/system/kubelet.service.d/10-kubeadm.conf <<'UNIT'
[Service]
Environment="KUBELET_KUBECONFIG_ARGS=--bootstrap-kubeconfig=/etc/kubernetes/bootstrap-kubelet.conf --kubeconfig=/etc/kubernetes/kubelet.conf"
Environment="KUBELET_CONFIG_ARGS=--config=/var/lib/kubelet/config.yaml"
EnvironmentFile=-/var/lib/kubelet/kubeadm-flags.env
EnvironmentFile=-/etc/default/kubelet
ExecStart=
ExecStart=/usr/local/bin/kubelet $KUBELET_KUBECONFIG_ARGS $KUBELET_CONFIG_ARGS $KUBELET_KUBEADM_ARGS $KUBELET_EXTRA_ARGS
UNIT
  systemctl daemon-reload
  rm -rf "$stage"; trap - EXIT
}
apt_install() {
  mkdir -p /etc/apt/keyrings
  curl -fsSL https://pkgs.k8s.io/core:/stable:/v1.30/deb/Release.key -o /etc/apt/keyrings/kubernetes.key || return 1
  gpg --dearmor --yes -o /etc/apt/keyrings/kubernetes-apt-keyring.gpg /etc/apt/keyrings/kubernetes.key || return 1
  echo 'deb [signed-by=/etc/apt/keyrings/kubernetes-apt-keyring.gpg] https://pkgs.k8s.io/core:/stable:/v1.30/deb/ /' > /etc/apt/sources.list.d/kubernetes.list
  apt-get update || return 1
  # Fail closed: a worker must NEVER be newer than its API server.
  apt-get install -y "kubelet=$K8S_VERSION-*" "kubeadm=$K8S_VERSION-*" "kubectl=$K8S_VERSION-*" || return 1
  apt-mark hold kubelet kubeadm kubectl || return 1
}
# On a rerun after sqv failure the broken repository must not poison the base apt update.
# The fallback disables only our Kubernetes source, leaving Debian signatures enabled.
if [ -x /usr/local/bin/kubeadm ] && [ "${ID:-}:${VERSION_ID:-}" = debian:13 ]; then
  binary_install
elif ! apt_install; then
  [ "${ID:-}:${VERSION_ID:-}" = debian:13 ] || { echo 'pinned Kubernetes apt install failed' >&2; exit 1; }
  echo 'Kubernetes apt verification/install failed; using SHA-256 verified dl.k8s.io binaries.' >&2
  mv /etc/apt/sources.list.d/kubernetes.list /etc/apt/sources.list.d/kubernetes.list.disabled 2>/dev/null || true
  binary_install
fi
[ "$(kubeadm version -o short)" = "v$K8S_VERSION" ]
[ "$(kubelet --version)" = "Kubernetes v$K8S_VERSION" ]
kubectl version --client -o json | python3 -c 'import json,sys; assert json.load(sys.stdin)["clientVersion"]["gitVersion"] == "v1.30.14"'
kubeadm config images list --kubernetes-version "v$K8S_VERSION" | grep -qx "$PAUSE_IMAGE"
# kubeadm passes KUBELET_EXTRA_ARGS after its generated config on both apt and binary installs.
# The cluster-wide kubelet resolvConf comes from the node that created the cluster (an Ubuntu primary uses the
# systemd-resolved file). Always pin this node's own path so a Debian node without resolved can start pods
# (13 Nov 2026: the cloud voter's sandboxes failed on /run/systemd/resolve/resolv.conf).
RESOLV=/etc/resolv.conf; systemctl is-active --quiet systemd-resolved && RESOLV=/run/systemd/resolve/resolv.conf
RESOLV="$RESOLV" python3 - <<'PYRESOLV'
from pathlib import Path
import shlex
p = Path('/etc/default/kubelet')
lines = p.read_text().splitlines() if p.exists() else []
old = [line.split('=', 1)[1] for line in lines if line.startswith('KUBELET_EXTRA_ARGS=')]
if len(old) > 1: raise SystemExit('duplicate KUBELET_EXTRA_ARGS; reconcile before prep')
value = shlex.split(old[0]) if old else []
args = shlex.split(value[0]) if len(value) == 1 else value
args = [arg for arg in args if not arg.startswith('--resolv-conf=')]
args.append('--resolv-conf=' + __import__('os').environ['RESOLV'])
lines = [line for line in lines if not line.startswith('KUBELET_EXTRA_ARGS=')]
lines.append('KUBELET_EXTRA_ARGS='+shlex.quote(' '.join(args)))
p.write_text('\n'.join(lines)+'\n')
PYRESOLV
systemctl enable kubelet
echo "node ready for kubeadm $K8S_VERSION (swap off, nft backend, systemd cgroups, pause 3.9)"

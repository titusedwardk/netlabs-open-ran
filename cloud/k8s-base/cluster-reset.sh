#!/usr/bin/env bash
# Destructive cluster credential reset on EACH cleaned node. PVs/state remain root-only evidence.
set -euo pipefail
set +x
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
die() { echo "WARN: cluster-reset: $*" >&2; exit 1; }
[ "$#" -eq 1 ] && [ "$1" = --yes-destroy-cluster ] || {
  echo 'usage: cluster-reset.sh --yes-destroy-cluster (on each cleaned node, as root)' >&2
  exit 2
}
[ "$EUID" -eq 0 ] || die 'must run as root'
[ -f /var/lib/netlabs5g/hardened ] || die 'run node-harden.sh first'
for tool in kubeadm crictl ctr python3; do command -v "$tool" >/dev/null || die "missing $tool"; done
# Preflight all filesystem boundaries before kubeadm can remove anything. Do not follow
# attacker symlinks or copy mounted volume contents out from underneath a live pod.
python3 -B - <<'PY'
from pathlib import Path
paths = ['/etc/kubernetes', '/var/lib/etcd', '/var/lib/kubelet', '/etc/cni/net.d',
         '/var/lib/cni', '/var/lib/calico', '/opt/local-path-provisioner', '/root/quarantine']
for name in paths:
    path = Path(name)
    if any(p.is_symlink() for p in [path, *path.parents]):
        raise SystemExit(f'WARN: symlink in reset path: {name}; investigate from console')
print('PASS: reset paths checked; default local-path storage is /opt/local-path-provisioner')
PY
install -d -m 700 /root/quarantine
chmod 700 /root/quarantine
QUARANTINE=$(mktemp -d "/root/quarantine/reset-$(date -u +%Y%m%dT%H%M%SZ).XXXXXX")
chmod 700 "$QUARANTINE"
echo "[reset] evidence: $QUARANTINE (contains old credentials; never restore wholesale)"
systemctl stop kubelet
CRI=(crictl --runtime-endpoint unix:///run/containerd/containerd.sock --timeout 30s)
# kubeadm reset is not sufficient for arbitrary leftover sandboxes. Remove containers
# before images so an image cannot stay pinned by a stopped or unmanaged container.
CONTAINERS=$("${CRI[@]}" ps -aq)
while IFS= read -r container; do
  [ -n "$container" ] || continue
  "${CRI[@]}" stop "$container"
  "${CRI[@]}" rm "$container"
done <<< "$CONTAINERS"
PODS=$("${CRI[@]}" pods -q)
while IFS= read -r pod; do
  [ -n "$pod" ] || continue
  "${CRI[@]}" stopp "$pod"
  "${CRI[@]}" rmp "$pod"
done <<< "$PODS"
CONTAINERS=$("${CRI[@]}" ps -aq); PODS=$("${CRI[@]}" pods -q)
[ -z "$CONTAINERS" ] || die 'containers remain'
[ -z "$PODS" ] || die 'pod sandboxes remain'
# Stop workloads (especially the provisioner) before reset can remove PVC metadata.
# Capture stable CA/kubeconfigs/etcd BEFORE kubeadm removes its own files.
for path in /etc/kubernetes /var/lib/etcd /etc/cni/net.d; do
  if [ -e "$path" ]; then
    tar --one-file-system -cpf "$QUARANTINE/$(basename "$path").tar" "$path"
  fi
done
kubeadm reset -f
"${CRI[@]}" rmi -a
IMAGES=$("${CRI[@]}" images -q)
[ -z "$IMAGES" ] || die 'CRI images remain'
# CRI only lists images it knows about; remove aliases/imports in containerd's k8s namespace too.
IMAGES=$(ctr -n k8s.io images list -q)
while IFS= read -r image; do
  [ -n "$image" ] || continue
  ctr -n k8s.io images remove "$image"
done <<< "$IMAGES"
TASKS=$(ctr -n k8s.io tasks list -q)
[ -z "$TASKS" ] || die 'containerd tasks remain; inspect before moving runtime state'
NAMESPACES=$(ctr namespaces list -q)
while IFS= read -r namespace; do
  [ -n "$namespace" ] && [ "$namespace" != k8s.io ] || continue
  OTHER_IMAGES=$(ctr -n "$namespace" images list -q)
  OTHER_TASKS=$(ctr -n "$namespace" tasks list -q)
  [ -z "$OTHER_IMAGES$OTHER_TASKS" ] || die "non-Kubernetes runtime state in $namespace; preserve and review it first"
done <<< "$NAMESPACES"
systemctl stop containerd
python3 -B - "$QUARANTINE" <<'PY'
import os
from pathlib import Path
import re
import shutil
import sys
dest = Path(sys.argv[1])
paths = ['/etc/kubernetes', '/var/lib/etcd', '/var/lib/kubelet', '/etc/cni/net.d',
         '/var/lib/cni', '/var/lib/calico', '/opt/local-path-provisioner', '/var/lib/containerd']
# Old admin kubeconfigs also contain the old CA and client private keys.
for line in Path('/etc/passwd').read_text().splitlines():
    fields = line.split(':')
    if len(fields) == 7 and fields[5].startswith('/') and fields[5] != '/':
        paths.append(fields[5] + '/.kube')
mounts = [re.sub(r'\\([0-7]{3})', lambda m: chr(int(m[1], 8)), line.split()[4])
          for line in Path('/proc/self/mountinfo').read_text().splitlines()]
for name in paths:
    path = Path(name)
    if not os.path.lexists(path):
        continue
    if any(p.is_symlink() for p in [path, *path.parents]):
        raise SystemExit(f'WARN: symlink in {name}; review from console')
    if any(m == name or m.startswith(name + '/') for m in mounts):
        raise SystemExit(f'WARN: mount remains under {name}; unmount from console, then rerun')
for name in dict.fromkeys(paths):
    path = Path(name)
    if os.path.lexists(path):
        target = dest / 'state' / name.lstrip('/')
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        shutil.move(str(path), str(target))
        print(f'[reset] quarantined {name}')
PY
systemctl start containerd
echo 'PASS: old cluster state/images removed from service; PV data retained in quarantine.'
echo 'Run node-prep.sh on both nodes, then cluster-images.sh on both, then cluster-init.sh on the control-plane.'
echo 'Do not restore old CA/kubeconfigs/etcd/Secrets. Review old CNI interfaces/routes/firewall rules before init.'

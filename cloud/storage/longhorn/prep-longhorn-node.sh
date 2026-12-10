#!/usr/bin/env bash
# Run locally on primary/gnb-node only; never installs packages or changes a voter.
set -euo pipefail
set +x
MODE=preview
ROLE=
for arg in "$@"; do
  case "$arg" in
    --apply) MODE=apply ;;
    --check) MODE=check ;;
    --dry-run) MODE=preview ;;
    --role=primary|--role=gnb-node) ROLE=${arg#*=} ;;
    *) echo 'usage: prep-longhorn-node.sh --role=primary|gnb-node [--dry-run|--check|--apply]' >&2; exit 2 ;;
  esac
done
[ -n "$ROLE" ] || { echo 'explicit storage role required (voter forbidden)' >&2; exit 2; }
cat <<'CHECKLIST'
Longhorn v1.7.2 host checklist (Ubuntu 24.04; Kubernetes 1.30):
- Stage distro open-iscsi and nfs-common packages through the normal pinned OS process.
  This script never installs packages. iscsid must be active; NFS is needed for backup/RWX tooling.
- Load/persist iscsi_tcp, dm_crypt, nfs; ext4 must be available.
- Blacklist Longhorn iSCSI SCSI IDs (^IET_) in multipath, retaining all existing SAN rules.
- Reserve /var/lib/longhorn on a persistent ext4/xfs disk; leave >=25% disk free.
- Run --apply locally as root, then --check on BOTH data nodes before install.
- Never enable storage, a Longhorn disk, or replicas on the cloud voter.
CHECKLIST
[ "$MODE" != preview ] || exit 0
[ "$EUID" = 0 ] || { echo 'run locally as root for check/apply' >&2; exit 1; }
for cmd in iscsiadm mount.nfs modprobe findmnt systemctl; do
  command -v "$cmd" >/dev/null || { echo "missing prerequisite: $cmd (stage OS package first)" >&2; exit 1; }
done
if [ "$MODE" = apply ]; then
  install -d -m 755 /etc/modules-load.d /etc/multipath/conf.d /var/lib/longhorn
  cat > /etc/modules-load.d/netlabs-longhorn.conf <<'MODULES'
iscsi_tcp
dm_crypt
nfs
MODULES
  for module in iscsi_tcp dm_crypt nfs; do modprobe "$module"; done
  cat > /etc/multipath/conf.d/netlabs-longhorn.conf <<'MULTIPATH'
# Longhorn iSCSI device vendor/product IDs; do not blacklist unrelated SAN disks.
blacklist {
    device {
        vendor "IET"
        product "VIRTUAL-DISK"
    }
    wwid "^IET_.*"
}
MULTIPATH
  if systemctl is-active --quiet multipathd.service; then
    command -v multipath >/dev/null
    multipath -t >/dev/null
    systemctl reload multipathd.service
  fi
  systemctl enable --now iscsid.service
fi
systemctl is-active --quiet iscsid.service || { echo 'iscsid inactive' >&2; exit 1; }
for module in iscsi_tcp dm_crypt nfs; do
  [ -d "/sys/module/$module" ] || { echo "kernel module missing: $module" >&2; exit 1; }
done
[ -s /etc/multipath/conf.d/netlabs-longhorn.conf ] || { echo 'Longhorn multipath blacklist missing' >&2; exit 1; }
grep -q 'IET_' /etc/multipath/conf.d/netlabs-longhorn.conf || { echo 'Longhorn multipath blacklist invalid' >&2; exit 1; }
if command -v multipath >/dev/null; then
  MULTIPATH_CONFIG=$(multipath -t)
  [[ $MULTIPATH_CONFIG = *IET_* ]] || { echo 'effective multipath config omits Longhorn blacklist' >&2; exit 1; }
fi
FS=$(findmnt -n -o FSTYPE -T /var/lib/longhorn)
[[ $FS = ext4 || $FS = xfs ]] || { echo 'Longhorn data path requires ext4/xfs' >&2; exit 1; }
python3 - <<'PY'
import shutil
s = shutil.disk_usage('/var/lib/longhorn')
if s.free < s.total * .25:
    raise SystemExit('Longhorn disk has less than 25% free')
PY
echo 'PASS: local host prerequisites; attest both nodes to install.sh --prerequisites-checked'

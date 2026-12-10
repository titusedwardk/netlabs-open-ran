#!/usr/bin/env bash
# core1 (Dell PowerEdge, Ubuntu 24.04): come back by itself after a power cut.
# Run locally as root on a physical host; no remote operations.
# Safe to re-run. Changes: iDRAC power-restore policy, a GRUB drop-in, one sysctl file.
set -euo pipefail
[ "$EUID" -eq 0 ] || { echo 'run with sudo' >&2; exit 1; }
say() { printf '\n== %s\n' "$*"; }

say 'Installing ipmitool (talks to the iDRAC) and smartmontools (disk health)'
DEBIAN_FRONTEND=noninteractive apt-get install -y -q ipmitool smartmontools dmidecode >/dev/null
echo ok

say '1. Power on automatically when mains power returns'
modprobe ipmi_si 2>/dev/null || true
modprobe ipmi_devintf 2>/dev/null || true
printf 'ipmi_si\nipmi_devintf\n' > /etc/modules-load.d/netlabs-ipmi.conf
if [ -e /dev/ipmi0 ]; then
  ipmitool chassis policy always-on >/dev/null
  ipmitool chassis status | grep -i 'power restore policy'
else
  echo 'WARN: no /dev/ipmi0. Set it in the BIOS instead: F2 > System BIOS > System Security > AC Power Recovery = On'
fi

say '2. Never wait at the GRUB menu after an unclean shutdown; repair the filesystem without asking'
command -v update-grub >/dev/null || { echo "GRUB required; configure equivalent unattended boot for this platform" >&2; exit 1; }
install -d /etc/default/grub.d
cat > /etc/default/grub.d/99-netlabs-autoboot.cfg <<'EOF'
# netLabs: unattended boot after a power cut
GRUB_RECORDFAIL_TIMEOUT=5
case " ${GRUB_CMDLINE_LINUX_DEFAULT:-} " in
  *" fsck.repair=yes "*) ;;
  *) GRUB_CMDLINE_LINUX_DEFAULT="${GRUB_CMDLINE_LINUX_DEFAULT:-} fsck.repair=yes" ;;
esac
EOF
update-grub >/dev/null 2>&1
grep -m1 -o 'fsck.repair=yes' /boot/grub/grub.cfg && grep -c 'set timeout=5' /boot/grub/grub.cfg | sed 's/^/recordfail timeout entries: /'

say '3. Reboot 10 s after a kernel panic instead of hanging'
printf 'kernel.panic = 10\n' > /etc/sysctl.d/90-netlabs-autoreboot.conf
sysctl -q -p /etc/sysctl.d/90-netlabs-autoreboot.conf
sysctl kernel.panic

say '4. Read-only facts (no changes)'
echo "system:  $(dmidecode -s system-manufacturer) $(dmidecode -s system-product-name), service tag $(dmidecode -s system-serial-number)"
echo "BIOS:    $(dmidecode -s bios-version) ($(dmidecode -s bios-release-date))"
echo 'memory modules:'
dmidecode -t memory | awk -F': ' '/^\tSize:/{s=$2} /^\tLocator:/{l=$2} /^\tSpeed:/{if (s !~ /No Module/) print "  " l ": " s " @ " $2}'
if [ -e /dev/ipmi0 ]; then
  echo 'iDRAC:'
  ipmitool mc info | grep -E 'Firmware Revision' | sed 's/^/  /'
  ipmitool lan print 1 | grep -E '^(IP Address Source|IP Address|MAC Address) ' | sed 's/^/  /'
  echo '  enabled iDRAC users (names only):'
  ipmitool user list 1 | awk 'NR>1 && $2!="" && $2!="true" && $2!="false" {print "   ", $2}'
fi
for d in $(lsblk -dno NAME,TYPE | awk '$2=="disk"{print $1}'); do
  echo "disk /dev/$d:"
  # smartctl's exit status is a bitmask that is non-zero on healthy disks too; report, never abort.
  { smartctl -i -H /dev/"$d" || true; } | grep -E 'Device Model|User Capacity|Rotation Rate|overall-health' | sed 's/^/  /' || true
  { smartctl -A /dev/"$d" || true; } | awk '$2 ~ /Reallocated_Sector|Current_Pending|Offline_Uncorrectable|Power_On_Hours/ {print "  " $2 " = " $10}'
done
echo "ssh after boot: ssh.socket=$(systemctl is-enabled ssh.socket 2>/dev/null || true) ssh.service=$(systemctl is-enabled ssh.service 2>/dev/null || true)"
say 'Done'

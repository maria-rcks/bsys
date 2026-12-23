#!/bin/bash
# Make two disk images from one Debian 13 folder: one as it is, one that starts bsys as process 1.
# usage: sudo check/vm-images.sh ROOT OUT      ROOT comes from debootstrap
#   run it again after each build: it only puts the new programs into the second image
set -eu
here=$(cd "$(dirname "$0")/.." && pwd); root=$1; out=$2; mkdir -p "$out"
if [ ! -e "$out/debian.img" ]; then
  cp "$root"/boot/vmlinuz-* "$out/vmlinuz"; cp "$root"/boot/initrd.img-* "$out/initrd"
  echo bsys-test > "$root/etc/hostname"
  echo "/dev/vda / ext4 errors=remount-ro 0 1" > "$root/etc/fstab"
  printf 'auto lo\niface lo inet loopback\nallow-hotplug ens3\nauto ens3\niface ens3 inet dhcp\n' > "$root/etc/network/interfaces"
  : > "$root/etc/machine-id"
  chroot "$root" passwd -d root >/dev/null
  # The test steps come in on a second, read-only disk, and their output goes to the console.
  cat > "$root/etc/systemd/system/vm-test.service" <<'U'
[Unit]
Description=Test steps
After=multi-user.target
[Service]
Type=oneshot
ExecStart=/bin/sh -c 'mkdir -p /run/t; mount -o ro /dev/vdb /run/t && exec /bin/bash /run/t/test.sh'
StandardOutput=file:/dev/ttyS0
StandardError=inherit
TimeoutStartSec=300
[Install]
WantedBy=multi-user.target
U
  # With the kernel word `vmdebug`: what still waits, twelve seconds after the start.
  cat > "$root/etc/systemd/system/vm-debug.service" <<'U'
[Unit]
Description=A look at a stuck start
DefaultDependencies=no
ConditionKernelCommandLine=vmdebug
[Service]
ExecStart=/bin/sh -c 'sleep 8; systemctl list-jobs; systemctl list-units --all --no-pager --plain | grep -v " active "; systemctl status "*mount*" "dev*"; journalctl -n 80 --no-pager; tail -5 /run/bsys/early/*; ls -la /var/log/bsys; echo b > /proc/sysrq-trigger'
StandardOutput=file:/dev/ttyS0
StandardError=inherit
U
  mkdir -p "$root/etc/systemd/system/multi-user.target.wants" "$root/etc/systemd/system/sysinit.target.wants"
  ln -sf ../vm-debug.service "$root/etc/systemd/system/sysinit.target.wants/vm-debug.service"
  ln -sf ../vm-test.service "$root/etc/systemd/system/multi-user.target.wants/vm-test.service"
  truncate -s 3G "$out/debian.img"; mkfs.ext4 -q -d "$root" "$out/debian.img"
  cp --sparse=always "$out/debian.img" "$out/bsys.img"
fi
m=$(mktemp -d); mount -o loop "$out/bsys.img" "$m"; trap 'umount "$m"; rmdir "$m"' EXIT
mkdir -p "$m/usr/lib/bsys"; cp "$here/out/init" "$here/out/bsys" "$m/usr/lib/bsys/"
for t in systemctl journalctl; do
  [ -e "$m/usr/bin/$t.systemd" ] || mv "$m/usr/bin/$t" "$m/usr/bin/$t.systemd"
  ln -sf ../lib/bsys/bsys "$m/usr/bin/$t"
done

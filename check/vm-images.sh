#!/bin/bash
# Make two disk images from one Debian 13 folder: one as it is, and one where the package bsys has
# taken the place of systemd's packages.
# usage: sudo check/vm-images.sh ROOT OUT      ROOT comes from debootstrap
#   run it again after each build: it only puts the new package into the second image
set -eu
here=$(cd "$(dirname "$0")/.." && pwd); root=$1; out=$2; mkdir -p "$out"
if [ ! -e "$out/debian.img" ]; then
  cp "$root"/boot/vmlinuz-* "$out/vmlinuz"; cp "$root"/boot/initrd.img-* "$out/initrd"
  echo bsys-test > "$root/etc/hostname"
  echo "/dev/vda / ext4 errors=remount-ro 0 1" > "$root/etc/fstab"
  printf 'auto lo\niface lo inet loopback\nallow-hotplug ens3\nauto ens3\niface ens3 inet dhcp\n' > "$root/etc/network/interfaces"
  : > "$root/etc/machine-id"
  chroot "$root" passwd -d root >/dev/null
  # The test steps come in on a second, read-only disk, and their output goes to the console. Each
  # line opens it again, because the login prompt hangs up everybody who had it open.
  cat > "$root/etc/systemd/system/vm-test.service" <<'U'
[Unit]
Description=Test steps
After=multi-user.target
[Service]
Type=oneshot
ExecStart=/bin/sh -c 'mkdir -p /run/t; mount -o ro /dev/vdb /run/t && /bin/bash /run/t/test.sh 2>&1 | while IFS= read -r l; do printf "%%s\n" "$$l" > /dev/ttyS0; done'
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
  # With the kernel word `vmclock`: when ssh, the web server and T3 Code (if it is there) answer.
  cp "$here/bench/clock.py" "$root/usr/local/bin/vm-clock"
  cat > "$root/etc/systemd/system/vm-clock.service" <<'U'
[Unit]
Description=When things answer
DefaultDependencies=no
ConditionKernelCommandLine=vmclock
[Service]
ExecStart=/usr/bin/python3 /usr/local/bin/vm-clock
StandardOutput=file:/dev/ttyS0
StandardError=inherit
U
  # A kernel without /sys/class/net, as bernel is, leaves the card its first name.
  cat > "$root/etc/systemd/system/vm-card.service" <<'U'
[Unit]
Description=The name of the card
DefaultDependencies=no
Before=networking.service
After=systemd-remount-fs.service
ConditionPathExists=!/sys/class/net
[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/bin/sed -i s/ens3/eth0/ /etc/network/interfaces
U
  mkdir -p "$root/etc/systemd/system/multi-user.target.wants" "$root/etc/systemd/system/sysinit.target.wants"
  ln -sf ../vm-debug.service "$root/etc/systemd/system/sysinit.target.wants/vm-debug.service"
  ln -sf ../vm-card.service "$root/etc/systemd/system/sysinit.target.wants/vm-card.service"
  ln -sf ../vm-test.service "$root/etc/systemd/system/multi-user.target.wants/vm-test.service"
  ln -sf ../vm-clock.service "$root/etc/systemd/system/sysinit.target.wants/vm-clock.service"
  if [ -x "$root/home/dev/.local/bin/t3" ]; then
    printf '[Unit]\nDescription=T3 Code\nAfter=network.target\n[Service]\nUser=dev\nWorkingDirectory=~\nEnvironment=PATH=/home/dev/.local/bin:/usr/bin\nExecStart=/home/dev/.local/bin/t3 serve --host 127.0.0.1 --port 3773\n[Install]\nWantedBy=multi-user.target\n' > "$root/etc/systemd/system/t3-test.service"
    ln -sf ../t3-test.service "$root/etc/systemd/system/multi-user.target.wants/t3-test.service"
  fi
  truncate -s 6G "$out/debian.img"; mkfs.ext4 -q -d "$root" "$out/debian.img"
  cp --sparse=always "$out/debian.img" "$out/bsys.img"
fi
m=$(mktemp -d); mount -o loop "$out/bsys.img" "$m"; trap 'umount "$m"; rmdir "$m"' EXIT
"$here/build/deb.sh" "$m/root/bsys.deb" "0.1.$(date +%s)" >/dev/null
mount -t proc proc "$m/proc"; trap 'umount "$m/proc" "$m"; rmdir "$m"' EXIT
if ! DEBIAN_FRONTEND=noninteractive chroot "$m" apt-get install -y --allow-downgrades --allow-remove-essential /root/bsys.deb systemd- systemd-sysv- >"$out/install.log" 2>&1; then tail -30 "$out/install.log"; exit 1; fi
# bsys's own start disk, or with START=debian the one that Debian's scripts made anew.
cp "$(ls "$m"/boot/initrd.img-* | tail -1)" "$out/initrd.bsys"
if [ "${START:-bsys}" != debian ] && chroot "$m" bsys start-disk --kernel "$(ls "$m/lib/modules" | tail -1)" /root/start; then mv "$m/root/start" "$out/initrd.bsys"; chmod 644 "$out/initrd.bsys"; fi
chroot "$m" dpkg-query -W -f '${Package} ${Version} ${db:Status-Abbrev}\n' bsys systemd systemd-sysv libpam-systemd udev 2>/dev/null || true

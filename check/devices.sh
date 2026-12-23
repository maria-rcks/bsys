#!/bin/bash
# Do bsys and systemd's udev say the same about every device of one machine?
# usage: check/devices.sh IMAGES      IMAGES from check/vm-images.sh. A minute, for a throwaway machine.
#
# A Debian with systemd starts with disks of many kinds. When its udev is done, its records are kept,
# bsys looks at the same devices with the same rules, and both are compared: records, links in /dev,
# owner and mode of every node, and which patterns programs would filter by.
set -eu
cd "$(dirname "$0")/.."; dir=$1; w=$(mktemp -d); trap 'rm -rf "$w"' EXIT; mkdir "$w/t"
cp out/bsys check/devices.py "$w/t/"
disk() { truncate -s "${2:-64M}" "$w/$1"; }
disk gpt; sfdisk -q "$w/gpt" <<'X'
label: gpt
label-id: 11111111-2222-3333-4444-555555555555
start=2048, size=30000, type=0FC63DAF-8483-4772-8E79-3D69D8477DE4, uuid=AAAAAAAA-0000-1111-2222-333333333333, name="my data"
size=30000, type=C12A7328-F81F-11D2-BA4B-00A0C93EC93B, name="efi"
size=30000, type=0657FD6D-A4AB-43C4-84E5-0933C84B4F4F
X
disk p; mkfs.ext4 -q -L "on part 1" -U 01234567-89ab-cdef-0123-456789abcdef -F "$w/p" 14m; dd if="$w/p" of="$w/gpt" bs=512 seek=2048 count=28000 conv=notrunc status=none
disk f 14m; mkfs.vfat -F 16 -n EFISYS -i ABCD1234 "$w/f" >/dev/null; dd if="$w/f" of="$w/gpt" bs=512 seek=$(sfdisk -d "$w/gpt" | awk -F'[=,]' '/gpt2/ {print $2 + 0}') conv=notrunc status=none
disk dos; printf 'label: dos\nlabel-id: 0xdeadbeef\nstart=2048, size=20000, type=83, bootable\nsize=20000, type=82\nsize=60000, type=5\nsize=10000, type=83\n' | sfdisk -q "$w/dos"
disk xfs 320M; mkfs.xfs -q -f -L xlabel "$w/xfs" 2>/dev/null || true
disk btrfs 128M; mkfs.btrfs -q -L blabel "$w/btrfs" 2>/dev/null || true
disk swap; mkswap -L "swap one" "$w/swap" >/dev/null 2>&1
disk luks; printf secret | cryptsetup -q luksFormat --label crypt --pbkdf pbkdf2 --pbkdf-force-iterations 1000 "$w/luks" - 2>/dev/null || true
mkdir "$w/s"; echo x > "$w/s/x"; mksquashfs "$w/s" "$w/sq" -quiet >/dev/null 2>&1 || disk sq
# They sit behind the disk of the system, which has to stay the first.
more=""; i=0
for d in gpt dos xfs btrfs swap luks sq; do i=$((i + 1)); more+=" -drive file=$w/$d,if=none,id=x$i,format=raw,readonly=$([ $d = sq ] && echo on || echo off)"
  case $i in 1 | 2) more+=" -device nvme,drive=x$i,serial=NV${i}SERIAL,addr=0x1$i";; 3 | 4) [ $i = 3 ] && more+=" -device virtio-scsi-pci,id=sc,addr=0x13"; more+=" -device scsi-hd,drive=x$i,bus=sc.0,serial=SCSI$i,vendor=ACME,product=Disk_$i";; *) more+=" -device virtio-blk-pci,drive=x$i,serial=virt$i,addr=0x1$i";; esac; done
more+=" -device virtio-net-pci,mac=52:54:00:11:22:33,addr=0x18 -device virtio-rng-pci,addr=0x19 -device virtio-keyboard-pci,addr=0x1a -device virtio-tablet-pci,addr=0x1b -device qemu-xhci,addr=0x1c -device usb-kbd -device usb-tablet -device usb-mouse"
cat > "$w/look.sh" <<'S'
udevadm settle; sleep 1; systemctl stop systemd-udevd-kernel.socket systemd-udevd-control.socket systemd-udevd.service 2>/dev/null
cp /run/t/bsys /tmp/bsys; chmod 755 /tmp/bsys; python3 -I /run/t/devices.py > /tmp/out 2>&1; cat /tmp/out > /dev/vdc; sync; systemctl poweroff
S
VM_OUT="$w/out" VM_MORE="$more" check/vm.sh "$dir" debian "$w/look.sh" 60 "quiet" "$w/t" > "$w/log" 2>&1
tr -d '\0' < "$w/out" | grep . || { tail -20 "$w/log"; exit 1; }

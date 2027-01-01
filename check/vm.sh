#!/bin/bash
# Boot one image, run a script in it, and show the console.
# usage: check/vm.sh IMAGES debian|bsys SCRIPT [SECONDS] [KERNEL WORDS] [FOLDER]      FOLDER goes along, at /run/t
# VM_MORE holds more words for qemu, such as other disks.
# VM_KEEP=FILE keeps the disk after the machine is off, and VM_BASE=FILE starts from such a disk.
# VM_KERNEL=FILE boots that kernel in place of Debian's, without a start disk, as bernel wants it:
#   VM_KERNEL=bernel/out/bernel check/vm.sh IMAGES bsys check/asked.sh 60
# With VM_OUT=FILE the machine has another disk, /dev/vdc, and FILE holds what the script wrote on it.
set -eu
dir=$1; which=$2; script=$3; limit=${4:-60}; words=${5:-}; more=${6:-}
initrd=$dir/initrd; [ "$which" != bsys ] || [ ! -e "$dir/initrd.bsys" ] || initrd=$dir/initrd.bsys
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
mkdir "$w/t"; cp "$script" "$w/t/test.sh"; [ -z "$more" ] || cp -r "$more"/. "$w/t/"; truncate -s 16M "$w/t.img"; mkfs.ext4 -q -O ^has_journal -d "$w/t" "$w/t.img"
if [ -n "${VM_BASE:-}" ]; then qemu-img create -q -f qcow2 -F qcow2 -b "$(realpath "$VM_BASE")" "$w/disk.qcow2"
else qemu-img create -q -f qcow2 -F raw -b "$(realpath "$dir")/$which.img" "$w/disk.qcow2"; fi
back=(); [ -z "${VM_OUT:-}" ] || { truncate -s 0 "$VM_OUT"; truncate -s 16M "$VM_OUT"; back=(-drive "file=$VM_OUT,if=virtio,format=raw"); }
start=(-kernel "$dir/vmlinuz" -initrd "$initrd" -append "root=/dev/vda ro console=ttyS0 net.ifnames=1 panic=1 $words")
[ -z "${VM_KERNEL:-}" ] || start=(-machine q35 -kernel "$VM_KERNEL" -append "root=/dev/vda rw init=/usr/lib/bsys/init $words")
timeout --foreground "$limit" qemu-system-x86_64 -enable-kvm -cpu host -smp 4 -m 2G -nographic -no-reboot -nodefaults -serial stdio \
  "${start[@]}" \
  -drive file="$w/disk.qcow2",if=virtio,cache=unsafe -drive file="$w/t.img",if=virtio,format=raw,readonly=on "${back[@]}" \
  -netdev user,id=n -device virtio-net-pci,netdev=n,addr=3 ${VM_MORE:-} </dev/null || [ $? = 124 ] && echo "[vm ended: $?]"
[ -z "${VM_KEEP:-}" ] || mv "$w/disk.qcow2" "$VM_KEEP"

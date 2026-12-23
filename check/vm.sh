#!/bin/bash
# Boot one image, run a script in it, and show the console.
# usage: check/vm.sh IMAGES debian|bsys SCRIPT [SECONDS] [KERNEL WORDS]
set -eu
dir=$1; which=$2; script=$3; limit=${4:-60}; words=${5:-}
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
mkdir "$w/t"; cp "$script" "$w/t/test.sh"; truncate -s 4M "$w/t.img"; mkfs.ext4 -q -O ^has_journal -d "$w/t" "$w/t.img"
qemu-img create -q -f qcow2 -F raw -b "$(realpath "$dir")/$which.img" "$w/disk.qcow2"
[ "$which" = bsys ] && words="init=/usr/lib/bsys/init $words"
timeout --foreground "$limit" qemu-system-x86_64 -enable-kvm -cpu host -smp 4 -m 2G -nographic -no-reboot -nodefaults -serial stdio \
  -kernel "$dir/vmlinuz" -initrd "$dir/initrd" -append "root=/dev/vda ro console=ttyS0 net.ifnames=1 panic=1 $words" \
  -drive file="$w/disk.qcow2",if=virtio,cache=unsafe -drive file="$w/t.img",if=virtio,format=raw,readonly=on \
  -netdev user,id=n -device virtio-net-pci,netdev=n,addr=3 </dev/null || [ $? = 124 ] && echo "[vm ended: $?]"

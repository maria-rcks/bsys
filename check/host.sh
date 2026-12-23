#!/bin/bash
# A system that is a file on another disk, as after a take-over: that disk can't be unmounted while the
# system runs. Is it clean when the machine is off, and is the file whole?
# usage: check/host.sh IMAGES DEBIAN_FOLDER BUSYBOX [debian]      IMAGES from check/vm-images.sh, BUSYBOX is a static one. A minute, for a throwaway machine.
set -eu
cd "$(dirname "$0")/.."; img=$1; root=$2; box=$3; k=${4:-bsys}; v=$(ls "$root/lib/modules" | head -1)
w=$(mktemp -d /var/tmp/bsys-host.XXXXXX); trap 'sudo umount "$w/m" "$w/o" 2>/dev/null || true; sudo rm -rf "$w"' EXIT; mkdir -p "$w"/{m,o} "$w"/i/{bin,proc,sys,dev,run,new,m}
is() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "BAD  $1: wanted '$3', got '$2'"; fi; }
# The disk below, with the system as a file on it.
truncate -s 9G "$w/host.img"; mkfs.ext4 -q -F -L host "$w/host.img"; sudo mount -o loop "$w/host.img" "$w/o"; sudo mkdir "$w/o/system"
sudo cp --sparse=always "$img/$k.img" "$w/o/system/system.img"; sudo mount -o loop "$w/o/system/system.img" "$w/m"
sudo sed -i 's#^/dev/vda /#/dev/loop0 /#' "$w/m/etc/fstab"; sudo umount "$w/m"; sudo umount "$w/o"
# A start disk that mounts it, and goes on from the file.
cp "$box" "$w/i/bin/busybox"
for m in virtio_blk ext4 loop; do modprobe -d "$root" -S "$v" --show-depends $m 2>/dev/null | awk '$1 == "insmod" {print $2}'; done | awk '!s[$0]++' > "$w/mods"
n=100; while read -r f; do n=$((n + 1)); case $f in *.xz) xz -dc "$f";; *.zst) zstd -dcq "$f";; *) cat "$f";; esac > "$w/i/m/$n.ko"; done < "$w/mods"
cat > "$w/i/init" <<'I'
#!/bin/busybox sh
b=/bin/busybox; $b mount -t proc proc /proc; $b mount -t sysfs sys /sys; $b mount -t devtmpfs dev /dev; $b mount -t tmpfs -o mode=755 run /run
for m in /m/*; do $b insmod $m; done; $b mkdir -p /run/system-host
$b mount -t ext4 -o noatime /dev/vda /run/system-host && $b losetup /dev/loop0 /run/system-host/system/system.img && $b mount -t ext4 -o ro /dev/loop0 /new || echo "no way in"
for d in run dev sys proc; do $b mount --move /$d /new/$d; done; exec $b switch_root /new /sbin/init
I
chmod 755 "$w/i/init"; (cd "$w/i" && find . | cpio -o -H newc 2>/dev/null) > "$w/initrd"
mkdir "$w/t"
cat > "$w/t/test.sh" <<'T'
echo "H|root $(findmnt -no SOURCE /) below $(findmnt -no SOURCE,FSTYPE /run/system-host | tr -s ' ')"; dd if=/dev/urandom of=/root/much bs=1M count=80 status=none; sha256sum /root/much > /root/sum
date > /run/system-host/system/note; echo "=== end"; systemctl poweroff
T
truncate -s 16M "$w/t.img"; mkfs.ext4 -q -F -O ^has_journal -d "$w/t" "$w/t.img"
timeout 80 qemu-system-x86_64 -enable-kvm -cpu host -smp 4 -m 2G -nographic -no-reboot -nodefaults -serial stdio -kernel "$img/vmlinuz" -initrd "$w/initrd" -append "console=ttyS0 net.ifnames=1 panic=1 quiet" \
  -drive "file=$w/host.img,if=virtio,format=raw" -drive "file=$w/t.img,if=virtio,format=raw,readonly=on" -netdev user,id=n -device virtio-net-pci,netdev=n,addr=3 < /dev/null 2>&1 | tr -d '\r' > "$w/log" || true
is "it runs from a file on another disk" "$(grep -ao 'H|.*' "$w/log" | head -1)" "H|root /dev/loop0 below /dev/vda ext4"
is "it turns itself off" "$(grep -ac 'reboot: Power down' "$w/log")" 1
clean() { dumpe2fs -h "$1" 2>/dev/null | awk -F': *' '/^Filesystem state/ {s=$2} /^Filesystem features/ {r=($2 ~ /needs_recovery/) ? "journal open" : "journal closed"} END {print s", "r}'; }
is "the disk below is clean" "$(clean "$w/host.img")" "clean, journal closed"
is "nothing on it needs repair" "$(e2fsck -fn "$w/host.img" > "$w/e1" 2>&1; echo $?)" 0
sudo mount -o loop "$w/host.img" "$w/o"
is "the system in the file is clean" "$(clean "$w/o/system/system.img") $(sudo e2fsck -fn "$w/o/system/system.img" > "$w/e2" 2>&1; echo $?)" "clean, journal closed 0"
sudo mount -o loop "$w/o/system/system.img" "$w/m"
is "what was written last is there" "$(sudo sha256sum "$w/m/root/much" | cut -c1-64) $(sudo test -s "$w/o/system/note" && echo note)" "$(sudo cut -c1-64 "$w/m/root/sum") note"
grep -aq '=== end' "$w/log" || { echo "BAD  no end"; tail -20 "$w/log"; }

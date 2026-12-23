#!/bin/bash
# Does bsys's own start disk find the root folder? On different controllers and file systems, by every
# way to name it, with settings for drivers, and what does it say when there is none?
# usage: check/start-disk.sh DEBIAN_FOLDER VMLINUZ BUSYBOX      BUSYBOX is a static one. Half a minute.
set -eu
cd "$(dirname "$0")/.."; root=$1; kernel=$2; box=$3; v=$(ls "$root/lib/modules" | head -1)
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
mkdir -p "$w"/r/{dev,proc,sys,run,sbin,etc,bin}; cp "$box" "$w/r/bin/busybox"
cat > "$w/r/sbin/init" <<'S'
#!/bin/busybox sh
b=/bin/busybox
echo "ARRIVED on $($b awk '$2 == "/" {d=$1" "$3" "substr($4,1,2)} END {print d}' /proc/mounts), old files $($b ls / | $b grep -c bsys-start), args $*, $($b cat /sys/module/virtio_blk/parameters/queue_depth 2>/dev/null)" > /dev/ttyS0
$b sync; $b poweroff -f
S
chmod 755 "$w/r/sbin/init"
U=0a1b2c3d-1111-2222-3333-444455556666; P=AABBCCDD-0011-2233-4455-66778899AABB
fs() { # TYPE FILE
  truncate -s 360M "$w/fs"
  case $1 in
    ext4) mkfs.ext4 -q -F -L "my root" -U $U -d "$w/r" "$w/fs";;
    xfs) mkfs.xfs -q -f -L myroot -m uuid=$U "$w/fs"; mkdir -p "$w/m"; sudo mount -o loop "$w/fs" "$w/m"; sudo cp -a "$w/r/." "$w/m/"; sudo umount "$w/m";;
    btrfs) mkfs.btrfs -q -f -L myroot -U $U -r "$w/r" "$w/fs" >/dev/null;;
  esac
  truncate -s 370M "$2"
  printf 'label: gpt\nstart=2048, size=737280, uuid=%s, name="the root"\n' $P | sfdisk -q "$2"
  dd if="$w/fs" of="$2" bs=1M seek=1 conv=notrunc status=none; rm "$w/fs"
}
for t in ext4 xfs btrfs; do fs $t "$w/$t.img"; out/bsys start-disk --kernel "$v" --root "$root" --type $t --anyway "$w/$t.start" >/dev/null; done
n=0
try() { # NAME TYPE DEVICE WANTED WORDS...
  local name=$1 t=$2 dev=$3 want=$4; shift 4; n=$((n + 1))
  ( out=$(timeout 60 qemu-system-x86_64 -enable-kvm -cpu host -smp 2 -m 512 -nographic -no-reboot -nodefaults -serial stdio -kernel "$kernel" -initrd "$w/$t.start" -append "console=ttyS0 quiet panic=1 $*" \
      -drive "file=$w/$t.img,if=none,id=d,format=raw,snapshot=on" $dev </dev/null 2>&1 | tr -d '\r')
    got=$(grep -aoE "$want" <<<"$out" | head -1) || true
    if [ -n "$got" ]; then echo "ok   $name: $(grep -aoE 'ARRIVED.*|bsys can.*' <<<"$out" | head -1)"; else echo "BAD  $name"; tail -5 <<<"$out"; fi ) > "$w/out$n" & }
vd="-device virtio-blk-pci,drive=d"
try "virtio, by its node" ext4 "$vd" "ARRIVED on /dev/vda1 ext4 ro, old files 0" root=/dev/vda1 ro
try "virtio, by UUID, writable" ext4 "$vd" "ARRIVED on /dev/vda1 ext4 rw" root=UUID=$U rw
try "by the label of the file system" ext4 "$vd" "ARRIVED on /dev/vda1" "root=\"LABEL=my root\""
try "by the id of the partition" ext4 "$vd" "ARRIVED on /dev/vda1" root=PARTUUID=$P
try "by the name of the partition" ext4 "$vd" "ARRIVED on /dev/vda1" "root=\"PARTLABEL=the root\""
try "by a link of /dev/disk" ext4 "$vd" "ARRIVED on /dev/vda1" root=/dev/disk/by-uuid/$U
try "NVMe" ext4 "-device nvme,drive=d,serial=x" "ARRIVED on /dev/nvme0n1p1" root=UUID=$U
try "SCSI" ext4 "-device virtio-scsi-pci -device scsi-hd,drive=d" "ARRIVED on /dev/sda1" root=UUID=$U
try "SATA" ext4 "-device ahci,id=a -device ide-hd,drive=d,bus=a.0" "ARRIVED on /dev/sda1" root=UUID=$U
try "IDE" ext4 "-device ide-hd,drive=d" "ARRIVED on /dev/sda1" root=UUID=$U
try "xfs" xfs "$vd" "ARRIVED on /dev/vda1 xfs" root=UUID=$U
try "btrfs" btrfs "$vd" "ARRIVED on /dev/vda1 btrfs" root=UUID=$U rootfstype=btrfs
try "another program, with a word" ext4 "$vd" "args single" root=/dev/vda1 init=/sbin/init single
try "a setting for a driver" ext4 "$vd" "ARRIVED.* 64$" root=/dev/vda1 virtio_blk.queue_depth=64
try "a missing disk is named" ext4 "$vd" "can't start this machine: there is no disk for root=UUID=dead" root=UUID=dead
wait; cat "$w"/out?  "$w"/out?? 2>/dev/null

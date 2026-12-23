#!/bin/bash
# Cut the power again and again while services start, stop and log, then look at what is left.
# usage: check/power.sh IMAGES [CUTS]      for a throwaway machine: its work folders stay in /tmp
set -eu
dir=$1; cuts=${2:-6}; work=$(mktemp -d /tmp/bsys-power.XXXXXX)

cat > "$work/cut.sh" <<'E'
while :; do systemctl restart nginx cron; logger -t cut line; done
E
cat > "$work/look.sh" <<'E'
junk=$(cat /var/log/bsys/*.log | grep -avE '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.]{15}Z [0-7] ' | cut -c1-60 | tr '\n\0' '|0')
echo "LEFT $(systemctl is-active nginx cron ssh | tr '\n' ' ')boots $(journalctl --list-boots | wc -l), broken log lines: '$junk'"
sleep 0.5; systemctl poweroff
E

vm() { # FOLDER STEP SECONDS
  mkdir "$1/$2"; cp "$work/$2.sh" "$1/$2/test.sh"
  truncate -s 4M "$1/$2.img"; mkfs.ext4 -q -O ^has_journal -d "$1/$2" "$1/$2.img"
  timeout -s KILL "$3" qemu-system-x86_64 -enable-kvm -cpu host -smp 2 -m 1G -nographic -no-reboot -nodefaults -serial stdio \
    -kernel "$dir/vmlinuz" -initrd "$dir/initrd" -append "root=/dev/vda ro console=ttyS0 quiet panic=1" \
    -drive file="$1/disk",if=virtio,cache=writethrough -drive file="$1/$2.img",if=virtio,format=raw,readonly=on \
    -netdev user,id=n -device virtio-net-pci,netdev=n,addr=3 </dev/null >"$1/$2.out" 2>&1 || true
}

one() { # NUMBER SECONDS
  mkdir "$work/$1"
  qemu-img create -q -f qcow2 -F raw -b "$(realpath "$dir")/bsys.img" "$work/$1/disk"
  vm "$work/$1" cut "$2"
  # The killed machine holds its disk for another moment.
  # Blocks that nobody owns (3) are normal after that.
  local k=0 r; while r=0; qemu-img check -q "$work/$1/disk" >/dev/null 2>&1 || r=$?; [ $r != 0 ] && [ $r != 3 ]; do
    sleep 0.1; k=$((k + 1)); [ $k -lt 100 ] || { echo "cut after $2 s: BAD  the disk is still held or broken after 10 s"; return; }
  done
  vm "$work/$1" look 25
  left=$(grep -ao 'LEFT.*' "$work/$1/look.out" | tr -d '\r') || left="BAD  it did not come back"
  echo "cut after $2 s: $left"
}

# Not more machines at once than half of the processors can carry.
most=$(($(nproc) / 4 + 1))
for i in $(seq "$cuts"); do
  while [ "$(jobs -rp | wc -l)" -ge $most ]; do sleep 0.2; done
  one "$i" "$(awk "BEGIN{print 2 + ($i - 1) % 12 * 0.45 + 0.45}")" & done 2>/dev/null
wait

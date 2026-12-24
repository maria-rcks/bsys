#!/bin/bash
# Make build/order.txt anew: which functions a real Debian needs while it starts and runs.
# build/link.sh puts those side by side at the front of the program. A new process then touches a few
# pages instead of twenty, and the rest of the program stays on the disk until somebody uses it.
# usage: build/order.sh IMAGES      IMAGES from check/vm-images.sh. A minute, for a throwaway machine.
set -eu
cd "$(dirname "$0")/.."; dir=$1; w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
STRIP= build/link.sh "$w/bsys" src bsys.main >/dev/null 2>&1
mkdir "$w/t"; cp "$w/bsys" out/init "$w/t/"; cc -O2 -static -o "$w/t/order" build/order.c
# Without what the linker took out of functions: it finds those itself, their names change with each
# build, and so many stops would make the machine too slow.
nm -S "$w/bsys" | awk 'NF == 4 && tolower($3) ~ /[tw]/ && $4 !~ /^OUTLINED_/ {print $1}' > "$w/t/addresses"
cat > "$w/t/go.sh" <<'S'
#!/bin/sh
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
mount -t proc proc /proc 2>/dev/null; cp /t/bsys /usr/lib/bsys/bsys; cp /t/order /t/addresses /root; mount -o remount,ro /
(/t/order /t/bsys /t/addresses 40 /dev/vdc 2>/dev/ttyS0; echo o > /proc/sysrq-trigger) &
sleep 1; exec /usr/lib/bsys/init
S
chmod 755 "$w/t/go.sh"
# D-Bus is asked for by name, because not every Debian starts it by itself.
printf 'systemctl start dbus.service\nsystemctl restart cron\nsystemctl stop cron\nsystemctl start cron\nsystemctl daemon-reload\nsystemctl restart ssh\n' > "$w/t/test.sh"
truncate -s 32M "$w/t.img" "$w/out"; mkfs.ext4 -q -O ^has_journal -d "$w/t" "$w/t.img"
qemu-img create -q -f qcow2 -F raw -b "$(realpath "$dir")/bsys.img" "$w/disk"
timeout 75 qemu-system-x86_64 -enable-kvm -cpu host -smp 4 -m 2G -nographic -no-reboot -nodefaults -serial stdio -kernel "$dir/vmlinuz" -initrd "$([ -e "$dir/initrd.bsys" ] && echo "$dir/initrd.bsys" || echo "$dir/initrd")" \
  -append "root=/dev/vda ro console=ttyS0 panic=1 quiet net.ifnames=1 init=/bin/sh -- -c \"mount -o remount,rw /; mkdir -p /t; mount -o ro /dev/vdb /t; exec /t/go.sh\"" \
  -drive file="$w/disk",if=virtio,cache=unsafe -drive file="$w/t.img",if=virtio,format=raw,readonly=on -drive file="$w/out",if=virtio,format=raw \
  -netdev user,id=n -device virtio-net-pci,netdev=n,addr=3 </dev/null >"$w/log" 2>&1 || true
tr -d '\0' < "$w/out" > "$w/calls"
# A new process first, because there are many. Then what stays, then what a start needs once.
nm -S "$w/bsys" | python3 -c '
import re, sys
real = {}
for l in sys.stdin:
    f = l.split()
    if len(f) == 4: real[int(f[0], 16)] = (re.sub(r"_[0-9a-f]{24,}$", "", re.sub(r"\$[0-9a-f]{32}(?=\$|$)", "", f[3])), int(f[1], 16))
kinds = {}
for l in open(sys.argv[1]):
    k, a = l.split()
    kinds.setdefault(k, []).append(int(a, 16))
# What most new processes call comes before what only a few do.
often = {}
for a in kinds.get("child", []): often[a] = often.get(a, 0) + 1
for k in ["child", "manager", "bsys-bus", "systemctl"]:
    if k not in kinds: sys.exit(f"nothing of {k} was seen; run it again")
kinds["child"] = sorted(often, key=lambda a: -often[a])
done = set()
first = ["child", "manager", "bsys-log", "bsys-bus", "systemctl"]
for k in first + [k for k in kinds if k not in first]:
    new = [a for a in kinds.get(k, []) if a not in done]
    done.update(new)
    print(f"{k}: {len(kinds.get(k, []))} functions, {len(new)} new, {sum(real[a][1] for a in new)} bytes", file=sys.stderr)
    for a in new: print(real[a][0])
' "$w/calls" > "$w/order" || exit 1
[ "$(wc -l < "$w/order")" -gt 400 ] || { echo "too few functions"; tail -c 1500 "$w/log"; exit 1; }
cp "$w/order" build/order.txt

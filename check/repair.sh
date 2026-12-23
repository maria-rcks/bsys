#!/bin/bash
# A machine whose start goes wrong: does it end where somebody can repair it, and does it stay there?
# usage: check/repair.sh IMAGES      IMAGES from check/vm-images.sh. A minute, for a throwaway machine.
set -u
cd "$(dirname "$0")/.."; img=$1; w=$(mktemp -d /tmp/bsys-repair.XXXXXX); trap 'rm -rf "$w"' EXIT
is() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "BAD  $1: wanted '$3', got '$2'"; fi; }
U=0a1b2c3d-7777-2222-3333-444455556666
# The first start changes the disk, and the second one is looked at from a unit that stays everywhere.
cat > "$w/first.sh" <<'S'
case=$(sed -n 's/.*case=\([a-z-]*\).*/\1/p' /proc/cmdline); mkdir -p /data
case $case in
  missing) echo 'UUID=dead0000-0000-4000-8000-000000000000 /data ext4 defaults,x-systemd.device-timeout=6 0 2' >> /etc/fstab;;
  nofail) echo 'UUID=dead0000-0000-4000-8000-000000000000 /data ext4 defaults,nofail,x-systemd.device-timeout=6 0 2' >> /etc/fstab;;
  disk) echo 'UUID=0a1b2c3d-7777-2222-3333-444455556666 /data ext4 defaults 0 2' >> /etc/fstab;;
esac
printf '#!/bin/sh\nsay() { echo "R|$*" > /dev/ttyS0; }\nsleep ${1:-14}; for i in 1 2; do say "$i $(systemctl is-system-running) $(systemctl is-active emergency.target rescue.target ssh.service local-fs.target multi-user.target data.mount | tr "\\n" " ")jobs=$(systemctl list-jobs | grep -c start)"; logger -t x "somebody knocks at syslog"; sleep 4; done; say "failed $(systemctl list-units --failed --plain --no-legend | wc -l)"; sleep 0.5; sync; systemctl reboot --force; sleep 3; echo b > /proc/sysrq-trigger\n' > /usr/local/bin/look; chmod 755 /usr/local/bin/look
printf '[Unit]\nDefaultDependencies=no\nIgnoreOnIsolate=yes\n[Service]\nExecStart=/usr/local/bin/look\n' > /etc/systemd/system/look.service; mkdir -p /etc/systemd/system/sysinit.target.wants /etc/systemd/system/emergency.target.wants
ln -s ../look.service /etc/systemd/system/sysinit.target.wants/; ln -s ../look.service /etc/systemd/system/emergency.target.wants/; rm -f /etc/systemd/system/multi-user.target.wants/vm-test.service
# A switch that brings a machine back which nobody can reach: a timer that goes on in emergency mode.
printf '[Unit]\nDefaultDependencies=no\nIgnoreOnIsolate=yes\n[Timer]\nOnBootSec=16\n[Install]\nWantedBy=sysinit.target emergency.target\n' > /etc/systemd/system/switch.timer
printf '[Unit]\nDefaultDependencies=no\n[Service]\nType=oneshot\nExecStart=/bin/sh -c "echo going back; sleep 0.2; systemctl reboot"\nStandardOutput=journal+console\n' > /etc/systemd/system/switch.service
if [ $case = switch ]; then echo 'UUID=dead0000-0000-4000-8000-000000000000 /data ext4 defaults,x-systemd.device-timeout=6 0 2' >> /etc/fstab; systemctl enable switch.timer; rm /etc/systemd/system/*.wants/look.service; fi
echo "=== end"; sleep 0.5; systemctl poweroff
S
one() { # NAME CASE KERNEL-WORDS EXTRA
  VM_KEEP=$w/$1.q VM_MORE="${4:-}" check/vm.sh "$img" bsys "$w/first.sh" 60 "quiet case=$2" > "$w/$1.first" 2>&1
  [ -z "${4:-}" ] || debugfs -w -R "ssv state 2" "$w/data.img" > /dev/null 2>&1
  VM_BASE=$w/$1.q VM_MORE="${4:-}" check/vm.sh "$img" bsys /dev/null 60 "quiet $3" > "$w/$1.out" 2>&1
}
got() { tr -d '\r' < "$w/$1.out" | grep -ao "R|$2 .*" | head -1 | cut -c$((4 + ${#2}))-; }
truncate -s 64M "$w/data.img"; mkfs.ext4 -q -F -U $U "$w/data.img"
one missing missing "" & one nofail nofail "" & one word none emergency & one switch switch "" & one rescue none rescue &
one disk disk "" "-drive file=$w/data.img,if=virtio,format=raw" & wait
#                                    system      emergency rescue ssh      local-fs multi-user data
for i in 1 2; do is "a missing disk leads to emergency mode ($i)" "$(got missing $i)" "maintenance active inactive inactive inactive inactive inactive jobs=0"; done
is "one that may be missing doesn't" "$(got nofail 1 | cut -d' ' -f3-6)" "inactive active active active"
for i in 1 2; do is "'emergency' on the kernel's line ($i)" "$(got word $i | cut -d' ' -f1-4)" "maintenance active inactive inactive"; done
is "'rescue' on the kernel's line" "$(got rescue 1 | cut -d' ' -f1-4)" "maintenance inactive active inactive"
is "a broken disk is repaired and mounted" "$(got disk 1 | cut -d' ' -f4-7) $(dumpe2fs -h "$w/data.img" 2>/dev/null | sed -n 's/^Filesystem state: *//p')" "active active active active clean"
for k in missing word; do is "restarting works from there ($k)" "$(tr -d '\r' < "$w/$k.out" | grep -ac 'reboot: Restarting system')" 1; done
is "a timer goes on in emergency mode, is heard on the console, and restarts the machine" "$(tr -d '\r' < "$w/switch.out" | grep -aoE '(sh\[[0-9]+\]: going back|reboot: Restarting system)' | sed 's/\[[0-9]*\]//' | tr '\n' ' ')$(tr -d '\r' < "$w/switch.out" | grep -ac 'Press Enter for')" "sh: going back reboot: Restarting system 1"
for k in missing nofail word rescue disk; do got $k 1 > /dev/null; done; grep -L 'R|' "$w"/{missing,nofail,word,rescue,disk}.out | sed 's/^/no answer at all: /'

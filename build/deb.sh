#!/bin/bash
# Pack bsys as a Debian package that takes the place of `systemd` and `systemd-sysv`.
# usage: build/deb.sh OUT.deb [VERSION]     after build/build.sh; needs only ar, tar and xz
set -eu
cd "$(dirname "$0")/.."; out=$(realpath -m "$1"); v=${2:-0.1}
# The version of Debian's systemd whose place it takes: others ask for exactly this one.
as=257.13-1~deb13u1
w=$(mktemp -d /tmp/bsys-deb.XXXXXX); r=$w/root; sys=$r/usr/lib/systemd
mkdir -p "$r"/usr/{bin,sbin,lib/bsys,lib/tmpfiles.d,lib/sysusers.d,share/dbus-1/system.d,share/doc/bsys} "$sys"/{system,user}
install -m 755 out/init out/bsys "$r/usr/lib/bsys/"
for n in systemctl journalctl loginctl hostnamectl timedatectl localectl systemd-{tmpfiles,sysusers,escape,notify,detect-virt,machine-id-setup,cat}; do ln -s ../lib/bsys/bsys "$r/usr/bin/$n"; done
ln -s ../lib/bsys/bsys "$r/usr/bin/bsys"
for n in sysctl modules-load binfmt random-seed remount-fs update-done user-sessions fsck user-runtime-dir; do ln -s ../bsys/bsys "$sys/systemd-$n"; done
ln -s ../bsys/init "$sys/systemd"
# Logins, in the place of Debian's libpam-systemd. Files in /etc/pam.d may name the module either way.
pam=$r/usr/lib/x86_64-linux-gnu/security; mkdir -p "$pam" "$r/usr/share/pam-configs"
install -m 644 out/pam_bsys.so "$pam/"; ln -s pam_bsys.so "$pam/pam_systemd.so"
printf 'Name: Tell bsys who logs in\nDefault: yes\nPriority: 0\nSession-Interactive-Only: yes\nSession-Type: Additional\nSession:\n\toptional\tpam_bsys.so\n' > "$r/usr/share/pam-configs/bsys"
# These take the place of files of Debian's package udev, whose rules stay in use.
ln -s ../bsys/bsys "$sys/systemd-udevd"; ln -s ../lib/bsys/bsys "$r/usr/bin/udevadm"
udev="/usr/lib/systemd/systemd-udevd /usr/bin/udevadm $(for n in systemd-udevd.service systemd-udev-trigger.service systemd-udev-settle.service udev.service sysinit.target.wants/systemd-udevd.service; do printf '/usr/lib/systemd/system/%s ' $n; done)"
ln -s ../lib/bsys/init "$r/usr/sbin/init"
for n in reboot poweroff halt shutdown telinit runlevel; do ln -s ../lib/bsys/bsys "$r/usr/sbin/$n"; done
for kind in system user; do
  f=
  while IFS= read -r l; do
    case $l in
      "=== "*) f=$sys/$kind/${l#=== }; mkdir -p "$(dirname "$f")";;
      "+++ "*) l=${l#+++ }; p=$sys/$kind/${l%% -> *}; mkdir -p "$(dirname "$p")"; ln -s "${l##* -> }" "$p"; f=;;
      "#"*) ;;
      *) [ -n "$f" ] && printf '%s\n' "$l" >> "$f";;
    esac
  done < units/$kind
done
install -m 644 LICENSE THIRD-PARTY.md licenses/LGPL-2.1.txt "$r/usr/share/doc/bsys/"
mkdir -p "$r/usr/lib/modprobe.d"; printf '# These drivers would each make an interface that nobody asked for.\noptions dummy numdummies=0\noptions bonding max_bonds=0\noptions ifb numifbs=0\n' > "$r/usr/lib/modprobe.d/bsys.conf"
cp units/tmpfiles "$r/usr/lib/tmpfiles.d/bsys.conf"; cp units/sysusers "$r/usr/lib/sysusers.d/bsys.conf"
for n in systemd1 login1 hostname1 timedate1 locale1; do
  cat > "$r/usr/share/dbus-1/system.d/org.freedesktop.$n.conf" <<X
<?xml version="1.0"?>
<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN" "https://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<!-- Only root is $n. Everybody may talk to it: it looks at who asks. -->
<busconfig>
  <policy user="root"><allow own="org.freedesktop.$n"/></policy>
  <policy context="default"><allow send_destination="org.freedesktop.$n"/><allow receive_sender="org.freedesktop.$n"/></policy>
</busconfig>
X
done
mkdir "$w/c"
cat > "$w/c/control" <<X
Package: bsys
Version: $v
Architecture: amd64
Maintainer: bsys <noreply@invalid>
Priority: important
Section: admin
Multi-Arch: foreign
Installed-Size: $(du -sk "$r" | cut -f1)
Depends: mount, util-linux, libpam0g, libpam-runtime
Provides: systemd (= $as), systemd-sysv (= $as), systemd-sysusers (= $as), systemd-tmpfiles (= $as), libpam-systemd (= $as), default-logind, logind
Conflicts: systemd, systemd-sysv, libpam-systemd, sysvinit-core, runit-init
Replaces: systemd, systemd-sysv, libpam-systemd
Description: starts, supervises and logs everything on a machine
 Process 1 and system manager in Blood. It reads the unit files of systemd and
 answers its commands, and takes the place of Debian's systemd package.
X
cat > "$w/c/postinst" <<'X'
#!/bin/sh
set -e
if [ "$1" = configure ]; then
    systemd-machine-id-setup || true
    systemd-sysusers bsys.conf || true
    systemd-tmpfiles --create bsys.conf >/dev/null 2>&1 || true
    pam-auth-update --package || true
    if [ -d /run/bsys ]; then systemctl daemon-reload || true; fi
fi
X
cat > "$w/c/preinst" <<X
#!/bin/sh
set -e
if [ "\$1" = install ] || [ "\$1" = upgrade ]; then
    for f in $udev; do dpkg-divert --quiet --package bsys --divert "\$f.udev" --rename --add "\$f"; done
fi
X
cat > "$w/c/prerm" <<'X'
#!/bin/sh
set -e
if [ "$1" = remove ]; then pam-auth-update --package --remove bsys || true; fi
X
cat > "$w/c/postrm" <<X
#!/bin/sh
set -e
if [ "\$1" = remove ] || [ "\$1" = abort-install ]; then
    for f in $udev; do dpkg-divert --quiet --package bsys --divert "\$f.udev" --rename --remove "\$f"; done
fi
X
chmod 755 "$w"/c/p*
# The start disk has a copy of the part for devices.
echo "activate-noawait update-initramfs" > "$w/c/triggers"
(cd "$r" && find . -type f -printf '%P\0' | sort -z | xargs -0 md5sum) > "$w/c/md5sums"
echo 2.0 > "$w/debian-binary"
tar -C "$w/c" --owner=0 --group=0 --sort=name -cJf "$w/control.tar.xz" .; tar -C "$r" --owner=0 --group=0 --sort=name -cJf "$w/data.tar.xz" .
(cd "$w" && ar rc bsys.deb debian-binary control.tar.xz data.tar.xz); mkdir -p "$(dirname "$out")"; mv "$w/bsys.deb" "$out"; ls -l "$out" | awk '{print $5, $9}'

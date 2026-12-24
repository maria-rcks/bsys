#!/bin/bash
# Get the Debian 13 folder that check/vm-images.sh makes its images from.
# usage: sudo check/vm-root.sh ROOT [t3]      with t3 it also installs T3 Code, for bench/boot.py
set -eu
r=$1; export DEBIAN_FRONTEND=noninteractive; mkdir -p "$r"
debootstrap --variant=minbase --include=systemd-sysv,systemd,udev,e2fsprogs,dbus,openssh-server,iproute2,linux-image-cloud-amd64,initramfs-tools,cron,rsyslog,procps,less,ca-certificates,curl,python3-minimal,nginx-light,libpam-systemd,kmod,ifupdown,isc-dhcp-client,logrotate,man-db,sudo,git,libatomic1 \
  trixie "$r" http://deb.debian.org/debian
chroot "$r" useradd -m -s /bin/bash dev
[ "${2:-}" = t3 ] || exit 0
cp /etc/resolv.conf "$r/etc/resolv.conf"
chroot --userspec=1000:1000 "$r" /usr/bin/env -i HOME=/home/dev USER=dev PATH=/home/dev/.local/bin:/usr/bin:/bin bash -c 'cd; curl -fsSL https://t3.codes/install.sh | T3CODE_CHANNEL=nightly sh'

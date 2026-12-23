#!/bin/bash
# Does bsys set up the network like Debian's ifup, from the same files? One machine with systemd and
# ifup, one with bsys. Both go through the same configurations, and the results are compared.
# usage: check/network.sh IMAGES
set -eu
cd "$(dirname "$0")/.."; dir=$1; w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
cat > "$w/steps.sh" <<'S'
exec 2>&1
systemctl stop networking; rm -rf /etc/network/interfaces.d; mkdir -p /etc/network/interfaces.d; cp /etc/resolv.conf /root/r
cat > /etc/network/if-up.d/zz-tell <<'X'
#!/bin/sh
echo "$IFACE $ADDRFAM $METHOD $MODE $PHASE $IF_ADDRESS" >> /root/told
X
cp /etc/network/if-up.d/zz-tell /etc/network/if-post-down.d/zz-tell; chmod 755 /etc/network/if-*.d/zz-tell
look() { # what others can see
  ip -o addr show | grep -v -e ' fe80' -e ' fec0' | sed -E 's/valid_lft [0-9]+sec/valid_lft N/; s/preferred_lft [0-9]+sec/preferred_lft N/; s/^[0-9]+: //; s/ +/ /g; s/\\//; s/ (noprefixroute|proto kernel_lo)//; s/ +$//' | sort
  ip -o link show | sed -E 's/^[0-9]+: //; s/ +/ /g; s/qdisc.*link/link/; s/altname.*//; s/NO-CARRIER,//; /^dummy0/ s/ether [0-9a-f:]+/ether N/; s/[\\ ]+$//' | sort
  for f in 4 6; do ip -$f route show | grep -v -e fe80 -e fec0 -e 'proto ra' | sed -E 's/ proto dhcp//; s/expires [0-9]+sec//; s/ +$//' | sort; done
  cat /etc/resolv.conf; sort /run/network/ifstate; sort /root/told /root/cmd 2>/dev/null
}
try() { # NAME, with the file on the input
  { echo "auto lo"; echo "iface lo inet loopback"; cat; } > /etc/network/interfaces
  systemctl reset-failed networking 2>/dev/null; rm -f /root/told /root/cmd; echo "#### $1"; timeout 80 systemctl start networking; r=$?; echo "start $r"; [ $r = 0 ] || journalctl -u networking -n 4 --no-pager -o cat | sed "s/^/#log /"; look; systemctl stop networking; echo "stop $?"; echo "-- after"; look; ip link set ens20 mtu 1500; ip addr flush dev ens20 2>/dev/null; ip addr flush dev ens3; : > /etc/resolv.conf
}
try "lent by a server" <<'X'
auto ens3
iface ens3 inet dhcp
X
try "written down, with mask, gateway and names" <<'X'
auto ens20
iface ens20 inet static
    address 192.168.77.5
    netmask 255.255.255.0
    broadcast 192.168.77.255
    gateway 192.168.77.1
    mtu 1400
X
try "short form, metric, IPv6 and commands" <<'X'
auto ens20 ens3
iface ens20 inet static
    address 10.9.8.7/20
    gateway 10.9.0.1
    metric 77
    pre-up echo "pre $IFACE" >> /root/cmd
    up echo "up $IFACE $IF_METRIC" >> /root/cmd
    post-up ip route add 10.50.0.0/16 via 10.9.0.2 || true
    down echo "down $IFACE" >> /root/cmd
    post-down echo "gone $IFACE" >> /root/cmd
iface ens20 inet6 static
    address 2001:db8::5/64
    gateway 2001:db8::1
iface ens3 inet dhcp
    up echo "lent $IFACE" >> /root/cmd
X
try "by hand" <<'X'
auto ens20
iface ens20 inet manual
    up ip addr add 172.16.5.5/24 dev $IFACE
    up ip link set $IFACE up
X
printf 'auto ens20\niface ens20 inet static\n  address 192.168.9.9/24\n' > /etc/network/interfaces.d/card; printf 'junk\n' > /etc/network/interfaces.d/not.this
try "from other files, two addresses" <<'X'
source-directory interfaces.d
iface ens20 inet static
  address 192.168.9.10/24
X
rm /etc/network/interfaces.d/*
try "one that isn't there, and one that is" <<'X'
auto ens9 ens20
iface ens9 inet static
  address 1.2.3.4/24
iface ens20 inet static
  address 192.168.9.9/24
X
try "something bsys doesn't know" <<'X'
auto ens20 dummy0
iface ens20 inet static
  address 192.168.9.9/24
iface dummy0 inet static
  pre-up ip link add dummy0 type dummy
  address 192.168.200.1/24
  tunnel-remark x
X
S
sed 's/^exec 2>&1/exec > \/tmp\/o 2>\&1/' "$w/steps.sh" > "$w/run.sh"; echo 'cat /tmp/o > /dev/vdc; sync; systemctl poweroff' >> "$w/run.sh"
for k in debian bsys; do VM_OUT="$w/$k" VM_MORE="-netdev user,id=m,restrict=on -device virtio-net-pci,netdev=m,addr=0x14,mac=52:54:00:00:00:44" timeout 100 check/vm.sh "$dir" $k "$w/run.sh" 90 quiet > "$w/$k.log" 2>&1 & done; wait
for k in debian bsys; do tr -d '\0' < "$w/$k" > "$w/$k.txt"; [ -s "$w/$k.txt" ] || { echo "$k said nothing"; tail -20 "$w/$k.log"; }; done
python3 - "$w/debian.txt" "$w/bsys.txt" <<'P'
import sys
def parts(f):
    out, name = {}, None
    for l in open(f, errors="replace").read().splitlines():
        if l.startswith("#### "): name = l[5:]; out[name] = []
        elif name: out[name].append(l)
    return out
a, b = parts(sys.argv[1]), parts(sys.argv[2])
for n in a:
    x, y = a[n], b.get(n, [])
    x, y = ([l for l in q if not l.startswith(('#log', 'Job for', 'See '))] for q in (x, y))
    d = [("ifup", l) for l in x if l not in y] + [("bsys", l) for l in y if l not in x]
    print("ok  " if not d else "BAD ", n)
    if d and any(l.startswith('#log') for l in b.get(n, [])): print('       bsys says:', [l[5:] for l in b[n] if l.startswith('#log')])
    for w, l in d[:14]: print("      ", w, l[:170])
P

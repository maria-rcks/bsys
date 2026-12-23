# bsys: status

2026-12-23, first version. Everything here ran on a throwaway cloud machine and in VMs on it. bsys is on no real machine.

## What works

- A Debian 13 boots **without systemd's packages**: apt installs `bsys` in the place of `systemd` and `systemd-sysv`, and network, SSH, web server, cron, D-Bus, logins, the users' own services and T3 Code come up. What is left of systemd are a client library that three programs of Debian load, and udev's rules files.
- Units: services of all types, sockets, timers, targets, mounts, swap, devices, paths, scopes, slices, templates, drop-ins, presets, conditions, generators.
- **Every security setting that Debian's 2,320 packaged units ask for is applied**, but `LoadCredentialEncrypted`, which one unit wants. A unit that asks for a protection bsys can't give does not start, says why, and names the switch for its own drop-in: `X-BsysUnprotected=yes`.
- Users that exist only while a service runs, credentials, limits on memory, processors and processes, restarts with limits, watchdog, `sd_notify`, socket activation.
- Early in the boot: file system checks, `/etc/fstab`, consoles, SysV scripts, `tmpfiles.d`, `sysusers.d`, `sysctl.d`, `modules-load.d`, `binfmt.d`, the random seed.
- Logins with sessions, lingering users and locks against a shutdown, the host name, time and language, over D-Bus and with `loginctl`, `hostnamectl`, `timedatectl` and `localectl`.
- `systemctl` and `journalctl` for the common calls, including `--output=json` and `show --property`. The log takes what services print, syslog, the journal's own format and kernel messages, and passes it on to rsyslog.

## Checks

| Check | Result |
|---|---|
| `check/like_systemd.py`: 58 units started, run and stopped by systemd and by bsys | 999 of 1,000 answers the same. The other one is Ubuntu's extra `/snap/bin` in `PATH` |
| the same, while bsys's manager is killed about 20 times | 999 of 1,000, in ten runs of ten |
| `check/archive_units.py`: all 2,320 system units of Debian's archive read by both | 24,550 of 24,742 values the same |
| `check/escape.py`: a program tries to break out in 121 ways, locked in by 66 units, under both | nothing gets out of bsys that systemd stops. bsys stops 12 more |
| `check/unsafe.sh`: the refusal, dynamic users, credentials | 13 of 13 |
| `check/like_setup.py`: all `sysusers.d` and `tmpfiles.d` files of the archive applied by both | 400 of 400 accounts and 503 of 508 files the same. The 5 are one link that differs only with `--root` |
| `check/crash.py`: connections during 38 kills of the manager | 7,432 made, none refused, 6 cut, slowest answer 5 ms |
| `check/broken.sh`: order in a circle, nonsense units, manager and log killed, a memory hog, a processor hog, a jumping clock, a full disk | 20 of 20 |
| `check/power.sh`: power cut 2.4 to 5.6 s after the start, while services restart | came back 8 of 8 times |
| `check/packages.sh`: redis, memcached, at, postgresql-common, mariadb, haproxy installed, installed again and removed by apt | 48 of 48 |
| `check/without.sh`: process 1 of a container with its own control groups, without inotify, without /sys, control groups, inotify and named pipes, without signalfd and `rt_sigtimedwait`, without `clone3`, and without epoll, where it stops with one sentence. At rest a missing call keeps no processor busy | 62 of 62 |
| `check/logins.sh`: su, SSH, sessions, a login without D-Bus, the user's services, lingering, bus activation, syslog | 25 of 25, 22 of them as on stock Debian |

## Numbers

Medians, slowest in brackets, interleaved on the same machine.

**As process 1, beside systemd, dinit, runit, s6, OpenRC and busybox:** [docs/numbers.md](docs/numbers.md) has all rows, also those that bsys loses.

A whole Debian 13 with its own start disk, devices, D-Bus, network, web server, SSH and T3 Code, 10 starts each in random order:

| | bsys | systemd |
|---|---|---|
| Kernel start until SSH answers | **0.88 s** (1.34) | 2.96 s (3.29) |
| Kernel start until T3 Code answers | **3.04 s** (4.31) | 5.08 s (6.34) |
| Memory of everything each brings: process 1, log, devices, logins, addresses | **3.5 MB** (3.6) | 19.9 MB (23.4) |

bsys uses its own start disk and network setup here, systemd those of Debian (`initramfs-tools`, `ifupdown`, `dhclient`). The machine was busier than on the day's first measurement, when it was 0.79 and 2.75 s. With Debian's start disk and `ifup`, bsys took 1.70 s until SSH. In that version one start of five took 3.6 s, and later 3 of 12, which ran side by side, a second more than the others. The cause is not known. In 108 later starts with bsys's own start disk and network the slowest took 1.34 s.

| Search in 884 MB of log, 5 times | bsys | journalctl | grep | rg |
|---|---|---|---|---|
| a word | **67 ms** (133) | 78 s (80) | 725 ms (1,104) | 98 ms (115) |
| a word, exact case | **70 ms** (112) | 79 s (84) | 430 ms (948) | 73 ms (84) |
| all lines of a quiet service | **2 ms** (2) | 7 ms (24) | 869 ms (883) | 64 ms (76) |
| the last 10 lines | 2 ms (3) | 6 ms (8) | **1 ms** (1) | **1 ms** (1) |

**Where others win:** busybox and runit need less memory and disk, and busybox has the last service up 5 to 60 ms sooner in some starts. dinit stops 200 services sooner. busybox keeps no output and makes no control groups. dinit and runit start a crashed service again at once, while unit files ask for 100 ms.

**Not measured:** NixOS and a no-change sync (not built).

## What is missing

- **PAM** for services with `PAMName=`: only the user's folder is set. No other module runs.
- `RestrictFileSystems`, `SocketBindAllow`, `RestrictNetworkInterfaces`, `RootImage`, encrypted credentials: refused.
- Parts of systemd that Debian ships in the same package and bsys has no answer for yet: `busctl`, `systemd-run`, `systemd-analyze`, networkd, sleep and hibernation, the EFI variables.
- Taking over a screen and devices for desktops (`TakeControl`, `TakeDevice`).
- **Devices:** the rules files are still those of Debian's package udev, as data. The database of hardware names (`*_FROM_DATABASE`), stable MAC addresses for virtual interfaces and alternative interface names are missing. Compared only on virtual machines so far, not on real hardware.
- **The start disk** (`bsys start-disk`) knows plain disks and partitions with ext4, xfs and btrfs. It refuses encrypted disks, LVM, RAID and network disks, for which Debian's stays. The package doesn't install it by itself, and it ran only on virtual machines.
- **Network:** only `/etc/network/interfaces`, and of it `loopback`, `dhcp`, `static` and `manual` for IPv4, `auto`, `static` and `manual` for IPv6. Everything else goes to `ifup`. networkd's files and netplan are not read. `ifdown` on an address that bsys got from a server still starts `dhclient`.
- systemd's client library is still loaded by three of Debian's own programs: `dbus-daemon`, `rsyslogd` and `agetty`.
- **The login module** (`pam_bsys.so`) does what a login needs: session, type, class, seat and the user's folder. It doesn't read the other settings of systemd's user records, such as limits for one user.
- `journalctl -g` finds plain text, not patterns.
- Without control groups a stop reaches only a service's own process, not what that one started. Without named pipes what services print is not kept. bsys says both on the console when it starts.
- Path units are looked at twice a second. Automounts are skipped. Limits on slices are not set.
- `isolate` and a real emergency mode, `edit`.
- Up to two seconds of log are lost in a power cut.

## What is hard

1. **Being a drop-in for logind and networkd.** Desktops and `libsystemd` expect their exact D-Bus behavior.
2. **Packages.** dpkg's order of maintainer scripts, triggers, diversions and changed config files has to match exactly, also after a power cut in the middle.
3. **Process 1 in a young language.** It is small and takes no memory after the start, but nobody has reviewed the machine code of Blood's runtime in it.
4. **Starting faster than dinit** while making a control group for each service.

## Next

1. Packages: read Debian's signed lists, install and remove `.deb` files, dpkg's database, then `apt` and `dpkg` calls. Compare with the real ones on every package with a service, and cut the power at every step.
2. Snapshots, undo, sync and the way back after a bad boot, with bloodos's file formats and checks. See below.
3. The least that starting and stopping a service can cost with a control group and its own output, beside dinit.
4. Network setup, names and time without systemd's programs.
5. Service folders of OpenRC, runit, s6 and dinit, crontabs and supervisord files.

## Before bsys takes over the `bloodos` command

The entry test is in `BOUNDARY.md` of the bos repository: `os/check/check.sh`, `os/check/restore.sh` and `os/takeover/check/check.sh`, three times in a row, and a machine that ran the Python version keeps its drift, snapshots and last good system.

Two gaps in bsys that this test will hit, both untested:

- **Emergency mode.** A missing disk in `/etc/fstab` has to lead there, and bloodos's dead man's switch has to run in it. bsys only starts `emergency.target` beside everything else, and has no `isolate`.
- **The old system's disk after a take-over** (`/run/bloodos/host`). The running system is a file on it. At the end bsys makes only `/` read-only, not a disk below it that can't be unmounted.

What its image uses, by the list of its agent. "In the code" means only that bsys reads the setting; none of it has run with that image.

- **First, because a gap can leave a machine out of reach:** emergency mode when a local mount fails, with timers that go on in it (`IgnoreOnIsolate=` is read, but there is no `isolate`). `systemctl reboot` and `reboot --force` from there. `RuntimeWatchdogSec=` and `RebootWatchdogSec=` (missing). A `/run` that comes from the start disk stays, and the disk at `/run/bloodos/host` is never unmounted (untested).
- **Missing altogether:** `x-systemd.device-timeout`, `StandardOutput=journal+console`, `system.conf.d`, `user.conf.d`, `sleep.conf.d`, `environment.d`, `systemd-run`, limits on slices, and the parts for networkd's files, `networkctl`, `systemd-networkd-wait-online`, names (resolved) and time (timesyncd).
- **In the code:** `fstab` with labels, bind mounts and `nofail`, an `uninitialized` machine-id, lingering users, `LoadCredential=`, timers with `Persistent=` and `RandomizedDelaySec=`, `IOSchedulingClass=`, memory and processor settings, `Delegate=`, `systemctl` with `--global`, `--no-block`, `--failed` and `mask`.
- **Packages:** the hooks `DPkg::Pre-Invoke` (takes the snapshot; without it there is no undo) and `Post-Invoke`, `dpkg-query --admindir`, `apt-mark showmanual`, pins, `--force-confold`, and a readable `/var/lib/dpkg/status`.
- **Going back and forth:** an undo brings back the old manager, but not `/home`, `/var/log` and `/var/lib/bloodos`. What bsys writes there must let systemd start afterwards, and the other way round (untested). `/sbin/init` belongs to bsys's own package, which excludes `systemd-sysv`. If both are ever to be installed together, the link needs a `dpkg-divert`, and a test that reinstalls `systemd-sysv`.
- **Beside it:** rootless podman with a divided group and the user's D-Bus, `dbus-broker`, and T3 Code's own user unit, which updates and restarts itself.

Five behaviors to copy, each of which cost bloodos a bug:

1. Copy the system for "last good" when the health check begins, not when it turns healthy.
2. A network outage alone never leads back. If it was suspected and the old system has no network either, return to the new one.
3. The dead man's switch mounts the boot partition itself in emergency mode.
4. An undone file is not applied again until the repository changes it.
5. A fast-forward merge of a machine's own commit is unsigned, so it is refused.

## How to work on it

`check/vm-root.sh` gets a Debian, `build/build.sh` builds, and `check/vm-images.sh` makes two disk images: stock Debian, and one with the package from `build/deb.sh`. Run it again after each build. `check/vm.sh IMAGES bsys SCRIPT` runs a script in a machine, and `check/all.sh IMAGES` all machine checks.

Nobody who works here opens the source of systemd, dpkg or apt: bsys is written from manuals, Debian's policy and what the originals do. The kernel word `vmdebug` shows what a stuck start waits for.

# bsys: status

2026-12-23, first version. Everything here ran on a throwaway cloud machine and in VMs on it. bsys is on no real machine.

## What works

- A Debian 13 boots **without systemd's packages**: apt installs `bsys` in the place of `systemd` and `systemd-sysv`, and network, SSH, web server, cron, D-Bus, logins, the users' own services and T3 Code come up. What is left of systemd are a client library that three programs of Debian load, and udev's rules files.
- Units: services of all types, sockets, timers, targets, mounts, swap, devices, paths, scopes, slices, templates, drop-ins, presets, conditions, generators.
- **Every security setting that Debian's 2,320 packaged units ask for is applied**, but `LoadCredentialEncrypted`, which one unit wants and `SELinuxContext`, also one. A forbidden right that doesn't exist, as `CAP_SYS_BPF` in deepin-boot-maker, stops nothing: the service starts and the journal names it. A pattern such as mini-httpd's `CAP_MAC_*` forbids every right it matches, where systemd passes over it. A unit that asks for a protection bsys can't give does not start, says why, and names the switch for its own drop-in: `X-BsysUnprotected=yes`. With it a service also starts where the kernel refuses a protection, without that one and with all others. The same holds when the kernel refuses a call on the way: rights, users, groups, limits, mounts, namespaces and filters are in place, or the program doesn't start and the journal names the setting. Two exceptions: `KeyringMode=` on a kernel without keys and `SELinuxContext=`, which the journal names as not applied. [What each setting asks of the kernel](docs/kernel.md) On a kernel without BPF `PrivateDevices=` holds without it where it can, and says so in the journal. Together with `ProtectSystem=strict` the private `/dev` could be written to until January 1, 2027: no devices could be made there, only files.
- Users that exist only while a service runs, credentials, limits on memory, processors and processes, restarts with limits, watchdog, `sd_notify`, socket activation.
- Early in the boot: file system checks, `/etc/fstab`, consoles, SysV scripts, `tmpfiles.d`, `sysusers.d`, `sysctl.d`, `modules-load.d`, `binfmt.d`, the random seed.
- Logins with sessions, lingering users and locks against a shutdown, the host name, time and language, over D-Bus and with `loginctl`, `hostnamectl`, `timedatectl` and `localectl`.
- `systemctl` and `journalctl` for the common calls, including `--output=json` and `show --property`. The log takes what services print, syslog, the journal's own format and kernel messages, and passes it on to rsyslog.

## Checks

| Check | Result |
|---|---|
| `check/like_systemd.py`: 58 units started, run and stopped by systemd and by bsys | 997 to 999 of 1,000 answers the same, depending on the run. One is Ubuntu's extra `/snap/bin` in `PATH`. In some runs two more differ, for a service of `Type=forking` whose process is gone at once: bsys gives `ExecMainCode` 1, systemd 0 |
| the same, while bsys's manager is killed about 20 times | 997 to 999 of 1,000, the same ones |
| `check/archive_units.py --start`: Debian's 1,930 services start with their own settings and `/usr/bin/true` as their program | 1,917. 11 forbid `/usr/bin/true`, and two miss a folder in this test |
| `check/archive_units.py`: all 2,320 system units of Debian's archive read by both | 24,538 of 24,742 values the same on January 1, 2027. The program of December 23 gives 24,554 on the same archive. The 16 since then are on purpose: `systemd-udev-trigger` and `systemd-udev-load-credentials` are bsys's own work now, and `networking` and `ifupdown-pre` run bsys |
| `check/escape.py`: a program tries to break out in 135 ways, locked in by 75 units, under both, and under bsys once more without `bpf()` | nothing gets out of bsys that systemd stops, seen last on January 1, 2027. bsys stops 12 more. Until that day a service that may make device nodes could open one in `/run`, which bsys's own start disk mounted without `nodev` |
| Each call of a starting service that puts a protection in place fails once, with three errors, for 10 units that use all of them, January 1, 2027. Not in this repository yet | 1,624 starts. Either the program sees exactly what its unit asks for, or it doesn't start and the journal says why |
| The 1,930 services of Debian's packages, each with its own settings and `/usr/bin/true` as its program, January 1, 2027 | 1,926 get as far as their program, and for 11 of these `NoExecPaths=` forbids `/usr/bin/true`. Two stop under systemd as well, and two are mini-httpd and deepin-boot-maker, see above |
| `check/unsafe.sh`: the refusal, the switch against it, dynamic users, credentials | 19 of 19 |
| `check/like_setup.py`: all `sysusers.d` and `tmpfiles.d` files of the archive applied by both | 400 of 400 accounts and 503 of 508 files the same. The 5 are one link that differs only with `--root`. Each file of users alone: 72 of 73. `binkd.conf` wants a group that only its second file makes. Without that one systemd makes no user, and bsys makes both |
| `check/crash.py`: connections during 38 kills of the manager | 7,432 made, none refused, 6 cut, slowest answer 5 ms |
| `check/broken.sh`: order in a circle, nonsense units, manager and log killed, a memory hog, a processor hog, a jumping clock, a full disk | 21 of 21 |
| `check/power.sh`: power cut 2.4 to 5.6 s after the start, while services restart | came back 8 of 8 times |
| `check/packages.sh`: redis, memcached, at, postgresql-common, mariadb, haproxy installed, installed again and removed by apt | 48 of 48 |
| `check/without.sh`: process 1 of a container with its own control groups, without inotify, without /sys, control groups, inotify and named pipes, without signalfd and `rt_sigtimedwait`, without `clone3`, and without epoll, where it stops with one sentence. At rest a missing call keeps no processor busy. Without `/sys` the network part gets an address by hand and one from a DHCP server. Each prepares its next start | 71 of 71 |
| `check/asked.sh`: limits as systemd sets them, options that change what a command does, planned shutdowns, patterns, and an end of the machine while services wait for each other in a circle | 53 of 53. Until January 1, 2027 one in ten services that ended at once left nothing in the journal, because its pipe was gone before the log had opened it. Exit codes and the order of answers are those of the real `systemctl` in 41 cases. The limits are the same under systemd, but for one: 257 showed changed limits only later than right after a reload, 255 at once |
| `check/paths.sh`: path units, which systemd answers the same | 14 of 14. A path starts its unit after 9 to 20 ms, and nothing wakes the manager while it waits |
| `check/patterns.py`: random patterns, compared with Python | 4,499 of 4,500 the same. The last one is too much for Python |
| `check/tools.sh`: the small tools with their options, clock times, circles, and somebody who holds all connections | 26 of 26, and systemd answers the 22 that it can the same |
| `check/repair.sh`: a missing disk, one that may be missing, a broken one, `emergency` and `rescue` on the kernel's line, a restart from there, and a timer that goes on in emergency mode and brings the machine back | 10 of 10. A log line that wakes syslog doesn't end emergency mode |
| `check/watchdog.sh`: `RuntimeWatchdogSec=` and `RebootWatchdogSec=` with a watchdog of the machine | 3 of 3. It is fed, a manager that hangs leads to a restart, and a new manager goes on feeding it |
| `check/host.sh`: a system that is a file on another disk, as after a take-over | 6 of 6. The disk below is clean when the machine is off. Under Debian its journal is left open |
| `check/network.sh`: the same configurations through bsys and through Debian's `ifup` | 7 of 7 end the same. A server that answers only after 70 s is still heard |
| `check/devices.sh`: every device of one machine, by bsys and by systemd's udev with the same rules | 706 of 706 records and 428 of 428 nodes and links the same |
| `check/logins.sh`: su, SSH, sessions, a login without D-Bus, the user's services, lingering, bus activation, syslog | 26 of 26. 23 of them are as on stock Debian |

## Numbers

Medians, slowest in brackets, interleaved on the same machine.

**As process 1, beside systemd, dinit, runit, s6, OpenRC, busybox, rustysd and Horust:** [docs/numbers.md](docs/numbers.md) has all rows, also those that bsys loses.

A whole Debian 13 with its own start disk, devices, D-Bus, network, web server, SSH and T3 Code. 10 starts of each kind, in random order (`bench/boot.py`). "Later" is a machine that has started once before, "first" is the very first start of the image. The two rows with T3 Code are from an earlier version, and the others were measured without it:

| | bsys | systemd |
|---|---|---|
| Kernel start until SSH answers | **0.78 s** (0.90) | 2.87 s (3.52) |
| the same, very first start | **0.86 s** (1.05) | 2.97 s (3.54) |
| Kernel start until T3 Code answers, measured earlier | **2.16 s** (2.39) | 4.66 s (5.07) |
| the same, very first start, measured earlier | **3.06 s** (3.37) | 4.95 s (5.16) |
| Memory of everything each brings: process 1, log, devices, logins, addresses | **3.9 MB** (3.9) | 18.6 MB (18.7) |

Both start the same services of Debian, and both look at all devices. What differs:

- bsys uses its own start disk and network setup, systemd those of Debian (`initramfs-tools`, `ifupdown`, `dhclient`). With Debian's start disk and `ifup`, bsys took 1.70 s until SSH.
- From the second start on, bsys asks the disk early for what the last start read.
- Only systemd brings: sockets for SSH on other ways than the network (`systemd-ssh-generator`), for credentials, system extensions, `initctl` and the host name, a watch for passwords that somebody has to type, a mount of `binfmt_misc` only when it is used (bsys mounts it at once), and on the first start the linker's cache and the catalog of its journal.

In an earlier version, with Debian's start disk, one start of five took 3.6 s, and later 3 of 12, which ran side by side, a second more than the others. The cause is not known. In 128 later starts with bsys's own start disk and network the slowest took 1.34 s.

Search in 884 MB of log, 8 million lines, against journalctl 263 with its usual settings. Measured by an independent check, with the same answers from both. First with the files in memory, then from the disk:

| | bsys, warm | journalctl, warm | bsys, cold | journalctl, cold |
|---|---|---|---|---|
| a word | **0.17 s** | 10.1 s | **0.85 s** | 13.3 s |
| a word, in either size | **0.21 s** | 11.1 s | **1.7 s** | 22.2 s |
| a word within one service | **5 ms** | 18 ms | **40 ms** | 359 ms |
| all lines of a quiet service | **12 ms** | 32 ms | **41 ms** | 430 ms |
| all lines of a busy one, 400,000 | **0.88 s** | 2.2 s | **1.5 s** | 5.2 s |
| the last 10 lines | **4 ms** | 23 ms | **23 ms** | 378 ms |

An earlier version of this page had 67 ms against 78 s. That was journalctl 255, which is much slower than today's.

**Where others win:** runit, dinit, busybox and OpenRC are smaller on disk, and runit and busybox use less memory. BusyBox makes fewer start syscalls (2,207 vs 4,378), finishes 20 services sooner on a slow disk (75 vs 122 ms after the kernel), and answers SSH sooner on a first start with pre-generated keys (200 vs 287 ms). runit stops one service faster with 20 services (4.2 vs 5.5 ms), dinit restarts 200 services at once faster (155 vs 177 ms), and on 2-processor real-server runs dinit, runit, busybox and systemd take individual rows. BusyBox keeps no output and makes no control groups. dinit and runit start a crashed service again at once, while unit files ask for 100 ms.

**Not measured:** NixOS and a no-change sync (not built).

## What is missing

- **PAM** for services with `PAMName=`: only the user's folder is set. No other module runs, and the log says so when such a service starts.
- **Limits:** weights and speeds for single devices (`IODeviceWeight=`, `IODeviceLatencyTargetSec=`) and those that only count during the start (`Startup...=`) are named in the log, not applied.
- `systemctl` refuses what it can't do yet, such as `--firmware-setup`, `--message` and other job modes than `replace`. `shutdown` sends no messages to those who are logged in.
- `RestrictFileSystems`, `SocketBindAllow`, `RestrictNetworkInterfaces`, `RootImage`, encrypted credentials: refused.
- Parts of systemd that Debian ships in the same package and bsys has no answer for yet: `busctl`, `systemd-run`, `systemd-analyze`, networkd, sleep and hibernation, the EFI variables.
- Taking over a screen and devices for desktops (`TakeControl`, `TakeDevice`).
- **Devices:** the rules files are still those of Debian's package udev, as data. The database of hardware names (`*_FROM_DATABASE`), stable MAC addresses for virtual interfaces and alternative interface names are missing. Compared only on virtual machines so far, not on real hardware.
- **The start disk** (`bsys start-disk`) knows plain disks and partitions with ext4, xfs and btrfs. It looks at the disk itself before it writes anything, and with `--anyway` skips that. It refuses encrypted disks, LVM, RAID and network disks, for which Debian's stays. The package doesn't install it by itself, and it ran only on virtual machines.
- **Network:** only `/etc/network/interfaces`, and of it `loopback`, `dhcp`, `static` and `manual` for IPv4, `auto`, `static` and `manual` for IPv6. Everything else goes to `ifup`. networkd's files and netplan are not read. `ifdown` on an address that bsys got from a server still starts `dhclient`. When a card of the file isn't there once all devices have been looked at, the journal says at once which name is missing and which cards there are, and the start goes on. bsys looks for it for a minute more and sets it up if it comes. `networking.service` has failed then, as in Debian.
- systemd's client library is still loaded by three of Debian's own programs: `dbus-daemon`, `rsyslogd` and `agetty`.
- **The login module** (`pam_bsys.so`) does what a login needs: session, type, class, seat and the user's folder. It doesn't read the other settings of systemd's user records, such as limits for one user.
- Without control groups a stop reaches only a service's own process, not what that one started. Without named pipes what services print is not kept. bsys says both on the console when it starts.
- Automounts are skipped. Path units with a pattern in the name of a folder are looked at twice a second; all others wait for the kernel's word.
- `systemctl edit`.
- **Emergency mode** starts when a disk of `/etc/fstab` is missing or can't be repaired, and by `emergency` or `rescue` on the kernel's line. A timer with `IgnoreOnIsolate=yes` goes on in it. It has not run with bloodos itself yet.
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

Two things that this test needs. Both work in the checks here, neither has run with bloodos:

- **Emergency mode.** A missing disk in `/etc/fstab` has to lead there, and bloodos's dead man's switch has to run in it. Both work in `check/repair.sh`, with a timer like bloodos's own; the test with bloodos is still to come.
- **The old system's disk after a take-over** (`/run/bloodos/host`). The running system is a file on it, so it can't be unmounted. At the end bsys makes `/` read-only and then freezes the disk below, which closes its journal. `check/host.sh` does that with a disk like it; the test with bloodos is still to come.

What its image uses, by the list of its agent. "In the code" means only that bsys reads the setting; none of it has run with that image.

- **First, because a gap can leave a machine out of reach:** emergency mode when a local mount fails, with timers that go on in it (built, not tested with that image). `systemctl reboot` and `reboot --force` from there. `RuntimeWatchdogSec=` and `RebootWatchdogSec=` (built). A `/run` that comes from the start disk stays, and the disk at `/run/bloodos/host` stays until the end (tested with a disk like it).
- **From `system.conf.d` and `user.conf.d`** come the watchdog and the defaults for all units (`DefaultLimit...=`, `DefaultTasksMax=`, times, restarts, `DefaultEnvironment=`), checked beside systemd, and from `environment.d` the variables of a user's services. Other settings there are not read. bsys can't sleep, so `sleep.conf.d` has nothing to forbid.
- **Missing altogether:** `systemd-run`, and the parts for networkd's files, `networkctl`, `systemd-networkd-wait-online`, names (resolved) and time (timesyncd).
- **In the code:** `fstab` with labels, bind mounts, `nofail` and `x-systemd.device-timeout`, limits on slices, an `uninitialized` machine-id, lingering users, `LoadCredential=`, timers with `Persistent=` and `RandomizedDelaySec=`, `IOSchedulingClass=`, memory and processor settings, `Delegate=`, `systemctl` with `--global`, `--no-block`, `--failed` and `mask`.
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

`check/vm-root.sh` gets a Debian, `build/build.sh` builds, and `check/vm-images.sh` makes two disk images: stock Debian, and one with the package from `build/deb.sh`. Run it again after each build. `check/vm.sh IMAGES bsys SCRIPT` runs a script in a machine, and `check/all.sh IMAGES` all machine checks. `VM_KERNEL=bernel/out/bernel` before either runs the same on bernel. [What starts there](docs/kernel.md)

Nobody who works here opens the source of systemd, dpkg or apt: bsys is written from manuals, Debian's policy and what the originals do. The kernel word `vmdebug` shows what a stuck start waits for.

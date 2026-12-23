# bsys: status

2026-12-23, first version. Everything here ran on a throwaway cloud machine and in VMs on it. bsys is on no real machine.

## What works

- A Debian 13 boots with bsys as process 1, with network, SSH, web server, cron, D-Bus, logins, the users' own managers and T3 Code, and turns off cleanly.
- Units: services of all types, sockets, timers, targets, mounts, swap, devices, paths, scopes, slices, templates, drop-ins, presets, conditions, generators.
- For each service: limits on memory, processors and processes, users and capabilities, private `/tmp`, read-only and hidden folders, restarts with limits, watchdog, `sd_notify`, socket activation.
- `systemctl` and `journalctl` for the common calls, including `--output=json` and `show --property`.
- The log takes what services print, syslog, the journal's own format and kernel messages.

## Checks

| Check | Result |
|---|---|
| `check/like_systemd.py`: 58 units started, run and stopped by systemd and by bsys | 999 of 1,000 answers the same. The other one is Ubuntu's extra `/snap/bin` in `PATH` |
| the same, while bsys's manager is killed about 20 times | 999 of 1,000, in ten runs of ten |
| `check/like_systemd_files.py`: 385 unit files read by both | 4,777 of 4,958 values the same. Most of the rest is order that bsys works out only at the start |
| `check/crash.py`: connections during 36 kills of the manager | 15,012 made, none refused, 8 cut, slowest answer 18 ms |
| `check/broken.sh`: order in a circle, nonsense units, manager and log killed, a memory hog, a processor hog, a jumping clock, a full disk | 20 of 20 |
| `check/power.sh`: power cut 2.4 to 5.6 s after the start, while services restart | came back every time (8 of 8 with this version) |
| `check/packages.sh`: redis, memcached, at, postgresql-common, mariadb, haproxy installed, installed again and removed by apt | 48 of 48 |
| `check/logins.sh`: su, SSH, sessions, bus activation | 15 of 15, as on stock Debian |

## Numbers

Medians, slowest in brackets, interleaved on the same machine.

| | bsys | systemd | runit | s6 | dinit |
|---|---|---|---|---|---|
| Kernel start until T3 Code answers, 5 starts | **1.69 s** (1.82) | 2.99 s (3.05) | | | |
| Kernel start until SSH answers | **0.93 s** (1.02) | 2.09 s (2.19) | | | |
| Memory of the manager with its log, after the boot | **2.6 MB** | 14.0 MB | | | |
| 200 small services start, 7 rounds | 54 ms (82) | 230 ms (320) | 31 ms (34) | 33 ms (38) | **22 ms** (29) |
| 200 small services stop | 55 ms (64) | 532 ms (575) | 6 ms (11) | 25 ms (40) | **5 ms** (11) |
| Memory of the manager with 200 services | 2.8 MB | 47.5 MB | 18.8 MB | 24.4 MB | **1.1 MB** |

| Search in 884 MB of log, 5 times | bsys | journalctl | grep | rg |
|---|---|---|---|---|
| a word | **67 ms** (133) | 78 s (80) | 725 ms (1,104) | 98 ms (115) |
| a word, exact case | **70 ms** (112) | 79 s (84) | 430 ms (948) | 73 ms (84) |
| all lines of a quiet service | **2 ms** (2) | 7 ms (24) | 869 ms (883) | 64 ms (76) |
| the last 10 lines | 2 ms (3) | 6 ms (8) | **1 ms** (1) | **1 ms** (1) |

**Where others win:** dinit, runit and s6 start and stop 200 services faster, and dinit is smaller. They make no control group and keep no output for each service in this test. About 0.2 ms per service is the kernel making the group and the process. bsys's time also includes `systemd-run`, which gives it a group for the test.

**Not measured:** NixOS, a no-change sync (not built), and runit, s6 or dinit as process 1.

## What is missing

- **Security settings that are read but not applied:** `SystemCallFilter`, `RestrictAddressFamilies`, `MemoryDenyWriteExecute`, `ProtectKernel*`, `PrivateDevices`, `PrivateNetwork` and others. Services run, but less locked in than under systemd. `systemctl status` lists them for each unit. `DynamicUser` is accepted and has no effect yet, so such a service runs as root.
- **PAM** for services with `PAMName=`: only the user's folder is set.
- `journalctl -g` finds plain text, not patterns.
- Path units are looked at twice a second. Automounts are skipped. Limits on slices are not set.
- `isolate`, `set-environment`, `edit` and `systemctl --user` against systemd's user manager.
- Up to five seconds of log are lost in a power cut.

## What is hard

1. **Being a drop-in for logind, udev and networkd.** Debian's own programs still do this work. Desktops and `libsystemd` expect their exact D-Bus behavior.
2. **Packages.** dpkg's order of maintainer scripts, triggers, diversions and changed config files has to match exactly, also after a power cut in the middle.
3. **System call filters.** They need systemd's lists of call groups and a small compiler for the kernel's filter language.
4. **Process 1 in a young language.** It is small and takes no memory after the start, but nobody has reviewed the machine code of Blood's runtime in it.
5. **Starting faster than dinit** while making a control group for each service.

## Next

1. The security settings above and `DynamicUser`, because without them bsys is a step back in safety.
2. `tmpfiles`, `sysusers`, presets at the first boot, and mounts from `/etc/fstab` without systemd's generators.
3. Packages: read Debian's signed lists, install and remove `.deb` files, dpkg's database, then `apt` and `dpkg` calls. Compare with the real ones on every package with a service.
4. Snapshots, undo, sync and the way back after a bad boot, with bloodos's file formats and checks. See below.
5. Logins, devices, network setup, names and time without systemd's programs.
6. Service folders of OpenRC, runit, s6 and dinit, SysV scripts, crontabs and supervisord files.

## Before bsys takes over the `bloodos` command

The entry test is in btools's `os/BOUNDARY.md`: `os/check/check.sh`, `os/check/restore.sh` and `os/takeover/check/check.sh`, three times in a row, and a machine that ran the Python version keeps its drift, snapshots and last good system.

Two gaps in bsys that this test will hit, both untested:

- **Emergency mode.** A missing disk in `/etc/fstab` has to lead there, and bloodos's dead man's switch has to run in it. bsys only starts `emergency.target` beside everything else, and has no `isolate`.
- **The old system's disk after a take-over** (`/run/bloodos/host`). The running system is a file on it. At the end bsys makes only `/` read-only, not a disk below it that can't be unmounted.

Five behaviors to copy, each of which cost bloodos a bug:

1. Copy the system for "last good" when the health check begins, not when it turns healthy.
2. A network outage alone never leads back. If it was suspected and the old system has no network either, return to the new one.
3. The dead man's switch mounts the boot partition itself in emergency mode.
4. An undone file is not applied again until the repository changes it.
5. A fast-forward merge of a machine's own commit is unsigned, so it is refused.

## How to work on it

`check/vm-root.sh` gets a Debian, `check/vm-images.sh` makes the two disk images, `build/build.sh` builds, and `check/vm-images.sh` again puts the new build into the image. `check/vm.sh IMAGES bsys SCRIPT` runs a script in a machine. The kernel word `vmdebug` shows what a stuck start waits for.

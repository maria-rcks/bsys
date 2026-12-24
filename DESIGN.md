# bsys: design

One program in Blood that is process 1 and the only manager of a Linux machine that agents use. It replaces systemd, and later apt, dpkg and the sync and undo of a machine. A machine can switch without rewriting anything: bsys reads systemd's unit files and answers `systemctl` and `journalctl`.

## The parts

| Process | Memory | Does | When it dies |
|---|---|---|---|
| `init`, process 1 | 0.2 MB | collects ended processes, starts the manager again | the machine ends, so it does nothing else: no files, no requests, no memory taken after the start |
| `bsys manager` | 1.3 MB | units, jobs, sockets, timers, control groups, requests | another one goes on where it stopped |
| `bsys log` | 0.6 MB | turns what services, programs and the kernel say into files | is started again; services keep writing |
| `bsys bus` | 0.4 MB | answers systemd's D-Bus calls by asking the manager | is started again |
| `bsys keep` | 0.2 MB | holds copies of the listening sockets | is started again |
| `bsys-dev` | 3 MB | devices: rules, names, links, modules | is started again, and doesn't look at everything once more |
| `bsys-net` | 0.6 MB | network from `/etc/network/interfaces`, addresses that a server lends | addresses stay until their time is over; `systemctl restart networking` |

`systemctl` and `journalctl` are links to the same program.

## How a crash of the manager stays unnoticed

- **Services are children of process 1, not of the manager.** The manager starts them with `CLONE_PARENT`. Process 1 passes on who ended through a pipe that it holds itself, so no news is lost while the manager is away.
- **State is written down** after each round of events, one small record for each unit, in memory. A new manager reads it and goes on in the middle of a start or stop.
- **Listening sockets** stay open in `keep`. The new manager takes them back, so no connection is refused. One that was accepted in the very moment of the crash is cut.
- **Output goes into a named pipe** for each service, opened for reading and writing by the service. Writing never fails while the log is away. Once the pipe is full, it waits. `/dev/stdout` works, which it doesn't under systemd.

A Blood program ends when an index is out of range. Here that ends one part for a moment, not the machine.

## Choices

- **An option is followed or refused.** `systemctl` and the small tools never take a word that they then ignore. Before one is refused, look at what Debian's own scripts use: refusing `--preset-mode=enable-only` once left every new package switched off. What a unit file asks for and bsys doesn't do is in the log when the unit starts.
- **Patterns** for `journalctl -g` are read by 400 lines of our own (`src/pattern.blood`), which only answer whether a line matches. Blood's package for them would have made the program 340 KB larger.
- **What the kernel lacks is said once**, on the console and in the log, and bsys goes on: without `/sys`, control groups, inotify, signalfd, `rt_sigtimedwait` or named pipes. Where `clone3` is refused, `clone` makes the process, and it moves into its group by itself before anything else runs. Only epoll it can't do without: then process 1 says so and starts nothing. No call that waits is repeated without a pause after an error. Without pipes the manager's own words reach the log through the journal's socket, and warnings go to the console too, one line for each unit in ten minutes.
- **The log is plain text**, one line for each record, with a small index that tells which services and times are in each 256 KB. A search skips what can't match and uses all processors. `grep` works too, when nothing else does.
- **Control groups for each unit**, as in systemd, because limits on memory and processors are the point on a machine for agents. dinit, runit, s6 and busybox don't make them unless told to, which saves them about 0.1 ms for each service.
- **Timeouts and timers use the clock that nobody can set.** Only `OnCalendar=` looks at the date.
- **What is missing is said.** Security settings that bsys reads but does not apply are listed by `systemctl status`.
- **What bsys doesn't know it gives back.** `/etc/network/interfaces` with bridges, VLANs, wireless or anything else that isn't in our reader goes to Debian's `ifup` as a whole, and the start disk refuses disks that it can't open. A wrong guess here would lock somebody out of their machine.
- **No program of systemd in the end.** What is still borrowed is replaced one by one. The order is in [STATUS.md](STATUS.md).
- **A start waits for nothing that nobody needs.** What takes long and is rarely used runs beside the others, and what can happen after the start does. The next start gets a list of the files that this one read, and asks the disk for them at once. Unit files lie in one file for it, and count only while the real ones are unchanged.

## The start disk

`bsys start-disk FILE` writes the few files that the kernel needs before it reaches the real root folder: this program, the drivers for disks, and the microcode if Debian has it. No shell and no scripts. As `/init` it loads the drivers that fit the hardware, each in a process of its own, takes the root folder as soon as its disk is there, and becomes the real process 1. It doesn't check file systems and doesn't open anything encrypted: then it refuses to be made. If there is no root folder, it says which disks it sees and starts the machine again.

## Budget

The build measures these and fails when one is over ([build/budget.sh](build/budget.sh)). A change that needs more raises the number here in the same commit, and says why. Memory is that of all parts together, 3 s after the start of 20 services. "Its own" leaves out the program's code, which the kernel can drop and read again.

| What | At most |
|---|---|
| the program | 2550 KB |
| the module for PAM | 120 KB |
| process 1 on disk | 75 KB |
| memory of its own | 500 KB |
| memory with its code | 2500 KB |

Memory with its code depends on the kernel and the file system below: they map up to 64 KB around each page that is needed. The same program took 1,914 and 1,958 KB on two machines, and an earlier one 2,200 and 2,343. That is why this limit has more room than the others. When it grows, `build/order.sh` is the first thing to run: after new code for limits it brought 2,395 KB back to 1,958.

The program was 3100 KB before it took the place of udev's daemon and `udevadm` (0.6 MB, and a library of 4.5 MB that systemd's programs share). The start disk took 80 KB and the network 120 KB. The network takes the place of `dhclient` (2.8 MB). At 3700 KB, `build/small.py` began to ask the compiler for small code wherever no long text goes through, and the limit went from 3750 to 2750 KB. Limits, patterns, emergency mode with `isolate`, the machine's buttons and the lists of known options took it to 2757 KB, and the limit to 2800. Then the linker began to move what many functions have in common into one place, and the parts of Blood's runtime that only its developers turn on were left out: 2493 KB, and a limit of 2550.

The module for PAM is a library of its own, because `sshd` and `su` load it. It asks `bsys bus` for a session over `/run/bsys/login`. The manager holds that door until D-Bus is up or the first one logs in, and starts `bsys bus` then. A login therefore needs neither D-Bus nor a library of systemd.

## The boundary to bloodos

`BOUNDARY.md` in the bos repository holds the shared formats and the entry test. Neither side changes one without a word to the other.

- **bloodos keeps** the image, the disk layout and first start, the boot menu with its counter, taking over running machines, secrets, and backups with restore.
- **bsys takes** services, logs, logins, network setup, time, temporary files and packages first. The `bloodos` command follows: snapshots, undo, the last good system, the health check, sync, drift, offer, signatures, which machine goes first, and status. For secrets and backups it calls bloodos's programs.

A stock Debian with bsys must first pass every check in `check/` and bloodos's own. It is not ready for a real machine.

## Packages, the plan

bsys will read Debian's signed lists and `.deb` files itself, run their maintainer scripts, and keep `/var/lib/dpkg` as dpkg keeps it, so that other tools still understand the machine. A snapshot comes before each change. `apt` and `dpkg` become names of bsys, as `systemctl` is now. The part that unpacks and records is separate from the part that knows Debian's format, which leaves room for apk, rpm, pacman and Nix.

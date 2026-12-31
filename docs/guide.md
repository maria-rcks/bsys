# bsys in detail

One program that starts, supervises and logs everything on a Linux machine.

Written in [Blood](https://blood-lang.org), an experiment in building a Linux system from the bottom up. Early work: do not rely on it.

Today it boots a Debian 13 without systemd's packages, reads systemd's unit files, and answers `systemctl`, `journalctl` and the D-Bus calls that logins need. It also looks after devices, with the rules files of Debian's udev package, the network and logins. Three of Debian's programs still load systemd's client library. [DESIGN.md](../DESIGN.md) says how it works, [STATUS.md](../STATUS.md) what is done, measured and missing.

## Beside other init systems

Fastest or smallest in 42 of 86 tests, tied in 31, behind in 13. bsys is behind in memory and size on disk, on a slow disk BusyBox finishes 20 services sooner and makes fewer start syscalls, dinit restarts 200 services at once sooner, runit stops one service faster, and competitors take individual 2-CPU and first-start rows. BusyBox makes no control groups and keeps no output of services. [All tests, and how they were measured](numbers.md); [the whole Debian](../STATUS.md#numbers).

## Folders

| Folder | Contents |
|---|---|
| `init/` | process 1 |
| `src/` | everything else |
| `pam/` | the login module |
| `build/` | `build/build.sh` makes everything in `out/`. Needs Blood 0.0.28, clang, lld, musl-dev and libpam0g-dev |
| `check/` | comparisons with systemd, and machines that are broken on purpose |
| `bench/` | the measurements |

## Checking failed units

With no unit name, `systemctl is-failed` prints the manager state and exits with 0 only for `degraded`. For example, it prints `running` and exits with 1 when the system is running normally. In maintenance mode the answer is `maintenance` and 1 even if a unit failed. Use `--quiet` to keep just the exit status.

With unit names, the command prints each unit's state and exits with 0 if any of them failed. `systemctl is-active` still requires a unit name or pattern.

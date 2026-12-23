<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bsys" height="56">
</picture>

One program that starts, supervises and logs everything on a Linux machine.

Written in [Blood](https://blood-lang.org), an experiment in building a Linux system from the bottom up. Early work: do not rely on it.

Today it boots a Debian 13 without systemd's packages, reads systemd's unit files, and answers `systemctl`, `journalctl` and the D-Bus calls that logins need. It also looks after devices, with the rules files of Debian's udev package, the network and logins. Three of Debian's programs still load systemd's client library. [DESIGN.md](DESIGN.md) says how it works, [STATUS.md](STATUS.md) what is done, measured and missing.

## Beside other init systems

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="Start until SSH answers: BusyBox 461 ms, bsys 484 ms, dinit 621 ms, s6 661 ms, runit 670 ms, rustysd 976 ms, Horust 1.0 s, systemd 1.6 s, OpenRC 1.6 s. The same in a whole Debian 13: bsys 830 ms, systemd 2.9 s. Turn the machine off: bsys 121 ms, systemd 320 ms, rustysd 970 ms, OpenRC 1.0 s, dinit 1.1 s, runit 1.5 s, BusyBox 2.1 s, s6 3.1 s, Horust 4.6 s. Last of 200 services, after the kernel: BusyBox 112 ms, bsys 134 ms, dinit 194 ms, runit 333 ms, Horust 520 ms, s6 1.1 s, systemd 1.8 s, OpenRC 2.2 s, rustysd 5.2 s. Memory with 20 services: runit 897 KB, BusyBox 1.5 MB, bsys 2.1 MB, s6 2.3 MB, dinit 2.8 MB, rustysd 4.1 MB, Horust 5.0 MB, OpenRC 5.2 MB, systemd 15 MB. Size on disk: runit 330 KB, dinit 480 KB, BusyBox 2.4 MB, OpenRC 2.5 MB, rustysd 2.9 MB, bsys 2.9 MB, Horust 5.5 MB, s6 5.7 MB, systemd 12 MB." width="760">
</picture>

Fastest or smallest in 34 of 81 tests, tied in 26, behind in 21. bsys is behind in memory and size on disk, and dinit is ahead when 200 services start, stop or restart at once. On the very first start dinit has SSH up sooner, and in some starts BusyBox has its last service up sooner. BusyBox makes no control groups and keeps no output of services. [All tests, and how they were measured](docs/numbers.md); [the whole Debian](STATUS.md#numbers).

## Folders

| Folder | Contents |
|---|---|
| `init/` | process 1 |
| `src/` | everything else |
| `pam/` | the login module |
| `build/` | `build/build.sh` makes everything in `out/`. Needs Blood 0.0.20, clang, lld, musl-dev and libpam0g-dev |
| `check/` | comparisons with systemd, and machines that are broken on purpose |
| `bench/` | the measurements |

## License

[MIT](LICENSE), except for one table of system call groups that comes from systemd under the LGPL: see [THIRD-PARTY.md](THIRD-PARTY.md).

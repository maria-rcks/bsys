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
  <img src="docs/numbers-light.svg" alt="Start until SSH answers: bsys 370 ms, BusyBox 399 ms, dinit 407 ms, runit 466 ms, s6 541 ms, systemd 1.3 s, OpenRC 1.5 s. The same in a whole Debian 13: bsys 880 ms, systemd 3.0 s. Turn the machine off: bsys 114 ms, systemd 280 ms, OpenRC 922 ms, dinit 1.1 s, runit 1.5 s, BusyBox 2.1 s, s6 3.1 s. Last of 200 services, after the kernel: BusyBox 72 ms, bsys 83 ms, dinit 108 ms, runit 222 ms, s6 739 ms, systemd 1.4 s, OpenRC 1.7 s. Memory with 20 services: runit 901 KB, BusyBox 1.5 MB, bsys 2.3 MB, s6 2.3 MB, dinit 2.8 MB, OpenRC 5.2 MB, systemd 15 MB. Size on disk: runit 330 KB, dinit 480 KB, BusyBox 2.4 MB, OpenRC 2.5 MB, bsys 2.7 MB, s6 5.7 MB, systemd 12 MB." width="760">
</picture>

Fastest or smallest in 26 of 63 tests, tied in 15, behind in 22. bsys is behind in memory and size on disk, and when it starts or stops 200 services. BusyBox makes no control groups and keeps no output of services. [All tests, and how they were measured](docs/inits.md); [the whole Debian](STATUS.md#numbers).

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

[MIT](LICENSE)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bsys" height="56">
</picture>

One program that starts, supervises and logs everything on a Linux machine, written in [Blood](https://blood-lang.org). It reads systemd's unit files and answers `systemctl` and `journalctl`.

Early work: do not rely on it. It boots a Debian 13 without systemd's packages in a virtual machine.

## How much faster

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="Start until SSH answers: bsys 559 ms, dinit 621 ms, runit 647 ms, BusyBox 670 ms, s6 852 ms, Horust 1.2 s, rustysd 1.3 s, OpenRC 1.6 s, systemd 1.7 s. The same in a whole Debian 13: bsys 830 ms, systemd 2.9 s. Turn the machine off: bsys 135 ms, systemd 361 ms, OpenRC 1.1 s, dinit 1.1 s, rustysd 1.2 s, runit 1.5 s, BusyBox 2.1 s, s6 3.2 s, Horust 4.6 s. Last of 200 services, after the kernel: bsys 140 ms, BusyBox 140 ms, dinit 198 ms, runit 328 ms, Horust 724 ms, s6 1.0 s, systemd 1.7 s, OpenRC 2.2 s, rustysd 5.3 s. Memory with 20 services: runit 893 KB, BusyBox 1.5 MB, bsys 2.1 MB, s6 2.3 MB, dinit 2.8 MB, rustysd 4.1 MB, Horust 5.0 MB, OpenRC 5.2 MB, systemd 15 MB. Size on disk: runit 330 KB, dinit 480 KB, BusyBox 2.4 MB, OpenRC 2.5 MB, bsys 2.6 MB, rustysd 2.9 MB, Horust 5.5 MB, s6 5.7 MB, systemd 12 MB." width="760">
</picture>

Fastest or smallest in 31 of 81 tests, tied in 35, behind in 15. It is behind in memory and size on disk, and busybox has the last service up sooner on the very first start and on a slow disk. The whole Debian was measured earlier. [All numbers](docs/numbers.md)

## Build

```sh
build/build.sh        # needs Blood 0.0.22, clang, lld, musl-dev and libpam0g-dev; makes out/
```

[In detail](docs/guide.md) · [How it works](DESIGN.md) · [What works](STATUS.md)

## License

[MIT](LICENSE), except for one table of system call groups that comes from systemd under the LGPL: see [THIRD-PARTY.md](THIRD-PARTY.md).

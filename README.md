<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bsys" height="56">
</picture>

One program that starts, supervises and logs everything on a Linux machine, written in [Blood](https://blood-lang.org). It reads systemd's unit files and answers `systemctl` and `journalctl`.

Early work: do not rely on it. It boots a Debian 13 without systemd's packages in a virtual machine.

## How it compares

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="Start until SSH answers: bsys 410 ms, BusyBox 444 ms, dinit 462 ms, runit 483 ms, s6 539 ms, Horust 851 ms, rustysd 1.0 s, systemd 1.4 s, OpenRC 1.6 s. The same in a whole Debian 13: bsys 780 ms, systemd 2.9 s. Whole Debian 13 memory: bsys 3.9 MB, systemd 19 MB. Search 884 MB of log, warm: bsys 170 ms, journalctl 10 s. Turn the machine off: bsys 98 ms, systemd 309 ms, rustysd 723 ms, OpenRC 943 ms, dinit 1.1 s, runit 1.1 s, BusyBox 2.1 s, s6 3.1 s, Horust 4.6 s. Last of 200 services, after the kernel: bsys 105 ms, BusyBox 105 ms, dinit 152 ms, runit 287 ms, Horust 521 ms, s6 827 ms, systemd 1.6 s, OpenRC 2.0 s, rustysd 4.7 s. Memory with 20 services: runit 897 KB, BusyBox 1.5 MB, bsys 2.1 MB, s6 2.3 MB, dinit 2.8 MB, rustysd 4.1 MB, Horust 5.0 MB, OpenRC 5.2 MB, systemd 15 MB. Size on disk: runit 330 KB, dinit 480 KB, BusyBox 2.4 MB, OpenRC 2.5 MB, bsys 2.6 MB, rustysd 2.9 MB, Horust 5.5 MB, s6 5.7 MB, systemd 12 MB. Last of 20 services on a slow disk: BusyBox 75 ms, bsys 122 ms, dinit 261 ms, runit 392 ms, Horust 792 ms, rustysd 793 ms, OpenRC 857 ms, s6 863 ms, systemd 1.5 s. Restart 200 services at once: dinit 155 ms, bsys 177 ms, s6 820 ms, runit 1.0 s, systemd 1.5 s, OpenRC 4.2 s." width="760">
</picture>

Fastest or smallest in 42 of 86 tests, tied in 31, behind in 13. It is behind in memory and size on disk, on a slow disk BusyBox finishes 20 services sooner and makes fewer start syscalls, dinit restarts 200 services at once sooner, runit stops one service faster, and competitors take individual 2-CPU and first-start rows.

Measured across nine init systems in a 4-vCPU, 2 GB Debian 13 KVM VM (medians of 7–15 interleaved rounds; whole Debian 13 medians of 10 rounds; BusyBox creates no control groups and keeps no service logs). [All numbers and methodology](docs/numbers.md) · [Whole Debian 13 and log search](STATUS.md#numbers)

## Build

```sh
build/build.sh        # needs Blood 0.0.22, clang, lld, musl-dev and libpam0g-dev; makes out/
```

[In detail](docs/guide.md) · [How it works](DESIGN.md) · [What works](STATUS.md)

## License

[MIT](LICENSE), except for one table of system call groups that comes from systemd under the LGPL: see [THIRD-PARTY.md](THIRD-PARTY.md).

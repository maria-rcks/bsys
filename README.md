<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bsys" height="56">
</picture>

One program that starts, supervises, installs, syncs and undoes everything on a machine.

Written in [Blood](https://blood-lang.org), an experiment in building a Linux system from the bottom up. Early work: do not rely on it.

Today it boots a Debian 13 as process 1, reads systemd's unit files, and answers `systemctl`, `journalctl` and the D-Bus calls that logins need. Packages, sync and undo are not built yet. [DESIGN.md](DESIGN.md) says how it works, [STATUS.md](STATUS.md) what is done, measured and missing.

## Against systemd

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="Boot until SSH answers: 0.93 s, systemd 2.09. Memory after the boot: 2.6 MB, systemd 14. Memory with 200 services: 2.8 MB, systemd 47.5. Start 200 services: 54 ms, systemd 230. Stop 200 services: 55 ms, systemd 532. Find a word in 884 MB of log: 0.07 s, journalctl 78." width="760">
</picture>

Medians on the same machine. dinit, runit and s6 start and stop services faster than bsys, but they keep no control group and no log for each one in this test. bsys also doesn't do everything systemd does yet. [All numbers, and what is missing](STATUS.md#numbers).

## Folders

| Folder | Contents |
|---|---|
| `init/` | process 1 |
| `src/` | everything else |
| `build/` | `build/build.sh` makes both programs in `out/`. Needs Blood 0.0.19, clang, lld and musl-dev |
| `check/` | comparisons with systemd, and machines that are broken on purpose |
| `bench/` | the measurements |

## License

[MIT](LICENSE)

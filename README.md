<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bsys" height="56">
</picture>

One program that starts, supervises, installs, syncs and undoes everything on a machine.

Written in [Blood](https://blood-lang.org), an experiment in building a Linux system from the bottom up. Early work: do not rely on it.

Today it boots a Debian 13 as process 1, reads systemd's unit files, and answers `systemctl`, `journalctl` and the D-Bus calls that logins need. Packages, sync and undo are not built yet. [DESIGN.md](DESIGN.md) says how it works, [STATUS.md](STATUS.md) what is done, measured and missing.

| Folder | Contents |
|---|---|
| `init/` | process 1 |
| `src/` | everything else |
| `build/` | `build/build.sh` makes both programs in `out/`. Needs Blood 0.0.19, clang, lld and musl-dev |
| `check/` | comparisons with systemd, and machines that are broken on purpose |
| `bench/` | the measurements |

## License

[MIT](LICENSE)

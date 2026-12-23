# What isn't ours

bsys is under the [MIT license](LICENSE), except for one table, and it is built from parts of others.

| Part | Where it comes from | License |
|---|---|---|
| The groups of system calls in `src/calls.blood`, the lines after "a group and what is in it" (`@system-service` and the like) | systemd: what its program `systemd-analyze syscall-filter` prints on Debian 13. `build/calls.py` turns that into the table | [LGPL-2.1-or-later](licenses/LGPL-2.1.txt) |
| The numbers of system calls in the same file | the Linux kernel's headers for programs | GPL-2.0 with the Linux syscall note |
| Blood's runtime and its package `xz`, linked into the programs | [Blood](https://github.com/anomalyco/blood) | MIT |
| musl, linked into `bsys` and `init` | [musl](https://musl.libc.org) | MIT |

The table of groups is meant to be replaced by one of our own, written from the kernel's documents and the manual page by somebody who hasn't seen systemd's lists.

Nobody who works on bsys opens the source of systemd, dpkg, apt or ifupdown. It is written from manuals, Debian's policy, the kernel's documents, RFCs, and what the originals do when they run. The rules files of Debian's package udev stay where that package puts them; bsys reads them and brings none.

# Hill climb

Every step: which row, where the time went, what changed, what it won. Things that were tried and undone stay in the list, so that nobody tries them again. All rows and how they are measured: `bench/inits.py`.

"After the kernel" is the time from the start of process 1 until the last service said that it runs. The machine has 4 processors, 2 GB and a virtual disk. 20 services and an SSH server, each kept in its own control group with its own output.

## Starting point

Median of 3 boots, ms from the kernel's start, before any change:

| Row | bsys | systemd 263 | dinit 0.23.0 | runit 2.3.1 | s6-rc 0.8.0.2 | OpenRC 0.64.4 | busybox 1.38.0 |
|---|---|---|---|---|---|---|---|
| last of 20 services | 448 | 1291 | 371 | 424 | 421 | 770 | **357** |
| last of 200 services | 536 | 1647 | 417 | 552 | 946 | 1753 | **341** |
| SSH, no other service | 457 | 1241 | 438 | 447 | 456 | 1584 | **371** |
| turned off, 20 services | **126** | 309 | 1098 | 1097 | 3105 | 870 | 2090 |

## Steps

| Row | What was found | Change | After the kernel, ms |
|---|---|---|---|
| last of 20 | the mount of `/sys/fs/bpf` makes the kernel start `modprobe`, and everything waited 11 ms for it | it is a unit of its own that runs beside the others | together with the next two: about 130 to 45 |
| last of 20 | moving all processes, even the kernel's own, into `init.scope` made the kernel wait 17 ms for all processors | process 1 moves once the start is over | |
| last of 20 | the root became writable through a new program that started `mount`, 30 ms | the kernel is asked directly, in the process made for it | |

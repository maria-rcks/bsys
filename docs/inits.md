# bsys beside six other init systems

Each one is process 1 of the same virtual machine and starts the same services: an SSH server, and none, 20 or 200 small programs that say when they run. Lost rows stay in the tables. Bold is the best, and whatever lies within the spread of the best.

| | Version | Control group for each service | Keeps the output of each service |
|---|---|---|---|
| bsys | of the day | yes | yes, in one log that can be searched |
| systemd | 263 | yes | yes, in one log that can be searched |
| dinit | 0.23.0 | no | a file for each service |
| runit | 2.3.1 | no | `svlogd` for each service |
| s6, s6-rc, s6-linux-init | 2.15.1.1, 0.8.0.2, 1.2.0.2 | no | `s6-log` for each service |
| OpenRC | 0.64.4 | yes | a file for each service |
| busybox init | 1.38.0 | no | no |

## How it is measured

- `bench/vm/first.c` starts the machine, mounts the disk and leaves a witness behind. It is the same for all. The witness hears from each service with the kernel's clock, asks the SSH server until it answers, and measures the rest from outside.
- All do the same before the first service: `/dev/pts`, `/dev/shm`, control groups, a writable root folder, a name, the loopback network. systemd and bsys read the same unit files. The others use what their manuals show, built from source with their usual settings. OpenRC starts services in parallel.
- 4 processors, 2 GB of memory, Debian 13's cloud kernel 6.12, a virtual disk without a cache of its own. Each number is the median of 3 rounds in which all take turns. Nobody has started from a warm cache.
- The kernel's own start takes 300 to 400 ms and varies by up to 100 ms between boots, so "after the kernel" is the better one to compare.
- A start disk, udev, D-Bus and logins are left out here, because dinit, runit, s6 and busybox don't bring them. Debian with all of it is compared with systemd in [STATUS.md](../STATUS.md#numbers).

## What to keep in mind

- **busybox does less.** It has no control groups, keeps no output, and can't stop or start a single service.
- **Waiting is a choice.** After a crash bsys and systemd wait 100 ms before they start a service again, because unit files say so by default, so this test isn't counted as won or lost. dinit and runit don't. s6 and busybox wait a second. At the end of a machine s6 waits 3 s, busybox 2 s, dinit and runit 1 s for processes that may be left. bsys waits until none is left.
- **bsys learns.** From the second start on it asks the disk early for what the last start read. The very first start does without that.
- The size on disk is today's. All other numbers are from the version before it, whose program was 1,060 KB larger and needed 600 KB more memory in a whole Debian.
- **The rows with a hanging service** are from before a fix that brought SSH there from 166 to about 60 ms after the kernel ([climb.md](climb.md)).
- "never" means that the machine was still on after 90 s.

## Results

| Until SSH answers, ms from the kernel's start | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| SSH and nothing else | 420 | 1291 | 427 | 453 | 485 | 1585 | **403** |
| 20 services | **370** | 1348 | 407 | 466 | 541 | 1532 | 399 |
| 200 services | **398** | 1802 | 491 | 611 | 794 | 2162 | 454 |
| 20 services, output not kept | **385** | 1350 | 470 | 435 | 430 | 1587 | 420 |
| 200 services, output not kept | **426** | 1770 | **463** | 479 | 639 | 2094 | **449** |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **837** | 2184 | 963 | 1124 | 1557 | 1871 | 888 |
| 20 services, 1 processor | **437** | 1474 | 501 | 525 | 619 | 1306 | **476** |
| 20 services, 2 processors | **421** | 1362 | **417** | 533 | 517 | 1483 | **437** |
| 20 services, 16 processors | **506** | 1722 | **598** | **658** | **723** | 1688 | **566** |
| 20 services, 512 MB of memory | **385** | 1332 | **431** | **504** | 527 | 1595 | **403** |
| 20 services, very first start | **629** | 1583 | **564** | **670** | 768 | 1713 | **558** |
| 20 services, after a power cut | **401** | 1359 | **406** | **424** | 488 | 1598 | **416** |
| 20 services and one that hangs in its start | 486 | 1363 | **430** | **435** | 524 | 1711 | **430** |

| Until SSH answers, ms after the kernel | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| SSH and nothing else | 83 | 970 | 85 | 107 | 127 | 1239 | **80** |
| 20 services | **59** | 1022 | 84 | 107 | 183 | 1223 | 73 |
| 200 services | **74** | 1476 | 149 | 250 | 456 | 1788 | 113 |
| 20 services, output not kept | **71** | 1022 | 106 | 111 | 131 | 1256 | 105 |
| 200 services, output not kept | **86** | 1464 | 131 | 177 | 248 | 1758 | 119 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **510** | 1859 | 649 | 790 | 1215 | 1543 | 569 |
| 20 services, 1 processor | **93** | 1132 | 137 | 181 | 260 | 921 | 114 |
| 20 services, 2 processors | **71** | 1026 | **90** | 158 | 188 | 1177 | **103** |
| 20 services, 16 processors | **94** | 1122 | 136 | 150 | 211 | 1277 | 135 |
| 20 services, 512 MB of memory | **56** | 996 | 100 | 149 | 174 | 1235 | 81 |
| 20 services, very first start | 327 | 1270 | **219** | 340 | 390 | 1368 | **237** |
| 20 services, after a power cut | **60** | 1010 | 80 | 118 | 147 | 1227 | 101 |
| 20 services and one that hangs in its start | 144 | 1036 | **98** | 115 | 162 | 1385 | **85** |

| Until the last service runs, ms from the kernel's start | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| 20 services | **352** | 1260 | 371 | 431 | 513 | 753 | 361 |
| 200 services | **408** | 1748 | 450 | 581 | 1078 | 2095 | **409** |
| 20 services, output not kept | **367** | 1301 | 423 | 401 | 404 | 782 | **372** |
| 200 services, output not kept | 466 | 1722 | **417** | 451 | 712 | 2018 | **403** |
| 20 services, slow disk (25 MB/s, 400 requests/s) | 468 | 1782 | 557 | 717 | 1171 | 1123 | **368** |
| 20 services, 1 processor | **391** | 1425 | 449 | 469 | 633 | 1204 | **405** |
| 20 services, 2 processors | **398** | 1314 | **379** | 470 | 532 | 859 | **393** |
| 20 services, 16 processors | **484** | 1656 | **536** | **582** | **681** | 843 | **495** |
| 20 services, 512 MB of memory | **367** | 1286 | **372** | 461 | 513 | 789 | **360** |
| 20 services, very first start | **379** | 1312 | 422 | **391** | 543 | 905 | **365** |
| 20 services, after a power cut | **384** | 1322 | **370** | **392** | 466 | 843 | **368** |
| 20 services and one that hangs in its start | 408 | 1326 | **383** | **388** | 515 | 915 | **383** |

| Until the last service runs, ms after the kernel | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| 20 services | **42** | 943 | **49** | 72 | 156 | 424 | **36** |
| 200 services | 83 | 1423 | 108 | 222 | 739 | 1707 | **72** |
| 20 services, output not kept | **53** | 968 | 59 | 70 | 99 | 443 | 57 |
| 200 services, output not kept | 92 | 1416 | 95 | 149 | 309 | 1691 | **76** |
| 20 services, slow disk (25 MB/s, 400 requests/s) | 140 | 1442 | 243 | 382 | 840 | 777 | **54** |
| 20 services, 1 processor | 51 | 1083 | 84 | 130 | 275 | 818 | **45** |
| 20 services, 2 processors | **48** | 981 | **53** | 98 | 188 | 502 | **59** |
| 20 services, 16 processors | **72** | 1073 | 78 | 75 | 176 | 420 | 84 |
| 20 services, 512 MB of memory | **38** | 950 | **52** | 90 | 159 | 437 | **37** |
| 20 services, very first start | 57 | 1010 | 61 | 73 | 165 | 581 | **44** |
| 20 services, after a power cut | **43** | 974 | **46** | 75 | 133 | 480 | **38** |
| 20 services and one that hangs in its start | 67 | 982 | 54 | 70 | 153 | 589 | **43** |

| Until the machine is off, ms | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| SSH and nothing else | **108** | 279 | 1081 | 1499 | 3096 | 796 | 2084 |
| 20 services | **114** | 280 | 1092 | 1496 | 3097 | 922 | 2072 |
| 200 services | **134** | 652 | 1086 | 1256 | 3322 | 2719 | 2093 |
| 20 services, output not kept | **122** | 322 | 1082 | 1104 | 3102 | 926 | 2078 |
| 200 services, output not kept | **132** | 504 | 1079 | 1392 | 3201 | 2665 | 2090 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **132** | 510 | 1095 | 1505 | 3136 | 963 | 2075 |
| 20 services, 1 processor | **96** | 232 | 1081 | 1108 | 3140 | 1446 | 2062 |
| 20 services, 2 processors | **107** | 280 | 1078 | 515 | 3125 | 1056 | 2079 |
| 20 services, 16 processors | **136** | 360 | 1111 | 1487 | 3118 | 938 | 2111 |
| 20 services, 512 MB of memory | **100** | 280 | 1084 | 1112 | 3108 | 932 | 2074 |
| 20 services, very first start | **104** | 320 | 1084 | 1498 | 3109 | 938 | 2073 |
| 20 services, after a power cut | **122** | 274 | 1098 | 1509 | 3120 | 934 | 2082 |
| 20 services and one that hangs in its start | **108** | 332 | never | 1495 | never | never | 2082 |

| What a start with 20 services takes | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| processes started | **29** | 38 | 31 | 73 | 243 | 800 | 31 |
| system calls, with those of the services | 4098 | 43706 | 2703 | 8146 | 39829 | 81120 | **2012** |
| processor time, ms | **110** | 460 | **110** | 170 | 310 | 890 | **90** |

| While running, 20 services | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| memory of its processes, KB | 2359 | 15250 | 2852 | **901** | 2375 | 5369 | 1508 |
| its processes | 4 | 2 | **1** | 43 | 72 | 22 | **1** |
| processor time in 8 idle seconds, ms | **0** | **0** | **0** | 0.1 | **0** | **0** | **0** |
| wakeups in 8 idle seconds | **0** | **0** | **0** | 2 | **0** | **0** | **0** |
| a killed service runs again after, ms | 102 | 379 | **1.3** | 2.5 | 1004 | 130 | 1002 |
| stop one, ms | 4.4 | 7.4 | 4.8 | **2.4** | 4.1 | 56 | - |
| start one, ms | **3.0** | 36 | 4.7 | 3.1 | 4.6 | 53 | - |
| stop all, ms | **3.0** | 11.2 | 4.2 | **3.5** | 16.6 | 179 | - |
| start all, ms | **8.3** | 77 | **8.1** | 501 | 33 | 150 | - |

| While running, 200 services | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| memory of its processes, KB | 3391 | 18006 | 3222 | 7056 | 13160 | 34831 | **1520** |
| its processes | 4 | 2 | **1** | 403 | 612 | 202 | **1** |
| processor time in 8 idle seconds, ms | **0** | **0** | **0** | 0.3 | **0** | **0** | **0** |
| wakeups in 8 idle seconds | **0** | **0** | **0** | 2 | **0** | **0** | **0** |
| a killed service runs again after, ms | 102 | 384 | **1.5** | 2.5 | 1004 | 131 | 1002 |
| stop one, ms | 3.4 | 10.5 | 5.6 | **2.9** | 6.7 | 61 | - |
| start one, ms | **3.3** | 40 | 4.3 | **3.1** | 5.6 | 62 | - |
| stop all, ms | 12.6 | 61 | **9.0** | 19.9 | 114 | 1857 | - |
| start all, ms | 72 | 560 | **41** | 488 | 336 | 1271 | - |

| While running, 200 services, output not kept | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| memory of its processes, KB | 3411 | 17482 | 3222 | 2488 | 5288 | 34806 | **1520** |
| its processes | 4 | 2 | **1** | 203 | 211 | 202 | **1** |
| processor time in 8 idle seconds, ms | **0** | **0** | **0** | 0.2 | **0** | **0** | **0** |
| wakeups in 8 idle seconds | **0** | **0** | **0** | 2 | **0** | **0** | **0** |
| a killed service runs again after, ms | 103 | 382 | **1.5** | 2.5 | 1003 | 131 | 1002 |
| stop one, ms | 3.3 | 8.3 | 5.2 | **2.3** | 3.8 | 50 | - |
| start one, ms | 3.4 | 52 | 4.5 | **2.7** | 4.0 | 48 | - |
| stop all, ms | 29 | 50 | **14.3** | 16.9 | 94 | 2115 | - |
| start all, ms | 75 | 552 | **55** | 487 | 133 | 1496 | - |

| On disk, KB | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| what a machine with it needs | 2,770 | 12,600 | 480 | **330** | 5,830 | 2,530 | 2,440 |

bsys is all of it: process 1, manager, log, search, logins, devices, users, temporary files, network, start disk, and the part of dpkg. systemd is process 1, its executor, `journald`, `systemctl`, `journalctl`, `logind`, `tmpfiles`, `sysusers`, `udevadm` and the library that they share. dinit also needs the C++ library (2,600 KB). s6 is linked statically, and so are runit, busybox and bsys. busybox is all of its programs.

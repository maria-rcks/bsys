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
- **Waiting is a choice.** After a crash bsys and systemd wait 100 ms before they start a service again, because unit files say so by default. dinit and runit don't. s6 and busybox wait a second. At the end of a machine s6 waits 3 s, busybox 2 s, dinit and runit 1 s for processes that may be left. bsys waits until none is left.
- **bsys learns.** From the second start on it asks the disk early for what the last start read. The very first start does without that.
- **The rows for the slow disk** are from a later version of bsys than the others, measured again with all seven in turn.
- "never" means that the machine was still on after 90 s.

## Results


| Until SSH answers, ms from the kernel's start | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| SSH and nothing else | **432** | 1290 | **437** | **481** | **460** | 1528 | **403** |
| 20 services | **393** | 1335 | 458 | 522 | 514 | 1557 | 441 |
| 200 services | **420** | 1843 | 458 | 600 | 755 | 2161 | 434 |
| 20 services, output not kept | **393** | 1355 | 497 | 453 | 524 | 1586 | 459 |
| 200 services, output not kept | **420** | 1791 | 475 | 566 | 568 | 2089 | 454 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **853** | 2129 | 994 | 1103 | 1555 | 1864 | 908 |
| 20 services, 1 processor | **404** | 1527 | **450** | 544 | 594 | 1554 | **444** |
| 20 services, 2 processors | **398** | 1385 | 425 | 513 | 558 | 1530 | 452 |
| 20 services, 16 processors | **507** | 1489 | 547 | 575 | 664 | 1742 | 582 |
| 20 services, 512 MB of memory | **447** | 1298 | **442** | **439** | 565 | 1551 | **434** |
| 20 services, very first start | **545** | 1608 | **611** | **547** | **630** | 1679 | **589** |
| 20 services, after a power cut | **402** | 1335 | 455 | 459 | 561 | 1617 | **406** |
| 20 services and one that hangs in its start | **419** | 1378 | 459 | **422** | 510 | 1757 | 445 |

| Until SSH answers, ms after the kernel | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| SSH and nothing else | **75** | 977 | 98 | 138 | 107 | 1225 | **80** |
| 20 services | **64** | 1023 | 98 | 132 | 170 | 1235 | 82 |
| 200 services | **89** | 1513 | 156 | 266 | 436 | 1801 | 124 |
| 20 services, output not kept | **68** | 1007 | 120 | 100 | 159 | 1254 | 80 |
| 200 services, output not kept | **103** | 1477 | 137 | 191 | 248 | 1770 | 116 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **514** | 1801 | 649 | 767 | 1215 | 1528 | 569 |
| 20 services, 1 processor | **96** | 1174 | 123 | 186 | 252 | 1230 | **110** |
| 20 services, 2 processors | **73** | 1037 | 98 | 145 | 187 | 1198 | 107 |
| 20 services, 16 processors | **85** | 1090 | 114 | 132 | 209 | 1310 | 124 |
| 20 services, 512 MB of memory | **82** | 968 | 109 | 122 | 166 | 1227 | 88 |
| 20 services, very first start | **236** | 1297 | **244** | **221** | **306** | 1368 | **245** |
| 20 services, after a power cut | **67** | 1005 | **81** | 121 | 199 | 1268 | 99 |
| 20 services and one that hangs in its start | **92** | 1046 | 105 | 109 | 168 | 1398 | **82** |

| Until the last service runs, ms from the kernel's start | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| 20 services | **373** | 1289 | 410 | 466 | 505 | 766 | **393** |
| 200 services | **415** | 1796 | **419** | 581 | 1071 | 2068 | **394** |
| 20 services, output not kept | **371** | 1310 | 451 | 414 | 494 | 821 | 416 |
| 200 services, output not kept | **427** | 1752 | **439** | 523 | 638 | 2049 | **414** |
| 20 services, slow disk (25 MB/s, 400 requests/s) | 472 | 1768 | 599 | 693 | 1173 | 1067 | **390** |
| 20 services, 1 processor | **365** | 1449 | **388** | 499 | 606 | 1122 | **383** |
| 20 services, 2 processors | **379** | 1342 | **383** | 462 | 549 | 843 | 402 |
| 20 services, 16 processors | **475** | 1407 | 503 | 522 | 627 | 1002 | 505 |
| 20 services, 512 MB of memory | **421** | 1266 | **390** | **399** | 550 | 797 | **389** |
| 20 services, very first start | **378** | 1290 | 418 | **399** | 498 | 974 | **382** |
| 20 services, after a power cut | **374** | 1291 | 422 | 415 | 555 | 844 | **354** |
| 20 services and one that hangs in its start | **375** | 1338 | 408 | 397 | 506 | 946 | 407 |

| Until the last service runs, ms after the kernel | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| 20 services | **37** | 977 | 53 | 86 | 160 | 448 | **40** |
| 200 services | **85** | 1467 | 105 | 244 | 737 | 1707 | **72** |
| 20 services, output not kept | **47** | 959 | 75 | 62 | 129 | 476 | **41** |
| 200 services, output not kept | 92 | 1437 | 100 | 148 | 319 | 1730 | **67** |
| 20 services, slow disk (25 MB/s, 400 requests/s) | 130 | 1441 | 257 | 358 | 835 | 731 | **59** |
| 20 services, 1 processor | 54 | 1097 | 65 | 142 | 272 | 776 | **39** |
| 20 services, 2 processors | **53** | 994 | 56 | 98 | 178 | 509 | 57 |
| 20 services, 16 processors | **62** | 1008 | 69 | 82 | 171 | 587 | **59** |
| 20 services, 512 MB of memory | 56 | 935 | 63 | 82 | 151 | 456 | **44** |
| 20 services, very first start | 43 | 978 | 52 | 74 | 166 | 632 | **38** |
| 20 services, after a power cut | **40** | 954 | **48** | 82 | 194 | 481 | **44** |
| 20 services and one that hangs in its start | **48** | 1006 | 55 | 71 | 160 | 587 | **44** |

| Until the machine is off, ms | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| SSH and nothing else | **123** | 265 | 1084 | 1494 | 3092 | 799 | 2094 |
| 20 services | **118** | 323 | 1081 | 1497 | 3113 | 986 | 2080 |
| 200 services | **151** | 633 | 1088 | 1644 | 3326 | 2749 | 2071 |
| 20 services, output not kept | **111** | 283 | 1096 | 1124 | 3121 | 965 | 2089 |
| 200 services, output not kept | **135** | 490 | 1095 | 1391 | 3195 | 2527 | 2080 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **136** | 507 | 1097 | 1514 | 3123 | 943 | 2093 |
| 20 services, 1 processor | **102** | 229 | 1064 | 1108 | 3137 | 1368 | 2065 |
| 20 services, 2 processors | **115** | 278 | 1080 | 1515 | 3120 | 1122 | 2071 |
| 20 services, 16 processors | **141** | 386 | 1095 | 1514 | 3131 | 850 | 2096 |
| 20 services, 512 MB of memory | **117** | 285 | 1089 | 1497 | 3116 | 899 | 2073 |
| 20 services, very first start | **116** | 297 | 1090 | 1124 | 3120 | 938 | 2085 |
| 20 services, after a power cut | **102** | 331 | 1083 | 1497 | 3114 | 895 | 2078 |
| 20 services and one that hangs in its start | **113** | 310 | never | 1504 | never | never | 2072 |

| What a start with 20 services takes | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| processes started | **30** | 38 | 33 | 74 | 244 | 799 | **31** |
| system calls, with those of the services | 3959 | 43985 | 2639 | 8141 | 37580 | 81452 | **1952** |
| processor time, ms | 120 | 550 | 120 | 210 | 320 | 940 | **100** |

| While running, 20 services | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| memory of its processes, KB | 2214 | 15342 | 2848 | **909** | 2371 | 5371 | 1508 |
| its processes | 4 | 2 | **1** | 43 | 72 | 22 | **1** |
| processor time in 8 idle seconds, ms | **0** | **0** | **0** | 0.1 | **0** | **0** | **0** |
| wakeups in 8 idle seconds | **0** | **0** | **0** | 2 | **0** | **0** | **0** |
| a killed service runs again after, ms | 102 | 307 | **1.5** | 2.4 | 1004 | 130 | 1002 |
| stop one, ms | 3.7 | 9.6 | 5.3 | **2.4** | 4.8 | 61 | - |
| start one, ms | **3.7** | 42 | 7.0 | 3.9 | 5.3 | 73 | - |
| stop all, ms | **3.7** | 21 | 6.7 | **4.8** | 13.7 | 167 | - |
| start all, ms | **8.9** | 100 | 13.0 | 502 | 43 | 125 | - |

| While running, 200 services | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| memory of its processes, KB | 3266 | 18062 | 3218 | 7072 | 13160 | 34830 | **1520** |
| its processes | 4 | 2 | **1** | 403 | 612 | 202 | **1** |
| processor time in 8 idle seconds, ms | **0** | **0** | **0** | 0.2 | **0** | **0** | **0** |
| wakeups in 8 idle seconds | **0** | **0** | **0** | 2 | **0** | **0** | **0** |
| a killed service runs again after, ms | 103 | 384 | **1.4** | 3.3 | 1005 | 130 | 1002 |
| stop one, ms | 4.0 | 8.7 | 4.3 | **2.7** | 4.5 | 59 | - |
| start one, ms | **2.6** | 37 | 4.5 | 3.2 | 6.7 | 59 | - |
| stop all, ms | 16.9 | 62 | **9.4** | 23 | 101 | 1791 | - |
| start all, ms | **65** | 481 | **67** | 482 | 305 | 1229 | - |

| While running, 200 services, output not kept | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| memory of its processes, KB | 3282 | 17398 | 3218 | 2516 | 5324 | 34823 | **1524** |
| its processes | 4 | 2 | **1** | 203 | 211 | 202 | **1** |
| processor time in 8 idle seconds, ms | **0** | **0** | **0** | 0.2 | **0** | **0** | **0** |
| wakeups in 8 idle seconds | **0** | **0** | **0** | 1 | **0** | **0** | **0** |
| a killed service runs again after, ms | 103 | 384 | **1.6** | 2.2 | 1003 | 130 | 1002 |
| stop one, ms | 3.2 | 10.1 | 5.2 | **2.4** | 4 | 72 | - |
| start one, ms | **2.6** | 49 | 4.8 | 3.5 | 5.1 | 63 | - |
| stop all, ms | 15.7 | 66 | **14.5** | 21 | 103 | 1755 | - |
| start all, ms | **57** | 492 | **45** | 483 | 128 | 1170 | - |

| On disk, KB | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| what a machine with it needs | 3,580 | 12,600 | 480 | **330** | 5,830 | 2,530 | 2,440 |

bsys is all of it: process 1, manager, log, search, logins, devices, users, temporary files, and the part of dpkg. systemd is process 1, its executor, `journald`, `systemctl`, `journalctl`, `logind`, `tmpfiles`, `sysusers`, `udevadm` and the library that they share. dinit also needs the C++ library (2,600 KB). s6 is linked statically, and so are runit, busybox and bsys. busybox is all of its programs.

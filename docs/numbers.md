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
- All do the same before the first service: `/dev/pts`, `/dev/shm`, control groups, a writable root folder, a name, the loopback network. systemd and bsys read the same unit files, and neither looks at devices here. The others use what their manuals show, built from source with their usual settings. OpenRC starts services in parallel.
- 4 processors, 2 GB of memory, Debian 13's cloud kernel 6.12, a virtual disk without a cache of its own. Each number is the median of 3 rounds in which all take turns, and of 15 for the starts with 20 and with 200 services. Twelve of those 15 ran later, when the machine was slower for all seven, so these two rows don't compare with the other starts. Nobody has started from a warm cache.
- The kernel's own start takes 300 to 400 ms and varies by up to 100 ms between boots, so "after the kernel" is the better one to compare.
- A start disk, udev, D-Bus and logins are left out here, because dinit, runit, s6 and busybox don't bring them. Debian with all of it is compared with systemd in [STATUS.md](../STATUS.md#numbers).

## What to keep in mind

- **busybox does less.** It has no control groups, keeps no output, and can't stop or start a single service.
- **Waiting is a choice.** After a crash bsys and systemd wait 100 ms before they start a service again, because unit files say so by default, so this test isn't counted as won or lost. dinit and runit don't. s6 and busybox wait a second. At the end of a machine s6 waits 3 s, busybox 2 s, dinit and runit 1 s for processes that may be left. bsys waits until none is left.
- **bsys learns.** From the second start on it asks the disk early for what the last start read. The very first start does without that.
- "never" means that the machine was still on after 90 s.

## Results

| Until SSH answers, ms from the kernel's start | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| SSH and nothing else | **394** | 1366 | 462 | 424 | 466 | 1566 | **413** |
| 20 services | **487** | 1559 | **526** | 573 | 647 | 1695 | 598 |
| 200 services | **487** | 2202 | 590 | 716 | 1018 | 2605 | **517** |
| 20 services, output not kept | **386** | 1354 | 432 | 466 | 465 | 1529 | 411 |
| 200 services, output not kept | **387** | 1775 | 486 | 490 | 578 | 2235 | 441 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **813** | 2172 | 1002 | 1119 | 1563 | 1899 | 922 |
| 20 services, 1 processor | **445** | 1574 | **458** | 588 | 608 | 1585 | **488** |
| 20 services, 2 processors | 418 | 1398 | **405** | 482 | 521 | 956 | **409** |
| 20 services, 16 processors | **518** | 1496 | **516** | **556** | **657** | 1779 | **559** |
| 20 services, 512 MB of memory | **402** | 1354 | 447 | 474 | 506 | 1549 | **403** |
| 20 services, very first start | **716** | 1573 | **627** | **652** | **660** | 1776 | **575** |
| 20 services, after a power cut | **404** | 1355 | **423** | 478 | 492 | 1598 | **426** |
| 20 services and one that hangs in its start | **422** | 2195 | **490** | **454** | **489** | 1886 | **448** |

| Until SSH answers, ms after the kernel | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| SSH and nothing else | **61** | 974 | 98 | 93 | 120 | 1214 | 85 |
| 20 services | **81** | 1127 | 148 | 162 | 225 | 1317 | 159 |
| 200 services | **101** | 1798 | 213 | 346 | 612 | 2230 | 144 |
| 20 services, output not kept | **56** | 999 | 83 | 106 | 138 | 1209 | 80 |
| 200 services, output not kept | **67** | 1458 | 162 | 178 | 256 | 1884 | 104 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **499** | 1846 | 649 | 772 | 1214 | 1555 | 569 |
| 20 services, 1 processor | **111** | 1200 | 125 | 198 | 264 | 1276 | **113** |
| 20 services, 2 processors | **65** | 1060 | 92 | 134 | 185 | 617 | 86 |
| 20 services, 16 processors | **94** | 1072 | 126 | 112 | 206 | 1344 | 121 |
| 20 services, 512 MB of memory | **64** | 1012 | 112 | 107 | 169 | 1225 | 84 |
| 20 services, very first start | **367** | 1237 | **283** | **308** | **303** | 1410 | **269** |
| 20 services, after a power cut | **58** | 1014 | 104 | 116 | 158 | 1241 | **94** |
| 20 services and one that hangs in its start | **68** | 1753 | **103** | **109** | 161 | 1522 | **87** |

| Until the last service runs, ms from the kernel's start | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| 20 services | **458** | 1496 | **451** | 513 | 600 | 922 | **488** |
| 200 services | 504 | 2133 | 524 | 664 | 1339 | 2516 | **446** |
| 20 services, output not kept | **366** | 1307 | 396 | 433 | 434 | 760 | **365** |
| 200 services, output not kept | **404** | 1733 | 444 | 452 | 649 | 2145 | **409** |
| 20 services, slow disk (25 MB/s, 400 requests/s) | 426 | 1758 | 596 | 702 | 1188 | 1109 | **408** |
| 20 services, 1 processor | **402** | 1502 | **396** | 532 | 620 | 1110 | **413** |
| 20 services, 2 processors | 400 | 1348 | **368** | 447 | 511 | 855 | **368** |
| 20 services, 16 processors | **487** | 1444 | **471** | **513** | **608** | 971 | **499** |
| 20 services, 512 MB of memory | 379 | 1308 | 397 | 438 | 493 | 753 | **356** |
| 20 services, very first start | **396** | 1324 | **390** | **416** | 509 | 1030 | **374** |
| 20 services, after a power cut | 387 | 1314 | 386 | 436 | 476 | 814 | **365** |
| 20 services and one that hangs in its start | **404** | 1426 | **436** | **426** | **477** | 1117 | **409** |

| Until the last service runs, ms after the kernel | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| 20 services | **59** | 1066 | 80 | 102 | 188 | 537 | **60** |
| 200 services | **108** | 1706 | 149 | 296 | 959 | 2149 | **87** |
| 20 services, output not kept | **37** | 954 | 47 | 69 | 105 | 429 | **36** |
| 200 services, output not kept | **83** | 1416 | 117 | 140 | 315 | 1794 | **72** |
| 20 services, slow disk (25 MB/s, 400 requests/s) | 107 | 1429 | 243 | 359 | 831 | 764 | **48** |
| 20 services, 1 processor | 56 | 1148 | 75 | 147 | 275 | 793 | **39** |
| 20 services, 2 processors | 51 | 1010 | 54 | 94 | 185 | 551 | **46** |
| 20 services, 16 processors | **62** | 1020 | **71** | **68** | 150 | 536 | **68** |
| 20 services, 512 MB of memory | 46 | 974 | 60 | 70 | 156 | 426 | **40** |
| 20 services, very first start | 74 | 1001 | 68 | 77 | 149 | 664 | **43** |
| 20 services, after a power cut | **40** | 973 | 60 | 77 | 148 | 456 | **38** |
| 20 services and one that hangs in its start | **51** | 1047 | **61** | 71 | 148 | 741 | **48** |

| Until the machine is off, ms | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| SSH and nothing else | **119** | 288 | 1098 | 1499 | 3095 | 805 | 2083 |
| 20 services | **126** | 312 | 1096 | 1508 | 3141 | 1010 | 2100 |
| 200 services | **144** | 733 | 1110 | 1648 | 3397 | 3258 | 2109 |
| 20 services, output not kept | **119** | 293 | 1081 | 1523 | 3094 | 902 | 2074 |
| 200 services, output not kept | **136** | 475 | 1092 | 1425 | 3216 | 2739 | 2109 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **133** | 510 | 1091 | 1504 | 3135 | 924 | 2073 |
| 20 services, 1 processor | **97** | 232 | 1087 | 1098 | 3142 | 1373 | 2060 |
| 20 services, 2 processors | **103** | 267 | 1073 | 1504 | 3131 | 1073 | 2074 |
| 20 services, 16 processors | **131** | 355 | 1100 | 1515 | 3121 | 891 | 2094 |
| 20 services, 512 MB of memory | **102** | 319 | 1091 | 1512 | 3117 | 956 | 2087 |
| 20 services, very first start | **112** | 268 | 1086 | 1506 | 3120 | 946 | 2089 |
| 20 services, after a power cut | **110** | 303 | 1084 | 1501 | 3122 | 934 | 2074 |
| 20 services and one that hangs in its start | **121** | 292 | never | 1108 | never | never | 2089 |

| What a start with 20 services takes | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| processes started | **30** | 39 | 32 | 73 | 243 | 798 | **31** |
| system calls, with those of the services | 4138 | 44074 | 2742 | 8167 | 41744 | 81160 | **1980** |
| processor time, ms | **140** | 620 | **140** | 210 | 360 | 1070 | **120** |

| While running, 20 services | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| memory of its processes, KB | 2075 | 15336 | 2858 | **897** | 2359 | 5368 | 1512 |
| its processes | 4 | 2 | **1** | 43 | 72 | 22 | **1** |
| processor time in 8 idle seconds, ms | **0** | **0** | **0** | 0.2 | **0** | **0** | **0** |
| wakeups in 8 idle seconds | **0** | **0** | **0** | 1 | **0** | **0** | **0** |
| a killed service runs again after, ms | 102 | 382 | **1.4** | 2.7 | 1007 | 130 | 1002 |
| stop one, ms | **2.1** | 7.7 | 5.3 | **2.4** | 5.3 | 60 | - |
| start one, ms | **2.8** | 41 | 4.8 | **2.9** | 6.3 | 56 | - |
| stop all, ms | **3.3** | 8.1 | 4.1 | 6.2 | 33 | 187 | - |
| start all, ms | **8.2** | 89 | **9.1** | 498 | 38 | 147 | - |

| While running, 200 services | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| memory of its processes, KB | 3111 | 18032 | 3218 | 7088 | 13128 | 34831 | **1524** |
| its processes | 4 | 2 | **1** | 403 | 612 | 202 | **1** |
| processor time in 8 idle seconds, ms | **0** | **0** | **0** | 0.3 | **0** | **0** | **0** |
| wakeups in 8 idle seconds | **0** | **0** | **0** | 2 | **0** | **0** | **0** |
| a killed service runs again after, ms | 103 | 385 | **1.9** | **2.2** | 1005 | 131 | 1002 |
| stop one, ms | **2.5** | 11.0 | 6.8 | **2.7** | 3.9 | 53 | - |
| start one, ms | **3.6** | 43 | 4.9 | **3.1** | 5 | 56 | - |
| stop all, ms | 17.1 | 75 | **11.2** | 19.1 | 117 | 2229 | - |
| start all, ms | **66** | 619 | **61** | 485 | 372 | 1602 | - |

| While running, 200 services, output not kept | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| memory of its processes, KB | 3123 | 17502 | 3216 | 2460 | 5284 | 34849 | **1520** |
| its processes | 4 | 2 | **1** | 203 | 211 | 202 | **1** |
| processor time in 8 idle seconds, ms | **0** | **0** | **0** | 0.2 | **0** | **0** | **0** |
| wakeups in 8 idle seconds | **0** | **0** | **0** | 2 | **0** | **0** | **0** |
| a killed service runs again after, ms | 103 | 380 | **1.7** | 2.6 | 1004 | 130 | 1002 |
| stop one, ms | **2.5** | 8.3 | 5.5 | **2.5** | 4.5 | 83 | - |
| start one, ms | **3.1** | 41 | 4.9 | 3.4 | 6.2 | 63 | - |
| stop all, ms | 15.2 | 60 | **11.6** | 20 | 121 | 2062 | - |
| start all, ms | **61** | 608 | **61** | 484 | 146 | 1486 | - |

| On disk, KB | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| what a machine with it needs | 2,890 | 12,600 | 480 | **330** | 5,830 | 2,530 | 2,440 |

bsys is all of it: process 1, manager, log, search, logins with their module for PAM, devices, users, temporary files, network, start disk, and the part of dpkg. systemd is process 1, its executor, `journald`, `systemctl`, `journalctl`, `logind`, `tmpfiles`, `sysusers`, `udevadm` and the library that they share. dinit also needs the C++ library (2,600 KB). s6 is linked statically, and so are runit, busybox and bsys. busybox is all of its programs.

## The second set: real servers

Everything above was also used to find out where bsys loses time, so it may fit those tests too well. This set is only looked at after a round of changes. Twelve servers of Debian start: SSH, nginx, redis, memcached, HAProxy, PostgreSQL and MariaDB, which count when they answer over their port, and cron, atd, chrony and rsyslog, which only run along. bsys and systemd read Debian's own unit files. The others run the same commands, helper scripts and users from small scripts (`bench/vm/real.sh`), but without the protection that the unit files ask for, because they have none. Five rounds, all in turns, no server missing in any. The very first start was measured twice: the first time the disk had no keys for SSH and nothing that makes them, so SSH never came up under any of the seven, and that result is thrown away.

MariaDB is nearly always the last to answer, and its time varies by hundreds of milliseconds. Where the best lie within that, the order says nothing.

What it shows: the lead that bsys has at SSH in the small tests is gone here with 4 processors, and with 2 it is behind. On the slow disk it is clearly first at SSH. On the very first start SSH comes later than with the small ones, and why isn't known yet.

| Real servers: until SSH answers, ms from the kernel's start | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| twelve servers of Debian | **481** | 1499 | **460** | **485** | 539 | 1578 | 497 |
| the same, slow disk | **2066** | 3620 | 2456 | 2566 | 2888 | 2635 | 2671 |
| the same, very first start | 835 | 1861 | **657** | **726** | **731** | 1710 | **616** |
| the same, 2 processors | 564 | 1650 | **513** | **514** | 564 | 1521 | **529** |

| Real servers: until SSH answers, ms after the kernel | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| twelve servers of Debian | **129** | 1186 | **126** | 150 | 183 | 1228 | **132** |
| the same, slow disk | **1701** | 3283 | 2120 | 2205 | 2551 | 2301 | 2163 |
| the same, very first start | 511 | 1515 | **326** | **396** | 410 | 1387 | **291** |
| the same, 2 processors | 221 | 1296 | **193** | **199** | 234 | 1204 | **189** |

| Real servers: until all of them answer, ms from the kernel's start | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| twelve servers of Debian | **1254** | 2450 | **1188** | **1180** | **1216** | 1658 | **1316** |
| the same, slow disk | **4804** | 6285 | **4679** | **4877** | 5233 | 4959 | 5251 |
| the same, very first start | **1380** | 2877 | **1375** | **1332** | **1239** | 1793 | 1695 |
| the same, 2 processors | **1221** | 2318 | **907** | 1287 | 1283 | 1789 | 1261 |

| Real servers: until all of them answer, ms after the kernel | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| twelve servers of Debian | **927** | 2115 | **853** | **840** | **844** | 1288 | **940** |
| the same, slow disk | **4423** | 5918 | **4380** | **4506** | 4917 | 4632 | 4789 |
| the same, very first start | **970** | 2532 | **1031** | **986** | **880** | 1446 | 1372 |
| the same, 2 processors | 877 | 1958 | **619** | 944 | 977 | 1433 | 911 |

| Real servers: until the machine is off, ms | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| twelve servers of Debian | **455** | 510 | 1737 | 1929 | 3405 | 936 | 2081 |
| the same, slow disk | **391** | 1280 | 1431 | 1543 | 3339 | 1101 | 2150 |
| the same, very first start | **520** | **579** | 1467 | 1935 | 3588 | 906 | 2091 |
| the same, 2 processors | 625 | **462** | 1632 | 1531 | 3490 | 1723 | 2087 |

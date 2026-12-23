# bsys beside eight other init systems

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
| rustysd | commit b200759, June 2025 | no | a file for each service |
| Horust | commit 48c9f0e, November 2026 | no | a file for each service |

## How it is measured

- `bench/vm/first.c` starts the machine, mounts the disk and leaves a witness behind. It is the same for all. The witness hears from each service with the kernel's clock, asks the SSH server until it answers, and measures the rest from outside.
- All do the same before the first service: `/dev/pts`, `/dev/shm`, control groups, a writable root folder, a name, the loopback network. systemd and bsys read the same unit files, and neither looks at devices here. The others use what their manuals show, built from source with their usual settings. OpenRC starts services in parallel.
- 4 processors, 2 GB of memory, Debian 13's cloud kernel 6.12, a virtual disk without a cache of its own. Each number is the median of 3 rounds, and of 15 for the starts with 20 and with 200 services. In a start all nine take turns. What happens while the services run was measured in three groups at the same time: bsys and systemd, then dinit, runit and rustysd, then the rest. Twelve of the 15 rounds ran later, when the machine was slower for all nine, so these two rows don't compare with the other starts. Nobody has started from a warm cache.
- The kernel's own start takes 300 to 400 ms and varies by up to 100 ms between boots, so "after the kernel" is the better one to compare.
- A start disk, udev, D-Bus and logins are left out here, because dinit, runit, s6 and busybox don't bring them. Debian with all of it is compared with systemd in [STATUS.md](../STATUS.md#numbers).

## What to keep in mind

- **busybox does less.** It has no control groups, keeps no output, and can't stop or start a single service.
- **rustysd and Horust supervise services** and leave the machine itself to others. Neither prepares it, so they get the same script for that as dinit. Neither turns it off: when they end, the kernel stops the machine, and until then it counts here. rustysd was built with its usual settings, which leave control groups out. Of the init systems in Rust, rinit is not here: it only builds with an unfinished version of the compiler.
- **A dash** means that a system has no command for it, or none for all services at once.
- **Restarting** includes the stop. runit and s6 let a second pass before a service that has just started may start again.
- **Waiting is a choice.** After a crash bsys and systemd wait 100 ms before they start a service again, because unit files say so by default, so this test isn't counted as won or lost. dinit and runit don't. s6 and busybox wait a second. At the end of a machine s6 waits 3 s, busybox 2 s, dinit and runit 1 s for processes that may be left. bsys waits until none is left.
- **bsys learns.** From the second start on it asks the disk early for what the last start read. The very first start does without that.
- "never" means that the machine was still on after 90 s.

## Results

| Until SSH answers, ms from the kernel's start | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| SSH and nothing else | **410** | 1320 | **450** | **437** | 477 | 1578 | **439** | 476 | 1068 |
| 20 services | **484** | 1576 | 621 | 670 | 661 | 1611 | **461** | 976 | 1008 |
| 200 services | **540** | 2243 | 639 | 761 | 1082 | 2692 | **545** | 5583 | 945 |
| 20 services, output not kept | **404** | 1358 | 443 | 489 | 479 | 1608 | **428** | 897 | 747 |
| 200 services, output not kept | **487** | 1830 | **483** | 538 | 629 | 2008 | **477** | 4416 | 866 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **848** | 2202 | 1024 | 1179 | 1586 | 1864 | 923 | 1322 | 1362 |
| 20 services, 1 processor | **436** | 1456 | **416** | 545 | 678 | 1540 | **422** | 1037 | 740 |
| 20 services, 2 processors | **400** | 1399 | 422 | 493 | 506 | 1532 | 421 | 862 | 782 |
| 20 services, 16 processors | **539** | 1450 | **549** | **570** | 702 | 1787 | 602 | 1033 | 865 |
| 20 services, 512 MB of memory | **429** | 1376 | 464 | 453 | 525 | 1513 | 458 | 901 | 784 |
| 20 services, very first start | 689 | 1693 | **532** | 709 | 841 | 1207 | **571** | 1079 | 1028 |
| 20 services, after a power cut | **414** | 1313 | **447** | **430** | 502 | 972 | **447** | 925 | 790 |
| 20 services and one that hangs in its start | **387** | 1346 | 446 | 428 | 583 | 1717 | 428 | 916 | 743 |

| Until SSH answers, ms after the kernel | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| SSH and nothing else | **68** | 958 | 90 | 103 | 129 | 1248 | **84** | 118 | 714 |
| 20 services | **83** | 1155 | 178 | 181 | 281 | 1230 | **101** | 617 | 557 |
| 200 services | **134** | 1845 | 262 | 381 | 670 | 2293 | 178 | 5204 | 566 |
| 20 services, output not kept | **62** | 1047 | 91 | 132 | 142 | 1213 | 102 | 574 | 410 |
| 200 services, output not kept | **111** | 1467 | 162 | 205 | 263 | 1725 | 157 | 4074 | 523 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **522** | 1852 | 675 | 809 | 1232 | 1541 | 593 | 984 | 1010 |
| 20 services, 1 processor | **116** | 1137 | **114** | 187 | 260 | 1244 | **113** | 694 | 417 |
| 20 services, 2 processors | **66** | 1057 | 89 | 120 | 168 | 1199 | 85 | 503 | 429 |
| 20 services, 16 processors | **89** | 1072 | 129 | 135 | 225 | 1345 | 127 | 627 | 451 |
| 20 services, 512 MB of memory | **62** | 1037 | 120 | 119 | 164 | 1193 | 101 | 582 | 434 |
| 20 services, very first start | 324 | 1351 | **226** | 323 | 501 | 884 | 262 | 704 | 653 |
| 20 services, after a power cut | **66** | 1001 | 117 | 119 | 158 | 586 | 101 | 579 | 425 |
| 20 services and one that hangs in its start | **57** | 1026 | 99 | 107 | 206 | 1396 | 99 | 583 | 428 |

| Until the last service runs, ms from the kernel's start | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| 20 services | **466** | 1472 | 535 | 587 | 605 | 872 | **411** | 1017 | 1066 |
| 200 services | **527** | 2177 | **573** | 719 | 1498 | 2562 | **480** | 5598 | 906 |
| 20 services, output not kept | **389** | 1311 | **407** | 459 | 450 | 823 | **388** | 841 | 1001 |
| 200 services, output not kept | 506 | 1776 | **448** | 507 | 729 | 1960 | **436** | 4362 | 830 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | 448 | 1787 | 605 | 777 | 1233 | 1093 | **396** | 990 | 1197 |
| 20 services, 1 processor | **396** | 1413 | **366** | 503 | 697 | 1128 | **351** | 967 | 977 |
| 20 services, 2 processors | **378** | 1350 | 390 | 461 | 513 | 811 | **369** | 897 | 985 |
| 20 services, 16 processors | 524 | 1407 | **499** | **520** | 641 | 1043 | 546 | 1030 | 1122 |
| 20 services, 512 MB of memory | 416 | 1328 | **416** | 418 | 512 | 745 | **408** | 908 | 1022 |
| 20 services, very first start | 438 | 1356 | **400** | 458 | 512 | 1009 | **395** | 898 | 1014 |
| 20 services, after a power cut | 399 | 1277 | 396 | 397 | 496 | 789 | **388** | 909 | 1035 |
| 20 services and one that hangs in its start | **377** | 1307 | 404 | 393 | 561 | 954 | **381** | 906 | 994 |

| Until the last service runs, ms after the kernel | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| 20 services | **66** | 1082 | 96 | 117 | 225 | 491 | **52** | 587 | 693 |
| 200 services | **134** | 1764 | 194 | 333 | 1051 | 2173 | **112** | 5220 | 520 |
| 20 services, output not kept | **48** | 1000 | **56** | 89 | 114 | 421 | **55** | 512 | 665 |
| 200 services, output not kept | 138 | 1417 | 124 | 176 | 348 | 1677 | **101** | 4034 | 487 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | 121 | 1437 | 262 | 408 | 879 | 772 | **68** | 637 | 845 |
| 20 services, 1 processor | 75 | 1084 | 69 | 144 | 278 | 788 | **42** | 624 | 671 |
| 20 services, 2 processors | **48** | 1008 | **56** | 88 | 175 | 503 | **47** | 548 | 662 |
| 20 services, 16 processors | **67** | 1016 | 80 | 87 | 172 | 599 | 70 | 609 | 694 |
| 20 services, 512 MB of memory | **49** | 976 | 72 | 77 | 154 | 422 | 57 | 559 | 677 |
| 20 services, very first start | 89 | 1015 | **56** | 81 | 152 | 686 | **48** | 563 | 693 |
| 20 services, after a power cut | **51** | 965 | 66 | 89 | 145 | 436 | **42** | 563 | 671 |
| 20 services and one that hangs in its start | **45** | 979 | 63 | 78 | 186 | 628 | 56 | 565 | 674 |

| Until the machine is off, ms | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| SSH and nothing else | **109** | 261 | 1089 | 1503 | 3088 | 794 | 2092 | 151 | 4551 |
| 20 services | **121** | 320 | 1104 | 1507 | 3143 | 1004 | 2089 | 970 | 4598 |
| 200 services | **158** | 796 | 1112 | 1653 | 3401 | 3154 | 2104 | 6333 | 7288 |
| 20 services, output not kept | **115** | 319 | 1101 | 1136 | 3115 | 889 | 2077 | 994 | 4626 |
| 200 services, output not kept | **138** | 519 | 1099 | 1631 | 3200 | 2623 | 2108 | 6138 | 7301 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **133** | 535 | 1087 | 1497 | 3138 | 896 | 2080 | 917 | 4440 |
| 20 services, 1 processor | **112** | 222 | 1075 | 1112 | 3135 | 1377 | 2064 | 1128 | 4596 |
| 20 services, 2 processors | **110** | 309 | 1087 | 1095 | 3129 | 1109 | 2079 | 947 | 4547 |
| 20 services, 16 processors | **142** | 342 | 1103 | 1519 | 3130 | 876 | 2102 | 1000 | 4613 |
| 20 services, 512 MB of memory | **116** | 309 | 1089 | 1490 | 3113 | 920 | 2093 | 703 | 4601 |
| 20 services, very first start | **126** | 321 | 1097 | 1493 | 3124 | 891 | 2078 | 750 | 4919 |
| 20 services, after a power cut | **130** | 294 | 1087 | 1492 | 3119 | 887 | 2092 | 892 | 4605 |
| 20 services and one that hangs in its start | **114** | 310 | never | 1094 | never | never | 2096 | 909 | 4577 |

| What a start with 20 services takes | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| processes started | **30** | 39 | 32 | 73 | 243 | 798 | 31 | 44 | 57 |
| system calls, with those of the services | 4446 | 44227 | 2869 | 8382 | 49269 | 81414 | **2233** | 7168 | 7435 |
| processor time, ms | **160** | 620 | **160** | 230 | 410 | 1000 | **120** | 320 | 220 |

| While running, 20 services | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| memory of its processes, KB | 2154 | 15338 | 2858 | **897** | 2379 | 5352 | 1512 | 4196 | 5088 |
| its processes | 4 | 2 | **1** | 43 | 72 | 22 | **1** | **1** | **1** |
| processor time in 8 idle seconds, ms | **0** | **0** | **0** | 0.2 | **0** | **0** | **0** | **0** | **0** |
| wakeups in 8 idle seconds | **0** | **0** | **0** | 2 | **0** | **0** | **0** | **0** | **0** |
| a killed service runs again after, ms | 103 | 389 | **2.2** | 2.7 | 1005 | 131 | 1002 | 49 | 1002 |
| stop one, ms | **2.7** | 9.4 | 5.2 | **2.4** | 3.6 | 57 | - | 34 | - |
| start one, ms | **4.3** | 42 | 5.8 | **3.9** | 5.5 | 63 | - | 25 | - |
| stop all, ms | **3.5** | 13.5 | 6.1 | **4.9** | 16.7 | 163 | - | - | - |
| start all, ms | **9.8** | 105 | 12.8 | 501 | 55 | 132 | - | - | - |
| restart one, ms | **5.2** | 44 | 6.8 | 1006 | 1006 | 151 | - | 51 | - |
| restart all, ms | **15.6** | 147 | **16.7** | 1005 | 73 | 291 | - | - | - |

| While running, 200 services | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| memory of its processes, KB | 3198 | 17988 | 3222 | 7136 | 13192 | 34819 | **1524** | 4612 | 5616 |
| its processes | 4 | 2 | **1** | 403 | 612 | 202 | **1** | **1** | **1** |
| processor time in 8 idle seconds, ms | **0** | **0** | **0** | 0.3 | **0** | **0** | **0** | **0** | **0** |
| wakeups in 8 idle seconds | **0** | **0** | **0** | 2 | **0** | **0** | **0** | **0** | **0** |
| a killed service runs again after, ms | 103 | 385 | **2.2** | 3.2 | 1005 | 131 | 1002 | 48 | 1000 |
| stop one, ms | 3.0 | 9.7 | 4.6 | **2.8** | 4.3 | 53 | - | 8.9 | - |
| start one, ms | **4.0** | 50 | 5 | 5.2 | 5.8 | 53 | - | 12.1 | - |
| stop all, ms | 17.9 | 60 | **10.2** | 30 | 112 | 1978 | - | - | - |
| start all, ms | 82 | 550 | **63** | 475 | 387 | 1394 | - | - | - |
| restart one, ms | **4.5** | 50 | 5.2 | 1004 | 1006 | 159 | - | 7.8 | - |
| restart all, ms | 111 | 830 | **72** | 1006 | 553 | 3270 | - | - | - |

| While running, 200 services, output not kept | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| memory of its processes, KB | 3214 | 17394 | 3220 | 2516 | 5300 | 34840 | **1520** | 4620 | 5584 |
| its processes | 4 | 2 | **1** | 203 | 211 | 202 | **1** | **1** | **1** |
| processor time in 8 idle seconds, ms | **0** | **0** | **0** | 0.2 | **0** | **0** | **0** | **0** | **0** |
| wakeups in 8 idle seconds | **0** | **0** | **0** | 2 | **0** | **0** | **0** | **0** | **0** |
| a killed service runs again after, ms | 104 | 386 | **1.9** | 3.0 | 1004 | 131 | 1003 | 40 | 992 |
| stop one, ms | 4.0 | 10.7 | 4.2 | **2.5** | 3.6 | 60 | - | 6.9 | - |
| start one, ms | **4.4** | 33 | **4.3** | **5.0** | **4.6** | 60 | - | 21 | - |
| stop all, ms | **14.6** | 55 | **14.3** | 21 | 103 | 2207 | - | - | - |
| start all, ms | 88 | 542 | **60** | 483 | 153 | 1490 | - | - | - |
| restart one, ms | **4.5** | 40 | 8.8 | 1005 | 1005 | 170 | - | 37 | - |
| restart all, ms | 112 | 670 | **72** | 1006 | 246 | 3559 | - | - | - |

What the two things cost that most others leave out, a control group and a kept output for each service. The third column is bsys without both:

| bsys alone, 200 services | with both | output not kept | with neither |
|---|---|---|---|
| until SSH answers, ms after the kernel | 134 | 111 | 121 |
| until the last service runs, ms after the kernel | 134 | 138 | 114 |
| start all, ms | 82 | 88 | 62 |
| stop all, ms | 17.9 | 14.6 | 11.5 |
| restart all, ms | 111 | 112 | 70 |
| processor time of the start, ms | 410 | 420 | 330 |

| On disk, KB | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| what a machine with it needs | 2,990 | 12,600 | 480 | **330** | 5,830 | 2,530 | 2,440 | 2,970 | 5,670 |

bsys is all of it: process 1, manager, log, search, logins with their module for PAM, devices, users, temporary files, network, start disk, and the part of dpkg. systemd is process 1, its executor, `journald`, `systemctl`, `journalctl`, `logind`, `tmpfiles`, `sysusers`, `udevadm` and the library that they share. dinit also needs the C++ library (2,600 KB). s6 is linked statically, and so are runit, busybox and bsys. busybox is all of its programs.

## The second set: real servers

Everything above was also used to find out where bsys loses time, so it may fit those tests too well. This set is only looked at after a round of changes. Twelve servers of Debian start: SSH, nginx, redis, memcached, HAProxy, PostgreSQL and MariaDB, which count when they answer over their port, and cron, atd, chrony and rsyslog, which only run along. bsys and systemd read Debian's own unit files. rustysd and Horust are not in it yet. The others run the same commands, helper scripts and users from small scripts (`bench/vm/real.sh`), but without the protection that the unit files ask for, because they have none. Five rounds, all in turns, no server missing in any. The very first start was measured twice: the first time the disk had no keys for SSH and nothing that makes them, so SSH never came up under any of the seven, and that result is thrown away.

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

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

- `bench/vm/image.py` builds the disk image, `bench/inits.py` runs each init system in QEMU/KVM, and `bench/vm/first.c` starts the machine, mounts the disk and leaves a witness behind. It is the same for all. The witness hears from each service with the kernel's clock, asks the SSH server until it answers, and measures the rest from outside.
- All do the same before the first service: `/dev/pts`, `/dev/shm`, control groups, a writable root folder, a name, the loopback network. systemd and bsys read the same unit files, and neither looks at devices here. The others use what their manuals show, built from source with their usual settings. OpenRC starts services in parallel.
- 4 processors, 2 GB of memory, Debian 13's cloud kernel 6.12, a virtual disk without a cache of its own. Each number is the median of 7 rounds, of 15 for the starts with 20 and with 200 services, and of 3 for the system calls. In a start all nine take turns. What happens while the services run was measured in three groups at the same time: bsys and systemd, then dinit, runit and rustysd, then the rest. The starts ran on one machine and the rest on a second one of the same size, and each row has all nine on the same machine. Nobody has started from a warm cache.
- Each virtual machine gets its memory before it starts. Without that, whole machines stood still for up to 0.4 s while the host looked for it. Handles on the services are opened before the order to stop them. Both were wrong in earlier versions of this page, so its numbers don't compare with those.
- The kernel's own start takes about 440 ms here and varies by more than 100 ms between boots, so "after the kernel" is the better one to compare.
- A start disk, udev, D-Bus and logins are left out here, because dinit, runit, s6, OpenRC, busybox, rustysd and Horust don't bring them. Debian with all of it is compared with systemd in [STATUS.md](../STATUS.md#numbers).
- How the 86-test summary is counted (`bench/picture.py`): each test counts once. Boot times count the "after the kernel" tables rather than double-counting "from the kernel's start", and process count and configured crash-restart delay are excluded. Bold marks the best value and anything within the spread of the best: 42 fastest or smallest, 31 tied, 13 behind.

## What to keep in mind

- **busybox does less.** It has no control groups, keeps no output, and can't stop or start a single service.
- **rustysd and Horust supervise services** and leave the machine itself to others. Neither prepares it, so they get the same script for that as dinit. Neither turns it off: when they end, the kernel stops the machine, and until then it counts here. rustysd was built with its usual settings, which leave control groups out. Of the init systems in Rust, rinit is not here: it only builds with an unfinished version of the compiler.
- **A dash** means that a system has no command for it, or none for all services at once.
- **Restarting** includes the stop. runit and s6 let a second pass before a service that has just started may start again.
- **Waiting is a choice.** After a crash bsys and systemd wait 100 ms before they start a service again, because unit files say so by default, so this test isn't counted as won or lost. dinit and runit don't. s6 and busybox wait a second. At the end of a machine s6 waits 3 s, busybox 2 s, dinit and runit 1 s for processes that may be left. bsys waits until none is left.
- **bsys learns.** From the second start on it asks the disk early for what the last start read. The very first start does without that.
- **The very first start makes keys for SSH.** That takes a random 0.15 to 0.3 s of computing, the same for all. The row below it has the keys made beforehand.
- **The end of the machine** comes right after the start in most rows. Two rows turn it off after it has run for a while.
- "never" means that the machine was still on after 90 s.

## Where bsys is behind (13 of 86)

- **Memory and disk:** runit (897 KB) and busybox (1,508 KB) use less memory with 20 services than bsys (2,150 KB); busybox (1,524 KB) uses less with 200 services (with or without kept output) than bsys (3,218–3,226 KB). On disk, runit (330 KB), dinit (480 KB), busybox (2,440 KB) and OpenRC (2,530 KB) are smaller than bsys (2,691 KB).
- **Start and runtime operations:** busybox makes fewer system calls during a 20-service start (2,207 vs 4,378), finishes the last of 20 services sooner on a slow disk (75 vs 122 ms after the kernel), and answers SSH sooner on a very first start with pre-generated keys (200 ms; dinit 226 ms, runit 229 ms vs bsys 287 ms). runit stops a single service faster with 20 services (4.2 vs 5.5 ms), and dinit restarts 200 services at once faster (155 vs 177 ms).
- **Real servers (earlier version):** on 2 processors, busybox (189 ms), dinit (193 ms) and runit (199 ms) answer SSH sooner than bsys (221 ms), dinit finishes all servers sooner (619 vs 877 ms), and systemd powers off faster (462 vs 625 ms). On the very first start, busybox (291 ms), dinit (326 ms) and runit (396 ms) answer SSH sooner than bsys (511 ms).

## Results

| Until SSH answers, ms from the kernel's start | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| SSH and nothing else | **532** | 1665 | **660** | **610** | **721** | 1753 | **572** | **663** | 1186 |
| 20 services | **410** | 1384 | 462 | 483 | 539 | 1591 | 444 | 1024 | 851 |
| 200 services | **463** | 1990 | 560 | 693 | 877 | 2417 | 518 | 5149 | 913 |
| 20 services, output not kept | **509** | 1726 | 598 | **562** | 584 | 1787 | 616 | 1215 | 966 |
| 200 services, output not kept | **538** | 2354 | 725 | 782 | 1105 | 2689 | 692 | 5985 | 1114 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **1021** | 2320 | 1267 | 1292 | 1660 | 2041 | **1074** | 1615 | 1644 |
| 20 services, 1 processor | **557** | 1867 | **575** | 656 | 894 | 1771 | **599** | 1387 | 1223 |
| 20 services, 2 processors | **503** | 1675 | **561** | 620 | 721 | 1376 | **582** | 1048 | 1165 |
| 20 services, 16 processors | **595** | 1655 | **651** | **657** | **743** | 1783 | **626** | 1233 | 1044 |
| 20 services, 512 MB of memory | **612** | 1914 | 673 | 746 | 909 | 1651 | 666 | 1384 | 1239 |
| 20 services, very first start | **1090** | 2277 | **1138** | **972** | **1257** | 2467 | **907** | 1803 | 1675 |
| the same, SSH's keys made beforehand | **806** | 1983 | **758** | **679** | **781** | 2106 | **732** | 1274 | 1238 |
| 20 services, after a power cut | **553** | 1700 | 620 | 660 | 819 | 1810 | 631 | 1206 | 1164 |
| 20 services and one that hangs in its start | **611** | 2067 | **739** | **647** | **815** | 2139 | **761** | 1499 | 1309 |

| Until SSH answers, ms after the kernel | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| SSH and nothing else | **86** | 1142 | 190 | 175 | 249 | 1328 | 142 | 190 | 761 |
| 20 services | **54** | 1016 | 104 | 129 | 179 | 1235 | 106 | 664 | 489 |
| 200 services | **122** | 1632 | 200 | 320 | 522 | 2068 | 158 | 4708 | 566 |
| 20 services, output not kept | **93** | 1248 | 168 | 153 | 198 | 1378 | 161 | 757 | 514 |
| 200 services, output not kept | **142** | 1919 | 277 | 311 | 636 | 2294 | 245 | 5602 | 726 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **536** | 1840 | 668 | 787 | 1224 | 1538 | 590 | 1163 | 965 |
| 20 services, 1 processor | **155** | 1446 | 174 | 241 | 495 | 1362 | 191 | 998 | 797 |
| 20 services, 2 processors | **94** | 1269 | 173 | 212 | 318 | 918 | 167 | 637 | 763 |
| 20 services, 16 processors | **54** | 1130 | 156 | 140 | 232 | 1313 | 121 | 699 | 464 |
| 20 services, 512 MB of memory | **121** | 1259 | 223 | 204 | 378 | 1236 | 184 | 855 | 786 |
| 20 services, very first start | **595** | 1767 | **538** | **549** | **812** | 1934 | **407** | 1170 | 1166 |
| the same, SSH's keys made beforehand | 287 | 1471 | **226** | **229** | 345 | 1620 | **200** | 821 | 811 |
| 20 services, after a power cut | **94** | 1226 | 173 | 201 | 352 | 1357 | 158 | 775 | 512 |
| 20 services and one that hangs in its start | **124** | 1507 | 220 | 178 | 378 | 1698 | 213 | 888 | 801 |

| Until the last service runs, ms from the kernel's start | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| 20 services | **391** | 1325 | 423 | 449 | 525 | 829 | **400** | 1003 | 1018 |
| 200 services | **443** | 1931 | 512 | 663 | 1197 | 2318 | 479 | 5101 | 880 |
| 20 services, output not kept | **473** | 1524 | **521** | **504** | **518** | 1121 | **528** | 1127 | 1123 |
| 200 services, output not kept | **521** | 2247 | 638 | 709 | 1125 | 2565 | 592 | 6028 | 1141 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **606** | 1985 | 864 | 884 | 1318 | 1343 | **548** | 1250 | 1314 |
| 20 services, 1 processor | **472** | 1681 | **505** | 589 | 889 | 1505 | **490** | 1283 | 1138 |
| 20 services, 2 processors | **468** | 1579 | **489** | 531 | 690 | 1177 | **470** | 1168 | 1099 |
| 20 services, 16 processors | **575** | 1594 | **598** | **612** | **689** | 1011 | **569** | 1167 | 1289 |
| 20 services, 512 MB of memory | **577** | 1784 | **592** | 621 | 855 | 1267 | **591** | 1409 | 1165 |
| 20 services, very first start | **576** | 2045 | 785 | 778 | 852 | 1720 | **599** | 1433 | 1284 |
| the same, SSH's keys made beforehand | **591** | 1805 | 649 | **602** | 715 | 1457 | **520** | 1151 | 1159 |
| 20 services, after a power cut | **516** | 1615 | **537** | 586 | 764 | 1077 | **537** | 1139 | 1170 |
| 20 services and one that hangs in its start | **557** | 1940 | **657** | **586** | **758** | 1392 | **640** | 1369 | 1214 |

| Until the last service runs, ms after the kernel | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| 20 services | **32** | 965 | 61 | 87 | 166 | 479 | 54 | 629 | 668 |
| 200 services | **105** | 1553 | 152 | 287 | 827 | 1954 | **105** | 4712 | 521 |
| 20 services, output not kept | **55** | 1104 | 98 | 95 | 137 | 706 | 73 | 710 | 709 |
| 200 services, output not kept | **124** | 1809 | 190 | 240 | 641 | 2171 | 152 | 5519 | 664 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | 122 | 1497 | 261 | 392 | 863 | 857 | **75** | 793 | 792 |
| 20 services, 1 processor | **69** | 1232 | 104 | 182 | 489 | 1100 | **70** | 898 | 711 |
| 20 services, 2 processors | **52** | 1165 | 94 | 128 | 268 | 781 | **64** | 723 | 697 |
| 20 services, 16 processors | **32** | 1068 | 88 | 85 | 173 | 526 | 65 | 651 | 708 |
| 20 services, 512 MB of memory | **69** | 1157 | 125 | 118 | 312 | 700 | 86 | 799 | 705 |
| 20 services, very first start | **108** | 1522 | 183 | 207 | 359 | 1187 | **84** | 822 | 799 |
| the same, SSH's keys made beforehand | **108** | 1371 | 161 | 152 | 279 | 1029 | **88** | 677 | 745 |
| 20 services, after a power cut | **59** | 1140 | 90 | 116 | 287 | 637 | 72 | 676 | 700 |
| 20 services and one that hangs in its start | **91** | 1419 | 134 | 113 | 334 | 977 | 112 | 817 | 737 |

| Until the machine is off, ms | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| SSH and nothing else | **107** | 303 | 1121 | 1543 | 3155 | 901 | 2113 | 197 | 4529 |
| 20 services | **98** | 309 | 1094 | 1109 | 3120 | 943 | 2084 | 723 | 4595 |
| 200 services | **112** | 697 | 1105 | 1631 | 3378 | 2882 | 2100 | 6125 | 7298 |
| 20 services, output not kept | **117** | 336 | 1114 | 1532 | 3153 | 1070 | 2100 | 1073 | 4633 |
| 200 services, output not kept | **126** | 650 | 1121 | 1639 | 3275 | 3339 | 2118 | 9686 | 7270 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **118** | 551 | 1147 | 1553 | 3215 | 1105 | 2125 | 1229 | 4478 |
| 20 services, 1 processor | **112** | 273 | 1089 | 1109 | 3178 | 1724 | 2087 | 1432 | 4532 |
| 20 services, 2 processors | **111** | 317 | 1115 | 1525 | 3171 | 1272 | 2109 | 1207 | 4602 |
| 20 services, 16 processors | **114** | 368 | 1137 | 1515 | 3168 | 910 | 2124 | 1100 | 4620 |
| 20 services, 512 MB of memory | **121** | 381 | 1133 | 1518 | 3173 | 1057 | 2112 | 1170 | 4538 |
| 20 services, very first start | **125** | 391 | 1156 | 1547 | 3184 | 1135 | 2126 | 1211 | 4526 |
| the same, SSH's keys made beforehand | **118** | 358 | 1138 | 1521 | 3164 | 1047 | 2119 | 839 | 4562 |
| 20 services, after a power cut | **127** | 398 | 1121 | 1528 | 3165 | 1092 | 2141 | 1233 | 4611 |
| 20 services and one that hangs in its start | **120** | 419 | never | 1510 | never | never | 2127 | 899 | 4595 |
| 20 services, after it has run for a while | **151** | 450 | 1143 | 1529 | 3229 | 1213 | 2129 | 1504 | 4499 |
| 200 services, after it has run for a while | **165** | 891 | 1182 | 1714 | 3509 | 3497 | 2125 | 13848 | 7200 |

| What a start with 20 services takes | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| processes started | **29** | 40 | 32 | 73 | 243 | 798 | 32 | 44 | 56 |
| system calls, with those of the services | 4378 | 37069 | 2897 | 8228 | 34874 | 82727 | **2207** | 7893 | 7384 |
| processor time, ms | **130** | 550 | **130** | 200 | 330 | 970 | **120** | 280 | 190 |

| While running, 20 services | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| memory of its processes, KB | 2150 | 15244 | 2858 | **897** | 2367 | 5365 | 1508 | 4196 | 5076 |
| its processes | 4 | 2 | **1** | 43 | 72 | 22 | **1** | **1** | **1** |
| processor time in 8 idle seconds, ms | **0** | **0** | **0** | 0.3 | **0** | **0** | **0** | **0** | **0** |
| wakeups in 8 idle seconds | **0** | **0** | **0** | 2 | **0** | **0** | **0** | **0** | **0** |
| a killed service runs again after, ms | 104 | 389 | **2.8** | 4.9 | 1007 | 133 | 1003 | 95 | 1003 |
| stop one, ms | 5.5 | 15.1 | 10.1 | **4.2** | 8.1 | 73 | - | 51 | - |
| start one, ms | **4.5** | 52 | 12.2 | **5.0** | 9.2 | 57 | - | 49 | - |
| stop all, ms | **7.9** | 22 | **7.8** | **9.0** | 37 | 242 | - | - | - |
| start all, ms | **21** | 111 | **28** | 502 | 85 | 192 | - | - | - |
| restart one, ms | **6.9** | 56 | 13.3 | 1007 | 1008 | 187 | - | 21 | - |
| restart all, ms | **42** | 174 | **35** | 1007 | 146 | 422 | - | - | - |

| While running, 200 services | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| memory of its processes, KB | 3218 | 18026 | 3218 | 7116 | 13188 | 34865 | **1524** | 4384 | 5620 |
| its processes | 4 | 2 | **1** | 403 | 612 | 202 | **1** | **1** | **1** |
| processor time in 8 idle seconds, ms | **0** | **0** | **0** | 0.4 | **0** | **0** | **0** | **0** | **0** |
| wakeups in 8 idle seconds | **0** | **0** | **0** | 2 | **0** | **0** | **0** | **0** | **0** |
| a killed service runs again after, ms | 106 | 386 | **3.3** | 5.2 | 1007 | 132 | 1003 | 73 | 1002 |
| stop one, ms | **6.1** | 14.9 | 13.0 | **4.8** | 7.8 | 84 | - | 38 | - |
| start one, ms | **5.7** | 48 | 9.3 | **5.1** | 9.7 | 70 | - | 43 | - |
| stop all, ms | **25** | 115 | **27** | 49 | 127 | 2440 | - | - | - |
| start all, ms | **116** | 857 | **108** | 460 | 447 | 1753 | - | - | - |
| restart one, ms | **8.0** | 62 | **11.2** | 1006 | 1008 | 175 | - | 81 | - |
| restart all, ms | 177 | 1525 | **155** | 1012 | 820 | 4231 | - | - | - |

| While running, 200 services, output not kept | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| memory of its processes, KB | 3226 | 17400 | 3222 | 2508 | 5304 | 34824 | **1524** | 4620 | 5608 |
| its processes | 4 | 2 | **1** | 203 | 211 | 202 | **1** | **1** | **1** |
| processor time in 8 idle seconds, ms | **0** | **0** | **0** | 0.4 | **0** | **0** | **0** | **0** | **0** |
| wakeups in 8 idle seconds | **0** | **0** | **0** | 2 | **0** | **0** | **0** | **0** | **0** |
| a killed service runs again after, ms | 105 | 389 | **2.9** | 4.9 | 1006 | 132 | 1003 | 77 | 991 |
| stop one, ms | **5.2** | 14.9 | 12.7 | **4.2** | 6.2 | 70 | - | 49 | - |
| start one, ms | **6** | 50 | 12.1 | 7.0 | 6.9 | 71 | - | 14.1 | - |
| stop all, ms | **23** | 90 | **35** | **34** | 178 | 2512 | - | - | - |
| start all, ms | **125** | 839 | **110** | 475 | 211 | 1729 | - | - | - |
| restart one, ms | **8.3** | 60 | 14.2 | 1006 | 1006 | 178 | - | 23 | - |
| restart all, ms | **139** | 1250 | **122** | 1017 | 388 | 4532 | - | - | - |

What the two things cost that most others leave out, a control group and a kept output for each service. The third column is bsys without both. These are from an earlier version:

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
| what a machine with it needs | 2,691 | 12,600 | 480 | **330** | 5,830 | 2,530 | 2,440 | 2,970 | 5,670 |

bsys is all of it: process 1, manager, log, search, logins with their module for PAM, devices, users, temporary files, network, start disk, and the part of dpkg. systemd is process 1, its executor, `journald`, `systemctl`, `journalctl`, `logind`, `tmpfiles`, `sysusers`, `udevadm` and the library that they share. dinit also needs the C++ library (2,600 KB). s6 is linked statically, and so are runit, busybox and bsys. busybox is all of its programs.

## The second set: real servers

These numbers are from an earlier version and have not been measured again. Everything above was also used to find out where bsys loses time, so it may fit those tests too well. This set is only looked at after a round of changes. Eleven servers of Debian start: SSH, nginx, redis, memcached, HAProxy, PostgreSQL and MariaDB, which count when they answer over their port, and cron, atd, chrony and rsyslog, which only run along. bsys and systemd read Debian's own unit files. rustysd and Horust are not in it yet. The others run the same commands, helper scripts and users from small scripts (`bench/vm/real.sh`), but without the protection that the unit files ask for, because they have none. Five rounds, all in turns, no server missing in any. The very first start was measured twice: the first time the disk had no keys for SSH and nothing that makes them, so SSH never came up under any of the seven, and that result is thrown away.

MariaDB is nearly always the last to answer, and its time varies by hundreds of milliseconds. Where the best lie within that, the order says nothing.

What it shows: the lead that bsys has at SSH in the small tests is gone here with 4 processors, and with 2 it is behind. On the slow disk it is clearly first at SSH. On the very first start SSH comes later than with the small ones, and why isn't known yet.

| Real servers: until SSH answers, ms from the kernel's start | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| eleven servers of Debian | **481** | 1499 | **460** | **485** | 539 | 1578 | 497 |
| the same, slow disk | **2066** | 3620 | 2456 | 2566 | 2888 | 2635 | 2671 |
| the same, very first start | 835 | 1861 | **657** | **726** | **731** | 1710 | **616** |
| the same, 2 processors | 564 | 1650 | **513** | **514** | 564 | 1521 | **529** |

| Real servers: until SSH answers, ms after the kernel | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| eleven servers of Debian | **129** | 1186 | **126** | 150 | 183 | 1228 | **132** |
| the same, slow disk | **1701** | 3283 | 2120 | 2205 | 2551 | 2301 | 2163 |
| the same, very first start | 511 | 1515 | **326** | **396** | 410 | 1387 | **291** |
| the same, 2 processors | 221 | 1296 | **193** | **199** | 234 | 1204 | **189** |

| Real servers: until all of them answer, ms from the kernel's start | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| eleven servers of Debian | **1254** | 2450 | **1188** | **1180** | **1216** | 1658 | **1316** |
| the same, slow disk | **4804** | 6285 | **4679** | **4877** | 5233 | 4959 | 5251 |
| the same, very first start | **1380** | 2877 | **1375** | **1332** | **1239** | 1793 | 1695 |
| the same, 2 processors | **1221** | 2318 | **907** | 1287 | 1283 | 1789 | 1261 |

| Real servers: until all of them answer, ms after the kernel | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| eleven servers of Debian | **927** | 2115 | **853** | **840** | **844** | 1288 | **940** |
| the same, slow disk | **4423** | 5918 | **4380** | **4506** | 4917 | 4632 | 4789 |
| the same, very first start | **970** | 2532 | **1031** | **986** | **880** | 1446 | 1372 |
| the same, 2 processors | 877 | 1958 | **619** | 944 | 977 | 1433 | 911 |

| Real servers: until the machine is off, ms | bsys | systemd | dinit | runit | s6 | openrc | busybox |
|---|---|---|---|---|---|---|---|
| eleven servers of Debian | **455** | 510 | 1737 | 1929 | 3405 | 936 | 2081 |
| the same, slow disk | **391** | 1280 | 1431 | 1543 | 3339 | 1101 | 2150 |
| the same, very first start | **520** | **579** | 1467 | 1935 | 3588 | 906 | 2091 |
| the same, 2 processors | 625 | **462** | 1632 | 1531 | 3490 | 1723 | 2087 |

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
- 4 processors, 2 GB of memory, Debian 13's cloud kernel 6.12, a virtual disk without a cache of its own. Each number is the median of 7 rounds, of 15 for the starts with 20 and with 200 services, and of 3 for the system calls. In a start all nine take turns. What happens while the services run was measured in three groups at the same time: bsys and systemd, then dinit, runit and rustysd, then the rest. The starts ran on one machine and the rest on a second one of the same size, and each row has all nine on the same machine. Nobody has started from a warm cache.
- Each virtual machine gets its memory before it starts. Without that, whole machines stood still for up to 0.4 s while the host looked for it. Handles on the services are opened before the order to stop them. Both were wrong in earlier versions of this page, so its numbers don't compare with those.
- The kernel's own start takes about 440 ms here and varies by more than 100 ms between boots, so "after the kernel" is the better one to compare.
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
| SSH and nothing else | **671** | 1555 | **640** | **648** | **730** | 1927 | **756** | **678** | 1310 |
| 20 services | **559** | 1675 | **621** | 647 | 852 | 1599 | 670 | 1322 | 1153 |
| 200 services | **581** | 2230 | 710 | 832 | 1155 | 2765 | 652 | 5688 | 1078 |
| 20 services, output not kept | **636** | 1888 | **687** | **612** | **710** | 1766 | **666** | 1337 | 1242 |
| 200 services, output not kept | **643** | 2307 | 943 | 762 | 1118 | 2751 | 733 | 5855 | 1216 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **1074** | 2319 | **1073** | **1221** | 1596 | 1940 | **1060** | 1568 | 1582 |
| 20 services, 1 processor | **578** | 1828 | 631 | 703 | 814 | 1737 | **590** | 1390 | 1064 |
| 20 services, 2 processors | **498** | 1635 | 618 | 622 | 776 | 1767 | 578 | 1249 | 1198 |
| 20 services, 16 processors | **789** | 2017 | **914** | 987 | 1245 | 2225 | 982 | 1491 | 1331 |
| 20 services, 512 MB of memory | **545** | 1663 | **654** | **643** | 771 | 1776 | **623** | 1174 | 1245 |
| 20 services, very first start | 1049 | 2033 | **836** | **910** | **991** | 2074 | **831** | 1581 | 1446 |
| 20 services, after a power cut | **507** | 1577 | **565** | **595** | **600** | 1636 | **507** | 1122 | 1088 |
| 20 services and one that hangs in its start | **552** | 1686 | **697** | **666** | 853 | 2101 | **682** | 1268 | 1165 |

| Until SSH answers, ms after the kernel | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| SSH and nothing else | **112** | 1123 | 156 | 203 | 226 | 1388 | 197 | 218 | 797 |
| 20 services | **108** | 1218 | 171 | 184 | 288 | 1253 | 193 | 835 | 634 |
| 200 services | **159** | 1835 | 268 | 375 | 711 | 2339 | 234 | 5314 | 631 |
| 20 services, output not kept | **120** | 1248 | 195 | 187 | 274 | 1337 | 184 | 814 | 807 |
| 200 services, output not kept | **176** | 1870 | 436 | 326 | 551 | 2322 | 279 | 5425 | 730 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **533** | 1883 | 673 | 789 | 1235 | 1532 | 589 | 1162 | 1226 |
| 20 services, 1 processor | **163** | 1405 | 217 | 276 | 389 | 1330 | **181** | 963 | 584 |
| 20 services, 2 processors | **114** | 1230 | 192 | 211 | 357 | 1330 | 177 | 779 | 789 |
| 20 services, 16 processors | **106** | 1298 | 209 | 258 | 415 | 1454 | 213 | 797 | 601 |
| 20 services, 512 MB of memory | **97** | 1232 | 219 | 221 | 298 | 1353 | 180 | 729 | 795 |
| 20 services, very first start | 603 | 1713 | **379** | **484** | 519 | 1669 | **376** | 1196 | 944 |
| 20 services, after a power cut | **87** | 1161 | 182 | 152 | 211 | 1240 | 135 | 668 | 558 |
| 20 services and one that hangs in its start | **120** | 1289 | 197 | 214 | 348 | 1494 | 183 | 880 | 614 |

| Until the last service runs, ms from the kernel's start | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| 20 services | **528** | 1590 | **546** | **571** | 805 | 1159 | **538** | 1237 | 1171 |
| 200 services | **564** | 2122 | **649** | 771 | 1462 | 2633 | **559** | 5686 | 1176 |
| 20 services, output not kept | **614** | 1778 | **614** | **537** | **628** | 1169 | **554** | 1232 | 1148 |
| 200 services, output not kept | **618** | 2229 | 841 | **690** | 1155 | 2671 | **621** | 5843 | 1261 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **700** | 1918 | **654** | 825 | 1235 | 1185 | **552** | 1180 | 1200 |
| 20 services, 1 processor | **492** | 1718 | 547 | 618 | 808 | 1447 | **482** | 1274 | 1158 |
| 20 services, 2 processors | **474** | 1564 | 530 | 550 | 757 | 1205 | **487** | 1364 | 1124 |
| 20 services, 16 processors | **762** | 1925 | **834** | **876** | 1157 | 1524 | **863** | 1452 | 1479 |
| 20 services, 512 MB of memory | **523** | 1576 | **554** | **559** | 671 | 1052 | **520** | 1149 | 1142 |
| 20 services, very first start | **609** | 1855 | **507** | **587** | 821 | 1406 | **515** | 1284 | 1244 |
| 20 services, after a power cut | **485** | 1507 | **503** | **543** | **584** | 949 | **436** | 1106 | 1112 |
| 20 services and one that hangs in its start | **533** | 1593 | **615** | **584** | 807 | 1701 | **578** | 1239 | 1351 |

| Until the last service runs, ms after the kernel | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| 20 services | **80** | 1128 | 97 | 115 | 242 | 669 | **83** | 725 | 707 |
| 200 services | **140** | 1671 | **198** | 328 | 1016 | 2229 | **140** | 5301 | 724 |
| 20 services, output not kept | **97** | 1152 | **117** | **111** | 199 | 674 | **96** | 764 | 724 |
| 200 services, output not kept | **155** | 1775 | 368 | 253 | 578 | 2209 | **167** | 5413 | 680 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | 156 | 1491 | 264 | 398 | 874 | 798 | **78** | 779 | 787 |
| 20 services, 1 processor | **87** | 1285 | 125 | 191 | 384 | 1031 | **74** | 857 | 722 |
| 20 services, 2 processors | **75** | 1148 | 111 | 131 | 326 | 765 | **70** | 876 | 695 |
| 20 services, 16 processors | **79** | 1216 | 128 | 146 | 328 | 761 | **106** | 758 | 729 |
| 20 services, 512 MB of memory | **77** | 1124 | 118 | 117 | 267 | 640 | **78** | 740 | 723 |
| 20 services, very first start | 154 | 1340 | 131 | 161 | 384 | 917 | **76** | 814 | 775 |
| 20 services, after a power cut | **69** | 1092 | **108** | **100** | 194 | 568 | **61** | 696 | 715 |
| 20 services and one that hangs in its start | 99 | 1164 | 111 | 121 | 302 | 1232 | **81** | 852 | 754 |

| Until the machine is off, ms | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| SSH and nothing else | **152** | 331 | 1129 | 1568 | 3149 | 1014 | 2099 | **178** | 4546 |
| 20 services | **135** | 361 | 1128 | 1526 | 3172 | 1072 | 2114 | 1217 | 4640 |
| 200 services | **149** | 769 | 1119 | 1485 | 3455 | 3328 | 2120 | 9748 | 7285 |
| 20 services, output not kept | **146** | 366 | 1132 | 1556 | 3148 | 1100 | 2124 | 1102 | 4558 |
| 200 services, output not kept | **198** | 616 | 1139 | 1674 | 3278 | 3269 | 2130 | 10543 | 7295 |
| 20 services, slow disk (25 MB/s, 400 requests/s) | **150** | 534 | 1123 | 1519 | 3153 | 1031 | 2119 | 993 | 4530 |
| 20 services, 1 processor | **127** | 317 | 1095 | 148 | 3176 | 1662 | 2084 | 1501 | 4614 |
| 20 services, 2 processors | **135** | 322 | 1137 | 1525 | 3175 | 1311 | 2109 | 1183 | 4546 |
| 20 services, 16 processors | **173** | 410 | 1148 | 1562 | 3231 | 1151 | 2164 | 1235 | 4642 |
| 20 services, 512 MB of memory | **145** | 351 | 1118 | 1521 | 3157 | 1161 | 2107 | 1227 | 4550 |
| 20 services, very first start | **152** | 364 | 1100 | 1541 | 3184 | 1073 | 2106 | 1202 | 4613 |
| 20 services, after a power cut | **135** | 371 | 1136 | 1158 | 3134 | 1055 | 2111 | 1045 | 4626 |
| 20 services and one that hangs in its start | **134** | 373 | never | 1544 | never | never | 2132 | 1163 | 4624 |

| What a start with 20 services takes | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| processes started | **30** | 39 | 32 | 73 | 243 | 799 | 32 | 44 | 56 |
| system calls, with those of the services | 4384 | 36526 | 2796 | 8209 | 31383 | 81581 | **2177** | 7679 | 6717 |
| processor time, ms | **170** | 700 | **170** | 230 | 410 | 1230 | **160** | 530 | 220 |

| While running, 20 services | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| memory of its processes, KB | 2135 | 15282 | 2854 | **893** | 2355 | 5350 | 1512 | 4200 | 5084 |
| its processes | 4 | 2 | **1** | 43 | 72 | 22 | **1** | **1** | **1** |
| processor time in 8 idle seconds, ms | **0** | **0** | **0** | 0.2 | **0** | **0** | **0** | **0** | **0** |
| wakeups in 8 idle seconds | **0** | **0** | **0** | 2 | **0** | **0** | **0** | **0** | **0** |
| a killed service runs again after, ms | 105 | 383 | **2.9** | 3.6 | 1007 | 132 | 1003 | 72 | 1002 |
| stop one, ms | **3.2** | 10.7 | 6.5 | **3.4** | 6.2 | 73 | - | 45 | - |
| start one, ms | 4.2 | 37 | 6.2 | **3.8** | 9.4 | 67 | - | 34 | - |
| stop all, ms | **5.5** | 13.8 | 7.2 | **6.0** | 22 | 221 | - | - | - |
| start all, ms | **12.7** | 101 | **18.8** | 501 | 52 | 172 | - | - | - |
| restart one, ms | **5.0** | 47 | 10.1 | 1005 | 1008 | 136 | - | 59 | - |
| restart all, ms | **16.6** | 124 | 24 | 1006 | 77 | 368 | - | - | - |

| While running, 200 services | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| memory of its processes, KB | 3211 | 17998 | 3222 | 7104 | 13136 | 34852 | **1524** | 4612 | 3616 |
| its processes | 4 | 2 | **1** | 403 | 612 | 202 | **1** | **1** | **1** |
| processor time in 8 idle seconds, ms | **0** | **0** | **0** | 0.5 | **0** | **0** | **0** | **0** | **0** |
| wakeups in 8 idle seconds | **0** | **0** | **0** | 2 | **0** | **0** | **0** | **0** | **0** |
| a killed service runs again after, ms | 104 | 388 | **2.8** | 3.9 | 1007 | 132 | 1003 | 56 | 1002 |
| stop one, ms | 4.0 | 12.9 | 6.3 | **3.2** | 6.7 | 71 | - | 40 | - |
| start one, ms | **3.5** | 38 | 7.7 | **4.3** | 10.0 | 61 | - | 36 | - |
| stop all, ms | **13.8** | 74 | **16.7** | 28 | 133 | 2390 | - | - | - |
| start all, ms | **77** | 731 | **76** | 485 | 460 | 1666 | - | - | - |
| restart one, ms | **5.0** | 47 | 9.1 | 1006 | 1010 | 174 | - | 44 | - |
| restart all, ms | **104** | 1235 | **99** | 1007 | 671 | 4177 | - | - | - |

| While running, 200 services, output not kept | bsys | systemd | dinit | runit | s6 | openrc | busybox | rustysd | horust |
|---|---|---|---|---|---|---|---|---|---|
| memory of its processes, KB | 3227 | 17410 | 3214 | 2496 | 5316 | 34818 | **1524** | 4388 | 5620 |
| its processes | 4 | 2 | **1** | 203 | 211 | 202 | **1** | **1** | **1** |
| processor time in 8 idle seconds, ms | **0** | **0** | **0** | 0.4 | **0** | **0** | **0** | **0** | **0** |
| wakeups in 8 idle seconds | **0** | **0** | **0** | 2 | **0** | **0** | **0** | **0** | **0** |
| a killed service runs again after, ms | 104 | 383 | **2.9** | 3.7 | 1005 | 132 | 1002 | 50 | 997 |
| stop one, ms | **4.5** | 12.1 | 8.4 | **4.0** | **5.1** | 59 | - | 31 | - |
| start one, ms | **4.0** | 45 | 8.0 | **4.8** | **4.6** | 56 | - | 14.8 | - |
| stop all, ms | **17.5** | 72 | **25** | 29 | 116 | 2129 | - | - | - |
| start all, ms | **80** | 636 | **88** | 485 | 164 | 1519 | - | - | - |
| restart one, ms | **4.9** | 40 | 8.5 | 1007 | 1005 | 173 | - | 23 | - |
| restart all, ms | **105** | 914 | **104** | 1008 | 275 | 3388 | - | - | - |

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
| what a machine with it needs | 2,689 | 12,600 | 480 | **330** | 5,830 | 2,530 | 2,440 | 2,970 | 5,670 |

bsys is all of it: process 1, manager, log, search, logins with their module for PAM, devices, users, temporary files, network, start disk, and the part of dpkg. systemd is process 1, its executor, `journald`, `systemctl`, `journalctl`, `logind`, `tmpfiles`, `sysusers`, `udevadm` and the library that they share. dinit also needs the C++ library (2,600 KB). s6 is linked statically, and so are runit, busybox and bsys. busybox is all of its programs.

## The second set: real servers

These numbers are from an earlier version and have not been measured again. Everything above was also used to find out where bsys loses time, so it may fit those tests too well. This set is only looked at after a round of changes. Twelve servers of Debian start: SSH, nginx, redis, memcached, HAProxy, PostgreSQL and MariaDB, which count when they answer over their port, and cron, atd, chrony and rsyslog, which only run along. bsys and systemd read Debian's own unit files. rustysd and Horust are not in it yet. The others run the same commands, helper scripts and users from small scripts (`bench/vm/real.sh`), but without the protection that the unit files ask for, because they have none. Five rounds, all in turns, no server missing in any. The very first start was measured twice: the first time the disk had no keys for SSH and nothing that makes them, so SSH never came up under any of the seven, and that result is thrown away.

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

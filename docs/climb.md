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
| last of 200 | unit files were read one by one from a cold disk, 400 requests | they lie in one file for the next start, and count only while size, times and inode of the real ones are the same | 105 to 91 (200 services), with the next two |
| SSH | programs and libraries came from the disk when they were first touched | the second start learns what was read, and from then on the disk is asked for it at once | SSH 85 to 67 |
| last of 200 | groups and pipes were made only when a service's turn came | they are made while the start waits for something else | |
| last of 200 | after each new process the manager copied its memory pages again, one by one, as it wrote its notes | all processes of a wave are made first, the notes follow | 95 to 80 (200 services), better in 10 of 12 rounds |
| memory | every new process touched the program in 20 places far apart | functions that run together lie side by side, from a trace of a real start (`build/order.sh`) | 20 page faults to 3. Memory with 200 services 4.2 to 3.3 MB, with 20 3.3 to 2.2 |
| slow disk | the read-ahead asked for 14 MB at once, and everything else stood in line behind it | piece by piece, and only what was really touched | last service 451 to 130, SSH 663 to 514 |

| whole Debian, SSH | looking at all devices took 0.4 ms for each: rules asked for files that a device doesn't have, 465,000 times | the names in each device's folder are remembered, and rules that can't fit a kind of device are left out | 1.73 to 1.70 s |
| whole Debian, SSH | drivers loaded one after the other, after everything else | the kernel's list of missing drivers is read first, and four processes load them | with the row above |
| whole Debian, SSH | Debian's start disk: 18 MB to unpack, shell scripts, and a wait for every driver | a start disk of our own, 9 MB unpacked, which waits only for the root folder | 1.70 to 1.21 s |
| whole Debian, SSH | `networking.service` waited 0.4 s for every driver of the machine, then `dhclient` and its scripts took 0.1 s | a network setup of our own, which reads the same file and waits only for the card | 1.21 to 0.79 s |
| size on disk | Blood asks for speed everywhere and inlines 880 functions wherever they are called | what doesn't work through long texts is compiled for size (`build/small.py`), same functions are kept once, and `systemctl` lies side by side too | program 3,716 to 2,653 KB |
| memory | the same | the same | whole Debian 4,092 to 3,547 KB. SSH the same: 0.93 and 0.88 s, 10 starts each in random order. Log searches, devices and short calls the same |
| logins | `pam_systemd.so` (587 KB) needs D-Bus and speaks to it for each login | a module of our own (107 KB) with a door of its own | a login has its session without D-Bus too |
| slow disk | less code has to come from the disk | the same | last service 136 to 107, better in 11 of 12 rounds. SSH 510 to 493, in 12 of 12. 20 and 200 services on a fast disk: no difference in 12 rounds |
| SSH beside a service that hangs in its start | a start counted as over only when every service was up, or after 33 s. Until then nothing was learned for the next start, so that one had no read-ahead | it is over too when no service waits for its turn anymore, 5 s after the start at the earliest | SSH 166 to 66 and 57 in two series of 6 rounds, better in 12 of 12 (busybox 109). The last service 84 and 73 to 50 and 42, in 10 of 12. One round of each series was slow, with SSH after 180 and 196 |
| stop all of 200 | after a service's last process, its group's state and list of processes were read, and its folder looked at, before it was removed | the kernel removes a group only when it's empty, so one call does it all, unless `ExecStopPost=` still has to run in it | 16.2 to 13.4 ms, faster in 14 of 14 rounds. Starting, and stopping one: no difference |
| 200 services at once | the manager was ready to go on but stood in line for a processor, for longer than it worked: its own new processes pushed it aside | it runs with precedence (nice -20), and the kernel gives each process that it starts the usual priority again | start all 110 to 82 ms, faster in 16 of 16 rounds, restart all 165 to 125 in 15 of 16, stop all 24 to 19 in 13 of 16. The first start of a new disk: SSH sooner in 12 of 16. With one processor the last service sooner in 12 of 16. 20 services, and a slow disk in 84 rounds: no difference |
| size on disk, memory | 8,000 places free a text with the same 40 bytes of code, and Blood's runtime carries a profiler and checkers that nothing turns on | the linker moves what many functions have in common into functions of its own (LLVM's outliner), each beside the first that needs it. The unused parts of the runtime are left out, and the order of functions is new | program 2,773 to 2,493 KB, process 1 124 to 66 KB, memory with 20 services 2,170 to 2,031 KB. In 10 rounds in turns: SSH on the slow disk 543 to 526 ms, in 10 of 10. One processor, last service 75 to 61, in 8 of 10. 20 and 200 services: no difference |
| stop all of 200 | the manager opened the list of processes in each group before it sent a signal, and the signal to go on, sent after the one to end, waited for the dying process. Process 1 woke the manager for each one that ended | the main process gets its signal first. The others follow within 5 ms, if the group isn't empty by then. The signal to go on comes first. Process 1 tells up to 64 ends at once | 18.9 to 13.8 ms in turns on the same cores, better in 4 of 4 machines (dinit 14.4) |
| stop, start and restart one | `systemctl` gathered facts about the machine that only other commands need, and asked for its words one by one, each time with a page from the kernel | facts only for who needs them, all words at once | 96 system calls to 17, with 200 names 297 to 61 |
| memory | the log kept 64 KB for reading, zeroed and therefore in memory for good, though at rest it reads nothing | 4 KB at rest, 64 while there is much to read or a message has to fit | the log's own memory 120 to 60 KB. 2,000,000 lines from one service: all there, in the same time (3 runs each in turns) |
| every start | making the root writable waits 21 to 30 ms until the kernel has seen a quiet moment of all processors (an RCU grace period), and all services wait for it | `/sys/kernel/rcu_expedited` is on until the start is over, and again when the machine ends. Where somebody has set it already, it stays as it is | last service after the kernel, in 16 to 32 starts each in turns, with the next two rows: 20 services 97 to 64 ms (busybox 83), 200 services 163 to 146 (182), slow disk 148 to 117 (74) |
| very first start | while bsys learns what a start needs, it lowers the disk's read-ahead. It did that in `queue/read_ahead_kb`, and a write there stops the disk for everybody for 18 to 31 ms | the same number in `bdi/read_ahead_kb`, which stops nothing | last service 127 to 106 ms, together with the rows around it 138 to 86 (busybox 81). SSH: no difference beyond the noise |
| very first start | 60 small files and folders were read one after the other, each a wait for the disk | helpers read them side by side before the manager needs them, only when there is no list yet | 106 to 91 ms |
| memory | short lists keep room to grow: one with a single command takes 295 bytes instead of 103 | exact copies once a unit is loaded, and of the relations between units when the start is over. A new order of functions | manager, log, keeper and process 1 with their code, in 3 rounds in turns: 200 services 3,114 to 3,030 KB, 20 services 1,994 to 1,966. Starts the same in 24 and 32 each |

## Tried and undone, or not worth it

- **What the size step costs:** unpacking the kernel's package takes 9% more processor time (3.8 to 4.2 billion cycles, with fewer instructions but more mispredicted jumps). Two other packages take the same time as before. Leaving more functions fast didn't bring it back.
- **Several helpers that make the processes of a wave side by side:** in a small test in C 62 to 38 ms for 200, but in bsys nothing (87, 82 and 87 ms with one, four and four without precedence). All processors are busy anyway while 200 services start.
- **`clone3` with shared memory** (like `vfork`), in a small test in C in a machine like the one of the benchmark: 41 to 48 ms for 200 instead of 50 to 62, but only with four helpers. With one it takes twice as long. It needs assembly.
- **Larger pieces while bsys learns what a start reads** (32 and 64 KB instead of 16): SSH on the very first start stays the same (342, 330 and 370 ms, 36 starts each), but later starts on a slow disk get slower, 540, 578 and 638 ms.
- **Reading ahead only once the manager has its plan:** on a slow disk the last service comes sooner, 121 to 110 ms, but SSH later, 537 to 551 (36 starts each). That is outside its spread, so it isn't worth it.
- **Fetching the code of `systemctl` when the start is over:** the first call takes the same (stop one of 20: 5.0 and 4.6 ms, between 2 and 26).
- **Asking for our own program in one piece on the very first start:** no difference (99 and 95 ms, 28 starts each).
- **The read-ahead at the lowest priority when there is one processor:** no difference in 24 starts each in turns (last service 78 and 76 ms, SSH 146 and 142).
- **The program's own pages first in the list that is read ahead:** no difference on the slow disk (140 and 144 ms, SSH 529 and 534).
- **Collecting restarts for up to 2 ms, to make them in larger waves:** no difference (114 and 104 ms).
- **Keeping the group during a restart**, measured again: 82 and 86 ms, within the noise.
- **No small read-ahead while the very first start is learned from:** that start stays the same (SSH 330 and 329 ms), but later ones on a slow disk get slower, 551 to 701 ms, because the list then holds much more than was needed.
- **Lists of rare settings that all units share**, to save 2 KB for each unit: Blood copies them, nothing is shared.
- **Freeing texts with one call that also clears them**, after the optimizer instead of before it: another 15 KB, for 90 lines that read LLVM's text.
- **A fresh manager after the start:** it needs as much memory as the one that did the start (212 KB of its own against 260 with 20 services, 1,228 against 1,332 with 200).
- **Giving code pages back after the start:** the number would fall, but the memory isn't really gone: the kernel can take such pages back anyway.

- **Making processes without copying memory** (`vfork`): the manager would stand still until each program is loaded, about 0.3 ms, longer than the copy takes. It also needs assembly for `clone3`.

- **Keeping a service's control group during a restart:** making and removing 200 groups takes 5 ms together, of about 50. Too little for what it would complicate, such as old counters.
- **Real-time priority for the manager** instead of nice -20: starting 200 services would take another 10% less. On a machine with one processor a long task of the manager would then hold up everybody.
- **A piece of memory of each size, kept so that musl doesn't fetch and return 64 KB:** 10 us less in each new process, for 96 KB of memory.

## What limits the rows now

- **The last service, 20 services:** about 35 of the 45 ms go by until the kernel has tested its own checksum code, which a writable ext4 needs. All of them wait for that.
- **200 services:** half of what bsys does for each is the kernel making a control group and a process. busybox makes no group.
- **Back after a crash:** the 100 ms are the default of `RestartSec=` in unit files.

- **Memory with 20 plain services:** 1.5 of the 2.2 MB are code. Only 0.9 MB of that was ever used. The rest is there because the kernel maps up to 64 KB around each page that is needed, if they are in its cache already. At rest no code is used at all. `bsys keep`, which only holds files open and sleeps, counts for 0.35 MB of it.

## Next

The rows that bsys lost in the round of all nine with seven rounds each, the furthest behind first.

1. Size on disk: 2.7 MB against 0.33 of runit.
2. Memory: 2.2 MB with 20 services against 0.9 of runit, 3.2 with 200 against 1.5 of busybox.
3. System calls of a start: 4,378 against 2,207 of busybox.
4. The last service on a slow disk, 122 ms after the kernel against 75 of busybox. About 15 single looks at the places where unit files, generators and settings may lie take 2.5 ms each there. Without them bsys would miss a change; busybox reads one file.
5. SSH on the very first start with its keys made beforehand, 287 ms against 200 of busybox.
6. Restarting 200 services at once, 177 ms against 155 of dinit, and stopping one of 20, 5.5 against 4.2 of runit.

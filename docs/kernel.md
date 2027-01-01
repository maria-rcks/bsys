# What bsys asks of the kernel

Written for the kernel bernel, January 1, 2027. A service whose unit asks for a protection gets it, or it doesn't start and the journal says which setting failed and why. So each call below that a kernel doesn't have keeps services from starting.

The calls were recorded, not guessed: bsys started all 1,930 services of Debian 13's packages on Linux, each with its own settings and `/usr/bin/true` as its program, under `strace`. 1,926 of them got as far as their program. (Eleven of these forbid `/usr/bin/true` itself with `NoExecPaths=`. Two were tried under systemd and end the same way.) Of the other four, two stop under systemd as well, because their folder is missing in this test. The last two forbid rights that don't exist (`CAP_MAC_*`, `CAP_SYS_BPF`) and were refused in this run. Since then bsys starts them: it takes the first as a pattern and names the second in the journal. 479 services need something that bernel's `main` (`2512fb1`) doesn't have. The sums are worked out from the recorded calls and bernel's source. The sums of the steps are worked out. Only the one for today's bernel was run there, see below. Whether a program itself runs is another question.

## What ran on bernel

bernel `a8d2db6`, January 1, 2027, in QEMU with Debian 13 and bsys as process 1. One command runs every check that makes sense there, in four minutes on four processors, and ends with what starts and what is refused:

    VM_KERNEL=bernel/out/bernel check/all.sh IMAGES ARCHIVE

`ARCHIVE` comes from `check/archive.py`. Without it the list of Debian's services is left out. A single check runs with `VM_KERNEL=bernel/out/bernel check/vm.sh IMAGES bsys check/asked.sh 60`. The command says "SOMETHING IS WRONG" as long as bernel lacks something: the lines before it are the list.

- **1,482 of Debian's 1,930 services start**, each with its own settings and `/usr/bin/true` as its program. On Debian's kernel it is 1,917. (11 of the other 13 forbid `/usr/bin/true` itself, and two want a folder that is missing here.) 1,480 were worked out for step 2 of the table below.
- **With `X-BsysUnprotected=yes` all but 51 start.** 48 of these have a user or folders that need mount namespaces, and three want real-time scheduling.
- **The journal names a reason for all 448.** The first one that bsys meets is counted here, and many lack more than one:

| Services | What is missing first |
|---|---|
| 231 | mount namespaces |
| 92 | BPF programs for devices: 34 with a device list of their own, 58 with `PrivateDevices=` and too many rights to do without |
| 68 | a host name of its own |
| 21 | network namespaces |
| 19 | BPF programs for addresses |
| 11 | IPC namespaces |
| 4 | filters |
| 2 | real-time scheduling |

| Check | On bernel | What differs |
|---|---|---|
| `escape.py` | 7 of 75 ways to lock in start | 15 ways out, see below. They are bernel's |
| `asked.sh` | 49 of 53 | no control groups `cpuset` and `io` (3), no `SCHED_RESET_ON_FORK`: without it bsys's manager doesn't put itself before its services, because they would inherit that |
| `broken.sh`, `logins.sh` | 20 of 21, 23 of 26 | `rsyslog` and `e2scrub_reap` stay off, and nginx takes ten seconds to stop |
| `paths.sh`, `power.sh` | 14 of 14, 8 of 8 | |
| `tools.sh` | 47 of 49 | no `/proc/sys/kernel/panic`, and no devices without `/sys` |
| `unsafe.sh` | 14 of 19 | needs mount namespaces |
| `packages.sh` | at and postgresql run | haproxy, mariadb, memcached and redis are refused. The packages themselves install and go |

**What bernel lets through and Linux doesn't.** A root process without any rights can read `/proc/1/environ` and go through `/proc/1/root`, to the disk's device too. It reads `maps` and lists `fd` of other processes as well. Linux asks for all rights that the other process has, or CAP_SYS_PTRACE. Such a process can also make control groups at the top, because bernel gives that folder the mode 755 where Linux has 555. So `CapabilityBoundingSet=` and `SecureBits=` hold less there than they say.

**What else differs.** nginx starts, but without its workers, and answers nobody: `ioctl(FIOASYNC)` on its sockets gives ENOTTY. There is no `/sys/class`, so bsys doesn't look at devices, and the card keeps the name `eth0`. For a file that asks for `ens3` the journal names both, and the start goes on without the net. The test image changes that line by itself.

## Starting a service all the same

`X-BsysUnprotected=yes` in a service's own drop-in, `/etc/systemd/system/NAME.service.d/allow.conf`, lets it start without what the kernel refuses:

    [Service]
    X-BsysUnprotected=yes

- **Only what is refused is left out**, and the journal names each setting at each start. A process of its own tries everything first, and what works there stays in place. On bernel a service with `User=`, `NoNewPrivileges=`, `CapabilityBoundingSet=` and `ProtectSystem=strict` loses only the last.
- **Settings that need the same call go together.** Without mount namespaces these are all that change the view of the files. Without filters these are all filters.
- **It never drops who a program runs as or what it works with**: users, groups, `DynamicUser=`, ambient rights, `RootDirectory=`, `BindPaths=`, `TemporaryFileSystem=` and the service's own folders. Such a service stays off.
- **On a kernel that has everything the line changes nothing**, but for the protections bsys itself can't give.

## How many services start, step by step

| Step | What the kernel can do then | Services that start |
|---|---|---|
| at `2512fb1` | users, groups, limits, `umask`, no new rights, rings of keys | 1,447 |
| 1 | real `nosuid`, `nodev`, `noexec` | 1,447 |
| 2, `a8d2db6` is here | single capabilities, bounding and ambient set, securebits | 1,480 |
| 3 | mount and user namespaces | 1,613 |
| 4 | PID, IPC and network namespaces | 1,617 |
| 5 | seccomp | 1,672 |
| 6 | Landlock | 1,672 |
| **not in the plan** | | |
| 7 | a host name of its own (UTS namespace) | 1,697 |
| 8 | BPF programs for devices on a control group | 1,893 |
| 9 | BPF programs for addresses on a control group | 1,922 |
| 10 | control group namespace | 1,923 |
| 11 | real-time scheduling | 1,926 |

- **Step 1 adds no service, and the later steps are worth less without it.** A kernel that accepts the three flags and ignores them, as bernel did at `2512fb1`, can't be noticed. Every mount it makes for a service relies on them.
- **Step 8 is the largest single gain.** `PrivateDevices=`, which 190 services use, also means `DevicePolicy=closed`, and that is a BPF program. Right after step 5, without step 7, it brings 99 services. The host name alone brings 25. Both together bring 221.
- **`PrivateDevices=` doesn't wait for step 8 any more.** When `bpf()` answers ENOSYS, EINVAL or EOPNOTSUPP for a device program, bsys keeps the promise with what it has already: a `/dev` of its own with the harmless devices, `nodev` on every other mount, and no right to make nodes. For that the kernel needs mount namespaces, a recursive `mount_setattr(MOUNT_ATTR_NODEV)`, and `mount(MS_REMOUNT | MS_BIND)` that sets a mount's own flags and can take `nodev` away again. `nodev` has to hold for paths through `/proc/PID/root` as well, by the flags of the mount that is reached. It covers 128 of the 190 services. The journal says so at each start. Refused are programs with CAP_SYS_ADMIN or CAP_SYS_PTRACE, which could mount devices or reach them through another process, those with a device list of their own, and users in a group such as `disk`. A service with its own user also loses these two rights from its bounding set. The sums in the tables here don't count this.
- **Most services need several steps at once.** That is why 3 and 5 look small although 437 and 299 services use them.
- **bsys uses neither PID namespaces nor Landlock.** No service here asks for a PID namespace. Programs may use either themselves.

## Setting by setting

"Services" counts those whose file sets it to something other than off. A setting can need more than one step, and then the service waits for the last of them. Every service also calls `setsid`, `umask`, `keyctl(KEYCTL_JOIN_SESSION_KEYRING)` and `chdir`.

| Setting | Services | Calls | Steps |
|---|---|---|---|
| `User=` | 680 | `setgroups`, `setresgid`, `prctl(PR_SET_KEEPCAPS)`, `setresuid` | today |
| `Group=`, `SupplementaryGroups=` | 445, 13 | `setgroups`, `setresgid` | today |
| `Limit...=` | 285 | `setrlimit`, and `getrlimit` when it fails | today |
| `StateDirectory=`, `RuntimeDirectory=` and the like | 322 | `mkdir`, `chmod`, `chown` | today |
| `NoNewPrivileges=` | 187 | `prctl(PR_SET_NO_NEW_PRIVS)`, read back with `PR_GET_NO_NEW_PRIVS` | today |
| `UMask=` | 48 | `umask`, twice, to read it back | today |
| `KeyringMode=` | 12 | `keyctl(KEYCTL_JOIN_SESSION_KEYRING)`. "Not implemented" is the one error that only leads to a line in the journal | today |
| `CPUSchedulingPolicy=idle`, `batch` | 16 | `sched_setscheduler` | today |
| `CapabilityBoundingSet=` | 131 | for each right that goes `prctl(PR_CAPBSET_DROP)`, read back with `PR_CAPBSET_READ` | 2 |
| `AmbientCapabilities=` | 70 | `prctl(PR_SET_KEEPCAPS)` that works, `capset` with single rights, `prctl(PR_CAP_AMBIENT, RAISE)`, read back with `IS_SET` | 2 |
| `SecureBits=` | 4 | `prctl(PR_SET_SECUREBITS)`, read back with `PR_GET_SECUREBITS` | 2 |
| all settings with a mount namespace | | `unshare(CLONE_NEWNS)`, then `mount("/", MS_REC\|MS_SLAVE)`, and `/proc/self/mountinfo` to read | 3 |
| `PrivateTmp=` | 300 | `mount(MS_BIND\|MS_REC)` on `/tmp` and `/var/tmp` | 1, 3 |
| `ProtectSystem=` | 288 | `mount(MS_BIND\|MS_REC)` of a folder on itself, `mount_setattr(AT_RECURSIVE)` that sets read-only. With `strict` on `/`, and then clears it again for `/dev`, `/proc`, `/sys` and what stays writable | 3 |
| `ProtectHome=` | 251 | `yes`: an empty read-only `tmpfs` with `mode=000,size=4k`. `read-only`: as `ProtectSystem=` | 1, 3 |
| `ReadOnlyPaths=`, `ReadWritePaths=` | 23, 74 | bind and `mount_setattr(AT_RECURSIVE)`, set or cleared | 3 |
| `InaccessiblePaths=` | 19 | a folder: the empty `tmpfs`. A file: `mknod` or an empty file, bound over it, and `mount_setattr` with read-only, `nodev`, `noexec` | 1, 3 |
| `NoExecPaths=`, `ExecPaths=` | 11, 11 | bind and `mount_setattr` that sets or clears `noexec` | 1, 3 |
| `BindPaths=`, `BindReadOnlyPaths=`, `TemporaryFileSystem=` | 5, 1, 1 | bind, `tmpfs`, `mount_setattr` | 3 |
| `PrivateMounts=` | 18 | only the namespace | 3 |
| `ProtectControlGroups=yes` | 200 | `mount_setattr` on `/sys/fs/cgroup` | 3 |
| `ProtectControlGroups=strict` | 1 | also `unshare(CLONE_NEWCGROUP)`, a new `cgroup2`, and `mount(MS_MOVE)` | 3, 10 |
| `ProtectKernelTunables=` | 178 | binds and `mount_setattr` on `/sys`, `/proc/sys` and single files of `/proc`, two of them hidden | 1, 3 |
| `ProtectProc=`, `ProcSubset=` | 68, 11 | a new `proc` with `hidepid=noaccess`, `invisible` or `ptraceable`, and `subset=pid` | 1, 3 |
| `PrivateUsers=` | 41 | `unshare(CLONE_NEWUSER)`. A helper made before with `clone3` writes `uid_map` and `gid_map` from outside. `pipe2`, `wait4` | 3 |
| `PrivateIPC=` | 12 | `unshare(CLONE_NEWIPC)` and, where `/dev/mqueue` is mounted, a new `mqueue` | 1, 3, 4 |
| `PrivateNetwork=` | 40 | `unshare(CLONE_NEWNET)`, `lo` switched on, a new `sysfs` and a new `cgroup2` | 1, 3, 4 |
| `RestrictRealtime=` | 166 | `seccomp(SECCOMP_SET_MODE_FILTER)`, a filter that compares an argument | 5 |
| `LockPersonality=` | 159 | the same | 5 |
| `MemoryDenyWriteExecute=` | 154 | the same, on the protection bits of `mmap`, `mprotect`, `pkey_mprotect` and the flags of `shmat` | 5 |
| `RestrictAddressFamilies=` | 136 | the same, on the first argument of `socket` | 5 |
| `RestrictNamespaces=` | 133 | the same, on the flags of `clone`, `unshare` and `setns` | 5 |
| `RestrictSUIDSGID=` | 107 | the same, on modes, two filters | 5 |
| `SystemCallArchitectures=` | 116 | a filter on the architecture alone | 5 |
| `SystemCallFilter=` | 110 | a filter on the number, about 500 steps long | 5 |
| any filter with `User=` | 108 | also `capset` that leaves only `CAP_SYS_ADMIN` until the filter is loaded | 2, 5 |
| `ProtectClock=` | 116 | bounding set and a filter | 2, 5 |
| `ProtectKernelModules=` | 188 | bounding set, a hidden folder and a filter | 1, 2, 3, 5 |
| `ProtectKernelLogs=` | 144 | bounding set, two hidden devices and a filter | 1, 2, 3, 5 |
| `DynamicUser=` | 43 | `ProtectSystem=strict`, `ProtectHome=read-only`, `PrivateTmp=`, `NoNewPrivileges=` and `RestrictSUIDSGID=` together | 1, 2, 3, 5 |
| `ProtectHostname=` | 146 | `unshare(CLONE_NEWUTS)`, two read-only files in `/proc/sys/kernel` and a filter | 3, 5, **7** |
| `PrivateDevices=` | 190 | a `tmpfs` with `mknod` of 7 devices, moved to `/dev`. Bounding set, a filter, and the device program of `DevicePolicy=closed` | 1, 2, 3, 5, **8** |
| `DevicePolicy=`, `DeviceAllow=` | 46, 30 | `bpf(BPF_PROG_LOAD)` of type `CGROUP_DEVICE`, `bpf(BPF_PROG_ATTACH)` at `BPF_CGROUP_DEVICE` with `BPF_F_ALLOW_MULTI` | **8** |
| `IPAddressDeny=`, `IPAddressAllow=` | 30, 1 | the same with two programs of type `CGROUP_SKB`, at `INET_INGRESS` and `INET_EGRESS` | **9** |
| `CPUSchedulingPolicy=fifo`, `rr` | 3 | `sched_setscheduler` with a priority | **11** |
| `AppArmorProfile=` | 1 | `/proc/self/attr/exec`. The one unit says that it may be missing | none |
| `SELinuxContext=` | 1 | named in the journal as not applied | none |

`Nice=` (35), `IOSchedulingClass=` (31) and `OOMScoreAdjust=` (40) are no protections: when their calls fail, the service starts anyway.

## Details that are easy to miss

- **Saying yes and doing nothing is the worst answer.** What bsys can read back, it reads back. It can't do that for mount flags.
- **Filters are classic BPF.** They use loads of 32-bit words from `seccomp_data`, `and`, jumps, and the comparisons `==`, `>=` and "has one of these bits". The answers are allow, an error number, log, and the end of the process. Several filters on one process add up, and the strictest answer counts.
- **The programs for devices and addresses need no maps.** They are short, run only forwards, and read their context and a little of the stack. The ones for addresses call one helper, `bpf_skb_load_bytes`.
- **`mount_setattr` is needed, not only `mount(MS_REMOUNT)`**, because it changes everything below a folder in one call.
- **Linux refuses the same file system twice at the same place (`EBUSY`)**, so bsys mounts `cgroup2` elsewhere and moves it.
- **`/proc/devices`** is read for `DeviceAllow=char-...`.

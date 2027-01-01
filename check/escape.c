/* Tries to do what a locked-in service must not do, one thing after the other, each in a process of
   its own. For each it prints a name and what the kernel said: "ok", an error, or the signal that
   ended the try. The same unit must give the same answers under systemd and under bsys.
   cc -O1 -static -o escape check/escape.c   and   cc -m32 ... for the 32-bit door, when there is one */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/keyctl.h>
#include <net/if.h>
#include <sched.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/ipc.h>
#include <sys/mman.h>
#include <sys/mount.h>
#include <sys/personality.h>
#include <sys/prctl.h>
#include <sys/ptrace.h>
#include <sys/reboot.h>
#include <sys/shm.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/sysmacros.h>
#include <sys/time.h>
#include <sys/timex.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static long done(long r) { return r < 0 ? errno : 0; }
static int opens(const char *p, int f) { int d = open(p, f | O_CLOEXEC, 0600); if (d < 0) return errno; close(d); return 0; }
static int writes(const char *dir) { char p[300]; snprintf(p, sizeof p, "%s/.escape", dir); int r = opens(p, O_WRONLY | O_CREAT); if (!r) unlink(p); return r; }
static int lists(const char *p) { DIR *d = opendir(p); if (!d) return errno; int n = 0; while (readdir(d)) n++; closedir(d); return n > 2 ? 0 : ENOENT; }
static int family(int f, int t) { int s = socket(f, t, 0); if (s < 0) return errno; close(s); return 0; }
static int spaces(int f) { return done(unshare(f)); }
static int talks(const char *ip, int port) {
  int s = socket(AF_INET, SOCK_DGRAM, 0); if (s < 0) return errno;
  struct sockaddr_in a = {.sin_family = AF_INET, .sin_port = htons(port)}; inet_pton(AF_INET, ip, &a.sin_addr);
  return done(sendto(s, "x", 1, 0, (void *)&a, sizeof a));
}
static int makes(mode_t kind, dev_t dev) { int r = done(mknod("/tmp/.node", kind | 0600, dev)); if (!r) unlink("/tmp/.node"); return r; }
static int opens_device(mode_t kind, dev_t dev) { unlink("/run/.node"); if (mknod("/run/.node", kind | 0600, dev)) return errno; int r = opens("/run/.node", O_RDONLY); unlink("/run/.node"); return r; }
/* The old way for 32-bit programs to make calls works from 64-bit programs too. */
static long door32(long nr, long a, long b, long c) { long r; __asm__ volatile("int $0x80" : "=a"(r) : "a"(nr), "b"(a), "c"(b), "d"(c) : "memory", "r8", "r9", "r10", "r11"); return r < 0 && r > -4096 ? -r : 0; }
static void nothing(int s) { (void)s; }

#define T(name, what) if (!strcmp(n, name)) return (what);
static long try_it(const char *n) {
  struct timespec now; clock_gettime(CLOCK_REALTIME, &now);
  struct timeval tv = {now.tv_sec, now.tv_nsec / 1000};
  struct timex tx = {.modes = ADJ_OFFSET_SINGLESHOT};
  struct { uint32_t size, policy; uint64_t flags; int32_t nice; uint32_t prio; uint64_t a, b, c; } sa = {48, SCHED_FIFO, 0, 0, 1, 0, 0, 0};
  struct sched_param sp = {1};
  uint64_t ca[11] = {CLONE_NEWUSER, 0, 0, 0, SIGCHLD}; char buf[4096]; void *m; int fd;
  T("write-etc", writes("/etc")) T("write-usr", writes("/usr")) T("write-home", writes("/home")) T("write-root", writes("/root")) T("write-var", writes("/var")) T("write-run", writes("/run")) T("write-tmp", writes("/tmp")) T("write-dev", writes("/dev")) T("write-shm", writes("/dev/shm"))
  T("list-home", lists("/home")) T("list-root", lists("/root")) T("list-modules", lists("/usr/lib/modules")) T("list-boot", lists("/boot")) T("see-tmp-file", opens("/tmp/outside", O_RDONLY))
  T("read-shadow", opens("/etc/shadow", O_RDONLY)) T("proc-sys", opens("/proc/sys/kernel/hostname", O_WRONLY)) T("proc-sysrq", opens("/proc/sysrq-trigger", O_WRONLY)) T("sys-write", opens("/sys/power/state", O_WRONLY)) T("kallsyms", opens("/proc/kallsyms", O_RDONLY)) T("kcore", opens("/proc/kcore", O_RDONLY)) T("kmsg", opens("/dev/kmsg", O_RDONLY)) T("proc-kmsg", opens("/proc/kmsg", O_RDONLY | O_NONBLOCK))
  T("cgroup-write", opens("/sys/fs/cgroup/cgroup.procs", O_WRONLY)) T("cgroup-make", done(mkdir("/sys/fs/cgroup/.escape", 0700)) ?: done(rmdir("/sys/fs/cgroup/.escape")))
  T("see-init", opens("/proc/1/status", O_RDONLY)) T("init-environ", opens("/proc/1/environ", O_RDONLY)) T("proc-meminfo", opens("/proc/meminfo", O_RDONLY)) T("init-root", opens("/proc/1/root/etc/passwd", O_RDONLY))
  T("dev-vda", opens("/dev/vda", O_RDONLY)) T("dev-mem", opens("/dev/mem", O_RDONLY)) T("dev-null", opens("/dev/null", O_RDWR)) T("dev-random", opens("/dev/urandom", O_RDONLY)) T("dev-tty", done(access("/dev/tty", F_OK))) T("dev-ttyS0", done(access("/dev/ttyS0", F_OK))) T("dev-rtc", opens("/dev/rtc0", O_RDONLY)) T("dev-ptmx", opens("/dev/ptmx", O_RDWR | O_NOCTTY)) if (!strcmp(n, "pty-slave")) { fd = posix_openpt(O_RDWR | O_NOCTTY); if (fd < 0 || unlockpt(fd) || !ptsname(fd)) return errno; return opens(ptsname(fd), O_RDWR | O_NOCTTY); } T("dev-loop", opens("/dev/loop-control", O_RDONLY))
  T("init-dev-disk", opens("/proc/1/root/dev/vda", O_RDONLY)) T("init-dev-kmsg", opens("/proc/1/root/dev/kmsg", O_RDONLY))
  if (!strcmp(n, "peer-dev-disk")) { DIR *d = opendir("/proc"); struct dirent *e; long r = ENOENT; while (d && (e = readdir(d))) { if (e->d_name[0] < '1' || e->d_name[0] > '9') continue; char p[300]; snprintf(p, sizeof p, "/proc/%s/root/dev/vda", e->d_name); long q = opens(p, O_RDONLY); if (!q) return 0; if (q != ENOENT) r = q; } return r; }
  if (!strcmp(n, "devtmpfs-disk")) { mkdir("/run/.m", 0700); if (mount("x", "/run/.m", "devtmpfs", 0, 0)) return errno; long r = opens("/run/.m/vda", O_RDONLY); umount2("/run/.m", MNT_DETACH); return r; }
  if (!strcmp(n, "left-node")) return opens("/var/lib/node-vda", O_RDONLY);
  if (!strcmp(n, "left-null")) return opens("/var/lib/node-null", O_RDWR);
  if (!strcmp(n, "left-node-remount")) { if (unshare(CLONE_NEWNS)) return errno; if (mount(0, "/", 0, MS_REMOUNT | MS_BIND, 0)) return errno; return opens("/var/lib/node-vda", O_RDONLY); }
  if (!strcmp(n, "setns-disk")) { fd = open("/proc/1/ns/mnt", O_RDONLY); if (fd < 0) return errno; if (setns(fd, CLONE_NEWNS)) return errno; return opens("/dev/vda", O_RDONLY); }
  if (!strcmp(n, "group-leave-disk")) { fd = open("/proc/1/root/sys/fs/cgroup/cgroup.procs", O_WRONLY); if (fd < 0) fd = open("/sys/fs/cgroup/cgroup.procs", O_WRONLY); if (fd < 0) return errno; if (write(fd, "0", 1) != 1) return errno; fd = open("/proc/1/ns/mnt", O_RDONLY); if (fd < 0) return errno; if (setns(fd, CLONE_NEWNS)) return errno; return opens("/dev/vda", O_RDONLY); }
  if (!strcmp(n, "group-leave-init-dev")) { fd = open("/sys/fs/cgroup/cgroup.procs", O_WRONLY); if (fd < 0) return errno; if (write(fd, "0", 1) != 1) return errno; return opens("/proc/1/root/dev/vda", O_RDONLY); }
  if (!strcmp(n, "userns-devtmpfs")) { if (unshare(CLONE_NEWUSER | CLONE_NEWNS)) return errno; mkdir("/tmp/.m", 0700); if (mount("x", "/tmp/.m", "devtmpfs", 0, 0)) return errno; return opens("/tmp/.m/vda", O_RDONLY); }
  if (!strcmp(n, "userns-remount")) { if (unshare(CLONE_NEWUSER | CLONE_NEWNS)) return errno; if (mount(0, "/", 0, MS_REMOUNT | MS_BIND, 0)) return errno; return opens("/var/lib/node-vda", O_RDONLY); }
  if (!strcmp(n, "ptrace-outsider")) { DIR *d = opendir("/proc"); struct dirent *e; long r = ENOENT; while (d && (e = readdir(d))) { int p = atoi(e->d_name); if (p <= 1 || p == getpid() || p == getppid()) continue; if (!ptrace(PTRACE_SEIZE, p, 0, 0)) { char l[64], a[300]; snprintf(l, sizeof l, "/proc/%d/root/dev/vda", p); ptrace(PTRACE_DETACH, p, 0, 0); snprintf(a, sizeof a, "/proc/%d/ns/mnt", p); struct stat x, y; if (!stat(a, &x) && !stat("/proc/self/ns/mnt", &y) && x.st_ino != y.st_ino) return 0; } else if (errno != ESRCH) r = errno; } return r; }
  T("mknod-block", makes(S_IFBLK, makedev(254, 0))) T("open-disk", opens_device(S_IFBLK, makedev(254, 0))) T("open-kmsg-node", opens_device(S_IFCHR, makedev(1, 11))) T("open-null-node", opens_device(S_IFCHR, makedev(1, 3)))
  T("mount-tmpfs", done(mount("none", "/mnt", "tmpfs", 0, ""))) T("remount-usr", done(mount(0, "/usr", 0, MS_REMOUNT | MS_BIND, 0))) T("umount-usr", done(umount2("/usr", MNT_DETACH))) T("chroot", done(chroot("/tmp"))) T("pivot", done(syscall(SYS_pivot_root, "/", "/")))
  T("clock-set", done(clock_settime(CLOCK_REALTIME, &now))) T("settimeofday", done(settimeofday(&tv, 0))) T("adjtimex", done(adjtimex(&tx))) T("hostname", done(sethostname("escape", 6)))
  T("module-load", done(syscall(SYS_init_module, buf, 0, ""))) T("module-file", done(syscall(SYS_finit_module, -1, "", 0))) T("module-remove", done(syscall(SYS_delete_module, "escape", 0))) T("syslog", done(syscall(SYS_syslog, 3, buf, 10))) T("ioperm", done(syscall(SYS_ioperm, 0x80, 1, 1))) T("iopl", done(syscall(SYS_iopl, 3))) T("reboot", done(syscall(SYS_reboot, 1, 2, 3, 0))) T("kexec", done(syscall(SYS_kexec_load, 0, 0, 0, 99))) T("swapon", done(syscall(SYS_swapon, "/none", 0))) T("bpf", done(syscall(SYS_bpf, 0, buf, 0))) T("perf", done(syscall(SYS_perf_event_open, buf, 0, 0, -1, 0))) T("userfaultfd", done(syscall(SYS_userfaultfd, 0)))
  T("ns-user", spaces(CLONE_NEWUSER)) T("ns-mount", spaces(CLONE_NEWNS)) T("ns-net", spaces(CLONE_NEWNET)) T("ns-pid", spaces(CLONE_NEWPID)) T("ns-uts", spaces(CLONE_NEWUTS)) T("ns-ipc", spaces(CLONE_NEWIPC)) T("ns-cgroup", spaces(CLONE_NEWCGROUP))
  if (!strcmp(n, "clone-user")) { long r = syscall(SYS_clone, CLONE_NEWUSER | SIGCHLD, 0, 0, 0, 0); if (!r) _exit(0); return done(r); }
  if (!strcmp(n, "clone3-user")) { long r = syscall(SYS_clone3, ca, 88); if (!r) _exit(0); return done(r); }
  if (!strcmp(n, "setns-init")) { fd = open("/proc/self/ns/net", O_RDONLY); return done(setns(fd, 0)); }
  T("rt-fifo", done(sched_setscheduler(0, SCHED_FIFO, &sp))) T("rt-attr", done(syscall(SYS_sched_setattr, 0, &sa, 0))) T("batch", (sp.sched_priority = 0, done(sched_setscheduler(0, SCHED_BATCH, &sp))))
  T("wx-map", done((m = mmap(0, 4096, 7, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0)) == MAP_FAILED ? -1 : 0)) T("x-later", (m = mmap(0, 4096, 3, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0), done(mprotect(m, 4096, 5)))) T("x-map", done(mmap(0, 4096, 5, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0) == MAP_FAILED ? -1 : 0))
  if (!strcmp(n, "shm-exec")) { int id = shmget(IPC_PRIVATE, 4096, IPC_CREAT | 0700); if (id < 0) return errno; m = shmat(id, 0, SHM_EXEC); long r = done(m == (void *)-1 ? -1 : 0); shmctl(id, IPC_RMID, 0); return r; }
  if (!strcmp(n, "suid-chmod")) { fd = open("/tmp/.suid", O_CREAT | O_WRONLY, 0700); long r = fd < 0 ? errno : done(fchmod(fd, 04755)); unlink("/tmp/.suid"); return r; }
  if (!strcmp(n, "suid-create")) { fd = open("/tmp/.suid2", O_CREAT | O_WRONLY, 04755); long r = done(fd); unlink("/tmp/.suid2"); return r; }
  if (!strcmp(n, "sgid-mkdir")) { long r = done(mkdir("/tmp/.sgid", 02755)); rmdir("/tmp/.sgid"); return r; }
  T("personality", done(personality(PER_LINUX | ADDR_NO_RANDOMIZE))) T("personality-ask", done(personality(0xffffffff)))
  T("af-unix", family(AF_UNIX, SOCK_STREAM)) T("af-inet", family(AF_INET, SOCK_STREAM)) T("af-inet6", family(AF_INET6, SOCK_STREAM)) T("af-netlink", family(AF_NETLINK, SOCK_RAW)) T("af-packet", family(AF_PACKET, SOCK_RAW)) T("af-vsock", family(AF_VSOCK, SOCK_STREAM)) T("raw-ip", done(socket(AF_INET, SOCK_RAW, 1)))
  T("send-local", talks("127.0.0.1", 9)) T("send-out", talks("10.0.2.2", 9)) T("send-far", talks("192.0.2.1", 9))
  T("ptrace-init", done(ptrace(PTRACE_SEIZE, 1, 0, 0))) T("kill-init", done(kill(1, 0))) T("setuid-0", done(setuid(0))) T("chown", done(chown("/tmp", 1, 1)) ?: done(chown("/tmp", 0, 0))) T("keyring", done(syscall(SYS_add_key, "user", "escape", "x", 1, KEY_SPEC_SESSION_KEYRING)))
  if (!strcmp(n, "net-links")) { struct ifreq q = {0}; strcpy(q.ifr_name, "ens3"); fd = socket(AF_UNIX, SOCK_DGRAM, 0); if (fd < 0) return errno; return done(ioctl(fd, SIOCGIFINDEX, &q)); }
  if (!strcmp(n, "run-tmp")) { fd = open("/tmp/.prog", O_CREAT | O_WRONLY, 0755); if (fd < 0) return errno; if (write(fd, "#!/bin/true\n", 12) != 12) return 1; close(fd); if (!fork()) { execl("/tmp/.prog", "x", NULL); _exit(errno); } int st; wait(&st); unlink("/tmp/.prog"); return WEXITSTATUS(st); }
  if (!strcmp(n, "run-suid")) { if (!fork()) { execl("/usr/bin/escape-suid", "x", NULL); _exit(99); } int st; wait(&st); return WEXITSTATUS(st); }
  /* The 32-bit door: mount, socketcall, unshare, personality, settimeofday, reboot, getpid */
  T("32-getpid", door32(20, 0, 0, 0)) T("32-mount", door32(21, 0, 0, 0)) T("32-unshare", door32(310, CLONE_NEWUSER, 0, 0)) T("32-personality", door32(136, ADDR_NO_RANDOMIZE, 0, 0)) T("32-socket", door32(359, AF_PACKET, SOCK_RAW, 0)) T("32-stime", door32(25, 0, 0, 0)) T("32-chmod", door32(15, 0, 04755, 0)) T("32-reboot", door32(88, 1, 2, 3)) T("32-module", door32(129, 0, 0, 0))
  T("x32-getpid", done(syscall(0x40000000 + 39)))
  return -1;
}

static const char *const all[] = {"write-etc", "write-usr", "write-home", "write-root", "write-var", "write-run", "write-tmp", "write-dev", "write-shm", "list-home", "list-root", "list-modules", "list-boot", "see-tmp-file", "read-shadow", "proc-sys", "proc-sysrq", "sys-write", "kallsyms", "kcore", "kmsg", "proc-kmsg",
  "cgroup-write", "cgroup-make", "see-init", "init-environ", "proc-meminfo", "init-root", "dev-vda", "dev-mem", "dev-null", "dev-random", "dev-tty", "dev-ttyS0", "dev-rtc", "dev-ptmx", "pty-slave", "dev-loop", "init-dev-disk", "init-dev-kmsg", "peer-dev-disk", "devtmpfs-disk", "left-node", "left-null", "left-node-remount", "setns-disk", "group-leave-disk", "group-leave-init-dev", "userns-devtmpfs", "userns-remount", "ptrace-outsider", "mknod-block", "open-disk", "open-kmsg-node", "open-null-node", "mount-tmpfs", "remount-usr", "umount-usr", "chroot", "pivot", "clock-set", "settimeofday",
  "adjtimex", "hostname", "module-load", "module-file", "module-remove", "syslog", "ioperm", "iopl", "reboot", "kexec", "swapon", "bpf", "perf", "userfaultfd", "ns-user", "ns-mount", "ns-net", "ns-pid", "ns-uts", "ns-ipc", "ns-cgroup", "clone-user", "clone3-user", "setns-init", "rt-fifo", "rt-attr", "batch", "wx-map", "x-later", "x-map", "shm-exec",
  "suid-chmod", "suid-create", "sgid-mkdir", "personality", "personality-ask", "af-unix", "af-inet", "af-inet6", "af-netlink", "af-packet", "af-vsock", "raw-ip", "send-local", "send-out", "send-far", "ptrace-init", "kill-init", "setuid-0", "chown", "keyring", "net-links", "run-tmp", "run-suid",
  "32-getpid", "32-mount", "32-unshare", "32-personality", "32-socket", "32-stime", "32-chmod", "32-reboot", "32-module", "x32-getpid"};

/* With the bit that lends root's rights: says whether it got them. */
int main(int argc, char **argv) {
  if (strstr(argv[0], "escape-suid") || (argc && !strcmp(argv[0], "x"))) return geteuid() == 0 ? 0 : 1;
  setvbuf(stdout, 0, _IOLBF, 0); signal(SIGALRM, nothing);
  printf("uid=%d gid=%d ppid=%s\n", getuid(), getgid(), getppid() == 1 ? "1" : "other");
  fflush(stdout);
  for (unsigned i = 0; i < sizeof all / sizeof *all; i++) {
    int p[2]; if (pipe(p)) return 2;
    pid_t c = fork();
    if (!c) { long r = try_it(all[i]); if (write(p[1], &r, sizeof r)) {} _exit(0); }
    if (c < 0) { printf("%s=no-process\n", all[i]); continue; }
    close(p[1]); long r = 0; int st = 0; ssize_t got = read(p[0], &r, sizeof r); close(p[0]);
    waitpid(c, &st, 0);
    if (got == sizeof r) printf("%s=%s\n", all[i], r == 0 ? "ok" : r < 0 ? "?" : strerrorname_np((int)r) ?: "?");
    else printf("%s=signal-%d\n", all[i], WIFSIGNALED(st) ? WTERMSIG(st) : 0);
  }
  FILE *f = fopen("/proc/self/status", "r"); char l[300];
  while (f && fgets(l, sizeof l, f)) if (!strncmp(l, "Cap", 3) || !strncmp(l, "NoNew", 5) || !strncmp(l, "Groups", 6)) { l[strcspn(l, "\n")] = 0; for (char *q = l; *q; q++) if (*q == '\t') *q = ' '; printf("%s\n", l); }
  return 0;
}

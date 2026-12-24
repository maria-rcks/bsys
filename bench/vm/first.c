/* The first program of a benchmark machine, the same for every init system. It loads the disk's
   module, mounts the root folder, leaves a witness behind and becomes the init system.

   The witness hears from every service when it runs (a message with the time), asks the SSH server
   until it answers, and then measures what the kernel word `do=` asks for:
     boot   times, processes and processor time until everything ran
     trace  the same, with the number of system calls (this run is slower, so its times don't count)
     dump   the same as boot, then what the kernel recorded
     full   also memory, idle cost, a crash, stopping and starting, by the commands in /bench/cur */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/perf_event.h>
#include <poll.h>
#include <signal.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static double now(void) { struct timespec t; clock_gettime(CLOCK_BOOTTIME, &t); return t.tv_sec * 1e3 + t.tv_nsec / 1e6; }
static void out(const char *f, ...) {
  char b[4000]; va_list a; va_start(a, f); int n = vsnprintf(b, sizeof b, f, a); va_end(a);
  int fd = open("/dev/ttyS0", O_WRONLY | O_NOCTTY); if (write(fd, b, n)) {} close(fd);
}
static int read_file(const char *p, char *b, int n) { int fd = open(p, O_RDONLY | O_CLOEXEC); if (fd < 0) { *b = 0; return -1; } int r = read(fd, b, n - 1); close(fd); b[r < 0 ? 0 : r] = 0; return r; }
static char line[4096];
static const char *word(const char *k, const char *none) {
  static char v[8][200]; static int i; char *p = line; size_t n = strlen(k); i = (i + 1) % 8;
  while ((p = strstr(p, k))) { if ((p == line || p[-1] == ' ') && p[n] == '=') { sscanf(p + n + 1, "%199s", v[i]); return v[i]; } p += n; }
  return none;
}
static long stat_of(const char *k) { static char b[1 << 17]; read_file("/proc/stat", b, sizeof b); char *p = strstr(b, k); return p ? atol(p + strlen(k)) : 0; }
static double busy(void) { static char b[4096]; long u, n, s, i, w, q, r; read_file("/proc/stat", b, sizeof b); sscanf(b, "cpu %ld %ld %ld %ld %ld %ld %ld", &u, &n, &s, &i, &w, &q, &r); return (u + n + s + q + r) * 10.0; }

struct hello { int index, pid; double at; };
static int sock; static int pids[1000];
static int hear(struct hello *h, int wait) { struct pollfd p = {sock, POLLIN, 0}; return poll(&p, 1, wait) > 0 && recv(sock, h, sizeof *h, 0) == sizeof *h; }
static int ssh_answers(void) {
  int s = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0); struct sockaddr_in a = {.sin_family = AF_INET, .sin_port = htons(22), .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
  char b[4]; int ok = !connect(s, (void *)&a, sizeof a) && recv(s, b, 4, 0) == 4 && !memcmp(b, "SSH-", 4); close(s); return ok;
}
/* Real servers, each asked in its own language. Only the answer of one that works counts: a database
   that still starts says so, and that is no answer. */
static const struct { int port, size; const char *say; int at; const char *want; } asks[] = {
  {80, 18, "GET / HTTP/1.0\r\n\r\n", 0, "HTTP/1.1 200"}, {6379, 6, "PING\r\n", 0, "+PONG"}, {11211, 9, "version\r\n", 0, "VERSION"}, {8080, 18, "GET / HTTP/1.0\r\n\r\n", 0, "HTTP/1.1 200"},
  {5432, 41, "\0\0\0\x29\0\3\0\0user\0postgres\0database\0postgres\0\0", 0, "R"}, {3306, 0, "", 4, "\x0a"}};
static int server_answers(int k) {
  int s = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0); struct sockaddr_in a = {.sin_family = AF_INET, .sin_port = htons(asks[k].port), .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
  struct timeval t = {0, 300000}; setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, &t, sizeof t);
  char b[64]; int n = strlen(asks[k].want), all = asks[k].at + n, got = 0, r;
  if (!connect(s, (void *)&a, sizeof a) && send(s, asks[k].say, asks[k].size, MSG_NOSIGNAL) == asks[k].size) while (got < all && (r = recv(s, b + got, all - got, 0)) > 0) got += r;
  close(s); return got == all && !memcmp(b + asks[k].at, asks[k].want, n);
}
/* What belongs to the init system: every process but the services, SSH and the witness. */
struct cost { long pss, procs, wakes; double cpu; char names[1500]; };
static struct cost weigh(int names) {
  struct cost c = {0}; DIR *d = opendir("/proc"); struct dirent *e; char p[300], b[4096], n[64];
  while ((e = readdir(d))) {
    int pid = atoi(e->d_name); if (!pid || pid == getpid()) continue;
    snprintf(p, sizeof p, "/proc/%d/smaps_rollup", pid); if (read_file(p, b, sizeof b) <= 0) continue;
    char *q = strstr(b, "\nPss:"); long kb = q ? atol(q + 5) : 0;
    snprintf(p, sizeof p, "/proc/%d/comm", pid); read_file(p, n, sizeof n); n[strcspn(n, "\n")] = 0;
    if (!strcmp(n, "ready") || !strncmp(n, "sshd", 4) || !strcmp(n, "first")) continue;
    c.pss += kb; c.procs++;
    if (names && strlen(c.names) < 1300) sprintf(c.names + strlen(c.names), " %s:%ld", n, kb);
    snprintf(p, sizeof p, "/proc/%d/schedstat", pid); read_file(p, b, sizeof b); c.cpu += atof(b) / 1e6;
    snprintf(p, sizeof p, "/proc/%d/status", pid); read_file(p, b, sizeof b); q = strstr(b, "\nvoluntary_ctxt_switches:"); if (q) c.wakes += atol(q + 25);
  }
  closedir(d); return c;
}
/* Runs a command of /bench/cur in the machine that the init system runs. Of several lines each waits
   for the one before. */
static int order(const char *what) {
  char p[100], b[20000], *v[300]; int n = 0; snprintf(p, sizeof p, "/proc/1/root/bench/cur/%s", what);
  if (read_file(p, b, sizeof b) <= 0) return 0;
  char *more = strchr(b, '\n'); if (more && more[1]) *more++ = 0; else more = 0;
  for (char *w = strtok(b, " \n"); w && n < 299; w = strtok(0, " \n")) v[n++] = w;
  v[n] = 0; int pid = fork();
  if (!pid && more) { /* the first line, then this process becomes the second */
    int one = fork(), m = 0; char *u[300];
    if (one) { waitpid(one, 0, 0); for (char *w = strtok(more, " \n"); w && m < 299; w = strtok(0, " \n")) u[m++] = w; u[m] = 0; memcpy(v, u, sizeof u); }
  }
  if (!pid) { signal(SIGCHLD, SIG_DFL); if (chroot("/proc/1/root") || chdir("/")) _exit(1); int z = open("/dev/null", O_RDWR); dup2(z, 0); dup2(z, 1); dup2(z, 2); setenv("PATH", "/usr/sbin:/usr/bin:/sbin:/bin", 1); execv(v[0], v); _exit(127); }
  return pid;
}
/* The handles are opened before the order to stop: a process that is gone by then has none, and nobody could wait for it. */
static int held[1000];
static void hold(int from, int to) { for (int i = from; i < to; i++) held[i] = syscall(SYS_pidfd_open, pids[i], 0); }
static double until_gone(int from, int to) {
  double r = 0;
  for (int i = from; i < to; i++) {
    struct pollfd p = {held[i], POLLIN, 0};
    if (held[i] < 0) { out("LEFT %d: %d was gone before the order\n", i, pids[i]); r = -1; continue; }
    if (r == 0 && poll(&p, 1, 40000) < 1) {
      char f[60], b[2000]; snprintf(f, sizeof f, "/proc/%d/stat", pids[i]); if (read_file(f, b, sizeof b) <= 0) b[0] = 0; b[80] = 0;
      out("LEFT %d: %d is still there: %s\n", i, pids[i], b); r = -1;
    }
    close(held[i]);
  }
  return r;
}
static double until_there(int count, double limit) { struct hello h; double last = 0, end = now() + limit; while (count > 0) { if (now() > end) return -1; if (hear(&h, 100)) { pids[h.index] = h.pid; if (h.at > last) last = h.at; count--; } } return last; }

static void witness(double born, int n, const char *what) {
  struct sockaddr_un a = {.sun_family = AF_UNIX}; strcpy(a.sun_path + 1, "bench-ready"); int big = 1 << 20;
  setsockopt(sock, SOL_SOCKET, SO_RCVBUFFORCE, &big, sizeof big); if (bind(sock, (void *)&a, sizeof(sa_family_t) + 12)) out("no socket\n");
  char b[100]; int trace[64], cpus = sysconf(_SC_NPROCESSORS_ONLN); long long calls = 0; int traced = !strcmp(what, "trace");
  if (traced) {
    mkdir("/t", 0755); mount("tracefs", "/t", "tracefs", 0, 0); read_file("/t/events/raw_syscalls/sys_enter/id", b, sizeof b);
    struct perf_event_attr p = {.type = PERF_TYPE_TRACEPOINT, .size = sizeof p, .config = atoi(b)};
    for (int i = 0; i < cpus && i < 64; i++) trace[i] = syscall(SYS_perf_event_open, &p, -1, i, -1, 0);
  }
  if (write(100, "x", 1)) {} close(100);
  long forks = stat_of("processes "); double cpu = busy(), last = 0, ssh = 0; int left = n; struct hello h;
  int ask = atoi(word("ask", "0")), done[8] = {0};
  while ((left || !ssh) && now() < born + 60000) {
    for (int k = 0; ask && k < n; k++) if (!done[k] && server_answers(k)) { done[k] = 1; left--; last = now(); out("ANSWER port=%d at=%.2f\n", asks[k].port, last - born); }
    if (hear(&h, 1)) { pids[h.index] = h.pid; left--; if (h.at > last) last = h.at; continue; }
    if (!ssh && ssh_answers()) ssh = now();
  }
  if (traced) for (int i = 0; i < cpus && i < 64; i++) { long long v = 0; if (read(trace[i], &v, 8)) {} calls += v; }
  out("\nBOOT init=%.2f last=%.2f ssh=%.2f missing=%d forks=%ld cpu=%.0f calls=%lld\n", born, last, ssh, left + !ssh, stat_of("processes ") - forks, busy() - cpu, calls);
  if (!strcmp(what, "dump")) { /* what the kernel word trace_event= recorded */
    mkdir("/t", 0755); mount("tracefs", "/t", "tracefs", 0, 0); int f = open("/t/tracing_on", O_WRONLY), g; if (write(f, "0", 1)) {} close(f);
    static char big[65536]; long k; f = open("/t/trace", O_RDONLY); g = open("/dev/ttyS0", O_WRONLY | O_NOCTTY); while ((k = read(f, big, sizeof big)) > 0) if (write(g, big, k)) {} close(f), close(g); sync();
  }
  if (!strcmp(what, "full")) {
    sleep(3); struct cost c = weigh(1), e; char m[4000]; read_file("/proc/meminfo", m, sizeof m);
    long total = atol(strstr(m, "MemTotal:") + 9), avail = atol(strstr(m, "MemAvailable:") + 13);
    out("REST pss=%ld procs=%ld used=%ld names=%s\n", c.pss, c.procs, total - avail, c.names);
    sleep(8); e = weigh(0); out("IDLE cpu=%.3f wakes=%ld seconds=8\n", e.cpu - c.cpu, e.wakes - c.wakes);
    if (n) {
      double sum = 0, worst = 0; int seen = 0;
      for (int i = 0; i < 5; i++) { double t = now(); kill(pids[i], SIGKILL); double r = until_there(1, 5000); if (r < 0) break; r -= t; sum += r; seen++; if (r > worst) worst = r; usleep(200000); }
      out("CRASH mean=%.2f worst=%.2f seen=%d\n", seen ? sum / seen : -1, worst, seen);
      usleep(1200000);
      const char *k[] = {"one", "all"};
      for (int j = 0; j < 2; j++) {
        int to = j ? n : 1; char w[20]; double t; int p;
        snprintf(w, sizeof w, "stop-%s", k[j]); hold(0, to); t = now(); p = order(w); if (!p) break;
        double r = until_gone(0, to); double gone = r < 0 ? -1 : now() - t; waitpid(p, 0, 0); usleep(500000);
        while (hear(&h, 0)) {}
        snprintf(w, sizeof w, "start-%s", k[j]); t = now(); p = order(w); r = until_there(to, 20000);
        out("%s stop=%.2f start=%.2f\n", j ? "ALL" : "ONE", gone, r < 0 ? -1 : r - t); waitpid(p, 0, 0); usleep(500000);
      }
      double again[2] = {-1, -1}; int can = 0; /* without such a command there is nothing to tell */
      for (; can < 2; can++) {
        while (hear(&h, 0)) {}
        double t = now(); int p = order(can ? "restart-all" : "restart-one"); if (!p) break;
        double r = until_there(can ? n : 1, 40000); again[can] = r < 0 ? -1 : r - t; waitpid(p, 0, 0); usleep(500000);
      }
      if (can == 2) out("AGAIN one=%.2f all=%.2f\n", again[0], again[1]);
      else if (can) out("AGAIN one=%.2f\n", again[0]);
    }
  }
  if (!strcmp(what, "loop")) { /* the same three orders again and again in one start, for work on them */
    sleep(4); int rounds = atoi(word("rounds", "15"));
    for (int j = 0; j < rounds; j++) {
      hold(0, n); double t = now(); int p = order("stop-all"); double r = until_gone(0, n), stop = now() - t; waitpid(p, 0, 0); usleep(150000); while (hear(&h, 0)) {}
      t = now(); p = order("start-all"); double start = until_there(n, 20000) - t; waitpid(p, 0, 0); usleep(150000); while (hear(&h, 0)) {}
      t = now(); p = order("restart-all"); double again = until_there(n, 40000) - t; waitpid(p, 0, 0); usleep(150000);
      out("LOOP stop=%.2f start=%.2f again=%.2f\n", r < 0 ? -1 : stop, start, again);
    }
  }
  sleep(atoi(word("stay", "0"))); /* some systems prepare the next start when this one is over */
  out("OFF\n"); order("off"); for (;;) pause();
}

int main(void) {
  char b[4096], *v[64], *e[32]; int n = 0, m = 0, ends[2];
  mkdir("/dev", 0755); mkdir("/proc", 0755); mkdir("/sys", 0755); mkdir("/root", 0755);
  mount("devtmpfs", "/dev", "devtmpfs", 0, 0); mount("proc", "/proc", "proc", 0, 0); mount("sysfs", "/sys", "sysfs", 0, 0);
  read_file("/proc/cmdline", line, sizeof line);
  read_file("/modules", b, sizeof b);
  for (char *p = strtok(b, "\n"); p; p = strtok(0, "\n")) { int fd = open(p, O_RDONLY | O_CLOEXEC); syscall(SYS_finit_module, fd, "", 0); close(fd); }
  for (int i = 0; access("/dev/vda", F_OK) && i < 5000; i++) usleep(1000);
  if (mount("/dev/vda", "/root", "ext4", MS_RDONLY | MS_NOATIME, 0)) out("no root folder: %s\n", strerror(errno));
  mount("devtmpfs", "/root/dev", "devtmpfs", MS_NOSUID, 0); mount("proc", "/root/proc", "proc", MS_NOSUID | MS_NODEV | MS_NOEXEC, 0);
  mount("sysfs", "/root/sys", "sysfs", MS_NOSUID | MS_NODEV | MS_NOEXEC, 0); mount("tmpfs", "/root/run", "tmpfs", MS_NOSUID | MS_NODEV, "mode=755");
  snprintf(b, sizeof b, "/root/bench/%s", word("bench", "")); if (mount(b, "/root/bench/cur", 0, MS_BIND, 0)) out("no such case: %s\n", b);
  mount(0, "/root/bench/cur", 0, MS_REMOUNT | MS_BIND, 0); /* writable as soon as the disk is */
  static char binds[4096], args[4096]; read_file("/root/bench/cur/binds", binds, sizeof binds); char *s1;
  for (char *l = strtok_r(binds, "\n", &s1); l; l = strtok_r(0, "\n", &s1)) { char x[200], y[200], f[300], t[300]; sscanf(l, "%199s %199s", x, y); snprintf(f, sizeof f, "/root%s", x); snprintf(t, sizeof t, "/root%s", y); if (mount(f, t, 0, MS_BIND | MS_REC, 0)) out("can't bind %s\n", l); mount(0, t, 0, MS_REMOUNT | MS_BIND, 0); }
  read_file("/root/bench/cur/args", args, sizeof args);
  e[m++] = "HOME=/"; e[m++] = "TERM=linux"; e[m++] = "PATH=/usr/sbin:/usr/bin:/sbin:/bin";
  for (char *l = strtok(args, "\n"); l; l = strtok(0, "\n")) if (!n && *l != '/') e[m++] = l; else v[n++] = l;
  v[n] = 0; e[m] = 0;
  sock = socket(AF_UNIX, SOCK_DGRAM | SOCK_CLOEXEC, 0); if (pipe(ends)) return 1;
  double born = now();
  if (!fork()) { close(ends[0]); dup2(ends[1], 100); close(ends[1]); setsid(); witness(born, atoi(word("n", "0")), word("do", "boot")); }
  close(ends[1]); if (read(ends[0], b, 1)) {} close(ends[0]); close(sock);
  if (chdir("/root") || mount(".", "/", 0, MS_MOVE, 0) || chroot(".") || chdir("/")) out("can't enter the root folder\n");
  int fd = open("/dev/console", O_RDWR); dup2(fd, 0); dup2(fd, 1); dup2(fd, 2); if (fd > 2) close(fd);
  execve(v[0], v, e); out("can't start %s: %s\n", v[0], strerror(errno)); for (;;) pause();
}

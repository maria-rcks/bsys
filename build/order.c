/* Watches process 1 and every process of bsys below it, with a breakpoint at every function, and says
   which functions each kind of process calls, in the order of the first call. build/order.sh runs it.
   usage: order PROGRAM ADDRESSES SECONDS OUT      ADDRESSES: one hexadecimal address in each line */
#define _GNU_SOURCE
#include <elf.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ptrace.h>
#include <sys/user.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define MAX 4194304
static unsigned char code[MAX * 2], armed[MAX * 2];
static unsigned long base, size, off;
static char is[MAX]; /* a function begins here */
static struct { int pid, kind; } ours[4096];
static int count;
static char kinds[64][32]; static int nkinds;
static unsigned char seen[64][MAX / 8];
static FILE *out;

static int *kind_of(int pid) { for (int i = 0; i < count; i++) if (ours[i].pid == pid) return &ours[i].kind; return 0; }
static void add(int pid, const char *name) {
  int k = 0; while (k < nkinds && strcmp(kinds[k], name)) k++;
  if (k == nkinds) { if (nkinds == 64) return; snprintf(kinds[nkinds++], 32, "%s", name); }
  int *p = kind_of(pid); if (p) *p = k; else if (count < 4096) { ours[count].pid = pid; ours[count++].kind = k; }
}
static void drop(int pid) { for (int i = 0; i < count; i++) if (ours[i].pid == pid) { ours[i] = ours[--count]; return; } }
static int memory(int pid) { char p[64]; sprintf(p, "/proc/%d/mem", pid); return open(p, O_RDWR | O_CLOEXEC); }
static void arm(int pid) { int f = memory(pid); if (pwrite(f, armed, size, base) < 0) fprintf(stderr, "can't write into %d\n", pid); close(f); }
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec / 1e9; }

int main(int argc, char **argv) {
  int f = open(argv[1], O_RDONLY); long n = read(f, code, sizeof code); Elf64_Ehdr *e = (void *)code; Elf64_Phdr *p = (void *)(code + e->e_phoff);
  for (int i = 0; i < e->e_phnum; i++) if (p[i].p_type == PT_LOAD && p[i].p_flags & PF_X) { base = p[i].p_vaddr; size = p[i].p_filesz; off = p[i].p_offset; break; }
  if (n <= 0 || size > MAX) return 1;
  memcpy(armed, code + off, size);
  FILE *a = fopen(argv[2], "r"); unsigned long x; while (fscanf(a, "%lx", &x) == 1) if (x >= base && x < base + size) { is[x - base] = 1; armed[x - base] = 0xCC; }
  double end = now() + atof(argv[3]); out = fopen(argv[4], "w");
  long options = PTRACE_O_TRACEFORK | PTRACE_O_TRACEVFORK | PTRACE_O_TRACECLONE | PTRACE_O_TRACEEXEC;
  if (ptrace(PTRACE_SEIZE, 1, 0, options)) { perror("watching process 1"); return 1; }
  fprintf(stderr, "watching\n");
  while (now() < end) {
    int st, pid = waitpid(-1, &st, WNOHANG | __WALL);
    if (pid <= 0) { usleep(200); continue; }
    if (!WIFSTOPPED(st)) { drop(pid); continue; }
    int sig = WSTOPSIG(st), event = st >> 16; long pass = 0; int *k = kind_of(pid);
    if (event == PTRACE_EVENT_EXEC) {
      char q[64], b[300] = "", w[300] = ""; sprintf(q, "/proc/%d/exe", pid); if (readlink(q, b, 299) < 0) *b = 0;
      char *name = strrchr(b, '/');
      if (name && !strcmp(name, "/bsys")) {
        sprintf(q, "/proc/%d/cmdline", pid); int c = open(q, O_RDONLY); long l = read(c, w, 299); close(c); char *t = strrchr(w, '/'); t = t ? t + 1 : w;
        if (l > 0 && !strcmp(t, "bsys")) t = w + strlen(w) + 1;
        add(pid, t); arm(pid);
      } else { if (k) drop(pid); if (pid != 1 && !(name && (!strcmp(name, "/dash") || !strcmp(name, "/bash")))) { ptrace(PTRACE_DETACH, pid, 0, 0); continue; } } /* shells may start bsys once more */
    } else if (event == PTRACE_EVENT_FORK || event == PTRACE_EVENT_VFORK || event == PTRACE_EVENT_CLONE) {
      unsigned long child; ptrace(PTRACE_GETEVENTMSG, pid, 0, &child); if (k) add(child, "child");
    } else if (event == PTRACE_EVENT_STOP) { if (k && !strcmp(kinds[*k], "child") && sig == SIGTRAP) arm(pid); }
    else if (sig == SIGTRAP && k) {
      struct user_regs_struct r; ptrace(PTRACE_GETREGS, pid, 0, &r); unsigned long at = r.rip - 1 - base;
      if (at < size && is[at]) {
        if (!strcmp(kinds[*k], "child") || !(seen[*k][at / 8] & 1 << at % 8)) { /* of new processes, how many call it */ seen[*k][at / 8] |= 1 << at % 8; fprintf(out, "%s %lx\n", kinds[*k], at + base); }
        int m = memory(pid); if (pwrite(m, code + off + at, 1, base + at)) {} close(m); r.rip--; ptrace(PTRACE_SETREGS, pid, 0, &r);
      } else pass = sig;
    } else if (sig != SIGTRAP) pass = sig;
    ptrace(PTRACE_CONT, pid, 0, pass);
  }
  fclose(out); sync(); return 0;
}

/* usage: without CALLS PROGRAM...     runs PROGRAM on a kernel that doesn't know some system calls
   CALLS: numbers with commas. Such a call answers ENOSYS, as on a kernel that never had it.
   "pipes" stands for mknod and mknodat of named pipes only. */
#include <errno.h>
#include <linux/audit.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

#define LOAD(what) f[n++] = (struct sock_filter)BPF_STMT(BPF_LD | BPF_W | BPF_ABS, what)
#define NOT(value, skip) f[n++] = (struct sock_filter)BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, value, 0, skip)
#define REFUSE f[n++] = (struct sock_filter)BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | ENOSYS)

int main(int argc, char **argv) {
  struct sock_filter f[200];
  int n = 0;
  if (argc < 3) return 2;
  LOAD(offsetof(struct seccomp_data, nr));
  for (char *w = strtok(argv[1], ","); w; w = strtok(0, ",")) {
    if (strcmp(w, "pipes")) { NOT(atoi(w), 1); REFUSE; continue; }
    int calls[] = {SYS_mknod, SYS_mknodat};
    for (int i = 0; i < 2; i++) {
      NOT(calls[i], 5);
      LOAD(offsetof(struct seccomp_data, args[1 + i]));
      f[n++] = (struct sock_filter)BPF_STMT(BPF_ALU | BPF_AND | BPF_K, S_IFMT);
      NOT(S_IFIFO, 1);
      REFUSE;
      LOAD(offsetof(struct seccomp_data, nr));
    }
  }
  f[n++] = (struct sock_filter)BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW);
  struct sock_fprog p = {n, f};
  /* As root without the promise of no new rights, which every service would inherit. */
  if (prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &p) && (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) || prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &p))) { perror("seccomp"); return 1; }
  execv(argv[2], argv + 2);
  perror(argv[2]);
  return 1;
}

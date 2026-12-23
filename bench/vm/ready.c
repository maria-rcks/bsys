/* A service as small as it gets: it says that it runs, and when, then sleeps. */
#include <signal.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <time.h>
#include <unistd.h>
int main(int argc, char **argv) {
  struct { int index, pid; double at; } h = {argc > 1 ? atoi(argv[1]) : 0, getpid(), 0};
  struct sockaddr_un a = {.sun_family = AF_UNIX}; strcpy(a.sun_path + 1, "bench-ready");
  int s = socket(AF_UNIX, SOCK_DGRAM, 0); struct timespec t; clock_gettime(CLOCK_BOOTTIME, &t); h.at = t.tv_sec * 1e3 + t.tv_nsec / 1e6;
  sendto(s, &h, sizeof h, 0, (void *)&a, sizeof(sa_family_t) + 12); close(s);
  for (;;) pause();
}

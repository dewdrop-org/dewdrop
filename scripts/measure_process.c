// A small parent keeps Python's resident pages out of the child's RSS metric.
#define _DEFAULT_SOURCE
#define _DARWIN_C_SOURCE
#include <errno.h>
#include <inttypes.h>
#include <stdio.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static uint64_t now_ns(void) {
    struct timespec time;
    if (clock_gettime(CLOCK_MONOTONIC, &time) < 0) return 0;
    return (uint64_t)time.tv_sec * UINT64_C(1000000000) + time.tv_nsec;
}

int main(int argc, char **argv) {
    if (argc < 2) return 125;
    uint64_t start = now_ns();
    pid_t child = fork();
    if (child < 0) { perror("fork"); return 125; }
    if (child == 0) {
        execvp(argv[1], argv + 1);
        perror("exec");
        _exit(125);
    }
    int status;
    struct rusage usage;
    while (wait4(child, &status, 0, &usage) < 0) {
        if (errno != EINTR) { perror("wait4"); return 125; }
    }
    uint64_t end = now_ns();
    uint64_t elapsed = (start > 0 && end >= start) ? (end - start) : 0;
    uint64_t bytes = usage.ru_maxrss;
#ifndef __APPLE__
    bytes *= 1024;
#endif
    fprintf(stderr, "\nmeasured %" PRIu64 " %" PRIu64 "\n", elapsed, bytes);
    if (WIFEXITED(status)) return WEXITSTATUS(status);
    if (WIFSIGNALED(status)) return 128 + WTERMSIG(status);
    return 125;
}

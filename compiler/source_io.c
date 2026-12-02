#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <sys/stat.h>
#include <unistd.h>

static int source_fd = -1;

int64_t dewdrop_host_target(void) {
#if defined(__wasi__)
    return 4;
#elif defined(__wasm32__)
    return 0;
#elif defined(__x86_64__) || defined(_M_X64)
    return 1;
#elif defined(__aarch64__) || defined(_M_ARM64)
    return 2;
#elif defined(__riscv) && __riscv_xlen == 64
    return 3;
#else
    return -1;
#endif
}

int64_t dewdrop_host_os(void) {
#if defined(__linux__)
    return 1;
#elif defined(__APPLE__) && defined(__MACH__)
    return 2;
#elif defined(_WIN32)
    return 3;
#else
    return 0;
#endif
}

int64_t dewdrop_open_source(const uint8_t *path) {
    struct stat info;
    int open_flags = O_RDONLY | O_CLOEXEC;
#ifdef O_NONBLOCK
    open_flags |= O_NONBLOCK;
#endif
    int fd;
    do {
        fd = open((const char *)path, open_flags);
    } while (fd < 0 && errno == EINTR);
    if (fd < 0) return -1;
    if (fstat(fd, &info) != 0 || !S_ISREG(info.st_mode) || info.st_size < 0) {
        close(fd);
        return -1;
    }
#ifdef O_NONBLOCK
    int flags = fcntl(fd, F_GETFL);
    if (flags < 0 || fcntl(fd, F_SETFL, flags & ~O_NONBLOCK) != 0) {
        close(fd);
        return -1;
    }
#endif
    if (source_fd >= 0) close(source_fd);
    source_fd = fd;
    return info.st_size;
}

int64_t dewdrop_read_source(int64_t offset, uint8_t *buffer, int64_t count) {
    int64_t total = 0;
    while (total < count) {
        ssize_t n = pread(source_fd, buffer + total, (size_t)(count - total), offset + total);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) return n;
        total += n;
    }
    return total;
}

int64_t dewdrop_output_is_source(const uint8_t *path) {
    struct stat source;
    struct stat output;
    if (source_fd < 0 || fstat(source_fd, &source) != 0) return 0;
    if (stat((const char *)path, &output) != 0) return 0;
    return source.st_dev == output.st_dev && source.st_ino == output.st_ino;
}

void dewdrop_close_source(void) {
    if (source_fd >= 0) close(source_fd);
    source_fd = -1;
}

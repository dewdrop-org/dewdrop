#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <sys/stat.h>
#include <unistd.h>

static int source_fd = -1;

int64_t dewdrop_open_source(const uint8_t *path) {
    struct stat info;
    if (stat((const char *)path, &info) != 0 || !S_ISREG(info.st_mode)) return -1;
    int fd = open((const char *)path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return -1;
    if (fstat(fd, &info) != 0 || !S_ISREG(info.st_mode) || info.st_size < 0) {
        close(fd);
        return -1;
    }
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

void dewdrop_close_source(void) {
    if (source_fd >= 0) close(source_fd);
    source_fd = -1;
}

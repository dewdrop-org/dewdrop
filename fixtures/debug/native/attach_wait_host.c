#include <stdint.h>

#if defined(__APPLE__)
extern long read(int fd, void *buffer, unsigned long length);
extern long write(int fd, const void *buffer, unsigned long length);
extern int *__error(void);
#else
extern int64_t ddf_read(uint32_t fd, void *buffer, uint64_t length);
extern int64_t dd_os_write(uint32_t fd, const void *buffer, uint64_t length);
#endif

uint32_t dh_attach_wait(uint32_t input) {
    const char ready = 'R';
    char command = 0;
    int64_t length;
#if defined(__APPLE__)
    if (write(1, &ready, 1) != 1) return 0;
    do {
        length = read(0, &command, 1);
    } while (length < 0 && *__error() == 4);  /* EINTR */
#else
    if (dd_os_write(1, &ready, 1) != 1) return 0;
    do {
        length = ddf_read(0, &command, 1);
    } while (length == -4);  /* EINTR from the Linux syscall boundary. */
#endif
    return length == 1 && command == 'x' ? input + 1 : 0;
}

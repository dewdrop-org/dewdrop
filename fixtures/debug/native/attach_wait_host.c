#include <stdint.h>

#if defined(_WIN32) && defined(__x86_64__)
#define DEW_ABI __attribute__((sysv_abi))
#else
#define DEW_ABI
#endif

#if defined(_WIN32)
extern DEW_ABI uintptr_t ddf_win_standard(uint32_t which);
extern DEW_ABI uint32_t ddf_win_read(uintptr_t handle, void *buffer, uint32_t size,
                                    uint32_t *received, void *overlapped);
extern DEW_ABI uint32_t ddf_win_write(uintptr_t handle, const void *buffer, uint32_t size,
                                     uint32_t *written, void *overlapped);
#elif defined(__APPLE__)
extern long read(int fd, void *buffer, unsigned long length);
extern long write(int fd, const void *buffer, unsigned long length);
extern int *__error(void);
#else
extern int64_t ddf_read(uint32_t fd, void *buffer, uint64_t length);
extern int64_t dd_os_write(uint32_t fd, const void *buffer, uint64_t length);
#endif

DEW_ABI uint32_t dh_attach_wait(uint32_t input) {
    const char ready = 'R';
    char command = 0;
#if defined(_WIN32)
    uint32_t written = 0, length = 0;
    uintptr_t output = ddf_win_standard((uint32_t)-11);  /* STD_OUTPUT_HANDLE */
    uintptr_t input_handle = ddf_win_standard((uint32_t)-10);  /* STD_INPUT_HANDLE */
    if (!ddf_win_write(output, &ready, 1, &written, 0) || written != 1) return 0;
    if (!ddf_win_read(input_handle, &command, 1, &length, 0)) return 0;
#elif defined(__APPLE__)
    int64_t length;
    if (write(1, &ready, 1) != 1) return 0;
    do {
        length = read(0, &command, 1);
    } while (length < 0 && *__error() == 4);  /* EINTR */
#else
    int64_t length;
    if (dd_os_write(1, &ready, 1) != 1) return 0;
    do {
        length = ddf_read(0, &command, 1);
    } while (length == -4);  /* EINTR from the Linux syscall boundary. */
#endif
    return length == 1 && command == 'x' ? input + 1 : 0;
}

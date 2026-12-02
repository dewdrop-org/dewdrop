#include <stdatomic.h>
#include <stdint.h>

#if defined(_WIN32) && defined(__x86_64__)
#define DEW_ABI __attribute__((sysv_abi))
#else
#define DEW_ABI
#endif

extern DEW_ABI uint64_t dd_task_spawn(uint32_t argument, uintptr_t entry, uint32_t arity);
extern DEW_ABI uint32_t dd_task_join(uint64_t handle, uint32_t outstanding);
extern DEW_ABI uint32_t dw_debug_worker(uint32_t value);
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

static _Atomic uint32_t ready;
static _Atomic uint32_t released;
static _Atomic uint32_t published;
static uint64_t worker;

DEW_ABI uint32_t dh_start_debug_worker(uint32_t value) {
    worker = dd_task_spawn(value, (uintptr_t)&dw_debug_worker, 1);
    while (!atomic_load(&ready)) {}
    return 1;
}

DEW_ABI uint32_t dh_wait_for_release(uint32_t value) {
    atomic_store(&ready, 1);
    while (!atomic_load(&released)) {}
    return value;
}

DEW_ABI uint32_t dh_publish_debug_value(uint32_t value) {
    atomic_store(&published, value);
    return value;
}

DEW_ABI uint32_t dh_await_debug_worker(void) {
    atomic_store(&released, 1);
    uint32_t value;
    while (!(value = atomic_load(&published))) {}
    return value;
}

DEW_ABI uint32_t dh_join_debug_worker(void) {
    return dd_task_join(worker, 1);
}

DEW_ABI uint32_t dh_wait_for_host_input(void) {
    const char marker = 'W';
    char input = 0;
#if defined(_WIN32)
    uint32_t written = 0, length = 0;
    uintptr_t output = ddf_win_standard((uint32_t)-11);
    uintptr_t stdin_handle = ddf_win_standard((uint32_t)-10);
    if (!ddf_win_write(output, &marker, 1, &written, 0) || written != 1) return 0;
    if (!ddf_win_read(stdin_handle, &input, 1, &length, 0)) return 0;
#elif defined(__APPLE__)
    if (write(1, &marker, 1) != 1) return 0;
    long length;
    do {
        length = read(0, &input, 1);
    } while (length < 0 && *__error() == 4);  /* EINTR */
#else
    if (dd_os_write(1, &marker, 1) != 1) return 0;
    int64_t length;
    do {
        length = ddf_read(0, &input, 1);
    } while (length == -4);  /* EINTR from the Linux syscall boundary. */
#endif
    return length == 1 && input == 'x';
}

#include <stdatomic.h>
#include <stdint.h>

extern uint64_t dd_task_spawn(uint32_t argument, uintptr_t entry, uint32_t arity);
extern uint32_t dd_task_join(uint64_t handle, uint32_t outstanding);
extern uint32_t dw_debug_worker(uint32_t value);
extern int64_t ddf_read(uint32_t fd, void *buffer, uint64_t length);
extern int64_t dd_os_write(uint32_t fd, const void *buffer, uint64_t length);

static _Atomic uint32_t ready;
static _Atomic uint32_t released;
static _Atomic uint32_t published;
static uint64_t worker;

uint32_t dh_start_debug_worker(uint32_t value) {
    worker = dd_task_spawn(value, (uintptr_t)&dw_debug_worker, 1);
    while (!atomic_load(&ready)) {}
    return 1;
}

uint32_t dh_wait_for_release(uint32_t value) {
    atomic_store(&ready, 1);
    while (!atomic_load(&released)) {}
    return value;
}

uint32_t dh_publish_debug_value(uint32_t value) {
    atomic_store(&published, value);
    return value;
}

uint32_t dh_await_debug_worker(void) {
    atomic_store(&released, 1);
    uint32_t value;
    while (!(value = atomic_load(&published))) {}
    return value;
}

uint32_t dh_join_debug_worker(void) {
    return dd_task_join(worker, 1);
}

uint32_t dh_wait_for_host_input(void) {
    const char marker = 'W';
    char input = 0;
    if (dd_os_write(1, &marker, 1) != 1) return 0;
    int64_t length;
    do {
        length = ddf_read(0, &input, 1);
    } while (length == -4);  /* EINTR from the Linux syscall boundary. */
    return length == 1 && input == 'x';
}

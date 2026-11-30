#include <stdatomic.h>
#include <stdint.h>

#if defined(_WIN32) && defined(__x86_64__)
#define DEW_ABI __attribute__((sysv_abi))
#else
#define DEW_ABI
#endif

extern DEW_ABI uint64_t dd_task_spawn(uint32_t argument, uintptr_t entry, uint32_t arity);
extern DEW_ABI uint32_t dd_task_join(uint64_t handle, uint32_t outstanding);
extern uintptr_t dd_os_thread_key(void);
extern DEW_ABI uint32_t dd_callback(void);
extern DEW_ABI uint32_t dd_enter(uint32_t permit);
extern DEW_ABI uint32_t dd_leave(void);
extern DEW_ABI uint32_t dw_thread_probe(uint32_t argument);

static _Atomic uint32_t calls[5];
static _Atomic uintptr_t keys[5];
static _Atomic uint32_t hold;
static _Atomic uint32_t released;
static _Atomic uint32_t callback_granted;
static uint32_t argument_count;

static void spin_hint(void) {
#if defined(__x86_64__)
    __asm__ volatile("pause");
#elif defined(__aarch64__)
    __asm__ volatile("yield");
#endif
}

DEW_ABI uint32_t dh_task_argument(void) {
    ++argument_count;
    return 42;
}

DEW_ABI uint32_t dh_task_argument_count(void) {
    return argument_count;
}

DEW_ABI uint32_t dh_task_rendezvous(uint32_t argument) {
    atomic_store(&keys[argument], dd_os_thread_key());
    atomic_fetch_add(&calls[argument], 1);
    dd_enter(1);
    if (dd_callback()) atomic_store(&callback_granted, 1);
    dd_leave();
    if (argument <= atomic_load(&hold)) {
        while (!atomic_load(&released)) {
            spin_hint();
        }
    }
    return argument;
}

static uint64_t spawn(uint32_t argument) {
    return dd_task_spawn(argument, (uintptr_t)&dw_thread_probe, 1);
}

static void wait_until_called(uint32_t argument) {
    while (!atomic_load(&calls[argument])) {
        spin_hint();
    }
}

#ifndef PROBE_WORKERS
#define PROBE_WORKERS 2
#endif

DEW_ABI uint32_t dh_task_probe(void) {
    const uintptr_t owner = dd_os_thread_key();
    atomic_store(&hold, PROBE_WORKERS);
    const uint64_t first = spawn(1);
    wait_until_called(1);
    if (atomic_load(&keys[1]) == owner) return 1;
    const uint64_t second = spawn(2);
#if PROBE_WORKERS == 1
    // Worker one is held inside Dew. Slot two fills the queue and slot three
    // has to run inline. Joining slot two must steal it from the queue.
    const uint64_t third = spawn(3);
    if (atomic_load(&keys[3]) != owner || atomic_load(&calls[2]) != 0) return 2;
    if (dd_task_join(third, 1) != 305 || dd_task_join(second, 1) != 303) return 3;
    if (atomic_load(&keys[2]) != owner) return 4;
    atomic_store(&released, 1);
#else
    wait_until_called(2);
    if (atomic_load(&keys[2]) == owner || atomic_load(&keys[1]) == atomic_load(&keys[2])) return 2;
    atomic_store(&released, 1);
    if (dd_task_join(second, 1) != 303) return 3;
#endif
    if (dd_task_join(first, 1) != 301) return 5;
    for (unsigned i = 0; i < 2000; ++i) {
        if (dd_task_join(spawn(4), 1) != 307) return 6;
    }
    if (atomic_load(&calls[1]) != 1 || atomic_load(&calls[2]) != 1 ||
        atomic_load(&calls[4]) != 2000 || atomic_load(&callback_granted)) return 7;
    return 42;
}

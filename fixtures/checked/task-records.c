#include <stdatomic.h>
#include <stdint.h>

#if defined(_WIN32) && defined(__x86_64__)
#define DEW_ABI __attribute__((sysv_abi))
#else
#define DEW_ABI
#endif

extern DEW_ABI uint64_t dd_task_spawn(uint32_t argument, uintptr_t entry, uint32_t arity);
extern DEW_ABI uint32_t dd_task_join(uint64_t handle, uint32_t outstanding);

static _Atomic uint32_t completed;

static DEW_ABI uint32_t record_worker(uint32_t argument) {
    atomic_store_explicit(&completed, argument, memory_order_release);
    return argument ^ UINT32_C(0x87654321);
}

static DEW_ABI uint32_t record_worker_without_argument(void) {
    return UINT32_C(0xfedcba98);
}

DEW_ABI uint32_t dh_task_record_probe(void) {
    uint64_t handles[64];
    for (uint32_t index = 0; index < 64; ++index) {
        const uint32_t argument = index + 1;
        handles[index] = dd_task_spawn(argument, (uintptr_t)record_worker, 1);
        if ((handles[index] & UINT32_C(0xffffffff)) != ((uint64_t)argument << 1)) return 2;
        if ((handles[index] >> 32) == 0) return 2;
        // With one worker, wait for the task to start so the queue stays
        // available. Its record still belongs to us until we join it.
        while (atomic_load_explicit(&completed, memory_order_acquire) != argument) {
        }
    }

    const uint64_t overflow = dd_task_spawn(0, (uintptr_t)record_worker_without_argument, 0);
    if ((overflow & 1) == 0 || dd_task_join(overflow, 1) != UINT32_C(0xfedcba98)) return 3;

    for (uint32_t remaining = 64; remaining != 0; --remaining) {
        if (dd_task_join(handles[remaining - 1], 1) != (remaining ^ UINT32_C(0x87654321))) return 4;
    }

    const uint64_t reused = dd_task_spawn(0, (uintptr_t)record_worker_without_argument, 0);
    if ((reused & UINT32_C(0xffffffff)) != 2 || (reused >> 32) <= (handles[0] >> 32) ||
        dd_task_join(reused, 1) != UINT32_C(0xfedcba98)) return 5;
    if (dd_task_join(0, 0) != 0) return 6;
    return 42;
}

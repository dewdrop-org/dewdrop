// Foreign functions supplied by the checker for the hard-slice fixture.
#include <stdint.h>

#if defined(_WIN32) && defined(__x86_64__)
#define DEW_ABI __attribute__((sysv_abi))
#else
#define DEW_ABI
#endif

extern DEW_ABI uint32_t dw_on_event(uint32_t);
extern DEW_ABI uint32_t dd_mark_impl(void);
extern DEW_ABI uint32_t dd_depth(void);
extern DEW_ABI uint32_t dd_assert(uint32_t);

void dd_check_on_foreign_thread(void *result) {
    __atomic_store_n((uint32_t *)result, dw_on_event(99), __ATOMIC_RELEASE);
}

#if defined(__linux__)
extern long dd_check_clone(void *, uint32_t *, const void *, uint32_t *);
extern long dd_check_wait(uint32_t *);

static _Alignas(16) unsigned char probe_stack[65536];
static uintptr_t child_tls = (uintptr_t)&child_tls;

static void run_probe(uint32_t *rejected) {
    uint32_t done = 1;
    long child = dd_check_clone(probe_stack + sizeof(probe_stack), &done, &child_tls, rejected);
    dd_assert(child > 0);
    while (__atomic_load_n(&done, __ATOMIC_ACQUIRE) != 0) {
        long result = dd_check_wait(&done);
        dd_assert(result == 0 || result == -4 || result == -11);
    }
}
#else
extern int dd_os_spawn_probe(void (*routine)(void *), void *argument);

static void run_probe(uint32_t *rejected) {
    dd_assert(dd_os_spawn_probe(dd_check_on_foreign_thread, rejected) != 0);
}
#endif

DEW_ABI uint32_t dh_host_event(uint32_t level) {
    if (level == 1) {
        uint32_t rejected = 0;
        run_probe(&rejected);
        dd_assert(__atomic_load_n(&rejected, __ATOMIC_ACQUIRE) == UINT32_MAX);
    }
    uint32_t mark = dd_mark_impl(), depth = dd_depth();
    uint32_t result = dw_on_event(level);
    dd_assert(mark == dd_mark_impl() && depth == dd_depth());
    dd_assert(dw_on_event(99) == UINT32_MAX);
    return result;
}

DEW_ABI uint32_t dh_denied_probe(uint32_t level) {
    return dw_on_event(level);
}

DEW_ABI uint32_t dh_host_abi(uint32_t a, uint32_t b, uint32_t c, uint32_t d, uint32_t e, uint32_t f) {
    return a + 10 * b + 100 * c + 1000 * d + 10000 * e + 100000 * f;
}

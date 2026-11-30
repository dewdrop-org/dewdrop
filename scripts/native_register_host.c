// Checker ABI helpers. Floating-point flags are read and written directly so
// the fixture is independent of the C library on each architecture.
#include <stdbool.h>
#include <stdint.h>

extern uint32_t dw_clobber(uint32_t);

uint32_t dh_tick(uint32_t a) {
    return dw_clobber(a) == 5u * a + 6u ? a + 7u : 0u;
}

double dh_mix(float a, uint64_t b, double c, int64_t d) {
    return b == UINT64_MAX && d == -9 ? a + c : 0.0;
}

float dh_nan(bool signaling) {
    uint32_t bits = signaling ? 0x7f800001u : 0x7fc00001u;
    float value;
    __builtin_memcpy(&value, &bits, sizeof(value));
    return value;
}

uint32_t dh_clear_fp_flags(void) {
#if defined(__x86_64__)
    uint32_t flags;
    __asm__ volatile("stmxcsr %0" : "=m"(flags));
    flags &= ~63u;
    __asm__ volatile("ldmxcsr %0" : : "m"(flags));
#elif defined(__aarch64__)
    __asm__ volatile("msr fpsr, xzr");
#elif defined(__riscv)
    __asm__ volatile("csrw fflags, zero");
#endif
    return 0;
}

bool dh_invalid_fp(void) {
#if defined(__x86_64__)
    uint32_t flags;
    __asm__ volatile("stmxcsr %0" : "=m"(flags));
    return (flags & 1) != 0;
#elif defined(__aarch64__)
    uint64_t flags;
    __asm__ volatile("mrs %0, fpsr" : "=r"(flags));
    return (flags & 1) != 0;
#elif defined(__riscv)
    uintptr_t flags;
    __asm__ volatile("csrr %0, fflags" : "=r"(flags));
    return (flags & 16) != 0;
#endif
}

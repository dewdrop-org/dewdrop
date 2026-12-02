#include <stdint.h>

#if defined(_WIN32) && defined(__x86_64__)
__attribute__((sysv_abi))
#endif
uint32_t dh_user_fault(void) {
#if defined(__aarch64__)
    __asm__ volatile(".inst 0");
    __builtin_unreachable();
#else
    __builtin_trap();
#endif
}

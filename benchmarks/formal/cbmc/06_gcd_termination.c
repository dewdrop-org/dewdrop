#include <assert.h>
#include <stdbool.h>
#include <stdint.h>

extern uint32_t nondet_u32(void);
extern uint64_t nondet_u64(void);
extern void __CPROVER_assume(_Bool cond);

static uint32_t gcd(uint32_t a, uint32_t b) {
    while (b > 0u) {
        uint32_t r = a % b;
        a = b;
        b = r;
    }
    return a;
}

int main(void) {
    uint32_t a = nondet_u32(), b = nondet_u32();
    __CPROVER_assume(a <= 255u && b <= 255u);
    (void)gcd(a, b);
    return 0;
}

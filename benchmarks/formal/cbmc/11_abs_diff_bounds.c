#include <assert.h>
#include <stdbool.h>
#include <stdint.h>

extern uint32_t nondet_u32(void);
extern void __CPROVER_assume(_Bool cond);

static uint32_t abs_diff(uint32_t a, uint32_t b) {
    return a >= b ? (a - b) : (b - a);
}

int main(void) {
    uint32_t a = nondet_u32(), b = nondet_u32();
    uint32_t d1 = abs_diff(a, b);
    uint32_t d2 = abs_diff(b, a);
    assert(d1 == d2);
    assert(d1 <= a || d1 <= b);
    return 0;
}

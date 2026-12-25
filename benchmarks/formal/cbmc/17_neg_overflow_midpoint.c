#include <assert.h>
#include <stdbool.h>
#include <stdint.h>

extern uint32_t nondet_u32(void);
extern void __CPROVER_assume(_Bool cond);

static uint32_t bad_midpoint(uint32_t lo, uint32_t hi) {
    return (lo + hi) / 2u;
}

int main(void) {
    uint32_t lo = nondet_u32(), hi = nondet_u32();
    __CPROVER_assume(lo <= hi);
    uint32_t m = bad_midpoint(lo, hi);
    assert(m >= lo && m <= hi);
    return 0;
}

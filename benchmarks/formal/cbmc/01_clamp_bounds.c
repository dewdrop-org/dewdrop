#include <assert.h>
#include <stdbool.h>
#include <stdint.h>

extern uint32_t nondet_u32(void);
extern uint64_t nondet_u64(void);
extern void __CPROVER_assume(_Bool cond);

static uint32_t clamp_u32(uint32_t x, uint32_t lo, uint32_t hi) {
    return x < lo ? lo : (x > hi ? hi : x);
}

int main(void) {
    uint32_t x = nondet_u32(), lo = nondet_u32(), hi = nondet_u32();
    __CPROVER_assume(lo <= hi);
    uint32_t r = clamp_u32(x, lo, hi);
    assert(r >= lo && r <= hi);
    return 0;
}

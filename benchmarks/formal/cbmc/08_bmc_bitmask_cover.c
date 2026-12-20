#include <assert.h>
#include <stdbool.h>
#include <stdint.h>

extern uint32_t nondet_u32(void);
extern uint64_t nondet_u64(void);
extern void __CPROVER_assume(_Bool cond);

static uint32_t bitmask_cover(uint32_t x) {
    x |= x >> 1;
    x |= x >> 2;
    x |= x >> 4;
    x |= x >> 8;
    x |= x >> 16;
    return x;
}

int main(void) {
    uint32_t x = nondet_u32();
    __CPROVER_assume(x <= 4095u);
    uint32_t y = bitmask_cover(x);
    assert(y >= x && ((y + 1u) & y) == 0u);
    return 0;
}

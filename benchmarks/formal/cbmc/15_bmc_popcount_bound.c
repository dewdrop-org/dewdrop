#include <assert.h>
#include <stdbool.h>
#include <stdint.h>

extern uint32_t nondet_u32(void);
extern void __CPROVER_assume(_Bool cond);

static uint32_t popcount8(uint32_t x) {
    return (x & 1u) +
           ((x >> 1u) & 1u) +
           ((x >> 2u) & 1u) +
           ((x >> 3u) & 1u) +
           ((x >> 4u) & 1u) +
           ((x >> 5u) & 1u) +
           ((x >> 6u) & 1u) +
           ((x >> 7u) & 1u);
}

int main(void) {
    uint32_t x = nondet_u32();
    __CPROVER_assume(x <= 255u);
    uint32_t c = popcount8(x);
    assert(c <= 8u);
    assert((c == 0u) == (x == 0u));
    assert(c + popcount8(255u - x) == 8u);
    return 0;
}

#include <assert.h>
#include <stdbool.h>
#include <stdint.h>

extern uint32_t nondet_u32(void);
extern void __CPROVER_assume(_Bool cond);

static uint32_t bsearch_u32(const uint32_t *xs, uint32_t len, uint32_t target) {
    uint32_t lo = 0u, hi = len;
    while (lo < hi) {
        uint32_t mid = lo + (hi - lo) / 2u;
        uint32_t v = xs[mid];
        if (v == target) return mid;
        if (v < target) lo = mid + 1u;
        else hi = mid;
    }
    return len;
}

int main(void) {
    uint32_t xs[16];
    uint32_t len = nondet_u32();
    __CPROVER_assume(len <= 16u);
    uint32_t target = nondet_u32();
    uint32_t idx = bsearch_u32(xs, len, target);
    assert(idx <= len);
    return 0;
}

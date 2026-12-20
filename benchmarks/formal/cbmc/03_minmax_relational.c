#include <assert.h>
#include <stdbool.h>
#include <stdint.h>

extern uint32_t nondet_u32(void);
extern uint64_t nondet_u64(void);
extern void __CPROVER_assume(_Bool cond);

static uint64_t min_u64(uint64_t a, uint64_t b) { return a < b ? a : b; }
static uint64_t max_u64(uint64_t a, uint64_t b) { return a > b ? a : b; }

int main(void) {
    uint64_t a = nondet_u64(), b = nondet_u64();
    uint64_t mn = min_u64(a, b);
    uint64_t mx = max_u64(a, b);
    assert(mn <= a && mn <= b);
    assert(mx >= a && mx >= b);
    return 0;
}

#include <assert.h>
#include <stdbool.h>
#include <stdint.h>

extern uint32_t nondet_u32(void);
extern uint64_t nondet_u64(void);
extern void __CPROVER_assume(_Bool cond);

static uint32_t find_first(const uint32_t *xs, uint32_t len, uint32_t target) {
    uint32_t i = 0;
    while (i < len) {
        if (xs[i] == target) return i;
        i++;
    }
    return len;
}

int main(void) {
    uint32_t xs[16];
    uint32_t len = nondet_u32(), target = nondet_u32();
    __CPROVER_assume(len <= 16u);
    uint32_t idx = find_first(xs, len, target);
    assert(idx <= len);
    return 0;
}

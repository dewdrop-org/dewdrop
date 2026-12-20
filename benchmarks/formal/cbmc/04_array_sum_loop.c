#include <assert.h>
#include <stdbool.h>
#include <stdint.h>

extern uint32_t nondet_u32(void);
extern uint64_t nondet_u64(void);
extern void __CPROVER_assume(_Bool cond);

static uint32_t sum_array(const uint32_t *xs, uint32_t len) {
    uint32_t i = 0, acc = 0;
    while (i < len) {
        acc += xs[i];
        i++;
    }
    return acc;
}

int main(void) {
    uint32_t xs[16];
    uint32_t len = nondet_u32();
    __CPROVER_assume(len <= 16u);
    (void)sum_array(xs, len);
    return 0;
}

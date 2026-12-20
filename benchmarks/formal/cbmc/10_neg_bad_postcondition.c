#include <assert.h>
#include <stdbool.h>
#include <stdint.h>

extern uint32_t nondet_u32(void);
extern uint64_t nondet_u64(void);
extern void __CPROVER_assume(_Bool cond);

static uint32_t bad_add(uint32_t a, uint32_t b) {
    return a + b;
}

int main(void) {
    uint32_t a = nondet_u32(), b = nondet_u32();
    __CPROVER_assume(a <= 100u && b <= 100u);
    uint32_t r = bad_add(a, b);
    assert(r <= 50u);
    return 0;
}

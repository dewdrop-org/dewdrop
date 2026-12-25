#include <assert.h>
#include <stdbool.h>
#include <stdint.h>

extern uint32_t nondet_u32(void);
extern void __CPROVER_assume(_Bool cond);

static uint32_t bad_next_index(uint32_t i) {
    return i + 1u;
}

int main(void) {
    uint32_t i = nondet_u32(), len = nondet_u32();
    __CPROVER_assume(i <= len && len <= 1000u);
    uint32_t r = bad_next_index(i);
    assert(r <= len);
    return 0;
}

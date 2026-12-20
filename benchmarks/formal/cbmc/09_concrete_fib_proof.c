#include <assert.h>
#include <stdbool.h>
#include <stdint.h>

extern uint32_t nondet_u32(void);
extern uint64_t nondet_u64(void);
extern void __CPROVER_assume(_Bool cond);

static uint32_t fib_iter(uint32_t n) {
    uint32_t a = 0, b = 1, i = 0;
    while (i < n) {
        uint32_t next = a + b;
        a = b;
        b = next;
        i++;
    }
    return a;
}

int main(void) {
    assert(fib_iter(0u) == 0u);
    assert(fib_iter(1u) == 1u);
    assert(fib_iter(10u) == 55u);
    assert(fib_iter(20u) == 6765u);
    assert(fib_iter(30u) == 832040u);
    return 0;
}

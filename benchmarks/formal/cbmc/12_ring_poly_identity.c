#include <assert.h>
#include <stdbool.h>
#include <stdint.h>

extern uint8_t nondet_u8(void);
extern void __CPROVER_assume(_Bool cond);

int main(void) {
    uint16_t a = nondet_u8(), b = nondet_u8();
    __CPROVER_assume(a <= 100u && b <= 100u);
    uint16_t lhs = (uint16_t)((a + b) * (a + b));
    uint16_t rhs = (uint16_t)(a * a + 2u * a * b + b * b);
    assert(lhs == rhs);
    return 0;
}

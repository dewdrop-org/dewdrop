#include <assert.h>
#include <stdbool.h>
#include <stdint.h>

extern uint32_t nondet_u32(void);

int main(void) {
    uint32_t a = nondet_u32(), b = nondet_u32();
    uint32_t x1 = a ^ b;
    uint32_t y1 = x1 ^ b;
    uint32_t x2 = x1 ^ y1;
    assert(y1 == a && x2 == b);
    return 0;
}

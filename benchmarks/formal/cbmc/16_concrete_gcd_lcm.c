#include <assert.h>
#include <stdint.h>

static uint32_t gcd_iter(uint32_t a, uint32_t b) {
    while (b > 0u) {
        uint32_t r = a % b;
        a = b;
        b = r;
    }
    return a;
}

static uint32_t lcm_u32(uint32_t a, uint32_t b) {
    uint32_t g = gcd_iter(a, b);
    return g == 0u ? 0u : (a / g) * b;
}

int main(void) {
    assert(gcd_iter(48u, 18u) == 6u);
    assert(gcd_iter(1071u, 462u) == 21u);
    assert(gcd_iter(17u, 13u) == 1u);
    assert(gcd_iter(0u, 42u) == 42u);
    assert(lcm_u32(12u, 18u) == 36u);
    assert(lcm_u32(21u, 6u) == 42u);
    return 0;
}

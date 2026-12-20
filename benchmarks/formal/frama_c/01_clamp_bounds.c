#include <stdint.h>

/*@ requires lo <= hi;
    assigns \nothing;
    ensures lo <= \result <= hi;
*/
uint32_t clamp_u32(uint32_t x, uint32_t lo, uint32_t hi) {
    if (x < lo) return lo;
    if (x > hi) return hi;
    return x;
}

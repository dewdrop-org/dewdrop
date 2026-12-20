#include <stdint.h>

/*@ requires x <= 4095;
    assigns \nothing;
    ensures \result >= x && ((\result + 1) & \result) == 0;
*/
uint32_t bitmask_cover(uint32_t x) {
    x |= x >> 1;
    x |= x >> 2;
    x |= x >> 4;
    x |= x >> 8;
    x |= x >> 16;
    return x;
}

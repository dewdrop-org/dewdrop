#include <stdint.h>

/*@ assigns \nothing;
    ensures \result == 1;
*/
int xor_swap_correct(uint32_t a, uint32_t b) {
    uint32_t x1 = a ^ b;
    uint32_t y1 = x1 ^ b;
    uint32_t x2 = x1 ^ y1;
    return (y1 == a && x2 == b) ? 1 : 0;
}

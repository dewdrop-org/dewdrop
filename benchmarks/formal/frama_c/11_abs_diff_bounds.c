#include <stdint.h>

/*@ assigns \nothing;
    ensures \result == (a >= b ? a - b : b - a);
    ensures \result <= a || \result <= b;
*/
uint32_t abs_diff(uint32_t a, uint32_t b) {
    return a >= b ? (a - b) : (b - a);
}

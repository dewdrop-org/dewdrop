#include <stdint.h>

/*@ requires lo <= hi;
    assigns \nothing;
    ensures lo <= \result <= hi;
*/
uint32_t bad_midpoint(uint32_t lo, uint32_t hi) {
    return (lo + hi) / 2u;
}

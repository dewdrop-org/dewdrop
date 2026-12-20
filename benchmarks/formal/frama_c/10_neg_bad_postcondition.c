#include <stdint.h>

/*@ requires a <= 100 && b <= 100;
    assigns \nothing;
    ensures \result <= 50;
*/
uint32_t bad_add(uint32_t a, uint32_t b) {
    return a + b;
}

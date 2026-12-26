#include <stdint.h>

/*@ requires a <= 1000 && b <= 1000;
    assigns \nothing;
    ensures \result == a * a + 2 * a * b + b * b;
*/
uint32_t sq_add_identity(uint32_t a, uint32_t b) {
    return (a + b) * (a + b);
}

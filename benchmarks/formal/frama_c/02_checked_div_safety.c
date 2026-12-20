#include <stdint.h>

/*@ requires a <= 1000;
    requires 1 <= b <= 100;
    assigns \nothing;
    ensures \result <= 1000;
*/
uint32_t safe_div(uint32_t a, uint32_t b) {
    return a / b;
}

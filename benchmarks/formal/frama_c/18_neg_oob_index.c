#include <stdint.h>

/*@ requires i <= len && len <= 1000;
    assigns \nothing;
    ensures \result <= len;
*/
uint32_t bad_next_index(uint32_t i, uint32_t len) {
    return i + 1u;
}

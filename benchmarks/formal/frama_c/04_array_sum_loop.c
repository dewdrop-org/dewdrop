#include <stdint.h>

/*@ requires \valid_read(xs + (0 .. len - 1));
    assigns \nothing;
*/
uint32_t sum_array(const uint32_t *xs, uint32_t len) {
    uint32_t i = 0;
    uint32_t acc = 0;
    /*@ loop invariant 0 <= i <= len;
        loop assigns i, acc;
        loop variant len - i;
    */
    while (i < len) {
        acc += xs[i];
        i++;
    }
    return acc;
}

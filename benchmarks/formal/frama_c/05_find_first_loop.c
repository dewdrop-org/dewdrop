#include <stdint.h>

/*@ requires \valid_read(xs + (0 .. len - 1));
    assigns \nothing;
    ensures \result <= len;
*/
uint32_t find_first(const uint32_t *xs, uint32_t len, uint32_t target) {
    uint32_t i = 0;
    /*@ loop invariant 0 <= i <= len;
        loop assigns i;
        loop variant len - i;
    */
    while (i < len) {
        if (xs[i] == target) return i;
        i++;
    }
    return len;
}

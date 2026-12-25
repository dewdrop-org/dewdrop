#include <stdint.h>

/*@ requires \valid_read(xs + (0 .. len - 1));
    assigns \nothing;
    ensures \result <= len;
*/
uint32_t bsearch_u32(const uint32_t *xs, uint32_t len, uint32_t target) {
    uint32_t lo = 0u, hi = len;
    /*@ loop invariant 0 <= lo <= hi <= len;
        loop assigns lo, hi;
        loop variant hi - lo;
    */
    while (lo < hi) {
        uint32_t mid = lo + (hi - lo) / 2u;
        uint32_t v = xs[mid];
        if (v == target) return mid;
        if (v < target) lo = mid + 1u;
        else hi = mid;
    }
    return len;
}

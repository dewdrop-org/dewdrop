#include <stdint.h>

/*@ assigns \nothing;
    ensures \result <= a && \result <= b;
*/
uint64_t min_u64(uint64_t a, uint64_t b) {
    return a < b ? a : b;
}

/*@ assigns \nothing;
    ensures \result >= a && \result >= b;
*/
uint64_t max_u64(uint64_t a, uint64_t b) {
    return a > b ? a : b;
}

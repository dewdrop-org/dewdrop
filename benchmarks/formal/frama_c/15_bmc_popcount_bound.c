#include <stdint.h>

/*@ requires x <= 255;
    assigns \nothing;
    ensures \result <= 8;
    ensures (\result == 0) <==> (x == 0);
*/
uint32_t popcount8(uint32_t x) {
    return (x & 1u) +
           ((x >> 1u) & 1u) +
           ((x >> 2u) & 1u) +
           ((x >> 3u) & 1u) +
           ((x >> 4u) & 1u) +
           ((x >> 5u) & 1u) +
           ((x >> 6u) & 1u) +
           ((x >> 7u) & 1u);
}

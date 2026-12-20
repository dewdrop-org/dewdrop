#include <stdint.h>

/*@ assigns \nothing; */
uint32_t gcd(uint32_t a, uint32_t b) {
    /*@ loop assigns a, b;
        loop variant b;
    */
    while (b > 0u) {
        uint32_t r = a % b;
        a = b;
        b = r;
    }
    return a;
}

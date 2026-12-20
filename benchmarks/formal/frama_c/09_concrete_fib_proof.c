#include <stdint.h>

/*@ requires n <= 30;
    assigns \nothing;
*/
uint32_t fib_iter(uint32_t n) {
    uint32_t a = 0, b = 1, i = 0;
    /*@ loop invariant 0 <= i <= n;
        loop assigns i, a, b;
        loop variant n - i;
    */
    while (i < n) {
        uint32_t next = a + b;
        a = b;
        b = next;
        i++;
    }
    return a;
}

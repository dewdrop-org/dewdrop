#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>

static uint64_t steps(uint64_t n) {
    uint64_t count = 0;
    while (n != 1) {
        if ((n & 1ULL) == 0) n >>= 1;
        else n = n * 3ULL + 1ULL;
        count++;
    }
    return count;
}

int main(void) {
    uint64_t total = 0;
    for (uint64_t i = 1; i <= 1000000ULL; i++) {
        total += steps(i);
    }
    printf("%" PRIu64 "\n", total);
    return 0;
}

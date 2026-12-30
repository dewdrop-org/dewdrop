#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>

static uint64_t run_lcg(void) {
    uint64_t state = 42;
    for (uint32_t i = 0; i < 50000000u; i++) {
        state = (state * 1103515245ULL + 12345ULL) % 2147483648ULL;
    }
    return state;
}

int main(void) {
    printf("%" PRIu64 "\n", run_lcg());
    return 0;
}

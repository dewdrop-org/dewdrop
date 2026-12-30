#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static uint64_t sum_vec(const uint64_t *v, size_t n) {
    uint64_t acc = 0;
    for (size_t i = 0; i < n; i++) {
        acc += v[i];
    }
    return acc;
}

int main(void) {
    const size_t n = 1000000;
    uint64_t *v = (uint64_t *)malloc(n * sizeof(uint64_t));
    if (!v) return 1;
    for (size_t i = 0; i < n; i++) {
        v[i] = ((uint64_t)i * 17ULL + 3ULL) % 997ULL;
    }
    uint64_t total = 0;
    for (int p = 0; p < 500; p++) {
        total += sum_vec(v, n);
    }
    free(v);
    printf("%" PRIu64 "\n", total);
    return 0;
}

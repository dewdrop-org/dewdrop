#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void radix_sort_u32(uint32_t *a, uint32_t *tmp, size_t n) {
    uint32_t *src = a;
    uint32_t *dst = tmp;
    for (int shift = 0; shift < 32; shift += 8) {
        size_t counts[256] = {0};
        for (size_t i = 0; i < n; i++) counts[(src[i] >> shift) & 0xFFu]++;
        size_t sum = 0;
        for (int b = 0; b < 256; b++) {
            size_t c = counts[b];
            counts[b] = sum;
            sum += c;
        }
        for (size_t i = 0; i < n; i++) {
            uint32_t v = src[i];
            dst[counts[(v >> shift) & 0xFFu]++] = v;
        }
        uint32_t *sw = src; src = dst; dst = sw;
    }
}

int main(void) {
    const size_t n = 2000000;
    uint32_t *data = (uint32_t *)malloc(n * sizeof(uint32_t));
    uint32_t *tmp = (uint32_t *)malloc(n * sizeof(uint32_t));
    if (!data || !tmp) return 1;
    uint64_t state = 42;
    for (size_t i = 0; i < n; i++) {
        state = (state * 1103515245ULL + 12345ULL) % 2147483648ULL;
        data[i] = (uint32_t)state;
    }
    radix_sort_u32(data, tmp, n);
    uint64_t checksum = 0;
    for (size_t i = 0; i < n; i++) {
        if (i > 0 && data[i - 1] > data[i]) {
            free(tmp); free(data);
            return 2;
        }
        checksum = (checksum * 31ULL + data[i]) % 2147483648ULL;
    }
    free(tmp);
    free(data);
    printf("%" PRIu64 "\n", checksum);
    return 0;
}

#include <stdint.h>

static uint32_t __attribute__((noinline)) stencil_2d_signed(const uint32_t *src, int w, int h) {
    uint32_t acc = 0;
    for (int y = 1; y < h - 1; y++) {
        for (int x = 1; x < w - 1; x++) {
            uint32_t s =
                src[(y - 1) * w + (x - 1)] + 2u * src[(y - 1) * w + x] + src[(y - 1) * w + (x + 1)] +
                2u * src[y * w + (x - 1)]  + 4u * src[y * w + x]       + 2u * src[y * w + (x + 1)] +
                src[(y + 1) * w + (x - 1)] + 2u * src[(y + 1) * w + x] + src[(y + 1) * w + (x + 1)];
            acc += s;
        }
    }
    return acc;
}

static uint64_t __attribute__((noinline)) unrolled_u32_bounded(const uint32_t *b, uint64_t *acc, uint64_t ai) {
    for (uint32_t j = 0; j < 16u; j += 4u) {
        acc[j]      += ai * (uint64_t)b[j];
        acc[j + 1u] += ai * (uint64_t)b[j + 1u];
        acc[j + 2u] += ai * (uint64_t)b[j + 2u];
        acc[j + 3u] += ai * (uint64_t)b[j + 3u];
    }
    uint64_t s = 0;
    for (uint32_t j = 0; j < 16u; j++) s += acc[j];
    return s;
}

// Adversarial soundness check: unsigned 32-bit wraparound MUST NOT be turned into 64-bit add!
static uint32_t __attribute__((noinline)) u32_wrap_index(const uint32_t *arr, uint32_t j) {
    uint32_t v0 = arr[(uint32_t)(j + 1u)];
    uint32_t v1 = arr[(int)(j + 2u)];
    return v0 + v1 * 10u;
}

static uint32_t __attribute__((noinline)) ptr_sub_signed_offset(const uint32_t *end_ptr, int k) {
    return *(end_ptr - (k + 1)) + *(end_ptr - (k - 1));
}

int main(void) {
    uint32_t grid[25];
    for (int i = 0; i < 25; i++) grid[i] = (uint32_t)(i + 1);
    uint32_t st = stencil_2d_signed(grid, 5, 5);
    // Center 3x3 cells: indices 6,7,8, 11,12,13, 16,17,18 -> values 7,8,9, 12,13,14, 17,18,19
    // Each symmetric 3x3 blur with weights sum=16 on linear ramp yields 16 * center!
    // Sum of 9 centers = 117 -> 117 * 16 = 1872.
    if (st != 1872u) return 1;

    uint32_t b[16];
    uint64_t acc[16];
    for (uint32_t i = 0; i < 16u; i++) {
        b[i] = i + 1u;
        acc[i] = i * 2u;
    }
    uint64_t us = unrolled_u32_bounded(b, acc, 3ULL);
    // sum(acc_init) = 2 * 120 = 240; sum(3 * b) = 3 * 136 = 408 -> total 648
    if (us != 648ULL) return 2;

    uint32_t small[4] = { 11u, 22u, 33u, 44u };
    // j = 0xFFFFFFFFu -> (uint32_t)(j + 1u) == 0u (11u), (int)(j + 2u) == 1 (22u)
    uint32_t wr = u32_wrap_index(small, 0xFFFFFFFFu);
    if (wr != 11u + 22u * 10u) return 3;

    // end_ptr = small + 4, k = 2 -> end_ptr - 3 = small[1] (22), end_ptr - 1 = small[3] (44)
    uint32_t ps = ptr_sub_signed_offset(small + 4, 2);
    if (ps != 66u) return 4;

    return 0;
}

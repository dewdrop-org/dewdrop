#include <stdint.h>
#include <limits.h>

static int32_t abs32_lt(int32_t x) { return x < 0 ? -x : x; }
static int32_t abs32_le(int32_t x) { return x <= 0 ? -x : x; }
static int32_t abs32_ge(int32_t x) { return x >= 0 ? x : -x; }
static int32_t abs32_gt(int32_t x) { return x > 0 ? x : -x; }
static int32_t abs32_swap(int32_t x) { return 0 > x ? -x : x; }

static int64_t abs64_lt(int64_t x) { return x < 0 ? -x : x; }
static int64_t abs64_ge(int64_t x) { return x >= 0 ? x : -x; }
static int64_t min64_s(int64_t a, int64_t b) { return a < b ? a : b; }
static int64_t max64_s(int64_t a, int64_t b) { return a > b ? a : b; }

static uint16_t green_interp(int a0, int a1, int b0, int b1) {
    if (abs32_lt(b0 - b1) < abs32_lt(a0 - a1)) {
        return (uint16_t)((b0 + b1 + 1) >> 1);
    }
    return (uint16_t)((a0 + a1 + 1) >> 1);
}

static uint32_t bswap32_fn(uint32_t v) {
    return ((v & 0x000000FFu) << 24) | ((v & 0x0000FF00u) << 8) |
           ((v & 0x00FF0000u) >> 8) | ((v & 0xFF000000u) >> 24);
}

static uint64_t bswap64_fn(uint64_t v) {
    return ((v & 0x00000000000000FFULL) << 56) | ((v & 0x000000000000FF00ULL) << 40) |
           ((v & 0x0000000000FF0000ULL) << 24) | ((v & 0x00000000FF000000ULL) << 8) |
           ((v & 0x000000FF00000000ULL) >> 8)  | ((v & 0x0000FF0000000000ULL) >> 24) |
           ((v & 0x00FF000000000000ULL) >> 40) | ((v & 0xFF00000000000000ULL) >> 56);
}

/* Exercises interleaved multi-array indexing (non-adjacent Zba sh2add fusion on RV64) */
static uint32_t stencil_sum(const uint32_t *src, int w, int h) {
    uint32_t acc = 0;
    for (int y = 1; y < h - 1; y++) {
        for (int x = 1; x < w - 1; x++) {
            uint32_t s =
                src[(y - 1) * w + (x - 1)] + 2u * src[(y - 1) * w + x] + src[(y - 1) * w + (x + 1)] +
                2u * src[y * w + (x - 1)] + 4u * src[y * w + x] + 2u * src[y * w + (x + 1)] +
                src[(y + 1) * w + (x - 1)] + 2u * src[(y + 1) * w + x] + src[(y + 1) * w + (x + 1)];
            acc ^= (s >> 4) + (uint32_t)(y * 17 + x);
        }
    }
    return acc;
}

int main(void) {
    /* 1. abs32 edge cases including 0, -1, 1, INT32_MIN, INT32_MAX */
    int32_t vals32[6] = { 0, 1, -1, 123456, -987654, (int32_t)0x80000000u };
    for (int i = 0; i < 6; i++) {
        int32_t x = vals32[i];
        int32_t e = (x < 0) ? (int32_t)(0u - (uint32_t)x) : x;
        if (abs32_lt(x) != e) return 1;
        if (abs32_le(x) != e) return 2;
        if (abs32_ge(x) != e) return 3;
        if (abs32_gt(x) != e) return 4;
        if (abs32_swap(x) != e) return 5;
    }

    /* 2. abs64 & min64/max64 edge cases */
    int64_t vals64[5] = { 0, 42, -42, 0x123456789abcdefLL, (int64_t)0x8000000000000000ULL };
    for (int i = 0; i < 5; i++) {
        int64_t x = vals64[i];
        int64_t e = (x < 0) ? (int64_t)(0ULL - (uint64_t)x) : x;
        if (abs64_lt(x) != e) return 6;
        if (abs64_ge(x) != e) return 7;
    }
    if (min64_s(-10000000000LL, 5000000000LL) != -10000000000LL) return 8;
    if (max64_s(-10000000000LL, 5000000000LL) != 5000000000LL) return 9;

    /* 3. cp_green 8-op diamond if-conversion */
    uint32_t gsum = 0;
    for (int k = 0; k < 64; k++) {
        int a0 = (k * 37) & 1023;
        int a1 = ((k * 73) + 19) & 1023;
        int b0 = ((k * 53) + 7) & 1023;
        int b1 = ((k * 29) + 111) & 1023;
        uint16_t got = green_interp(a0, a1, b0, b1);
        int da = a0 >= a1 ? (a0 - a1) : (a1 - a0);
        int db = b0 >= b1 ? (b0 - b1) : (b1 - b0);
        uint16_t exp = (uint16_t)(db < da ? ((b0 + b1 + 1) >> 1) : ((a0 + a1 + 1) >> 1));
        if (got != exp) return 10;
        gsum += got;
    }
    if (gsum == 0) return 11;

    /* 4. bswap32 & bswap64 in register-pressured loop */
    uint32_t acc32 = 0x12345678u;
    uint64_t acc64 = 0x0102030405060708ULL;
    for (int i = 0; i < 16; i++) {
        uint32_t b32 = bswap32_fn(acc32 + (uint32_t)i);
        uint64_t b64 = bswap64_fn(acc64 + (uint64_t)i);
        if (bswap32_fn(b32) != acc32 + (uint32_t)i) return 12;
        if (bswap64_fn(b64) != acc64 + (uint64_t)i) return 13;
        acc32 = (acc32 * 1664525u + 1013904223u) ^ b32;
        acc64 = (acc64 * 6364136223846793005ULL + 1ULL) ^ b64;
    }
    if ((acc32 ^ (uint32_t)acc64) == 0u) return 14;

    /* 5. Stencil 9-tap multi-array indexing */
    uint32_t grid[64];
    for (int i = 0; i < 64; i++) grid[i] = (uint32_t)((i * 29 + 7) & 255);
    uint32_t ss = stencil_sum(grid, 8, 8);
    uint32_t exp_ss = 0;
    for (int y = 1; y < 7; y++) {
        for (int x = 1; x < 7; x++) {
            uint32_t s =
                grid[(y - 1) * 8 + (x - 1)] + 2u * grid[(y - 1) * 8 + x] + grid[(y - 1) * 8 + (x + 1)] +
                2u * grid[y * 8 + (x - 1)] + 4u * grid[y * 8 + x] + 2u * grid[y * 8 + (x + 1)] +
                grid[(y + 1) * 8 + (x - 1)] + 2u * grid[(y + 1) * 8 + x] + grid[(y + 1) * 8 + (x + 1)];
            exp_ss ^= (s >> 4) + (uint32_t)(y * 17 + x);
        }
    }
    if (ss != exp_ss) return 15;
    return 0;
}

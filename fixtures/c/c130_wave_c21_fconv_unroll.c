#include <stdint.h>

static volatile int g_sink = 0;

__attribute__((noinline))
static double div_by_const_cast(double x, int y) {
    double a = x / (double)8;
    double b = (double)y / (double)16;
    double c = (double)(-4) + (double)0 + (double)2147483647 + (double)(-2147483647 - 1);
    float f = (float)y / (float)8 + (float)(-16);
    return a + b + c + (double)f;
}

__attribute__((noinline))
static int nonneg_and_signed_divrem(const uint8_t *buf, int neg_val) {
    int acc = 0;
    for (int i = 0; i < 64; i++) {
        int k = (int)buf[i];
        acc += ((i + 4) / 8) + ((k + 8) / 16) + (i % 8) + (k % 16);
    }
    // Negative dividend MUST keep signed truncation toward zero!
    int nd = neg_val / 8;
    int nr = neg_val % 8;
    int nd2 = (neg_val - 3) / 16;
    int nr2 = (neg_val - 3) % 16;
    return acc + nd * 100 + nr * 10 + nd2 * 7 + nr2;
}

__attribute__((noinline))
static uint64_t unroll_5phi_3chan(const uint8_t *img, int n) {
    uint64_t s0 = 0, s1 = 0, s2 = 0;
    uint64_t hash = 0xcbf29ce484222325ULL;
    for (int i = 0; i < n; i++) {
        for (int c = 0; c < 3; c++) {
            uint64_t v = (uint64_t)img[i * 3 + c];
            if (c == 0) s0 += v;
            else if (c == 1) s1 += v;
            else s2 += v;
            hash = (hash ^ v) * 0x100000001b3ULL;
        }
    }
    return hash ^ (s0 + (s1 << 16) + (s2 << 32));
}

int main(void) {
    // 1. Int-to-float constant folding + pow2 fdiv
    double d = div_by_const_cast(24.0, 32);
    // Expected: 24/8 + 32/16 + (-4 + 0 + 2147483647 - 2147483648) + (32/8 - 16)
    // = 3 + 2 + (-5) + (-12) = -12.0
    if (d != -12.0) return 1;

    // 2. Non-negative vs negative signed div/rem
    uint8_t buf[64];
    for (int i = 0; i < 64; i++) buf[i] = (uint8_t)((i * 37 + 11) & 255);
    int r1 = nonneg_and_signed_divrem(buf, -7);
    // Manual check for neg_val = -7: -7/8 = 0, -7%8 = -7, -10/16 = 0, -10%16 = -10
    int exp_acc = 0;
    for (int i = 0; i < 64; i++) {
        int k = (i * 37 + 11) & 255;
        exp_acc += ((i + 4) >> 3) + ((k + 8) >> 4) + (i & 7) + (k & 15);
    }
    int exp_r1 = exp_acc + 0 * 100 + (-7) * 10 + 0 * 7 + (-10);
    if (r1 != exp_r1) return 2;

    int r2 = nonneg_and_signed_divrem(buf, -25);
    // -25/8 = -3, -25%8 = -1, -28/16 = -1, -28%16 = -12
    int exp_r2 = exp_acc + (-3) * 100 + (-1) * 10 + (-1) * 7 + (-12);
    if (r2 != exp_r2) return 3;

    // 3. 5-phi 3-channel unrolled inner loop
    uint8_t img[30];
    for (int i = 0; i < 30; i++) img[i] = (uint8_t)(i * 7 + 3);
    uint64_t got = unroll_5phi_3chan(img, 10);
    uint64_t s0 = 0, s1 = 0, s2 = 0, h = 0xcbf29ce484222325ULL;
    for (int i = 0; i < 10; i++) {
        uint64_t v0 = img[i * 3 + 0], v1 = img[i * 3 + 1], v2 = img[i * 3 + 2];
        s0 += v0; h = (h ^ v0) * 0x100000001b3ULL;
        s1 += v1; h = (h ^ v1) * 0x100000001b3ULL;
        s2 += v2; h = (h ^ v2) * 0x100000001b3ULL;
    }
    uint64_t exp_got = h ^ (s0 + (s1 << 16) + (s2 << 32));
    if (got != exp_got) return 4;

    g_sink = r1 + r2;
    return 0;
}

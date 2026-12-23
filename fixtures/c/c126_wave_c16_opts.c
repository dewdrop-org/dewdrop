/* Wave C16 regression test:
 * 1. Reverse DP max (VEC_IDIOM_REV_DP_MAX, 4-lane NEON + 8-lane AVX2 + wi<4 bailout + tail)
 * 2. Outer escape-time loop (VEC_IDIOM_OUTER_ESCAPE, 2xF64 NEON + 4xF64 AVX2 + odd width)
 * 3. Pure-GP leaf function with stack alloca + >8 live vars (x86_leaf_mode == 3)
 */
#include <stdint.h>

static void rev_dp_step(uint32_t *dp, uint32_t cap, uint32_t wi, uint32_t vi) {
    for (uint32_t w = cap; w >= wi; w--) {
        uint32_t cand = dp[w - wi] + vi;
        if (cand > dp[w]) dp[w] = cand;
        if (w == wi) break;
    }
}

static void rev_dp_step_u32(uint32_t *dp, uint32_t cap, uint32_t wi, uint32_t vi) {
    for (uint32_t w = cap; w >= wi; w--) {
        uint32_t cand = dp[w - wi] + vi;
        if (cand > dp[w]) dp[w] = cand;
    }
}

static uint64_t mandel_row(double cy, uint32_t w, uint32_t max_iter) {
    uint64_t total = 0;
    double scale = 3.5 / (double)w;
    for (uint32_t x = 0; x < w; x++) {
        double cx = -2.5 + (double)x * scale;
        double zr = 0.0, zi = 0.0;
        uint32_t it = 0;
        while (it < max_iter) {
            double zr2 = zr * zr;
            double zi2 = zi * zi;
            if (zr2 + zi2 > 4.0) break;
            zi = 2.0 * zr * zi + cy;
            zr = zr2 - zi2 + cx;
            it++;
        }
        total += (uint64_t)it;
    }
    return total;
}

static uint64_t mandel_row_ref(double cy, uint32_t w, uint32_t max_iter) {
    volatile double four = 4.0;
    uint64_t total = 0;
    double scale = 3.5 / (double)w;
    for (uint32_t x = 0; x < w; x++) {
        double cx = -2.5 + (double)x * scale;
        double zr = 0.0, zi = 0.0;
        uint32_t it = 0;
        while (it < max_iter) {
            double zr2 = zr * zr;
            double zi2 = zi * zi;
            if (zr2 + zi2 > four) break;
            zi = 2.0 * zr * zi + cy;
            zr = zr2 - zi2 + cx;
            it++;
        }
        total += (uint64_t)it;
    }
    return total;
}

static uint64_t leaf_alloca_mix(uint64_t a, uint64_t b, uint64_t c, uint64_t d, uint64_t e, uint64_t f) {
    uint64_t buf[8];
    buf[0] = a ^ 0x1111ULL;
    buf[1] = b ^ 0x2222ULL;
    buf[2] = c ^ 0x3333ULL;
    buf[3] = d ^ 0x4444ULL;
    buf[4] = e ^ 0x5555ULL;
    buf[5] = f ^ 0x6666ULL;
    buf[6] = a + b + c;
    buf[7] = d + e + f;
    uint64_t s0 = a, s1 = b, s2 = c, s3 = d, s4 = e, s5 = f;
    for (uint32_t i = 0; i < 16u; i++) {
        uint64_t v = buf[i & 7u];
        s0 = (s0 ^ v) + s1;
        s1 = (s1 + s2) ^ (v >> 3);
        s2 = (s2 ^ s3) + (s0 >> 1);
        s3 = (s3 + s4) ^ s5;
        s4 = (s4 ^ s5) + (v * 3ULL);
        s5 = (s5 + s0) ^ (s2 + i);
        buf[i & 7u] = s0 ^ s3;
    }
    return s0 + s1 + s2 + s3 + s4 + s5 + buf[0] + buf[7];
}

int main(void) {
    /* 1. Reverse DP max: wi=4, wi=7, wi=2 (bailout), non-multiple cap=35 */
    uint32_t dp[40], ref[40];
    for (uint32_t i = 0; i < 40; i++) { dp[i] = i * 3u; ref[i] = i * 3u; }
    uint32_t ws[4] = { 4u, 7u, 2u, 11u };
    uint32_t vs[4] = { 19u, 31u, 5u, 53u };
    for (uint32_t k = 0; k < 4; k++) {
        rev_dp_step_u32(dp, 35u, ws[k], vs[k]);
        for (uint32_t w = 35u; w >= ws[k]; w--) {
            uint32_t cand = ref[w - ws[k]] + vs[k];
            if (cand > ref[w]) ref[w] = cand;
        }
    }
    for (uint32_t i = 0; i < 40; i++) {
        if (dp[i] != ref[i]) return 1;
    }

    /* 2. Mandelbrot escape-time row (odd width 37, multiple rows) */
    double cys[3] = { -0.75, 0.0, 0.35 };
    for (uint32_t r = 0; r < 3; r++) {
        uint64_t got = mandel_row(cys[r], 37u, 64u);
        uint64_t exp = mandel_row_ref(cys[r], 37u, 64u);
        if (got != exp) return 2 + (int)r;
    }

    /* 3. Leaf with stack alloca + high GP pressure */
    uint64_t m1 = leaf_alloca_mix(1, 2, 3, 4, 5, 6);
    volatile uint64_t v1 = 1;
    uint64_t m2 = leaf_alloca_mix(v1, 2, 3, 4, 5, 6);
    if (m1 != m2 || m1 == 0) return 5;
    (void)rev_dp_step;
    return 0;
}

// Wave C5 regression test:
// 1. Fresh malloc/calloc disjointness + OP_ADDR_STATIC 2-gather loop with inlined clamp helper
// 2. Mid-loop negative-index gather bailout (partial vector iterations + scalar tail)
// 3. OP_SELECT -> OP_I32_MIN_S/MAX_S/MIN_U/MAX_U folding (including INT_MIN/INT_MAX boundaries)
// 4. Register-pressure stress for x86_backward OP_I32_MIN_S..OP_I32_MAX_U fallback (r10 clobber fix)
// 5. Loop-invariant OP_SELECT + multiply LICM hoisting
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static double g_img[96 * 96];

static inline int c5_clamp(int i, int n) {
    return i < 0 ? 0 : (i >= n ? n - 1 : i);
}

static inline double c5_pixel(const double *img, int x, int y) {
    return img[c5_clamp(y, 96) * 96 + c5_clamp(x, 96)];
}

static int test_gather_and_licm(void) {
    for (int i = 0; i < 96 * 96; i++) {
        g_img[i] = (double)((i * 37 + 11) & 255) * 0.00390625;
    }
    double *diff = (double *)malloc((size_t)(102 * 102) * sizeof(double));
    double *ref = (double *)calloc((size_t)(102 * 102), sizeof(double));
    if (!diff || !ref) return 1;

    int dx = 2, dy = -1;
    for (int y = 0; y < 102; y++) {
        for (int x = 0; x < 102; x++) {
            double d = c5_pixel(g_img, x - 3, y - 3) - c5_pixel(g_img, x - 3 + dx, y - 3 + dy);
            diff[y * 102 + x] = d * d;
        }
    }
    // Reference computed with volatile index barrier so it stays scalar.
    for (int y = 0; y < 102; y++) {
        volatile int vy = y;
        int sy1 = vy - 3; if (sy1 < 0) sy1 = 0; if (sy1 > 95) sy1 = 95;
        int sy2 = vy - 3 + dy; if (sy2 < 0) sy2 = 0; if (sy2 > 95) sy2 = 95;
        for (int x = 0; x < 102; x++) {
            int sx1 = x - 3; if (sx1 < 0) sx1 = 0; if (sx1 > 95) sx1 = 95;
            int sx2 = x - 3 + dx; if (sx2 < 0) sx2 = 0; if (sx2 > 95) sx2 = 95;
            double d = g_img[sy1 * 96 + sx1] - g_img[sy2 * 96 + sx2];
            ref[y * 102 + x] = d * d;
        }
    }
    int fails = 0;
    for (int i = 0; i < 102 * 102; i++) {
        if (diff[i] != ref[i]) fails++;
    }
    free(diff);
    free(ref);
    return fails;
}

// Mid-loop gather bailout: idx[10] is -1 (negative index triggers raw-ptr gather bailout after 8 elems).
static double g_bail_src[32];
static double g_bail_dst[32];

static int test_gather_midloop_bailout(void) {
    for (int i = 0; i < 32; i++) {
        g_bail_src[i] = (double)(i + 1) * 1.5;
        g_bail_dst[i] = 0.0;
    }
    int idx[20];
    for (int i = 0; i < 20; i++) idx[i] = (i * 3) & 15;
    // Negative offset at lane 10 reading from base + 4 (so base[4 + (-1)] == base[3] is in-bounds!).
    idx[10] = -1;
    const double *base = &g_bail_src[4];
    double *out = (double *)malloc(20 * sizeof(double));
    if (!out) return 1;
    for (int i = 0; i < 20; i++) {
        out[i] = base[idx[i]] * 2.0;
    }
    int fails = 0;
    for (int i = 0; i < 20; i++) {
        double want = g_bail_src[4 + idx[i]] * 2.0;
        if (out[i] != want) fails++;
    }
    free(out);
    return fails;
}

// Boundary + high-register-pressure test for OP_I32_MIN_S/MAX_S/MIN_U/MAX_U (x86_backward clobber fix).
static int __attribute__((noinline)) minmax_pressure(
    int a, int b, int c, int d, int e, int f, uint32_t u1, uint32_t u2
) {
    int m1 = a >= 96 ? 95 : a;
    int m2 = m1 < 0 ? 0 : m1;
    int m3 = b <= -1 ? 0 : b;
    int m4 = c < d ? c : d;
    int m5 = e > f ? e : f;
    int m6 = a >= INT_MIN ? (a == INT_MIN ? INT_MIN : a) : a;
    uint32_t um1 = u1 < u2 ? u1 : u2;
    uint32_t um2 = u1 > u2 ? u1 : u2;
    int sum = m2 + m3 + m4 + m5 + (m6 & 7) + (int)(um1 & 255u) + (int)(um2 & 255u);
    // Keep all inputs live across the min/max chain so backward regalloc exercises spills/fallbacks.
    return sum + (a & 1) + (b & 1) + (c & 1) + (d & 1) + (e & 1) + (f & 1);
}

static int test_minmax_boundaries(void) {
    int fails = 0;
    int vals[8] = { INT_MIN, INT_MIN + 1, -1, 0, 1, 95, 96, INT_MAX };
    for (int i = 0; i < 8; i++) {
        int v = vals[i];
        int got = c5_clamp(v, 96);
        int want = v < 0 ? 0 : (v > 95 ? 95 : v);
        if (got != want) fails++;
    }
    int r1 = minmax_pressure(-5, -1, 10, 20, -3, 7, 100u, 3000000000u);
    int r2 = minmax_pressure(120, 50, 30, 12, 99, 44, 4000000000u, 5u);
    // r1: m2=0, m3=0, m4=10, m5=7, m6&7=3, um1&255=100, um2&255=0, bits=1+1+0+0+1+1=4 => 124
    // r2: m2=95, m3=50, m4=12, m5=99, m6&7=0, um1&255=5, um2&255=0, bits=0+0+0+0+1+0=1 => 262
    if (r1 != 124) fails++;
    if (r2 != 262) fails++;
    return fails;
}

static inline uint32_t c5_rotr32(uint32_t x, unsigned n) {
    return (x >> n) | (x << (32u - n));
}

#define C5_SHA_RND(a,b,c,d,e,f,g,h,ki,wi) do { \
    uint32_t S1 = c5_rotr32(e, 6) ^ c5_rotr32(e, 11) ^ c5_rotr32(e, 25); \
    uint32_t ch = g ^ (e & (f ^ g)); \
    uint32_t t1 = h + S1 + ch + (ki) + (wi); \
    uint32_t S0 = c5_rotr32(a, 2) ^ c5_rotr32(a, 13) ^ c5_rotr32(a, 22); \
    uint32_t maj = (a & b) | (c & (a | b)); \
    d += t1; \
    h = t1 + S0 + maj; \
} while (0)

#define C5_SHA_SCHED(w, idx) (w[(idx) & 15] = w[(idx) & 15] + \
    (c5_rotr32(w[((idx) + 1) & 15], 7) ^ c5_rotr32(w[((idx) + 1) & 15], 18) ^ (w[((idx) + 1) & 15] >> 3)) + \
    w[((idx) + 9) & 15] + \
    (c5_rotr32(w[((idx) + 14) & 15], 17) ^ c5_rotr32(w[((idx) + 14) & 15], 19) ^ (w[((idx) + 14) & 15] >> 10)))

static const uint32_t g_c5_k[24] = {
    0x428a2f98u,0x71374491u,0xb5c0fbcfu,0xe9b5dba5u,0x3956c25bu,0x59f111f1u,0x923f82a4u,0xab1c5ed5u,
    0xd807aa98u,0x12835b01u,0x243185beu,0x550c7dc3u,0x72be5d74u,0x80deb1feu,0x9bdc06a7u,0xc19bf174u,
    0xe49b69c1u,0xefbe4786u,0x0fc19dc6u,0x240ca1ccu,0x2de92c6fu,0x4a7484aau,0x5cb0a9dcu,0x76f988dau
};

// Regression test: folded OP_I32_OR rotate reading a stack-homed OP_MEM_LOAD under high
// register pressure after fallthrough-edge collapsing (tape_folded_pat_src rotate spill bug).
static uint64_t __attribute__((noinline)) folded_rotate_spill_stress(int n) {
    uint32_t w[16];
    for (int i = 0; i < 16; i++) w[i] = (uint32_t)(i * 0x1234567u + 1u);
    uint32_t a = 1u, b = 2u, c = 3u, d = 4u, e = 5u, f0 = 6u, g = 7u, h = 8u;
    for (int i = 16; i < n; i += 8) {
        C5_SHA_RND(a,b,c,d,e,f0,g,h, g_c5_k[i+0], C5_SHA_SCHED(w, i+0));
        C5_SHA_RND(h,a,b,c,d,e,f0,g, g_c5_k[i+1], C5_SHA_SCHED(w, i+1));
        C5_SHA_RND(g,h,a,b,c,d,e,f0, g_c5_k[i+2], C5_SHA_SCHED(w, i+2));
        C5_SHA_RND(f0,g,h,a,b,c,d,e, g_c5_k[i+3], C5_SHA_SCHED(w, i+3));
        C5_SHA_RND(e,f0,g,h,a,b,c,d, g_c5_k[i+4], C5_SHA_SCHED(w, i+4));
    }
    return (((uint64_t)a << 32) | b) ^ (((uint64_t)c << 32) | h) ^ (((uint64_t)w[0] << 32) | w[15]);
}

static int test_folded_rotate_spill(void) {
    volatile int n = 24;
    uint64_t got = folded_rotate_spill_stress(n);
    return got == 7410828890925412455ull ? 0 : 1;
}

int main(void) {
    int f1 = test_gather_and_licm();
    int f2 = test_gather_midloop_bailout();
    int f3 = test_minmax_boundaries();
    int f4 = test_folded_rotate_spill();
    if (f1 != 0 || f2 != 0 || f3 != 0 || f4 != 0) {
        printf("FAIL f1=%d f2=%d f3=%d f4=%d\n", f1, f2, f3, f4);
        return 1;
    }
    printf("OK c116\n");
    return 0;
}

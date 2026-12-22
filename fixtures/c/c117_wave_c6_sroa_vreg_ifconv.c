// Wave C6 regression test:
// 1. C local array SROA through zero-offset OP_ALIAS (`v[0]`) and unrolled loops (`trip <= 16`)
// 2. Non-VLA cross-signature vreg reuse in `vp_compact_dag_vregs` (NL-means Loop 3 gather + div + blend)
// 3. Guaranteed-entry LICM + mixed signed/unsigned clamp if-conversion
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static inline uint32_t c6_rotr32(uint32_t x, uint32_t n) {
    return (x >> n) | (x << (32u - n));
}

static inline void c6_g(uint32_t v[16], uint32_t a, uint32_t b, uint32_t c, uint32_t d, uint32_t x, uint32_t y) {
    v[a] += v[b] + x;
    v[d] = c6_rotr32(v[d] ^ v[a], 16u);
    v[c] += v[d];
    v[b] = c6_rotr32(v[b] ^ v[c], 12u);
    v[a] += v[b] + y;
    v[d] = c6_rotr32(v[d] ^ v[a], 8u);
    v[c] += v[d];
    v[b] = c6_rotr32(v[b] ^ v[c], 7u);
}

static int test_local_array_sroa(void) {
    uint32_t cv[8] = {
        0x6A09E667u, 0xBB67AE85u, 0x3C6EF372u, 0xA54FF53Au,
        0x510E527Fu, 0x9B05688Cu, 0x1F83D9ABu, 0x5BE0CD19u
    };
    uint32_t m[16];
    for (uint32_t i = 0; i < 16u; i++) m[i] = i * 0x9E3779B9u + 1u;

    uint32_t v[16];
    for (uint32_t i = 0; i < 8u; i++) v[i] = cv[i];
    v[8] = cv[0] ^ 1u; v[9] = cv[1] ^ 2u; v[10] = cv[2] ^ 3u; v[11] = cv[3] ^ 4u;
    v[12] = 7u; v[13] = 0u; v[14] = 64u; v[15] = 11u;

    for (uint32_t r = 0; r < 7u; r++) {
        c6_g(v, 0u, 4u, 8u, 12u, m[0], m[1]);
        c6_g(v, 1u, 5u, 9u, 13u, m[2], m[3]);
        c6_g(v, 2u, 6u, 10u, 14u, m[4], m[5]);
        c6_g(v, 3u, 7u, 11u, 15u, m[6], m[7]);
        c6_g(v, 0u, 5u, 10u, 15u, m[8], m[9]);
        c6_g(v, 1u, 6u, 11u, 12u, m[10], m[11]);
        c6_g(v, 2u, 7u, 8u, 13u, m[12], m[13]);
        c6_g(v, 3u, 4u, 9u, 14u, m[14], m[15]);
    }
    uint32_t out[8];
    for (uint32_t i = 0; i < 8u; i++) out[i] = v[i] ^ v[i + 8u];

    // Volatile reference prevents SROA/unroll to cross-check exact bit equality.
    volatile uint32_t ref_v[16];
    for (uint32_t i = 0; i < 8u; i++) ref_v[i] = cv[i];
    ref_v[8] = cv[0] ^ 1u; ref_v[9] = cv[1] ^ 2u; ref_v[10] = cv[2] ^ 3u; ref_v[11] = cv[3] ^ 4u;
    ref_v[12] = 7u; ref_v[13] = 0u; ref_v[14] = 64u; ref_v[15] = 11u;
    uint32_t rv[16];
    for (uint32_t i = 0; i < 16u; i++) rv[i] = ref_v[i];
    for (uint32_t r = 0; r < 7u; r++) {
        volatile uint32_t z = 0u;
        c6_g(rv, z + 0u, 4u, 8u, 12u, m[0], m[1]);
        c6_g(rv, 1u, 5u, 9u, 13u, m[2], m[3]);
        c6_g(rv, 2u, 6u, 10u, 14u, m[4], m[5]);
        c6_g(rv, 3u, 7u, 11u, 15u, m[6], m[7]);
        c6_g(rv, 0u, 5u, 10u, 15u, m[8], m[9]);
        c6_g(rv, 1u, 6u, 11u, 12u, m[10], m[11]);
        c6_g(rv, 2u, 7u, 8u, 13u, m[12], m[13]);
        c6_g(rv, 3u, 4u, 9u, 14u, m[14], m[15]);
    }
    int fails = 0;
    for (uint32_t i = 0; i < 8u; i++) {
        if (out[i] != (rv[i] ^ rv[i + 8u])) fails++;
    }
    return fails;
}

static double g_c6_img[96 * 96];

static inline int c6_clamp(int i, int n) {
    return i < 0 ? 0 : (i >= n ? n - 1 : i);
}

static inline double c6_weight(double dist) {
    double w = 1.0 - dist / 180.0;
    if (w < 0.0) return 0.0;
    w = w * w; w = w * w; w = w * w; w = w * w;
    return w;
}

static int test_cross_sig_vreg_gather_blend(void) {
    for (int i = 0; i < 96 * 96; i++) {
        g_c6_img[i] = (double)((i * 53 + 7) & 255) * 0.00390625;
    }
    double *cols = (double *)malloc((size_t)(96 * 102) * sizeof(double));
    double *sums = (double *)calloc((size_t)(96 * 96), sizeof(double));
    double *weights = (double *)calloc((size_t)(96 * 96), sizeof(double));
    double *ref_s = (double *)calloc((size_t)(96 * 96), sizeof(double));
    double *ref_w = (double *)calloc((size_t)(96 * 96), sizeof(double));
    if (!cols || !sums || !weights || !ref_s || !ref_w) return 1;

    for (int i = 0; i < 96 * 102; i++) {
        cols[i] = (double)((i * 19 + 3) & 63) * 0.5;
    }
    int dx = 2, dy = -2;
    for (int y = 0; y < 96; y++) {
        int row = y * 102;
        int srow = y * 96;
        for (int x = 0; x < 96; x++) {
            double dist = cols[row + x] + cols[row + x + 1] + cols[row + x + 2] +
                          cols[row + x + 3] + cols[row + x + 4] + cols[row + x + 5] + cols[row + x + 6];
            double w = c6_weight(dist);
            int sy = c6_clamp(y + dy, 96);
            int sx = c6_clamp(x + dx, 96);
            sums[srow + x] += w * g_c6_img[sy * 96 + sx];
            weights[srow + x] += w;
        }
    }
    for (int y = 0; y < 96; y++) {
        volatile int vy = y;
        int row = vy * 102;
        int srow = vy * 96;
        for (int x = 0; x < 96; x++) {
            double dist = cols[row + x] + cols[row + x + 1] + cols[row + x + 2] +
                          cols[row + x + 3] + cols[row + x + 4] + cols[row + x + 5] + cols[row + x + 6];
            double w = c6_weight(dist);
            int sy = vy + dy; if (sy < 0) sy = 0; if (sy > 95) sy = 95;
            int sx = x + dx; if (sx < 0) sx = 0; if (sx > 95) sx = 95;
            ref_s[srow + x] += w * g_c6_img[sy * 96 + sx];
            ref_w[srow + x] += w;
        }
    }
    int fails = 0;
    for (int i = 0; i < 96 * 96; i++) {
        double ds = sums[i] - ref_s[i];
        double dw = weights[i] - ref_w[i];
        if (ds < -1e-12 || ds > 1e-12 || dw < -1e-12 || dw > 1e-12) fails++;
    }
    free(cols); free(sums); free(weights); free(ref_s); free(ref_w);
    return fails;
}

int main(void) {
    int fails = 0;
    fails += test_local_array_sroa();
    fails += test_cross_sig_vreg_gather_blend();
    if (fails != 0) {
        printf("FAIL c117 fails=%d\n", fails);
        return 1;
    }
    printf("OK c117\n");
    return 0;
}

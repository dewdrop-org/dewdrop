#include "bench_common.h"
#ifdef __x86_64__
#include <immintrin.h>
#elif defined(__aarch64__) && defined(__ARM_NEON)
#include <arm_neon.h>
#endif

// Suite 12: Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters
// 1. bigint_mul   (256x256-limb u32 -> 512-limb product x 32 pairs: schoolbook vs 2-level Karatsuba + 4x delayed-carry 64x64)
// 2. game_of_life (256x256 toroidal grid x 100 gens: byte-per-cell vs 64-bit SWAR full-adder)
// 3. sparse_spmv  (16384x16384 CSR, 16 nnz/row, 20 iters, exact dyadic f64: scalar vs 4x-unrolled multi-accumulator)
// 4. bloom_filter (131072 bits, K=4 double-hash, 16384 inserts + 200000 queries: scalar early-exit vs 4-wide batched branchless)

// ============================================================================
// 1. BigInt Multiplication (256-limb x 256-limb u32 -> 512-limb, 32 pairs)
// ============================================================================
#define BIGINT_N 256u
#define BIGINT_OUT 512u
#define BIGINT_PAIRS 32u

static uint32_t g_bi_a[BIGINT_PAIRS * BIGINT_N];
static uint32_t g_bi_b[BIGINT_PAIRS * BIGINT_N];
static uint32_t g_bi_out[BIGINT_OUT];
static uint32_t g_bi_sa256[128];
static uint32_t g_bi_sb256[128];
static uint32_t g_bi_p256[256];
static uint32_t g_bi_sa128[64];
static uint32_t g_bi_sb128[64];
static uint32_t g_bi_p128[128];
static uint64_t g_bi_acc[128];

static void bigint_init(void) {
    uint64_t seed = 0x123456789abcdef0ULL;
    for (uint32_t p = 0; p < BIGINT_PAIRS; p++) {
        uint32_t base = p * BIGINT_N;
        for (uint32_t i = 0; i < BIGINT_N; i++) {
            uint64_t r = splitmix64_next(&seed);
            g_bi_a[base + i] = (uint32_t)(r & 0xFFFFFFFFULL);
            g_bi_b[base + i] = (uint32_t)(r >> 32);
        }
    }
}

static uint64_t bench_bigint_mul_idiomatic(void) {
    uint32_t *out = (uint32_t *)malloc(BIGINT_OUT * sizeof(uint32_t));
    uint64_t chk = 0;
    for (uint32_t p = 0; p < BIGINT_PAIRS; p++) {
        const uint32_t *a = g_bi_a + p * BIGINT_N;
        const uint32_t *b = g_bi_b + p * BIGINT_N;
        memset(out, 0, BIGINT_OUT * sizeof(uint32_t));
        for (uint32_t i = 0; i < BIGINT_N; i++) {
            uint64_t ai = (uint64_t)a[i];
            uint64_t carry = 0;
            for (uint32_t j = 0; j < BIGINT_N; j++) {
                uint64_t prod = ai * (uint64_t)b[j] + (uint64_t)out[i + j] + carry;
                out[i + j] = (uint32_t)(prod & 0xFFFFFFFFULL);
                carry = prod >> 32;
            }
            out[i + BIGINT_N] = (uint32_t)carry;
        }
        uint64_t h = 0;
        for (uint32_t k = 0; k < BIGINT_OUT; k++) {
            h = h * 6364136223846793005ULL + (uint64_t)out[k] + 1ULL;
        }
        chk ^= h + (uint64_t)p * 0x9e3779b97f4a7c15ULL;
    }
    free(out);
    return chk;
}

static inline void bigint_mul64_opt(
    const uint32_t *restrict a,
    const uint32_t *restrict b,
    uint32_t *restrict out,
    uint64_t *restrict acc
) {
    memset(acc, 0, 128 * sizeof(uint64_t));
    for (uint32_t i = 0; i < 64u; i++) {
        uint64_t ai = (uint64_t)a[i];
        uint64_t hi_prev = 0;
        uint64_t *acc_row = acc + i;
        for (uint32_t j = 0; j < 64u; j += 4u) {
            uint64_t p0 = ai * (uint64_t)b[j];
            uint64_t p1 = ai * (uint64_t)b[j + 1u];
            uint64_t p2 = ai * (uint64_t)b[j + 2u];
            uint64_t p3 = ai * (uint64_t)b[j + 3u];
            acc_row[j]      += hi_prev + (p0 & 0xFFFFFFFFULL);
            acc_row[j + 1u] += (p0 >> 32) + (p1 & 0xFFFFFFFFULL);
            acc_row[j + 2u] += (p1 >> 32) + (p2 & 0xFFFFFFFFULL);
            acc_row[j + 3u] += (p2 >> 32) + (p3 & 0xFFFFFFFFULL);
            hi_prev = p3 >> 32;
        }
        acc_row[64u] += hi_prev;
    }
    uint64_t carry = 0;
    for (uint32_t k = 0; k < 128u; k++) {
        uint64_t s = acc[k] + carry;
        out[k] = (uint32_t)(s & 0xFFFFFFFFULL);
        carry = s >> 32;
    }
}

static inline void bigint_karatsuba128_opt(
    const uint32_t *restrict a,
    const uint32_t *restrict b,
    uint32_t *restrict out,
    uint32_t *restrict sa,
    uint32_t *restrict sb,
    uint32_t *restrict p,
    uint64_t *restrict acc
) {
    // Z0 = a0 * b0 -> out[0..128], Z2 = a1 * b1 -> out[128..256]
    bigint_mul64_opt(a, b, out, acc);
    bigint_mul64_opt(a + 64u, b + 64u, out + 128u, acc);

    uint64_t ca = 0, cb = 0;
    for (uint32_t k = 0; k < 64u; k++) {
        uint64_t sa_s = (uint64_t)a[k] + (uint64_t)a[64u + k] + ca;
        sa[k] = (uint32_t)(sa_s & 0xFFFFFFFFULL);
        ca = sa_s >> 32;
        uint64_t sb_s = (uint64_t)b[k] + (uint64_t)b[64u + k] + cb;
        sb[k] = (uint32_t)(sb_s & 0xFFFFFFFFULL);
        cb = sb_s >> 32;
    }

    bigint_mul64_opt(sa, sb, p, acc);

    uint64_t p_hi = ca & cb;
    if (ca != 0) {
        uint64_t c = 0;
        for (uint32_t k = 0; k < 64u; k++) {
            uint64_t s = (uint64_t)p[64u + k] + (uint64_t)sb[k] + c;
            p[64u + k] = (uint32_t)(s & 0xFFFFFFFFULL);
            c = s >> 32;
        }
        p_hi += c;
    }
    if (cb != 0) {
        uint64_t c = 0;
        for (uint32_t k = 0; k < 64u; k++) {
            uint64_t s = (uint64_t)p[64u + k] + (uint64_t)sa[k] + c;
            p[64u + k] = (uint32_t)(s & 0xFFFFFFFFULL);
            c = s >> 32;
        }
        p_hi += c;
    }

    uint64_t borrow = 0;
    for (uint32_t k = 0; k < 128u; k++) {
        uint64_t s = 0x200000000ULL + (uint64_t)p[k] - (uint64_t)out[k] - (uint64_t)out[128u + k] - borrow;
        p[k] = (uint32_t)(s & 0xFFFFFFFFULL);
        borrow = 2ULL - (s >> 32);
    }
    uint64_t z1_hi = p_hi - borrow;

    uint64_t carry = 0;
    for (uint32_t k = 0; k < 128u; k++) {
        uint64_t s = (uint64_t)out[64u + k] + (uint64_t)p[k] + carry;
        out[64u + k] = (uint32_t)(s & 0xFFFFFFFFULL);
        carry = s >> 32;
    }
    carry += z1_hi;
    uint32_t idx = 192u;
    while (carry != 0 && idx < 256u) {
        uint64_t s = (uint64_t)out[idx] + carry;
        out[idx] = (uint32_t)(s & 0xFFFFFFFFULL);
        carry = s >> 32;
        idx++;
    }
}

static void bigint_karatsuba256_opt(
    const uint32_t *restrict a,
    const uint32_t *restrict b,
    uint32_t *restrict out
) {
    bigint_karatsuba128_opt(a, b, out, g_bi_sa128, g_bi_sb128, g_bi_p128, g_bi_acc);
    bigint_karatsuba128_opt(a + 128u, b + 128u, out + 256u, g_bi_sa128, g_bi_sb128, g_bi_p128, g_bi_acc);

    uint64_t ca = 0, cb = 0;
    for (uint32_t k = 0; k < 128u; k++) {
        uint64_t sa_s = (uint64_t)a[k] + (uint64_t)a[128u + k] + ca;
        g_bi_sa256[k] = (uint32_t)(sa_s & 0xFFFFFFFFULL);
        ca = sa_s >> 32;
        uint64_t sb_s = (uint64_t)b[k] + (uint64_t)b[128u + k] + cb;
        g_bi_sb256[k] = (uint32_t)(sb_s & 0xFFFFFFFFULL);
        cb = sb_s >> 32;
    }

    bigint_karatsuba128_opt(g_bi_sa256, g_bi_sb256, g_bi_p256, g_bi_sa128, g_bi_sb128, g_bi_p128, g_bi_acc);

    uint64_t p_hi = ca & cb;
    if (ca != 0) {
        uint64_t c = 0;
        for (uint32_t k = 0; k < 128u; k++) {
            uint64_t s = (uint64_t)g_bi_p256[128u + k] + (uint64_t)g_bi_sb256[k] + c;
            g_bi_p256[128u + k] = (uint32_t)(s & 0xFFFFFFFFULL);
            c = s >> 32;
        }
        p_hi += c;
    }
    if (cb != 0) {
        uint64_t c = 0;
        for (uint32_t k = 0; k < 128u; k++) {
            uint64_t s = (uint64_t)g_bi_p256[128u + k] + (uint64_t)g_bi_sa256[k] + c;
            g_bi_p256[128u + k] = (uint32_t)(s & 0xFFFFFFFFULL);
            c = s >> 32;
        }
        p_hi += c;
    }

    uint64_t borrow = 0;
    for (uint32_t k = 0; k < 256u; k++) {
        uint64_t s = 0x200000000ULL + (uint64_t)g_bi_p256[k] - (uint64_t)out[k] - (uint64_t)out[256u + k] - borrow;
        g_bi_p256[k] = (uint32_t)(s & 0xFFFFFFFFULL);
        borrow = 2ULL - (s >> 32);
    }
    uint64_t z1_hi = p_hi - borrow;

    uint64_t carry = 0;
    for (uint32_t k = 0; k < 256u; k++) {
        uint64_t s = (uint64_t)out[128u + k] + (uint64_t)g_bi_p256[k] + carry;
        out[128u + k] = (uint32_t)(s & 0xFFFFFFFFULL);
        carry = s >> 32;
    }
    carry += z1_hi;
    uint32_t idx = 384u;
    while (carry != 0 && idx < 512u) {
        uint64_t s = (uint64_t)out[idx] + carry;
        out[idx] = (uint32_t)(s & 0xFFFFFFFFULL);
        carry = s >> 32;
        idx++;
    }
}

static uint64_t bench_bigint_mul_optimized(void) {
    uint64_t chk = 0;
    for (uint32_t p = 0; p < BIGINT_PAIRS; p++) {
        bigint_karatsuba256_opt(g_bi_a + p * BIGINT_N, g_bi_b + p * BIGINT_N, g_bi_out);
        uint64_t h = 0;
        for (uint32_t k = 0; k < BIGINT_OUT; k++) {
            h = h * 6364136223846793005ULL + (uint64_t)g_bi_out[k] + 1ULL;
        }
        chk ^= h + (uint64_t)p * 0x9e3779b97f4a7c15ULL;
    }
    return chk;
}

// ============================================================================
// 2. Conway's Game of Life (256x256 toroidal grid x 100 generations)
// ============================================================================
#define GOL_W 256u
#define GOL_H 256u
#define GOL_CELLS (GOL_W * GOL_H)
#define GOL_WORDS (GOL_H * 4u)
#define GOL_GENS 100u

static uint8_t g_gol_init_bytes[GOL_CELLS];
static uint64_t g_gol_init_bits[GOL_WORDS];
static uint64_t g_gol_bits_a[GOL_WORDS];
static uint64_t g_gol_bits_b[GOL_WORDS];

static void gol_init(void) {
    uint64_t seed = 0xdeadbeefcafebabeULL;
    for (uint32_t y = 0; y < GOL_H; y++) {
        for (uint32_t w = 0; w < 4u; w++) {
            uint64_t r0 = splitmix64_next(&seed);
            uint64_t r1 = splitmix64_next(&seed);
            uint64_t word = r0 & r1;
            g_gol_init_bits[y * 4u + w] = word;
            uint32_t base = y * GOL_W + w * 64u;
            for (uint32_t b = 0; b < 64u; b++) {
                g_gol_init_bytes[base + b] = (uint8_t)((word >> b) & 1ULL);
            }
        }
    }
}

static uint64_t bench_game_of_life_idiomatic(void) {
    uint8_t *cur = (uint8_t *)malloc(GOL_CELLS);
    uint8_t *nxt = (uint8_t *)malloc(GOL_CELLS);
    memcpy(cur, g_gol_init_bytes, GOL_CELLS);

    for (uint32_t gen = 0; gen < GOL_GENS; gen++) {
        for (uint32_t y = 0; y < GOL_H; y++) {
            uint32_t ym = ((y - 1u) & 255u) << 8;
            uint32_t yc = y << 8;
            uint32_t yp = ((y + 1u) & 255u) << 8;
            for (uint32_t x = 0; x < GOL_W; x++) {
                uint32_t xm = (x - 1u) & 255u;
                uint32_t xp = (x + 1u) & 255u;
                uint32_t n = (uint32_t)cur[ym + xm] + (uint32_t)cur[ym + x] + (uint32_t)cur[ym + xp]
                           + (uint32_t)cur[yc + xm]                         + (uint32_t)cur[yc + xp]
                           + (uint32_t)cur[yp + xm] + (uint32_t)cur[yp + x] + (uint32_t)cur[yp + xp];
                uint8_t alive = cur[yc + x];
                nxt[yc + x] = (uint8_t)((n == 3u) || (n == 2u && alive != 0u));
            }
        }
        uint8_t *tmp = cur;
        cur = nxt;
        nxt = tmp;
    }

    uint64_t live = 0;
    uint64_t pos_hash = 0;
    for (uint32_t idx = 0; idx < GOL_CELLS; idx++) {
        if (cur[idx] != 0u) {
            live++;
            pos_hash += (uint64_t)idx * 2654435761ULL + 1ULL;
        }
    }
    free(cur);
    free(nxt);
    return (live << 32) ^ pos_hash;
}

static inline uint64_t gol_swar_word(
    uint64_t tl, uint64_t tc, uint64_t tr,
    uint64_t ml, uint64_t c,  uint64_t mr,
    uint64_t bl, uint64_t bc, uint64_t br
) {
    uint64_t t0 = tl ^ tc;
    uint64_t a0 = t0 ^ tr;
    uint64_t a1 = (tl & tc) | (t0 & tr);

    uint64_t t1 = bl ^ bc;
    uint64_t b0 = t1 ^ br;
    uint64_t b1 = (bl & bc) | (t1 & br);

    uint64_t m0 = ml ^ mr;
    uint64_t m1 = ml & mr;

    uint64_t t2 = a0 ^ b0;
    uint64_t s0 = t2 ^ m0;
    uint64_t c1 = (a0 & b0) | (t2 & m0);

    uint64_t t3 = a1 ^ b1;
    uint64_t d1 = t3 ^ m1;
    uint64_t d2 = (a1 & b1) | (t3 & m1);

    uint64_t s1 = d1 ^ c1;
    uint64_t e2 = d1 & c1;

    return ~(d2 | e2) & s1 & (s0 | c);
}

static uint64_t bench_game_of_life_optimized(void) {
    uint64_t *cur = g_gol_bits_a;
    uint64_t *nxt = g_gol_bits_b;
    memcpy(cur, g_gol_init_bits, GOL_WORDS * sizeof(uint64_t));

    for (uint32_t gen = 0; gen < GOL_GENS; gen++) {
        uint64_t t0 = cur[255u * 4u + 0u];
        uint64_t t1 = cur[255u * 4u + 1u];
        uint64_t t2 = cur[255u * 4u + 2u];
        uint64_t t3 = cur[255u * 4u + 3u];

        uint64_t m0 = cur[0u];
        uint64_t m1 = cur[1u];
        uint64_t m2 = cur[2u];
        uint64_t m3 = cur[3u];

        for (uint32_t y = 0; y < GOL_H; y++) {
            uint32_t yb = ((y + 1u) & 255u) * 4u;
            uint64_t b0 = cur[yb + 0u];
            uint64_t b1 = cur[yb + 1u];
            uint64_t b2 = cur[yb + 2u];
            uint64_t b3 = cur[yb + 3u];

            uint32_t yc = y * 4u;
            nxt[yc + 0u] = gol_swar_word(
                (t0 << 1) | (t3 >> 63), t0, (t0 >> 1) | (t1 << 63),
                (m0 << 1) | (m3 >> 63), m0, (m0 >> 1) | (m1 << 63),
                (b0 << 1) | (b3 >> 63), b0, (b0 >> 1) | (b1 << 63));
            nxt[yc + 1u] = gol_swar_word(
                (t1 << 1) | (t0 >> 63), t1, (t1 >> 1) | (t2 << 63),
                (m1 << 1) | (m0 >> 63), m1, (m1 >> 1) | (m2 << 63),
                (b1 << 1) | (b0 >> 63), b1, (b1 >> 1) | (b2 << 63));
            nxt[yc + 2u] = gol_swar_word(
                (t2 << 1) | (t1 >> 63), t2, (t2 >> 1) | (t3 << 63),
                (m2 << 1) | (m1 >> 63), m2, (m2 >> 1) | (m3 << 63),
                (b2 << 1) | (b1 >> 63), b2, (b2 >> 1) | (b3 << 63));
            nxt[yc + 3u] = gol_swar_word(
                (t3 << 1) | (t2 >> 63), t3, (t3 >> 1) | (t0 << 63),
                (m3 << 1) | (m2 >> 63), m3, (m3 >> 1) | (m0 << 63),
                (b3 << 1) | (b2 >> 63), b3, (b3 >> 1) | (b0 << 63));

            t0 = m0; t1 = m1; t2 = m2; t3 = m3;
            m0 = b0; m1 = b1; m2 = b2; m3 = b3;
        }
        uint64_t *tmp = cur;
        cur = nxt;
        nxt = tmp;
    }

    uint64_t live = 0;
    uint64_t pos_hash = 0;
    for (uint32_t wi = 0; wi < GOL_WORDS; wi++) {
        uint64_t w = cur[wi];
        uint64_t base = (uint64_t)wi << 6;
        while (w != 0) {
            uint32_t b = (uint32_t)__builtin_ctzll(w);
            uint64_t idx = base + (uint64_t)b;
            live++;
            pos_hash += idx * 2654435761ULL + 1ULL;
            w &= w - 1ULL;
        }
    }
    return (live << 32) ^ pos_hash;
}

// ============================================================================
// 3. CSR Sparse Matrix-Vector Multiplication (16384x16384, 16 nnz/row, 20 iters)
// ============================================================================
#define SPMV_N 16384u
#define SPMV_ROW_NNZ 16u
#define SPMV_NNZ (SPMV_N * SPMV_ROW_NNZ)
#define SPMV_ITERS 20u
#define SPMV_X_LEN (SPMV_N + SPMV_ITERS)

static uint32_t g_spmv_row_ptr[SPMV_N + 1u];
static uint32_t g_spmv_cols[SPMV_NNZ];
static double g_spmv_vals[SPMV_NNZ];
static double g_spmv_x[SPMV_X_LEN];
static double g_spmv_y[SPMV_N];

static void spmv_init(void) {
    uint64_t seed = 0x5555aaaa12345678ULL;
    for (uint32_t r = 0; r <= SPMV_N; r++) {
        g_spmv_row_ptr[r] = r * SPMV_ROW_NNZ;
    }
    for (uint32_t r = 0; r < SPMV_N; r++) {
        uint32_t base = r * SPMV_ROW_NNZ;
        for (uint32_t s = 0; s < SPMV_ROW_NNZ; s++) {
            uint64_t h = splitmix64_next(&seed);
            uint32_t col = (s < 8u)
                ? ((r + (uint32_t)(h & 255ULL) + 16256u) & 16383u)
                : (uint32_t)(h & 16383ULL);
            g_spmv_cols[base + s] = col;
            g_spmv_vals[base + s] = (double)((uint32_t)((h >> 16) & 31ULL)) - 15.5;
        }
    }
    for (uint32_t i = 0; i < SPMV_X_LEN; i++) {
        g_spmv_x[i] = (double)((i & 15u) + 1u) * 0.0625;
    }
}

static uint64_t bench_sparse_spmv_idiomatic(void) {
    double *y = (double *)calloc(SPMV_N, sizeof(double));
    for (uint32_t iter = 0; iter < SPMV_ITERS; iter++) {
        const double *x = g_spmv_x + iter;
        for (uint32_t r = 0; r < SPMV_N; r++) {
            uint32_t start = g_spmv_row_ptr[r];
            uint32_t end = g_spmv_row_ptr[r + 1u];
            double sum = 0.0;
            for (uint32_t k = start; k < end; k++) {
                sum += g_spmv_vals[k] * x[g_spmv_cols[k]];
            }
            y[r] += sum;
        }
    }
    uint64_t chk = 0;
    for (uint32_t r = 0; r < SPMV_N; r++) {
        uint64_t iv = (uint64_t)(int64_t)(y[r] * 32.0 + 1048576.0);
        chk = (chk ^ iv) * 11400714819323198485ULL + (uint64_t)r;
    }
    free(y);
    return chk;
}

static uint64_t bench_sparse_spmv_optimized(void) {
    double *restrict y = g_spmv_y;
    const uint32_t *restrict rp = g_spmv_row_ptr;
    const uint32_t *restrict cols = g_spmv_cols;
    const double *restrict vals = g_spmv_vals;
    const double *restrict x = g_spmv_x;
    memset(y, 0, SPMV_N * sizeof(double));

    for (uint32_t iter = 0; iter < SPMV_ITERS; iter += 4u) {
        const double *restrict xb = x + iter;
        for (uint32_t r = 0; r < SPMV_N; r++) {
            uint32_t k = rp[r];
            uint32_t end = rp[r + 1u];
#ifdef __x86_64__
            __m256d acc0 = _mm256_setzero_pd();
            __m256d acc1 = _mm256_setzero_pd();
            while (k + 2u <= end) {
                __m256d v0 = _mm256_broadcast_sd(vals + k);
                __m256d x0 = _mm256_loadu_pd(xb + cols[k]);
                acc0 = _mm256_fmadd_pd(v0, x0, acc0);
                __m256d v1 = _mm256_broadcast_sd(vals + k + 1u);
                __m256d x1 = _mm256_loadu_pd(xb + cols[k + 1u]);
                acc1 = _mm256_fmadd_pd(v1, x1, acc1);
                k += 2u;
            }
            while (k < end) {
                __m256d v0 = _mm256_broadcast_sd(vals + k);
                __m256d x0 = _mm256_loadu_pd(xb + cols[k]);
                acc0 = _mm256_fmadd_pd(v0, x0, acc0);
                k++;
            }
            acc0 = _mm256_add_pd(acc0, acc1);
            __m128d lo = _mm256_castpd256_pd128(acc0);
            __m128d hi = _mm256_extractf128_pd(acc0, 1);
            __m128d s2 = _mm_add_pd(lo, hi);
            __m128d sh = _mm_unpackhi_pd(s2, s2);
            y[r] += _mm_cvtsd_f64(_mm_add_sd(s2, sh));
#elif defined(__aarch64__) && defined(__ARM_NEON)
            float64x2_t acc0_lo = vdupq_n_f64(0.0);
            float64x2_t acc0_hi = vdupq_n_f64(0.0);
            float64x2_t acc1_lo = vdupq_n_f64(0.0);
            float64x2_t acc1_hi = vdupq_n_f64(0.0);
            while (k + 2u <= end) {
                float64x2_t v0 = vdupq_n_f64(vals[k]);
                const double *x0p = xb + cols[k];
                acc0_lo = vfmaq_f64(acc0_lo, v0, vld1q_f64(x0p));
                acc0_hi = vfmaq_f64(acc0_hi, v0, vld1q_f64(x0p + 2));
                float64x2_t v1 = vdupq_n_f64(vals[k + 1u]);
                const double *x1p = xb + cols[k + 1u];
                acc1_lo = vfmaq_f64(acc1_lo, v1, vld1q_f64(x1p));
                acc1_hi = vfmaq_f64(acc1_hi, v1, vld1q_f64(x1p + 2));
                k += 2u;
            }
            while (k < end) {
                float64x2_t v0 = vdupq_n_f64(vals[k]);
                const double *x0p = xb + cols[k];
                acc0_lo = vfmaq_f64(acc0_lo, v0, vld1q_f64(x0p));
                acc0_hi = vfmaq_f64(acc0_hi, v0, vld1q_f64(x0p + 2));
                k++;
            }
            float64x2_t s = vaddq_f64(vaddq_f64(acc0_lo, acc0_hi), vaddq_f64(acc1_lo, acc1_hi));
            y[r] += vaddvq_f64(s);
#else
            double a0 = 0.0, a1 = 0.0, a2 = 0.0, a3 = 0.0;
            for (; k < end; k++) {
                double v = vals[k];
                const double *xp = xb + cols[k];
                a0 += v * xp[0];
                a1 += v * xp[1];
                a2 += v * xp[2];
                a3 += v * xp[3];
            }
            y[r] += (a0 + a1) + (a2 + a3);
#endif
        }
    }
    uint64_t chk = 0;
    for (uint32_t r = 0; r < SPMV_N; r++) {
        uint64_t iv = (uint64_t)(int64_t)(y[r] * 32.0 + 1048576.0);
        chk = (chk ^ iv) * 11400714819323198485ULL + (uint64_t)r;
    }
    return chk;
}

// ============================================================================
// 4. Bloom Filter (131072 bits = 2048 u64, K=4, 16384 inserts, 200000 queries)
// ============================================================================
#define BLOOM_WORDS 2048u
#define BLOOM_MASK 131071u
#define BLOOM_INSERTS 16384u
#define BLOOM_QUERIES 200000u

static uint64_t g_bf_ins[BLOOM_INSERTS];
static uint64_t g_bf_qry[BLOOM_QUERIES];
static uint64_t g_bf_bits[BLOOM_WORDS];

static inline uint64_t bloom_mix(uint64_t z) {
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

static void bloom_init(void) {
    uint64_t seed = 0x777788889999aaaaULL;
    for (uint32_t i = 0; i < BLOOM_INSERTS; i++) {
        g_bf_ins[i] = splitmix64_next(&seed);
    }
    for (uint32_t i = 0; i < BLOOM_QUERIES; i++) {
        uint64_t r = splitmix64_next(&seed);
        if ((i & 3u) == 0u) {
            g_bf_qry[i] = g_bf_ins[(uint32_t)(r & 16383ULL)];
        } else {
            g_bf_qry[i] = r;
        }
    }
}

static uint64_t bench_bloom_filter_idiomatic(void) {
    uint64_t *bits = (uint64_t *)calloc(BLOOM_WORDS, sizeof(uint64_t));
    for (uint32_t i = 0; i < BLOOM_INSERTS; i++) {
        uint64_t key = g_bf_ins[i];
        uint64_t h1 = bloom_mix(key);
        uint64_t h2 = bloom_mix(key ^ 0x9e3779b97f4a7c15ULL) | 1ULL;
        for (uint32_t j = 0; j < 4u; j++) {
            uint32_t pos = (uint32_t)((h1 + (uint64_t)j * h2) & (uint64_t)BLOOM_MASK);
            bits[pos >> 6] |= 1ULL << (pos & 63u);
        }
    }

    uint64_t hits = 0;
    uint64_t hit_hash = 0;
    for (uint32_t q = 0; q < BLOOM_QUERIES; q++) {
        uint64_t key = g_bf_qry[q];
        uint64_t h1 = bloom_mix(key);
        uint64_t h2 = bloom_mix(key ^ 0x9e3779b97f4a7c15ULL) | 1ULL;
        bool found = true;
        for (uint32_t j = 0; j < 4u; j++) {
            uint32_t pos = (uint32_t)((h1 + (uint64_t)j * h2) & (uint64_t)BLOOM_MASK);
            if (((bits[pos >> 6] >> (pos & 63u)) & 1ULL) == 0ULL) {
                found = false;
                break;
            }
        }
        if (found) {
            hits++;
            hit_hash += (uint64_t)q * 2654435761ULL + 1ULL;
        }
    }
    free(bits);
    return (hits << 32) ^ hit_hash;
}

static uint64_t bench_bloom_filter_optimized(void) {
    uint64_t *restrict bits = g_bf_bits;
    const uint64_t *restrict ins = g_bf_ins;
    const uint64_t *restrict qry = g_bf_qry;
    memset(bits, 0, BLOOM_WORDS * sizeof(uint64_t));

    for (uint32_t i = 0; i < BLOOM_INSERTS; i++) {
        uint64_t key = ins[i];
        uint32_t a = (uint32_t)(bloom_mix(key) & BLOOM_MASK);
        uint32_t b = (uint32_t)((bloom_mix(key ^ 0x9e3779b97f4a7c15ULL) | 1ULL) & BLOOM_MASK);
        uint32_t p0 = a;
        uint32_t p1 = (p0 + b) & BLOOM_MASK;
        uint32_t p2 = (p1 + b) & BLOOM_MASK;
        uint32_t p3 = (p2 + b) & BLOOM_MASK;
        bits[p0 >> 6] |= 1ULL << (p0 & 63u);
        bits[p1 >> 6] |= 1ULL << (p1 & 63u);
        bits[p2 >> 6] |= 1ULL << (p2 & 63u);
        bits[p3 >> 6] |= 1ULL << (p3 & 63u);
    }

    uint64_t hits = 0;
    uint64_t hit_hash = 0;
    for (uint32_t q = 0; q < BLOOM_QUERIES; q += 4u) {
        uint64_t k0 = qry[q];
        uint64_t k1 = qry[q + 1u];
        uint64_t k2 = qry[q + 2u];
        uint64_t k3 = qry[q + 3u];

        uint32_t a0 = (uint32_t)(bloom_mix(k0) & BLOOM_MASK);
        uint32_t b0 = (uint32_t)((bloom_mix(k0 ^ 0x9e3779b97f4a7c15ULL) | 1ULL) & BLOOM_MASK);
        uint32_t a1 = (uint32_t)(bloom_mix(k1) & BLOOM_MASK);
        uint32_t b1 = (uint32_t)((bloom_mix(k1 ^ 0x9e3779b97f4a7c15ULL) | 1ULL) & BLOOM_MASK);
        uint32_t a2 = (uint32_t)(bloom_mix(k2) & BLOOM_MASK);
        uint32_t b2 = (uint32_t)((bloom_mix(k2 ^ 0x9e3779b97f4a7c15ULL) | 1ULL) & BLOOM_MASK);
        uint32_t a3 = (uint32_t)(bloom_mix(k3) & BLOOM_MASK);
        uint32_t b3 = (uint32_t)((bloom_mix(k3 ^ 0x9e3779b97f4a7c15ULL) | 1ULL) & BLOOM_MASK);

        uint32_t p00 = a0, p01 = (a0 + b0) & BLOOM_MASK, p02 = (a0 + 2u * b0) & BLOOM_MASK, p03 = (a0 + 3u * b0) & BLOOM_MASK;
        uint32_t p10 = a1, p11 = (a1 + b1) & BLOOM_MASK, p12 = (a1 + 2u * b1) & BLOOM_MASK, p13 = (a1 + 3u * b1) & BLOOM_MASK;
        uint32_t p20 = a2, p21 = (a2 + b2) & BLOOM_MASK, p22 = (a2 + 2u * b2) & BLOOM_MASK, p23 = (a2 + 3u * b2) & BLOOM_MASK;
        uint32_t p30 = a3, p31 = (a3 + b3) & BLOOM_MASK, p32 = (a3 + 2u * b3) & BLOOM_MASK, p33 = (a3 + 3u * b3) & BLOOM_MASK;

        uint64_t ok0 = ((bits[p00 >> 6] >> (p00 & 63u))
                      & (bits[p01 >> 6] >> (p01 & 63u))
                      & (bits[p02 >> 6] >> (p02 & 63u))
                      & (bits[p03 >> 6] >> (p03 & 63u))) & 1ULL;
        uint64_t ok1 = ((bits[p10 >> 6] >> (p10 & 63u))
                      & (bits[p11 >> 6] >> (p11 & 63u))
                      & (bits[p12 >> 6] >> (p12 & 63u))
                      & (bits[p13 >> 6] >> (p13 & 63u))) & 1ULL;
        uint64_t ok2 = ((bits[p20 >> 6] >> (p20 & 63u))
                      & (bits[p21 >> 6] >> (p21 & 63u))
                      & (bits[p22 >> 6] >> (p22 & 63u))
                      & (bits[p23 >> 6] >> (p23 & 63u))) & 1ULL;
        uint64_t ok3 = ((bits[p30 >> 6] >> (p30 & 63u))
                      & (bits[p31 >> 6] >> (p31 & 63u))
                      & (bits[p32 >> 6] >> (p32 & 63u))
                      & (bits[p33 >> 6] >> (p33 & 63u))) & 1ULL;

        hits += ok0 + ok1 + ok2 + ok3;
        hit_hash += ok0 * ((uint64_t)q * 2654435761ULL + 1ULL)
                  + ok1 * ((uint64_t)(q + 1u) * 2654435761ULL + 1ULL)
                  + ok2 * ((uint64_t)(q + 2u) * 2654435761ULL + 1ULL)
                  + ok3 * ((uint64_t)(q + 3u) * 2654435761ULL + 1ULL);
    }
    return (hits << 32) ^ hit_hash;
}

int main(void) {
    bigint_init();
    gol_init();
    spmv_init();
    bloom_init();

    bench_run("bigint_mul", "idiomatic", bench_bigint_mul_idiomatic, 15000000ULL, 15);
    bench_run("bigint_mul", "optimized", bench_bigint_mul_optimized, 15000000ULL, 15);
    bench_run("game_of_life", "idiomatic", bench_game_of_life_idiomatic, 15000000ULL, 15);
    bench_run("game_of_life", "optimized", bench_game_of_life_optimized, 15000000ULL, 15);
    bench_run("sparse_spmv", "idiomatic", bench_sparse_spmv_idiomatic, 15000000ULL, 15);
    bench_run("sparse_spmv", "optimized", bench_sparse_spmv_optimized, 15000000ULL, 15);
    bench_run("bloom_filter", "idiomatic", bench_bloom_filter_idiomatic, 15000000ULL, 15);
    bench_run("bloom_filter", "optimized", bench_bloom_filter_optimized, 15000000ULL, 15);
    return 0;
}

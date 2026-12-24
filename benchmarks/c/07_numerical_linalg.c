#include "bench_common.h"
#ifdef __x86_64__
#include <immintrin.h>
#elif defined(__aarch64__) && defined(__ARM_NEON)
#include <arm_neon.h>
#endif

// ============================================================================
// 1. LU / Gaussian Elimination Linear Solver (128x128 f64, partial pivoting)
// ============================================================================
#define LU_N 128
#define LU_N2 (LU_N * LU_N)

static double g_lu_orig_a[LU_N2];
static double g_lu_orig_b[LU_N];
static double g_lu_work_a[LU_N2];
static double g_lu_work_b[LU_N];
static double g_lu_work_x[LU_N];

static void lu_init(void) {
    for (int i = 0; i < LU_N; i++) {
        for (int j = 0; j < LU_N; j++) {
            if (i == j) {
                g_lu_orig_a[i * LU_N + j] = 20.0 + (double)((i * 17 + 3) & 31) * 0.1;
            } else {
                g_lu_orig_a[i * LU_N + j] = ((double)((i * 31 + j * 13) & 63) - 32.0) * 0.01;
            }
        }
        g_lu_orig_b[i] = (double)((i * 23 + 7) & 63) * 0.1 + 1.0;
    }
}

static uint64_t bench_lu_solve_idiomatic(void) {
    int n = (int)bench_black_box_u64(LU_N);
    if (n > LU_N) return 0;
    double *a = (double *)malloc((size_t)(n * n) * sizeof(double));
    double *rhs = (double *)malloc((size_t)n * sizeof(double));
    double *x = (double *)malloc((size_t)n * sizeof(double));
    for (int i = 0; i < n; i++) {
        for (int j = 0; j < n; j++) {
            if (i == j) {
                a[i * n + j] = 20.0 + (double)((i * 17 + 3) & 31) * 0.1;
            } else {
                a[i * n + j] = ((double)((i * 31 + j * 13) & 63) - 32.0) * 0.01;
            }
        }
        rhs[i] = (double)((i * 23 + 7) & 63) * 0.1 + 1.0;
    }

    for (int k = 0; k < n; k++) {
        int piv = k;
        double max_val = fabs(a[k * n + k]);
        for (int i = k + 1; i < n; i++) {
            double v = fabs(a[i * n + k]);
            if (v > max_val) {
                max_val = v;
                piv = i;
            }
        }
        if (piv != k) {
            for (int j = k; j < n; j++) {
                double tmp = a[k * n + j];
                a[k * n + j] = a[piv * n + j];
                a[piv * n + j] = tmp;
            }
            double tb = rhs[k];
            rhs[k] = rhs[piv];
            rhs[piv] = tb;
        }
        for (int i = k + 1; i < n; i++) {
            double factor = a[i * n + k] / a[k * n + k];
            for (int j = k + 1; j < n; j++) {
                a[i * n + j] -= factor * a[k * n + j];
            }
            rhs[i] -= factor * rhs[k];
        }
    }

    for (int i = n - 1; i >= 0; i--) {
        double sum = rhs[i];
        for (int j = i + 1; j < n; j++) {
            sum -= a[i * n + j] * x[j];
        }
        x[i] = sum / a[i * n + i];
    }

    double acc = 0.0;
    for (int i = 0; i < n; i++) acc += fabs(x[i]);
    free(x);
    free(rhs);
    free(a);
    return (uint64_t)llround(acc * 1000000.0);
}

static uint64_t bench_lu_solve_optimized(void) {
    int n = (int)bench_black_box_u64(LU_N);
    if (n > LU_N) return 0;
    memcpy(g_lu_work_a, g_lu_orig_a, sizeof(g_lu_work_a));
    memcpy(g_lu_work_b, g_lu_orig_b, sizeof(g_lu_work_b));
    double *restrict a = g_lu_work_a;
    double *restrict rhs = g_lu_work_b;
    double *restrict x = g_lu_work_x;

    for (int k = 0; k < n; k++) {
        double *ak = &a[k * LU_N];
        int piv = k;
        double max_val = fabs(ak[k]);
        for (int i = k + 1; i < n; i++) {
            double v = fabs(a[i * LU_N + k]);
            if (v > max_val) {
                max_val = v;
                piv = i;
            }
        }
        if (piv != k) {
            double *ap = &a[piv * LU_N];
            for (int j = k; j < n; j++) {
                double tmp = ak[j];
                ak[j] = ap[j];
                ap[j] = tmp;
            }
            double tb = rhs[k];
            rhs[k] = rhs[piv];
            rhs[piv] = tb;
        }
        double inv_piv = 1.0 / ak[k];
        double rk = rhs[k];

        int i = k + 1;
        for (; i + 1 < n; i += 2) {
            double *ai0 = &a[i * LU_N];
            double *ai1 = &a[(i + 1) * LU_N];
            double f0 = ai0[k] * inv_piv;
            double f1 = ai1[k] * inv_piv;
            rhs[i] -= f0 * rk;
            rhs[i + 1] -= f1 * rk;
            int j = k + 1;
#ifdef __x86_64__
            __m256d vf0 = _mm256_set1_pd(f0);
            __m256d vf1 = _mm256_set1_pd(f1);
            for (; j + 7 < n; j += 8) {
                __m256d ak0 = _mm256_loadu_pd(&ak[j]);
                __m256d ak1 = _mm256_loadu_pd(&ak[j + 4]);
                _mm256_storeu_pd(&ai0[j],     _mm256_fnmadd_pd(vf0, ak0, _mm256_loadu_pd(&ai0[j])));
                _mm256_storeu_pd(&ai0[j + 4], _mm256_fnmadd_pd(vf0, ak1, _mm256_loadu_pd(&ai0[j + 4])));
                _mm256_storeu_pd(&ai1[j],     _mm256_fnmadd_pd(vf1, ak0, _mm256_loadu_pd(&ai1[j])));
                _mm256_storeu_pd(&ai1[j + 4], _mm256_fnmadd_pd(vf1, ak1, _mm256_loadu_pd(&ai1[j + 4])));
            }
            for (; j + 3 < n; j += 4) {
                __m256d ak0 = _mm256_loadu_pd(&ak[j]);
                _mm256_storeu_pd(&ai0[j], _mm256_fnmadd_pd(vf0, ak0, _mm256_loadu_pd(&ai0[j])));
                _mm256_storeu_pd(&ai1[j], _mm256_fnmadd_pd(vf1, ak0, _mm256_loadu_pd(&ai1[j])));
            }
#elif defined(__aarch64__) && defined(__ARM_NEON)
            float64x2_t vf0 = vdupq_n_f64(f0);
            float64x2_t vf1 = vdupq_n_f64(f1);
            for (; j + 7 < n; j += 8) {
                float64x2_t ak0 = vld1q_f64(&ak[j]);
                float64x2_t ak1 = vld1q_f64(&ak[j + 2]);
                float64x2_t ak2 = vld1q_f64(&ak[j + 4]);
                float64x2_t ak3 = vld1q_f64(&ak[j + 6]);
                vst1q_f64(&ai0[j],     vfmsq_f64(vld1q_f64(&ai0[j]),     vf0, ak0));
                vst1q_f64(&ai0[j + 2], vfmsq_f64(vld1q_f64(&ai0[j + 2]), vf0, ak1));
                vst1q_f64(&ai0[j + 4], vfmsq_f64(vld1q_f64(&ai0[j + 4]), vf0, ak2));
                vst1q_f64(&ai0[j + 6], vfmsq_f64(vld1q_f64(&ai0[j + 6]), vf0, ak3));
                vst1q_f64(&ai1[j],     vfmsq_f64(vld1q_f64(&ai1[j]),     vf1, ak0));
                vst1q_f64(&ai1[j + 2], vfmsq_f64(vld1q_f64(&ai1[j + 2]), vf1, ak1));
                vst1q_f64(&ai1[j + 4], vfmsq_f64(vld1q_f64(&ai1[j + 4]), vf1, ak2));
                vst1q_f64(&ai1[j + 6], vfmsq_f64(vld1q_f64(&ai1[j + 6]), vf1, ak3));
            }
            for (; j + 1 < n; j += 2) {
                float64x2_t ak0 = vld1q_f64(&ak[j]);
                vst1q_f64(&ai0[j], vfmsq_f64(vld1q_f64(&ai0[j]), vf0, ak0));
                vst1q_f64(&ai1[j], vfmsq_f64(vld1q_f64(&ai1[j]), vf1, ak0));
            }
#endif
            for (; j < n; j++) {
                double akj = ak[j];
                ai0[j] -= f0 * akj;
                ai1[j] -= f1 * akj;
            }
        }
        if (i < n) {
            double *ai = &a[i * LU_N];
            double f = ai[k] * inv_piv;
            rhs[i] -= f * rk;
            int j = k + 1;
#ifdef __x86_64__
            __m256d vf = _mm256_set1_pd(f);
            for (; j + 3 < n; j += 4) {
                _mm256_storeu_pd(&ai[j], _mm256_fnmadd_pd(vf, _mm256_loadu_pd(&ak[j]), _mm256_loadu_pd(&ai[j])));
            }
#elif defined(__aarch64__) && defined(__ARM_NEON)
            float64x2_t vf = vdupq_n_f64(f);
            for (; j + 3 < n; j += 4) {
                vst1q_f64(&ai[j],     vfmsq_f64(vld1q_f64(&ai[j]),     vf, vld1q_f64(&ak[j])));
                vst1q_f64(&ai[j + 2], vfmsq_f64(vld1q_f64(&ai[j + 2]), vf, vld1q_f64(&ak[j + 2])));
            }
            for (; j + 1 < n; j += 2) {
                vst1q_f64(&ai[j], vfmsq_f64(vld1q_f64(&ai[j]), vf, vld1q_f64(&ak[j])));
            }
#endif
            for (; j < n; j++) ai[j] -= f * ak[j];
        }
    }

    for (int i = n - 1; i >= 0; i--) {
        const double *ai = &a[i * LU_N];
        int j = i + 1;
#ifdef __x86_64__
        __m256d vacc = _mm256_setzero_pd();
        for (; j + 3 < n; j += 4) {
            vacc = _mm256_fmadd_pd(_mm256_loadu_pd(&ai[j]), _mm256_loadu_pd(&x[j]), vacc);
        }
        double lanes[4];
        _mm256_storeu_pd(lanes, vacc);
        double dot = (lanes[0] + lanes[1]) + (lanes[2] + lanes[3]);
#elif defined(__aarch64__) && defined(__ARM_NEON)
        float64x2_t vacc0 = vdupq_n_f64(0.0);
        float64x2_t vacc1 = vdupq_n_f64(0.0);
        for (; j + 3 < n; j += 4) {
            vacc0 = vfmaq_f64(vacc0, vld1q_f64(&ai[j]),     vld1q_f64(&x[j]));
            vacc1 = vfmaq_f64(vacc1, vld1q_f64(&ai[j + 2]), vld1q_f64(&x[j + 2]));
        }
        for (; j + 1 < n; j += 2) {
            vacc0 = vfmaq_f64(vacc0, vld1q_f64(&ai[j]), vld1q_f64(&x[j]));
        }
        double dot = vaddvq_f64(vaddq_f64(vacc0, vacc1));
#else
        double dot = 0.0;
#endif
        for (; j < n; j++) dot += ai[j] * x[j];
        x[i] = (rhs[i] - dot) / ai[i];
    }

    double acc = 0.0;
    for (int i = 0; i < n; i++) acc += fabs(x[i]);
    return (uint64_t)llround(acc * 1000000.0);
}

// ============================================================================
// 2. 2D Separable Gaussian Blur (256x256 u32, 10 rounds)
// ============================================================================
#define IMG_W 256
#define IMG_H 256
#define IMG_N (IMG_W * IMG_H)
#define BLUR_ROUNDS 10

static uint32_t g_img_orig[IMG_N];
static uint32_t g_img_a[IMG_N];
static uint32_t g_img_b[IMG_N];
static uint32_t g_blur_row0[IMG_W];
static uint32_t g_blur_row1[IMG_W];
static uint32_t g_blur_row2[IMG_W];

static void blur_init(void) {
    for (uint32_t y = 0; y < IMG_H; y++) {
        for (uint32_t x = 0; x < IMG_W; x++) {
            g_img_orig[y * IMG_W + x] = ((y * 73u + x * 37u) ^ (y >> 2)) & 255u;
        }
    }
}

static uint64_t bench_conv2d_blur_idiomatic(void) {
    int rounds = (int)bench_black_box_u64(BLUR_ROUNDS);
    uint32_t *src = (uint32_t *)malloc((size_t)IMG_N * sizeof(uint32_t));
    uint32_t *dst = (uint32_t *)malloc((size_t)IMG_N * sizeof(uint32_t));
    for (uint32_t y = 0; y < IMG_H; y++) {
        for (uint32_t x = 0; x < IMG_W; x++) {
            uint32_t v = ((y * 73u + x * 37u) ^ (y >> 2)) & 255u;
            src[y * IMG_W + x] = v;
            dst[y * IMG_W + x] = v;
        }
    }
    for (int r = 0; r < rounds; r++) {
        for (int y = 1; y < IMG_H - 1; y++) {
            for (int x = 1; x < IMG_W - 1; x++) {
                uint32_t s =
                    src[(y - 1) * IMG_W + (x - 1)] + 2u * src[(y - 1) * IMG_W + x] + src[(y - 1) * IMG_W + (x + 1)] +
                    2u * src[y * IMG_W + (x - 1)]  + 4u * src[y * IMG_W + x]       + 2u * src[y * IMG_W + (x + 1)] +
                    src[(y + 1) * IMG_W + (x - 1)] + 2u * src[(y + 1) * IMG_W + x] + src[(y + 1) * IMG_W + (x + 1)];
                dst[y * IMG_W + x] = s >> 4;
            }
        }
        uint32_t *tmp = src;
        src = dst;
        dst = tmp;
    }
    uint64_t sum = 0;
    for (uint32_t i = 0; i < IMG_N; i++) {
        sum += (uint64_t)src[i] * (uint64_t)(i + 1u);
    }
    free(dst);
    free(src);
    return sum;
}

static inline void blur_horiz_row_avx2(const uint32_t *restrict row, uint32_t *restrict out) {
    int x = 1;
#ifdef __x86_64__
    for (; x + 7 < IMG_W - 1; x += 8) {
        __m256i l = _mm256_loadu_si256((const __m256i *)&row[x - 1]);
        __m256i c = _mm256_loadu_si256((const __m256i *)&row[x]);
        __m256i r = _mm256_loadu_si256((const __m256i *)&row[x + 1]);
        __m256i s = _mm256_add_epi32(_mm256_add_epi32(l, r), _mm256_slli_epi32(c, 1));
        _mm256_storeu_si256((__m256i *)&out[x], s);
    }
#elif defined(__aarch64__) && defined(__ARM_NEON)
    for (; x + 7 < IMG_W - 1; x += 8) {
        uint32x4_t l0 = vld1q_u32(&row[x - 1]);
        uint32x4_t c0 = vld1q_u32(&row[x]);
        uint32x4_t r0 = vld1q_u32(&row[x + 1]);
        uint32x4_t l1 = vld1q_u32(&row[x + 3]);
        uint32x4_t c1 = vld1q_u32(&row[x + 4]);
        uint32x4_t r1 = vld1q_u32(&row[x + 5]);
        uint32x4_t s0 = vaddq_u32(vaddq_u32(l0, r0), vshlq_n_u32(c0, 1));
        uint32x4_t s1 = vaddq_u32(vaddq_u32(l1, r1), vshlq_n_u32(c1, 1));
        vst1q_u32(&out[x], s0);
        vst1q_u32(&out[x + 4], s1);
    }
    for (; x + 3 < IMG_W - 1; x += 4) {
        uint32x4_t l = vld1q_u32(&row[x - 1]);
        uint32x4_t c = vld1q_u32(&row[x]);
        uint32x4_t r = vld1q_u32(&row[x + 1]);
        uint32x4_t s = vaddq_u32(vaddq_u32(l, r), vshlq_n_u32(c, 1));
        vst1q_u32(&out[x], s);
    }
#endif
    for (; x < IMG_W - 1; x++) {
        out[x] = row[x - 1] + (row[x] << 1) + row[x + 1];
    }
}

static uint64_t bench_conv2d_blur_optimized(void) {
    int rounds = (int)bench_black_box_u64(BLUR_ROUNDS);
    memcpy(g_img_a, g_img_orig, sizeof(g_img_a));
    memcpy(g_img_b, g_img_orig, (size_t)IMG_W * sizeof(uint32_t));
    memcpy(&g_img_b[(IMG_H - 1) * IMG_W], &g_img_orig[(IMG_H - 1) * IMG_W], (size_t)IMG_W * sizeof(uint32_t));
    for (int y = 1; y < IMG_H - 1; y++) {
        g_img_b[y * IMG_W] = g_img_orig[y * IMG_W];
        g_img_b[y * IMG_W + (IMG_W - 1)] = g_img_orig[y * IMG_W + (IMG_W - 1)];
    }
    uint32_t *src = g_img_a;
    uint32_t *dst = g_img_b;

    for (int round = 0; round < rounds; round++) {
        uint32_t *r0 = g_blur_row0;
        uint32_t *r1 = g_blur_row1;
        uint32_t *r2 = g_blur_row2;
        blur_horiz_row_avx2(&src[0], r0);
        blur_horiz_row_avx2(&src[IMG_W], r1);
        for (int y = 1; y < IMG_H - 1; y++) {
            blur_horiz_row_avx2(&src[(y + 1) * IMG_W], r2);
            uint32_t *drow = &dst[y * IMG_W];
            int x = 1;
#ifdef __x86_64__
            for (; x + 7 < IMG_W - 1; x += 8) {
                __m256i t0 = _mm256_loadu_si256((const __m256i *)&r0[x]);
                __m256i t1 = _mm256_loadu_si256((const __m256i *)&r1[x]);
                __m256i t2 = _mm256_loadu_si256((const __m256i *)&r2[x]);
                __m256i s = _mm256_add_epi32(_mm256_add_epi32(t0, t2), _mm256_slli_epi32(t1, 1));
                _mm256_storeu_si256((__m256i *)&drow[x], _mm256_srli_epi32(s, 4));
            }
#elif defined(__aarch64__) && defined(__ARM_NEON)
            for (; x + 7 < IMG_W - 1; x += 8) {
                uint32x4_t t0a = vld1q_u32(&r0[x]);
                uint32x4_t t1a = vld1q_u32(&r1[x]);
                uint32x4_t t2a = vld1q_u32(&r2[x]);
                uint32x4_t t0b = vld1q_u32(&r0[x + 4]);
                uint32x4_t t1b = vld1q_u32(&r1[x + 4]);
                uint32x4_t t2b = vld1q_u32(&r2[x + 4]);
                uint32x4_t sa = vaddq_u32(vaddq_u32(t0a, t2a), vshlq_n_u32(t1a, 1));
                uint32x4_t sb = vaddq_u32(vaddq_u32(t0b, t2b), vshlq_n_u32(t1b, 1));
                vst1q_u32(&drow[x], vshrq_n_u32(sa, 4));
                vst1q_u32(&drow[x + 4], vshrq_n_u32(sb, 4));
            }
            for (; x + 3 < IMG_W - 1; x += 4) {
                uint32x4_t t0 = vld1q_u32(&r0[x]);
                uint32x4_t t1 = vld1q_u32(&r1[x]);
                uint32x4_t t2 = vld1q_u32(&r2[x]);
                uint32x4_t s = vaddq_u32(vaddq_u32(t0, t2), vshlq_n_u32(t1, 1));
                vst1q_u32(&drow[x], vshrq_n_u32(s, 4));
            }
#endif
            for (; x < IMG_W - 1; x++) {
                drow[x] = (r0[x] + (r1[x] << 1) + r2[x]) >> 4;
            }
            uint32_t *rot = r0;
            r0 = r1;
            r1 = r2;
            r2 = rot;
        }
        uint32_t *swap = src;
        src = dst;
        dst = swap;
    }

    uint64_t sum = 0;
    for (uint32_t i = 0; i < IMG_N; i++) {
        sum += (uint64_t)src[i] * (uint64_t)(i + 1u);
    }
    return sum;
}

// ============================================================================
// 3. Prefix Sum + 256-Bin Histogram (262,144 u32 inputs)
// ============================================================================
#define PH_N 262144

static uint32_t g_ph_in[PH_N];
static uint64_t g_ph_out[PH_N];

static void prefix_hist_init(void) {
    uint64_t st = 0x123456789ABCDEF0ULL;
    for (uint32_t i = 0; i < PH_N; i++) {
        g_ph_in[i] = (uint32_t)(splitmix64_next(&st) & 65535ULL);
    }
}

static uint64_t bench_prefix_hist_idiomatic(void) {
    uint32_t n = (uint32_t)bench_black_box_u64(PH_N);
    if (n > PH_N) return 0;
    uint32_t hist[256];
    memset(hist, 0, sizeof(hist));
    uint64_t *out = (uint64_t *)calloc((size_t)n, sizeof(uint64_t));
    uint64_t acc = 0;
    for (uint32_t i = 0; i < n; i++) {
        uint32_t v = g_ph_in[i];
        hist[v & 255u]++;
        acc += (uint64_t)v;
        out[i] = acc;
    }
    uint64_t hist_hash = 0;
    for (uint32_t b = 0; b < 256u; b++) {
        hist_hash += (uint64_t)hist[b] * (uint64_t)(b * 17u + 1u);
    }
    uint64_t res = hist_hash ^ out[n - 1] ^ (out[n / 2] * 31ULL);
    free(out);
    return res;
}

static uint64_t bench_prefix_hist_optimized(void) {
    uint32_t n = (uint32_t)bench_black_box_u64(PH_N);
    if (n > PH_N) return 0;
    uint32_t h0[256], h1[256], h2[256], h3[256];
    memset(h0, 0, sizeof(h0));
    memset(h1, 0, sizeof(h1));
    memset(h2, 0, sizeof(h2));
    memset(h3, 0, sizeof(h3));

    const uint32_t *restrict inp = g_ph_in;
    uint64_t *restrict out = g_ph_out;
#ifdef __x86_64__
    __m256i vacc = _mm256_setzero_si256();
    const __m256i vzero = _mm256_setzero_si256();
    for (uint32_t i = 0; i < n; i += 4) {
        __m128i raw = _mm_loadu_si128((const __m128i *)&inp[i]);
        uint32_t v0 = inp[i];
        uint32_t v1 = inp[i + 1];
        uint32_t v2 = inp[i + 2];
        uint32_t v3 = inp[i + 3];
        h0[v0 & 255u]++;
        h1[v1 & 255u]++;
        h2[v2 & 255u]++;
        h3[v3 & 255u]++;

        __m256i v = _mm256_cvtepu32_epi64(raw);
        __m256i s1 = _mm256_add_epi64(v, _mm256_slli_si256(v, 8));
        __m256i carry_lo = _mm256_permute4x64_epi64(s1, 0x55);
        __m256i carry_hi = _mm256_blend_epi32(vzero, carry_lo, 0xF0);
        __m256i psum = _mm256_add_epi64(_mm256_add_epi64(s1, carry_hi), vacc);
        _mm256_storeu_si256((__m256i *)&out[i], psum);
        vacc = _mm256_permute4x64_epi64(psum, 0xFF);
    }
#elif defined(__aarch64__) && defined(__ARM_NEON)
    uint64x2_t vacc = vdupq_n_u64(0);
    const uint64x2_t vzero = vdupq_n_u64(0);
    uint32_t i = 0;
    for (; i + 3 < n; i += 4) {
        uint32x4_t raw = vld1q_u32(&inp[i]);
        uint32_t v0 = inp[i];
        uint32_t v1 = inp[i + 1];
        uint32_t v2 = inp[i + 2];
        uint32_t v3 = inp[i + 3];
        h0[v0 & 255u]++;
        h1[v1 & 255u]++;
        h2[v2 & 255u]++;
        h3[v3 & 255u]++;

        uint64x2_t lo = vmovl_u32(vget_low_u32(raw));
        uint64x2_t hi = vmovl_u32(vget_high_u32(raw));
        uint64x2_t s_lo = vaddq_u64(lo, vextq_u64(vzero, lo, 1));
        uint64x2_t s_hi = vaddq_u64(hi, vextq_u64(vzero, hi, 1));
        uint64x2_t s_hi_full = vaddq_u64(s_hi, vdupq_laneq_u64(s_lo, 1));
        uint64x2_t p_lo = vaddq_u64(s_lo, vacc);
        uint64x2_t p_hi = vaddq_u64(s_hi_full, vacc);
        vst1q_u64(&out[i], p_lo);
        vst1q_u64(&out[i + 2], p_hi);
        vacc = vaddq_u64(vacc, vdupq_laneq_u64(s_hi_full, 1));
    }
    uint64_t acc = vgetq_lane_u64(vacc, 1);
    for (; i < n; i++) {
        uint32_t v = inp[i];
        h0[v & 255u]++;
        acc += (uint64_t)v;
        out[i] = acc;
    }
#else
    uint64_t acc = 0;
    for (uint32_t i = 0; i < n; i += 4) {
        uint32_t v0 = inp[i];
        uint32_t v1 = inp[i + 1];
        uint32_t v2 = inp[i + 2];
        uint32_t v3 = inp[i + 3];
        h0[v0 & 255u]++;
        h1[v1 & 255u]++;
        h2[v2 & 255u]++;
        h3[v3 & 255u]++;
        acc += (uint64_t)v0; out[i] = acc;
        acc += (uint64_t)v1; out[i + 1] = acc;
        acc += (uint64_t)v2; out[i + 2] = acc;
        acc += (uint64_t)v3; out[i + 3] = acc;
    }
#endif

    uint64_t hist_hash = 0;
    for (uint32_t b = 0; b < 256u; b++) {
        uint32_t c = h0[b] + h1[b] + h2[b] + h3[b];
        hist_hash += (uint64_t)c * (uint64_t)(b * 17u + 1u);
    }
    return hist_hash ^ out[n - 1] ^ (out[n / 2] * 31ULL);
}

// ============================================================================
// 4. Monte Carlo Pi (2,000,000 samples = 4 streams x 500,000 xorshift64*)
// ============================================================================
#define MC_PER_STREAM 500000
#define MC_MUL 2685821657736338717ULL

static inline uint64_t xorshift64s(uint64_t *s) {
    uint64_t x = *s;
    x ^= x >> 12;
    x ^= x << 25;
    x ^= x >> 27;
    *s = x;
    return x * MC_MUL;
}

static uint64_t bench_monte_carlo_pi_idiomatic(void) {
    uint64_t seeds[4] = {
        bench_black_box_u64(0x9e3779b97f4a7c15ULL),
        bench_black_box_u64(0xbf58476d1ce4e5b9ULL),
        bench_black_box_u64(0x94d049bb133111ebULL),
        bench_black_box_u64(0x2545f4914f6cdd1dULL),
    };
    const double scale = 1.0 / 16777216.0;
    uint64_t inside = 0;
    for (int st = 0; st < 4; st++) {
        uint64_t s = seeds[st];
        for (int i = 0; i < MC_PER_STREAM; i++) {
            uint64_t r = xorshift64s(&s);
            double x = (double)(r & 0xFFFFFFULL) * scale;
            double y = (double)((r >> 24) & 0xFFFFFFULL) * scale;
            if (x * x + y * y <= 1.0) inside++;
        }
    }
    return inside;
}

static uint64_t bench_monte_carlo_pi_optimized(void) {
#ifdef __x86_64__
    uint64_t s0 = bench_black_box_u64(0x9e3779b97f4a7c15ULL);
    uint64_t s1 = bench_black_box_u64(0xbf58476d1ce4e5b9ULL);
    uint64_t s2 = bench_black_box_u64(0x94d049bb133111ebULL);
    uint64_t s3 = bench_black_box_u64(0x2545f4914f6cdd1dULL);

    const __m256d v1 = _mm256_set1_pd(1.0);
    const __m256i vexp = _mm256_set1_epi64x((long long)0x3FF0000000000000ULL);
    const __m256i vmask = _mm256_set1_epi64x(0xFFFFFFLL);
    uint64_t inside = 0;

    for (int i = 0; i < MC_PER_STREAM; i++) {
        s0 ^= s0 >> 12; s0 ^= s0 << 25; s0 ^= s0 >> 27; uint64_t r0 = s0 * MC_MUL;
        s1 ^= s1 >> 12; s1 ^= s1 << 25; s1 ^= s1 >> 27; uint64_t r1 = s1 * MC_MUL;
        s2 ^= s2 >> 12; s2 ^= s2 << 25; s2 ^= s2 >> 27; uint64_t r2 = s2 * MC_MUL;
        s3 ^= s3 >> 12; s3 ^= s3 << 25; s3 ^= s3 >> 27; uint64_t r3 = s3 * MC_MUL;

        __m256i vr = _mm256_set_epi64x((long long)r3, (long long)r2, (long long)r1, (long long)r0);
        __m256i vxi = _mm256_or_si256(vexp, _mm256_slli_epi64(_mm256_and_si256(vr, vmask), 28));
        __m256i vyi = _mm256_or_si256(vexp, _mm256_slli_epi64(_mm256_and_si256(_mm256_srli_epi64(vr, 24), vmask), 28));
        __m256d vx = _mm256_sub_pd(_mm256_castsi256_pd(vxi), v1);
        __m256d vy = _mm256_sub_pd(_mm256_castsi256_pd(vyi), v1);
        __m256d dist2 = _mm256_fmadd_pd(vx, vx, _mm256_mul_pd(vy, vy));
        int mask = _mm256_movemask_pd(_mm256_cmp_pd(dist2, v1, _CMP_LE_OQ));
        inside += (uint64_t)__builtin_popcount((unsigned int)mask);
    }
    return inside;
#elif defined(__aarch64__) && defined(__ARM_NEON)
    uint64_t s0 = bench_black_box_u64(0x9e3779b97f4a7c15ULL);
    uint64_t s1 = bench_black_box_u64(0xbf58476d1ce4e5b9ULL);
    uint64_t s2 = bench_black_box_u64(0x94d049bb133111ebULL);
    uint64_t s3 = bench_black_box_u64(0x2545f4914f6cdd1dULL);

    const float64x2_t v1 = vdupq_n_f64(1.0);
    const uint64x2_t vmask = vdupq_n_u64(0xFFFFFFULL);
    uint64x2_t vinside0 = vdupq_n_u64(0);
    uint64x2_t vinside1 = vdupq_n_u64(0);

    for (int i = 0; i < MC_PER_STREAM; i++) {
        s0 ^= s0 >> 12; s0 ^= s0 << 25; s0 ^= s0 >> 27; uint64_t r0 = s0 * MC_MUL;
        s1 ^= s1 >> 12; s1 ^= s1 << 25; s1 ^= s1 >> 27; uint64_t r1 = s1 * MC_MUL;
        s2 ^= s2 >> 12; s2 ^= s2 << 25; s2 ^= s2 >> 27; uint64_t r2 = s2 * MC_MUL;
        s3 ^= s3 >> 12; s3 ^= s3 << 25; s3 ^= s3 >> 27; uint64_t r3 = s3 * MC_MUL;

        uint64x2_t vr0 = vsetq_lane_u64(r1, vdupq_n_u64(r0), 1);
        uint64x2_t vr1 = vsetq_lane_u64(r3, vdupq_n_u64(r2), 1);

        float64x2_t vx0 = vcvtq_n_f64_u64(vandq_u64(vr0, vmask), 24);
        float64x2_t vy0 = vcvtq_n_f64_u64(vandq_u64(vshrq_n_u64(vr0, 24), vmask), 24);
        float64x2_t dist2_0 = vfmaq_f64(vmulq_f64(vy0, vy0), vx0, vx0);
        vinside0 = vsubq_u64(vinside0, vcleq_f64(dist2_0, v1));

        float64x2_t vx1 = vcvtq_n_f64_u64(vandq_u64(vr1, vmask), 24);
        float64x2_t vy1 = vcvtq_n_f64_u64(vandq_u64(vshrq_n_u64(vr1, 24), vmask), 24);
        float64x2_t dist2_1 = vfmaq_f64(vmulq_f64(vy1, vy1), vx1, vx1);
        vinside1 = vsubq_u64(vinside1, vcleq_f64(dist2_1, v1));
    }
    uint64x2_t vtot = vaddq_u64(vinside0, vinside1);
    return vgetq_lane_u64(vtot, 0) + vgetq_lane_u64(vtot, 1);
#else
    return bench_monte_carlo_pi_idiomatic();
#endif
}

int main(void) {
    lu_init();
    blur_init();
    prefix_hist_init();

    bench_run("lu_solve", "idiomatic", bench_lu_solve_idiomatic, 15000000ULL, 15);
    bench_run("lu_solve", "optimized", bench_lu_solve_optimized, 15000000ULL, 15);
    bench_run("conv2d_blur", "idiomatic", bench_conv2d_blur_idiomatic, 15000000ULL, 15);
    bench_run("conv2d_blur", "optimized", bench_conv2d_blur_optimized, 15000000ULL, 15);
    bench_run("prefix_hist", "idiomatic", bench_prefix_hist_idiomatic, 15000000ULL, 15);
    bench_run("prefix_hist", "optimized", bench_prefix_hist_optimized, 15000000ULL, 15);
    bench_run("monte_carlo_pi", "idiomatic", bench_monte_carlo_pi_idiomatic, 15000000ULL, 15);
    bench_run("monte_carlo_pi", "optimized", bench_monte_carlo_pi_optimized, 15000000ULL, 15);
    return 0;
}

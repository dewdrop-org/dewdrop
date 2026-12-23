#include "bench_common.h"
#ifdef __x86_64__
#include <immintrin.h>
#elif defined(__aarch64__) && defined(__ARM_NEON)
#include <arm_neon.h>
#endif

// Suite 14: Halide Image Pipelines & 2D Stencils
// 1. bilateral_grid (256x256 u8 -> 34x34x17 3D grid: f64 generic blur vs u32 branchless AVX2 blur + fused fixed-point slice)
// 2. camera_pipe    (384x384 Bayer raw -> 370x370 sharpened RGB: full-frame multi-stage vs L1 rolling-row fused pipeline)
// 3. nl_means       (96x96 dyadic f64, 7x7 search x 7x7 patch: O(R) clamped vs padded L1 sliding-window + AVX2 weight)
// 4. jacobi_2d      (256x256 f64 x 30 steps: full-grid ping-pong vs 2-step L1 wavefront fusion + AVX2 4-wide stencil)

// ============================================================================
// 1. Bilateral Grid (256x256 image, cell=8, levels=16, depth=17, width=34)
// ============================================================================
#define BG_N 256
#define BG_CELL 8
#define BG_LEVELS 16
#define BG_DEPTH 17
#define BG_W (BG_N / BG_CELL + 2)
#define BG_CELLS (BG_W * BG_W * BG_DEPTH)

static uint8_t g_bg_image[BG_N * BG_N];
static uint32_t g_bg_s0[BG_CELLS + 8];
static uint32_t g_bg_s1[BG_CELLS + 8];
static uint32_t g_bg_c0[BG_CELLS + 8];
static uint32_t g_bg_c1[BG_CELLS + 8];

static void bg_init(void) {
    uint64_t seed = 42ULL;
    for (int y = 0; y < BG_N; y++) {
        for (int x = 0; x < BG_N; x++) {
            int square = ((x / 32 + y / 32) % 2) * 128;
            int noise = (int)(splitmix64_next(&seed) >> 59);
            int value = (x + y) * 96 / BG_N + square + noise - 16;
            if (value < 0) value = 0;
            if (value > 255) value = 255;
            g_bg_image[y * BG_N + x] = (uint8_t)value;
        }
    }
}

static void bg_blur_idi(const double *from, double *to, int cells, int stride, int extent) {
    static const double weights[5] = {1.0, 4.0, 6.0, 4.0, 1.0};
    for (int i = 0; i < cells; i++) {
        int at = (i / stride) % extent;
        double sum = 0.0;
        for (int k = -2; k <= 2; k++) {
            if (at + k >= 0 && at + k < extent) {
                sum += weights[k + 2] * from[i + k * stride];
            }
        }
        to[i] = sum;
    }
}

static void bg_blur_grid_idi(double *grid, double *blurred) {
    bg_blur_idi(grid, blurred, BG_CELLS, 1, BG_DEPTH);
    bg_blur_idi(blurred, grid, BG_CELLS, BG_DEPTH, BG_W);
    bg_blur_idi(grid, blurred, BG_CELLS, BG_DEPTH * BG_W, BG_W);
}

static inline double bg_lerp(double a, double b, double t) {
    return a + (b - a) * t;
}

static double bg_sample_idi(const double *grid, int x, int y, int k) {
    int i = ((y / BG_CELL) * BG_W + x / BG_CELL) * BG_DEPTH + k / BG_LEVELS;
    int across = BG_DEPTH;
    int down = BG_W * BG_DEPTH;
    double tx = (double)(x % BG_CELL) / (double)BG_CELL;
    double ty = (double)(y % BG_CELL) / (double)BG_CELL;
    double tz = (double)(k % BG_LEVELS) / (double)BG_LEVELS;
    double low = bg_lerp(
        bg_lerp(grid[i], grid[i + across], tx),
        bg_lerp(grid[i + down], grid[i + down + across], tx),
        ty
    );
    i++;
    double high = bg_lerp(
        bg_lerp(grid[i], grid[i + across], tx),
        bg_lerp(grid[i + down], grid[i + down + across], tx),
        ty
    );
    return bg_lerp(low, high, tz);
}

static uint64_t bench_bilateral_grid_idiomatic(void) {
    double *sums = (double *)calloc((size_t)BG_CELLS, sizeof(double));
    double *counts = (double *)calloc((size_t)BG_CELLS, sizeof(double));
    double *blurred_sums = (double *)malloc((size_t)BG_CELLS * sizeof(double));
    double *blurred_counts = (double *)malloc((size_t)BG_CELLS * sizeof(double));

    for (int y = 0; y < BG_N; y++) {
        for (int x = 0; x < BG_N; x++) {
            int k = (int)g_bg_image[y * BG_N + x];
            int i = (((y + BG_CELL / 2) / BG_CELL) * BG_W + (x + BG_CELL / 2) / BG_CELL) * BG_DEPTH
                  + (k + BG_LEVELS / 2) / BG_LEVELS;
            sums[i] += (double)k;
            counts[i] += 1.0;
        }
    }

    bg_blur_grid_idi(sums, blurred_sums);
    bg_blur_grid_idi(counts, blurred_counts);

    uint64_t total = 0;
    uint64_t change = 0;
    for (int y = 0; y < BG_N; y++) {
        for (int x = 0; x < BG_N; x++) {
            int k = (int)g_bg_image[y * BG_N + x];
            double smoothed = bg_sample_idi(blurred_sums, x, y, k) / bg_sample_idi(blurred_counts, x, y, k);
            int rounded = (int)(smoothed + 0.5);
            total += (uint64_t)rounded;
            int diff = rounded - k;
            change += (uint64_t)(diff < 0 ? -diff : diff);
        }
    }

    free(sums);
    free(counts);
    free(blurred_sums);
    free(blurred_counts);
    return (total << 32) ^ change;
}

static void bg_blur_u32_opt(uint32_t *restrict grid, uint32_t *restrict tmp) {
    // Pass 1: Z axis (stride 1, extent 17)
    const int n_xy = BG_W * BG_W;
    for (int xy = 0; xy < n_xy; xy++) {
        const uint32_t *restrict s = grid + xy * BG_DEPTH;
        uint32_t *restrict d = tmp + xy * BG_DEPTH;
        d[0] = 6u * s[0] + 4u * s[1] + s[2];
        d[1] = 4u * s[0] + 6u * s[1] + 4u * s[2] + s[3];
        for (int z = 2; z < BG_DEPTH - 2; z++) {
            d[z] = s[z - 2] + 4u * (s[z - 1] + s[z + 1]) + 6u * s[z] + s[z + 2];
        }
        d[BG_DEPTH - 2] = s[BG_DEPTH - 4] + 4u * s[BG_DEPTH - 3] + 6u * s[BG_DEPTH - 2] + 4u * s[BG_DEPTH - 1];
        d[BG_DEPTH - 1] = s[BG_DEPTH - 3] + 4u * s[BG_DEPTH - 2] + 6u * s[BG_DEPTH - 1];
    }

    // Pass 2: X axis (stride 17, extent BG_W)
    const int row_stride = BG_W * BG_DEPTH;
    for (int gy = 0; gy < BG_W; gy++) {
        const uint32_t *restrict sr = tmp + gy * row_stride;
        uint32_t *restrict dr = grid + gy * row_stride;
        for (int z = 0; z < BG_DEPTH; z++) {
            dr[z] = 6u * sr[z] + 4u * sr[BG_DEPTH + z] + sr[2 * BG_DEPTH + z];
            dr[BG_DEPTH + z] = 4u * sr[z] + 6u * sr[BG_DEPTH + z] + 4u * sr[2 * BG_DEPTH + z] + sr[3 * BG_DEPTH + z];
        }
        for (int gx = 2; gx < BG_W - 2; gx++) {
            const uint32_t *restrict p = sr + gx * BG_DEPTH;
            uint32_t *restrict q = dr + gx * BG_DEPTH;
            int z = 0;
#ifdef __x86_64__
            for (; z + 8 <= BG_DEPTH; z += 8) {
                __m256i m2 = _mm256_loadu_si256((const __m256i *)(p - 2 * BG_DEPTH + z));
                __m256i m1 = _mm256_loadu_si256((const __m256i *)(p - BG_DEPTH + z));
                __m256i c0 = _mm256_loadu_si256((const __m256i *)(p + z));
                __m256i p1 = _mm256_loadu_si256((const __m256i *)(p + BG_DEPTH + z));
                __m256i p2 = _mm256_loadu_si256((const __m256i *)(p + 2 * BG_DEPTH + z));
                __m256i s1 = _mm256_add_epi32(m2, p2);
                __m256i s4 = _mm256_slli_epi32(_mm256_add_epi32(m1, p1), 2);
                __m256i s6 = _mm256_add_epi32(_mm256_slli_epi32(c0, 2), _mm256_slli_epi32(c0, 1));
                _mm256_storeu_si256((__m256i *)(q + z), _mm256_add_epi32(_mm256_add_epi32(s1, s4), s6));
            }
#elif defined(__aarch64__) && defined(__ARM_NEON)
            for (; z + 4 <= BG_DEPTH; z += 4) {
                uint32x4_t m2 = vld1q_u32(p - 2 * BG_DEPTH + z);
                uint32x4_t m1 = vld1q_u32(p - BG_DEPTH + z);
                uint32x4_t c0 = vld1q_u32(p + z);
                uint32x4_t p1 = vld1q_u32(p + BG_DEPTH + z);
                uint32x4_t p2 = vld1q_u32(p + 2 * BG_DEPTH + z);
                uint32x4_t s1 = vaddq_u32(m2, p2);
                uint32x4_t s4 = vshlq_n_u32(vaddq_u32(vaddq_u32(m1, p1), c0), 2);
                uint32x4_t s2 = vshlq_n_u32(c0, 1);
                vst1q_u32(q + z, vaddq_u32(vaddq_u32(s1, s4), s2));
            }
#endif
            for (; z < BG_DEPTH; z++) {
                q[z] = p[z - 2 * BG_DEPTH] + 4u * (p[z - BG_DEPTH] + p[z + BG_DEPTH])
                     + 6u * p[z] + p[z + 2 * BG_DEPTH];
            }
        }
        int base_e = (BG_W - 2) * BG_DEPTH;
        for (int z = 0; z < BG_DEPTH; z++) {
            dr[base_e + z] = sr[base_e - 2 * BG_DEPTH + z] + 4u * sr[base_e - BG_DEPTH + z]
                           + 6u * sr[base_e + z] + 4u * sr[base_e + BG_DEPTH + z];
            dr[base_e + BG_DEPTH + z] = sr[base_e - BG_DEPTH + z] + 4u * sr[base_e + z]
                                      + 6u * sr[base_e + BG_DEPTH + z];
        }
    }

    // Pass 3: Y axis (stride BG_W * BG_DEPTH, extent BG_W)
    for (int i = 0; i < row_stride; i++) {
        tmp[i] = 6u * grid[i] + 4u * grid[row_stride + i] + grid[2 * row_stride + i];
        tmp[row_stride + i] = 4u * grid[i] + 6u * grid[row_stride + i]
                            + 4u * grid[2 * row_stride + i] + grid[3 * row_stride + i];
    }
    for (int gy = 2; gy < BG_W - 2; gy++) {
        const uint32_t *restrict p = grid + gy * row_stride;
        uint32_t *restrict q = tmp + gy * row_stride;
        int i = 0;
#ifdef __x86_64__
        for (; i + 8 <= row_stride; i += 8) {
            __m256i m2 = _mm256_loadu_si256((const __m256i *)(p - 2 * row_stride + i));
            __m256i m1 = _mm256_loadu_si256((const __m256i *)(p - row_stride + i));
            __m256i c0 = _mm256_loadu_si256((const __m256i *)(p + i));
            __m256i p1 = _mm256_loadu_si256((const __m256i *)(p + row_stride + i));
            __m256i p2 = _mm256_loadu_si256((const __m256i *)(p + 2 * row_stride + i));
            __m256i s1 = _mm256_add_epi32(m2, p2);
            __m256i s4 = _mm256_slli_epi32(_mm256_add_epi32(m1, p1), 2);
            __m256i s6 = _mm256_add_epi32(_mm256_slli_epi32(c0, 2), _mm256_slli_epi32(c0, 1));
            _mm256_storeu_si256((__m256i *)(q + i), _mm256_add_epi32(_mm256_add_epi32(s1, s4), s6));
        }
#elif defined(__aarch64__) && defined(__ARM_NEON)
        for (; i + 8 <= row_stride; i += 8) {
            uint32x4_t m2a = vld1q_u32(p - 2 * row_stride + i);
            uint32x4_t m1a = vld1q_u32(p - row_stride + i);
            uint32x4_t c0a = vld1q_u32(p + i);
            uint32x4_t p1a = vld1q_u32(p + row_stride + i);
            uint32x4_t p2a = vld1q_u32(p + 2 * row_stride + i);
            uint32x4_t s1a = vaddq_u32(m2a, p2a);
            uint32x4_t s4a = vshlq_n_u32(vaddq_u32(vaddq_u32(m1a, p1a), c0a), 2);
            uint32x4_t s2a = vshlq_n_u32(c0a, 1);
            vst1q_u32(q + i, vaddq_u32(vaddq_u32(s1a, s4a), s2a));

            uint32x4_t m2b = vld1q_u32(p - 2 * row_stride + i + 4);
            uint32x4_t m1b = vld1q_u32(p - row_stride + i + 4);
            uint32x4_t c0b = vld1q_u32(p + i + 4);
            uint32x4_t p1b = vld1q_u32(p + row_stride + i + 4);
            uint32x4_t p2b = vld1q_u32(p + 2 * row_stride + i + 4);
            uint32x4_t s1b = vaddq_u32(m2b, p2b);
            uint32x4_t s4b = vshlq_n_u32(vaddq_u32(vaddq_u32(m1b, p1b), c0b), 2);
            uint32x4_t s2b = vshlq_n_u32(c0b, 1);
            vst1q_u32(q + i + 4, vaddq_u32(vaddq_u32(s1b, s4b), s2b));
        }
        for (; i + 4 <= row_stride; i += 4) {
            uint32x4_t m2 = vld1q_u32(p - 2 * row_stride + i);
            uint32x4_t m1 = vld1q_u32(p - row_stride + i);
            uint32x4_t c0 = vld1q_u32(p + i);
            uint32x4_t p1 = vld1q_u32(p + row_stride + i);
            uint32x4_t p2 = vld1q_u32(p + 2 * row_stride + i);
            uint32x4_t s1 = vaddq_u32(m2, p2);
            uint32x4_t s4 = vshlq_n_u32(vaddq_u32(vaddq_u32(m1, p1), c0), 2);
            uint32x4_t s2 = vshlq_n_u32(c0, 1);
            vst1q_u32(q + i, vaddq_u32(vaddq_u32(s1, s4), s2));
        }
#endif
        for (; i < row_stride; i++) {
            q[i] = p[i - 2 * row_stride] + 4u * (p[i - row_stride] + p[i + row_stride])
                 + 6u * p[i] + p[i + 2 * row_stride];
        }
    }
    int base_y = (BG_W - 2) * row_stride;
    for (int i = 0; i < row_stride; i++) {
        tmp[base_y + i] = grid[base_y - 2 * row_stride + i] + 4u * grid[base_y - row_stride + i]
                        + 6u * grid[base_y + i] + 4u * grid[base_y + row_stride + i];
        tmp[base_y + row_stride + i] = grid[base_y - row_stride + i] + 4u * grid[base_y + i]
                                     + 6u * grid[base_y + row_stride + i];
    }
}

static uint64_t bench_bilateral_grid_optimized(void) {
    uint32_t *restrict sums = g_bg_s0;
    uint32_t *restrict counts = g_bg_c0;
    uint32_t *restrict bs = g_bg_s1;
    uint32_t *restrict bc = g_bg_c1;
    const uint8_t *restrict img = g_bg_image;

    memset(sums, 0, (size_t)BG_CELLS * sizeof(uint32_t));
    memset(counts, 0, (size_t)BG_CELLS * sizeof(uint32_t));

    for (int y = 0; y < BG_N; y++) {
        int gy_base = ((y + 4) >> 3) * BG_W;
        const uint8_t *restrict row = img + y * BG_N;
        for (int x = 0; x < BG_N; x++) {
            uint32_t k = (uint32_t)row[x];
            int idx = (gy_base + ((x + 4) >> 3)) * BG_DEPTH + (int)((k + 8u) >> 4);
            sums[idx] += k;
            counts[idx] += 1u;
        }
    }

    bg_blur_u32_opt(sums, bs);
    bg_blur_u32_opt(counts, bc);

    const int across = BG_DEPTH;
    const int down = BG_W * BG_DEPTH;
    uint64_t total = 0;
    uint64_t change = 0;

    for (int y = 0; y < BG_N; y++) {
        int gy_base = (y >> 3) * BG_W;
        uint64_t fy = (uint64_t)(y & 7);
        uint64_t iy = 8ULL - fy;
        const uint8_t *restrict row = img + y * BG_N;
        for (int x = 0; x < BG_N; x++) {
            int k = (int)row[x];
            uint64_t fx = (uint64_t)(x & 7);
            uint64_t ix = 8ULL - fx;
            uint64_t fz = (uint64_t)(k & 15);
            uint64_t iz = 16ULL - fz;
            int idx = (gy_base + (x >> 3)) * BG_DEPTH + (k >> 4);

            uint64_t s_low = ((uint64_t)bs[idx] * ix + (uint64_t)bs[idx + across] * fx) * iy
                           + ((uint64_t)bs[idx + down] * ix + (uint64_t)bs[idx + down + across] * fx) * fy;
            uint64_t s_hi  = ((uint64_t)bs[idx + 1] * ix + (uint64_t)bs[idx + 1 + across] * fx) * iy
                           + ((uint64_t)bs[idx + 1 + down] * ix + (uint64_t)bs[idx + 1 + down + across] * fx) * fy;
            uint64_t s_val = s_low * iz + s_hi * fz;

            uint64_t c_low = ((uint64_t)bc[idx] * ix + (uint64_t)bc[idx + across] * fx) * iy
                           + ((uint64_t)bc[idx + down] * ix + (uint64_t)bc[idx + down + across] * fx) * fy;
            uint64_t c_hi  = ((uint64_t)bc[idx + 1] * ix + (uint64_t)bc[idx + 1 + across] * fx) * iy
                           + ((uint64_t)bc[idx + 1 + down] * ix + (uint64_t)bc[idx + 1 + down + across] * fx) * fy;
            uint64_t c_val = c_low * iz + c_hi * fz;

            double smoothed = (double)(int64_t)s_val / (double)(int64_t)c_val;
            int rounded = (int)(smoothed + 0.5);
            total += (uint64_t)rounded;
            int diff = rounded - k;
            change += (uint64_t)(diff < 0 ? -diff : diff);
        }
    }
    return (total << 32) ^ change;
}

// ============================================================================
// 2. Camera Pipe (384x384 Bayer raw -> 370x370 sharpened RGB)
// ============================================================================
#define CP_N 384
#define CP_P ((CP_N - 4) / 2)
#define CP_M (CP_N - 12)

static const int g_cp_matrix[3][4] = {
    {548, -103, 7, -10220},
    {-96, 373, 61, -7254},
    {-30, -260, 882, -5562},
};

static uint16_t g_cp_raw[CP_N * CP_N];
static uint8_t g_cp_curve[1024];

// L1 rolling-row ring buffers for optimized fused camera_pipe
static uint16_t g_cp_gr[4][CP_P];
static uint16_t g_cp_rr[4][CP_P];
static uint16_t g_cp_bb[4][CP_P];
static uint16_t g_cp_gb[4][CP_P];
static uint16_t g_cp_g_r[4][CP_P];
static uint16_t g_cp_g_b[4][CP_P];
static uint8_t g_cp_rgb[4][CP_M * 3];
static uint8_t g_cp_vblur[CP_M * 3];

static inline int cp_max(int a, int b) { return a > b ? a : b; }
static inline int cp_min(int a, int b) { return a < b ? a : b; }
static inline int cp_abs(int a) { return a < 0 ? -a : a; }
static inline int cp_avg(int a, int b) { return (a + b + 1) >> 1; }

static void cp_init(void) {
    uint64_t state = 0ULL;
    for (int y = 0; y < CP_N; y++) {
        for (int x = 0; x < CP_N; x++) {
            int base;
            if ((x & 1) == (y & 1)) base = 32 + (768 * y) / CP_N;
            else if ((y & 1) == 0) base = 32 + (768 * x) / CP_N;
            else base = 32 + (384 * (x + y)) / CP_N;
            if (((x / 32 + y / 32) & 1) == 1) base += 160;
            uint64_t r = splitmix64_next(&state);
            g_cp_raw[y * CP_N + x] = (r >> 54) == 0ULL ? (uint16_t)1023 : (uint16_t)(base + (int)(r & 63ULL));
        }
    }

    double b = 2.0 - sqrt(2.0);
    double a = 2.0 - 2.0 * b;
    for (int v = 0; v < 1024; v++) {
        if (v <= 25) {
            g_cp_curve[v] = 0;
            continue;
        }
        double g = sqrt((double)(v - 25) / 998.0);
        double z;
        if (g > 0.5) {
            double h = 1.0 - g;
            z = 1.0 - (a * h * h + b * h);
        } else {
            z = a * g * g + b * g;
        }
        g_cp_curve[v] = (uint8_t)(z * 255.0 + 0.5);
    }
}

static inline uint16_t cp_suppressed(const uint16_t *raw, int x, int y) {
    int i = y * CP_N + x;
    int brightest = cp_max(cp_max((int)raw[i - 2], (int)raw[i + 2]),
                           cp_max((int)raw[i - 2 * CP_N], (int)raw[i + 2 * CP_N]));
    return (uint16_t)cp_min((int)raw[i], brightest);
}

static inline uint16_t cp_green(int along, int along_next, int across, int across_next) {
    if (cp_abs(across - across_next) < cp_abs(along - along_next)) {
        return (uint16_t)cp_avg(across, across_next);
    }
    return (uint16_t)cp_avg(along, along_next);
}

static inline void cp_put(uint8_t *out, int r, int g, int b) {
    int v0 = (g_cp_matrix[0][3] + g_cp_matrix[0][0] * r + g_cp_matrix[0][1] * g + g_cp_matrix[0][2] * b) >> 8;
    int v1 = (g_cp_matrix[1][3] + g_cp_matrix[1][0] * r + g_cp_matrix[1][1] * g + g_cp_matrix[1][2] * b) >> 8;
    int v2 = (g_cp_matrix[2][3] + g_cp_matrix[2][0] * r + g_cp_matrix[2][1] * g + g_cp_matrix[2][2] * b) >> 8;
    out[0] = g_cp_curve[cp_min(cp_max(v0, 0), 1023)];
    out[1] = g_cp_curve[cp_min(cp_max(v1, 0), 1023)];
    out[2] = g_cp_curve[cp_min(cp_max(v2, 0), 1023)];
}

static uint64_t bench_camera_pipe_idiomatic(void) {
    size_t plane_sz = (size_t)CP_P * (size_t)CP_P * sizeof(uint16_t);
    uint16_t *gr = (uint16_t *)malloc(plane_sz);
    uint16_t *rr = (uint16_t *)malloc(plane_sz);
    uint16_t *bb = (uint16_t *)malloc(plane_sz);
    uint16_t *gb = (uint16_t *)malloc(plane_sz);

    for (int y = 0; y < CP_P; y++) {
        for (int x = 0; x < CP_P; x++) {
            int i = y * CP_P + x;
            int rx = 2 * x + 2;
            int ry = 2 * y + 2;
            gr[i] = cp_suppressed(g_cp_raw, rx, ry);
            rr[i] = cp_suppressed(g_cp_raw, rx + 1, ry);
            bb[i] = cp_suppressed(g_cp_raw, rx, ry + 1);
            gb[i] = cp_suppressed(g_cp_raw, rx + 1, ry + 1);
        }
    }

    uint16_t *g_r = (uint16_t *)calloc((size_t)CP_P * (size_t)CP_P, sizeof(uint16_t));
    uint16_t *g_b = (uint16_t *)calloc((size_t)CP_P * (size_t)CP_P, sizeof(uint16_t));
    for (int y = 1; y < CP_P - 1; y++) {
        for (int x = 1; x < CP_P - 1; x++) {
            int i = y * CP_P + x;
            g_r[i] = cp_green((int)gb[i - CP_P], (int)gb[i], (int)gr[i + 1], (int)gr[i]);
            g_b[i] = cp_green((int)gr[i + CP_P], (int)gr[i], (int)gb[i - 1], (int)gb[i]);
        }
    }

    uint8_t *image = (uint8_t *)malloc((size_t)CP_M * (size_t)CP_M * 3);
    for (int y = 2; y < CP_P - 2; y++) {
        for (int x = 2; x < CP_P - 2; x++) {
            int i = y * CP_P + x;
            int r_gr = (int)gr[i] - cp_avg((int)g_r[i], (int)g_r[i - 1]) + cp_avg((int)rr[i - 1], (int)rr[i]);
            int b_gr = (int)gr[i] - cp_avg((int)g_b[i], (int)g_b[i - CP_P]) + cp_avg((int)bb[i], (int)bb[i - CP_P]);
            int r_gb = (int)gb[i] - cp_avg((int)g_r[i], (int)g_r[i + CP_P]) + cp_avg((int)rr[i], (int)rr[i + CP_P]);
            int b_gb = (int)gb[i] - cp_avg((int)g_b[i], (int)g_b[i + 1]) + cp_avg((int)bb[i], (int)bb[i + 1]);

            int down_left = i + CP_P - 1;
            int r_b = (int)g_b[i] - cp_avg((int)g_r[i], (int)g_r[down_left]) + cp_avg((int)rr[i], (int)rr[down_left]);
            if (cp_abs((int)rr[i] - (int)rr[down_left]) >= cp_abs((int)rr[i - 1] - (int)rr[i + CP_P])) {
                r_b = (int)g_b[i] - cp_avg((int)g_r[i - 1], (int)g_r[i + CP_P]) + cp_avg((int)rr[i - 1], (int)rr[i + CP_P]);
            }
            int up_right = i - CP_P + 1;
            int b_r = (int)g_r[i] - cp_avg((int)g_b[i], (int)g_b[up_right]) + cp_avg((int)bb[i], (int)bb[up_right]);
            if (cp_abs((int)bb[i] - (int)bb[up_right]) >= cp_abs((int)bb[i + 1] - (int)bb[i - CP_P])) {
                b_r = (int)g_r[i] - cp_avg((int)g_b[i + 1], (int)g_b[i - CP_P]) + cp_avg((int)bb[i + 1], (int)bb[i - CP_P]);
            }

            uint8_t *out = image + ((size_t)(2 * y - 4) * (size_t)CP_M + (size_t)(2 * x - 4)) * 3;
            cp_put(out, r_gr, (int)gr[i], b_gr);
            cp_put(out + 3, (int)rr[i], (int)g_r[i], b_r);
            cp_put(out + 3 * CP_M, r_b, (int)g_b[i], (int)bb[i]);
            cp_put(out + 3 * CP_M + 3, r_gb, (int)gb[i], b_gb);
        }
    }

    uint64_t s0 = 0, s1 = 0, s2 = 0;
    uint64_t hash = 0xcbf29ce484222325ULL;
    for (int y = 1; y < CP_M - 1; y++) {
        for (int x = 1; x < CP_M - 1; x++) {
            for (int c = 0; c < 3; c++) {
                const uint8_t *at = image + ((size_t)y * (size_t)CP_M + (size_t)x) * 3 + c;
                int b0 = cp_avg(cp_avg((int)at[3 * (-1 - CP_M)], (int)at[3 * (-1 + CP_M)]), (int)at[-3]);
                int b1 = cp_avg(cp_avg((int)at[3 * (-CP_M)],     (int)at[3 * (CP_M)]),      (int)at[0]);
                int b2 = cp_avg(cp_avg((int)at[3 * (1 - CP_M)],  (int)at[3 * (1 + CP_M)]),  (int)at[3]);
                int unsharp = cp_avg(cp_avg(b0, b2), b1);
                int v = cp_min(cp_max(2 * (int)at[0] - unsharp, 0), 255);
                if (c == 0) s0 += (uint64_t)v;
                else if (c == 1) s1 += (uint64_t)v;
                else s2 += (uint64_t)v;
                hash = (hash ^ (uint64_t)v) * 0x100000001b3ULL;
            }
        }
    }

    free(gr);
    free(rr);
    free(bb);
    free(gb);
    free(g_r);
    free(g_b);
    free(image);
    return hash ^ (s0 + (s1 << 16) + (s2 << 32));
}

static inline void cp_stage1_row(int py) {
    int slot = py & 3;
    uint16_t *restrict gr = g_cp_gr[slot];
    uint16_t *restrict rr = g_cp_rr[slot];
    uint16_t *restrict bb = g_cp_bb[slot];
    uint16_t *restrict gb = g_cp_gb[slot];
    const uint16_t *restrict r0 = g_cp_raw + (2 * py + 2) * CP_N;
    const uint16_t *restrict r1 = r0 + CP_N;
    for (int x = 0; x < CP_P; x++) {
        int rx = 2 * x + 2;
        int br0 = cp_max(cp_max((int)r0[rx - 2], (int)r0[rx + 2]),
                         cp_max((int)r0[rx - 2 * CP_N], (int)r0[rx + 2 * CP_N]));
        gr[x] = (uint16_t)cp_min((int)r0[rx], br0);
        int rx1 = rx + 1;
        int br1 = cp_max(cp_max((int)r0[rx1 - 2], (int)r0[rx1 + 2]),
                         cp_max((int)r0[rx1 - 2 * CP_N], (int)r0[rx1 + 2 * CP_N]));
        rr[x] = (uint16_t)cp_min((int)r0[rx1], br1);
        int bb0 = cp_max(cp_max((int)r1[rx - 2], (int)r1[rx + 2]),
                         cp_max((int)r1[rx - 2 * CP_N], (int)r1[rx + 2 * CP_N]));
        bb[x] = (uint16_t)cp_min((int)r1[rx], bb0);
        int bg1 = cp_max(cp_max((int)r1[rx1 - 2], (int)r1[rx1 + 2]),
                         cp_max((int)r1[rx1 - 2 * CP_N], (int)r1[rx1 + 2 * CP_N]));
        gb[x] = (uint16_t)cp_min((int)r1[rx1], bg1);
    }
}

static inline void cp_stage2_row(int py) {
    int sm = (py - 1) & 3;
    int s0 = py & 3;
    int sp = (py + 1) & 3;
    const uint16_t *restrict gb_m = g_cp_gb[sm];
    const uint16_t *restrict gb_0 = g_cp_gb[s0];
    const uint16_t *restrict gr_0 = g_cp_gr[s0];
    const uint16_t *restrict gr_p = g_cp_gr[sp];
    uint16_t *restrict g_r = g_cp_g_r[s0];
    uint16_t *restrict g_b = g_cp_g_b[s0];
    for (int x = 1; x < CP_P - 1; x++) {
        g_r[x] = cp_green((int)gb_m[x], (int)gb_0[x], (int)gr_0[x + 1], (int)gr_0[x]);
        g_b[x] = cp_green((int)gr_p[x], (int)gr_0[x], (int)gb_0[x - 1], (int)gb_0[x]);
    }
}

static inline void cp_sharpen_row(
    const uint8_t *restrict prev,
    const uint8_t *restrict cur,
    const uint8_t *restrict next,
    uint64_t *s0, uint64_t *s1, uint64_t *s2, uint64_t *hash
) {
    uint8_t *restrict vb = g_cp_vblur;
    const int len = CP_M * 3;
    for (int k = 0; k < len; k++) {
        vb[k] = (uint8_t)cp_avg(cp_avg((int)prev[k], (int)next[k]), (int)cur[k]);
    }
    uint64_t h = *hash;
    uint64_t c0 = *s0, c1 = *s1, c2 = *s2;
    for (int x = 1; x < CP_M - 1; x++) {
        int o = x * 3;
        int u0 = cp_avg(cp_avg((int)vb[o - 3], (int)vb[o + 3]), (int)vb[o]);
        int v0 = cp_min(cp_max(2 * (int)cur[o] - u0, 0), 255);
        int u1 = cp_avg(cp_avg((int)vb[o - 2], (int)vb[o + 4]), (int)vb[o + 1]);
        int v1 = cp_min(cp_max(2 * (int)cur[o + 1] - u1, 0), 255);
        int u2 = cp_avg(cp_avg((int)vb[o - 1], (int)vb[o + 5]), (int)vb[o + 2]);
        int v2 = cp_min(cp_max(2 * (int)cur[o + 2] - u2, 0), 255);
        c0 += (uint64_t)v0;
        c1 += (uint64_t)v1;
        c2 += (uint64_t)v2;
        h = (h ^ (uint64_t)v0) * 0x100000001b3ULL;
        h = (h ^ (uint64_t)v1) * 0x100000001b3ULL;
        h = (h ^ (uint64_t)v2) * 0x100000001b3ULL;
    }
    *s0 = c0; *s1 = c1; *s2 = c2; *hash = h;
}

static uint64_t bench_camera_pipe_optimized(void) {
    // Prime stages 1 and 2
    cp_stage1_row(0);
    cp_stage1_row(1);
    cp_stage1_row(2);
    cp_stage1_row(3);
    cp_stage2_row(1);
    cp_stage2_row(2);

    uint64_t s0 = 0, s1 = 0, s2 = 0;
    uint64_t hash = 0xcbf29ce484222325ULL;

    for (int y = 2; y < CP_P - 2; y++) {
        cp_stage1_row(y + 2);
        cp_stage2_row(y + 1);

        int sm = (y - 1) & 3;
        int sc = y & 3;
        int sp = (y + 1) & 3;

        const uint16_t *restrict gr_c = g_cp_gr[sc];
        const uint16_t *restrict rr_c = g_cp_rr[sc];
        const uint16_t *restrict rr_p = g_cp_rr[sp];
        const uint16_t *restrict bb_m = g_cp_bb[sm];
        const uint16_t *restrict bb_c = g_cp_bb[sc];
        const uint16_t *restrict gb_c = g_cp_gb[sc];
        const uint16_t *restrict g_r_c = g_cp_g_r[sc];
        const uint16_t *restrict g_r_p = g_cp_g_r[sp];
        const uint16_t *restrict g_b_m = g_cp_g_b[sm];
        const uint16_t *restrict g_b_c = g_cp_g_b[sc];

        int ry0 = 2 * y - 4;
        int ry1 = ry0 + 1;
        uint8_t *restrict out0 = g_cp_rgb[ry0 & 3];
        uint8_t *restrict out1 = g_cp_rgb[ry1 & 3];

        for (int x = 2; x < CP_P - 2; x++) {
            int grv = (int)gr_c[x];
            int rrv = (int)rr_c[x];
            int bbv = (int)bb_c[x];
            int gbv = (int)gb_c[x];
            int gr_v = (int)g_r_c[x];
            int gb_v = (int)g_b_c[x];

            int r_gr = grv - cp_avg(gr_v, (int)g_r_c[x - 1]) + cp_avg((int)rr_c[x - 1], rrv);
            int b_gr = grv - cp_avg(gb_v, (int)g_b_m[x])     + cp_avg(bbv, (int)bb_m[x]);
            int r_gb = gbv - cp_avg(gr_v, (int)g_r_p[x])     + cp_avg(rrv, (int)rr_p[x]);
            int b_gb = gbv - cp_avg(gb_v, (int)g_b_c[x + 1]) + cp_avg(bbv, (int)bb_c[x + 1]);

            int r_b;
            if (cp_abs(rrv - (int)rr_p[x - 1]) < cp_abs((int)rr_c[x - 1] - (int)rr_p[x])) {
                r_b = gb_v - cp_avg(gr_v, (int)g_r_p[x - 1]) + cp_avg(rrv, (int)rr_p[x - 1]);
            } else {
                r_b = gb_v - cp_avg((int)g_r_c[x - 1], (int)g_r_p[x]) + cp_avg((int)rr_c[x - 1], (int)rr_p[x]);
            }

            int b_r;
            if (cp_abs(bbv - (int)bb_m[x + 1]) < cp_abs((int)bb_c[x + 1] - (int)bb_m[x])) {
                b_r = gr_v - cp_avg(gb_v, (int)g_b_m[x + 1]) + cp_avg(bbv, (int)bb_m[x + 1]);
            } else {
                b_r = gr_v - cp_avg((int)g_b_c[x + 1], (int)g_b_m[x]) + cp_avg((int)bb_c[x + 1], (int)bb_m[x]);
            }

            int ox = (2 * x - 4) * 3;
            cp_put(out0 + ox,     r_gr, grv,  b_gr);
            cp_put(out0 + ox + 3, rrv,  gr_v, b_r);
            cp_put(out1 + ox,     r_b,  gb_v, bbv);
            cp_put(out1 + ox + 3, r_gb, gbv,  b_gb);
        }

        if (ry0 >= 2) {
            cp_sharpen_row(g_cp_rgb[(ry0 - 2) & 3], g_cp_rgb[(ry0 - 1) & 3], out0, &s0, &s1, &s2, &hash);
        }
        if (ry1 >= 2) {
            cp_sharpen_row(g_cp_rgb[(ry1 - 2) & 3], g_cp_rgb[(ry1 - 1) & 3], out1, &s0, &s1, &s2, &hash);
        }
    }

    return hash ^ (s0 + (s1 << 16) + (s2 << 32));
}

// ============================================================================
// 3. Non-Local Means Denoiser (96x96 dyadic f64, radius=3 -> 7x7 search x 7x7 patch)
// ============================================================================
#define NL_N 96
#define NL_RADIUS 3
#define NL_SIDE 7
#define NL_P (NL_N + 2 * NL_RADIUS)
#define NL_PAD (NL_N + 4 * NL_RADIUS)

static double g_nl_image[NL_N * NL_N];
static double g_nl_padded[NL_PAD * NL_PAD];
static double g_nl_sums[NL_N * NL_N];
static double g_nl_weights[NL_N * NL_N];
static double g_nl_diff_ring[8][NL_P + 8];
static double g_nl_col_sum[NL_P + 8];
static double g_nl_pref[NL_P + 8];

static inline int nl_clamp(int i, int n) {
    return i < 0 ? 0 : (i >= n ? n - 1 : i);
}

static inline double nl_pixel(const double *img, int x, int y) {
    return img[nl_clamp(y, NL_N) * NL_N + nl_clamp(x, NL_N)];
}

static inline double nl_weight(double dist) {
    double w = 1.0 - dist / 180.0;
    if (w < 0.0) return 0.0;
    w *= w; w *= w; w *= w; w *= w;
    w *= w; w *= w; w *= w; w *= w;
    return w;
}

static void nl_init(void) {
    uint64_t seed = 42ULL;
    for (int y = 0; y < NL_N; y++) {
        for (int x = 0; x < NL_N; x++) {
            int grad = (768 * (x + y)) / (2 * NL_N);
            int noise = (int)(splitmix64_next(&seed) >> 56);
            int q = grad + noise; // exact 10-bit integer in [0, 1023]
            g_nl_image[y * NL_N + x] = (double)q * (1.0 / 1024.0);
        }
    }
    for (int y = 0; y < NL_PAD; y++) {
        int sy = nl_clamp(y - 2 * NL_RADIUS, NL_N);
        for (int x = 0; x < NL_PAD; x++) {
            int sx = nl_clamp(x - 2 * NL_RADIUS, NL_N);
            g_nl_padded[y * NL_PAD + x] = g_nl_image[sy * NL_N + sx];
        }
    }
}

static uint64_t bench_nl_means_idiomatic(void) {
    double *differences = (double *)malloc((size_t)(NL_P * NL_P) * sizeof(double));
    double *columns = (double *)malloc((size_t)(NL_N * NL_P) * sizeof(double));
    double *sums = (double *)calloc((size_t)(NL_N * NL_N), sizeof(double));
    double *weights = (double *)calloc((size_t)(NL_N * NL_N), sizeof(double));

    for (int dy = -NL_RADIUS; dy <= NL_RADIUS; dy++) {
        for (int dx = -NL_RADIUS; dx <= NL_RADIUS; dx++) {
            for (int y = 0; y < NL_P; y++) {
                for (int x = 0; x < NL_P; x++) {
                    double d = nl_pixel(g_nl_image, x - NL_RADIUS, y - NL_RADIUS)
                             - nl_pixel(g_nl_image, x - NL_RADIUS + dx, y - NL_RADIUS + dy);
                    differences[y * NL_P + x] = d * d;
                }
            }
            for (int y = 0; y < NL_N; y++) {
                for (int x = 0; x < NL_P; x++) {
                    double s = 0.0;
                    for (int t = 0; t < NL_SIDE; t++) {
                        s += differences[(y + t) * NL_P + x];
                    }
                    columns[y * NL_P + x] = s;
                }
            }
            for (int y = 0; y < NL_N; y++) {
                for (int x = 0; x < NL_N; x++) {
                    double dist = 0.0;
                    for (int t = 0; t < NL_SIDE; t++) {
                        dist += columns[y * NL_P + x + t];
                    }
                    double w = nl_weight(dist);
                    sums[y * NL_N + x] += w * nl_pixel(g_nl_image, x + dx, y + dy);
                    weights[y * NL_N + x] += w;
                }
            }
        }
    }

    uint64_t sum = 0;
    for (int i = 0; i < NL_N * NL_N; i++) {
        sum += (uint64_t)(int64_t)(sums[i] / weights[i] * 255.0 + 0.5);
    }
    free(differences);
    free(columns);
    free(sums);
    free(weights);
    return sum;
}

static uint64_t bench_nl_means_optimized(void) {
    double *restrict sums = g_nl_sums;
    double *restrict weights = g_nl_weights;
    const double *restrict pad = g_nl_padded;
    memset(sums, 0, sizeof(g_nl_sums));
    memset(weights, 0, sizeof(g_nl_weights));

#ifdef __x86_64__
    const __m256d v_one = _mm256_set1_pd(1.0);
    const __m256d v_zero = _mm256_setzero_pd();
    const __m256d v_180 = _mm256_set1_pd(180.0);
#elif defined(__aarch64__) && defined(__ARM_NEON)
    const float64x2_t v_one = vdupq_n_f64(1.0);
    const float64x2_t v_zero = vdupq_n_f64(0.0);
    const float64x2_t v_180 = vdupq_n_f64(180.0);
#endif

    for (int dy = -NL_RADIUS; dy <= NL_RADIUS; dy++) {
        for (int dx = -NL_RADIUS; dx <= NL_RADIUS; dx++) {
            if (dx == 0 && dy == 0) {
                for (int i = 0; i < NL_N * NL_N; i++) {
                    sums[i] += g_nl_image[i];
                    weights[i] += 1.0;
                }
                continue;
            }
            // Prime first NL_SIDE (7) diff rows into ring buffer and initialize col_sum
            memset(g_nl_col_sum, 0, (size_t)NL_P * sizeof(double));
            for (int ry = 0; ry < NL_SIDE; ry++) {
                const double *restrict a = pad + (ry + NL_RADIUS) * NL_PAD + NL_RADIUS;
                const double *restrict b = pad + (ry + NL_RADIUS + dy) * NL_PAD + (NL_RADIUS + dx);
                double *restrict dr = g_nl_diff_ring[ry & 7];
                int x = 0;
#ifdef __x86_64__
                for (; x + 4 <= NL_P; x += 4) {
                    __m256d d = _mm256_sub_pd(_mm256_loadu_pd(a + x), _mm256_loadu_pd(b + x));
                    __m256d d2 = _mm256_mul_pd(d, d);
                    _mm256_storeu_pd(dr + x, d2);
                    __m256d cs = _mm256_add_pd(_mm256_loadu_pd(g_nl_col_sum + x), d2);
                    _mm256_storeu_pd(g_nl_col_sum + x, cs);
                }
#elif defined(__aarch64__) && defined(__ARM_NEON)
                for (; x + 4 <= NL_P; x += 4) {
                    float64x2_t d0 = vsubq_f64(vld1q_f64(a + x), vld1q_f64(b + x));
                    float64x2_t d1 = vsubq_f64(vld1q_f64(a + x + 2), vld1q_f64(b + x + 2));
                    float64x2_t d2_0 = vmulq_f64(d0, d0);
                    float64x2_t d2_1 = vmulq_f64(d1, d1);
                    vst1q_f64(dr + x, d2_0);
                    vst1q_f64(dr + x + 2, d2_1);
                    vst1q_f64(g_nl_col_sum + x, vaddq_f64(vld1q_f64(g_nl_col_sum + x), d2_0));
                    vst1q_f64(g_nl_col_sum + x + 2, vaddq_f64(vld1q_f64(g_nl_col_sum + x + 2), d2_1));
                }
                for (; x + 2 <= NL_P; x += 2) {
                    float64x2_t d0 = vsubq_f64(vld1q_f64(a + x), vld1q_f64(b + x));
                    float64x2_t d2_0 = vmulq_f64(d0, d0);
                    vst1q_f64(dr + x, d2_0);
                    vst1q_f64(g_nl_col_sum + x, vaddq_f64(vld1q_f64(g_nl_col_sum + x), d2_0));
                }
#endif
                for (; x < NL_P; x++) {
                    double d = a[x] - b[x];
                    double d2 = d * d;
                    dr[x] = d2;
                    g_nl_col_sum[x] += d2;
                }
            }

            for (int y = 0; y < NL_N; y++) {
                if (y > 0) {
                    int add_y = y + NL_SIDE - 1;
                    const double *restrict a = pad + (add_y + NL_RADIUS) * NL_PAD + NL_RADIUS;
                    const double *restrict b = pad + (add_y + NL_RADIUS + dy) * NL_PAD + (NL_RADIUS + dx);
                    double *restrict dr_new = g_nl_diff_ring[add_y & 7];
                    const double *restrict dr_old = g_nl_diff_ring[(y - 1) & 7];
                    int x = 0;
#ifdef __x86_64__
                    for (; x + 4 <= NL_P; x += 4) {
                        __m256d d = _mm256_sub_pd(_mm256_loadu_pd(a + x), _mm256_loadu_pd(b + x));
                        __m256d d2 = _mm256_mul_pd(d, d);
                        __m256d old = _mm256_loadu_pd(dr_old + x);
                        _mm256_storeu_pd(dr_new + x, d2);
                        __m256d cs = _mm256_add_pd(_mm256_sub_pd(_mm256_loadu_pd(g_nl_col_sum + x), old), d2);
                        _mm256_storeu_pd(g_nl_col_sum + x, cs);
                    }
#elif defined(__aarch64__) && defined(__ARM_NEON)
                    for (; x + 4 <= NL_P; x += 4) {
                        float64x2_t d0 = vsubq_f64(vld1q_f64(a + x), vld1q_f64(b + x));
                        float64x2_t d1 = vsubq_f64(vld1q_f64(a + x + 2), vld1q_f64(b + x + 2));
                        float64x2_t d2_0 = vmulq_f64(d0, d0);
                        float64x2_t d2_1 = vmulq_f64(d1, d1);
                        float64x2_t old0 = vld1q_f64(dr_old + x);
                        float64x2_t old1 = vld1q_f64(dr_old + x + 2);
                        vst1q_f64(dr_new + x, d2_0);
                        vst1q_f64(dr_new + x + 2, d2_1);
                        vst1q_f64(g_nl_col_sum + x, vaddq_f64(vsubq_f64(vld1q_f64(g_nl_col_sum + x), old0), d2_0));
                        vst1q_f64(g_nl_col_sum + x + 2, vaddq_f64(vsubq_f64(vld1q_f64(g_nl_col_sum + x + 2), old1), d2_1));
                    }
                    for (; x + 2 <= NL_P; x += 2) {
                        float64x2_t d0 = vsubq_f64(vld1q_f64(a + x), vld1q_f64(b + x));
                        float64x2_t d2_0 = vmulq_f64(d0, d0);
                        float64x2_t old0 = vld1q_f64(dr_old + x);
                        vst1q_f64(dr_new + x, d2_0);
                        vst1q_f64(g_nl_col_sum + x, vaddq_f64(vsubq_f64(vld1q_f64(g_nl_col_sum + x), old0), d2_0));
                    }
#endif
                    for (; x < NL_P; x++) {
                        double d = a[x] - b[x];
                        double d2 = d * d;
                        double old = dr_old[x];
                        dr_new[x] = d2;
                        g_nl_col_sum[x] = (g_nl_col_sum[x] - old) + d2;
                    }
                }

                // Exact 1D prefix sum of col_sum for branchless vectorized horizontal box sums
                double *restrict pref = g_nl_pref;
                double acc = 0.0;
                pref[0] = 0.0;
                for (int px = 0; px < NL_P; px++) {
                    acc += g_nl_col_sum[px];
                    pref[px + 1] = acc;
                }

                double *restrict s_row = sums + y * NL_N;
                double *restrict w_row = weights + y * NL_N;
                const double *restrict nbr = pad + (y + 2 * NL_RADIUS + dy) * NL_PAD + (2 * NL_RADIUS + dx);

                int x = 0;
#ifdef __x86_64__
                for (; x + 8 <= NL_N; x += 8) {
                    __m256d vd0 = _mm256_sub_pd(_mm256_loadu_pd(pref + x + NL_SIDE), _mm256_loadu_pd(pref + x));
                    __m256d vd1 = _mm256_sub_pd(_mm256_loadu_pd(pref + x + 4 + NL_SIDE), _mm256_loadu_pd(pref + x + 4));
                    __m256d vw0 = _mm256_max_pd(_mm256_sub_pd(v_one, _mm256_div_pd(vd0, v_180)), v_zero);
                    __m256d vw1 = _mm256_max_pd(_mm256_sub_pd(v_one, _mm256_div_pd(vd1, v_180)), v_zero);
                    vw0 = _mm256_mul_pd(vw0, vw0); vw1 = _mm256_mul_pd(vw1, vw1);
                    vw0 = _mm256_mul_pd(vw0, vw0); vw1 = _mm256_mul_pd(vw1, vw1);
                    vw0 = _mm256_mul_pd(vw0, vw0); vw1 = _mm256_mul_pd(vw1, vw1);
                    vw0 = _mm256_mul_pd(vw0, vw0); vw1 = _mm256_mul_pd(vw1, vw1);
                    vw0 = _mm256_mul_pd(vw0, vw0); vw1 = _mm256_mul_pd(vw1, vw1);
                    vw0 = _mm256_mul_pd(vw0, vw0); vw1 = _mm256_mul_pd(vw1, vw1);
                    vw0 = _mm256_mul_pd(vw0, vw0); vw1 = _mm256_mul_pd(vw1, vw1);
                    vw0 = _mm256_mul_pd(vw0, vw0); vw1 = _mm256_mul_pd(vw1, vw1);
                    _mm256_storeu_pd(s_row + x, _mm256_add_pd(_mm256_loadu_pd(s_row + x), _mm256_mul_pd(vw0, _mm256_loadu_pd(nbr + x))));
                    _mm256_storeu_pd(w_row + x, _mm256_add_pd(_mm256_loadu_pd(w_row + x), vw0));
                    _mm256_storeu_pd(s_row + x + 4, _mm256_add_pd(_mm256_loadu_pd(s_row + x + 4), _mm256_mul_pd(vw1, _mm256_loadu_pd(nbr + x + 4))));
                    _mm256_storeu_pd(w_row + x + 4, _mm256_add_pd(_mm256_loadu_pd(w_row + x + 4), vw1));
                }
#elif defined(__aarch64__) && defined(__ARM_NEON)
                for (; x + 8 <= NL_N; x += 8) {
                    float64x2_t vd0 = vsubq_f64(vld1q_f64(pref + x + NL_SIDE), vld1q_f64(pref + x));
                    float64x2_t vd1 = vsubq_f64(vld1q_f64(pref + x + 2 + NL_SIDE), vld1q_f64(pref + x + 2));
                    float64x2_t vd2 = vsubq_f64(vld1q_f64(pref + x + 4 + NL_SIDE), vld1q_f64(pref + x + 4));
                    float64x2_t vd3 = vsubq_f64(vld1q_f64(pref + x + 6 + NL_SIDE), vld1q_f64(pref + x + 6));
                    float64x2_t vw0 = vmaxq_f64(vsubq_f64(v_one, vdivq_f64(vd0, v_180)), v_zero);
                    float64x2_t vw1 = vmaxq_f64(vsubq_f64(v_one, vdivq_f64(vd1, v_180)), v_zero);
                    float64x2_t vw2 = vmaxq_f64(vsubq_f64(v_one, vdivq_f64(vd2, v_180)), v_zero);
                    float64x2_t vw3 = vmaxq_f64(vsubq_f64(v_one, vdivq_f64(vd3, v_180)), v_zero);
                    vw0 = vmulq_f64(vw0, vw0); vw1 = vmulq_f64(vw1, vw1); vw2 = vmulq_f64(vw2, vw2); vw3 = vmulq_f64(vw3, vw3);
                    vw0 = vmulq_f64(vw0, vw0); vw1 = vmulq_f64(vw1, vw1); vw2 = vmulq_f64(vw2, vw2); vw3 = vmulq_f64(vw3, vw3);
                    vw0 = vmulq_f64(vw0, vw0); vw1 = vmulq_f64(vw1, vw1); vw2 = vmulq_f64(vw2, vw2); vw3 = vmulq_f64(vw3, vw3);
                    vw0 = vmulq_f64(vw0, vw0); vw1 = vmulq_f64(vw1, vw1); vw2 = vmulq_f64(vw2, vw2); vw3 = vmulq_f64(vw3, vw3);
                    vw0 = vmulq_f64(vw0, vw0); vw1 = vmulq_f64(vw1, vw1); vw2 = vmulq_f64(vw2, vw2); vw3 = vmulq_f64(vw3, vw3);
                    vw0 = vmulq_f64(vw0, vw0); vw1 = vmulq_f64(vw1, vw1); vw2 = vmulq_f64(vw2, vw2); vw3 = vmulq_f64(vw3, vw3);
                    vw0 = vmulq_f64(vw0, vw0); vw1 = vmulq_f64(vw1, vw1); vw2 = vmulq_f64(vw2, vw2); vw3 = vmulq_f64(vw3, vw3);
                    vw0 = vmulq_f64(vw0, vw0); vw1 = vmulq_f64(vw1, vw1); vw2 = vmulq_f64(vw2, vw2); vw3 = vmulq_f64(vw3, vw3);
                    vst1q_f64(s_row + x, vaddq_f64(vld1q_f64(s_row + x), vmulq_f64(vw0, vld1q_f64(nbr + x))));
                    vst1q_f64(w_row + x, vaddq_f64(vld1q_f64(w_row + x), vw0));
                    vst1q_f64(s_row + x + 2, vaddq_f64(vld1q_f64(s_row + x + 2), vmulq_f64(vw1, vld1q_f64(nbr + x + 2))));
                    vst1q_f64(w_row + x + 2, vaddq_f64(vld1q_f64(w_row + x + 2), vw1));
                    vst1q_f64(s_row + x + 4, vaddq_f64(vld1q_f64(s_row + x + 4), vmulq_f64(vw2, vld1q_f64(nbr + x + 4))));
                    vst1q_f64(w_row + x + 4, vaddq_f64(vld1q_f64(w_row + x + 4), vw2));
                    vst1q_f64(s_row + x + 6, vaddq_f64(vld1q_f64(s_row + x + 6), vmulq_f64(vw3, vld1q_f64(nbr + x + 6))));
                    vst1q_f64(w_row + x + 6, vaddq_f64(vld1q_f64(w_row + x + 6), vw3));
                }
#endif
                for (; x < NL_N; x++) {
                    double dist = pref[x + NL_SIDE] - pref[x];
                    double w = nl_weight(dist);
                    s_row[x] += w * nbr[x];
                    w_row[x] += w;
                }
            }
        }
    }

    uint64_t sum = 0;
    for (int i = 0; i < NL_N * NL_N; i++) {
        sum += (uint64_t)(int64_t)(sums[i] / weights[i] * 255.0 + 0.5);
    }
    return sum;
}

// ============================================================================
// 4. Jacobi-2D 5-Point Stencil (256x256 f64 x 30 full ping-pong steps)
// ============================================================================
#define JAC_N 256
#define JAC_STEPS 30

static double g_jac_init_a[JAC_N * JAC_N];
static double g_jac_init_b[JAC_N * JAC_N];
static double g_jac_a[JAC_N * JAC_N];
static double g_jac_b_ring[3][JAC_N];

static void jac_init(void) {
    double inv_n = 1.0 / (double)JAC_N;
    for (int i = 0; i < JAC_N; i++) {
        for (int j = 0; j < JAC_N; j++) {
            g_jac_init_a[i * JAC_N + j] = (double)(i * (j + 2) + 2) * inv_n;
            g_jac_init_b[i * JAC_N + j] = (double)(i * (j + 3) + 3) * inv_n;
        }
    }
}

static void jac_step_idi(const double *from, double *to) {
    for (int i = 1; i < JAC_N - 1; i++) {
        int r = i * JAC_N;
        for (int j = 1; j < JAC_N - 1; j++) {
            to[r + j] = 0.2 * ((((from[r + j] + from[r + j - 1]) + from[r + j + 1])
                                + from[r + JAC_N + j]) + from[r - JAC_N + j]);
        }
    }
}

static uint64_t bench_jacobi_2d_idiomatic(void) {
    size_t sz = (size_t)(JAC_N * JAC_N) * sizeof(double);
    double *a = (double *)malloc(sz);
    double *b = (double *)malloc(sz);
    memcpy(a, g_jac_init_a, sz);
    memcpy(b, g_jac_init_b, sz);

    for (int t = 0; t < JAC_STEPS; t++) {
        jac_step_idi(a, b);
        jac_step_idi(b, a);
    }

    double sum = 0.0;
    for (int i = 0; i < JAC_N * JAC_N; i++) {
        sum += a[i];
    }
    free(a);
    free(b);
    return (uint64_t)(int64_t)((sum / (double)(JAC_N * JAC_N)) * 1000000.0 + 0.5);
}

static inline void jac_stencil_row_opt(
    const double *restrict r_up,
    const double *restrict r_mid,
    const double *restrict r_dn,
    double *restrict dst
) {
    int j = 1;
#ifdef __x86_64__
    const __m256d v02 = _mm256_set1_pd(0.2);
    for (; j + 4 <= JAC_N - 1; j += 4) {
        __m256d vc = _mm256_loadu_pd(r_mid + j);
        __m256d vl = _mm256_loadu_pd(r_mid + j - 1);
        __m256d vr = _mm256_loadu_pd(r_mid + j + 1);
        __m256d vd = _mm256_loadu_pd(r_dn + j);
        __m256d vu = _mm256_loadu_pd(r_up + j);
        __m256d s = _mm256_add_pd(vc, vl);
        s = _mm256_add_pd(s, vr);
        s = _mm256_add_pd(s, vd);
        s = _mm256_add_pd(s, vu);
        _mm256_storeu_pd(dst + j, _mm256_mul_pd(v02, s));
    }
#elif defined(__aarch64__) && defined(__ARM_NEON)
    const float64x2_t v02 = vdupq_n_f64(0.2);
    for (; j + 4 <= JAC_N - 1; j += 4) {
        float64x2_t vc0 = vld1q_f64(r_mid + j);
        float64x2_t vl0 = vld1q_f64(r_mid + j - 1);
        float64x2_t vr0 = vld1q_f64(r_mid + j + 1);
        float64x2_t vd0 = vld1q_f64(r_dn + j);
        float64x2_t vu0 = vld1q_f64(r_up + j);
        float64x2_t s0 = vaddq_f64(vc0, vl0);
        s0 = vaddq_f64(s0, vr0);
        s0 = vaddq_f64(s0, vd0);
        s0 = vaddq_f64(s0, vu0);
        vst1q_f64(dst + j, vmulq_f64(v02, s0));

        float64x2_t vc1 = vld1q_f64(r_mid + j + 2);
        float64x2_t vl1 = vld1q_f64(r_mid + j + 1);
        float64x2_t vr1 = vld1q_f64(r_mid + j + 3);
        float64x2_t vd1 = vld1q_f64(r_dn + j + 2);
        float64x2_t vu1 = vld1q_f64(r_up + j + 2);
        float64x2_t s1 = vaddq_f64(vc1, vl1);
        s1 = vaddq_f64(s1, vr1);
        s1 = vaddq_f64(s1, vd1);
        s1 = vaddq_f64(s1, vu1);
        vst1q_f64(dst + j + 2, vmulq_f64(v02, s1));
    }
    for (; j + 2 <= JAC_N - 1; j += 2) {
        float64x2_t vc = vld1q_f64(r_mid + j);
        float64x2_t vl = vld1q_f64(r_mid + j - 1);
        float64x2_t vr = vld1q_f64(r_mid + j + 1);
        float64x2_t vd = vld1q_f64(r_dn + j);
        float64x2_t vu = vld1q_f64(r_up + j);
        float64x2_t s = vaddq_f64(vc, vl);
        s = vaddq_f64(s, vr);
        s = vaddq_f64(s, vd);
        s = vaddq_f64(s, vu);
        vst1q_f64(dst + j, vmulq_f64(v02, s));
    }
#endif
    for (; j < JAC_N - 1; j++) {
        dst[j] = 0.2 * ((((r_mid[j] + r_mid[j - 1]) + r_mid[j + 1]) + r_dn[j]) + r_up[j]);
    }
}

static uint64_t bench_jacobi_2d_optimized(void) {
    double *restrict a = g_jac_a;
    const double *restrict b_top = g_jac_init_b;
    const double *restrict b_bot = g_jac_init_b + (JAC_N - 1) * JAC_N;
    memcpy(a, g_jac_init_a, sizeof(g_jac_a));

    for (int t = 0; t < JAC_STEPS; t++) {
        double *b_prev = g_jac_b_ring[0];
        double *b_cur = g_jac_b_ring[1];
        double *b_next = g_jac_b_ring[2];

        memcpy(b_prev, b_top, (size_t)JAC_N * sizeof(double));
        b_cur[0] = g_jac_init_b[JAC_N];
        b_cur[JAC_N - 1] = g_jac_init_b[2 * JAC_N - 1];
        jac_stencil_row_opt(a, a + JAC_N, a + 2 * JAC_N, b_cur);

        for (int i = 2; i < JAC_N - 1; i++) {
            b_next[0] = g_jac_init_b[i * JAC_N];
            b_next[JAC_N - 1] = g_jac_init_b[i * JAC_N + JAC_N - 1];
            jac_stencil_row_opt(a + (i - 1) * JAC_N, a + i * JAC_N, a + (i + 1) * JAC_N, b_next);
            jac_stencil_row_opt(b_prev, b_cur, b_next, a + (i - 1) * JAC_N);
            double *tmp = b_prev;
            b_prev = b_cur;
            b_cur = b_next;
            b_next = tmp;
        }
        jac_stencil_row_opt(b_prev, b_cur, b_bot, a + (JAC_N - 2) * JAC_N);
    }

    double sum = 0.0;
    for (int i = 0; i < JAC_N * JAC_N; i++) {
        sum += a[i];
    }
    return (uint64_t)(int64_t)((sum / (double)(JAC_N * JAC_N)) * 1000000.0 + 0.5);
}

int main(void) {
    bg_init();
    cp_init();
    nl_init();
    jac_init();

    bench_run("bilateral_grid", "idiomatic", bench_bilateral_grid_idiomatic, 15000000ULL, 15);
    bench_run("bilateral_grid", "optimized", bench_bilateral_grid_optimized, 15000000ULL, 15);
    bench_run("camera_pipe", "idiomatic", bench_camera_pipe_idiomatic, 15000000ULL, 15);
    bench_run("camera_pipe", "optimized", bench_camera_pipe_optimized, 15000000ULL, 15);
    bench_run("nl_means", "idiomatic", bench_nl_means_idiomatic, 15000000ULL, 15);
    bench_run("nl_means", "optimized", bench_nl_means_optimized, 15000000ULL, 15);
    bench_run("jacobi_2d", "idiomatic", bench_jacobi_2d_idiomatic, 15000000ULL, 15);
    bench_run("jacobi_2d", "optimized", bench_jacobi_2d_optimized, 15000000ULL, 15);
    return 0;
}

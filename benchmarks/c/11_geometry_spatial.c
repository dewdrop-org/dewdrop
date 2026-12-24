#include "bench_common.h"
#ifdef __x86_64__
#include <immintrin.h>
#elif defined(__aarch64__) && defined(__ARM_NEON)
#include <arm_neon.h>
#endif

static inline uint64_t splitmix64_mix(uint64_t z) {
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

// ============================================================================
// 1. 2D Convex Hull — Andrew's Monotone Chain (65,536 points)
//    idiomatic: copy + inlined introsort + Andrew's Monotone Chain
//    optimized: Akl-Toussaint 4-extreme quad interior pruning + LSD radix sort + Andrew's Monotone Chain
// ============================================================================
#define CH_N 65536

static uint64_t g_ch_pts[CH_N];
static uint64_t g_ch_work[CH_N];
static uint64_t g_ch_tmp[CH_N];
static uint64_t g_ch_hull[CH_N * 2];

static void ch_init(void) {
    uint64_t st = 0x1122334455667788ULL;
    for (int i = 0; i < CH_N; i++) {
        uint64_t r = splitmix64_next(&st);
        uint64_t x = r % 1000000ULL;
        uint64_t y = (r >> 20) % 1000000ULL;
        g_ch_pts[i] = (x << 32) | y;
    }
}

static inline void insertion_sort_u64(uint64_t *a, size_t n) {
    for (size_t i = 1; i < n; i++) {
        uint64_t key = a[i];
        size_t j = i;
        while (j > 0 && a[j - 1] > key) {
            a[j] = a[j - 1];
            j--;
        }
        a[j] = key;
    }
}

static void sift_down_u64(uint64_t *a, size_t start, size_t end) {
    size_t root = start;
    uint64_t val = a[root];
    while (2 * root + 1 < end) {
        size_t child = 2 * root + 1;
        if (child + 1 < end && a[child] < a[child + 1]) child++;
        if (val >= a[child]) break;
        a[root] = a[child];
        root = child;
    }
    a[root] = val;
}

static void heapsort_u64(uint64_t *a, size_t n) {
    for (size_t i = n / 2; i > 0; i--) sift_down_u64(a, i - 1, n);
    for (size_t end = n; end > 1; end--) {
        uint64_t t = a[0]; a[0] = a[end - 1]; a[end - 1] = t;
        sift_down_u64(a, 0, end - 1);
    }
}

static void introsort_u64_rec(uint64_t *a, size_t n, int depth) {
    while (n > 24) {
        if (depth == 0) {
            heapsort_u64(a, n);
            return;
        }
        depth--;
        size_t mid = n >> 1;
        if (a[mid] < a[0]) { uint64_t t = a[0]; a[0] = a[mid]; a[mid] = t; }
        if (a[n - 1] < a[0]) { uint64_t t = a[0]; a[0] = a[n - 1]; a[n - 1] = t; }
        if (a[n - 1] < a[mid]) { uint64_t t = a[mid]; a[mid] = a[n - 1]; a[n - 1] = t; }
        uint64_t pivot = a[mid];
        size_t i = 0, j = n - 1;
        for (;;) {
            while (a[i] < pivot) i++;
            while (a[j] > pivot) j--;
            if (i >= j) break;
            uint64_t t = a[i]; a[i] = a[j]; a[j] = t;
            i++; j--;
        }
        size_t left = j + 1;
        size_t right = n - left;
        if (left < right) {
            introsort_u64_rec(a, left, depth);
            a += left;
            n = right;
        } else {
            introsort_u64_rec(a + left, right, depth);
            n = left;
        }
    }
    insertion_sort_u64(a, n);
}

static void introsort_u64(uint64_t *a, size_t n) {
    if (n <= 1) return;
    int depth = 0;
    for (size_t x = n; x > 1; x >>= 1) depth++;
    introsort_u64_rec(a, n, depth * 2);
}

static void radix_sort_pts(uint64_t *work, uint64_t *tmp, size_t n) {
    if (n <= 32) {
        insertion_sort_u64(work, n);
        return;
    }
    static const int shifts[6] = {0, 8, 16, 32, 40, 48};
    uint32_t hist[6][256];
    memset(hist, 0, sizeof(hist));
    for (size_t i = 0; i < n; i++) {
        uint64_t v = work[i];
        hist[0][v & 255]++;
        hist[1][(v >> 8) & 255]++;
        hist[2][(v >> 16) & 255]++;
        hist[3][(v >> 32) & 255]++;
        hist[4][(v >> 40) & 255]++;
        hist[5][(v >> 48) & 255]++;
    }
    uint64_t *src = work;
    uint64_t *dst = tmp;
    for (int p = 0; p < 6; p++) {
        uint32_t *c = hist[p];
        int skip = 0;
        uint32_t sum = 0;
        for (int b = 0; b < 256; b++) {
            uint32_t cnt = c[b];
            if (cnt == (uint32_t)n) { skip = 1; break; }
            c[b] = sum;
            sum += cnt;
        }
        if (skip) continue;
        int sh = shifts[p];
        for (size_t i = 0; i < n; i++) {
            uint64_t v = src[i];
            dst[c[(v >> sh) & 255]++] = v;
        }
        uint64_t *sw = src; src = dst; dst = sw;
    }
    if (src != work) {
        memcpy(work, src, n * sizeof(uint64_t));
    }
}

static inline int64_t ch_cross(uint64_t a, uint64_t b, uint64_t c) {
    int64_t ax = (int64_t)(a >> 32), ay = (int64_t)(a & 0xFFFFFFFFULL);
    int64_t bx = (int64_t)(b >> 32), by = (int64_t)(b & 0xFFFFFFFFULL);
    int64_t cx = (int64_t)(c >> 32), cy = (int64_t)(c & 0xFFFFFFFFULL);
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
}

static uint64_t ch_monotone_chain(const uint64_t *sorted, size_t m, uint64_t *hull) {
    size_t k = 0;
    for (size_t i = 0; i < m; i++) {
        uint64_t p = sorted[i];
        if (k > 0 && hull[k - 1] == p) continue;
        while (k >= 2 && ch_cross(hull[k - 2], hull[k - 1], p) <= 0) {
            k--;
        }
        hull[k++] = p;
    }
    size_t t = k + 1;
    for (size_t idx = m; idx > 0; idx--) {
        uint64_t p = sorted[idx - 1];
        if (k > 0 && hull[k - 1] == p) continue;
        while (k >= t && ch_cross(hull[k - 2], hull[k - 1], p) <= 0) {
            k--;
        }
        hull[k++] = p;
    }
    if (k > 1) k--;
    uint64_t h = 0xcbf29ce484222325ULL;
    for (size_t i = 0; i < k; i++) {
        h = (h ^ hull[i]) * 0x100000001b3ULL;
    }
    return ((uint64_t)k << 40) ^ h;
}

static uint64_t bench_convex_hull_idiomatic(void) {
    memcpy(g_ch_work, g_ch_pts, sizeof(g_ch_pts));
    introsort_u64(g_ch_work, CH_N);
    return ch_monotone_chain(g_ch_work, CH_N, g_ch_hull);
}

static uint64_t bench_convex_hull_optimized(void) {
    const uint64_t *restrict pts = g_ch_pts;
    uint64_t p0 = pts[0], p1 = p0, p2 = p0, p3 = p0;
    int64_t x_init = (int64_t)(p0 >> 32);
    int64_t y_init = (int64_t)(p0 & 0xFFFFFFFFULL);
    int64_t min_sum = x_init + y_init;
    int64_t max_sum = min_sum;
    int64_t min_diff = x_init - y_init;
    int64_t max_diff = min_diff;

    for (size_t i = 1; i < CH_N; i++) {
        uint64_t p = pts[i];
        int64_t x = (int64_t)(p >> 32);
        int64_t y = (int64_t)(p & 0xFFFFFFFFULL);
        int64_t s = x + y;
        int64_t d = x - y;
        if (s < min_sum) { min_sum = s; p0 = p; }
        if (d > max_diff) { max_diff = d; p1 = p; }
        if (s > max_sum) { max_sum = s; p2 = p; }
        if (d < min_diff) { min_diff = d; p3 = p; }
    }

    int64_t x0 = (int64_t)(p0 >> 32), y0 = (int64_t)(p0 & 0xFFFFFFFFULL);
    int64_t x1 = (int64_t)(p1 >> 32), y1 = (int64_t)(p1 & 0xFFFFFFFFULL);
    int64_t x2 = (int64_t)(p2 >> 32), y2 = (int64_t)(p2 & 0xFFFFFFFFULL);
    int64_t x3 = (int64_t)(p3 >> 32), y3 = (int64_t)(p3 & 0xFFFFFFFFULL);

    int64_t dx0 = x1 - x0, dy0 = y1 - y0, k0 = dy0 * x0 - dx0 * y0 - 1;
    int64_t dx1 = x2 - x1, dy1 = y2 - y1, k1 = dy1 * x1 - dx1 * y1 - 1;
    int64_t dx2 = x3 - x2, dy2 = y3 - y2, k2 = dy2 * x2 - dx2 * y2 - 1;
    int64_t dx3 = x0 - x3, dy3 = y0 - y3, k3 = dy3 * x3 - dx3 * y3 - 1;

    uint64_t *restrict work = g_ch_work;
    size_t surv = 0;
    for (size_t i = 0; i < CH_N; i++) {
        uint64_t p = pts[i];
        int64_t x = (int64_t)(p >> 32);
        int64_t y = (int64_t)(p & 0xFFFFFFFFULL);
        int64_t e0 = dx0 * y - dy0 * x + k0;
        int64_t e1 = dx1 * y - dy1 * x + k1;
        int64_t e2 = dx2 * y - dy2 * x + k2;
        int64_t e3 = dx3 * y - dy3 * x + k3;
        if ((e0 | e1 | e2 | e3) < 0) {
            work[surv++] = p;
        }
    }

    radix_sort_pts(work, g_ch_tmp, surv);
    return ch_monotone_chain(work, surv, g_ch_hull);
}

// ============================================================================
// 2. 2D AABB Collision Broadphase (2,048 boxes)
//    idiomatic: direct O(N^2) pairwise overlap checks
//    optimized: X-axis Sweep-and-Prune (2-pass 9-bit radix sort + active sweep)
// ============================================================================
#define AABB_N 2048

static int32_t g_bx_min[AABB_N];
static int32_t g_bx_max[AABB_N];
static int32_t g_by_min[AABB_N];
static int32_t g_by_max[AABB_N];

static uint32_t g_sap_keys[AABB_N];
static uint32_t g_sap_tmp[AABB_N];
static int32_t g_s_xmin[AABB_N];
static int32_t g_s_xmax[AABB_N];
static int32_t g_s_ymin[AABB_N];
static int32_t g_s_ymax[AABB_N];
static uint32_t g_s_id[AABB_N];

static void aabb_init(void) {
    uint64_t st = 0x2233445566778899ULL;
    for (int i = 0; i < AABB_N; i++) {
        uint64_t r1 = splitmix64_next(&st);
        uint64_t r2 = splitmix64_next(&st);
        int32_t x0 = (int32_t)(r1 % 100000ULL);
        int32_t y0 = (int32_t)((r1 >> 20) % 100000ULL);
        int32_t w = (int32_t)(10ULL + (r2 % 591ULL));
        int32_t h = (int32_t)(10ULL + ((r2 >> 16) % 591ULL));
        g_bx_min[i] = x0;
        g_bx_max[i] = x0 + w;
        g_by_min[i] = y0;
        g_by_max[i] = y0 + h;
    }
}

static uint64_t bench_aabb_idiomatic(void) {
    uint64_t count = 0;
    uint64_t xor_sum = 0;
    for (int i = 0; i < AABB_N; i++) {
        int32_t ax0 = g_bx_min[i], ax1 = g_bx_max[i];
        int32_t ay0 = g_by_min[i], ay1 = g_by_max[i];
        for (int j = i + 1; j < AABB_N; j++) {
            if (ax0 <= g_bx_max[j] && g_bx_min[j] <= ax1 &&
                ay0 <= g_by_max[j] && g_by_min[j] <= ay1) {
                count++;
                uint64_t key = ((uint64_t)(uint32_t)i << 16) | (uint64_t)(uint32_t)j;
                xor_sum ^= splitmix64_mix(key);
            }
        }
    }
    return (count << 32) ^ xor_sum;
}

static uint64_t bench_aabb_optimized(void) {
    uint32_t h0[512] = {0};
    uint32_t h1[512] = {0};
    uint32_t *restrict keys = g_sap_keys;
    uint32_t *restrict tmp = g_sap_tmp;

    for (uint32_t i = 0; i < AABB_N; i++) {
        uint32_t x = (uint32_t)g_bx_min[i];
        uint32_t k = (x << 12) | i;
        keys[i] = k;
        h0[x & 511]++;
        h1[(x >> 9) & 511]++;
    }
    uint32_t s0 = 0, s1 = 0;
    for (int b = 0; b < 512; b++) {
        uint32_t c0 = h0[b]; h0[b] = s0; s0 += c0;
        uint32_t c1 = h1[b]; h1[b] = s1; s1 += c1;
    }
    for (int i = 0; i < AABB_N; i++) {
        uint32_t k = keys[i];
        tmp[h0[(k >> 12) & 511]++] = k;
    }
    for (int i = 0; i < AABB_N; i++) {
        uint32_t k = tmp[i];
        keys[h1[(k >> 21) & 511]++] = k;
    }

    int32_t *restrict sxmin = g_s_xmin;
    int32_t *restrict sxmax = g_s_xmax;
    int32_t *restrict symin = g_s_ymin;
    int32_t *restrict symax = g_s_ymax;
    uint32_t *restrict sid = g_s_id;

    for (int i = 0; i < AABB_N; i++) {
        uint32_t id = keys[i] & 4095U;
        sxmin[i] = g_bx_min[id];
        sxmax[i] = g_bx_max[id];
        symin[i] = g_by_min[id];
        symax[i] = g_by_max[id];
        sid[i] = id;
    }

    uint64_t count = 0;
    uint64_t xor_sum = 0;
    for (int a = 0; a < AABB_N; a++) {
        int32_t ax1 = sxmax[a];
        int32_t ay0 = symin[a];
        int32_t ay1 = symax[a];
        uint32_t id_a = sid[a];
        for (int b = a + 1; b < AABB_N; b++) {
            if (sxmin[b] > ax1) break;
            if (ay0 <= symax[b] && symin[b] <= ay1) {
                uint32_t id_b = sid[b];
                uint32_t lo = id_a < id_b ? id_a : id_b;
                uint32_t hi = id_a < id_b ? id_b : id_a;
                count++;
                xor_sum ^= splitmix64_mix(((uint64_t)lo << 16) | (uint64_t)hi);
            }
        }
    }
    return (count << 32) ^ xor_sum;
}

// ============================================================================
// 3. 2D K-D Tree Exact Nearest-Neighbor Search (16,383 points, 16,384 queries)
//    idiomatic: DFS-ordered explicit-child KD-tree, fixed left-then-right traversal
//    optimized: BFS implicit complete binary tree (heap layout, 0 child pointers),
//               near-child-first branchless spine descent + lazy far-child pruning
// ============================================================================
#define KD_N 16383
#define KD_Q 16384
#define KD_NONE 0xFFFFFFFFU

static int32_t g_kd_x[KD_N];
static int32_t g_kd_y[KD_N];
static uint32_t g_kd_left[KD_N];
static uint32_t g_kd_right[KD_N];
static uint8_t g_kd_axis[KD_N];

static uint64_t g_heap_xy[KD_N];

static int32_t g_qx[KD_Q];
static int32_t g_qy[KD_Q];

static uint64_t g_kd_build_buf[KD_N];
static uint32_t g_kd_next_id = 0;

static uint32_t kd_build_rec(size_t lo, size_t hi, int depth, uint32_t heap_idx) {
    size_t len = hi - lo;
    if (len == 0) return KD_NONE;
    int axis = depth & 1;
    // Key with deterministic tie-breaking: (primary << 32) | secondary
    if (axis == 1) {
        for (size_t i = lo; i < hi; i++) {
            uint64_t p = g_kd_build_buf[i];
            g_kd_build_buf[i] = (p >> 32) | (p << 32);
        }
    }
    introsort_u64(g_kd_build_buf + lo, len);
    if (axis == 1) {
        for (size_t i = lo; i < hi; i++) {
            uint64_t p = g_kd_build_buf[i];
            g_kd_build_buf[i] = (p >> 32) | (p << 32);
        }
    }
    size_t mid = lo + (len >> 1);
    uint64_t p = g_kd_build_buf[mid];
    uint32_t id = g_kd_next_id++;
    g_kd_x[id] = (int32_t)(p >> 32);
    g_kd_y[id] = (int32_t)(p & 0xFFFFFFFFULL);
    g_kd_axis[id] = (uint8_t)axis;
    g_heap_xy[heap_idx] = p;
    if (len == 1) {
        g_kd_left[id] = KD_NONE;
        g_kd_right[id] = KD_NONE;
    } else {
        g_kd_left[id] = kd_build_rec(lo, mid, depth + 1, heap_idx * 2 + 1);
        g_kd_right[id] = kd_build_rec(mid + 1, hi, depth + 1, heap_idx * 2 + 2);
    }
    return id;
}

static void kd_init(void) {
    uint64_t st = 0x33445566778899AAULL;
    for (int i = 0; i < KD_N; i++) {
        uint64_t r = splitmix64_next(&st);
        uint64_t x = r % 1000000ULL;
        uint64_t y = (r >> 20) % 1000000ULL;
        g_kd_build_buf[i] = (x << 32) | y;
    }
    for (int q = 0; q < KD_Q; q++) {
        uint64_t r = splitmix64_next(&st);
        g_qx[q] = (int32_t)(r % 1000000ULL);
        g_qy[q] = (int32_t)((r >> 20) % 1000000ULL);
    }
    g_kd_next_id = 0;
    kd_build_rec(0, KD_N, 0, 0);
}

static uint64_t bench_kdtree_idiomatic(void) {
    uint64_t total = 0;
    uint32_t stack[64];
    for (int q = 0; q < KD_Q; q++) {
        int64_t qx = g_qx[q];
        int64_t qy = g_qy[q];
        uint64_t best = 0x7FFFFFFFFFFFFFFFULL;
        int sp = 0;
        stack[sp++] = 0;
        while (sp > 0) {
            uint32_t idx = stack[--sp];
            int64_t dx = qx - g_kd_x[idx];
            int64_t dy = qy - g_kd_y[idx];
            uint64_t d2 = (uint64_t)(dx * dx + dy * dy);
            if (d2 < best) best = d2;
            uint32_t left = g_kd_left[idx];
            uint32_t right = g_kd_right[idx];
            if (left != KD_NONE) {
                int64_t diff = g_kd_axis[idx] == 0 ? dx : dy;
                uint64_t diff2 = (uint64_t)(diff * diff);
                if (diff >= 0 || diff2 < best) {
                    stack[sp++] = right;
                }
                if (diff <= 0 || diff2 < best) {
                    stack[sp++] = left;
                }
            }
        }
        total += best;
    }
    return total;
}

static uint64_t bench_kdtree_optimized(void) {
    const uint64_t *restrict heap = g_heap_xy;
    const int32_t *restrict qx_arr = g_qx;
    const int32_t *restrict qy_arr = g_qy;
    uint64_t total = 0;
    uint32_t far_node[32];
    uint64_t far_d2[32];

    for (int q = 0; q < KD_Q; q++) {
        int64_t qx = qx_arr[q];
        int64_t qy = qy_arr[q];
        uint64_t best = 0x7FFFFFFFFFFFFFFFULL;
        int sp = 0;
        uint32_t idx = 0;
        uint32_t axis = 0;
        for (;;) {
            for (;;) {
                uint64_t p = heap[idx];
                int64_t dx = qx - (int64_t)(p >> 32);
                int64_t dy = qy - (int64_t)(p & 0xFFFFFFFFULL);
                uint64_t d2 = (uint64_t)(dx * dx + dy * dy);
                if (d2 < best) best = d2;
                uint32_t left = (idx << 1) + 1;
                if (left >= KD_N) break;
                int64_t diff = axis == 0 ? dx : dy;
                uint64_t diff2 = (uint64_t)(diff * diff);
                uint32_t go_right = (uint32_t)(diff > 0);
                uint32_t near = left + go_right;
                uint32_t far = left + (1U - go_right);
                axis ^= 1U;
                if (diff2 < best) {
                    far_node[sp] = (far << 1) | axis;
                    far_d2[sp] = diff2;
                    sp++;
                }
                idx = near;
            }
            int found = 0;
            while (sp > 0) {
                sp--;
                if (far_d2[sp] < best) {
                    uint32_t packed = far_node[sp];
                    idx = packed >> 1;
                    axis = packed & 1U;
                    found = 1;
                    break;
                }
            }
            if (!found) break;
        }
        total += best;
    }
    return total;
}

// ============================================================================
// 4. 2D Integer Edge-Function Triangle Rasterizer (256x256 u32, 1,024 triangles)
//    idiomatic: recompute edge functions from scratch per pixel
//    optimized: incremental edge stepping + AVX2 8-wide SIMD horizontal spans
// ============================================================================
#define FB_W 256
#define FB_H 256
#define FB_N (FB_W * FB_H)
#define TRI_N 1024

static int32_t g_tx0[TRI_N], g_ty0[TRI_N];
static int32_t g_tx1[TRI_N], g_ty1[TRI_N];
static int32_t g_tx2[TRI_N], g_ty2[TRI_N];
static uint32_t g_tcol[TRI_N];
static uint32_t g_fb[FB_N];

static void tri_init(void) {
    uint64_t st = 0x445566778899AABBULL;
    for (int t = 0; t < TRI_N; t++) {
        uint64_t r1 = splitmix64_next(&st);
        uint64_t r2 = splitmix64_next(&st);
        uint64_t r3 = splitmix64_next(&st);
        int32_t cx = (int32_t)(r1 % 224ULL) - 16;
        int32_t cy = (int32_t)((r1 >> 16) % 224ULL) - 16;
        int32_t x0 = cx + (int32_t)((r1 >> 32) % 96ULL);
        int32_t y0 = cy + (int32_t)((r1 >> 48) % 96ULL);
        int32_t x1 = cx + (int32_t)(r2 % 96ULL);
        int32_t y1 = cy + (int32_t)((r2 >> 16) % 96ULL);
        int32_t x2 = cx + (int32_t)((r2 >> 32) % 96ULL);
        int32_t y2 = cy + (int32_t)((r2 >> 48) % 96ULL);
        int32_t area2 = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0);
        if (area2 < 0) {
            int32_t tx = x1; x1 = x2; x2 = tx;
            int32_t ty = y1; y1 = y2; y2 = ty;
        } else if (area2 == 0) {
            x1 = x0 + 17; y1 = y0 + 3;
            x2 = x0 + 5;  y2 = y0 + 19;
        }
        g_tx0[t] = x0; g_ty0[t] = y0;
        g_tx1[t] = x1; g_ty1[t] = y1;
        g_tx2[t] = x2; g_ty2[t] = y2;
        g_tcol[t] = (uint32_t)r3 | 1U;
    }
}

static inline uint64_t fb_checksum(const uint32_t *fb) {
    uint64_t sum = 0;
    uint64_t xh = 0;
    for (uint32_t i = 0; i < FB_N; i++) {
        uint64_t v = fb[i];
        sum += v * ((uint64_t)i + 1ULL);
        xh ^= v * (0x9e3779b97f4a7c15ULL ^ (uint64_t)i);
    }
    return sum ^ (xh << 1) ^ (xh >> 1);
}

static uint64_t bench_triangle_raster_idiomatic(void) {
    memset(g_fb, 0, sizeof(g_fb));
    for (int t = 0; t < TRI_N; t++) {
        int32_t x0 = g_tx0[t], y0 = g_ty0[t];
        int32_t x1 = g_tx1[t], y1 = g_ty1[t];
        int32_t x2 = g_tx2[t], y2 = g_ty2[t];
        uint32_t col = g_tcol[t];

        int32_t min_x = x0 < x1 ? x0 : x1; if (x2 < min_x) min_x = x2;
        int32_t max_x = x0 > x1 ? x0 : x1; if (x2 > max_x) max_x = x2;
        int32_t min_y = y0 < y1 ? y0 : y1; if (y2 < min_y) min_y = y2;
        int32_t max_y = y0 > y1 ? y0 : y1; if (y2 > max_y) max_y = y2;

        if (min_x < 0) min_x = 0;
        if (min_y < 0) min_y = 0;
        if (max_x >= FB_W) max_x = FB_W - 1;
        if (max_y >= FB_H) max_y = FB_H - 1;
        if (min_x > max_x || min_y > max_y) continue;

        for (int32_t py = min_y; py <= max_y; py++) {
            int32_t row = py * FB_W;
            for (int32_t px = min_x; px <= max_x; px++) {
                int32_t e0 = (x1 - x0) * (py - y0) - (y1 - y0) * (px - x0);
                int32_t e1 = (x2 - x1) * (py - y1) - (y2 - y1) * (px - x1);
                int32_t e2 = (x0 - x2) * (py - y2) - (y0 - y2) * (px - x2);
                if ((e0 | e1 | e2) >= 0) {
                    g_fb[row + px] ^= col;
                }
            }
        }
    }
    return fb_checksum(g_fb);
}

static uint64_t bench_triangle_raster_optimized(void) {
    uint32_t *restrict fb = g_fb;
    memset(fb, 0, sizeof(g_fb));
#ifdef __x86_64__
    const __m256i v_lanes = _mm256_setr_epi32(0, 1, 2, 3, 4, 5, 6, 7);
    const __m256i v_neg1 = _mm256_set1_epi32(-1);
#elif defined(__aarch64__) && defined(__ARM_NEON)
    static const int32_t lanes_arr[4] = {0, 1, 2, 3};
    const int32x4_t v_lanes = vld1q_s32(lanes_arr);
#endif

    for (int t = 0; t < TRI_N; t++) {
        int32_t x0 = g_tx0[t], y0 = g_ty0[t];
        int32_t x1 = g_tx1[t], y1 = g_ty1[t];
        int32_t x2 = g_tx2[t], y2 = g_ty2[t];
        uint32_t col = g_tcol[t];

        int32_t min_x = x0 < x1 ? x0 : x1; if (x2 < min_x) min_x = x2;
        int32_t max_x = x0 > x1 ? x0 : x1; if (x2 > max_x) max_x = x2;
        int32_t min_y = y0 < y1 ? y0 : y1; if (y2 < min_y) min_y = y2;
        int32_t max_y = y0 > y1 ? y0 : y1; if (y2 > max_y) max_y = y2;

        if (min_x < 0) min_x = 0;
        if (min_y < 0) min_y = 0;
        if (max_x >= FB_W) max_x = FB_W - 1;
        if (max_y >= FB_H) max_y = FB_H - 1;
        if (min_x > max_x || min_y > max_y) continue;

        int32_t dx0 = y0 - y1, dy0 = x1 - x0;
        int32_t dx1 = y1 - y2, dy1 = x2 - x1;
        int32_t dx2 = y2 - y0, dy2 = x0 - x2;

        int32_t row_e0 = dy0 * (min_y - y0) + dx0 * (min_x - x0);
        int32_t row_e1 = dy1 * (min_y - y1) + dx1 * (min_x - x1);
        int32_t row_e2 = dy2 * (min_y - y2) + dx2 * (min_x - x2);

#ifdef __x86_64__
        __m256i v_init0 = _mm256_mullo_epi32(_mm256_set1_epi32(dx0), v_lanes);
        __m256i v_init1 = _mm256_mullo_epi32(_mm256_set1_epi32(dx1), v_lanes);
        __m256i v_init2 = _mm256_mullo_epi32(_mm256_set1_epi32(dx2), v_lanes);
        __m256i v_step0 = _mm256_set1_epi32(dx0 * 8);
        __m256i v_step1 = _mm256_set1_epi32(dx1 * 8);
        __m256i v_step2 = _mm256_set1_epi32(dx2 * 8);
        __m256i v_col = _mm256_set1_epi32((int32_t)col);

        for (int32_t py = min_y; py <= max_y; py++) {
            uint32_t *row_ptr = fb + (py << 8);
            __m256i ve0 = _mm256_add_epi32(_mm256_set1_epi32(row_e0), v_init0);
            __m256i ve1 = _mm256_add_epi32(_mm256_set1_epi32(row_e1), v_init1);
            __m256i ve2 = _mm256_add_epi32(_mm256_set1_epi32(row_e2), v_init2);
            int32_t px = min_x;
            for (; px + 7 <= max_x; px += 8) {
                __m256i vor = _mm256_or_si256(_mm256_or_si256(ve0, ve1), ve2);
                __m256i mask = _mm256_cmpgt_epi32(vor, v_neg1);
                __m256i cur = _mm256_loadu_si256((const __m256i *)(row_ptr + px));
                __m256i upd = _mm256_xor_si256(cur, _mm256_and_si256(mask, v_col));
                _mm256_storeu_si256((__m256i *)(row_ptr + px), upd);
                ve0 = _mm256_add_epi32(ve0, v_step0);
                ve1 = _mm256_add_epi32(ve1, v_step1);
                ve2 = _mm256_add_epi32(ve2, v_step2);
            }
            if (px <= max_x) {
                int32_t e0 = _mm256_cvtsi256_si32(ve0);
                int32_t e1 = _mm256_cvtsi256_si32(ve1);
                int32_t e2 = _mm256_cvtsi256_si32(ve2);
                for (; px <= max_x; px++) {
                    if ((e0 | e1 | e2) >= 0) {
                        row_ptr[px] ^= col;
                    }
                    e0 += dx0;
                    e1 += dx1;
                    e2 += dx2;
                }
            }
            row_e0 += dy0;
            row_e1 += dy1;
            row_e2 += dy2;
        }
#elif defined(__aarch64__) && defined(__ARM_NEON)
        int32x4_t v_init0 = vmulq_s32(vdupq_n_s32(dx0), v_lanes);
        int32x4_t v_init1 = vmulq_s32(vdupq_n_s32(dx1), v_lanes);
        int32x4_t v_init2 = vmulq_s32(vdupq_n_s32(dx2), v_lanes);
        int32x4_t v_step0_4 = vdupq_n_s32(dx0 * 4);
        int32x4_t v_step1_4 = vdupq_n_s32(dx1 * 4);
        int32x4_t v_step2_4 = vdupq_n_s32(dx2 * 4);
        int32x4_t v_step0_8 = vdupq_n_s32(dx0 * 8);
        int32x4_t v_step1_8 = vdupq_n_s32(dx1 * 8);
        int32x4_t v_step2_8 = vdupq_n_s32(dx2 * 8);
        uint32x4_t v_col = vdupq_n_u32(col);

        for (int32_t py = min_y; py <= max_y; py++) {
            uint32_t *row_ptr = fb + (py << 8);
            int32x4_t ve0a = vaddq_s32(vdupq_n_s32(row_e0), v_init0);
            int32x4_t ve1a = vaddq_s32(vdupq_n_s32(row_e1), v_init1);
            int32x4_t ve2a = vaddq_s32(vdupq_n_s32(row_e2), v_init2);
            int32x4_t ve0b = vaddq_s32(ve0a, v_step0_4);
            int32x4_t ve1b = vaddq_s32(ve1a, v_step1_4);
            int32x4_t ve2b = vaddq_s32(ve2a, v_step2_4);
            int32_t px = min_x;
            for (; px + 7 <= max_x; px += 8) {
                int32x4_t vora = vorrq_s32(vorrq_s32(ve0a, ve1a), ve2a);
                int32x4_t vorb = vorrq_s32(vorrq_s32(ve0b, ve1b), ve2b);
                uint32x4_t maska = vcgezq_s32(vora);
                uint32x4_t maskb = vcgezq_s32(vorb);
                uint32x4_t cura = vld1q_u32(row_ptr + px);
                uint32x4_t curb = vld1q_u32(row_ptr + px + 4);
                vst1q_u32(row_ptr + px, veorq_u32(cura, vandq_u32(maska, v_col)));
                vst1q_u32(row_ptr + px + 4, veorq_u32(curb, vandq_u32(maskb, v_col)));
                ve0a = vaddq_s32(ve0a, v_step0_8);
                ve1a = vaddq_s32(ve1a, v_step1_8);
                ve2a = vaddq_s32(ve2a, v_step2_8);
                ve0b = vaddq_s32(ve0b, v_step0_8);
                ve1b = vaddq_s32(ve1b, v_step1_8);
                ve2b = vaddq_s32(ve2b, v_step2_8);
            }
            if (px + 3 <= max_x) {
                int32x4_t vora = vorrq_s32(vorrq_s32(ve0a, ve1a), ve2a);
                uint32x4_t maska = vcgezq_s32(vora);
                uint32x4_t cura = vld1q_u32(row_ptr + px);
                vst1q_u32(row_ptr + px, veorq_u32(cura, vandq_u32(maska, v_col)));
                ve0a = ve0b;
                ve1a = ve1b;
                ve2a = ve2b;
                px += 4;
            }
            if (px <= max_x) {
                int32_t e0 = vgetq_lane_s32(ve0a, 0);
                int32_t e1 = vgetq_lane_s32(ve1a, 0);
                int32_t e2 = vgetq_lane_s32(ve2a, 0);
                for (; px <= max_x; px++) {
                    if ((e0 | e1 | e2) >= 0) {
                        row_ptr[px] ^= col;
                    }
                    e0 += dx0;
                    e1 += dx1;
                    e2 += dx2;
                }
            }
            row_e0 += dy0;
            row_e1 += dy1;
            row_e2 += dy2;
        }
#else
        for (int32_t py = min_y; py <= max_y; py++) {
            uint32_t *row_ptr = fb + (py << 8);
            int32_t e0 = row_e0, e1 = row_e1, e2 = row_e2;
            for (int32_t px = min_x; px <= max_x; px++) {
                if ((e0 | e1 | e2) >= 0) {
                    row_ptr[px] ^= col;
                }
                e0 += dx0;
                e1 += dx1;
                e2 += dx2;
            }
            row_e0 += dy0;
            row_e1 += dy1;
            row_e2 += dy2;
        }
#endif
    }
    return fb_checksum(fb);
}

int main(void) {
    ch_init();
    aabb_init();
    kd_init();
    tri_init();

    bench_run("convex_hull", "idiomatic", bench_convex_hull_idiomatic, 15000000ULL, 15);
    bench_run("convex_hull", "optimized", bench_convex_hull_optimized, 15000000ULL, 15);
    bench_run("aabb_broadphase", "idiomatic", bench_aabb_idiomatic, 15000000ULL, 15);
    bench_run("aabb_broadphase", "optimized", bench_aabb_optimized, 15000000ULL, 15);
    bench_run("kdtree_nn", "idiomatic", bench_kdtree_idiomatic, 15000000ULL, 15);
    bench_run("kdtree_nn", "optimized", bench_kdtree_optimized, 15000000ULL, 15);
    bench_run("triangle_raster", "idiomatic", bench_triangle_raster_idiomatic, 15000000ULL, 15);
    bench_run("triangle_raster", "optimized", bench_triangle_raster_optimized, 15000000ULL, 15);
    return 0;
}

#include "bench_common.h"
#ifdef __x86_64__
#include <immintrin.h>
#elif defined(__aarch64__) && defined(__ARM_NEON)
#include <arm_neon.h>
#endif

// ============================================================================
// 1. 0/1 Knapsack DP (N = 160 items, capacity W = 4096)
// ============================================================================
#define KS_N 160
#define KS_W 4096

static uint32_t g_ks_wt[KS_N];
static uint32_t g_ks_val[KS_N];

static void knapsack_init(void) {
    uint64_t st = 1311768467463790320ULL; // 0x123456789ABCDEF0
    for (uint32_t i = 0; i < KS_N; i++) {
        uint64_t r = splitmix64_next(&st);
        g_ks_wt[i] = (uint32_t)((r % 120ULL) + 1ULL);
        g_ks_val[i] = (uint32_t)(((r >> 16) % 500ULL) + 1ULL);
    }
}

static uint64_t bench_knapsack_idiomatic(void) {
    uint32_t W = (uint32_t)bench_black_box_u64(KS_W);
    uint32_t *dp = (uint32_t *)calloc((size_t)W + 1, sizeof(uint32_t));
    for (uint32_t i = 0; i < KS_N; i++) {
        uint32_t wi = g_ks_wt[i];
        uint32_t vi = g_ks_val[i];
        for (uint32_t w = W; w >= wi; w--) {
            uint32_t cand = dp[w - wi] + vi;
            if (cand > dp[w]) dp[w] = cand;
        }
    }
    uint64_t chk = (uint64_t)dp[W] * 1000003ULL + (uint64_t)dp[W / 2] * 31ULL + (uint64_t)dp[W / 4];
    free(dp);
    return chk;
}

static uint64_t bench_knapsack_optimized(void) {
    uint32_t W = (uint32_t)bench_black_box_u64(KS_W);
    static uint32_t dp[KS_W + 1];
    dp[0] = 0;
    uint32_t cur_max = 0;
    for (uint32_t i = 0; i < KS_N; i++) {
        uint32_t wi = g_ks_wt[i];
        uint32_t vi = g_ks_val[i];
        if (cur_max < W) {
            uint32_t next_max = cur_max + wi;
            if (next_max > W) next_max = W;
            uint32_t fill_v = dp[cur_max];
            for (uint32_t u = cur_max + 1; u <= next_max; u++) dp[u] = fill_v;
            cur_max = next_max;
        }
        uint32_t w = cur_max;
#ifdef __x86_64__
        if (wi >= 8U) {
            __m256i vval = _mm256_set1_epi32((int)vi);
            uint32_t stop = wi + 7U;
            while (w >= stop) {
                uint32_t base = w - 7U;
                __m256i prev = _mm256_loadu_si256((const __m256i *)&dp[base - wi]);
                __m256i cur = _mm256_loadu_si256((const __m256i *)&dp[base]);
                __m256i cand = _mm256_add_epi32(prev, vval);
                _mm256_storeu_si256((__m256i *)&dp[base], _mm256_max_epu32(cur, cand));
                w -= 8U;
            }
        }
#elif defined(__aarch64__) && defined(__ARM_NEON)
        if (wi >= 8U) {
            uint32x4_t vval = vdupq_n_u32(vi);
            uint32_t stop = wi + 7U;
            while (w >= stop) {
                uint32_t base = w - 7U;
                uint32x4_t prev0 = vld1q_u32(&dp[base - wi]);
                uint32x4_t prev1 = vld1q_u32(&dp[base + 4U - wi]);
                uint32x4_t cur0 = vld1q_u32(&dp[base]);
                uint32x4_t cur1 = vld1q_u32(&dp[base + 4U]);
                uint32x4_t out0 = vmaxq_u32(cur0, vaddq_u32(prev0, vval));
                uint32x4_t out1 = vmaxq_u32(cur1, vaddq_u32(prev1, vval));
                vst1q_u32(&dp[base], out0);
                vst1q_u32(&dp[base + 4U], out1);
                w -= 8U;
            }
        }
        if (wi >= 4U) {
            uint32x4_t vval = vdupq_n_u32(vi);
            uint32_t stop = wi + 3U;
            while (w >= stop) {
                uint32_t base = w - 3U;
                uint32x4_t prev = vld1q_u32(&dp[base - wi]);
                uint32x4_t cur = vld1q_u32(&dp[base]);
                uint32x4_t cand = vaddq_u32(prev, vval);
                vst1q_u32(&dp[base], vmaxq_u32(cur, cand));
                w -= 4U;
            }
        }
#endif
        while (w >= wi) {
            uint32_t cand = dp[w - wi] + vi;
            if (cand > dp[w]) dp[w] = cand;
            w--;
        }
    }
    if (cur_max < W) {
        uint32_t fill_v = dp[cur_max];
        for (uint32_t u = cur_max + 1; u <= W; u++) dp[u] = fill_v;
    }
    return (uint64_t)dp[W] * 1000003ULL + (uint64_t)dp[W / 2] * 31ULL + (uint64_t)dp[W / 4];
}

// ============================================================================
// 2. Edit Distance (64 pairs of 64-byte strings over 'a'..'h')
// ============================================================================
#define ED_PAIRS 64
#define ED_LEN 64
#define ED_TOTAL (ED_PAIRS * ED_LEN)

static uint8_t g_ed_a[ED_TOTAL];
static uint8_t g_ed_b[ED_TOTAL];

static void edit_dist_init(void) {
    uint64_t st = 9876543210987654321ULL;
    for (uint32_t p = 0; p < ED_PAIRS; p++) {
        uint32_t base = p * ED_LEN;
        for (uint32_t j = 0; j < ED_LEN; j++) {
            g_ed_a[base + j] = (uint8_t)(97ULL + (splitmix64_next(&st) & 7ULL));
        }
        for (uint32_t j = 0; j < ED_LEN; j++) {
            g_ed_b[base + j] = (uint8_t)(97ULL + (splitmix64_next(&st) & 7ULL));
        }
    }
}

static uint64_t bench_edit_distance_idiomatic(void) {
    uint32_t pairs = (uint32_t)bench_black_box_u64(ED_PAIRS);
    uint32_t prev[ED_LEN + 1];
    uint32_t curr[ED_LEN + 1];
    uint64_t total = 0;
    for (uint32_t p = 0; p < pairs; p++) {
        const uint8_t *a = g_ed_a + (size_t)p * ED_LEN;
        const uint8_t *b = g_ed_b + (size_t)p * ED_LEN;
        for (uint32_t j = 0; j <= ED_LEN; j++) prev[j] = j;
        for (uint32_t i = 0; i < ED_LEN; i++) {
            uint8_t ca = a[i];
            curr[0] = i + 1;
            for (uint32_t j = 0; j < ED_LEN; j++) {
                uint32_t cost = (ca == b[j]) ? 0U : 1U;
                uint32_t m = prev[j + 1] + 1U;
                uint32_t ins = curr[j] + 1U;
                if (ins < m) m = ins;
                uint32_t sub = prev[j] + cost;
                if (sub < m) m = sub;
                curr[j + 1] = m;
            }
            for (uint32_t j = 0; j <= ED_LEN; j++) prev[j] = curr[j];
        }
        total += (uint64_t)prev[ED_LEN] * (uint64_t)(p + 1U);
    }
    return total;
}

// Myers' 64-bit bit-parallel Levenshtein edit distance (O(M) bit ops per pair)
static uint64_t bench_edit_distance_optimized(void) {
    uint32_t pairs = (uint32_t)bench_black_box_u64(ED_PAIRS);
    uint64_t total = 0;
    const uint64_t high_bit = 1ULL << 63;
    for (uint32_t p = 0; p < pairs; p++) {
        const uint8_t *a = g_ed_a + (size_t)p * ED_LEN;
        const uint8_t *b = g_ed_b + (size_t)p * ED_LEN;
        uint64_t peq[8] = {0, 0, 0, 0, 0, 0, 0, 0};
        for (uint32_t i = 0; i < ED_LEN; i++) {
            peq[a[i] - 97U] |= 1ULL << i;
        }
        uint64_t pv = ~0ULL;
        uint64_t mv = 0ULL;
        uint64_t score = ED_LEN;
        for (uint32_t j = 0; j < ED_LEN; j++) {
            uint64_t eq = peq[b[j] - 97U];
            uint64_t xv = eq | mv;
            uint64_t xh = (((eq & pv) + pv) ^ pv) | eq;
            uint64_t ph = mv | ~(xh | pv);
            uint64_t mh = pv & xh;
            if ((ph & high_bit) != 0ULL) score++;
            else if ((mh & high_bit) != 0ULL) score--;
            ph = (ph << 1) | 1ULL;
            mh = mh << 1;
            pv = mh | ~(xv | ph);
            mv = ph & xv;
        }
        total += score * (uint64_t)(p + 1U);
    }
    return total;
}

// ============================================================================
// 3. N-Queens Backtracking (N = 12, exact count = 14200)
// ============================================================================
#define NQ_N 12

static uint64_t nq_idiom_rec(uint32_t row, uint32_t n, uint8_t *col, uint8_t *d1, uint8_t *d2) {
    if (row == n) return 1ULL;
    uint64_t count = 0ULL;
    for (uint32_t c = 0; c < n; c++) {
        uint32_t i1 = row + c;
        uint32_t i2 = row + n - c;
        if (col[c] == 0 && d1[i1] == 0 && d2[i2] == 0) {
            col[c] = 1; d1[i1] = 1; d2[i2] = 1;
            count += nq_idiom_rec(row + 1, n, col, d1, d2);
            col[c] = 0; d1[i1] = 0; d2[i2] = 0;
        }
    }
    return count;
}

static uint64_t bench_nqueens_idiomatic(void) {
    uint32_t n = (uint32_t)bench_black_box_u64(NQ_N);
    uint8_t col[16] = {0};
    uint8_t d1[32] = {0};
    uint8_t d2[32] = {0};
    return nq_idiom_rec(0, n, col, d1, d2);
}

static inline uint64_t nq_leaf3(uint32_t all, uint32_t cols, uint32_t d1, uint32_t d2, uint32_t avail) {
    uint64_t count = 0ULL;
    while (avail != 0U) {
        uint32_t b0 = avail & (0U - avail);
        avail ^= b0;
        uint32_t c1 = cols | b0;
        uint32_t d11 = (d1 | b0) << 1;
        uint32_t d21 = (d2 | b0) >> 1;
        uint32_t a1 = all & ~(c1 | d11 | d21);
        while (a1 != 0U) {
            uint32_t b1 = a1 & (0U - a1);
            a1 ^= b1;
            uint32_t last_avail = all & ~((c1 | b1) | ((d11 | b1) << 1) | ((d21 | b1) >> 1));
            count += (uint64_t)((0U - last_avail) >> 31);
        }
    }
    return count;
}

static uint64_t nq_opt_rec(uint32_t all, uint32_t cols, uint32_t d1, uint32_t d2, uint32_t rem) {
    uint32_t avail = all & ~(cols | d1 | d2);
    if (rem == 3U) return nq_leaf3(all, cols, d1, d2, avail);
    uint64_t count = 0ULL;
    while (avail != 0U) {
        uint32_t bit = avail & (0U - avail);
        avail ^= bit;
        count += nq_opt_rec(all, cols | bit, (d1 | bit) << 1, (d2 | bit) >> 1, rem - 1U);
    }
    return count;
}

static uint64_t bench_nqueens_optimized(void) {
    uint32_t n = (uint32_t)bench_black_box_u64(NQ_N);
    if (n <= 1U) return 1ULL;
    if (n <= 3U) return 0ULL;
    uint32_t all = (1U << n) - 1U;
    uint32_t half = n >> 1;
    uint64_t total = 0ULL;
    for (uint32_t c = 0; c < half; c++) {
        uint32_t bit = 1U << c;
        total += nq_opt_rec(all, bit, bit << 1, bit >> 1, n - 1U);
    }
    total <<= 1;
    if ((n & 1U) != 0U) {
        uint32_t bit = 1U << half;
        total += nq_opt_rec(all, bit, bit << 1, bit >> 1, n - 1U);
    }
    return total;
}

// ============================================================================
// 4. A* Pathfinding on 128x128 Weighted Grid (4 deterministic queries)
// ============================================================================
#define GRID_W 128
#define GRID_N (GRID_W * GRID_W)
#define ASTAR_INF 1073741823U

static uint8_t g_grid[GRID_N];

static void grid_init(void) {
    uint64_t st = 246813579246813579ULL;
    for (uint32_t y = 0; y < GRID_W; y++) {
        for (uint32_t x = 0; x < GRID_W; x++) {
            uint64_t r = splitmix64_next(&st);
            uint8_t cost = (uint8_t)((r % 9ULL) + 1ULL);
            bool corridor = (x == 0 || x == 127 || y == 0 || y == 127 || x == 64 || y == 64);
            bool wall = !corridor && (((r >> 16) % 5ULL) == 0ULL);
            g_grid[(y << 7) | x] = wall ? 0 : cost;
        }
    }
}

static inline uint32_t manhattan(uint32_t x, uint32_t y, uint32_t gx, uint32_t gy) {
    uint32_t dx = (x >= gx) ? (x - gx) : (gx - x);
    uint32_t dy = (y >= gy) ? (y - gy) : (gy - y);
    return dx + dy;
}

static uint64_t astar_query_idiomatic(uint32_t sx, uint32_t sy, uint32_t gx, uint32_t gy) {
    uint32_t *g_score = (uint32_t *)malloc(GRID_N * sizeof(uint32_t));
    size_t hcap = GRID_N;
    uint64_t *heap = (uint64_t *)malloc(hcap * sizeof(uint64_t));
    for (uint32_t i = 0; i < GRID_N; i++) g_score[i] = ASTAR_INF;
    uint32_t start = (sy << 7) | sx;
    uint32_t goal = (gy << 7) | gx;
    g_score[start] = 0U;
    size_t hlen = 1;
    heap[0] = ((uint64_t)manhattan(sx, sy, gx, gy) << 16) | (uint64_t)start;

    static const int32_t dx_tab[4] = {1, -1, 0, 0};
    static const int32_t dy_tab[4] = {0, 0, 1, -1};
    uint64_t ans = 0ULL;

    while (hlen > 0) {
        uint64_t top = heap[0];
        heap[0] = heap[--hlen];
        size_t pos = 0;
        while (1) {
            size_t l = (pos << 1) + 1, r = l + 1, sm = pos;
            if (l < hlen && heap[l] < heap[sm]) sm = l;
            if (r < hlen && heap[r] < heap[sm]) sm = r;
            if (sm == pos) break;
            uint64_t t = heap[pos]; heap[pos] = heap[sm]; heap[sm] = t;
            pos = sm;
        }
        uint32_t u = (uint32_t)(top & 65535ULL);
        uint32_t f = (uint32_t)(top >> 16);
        uint32_t gu = g_score[u];
        uint32_t ux = u & 127U;
        uint32_t uy = u >> 7;
        if (f > gu + manhattan(ux, uy, gx, gy)) continue;
        if (u == goal) { ans = (uint64_t)gu; break; }
        for (int dir = 0; dir < 4; dir++) {
            int32_t nx = (int32_t)ux + dx_tab[dir];
            int32_t ny = (int32_t)uy + dy_tab[dir];
            if (nx < 0 || nx >= GRID_W || ny < 0 || ny >= GRID_W) continue;
            uint32_t v = ((uint32_t)ny << 7) | (uint32_t)nx;
            uint8_t c = g_grid[v];
            if (c == 0) continue;
            uint32_t ng = gu + (uint32_t)c;
            if (ng < g_score[v]) {
                g_score[v] = ng;
                uint64_t nf = (uint64_t)(ng + manhattan((uint32_t)nx, (uint32_t)ny, gx, gy));
                uint64_t key = (nf << 16) | (uint64_t)v;
                if (hlen == hcap) {
                    hcap *= 2;
                    heap = (uint64_t *)realloc(heap, hcap * sizeof(uint64_t));
                }
                size_t p = hlen++;
                heap[p] = key;
                while (p > 0) {
                    size_t par = (p - 1) >> 1;
                    if (heap[par] <= heap[p]) break;
                    uint64_t t = heap[par]; heap[par] = heap[p]; heap[p] = t;
                    p = par;
                }
            }
        }
    }
    free(g_score);
    free(heap);
    return ans;
}

static uint64_t bench_astar_idiomatic(void) {
    uint32_t edge = (uint32_t)bench_black_box_u64(127ULL);
    uint32_t mid = edge >> 1;
    // mid = 63? Keep exact 64 via mid + 1 so coordinates match (64, 64)
    uint32_t center = mid + 1U;
    uint64_t d0 = astar_query_idiomatic(0, 0, edge, edge);
    uint64_t d1 = astar_query_idiomatic(edge, 0, 0, edge);
    uint64_t d2 = astar_query_idiomatic(0, 0, center, center);
    uint64_t d3 = astar_query_idiomatic(edge, edge, center, center);
    return (d0 * 1000003ULL) ^ (d1 * 1009ULL) ^ (d2 * 31ULL) ^ d3;
}

static uint32_t g_astar_g[GRID_N];
static uint64_t g_astar_heap[65536];

static inline void astar_push4(uint64_t *heap, size_t *hlen_ptr, uint64_t key) {
    size_t p = (*hlen_ptr)++;
    while (p > 0) {
        size_t par = (p - 1) >> 2;
        uint64_t pv = heap[par];
        if (pv <= key) break;
        heap[p] = pv;
        p = par;
    }
    heap[p] = key;
}

static uint64_t astar_query_optimized(uint32_t sx, uint32_t sy, uint32_t gx, uint32_t gy) {
    uint32_t *g_score = g_astar_g;
    uint64_t *heap = g_astar_heap;
    for (uint32_t i = 0; i < GRID_N; i++) g_score[i] = ASTAR_INF;
    uint32_t start = (sy << 7) | sx;
    uint32_t goal = (gy << 7) | gx;
    g_score[start] = 0U;
    size_t hlen = 1;
    heap[0] = ((uint64_t)manhattan(sx, sy, gx, gy) << 16) | (uint64_t)start;

    while (hlen > 0) {
        uint64_t top = heap[0];
        uint64_t last = heap[--hlen];
        if (hlen > 0) {
            size_t pos = 0;
            while (1) {
                size_t c = (pos << 2) + 1;
                if (c >= hlen) break;
                size_t best = c;
                uint64_t best_v = heap[c];
                size_t end = c + 4;
                if (end > hlen) end = hlen;
                for (size_t j = c + 1; j < end; j++) {
                    if (heap[j] < best_v) { best_v = heap[j]; best = j; }
                }
                if (last <= best_v) break;
                heap[pos] = best_v;
                pos = best;
            }
            heap[pos] = last;
        }
        uint32_t u = (uint32_t)(top & 65535ULL);
        uint32_t f = (uint32_t)(top >> 16);
        uint32_t gu = g_score[u];
        uint32_t ux = u & 127U;
        uint32_t uy = u >> 7;
        if (f > gu + manhattan(ux, uy, gx, gy)) continue;
        if (u == goal) return (uint64_t)gu;

        if (ux > 0U) {
            uint32_t v = u - 1U;
            uint8_t c = g_grid[v];
            if (c != 0) {
                uint32_t ng = gu + (uint32_t)c;
                if (ng < g_score[v]) {
                    g_score[v] = ng;
                    uint64_t nf = (uint64_t)(ng + manhattan(ux - 1U, uy, gx, gy));
                    astar_push4(heap, &hlen, (nf << 16) | (uint64_t)v);
                }
            }
        }
        if (ux < 127U) {
            uint32_t v = u + 1U;
            uint8_t c = g_grid[v];
            if (c != 0) {
                uint32_t ng = gu + (uint32_t)c;
                if (ng < g_score[v]) {
                    g_score[v] = ng;
                    uint64_t nf = (uint64_t)(ng + manhattan(ux + 1U, uy, gx, gy));
                    astar_push4(heap, &hlen, (nf << 16) | (uint64_t)v);
                }
            }
        }
        if (uy > 0U) {
            uint32_t v = u - 128U;
            uint8_t c = g_grid[v];
            if (c != 0) {
                uint32_t ng = gu + (uint32_t)c;
                if (ng < g_score[v]) {
                    g_score[v] = ng;
                    uint64_t nf = (uint64_t)(ng + manhattan(ux, uy - 1U, gx, gy));
                    astar_push4(heap, &hlen, (nf << 16) | (uint64_t)v);
                }
            }
        }
        if (uy < 127U) {
            uint32_t v = u + 128U;
            uint8_t c = g_grid[v];
            if (c != 0) {
                uint32_t ng = gu + (uint32_t)c;
                if (ng < g_score[v]) {
                    g_score[v] = ng;
                    uint64_t nf = (uint64_t)(ng + manhattan(ux, uy + 1U, gx, gy));
                    astar_push4(heap, &hlen, (nf << 16) | (uint64_t)v);
                }
            }
        }
    }
    return 0ULL;
}

static uint64_t bench_astar_optimized(void) {
    uint32_t edge = (uint32_t)bench_black_box_u64(127ULL);
    uint32_t center = (edge >> 1) + 1U;
    uint64_t d0 = astar_query_optimized(0, 0, edge, edge);
    uint64_t d1 = astar_query_optimized(edge, 0, 0, edge);
    uint64_t d2 = astar_query_optimized(0, 0, center, center);
    uint64_t d3 = astar_query_optimized(edge, edge, center, center);
    return (d0 * 1000003ULL) ^ (d1 * 1009ULL) ^ (d2 * 31ULL) ^ d3;
}

int main(void) {
    knapsack_init();
    edit_dist_init();
    grid_init();
    bench_run("knapsack_dp", "idiomatic", bench_knapsack_idiomatic, 15000000ULL, 15);
    bench_run("knapsack_dp", "optimized", bench_knapsack_optimized, 15000000ULL, 15);
    bench_run("edit_distance", "idiomatic", bench_edit_distance_idiomatic, 15000000ULL, 15);
    bench_run("edit_distance", "optimized", bench_edit_distance_optimized, 15000000ULL, 15);
    bench_run("nqueens_bt", "idiomatic", bench_nqueens_idiomatic, 15000000ULL, 15);
    bench_run("nqueens_bt", "optimized", bench_nqueens_optimized, 15000000ULL, 15);
    bench_run("astar_grid", "idiomatic", bench_astar_idiomatic, 15000000ULL, 15);
    bench_run("astar_grid", "optimized", bench_astar_optimized, 15000000ULL, 15);
    return 0;
}

#include "bench_common.h"
#ifdef __x86_64__
#include <immintrin.h>
#elif defined(__aarch64__) && defined(__ARM_NEON)
#include <arm_neon.h>
#endif

// ============================================================================
// 1. Sort 1,000,000 U64 keys (idiomatic introsort vs 2-level L1-blocked 8-bit MSD radix sort)
// ============================================================================
#define SORT_N 1000000
#define QUERY_N 100000

static uint64_t g_src_u64[SORT_N];
static uint64_t g_work_u64[SORT_N];
static uint64_t g_tmp_u64[SORT_N];

static uint32_t g_src_u32[SORT_N];
static uint32_t g_work_u32[SORT_N];
static uint32_t g_tmp_u32[SORT_N];

static uint64_t g_sorted_u64[SORT_N];
static uint64_t g_queries_u64[QUERY_N];

static void sort_init(void) {
    uint64_t st = 0x123456789ABCDEF0ULL;
    for (int i = 0; i < SORT_N; i++) {
        uint64_t v = splitmix64_next(&st);
        g_src_u64[i] = v;
        g_src_u32[i] = (uint32_t)v;
    }
    memcpy(g_sorted_u64, g_src_u64, sizeof(g_sorted_u64));
    uint64_t *src = g_sorted_u64, *dst = g_tmp_u64;
    for (int shift = 0; shift < 64; shift += 8) {
        uint32_t cnt[256] = {0};
        for (int i = 0; i < SORT_N; i++) cnt[(src[i] >> shift) & 255]++;
        uint32_t sum = 0;
        for (int b = 0; b < 256; b++) { uint32_t c = cnt[b]; cnt[b] = sum; sum += c; }
        for (int i = 0; i < SORT_N; i++) dst[cnt[(src[i] >> shift) & 255]++] = src[i];
        uint64_t *t = src; src = dst; dst = t;
    }
    uint64_t qst = 0xCAFEBABE12345678ULL;
    for (int i = 0; i < QUERY_N; i++) {
        uint64_t r = splitmix64_next(&qst);
        if ((i & 1) == 0) g_queries_u64[i] = g_sorted_u64[r % SORT_N];
        else g_queries_u64[i] = r;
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

static void sort_u64_idiomatic(uint64_t *a, size_t n) {
    if (n < 2) return;
    int depth = 2 * (63 - __builtin_clzll((unsigned long long)n));
    introsort_u64_rec(a, n, depth);
}

static inline void insertion_sort_u32(uint32_t *a, size_t n) {
    for (size_t i = 1; i < n; i++) {
        uint32_t key = a[i];
        size_t j = i;
        while (j > 0 && a[j - 1] > key) {
            a[j] = a[j - 1];
            j--;
        }
        a[j] = key;
    }
}

static void sift_down_u32(uint32_t *a, size_t start, size_t end) {
    size_t root = start;
    uint32_t val = a[root];
    while (2 * root + 1 < end) {
        size_t child = 2 * root + 1;
        if (child + 1 < end && a[child] < a[child + 1]) child++;
        if (val >= a[child]) break;
        a[root] = a[child];
        root = child;
    }
    a[root] = val;
}

static void heapsort_u32(uint32_t *a, size_t n) {
    for (size_t i = n / 2; i > 0; i--) sift_down_u32(a, i - 1, n);
    for (size_t end = n; end > 1; end--) {
        uint32_t t = a[0]; a[0] = a[end - 1]; a[end - 1] = t;
        sift_down_u32(a, 0, end - 1);
    }
}

static void introsort_u32_rec(uint32_t *a, size_t n, int depth) {
    while (n > 24) {
        if (depth == 0) {
            heapsort_u32(a, n);
            return;
        }
        depth--;
        size_t mid = n >> 1;
        if (a[mid] < a[0]) { uint32_t t = a[0]; a[0] = a[mid]; a[mid] = t; }
        if (a[n - 1] < a[0]) { uint32_t t = a[0]; a[0] = a[n - 1]; a[n - 1] = t; }
        if (a[n - 1] < a[mid]) { uint32_t t = a[mid]; a[mid] = a[n - 1]; a[n - 1] = t; }
        uint32_t pivot = a[mid];
        size_t i = 0, j = n - 1;
        for (;;) {
            while (a[i] < pivot) i++;
            while (a[j] > pivot) j--;
            if (i >= j) break;
            uint32_t t = a[i]; a[i] = a[j]; a[j] = t;
            i++; j--;
        }
        size_t left = j + 1;
        size_t right = n - left;
        if (left < right) {
            introsort_u32_rec(a, left, depth);
            a += left;
            n = right;
        } else {
            introsort_u32_rec(a + left, right, depth);
            n = left;
        }
    }
    insertion_sort_u32(a, n);
}

static void sort_u32_idiomatic(uint32_t *a, size_t n) {
    if (n < 2) return;
    int depth = 2 * (63 - __builtin_clzll((unsigned long long)n));
    introsort_u32_rec(a, n, depth);
}

static uint64_t hash_u64_arr(const uint64_t *a, int n) {
    return a[0] ^ (a[n / 4] * 31ULL) ^ (a[n / 2] * 131ULL) ^ (a[3 * n / 4] * 1009ULL) ^ (a[n - 1] * 65537ULL);
}

static uint64_t hash_u32_arr(const uint32_t *a, int n) {
    return (uint64_t)a[0] ^ ((uint64_t)a[n / 4] * 31ULL) ^ ((uint64_t)a[n / 2] * 131ULL)
         ^ ((uint64_t)a[3 * n / 4] * 1009ULL) ^ ((uint64_t)a[n - 1] * 65537ULL);
}

static uint64_t bench_sort_u64_idiomatic(void) {
    int n = (int)bench_black_box_u64(SORT_N);
    memcpy(g_work_u64, g_src_u64, (size_t)n * sizeof(uint64_t));
    sort_u64_idiomatic(g_work_u64, (size_t)n);
    return hash_u64_arr(g_work_u64, n);
}

static uint64_t bench_sort_u64_optimized(void) {
    int n = (int)bench_black_box_u64(SORT_N);
    memcpy(g_work_u64, g_src_u64, (size_t)n * sizeof(uint64_t));
    // 2-level L1-blocked 8-bit MSD radix sort (bytes 7 and 6) + L1 insertion sort.
    uint32_t starts0[256];
    uint32_t cursors0[256];
    memset(cursors0, 0, sizeof(cursors0));
    for (int i = 0; i < n; i++) {
        cursors0[g_work_u64[i] >> 56]++;
    }
    if (cursors0[g_work_u64[0] >> 56] == (uint32_t)n) {
        sort_u64_idiomatic(g_work_u64, (size_t)n);
        return hash_u64_arr(g_work_u64, n);
    }
    uint32_t sum = 0;
    for (int b = 0; b < 256; b++) {
        uint32_t c = cursors0[b];
        starts0[b] = sum;
        cursors0[b] = sum;
        sum += c;
    }
    for (int i = 0; i < n; i++) {
        uint64_t v = g_work_u64[i];
        g_tmp_u64[cursors0[v >> 56]++] = v;
    }
    uint32_t hist1[256];
    for (int b = 0; b < 256; b++) {
        uint32_t start = starts0[b];
        uint32_t cnt = cursors0[b] - start;
        if (cnt == 0) continue;
        const uint64_t *aux_b = g_tmp_u64 + start;
        uint64_t *dst_b = g_work_u64 + start;
        if (cnt <= 32) {
            memcpy(dst_b, aux_b, (size_t)cnt * sizeof(uint64_t));
            if (cnt > 1) insertion_sort_u64(dst_b, cnt);
        } else {
            memset(hist1, 0, sizeof(hist1));
            for (uint32_t i = 0; i < cnt; i++) {
                hist1[(aux_b[i] >> 48) & 255]++;
            }
            uint32_t s1 = 0, max_c = 0;
            for (int k = 0; k < 256; k++) {
                uint32_t c = hist1[k];
                if (c > max_c) max_c = c;
                hist1[k] = s1;
                s1 += c;
            }
            if (max_c <= 32) {
                for (uint32_t i = 0; i < cnt; i++) {
                    uint64_t v = aux_b[i];
                    dst_b[hist1[(v >> 48) & 255]++] = v;
                }
                insertion_sort_u64(dst_b, cnt);
            } else {
                memcpy(dst_b, aux_b, (size_t)cnt * sizeof(uint64_t));
                sort_u64_idiomatic(dst_b, cnt);
            }
        }
    }
    return hash_u64_arr(g_work_u64, n);
}

// ============================================================================
// 2. Sort 100,000 U32 keys
// ============================================================================
static uint64_t bench_sort_u32_idiomatic(void) {
    int n = (int)bench_black_box_u64(SORT_N);
    memcpy(g_work_u32, g_src_u32, (size_t)n * sizeof(uint32_t));
    sort_u32_idiomatic(g_work_u32, (size_t)n);
    return hash_u32_arr(g_work_u32, n);
}

static uint64_t bench_sort_u32_optimized(void) {
    int n = (int)bench_black_box_u64(SORT_N);
    memcpy(g_work_u32, g_src_u32, (size_t)n * sizeof(uint32_t));
    uint32_t hist[4][256];
    memset(hist, 0, sizeof(hist));
    for (int i = 0; i < n; i++) {
        uint32_t v = g_work_u32[i];
        hist[0][v & 255]++; hist[1][(v >> 8) & 255]++;
        hist[2][(v >> 16) & 255]++; hist[3][(v >> 24) & 255]++;
    }
    uint32_t *src = g_work_u32, *dst = g_tmp_u32;
    for (int p = 0; p < 4; p++) {
        uint32_t *cnt = hist[p];
        uint32_t sum = 0;
        for (int b = 0; b < 256; b++) { uint32_t c = cnt[b]; cnt[b] = sum; sum += c; }
        int shift = p * 8;
        for (int i = 0; i < n; i++) {
            uint32_t v = src[i];
            dst[cnt[(v >> shift) & 255]++] = v;
        }
        uint32_t *t = src; src = dst; dst = t;
    }
    return hash_u32_arr(src, n);
}

// ============================================================================
// 3. Binary Search (100,000 queries on 100,000 sorted U64s)
// ============================================================================
static uint64_t bench_bsearch_idiomatic(void) {
    int n = (int)bench_black_box_u64(SORT_N);
    int qn = (int)bench_black_box_u64(QUERY_N);
    uint64_t acc = 0;
    for (int q = 0; q < qn; q++) {
        uint64_t target = g_queries_u64[q];
        int lo = 0, hi = n;
        int found = -1;
        while (lo < hi) {
            int mid = lo + ((hi - lo) >> 1);
            uint64_t v = g_sorted_u64[mid];
            if (v < target) lo = mid + 1;
            else if (v > target) hi = mid;
            else { found = mid; break; }
        }
        if (found >= 0) acc += (uint64_t)found + 1ULL;
    }
    return acc;
}

static uint64_t bench_bsearch_optimized(void) {
    int n = (int)bench_black_box_u64(SORT_N);
    int qn = (int)bench_black_box_u64(QUERY_N);
    uint64_t acc = 0;
    for (int q = 0; q < qn; q++) {
        uint64_t target = g_queries_u64[q];
        size_t base = 0;
        size_t len = (size_t)n;
        while (len > 1) {
            size_t half = len >> 1;
            size_t mid = base + half;
            uint64_t v = g_sorted_u64[mid];
#ifdef __x86_64__
            __asm__("cmp %2, %1\n\tcmovbe %3, %0"
                    : "+r"(base)
                    : "r"(v), "r"(target), "r"(mid)
                    : "cc");
#elif defined(__aarch64__) && defined(__ARM_NEON)
            __asm__("cmp %1, %2\n\tcsel %0, %3, %0, ls"
                    : "+r"(base)
                    : "r"(v), "r"(target), "r"(mid)
                    : "cc");
#else
            if (v <= target) base = mid;
#endif
            len -= half;
        }
        if (g_sorted_u64[base] == target) acc += (uint64_t)base + 1ULL;
    }
    return acc;
}

// ============================================================================
// 4. Multi-Pattern Substring Search on 512 KiB text (16 patterns)
// ============================================================================
#define TEXT_LEN 524288

static uint8_t g_text[TEXT_LEN + 128];

static const char *PATTERNS[16] = {
    "status=timeout",
    "worker=13 status",
    "latency=247ms",
    "req=0999",
    "2026-12-03 WARN",
    "retry=3 code=503",
    "cache=miss shard",
    "worker=07 status=ok",
    "nonexistent_needle",
    "latency=000ms",
    "INFO worker=15",
    "shard=04 ok",
    "ERR disk_full",
    "req=0420\n",
    "status=ok latency=111",
    "worker=00 status=ok"
};

static void text_init(void) {
    size_t pos = 0;
    int id = 0;
    char line[160];
    while (pos < TEXT_LEN) {
        int len;
        if ((id % 97) == 0) {
            len = snprintf(line, sizeof(line),
                "2026-12-03 WARN worker=%02d status=timeout retry=3 code=503 req=%04d\n",
                id % 16, id % 1000);
        } else if ((id % 53) == 0) {
            len = snprintf(line, sizeof(line),
                "2026-12-03 INFO worker=%02d cache=miss shard=%02d ok req=%04d\n",
                id % 16, id % 8, id % 1000);
        } else {
            len = snprintf(line, sizeof(line),
                "2026-12-03 INFO worker=%02d status=ok latency=%03dms req=%04d\n",
                id % 16, (id * 37) % 250, id % 1000);
        }
        for (int k = 0; k < len && pos < TEXT_LEN; k++) g_text[pos++] = (uint8_t)line[k];
        id++;
    }
    memset(g_text + TEXT_LEN, 0, 128);
}

static uint64_t bench_strsearch_idiomatic(void) {
    size_t n = (size_t)bench_black_box_u64(TEXT_LEN);
    uint64_t total = 0;
    for (int p = 0; p < 16; p++) {
        const uint8_t *pat = (const uint8_t *)PATTERNS[p];
        size_t m = strlen(PATTERNS[p]);
        uint64_t count = 0;
        for (size_t i = 0; i + m <= n; i++) {
            if (g_text[i] == pat[0] && memcmp(g_text + i, pat, m) == 0) {
                count++;
                total += (uint64_t)i + 1ULL;
            }
        }
        total += count * 1000003ULL;
    }
    return total;
}

static uint64_t bench_strsearch_optimized(void) {
#ifdef __x86_64__
    size_t n = (size_t)bench_black_box_u64(TEXT_LEN);
    uint64_t total = 0;
    for (int p = 0; p < 16; p++) {
        const uint8_t *pat = (const uint8_t *)PATTERNS[p];
        size_t m = strlen(PATTERNS[p]);
        size_t last_off = m - 1;
        __m256i vfirst = _mm256_set1_epi8((char)pat[0]);
        __m256i vlast  = _mm256_set1_epi8((char)pat[last_off]);
        uint64_t count = 0;
        size_t limit = n - m + 1;
        size_t i = 0;
        for (; i + 128 <= limit; i += 128) {
            __m256i e0 = _mm256_and_si256(
                _mm256_cmpeq_epi8(_mm256_loadu_si256((const __m256i *)(g_text + i)), vfirst),
                _mm256_cmpeq_epi8(_mm256_loadu_si256((const __m256i *)(g_text + i + last_off)), vlast));
            __m256i e1 = _mm256_and_si256(
                _mm256_cmpeq_epi8(_mm256_loadu_si256((const __m256i *)(g_text + i + 32)), vfirst),
                _mm256_cmpeq_epi8(_mm256_loadu_si256((const __m256i *)(g_text + i + 32 + last_off)), vlast));
            __m256i e2 = _mm256_and_si256(
                _mm256_cmpeq_epi8(_mm256_loadu_si256((const __m256i *)(g_text + i + 64)), vfirst),
                _mm256_cmpeq_epi8(_mm256_loadu_si256((const __m256i *)(g_text + i + 64 + last_off)), vlast));
            __m256i e3 = _mm256_and_si256(
                _mm256_cmpeq_epi8(_mm256_loadu_si256((const __m256i *)(g_text + i + 96)), vfirst),
                _mm256_cmpeq_epi8(_mm256_loadu_si256((const __m256i *)(g_text + i + 96 + last_off)), vlast));
            __m256i any = _mm256_or_si256(_mm256_or_si256(e0, e1), _mm256_or_si256(e2, e3));
            if (__builtin_expect(_mm256_movemask_epi8(any) != 0, 0)) {
                uint32_t masks[4] = {
                    (uint32_t)_mm256_movemask_epi8(e0),
                    (uint32_t)_mm256_movemask_epi8(e1),
                    (uint32_t)_mm256_movemask_epi8(e2),
                    (uint32_t)_mm256_movemask_epi8(e3),
                };
                for (int k = 0; k < 4; k++) {
                    uint32_t mask = masks[k];
                    size_t base_pos = i + (size_t)k * 32;
                    while (mask) {
                        unsigned bit = (unsigned)__builtin_ctz(mask);
                        mask &= mask - 1u;
                        size_t pos = base_pos + bit;
                        if (memcmp(g_text + pos + 1, pat + 1, m - 2) == 0) {
                            count++;
                            total += (uint64_t)pos + 1ULL;
                        }
                    }
                }
            }
        }
        for (; i + 32 <= limit; i += 32) {
            __m256i c0 = _mm256_loadu_si256((const __m256i *)(g_text + i));
            __m256i c1 = _mm256_loadu_si256((const __m256i *)(g_text + i + last_off));
            uint32_t mask = (uint32_t)_mm256_movemask_epi8(
                _mm256_and_si256(_mm256_cmpeq_epi8(c0, vfirst), _mm256_cmpeq_epi8(c1, vlast)));
            while (mask) {
                unsigned bit = (unsigned)__builtin_ctz(mask);
                mask &= mask - 1u;
                size_t pos = i + bit;
                if (memcmp(g_text + pos + 1, pat + 1, m - 2) == 0) {
                    count++;
                    total += (uint64_t)pos + 1ULL;
                }
            }
        }
        for (; i < limit; i++) {
            if (g_text[i] == pat[0] && memcmp(g_text + i, pat, m) == 0) {
                count++;
                total += (uint64_t)i + 1ULL;
            }
        }
        total += count * 1000003ULL;
    }
    return total;
#elif defined(__aarch64__) && defined(__ARM_NEON)
    size_t n = (size_t)bench_black_box_u64(TEXT_LEN);
    uint64_t total = 0;
    const uint8_t bit_mask_arr[16] = {1, 2, 4, 8, 16, 32, 64, 128, 1, 2, 4, 8, 16, 32, 64, 128};
    const uint8x16_t bit_mask = vld1q_u8(bit_mask_arr);
    for (int p = 0; p < 16; p++) {
        const uint8_t *pat = (const uint8_t *)PATTERNS[p];
        size_t m = strlen(PATTERNS[p]);
        size_t last_off = m - 1;
        uint8x16_t vfirst = vdupq_n_u8(pat[0]);
        uint8x16_t vlast  = vdupq_n_u8(pat[last_off]);
        uint64_t count = 0;
        size_t limit = n - m + 1;
        size_t i = 0;
        for (; i + 64 <= limit; i += 64) {
            uint8x16_t e0 = vandq_u8(
                vceqq_u8(vld1q_u8(g_text + i), vfirst),
                vceqq_u8(vld1q_u8(g_text + i + last_off), vlast));
            uint8x16_t e1 = vandq_u8(
                vceqq_u8(vld1q_u8(g_text + i + 16), vfirst),
                vceqq_u8(vld1q_u8(g_text + i + 16 + last_off), vlast));
            uint8x16_t e2 = vandq_u8(
                vceqq_u8(vld1q_u8(g_text + i + 32), vfirst),
                vceqq_u8(vld1q_u8(g_text + i + 32 + last_off), vlast));
            uint8x16_t e3 = vandq_u8(
                vceqq_u8(vld1q_u8(g_text + i + 48), vfirst),
                vceqq_u8(vld1q_u8(g_text + i + 48 + last_off), vlast));
            uint8x16_t any = vorrq_u8(vorrq_u8(e0, e1), vorrq_u8(e2, e3));
            if (__builtin_expect(vmaxvq_u32(vreinterpretq_u32_u8(any)) != 0, 0)) {
                uint8x16_t p0 = vpaddq_u8(vandq_u8(e0, bit_mask), vandq_u8(e1, bit_mask));
                uint8x16_t p1 = vpaddq_u8(vandq_u8(e2, bit_mask), vandq_u8(e3, bit_mask));
                uint8x16_t p2 = vpaddq_u8(p0, p1);
                uint8x16_t p3 = vpaddq_u8(p2, p2);
                uint64_t mask64 = vgetq_lane_u64(vreinterpretq_u64_u8(p3), 0);
                while (mask64) {
                    unsigned bit = (unsigned)__builtin_ctzll(mask64);
                    mask64 &= mask64 - 1ULL;
                    size_t pos = i + bit;
                    if (memcmp(g_text + pos + 1, pat + 1, m - 2) == 0) {
                        count++;
                        total += (uint64_t)pos + 1ULL;
                    }
                }
            }
        }
        for (; i + 16 <= limit; i += 16) {
            uint8x16_t eq = vandq_u8(
                vceqq_u8(vld1q_u8(g_text + i), vfirst),
                vceqq_u8(vld1q_u8(g_text + i + last_off), vlast));
            if (vmaxvq_u32(vreinterpretq_u32_u8(eq)) != 0) {
                uint8x16_t t = vandq_u8(eq, bit_mask);
                uint32_t mask = (uint32_t)vaddv_u8(vget_low_u8(t)) | ((uint32_t)vaddv_u8(vget_high_u8(t)) << 8);
                while (mask) {
                    unsigned bit = (unsigned)__builtin_ctz(mask);
                    mask &= mask - 1u;
                    size_t pos = i + bit;
                    if (memcmp(g_text + pos + 1, pat + 1, m - 2) == 0) {
                        count++;
                        total += (uint64_t)pos + 1ULL;
                    }
                }
            }
        }
        for (; i < limit; i++) {
            if (g_text[i] == pat[0] && memcmp(g_text + i, pat, m) == 0) {
                count++;
                total += (uint64_t)i + 1ULL;
            }
        }
        total += count * 1000003ULL;
    }
    return total;
#else
    return bench_strsearch_idiomatic();
#endif
}

int main(void) {
    sort_init();
    text_init();
    bench_run("sort_u64", "idiomatic", bench_sort_u64_idiomatic, 15000000ULL, 15);
    bench_run("sort_u64", "optimized", bench_sort_u64_optimized, 15000000ULL, 15);
    bench_run("sort_u32", "idiomatic", bench_sort_u32_idiomatic, 15000000ULL, 15);
    bench_run("sort_u32", "optimized", bench_sort_u32_optimized, 15000000ULL, 15);
    bench_run("binary_search", "idiomatic", bench_bsearch_idiomatic, 15000000ULL, 15);
    bench_run("binary_search", "optimized", bench_bsearch_optimized, 15000000ULL, 15);
    bench_run("string_search", "idiomatic", bench_strsearch_idiomatic, 15000000ULL, 15);
    bench_run("string_search", "optimized", bench_strsearch_optimized, 15000000ULL, 15);
    return 0;
}

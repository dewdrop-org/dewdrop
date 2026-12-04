#include "bench_common.h"
#include <immintrin.h>

// ============================================================================
// 1. Sort 100,000 U64 keys (idiomatic comparison sort vs 8-pass LSD Radix Sort)
// ============================================================================
#define SORT_N 100000

static uint64_t g_src_u64[SORT_N];
static uint64_t g_work_u64[SORT_N];
static uint64_t g_tmp_u64[SORT_N];

static uint32_t g_src_u32[SORT_N];
static uint32_t g_work_u32[SORT_N];
static uint32_t g_tmp_u32[SORT_N];

static uint64_t g_sorted_u64[SORT_N];
static uint64_t g_queries_u64[SORT_N];

static void sort_init(void) {
    uint64_t st = 0x123456789ABCDEF0ULL;
    for (int i = 0; i < SORT_N; i++) {
        uint64_t v = splitmix64_next(&st);
        g_src_u64[i] = v;
        g_src_u32[i] = (uint32_t)v;
    }
    // Prepare sorted array + 50% hit / 50% miss queries for binary_search
    memcpy(g_sorted_u64, g_src_u64, sizeof(g_sorted_u64));
    // Sort using radix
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
    for (int i = 0; i < SORT_N; i++) {
        uint64_t r = splitmix64_next(&qst);
        if ((i & 1) == 0) g_queries_u64[i] = g_sorted_u64[r % SORT_N];
        else g_queries_u64[i] = r;
    }
}

static int cmp_u64(const void *a, const void *b) {
    uint64_t x = *(const uint64_t *)a, y = *(const uint64_t *)b;
    return (x > y) - (x < y);
}

static int cmp_u32(const void *a, const void *b) {
    uint32_t x = *(const uint32_t *)a, y = *(const uint32_t *)b;
    return (x > y) - (x < y);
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
    qsort(g_work_u64, (size_t)n, sizeof(uint64_t), cmp_u64);
    return hash_u64_arr(g_work_u64, n);
}

static uint64_t bench_sort_u64_optimized(void) {
    int n = (int)bench_black_box_u64(SORT_N);
    memcpy(g_work_u64, g_src_u64, (size_t)n * sizeof(uint64_t));
    uint32_t hist[8][256];
    memset(hist, 0, sizeof(hist));
    for (int i = 0; i < n; i++) {
        uint64_t v = g_work_u64[i];
        hist[0][v & 255]++; hist[1][(v >> 8) & 255]++;
        hist[2][(v >> 16) & 255]++; hist[3][(v >> 24) & 255]++;
        hist[4][(v >> 32) & 255]++; hist[5][(v >> 40) & 255]++;
        hist[6][(v >> 48) & 255]++; hist[7][(v >> 56) & 255]++;
    }
    uint64_t *src = g_work_u64, *dst = g_tmp_u64;
    for (int p = 0; p < 8; p++) {
        uint32_t *cnt = hist[p];
        uint32_t sum = 0;
        for (int b = 0; b < 256; b++) { uint32_t c = cnt[b]; cnt[b] = sum; sum += c; }
        int shift = p * 8;
        for (int i = 0; i < n; i++) {
            uint64_t v = src[i];
            dst[cnt[(v >> shift) & 255]++] = v;
        }
        uint64_t *t = src; src = dst; dst = t;
    }
    return hash_u64_arr(src, n);
}

// ============================================================================
// 2. Sort 100,000 U32 keys
// ============================================================================
static uint64_t bench_sort_u32_idiomatic(void) {
    int n = (int)bench_black_box_u64(SORT_N);
    memcpy(g_work_u32, g_src_u32, (size_t)n * sizeof(uint32_t));
    qsort(g_work_u32, (size_t)n, sizeof(uint32_t), cmp_u32);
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
    uint64_t acc = 0;
    for (int q = 0; q < n; q++) {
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
    uint64_t acc = 0;
    for (int q = 0; q < n; q++) {
        uint64_t target = g_queries_u64[q];
        size_t base = 0;
        size_t len = (size_t)n;
        while (len > 1) {
            size_t half = len >> 1;
            size_t mid = base + half;
            uint64_t v = g_sorted_u64[mid];
            __asm__("" : "+r"(base));
            base = (v <= target) ? mid : base;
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

static uint8_t g_text[TEXT_LEN + 64];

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
    memset(g_text + TEXT_LEN, 0, 64);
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
    size_t n = (size_t)bench_black_box_u64(TEXT_LEN);
    uint64_t total = 0;
    for (int p = 0; p < 16; p++) {
        const uint8_t *pat = (const uint8_t *)PATTERNS[p];
        size_t m = strlen(PATTERNS[p]);
        __m256i vfirst = _mm256_set1_epi8((char)pat[0]);
        __m256i vlast  = _mm256_set1_epi8((char)pat[m - 1]);
        uint64_t count = 0;
        size_t limit = n - m + 1;
        size_t i = 0;
        for (; i + 32 <= limit; i += 32) {
            __m256i c0 = _mm256_loadu_si256((const __m256i *)(g_text + i));
            __m256i c1 = _mm256_loadu_si256((const __m256i *)(g_text + i + m - 1));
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

// Wave C14 regression test:
// 1. Narrow integer (u8/i8/u16/i16 -> i32) ternary min/max if-conversion.
// 2. 64-bit pointer-address reassociation `base + (idx +/- c)` and `base + (inv + k)`.
// 3. `VEC_IDIOM_BITSCAN` (including AArch64 `rbit`/`clz`/`ands`/`madd`, popcount-only,
//    partial limit < 64, and signed-32 base wrap bailout).
// 4. Read-only callee (`memcmp`/`strlen`) LICM & OP_MEM_LOAD CSE preservation.
// 5. Dead-source 256-bit AVX2 rotate-left on x86-64.
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#ifdef __x86_64__
#include <immintrin.h>
#endif

static inline int c14_max(int a, int b) { return a > b ? a : b; }
static inline int c14_min(int a, int b) { return a < b ? a : b; }

static __attribute__((noinline)) int narrow_minmax_test(const uint16_t *u16, const int16_t *s16, int n) {
    int sum = 0;
    for (int i = 1; i < n - 1; i++) {
        int hi = c14_max(c14_max((int)u16[i - 1], (int)u16[i + 1]), (int)u16[i]);
        int lo = c14_min(c14_min((int)s16[i - 1], (int)s16[i + 1]), (int)s16[i]);
        sum += hi - lo;
    }
    return sum;
}

static __attribute__((noinline)) uint64_t addr_reassoc_test(const uint8_t *buf, size_t base_off, size_t n) {
    uint64_t acc = 0;
    for (size_t i = 1; i + 3 < n; i++) {
        if (buf[i] != buf[i + 1] && buf[i + 2] != buf[i + 3]) {
            acc += (uint64_t)buf[i - 1] + (uint64_t)buf[i + 1] + (uint64_t)buf[i + 2] + (uint64_t)buf[i + 3];
        }
    }
    for (size_t k = 0; k < 16; k++) {
        acc += (uint64_t)buf[base_off + k] * (k + 1);
    }
    return acc;
}

static __attribute__((noinline)) uint64_t bitscan_full_test(uint64_t x, int base) {
    uint64_t pop = 0, sum = 0;
    for (int b = 0; b < 64; b++) {
        if ((x >> b) & 1ULL) {
            pop++;
            sum += (uint64_t)(int64_t)(base + b);
        }
    }
    return pop * 1000003ULL + sum;
}

static __attribute__((noinline)) uint64_t bitscan_partial_test(uint64_t x) {
    uint64_t pop = 0;
    for (int b = 0; b < 37; b++) {
        if ((x >> b) & 1ULL) {
            pop++;
        }
    }
    return pop;
}

static __attribute__((noinline)) uint64_t ro_callee_cse_test(const char *a, const char *b, const int *vals, int n) {
    uint64_t acc = 0;
    for (int i = 0; i < n; i++) {
        int v0 = vals[0];
        int cmp = memcmp(a, b, 4);
        int v1 = vals[0];
        acc += (uint64_t)(v0 + v1 + (cmp == 0 ? 1 : 0));
    }
    return acc;
}

#ifdef __x86_64__
static __attribute__((noinline)) uint32_t avx2_rotl7_test(uint32_t seed) {
    __m256i v0 = _mm256_set1_epi32((int)seed);
    __m256i v1 = _mm256_set1_epi32((int)(seed + 1u));
    __m256i v2 = _mm256_set1_epi32((int)(seed + 2u));
    __m256i v3 = _mm256_set1_epi32((int)(seed + 3u));
    __m256i v4 = _mm256_set1_epi32((int)(seed + 4u));
    __m256i v5 = _mm256_set1_epi32((int)(seed + 5u));
    __m256i v6 = _mm256_set1_epi32((int)(seed + 6u));
    __m256i v7 = _mm256_set1_epi32((int)(seed + 7u));
    __m256i v8 = _mm256_set1_epi32((int)(seed + 8u));
    __m256i v9 = _mm256_set1_epi32((int)(seed + 9u));
    __m256i v10 = _mm256_set1_epi32((int)(seed + 10u));
    __m256i v11 = _mm256_set1_epi32((int)(seed + 11u));
    __m256i v12 = _mm256_set1_epi32((int)(seed + 12u));
    __m256i v13 = _mm256_set1_epi32((int)(seed + 13u));
    __m256i v14 = _mm256_set1_epi32((int)(seed + 14u));
    __m256i v15 = _mm256_set1_epi32((int)(seed + 15u));
    for (int r = 0; r < 4; r++) {
        __m256i t = _mm256_xor_si256(v0, v15);
        v0 = _mm256_or_si256(_mm256_slli_epi32(t, 7), _mm256_srli_epi32(t, 25));
        v1 = _mm256_add_epi32(v1, v0);
        __m256i t2 = _mm256_xor_si256(v2, v14);
        v2 = _mm256_or_si256(_mm256_slli_epi32(t2, 12), _mm256_srli_epi32(t2, 20));
        v3 = _mm256_add_epi32(v3, v2);
        v4 = _mm256_xor_si256(v4, v5); v6 = _mm256_add_epi32(v6, v7);
        v8 = _mm256_xor_si256(v8, v9); v10 = _mm256_add_epi32(v10, v11);
        v12 = _mm256_xor_si256(v12, v13); v14 = _mm256_add_epi32(v14, v1);
        v15 = _mm256_xor_si256(v15, v3);
    }
    __m256i acc = _mm256_xor_si256(
        _mm256_xor_si256(_mm256_xor_si256(v0, v1), _mm256_xor_si256(v2, v3)),
        _mm256_xor_si256(_mm256_xor_si256(v4, v6), _mm256_xor_si256(v8, v10)));
    acc = _mm256_xor_si256(acc, _mm256_xor_si256(_mm256_xor_si256(v12, v14), v15));
    uint32_t lanes[8];
    _mm256_storeu_si256((__m256i *)lanes, acc);
    return lanes[0];
}

static uint32_t scalar_rotl7_ref(uint32_t seed) {
    uint32_t v0 = seed, v1 = seed + 1u, v2 = seed + 2u, v3 = seed + 3u;
    uint32_t v4 = seed + 4u, v5 = seed + 5u, v6 = seed + 6u, v7 = seed + 7u;
    uint32_t v8 = seed + 8u, v9 = seed + 9u, v10 = seed + 10u, v11 = seed + 11u;
    uint32_t v12 = seed + 12u, v13 = seed + 13u, v14 = seed + 14u, v15 = seed + 15u;
    for (int r = 0; r < 4; r++) {
        uint32_t t = v0 ^ v15;
        v0 = (t << 7) | (t >> 25);
        v1 = v1 + v0;
        uint32_t t2 = v2 ^ v14;
        v2 = (t2 << 12) | (t2 >> 20);
        v3 = v3 + v2;
        v4 ^= v5; v6 += v7; v8 ^= v9; v10 += v11; v12 ^= v13; v14 += v1; v15 ^= v3;
    }
    return (((v0 ^ v1) ^ (v2 ^ v3)) ^ ((v4 ^ v6) ^ (v8 ^ v10))) ^ ((v12 ^ v14) ^ v15);
}
#endif

int main(void) {
    uint16_t u16[10] = { 10, 65000, 30, 500, 40000, 20, 65535, 0, 1234, 5 };
    int16_t  s16[10] = { -100, 50, -32768, 32767, -1, 0, -500, 200, -12, 7 };
    int exp_mm = 0;
    for (int i = 1; i < 9; i++) {
        int hi = u16[i - 1] > u16[i + 1] ? u16[i - 1] : u16[i + 1];
        if (u16[i] > hi) hi = u16[i];
        int lo = s16[i - 1] < s16[i + 1] ? s16[i - 1] : s16[i + 1];
        if (s16[i] < lo) lo = s16[i];
        exp_mm += hi - lo;
    }
    if (narrow_minmax_test(u16, s16, 10) != exp_mm) return 1;

    uint8_t buf[48];
    for (int i = 0; i < 48; i++) buf[i] = (uint8_t)((i * 29 + 7) & 255);
    uint64_t exp_ar = 0;
    for (size_t i = 1; i + 3 < 48; i++) {
        if (buf[i] != buf[i + 1] && buf[i + 2] != buf[i + 3]) {
            exp_ar += (uint64_t)buf[i - 1] + (uint64_t)buf[i + 1] + (uint64_t)buf[i + 2] + (uint64_t)buf[i + 3];
        }
    }
    for (size_t k = 0; k < 16; k++) exp_ar += (uint64_t)buf[12 + k] * (k + 1);
    if (addr_reassoc_test(buf, 12, 48) != exp_ar) return 2;

    if (bitscan_full_test(0ULL, 100) != 0ULL) return 3;
    // x = bits 0, 3, 63 -> pop = 3, sum = (10+0)+(10+3)+(10+63) = 96
    if (bitscan_full_test(1ULL | (1ULL << 3) | (1ULL << 63), 10) != 3ULL * 1000003ULL + 96ULL) return 4;
    // Signed negative base
    if (bitscan_full_test(1ULL | (1ULL << 5), -20) != 2ULL * 1000003ULL + (uint64_t)(-35LL)) return 5;
    // Signed 32-bit wrap bailout (base = INT32_MAX - 1, bit 2 wraps in i32!)
    uint64_t exp_wrap = 2ULL * 1000003ULL + (uint64_t)(int64_t)(0x7FFFFFFE) + (uint64_t)(int64_t)((int32_t)(0x7FFFFFFE + 2u));
    if (bitscan_full_test(1ULL | (1ULL << 2), 0x7FFFFFFE) != exp_wrap) return 6;
    if (bitscan_partial_test(0xFFFFFFFFFFFFFFFFULL) != 37ULL) return 7;
    if (bitscan_partial_test(1ULL << 40) != 0ULL) return 8;

    int vals[2] = { 17, 29 };
    if (ro_callee_cse_test("abcd", "abcd", vals, 10) != 350ULL) return 9;
    if (ro_callee_cse_test("abcd", "abce", vals, 10) != 340ULL) return 10;

#ifdef __x86_64__
    uint32_t r0 = avx2_rotl7_test(0x12345678u);
    uint32_t exp_rot = scalar_rotl7_ref(0x12345678u);
    if (r0 != exp_rot) return 11;
#endif

    puts("PASS");
    return 0;
}

#include <stdint.h>
#include <stdio.h>

#if defined(__x86_64__) && defined(__AVX2__)
#include <immintrin.h>

static inline __m256i rotl32_avx2(__m256i x, int n) {
    return _mm256_or_si256(_mm256_slli_epi32(x, n), _mm256_srli_epi32(x, 32 - n));
}
#endif

static uint64_t test_cmov_asm(uint64_t a, uint64_t b, uint64_t cur, uint64_t alt) {
    uint64_t base = cur;
#ifdef __x86_64__
    __asm__("cmp %2, %1\n\tcmovbe %3, %0"
            : "+r"(base)
            : "r"(a), "r"(b), "r"(alt)
            : "cc");
#else
    if (a <= b) base = alt;
#endif
    return base;
}

int main(void) {
    if (test_cmov_asm(3, 5, 10, 99) != 99) return 1;
    if (test_cmov_asm(5, 5, 10, 99) != 99) return 2;
    if (test_cmov_asm(7, 5, 10, 99) != 10) return 3;

#if defined(__x86_64__) && defined(__AVX2__)
    double da[4] = {1.5, 2.5, 3.5, 4.5};
    double db[4] = {2.0, 4.0, 6.0, 8.0};
    double dc[4] = {0.25, 0.5, 0.75, 1.0};
    double dout[4] = {0};
    __m256d va = _mm256_loadu_pd(da);
    __m256d vb = _mm256_loadu_pd(db);
    __m256d vc = _mm256_loadu_pd(dc);
    __m256d vf = _mm256_fmadd_pd(va, vb, vc);
    _mm256_storeu_pd(dout, vf);
    if (dout[0] != 3.25 || dout[1] != 10.5 || dout[2] != 21.75 || dout[3] != 37.0) return 4;

    uint32_t u4[4] = {10u, 20u, 30u, 40u};
    uint64_t p4[4] = {0};
    __m128i raw = _mm_loadu_si128((const __m128i *)u4);
    __m256i v64 = _mm256_cvtepu32_epi64(raw);
    __m256i s1 = _mm256_add_epi64(v64, _mm256_slli_si256(v64, 8));
    __m256i carry_lo = _mm256_permute4x64_epi64(s1, 0x55);
    __m256i carry_hi = _mm256_blend_epi32(_mm256_setzero_si256(), carry_lo, 0xF0);
    __m256i psum = _mm256_add_epi64(s1, carry_hi);
    _mm256_storeu_si256((__m256i *)p4, psum);
    if (p4[0] != 10ULL || p4[1] != 30ULL || p4[2] != 60ULL || p4[3] != 100ULL) return 5;

    uint32_t r_in[8] = {0x12345678u, 0x9abcdef0u, 1u, 2u, 3u, 4u, 5u, 6u};
    uint32_t r_out[8] = {0};
    __m256i rv = _mm256_loadu_si256((const __m256i *)r_in);
    rv = rotl32_avx2(rv, 16);
    rv = rotl32_avx2(rv, 12);
    rv = rotl32_avx2(rv, 8);
    rv = rotl32_avx2(rv, 7);
    _mm256_storeu_si256((__m256i *)r_out, rv);
    for (int i = 0; i < 8; i++) {
        uint32_t x = r_in[i];
        x = (x << 16) | (x >> 16);
        x = (x << 12) | (x >> 20);
        x = (x << 8) | (x >> 24);
        x = (x << 7) | (x >> 25);
        if (r_out[i] != x) return 6;
    }

    uint64_t ba[4] = {0xFF00ULL, 0x00FFULL, 0xF0F0ULL, 0x0F0FULL};
    uint64_t bb[4] = {0xFFFFULL, 0xFFFFULL, 0xFFFFULL, 0xFFFFULL};
    uint64_t bc[4] = {0};
    __m256i van = _mm256_andnot_si256(_mm256_loadu_si256((const __m256i *)ba),
                                      _mm256_loadu_si256((const __m256i *)bb));
    _mm256_storeu_si256((__m256i *)bc, van);
    if (bc[0] != 0x00FFULL || bc[1] != 0xFF00ULL || bc[2] != 0x0F0FULL || bc[3] != 0xF0F0ULL) return 7;

    /* Regression: folding _mm256_loadu_si256 (TY_I64X4) through OP_VEC_REINTERPRET into _mm256_cmpeq_epi8 (TY_U8X32)
       must emit vpcmpeqb, not vpcmpeqq. */
    uint8_t bytes32[32];
    for (int i = 0; i < 32; i++) bytes32[i] = 1u;
    bytes32[0] = 0u;
    bytes32[2] = 0u;
    bytes32[16] = 0u;
    bytes32[31] = 0u;
    __m256i vzero = _mm256_setzero_si256();
    uint32_t mask_eq = (uint32_t)_mm256_movemask_epi8(
        _mm256_cmpeq_epi8(_mm256_loadu_si256((const __m256i *)bytes32), vzero));
    if (mask_eq != ((1u << 0) | (1u << 2) | (1u << 16) | (1u << 31))) return 8;
#endif

    puts("ok");
    return 0;
}

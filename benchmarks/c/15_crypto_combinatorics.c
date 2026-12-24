#include "bench_common.h"
#ifdef __x86_64__
#include <immintrin.h>
#elif defined(__aarch64__) && defined(__ARM_NEON)
#include <arm_neon.h>
#endif

// Suite 15: BLAKE3, Interval Trees, Gorilla Compression & Combinatorics
// 1. blake3         (256 KiB = 256 chunks x 1024 B: scalar compress/round vs 8-chunk AVX2 / unrolled 7-round)
// 2. bedcov         (32768 sorted intervals + 32768 queries: AoS cgranges + hits buffer vs SoA fused left-spine query)
// 3. gorilla        (65536 (timestamp, f64) samples compress + decompress + verify: bit-by-bit vs 64-bit register buffer + clz/ctz)
// 4. fannkuch_redux (N = 8 -> 40320 permutations: clean stepper/flip vs fast-path swaps + unrolled rotations)

// ============================================================================
// 1. BLAKE3 (256 KiB = 256 chunks x 1024 B)
// ============================================================================
#define B3_CHUNKS 256u
#define B3_CHUNK_BYTES 1024u
#define B3_LEN (B3_CHUNKS * B3_CHUNK_BYTES)
#define B3_CHUNK_START 1u
#define B3_CHUNK_END   2u
#define B3_PARENT      4u
#define B3_ROOT        8u

static const uint32_t B3_IV[8] = {
    0x6a09e667u, 0xbb67ae85u, 0x3c6ef372u, 0xa54ff53au,
    0x510e527fu, 0x9b05688cu, 0x1f83d9abu, 0x5be0cd19u
};

static const uint32_t B3_PERM[16] = {
    2u, 6u, 3u, 10u, 7u, 0u, 4u, 13u, 1u, 11u, 12u, 5u, 9u, 14u, 15u, 8u
};

static const uint8_t B3_MSG_SCHED[7][16] = {
    {  0,  1,  2,  3,  4,  5,  6,  7,  8,  9, 10, 11, 12, 13, 14, 15 },
    {  2,  6,  3, 10,  7,  0,  4, 13,  1, 11, 12,  5,  9, 14, 15,  8 },
    {  3,  4, 10, 12, 13,  2,  7, 14,  6,  5,  9,  0, 11, 15,  8,  1 },
    { 10,  7, 12,  9, 14,  3, 13, 15,  4,  0, 11,  2,  5,  8,  1,  6 },
    { 12, 13,  9, 11, 15, 10, 14,  8,  7,  2,  5,  3,  0,  1,  6,  4 },
    {  9, 14, 11,  5,  8, 12, 15,  1, 13,  3,  0, 10,  2,  6,  4,  7 },
    { 11, 15,  5,  0,  1,  9,  8,  6, 14, 10,  2, 12,  3,  4,  7, 13 }
};

static uint8_t g_b3_msg[B3_LEN];
static uint32_t g_b3_cvs[B3_CHUNKS * 8u];

static void blake3_init(void) {
    uint64_t seed = 0ULL;
    for (uint32_t i = 0; i < B3_LEN; i += 8u) {
        uint64_t r = splitmix64_next(&seed);
        g_b3_msg[i + 0u] = (uint8_t)(r & 0xFFULL);
        g_b3_msg[i + 1u] = (uint8_t)((r >> 8) & 0xFFULL);
        g_b3_msg[i + 2u] = (uint8_t)((r >> 16) & 0xFFULL);
        g_b3_msg[i + 3u] = (uint8_t)((r >> 24) & 0xFFULL);
        g_b3_msg[i + 4u] = (uint8_t)((r >> 32) & 0xFFULL);
        g_b3_msg[i + 5u] = (uint8_t)((r >> 40) & 0xFFULL);
        g_b3_msg[i + 6u] = (uint8_t)((r >> 48) & 0xFFULL);
        g_b3_msg[i + 7u] = (uint8_t)((r >> 56) & 0xFFULL);
    }
}

static inline uint32_t b3_rotr32(uint32_t x, uint32_t n) {
    return (x >> n) | (x << (32u - n));
}

static inline uint64_t b3_digest_checksum(const uint32_t cv[8]) {
    uint64_t h0 = (uint64_t)cv[0] | ((uint64_t)cv[1] << 32);
    uint64_t h1 = (uint64_t)cv[2] | ((uint64_t)cv[3] << 32);
    uint64_t h2 = (uint64_t)cv[4] | ((uint64_t)cv[5] << 32);
    uint64_t h3 = (uint64_t)cv[6] | ((uint64_t)cv[7] << 32);
    return h0 ^ (h1 * 0x9e3779b97f4a7c15ULL) ^ (h2 * 0xbf58476d1ce4e5b9ULL) ^ (h3 * 0x94d049bb133111ebULL);
}

static inline void b3_g_idiom(uint32_t v[16], uint32_t a, uint32_t b, uint32_t c, uint32_t d, uint32_t x, uint32_t y) {
    v[a] += v[b] + x;
    v[d] = b3_rotr32(v[d] ^ v[a], 16u);
    v[c] += v[d];
    v[b] = b3_rotr32(v[b] ^ v[c], 12u);
    v[a] += v[b] + y;
    v[d] = b3_rotr32(v[d] ^ v[a], 8u);
    v[c] += v[d];
    v[b] = b3_rotr32(v[b] ^ v[c], 7u);
}

static void b3_compress_idiom(uint32_t cv[8], const uint32_t block[16], uint64_t counter, uint32_t len, uint32_t flags) {
    uint32_t v[16];
    for (uint32_t i = 0; i < 8u; i++) v[i] = cv[i];
    v[8] = B3_IV[0]; v[9] = B3_IV[1]; v[10] = B3_IV[2]; v[11] = B3_IV[3];
    v[12] = (uint32_t)counter;
    v[13] = (uint32_t)(counter >> 32);
    v[14] = len;
    v[15] = flags;

    uint32_t m[16];
    for (uint32_t i = 0; i < 16u; i++) m[i] = block[i];

    for (uint32_t round = 0; round < 7u; round++) {
        b3_g_idiom(v, 0u, 4u, 8u, 12u, m[0], m[1]);
        b3_g_idiom(v, 1u, 5u, 9u, 13u, m[2], m[3]);
        b3_g_idiom(v, 2u, 6u, 10u, 14u, m[4], m[5]);
        b3_g_idiom(v, 3u, 7u, 11u, 15u, m[6], m[7]);
        b3_g_idiom(v, 0u, 5u, 10u, 15u, m[8], m[9]);
        b3_g_idiom(v, 1u, 6u, 11u, 12u, m[10], m[11]);
        b3_g_idiom(v, 2u, 7u, 8u, 13u, m[12], m[13]);
        b3_g_idiom(v, 3u, 4u, 9u, 14u, m[14], m[15]);
        uint32_t perm[16];
        for (uint32_t i = 0; i < 16u; i++) perm[i] = m[B3_PERM[i]];
        for (uint32_t i = 0; i < 16u; i++) m[i] = perm[i];
    }
    for (uint32_t i = 0; i < 8u; i++) cv[i] = v[i] ^ v[i + 8u];
}

static uint64_t bench_blake3_idiomatic(void) {
    uint32_t *cvs = (uint32_t *)malloc(B3_CHUNKS * 8u * sizeof(uint32_t));
    for (uint32_t c = 0; c < B3_CHUNKS; c++) {
        uint32_t cv[8];
        for (uint32_t i = 0; i < 8u; i++) cv[i] = B3_IV[i];
        const uint8_t *chunk = g_b3_msg + c * B3_CHUNK_BYTES;
        for (uint32_t b = 0; b < 16u; b++) {
            const uint8_t *blk = chunk + b * 64u;
            uint32_t words[16];
            for (uint32_t i = 0; i < 16u; i++) {
                const uint8_t *w = blk + i * 4u;
                words[i] = (uint32_t)w[0]
                         | ((uint32_t)w[1] << 8)
                         | ((uint32_t)w[2] << 16)
                         | ((uint32_t)w[3] << 24);
            }
            uint32_t flags = (b == 0u ? B3_CHUNK_START : 0u) | (b == 15u ? B3_CHUNK_END : 0u);
            b3_compress_idiom(cv, words, (uint64_t)c, 64u, flags);
        }
        for (uint32_t i = 0; i < 8u; i++) cvs[c * 8u + i] = cv[i];
    }

    uint32_t count = B3_CHUNKS;
    while (count > 1u) {
        uint32_t half = count >> 1;
        uint32_t flags = B3_PARENT | (half == 1u ? B3_ROOT : 0u);
        for (uint32_t i = 0; i < half; i++) {
            uint32_t children[16];
            for (uint32_t k = 0; k < 8u; k++) children[k] = cvs[(2u * i) * 8u + k];
            for (uint32_t k = 0; k < 8u; k++) children[8u + k] = cvs[(2u * i + 1u) * 8u + k];
            uint32_t cv[8];
            for (uint32_t k = 0; k < 8u; k++) cv[k] = B3_IV[k];
            b3_compress_idiom(cv, children, 0ULL, 64u, flags);
            for (uint32_t k = 0; k < 8u; k++) cvs[i * 8u + k] = cv[k];
        }
        count = half;
    }

    uint64_t res = b3_digest_checksum(cvs);
    free(cvs);
    return res;
}

static inline void b3_g_ptr(uint32_t *a, uint32_t *b, uint32_t *c, uint32_t *d, uint32_t x, uint32_t y) {
    uint32_t va = *a, vb = *b, vc = *c, vd = *d;
    va = va + vb + x;
    vd = b3_rotr32(vd ^ va, 16u);
    vc = vc + vd;
    vb = b3_rotr32(vb ^ vc, 12u);
    va = va + vb + y;
    vd = b3_rotr32(vd ^ va, 8u);
    vc = vc + vd;
    vb = b3_rotr32(vb ^ vc, 7u);
    *a = va; *b = vb; *c = vc; *d = vd;
}

static inline void b3_compress_scalar_opt(
    uint32_t cv[8], const uint32_t m[16], uint32_t counter_lo, uint32_t counter_hi, uint32_t len, uint32_t flags
) {
    uint32_t v0 = cv[0], v1 = cv[1], v2 = cv[2], v3 = cv[3];
    uint32_t v4 = cv[4], v5 = cv[5], v6 = cv[6], v7 = cv[7];
    uint32_t v8 = B3_IV[0], v9 = B3_IV[1], v10 = B3_IV[2], v11 = B3_IV[3];
    uint32_t v12 = counter_lo, v13 = counter_hi, v14 = len, v15 = flags;

    for (uint32_t r = 0; r < 7u; r++) {
        const uint8_t *s = B3_MSG_SCHED[r];
        b3_g_ptr(&v0, &v4, &v8,  &v12, m[s[0]],  m[s[1]]);
        b3_g_ptr(&v1, &v5, &v9,  &v13, m[s[2]],  m[s[3]]);
        b3_g_ptr(&v2, &v6, &v10, &v14, m[s[4]],  m[s[5]]);
        b3_g_ptr(&v3, &v7, &v11, &v15, m[s[6]],  m[s[7]]);
        b3_g_ptr(&v0, &v5, &v10, &v15, m[s[8]],  m[s[9]]);
        b3_g_ptr(&v1, &v6, &v11, &v12, m[s[10]], m[s[11]]);
        b3_g_ptr(&v2, &v7, &v8,  &v13, m[s[12]], m[s[13]]);
        b3_g_ptr(&v3, &v4, &v9,  &v14, m[s[14]], m[s[15]]);
    }

    cv[0] = v0 ^ v8;  cv[1] = v1 ^ v9;  cv[2] = v2 ^ v10; cv[3] = v3 ^ v11;
    cv[4] = v4 ^ v12; cv[5] = v5 ^ v13; cv[6] = v6 ^ v14; cv[7] = v7 ^ v15;
}

#ifdef __x86_64__
static inline __m256i b3_rotr16_v8(__m256i x) {
#ifdef __DEWDROP__
    return _mm256_or_si256(_mm256_srli_epi32(x, 16), _mm256_slli_epi32(x, 16));
#else
    const __m256i mask = _mm256_setr_epi8(
        2, 3, 0, 1, 6, 7, 4, 5, 10, 11, 8, 9, 14, 15, 12, 13,
        2, 3, 0, 1, 6, 7, 4, 5, 10, 11, 8, 9, 14, 15, 12, 13
    );
    return _mm256_shuffle_epi8(x, mask);
#endif
}
static inline __m256i b3_rotr8_v8(__m256i x) {
#ifdef __DEWDROP__
    return _mm256_or_si256(_mm256_srli_epi32(x, 8), _mm256_slli_epi32(x, 24));
#else
    const __m256i mask = _mm256_setr_epi8(
        1, 2, 3, 0, 5, 6, 7, 4, 9, 10, 11, 8, 13, 14, 15, 12,
        1, 2, 3, 0, 5, 6, 7, 4, 9, 10, 11, 8, 13, 14, 15, 12
    );
    return _mm256_shuffle_epi8(x, mask);
#endif
}
static inline __m256i b3_rotr12_v8(__m256i x) {
    return _mm256_or_si256(_mm256_srli_epi32(x, 12), _mm256_slli_epi32(x, 20));
}
static inline __m256i b3_rotr7_v8(__m256i x) {
    return _mm256_or_si256(_mm256_srli_epi32(x, 7), _mm256_slli_epi32(x, 25));
}

static inline void b3_g_v8(__m256i *a, __m256i *b, __m256i *c, __m256i *d, __m256i x, __m256i y) {
    __m256i va = *a, vb = *b, vc = *c, vd = *d;
    va = _mm256_add_epi32(_mm256_add_epi32(va, vb), x);
    vd = b3_rotr16_v8(_mm256_xor_si256(vd, va));
    vc = _mm256_add_epi32(vc, vd);
    vb = b3_rotr12_v8(_mm256_xor_si256(vb, vc));
    va = _mm256_add_epi32(_mm256_add_epi32(va, vb), y);
    vd = b3_rotr8_v8(_mm256_xor_si256(vd, va));
    vc = _mm256_add_epi32(vc, vd);
    vb = b3_rotr7_v8(_mm256_xor_si256(vb, vc));
    *a = va; *b = vb; *c = vc; *d = vd;
}

static void b3_hash_8chunks_avx2(const uint8_t *base, uint32_t c0, uint32_t *out_cvs) {
    __m256i cv0 = _mm256_set1_epi32((int)B3_IV[0]);
    __m256i cv1 = _mm256_set1_epi32((int)B3_IV[1]);
    __m256i cv2 = _mm256_set1_epi32((int)B3_IV[2]);
    __m256i cv3 = _mm256_set1_epi32((int)B3_IV[3]);
    __m256i cv4 = _mm256_set1_epi32((int)B3_IV[4]);
    __m256i cv5 = _mm256_set1_epi32((int)B3_IV[5]);
    __m256i cv6 = _mm256_set1_epi32((int)B3_IV[6]);
    __m256i cv7 = _mm256_set1_epi32((int)B3_IV[7]);

    __m256i vc = _mm256_setr_epi32(
        (int)(c0 + 0u), (int)(c0 + 1u), (int)(c0 + 2u), (int)(c0 + 3u),
        (int)(c0 + 4u), (int)(c0 + 5u), (int)(c0 + 6u), (int)(c0 + 7u)
    );
    __m256i vzero = _mm256_setzero_si256();
    __m256i v64 = _mm256_set1_epi32(64);
    __m256i viv0 = _mm256_set1_epi32((int)B3_IV[0]);
    __m256i viv1 = _mm256_set1_epi32((int)B3_IV[1]);
    __m256i viv2 = _mm256_set1_epi32((int)B3_IV[2]);
    __m256i viv3 = _mm256_set1_epi32((int)B3_IV[3]);

    for (uint32_t b = 0; b < 16u; b++) {
        uint32_t off = b * 64u;
        uint32_t m_buf[16][8];
        for (uint32_t lane = 0; lane < 8u; lane++) {
            const uint8_t *p = base + lane * B3_CHUNK_BYTES + off;
            uint32_t tmp[16];
            memcpy(tmp, p, 64);
            for (uint32_t k = 0; k < 16u; k++) m_buf[k][lane] = tmp[k];
        }
        __m256i mv[16];
        for (uint32_t k = 0; k < 16u; k++) mv[k] = _mm256_loadu_si256((const __m256i *)m_buf[k]);

        uint32_t fl = (b == 0u ? B3_CHUNK_START : 0u) | (b == 15u ? B3_CHUNK_END : 0u);
        __m256i v0 = cv0, v1 = cv1, v2 = cv2, v3 = cv3;
        __m256i v4 = cv4, v5 = cv5, v6 = cv6, v7 = cv7;
        __m256i v8 = viv0, v9 = viv1, v10 = viv2, v11 = viv3;
        __m256i v12 = vc, v13 = vzero, v14 = v64, v15 = _mm256_set1_epi32((int)fl);

        for (uint32_t r = 0; r < 7u; r++) {
            const uint8_t *s = B3_MSG_SCHED[r];
            b3_g_v8(&v0, &v4, &v8,  &v12, mv[s[0]],  mv[s[1]]);
            b3_g_v8(&v1, &v5, &v9,  &v13, mv[s[2]],  mv[s[3]]);
            b3_g_v8(&v2, &v6, &v10, &v14, mv[s[4]],  mv[s[5]]);
            b3_g_v8(&v3, &v7, &v11, &v15, mv[s[6]],  mv[s[7]]);
            b3_g_v8(&v0, &v5, &v10, &v15, mv[s[8]],  mv[s[9]]);
            b3_g_v8(&v1, &v6, &v11, &v12, mv[s[10]], mv[s[11]]);
            b3_g_v8(&v2, &v7, &v8,  &v13, mv[s[12]], mv[s[13]]);
            b3_g_v8(&v3, &v4, &v9,  &v14, mv[s[14]], mv[s[15]]);
        }

        cv0 = _mm256_xor_si256(v0, v8);
        cv1 = _mm256_xor_si256(v1, v9);
        cv2 = _mm256_xor_si256(v2, v10);
        cv3 = _mm256_xor_si256(v3, v11);
        cv4 = _mm256_xor_si256(v4, v12);
        cv5 = _mm256_xor_si256(v5, v13);
        cv6 = _mm256_xor_si256(v6, v14);
        cv7 = _mm256_xor_si256(v7, v15);
    }

    uint32_t tmp[8][8];
    _mm256_storeu_si256((__m256i *)tmp[0], cv0);
    _mm256_storeu_si256((__m256i *)tmp[1], cv1);
    _mm256_storeu_si256((__m256i *)tmp[2], cv2);
    _mm256_storeu_si256((__m256i *)tmp[3], cv3);
    _mm256_storeu_si256((__m256i *)tmp[4], cv4);
    _mm256_storeu_si256((__m256i *)tmp[5], cv5);
    _mm256_storeu_si256((__m256i *)tmp[6], cv6);
    _mm256_storeu_si256((__m256i *)tmp[7], cv7);
    for (uint32_t lane = 0; lane < 8u; lane++) {
        for (uint32_t k = 0; k < 8u; k++) {
            out_cvs[lane * 8u + k] = tmp[k][lane];
        }
    }
}
#elif defined(__aarch64__) && defined(__ARM_NEON)
static inline uint32x4_t b3_rotr16_v4(uint32x4_t x) {
    return vreinterpretq_u32_u16(vrev32q_u16(vreinterpretq_u16_u32(x)));
}
static inline uint32x4_t b3_rotr8_v4(uint32x4_t x, uint8x16_t tbl) {
    return vreinterpretq_u32_u8(vqtbl1q_u8(vreinterpretq_u8_u32(x), tbl));
}
static inline uint32x4_t b3_rotr12_v4(uint32x4_t x) {
    return vsriq_n_u32(vshlq_n_u32(x, 20), x, 12);
}
static inline uint32x4_t b3_rotr7_v4(uint32x4_t x) {
    return vsriq_n_u32(vshlq_n_u32(x, 25), x, 7);
}
static inline void b3_transpose4x4_v4(
    uint32x4_t r0, uint32x4_t r1, uint32x4_t r2, uint32x4_t r3,
    uint32x4_t *o0, uint32x4_t *o1, uint32x4_t *o2, uint32x4_t *o3
) {
    uint32x4_t t0 = vtrn1q_u32(r0, r1);
    uint32x4_t t1 = vtrn2q_u32(r0, r1);
    uint32x4_t t2 = vtrn1q_u32(r2, r3);
    uint32x4_t t3 = vtrn2q_u32(r2, r3);
    *o0 = vreinterpretq_u32_u64(vtrn1q_u64(vreinterpretq_u64_u32(t0), vreinterpretq_u64_u32(t2)));
    *o1 = vreinterpretq_u32_u64(vtrn1q_u64(vreinterpretq_u64_u32(t1), vreinterpretq_u64_u32(t3)));
    *o2 = vreinterpretq_u32_u64(vtrn2q_u64(vreinterpretq_u64_u32(t0), vreinterpretq_u64_u32(t2)));
    *o3 = vreinterpretq_u32_u64(vtrn2q_u64(vreinterpretq_u64_u32(t1), vreinterpretq_u64_u32(t3)));
}
static inline void b3_g_v4(
    uint32x4_t *a, uint32x4_t *b, uint32x4_t *c, uint32x4_t *d,
    uint32x4_t x, uint32x4_t y, uint8x16_t rot8_tbl
) {
    uint32x4_t va = *a, vb = *b, vc = *c, vd = *d;
    va = vaddq_u32(vaddq_u32(va, vb), x);
    vd = b3_rotr16_v4(veorq_u32(vd, va));
    vc = vaddq_u32(vc, vd);
    vb = b3_rotr12_v4(veorq_u32(vb, vc));
    va = vaddq_u32(vaddq_u32(va, vb), y);
    vd = b3_rotr8_v4(veorq_u32(vd, va), rot8_tbl);
    vc = vaddq_u32(vc, vd);
    vb = b3_rotr7_v4(veorq_u32(vb, vc));
    *a = va; *b = vb; *c = vc; *d = vd;
}
static inline uint32x4_t b3_load_u32x4(const uint8_t *p) {
    uint32_t w[4];
    memcpy(w, p, 16);
    return vld1q_u32(w);
}

static void b3_hash_4chunks_neon(const uint8_t *base, uint32_t c0, uint32_t *out_cvs) {
    static const uint8_t rot8_arr[16] = {
        1, 2, 3, 0, 5, 6, 7, 4, 9, 10, 11, 8, 13, 14, 15, 12
    };
    const uint8x16_t rot8_tbl = vld1q_u8(rot8_arr);

    uint32x4_t cv0 = vdupq_n_u32(B3_IV[0]);
    uint32x4_t cv1 = vdupq_n_u32(B3_IV[1]);
    uint32x4_t cv2 = vdupq_n_u32(B3_IV[2]);
    uint32x4_t cv3 = vdupq_n_u32(B3_IV[3]);
    uint32x4_t cv4 = vdupq_n_u32(B3_IV[4]);
    uint32x4_t cv5 = vdupq_n_u32(B3_IV[5]);
    uint32x4_t cv6 = vdupq_n_u32(B3_IV[6]);
    uint32x4_t cv7 = vdupq_n_u32(B3_IV[7]);

    uint32_t vc_arr[4] = {c0, c0 + 1u, c0 + 2u, c0 + 3u};
    uint32x4_t vc = vld1q_u32(vc_arr);
    uint32x4_t vzero = vdupq_n_u32(0u);
    uint32x4_t v64 = vdupq_n_u32(64u);
    uint32x4_t viv0 = vdupq_n_u32(B3_IV[0]);
    uint32x4_t viv1 = vdupq_n_u32(B3_IV[1]);
    uint32x4_t viv2 = vdupq_n_u32(B3_IV[2]);
    uint32x4_t viv3 = vdupq_n_u32(B3_IV[3]);

    const uint8_t *p0 = base;
    const uint8_t *p1 = base + B3_CHUNK_BYTES;
    const uint8_t *p2 = base + 2u * B3_CHUNK_BYTES;
    const uint8_t *p3 = base + 3u * B3_CHUNK_BYTES;

    for (uint32_t b = 0; b < 16u; b++) {
        uint32_t off = b * 64u;
        uint32x4_t mv[16];
        b3_transpose4x4_v4(
            b3_load_u32x4(p0 + off), b3_load_u32x4(p1 + off),
            b3_load_u32x4(p2 + off), b3_load_u32x4(p3 + off),
            &mv[0], &mv[1], &mv[2], &mv[3]
        );
        b3_transpose4x4_v4(
            b3_load_u32x4(p0 + off + 16u), b3_load_u32x4(p1 + off + 16u),
            b3_load_u32x4(p2 + off + 16u), b3_load_u32x4(p3 + off + 16u),
            &mv[4], &mv[5], &mv[6], &mv[7]
        );
        b3_transpose4x4_v4(
            b3_load_u32x4(p0 + off + 32u), b3_load_u32x4(p1 + off + 32u),
            b3_load_u32x4(p2 + off + 32u), b3_load_u32x4(p3 + off + 32u),
            &mv[8], &mv[9], &mv[10], &mv[11]
        );
        b3_transpose4x4_v4(
            b3_load_u32x4(p0 + off + 48u), b3_load_u32x4(p1 + off + 48u),
            b3_load_u32x4(p2 + off + 48u), b3_load_u32x4(p3 + off + 48u),
            &mv[12], &mv[13], &mv[14], &mv[15]
        );

        uint32_t fl = (b == 0u ? B3_CHUNK_START : 0u) | (b == 15u ? B3_CHUNK_END : 0u);
        uint32x4_t v0 = cv0, v1 = cv1, v2 = cv2, v3 = cv3;
        uint32x4_t v4 = cv4, v5 = cv5, v6 = cv6, v7 = cv7;
        uint32x4_t v8 = viv0, v9 = viv1, v10 = viv2, v11 = viv3;
        uint32x4_t v12 = vc, v13 = vzero, v14 = v64, v15 = vdupq_n_u32(fl);

        for (uint32_t r = 0; r < 7u; r++) {
            const uint8_t *s = B3_MSG_SCHED[r];
            b3_g_v4(&v0, &v4, &v8,  &v12, mv[s[0]],  mv[s[1]],  rot8_tbl);
            b3_g_v4(&v1, &v5, &v9,  &v13, mv[s[2]],  mv[s[3]],  rot8_tbl);
            b3_g_v4(&v2, &v6, &v10, &v14, mv[s[4]],  mv[s[5]],  rot8_tbl);
            b3_g_v4(&v3, &v7, &v11, &v15, mv[s[6]],  mv[s[7]],  rot8_tbl);
            b3_g_v4(&v0, &v5, &v10, &v15, mv[s[8]],  mv[s[9]],  rot8_tbl);
            b3_g_v4(&v1, &v6, &v11, &v12, mv[s[10]], mv[s[11]], rot8_tbl);
            b3_g_v4(&v2, &v7, &v8,  &v13, mv[s[12]], mv[s[13]], rot8_tbl);
            b3_g_v4(&v3, &v4, &v9,  &v14, mv[s[14]], mv[s[15]], rot8_tbl);
        }

        cv0 = veorq_u32(v0, v8);
        cv1 = veorq_u32(v1, v9);
        cv2 = veorq_u32(v2, v10);
        cv3 = veorq_u32(v3, v11);
        cv4 = veorq_u32(v4, v12);
        cv5 = veorq_u32(v5, v13);
        cv6 = veorq_u32(v6, v14);
        cv7 = veorq_u32(v7, v15);
    }

    uint32x4_t o0_lo, o1_lo, o2_lo, o3_lo;
    uint32x4_t o0_hi, o1_hi, o2_hi, o3_hi;
    b3_transpose4x4_v4(cv0, cv1, cv2, cv3, &o0_lo, &o1_lo, &o2_lo, &o3_lo);
    b3_transpose4x4_v4(cv4, cv5, cv6, cv7, &o0_hi, &o1_hi, &o2_hi, &o3_hi);
    vst1q_u32(out_cvs, o0_lo);
    vst1q_u32(out_cvs + 4u, o0_hi);
    vst1q_u32(out_cvs + 8u, o1_lo);
    vst1q_u32(out_cvs + 12u, o1_hi);
    vst1q_u32(out_cvs + 16u, o2_lo);
    vst1q_u32(out_cvs + 20u, o2_hi);
    vst1q_u32(out_cvs + 24u, o3_lo);
    vst1q_u32(out_cvs + 28u, o3_hi);
}
#endif

static uint64_t bench_blake3_optimized(void) {
#ifdef __x86_64__
    for (uint32_t c = 0; c < B3_CHUNKS; c += 8u) {
        b3_hash_8chunks_avx2(g_b3_msg + c * B3_CHUNK_BYTES, c, g_b3_cvs + c * 8u);
    }
#elif defined(__aarch64__) && defined(__ARM_NEON)
    for (uint32_t c = 0; c < B3_CHUNKS; c += 4u) {
        b3_hash_4chunks_neon(g_b3_msg + c * B3_CHUNK_BYTES, c, g_b3_cvs + c * 8u);
    }
#else
    for (uint32_t c = 0; c < B3_CHUNKS; c++) {
        uint32_t cv[8];
        for (uint32_t i = 0; i < 8u; i++) cv[i] = B3_IV[i];
        const uint8_t *chunk = g_b3_msg + c * B3_CHUNK_BYTES;
        for (uint32_t b = 0; b < 16u; b++) {
            uint32_t words[16];
            memcpy(words, chunk + b * 64u, 64);
            uint32_t flags = (b == 0u ? B3_CHUNK_START : 0u) | (b == 15u ? B3_CHUNK_END : 0u);
            b3_compress_scalar_opt(cv, words, c, 0u, 64u, flags);
        }
        memcpy(g_b3_cvs + c * 8u, cv, 32);
    }
#endif

    uint32_t count = B3_CHUNKS;
    while (count > 1u) {
        uint32_t half = count >> 1;
        uint32_t flags = B3_PARENT | (half == 1u ? B3_ROOT : 0u);
        for (uint32_t i = 0; i < half; i++) {
            uint32_t cv[8];
            for (uint32_t k = 0; k < 8u; k++) cv[k] = B3_IV[k];
            b3_compress_scalar_opt(cv, g_b3_cvs + (2u * i) * 8u, 0u, 0u, 64u, flags);
            memcpy(g_b3_cvs + i * 8u, cv, 32);
        }
        count = half;
    }
    return b3_digest_checksum(g_b3_cvs);
}

// ============================================================================
// 2. Bedcov (cgranges augmented implicit interval tree, 32768 intervals + 32768 queries)
// ============================================================================
#define BED_N 32768u
#define BED_Q 32768u

typedef struct {
    uint32_t start;
    uint32_t end;
    uint32_t max;
} BedInterval;

static BedInterval g_bed_init[BED_N];
static uint32_t g_bed_starts[BED_N];
static uint32_t g_bed_ends[BED_N];
static uint32_t g_bed_maxes[BED_N];
static uint32_t g_bed_qstart[BED_Q];
static uint32_t g_bed_qend[BED_Q];

static void bedcov_init(void) {
    uint64_t seed = 11ULL;
    uint32_t cur = 0u;
    for (uint32_t i = 0; i < BED_N; i++) {
        uint64_t r0 = splitmix64_next(&seed);
        uint64_t r1 = splitmix64_next(&seed);
        cur += (uint32_t)(r0 >> 52);
        uint32_t len = (uint32_t)(r1 >> 50) + 1u;
        g_bed_init[i].start = cur;
        g_bed_init[i].end = cur + len;
        g_bed_init[i].max = 0u;
        g_bed_starts[i] = cur;
        g_bed_ends[i] = cur + len;
    }
    for (uint32_t j = 0; j < BED_Q; j++) {
        uint64_t r0 = splitmix64_next(&seed);
        uint64_t r1 = splitmix64_next(&seed);
        uint32_t s = (uint32_t)(r0 >> 38);
        uint32_t len = (uint32_t)(r1 >> 50) + 1u;
        g_bed_qstart[j] = s;
        g_bed_qend[j] = s + len;
    }
}

static inline uint32_t bed_max3(uint32_t a, uint32_t b, uint32_t c) {
    uint32_t m = a > b ? a : b;
    return m > c ? m : c;
}

typedef struct {
    uint32_t x;
    uint32_t k;
    uint32_t w;
} BedStackFrame;

static uint64_t bench_bedcov_idiomatic(void) {
    BedInterval *a = (BedInterval *)malloc(BED_N * sizeof(BedInterval));
    memcpy(a, g_bed_init, BED_N * sizeof(BedInterval));

    uint32_t last_i = 0u;
    uint32_t last = 0u;
    for (uint32_t i = 0; i < BED_N; i += 2u) {
        last_i = i;
        last = a[i].end;
        a[i].max = last;
    }
    uint32_t k = 1u;
    while ((1u << k) <= BED_N) {
        uint32_t half = 1u << (k - 1u);
        uint32_t step = half << 2;
        for (uint32_t i = (half << 1) - 1u; i < BED_N; i += step) {
            uint32_t right = (i + half < BED_N) ? a[i + half].max : last;
            a[i].max = bed_max3(a[i].end, a[i - half].max, right);
        }
        last_i = ((last_i >> k) & 1u) ? (last_i - half) : (last_i + half);
        if (last_i < BED_N && a[last_i].max > last) last = a[last_i].max;
        k++;
    }
    uint32_t root_k = k - 1u;
    uint32_t root_x = (1u << root_k) - 1u;

    uint32_t hit_cap = 256u;
    BedInterval *hits = (BedInterval *)malloc(hit_cap * sizeof(BedInterval));
    BedStackFrame stack[64];
    uint64_t overlaps = 0ULL;
    uint64_t covered = 0ULL;

    for (uint32_t j = 0; j < BED_Q; j++) {
        uint32_t qs = g_bed_qstart[j];
        uint32_t qe = g_bed_qend[j];
        uint32_t n_hits = 0u;
        uint32_t sp = 0u;
        stack[sp].x = root_x;
        stack[sp].k = root_k;
        stack[sp].w = 0u;
        sp++;

        while (sp > 0u) {
            sp--;
            BedStackFrame f = stack[sp];
            if (f.k <= 3u) {
                uint32_t first = (f.x >> f.k) << f.k;
                uint32_t past = first + (2u << f.k) - 1u;
                if (past > BED_N) past = BED_N;
                for (uint32_t i = first; i < past && a[i].start < qe; i++) {
                    if (qs < a[i].end) {
                        if (n_hits == hit_cap) {
                            hit_cap <<= 1;
                            hits = (BedInterval *)realloc(hits, hit_cap * sizeof(BedInterval));
                        }
                        hits[n_hits++] = a[i];
                    }
                }
            } else if (f.w == 0u) {
                uint32_t half = 1u << (f.k - 1u);
                stack[sp].x = f.x;
                stack[sp].k = f.k;
                stack[sp].w = 1u;
                sp++;
                uint32_t left = f.x - half;
                if (left >= BED_N || a[left].max > qs) {
                    stack[sp].x = left;
                    stack[sp].k = f.k - 1u;
                    stack[sp].w = 0u;
                    sp++;
                }
            } else if (f.x < BED_N && a[f.x].start < qe) {
                if (qs < a[f.x].end) {
                    if (n_hits == hit_cap) {
                        hit_cap <<= 1;
                        hits = (BedInterval *)realloc(hits, hit_cap * sizeof(BedInterval));
                    }
                    hits[n_hits++] = a[f.x];
                }
                uint32_t half = 1u << (f.k - 1u);
                stack[sp].x = f.x + half;
                stack[sp].k = f.k - 1u;
                stack[sp].w = 0u;
                sp++;
            }
        }

        overlaps += n_hits;
        if (n_hits > 0u) {
            uint32_t from = hits[0].start > qs ? hits[0].start : qs;
            uint32_t to = hits[0].end < qe ? hits[0].end : qe;
            for (uint32_t i = 1u; i < n_hits; i++) {
                uint32_t s = hits[i].start > qs ? hits[i].start : qs;
                uint32_t e = hits[i].end < qe ? hits[i].end : qe;
                if (s > to) {
                    covered += (uint64_t)(to - from);
                    from = s;
                    to = e;
                } else if (e > to) {
                    to = e;
                }
            }
            covered += (uint64_t)(to - from);
        }
    }

    free(hits);
    free(a);
    return (overlaps * 0x9e3779b97f4a7c15ULL) ^ covered;
}

static uint64_t bench_bedcov_optimized(void) {
    const uint32_t *restrict starts = g_bed_starts;
    const uint32_t *restrict ends = g_bed_ends;
    uint32_t *restrict maxes = g_bed_maxes;

    uint32_t last_i = 0u;
    uint32_t last = 0u;
    for (uint32_t i = 0; i < BED_N; i += 2u) {
        last_i = i;
        last = ends[i];
        maxes[i] = last;
    }
    uint32_t k = 1u;
    while ((1u << k) <= BED_N) {
        uint32_t half = 1u << (k - 1u);
        uint32_t step = half << 2;
        for (uint32_t i = (half << 1) - 1u; i < BED_N; i += step) {
            uint32_t right = (i + half < BED_N) ? maxes[i + half] : last;
            uint32_t m = ends[i];
            uint32_t lm = maxes[i - half];
            if (lm > m) m = lm;
            if (right > m) m = right;
            maxes[i] = m;
        }
        last_i = ((last_i >> k) & 1u) ? (last_i - half) : (last_i + half);
        if (last_i < BED_N && maxes[last_i] > last) last = maxes[last_i];
        k++;
    }
    uint32_t root_k = k - 1u;
    uint32_t root_x = (1u << root_k) - 1u;

    uint32_t st_x[32];
    uint32_t st_k[32];
    uint64_t overlaps = 0ULL;
    uint64_t covered = 0ULL;

    for (uint32_t j = 0; j < BED_Q; j++) {
        uint32_t qs = g_bed_qstart[j];
        uint32_t qe = g_bed_qend[j];
        uint32_t has_run = 0u;
        uint32_t from = 0u;
        uint32_t to = 0u;
        uint32_t sp = 0u;

        // Direct left-spine descent: only push right-continuation nodes when starts[x] < qe
        uint32_t x = root_x;
        uint32_t lk = root_k;
        for (;;) {
            while (lk > 3u) {
                uint32_t half = 1u << (lk - 1u);
                if (x < BED_N && starts[x] < qe) {
                    st_x[sp] = x;
                    st_k[sp] = lk;
                    sp++;
                }
                uint32_t left = x - half;
                if (left >= BED_N || maxes[left] > qs) {
                    x = left;
                    lk--;
                } else {
                    break;
                }
            }
            if (lk <= 3u) {
                uint32_t first = (x >> lk) << lk;
                uint32_t past = first + (2u << lk) - 1u;
                if (past > BED_N) past = BED_N;
                for (uint32_t i = first; i < past; i++) {
                    uint32_t si = starts[i];
                    if (si >= qe) break;
                    uint32_t ei = ends[i];
                    if (qs < ei) {
                        overlaps++;
                        uint32_t s = si > qs ? si : qs;
                        uint32_t e = ei < qe ? ei : qe;
                        if (!has_run) {
                            has_run = 1u;
                            from = s;
                            to = e;
                        } else if (s > to) {
                            covered += (uint64_t)(to - from);
                            from = s;
                            to = e;
                        } else if (e > to) {
                            to = e;
                        }
                    }
                }
            }

            // Pop deferred parent: emit parent interval x, then descend right child if needed
            uint32_t next_found = 0u;
            while (sp > 0u) {
                sp--;
                uint32_t px = st_x[sp];
                uint32_t pk = st_k[sp];
                uint32_t ei = ends[px];
                if (qs < ei) {
                    uint32_t si = starts[px];
                    overlaps++;
                    uint32_t s = si > qs ? si : qs;
                    uint32_t e = ei < qe ? ei : qe;
                    if (!has_run) {
                        has_run = 1u;
                        from = s;
                        to = e;
                    } else if (s > to) {
                        covered += (uint64_t)(to - from);
                        from = s;
                        to = e;
                    } else if (e > to) {
                        to = e;
                    }
                }
                uint32_t right = px + (1u << (pk - 1u));
                if (right >= BED_N || maxes[right] > qs) {
                    x = right;
                    lk = pk - 1u;
                    next_found = 1u;
                    break;
                }
            }
            if (!next_found) break;
        }
        if (has_run) covered += (uint64_t)(to - from);
    }

    return (overlaps * 0x9e3779b97f4a7c15ULL) ^ covered;
}

// ============================================================================
// 3. Gorilla Time-Series Compression (65536 (timestamp, f64) points)
// ============================================================================
#define GORILLA_N 65536u
#define GORILLA_WORDS (GORILLA_N * 2u + 8u)

static int64_t g_gor_times[GORILLA_N];
static uint64_t g_gor_vbits[GORILLA_N];
static uint64_t g_gor_words[GORILLA_WORDS];

static void gorilla_init(void) {
    uint64_t seed = 0ULL;
    int64_t t = 1700000000LL;
    int64_t eighths = 80000LL;
    for (uint32_t i = 0; i < GORILLA_N; i++) {
        uint64_t r = splitmix64_next(&seed);
        uint64_t rmod = r & 15ULL;
        if (rmod < 12ULL) {
            t += 60LL;
        } else if (rmod < 15ULL) {
            t += 40LL + (int64_t)((r >> 4) % 41ULL);
        } else {
            t += 60LL + (int64_t)((r >> 4) % 4000ULL);
        }
        uint64_t s = splitmix64_next(&seed);
        if ((s & 3ULL) != 0ULL) {
            eighths += (int64_t)((s >> 2) % 33ULL) - 16LL;
        }
        g_gor_times[i] = t;
        g_gor_vbits[i] = f64_to_bits((double)eighths * 0.125);
    }
}

typedef struct {
    uint64_t *words;
    size_t length;
} GorBits;

static inline void gor_put(GorBits *bits, uint64_t value, uint32_t width) {
    uint32_t offset = (uint32_t)(bits->length & 63u);
    uint32_t free_b = 64u - offset;
    size_t wi = bits->length >> 6;
    if (offset == 0u) bits->words[wi] = 0ULL;
    if (width <= free_b) {
        bits->words[wi] |= value << (free_b - width);
    } else {
        uint32_t rest = width - free_b;
        bits->words[wi] |= value >> rest;
        bits->words[wi + 1u] = value << (64u - rest);
    }
    bits->length += width;
}

static inline uint64_t gor_get(const uint64_t *words, size_t *pos, uint32_t width) {
    size_t p = *pos;
    uint32_t offset = (uint32_t)(p & 63u);
    uint32_t free_b = 64u - offset;
    size_t wi = p >> 6;
    *pos = p + width;
    uint64_t w0 = words[wi] << offset;
    if (width <= free_b) return w0 >> (64u - width);
    uint32_t rest = width - free_b;
    return ((w0 >> offset) << rest) | (words[wi + 1u] >> (64u - rest));
}

static inline void gor_put_delta(GorBits *bits, int64_t d) {
    if (d == 0LL) {
        gor_put(bits, 0ULL, 1u);
    } else if (d >= -63LL && d <= 64LL) {
        gor_put(bits, 2ULL, 2u);
        gor_put(bits, (uint64_t)d & 0x7fULL, 7u);
    } else if (d >= -255LL && d <= 256LL) {
        gor_put(bits, 6ULL, 3u);
        gor_put(bits, (uint64_t)d & 0x1ffULL, 9u);
    } else if (d >= -2047LL && d <= 2048LL) {
        gor_put(bits, 14ULL, 4u);
        gor_put(bits, (uint64_t)d & 0xfffULL, 12u);
    } else {
        gor_put(bits, 15ULL, 4u);
        gor_put(bits, (uint64_t)d & 0xffffffffULL, 32u);
    }
}

static inline int64_t gor_get_signed(const uint64_t *words, size_t *pos, uint32_t width) {
    int64_t field = (int64_t)gor_get(words, pos, width);
    int64_t half = 1LL << (width - 1u);
    return field > half ? field - (1LL << width) : field;
}

static inline int64_t gor_get_delta(const uint64_t *words, size_t *pos) {
    if (gor_get(words, pos, 1u) == 0ULL) return 0LL;
    if (gor_get(words, pos, 1u) == 0ULL) return gor_get_signed(words, pos, 7u);
    if (gor_get(words, pos, 1u) == 0ULL) return gor_get_signed(words, pos, 9u);
    if (gor_get(words, pos, 1u) == 0ULL) return gor_get_signed(words, pos, 12u);
    return gor_get_signed(words, pos, 32u);
}

static uint64_t bench_gorilla_idiomatic(void) {
    uint64_t *words = (uint64_t *)calloc(GORILLA_WORDS, sizeof(uint64_t));
    GorBits bits = { words, 0u };

    gor_put(&bits, (uint64_t)g_gor_times[0], 64u);
    gor_put(&bits, g_gor_vbits[0], 64u);
    int64_t prev_delta = 0LL;
    uint32_t win_lead = 64u;
    uint32_t win_trail = 64u;

    for (uint32_t i = 1u; i < GORILLA_N; i++) {
        int64_t next_delta = g_gor_times[i] - g_gor_times[i - 1u];
        gor_put_delta(&bits, next_delta - prev_delta);
        prev_delta = next_delta;

        uint64_t x = g_gor_vbits[i] ^ g_gor_vbits[i - 1u];
        if (x == 0ULL) {
            gor_put(&bits, 0ULL, 1u);
        } else {
            uint32_t lead = (uint32_t)__builtin_clzll(x);
            uint32_t trail = (uint32_t)__builtin_ctzll(x);
            if (lead > 31u) lead = 31u;
            if (lead >= win_lead && trail >= win_trail) {
                gor_put(&bits, 2ULL, 2u);
            } else {
                gor_put(&bits, 3ULL, 2u);
                gor_put(&bits, (uint64_t)lead, 5u);
                gor_put(&bits, (uint64_t)((64u - lead - trail) & 63u), 6u);
                win_lead = lead;
                win_trail = trail;
            }
            gor_put(&bits, x >> win_trail, 64u - win_lead - win_trail);
        }
    }

    int64_t *rt = (int64_t *)malloc(GORILLA_N * sizeof(int64_t));
    uint64_t *rv = (uint64_t *)malloc(GORILLA_N * sizeof(uint64_t));
    size_t pos = 0u;
    rt[0] = (int64_t)gor_get(words, &pos, 64u);
    uint64_t val = gor_get(words, &pos, 64u);
    rv[0] = val;
    int64_t delta = 0LL;
    win_lead = 0u;
    win_trail = 0u;

    for (uint32_t i = 1u; i < GORILLA_N; i++) {
        delta += gor_get_delta(words, &pos);
        rt[i] = rt[i - 1u] + delta;
        if (gor_get(words, &pos, 1u) != 0ULL) {
            if (gor_get(words, &pos, 1u) != 0ULL) {
                win_lead = (uint32_t)gor_get(words, &pos, 5u);
                uint32_t len = (uint32_t)gor_get(words, &pos, 6u);
                if (len == 0u) len = 64u;
                win_trail = 64u - win_lead - len;
            }
            val ^= gor_get(words, &pos, 64u - win_lead - win_trail) << win_trail;
        }
        rv[i] = val;
    }

    uint64_t chk = 0ULL;
    uint32_t ok = 1u;
    for (uint32_t i = 0; i < GORILLA_N; i++) {
        if (rt[i] != g_gor_times[i] || rv[i] != g_gor_vbits[i]) ok = 0u;
        chk += (uint64_t)rt[i] ^ rv[i];
    }
    uint64_t bit_len = (uint64_t)bits.length;
    free(rv);
    free(rt);
    free(words);
    return ok ? (chk ^ (bit_len * 0x9e3779b97f4a7c15ULL)) : 0ULL;
}

typedef struct {
    uint64_t *words;
    size_t wi;
    uint64_t buf;
    uint32_t free_b;
} GorWriter;

static inline void gor_w_put(GorWriter *w, uint64_t v, uint32_t width) {
    uint32_t fb = w->free_b;
    if (width < fb) {
        fb -= width;
        w->buf |= v << fb;
        w->free_b = fb;
    } else if (width == fb) {
        w->words[w->wi++] = w->buf | v;
        w->buf = 0ULL;
        w->free_b = 64u;
    } else {
        uint32_t rem = width - fb;
        w->words[w->wi++] = w->buf | (v >> rem);
        fb = 64u - rem;
        w->buf = v << fb;
        w->free_b = fb;
    }
}

typedef struct {
    const uint64_t *words;
    size_t ri;
    uint64_t buf;
    uint32_t avail;
} GorReader;

static inline uint64_t gor_r_get(GorReader *r, uint32_t width) {
    uint32_t av = r->avail;
    uint64_t b = r->buf;
    if (width < av) {
        uint64_t res = b >> (64u - width);
        r->buf = b << width;
        r->avail = av - width;
        return res;
    } else if (width == av) {
        uint64_t res = b >> (64u - width);
        r->buf = r->words[r->ri++];
        r->avail = 64u;
        return res;
    } else {
        uint32_t rem = width - av;
        uint64_t hi = b >> (64u - width);
        uint64_t nw = r->words[r->ri++];
        r->buf = nw << rem;
        r->avail = 64u - rem;
        return hi | (nw >> (64u - rem));
    }
}

static uint64_t bench_gorilla_optimized(void) {
    const int64_t *restrict times = g_gor_times;
    const uint64_t *restrict vbits = g_gor_vbits;
    uint64_t *restrict words = g_gor_words;

    words[0] = (uint64_t)times[0];
    words[1] = vbits[0];
    GorWriter gw = { words, 2u, 0ULL, 64u };

    int64_t prev_t = times[0];
    uint64_t prev_v = vbits[0];
    int64_t prev_delta = 0LL;
    uint32_t win_lead = 64u;
    uint32_t win_trail = 64u;

    for (uint32_t i = 1u; i < GORILLA_N; i++) {
        int64_t cur_t = times[i];
        int64_t next_delta = cur_t - prev_t;
        int64_t d = next_delta - prev_delta;
        prev_t = cur_t;
        prev_delta = next_delta;

        if (d == 0LL) {
            if (gw.free_b > 1u) {
                gw.free_b -= 1u;
            } else {
                words[gw.wi++] = gw.buf;
                gw.buf = 0ULL;
                gw.free_b = 64u;
            }
        } else if (d >= -63LL && d <= 64LL) {
            gor_w_put(&gw, (2ULL << 7) | ((uint64_t)d & 0x7fULL), 9u);
        } else if (d >= -255LL && d <= 256LL) {
            gor_w_put(&gw, (6ULL << 9) | ((uint64_t)d & 0x1ffULL), 12u);
        } else if (d >= -2047LL && d <= 2048LL) {
            gor_w_put(&gw, (14ULL << 12) | ((uint64_t)d & 0xfffULL), 16u);
        } else {
            gor_w_put(&gw, (15ULL << 32) | ((uint64_t)d & 0xffffffffULL), 36u);
        }

        uint64_t cur_v = vbits[i];
        uint64_t x = cur_v ^ prev_v;
        prev_v = cur_v;
        if (x == 0ULL) {
            if (gw.free_b > 1u) {
                gw.free_b -= 1u;
            } else {
                words[gw.wi++] = gw.buf;
                gw.buf = 0ULL;
                gw.free_b = 64u;
            }
        } else {
            uint32_t lead = (uint32_t)__builtin_clzll(x);
            uint32_t trail = (uint32_t)__builtin_ctzll(x);
            if (lead > 31u) lead = 31u;
            if (lead >= win_lead && trail >= win_trail) {
                gor_w_put(&gw, 2ULL, 2u);
            } else {
                uint32_t mlen = (64u - lead - trail) & 63u;
                gor_w_put(&gw, (3ULL << 11) | ((uint64_t)lead << 6) | (uint64_t)mlen, 13u);
                win_lead = lead;
                win_trail = trail;
            }
            gor_w_put(&gw, x >> win_trail, 64u - win_lead - win_trail);
        }
    }

    uint64_t bit_len = (uint64_t)gw.wi * 64ULL + (uint64_t)(64u - gw.free_b);
    if (gw.free_b < 64u) words[gw.wi++] = gw.buf;
    words[gw.wi] = 0ULL;
    words[gw.wi + 1u] = 0ULL;

    int64_t rt = (int64_t)words[0];
    uint64_t rv = words[1];
    uint32_t ok = (rt == times[0] && rv == vbits[0]) ? 1u : 0u;
    uint64_t chk = (uint64_t)rt ^ rv;

    GorReader gr = { words, 3u, words[2], 64u };
    int64_t delta = 0LL;
    win_lead = 0u;
    win_trail = 0u;

    for (uint32_t i = 1u; i < GORILLA_N; i++) {
        if (gor_r_get(&gr, 1u) != 0ULL) {
            int64_t dod;
            if (gor_r_get(&gr, 1u) == 0ULL) {
                int64_t sf = (int64_t)gor_r_get(&gr, 7u);
                dod = sf > 64LL ? sf - 128LL : sf;
            } else if (gor_r_get(&gr, 1u) == 0ULL) {
                int64_t sf = (int64_t)gor_r_get(&gr, 9u);
                dod = sf > 256LL ? sf - 512LL : sf;
            } else if (gor_r_get(&gr, 1u) == 0ULL) {
                int64_t sf = (int64_t)gor_r_get(&gr, 12u);
                dod = sf > 2048LL ? sf - 4096LL : sf;
            } else {
                int64_t sf = (int64_t)gor_r_get(&gr, 32u);
                dod = sf > 2147483648LL ? sf - 4294967296LL : sf;
            }
            delta += dod;
        }
        rt += delta;

        if (gor_r_get(&gr, 1u) != 0ULL) {
            if (gor_r_get(&gr, 1u) != 0ULL) {
                uint64_t hdr = gor_r_get(&gr, 11u);
                win_lead = (uint32_t)(hdr >> 6);
                uint32_t len = (uint32_t)(hdr & 63ULL);
                if (len == 0u) len = 64u;
                win_trail = 64u - win_lead - len;
            }
            rv ^= gor_r_get(&gr, 64u - win_lead - win_trail) << win_trail;
        }

        if (rt != times[i] || rv != vbits[i]) ok = 0u;
        chk += (uint64_t)rt ^ rv;
    }

    return ok ? (chk ^ (bit_len * 0x9e3779b97f4a7c15ULL)) : 0ULL;
}

// ============================================================================
// 4. Fannkuch-Redux (N = 8 -> 40,320 permutations)
// ============================================================================
static uint64_t bench_fannkuch_idiomatic(void) {
    uint32_t n = (uint32_t)bench_black_box_u64(8ULL);
    uint32_t order[16];
    uint32_t turns[16];
    uint32_t perm[16];
    for (uint32_t i = 0; i < n; i++) {
        order[i] = i;
        turns[i] = 0u;
    }

    int64_t checksum = 0LL;
    uint32_t max_flips = 0u;
    uint64_t index = 0ULL;

    for (;;) {
        for (uint32_t i = 0; i < n; i++) perm[i] = order[i];
        uint32_t flips = 0u;
        uint32_t first;
        while ((first = perm[0]) != 0u) {
            uint32_t lo = 0u;
            uint32_t hi = first;
            while (lo < hi) {
                uint32_t t = perm[lo];
                perm[lo] = perm[hi];
                perm[hi] = t;
                lo++;
                hi--;
            }
            flips++;
        }
        if ((index & 1ULL) == 0ULL) checksum += (int64_t)flips;
        else checksum -= (int64_t)flips;
        if (flips > max_flips) max_flips = flips;
        index++;

        uint32_t done = 1u;
        for (uint32_t i = 1u; i < n; i++) {
            uint32_t f = order[0];
            for (uint32_t j = 0; j < i; j++) order[j] = order[j + 1u];
            order[i] = f;
            turns[i]++;
            if (turns[i] <= i) {
                done = 0u;
                break;
            }
            turns[i] = 0u;
        }
        if (done) break;
    }
    return ((uint64_t)max_flips << 32) ^ ((uint64_t)checksum & 0xFFFFFFFFULL);
}

static uint64_t bench_fannkuch_optimized(void) {
    uint32_t n = (uint32_t)bench_black_box_u64(8ULL);
    uint8_t order[16];
    uint8_t turns[16];
    uint8_t p[16];
    for (uint32_t i = 0; i < n; i++) {
        order[i] = (uint8_t)i;
        turns[i] = 0u;
    }

    int64_t checksum = 0LL;
    uint32_t max_flips = 0u;
    uint32_t sign = 0u;

    for (;;) {
        uint32_t f0 = order[0];
        uint32_t flips = 0u;
        if (f0 != 0u) {
            if (order[f0] == 0u) {
                flips = 1u;
            } else {
                for (uint32_t i = 0; i < n; i++) p[i] = order[i];
                uint32_t k = f0;
                do {
                    uint8_t nxt = p[k];
                    p[k] = (uint8_t)k;
                    if (k > 2u) {
                        uint32_t lo = 1u;
                        uint32_t hi = k - 1u;
                        do {
                            uint8_t t = p[lo];
                            p[lo] = p[hi];
                            p[hi] = t;
                            lo++;
                            hi--;
                        } while (lo < hi);
                    }
                    k = nxt;
                    flips++;
                } while (p[k] != 0u);
                flips++;
            }
            if (sign == 0u) checksum += (int64_t)flips;
            else checksum -= (int64_t)flips;
            if (flips > max_flips) max_flips = flips;
        }
        sign ^= 1u;

        if (turns[1] == 0u) {
            uint8_t t = order[0];
            order[0] = order[1];
            order[1] = t;
            turns[1] = 1u;
            continue;
        }
        uint8_t t0 = order[0];
        order[0] = order[1];
        order[1] = t0;
        turns[1] = 0u;

        uint8_t a0 = order[0];
        order[0] = order[1];
        order[1] = order[2];
        order[2] = a0;
        turns[2]++;
        if (turns[2] <= 2u) continue;
        turns[2] = 0u;

        uint32_t done = 1u;
        for (uint32_t i = 3u; i < n; i++) {
            uint8_t f = order[0];
            for (uint32_t j = 0; j < i; j++) order[j] = order[j + 1u];
            order[i] = f;
            turns[i]++;
            if (turns[i] <= i) {
                done = 0u;
                break;
            }
            turns[i] = 0u;
        }
        if (done) break;
    }
    return ((uint64_t)max_flips << 32) ^ ((uint64_t)checksum & 0xFFFFFFFFULL);
}

int main(void) {
    blake3_init();
    bedcov_init();
    gorilla_init();

    bench_run("blake3", "idiomatic", bench_blake3_idiomatic, 15000000ULL, 15);
    bench_run("blake3", "optimized", bench_blake3_optimized, 15000000ULL, 15);
    bench_run("bedcov", "idiomatic", bench_bedcov_idiomatic, 15000000ULL, 15);
    bench_run("bedcov", "optimized", bench_bedcov_optimized, 15000000ULL, 15);
    bench_run("gorilla", "idiomatic", bench_gorilla_idiomatic, 15000000ULL, 15);
    bench_run("gorilla", "optimized", bench_gorilla_optimized, 15000000ULL, 15);
    bench_run("fannkuch_redux", "idiomatic", bench_fannkuch_idiomatic, 15000000ULL, 15);
    bench_run("fannkuch_redux", "optimized", bench_fannkuch_optimized, 15000000ULL, 15);
    return 0;
}

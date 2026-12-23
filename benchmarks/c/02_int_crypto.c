#include "bench_common.h"
#ifdef __x86_64__
#include <immintrin.h>
#elif defined(__aarch64__) && defined(__ARM_NEON)
#include <arm_neon.h>
#endif

// ============================================================================
// 1. Prime Sieve up to N = 1,000,000
// ============================================================================
#define SIEVE_N 1000000

static uint64_t bench_sieve_idiomatic(void) {
    uint32_t n = (uint32_t)bench_black_box_u64(SIEVE_N);
    uint8_t *comp = (uint8_t *)calloc((size_t)n + 1, 1);
    for (uint32_t p = 2; p * p <= n; p++) {
        if (!comp[p]) {
            for (uint32_t m = p * p; m <= n; m += p) comp[m] = 1;
        }
    }
    uint64_t sum = 0;
    for (uint32_t i = 2; i <= n; i++) {
        if (!comp[i]) sum += i;
    }
    free(comp);
    return sum;
}

static uint64_t bench_sieve_optimized(void) {
    uint32_t n = (uint32_t)bench_black_box_u64(SIEVE_N);
    uint32_t limit = (uint32_t)sqrt((double)n) + 1;
    uint8_t small[1024];
    memset(small, 0, sizeof(small));
    uint32_t primes[256];
    uint32_t nprimes = 0;
    for (uint32_t p = 3; p <= limit; p += 2) {
        if (!small[p]) {
            if (p > 7) primes[nprimes++] = p;
            for (uint32_t m = p * p; m <= limit; m += 2 * p) small[m] = 1;
        }
    }
    // {3, 5, 7} wheel pre-sieve: period = 105 bytes, padded by 32 bytes for AVX2 copies
    uint8_t wheel[105 + 32];
    memset(wheel, 0, 105);
    for (uint32_t i = 0; i < 105; i += 3) wheel[i] = 1;
    for (uint32_t i = 1; i < 105; i += 5) wheel[i] = 1;
    for (uint32_t i = 2; i < 105; i += 7) wheel[i] = 1;
    memcpy(wheel + 105, wheel, 32);

    // 32 KiB L1-segmented odd-byte sieve
    const uint32_t SEG_BYTES = 32736;
    uint8_t seg[32768];
#ifdef __x86_64__
    const __m256i vzero = _mm256_setzero_si256();
#elif defined(__aarch64__) && defined(__ARM_NEON)
    const uint8x16_t vzero = vdupq_n_u8(0);
    const uint8_t bit_mask_arr[16] = {1, 2, 4, 8, 16, 32, 64, 128, 1, 2, 4, 8, 16, 32, 64, 128};
    const uint8x16_t bit_mask = vld1q_u8(bit_mask_arr);
#endif
    uint64_t sum = 17; // 2 + 3 + 5 + 7
    uint32_t max_odd_idx = (n - 1) >> 1; // odd number = 2*idx + 1
    uint32_t wpos = 0;

    for (uint32_t low = 1; low <= max_odd_idx; low += SEG_BYTES) {
        uint32_t high = low + SEG_BYTES - 1;
        if (high > max_odd_idx) high = max_odd_idx;
        uint32_t seg_len = high - low + 1;
        uint32_t fill_len = (seg_len + 31u) & ~31u;
        uint32_t wp = wpos;
        for (uint32_t i = 0; i < fill_len; i += 32) {
#ifdef __x86_64__
            _mm256_storeu_si256((__m256i *)(seg + i), _mm256_loadu_si256((const __m256i *)(wheel + wp)));
#elif defined(__aarch64__) && defined(__ARM_NEON)
            vst1q_u8(seg + i, vld1q_u8(wheel + wp));
            vst1q_u8(seg + i + 16, vld1q_u8(wheel + wp + 16));
#else
            memcpy(seg + i, wheel + wp, 32);
#endif
            wp += 32;
            if (wp >= 105) wp -= 105;
        }
        wpos = (wpos + seg_len) % 105;

        uint32_t seg_val_lo = (low << 1) + 1;
        uint32_t seg_val_hi = (high << 1) + 1;
        for (uint32_t pi = 0; pi < nprimes; pi++) {
            uint32_t p = primes[pi];
            uint32_t start = p * p;
            if (start > seg_val_hi) break;
            if (start < seg_val_lo) {
                uint32_t rem = seg_val_lo % p;
                start = rem == 0 ? seg_val_lo : seg_val_lo + (p - rem);
                if ((start & 1u) == 0) start += p;
            }
            uint32_t idx = (start - seg_val_lo) >> 1;
            uint32_t p2 = p << 1, p3 = p2 + p, p4 = p << 2;
            while (idx + p3 < seg_len) {
                seg[idx] = 1;
                seg[idx + p] = 1;
                seg[idx + p2] = 1;
                seg[idx + p3] = 1;
                idx += p4;
            }
            while (idx < seg_len) {
                seg[idx] = 1;
                idx += p;
            }
        }
        uint32_t i = 0;
#ifdef __x86_64__
        uint32_t full = seg_len & ~31u;
        for (; i < full; i += 32) {
            uint32_t m = (uint32_t)_mm256_movemask_epi8(
                _mm256_cmpeq_epi8(_mm256_loadu_si256((const __m256i *)(seg + i)), vzero));
            if (m) {
                uint64_t base_val = (uint64_t)(seg_val_lo + (i << 1));
                while (m) {
                    sum += base_val + ((uint64_t)__builtin_ctz(m) << 1);
                    m &= m - 1;
                }
            }
        }
#elif defined(__aarch64__) && defined(__ARM_NEON)
        uint32_t full = seg_len & ~31u;
        for (; i < full; i += 32) {
            uint8x16_t eq0 = vceqq_u8(vld1q_u8(seg + i), vzero);
            uint8x16_t eq1 = vceqq_u8(vld1q_u8(seg + i + 16), vzero);
            uint8x16_t p0 = vpaddq_u8(vandq_u8(eq0, bit_mask), vandq_u8(eq1, bit_mask));
            uint8x16_t p1 = vpaddq_u8(p0, p0);
            uint8x16_t p2 = vpaddq_u8(p1, p1);
            uint32_t m = vgetq_lane_u32(vreinterpretq_u32_u8(p2), 0);
            if (m) {
                uint64_t base_val = (uint64_t)(seg_val_lo + (i << 1));
                while (m) {
                    sum += base_val + ((uint64_t)__builtin_ctz(m) << 1);
                    m &= m - 1;
                }
            }
        }
#endif
        for (; i < seg_len; i++) {
            if (seg[i] == 0) sum += (uint64_t)(seg_val_lo + (i << 1));
        }
    }
    return sum;
}

// ============================================================================
// 2. SHA-256 on 256 KiB deterministic buffer
// ============================================================================
#define SHA_LEN 262144

static uint8_t g_sha_buf[SHA_LEN];

static const uint32_t SHA256_K[64] = {
    0x428a2f98u,0x71374491u,0xb5c0fbcfu,0xe9b5dba5u,0x3956c25bu,0x59f111f1u,0x923f82a4u,0xab1c5ed5u,
    0xd807aa98u,0x12835b01u,0x243185beu,0x550c7dc3u,0x72be5d74u,0x80deb1feu,0x9bdc06a7u,0xc19bf174u,
    0xe49b69c1u,0xefbe4786u,0x0fc19dc6u,0x240ca1ccu,0x2de92c6fu,0x4a7484aau,0x5cb0a9dcu,0x76f988dau,
    0x983e5152u,0xa831c66du,0xb00327c8u,0xbf597fc7u,0xc6e00bf3u,0xd5a79147u,0x06ca6351u,0x14292967u,
    0x27b70a85u,0x2e1b2138u,0x4d2c6dfcu,0x53380d13u,0x650a7354u,0x766a0abbu,0x81c2c92eu,0x92722c85u,
    0xa2bfe8a1u,0xa81a664bu,0xc24b8b70u,0xc76c51a3u,0xd192e819u,0xd6990624u,0xf40e3585u,0x106aa070u,
    0x19a4c116u,0x1e376c08u,0x2748774cu,0x34b0bcb5u,0x391c0cb3u,0x4ed8aa4au,0x5b9cca4fu,0x682e6ff3u,
    0x748f82eeu,0x78a5636fu,0x84c87814u,0x8cc70208u,0x90befffau,0xa4506cebu,0xbef9a3f7u,0xc67178f2u
};

static inline uint32_t rotr32(uint32_t x, unsigned n) { return (x >> n) | (x << (32u - n)); }

static void sha_init_buf(void) {
    for (uint32_t i = 0; i < SHA_LEN; i++) {
        g_sha_buf[i] = (uint8_t)(((i * 131u + 17u) ^ (i >> 3)) & 255u);
    }
}

static uint64_t bench_sha256_idiomatic(void) {
    uint32_t len = (uint32_t)bench_black_box_u64(SHA_LEN);
    uint32_t h0 = 0x6a09e667u, h1 = 0xbb67ae85u, h2 = 0x3c6ef372u, h3 = 0xa54ff53au;
    uint32_t h4 = 0x510e527fu, h5 = 0x9b05688cu, h6 = 0x1f83d9abu, h7 = 0x5be0cd19u;
    uint32_t w[64];

    for (uint32_t off = 0; off < len; off += 64) {
        const uint8_t *p = &g_sha_buf[off];
        for (int i = 0; i < 16; i++) {
            w[i] = ((uint32_t)p[i * 4] << 24) | ((uint32_t)p[i * 4 + 1] << 16) |
                   ((uint32_t)p[i * 4 + 2] << 8) | (uint32_t)p[i * 4 + 3];
        }
        for (int i = 16; i < 64; i++) {
            uint32_t s0 = rotr32(w[i - 15], 7) ^ rotr32(w[i - 15], 18) ^ (w[i - 15] >> 3);
            uint32_t s1 = rotr32(w[i - 2], 17) ^ rotr32(w[i - 2], 19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16] + s0 + w[i - 7] + s1;
        }
        uint32_t a = h0, b = h1, c = h2, d = h3, e = h4, f = h5, g = h6, h = h7;
        for (int i = 0; i < 64; i++) {
            uint32_t S1 = rotr32(e, 6) ^ rotr32(e, 11) ^ rotr32(e, 25);
            uint32_t ch = (e & f) ^ ((~e) & g);
            uint32_t t1 = h + S1 + ch + SHA256_K[i] + w[i];
            uint32_t S0 = rotr32(a, 2) ^ rotr32(a, 13) ^ rotr32(a, 22);
            uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
            uint32_t t2 = S0 + maj;
            h = g; g = f; f = e; e = d + t1;
            d = c; c = b; b = a; a = t1 + t2;
        }
        h0 += a; h1 += b; h2 += c; h3 += d;
        h4 += e; h5 += f; h6 += g; h7 += h;
    }
    return (((uint64_t)h0 << 32) | (uint64_t)h1) ^ (((uint64_t)h2 << 32) | (uint64_t)h7);
}

#define SHA_RND(a,b,c,d,e,f,g,h,ki,wi) do { \
    uint32_t S1 = rotr32(e, 6) ^ rotr32(e, 11) ^ rotr32(e, 25); \
    uint32_t ch = g ^ (e & (f ^ g)); \
    uint32_t t1 = h + S1 + ch + (ki) + (wi); \
    uint32_t S0 = rotr32(a, 2) ^ rotr32(a, 13) ^ rotr32(a, 22); \
    uint32_t maj = (a & b) | (c & (a | b)); \
    d += t1; \
    h = t1 + S0 + maj; \
} while (0)

#define SHA_SCHED(w, idx) (w[(idx) & 15] = w[(idx) & 15] + \
    (rotr32(w[((idx) + 1) & 15], 7) ^ rotr32(w[((idx) + 1) & 15], 18) ^ (w[((idx) + 1) & 15] >> 3)) + \
    w[((idx) + 9) & 15] + \
    (rotr32(w[((idx) + 14) & 15], 17) ^ rotr32(w[((idx) + 14) & 15], 19) ^ (w[((idx) + 14) & 15] >> 10)))

static uint64_t bench_sha256_optimized(void) {
    uint32_t len = (uint32_t)bench_black_box_u64(SHA_LEN);
    uint32_t h0 = 0x6a09e667u, h1 = 0xbb67ae85u, h2 = 0x3c6ef372u, h3 = 0xa54ff53au;
    uint32_t h4 = 0x510e527fu, h5 = 0x9b05688cu, h6 = 0x1f83d9abu, h7 = 0x5be0cd19u;
    uint32_t w[16];

    for (uint32_t off = 0; off < len; off += 64) {
        for (int i = 0; i < 16; i++) {
            uint32_t tmp;
            memcpy(&tmp, &g_sha_buf[off + (uint32_t)(i * 4)], sizeof(tmp));
            w[i] = __builtin_bswap32(tmp);
        }
        uint32_t a = h0, b = h1, c = h2, d = h3, e = h4, f = h5, g = h6, h = h7;
        for (int i = 0; i < 16; i += 8) {
            SHA_RND(a,b,c,d,e,f,g,h, SHA256_K[i+0], w[i+0]);
            SHA_RND(h,a,b,c,d,e,f,g, SHA256_K[i+1], w[i+1]);
            SHA_RND(g,h,a,b,c,d,e,f, SHA256_K[i+2], w[i+2]);
            SHA_RND(f,g,h,a,b,c,d,e, SHA256_K[i+3], w[i+3]);
            SHA_RND(e,f,g,h,a,b,c,d, SHA256_K[i+4], w[i+4]);
            SHA_RND(d,e,f,g,h,a,b,c, SHA256_K[i+5], w[i+5]);
            SHA_RND(c,d,e,f,g,h,a,b, SHA256_K[i+6], w[i+6]);
            SHA_RND(b,c,d,e,f,g,h,a, SHA256_K[i+7], w[i+7]);
        }
        for (int i = 16; i < 64; i += 8) {
            SHA_RND(a,b,c,d,e,f,g,h, SHA256_K[i+0], SHA_SCHED(w, i+0));
            SHA_RND(h,a,b,c,d,e,f,g, SHA256_K[i+1], SHA_SCHED(w, i+1));
            SHA_RND(g,h,a,b,c,d,e,f, SHA256_K[i+2], SHA_SCHED(w, i+2));
            SHA_RND(f,g,h,a,b,c,d,e, SHA256_K[i+3], SHA_SCHED(w, i+3));
            SHA_RND(e,f,g,h,a,b,c,d, SHA256_K[i+4], SHA_SCHED(w, i+4));
            SHA_RND(d,e,f,g,h,a,b,c, SHA256_K[i+5], SHA_SCHED(w, i+5));
            SHA_RND(c,d,e,f,g,h,a,b, SHA256_K[i+6], SHA_SCHED(w, i+6));
            SHA_RND(b,c,d,e,f,g,h,a, SHA256_K[i+7], SHA_SCHED(w, i+7));
        }
        h0 += a; h1 += b; h2 += c; h3 += d;
        h4 += e; h5 += f; h6 += g; h7 += h;
    }
    return (((uint64_t)h0 << 32) | (uint64_t)h1) ^ (((uint64_t)h2 << 32) | (uint64_t)h7);
}

// ============================================================================
// 3. ChaCha20 Stream Cipher (16,384 blocks = 1 MiB)
// ============================================================================
#define CHACHA_BLOCKS 16384

static inline uint32_t rotl32(uint32_t x, unsigned n) { return (x << n) | (x >> (32u - n)); }

static inline void chacha_qr(uint32_t s[16], int a, int b, int c, int d) {
    s[a] += s[b]; s[d] = rotl32(s[d] ^ s[a], 16);
    s[c] += s[d]; s[b] = rotl32(s[b] ^ s[c], 12);
    s[a] += s[b]; s[d] = rotl32(s[d] ^ s[a], 8);
    s[c] += s[d]; s[b] = rotl32(s[b] ^ s[c], 7);
}

static uint64_t bench_chacha20_idiomatic(void) {
    uint32_t blocks = (uint32_t)bench_black_box_u64(CHACHA_BLOCKS);
    uint32_t base[16] = {
        0x61707865u, 0x3320646eu, 0x79622d32u, 0x6b206574u,
        0x03020100u, 0x07060504u, 0x0b0a0908u, 0x0f0e0d0cu,
        0x13121110u, 0x17161514u, 0x1b1a1918u, 0x1f1e1d1cu,
        0u, 0x09000000u, 0x4a000000u, 0x00000000u
    };
    uint64_t acc = 0;
    for (uint32_t blk = 0; blk < blocks; blk++) {
        base[12] = blk;
        uint32_t x[16];
        memcpy(x, base, sizeof(x));
        for (int r = 0; r < 10; r++) {
            chacha_qr(x, 0, 4, 8, 12);
            chacha_qr(x, 1, 5, 9, 13);
            chacha_qr(x, 2, 6, 10, 14);
            chacha_qr(x, 3, 7, 11, 15);
            chacha_qr(x, 0, 5, 10, 15);
            chacha_qr(x, 1, 6, 11, 12);
            chacha_qr(x, 2, 7, 8, 13);
            chacha_qr(x, 3, 4, 9, 14);
        }
        for (int i = 0; i < 16; i += 2) {
            uint64_t lo = (uint64_t)(x[i] + base[i]);
            uint64_t hi = (uint64_t)(x[i + 1] + base[i + 1]);
            acc ^= lo | (hi << 32);
        }
    }
    return acc;
}

#ifdef __x86_64__
static inline __m256i rotl32_avx2(__m256i x, int n) {
    return _mm256_or_si256(_mm256_slli_epi32(x, n), _mm256_srli_epi32(x, 32 - n));
}

#define QR_AVX2(a, b, c, d) do { \
    a = _mm256_add_epi32(a, b); d = _mm256_xor_si256(d, a); d = rotl32_avx2(d, 16); \
    c = _mm256_add_epi32(c, d); b = _mm256_xor_si256(b, c); b = rotl32_avx2(b, 12); \
    a = _mm256_add_epi32(a, b); d = _mm256_xor_si256(d, a); d = rotl32_avx2(d, 8); \
    c = _mm256_add_epi32(c, d); b = _mm256_xor_si256(b, c); b = rotl32_avx2(b, 7); \
} while (0)
#elif defined(__aarch64__) && defined(__ARM_NEON)
#define QR_NEON(a, b, c, d) do { \
    a = vaddq_u32(a, b); d = veorq_u32(d, a); d = vreinterpretq_u32_u16(vrev32q_u16(vreinterpretq_u16_u32(d))); \
    c = vaddq_u32(c, d); b = veorq_u32(b, c); b = vsriq_n_u32(vshlq_n_u32(b, 12), b, 20); \
    a = vaddq_u32(a, b); d = veorq_u32(d, a); d = vsriq_n_u32(vshlq_n_u32(d, 8), d, 24); \
    c = vaddq_u32(c, d); b = veorq_u32(b, c); b = vsriq_n_u32(vshlq_n_u32(b, 7), b, 25); \
} while (0)
#endif

static uint64_t bench_chacha20_optimized(void) {
#ifdef __x86_64__
    uint32_t blocks = (uint32_t)bench_black_box_u64(CHACHA_BLOCKS);
    const uint32_t base[16] = {
        0x61707865u, 0x3320646eu, 0x79622d32u, 0x6b206574u,
        0x03020100u, 0x07060504u, 0x0b0a0908u, 0x0f0e0d0cu,
        0x13121110u, 0x17161514u, 0x1b1a1918u, 0x1f1e1d1cu,
        0u, 0x09000000u, 0x4a000000u, 0x00000000u
    };
    const __m256i voff = _mm256_set_epi32(7, 6, 5, 4, 3, 2, 1, 0);
    const __m256i s0 = _mm256_set1_epi32((int)base[0]), s1 = _mm256_set1_epi32((int)base[1]);
    const __m256i s2 = _mm256_set1_epi32((int)base[2]), s3 = _mm256_set1_epi32((int)base[3]);
    const __m256i s4 = _mm256_set1_epi32((int)base[4]), s5 = _mm256_set1_epi32((int)base[5]);
    const __m256i s6 = _mm256_set1_epi32((int)base[6]), s7 = _mm256_set1_epi32((int)base[7]);
    const __m256i s8 = _mm256_set1_epi32((int)base[8]), s9 = _mm256_set1_epi32((int)base[9]);
    const __m256i s10 = _mm256_set1_epi32((int)base[10]), s11 = _mm256_set1_epi32((int)base[11]);
    const __m256i s13 = _mm256_set1_epi32((int)base[13]), s14 = _mm256_set1_epi32((int)base[14]);
    const __m256i s15 = _mm256_set1_epi32((int)base[15]);
    __m256i acc_lo = _mm256_setzero_si256();
    __m256i acc_hi = _mm256_setzero_si256();

    // 8 blocks in parallel across AVX2 8x32-bit lanes!
    for (uint32_t blk = 0; blk < blocks; blk += 8) {
        __m256i s12_init = _mm256_add_epi32(_mm256_set1_epi32((int)blk), voff);
        __m256i s12 = s12_init;

        __m256i x0=s0,x1=s1,x2=s2,x3=s3,x4=s4,x5=s5,x6=s6,x7=s7;
        __m256i x8=s8,x9=s9,x10=s10,x11=s11,x12=s12,x13=s13,x14=s14,x15=s15;
        for (int r = 0; r < 10; r++) {
            QR_AVX2(x0, x4, x8, x12);  QR_AVX2(x1, x5, x9, x13);
            QR_AVX2(x2, x6, x10, x14); QR_AVX2(x3, x7, x11, x15);
            QR_AVX2(x0, x5, x10, x15); QR_AVX2(x1, x6, x11, x12);
            QR_AVX2(x2, x7, x8, x13);  QR_AVX2(x3, x4, x9, x14);
        }
        x0 = _mm256_add_epi32(x0, s0); x1 = _mm256_add_epi32(x1, s1);
        x2 = _mm256_add_epi32(x2, s2); x3 = _mm256_add_epi32(x3, s3);
        x4 = _mm256_add_epi32(x4, s4); x5 = _mm256_add_epi32(x5, s5);
        x6 = _mm256_add_epi32(x6, s6); x7 = _mm256_add_epi32(x7, s7);
        x8 = _mm256_add_epi32(x8, s8); x9 = _mm256_add_epi32(x9, s9);
        x10 = _mm256_add_epi32(x10, s10); x11 = _mm256_add_epi32(x11, s11);
        x12 = _mm256_add_epi32(x12, s12_init); x13 = _mm256_add_epi32(x13, s13);
        x14 = _mm256_add_epi32(x14, s14); x15 = _mm256_add_epi32(x15, s15);

        __m256i ev = _mm256_xor_si256(
            _mm256_xor_si256(_mm256_xor_si256(x0, x2), _mm256_xor_si256(x4, x6)),
            _mm256_xor_si256(_mm256_xor_si256(x8, x10), _mm256_xor_si256(x12, x14)));
        __m256i od = _mm256_xor_si256(
            _mm256_xor_si256(_mm256_xor_si256(x1, x3), _mm256_xor_si256(x5, x7)),
            _mm256_xor_si256(_mm256_xor_si256(x9, x11), _mm256_xor_si256(x13, x15)));
        acc_lo = _mm256_xor_si256(acc_lo, ev);
        acc_hi = _mm256_xor_si256(acc_hi, od);
    }
    uint32_t lo_a[8], hi_a[8];
    _mm256_storeu_si256((__m256i *)lo_a, acc_lo);
    _mm256_storeu_si256((__m256i *)hi_a, acc_hi);
    uint32_t fl = 0, fh = 0;
    for (int i = 0; i < 8; i++) { fl ^= lo_a[i]; fh ^= hi_a[i]; }
    return (uint64_t)fl | ((uint64_t)fh << 32);
#elif defined(__aarch64__) && defined(__ARM_NEON)
    uint32_t blocks = (uint32_t)bench_black_box_u64(CHACHA_BLOCKS);
    const uint32_t base[16] = {
        0x61707865u, 0x3320646eu, 0x79622d32u, 0x6b206574u,
        0x03020100u, 0x07060504u, 0x0b0a0908u, 0x0f0e0d0cu,
        0x13121110u, 0x17161514u, 0x1b1a1918u, 0x1f1e1d1cu,
        0u, 0x09000000u, 0x4a000000u, 0x00000000u
    };
    const uint32_t off_a[4] = {0u, 1u, 2u, 3u};
    const uint32x4_t voff = vld1q_u32(off_a);
    const uint32x4_t s0 = vdupq_n_u32(base[0]), s1 = vdupq_n_u32(base[1]);
    const uint32x4_t s2 = vdupq_n_u32(base[2]), s3 = vdupq_n_u32(base[3]);
    const uint32x4_t s4 = vdupq_n_u32(base[4]), s5 = vdupq_n_u32(base[5]);
    const uint32x4_t s6 = vdupq_n_u32(base[6]), s7 = vdupq_n_u32(base[7]);
    const uint32x4_t s8 = vdupq_n_u32(base[8]), s9 = vdupq_n_u32(base[9]);
    const uint32x4_t s10 = vdupq_n_u32(base[10]), s11 = vdupq_n_u32(base[11]);
    const uint32x4_t s13 = vdupq_n_u32(base[13]), s14 = vdupq_n_u32(base[14]);
    const uint32x4_t s15 = vdupq_n_u32(base[15]);
    uint32x4_t acc_lo = vdupq_n_u32(0);
    uint32x4_t acc_hi = vdupq_n_u32(0);

    for (uint32_t blk = 0; blk < blocks; blk += 4) {
        uint32x4_t s12 = vaddq_u32(vdupq_n_u32(blk), voff);
        uint32x4_t x0=s0,x1=s1,x2=s2,x3=s3,x4=s4,x5=s5,x6=s6,x7=s7;
        uint32x4_t x8=s8,x9=s9,x10=s10,x11=s11,x12=s12,x13=s13,x14=s14,x15=s15;
        for (int r = 0; r < 10; r++) {
            QR_NEON(x0, x4, x8, x12);  QR_NEON(x1, x5, x9, x13);
            QR_NEON(x2, x6, x10, x14); QR_NEON(x3, x7, x11, x15);
            QR_NEON(x0, x5, x10, x15); QR_NEON(x1, x6, x11, x12);
            QR_NEON(x2, x7, x8, x13);  QR_NEON(x3, x4, x9, x14);
        }
        x0 = vaddq_u32(x0, s0); x1 = vaddq_u32(x1, s1);
        x2 = vaddq_u32(x2, s2); x3 = vaddq_u32(x3, s3);
        x4 = vaddq_u32(x4, s4); x5 = vaddq_u32(x5, s5);
        x6 = vaddq_u32(x6, s6); x7 = vaddq_u32(x7, s7);
        x8 = vaddq_u32(x8, s8); x9 = vaddq_u32(x9, s9);
        x10 = vaddq_u32(x10, s10); x11 = vaddq_u32(x11, s11);
        x12 = vaddq_u32(x12, s12); x13 = vaddq_u32(x13, s13);
        x14 = vaddq_u32(x14, s14); x15 = vaddq_u32(x15, s15);

        uint32x4_t ev = veorq_u32(
            veorq_u32(veorq_u32(x0, x2), veorq_u32(x4, x6)),
            veorq_u32(veorq_u32(x8, x10), veorq_u32(x12, x14)));
        uint32x4_t od = veorq_u32(
            veorq_u32(veorq_u32(x1, x3), veorq_u32(x5, x7)),
            veorq_u32(veorq_u32(x9, x11), veorq_u32(x13, x15)));
        acc_lo = veorq_u32(acc_lo, ev);
        acc_hi = veorq_u32(acc_hi, od);
    }
    uint32_t fl = vgetq_lane_u32(acc_lo, 0) ^ vgetq_lane_u32(acc_lo, 1)
                ^ vgetq_lane_u32(acc_lo, 2) ^ vgetq_lane_u32(acc_lo, 3);
    uint32_t fh = vgetq_lane_u32(acc_hi, 0) ^ vgetq_lane_u32(acc_hi, 1)
                ^ vgetq_lane_u32(acc_hi, 2) ^ vgetq_lane_u32(acc_hi, 3);
    return (uint64_t)fl | ((uint64_t)fh << 32);
#else
    return bench_chacha20_idiomatic();
#endif
}

// ============================================================================
// 4. Iterative Radix-2 Cooley-Tukey FFT (N = 8,192 complex f64)
// ============================================================================
#define FFT_N 8192
#define FFT_PI 3.14159265358979323846

static double g_fft_re[FFT_N], g_fft_im[FFT_N];
static double g_tw_re[FFT_N], g_tw_im[FFT_N];

// Deterministic polynomial cos/sin on [0, pi] matching Dewdrop exactly
static inline double poly_cos(double x) {
    double x2 = x * x;
    return 1.0 + x2 * (-0.5 + x2 * (0.041666666666666664 + x2 * (-0.001388888888888889
        + x2 * (0.0000248015873015873 + x2 * (-2.755731922398589e-7 + x2 * 2.08767569878681e-9)))));
}

static inline double poly_sin(double x) {
    double x2 = x * x;
    return x * (1.0 + x2 * (-0.16666666666666666 + x2 * (0.008333333333333333
        + x2 * (-0.0001984126984126984 + x2 * (2.755731922398589e-6
        + x2 * (-2.505210838544172e-8 + x2 * 1.6059043836821613e-10))))));
}

static inline void trig_angle(double theta, double *c, double *s) {
    // theta in [-pi, 0]
    if (theta < -FFT_PI * 0.5) {
        double a = theta + FFT_PI;
        *c = -poly_cos(a);
        *s = -poly_sin(a);
    } else {
        *c = poly_cos(theta);
        *s = poly_sin(theta);
    }
}

static void fft_fill_input(double *re, double *im, int n) {
    for (int i = 0; i < n; i++) {
        re[i] = (double)(((i * 37 + 13) & 255) - 128) * 0.0078125;
        im[i] = (double)(((i * 73 + 29) & 255) - 128) * 0.0078125;
    }
}

static uint64_t bench_fft_idiomatic(void) {
    int n = (int)bench_black_box_u64(FFT_N);
    fft_fill_input(g_fft_re, g_fft_im, n);
    // Bit reversal
    int j = 0;
    for (int i = 1; i < n; i++) {
        int bit = n >> 1;
        while (j & bit) { j ^= bit; bit >>= 1; }
        j ^= bit;
        if (i < j) {
            double tr = g_fft_re[i]; g_fft_re[i] = g_fft_re[j]; g_fft_re[j] = tr;
            double ti = g_fft_im[i]; g_fft_im[i] = g_fft_im[j]; g_fft_im[j] = ti;
        }
    }
    for (int len = 2; len <= n; len <<= 1) {
        int half = len >> 1;
        double ang = -2.0 * FFT_PI / (double)len;
        double wlen_r, wlen_i;
        trig_angle(ang, &wlen_r, &wlen_i);
        for (int i = 0; i < n; i += len) {
            double wr = 1.0, wi = 0.0;
            for (int k = 0; k < half; k++) {
                int u = i + k, v = u + half;
                double vr = g_fft_re[v] * wr - g_fft_im[v] * wi;
                double vi = g_fft_re[v] * wi + g_fft_im[v] * wr;
                g_fft_re[v] = g_fft_re[u] - vr;
                g_fft_im[v] = g_fft_im[u] - vi;
                g_fft_re[u] += vr;
                g_fft_im[u] += vi;
                double nwr = wr * wlen_r - wi * wlen_i;
                wi = wr * wlen_i + wi * wlen_r;
                wr = nwr;
            }
        }
    }
    double acc = 0.0;
    for (int i = 0; i < n; i++) acc += fabs(g_fft_re[i]) + fabs(g_fft_im[i]);
    return (uint64_t)llround(acc * 100.0);
}

static void fft_init_twiddles(void) {
    // Stage-packed contiguous twiddles: stage with half=H lives at [H .. 2*H)
    for (int half = 4; half <= FFT_N / 2; half <<= 1) {
        double len_f = (double)(half << 1);
        for (int k = 0; k < half; k++) {
            double ang = -2.0 * FFT_PI * (double)k / len_f;
            trig_angle(ang, &g_tw_re[half + k], &g_tw_im[half + k]);
        }
    }
}

static uint64_t bench_fft_optimized(void) {
    int n = (int)bench_black_box_u64(FFT_N);
    fft_fill_input(g_fft_re, g_fft_im, n);
    // Bit reversal
    int j = 0;
    for (int i = 1; i < n; i++) {
        int bit = n >> 1;
        while (j & bit) { j ^= bit; bit >>= 1; }
        j ^= bit;
        if (i < j) {
            double tr = g_fft_re[i]; g_fft_re[i] = g_fft_re[j]; g_fft_re[j] = tr;
            double ti = g_fft_im[i]; g_fft_im[i] = g_fft_im[j]; g_fft_im[j] = ti;
        }
    }
    // Specialized stage 1 (len=2) & stage 2 (len=4) fused without any trig multiplications!
    for (int i = 0; i < n; i += 4) {
        double r0 = g_fft_re[i],     i0 = g_fft_im[i];
        double r1 = g_fft_re[i + 1], i1 = g_fft_im[i + 1];
        double r2 = g_fft_re[i + 2], i2 = g_fft_im[i + 2];
        double r3 = g_fft_re[i + 3], i3 = g_fft_im[i + 3];
        double a0r = r0 + r1, a0i = i0 + i1;
        double a1r = r0 - r1, a1i = i0 - i1;
        double a2r = r2 + r3, a2i = i2 + i3;
        double a3r = r2 - r3, a3i = i2 - i3;
        g_fft_re[i]     = a0r + a2r; g_fft_im[i]     = a0i + a2i;
        g_fft_re[i + 2] = a0r - a2r; g_fft_im[i + 2] = a0i - a2i;
        // * (-i): (a3r + i*a3i) * (-i) = a3i - i*a3r
        g_fft_re[i + 1] = a1r + a3i; g_fft_im[i + 1] = a1i - a3r;
        g_fft_re[i + 3] = a1r - a3i; g_fft_im[i + 3] = a1i + a3r;
    }
    // Remaining stages with stage-packed contiguous twiddles and AVX2 4-wide butterflies!
    for (int len = 8; len <= n; len <<= 1) {
        int half = len >> 1;
        const double *twr = &g_tw_re[half];
        const double *twi = &g_tw_im[half];
        for (int i = 0; i < n; i += len) {
#ifdef __x86_64__
            for (int k = 0; k < half; k += 4) {
                __m256d wr = _mm256_loadu_pd(&twr[k]);
                __m256d wi = _mm256_loadu_pd(&twi[k]);
                __m256d ur = _mm256_loadu_pd(&g_fft_re[i + k]);
                __m256d ui = _mm256_loadu_pd(&g_fft_im[i + k]);
                __m256d vr = _mm256_loadu_pd(&g_fft_re[i + k + half]);
                __m256d vi = _mm256_loadu_pd(&g_fft_im[i + k + half]);
                __m256d tr = _mm256_fmsub_pd(vr, wr, _mm256_mul_pd(vi, wi));
                __m256d ti = _mm256_fmadd_pd(vr, wi, _mm256_mul_pd(vi, wr));
                _mm256_storeu_pd(&g_fft_re[i + k], _mm256_add_pd(ur, tr));
                _mm256_storeu_pd(&g_fft_im[i + k], _mm256_add_pd(ui, ti));
                _mm256_storeu_pd(&g_fft_re[i + k + half], _mm256_sub_pd(ur, tr));
                _mm256_storeu_pd(&g_fft_im[i + k + half], _mm256_sub_pd(ui, ti));
            }
#elif defined(__aarch64__) && defined(__ARM_NEON)
            for (int k = 0; k < half; k += 4) {
                float64x2_t wr0 = vld1q_f64(&twr[k]);
                float64x2_t wi0 = vld1q_f64(&twi[k]);
                float64x2_t wr1 = vld1q_f64(&twr[k + 2]);
                float64x2_t wi1 = vld1q_f64(&twi[k + 2]);
                float64x2_t ur0 = vld1q_f64(&g_fft_re[i + k]);
                float64x2_t ui0 = vld1q_f64(&g_fft_im[i + k]);
                float64x2_t vr0 = vld1q_f64(&g_fft_re[i + k + half]);
                float64x2_t vi0 = vld1q_f64(&g_fft_im[i + k + half]);
                float64x2_t ur1 = vld1q_f64(&g_fft_re[i + k + 2]);
                float64x2_t ui1 = vld1q_f64(&g_fft_im[i + k + 2]);
                float64x2_t vr1 = vld1q_f64(&g_fft_re[i + k + half + 2]);
                float64x2_t vi1 = vld1q_f64(&g_fft_im[i + k + half + 2]);
                float64x2_t tr0 = vfmsq_f64(vmulq_f64(vr0, wr0), vi0, wi0);
                float64x2_t ti0 = vfmaq_f64(vmulq_f64(vi0, wr0), vr0, wi0);
                float64x2_t tr1 = vfmsq_f64(vmulq_f64(vr1, wr1), vi1, wi1);
                float64x2_t ti1 = vfmaq_f64(vmulq_f64(vi1, wr1), vr1, wi1);
                vst1q_f64(&g_fft_re[i + k], vaddq_f64(ur0, tr0));
                vst1q_f64(&g_fft_im[i + k], vaddq_f64(ui0, ti0));
                vst1q_f64(&g_fft_re[i + k + half], vsubq_f64(ur0, tr0));
                vst1q_f64(&g_fft_im[i + k + half], vsubq_f64(ui0, ti0));
                vst1q_f64(&g_fft_re[i + k + 2], vaddq_f64(ur1, tr1));
                vst1q_f64(&g_fft_im[i + k + 2], vaddq_f64(ui1, ti1));
                vst1q_f64(&g_fft_re[i + k + half + 2], vsubq_f64(ur1, tr1));
                vst1q_f64(&g_fft_im[i + k + half + 2], vsubq_f64(ui1, ti1));
            }
#else
            for (int k = 0; k < half; k++) {
                double wr = twr[k], wi = twi[k];
                double ur = g_fft_re[i + k], ui = g_fft_im[i + k];
                double vr = g_fft_re[i + k + half], vi = g_fft_im[i + k + half];
                double tr = vr * wr - vi * wi;
                double ti = vr * wi + vi * wr;
                g_fft_re[i + k] = ur + tr;
                g_fft_im[i + k] = ui + ti;
                g_fft_re[i + k + half] = ur - tr;
                g_fft_im[i + k + half] = ui - ti;
            }
#endif
        }
    }
    double acc = 0.0;
    for (int i = 0; i < n; i++) acc += fabs(g_fft_re[i]) + fabs(g_fft_im[i]);
    return (uint64_t)llround(acc * 100.0);
}

int main(void) {
    sha_init_buf();
    fft_init_twiddles();
    bench_run("sieve", "idiomatic", bench_sieve_idiomatic, 15000000ULL, 15);
    bench_run("sieve", "optimized", bench_sieve_optimized, 15000000ULL, 15);
    bench_run("sha256", "idiomatic", bench_sha256_idiomatic, 15000000ULL, 15);
    bench_run("sha256", "optimized", bench_sha256_optimized, 15000000ULL, 15);
    bench_run("chacha20", "idiomatic", bench_chacha20_idiomatic, 15000000ULL, 15);
    bench_run("chacha20", "optimized", bench_chacha20_optimized, 15000000ULL, 15);
    bench_run("fft", "idiomatic", bench_fft_idiomatic, 15000000ULL, 15);
    bench_run("fft", "optimized", bench_fft_optimized, 15000000ULL, 15);
    return 0;
}

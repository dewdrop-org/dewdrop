#include "bench_common.h"
#ifdef __x86_64__
#include <immintrin.h>
#elif defined(__aarch64__) && defined(__ARM_NEON)
#include <arm_neon.h>
#endif

// ============================================================================
// Shared 1 MiB deterministic data buffer for CRC-32 and xxHash64
// ============================================================================
#define DATA_LEN 1048576

static uint8_t g_data_buf[DATA_LEN];
static uint32_t g_crc_tbl[16][256];

static void init_data_and_crc_tables(void) {
    for (uint32_t i = 0; i < DATA_LEN; i++) {
        g_data_buf[i] = (uint8_t)(((i * 131u + 17u) ^ (i >> 5)) & 255u);
    }
    for (uint32_t b = 0; b < 256; b++) {
        uint32_t c = b;
        for (int k = 0; k < 8; k++) {
            c = (c & 1u) ? ((c >> 1) ^ 0xEDB88320u) : (c >> 1);
        }
        g_crc_tbl[0][b] = c;
    }
    for (int s = 1; s < 16; s++) {
        for (uint32_t b = 0; b < 256; b++) {
            uint32_t prev = g_crc_tbl[s - 1][b];
            g_crc_tbl[s][b] = (prev >> 8) ^ g_crc_tbl[0][prev & 0xFFu];
        }
    }
}

// ============================================================================
// 1. IEEE CRC-32 (1 MiB buffer: 1-byte LUT vs Slicing-by-16)
// ============================================================================
static uint64_t bench_crc32_idiomatic(void) {
    size_t len = (size_t)bench_black_box_u64(DATA_LEN);
    const uint8_t *buf = g_data_buf;
    uint32_t crc = 0xFFFFFFFFu;
    for (size_t i = 0; i < len; i++) {
        crc = (crc >> 8) ^ g_crc_tbl[0][(crc ^ buf[i]) & 0xFFu];
    }
    return (uint64_t)(crc ^ 0xFFFFFFFFu);
}

static uint64_t bench_crc32_optimized(void) {
    size_t len = (size_t)bench_black_box_u64(DATA_LEN);
    const uint8_t *buf = g_data_buf;
    uint32_t crc = 0xFFFFFFFFu;
    size_t i = 0;
    while (i + 16 <= len) {
        uint32_t w0, w1, w2, w3;
        memcpy(&w0, buf + i, 4);
        memcpy(&w1, buf + i + 4, 4);
        memcpy(&w2, buf + i + 8, 4);
        memcpy(&w3, buf + i + 12, 4);
        w0 ^= crc;
        crc = g_crc_tbl[15][w0 & 0xFFu] ^
              g_crc_tbl[14][(w0 >> 8) & 0xFFu] ^
              g_crc_tbl[13][(w0 >> 16) & 0xFFu] ^
              g_crc_tbl[12][w0 >> 24] ^
              g_crc_tbl[11][w1 & 0xFFu] ^
              g_crc_tbl[10][(w1 >> 8) & 0xFFu] ^
              g_crc_tbl[9][(w1 >> 16) & 0xFFu] ^
              g_crc_tbl[8][w1 >> 24] ^
              g_crc_tbl[7][w2 & 0xFFu] ^
              g_crc_tbl[6][(w2 >> 8) & 0xFFu] ^
              g_crc_tbl[5][(w2 >> 16) & 0xFFu] ^
              g_crc_tbl[4][w2 >> 24] ^
              g_crc_tbl[3][w3 & 0xFFu] ^
              g_crc_tbl[2][(w3 >> 8) & 0xFFu] ^
              g_crc_tbl[1][(w3 >> 16) & 0xFFu] ^
              g_crc_tbl[0][w3 >> 24];
        i += 16;
    }
    while (i < len) {
        crc = (crc >> 8) ^ g_crc_tbl[0][(crc ^ buf[i]) & 0xFFu];
        i++;
    }
    return (uint64_t)(crc ^ 0xFFFFFFFFu);
}

// ============================================================================
// 2. xxHash64 (1 MiB buffer: byte-loading helper vs unrolled 2-stripe fast load)
// ============================================================================
#define XXH_P1 11400714785074694791ULL
#define XXH_P2 14029467366897019727ULL
#define XXH_P3 1609587929392839161ULL
#define XXH_P4 9650029242287828579ULL
#define XXH_P5 2870177450012600261ULL

static inline uint64_t rotl64(uint64_t x, unsigned r) {
    return (x << r) | (x >> (64u - r));
}

static inline uint64_t xxh_round(uint64_t acc, uint64_t input) {
    acc += input * XXH_P2;
    acc = rotl64(acc, 31);
    acc *= XXH_P1;
    return acc;
}

static inline uint64_t xxh_merge_round(uint64_t acc, uint64_t val) {
    val = xxh_round(0, val);
    acc ^= val;
    acc = acc * XXH_P1 + XXH_P4;
    return acc;
}

static inline uint64_t load_le64_bytes(const uint8_t *p) {
    return ((uint64_t)p[0]) |
           ((uint64_t)p[1] << 8) |
           ((uint64_t)p[2] << 16) |
           ((uint64_t)p[3] << 24) |
           ((uint64_t)p[4] << 32) |
           ((uint64_t)p[5] << 40) |
           ((uint64_t)p[6] << 48) |
           ((uint64_t)p[7] << 56);
}

static inline uint64_t load_le64_fast(const uint8_t *p) {
    uint64_t v;
    memcpy(&v, p, 8);
    return v;
}

static uint64_t bench_xxhash64_idiomatic(void) {
    size_t len = (size_t)bench_black_box_u64(DATA_LEN);
    const uint8_t *buf = g_data_buf;
    uint64_t seed = 0;
    uint64_t h;
    size_t p = 0;

    if (len >= 32) {
        uint64_t v1 = seed + XXH_P1 + XXH_P2;
        uint64_t v2 = seed + XXH_P2;
        uint64_t v3 = seed;
        uint64_t v4 = seed - XXH_P1;

        while (p + 32 <= len) {
            v1 = xxh_round(v1, load_le64_bytes(buf + p));
            v2 = xxh_round(v2, load_le64_bytes(buf + p + 8));
            v3 = xxh_round(v3, load_le64_bytes(buf + p + 16));
            v4 = xxh_round(v4, load_le64_bytes(buf + p + 24));
            p += 32;
        }
        h = rotl64(v1, 1) + rotl64(v2, 7) + rotl64(v3, 12) + rotl64(v4, 18);
        h = xxh_merge_round(h, v1);
        h = xxh_merge_round(h, v2);
        h = xxh_merge_round(h, v3);
        h = xxh_merge_round(h, v4);
    } else {
        h = seed + XXH_P5;
    }

    h += (uint64_t)len;
    while (p + 8 <= len) {
        uint64_t k1 = xxh_round(0, load_le64_bytes(buf + p));
        h ^= k1;
        h = rotl64(h, 27) * XXH_P1 + XXH_P4;
        p += 8;
    }
    while (p + 4 <= len) {
        uint64_t k1 = (uint64_t)buf[p] | ((uint64_t)buf[p + 1] << 8) |
                      ((uint64_t)buf[p + 2] << 16) | ((uint64_t)buf[p + 3] << 24);
        h ^= k1 * XXH_P1;
        h = rotl64(h, 23) * XXH_P2 + XXH_P3;
        p += 4;
    }
    while (p < len) {
        h ^= (uint64_t)buf[p] * XXH_P5;
        h = rotl64(h, 11) * XXH_P1;
        p++;
    }

    h ^= h >> 33;
    h *= XXH_P2;
    h ^= h >> 29;
    h *= XXH_P3;
    h ^= h >> 32;
    return h;
}

static uint64_t bench_xxhash64_optimized(void) {
    size_t len = (size_t)bench_black_box_u64(DATA_LEN);
    const uint8_t *buf = g_data_buf;
    uint64_t seed = 0;
    uint64_t h;
    size_t p = 0;

    if (len >= 32) {
        uint64_t v1 = seed + XXH_P1 + XXH_P2;
        uint64_t v2 = seed + XXH_P2;
        uint64_t v3 = seed;
        uint64_t v4 = seed - XXH_P1;

        while (p + 64 <= len) {
            v1 = xxh_round(v1, load_le64_fast(buf + p));
            v2 = xxh_round(v2, load_le64_fast(buf + p + 8));
            v3 = xxh_round(v3, load_le64_fast(buf + p + 16));
            v4 = xxh_round(v4, load_le64_fast(buf + p + 24));
            v1 = xxh_round(v1, load_le64_fast(buf + p + 32));
            v2 = xxh_round(v2, load_le64_fast(buf + p + 40));
            v3 = xxh_round(v3, load_le64_fast(buf + p + 48));
            v4 = xxh_round(v4, load_le64_fast(buf + p + 56));
            p += 64;
        }
        while (p + 32 <= len) {
            v1 = xxh_round(v1, load_le64_fast(buf + p));
            v2 = xxh_round(v2, load_le64_fast(buf + p + 8));
            v3 = xxh_round(v3, load_le64_fast(buf + p + 16));
            v4 = xxh_round(v4, load_le64_fast(buf + p + 24));
            p += 32;
        }
        h = rotl64(v1, 1) + rotl64(v2, 7) + rotl64(v3, 12) + rotl64(v4, 18);
        h = xxh_merge_round(h, v1);
        h = xxh_merge_round(h, v2);
        h = xxh_merge_round(h, v3);
        h = xxh_merge_round(h, v4);
    } else {
        h = seed + XXH_P5;
    }

    h += (uint64_t)len;
    while (p + 8 <= len) {
        uint64_t k1 = xxh_round(0, load_le64_fast(buf + p));
        h ^= k1;
        h = rotl64(h, 27) * XXH_P1 + XXH_P4;
        p += 8;
    }
    while (p + 4 <= len) {
        uint32_t w;
        memcpy(&w, buf + p, 4);
        h ^= (uint64_t)w * XXH_P1;
        h = rotl64(h, 23) * XXH_P2 + XXH_P3;
        p += 4;
    }
    while (p < len) {
        h ^= (uint64_t)buf[p] * XXH_P5;
        h = rotl64(h, 11) * XXH_P1;
        p++;
    }

    h ^= h >> 33;
    h *= XXH_P2;
    h ^= h >> 29;
    h *= XXH_P3;
    h ^= h >> 32;
    return h;
}

// ============================================================================
// 3. Unsigned LEB128 Varint Codec (262,144 deltas)
// ============================================================================
#define VARINT_N 262144

static uint64_t g_varint_vals[VARINT_N];
static uint8_t g_varint_enc[VARINT_N * 4];

static void init_varint_data(void) {
    uint64_t state = 0x123456789ABCDEF0ULL;
    for (size_t i = 0; i < VARINT_N; i++) {
        uint64_t r = splitmix64_next(&state);
        uint64_t bucket = r % 100ULL;
        uint64_t payload = r >> 16;
        if (bucket < 70ULL) {
            g_varint_vals[i] = payload & 127ULL;
        } else if (bucket < 95ULL) {
            g_varint_vals[i] = 128ULL + (payload % 16256ULL);
        } else {
            g_varint_vals[i] = 16384ULL + (payload % 1032192ULL);
        }
    }
}

static uint64_t bench_varint_idiomatic(void) {
    size_t n = (size_t)bench_black_box_u64(VARINT_N);
    uint8_t *enc = g_varint_enc;
    size_t pos = 0;
    for (size_t i = 0; i < n; i++) {
        uint64_t v = g_varint_vals[i];
        while (v >= 128ULL) {
            enc[pos++] = (uint8_t)((v & 127ULL) | 128ULL);
            v >>= 7;
        }
        enc[pos++] = (uint8_t)v;
    }
    uint64_t encoded_len = (uint64_t)pos;
    uint64_t decoded_sum = 0;
    size_t p = 0;
    for (size_t i = 0; i < n; i++) {
        uint64_t v = 0;
        unsigned shift = 0;
        while (1) {
            uint8_t b = enc[p++];
            v |= (uint64_t)(b & 127u) << shift;
            if ((b & 128u) == 0) break;
            shift += 7;
        }
        decoded_sum += v;
    }
    return (encoded_len * 1000003ULL) ^ decoded_sum;
}

static uint64_t bench_varint_optimized(void) {
    size_t n = (size_t)bench_black_box_u64(VARINT_N);
    const uint64_t *vals = g_varint_vals;
    uint8_t *enc = g_varint_enc;
    size_t pos = 0;
    for (size_t i = 0; i < n; i++) {
        uint64_t v = vals[i];
        if (__builtin_expect(v < 16384ULL, 1)) {
            uint32_t v32 = (uint32_t)v;
            uint32_t hi = v32 >> 7;
            uint32_t cont = (hi != 0u) ? 1u : 0u;
            uint32_t w = (v32 & 127u) | (cont << 7) | (hi << 8);
            memcpy(enc + pos, &w, 4);
            pos += 1u + cont;
        } else if (__builtin_expect(v < 2097152ULL, 1)) {
            uint32_t v32 = (uint32_t)v;
            uint32_t w = (v32 & 127u) | 128u | (((v32 >> 7) & 127u) << 8) | 32768u | ((v32 >> 14) << 16);
            memcpy(enc + pos, &w, 4);
            pos += 3u;
        } else {
            while (v >= 128ULL) {
                enc[pos++] = (uint8_t)((v & 127ULL) | 128ULL);
                v >>= 7;
            }
            enc[pos++] = (uint8_t)v;
        }
    }
    uint64_t encoded_len = (uint64_t)pos;
    uint64_t decoded_sum = 0;
    size_t p = 0;
    for (size_t i = 0; i < n; i++) {
        uint32_t w;
        memcpy(&w, enc + p, 4);
        uint32_t b0 = w & 255u;
        uint32_t b1 = (w >> 8) & 255u;
        if (__builtin_expect((b0 & b1) < 128u, 1)) {
            uint32_t two = b0 >> 7;
            uint32_t mask = 0u - two;
            decoded_sum += (uint64_t)((b0 & 127u) | ((b1 & mask) << 7));
            p += 1u + two;
        } else {
            uint32_t b2 = (w >> 16) & 255u;
            if (__builtin_expect(b2 < 128u, 1)) {
                decoded_sum += (uint64_t)((b0 & 127u) | ((b1 & 127u) << 7) | (b2 << 14));
                p += 3u;
            } else {
                uint64_t v = (uint64_t)(b0 & 127u) | ((uint64_t)(b1 & 127u) << 7) | ((uint64_t)(b2 & 127u) << 14);
                p += 3;
                unsigned shift = 21;
                while (1) {
                    uint8_t b = enc[p++];
                    v |= (uint64_t)(b & 127u) << shift;
                    if (b < 128u) break;
                    shift += 7;
                }
                decoded_sum += v;
            }
        }
    }
    return (encoded_len * 1000003ULL) ^ decoded_sum;
}

// ============================================================================
// 4. UTF-8 Validation & Codepoint Counting (512 KiB valid UTF-8)
// ============================================================================
#define UTF8_LEN 524288
#define UTF8_LINES 8192

static uint8_t g_utf8_buf[UTF8_LEN + 16];

static void init_utf8_data(void) {
    static const char PFX[] = "2026-12-04 INFO worker=";
    static const char MID[] = " req=";
    static const char SFX[] = " status=200 msg=valid_ascii_\n";
    size_t pos = 0;
    for (uint32_t line = 0; line < UTF8_LINES; line++) {
        if ((line % 5u) != 4u) {
            memcpy(g_utf8_buf + pos, PFX, 23); pos += 23;
            uint32_t w = line % 100u;
            g_utf8_buf[pos++] = (uint8_t)('0' + (w / 10u));
            g_utf8_buf[pos++] = (uint8_t)('0' + (w % 10u));
            memcpy(g_utf8_buf + pos, MID, 5); pos += 5;
            uint32_t r = (line * 131u + 7u) % 100000u;
            g_utf8_buf[pos++] = (uint8_t)('0' + (r / 10000u) % 10u);
            g_utf8_buf[pos++] = (uint8_t)('0' + (r / 1000u) % 10u);
            g_utf8_buf[pos++] = (uint8_t)('0' + (r / 100u) % 10u);
            g_utf8_buf[pos++] = (uint8_t)('0' + (r / 10u) % 10u);
            g_utf8_buf[pos++] = (uint8_t)('0' + (r % 10u));
            memcpy(g_utf8_buf + pos, SFX, 29); pos += 29;
        } else {
            for (int k = 0; k < 7; k++) {
                g_utf8_buf[pos++] = 0xC3u; g_utf8_buf[pos++] = 0xA9u;
                g_utf8_buf[pos++] = 0xE2u; g_utf8_buf[pos++] = 0x82u; g_utf8_buf[pos++] = 0xACu;
                g_utf8_buf[pos++] = 0xF0u; g_utf8_buf[pos++] = 0x9Fu; g_utf8_buf[pos++] = 0x98u; g_utf8_buf[pos++] = 0x80u;
            }
            g_utf8_buf[pos++] = 0x0Au;
        }
    }
}

static uint64_t bench_utf8_idiomatic(void) {
    size_t n = (size_t)bench_black_box_u64(UTF8_LEN);
    const uint8_t *buf = g_utf8_buf;
    uint64_t codepoints = 0;
    uint64_t multibyte = 0;
    uint64_t valid = 1;
    size_t i = 0;
    while (i < n) {
        uint8_t b0 = buf[i];
        if (b0 < 0x80u) {
            codepoints++;
            i++;
        } else if (b0 >= 0xC2u && b0 <= 0xDFu) {
            if (i + 1 >= n || (buf[i + 1] & 0xC0u) != 0x80u) { valid = 0; break; }
            codepoints++;
            multibyte++;
            i += 2;
        } else if (b0 >= 0xE0u && b0 <= 0xEFu) {
            if (i + 2 >= n) { valid = 0; break; }
            uint8_t b1 = buf[i + 1];
            uint8_t b2 = buf[i + 2];
            if ((b1 & 0xC0u) != 0x80u || (b2 & 0xC0u) != 0x80u) { valid = 0; break; }
            if ((b0 == 0xE0u && b1 < 0xA0u) || (b0 == 0xEDu && b1 >= 0xA0u)) { valid = 0; break; }
            codepoints++;
            multibyte++;
            i += 3;
        } else if (b0 >= 0xF0u && b0 <= 0xF4u) {
            if (i + 3 >= n) { valid = 0; break; }
            uint8_t b1 = buf[i + 1];
            uint8_t b2 = buf[i + 2];
            uint8_t b3 = buf[i + 3];
            if ((b1 & 0xC0u) != 0x80u || (b2 & 0xC0u) != 0x80u || (b3 & 0xC0u) != 0x80u) { valid = 0; break; }
            if ((b0 == 0xF0u && b1 < 0x90u) || (b0 == 0xF4u && b1 >= 0x90u)) { valid = 0; break; }
            codepoints++;
            multibyte++;
            i += 4;
        } else {
            valid = 0;
            break;
        }
    }
    return codepoints * 1000003ULL + multibyte * 131ULL + valid;
}

static uint64_t bench_utf8_optimized(void) {
    size_t n = (size_t)bench_black_box_u64(UTF8_LEN);
    const uint8_t *buf = g_utf8_buf;
    uint64_t codepoints = 0;
    uint64_t multibyte = 0;
    size_t i = 0;

#ifdef __x86_64__
    const __m256i fe = _mm256_set1_epi8((char)0xFE);
    const __m256i c0 = _mm256_set1_epi8((char)0xC0);
    const __m256i e0 = _mm256_set1_epi8((char)0xE0);
    const __m256i ed = _mm256_set1_epi8((char)0xED);
    const __m256i f0 = _mm256_set1_epi8((char)0xF0);
    const __m256i f4 = _mm256_set1_epi8((char)0xF4);
    const __m256i sign80 = _mm256_set1_epi8((char)0x80);
    const __m256i f4_bias = _mm256_set1_epi8((char)(0xF4 ^ 0x80));

    while (i + 32 <= n) {
        __m256i bytes = _mm256_loadu_si256((const __m256i *)(buf + i));
        uint32_t high = (uint32_t)_mm256_movemask_epi8(bytes);
        if (high == 0u) {
            i += 32;
            codepoints += 32;
            continue;
        }
        __m256i twice = _mm256_add_epi8(bytes, bytes);
        __m256i four_times = _mm256_add_epi8(twice, twice);
        uint32_t bit5 = (uint32_t)_mm256_movemask_epi8(four_times);
        uint32_t bit4 = (uint32_t)_mm256_movemask_epi8(_mm256_add_epi8(four_times, four_times));
        uint32_t lead = high & (uint32_t)_mm256_movemask_epi8(twice);
        uint32_t three_or_more = lead & bit5;
        uint32_t four = three_or_more & bit4;
        uint32_t cont = high ^ lead;
        uint32_t expected = (lead << 1) | (three_or_more << 2) | (four << 3);
        if (expected != cont) break;
        __m256i illegal = _mm256_or_si256(
            _mm256_cmpeq_epi8(_mm256_and_si256(bytes, fe), c0),
            _mm256_cmpgt_epi8(_mm256_xor_si256(bytes, sign80), f4_bias)
        );
        if (_mm256_movemask_epi8(illegal) != 0) break;
        uint32_t e0_next = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(bytes, e0)) << 1;
        uint32_t ed_next = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(bytes, ed)) << 1;
        uint32_t f0_next = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(bytes, f0)) << 1;
        uint32_t f4_next = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(bytes, f4)) << 1;
        uint32_t top = bit5 | bit4;
        if ((e0_next & bit5) != e0_next || (ed_next & bit5) != 0u ||
            (f0_next & top) != f0_next || (f4_next & top) != 0u) break;

        uint32_t tail = (lead & 0x80000000u) ? 1u
                      : (three_or_more & 0x40000000u) ? 2u
                      : (four & 0x20000000u) ? 3u : 0u;
        uint32_t used = 0xFFFFFFFFu >> tail;
        uint32_t count = 32u - tail;
        codepoints += (uint64_t)(count - (uint32_t)__builtin_popcount(cont & used));
        multibyte += (uint64_t)__builtin_popcount(lead & used);
        i += count;
    }
#elif defined(__aarch64__) && defined(__ARM_NEON)
    const uint8x16_t zero = vdupq_n_u8(0);
    const int8x16_t v_neg64 = vdupq_n_s8(-64);
    const uint8x16_t v_c0 = vdupq_n_u8(0xC0u);
    const uint8x16_t v_e0 = vdupq_n_u8(0xE0u);
    const uint8x16_t v_ed = vdupq_n_u8(0xEDu);
    const uint8x16_t v_f0 = vdupq_n_u8(0xF0u);
    const uint8x16_t v_f4 = vdupq_n_u8(0xF4u);
    const uint8x16_t v_fe = vdupq_n_u8(0xFEu);
    const uint8x16_t v_a0 = vdupq_n_u8(0xA0u);
    const uint8x16_t v_90 = vdupq_n_u8(0x90u);

    while (i + 16 <= n) {
        uint8x16_t bytes = vld1q_u8(buf + i);
        if (i + 32 <= n) {
            uint8x16_t b1 = vld1q_u8(buf + i + 16);
            if (vmaxvq_u8(vorrq_u8(bytes, b1)) < 0x80u) {
                i += 32;
                codepoints += 32;
                continue;
            }
        }
        if (vmaxvq_u8(bytes) < 0x80u) {
            i += 16;
            codepoints += 16;
            continue;
        }

        uint8x16_t is_cont = vcltq_s8(vreinterpretq_s8_u8(bytes), v_neg64);
        uint8x16_t is_lead = vcgeq_u8(bytes, v_c0);
        uint8x16_t is_3plus = vcgeq_u8(bytes, v_e0);
        uint8x16_t is_4 = vcgeq_u8(bytes, v_f0);

        uint8x16_t exp1 = vextq_u8(zero, is_lead, 15);
        uint8x16_t exp2 = vextq_u8(zero, is_3plus, 14);
        uint8x16_t exp3 = vextq_u8(zero, is_4, 13);
        uint8x16_t expected = vorrq_u8(vorrq_u8(exp1, exp2), exp3);

        uint8x16_t bad_c0c1 = vceqq_u8(vandq_u8(bytes, v_fe), v_c0);
        uint8x16_t bad_gt_f4 = vcgtq_u8(bytes, v_f4);

        uint8x16_t prev = vextq_u8(zero, bytes, 15);
        uint8x16_t bad_e0 = vandq_u8(vceqq_u8(prev, v_e0), vcltq_u8(bytes, v_a0));
        uint8x16_t bad_ed = vandq_u8(vceqq_u8(prev, v_ed), vcgeq_u8(bytes, v_a0));
        uint8x16_t bad_f0 = vandq_u8(vceqq_u8(prev, v_f0), vcltq_u8(bytes, v_90));
        uint8x16_t bad_f4 = vandq_u8(vceqq_u8(prev, v_f4), vcgeq_u8(bytes, v_90));

        uint8x16_t err = vorrq_u8(
            vorrq_u8(veorq_u8(expected, is_cont), vorrq_u8(bad_c0c1, bad_gt_f4)),
            vorrq_u8(vorrq_u8(bad_e0, bad_ed), vorrq_u8(bad_f0, bad_f4))
        );
        if (vmaxvq_u8(err) != 0u) break;

        size_t tail = (buf[i + 15] >= 0xC0u) ? 1u
                    : (buf[i + 14] >= 0xE0u) ? 2u
                    : (buf[i + 13] >= 0xF0u) ? 3u : 0u;

        uint64_t total_cont = (uint64_t)(uint8_t)(0u - (unsigned)vaddvq_u8(is_cont));
        uint64_t total_lead = (uint64_t)(uint8_t)(0u - (unsigned)vaddvq_u8(is_lead));
        size_t count = 16u - tail;
        uint64_t used_cont = total_cont - (tail > 0u ? (uint64_t)(tail - 1u) : 0ULL);
        uint64_t used_lead = total_lead - (tail > 0u ? 1ULL : 0ULL);
        codepoints += (uint64_t)count - used_cont;
        multibyte += used_lead;
        i += count;
    }
#endif

    uint64_t valid = 1;
    while (i < n) {
        uint8_t b0 = buf[i];
        if (b0 < 0x80u) {
            codepoints++;
            i++;
        } else if (b0 >= 0xC2u && b0 <= 0xDFu) {
            if (i + 1 >= n || (buf[i + 1] & 0xC0u) != 0x80u) { valid = 0; break; }
            codepoints++;
            multibyte++;
            i += 2;
        } else if (b0 >= 0xE0u && b0 <= 0xEFu) {
            if (i + 2 >= n) { valid = 0; break; }
            uint8_t b1 = buf[i + 1];
            uint8_t b2 = buf[i + 2];
            if ((b1 & 0xC0u) != 0x80u || (b2 & 0xC0u) != 0x80u) { valid = 0; break; }
            if ((b0 == 0xE0u && b1 < 0xA0u) || (b0 == 0xEDu && b1 >= 0xA0u)) { valid = 0; break; }
            codepoints++;
            multibyte++;
            i += 3;
        } else if (b0 >= 0xF0u && b0 <= 0xF4u) {
            if (i + 3 >= n) { valid = 0; break; }
            uint8_t b1 = buf[i + 1];
            uint8_t b2 = buf[i + 2];
            uint8_t b3 = buf[i + 3];
            if ((b1 & 0xC0u) != 0x80u || (b2 & 0xC0u) != 0x80u || (b3 & 0xC0u) != 0x80u) { valid = 0; break; }
            if ((b0 == 0xF0u && b1 < 0x90u) || (b0 == 0xF4u && b1 >= 0x90u)) { valid = 0; break; }
            codepoints++;
            multibyte++;
            i += 4;
        } else {
            valid = 0;
            break;
        }
    }
    return codepoints * 1000003ULL + multibyte * 131ULL + valid;
}

int main(void) {
    init_data_and_crc_tables();
    init_varint_data();
    init_utf8_data();

    bench_run("crc32", "idiomatic", bench_crc32_idiomatic, 15000000ULL, 15);
    bench_run("crc32", "optimized", bench_crc32_optimized, 15000000ULL, 15);
    bench_run("xxhash64", "idiomatic", bench_xxhash64_idiomatic, 15000000ULL, 15);
    bench_run("xxhash64", "optimized", bench_xxhash64_optimized, 15000000ULL, 15);
    bench_run("varint_codec", "idiomatic", bench_varint_idiomatic, 15000000ULL, 15);
    bench_run("varint_codec", "optimized", bench_varint_optimized, 15000000ULL, 15);
    bench_run("utf8_count", "idiomatic", bench_utf8_idiomatic, 15000000ULL, 15);
    bench_run("utf8_count", "optimized", bench_utf8_optimized, 15000000ULL, 15);
    return 0;
}

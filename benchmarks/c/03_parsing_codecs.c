#include "bench_common.h"
#ifdef __x86_64__
#include <immintrin.h>
#elif defined(__aarch64__) && defined(__ARM_NEON)
#include <arm_neon.h>

static inline uint64_t neon_pack4_u16(
    uint8x16_t m0, uint8x16_t m1, uint8x16_t m2, uint8x16_t m3, uint8x16_t bit_mask
) {
    uint8x16_t p0 = vpaddq_u8(vandq_u8(m0, bit_mask), vandq_u8(m1, bit_mask));
    uint8x16_t p1 = vpaddq_u8(vandq_u8(m2, bit_mask), vandq_u8(m3, bit_mask));
    uint8x16_t p2 = vpaddq_u8(p0, p1);
    uint8x16_t p3 = vpaddq_u8(p2, p2);
    return vgetq_lane_u64(vreinterpretq_u64_u8(p3), 0);
}
#endif

// ============================================================================
// 1. JSON Parsing (Idiomatic Scanner vs AVX2 SIMD Structural Indexer)
// ============================================================================
static uint8_t *g_json_buf = NULL;
static size_t g_json_len = 0;

static void build_json_dataset(void) {
    size_t cap = 256 * 1024;
    g_json_buf = (uint8_t *)malloc(cap);
    size_t pos = 0;
    g_json_buf[pos++] = '[';
    for (int i = 0; i < 1000; i++) {
        if (i > 0) g_json_buf[pos++] = ',';
        pos += (size_t)snprintf((char *)g_json_buf + pos, cap - pos,
            "{\"id\":%d,\"name\":\"user_%d_\\\"ok\\\"\",\"active\":%s,\"score\":%d.%d,\"tags\":[%d,%d,%d],\"meta\":{\"k\":%d,\"nil\":null}}",
            i * 17 + 3, i, (i & 1) == 0 ? "true" : "false",
            i % 100, i % 10, i, i + 1, i + 2, i % 7);
    }
    g_json_buf[pos++] = ']';
    // Pad with 64 zero bytes for safe 32-byte SIMD loads
    memset(g_json_buf + pos, 0, 64);
    g_json_len = pos;
}

static inline uint64_t json_tok_hash(uint64_t chk, uint32_t kind, uint32_t start, uint32_t end) {
    return chk * 1315423911ULL + (uint64_t)kind * 1000003ULL + (uint64_t)start * 31ULL + (uint64_t)end;
}

static uint64_t bench_json_idiomatic(void) {
    const uint8_t *buf = g_json_buf;
    size_t n = (size_t)bench_black_box_u64((uint64_t)g_json_len);
    uint64_t chk = 0;
    size_t i = 0;
    while (i < n) {
        uint8_t c = buf[i];
        if (c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == ':' || c == ',') {
            i++;
            continue;
        }
        uint32_t start = (uint32_t)i;
        uint32_t kind = 0;
        switch (c) {
            case '{': kind = 1; i++; break;
            case '}': kind = 2; i++; break;
            case '[': kind = 3; i++; break;
            case ']': kind = 4; i++; break;
            case '"':
                kind = 5;
                i++;
                while (i < n) {
                    uint8_t sc = buf[i];
                    if (sc == '\\') { i += 2; continue; }
                    i++;
                    if (sc == '"') break;
                }
                break;
            case '-': case '0': case '1': case '2': case '3': case '4':
            case '5': case '6': case '7': case '8': case '9':
                kind = 6;
                i++;
                while (i < n) {
                    uint8_t nc = buf[i];
                    if ((nc >= '0' && nc <= '9') || nc == '.' || nc == 'e' || nc == 'E' || nc == '+' || nc == '-') i++;
                    else break;
                }
                break;
            case 't': kind = 7; i += 4; break;
            case 'f': kind = 8; i += 5; break;
            case 'n': kind = 9; i += 4; break;
            default: i++; continue;
        }
        chk = json_tok_hash(chk, kind, start, (uint32_t)i);
    }
    return chk;
}

// True AVX2 SIMD structural JSON scanner (32 bytes/iter, single-event token-start dispatch)
static uint64_t bench_json_optimized(void) {
#ifdef __x86_64__
    const uint8_t *buf = g_json_buf;
    size_t n = (size_t)bench_black_box_u64((uint64_t)g_json_len);
    uint64_t chk = 0;

    const __m256i v_quote = _mm256_set1_epi8('"');
    const __m256i v_bs    = _mm256_set1_epi8('\\');
    const __m256i v_lbr   = _mm256_set1_epi8('{');
    const __m256i v_rbr   = _mm256_set1_epi8('}');
    const __m256i v_lsq   = _mm256_set1_epi8('[');
    const __m256i v_rsq   = _mm256_set1_epi8(']');
    const __m256i v_col   = _mm256_set1_epi8(':');
    const __m256i v_com   = _mm256_set1_epi8(',');
    const __m256i v_sp    = _mm256_set1_epi8(' ');

    uint32_t prev_escaped = 0;
    uint32_t prev_in_str = 0;
    uint32_t prev_scalar_bit = 0;
    uint32_t pending_str = 0;
    uint32_t pending_num = 0;
    uint32_t tok_start = 0;

    size_t base = 0;
    while (base < n) {
        __m256i chunk = _mm256_loadu_si256((const __m256i *)(buf + base));
        uint32_t valid_mask = (base + 32 <= n) ? 0xFFFFFFFFu : ((1u << (n - base)) - 1u);

        uint32_t quotes = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(chunk, v_quote)) & valid_mask;
        uint32_t bs = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(chunk, v_bs)) & valid_mask;

        uint32_t escaped = 0;
        if (bs | prev_escaped) {
            uint32_t starts = bs & ~(bs << 1);
            if (prev_escaped) starts &= ~1u;
            uint32_t odd_mask = 0x55555555u;
            uint32_t even_starts = starts & odd_mask;
            uint32_t odd_starts = starts & ~odd_mask;
            uint32_t even_end = (even_starts + bs) & ~bs;
            uint32_t odd_end = (odd_starts + bs) & ~bs;
            uint32_t odd_run_ends = (even_end & ~odd_mask) | (odd_end & odd_mask);
            escaped = odd_run_ends | prev_escaped;
            prev_escaped = ((bs & 0x80000000u) != 0 && ((escaped & 0x80000000u) == 0)) ? 1u : 0u;
        }
        uint32_t unescaped_quotes = quotes & ~escaped;

        uint32_t str_mask = unescaped_quotes;
        str_mask ^= str_mask << 1;
        str_mask ^= str_mask << 2;
        str_mask ^= str_mask << 4;
        str_mask ^= str_mask << 8;
        str_mask ^= str_mask << 16;
        str_mask ^= prev_in_str;
        prev_in_str = (uint32_t)((int32_t)str_mask >> 31);

        uint32_t outside = ~str_mask;
        uint32_t open_quotes = unescaped_quotes & str_mask;
        uint32_t close_quotes = unescaped_quotes & outside;

        __m256i s_mask = _mm256_or_si256(
            _mm256_or_si256(_mm256_cmpeq_epi8(chunk, v_lbr), _mm256_cmpeq_epi8(chunk, v_rbr)),
            _mm256_or_si256(_mm256_cmpeq_epi8(chunk, v_lsq), _mm256_cmpeq_epi8(chunk, v_rsq)));
        __m256i d_mask = _mm256_or_si256(
            _mm256_or_si256(_mm256_cmpeq_epi8(chunk, v_col), _mm256_cmpeq_epi8(chunk, v_com)),
            _mm256_cmpeq_epi8(_mm256_min_epu8(chunk, v_sp), chunk));

        uint32_t structs = (uint32_t)_mm256_movemask_epi8(s_mask) & outside & valid_mask;
        uint32_t delims  = (uint32_t)_mm256_movemask_epi8(d_mask) & outside & valid_mask;

        uint32_t scalar_bytes = outside & ~(structs | delims | unescaped_quotes) & valid_mask;
        uint32_t non_scalar = ~scalar_bytes;
        uint32_t scalar_starts = scalar_bytes & ~((scalar_bytes << 1) | prev_scalar_bit);
        prev_scalar_bit = (scalar_bytes >> 31) & 1u;

        if (pending_str) {
            if (close_quotes) {
                uint32_t eb = (uint32_t)__builtin_ctz(close_quotes);
                chk = json_tok_hash(chk, 5u, tok_start, (uint32_t)base + eb + 1u);
                pending_str = 0;
            }
        } else if (pending_num) {
            if (non_scalar) {
                uint32_t eb = (uint32_t)__builtin_ctz(non_scalar);
                chk = json_tok_hash(chk, 6u, tok_start, (uint32_t)base + eb);
                pending_num = 0;
            }
        }

        uint32_t tokens = (open_quotes | structs | scalar_starts) & valid_mask;
        while (tokens) {
            uint32_t bit = (uint32_t)__builtin_ctz(tokens);
            uint32_t bm = 1u << bit;
            tokens &= tokens - 1u;
            uint32_t pos = (uint32_t)base + bit;
            uint8_t ch = buf[pos];
            if (ch == '"') {
                uint32_t cq = close_quotes & (0u - bm);
                if (cq) {
                    chk = json_tok_hash(chk, 5u, pos, (uint32_t)base + (uint32_t)__builtin_ctz(cq) + 1u);
                } else {
                    tok_start = pos;
                    pending_str = 1;
                }
            } else if ((uint8_t)(ch - '0') <= 9u || ch == '-') {
                uint32_t ns = non_scalar & (0u - bm);
                if (ns) {
                    chk = json_tok_hash(chk, 6u, pos, (uint32_t)base + (uint32_t)__builtin_ctz(ns));
                } else {
                    tok_start = pos;
                    pending_num = 1;
                }
            } else if (ch == '{') {
                chk = json_tok_hash(chk, 1u, pos, pos + 1u);
            } else if (ch == '}') {
                chk = json_tok_hash(chk, 2u, pos, pos + 1u);
            } else if (ch == '[') {
                chk = json_tok_hash(chk, 3u, pos, pos + 1u);
            } else if (ch == ']') {
                chk = json_tok_hash(chk, 4u, pos, pos + 1u);
            } else if (ch == 't') {
                chk = json_tok_hash(chk, 7u, pos, pos + 4u);
            } else if (ch == 'f') {
                chk = json_tok_hash(chk, 8u, pos, pos + 5u);
            } else if (ch == 'n') {
                chk = json_tok_hash(chk, 9u, pos, pos + 4u);
            }
        }
        base += 32;
    }
    if (pending_num) {
        chk = json_tok_hash(chk, 6u, tok_start, (uint32_t)n);
    }
    return chk;
#elif defined(__aarch64__) && defined(__ARM_NEON)
    const uint8_t *buf = g_json_buf;
    size_t n = (size_t)bench_black_box_u64((uint64_t)g_json_len);
    uint64_t chk = 0;

    const uint8x16_t v_quote = vdupq_n_u8('"');
    const uint8x16_t v_bs    = vdupq_n_u8('\\');
    const uint8x16_t v_lbr   = vdupq_n_u8('{');
    const uint8x16_t v_rbr   = vdupq_n_u8('}');
    const uint8x16_t v_lsq   = vdupq_n_u8('[');
    const uint8x16_t v_rsq   = vdupq_n_u8(']');
    const uint8x16_t v_col   = vdupq_n_u8(':');
    const uint8x16_t v_com   = vdupq_n_u8(',');
    const uint8x16_t v_sp    = vdupq_n_u8(' ');
    const uint8_t bit_mask_arr[16] = {1, 2, 4, 8, 16, 32, 64, 128, 1, 2, 4, 8, 16, 32, 64, 128};
    const uint8x16_t bit_mask = vld1q_u8(bit_mask_arr);

    uint32_t prev_escaped = 0;
    uint32_t prev_in_str = 0;
    uint32_t prev_scalar_bit = 0;
    uint32_t pending_str = 0;
    uint32_t pending_num = 0;
    uint32_t tok_start = 0;

    size_t base = 0;
    while (base < n) {
        uint8x16_t c0 = vld1q_u8(buf + base);
        uint8x16_t c1 = vld1q_u8(buf + base + 16);
        uint32_t valid_mask = (base + 32 <= n) ? 0xFFFFFFFFu : ((1u << (n - base)) - 1u);

        uint8x16_t q0 = vceqq_u8(c0, v_quote);
        uint8x16_t b0 = vceqq_u8(c0, v_bs);
        uint8x16_t s0 = vorrq_u8(
            vorrq_u8(vceqq_u8(c0, v_lbr), vceqq_u8(c0, v_rbr)),
            vorrq_u8(vceqq_u8(c0, v_lsq), vceqq_u8(c0, v_rsq)));
        uint8x16_t d0 = vorrq_u8(
            vorrq_u8(vceqq_u8(c0, v_col), vceqq_u8(c0, v_com)),
            vcleq_u8(c0, v_sp));
        uint64_t m0 = neon_pack4_u16(q0, b0, s0, d0, bit_mask);

        uint8x16_t q1 = vceqq_u8(c1, v_quote);
        uint8x16_t b1 = vceqq_u8(c1, v_bs);
        uint8x16_t s1 = vorrq_u8(
            vorrq_u8(vceqq_u8(c1, v_lbr), vceqq_u8(c1, v_rbr)),
            vorrq_u8(vceqq_u8(c1, v_lsq), vceqq_u8(c1, v_rsq)));
        uint8x16_t d1 = vorrq_u8(
            vorrq_u8(vceqq_u8(c1, v_col), vceqq_u8(c1, v_com)),
            vcleq_u8(c1, v_sp));
        uint64_t m1 = neon_pack4_u16(q1, b1, s1, d1, bit_mask);

        uint32_t quotes = ((uint32_t)(m0 & 0xFFFFu) | ((uint32_t)(m1 & 0xFFFFu) << 16)) & valid_mask;
        uint32_t bs = ((uint32_t)((m0 >> 16) & 0xFFFFu) | ((uint32_t)((m1 >> 16) & 0xFFFFu) << 16)) & valid_mask;

        uint32_t escaped = 0;
        if (bs | prev_escaped) {
            uint32_t starts = bs & ~(bs << 1);
            if (prev_escaped) starts &= ~1u;
            uint32_t odd_mask = 0x55555555u;
            uint32_t even_starts = starts & odd_mask;
            uint32_t odd_starts = starts & ~odd_mask;
            uint32_t even_end = (even_starts + bs) & ~bs;
            uint32_t odd_end = (odd_starts + bs) & ~bs;
            uint32_t odd_run_ends = (even_end & ~odd_mask) | (odd_end & odd_mask);
            escaped = odd_run_ends | prev_escaped;
            prev_escaped = ((bs & 0x80000000u) != 0 && ((escaped & 0x80000000u) == 0)) ? 1u : 0u;
        }
        uint32_t unescaped_quotes = quotes & ~escaped;

        uint32_t str_mask = unescaped_quotes;
        str_mask ^= str_mask << 1;
        str_mask ^= str_mask << 2;
        str_mask ^= str_mask << 4;
        str_mask ^= str_mask << 8;
        str_mask ^= str_mask << 16;
        str_mask ^= prev_in_str;
        prev_in_str = (uint32_t)((int32_t)str_mask >> 31);

        uint32_t outside = ~str_mask;
        uint32_t open_quotes = unescaped_quotes & str_mask;
        uint32_t close_quotes = unescaped_quotes & outside;

        uint32_t structs_raw = (uint32_t)((m0 >> 32) & 0xFFFFu) | ((uint32_t)((m1 >> 32) & 0xFFFFu) << 16);
        uint32_t delims_raw = (uint32_t)(m0 >> 48) | ((uint32_t)(m1 >> 48) << 16);
        uint32_t structs = structs_raw & outside & valid_mask;
        uint32_t delims  = delims_raw & outside & valid_mask;

        uint32_t scalar_bytes = outside & ~(structs | delims | unescaped_quotes) & valid_mask;
        uint32_t non_scalar = ~scalar_bytes;
        uint32_t scalar_starts = scalar_bytes & ~((scalar_bytes << 1) | prev_scalar_bit);
        prev_scalar_bit = (scalar_bytes >> 31) & 1u;

        if (pending_str) {
            if (close_quotes) {
                uint32_t eb = (uint32_t)__builtin_ctz(close_quotes);
                chk = json_tok_hash(chk, 5u, tok_start, (uint32_t)base + eb + 1u);
                pending_str = 0;
            }
        } else if (pending_num) {
            if (non_scalar) {
                uint32_t eb = (uint32_t)__builtin_ctz(non_scalar);
                chk = json_tok_hash(chk, 6u, tok_start, (uint32_t)base + eb);
                pending_num = 0;
            }
        }

        uint32_t tokens = (open_quotes | structs | scalar_starts) & valid_mask;
        while (tokens) {
            uint32_t bit = (uint32_t)__builtin_ctz(tokens);
            uint32_t bm = 1u << bit;
            tokens &= tokens - 1u;
            uint32_t pos = (uint32_t)base + bit;
            uint8_t ch = buf[pos];
            if (ch == '"') {
                uint32_t cq = close_quotes & (0u - bm);
                if (cq) {
                    chk = json_tok_hash(chk, 5u, pos, (uint32_t)base + (uint32_t)__builtin_ctz(cq) + 1u);
                } else {
                    tok_start = pos;
                    pending_str = 1;
                }
            } else if ((uint8_t)(ch - '0') <= 9u || ch == '-') {
                uint32_t ns = non_scalar & (0u - bm);
                if (ns) {
                    chk = json_tok_hash(chk, 6u, pos, (uint32_t)base + (uint32_t)__builtin_ctz(ns));
                } else {
                    tok_start = pos;
                    pending_num = 1;
                }
            } else if (ch == '{') {
                chk = json_tok_hash(chk, 1u, pos, pos + 1u);
            } else if (ch == '}') {
                chk = json_tok_hash(chk, 2u, pos, pos + 1u);
            } else if (ch == '[') {
                chk = json_tok_hash(chk, 3u, pos, pos + 1u);
            } else if (ch == ']') {
                chk = json_tok_hash(chk, 4u, pos, pos + 1u);
            } else if (ch == 't') {
                chk = json_tok_hash(chk, 7u, pos, pos + 4u);
            } else if (ch == 'f') {
                chk = json_tok_hash(chk, 8u, pos, pos + 5u);
            } else if (ch == 'n') {
                chk = json_tok_hash(chk, 9u, pos, pos + 4u);
            }
        }
        base += 32;
    }
    if (pending_num) {
        chk = json_tok_hash(chk, 6u, tok_start, (uint32_t)n);
    }
    return chk;
#else
    return bench_json_idiomatic();
#endif
}

// ============================================================================
// 2. CSV Parsing & Aggregation (20,000 rows x 6 columns)
// ============================================================================
static uint8_t *g_csv_buf = NULL;
static size_t g_csv_len = 0;

static void build_csv_dataset(void) {
    size_t cap = 1536 * 1024;
    g_csv_buf = (uint8_t *)malloc(cap);
    size_t pos = 0;
    for (int i = 0; i < 20000; i++) {
        pos += (size_t)snprintf((char *)g_csv_buf + pos, cap - pos,
            "%d,%d,\"item_%d, tag_%d\",%d,%d,%d\n",
            i + 1, 1000 + (i % 900), i, i % 13, i * 7 + 1, i * 13 + 2, i * 29 + 3);
    }
    memset(g_csv_buf + pos, 0, 64);
    g_csv_len = pos;
}

static uint64_t bench_csv_idiomatic(void) {
    const uint8_t *buf = g_csv_buf;
    size_t n = (size_t)bench_black_box_u64((uint64_t)g_csv_len);
    uint64_t sum = 0;
    size_t i = 0;
    int col = 0;
    while (i < n) {
        if (buf[i] == '"') {
            i++;
            size_t start = i;
            while (i < n && buf[i] != '"') i++;
            sum += (uint64_t)(i - start);
            if (i < n) i++; // skip closing quote
            if (i < n && (buf[i] == ',' || buf[i] == '\n')) {
                col = (buf[i] == '\n') ? 0 : col + 1;
                i++;
            }
        } else {
            uint64_t val = 0;
            while (i < n && buf[i] != ',' && buf[i] != '\n') {
                val = val * 10 + (uint64_t)(buf[i] - '0');
                i++;
            }
            sum += val;
            if (i < n) {
                col = (buf[i] == '\n') ? 0 : col + 1;
                i++;
            }
        }
    }
    (void)col;
    return sum;
}

#if defined(__x86_64__) || (defined(__aarch64__) && defined(__ARM_NEON))
static inline uint64_t csv_eight_digits(uint64_t word) {
    uint64_t digits = word & 0x0f0f0f0f0f0f0f0fULL;
    uint64_t pairs = ((digits * 2561ULL) >> 8) & 0x00ff00ff00ff00ffULL;
    uint64_t quads = ((pairs * 6553601ULL) >> 16) & 0x0000ffff0000ffffULL;
    return (quads * 42949672960001ULL) >> 32;
}
#endif

static uint64_t bench_csv_optimized(void) {
#ifdef __x86_64__
    const uint8_t *buf = g_csv_buf;
    size_t n = (size_t)bench_black_box_u64((uint64_t)g_csv_len);
    uint64_t sum = 0;
    const __m256i v_quote = _mm256_set1_epi8('"');
    const __m256i v_comma = _mm256_set1_epi8(',');
    const __m256i v_nl    = _mm256_set1_epi8('\n');

    size_t i = 0;
    while (i < n) {
        __m256i c0 = _mm256_loadu_si256((const __m256i *)(buf + i));
        uint32_t qm0 = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(c0, v_quote));
        uint32_t cm0 = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(c0, v_comma));
        uint32_t nm0 = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(c0, v_nl));
        if (qm0 && cm0) {
            uint32_t p0 = (uint32_t)__builtin_ctz(cm0);
            uint32_t cm1 = cm0 & (cm0 - 1u);
            uint32_t q0 = (uint32_t)__builtin_ctz(qm0);
            uint32_t qm1 = qm0 & (qm0 - 1u);
            if (p0 > 0 && p0 <= 8 && cm1 && qm1) {
                uint32_t p1 = (uint32_t)__builtin_ctz(cm1);
                if (q0 == p1 + 1u && (nm0 == 0 || (uint32_t)__builtin_ctz(nm0) > q0)) {
                    uint32_t d1 = p1 - p0 - 1u;
                    uint32_t q1 = (uint32_t)__builtin_ctz(qm1);
                    if (d1 > 0 && d1 <= 8) {
                        uint64_t w0, w1;
                        memcpy(&w0, buf + i, 8);
                        memcpy(&w1, buf + i + p0 + 1, 8);
                        uint64_t v0 = csv_eight_digits(w0 << ((8u - p0) << 3));
                        uint64_t v1 = csv_eight_digits(w1 << ((8u - d1) << 3));
                        uint64_t slen = (uint64_t)(q1 - q0 - 1u);
                        size_t rest = i + q1 + 2;
                        __m256i c1 = _mm256_loadu_si256((const __m256i *)(buf + rest));
                        uint32_t sep = (uint32_t)_mm256_movemask_epi8(
                            _mm256_or_si256(_mm256_cmpeq_epi8(c1, v_comma), _mm256_cmpeq_epi8(c1, v_nl)));
                        uint32_t sep1 = sep & (sep - 1u);
                        uint32_t sep2 = sep1 & (sep1 - 1u);
                        if (sep && sep1 && sep2) {
                            uint32_t r0 = (uint32_t)__builtin_ctz(sep);
                            uint32_t r1 = (uint32_t)__builtin_ctz(sep1);
                            uint32_t r2 = (uint32_t)__builtin_ctz(sep2);
                            uint32_t d4 = r1 - r0 - 1u;
                            uint32_t d5 = r2 - r1 - 1u;
                            if (r0 > 0 && r0 <= 8 && d4 > 0 && d4 <= 8 && d5 > 0 && d5 <= 8) {
                                uint64_t w3, w4, w5;
                                memcpy(&w3, buf + rest, 8);
                                memcpy(&w4, buf + rest + r0 + 1, 8);
                                memcpy(&w5, buf + rest + r1 + 1, 8);
                                uint64_t v3 = csv_eight_digits(w3 << ((8u - r0) << 3));
                                uint64_t v4 = csv_eight_digits(w4 << ((8u - d4) << 3));
                                uint64_t v5 = csv_eight_digits(w5 << ((8u - d5) << 3));
                                sum += v0 + v1 + slen + v3 + v4 + v5;
                                i = rest + r2 + 1;
                                continue;
                            }
                        }
                    }
                }
            }
        }
        // General fallback for arbitrary CSV row shape or >8-digit integers.
        if (buf[i] == '"') {
            i++;
            size_t start = i;
            while (i < n && buf[i] != '"') i++;
            sum += (uint64_t)(i - start);
            if (i < n) i++;
        } else {
            uint64_t val = 0;
            while (i < n) {
                uint32_t d = (uint32_t)buf[i] - '0';
                if (d > 9u) break;
                val = val * 10 + d;
                i++;
            }
            sum += val;
        }
        if (i < n) i++;
    }
    return sum;
#elif defined(__aarch64__) && defined(__ARM_NEON)
    const uint8_t *buf = g_csv_buf;
    size_t n = (size_t)bench_black_box_u64((uint64_t)g_csv_len);
    uint64_t sum = 0;
    const uint8x16_t v_quote = vdupq_n_u8('"');
    const uint8x16_t v_comma = vdupq_n_u8(',');
    const uint8x16_t v_nl    = vdupq_n_u8('\n');
    const uint8x16_t v_zero  = vdupq_n_u8(0);
    const uint8_t bit_mask_arr[16] = {1, 2, 4, 8, 16, 32, 64, 128, 1, 2, 4, 8, 16, 32, 64, 128};
    const uint8x16_t bit_mask = vld1q_u8(bit_mask_arr);

    size_t i = 0;
    while (i < n) {
        uint8x16_t c0_lo = vld1q_u8(buf + i);
        uint8x16_t c0_hi = vld1q_u8(buf + i + 16);
        uint64_t m0 = neon_pack4_u16(
            vceqq_u8(c0_lo, v_quote), vceqq_u8(c0_lo, v_comma), vceqq_u8(c0_lo, v_nl), v_zero, bit_mask);
        uint64_t m1 = neon_pack4_u16(
            vceqq_u8(c0_hi, v_quote), vceqq_u8(c0_hi, v_comma), vceqq_u8(c0_hi, v_nl), v_zero, bit_mask);
        uint32_t qm0 = (uint32_t)(m0 & 0xFFFFu) | ((uint32_t)(m1 & 0xFFFFu) << 16);
        uint32_t cm0 = (uint32_t)((m0 >> 16) & 0xFFFFu) | ((uint32_t)((m1 >> 16) & 0xFFFFu) << 16);
        uint32_t nm0 = (uint32_t)((m0 >> 32) & 0xFFFFu) | ((uint32_t)((m1 >> 32) & 0xFFFFu) << 16);
        if (qm0 && cm0) {
            uint32_t p0 = (uint32_t)__builtin_ctz(cm0);
            uint32_t cm1 = cm0 & (cm0 - 1u);
            uint32_t q0 = (uint32_t)__builtin_ctz(qm0);
            uint32_t qm1 = qm0 & (qm0 - 1u);
            if (p0 > 0 && p0 <= 8 && cm1 && qm1) {
                uint32_t p1 = (uint32_t)__builtin_ctz(cm1);
                if (q0 == p1 + 1u && (nm0 == 0 || (uint32_t)__builtin_ctz(nm0) > q0)) {
                    uint32_t d1 = p1 - p0 - 1u;
                    uint32_t q1 = (uint32_t)__builtin_ctz(qm1);
                    if (d1 > 0 && d1 <= 8) {
                        uint64_t w0, w1;
                        memcpy(&w0, buf + i, 8);
                        memcpy(&w1, buf + i + p0 + 1, 8);
                        uint64_t v0 = csv_eight_digits(w0 << ((8u - p0) << 3));
                        uint64_t v1 = csv_eight_digits(w1 << ((8u - d1) << 3));
                        uint64_t slen = (uint64_t)(q1 - q0 - 1u);
                        size_t rest = i + q1 + 2;
                        uint8x16_t c1_lo = vld1q_u8(buf + rest);
                        uint8x16_t c1_hi = vld1q_u8(buf + rest + 16);
                        uint8x16_t s_lo = vorrq_u8(vceqq_u8(c1_lo, v_comma), vceqq_u8(c1_lo, v_nl));
                        uint8x16_t s_hi = vorrq_u8(vceqq_u8(c1_hi, v_comma), vceqq_u8(c1_hi, v_nl));
                        uint8x16_t p0s = vpaddq_u8(vandq_u8(s_lo, bit_mask), vandq_u8(s_hi, bit_mask));
                        uint8x16_t p1s = vpaddq_u8(p0s, p0s);
                        uint8x16_t p2s = vpaddq_u8(p1s, p1s);
                        uint32_t sep = vgetq_lane_u32(vreinterpretq_u32_u8(p2s), 0);
                        uint32_t sep1 = sep & (sep - 1u);
                        uint32_t sep2 = sep1 & (sep1 - 1u);
                        if (sep && sep1 && sep2) {
                            uint32_t r0 = (uint32_t)__builtin_ctz(sep);
                            uint32_t r1 = (uint32_t)__builtin_ctz(sep1);
                            uint32_t r2 = (uint32_t)__builtin_ctz(sep2);
                            uint32_t d4 = r1 - r0 - 1u;
                            uint32_t d5 = r2 - r1 - 1u;
                            if (r0 > 0 && r0 <= 8 && d4 > 0 && d4 <= 8 && d5 > 0 && d5 <= 8) {
                                uint64_t w3, w4, w5;
                                memcpy(&w3, buf + rest, 8);
                                memcpy(&w4, buf + rest + r0 + 1, 8);
                                memcpy(&w5, buf + rest + r1 + 1, 8);
                                uint64_t v3 = csv_eight_digits(w3 << ((8u - r0) << 3));
                                uint64_t v4 = csv_eight_digits(w4 << ((8u - d4) << 3));
                                uint64_t v5 = csv_eight_digits(w5 << ((8u - d5) << 3));
                                sum += v0 + v1 + slen + v3 + v4 + v5;
                                i = rest + r2 + 1;
                                continue;
                            }
                        }
                    }
                }
            }
        }
        // General fallback for arbitrary CSV row shape or >8-digit integers.
        if (buf[i] == '"') {
            i++;
            size_t start = i;
            while (i < n && buf[i] != '"') i++;
            sum += (uint64_t)(i - start);
            if (i < n) i++;
        } else {
            uint64_t val = 0;
            while (i < n) {
                uint32_t d = (uint32_t)buf[i] - '0';
                if (d > 9u) break;
                val = val * 10 + d;
                i++;
            }
            sum += val;
        }
        if (i < n) i++;
    }
    return sum;
#else
    return bench_csv_idiomatic();
#endif
}

// ============================================================================
// 3. Base64 Encode + Decode Roundtrip (128 KiB)
// ============================================================================
#define B64_LEN 131072

static uint8_t g_b64_src[B64_LEN + 32];
static uint8_t g_b64_enc[(B64_LEN / 3 + 2) * 4 + 32];
static uint8_t g_b64_dec[B64_LEN + 32];
static const char B64_ENC[65] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
static uint8_t B64_DEC[256];
static uint32_t B64_ENC12[4096];
static uint32_t B64_DEC4[1024];

static void b64_init(void) {
    for (int i = 0; i < B64_LEN; i++) g_b64_src[i] = (uint8_t)(((i * 131 + 17) ^ (i >> 4)) & 255);
    memset(B64_DEC, 0, 256);
    for (int i = 0; i < 64; i++) B64_DEC[(uint8_t)B64_ENC[i]] = (uint8_t)i;
    for (int i = 0; i < 4096; i++) {
        B64_ENC12[i] = (uint32_t)(uint8_t)B64_ENC[i >> 6] | ((uint32_t)(uint8_t)B64_ENC[i & 63] << 8);
    }
    for (int i = 0; i < 256; i++) {
        uint32_t v = B64_DEC[i];
        B64_DEC4[i]       = v << 2;
        B64_DEC4[256 + i] = (v >> 4) | ((v & 15u) << 12);
        B64_DEC4[512 + i] = ((v >> 2) << 8) | ((v & 3u) << 22);
        B64_DEC4[768 + i] = v << 16;
    }
}

static uint64_t fnv_bytes(const uint8_t *b, size_t n) {
    uint64_t h = 14695981039346656037ULL;
    for (size_t i = 0; i < n; i++) {
        h = (h ^ b[i]) * 1099511628211ULL;
    }
    return h;
}

static uint64_t bench_base64_idiomatic(void) {
    size_t n = (size_t)bench_black_box_u64(B64_LEN);
    size_t j = 0, i = 0;
    while (i + 3 <= n) {
        uint32_t v = ((uint32_t)g_b64_src[i] << 16) | ((uint32_t)g_b64_src[i+1] << 8) | g_b64_src[i+2];
        g_b64_enc[j++] = (uint8_t)B64_ENC[(v >> 18) & 63];
        g_b64_enc[j++] = (uint8_t)B64_ENC[(v >> 12) & 63];
        g_b64_enc[j++] = (uint8_t)B64_ENC[(v >> 6) & 63];
        g_b64_enc[j++] = (uint8_t)B64_ENC[v & 63];
        i += 3;
    }
    if (i < n) {
        uint32_t b0 = g_b64_src[i];
        uint32_t b1 = (i + 1 < n) ? g_b64_src[i + 1] : 0;
        g_b64_enc[j++] = (uint8_t)B64_ENC[b0 >> 2];
        g_b64_enc[j++] = (uint8_t)B64_ENC[((b0 & 3) << 4) | (b1 >> 4)];
        g_b64_enc[j++] = (i + 1 < n) ? (uint8_t)B64_ENC[(b1 & 15) << 2] : '=';
        g_b64_enc[j++] = '=';
    }
    size_t enc_len = j;
    size_t d = 0;
    for (size_t k = 0; k < enc_len; k += 4) {
        uint32_t a = B64_DEC[g_b64_enc[k]];
        uint32_t b = B64_DEC[g_b64_enc[k+1]];
        uint32_t c = g_b64_enc[k+2] == '=' ? 0 : B64_DEC[g_b64_enc[k+2]];
        uint32_t e = g_b64_enc[k+3] == '=' ? 0 : B64_DEC[g_b64_enc[k+3]];
        g_b64_dec[d++] = (uint8_t)((a << 2) | (b >> 4));
        if (g_b64_enc[k+2] != '=') g_b64_dec[d++] = (uint8_t)(((b & 15) << 4) | (c >> 2));
        if (g_b64_enc[k+3] != '=') g_b64_dec[d++] = (uint8_t)(((c & 3) << 6) | e);
    }
    return fnv_bytes(g_b64_dec, d) ^ (uint64_t)enc_len;
}

static uint64_t bench_base64_optimized(void) {
    size_t n = (size_t)bench_black_box_u64(B64_LEN);
    const uint8_t *s = g_b64_src;
    uint8_t *o = g_b64_enc;
    size_t full_blocks = n / 24;
    size_t i = 0, j = 0;
    for (size_t b = 0; b < full_blocks; b++, i += 24, j += 32) {
        uint64_t w0, w1, w2;
        memcpy(&w0, s + i, 8);
        memcpy(&w1, s + i + 8, 8);
        memcpy(&w2, s + i + 16, 8);

        uint32_t a0 = (uint32_t)w0;
        uint32_t t0 = ((a0 & 255u) << 16) | (a0 & 65280u) | ((a0 >> 16) & 255u);
        uint32_t e0 = B64_ENC12[(t0 >> 12) & 4095u] | (B64_ENC12[t0 & 4095u] << 16);
        uint32_t a1 = (uint32_t)(w0 >> 24);
        uint32_t t1 = ((a1 & 255u) << 16) | (a1 & 65280u) | ((a1 >> 16) & 255u);
        uint32_t e1 = B64_ENC12[(t1 >> 12) & 4095u] | (B64_ENC12[t1 & 4095u] << 16);
        uint64_t o0 = (uint64_t)e0 | ((uint64_t)e1 << 32);
        memcpy(o + j, &o0, 8);

        uint32_t a2 = (uint32_t)((w0 >> 48) | (w1 << 16));
        uint32_t t2 = ((a2 & 255u) << 16) | (a2 & 65280u) | ((a2 >> 16) & 255u);
        uint32_t e2 = B64_ENC12[(t2 >> 12) & 4095u] | (B64_ENC12[t2 & 4095u] << 16);
        uint32_t a3 = (uint32_t)(w1 >> 8);
        uint32_t t3 = ((a3 & 255u) << 16) | (a3 & 65280u) | ((a3 >> 16) & 255u);
        uint32_t e3 = B64_ENC12[(t3 >> 12) & 4095u] | (B64_ENC12[t3 & 4095u] << 16);
        uint64_t o1 = (uint64_t)e2 | ((uint64_t)e3 << 32);
        memcpy(o + j + 8, &o1, 8);

        uint32_t a4 = (uint32_t)(w1 >> 32);
        uint32_t t4 = ((a4 & 255u) << 16) | (a4 & 65280u) | ((a4 >> 16) & 255u);
        uint32_t e4 = B64_ENC12[(t4 >> 12) & 4095u] | (B64_ENC12[t4 & 4095u] << 16);
        uint32_t a5 = (uint32_t)((w1 >> 56) | (w2 << 8));
        uint32_t t5 = ((a5 & 255u) << 16) | (a5 & 65280u) | ((a5 >> 16) & 255u);
        uint32_t e5 = B64_ENC12[(t5 >> 12) & 4095u] | (B64_ENC12[t5 & 4095u] << 16);
        uint64_t o2 = (uint64_t)e4 | ((uint64_t)e5 << 32);
        memcpy(o + j + 16, &o2, 8);

        uint32_t a6 = (uint32_t)(w2 >> 16);
        uint32_t t6 = ((a6 & 255u) << 16) | (a6 & 65280u) | ((a6 >> 16) & 255u);
        uint32_t e6 = B64_ENC12[(t6 >> 12) & 4095u] | (B64_ENC12[t6 & 4095u] << 16);
        uint32_t a7 = (uint32_t)(w2 >> 40);
        uint32_t t7 = ((a7 & 255u) << 16) | (a7 & 65280u) | ((a7 >> 16) & 255u);
        uint32_t e7 = B64_ENC12[(t7 >> 12) & 4095u] | (B64_ENC12[t7 & 4095u] << 16);
        uint64_t o3 = (uint64_t)e6 | ((uint64_t)e7 << 32);
        memcpy(o + j + 24, &o3, 8);
    }
    while (i + 3 <= n) {
        uint32_t r;
        memcpy(&r, s + i, 4);
        uint32_t v = ((r & 255u) << 16) | (r & 65280u) | ((r >> 16) & 255u);
        uint32_t e = B64_ENC12[(v >> 12) & 4095u] | (B64_ENC12[v & 4095u] << 16);
        memcpy(o + j, &e, 4);
        i += 3; j += 4;
    }
    if (i < n) {
        uint32_t b0 = s[i], b1 = (i + 1 < n) ? s[i+1] : 0;
        uint32_t lo0 = B64_ENC12[((b0 << 4) | (b1 >> 4)) & 4095u];
        uint32_t c2 = (i + 1 < n) ? (B64_ENC12[(b1 & 15u) << 2] >> 8) : (uint32_t)'=';
        uint32_t e = lo0 | (c2 << 16) | ((uint32_t)'=' << 24);
        memcpy(o + j, &e, 4);
        j += 4;
    }
    size_t enc_len = j;
    size_t body = (enc_len >= 4) ? (enc_len - 4) : 0;
    size_t dec_blocks = body >> 5;
    uint8_t *dst = g_b64_dec;
    size_t d = 0, k = 0;
    for (size_t b = 0; b < dec_blocks; b++, k += 32, d += 24) {
        uint64_t ew0, ew1, ew2, ew3;
        memcpy(&ew0, o + k, 8);
        memcpy(&ew1, o + k + 8, 8);
        memcpy(&ew2, o + k + 16, 8);
        memcpy(&ew3, o + k + 24, 8);
        uint32_t q0 = (uint32_t)ew0, q1 = (uint32_t)(ew0 >> 32);
        uint32_t q2 = (uint32_t)ew1, q3 = (uint32_t)(ew1 >> 32);
        uint32_t q4 = (uint32_t)ew2, q5 = (uint32_t)(ew2 >> 32);
        uint32_t q6 = (uint32_t)ew3, q7 = (uint32_t)(ew3 >> 32);
        uint32_t d0 = B64_DEC4[q0 & 255u] | B64_DEC4[256u + ((q0 >> 8) & 255u)] | B64_DEC4[512u + ((q0 >> 16) & 255u)] | B64_DEC4[768u + (q0 >> 24)];
        uint32_t d1 = B64_DEC4[q1 & 255u] | B64_DEC4[256u + ((q1 >> 8) & 255u)] | B64_DEC4[512u + ((q1 >> 16) & 255u)] | B64_DEC4[768u + (q1 >> 24)];
        uint32_t d2 = B64_DEC4[q2 & 255u] | B64_DEC4[256u + ((q2 >> 8) & 255u)] | B64_DEC4[512u + ((q2 >> 16) & 255u)] | B64_DEC4[768u + (q2 >> 24)];
        uint64_t dw0 = (uint64_t)(d0 | (d1 << 24)) | ((uint64_t)((d1 >> 8) | (d2 << 16)) << 32);
        memcpy(dst + d, &dw0, 8);
        uint32_t d3 = B64_DEC4[q3 & 255u] | B64_DEC4[256u + ((q3 >> 8) & 255u)] | B64_DEC4[512u + ((q3 >> 16) & 255u)] | B64_DEC4[768u + (q3 >> 24)];
        uint32_t d4 = B64_DEC4[q4 & 255u] | B64_DEC4[256u + ((q4 >> 8) & 255u)] | B64_DEC4[512u + ((q4 >> 16) & 255u)] | B64_DEC4[768u + (q4 >> 24)];
        uint32_t d5 = B64_DEC4[q5 & 255u] | B64_DEC4[256u + ((q5 >> 8) & 255u)] | B64_DEC4[512u + ((q5 >> 16) & 255u)] | B64_DEC4[768u + (q5 >> 24)];
        uint64_t dw1 = (uint64_t)((d2 >> 16) | (d3 << 8)) | ((uint64_t)(d4 | (d5 << 24)) << 32);
        memcpy(dst + d + 8, &dw1, 8);
        uint32_t d6 = B64_DEC4[q6 & 255u] | B64_DEC4[256u + ((q6 >> 8) & 255u)] | B64_DEC4[512u + ((q6 >> 16) & 255u)] | B64_DEC4[768u + (q6 >> 24)];
        uint32_t d7 = B64_DEC4[q7 & 255u] | B64_DEC4[256u + ((q7 >> 8) & 255u)] | B64_DEC4[512u + ((q7 >> 16) & 255u)] | B64_DEC4[768u + (q7 >> 24)];
        uint64_t dw2 = (uint64_t)((d5 >> 8) | (d6 << 16)) | ((uint64_t)((d6 >> 16) | (d7 << 8)) << 32);
        memcpy(dst + d + 16, &dw2, 8);
    }
    for (; k < enc_len; k += 4) {
        uint32_t q;
        memcpy(&q, o + k, 4);
        uint32_t c2 = (q >> 16) & 255u;
        uint32_t c3 = q >> 24;
        uint32_t out3 = B64_DEC4[q & 255u] | B64_DEC4[256u + ((q >> 8) & 255u)] | B64_DEC4[512u + c2] | B64_DEC4[768u + c3];
        memcpy(dst + d, &out3, 4);
        d += 1;
        if (c2 != '=') d += 1;
        if (c3 != '=') d += 1;
    }
    return fnv_bytes(dst, d) ^ (uint64_t)enc_len;
}

// ============================================================================
// 4. LZ77-style Hash Compression + Decompression (128 KiB structured text)
// ============================================================================
#define LZ_LEN 131072

static uint8_t g_lz_src[LZ_LEN + 32];
static uint8_t g_lz_cmp[LZ_LEN * 2 + 32];
static uint8_t g_lz_dec[LZ_LEN + 32];

static void lz_init(void) {
    size_t pos = 0;
    int id = 0;
    char line[128];
    while (pos < LZ_LEN) {
        int len = snprintf(line, sizeof(line),
            "2026-12-03 INFO worker=%02d status=ok latency=%03dms req=%04d\n",
            id % 16, (id * 37) % 250, id % 1000);
        for (int k = 0; k < len && pos < LZ_LEN; k++) g_lz_src[pos++] = (uint8_t)line[k];
        id++;
    }
}

static inline uint32_t lz_hash4(const uint8_t *p) {
    uint32_t v = (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
    return (v * 2654435761u) >> 20;
}

static uint64_t bench_lz_idiomatic(void) {
    size_t n = (size_t)bench_black_box_u64(LZ_LEN);
    int32_t htab[4096];
    for (int i = 0; i < 4096; i++) htab[i] = -1;

    size_t out = 0, i = 0, lit_start = 0;
    while (i + 4 <= n) {
        uint32_t h = lz_hash4(g_lz_src + i);
        int32_t prev = htab[h];
        htab[h] = (int32_t)i;
        if (prev >= 0 && (i - (size_t)prev) <= 65535 &&
            g_lz_src[prev] == g_lz_src[i] && g_lz_src[prev+1] == g_lz_src[i+1] &&
            g_lz_src[prev+2] == g_lz_src[i+2] && g_lz_src[prev+3] == g_lz_src[i+3]) {
            // Flush pending literals
            while (lit_start < i) {
                size_t run = i - lit_start;
                if (run > 128) run = 128;
                g_lz_cmp[out++] = (uint8_t)(run - 1);
                for (size_t k = 0; k < run; k++) g_lz_cmp[out++] = g_lz_src[lit_start + k];
                lit_start += run;
            }
            size_t mlen = 4;
            while (mlen < 131 && i + mlen < n && g_lz_src[prev + mlen] == g_lz_src[i + mlen]) mlen++;
            uint32_t dist = (uint32_t)(i - (size_t)prev);
            g_lz_cmp[out++] = (uint8_t)(128 + (mlen - 4));
            g_lz_cmp[out++] = (uint8_t)(dist & 255);
            g_lz_cmp[out++] = (uint8_t)((dist >> 8) & 255);
            i += mlen;
            lit_start = i;
        } else {
            i++;
        }
    }
    while (lit_start < n) {
        size_t run = n - lit_start;
        if (run > 128) run = 128;
        g_lz_cmp[out++] = (uint8_t)(run - 1);
        for (size_t k = 0; k < run; k++) g_lz_cmp[out++] = g_lz_src[lit_start + k];
        lit_start += run;
    }

    // Decompress
    size_t d = 0, p = 0;
    while (p < out) {
        uint8_t tag = g_lz_cmp[p++];
        if (tag < 128) {
            size_t run = (size_t)tag + 1;
            for (size_t k = 0; k < run; k++) g_lz_dec[d++] = g_lz_cmp[p++];
        } else {
            size_t mlen = (size_t)(tag - 128) + 4;
            size_t dist = (size_t)g_lz_cmp[p] | ((size_t)g_lz_cmp[p + 1] << 8);
            p += 2;
            size_t src = d - dist;
            for (size_t k = 0; k < mlen; k++) g_lz_dec[d++] = g_lz_dec[src + k];
        }
    }
    return ((uint64_t)out * 1000003ULL) ^ fnv_bytes(g_lz_dec, d);
}

static uint64_t bench_lz_optimized(void) {
    size_t n = (size_t)bench_black_box_u64(LZ_LEN);
    int32_t htab[4096];
    memset(htab, -1, sizeof(htab));

    size_t out = 0, i = 0, lit_start = 0;
    while (i + 4 <= n) {
        uint32_t v;
        memcpy(&v, g_lz_src + i, 4);
        uint32_t h = (v * 2654435761u) >> 20;
        int32_t prev = htab[h];
        htab[h] = (int32_t)i;
        uint32_t pv = 0;
        if (prev >= 0 && (i - (size_t)prev) <= 65535) {
            memcpy(&pv, g_lz_src + prev, 4);
        }
        if (prev >= 0 && (i - (size_t)prev) <= 65535 && pv == v) {
            while (lit_start < i) {
                size_t run = i - lit_start;
                if (run > 128) run = 128;
                g_lz_cmp[out++] = (uint8_t)(run - 1);
                memcpy(g_lz_cmp + out, g_lz_src + lit_start, run);
                out += run;
                lit_start += run;
            }
            size_t mlen = 4;
            size_t max_len = n - i;
            if (max_len > 131) max_len = 131;
            while (mlen + 8 <= max_len) {
                uint64_t a, b;
                memcpy(&a, g_lz_src + prev + mlen, 8);
                memcpy(&b, g_lz_src + i + mlen, 8);
                if (a != b) { mlen += (size_t)(__builtin_ctzll(a ^ b) >> 3); goto done_match; }
                mlen += 8;
            }
            while (mlen < max_len && g_lz_src[prev + mlen] == g_lz_src[i + mlen]) mlen++;
done_match:
            {
                uint32_t dist = (uint32_t)(i - (size_t)prev);
                g_lz_cmp[out++] = (uint8_t)(128 + (mlen - 4));
                g_lz_cmp[out++] = (uint8_t)(dist & 255);
                g_lz_cmp[out++] = (uint8_t)((dist >> 8) & 255);
                i += mlen;
                lit_start = i;
            }
        } else {
            i++;
        }
    }
    while (lit_start < n) {
        size_t run = n - lit_start;
        if (run > 128) run = 128;
        g_lz_cmp[out++] = (uint8_t)(run - 1);
        memcpy(g_lz_cmp + out, g_lz_src + lit_start, run);
        out += run;
        lit_start += run;
    }

    size_t d = 0, p = 0;
    while (p < out) {
        uint8_t tag = g_lz_cmp[p++];
        if (tag < 128) {
            size_t run = (size_t)tag + 1;
            size_t k = 0;
            while (k < run) {
                uint64_t w;
                memcpy(&w, g_lz_cmp + p + k, 8);
                memcpy(g_lz_dec + d + k, &w, 8);
                k += 8;
            }
            d += run; p += run;
        } else {
            size_t mlen = (size_t)(tag - 128) + 4;
            uint16_t dist16;
            memcpy(&dist16, g_lz_cmp + p, 2);
            size_t dist = (size_t)dist16;
            p += 2;
            size_t src = d - dist;
            if (dist >= 8) {
                size_t k = 0;
                while (k < mlen) {
                    uint64_t w;
                    memcpy(&w, g_lz_dec + src + k, 8);
                    memcpy(g_lz_dec + d + k, &w, 8);
                    k += 8;
                }
                d += mlen;
            } else {
                for (size_t k = 0; k < mlen; k++) g_lz_dec[d++] = g_lz_dec[src + k];
            }
        }
    }
    return ((uint64_t)out * 1000003ULL) ^ fnv_bytes(g_lz_dec, d);
}

// ============================================================================
// 5. Arithmetic Expression Parser + Evaluator (5,000 expressions)
// ============================================================================
static uint8_t *g_expr_buf = NULL;
static size_t g_expr_len = 0;

static void build_expr_dataset(void) {
    size_t cap = 512 * 1024;
    g_expr_buf = (uint8_t *)malloc(cap);
    size_t pos = 0;
    for (int i = 0; i < 5000; i++) {
        int a = 10 + (i % 89), b = 3 + (i % 19), c = 1 + (i % 47), d = 2 + (i % 7);
        int e = 50 + (i % 50), f = 1 + (i % 29), g = 2 + (i % 13), h = 11 + (i % 37);
        pos += (size_t)snprintf((char *)g_expr_buf + pos, cap - pos,
            "((%d*%d-%d)/%d+(%d-%d)*%d)-(%d+%d)/(%d+1)\n", a, b, c, d, e, f, g, h, a, d);
    }
    g_expr_len = pos;
}

typedef struct { const uint8_t *s; size_t pos; size_t len; } Parser;

static int64_t parse_expr(Parser *p);

static int64_t parse_factor(Parser *p) {
    if (p->s[p->pos] == '(') {
        p->pos++;
        int64_t v = parse_expr(p);
        if (p->pos < p->len && p->s[p->pos] == ')') p->pos++;
        return v;
    }
    if (p->s[p->pos] == '-') {
        p->pos++;
        return -parse_factor(p);
    }
    int64_t v = 0;
    while (p->pos < p->len && p->s[p->pos] >= '0' && p->s[p->pos] <= '9') {
        v = v * 10 + (int64_t)(p->s[p->pos++] - '0');
    }
    return v;
}

static int64_t parse_term(Parser *p) {
    int64_t v = parse_factor(p);
    while (p->pos < p->len) {
        uint8_t op = p->s[p->pos];
        if (op == '*') { p->pos++; v *= parse_factor(p); }
        else if (op == '/') { p->pos++; v /= parse_factor(p); }
        else break;
    }
    return v;
}

static int64_t parse_expr(Parser *p) {
    int64_t v = parse_term(p);
    while (p->pos < p->len) {
        uint8_t op = p->s[p->pos];
        if (op == '+') { p->pos++; v += parse_term(p); }
        else if (op == '-') { p->pos++; v -= parse_term(p); }
        else break;
    }
    return v;
}

static uint64_t bench_expr_idiomatic(void) {
    Parser p = { g_expr_buf, 0, (size_t)bench_black_box_u64((uint64_t)g_expr_len) };
    int64_t sum = 0;
    while (p.pos < p.len) {
        sum += parse_expr(&p) + 100000;
        if (p.pos < p.len && p.s[p.pos] == '\n') p.pos++;
    }
    return (uint64_t)sum;
}

// Optimized iterative shunting-yard evaluator (register-cached TOS + masked stack index)
static uint64_t bench_expr_optimized(void) {
    const uint8_t *buf = g_expr_buf;
    size_t n = (size_t)bench_black_box_u64((uint64_t)g_expr_len);
    int64_t vals[32];
    uint32_t ops[32];
    size_t i = 0;
    int64_t sum = 0;
    int64_t value = 0;
    uint32_t depth = 0;
    uint32_t top = 0;
    while (i < n) {
        uint32_t c = (uint32_t)buf[i++];
        uint32_t d0 = c - '0';
        if (d0 <= 9u) {
            value = (int64_t)d0;
            while (i < n) {
                c = (uint32_t)buf[i++];
                uint32_t digit = c - '0';
                if (digit > 9u) break;
                value = value * 10 + (int64_t)digit;
            }
            if (c - '0' <= 9u) c = '\n';
        }
        if (c == '(') {
            uint32_t slot = depth & 31u;
            vals[slot] = value;
            ops[slot] = top;
            depth++;
            top = '(';
            value = 0;
            continue;
        }
        int high = (c == '*' || c == '/');
        while (top != 0 && top != '(') {
            if (high && top != '*' && top != '/') break;
            depth--;
            uint32_t slot = depth & 31u;
            int64_t lhs = vals[slot];
            value = (top == '+') ? (lhs + value)
                  : (top == '-') ? (lhs - value)
                  : (top == '*') ? (lhs * value)
                  : (lhs / value);
            top = ops[slot];
        }
        if (c == ')') {
            depth--;
            top = ops[depth & 31u];
            continue;
        }
        if (c == '\n') {
            sum += value + 100000;
            value = 0;
            depth = 0;
            top = 0;
            continue;
        }
        uint32_t slot = depth & 31u;
        vals[slot] = value;
        ops[slot] = top;
        depth++;
        top = c;
        value = 0;
    }
    return (uint64_t)sum;
}

int main(void) {
    build_json_dataset();
    build_csv_dataset();
    b64_init();
    lz_init();
    build_expr_dataset();

    bench_run("json_parse", "idiomatic", bench_json_idiomatic, 15000000ULL, 15);
    bench_run("json_parse", "optimized", bench_json_optimized, 15000000ULL, 15);
    bench_run("csv_parse", "idiomatic", bench_csv_idiomatic, 15000000ULL, 15);
    bench_run("csv_parse", "optimized", bench_csv_optimized, 15000000ULL, 15);
    bench_run("base64", "idiomatic", bench_base64_idiomatic, 15000000ULL, 15);
    bench_run("base64", "optimized", bench_base64_optimized, 15000000ULL, 15);
    bench_run("lz_compress", "idiomatic", bench_lz_idiomatic, 15000000ULL, 15);
    bench_run("lz_compress", "optimized", bench_lz_optimized, 15000000ULL, 15);
    bench_run("expr_eval", "idiomatic", bench_expr_idiomatic, 15000000ULL, 15);
    bench_run("expr_eval", "optimized", bench_expr_optimized, 15000000ULL, 15);
    return 0;
}

#include "bench_common.h"
#include <immintrin.h>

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
        if (c == '{') { kind = 1; i++; }
        else if (c == '}') { kind = 2; i++; }
        else if (c == '[') { kind = 3; i++; }
        else if (c == ']') { kind = 4; i++; }
        else if (c == '"') {
            kind = 5;
            i++;
            while (i < n) {
                uint8_t sc = buf[i];
                if (sc == '\\') { i += 2; continue; }
                i++;
                if (sc == '"') break;
            }
        } else if (c == '-' || (c >= '0' && c <= '9')) {
            kind = 6;
            i++;
            while (i < n) {
                uint8_t nc = buf[i];
                if ((nc >= '0' && nc <= '9') || nc == '.' || nc == 'e' || nc == 'E' || nc == '+' || nc == '-') i++;
                else break;
            }
        } else if (c == 't') { kind = 7; i += 4; }
        else if (c == 'f') { kind = 8; i += 5; }
        else if (c == 'n') { kind = 9; i += 4; }
        else { i++; continue; }
        chk = json_tok_hash(chk, kind, start, (uint32_t)i);
    }
    return chk;
}

// True AVX2 SIMD structural JSON scanner (32 bytes/iter quote/escape/structural masks)
static uint64_t bench_json_optimized(void) {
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
    uint32_t prev_in_str = 0; // 0 or 0xFFFFFFFF
    uint32_t in_token = 0;
    uint32_t tok_start = 0;
    uint32_t tok_kind = 0;

    size_t base = 0;
    while (base < n) {
        __m256i chunk = _mm256_loadu_si256((const __m256i *)(buf + base));
        uint32_t valid_mask = (base + 32 <= n) ? 0xFFFFFFFFu : ((1u << (n - base)) - 1u);

        uint32_t quotes = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(chunk, v_quote)) & valid_mask;
        uint32_t bs = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(chunk, v_bs)) & valid_mask;

        // Compute escaped bitmask across 32-byte block
        uint32_t escaped = 0;
        if (bs | prev_escaped) {
            uint32_t starts = bs & ~(bs << 1);
            if (prev_escaped) starts &= ~1u;
            // Odd-length backslash runs escape the following byte
            uint32_t odd_mask = 0x55555555u;
            uint32_t even_starts = starts & odd_mask;
            uint32_t odd_starts = starts & ~odd_mask;
            uint32_t even_end = (even_starts + bs) & ~bs;
            uint32_t odd_end = (odd_starts + bs) & ~bs;
            uint32_t odd_run_ends = (even_end & ~odd_mask) | (odd_end & odd_mask);
            escaped = odd_run_ends | prev_escaped;
            // Check if last byte (bit 31) is an unescaped backslash
            uint32_t bs_carry = ((bs & 0x80000000u) != 0 && ((escaped & 0x80000000u) == 0)) ? 1u : 0u;
            prev_escaped = bs_carry;
        }
        uint32_t unescaped_quotes = quotes & ~escaped;

        // Prefix XOR over unescaped quotes to find string interiors
        uint32_t str_mask = unescaped_quotes;
        str_mask ^= str_mask << 1;
        str_mask ^= str_mask << 2;
        str_mask ^= str_mask << 4;
        str_mask ^= str_mask << 8;
        str_mask ^= str_mask << 16;
        str_mask ^= prev_in_str;
        prev_in_str = (uint32_t)((int32_t)str_mask >> 31);

        // Inside-string mask excludes the opening quote and includes closing quote
        uint32_t outside = ~str_mask;

        __m256i s_mask = _mm256_or_si256(
            _mm256_or_si256(_mm256_cmpeq_epi8(chunk, v_lbr), _mm256_cmpeq_epi8(chunk, v_rbr)),
            _mm256_or_si256(_mm256_cmpeq_epi8(chunk, v_lsq), _mm256_cmpeq_epi8(chunk, v_rsq)));
        __m256i d_mask = _mm256_or_si256(_mm256_cmpeq_epi8(chunk, v_col), _mm256_cmpeq_epi8(chunk, v_com));
        __m256i w_mask = _mm256_cmpeq_epi8(chunk, v_sp);

        uint32_t structs = (uint32_t)_mm256_movemask_epi8(s_mask) & outside & valid_mask;
        uint32_t delims  = (uint32_t)_mm256_movemask_epi8(_mm256_or_si256(d_mask, w_mask)) & outside & valid_mask;

        // Scalar atoms (numbers, true, false, null) are bytes outside strings, structs, delims, and quotes
        uint32_t scalar_bytes = outside & ~(structs | delims | unescaped_quotes) & valid_mask;
        // Start of a scalar atom: scalar byte preceded by non-scalar
        uint32_t prev_scalar = (scalar_bytes << 1) | in_token;
        uint32_t scalar_starts = scalar_bytes & ~prev_scalar;
        uint32_t scalar_ends   = prev_scalar & ~scalar_bytes;

        // Events to process in order: quotes, structural brackets/braces, scalar starts & ends
        uint32_t events = (unescaped_quotes | structs | scalar_starts | scalar_ends) & valid_mask;
        while (events) {
            unsigned bit = (unsigned)__builtin_ctz(events);
            uint32_t bm = 1u << bit;
            events &= events - 1u;
            uint32_t pos = (uint32_t)(base + bit);

            if (scalar_ends & bm) {
                chk = json_tok_hash(chk, tok_kind, tok_start, pos);
                in_token = 0;
            }
            if (unescaped_quotes & bm) {
                if (str_mask & bm) {
                    // Opening quote
                    tok_start = pos;
                } else {
                    // Closing quote
                    chk = json_tok_hash(chk, 5, tok_start, pos + 1);
                }
            } else if (structs & bm) {
                uint8_t ch = buf[pos];
                uint32_t k = (ch == '{') ? 1u : (ch == '}') ? 2u : (ch == '[') ? 3u : 4u;
                chk = json_tok_hash(chk, k, pos, pos + 1);
            } else if (scalar_starts & bm) {
                uint8_t ch = buf[pos];
                tok_start = pos;
                tok_kind = (ch == 't') ? 7u : (ch == 'f') ? 8u : (ch == 'n') ? 9u : 6u;
                in_token = 1;
            }
        }
        // Check if scalar token continues across block boundary
        in_token = (scalar_bytes >> 31) & 1u;
        base += 32;
    }
    if (in_token) {
        chk = json_tok_hash(chk, tok_kind, tok_start, (uint32_t)n);
    }
    return chk;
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

static uint64_t bench_csv_optimized(void) {
    const uint8_t *p = g_csv_buf;
    const uint8_t *end = p + (size_t)bench_black_box_u64((uint64_t)g_csv_len);
    uint64_t sum = 0;
    const __m256i v_q = _mm256_set1_epi8('"');

    while (p < end) {
        // Col 0: int
        uint64_t v0 = 0;
        while (*p != ',') { v0 = v0 * 10 + (uint64_t)(*p++ - '0'); }
        p++;
        // Col 1: int
        uint64_t v1 = 0;
        while (*p != ',') { v1 = v1 * 10 + (uint64_t)(*p++ - '0'); }
        p++;
        // Col 2: quoted string - find closing quote with AVX2
        p++; // skip opening '"'
        const uint8_t *s0 = p;
        while (1) {
            __m256i ch = _mm256_loadu_si256((const __m256i *)p);
            uint32_t m = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(ch, v_q));
            if (m) { p += __builtin_ctz(m); break; }
            p += 32;
        }
        uint64_t slen = (uint64_t)(p - s0);
        p += 2; // skip '",'
        // Col 3, 4, 5: ints
        uint64_t v3 = 0;
        while (*p != ',') { v3 = v3 * 10 + (uint64_t)(*p++ - '0'); }
        p++;
        uint64_t v4 = 0;
        while (*p != ',') { v4 = v4 * 10 + (uint64_t)(*p++ - '0'); }
        p++;
        uint64_t v5 = 0;
        while (*p != '\n') { v5 = v5 * 10 + (uint64_t)(*p++ - '0'); }
        p++;
        sum += v0 + v1 + slen + v3 + v4 + v5;
    }
    return sum;
}

// ============================================================================
// 3. Base64 Encode + Decode Roundtrip (128 KiB)
// ============================================================================
#define B64_LEN 131072

static uint8_t g_b64_src[B64_LEN];
static uint8_t g_b64_enc[(B64_LEN / 3 + 2) * 4];
static uint8_t g_b64_dec[B64_LEN + 16];
static const char B64_ENC[65] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
static uint8_t B64_DEC[256];

static void b64_init(void) {
    for (int i = 0; i < B64_LEN; i++) g_b64_src[i] = (uint8_t)(((i * 131 + 17) ^ (i >> 4)) & 255);
    memset(B64_DEC, 0xFF, 256);
    for (int i = 0; i < 64; i++) B64_DEC[(uint8_t)B64_ENC[i]] = (uint8_t)i;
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
    size_t i = 0, j = 0;
    // Unrolled 12-byte -> 16-byte chunks
    for (; i + 12 <= n; i += 12, j += 16) {
        uint32_t v0 = ((uint32_t)s[i] << 16) | ((uint32_t)s[i+1] << 8) | s[i+2];
        uint32_t v1 = ((uint32_t)s[i+3] << 16) | ((uint32_t)s[i+4] << 8) | s[i+5];
        uint32_t v2 = ((uint32_t)s[i+6] << 16) | ((uint32_t)s[i+7] << 8) | s[i+8];
        uint32_t v3 = ((uint32_t)s[i+9] << 16) | ((uint32_t)s[i+10] << 8) | s[i+11];
        o[j+0]  = B64_ENC[(v0 >> 18) & 63]; o[j+1]  = B64_ENC[(v0 >> 12) & 63];
        o[j+2]  = B64_ENC[(v0 >> 6) & 63];  o[j+3]  = B64_ENC[v0 & 63];
        o[j+4]  = B64_ENC[(v1 >> 18) & 63]; o[j+5]  = B64_ENC[(v1 >> 12) & 63];
        o[j+6]  = B64_ENC[(v1 >> 6) & 63];  o[j+7]  = B64_ENC[v1 & 63];
        o[j+8]  = B64_ENC[(v2 >> 18) & 63]; o[j+9]  = B64_ENC[(v2 >> 12) & 63];
        o[j+10] = B64_ENC[(v2 >> 6) & 63];  o[j+11] = B64_ENC[v2 & 63];
        o[j+12] = B64_ENC[(v3 >> 18) & 63]; o[j+13] = B64_ENC[(v3 >> 12) & 63];
        o[j+14] = B64_ENC[(v3 >> 6) & 63];  o[j+15] = B64_ENC[v3 & 63];
    }
    while (i + 3 <= n) {
        uint32_t v = ((uint32_t)s[i] << 16) | ((uint32_t)s[i+1] << 8) | s[i+2];
        o[j++] = B64_ENC[(v >> 18) & 63]; o[j++] = B64_ENC[(v >> 12) & 63];
        o[j++] = B64_ENC[(v >> 6) & 63];  o[j++] = B64_ENC[v & 63];
        i += 3;
    }
    if (i < n) {
        uint32_t b0 = s[i], b1 = (i + 1 < n) ? s[i+1] : 0;
        o[j++] = B64_ENC[b0 >> 2];
        o[j++] = B64_ENC[((b0 & 3) << 4) | (b1 >> 4)];
        o[j++] = (i + 1 < n) ? B64_ENC[(b1 & 15) << 2] : '=';
        o[j++] = '=';
    }
    size_t enc_len = j;
    size_t body = (enc_len >= 4 && o[enc_len - 1] == '=') ? enc_len - 4 : enc_len;
    uint8_t *dst = g_b64_dec;
    size_t d = 0, k = 0;
    for (; k + 16 <= body; k += 16, d += 12) {
        uint32_t t0 = ((uint32_t)B64_DEC[o[k]]<<18)|((uint32_t)B64_DEC[o[k+1]]<<12)|((uint32_t)B64_DEC[o[k+2]]<<6)|B64_DEC[o[k+3]];
        uint32_t t1 = ((uint32_t)B64_DEC[o[k+4]]<<18)|((uint32_t)B64_DEC[o[k+5]]<<12)|((uint32_t)B64_DEC[o[k+6]]<<6)|B64_DEC[o[k+7]];
        uint32_t t2 = ((uint32_t)B64_DEC[o[k+8]]<<18)|((uint32_t)B64_DEC[o[k+9]]<<12)|((uint32_t)B64_DEC[o[k+10]]<<6)|B64_DEC[o[k+11]];
        uint32_t t3 = ((uint32_t)B64_DEC[o[k+12]]<<18)|((uint32_t)B64_DEC[o[k+13]]<<12)|((uint32_t)B64_DEC[o[k+14]]<<6)|B64_DEC[o[k+15]];
        dst[d+0]=t0>>16; dst[d+1]=(t0>>8)&255; dst[d+2]=t0&255;
        dst[d+3]=t1>>16; dst[d+4]=(t1>>8)&255; dst[d+5]=t1&255;
        dst[d+6]=t2>>16; dst[d+7]=(t2>>8)&255; dst[d+8]=t2&255;
        dst[d+9]=t3>>16; dst[d+10]=(t3>>8)&255; dst[d+11]=t3&255;
    }
    for (; k < enc_len; k += 4) {
        uint32_t a = B64_DEC[o[k]], b = B64_DEC[o[k+1]];
        uint32_t c = o[k+2] == '=' ? 0 : B64_DEC[o[k+2]];
        uint32_t e = o[k+3] == '=' ? 0 : B64_DEC[o[k+3]];
        dst[d++] = (uint8_t)((a << 2) | (b >> 4));
        if (o[k+2] != '=') dst[d++] = (uint8_t)(((b & 15) << 4) | (c >> 2));
        if (o[k+3] != '=') dst[d++] = (uint8_t)(((c & 3) << 6) | e);
    }
    return fnv_bytes(dst, d) ^ (uint64_t)enc_len;
}

// ============================================================================
// 4. LZ77-style Hash Compression + Decompression (128 KiB structured text)
// ============================================================================
#define LZ_LEN 131072

static uint8_t g_lz_src[LZ_LEN + 16];
static uint8_t g_lz_cmp[LZ_LEN * 2];
static uint8_t g_lz_dec[LZ_LEN + 16];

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
        if (prev >= 0) memcpy(&pv, g_lz_src + prev, 4);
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
            memcpy(g_lz_dec + d, g_lz_cmp + p, run);
            d += run; p += run;
        } else {
            size_t mlen = (size_t)(tag - 128) + 4;
            size_t dist = (size_t)g_lz_cmp[p] | ((size_t)g_lz_cmp[p + 1] << 8);
            p += 2;
            size_t src = d - dist;
            if (dist >= mlen) {
                memcpy(g_lz_dec + d, g_lz_dec + src, mlen);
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

// Optimized iterative shunting-yard evaluator (zero recursion, flat stacks)
static inline void apply_op(int64_t *vals, int *vp, uint8_t op) {
    int64_t r = vals[--(*vp)];
    int64_t l = vals[--(*vp)];
    int64_t res = (op == '+') ? (l + r) : (op == '-') ? (l - r) : (op == '*') ? (l * r) : (l / r);
    vals[(*vp)++] = res;
}

static uint64_t bench_expr_optimized(void) {
    const uint8_t *s = g_expr_buf;
    size_t n = (size_t)bench_black_box_u64((uint64_t)g_expr_len);
    int64_t vals[32];
    uint8_t ops[32];
    int64_t sum = 0;
    size_t i = 0;
    while (i < n) {
        int vp = 0, op = 0;
        while (i < n && s[i] != '\n') {
            uint8_t c = s[i];
            if (c >= '0' && c <= '9') {
                int64_t v = c - '0';
                i++;
                while (i < n && s[i] >= '0' && s[i] <= '9') { v = v * 10 + (s[i++] - '0'); }
                vals[vp++] = v;
            } else if (c == '(') {
                ops[op++] = '(';
                i++;
            } else if (c == ')') {
                while (op > 0 && ops[op - 1] != '(') apply_op(vals, &vp, ops[--op]);
                if (op > 0) op--;
                i++;
            } else {
                int prec = (c == '*' || c == '/') ? 2 : 1;
                while (op > 0 && ops[op - 1] != '(') {
                    int p2 = (ops[op - 1] == '*' || ops[op - 1] == '/') ? 2 : 1;
                    if (p2 >= prec) apply_op(vals, &vp, ops[--op]);
                    else break;
                }
                ops[op++] = c;
                i++;
            }
        }
        while (op > 0) apply_op(vals, &vp, ops[--op]);
        sum += vals[0] + 100000;
        if (i < n) i++;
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

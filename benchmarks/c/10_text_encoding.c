#include "bench_common.h"

// ============================================================================
// Suite 10: Compression, Hex Codecs, Wildcards & IP Routing
// 1. huffman_codec (128 KiB skewed 64-symbol canonical Huffman encode + decode)
// 2. hex_codec     (512 KiB hex encode + decode)
// 3. glob_match    (4,096 paths x 16 glob patterns)
// 4. ip_cidr_match (2,048 IPv4 /8../24 routes x 100,000 lookups)
// ============================================================================

#define FNV_OFFSET 14695981039346656037ULL
#define FNV_PRIME  1099511628211ULL

// ============================================================================
// 1. Canonical Huffman Codec (128 KiB, 64 symbols, code lengths 1..10 bits)
// ============================================================================
#define HUFF_N         131072
#define HUFF_SYMS      64
#define HUFF_MAX_BITS  10
#define HUFF_LUT_SIZE  1024
#define HUFF_ENC_WORDS 20512   // 164,096 bytes (> 131072*10/8 + 32)
#define HUFF_ENC_BYTES (HUFF_ENC_WORDS * 8)

static uint8_t  g_huff_in[HUFF_N];
static uint8_t  g_huff_enc_bytes[HUFF_ENC_BYTES];
static uint64_t g_huff_enc_words[HUFF_ENC_WORDS];
static uint8_t  g_huff_dec[HUFF_N];

static uint32_t g_huff_len[HUFF_SYMS];
static uint32_t g_huff_rev_code[HUFF_SYMS];
static uint32_t g_huff_lut[HUFF_LUT_SIZE];

// Binary Huffman tree for idiomatic bit-by-bit decoding (max 2*64 = 128 nodes)
static int32_t  g_huff_left[256];
static int32_t  g_huff_right[256];
static int32_t  g_huff_sym[256];

static uint32_t reverse_bits(uint32_t v, uint32_t nbits) {
    uint32_t r = 0;
    for (uint32_t i = 0; i < nbits; i++) {
        r = (r << 1) | (v & 1u);
        v >>= 1;
    }
    return r;
}

static void init_huffman(void) {
    // Fixed canonical code lengths 1..10 for 64 symbols, exact Kraft sum = 1024:
    // len 1: 1 (512), len 3: 1 (128), len 4: 2 (128), len 5: 2 (64),
    // len 6: 4 (64), len 7: 6 (48), len 8: 6 (24), len 9: 14 (28), len 10: 28 (28)
    for (uint32_t s = 0; s < HUFF_SYMS; s++) {
        uint32_t l;
        if (s == 0) l = 1;
        else if (s == 1) l = 3;
        else if (s <= 3) l = 4;
        else if (s <= 5) l = 5;
        else if (s <= 9) l = 6;
        else if (s <= 15) l = 7;
        else if (s <= 21) l = 8;
        else if (s <= 35) l = 9;
        else l = 10;
        g_huff_len[s] = l;
    }

    // Assign MSB-first canonical codes, then bit-reverse for LSB-first bitstream
    uint32_t code = 0;
    uint32_t prev_len = 0;
    for (uint32_t s = 0; s < HUFF_SYMS; s++) {
        uint32_t l = g_huff_len[s];
        code <<= (l - prev_len);
        g_huff_rev_code[s] = reverse_bits(code, l);
        code++;
        prev_len = l;
    }

    // Build 1024-entry 10-bit direct lookup table: (symbol | (len << 8))
    for (uint32_t s = 0; s < HUFF_SYMS; s++) {
        uint32_t l = g_huff_len[s];
        uint32_t rc = g_huff_rev_code[s];
        uint32_t entry = s | (l << 8);
        uint32_t reps = 1u << (HUFF_MAX_BITS - l);
        for (uint32_t hi = 0; hi < reps; hi++) {
            g_huff_lut[rc | (hi << l)] = entry;
        }
    }

    // Build binary Huffman decoding tree (LSB-first bit order matching bitstream)
    g_huff_left[0] = -1;
    g_huff_right[0] = -1;
    g_huff_sym[0] = -1;
    int32_t node_count = 1;
    for (uint32_t s = 0; s < HUFF_SYMS; s++) {
        uint32_t l = g_huff_len[s];
        uint32_t rc = g_huff_rev_code[s];
        int32_t cur = 0;
        for (uint32_t k = 0; k < l; k++) {
            uint32_t bit = (rc >> k) & 1u;
            int32_t nxt = (bit == 0) ? g_huff_left[cur] : g_huff_right[cur];
            if (nxt < 0) {
                nxt = node_count++;
                g_huff_left[nxt] = -1;
                g_huff_right[nxt] = -1;
                g_huff_sym[nxt] = -1;
                if (bit == 0) g_huff_left[cur] = nxt;
                else g_huff_right[cur] = nxt;
            }
            cur = nxt;
        }
        g_huff_sym[cur] = (int32_t)s;
    }

    // Generate 128 KiB deterministic skewed 64-symbol stream matching Kraft weights
    uint64_t state = 0x517CC1B727220A95ULL;
    for (size_t i = 0; i < HUFF_N; i++) {
        uint64_t r = splitmix64_next(&state);
        uint32_t u = (uint32_t)(r & 1023ULL);
        uint32_t p = (uint32_t)(r >> 10);
        uint32_t sym;
        if (u < 512u) sym = 0u;
        else if (u < 640u) sym = 1u;
        else if (u < 768u) sym = 2u + (p & 1u);
        else if (u < 832u) sym = 4u + (p & 1u);
        else if (u < 896u) sym = 6u + (p & 3u);
        else if (u < 944u) sym = 10u + (p % 6u);
        else if (u < 968u) sym = 16u + (p % 6u);
        else if (u < 996u) sym = 22u + (p % 14u);
        else sym = 36u + (p % 28u);
        g_huff_in[i] = (uint8_t)sym;
    }
}

static uint64_t bench_huffman_idiomatic(void) {
    size_t n = (size_t)bench_black_box_u64(HUFF_N);
    const uint8_t *in = g_huff_in;
    uint8_t *enc = g_huff_enc_bytes;
    uint8_t *dec = g_huff_dec;

    // Encode: 1 bit at a time into output byte buffer
    size_t bit_pos = 0;
    for (size_t i = 0; i < n; i++) {
        uint32_t s = in[i];
        uint32_t rc = g_huff_rev_code[s];
        uint32_t l = g_huff_len[s];
        for (uint32_t k = 0; k < l; k++) {
            size_t byte_i = bit_pos >> 3;
            uint32_t bit_o = (uint32_t)(bit_pos & 7u);
            if (bit_o == 0) enc[byte_i] = 0;
            enc[byte_i] |= (uint8_t)(((rc >> k) & 1u) << bit_o);
            bit_pos++;
        }
    }
    uint64_t total_bits = (uint64_t)bit_pos;

    // Decode: bit-by-bit walking binary Huffman tree
    size_t rpos = 0;
    for (size_t i = 0; i < n; i++) {
        int32_t node = 0;
        while (g_huff_sym[node] < 0) {
            uint32_t bit = (enc[rpos >> 3] >> (rpos & 7u)) & 1u;
            rpos++;
            node = (bit == 0) ? g_huff_left[node] : g_huff_right[node];
        }
        dec[i] = (uint8_t)g_huff_sym[node];
    }

    // FNV-1a over 32-bit LE chunks of decoded bytes
    uint64_t h = FNV_OFFSET;
    for (size_t i = 0; i < n; i += 4) {
        uint32_t w = (uint32_t)dec[i]
                   | ((uint32_t)dec[i + 1] << 8)
                   | ((uint32_t)dec[i + 2] << 16)
                   | ((uint32_t)dec[i + 3] << 24);
        h = (h ^ (uint64_t)w) * FNV_PRIME;
    }
    return (total_bits * 1000003ULL) ^ h;
}

static uint64_t bench_huffman_optimized(void) {
    size_t n = (size_t)bench_black_box_u64(HUFF_N);
    const uint8_t *in = g_huff_in;
    uint64_t *enc = g_huff_enc_words;
    uint8_t *dec = g_huff_dec;

    // Encode: 64-bit bit-accumulator flushing 64 bits at a time
    uint64_t bitbuf = 0;
    uint32_t bits = 0;
    size_t wi = 0;
    for (size_t i = 0; i < n; i++) {
        uint32_t s = in[i];
        uint64_t rc = (uint64_t)g_huff_rev_code[s];
        uint32_t l = g_huff_len[s];
        bitbuf |= rc << bits;
        uint32_t nb = bits + l;
        if (nb >= 64u) {
            enc[wi++] = bitbuf;
            bitbuf = rc >> (64u - bits);
            bits = nb - 64u;
        } else {
            bits = nb;
        }
    }
    uint64_t total_bits = (uint64_t)wi * 64ULL + (uint64_t)bits;
    enc[wi] = bitbuf;
    enc[wi + 1] = 0;
    enc[wi + 2] = 0;

    // Decode: 1024-entry 10-bit direct LUT pulling from 64-bit bit-buffer (4 symbols per refill)
    size_t bit_pos = 0;
    size_t i = 0;
    while (i + 4 <= n) {
        size_t widx = bit_pos >> 6;
        uint32_t bo = (uint32_t)(bit_pos & 63u);
        uint64_t lo = enc[widx];
        uint64_t hi = enc[widx + 1];
        uint64_t w = (lo >> bo) | ((hi << (63u - bo)) << 1);

        uint32_t e0 = g_huff_lut[w & 1023u];
        uint32_t l0 = e0 >> 8;
        w >>= l0;

        uint32_t e1 = g_huff_lut[w & 1023u];
        uint32_t l1 = e1 >> 8;
        w >>= l1;

        uint32_t e2 = g_huff_lut[w & 1023u];
        uint32_t l2 = e2 >> 8;
        w >>= l2;

        uint32_t e3 = g_huff_lut[w & 1023u];
        uint32_t l3 = e3 >> 8;

        bit_pos += (size_t)(l0 + l1 + l2 + l3);
        uint32_t packed = (e0 & 255u)
                        | ((e1 & 255u) << 8)
                        | ((e2 & 255u) << 16)
                        | ((e3 & 255u) << 24);
        memcpy(dec + i, &packed, 4);
        i += 4;
    }
    while (i < n) {
        size_t widx = bit_pos >> 6;
        uint32_t bo = (uint32_t)(bit_pos & 63u);
        uint64_t w = (enc[widx] >> bo) | ((enc[widx + 1] << (63u - bo)) << 1);
        uint32_t e = g_huff_lut[w & 1023u];
        dec[i++] = (uint8_t)(e & 255u);
        bit_pos += (size_t)(e >> 8);
    }

    uint64_t h = FNV_OFFSET;
    for (size_t k = 0; k < n; k += 4) {
        uint32_t w;
        memcpy(&w, dec + k, 4);
        h = (h ^ (uint64_t)w) * FNV_PRIME;
    }
    return (total_bits * 1000003ULL) ^ h;
}

// ============================================================================
// 2. Hexadecimal Codec (512 KiB encode + decode)
// ============================================================================
#define HEX_N     524288
#define HEX_ENC_N (HEX_N * 2)

static uint8_t  g_hex_in[HEX_N];
static uint8_t  g_hex_enc[HEX_ENC_N];
static uint8_t  g_hex_dec[HEX_N];
static const uint8_t g_hex_alpha[16] = "0123456789abcdef";
static uint16_t g_hex_enc_lut[256];
static uint8_t  g_hex_dec_hi[256];
static uint8_t  g_hex_dec_lo[256];

static void init_hex(void) {
    uint64_t state = 0xA0761D6478BD642FULL;
    for (size_t wi = 0; wi < HEX_N / 8; wi++) {
        uint64_t r = splitmix64_next(&state);
        memcpy(g_hex_in + wi * 8, &r, 8);
    }
    for (uint32_t b = 0; b < 256; b++) {
        g_hex_enc_lut[b] = (uint16_t)g_hex_alpha[b >> 4]
                         | ((uint16_t)g_hex_alpha[b & 15u] << 8);
    }
    memset(g_hex_dec_hi, 0, sizeof(g_hex_dec_hi));
    memset(g_hex_dec_lo, 0, sizeof(g_hex_dec_lo));
    for (uint32_t c = 0; c < 10; c++) {
        g_hex_dec_lo['0' + c] = (uint8_t)c;
        g_hex_dec_hi['0' + c] = (uint8_t)(c << 4);
    }
    for (uint32_t c = 0; c < 6; c++) {
        g_hex_dec_lo['a' + c] = (uint8_t)(10u + c);
        g_hex_dec_hi['a' + c] = (uint8_t)((10u + c) << 4);
        g_hex_dec_lo['A' + c] = (uint8_t)(10u + c);
        g_hex_dec_hi['A' + c] = (uint8_t)((10u + c) << 4);
    }
}

static __attribute__((noinline)) uint8_t hex_val(uint8_t c) {
    if (c >= '0' && c <= '9') return (uint8_t)(c - '0');
    if (c >= 'a' && c <= 'f') return (uint8_t)(c - 'a' + 10u);
    if (c >= 'A' && c <= 'F') return (uint8_t)(c - 'A' + 10u);
    return 0;
}

static uint64_t bench_hex_idiomatic(void) {
    size_t n = (size_t)bench_black_box_u64(HEX_N);
    const uint8_t *in = g_hex_in;
    uint8_t *enc = g_hex_enc;
    uint8_t *dec = g_hex_dec;

    for (size_t i = 0; i < n; i++) {
        uint8_t b = in[i];
        enc[i * 2]     = g_hex_alpha[b >> 4];
        enc[i * 2 + 1] = g_hex_alpha[b & 15u];
    }
    for (size_t i = 0; i < n; i++) {
        uint8_t hi = hex_val(enc[i * 2]);
        uint8_t lo = hex_val(enc[i * 2 + 1]);
        dec[i] = (uint8_t)((hi << 4) | lo);
    }

    uint64_t esum = 0, exor = 0;
    size_t enw = (n * 2) / 8;
    for (size_t k = 0; k < enw; k++) {
        uint64_t w;
        memcpy(&w, enc + k * 8, 8);
        uint64_t idx = (uint64_t)(k + 1);
        esum += w * idx;
        exor ^= w ^ idx;
    }
    uint64_t dsum = 0, dxor = 0;
    size_t nw = n / 8;
    for (size_t k = 0; k < nw; k++) {
        uint64_t w;
        memcpy(&w, dec + k * 8, 8);
        uint64_t idx = (uint64_t)(k + 1);
        dsum += w * idx;
        dxor ^= w ^ idx;
    }
    return (esum ^ exor) ^ ((dsum ^ dxor) * 1000003ULL);
}

static uint64_t bench_hex_optimized(void) {
    size_t n = (size_t)bench_black_box_u64(HEX_N);
    const uint8_t *in = g_hex_in;
    uint8_t *enc = g_hex_enc;
    uint8_t *dec = g_hex_dec;

    // 8x unrolled encode via 256-entry u16 pair LUT -> 64-bit word stores
    for (size_t i = 0; i < n; i += 8) {
        uint64_t w;
        memcpy(&w, in + i, 8);
        uint64_t o0 = (uint64_t)g_hex_enc_lut[w & 255u]
                    | ((uint64_t)g_hex_enc_lut[(w >> 8) & 255u] << 16)
                    | ((uint64_t)g_hex_enc_lut[(w >> 16) & 255u] << 32)
                    | ((uint64_t)g_hex_enc_lut[(w >> 24) & 255u] << 48);
        uint64_t o1 = (uint64_t)g_hex_enc_lut[(w >> 32) & 255u]
                    | ((uint64_t)g_hex_enc_lut[(w >> 40) & 255u] << 16)
                    | ((uint64_t)g_hex_enc_lut[(w >> 48) & 255u] << 32)
                    | ((uint64_t)g_hex_enc_lut[(w >> 56) & 255u] << 48);
        memcpy(enc + i * 2, &o0, 8);
        memcpy(enc + i * 2 + 8, &o1, 8);
    }

    // 8x unrolled decode via 256-byte hi/lo LUTs -> 64-bit word stores
    for (size_t i = 0; i < n; i += 8) {
        uint64_t e0, e1;
        memcpy(&e0, enc + i * 2, 8);
        memcpy(&e1, enc + i * 2 + 8, 8);
        uint64_t b0 = (uint64_t)(g_hex_dec_hi[e0 & 255u] | g_hex_dec_lo[(e0 >> 8) & 255u]);
        uint64_t b1 = (uint64_t)(g_hex_dec_hi[(e0 >> 16) & 255u] | g_hex_dec_lo[(e0 >> 24) & 255u]);
        uint64_t b2 = (uint64_t)(g_hex_dec_hi[(e0 >> 32) & 255u] | g_hex_dec_lo[(e0 >> 40) & 255u]);
        uint64_t b3 = (uint64_t)(g_hex_dec_hi[(e0 >> 48) & 255u] | g_hex_dec_lo[(e0 >> 56) & 255u]);
        uint64_t b4 = (uint64_t)(g_hex_dec_hi[e1 & 255u] | g_hex_dec_lo[(e1 >> 8) & 255u]);
        uint64_t b5 = (uint64_t)(g_hex_dec_hi[(e1 >> 16) & 255u] | g_hex_dec_lo[(e1 >> 24) & 255u]);
        uint64_t b6 = (uint64_t)(g_hex_dec_hi[(e1 >> 32) & 255u] | g_hex_dec_lo[(e1 >> 40) & 255u]);
        uint64_t b7 = (uint64_t)(g_hex_dec_hi[(e1 >> 48) & 255u] | g_hex_dec_lo[(e1 >> 56) & 255u]);
        uint64_t out_w = b0 | (b1 << 8) | (b2 << 16) | (b3 << 24)
                       | (b4 << 32) | (b5 << 40) | (b6 << 48) | (b7 << 56);
        memcpy(dec + i, &out_w, 8);
    }

    uint64_t esum = 0, exor = 0;
    size_t enw = (n * 2) / 8;
    for (size_t k = 0; k < enw; k++) {
        uint64_t w;
        memcpy(&w, enc + k * 8, 8);
        uint64_t idx = (uint64_t)(k + 1);
        esum += w * idx;
        exor ^= w ^ idx;
    }
    uint64_t dsum = 0, dxor = 0;
    size_t nw = n / 8;
    for (size_t k = 0; k < nw; k++) {
        uint64_t w;
        memcpy(&w, dec + k * 8, 8);
        uint64_t idx = (uint64_t)(k + 1);
        dsum += w * idx;
        dxor ^= w ^ idx;
    }
    return (esum ^ exor) ^ ((dsum ^ dxor) * 1000003ULL);
}

// ============================================================================
// 3. Glob Wildcard Matching (4,096 file paths x 16 patterns)
// ============================================================================
#define GLOB_N_PATHS 4096
#define GLOB_N_PATS  16

static uint8_t  g_paths_buf[GLOB_N_PATHS * 80];
static uint32_t g_path_off[GLOB_N_PATHS];
static uint32_t g_path_len[GLOB_N_PATHS];

static uint8_t  g_pats_buf[1024];
static uint32_t g_pat_off[GLOB_N_PATS];
static uint32_t g_pat_len[GLOB_N_PATS];
static uint32_t g_pat_pfx[GLOB_N_PATS];

static void append_str(uint8_t *buf, uint32_t *pos, const char *s) {
    while (*s) {
        buf[(*pos)++] = (uint8_t)(*s++);
    }
}

static void init_glob(void) {
    static const char *ROOTS[8] = {"src", "lib", "pkg", "app", "bin", "opt", "var", "usr"};
    static const char *PKGS[8]  = {"compiler", "runtime", "network", "storage", "metrics", "planner", "encoder", "service"};
    static const char *SUBS[8]  = {"internal", "frontend", "handlers", "adapters", "pipeline", "backends", "fixtures", "protocol"};
    static const char *TIERS[8] = {"v1", "v2", "test", "impl", "core", "fast", "safe", "util"};
    static const char *MODS[16] = {
        "parser", "lexer", "router", "socket", "buffer", "stream", "cipher", "huffman",
        "matcher", "decoder", "planner", "scanner", "checker", "emitter", "builder", "session"
    };
    static const char *EXTS[8]  = {"dew", "zig", "rs", "c", "h", "json", "toml", "wasm"};

    uint64_t state = 0x2545F4914F6CDD1DULL;
    uint32_t pos = 0;
    for (uint32_t i = 0; i < GLOB_N_PATHS; i++) {
        uint64_t r1 = splitmix64_next(&state);
        uint64_t r2 = splitmix64_next(&state);
        g_path_off[i] = pos;
        append_str(g_paths_buf, &pos, ROOTS[r1 & 7u]);
        g_paths_buf[pos++] = '/';
        append_str(g_paths_buf, &pos, PKGS[(r1 >> 3) & 7u]);
        g_paths_buf[pos++] = '/';
        append_str(g_paths_buf, &pos, SUBS[(r1 >> 6) & 7u]);
        g_paths_buf[pos++] = '/';
        append_str(g_paths_buf, &pos, TIERS[(r1 >> 9) & 7u]);
        g_paths_buf[pos++] = '/';
        append_str(g_paths_buf, &pos, MODS[(r1 >> 12) & 15u]);
        g_paths_buf[pos++] = '_';
        uint32_t id = (uint32_t)(r2 % 10000ULL);
        g_paths_buf[pos++] = (uint8_t)('0' + (id / 1000u) % 10u);
        g_paths_buf[pos++] = (uint8_t)('0' + (id / 100u) % 10u);
        g_paths_buf[pos++] = (uint8_t)('0' + (id / 10u) % 10u);
        g_paths_buf[pos++] = (uint8_t)('0' + (id % 10u));
        g_paths_buf[pos++] = '_';
        append_str(g_paths_buf, &pos, MODS[(r1 >> 16) & 15u]);
        g_paths_buf[pos++] = '.';
        append_str(g_paths_buf, &pos, EXTS[(r1 >> 20) & 7u]);
        g_path_len[i] = pos - g_path_off[i];
    }

    static const char *PATS[GLOB_N_PATS] = {
        "src/compiler/*/parser_*.dew",
        "lib/runtime/internal/v?/buffer_*_stream.rs",
        "*/network/*/*_0???_*.c",
        "pkg/*/handlers/core/*encoder*.json",
        "app/service/frontend/fast/router_????_*.zig",
        "*.wasm",
        "src/*/*/*/lexer_*_*.dew",
        "??""?/storage/adapters/*/socket_*_buffer.?",
        "opt/metrics/pipeline/safe/*_12*_*.toml",
        "*/*/*/*/*huffman*.*",
        "usr/planner/backends/util/matcher_????_checker.h",
        "var/encoder/fixtures/test/*decoder*_*.*",
        "*/compiler/frontend/*/*_??0?_*.dew",
        "lib/*/pipeline/*/*scanner*.rs",
        "bin/network/*/impl/*_*_*.c",
        "*/*/*/*/*_00*_*.*"
    };

    uint32_t ppos = 0;
    for (uint32_t p = 0; p < GLOB_N_PATS; p++) {
        g_pat_off[p] = ppos;
        append_str(g_pats_buf, &ppos, PATS[p]);
        uint32_t plen = ppos - g_pat_off[p];
        g_pat_len[p] = plen;
        uint32_t pfx = 0;
        while (pfx < plen && g_pats_buf[g_pat_off[p] + pfx] != '*' && g_pats_buf[g_pat_off[p] + pfx] != '?') {
            pfx++;
        }
        g_pat_pfx[p] = pfx;
    }
}

static bool glob_dp_match(const uint8_t *s, uint32_t slen, const uint8_t *p, uint32_t plen) {
    uint8_t row_a[64];
    uint8_t row_b[64];
    uint8_t *prev = row_a;
    uint8_t *curr = row_b;

    prev[0] = 1;
    for (uint32_t j = 1; j <= plen; j++) {
        prev[j] = (p[j - 1] == '*') ? prev[j - 1] : 0;
    }
    for (uint32_t i = 0; i < slen; i++) {
        uint8_t sc = s[i];
        curr[0] = 0;
        for (uint32_t j = 1; j <= plen; j++) {
            uint8_t pc = p[j - 1];
            if (pc == '*') {
                curr[j] = prev[j] | curr[j - 1];
            } else if (pc == '?' || pc == sc) {
                curr[j] = prev[j - 1];
            } else {
                curr[j] = 0;
            }
        }
        uint8_t *tmp = prev;
        prev = curr;
        curr = tmp;
    }
    return prev[plen] != 0;
}

static inline bool glob_two_ptr_match(
    const uint8_t *s, uint32_t slen,
    const uint8_t *p, uint32_t plen, uint32_t pfx_len
) {
    if (pfx_len > 0) {
        if (slen < pfx_len) return false;
        if (s[0] != p[0]) return false;
        for (uint32_t k = 1; k < pfx_len; k++) {
            if (s[k] != p[k]) return false;
        }
    }
    uint32_t si = pfx_len;
    uint32_t pi = pfx_len;
    uint32_t star_p = 0xFFFFFFFFu;
    uint32_t star_s = 0;
    while (si < slen) {
        if (pi < plen && (p[pi] == '?' || p[pi] == s[si])) {
            si++;
            pi++;
        } else if (pi < plen && p[pi] == '*') {
            star_p = pi;
            star_s = si;
            pi++;
        } else if (star_p != 0xFFFFFFFFu) {
            pi = star_p + 1u;
            star_s++;
            si = star_s;
        } else {
            return false;
        }
    }
    while (pi < plen && p[pi] == '*') {
        pi++;
    }
    return pi == plen;
}

static uint64_t bench_glob_idiomatic(void) {
    uint32_t n_paths = (uint32_t)bench_black_box_u64(GLOB_N_PATHS);
    uint64_t matched = 0;
    uint64_t whash = 0;
    for (uint32_t i = 0; i < n_paths; i++) {
        const uint8_t *s = g_paths_buf + g_path_off[i];
        uint32_t slen = g_path_len[i];
        for (uint32_t p = 0; p < GLOB_N_PATS; p++) {
            if (glob_dp_match(s, slen, g_pats_buf + g_pat_off[p], g_pat_len[p])) {
                matched++;
                uint64_t id = (uint64_t)i * 16ULL + (uint64_t)p + 1ULL;
                whash = whash * 1315423911ULL ^ (id * 2654435761ULL);
            }
        }
    }
    return (matched << 32) ^ whash;
}

static uint64_t bench_glob_optimized(void) {
    uint32_t n_paths = (uint32_t)bench_black_box_u64(GLOB_N_PATHS);
    uint64_t matched = 0;
    uint64_t whash = 0;
    for (uint32_t i = 0; i < n_paths; i++) {
        const uint8_t *s = g_paths_buf + g_path_off[i];
        uint32_t slen = g_path_len[i];
        for (uint32_t p = 0; p < GLOB_N_PATS; p++) {
            if (glob_two_ptr_match(s, slen, g_pats_buf + g_pat_off[p], g_pat_len[p], g_pat_pfx[p])) {
                matched++;
                uint64_t id = (uint64_t)i * 16ULL + (uint64_t)p + 1ULL;
                whash = whash * 1315423911ULL ^ (id * 2654435761ULL);
            }
        }
    }
    return (matched << 32) ^ whash;
}

// ============================================================================
// 4. IPv4 CIDR Longest-Prefix Match (2,048 routes /8../24, 100,000 lookups)
// ============================================================================
#define CIDR_N_ROUTES  2048
#define CIDR_N_LOOKUPS 100000
#define TRIE_MAX_NODES 50000
#define DIR24_MAX_BLKS 2048

static uint32_t g_route_ip[CIDR_N_ROUTES];
static uint32_t g_route_len[CIDR_N_ROUTES];
static uint32_t g_route_nh[CIDR_N_ROUTES];
static uint32_t g_lookups[CIDR_N_LOOKUPS];

// Idiomatic: binary prefix trie
static uint32_t g_trie_left[TRIE_MAX_NODES];
static uint32_t g_trie_right[TRIE_MAX_NODES];
static uint32_t g_trie_nh[TRIE_MAX_NODES];

// Optimized: DIR-24-8 (16-bit top table + 256-entry /24 leaf blocks)
static uint32_t g_tbl16[65536];
static uint32_t g_tbl24[DIR24_MAX_BLKS * 256];

static void init_ip_cidr(void) {
    uint64_t state = 0x9E3779B97F4A7C15ULL;

    // 1. Generate 2,048 deterministic routes (/8../24) with realistic overlap
    for (uint32_t i = 0; i < CIDR_N_ROUTES; i++) {
        uint64_t r = splitmix64_next(&state);
        uint32_t ip;
        uint32_t plen;
        if (i < 32u) {
            ip = (((i * 7u + 10u) & 255u) << 24);
            plen = 8u;
        } else if (i < 288u) {
            uint32_t oct0 = ((r & 3u) < 3u) ? (g_route_ip[(r >> 2) & 31u] >> 24) : ((uint32_t)(r >> 16) & 255u);
            uint32_t oct1 = (uint32_t)(r >> 24) & 255u;
            ip = (oct0 << 24) | (oct1 << 16);
            plen = 12u + (uint32_t)((r >> 8) % 5u);
        } else {
            uint32_t top16;
            if ((r & 3u) < 3u) {
                top16 = g_route_ip[32u + ((uint32_t)(r >> 2) & 255u)] >> 16;
            } else {
                top16 = (uint32_t)(r >> 16) & 0xFFFFu;
            }
            uint32_t oct2 = (uint32_t)(r >> 32) & 255u;
            ip = (top16 << 16) | (oct2 << 8);
            plen = 17u + (uint32_t)((r >> 40) & 7u);
        }
        uint32_t mask = 0xFFFFFFFFu << (32u - plen);
        g_route_ip[i] = ip & mask;
        g_route_len[i] = plen;
        g_route_nh[i] = ((i * 37u + 1u) & 0x7FFFu) + 1u;
    }

    // 2. Generate 100,000 deterministic IPv4 lookups
    for (uint32_t i = 0; i < CIDR_N_LOOKUPS; i++) {
        uint64_t r = splitmix64_next(&state);
        uint32_t bucket = (uint32_t)(r & 15u);
        if (bucket < 12u) {
            uint32_t idx = (uint32_t)(r >> 4) & 2047u;
            uint32_t host_mask = (1u << (32u - g_route_len[idx])) - 1u;
            g_lookups[i] = g_route_ip[idx] | ((uint32_t)(r >> 16) & host_mask);
        } else if (bucket < 14u) {
            uint32_t base = g_route_ip[(uint32_t)(r >> 4) & 31u];
            g_lookups[i] = base | ((uint32_t)(r >> 16) & 0x00FFFFFFu);
        } else {
            g_lookups[i] = (uint32_t)(r >> 32);
        }
    }

    // 3. Build binary prefix trie (root = 0, child 0 = empty)
    g_trie_left[0] = 0;
    g_trie_right[0] = 0;
    g_trie_nh[0] = 0;
    uint32_t trie_count = 1;
    for (uint32_t i = 0; i < CIDR_N_ROUTES; i++) {
        uint32_t ip = g_route_ip[i];
        uint32_t plen = g_route_len[i];
        uint32_t cur = 0;
        for (uint32_t b = 0; b < plen; b++) {
            uint32_t bit = (ip >> (31u - b)) & 1u;
            uint32_t nxt = (bit == 0) ? g_trie_left[cur] : g_trie_right[cur];
            if (nxt == 0) {
                nxt = trie_count++;
                g_trie_left[nxt] = 0;
                g_trie_right[nxt] = 0;
                g_trie_nh[nxt] = 0;
                if (bit == 0) g_trie_left[cur] = nxt;
                else g_trie_right[cur] = nxt;
            }
            cur = nxt;
        }
        g_trie_nh[cur] = g_route_nh[i];
    }

    // 4. Build DIR-24-8 table in strictly ascending prefix length order (8..24)
    memset(g_tbl16, 0, sizeof(g_tbl16));
    uint32_t blk_count = 0;
    for (uint32_t plen = 8u; plen <= 16u; plen++) {
        uint32_t span = 1u << (16u - plen);
        for (uint32_t i = 0; i < CIDR_N_ROUTES; i++) {
            if (g_route_len[i] != plen) continue;
            uint32_t start = g_route_ip[i] >> 16;
            uint32_t nh = g_route_nh[i];
            for (uint32_t k = 0; k < span; k++) {
                g_tbl16[start + k] = nh;
            }
        }
    }
    for (uint32_t plen = 17u; plen <= 24u; plen++) {
        uint32_t span = 1u << (24u - plen);
        for (uint32_t i = 0; i < CIDR_N_ROUTES; i++) {
            if (g_route_len[i] != plen) continue;
            uint32_t top16 = g_route_ip[i] >> 16;
            uint32_t entry = g_tbl16[top16];
            uint32_t blk_idx;
            if ((entry & 0x80000000u) == 0) {
                blk_idx = blk_count++;
                uint32_t base = blk_idx << 8;
                for (uint32_t c = 0; c < 256u; c++) {
                    g_tbl24[base + c] = entry;
                }
                g_tbl16[top16] = 0x80000000u | blk_idx;
            } else {
                blk_idx = entry & 0x7FFFFFFFu;
            }
            uint32_t base = blk_idx << 8;
            uint32_t start = (g_route_ip[i] >> 8) & 255u;
            uint32_t nh = g_route_nh[i];
            for (uint32_t k = 0; k < span; k++) {
                g_tbl24[base + start + k] = nh;
            }
        }
    }
}

static uint64_t bench_ip_cidr_idiomatic(void) {
    uint32_t n = (uint32_t)bench_black_box_u64(CIDR_N_LOOKUPS);
    uint64_t sum = 0;
    uint64_t wsum = 0;
    for (uint32_t i = 0; i < n; i++) {
        uint32_t ip = g_lookups[i];
        uint32_t cur = 0;
        uint32_t best = 0;
        for (uint32_t step = 0; step < 32u; step++) {
            uint32_t bit = (ip >> (31u - step)) & 1u;
            uint32_t nxt = (bit == 0) ? g_trie_left[cur] : g_trie_right[cur];
            if (nxt == 0) break;
            cur = nxt;
            uint32_t nh = g_trie_nh[cur];
            if (nh != 0) best = nh;
        }
        sum += (uint64_t)best;
        wsum += (uint64_t)best * (uint64_t)(i + 1u);
    }
    return wsum ^ (sum * 1000003ULL);
}

static uint64_t bench_ip_cidr_optimized(void) {
    uint32_t n = (uint32_t)bench_black_box_u64(CIDR_N_LOOKUPS);
    const uint32_t *lookups = g_lookups;
    const uint32_t *tbl16 = g_tbl16;
    const uint32_t *tbl24 = g_tbl24;
    uint64_t sum = 0;
    uint64_t wsum = 0;
    uint32_t i = 0;
    while (i + 4u <= n) {
        uint32_t ip0 = lookups[i];
        uint32_t ip1 = lookups[i + 1u];
        uint32_t ip2 = lookups[i + 2u];
        uint32_t ip3 = lookups[i + 3u];

        uint32_t e0 = tbl16[ip0 >> 16];
        uint32_t nh0 = ((e0 & 0x80000000u) != 0) ? tbl24[((e0 & 0x7FFFFFFFu) << 8) | ((ip0 >> 8) & 255u)] : e0;

        uint32_t e1 = tbl16[ip1 >> 16];
        uint32_t nh1 = ((e1 & 0x80000000u) != 0) ? tbl24[((e1 & 0x7FFFFFFFu) << 8) | ((ip1 >> 8) & 255u)] : e1;

        uint32_t e2 = tbl16[ip2 >> 16];
        uint32_t nh2 = ((e2 & 0x80000000u) != 0) ? tbl24[((e2 & 0x7FFFFFFFu) << 8) | ((ip2 >> 8) & 255u)] : e2;

        uint32_t e3 = tbl16[ip3 >> 16];
        uint32_t nh3 = ((e3 & 0x80000000u) != 0) ? tbl24[((e3 & 0x7FFFFFFFu) << 8) | ((ip3 >> 8) & 255u)] : e3;

        sum += (uint64_t)nh0 + (uint64_t)nh1 + (uint64_t)nh2 + (uint64_t)nh3;
        wsum += (uint64_t)nh0 * (uint64_t)(i + 1u)
              + (uint64_t)nh1 * (uint64_t)(i + 2u)
              + (uint64_t)nh2 * (uint64_t)(i + 3u)
              + (uint64_t)nh3 * (uint64_t)(i + 4u);
        i += 4u;
    }
    while (i < n) {
        uint32_t ip = lookups[i];
        uint32_t e = tbl16[ip >> 16];
        uint32_t nh = ((e & 0x80000000u) != 0) ? tbl24[((e & 0x7FFFFFFFu) << 8) | ((ip >> 8) & 255u)] : e;
        sum += (uint64_t)nh;
        wsum += (uint64_t)nh * (uint64_t)(i + 1u);
        i++;
    }
    return wsum ^ (sum * 1000003ULL);
}

int main(void) {
    init_huffman();
    init_hex();
    init_glob();
    init_ip_cidr();

    bench_run("huffman_codec", "idiomatic", bench_huffman_idiomatic, 15000000ULL, 15);
    bench_run("huffman_codec", "optimized", bench_huffman_optimized, 15000000ULL, 15);
    bench_run("hex_codec", "idiomatic", bench_hex_idiomatic, 15000000ULL, 15);
    bench_run("hex_codec", "optimized", bench_hex_optimized, 15000000ULL, 15);
    bench_run("glob_match", "idiomatic", bench_glob_idiomatic, 15000000ULL, 15);
    bench_run("glob_match", "optimized", bench_glob_optimized, 15000000ULL, 15);
    bench_run("ip_cidr_match", "idiomatic", bench_ip_cidr_idiomatic, 15000000ULL, 15);
    bench_run("ip_cidr_match", "optimized", bench_ip_cidr_optimized, 15000000ULL, 15);
    return 0;
}

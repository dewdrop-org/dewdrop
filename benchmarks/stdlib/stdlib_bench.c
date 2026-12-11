// C peer for Dewdrop Stdlib Benchmark Suite (clang -O3 -march=x86-64-v3 -fno-math-errno -lz -lm)
#define _GNU_SOURCE
#include <ctype.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <zlib.h>

#define MIN_SAMPLE_NS 15000000ULL
#define TIMED_SAMPLES 11

static inline uint64_t monotonic_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

static inline uint64_t black_box_u64(uint64_t x) {
    __asm__ volatile("" : "+r"(x) : : "memory");
    return x;
}

static uint64_t sm64_mix(uint64_t x) {
    uint64_t z1 = (x ^ (x >> 30)) * 13787848793156543929ULL;
    uint64_t z2 = (z1 ^ (z1 >> 27)) * 10723151780598845931ULL;
    return z2 ^ (z2 >> 31);
}

static void fill_pattern_bytes(uint8_t *out, size_t count, uint64_t seed) {
    uint64_t s = seed;
    for (size_t i = 0; i < count; i++) {
        s += 11400714819323198485ULL;
        out[i] = (uint8_t)(sm64_mix(s) & 255U);
    }
}

static void fill_ascii_text(uint8_t *out, size_t count) {
    uint64_t s = 0x123456789abcdef0ULL;
    for (size_t i = 0; i < count; i++) {
        s += 11400714819323198485ULL;
        uint32_t v = (uint32_t)sm64_mix(s) & 63U;
        if (v < 26U) out[i] = (uint8_t)(65U + v);
        else if (v < 52U) out[i] = (uint8_t)(97U + (v - 26U));
        else if (v < 62U) out[i] = (uint8_t)(48U + (v - 52U));
        else if (v == 62U) out[i] = 32U;
        else out[i] = 10U;
    }
}

static void fill_utf8_mixed(uint8_t *out, size_t target_len) {
    size_t len = 0;
    uint32_t i = 0;
    uint8_t *tmp = malloc(target_len + 16);
    if (!tmp) abort();
    while (len < target_len) {
        uint32_t r = i & 15U;
        if (r < 12U) {
            tmp[len++] = (uint8_t)(97U + (i % 26U));
        } else if (r == 12U) {
            tmp[len++] = 0xc3; tmp[len++] = 0xa9;
        } else if (r == 13U) {
            tmp[len++] = 0xce; tmp[len++] = 0xb1;
        } else if (r == 14U) {
            tmp[len++] = 0xe4; tmp[len++] = 0xb8; tmp[len++] = 0xad;
        } else {
            tmp[len++] = 0xf0; tmp[len++] = 0x9f; tmp[len++] = 0x9a; tmp[len++] = 0x80;
        }
        i++;
    }
    memcpy(out, tmp, target_len);
    free(tmp);
    if (target_len >= 4) {
        out[target_len - 4] = 'a';
        out[target_len - 3] = 'b';
        out[target_len - 2] = 'c';
        out[target_len - 1] = 'd';
    }
}

static size_t fill_structured_logs(uint8_t *out, size_t target_len) {
    size_t len = 0;
    char line[256];
    for (uint32_t i = 0; len < target_len; i++) {
        int n = snprintf(line, sizeof(line),
            "2026-12-10T20:38:04Z INFO worker=%u req_id=%u path=/api/v1/items/%u status=200 latency_us=%u\n",
            i & 15U, 100000U + i, (i * 7U) & 255U, 120U + ((i * 37U) & 511U));
        size_t take = (len + (size_t)n <= target_len) ? (size_t)n : (target_len - len);
        memcpy(out + len, line, take);
        len += take;
    }
    return len;
}

static int cmp_u64(const void *a, const void *b) {
    uint64_t x = *(const uint64_t *)a, y = *(const uint64_t *)b;
    return (x > y) - (x < y);
}

static uint64_t cal_batch(uint64_t dt) {
    if (dt >= MIN_SAMPLE_NS) return 1;
    uint64_t d = dt ? dt : 1;
    uint64_t b = MIN_SAMPLE_NS / d;
    if (b < 1) return 1;
    if (b > 200000) return 200000;
    return b;
}

static void print_result(const char *group, const char *name, uint64_t chk, uint64_t batch, uint64_t samples[TIMED_SAMPLES]) {
    qsort(samples, TIMED_SAMPLES, sizeof(uint64_t), cmp_u64);
    uint64_t med = samples[TIMED_SAMPLES / 2];
    uint64_t min_v = samples[0];
    uint64_t p95 = samples[((TIMED_SAMPLES - 1) * 95) / 100];
    printf("RESULT %s %s %llu %llu %llu %llu %llu\n",
        group, name, (unsigned long long)chk, (unsigned long long)batch,
        (unsigned long long)med, (unsigned long long)min_v, (unsigned long long)p95);
    fflush(stdout);
}

#define RUN_BENCH(group, name, expr) do { \
    uint64_t _t0 = monotonic_ns(); \
    uint64_t _c0 = black_box_u64((expr)); \
    uint64_t _t1 = monotonic_ns(); \
    uint64_t _b = cal_batch(_t1 - _t0); \
    uint64_t _samples[TIMED_SAMPLES]; \
    uint64_t _chk = _c0; \
    for (int _s = 0; _s < TIMED_SAMPLES; _s++) { \
        uint64_t _s0 = monotonic_ns(); \
        for (uint64_t _k = 0; _k < _b; _k++) { _chk = black_box_u64((expr)); } \
        _samples[_s] = (monotonic_ns() - _s0) / _b; \
    } \
    print_result((group), (name), _chk, _b, _samples); \
} while (0)

// --- Group 3: bytes_utf8 ---

static bool c_utf8_valid(const uint8_t *s, size_t n) {
    size_t i = 0;
    while (i < n) {
        uint8_t c = s[i];
        if (c < 0x80) { i++; continue; }
        if (c < 0xc2 || c > 0xf4 || i + 1 >= n) return false;
        uint8_t b1 = s[i + 1];
        if ((b1 & 0xc0) != 0x80) return false;
        if (c < 0xe0) { i += 2; continue; }
        if (i + 2 >= n) return false;
        uint8_t b2 = s[i + 2];
        if ((b2 & 0xc0) != 0x80) return false;
        if ((c == 0xe0 && b1 < 0xa0) || (c == 0xed && b1 >= 0xa0)) return false;
        if (c < 0xf0) { i += 3; continue; }
        if (i + 3 >= n) return false;
        uint8_t b3 = s[i + 3];
        if ((b3 & 0xc0) != 0x80) return false;
        if ((c == 0xf0 && b1 < 0x90) || (c == 0xf4 && b1 >= 0x90)) return false;
        i += 4;
    }
    return true;
}

static size_t c_utf8_char_count(const uint8_t *s, size_t n) {
    if (!c_utf8_valid(s, n)) return 0;
    size_t cnt = 0;
    for (size_t i = 0; i < n; i++) {
        if ((s[i] & 0xc0) != 0x80) cnt++;
    }
    return cnt;
}

static uint64_t bench_bytes_eq_64k(const uint8_t *a, const uint8_t *b, size_t n) {
    uint64_t acc = 0;
    for (int i = 0; i < 256; i++) {
        __asm__ volatile("" : "+r"(a), "+r"(b) : : "memory");
        if (memcmp(a, b, n) == 0) acc++;
    }
    return acc;
}

static uint64_t bench_bytes_find_byte_64k(const uint8_t *hay, size_t n) {
    uint64_t acc = 0;
    for (int i = 0; i < 256; i++) {
        __asm__ volatile("" : "+r"(hay) : : "memory");
        const uint8_t *p = memchr(hay, '!', n);
        if (p) acc += (uint64_t)(p - hay);
    }
    return acc;
}

static uint64_t bench_bytes_find_sub_64k(const uint8_t *hay, size_t n, const uint8_t *needle, size_t nl) {
    uint64_t acc = 0;
    for (int i = 0; i < 64; i++) {
        __asm__ volatile("" : "+r"(hay), "+r"(needle) : : "memory");
        const uint8_t *p = memmem(hay, n, needle, nl);
        if (p) acc += (uint64_t)(p - hay);
    }
    return acc;
}

static uint64_t bench_bytes_copy_append_64k(const uint8_t *src, size_t n) {
    uint64_t acc = 0;
    for (int i = 0; i < 64; i++) {
        __asm__ volatile("" : "+r"(src) : : "memory");
        uint8_t *dst = malloc(n);
        memcpy(dst, src, n);
        __asm__ volatile("" : : "r"(dst) : "memory");
        acc += n + dst[n - 1];
        free(dst);
    }
    return acc;
}

static uint64_t bench_bytes_ascii_lower_64k(const uint8_t *src, size_t n) {
    uint64_t acc = 0;
    for (int i = 0; i < 32; i++) {
        __asm__ volatile("" : "+r"(src) : : "memory");
        uint8_t *out = malloc(n);
        for (size_t j = 0; j < n; j++) {
            uint8_t c = src[j];
            out[j] = (c >= 'A' && c <= 'Z') ? (uint8_t)(c + 32) : c;
        }
        __asm__ volatile("" : : "r"(out) : "memory");
        acc += n + out[0] + out[n - 1];
        free(out);
    }
    return acc;
}

static uint64_t bench_utf8_valid_64k(const uint8_t *src, size_t n) {
    uint64_t acc = 0;
    for (int i = 0; i < 32; i++) {
        __asm__ volatile("" : "+r"(src) : : "memory");
        if (c_utf8_valid(src, n)) acc++;
    }
    return acc;
}

static uint64_t bench_utf8_char_count_64k(const uint8_t *src, size_t n) {
    uint64_t acc = 0;
    for (int i = 0; i < 32; i++) {
        __asm__ volatile("" : "+r"(src) : : "memory");
        acc += c_utf8_char_count(src, n);
    }
    return acc;
}

// --- Group 4: Crypto (zlib crc32 + FIPS SHA-256 + CT compare) ---

static const uint32_t SHA256_K[64] = {
    0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
    0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
    0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
    0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
    0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
    0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
    0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2
};

static inline uint32_t rotr32(uint32_t x, int n) { return (x >> n) | (x << (32 - n)); }

static void sha256_block(uint32_t h[8], const uint8_t b[64]) {
    uint32_t w[64];
    for (int i = 0; i < 16; i++) {
        w[i] = ((uint32_t)b[i*4] << 24) | ((uint32_t)b[i*4+1] << 16) | ((uint32_t)b[i*4+2] << 8) | b[i*4+3];
    }
    for (int i = 16; i < 64; i++) {
        uint32_t s0 = rotr32(w[i-15], 7) ^ rotr32(w[i-15], 18) ^ (w[i-15] >> 3);
        uint32_t s1 = rotr32(w[i-2], 17) ^ rotr32(w[i-2], 19) ^ (w[i-2] >> 10);
        w[i] = w[i-16] + s0 + w[i-7] + s1;
    }
    uint32_t a=h[0],bb=h[1],c=h[2],d=h[3],e=h[4],f=h[5],g=h[6],hh=h[7];
    for (int i = 0; i < 64; i++) {
        uint32_t S1 = rotr32(e,6)^rotr32(e,11)^rotr32(e,25);
        uint32_t ch = (e & f) ^ (~e & g);
        uint32_t t1 = hh + S1 + ch + SHA256_K[i] + w[i];
        uint32_t S0 = rotr32(a,2)^rotr32(a,13)^rotr32(a,22);
        uint32_t maj = (a & bb) ^ (a & c) ^ (bb & c);
        uint32_t t2 = S0 + maj;
        hh=g; g=f; f=e; e=d+t1; d=c; c=bb; bb=a; a=t1+t2;
    }
    h[0]+=a; h[1]+=bb; h[2]+=c; h[3]+=d; h[4]+=e; h[5]+=f; h[6]+=g; h[7]+=hh;
}

static void c_sha256(const uint8_t *data, size_t len, uint8_t out[32]) {
    uint32_t h[8] = {0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};
    size_t i = 0;
    for (; i + 64 <= len; i += 64) sha256_block(h, data + i);
    uint8_t tail[128] = {0};
    size_t rem = len - i;
    memcpy(tail, data + i, rem);
    tail[rem] = 0x80;
    size_t pad_len = (rem < 56) ? 64 : 128;
    uint64_t bits = (uint64_t)len * 8ULL;
    for (int k = 0; k < 8; k++) tail[pad_len - 1 - k] = (uint8_t)(bits >> (k * 8));
    sha256_block(h, tail);
    if (pad_len == 128) sha256_block(h, tail + 64);
    for (int k = 0; k < 8; k++) {
        out[k*4] = (uint8_t)(h[k] >> 24);
        out[k*4+1] = (uint8_t)(h[k] >> 16);
        out[k*4+2] = (uint8_t)(h[k] >> 8);
        out[k*4+3] = (uint8_t)(h[k]);
    }
}

static uint64_t digest_chk(const uint8_t *d) {
    uint64_t h = 0;
    for (int i = 0; i < 8; i++) h = (h << 8) | d[i];
    return h;
}

static uint64_t bench_ct_eq_64k(const uint8_t *a, const uint8_t *b, size_t n) {
    uint64_t acc = 0;
    for (int r = 0; r < 128; r++) {
        __asm__ volatile("" : "+r"(a), "+r"(b) : : "memory");
        uint8_t diff = 0;
        for (size_t i = 0; i < n; i++) diff |= (uint8_t)(a[i] ^ b[i]);
        if (diff == 0) acc++;
    }
    return acc;
}

// --- Group 5: Compression (zlib) ---

static uint64_t bench_deflate_compress_64k(const uint8_t *src, size_t n, uint8_t *out, size_t cap) {
    z_stream s = {0};
    deflateInit2(&s, Z_DEFAULT_COMPRESSION, Z_DEFLATED, -15, 8, Z_DEFAULT_STRATEGY);
    s.next_in = (Bytef *)src;
    s.avail_in = (uInt)n;
    s.next_out = out;
    s.avail_out = (uInt)cap;
    deflate(&s, Z_FINISH);
    uint64_t produced = s.total_out;
    deflateEnd(&s);
    return produced;
}

static uint64_t bench_deflate_decompress_64k(const uint8_t *comp, size_t clen, uint8_t *out, size_t cap) {
    z_stream s = {0};
    inflateInit2(&s, -15);
    s.next_in = (Bytef *)comp;
    s.avail_in = (uInt)clen;
    s.next_out = out;
    s.avail_out = (uInt)cap;
    inflate(&s, Z_FINISH);
    uLong Produced = s.total_out;
    inflateEnd(&s);
    return (uint64_t)adler32(1L, out, (uInt)Produced);
}

// --- Group 6: Numbers ---

static uint64_t bench_fmt_u64_10k(void) {
    char *out = malloc(220000);
    size_t pos = 0;
    uint64_t s = 0x9e3779b97f4a7c15ULL;
    for (uint32_t i = 0; i < 10000; i++) {
        s += 11400714819323198485ULL;
        uint64_t v = sm64_mix(s) >> ((i & 3U) * 16U);
        char tmp[32];
        int n = 0;
        if (v == 0) { out[pos++] = '0'; }
        else {
            while (v) { tmp[n++] = (char)('0' + (v % 10)); v /= 10; }
            while (n--) out[pos++] = tmp[n];
        }
        out[pos++] = '\n';
    }
    uint64_t chk = (uint64_t)adler32(1L, (const Bytef *)out, (uInt)pos);
    free(out);
    return chk;
}

static uint64_t bench_parse_u64_10k(const char *buf, const uint32_t *offs, size_t n) {
    uint64_t acc = 0;
    for (size_t i = 0; i < n; i += 2) {
        acc += strtoull(buf + offs[i], NULL, 10);
    }
    return acc;
}

static uint64_t bench_fmt_f64_10k(void) {
    char *out = malloc(200000);
    size_t pos = 0;
    for (uint32_t i = 0; i < 10000; i++) {
        double v = (double)i * 0.3141592653589793 - 1500.25;
        pos += (size_t)snprintf(out + pos, 32, "%.6f\n", v);
    }
    uint64_t chk = (uint64_t)adler32(1L, (const Bytef *)out, (uInt)pos);
    free(out);
    return chk;
}

static uint64_t bench_parse_f64_10k(const char *buf, const uint32_t *offs, size_t n) {
    double sum = 0.0;
    for (size_t i = 0; i < n; i += 2) {
        sum += strtod(buf + offs[i], NULL) * 1e-23;
    }
    uint64_t bits;
    memcpy(&bits, &sum, sizeof(bits));
    return bits >> 16;
}

// --- Group 8: Allocator growth ---

static uint64_t bench_array_u8_grow_256k(const uint8_t *chunk) {
    uint64_t acc = 0;
    for (int c = 0; c < 8; c++) {
        size_t cap = 64, len = 0;
        uint8_t *buf = malloc(cap);
        for (int k = 0; k < 4096; k++) {
            __asm__ volatile("" : "+r"(chunk) : : "memory");
            if (len + 64 > cap) { cap *= 2; buf = realloc(buf, cap); }
            memcpy(buf + len, chunk, 64);
            len += 64;
        }
        __asm__ volatile("" : : "r"(buf) : "memory");
        acc += len + buf[len - 1];
        free(buf);
    }
    return acc;
}

// --- Group 10: Math ---

static uint64_t bench_math_exp_ln_50k(void) {
    double acc = 0.0;
    for (uint32_t i = 1; i <= 50000; i++) {
        double x = (double)i * 0.0001 - 2.5;
        acc += log(exp(x) + 1.0);
    }
    uint64_t bits; memcpy(&bits, &acc, 8);
    return bits >> 20;
}

static uint64_t bench_math_sin_cos_50k(void) {
    double acc = 0.0;
    for (uint32_t i = 0; i < 50000; i++) {
        double x = (double)i * 0.0013 - 30.0;
        double s = sin(x), c = cos(x);
        acc += s * s + c * c;
    }
    uint64_t bits; memcpy(&bits, &acc, 8);
    return bits >> 20;
}

static uint64_t bench_math_atan2_pow_20k(void) {
    double acc = 0.0;
    for (uint32_t i = 1; i <= 20000; i++) {
        double y = (double)i * 0.0005 - 5.0;
        double x = (double)((i * 7U) & 1023U) * 0.01 - 5.0;
        acc += atan2(y, x) + pow(1.0 + (double)(i & 255U) * 0.01, 2.35);
    }
    uint64_t bits; memcpy(&bits, &acc, 8);
    return bits >> 20;
}

static uint64_t bench_math_expm1_log1p_cbrt_50k(void) {
    double acc = 0.0;
    for (uint32_t i = 1; i <= 50000; i++) {
        double x = (double)i * 0.00002;
        acc += expm1(x) + log1p(x) + cbrt(x * 1000.0);
    }
    uint64_t bits; memcpy(&bits, &acc, 8);
    return bits >> 20;
}

static bool want_group(const char *filter, const char *g) {
    return !filter || strcmp(filter, g) == 0;
}

int main(int argc, char **argv) {
    const char *filter = NULL;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--group") == 0 && i + 1 < argc) filter = argv[++i];
    }

    if (want_group(filter, "bytes_utf8")) {
        uint8_t *a = malloc(65536), *b = malloc(65536), *hay = malloc(65536), *u8 = malloc(65536);
        fill_ascii_text(a, 65536);
        memcpy(b, a, 65536);
        memcpy(hay, a, 65536);
        hay[65500] = '!';
        const char *needle = "NEEDLE_12345";
        memcpy(hay + 65400, needle, 12);
        fill_utf8_mixed(u8, 65536);
        RUN_BENCH("bytes_utf8", "bytes_eq_64k", bench_bytes_eq_64k(a, b, 65536));
        RUN_BENCH("bytes_utf8", "bytes_find_byte_64k", bench_bytes_find_byte_64k(hay, 65536));
        RUN_BENCH("bytes_utf8", "bytes_find_sub_64k", bench_bytes_find_sub_64k(hay, 65536, (const uint8_t *)needle, 12));
        RUN_BENCH("bytes_utf8", "bytes_copy_append_64k", bench_bytes_copy_append_64k(a, 65536));
        RUN_BENCH("bytes_utf8", "bytes_ascii_lower_64k", bench_bytes_ascii_lower_64k(a, 65536));
        RUN_BENCH("bytes_utf8", "utf8_valid_64k", bench_utf8_valid_64k(u8, 65536));
        RUN_BENCH("bytes_utf8", "utf8_char_count_64k", bench_utf8_char_count_64k(u8, 65536));
        free(a); free(b); free(hay); free(u8);
    }

    if (want_group(filter, "crypto")) {
        uint8_t *d256 = malloc(262144), *d64 = malloc(65536), *d64b = malloc(65536);
        fill_pattern_bytes(d256, 262144, 0xfeedfacecafebeefULL);
        fill_pattern_bytes(d64, 65536, 0xfeedfacecafebeefULL);
        memcpy(d64b, d64, 65536);
        RUN_BENCH("crypto", "crc32_256k", (uint64_t)crc32(0L, d256, 262144));
        RUN_BENCH("crypto", "sha256_256k", ({ uint8_t out[32]; c_sha256(d256, 262144, out); digest_chk(out); }));
        RUN_BENCH("crypto", "ct_bytes_equal_64k", bench_ct_eq_64k(d64, d64b, 65536));
        free(d256); free(d64); free(d64b);
    }

    if (want_group(filter, "compress")) {
        uint8_t *d256 = malloc(262144), *logs = malloc(65536), *comp = malloc(131072), *dec = malloc(131072);
        fill_pattern_bytes(d256, 262144, 0xfeedfacecafebeefULL);
        fill_structured_logs(logs, 65536);
        size_t clen = (size_t)bench_deflate_compress_64k(logs, 65536, comp, 131072);
        RUN_BENCH("compress", "adler32_256k", (uint64_t)adler32(1L, d256, 262144));
        RUN_BENCH("compress", "deflate_compress_64k", bench_deflate_compress_64k(logs, 65536, comp, 131072));
        RUN_BENCH("compress", "deflate_decompress_64k", bench_deflate_decompress_64k(comp, clen, dec, 131072));
        free(d256); free(logs); free(comp); free(dec);
    }

    if (want_group(filter, "numbers")) {
        char *ubuf = malloc(220000);
        uint32_t *uoffs = malloc(20000 * sizeof(uint32_t));
        size_t upos = 0; uint64_t s = 0x9e3779b97f4a7c15ULL;
        for (uint32_t i = 0; i < 10000; i++) {
            uoffs[i*2] = (uint32_t)upos;
            s += 11400714819323198485ULL;
            uint64_t v = sm64_mix(s) >> ((i & 3U) * 16U);
            upos += (size_t)snprintf(ubuf + upos, 32, "%llu", (unsigned long long)v);
            uoffs[i*2+1] = (uint32_t)upos;
            ubuf[upos++] = '\0';
        }
        char *fbuf = malloc(240000);
        uint32_t *foffs = malloc(20000 * sizeof(uint32_t));
        size_t fpos = 0;
        const char *fstrs[4] = {"3.141592653589793", "-12345.67890123", "6.02214076e23", "1.602176634e-19"};
        for (uint32_t i = 0; i < 10000; i++) {
            foffs[i*2] = (uint32_t)fpos;
            const char *st = fstrs[i & 3U];
            size_t l = strlen(st);
            memcpy(fbuf + fpos, st, l + 1);
            foffs[i*2+1] = (uint32_t)(fpos + l);
            fpos += l + 1;
        }
        RUN_BENCH("numbers", "fmt_u64_10k", bench_fmt_u64_10k());
        RUN_BENCH("numbers", "parse_u64_10k", bench_parse_u64_10k(ubuf, uoffs, 20000));
        RUN_BENCH("numbers", "fmt_f64_10k", bench_fmt_f64_10k());
        RUN_BENCH("numbers", "parse_f64_10k", bench_parse_f64_10k(fbuf, foffs, 20000));
        free(ubuf); free(uoffs); free(fbuf); free(foffs);
    }

    if (want_group(filter, "alloc_io")) {
        uint8_t chunk[64];
        fill_ascii_text(chunk, 64);
        RUN_BENCH("alloc_io", "array_u8_grow_256k", bench_array_u8_grow_256k(chunk));
    }

    if (want_group(filter, "math")) {
        RUN_BENCH("math", "math_exp_ln_50k", bench_math_exp_ln_50k());
        RUN_BENCH("math", "math_sin_cos_50k", bench_math_sin_cos_50k());
        RUN_BENCH("math", "math_atan2_pow_20k", bench_math_atan2_pow_20k());
        RUN_BENCH("math", "math_expm1_log1p_cbrt_50k", bench_math_expm1_log1p_cbrt_50k());
    }
    return 0;
}

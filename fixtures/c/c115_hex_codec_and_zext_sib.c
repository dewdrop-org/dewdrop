#include <stdint.h>
#include <stddef.h>
#include <string.h>

static inline uint8_t hex_val_c(uint8_t c) {
    if (c >= '0' && c <= '9') return (uint8_t)(c - '0');
    if (c >= 'a' && c <= 'f') return (uint8_t)(c - 'a' + 10);
    if (c >= 'A' && c <= 'F') return (uint8_t)(c - 'A' + 10);
    return 0;
}

static void hex_enc_alpha(const uint8_t *in, const uint8_t *alpha, uint8_t *enc, size_t n) {
    for (size_t i = 0; i < n; i++) {
        uint8_t b = in[i];
        enc[i * 2] = alpha[b >> 4];
        enc[i * 2 + 1] = alpha[b & 15];
    }
}

static void hex_dec_idiom(const uint8_t *enc, uint8_t *dec, size_t n) {
    for (size_t i = 0; i < n; i++) {
        uint8_t hi = hex_val_c(enc[i * 2]);
        uint8_t lo = hex_val_c(enc[i * 2 + 1]);
        dec[i] = (uint8_t)((hi << 4) | lo);
    }
}

static void hex_enc_lut(const uint8_t *in, const uint16_t *lut, uint8_t *enc, size_t n) {
    for (size_t i = 0; i + 8 <= n; i += 8) {
        uint64_t w;
        memcpy(&w, in + i, 8);
        uint64_t o0 = (uint64_t)lut[w & 255]
                    | ((uint64_t)lut[(w >> 8) & 255] << 16)
                    | ((uint64_t)lut[(w >> 16) & 255] << 32)
                    | ((uint64_t)lut[(w >> 24) & 255] << 48);
        uint64_t o1 = (uint64_t)lut[(w >> 32) & 255]
                    | ((uint64_t)lut[(w >> 40) & 255] << 16)
                    | ((uint64_t)lut[(w >> 48) & 255] << 32)
                    | ((uint64_t)lut[(w >> 56) & 255] << 48);
        memcpy(enc + i * 2, &o0, 8);
        memcpy(enc + i * 2 + 8, &o1, 8);
    }
}

static void hex_dec_lut(const uint8_t *enc, const uint8_t *hi_lut, const uint8_t *lo_lut, uint8_t *dec, size_t n) {
    for (size_t i = 0; i + 8 <= n; i += 8) {
        uint64_t e0, e1;
        memcpy(&e0, enc + i * 2, 8);
        memcpy(&e1, enc + i * 2 + 8, 8);
        uint64_t o = (uint64_t)(hi_lut[e0 & 255] | lo_lut[(e0 >> 8) & 255])
                   | ((uint64_t)(hi_lut[(e0 >> 16) & 255] | lo_lut[(e0 >> 24) & 255]) << 8)
                   | ((uint64_t)(hi_lut[(e0 >> 32) & 255] | lo_lut[(e0 >> 40) & 255]) << 16)
                   | ((uint64_t)(hi_lut[(e0 >> 48) & 255] | lo_lut[(e0 >> 56) & 255]) << 24)
                   | ((uint64_t)(hi_lut[e1 & 255] | lo_lut[(e1 >> 8) & 255]) << 32)
                   | ((uint64_t)(hi_lut[(e1 >> 16) & 255] | lo_lut[(e1 >> 24) & 255]) << 40)
                   | ((uint64_t)(hi_lut[(e1 >> 32) & 255] | lo_lut[(e1 >> 40) & 255]) << 48)
                   | ((uint64_t)(hi_lut[(e1 >> 48) & 255] | lo_lut[(e1 >> 56) & 255]) << 56);
        memcpy(dec + i, &o, 8);
    }
}

int main(void) {
    static const uint8_t alpha_lo[16] = "0123456789abcdef";
    static const uint8_t alpha_hi[16] = "0123456789ABCDEF";
    uint8_t in[256], enc[512], dec[256];
    for (int i = 0; i < 256; i++) in[i] = (uint8_t)i;

    /* 1. Non-multiple-of-16 length (51 bytes) round-trip (lowercase & uppercase). */
    hex_enc_alpha(in, alpha_lo, enc, 51);
    hex_dec_idiom(enc, dec, 51);
    for (int i = 0; i < 51; i++) {
        if (dec[i] != in[i]) return 1;
    }
    hex_enc_alpha(in, alpha_hi, enc, 51);
    hex_dec_idiom(enc, dec, 51);
    for (int i = 0; i < 51; i++) {
        if (dec[i] != in[i]) return 2;
    }

    /* 2. Exhaustive 256-byte input (valid & invalid hex chars) through hex_dec_idiom. */
    uint8_t all_bytes[512];
    for (int i = 0; i < 256; i++) {
        all_bytes[i * 2] = (uint8_t)i;
        all_bytes[i * 2 + 1] = (uint8_t)(255 - i);
    }
    hex_dec_idiom(all_bytes, dec, 256);
    for (int i = 0; i < 256; i++) {
        uint8_t want = (uint8_t)((hex_val_c((uint8_t)i) << 4) | hex_val_c((uint8_t)(255 - i)));
        if (dec[i] != want) return 3;
    }

    /* 3. LUT encode/decode (subkinds 3 & 4), standard + non-standard bailout check. */
    uint16_t enc_lut[256];
    uint8_t hi_lut[256], lo_lut[256];
    for (int i = 0; i < 256; i++) {
        enc_lut[i] = (uint16_t)((uint16_t)alpha_lo[i >> 4] | ((uint16_t)alpha_lo[i & 15] << 8));
        uint8_t v = hex_val_c((uint8_t)i);
        hi_lut[i] = (uint8_t)(v << 4);
        lo_lut[i] = v;
    }
    hex_enc_lut(in, enc_lut, enc, 248); /* 15*16 + 8 tail */
    hex_dec_lut(enc, hi_lut, lo_lut, dec, 248);
    for (int i = 0; i < 248; i++) {
        if (dec[i] != in[i]) return 4;
    }
    /* Corrupt one LUT entry to ensure verify bailout falls back cleanly to scalar. */
    lo_lut['z'] = 7;
    uint8_t zbuf[64];
    memset(zbuf, 'z', 64);
    hex_dec_lut(zbuf, hi_lut, lo_lut, dec, 32);
    for (int i = 0; i < 32; i++) {
        if (dec[i] != 7) return 5;
    }

    /* 4. Overlapping in-place decode alias check (dec == enc). */
    hex_enc_alpha(in, alpha_lo, enc, 48);
    hex_dec_idiom(enc, enc, 48);
    for (int i = 0; i < 48; i++) {
        if (enc[i] != in[i]) return 6;
    }

    /* 5. 32-bit zero-extended SIB indexing across u8/u32/u64 stack arrays. */
    uint32_t idx_src[32];
    uint32_t arr32[32];
    uint64_t arr64[32];
    uint8_t arr8[32];
    for (uint32_t i = 0; i < 32; i++) {
        idx_src[i] = (i * 11u + 5u) & 31u;
        arr32[i] = i * 3u + 1u;
        arr64[i] = (uint64_t)i * 1000003ULL;
        arr8[i] = (uint8_t)(i ^ 0x5Au);
    }
    uint64_t acc = 0;
    for (uint32_t i = 0; i < 32; i++) {
        uint32_t v = idx_src[i];
        uint32_t a = arr32[v];
        arr32[v] = a + 7u;
        uint32_t v2 = (v + 3u) & 31u;
        acc += arr64[v2] + (uint64_t)arr8[v] + (uint64_t)arr32[v];
    }
    if (acc != 496005776ULL) return 7;
    return 0;
}

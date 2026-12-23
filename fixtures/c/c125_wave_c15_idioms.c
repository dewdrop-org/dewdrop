/* Wave C15 regression test:
 * 1. Reassociated hex_encode (subkind 2: enc[2*i] / enc[2*i+1])
 * 2. 32x32->64 limb MAC carry (NEON & AVX2 fast path + ai>=2^32 & tail & alias bailouts)
 * 3. Conway's Life byte row kernel (NEON 16B & AVX2 32B + >=32 overflow bailout + alias bailout)
 */
#include <stdint.h>

static void hex_encode_raw(const uint8_t *in, uint8_t *out, uint32_t n) {
    static const char HEX[16] = "0123456789abcdef";
    for (uint32_t i = 0; i < n; i++) {
        uint8_t b = in[i];
        out[i * 2] = (uint8_t)HEX[b >> 4];
        out[i * 2 + 1] = (uint8_t)HEX[b & 0x0Fu];
    }
}

static uint64_t mac_carry_row(uint64_t ai, const uint32_t *b, uint64_t *acc, uint32_t n) {
    uint64_t hi = 0;
    for (uint32_t j = 0; j < n; j++) {
        uint64_t prod = ai * (uint64_t)b[j];
        acc[j] = acc[j] + (prod & 0xFFFFFFFFULL) + hi;
        hi = prod >> 32;
    }
    return hi;
}

static void life_step_rows(const uint8_t *cur, uint8_t *nxt, uint32_t w, uint32_t h) {
    for (uint32_t y = 0; y < h; y++) {
        uint32_t ym = (y == 0 ? h - 1 : y - 1) * w;
        uint32_t yc = y * w;
        uint32_t yp = (y + 1 == h ? 0 : y + 1) * w;
        for (uint32_t x = 0; x < w; x++) {
            uint32_t xm = (x == 0) ? w - 1 : x - 1;
            uint32_t xp = (x + 1 == w) ? 0 : x + 1;
            uint32_t nbr = (uint32_t)cur[ym + xm] + (uint32_t)cur[ym + x] + (uint32_t)cur[ym + xp]
                         + (uint32_t)cur[yc + xm]                         + (uint32_t)cur[yc + xp]
                         + (uint32_t)cur[yp + xm] + (uint32_t)cur[yp + x] + (uint32_t)cur[yp + xp];
            uint8_t alive = cur[yc + x];
            nxt[yc + x] = (uint8_t)((nbr == 3 || (nbr == 2 && alive != 0)) ? 1 : 0);
        }
    }
}

static void life_step_ref(const uint8_t *cur, uint8_t *nxt, uint32_t w, uint32_t h) {
    volatile uint32_t zero = 0;
    for (uint32_t y = 0; y < h; y++) {
        uint32_t ym = (y == 0 ? h - 1 : y - 1) * w;
        uint32_t yc = y * w;
        uint32_t yp = (y + 1 == h ? 0 : y + 1) * w;
        for (uint32_t x = 0; x < w; x++) {
            uint32_t xm = (x == 0) ? w - 1 : x - 1;
            uint32_t xp = (x + 1 == w) ? 0 : x + 1;
            uint32_t nbr = zero
                         + (uint32_t)cur[ym + xm] + (uint32_t)cur[ym + x] + (uint32_t)cur[ym + xp]
                         + (uint32_t)cur[yc + xm]                         + (uint32_t)cur[yc + xp]
                         + (uint32_t)cur[yp + xm] + (uint32_t)cur[yp + x] + (uint32_t)cur[yp + xp];
            uint8_t alive = cur[yc + x];
            nxt[yc + x] = (uint8_t)((nbr == 3 || (nbr == 2 && alive != 0)) ? 1 : 0);
        }
    }
}

int main(void) {
    /* 1. hex_encode_raw */
    uint8_t raw[73];
    uint8_t hex[146];
    for (uint32_t i = 0; i < 73; i++) raw[i] = (uint8_t)(i * 37u + 13u);
    hex_encode_raw(raw, hex, 73);
    static const char HEX[16] = "0123456789abcdef";
    for (uint32_t i = 0; i < 73; i++) {
        if (hex[i * 2] != (uint8_t)HEX[raw[i] >> 4]) return 1;
        if (hex[i * 2 + 1] != (uint8_t)HEX[raw[i] & 0x0Fu]) return 2;
    }

    /* 2. mac_carry_row: fast path (n=19, ai < 2^32) + bailout (ai >= 2^32) */
    uint32_t b[19];
    uint64_t acc[19];
    uint64_t ref[19];
    for (uint32_t i = 0; i < 19; i++) {
        b[i] = 0x80000001u + i * 0x01020304u;
        acc[i] = 0x100000000ULL + (uint64_t)i * 77ULL;
        ref[i] = acc[i];
    }
    uint64_t ai1 = 0xFEDCBA98ULL;
    uint64_t hi1 = mac_carry_row(ai1, b, acc, 19);
    uint64_t rhi1 = 0;
    for (uint32_t j = 0; j < 19; j++) {
        uint64_t p = ai1 * (uint64_t)b[j];
        ref[j] = ref[j] + (p & 0xFFFFFFFFULL) + rhi1;
        rhi1 = p >> 32;
    }
    if (hi1 != rhi1) return 3;
    for (uint32_t j = 0; j < 19; j++) {
        if (acc[j] != ref[j]) return 4;
    }
    /* ai >= 2^32 bailout */
    uint64_t ai2 = 0x0000000200000003ULL;
    uint64_t hi2 = mac_carry_row(ai2, b, acc, 19);
    uint64_t rhi2 = 0;
    for (uint32_t j = 0; j < 19; j++) {
        uint64_t p = ai2 * (uint64_t)b[j];
        ref[j] = ref[j] + (p & 0xFFFFFFFFULL) + rhi2;
        rhi2 = p >> 32;
    }
    if (hi2 != rhi2) return 5;
    for (uint32_t j = 0; j < 19; j++) {
        if (acc[j] != ref[j]) return 6;
    }

    /* 3. life_step_rows: non-multiple-of-16/32 width (w=70, h=6) + >=32 overflow cell */
    uint8_t cur[420];
    uint8_t nxt[420];
    uint8_t ref_nxt[420];
    for (uint32_t i = 0; i < 420; i++) {
        cur[i] = (uint8_t)(((i * 1103515245u + 12345u) >> 16) & 1u);
    }
    life_step_rows(cur, nxt, 70, 6);
    life_step_ref(cur, ref_nxt, 70, 6);
    for (uint32_t i = 0; i < 420; i++) {
        if (nxt[i] != ref_nxt[i]) return 7;
    }
    /* Overflow bailout mid-row (values >= 32 that sum to 259 == 3 mod 256 if wrapped!) */
    cur[2 * 70 + 25] = 200;
    cur[2 * 70 + 26] = 59;
    life_step_rows(cur, nxt, 70, 6);
    life_step_ref(cur, ref_nxt, 70, 6);
    for (uint32_t i = 0; i < 420; i++) {
        if (nxt[i] != ref_nxt[i]) return 8;
    }
    return 0;
}

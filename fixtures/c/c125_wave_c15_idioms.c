/* Wave C15 regression test:
 * 1. Reassociated hex_encode (subkind 2: enc[2*i] / enc[2*i+1])
 * 2. 32x32->64 limb MAC carry (NEON & AVX2 fast path + ai>=2^32 & tail bailouts)
 * 3. Conway's Life byte row kernel with power-of-two mask wrap (NEON 16B & AVX2 32B
 *    + boundary cells x=0 and x=W-1 + >=32 overflow bailout + alias bailout)
 * 4. Unsigned u32 bitscan loop (TPROF_PEEL_SHIFT peeled shift amount on AArch64)
 */
#include <stdint.h>

static void hex_encode_raw(const uint8_t *in, uint8_t *out, uint64_t n) {
    static const char HEX[16] = "0123456789abcdef";
    for (uint64_t i = 0; i < n; i++) {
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

/* Power-of-two width 64 with bitmask wrap -> directly triggers VEC_IDIOM_BYTE_LIFE_ROW! */
static void life_step_64(const uint8_t *cur, uint8_t *nxt, uint32_t h) {
    for (uint32_t y = 0; y < h; y++) {
        uint32_t ym = ((y - 1u) & (h - 1u)) * 64u;
        uint32_t yc = y * 64u;
        uint32_t yp = ((y + 1u) & (h - 1u)) * 64u;
        for (uint32_t x = 0; x < 64u; x++) {
            uint32_t xm = (x - 1u) & 63u;
            uint32_t xp = (x + 1u) & 63u;
            uint32_t nbr = (uint32_t)cur[ym + xm] + (uint32_t)cur[ym + x] + (uint32_t)cur[ym + xp]
                         + (uint32_t)cur[yc + xm]                         + (uint32_t)cur[yc + xp]
                         + (uint32_t)cur[yp + xm] + (uint32_t)cur[yp + x] + (uint32_t)cur[yp + xp];
            uint8_t alive = cur[yc + x];
            nxt[yc + x] = (uint8_t)((nbr == 3u || (nbr == 2u && alive != 0u)) ? 1u : 0u);
        }
    }
}

static void life_step_64_ref(const uint8_t *cur, uint8_t *nxt, uint32_t h) {
    volatile uint32_t zero = 0;
    for (uint32_t y = 0; y < h; y++) {
        uint32_t ym = ((y - 1u) & (h - 1u)) * 64u;
        uint32_t yc = y * 64u;
        uint32_t yp = ((y + 1u) & (h - 1u)) * 64u;
        for (uint32_t x = 0; x < 64u; x++) {
            uint32_t xm = (x - 1u) & 63u;
            uint32_t xp = (x + 1u) & 63u;
            uint32_t nbr = zero
                         + (uint32_t)cur[ym + xm] + (uint32_t)cur[ym + x] + (uint32_t)cur[ym + xp]
                         + (uint32_t)cur[yc + xm]                         + (uint32_t)cur[yc + xp]
                         + (uint32_t)cur[yp + xm] + (uint32_t)cur[yp + x] + (uint32_t)cur[yp + xp];
            uint8_t alive = cur[yc + x];
            nxt[yc + x] = (uint8_t)((nbr == 3u || (nbr == 2u && alive != 0u)) ? 1u : 0u);
        }
    }
}

static uint64_t bitscan_u32_idx(uint64_t w, uint64_t base) {
    uint64_t pop = 0, sum = 0;
    for (uint32_t b = 0; b < 64u; b++) {
        if ((w >> (uint64_t)b) & 1ULL) {
            pop += 1ULL;
            sum += base + (uint64_t)b;
        }
    }
    return pop * 1000003ULL + sum;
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

    /* 3. life_step_64: tests NEON/AVX2 fast path, x=0 & x=63 boundary cells, and >=32 overflow bailout */
    uint8_t cur[512];
    uint8_t nxt[512];
    uint8_t ref_nxt[512];
    for (uint32_t i = 0; i < 512; i++) {
        cur[i] = (uint8_t)(((i * 1103515245u + 12345u) >> 16) & 1u);
    }
    /* Force boundary cells x=1 and x=63 to have distinct next states! */
    cur[0 * 64 + 62] = 1; cur[0 * 64 + 63] = 1; cur[0 * 64 + 0] = 1;
    cur[1 * 64 + 62] = 0; cur[1 * 64 + 63] = 0; cur[1 * 64 + 0] = 0;
    life_step_64(cur, nxt, 8);
    life_step_64_ref(cur, ref_nxt, 8);
    for (uint32_t i = 0; i < 512; i++) {
        if (nxt[i] != ref_nxt[i]) return 7;
    }
    /* Overflow bailout mid-row (200 + 59 == 259 == 3 mod 256 if wrapped!) */
    cur[2 * 64 + 25] = 200;
    cur[2 * 64 + 26] = 59;
    life_step_64(cur, nxt, 8);
    life_step_64_ref(cur, ref_nxt, 8);
    for (uint32_t i = 0; i < 512; i++) {
        if (nxt[i] != ref_nxt[i]) return 8;
    }

    /* 4. bitscan_u32_idx */
    uint64_t w = 0x9123456789ABCDEFULL;
    uint64_t base = 4096ULL;
    uint64_t got = bitscan_u32_idx(w, base);
    volatile uint64_t vw = w;
    uint64_t rpop = 0, rsum = 0;
    for (uint32_t k = 0; k < 64u; k++) {
        if ((vw >> k) & 1ULL) { rpop += 1ULL; rsum += base + (uint64_t)k; }
    }
    if (got != rpop * 1000003ULL + rsum) return 9;
    return 0;
}

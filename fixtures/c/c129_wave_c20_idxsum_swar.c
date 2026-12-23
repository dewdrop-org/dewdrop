// Wave C20 regression test:
//   1. Affine VEC_RED_IDX_SUM (`sum += base + (i << sh)`), U32 wraparound bailout,
//      scale 0/2/3 lanes, and preservation of many live outer-loop GP variables (x9..x15).
//   2. RV64 aligned + unaligned SWAR VPK_SKIP_SCAN (VEC_CMP_EQ with VPLAN_FLAG_LIM_SUB
//      and ASCII >= 0x80 skip-scan across all 8 pointer alignments 0..7).
#include <stdint.h>
#include <stddef.h>
#include <string.h>

static uint64_t test_affine_idx_sum_u8(const uint8_t *a, uint32_t n, uint32_t base, uint64_t *keep_out) {
    uint64_t k0 = (uint64_t)base * 3ULL + 11ULL;
    uint64_t k1 = (uint64_t)base * 5ULL + 23ULL;
    uint64_t k2 = (uint64_t)base * 7ULL + 37ULL;
    uint64_t k3 = (uint64_t)base * 11ULL + 53ULL;
    uint64_t k4 = (uint64_t)base * 13ULL + 71ULL;
    uint64_t k5 = (uint64_t)base * 17ULL + 89ULL;
    uint64_t k6 = (uint64_t)base * 19ULL + 101ULL;
    uint64_t sum = 0;
    for (uint32_t round = 0; round < 2; round++) {
        uint32_t b = base + round * 4u;
        for (uint32_t i = 0; i < n; i++) {
            if (a[i] == 0) sum += (uint64_t)(b + (i << 1));
        }
        k0 ^= sum; k1 += k0; k2 ^= k1; k3 += k2; k4 ^= k3; k5 += k4; k6 ^= k5;
    }
    *keep_out = k0 ^ k1 ^ k2 ^ k3 ^ k4 ^ k5 ^ k6;
    return sum;
}

static uint64_t test_affine_idx_sum_u32(const uint32_t *a, uint32_t n, uint32_t base) {
    uint64_t sum = 0;
    for (uint32_t i = 0; i < n; i++) {
        if (a[i] == 7u) sum += (uint64_t)(base + (i << 2));
    }
    return sum;
}

static uint64_t test_affine_idx_sum_u64(const uint64_t *a, uint32_t n, uint64_t base) {
    uint64_t sum = 0;
    for (uint32_t i = 0; i < n; i++) {
        if (a[i] == 42ULL) sum += base + (uint64_t)i;
    }
    return sum;
}

static uint64_t test_swar_search(const uint8_t *hay, size_t n, const uint8_t *pat, size_t m) {
    uint64_t hits = 0;
    for (size_t i = 0; i + m <= n; i++) {
        if (hay[i] == pat[0] && memcmp(hay + i, pat, m) == 0) {
            hits += (uint64_t)i + 1ULL;
        }
    }
    return hits;
}

static uint32_t test_swar_ascii(const uint8_t *s, uint32_t n) {
    uint32_t count = 0;
    uint32_t i = 0;
    while (i < n) {
        if (s[i] < 128u) {
            count++;
            i++;
        } else {
            count += 10u;
            i += 2u;
        }
    }
    return count;
}

int main(void) {
    uint8_t u8buf[73];
    for (uint32_t i = 0; i < 73u; i++) u8buf[i] = (uint8_t)((i * 3u + 1u) % 5u);

    // 1. Normal affine U8 idx sum + live outer-loop variables.
    uint64_t keep = 0;
    uint64_t got = test_affine_idx_sum_u8(u8buf, 73u, 1001u, &keep);
    uint64_t exp = 0;
    uint64_t ek0 = 1001ULL * 3ULL + 11ULL, ek1 = 1001ULL * 5ULL + 23ULL;
    uint64_t ek2 = 1001ULL * 7ULL + 37ULL, ek3 = 1001ULL * 11ULL + 53ULL;
    uint64_t ek4 = 1001ULL * 13ULL + 71ULL, ek5 = 1001ULL * 17ULL + 89ULL;
    uint64_t ek6 = 1001ULL * 19ULL + 101ULL;
    for (uint32_t r = 0; r < 2; r++) {
        uint32_t b = 1001u + r * 4u;
        for (uint32_t i = 0; i < 73u; i++) {
            if (u8buf[i] == 0) exp += (uint64_t)(uint32_t)(b + (i << 1));
        }
        ek0 ^= exp; ek1 += ek0; ek2 ^= ek1; ek3 += ek2; ek4 ^= ek3; ek5 += ek4; ek6 ^= ek5;
    }
    if (got != exp) return 1;
    if (keep != (ek0 ^ ek1 ^ ek2 ^ ek3 ^ ek4 ^ ek5 ^ ek6)) return 2;

    // 2. U32 wraparound edge case: `base + (i << 1)` overflows 32-bit, must bail to scalar.
    uint64_t keep_ov = 0;
    uint32_t ov_base = 0xFFFFFFE0u;
    uint64_t got_ov = test_affine_idx_sum_u8(u8buf, 73u, ov_base, &keep_ov);
    uint64_t exp_ov = 0;
    for (uint32_t r = 0; r < 2; r++) {
        uint32_t b = ov_base + r * 4u;
        for (uint32_t i = 0; i < 73u; i++) {
            if (u8buf[i] == 0) exp_ov += (uint64_t)(uint32_t)(b + (i << 1));
        }
    }
    if (got_ov != exp_ov) return 3;

    // 3. Scale 2 (U32) and Scale 3 (U64) affine idx sum.
    uint32_t u32buf[41];
    uint64_t u64buf[29];
    uint64_t exp32 = 0, exp64 = 0;
    for (uint32_t i = 0; i < 41u; i++) {
        u32buf[i] = (i % 3u == 1u) ? 7u : i;
        if (u32buf[i] == 7u) exp32 += (uint64_t)(500u + (i << 2));
    }
    for (uint32_t i = 0; i < 29u; i++) {
        u64buf[i] = (i % 4u == 2u) ? 42ULL : (uint64_t)i;
        if (u64buf[i] == 42ULL) exp64 += 9000ULL + (uint64_t)i;
    }
    if (test_affine_idx_sum_u32(u32buf, 41u, 500u) != exp32) return 4;
    if (test_affine_idx_sum_u64(u64buf, 29u, 9000ULL) != exp64) return 5;

    // 4. SWAR VPK_SKIP_SCAN across all 8 start alignments (0..7).
    uint8_t text[160];
    for (size_t i = 0; i < 160; i++) text[i] = (uint8_t)('a' + (i % 13));
    text[17] = 'X'; text[18] = 'Y'; text[19] = 'Z';
    text[71] = 'X'; text[72] = 'Y'; text[73] = 'Z';
    text[152] = 'X'; text[153] = 'Y'; text[154] = 'Z';
    const uint8_t pat[3] = {'X', 'Y', 'Z'};
    for (size_t off = 0; off < 8; off++) {
        size_t len = 160 - off;
        uint64_t got_s = test_swar_search(text + off, len, pat, 3);
        uint64_t exp_s = (17 - off + 1) + (71 - off + 1) + (152 - off + 1);
        if (got_s != exp_s) return (int)(10 + off);
    }

    // 5. SWAR ASCII skip-scan across all 8 start alignments (0..7).
    uint8_t utf[96];
    for (uint32_t i = 0; i < 96u; i++) utf[i] = (uint8_t)('a' + (i % 20u));
    utf[25] = 0xC3u; utf[26] = 0xA9u;
    utf[68] = 0xC3u; utf[69] = 0xA9u;
    for (uint32_t off = 0; off < 8u; off++) {
        uint32_t len = 96u - off;
        uint32_t got_a = test_swar_ascii(utf + off, len);
        uint32_t exp_a = (len - 4u) + 20u;
        if (got_a != exp_a) return (int)(20 + off);
    }
    return 0;
}

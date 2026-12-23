#include <stdint.h>
#include <string.h>

// Wave C29 regression test: live values held in volatile GP registers across
// inline OP_MEM_BULK (memset, memcpy, memmove) must be preserved on x86-64,
// AArch64, RV64, and Wasm32.

__attribute__((noinline))
static uint64_t bulk_live_regs(
    uint8_t *dst, const uint8_t *src, uint32_t n,
    uint64_t a, uint64_t b, uint64_t c, uint64_t d, uint64_t e, uint64_t f
) {
    uint64_t k0 = a * 3ULL + b;
    uint64_t k1 = c * 5ULL ^ d;
    uint64_t k2 = e * 7ULL + f;
    uint64_t k3 = k0 ^ k1;
    uint64_t k4 = k1 + k2;
    uint64_t k5 = k2 ^ k0;
    uint64_t k6 = k3 + k4 + k5;
    uint64_t k7 = (k6 << 3) ^ (k0 >> 1);
    uint64_t k8 = k7 + c + d;
    uint64_t k9 = k8 ^ (e + f);
    uint64_t k10 = k9 + a + b;
    uint64_t k11 = k10 ^ (k3 * 11ULL);

    memset(dst, 0x5A, n);
    uint64_t s1 = 0;
    for (uint32_t i = 0; i < n; i++) s1 += dst[i];

    memcpy(dst, src, n);
    uint64_t s2 = 0;
    for (uint32_t i = 0; i < n; i++) s2 += dst[i] * (i + 1U);

    memmove(dst + 4, dst, n - 4);
    uint64_t s3 = 0;
    for (uint32_t i = 0; i < n; i++) s3 += dst[i] ^ (uint64_t)i;

    return s1 + s2 + s3 + k0 + k1 + k2 + k3 + k4 + k5 + k6 + k7 + k8 + k9 + k10 + k11;
}

int main(void) {
    uint8_t src[80], dst[80];
    for (uint32_t i = 0; i < 80; i++) src[i] = (uint8_t)((i * 17U + 3U) & 0xFFU);
    uint64_t r = bulk_live_regs(dst, src, 72, 11, 22, 33, 44, 55, 66);
    // Recompute expected value without bulk ops in between:
    uint64_t a = 11, b = 22, c = 33, d = 44, e = 55, f = 66;
    uint64_t k0 = a * 3ULL + b;
    uint64_t k1 = c * 5ULL ^ d;
    uint64_t k2 = e * 7ULL + f;
    uint64_t k3 = k0 ^ k1;
    uint64_t k4 = k1 + k2;
    uint64_t k5 = k2 ^ k0;
    uint64_t k6 = k3 + k4 + k5;
    uint64_t k7 = (k6 << 3) ^ (k0 >> 1);
    uint64_t k8 = k7 + c + d;
    uint64_t k9 = k8 ^ (e + f);
    uint64_t k10 = k9 + a + b;
    uint64_t k11 = k10 ^ (k3 * 11ULL);
    uint64_t s1 = 72ULL * 0x5AULL;
    uint64_t s2 = 0;
    for (uint32_t i = 0; i < 72; i++) s2 += src[i] * (i + 1U);
    uint8_t ref[80];
    for (uint32_t i = 0; i < 72; i++) ref[i] = src[i];
    for (int i = 67; i >= 0; i--) ref[i + 4] = ref[i];
    uint64_t s3 = 0;
    for (uint32_t i = 0; i < 72; i++) s3 += ref[i] ^ (uint64_t)i;
    uint64_t want = s1 + s2 + s3 + k0 + k1 + k2 + k3 + k4 + k5 + k6 + k7 + k8 + k9 + k10 + k11;
    if (r != want) return 1;
    return 0;
}

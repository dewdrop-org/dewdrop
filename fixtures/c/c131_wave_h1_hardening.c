// Wave H1 hardening regression test:
// 1. Signed int8_t LE load fusion must NOT fuse as unsigned uint8_t bytes.
// 2. Narrow store-to-load forwarding must NOT leak upper bits from a wider value.
// 3. Signed vs unsigned narrow load CSE must keep sign-extension distinct.
// 4. RV64/all-ISA NaN -> 0 saturation for (int64_t)nan and (uint64_t)nan.
// 5. Unaligned char buffer memcpy / memset must work safely without alignment faults.
// 6. Loop-invariant guarded pointer load must NOT hoist above a null check.

#include <stdint.h>
#include <string.h>

static uint32_t load_signed_bytes_le(const int8_t *p) {
    // Signed bytes with negative values sign-extend before shift/OR:
    // MUST NOT be fused into an unsigned 4-byte LE load!
    uint32_t a = (uint32_t)(int32_t)p[0];
    uint32_t b = ((uint32_t)(int32_t)p[1]) << 8;
    uint32_t c = ((uint32_t)(int32_t)p[2]) << 16;
    uint32_t d = ((uint32_t)(int32_t)p[3]) << 24;
    return a | b | c | d;
}

static int32_t narrow_store_load_trunc(uint32_t big) {
    uint8_t slot[4];
    slot[0] = (uint8_t)big;
    // Must read back only low 8 bits (0x34), never 0x1234.
    uint32_t u = (uint32_t)slot[0];
    int32_t s = (int32_t)(*(int8_t *)&slot[0]);
    return (int32_t)u * 1000 + s;
}

static int32_t signed_unsigned_load_cse(const uint8_t *p) {
    uint32_t u = (uint32_t)p[0];
    int32_t s = (int32_t)(*(const int8_t *)p);
    return (int32_t)u - s;
}

static int64_t trunc_nan_s(double x) {
    return (int64_t)x;
}

static uint64_t trunc_nan_u(double x) {
    return (uint64_t)x;
}

static uint32_t unaligned_char_memcpy(uint32_t seed) {
    char raw[32];
    for (int i = 0; i < 32; i++) raw[i] = (char)((seed + (uint32_t)i * 7u) & 0xFFu);
    char dst[24];
    memset(dst, 0, sizeof(dst));
    memcpy(dst + 1, raw + 3, 16);
    uint32_t acc = 0;
    for (int i = 0; i < 16; i++) acc = acc * 31u + (uint32_t)(uint8_t)dst[i + 1];
    return acc;
}

static int32_t guarded_ptr_load_loop(const int32_t *p, int n) {
    int32_t acc = 0;
    for (int i = 0; i < n; i++) {
        if (p != (const int32_t *)0) {
            acc += *p + i;
        }
    }
    return acc;
}

int main(void) {
    // 1. Signed LE load fusion regression: p[0] = -1 -> 0xFFFFFFFFu, so OR is 0xFFFFFFFFu.
    int8_t sb[4] = { -1, 2, 3, 4 };
    if (load_signed_bytes_le(sb) != 0xFFFFFFFFu) return 1;

    // Also test p[1] = -2 -> (0xFFFFFFFE << 8) = 0xFFFFFE00 | 1 = 0xFFFFFE01.
    int8_t sb2[4] = { 1, -2, 3, 4 };
    if (load_signed_bytes_le(sb2) != 0xFFFFFE01u) return 2;

    // 2. Narrow store-to-load truncation: 0x12F4 -> low byte 0xF4 (244u, -12s).
    if (narrow_store_load_trunc(0x12F4u) != (244 * 1000 - 12)) return 3;

    // 3. Signed vs unsigned narrow load CSE: 0x80 -> 128u - (-128s) == 256.
    uint8_t b80 = 0x80u;
    if (signed_unsigned_load_cse(&b80) != 256) return 4;

    // 4. NaN -> 0 saturation for int64_t and uint64_t (RV64 fcvt.l.d / fcvt.lu.d bug).
    volatile double z = 0.0;
    double nan_v = z / z;
    if (trunc_nan_s(nan_v) != 0) return 5;
    if (trunc_nan_u(nan_v) != 0u) return 6;
    if (trunc_nan_s(-42.75) != -42) return 7;
    if (trunc_nan_u(123456.9) != 123456u) return 8;

    // 5. Unaligned char memcpy / memset.
    uint32_t expected = 0;
    for (int i = 0; i < 16; i++) {
        expected = expected * 31u + ((5u + (uint32_t)(i + 3) * 7u) & 0xFFu);
    }
    if (unaligned_char_memcpy(5u) != expected) return 9;

    // 6. Guarded NULL pointer load inside loop must not fault when p == NULL.
    if (guarded_ptr_load_loop((const int32_t *)0, 10) != 0) return 10;
    int32_t val = 7;
    if (guarded_ptr_load_loop(&val, 4) != (7 * 4 + 0 + 1 + 2 + 3)) return 11;

    return 0;
}

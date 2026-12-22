// Wave C8 regression & soundness test:
// 1. C99 `restrict` pointer hoisting/forwarding/vectorization
// 2. C99 §6.5 ¶7 TBAA: distinct scalar classes disjoint; char/uchar, signed/unsigned pairs,
//    and union (direct + anonymous nested union) MUST alias
// 3. Zero-trip loop with NULL pointer must never speculatively dereference
// 4. Inlined `restrict` helper must not leak restrict across caller stores
#include <stdint.h>
#include <stdio.h>

typedef struct {
    double scale;
    uint32_t bias;
    uint32_t count;
} Cfg;

static void scale_restrict(const uint32_t *restrict src, uint32_t *restrict dst, const Cfg *cfg) {
    for (uint32_t i = 0; i < cfg->count; i++) {
        dst[i] = src[i] * 3u + cfg->bias;
    }
}

static uint64_t tbaa_mixed_types(const uint32_t *inp, uint64_t *out, const double *dcfg, uint32_t n) {
    uint64_t acc = 0;
    for (uint32_t i = 0; i < n; i++) {
        uint64_t s = (uint64_t)(*dcfg);
        uint32_t v = inp[i];
        acc += (uint64_t)v * s;
        out[i] = acc;
    }
    return acc;
}

static uint32_t char_must_alias(uint32_t *p, unsigned char *b) {
    *p = 0x11223344u;
    b[0] = 0x77u;
    return *p;
}

static uint32_t signed_unsigned_must_alias(int32_t *sp, uint32_t *up) {
    *sp = 10;
    *up = 25u;
    return (uint32_t)(*sp);
}

typedef union {
    double d;
    uint64_t u;
} F64Bits;

typedef struct {
    uint32_t tag;
    union {
        uint32_t u32;
        float f32;
    };
} AnonUnionBox;

static uint64_t union_pun(double x) {
    F64Bits b;
    b.d = x;
    return b.u;
}

static uint32_t anon_union_pun(float x) {
    AnonUnionBox box;
    box.tag = 1u;
    box.f32 = x;
    return box.u32;
}

static void same_type_no_restrict(uint32_t *a, uint32_t *b, uint32_t n) {
    for (uint32_t i = 0; i < n; i++) {
        a[i] = b[i] + 1u;
    }
}

static uint32_t zero_trip_null(const uint32_t *p, uint32_t n) {
    uint32_t s = 0;
    for (uint32_t i = 0; i < n; i++) {
        s += *p + i;
    }
    return s;
}

static void inl_add_restrict(uint32_t *restrict dst, const uint32_t *restrict src) {
    dst[0] = src[0] + 5u;
}

static uint32_t caller_aliasing_after_inline(uint32_t *p, uint32_t *q) {
    *p = 10u;
    *q = 20u;
    if (p != q) {
        inl_add_restrict(p, q);
    }
    return *p + *q;
}

// Wave C8.1 regression: local loop indices & scalar accumulators with TBAA/restrict bits
// must still promote via mem2reg and never corrupt OP_MEM_STORE word 4 (> 511).
static double restrict_f64_saxpy(double *restrict out, const double *restrict a, const double *restrict b, int n) {
    double acc = 0.0;
    for (int i = 0; i < n; i++) {
        double v = a[i] * 2.0 + b[i];
        out[i] = v;
        acc += v;
    }
    return acc;
}

int main(void) {
    uint32_t src[8] = {1, 2, 3, 4, 5, 6, 7, 8};
    uint32_t dst[8] = {0};
    Cfg cfg = { 2.0, 7u, 8u };
    scale_restrict(src, dst, &cfg);
    if (dst[0] != 10u || dst[7] != 31u) return 1;

    uint64_t out[8] = {0};
    double dscale = 3.0;
    uint64_t acc = tbaa_mixed_types(src, out, &dscale, 8u);
    if (acc != 108u || out[7] != 108u) return 2;

    uint32_t x = 0;
    uint32_t aliased = char_must_alias(&x, (unsigned char *)&x);
    if ((aliased & 0xFFu) != 0x77u) return 3;

    int32_t su = 0;
    if (signed_unsigned_must_alias(&su, (uint32_t *)&su) != 25u) return 4;

    if (union_pun(1.0) != 0x3FF0000000000000ULL) return 5;
    if (anon_union_pun(1.0f) != 0x3F800000u) return 6;

    uint32_t ov[4] = {10, 20, 30, 40};
    same_type_no_restrict(ov, ov, 4u);
    if (ov[0] != 11u || ov[3] != 41u) return 7;

    if (zero_trip_null((const uint32_t *)0, 0u) != 0u) return 8;

    uint32_t same = 0;
    if (caller_aliasing_after_inline(&same, &same) != 40u) return 9;

    double fa[8] = {1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0};
    double fb[8] = {0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5};
    double fo[8] = {0};
    double fs = restrict_f64_saxpy(fo, fa, fb, 8);
    if ((int)(fs + 0.001) != 76 || (int)(fo[7] * 2.0 + 0.001) != 33) return 10;

    printf("PASS %u\n", dst[7] + (uint32_t)acc);
    return 0;
}

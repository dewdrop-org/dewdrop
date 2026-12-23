// Wave C13 regression test:
// 1. Hardware OP_I64_TRUNC_SAT_F64_S / OP_I64_TRUNC_SAT_F64_U across all 4 ISAs
//    (signed int32/int64, narrow unsigned u8/u16/u32, and large unsigned u64 >= 2^63).
// 2. Auto-vectorized U8 rounding average `((a + b + 1) >> 1)` -> OP_VEC_UAVG
//    (AVX2 vpavgb / NEON urhadd / Wasm32 i8x16.avgr_u).
#include <stdint.h>
#include <stdio.h>

static volatile double g_sink_d = 0.0;

static __attribute__((noinline)) int32_t cvt_i32(double x) { return (int32_t)x; }
static __attribute__((noinline)) int64_t cvt_i64(double x) { return (int64_t)x; }
static __attribute__((noinline)) uint32_t cvt_u32(double x) { return (uint32_t)x; }
static __attribute__((noinline)) uint64_t cvt_u64(double x) { return (uint64_t)x; }
static __attribute__((noinline)) uint8_t cvt_u8(double x) { return (uint8_t)x; }

static __attribute__((noinline)) void uavg_blur(
    const uint8_t *restrict prev,
    const uint8_t *restrict cur,
    const uint8_t *restrict next,
    uint8_t *restrict out,
    int n
) {
    for (int i = 0; i < n; i++) {
        int a = ((int)prev[i] + (int)next[i] + 1) >> 1;
        out[i] = (uint8_t)((a + (int)cur[i] + 1) >> 1);
    }
}

static __attribute__((noinline)) void vec_f64_to_i32(const double *restrict src, int32_t *restrict dst, int n) {
    for (int i = 0; i < n; i++) {
        dst[i] = (int32_t)(src[i] + 0.5);
    }
}

int main(void) {
    if (cvt_i32(42.9) != 42) return 1;
    if (cvt_i32(-42.9) != -42) return 2;
    if (cvt_i32(0.0) != 0) return 3;
    if (cvt_i64(1234567890123.75) != 1234567890123LL) return 4;
    if (cvt_i64(-1234567890123.75) != -1234567890123LL) return 5;
    if (cvt_u32(3000000000.9) != 3000000000U) return 6;
    if (cvt_u8(255.9) != 255) return 7;
    if (cvt_u64(0.9) != 0ULL) return 8;
    if (cvt_u64(9007199254740991.0) != 9007199254740991ULL) return 9;
    // >= 2^63 unsigned 64-bit cases (exercises x86_cvt_f64_to_i64_u high path)
    if (cvt_u64(9223372036854775808.0) != 9223372036854775808ULL) return 10;
    if (cvt_u64(13835058055282163712.0) != 13835058055282163712ULL) return 11;

    uint8_t prev[131], cur[131], next[131], out[131];
    for (int i = 0; i < 131; i++) {
        prev[i] = (uint8_t)((i * 37 + 1) & 255);
        cur[i]  = (uint8_t)((i * 73 + 250) & 255);
        next[i] = (uint8_t)((255 - (i * 19 & 255)) & 255);
    }
    prev[0] = 0; next[0] = 0; cur[0] = 0;
    prev[1] = 0; next[1] = 1; cur[1] = 0;
    prev[2] = 255; next[2] = 255; cur[2] = 255;
    prev[3] = 254; next[3] = 255; cur[3] = 254;
    uavg_blur(prev, cur, next, out, 131);
    for (int i = 0; i < 131; i++) {
        int a = ((int)prev[i] + (int)next[i] + 1) >> 1;
        int exp = (a + (int)cur[i] + 1) >> 1;
        if ((int)out[i] != exp) return 20;
    }

    double fsrc[35];
    int32_t idst[35];
    for (int i = 0; i < 35; i++) {
        fsrc[i] = (double)(i - 17) * 3.25;
    }
    vec_f64_to_i32(fsrc, idst, 35);
    for (int i = 0; i < 35; i++) {
        g_sink_d = fsrc[i] + 0.5;
        if (idst[i] != (int32_t)g_sink_d) return 30;
    }
    puts("PASS");
    return 0;
}

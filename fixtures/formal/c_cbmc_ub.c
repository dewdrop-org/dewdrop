// Wave 4 C99 CBMC undefined-behavior verification fixture.
// Exercises all 5 C99 UB classes cleanly:
//   1. Pointer bounds & non-null (r_ok, w_ok, static const array lookup)
//   2. Unsigned & signed division / remainder (non-zero divisor, no INT32_MIN / -1)
//   3. Signed integer arithmetic overflow (+, -, *, unary -)
//   4. Unsigned & signed shift count and signed left-shift bounds
//   5. Bounded CBMC proof harness with nondet_*(), calloc/free, and __CPROVER_assert

#include <cprover.h>
#include <inttypes.h>
#include <limits.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>

// Class 1: Pointer bounds & non-null
static uint32_t safe_sum_u8(const uint8_t *buf, size_t len)
__CPROVER_requires(len <= 1000000u)
__CPROVER_requires(buf != NULL && __CPROVER_r_ok(buf, len))
__CPROVER_assigns()
__CPROVER_ensures(__CPROVER_return_value <= (uint32_t)len * 255u)
{
    uint32_t acc = 0u;
    for (size_t i = 0; i < len; i = i + 1)
    __CPROVER_loop_invariant(i <= len)
    __CPROVER_loop_invariant(acc <= (uint32_t)i * 255u)
    __CPROVER_decreases(len - i)
    {
        acc = acc + (uint32_t)buf[i];
    }
    return acc;
}

static void safe_write_pair(uint32_t *dst)
__CPROVER_requires(dst != NULL && __CPROVER_w_ok(dst, 8))
__CPROVER_assigns(__CPROVER_object_whole(dst))
{
    dst[0] = 11u;
    dst[1] = 22u;
}

static const uint32_t k_tbl[4] = { 10u, 20u, 30u, 40u };

static uint32_t safe_static_lookup(size_t idx)
__CPROVER_requires(idx < 4)
__CPROVER_assigns()
{
    return k_tbl[idx];
}

// Class 2: Division & remainder
static uint32_t safe_udiv_rem(uint32_t a, uint32_t b)
__CPROVER_requires(b > 0u)
__CPROVER_assigns()
{
    return (a / b) + (a % b);
}

static int32_t safe_sdiv(int32_t a, int32_t b)
__CPROVER_requires(a > -2147483647 && b != 0)
__CPROVER_assigns()
{
    return a / b;
}

// Class 3: Signed integer arithmetic overflow (+, -, *, unary -)
static int32_t safe_sarith(int32_t a, int32_t b)
__CPROVER_requires(a >= -10000 && a <= 10000)
__CPROVER_requires(b >= -10000 && b <= 10000)
__CPROVER_assigns()
{
    return (a + b) + (a - b) + (a * b) + (-a);
}

// Class 4: Shift count & signed left-shift UB
static uint32_t safe_ushift(uint32_t x, uint32_t s)
__CPROVER_requires(s < 32u)
__CPROVER_assigns()
{
    return (x << s) ^ (x >> s);
}

static int32_t safe_sshift(int32_t x, int32_t s)
__CPROVER_requires(x >= 0 && x <= 1000)
__CPROVER_requires(s >= 0 && s <= 15)
__CPROVER_assigns()
{
    return (x << s) + (x >> s);
}

// Regression: compiler-synthesized narrow signed casts must not trigger
// false C99 signed left-shift UB under --prove-c-ub.
static int32_t safe_narrow_sign_cast(uint32_t x)
__CPROVER_assigns()
{
    int8_t b = (int8_t)x;
    int16_t h = (int16_t)x;
    return (int32_t)b + (int32_t)h;
}

// Class 5: Bounded CBMC proof harness (stripped from executable codegen)
#if defined(__DEWDROP_PROVE__) || defined(CBMC)
void harness_cbmc_ub(void) {
    size_t len = nondet_size_t();
    __CPROVER_assume(len > 0 && len <= 16);
    uint8_t *buf = (uint8_t *)calloc(len, 1);
    __CPROVER_assume(buf != NULL);
    __CPROVER_assert(__CPROVER_OBJECT_SIZE(buf) == len, "calloc object size matches len");
    __CPROVER_assert(__CPROVER_r_ok(buf, len), "calloc buffer readable");
    uint32_t sum = safe_sum_u8(buf, len);
    __CPROVER_assert(sum <= (uint32_t)len * 255u, "safe_sum_u8 upper bound");

    uint32_t pair[2] = { 0u, 0u };
    __CPROVER_assert(__CPROVER_w_ok(pair, 8), "pair buffer writable");
    safe_write_pair(pair);

    size_t idx = nondet_size_t();
    __CPROVER_assume(idx < 4);
    uint32_t entry = safe_static_lookup(idx);
    (void)entry;

    uint32_t ua = nondet_uint32_t();
    uint32_t ub = nondet_uint32_t();
    __CPROVER_assume(ub > 0u);
    uint32_t ud = safe_udiv_rem(ua, ub);
    (void)ud;

    int sa = nondet_int();
    int sb = nondet_int();
    __CPROVER_assume(sa >= 0 && sa <= 10000 && sb >= 1 && sb <= 10000);
    int32_t sd = safe_sdiv(sa, sb);
    int32_t sr = safe_sarith(sa, sb);
    (void)sd;
    (void)sr;

    uint32_t ux = nondet_uint32_t();
    uint32_t us = nondet_uint32_t();
    __CPROVER_assume(us < 32u);
    uint32_t ush = safe_ushift(ux, us);
    (void)ush;

    int sx = nondet_int();
    int ss = nondet_int();
    __CPROVER_assume(sx >= 0 && sx <= 1000 && ss >= 0 && ss <= 15);
    int32_t ssh = safe_sshift(sx, ss);
    (void)ssh;

    uint32_t nx = nondet_uint32_t();
    int32_t nc = safe_narrow_sign_cast(nx);
    (void)nc;

    free(buf);
}
#endif

int main(void) {
    uint8_t data[4] = { 10u, 20u, 30u, 40u };
    uint32_t pair[2] = { 0u, 0u };

    uint32_t s = safe_sum_u8(data, 4);
    safe_write_pair(pair);
    uint32_t k0 = safe_static_lookup(0);
    uint32_t k3 = safe_static_lookup(3);
    uint32_t ud = safe_udiv_rem(23u, 5u);
    int32_t sd = safe_sdiv(-42, 6);
    int32_t sr = safe_sarith(3, 4);
    int32_t sr_neg = safe_sarith(-3, 4);
    uint32_t ush = safe_ushift(0x10u, 2u);
    int32_t ssh = safe_sshift(16, 2);
    int32_t nc_neg = safe_narrow_sign_cast(0x000080FFu);
    int32_t nc_pos = safe_narrow_sign_cast(0x00007F7Fu);
    div_t d_min = div(INT_MIN, 2);
    intmax_t ia = imaxabs(-42);
    imaxdiv_t id = imaxdiv(100, 7);

    return (s == 100u && pair[0] == 11u && pair[1] == 22u &&
        k0 == 10u && k3 == 40u && ud == 7u && sd == -7 &&
        sr == 15 && sr_neg == -15 && ush == 0x44u && ssh == 68 &&
        nc_neg == -32514 && nc_pos == 32766 &&
        d_min.quot == -1073741824 && d_min.rem == 0 &&
        ia == 42 && id.quot == 14 && id.rem == 2 &&
        INT_MAX == 2147483647) ? 0 : 1;
}

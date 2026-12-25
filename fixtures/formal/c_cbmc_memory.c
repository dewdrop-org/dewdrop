// Wave 3 raw pointer provenance, memory contracts, and frame conditions C99 CBMC fixture.
// Exercises __CPROVER_r_ok, __CPROVER_w_ok, __CPROVER_is_fresh, __CPROVER_OBJECT_SIZE,
// __CPROVER_assigns (empty frame, *out frame, and modular interprocedural callee frame),
// width-accurate uint8_t load bounds, inductive loops, and bounded malloc/free harnesses.

#include <cprover.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>

// 1. Pure read-only byte sum with empty frame (__CPROVER_assigns()) and r_ok precondition
static uint32_t sum_u8_ret(const uint8_t *buf, size_t len)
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

// 2. Output-parameter byte sum with fresh disjoint buffers and __CPROVER_assigns(*out)
static int sum_u8(const uint8_t *buf, size_t len, uint32_t *out)
__CPROVER_requires(len <= 1000000u)
__CPROVER_requires(buf != NULL && __CPROVER_is_fresh(buf, len))
__CPROVER_requires(out != NULL && __CPROVER_is_fresh(out, sizeof(*out)))
__CPROVER_assigns(*out)
__CPROVER_ensures(__CPROVER_return_value == 0)
__CPROVER_ensures(*out <= (uint32_t)len * 255u)
{
    uint32_t acc = 0u;
    for (size_t i = 0; i < len; i = i + 1)
    __CPROVER_loop_invariant(i <= len)
    __CPROVER_loop_invariant(acc <= (uint32_t)i * 255u)
    __CPROVER_decreases(len - i)
    {
        acc = acc + (uint32_t)buf[i];
    }
    __CPROVER_assert(acc <= (uint32_t)len * 255u, "sum_u8 upper bound");
    *out = acc;
    return 0;
}

// 3. Modular write helper + caller proving its own __CPROVER_assigns(*out) via callee contracts
static void store_u32(uint32_t *out, uint32_t val)
__CPROVER_requires(out != NULL && __CPROVER_w_ok(out, sizeof(*out)))
__CPROVER_assigns(*out)
{
    *out = val;
}

static int sum_u8_modular(const uint8_t *buf, size_t len, uint32_t *out)
__CPROVER_requires(len <= 1000000u)
__CPROVER_requires(buf != NULL && __CPROVER_is_fresh(buf, len))
__CPROVER_requires(out != NULL && __CPROVER_is_fresh(out, sizeof(*out)))
__CPROVER_assigns(*out)
__CPROVER_ensures(__CPROVER_return_value == 0)
{
    uint32_t total = sum_u8_ret(buf, len);
    __CPROVER_assert(total <= (uint32_t)len * 255u, "modular sum bound");
    store_u32(out, total);
    return 0;
}

// 4. Static global frame (__CPROVER_assigns(g_counter)), __CPROVER_object_whole(out),
//    and unsuffixed int constant sizes in __CPROVER_r_ok/__CPROVER_w_ok
static uint32_t g_counter = 0u;

static void set_counter(uint32_t val)
__CPROVER_requires(val <= 1000u)
__CPROVER_assigns(g_counter)
{
    g_counter = val;
}

static void store_u32_whole(uint32_t *out, uint32_t val)
__CPROVER_requires(out != NULL && __CPROVER_w_ok(out, sizeof(*out)))
__CPROVER_assigns(__CPROVER_object_whole(out))
{
    *out = val;
}

static uint32_t read_first_u8_fixed(const uint8_t *buf, uint32_t *out)
__CPROVER_requires(buf != NULL && __CPROVER_r_ok(buf, 8))
__CPROVER_requires(out != NULL && __CPROVER_w_ok(out, 4))
__CPROVER_assigns(*out)
__CPROVER_ensures(__CPROVER_return_value <= 255u)
{
    uint32_t v = (uint32_t)buf[0];
    *out = v;
    return v;
}

// 5. Bounded CBMC proof harness with nondet_size_t, malloc/calloc/free, OBJECT_SIZE, r_ok/w_ok, and assert
#if defined(__DEWDROP_PROVE__) || defined(CBMC)
void harness_cbmc_memory(void) {
    size_t len = nondet_size_t();
    __CPROVER_assume(len > 0 && len <= 16);
    uint8_t *raw = (uint8_t *)malloc(len);
    __CPROVER_assume(raw != NULL);
    __CPROVER_assert(__CPROVER_OBJECT_SIZE(raw) == len, "malloc object size matches len");
    __CPROVER_assert(__CPROVER_r_ok(raw, len), "malloc buffer is readable");
    __CPROVER_assert(__CPROVER_w_ok(raw, len), "malloc buffer is writable");
    raw[0] = 7u;
    free(raw);

    uint8_t *buf = (uint8_t *)calloc(len, 1);
    __CPROVER_assume(buf != NULL);
    __CPROVER_assert(__CPROVER_OBJECT_SIZE(buf) == len, "calloc object size matches len");
    __CPROVER_assert(__CPROVER_r_ok(buf, len), "calloc buffer is readable");
    __CPROVER_assert(__CPROVER_w_ok(buf, len), "calloc buffer is writable");
    buf[0] = 42u;
    uint32_t out = 0u;
    int rc = sum_u8(buf, len, &out);
    __CPROVER_assert(rc == 0, "sum_u8 returns 0");
    __CPROVER_assert(out <= (uint32_t)len * 255u, "sum_u8 output bound");
    free(buf);
}
#endif

int main(void) {
    uint8_t data[4] = { 10u, 20u, 30u, 40u };
    uint8_t fixed8[8] = { 5u, 1u, 2u, 3u, 4u, 5u, 6u, 7u };
    uint32_t s0 = sum_u8_ret(data, 4);
    uint32_t s1 = 0u;
    uint32_t s2 = 0u;
    uint32_t s3 = 0u;
    uint32_t s4 = 0u;
    int r1 = sum_u8(data, 4, &s1);
    int r2 = sum_u8_modular(data, 4, &s2);
    set_counter(7u);
    store_u32_whole(&s3, 123u);
    uint32_t r4 = read_first_u8_fixed(fixed8, &s4);
    return (s0 == 100u && r1 == 0 && s1 == 100u && r2 == 0 && s2 == 100u &&
        g_counter == 7u && s3 == 123u && r4 == 5u && s4 == 5u) ? 0 : 1;
}

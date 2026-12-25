// Wave 5 CBMC proof-driven C99 optimizations fixture.
// Exercises:
//   1. Auto-restrict -> VEC_PLAN vectorization from __CPROVER_is_fresh (no `restrict` keyword)
//   2. Dead null-check & assert() elision on static verified functions
//   3. Public C ABI boundary guardrail (non-static pub function preserves defensive null check)
//   4. PFACT_MEM_ASSIGNS read-only callee (__CPROVER_assigns()) preserving Load-CSE across OP_CALL
//   5. Clean execution returning 0 both with and without --prove / --prove-c-ub

#include <assert.h>
#include <cprover.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>

// Test 1a: Auto-restrict -> VEC_PLAN vectorization from __CPROVER_is_fresh (32-bit IV, no `restrict`)
static void saxpy_fresh(float *dst, const float *a, const float *b, uint32_t n)
__CPROVER_requires(n <= 1000000u)
__CPROVER_requires(dst != NULL && __CPROVER_is_fresh(dst, (size_t)n * 4u))
__CPROVER_requires(a != NULL && __CPROVER_r_ok(a, (size_t)n * 4u))
__CPROVER_requires(b != NULL && __CPROVER_r_ok(b, (size_t)n * 4u))
__CPROVER_assigns(__CPROVER_object_whole(dst))
{
    for (uint32_t i = 0u; i < n; i++)
    __CPROVER_loop_invariant(i <= n)
    __CPROVER_decreases(n - i)
    {
        dst[i] = a[i] + b[i];
    }
}

// Test 1b: Auto-restrict -> VEC_PLAN vectorization with signed 32-bit IV and UB-free u32 elements
static void add_i32_fresh(uint32_t *dst, const uint32_t *a, const uint32_t *b, int32_t n)
__CPROVER_requires(n >= 0 && n <= 1000000)
__CPROVER_requires(dst != NULL && __CPROVER_is_fresh(dst, (size_t)n * 4u))
__CPROVER_requires(a != NULL && __CPROVER_r_ok(a, (size_t)n * 4u))
__CPROVER_requires(b != NULL && __CPROVER_r_ok(b, (size_t)n * 4u))
__CPROVER_assigns(__CPROVER_object_whole(dst))
{
    for (int32_t i = 0; i < n; i++)
    __CPROVER_loop_invariant(i >= 0)
    __CPROVER_loop_invariant(i <= n)
    __CPROVER_decreases(n - i)
    {
        dst[i] = a[i] + b[i];
    }
}

// Test 1c: Auto-restrict store-load CSE from __CPROVER_is_fresh (no `restrict` keyword)
static uint32_t store_load_fresh(uint32_t *dst, const uint32_t *src)
__CPROVER_requires(dst != NULL && __CPROVER_is_fresh(dst, 4UL))
__CPROVER_requires(src != NULL && __CPROVER_r_ok(src, 4UL))
__CPROVER_assigns(__CPROVER_object_whole(dst))
{
    uint32_t x = *src;
    *dst = x + 1u;
    return x + *src;
}

// Test 2: Dead null-check & assert() elision on static verified function
static uint32_t checked_head_u32(const uint32_t *p, uint32_t scale)
__CPROVER_requires(p != NULL && __CPROVER_r_ok(p, 4))
__CPROVER_requires(scale >= 1u && scale <= 16u)
{
    if (!p) return 0u;
    assert(p != NULL);
    assert(scale >= 1u);
    return p[0] * scale;
}

// Test 3: Public C ABI boundary guardrail (non-static; Pass D must NOT elide `if (!p)`)
int pub_guarded_read(const int *p)
__CPROVER_requires(p != NULL && __CPROVER_r_ok(p, 4))
__CPROVER_assigns()
{
    if (!p) return -1;
    return *p;
}

// Test 4: PFACT_MEM_ASSIGNS read-only callee (__CPROVER_assigns()) across non-inlined OP_CALL
static uint32_t ro_sum_u32(const uint32_t *buf, uint32_t n)
__CPROVER_requires(n <= 1000000u && buf != NULL && __CPROVER_r_ok(buf, (size_t)n * 4u))
__CPROVER_assigns()
{
    uint32_t a = 0u, b = 0u, c = 0u, d = 0u;
    for (uint32_t i = 0u; i < n; i++)
    __CPROVER_loop_invariant(i <= n)
    __CPROVER_decreases(n - i)
    {
        uint32_t v = buf[i];
        a = a + v;
        b = b ^ (v + i);
    }
    for (uint32_t i = 0u; i < n; i++)
    __CPROVER_loop_invariant(i <= n)
    __CPROVER_decreases(n - i)
    {
        uint32_t v = buf[i];
        c = c + (v ^ b);
        d = d ^ (v + a);
    }
    for (uint32_t i = 0u; i < n; i++)
    __CPROVER_loop_invariant(i <= n)
    __CPROVER_decreases(n - i)
    {
        uint32_t v = buf[i];
        a = a + (v & 1u);
    }
    return (a ^ b ^ c ^ d) + n;
}

static uint32_t caller_with_ro_call(const uint32_t *cfg, const uint32_t *buf, uint32_t n)
__CPROVER_requires(cfg != NULL && __CPROVER_r_ok(cfg, 4UL))
__CPROVER_requires(n <= 1000000u)
__CPROVER_requires(buf != NULL && __CPROVER_r_ok(buf, (size_t)n * 4u))
__CPROVER_assigns()
{
    uint32_t c0 = *cfg;
    uint32_t s = ro_sum_u32(buf, n);
    uint32_t c1 = *cfg;
    return c0 + s + c1;
}

// Test 5: End-to-end execution check returning 0 on exact numerical match
int main(void) {
    float fa[16] = {
        1.0f, 2.0f, 3.0f, 4.0f, 5.0f, 6.0f, 7.0f, 8.0f,
        9.0f, 10.0f, 11.0f, 12.0f, 13.0f, 14.0f, 15.0f, 16.0f
    };
    float fb[16] = {
        2.0f, 4.0f, 6.0f, 8.0f, 10.0f, 12.0f, 14.0f, 16.0f,
        18.0f, 20.0f, 22.0f, 24.0f, 26.0f, 28.0f, 30.0f, 32.0f
    };
    float fdst[16] = { 0 };
    uint32_t ua[16] = {
        1u, 2u, 3u, 4u, 5u, 6u, 7u, 8u,
        9u, 10u, 11u, 12u, 13u, 14u, 15u, 16u
    };
    uint32_t ub[16] = {
        10u, 20u, 30u, 40u, 50u, 60u, 70u, 80u,
        90u, 100u, 110u, 120u, 130u, 140u, 150u, 160u
    };
    uint32_t udst[16] = { 0 };

    saxpy_fresh(fdst, fa, fb, 16u);
    add_i32_fresh(udst, ua, ub, 16);

    uint32_t f_ok = (fdst[0] == 3.0f && fdst[1] == 6.0f && fdst[7] == 24.0f &&
        fdst[8] == 27.0f && fdst[15] == 48.0f) ? 1u : 0u;
    uint32_t u_ok = (udst[0] == 11u && udst[1] == 22u && udst[7] == 88u &&
        udst[8] == 99u && udst[15] == 176u) ? 1u : 0u;

    uint32_t sl_in = 5u;
    uint32_t sl_out = 0u;
    uint32_t sl_res = store_load_fresh(&sl_out, &sl_in);
    uint32_t head = checked_head_u32(udst, 3u);
    int pv = 42;
    int pub_val = pub_guarded_read(&pv);
    uint32_t cfg = 7u;
    uint32_t ro_total = caller_with_ro_call(&cfg, ua, 16u);
    uint32_t ro_extra = ro_sum_u32(ub, 16u);

    return (f_ok == 1u && u_ok == 1u &&
        sl_out == 6u && sl_res == 10u &&
        head == 33u && pub_val == 42 && ro_total == 38u && ro_extra == 3328u) ? 0 : 1;
}

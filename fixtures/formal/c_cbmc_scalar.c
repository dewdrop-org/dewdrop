// Wave 2 scalar CBMC C99 formal verification fixture.
// Exercises prototype contract inheritance, __CPROVER_requires / __CPROVER_ensures
// (__CPROVER_return_value), __CPROVER_loop_invariant, __CPROVER_decreases,
// __CPROVER_assert, __CPROVER_assume, C99 assert(), and nondet_*() proof harnesses.

#include <assert.h>
#include <cprover.h>
#include <stdint.h>

// 1. Prototype contract inheritance with different parameter names
static int add_bounded(int a, int b)
__CPROVER_requires(a >= 0 && a <= 1000 && b >= 0 && b <= 1000)
__CPROVER_ensures(__CPROVER_return_value >= 0 && __CPROVER_return_value <= 2000);

static int add_bounded(int x, int y) {
    int s = x + y;
    __CPROVER_assert(s >= 0, "non-negative sum");
    assert(s <= 2000);
    return s;
}

// 2. Inductive while loop with loop_invariant + decreases
static uint32_t count_to(uint32_t n)
__CPROVER_requires(n <= 1000u)
__CPROVER_ensures(__CPROVER_return_value <= 1000u)
{
    uint32_t i = 0u;
    while (i < n)
    __CPROVER_loop_invariant(i <= n)
    __CPROVER_decreases(n - i)
    {
        i = i + 1u;
    }
    __CPROVER_assert(i <= n && i >= n, "loop reached n");
    return i;
}

// 3. Inductive for loop with multiple loop invariants + decreases
static uint32_t for_count(uint32_t n)
__CPROVER_requires(n <= 500u)
__CPROVER_ensures(__CPROVER_return_value <= 500u)
{
    uint32_t acc = 0u;
    for (uint32_t i = 0u; i < n; i = i + 1u)
    __CPROVER_loop_invariant(i <= n)
    __CPROVER_loop_invariant(acc <= n)
    __CPROVER_decreases(n - i)
    {
        if (acc < n) acc = acc + 1u;
    }
    __CPROVER_assert(acc <= n, "for loop bound");
    return acc;
}

// 4. Classic CBMC nondet_*() proof harness (stripped from executable codegen)
#if defined(__DEWDROP_PROVE__) || defined(CBMC)
void harness_add_bounded(void) {
    int a = nondet_int();
    int b = nondet_int();
    __CPROVER_assume(a >= 0 && a <= 500 && b >= 0 && b <= 500);
    int r = add_bounded(a, b);
    __CPROVER_assert(r >= 0 && r <= 2000, "harness postcondition");
}

void harness_count_to(void) {
    uint32_t n = nondet_uint32_t();
    __CPROVER_assume(n <= 100u);
    uint32_t r = count_to(n);
    __CPROVER_assert(r <= 1000u, "count_to postcondition");
}
#endif

int main(void) {
    uint32_t c1 = count_to(10u);
    uint32_t c2 = for_count(10u);
    int a = add_bounded(12, 30);
    return (c1 == 10u && c2 == 10u && a == 42) ? 0 : 1;
}

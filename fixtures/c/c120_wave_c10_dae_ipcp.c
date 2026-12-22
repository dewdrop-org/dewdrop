#include <stdint.h>

// 1. >6-arg static helper with unused & IPCP-constant params (loop keeps it out-of-line, drops below 6 args!)
static int64_t wide_helper(
    int64_t a, int64_t unused1, int64_t scale,
    int64_t b, int64_t unused2, int64_t bias,
    int64_t unused3, int64_t c
) {
    (void)unused1; (void)unused2; (void)unused3;
    int64_t acc = bias;
    for (int64_t i = 0; i < c; i++) {
        acc += (a + b) * scale + i;
    }
    return acc;
}

// 2. Conflicting constants across call sites MUST NOT fold!
static int64_t varying_helper(int64_t x, int64_t k) {
    int64_t acc = 1;
    for (int64_t i = 0; i < x; i++) {
        acc += k;
    }
    return acc;
}

// 3. Recursive helper with dead carry-through param + constant carry-through param
static int64_t rec_helper(int64_t n, int64_t dead_ctx, int64_t step, int64_t acc) {
    if (n <= 0) return acc;
    return rec_helper(n - 1, dead_ctx, step, acc + n * step);
}

// 4. Dead-return elimination (return value never used, side effect MUST remain!)
static int64_t g_acc = 0;
static int64_t side_effect_dead_ret(int64_t x, int64_t unused_ret_arg) {
    for (int64_t i = 0; i < 3; i++) {
        g_acc += x + i;
    }
    return x * 13 + unused_ret_arg;
}

// 5. Address-taken static function MUST keep full ABI signature!
static int64_t indirect_fn(int64_t a, int64_t unused_p, int64_t b) {
    (void)unused_p;
    return a * 7 + b;
}

typedef int64_t (*fn3_t)(int64_t, int64_t, int64_t);

int main(void) {
    int64_t r1 = wide_helper(3, 999, 5, 4, 888, 10, 777, 2); // 10 + 35 + 36 = 81
    int64_t r2 = wide_helper(1, 111, 5, 2, 222, 10, 333, 3); // 10 + 15 + 16 + 17 = 58
    int64_t r3 = varying_helper(4, 3) + varying_helper(4, 9); // 13 + 37 = 50
    int64_t r4 = rec_helper(5, 12345, 2, 0);                  // (5+4+3+2+1)*2 = 30
    (void)side_effect_dead_ret(11, 42);                       // g_acc += 36
    (void)side_effect_dead_ret(19, 99);                       // g_acc += 60 -> 96
    volatile fn3_t fp = indirect_fn;
    int64_t r5 = fp(6, 555, 8);                               // 42 + 8 = 50
    int64_t total = r1 + r2 + r3 + r4 + g_acc + r5;           // 81+58+50+30+96+50 = 365
    return (total == 365) ? 0 : 1;
}

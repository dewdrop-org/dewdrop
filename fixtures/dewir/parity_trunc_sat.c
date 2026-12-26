// Canonical DewIR saturating float-to-int parity fixture.
// Verifies OP_I64_TRUNC_SAT_F64_S and OP_I64_TRUNC_SAT_F64_U agree bit-for-bit
// across x86_64, wasm32-wasi, aarch64, and riscv64 on all edge cases.

long long to_s(double x) {
    volatile double v = x;
    return (long long)v;
}

unsigned long long to_u(double x) {
    volatile double v = x;
    return (unsigned long long)v;
}

int main(void) {
    volatile double z = 0.0;
    volatile double nan_v = z / z;
    volatile double pinf = 1.0 / z;
    volatile double ninf = -1.0 / z;
    long long i64_max = 9223372036854775807LL;
    long long i64_min = (-9223372036854775807LL - 1LL);
    unsigned long long u64_max = 18446744073709551615ULL;

    if (to_s(nan_v) != 0) return 1;
    if (to_s(pinf) != i64_max) return 2;
    if (to_s(ninf) != i64_min) return 3;
    if (to_s(1e30) != i64_max) return 4;
    if (to_s(-1e30) != i64_min) return 5;
    if (to_s(-42.9) != -42) return 6;
    if (to_s(42.9) != 42) return 7;
    if (to_s(-9223372036854775808.0) != i64_min) return 8;

    if (to_u(nan_v) != 0ULL) return 9;
    if (to_u(ninf) != 0ULL) return 10;
    if (to_u(-5.0) != 0ULL) return 11;
    if (to_u(-0.0) != 0ULL) return 12;
    if (to_u(0.0) != 0ULL) return 13;
    if (to_u(0.5) != 0ULL) return 14;
    if (to_u(42.9) != 42ULL) return 15;
    if (to_u(9223372036854775808.0) != 9223372036854775808ULL) return 16;
    if (to_u(18446744073709549568.0) != 18446744073709549568ULL) return 17;
    if (to_u(18446744073709551616.0) != u64_max) return 18;
    if (to_u(pinf) != u64_max) return 19;
    if (to_u(1e30) != u64_max) return 20;
    return 0;
}

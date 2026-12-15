// Wave 3 C99 Frontend Test 1: Arithmetic, promotions, casts, floats, logic, comma, ternary.

int check_int_arith(void) {
    unsigned char uc = 250;
    signed char sc = -10;
    int sum = uc + sc; // 240 via integer promotion
    if (sum != 240) return 1;

    unsigned int u = 0xFFFFFFFFu;
    if (u + 1u != 0u) return 2;

    long long ll = 1LL << 40;
    if ((ll >> 32) != 256LL) return 3;

    // Octal, hex, binary literals
    int oct = 0755;
    int hex = 0x1ED;
    int bin = 0b111101101;
    if (oct != 493 || hex != 493 || bin != 493) return 4;

    // Compound assignments and pre/post inc/dec
    int x = 10;
    int a = x++; // a=10, x=11
    int b = ++x; // b=12, x=12
    x += 8;      // 20
    x -= 5;      // 15
    x *= 3;      // 45
    x /= 4;      // 11
    x %= 4;      // 3
    x <<= 3;     // 24
    x >>= 1;     // 12
    x |= 3;      // 15
    x &= 10;     // 10
    x ^= 6;      // 12
    if (a != 10 || b != 12 || x != 12) return 5;

    // _Bool conversion
    _Bool b1 = 42;
    _Bool b0 = 0;
    if (b1 != 1 || b0 != 0) return 6;

    // Short-circuit && / || and comma operator
    int side = 0;
    int r1 = (0 && (++side));
    int r2 = (1 || (++side));
    int r3 = (1 && (++side));
    int r4 = (0 || (++side));
    int cm = (side += 10, side * 2);
    if (r1 != 0 || r2 != 1 || r3 != 1 || r4 != 1 || side != 12 || cm != 24) return 7;

    // Ternary
    int t = (cm == 24) ? 100 : 200;
    int f = (cm == 99) ? 100 : 200;
    if (t != 100 || f != 200) return 8;

    return 0;
}

int check_floats(void) {
    double d = 3.5;
    double d2 = 0x1.8p3; // 1.5 * 8 = 12.0
    double dsum = d + d2; // 15.5
    int iv = (int)dsum;
    if (iv != 15) return 11;

    int neg = -27;
    double dneg = (double)neg;
    if ((int)(dneg / 3.0) != -9) return 12;

    float f = (float)dsum;
    float f2 = f * 2.0f; // 31.0f
    double back = (double)f2;
    if ((int)back != 31) return 13;

    unsigned int uval = 3000000000u;
    double du = (double)uval;
    unsigned int uback = (unsigned int)du;
    if (uback != 3000000000u) return 14;

    return 0;
}

int main(void) {
    int r = check_int_arith();
    if (r != 0) return r;
    r = check_floats();
    if (r != 0) return r;
    return 42;
}

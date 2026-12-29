// Wave 5B-Polyglot regression test for C99 frontend fixes:
// H2-02-2 (__builtin_va_arg with <=8B FP structs and >8B structs)
// H2-02-8 (volatile preservation on non-brace local struct init & volatile char s[16] = "hi")

#include <stdarg.h>

struct F1 { double d; };
struct F4 { float f; };
struct F2 { float a; float b; };
struct I2 { int a; int b; };
struct Big { long long a; long long b; double c; };

static double sum_va(int tag, ...) {
    va_list ap;
    va_start(ap, tag);
    double out = 0.0;
    if (tag == 1) {
        struct F1 x = va_arg(ap, struct F1);
        out = x.d;
    } else if (tag == 2) {
        struct F4 x = va_arg(ap, struct F4);
        out = (double)x.f;
    } else if (tag == 3) {
        struct F2 x = va_arg(ap, struct F2);
        out = (double)x.a + (double)x.b;
    } else if (tag == 4) {
        struct I2 x = va_arg(ap, struct I2);
        out = (double)(x.a + x.b);
    } else if (tag == 5) {
        struct Big x = va_arg(ap, struct Big);
        out = (double)(x.a + x.b) + x.c;
    }
    va_end(ap);
    return out;
}

static struct I2 make_i2(int a, int b) {
    struct I2 r = { a, b };
    return r;
}

int main(void) {
    struct F1 f1 = { 3.5 };
    if (sum_va(1, f1) != 3.5) return 1;

    struct F4 f4 = { 2.25f };
    if (sum_va(2, f4) != 2.25) return 2;

    struct F2 f2 = { 1.5f, 4.5f };
    if (sum_va(3, f2) != 6.0) return 3;

    struct I2 i2 = { 10, 20 };
    if (sum_va(4, i2) != 30.0) return 4;

    struct Big b = { 100, 200, 0.5 };
    if (sum_va(5, b) != 300.5) return 5;

    volatile struct I2 vp = make_i2(7, 8);
    if (vp.a + vp.b != 15) return 6;

    volatile char s[16] = "hi";
    if (s[0] != 'h' || s[1] != 'i' || s[2] != 0 || s[15] != 0) return 7;

    return 0;
}

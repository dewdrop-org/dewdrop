#include <assert.h>
#include <math.h>
int main(void) {
    double a = 0x1.fp3;   // (1 + 15/16) * 8 = 15.5
    float b = 0x1.8p-2f;  // 1.5 / 4 = 0.375
    double c = 0x1p10;    // 1024.0
    double d = 0x0.8p0;   // 0.5
    assert(fabs(a - 15.5) < 1e-12);
    assert(fabsf(b - 0.375f) < 1e-6f);
    assert(fabs(c - 1024.0) < 1e-12);
    assert(fabs(d - 0.5) < 1e-12);
    return 0;
}

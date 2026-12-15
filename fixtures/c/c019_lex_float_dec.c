#include <assert.h>
#include <math.h>
int main(void) {
    double a = 3.5;
    double b = .25;
    double c = 4.;
    double d = 1.5e2;
    double e = 2500e-2;
    float f = 1.25f;
    assert(fabs(a - 3.5) < 1e-12);
    assert(fabs(b - 0.25) < 1e-12);
    assert(fabs(c - 4.0) < 1e-12);
    assert(fabs(d - 150.0) < 1e-12);
    assert(fabs(e - 25.0) < 1e-12);
    assert(fabsf(f - 1.25f) < 1e-6f);
    return 0;
}

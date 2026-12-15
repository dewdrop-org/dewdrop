#include <assert.h>
#include <math.h>
int main(void) {
    assert(fabs(sqrt(81.0) - 9.0) < 1e-9);
    assert(fabs(cbrt(27.0) - 3.0) < 1e-9);
    assert(fabs(hypot(3.0, 4.0) - 5.0) < 1e-9);
    assert(fabs(pow(2.0, 10.0) - 1024.0) < 1e-9);
    assert(fabs(log2(1024.0) - 10.0) < 1e-9);
    assert(fabs(log10(1000.0) - 3.0) < 1e-9);
    assert(fabs(exp(log(7.5)) - 7.5) < 1e-9);
    assert(fabs(sin(0.0)) < 1e-12 && fabs(cos(0.0) - 1.0) < 1e-12);
    assert(fabs(floor(3.9) - 3.0) < 1e-12 && fabs(ceil(3.1) - 4.0) < 1e-12);
    assert(fabs(trunc(-3.9) + 3.0) < 1e-12 && fabs(fmod(7.5, 2.0) - 1.5) < 1e-12);
    assert(fabs(ldexp(1.5, 3) - 12.0) < 1e-12);
    int ex = 0;
    double m = frexp(12.0, &ex);
    assert(ex == 4 && fabs(m - 0.75) < 1e-12);
    assert(fabsf(sqrtf(16.0f) - 4.0f) < 1e-5f);
    assert(isfinite(1.0) && !isnan(1.0) && !isinf(1.0));
    double z = 0.0;
    assert(isnan(z / z) && isinf(1.0 / z));
    return 0;
}

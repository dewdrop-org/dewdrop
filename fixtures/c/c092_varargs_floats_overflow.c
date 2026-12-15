#include <assert.h>
#include <stdarg.h>
#include <math.h>
static double sum_many(int n, ...) {
    va_list ap;
    va_start(ap, n);
    double s = 0.0;
    for (int i = 0; i < n; i++) {
        if ((i & 1) == 0) s += (double)va_arg(ap, int);
        else s += va_arg(ap, double);
    }
    va_end(ap);
    return s;
}
int main(void) {
    // 14 variadic arguments (7 ints + 7 doubles) -> forces stack overflow on all ABIs!
    double r = sum_many(14,
        1, 0.5, 2, 1.5, 3, 2.5, 4, 3.5, 5, 4.5, 6, 5.5, 7, 6.5);
    // ints sum=28, doubles sum=24.5 -> 52.5
    assert(fabs(r - 52.5) < 1e-9);
    return 0;
}

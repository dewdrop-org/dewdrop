#include <assert.h>
#include <stdarg.h>
static int sum_and_max(int n, ...) {
    va_list ap, ap2;
    va_start(ap, n);
    va_copy(ap2, ap);
    int sum = 0;
    for (int i = 0; i < n; i++) sum += va_arg(ap, int);
    va_end(ap);
    int mx = -1000000;
    for (int i = 0; i < n; i++) {
        int v = va_arg(ap2, int);
        if (v > mx) mx = v;
    }
    va_end(ap2);
    return sum * 100 + mx;
}
int main(void) {
    assert(sum_and_max(5, 3, 19, 7, 2, 11) == 4219);
    return 0;
}

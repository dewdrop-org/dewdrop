#include <assert.h>
#include <stdarg.h>
#include <string.h>
static long long sum_mixed(int n, ...) {
    va_list ap;
    va_start(ap, n);
    long long s = 0;
    for (int i = 0; i < n; i++) {
        int tag = va_arg(ap, int);
        if (tag == 0) s += va_arg(ap, int);
        else if (tag == 1) s += va_arg(ap, long long);
        else { const char *p = va_arg(ap, const char *); s += (long long)strlen(p); }
    }
    va_end(ap);
    return s;
}
int main(void) {
    long long r = sum_mixed(4, 0, 10, 1, 10000000000LL, 2, "hello", 0, 27);
    assert(r == 10000000042LL);
    return 0;
}

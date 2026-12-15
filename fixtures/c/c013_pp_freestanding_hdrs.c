// CFLAGS: -ffreestanding
#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdarg.h>
#include <limits.h>
#include <float.h>
#include <stdalign.h>
#include <stdnoreturn.h>
#include <inttypes.h>
static int sum_va(int n, ...) {
    va_list ap;
    va_start(ap, n);
    int s = 0;
    for (int i = 0; i < n; i++) s += va_arg(ap, int);
    va_end(ap);
    return s;
}
int main(void) {
    bool ok = true;
    int64_t big = INT64_MAX;
    size_t sz = sizeof(big);
    if (!ok || sz != 8 || CHAR_BIT != 8 || FLT_RADIX != 2) return 1;
    if (alignof(uint64_t) < 4) return 2;
    if (sum_va(3, 10, 12, 20) != 42) return 3;
    return 0;
}

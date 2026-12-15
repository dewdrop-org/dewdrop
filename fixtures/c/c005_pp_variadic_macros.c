#include <assert.h>
#include <stdio.h>
#include <string.h>
#define SUM3(a, ...) sum_impl(a, __VA_ARGS__)
static int sum_impl(int a, int b, int c) { return a + b + c; }
#define FMT(buf, sz, fmt, ...) snprintf((buf), (sz), (fmt), __VA_ARGS__)
int main(void) {
    assert(SUM3(10, 20, 12) == 42);
    char b[64];
    FMT(b, sizeof(b), "%d-%s-%d", 1, "ok", 2);
    assert(strcmp(b, "1-ok-2") == 0);
    return 0;
}

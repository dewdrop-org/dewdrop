#include <assert.h>
#include <stdio.h>
#include <stdarg.h>
#include <string.h>
static int my_fmt(char *buf, size_t cap, const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    int r = vsnprintf(buf, cap, fmt, ap);
    va_end(ap);
    return r;
}
int main(void) {
    char b[128];
    int n = snprintf(b, sizeof(b), "%+05d|%#x|%X|%o|%-5s|%.3s|%%", 42, 26, 255, 64, "hi", "abcdef");
    assert(n > 0 && strcmp(b, "+0042|0x1a|FF|100|hi   |abc|%") == 0);
    snprintf(b, sizeof(b), "%*.*f|%lld|%zu|%c", 8, 2, 3.5, -5000000000LL, (size_t)99, 'Z');
    assert(strcmp(b, "    3.50|-5000000000|99|Z") == 0);
    int full = my_fmt(b, 5, "abcdefg");
    assert(full == 7 && strcmp(b, "abcd") == 0);
    return 0;
}

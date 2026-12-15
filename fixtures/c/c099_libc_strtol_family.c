#include <assert.h>
#include <stdlib.h>
#include <errno.h>
#include <limits.h>
int main(void) {
    assert(atoi("  -42abc") == -42);
    assert(atol("123456") == 123456L);
    assert(atoll("-9000000000") == -9000000000LL);
    char *end = NULL;
    assert(strtol("0x1aZ", &end, 0) == 26 && *end == 'Z');
    assert(strtol("0755!", &end, 0) == 493 && *end == '!');
    assert(strtoul("101010", &end, 2) == 42u);
    assert(strtoull("0xFFFFFFFFFFFFFFFF", &end, 16) == ULLONG_MAX);
    errno = 0;
    long long ov = strtoll("99999999999999999999999999", &end, 10);
    assert(ov == LLONG_MAX && errno == ERANGE);
    return 0;
}

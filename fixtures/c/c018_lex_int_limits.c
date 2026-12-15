#include <assert.h>
#include <limits.h>
int main(void) {
    assert(CHAR_BIT == 8);
    assert(INT_MAX == 2147483647);
    assert(INT_MIN == -2147483647 - 1);
    assert(UINT_MAX == 4294967295u);
    assert(LLONG_MAX == 9223372036854775807LL);
    assert(LLONG_MIN == -9223372036854775807LL - 1LL);
    assert(ULLONG_MAX == 18446744073709551615ULL);
    return 0;
}

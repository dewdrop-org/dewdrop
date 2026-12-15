#include <assert.h>
int main(void) {
    int neg = -1;
    unsigned int u = 1u;
    // UAC: int + unsigned int -> unsigned int, so -1 becomes UINT_MAX > 1u
    assert(neg > u);
    assert((neg + u) == 0u);
    // int + double -> double
    assert((5 + 0.5) > 5.4 && (5 + 0.5) < 5.6);
    // short + short -> int (no 16-bit overflow)
    short a = 30000, b = 30000;
    assert(a + b == 60000);
    return 0;
}

#include <assert.h>
int main(void) {
    assert(sizeof(1) == 4);
    assert(sizeof(1u) == 4);
    assert(sizeof(1U) == 4);
    assert(sizeof(1ll) == 8);
    assert(sizeof(1LL) == 8);
    assert(sizeof(1ull) == 8);
    assert(sizeof(1ULL) == 8);
    assert(sizeof(1llu) == 8);
    assert(10000000000LL == 10000000000LL);
    return 0;
}

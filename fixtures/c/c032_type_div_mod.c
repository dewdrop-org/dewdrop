#include <assert.h>
int main(void) {
    assert(-7 / 2 == -3);
    assert(-7 % 2 == -1);
    assert(7 / -2 == -3);
    assert(7 % -2 == 1);
    assert(-7 / -2 == 3);
    assert(-7 % -2 == -1);
    assert(4000000000u / 10u == 400000000u);
    assert(4000000007u % 10u == 7u);
    assert(-10000000000LL / 3LL == -3333333333LL);
    assert(-10000000000LL % 3LL == -1LL);
    return 0;
}

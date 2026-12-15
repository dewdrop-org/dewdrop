#include <assert.h>
enum Color { C_NEG = -2, C_M1, C_ZERO, C_TEN = 10, C_ELEVEN };
enum { ANON_A = 100, ANON_B = ANON_A + 23 };
int main(void) {
    enum Color c = C_ELEVEN;
    assert(C_NEG == -2);
    assert(C_M1 == -1);
    assert(C_ZERO == 0);
    assert(C_TEN == 10);
    assert(c == 11);
    assert(ANON_B == 123);
    return 0;
}

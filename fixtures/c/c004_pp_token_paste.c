#include <assert.h>
#define CAT(a, b) a ## b
#define XCAT(a, b) CAT(a, b)
#define MAKE_FN(n) static int CAT(fn_, n)(void) { return n * 3; }
MAKE_FN(4)
MAKE_FN(7)
#define PREFIX val_
int main(void) {
    int XCAT(PREFIX, 1) = 15;
    int CAT(val_, 2) = 27;
    assert(val_1 + val_2 == 42);
    assert(fn_4() == 12);
    assert(fn_7() == 21);
    return 0;
}

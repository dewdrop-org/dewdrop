#include <assert.h>
#define TEN 10
#define ADD(a, b) ((a) + (b))
#define MUL(a, b) ((a) * (b))
#define EMPTY_ARG(x, y) (100 + x y)
int main(void) {
    assert(TEN == 10);
    assert(ADD(3, 4) == 7);
    assert(MUL(ADD(2, 3), TEN) == 50);
    assert(EMPTY_ARG(23, ) == 123);
    assert(EMPTY_ARG(, 45) == 145);
    return 0;
}

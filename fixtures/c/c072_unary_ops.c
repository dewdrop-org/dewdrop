#include <assert.h>
int main(void) {
    int x = 15;
    assert(+x == 15);
    assert(-x == -15);
    assert(-(-x) == 15);
    assert(~0 == -1);
    assert(!0 == 1 && !42 == 0 && !!42 == 1);
    int *p = &x;
    assert(*p == 15);
    return 0;
}

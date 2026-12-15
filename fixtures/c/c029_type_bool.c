#include <assert.h>
#include <stdbool.h>
int main(void) {
    _Bool b1 = 256;
    _Bool b2 = 0;
    _Bool b3 = -5;
    _Bool b4 = 0.5;
    _Bool b5 = -0.0;
    int x = 1;
    _Bool b6 = &x;
    _Bool b7 = (void *)0;
    assert(b1 == 1 && b2 == 0 && b3 == 1);
    assert(b4 == 1 && b5 == 0);
    assert(b6 == 1 && b7 == 0);
    assert(sizeof(_Bool) == 1);
    return 0;
}

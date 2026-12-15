#include <assert.h>
struct Tagged {
    int tag;
    union {
        int i;
        double d;
        struct { short lo; short hi; };
    };
};
int main(void) {
    struct Tagged t;
    t.tag = 1;
    t.i = 0x00020001;
    assert(t.lo == 1 && t.hi == 2);
    t.tag = 2;
    t.d = 6.25;
    assert(t.d == 6.25);
    return 0;
}

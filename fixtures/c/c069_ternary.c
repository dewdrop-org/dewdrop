#include <assert.h>
static int side = 0;
static void set_a(void) { side = 11; }
static void set_b(void) { side = 22; }
int main(void) {
    int x = 3;
    int y = x == 1 ? 10 : x == 2 ? 20 : 42;
    assert(y == 42);
    double d = x > 0 ? 5 : 2.5;
    assert(d > 4.9 && d < 5.1);
    x == 3 ? set_a() : set_b();
    assert(side == 11);
    x == 0 ? set_a() : set_b();
    assert(side == 22);
    int v = 9;
    int *p = x ? &v : (void *)0;
    assert(p == &v && *p == 9);
    return 0;
}

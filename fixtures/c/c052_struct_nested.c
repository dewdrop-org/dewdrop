#include <assert.h>
struct Inner { int x; int y; };
struct Mid { struct Inner in; int z; };
struct Outer { struct Mid *mp; struct Mid m; };
int main(void) {
    struct Mid m0 = { { 10, 20 }, 12 };
    struct Outer o = { &m0, { { 1, 2 }, 3 } };
    assert(o.mp->in.x + o.mp->in.y + o.mp->z == 42);
    assert(o.m.in.x + o.m.in.y + o.m.z == 6);
    o.mp->in.y = 30;
    assert(m0.in.y == 30);
    return 0;
}

#include <assert.h>
struct Item { int k; int v[3]; };
struct Big { int tag; struct Item items[2]; int tail; };
int main(void) {
    struct Big b = { .tag = 5, .items = { { 1, { 10, 20 } } } };
    assert(b.tag == 5);
    assert(b.items[0].k == 1 && b.items[0].v[0] == 10 && b.items[0].v[1] == 20 && b.items[0].v[2] == 0);
    assert(b.items[1].k == 0 && b.items[1].v[0] == 0 && b.tail == 0);
    return 0;
}

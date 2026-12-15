#include <assert.h>
int main(void) {
    // == binds tighter than &
    assert((3 & 1 == 1) == 1);
    // + binds tighter than <<
    assert((1 << 2 + 1) == 8);
    // *p++ vs (*p)++
    int a[2] = { 10, 20 };
    int *p = a;
    assert(*p++ == 10 && *p == 20);
    assert((*p)++ == 20 && a[1] == 21);
    assert(2 + 3 * 4 == 14);
    assert((1 || 0 && 0) == 1);
    return 0;
}

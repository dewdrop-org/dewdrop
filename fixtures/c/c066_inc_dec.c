#include <assert.h>
struct Counter { int n; };
int main(void) {
    int x = 10;
    assert(x++ == 10 && x == 11);
    assert(++x == 12 && x == 12);
    assert(x-- == 12 && x == 11);
    assert(--x == 10 && x == 10);
    int arr[3] = {100, 200, 300};
    int *p = arr;
    assert(*p++ == 100 && *p == 200);
    assert(*++p == 300);
    assert(*--p == 200);
    struct Counter c = { 5 };
    assert(c.n++ == 5 && ++c.n == 7);
    return 0;
}

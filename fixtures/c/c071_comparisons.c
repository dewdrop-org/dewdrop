#include <assert.h>
int main(void) {
    assert((-1 < 1) == 1 && (-1 > 1) == 0);
    assert((1u < 2u) == 1 && (2u <= 2u) == 1 && (3u >= 2u) == 1);
    assert((1.5 < 2.5) == 1 && (2.5 >= 2.5) == 1 && (1.5 != 2.5) == 1);
    assert((1.5f < 2.5f) == 1 && (2.5f == 2.5f) == 1);
    int a[2];
    assert((&a[0] < &a[1]) == 1 && (&a[1] > &a[0]) == 1);
    return 0;
}

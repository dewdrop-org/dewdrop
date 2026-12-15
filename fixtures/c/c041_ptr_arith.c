#include <assert.h>
#include <stddef.h>
int main(void) {
    int a[6] = {10, 20, 30, 40, 50, 60};
    int *p = a + 1;
    int *q = 4 + a;
    assert(*p == 20);
    assert(*q == 50);
    assert(q - p == 3);
    assert(p - q == -3);
    assert(p < q && q > p && p <= p && q >= p);
    assert(*(q - 2) == 30);
    return 0;
}

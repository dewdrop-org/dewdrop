#include <assert.h>
static int sum_restrict(const int *restrict a, const int *restrict b, int n) {
    int s = 0;
    for (int i = 0; i < n; i++) s += a[i] + b[i];
    return s;
}
int main(void) {
    volatile int v = 10;
    v = v + 5;
    const int c = 27;
    const int *p = &c;
    int a[3] = {1, 2, 3};
    int b[3] = {4, 5, 6};
    assert(v + *p == 42);
    assert(sum_restrict(a, b, 3) == 21);
    return 0;
}

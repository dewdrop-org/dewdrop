#include <assert.h>
static int idx_calls = 0;
static int *pick(int *arr, int i) { idx_calls++; return &arr[i]; }
int main(void) {
    int a[2] = { 10, 20 };
    *pick(a, 0) += 5;
    assert(idx_calls == 1 && a[0] == 15);
    int x = 20;
    x -= 4;  assert(x == 16);
    x *= 3;  assert(x == 48);
    x /= 4;  assert(x == 12);
    x %= 5;  assert(x == 2);
    x <<= 4; assert(x == 32);
    x >>= 1; assert(x == 16);
    x |= 5;  assert(x == 21);
    x &= 7;  assert(x == 5);
    x ^= 3;  assert(x == 6);
    return 0;
}

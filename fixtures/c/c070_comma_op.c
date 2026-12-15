#include <assert.h>
int main(void) {
    int a = 0, b = 0;
    int r = (a = 10, b = a + 5, a + b + 17);
    assert(a == 10 && b == 15 && r == 42);
    int s = 0;
    for (int i = 0, j = 10; i < j; i++, j--) s += (j - i);
    assert(s == 30);
    return 0;
}

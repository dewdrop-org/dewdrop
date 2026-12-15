#include <assert.h>
static int add(int a, int b) { return a + b; }
static int sub(int a, int b) { return a - b; }
static int apply(int (*fn)(int, int), int x, int y) { return fn(x, y); }
int main(void) {
    int (*fp)(int, int) = add;
    assert(fp(20, 22) == 42);
    assert((*fp)(10, 5) == 15);
    fp = &sub;
    assert(apply(fp, 50, 8) == 42);
    return 0;
}

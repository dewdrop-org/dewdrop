#include <assert.h>
static int mul2(int a, int b) { return a * b; }
static int add2(int a, int b) { return a + b; }
static int (*pick_op(int which))(int, int) {
    return which ? mul2 : add2;
}
int main(void) {
    assert(pick_op(0)(20, 22) == 42);
    assert(pick_op(1)(6, 7) == 42);
    return 0;
}

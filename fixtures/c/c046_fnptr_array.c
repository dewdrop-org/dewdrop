#include <assert.h>
static int op_add(int a, int b) { return a + b; }
static int op_sub(int a, int b) { return a - b; }
static int op_mul(int a, int b) { return a * b; }
static int op_div(int a, int b) { return a / b; }
int main(void) {
    int (*ops[4])(int, int) = { op_add, op_sub, op_mul, op_div };
    assert(ops[0](10, 5) == 15);
    assert(ops[1](10, 5) == 5);
    assert(ops[2](10, 5) == 50);
    assert(ops[3](10, 5) == 2);
    return 0;
}

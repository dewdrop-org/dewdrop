#include <assert.h>
typedef int MyInt;
typedef int (*BinOp)(int, int);
typedef struct { MyInt x; MyInt y; } Pair;
static int add_p(int a, int b) { return a + b; }
int main(void) {
    MyInt a = 12;
    Pair p = { .x = 10, .y = 20 };
    BinOp op = add_p;
    assert(op(a, p.x + p.y) == 42);
    {
        int MyInt = 99;
        assert(MyInt == 99);
    }
    MyInt b = 42;
    assert(b == 42);
    return 0;
}

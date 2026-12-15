#include <assert.h>
struct Box { int a; double b; int arr[4]; };
int main(void) {
    struct Box b1 = { 7, 3.5, {1, 2, 3, 4} };
    struct Box b2 = b1;
    b1.a = 99;
    b1.arr[2] = 88;
    assert(b2.a == 7);
    assert(b2.b == 3.5);
    assert(b2.arr[0] == 1 && b2.arr[2] == 3 && b2.arr[3] == 4);
    return 0;
}

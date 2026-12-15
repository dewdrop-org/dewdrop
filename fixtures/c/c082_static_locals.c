#include <assert.h>
static int next_a(void) {
    static int c = 10;
    c += 5;
    return c;
}
static int next_b(void) {
    static int c = 100;
    c -= 1;
    return c;
}
int main(void) {
    assert(next_a() == 15);
    assert(next_b() == 99);
    assert(next_a() == 20);
    assert(next_b() == 98);
    assert(next_a() == 25);
    return 0;
}

#include <assert.h>
struct Small { int a; int b; };
static struct Small make_small(int a, int b) {
    struct Small s = { a, b };
    return s;
}
static int sum_small(struct Small s) { return s.a + s.b; }
int main(void) {
    struct Small s = make_small(17, 25);
    assert(sum_small(s) == 42);
    return 0;
}

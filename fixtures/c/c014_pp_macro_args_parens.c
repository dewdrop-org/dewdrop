#include <assert.h>
#define FIRST(a, b) (a)
#define SECOND(a, b) (b)
static int pair_sum(int x, int y) { return x + y; }
int main(void) {
    int v1 = FIRST(pair_sum(10, 12), 99);
    int v2 = SECOND(99, pair_sum(15, 5));
    assert(v1 + v2 == 42);
    return 0;
}

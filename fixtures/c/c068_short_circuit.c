#include <assert.h>
static int hits = 0;
static int touch(int v) { hits++; return v; }
int main(void) {
    int r1 = (0 && touch(1));
    int r2 = (5 || touch(0));
    assert(r1 == 0 && r2 == 1 && hits == 0);
    int r3 = (7 && touch(99));
    int r4 = (0 || touch(42));
    assert(r3 == 1 && r4 == 1 && hits == 2);
    int r5 = (0 || touch(0));
    assert(r5 == 0 && hits == 3);
    return 0;
}

#include <assert.h>
static int sw(int k) {
    int r = 0;
    switch (k) {
    case -1: r = 100; break;
    case 0:
    case 1: r += 10; // fallthrough
    case 2: r += 5; break;
    default: r = 999; break;
    case 1000: r = 42; break;
    }
    return r;
}
int main(void) {
    assert(sw(-1) == 100);
    assert(sw(0) == 15);
    assert(sw(1) == 15);
    assert(sw(2) == 5);
    assert(sw(1000) == 42);
    assert(sw(77) == 999);
    return 0;
}

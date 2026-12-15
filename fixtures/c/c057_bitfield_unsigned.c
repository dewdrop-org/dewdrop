#include <assert.h>
struct Flags {
    unsigned int a : 1;
    unsigned int b : 3;
    unsigned int c : 5;
    unsigned int d : 7;
};
int main(void) {
    struct Flags f = { 0 };
    f.a = 3;   // masked to 1
    f.b = 13;  // masked to 5
    f.c = 29;
    f.d = 100;
    assert(f.a == 1);
    assert(f.b == 5);
    assert(f.c == 29);
    assert(f.d == 100);
    f.b += 4;  // (5+4)&7 == 1
    assert(f.b == 1);
    return 0;
}

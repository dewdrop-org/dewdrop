#include <assert.h>
struct SignedBF {
    int a : 4;
    int b : 5;
    int c : 3;
};
int main(void) {
    struct SignedBF s;
    s.a = -5;
    s.b = -16;
    s.c = 3;
    assert(s.a == -5);
    assert(s.b == -16);
    assert(s.c == 3);
    s.c = -4;
    assert(s.c == -4);
    s.a = 7;
    assert(s.a == 7);
    return 0;
}

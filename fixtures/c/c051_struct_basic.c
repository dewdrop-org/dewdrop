#include <assert.h>
struct S { char a; int b; short c; long long d; };
int main(void) {
    struct S s;
    s.a = 3;
    s.b = 1000;
    s.c = -5;
    s.d = 10000000000LL;
    struct S *p = &s;
    assert(p->a == 3);
    assert(p->b == 1000);
    assert(p->c == -5);
    assert(p->d == 10000000000LL);
    return 0;
}

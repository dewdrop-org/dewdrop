#include <assert.h>
struct Med16 { long long a; long long b; };
struct Big32 { long long a; long long b; long long c; long long d; };
static struct Med16 add_med(struct Med16 x, struct Med16 y) {
    struct Med16 r = { x.a + y.a, x.b + y.b };
    return r;
}
static struct Big32 scale_big(struct Big32 x, long long k) {
    struct Big32 r = { x.a * k, x.b * k, x.c * k, x.d * k };
    return r;
}
int main(void) {
    struct Med16 m = add_med((struct Med16){10, 20}, (struct Med16){5, 7});
    assert(m.a == 15 && m.b == 27);
    struct Big32 b = scale_big((struct Big32){1, 2, 3, 4}, 10);
    assert(b.a == 10 && b.b == 20 && b.c == 30 && b.d == 40);
    return 0;
}

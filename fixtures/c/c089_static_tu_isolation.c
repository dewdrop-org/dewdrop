// EXTRA: c089_static_tu_b.c
#include <assert.h>
static int secret_val = 10;
static int secret_fn(int x) { return x + secret_val; }
extern int c089_from_b(int x);
int main(void) {
    assert(secret_fn(2) == 12);
    assert(c089_from_b(0) == 30);
    assert(secret_fn(2) + c089_from_b(0) == 42);
    return 0;
}

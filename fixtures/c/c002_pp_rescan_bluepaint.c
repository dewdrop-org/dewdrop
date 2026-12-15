#include <assert.h>
#define SELF (SELF_VAL)
#define SELF_VAL 11
#define LOOP_A LOOP_B
#define LOOP_B LOOP_A
#define WRAP(x) (1 + (x))
#define APPLY(f, v) f(v)
static int LOOP_A(void) { return 19; }
static int rec_fn(int x) { return x * 2; }
#define rec_fn(x) (rec_fn(x) + 1)
int main(void) {
    assert(SELF == 11);
    assert(LOOP_A() == 19);
    assert(APPLY(WRAP, 41) == 42);
    assert(rec_fn(5) == 11);
    return 0;
}

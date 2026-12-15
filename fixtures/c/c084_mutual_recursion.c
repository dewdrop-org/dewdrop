#include <assert.h>
static int is_odd(int n);
static int is_even(int n) { return n == 0 ? 1 : is_odd(n - 1); }
static int is_odd(int n) { return n == 0 ? 0 : is_even(n - 1); }
int main(void) {
    assert(is_even(0) == 1 && is_odd(0) == 0);
    assert(is_even(42) == 1 && is_odd(42) == 0);
    assert(is_even(301) == 0 && is_odd(301) == 1);
    return 0;
}

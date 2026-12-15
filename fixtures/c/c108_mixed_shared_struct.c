// MODE: dew-build
// EXTRA: c108_mixed_shared_struct_lib.dew
#include <assert.h>
struct SharedPair { int a; int b; };
extern int dew_swap_and_bump(struct SharedPair *p);
int main(void) {
    struct SharedPair sp = { 10, 29 };
    int old_sum = dew_swap_and_bump(&sp);
    assert(old_sum == 39);
    assert(sp.a == 30 && sp.b == 12);
    assert(sp.a + sp.b == 42);
    return 0;
}

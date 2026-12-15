// MODE: dew-cc
// EXTRA: c110_mixed_dew_cc_lib.dew
#include <assert.h>
extern int dew_cc_helper(int a, int b);
int main(void) {
    assert(dew_cc_helper(5, 8) == 42);
    return 0;
}

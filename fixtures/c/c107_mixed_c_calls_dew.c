// MODE: dew-build
// EXTRA: c107_mixed_c_calls_dew_lib.dew
#include <assert.h>
extern int dew_triple_plus(int x, int y);
int main(void) {
    assert(dew_triple_plus(12, 6) == 42);
    return 0;
}

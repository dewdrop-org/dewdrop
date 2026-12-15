#include <assert.h>
#include <stdint.h>
#include <math.h>
int main(void) {
    assert((int)3.9 == 3);
    assert((int)-3.9 == -3);
    assert((unsigned int)4000000000.0 == 4000000000u);
    assert((int64_t)-1e12 == -1000000000000LL);
    uint64_t big = 1ULL << 63;
    double dbig = (double)big;
    assert(dbig > 9.0e18 && dbig < 9.5e18);
    assert((uint64_t)dbig == big);
    float f = (float)(-42);
    assert(fabsf(f + 42.0f) < 1e-6f);
    return 0;
}

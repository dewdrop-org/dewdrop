#include <assert.h>
#include <stdlib.h>
#include <math.h>
int main(void) {
    char *end = NULL;
    assert(fabs(atof("  -3.25e2") + 325.0) < 1e-9);
    assert(fabs(strtod("1.5e-3x", &end) - 0.0015) < 1e-12 && *end == 'x');
    assert(fabsf(strtof("6.25f", &end) - 6.25f) < 1e-6f && *end == 'f');
    return 0;
}

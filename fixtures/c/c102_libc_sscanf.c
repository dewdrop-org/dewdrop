#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <math.h>
int main(void) {
    int a = 0; unsigned int u = 0; long lx = 0; double d = 0.0;
    char w[32]; int pos = 0;
    int got = sscanf("  -42 0x1a 3.5 hello!", "%d %x %lf %s%n", &a, &u, &d, w, &pos);
    assert(got == 4);
    assert(a == -42 && u == 26u && fabs(d - 3.5) < 1e-9);
    assert(strcmp(w, "hello!") == 0 && pos > 0);
    assert(sscanf("1234567", "%ld", &lx) == 1 && lx == 1234567L);
    return 0;
}

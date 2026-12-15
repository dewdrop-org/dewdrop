#include <assert.h>
int main(void) {
    double z = 0.0;
    double nz = -0.0;
    double inf = 1.0 / z;
    double ninf = -1.0 / z;
    double nanv = z / z;
    assert(z == nz);
    assert(inf > 1e300);
    assert(ninf < -1e300);
    assert(inf != ninf);
    assert(nanv != nanv);
    assert(!(nanv == nanv));
    assert(!(nanv < 0.0));
    assert(!(nanv > 0.0));
    assert(!(nanv <= 0.0));
    assert(!(nanv >= 0.0));
    return 0;
}

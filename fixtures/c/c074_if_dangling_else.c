#include <assert.h>
static int classify(int a, int b) {
    int r = 0;
    if (a)
        if (b)
            r = 1;
        else
            r = 2;
    return r;
}
int main(void) {
    assert(classify(0, 0) == 0);
    assert(classify(0, 1) == 0);
    assert(classify(1, 0) == 2);
    assert(classify(1, 1) == 1);
    return 0;
}

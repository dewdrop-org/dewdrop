#include <assert.h>
int main(void) {
    int a[5] = {5, 10, 15, 20, 25};
    assert(a[3] == 20);
    assert(3[a] == 20);
    int *mid = &a[3];
    assert(mid[-2] == 10);
    assert((-1)[mid] == 15);
    return 0;
}

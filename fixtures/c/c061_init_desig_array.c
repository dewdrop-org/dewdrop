#include <assert.h>
int main(void) {
    int a[6] = { [4] = 40, [1] = 10, 20 };
    assert(a[0] == 0 && a[1] == 10 && a[2] == 20 && a[3] == 0 && a[4] == 40 && a[5] == 0);
    return 0;
}

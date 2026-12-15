#include <assert.h>
static int sum_down(int n) {
    if (n <= 0) return 0;
    return n + sum_down(n - 1);
}
int main(void) {
    // 400 frames exceeds Dew's default 256-frame checked recursion limit
    assert(sum_down(400) == 80200);
    return 0;
}

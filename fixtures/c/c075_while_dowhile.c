#include <assert.h>
int main(void) {
    int n = 0, w = 0;
    while (n > 0) { w++; n--; }
    assert(w == 0);
    int d = 0;
    do { d++; } while (n > 0);
    assert(d == 1);
    int sum = 0, i = 1;
    do { sum += i; i++; } while (i <= 10);
    assert(sum == 55);
    return 0;
}

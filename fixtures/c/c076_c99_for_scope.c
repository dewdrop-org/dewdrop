#include <assert.h>
int main(void) {
    int i = 99;
    int sum = 0;
    for (int i = 1; i <= 5; i++) sum += i;
    assert(sum == 15);
    assert(i == 99);
    for (int a = 0, b = 10; a < 5; a++, b -= 2) sum += (a + b);
    assert(sum == 15 + 40);
    return 0;
}

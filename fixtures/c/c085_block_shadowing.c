#include <assert.h>
static int test_shadow(int x) {
    int sum = x;
    {
        int x = 10;
        sum += x;
        {
            int x = 20;
            sum += x;
        }
        sum += x;
    }
    return sum + x;
}
int main(void) {
    assert(test_shadow(1) == 1 + 10 + 20 + 10 + 1);
    return 0;
}

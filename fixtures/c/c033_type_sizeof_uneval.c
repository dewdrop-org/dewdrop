#include <assert.h>
#include <stddef.h>
static int side_calls = 0;
static int bump(void) { side_calls++; return 9; }
int main(void) {
    int x = 5;
    size_t s1 = sizeof(x++);
    size_t s2 = sizeof(bump());
    size_t s3 = sizeof(double);
    int arr[7];
    assert(s1 == 4);
    assert(s2 == 4);
    assert(s3 == 8);
    assert(sizeof(arr) == 28);
    assert(x == 5);
    assert(side_calls == 0);
    return 0;
}

#include <assert.h>
struct Pt { int x; int y; };
static int dot(struct Pt a, struct Pt b) { return a.x * b.x + a.y * b.y; }
int main(void) {
    assert(dot((struct Pt){ .x = 3, .y = 4 }, (struct Pt){ 6, 6 }) == 42);
    int *p = &(int){ 30 };
    *p += 12;
    assert(*p == 42);
    int *arr = (int[]){ 1, 2, 3, 4 };
    assert(arr[0] + arr[3] == 5);
    return 0;
}

#include <assert.h>
struct Node { int id; long long val; };
int main(void) {
    struct Node arr[4] = {
        {1, 100}, {2, 200}, {3, 300}, {4, 400}
    };
    struct Node *p = arr;
    long long sum = 0;
    for (int i = 0; i < 4; i++) {
        sum += p->val;
        p++;
    }
    assert(sum == 1000);
    long long *vp = &arr[2].val;
    *vp = 999;
    assert(arr[2].val == 999);
    return 0;
}

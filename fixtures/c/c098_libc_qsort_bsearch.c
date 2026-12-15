#include <assert.h>
#include <stdlib.h>
struct Rec { int key; int payload; };
static int cmp_rec(const void *a, const void *b) {
    const struct Rec *ra = (const struct Rec *)a;
    const struct Rec *rb = (const struct Rec *)b;
    return (ra->key > rb->key) - (ra->key < rb->key);
}
static int cmp_desc(const void *a, const void *b) {
    int va = *(const int *)a, vb = *(const int *)b;
    return (vb > va) - (vb < va);
}
int main(void) {
    struct Rec recs[6] = { {30, 3}, {10, 1}, {50, 5}, {20, 2}, {40, 4}, {5, 0} };
    qsort(recs, 6, sizeof(struct Rec), cmp_rec);
    assert(recs[0].key == 5 && recs[5].key == 50);
    struct Rec needle = { 30, 0 };
    struct Rec *found = (struct Rec *)bsearch(&needle, recs, 6, sizeof(struct Rec), cmp_rec);
    assert(found != NULL && found->payload == 3);
    needle.key = 99;
    assert(bsearch(&needle, recs, 6, sizeof(struct Rec), cmp_rec) == NULL);
    int nums[5] = { 1, 5, 3, 2, 4 };
    qsort(nums, 5, sizeof(int), cmp_desc);
    assert(nums[0] == 5 && nums[1] == 4 && nums[4] == 1);
    return 0;
}

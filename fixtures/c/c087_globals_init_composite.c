#include <assert.h>
struct Pair { int k; int v; };
static int g_nums[4] = { 10, 20, 30, 40 };
static struct Pair g_pairs[2] = { { 1, 11 }, { 2, 22 } };
int main(void) {
    assert(g_nums[0] + g_nums[3] == 50);
    assert(g_pairs[0].k == 1 && g_pairs[0].v == 11);
    assert(g_pairs[1].k == 2 && g_pairs[1].v == 22);
    return 0;
}

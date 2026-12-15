#include <assert.h>
#include <string.h>
static int g_arr[5] = { 10, 20, 30, 40, 50 };
static int *g_ptr = &g_arr[2];
static const char *g_names[2] = { "alpha", "beta" };
static int mul3(int x) { return x * 3; }
static int (*g_fn)(int) = mul3;
struct Entry { const char *name; int *p; int (*fn)(int); };
static struct Entry g_entry = { "gamma", &g_arr[4], mul3 };
int main(void) {
    assert(*g_ptr == 30);
    assert(strcmp(g_names[0], "alpha") == 0 && strcmp(g_names[1], "beta") == 0);
    assert(g_fn(14) == 42);
    assert(strcmp(g_entry.name, "gamma") == 0);
    assert(*g_entry.p == 50);
    assert(g_entry.fn(7) == 21);
    return 0;
}

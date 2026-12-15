#include <assert.h>
#define FLAG 1
#ifdef FLAG
static int v1 = 10;
#else
static int v1 = 0;
#endif
#undef FLAG
#ifndef FLAG
static int v2 = 20;
#else
static int v2 = 0;
#endif
#define FLAG 12
int main(void) {
    assert(v1 + v2 + FLAG == 42);
    return 0;
}

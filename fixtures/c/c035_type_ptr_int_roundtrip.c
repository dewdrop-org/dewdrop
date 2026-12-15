#include <assert.h>
#include <stdint.h>
#include <stddef.h>
int main(void) {
    int x = 42;
    void *vp = &x;
    uintptr_t u = (uintptr_t)vp;
    int *ip = (int *)(void *)u;
    assert(*ip == 42);
    int *np = NULL;
    assert(np == 0);
    assert(!np);
    return 0;
}

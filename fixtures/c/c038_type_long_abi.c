#include <assert.h>
#include <stddef.h>
int main(void) {
#if defined(__LP64__)
    assert(sizeof(long) == 8);
    assert(sizeof(unsigned long) == 8);
#else
    assert(sizeof(long) == 4);
    assert(sizeof(unsigned long) == 4);
#endif
    assert(sizeof(size_t) == sizeof(void *));
    assert(sizeof(ptrdiff_t) == sizeof(void *));
    return 0;
}

#include <assert.h>
#include <stdlib.h>
#include <stdint.h>
int main(void) {
    size_t aligns[] = { 16, 32, 64, 256, 4096 };
    for (int i = 0; i < 5; i++) {
        void *p = aligned_alloc(aligns[i], aligns[i]);
        assert(p != NULL);
        assert(((uintptr_t)p & (aligns[i] - 1)) == 0);
        free(p);
        void *q = NULL;
        assert(posix_memalign(&q, aligns[i], 128) == 0);
        assert(q != NULL && (((uintptr_t)q & (aligns[i] - 1)) == 0));
        free(q);
    }
    return 0;
}

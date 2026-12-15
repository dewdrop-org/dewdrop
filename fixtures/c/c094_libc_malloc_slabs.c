#include <assert.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
int main(void) {
    size_t sizes[] = { 1, 7, 16, 24, 33, 64, 127, 256, 513, 1024, 2048, 4096, 16384 };
    int n = (int)(sizeof(sizes) / sizeof(sizes[0]));
    unsigned char *ptrs[16];
    for (int i = 0; i < n; i++) {
        ptrs[i] = (unsigned char *)malloc(sizes[i]);
        assert(ptrs[i] != NULL);
        assert(((uintptr_t)ptrs[i] & 15u) == 0);
        memset(ptrs[i], (unsigned char)(i + 1), sizes[i]);
    }
    for (int i = 0; i < n; i++) {
        for (size_t j = 0; j < sizes[i]; j++) assert(ptrs[i][j] == (unsigned char)(i + 1));
    }
    unsigned char *z = (unsigned char *)calloc(128, 4);
    assert(z != NULL);
    for (int i = 0; i < 512; i++) assert(z[i] == 0);
    z[0] = 0xAA; z[511] = 0x55;
    z = (unsigned char *)realloc(z, 4096);
    assert(z != NULL && z[0] == 0xAA && z[511] == 0x55);
    free(z);
    for (int i = 0; i < n; i++) free(ptrs[i]);
    free(NULL);
    return 0;
}

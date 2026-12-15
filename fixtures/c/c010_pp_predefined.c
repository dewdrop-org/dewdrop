#include <assert.h>
int main(void) {
    assert(__STDC__ == 1);
    assert(__STDC_VERSION__ == 199901L);
    assert(__DEWDROP__ == 1);
#if defined(__x86_64__) || defined(__aarch64__) || defined(__riscv) || defined(__wasm32__)
    int has_arch = 1;
#else
    int has_arch = 0;
#endif
    assert(has_arch == 1);
#if defined(__wasm32__)
    assert(sizeof(void *) == 4);
#else
    assert(sizeof(void *) == 8);
#endif
    return 0;
}

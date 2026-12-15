#include <assert.h>
#include <stdint.h>
_Static_assert(sizeof(int32_t) == 4, "int32 must be 4 bytes");
_Static_assert(sizeof(int64_t) == 8, "int64 must be 8 bytes");
_Static_assert(_Alignof(int32_t) == 4, "int32 align 4");
struct Aligned { char c; int64_t x; };
_Static_assert(sizeof(struct Aligned) == 16, "Aligned size 16");
int main(void) {
    _Static_assert(_Alignof(char) == 1, "char align 1");
    assert(_Alignof(short) == 2);
    assert(_Alignof(int) == 4);
    assert(_Alignof(double) == 8);
    return 0;
}

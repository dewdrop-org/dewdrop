#include <assert.h>
#include <stdint.h>
union F32Bits { float f; uint32_t u; uint8_t b[4]; };
union F64Bits { double d; uint64_t u; };
int main(void) {
    union F32Bits x;
    x.f = 1.0f;
    assert(x.u == 0x3F800000u);
    assert(x.b[3] == 0x3Fu && x.b[2] == 0x80u && x.b[1] == 0 && x.b[0] == 0);
    union F64Bits y;
    y.d = -2.0;
    assert(y.u == 0xC000000000000000ULL);
    assert(sizeof(union F32Bits) == 4);
    assert(sizeof(union F64Bits) == 8);
    return 0;
}

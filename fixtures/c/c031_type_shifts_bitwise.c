#include <assert.h>
#include <stdint.h>
int main(void) {
    int32_t neg = -16;
    assert((neg >> 2) == -4);
    uint32_t uneg = 0xFFFFFFF0u;
    assert((uneg >> 2) == 0x3FFFFFFCu);
    uint64_t u64 = 1ULL << 40;
    assert((u64 >> 40) == 1ULL);
    int64_t s64 = -1024LL;
    assert((s64 >> 3) == -128LL);
    assert((0xF0u & 0x3Cu) == 0x30u);
    assert((0xF0u | 0x0Fu) == 0xFFu);
    assert((0xAAu ^ 0xFFu) == 0x55u);
    assert((uint8_t)(~0x55u) == 0xAAu);
    return 0;
}

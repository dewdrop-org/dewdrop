#include <assert.h>
#include <stddef.h>
#include <stdint.h>
struct Layout {
    uint8_t a;
    uint32_t b;
    uint16_t c;
    uint64_t d;
};
int main(void) {
    assert(offsetof(struct Layout, a) == 0);
    assert(offsetof(struct Layout, b) == 4);
    assert(offsetof(struct Layout, c) == 8);
    assert(offsetof(struct Layout, d) == 16);
    assert(sizeof(struct Layout) == 24);
    return 0;
}

#include <assert.h>
#include <stdint.h>
int main(void) {
    uint32_t x = 0x123456FFu;
    assert((uint8_t)x == 0xFFu);
    assert((int8_t)x == -1);
    assert((uint16_t)x == 0x56FFu);
    uint32_t y = 0x00008000u;
    assert((int16_t)y == -32768);
    return 0;
}

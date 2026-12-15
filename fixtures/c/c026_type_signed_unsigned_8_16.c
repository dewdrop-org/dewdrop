#include <assert.h>
#include <stdint.h>
int main(void) {
    int8_t s8 = -10;
    uint8_t u8 = 250;
    int16_t s16 = -1000;
    uint16_t u16 = 65000;
    assert((int)s8 == -10);
    assert((int)u8 == 250);
    assert(s8 + u8 == 240);
    assert((int)s16 == -1000);
    assert((int)u16 == 65000);
    uint8_t w = (uint8_t)(u8 + 10u);
    assert(w == 4);
    int8_t sw = (int8_t)(-128);
    assert(sw < 0);
    return 0;
}

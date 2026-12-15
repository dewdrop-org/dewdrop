#include <assert.h>
int main(void) {
    assert(0 == 0);
    assert(0755 == 493);
    assert(0x2A == 42);
    assert(0XdeadBEEFu == 3735928559u);
    assert(0b101010 == 42);
    assert(0B11110000 == 240);
    return 0;
}

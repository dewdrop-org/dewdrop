#include <stdint.h>

uint32_t imported_increment(uint32_t value) __asm__("math.increment");

uint32_t imported_increment(uint32_t value) {
    return value + 2;
}

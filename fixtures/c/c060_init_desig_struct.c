#include <assert.h>
struct Vec3 { int x; int y; int z; };
int main(void) {
    struct Vec3 v = { .z = 30, .x = 12 };
    assert(v.x == 12 && v.y == 0 && v.z == 30);
    struct Vec3 v2 = { .y = 7, 35 }; // .z gets 35
    assert(v2.x == 0 && v2.y == 7 && v2.z == 35);
    return 0;
}

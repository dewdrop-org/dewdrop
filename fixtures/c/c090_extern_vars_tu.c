// EXTRA: c090_extern_tu_b.c
#include <assert.h>
extern int c090_shared;
extern int c090_arr[3];
extern void c090_bump(int d);
int main(void) {
    assert(c090_shared == 17);
    c090_bump(0);
    assert(c090_arr[0] + c090_arr[1] + c090_arr[2] == 25);
    assert(c090_shared + c090_arr[0] + c090_arr[1] + c090_arr[2] == 42);
    return 0;
}

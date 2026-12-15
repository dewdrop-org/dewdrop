#include <assert.h>
int g_tentative;
int g_tentative;
static int g_bss_arr[16];
static struct { int a; double b; } g_bss_st;
int main(void) {
    assert(g_tentative == 0);
    for (int i = 0; i < 16; i++) assert(g_bss_arr[i] == 0);
    assert(g_bss_st.a == 0 && g_bss_st.b == 0.0);
    g_tentative = 42;
    assert(g_tentative == 42);
    return 0;
}

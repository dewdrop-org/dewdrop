#include <assert.h>
#include <string.h>
int main(void) {
    int a = 84;
    int b = 2;
    int c = a//*comment*/b;
    /b;
    assert(c == 42);
    const char *s = "not // a /* comment */";
    assert(strlen(s) == 22);
    int /* mid */ x = 10 /* + 99 */ + 32;
    assert(x == 42);
    return 0;
}

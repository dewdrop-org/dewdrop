#include <assert.h>
#include <string.h>
#define STR(x) #x
#define XSTR(x) STR(x)
#define GREET hello
int main(void) {
    assert(strcmp(STR(abc), "abc") == 0);
    assert(strcmp(STR(a   +   b), "a + b") == 0);
    assert(strcmp(STR("quoted"), "\"quoted\"") == 0);
    assert(strcmp(STR(GREET), "GREET") == 0);
    assert(strcmp(XSTR(GREET), "hello") == 0);
    return 0;
}

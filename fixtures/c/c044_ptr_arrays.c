#include <assert.h>
#include <string.h>
int main(void) {
    const char *words[] = {"one", "two", "three"};
    const char **pp = words;
    assert(strcmp(pp[0], "one") == 0);
    assert(strcmp(*(pp + 1), "two") == 0);
    assert(pp[2][1] == 'h');
    pp++;
    assert((*pp)[2] == 'o');
    return 0;
}

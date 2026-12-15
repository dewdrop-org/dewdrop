#include <assert.h>
#include <string.h>
int main(void) {
    const char *s = "Dew" "drop" " " "C99!";
    assert(strcmp(s, "Dewdrop C99!") == 0);
    assert(strlen(s) == 12);
    assert(s[12] == '\0');
    assert(sizeof("abc" "de") == 6);
    return 0;
}

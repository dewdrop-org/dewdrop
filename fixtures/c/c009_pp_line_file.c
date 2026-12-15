#include <assert.h>
#include <string.h>
int main(void) {
#line 500 "virtual_file.c"
    int ln = __LINE__;
    const char *fn = __FILE__;
    assert(ln == 500);
    assert(strcmp(fn, "virtual_file.c") == 0);
    return 0;
}

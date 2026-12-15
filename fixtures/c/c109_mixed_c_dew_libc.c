// MODE: dew-build
// EXTRA: c109_mixed_c_dew_libc_lib.dew
#include <assert.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
extern int dew_combine(int len, int sum);
int main(void) {
    char *buf = (char *)malloc(64);
    assert(buf != NULL);
    snprintf(buf, 64, "dew");
    int len = (int)strlen(buf);
    free(buf);
    assert(dew_combine(len, 12) == 42);
    return 0;
}

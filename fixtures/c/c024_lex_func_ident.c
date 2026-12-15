#include <assert.h>
#include <string.h>
static const char *helper_name(void) { return __func__; }
int main(void) {
    assert(strcmp(__func__, "main") == 0);
    assert(strcmp(helper_name(), "helper_name") == 0);
    return 0;
}

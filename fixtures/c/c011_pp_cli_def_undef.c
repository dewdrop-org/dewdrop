// CFLAGS: -DCLI_NUM=17 -DCLI_FLAG -UDROPPED_MACRO -Ifixtures/c/inc
#include <assert.h>
#include "cli_inc.h"
#ifdef DROPPED_MACRO
#error "DROPPED_MACRO should not be defined"
#endif
int main(void) {
    assert(CLI_NUM == 17);
    assert(CLI_FLAG == 1);
    assert(FROM_CLI_INC == 25);
    assert(CLI_NUM + FROM_CLI_INC == 42);
    return 0;
}

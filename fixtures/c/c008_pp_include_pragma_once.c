#include <assert.h>
#include "inc/hdr_once.h"
#include "inc/hdr_once.h"
int main(void) {
    assert(hdr_once_counter_val() + NESTED_CONST == 42);
    return 0;
}

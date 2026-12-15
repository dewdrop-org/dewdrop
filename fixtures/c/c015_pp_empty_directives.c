#include <assert.h>
#
  #  define INDENTED_VAL 42
#if 0
  this is skipped @@@ $$$ unclosed "string
  #ifdef NESTED_SKIPPED
  #endif
#endif
int main(void) {
    assert(INDENTED_VAL == 42);
    return 0;
}

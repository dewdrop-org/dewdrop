#include <stdint.h>

extern int64_t ws_core__reexported_add(int64_t a, int64_t b);
extern int64_t ws_core__bs_generated_scale(int64_t x);

int64_t c_call_ws(int64_t x) {
    return ws_core__reexported_add(x, 10) + ws_core__bs_generated_scale(2);
}

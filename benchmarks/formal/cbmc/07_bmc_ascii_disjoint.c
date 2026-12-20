#include <assert.h>
#include <stdbool.h>
#include <stdint.h>

extern uint32_t nondet_u32(void);
extern uint64_t nondet_u64(void);
extern void __CPROVER_assume(_Bool cond);

static bool is_digit(uint32_t c) { return c >= 48u && c <= 57u; }
static bool is_letter(uint32_t c) { return (c >= 65u && c <= 90u) || (c >= 97u && c <= 122u); }

int main(void) {
    uint32_t ch = nondet_u32();
    __CPROVER_assume(ch <= 255u);
    assert(!(is_digit(ch) && is_letter(ch)));
    return 0;
}

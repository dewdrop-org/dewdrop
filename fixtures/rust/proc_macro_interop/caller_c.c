// 6-Language Proc-Macro Interop — C99 Side
#include <stdint.h>

struct __attribute__((repr_rust)) CWidget {
    uint8_t a;
    int64_t b;
    uint16_t c;
    uint8_t d;
};

extern uint32_t pm_field_count_Widget(void);
extern int64_t pm_sum_fields_Widget(const struct CWidget *w);
extern int64_t compute_base_doubled(int64_t x);
extern int64_t scale_by_7(int64_t x);

int64_t c_pm_check(uint8_t a, int64_t b, uint16_t c, uint8_t d) {
    struct CWidget w;
    w.a = a;
    w.b = b;
    w.c = c;
    w.d = d;
    return (int64_t)pm_field_count_Widget() + pm_sum_fields_Widget(&w) +
           compute_base_doubled(10) + scale_by_7(6);
}

#include <stdint.h>

extern uint32_t dd_mark(void);
extern uint32_t dd_restore(uint32_t);
extern uint32_t dd_array(void);
extern uint64_t dd_borrow_array(uint32_t);
extern uint32_t dd_view_push(uint64_t, uint32_t);
extern uint32_t dd_view_get(uint64_t, uint32_t);

uint32_t dh_mark_slots(void) { return dd_mark(); }
uint32_t dh_restore_slots(uint32_t mark) { return dd_restore(mark); }
uint32_t dh_new_slot(void) { return dd_array(); }
uint64_t dh_borrow_slot(uint32_t handle) { return dd_borrow_array(handle); }
uint32_t dh_push_word(uint64_t reference, uint32_t value) { return dd_view_push(reference, value); }
uint32_t dh_read_word(uint64_t reference, uint32_t index) { return dd_view_get(reference, index); }

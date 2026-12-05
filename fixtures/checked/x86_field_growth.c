// SysV ABI for the generated record kernel. Force the first store down the
// checked runtime's grow-on-write path, replacing the backing allocation.
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

static uint32_t initial[8] = {3, 5, 7, 11, 13, 17, 19};
static uint32_t grown[8];
static struct {
    uint32_t words, metadata[3];
    uint32_t *data;
} slot = {7, {0}, initial};

void *dd_slot_probe(uint32_t handle) {
    if (handle != 0) abort();
    return &slot;
}

uint32_t dd_set(uint32_t handle, uint32_t index, uint32_t value) {
    if (handle != 0 || index != slot.words || index != 7) abort();
    memcpy(grown, initial, 7 * sizeof(*grown));
    memset(initial, 0, sizeof(initial));
    slot.data = grown;
    slot.words = 8;
    return grown[index] = value;
}

uint32_t dd_get(uint32_t handle, uint32_t index) {
    if (handle != 0 || index >= slot.words) abort();
    return slot.data[index];
}

// Only the public fixture wrapper references these services.
void dd_mark(void) { abort(); }
void dd_object(void) { abort(); }
void dd_region(void) { abort(); }
void dd_restore(void) { abort(); }

extern uint32_t dw_disjoint_fields(uint32_t, uint32_t, uint32_t);
int main(void) {
    uint32_t expected = (((((23u ^ 3u) + 5u) ^ 7u) + 11u) ^ 13u) + 17u;
    return dw_disjoint_fields(0, 23, 29) != expected ||
           grown[6] != 29 || grown[7] != 23 || initial[6] != 0;
}

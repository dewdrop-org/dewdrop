#include <stdint.h>

typedef uint32_t (*callback)(uint32_t);
extern uint32_t dw_on_event(uint32_t);
extern uint32_t dd_bridge(callback entry, uint32_t input);

uint32_t dh_bridge_event(uint32_t input) {
    return dd_bridge(dw_on_event, input);
}

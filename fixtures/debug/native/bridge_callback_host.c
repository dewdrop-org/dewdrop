#include <stdint.h>

#if defined(_WIN32) && defined(__x86_64__)
#define DEW_ABI __attribute__((sysv_abi))
#else
#define DEW_ABI
#endif

typedef uint32_t (DEW_ABI *callback)(uint32_t);
extern DEW_ABI uint32_t dw_on_event(uint32_t);
extern DEW_ABI uint32_t dd_bridge(callback entry, uint32_t input);

DEW_ABI uint32_t dh_bridge_event(uint32_t input) {
    return dd_bridge(dw_on_event, input);
}

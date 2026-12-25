// Wave 5 cross-language C -> Dew contract interop fixture (C provider).
// Compiled together with `fixtures/formal/c_cbmc_interop_dew.dew`.

#include <cprover.h>
#include <stdint.h>

uint32_t c_bounded_divisor(uint32_t x)
__CPROVER_ensures(__CPROVER_return_value >= 1u && __CPROVER_return_value <= 63u)
__CPROVER_assigns()
{
    uint32_t r = x & 63u;
    if (r == 0u) {
        return 7u;
    }
    return r;
}

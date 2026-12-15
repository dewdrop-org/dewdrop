#include <assert.h>
#include <stdint.h>
int main(void) {
    uint32_t u32 = 0xFFFFFFFFu;
    u32 = u32 + 1u;
    assert(u32 == 0u);
    uint64_t u64 = 0xFFFFFFFFFFFFFFFFULL;
    u64 = u64 + 1ULL;
    assert(u64 == 0ULL);
    int32_t s32 = 2147483647;
    uint32_t wrapped = (uint32_t)s32 + 1u;
    assert(wrapped == 0x80000000u);
    int64_t s64 = -5000000000LL;
    assert(s64 / 1000000000LL == -5LL);
    return 0;
}

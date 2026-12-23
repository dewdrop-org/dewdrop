#include <stdint.h>
#include <string.h>

static uint32_t load_u32_unaligned(const uint8_t *p) {
    uint32_t v;
    memcpy(&v, p, 4);
    return v;
}

static int32_t load_i32_unaligned(const uint8_t *p) {
    int32_t v;
    memcpy(&v, p, 4);
    return v;
}

static void store_u32_unaligned(uint8_t *p, uint32_t v) {
    memcpy(p, &v, 4);
}

int main(void) {
    uint8_t buf[32];
    for (int i = 0; i < 32; i++) buf[i] = 0;
    const uint32_t vals[4] = {
        0x89abcdefU,
        0x76543210U,
        0xffffffffU,
        0x80000001U
    };
    for (int off = 0; off < 4; off++) {
        store_u32_unaligned(buf + off, vals[off]);
        uint32_t u = load_u32_unaligned(buf + off);
        int32_t s = load_i32_unaligned(buf + off);
        if (u != vals[off]) return 10 + off;
        if ((uint32_t)s != vals[off]) return 20 + off;
        // Verify signed promotion to 64-bit matches (int64_t)(int32_t)vals[off]
        int64_t s64 = (int64_t)s;
        int64_t exp64 = (int64_t)(int32_t)vals[off];
        if (s64 != exp64) return 30 + off;
        // Verify unsigned zero-extension to 64-bit has high 32 bits clear
        uint64_t u64 = (uint64_t)u;
        if ((u64 >> 32) != 0ULL) return 40 + off;
    }
    return 0;
}

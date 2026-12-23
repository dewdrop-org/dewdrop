#include <stdint.h>
#include <string.h>

typedef struct {
    uint64_t *buf;
    uint32_t idx;
    // 4B trailing padding
} PaddedWriter;

typedef struct {
    uint8_t tag;
    // 3B internal padding
    uint32_t count;
    uint64_t acc;
    uint16_t flags;
    // 6B trailing padding
} MultiPad;

static inline void pw_push(PaddedWriter *w, uint64_t v) {
    w->buf[w->idx++] = v;
}

static inline void mp_step(MultiPad *m, uint64_t x) {
    m->acc = (m->acc ^ x) * 0xbf58476d1ce4e5b9ULL;
    m->count += 1u;
    m->flags = (uint16_t)(m->flags ^ (uint16_t)(m->acc >> 48));
}

static uint64_t test_bulk_plus_wide_consts(uint32_t n) {
    uint64_t tmp[64];
    memset(tmp, 0, sizeof(tmp));
    PaddedWriter pw = { tmp, 0u };
    MultiPad mp = { 3u, 0u, 0x9e3779b97f4a7c15ULL, 7u };
    for (uint32_t i = 0; i < n; i++) {
        uint64_t z = (uint64_t)i * 0x9e3779b97f4a7c15ULL;
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
        z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
        z = z ^ (z >> 31);
        pw_push(&pw, z);
        mp_step(&mp, z);
    }
    // Check memcmp-safe zeroed padding on escaping struct
    MultiPad a = { 5u, 11u, 0x123456789abcdef0ULL, 9u };
    MultiPad b = { .tag = 5u, .count = 11u, .acc = 0x123456789abcdef0ULL, .flags = 9u };
    if (memcmp(&a, &b, sizeof(MultiPad)) != 0) return 0ULL;
    uint64_t sum = mp.acc ^ (uint64_t)mp.flags ^ (uint64_t)mp.count ^ (uint64_t)mp.tag;
    for (uint32_t i = 0; i < pw.idx; i++) sum ^= tmp[i];
    return sum;
}

int main(void) {
    uint64_t got = test_bulk_plus_wide_consts(64u);
    // Compute reference without struct helpers or memset
    uint64_t ref_tmp[64];
    uint64_t acc = 0x9e3779b97f4a7c15ULL;
    uint32_t count = 0u;
    uint16_t flags = 7u;
    for (uint32_t i = 0; i < 64u; i++) {
        uint64_t z = (uint64_t)i * 0x9e3779b97f4a7c15ULL;
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
        z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
        z = z ^ (z >> 31);
        ref_tmp[i] = z;
        acc = (acc ^ z) * 0xbf58476d1ce4e5b9ULL;
        count += 1u;
        flags = (uint16_t)(flags ^ (uint16_t)(acc >> 48));
    }
    uint64_t exp = acc ^ (uint64_t)flags ^ (uint64_t)count ^ 3ULL;
    for (uint32_t i = 0; i < 64u; i++) exp ^= ref_tmp[i];
    if (got != exp) return 1;
    return 0;
}

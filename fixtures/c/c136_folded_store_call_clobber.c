#include <stdint.h>

/* Non-inlined helper that heavily clobbers volatile GP registers (r8..r11, rsi, rdi, rax, rdx) */
static uint32_t clobber_call(uint32_t seed, const int32_t *tbl) {
    uint32_t a = seed ^ 0x9e3779b9u;
    uint32_t b = a * 2654435761u;
    uint32_t c = (b >> 13) ^ (a << 7);
    uint32_t d = c + (uint32_t)tbl[seed & 15u];
    uint32_t e = d ^ (b * 2246822519u);
    uint32_t f = e + (c * 3266489917u);
    for (uint32_t i = 0; i < 8u; i++) {
        uint32_t idx = (f + i) & 15u;
        a ^= (uint32_t)tbl[idx] + b;
        b += (c ^ d) + i;
        c ^= (a >> 5) + e;
        d += (f << 3) ^ a;
        f ^= (b + c + d);
    }
    return (a ^ b ^ c ^ d ^ f) & 0xFFFFu;
}

/* Reproduces the exact `regex_nfa_optimized` pattern:
 * index `k` is zero-extended into a volatile GP reg (`u64(k)`), used in an address
 * before `clobber_call(...)`, and also used in the folded stack-array store `step_mask[k] = ...`
 * AFTER `clobber_call(...)`. */
int main(void) {
    int32_t tbl[16];
    uint32_t bit_to_state[16];
    uint32_t step_mask[16];
    for (uint32_t i = 0; i < 16u; i++) {
        tbl[i] = (int32_t)(i * 17u + 3u);
        bit_to_state[i] = (i * 5u + 1u) & 15u;
        step_mask[i] = 0xDEADBEEFu;
    }

    for (uint32_t k = 0; k < 16u; k++) {
        step_mask[k] = clobber_call(bit_to_state[k] + 1u, tbl);
    }

    uint32_t acc = 0u;
    for (uint32_t k = 0; k < 16u; k++) {
        uint32_t expected = clobber_call(bit_to_state[k] + 1u, tbl);
        if (step_mask[k] != expected) return (int)(k + 1u);
        acc ^= step_mask[k];
    }
    if (acc == 0u) return 99;
    return 0;
}

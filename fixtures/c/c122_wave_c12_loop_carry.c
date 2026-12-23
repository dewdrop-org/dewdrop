#include <stdint.h>

// Wave C12 regression test: loop-carried store-to-load and load-to-load scalar
// replacement on non-escaping local stack arrays, plus negative aliasing tests.

static uint32_t dp_edit_step(const uint8_t *a, const uint8_t *b, uint32_t n) {
    uint32_t prev[65];
    uint32_t curr[65];
    for (uint32_t j = 0; j <= 64; j++) prev[j] = j;
    for (uint32_t i = 0; i < n; i++) {
        uint8_t ca = a[i];
        curr[0] = i + 1;
        for (uint32_t j = 0; j < 64; j++) {
            uint32_t cost = (ca == b[j]) ? 0u : 1u;
            uint32_t m = prev[j + 1] + 1u;
            uint32_t ins = curr[j] + 1u;
            if (ins < m) m = ins;
            uint32_t sub = prev[j] + cost;
            if (sub < m) m = sub;
            curr[j + 1] = m;
        }
        for (uint32_t j = 0; j <= 64; j++) prev[j] = curr[j];
    }
    return prev[64];
}

// Negative test 1: second store to `buf[j]` in the same loop must NOT be forwarded
// from `buf[j + 1] = ...`!
static uint32_t neg_double_store(uint32_t seed) {
    uint32_t buf[33];
    for (uint32_t i = 0; i <= 32; i++) buf[i] = seed + i * 3u;
    uint32_t acc = 0;
    for (uint32_t j = 0; j < 32; j++) {
        uint32_t v = buf[j];
        buf[j] = v + 1u;
        buf[j + 1] = v ^ 7u;
        acc += buf[j];
    }
    return acc + buf[32];
}

// Negative test 2: escaping stack pointer passed to helper must NOT be assumed distinct.
__attribute__((noinline)) static void clobber_elem(uint32_t *p, uint32_t idx, uint32_t v) {
    p[idx] = v;
}

static uint32_t neg_escaped_alloca(uint32_t seed) {
    uint32_t arr[17];
    for (uint32_t i = 0; i <= 16; i++) arr[i] = seed + i;
    clobber_elem(arr, 0, seed + 100u);
    uint32_t sum = 0;
    for (uint32_t j = 0; j < 16; j++) {
        uint32_t x = arr[j];
        arr[j + 1] = x + 2u;
        sum += x;
    }
    return sum + arr[16];
}

int main(void) {
    uint8_t a[64], b[64];
    for (uint32_t i = 0; i < 64; i++) {
        a[i] = (uint8_t)('a' + ((i * 5u + 1u) & 7u));
        b[i] = (uint8_t)('a' + ((i * 3u + 2u) & 7u));
    }
    // Verify dp_edit_step matches independent reference (using volatile to prevent carry opt).
    volatile uint32_t ref_prev[65], ref_curr[65];
    for (uint32_t j = 0; j <= 64; j++) ref_prev[j] = j;
    for (uint32_t i = 0; i < 64; i++) {
        uint8_t ca = a[i];
        ref_curr[0] = i + 1;
        for (uint32_t j = 0; j < 64; j++) {
            uint32_t cost = (ca == b[j]) ? 0u : 1u;
            uint32_t m = ref_prev[j + 1] + 1u;
            uint32_t ins = ref_curr[j] + 1u;
            if (ins < m) m = ins;
            uint32_t sub = ref_prev[j] + cost;
            if (sub < m) m = sub;
            ref_curr[j + 1] = m;
        }
        for (uint32_t j = 0; j <= 64; j++) ref_prev[j] = ref_curr[j];
    }
    if (dp_edit_step(a, b, 64) != ref_prev[64]) return 1;

    // Verify negative tests produce exact expected values.
    uint32_t expected_ds = 0;
    uint32_t ref_buf[33];
    for (uint32_t i = 0; i <= 32; i++) ref_buf[i] = 11u + i * 3u;
    for (uint32_t j = 0; j < 32; j++) {
        uint32_t v = ref_buf[j];
        ref_buf[j] = v + 1u;
        ref_buf[j + 1] = v ^ 7u;
        expected_ds += ref_buf[j];
    }
    expected_ds += ref_buf[32];
    if (neg_double_store(11u) != expected_ds) return 2;

    // Escaped alloca: arr[0] = 105, arr[j+1] = arr[j] + 2 => arr[j] = 105 + 2*j
    uint32_t expected_esc = 0;
    for (uint32_t j = 0; j < 16; j++) expected_esc += 105u + 2u * j;
    expected_esc += 105u + 32u;
    if (neg_escaped_alloca(5u) != expected_esc) return 3;

    return 0;
}

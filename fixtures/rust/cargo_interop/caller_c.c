// 6-Language Cargo Crate Interop — C99 Side
// Calls Cargo crate `cargo-hash` directly at compile time using `__attribute__((repr_rust))`.
#include <stdint.h>
#include <stddef.h>

typedef struct {
    const uint8_t *ptr;
    size_t len;
} RsByteSlice;

typedef struct __attribute__((repr_rust)) {
    uint8_t tag;
    uint64_t acc;
    uint16_t count;
    uint8_t flags;
} CHashState;

extern uint64_t cargo_hash__hash_bytes(const RsByteSlice *data);
extern void cargo_hash__HashState__new(CHashState *sret, uint64_t seed);
extern void cargo_hash__HashState__feed_slice(CHashState *self, const RsByteSlice *data);
extern uint64_t cargo_hash__HashState__finish(const CHashState *self);
extern uint32_t cargo_hash__feature_bonus(void);

uint64_t c_cargo_hash_check(void) {
    static const uint8_t msg[8] = { 'D','e','w','d','r','o','p','!' };
    RsByteSlice s = { msg, 8 };
    uint64_t h1 = cargo_hash__hash_bytes(&s);
    CHashState st;
    cargo_hash__HashState__new(&st, 0x1000ULL);
    cargo_hash__HashState__feed_slice(&st, &s);
    uint64_t h2 = cargo_hash__HashState__finish(&st);
    if (st.count != 8 || st.tag != 3 || st.flags != 1) return 0ULL;
    if (cargo_hash__feature_bonus() != 77u) return 0ULL;
    return (h1 == h2) ? h1 : 0ULL;
}

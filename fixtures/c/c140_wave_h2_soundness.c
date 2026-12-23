#include <stdint.h>
#include <stddef.h>

// Wave H2 regression tests (Round 2 8x Helium Audit fixes):
// 1. Unnamed `: 0` bitfield copy must not read/write past end of struct.
// 2. Unaligned padding-gap zero stores in flat-scalar structs on strict-alignment targets.
// 3. Initializer expression taking `&s` must observe zeroed omitted trailing fields.

struct ZeroBfTail {
    char a;
    int : 0;
};

struct ZeroBfMid {
    char a;
    int : 0;
    char b;
};

struct OddPad {
    char a;
    double b;
    char c;
};

struct SelfInit {
    char a;
    int b;
    int c;
};

__attribute__((noinline))
static struct ZeroBfTail copy_bf_tail(struct ZeroBfTail x) {
    struct ZeroBfTail y;
    y = x;
    return y;
}

__attribute__((noinline))
static struct ZeroBfMid copy_bf_mid(struct ZeroBfMid x) {
    struct ZeroBfMid y;
    y = x;
    return y;
}

__attribute__((noinline))
static int sink_odd_pad(const struct OddPad *p) {
    return (int)p->a + (int)p->b + (int)p->c;
}

__attribute__((noinline))
static int peek_self(struct SelfInit *p) {
    return p->b + p->c + 7;
}

__attribute__((noinline))
static int test_self_init(int dirty) {
    // Poison stack area first via a local array, then declare SelfInit taking &s.
    volatile int poison[8];
    for (int i = 0; i < 8; i++) poison[i] = dirty;
    struct SelfInit s = { (char)peek_self(&s) };
    return (int)s.a + s.b + s.c + (poison[0] & 0);
}

int main(void) {
    // 1. Unnamed `: 0` bitfield copy with adjacent sentinel to detect OOB store.
    struct {
        struct ZeroBfTail t;
        uint32_t guard;
    } box;
    box.t.a = 42;
    box.guard = 0xDEADBEEFu;
    struct ZeroBfTail t2 = copy_bf_tail(box.t);
    box.t = t2;
    if (box.t.a != 42 || box.guard != 0xDEADBEEFu) return 1;

    struct {
        struct ZeroBfMid m;
        uint32_t guard;
    } box2;
    box2.m.a = 11;
    box2.m.b = 29;
    box2.guard = 0xCAFEBABEu;
    struct ZeroBfMid m2 = copy_bf_mid(box2.m);
    box2.m = m2;
    if (box2.m.a != 11 || box2.m.b != 29 || box2.guard != 0xCAFEBABEu) return 2;

    // 2. Unaligned padding-gap zeroing on escaping flat struct (strict-alignment RV64 safe).
    struct OddPad op = { 5, 12.0, 3 };
    if (sink_odd_pad(&op) != 20) return 3;
    struct OddPad op2 = { 9 };
    if (sink_odd_pad(&op2) != 9) return 4;

    // 3. Omitted trailing fields must be zeroed before earlier initializer reads via `&s`.
    if (test_self_init(0x55555555) != 7) return 5;

    return 0;
}

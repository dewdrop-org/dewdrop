// 6-Language `#repr(rust)` Compile-Time Interop — C99 Side
// Uses `__attribute__((repr_rust))` to match Rust's exact reordered struct layout.

struct __attribute__((repr_rust)) SharedPacket {
    unsigned char tag;
    long long val;
    unsigned short small;
    unsigned char flags;
};

extern long long rs_sum_packet(const struct SharedPacket *p);

long long c_sizeof_rust_packet(void) {
    return (long long)sizeof(struct SharedPacket);
}

long long c_inspect_and_bump_rust_packet(struct SharedPacket *p) {
    long long before = rs_sum_packet(p);
    p->val += 100;
    p->small = (unsigned short)(p->small + 10);
    p->tag = (unsigned char)(p->tag + 1);
    p->flags = (unsigned char)(p->flags + 2);
    return before;
}

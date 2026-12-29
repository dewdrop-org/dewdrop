// 6-Language Cargo Crate Interop — Zig Side
// Calls Cargo crate `cargo-hash` directly at compile time.

const SliceU8 = extern struct {
    ptr: usize,
    len: usize,
};

extern fn cargo_hash__hash_bytes(data: *const SliceU8) u64;
extern fn cargo_hash__feature_bonus() u32;

export fn zig_cargo_hash_check(ptr: usize, len: usize) u64 {
    const sl = SliceU8{ .ptr = ptr, .len = len };
    if (cargo_hash__feature_bonus() != 77) return 0;
    return cargo_hash__hash_bytes(&sl);
}

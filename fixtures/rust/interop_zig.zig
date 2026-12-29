// 6-Language `#repr(rust)` Compile-Time Interop — Zig Side
// Uses `extern "rust" struct` to match Rust's exact reordered struct layout.

pub const SharedPacket = extern "rust" struct {
    tag: u8,
    val: i64,
    small: u16,
    flags: u8,
};

extern "c" fn rs_bump_packet(p: *SharedPacket, delta: i64) void;

export fn zig_sizeof_rust_packet() u64 {
    return @sizeOf(SharedPacket);
}

export fn zig_mutate_rust_packet(p: *SharedPacket) i64 {
    rs_bump_packet(p, 50);
    p.small = p.small +% 5;
    p.flags = p.flags +% 3;
    return p.val + @as(i64, p.small) + @as(i64, p.tag) + @as(i64, p.flags);
}

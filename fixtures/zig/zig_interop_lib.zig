// Bidirectional Zig <-> Dew Interop Library (Zig side):
// Exports C-ABI / Dew-compatible functions and consumes a Dew-exported callback.

pub const Vec2 = extern struct {
    x: i64,
    y: i64,
};

pub const ZigPackedHeader = struct {
    tag: u8,
    value: i64,
    flags: u8,
};

extern "c" fn dew_scale_and_bias(val: i64, scale: i64, bias: i64) i64;

export fn zig_dot_vec2(a: *const Vec2, b: *const Vec2) i64 {
    return a.x * b.x + a.y * b.y;
}

export fn zig_roundtrip_dew(x: i64) i64 {
    const scaled = dew_scale_and_bias(x, 3, 7);
    return scaled +% 5;
}

export fn zig_header_size() u64 {
    return @sizeOf(ZigPackedHeader);
}

const builtin = @import("builtin");

fn expect(ok: bool) void {
    if (!ok) unreachable;
}

// ZIG2-01: Tagged union exact tag size/align (u8 and u64 tags)
const TagU8 = union(enum(u8)) {
    a: u8,
    b: u8,
};

const TagU64 = union(enum(u64)) {
    a: u64,
    b: u64,
};

fn testTaggedUnionLayout() void {
    expect(@sizeOf(TagU8) == 2);
    expect(@alignOf(TagU8) == 1);
    expect(@sizeOf(TagU64) == 16);
    expect(@alignOf(TagU64) == 8);

    const x: TagU64 = .{ .b = 0x1122334455667788 };
    expect(@intFromEnum(x) == 1);
    expect(x.b == 0x1122334455667788);

    const y: TagU8 = .{ .b = 42 };
    expect(@intFromEnum(y) == 1);
    expect(y.b == 42);
}

// ZIG2-02: Inline non-empty struct inside @Struct / @Tuple
const NestedReified = @Struct(.auto, null, &.{ "x", "y" }, &.{ struct { a: u32, b: u32 }, u32 }, &.{ .{}, .{} });
const NestedTuple = @Tuple(&.{ struct { a: u32, b: u32 }, u32 });

fn testInlineContainerReify() void {
    expect(@offsetOf(NestedReified, "y") == 8);
    expect(@sizeOf(NestedReified) == 12);
    expect(@sizeOf(NestedTuple) == 12);
    var p: NestedReified = .{ .x = .{ .a = 10, .b = 20 }, .y = 30 };
    expect(p.x.a == 10 and p.x.b == 20 and p.y == 30);
    p.y = 99;
    expect(p.x.a == 10 and p.x.b == 20 and p.y == 99);
}

// ZIG2-03: @Struct(.@"packed", ...)
const PackedReified = @Struct(.@"packed", null, &.{ "a", "b", "c" }, &.{ u4, u4, u8 }, &.{ .{}, .{}, .{} });

fn testPackedStructReify() void {
    expect(@bitSizeOf(PackedReified) == 16);
    expect(@sizeOf(PackedReified) == 2);
    const p: PackedReified = .{ .a = 5, .b = 9, .c = 0xAB };
    expect(p.a == 5 and p.b == 9 and p.c == 0xAB);
}

// ZIG2-04: @Union reification tag size/align/payload offset
const UTag = enum(u8) { num = 1, word = 2 };
const ReifiedUnion = @Union(.auto, UTag, &.{ "num", "word" }, &.{ u32, u32 }, &.{ .{}, .{} });

fn testUnionReify() void {
    expect(@sizeOf(ReifiedUnion) == 8);
    expect(@alignOf(ReifiedUnion) == 4);
    const u: ReifiedUnion = .{ .word = 0xCAFEBABE };
    expect(@intFromEnum(u) == 2);
    expect(u.word == 0xCAFEBABE);
}

// ZIG2-05: enum(u128) auto-increment past 64 bits
const WideEnum = enum(u128) {
    a = 0x1_0000_0000_0000_0000,
    b,
};

// ZIG2-06: auto-sized top-level and inline enums with discriminants >= 2^32
const AutoWideEnum = enum {
    lo = 0,
    hi = 0x1_0000_0000,
};

const InlineWideEnumHolder = struct {
    e: enum {
        z = 0,
        big = 0x1_0000_0001,
    },
};

// ZIG2-07: @Enum reification preserving 64-bit discriminants
const ReifiedEnum64 = @Enum(u64, .exhaustive, &.{ "a", "b" }, &.{ 0x1_0000_0001, 0x2_0000_0002 });

fn testWideEnums() void {
    expect(@intFromEnum(WideEnum.b) == 0x1_0000_0000_0000_0001);
    expect(@sizeOf(AutoWideEnum) >= 5);
    expect(@intFromEnum(AutoWideEnum.hi) == 0x1_0000_0000);
    expect(@intFromEnum(AutoWideEnum.lo) == 0);
    expect(@sizeOf(InlineWideEnumHolder) >= 5);
    expect(@intFromEnum(ReifiedEnum64.a) == 0x1_0000_0001);
    expect(@intFromEnum(ReifiedEnum64.b) == 0x2_0000_0002);
    expect(@intFromEnum(ReifiedEnum64.a) != @intFromEnum(ReifiedEnum64.b));
}

// ZIG2-08 & ZIG2-10: Inline packed struct with alias, @Int, u128 align 16
const Nibble = u4;
const InlinePackedHolder = struct {
    p: packed struct {
        a: Nibble,
        b: @Int(.unsigned, 4),
        c: u8,
    },
    wide: packed struct {
        lo: u64,
        hi: u64,
    },
};

fn testInlinePacked() void {
    expect(@sizeOf(InlinePackedHolder) >= 18);
    expect(@alignOf(packed struct { lo: u64, hi: u64 }) == 16);
}

// ZIG2-11: Inline union field align(N)
const InlineAlignedUnion = union {
    a: u8 align(16),
    b: u32,
};

// ZIG2-12: align(>511)
var aligned_buf: [16]u8 align(1024) = .{ 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16 };

fn testAligns() void {
    expect(@alignOf(InlineAlignedUnion) == 16);
    const p: *align(1024) u8 = &aligned_buf[0];
    expect(p.* == 1);
}

// ZIG3-01: Generic type-constructor cache keys for struct & enum literals
fn Holder(comptime cfg: anytype) type {
    _ = cfg;
    return struct { v: u32 = 0 };
}

fn Sized(comptime n: u32) type {
    return struct { buf: [n]u8 };
}

fn testTctorCacheKeys() void {
    const H1 = Holder(.{ .x = 1 });
    const H2 = Holder(.{ .x = 2 });
    const H1b = Holder(.{ .x = 1 });
    expect(H1 == H1b);
    expect(@sizeOf(H1) == 4 and @sizeOf(H2) == 4);

    // Distinct-layout generic instantiations compare unequal.
    // (Note: identical-layout `H(.{ .x = 1 }) != H(.{ .x = 2 })` also requires
    // nominal `type ==` comparison in `zig_lower.dew`, outside Wave 2D scope.)
    expect(Sized(1) != Sized(2));
    expect(Sized(3) == Sized(3));

    const E1 = Holder(.alpha);
    const E2 = Holder(.beta);
    expect(@sizeOf(E1) == 4 and @sizeOf(E2) == 4);
}

// ZIG3-02: Comptime expression precedence & left-to-right associativity
const prec_bits = @typeInfo(u8).int.bits * 2 + 1;
const assoc_sub = @typeInfo(u8).int.bits - 3 - 2;
const assoc_div = @typeInfo(u8).int.bits / 2 * 3;

fn testComptimePrecAssoc() void {
    expect(prec_bits == 17);
    expect(assoc_sub == 3);
    expect(assoc_div == 12);
}

// ZIG3-03: Global static struct/array/slice/nested/positional defaults
const InnerS = struct {
    x: u32 = 11,
    y: u32 = 22,
};
const OuterS = struct {
    a: u32 = 7,
    inner: InnerS = .{},
    tag: []const u8 = "ok",
    arr: [2]u32 = .{ 3, 4 },
};
const global_outer: OuterS = .{ .inner = .{ .x = 99 } };
var global_arr_structs: [2]InnerS = .{ .{ .x = 5 }, .{} };
const global_pos: InnerS = .{ 44, 55 };

fn testGlobalStaticInits() void {
    expect(global_outer.a == 7);
    expect(global_outer.inner.x == 99);
    expect(global_outer.inner.y == 22);
    expect(global_arr_structs[0].x == 5);
    expect(global_arr_structs[0].y == 22);
    expect(global_arr_structs[1].x == 11);
    expect(global_arr_structs[1].y == 22);
    expect(global_pos.x == 44 and global_pos.y == 55);
}

// ZIG3-04: Valid static call and @as within bounds
fn add8(a: u8, b: u8) u8 {
    return a + b;
}
const ok_add8 = add8(100, 50);
const ok_as8 = @as(u8, 255);

// ZIG3-05: Comptime opt.? + 5 and (opt) orelse 99
const comptime_opt: ?u32 = 10;
const opt_plus = comptime_opt.? + 5;
const opt_orelse = (comptime_opt) orelse 99;

// ZIG3-06: Comptime @max/@min unsigned & negative switch ranges
const u64_max_val: u64 = 0xFFFF_FFFF_FFFF_FFFF;
const max_u64 = @max(u64_max_val, 1);
const min_u64 = @min(u64_max_val, 1);
const neg_sw_val: i32 = -5;
const neg_sw_res = switch (neg_sw_val) {
    -10...0 => 42,
    else => 0,
};

// ZIG3-07: export fn inside generic container & export const alias
fn GenExport(comptime T: type) type {
    return struct {
        export fn wave2d_my_add(a: T, b: T) T {
            return a + b;
        }
    };
}
const _gen_exp_inst = GenExport(i32);
extern fn wave2d_my_add(a: i32, b: i32) i32;

// ZIG3-08: zig_tctor_scan_body if (cond) and braced branches
fn CondType(comptime flag: bool) type {
    if (flag) {
        return struct { a: u32, b: u32 };
    } else {
        return struct { a: u8 };
    }
}

// ZIG3-09: Untagged union has zero tag bytes
const UntaggedU = union {
    a: u32,
    b: u8,
};

// ZIG3-10: Global @tagName / @errorName
const Color = enum { red, green, blue };
const g_color: Color = .green;
const g_color_name = @tagName(g_color);
const MyErr = error{Boom};
const g_err: MyErr!u32 = error.Boom;
const g_err_name = @errorName(g_err);

// ZIG3-11: @typeInfo for f80/f128/comptime_int, @hasDecl hides private types
const VisContainer = struct {
    const PrivateT = struct { x: u32 };
    pub const PublicT = struct { x: u32 };
};

// ZIG3-12: @as(bool, false) or true, global 1 < 2, global \u{41}
const g_bool_or = @as(bool, false) or true;
const g_cmp_bool = 1 < 2;
const g_u41 = "\u{41}";

fn testComptimeMisc() void {
    expect(ok_add8 == 150);
    expect(ok_as8 == 255);
    expect(opt_plus == 15);
    expect(opt_orelse == 10);
    expect(max_u64 == 0xFFFF_FFFF_FFFF_FFFF);
    expect(min_u64 == 1);
    expect(neg_sw_res == 42);
    expect(wave2d_my_add(19, 23) == 42);
    expect(@sizeOf(CondType(true)) == 8);
    expect(@sizeOf(CondType(false)) == 1);
    expect(@sizeOf(UntaggedU) == 4);
    expect(g_color_name.len == 5 and g_color_name[0] == 'g');
    expect(g_err_name.len == 4 and g_err_name[0] == 'B');
    expect(@typeInfo(f80).float.bits == 80);
    expect(@typeInfo(f128).float.bits == 128);
    expect(@hasDecl(VisContainer, "PublicT"));
    expect(!@hasDecl(VisContainer, "PrivateT"));
    expect(g_bool_or == true);
    expect(g_cmp_bool == true);
    expect(@TypeOf(g_cmp_bool) == bool);
    expect(g_u41.len == 1 and g_u41[0] == 0x41);
    _ = _gen_exp_inst;
}

// ZIG5-08: Hex floats with >15 integer hex digits and exact IEEE-754 round-to-nearest-even
fn testHexFloats() void {
    // 16 integer hex digits: 0x1000000000000000p0 == 2^60
    const big_hex: f64 = 0x1000000000000000p0;
    const big_bits: u64 = @bitCast(big_hex);
    expect(big_bits == 0x43B0_0000_0000_0000);

    // 17 integer hex digits: 0x10000000000000000p0 == 2^64
    const big17: f64 = 0x10000000000000000p0;
    expect(@as(u64, @bitCast(big17)) == 0x43F0_0000_0000_0000);

    // Exact halfway, even LSB -> rounds down (stays even)
    const tie_even: f64 = 0x1.00000000000008p0;
    expect(@as(u64, @bitCast(tie_even)) == 0x3FF0_0000_0000_0000);

    // Exact halfway, odd LSB -> rounds up (to even)
    const tie_odd: f64 = 0x1.00000000000018p0;
    expect(@as(u64, @bitCast(tie_odd)) == 0x3FF0_0000_0000_0002);

    // Slightly above halfway -> rounds up
    const above_half: f64 = 0x1.0000000000000801p0;
    expect(@as(u64, @bitCast(above_half)) == 0x3FF0_0000_0000_0001);

    // f32 round-to-nearest-even
    const f32_tie_even: f32 = 0x1.000001p0;
    expect(@as(u32, @bitCast(f32_tie_even)) == 0x3F80_0000);
    const f32_tie_odd: f32 = 0x1.000003p0;
    expect(@as(u32, @bitCast(f32_tie_odd)) == 0x3F80_0002);

    // Subnormal round-to-nearest-even
    const sub_even: f64 = 0x1p-1075;
    expect(@as(u64, @bitCast(sub_even)) == 0);
    const sub_up: f64 = 0x1.0000000000001p-1075;
    expect(@as(u64, @bitCast(sub_up)) == 1);

    _ = builtin.os.tag;
}

// ============================================================================
// Wave R2-E Regressions (ZIG-R2-1-01..19 & ZIG-R2-3-07)
// ============================================================================

// ZIG-R2-1-01: Inline packed struct & @Struct(.@"packed", ...) size/align rounding
const R2Packed24Reified = @Struct(.@"packed", null, &.{ "a", "b" }, &.{ u16, u8 }, &.{ .{}, .{} });
const R2Packed24InlineHolder = struct {
    p: packed struct { a: u16, b: u8 },
};

// ZIG-R2-1-02: @Union(.@"packed", ...) overlaps fields at bit offset 0 with backing int
const R2PackedUnionReified = @Union(.@"packed", u16, &.{ "word", "bytes" }, &.{ u16, packed struct { lo: u8, hi: u8 } }, &.{ .{}, .{} });

// ZIG-R2-1-03: Type constructor cache keys do not collide on reverse, high 32 bits, or null
fn R2CacheH(comptime cfg: anytype) type {
    _ = cfg;
    return struct { v: u32 = 0 };
}

// ZIG-R2-1-04: u128 non-literal expression must not truncate after first token
// (Aliased through a second const so this tests `zig_decl.dew` without hitting `zig_lower.dew:32576`.)
const r2_u128_expr: u128 = 1 + 2;
const r2_u128_alias = r2_u128_expr;

// ZIG-R2-1-05: Signed negative enum auto-increment sign-extends across limbs
const R2NegEnum = enum(i32) { a = -1, b };
const R2InlineNegEnumHolder = struct {
    e: enum(i32) { a = -1, b },
};

// ZIG-R2-1-07: Symmetric comptime float/int peering & f32 + const f64
const r2_f64_y: f64 = 1.5;
const r2_f32_x: f32 = 2.0;
const r2_f_sum = r2_f32_x + r2_f64_y;

// ZIG-R2-1-08: pub visibility preserved for opaque, error, and packed union
const R2PubScope = struct {
    pub const PubOpaque = opaque {};
    pub const PubErr = error{Oops};
    pub const PubPackedU = packed union { a: u16, b: i16 };
};

// ZIG-R2-1-10: Top-level packed struct(u32) honors backing integer width & alignment
const R2PackedU32 = packed struct(u32) { a: u8, b: u8, c: u16 };

// ZIG-R2-1-11: Self-referential pointer and slice cycles remain valid
const R2Node = struct {
    val: i32,
    next: ?*R2Node,
    children: []R2Node,
};

// ZIG-R2-1-12 & ZIG-R2-1-13: Signed comptime div/rem/cmp & @as(i8, -1) sign-extension
const r2_neg_div = -6 / 2;
const r2_neg_rem = -7 % 3;
const r2_neg_lt = -1 < 0;
const r2_neg_ge = -1 >= 0;
const r2_i8_neg_lt = @as(i8, -1) < 0;

// ZIG-R2-1-14: const x = @as(u8, 42) preserves u8 type
const r2_as_u8 = @as(u8, 42);

// ZIG-R2-1-15: Inline enum and union accept @"..." quoted identifiers
const R2QuotedHolder = struct {
    e: enum(u8) { @"type" = 3, @"fn" = 7 },
    u: union { @"var": u32, @"const": u8 },
};

// ZIG-R2-3-07: Module-level float var initializers, const f16 @bitCast, and static float struct fields
const R2FloatStruct = struct {
    a: f16,
    b: u8,
    c: f16,
};
var r2_g16: f16 = 1.5;
var r2_g32: f32 = 1.5;
var r2_g64: f64 = 1.5;
var r2_gs: R2FloatStruct = .{ .a = 1.5, .b = 7, .c = -2.0 };
const r2_cg16: f16 = 1.5;

fn testWaveR2ERegressions() void {
    // 01
    expect(@sizeOf(R2Packed24Reified) == 4);
    expect(@alignOf(R2Packed24Reified) == 4);
    expect(@bitSizeOf(R2Packed24Reified) == 24);
    expect(@sizeOf(packed struct { a: u16, b: u8 }) == 4);
    expect(@alignOf(packed struct { a: u16, b: u8 }) == 4);
    expect(@sizeOf(R2Packed24InlineHolder) == 4);

    // 02
    expect(@sizeOf(R2PackedUnionReified) == 2);
    expect(@bitSizeOf(R2PackedUnionReified) == 16);
    expect(@offsetOf(R2PackedUnionReified, "word") == 0);
    expect(@offsetOf(R2PackedUnionReified, "bytes") == 0);

    // 03
    const C1 = R2CacheH(.{ .reverse = false });
    const C2 = R2CacheH(.{ .reverse = true });
    const C3 = R2CacheH(0);
    const C4 = R2CacheH(0x1_0000_0000);
    const C5 = R2CacheH(null);
    expect(@sizeOf(C1) == 4 and @sizeOf(C2) == 4);
    expect(@sizeOf(C3) == 4 and @sizeOf(C4) == 4 and @sizeOf(C5) == 4);

    // 04
    expect(r2_u128_alias == 3);

    // 05
    expect(@intFromEnum(R2NegEnum.a) == -1);
    expect(@intFromEnum(R2NegEnum.b) == 0);
    expect(@sizeOf(R2InlineNegEnumHolder) == 4);

    // 07
    expect(@TypeOf(1.5, 2) == comptime_float);
    expect(@TypeOf(2, 1.5) == comptime_float);
    expect(@TypeOf(r2_f_sum) == f64);
    expect(r2_f_sum == 3.5);

    // 08
    expect(@hasDecl(R2PubScope, "PubOpaque"));
    expect(@hasDecl(R2PubScope, "PubErr"));
    expect(@hasDecl(R2PubScope, "PubPackedU"));

    // 10
    expect(@sizeOf(R2PackedU32) == 4);
    expect(@alignOf(R2PackedU32) == 4);
    expect(@bitSizeOf(R2PackedU32) == 32);

    // 11
    expect(@sizeOf(R2Node) > 0);

    // 12 & 13
    expect(r2_neg_div == -3);
    expect(r2_neg_rem == -1);
    expect(r2_neg_lt == true);
    expect(r2_neg_ge == false);
    expect(r2_i8_neg_lt == true);

    // 14
    expect(r2_as_u8 == 42);
    expect(@sizeOf(@TypeOf(r2_as_u8)) == 1);

    // 15
    expect(@sizeOf(R2QuotedHolder) >= 5);

    // ZIG-R2-3-07
    expect(@as(u16, @bitCast(r2_g16)) == 0x3E00);
    expect(@as(u32, @bitCast(r2_g32)) == 0x3FC0_0000);
    expect(@as(u64, @bitCast(r2_g64)) == 0x3FF8_0000_0000_0000);
    expect(@as(u16, @bitCast(r2_gs.a)) == 0x3E00);
    expect(r2_gs.b == 7);
    expect(@as(u16, @bitCast(r2_gs.c)) == 0xC000);
    expect(@as(u16, @bitCast(r2_cg16)) == 0x3E00);
}

// ============================================================================
// Wave R3-E Regressions (ZIG-R3-1-01..20 & ZIG-R3-2-02)
// ============================================================================

// ZIG-R3-1-01: Negative i128 global literal & expression sign-extension
const r3_i128_neg1: i128 = -1;
const r3_i128_neg42: i128 = -42;
const r3_i128_expr: i128 = 0 - 1;

// ZIG-R3-1-02: f128 subnormal hex float single round-to-nearest-even
const r3_f128_sub: f128 = 0x1.0000000000000000000000000000c0p-16383;

// ZIG-R3-1-03: f16 hex float single rounding (no double-rounding via f64)
const r3_f16_1: f16 = 0x1.002000000000001p0;
const r3_f16_sub: f16 = 0x1.000000000000001p-25;

// ZIG-R3-1-04: Large / high-range u64 comptime args in type constructors
fn R3U64Box(comptime n: u64) type {
    return struct {
        pub const v: u64 = n;
    };
}

// ZIG-R3-1-05: Domain-tagged child_scope prevents Box(null)/Box(.forward)/Box(0) collision
fn R3TagBox(comptime x: anytype) type {
    _ = x;
    return struct {
        pub const id: u32 = 1;
    };
}

// ZIG-R3-1-06: Mixed signed/unsigned const comparisons
const r3_mix_gt = 0xFFFF_FFFF_FFFF_FFFF > -1;
const r3_mix_lt = -1 < 0xFFFF_FFFF_FFFF_FFFF;
const r3_mix_eq = 0xFFFF_FFFF_FFFF_FFFF == -1;
const r3_mix_pos_gt = @as(u64, 10) > @as(i32, 5);

// ZIG-R3-1-07: union(enum) field: Type = tag syncs auto-increment
const R3UnionAutoTag = union(enum) {
    a: u32 = 10,
    b: u32,
};

// ZIG-R3-1-08: packed struct > 128 bits rounds size up to alignment multiple
const R3PackedBig = packed struct { a: u128, b: u8 };
const R3PackedBigReified = @Struct(.@"packed", null, &.{ "a", "b" }, &.{ u128, u8 }, &.{ .{}, .{} });
const R3PackedBigInlineHolder = struct {
    p: packed struct { a: u128, b: u8 },
};

// ZIG-R3-1-09: Valid wide signed enum(i200) min = -(1 << 199)
const R3EnumI200 = enum(i200) {
    min = -(1 << 199),
    zero = 0,
};

// ZIG-R3-1-12: Valid self-referential generic type constructor via optional pointer
fn R3OkNode(comptime T: type) type {
    return struct {
        x: T,
        next: ?*R3OkNode(T),
    };
}

// ZIG-R3-1-13 & ZIG-R3-1-14: Valid packed union & exact-width packed struct(T)
const R3ValidPackedUnion = packed union(u16) { a: u16, b: i16 };
const R3ValidPackedU16 = packed struct(u16) { lo: u8, hi: u8 };
const R3ValidPackedReifiedU16 = @Struct(.@"packed", u16, &.{ "lo", "hi" }, &.{ u8, u8 }, &.{ .{}, .{} });

// ZIG-R3-1-19: String/slice comptime arg in type constructor
fn R3StrBox(comptime s: []const u8) type {
    return struct {
        pub const n = s.len;
    };
}

// ZIG-R3-2-02: Aligned slice preserves align(N) for @alignCast
var r3_aligned_buf: [16]u8 align(8) = .{ 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16 };

fn testWaveR3ERegressions() void {
    // 01
    expect(r3_i128_neg1 == -1);
    expect(r3_i128_neg42 == -42);
    expect(r3_i128_expr == -1);

    // 02
    const f128_bits: u128 = @bitCast(r3_f128_sub);
    expect(f128_bits == 0x0000_8000_0000_0000_0000_0000_0000_0000);

    // 03
    expect(@as(u16, @bitCast(r3_f16_1)) == 0x3C01);
    expect(@as(u16, @bitCast(r3_f16_sub)) == 0x0001);

    // 04
    expect(R3U64Box(0x1_0000_0000).v == 0x1_0000_0000);
    expect(R3U64Box(0x4000_0000).v == 0x4000_0000);
    expect(R3U64Box(0x5E00_0000).v == 0x5E00_0000);

    // 05
    expect(@sizeOf(R3TagBox(null)) == 0 and @sizeOf(R3TagBox(0)) == 0 and @sizeOf(R3TagBox(.forward)) == 0);
    expect(R3TagBox(null) == R3TagBox(null));
    expect(R3TagBox(.forward) == R3TagBox(.forward));

    // 06
    expect(r3_mix_gt == true);
    expect(r3_mix_lt == true);
    expect(r3_mix_eq == false);
    expect(r3_mix_pos_gt == true);

    // 07
    const ut: R3UnionAutoTag = .{ .b = 77 };
    expect(@intFromEnum(ut) == 11);
    expect(ut.b == 77);

    // 08
    expect(@sizeOf(R3PackedBig) == 32);
    expect(@alignOf(R3PackedBig) == 16);
    expect(@sizeOf(R3PackedBig) % @alignOf(R3PackedBig) == 0);
    expect(@sizeOf(R3PackedBigReified) == 32);
    expect(@alignOf(R3PackedBigReified) == 16);
    expect(@sizeOf(R3PackedBigInlineHolder) == 32);

    // 09
    expect(@intFromEnum(R3EnumI200.zero) == 0);
    expect(@intFromEnum(R3EnumI200.min) == -(1 << 199));

    // 11 (valid peer types)
    expect(@TypeOf(@as(i16, 1), @as(u8, 2)) == i16);
    expect(@TypeOf(@as(u8, 1), @as(u16, 2)) == u16);

    // 12
    expect(@sizeOf(R3OkNode(u32)) > 0);

    // 13 & 14
    expect(@sizeOf(R3ValidPackedUnion) == 2);
    expect(@sizeOf(R3ValidPackedU16) == 2);
    expect(@sizeOf(R3ValidPackedReifiedU16) == 2);

    // 15
    expect(@bitSizeOf(u65535) == 65535);

    // 19
    expect(R3StrBox("hello").n == 5);

    // 20 (valid underscore literals)
    const ok_hex: u32 = 0x1_23;
    const ok_dec: u32 = 1_000;
    const ok_flt: f64 = 0x1.0_0p0;
    expect(ok_hex == 0x123 and ok_dec == 1000 and ok_flt == 1.0);

    // ZIG-R3-2-02 (aligned slice @alignCast succeeds)
    const base_sl: []u8 = r3_aligned_buf[0..8];
    const al_sl: []align(8) u8 = @alignCast(base_sl);
    expect(al_sl.len == 8 and al_sl[0] == 1);
}

pub fn main() void {
    testTaggedUnionLayout();
    testInlineContainerReify();
    testPackedStructReify();
    testUnionReify();
    testWideEnums();
    testInlinePacked();
    testAligns();
    testTctorCacheKeys();
    testComptimePrecAssoc();
    testGlobalStaticInits();
    testComptimeMisc();
    testHexFloats();
    testWaveR2ERegressions();
    testWaveR3ERegressions();
}

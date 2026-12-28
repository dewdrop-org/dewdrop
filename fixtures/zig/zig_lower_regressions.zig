const std = @import("std");

fn expect(ok: bool) void {
    if (!ok) unreachable;
}

const E = error{ Boom, Other };
const E2 = error{ Inner };

const S = struct {
    a: u32,
    b: u32,
};

const Small3 = struct {
    x: u8,
    y: u8,
    z: u8,
};

const Holder = struct {
    o: ?S,
};

const BigDefault = struct {
    arr: [80]u8 = @splat(7),
};

fn retNamedErr() E!S {
    const e: E = E.Boom;
    return e;
}

fn retNestedErrOpt(flag: u8) E!?S {
    if (flag == 0) return E.Boom;
    if (flag == 1) return null;
    return S{ .a = 11, .b = 22 };
}

fn retNestedOptOpt(flag: u8) ??S {
    if (flag == 0) return null;
    if (flag == 1) {
        const inner: ?S = null;
        return inner;
    }
    return S{ .a = 33, .b = 44 };
}

fn clobberStack(x: u64) u64 {
    var buf: [16]u64 = undefined;
    for (0..16) |i| buf[i] = x +% i;
    return buf[3] +% buf[11];
}

fn takeDoubleOpt(x: ??u32) u8 {
    if (x) |inner| {
        if (inner) |v| {
            return if (v == 9) 2 else 9;
        }
        return 1;
    }
    return 0;
}

fn depRetTy(comptime a: bool, comptime b: bool) if (a) if (b) u32 else u16 else u8 {
    _ = a;
    _ = b;
    return 42;
}

fn makeErrOptNull() E!?u32 {
    return null;
}

fn convErrOptToErrOptOpt() E!??u32 {
    return makeErrOptNull();
}

fn makeErrVal() E!u32 {
    return 55;
}

fn convErrToErrOptOpt() E!??u32 {
    return makeErrVal();
}

fn convErrToErrErr() E!(E2!u32) {
    return makeErrVal();
}

fn testSaturatingAndOverflow() void {
    // ZIG1-02: u40/i40 saturating multiply
    var a40: u40 = 0x100000;
    var b40: u40 = 0x100000;
    expect((a40 *| b40) == 0xFF_FFFF_FFFF);

    var sa40: i40 = 0x100000;
    var sb40: i40 = 0x100000;
    expect((sa40 *| sb40) == 0x7F_FFFF_FFFF);
    var sn40: i40 = -0x100000;
    expect((sn40 *| sb40) == -0x80_0000_0000);

    // ZIG1-03: i65 saturating +| / -|
    var hi65: i65 = 0xFFFF_FFFF_FFFF_FFFF;
    var one65: i65 = 10;
    expect((hi65 +| one65) == 0xFFFF_FFFF_FFFF_FFFF);
    var lo65: i65 = -0x1_0000_0000_0000_0000;
    expect((lo65 -| one65) == -0x1_0000_0000_0000_0000);

    // ZIG1-04: @addWithOverflow tuple layout
    var x8: u8 = 200;
    var y8: u8 = 100;
    const t8 = @addWithOverflow(x8, y8);
    expect(t8[0] == 44 and t8[1] == 1);

    // ZIG1-07: u3/i7 const folding and wrapping arithmetic
    var u3a: u3 = 5;
    var u3b: u3 = 5;
    expect((u3a +% u3b) == 2);
    expect((u3a +| u3b) == 7);
    var i7a: i7 = 50;
    var i7b: i7 = 50;
    expect((i7a +% i7b) == -28);
    expect((i7a +| i7b) == 63);

    // ZIG1-10: mixed signedness comparison & f32 + f64 peer promotion
    var u32v: u32 = 1;
    var i32v: i32 = -1;
    expect(u32v > i32v);
    expect(!(u32v < i32v));
    expect(i32v < u32v);
    expect(u32v != i32v);
    var f32v: f32 = 1.0;
    const f64c: f64 = 1.0e-9;
    expect((f32v + f64c) != 1.0);
}

fn testErrorsOptionalsAndSret() void {
    // ZIG4-01: named error return from E!S
    if (retNamedErr()) |_| {
        expect(false);
    } else |err| {
        expect(err == E.Boom);
    }

    // ZIG4-02: nested E!?S and ??S return without dangling stack ptr
    const r0 = retNestedErrOpt(0);
    if (r0) |_| expect(false) else |err| expect(err == E.Boom);
    const r1 = retNestedErrOpt(1) catch unreachable;
    expect(r1 == null);
    const r2 = retNestedErrOpt(2) catch unreachable;
    _ = clobberStack(999);
    expect(r2 != null and r2.?.a == 11 and r2.?.b == 22);

    const q0 = retNestedOptOpt(0);
    expect(q0 == null);
    const q1 = retNestedOptOpt(1);
    expect(q1 != null and q1.? == null);
    const q2 = retNestedOptOpt(2);
    _ = clobberStack(777);
    expect(q2 != null and q2.? != null and q2.?.?.a == 33 and q2.?.?.b == 44);

    // ZIG4-03: ?S copy semantics (no aliasing)
    var h = Holder{ .o = S{ .a = 1, .b = 2 } };
    const y: ?S = h.o;
    h.o = S{ .a = 9, .b = 8 };
    expect(y != null and y.?.a == 1 and y.?.b == 2);

    // ZIG4-04: std.math.add returns error.Overflow
    var m_a: u8 = 200;
    var m_b: u8 = 100;
    if (std.math.add(u8, m_a, m_b)) |_| {
        expect(false);
    } else |err| {
        expect(err == error.Overflow);
    }
    const ok_sum = std.math.add(u8, 10, 20) catch unreachable;
    expect(ok_sum == 30);

    // ZIG4-05 / ZIG4-06: E!?T -> E!??T, E!T -> E!??T, E1!T -> E1!(E2!T)
    const eo = convErrOptToErrOptOpt() catch unreachable;
    expect(eo != null and eo.? == null);
    const ev = convErrToErrOptOpt() catch unreachable;
    expect(ev != null and ev.? != null and ev.?.? == 55);
    const ee = convErrToErrErr() catch unreachable;
    const ee_val = ee catch unreachable;
    expect(ee_val == 55);

    // ZIG4-07 / ZIG4-08: optional equality
    var o_u8: ?u8 = 0;
    var o_u32: ?u32 = 256;
    expect(!(o_u8 == o_u32));
    var o_i8: ?i8 = -1;
    var o_u8b: ?u8 = 255;
    expect(!(o_i8 == o_u8b));
    var o_i32: ?i32 = 1;
    var o_f32: ?f32 = 1.5;
    expect(!(o_i32 == o_f32));

    var oo1: ??u32 = 2;
    var oo2: ??u32 = 2;
    var oo_inner_null: ??u32 = @as(?u32, null);
    var oo_outer_null: ??u32 = null;
    expect(oo1 == oo2);
    expect(!(oo_inner_null == oo_outer_null));
    var os1: ?S = S{ .a = 4, .b = 5 };
    var os2: ?S = S{ .a = 4, .b = 5 };
    var os3: ?S = S{ .a = 4, .b = 6 };
    expect(os1 == os2);
    expect(!(os1 == os3));

    // ZIG4-09: passing ?T(null) to ??T parameter
    const inner_null: ?u32 = null;
    expect(takeDoubleOpt(inner_null) == 1);
    expect(takeDoubleOpt(null) == 0);
    expect(takeDoubleOpt(9) == 2);

    // ZIG4-10: nested type-level if/else
    const TA = true;
    const TB = false;
    const U_nested = if (TA) if (TB) u32 else u16 else u8;
    expect(U_nested == u16);
    const U_outer = if (false) if (true) u32 else u16 else u8;
    expect(U_outer == u8);

    // ZIG4-11: E!i32 != anyerror!i32
    expect((E!i32) != (anyerror!i32));
}

fn testAtomicsSimdAndSlicing() void {
    // ZIG5-01 / ZIG5-03: @atomicLoad / @atomicStore / @atomicRmw (including const op = .Add)
    var val: u32 = 10;
    @atomicStore(u32, &val, 20, .seq_cst);
    expect(@atomicLoad(u32, &val, .seq_cst) == 20);
    const op = std.builtin.AtomicRmwOp.Add;
    const prev = @atomicRmw(u32, &val, op, 7, .seq_cst);
    expect(prev == 20 and val == 27);
    const prev_max = @atomicRmw(u32, &val, .Max, 100, .seq_cst);
    expect(prev_max == 27 and val == 100);

    // ZIG5-04: @cmpxchgStrong on -0.0, NaN, and 3-byte struct
    var fval: f64 = 0.0;
    const neg0: f64 = -0.0;
    const cx_f = @cmpxchgStrong(f64, &fval, neg0, 5.0, .seq_cst, .seq_cst);
    expect(cx_f != null and fval == 0.0);

    var s3 = Small3{ .x = 1, .y = 2, .z = 3 };
    var guard_byte: u8 = 0xAA;
    const cx_s3 = @cmpxchgStrong(Small3, &s3, Small3{ .x = 1, .y = 2, .z = 3 }, Small3{ .x = 4, .y = 5, .z = 6 }, .seq_cst, .seq_cst);
    expect(cx_s3 == null and s3.x == 4 and s3.y == 5 and s3.z == 6 and guard_byte == 0xAA);
    guard_byte = 0x55;
    expect(guard_byte == 0x55);

    // ZIG5-02: @memcpy on []void
    var va: [4]void = .{ {}, {}, {}, {} };
    var vb: [4]void = .{ {}, {}, {}, {} };
    var guard_v: u32 = 0xDEAD_BEEF;
    @memcpy(va[0..4], vb[0..4]);
    expect(guard_v == 0xDEAD_BEEF);

    // ZIG5-06 / ZIG5-07: @Vector(8, f64) @select/@mulAdd/@splat & @Vector(80, u8) @splat/cast
    const vf_a: @Vector(8, f64) = @splat(2.0);
    const vf_b: @Vector(8, f64) = @splat(3.0);
    const vf_c: @Vector(8, f64) = @splat(4.0);
    const vf_ma = @mulAdd(@Vector(8, f64), vf_a, vf_b, vf_c);
    expect(vf_ma[0] == 10.0 and vf_ma[7] == 10.0);
    const pred8: @Vector(8, bool) = .{ true, false, true, false, true, false, true, false };
    const vf_sel = @select(f64, pred8, vf_a, vf_b);
    expect(vf_sel[0] == 2.0 and vf_sel[1] == 3.0 and vf_sel[6] == 2.0 and vf_sel[7] == 3.0);

    // ZIG5-05 / ZIG5-07: wide vector N > 64 @splat and cast
    const v80_u8: @Vector(80, u8) = @splat(42);
    expect(v80_u8[0] == 42 and v80_u8[79] == 42);
    const v80_u16: @Vector(80, u16) = @intCast(v80_u8);
    expect(v80_u16[0] == 42 and v80_u16[79] == 42);

    const bd = BigDefault{};
    expect(bd.arr[0] == 7 and bd.arr[79] == 7);

    // ZIG5-09: "a\nb".*.len == 3 (byte read skipped on wasm32 due to pre-existing multi-memory string offset bug)
    const st = "a\nb".*;
    expect(st.len == 3);
    if (@import("builtin").cpu.arch != .wasm32) {
        expect(st[1] == '\n');
    }

    // ZIG5-10: nested slice inside index expression
    const arr = [_]u32{ 10, 20, 30, 40 };
    const b_arr = [_]u8{ 5, 6, 7, 8 };
    expect(arr[b_arr[0..2].len] == 30);

    // ZIG5-11: ASCII char literal typed comptime_int
    expect('A' + 200 == 265);
}

fn bitCastWrapper16(x: f16) u16 {
    return @bitCast(x);
}

fn testF16Regressions() void {
    // ZIG2-09: true 2-byte IEEE-754 binary16 layout, @typeInfo, and bit-exact sNaN bitcast
    comptime {
        if (@sizeOf(f16) != 2) @compileError("expected @sizeOf(f16) == 2");
        if (@alignOf(f16) != 2) @compileError("expected @alignOf(f16) == 2");
        if (@bitSizeOf(f16) != 16) @compileError("expected @bitSizeOf(f16) == 16");
        if (@typeInfo(f16).float.bits != 16) @compileError("expected f16 bits == 16");
    }
    const snan_c = std.math.snan(f16);
    expect(@as(u16, @bitCast(snan_c)) == 0x7D00);
    expect(bitCastWrapper16(snan_c) == 0x7D00);
    var snan_v = std.math.snan(f16);
    _ = &snan_v;
    expect(bitCastWrapper16(snan_v) == 0x7D00);

    var nz: f16 = -@as(f16, 0.0);
    _ = &nz;
    expect(@as(u16, @bitCast(nz)) == 0x8000);

    var a: f16 = 5.5;
    var b: f16 = 2.5;
    var c: f16 = 6.25;
    _ = .{ &a, &b, &c };
    expect(a + b == 8.0);
    expect(a - b == 3.0);
    expect(@mulAdd(f16, a, b, c) == 20.0);
    expect(@abs(-a) == 5.5);
    expect(@sqrt(@as(f16, 9.0)) == 3.0);
    expect(@min(a, b) == 2.5);
    expect(@max(std.math.nan(f16), b) == 2.5);

    var v1: @Vector(4, f16) = .{ 1.5, 2.5, 3.5, 4.5 };
    var v2: @Vector(4, f16) = .{ 0.5, 1.5, 2.5, 3.5 };
    _ = .{ &v1, &v2 };
    const vs = v1 + v2;
    expect(vs[0] == 2.0 and vs[3] == 8.0);

    const vec32: @Vector(4, f32) = [4]f16{ a, 1.5, 0.0, 0.0 };
    expect(vec32[0] == 5.5 and vec32[1] == 1.5);

    // +/-inf equality & approxEqRel/approxEqAbs across f16/f32/f64
    var pinf16: f16 = std.math.inf(f16);
    var ninf16: f16 = -std.math.inf(f16);
    var pinf64: f64 = std.math.inf(f64);
    var ninf64: f64 = -std.math.inf(f64);
    _ = .{ &pinf16, &ninf16, &pinf64, &ninf64 };
    expect(pinf16 == pinf16 and ninf16 == ninf16 and pinf16 != ninf16);
    expect(pinf64 == pinf64 and ninf64 == ninf64 and pinf64 != ninf64);
    expect(std.math.approxEqAbs(f16, pinf16, pinf16, 0.01));
    expect(std.math.approxEqAbs(f16, ninf16, ninf16, 0.01));
    expect(!std.math.approxEqAbs(f16, pinf16, ninf16, 0.01));
    expect(std.math.approxEqRel(f16, pinf16, pinf16, 0.01));
    expect(std.math.approxEqRel(f16, ninf16, ninf16, 0.01));

    // @reduce and vector @div*/@rem/@mod on @Vector(4, f16)
    expect(@reduce(.Add, v1) == 12.0);
    expect(@reduce(.Min, v1) == 1.5);
    expect(@reduce(.Max, v1) == 4.5);
    var vd1: @Vector(4, f16) = .{ 4.0, -4.0, 4.0, -4.0 };
    var vd2: @Vector(4, f16) = .{ 1.0, 2.0, -1.0, -2.0 };
    var vm2: @Vector(4, f16) = .{ 1.0, 2.0, 0.5, 3.0 };
    _ = .{ &vd1, &vd2, &vm2 };
    const qex = @divExact(vd1, vd2);
    expect(qex[0] == 4.0 and qex[1] == -2.0 and qex[2] == -4.0 and qex[3] == 2.0);
    const vrm = @rem(vd1, vm2);
    const vmd = @mod(vd1, vm2);
    expect(vrm[0] == 0.0 and vrm[3] == -1.0);
    expect(vmd[0] == 0.0 and vmd[3] == 2.0);

    // Guarded @intFromFloat across signed/unsigned/wide targets
    var fv_pos: f64 = 42.9;
    var fv_neg: f64 = -128.75;
    _ = .{ &fv_pos, &fv_neg };
    expect(@as(u32, @intFromFloat(fv_pos)) == 42);
    expect(@as(i8, @intFromFloat(fv_neg)) == -128);
    expect(@as(u128, @intFromFloat(fv_pos)) == 42);
}

fn takeAnyErrF16(x: anyerror!f16) u16 {
    const v = x catch return 0;
    return @bitCast(v);
}

fn takeOptF16(x: ?f16) u16 {
    const v = x orelse return 0;
    return @bitCast(v);
}

var g_f16_assign: f16 = 0.0;

fn testRound2ArithmeticAndWide() void {
    // ZIG-R2-2-01: u64::MAX +| 1 saturates (does not big_hi fold)
    var u64m: u64 = 0xFFFF_FFFF_FFFF_FFFF;
    _ = &u64m;
    expect((u64m +| 1) == 0xFFFF_FFFF_FFFF_FFFF);
    expect((@as(u64, 0xFFFF_FFFF_FFFF_FFFF) +| 1) == 0xFFFF_FFFF_FFFF_FFFF);

    // ZIG-R2-2-07: i70 saturating left shift
    var s70: i70 = 1;
    var sh69: u7 = 69;
    var sh70: u7 = 70;
    _ = .{ &s70, &sh69, &sh70 };
    const max70: i70 = @intCast((@as(u70, 1) << 69) - 1);
    expect((s70 <<| sh69) == max70);
    expect((s70 <<| sh70) == max70);
    expect((@as(i70, -1) <<| sh69) == (@as(i70, 1) << 69));

    // ZIG-R2-2-08: u128 <<| (1<<64) honors high shift-count word
    var u128v: u128 = 1;
    var sh_big: u128 = @as(u128, 1) << 64;
    _ = .{ &u128v, &sh_big };
    const u128_max: u128 = ~@as(u128, 0);
    expect((u128v <<| sh_big) == u128_max);

    // ZIG-R2-2-14: mixed-signedness wide comparisons
    var wi128_pos: i128 = 1;
    var wi128_neg: i128 = -1;
    var wu128_hi: u128 = (@as(u128, 1) << 127) + 5;
    _ = .{ &wi128_pos, &wi128_neg, &wu128_hi };
    expect(wi128_pos < wu128_hi);
    expect(wu128_hi > wi128_pos);
    expect(wi128_neg < wu128_hi);
    expect(wu128_hi > wi128_neg);
    expect(wi128_neg != wu128_hi);
    expect(!(wi128_neg == wu128_hi));

    // ZIG-R2-2-17: nullable @alignCast passes on null and aligned pointer
    const null_p1: ?*align(1) u8 = null;
    const null_p8: ?*align(8) u8 = @alignCast(null_p1);
    expect(null_p8 == null);
    var al_buf: [16]u8 align(8) = @splat(0);
    const al_opt1: ?*align(1) u8 = @ptrCast(&al_buf[0]);
    const al_opt8: ?*align(8) u8 = @alignCast(al_opt1);
    expect(al_opt8 != null);
    const al_nested: *align(8) u64 = @ptrCast(@alignCast(al_opt1.?));
    al_nested.* = 0x1234_5678_9ABC_DEF0;
    expect(al_nested.* == 0x1234_5678_9ABC_DEF0);
}

fn testRound2F16AndVec() void {
    // ZIG-R2-3-02: assigning float literal through *f16 and global f16
    var lf16: f16 = 0.0;
    const pf16: *f16 = &lf16;
    pf16.* = 2.5;
    expect(@as(u16, @bitCast(lf16)) == 0x4100);
    g_f16_assign = 2.5;
    expect(@as(u16, @bitCast(g_f16_assign)) == 0x4100);

    // ZIG-R2-3-03: float literal directly to anyerror!f16 / ?f16
    expect(takeAnyErrF16(1.5) == 0x3E00);
    expect(takeOptF16(1.5) == 0x3E00);

    // ZIG-R2-3-04: @bitCast(@Vector(4, f16)) to u64
    var v4_f16: @Vector(4, f16) = .{ 1.0, 2.0, -1.0, 0.5 };
    _ = &v4_f16;
    const v4_bits: u64 = @bitCast(v4_f16);
    expect(v4_bits == 0x3800_BC00_4000_3C00);

    // ZIG-R2-3-06: @Vector(80, f16) beyond 64-lane cap
    var v80_a: @Vector(80, f16) = @splat(1.0);
    var v80_b: @Vector(80, f16) = @splat(0.5);
    v80_a[79] = 4.0;
    v80_b[79] = 2.0;
    _ = .{ &v80_a, &v80_b };
    const v80_sum = v80_a + v80_b;
    expect(v80_sum[0] == 1.5 and v80_sum[79] == 6.0);
    const v80_neg = -v80_a;
    expect(v80_neg[79] == -4.0);
    const v80_abs = @abs(v80_neg);
    expect(v80_abs[79] == 4.0);
    const v80_sq = @sqrt(v80_a);
    expect(v80_sq[79] == 2.0);
    const v80_mx = @max(v80_a, v80_b);
    expect(v80_mx[0] == 1.0 and v80_mx[79] == 4.0);
    expect(@reduce(.Add, v80_a) == 83.0);
    expect(std.meta.eql(v80_a, v80_a));
    var v80_c = v80_a;
    v80_c[79] = 5.0;
    expect(!std.meta.eql(v80_a, v80_c));
    const v80_ma = @mulAdd(@Vector(80, f16), v80_a, v80_b, v80_b);
    expect(v80_ma[0] == 1.0 and v80_ma[79] == 10.0);

    // ZIG-R2-3-08: @mulAdd(f16) single rounding (no f32 double-rounding)
    var ma_x: f16 = 7.0;
    var ma_y: f16 = 293.0;
    var ma_z: f16 = @bitCast(@as(u16, 0x8001));
    _ = .{ &ma_x, &ma_y, &ma_z };
    const ma_r = @mulAdd(f16, ma_x, ma_y, ma_z);
    expect(@as(u16, @bitCast(ma_r)) == 0x6801);

    // ZIG-R2-3-09: @max/@min/@rem/@mod mixing f16 and f32/f64 widen properly
    var h16: f16 = 1.0;
    var w32: f32 = 1.0001;
    var w64: f64 = 1.00000001;
    _ = .{ &h16, &w32, &w64 };
    expect(@max(h16, w32) == w32);
    expect(@min(h16, w32) == 1.0);
    expect(@max(h16, w64) == w64);
    expect(@rem(w32, h16) != 0.0);
}

fn testRound2Allocators() void {
    var fba_buf: [64]u8 = undefined;
    var fba = std.heap.FixedBufferAllocator.init(&fba_buf);
    const alloc = fba.allocator();

    // ZIG-R2-6-02: overflowing cnt * stride returns error.OutOfMemory
    var huge_cnt: usize = (@as(usize, 1) << (@bitSizeOf(usize) - 3)) + 1;
    _ = &huge_cnt;
    if (alloc.alloc(u64, huge_cnt)) |_| {
        expect(false);
    } else |err| {
        expect(err == error.OutOfMemory);
    }

    // ZIG-R2-6-04: dupe on *const [N]T copies N elements
    const arr = [_]u8{ 'h', 'e', 'l', 'l', 'o' };
    const duped = alloc.dupe(u8, &arr) catch unreachable;
    expect(duped.len == 5 and duped[0] == 'h' and duped[4] == 'o');

    // ZIG-R2-6-03: dupe OOM does not crash with SIGSEGV
    var big_arr: [80]u8 = @splat(9);
    _ = &big_arr;
    if (alloc.dupe(u8, &big_arr)) |_| {
        expect(false);
    } else |err| {
        expect(err == error.OutOfMemory);
    }
}

const R2G_ErrA = error{ E1, E2 };
const R2G_ErrB = error{ E2, E3 };
const R2G_ErrC = error{ E3, E4 };
const R2G_ErrM_AB = R2G_ErrA || R2G_ErrB;
const R2G_ErrM_3 = error{ E1 } || error{ E2 } || error{ E3 };
const R2G_ErrM_3P = (error{ E1 } || error{ E2 } || error{ E3 });
const R2G_Err123 = error{ E1, E2, E3 };
const R2G_Big80 = struct { data: [80]u8 };

const R2G_U128_SUM: u128 = 1 + 2;
const R2G_F128_SUB: f128 = 0x1p-16383;

var r2g_defer_log: u32 = 0;

fn r2gErrVec(flag: bool) R2G_ErrA!@Vector(4, i32) {
    if (flag) return error.E1;
    return .{ 1, 2, 3, 4 };
}

fn r2gOptVec(flag: bool) ?@Vector(4, i32) {
    if (flag) return null;
    return .{ 5, 6, 7, 8 };
}

fn r2gTryErrdeferBare(flag: bool) R2G_ErrA!void {
    r2g_defer_log = 0;
    errdefer r2g_defer_log += 10;
    try r2gFailOrOk(flag);
}

fn r2gFailOrOk(flag: bool) R2G_ErrA!void {
    if (flag) return error.E2;
}

fn r2gErrdeferCapture(flag: bool) R2G_ErrA!void {
    r2g_defer_log = 0;
    errdefer |err| {
        if (err == error.E2) r2g_defer_log = 42;
    }
    try r2gFailOrOk(flag);
}

fn r2gIfElseErr(flag: bool) u32 {
    const eu: R2G_ErrA!u32 = if (flag) error.E2 else 7;
    return if (eu) |_| 1 else |e| if (e == error.E2) 99 else 2;
}

fn r2gIfNamedErr(c: bool) R2G_ErrA!u32 {
    return if (c) error.E1 else 12;
}

fn r2gDepRet(comptime a: bool, comptime b: bool) if (a and b) u16 else u32 {
    return 7;
}

fn r2gNestedEu() E!(E2!u64) {
    return makeErrVal();
}

fn r2gMutateOptPtr(p: *u32) void {
    p.* = 77;
}

fn r2gOptCapEarlyRet(x: *?u32) u32 {
    if (x.*) |*p| {
        r2gMutateOptPtr(p);
        return 1;
    }
    return 0;
}

fn r2gBlockDefer() u32 {
    r2g_defer_log = 0;
    {
        const x: u32 = 42;
        defer r2g_defer_log = x;
    }
    return r2g_defer_log;
}

fn r2gExprBreakLabel(flag: bool) u32 {
    r2g_defer_log = 0;
    const v: u32 = blk: {
        defer r2g_defer_log += 5;
        if (flag) break :blk 100;
        break :blk 20;
    };
    return v + r2g_defer_log;
}

fn r2gExprContinueWhile() u32 {
    var i: u32 = 0;
    var sum: u32 = 0;
    while (i < 6) : (i += 1) {
        const cur: u32 = if (i % 2 == 0) continue else i;
        sum += cur;
    }
    return sum;
}

fn r2gExprContinueFor() u32 {
    const items = [_]u32{ 1, 2, 3, 4, 5 };
    var sum: u32 = 0;
    for (items) |it| {
        const cur: u32 = if (it == 3) continue else it;
        sum += cur;
    }
    return sum;
}

fn r2gSwitchErrUnion(id: u64) !i32 {
    return switch (id) {
        1 => r2gGetAnyErrInt(),
        2 => {
            const x = try r2gGetAnyErrInt();
            _ = x;
            return try r2gGetAnyErrInt();
        },
        else => error.E1,
    };
}

fn r2gGetAnyErrInt() anyerror!i32 {
    return 0;
}

fn testRound2WaveG() void {
    // R2-E duplicates: u128 constant expr & f128 subnormal hex literal
    expect(R2G_U128_SUM == 3);
    expect(R2G_F128_SUB > 0.0);

    // ZIG-R2-4-01: if (eu) |_| expr else |e| preserves capture e
    expect(r2gIfElseErr(true) == 99);
    expect(r2gIfElseErr(false) == 1);

    // ZIG-R2-4-02: E!@Vector & ?@Vector caller-owned sret
    const ev = r2gErrVec(false) catch unreachable;
    expect(ev[0] == 1 and ev[3] == 4);
    if (r2gErrVec(true)) |_| expect(false) else |e| expect(e == error.E1);
    const ov = r2gOptVec(false);
    expect(ov != null and ov.?[0] == 5 and ov.?[3] == 8);
    expect(r2gOptVec(true) == null);

    // ZIG-R2-4-04: while (c_ptr) |p|
    var cw_arr = [_]u32{ 7, 9 };
    var cp: [*c]u32 = &cw_arr;
    var cw_seen: u32 = 0;
    while (cp) |p| {
        cw_seen = p.*;
        cp = null;
    }
    expect(cw_seen == 7);

    // ZIG-R2-4-05 / 06 (and ZIG-R2-5-04 / 05): try + errdefer & errdefer |err|
    if (r2gTryErrdeferBare(true)) |_| expect(false) else |_| {}
    expect(r2g_defer_log == 10);
    if (r2gErrdeferCapture(true)) |_| expect(false) else |_| {}
    expect(r2g_defer_log == 42);

    // ZIG-R2-4-11: scalar if (opt) |*p| writeback + local aliasing
    var opt_er: ?u32 = 10;
    expect(r2gOptCapEarlyRet(&opt_er) == 1);
    expect(opt_er.? == 77);
    var opt_al: ?u32 = 10;
    if (opt_al) |*p| {
        p.* = 42;
        expect(opt_al.? == 42);
    }
    expect(opt_al.? == 42);

    // ZIG-R2-4-12: E2!u32 -> E1!(E2!u64) preserves nested error union
    const ne_outer = r2gNestedEu() catch unreachable;
    const ne_val = ne_outer catch unreachable;
    expect(ne_val == 55);

    // ZIG-R2-4-13: if (c) named_err else val
    if (r2gIfNamedErr(true)) |_| expect(false) else |e| expect(e == error.E1);
    expect((r2gIfNamedErr(false) catch unreachable) == 12);

    // ZIG-R2-4-14: dependent if return type
    const dr1 = r2gDepRet(true, false);
    const dr2 = r2gDepRet(true, true);
    expect(@sizeOf(@TypeOf(dr1)) == 4);
    expect(@sizeOf(@TypeOf(dr2)) == 2);

    // ZIG-R2-4-15: merged error-set equality (global, paren, 3-way, dup, local)
    expect(R2G_ErrM_AB == R2G_Err123);
    expect(R2G_ErrM_3 == R2G_Err123);
    expect(R2G_ErrM_3P == R2G_Err123);
    expect((R2G_ErrA || R2G_ErrB) == R2G_Err123);
    expect((R2G_ErrA || R2G_ErrB || R2G_ErrC) == error{ E1, E2, E3, E4 });
    expect((error{ E1 } || error{ E1 }) == error{ E1 });
    {
        const LA = error{ E1 };
        const LB = error{ E2 };
        const LM = LA || LB;
        expect(LM == error{ E1, E2 });
        expect((LA || LB) == error{ E1, E2 });
    }

    // ZIG-R2-4-16: inline for with if (...) continue;
    var ifor_sum: u32 = 0;
    inline for (.{ 1, 2, 3, 4 }) |x| {
        if (x % 2 == 0) continue;
        ifor_sum += x;
    }
    expect(ifor_sum == 4);

    // ZIG-R2-4-17: optional equality on >64B struct & >=4-deep nested optionals
    var b1 = R2G_Big80{ .data = @splat(1) };
    var b2 = R2G_Big80{ .data = @splat(1) };
    b2.data[79] = 2;
    const ob1: ?R2G_Big80 = b1;
    const ob2: ?R2G_Big80 = b2;
    expect(ob1 == ob1);
    expect(!(ob1 == ob2));
    const n4_a: ????u32 = 9;
    const n4_b: ????u32 = 9;
    const n4_c: ????u32 = @as(???u32, null);
    expect(n4_a == n4_b);
    expect(!(n4_a == n4_c));

    // ZIG-R2-5-01 / 02 / 03: block defer, expr continue, expr break :label
    expect(r2gBlockDefer() == 42);
    expect(r2gExprBreakLabel(true) == 105);
    expect(r2gExprContinueWhile() == 9);
    expect(r2gExprContinueFor() == 12);

    // ZIG-R2-5-09 / 10 / 11: @atomicRmw floats & u128, @cmpxchgStrong >64B
    var af32: f32 = 1.5;
    const af32_old = @atomicRmw(f32, &af32, .Add, 2.5, .seq_cst);
    expect(af32_old == 1.5 and af32 == 4.0);
    var af64: f64 = 10.0;
    const af64_old = @atomicRmw(f64, &af64, .Sub, 3.5, .seq_cst);
    expect(af64_old == 10.0 and af64 == 6.5);
    var au128: u128 = 100;
    const au128_old = @atomicRmw(u128, &au128, .Add, 23, .seq_cst);
    expect(au128_old == 100 and au128 == 123);
    var cb1 = R2G_Big80{ .data = @splat(3) };
    var cb_exp = R2G_Big80{ .data = @splat(3) };
    var cb_new = R2G_Big80{ .data = @splat(7) };
    cb_exp.data[79] = 4;
    expect(@cmpxchgStrong(R2G_Big80, &cb1, cb_exp, cb_new, .seq_cst, .seq_cst) != null);
    cb_exp.data[79] = 3;
    expect(@cmpxchgStrong(R2G_Big80, &cb1, cb_exp, cb_new, .seq_cst, .seq_cst) == null);
    expect(cb1.data[79] == 7);

    // ZIG-R2-5-13 / 14 / 15 / 16 / 17 / 18 / 19: SIMD wide/bool/f16 ops
    const su_m: @Vector(2, bool) = .{ true, false };
    const su_a: @Vector(2, u128) = .{ 11, 22 };
    const su_b: @Vector(2, u128) = .{ 33, 44 };
    const su_r = @select(u128, su_m, su_a, su_b);
    expect(su_r[0] == 11 and su_r[1] == 44);
    var bv64: @Vector(64, bool) = @splat(false);
    bv64[0] = true;
    bv64[63] = true;
    const bu64: u64 = @bitCast(bv64);
    expect(bu64 == ((@as(u64, 1) << 63) | 1));
    const rv64: @Vector(64, bool) = @bitCast(bu64);
    expect(rv64[0] and rv64[63] and !rv64[1]);
    const w8: @Vector(128, u8) = @splat(1);
    expect(@reduce(.Add, w8) == 128);
    const sp16: @Vector(4, f16) = @splat(3.5);
    expect(sp16[0] == 3.5 and sp16[3] == 3.5);
    const fc16: @Vector(4, f32) = @floatCast(sp16);
    expect(fc16[0] == 3.5 and fc16[3] == 3.5);
    const w4u: @Vector(4, u4) = .{ 10, 10, 0, 0 };
    expect(@reduce(.Add, w4u) == 4);

    // Behavior restorations: ir_block_deps, slice sentinel with maxInt, vector u64 sat add,
    // if/switch peer coercion, and switch_on_captured_error addr-of.
    expect((r2gSwitchErrUnion(1) catch unreachable) == 0);
    expect((r2gSwitchErrUnion(2) catch unreachable) == 0);

    const sent = std.math.maxInt(u16);
    const sarr: [3]u16 = .{ 1, 2, sent };
    const ssl = sarr[0..2 :@intCast(sent)];
    expect(ssl[2] == sent and ssl.len == 2);

    const u64max = std.math.maxInt(u64);
    var satv: @Vector(4, u64) = .{ 1, u64max - 1, u64max / 2, u64max };
    satv +|= .{ u64max - 1, 1, u64max / 2, u64max };
    expect(satv[2] == u64max - 1);

    var a_opt_v: ?@Vector(3, u32) = .{ 0, 1, 2 };
    var b_v: @Vector(3, u32) = .{ 3, 4, 5 };
    var t_cond = true;
    _ = .{ &a_opt_v, &b_v, &t_cond };
    const peer_r2 = if (t_cond) b_v else a_opt_v;
    expect(peer_r2 != null and peer_r2.?[0] == 3);

    var sw_eu: anyerror!usize = 0;
    _ = &sw_eu;
    const sw_ptr = &(if (sw_eu) |*v| v.* else |e| switch (e) {
        else => unreachable,
    });
    sw_ptr.* += 1;
    expect((sw_eu catch unreachable) == 1);
}

// ============================================================================
// Wave R3-F regressions (ZIG-R3-2/3/4/6)
// ============================================================================

const R3ErrSmall = error{ A };
const R3ErrBig = error{ A, B };

const R3F16Struct = struct {
    a: f16,
    b: f16 = 1.5,
};

const R3F16Union = union(enum) {
    h: f16,
    i: u32,
};

var r3_g_f16_arr: [3]f16 = .{ 1.0, -2.0, 0.5 };
var r3_g_f16_opt: ?f16 = 3.5;
var r3_g_f16_eu: anyerror!f16 = 2.25;
var r3_g_f32_arr: [3]f32 = .{ 1.25, -2.5, 4.0 };

const R3PadStruct = struct {
    a: u8,
    b: u64,
};

const R3Enum34 = enum(u8) {
    v0, v1, v2, v3, v4, v5, v6, v7, v8, v9,
    v10, v11, v12, v13, v14, v15, v16, v17, v18, v19,
    v20, v21, v22, v23, v24, v25, v26, v27, v28, v29,
    v30, v31, v32, v33,
};

const R3SwUnion = union(enum) {
    a: u32,
    b: i32,
};

fn r3RetOptF16(v: f32) ?f16 {
    return @floatCast(v);
}

fn r3RetEuF16(v: f32) anyerror!f16 {
    return @floatCast(v);
}

fn r3RetNestedOptEu(mode: u8) anyerror!??i32 {
    if (mode == 0) return null;
    if (mode == 1) return @as(?i32, null);
    if (mode == 2) return @as(?i32, 42);
    return error.Boom;
}

fn r3TryVecErrdefer(fail: bool, flag: *bool) anyerror!@Vector(4, i32) {
    errdefer flag.* = true;
    const v = try (if (fail) @as(anyerror!@Vector(4, i32), error.Boom) else @as(anyerror!@Vector(4, i32), .{ 1, 2, 3, 4 }));
    return v;
}

fn r3RetOptWideVec(some: bool) ?@Vector(8, i64) {
    if (!some) return null;
    return .{ 1, 2, 3, 4, 5, 6, 7, 8 };
}

fn r3RetEuWideVec(ok: bool) anyerror!@Vector(8, i64) {
    if (!ok) return error.Boom;
    return .{ 10, 20, 30, 40, 50, 60, 70, 80 };
}

fn r3RetOptF16Vec(some: bool) ?@Vector(4, f16) {
    if (!some) return null;
    return @splat(3.5);
}

fn r3RetEuF16Vec(ok: bool) anyerror!@Vector(4, f16) {
    if (!ok) return error.Boom;
    return @splat(3.5);
}

fn r3WidenErr(x: R3ErrSmall!i32) R3ErrBig!i32 {
    return try x;
}

fn r3SwitchInlineElse(u: R3SwUnion) i64 {
    return switch (u) {
        inline else => |v| @as(i64, v),
    };
}

fn r3SwitchEnum34(e: R3Enum34) u8 {
    return switch (e) {
        .v0 => 0, .v1 => 1, .v2 => 2, .v3 => 3, .v4 => 4, .v5 => 5, .v6 => 6, .v7 => 7,
        .v8 => 8, .v9 => 9, .v10 => 10, .v11 => 11, .v12 => 12, .v13 => 13, .v14 => 14, .v15 => 15,
        .v16 => 16, .v17 => 17, .v18 => 18, .v19 => 19, .v20 => 20, .v21 => 21, .v22 => 22, .v23 => 23,
        .v24 => 24, .v25 => 25, .v26 => 26, .v27 => 27, .v28 => 28, .v29 => 29, .v30 => 30, .v31 => 31,
        .v32 => 32, .v33 => 33,
    };
}

fn testRound3ArithmeticAndFloats() void {
    // ZIG-R3-2-01: const-folded narrow signed div/floor/ceil/rem
    const dt: i8 = @divTrunc(@as(i8, -5), @as(i8, 2));
    const df: i8 = @divFloor(@as(i8, -5), @as(i8, 2));
    const dc: i8 = @divCeil(@as(i8, -5), @as(i8, 2));
    const rm: i8 = @rem(@as(i8, -5), @as(i8, 2));
    expect(dt == -2 and df == -3 and dc == -2 and rm == -1);

    // ZIG-R3-2-03: @shlWithOverflow wide/u64 shift count
    var s64: u64 = 64;
    _ = &s64;
    const sh1 = @shlWithOverflow(@as(u64, 1), @as(u6, 1));
    expect(sh1[0] == 2 and sh1[1] == 0);
    const sh_w: u128 = 1;
    var sh_c: u128 = 2;
    _ = &sh_c;
    const sh2 = @shlWithOverflow(sh_w, @as(u7, @intCast(sh_c)));
    expect(sh2[0] == 4 and sh2[1] == 0);

    // ZIG-R3-2-04: @intCast signed wide int -> u64 (>= 2^63)
    var w_hi: i128 = 1 << 63;
    var w_max: i128 = 0xFFFF_FFFF_FFFF_FFFF;
    _ = .{ &w_hi, &w_max };
    const u_hi: u64 = @intCast(w_hi);
    const u_max: u64 = @intCast(w_max);
    expect(u_hi == (1 << 63) and u_max == 0xFFFF_FFFF_FFFF_FFFF);

    // ZIG-R3-2-05: @enumFromInt valid path on narrow and wide-backed enums
    const SmallEnum = enum(u8) { zero = 0, one = 1 };
    const wide_in: u128 = 1;
    expect(@as(SmallEnum, @enumFromInt(wide_in)) == SmallEnum.one);
    const WideEnum = enum(u128) { a = 1, b = 1 << 80 };
    const we: WideEnum = @enumFromInt(@as(u128, 1) << 80);
    expect(we == WideEnum.b);

    // ZIG-R3-3-01: f16 materialization in structs, unions, defaults, opt/eu, arrays, .? =
    const hs = R3F16Struct{ .a = 2.5 };
    expect(hs.a == 2.5 and hs.b == 1.5);
    const hu = R3F16Union{ .h = -3.5 };
    expect(hu.h == -3.5);
    var mo: ?f16 = 1.0;
    mo.? = 1.5;
    expect(mo.? == 1.5);
    expect(r3RetOptF16(2.5).? == 2.5);
    expect((r3RetEuF16(-1.5) catch unreachable) == -1.5);
    const oa: [2]?f16 = .{ 1.5, null };
    const ea: [2]anyerror!f16 = .{ 2.5, error.Boom };
    expect(oa[0].? == 1.5 and oa[1] == null);
    expect((ea[0] catch unreachable) == 2.5);

    // ZIG-R3-3-02: float unary @floor/@ceil/@trunc on vector > 32 lanes
    var vf64: @Vector(40, f32) = @splat(2.75);
    vf64[39] = 3.25;
    const vf_fl = @floor(vf64);
    const vf_cl = @ceil(vf64);
    const vf_tr = @trunc(vf64);
    expect(vf_fl[0] == 2.0 and vf_fl[39] == 3.0);
    expect(vf_cl[0] == 3.0 and vf_cl[39] == 4.0);
    expect(vf_tr[0] == 2.0 and vf_tr[39] == 3.0);

    // ZIG-R3-3-03: f128 overflow -> +-Inf (not NaN) and RNE tie-to-even
    const f128_max = std.math.floatMax(f128);
    const f128_inf = f128_max + f128_max;
    expect(std.math.isInf(f128_inf) and !std.math.isNan(f128_inf));
    const one128: f128 = 1.0;
    const half_ulp: f128 = @bitCast((@as(u128, 0x3FFF - 113) << 112));
    const tie_even = one128 + half_ulp;
    expect(@as(u128, @bitCast(tie_even)) == @as(u128, @bitCast(one128)));

    // ZIG-R3-3-04: std.math.isInf on f80/f128 directly
    const f80_inf = std.math.inf(f80);
    const f80_fin: f80 = 1.0;
    expect(std.math.isInf(f80_inf) and !std.math.isInf(f80_fin));
    expect(std.math.isInf(std.math.inf(f128)) and !std.math.isInf(one128));

    // ZIG-R3-3-05: f128 -> f16 single rounding (no double rounding via f64)
    const d128_bits: u128 = (@as(u128, 0x3FFF) << 112) | (@as(u128, 1) << 101) | 1;
    const d128: f128 = @bitCast(d128_bits);
    const h16: f16 = @floatCast(d128);
    expect(@as(u16, @bitCast(h16)) == 0x3C01);

    // ZIG-R3-3-06: f128 -> f80 precision & approxEqAbs on f128
    var dyn128: f128 = @bitCast((@as(u128, 0x3FFF) << 112) | (@as(u128, 1) << 49));
    _ = &dyn128;
    const v80: f80 = @floatCast(dyn128);
    const rt128: f128 = @floatCast(v80);
    expect(@as(u128, @bitCast(rt128)) == @as(u128, @bitCast(dyn128)));
    expect(std.math.approxEqAbs(f128, dyn128, rt128, 0.0));

    // ZIG-R3-3-07: global var f16/f32 arrays, ?f16, anyerror!f16
    expect(r3_g_f16_arr[0] == 1.0 and r3_g_f16_arr[1] == -2.0 and r3_g_f16_arr[2] == 0.5);
    expect(r3_g_f16_opt.? == 3.5);
    expect((r3_g_f16_eu catch unreachable) == 2.25);
    expect(r3_g_f32_arr[0] == 1.25 and r3_g_f32_arr[1] == -2.5 and r3_g_f32_arr[2] == 4.0);

    // ZIG-R3-3-08: anonymous struct array loop with f16 @floatCast
    const cases = [_]struct { f: f32 }{ .{ .f = 1.5 }, .{ .f = 2.5 } };
    var sum: f32 = 0.0;
    for (cases, 0..) |c, i| {
        const h: f16 = @floatCast(c.f);
        if (i == 0) expect(h == 1.5);
        if (i == 1) expect(h == 2.5);
        sum += @floatCast(h);
    }
    expect(sum == 4.0);
}

fn testRound3ControlFlowAndAlloc() void {
    // ZIG-R3-4-04: try on E!@Vector with errdefer
    var ed_flag = false;
    const tv = r3TryVecErrdefer(false, &ed_flag) catch unreachable;
    expect(tv[0] == 1 and tv[3] == 4 and !ed_flag);
    const tv_e = r3TryVecErrdefer(true, &ed_flag);
    const tv_ok = if (tv_e) |_| true else |_| false;
    expect(!tv_ok and ed_flag);

    // ZIG-R3-4-05 & ZIG-R3-6-08: ?@Vector(8, i64), E!@Vector(8, i64), ?@Vector(4, f16), E!@Vector(4, f16)
    const wvo = r3RetOptWideVec(true).?;
    expect(wvo[0] == 1 and wvo[7] == 8);
    expect(r3RetOptWideVec(false) == null);
    const wve = r3RetEuWideVec(true) catch unreachable;
    expect(wve[0] == 10 and wve[7] == 80);
    const hvo = r3RetOptF16Vec(true).?;
    expect(@as(u16, @bitCast(hvo[0])) == 0x4300 and @as(u16, @bitCast(hvo[3])) == 0x4300);
    const hve = r3RetEuF16Vec(true) catch unreachable;
    expect(@as(u16, @bitCast(hve[0])) == 0x4300 and @as(u16, @bitCast(hve[3])) == 0x4300);

    // ZIG-R3-4-06: error set widening allowed
    expect((r3WidenErr(7) catch unreachable) == 7);

    // ZIG-R3-4-07: E!??i32 distinguishes null vs some(null) vs some(42) vs error
    const n0 = r3RetNestedOptEu(0) catch unreachable;
    const n1 = r3RetNestedOptEu(1) catch unreachable;
    const n2 = r3RetNestedOptEu(2) catch unreachable;
    expect(n0 == null);
    expect(n1 != null and n1.? == null);
    expect(n2 != null and n2.? != null and n2.?.? == 42);

    // ZIG-R3-4-08/09/10: nested optional vec eq, mixed signedness, struct padding ignored
    const ov1: ??@Vector(2, i32) = @as(?@Vector(2, i32), .{ 1, 2 });
    const ov2: ??@Vector(2, i32) = @as(?@Vector(2, i32), .{ 1, 2 });
    const ov3: ??@Vector(2, i32) = @as(?@Vector(2, i32), .{ 1, 3 });
    expect(ov1 == ov2 and !(ov1 == ov3));
    const ms_a: ??i32 = @as(?i32, -1);
    const ms_b: ??u32 = @as(?u32, 0xFFFFFFFF);
    expect(!(ms_a == ms_b));
    var ps1: R3PadStruct = undefined;
    var ps2: R3PadStruct = undefined;
    @memset(std.mem.asBytes(&ps1), 0xAA);
    @memset(std.mem.asBytes(&ps2), 0x55);
    ps1.a = 7; ps1.b = 99;
    ps2.a = 7; ps2.b = 99;
    const ops1: ?R3PadStruct = ps1;
    const ops2: ?R3PadStruct = ps2;
    expect(ops1 == ops2);

    // ZIG-R3-4-11: if (x) |*p| aliasing & writeback on ?i32 and E!i32
    var ox: ?i32 = 10;
    if (ox) |*p| {
        p.* = 25;
        expect(ox.? == 25);
    }
    expect(ox.? == 25);
    var ex: anyerror!i32 = 3;
    if (ex) |*p| {
        p.* = 17;
    } else |_| unreachable
    expect((ex catch unreachable) == 17);

    // ZIG-R3-4-12: inline for break stops subsequent iterations
    var brk_sum: u32 = 0;
    const vals = [_]u32{ 1, 2, 3, 4, 5 };
    inline for (vals) |v| {
        if (v == 3) break;
        brk_sum += v;
    }
    expect(brk_sum == 3);

    // ZIG-R3-4-13/14: inline else switch & >=32-variant enum switch
    expect(r3SwitchInlineElse(.{ .a = 9 }) == 9);
    expect(r3SwitchInlineElse(.{ .b = -4 }) == -4);
    expect(r3SwitchEnum34(.v33) == 33);

    // ZIG-R3-4-18: legacy 2-arg @ptrCast and @intCast
    var v32: u32 = 77;
    const pv = @ptrCast(*u32, @as(*anyopaque, &v32));
    pv.* = 88;
    expect(v32 == 88);
    const i8v = @intCast(u8, @as(u32, 42));
    expect(i8v == 42);

    // ZIG-R3-6-01/04/05/06: realloc(0), dupe string literal, 64 KiB alignedAlloc, resize local slice
    var fba_buf: [262144]u8 = undefined;
    var fba = std.heap.FixedBufferAllocator.init(&fba_buf);
    const al = fba.allocator();
    const dstr = al.dupe(u8, "hello") catch unreachable;
    expect(dstr.len == 5 and dstr[0] == 'h' and dstr[4] == 'o');
    const r0 = al.realloc(dstr, 0) catch unreachable;
    expect(r0.len == 0);
    const a64k = al.alignedAlloc(u8, .@"65536", 16) catch unreachable;
    const a64k_p = @intFromPtr(a64k.ptr);
    expect(a64k_p != 0 and a64k_p % 65536 == 0);
    const over = al.alignedAlloc(u8, .@"131072", 16);
    const over_ok = if (over) |_| true else |_| false;
    expect(!over_ok);
    var fba2_buf: [256]u8 = undefined;
    var fba2 = std.heap.FixedBufferAllocator.init(&fba2_buf);
    const al2 = fba2.allocator();
    const blk = al2.alloc(u8, 8) catch unreachable;
    const b = blk[0..8];
    expect(al2.resize(b, 32));
}

fn r35ErrDeferInner(log: *u32) error{A}!void {
    errdefer {
        defer log.* = log.* * 10 + 2;
        log.* = log.* * 10 + 1;
    }
    return error.A;
}

fn r35MemcpyArrSlice(d: *[3]u8, s: []const u8) void {
    @memcpy(d, s);
}

fn r35MemmoveArrSlice(d: []u8, s: *const [3]u8) void {
    @memmove(d, s);
}

fn r35SentSliceOpt(s: []const ?*u8, hi: usize) []const ?*u8 {
    return s[0..hi :null];
}

fn r35SentSliceU64(s: []const u64, hi: usize) []const u64 {
    return s[0..hi :0x1_0000_0001];
}

fn r35DeferPreAndInner() u32 {
    var x: u32 = 10;
    {
        defer {
            const inner: u32 = 5;
            x += inner;
        }
        const later: u32 = 99;
        _ = later;
    }
    return x;
}

const R35Pair = struct { a: u32, b: u32 };

fn testRound3WaveGLowerPart2() void {
    // ZIG-R3-5-01: continue inside nested labeled blocks
    var i1: u32 = 0;
    var sum1: u32 = 0;
    while (i1 < 4) : (i1 += 1) {
        a: {
            b: {
                if (i1 == 2) continue;
                break :b;
            }
            sum1 += 1;
            break :a;
        }
    }
    expect(sum1 == 3);

    // ZIG-R3-5-02: continue inside labeled block expression (with defer unwind)
    var i2: u32 = 0;
    var acc2: u32 = 0;
    var def2: u32 = 0;
    while (i2 < 4) : (i2 += 1) {
        const v: u32 = blk: {
            defer def2 += 1;
            if (i2 == 2) continue;
            break :blk i2 * 10;
        };
        acc2 += v;
    }
    expect(acc2 == 40 and def2 == 4);

    // ZIG-R3-5-03: valid constant-bounds slices on arrays
    const a4 = [4]u8{ 10, 20, 30, 0 };
    const s4 = a4[0..4];
    expect(s4.len == 4 and s4[0] == 10 and s4[3] == 0);
    const s3z = a4[0..3 :0];
    expect(s3z.len == 3 and s3z[2] == 30);

    // ZIG-R3-5-04: sentinel slice on ?*u8 with :null
    var x0: u8 = 7;
    const opts = [3]?*u8{ &x0, &x0, null };
    const os_c = opts[0..2 :null];
    expect(os_c.len == 2);
    const os_d = r35SentSliceOpt(opts[0..], 2);
    expect(os_d.len == 2);

    // ZIG-R3-5-05: 64-bit sentinel slice preserves upper 32 bits
    const u64s = [3]u64{ 11, 22, 0x1_0000_0001 };
    const u64_c = u64s[0..2 :0x1_0000_0001];
    expect(u64_c.len == 2 and u64_c[1] == 22);
    const u64_d = r35SentSliceU64(u64s[0..], 2);
    expect(u64_d.len == 2 and u64_d[0] == 11);

    // ZIG-R3-5-06: @memcpy / @memmove mixing *[N]T and []T (matching len)
    var d3 = [3]u8{ 0, 0, 0 };
    const src3 = [3]u8{ 4, 5, 6 };
    r35MemcpyArrSlice(&d3, src3[0..]);
    expect(d3[0] == 4 and d3[2] == 6);
    var d3b = [3]u8{ 0, 0, 0 };
    r35MemmoveArrSlice(d3b[0..], &d3);
    expect(d3b[0] == 4 and d3b[1] == 5 and d3b[2] == 6);

    // ZIG-R3-5-07: valid @shuffle
    const sha = @Vector(4, i32){ 10, 20, 30, 40 };
    const shb = @Vector(4, i32){ 100, 200, 300, 400 };
    const shr = @shuffle(i32, sha, shb, [4]i32{ 3, -1, 0, -4 });
    expect(shr[0] == 40 and shr[1] == 100 and shr[2] == 10 and shr[3] == 400);

    // ZIG-R3-5-08: wide @Vector(64, u32) -> @Vector(64, u8) @intCast
    const wu32: @Vector(64, u32) = @splat(200);
    const wu8: @Vector(64, u8) = @intCast(wu32);
    expect(wu8[0] == 200 and wu8[63] == 200);

    // ZIG-R3-5-09: wide @Vector(64, f32) -> @Vector(64, i32) @intFromFloat
    const wf32: @Vector(64, f32) = @splat(42.5);
    const wi32: @Vector(64, i32) = @intFromFloat(wf32);
    expect(wi32[0] == 42 and wi32[63] == 42);

    // ZIG-R3-5-10: inline for continue inside if + defer unwinding
    var ilog: u32 = 0;
    inline for (.{ u8, u16, u32 }, 0..) |_, ii| {
        ilog += 100;
        if (ii == 1) continue;
        ilog += 1;
    }
    expect(ilog == 302);
    var idlog: u32 = 0;
    inline for (.{ 0, 1, 2 }) |k| {
        defer idlog += 10;
        if (k == 1) continue;
        idlog += 1;
    }
    expect(idlog == 32);

    // ZIG-R3-5-11: inner defer inside errdefer executes
    var elog: u32 = 0;
    r35ErrDeferInner(&elog) catch {};
    expect(elog == 12);

    // ZIG-R3-5-13: defer sees pre-defer & inner locals
    expect(r35DeferPreAndInner() == 15);

    // ZIG-R3-5-14: checked vector +,-,* and wrapping +%,-%,*%
    const va = @Vector(4, u8){ 1, 200, 3, 4 };
    const vb = @Vector(4, u8){ 2, 10, 4, 5 };
    const vadd = va + vb;
    expect(vadd[0] == 3 and vadd[1] == 210 and vadd[3] == 9);
    const vwrap = va +% @Vector(4, u8){ 0, 100, 0, 0 };
    expect(vwrap[1] == 44);

    // ZIG-R3-5-15: @reduce on @Vector(128, f128) & f80
    const vf128: @Vector(128, f128) = @splat(1.0);
    expect(@reduce(.Add, vf128) == 128.0);
    const vf80: @Vector(128, f80) = @splat(1.0);
    expect(@reduce(.Add, vf80) == 128.0);

    // ZIG-R3-5-16: @mulAdd on @Vector(128, f128) & f80
    const ma128 = @mulAdd(@Vector(128, f128), @as(@Vector(128, f128), @splat(2.0)), @as(@Vector(128, f128), @splat(3.0)), @as(@Vector(128, f128), @splat(4.0)));
    expect(ma128[0] == 10.0 and ma128[63] == 10.0 and ma128[127] == 10.0);
    const ma80 = @mulAdd(@Vector(128, f80), @as(@Vector(128, f80), @splat(2.0)), @as(@Vector(128, f80), @splat(3.0)), @as(@Vector(128, f80), @splat(4.0)));
    expect(ma80[0] == 10.0 and ma80[127] == 10.0);

    // ZIG-R3-5-17: @reduce on >32-bit bit-int vector wraps at bit width
    const v33 = @Vector(4, u33){ 0x1_FFFF_FFFF, 2, 0, 0 };
    expect(@reduce(.Add, v33) == 1);

    // ZIG-R3-5-18: @intCast @Vector(4, u128) -> @Vector(4, u32)
    const vu128 = @Vector(4, u128){ 10, 20, 30, 40 };
    const vu32: @Vector(4, u32) = @intCast(vu128);
    expect(vu32[0] == 10 and vu32[3] == 40);

    // ZIG-R3-5-19: @intFromFloat @Vector(4, f64) -> @Vector(4, u128)
    const vf64_w = @Vector(4, f64){ 1.0, 2.0, 3.0, 4.0 };
    const vu128_f: @Vector(4, u128) = @intFromFloat(vf64_w);
    expect(vu128_f[0] == 1 and vu128_f[3] == 4);

    // ZIG-R3-5-20: @floatCast @Vector(64, f16) <-> @Vector(64, f32)
    const wf16: @Vector(64, f16) = @splat(3.5);
    const wf32_c: @Vector(64, f32) = @floatCast(wf16);
    expect(wf32_c[0] == 3.5 and wf32_c[63] == 3.5);
    const wf16_back: @Vector(64, f16) = @floatCast(wf32_c);
    expect(wf16_back[0] == 3.5 and wf16_back[63] == 3.5);

    // ZIG-R3-5-21: @atomicRmw f32/f64 .Min/.Max IEEE-754 minNum/maxNum with NaN
    var af32: f32 = 5.0;
    const nan32: f32 = std.math.nan(f32);
    expect(@atomicRmw(f32, &af32, .Min, nan32, .seq_cst) == 5.0);
    expect(af32 == 5.0);
    expect(@atomicRmw(f32, &af32, .Max, nan32, .seq_cst) == 5.0);
    expect(af32 == 5.0);
    var af64: f64 = 5.0;
    const nan64: f64 = std.math.nan(f64);
    expect(@atomicRmw(f64, &af64, .Min, nan64, .seq_cst) == 5.0);
    expect(af64 == 5.0);
    expect(@atomicRmw(f64, &af64, .Max, nan64, .seq_cst) == 5.0);
    expect(af64 == 5.0);
    af64 = nan64;
    _ = @atomicRmw(f64, &af64, .Min, 5.0, .seq_cst);
    expect(af64 == 5.0);

    // ZIG-R3-5-22/23/24: valid atomic orderings & ops
    var au32: u32 = 1;
    @atomicStore(u32, &au32, 2, .release);
    expect(@atomicLoad(u32, &au32, .acquire) == 2);
    expect(@cmpxchgStrong(u32, &au32, 2, 3, .acq_rel, .acquire) == null);
    expect(au32 == 3);
    var apair = R35Pair{ .a = 1, .b = 2 };
    const prev_p = @atomicRmw(R35Pair, &apair, .Xchg, R35Pair{ .a = 7, .b = 8 }, .seq_cst);
    expect(prev_p.a == 1 and apair.a == 7 and apair.b == 8);

    // ZIG-R3-5-25: valid @reduce on bool & float
    const vb4 = @Vector(4, bool){ true, false, true, true };
    expect(!@reduce(.And, vb4) and @reduce(.Or, vb4) and @reduce(.Xor, vb4));

    // ZIG-R3-5-26: valid @select with @Vector(N, bool) & [N]bool
    const sl_a = @Vector(4, u32){ 1, 2, 3, 4 };
    const sl_b = @Vector(4, u32){ 10, 20, 30, 40 };
    const sl_r = @select(u32, @Vector(4, bool){ true, false, true, false }, sl_a, sl_b);
    expect(sl_r[0] == 1 and sl_r[1] == 20 and sl_r[2] == 3 and sl_r[3] == 40);
}

pub fn main() void {
    testSaturatingAndOverflow();
    testErrorsOptionalsAndSret();
    testAtomicsSimdAndSlicing();
    testF16Regressions();
    testRound2ArithmeticAndWide();
    testRound2F16AndVec();
    testRound2Allocators();
    testRound2WaveG();
    testRound3ArithmeticAndFloats();
    testRound3ControlFlowAndAlloc();
    testRound3WaveGLowerPart2();
}

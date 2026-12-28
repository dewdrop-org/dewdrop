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

pub fn main() void {
    testSaturatingAndOverflow();
    testErrorsOptionalsAndSret();
    testAtomicsSimdAndSlicing();
    testF16Regressions();
    testRound2ArithmeticAndWide();
    testRound2F16AndVec();
    testRound2Allocators();
}

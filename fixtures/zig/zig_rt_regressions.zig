const std = @import("std");
const expect = std.testing.expect;
const expectEqual = std.testing.expectEqual;

extern fn zig_rt_alloc_create_stack(cap_bytes: u64, track_leaks: u32) usize;
extern fn zig_rt_alloc_raw(alloc_hdr: usize, nbytes: u64, log2_align: u32) usize;
extern fn zig_rt_alloc_free(alloc_hdr: usize, ptr: usize, old_len: u64) void;
extern fn zig_rt_alloc_remap(alloc_hdr: usize, ptr: usize, old_len: u64, log2_align: u32, new_len: u64) usize;
extern fn zig_rt_alloc_destroy(alloc_hdr: usize) u64;
extern fn zig_rt_alloc_live_count(alloc_hdr: usize) u64;
extern fn zig_rt_vtable_alloc(ctx: usize, len: usize, alignment: u32, ret_addr: usize) usize;
extern fn zig_rt_wide_shr(dst: usize, a: usize, shift: u32, bits: u32, is_signed: u32) void;

test "ZIG6-02: allocator alignment honors valid aligns and rejects oversized log2_align" {
    const hdr = zig_rt_alloc_create_stack(65536, 1);
    try expect(hdr != 0);

    // Valid alignments: 1, 8, 16, 64, 4096 bytes
    const p1 = zig_rt_alloc_raw(hdr, 7, 0);
    try expect(p1 != 0);
    const p8 = zig_rt_alloc_raw(hdr, 13, 3);
    try expect(p8 != 0 and (p8 % 8) == 0);
    const p16 = zig_rt_alloc_raw(hdr, 24, 4);
    try expect(p16 != 0 and (p16 % 16) == 0);
    const p64 = zig_rt_alloc_raw(hdr, 32, 6);
    try expect(p64 != 0 and (p64 % 64) == 0);
    const p4k = zig_rt_alloc_raw(hdr, 64, 12);
    try expect(p4k != 0 and (p4k % 4096) == 0);

    // Oversized alignments (> 16, i.e., > 64 KiB) MUST return 0 (OOM), never misaligned ptr
    try expectEqual(@as(usize, 0), zig_rt_alloc_raw(hdr, 16, 17));
    try expectEqual(@as(usize, 0), zig_rt_alloc_raw(hdr, 16, 20));
    try expectEqual(@as(usize, 0), zig_rt_alloc_raw(hdr, 16, 31));
    try expectEqual(@as(usize, 0), zig_rt_alloc_raw(hdr, 16, 63));
    try expectEqual(@as(usize, 0), zig_rt_vtable_alloc(hdr, 16, 20, 0));
    try expectEqual(@as(usize, 0), zig_rt_vtable_alloc(hdr, 16, 0xFF00 | 17, 0));

    zig_rt_alloc_free(hdr, p4k, 64);
    zig_rt_alloc_free(hdr, p64, 32);
    zig_rt_alloc_free(hdr, p16, 24);
    zig_rt_alloc_free(hdr, p8, 13);
    zig_rt_alloc_free(hdr, p1, 7);
    try expectEqual(@as(u64, 0), zig_rt_alloc_destroy(hdr));
}

test "ZIG6-02: high alignment 64 KiB works on 64-bit Linux" {
    if (@import("builtin").os.tag == .linux and @sizeOf(usize) == 8) {
        const hdr = zig_rt_alloc_create_stack(262144, 1);
        try expect(hdr != 0);
        const p64k = zig_rt_alloc_raw(hdr, 128, 16);
        try expect(p64k != 0 and (p64k % 65536) == 0);
        zig_rt_alloc_free(hdr, p64k, 128);
        try expectEqual(@as(u64, 0), zig_rt_alloc_destroy(hdr));
    }
}

test "ZIG6-03: alloc/free/remap reuse without overlapping live blocks" {
    const hdr = zig_rt_alloc_create_stack(65536, 1);
    try expect(hdr != 0);

    const a = zig_rt_alloc_raw(hdr, 32, 3);
    const b = zig_rt_alloc_raw(hdr, 32, 3);
    try expect(a != 0 and b != 0 and a != b);
    try expect(b >= a + 32 or a >= b + 32);

    // Free non-top block `a`, verify `b` remains live and next alloc `c` does not overlap `b`
    zig_rt_alloc_free(hdr, a, 32);
    try expectEqual(@as(u64, 1), zig_rt_alloc_live_count(hdr));

    const c = zig_rt_alloc_raw(hdr, 32, 3);
    try expect(c != 0 and c != b);
    try expect(c >= b + 32 or b >= c + 32);

    // Remap `c` with oversized alignment fails cleanly without losing live count
    try expectEqual(@as(usize, 0), zig_rt_alloc_remap(hdr, c, 32, 20, 64));
    try expectEqual(@as(u64, 2), zig_rt_alloc_live_count(hdr));

    // Remap `b` to larger size relocates and frees old `b`
    const b2 = zig_rt_alloc_remap(hdr, b, 32, 3, 96);
    try expect(b2 != 0);
    try expectEqual(@as(u64, 2), zig_rt_alloc_live_count(hdr));

    zig_rt_alloc_free(hdr, b2, 96);
    zig_rt_alloc_free(hdr, c, 32);
    try expectEqual(@as(u64, 0), zig_rt_alloc_destroy(hdr));
}

test "ZIG6-07: wide right shift handles huge shift counts without U32 wraparound" {
    var src: [4]u64 = .{ 0xDEAD_BEEF_1234_5678, 0x0123_4567_89AB_CDEF, 0, 0 };
    var dst: [4]u64 = .{ 1, 1, 1, 1 };

    // Logical shift right by 0xFFFF_FFFF must yield 0 (not wrap b + shift < cb)
    zig_rt_wide_shr(@intFromPtr(&dst), @intFromPtr(&src), 0xFFFF_FFFF, 128, 0);
    try expectEqual(@as(u64, 0), dst[0]);
    try expectEqual(@as(u64, 0), dst[1]);

    // Shift by 0xFFFF_FFFE and 0xFFFF_FF80 (would wrap with b=2 or b=128)
    dst[0] = 0x5555;
    dst[1] = 0xAAAA;
    zig_rt_wide_shr(@intFromPtr(&dst), @intFromPtr(&src), 0xFFFF_FFFE, 128, 0);
    try expectEqual(@as(u64, 0), dst[0]);
    try expectEqual(@as(u64, 0), dst[1]);

    // Arithmetic shift right of negative 128-bit value by 0xFFFF_FFFF fills with all 1s
    var neg_src: [2]u64 = .{ 0x1234, 0x8000_0000_0000_0000 };
    var neg_dst: [2]u64 = .{ 0, 0 };
    zig_rt_wide_shr(@intFromPtr(&neg_dst), @intFromPtr(&neg_src), 0xFFFF_FFFF, 128, 1);
    try expectEqual(@as(u64, 0xFFFF_FFFF_FFFF_FFFF), neg_dst[0]);
    try expectEqual(@as(u64, 0xFFFF_FFFF_FFFF_FFFF), neg_dst[1]);

    // Normal shift by 64 bits
    zig_rt_wide_shr(@intFromPtr(&dst), @intFromPtr(&src), 64, 128, 0);
    try expectEqual(@as(u64, 0x0123_4567_89AB_CDEF), dst[0]);
    try expectEqual(@as(u64, 0), dst[1]);
}

test "ZIG6-04 and ZIG6-08: wide float conversions and signed wide div/rem" {
    // -0.0 -> u128 == 0
    var neg_zero: f64 = -0.0;
    const u_from_nz: u128 = @intFromFloat(neg_zero);
    try expectEqual(@as(u128, 0), u_from_nz);

    // Positive float -> u128 and i128
    var pos: f64 = 42.75;
    try expectEqual(@as(u128, 42), @as(u128, @intFromFloat(pos)));
    try expectEqual(@as(i128, 42), @as(i128, @intFromFloat(pos)));

    // Negative float -> i128
    var neg: f64 = -123.9;
    try expectEqual(@as(i128, -123), @as(i128, @intFromFloat(neg)));

    // Signed i128 div/rem normal & negative cases
    var a: i128 = -100;
    var b: i128 = 7;
    try expectEqual(@as(i128, -14), @divTrunc(a, b));
    try expectEqual(@as(i128, -2), @rem(a, b));
    try expectEqual(@as(i128, -15), @divFloor(a, b));
    try expectEqual(@as(i128, 5), @mod(a, b));
}

extern fn zig_rt_f64_sin(x: f64) f64;
extern fn zig_rt_f64_cos(x: f64) f64;
extern fn zig_rt_f64_tan(x: f64) f64;
extern fn zig_rt_f128_to_f64(src: usize) f64;
extern fn zig_rt_f80_to_f64(src: usize) f64;
extern fn zig_rt_alloc_init_fixed(hdr: usize, buf_ptr: usize, buf_len: u64) usize;
extern fn zig_rt_alloc_reset(alloc_hdr: usize) void;

fn ulpDiffF64(a: f64, b: f64) u64 {
    const ab: u64 = @bitCast(a);
    const bb: u64 = @bitCast(b);
    return if (ab >= bb) ab - bb else bb - ab;
}

test "ZIG-R2-6-05: sin/cos/tan Payne-Hanek range reduction on large arguments" {
    const xs = [_]f64{ 1e10, 1e16, 1e20, 1e100, 1e300, -1e20, 1.7976931348623157e308 };
    const exp_sin = [_]u64{
        0xBFDF_334C_7896_A4E3,
        0x3FE8_F334_432E_BBA5,
        0xBFE4_A5E6_05FD_6450,
        0xBFD8_5C5E_5B92_9359,
        0xBFEA_2C16_B010_E385,
        0x3FE4_A5E6_05FD_6450,
        0x3F74_52FC_98B3_4E97,
    };
    const exp_cos = [_]u64{
        0x3FEB_F098_901C_931A,
        0xBFE4_0991_E398_DBFC,
        0x3FE8_7272_0FC6_0D3D,
        0x3FED_9757_4968_41F5,
        0xBFE2_6990_22AD_C4C1,
        0x3FE8_7272_0FC6_0D3D,
        0xBFEF_FFE6_2ECF_AB75,
    };
    const exp_tan = [_]u64{
        0xBFE1_DE00_0F44_3F50,
        0xBFF3_EC3A_FB04_22DF,
        0xBFEB_06FB_BE99_5394,
        0xBFDA_5807_D6F7_6F7D,
        0x3FF6_BE41_1F37_AC77,
        0x3FEB_06FB_BE99_5394,
        0xBF74_530C_FE72_9484,
    };
    var i: usize = 0;
    while (i < xs.len) : (i += 1) {
        const s = zig_rt_f64_sin(xs[i]);
        const c = zig_rt_f64_cos(xs[i]);
        const t = zig_rt_f64_tan(xs[i]);
        try expect(s >= -1.0 and s <= 1.0);
        try expect(c >= -1.0 and c <= 1.0);
        try expect(ulpDiffF64(s, @as(f64, @bitCast(exp_sin[i]))) <= 2);
        try expect(ulpDiffF64(c, @as(f64, @bitCast(exp_cos[i]))) <= 2);
        try expect(ulpDiffF64(t, @as(f64, @bitCast(exp_tan[i]))) <= 2);
    }
}

test "ZIG-R2-6-06: zig_rt_f128_to_f64 subnormal round-to-nearest-even" {
    // 1. 2^-1075 * 1.5 -> 0x0000_0000_0000_0001
    var v1: [2]u64 = .{ 0, (@as(u64, 0x3BCC) << 48) | (@as(u64, 1) << 47) };
    try expectEqual(@as(u64, 0x0000_0000_0000_0001), @as(u64, @bitCast(zig_rt_f128_to_f64(@intFromPtr(&v1)))));

    // 2. 2^-1075 exact halfway tie -> 0 (even)
    var v_tie0: [2]u64 = .{ 0, @as(u64, 0x3BCC) << 48 };
    try expectEqual(@as(u64, 0x0000_0000_0000_0000), @as(u64, @bitCast(zig_rt_f128_to_f64(@intFromPtr(&v_tie0)))));

    // 3. 2^-1075 + 1 f128 ULP (sticky bit) -> 1
    var v_stk: [2]u64 = .{ 1, @as(u64, 0x3BCC) << 48 };
    try expectEqual(@as(u64, 0x0000_0000_0000_0001), @as(u64, @bitCast(zig_rt_f128_to_f64(@intFromPtr(&v_stk)))));

    // 4. 2^-1074 * 1.5 exact tie between 1 and 2 ULPs -> 0x0000_0000_0000_0002 (even)
    var v2: [2]u64 = .{ 0, (@as(u64, 0x3BCD) << 48) | (@as(u64, 1) << 47) };
    try expectEqual(@as(u64, 0x0000_0000_0000_0002), @as(u64, @bitCast(zig_rt_f128_to_f64(@intFromPtr(&v2)))));

    // 5. 0x3C00_FFFF_FFFF_FFFF_F800_0000_0000_0000 -> carries into min normal 0x0010_0000_0000_0000
    var v3: [2]u64 = .{ 0xF800_0000_0000_0000, 0x3C00_FFFF_FFFF_FFFF };
    try expectEqual(@as(u64, 0x0010_0000_0000_0000), @as(u64, @bitCast(zig_rt_f128_to_f64(@intFromPtr(&v3)))));

    // 6. Negative -2^-1075 * 1.5 -> -DBL_TRUE_MIN (0x8000_0000_0000_0001)
    var vneg: [2]u64 = .{ 0, 0x8000_0000_0000_0000 | (@as(u64, 0x3BCC) << 48) | (@as(u64, 1) << 47) };
    try expectEqual(@as(u64, 0x8000_0000_0000_0001), @as(u64, @bitCast(zig_rt_f128_to_f64(@intFromPtr(&vneg)))));
}

test "ZIG-R2-6-07: zig_rt_f80_to_f64 subnormal round-to-nearest-even" {
    // 1. 2^-1075 * 1.5 -> 0x0000_0000_0000_0001
    var b1: [16]u8 = .{ 0, 0, 0, 0, 0, 0, 0, 0xC0, 0xCC, 0x3B, 0, 0, 0, 0, 0, 0 };
    try expectEqual(@as(u64, 0x0000_0000_0000_0001), @as(u64, @bitCast(zig_rt_f80_to_f64(@intFromPtr(&b1)))));

    // 2. 2^-1075 exact tie -> 0 (even)
    var b_tie0: [16]u8 = .{ 0, 0, 0, 0, 0, 0, 0, 0x80, 0xCC, 0x3B, 0, 0, 0, 0, 0, 0 };
    try expectEqual(@as(u64, 0x0000_0000_0000_0000), @as(u64, @bitCast(zig_rt_f80_to_f64(@intFromPtr(&b_tie0)))));

    // 3. 2^-1074 * 1.5 exact tie -> 0x0000_0000_0000_0002 (even)
    var b2: [16]u8 = .{ 0, 0, 0, 0, 0, 0, 0, 0xC0, 0xCD, 0x3B, 0, 0, 0, 0, 0, 0 };
    try expectEqual(@as(u64, 0x0000_0000_0000_0002), @as(u64, @bitCast(zig_rt_f80_to_f64(@intFromPtr(&b2)))));

    // 4. 0x3C00_FFFF_FFFF_FFFF_FC00 -> carries into min normal 0x0010_0000_0000_0000
    var b3: [16]u8 = .{ 0x00, 0xFC, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0x00, 0x3C, 0, 0, 0, 0, 0, 0 };
    try expectEqual(@as(u64, 0x0010_0000_0000_0000), @as(u64, @bitCast(zig_rt_f80_to_f64(@intFromPtr(&b3)))));
}

test "ZIG-R2-6-08: non-owned FixedBufferAllocator non-tail free, reset, and reuse" {
    var hdr_buf: [64]u8 = undefined;
    var backing: [512]u8 = undefined;
    const hdr = zig_rt_alloc_init_fixed(@intFromPtr(&hdr_buf), @intFromPtr(&backing), 512);
    try expect(hdr != 0);

    const a = zig_rt_alloc_raw(hdr, 32, 3);
    const b = zig_rt_alloc_raw(hdr, 32, 3);
    const c = zig_rt_alloc_raw(hdr, 32, 3);
    try expect(a != 0 and b != 0 and c != 0);
    try expectEqual(@as(u64, 3), zig_rt_alloc_live_count(hdr));

    zig_rt_alloc_free(hdr, a, 32);
    zig_rt_alloc_free(hdr, b, 32);
    zig_rt_alloc_free(hdr, c, 32);
    try expectEqual(@as(u64, 0), zig_rt_alloc_live_count(hdr));

    // Reset clears freed-pointer tracking so reused addresses are accepted cleanly
    zig_rt_alloc_reset(hdr);
    const a2 = zig_rt_alloc_raw(hdr, 32, 3);
    const b2 = zig_rt_alloc_raw(hdr, 32, 3);
    try expect(a2 != 0 and b2 != 0);
    zig_rt_alloc_free(hdr, b2, 32);
    zig_rt_alloc_free(hdr, a2, 32);
    try expectEqual(@as(u64, 0), zig_rt_alloc_live_count(hdr));
    try expectEqual(@as(u64, 0), zig_rt_alloc_destroy(hdr));
}

test "ZIG-R3-6-02: FBA freed-pointer tracking survives >256 frees in another FBA" {
    var hdr1_buf: [64]u8 = undefined;
    var back1: [256]u8 = undefined;
    const fba1 = zig_rt_alloc_init_fixed(@intFromPtr(&hdr1_buf), @intFromPtr(&back1), 256);
    var hdr2_buf: [64]u8 = undefined;
    var back2: [16384]u8 = undefined;
    const fba2 = zig_rt_alloc_init_fixed(@intFromPtr(&hdr2_buf), @intFromPtr(&back2), 16384);
    try expect(fba1 != 0 and fba2 != 0);

    const victim = zig_rt_alloc_raw(fba1, 16, 3);
    const keep1 = zig_rt_alloc_raw(fba1, 16, 3);
    try expect(victim != 0 and keep1 != 0);
    zig_rt_alloc_free(fba1, victim, 16);
    try expectEqual(@as(u64, 1), zig_rt_alloc_live_count(fba1));

    var i: usize = 0;
    while (i < 260) : (i += 1) {
        const p = zig_rt_alloc_raw(fba2, 16, 3);
        try expect(p != 0);
        const q = zig_rt_alloc_raw(fba2, 16, 3);
        try expect(q != 0);
        zig_rt_alloc_free(fba2, p, 16);
        zig_rt_alloc_free(fba2, q, 16);
    }
    try expectEqual(@as(u64, 0), zig_rt_alloc_live_count(fba2));

    zig_rt_alloc_free(fba1, keep1, 16);
    try expectEqual(@as(u64, 0), zig_rt_alloc_destroy(fba1));
    try expectEqual(@as(u64, 0), zig_rt_alloc_destroy(fba2));
}

test "ZIG-R3-6-03: FixedBufferAllocator freeing two zero-sized allocations succeeds" {
    var hdr_buf: [64]u8 = undefined;
    var backing: [128]u8 = undefined;
    const hdr = zig_rt_alloc_init_fixed(@intFromPtr(&hdr_buf), @intFromPtr(&backing), 128);
    try expect(hdr != 0);

    const z1 = zig_rt_alloc_raw(hdr, 0, 0);
    const z2 = zig_rt_alloc_raw(hdr, 0, 0);
    try expect(z1 != 0 and z2 != 0);
    try expectEqual(@as(u64, 2), zig_rt_alloc_live_count(hdr));

    zig_rt_alloc_free(hdr, z1, 0);
    zig_rt_alloc_free(hdr, z2, 0);
    try expectEqual(@as(u64, 0), zig_rt_alloc_live_count(hdr));

    // Also verify zero-sized alloc/free mixed with non-zero alloc preserves tracking
    const a = zig_rt_alloc_raw(hdr, 16, 3);
    const z3 = zig_rt_alloc_raw(hdr, 0, 0);
    const z4 = zig_rt_alloc_raw(hdr, 0, 0);
    try expect(a != 0 and z3 != 0 and z4 != 0);
    zig_rt_alloc_free(hdr, z3, 0);
    zig_rt_alloc_free(hdr, z4, 0);
    zig_rt_alloc_free(hdr, a, 16);
    try expectEqual(@as(u64, 0), zig_rt_alloc_destroy(hdr));
}

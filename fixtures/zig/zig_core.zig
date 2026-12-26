// Zig Frontend Core Fixture:
// Covers structs (Zig auto-layout reordering, extern struct, packed struct),
// enums, union(enum), ?T + niche ?*T (@sizeOf(?*i64) == 8), E!T (try/catch/errdefer),
// defer, slices []T, for + while + labeled break :blk val, switch with lo...hi ranges,
// wrapping (+% -% *%) & saturating (+| -| *|), SIMD @Vector(4, f32)/(4, i32)
// (@splat, @reduce), @mulAdd, and bit intrinsics (@clz/@ctz/@popCount/@byteSwap).

const AutoReordered = struct {
    a: u8,
    b: u64,
    c: u8,
    d: u32,
};

const ExternLayout = extern struct {
    a: u8,
    b: u64,
    c: u8,
    d: u32,
};

const PackedFlags = packed struct {
    active: u1,
    mode: u3,
    priority: u4,
    code: u8,
};

const Color = enum(u8) {
    red = 1,
    green = 2,
    blue = 4,
};

const Shape = union(enum) {
    circle: i64,
    square: i64,
    empty: void,
};

const MathError = error{
    DivByZero,
    NegativeInput,
};

fn safeDiv(a: i64, b: i64) MathError!i64 {
    if (b == 0) return error.DivByZero;
    return @divTrunc(a, b);
}

fn checkedCompute(x: i64, y: i64, log_ptr: *i64) MathError!i64 {
    defer log_ptr.* += 1;
    errdefer log_ptr.* += 100;
    const q = try safeDiv(x, y);
    return q * 2;
}

fn classifyScore(score: i32) i32 {
    return switch (score) {
        0 => 0,
        1...59 => 1,
        60...89 => 2,
        90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100 => 3,
        else => -1,
    };
}

fn sumSlice(xs: []const i32) i64 {
    var acc: i64 = 0;
    for (xs, 0..) |elem, idx| {
        acc += @as(i64, elem) + @as(i64, @intCast(idx));
    }
    return acc;
}

fn testLoopsAndLabels() i64 {
    var i: i64 = 0;
    var total: i64 = 0;
    while (i < 10) : (i += 1) {
        if (i == 5) continue;
        total += i;
    }
    const blk_val: i64 = blk: {
        var acc: i64 = 1;
        var k: i64 = 1;
        while (k <= 4) : (k += 1) {
            acc *= k;
            if (k == 4) break :blk acc;
        }
        break :blk 0;
    };
    return total + blk_val;
}

fn testWrapSatAndBits() u64 {
    const a: u8 = 250;
    const b: u8 = 10;
    const w_add: u8 = a +% b; // 4
    const s_add: u8 = a +| b; // 255
    const s_sub: u8 = b -| a; // 0
    const w_mul: u8 = 20 *% 20; // 144

    const bits_in: u32 = 0x00F0_0001;
    const lz = @clz(bits_in);
    const tz = @ctz(bits_in);
    const pc = @popCount(bits_in);
    const sw = @byteSwap(@as(u32, 0x1234_5678));

    return @as(u64, w_add) + @as(u64, s_add) + @as(u64, s_sub) + @as(u64, w_mul) +
        @as(u64, lz) + @as(u64, tz) + @as(u64, pc) + @as(u64, sw & 0xFF);
}

fn testSimdAndFma() i32 {
    const vf1: @Vector(4, f32) = @splat(@as(f32, 2.0));
    const vf2: @Vector(4, f32) = @Vector(4, f32){ 1.0, 2.0, 3.0, 4.0 };
    const vsum_f = @reduce(.Add, vf1 * vf2); // 20.0
    const fma_res = @mulAdd(f32, vsum_f, 2.0, 2.0); // 42.0

    const vi1: @Vector(4, i32) = @splat(@as(i32, 3));
    const vi2: @Vector(4, i32) = @Vector(4, i32){ 1, 2, 3, 4 };
    const vsum_i = @reduce(.Add, vi1 + vi2); // 22

    return @as(i32, @intFromFloat(fma_res)) + vsum_i;
}

pub fn main() i32 {
    // 1. Struct layout reordering & niche optional pointer verification
    if (@sizeOf(?*i64) != @sizeOf(*i64)) return 1;
    if (@sizeOf(AutoReordered) > @sizeOf(ExternLayout)) return 2;
    if (@sizeOf(PackedFlags) != 2) return 3;

    // 2. Packed struct bitfields
    var pf = PackedFlags{ .active = 1, .mode = 5, .priority = 9, .code = 0xAB };
    if (pf.active != 1 or pf.mode != 5 or pf.priority != 9 or pf.code != 0xAB) return 4;
    pf.mode = 3;
    if (pf.mode != 3) return 5;

    // 3. Optionals & niche pointers
    var target: i64 = 77;
    const opt_ptr: ?*i64 = &target;
    const null_ptr: ?*i64 = null;
    if (opt_ptr == null) return 6;
    if (null_ptr != null) return 7;
    const deref_val = if (opt_ptr) |p| p.* else 0;
    const opt_int: ?i32 = null;
    const fallback = opt_int orelse 19;
    if (deref_val != 77 or fallback != 19) return 8;

    // 4. Error unions, try, catch, defer, errdefer
    var log_val: i64 = 0;
    const ok_r = checkedCompute(20, 4, &log_val) catch -1;
    if (ok_r != 10 or log_val != 1) return 9;
    const err_r = checkedCompute(20, 0, &log_val) catch -99;
    if (err_r != -99 or log_val != 102) return 10;

    // 5. Enums, union(enum), and switch ranges
    const c = Color.green;
    if (@intFromEnum(c) != 2) return 11;
    const sh = Shape{ .circle = 10 };
    const sh_area = switch (sh) {
        .circle => 314,
        .square => 100,
        .empty => 0,
    };
    if (sh_area != 314) return 12;
    if (classifyScore(0) != 0 or classifyScore(45) != 1 or classifyScore(75) != 2 or classifyScore(95) != 3) return 13;

    // 6. Slices, loops, wrapping/saturating, bits, SIMD & FMA
    const arr = [_]i32{ 10, 20, 30, 40 };
    const s = sumSlice(arr[0..4]);
    if (s != 106) return 14;
    if (testLoopsAndLabels() != 64) return 15;
    if (testWrapSatAndBits() == 0) return 16;
    if (testSimdAndFma() != 64) return 17;

    return 0;
}

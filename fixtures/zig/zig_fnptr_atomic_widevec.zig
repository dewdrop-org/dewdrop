// Regression test for:
// 1. Struct `FETK_FNPTR` default field initializers (like `std.options.queryPageSize`).
// 2. Comptime `AtomicOrder` parameter forwarding to `@atomicLoad` / `@atomicStore` /
//    `@atomicRmw` / `@cmpxchgStrong` (like `std.atomic.Value(T)`).
// 3. Wide `@Vector(8, u32)` shifts with `@splat(1)` (inferred comptime int) and
//    `@splat(@as(u5, 16))` (hardware vector operand) on 128-bit / scalar targets.

const helper = struct {
    pub fn defaultQuery() usize {
        return 16384;
    }
};

const Opts = struct {
    querySize: fn () usize = helper.defaultQuery,
    bias: usize = 42,
};

const g_opts: Opts = .{};

const AtomicOrder = enum {
    unordered,
    monotonic,
    acquire,
    release,
    acq_rel,
    seq_cst,
};

fn AtomicBox(comptime T: type) type {
    return extern struct {
        raw: T,
        const Self = @This();
        pub fn init(v: T) Self {
            return .{ .raw = v };
        }
        pub inline fn load(self: *const Self, comptime order: AtomicOrder) T {
            return @atomicLoad(T, &self.raw, order);
        }
        pub inline fn store(self: *Self, v: T, comptime order: AtomicOrder) void {
            @atomicStore(T, &self.raw, v, order);
        }
        pub inline fn fetchAdd(self: *Self, delta: T, comptime order: AtomicOrder) T {
            return @atomicRmw(T, &self.raw, .Add, delta, order);
        }
        pub inline fn cas(self: *Self, expected: T, new_val: T, comptime ok_ord: AtomicOrder, comptime fail_ord: AtomicOrder) ?T {
            return @cmpxchgStrong(T, &self.raw, expected, new_val, ok_ord, fail_ord);
        }
    };
}

fn checkWideVecShifts(src: *[8]u32, dst: *[8]u32) void {
    const Vec8 = @Vector(8, u32);
    const v: Vec8 = src.*;
    // 1. Inferred comptime-int `@splat(1)` and `@splat(4)` (conv2d_blur pattern)
    const shl1 = v << @splat(1);
    const shr4 = shl1 >> @splat(4);
    // 2. Narrow typed `@splat(@as(u5, 16))` rotate pattern (blake3 pattern)
    const rot16 = (v >> @splat(@as(u5, 16))) | (v << @splat(@as(u5, 16)));
    dst.* = shr4 ^ rot16;
}

noinline fn wideVecDynPtr(p: *@Vector(8, usize), idx: usize, val: usize) usize {
    const old = p[idx];
    p[idx] = val;
    return old;
}

noinline fn checkWideVecDynIndex() void {
    var w: @Vector(8, usize) = .{ 10, 20, 30, 40, 50, 60, 70, 80 };
    var i: usize = 0;
    while (i < 8) : (i += 1) {
        if (w[i] != (i + 1) * 10) @trap();
        w[i] = (i + 1) * 100;
    }
    var j: usize = 4;
    while (j < 8) : (j += 1) {
        const prev = wideVecDynPtr(&w, j, j + 1000);
        if (prev != (j + 1) * 100) @trap();
        if (w[j] != j + 1000) @trap();
    }
}

pub fn main() void {
    // 1. Struct default function-pointer field
    const q = g_opts.querySize();
    if (q != 16384 or g_opts.bias != 42) @trap();
    const local_opts: Opts = .{};
    if (local_opts.querySize() != 16384) @trap();

    // 2. Comptime AtomicOrder parameters
    var box = AtomicBox(usize).init(10);
    if (box.load(.unordered) != 10) @trap();
    box.store(25, .release);
    if (box.load(.acquire) != 25) @trap();
    const prev = box.fetchAdd(7, .acq_rel);
    if (prev != 25 or box.load(.seq_cst) != 32) @trap();
    const miss = box.cas(99, 100, .acq_rel, .acquire);
    if (miss == null or miss.? != 32) @trap();
    const hit = box.cas(32, 64, .acq_rel, .acquire);
    if (hit != null or box.load(.monotonic) != 64) @trap();

    // 3. Wide `@Vector(8, u32)` shifts with `@splat`
    var src = [8]u32{
        0x1234_5678, 0x9ABC_DEF0, 0x0001_0002, 0xFFFF_0000,
        0x1111_2222, 0x3333_4444, 0x5555_6666, 0x7777_8888,
    };
    var dst = [8]u32{ 0, 0, 0, 0, 0, 0, 0, 0 };
    checkWideVecShifts(&src, &dst);
    for (0..8) |i| {
        const v = src[i];
        const exp = ((v << 1) >> 4) ^ ((v >> 16) | (v << 16));
        if (dst[i] != exp) @trap();
    }

    // 4. Dynamic indexing on wide memory-backed `@Vector(8, usize)` (indices 4..7)
    checkWideVecDynIndex();
}

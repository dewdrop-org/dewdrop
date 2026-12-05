const std = @import("std");
const common = @import("bench_common.zig");

// ============================================================================
// 1. LU / Gaussian Elimination Linear Solver (128x128 f64, partial pivoting)
// ============================================================================
const LU_N: usize = 128;
const LU_N2: usize = LU_N * LU_N;

var g_lu_orig_a: [LU_N2]f64 = undefined;
var g_lu_orig_b: [LU_N]f64 = undefined;
var g_lu_work_a: [LU_N2]f64 = undefined;
var g_lu_work_b: [LU_N]f64 = undefined;
var g_lu_work_x: [LU_N]f64 = undefined;

fn luInit() void {
    for (0..LU_N) |i| {
        for (0..LU_N) |j| {
            if (i == j) {
                g_lu_orig_a[i * LU_N + j] = 20.0 + @as(f64, @floatFromInt((i * 17 + 3) & 31)) * 0.1;
            } else {
                g_lu_orig_a[i * LU_N + j] = (@as(f64, @floatFromInt((i * 31 + j * 13) & 63)) - 32.0) * 0.01;
            }
        }
        g_lu_orig_b[i] = @as(f64, @floatFromInt((i * 23 + 7) & 63)) * 0.1 + 1.0;
    }
}

fn benchLuSolveIdiomatic() u64 {
    const n = common.blackBoxUsize(LU_N);
    if (n > LU_N) return 0;
    const a = common.allocator.alloc(f64, n * n) catch unreachable;
    defer common.allocator.free(a);
    const rhs = common.allocator.alloc(f64, n) catch unreachable;
    defer common.allocator.free(rhs);
    const x = common.allocator.alloc(f64, n) catch unreachable;
    defer common.allocator.free(x);

    for (0..n) |i| {
        for (0..n) |j| {
            if (i == j) {
                a[i * n + j] = 20.0 + @as(f64, @floatFromInt((i * 17 + 3) & 31)) * 0.1;
            } else {
                a[i * n + j] = (@as(f64, @floatFromInt((i * 31 + j * 13) & 63)) - 32.0) * 0.01;
            }
        }
        rhs[i] = @as(f64, @floatFromInt((i * 23 + 7) & 63)) * 0.1 + 1.0;
    }

    for (0..n) |k| {
        var piv = k;
        var max_val = @abs(a[k * n + k]);
        for ((k + 1)..n) |i| {
            const v = @abs(a[i * n + k]);
            if (v > max_val) {
                max_val = v;
                piv = i;
            }
        }
        if (piv != k) {
            for (k..n) |j| {
                const tmp = a[k * n + j];
                a[k * n + j] = a[piv * n + j];
                a[piv * n + j] = tmp;
            }
            const tb = rhs[k];
            rhs[k] = rhs[piv];
            rhs[piv] = tb;
        }
        for ((k + 1)..n) |i| {
            const factor = a[i * n + k] / a[k * n + k];
            for ((k + 1)..n) |j| {
                a[i * n + j] -= factor * a[k * n + j];
            }
            rhs[i] -= factor * rhs[k];
        }
    }

    var ri: usize = n;
    while (ri > 0) {
        ri -= 1;
        var sum = rhs[ri];
        for ((ri + 1)..n) |j| {
            sum -= a[ri * n + j] * x[j];
        }
        x[ri] = sum / a[ri * n + ri];
    }

    var acc: f64 = 0.0;
    for (0..n) |i| acc += @abs(x[i]);
    return @intFromFloat(@round(acc * 1_000_000.0));
}

fn benchLuSolveOptimized() u64 {
    const Vec4 = @Vector(4, f64);
    const n = common.blackBoxUsize(LU_N);
    if (n > LU_N) return 0;
    @memcpy(&g_lu_work_a, &g_lu_orig_a);
    @memcpy(&g_lu_work_b, &g_lu_orig_b);
    const a: [*]f64 = &g_lu_work_a;
    const rhs: [*]f64 = &g_lu_work_b;
    const x: [*]f64 = &g_lu_work_x;

    for (0..n) |k| {
        const ak = a + k * LU_N;
        var piv = k;
        var max_val = @abs(ak[k]);
        for ((k + 1)..n) |i| {
            const v = @abs(a[i * LU_N + k]);
            if (v > max_val) {
                max_val = v;
                piv = i;
            }
        }
        if (piv != k) {
            const ap = a + piv * LU_N;
            for (k..n) |j| {
                const tmp = ak[j];
                ak[j] = ap[j];
                ap[j] = tmp;
            }
            const tb = rhs[k];
            rhs[k] = rhs[piv];
            rhs[piv] = tb;
        }
        const inv_piv = 1.0 / ak[k];
        const rk = rhs[k];

        var i = k + 1;
        while (i + 1 < n) : (i += 2) {
            const ai0 = a + i * LU_N;
            const ai1 = a + (i + 1) * LU_N;
            const f0 = ai0[k] * inv_piv;
            const f1 = ai1[k] * inv_piv;
            rhs[i] -= f0 * rk;
            rhs[i + 1] -= f1 * rk;
            const vf0: Vec4 = @splat(-f0);
            const vf1: Vec4 = @splat(-f1);
            var j = k + 1;
            while (j + 7 < n) : (j += 8) {
                const ak0: Vec4 = ak[j..][0..4].*;
                const ak1: Vec4 = ak[j + 4 ..][0..4].*;
                const a00: Vec4 = ai0[j..][0..4].*;
                const a01: Vec4 = ai0[j + 4 ..][0..4].*;
                const a10: Vec4 = ai1[j..][0..4].*;
                const a11: Vec4 = ai1[j + 4 ..][0..4].*;
                ai0[j..][0..4].* = @mulAdd(Vec4, vf0, ak0, a00);
                ai0[j + 4 ..][0..4].* = @mulAdd(Vec4, vf0, ak1, a01);
                ai1[j..][0..4].* = @mulAdd(Vec4, vf1, ak0, a10);
                ai1[j + 4 ..][0..4].* = @mulAdd(Vec4, vf1, ak1, a11);
            }
            while (j + 3 < n) : (j += 4) {
                const ak0: Vec4 = ak[j..][0..4].*;
                const a00: Vec4 = ai0[j..][0..4].*;
                const a10: Vec4 = ai1[j..][0..4].*;
                ai0[j..][0..4].* = @mulAdd(Vec4, vf0, ak0, a00);
                ai1[j..][0..4].* = @mulAdd(Vec4, vf1, ak0, a10);
            }
            while (j < n) : (j += 1) {
                const akj = ak[j];
                ai0[j] -= f0 * akj;
                ai1[j] -= f1 * akj;
            }
        }
        if (i < n) {
            const ai = a + i * LU_N;
            const f = ai[k] * inv_piv;
            rhs[i] -= f * rk;
            const vf: Vec4 = @splat(-f);
            var j = k + 1;
            while (j + 3 < n) : (j += 4) {
                const ak0: Vec4 = ak[j..][0..4].*;
                const a0: Vec4 = ai[j..][0..4].*;
                ai[j..][0..4].* = @mulAdd(Vec4, vf, ak0, a0);
            }
            while (j < n) : (j += 1) {
                ai[j] -= f * ak[j];
            }
        }
    }

    var ri: usize = n;
    while (ri > 0) {
        ri -= 1;
        const ai = a + ri * LU_N;
        var vacc: Vec4 = @splat(0.0);
        var j = ri + 1;
        while (j + 3 < n) : (j += 4) {
            const va: Vec4 = ai[j..][0..4].*;
            const vx: Vec4 = x[j..][0..4].*;
            vacc = @mulAdd(Vec4, va, vx, vacc);
        }
        var dot: f64 = (vacc[0] + vacc[1]) + (vacc[2] + vacc[3]);
        while (j < n) : (j += 1) {
            dot += ai[j] * x[j];
        }
        x[ri] = (rhs[ri] - dot) / ai[ri];
    }

    var acc: f64 = 0.0;
    for (0..n) |i| acc += @abs(x[i]);
    return @intFromFloat(@round(acc * 1_000_000.0));
}

// ============================================================================
// 2. 2D Separable Gaussian Blur (256x256 u32, 10 rounds)
// ============================================================================
const IMG_W: usize = 256;
const IMG_H: usize = 256;
const IMG_N: usize = IMG_W * IMG_H;
const BLUR_ROUNDS: usize = 10;

var g_img_orig: [IMG_N]u32 = undefined;
var g_img_a: [IMG_N]u32 = undefined;
var g_img_b: [IMG_N]u32 = undefined;
var g_blur_row0: [IMG_W]u32 = undefined;
var g_blur_row1: [IMG_W]u32 = undefined;
var g_blur_row2: [IMG_W]u32 = undefined;

fn blurInit() void {
    for (0..IMG_H) |y| {
        const y32: u32 = @intCast(y);
        for (0..IMG_W) |x| {
            const x32: u32 = @intCast(x);
            g_img_orig[y * IMG_W + x] = ((y32 *% 73 +% x32 *% 37) ^ (y32 >> 2)) & 255;
        }
    }
}

fn benchConv2dBlurIdiomatic() u64 {
    const rounds = common.blackBoxUsize(BLUR_ROUNDS);
    var src = common.allocator.alloc(u32, IMG_N) catch unreachable;
    var dst = common.allocator.alloc(u32, IMG_N) catch unreachable;
    defer {
        common.allocator.free(src);
        common.allocator.free(dst);
    }
    for (0..IMG_H) |y| {
        const y32: u32 = @intCast(y);
        for (0..IMG_W) |x| {
            const x32: u32 = @intCast(x);
            const v = ((y32 *% 73 +% x32 *% 37) ^ (y32 >> 2)) & 255;
            src[y * IMG_W + x] = v;
            dst[y * IMG_W + x] = v;
        }
    }
    for (0..rounds) |_| {
        for (1..(IMG_H - 1)) |y| {
            for (1..(IMG_W - 1)) |x| {
                const s =
                    src[(y - 1) * IMG_W + (x - 1)] + 2 * src[(y - 1) * IMG_W + x] + src[(y - 1) * IMG_W + (x + 1)] +
                    2 * src[y * IMG_W + (x - 1)] + 4 * src[y * IMG_W + x] + 2 * src[y * IMG_W + (x + 1)] +
                    src[(y + 1) * IMG_W + (x - 1)] + 2 * src[(y + 1) * IMG_W + x] + src[(y + 1) * IMG_W + (x + 1)];
                dst[y * IMG_W + x] = s >> 4;
            }
        }
        const tmp = src;
        src = dst;
        dst = tmp;
    }
    var sum: u64 = 0;
    for (0..IMG_N) |i| {
        sum +%= @as(u64, src[i]) *% @as(u64, i + 1);
    }
    return sum;
}

inline fn blurHorizRowAvx2(row: [*]const u32, out: [*]u32) void {
    const Vec8 = @Vector(8, u32);
    var x: usize = 1;
    while (x + 7 < IMG_W - 1) : (x += 8) {
        const l: Vec8 = row[x - 1 ..][0..8].*;
        const c: Vec8 = row[x..][0..8].*;
        const r: Vec8 = row[x + 1 ..][0..8].*;
        out[x..][0..8].* = (l +% r) +% (c << @splat(1));
    }
    while (x < IMG_W - 1) : (x += 1) {
        out[x] = row[x - 1] +% (row[x] << 1) +% row[x + 1];
    }
}

fn benchConv2dBlurOptimized() u64 {
    const Vec8 = @Vector(8, u32);
    const rounds = common.blackBoxUsize(BLUR_ROUNDS);
    @memcpy(&g_img_a, &g_img_orig);
    @memcpy(g_img_b[0..IMG_W], g_img_orig[0..IMG_W]);
    @memcpy(g_img_b[(IMG_H - 1) * IMG_W .. IMG_N], g_img_orig[(IMG_H - 1) * IMG_W .. IMG_N]);
    for (1..(IMG_H - 1)) |y| {
        g_img_b[y * IMG_W] = g_img_orig[y * IMG_W];
        g_img_b[y * IMG_W + (IMG_W - 1)] = g_img_orig[y * IMG_W + (IMG_W - 1)];
    }

    var src: [*]u32 = &g_img_a;
    var dst: [*]u32 = &g_img_b;

    for (0..rounds) |_| {
        var r0: [*]u32 = &g_blur_row0;
        var r1: [*]u32 = &g_blur_row1;
        var r2: [*]u32 = &g_blur_row2;
        blurHorizRowAvx2(src, r0);
        blurHorizRowAvx2(src + IMG_W, r1);
        for (1..(IMG_H - 1)) |y| {
            blurHorizRowAvx2(src + (y + 1) * IMG_W, r2);
            const drow = dst + y * IMG_W;
            var x: usize = 1;
            while (x + 7 < IMG_W - 1) : (x += 8) {
                const t0: Vec8 = r0[x..][0..8].*;
                const t1: Vec8 = r1[x..][0..8].*;
                const t2: Vec8 = r2[x..][0..8].*;
                const s = (t0 +% t2) +% (t1 << @splat(1));
                drow[x..][0..8].* = s >> @splat(4);
            }
            while (x < IMG_W - 1) : (x += 1) {
                drow[x] = (r0[x] +% (r1[x] << 1) +% r2[x]) >> 4;
            }
            const rot = r0;
            r0 = r1;
            r1 = r2;
            r2 = rot;
        }
        const swap = src;
        src = dst;
        dst = swap;
    }

    var sum: u64 = 0;
    for (0..IMG_N) |i| {
        sum +%= @as(u64, src[i]) *% @as(u64, i + 1);
    }
    return sum;
}

// ============================================================================
// 3. Prefix Sum + 256-Bin Histogram (262,144 u32 inputs)
// ============================================================================
const PH_N: usize = 262_144;

var g_ph_in: [PH_N]u32 = undefined;
var g_ph_out: [PH_N]u64 = undefined;

fn prefixHistInit() void {
    var st: u64 = 0x123456789ABCDEF0;
    for (0..PH_N) |i| {
        g_ph_in[i] = @intCast(common.splitmix64Next(&st) & 65535);
    }
}

fn benchPrefixHistIdiomatic() u64 {
    const n = common.blackBoxUsize(PH_N);
    if (n > PH_N) return 0;
    var hist: [256]u32 = @splat(0);
    const out = common.allocator.alloc(u64, n) catch unreachable;
    defer common.allocator.free(out);
    @memset(out, 0);

    var acc: u64 = 0;
    for (0..n) |i| {
        const v = g_ph_in[i];
        hist[v & 255] += 1;
        acc +%= @as(u64, v);
        out[i] = acc;
    }
    var hist_hash: u64 = 0;
    for (0..256) |b| {
        hist_hash +%= @as(u64, hist[b]) *% @as(u64, b * 17 + 1);
    }
    return hist_hash ^ out[n - 1] ^ (out[n / 2] *% 31);
}

fn benchPrefixHistOptimized() u64 {
    const Vec4u64 = @Vector(4, u64);
    const n = common.blackBoxUsize(PH_N);
    if (n > PH_N) return 0;

    var h0: [256]u32 = @splat(0);
    var h1: [256]u32 = @splat(0);
    var h2: [256]u32 = @splat(0);
    var h3: [256]u32 = @splat(0);

    const inp: [*]const u32 = &g_ph_in;
    const out: [*]u64 = &g_ph_out;
    var vacc: Vec4u64 = @splat(0);
    const vzero: Vec4u64 = @splat(0);

    var i: usize = 0;
    while (i < n) : (i += 4) {
        const v0 = inp[i];
        const v1 = inp[i + 1];
        const v2 = inp[i + 2];
        const v3 = inp[i + 3];
        h0[v0 & 255] += 1;
        h1[v1 & 255] += 1;
        h2[v2 & 255] += 1;
        h3[v3 & 255] += 1;

        const v: Vec4u64 = .{ v0, v1, v2, v3 };
        const s1 = v +% @shuffle(u64, vzero, v, @Vector(4, i32){ 0, ~@as(i32, 0), 0, ~@as(i32, 2) });
        const carry = @shuffle(u64, vzero, s1, @Vector(4, i32){ 0, 0, ~@as(i32, 1), ~@as(i32, 1) });
        const psum = (s1 +% carry) +% vacc;
        out[i..][0..4].* = psum;
        vacc = @splat(psum[3]);
    }

    var hist_hash: u64 = 0;
    for (0..256) |b| {
        const c = h0[b] +% h1[b] +% h2[b] +% h3[b];
        hist_hash +%= @as(u64, c) *% @as(u64, b * 17 + 1);
    }
    return hist_hash ^ out[n - 1] ^ (out[n / 2] *% 31);
}

// ============================================================================
// 4. Monte Carlo Pi (2,000,000 samples = 4 streams x 500,000 xorshift64*)
// ============================================================================
const MC_PER_STREAM: usize = 500_000;
const MC_MUL: u64 = 2685821657736338717;

inline fn xorshift64s(s: *u64) u64 {
    var x = s.*;
    x ^= x >> 12;
    x ^= x << 25;
    x ^= x >> 27;
    s.* = x;
    return x *% MC_MUL;
}

fn benchMonteCarloPiIdiomatic() u64 {
    const seeds = [4]u64{
        common.blackBoxU64(0x9e3779b97f4a7c15),
        common.blackBoxU64(0xbf58476d1ce4e5b9),
        common.blackBoxU64(0x94d049bb133111eb),
        common.blackBoxU64(0x2545f4914f6cdd1d),
    };
    const scale: f64 = 1.0 / 16777216.0;
    var inside: u64 = 0;
    for (seeds) |seed| {
        var s = seed;
        for (0..MC_PER_STREAM) |_| {
            const r = xorshift64s(&s);
            const x = @as(f64, @floatFromInt(r & 0xFFFFFF)) * scale;
            const y = @as(f64, @floatFromInt((r >> 24) & 0xFFFFFF)) * scale;
            if (x * x + y * y <= 1.0) inside += 1;
        }
    }
    return inside;
}

fn benchMonteCarloPiOptimized() u64 {
    const Vec4u64 = @Vector(4, u64);
    const Vec4f64 = @Vector(4, f64);
    var s0 = common.blackBoxU64(0x9e3779b97f4a7c15);
    var s1 = common.blackBoxU64(0xbf58476d1ce4e5b9);
    var s2 = common.blackBoxU64(0x94d049bb133111eb);
    var s3 = common.blackBoxU64(0x2545f4914f6cdd1d);

    const v1: Vec4f64 = @splat(1.0);
    const vexp: Vec4u64 = @splat(0x3FF0000000000000);
    const vmask: Vec4u64 = @splat(0xFFFFFF);
    var inside: u64 = 0;

    for (0..MC_PER_STREAM) |_| {
        s0 ^= s0 >> 12;
        s0 ^= s0 << 25;
        s0 ^= s0 >> 27;
        const r0 = s0 *% MC_MUL;
        s1 ^= s1 >> 12;
        s1 ^= s1 << 25;
        s1 ^= s1 >> 27;
        const r1 = s1 *% MC_MUL;
        s2 ^= s2 >> 12;
        s2 ^= s2 << 25;
        s2 ^= s2 >> 27;
        const r2 = s2 *% MC_MUL;
        s3 ^= s3 >> 12;
        s3 ^= s3 << 25;
        s3 ^= s3 >> 27;
        const r3 = s3 *% MC_MUL;

        const vr: Vec4u64 = .{ r0, r1, r2, r3 };
        const vxi = vexp | ((vr & vmask) << @splat(28));
        const vyi = vexp | (((vr >> @splat(24)) & vmask) << @splat(28));
        const vx: Vec4f64 = @as(Vec4f64, @bitCast(vxi)) - v1;
        const vy: Vec4f64 = @as(Vec4f64, @bitCast(vyi)) - v1;
        const dist2 = @mulAdd(Vec4f64, vx, vx, vy * vy);
        const mask: u4 = @bitCast(dist2 <= v1);
        inside += @popCount(mask);
    }
    return inside;
}

pub fn main() void {
    luInit();
    blurInit();
    prefixHistInit();

    common.run("lu_solve", "idiomatic", benchLuSolveIdiomatic, 15_000_000, 15);
    common.run("lu_solve", "optimized", benchLuSolveOptimized, 15_000_000, 15);
    common.run("conv2d_blur", "idiomatic", benchConv2dBlurIdiomatic, 15_000_000, 15);
    common.run("conv2d_blur", "optimized", benchConv2dBlurOptimized, 15_000_000, 15);
    common.run("prefix_hist", "idiomatic", benchPrefixHistIdiomatic, 15_000_000, 15);
    common.run("prefix_hist", "optimized", benchPrefixHistOptimized, 15_000_000, 15);
    common.run("monte_carlo_pi", "idiomatic", benchMonteCarloPiIdiomatic, 15_000_000, 15);
    common.run("monte_carlo_pi", "optimized", benchMonteCarloPiOptimized, 15_000_000, 15);
}

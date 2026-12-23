const std = @import("std");
const common = @import("bench_common.zig");

// Suite 14: Halide Image Pipelines & 2D Stencils
// 1. bilateral_grid (256x256 u8 -> 34x34x17 3D grid: f64 generic blur vs u32 branchless SIMD blur + fused fixed-point slice)
// 2. camera_pipe    (384x384 Bayer raw -> 370x370 sharpened RGB: full-frame multi-stage vs L1 rolling-row fused pipeline)
// 3. nl_means       (96x96 dyadic f64, 7x7 search x 7x7 patch: O(R) clamped vs padded L1 sliding-window + SIMD weight)
// 4. jacobi_2d      (256x256 f64 x 30 steps: full-grid ping-pong vs 2-step L1 wavefront fusion + SIMD 4-wide stencil)

// ============================================================================
// 1. Bilateral Grid
// ============================================================================
const BG_N: usize = 256;
const BG_CELL: usize = 8;
const BG_LEVELS: usize = 16;
const BG_DEPTH: usize = 17;
const BG_W: usize = BG_N / BG_CELL + 2;
const BG_CELLS: usize = BG_W * BG_W * BG_DEPTH;

var g_bg_image: [BG_N * BG_N]u8 = undefined;
var g_bg_s0: [BG_CELLS + 8]u32 = undefined;
var g_bg_s1: [BG_CELLS + 8]u32 = undefined;
var g_bg_c0: [BG_CELLS + 8]u32 = undefined;
var g_bg_c1: [BG_CELLS + 8]u32 = undefined;

fn bgInit() void {
    var seed: u64 = 42;
    for (0..BG_N) |y| {
        for (0..BG_N) |x| {
            const square: i32 = @intCast(((x / 32 + y / 32) % 2) * 128);
            const noise: i32 = @intCast(common.splitmix64Next(&seed) >> 59);
            const grad: i32 = @intCast((x + y) * 96 / BG_N);
            const val = std.math.clamp(grad + square + noise - 16, 0, 255);
            g_bg_image[y * BG_N + x] = @intCast(val);
        }
    }
}

fn bgBlurIdi(from: []const f64, to: []f64, stride: usize, extent: usize) void {
    const weights = [_]f64{ 1.0, 4.0, 6.0, 4.0, 1.0 };
    for (0..from.len) |i| {
        const at: isize = @intCast((i / stride) % extent);
        var sum: f64 = 0.0;
        var k: isize = -2;
        while (k <= 2) : (k += 1) {
            const pos = at + k;
            if (pos >= 0 and @as(usize, @intCast(pos)) < extent) {
                const idx: usize = @intCast(@as(isize, @intCast(i)) + k * @as(isize, @intCast(stride)));
                sum += weights[@intCast(k + 2)] * from[idx];
            }
        }
        to[i] = sum;
    }
}

fn bgBlurGridIdi(grid: []f64, blurred: []f64) void {
    bgBlurIdi(grid, blurred, 1, BG_DEPTH);
    bgBlurIdi(blurred, grid, BG_DEPTH, BG_W);
    bgBlurIdi(grid, blurred, BG_DEPTH * BG_W, BG_W);
}

inline fn bgLerp(a: f64, b: f64, t: f64) f64 {
    return a + (b - a) * t;
}

inline fn bgSampleIdi(grid: []const f64, x: usize, y: usize, k: usize) f64 {
    const i = ((y / BG_CELL) * BG_W + x / BG_CELL) * BG_DEPTH + k / BG_LEVELS;
    const across = BG_DEPTH;
    const down = BG_W * BG_DEPTH;
    const tx = @as(f64, @floatFromInt(x % BG_CELL)) / @as(f64, @floatFromInt(BG_CELL));
    const ty = @as(f64, @floatFromInt(y % BG_CELL)) / @as(f64, @floatFromInt(BG_CELL));
    const tz = @as(f64, @floatFromInt(k % BG_LEVELS)) / @as(f64, @floatFromInt(BG_LEVELS));
    const low = bgLerp(
        bgLerp(grid[i], grid[i + across], tx),
        bgLerp(grid[i + down], grid[i + down + across], tx),
        ty,
    );
    const idx1 = i + 1;
    const high = bgLerp(
        bgLerp(grid[idx1], grid[idx1 + across], tx),
        bgLerp(grid[idx1 + down], grid[idx1 + down + across], tx),
        ty,
    );
    return bgLerp(low, high, tz);
}

fn benchBilateralGridIdiomatic() u64 {
    const sums = common.allocator.alloc(f64, BG_CELLS) catch unreachable;
    const counts = common.allocator.alloc(f64, BG_CELLS) catch unreachable;
    const blurred_sums = common.allocator.alloc(f64, BG_CELLS) catch unreachable;
    const blurred_counts = common.allocator.alloc(f64, BG_CELLS) catch unreachable;
    defer common.allocator.free(sums);
    defer common.allocator.free(counts);
    defer common.allocator.free(blurred_sums);
    defer common.allocator.free(blurred_counts);
    @memset(sums, 0.0);
    @memset(counts, 0.0);

    for (0..BG_N) |y| {
        for (0..BG_N) |x| {
            const k: usize = g_bg_image[y * BG_N + x];
            const idx = (((y + BG_CELL / 2) / BG_CELL) * BG_W + (x + BG_CELL / 2) / BG_CELL) * BG_DEPTH + (k + BG_LEVELS / 2) / BG_LEVELS;
            sums[idx] += @floatFromInt(k);
            counts[idx] += 1.0;
        }
    }

    bgBlurGridIdi(sums, blurred_sums);
    bgBlurGridIdi(counts, blurred_counts);

    var total: u64 = 0;
    var change: u64 = 0;
    for (0..BG_N) |y| {
        for (0..BG_N) |x| {
            const k: usize = g_bg_image[y * BG_N + x];
            const smoothed = bgSampleIdi(blurred_sums, x, y, k) / bgSampleIdi(blurred_counts, x, y, k);
            const rounded: i64 = @intFromFloat(smoothed + 0.5);
            total += @intCast(rounded);
            change += @abs(rounded - @as(i64, @intCast(k)));
        }
    }
    return (total << 32) ^ change;
}

fn bgBlurU32Opt(grid: [*]u32, tmp: [*]u32) void {
    const V8 = @Vector(8, u32);
    const v2: V8 = @splat(2);
    const v1: V8 = @splat(1);
    const row_stride = BG_W * BG_DEPTH;

    // Pass 1: Z axis
    for (0..BG_W * BG_W) |xy| {
        const s = grid + xy * BG_DEPTH;
        const d = tmp + xy * BG_DEPTH;
        d[0] = 6 * s[0] + 4 * s[1] + s[2];
        d[1] = 4 * s[0] + 6 * s[1] + 4 * s[2] + s[3];
        for (2..BG_DEPTH - 2) |z| {
            d[z] = s[z - 2] + 4 * (s[z - 1] + s[z + 1]) + 6 * s[z] + s[z + 2];
        }
        d[BG_DEPTH - 2] = s[BG_DEPTH - 4] + 4 * s[BG_DEPTH - 3] + 6 * s[BG_DEPTH - 2] + 4 * s[BG_DEPTH - 1];
        d[BG_DEPTH - 1] = s[BG_DEPTH - 3] + 4 * s[BG_DEPTH - 2] + 6 * s[BG_DEPTH - 1];
    }

    // Pass 2: X axis
    for (0..BG_W) |gy| {
        const sr = tmp + gy * row_stride;
        const dr = grid + gy * row_stride;
        for (0..BG_DEPTH) |z| {
            dr[z] = 6 * sr[z] + 4 * sr[BG_DEPTH + z] + sr[2 * BG_DEPTH + z];
            dr[BG_DEPTH + z] = 4 * sr[z] + 6 * sr[BG_DEPTH + z] + 4 * sr[2 * BG_DEPTH + z] + sr[3 * BG_DEPTH + z];
        }
        for (2..BG_W - 2) |gx| {
            const p = sr + gx * BG_DEPTH;
            const q = dr + gx * BG_DEPTH;
            var z: usize = 0;
            while (z + 8 <= BG_DEPTH) : (z += 8) {
                const m2: V8 = (p - 2 * BG_DEPTH + z)[0..8].*;
                const m1: V8 = (p - BG_DEPTH + z)[0..8].*;
                const c0: V8 = (p + z)[0..8].*;
                const p1: V8 = (p + BG_DEPTH + z)[0..8].*;
                const p2: V8 = (p + 2 * BG_DEPTH + z)[0..8].*;
                const s1 = m2 + p2;
                const s4 = (m1 + p1) << v2;
                const s6 = (c0 << v2) + (c0 << v1);
                (q + z)[0..8].* = s1 + s4 + s6;
            }
            while (z < BG_DEPTH) : (z += 1) {
                q[z] = (p - 2 * BG_DEPTH)[z] + 4 * ((p - BG_DEPTH)[z] + p[BG_DEPTH + z]) + 6 * p[z] + p[2 * BG_DEPTH + z];
            }
        }
        const be = (BG_W - 2) * BG_DEPTH;
        for (0..BG_DEPTH) |z| {
            dr[be + z] = sr[be - 2 * BG_DEPTH + z] + 4 * sr[be - BG_DEPTH + z] + 6 * sr[be + z] + 4 * sr[be + BG_DEPTH + z];
            dr[be + BG_DEPTH + z] = sr[be - BG_DEPTH + z] + 4 * sr[be + z] + 6 * sr[be + BG_DEPTH + z];
        }
    }

    // Pass 3: Y axis
    for (0..row_stride) |i| {
        tmp[i] = 6 * grid[i] + 4 * grid[row_stride + i] + grid[2 * row_stride + i];
        tmp[row_stride + i] = 4 * grid[i] + 6 * grid[row_stride + i] + 4 * grid[2 * row_stride + i] + grid[3 * row_stride + i];
    }
    for (2..BG_W - 2) |gy| {
        const p = grid + gy * row_stride;
        const q = tmp + gy * row_stride;
        var i: usize = 0;
        while (i + 8 <= row_stride) : (i += 8) {
            const m2: V8 = (p - 2 * row_stride + i)[0..8].*;
            const m1: V8 = (p - row_stride + i)[0..8].*;
            const c0: V8 = (p + i)[0..8].*;
            const p1: V8 = (p + row_stride + i)[0..8].*;
            const p2: V8 = (p + 2 * row_stride + i)[0..8].*;
            const s1 = m2 + p2;
            const s4 = (m1 + p1) << v2;
            const s6 = (c0 << v2) + (c0 << v1);
            (q + i)[0..8].* = s1 + s4 + s6;
        }
        while (i < row_stride) : (i += 1) {
            q[i] = (p - 2 * row_stride)[i] + 4 * ((p - row_stride)[i] + p[row_stride + i]) + 6 * p[i] + p[2 * row_stride + i];
        }
    }
    const by = (BG_W - 2) * row_stride;
    for (0..row_stride) |i| {
        tmp[by + i] = grid[by - 2 * row_stride + i] + 4 * grid[by - row_stride + i] + 6 * grid[by + i] + 4 * grid[by + row_stride + i];
        tmp[by + row_stride + i] = grid[by - row_stride + i] + 4 * grid[by + i] + 6 * grid[by + row_stride + i];
    }
}

fn benchBilateralGridOptimized() u64 {
    @memset(g_bg_s0[0..BG_CELLS], 0);
    @memset(g_bg_c0[0..BG_CELLS], 0);

    for (0..BG_N) |y| {
        const gy_base = ((y + 4) >> 3) * BG_W;
        const row = y * BG_N;
        for (0..BG_N) |x| {
            const k: u32 = g_bg_image[row + x];
            const idx = (gy_base + ((x + 4) >> 3)) * BG_DEPTH + ((@as(usize, k) + 8) >> 4);
            g_bg_s0[idx] += k;
            g_bg_c0[idx] += 1;
        }
    }

    bgBlurU32Opt(&g_bg_s0, &g_bg_s1);
    bgBlurU32Opt(&g_bg_c0, &g_bg_c1);

    const across = BG_DEPTH;
    const down = BG_W * BG_DEPTH;
    const bs: [*]const u32 = &g_bg_s1;
    const bc: [*]const u32 = &g_bg_c1;
    var total: u64 = 0;
    var change: u64 = 0;

    for (0..BG_N) |y| {
        const gy_base = (y >> 3) * BG_W;
        const fy: u64 = @intCast(y & 7);
        const iy: u64 = 8 - fy;
        const row = y * BG_N;
        for (0..BG_N) |x| {
            const k: usize = g_bg_image[row + x];
            const fx: u32 = @intCast(x & 7);
            const ix: u32 = 8 - fx;
            const fz: u64 = @intCast(k & 15);
            const iz: u64 = 16 - fz;
            const idx = (gy_base + (x >> 3)) * BG_DEPTH + (k >> 4);

            const s_low: u64 = @as(u64, bs[idx] * ix + bs[idx + across] * fx) * iy +
                @as(u64, bs[idx + down] * ix + bs[idx + down + across] * fx) * fy;
            const s_hi: u64 = @as(u64, bs[idx + 1] * ix + bs[idx + 1 + across] * fx) * iy +
                @as(u64, bs[idx + 1 + down] * ix + bs[idx + 1 + down + across] * fx) * fy;
            const s_val = s_low * iz + s_hi * fz;

            const c_low: u64 = @as(u64, bc[idx] * ix + bc[idx + across] * fx) * iy +
                @as(u64, bc[idx + down] * ix + bc[idx + down + across] * fx) * fy;
            const c_hi: u64 = @as(u64, bc[idx + 1] * ix + bc[idx + 1 + across] * fx) * iy +
                @as(u64, bc[idx + 1 + down] * ix + bc[idx + 1 + down + across] * fx) * fy;
            const c_val = c_low * iz + c_hi * fz;

            const smoothed = @as(f64, @floatFromInt(@as(i64, @intCast(s_val)))) / @as(f64, @floatFromInt(@as(i64, @intCast(c_val))));
            const rounded: i64 = @intFromFloat(smoothed + 0.5);
            total += @intCast(rounded);
            change += @abs(rounded - @as(i64, @intCast(k)));
        }
    }
    return (total << 32) ^ change;
}

// ============================================================================
// 2. Camera Pipe (384x384 Bayer raw -> 370x370 sharpened RGB)
// ============================================================================
const CP_N: usize = 384;
const CP_P: usize = (CP_N - 4) / 2;
const CP_M: usize = CP_N - 12;

const CP_MATRIX = [3][4]i32{
    .{ 548, -103, 7, -10220 },
    .{ -96, 373, 61, -7254 },
    .{ -30, -260, 882, -5562 },
};

var g_cp_raw: [CP_N * CP_N]u16 = undefined;
var g_cp_curve: [1024]u8 = undefined;
var g_cp_gr: [4][CP_P]u16 = undefined;
var g_cp_rr: [4][CP_P]u16 = undefined;
var g_cp_bb: [4][CP_P]u16 = undefined;
var g_cp_gb: [4][CP_P]u16 = undefined;
var g_cp_g_r: [4][CP_P]u16 = undefined;
var g_cp_g_b: [4][CP_P]u16 = undefined;
var g_cp_rgb: [4][CP_M * 3]u8 = undefined;
var g_cp_vblur: [CP_M * 3]u8 = undefined;

fn cpInit() void {
    var state: u64 = 0;
    for (0..CP_N) |y| {
        for (0..CP_N) |x| {
            var base: usize = if ((x & 1) == (y & 1))
                32 + (768 * y) / CP_N
            else if ((y & 1) == 0)
                32 + (768 * x) / CP_N
            else
                32 + (384 * (x + y)) / CP_N;
            if (((x / 32 + y / 32) & 1) == 1) base += 160;
            const r = common.splitmix64Next(&state);
            g_cp_raw[y * CP_N + x] = if ((r >> 54) == 0) 1023 else @intCast(base + @as(usize, @truncate(r & 63)));
        }
    }

    const b = 2.0 - @sqrt(@as(f64, 2.0));
    const a = 2.0 - 2.0 * b;
    for (0..1024) |v| {
        if (v <= 25) {
            g_cp_curve[v] = 0;
            continue;
        }
        const g = @sqrt(@as(f64, @floatFromInt(v - 25)) / 998.0);
        const z = if (g > 0.5) blk: {
            const h = 1.0 - g;
            break :blk 1.0 - (a * h * h + b * h);
        } else a * g * g + b * g;
        g_cp_curve[v] = @intFromFloat(z * 255.0 + 0.5);
    }
}

inline fn cpAvg(a: i32, b: i32) i32 {
    return (a + b + 1) >> 1;
}

inline fn cpSuppressed(raw: [*]const u16, x: usize, y: usize) u16 {
    const i = y * CP_N + x;
    const brightest = @max(@max(raw[i - 2], raw[i + 2]), @max(raw[i - 2 * CP_N], raw[i + 2 * CP_N]));
    return @min(raw[i], brightest);
}

inline fn cpGreen(along: i32, along_next: i32, across: i32, across_next: i32) u16 {
    if (@abs(across - across_next) < @abs(along - along_next)) {
        return @intCast(cpAvg(across, across_next));
    }
    return @intCast(cpAvg(along, along_next));
}

inline fn cpPut(out: [*]u8, r: i32, g: i32, b: i32) void {
    const v0 = (CP_MATRIX[0][3] + CP_MATRIX[0][0] * r + CP_MATRIX[0][1] * g + CP_MATRIX[0][2] * b) >> 8;
    const v1 = (CP_MATRIX[1][3] + CP_MATRIX[1][0] * r + CP_MATRIX[1][1] * g + CP_MATRIX[1][2] * b) >> 8;
    const v2 = (CP_MATRIX[2][3] + CP_MATRIX[2][0] * r + CP_MATRIX[2][1] * g + CP_MATRIX[2][2] * b) >> 8;
    out[0] = g_cp_curve[@intCast(std.math.clamp(v0, 0, 1023))];
    out[1] = g_cp_curve[@intCast(std.math.clamp(v1, 0, 1023))];
    out[2] = g_cp_curve[@intCast(std.math.clamp(v2, 0, 1023))];
}

fn benchCameraPipeIdiomatic() u64 {
    const gr = common.allocator.alloc(u16, CP_P * CP_P) catch unreachable;
    const rr = common.allocator.alloc(u16, CP_P * CP_P) catch unreachable;
    const bb = common.allocator.alloc(u16, CP_P * CP_P) catch unreachable;
    const gb = common.allocator.alloc(u16, CP_P * CP_P) catch unreachable;
    const g_r = common.allocator.alloc(u16, CP_P * CP_P) catch unreachable;
    const g_b = common.allocator.alloc(u16, CP_P * CP_P) catch unreachable;
    const image = common.allocator.alloc(u8, CP_M * CP_M * 3) catch unreachable;
    defer common.allocator.free(gr);
    defer common.allocator.free(rr);
    defer common.allocator.free(bb);
    defer common.allocator.free(gb);
    defer common.allocator.free(g_r);
    defer common.allocator.free(g_b);
    defer common.allocator.free(image);
    @memset(g_r, 0);
    @memset(g_b, 0);

    for (0..CP_P) |y| {
        for (0..CP_P) |x| {
            const i = y * CP_P + x;
            const rx = 2 * x + 2;
            const ry = 2 * y + 2;
            gr[i] = cpSuppressed(&g_cp_raw, rx, ry);
            rr[i] = cpSuppressed(&g_cp_raw, rx + 1, ry);
            bb[i] = cpSuppressed(&g_cp_raw, rx, ry + 1);
            gb[i] = cpSuppressed(&g_cp_raw, rx + 1, ry + 1);
        }
    }

    for (1..CP_P - 1) |y| {
        for (1..CP_P - 1) |x| {
            const i = y * CP_P + x;
            g_r[i] = cpGreen(gb[i - CP_P], gb[i], gr[i + 1], gr[i]);
            g_b[i] = cpGreen(gr[i + CP_P], gr[i], gb[i - 1], gb[i]);
        }
    }

    for (2..CP_P - 2) |y| {
        for (2..CP_P - 2) |x| {
            const i = y * CP_P + x;
            const r_gr = @as(i32, gr[i]) - cpAvg(g_r[i], g_r[i - 1]) + cpAvg(rr[i - 1], rr[i]);
            const b_gr = @as(i32, gr[i]) - cpAvg(g_b[i], g_b[i - CP_P]) + cpAvg(bb[i], bb[i - CP_P]);
            const r_gb = @as(i32, gb[i]) - cpAvg(g_r[i], g_r[i + CP_P]) + cpAvg(rr[i], rr[i + CP_P]);
            const b_gb = @as(i32, gb[i]) - cpAvg(g_b[i], g_b[i + 1]) + cpAvg(bb[i], bb[i + 1]);

            const dl = i + CP_P - 1;
            const r_b = if (@abs(@as(i32, rr[i]) - @as(i32, rr[dl])) < @abs(@as(i32, rr[i - 1]) - @as(i32, rr[i + CP_P])))
                @as(i32, g_b[i]) - cpAvg(g_r[i], g_r[dl]) + cpAvg(rr[i], rr[dl])
            else
                @as(i32, g_b[i]) - cpAvg(g_r[i - 1], g_r[i + CP_P]) + cpAvg(rr[i - 1], rr[i + CP_P]);

            const ur = i - CP_P + 1;
            const b_r = if (@abs(@as(i32, bb[i]) - @as(i32, bb[ur])) < @abs(@as(i32, bb[i + 1]) - @as(i32, bb[i - CP_P])))
                @as(i32, g_r[i]) - cpAvg(g_b[i], g_b[ur]) + cpAvg(bb[i], bb[ur])
            else
                @as(i32, g_r[i]) - cpAvg(g_b[i + 1], g_b[i - CP_P]) + cpAvg(bb[i + 1], bb[i - CP_P]);

            const out = image.ptr + ((2 * y - 4) * CP_M + (2 * x - 4)) * 3;
            cpPut(out, r_gr, gr[i], b_gr);
            cpPut(out + 3, rr[i], g_r[i], b_r);
            cpPut(out + 3 * CP_M, r_b, g_b[i], bb[i]);
            cpPut(out + 3 * CP_M + 3, r_gb, gb[i], b_gb);
        }
    }

    var s0: u64 = 0;
    var s1: u64 = 0;
    var s2: u64 = 0;
    var hash: u64 = 0xcbf29ce484222325;
    for (1..CP_M - 1) |y| {
        for (1..CP_M - 1) |x| {
            for (0..3) |c| {
                const at = (y * CP_M + x) * 3 + c;
                const b0 = cpAvg(cpAvg(image[at - 3 * CP_M - 3], image[at + 3 * CP_M - 3]), image[at - 3]);
                const b1 = cpAvg(cpAvg(image[at - 3 * CP_M], image[at + 3 * CP_M]), image[at]);
                const b2 = cpAvg(cpAvg(image[at - 3 * CP_M + 3], image[at + 3 * CP_M + 3]), image[at + 3]);
                const unsharp = cpAvg(cpAvg(b0, b2), b1);
                const v: u64 = @intCast(std.math.clamp(2 * @as(i32, image[at]) - unsharp, 0, 255));
                if (c == 0) s0 += v else if (c == 1) s1 += v else s2 += v;
                hash = (hash ^ v) *% 0x100000001b3;
            }
        }
    }
    return hash ^ (s0 + (s1 << 16) + (s2 << 32));
}

inline fn cpStage1Row(py: usize) void {
    const slot = py & 3;
    const gr: [*]u16 = &g_cp_gr[slot];
    const rr: [*]u16 = &g_cp_rr[slot];
    const bb: [*]u16 = &g_cp_bb[slot];
    const gb: [*]u16 = &g_cp_gb[slot];
    const r0: [*]const u16 = @as([*]const u16, &g_cp_raw) + (2 * py + 2) * CP_N;
    const r1: [*]const u16 = r0 + CP_N;
    for (0..CP_P) |x| {
        const rx = 2 * x + 2;
        const br0 = @max(@max(r0[rx - 2], r0[rx + 2]), @max((r0 - 2 * CP_N)[rx], r0[2 * CP_N + rx]));
        gr[x] = @min(r0[rx], br0);
        const rx1 = rx + 1;
        const br1 = @max(@max(r0[rx1 - 2], r0[rx1 + 2]), @max((r0 - 2 * CP_N)[rx1], r0[2 * CP_N + rx1]));
        rr[x] = @min(r0[rx1], br1);
        const bb0 = @max(@max(r1[rx - 2], r1[rx + 2]), @max((r1 - 2 * CP_N)[rx], r1[2 * CP_N + rx]));
        bb[x] = @min(r1[rx], bb0);
        const bg1 = @max(@max(r1[rx1 - 2], r1[rx1 + 2]), @max((r1 - 2 * CP_N)[rx1], r1[2 * CP_N + rx1]));
        gb[x] = @min(r1[rx1], bg1);
    }
}

inline fn cpStage2Row(py: usize) void {
    const sm = (py - 1) & 3;
    const s0 = py & 3;
    const sp = (py + 1) & 3;
    const gb_m: [*]const u16 = &g_cp_gb[sm];
    const gb_0: [*]const u16 = &g_cp_gb[s0];
    const gr_0: [*]const u16 = &g_cp_gr[s0];
    const gr_p: [*]const u16 = &g_cp_gr[sp];
    const g_r: [*]u16 = &g_cp_g_r[s0];
    const g_b: [*]u16 = &g_cp_g_b[s0];
    for (1..CP_P - 1) |x| {
        g_r[x] = cpGreen(gb_m[x], gb_0[x], gr_0[x + 1], gr_0[x]);
        g_b[x] = cpGreen(gr_p[x], gr_0[x], gb_0[x - 1], gb_0[x]);
    }
}

inline fn cpSharpenRow(
    prev: [*]const u8,
    cur: [*]const u8,
    next: [*]const u8,
    s0: *u64,
    s1: *u64,
    s2: *u64,
    hash: *u64,
) void {
    const vb: [*]u8 = &g_cp_vblur;
    for (0..CP_M * 3) |k| {
        vb[k] = @intCast(cpAvg(cpAvg(prev[k], next[k]), cur[k]));
    }
    var h = hash.*;
    var c0 = s0.*;
    var c1 = s1.*;
    var c2 = s2.*;
    for (1..CP_M - 1) |x| {
        const o = x * 3;
        const un0 = cpAvg(cpAvg(vb[o - 3], vb[o + 3]), vb[o]);
        const v0: u64 = @intCast(std.math.clamp(2 * @as(i32, cur[o]) - un0, 0, 255));
        const un1 = cpAvg(cpAvg(vb[o - 2], vb[o + 4]), vb[o + 1]);
        const v1: u64 = @intCast(std.math.clamp(2 * @as(i32, cur[o + 1]) - un1, 0, 255));
        const un2 = cpAvg(cpAvg(vb[o - 1], vb[o + 5]), vb[o + 2]);
        const v2: u64 = @intCast(std.math.clamp(2 * @as(i32, cur[o + 2]) - un2, 0, 255));
        c0 += v0;
        c1 += v1;
        c2 += v2;
        h = (h ^ v0) *% 0x100000001b3;
        h = (h ^ v1) *% 0x100000001b3;
        h = (h ^ v2) *% 0x100000001b3;
    }
    s0.* = c0;
    s1.* = c1;
    s2.* = c2;
    hash.* = h;
}

fn benchCameraPipeOptimized() u64 {
    cpStage1Row(0);
    cpStage1Row(1);
    cpStage1Row(2);
    cpStage1Row(3);
    cpStage2Row(1);
    cpStage2Row(2);

    var s0: u64 = 0;
    var s1: u64 = 0;
    var s2: u64 = 0;
    var hash: u64 = 0xcbf29ce484222325;

    for (2..CP_P - 2) |y| {
        cpStage1Row(y + 2);
        cpStage2Row(y + 1);

        const sm = (y - 1) & 3;
        const sc = y & 3;
        const sp = (y + 1) & 3;

        const gr_c: [*]const u16 = &g_cp_gr[sc];
        const rr_c: [*]const u16 = &g_cp_rr[sc];
        const rr_p: [*]const u16 = &g_cp_rr[sp];
        const bb_m: [*]const u16 = &g_cp_bb[sm];
        const bb_c: [*]const u16 = &g_cp_bb[sc];
        const gb_c: [*]const u16 = &g_cp_gb[sc];
        const g_r_c: [*]const u16 = &g_cp_g_r[sc];
        const g_r_p: [*]const u16 = &g_cp_g_r[sp];
        const g_b_m: [*]const u16 = &g_cp_g_b[sm];
        const g_b_c: [*]const u16 = &g_cp_g_b[sc];

        const ry0 = 2 * y - 4;
        const ry1 = ry0 + 1;
        const out0: [*]u8 = &g_cp_rgb[ry0 & 3];
        const out1: [*]u8 = &g_cp_rgb[ry1 & 3];

        for (2..CP_P - 2) |x| {
            const grv: i32 = gr_c[x];
            const rrv: i32 = rr_c[x];
            const bbv: i32 = bb_c[x];
            const gbv: i32 = gb_c[x];
            const gr_v: i32 = g_r_c[x];
            const gb_v: i32 = g_b_c[x];

            const r_gr = grv - cpAvg(gr_v, g_r_c[x - 1]) + cpAvg(rr_c[x - 1], rrv);
            const b_gr = grv - cpAvg(gb_v, g_b_m[x]) + cpAvg(bbv, bb_m[x]);
            const r_gb = gbv - cpAvg(gr_v, g_r_p[x]) + cpAvg(rrv, rr_p[x]);
            const b_gb = gbv - cpAvg(gb_v, g_b_c[x + 1]) + cpAvg(bbv, bb_c[x + 1]);

            const r_b = if (@abs(rrv - @as(i32, rr_p[x - 1])) < @abs(@as(i32, rr_c[x - 1]) - @as(i32, rr_p[x])))
                gb_v - cpAvg(gr_v, g_r_p[x - 1]) + cpAvg(rrv, rr_p[x - 1])
            else
                gb_v - cpAvg(g_r_c[x - 1], g_r_p[x]) + cpAvg(rr_c[x - 1], rr_p[x]);

            const b_r = if (@abs(bbv - @as(i32, bb_m[x + 1])) < @abs(@as(i32, bb_c[x + 1]) - @as(i32, bb_m[x])))
                gr_v - cpAvg(gb_v, g_b_m[x + 1]) + cpAvg(bbv, bb_m[x + 1])
            else
                gr_v - cpAvg(g_b_c[x + 1], g_b_m[x]) + cpAvg(bb_c[x + 1], bb_m[x]);

            const ox = (2 * x - 4) * 3;
            cpPut(out0 + ox, r_gr, grv, b_gr);
            cpPut(out0 + ox + 3, rrv, gr_v, b_r);
            cpPut(out1 + ox, r_b, gb_v, bbv);
            cpPut(out1 + ox + 3, r_gb, gbv, b_gb);
        }

        if (ry0 >= 2) {
            cpSharpenRow(&g_cp_rgb[(ry0 - 2) & 3], &g_cp_rgb[(ry0 - 1) & 3], out0, &s0, &s1, &s2, &hash);
        }
        if (ry1 >= 2) {
            cpSharpenRow(&g_cp_rgb[(ry1 - 2) & 3], &g_cp_rgb[(ry1 - 1) & 3], out1, &s0, &s1, &s2, &hash);
        }
    }

    return hash ^ (s0 + (s1 << 16) + (s2 << 32));
}

// ============================================================================
// 3. Non-Local Means Denoiser (96x96 dyadic f64, 7x7 search x 7x7 patch)
// ============================================================================
const NL_N: usize = 96;
const NL_RADIUS: usize = 3;
const NL_SIDE: usize = 7;
const NL_P: usize = NL_N + 2 * NL_RADIUS;
const NL_PAD: usize = NL_N + 4 * NL_RADIUS;

var g_nl_image: [NL_N * NL_N]f64 = undefined;
var g_nl_padded: [NL_PAD * NL_PAD]f64 = undefined;
var g_nl_sums: [NL_N * NL_N]f64 = undefined;
var g_nl_weights: [NL_N * NL_N]f64 = undefined;
var g_nl_diff_ring: [8][NL_P + 8]f64 = undefined;
var g_nl_col_sum: [NL_P + 8]f64 = undefined;
var g_nl_pref: [NL_P + 8]f64 = undefined;

inline fn nlClamp(i: isize, n: usize) usize {
    if (i < 0) return 0;
    if (@as(usize, @intCast(i)) >= n) return n - 1;
    return @intCast(i);
}

inline fn nlPixel(img: [*]const f64, x: isize, y: isize) f64 {
    return img[nlClamp(y, NL_N) * NL_N + nlClamp(x, NL_N)];
}

inline fn nlWeight(dist: f64) f64 {
    var w = 1.0 - dist / 180.0;
    if (w < 0.0) return 0.0;
    w *= w;
    w *= w;
    w *= w;
    w *= w;
    w *= w;
    w *= w;
    w *= w;
    w *= w;
    return w;
}

fn nlInit() void {
    var seed: u64 = 42;
    for (0..NL_N) |y| {
        for (0..NL_N) |x| {
            const grad = (768 * (x + y)) / (2 * NL_N);
            const noise: usize = @intCast(common.splitmix64Next(&seed) >> 56);
            g_nl_image[y * NL_N + x] = @as(f64, @floatFromInt(grad + noise)) * (1.0 / 1024.0);
        }
    }
    for (0..NL_PAD) |y| {
        const sy = nlClamp(@as(isize, @intCast(y)) - 2 * NL_RADIUS, NL_N);
        for (0..NL_PAD) |x| {
            const sx = nlClamp(@as(isize, @intCast(x)) - 2 * NL_RADIUS, NL_N);
            g_nl_padded[y * NL_PAD + x] = g_nl_image[sy * NL_N + sx];
        }
    }
}

fn benchNlMeansIdiomatic() u64 {
    const differences = common.allocator.alloc(f64, NL_P * NL_P) catch unreachable;
    const columns = common.allocator.alloc(f64, NL_N * NL_P) catch unreachable;
    const sums = common.allocator.alloc(f64, NL_N * NL_N) catch unreachable;
    const weights = common.allocator.alloc(f64, NL_N * NL_N) catch unreachable;
    defer common.allocator.free(differences);
    defer common.allocator.free(columns);
    defer common.allocator.free(sums);
    defer common.allocator.free(weights);
    @memset(sums, 0.0);
    @memset(weights, 0.0);

    var dy: isize = -@as(isize, NL_RADIUS);
    while (dy <= NL_RADIUS) : (dy += 1) {
        var dx: isize = -@as(isize, NL_RADIUS);
        while (dx <= NL_RADIUS) : (dx += 1) {
            for (0..NL_P) |y| {
                for (0..NL_P) |x| {
                    const xi: isize = @intCast(x);
                    const yi: isize = @intCast(y);
                    const d = nlPixel(&g_nl_image, xi - NL_RADIUS, yi - NL_RADIUS) -
                        nlPixel(&g_nl_image, xi - NL_RADIUS + dx, yi - NL_RADIUS + dy);
                    differences[y * NL_P + x] = d * d;
                }
            }
            for (0..NL_N) |y| {
                for (0..NL_P) |x| {
                    var s: f64 = 0.0;
                    for (0..NL_SIDE) |t| {
                        s += differences[(y + t) * NL_P + x];
                    }
                    columns[y * NL_P + x] = s;
                }
            }
            for (0..NL_N) |y| {
                for (0..NL_N) |x| {
                    var dist: f64 = 0.0;
                    for (0..NL_SIDE) |t| {
                        dist += columns[y * NL_P + x + t];
                    }
                    const w = nlWeight(dist);
                    sums[y * NL_N + x] += w * nlPixel(&g_nl_image, @as(isize, @intCast(x)) + dx, @as(isize, @intCast(y)) + dy);
                    weights[y * NL_N + x] += w;
                }
            }
        }
    }

    var sum: u64 = 0;
    for (0..NL_N * NL_N) |i| {
        sum += @intFromFloat(sums[i] / weights[i] * 255.0 + 0.5);
    }
    return sum;
}

fn benchNlMeansOptimized() u64 {
    const V4 = @Vector(4, f64);
    const v_one: V4 = @splat(1.0);
    const v_zero: V4 = @splat(0.0);
    const v_180: V4 = @splat(180.0);
    const pad: [*]const f64 = &g_nl_padded;
    const sums: [*]f64 = &g_nl_sums;
    const weights: [*]f64 = &g_nl_weights;
    const cs: [*]f64 = &g_nl_col_sum;
    const pref: [*]f64 = &g_nl_pref;
    @memset(&g_nl_sums, 0.0);
    @memset(&g_nl_weights, 0.0);

    var dy: isize = -@as(isize, NL_RADIUS);
    while (dy <= NL_RADIUS) : (dy += 1) {
        var dx: isize = -@as(isize, NL_RADIUS);
        while (dx <= NL_RADIUS) : (dx += 1) {
            if (dx == 0 and dy == 0) {
                for (0..NL_N * NL_N) |i| {
                    sums[i] += g_nl_image[i];
                    weights[i] += 1.0;
                }
                continue;
            }

            @memset(g_nl_col_sum[0..NL_P], 0.0);
            for (0..NL_SIDE) |ry| {
                const a = pad + (ry + NL_RADIUS) * NL_PAD + NL_RADIUS;
                const by: usize = @intCast(@as(isize, @intCast(ry + NL_RADIUS)) + dy);
                const bx: usize = @intCast(@as(isize, NL_RADIUS) + dx);
                const b = pad + by * NL_PAD + bx;
                const dr: [*]f64 = &g_nl_diff_ring[ry & 7];
                var x: usize = 0;
                while (x + 4 <= NL_P) : (x += 4) {
                    const va: V4 = (a + x)[0..4].*;
                    const vb_v: V4 = (b + x)[0..4].*;
                    const d = va - vb_v;
                    const d2 = d * d;
                    (dr + x)[0..4].* = d2;
                    (cs + x)[0..4].* = @as(V4, (cs + x)[0..4].*) + d2;
                }
                while (x < NL_P) : (x += 1) {
                    const d = a[x] - b[x];
                    const d2 = d * d;
                    dr[x] = d2;
                    cs[x] += d2;
                }
            }

            for (0..NL_N) |y| {
                if (y > 0) {
                    const add_y = y + NL_SIDE - 1;
                    const a = pad + (add_y + NL_RADIUS) * NL_PAD + NL_RADIUS;
                    const by: usize = @intCast(@as(isize, @intCast(add_y + NL_RADIUS)) + dy);
                    const bx: usize = @intCast(@as(isize, NL_RADIUS) + dx);
                    const b = pad + by * NL_PAD + bx;
                    const dr_new: [*]f64 = &g_nl_diff_ring[add_y & 7];
                    const dr_old: [*]const f64 = &g_nl_diff_ring[(y - 1) & 7];
                    var x: usize = 0;
                    while (x + 4 <= NL_P) : (x += 4) {
                        const va: V4 = (a + x)[0..4].*;
                        const vb_v: V4 = (b + x)[0..4].*;
                        const d = va - vb_v;
                        const d2 = d * d;
                        const old: V4 = (dr_old + x)[0..4].*;
                        (dr_new + x)[0..4].* = d2;
                        (cs + x)[0..4].* = (@as(V4, (cs + x)[0..4].*) - old) + d2;
                    }
                    while (x < NL_P) : (x += 1) {
                        const d = a[x] - b[x];
                        const d2 = d * d;
                        const old = dr_old[x];
                        dr_new[x] = d2;
                        cs[x] = (cs[x] - old) + d2;
                    }
                }

                var acc: f64 = 0.0;
                pref[0] = 0.0;
                for (0..NL_P) |px| {
                    acc += cs[px];
                    pref[px + 1] = acc;
                }

                const s_row = sums + y * NL_N;
                const w_row = weights + y * NL_N;
                const ny: usize = @intCast(@as(isize, @intCast(y + 2 * NL_RADIUS)) + dy);
                const nx: usize = @intCast(@as(isize, 2 * NL_RADIUS) + dx);
                const nbr = pad + ny * NL_PAD + nx;

                var x: usize = 0;
                while (x + 8 <= NL_N) : (x += 8) {
                    const vd0: V4 = @as(V4, (pref + x + NL_SIDE)[0..4].*) - @as(V4, (pref + x)[0..4].*);
                    const vd1: V4 = @as(V4, (pref + x + 4 + NL_SIDE)[0..4].*) - @as(V4, (pref + x + 4)[0..4].*);
                    var vw0 = @max(v_one - vd0 / v_180, v_zero);
                    var vw1 = @max(v_one - vd1 / v_180, v_zero);
                    vw0 = vw0 * vw0;
                    vw1 = vw1 * vw1;
                    vw0 = vw0 * vw0;
                    vw1 = vw1 * vw1;
                    vw0 = vw0 * vw0;
                    vw1 = vw1 * vw1;
                    vw0 = vw0 * vw0;
                    vw1 = vw1 * vw1;
                    vw0 = vw0 * vw0;
                    vw1 = vw1 * vw1;
                    vw0 = vw0 * vw0;
                    vw1 = vw1 * vw1;
                    vw0 = vw0 * vw0;
                    vw1 = vw1 * vw1;
                    vw0 = vw0 * vw0;
                    vw1 = vw1 * vw1;
                    (s_row + x)[0..4].* = @as(V4, (s_row + x)[0..4].*) + vw0 * @as(V4, (nbr + x)[0..4].*);
                    (w_row + x)[0..4].* = @as(V4, (w_row + x)[0..4].*) + vw0;
                    (s_row + x + 4)[0..4].* = @as(V4, (s_row + x + 4)[0..4].*) + vw1 * @as(V4, (nbr + x + 4)[0..4].*);
                    (w_row + x + 4)[0..4].* = @as(V4, (w_row + x + 4)[0..4].*) + vw1;
                }
                while (x < NL_N) : (x += 1) {
                    const dist = pref[x + NL_SIDE] - pref[x];
                    const wt = nlWeight(dist);
                    s_row[x] += wt * nbr[x];
                    w_row[x] += wt;
                }
            }
        }
    }

    var sum: u64 = 0;
    for (0..NL_N * NL_N) |i| {
        sum += @intFromFloat(sums[i] / weights[i] * 255.0 + 0.5);
    }
    return sum;
}

// ============================================================================
// 4. Jacobi-2D 5-Point Stencil (256x256 f64 x 30 steps)
// ============================================================================
const JAC_N: usize = 256;
const JAC_STEPS: usize = 30;

var g_jac_init_a: [JAC_N * JAC_N]f64 = undefined;
var g_jac_init_b: [JAC_N * JAC_N]f64 = undefined;
var g_jac_a: [JAC_N * JAC_N]f64 = undefined;
var g_jac_b_ring: [3][JAC_N]f64 = undefined;

fn jacInit() void {
    const inv_n = 1.0 / @as(f64, @floatFromInt(JAC_N));
    for (0..JAC_N) |i| {
        for (0..JAC_N) |j| {
            g_jac_init_a[i * JAC_N + j] = @as(f64, @floatFromInt(i * (j + 2) + 2)) * inv_n;
            g_jac_init_b[i * JAC_N + j] = @as(f64, @floatFromInt(i * (j + 3) + 3)) * inv_n;
        }
    }
}

fn jacStepIdi(from: []const f64, to: []f64) void {
    for (1..JAC_N - 1) |i| {
        const r = i * JAC_N;
        for (1..JAC_N - 1) |j| {
            to[r + j] = 0.2 * ((((from[r + j] + from[r + j - 1]) + from[r + j + 1]) +
                from[r + JAC_N + j]) + from[r - JAC_N + j]);
        }
    }
}

fn benchJacobi2dIdiomatic() u64 {
    const a = common.allocator.alloc(f64, JAC_N * JAC_N) catch unreachable;
    const b = common.allocator.alloc(f64, JAC_N * JAC_N) catch unreachable;
    defer common.allocator.free(a);
    defer common.allocator.free(b);
    @memcpy(a, &g_jac_init_a);
    @memcpy(b, &g_jac_init_b);

    for (0..JAC_STEPS) |_| {
        jacStepIdi(a, b);
        jacStepIdi(b, a);
    }

    var sum: f64 = 0.0;
    for (a) |v| sum += v;
    return @intFromFloat((sum / @as(f64, @floatFromInt(JAC_N * JAC_N))) * 1_000_000.0 + 0.5);
}

inline fn jacStencilRowOpt(r_up: [*]const f64, r_mid: [*]const f64, r_dn: [*]const f64, dst: [*]f64) void {
    const V4 = @Vector(4, f64);
    const v02: V4 = @splat(0.2);
    var j: usize = 1;
    while (j + 4 <= JAC_N - 1) : (j += 4) {
        const vc: V4 = (r_mid + j)[0..4].*;
        const vl: V4 = (r_mid + j - 1)[0..4].*;
        const vr: V4 = (r_mid + j + 1)[0..4].*;
        const vd: V4 = (r_dn + j)[0..4].*;
        const vu: V4 = (r_up + j)[0..4].*;
        const s = (((vc + vl) + vr) + vd) + vu;
        (dst + j)[0..4].* = v02 * s;
    }
    while (j < JAC_N - 1) : (j += 1) {
        dst[j] = 0.2 * ((((r_mid[j] + r_mid[j - 1]) + r_mid[j + 1]) + r_dn[j]) + r_up[j]);
    }
}

fn benchJacobi2dOptimized() u64 {
    const a: [*]f64 = &g_jac_a;
    const b_init: [*]const f64 = &g_jac_init_b;
    const b_bot = b_init + (JAC_N - 1) * JAC_N;
    @memcpy(&g_jac_a, &g_jac_init_a);

    for (0..JAC_STEPS) |_| {
        var b_prev: [*]f64 = &g_jac_b_ring[0];
        var b_cur: [*]f64 = &g_jac_b_ring[1];
        var b_next: [*]f64 = &g_jac_b_ring[2];

        @memcpy(b_prev[0..JAC_N], b_init[0..JAC_N]);
        b_cur[0] = b_init[JAC_N];
        b_cur[JAC_N - 1] = b_init[2 * JAC_N - 1];
        jacStencilRowOpt(a, a + JAC_N, a + 2 * JAC_N, b_cur);

        for (2..JAC_N - 1) |i| {
            b_next[0] = b_init[i * JAC_N];
            b_next[JAC_N - 1] = b_init[i * JAC_N + JAC_N - 1];
            jacStencilRowOpt(a + (i - 1) * JAC_N, a + i * JAC_N, a + (i + 1) * JAC_N, b_next);
            jacStencilRowOpt(b_prev, b_cur, b_next, a + (i - 1) * JAC_N);
            const tmp = b_prev;
            b_prev = b_cur;
            b_cur = b_next;
            b_next = tmp;
        }
        jacStencilRowOpt(b_prev, b_cur, b_bot, a + (JAC_N - 2) * JAC_N);
    }

    var sum: f64 = 0.0;
    for (g_jac_a) |v| sum += v;
    return @intFromFloat((sum / @as(f64, @floatFromInt(JAC_N * JAC_N))) * 1_000_000.0 + 0.5);
}

pub fn main() void {
    bgInit();
    cpInit();
    nlInit();
    jacInit();

    common.run("bilateral_grid", "idiomatic", benchBilateralGridIdiomatic, 15_000_000, 15);
    common.run("bilateral_grid", "optimized", benchBilateralGridOptimized, 15_000_000, 15);
    common.run("camera_pipe", "idiomatic", benchCameraPipeIdiomatic, 15_000_000, 15);
    common.run("camera_pipe", "optimized", benchCameraPipeOptimized, 15_000_000, 15);
    common.run("nl_means", "idiomatic", benchNlMeansIdiomatic, 15_000_000, 15);
    common.run("nl_means", "optimized", benchNlMeansOptimized, 15_000_000, 15);
    common.run("jacobi_2d", "idiomatic", benchJacobi2dIdiomatic, 15_000_000, 15);
    common.run("jacobi_2d", "optimized", benchJacobi2dOptimized, 15_000_000, 15);
}

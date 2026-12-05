const std = @import("std");
const common = @import("bench_common.zig");

inline fn splitmix64Mix(z_in: u64) u64 {
    var z = (z_in ^ (z_in >> 30)) *% 0xbf58476d1ce4e5b9;
    z = (z ^ (z >> 27)) *% 0x94d049bb133111eb;
    return z ^ (z >> 31);
}

// ============================================================================
// 1. 2D Convex Hull — Andrew's Monotone Chain (65,536 points)
// ============================================================================
const CH_N: usize = 65536;

var g_ch_pts: []u64 = undefined;
var g_ch_work: []u64 = undefined;
var g_ch_tmp: []u64 = undefined;
var g_ch_hull: []u64 = undefined;

fn chInit() !void {
    g_ch_pts = try common.allocator.alloc(u64, CH_N);
    g_ch_work = try common.allocator.alloc(u64, CH_N);
    g_ch_tmp = try common.allocator.alloc(u64, CH_N);
    g_ch_hull = try common.allocator.alloc(u64, CH_N * 2);
    var st: u64 = 0x1122334455667788;
    for (g_ch_pts) |*p| {
        const r = common.splitmix64Next(&st);
        const x = r % 1_000_000;
        const y = (r >> 20) % 1_000_000;
        p.* = (x << 32) | y;
    }
}

inline fn chCross(a: u64, b: u64, c: u64) i64 {
    const ax: i64 = @intCast(a >> 32);
    const ay: i64 = @intCast(a & 0xFFFF_FFFF);
    const bx: i64 = @intCast(b >> 32);
    const by: i64 = @intCast(b & 0xFFFF_FFFF);
    const cx: i64 = @intCast(c >> 32);
    const cy: i64 = @intCast(c & 0xFFFF_FFFF);
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
}

fn chMonotoneChain(sorted: []const u64, hull: []u64) u64 {
    const m = sorted.len;
    var k: usize = 0;
    for (sorted) |p| {
        if (k > 0 and hull[k - 1] == p) continue;
        while (k >= 2 and chCross(hull[k - 2], hull[k - 1], p) <= 0) {
            k -= 1;
        }
        hull[k] = p;
        k += 1;
    }
    const t = k + 1;
    var idx: usize = m;
    while (idx > 0) {
        idx -= 1;
        const p = sorted[idx];
        if (k > 0 and hull[k - 1] == p) continue;
        while (k >= t and chCross(hull[k - 2], hull[k - 1], p) <= 0) {
            k -= 1;
        }
        hull[k] = p;
        k += 1;
    }
    if (k > 1) k -= 1;
    var h: u64 = 0xcbf29ce484222325;
    for (hull[0..k]) |v| {
        h = (h ^ v) *% 0x100000001b3;
    }
    return (@as(u64, k) << 40) ^ h;
}

fn radixSortPts(work: []u64, tmp: []u64) void {
    const n = work.len;
    if (n <= 32) {
        std.sort.pdq(u64, work, {}, std.sort.asc(u64));
        return;
    }
    const shifts = [6]u6{ 0, 8, 16, 32, 40, 48 };
    var hist: [6][256]u32 = std.mem.zeroes([6][256]u32);
    for (work) |v| {
        hist[0][@intCast(v & 255)] += 1;
        hist[1][@intCast((v >> 8) & 255)] += 1;
        hist[2][@intCast((v >> 16) & 255)] += 1;
        hist[3][@intCast((v >> 32) & 255)] += 1;
        hist[4][@intCast((v >> 40) & 255)] += 1;
        hist[5][@intCast((v >> 48) & 255)] += 1;
    }
    var src = work;
    var dst = tmp;
    for (0..6) |p| {
        var c = &hist[p];
        var skip = false;
        var sum: u32 = 0;
        for (0..256) |b| {
            const cnt = c[b];
            if (cnt == @as(u32, @intCast(n))) {
                skip = true;
                break;
            }
            c[b] = sum;
            sum += cnt;
        }
        if (skip) continue;
        const sh = shifts[p];
        for (src) |v| {
            const b: usize = @intCast((v >> sh) & 255);
            const pos = c[b];
            c[b] = pos + 1;
            dst[pos] = v;
        }
        const sw = src;
        src = dst;
        dst = sw;
    }
    if (src.ptr != work.ptr) {
        @memcpy(work, src);
    }
}

fn benchConvexHullIdiomatic() u64 {
    @memcpy(g_ch_work, g_ch_pts);
    std.sort.pdq(u64, g_ch_work, {}, std.sort.asc(u64));
    return chMonotoneChain(g_ch_work, g_ch_hull);
}

fn benchConvexHullOptimized() u64 {
    const pts = g_ch_pts;
    var p0 = pts[0];
    var p1 = p0;
    var p2 = p0;
    var p3 = p0;
    const x_init: i64 = @intCast(p0 >> 32);
    const y_init: i64 = @intCast(p0 & 0xFFFF_FFFF);
    var min_sum = x_init + y_init;
    var max_sum = min_sum;
    var min_diff = x_init - y_init;
    var max_diff = min_diff;

    for (pts[1..]) |p| {
        const x: i64 = @intCast(p >> 32);
        const y: i64 = @intCast(p & 0xFFFF_FFFF);
        const s = x + y;
        const d = x - y;
        if (s < min_sum) { min_sum = s; p0 = p; }
        if (d > max_diff) { max_diff = d; p1 = p; }
        if (s > max_sum) { max_sum = s; p2 = p; }
        if (d < min_diff) { min_diff = d; p3 = p; }
    }

    const x0: i64 = @intCast(p0 >> 32);
    const y0: i64 = @intCast(p0 & 0xFFFF_FFFF);
    const x1: i64 = @intCast(p1 >> 32);
    const y1: i64 = @intCast(p1 & 0xFFFF_FFFF);
    const x2: i64 = @intCast(p2 >> 32);
    const y2: i64 = @intCast(p2 & 0xFFFF_FFFF);
    const x3: i64 = @intCast(p3 >> 32);
    const y3: i64 = @intCast(p3 & 0xFFFF_FFFF);

    const dx0 = x1 - x0;
    const dy0 = y1 - y0;
    const k0 = dy0 * x0 - dx0 * y0 - 1;
    const dx1 = x2 - x1;
    const dy1 = y2 - y1;
    const k1 = dy1 * x1 - dx1 * y1 - 1;
    const dx2 = x3 - x2;
    const dy2 = y3 - y2;
    const k2 = dy2 * x2 - dx2 * y2 - 1;
    const dx3 = x0 - x3;
    const dy3 = y0 - y3;
    const k3 = dy3 * x3 - dx3 * y3 - 1;

    const work = g_ch_work;
    var surv: usize = 0;
    for (pts) |p| {
        const x: i64 = @intCast(p >> 32);
        const y: i64 = @intCast(p & 0xFFFF_FFFF);
        const e0 = dx0 * y - dy0 * x + k0;
        const e1 = dx1 * y - dy1 * x + k1;
        const e2 = dx2 * y - dy2 * x + k2;
        const e3 = dx3 * y - dy3 * x + k3;
        if ((e0 | e1 | e2 | e3) < 0) {
            work[surv] = p;
            surv += 1;
        }
    }

    radixSortPts(work[0..surv], g_ch_tmp[0..surv]);
    return chMonotoneChain(work[0..surv], g_ch_hull);
}

// ============================================================================
// 2. 2D AABB Collision Broadphase (2,048 boxes)
// ============================================================================
const AABB_N: usize = 2048;

var g_bx_min: []i32 = undefined;
var g_bx_max: []i32 = undefined;
var g_by_min: []i32 = undefined;
var g_by_max: []i32 = undefined;
var g_sap_keys: []u32 = undefined;
var g_sap_tmp: []u32 = undefined;
var g_s_xmin: []i32 = undefined;
var g_s_xmax: []i32 = undefined;
var g_s_ymin: []i32 = undefined;
var g_s_ymax: []i32 = undefined;
var g_s_id: []u32 = undefined;

fn aabbInit() !void {
    g_bx_min = try common.allocator.alloc(i32, AABB_N);
    g_bx_max = try common.allocator.alloc(i32, AABB_N);
    g_by_min = try common.allocator.alloc(i32, AABB_N);
    g_by_max = try common.allocator.alloc(i32, AABB_N);
    g_sap_keys = try common.allocator.alloc(u32, AABB_N);
    g_sap_tmp = try common.allocator.alloc(u32, AABB_N);
    g_s_xmin = try common.allocator.alloc(i32, AABB_N);
    g_s_xmax = try common.allocator.alloc(i32, AABB_N);
    g_s_ymin = try common.allocator.alloc(i32, AABB_N);
    g_s_ymax = try common.allocator.alloc(i32, AABB_N);
    g_s_id = try common.allocator.alloc(u32, AABB_N);

    var st: u64 = 0x2233445566778899;
    for (0..AABB_N) |i| {
        const r1 = common.splitmix64Next(&st);
        const r2 = common.splitmix64Next(&st);
        const x0: i32 = @intCast(r1 % 100_000);
        const y0: i32 = @intCast((r1 >> 20) % 100_000);
        const w: i32 = @intCast(10 + (r2 % 591));
        const h: i32 = @intCast(10 + ((r2 >> 16) % 591));
        g_bx_min[i] = x0;
        g_bx_max[i] = x0 + w;
        g_by_min[i] = y0;
        g_by_max[i] = y0 + h;
    }
}

fn benchAabbIdiomatic() u64 {
    var count: u64 = 0;
    var xor_sum: u64 = 0;
    for (0..AABB_N) |i| {
        const ax0 = g_bx_min[i];
        const ax1 = g_bx_max[i];
        const ay0 = g_by_min[i];
        const ay1 = g_by_max[i];
        for ((i + 1)..AABB_N) |j| {
            if (ax0 <= g_bx_max[j] and g_bx_min[j] <= ax1 and
                ay0 <= g_by_max[j] and g_by_min[j] <= ay1)
            {
                count += 1;
                const key = (@as(u64, i) << 16) | @as(u64, j);
                xor_sum ^= splitmix64Mix(key);
            }
        }
    }
    return (count << 32) ^ xor_sum;
}

fn benchAabbOptimized() u64 {
    var h0: [512]u32 = std.mem.zeroes([512]u32);
    var h1: [512]u32 = std.mem.zeroes([512]u32);
    const keys = g_sap_keys;
    const tmp = g_sap_tmp;

    for (0..AABB_N) |i| {
        const x: u32 = @intCast(g_bx_min[i]);
        const k = (x << 12) | @as(u32, @intCast(i));
        keys[i] = k;
        h0[x & 511] += 1;
        h1[(x >> 9) & 511] += 1;
    }
    var s0: u32 = 0;
    var s1: u32 = 0;
    for (0..512) |b| {
        const c0 = h0[b]; h0[b] = s0; s0 += c0;
        const c1 = h1[b]; h1[b] = s1; s1 += c1;
    }
    for (0..AABB_N) |i| {
        const k = keys[i];
        const b = (k >> 12) & 511;
        const pos = h0[b];
        h0[b] = pos + 1;
        tmp[pos] = k;
    }
    for (0..AABB_N) |i| {
        const k = tmp[i];
        const b = (k >> 21) & 511;
        const pos = h1[b];
        h1[b] = pos + 1;
        keys[pos] = k;
    }

    const sxmin = g_s_xmin;
    const sxmax = g_s_xmax;
    const symin = g_s_ymin;
    const symax = g_s_ymax;
    const sid = g_s_id;

    for (0..AABB_N) |i| {
        const id: usize = keys[i] & 4095;
        sxmin[i] = g_bx_min[id];
        sxmax[i] = g_bx_max[id];
        symin[i] = g_by_min[id];
        symax[i] = g_by_max[id];
        sid[i] = @intCast(id);
    }

    var count: u64 = 0;
    var xor_sum: u64 = 0;
    for (0..AABB_N) |a| {
        const ax1 = sxmax[a];
        const ay0 = symin[a];
        const ay1 = symax[a];
        const id_a = sid[a];
        for ((a + 1)..AABB_N) |b| {
            if (sxmin[b] > ax1) break;
            if (ay0 <= symax[b] and symin[b] <= ay1) {
                const id_b = sid[b];
                const lo = if (id_a < id_b) id_a else id_b;
                const hi = if (id_a < id_b) id_b else id_a;
                count += 1;
                xor_sum ^= splitmix64Mix((@as(u64, lo) << 16) | @as(u64, hi));
            }
        }
    }
    return (count << 32) ^ xor_sum;
}

// ============================================================================
// 3. 2D K-D Tree Exact Nearest-Neighbor Search (16,383 points, 16,384 queries)
// ============================================================================
const KD_N: usize = 16383;
const KD_Q: usize = 16384;
const KD_NONE: u32 = 0xFFFF_FFFF;

var g_kd_x: []i32 = undefined;
var g_kd_y: []i32 = undefined;
var g_kd_left: []u32 = undefined;
var g_kd_right: []u32 = undefined;
var g_kd_axis: []u8 = undefined;
var g_heap_xy: []u64 = undefined;
var g_qx: []i32 = undefined;
var g_qy: []i32 = undefined;

fn kdBuildRec(buf: []u64, lo: usize, hi: usize, depth: usize, heap_idx: usize, next_id: *u32) u32 {
    const len = hi - lo;
    if (len == 0) return KD_NONE;
    const axis = depth & 1;
    if (axis == 1) {
        for (buf[lo..hi]) |*p| {
            p.* = std.math.rotl(u64, p.*, 32);
        }
    }
    std.sort.pdq(u64, buf[lo..hi], {}, std.sort.asc(u64));
    if (axis == 1) {
        for (buf[lo..hi]) |*p| {
            p.* = std.math.rotl(u64, p.*, 32);
        }
    }
    const mid = lo + (len >> 1);
    const p = buf[mid];
    const id = next_id.*;
    next_id.* += 1;
    g_kd_x[id] = @intCast(p >> 32);
    g_kd_y[id] = @intCast(p & 0xFFFF_FFFF);
    g_kd_axis[id] = @intCast(axis);
    g_heap_xy[heap_idx] = p;
    if (len == 1) {
        g_kd_left[id] = KD_NONE;
        g_kd_right[id] = KD_NONE;
    } else {
        g_kd_left[id] = kdBuildRec(buf, lo, mid, depth + 1, heap_idx * 2 + 1, next_id);
        g_kd_right[id] = kdBuildRec(buf, mid + 1, hi, depth + 1, heap_idx * 2 + 2, next_id);
    }
    return id;
}

fn kdInit() !void {
    const buf = try common.allocator.alloc(u64, KD_N);
    defer common.allocator.free(buf);
    g_kd_x = try common.allocator.alloc(i32, KD_N);
    g_kd_y = try common.allocator.alloc(i32, KD_N);
    g_kd_left = try common.allocator.alloc(u32, KD_N);
    g_kd_right = try common.allocator.alloc(u32, KD_N);
    g_kd_axis = try common.allocator.alloc(u8, KD_N);
    g_heap_xy = try common.allocator.alloc(u64, KD_N);
    g_qx = try common.allocator.alloc(i32, KD_Q);
    g_qy = try common.allocator.alloc(i32, KD_Q);

    var st: u64 = 0x33445566778899AA;
    for (buf) |*p| {
        const r = common.splitmix64Next(&st);
        const x = r % 1_000_000;
        const y = (r >> 20) % 1_000_000;
        p.* = (x << 32) | y;
    }
    for (0..KD_Q) |q| {
        const r = common.splitmix64Next(&st);
        g_qx[q] = @intCast(r % 1_000_000);
        g_qy[q] = @intCast((r >> 20) % 1_000_000);
    }
    var next_id: u32 = 0;
    _ = kdBuildRec(buf, 0, KD_N, 0, 0, &next_id);
}

fn benchKdTreeIdiomatic() u64 {
    var total: u64 = 0;
    var stack: [64]u32 = undefined;
    for (0..KD_Q) |q| {
        const qx: i64 = g_qx[q];
        const qy: i64 = g_qy[q];
        var best: u64 = 0x7FFF_FFFF_FFFF_FFFF;
        var sp: usize = 0;
        stack[sp] = 0;
        sp += 1;
        while (sp > 0) {
            sp -= 1;
            const idx = stack[sp];
            const dx = qx - g_kd_x[idx];
            const dy = qy - g_kd_y[idx];
            const d2: u64 = @intCast(dx * dx + dy * dy);
            if (d2 < best) best = d2;
            const left = g_kd_left[idx];
            const right = g_kd_right[idx];
            if (left != KD_NONE) {
                const diff = if (g_kd_axis[idx] == 0) dx else dy;
                const diff2: u64 = @intCast(diff * diff);
                if (diff >= 0 or diff2 < best) {
                    stack[sp] = right;
                    sp += 1;
                }
                if (diff <= 0 or diff2 < best) {
                    stack[sp] = left;
                    sp += 1;
                }
            }
        }
        total +%= best;
    }
    return total;
}

fn benchKdTreeOptimized() u64 {
    const heap = g_heap_xy;
    const qx_arr = g_qx;
    const qy_arr = g_qy;
    var total: u64 = 0;
    var far_node: [32]u32 = undefined;
    var far_d2: [32]u64 = undefined;

    for (0..KD_Q) |q| {
        const qx: i64 = qx_arr[q];
        const qy: i64 = qy_arr[q];
        var best: u64 = 0x7FFF_FFFF_FFFF_FFFF;
        var sp: usize = 0;
        var idx: u32 = 0;
        var axis: u32 = 0;
        while (true) {
            while (true) {
                const p = heap[idx];
                const dx = qx - @as(i64, @intCast(p >> 32));
                const dy = qy - @as(i64, @intCast(p & 0xFFFF_FFFF));
                const d2: u64 = @intCast(dx * dx + dy * dy);
                if (d2 < best) best = d2;
                const left = (idx << 1) + 1;
                if (left >= KD_N) break;
                const diff = if (axis == 0) dx else dy;
                const diff2: u64 = @intCast(diff * diff);
                const go_right: u32 = @intFromBool(diff > 0);
                const near = left + go_right;
                const far = left + (1 - go_right);
                axis ^= 1;
                if (diff2 < best) {
                    far_node[sp] = (far << 1) | axis;
                    far_d2[sp] = diff2;
                    sp += 1;
                }
                idx = near;
            }
            var found = false;
            while (sp > 0) {
                sp -= 1;
                if (far_d2[sp] < best) {
                    const packed_v = far_node[sp];
                    idx = packed_v >> 1;
                    axis = packed_v & 1;
                    found = true;
                    break;
                }
            }
            if (!found) break;
        }
        total +%= best;
    }
    return total;
}

// ============================================================================
// 4. 2D Integer Edge-Function Triangle Rasterizer (256x256 u32, 1,024 triangles)
// ============================================================================
const FB_W: usize = 256;
const FB_H: usize = 256;
const FB_N: usize = FB_W * FB_H;
const TRI_N: usize = 1024;

var g_tx0: []i32 = undefined;
var g_ty0: []i32 = undefined;
var g_tx1: []i32 = undefined;
var g_ty1: []i32 = undefined;
var g_tx2: []i32 = undefined;
var g_ty2: []i32 = undefined;
var g_tcol: []u32 = undefined;
var g_fb: []u32 = undefined;

fn triInit() !void {
    g_tx0 = try common.allocator.alloc(i32, TRI_N);
    g_ty0 = try common.allocator.alloc(i32, TRI_N);
    g_tx1 = try common.allocator.alloc(i32, TRI_N);
    g_ty1 = try common.allocator.alloc(i32, TRI_N);
    g_tx2 = try common.allocator.alloc(i32, TRI_N);
    g_ty2 = try common.allocator.alloc(i32, TRI_N);
    g_tcol = try common.allocator.alloc(u32, TRI_N);
    g_fb = try common.allocator.alloc(u32, FB_N);

    var st: u64 = 0x445566778899AABB;
    for (0..TRI_N) |t| {
        const r1 = common.splitmix64Next(&st);
        const r2 = common.splitmix64Next(&st);
        const r3 = common.splitmix64Next(&st);
        const cx: i32 = @as(i32, @intCast(r1 % 224)) - 16;
        const cy: i32 = @as(i32, @intCast((r1 >> 16) % 224)) - 16;
        const x0 = cx + @as(i32, @intCast((r1 >> 32) % 96));
        const y0 = cy + @as(i32, @intCast((r1 >> 48) % 96));
        var x1 = cx + @as(i32, @intCast(r2 % 96));
        var y1 = cy + @as(i32, @intCast((r2 >> 16) % 96));
        var x2 = cx + @as(i32, @intCast((r2 >> 32) % 96));
        var y2 = cy + @as(i32, @intCast((r2 >> 48) % 96));
        const area2 = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0);
        if (area2 < 0) {
            const tx = x1; x1 = x2; x2 = tx;
            const ty = y1; y1 = y2; y2 = ty;
        } else if (area2 == 0) {
            x1 = x0 + 17; y1 = y0 + 3;
            x2 = x0 + 5; y2 = y0 + 19;
        }
        g_tx0[t] = x0; g_ty0[t] = y0;
        g_tx1[t] = x1; g_ty1[t] = y1;
        g_tx2[t] = x2; g_ty2[t] = y2;
        g_tcol[t] = @as(u32, @truncate(r3)) | 1;
    }
}

inline fn fbChecksum(fb: []const u32) u64 {
    var sum: u64 = 0;
    var xh: u64 = 0;
    for (fb, 0..) |pix, i| {
        const v: u64 = pix;
        const idx: u64 = i;
        sum +%= v *% (idx +% 1);
        xh ^= v *% (0x9e3779b97f4a7c15 ^ idx);
    }
    return sum ^ (xh << 1) ^ (xh >> 1);
}

fn benchTriangleRasterIdiomatic() u64 {
    const fb = g_fb;
    @memset(fb, 0);
    for (0..TRI_N) |t| {
        const x0 = g_tx0[t];
        const y0 = g_ty0[t];
        const x1 = g_tx1[t];
        const y1 = g_ty1[t];
        const x2 = g_tx2[t];
        const y2 = g_ty2[t];
        const col = g_tcol[t];

        var min_x = @min(x0, @min(x1, x2));
        var max_x = @max(x0, @max(x1, x2));
        var min_y = @min(y0, @min(y1, y2));
        var max_y = @max(y0, @max(y1, y2));
        if (min_x < 0) min_x = 0;
        if (min_y < 0) min_y = 0;
        if (max_x >= @as(i32, FB_W)) max_x = @as(i32, FB_W) - 1;
        if (max_y >= @as(i32, FB_H)) max_y = @as(i32, FB_H) - 1;
        if (min_x > max_x or min_y > max_y) continue;

        var py = min_y;
        while (py <= max_y) : (py += 1) {
            const row: usize = @as(usize, @intCast(py)) * FB_W;
            var px = min_x;
            while (px <= max_x) : (px += 1) {
                const e0 = (x1 - x0) * (py - y0) - (y1 - y0) * (px - x0);
                const e1 = (x2 - x1) * (py - y1) - (y2 - y1) * (px - x1);
                const e2 = (x0 - x2) * (py - y2) - (y0 - y2) * (px - x2);
                if ((e0 | e1 | e2) >= 0) {
                    fb[row + @as(usize, @intCast(px))] ^= col;
                }
            }
        }
    }
    return fbChecksum(fb);
}

fn benchTriangleRasterOptimized() u64 {
    const I32x8 = @Vector(8, i32);
    const U32x8 = @Vector(8, u32);
    const fb = g_fb;
    @memset(fb, 0);
    const v_lanes = I32x8{ 0, 1, 2, 3, 4, 5, 6, 7 };
    const v_zero_i: I32x8 = @splat(0);
    const v_zero_u: U32x8 = @splat(0);

    for (0..TRI_N) |t| {
        const x0 = g_tx0[t];
        const y0 = g_ty0[t];
        const x1 = g_tx1[t];
        const y1 = g_ty1[t];
        const x2 = g_tx2[t];
        const y2 = g_ty2[t];
        const col = g_tcol[t];

        var min_x = @min(x0, @min(x1, x2));
        var max_x = @max(x0, @max(x1, x2));
        var min_y = @min(y0, @min(y1, y2));
        var max_y = @max(y0, @max(y1, y2));
        if (min_x < 0) min_x = 0;
        if (min_y < 0) min_y = 0;
        if (max_x >= @as(i32, FB_W)) max_x = @as(i32, FB_W) - 1;
        if (max_y >= @as(i32, FB_H)) max_y = @as(i32, FB_H) - 1;
        if (min_x > max_x or min_y > max_y) continue;

        const dx0 = y0 - y1;
        const dy0 = x1 - x0;
        const dx1 = y1 - y2;
        const dy1 = x2 - x1;
        const dx2 = y2 - y0;
        const dy2 = x0 - x2;

        var row_e0 = dy0 * (min_y - y0) + dx0 * (min_x - x0);
        var row_e1 = dy1 * (min_y - y1) + dx1 * (min_x - x1);
        var row_e2 = dy2 * (min_y - y2) + dx2 * (min_x - x2);

        const v_init0: I32x8 = @as(I32x8, @splat(dx0)) *% v_lanes;
        const v_init1: I32x8 = @as(I32x8, @splat(dx1)) *% v_lanes;
        const v_init2: I32x8 = @as(I32x8, @splat(dx2)) *% v_lanes;
        const v_step0: I32x8 = @splat(dx0 * 8);
        const v_step1: I32x8 = @splat(dx1 * 8);
        const v_step2: I32x8 = @splat(dx2 * 8);
        const v_col: U32x8 = @splat(col);

        var py = min_y;
        while (py <= max_y) : (py += 1) {
            const row_off: usize = @as(usize, @intCast(py)) << 8;
            var ve0: I32x8 = @as(I32x8, @splat(row_e0)) +% v_init0;
            var ve1: I32x8 = @as(I32x8, @splat(row_e1)) +% v_init1;
            var ve2: I32x8 = @as(I32x8, @splat(row_e2)) +% v_init2;
            var px = min_x;
            while (px + 7 <= max_x) : (px += 8) {
                const vor = (ve0 | ve1) | ve2;
                const inside = vor >= v_zero_i;
                const off = row_off + @as(usize, @intCast(px));
                const cur: U32x8 = fb[off..][0..8].*;
                const delta = @select(u32, inside, v_col, v_zero_u);
                fb[off..][0..8].* = cur ^ delta;
                ve0 +%= v_step0;
                ve1 +%= v_step1;
                ve2 +%= v_step2;
            }
            if (px <= max_x) {
                var e0 = ve0[0];
                var e1 = ve1[0];
                var e2 = ve2[0];
                while (px <= max_x) : (px += 1) {
                    if ((e0 | e1 | e2) >= 0) {
                        fb[row_off + @as(usize, @intCast(px))] ^= col;
                    }
                    e0 += dx0;
                    e1 += dx1;
                    e2 += dx2;
                }
            }
            row_e0 += dy0;
            row_e1 += dy1;
            row_e2 += dy2;
        }
    }
    return fbChecksum(fb);
}

pub fn main() !void {
    try chInit();
    try aabbInit();
    try kdInit();
    try triInit();

    common.run("convex_hull", "idiomatic", benchConvexHullIdiomatic, 15_000_000, 15);
    common.run("convex_hull", "optimized", benchConvexHullOptimized, 15_000_000, 15);
    common.run("aabb_broadphase", "idiomatic", benchAabbIdiomatic, 15_000_000, 15);
    common.run("aabb_broadphase", "optimized", benchAabbOptimized, 15_000_000, 15);
    common.run("kdtree_nn", "idiomatic", benchKdTreeIdiomatic, 15_000_000, 15);
    common.run("kdtree_nn", "optimized", benchKdTreeOptimized, 15_000_000, 15);
    common.run("triangle_raster", "idiomatic", benchTriangleRasterIdiomatic, 15_000_000, 15);
    common.run("triangle_raster", "optimized", benchTriangleRasterOptimized, 15_000_000, 15);
}

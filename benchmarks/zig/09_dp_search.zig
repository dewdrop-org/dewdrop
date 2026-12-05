const std = @import("std");
const common = @import("bench_common.zig");

// ============================================================================
// 1. 0/1 Knapsack DP (N = 160 items, capacity W = 4096)
// ============================================================================
const KS_N: usize = 160;
const KS_W: usize = 4096;

var g_ks_wt: [KS_N]u32 = undefined;
var g_ks_val: [KS_N]u32 = undefined;
var g_ks_dp: [KS_W + 1]u32 = undefined;

fn knapsackInit() void {
    var st: u64 = 1311768467463790320; // 0x123456789ABCDEF0
    for (0..KS_N) |i| {
        const r = common.splitmix64Next(&st);
        g_ks_wt[i] = @intCast((r % 120) + 1);
        g_ks_val[i] = @intCast(((r >> 16) % 500) + 1);
    }
}

fn benchKnapsackIdiomatic() u64 {
    const w_cap = common.blackBoxUsize(KS_W);
    const dp = common.allocator.alloc(u32, w_cap + 1) catch unreachable;
    defer common.allocator.free(dp);
    @memset(dp, 0);

    for (0..KS_N) |i| {
        const wi: usize = g_ks_wt[i];
        const vi: u32 = g_ks_val[i];
        var w = w_cap;
        while (w >= wi) {
            const cand = dp[w - wi] +% vi;
            if (cand > dp[w]) dp[w] = cand;
            if (w == 0) break;
            w -= 1;
        }
    }
    return @as(u64, dp[w_cap]) *% 1_000_003 +% @as(u64, dp[w_cap / 2]) *% 31 +% @as(u64, dp[w_cap / 4]);
}

fn benchKnapsackOptimized() u64 {
    const Vec8 = @Vector(8, u32);
    const w_cap = common.blackBoxUsize(KS_W);
    const dp: [*]u32 = &g_ks_dp;
    dp[0] = 0;
    var cur_max: usize = 0;

    for (0..KS_N) |i| {
        const wi: usize = g_ks_wt[i];
        const vi: u32 = g_ks_val[i];
        if (cur_max < w_cap) {
            var next_max = cur_max + wi;
            if (next_max > w_cap) next_max = w_cap;
            const fill_v = dp[cur_max];
            var u = cur_max + 1;
            while (u <= next_max) : (u += 1) {
                dp[u] = fill_v;
            }
            cur_max = next_max;
        }
        var w = cur_max;
        if (wi >= 8) {
            const vval: Vec8 = @splat(vi);
            const stop = wi + 7;
            while (w >= stop) {
                const base = w - 7;
                const prev: Vec8 = dp[base - wi ..][0..8].*;
                const cur: Vec8 = dp[base..][0..8].*;
                dp[base..][0..8].* = @max(cur, prev +% vval);
                w -= 8;
            }
        }
        while (w >= wi) {
            const cand = dp[w - wi] +% vi;
            if (cand > dp[w]) dp[w] = cand;
            if (w == 0) break;
            w -= 1;
        }
    }
    if (cur_max < w_cap) {
        const fill_v = dp[cur_max];
        var u = cur_max + 1;
        while (u <= w_cap) : (u += 1) {
            dp[u] = fill_v;
        }
    }
    return @as(u64, dp[w_cap]) *% 1_000_003 +% @as(u64, dp[w_cap / 2]) *% 31 +% @as(u64, dp[w_cap / 4]);
}

// ============================================================================
// 2. Edit Distance (64 pairs of 64-byte strings over 'a'..'h')
// ============================================================================
const ED_PAIRS: usize = 64;
const ED_LEN: usize = 64;
const ED_TOTAL: usize = ED_PAIRS * ED_LEN;

var g_ed_a: [ED_TOTAL]u8 = undefined;
var g_ed_b: [ED_TOTAL]u8 = undefined;

fn editDistInit() void {
    var st: u64 = 9876543210987654321;
    for (0..ED_PAIRS) |p| {
        const base = p * ED_LEN;
        for (0..ED_LEN) |j| {
            g_ed_a[base + j] = @intCast(97 + (common.splitmix64Next(&st) & 7));
        }
        for (0..ED_LEN) |j| {
            g_ed_b[base + j] = @intCast(97 + (common.splitmix64Next(&st) & 7));
        }
    }
}

fn benchEditDistanceIdiomatic() u64 {
    const pairs = common.blackBoxUsize(ED_PAIRS);
    var prev: [ED_LEN + 1]u32 = undefined;
    var curr: [ED_LEN + 1]u32 = undefined;
    var total: u64 = 0;

    for (0..pairs) |p| {
        const a = g_ed_a[p * ED_LEN ..][0..ED_LEN];
        const b = g_ed_b[p * ED_LEN ..][0..ED_LEN];
        for (0..(ED_LEN + 1)) |j| prev[j] = @intCast(j);
        for (0..ED_LEN) |i| {
            const ca = a[i];
            curr[0] = @intCast(i + 1);
            for (0..ED_LEN) |j| {
                const cost: u32 = if (ca == b[j]) 0 else 1;
                var m = prev[j + 1] + 1;
                const ins = curr[j] + 1;
                if (ins < m) m = ins;
                const sub = prev[j] + cost;
                if (sub < m) m = sub;
                curr[j + 1] = m;
            }
            @memcpy(&prev, &curr);
        }
        total +%= @as(u64, prev[ED_LEN]) *% @as(u64, p + 1);
    }
    return total;
}

fn benchEditDistanceOptimized() u64 {
    const pairs = common.blackBoxUsize(ED_PAIRS);
    var total: u64 = 0;
    const high_bit: u64 = @as(u64, 1) << 63;

    for (0..pairs) |p| {
        const a = g_ed_a[p * ED_LEN ..][0..ED_LEN];
        const b = g_ed_b[p * ED_LEN ..][0..ED_LEN];
        var peq: [8]u64 = @splat(0);
        for (0..ED_LEN) |i| {
            peq[a[i] - 97] |= @as(u64, 1) << @intCast(i);
        }
        var pv: u64 = ~@as(u64, 0);
        var mv: u64 = 0;
        var score: u64 = ED_LEN;
        for (0..ED_LEN) |j| {
            const eq = peq[b[j] - 97];
            const xv = eq | mv;
            const xh = (((eq & pv) +% pv) ^ pv) | eq;
            var ph = mv | ~(xh | pv);
            var mh = pv & xh;
            if ((ph & high_bit) != 0) {
                score += 1;
            } else if ((mh & high_bit) != 0) {
                score -= 1;
            }
            ph = (ph << 1) | 1;
            mh <<= 1;
            pv = mh | ~(xv | ph);
            mv = ph & xv;
        }
        total +%= score *% @as(u64, p + 1);
    }
    return total;
}

// ============================================================================
// 3. N-Queens Backtracking (N = 12, exact count = 14200)
// ============================================================================
const NQ_N: usize = 12;

fn nqIdiomRec(row: usize, n: usize, col: *[16]u8, d1: *[32]u8, d2: *[32]u8) u64 {
    if (row == n) return 1;
    var count: u64 = 0;
    for (0..n) |c| {
        const idx1 = row + c;
        const idx2 = row + n - c;
        if (col[c] == 0 and d1[idx1] == 0 and d2[idx2] == 0) {
            col[c] = 1;
            d1[idx1] = 1;
            d2[idx2] = 1;
            count += nqIdiomRec(row + 1, n, col, d1, d2);
            col[c] = 0;
            d1[idx1] = 0;
            d2[idx2] = 0;
        }
    }
    return count;
}

fn benchNqueensIdiomatic() u64 {
    const n = common.blackBoxUsize(NQ_N);
    var col: [16]u8 = @splat(0);
    var d1: [32]u8 = @splat(0);
    var d2: [32]u8 = @splat(0);
    return nqIdiomRec(0, n, &col, &d1, &d2);
}

inline fn nqLeaf3(all: u32, cols: u32, d1: u32, d2: u32, avail0: u32) u64 {
    var avail = avail0;
    var count: u64 = 0;
    while (avail != 0) {
        const b0 = avail & (0 -% avail);
        avail ^= b0;
        const c1 = cols | b0;
        const d11 = (d1 | b0) << 1;
        const d21 = (d2 | b0) >> 1;
        var a1 = all & ~(c1 | d11 | d21);
        while (a1 != 0) {
            const b1 = a1 & (0 -% a1);
            a1 ^= b1;
            const last_avail = all & ~((c1 | b1) | ((d11 | b1) << 1) | ((d21 | b1) >> 1));
            count += @as(u64, (0 -% last_avail) >> 31);
        }
    }
    return count;
}

fn nqOptRec(all: u32, cols: u32, d1: u32, d2: u32, rem: u32) u64 {
    var avail = all & ~(cols | d1 | d2);
    if (rem == 3) return nqLeaf3(all, cols, d1, d2, avail);
    var count: u64 = 0;
    while (avail != 0) {
        const bit = avail & (0 -% avail);
        avail ^= bit;
        count += nqOptRec(all, cols | bit, (d1 | bit) << 1, (d2 | bit) >> 1, rem - 1);
    }
    return count;
}

fn benchNqueensOptimized() u64 {
    const n: u32 = @intCast(common.blackBoxUsize(NQ_N));
    if (n <= 1) return 1;
    if (n <= 3) return 0;
    const all: u32 = (@as(u32, 1) << @intCast(n)) - 1;
    const half = n >> 1;
    var total: u64 = 0;
    for (0..half) |c| {
        const bit: u32 = @as(u32, 1) << @intCast(c);
        total += nqOptRec(all, bit, bit << 1, bit >> 1, n - 1);
    }
    total <<= 1;
    if ((n & 1) != 0) {
        const bit: u32 = @as(u32, 1) << @intCast(half);
        total += nqOptRec(all, bit, bit << 1, bit >> 1, n - 1);
    }
    return total;
}

// ============================================================================
// 4. A* Pathfinding on 128x128 Weighted Grid (4 deterministic queries)
// ============================================================================
const GRID_W: usize = 128;
const GRID_N: usize = GRID_W * GRID_W;
const ASTAR_INF: u32 = 1_073_741_823;

var g_grid: [GRID_N]u8 = undefined;
var g_astar_g: [GRID_N]u32 = undefined;
var g_astar_heap: [65536]u64 = undefined;

fn gridInit() void {
    var st: u64 = 246813579246813579;
    for (0..GRID_W) |y| {
        for (0..GRID_W) |x| {
            const r = common.splitmix64Next(&st);
            const cost: u8 = @intCast((r % 9) + 1);
            const corridor = (x == 0 or x == 127 or y == 0 or y == 127 or x == 64 or y == 64);
            const wall = !corridor and (((r >> 16) % 5) == 0);
            g_grid[(y << 7) | x] = if (wall) 0 else cost;
        }
    }
}

inline fn manhattan(x: u32, y: u32, gx: u32, gy: u32) u32 {
    const dx = if (x >= gx) x - gx else gx - x;
    const dy = if (y >= gy) y - gy else gy - y;
    return dx + dy;
}

fn astarQueryIdiomatic(sx: u32, sy: u32, gx: u32, gy: u32) u64 {
    const g_score = common.allocator.alloc(u32, GRID_N) catch unreachable;
    defer common.allocator.free(g_score);
    @memset(g_score, ASTAR_INF);

    var heap: std.ArrayList(u64) = .empty;
    defer heap.deinit(common.allocator);
    heap.ensureTotalCapacity(common.allocator, GRID_N) catch unreachable;

    const start: usize = @intCast((sy << 7) | sx);
    const goal: usize = @intCast((gy << 7) | gx);
    g_score[start] = 0;
    heap.append(common.allocator, (@as(u64, manhattan(sx, sy, gx, gy)) << 16) | @as(u64, start)) catch unreachable;

    const dx_tab = [4]i32{ 1, -1, 0, 0 };
    const dy_tab = [4]i32{ 0, 0, 1, -1 };

    while (heap.items.len > 0) {
        const top = heap.items[0];
        const last = heap.pop().?;
        const hlen = heap.items.len;
        if (hlen > 0) {
            heap.items[0] = last;
            var pos: usize = 0;
            while (true) {
                const l = (pos << 1) + 1;
                const r = l + 1;
                var sm = pos;
                if (l < hlen and heap.items[l] < heap.items[sm]) sm = l;
                if (r < hlen and heap.items[r] < heap.items[sm]) sm = r;
                if (sm == pos) break;
                const tmp = heap.items[pos];
                heap.items[pos] = heap.items[sm];
                heap.items[sm] = tmp;
                pos = sm;
            }
        }
        const u: usize = @intCast(top & 65535);
        const f: u32 = @intCast(top >> 16);
        const gu = g_score[u];
        const ux: u32 = @intCast(u & 127);
        const uy: u32 = @intCast(u >> 7);
        if (f > gu + manhattan(ux, uy, gx, gy)) continue;
        if (u == goal) return @as(u64, gu);
        for (0..4) |dir| {
            const nx = @as(i32, @intCast(ux)) + dx_tab[dir];
            const ny = @as(i32, @intCast(uy)) + dy_tab[dir];
            if (nx < 0 or nx >= @as(i32, GRID_W) or ny < 0 or ny >= @as(i32, GRID_W)) continue;
            const nxu: u32 = @intCast(nx);
            const nyu: u32 = @intCast(ny);
            const v: usize = @intCast((nyu << 7) | nxu);
            const c = g_grid[v];
            if (c == 0) continue;
            const ng = gu + c;
            if (ng < g_score[v]) {
                g_score[v] = ng;
                const nf: u64 = ng + manhattan(nxu, nyu, gx, gy);
                var p = heap.items.len;
                heap.append(common.allocator, (nf << 16) | @as(u64, v)) catch unreachable;
                while (p > 0) {
                    const par = (p - 1) >> 1;
                    if (heap.items[par] <= heap.items[p]) break;
                    const tmp = heap.items[par];
                    heap.items[par] = heap.items[p];
                    heap.items[p] = tmp;
                    p = par;
                }
            }
        }
    }
    return 0;
}

fn benchAstarIdiomatic() u64 {
    const edge: u32 = @intCast(common.blackBoxU64(127));
    const center = (edge >> 1) + 1;
    const d0 = astarQueryIdiomatic(0, 0, edge, edge);
    const d1 = astarQueryIdiomatic(edge, 0, 0, edge);
    const d2 = astarQueryIdiomatic(0, 0, center, center);
    const d3 = astarQueryIdiomatic(edge, edge, center, center);
    return (d0 *% 1_000_003) ^ (d1 *% 1009) ^ (d2 *% 31) ^ d3;
}

inline fn astarPush4(heap: [*]u64, hlen: *usize, key: u64) void {
    var p = hlen.*;
    hlen.* = p + 1;
    while (p > 0) {
        const par = (p - 1) >> 2;
        const pv = heap[par];
        if (pv <= key) break;
        heap[p] = pv;
        p = par;
    }
    heap[p] = key;
}

fn astarQueryOptimized(sx: u32, sy: u32, gx: u32, gy: u32) u64 {
    const g_score: [*]u32 = &g_astar_g;
    const heap: [*]u64 = &g_astar_heap;
    @memset(&g_astar_g, ASTAR_INF);

    const start: usize = @intCast((sy << 7) | sx);
    const goal: usize = @intCast((gy << 7) | gx);
    g_score[start] = 0;
    var hlen: usize = 1;
    heap[0] = (@as(u64, manhattan(sx, sy, gx, gy)) << 16) | @as(u64, start);

    while (hlen > 0) {
        const top = heap[0];
        hlen -= 1;
        const last = heap[hlen];
        if (hlen > 0) {
            var pos: usize = 0;
            while (true) {
                const c = (pos << 2) + 1;
                if (c >= hlen) break;
                var best = c;
                var best_v = heap[c];
                const end = @min(c + 4, hlen);
                var j = c + 1;
                while (j < end) : (j += 1) {
                    const hv = heap[j];
                    if (hv < best_v) {
                        best_v = hv;
                        best = j;
                    }
                }
                if (last <= best_v) break;
                heap[pos] = best_v;
                pos = best;
            }
            heap[pos] = last;
        }
        const u: usize = @intCast(top & 65535);
        const f: u32 = @intCast(top >> 16);
        const gu = g_score[u];
        const ux: u32 = @intCast(u & 127);
        const uy: u32 = @intCast(u >> 7);
        if (f > gu + manhattan(ux, uy, gx, gy)) continue;
        if (u == goal) return @as(u64, gu);

        if (ux > 0) {
            const v = u - 1;
            const c = g_grid[v];
            if (c != 0) {
                const ng = gu + c;
                if (ng < g_score[v]) {
                    g_score[v] = ng;
                    const nf: u64 = ng + manhattan(ux - 1, uy, gx, gy);
                    astarPush4(heap, &hlen, (nf << 16) | @as(u64, v));
                }
            }
        }
        if (ux < 127) {
            const v = u + 1;
            const c = g_grid[v];
            if (c != 0) {
                const ng = gu + c;
                if (ng < g_score[v]) {
                    g_score[v] = ng;
                    const nf: u64 = ng + manhattan(ux + 1, uy, gx, gy);
                    astarPush4(heap, &hlen, (nf << 16) | @as(u64, v));
                }
            }
        }
        if (uy > 0) {
            const v = u - 128;
            const c = g_grid[v];
            if (c != 0) {
                const ng = gu + c;
                if (ng < g_score[v]) {
                    g_score[v] = ng;
                    const nf: u64 = ng + manhattan(ux, uy - 1, gx, gy);
                    astarPush4(heap, &hlen, (nf << 16) | @as(u64, v));
                }
            }
        }
        if (uy < 127) {
            const v = u + 128;
            const c = g_grid[v];
            if (c != 0) {
                const ng = gu + c;
                if (ng < g_score[v]) {
                    g_score[v] = ng;
                    const nf: u64 = ng + manhattan(ux, uy + 1, gx, gy);
                    astarPush4(heap, &hlen, (nf << 16) | @as(u64, v));
                }
            }
        }
    }
    return 0;
}

fn benchAstarOptimized() u64 {
    const edge: u32 = @intCast(common.blackBoxU64(127));
    const center = (edge >> 1) + 1;
    const d0 = astarQueryOptimized(0, 0, edge, edge);
    const d1 = astarQueryOptimized(edge, 0, 0, edge);
    const d2 = astarQueryOptimized(0, 0, center, center);
    const d3 = astarQueryOptimized(edge, edge, center, center);
    return (d0 *% 1_000_003) ^ (d1 *% 1009) ^ (d2 *% 31) ^ d3;
}

pub fn main() void {
    knapsackInit();
    editDistInit();
    gridInit();

    common.run("knapsack_dp", "idiomatic", benchKnapsackIdiomatic, 15_000_000, 15);
    common.run("knapsack_dp", "optimized", benchKnapsackOptimized, 15_000_000, 15);
    common.run("edit_distance", "idiomatic", benchEditDistanceIdiomatic, 15_000_000, 15);
    common.run("edit_distance", "optimized", benchEditDistanceOptimized, 15_000_000, 15);
    common.run("nqueens_bt", "idiomatic", benchNqueensIdiomatic, 15_000_000, 15);
    common.run("nqueens_bt", "optimized", benchNqueensOptimized, 15_000_000, 15);
    common.run("astar_grid", "idiomatic", benchAstarIdiomatic, 15_000_000, 15);
    common.run("astar_grid", "optimized", benchAstarOptimized, 15_000_000, 15);
}

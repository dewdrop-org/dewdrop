const std = @import("std");
const common = @import("bench_common.zig");

const DIJK_V: usize = 8000;
const DIJK_DEG: usize = 6;
const DIJK_E: usize = DIJK_V * DIJK_DEG;
const DIJK_INF: u64 = 0x3FFF_FFFF_FFFF_FFFF;

const MST_V: usize = 10000;
const MST_E: usize = 60000;

const SCC_V: usize = 16000;
const SCC_DEG: usize = 3;
const SCC_E: usize = SCC_V * SCC_DEG;

var g_dijk_to: [DIJK_E]u32 = undefined;
var g_dijk_wt: [DIJK_E]u32 = undefined;
var g_dijk_dist: [DIJK_V]u64 = undefined;
var g_dijk_heap: [DIJK_E + 64]u64 = undefined;

var g_mst_edges: [MST_E]u64 = undefined;
var g_mst_work: [MST_E]u64 = undefined;
var g_mst_tmp: [MST_E]u64 = undefined;

var g_scc_to: [SCC_E]u32 = undefined;

const HeapNode = struct {
    dist: u64,
    node: u32,
};

fn dijkInit() void {
    var st: u64 = 1311768467463790320;
    for (0..DIJK_V) |u| {
        const base = u * DIJK_DEG;
        g_dijk_to[base] = @intCast((u + 1) % DIJK_V);
        g_dijk_wt[base] = @intCast((common.splitmix64Next(&st) % 500) + 1);
        for (1..DIJK_DEG) |k| {
            const r = common.splitmix64Next(&st);
            g_dijk_to[base + k] = @intCast(r % DIJK_V);
            g_dijk_wt[base + k] = @intCast(((r >> 20) % 1000) + 1);
        }
    }
}

fn benchDijkstraIdiomatic() u64 {
    const V = common.blackBoxUsize(DIJK_V);
    const dist = common.allocator.alloc(u64, V) catch unreachable;
    defer common.allocator.free(dist);
    const heap = common.allocator.alloc(HeapNode, DIJK_E + 64) catch unreachable;
    defer common.allocator.free(heap);
    @memset(dist, DIJK_INF);
    dist[0] = 0;
    var hlen: usize = 1;
    heap[0] = .{ .dist = 0, .node = 0 };

    while (hlen > 0) {
        const top = heap[0];
        hlen -= 1;
        if (hlen > 0) {
            const last = heap[hlen];
            var pos: usize = 0;
            while (true) {
                const l = (pos << 1) + 1;
                if (l >= hlen) break;
                const r = l + 1;
                const sm = if (r < hlen and heap[r].dist < heap[l].dist) r else l;
                if (last.dist <= heap[sm].dist) break;
                heap[pos] = heap[sm];
                pos = sm;
            }
            heap[pos] = last;
        }
        if (top.dist > dist[top.node]) continue;
        const base = @as(usize, top.node) * DIJK_DEG;
        for (0..DIJK_DEG) |k| {
            const v: usize = g_dijk_to[base + k];
            const nd = top.dist + g_dijk_wt[base + k];
            if (nd < dist[v]) {
                dist[v] = nd;
                var p = hlen;
                hlen += 1;
                while (p > 0) {
                    const par = (p - 1) >> 1;
                    if (heap[par].dist <= nd) break;
                    heap[p] = heap[par];
                    p = par;
                }
                heap[p] = .{ .dist = nd, .node = @intCast(v) };
            }
        }
    }
    var sum: u64 = 0;
    var reach: u64 = 0;
    for (dist) |d| {
        if (d < DIJK_INF) {
            sum += d;
            reach += 1;
        }
    }
    return sum + reach * 1_000_000_007;
}

fn benchDijkstraOptimized() u64 {
    const V = common.blackBoxUsize(DIJK_V);
    const dist = g_dijk_dist[0..V];
    @memset(dist, DIJK_INF);
    dist[0] = 0;
    var hlen: usize = 1;
    g_dijk_heap[0] = 0;

    while (hlen > 0) {
        const top = g_dijk_heap[0];
        hlen -= 1;
        const last = g_dijk_heap[hlen];
        if (hlen > 0) {
            var pos: usize = 0;
            while (true) {
                const c = (pos << 2) + 1;
                if (c >= hlen) break;
                var best = c;
                var best_v = g_dijk_heap[c];
                const end = @min(c + 4, hlen);
                var j = c + 1;
                while (j < end) : (j += 1) {
                    const v = g_dijk_heap[j];
                    if (v < best_v) {
                        best_v = v;
                        best = j;
                    }
                }
                if (last <= best_v) break;
                g_dijk_heap[pos] = best_v;
                pos = best;
            }
            g_dijk_heap[pos] = last;
        }
        const u: usize = @intCast(top & 65535);
        const d = top >> 16;
        if (d > dist[u]) continue;
        const base = u * DIJK_DEG;
        for (0..DIJK_DEG) |k| {
            const v: usize = g_dijk_to[base + k];
            const nd = d + g_dijk_wt[base + k];
            if (nd < dist[v]) {
                dist[v] = nd;
                const key = (nd << 16) | @as(u64, v);
                var p = hlen;
                hlen += 1;
                while (p > 0) {
                    const par = (p - 1) >> 2;
                    const pv = g_dijk_heap[par];
                    if (pv <= key) break;
                    g_dijk_heap[p] = pv;
                    p = par;
                }
                g_dijk_heap[p] = key;
            }
        }
    }
    var sum: u64 = 0;
    var reach: u64 = 0;
    for (dist) |d| {
        if (d < DIJK_INF) {
            sum += d;
            reach += 1;
        }
    }
    return sum + reach * 1_000_000_007;
}

fn mstInit() void {
    var st: u64 = 9876543210987654321;
    for (0..MST_E) |i| {
        const r = common.splitmix64Next(&st);
        const u: u64 = if (i < MST_V - 1) @intCast(i) else (r % MST_V);
        const v: u64 = if (i < MST_V - 1) @intCast(i + 1) else ((r >> 16) % MST_V);
        const w: u64 = ((r >> 32) % 65535) + 1;
        g_mst_edges[i] = (w << 32) | (u << 16) | v;
    }
}

inline fn dsuFind(par: []u32, start: usize) usize {
    var x = start;
    while (par[x] != x) {
        const p = par[x];
        par[x] = par[p];
        x = par[x];
    }
    return x;
}

fn benchKruskalIdiomatic() u64 {
    const E = common.blackBoxUsize(MST_E);
    @memcpy(g_mst_work[0..E], g_mst_edges[0..E]);
    std.sort.pdq(u64, g_mst_work[0..E], {}, std.sort.asc(u64));
    var par: [MST_V]u32 = undefined;
    var sz: [MST_V]u32 = @splat(1);
    for (0..MST_V) |i| par[i] = @intCast(i);
    var total_w: u64 = 0;
    var added: u64 = 0;
    for (g_mst_work[0..E]) |e| {
        const u: usize = @intCast((e >> 16) & 65535);
        const v: usize = @intCast(e & 65535);
        var ru = dsuFind(&par, u);
        var rv = dsuFind(&par, v);
        if (ru != rv) {
            if (sz[ru] < sz[rv]) {
                const t = ru;
                ru = rv;
                rv = t;
            }
            par[rv] = @intCast(ru);
            sz[ru] += sz[rv];
            total_w += e >> 32;
            added += 1;
            if (added == MST_V - 1) break;
        }
    }
    return total_w * 1_000_003 + added;
}

fn benchKruskalOptimized() u64 {
    const E = common.blackBoxUsize(MST_E);
    var c0: [256]u32 = @splat(0);
    var c1: [256]u32 = @splat(0);
    for (g_mst_edges[0..E]) |e| {
        c0[@intCast((e >> 32) & 255)] += 1;
        c1[@intCast((e >> 40) & 255)] += 1;
    }
    var s0: u32 = 0;
    var s1: u32 = 0;
    for (0..256) |b| {
        const t0 = c0[b];
        c0[b] = s0;
        s0 += t0;
        const t1 = c1[b];
        c1[b] = s1;
        s1 += t1;
    }
    for (g_mst_edges[0..E]) |e| {
        const b: usize = @intCast((e >> 32) & 255);
        const pos = c0[b];
        c0[b] = pos + 1;
        g_mst_tmp[pos] = e;
    }
    for (g_mst_tmp[0..E]) |e| {
        const b: usize = @intCast((e >> 40) & 255);
        const pos = c1[b];
        c1[b] = pos + 1;
        g_mst_work[pos] = e;
    }
    var par: [MST_V]u32 = undefined;
    var sz: [MST_V]u32 = @splat(1);
    for (0..MST_V) |i| par[i] = @intCast(i);
    var total_w: u64 = 0;
    var added: u64 = 0;
    for (g_mst_work[0..E]) |e| {
        var u: usize = @intCast((e >> 16) & 65535);
        var v: usize = @intCast(e & 65535);
        while (par[u] != u) {
            par[u] = par[par[u]];
            u = par[u];
        }
        while (par[v] != v) {
            par[v] = par[par[v]];
            v = par[v];
        }
        if (u != v) {
            if (sz[u] < sz[v]) {
                const t = u;
                u = v;
                v = t;
            }
            par[v] = @intCast(u);
            sz[u] += sz[v];
            total_w += e >> 32;
            added += 1;
            if (added == MST_V - 1) break;
        }
    }
    return total_w * 1_000_003 + added;
}

fn sccInit() void {
    var st: u64 = 246813579246813579;
    for (0..SCC_V) |u| {
        const base = u * SCC_DEG;
        for (0..SCC_DEG) |k| {
            const r = common.splitmix64Next(&st);
            if ((r & 3) == 0) {
                g_scc_to[base + k] = @intCast(r % SCC_V);
            } else {
                const cluster = (u >> 4) << 4;
                g_scc_to[base + k] = @intCast((cluster + @as(usize, @intCast(r & 15))) % SCC_V);
            }
        }
    }
}

fn benchSccBfsIdiomatic() u64 {
    const V = common.blackBoxUsize(SCC_V);
    const disc = common.allocator.alloc(u32, V) catch unreachable;
    defer common.allocator.free(disc);
    const low = common.allocator.alloc(u32, V) catch unreachable;
    defer common.allocator.free(low);
    const onst = common.allocator.alloc(u8, V) catch unreachable;
    defer common.allocator.free(onst);
    const st = common.allocator.alloc(u32, V) catch unreachable;
    defer common.allocator.free(st);
    const dfs_u = common.allocator.alloc(u32, V) catch unreachable;
    defer common.allocator.free(dfs_u);
    const dfs_k = common.allocator.alloc(u8, V) catch unreachable;
    defer common.allocator.free(dfs_k);
    @memset(disc, 0);
    @memset(low, 0);
    @memset(onst, 0);

    var timer: u32 = 0;
    var st_top: usize = 0;
    var num_scc: u64 = 0;
    var max_scc: u64 = 0;

    for (0..V) |start| {
        if (disc[start] != 0) continue;
        timer += 1;
        disc[start] = timer;
        low[start] = timer;
        st[st_top] = @intCast(start);
        st_top += 1;
        onst[start] = 1;
        dfs_u[0] = @intCast(start);
        dfs_k[0] = 0;
        var sp: usize = 1;

        while (sp > 0) {
            const u: usize = dfs_u[sp - 1];
            const k: usize = dfs_k[sp - 1];
            if (k < SCC_DEG) {
                dfs_k[sp - 1] = @intCast(k + 1);
                const v: usize = g_scc_to[u * SCC_DEG + k];
                if (disc[v] == 0) {
                    timer += 1;
                    disc[v] = timer;
                    low[v] = timer;
                    st[st_top] = @intCast(v);
                    st_top += 1;
                    onst[v] = 1;
                    dfs_u[sp] = @intCast(v);
                    dfs_k[sp] = 0;
                    sp += 1;
                } else if (onst[v] != 0 and disc[v] < low[u]) {
                    low[u] = disc[v];
                }
            } else {
                sp -= 1;
                if (sp > 0) {
                    const p: usize = dfs_u[sp - 1];
                    if (low[u] < low[p]) low[p] = low[u];
                }
                if (low[u] == disc[u]) {
                    var sz: u64 = 0;
                    while (true) {
                        st_top -= 1;
                        const w: usize = st[st_top];
                        onst[w] = 0;
                        sz += 1;
                        if (w == u) break;
                    }
                    num_scc += 1;
                    if (sz > max_scc) max_scc = sz;
                }
            }
        }
    }

    const q = common.allocator.alloc(u32, V) catch unreachable;
    defer common.allocator.free(q);
    const bdist = common.allocator.alloc(i32, V) catch unreachable;
    defer common.allocator.free(bdist);
    @memset(bdist, -1);
    var qh: usize = 0;
    var qt: usize = 1;
    bdist[0] = 0;
    q[0] = 0;
    var bfs_sum: u64 = 0;
    while (qh < qt) {
        const u: usize = q[qh];
        qh += 1;
        const du = bdist[u];
        bfs_sum += @intCast(du);
        const base = u * SCC_DEG;
        for (0..SCC_DEG) |k| {
            const v: usize = g_scc_to[base + k];
            if (bdist[v] < 0) {
                bdist[v] = du + 1;
                q[qt] = @intCast(v);
                qt += 1;
            }
        }
    }
    return num_scc * 1_000_003 + max_scc * 1009 + bfs_sum;
}

fn benchSccBfsOptimized() u64 {
    const V = common.blackBoxUsize(SCC_V);
    var disc: [SCC_V]u32 = @splat(0);
    var st: [SCC_V]u32 = undefined;
    var dfs: [SCC_V]u32 = undefined;
    var timer: u32 = 0;
    var num_scc: u64 = 0;
    var max_scc: u64 = 0;

    for (0..V) |start| {
        if (disc[start] != 0) continue;
        timer += 1;
        disc[start] = timer;
        st[0] = @intCast(start);
        var st_top: usize = 1;
        var depth: usize = 0;
        var u = start;
        var k: usize = 0;
        var low = timer;

        while (true) {
            if (k < SCC_DEG) {
                const v: usize = g_scc_to[u * SCC_DEG + k];
                k += 1;
                const dv = disc[v];
                if (dv == 0) {
                    dfs[depth] = @as(u32, @intCast(u)) | (@as(u32, @intCast(k)) << 14) | (low << 16);
                    depth += 1;
                    u = v;
                    k = 0;
                    timer += 1;
                    low = timer;
                    disc[v] = timer;
                    st[st_top] = @intCast(v);
                    st_top += 1;
                    continue;
                }
                if (dv < low) low = dv;
                continue;
            }
            if (low == disc[u]) {
                var sz: u64 = 0;
                while (true) {
                    st_top -= 1;
                    const w: usize = st[st_top];
                    disc[w] = 65535;
                    sz += 1;
                    if (w == u) break;
                }
                num_scc += 1;
                if (sz > max_scc) max_scc = sz;
            }
            if (depth == 0) break;
            depth -= 1;
            const frame = dfs[depth];
            u = frame & 16383;
            k = (frame >> 14) & 3;
            const parent_low = frame >> 16;
            if (parent_low < low) low = parent_low;
        }
    }

    var vis_bits: [SCC_V / 64 + 1]u64 = @splat(0);
    vis_bits[0] = 1;
    st[0] = 0;
    var qh: usize = 0;
    var qt: usize = 1;
    var bfs_sum: u64 = 0;
    var depth: u64 = 0;
    while (qh < qt) {
        const level_end = qt;
        bfs_sum += depth * @as(u64, level_end - qh);
        while (qh < level_end) {
            const base = @as(usize, st[qh]) * SCC_DEG;
            qh += 1;
            for (0..SCC_DEG) |k| {
                const v: usize = g_scc_to[base + k];
                const mask = @as(u64, 1) << @intCast(v & 63);
                if ((vis_bits[v >> 6] & mask) == 0) {
                    vis_bits[v >> 6] |= mask;
                    st[qt] = @intCast(v);
                    qt += 1;
                }
            }
        }
        depth += 1;
    }
    return num_scc * 1_000_003 + max_scc * 1009 + bfs_sum;
}

pub fn main() void {
    dijkInit();
    mstInit();
    sccInit();
    common.run("dijkstra", "idiomatic", benchDijkstraIdiomatic, 15_000_000, 15);
    common.run("dijkstra", "optimized", benchDijkstraOptimized, 15_000_000, 15);
    common.run("kruskal_mst", "idiomatic", benchKruskalIdiomatic, 15_000_000, 15);
    common.run("kruskal_mst", "optimized", benchKruskalOptimized, 15_000_000, 15);
    common.run("graph_scc_bfs", "idiomatic", benchSccBfsIdiomatic, 15_000_000, 15);
    common.run("graph_scc_bfs", "optimized", benchSccBfsOptimized, 15_000_000, 15);
}

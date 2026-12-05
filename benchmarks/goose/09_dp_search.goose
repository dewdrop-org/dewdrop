import std;
import os;
import bench_common;

let KS_N = 160;
let KS_W = 4096;

let ED_PAIRS = 64;
let ED_LEN = 64;
let ED_TOTAL = 4096;

let NQ_N = 12;

let GRID_W = 128;
let GRID_N = 16384;
let ASTAR_INF: u32 = 1073741823;

// ============================================================================
// 1. 0/1 Knapsack DP (N = 160 items, capacity W = 4096)
// ============================================================================
fn knapsack_init(wt: u32[>..]&, val: u32[>..]&) {
    wt.resize(KS_N, 0);
    val.resize(KS_N, 0);
    var st: u64 = 1311768467463790320;
    for i in KS_N {
        let r = splitmix64_next(st);
        wt[i] = ((r % 120) + 1) as! u32;
        val[i] = (((r >> 16) % 500) + 1) as! u32;
    }
}

fn bench_knapsack_idiomatic(wt: const u32[:], val: const u32[:]) -> u64 {
    let W = bench_black_box(KS_W) as i64;
    var dp: u32[>..] = [];
    dp.resize(W + 1, 0);
    for i in KS_N {
        let wi = wt[i] as i64;
        let vi = val[i];
        var w = W;
        while w >= wi {
            let cand = dp[w - wi] + vi;
            if cand > dp[w] { dp[w] = cand; }
            w -= 1;
        }
    }
    return (dp[W] as u64) * 1000003 + (dp[W / 2] as u64) * 31 + dp[W / 4];
}

checkfree simd fn knapsack_kernel_opt(wt: const u32[:], val: const u32[:], dp: u32[:], W: i64) -> u64 {
    if W <= 0 || W >= dp.len || wt.len < KS_N || val.len < KS_N { return 0; }
    dp[0] = 0;
    var cur_max: i64 = 0;
    for i in KS_N {
        let wi = wt[i] as i64;
        let vi = val[i];
        if wi <= 0 || wi > W { continue; }
        if cur_max >= 0 && cur_max < W {
            var next_max = cur_max + wi;
            if next_max > W { next_max = W; }
            let fill_v = dp[cur_max];
            var u = cur_max + 1;
            while u >= 0 && u <= next_max {
                dp[u] = fill_v;
                u += 1;
            }
            cur_max = next_max;
        }
        var prev = cur_max - wi;
        var w = cur_max;
        if wi >= 8 {
            while prev >= 7 && prev <= W && w >= 7 && w <= W {
                let p0 = prev - 7;
                let b0 = w - 7;
                let c0 = dp[p0] + vi; let d0 = dp[b0]; dp[b0] = if c0 > d0 { c0 } else { d0 };
                let c1 = dp[p0 + 1] + vi; let d1 = dp[b0 + 1]; dp[b0 + 1] = if c1 > d1 { c1 } else { d1 };
                let c2 = dp[p0 + 2] + vi; let d2 = dp[b0 + 2]; dp[b0 + 2] = if c2 > d2 { c2 } else { d2 };
                let c3 = dp[p0 + 3] + vi; let d3 = dp[b0 + 3]; dp[b0 + 3] = if c3 > d3 { c3 } else { d3 };
                let c4 = dp[p0 + 4] + vi; let d4 = dp[b0 + 4]; dp[b0 + 4] = if c4 > d4 { c4 } else { d4 };
                let c5 = dp[p0 + 5] + vi; let d5 = dp[b0 + 5]; dp[b0 + 5] = if c5 > d5 { c5 } else { d5 };
                let c6 = dp[p0 + 6] + vi; let d6 = dp[b0 + 6]; dp[b0 + 6] = if c6 > d6 { c6 } else { d6 };
                let c7 = dp[p0 + 7] + vi; let d7 = dp[b0 + 7]; dp[b0 + 7] = if c7 > d7 { c7 } else { d7 };
                prev -= 8;
                w -= 8;
            }
        }
        while prev >= 0 && prev <= W && w >= 0 && w <= W {
            let cand = dp[prev] + vi;
            if cand > dp[w] { dp[w] = cand; }
            prev -= 1;
            w -= 1;
        }
    }
    if cur_max >= 0 && cur_max < W {
        let fill_v = dp[cur_max];
        var u = cur_max + 1;
        while u >= 0 && u <= W {
            dp[u] = fill_v;
            u += 1;
        }
    }
    return (dp[W] as u64) * 1000003 + (dp[W / 2] as u64) * 31 + dp[W / 4];
}

fn bench_knapsack_optimized(wt: const u32[:], val: const u32[:], dp: u32[:]) -> u64 {
    let W = bench_black_box(KS_W) as i64;
    return knapsack_kernel_opt(wt, val, dp, W);
}

// ============================================================================
// 2. Edit Distance (64 pairs of 64-byte strings over 'a'..'h')
// ============================================================================
fn edit_dist_init(a: u8[>..]&, b: u8[>..]&) {
    a.resize(ED_TOTAL, 0);
    b.resize(ED_TOTAL, 0);
    var st: u64 = 9876543210987654321;
    for p in ED_PAIRS {
        let base = p * ED_LEN;
        for j in ED_LEN {
            a[base + j] = (97 + (splitmix64_next(st) & 7)) as! u8;
        }
        for j in ED_LEN {
            b[base + j] = (97 + (splitmix64_next(st) & 7)) as! u8;
        }
    }
}

fn bench_edit_distance_idiomatic(a: const u8[:], b: const u8[:]) -> u64 {
    let pairs = bench_black_box(ED_PAIRS) as i64;
    var prev: u32[65] = [0; 65];
    var curr: u32[65] = [0; 65];
    var total: u64 = 0;
    for p in pairs {
        let base = p * ED_LEN;
        for j in 65 { prev[j] = j as! u32; }
        for i in ED_LEN {
            let ca = a[base + i];
            curr[0] = (i + 1) as! u32;
            for j in ED_LEN {
                let cost: u32 = if ca == b[base + j] { 0 } else { 1 };
                var m = prev[j + 1] + 1;
                let ins = curr[j] + 1;
                if ins < m { m = ins; }
                let sub = prev[j] + cost;
                if sub < m { m = sub; }
                curr[j + 1] = m;
            }
            for j in 65 { prev[j] = curr[j]; }
        }
        total += prev[ED_LEN] * ((p + 1) as! u64);
    }
    return total;
}

checkfree fn edit_distance_kernel_opt(a: const u8[:], b: const u8[:], pairs: i64) -> u64 {
    if pairs < 0 || pairs > 64 || a.len < 4096 || b.len < 4096 { return 0; }
    var total: u64 = 0;
    let high_bit: u64 = (1 as u64) << 63;
    let all_ones: u64 = 18446744073709551615;
    for p in pairs {
        let base = p * 64;
        var peq: u64[8] = [0; 8];
        for i in 64 {
            let idx = ((a[base + i] - 97) & 7) as i64;
            peq[idx] |= (1 as u64) << (i as! u64);
        }
        var pv: u64 = all_ones;
        var mv: u64 = 0;
        var score: u64 = 64;
        for j in 64 {
            let eq = peq[((b[base + j] - 97) & 7) as i64];
            let xv = eq | mv;
            let xh = (((eq & pv) + pv) ^ pv) | eq;
            var ph = mv | ((xh | pv) ^ all_ones);
            var mh = pv & xh;
            if (ph & high_bit) != 0 { score += 1; }
            else if (mh & high_bit) != 0 { score -= 1; }
            ph = (ph << 1) | 1;
            mh = mh << 1;
            pv = mh | ((xv | ph) ^ all_ones);
            mv = ph & xv;
        }
        total += score * ((p + 1) as! u64);
    }
    return total;
}

fn bench_edit_distance_optimized(a: const u8[:], b: const u8[:]) -> u64 {
    let pairs = bench_black_box(ED_PAIRS) as i64;
    return edit_distance_kernel_opt(a, b, pairs);
}

// ============================================================================
// 3. N-Queens Backtracking (N = 12, exact count = 14200)
// ============================================================================
recursive fn nq_idiom_rec(row: i64, n: i64, col: u8[:], d1: u8[:], d2: u8[:]) -> u64 {
    if row == n { return 1; }
    var count: u64 = 0;
    for c in n {
        let i1 = row + c;
        let i2 = row + n - c;
        if col[c] == 0 && d1[i1] == 0 && d2[i2] == 0 {
            col[c] = 1; d1[i1] = 1; d2[i2] = 1;
            count += nq_idiom_rec(row + 1, n, col, d1, d2);
            col[c] = 0; d1[i1] = 0; d2[i2] = 0;
        }
    }
    return count;
}

fn bench_nqueens_idiomatic() -> u64 {
    let n = bench_black_box(NQ_N) as i64;
    var col: u8[16] = [0; 16];
    var d1: u8[32] = [0; 32];
    var d2: u8[32] = [0; 32];
    return nq_idiom_rec(0, n, col, d1, d2);
}

checkfree inline fn nq_leaf3(all: u32, cols: u32, d1: u32, d2: u32, avail0: u32) -> u64 {
    var avail = avail0;
    var count: u64 = 0;
    while avail != 0 {
        let b0 = avail & (0 - avail);
        avail ^= b0;
        let c1 = cols | b0;
        let d11 = (d1 | b0) << 1;
        let d21 = (d2 | b0) >> 1;
        var a1 = all & ~(c1 | d11 | d21);
        while a1 != 0 {
            let b1 = a1 & (0 - a1);
            a1 ^= b1;
            let last_avail = all & ~((c1 | b1) | ((d11 | b1) << 1) | ((d21 | b1) >> 1));
            count += ((0 - last_avail) >> 31) as u64;
        }
    }
    return count;
}

checkfree recursive fn nq_opt_rec(all: u32, cols: u32, d1: u32, d2: u32, rem: u32) -> u64 {
    var avail = all & ~(cols | d1 | d2);
    if rem == 3 { return nq_leaf3(all, cols, d1, d2, avail); }
    var count: u64 = 0;
    while avail != 0 {
        let bit = avail & (0 - avail);
        avail ^= bit;
        count += nq_opt_rec(all, cols | bit, (d1 | bit) << 1, (d2 | bit) >> 1, rem - 1);
    }
    return count;
}

fn bench_nqueens_optimized() -> u64 {
    let n = bench_black_box(NQ_N) as! u32;
    if n <= 1 { return 1; }
    if n <= 3 { return 0; }
    let all = ((1 as u32) << n) - 1;
    let half = n >> 1;
    var total: u64 = 0;
    var c: u32 = 0;
    while c < half {
        let bit = (1 as u32) << c;
        total += nq_opt_rec(all, bit, bit << 1, bit >> 1, n - 1);
        c += 1;
    }
    total <<= 1;
    if (n & 1) != 0 {
        let bit = (1 as u32) << half;
        total += nq_opt_rec(all, bit, bit << 1, bit >> 1, n - 1);
    }
    return total;
}

// ============================================================================
// 4. A* Pathfinding on 128x128 Weighted Grid (4 deterministic queries)
// ============================================================================
fn grid_init(grid: u8[>..]&) {
    grid.resize(GRID_N, 0);
    var st: u64 = 246813579246813579;
    for y in GRID_W {
        for x in GRID_W {
            let r = splitmix64_next(st);
            let cost = ((r % 9) + 1) as! u8;
            let corridor = x == 0 || x == 127 || y == 0 || y == 127 || x == 64 || y == 64;
            let wall = !corridor && (((r >> 16) % 5) == 0);
            grid[(y << 7) | x] = if wall { 0 } else { cost };
        }
    }
}

checkfree inline fn manhattan(x: i64, y: i64, gx: i64, gy: i64) -> u32 {
    let dx = if x >= gx { x - gx } else { gx - x };
    let dy = if y >= gy { y - gy } else { gy - y };
    return (dx + dy) as! u32;
}

fn astar_query_idiomatic(grid: const u8[:], sx: i64, sy: i64, gx: i64, gy: i64) -> u64 {
    var g_score: u32[>..] = [];
    g_score.resize(GRID_N, ASTAR_INF);
    var heap: u64[>..] = [];
    let start = (sy << 7) | sx;
    let goal = (gy << 7) | gx;
    g_score[start] = 0;
    let h0 = manhattan(sx, sy, gx, gy) as u64;
    heap.push((h0 << 16) | (start as! u64));
    var hlen = 1;

    let dx_tab: i64[4] = [1, -1, 0, 0];
    let dy_tab: i64[4] = [0, 0, 1, -1];

    while hlen > 0 {
        let top = heap[0];
        hlen -= 1;
        let last = heap[hlen];
        if hlen > 0 {
            heap[0] = last;
            var pos = 0;
            loop {
                let l = (pos << 1) + 1;
                let r = l + 1;
                var sm = pos;
                if l < hlen && heap[l] < heap[sm] { sm = l; }
                if r < hlen && heap[r] < heap[sm] { sm = r; }
                if sm == pos { break; }
                let tmp = heap[pos]; heap[pos] = heap[sm]; heap[sm] = tmp;
                pos = sm;
            }
        }
        let u = (top & 65535) as i64;
        let f = (top >> 16) as! u32;
        let gu = g_score[u];
        let ux = u & 127;
        let uy = u >> 7;
        if f > gu + manhattan(ux, uy, gx, gy) { continue; }
        if u == goal { return gu; }
        for dir in 4 {
            let nx = ux + dx_tab[dir];
            let ny = uy + dy_tab[dir];
            if nx < 0 || nx >= GRID_W || ny < 0 || ny >= GRID_W { continue; }
            let v = (ny << 7) | nx;
            let c = grid[v];
            if c == 0 { continue; }
            let ng = gu + c;
            if ng < g_score[v] {
                g_score[v] = ng;
                let nf = (ng + manhattan(nx, ny, gx, gy)) as u64;
                let key = (nf << 16) | (v as! u64);
                var p = hlen;
                if hlen < heap.len { heap[hlen] = key; }
                else { heap.push(key); }
                hlen += 1;
                while p > 0 {
                    let par = (p - 1) >> 1;
                    if heap[par] <= heap[p] { break; }
                    let tmp = heap[par]; heap[par] = heap[p]; heap[p] = tmp;
                    p = par;
                }
            }
        }
    }
    return 0;
}

fn bench_astar_idiomatic(grid: const u8[:]) -> u64 {
    let edge = bench_black_box(127) as i64;
    let center = (edge >> 1) + 1;
    let d0 = astar_query_idiomatic(grid, 0, 0, edge, edge);
    let d1 = astar_query_idiomatic(grid, edge, 0, 0, edge);
    let d2 = astar_query_idiomatic(grid, 0, 0, center, center);
    let d3 = astar_query_idiomatic(grid, edge, edge, center, center);
    return (d0 * 1000003) ^ (d1 * 1009) ^ (d2 * 31) ^ d3;
}

checkfree inline fn astar_push4(heap: u64[:], hlen: i64&, key: u64) {
    if heap.len < 65536 { return; }
    var p = hlen & 65535;
    hlen += 1;
    while p > 0 {
        let par = ((p - 1) >> 2) & 65535;
        let pv = heap[par];
        if pv <= key { break; }
        heap[p] = pv;
        p = par;
    }
    heap[p] = key;
}

checkfree fn astar_query_optimized(grid: const u8[:], g_score: u32[:], heap: u64[:], sx: i64, sy: i64, gx: i64, gy: i64) -> u64 {
    if grid.len < 16384 || g_score.len < 16384 || heap.len < 65536 { return 0; }
    for i in 16384 { g_score[i] = ASTAR_INF; }
    let start = ((sy & 127) << 7) | (sx & 127);
    let goal = ((gy & 127) << 7) | (gx & 127);
    if start < 0 || start >= 16384 { return 0; }
    g_score[start] = 0;
    var hlen = 1;
    heap[0] = ((manhattan(sx, sy, gx, gy) as u64) << 16) | (start as! u64);

    while hlen > 0 {
        let top = heap[0];
        hlen -= 1;
        let last = heap[hlen & 65535];
        if hlen > 0 {
            var pos = 0;
            loop {
                let c = (pos << 2) + 1;
                if c >= hlen { break; }
                var best = c;
                var best_v = heap[c & 65535];
                var end = c + 4;
                if end > hlen { end = hlen; }
                var j = c + 1;
                while j < end {
                    let v = heap[j & 65535];
                    if v < best_v { best_v = v; best = j; }
                    j += 1;
                }
                if last <= best_v { break; }
                heap[pos & 65535] = best_v;
                pos = best;
            }
            heap[pos & 65535] = last;
        }
        let u = (top & 16383) as i64;
        let f = (top >> 16) as! u32;
        let gu = g_score[u];
        let ux = u & 127;
        let uy = u >> 7;
        if f > gu + manhattan(ux, uy, gx, gy) { continue; }
        if u == goal { return gu as u64; }

        if ux > 0 {
            let v = (u - 1) & 16383;
            let c = grid[v];
            if c != 0 {
                let ng = gu + (c as u32);
                if ng < g_score[v] {
                    g_score[v] = ng;
                    let nf = (ng + manhattan(ux - 1, uy, gx, gy)) as u64;
                    astar_push4(heap, hlen, (nf << 16) | (v as! u64));
                }
            }
        }
        if ux < 127 {
            let v = (u + 1) & 16383;
            let c = grid[v];
            if c != 0 {
                let ng = gu + (c as u32);
                if ng < g_score[v] {
                    g_score[v] = ng;
                    let nf = (ng + manhattan(ux + 1, uy, gx, gy)) as u64;
                    astar_push4(heap, hlen, (nf << 16) | (v as! u64));
                }
            }
        }
        if uy > 0 {
            let v = (u - 128) & 16383;
            let c = grid[v];
            if c != 0 {
                let ng = gu + (c as u32);
                if ng < g_score[v] {
                    g_score[v] = ng;
                    let nf = (ng + manhattan(ux, uy - 1, gx, gy)) as u64;
                    astar_push4(heap, hlen, (nf << 16) | (v as! u64));
                }
            }
        }
        if uy < 127 {
            let v = (u + 128) & 16383;
            let c = grid[v];
            if c != 0 {
                let ng = gu + (c as u32);
                if ng < g_score[v] {
                    g_score[v] = ng;
                    let nf = (ng + manhattan(ux, uy + 1, gx, gy)) as u64;
                    astar_push4(heap, hlen, (nf << 16) | (v as! u64));
                }
            }
        }
    }
    return 0;
}

fn bench_astar_optimized(grid: const u8[:], g_score: u32[:], heap: u64[:]) -> u64 {
    let edge = bench_black_box(127) as i64;
    let center = (edge >> 1) + 1;
    let d0 = astar_query_optimized(grid, g_score, heap, 0, 0, edge, edge);
    let d1 = astar_query_optimized(grid, g_score, heap, edge, 0, 0, edge);
    let d2 = astar_query_optimized(grid, g_score, heap, 0, 0, center, center);
    let d3 = astar_query_optimized(grid, g_score, heap, edge, edge, center, center);
    return (d0 * 1000003) ^ (d1 * 1009) ^ (d2 * 31) ^ d3;
}

fn run_case(name: const u8[:], variant: const u8[:], id: i64,
            ks_wt: const u32[:], ks_val: const u32[:], ks_dp: u32[:],
            ed_a: const u8[:], ed_b: const u8[:],
            grid: const u8[:], astar_g: u32[:], astar_heap: u64[:]) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;
    let t0 = clock_ns();
    var chk: u64 = 0;
    if id == 0 { chk = bench_knapsack_idiomatic(ks_wt, ks_val); }
    else if id == 1 { chk = bench_knapsack_optimized(ks_wt, ks_val, ks_dp); }
    else if id == 2 { chk = bench_edit_distance_idiomatic(ed_a, ed_b); }
    else if id == 3 { chk = bench_edit_distance_optimized(ed_a, ed_b); }
    else if id == 4 { chk = bench_nqueens_idiomatic(); }
    else if id == 5 { chk = bench_nqueens_optimized(); }
    else if id == 6 { chk = bench_astar_idiomatic(grid); }
    else { chk = bench_astar_optimized(grid, astar_g, astar_heap); }
    chk = bench_black_box(chk);
    var dt = clock_ns() - t0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }

    for w in 2 {
        if id == 0 { chk = bench_knapsack_idiomatic(ks_wt, ks_val); }
        else if id == 1 { chk = bench_knapsack_optimized(ks_wt, ks_val, ks_dp); }
        else if id == 2 { chk = bench_edit_distance_idiomatic(ed_a, ed_b); }
        else if id == 3 { chk = bench_edit_distance_optimized(ed_a, ed_b); }
        else if id == 4 { chk = bench_nqueens_idiomatic(); }
        else if id == 5 { chk = bench_nqueens_optimized(); }
        else if id == 6 { chk = bench_astar_idiomatic(grid); }
        else { chk = bench_astar_optimized(grid, astar_g, astar_heap); }
        chk = bench_black_box(chk);
    }

    var samples: u64[>..] = [];
    for s in num_samples {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            if id == 0 { acc = bench_knapsack_idiomatic(ks_wt, ks_val); }
            else if id == 1 { acc = bench_knapsack_optimized(ks_wt, ks_val, ks_dp); }
            else if id == 2 { acc = bench_edit_distance_idiomatic(ed_a, ed_b); }
            else if id == 3 { acc = bench_edit_distance_optimized(ed_a, ed_b); }
            else if id == 4 { acc = bench_nqueens_idiomatic(); }
            else if id == 5 { acc = bench_nqueens_optimized(); }
            else if id == 6 { acc = bench_astar_idiomatic(grid); }
            else { acc = bench_astar_optimized(grid, astar_g, astar_heap); }
            acc = bench_black_box(acc);
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report(name, variant, chk, batch, samples);
}

fn main() {
    var ks_wt: u32[>..] = []; var ks_val: u32[>..] = [];
    knapsack_init(ks_wt, ks_val);
    var ks_dp: u32[>..] = []; ks_dp.resize(KS_W + 1, 0);
    var ed_a: u8[>..] = []; var ed_b: u8[>..] = [];
    edit_dist_init(ed_a, ed_b);
    var grid: u8[>..] = [];
    grid_init(grid);
    var astar_g: u32[>..] = []; astar_g.resize(GRID_N, 0);
    var astar_heap: u64[>..] = []; astar_heap.resize(65536, 0);

    run_case("knapsack_dp", "idiomatic", 0, ks_wt, ks_val, ks_dp, ed_a, ed_b, grid, astar_g, astar_heap);
    run_case("knapsack_dp", "optimized", 1, ks_wt, ks_val, ks_dp, ed_a, ed_b, grid, astar_g, astar_heap);
    run_case("edit_distance", "idiomatic", 2, ks_wt, ks_val, ks_dp, ed_a, ed_b, grid, astar_g, astar_heap);
    run_case("edit_distance", "optimized", 3, ks_wt, ks_val, ks_dp, ed_a, ed_b, grid, astar_g, astar_heap);
    run_case("nqueens_bt", "idiomatic", 4, ks_wt, ks_val, ks_dp, ed_a, ed_b, grid, astar_g, astar_heap);
    run_case("nqueens_bt", "optimized", 5, ks_wt, ks_val, ks_dp, ed_a, ed_b, grid, astar_g, astar_heap);
    run_case("astar_grid", "idiomatic", 6, ks_wt, ks_val, ks_dp, ed_a, ed_b, grid, astar_g, astar_heap);
    run_case("astar_grid", "optimized", 7, ks_wt, ks_val, ks_dp, ed_a, ed_b, grid, astar_g, astar_heap);
}

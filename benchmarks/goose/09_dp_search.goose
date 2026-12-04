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

fn bench_knapsack_optimized(wt: const u32[:], val: const u32[:], dp: u32[:]) -> u64 {
    let W = bench_black_box(KS_W) as i64;
    dp[0] = 0;
    var cur_max: i64 = 0;
    for i in KS_N {
        let wi = wt[i] as i64;
        let vi = val[i];
        if cur_max < W {
            var next_max = cur_max + wi;
            if next_max > W { next_max = W; }
            let fill_v = dp[cur_max];
            var u = cur_max + 1;
            while u <= next_max {
                dp[u] = fill_v;
                u += 1;
            }
            cur_max = next_max;
        }
        var w = cur_max;
        if wi >= 4 {
            let stop = wi + 3;
            while w >= stop {
                let c0 = dp[w - wi] + vi;
                if c0 > dp[w] { dp[w] = c0; }
                let c1 = dp[w - 1 - wi] + vi;
                if c1 > dp[w - 1] { dp[w - 1] = c1; }
                let c2 = dp[w - 2 - wi] + vi;
                if c2 > dp[w - 2] { dp[w - 2] = c2; }
                let c3 = dp[w - 3 - wi] + vi;
                if c3 > dp[w - 3] { dp[w - 3] = c3; }
                w -= 4;
            }
        }
        while w >= wi {
            let cand = dp[w - wi] + vi;
            if cand > dp[w] { dp[w] = cand; }
            w -= 1;
        }
    }
    if cur_max < W {
        let fill_v = dp[cur_max];
        var u = cur_max + 1;
        while u <= W {
            dp[u] = fill_v;
            u += 1;
        }
    }
    return (dp[W] as u64) * 1000003 + (dp[W / 2] as u64) * 31 + dp[W / 4];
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

fn bench_edit_distance_optimized(a: const u8[:], b: const u8[:]) -> u64 {
    let pairs = bench_black_box(ED_PAIRS) as i64;
    var total: u64 = 0;
    let high_bit: u64 = (1 as u64) << 63;
    let all_ones: u64 = 18446744073709551615;
    for p in pairs {
        let base = p * ED_LEN;
        var peq: u64[8] = [0; 8];
        for i in ED_LEN {
            let idx = (a[base + i] - 97) as i64;
            peq[idx] |= (1 as u64) << (i as! u64);
        }
        var pv: u64 = all_ones;
        var mv: u64 = 0;
        var score: u64 = 64;
        for j in ED_LEN {
            let eq = peq[(b[base + j] - 97) as i64];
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

checkfree recursive fn nq_opt_rec(all: u32, cols: u32, d1: u32, d2: u32) -> u64 {
    var avail = all & ~(cols | d1 | d2);
    var count: u64 = 0;
    while avail != 0 {
        let bit = avail & (0 - avail);
        avail ^= bit;
        let nc = cols | bit;
        if nc == all {
            count += 1;
        } else {
            count += nq_opt_rec(all, nc, (d1 | bit) << 1, (d2 | bit) >> 1);
        }
    }
    return count;
}

fn bench_nqueens_optimized() -> u64 {
    let n = bench_black_box(NQ_N) as! u32;
    let all = ((1 as u32) << n) - 1;
    if all == 0 { return 1; }
    return nq_opt_rec(all, 0, 0, 0);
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

    let dx_tab: i64[4] = [1, -1, 0, 0];
    let dy_tab: i64[4] = [0, 0, 1, -1];

    while heap.len > 0 {
        let top = heap[0];
        let last = heap[heap.len - 1];
        heap.resize(heap.len - 1, 0);
        if heap.len > 0 {
            heap[0] = last;
            var pos = 0;
            let hlen = heap.len;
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
                var p = heap.len;
                heap.push((nf << 16) | (v as! u64));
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

inline fn astar_push4(heap: u64[:], hlen: i64&, key: u64) {
    var p = hlen;
    hlen += 1;
    while p > 0 {
        let par = (p - 1) >> 2;
        let pv = heap[par];
        if pv <= key { break; }
        heap[p] = pv;
        p = par;
    }
    heap[p] = key;
}

fn astar_query_optimized(grid: const u8[:], g_score: u32[:], heap: u64[:], sx: i64, sy: i64, gx: i64, gy: i64) -> u64 {
    for i in GRID_N { g_score[i] = ASTAR_INF; }
    let start = (sy << 7) | sx;
    let goal = (gy << 7) | gx;
    g_score[start] = 0;
    var hlen = 1;
    heap[0] = ((manhattan(sx, sy, gx, gy) as u64) << 16) | (start as! u64);

    while hlen > 0 {
        let top = heap[0];
        hlen -= 1;
        let last = heap[hlen];
        if hlen > 0 {
            var pos = 0;
            loop {
                let c = (pos << 2) + 1;
                if c >= hlen { break; }
                var best = c;
                var best_v = heap[c];
                var end = c + 4;
                if end > hlen { end = hlen; }
                for j in (c + 1)..end {
                    let v = heap[j];
                    if v < best_v { best_v = v; best = j; }
                }
                if last <= best_v { break; }
                heap[pos] = best_v;
                pos = best;
            }
            heap[pos] = last;
        }
        let u = (top & 65535) as i64;
        let f = (top >> 16) as! u32;
        let gu = g_score[u];
        let ux = u & 127;
        let uy = u >> 7;
        if f > gu + manhattan(ux, uy, gx, gy) { continue; }
        if u == goal { return gu as u64; }

        if ux > 0 {
            let v = u - 1;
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
            let v = u + 1;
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
            let v = u - 128;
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
            let v = u + 128;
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

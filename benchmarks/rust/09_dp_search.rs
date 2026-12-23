#[path = "bench_common.rs"]
mod bench_common;
use bench_common::{bench_run, splitmix64_next};
use std::cmp::Reverse;
use std::collections::BinaryHeap;
use std::hint::black_box;

const KS_N: usize = 160;
const KS_W: usize = 4096;

const ED_PAIRS: usize = 64;
const ED_LEN: usize = 64;
const ED_TOTAL: usize = ED_PAIRS * ED_LEN;

const NQ_N: usize = 12;

const GRID_W: usize = 128;
const GRID_N: usize = GRID_W * GRID_W;
const ASTAR_INF: u32 = 1_073_741_823;

// ============================================================================
// 1. 0/1 Knapsack DP (N = 160 items, capacity W = 4096)
// ============================================================================
fn knapsack_init() -> (Vec<u32>, Vec<u32>) {
    let mut wt = vec![0u32; KS_N];
    let mut val = vec![0u32; KS_N];
    let mut st = 1311768467463790320u64;
    for i in 0..KS_N {
        let r = splitmix64_next(&mut st);
        wt[i] = ((r % 120) + 1) as u32;
        val[i] = (((r >> 16) % 500) + 1) as u32;
    }
    (wt, val)
}

fn bench_knapsack_idiomatic(wt: &[u32], val: &[u32]) -> u64 {
    let w_cap = black_box(KS_W);
    let wt = black_box(wt);
    let val = black_box(val);
    let mut dp = vec![0u32; w_cap + 1];
    for i in 0..KS_N {
        let wi = wt[i] as usize;
        let vi = val[i];
        let mut w = w_cap;
        while w >= wi {
            let cand = dp[w - wi] + vi;
            if cand > dp[w] {
                dp[w] = cand;
            }
            w -= 1;
        }
    }
    dp[w_cap] as u64 * 1_000_003 + dp[w_cap / 2] as u64 * 31 + dp[w_cap / 4] as u64
}

#[cfg(target_arch = "x86_64")]
fn bench_knapsack_optimized(wt: &[u32], val: &[u32], dp: &mut [u32]) -> u64 {
    use std::arch::x86_64::*;

    let w_cap = black_box(KS_W);
    let wt = black_box(wt);
    let val = black_box(val);
    dp[0] = 0;
    let mut cur_max = 0usize;
    let dp_ptr = dp.as_mut_ptr();
    unsafe {
        for i in 0..KS_N {
            let wi = *wt.get_unchecked(i) as usize;
            let vi = *val.get_unchecked(i);
            if cur_max < w_cap {
                let next_max = (cur_max + wi).min(w_cap);
                let fill_v = *dp_ptr.add(cur_max);
                for u in (cur_max + 1)..=next_max {
                    *dp_ptr.add(u) = fill_v;
                }
                cur_max = next_max;
            }
            let mut w = cur_max;
            if wi >= 8 {
                let vval = _mm256_set1_epi32(vi as i32);
                let stop = wi + 7;
                while w >= stop {
                    let base = w - 7;
                    let prev = _mm256_loadu_si256(dp_ptr.add(base - wi) as *const __m256i);
                    let cur = _mm256_loadu_si256(dp_ptr.add(base) as *const __m256i);
                    let cand = _mm256_add_epi32(prev, vval);
                    _mm256_storeu_si256(dp_ptr.add(base) as *mut __m256i, _mm256_max_epu32(cur, cand));
                    w -= 8;
                }
            }
            while w >= wi {
                let cand = *dp_ptr.add(w - wi) + vi;
                if cand > *dp_ptr.add(w) {
                    *dp_ptr.add(w) = cand;
                }
                w -= 1;
            }
        }
        if cur_max < w_cap {
            let fill_v = *dp_ptr.add(cur_max);
            for u in (cur_max + 1)..=w_cap {
                *dp_ptr.add(u) = fill_v;
            }
        }
    }
    dp[w_cap] as u64 * 1_000_003 + dp[w_cap / 2] as u64 * 31 + dp[w_cap / 4] as u64
}

#[cfg(target_arch = "aarch64")]
fn bench_knapsack_optimized(wt: &[u32], val: &[u32], dp: &mut [u32]) -> u64 {
    use std::arch::aarch64::*;

    let w_cap = black_box(KS_W);
    let wt = black_box(wt);
    let val = black_box(val);
    dp[0] = 0;
    let mut cur_max = 0usize;
    let dp_ptr = dp.as_mut_ptr();
    unsafe {
        for i in 0..KS_N {
            let wi = *wt.get_unchecked(i) as usize;
            let vi = *val.get_unchecked(i);
            if cur_max < w_cap {
                let next_max = (cur_max + wi).min(w_cap);
                let fill_v = *dp_ptr.add(cur_max);
                for u in (cur_max + 1)..=next_max {
                    *dp_ptr.add(u) = fill_v;
                }
                cur_max = next_max;
            }
            let mut w = cur_max;
            if wi >= 8 {
                let vval = vdupq_n_u32(vi);
                let stop = wi + 7;
                while w >= stop {
                    let base = w - 7;
                    let prev0 = vld1q_u32(dp_ptr.add(base - wi));
                    let prev1 = vld1q_u32(dp_ptr.add(base + 4 - wi));
                    let cur0 = vld1q_u32(dp_ptr.add(base));
                    let cur1 = vld1q_u32(dp_ptr.add(base + 4));
                    let out0 = vmaxq_u32(cur0, vaddq_u32(prev0, vval));
                    let out1 = vmaxq_u32(cur1, vaddq_u32(prev1, vval));
                    vst1q_u32(dp_ptr.add(base), out0);
                    vst1q_u32(dp_ptr.add(base + 4), out1);
                    w -= 8;
                }
            }
            if wi >= 4 {
                let vval = vdupq_n_u32(vi);
                let stop = wi + 3;
                while w >= stop {
                    let base = w - 3;
                    let prev = vld1q_u32(dp_ptr.add(base - wi));
                    let cur = vld1q_u32(dp_ptr.add(base));
                    let cand = vaddq_u32(prev, vval);
                    vst1q_u32(dp_ptr.add(base), vmaxq_u32(cur, cand));
                    w -= 4;
                }
            }
            while w >= wi {
                let cand = *dp_ptr.add(w - wi) + vi;
                if cand > *dp_ptr.add(w) {
                    *dp_ptr.add(w) = cand;
                }
                w -= 1;
            }
        }
        if cur_max < w_cap {
            let fill_v = *dp_ptr.add(cur_max);
            for u in (cur_max + 1)..=w_cap {
                *dp_ptr.add(u) = fill_v;
            }
        }
    }
    dp[w_cap] as u64 * 1_000_003 + dp[w_cap / 2] as u64 * 31 + dp[w_cap / 4] as u64
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_knapsack_optimized(wt: &[u32], val: &[u32], _dp: &mut [u32]) -> u64 {
    bench_knapsack_idiomatic(wt, val)
}

// ============================================================================
// 2. Edit Distance (64 pairs of 64-byte strings over 'a'..'h')
// ============================================================================
fn edit_dist_init() -> (Vec<u8>, Vec<u8>) {
    let mut a = vec![0u8; ED_TOTAL];
    let mut b = vec![0u8; ED_TOTAL];
    let mut st = 9876543210987654321u64;
    for p in 0..ED_PAIRS {
        let base = p * ED_LEN;
        for j in 0..ED_LEN {
            a[base + j] = (97 + (splitmix64_next(&mut st) & 7)) as u8;
        }
        for j in 0..ED_LEN {
            b[base + j] = (97 + (splitmix64_next(&mut st) & 7)) as u8;
        }
    }
    (a, b)
}

fn bench_edit_distance_idiomatic(a: &[u8], b: &[u8]) -> u64 {
    let pairs = black_box(ED_PAIRS);
    let a = black_box(a);
    let b = black_box(b);
    let mut prev = [0u32; ED_LEN + 1];
    let mut curr = [0u32; ED_LEN + 1];
    let mut total = 0u64;
    for p in 0..pairs {
        let base = p * ED_LEN;
        let sa = &a[base..base + ED_LEN];
        let sb = &b[base..base + ED_LEN];
        for j in 0..=ED_LEN {
            prev[j] = j as u32;
        }
        for i in 0..ED_LEN {
            let ca = sa[i];
            curr[0] = (i + 1) as u32;
            for j in 0..ED_LEN {
                let cost = if ca == sb[j] { 0u32 } else { 1u32 };
                let mut m = prev[j + 1] + 1;
                let ins = curr[j] + 1;
                if ins < m { m = ins; }
                let sub = prev[j] + cost;
                if sub < m { m = sub; }
                curr[j + 1] = m;
            }
            prev.copy_from_slice(&curr);
        }
        total += prev[ED_LEN] as u64 * (p as u64 + 1);
    }
    total
}

fn bench_edit_distance_optimized(a: &[u8], b: &[u8]) -> u64 {
    let pairs = black_box(ED_PAIRS);
    let a = black_box(a);
    let b = black_box(b);
    let mut total = 0u64;
    let high_bit = 1u64 << 63;
    for p in 0..pairs {
        let base = p * ED_LEN;
        let mut peq = [0u64; 8];
        unsafe {
            for i in 0..ED_LEN {
                let idx = (*a.get_unchecked(base + i) - 97) as usize;
                *peq.get_unchecked_mut(idx) |= 1u64 << i;
            }
            let mut pv = !0u64;
            let mut mv = 0u64;
            let mut score = ED_LEN as u64;
            for j in 0..ED_LEN {
                let eq = *peq.get_unchecked((*b.get_unchecked(base + j) - 97) as usize);
                let xv = eq | mv;
                let xh = (((eq & pv).wrapping_add(pv)) ^ pv) | eq;
                let mut ph = mv | !(xh | pv);
                let mut mh = pv & xh;
                if (ph & high_bit) != 0 {
                    score += 1;
                } else if (mh & high_bit) != 0 {
                    score -= 1;
                }
                ph = (ph << 1) | 1;
                mh <<= 1;
                pv = mh | !(xv | ph);
                mv = ph & xv;
            }
            total += score * (p as u64 + 1);
        }
    }
    total
}

// ============================================================================
// 3. N-Queens Backtracking (N = 12, exact count = 14200)
// ============================================================================
fn nq_idiom_rec(row: usize, n: usize, col: &mut [u8], d1: &mut [u8], d2: &mut [u8]) -> u64 {
    if row == n {
        return 1;
    }
    let mut count = 0u64;
    for c in 0..n {
        let i1 = row + c;
        let i2 = row + n - c;
        if col[c] == 0 && d1[i1] == 0 && d2[i2] == 0 {
            col[c] = 1;
            d1[i1] = 1;
            d2[i2] = 1;
            count += nq_idiom_rec(row + 1, n, col, d1, d2);
            col[c] = 0;
            d1[i1] = 0;
            d2[i2] = 0;
        }
    }
    count
}

fn bench_nqueens_idiomatic() -> u64 {
    let n = black_box(NQ_N);
    let mut col = [0u8; 16];
    let mut d1 = [0u8; 32];
    let mut d2 = [0u8; 32];
    nq_idiom_rec(0, n, &mut col, &mut d1, &mut d2)
}

#[inline(always)]
fn nq_leaf3(all: u32, cols: u32, d1: u32, d2: u32, mut avail: u32) -> u64 {
    let mut count = 0u64;
    while avail != 0 {
        let b0 = avail & avail.wrapping_neg();
        avail ^= b0;
        let c1 = cols | b0;
        let d11 = (d1 | b0) << 1;
        let d21 = (d2 | b0) >> 1;
        let mut a1 = all & !(c1 | d11 | d21);
        while a1 != 0 {
            let b1 = a1 & a1.wrapping_neg();
            a1 ^= b1;
            let last_avail = all & !((c1 | b1) | ((d11 | b1) << 1) | ((d21 | b1) >> 1));
            count += (last_avail.wrapping_neg() >> 31) as u64;
        }
    }
    count
}

fn nq_opt_rec(all: u32, cols: u32, d1: u32, d2: u32, rem: u32) -> u64 {
    let mut avail = all & !(cols | d1 | d2);
    if rem == 3 {
        return nq_leaf3(all, cols, d1, d2, avail);
    }
    let mut count = 0u64;
    while avail != 0 {
        let bit = avail & avail.wrapping_neg();
        avail ^= bit;
        count += nq_opt_rec(all, cols | bit, (d1 | bit) << 1, (d2 | bit) >> 1, rem - 1);
    }
    count
}

fn bench_nqueens_optimized() -> u64 {
    let n = black_box(NQ_N as u32);
    if n <= 1 {
        return 1;
    }
    if n <= 3 {
        return 0;
    }
    let all = (1u32 << n) - 1;
    let half = n >> 1;
    let mut total = 0u64;
    for c in 0..half {
        let bit = 1u32 << c;
        total += nq_opt_rec(all, bit, bit << 1, bit >> 1, n - 1);
    }
    total <<= 1;
    if (n & 1) != 0 {
        let bit = 1u32 << half;
        total += nq_opt_rec(all, bit, bit << 1, bit >> 1, n - 1);
    }
    total
}

// ============================================================================
// 4. A* Pathfinding on 128x128 Weighted Grid (4 deterministic queries)
// ============================================================================
fn grid_init() -> Vec<u8> {
    let mut grid = vec![0u8; GRID_N];
    let mut st = 246813579246813579u64;
    for y in 0..GRID_W {
        for x in 0..GRID_W {
            let r = splitmix64_next(&mut st);
            let cost = ((r % 9) + 1) as u8;
            let corridor = x == 0 || x == 127 || y == 0 || y == 127 || x == 64 || y == 64;
            let wall = !corridor && (((r >> 16) % 5) == 0);
            grid[(y << 7) | x] = if wall { 0 } else { cost };
        }
    }
    grid
}

#[inline(always)]
fn manhattan(x: u32, y: u32, gx: u32, gy: u32) -> u32 {
    x.abs_diff(gx) + y.abs_diff(gy)
}

fn astar_query_idiomatic(grid: &[u8], sx: u32, sy: u32, gx: u32, gy: u32) -> u64 {
    let mut g_score = vec![ASTAR_INF; GRID_N];
    let mut heap: BinaryHeap<Reverse<u64>> = BinaryHeap::with_capacity(GRID_N);
    let start = ((sy << 7) | sx) as usize;
    let goal = ((gy << 7) | gx) as usize;
    g_score[start] = 0;
    let h0 = manhattan(sx, sy, gx, gy) as u64;
    heap.push(Reverse((h0 << 16) | start as u64));

    const DX: [i32; 4] = [1, -1, 0, 0];
    const DY: [i32; 4] = [0, 0, 1, -1];

    while let Some(Reverse(top)) = heap.pop() {
        let u = (top & 65535) as usize;
        let f = (top >> 16) as u32;
        let gu = g_score[u];
        let ux = (u & 127) as u32;
        let uy = (u >> 7) as u32;
        if f > gu + manhattan(ux, uy, gx, gy) {
            continue;
        }
        if u == goal {
            return gu as u64;
        }
        for dir in 0..4 {
            let nx = ux as i32 + DX[dir];
            let ny = uy as i32 + DY[dir];
            if nx < 0 || nx >= GRID_W as i32 || ny < 0 || ny >= GRID_W as i32 {
                continue;
            }
            let v = ((ny as usize) << 7) | (nx as usize);
            let c = grid[v];
            if c == 0 {
                continue;
            }
            let ng = gu + c as u32;
            if ng < g_score[v] {
                g_score[v] = ng;
                let nf = (ng + manhattan(nx as u32, ny as u32, gx, gy)) as u64;
                heap.push(Reverse((nf << 16) | v as u64));
            }
        }
    }
    0
}

fn bench_astar_idiomatic(grid: &[u8]) -> u64 {
    let grid = black_box(grid);
    let edge = black_box(127u32);
    let center = (edge >> 1) + 1;
    let d0 = astar_query_idiomatic(grid, 0, 0, edge, edge);
    let d1 = astar_query_idiomatic(grid, edge, 0, 0, edge);
    let d2 = astar_query_idiomatic(grid, 0, 0, center, center);
    let d3 = astar_query_idiomatic(grid, edge, edge, center, center);
    (d0 * 1_000_003) ^ (d1 * 1009) ^ (d2 * 31) ^ d3
}

#[inline(always)]
unsafe fn astar_push4(heap: &mut [u64], hlen: &mut usize, key: u64) {
    let mut p = *hlen;
    *hlen = p + 1;
    while p > 0 {
        let par = (p - 1) >> 2;
        let pv = *heap.get_unchecked(par);
        if pv <= key {
            break;
        }
        *heap.get_unchecked_mut(p) = pv;
        p = par;
    }
    *heap.get_unchecked_mut(p) = key;
}

fn astar_query_optimized(
    grid: &[u8],
    g_score: &mut [u32],
    heap: &mut [u64],
    sx: u32,
    sy: u32,
    gx: u32,
    gy: u32,
) -> u64 {
    g_score.fill(ASTAR_INF);
    let start = ((sy << 7) | sx) as usize;
    let goal = ((gy << 7) | gx) as usize;
    g_score[start] = 0;
    let mut hlen = 1usize;
    heap[0] = ((manhattan(sx, sy, gx, gy) as u64) << 16) | start as u64;

    unsafe {
        while hlen > 0 {
            let top = *heap.get_unchecked(0);
            hlen -= 1;
            let last = *heap.get_unchecked(hlen);
            if hlen > 0 {
                let mut pos = 0usize;
                loop {
                    let c = (pos << 2) + 1;
                    if c >= hlen {
                        break;
                    }
                    let mut best = c;
                    let mut best_v = *heap.get_unchecked(c);
                    let end = (c + 4).min(hlen);
                    for j in (c + 1)..end {
                        let v = *heap.get_unchecked(j);
                        if v < best_v {
                            best_v = v;
                            best = j;
                        }
                    }
                    if last <= best_v {
                        break;
                    }
                    *heap.get_unchecked_mut(pos) = best_v;
                    pos = best;
                }
                *heap.get_unchecked_mut(pos) = last;
            }
            let u = (top & 65535) as usize;
            let f = (top >> 16) as u32;
            let gu = *g_score.get_unchecked(u);
            let ux = (u & 127) as u32;
            let uy = (u >> 7) as u32;
            if f > gu + manhattan(ux, uy, gx, gy) {
                continue;
            }
            if u == goal {
                return gu as u64;
            }

            if ux > 0 {
                let v = u - 1;
                let c = *grid.get_unchecked(v);
                if c != 0 {
                    let ng = gu + c as u32;
                    if ng < *g_score.get_unchecked(v) {
                        *g_score.get_unchecked_mut(v) = ng;
                        let nf = (ng + manhattan(ux - 1, uy, gx, gy)) as u64;
                        astar_push4(heap, &mut hlen, (nf << 16) | v as u64);
                    }
                }
            }
            if ux < 127 {
                let v = u + 1;
                let c = *grid.get_unchecked(v);
                if c != 0 {
                    let ng = gu + c as u32;
                    if ng < *g_score.get_unchecked(v) {
                        *g_score.get_unchecked_mut(v) = ng;
                        let nf = (ng + manhattan(ux + 1, uy, gx, gy)) as u64;
                        astar_push4(heap, &mut hlen, (nf << 16) | v as u64);
                    }
                }
            }
            if uy > 0 {
                let v = u - 128;
                let c = *grid.get_unchecked(v);
                if c != 0 {
                    let ng = gu + c as u32;
                    if ng < *g_score.get_unchecked(v) {
                        *g_score.get_unchecked_mut(v) = ng;
                        let nf = (ng + manhattan(ux, uy - 1, gx, gy)) as u64;
                        astar_push4(heap, &mut hlen, (nf << 16) | v as u64);
                    }
                }
            }
            if uy < 127 {
                let v = u + 128;
                let c = *grid.get_unchecked(v);
                if c != 0 {
                    let ng = gu + c as u32;
                    if ng < *g_score.get_unchecked(v) {
                        *g_score.get_unchecked_mut(v) = ng;
                        let nf = (ng + manhattan(ux, uy + 1, gx, gy)) as u64;
                        astar_push4(heap, &mut hlen, (nf << 16) | v as u64);
                    }
                }
            }
        }
    }
    0
}

fn bench_astar_optimized(grid: &[u8], g_score: &mut [u32], heap: &mut [u64]) -> u64 {
    let grid = black_box(grid);
    let edge = black_box(127u32);
    let center = (edge >> 1) + 1;
    let d0 = astar_query_optimized(grid, g_score, heap, 0, 0, edge, edge);
    let d1 = astar_query_optimized(grid, g_score, heap, edge, 0, 0, edge);
    let d2 = astar_query_optimized(grid, g_score, heap, 0, 0, center, center);
    let d3 = astar_query_optimized(grid, g_score, heap, edge, edge, center, center);
    (d0 * 1_000_003) ^ (d1 * 1009) ^ (d2 * 31) ^ d3
}

fn main() {
    let (ks_wt, ks_val) = knapsack_init();
    let mut ks_dp = vec![0u32; KS_W + 1];
    let (ed_a, ed_b) = edit_dist_init();
    let grid = grid_init();
    let mut astar_g = vec![0u32; GRID_N];
    let mut astar_heap = vec![0u64; 65536];

    bench_run("knapsack_dp", "idiomatic", || bench_knapsack_idiomatic(&ks_wt, &ks_val), 15_000_000, 15);
    bench_run("knapsack_dp", "optimized", || bench_knapsack_optimized(&ks_wt, &ks_val, &mut ks_dp), 15_000_000, 15);
    bench_run("edit_distance", "idiomatic", || bench_edit_distance_idiomatic(&ed_a, &ed_b), 15_000_000, 15);
    bench_run("edit_distance", "optimized", || bench_edit_distance_optimized(&ed_a, &ed_b), 15_000_000, 15);
    bench_run("nqueens_bt", "idiomatic", bench_nqueens_idiomatic, 15_000_000, 15);
    bench_run("nqueens_bt", "optimized", bench_nqueens_optimized, 15_000_000, 15);
    bench_run("astar_grid", "idiomatic", || bench_astar_idiomatic(&grid), 15_000_000, 15);
    bench_run("astar_grid", "optimized", || bench_astar_optimized(&grid, &mut astar_g, &mut astar_heap), 15_000_000, 15);
}

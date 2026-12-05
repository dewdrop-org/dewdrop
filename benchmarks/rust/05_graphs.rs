#[path = "bench_common.rs"]
mod bench_common;
use bench_common::{bench_run, splitmix64_next};
use std::cmp::Reverse;
use std::collections::{BinaryHeap, VecDeque};
use std::hint::black_box;

const DIJK_V: usize = 8000;
const DIJK_DEG: usize = 6;
const DIJK_E: usize = DIJK_V * DIJK_DEG;
const DIJK_INF: u64 = 0x3FFF_FFFF_FFFF_FFFF;

const MST_V: usize = 10000;
const MST_E: usize = 60000;

const SCC_V: usize = 16000;
const SCC_DEG: usize = 3;
const SCC_E: usize = SCC_V * SCC_DEG;

fn dijk_init() -> (Vec<u32>, Vec<u32>) {
    let mut to = vec![0u32; DIJK_E];
    let mut wt = vec![0u32; DIJK_E];
    let mut st = 1311768467463790320u64;
    for u in 0..DIJK_V {
        let base = u * DIJK_DEG;
        to[base] = ((u + 1) % DIJK_V) as u32;
        wt[base] = ((splitmix64_next(&mut st) % 500) + 1) as u32;
        for k in 1..DIJK_DEG {
            let r = splitmix64_next(&mut st);
            to[base + k] = (r % DIJK_V as u64) as u32;
            wt[base + k] = (((r >> 20) % 1000) + 1) as u32;
        }
    }
    (to, wt)
}

fn bench_dijkstra_idiomatic(to: &[u32], wt: &[u32]) -> u64 {
    let to = black_box(to);
    let wt = black_box(wt);
    let mut dist = vec![DIJK_INF; DIJK_V];
    let mut heap = BinaryHeap::with_capacity(DIJK_E);
    dist[0] = 0;
    heap.push(Reverse((0u64, 0usize)));

    while let Some(Reverse((d, u))) = heap.pop() {
        if d > dist[u] { continue; }
        let base = u * DIJK_DEG;
        for k in 0..DIJK_DEG {
            let v = to[base + k] as usize;
            let nd = d + wt[base + k] as u64;
            if nd < dist[v] {
                dist[v] = nd;
                heap.push(Reverse((nd, v)));
            }
        }
    }
    let mut sum = 0u64;
    let mut reach = 0u64;
    for &d in &dist {
        if d < DIJK_INF { sum += d; reach += 1; }
    }
    sum + reach * 1_000_000_007
}

fn bench_dijkstra_optimized(to: &[u32], wt: &[u32], dist: &mut [u64], heap: &mut [u64]) -> u64 {
    let to = black_box(to);
    let wt = black_box(wt);
    dist.fill(DIJK_INF);
    dist[0] = 0;
    let mut hlen = 1usize;
    heap[0] = 0;

    unsafe {
        while hlen > 0 {
            let top = *heap.get_unchecked(0);
            hlen -= 1;
            let last = *heap.get_unchecked(hlen);
            if hlen > 0 {
                let mut pos = 0usize;
                loop {
                    let c = (pos << 2) + 1;
                    if c >= hlen { break; }
                    let mut best = c;
                    let mut best_v = *heap.get_unchecked(c);
                    let end = (c + 4).min(hlen);
                    for j in (c + 1)..end {
                        let v = *heap.get_unchecked(j);
                        if v < best_v { best_v = v; best = j; }
                    }
                    if last <= best_v { break; }
                    *heap.get_unchecked_mut(pos) = best_v;
                    pos = best;
                }
                *heap.get_unchecked_mut(pos) = last;
            }
            let u = (top & 65535) as usize;
            let d = top >> 16;
            if d > *dist.get_unchecked(u) { continue; }
            let base = u * DIJK_DEG;
            for k in 0..DIJK_DEG {
                let v = *to.get_unchecked(base + k) as usize;
                let nd = d + *wt.get_unchecked(base + k) as u64;
                if nd < *dist.get_unchecked(v) {
                    *dist.get_unchecked_mut(v) = nd;
                    let key = (nd << 16) | (v as u64);
                    let mut p = hlen;
                    hlen += 1;
                    while p > 0 {
                        let par = (p - 1) >> 2;
                        let pv = *heap.get_unchecked(par);
                        if pv <= key { break; }
                        *heap.get_unchecked_mut(p) = pv;
                        p = par;
                    }
                    *heap.get_unchecked_mut(p) = key;
                }
            }
        }
    }
    let mut sum = 0u64;
    let mut reach = 0u64;
    for &d in dist.iter() {
        if d < DIJK_INF { sum += d; reach += 1; }
    }
    sum + reach * 1_000_000_007
}

fn mst_init() -> Vec<u64> {
    let mut edges = Vec::with_capacity(MST_E);
    let mut st = 9876543210987654321u64;
    for i in 0..MST_E {
        let r = splitmix64_next(&mut st);
        let u = if i < MST_V - 1 { i as u64 } else { r % MST_V as u64 };
        let v = if i < MST_V - 1 { (i + 1) as u64 } else { (r >> 16) % MST_V as u64 };
        let w = ((r >> 32) % 65535) + 1;
        edges.push((w << 32) | (u << 16) | v);
    }
    edges
}

#[inline(always)]
fn dsu_find(par: &mut [u32], mut x: usize) -> usize {
    while par[x] as usize != x {
        let p = par[x] as usize;
        par[x] = par[p];
        x = par[x] as usize;
    }
    x
}

fn bench_kruskal_idiomatic(edges: &[u64], work: &mut [u64]) -> u64 {
    work.copy_from_slice(black_box(edges));
    work.sort_unstable();
    let mut par: Vec<u32> = (0..MST_V as u32).collect();
    let mut sz = vec![1u32; MST_V];
    let (mut total_w, mut added) = (0u64, 0u64);
    for &e in work.iter() {
        let u = ((e >> 16) & 65535) as usize;
        let v = (e & 65535) as usize;
        let mut ru = dsu_find(&mut par, u);
        let mut rv = dsu_find(&mut par, v);
        if ru != rv {
            if sz[ru] < sz[rv] { std::mem::swap(&mut ru, &mut rv); }
            par[rv] = ru as u32;
            sz[ru] += sz[rv];
            total_w += e >> 32;
            added += 1;
            if added == (MST_V - 1) as u64 { break; }
        }
    }
    total_w * 1_000_003 + added
}

fn bench_kruskal_optimized(edges: &[u64], work: &mut [u64], tmp: &mut [u64]) -> u64 {
    let edges = black_box(edges);
    let n = edges.len();
    let mut c0 = [0u32; 256];
    let mut c1 = [0u32; 256];
    unsafe {
        for i in 0..n {
            let e = *edges.get_unchecked(i);
            *c0.get_unchecked_mut(((e >> 32) & 255) as usize) += 1;
            *c1.get_unchecked_mut(((e >> 40) & 255) as usize) += 1;
        }
        let (mut s0, mut s1) = (0u32, 0u32);
        for b in 0..256 {
            let t0 = *c0.get_unchecked(b); *c0.get_unchecked_mut(b) = s0; s0 += t0;
            let t1 = *c1.get_unchecked(b); *c1.get_unchecked_mut(b) = s1; s1 += t1;
        }
        for i in 0..n {
            let e = *edges.get_unchecked(i);
            let b = ((e >> 32) & 255) as usize;
            let pos = *c0.get_unchecked(b) as usize;
            *c0.get_unchecked_mut(b) = (pos + 1) as u32;
            *tmp.get_unchecked_mut(pos) = e;
        }
        for i in 0..n {
            let e = *tmp.get_unchecked(i);
            let b = ((e >> 40) & 255) as usize;
            let pos = *c1.get_unchecked(b) as usize;
            *c1.get_unchecked_mut(b) = (pos + 1) as u32;
            *work.get_unchecked_mut(pos) = e;
        }
        let mut par = [0u32; MST_V];
        let mut sz = [1u32; MST_V];
        for i in 0..MST_V { *par.get_unchecked_mut(i) = i as u32; }
        let (mut total_w, mut added) = (0u64, 0u64);
        for i in 0..n {
            let e = *work.get_unchecked(i);
            let mut u = ((e >> 16) & 65535) as usize;
            let mut v = (e & 65535) as usize;
            while *par.get_unchecked(u) as usize != u {
                let p = *par.get_unchecked(u) as usize;
                let gp = *par.get_unchecked(p);
                *par.get_unchecked_mut(u) = gp;
                u = gp as usize;
            }
            while *par.get_unchecked(v) as usize != v {
                let p = *par.get_unchecked(v) as usize;
                let gp = *par.get_unchecked(p);
                *par.get_unchecked_mut(v) = gp;
                v = gp as usize;
            }
            if u != v {
                if *sz.get_unchecked(u) < *sz.get_unchecked(v) { std::mem::swap(&mut u, &mut v); }
                *par.get_unchecked_mut(v) = u as u32;
                *sz.get_unchecked_mut(u) += *sz.get_unchecked(v);
                total_w += e >> 32;
                added += 1;
                if added == (MST_V - 1) as u64 { break; }
            }
        }
        total_w * 1_000_003 + added
    }
}

fn scc_init() -> Vec<u32> {
    let mut to = vec![0u32; SCC_E];
    let mut st = 246813579246813579u64;
    for u in 0..SCC_V {
        let base = u * SCC_DEG;
        for k in 0..SCC_DEG {
            let r = splitmix64_next(&mut st);
            if (r & 3) == 0 {
                to[base + k] = (r % SCC_V as u64) as u32;
            } else {
                let cluster = (u >> 4) << 4;
                to[base + k] = ((cluster + (r & 15) as usize) % SCC_V) as u32;
            }
        }
    }
    to
}

fn bench_scc_bfs_idiomatic(to: &[u32]) -> u64 {
    let to = black_box(to);
    let mut disc = vec![0u32; SCC_V];
    let mut low = vec![0u32; SCC_V];
    let mut onst = vec![false; SCC_V];
    let mut st = Vec::with_capacity(SCC_V);
    let mut dfs: Vec<(usize, usize)> = Vec::with_capacity(SCC_V);
    let (mut timer, mut num_scc, mut max_scc) = (0u32, 0u64, 0u64);

    for start in 0..SCC_V {
        if disc[start] != 0 { continue; }
        timer += 1;
        disc[start] = timer; low[start] = timer;
        st.push(start); onst[start] = true;
        dfs.push((start, 0));

        while let Some((u, k)) = dfs.last_mut() {
            let u = *u;
            if *k < SCC_DEG {
                let v = to[u * SCC_DEG + *k] as usize;
                *k += 1;
                if disc[v] == 0 {
                    timer += 1;
                    disc[v] = timer; low[v] = timer;
                    st.push(v); onst[v] = true;
                    dfs.push((v, 0));
                } else if onst[v] && disc[v] < low[u] {
                    low[u] = disc[v];
                }
            } else {
                dfs.pop();
                if let Some(&(p, _)) = dfs.last() {
                    if low[u] < low[p] { low[p] = low[u]; }
                }
                if low[u] == disc[u] {
                    let mut sz = 0u64;
                    while let Some(w) = st.pop() {
                        onst[w] = false;
                        sz += 1;
                        if w == u { break; }
                    }
                    num_scc += 1;
                    if sz > max_scc { max_scc = sz; }
                }
            }
        }
    }
    let mut bdist = vec![-1i32; SCC_V];
    let mut q = VecDeque::with_capacity(SCC_V);
    bdist[0] = 0; q.push_back(0usize);
    let mut bfs_sum = 0u64;
    while let Some(u) = q.pop_front() {
        let du = bdist[u];
        bfs_sum += du as u64;
        let base = u * SCC_DEG;
        for k in 0..SCC_DEG {
            let v = to[base + k] as usize;
            if bdist[v] < 0 {
                bdist[v] = du + 1;
                q.push_back(v);
            }
        }
    }
    num_scc * 1_000_003 + max_scc * 1009 + bfs_sum
}

// Optimized sentinel-Tarjan (disc[w] = 65535 eliminating onst[] completely) + level-synchronous BFS.
fn bench_scc_bfs_optimized(to: &[u32]) -> u64 {
    let to = black_box(to);
    let mut disc = [0u32; SCC_V];
    let mut st = [0u32; SCC_V];
    let mut dfs = [0u32; SCC_V];
    let (mut timer, mut num_scc, mut max_scc) = (0u32, 0u64, 0u64);

    unsafe {
        for start in 0..SCC_V {
            if *disc.get_unchecked(start) != 0 { continue; }
            timer += 1;
            *disc.get_unchecked_mut(start) = timer;
            *st.get_unchecked_mut(0) = start as u32;
            let mut st_top = 1usize;
            let mut depth = 0usize;
            let mut u = start;
            let mut k = 0usize;
            let mut low = timer;

            loop {
                if k < SCC_DEG {
                    let v = *to.get_unchecked(u * SCC_DEG + k) as usize;
                    k += 1;
                    let dv = *disc.get_unchecked(v);
                    if dv == 0 {
                        *dfs.get_unchecked_mut(depth) = (u as u32) | ((k as u32) << 14) | (low << 16);
                        depth += 1;
                        u = v;
                        k = 0;
                        timer += 1;
                        low = timer;
                        *disc.get_unchecked_mut(v) = timer;
                        *st.get_unchecked_mut(st_top) = v as u32;
                        st_top += 1;
                        continue;
                    }
                    if dv < low { low = dv; }
                    continue;
                }
                if low == *disc.get_unchecked(u) {
                    let mut sz = 0u64;
                    loop {
                        st_top -= 1;
                        let w = *st.get_unchecked(st_top) as usize;
                        *disc.get_unchecked_mut(w) = 65535;
                        sz += 1;
                        if w == u { break; }
                    }
                    num_scc += 1;
                    if sz > max_scc { max_scc = sz; }
                }
                if depth == 0 { break; }
                depth -= 1;
                let frame = *dfs.get_unchecked(depth);
                u = (frame & 16383) as usize;
                k = ((frame >> 14) & 3) as usize;
                let parent_low = frame >> 16;
                if parent_low < low { low = parent_low; }
            }
        }

        let mut vis_bits = [0u64; SCC_V / 64 + 1];
        vis_bits[0] = 1;
        *st.get_unchecked_mut(0) = 0;
        let (mut qh, mut qt) = (0usize, 1usize);
        let (mut bfs_sum, mut depth) = (0u64, 0u64);
        while qh < qt {
            let level_end = qt;
            bfs_sum += depth * (level_end - qh) as u64;
            while qh < level_end {
                let base = *st.get_unchecked(qh) as usize * SCC_DEG;
                qh += 1;
                for k in 0..SCC_DEG {
                    let v = *to.get_unchecked(base + k) as usize;
                    let mask = 1u64 << (v & 63);
                    let w = vis_bits.get_unchecked_mut(v >> 6);
                    if (*w & mask) == 0 {
                        *w |= mask;
                        *st.get_unchecked_mut(qt) = v as u32;
                        qt += 1;
                    }
                }
            }
            depth += 1;
        }
        num_scc * 1_000_003 + max_scc * 1009 + bfs_sum
    }
}

fn main() {
    let (dijk_to, dijk_wt) = dijk_init();
    let mut dijk_dist = vec![0u64; DIJK_V];
    let mut dijk_heap = vec![0u64; DIJK_E + 64];
    let mst_edges = mst_init();
    let mut mst_work = vec![0u64; MST_E];
    let mut mst_tmp = vec![0u64; MST_E];
    let scc_to = scc_init();

    bench_run("dijkstra", "idiomatic", || bench_dijkstra_idiomatic(&dijk_to, &dijk_wt), 15_000_000, 15);
    bench_run("dijkstra", "optimized", || bench_dijkstra_optimized(&dijk_to, &dijk_wt, &mut dijk_dist, &mut dijk_heap), 15_000_000, 15);
    bench_run("kruskal_mst", "idiomatic", || bench_kruskal_idiomatic(&mst_edges, &mut mst_work), 15_000_000, 15);
    bench_run("kruskal_mst", "optimized", || bench_kruskal_optimized(&mst_edges, &mut mst_work, &mut mst_tmp), 15_000_000, 15);
    bench_run("graph_scc_bfs", "idiomatic", || bench_scc_bfs_idiomatic(&scc_to), 15_000_000, 15);
    bench_run("graph_scc_bfs", "optimized", || bench_scc_bfs_optimized(&scc_to), 15_000_000, 15);
}

import std;
import os;
import bench_common;

let DIJK_V = 8000;
let DIJK_DEG = 6;
let DIJK_E = 48000;
let DIJK_INF: u64 = 4611686018427387903;

let MST_V = 10000;
let MST_E = 60000;

let SCC_V = 16000;
let SCC_DEG = 3;
let SCC_E = 48000;

struct HeapNode { dist: u64, node: u32 }

fn dijk_init(to: u32[>..]&, wt: u32[>..]&) {
    to.resize(DIJK_E, 0);
    wt.resize(DIJK_E, 0);
    var st: u64 = 1311768467463790320;
    let dijk_v_u64: u64 = 8000;
    for u in DIJK_V {
        let base = u * DIJK_DEG;
        to[base] = ((u + 1) % DIJK_V) as! u32;
        wt[base] = ((splitmix64_next(st) % 500) + 1) as! u32;
        for k in 1..DIJK_DEG {
            let r = splitmix64_next(st);
            to[base + k] = (r % dijk_v_u64) as! u32;
            wt[base + k] = (((r >> 20) % 1000) + 1) as! u32;
        }
    }
}

fn bench_dijkstra_idiomatic(to: const u32[:], wt: const u32[:]) -> u64 {
    var dist: u64[>..] = [];
    dist.resize(DIJK_V, DIJK_INF);
    var heap: HeapNode[>..] = [];
    dist[0] = 0;
    heap.push(HeapNode { 0, 0 });
    var hlen = 1;

    while hlen > 0 {
        let top = heap[0];
        hlen -= 1;
        if hlen > 0 {
            let last = heap[hlen];
            var pos = 0;
            loop {
                let l = (pos << 1) + 1;
                if l >= hlen { break; }
                let r = l + 1;
                var sm = l;
                if r < hlen && heap[r].dist < heap[l].dist { sm = r; }
                if last.dist <= heap[sm].dist { break; }
                heap[pos] = heap[sm];
                pos = sm;
            }
            heap[pos] = last;
        }
        let u = top.node as i64;
        if top.dist > dist[u] { continue; }
        let base = u * DIJK_DEG;
        for k in DIJK_DEG {
            let v = to[base + k] as i64;
            let nd = top.dist + (wt[base + k] as u64);
            if nd < dist[v] {
                dist[v] = nd;
                var p = hlen;
                if hlen < heap.len { heap[hlen] = HeapNode { nd, v as! u32 }; }
                else { heap.push(HeapNode { nd, v as! u32 }); }
                hlen += 1;
                while p > 0 {
                    let par = (p - 1) >> 1;
                    if heap[par].dist <= nd { break; }
                    heap[p] = heap[par];
                    p = par;
                }
                heap[p] = HeapNode { nd, v as! u32 };
            }
        }
    }
    var sum: u64 = 0; var reach: u64 = 0;
    for d in dist { if d < DIJK_INF { sum += d; reach += 1; } }
    return sum + reach * 1000000007;
}

checkfree fn dijk_init_dist_opt(dist: u64[:]) {
    for i in dist.len { dist[i] = DIJK_INF; }
}

checkfree fn dijk_sum_opt(dist: const u64[:]) -> u64 {
    var sum: u64 = 0; var reach: u64 = 0;
    for i in dist.len {
        let d = dist[i];
        if d < DIJK_INF { sum += d; reach += 1; }
    }
    return sum + reach * 1000000007;
}

fn bench_dijkstra_optimized(to: const u32[:], wt: const u32[:], dist: u64[:], heap: u64[:]) -> u64 {
    dijk_init_dist_opt(dist);
    dist[0] = 0;
    var hlen = 1;
    heap[0] = 0;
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
        let u = (top & 65535) as! i64;
        let d = top >> 16;
        if d > dist[u] { continue; }
        let base = u * DIJK_DEG;
        for k in DIJK_DEG {
            let v = to[base + k] as i64;
            let nd = d + (wt[base + k] as u64);
            if nd < dist[v] {
                dist[v] = nd;
                let key = (nd << 16) | (v as! u64);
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
        }
    }
    return dijk_sum_opt(dist);
}

fn mst_init(edges: u64[>..]&) {
    edges.resize(MST_E, 0);
    var st: u64 = 9876543210987654321;
    let mst_v_u64: u64 = 10000;
    for i in MST_E {
        let r = splitmix64_next(st);
        let u: u64 = if i < MST_V - 1 { i as! u64 } else { r % mst_v_u64 };
        let v: u64 = if i < MST_V - 1 { (i + 1) as! u64 } else { (r >> 16) % mst_v_u64 };
        let w = ((r >> 32) % 65535) + 1;
        edges[i] = (w << 32) | (u << 16) | v;
    }
}

inline fn dsu_find(par: u32[:], start: i64) -> i64 {
    var x = start;
    while (par[x] as i64) != x {
        let p = par[x] as i64;
        par[x] = par[p];
        x = par[x] as i64;
    }
    return x;
}

fn bench_kruskal_idiomatic(edges: const u64[:], work: u64[:]) -> u64 {
    for i in MST_E { work[i] = edges[i]; }
    sort(work);
    var par: u32[10000] = [0; 10000];
    var sz: u32[10000] = [1; 10000];
    for i in MST_V { par[i] = i as! u32; }
    var total_w: u64 = 0; var added: u64 = 0;
    for e in work {
        let u = ((e >> 16) & 65535) as! i64;
        let v = (e & 65535) as! i64;
        var ru = dsu_find(par, u);
        var rv = dsu_find(par, v);
        if ru != rv {
            if sz[ru] < sz[rv] { let t = ru; ru = rv; rv = t; }
            par[rv] = ru as! u32;
            sz[ru] += sz[rv];
            total_w += e >> 32;
            added += 1;
            if added == 9999 { break; }
        }
    }
    return total_w * 1000003 + added;
}

checkfree fn kruskal_hist_opt(edges: const u64[:], c0: u32[256]&, c1: u32[256]&) {
    for i in edges.len {
        let e = edges[i];
        c0[((e >> 32) & 255) as! i64] += 1;
        c1[((e >> 40) & 255) as! i64] += 1;
    }
    var s0: u32 = 0; var s1: u32 = 0;
    for b in 256 {
        let t0 = c0[b]; c0[b] = s0; s0 += t0;
        let t1 = c1[b]; c1[b] = s1; s1 += t1;
    }
}

checkfree fn kruskal_init_dsu(par: u32[10000]&) {
    for i in 10000 { par[i] = i as! u32; }
}

fn bench_kruskal_optimized(edges: const u64[:], work: u64[:], tmp: u64[:]) -> u64 {
    var c0: u32[256] = [0; 256];
    var c1: u32[256] = [0; 256];
    kruskal_hist_opt(edges, c0, c1);
    for e in edges {
        let b = ((e >> 32) & 255) as! i64;
        let pos = c0[b] as i64;
        c0[b] = (pos + 1) as! u32;
        tmp[pos] = e;
    }
    for e in tmp {
        let b = ((e >> 40) & 255) as! i64;
        let pos = c1[b] as i64;
        c1[b] = (pos + 1) as! u32;
        work[pos] = e;
    }
    var par: u32[10000] = [0; 10000];
    var sz: u32[10000] = [1; 10000];
    kruskal_init_dsu(par);
    var total_w: u64 = 0; var added: u64 = 0;
    for e in work {
        var u = ((e >> 16) & 65535) as! i64;
        var v = (e & 65535) as! i64;
        while (par[u] as i64) != u { par[u] = par[par[u] as i64]; u = par[u] as i64; }
        while (par[v] as i64) != v { par[v] = par[par[v] as i64]; v = par[v] as i64; }
        if u != v {
            if sz[u] < sz[v] { let t = u; u = v; v = t; }
            par[v] = u as! u32;
            sz[u] += sz[v];
            total_w += e >> 32;
            added += 1;
            if added == 9999 { break; }
        }
    }
    return total_w * 1000003 + added;
}

fn scc_init(to: u32[>..]&) {
    to.resize(SCC_E, 0);
    var st: u64 = 246813579246813579;
    let scc_v_u64: u64 = 16000;
    for u in SCC_V {
        let base = u * SCC_DEG;
        for k in SCC_DEG {
            let r = splitmix64_next(st);
            if (r & 3) == 0 {
                to[base + k] = (r % scc_v_u64) as! u32;
            } else {
                let cluster = (u >> 4) << 4;
                to[base + k] = ((cluster + ((r & 15) as! i64)) % SCC_V) as! u32;
            }
        }
    }
}

fn bench_scc_bfs_idiomatic(to: const u32[:]) -> u64 {
    var disc: u32[>..] = []; disc.resize(SCC_V, 0);
    var low: u32[>..] = []; low.resize(SCC_V, 0);
    var onst: u8[>..] = []; onst.resize(SCC_V, 0);
    var st: u32[>..] = []; st.resize(SCC_V, 0);
    var dfs_u: u32[>..] = []; dfs_u.resize(SCC_V, 0);
    var dfs_k: u8[>..] = []; dfs_k.resize(SCC_V, 0);
    var timer: u32 = 0; var st_top = 0; var num_scc: u64 = 0; var max_scc: u64 = 0;

    for start in SCC_V {
        if disc[start] != 0 { continue; }
        timer += 1; disc[start] = timer; low[start] = timer;
        st[st_top] = start as! u32; st_top += 1; onst[start] = 1;
        dfs_u[0] = start as! u32; dfs_k[0] = 0;
        var sp = 1;

        while sp > 0 {
            let top = sp - 1;
            let u = dfs_u[top] as i64;
            let k = dfs_k[top] as i64;
            if k < SCC_DEG {
                dfs_k[top] = (k + 1) as! u8;
                let v = to[u * SCC_DEG + k] as i64;
                if disc[v] == 0 {
                    timer += 1; disc[v] = timer; low[v] = timer;
                    st[st_top] = v as! u32; st_top += 1; onst[v] = 1;
                    dfs_u[sp] = v as! u32; dfs_k[sp] = 0; sp += 1;
                } else if onst[v] != 0 && disc[v] < low[u] {
                    low[u] = disc[v];
                }
            } else {
                sp -= 1;
                if sp > 0 {
                    let p = dfs_u[sp - 1] as i64;
                    if low[u] < low[p] { low[p] = low[u]; }
                }
                if low[u] == disc[u] {
                    var sz: u64 = 0;
                    loop {
                        st_top -= 1;
                        let w = st[st_top] as i64;
                        onst[w] = 0;
                        sz += 1;
                        if w == u { break; }
                    }
                    num_scc += 1;
                    if sz > max_scc { max_scc = sz; }
                }
            }
        }
    }
    var bdist: i32[>..] = []; bdist.resize(SCC_V, -1);
    var q: u32[>..] = []; q.resize(SCC_V, 0);
    var qh = 0; var qt = 1;
    bdist[0] = 0; q[0] = 0;
    var bfs_sum: u64 = 0;
    while qh < qt {
        let u = q[qh] as i64; qh += 1;
        let du = bdist[u];
        bfs_sum += du as! u64;
        let base = u * SCC_DEG;
        for k in SCC_DEG {
            let v = to[base + k] as i64;
            if bdist[v] < 0 {
                bdist[v] = du + 1;
                q[qt] = v as! u32; qt += 1;
            }
        }
    }
    return num_scc * 1000003 + max_scc * 1009 + bfs_sum;
}

// Optimized sentinel-Tarjan (disc[w] = 65535 eliminating onst[] completely) + level-synchronous BFS.
fn bench_scc_bfs_optimized(to: const u32[:]) -> u64 {
    var disc: u32[16000] = [0; 16000];
    var st: u32[16000] = [0; 16000];
    var dfs: u32[16000] = [0; 16000];
    var timer: u32 = 0; var num_scc: u64 = 0; var max_scc: u64 = 0;

    for start in SCC_V {
        if disc[start] != 0 { continue; }
        timer += 1;
        disc[start] = timer;
        st[0] = start as! u32;
        var st_top = 1;
        var depth = 0;
        var u = start;
        var k = 0;
        var low = timer;

        loop {
            if k < SCC_DEG {
                let v = to[u * SCC_DEG + k] as i64;
                k += 1;
                let dv = disc[v];
                if dv == 0 {
                    dfs[depth] = (u as! u32) | ((k as! u32) << 14) | (low << 16);
                    depth += 1;
                    u = v;
                    k = 0;
                    timer += 1;
                    low = timer;
                    disc[v] = timer;
                    st[st_top] = v as! u32;
                    st_top += 1;
                    continue;
                }
                if dv < low { low = dv; }
                continue;
            }
            if low == disc[u] {
                var sz: u64 = 0;
                loop {
                    st_top -= 1;
                    let w = st[st_top] as i64;
                    disc[w] = 65535;
                    sz += 1;
                    if w == u { break; }
                }
                num_scc += 1;
                if sz > max_scc { max_scc = sz; }
            }
            if depth == 0 { break; }
            depth -= 1;
            let frame = dfs[depth];
            u = (frame & 16383) as i64;
            k = ((frame >> 14) & 3) as i64;
            let parent_low = frame >> 16;
            if parent_low < low { low = parent_low; }
        }
    }

    var vis_bits: u64[251] = [0; 251];
    vis_bits[0] = 1;
    st[0] = 0;
    var qh = 0; var qt = 1;
    var bfs_sum: u64 = 0; var depth: u64 = 0;
    while qh < qt {
        let level_end = qt;
        bfs_sum += depth * ((level_end - qh) as! u64);
        while qh < level_end {
            let base = (st[qh] as i64) * SCC_DEG; qh += 1;
            for k in SCC_DEG {
                let v = to[base + k] as i64;
                let mask = (1 as u64) << ((v & 63) as! u64);
                if (vis_bits[v >> 6] & mask) == 0 {
                    vis_bits[v >> 6] |= mask;
                    st[qt] = v as! u32; qt += 1;
                }
            }
        }
        depth += 1;
    }
    return num_scc * 1000003 + max_scc * 1009 + bfs_sum;
}

fn dispatch_case(id: i64,
                 dijk_to: const u32[:], dijk_wt: const u32[:], dijk_dist: u64[:], dijk_heap: u64[:],
                 mst_edges: const u64[:], mst_work: u64[:], mst_tmp: u64[:], scc_to: const u32[:]) -> u64 {
    if id == 0 { return bench_dijkstra_idiomatic(dijk_to, dijk_wt); }
    else if id == 1 { return bench_dijkstra_optimized(dijk_to, dijk_wt, dijk_dist, dijk_heap); }
    else if id == 2 { return bench_kruskal_idiomatic(mst_edges, mst_work); }
    else if id == 3 { return bench_kruskal_optimized(mst_edges, mst_work, mst_tmp); }
    else if id == 4 { return bench_scc_bfs_idiomatic(scc_to); }
    else { return bench_scc_bfs_optimized(scc_to); }
}

fn run_case(name: const u8[:], variant: const u8[:], id: i64,
            dijk_to: const u32[:], dijk_wt: const u32[:], dijk_dist: u64[:], dijk_heap: u64[:],
            mst_edges: const u64[:], mst_work: u64[:], mst_tmp: u64[:], scc_to: const u32[:]) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;
    let t0 = clock_ns();
    var chk = bench_black_box(dispatch_case(id, dijk_to, dijk_wt, dijk_dist, dijk_heap, mst_edges, mst_work, mst_tmp, scc_to));
    var dt = clock_ns() - t0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }
    for w in 2 {
        chk = bench_black_box(dispatch_case(id, dijk_to, dijk_wt, dijk_dist, dijk_heap, mst_edges, mst_work, mst_tmp, scc_to));
    }

    var samples: u64[>..] = [];
    for s in num_samples {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            acc = bench_black_box(dispatch_case(id, dijk_to, dijk_wt, dijk_dist, dijk_heap, mst_edges, mst_work, mst_tmp, scc_to));
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report(name, variant, chk, batch, samples);
}

fn main() {
    var dijk_to: u32[>..] = []; var dijk_wt: u32[>..] = [];
    dijk_init(dijk_to, dijk_wt);
    var dijk_dist: u64[>..] = []; dijk_dist.resize(DIJK_V, 0);
    var dijk_heap: u64[>..] = []; dijk_heap.resize(DIJK_E + 64, 0);
    var mst_edges: u64[>..] = []; mst_init(mst_edges);
    var mst_work: u64[>..] = []; mst_work.resize(MST_E, 0);
    var mst_tmp: u64[>..] = []; mst_tmp.resize(MST_E, 0);
    var scc_to: u32[>..] = []; scc_init(scc_to);

    run_case("dijkstra", "idiomatic", 0, dijk_to, dijk_wt, dijk_dist, dijk_heap, mst_edges, mst_work, mst_tmp, scc_to);
    run_case("dijkstra", "optimized", 1, dijk_to, dijk_wt, dijk_dist, dijk_heap, mst_edges, mst_work, mst_tmp, scc_to);
    run_case("kruskal_mst", "idiomatic", 2, dijk_to, dijk_wt, dijk_dist, dijk_heap, mst_edges, mst_work, mst_tmp, scc_to);
    run_case("kruskal_mst", "optimized", 3, dijk_to, dijk_wt, dijk_dist, dijk_heap, mst_edges, mst_work, mst_tmp, scc_to);
    run_case("graph_scc_bfs", "idiomatic", 4, dijk_to, dijk_wt, dijk_dist, dijk_heap, mst_edges, mst_work, mst_tmp, scc_to);
    run_case("graph_scc_bfs", "optimized", 5, dijk_to, dijk_wt, dijk_dist, dijk_heap, mst_edges, mst_work, mst_tmp, scc_to);
}

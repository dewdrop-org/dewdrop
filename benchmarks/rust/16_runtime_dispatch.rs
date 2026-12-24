#[path = "bench_common.rs"]
mod bench_common;
use bench_common::{bench_run, splitmix64_next};
use std::collections::VecDeque;

// Suite 16: Schedulers, Loop Nesting, Conjugate Gradient & Factorization
// 1. richards           (OS task scheduler simulation: struct+VecDeque dispatch vs flat SoA+bitmask scheduler)
// 2. havlak             (CFG loop-nesting forest finder: Vec<Vec>+2-pass UF vs flat CSR+path-halving UF+stamp array)
// 3. conjugate_gradient (Sparse SPD Conjugate Gradient, N=8192, 30 iters: separate passes vs fused SpMV/dot + AVX2)
// 4. factor_rho         (Factor 2000 31-bit odd ints: trial+MR+Floyd rho vs prime-wheel+Montgomery MR+Brent batched rho)

// ============================================================================
// 1. Richards (OS task scheduler simulation)
// ============================================================================
const RICHARDS_COUNT: i32 = 40000;

const R_IDLER: usize = 0;
const R_WORKER: usize = 1;
const R_HANDLER_A: usize = 2;
const R_HANDLER_B: usize = 3;
const R_DEVICE_A: usize = 4;
const R_DEVICE_B: usize = 5;

#[derive(Clone)]
struct RPacket {
    task: usize,
    is_work: bool,
    datum: usize,
    data: [u8; 4],
}

struct RTask {
    waiting: bool,
    holding: bool,
    input: VecDeque<RPacket>,
    control: i32,
    count: i32,
    destination: usize,
    work_queue: VecDeque<RPacket>,
    device_queue: VecDeque<RPacket>,
    pending: Option<RPacket>,
}

impl RTask {
    fn new() -> Self {
        Self {
            waiting: false,
            holding: false,
            input: VecDeque::new(),
            control: 0,
            count: 0,
            destination: 0,
            work_queue: VecDeque::new(),
            device_queue: VecDeque::new(),
            pending: None,
        }
    }
}

struct RSystem {
    tasks: [RTask; 6],
    current: usize,
    queued: u64,
    held: u64,
    datum_sum: u64,
}

impl RSystem {
    fn wait(&mut self) -> i32 {
        self.tasks[self.current].waiting = true;
        self.current as i32
    }

    fn hold(&mut self) -> i32 {
        self.held += 1;
        self.tasks[self.current].holding = true;
        self.current as i32 - 1
    }

    fn release(&mut self, task: usize) -> i32 {
        self.tasks[task].holding = false;
        if task > self.current { task as i32 } else { self.current as i32 }
    }

    fn send(&mut self, mut packet: RPacket) -> i32 {
        let task = packet.task;
        self.queued += 1;
        packet.task = self.current;
        let had_none = self.tasks[task].input.is_empty();
        self.tasks[task].input.push_back(packet);
        if had_none && task > self.current { task as i32 } else { self.current as i32 }
    }

    fn run(&mut self, task: usize) -> i32 {
        let packet = if self.tasks[task].waiting && !self.tasks[task].input.is_empty() {
            self.tasks[task].waiting = false;
            self.tasks[task].input.pop_front()
        } else {
            None
        };
        self.current = task;
        match task {
            R_IDLER => {
                self.tasks[task].count -= 1;
                if self.tasks[task].count == 0 {
                    self.hold()
                } else if (self.tasks[task].control & 1) == 0 {
                    self.tasks[task].control >>= 1;
                    self.release(R_DEVICE_A)
                } else {
                    self.tasks[task].control = (self.tasks[task].control >> 1) ^ 53256;
                    self.release(R_DEVICE_B)
                }
            }
            R_WORKER => {
                let Some(mut work) = packet else { return self.wait(); };
                let dest = if self.tasks[task].destination == R_HANDLER_A { R_HANDLER_B } else { R_HANDLER_A };
                self.tasks[task].destination = dest;
                work.task = dest;
                work.datum = 0;
                for i in 0..4 {
                    self.tasks[task].count = (self.tasks[task].count % 26) + 1;
                    work.data[i] = b'A' + (self.tasks[task].count as u8) - 1;
                }
                self.send(work)
            }
            R_HANDLER_A | R_HANDLER_B => {
                if let Some(p) = packet {
                    if p.is_work {
                        self.tasks[task].work_queue.push_back(p);
                    } else {
                        self.tasks[task].device_queue.push_back(p);
                    }
                }
                if self.tasks[task].work_queue.is_empty() {
                    return self.wait();
                }
                if self.tasks[task].work_queue[0].datum == 4 {
                    let work = self.tasks[task].work_queue.pop_front().unwrap();
                    return self.send(work);
                }
                let Some(mut dev) = self.tasks[task].device_queue.pop_front() else {
                    return self.wait();
                };
                let d = self.tasks[task].work_queue[0].datum;
                dev.datum = self.tasks[task].work_queue[0].data[d] as usize;
                self.tasks[task].work_queue[0].datum = d + 1;
                self.send(dev)
            }
            _ => {
                if let Some(p) = packet {
                    self.tasks[task].pending = Some(p);
                    self.hold()
                } else if let Some(p) = self.tasks[task].pending.take() {
                    self.datum_sum = self.datum_sum.wrapping_add(p.datum as u64);
                    self.send(p)
                } else {
                    self.wait()
                }
            }
        }
    }
}

fn bench_richards_idiomatic() -> u64 {
    let mut sys = RSystem {
        tasks: [
            RTask::new(), RTask::new(), RTask::new(),
            RTask::new(), RTask::new(), RTask::new(),
        ],
        current: 0,
        queued: 0,
        held: 0,
        datum_sum: 0,
    };

    sys.tasks[R_IDLER].control = 1;
    sys.tasks[R_IDLER].count = RICHARDS_COUNT;

    sys.tasks[R_WORKER].waiting = true;
    sys.tasks[R_WORKER].destination = R_HANDLER_A;
    for _ in 0..2 {
        sys.tasks[R_WORKER].input.push_back(RPacket { task: R_WORKER, is_work: true, datum: 0, data: [0; 4] });
    }

    sys.tasks[R_HANDLER_A].waiting = true;
    for _ in 0..3 {
        sys.tasks[R_HANDLER_A].input.push_back(RPacket { task: R_DEVICE_A, is_work: false, datum: 0, data: [0; 4] });
    }

    sys.tasks[R_HANDLER_B].waiting = true;
    for _ in 0..3 {
        sys.tasks[R_HANDLER_B].input.push_back(RPacket { task: R_DEVICE_B, is_work: false, datum: 0, data: [0; 4] });
    }

    sys.tasks[R_DEVICE_A].waiting = true;
    sys.tasks[R_DEVICE_B].waiting = true;

    let mut task: i32 = R_DEVICE_B as i32;
    while task >= 0 {
        let idx = task as usize;
        let t = &sys.tasks[idx];
        if t.holding || (t.waiting && t.input.is_empty()) {
            task -= 1;
        } else {
            task = sys.run(idx);
        }
    }

    (sys.queued << 32)
        ^ sys.held.wrapping_mul(2654435761)
        ^ sys.datum_sum.wrapping_mul(0x9e3779b97f4a7c15)
        ^ (sys.tasks[R_IDLER].control as u32 as u64)
}

fn bench_richards_optimized() -> u64 {
    let mut pkt_next: [i32; 8] = [1, -1, 3, 4, -1, 6, 7, -1];
    let mut pkt_task: [usize; 8] = [R_WORKER, R_WORKER, R_DEVICE_A, R_DEVICE_A, R_DEVICE_A, R_DEVICE_B, R_DEVICE_B, R_DEVICE_B];
    let pkt_work: [u32; 8] = [1, 1, 0, 0, 0, 0, 0, 0];
    let mut pkt_datum: [u32; 8] = [0; 8];
    let mut pkt_data: [u32; 8] = [0; 8];

    let mut in_head: [i32; 6] = [-1, 0, 2, 5, -1, -1];
    let mut in_tail: [i32; 6] = [-1, 1, 4, 7, -1, -1];

    let mut wk_head: [i32; 2] = [-1, -1];
    let mut wk_tail: [i32; 2] = [-1, -1];
    let mut dv_head: [i32; 2] = [-1, -1];
    let mut dv_tail: [i32; 2] = [-1, -1];
    let mut dev_pending: [i32; 2] = [-1, -1];

    let mut waiting_mask: u32 = (1 << R_WORKER) | (1 << R_HANDLER_A) | (1 << R_HANDLER_B) | (1 << R_DEVICE_A) | (1 << R_DEVICE_B);
    let mut holding_mask: u32 = 0;
    let mut runnable_mask: u32 = (1 << R_IDLER) | (1 << R_WORKER) | (1 << R_HANDLER_A) | (1 << R_HANDLER_B);

    let mut idler_control: i32 = 1;
    let mut idler_count: i32 = RICHARDS_COUNT;
    let mut worker_dest: usize = R_HANDLER_A;
    let mut worker_count: u32 = 0;

    let mut queued: u64 = 0;
    let mut held: u64 = 0;
    let mut datum_sum: u64 = 0;

    while runnable_mask != 0 {
        let cur = (31 - runnable_mask.leading_zeros()) as usize;
        let bit = 1u32 << cur;
        let mut pkt: i32 = -1;
        if (waiting_mask & bit) != 0 && in_head[cur] >= 0 {
            pkt = in_head[cur];
            let nxt = pkt_next[pkt as usize];
            in_head[cur] = nxt;
            if nxt < 0 { in_tail[cur] = -1; }
            waiting_mask &= !bit;
        }

        let mut send_pkt: i32 = -1;
        if cur == R_IDLER {
            idler_count -= 1;
            if idler_count == 0 {
                held += 1;
                holding_mask |= bit;
                runnable_mask &= !bit;
            } else {
                let rel = if (idler_control & 1) == 0 {
                    idler_control >>= 1;
                    R_DEVICE_A
                } else {
                    idler_control = (idler_control >> 1) ^ 53256;
                    R_DEVICE_B
                };
                let rbit = 1u32 << rel;
                holding_mask &= !rbit;
                if (waiting_mask & rbit) == 0 || in_head[rel] >= 0 {
                    runnable_mask |= rbit;
                }
            }
        } else if cur == R_WORKER {
            if pkt < 0 {
                waiting_mask |= bit;
                if in_head[cur] < 0 { runnable_mask &= !bit; }
            } else {
                let p = pkt as usize;
                worker_dest = if worker_dest == R_HANDLER_A { R_HANDLER_B } else { R_HANDLER_A };
                pkt_task[p] = worker_dest;
                pkt_datum[p] = 0;
                let mut packed: u32 = 0;
                let mut c = worker_count;
                c = if c == 26 { 1 } else { c + 1 }; packed |= (b'A' as u32) + c - 1;
                c = if c == 26 { 1 } else { c + 1 }; packed |= ((b'A' as u32) + c - 1) << 8;
                c = if c == 26 { 1 } else { c + 1 }; packed |= ((b'A' as u32) + c - 1) << 16;
                c = if c == 26 { 1 } else { c + 1 }; packed |= ((b'A' as u32) + c - 1) << 24;
                worker_count = c;
                pkt_data[p] = packed;
                send_pkt = pkt;
            }
        } else if cur <= R_HANDLER_B {
            let h = cur - R_HANDLER_A;
            if pkt >= 0 {
                let p = pkt as usize;
                pkt_next[p] = -1;
                if pkt_work[p] != 0 {
                    if wk_head[h] < 0 { wk_head[h] = pkt; wk_tail[h] = pkt; }
                    else { pkt_next[wk_tail[h] as usize] = pkt; wk_tail[h] = pkt; }
                } else {
                    if dv_head[h] < 0 { dv_head[h] = pkt; dv_tail[h] = pkt; }
                    else { pkt_next[dv_tail[h] as usize] = pkt; dv_tail[h] = pkt; }
                }
            }
            let wk = wk_head[h];
            if wk < 0 {
                waiting_mask |= bit;
                if in_head[cur] < 0 { runnable_mask &= !bit; }
            } else if pkt_datum[wk as usize] == 4 {
                let wn = pkt_next[wk as usize];
                wk_head[h] = wn;
                if wn < 0 { wk_tail[h] = -1; }
                send_pkt = wk;
            } else {
                let dv = dv_head[h];
                if dv < 0 {
                    waiting_mask |= bit;
                    if in_head[cur] < 0 { runnable_mask &= !bit; }
                } else {
                    let dn = pkt_next[dv as usize];
                    dv_head[h] = dn;
                    if dn < 0 { dv_tail[h] = -1; }
                    let wku = wk as usize;
                    let d = pkt_datum[wku];
                    pkt_datum[dv as usize] = (pkt_data[wku] >> (d << 3)) & 255;
                    pkt_datum[wku] = d + 1;
                    send_pkt = dv;
                }
            }
        } else {
            let d = cur - R_DEVICE_A;
            if pkt >= 0 {
                dev_pending[d] = pkt;
                held += 1;
                holding_mask |= bit;
                runnable_mask &= !bit;
            } else if dev_pending[d] < 0 {
                waiting_mask |= bit;
                if in_head[cur] < 0 { runnable_mask &= !bit; }
            } else {
                send_pkt = dev_pending[d];
                dev_pending[d] = -1;
                datum_sum = datum_sum.wrapping_add(pkt_datum[send_pkt as usize] as u64);
            }
        }

        if send_pkt >= 0 {
            let sp = send_pkt as usize;
            let dst = pkt_task[sp];
            queued += 1;
            pkt_task[sp] = cur;
            pkt_next[sp] = -1;
            if in_head[dst] < 0 {
                in_head[dst] = send_pkt;
                in_tail[dst] = send_pkt;
                let dbit = 1u32 << dst;
                if (holding_mask & dbit) == 0 { runnable_mask |= dbit; }
            } else {
                pkt_next[in_tail[dst] as usize] = send_pkt;
                in_tail[dst] = send_pkt;
            }
        }
    }

    (queued << 32)
        ^ held.wrapping_mul(2654435761)
        ^ datum_sum.wrapping_mul(0x9e3779b97f4a7c15)
        ^ (idler_control as u32 as u64)
}

// ============================================================================
// 2. Havlak (CFG loop-nesting forest finder)
// ============================================================================
const HAVLAK_OUTER_LOOPS: usize = 30;
const HAVLAK_GRAPHS: usize = 6;

const BASE_LOOP: [(usize, usize); 15] = [
    (0, 1), (1, 2), (1, 3), (2, 4), (3, 4), (4, 5), (5, 6), (5, 7),
    (6, 8), (7, 8), (8, 9), (8, 5), (4, 1), (9, 0), (9, 10),
];

struct HGraph {
    count: usize,
    succ: Vec<Vec<usize>>,
    pred: Vec<Vec<usize>>,
    succ_off: Vec<usize>,
    succ_adj: Vec<usize>,
    pred_off: Vec<usize>,
    pred_adj: Vec<usize>,
}

struct HavlakScratch {
    number: Vec<i32>,
    order: Vec<usize>,
    last: Vec<usize>,
    stk_node: Vec<usize>,
    stk_idx: Vec<usize>,
    back_cnt: Vec<usize>,
    other_cnt: Vec<usize>,
    back_off: Vec<usize>,
    other_off: Vec<usize>,
    back_adj: Vec<usize>,
    other_adj: Vec<usize>,
    parent: Vec<usize>,
    header: Vec<usize>,
    pooled_stamp: Vec<u32>,
    is_hdr_stamp: Vec<u32>,
    pool: Vec<usize>,
    depth: Vec<usize>,
    stamp: u32,
}

fn havlak_nest(links: &mut Vec<(usize, usize)>, rng: &mut u64, mut at: usize, depth: usize) -> usize {
    let top = at;
    at += 1;
    links.push((top, at));
    let children = 1 + (splitmix64_next(rng) % 6) as usize;
    for _ in 0..children {
        if (splitmix64_next(rng) % 4) == 0 && depth < 5 {
            at = havlak_nest(links, rng, at, depth + 1);
        } else {
            for &(u, v) in &BASE_LOOP {
                links.push((at + u, at + v));
            }
            at += 10;
        }
    }
    links.push((at, at + 1));
    links.push((at, top));
    at + 1
}

fn havlak_make() -> (Vec<HGraph>, HavlakScratch) {
    let mut rng = 0u64;
    let mut graphs = Vec::with_capacity(HAVLAK_GRAPHS);
    let mut max_nodes = 0usize;
    let mut max_edges = 0usize;
    let mut links = Vec::new();

    for _ in 0..HAVLAK_GRAPHS {
        links.clear();
        links.push((0, 2));
        let mut at = 2usize;
        for _ in 0..HAVLAK_OUTER_LOOPS {
            at = havlak_nest(&mut links, &mut rng, at, 1);
        }
        links.push((at, 1));

        let n = at + 1;
        let m = links.len();
        max_nodes = max_nodes.max(n);
        max_edges = max_edges.max(m);

        let mut succ = vec![Vec::new(); n];
        let mut pred = vec![Vec::new(); n];
        for &(u, v) in &links {
            succ[u].push(v);
            pred[v].push(u);
        }

        let mut succ_off = vec![0usize; n + 1];
        let mut pred_off = vec![0usize; n + 1];
        for u in 0..n {
            succ_off[u + 1] = succ_off[u] + succ[u].len();
            pred_off[u + 1] = pred_off[u] + pred[u].len();
        }
        let mut succ_adj = vec![0usize; m];
        let mut pred_adj = vec![0usize; m];
        for u in 0..n {
            let so = succ_off[u];
            for (k, &v) in succ[u].iter().enumerate() { succ_adj[so + k] = v; }
            let po = pred_off[u];
            for (k, &v) in pred[u].iter().enumerate() { pred_adj[po + k] = v; }
        }
        graphs.push(HGraph { count: n, succ, pred, succ_off, succ_adj, pred_off, pred_adj });
    }

    let scratch = HavlakScratch {
        number: vec![-1; max_nodes],
        order: vec![0; max_nodes],
        last: vec![0; max_nodes],
        stk_node: vec![0; max_nodes],
        stk_idx: vec![0; max_nodes],
        back_cnt: vec![0; max_nodes],
        other_cnt: vec![0; max_nodes],
        back_off: vec![0; max_nodes + 1],
        other_off: vec![0; max_nodes + 1],
        back_adj: vec![0; max_edges],
        other_adj: vec![0; max_edges],
        parent: vec![0; max_nodes],
        header: vec![0; max_nodes],
        pooled_stamp: vec![0; max_nodes],
        is_hdr_stamp: vec![0; max_nodes],
        pool: vec![0; max_nodes],
        depth: vec![0; max_nodes],
        stamp: 1,
    };
    (graphs, scratch)
}

#[inline(always)]
fn havlak_find_2pass(parent: &mut [usize], mut x: usize) -> usize {
    let mut r = x;
    while parent[r] != r { r = parent[r]; }
    while parent[x] != r {
        let nxt = parent[x];
        parent[x] = r;
        x = nxt;
    }
    r
}

fn bench_havlak_idiomatic(graphs: &[HGraph]) -> u64 {
    let mut total_loops = 0u64;
    let mut total_depths = 0u64;

    for gr in graphs {
        let count = gr.count;
        let mut number = vec![-1i32; count];
        let mut order = vec![0usize; count];
        let mut last = vec![0usize; count];
        let mut stk_node = vec![0usize; count];
        let mut stk_idx = vec![0usize; count];

        number[0] = 0;
        order[0] = 0;
        let mut numbered = 1usize;
        stk_node[0] = 0;
        stk_idx[0] = 0;
        let mut sp = 1usize;
        while sp > 0 {
            let u = stk_node[sp - 1];
            let ei = stk_idx[sp - 1];
            if ei < gr.succ[u].len() {
                stk_idx[sp - 1] = ei + 1;
                let nxt = gr.succ[u][ei];
                if number[nxt] < 0 {
                    let here = numbered;
                    numbered += 1;
                    number[nxt] = here as i32;
                    order[here] = nxt;
                    stk_node[sp] = nxt;
                    stk_idx[sp] = 0;
                    sp += 1;
                }
            } else {
                last[number[u] as usize] = numbered - 1;
                sp -= 1;
            }
        }

        let mut back = vec![Vec::new(); count];
        let mut other = vec![Vec::new(); count];
        for w in 0..count {
            let lw = last[w];
            for &p in &gr.pred[order[w]] {
                let v = number[p] as usize;
                if w <= v && v <= lw { back[w].push(v); }
                else { other[w].push(v); }
            }
        }

        let mut parent: Vec<usize> = (0..count).collect();
        let mut header: Vec<usize> = (0..count).collect();
        let mut pooled = vec![false; count];
        let mut is_header = vec![false; count];

        for w in (0..count).rev() {
            let mut pool = Vec::new();
            let lw = last[w];
            for &v in &back[w] {
                if v == w {
                    is_header[w] = true;
                    continue;
                }
                let x = havlak_find_2pass(&mut parent, v);
                if !pooled[x] {
                    pooled[x] = true;
                    pool.push(x);
                }
            }
            let mut i = 0;
            while i < pool.len() {
                let px = pool[i];
                for &ov in &other[px] {
                    let y = havlak_find_2pass(&mut parent, ov);
                    if y != w && w <= y && y <= lw && !pooled[y] {
                        pooled[y] = true;
                        pool.push(y);
                    }
                }
                i += 1;
            }
            if !pool.is_empty() { is_header[w] = true; }
            for x in pool {
                parent[x] = w;
                header[x] = w;
            }
        }

        let mut depth = vec![0usize; count];
        for w in 0..count {
            depth[w] = if header[w] == w { 1 } else { depth[header[w]] + 1 };
            if is_header[w] {
                total_loops += 1;
                total_depths += depth[w] as u64;
            }
        }
    }
    (total_loops << 32) ^ total_depths.wrapping_mul(2654435761)
}

#[inline(always)]
unsafe fn havlak_find_halving(parent: *mut usize, mut x: usize) -> usize {
    while *parent.add(x) != x {
        let p = *parent.add(x);
        let gp = *parent.add(p);
        *parent.add(x) = gp;
        x = gp;
    }
    x
}

fn bench_havlak_optimized(graphs: &[HGraph], s: &mut HavlakScratch) -> u64 {
    let mut total_loops = 0u64;
    let mut total_depths = 0u64;

    unsafe {
        let number = s.number.as_mut_ptr();
        let order = s.order.as_mut_ptr();
        let last = s.last.as_mut_ptr();
        let stk_node = s.stk_node.as_mut_ptr();
        let stk_idx = s.stk_idx.as_mut_ptr();
        let back_cnt = s.back_cnt.as_mut_ptr();
        let other_cnt = s.other_cnt.as_mut_ptr();
        let back_off = s.back_off.as_mut_ptr();
        let other_off = s.other_off.as_mut_ptr();
        let back_adj = s.back_adj.as_mut_ptr();
        let other_adj = s.other_adj.as_mut_ptr();
        let parent = s.parent.as_mut_ptr();
        let header = s.header.as_mut_ptr();
        let pooled_stamp = s.pooled_stamp.as_mut_ptr();
        let is_hdr_stamp = s.is_hdr_stamp.as_mut_ptr();
        let pool = s.pool.as_mut_ptr();
        let depth = s.depth.as_mut_ptr();

        for gr in graphs {
            let count = gr.count;
            let succ_off = gr.succ_off.as_ptr();
            let succ_adj = gr.succ_adj.as_ptr();
            let pred_off = gr.pred_off.as_ptr();
            let pred_adj = gr.pred_adj.as_ptr();

            s.stamp = s.stamp.wrapping_add(1);
            if s.stamp == 0 {
                s.pooled_stamp.fill(0);
                s.is_hdr_stamp.fill(0);
                s.stamp = 1;
            }
            let stamp = s.stamp;

            for i in 0..count { *number.add(i) = -1; }

            *number.add(0) = 0;
            *order.add(0) = 0;
            let mut numbered = 1usize;
            *stk_node.add(0) = 0;
            *stk_idx.add(0) = *succ_off.add(0);
            let mut sp = 1usize;
            while sp > 0 {
                let u = *stk_node.add(sp - 1);
                let ei = *stk_idx.add(sp - 1);
                let end = *succ_off.add(u + 1);
                if ei < end {
                    *stk_idx.add(sp - 1) = ei + 1;
                    let nxt = *succ_adj.add(ei);
                    if *number.add(nxt) < 0 {
                        let here = numbered;
                        numbered += 1;
                        *number.add(nxt) = here as i32;
                        *order.add(here) = nxt;
                        *stk_node.add(sp) = nxt;
                        *stk_idx.add(sp) = *succ_off.add(nxt);
                        sp += 1;
                    }
                } else {
                    *last.add(*number.add(u) as usize) = numbered - 1;
                    sp -= 1;
                }
            }

            let mut b_sum = 0usize;
            let mut o_sum = 0usize;
            for w in 0..count {
                *back_off.add(w) = b_sum;
                *other_off.add(w) = o_sum;
                let u = *order.add(w);
                let ps = *pred_off.add(u);
                let pe = *pred_off.add(u + 1);
                let lw = *last.add(w);
                let mut bc = 0usize;
                let mut oc = 0usize;
                for k in ps..pe {
                    let v = *number.add(*pred_adj.add(k)) as usize;
                    if v >= w && v <= lw { bc += 1; } else { oc += 1; }
                }
                *back_cnt.add(w) = b_sum;
                *other_cnt.add(w) = o_sum;
                b_sum += bc;
                o_sum += oc;
            }
            *back_off.add(count) = b_sum;
            *other_off.add(count) = o_sum;

            for w in 0..count {
                let u = *order.add(w);
                let ps = *pred_off.add(u);
                let pe = *pred_off.add(u + 1);
                let lw = *last.add(w);
                let mut bi = *back_cnt.add(w);
                let mut oi = *other_cnt.add(w);
                for k in ps..pe {
                    let v = *number.add(*pred_adj.add(k)) as usize;
                    if v >= w && v <= lw {
                        *back_adj.add(bi) = v;
                        bi += 1;
                    } else {
                        *other_adj.add(oi) = v;
                        oi += 1;
                    }
                }
            }

            for w in 0..count {
                *parent.add(w) = w;
                *header.add(w) = w;
            }

            for w in (0..count).rev() {
                let bs = *back_off.add(w);
                let be = *back_off.add(w + 1);
                if bs == be { continue; }
                let lw = *last.add(w);
                let mut pool_len = 0usize;
                for k in bs..be {
                    let v = *back_adj.add(k);
                    if v == w {
                        *is_hdr_stamp.add(w) = stamp;
                        continue;
                    }
                    let x = havlak_find_halving(parent, v);
                    if *pooled_stamp.add(x) != stamp {
                        *pooled_stamp.add(x) = stamp;
                        *pool.add(pool_len) = x;
                        pool_len += 1;
                    }
                }
                let mut i = 0usize;
                while i < pool_len {
                    let px = *pool.add(i);
                    let os = *other_off.add(px);
                    let oe = *other_off.add(px + 1);
                    for k in os..oe {
                        let y = havlak_find_halving(parent, *other_adj.add(k));
                        if y != w && y >= w && y <= lw && *pooled_stamp.add(y) != stamp {
                            *pooled_stamp.add(y) = stamp;
                            *pool.add(pool_len) = y;
                            pool_len += 1;
                        }
                    }
                    i += 1;
                }
                if pool_len > 0 { *is_hdr_stamp.add(w) = stamp; }
                for i in 0..pool_len {
                    let x = *pool.add(i);
                    *parent.add(x) = w;
                    *header.add(x) = w;
                }
            }

            for w in 0..count {
                let hw = *header.add(w);
                let dw = if hw == w { 1 } else { *depth.add(hw) + 1 };
                *depth.add(w) = dw;
                if *is_hdr_stamp.add(w) == stamp {
                    total_loops += 1;
                    total_depths += dw as u64;
                }
            }
        }
    }
    (total_loops << 32) ^ total_depths.wrapping_mul(2654435761)
}

// ============================================================================
// 3. Conjugate Gradient (Sparse SPD system, N=8192, 30 iterations)
// ============================================================================
const CG_N: usize = 8192;
const CG_MASK: u64 = 8191;
const CG_EDGES_GEN: usize = 4 * CG_N;
const CG_ITERS: usize = 30;

struct CgData {
    starts: Vec<u32>,
    cols: Vec<u32>,
    vals: Vec<f64>,
    b: Vec<f64>,
}

struct CgWork {
    x: Vec<f64>,
    r: Vec<f64>,
    p: Vec<f64>,
    q: Vec<f64>,
}

fn cg_make() -> (CgData, CgWork) {
    let mut seed = 0u64;
    let inv2_52 = 1.0f64 / 4503599627370496.0f64;
    let mut ef = Vec::with_capacity(CG_EDGES_GEN);
    let mut et = Vec::with_capacity(CG_EDGES_GEN);
    let mut ew = Vec::with_capacity(CG_EDGES_GEN);

    for _ in 0..CG_EDGES_GEN {
        let i = (splitmix64_next(&mut seed) & CG_MASK) as u32;
        let j = (splitmix64_next(&mut seed) & CG_MASK) as u32;
        let w = (splitmix64_next(&mut seed) >> 12) as f64 * inv2_52;
        if i != j {
            ef.push(i);
            et.push(j);
            ew.push(w);
        }
    }

    let mut starts = vec![0u32; CG_N + 1];
    for i in 0..CG_N { starts[i + 1] = 1; }
    for k in 0..ef.len() {
        starts[ef[k] as usize + 1] += 1;
        starts[et[k] as usize + 1] += 1;
    }
    for i in 0..CG_N { starts[i + 1] += starts[i]; }

    let nnz = starts[CG_N] as usize;
    let mut cols = vec![0u32; nnz];
    let mut vals = vec![0.0f64; nnz];
    let mut filled: Vec<usize> = (0..CG_N).map(|i| starts[i] as usize + 1).collect();

    for k in 0..ef.len() {
        let u = ef[k] as usize;
        let v = et[k] as usize;
        let w = ew[k];
        cols[filled[u]] = v as u32;
        vals[filled[u]] = -w;
        filled[u] += 1;
        cols[filled[v]] = u as u32;
        vals[filled[v]] = -w;
        filled[v] += 1;
    }

    for i in 0..CG_N {
        let mut sum = 0.0f64;
        for k in (starts[i] as usize + 1)..(starts[i + 1] as usize) {
            sum -= vals[k];
        }
        cols[starts[i] as usize] = i as u32;
        vals[starts[i] as usize] = 1.0 + sum;
    }

    let mut b = vec![0.0f64; CG_N];
    for i in 0..CG_N {
        b[i] = (splitmix64_next(&mut seed) >> 12) as f64 * inv2_52;
    }

    let work = CgWork {
        x: vec![0.0f64; CG_N],
        r: vec![0.0f64; CG_N],
        p: vec![0.0f64; CG_N],
        q: vec![0.0f64; CG_N],
    };
    (CgData { starts, cols, vals, b }, work)
}

fn cg_spmv(d: &CgData, p: &[f64], q: &mut [f64]) {
    for i in 0..CG_N {
        let s = d.starts[i] as usize;
        let e = d.starts[i + 1] as usize;
        let mut sum = 0.0f64;
        for k in s..e {
            sum += d.vals[k] * p[d.cols[k] as usize];
        }
        q[i] = sum;
    }
}

fn cg_dot(u: &[f64], v: &[f64]) -> f64 {
    let mut sum = 0.0f64;
    for i in 0..CG_N {
        sum += u[i] * v[i];
    }
    sum
}

fn bench_cg_idiomatic(d: &CgData) -> u64 {
    let mut x = vec![0.0f64; CG_N];
    let mut r = d.b.clone();
    let mut p = d.b.clone();
    let mut q = vec![0.0f64; CG_N];

    let mut rr = cg_dot(&r, &r);
    for _ in 0..CG_ITERS {
        cg_spmv(d, &p, &mut q);
        let pq = cg_dot(&p, &q);
        let alpha = rr / pq;
        for i in 0..CG_N { x[i] += alpha * p[i]; }
        for i in 0..CG_N { r[i] -= alpha * q[i]; }
        let next_rr = cg_dot(&r, &r);
        let beta = next_rr / rr;
        for i in 0..CG_N { p[i] = r[i] + beta * p[i]; }
        rr = next_rr;
    }

    let mut sum_x = 0.0f64;
    for i in 0..CG_N { sum_x += x[i]; }
    let r_chk = (rr.sqrt() * 1_000_000.0).round() as i64 as u64;
    let s_chk = (sum_x.abs() * 1_000_000.0).round() as i64 as u64;
    (r_chk << 32) ^ s_chk.wrapping_mul(2654435761)
}

#[cfg(target_arch = "x86_64")]
#[inline(always)]
unsafe fn cg_hsum256(v: std::arch::x86_64::__m256d) -> f64 {
    use std::arch::x86_64::*;
    let lo = _mm256_castpd256_pd128(v);
    let hi = _mm256_extractf128_pd(v, 1);
    let s = _mm_add_pd(lo, hi);
    _mm_cvtsd_f64(_mm_add_sd(s, _mm_unpackhi_pd(s, s)))
}

fn bench_cg_optimized(d: &CgData, w: &mut CgWork) -> u64 {
    let mut rr: f64;
    unsafe {
        let xp = w.x.as_mut_ptr();
        let rp = w.r.as_mut_ptr();
        let pp = w.p.as_mut_ptr();
        let qp = w.q.as_mut_ptr();
        let sp = d.starts.as_ptr();
        let cp = d.cols.as_ptr();
        let vp = d.vals.as_ptr();
        let bp = d.b.as_ptr();

        #[cfg(target_arch = "x86_64")]
        {
            use std::arch::x86_64::*;
            let mut vrr = _mm256_setzero_pd();
            let vzero = _mm256_setzero_pd();
            let mut i = 0usize;
            while i < CG_N {
                let vb = _mm256_loadu_pd(bp.add(i));
                _mm256_storeu_pd(xp.add(i), vzero);
                _mm256_storeu_pd(rp.add(i), vb);
                _mm256_storeu_pd(pp.add(i), vb);
                vrr = _mm256_fmadd_pd(vb, vb, vrr);
                i += 4;
            }
            rr = cg_hsum256(vrr);
        }
        #[cfg(target_arch = "aarch64")]
        {
            use std::arch::aarch64::*;
            let mut vrr0 = vdupq_n_f64(0.0);
            let mut vrr1 = vdupq_n_f64(0.0);
            let vzero = vdupq_n_f64(0.0);
            let mut i = 0usize;
            while i < CG_N {
                let vb0 = vld1q_f64(bp.add(i));
                let vb1 = vld1q_f64(bp.add(i + 2));
                vst1q_f64(xp.add(i), vzero);
                vst1q_f64(xp.add(i + 2), vzero);
                vst1q_f64(rp.add(i), vb0);
                vst1q_f64(rp.add(i + 2), vb1);
                vst1q_f64(pp.add(i), vb0);
                vst1q_f64(pp.add(i + 2), vb1);
                vrr0 = vfmaq_f64(vrr0, vb0, vb0);
                vrr1 = vfmaq_f64(vrr1, vb1, vb1);
                i += 4;
            }
            rr = vaddvq_f64(vaddq_f64(vrr0, vrr1));
        }
        #[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
        {
            let (mut rr0, mut rr1, mut rr2, mut rr3) = (0.0, 0.0, 0.0, 0.0);
            let mut i = 0usize;
            while i < CG_N {
                let (b0, b1, b2, b3) = (*bp.add(i), *bp.add(i + 1), *bp.add(i + 2), *bp.add(i + 3));
                *xp.add(i) = 0.0; *xp.add(i + 1) = 0.0; *xp.add(i + 2) = 0.0; *xp.add(i + 3) = 0.0;
                *rp.add(i) = b0;  *rp.add(i + 1) = b1;  *rp.add(i + 2) = b2;  *rp.add(i + 3) = b3;
                *pp.add(i) = b0;  *pp.add(i + 1) = b1;  *pp.add(i + 2) = b2;  *pp.add(i + 3) = b3;
                rr0 += b0 * b0; rr1 += b1 * b1; rr2 += b2 * b2; rr3 += b3 * b3;
                i += 4;
            }
            rr = (rr0 + rr1) + (rr2 + rr3);
        }

        for _ in 0..CG_ITERS {
            let mut pq0 = 0.0f64;
            let mut pq1 = 0.0f64;
            let mut row_start = *sp.add(0) as usize;
            for i in 0..CG_N {
                let mut k = row_start;
                let end = *sp.add(i + 1) as usize;
                row_start = end;
                let mut s0 = 0.0f64;
                let mut s1 = 0.0f64;
                while k + 1 < end {
                    s0 += *vp.add(k) * *pp.add(*cp.add(k) as usize);
                    s1 += *vp.add(k + 1) * *pp.add(*cp.add(k + 1) as usize);
                    k += 2;
                }
                if k < end {
                    s0 += *vp.add(k) * *pp.add(*cp.add(k) as usize);
                }
                let qi = s0 + s1;
                *qp.add(i) = qi;
                if (i & 1) == 0 { pq0 += *pp.add(i) * qi; } else { pq1 += *pp.add(i) * qi; }
            }
            let alpha = rr / (pq0 + pq1);

            let next_rr: f64;
            #[cfg(target_arch = "x86_64")]
            {
                use std::arch::x86_64::*;
                let va = _mm256_set1_pd(alpha);
                let vna = _mm256_set1_pd(-alpha);
                let mut vnrr0 = _mm256_setzero_pd();
                let mut vnrr1 = _mm256_setzero_pd();
                let mut i = 0usize;
                while i < CG_N {
                    let vx0 = _mm256_fmadd_pd(va, _mm256_loadu_pd(pp.add(i)), _mm256_loadu_pd(xp.add(i)));
                    let vr0 = _mm256_fmadd_pd(vna, _mm256_loadu_pd(qp.add(i)), _mm256_loadu_pd(rp.add(i)));
                    _mm256_storeu_pd(xp.add(i), vx0);
                    _mm256_storeu_pd(rp.add(i), vr0);
                    vnrr0 = _mm256_fmadd_pd(vr0, vr0, vnrr0);

                    let vx1 = _mm256_fmadd_pd(va, _mm256_loadu_pd(pp.add(i + 4)), _mm256_loadu_pd(xp.add(i + 4)));
                    let vr1 = _mm256_fmadd_pd(vna, _mm256_loadu_pd(qp.add(i + 4)), _mm256_loadu_pd(rp.add(i + 4)));
                    _mm256_storeu_pd(xp.add(i + 4), vx1);
                    _mm256_storeu_pd(rp.add(i + 4), vr1);
                    vnrr1 = _mm256_fmadd_pd(vr1, vr1, vnrr1);
                    i += 8;
                }
                next_rr = cg_hsum256(_mm256_add_pd(vnrr0, vnrr1));

                let beta = next_rr / rr;
                let vb = _mm256_set1_pd(beta);
                let mut i = 0usize;
                while i < CG_N {
                    _mm256_storeu_pd(pp.add(i), _mm256_fmadd_pd(vb, _mm256_loadu_pd(pp.add(i)), _mm256_loadu_pd(rp.add(i))));
                    _mm256_storeu_pd(pp.add(i + 4), _mm256_fmadd_pd(vb, _mm256_loadu_pd(pp.add(i + 4)), _mm256_loadu_pd(rp.add(i + 4))));
                    i += 8;
                }
            }
            #[cfg(target_arch = "aarch64")]
            {
                use std::arch::aarch64::*;
                let va = vdupq_n_f64(alpha);
                let mut vnrr0 = vdupq_n_f64(0.0);
                let mut vnrr1 = vdupq_n_f64(0.0);
                let mut vnrr2 = vdupq_n_f64(0.0);
                let mut vnrr3 = vdupq_n_f64(0.0);
                let mut i = 0usize;
                while i < CG_N {
                    let vx0 = vfmaq_f64(vld1q_f64(xp.add(i)), va, vld1q_f64(pp.add(i)));
                    let vr0 = vfmsq_f64(vld1q_f64(rp.add(i)), va, vld1q_f64(qp.add(i)));
                    vst1q_f64(xp.add(i), vx0);
                    vst1q_f64(rp.add(i), vr0);
                    vnrr0 = vfmaq_f64(vnrr0, vr0, vr0);

                    let vx1 = vfmaq_f64(vld1q_f64(xp.add(i + 2)), va, vld1q_f64(pp.add(i + 2)));
                    let vr1 = vfmsq_f64(vld1q_f64(rp.add(i + 2)), va, vld1q_f64(qp.add(i + 2)));
                    vst1q_f64(xp.add(i + 2), vx1);
                    vst1q_f64(rp.add(i + 2), vr1);
                    vnrr1 = vfmaq_f64(vnrr1, vr1, vr1);

                    let vx2 = vfmaq_f64(vld1q_f64(xp.add(i + 4)), va, vld1q_f64(pp.add(i + 4)));
                    let vr2 = vfmsq_f64(vld1q_f64(rp.add(i + 4)), va, vld1q_f64(qp.add(i + 4)));
                    vst1q_f64(xp.add(i + 4), vx2);
                    vst1q_f64(rp.add(i + 4), vr2);
                    vnrr2 = vfmaq_f64(vnrr2, vr2, vr2);

                    let vx3 = vfmaq_f64(vld1q_f64(xp.add(i + 6)), va, vld1q_f64(pp.add(i + 6)));
                    let vr3 = vfmsq_f64(vld1q_f64(rp.add(i + 6)), va, vld1q_f64(qp.add(i + 6)));
                    vst1q_f64(xp.add(i + 6), vx3);
                    vst1q_f64(rp.add(i + 6), vr3);
                    vnrr3 = vfmaq_f64(vnrr3, vr3, vr3);
                    i += 8;
                }
                next_rr = vaddvq_f64(vaddq_f64(vaddq_f64(vnrr0, vnrr1), vaddq_f64(vnrr2, vnrr3)));

                let beta = next_rr / rr;
                let vb = vdupq_n_f64(beta);
                let mut i = 0usize;
                while i < CG_N {
                    vst1q_f64(pp.add(i), vfmaq_f64(vld1q_f64(rp.add(i)), vb, vld1q_f64(pp.add(i))));
                    vst1q_f64(pp.add(i + 2), vfmaq_f64(vld1q_f64(rp.add(i + 2)), vb, vld1q_f64(pp.add(i + 2))));
                    vst1q_f64(pp.add(i + 4), vfmaq_f64(vld1q_f64(rp.add(i + 4)), vb, vld1q_f64(pp.add(i + 4))));
                    vst1q_f64(pp.add(i + 6), vfmaq_f64(vld1q_f64(rp.add(i + 6)), vb, vld1q_f64(pp.add(i + 6))));
                    i += 8;
                }
            }
            #[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
            {
                let (mut nr0, mut nr1, mut nr2, mut nr3) = (0.0, 0.0, 0.0, 0.0);
                let mut i = 0usize;
                while i < CG_N {
                    let r0 = *rp.add(i) - alpha * *qp.add(i);
                    let r1 = *rp.add(i + 1) - alpha * *qp.add(i + 1);
                    let r2 = *rp.add(i + 2) - alpha * *qp.add(i + 2);
                    let r3 = *rp.add(i + 3) - alpha * *qp.add(i + 3);
                    *xp.add(i) += alpha * *pp.add(i);
                    *xp.add(i + 1) += alpha * *pp.add(i + 1);
                    *xp.add(i + 2) += alpha * *pp.add(i + 2);
                    *xp.add(i + 3) += alpha * *pp.add(i + 3);
                    *rp.add(i) = r0; *rp.add(i + 1) = r1; *rp.add(i + 2) = r2; *rp.add(i + 3) = r3;
                    nr0 += r0 * r0; nr1 += r1 * r1; nr2 += r2 * r2; nr3 += r3 * r3;
                    i += 4;
                }
                next_rr = (nr0 + nr1) + (nr2 + nr3);
                let beta = next_rr / rr;
                let mut i = 0usize;
                while i < CG_N {
                    *pp.add(i) = *rp.add(i) + beta * *pp.add(i);
                    *pp.add(i + 1) = *rp.add(i + 1) + beta * *pp.add(i + 1);
                    *pp.add(i + 2) = *rp.add(i + 2) + beta * *pp.add(i + 2);
                    *pp.add(i + 3) = *rp.add(i + 3) + beta * *pp.add(i + 3);
                    i += 4;
                }
            }
            rr = next_rr;
        }
    }

    let (mut s0, mut s1, mut s2, mut s3) = (0.0f64, 0.0f64, 0.0f64, 0.0f64);
    let mut i = 0usize;
    while i < CG_N {
        s0 += w.x[i]; s1 += w.x[i + 1]; s2 += w.x[i + 2]; s3 += w.x[i + 3];
        i += 4;
    }
    let sum_x = (s0 + s1) + (s2 + s3);
    let r_chk = (rr.sqrt() * 1_000_000.0).round() as i64 as u64;
    let s_chk = (sum_x.abs() * 1_000_000.0).round() as i64 as u64;
    (r_chk << 32) ^ s_chk.wrapping_mul(2654435761)
}

// ============================================================================
// 4. Factor Rho (Factor 2000 deterministic 31-bit odd integers)
// ============================================================================
const FACTOR_N: usize = 2000;

fn factor_make() -> Vec<u32> {
    let mut seed = 0u64;
    let mut nums = Vec::with_capacity(FACTOR_N);
    for _ in 0..FACTOR_N {
        let r = splitmix64_next(&mut seed);
        nums.push(((r >> 33) | (1u64 << 30) | 1u64) as u32);
    }
    nums
}

fn factor_pow_mod(mut base: u64, mut exp: u64, m: u64) -> u64 {
    let mut res = 1u64;
    base %= m;
    while exp > 0 {
        if (exp & 1) != 0 { res = (res * base) % m; }
        base = (base * base) % m;
        exp >>= 1;
    }
    res
}

fn factor_gcd_euclid(mut a: u64, mut b: u64) -> u64 {
    while b != 0 {
        let r = a % b;
        a = b;
        b = r;
    }
    a
}

fn factor_is_prime_idiom(m: u64) -> bool {
    if m < 2 { return false; }
    let mut d = m - 1;
    let mut s = 0u32;
    while (d & 1) == 0 { d >>= 1; s += 1; }
    for &a in &[2u64, 7, 61] {
        if a >= m { continue; }
        let mut x = factor_pow_mod(a, d, m);
        if x == 1 || x == m - 1 { continue; }
        let mut comp = true;
        for _ in 1..s {
            x = (x * x) % m;
            if x == m - 1 { comp = false; break; }
        }
        if comp { return false; }
    }
    true
}

fn factor_rho_floyd(m: u64) -> u64 {
    let mut c = 1u64;
    loop {
        let mut x = 2u64;
        let mut y = 2u64;
        let mut d = 1u64;
        while d == 1 {
            x = (x * x + c) % m;
            y = (y * y + c) % m;
            y = (y * y + c) % m;
            let diff = if x > y { x - y } else { y - x };
            d = factor_gcd_euclid(diff, m);
        }
        if d != m { return d; }
        c += 1;
    }
}

fn bench_factor_rho_idiomatic(nums: &[u32]) -> u64 {
    let mut total_count = 0u64;
    let mut total_largest = 0u64;
    let mut total_smallest = 0u64;
    let mut total_sum = 0u64;
    let mut stack = [0u64; 64];

    for &num in nums {
        let mut m = num as u64;
        let mut f_cnt = 0u64;
        let mut f_min = 0u64;
        let mut f_max = 0u64;
        for &p in &[3u64, 5, 7] {
            while m % p == 0 {
                f_cnt += 1;
                if f_min == 0 || p < f_min { f_min = p; }
                if p > f_max { f_max = p; }
                total_sum = total_sum.wrapping_add(p);
                m /= p;
            }
        }
        let mut sp = 0usize;
        if m > 1 { stack[sp] = m; sp += 1; }
        while sp > 0 {
            sp -= 1;
            let cur = stack[sp];
            if cur == 1 { continue; }
            if factor_is_prime_idiom(cur) {
                f_cnt += 1;
                if f_min == 0 || cur < f_min { f_min = cur; }
                if cur > f_max { f_max = cur; }
                total_sum = total_sum.wrapping_add(cur);
            } else {
                let d = factor_rho_floyd(cur);
                stack[sp] = d; sp += 1;
                stack[sp] = cur / d; sp += 1;
            }
        }
        total_count += f_cnt;
        total_largest += f_max;
        total_smallest += f_min;
    }
    (total_count << 40)
        ^ total_largest.wrapping_mul(2654435761)
        ^ total_smallest.wrapping_mul(0x9e3779b97f4a7c15)
        ^ total_sum
}

#[inline(always)]
fn mont_neg_inv(n: u32) -> u32 {
    let mut inv = n;
    inv = inv.wrapping_mul(2u32.wrapping_sub(n.wrapping_mul(inv)));
    inv = inv.wrapping_mul(2u32.wrapping_sub(n.wrapping_mul(inv)));
    inv = inv.wrapping_mul(2u32.wrapping_sub(n.wrapping_mul(inv)));
    inv = inv.wrapping_mul(2u32.wrapping_sub(n.wrapping_mul(inv)));
    0u32.wrapping_sub(inv)
}

#[inline(always)]
fn mont_mul(a: u32, b: u32, n: u32, neg_inv: u32) -> u32 {
    let t = (a as u64) * (b as u64);
    let u = (t as u32).wrapping_mul(neg_inv);
    let mut res = ((t + (u as u64) * (n as u64)) >> 32) as u32;
    if res >= n { res -= n; }
    res
}

#[inline(always)]
fn gcd_binary32(mut a: u32, mut b: u32) -> u32 {
    if a == 0 { return b; }
    if b == 0 { return a; }
    let shift = (a | b).trailing_zeros();
    a >>= a.trailing_zeros();
    loop {
        b >>= b.trailing_zeros();
        if a > b { std::mem::swap(&mut a, &mut b); }
        b -= a;
        if b == 0 { break; }
    }
    a << shift
}

fn factor_is_prime_mont(n: u32) -> bool {
    if n < 2 { return false; }
    let neg_inv = mont_neg_inv(n);
    let r2 = (0u64.wrapping_sub(n as u64) % (n as u64)) as u32;
    let one = mont_mul(1, r2, n, neg_inv);
    let minus_one = n - one;

    let mut d = n - 1;
    let s = d.trailing_zeros();
    d >>= s;

    for &a in &[2u32, 7, 61] {
        if a >= n { continue; }
        let mut base = mont_mul(a, r2, n, neg_inv);
        let mut x = one;
        let mut e = d;
        while e > 0 {
            if (e & 1) != 0 { x = mont_mul(x, base, n, neg_inv); }
            base = mont_mul(base, base, n, neg_inv);
            e >>= 1;
        }
        if x == one || x == minus_one { continue; }
        let mut comp = true;
        for _ in 1..s {
            x = mont_mul(x, x, n, neg_inv);
            if x == minus_one { comp = false; break; }
        }
        if comp { return false; }
    }
    true
}

fn factor_rho_brent_mont(n: u32) -> u32 {
    let neg_inv = mont_neg_inv(n);
    let r2 = (0u64.wrapping_sub(n as u64) % (n as u64)) as u32;
    let one = mont_mul(1, r2, n, neg_inv);

    let mut c_raw = 1u32;
    loop {
        let c = mont_mul(c_raw, r2, n, neg_inv);
        let mut y = mont_mul(2, r2, n, neg_inv);
        let mut x = y;
        let mut ys = y;
        let mut q = one;
        let mut r = 1u32;
        let mut g = 1u32;
        while g == 1 {
            x = y;
            for _ in 0..r {
                y = mont_mul(y, y, n, neg_inv) + c;
                if y >= n { y -= n; }
            }
            let mut k = 0u32;
            while k < r && g == 1 {
                ys = y;
                let lim = (r - k).min(64);
                for _ in 0..lim {
                    y = mont_mul(y, y, n, neg_inv) + c;
                    if y >= n { y -= n; }
                    let diff = if x > y { x - y } else { y - x };
                    q = mont_mul(q, diff, n, neg_inv);
                }
                g = gcd_binary32(q, n);
                k += lim;
            }
            r <<= 1;
        }
        if g == n {
            loop {
                ys = mont_mul(ys, ys, n, neg_inv) + c;
                if ys >= n { ys -= n; }
                let diff = if x > ys { x - ys } else { ys - x };
                g = gcd_binary32(diff, n);
                if g > 1 { break; }
            }
        }
        if g != n { return g; }
        c_raw += 1;
    }
}

fn bench_factor_rho_optimized(nums: &[u32]) -> u64 {
    const SMALL: [u32; 24] = [
        3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41,
        43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97,
    ];
    let mut total_count = 0u64;
    let mut total_largest = 0u64;
    let mut total_smallest = 0u64;
    let mut total_sum = 0u64;
    let mut stack = [0u32; 64];

    for &num in nums {
        let mut m = num;
        let mut f_cnt = 0u64;
        let mut f_min = 0u32;
        let mut f_max = 0u32;
        for &p in &SMALL {
            if p * p > m { break; }
            if m % p == 0 {
                loop {
                    f_cnt += 1;
                    if f_min == 0 { f_min = p; }
                    if p > f_max { f_max = p; }
                    total_sum = total_sum.wrapping_add(p as u64);
                    m /= p;
                    if m % p != 0 { break; }
                }
            }
        }
        let mut sp = 0usize;
        if m > 1 {
            if m < 10201 {
                f_cnt += 1;
                if f_min == 0 || m < f_min { f_min = m; }
                if m > f_max { f_max = m; }
                total_sum = total_sum.wrapping_add(m as u64);
            } else {
                stack[sp] = m;
                sp += 1;
            }
        }
        while sp > 0 {
            sp -= 1;
            let cur = stack[sp];
            if cur == 1 { continue; }
            if cur < 10201 || factor_is_prime_mont(cur) {
                f_cnt += 1;
                if f_min == 0 || cur < f_min { f_min = cur; }
                if cur > f_max { f_max = cur; }
                total_sum = total_sum.wrapping_add(cur as u64);
            } else {
                let d = factor_rho_brent_mont(cur);
                stack[sp] = d; sp += 1;
                stack[sp] = cur / d; sp += 1;
            }
        }
        total_count += f_cnt;
        total_largest += f_max as u64;
        total_smallest += f_min as u64;
    }
    (total_count << 40)
        ^ total_largest.wrapping_mul(2654435761)
        ^ total_smallest.wrapping_mul(0x9e3779b97f4a7c15)
        ^ total_sum
}

fn main() {
    let (havlak_graphs, mut havlak_scratch) = havlak_make();
    let (cg_data, mut cg_work) = cg_make();
    let factor_nums = factor_make();

    bench_run("richards", "idiomatic", bench_richards_idiomatic, 15_000_000, 15);
    bench_run("richards", "optimized", bench_richards_optimized, 15_000_000, 15);
    bench_run("havlak", "idiomatic", || bench_havlak_idiomatic(&havlak_graphs), 15_000_000, 15);
    bench_run("havlak", "optimized", || bench_havlak_optimized(&havlak_graphs, &mut havlak_scratch), 15_000_000, 15);
    bench_run("conjugate_gradient", "idiomatic", || bench_cg_idiomatic(&cg_data), 15_000_000, 15);
    bench_run("conjugate_gradient", "optimized", || bench_cg_optimized(&cg_data, &mut cg_work), 15_000_000, 15);
    bench_run("factor_rho", "idiomatic", || bench_factor_rho_idiomatic(&factor_nums), 15_000_000, 15);
    bench_run("factor_rho", "optimized", || bench_factor_rho_optimized(&factor_nums), 15_000_000, 15);
}

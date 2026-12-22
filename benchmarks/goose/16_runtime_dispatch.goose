import std;
import os;
import math;
import bench_common;

// Suite 16: Schedulers, Loop Nesting, Conjugate Gradient & Factorization (Goose)
// 1. richards           (OS task scheduler simulation: struct+linked-list dispatch vs flat SoA+bitmask scheduler)
// 2. havlak             (CFG loop-nesting forest finder: CSR+per-pass allocs+2-pass UF vs pre-alloc CSR+path-halving UF+stamp)
// 3. conjugate_gradient (Sparse SPD Conjugate Gradient, N=8192, 30 iters: separate passes vs fused SpMV/dot + 4x SIMD)
// 4. factor_rho         (Factor 2000 31-bit odd ints: trial+MR+Floyd rho vs prime-wheel+Montgomery MR+Brent batched rho)

// ============================================================================
// 1. Richards (OS task scheduler simulation)
// ============================================================================
let RICHARDS_COUNT: i32 = 40000;
let R_IDLER: i64 = 0;
let R_WORKER: i64 = 1;
let R_HANDLER_A: i64 = 2;
let R_HANDLER_B: i64 = 3;
let R_DEVICE_A: i64 = 4;
let R_DEVICE_B: i64 = 5;

struct RPacket {
    next: i32 = -1,
    task: i32 = 0,
    is_work: bool = false,
    datum: i32 = 0,
    d0: u8 = 0,
    d1: u8 = 0,
    d2: u8 = 0,
    d3: u8 = 0,
}

struct RTask {
    waiting: bool = false,
    holding: bool = false,
    input: i32 = -1,
    control: i32 = 0,
    count: i32 = 0,
    destination: i32 = 0,
    work_queue: i32 = -1,
    device_queue: i32 = -1,
    pending: i32 = -1,
}

fn r_append(pkts: RPacket[8]&, queue: i32, p: i32) -> i32 {
    pkts[p].next = -1;
    if queue < 0 { return p; }
    var last = queue;
    while pkts[last].next >= 0 {
        last = pkts[last].next;
    }
    pkts[last].next = p;
    return queue;
}

fn r_send(
    tasks: RTask[6]&, pkts: RPacket[8]&,
    current: i32, p: i32, queued: u64&
) -> i32 {
    let dst = pkts[p].task;
    queued += 1;
    pkts[p].task = current;
    let had_none = tasks[dst].input < 0;
    tasks[dst].input = r_append(pkts, tasks[dst].input, p);
    if had_none && dst > current { return dst; }
    return current;
}

fn r_run(
    tasks: RTask[6]&, pkts: RPacket[8]&,
    task: i32, queued: u64&, held: u64&, datum_sum: u64&
) -> i32 {
    var pkt: i32 = -1;
    if tasks[task].waiting && tasks[task].input >= 0 {
        pkt = tasks[task].input;
        tasks[task].input = pkts[pkt].next;
        tasks[task].waiting = false;
    }
    if task == 0 {
        tasks[0].count -= 1;
        if tasks[0].count == 0 {
            held += 1;
            tasks[0].holding = true;
            return -1;
        }
        var rel: i32 = 4;
        if (tasks[0].control & 1) == 0 {
            tasks[0].control >>= 1;
            rel = 4;
        } else {
            tasks[0].control = (tasks[0].control >> 1) ^ 53256;
            rel = 5;
        }
        tasks[rel].holding = false;
        return rel;
    } else if task == 1 {
        if pkt < 0 {
            tasks[1].waiting = true;
            return 1;
        }
        let dest: i32 = if tasks[1].destination == 2 { 3 } else { 2 };
        tasks[1].destination = dest;
        pkts[pkt].task = dest;
        pkts[pkt].datum = 0;
        var c = tasks[1].count;
        c = (c % 26) + 1; pkts[pkt].d0 = (64 + c) as! u8;
        c = (c % 26) + 1; pkts[pkt].d1 = (64 + c) as! u8;
        c = (c % 26) + 1; pkts[pkt].d2 = (64 + c) as! u8;
        c = (c % 26) + 1; pkts[pkt].d3 = (64 + c) as! u8;
        tasks[1].count = c;
        return r_send(tasks, pkts, 1, pkt, queued);
    } else if task == 2 || task == 3 {
        if pkt >= 0 {
            if pkts[pkt].is_work {
                tasks[task].work_queue = r_append(pkts, tasks[task].work_queue, pkt);
            } else {
                tasks[task].device_queue = r_append(pkts, tasks[task].device_queue, pkt);
            }
        }
        let wk = tasks[task].work_queue;
        if wk < 0 {
            tasks[task].waiting = true;
            return task;
        }
        if pkts[wk].datum == 4 {
            tasks[task].work_queue = pkts[wk].next;
            return r_send(tasks, pkts, task, wk, queued);
        }
        let dv = tasks[task].device_queue;
        if dv < 0 {
            tasks[task].waiting = true;
            return task;
        }
        tasks[task].device_queue = pkts[dv].next;
        let d = pkts[wk].datum;
        var ch: u8 = 0;
        if d == 0 { ch = pkts[wk].d0; }
        else if d == 1 { ch = pkts[wk].d1; }
        else if d == 2 { ch = pkts[wk].d2; }
        else { ch = pkts[wk].d3; }
        pkts[dv].datum = ch as i32;
        pkts[wk].datum = d + 1;
        return r_send(tasks, pkts, task, dv, queued);
    } else {
        if pkt >= 0 {
            tasks[task].pending = pkt;
            held += 1;
            tasks[task].holding = true;
            return task - 1;
        }
        let pend = tasks[task].pending;
        if pend < 0 {
            tasks[task].waiting = true;
            return task;
        }
        tasks[task].pending = -1;
        datum_sum += pkts[pend].datum as! u64;
        return r_send(tasks, pkts, task, pend, queued);
    }
}

fn bench_richards_idiomatic() -> u64 {
    var tasks: RTask[6] = [RTask{}, RTask{}, RTask{}, RTask{}, RTask{}, RTask{}];
    var pkts: RPacket[8] = [RPacket{}, RPacket{}, RPacket{}, RPacket{}, RPacket{}, RPacket{}, RPacket{}, RPacket{}];

    tasks[0].control = 1;
    tasks[0].count = RICHARDS_COUNT;

    tasks[1].waiting = true;
    tasks[1].destination = 2;
    for i in 0..2 {
        pkts[i].task = 1;
        pkts[i].is_work = true;
        tasks[1].input = r_append(pkts, tasks[1].input, i as! i32);
    }

    tasks[2].waiting = true;
    for i in 2..5 {
        pkts[i].task = 4;
        pkts[i].is_work = false;
        tasks[2].input = r_append(pkts, tasks[2].input, i as! i32);
    }

    tasks[3].waiting = true;
    for i in 5..8 {
        pkts[i].task = 5;
        pkts[i].is_work = false;
        tasks[3].input = r_append(pkts, tasks[3].input, i as! i32);
    }

    tasks[4].waiting = true;
    tasks[5].waiting = true;

    var queued: u64 = 0;
    var held: u64 = 0;
    var datum_sum: u64 = 0;
    var task: i32 = 5;
    while task >= 0 {
        if tasks[task].holding || (tasks[task].waiting && tasks[task].input < 0) {
            task -= 1;
        } else {
            task = r_run(tasks, pkts, task, queued, held, datum_sum);
        }
    }

    return (queued << 32)
         ^ (held * 2654435761)
         ^ (datum_sum * 11400714819323198485)
         ^ ((tasks[0].control as! u32) as u64);
}

fn bench_richards_optimized() -> u64 {
    let msb6: i32[64] = [
        -1, 0, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 3, 3,
         4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4,
         5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5,
         5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5
    ];
    var pkt_next: i32[8]   = [1, -1, 3, 4, -1, 6, 7, -1];
    var pkt_task: i32[8]   = [1, 1, 4, 4, 4, 5, 5, 5];
    let pkt_work: u32[8]   = [1, 1, 0, 0, 0, 0, 0, 0];
    var pkt_datum: u32[8]  = [0, 0, 0, 0, 0, 0, 0, 0];
    var pkt_data: u32[8]   = [0, 0, 0, 0, 0, 0, 0, 0];

    var in_head: i32[6] = [-1, 0, 2, 5, -1, -1];
    var in_tail: i32[6] = [-1, 1, 4, 7, -1, -1];

    var wk_head: i32[2] = [-1, -1];
    var wk_tail: i32[2] = [-1, -1];
    var dv_head: i32[2] = [-1, -1];
    var dv_tail: i32[2] = [-1, -1];
    var dev_pending: i32[2] = [-1, -1];

    var waiting_mask: u32 = 62;
    var holding_mask: u32 = 0;
    var runnable_mask: u32 = 15;

    var idler_control: i32 = 1;
    var idler_count: i32 = RICHARDS_COUNT;
    var worker_dest: i32 = 2;
    var worker_count: u32 = 0;

    var queued: u64 = 0;
    var held: u64 = 0;
    var datum_sum: u64 = 0;

    while runnable_mask != 0 {
        let cur = msb6[(runnable_mask & 63) as! i64];
        let bit: u32 = (1 as u32) << (cur as! u32);
        var pkt: i32 = -1;
        if (waiting_mask & bit) != 0 && in_head[cur] >= 0 {
            pkt = in_head[cur];
            let nxt = pkt_next[pkt];
            in_head[cur] = nxt;
            if nxt < 0 { in_tail[cur] = -1; }
            waiting_mask &= ~bit;
        }

        var send_pkt: i32 = -1;
        if cur == 0 {
            idler_count -= 1;
            if idler_count == 0 {
                held += 1;
                holding_mask |= bit;
                runnable_mask &= ~bit;
            } else {
                var rel: i32 = 4;
                if (idler_control & 1) == 0 {
                    idler_control >>= 1;
                    rel = 4;
                } else {
                    idler_control = (idler_control >> 1) ^ 53256;
                    rel = 5;
                }
                let rbit: u32 = (1 as u32) << (rel as! u32);
                holding_mask &= ~rbit;
                if (waiting_mask & rbit) == 0 || in_head[rel] >= 0 {
                    runnable_mask |= rbit;
                }
            }
        } else if cur == 1 {
            if pkt < 0 {
                waiting_mask |= bit;
                if in_head[1] < 0 { runnable_mask &= ~bit; }
            } else {
                worker_dest = if worker_dest == 2 { 3 } else { 2 };
                pkt_task[pkt] = worker_dest;
                pkt_datum[pkt] = 0;
                var packed: u32 = 0;
                var c = worker_count;
                c = if c == 26 { 1 } else { c + 1 }; packed |= 64 + c;
                c = if c == 26 { 1 } else { c + 1 }; packed |= (64 + c) << 8;
                c = if c == 26 { 1 } else { c + 1 }; packed |= (64 + c) << 16;
                c = if c == 26 { 1 } else { c + 1 }; packed |= (64 + c) << 24;
                worker_count = c;
                pkt_data[pkt] = packed;
                send_pkt = pkt;
            }
        } else if cur <= 3 {
            let h = cur - 2;
            if pkt >= 0 {
                pkt_next[pkt] = -1;
                if pkt_work[pkt] != 0 {
                    if wk_head[h] < 0 { wk_head[h] = pkt; wk_tail[h] = pkt; }
                    else { pkt_next[wk_tail[h]] = pkt; wk_tail[h] = pkt; }
                } else {
                    if dv_head[h] < 0 { dv_head[h] = pkt; dv_tail[h] = pkt; }
                    else { pkt_next[dv_tail[h]] = pkt; dv_tail[h] = pkt; }
                }
            }
            let wk = wk_head[h];
            if wk < 0 {
                waiting_mask |= bit;
                if in_head[cur] < 0 { runnable_mask &= ~bit; }
            } else if pkt_datum[wk] == 4 {
                let wn = pkt_next[wk];
                wk_head[h] = wn;
                if wn < 0 { wk_tail[h] = -1; }
                send_pkt = wk;
            } else {
                let dv = dv_head[h];
                if dv < 0 {
                    waiting_mask |= bit;
                    if in_head[cur] < 0 { runnable_mask &= ~bit; }
                } else {
                    let dn = pkt_next[dv];
                    dv_head[h] = dn;
                    if dn < 0 { dv_tail[h] = -1; }
                    let d = pkt_datum[wk];
                    pkt_datum[dv] = (pkt_data[wk] >> (d << 3)) & 255;
                    pkt_datum[wk] = d + 1;
                    send_pkt = dv;
                }
            }
        } else {
            let d = cur - 4;
            if pkt >= 0 {
                dev_pending[d] = pkt;
                held += 1;
                holding_mask |= bit;
                runnable_mask &= ~bit;
            } else if dev_pending[d] < 0 {
                waiting_mask |= bit;
                if in_head[cur] < 0 { runnable_mask &= ~bit; }
            } else {
                send_pkt = dev_pending[d];
                dev_pending[d] = -1;
                datum_sum += pkt_datum[send_pkt] as u64;
            }
        }

        if send_pkt >= 0 {
            let dst = pkt_task[send_pkt];
            queued += 1;
            pkt_task[send_pkt] = cur;
            pkt_next[send_pkt] = -1;
            if in_head[dst] < 0 {
                in_head[dst] = send_pkt;
                in_tail[dst] = send_pkt;
                let dbit: u32 = (1 as u32) << (dst as! u32);
                if (holding_mask & dbit) == 0 { runnable_mask |= dbit; }
            } else {
                pkt_next[in_tail[dst]] = send_pkt;
                in_tail[dst] = send_pkt;
            }
        }
    }

    return (queued << 32)
         ^ (held * 2654435761)
         ^ (datum_sum * 11400714819323198485)
         ^ ((idler_control as! u32) as u64);
}

// ============================================================================
// 2. Havlak (CFG loop-nesting forest finder)
// ============================================================================
let HAVLAK_OUTER_LOOPS = 30;
let HAVLAK_GRAPHS = 6;

recursive fn havlak_nest(links: i32[>..]&, rng: u64&, at_in: i32, depth: i32) -> i32 {
    let base_u: i32[15] = [0, 1, 1, 2, 3, 4, 5, 5, 6, 7, 8, 8, 4, 9, 9];
    let base_v: i32[15] = [1, 2, 3, 4, 4, 5, 6, 7, 8, 8, 9, 5, 1, 0, 10];
    var at = at_in;
    let top = at;
    at += 1;
    links.push(top);
    links.push(at);
    let children = 1 + (splitmix64_next(rng) % 6) as! i64;
    for c in children {
        if (splitmix64_next(rng) % 4) == 0 && depth < 5 {
            at = havlak_nest(links, rng, at, depth + 1);
        } else {
            for i in 15 {
                links.push(at + base_u[i]);
                links.push(at + base_v[i]);
            }
            at += 10;
        }
    }
    links.push(at);
    links.push(at + 1);
    links.push(at);
    links.push(top);
    return at + 1;
}

// All 6 graphs concatenated into flat CSR buffers with per-graph base offsets
fn havlak_init(
    g_n: i32[>..]&, g_so_base: i32[>..]&, g_sa_base: i32[>..]&,
    succ_off: i32[>..]&, succ_adj: i32[>..]&,
    pred_off: i32[>..]&, pred_adj: i32[>..]&,
    max_n: i64&, max_m: i64&
) {
    var rng: u64 = 0;
    var links: i32[>..] = [];
    max_n = 0;
    max_m = 0;

    for g in HAVLAK_GRAPHS {
        links.resize(0, 0);
        links.push(0);
        links.push(2);
        var at: i32 = 2;
        for i in HAVLAK_OUTER_LOOPS {
            at = havlak_nest(links, rng, at, 1);
        }
        links.push(at);
        links.push(1);

        let n = (at + 1) as i64;
        let m = links.len / 2;
        if n > max_n { max_n = n; }
        if m > max_m { max_m = m; }

        let so_base = succ_off.len as! i32;
        let sa_base = succ_adj.len as! i32;
        g_n.push(n as! i32);
        g_so_base.push(so_base);
        g_sa_base.push(sa_base);

        var sc: i32[>..] = []; sc.resize(n, 0);
        var pc: i32[>..] = []; pc.resize(n, 0);
        var idx = 0;
        while idx < links.len {
            sc[links[idx]] += 1;
            pc[links[idx + 1]] += 1;
            idx += 2;
        }
        var ss: i32 = 0;
        var ps: i32 = 0;
        for u in n {
            succ_off.push(ss);
            pred_off.push(ps);
            ss += sc[u];
            ps += pc[u];
        }
        succ_off.push(ss);
        pred_off.push(ps);

        var sfill: i32[>..] = []; sfill.resize(n, 0);
        var pfill: i32[>..] = []; pfill.resize(n, 0);
        for u in n {
            sfill[u] = succ_off[(so_base as i64) + u];
            pfill[u] = pred_off[(so_base as i64) + u];
        }
        succ_adj.resize((sa_base as i64) + m, 0);
        pred_adj.resize((sa_base as i64) + m, 0);
        idx = 0;
        while idx < links.len {
            let u = links[idx];
            let v = links[idx + 1];
            succ_adj[(sa_base as i64) + (sfill[u] as i64)] = v;
            sfill[u] += 1;
            pred_adj[(sa_base as i64) + (pfill[v] as i64)] = u;
            pfill[v] += 1;
            idx += 2;
        }
    }
}

fn havlak_find_2pass(parent: i32[:], x_in: i32) -> i32 {
    var r = x_in;
    while parent[r] != r { r = parent[r]; }
    var x = x_in;
    while parent[x] != r {
        let nxt = parent[x];
        parent[x] = r;
        x = nxt;
    }
    return r;
}

fn bench_havlak_idiomatic(
    g_n: const i32[:], g_so_base: const i32[:], g_sa_base: const i32[:],
    succ_off: const i32[:], succ_adj: const i32[:],
    pred_off: const i32[:], pred_adj: const i32[:]
) -> u64 {
    var total_loops: u64 = 0;
    var total_depths: u64 = 0;

    for g in HAVLAK_GRAPHS {
        let count = g_n[g] as i64;
        let sob = g_so_base[g] as i64;
        let sab = g_sa_base[g] as i64;

        var number: i32[>..] = []; number.resize(count, -1);
        var order: i32[>..] = []; order.resize(count, 0);
        var last: i32[>..] = []; last.resize(count, 0);
        var stk_node: i32[>..] = []; stk_node.resize(count, 0);
        var stk_idx: i32[>..] = []; stk_idx.resize(count, 0);

        number[0] = 0;
        order[0] = 0;
        var numbered: i32 = 1;
        stk_node[0] = 0;
        stk_idx[0] = succ_off[sob];
        var sp = 1;
        while sp > 0 {
            let u = stk_node[sp - 1];
            let ei = stk_idx[sp - 1];
            let end = succ_off[sob + (u as i64) + 1];
            if ei < end {
                stk_idx[sp - 1] = ei + 1;
                let nxt = succ_adj[sab + (ei as i64)];
                if number[nxt] < 0 {
                    let here = numbered;
                    numbered += 1;
                    number[nxt] = here;
                    order[here] = nxt;
                    stk_node[sp] = nxt;
                    stk_idx[sp] = succ_off[sob + (nxt as i64)];
                    sp += 1;
                }
            } else {
                last[number[u]] = numbered - 1;
                sp -= 1;
            }
        }

        // Partition predecessors into back / other (linked lists in flat arrays)
        let m = (pred_off[sob + count] - pred_off[sob]) as i64;
        var back_head: i32[>..] = []; back_head.resize(count, -1);
        var other_head: i32[>..] = []; other_head.resize(count, -1);
        var edge_val: i32[>..] = []; edge_val.resize(m, 0);
        var edge_nxt: i32[>..] = []; edge_nxt.resize(m, -1);
        var ep: i32 = 0;
        for w in count {
            let u = order[w];
            let ps = pred_off[sob + (u as i64)];
            let pe = pred_off[sob + (u as i64) + 1];
            let lw = last[w];
            let wi = w as! i32;
            var k = ps;
            while k < pe {
                let v = number[pred_adj[sab + (k as i64)]];
                edge_val[ep] = v;
                if v >= wi && v <= lw {
                    edge_nxt[ep] = back_head[w];
                    back_head[w] = ep;
                } else {
                    edge_nxt[ep] = other_head[w];
                    other_head[w] = ep;
                }
                ep += 1;
                k += 1;
            }
        }

        var parent: i32[>..] = []; parent.resize(count, 0);
        var header: i32[>..] = []; header.resize(count, 0);
        var pooled: u8[>..] = []; pooled.resize(count, 0);
        var is_header: u8[>..] = []; is_header.resize(count, 0);
        var depth: i32[>..] = []; depth.resize(count, 0);
        for w in count {
            parent[w] = w as! i32;
            header[w] = w as! i32;
        }

        var wi = count - 1;
        while wi >= 0 {
            let w = wi as! i32;
            var pool: i32[>..] = [];
            let lw = last[wi];
            var e = back_head[wi];
            while e >= 0 {
                let v = edge_val[e];
                if v == w {
                    is_header[wi] = 1;
                } else {
                    let x = havlak_find_2pass(parent, v);
                    if pooled[x] == 0 {
                        pooled[x] = 1;
                        pool.push(x);
                    }
                }
                e = edge_nxt[e];
            }
            var i = 0;
            while i < pool.len {
                let px = pool[i];
                var oe = other_head[px];
                while oe >= 0 {
                    let y = havlak_find_2pass(parent, edge_val[oe]);
                    if y != w && y >= w && y <= lw && pooled[y] == 0 {
                        pooled[y] = 1;
                        pool.push(y);
                    }
                    oe = edge_nxt[oe];
                }
                i += 1;
            }
            if pool.len > 0 { is_header[wi] = 1; }
            for i in pool.len {
                let x = pool[i];
                parent[x] = w;
                header[x] = w;
            }
            wi -= 1;
        }

        for w in count {
            let hw = header[w];
            depth[w] = if hw == (w as! i32) { 1 } else { depth[hw] + 1 };
            if is_header[w] != 0 {
                total_loops += 1;
                total_depths += depth[w] as u64;
            }
        }
    }
    return (total_loops << 32) ^ (total_depths * 2654435761);
}

inline fn havlak_find_halving(parent: i32[:], x_in: i32) -> i32 {
    var x = x_in;
    while parent[x] != x {
        let p = parent[x];
        let gp = parent[p];
        parent[x] = gp;
        x = gp;
    }
    return x;
}

fn bench_havlak_optimized(
    g_n: const i32[:], g_so_base: const i32[:], g_sa_base: const i32[:],
    succ_off: const i32[:], succ_adj: const i32[:],
    pred_off: const i32[:], pred_adj: const i32[:],
    number: i32[:], order: i32[:], last: i32[:],
    stk_node: i32[:], stk_idx: i32[:],
    back_cnt: i32[:], other_cnt: i32[:],
    back_off: i32[:], other_off: i32[:],
    back_adj: i32[:], other_adj: i32[:],
    parent: i32[:], header: i32[:],
    pooled_stamp: u32[:], is_hdr_stamp: u32[:],
    pool: i32[:], depth: i32[:],
    stamp_ref: u32&
) -> u64 {
    var total_loops: u64 = 0;
    var total_depths: u64 = 0;

    for g in HAVLAK_GRAPHS {
        let count = g_n[g] as i64;
        let sob = g_so_base[g] as i64;
        let sab = g_sa_base[g] as i64;

        stamp_ref += 1;
        if stamp_ref == 0 {
            for i in pooled_stamp.len { pooled_stamp[i] = 0; is_hdr_stamp[i] = 0; }
            stamp_ref = 1;
        }
        let stamp = stamp_ref;

        for i in count { number[i] = -1; }

        number[0] = 0;
        order[0] = 0;
        var numbered: i32 = 1;
        stk_node[0] = 0;
        stk_idx[0] = succ_off[sob];
        var sp = 1;
        while sp > 0 {
            let u = stk_node[sp - 1];
            let ei = stk_idx[sp - 1];
            let end = succ_off[sob + (u as i64) + 1];
            if ei < end {
                stk_idx[sp - 1] = ei + 1;
                let nxt = succ_adj[sab + (ei as i64)];
                if number[nxt] < 0 {
                    let here = numbered;
                    numbered += 1;
                    number[nxt] = here;
                    order[here] = nxt;
                    stk_node[sp] = nxt;
                    stk_idx[sp] = succ_off[sob + (nxt as i64)];
                    sp += 1;
                }
            } else {
                last[number[u]] = numbered - 1;
                sp -= 1;
            }
        }

        // Single-pass flat linked-list partition into pre-allocated scratch buffers
        // (back_off = back_head, other_off = other_head, back_adj = edge_val, other_adj = edge_nxt)
        for w in count {
            back_off[w] = -1;
            other_off[w] = -1;
            parent[w] = w as! i32;
            header[w] = w as! i32;
        }
        var ep: i32 = 0;
        for w in count {
            let u = order[w];
            let ps = pred_off[sob + u];
            let pe = pred_off[sob + u + 1];
            let lw = last[w];
            let wi = w as! i32;
            var k = ps;
            while k < pe {
                let v = number[pred_adj[sab + k]];
                back_adj[ep] = v;
                if v >= wi && v <= lw {
                    other_adj[ep] = back_off[w];
                    back_off[w] = ep;
                } else {
                    other_adj[ep] = other_off[w];
                    other_off[w] = ep;
                }
                ep += 1;
                k += 1;
            }
        }

        var wi = count - 1;
        while wi >= 0 {
            var e = back_off[wi];
            if e >= 0 {
                let w = wi as! i32;
                let lw = last[wi];
                var pool_len = 0;
                while e >= 0 {
                    let v = back_adj[e];
                    if v == w {
                        is_hdr_stamp[wi] = stamp;
                    } else {
                        let x = havlak_find_halving(parent, v);
                        if pooled_stamp[x] != stamp {
                            pooled_stamp[x] = stamp;
                            pool[pool_len] = x;
                            pool_len += 1;
                        }
                    }
                    e = other_adj[e];
                }
                var i = 0;
                while i < pool_len {
                    let px = pool[i];
                    var oe = other_off[px];
                    while oe >= 0 {
                        let y = havlak_find_halving(parent, back_adj[oe]);
                        if y != w && y >= w && y <= lw && pooled_stamp[y] != stamp {
                            pooled_stamp[y] = stamp;
                            pool[pool_len] = y;
                            pool_len += 1;
                        }
                        oe = other_adj[oe];
                    }
                    i += 1;
                }
                if pool_len > 0 { is_hdr_stamp[wi] = stamp; }
                for j in pool_len {
                    let x = pool[j];
                    parent[x] = w;
                    header[x] = w;
                }
            }
            wi -= 1;
        }

        for w in count {
            let hw = header[w];
            let dw = if hw == (w as! i32) { 1 } else { depth[hw] + 1 };
            depth[w] = dw;
            if is_hdr_stamp[w] == stamp {
                total_loops += 1;
                total_depths += dw as u64;
            }
        }
    }
    return (total_loops << 32) ^ (total_depths * 2654435761);
}

// ============================================================================
// 3. Conjugate Gradient (Sparse SPD system, N=8192, 30 iterations)
// ============================================================================
let CG_N = 8192;
let CG_EDGES_GEN = 32768;
let CG_ITERS = 30;

fn cg_init(starts: u32[>..]&, cols: u32[>..]&, vals: f64[>..]&, b: f64[>..]&) {
    var seed: u64 = 0;
    let inv2_52 = 1.0 / 4503599627370496.0;
    var ef: u32[>..] = [];
    var et: u32[>..] = [];
    var ew: f64[>..] = [];

    for k in CG_EDGES_GEN {
        let i = (splitmix64_next(seed) & 8191) as! u32;
        let j = (splitmix64_next(seed) & 8191) as! u32;
        let w = ((splitmix64_next(seed) >> 12) as f64) * inv2_52;
        if i != j {
            ef.push(i);
            et.push(j);
            ew.push(w);
        }
    }

    starts.resize(CG_N + 1, 0);
    for i in CG_N { starts[i + 1] = 1; }
    for k in ef.len {
        starts[(ef[k] as i64) + 1] += 1;
        starts[(et[k] as i64) + 1] += 1;
    }
    for i in CG_N { starts[i + 1] += starts[i]; }

    let nnz = starts[CG_N] as i64;
    cols.resize(nnz, 0);
    vals.resize(nnz, 0.0);
    var filled: u32[>..] = [];
    filled.resize(CG_N, 0);
    for i in CG_N { filled[i] = starts[i] + 1; }

    for k in ef.len {
        let u = ef[k] as i64;
        let v = et[k] as i64;
        let w = ew[k];
        cols[filled[u]] = v as! u32;
        vals[filled[u]] = -w;
        filled[u] += 1;
        cols[filled[v]] = u as! u32;
        vals[filled[v]] = -w;
        filled[v] += 1;
    }

    for i in CG_N {
        var sum = 0.0;
        let s = (starts[i] as i64) + 1;
        let e = starts[i + 1] as i64;
        for k in s..e { sum -= vals[k]; }
        cols[starts[i]] = i as! u32;
        vals[starts[i]] = 1.0 + sum;
    }

    b.resize(CG_N, 0.0);
    for i in CG_N {
        b[i] = ((splitmix64_next(seed) >> 12) as f64) * inv2_52;
    }
}

fn cg_spmv(starts: const u32[:], cols: const u32[:], vals: const f64[:], p: const f64[:], q: f64[:]) {
    for i in CG_N {
        let s = starts[i] as i64;
        let e = starts[i + 1] as i64;
        var sum = 0.0;
        for k in s..e { sum += vals[k] * p[cols[k]]; }
        q[i] = sum;
    }
}

fn cg_dot(u: const f64[:], v: const f64[:]) -> f64 {
    var sum = 0.0;
    for i in CG_N { sum += u[i] * v[i]; }
    return sum;
}

fn bench_cg_idiomatic(starts: const u32[:], cols: const u32[:], vals: const f64[:], b: const f64[:]) -> u64 {
    var x: f64[>..] = []; x.resize(CG_N, 0.0);
    var r: f64[>..] = []; r.resize(CG_N, 0.0);
    var p: f64[>..] = []; p.resize(CG_N, 0.0);
    var q: f64[>..] = []; q.resize(CG_N, 0.0);
    for i in CG_N { r[i] = b[i]; p[i] = b[i]; }

    var rr = cg_dot(r, r);
    for iter in CG_ITERS {
        cg_spmv(starts, cols, vals, p, q);
        let pq = cg_dot(p, q);
        let alpha = rr / pq;
        for i in CG_N { x[i] += alpha * p[i]; }
        for i in CG_N { r[i] -= alpha * q[i]; }
        let next_rr = cg_dot(r, r);
        let beta = next_rr / rr;
        for i in CG_N { p[i] = r[i] + beta * p[i]; }
        rr = next_rr;
    }

    var sum_x = 0.0;
    for i in CG_N { sum_x += x[i]; }
    let r_chk = (sqrt(rr) * 1000000.0 + 0.5) as! u64;
    let s_chk = (abs(sum_x) * 1000000.0 + 0.5) as! u64;
    return (r_chk << 32) ^ (s_chk * 2654435761);
}

simd fn bench_cg_optimized(
    starts: const u32[:], cols: const u32[:], vals: const f64[:], b: const f64[:],
    x: f64[:], r: f64[:], p: f64[:], q: f64[:]
) -> u64 {
    if starts.len < 8193 || b.len < 8192 || x.len < 8192 || r.len < 8192 || p.len < 8192 || q.len < 8192 {
        return 0;
    }
    var rr0 = 0.0; var rr1 = 0.0; var rr2 = 0.0; var rr3 = 0.0;
    var i = 0;
    while i < 8192 {
        let b0 = b[i]; let b1 = b[i + 1]; let b2 = b[i + 2]; let b3 = b[i + 3];
        x[i] = 0.0; x[i + 1] = 0.0; x[i + 2] = 0.0; x[i + 3] = 0.0;
        r[i] = b0;  r[i + 1] = b1;  r[i + 2] = b2;  r[i + 3] = b3;
        p[i] = b0;  p[i + 1] = b1;  p[i + 2] = b2;  p[i + 3] = b3;
        rr0 += b0 * b0; rr1 += b1 * b1; rr2 += b2 * b2; rr3 += b3 * b3;
        i += 4;
    }
    var rr = (rr0 + rr1) + (rr2 + rr3);

    for iter in 30 {
        var pq0 = 0.0; var pq1 = 0.0;
        var row_start = starts[0] as i64;
        for row in 8192 {
            var k = row_start;
            let end = starts[row + 1] as i64;
            row_start = end;
            var s0 = 0.0; var s1 = 0.0;
            while k + 1 < end {
                s0 += vals[k] * p[(cols[k] & 8191) as! i64];
                s1 += vals[k + 1] * p[(cols[k + 1] & 8191) as! i64];
                k += 2;
            }
            if k < end {
                s0 += vals[k] * p[(cols[k] & 8191) as! i64];
            }
            let qi = s0 + s1;
            q[row] = qi;
            if (row & 1) == 0 { pq0 += p[row] * qi; } else { pq1 += p[row] * qi; }
        }
        let alpha = rr / (pq0 + pq1);

        var nr0 = 0.0; var nr1 = 0.0; var nr2 = 0.0; var nr3 = 0.0;
        i = 0;
        while i < 8192 {
            let r0 = r[i] - alpha * q[i];
            let r1 = r[i + 1] - alpha * q[i + 1];
            let r2 = r[i + 2] - alpha * q[i + 2];
            let r3 = r[i + 3] - alpha * q[i + 3];
            x[i]     += alpha * p[i];
            x[i + 1] += alpha * p[i + 1];
            x[i + 2] += alpha * p[i + 2];
            x[i + 3] += alpha * p[i + 3];
            r[i] = r0; r[i + 1] = r1; r[i + 2] = r2; r[i + 3] = r3;
            nr0 += r0 * r0; nr1 += r1 * r1; nr2 += r2 * r2; nr3 += r3 * r3;
            i += 4;
        }
        let next_rr = (nr0 + nr1) + (nr2 + nr3);
        let beta = next_rr / rr;

        i = 0;
        while i < 8192 {
            p[i]     = r[i]     + beta * p[i];
            p[i + 1] = r[i + 1] + beta * p[i + 1];
            p[i + 2] = r[i + 2] + beta * p[i + 2];
            p[i + 3] = r[i + 3] + beta * p[i + 3];
            i += 4;
        }
        rr = next_rr;
    }

    var s0 = 0.0; var s1 = 0.0; var s2 = 0.0; var s3 = 0.0;
    i = 0;
    while i < 8192 {
        s0 += x[i]; s1 += x[i + 1]; s2 += x[i + 2]; s3 += x[i + 3];
        i += 4;
    }
    let sum_x = (s0 + s1) + (s2 + s3);
    let r_chk = (sqrt(rr) * 1000000.0 + 0.5) as! u64;
    let s_chk = (abs(sum_x) * 1000000.0 + 0.5) as! u64;
    return (r_chk << 32) ^ (s_chk * 2654435761);
}

// ============================================================================
// 4. Factor Rho (Factor 2000 deterministic 31-bit odd integers)
// ============================================================================
let FACTOR_N = 2000;

fn factor_init(nums: u32[>..]&) {
    nums.resize(FACTOR_N, 0);
    var seed: u64 = 0;
    for i in FACTOR_N {
        let r = splitmix64_next(seed);
        nums[i] = ((r >> 33) | 1073741825) as! u32;
    }
}

fn factor_pow_mod(base_in: u64, exp_in: u64, m: u64) -> u64 {
    var res: u64 = 1;
    var base = base_in % m;
    var exp = exp_in;
    while exp > 0 {
        if (exp & 1) != 0 { res = (res * base) % m; }
        base = (base * base) % m;
        exp >>= 1;
    }
    return res;
}

fn factor_gcd_euclid(a_in: u64, b_in: u64) -> u64 {
    var a = a_in;
    var b = b_in;
    while b != 0 {
        let r = a % b;
        a = b;
        b = r;
    }
    return a;
}

fn factor_is_prime_idiom(m: u64) -> bool {
    if m < 2 { return false; }
    var d = m - 1;
    var s: i64 = 0;
    while (d & 1) == 0 { d >>= 1; s += 1; }
    let bases: u64[3] = [2, 7, 61];
    for i in 3 {
        let a = bases[i];
        if a >= m { continue; }
        var x = factor_pow_mod(a, d, m);
        if x == 1 || x == m - 1 { continue; }
        var comp = true;
        var r: i64 = 1;
        while r < s {
            x = (x * x) % m;
            if x == m - 1 { comp = false; break; }
            r += 1;
        }
        if comp { return false; }
    }
    return true;
}

fn factor_rho_floyd(m: u64) -> u64 {
    var c: u64 = 1;
    while true {
        var x: u64 = 2;
        var y: u64 = 2;
        var d: u64 = 1;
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
    return m;
}

fn bench_factor_rho_idiomatic(nums: const u32[:]) -> u64 {
    let small: u64[3] = [3, 5, 7];
    var total_count: u64 = 0;
    var total_largest: u64 = 0;
    var total_smallest: u64 = 0;
    var total_sum: u64 = 0;
    var stack: u64[64] = [0; 64];

    for i in FACTOR_N {
        var m: u64 = nums[i];
        var f_cnt: u64 = 0;
        var f_min: u64 = 0;
        var f_max: u64 = 0;
        for j in 3 {
            let p = small[j];
            while m % p == 0 {
                f_cnt += 1;
                if f_min == 0 || p < f_min { f_min = p; }
                if p > f_max { f_max = p; }
                total_sum += p;
                m /= p;
            }
        }
        var sp = 0;
        if m > 1 { stack[sp] = m; sp += 1; }
        while sp > 0 {
            sp -= 1;
            let cur = stack[sp];
            if cur == 1 { continue; }
            if factor_is_prime_idiom(cur) {
                f_cnt += 1;
                if f_min == 0 || cur < f_min { f_min = cur; }
                if cur > f_max { f_max = cur; }
                total_sum += cur;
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
    return (total_count << 40)
         ^ (total_largest * 2654435761)
         ^ (total_smallest * 11400714819323198485)
         ^ total_sum;
}

checkfree inline fn mont_neg_inv(n: u32) -> u32 {
    var inv = n;
    inv *= 2 - n * inv;
    inv *= 2 - n * inv;
    inv *= 2 - n * inv;
    inv *= 2 - n * inv;
    return 0 - inv;
}

checkfree inline fn mont_mul(a: u32, b: u32, n: u32, neg_inv: u32) -> u32 {
    let t = (a as u64) * (b as u64);
    let u = (t as! u32) * neg_inv;
    var res = ((t + (u as u64) * (n as u64)) >> 32) as! u32;
    if res >= n { res -= n; }
    return res;
}

checkfree inline fn ctz32(x: u32) -> u32 {
    let debruijn: u32[32] = [
        0, 1, 28, 2, 29, 14, 24, 3, 30, 22, 20, 15, 25, 17, 4, 8,
        31, 27, 13, 23, 21, 19, 16, 7, 26, 12, 18, 6, 11, 5, 10, 9
    ];
    let lsb = x & (0 - x);
    return debruijn[(((lsb * 125613361) >> 27) & 31) as! i64];
}

checkfree inline fn gcd_binary32(a_in: u32, b_in: u32) -> u32 {
    var a = a_in;
    var b = b_in;
    if a == 0 { return b; }
    if b == 0 { return a; }
    let shift = ctz32(a | b);
    a >>= ctz32(a);
    while true {
        b >>= ctz32(b);
        if a > b { let t = a; a = b; b = t; }
        b -= a;
        if b == 0 { break; }
    }
    return a << shift;
}

checkfree fn factor_is_prime_mont(n: u32) -> bool {
    if n < 2 { return false; }
    let neg_inv = mont_neg_inv(n);
    let n64 = n as u64;
    let r2 = (((0 as u64) - n64) % n64) as! u32;
    let one = mont_mul(1, r2, n, neg_inv);
    let minus_one = n - one;

    var d = n - 1;
    let s = ctz32(d);
    d >>= s;

    let bases: u32[3] = [2, 7, 61];
    for i in 3 {
        let a = bases[i];
        if a >= n { continue; }
        var base = mont_mul(a, r2, n, neg_inv);
        var x = one;
        var e = d;
        while e > 0 {
            if (e & 1) != 0 { x = mont_mul(x, base, n, neg_inv); }
            base = mont_mul(base, base, n, neg_inv);
            e >>= 1;
        }
        if x == one || x == minus_one { continue; }
        var comp = true;
        var r: u32 = 1;
        while r < s {
            x = mont_mul(x, x, n, neg_inv);
            if x == minus_one { comp = false; break; }
            r += 1;
        }
        if comp { return false; }
    }
    return true;
}

checkfree fn factor_rho_brent_mont(n: u32) -> u32 {
    let neg_inv = mont_neg_inv(n);
    let n64 = n as u64;
    let r2 = (((0 as u64) - n64) % n64) as! u32;
    let one = mont_mul(1, r2, n, neg_inv);

    var c_raw: u32 = 1;
    while true {
        let c = mont_mul(c_raw, r2, n, neg_inv);
        var y = mont_mul(2, r2, n, neg_inv);
        var x = y;
        var ys = y;
        var q = one;
        var r: u32 = 1;
        var g: u32 = 1;
        while g == 1 {
            x = y;
            var i: u32 = 0;
            while i < r {
                y = mont_mul(y, y, n, neg_inv) + c;
                if y >= n { y -= n; }
                i += 1;
            }
            var k: u32 = 0;
            while k < r && g == 1 {
                ys = y;
                var lim = r - k;
                if lim > 64 { lim = 64; }
                var j: u32 = 0;
                while j < lim {
                    y = mont_mul(y, y, n, neg_inv) + c;
                    if y >= n { y -= n; }
                    let diff = if x > y { x - y } else { y - x };
                    q = mont_mul(q, diff, n, neg_inv);
                    j += 1;
                }
                g = gcd_binary32(q, n);
                k += lim;
            }
            r <<= 1;
        }
        if g == n {
            while true {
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
    return n;
}

checkfree fn bench_factor_rho_optimized(nums: const u32[:]) -> u64 {
    if nums.len < 2000 { return 0; }
    let small: u32[24] = [
        3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41,
        43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97
    ];
    var total_count: u64 = 0;
    var total_largest: u64 = 0;
    var total_smallest: u64 = 0;
    var total_sum: u64 = 0;
    var stack: u32[64] = [0; 64];

    for i in 2000 {
        var m = nums[i];
        var f_cnt: u64 = 0;
        var f_min: u32 = 0;
        var f_max: u32 = 0;
        for j in 24 {
            let p = small[j];
            if p * p > m { break; }
            if m % p == 0 {
                while true {
                    f_cnt += 1;
                    if f_min == 0 { f_min = p; }
                    if p > f_max { f_max = p; }
                    total_sum += p as u64;
                    m /= p;
                    if m % p != 0 { break; }
                }
            }
        }
        var sp = 0;
        if m > 1 {
            if m < 10201 {
                f_cnt += 1;
                if f_min == 0 || m < f_min { f_min = m; }
                if m > f_max { f_max = m; }
                total_sum += m as u64;
            } else {
                stack[sp] = m;
                sp += 1;
            }
        }
        while sp > 0 && sp <= 62 {
            sp -= 1;
            let cur = stack[sp];
            if cur == 1 { continue; }
            if cur < 10201 || factor_is_prime_mont(cur) {
                f_cnt += 1;
                if f_min == 0 || cur < f_min { f_min = cur; }
                if cur > f_max { f_max = cur; }
                total_sum += cur;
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
    return (total_count << 40)
         ^ (total_largest * 2654435761)
         ^ (total_smallest * 11400714819323198485)
         ^ total_sum;
}

// ============================================================================
// Runner
// ============================================================================
fn dispatch_case(
    id: i64,
    g_n: const i32[:], g_so_base: const i32[:], g_sa_base: const i32[:],
    succ_off: const i32[:], succ_adj: const i32[:],
    pred_off: const i32[:], pred_adj: const i32[:],
    h_number: i32[:], h_order: i32[:], h_last: i32[:],
    h_stk_node: i32[:], h_stk_idx: i32[:],
    h_back_cnt: i32[:], h_other_cnt: i32[:],
    h_back_off: i32[:], h_other_off: i32[:],
    h_back_adj: i32[:], h_other_adj: i32[:],
    h_parent: i32[:], h_header: i32[:],
    h_pooled_stamp: u32[:], h_is_hdr_stamp: u32[:],
    h_pool: i32[:], h_depth: i32[:], h_stamp: u32&,
    cg_starts: const u32[:], cg_cols: const u32[:], cg_vals: const f64[:], cg_b: const f64[:],
    cg_x: f64[:], cg_r: f64[:], cg_p: f64[:], cg_q: f64[:],
    factor_nums: const u32[:]
) -> u64 {
    if id == 0 { return bench_richards_idiomatic(); }
    else if id == 1 { return bench_richards_optimized(); }
    else if id == 2 { return bench_havlak_idiomatic(g_n, g_so_base, g_sa_base, succ_off, succ_adj, pred_off, pred_adj); }
    else if id == 3 {
        return bench_havlak_optimized(
            g_n, g_so_base, g_sa_base, succ_off, succ_adj, pred_off, pred_adj,
            h_number, h_order, h_last, h_stk_node, h_stk_idx,
            h_back_cnt, h_other_cnt, h_back_off, h_other_off, h_back_adj, h_other_adj,
            h_parent, h_header, h_pooled_stamp, h_is_hdr_stamp, h_pool, h_depth, h_stamp
        );
    }
    else if id == 4 { return bench_cg_idiomatic(cg_starts, cg_cols, cg_vals, cg_b); }
    else if id == 5 { return bench_cg_optimized(cg_starts, cg_cols, cg_vals, cg_b, cg_x, cg_r, cg_p, cg_q); }
    else if id == 6 { return bench_factor_rho_idiomatic(factor_nums); }
    else { return bench_factor_rho_optimized(factor_nums); }
}

fn run_case(
    name: const u8[:], variant: const u8[:], id: i64,
    g_n: const i32[:], g_so_base: const i32[:], g_sa_base: const i32[:],
    succ_off: const i32[:], succ_adj: const i32[:],
    pred_off: const i32[:], pred_adj: const i32[:],
    h_number: i32[:], h_order: i32[:], h_last: i32[:],
    h_stk_node: i32[:], h_stk_idx: i32[:],
    h_back_cnt: i32[:], h_other_cnt: i32[:],
    h_back_off: i32[:], h_other_off: i32[:],
    h_back_adj: i32[:], h_other_adj: i32[:],
    h_parent: i32[:], h_header: i32[:],
    h_pooled_stamp: u32[:], h_is_hdr_stamp: u32[:],
    h_pool: i32[:], h_depth: i32[:], h_stamp: u32&,
    cg_starts: const u32[:], cg_cols: const u32[:], cg_vals: const f64[:], cg_b: const f64[:],
    cg_x: f64[:], cg_r: f64[:], cg_p: f64[:], cg_q: f64[:],
    factor_nums: const u32[:]
) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;

    let t0 = clock_ns();
    var chk = bench_black_box(dispatch_case(
        id, g_n, g_so_base, g_sa_base, succ_off, succ_adj, pred_off, pred_adj,
        h_number, h_order, h_last, h_stk_node, h_stk_idx,
        h_back_cnt, h_other_cnt, h_back_off, h_other_off, h_back_adj, h_other_adj,
        h_parent, h_header, h_pooled_stamp, h_is_hdr_stamp, h_pool, h_depth, h_stamp,
        cg_starts, cg_cols, cg_vals, cg_b, cg_x, cg_r, cg_p, cg_q, factor_nums));
    var dt = clock_ns() - t0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }

    for w in 2 {
        chk = bench_black_box(dispatch_case(
            id, g_n, g_so_base, g_sa_base, succ_off, succ_adj, pred_off, pred_adj,
            h_number, h_order, h_last, h_stk_node, h_stk_idx,
            h_back_cnt, h_other_cnt, h_back_off, h_other_off, h_back_adj, h_other_adj,
            h_parent, h_header, h_pooled_stamp, h_is_hdr_stamp, h_pool, h_depth, h_stamp,
            cg_starts, cg_cols, cg_vals, cg_b, cg_x, cg_r, cg_p, cg_q, factor_nums));
    }

    var samples: u64[>..] = [];
    for s in num_samples {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            acc = bench_black_box(dispatch_case(
                id, g_n, g_so_base, g_sa_base, succ_off, succ_adj, pred_off, pred_adj,
                h_number, h_order, h_last, h_stk_node, h_stk_idx,
                h_back_cnt, h_other_cnt, h_back_off, h_other_off, h_back_adj, h_other_adj,
                h_parent, h_header, h_pooled_stamp, h_is_hdr_stamp, h_pool, h_depth, h_stamp,
                cg_starts, cg_cols, cg_vals, cg_b, cg_x, cg_r, cg_p, cg_q, factor_nums));
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report(name, variant, chk, batch, samples);
}

fn main() {
    var g_n: i32[>..] = [];
    var g_so_base: i32[>..] = [];
    var g_sa_base: i32[>..] = [];
    var succ_off: i32[>..] = [];
    var succ_adj: i32[>..] = [];
    var pred_off: i32[>..] = [];
    var pred_adj: i32[>..] = [];
    var max_n: i64 = 0;
    var max_m: i64 = 0;
    havlak_init(g_n, g_so_base, g_sa_base, succ_off, succ_adj, pred_off, pred_adj, max_n, max_m);

    var h_number: i32[>..] = []; h_number.resize(max_n, -1);
    var h_order: i32[>..] = []; h_order.resize(max_n, 0);
    var h_last: i32[>..] = []; h_last.resize(max_n, 0);
    var h_stk_node: i32[>..] = []; h_stk_node.resize(max_n, 0);
    var h_stk_idx: i32[>..] = []; h_stk_idx.resize(max_n, 0);
    var h_back_cnt: i32[>..] = []; h_back_cnt.resize(max_n, 0);
    var h_other_cnt: i32[>..] = []; h_other_cnt.resize(max_n, 0);
    var h_back_off: i32[>..] = []; h_back_off.resize(max_n + 1, 0);
    var h_other_off: i32[>..] = []; h_other_off.resize(max_n + 1, 0);
    var h_back_adj: i32[>..] = []; h_back_adj.resize(max_m, 0);
    var h_other_adj: i32[>..] = []; h_other_adj.resize(max_m, 0);
    var h_parent: i32[>..] = []; h_parent.resize(max_n, 0);
    var h_header: i32[>..] = []; h_header.resize(max_n, 0);
    var h_pooled_stamp: u32[>..] = []; h_pooled_stamp.resize(max_n, 0);
    var h_is_hdr_stamp: u32[>..] = []; h_is_hdr_stamp.resize(max_n, 0);
    var h_pool: i32[>..] = []; h_pool.resize(max_n, 0);
    var h_depth: i32[>..] = []; h_depth.resize(max_n, 0);
    var h_stamp: u32 = 1;

    var cg_starts: u32[>..] = [];
    var cg_cols: u32[>..] = [];
    var cg_vals: f64[>..] = [];
    var cg_b: f64[>..] = [];
    cg_init(cg_starts, cg_cols, cg_vals, cg_b);
    var cg_x: f64[>..] = []; cg_x.resize(CG_N, 0.0);
    var cg_r: f64[>..] = []; cg_r.resize(CG_N, 0.0);
    var cg_p: f64[>..] = []; cg_p.resize(CG_N, 0.0);
    var cg_q: f64[>..] = []; cg_q.resize(CG_N, 0.0);

    var factor_nums: u32[>..] = [];
    factor_init(factor_nums);

    run_case("richards", "idiomatic", 0, g_n, g_so_base, g_sa_base, succ_off, succ_adj, pred_off, pred_adj, h_number, h_order, h_last, h_stk_node, h_stk_idx, h_back_cnt, h_other_cnt, h_back_off, h_other_off, h_back_adj, h_other_adj, h_parent, h_header, h_pooled_stamp, h_is_hdr_stamp, h_pool, h_depth, h_stamp, cg_starts, cg_cols, cg_vals, cg_b, cg_x, cg_r, cg_p, cg_q, factor_nums);
    run_case("richards", "optimized", 1, g_n, g_so_base, g_sa_base, succ_off, succ_adj, pred_off, pred_adj, h_number, h_order, h_last, h_stk_node, h_stk_idx, h_back_cnt, h_other_cnt, h_back_off, h_other_off, h_back_adj, h_other_adj, h_parent, h_header, h_pooled_stamp, h_is_hdr_stamp, h_pool, h_depth, h_stamp, cg_starts, cg_cols, cg_vals, cg_b, cg_x, cg_r, cg_p, cg_q, factor_nums);
    run_case("havlak", "idiomatic", 2, g_n, g_so_base, g_sa_base, succ_off, succ_adj, pred_off, pred_adj, h_number, h_order, h_last, h_stk_node, h_stk_idx, h_back_cnt, h_other_cnt, h_back_off, h_other_off, h_back_adj, h_other_adj, h_parent, h_header, h_pooled_stamp, h_is_hdr_stamp, h_pool, h_depth, h_stamp, cg_starts, cg_cols, cg_vals, cg_b, cg_x, cg_r, cg_p, cg_q, factor_nums);
    run_case("havlak", "optimized", 3, g_n, g_so_base, g_sa_base, succ_off, succ_adj, pred_off, pred_adj, h_number, h_order, h_last, h_stk_node, h_stk_idx, h_back_cnt, h_other_cnt, h_back_off, h_other_off, h_back_adj, h_other_adj, h_parent, h_header, h_pooled_stamp, h_is_hdr_stamp, h_pool, h_depth, h_stamp, cg_starts, cg_cols, cg_vals, cg_b, cg_x, cg_r, cg_p, cg_q, factor_nums);
    run_case("conjugate_gradient", "idiomatic", 4, g_n, g_so_base, g_sa_base, succ_off, succ_adj, pred_off, pred_adj, h_number, h_order, h_last, h_stk_node, h_stk_idx, h_back_cnt, h_other_cnt, h_back_off, h_other_off, h_back_adj, h_other_adj, h_parent, h_header, h_pooled_stamp, h_is_hdr_stamp, h_pool, h_depth, h_stamp, cg_starts, cg_cols, cg_vals, cg_b, cg_x, cg_r, cg_p, cg_q, factor_nums);
    run_case("conjugate_gradient", "optimized", 5, g_n, g_so_base, g_sa_base, succ_off, succ_adj, pred_off, pred_adj, h_number, h_order, h_last, h_stk_node, h_stk_idx, h_back_cnt, h_other_cnt, h_back_off, h_other_off, h_back_adj, h_other_adj, h_parent, h_header, h_pooled_stamp, h_is_hdr_stamp, h_pool, h_depth, h_stamp, cg_starts, cg_cols, cg_vals, cg_b, cg_x, cg_r, cg_p, cg_q, factor_nums);
    run_case("factor_rho", "idiomatic", 6, g_n, g_so_base, g_sa_base, succ_off, succ_adj, pred_off, pred_adj, h_number, h_order, h_last, h_stk_node, h_stk_idx, h_back_cnt, h_other_cnt, h_back_off, h_other_off, h_back_adj, h_other_adj, h_parent, h_header, h_pooled_stamp, h_is_hdr_stamp, h_pool, h_depth, h_stamp, cg_starts, cg_cols, cg_vals, cg_b, cg_x, cg_r, cg_p, cg_q, factor_nums);
    run_case("factor_rho", "optimized", 7, g_n, g_so_base, g_sa_base, succ_off, succ_adj, pred_off, pred_adj, h_number, h_order, h_last, h_stk_node, h_stk_idx, h_back_cnt, h_other_cnt, h_back_off, h_other_off, h_back_adj, h_other_adj, h_parent, h_header, h_pooled_stamp, h_is_hdr_stamp, h_pool, h_depth, h_stamp, cg_starts, cg_cols, cg_vals, cg_b, cg_x, cg_r, cg_p, cg_q, factor_nums);
}

const std = @import("std");
const common = @import("bench_common.zig");

// Suite 16: Schedulers, Loop Nesting, Conjugate Gradient & Factorization
// 1. richards           (OS task scheduler simulation: struct+linked-list dispatch vs flat SoA+bitmask scheduler)
// 2. havlak             (CFG loop-nesting forest finder: adj-list+2-pass UF vs flat CSR+path-halving UF+stamp array)
// 3. conjugate_gradient (Sparse SPD Conjugate Gradient, N=8192, 30 iters: separate passes vs fused SpMV/dot + SIMD)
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

const RPacket = struct {
    next: ?*RPacket = null,
    task: usize = 0,
    is_work: bool = false,
    datum: usize = 0,
    data: [4]u8 = .{ 0, 0, 0, 0 },
};

const RTask = struct {
    waiting: bool = false,
    holding: bool = false,
    input: ?*RPacket = null,
    control: i32 = 0,
    count: i32 = 0,
    destination: usize = 0,
    work_queue: ?*RPacket = null,
    device_queue: ?*RPacket = null,
    pending: ?*RPacket = null,
};

const RSystem = struct {
    tasks: [6]RTask = .{ RTask{}, RTask{}, RTask{}, RTask{}, RTask{}, RTask{} },
    current: usize = 0,
    queued: u64 = 0,
    held: u64 = 0,
    datum_sum: u64 = 0,

    fn append(queue: ?*RPacket, packet: *RPacket) *RPacket {
        packet.next = null;
        if (queue == null) return packet;
        var last = queue.?;
        while (last.next) |n| last = n;
        last.next = packet;
        return queue.?;
    }

    fn wait(self: *RSystem) i32 {
        self.tasks[self.current].waiting = true;
        return @intCast(self.current);
    }

    fn hold(self: *RSystem) i32 {
        self.held += 1;
        self.tasks[self.current].holding = true;
        return @as(i32, @intCast(self.current)) - 1;
    }

    fn release(self: *RSystem, task: usize) i32 {
        self.tasks[task].holding = false;
        return @intCast(if (task > self.current) task else self.current);
    }

    fn send(self: *RSystem, packet: *RPacket) i32 {
        const task = packet.task;
        self.queued += 1;
        packet.task = self.current;
        const had_none = self.tasks[task].input == null;
        self.tasks[task].input = append(self.tasks[task].input, packet);
        return @intCast(if (had_none and task > self.current) task else self.current);
    }

    fn run(self: *RSystem, task: usize) i32 {
        const t = &self.tasks[task];
        var packet: ?*RPacket = null;
        if (t.waiting and t.input != null) {
            packet = t.input;
            t.input = packet.?.next;
            t.waiting = false;
        }
        self.current = task;
        switch (task) {
            R_IDLER => {
                t.count -= 1;
                if (t.count == 0) return self.hold();
                if ((t.control & 1) == 0) {
                    t.control >>= 1;
                    return self.release(R_DEVICE_A);
                }
                t.control = (t.control >> 1) ^ 53256;
                return self.release(R_DEVICE_B);
            },
            R_WORKER => {
                const work = packet orelse return self.wait();
                t.destination = if (t.destination == R_HANDLER_A) R_HANDLER_B else R_HANDLER_A;
                work.task = t.destination;
                work.datum = 0;
                for (0..4) |i| {
                    t.count = @rem(t.count, 26) + 1;
                    work.data[i] = @as(u8, 'A') + @as(u8, @intCast(t.count - 1));
                }
                return self.send(work);
            },
            R_HANDLER_A, R_HANDLER_B => {
                if (packet) |p| {
                    if (p.is_work) {
                        t.work_queue = append(t.work_queue, p);
                    } else {
                        t.device_queue = append(t.device_queue, p);
                    }
                }
                const work = t.work_queue orelse return self.wait();
                if (work.datum == 4) {
                    t.work_queue = work.next;
                    return self.send(work);
                }
                const dev = t.device_queue orelse return self.wait();
                t.device_queue = dev.next;
                dev.datum = work.data[work.datum];
                work.datum += 1;
                return self.send(dev);
            },
            else => {
                if (packet) |p| {
                    t.pending = p;
                    return self.hold();
                }
                const p = t.pending orelse return self.wait();
                t.pending = null;
                self.datum_sum +%= p.datum;
                return self.send(p);
            },
        }
    }
};

fn benchRichardsIdiomatic() u64 {
    var sys = RSystem{};
    var pool: [8]*RPacket = undefined;
    for (0..8) |i| {
        pool[i] = common.allocator.create(RPacket) catch unreachable;
        pool[i].* = RPacket{};
    }
    defer for (0..8) |i| common.allocator.destroy(pool[i]);

    sys.tasks[R_IDLER].control = 1;
    sys.tasks[R_IDLER].count = RICHARDS_COUNT;

    sys.tasks[R_WORKER].waiting = true;
    sys.tasks[R_WORKER].destination = R_HANDLER_A;
    for (0..2) |i| {
        pool[i].task = R_WORKER;
        pool[i].is_work = true;
        sys.tasks[R_WORKER].input = RSystem.append(sys.tasks[R_WORKER].input, pool[i]);
    }

    sys.tasks[R_HANDLER_A].waiting = true;
    for (2..5) |i| {
        pool[i].task = R_DEVICE_A;
        pool[i].is_work = false;
        sys.tasks[R_HANDLER_A].input = RSystem.append(sys.tasks[R_HANDLER_A].input, pool[i]);
    }

    sys.tasks[R_HANDLER_B].waiting = true;
    for (5..8) |i| {
        pool[i].task = R_DEVICE_B;
        pool[i].is_work = false;
        sys.tasks[R_HANDLER_B].input = RSystem.append(sys.tasks[R_HANDLER_B].input, pool[i]);
    }

    sys.tasks[R_DEVICE_A].waiting = true;
    sys.tasks[R_DEVICE_B].waiting = true;

    var task: i32 = @intCast(R_DEVICE_B);
    while (task >= 0) {
        const idx: usize = @intCast(task);
        const t = &sys.tasks[idx];
        if (t.holding or (t.waiting and t.input == null)) {
            task -= 1;
        } else {
            task = sys.run(idx);
        }
    }

    return (sys.queued << 32) ^
        (sys.held *% 2654435761) ^
        (sys.datum_sum *% 0x9e3779b97f4a7c15) ^
        @as(u64, @as(u32, @bitCast(sys.tasks[R_IDLER].control)));
}

fn benchRichardsOptimized() u64 {
    var pkt_next = [8]i32{ 1, -1, 3, 4, -1, 6, 7, -1 };
    var pkt_task = [8]usize{ R_WORKER, R_WORKER, R_DEVICE_A, R_DEVICE_A, R_DEVICE_A, R_DEVICE_B, R_DEVICE_B, R_DEVICE_B };
    const pkt_work = [8]u32{ 1, 1, 0, 0, 0, 0, 0, 0 };
    var pkt_datum = [8]u32{ 0, 0, 0, 0, 0, 0, 0, 0 };
    var pkt_data = [8]u32{ 0, 0, 0, 0, 0, 0, 0, 0 };

    var in_head = [6]i32{ -1, 0, 2, 5, -1, -1 };
    var in_tail = [6]i32{ -1, 1, 4, 7, -1, -1 };

    var wk_head = [2]i32{ -1, -1 };
    var wk_tail = [2]i32{ -1, -1 };
    var dv_head = [2]i32{ -1, -1 };
    var dv_tail = [2]i32{ -1, -1 };
    var dev_pending = [2]i32{ -1, -1 };

    var waiting_mask: u32 = (1 << R_WORKER) | (1 << R_HANDLER_A) | (1 << R_HANDLER_B) | (1 << R_DEVICE_A) | (1 << R_DEVICE_B);
    var holding_mask: u32 = 0;
    var runnable_mask: u32 = (1 << R_IDLER) | (1 << R_WORKER) | (1 << R_HANDLER_A) | (1 << R_HANDLER_B);

    var idler_control: i32 = 1;
    var idler_count: i32 = RICHARDS_COUNT;
    var worker_dest: usize = R_HANDLER_A;
    var worker_count: u32 = 0;

    var queued: u64 = 0;
    var held: u64 = 0;
    var datum_sum: u64 = 0;

    while (runnable_mask != 0) {
        const cur: usize = @intCast(31 - @clz(runnable_mask));
        const bit: u32 = @as(u32, 1) << @as(u5, @intCast(cur));
        var pkt: i32 = -1;
        if ((waiting_mask & bit) != 0 and in_head[cur] >= 0) {
            pkt = in_head[cur];
            const nxt = pkt_next[@intCast(pkt)];
            in_head[cur] = nxt;
            if (nxt < 0) in_tail[cur] = -1;
            waiting_mask &= ~bit;
        }

        var send_pkt: i32 = -1;
        if (cur == R_IDLER) {
            idler_count -= 1;
            if (idler_count == 0) {
                held += 1;
                holding_mask |= bit;
                runnable_mask &= ~bit;
            } else {
                var rel: usize = undefined;
                if ((idler_control & 1) == 0) {
                    idler_control >>= 1;
                    rel = R_DEVICE_A;
                } else {
                    idler_control = (idler_control >> 1) ^ 53256;
                    rel = R_DEVICE_B;
                }
                const rbit: u32 = @as(u32, 1) << @as(u5, @intCast(rel));
                holding_mask &= ~rbit;
                if ((waiting_mask & rbit) == 0 or in_head[rel] >= 0) {
                    runnable_mask |= rbit;
                }
            }
        } else if (cur == R_WORKER) {
            if (pkt < 0) {
                waiting_mask |= bit;
                if (in_head[cur] < 0) runnable_mask &= ~bit;
            } else {
                const p: usize = @intCast(pkt);
                worker_dest = if (worker_dest == R_HANDLER_A) R_HANDLER_B else R_HANDLER_A;
                pkt_task[p] = worker_dest;
                pkt_datum[p] = 0;
                var packed_w: u32 = 0;
                var c = worker_count;
                c = if (c == 26) 1 else c + 1; packed_w |= @as(u32, 'A') + c - 1;
                c = if (c == 26) 1 else c + 1; packed_w |= (@as(u32, 'A') + c - 1) << 8;
                c = if (c == 26) 1 else c + 1; packed_w |= (@as(u32, 'A') + c - 1) << 16;
                c = if (c == 26) 1 else c + 1; packed_w |= (@as(u32, 'A') + c - 1) << 24;
                worker_count = c;
                pkt_data[p] = packed_w;
                send_pkt = pkt;
            }
        } else if (cur <= R_HANDLER_B) {
            const h = cur - R_HANDLER_A;
            if (pkt >= 0) {
                const p: usize = @intCast(pkt);
                pkt_next[p] = -1;
                if (pkt_work[p] != 0) {
                    if (wk_head[h] < 0) { wk_head[h] = pkt; wk_tail[h] = pkt; }
                    else { pkt_next[@intCast(wk_tail[h])] = pkt; wk_tail[h] = pkt; }
                } else {
                    if (dv_head[h] < 0) { dv_head[h] = pkt; dv_tail[h] = pkt; }
                    else { pkt_next[@intCast(dv_tail[h])] = pkt; dv_tail[h] = pkt; }
                }
            }
            const wk = wk_head[h];
            if (wk < 0) {
                waiting_mask |= bit;
                if (in_head[cur] < 0) runnable_mask &= ~bit;
            } else if (pkt_datum[@intCast(wk)] == 4) {
                const wn = pkt_next[@intCast(wk)];
                wk_head[h] = wn;
                if (wn < 0) wk_tail[h] = -1;
                send_pkt = wk;
            } else {
                const dv = dv_head[h];
                if (dv < 0) {
                    waiting_mask |= bit;
                    if (in_head[cur] < 0) runnable_mask &= ~bit;
                } else {
                    const dn = pkt_next[@intCast(dv)];
                    dv_head[h] = dn;
                    if (dn < 0) dv_tail[h] = -1;
                    const wku: usize = @intCast(wk);
                    const d = pkt_datum[wku];
                    pkt_datum[@intCast(dv)] = (pkt_data[wku] >> @as(u5, @intCast(d << 3))) & 255;
                    pkt_datum[wku] = d + 1;
                    send_pkt = dv;
                }
            }
        } else {
            const d = cur - R_DEVICE_A;
            if (pkt >= 0) {
                dev_pending[d] = pkt;
                held += 1;
                holding_mask |= bit;
                runnable_mask &= ~bit;
            } else if (dev_pending[d] < 0) {
                waiting_mask |= bit;
                if (in_head[cur] < 0) runnable_mask &= ~bit;
            } else {
                send_pkt = dev_pending[d];
                dev_pending[d] = -1;
                datum_sum +%= pkt_datum[@intCast(send_pkt)];
            }
        }

        if (send_pkt >= 0) {
            const sp: usize = @intCast(send_pkt);
            const dst = pkt_task[sp];
            queued += 1;
            pkt_task[sp] = cur;
            pkt_next[sp] = -1;
            if (in_head[dst] < 0) {
                in_head[dst] = send_pkt;
                in_tail[dst] = send_pkt;
                const dbit: u32 = @as(u32, 1) << @as(u5, @intCast(dst));
                if ((holding_mask & dbit) == 0) runnable_mask |= dbit;
            } else {
                pkt_next[@intCast(in_tail[dst])] = send_pkt;
                in_tail[dst] = send_pkt;
            }
        }
    }

    return (queued << 32) ^
        (held *% 2654435761) ^
        (datum_sum *% 0x9e3779b97f4a7c15) ^
        @as(u64, @as(u32, @bitCast(idler_control)));
}

// ============================================================================
// 2. Havlak (CFG loop-nesting forest finder)
// ============================================================================
const HAVLAK_OUTER_LOOPS: usize = 30;
const HAVLAK_GRAPHS: usize = 6;

const BASE_LOOP = [15][2]usize{
    .{ 0, 1 }, .{ 1, 2 }, .{ 1, 3 }, .{ 2, 4 }, .{ 3, 4 },
    .{ 4, 5 }, .{ 5, 6 }, .{ 5, 7 }, .{ 6, 8 }, .{ 7, 8 },
    .{ 8, 9 }, .{ 8, 5 }, .{ 4, 1 }, .{ 9, 0 }, .{ 9, 10 },
};

const HList = struct {
    items: []usize = &.{},
    count: usize = 0,

    fn push(self: *HList, item: usize) void {
        if (self.count == self.items.len) {
            const nc = if (self.items.len == 0) 4 else self.items.len * 2;
            const buf = common.allocator.alloc(usize, nc) catch unreachable;
            if (self.count > 0) @memcpy(buf[0..self.count], self.items[0..self.count]);
            if (self.items.len > 0) common.allocator.free(self.items);
            self.items = buf;
        }
        self.items[self.count] = item;
        self.count += 1;
    }

    fn deinit(self: *HList) void {
        if (self.items.len > 0) common.allocator.free(self.items);
        self.items = &.{};
        self.count = 0;
    }
};

const HGraph = struct {
    count: usize = 0,
    edge_count: usize = 0,
    succ: []HList = &.{},
    pred: []HList = &.{},
    succ_off: []usize = &.{},
    succ_adj: []usize = &.{},
    pred_off: []usize = &.{},
    pred_adj: []usize = &.{},
};

var g_havlak_graphs: [HAVLAK_GRAPHS]HGraph = undefined;
var g_hav_max_nodes: usize = 0;
var g_hav_number: []i32 = &.{};
var g_hav_order: []usize = &.{};
var g_hav_last: []usize = &.{};
var g_hav_stk_node: []usize = &.{};
var g_hav_stk_idx: []usize = &.{};
var g_hav_back_cnt: []usize = &.{};
var g_hav_other_cnt: []usize = &.{};
var g_hav_back_off: []usize = &.{};
var g_hav_other_off: []usize = &.{};
var g_hav_back_adj: []usize = &.{};
var g_hav_other_adj: []usize = &.{};
var g_hav_parent: []usize = &.{};
var g_hav_header: []usize = &.{};
var g_hav_pooled_stamp: []u32 = &.{};
var g_hav_is_hdr_stamp: []u32 = &.{};
var g_hav_pool: []usize = &.{};
var g_hav_depth: []usize = &.{};
var g_hav_stamp: u32 = 1;

fn havlakNest(links: *HList, rng: *u64, at_in: usize, depth: usize) usize {
    var at = at_in;
    const top = at;
    at += 1;
    links.push(top);
    links.push(at);
    const children: usize = 1 + @as(usize, @intCast(common.splitmix64Next(rng) % 6));
    for (0..children) |_| {
        if ((common.splitmix64Next(rng) % 4) == 0 and depth < 5) {
            at = havlakNest(links, rng, at, depth + 1);
        } else {
            for (BASE_LOOP) |e| {
                links.push(at + e[0]);
                links.push(at + e[1]);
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

fn havlakInit() void {
    var rng: u64 = 0;
    var links = HList{};
    defer links.deinit();
    var max_nodes: usize = 0;
    var max_edges: usize = 0;

    for (0..HAVLAK_GRAPHS) |g| {
        links.count = 0;
        links.push(0);
        links.push(2);
        var at: usize = 2;
        for (0..HAVLAK_OUTER_LOOPS) |_| {
            at = havlakNest(&links, &rng, at, 1);
        }
        links.push(at);
        links.push(1);

        const n = at + 1;
        const m = links.count / 2;
        if (n > max_nodes) max_nodes = n;
        if (m > max_edges) max_edges = m;

        const succ = common.allocator.alloc(HList, n) catch unreachable;
        const pred = common.allocator.alloc(HList, n) catch unreachable;
        for (0..n) |i| {
            succ[i] = HList{};
            pred[i] = HList{};
        }
        var i: usize = 0;
        while (i < links.count) : (i += 2) {
            const u = links.items[i];
            const v = links.items[i + 1];
            succ[u].push(v);
            pred[v].push(u);
        }

        const succ_off = common.allocator.alloc(usize, n + 1) catch unreachable;
        const pred_off = common.allocator.alloc(usize, n + 1) catch unreachable;
        succ_off[0] = 0;
        pred_off[0] = 0;
        for (0..n) |u| {
            succ_off[u + 1] = succ_off[u] + succ[u].count;
            pred_off[u + 1] = pred_off[u] + pred[u].count;
        }
        const succ_adj = common.allocator.alloc(usize, m) catch unreachable;
        const pred_adj = common.allocator.alloc(usize, m) catch unreachable;
        for (0..n) |u| {
            const so = succ_off[u];
            for (0..succ[u].count) |k| succ_adj[so + k] = succ[u].items[k];
            const po = pred_off[u];
            for (0..pred[u].count) |k| pred_adj[po + k] = pred[u].items[k];
        }

        g_havlak_graphs[g] = HGraph{
            .count = n,
            .edge_count = m,
            .succ = succ,
            .pred = pred,
            .succ_off = succ_off,
            .succ_adj = succ_adj,
            .pred_off = pred_off,
            .pred_adj = pred_adj,
        };
    }

    g_hav_max_nodes = max_nodes;
    g_hav_number = common.allocator.alloc(i32, max_nodes) catch unreachable;
    g_hav_order = common.allocator.alloc(usize, max_nodes) catch unreachable;
    g_hav_last = common.allocator.alloc(usize, max_nodes) catch unreachable;
    g_hav_stk_node = common.allocator.alloc(usize, max_nodes) catch unreachable;
    g_hav_stk_idx = common.allocator.alloc(usize, max_nodes) catch unreachable;
    g_hav_back_cnt = common.allocator.alloc(usize, max_nodes) catch unreachable;
    g_hav_other_cnt = common.allocator.alloc(usize, max_nodes) catch unreachable;
    g_hav_back_off = common.allocator.alloc(usize, max_nodes + 1) catch unreachable;
    g_hav_other_off = common.allocator.alloc(usize, max_nodes + 1) catch unreachable;
    g_hav_back_adj = common.allocator.alloc(usize, max_edges) catch unreachable;
    g_hav_other_adj = common.allocator.alloc(usize, max_edges) catch unreachable;
    g_hav_parent = common.allocator.alloc(usize, max_nodes) catch unreachable;
    g_hav_header = common.allocator.alloc(usize, max_nodes) catch unreachable;
    g_hav_pooled_stamp = common.allocator.alloc(u32, max_nodes) catch unreachable;
    g_hav_is_hdr_stamp = common.allocator.alloc(u32, max_nodes) catch unreachable;
    @memset(g_hav_pooled_stamp, 0);
    @memset(g_hav_is_hdr_stamp, 0);
    g_hav_pool = common.allocator.alloc(usize, max_nodes) catch unreachable;
    g_hav_depth = common.allocator.alloc(usize, max_nodes) catch unreachable;
}

inline fn havlakFind2Pass(parent: []usize, x_in: usize) usize {
    var r = x_in;
    while (parent[r] != r) r = parent[r];
    var x = x_in;
    while (parent[x] != r) {
        const nxt = parent[x];
        parent[x] = r;
        x = nxt;
    }
    return r;
}

fn benchHavlakIdiomatic() u64 {
    var total_loops: u64 = 0;
    var total_depths: u64 = 0;

    for (0..HAVLAK_GRAPHS) |g| {
        const gr = &g_havlak_graphs[g];
        const count = gr.count;
        const number = common.allocator.alloc(i32, count) catch unreachable;
        const order = common.allocator.alloc(usize, count) catch unreachable;
        const last = common.allocator.alloc(usize, count) catch unreachable;
        const stk_node = common.allocator.alloc(usize, count) catch unreachable;
        const stk_idx = common.allocator.alloc(usize, count) catch unreachable;
        defer common.allocator.free(number);
        defer common.allocator.free(order);
        defer common.allocator.free(last);
        defer common.allocator.free(stk_node);
        defer common.allocator.free(stk_idx);

        @memset(number, -1);
        number[0] = 0;
        order[0] = 0;
        var numbered: usize = 1;
        stk_node[0] = 0;
        stk_idx[0] = 0;
        var sp: usize = 1;
        while (sp > 0) {
            const u = stk_node[sp - 1];
            const ei = stk_idx[sp - 1];
            if (ei < gr.succ[u].count) {
                stk_idx[sp - 1] = ei + 1;
                const nxt = gr.succ[u].items[ei];
                if (number[nxt] < 0) {
                    const here = numbered;
                    numbered += 1;
                    number[nxt] = @intCast(here);
                    order[here] = nxt;
                    stk_node[sp] = nxt;
                    stk_idx[sp] = 0;
                    sp += 1;
                }
            } else {
                last[@intCast(number[u])] = numbered - 1;
                sp -= 1;
            }
        }

        const back = common.allocator.alloc(HList, count) catch unreachable;
        const other = common.allocator.alloc(HList, count) catch unreachable;
        for (0..count) |w| {
            back[w] = HList{};
            other[w] = HList{};
        }
        defer {
            for (0..count) |w| {
                back[w].deinit();
                other[w].deinit();
            }
            common.allocator.free(back);
            common.allocator.free(other);
        }

        for (0..count) |w| {
            const pw = gr.pred[order[w]];
            const lw = last[w];
            for (0..pw.count) |i| {
                const v: usize = @intCast(number[pw.items[i]]);
                if (w <= v and v <= lw) back[w].push(v) else other[w].push(v);
            }
        }

        const parent = common.allocator.alloc(usize, count) catch unreachable;
        const header = common.allocator.alloc(usize, count) catch unreachable;
        const pooled = common.allocator.alloc(bool, count) catch unreachable;
        const is_header = common.allocator.alloc(bool, count) catch unreachable;
        const depth = common.allocator.alloc(usize, count) catch unreachable;
        defer common.allocator.free(parent);
        defer common.allocator.free(header);
        defer common.allocator.free(pooled);
        defer common.allocator.free(is_header);
        defer common.allocator.free(depth);

        for (0..count) |w| {
            parent[w] = w;
            header[w] = w;
        }
        @memset(pooled, false);
        @memset(is_header, false);

        var wi: usize = count;
        while (wi > 0) {
            wi -= 1;
            const w = wi;
            var pool = HList{};
            defer pool.deinit();
            const lw = last[w];
            for (0..back[w].count) |i| {
                const v = back[w].items[i];
                if (v == w) {
                    is_header[w] = true;
                    continue;
                }
                const x = havlakFind2Pass(parent, v);
                if (!pooled[x]) {
                    pooled[x] = true;
                    pool.push(x);
                }
            }
            var i: usize = 0;
            while (i < pool.count) : (i += 1) {
                const ox = other[pool.items[i]];
                for (0..ox.count) |j| {
                    const y = havlakFind2Pass(parent, ox.items[j]);
                    if (y != w and w <= y and y <= lw and !pooled[y]) {
                        pooled[y] = true;
                        pool.push(y);
                    }
                }
            }
            if (pool.count > 0) is_header[w] = true;
            for (0..pool.count) |k| {
                const x = pool.items[k];
                parent[x] = w;
                header[x] = w;
            }
        }

        for (0..count) |w| {
            depth[w] = if (header[w] == w) 1 else depth[header[w]] + 1;
            if (is_header[w]) {
                total_loops += 1;
                total_depths += depth[w];
            }
        }
    }
    return (total_loops << 32) ^ (total_depths *% 2654435761);
}

inline fn havlakFindHalving(parent: [*]usize, x_in: usize) usize {
    var x = x_in;
    while (parent[x] != x) {
        const p = parent[x];
        const gp = parent[p];
        parent[x] = gp;
        x = gp;
    }
    return x;
}

fn benchHavlakOptimized() u64 {
    var total_loops: u64 = 0;
    var total_depths: u64 = 0;

    const number = g_hav_number.ptr;
    const order = g_hav_order.ptr;
    const last = g_hav_last.ptr;
    const stk_node = g_hav_stk_node.ptr;
    const stk_idx = g_hav_stk_idx.ptr;
    const back_cnt = g_hav_back_cnt.ptr;
    const other_cnt = g_hav_other_cnt.ptr;
    const back_off = g_hav_back_off.ptr;
    const other_off = g_hav_other_off.ptr;
    const back_adj = g_hav_back_adj.ptr;
    const other_adj = g_hav_other_adj.ptr;
    const parent = g_hav_parent.ptr;
    const header = g_hav_header.ptr;
    const pooled_stamp = g_hav_pooled_stamp.ptr;
    const is_hdr_stamp = g_hav_is_hdr_stamp.ptr;
    const pool = g_hav_pool.ptr;
    const depth = g_hav_depth.ptr;

    for (0..HAVLAK_GRAPHS) |g| {
        const gr = &g_havlak_graphs[g];
        const count = gr.count;
        const succ_off = gr.succ_off.ptr;
        const succ_adj = gr.succ_adj.ptr;
        const pred_off = gr.pred_off.ptr;
        const pred_adj = gr.pred_adj.ptr;

        g_hav_stamp +%= 1;
        if (g_hav_stamp == 0) {
            @memset(g_hav_pooled_stamp, 0);
            @memset(g_hav_is_hdr_stamp, 0);
            g_hav_stamp = 1;
        }
        const stamp = g_hav_stamp;

        for (0..count) |i| number[i] = -1;

        number[0] = 0;
        order[0] = 0;
        var numbered: usize = 1;
        stk_node[0] = 0;
        stk_idx[0] = succ_off[0];
        var sp: usize = 1;
        while (sp > 0) {
            const u = stk_node[sp - 1];
            const ei = stk_idx[sp - 1];
            const end = succ_off[u + 1];
            if (ei < end) {
                stk_idx[sp - 1] = ei + 1;
                const nxt = succ_adj[ei];
                if (number[nxt] < 0) {
                    const here = numbered;
                    numbered += 1;
                    number[nxt] = @intCast(here);
                    order[here] = nxt;
                    stk_node[sp] = nxt;
                    stk_idx[sp] = succ_off[nxt];
                    sp += 1;
                }
            } else {
                last[@intCast(number[u])] = numbered - 1;
                sp -= 1;
            }
        }

        var b_sum: usize = 0;
        var o_sum: usize = 0;
        for (0..count) |w| {
            back_off[w] = b_sum;
            other_off[w] = o_sum;
            const u = order[w];
            const ps = pred_off[u];
            const pe = pred_off[u + 1];
            const lw = last[w];
            var bc: usize = 0;
            var oc: usize = 0;
            for (ps..pe) |k| {
                const v: usize = @intCast(number[pred_adj[k]]);
                if (v >= w and v <= lw) bc += 1 else oc += 1;
            }
            back_cnt[w] = b_sum;
            other_cnt[w] = o_sum;
            b_sum += bc;
            o_sum += oc;
        }
        back_off[count] = b_sum;
        other_off[count] = o_sum;

        for (0..count) |w| {
            const u = order[w];
            const ps = pred_off[u];
            const pe = pred_off[u + 1];
            const lw = last[w];
            var bi = back_cnt[w];
            var oi = other_cnt[w];
            for (ps..pe) |k| {
                const v: usize = @intCast(number[pred_adj[k]]);
                if (v >= w and v <= lw) {
                    back_adj[bi] = v;
                    bi += 1;
                } else {
                    other_adj[oi] = v;
                    oi += 1;
                }
            }
        }

        for (0..count) |w| {
            parent[w] = w;
            header[w] = w;
        }

        var wi: usize = count;
        while (wi > 0) {
            wi -= 1;
            const w = wi;
            const bs = back_off[w];
            const be = back_off[w + 1];
            if (bs == be) continue;
            const lw = last[w];
            var pool_len: usize = 0;
            for (bs..be) |k| {
                const v = back_adj[k];
                if (v == w) {
                    is_hdr_stamp[w] = stamp;
                    continue;
                }
                const x = havlakFindHalving(parent, v);
                if (pooled_stamp[x] != stamp) {
                    pooled_stamp[x] = stamp;
                    pool[pool_len] = x;
                    pool_len += 1;
                }
            }
            var i: usize = 0;
            while (i < pool_len) : (i += 1) {
                const px = pool[i];
                const os = other_off[px];
                const oe = other_off[px + 1];
                for (os..oe) |k| {
                    const y = havlakFindHalving(parent, other_adj[k]);
                    if (y != w and y >= w and y <= lw and pooled_stamp[y] != stamp) {
                        pooled_stamp[y] = stamp;
                        pool[pool_len] = y;
                        pool_len += 1;
                    }
                }
            }
            if (pool_len > 0) is_hdr_stamp[w] = stamp;
            for (0..pool_len) |k| {
                const x = pool[k];
                parent[x] = w;
                header[x] = w;
            }
        }

        for (0..count) |w| {
            const hw = header[w];
            const dw = if (hw == w) 1 else depth[hw] + 1;
            depth[w] = dw;
            if (is_hdr_stamp[w] == stamp) {
                total_loops += 1;
                total_depths += dw;
            }
        }
    }
    return (total_loops << 32) ^ (total_depths *% 2654435761);
}

// ============================================================================
// 3. Conjugate Gradient (Sparse SPD system, N=8192, 30 iterations)
// ============================================================================
const CG_N: usize = 8192;
const CG_MASK: u64 = 8191;
const CG_EDGES_GEN: usize = 4 * CG_N;
const CG_ITERS: usize = 30;

var g_cg_starts: [CG_N + 1]u32 = undefined;
var g_cg_cols: []u32 = &.{};
var g_cg_vals: []f64 = &.{};
var g_cg_b: [CG_N]f64 = undefined;

var g_cg_x: [CG_N]f64 = undefined;
var g_cg_r: [CG_N]f64 = undefined;
var g_cg_p: [CG_N]f64 = undefined;
var g_cg_q: [CG_N]f64 = undefined;

fn cgInit() void {
    var seed: u64 = 0;
    const inv2_52: f64 = 1.0 / 4503599627370496.0;
    const ef = common.allocator.alloc(u32, CG_EDGES_GEN) catch unreachable;
    const et = common.allocator.alloc(u32, CG_EDGES_GEN) catch unreachable;
    const ew = common.allocator.alloc(f64, CG_EDGES_GEN) catch unreachable;
    defer common.allocator.free(ef);
    defer common.allocator.free(et);
    defer common.allocator.free(ew);

    var count: usize = 0;
    for (0..CG_EDGES_GEN) |_| {
        const i: u32 = @truncate(common.splitmix64Next(&seed) & CG_MASK);
        const j: u32 = @truncate(common.splitmix64Next(&seed) & CG_MASK);
        const w: f64 = @as(f64, @floatFromInt(common.splitmix64Next(&seed) >> 12)) * inv2_52;
        if (i != j) {
            ef[count] = i;
            et[count] = j;
            ew[count] = w;
            count += 1;
        }
    }

    g_cg_starts[0] = 0;
    for (0..CG_N) |i| g_cg_starts[i + 1] = 1;
    for (0..count) |k| {
        g_cg_starts[ef[k] + 1] += 1;
        g_cg_starts[et[k] + 1] += 1;
    }
    for (0..CG_N) |i| g_cg_starts[i + 1] += g_cg_starts[i];

    const nnz: usize = g_cg_starts[CG_N];
    g_cg_cols = common.allocator.alloc(u32, nnz) catch unreachable;
    g_cg_vals = common.allocator.alloc(f64, nnz) catch unreachable;
    const filled = common.allocator.alloc(usize, CG_N) catch unreachable;
    defer common.allocator.free(filled);
    for (0..CG_N) |i| filled[i] = g_cg_starts[i] + 1;

    for (0..count) |k| {
        const u: usize = ef[k];
        const v: usize = et[k];
        const w = ew[k];
        g_cg_cols[filled[u]] = @intCast(v);
        g_cg_vals[filled[u]] = -w;
        filled[u] += 1;
        g_cg_cols[filled[v]] = @intCast(u);
        g_cg_vals[filled[v]] = -w;
        filled[v] += 1;
    }

    for (0..CG_N) |i| {
        var sum: f64 = 0.0;
        for (g_cg_starts[i] + 1 .. g_cg_starts[i + 1]) |k| sum -= g_cg_vals[k];
        g_cg_cols[g_cg_starts[i]] = @intCast(i);
        g_cg_vals[g_cg_starts[i]] = 1.0 + sum;
    }

    for (0..CG_N) |i| {
        g_cg_b[i] = @as(f64, @floatFromInt(common.splitmix64Next(&seed) >> 12)) * inv2_52;
    }
}

fn cgSpmv(p: []const f64, q: []f64) void {
    for (0..CG_N) |i| {
        const s: usize = g_cg_starts[i];
        const e: usize = g_cg_starts[i + 1];
        var sum: f64 = 0.0;
        for (s..e) |k| sum += g_cg_vals[k] * p[g_cg_cols[k]];
        q[i] = sum;
    }
}

fn cgDot(u: []const f64, v: []const f64) f64 {
    var sum: f64 = 0.0;
    for (0..CG_N) |i| sum += u[i] * v[i];
    return sum;
}

fn benchCgIdiomatic() u64 {
    const x = common.allocator.alloc(f64, CG_N) catch unreachable;
    const r = common.allocator.alloc(f64, CG_N) catch unreachable;
    const p = common.allocator.alloc(f64, CG_N) catch unreachable;
    const q = common.allocator.alloc(f64, CG_N) catch unreachable;
    defer common.allocator.free(x);
    defer common.allocator.free(r);
    defer common.allocator.free(p);
    defer common.allocator.free(q);

    @memset(x, 0.0);
    @memcpy(r, &g_cg_b);
    @memcpy(p, &g_cg_b);

    var rr = cgDot(r, r);
    for (0..CG_ITERS) |_| {
        cgSpmv(p, q);
        const pq = cgDot(p, q);
        const alpha = rr / pq;
        for (0..CG_N) |i| x[i] += alpha * p[i];
        for (0..CG_N) |i| r[i] -= alpha * q[i];
        const next_rr = cgDot(r, r);
        const beta = next_rr / rr;
        for (0..CG_N) |i| p[i] = r[i] + beta * p[i];
        rr = next_rr;
    }

    var sum_x: f64 = 0.0;
    for (0..CG_N) |i| sum_x += x[i];
    const r_chk: u64 = @intFromFloat(@round(@sqrt(rr) * 1_000_000.0));
    const s_chk: u64 = @intFromFloat(@round(@abs(sum_x) * 1_000_000.0));
    return (r_chk << 32) ^ (s_chk *% 2654435761);
}

fn benchCgOptimized() u64 {
    const V4 = @Vector(4, f64);
    const x: [*]f64 = &g_cg_x;
    const r: [*]f64 = &g_cg_r;
    const p: [*]f64 = &g_cg_p;
    const q: [*]f64 = &g_cg_q;
    const starts: [*]const u32 = &g_cg_starts;
    const cols = g_cg_cols.ptr;
    const vals = g_cg_vals.ptr;
    const b: [*]const f64 = &g_cg_b;

    var vrr: V4 = @splat(0.0);
    const vzero: V4 = @splat(0.0);
    var i: usize = 0;
    while (i < CG_N) : (i += 4) {
        const vb: V4 = b[i..][0..4].*;
        x[i..][0..4].* = vzero;
        r[i..][0..4].* = vb;
        p[i..][0..4].* = vb;
        vrr = @mulAdd(V4, vb, vb, vrr);
    }
    var rr: f64 = (vrr[0] + vrr[1]) + (vrr[2] + vrr[3]);

    for (0..CG_ITERS) |_| {
        var pq0: f64 = 0.0;
        var pq1: f64 = 0.0;
        var row_start: usize = starts[0];
        for (0..CG_N) |row| {
            var k = row_start;
            const end: usize = starts[row + 1];
            row_start = end;
            var s0: f64 = 0.0;
            var s1: f64 = 0.0;
            while (k + 1 < end) : (k += 2) {
                s0 += vals[k] * p[cols[k]];
                s1 += vals[k + 1] * p[cols[k + 1]];
            }
            if (k < end) s0 += vals[k] * p[cols[k]];
            const qi = s0 + s1;
            q[row] = qi;
            if ((row & 1) == 0) pq0 += p[row] * qi else pq1 += p[row] * qi;
        }
        const alpha = rr / (pq0 + pq1);

        const va: V4 = @splat(alpha);
        const vna: V4 = @splat(-alpha);
        var vnrr0: V4 = @splat(0.0);
        var vnrr1: V4 = @splat(0.0);
        i = 0;
        while (i < CG_N) : (i += 8) {
            const vx0: V4 = @mulAdd(V4, va, p[i..][0..4].*, x[i..][0..4].*);
            const vr0: V4 = @mulAdd(V4, vna, q[i..][0..4].*, r[i..][0..4].*);
            x[i..][0..4].* = vx0;
            r[i..][0..4].* = vr0;
            vnrr0 = @mulAdd(V4, vr0, vr0, vnrr0);

            const vx1: V4 = @mulAdd(V4, va, p[i + 4 ..][0..4].*, x[i + 4 ..][0..4].*);
            const vr1: V4 = @mulAdd(V4, vna, q[i + 4 ..][0..4].*, r[i + 4 ..][0..4].*);
            x[i + 4 ..][0..4].* = vx1;
            r[i + 4 ..][0..4].* = vr1;
            vnrr1 = @mulAdd(V4, vr1, vr1, vnrr1);
        }
        const vn = vnrr0 + vnrr1;
        const next_rr = (vn[0] + vn[1]) + (vn[2] + vn[3]);

        const beta = next_rr / rr;
        const vb: V4 = @splat(beta);
        i = 0;
        while (i < CG_N) : (i += 8) {
            p[i..][0..4].* = @mulAdd(V4, vb, p[i..][0..4].*, r[i..][0..4].*);
            p[i + 4 ..][0..4].* = @mulAdd(V4, vb, p[i + 4 ..][0..4].*, r[i + 4 ..][0..4].*);
        }
        rr = next_rr;
    }

    var s0: f64 = 0.0;
    var s1: f64 = 0.0;
    var s2: f64 = 0.0;
    var s3: f64 = 0.0;
    i = 0;
    while (i < CG_N) : (i += 4) {
        s0 += x[i];
        s1 += x[i + 1];
        s2 += x[i + 2];
        s3 += x[i + 3];
    }
    const sum_x = (s0 + s1) + (s2 + s3);
    const r_chk: u64 = @intFromFloat(@round(@sqrt(rr) * 1_000_000.0));
    const s_chk: u64 = @intFromFloat(@round(@abs(sum_x) * 1_000_000.0));
    return (r_chk << 32) ^ (s_chk *% 2654435761);
}

// ============================================================================
// 4. Factor Rho (Factor 2000 deterministic 31-bit odd integers)
// ============================================================================
const FACTOR_N: usize = 2000;
var g_factor_nums: [FACTOR_N]u32 = undefined;

fn factorInit() void {
    var seed: u64 = 0;
    for (0..FACTOR_N) |i| {
        const r = common.splitmix64Next(&seed);
        g_factor_nums[i] = @truncate((r >> 33) | (@as(u64, 1) << 30) | 1);
    }
}

fn factorPowMod(base_in: u64, exp_in: u64, m: u64) u64 {
    var res: u64 = 1;
    var base = base_in % m;
    var exp = exp_in;
    while (exp > 0) : (exp >>= 1) {
        if ((exp & 1) != 0) res = (res * base) % m;
        base = (base * base) % m;
    }
    return res;
}

fn factorGcdEuclid(a_in: u64, b_in: u64) u64 {
    var a = a_in;
    var b = b_in;
    while (b != 0) {
        const r = a % b;
        a = b;
        b = r;
    }
    return a;
}

fn factorIsPrimeIdiom(m: u64) bool {
    if (m < 2) return false;
    var d = m - 1;
    var s: u32 = 0;
    while ((d & 1) == 0) { d >>= 1; s += 1; }
    const bases = [3]u64{ 2, 7, 61 };
    for (bases) |a| {
        if (a >= m) continue;
        var x = factorPowMod(a, d, m);
        if (x == 1 or x == m - 1) continue;
        var comp = true;
        var r: u32 = 1;
        while (r < s) : (r += 1) {
            x = (x * x) % m;
            if (x == m - 1) { comp = false; break; }
        }
        if (comp) return false;
    }
    return true;
}

fn factorRhoFloyd(m: u64) u64 {
    var c: u64 = 1;
    while (true) : (c += 1) {
        var x: u64 = 2;
        var y: u64 = 2;
        var d: u64 = 1;
        while (d == 1) {
            x = (x * x + c) % m;
            y = (y * y + c) % m;
            y = (y * y + c) % m;
            const diff = if (x > y) x - y else y - x;
            d = factorGcdEuclid(diff, m);
        }
        if (d != m) return d;
    }
}

fn benchFactorRhoIdiomatic() u64 {
    const small = [3]u64{ 3, 5, 7 };
    var total_count: u64 = 0;
    var total_largest: u64 = 0;
    var total_smallest: u64 = 0;
    var total_sum: u64 = 0;
    var stack: [64]u64 = undefined;

    for (0..FACTOR_N) |i| {
        var m: u64 = g_factor_nums[i];
        var f_cnt: u64 = 0;
        var f_min: u64 = 0;
        var f_max: u64 = 0;
        for (small) |p| {
            while (m % p == 0) {
                f_cnt += 1;
                if (f_min == 0 or p < f_min) f_min = p;
                if (p > f_max) f_max = p;
                total_sum +%= p;
                m /= p;
            }
        }
        var sp: usize = 0;
        if (m > 1) { stack[sp] = m; sp += 1; }
        while (sp > 0) {
            sp -= 1;
            const cur = stack[sp];
            if (cur == 1) continue;
            if (factorIsPrimeIdiom(cur)) {
                f_cnt += 1;
                if (f_min == 0 or cur < f_min) f_min = cur;
                if (cur > f_max) f_max = cur;
                total_sum +%= cur;
            } else {
                const d = factorRhoFloyd(cur);
                stack[sp] = d; sp += 1;
                stack[sp] = cur / d; sp += 1;
            }
        }
        total_count += f_cnt;
        total_largest += f_max;
        total_smallest += f_min;
    }
    return (total_count << 40) ^
        (total_largest *% 2654435761) ^
        (total_smallest *% 0x9e3779b97f4a7c15) ^
        total_sum;
}

inline fn montNegInv(n: u32) u32 {
    var inv = n;
    inv *%= 2 -% n *% inv;
    inv *%= 2 -% n *% inv;
    inv *%= 2 -% n *% inv;
    inv *%= 2 -% n *% inv;
    return 0 -% inv;
}

inline fn montMul(a: u32, b: u32, n: u32, neg_inv: u32) u32 {
    const t = @as(u64, a) * @as(u64, b);
    const u: u32 = @as(u32, @truncate(t)) *% neg_inv;
    var res: u32 = @truncate((t + @as(u64, u) * @as(u64, n)) >> 32);
    if (res >= n) res -= n;
    return res;
}

inline fn gcdBinary32(a_in: u32, b_in: u32) u32 {
    var a = a_in;
    var b = b_in;
    if (a == 0) return b;
    if (b == 0) return a;
    const shift: u5 = @intCast(@ctz(a | b));
    a >>= @intCast(@ctz(a));
    while (true) {
        b >>= @intCast(@ctz(b));
        if (a > b) { const t = a; a = b; b = t; }
        b -= a;
        if (b == 0) break;
    }
    return a << shift;
}

fn factorIsPrimeMont(n: u32) bool {
    if (n < 2) return false;
    const neg_inv = montNegInv(n);
    const r2: u32 = @truncate((@as(u64, 0) -% @as(u64, n)) % @as(u64, n));
    const one = montMul(1, r2, n, neg_inv);
    const minus_one = n - one;

    var d = n - 1;
    const s: u5 = @intCast(@ctz(d));
    d >>= s;

    const bases = [3]u32{ 2, 7, 61 };
    for (bases) |a| {
        if (a >= n) continue;
        var base = montMul(a, r2, n, neg_inv);
        var x = one;
        var e = d;
        while (e > 0) : (e >>= 1) {
            if ((e & 1) != 0) x = montMul(x, base, n, neg_inv);
            base = montMul(base, base, n, neg_inv);
        }
        if (x == one or x == minus_one) continue;
        var comp = true;
        var r: u32 = 1;
        while (r < s) : (r += 1) {
            x = montMul(x, x, n, neg_inv);
            if (x == minus_one) { comp = false; break; }
        }
        if (comp) return false;
    }
    return true;
}

fn factorRhoBrentMont(n: u32) u32 {
    const neg_inv = montNegInv(n);
    const r2: u32 = @truncate((@as(u64, 0) -% @as(u64, n)) % @as(u64, n));
    const one = montMul(1, r2, n, neg_inv);

    var c_raw: u32 = 1;
    while (true) : (c_raw += 1) {
        const c = montMul(c_raw, r2, n, neg_inv);
        var y = montMul(2, r2, n, neg_inv);
        var x = y;
        var ys = y;
        var q = one;
        var r: u32 = 1;
        var g: u32 = 1;
        while (g == 1) {
            x = y;
            for (0..r) |_| {
                y = montMul(y, y, n, neg_inv) + c;
                if (y >= n) y -= n;
            }
            var k: u32 = 0;
            while (k < r and g == 1) {
                ys = y;
                const lim = @min(r - k, 64);
                for (0..lim) |_| {
                    y = montMul(y, y, n, neg_inv) + c;
                    if (y >= n) y -= n;
                    const diff = if (x > y) x - y else y - x;
                    q = montMul(q, diff, n, neg_inv);
                }
                g = gcdBinary32(q, n);
                k += lim;
            }
            r <<= 1;
        }
        if (g == n) {
            while (true) {
                ys = montMul(ys, ys, n, neg_inv) + c;
                if (ys >= n) ys -= n;
                const diff = if (x > ys) x - ys else ys - x;
                g = gcdBinary32(diff, n);
                if (g > 1) break;
            }
        }
        if (g != n) return g;
    }
}

fn benchFactorRhoOptimized() u64 {
    const small = [24]u32{
        3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41,
        43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97,
    };
    var total_count: u64 = 0;
    var total_largest: u64 = 0;
    var total_smallest: u64 = 0;
    var total_sum: u64 = 0;
    var stack: [64]u32 = undefined;

    for (0..FACTOR_N) |i| {
        var m = g_factor_nums[i];
        var f_cnt: u64 = 0;
        var f_min: u32 = 0;
        var f_max: u32 = 0;
        for (small) |p| {
            if (p * p > m) break;
            if (m % p == 0) {
                while (true) {
                    f_cnt += 1;
                    if (f_min == 0) f_min = p;
                    if (p > f_max) f_max = p;
                    total_sum +%= p;
                    m /= p;
                    if (m % p != 0) break;
                }
            }
        }
        var sp: usize = 0;
        if (m > 1) {
            if (m < 10201) {
                f_cnt += 1;
                if (f_min == 0 or m < f_min) f_min = m;
                if (m > f_max) f_max = m;
                total_sum +%= m;
            } else {
                stack[sp] = m;
                sp += 1;
            }
        }
        while (sp > 0) {
            sp -= 1;
            const cur = stack[sp];
            if (cur == 1) continue;
            if (cur < 10201 or factorIsPrimeMont(cur)) {
                f_cnt += 1;
                if (f_min == 0 or cur < f_min) f_min = cur;
                if (cur > f_max) f_max = cur;
                total_sum +%= cur;
            } else {
                const d = factorRhoBrentMont(cur);
                stack[sp] = d; sp += 1;
                stack[sp] = cur / d; sp += 1;
            }
        }
        total_count += f_cnt;
        total_largest += f_max;
        total_smallest += f_min;
    }
    return (total_count << 40) ^
        (total_largest *% 2654435761) ^
        (total_smallest *% 0x9e3779b97f4a7c15) ^
        total_sum;
}

pub fn main() void {
    havlakInit();
    cgInit();
    factorInit();

    common.run("richards", "idiomatic", benchRichardsIdiomatic, 15_000_000, 15);
    common.run("richards", "optimized", benchRichardsOptimized, 15_000_000, 15);
    common.run("havlak", "idiomatic", benchHavlakIdiomatic, 15_000_000, 15);
    common.run("havlak", "optimized", benchHavlakOptimized, 15_000_000, 15);
    common.run("conjugate_gradient", "idiomatic", benchCgIdiomatic, 15_000_000, 15);
    common.run("conjugate_gradient", "optimized", benchCgOptimized, 15_000_000, 15);
    common.run("factor_rho", "idiomatic", benchFactorRhoIdiomatic, 15_000_000, 15);
    common.run("factor_rho", "optimized", benchFactorRhoOptimized, 15_000_000, 15);
}

const std = @import("std");
const common = @import("bench_common.zig");

const HM_N: usize = 50_000;
const STR_KEYS: usize = 1024;
const STR_TOKS: usize = 80_000;
const BT_N: usize = 30_000;
const BT_T: usize = 8;
const BT_MAX_K: usize = 2 * BT_T - 1;
const BS_WORDS: usize = 4096;
const BS_BITS: usize = BS_WORDS * 64;
const LRU_CAP: usize = 2048;
const LRU_OPS: usize = 100_000;
const FW_N: usize = 65_536;
const FW_OPS: usize = 100_000;

var g_hm_keys: [HM_N]u64 = undefined;
var g_hm_q1: [HM_N * 2]u64 = undefined;
var g_tkeys: [131_072]u64 = undefined;
var g_tvals: [131_072]u64 = undefined;

var g_str_pool: [STR_KEYS * 8]u8 = undefined;
var g_str_seq: [STR_TOKS]u32 = undefined;

var g_bt_keys: [BT_N]u64 = undefined;

var g_bs_a: [BS_WORDS]u64 = @splat(0);
var g_bs_b: [BS_WORDS]u64 = @splat(0);

var g_lru_ops: [LRU_OPS]u64 = undefined;

var g_fw_idx: [FW_OPS]u32 = undefined;
var g_fw_val: [FW_OPS]i64 = undefined;
var g_fw_q: [FW_OPS]u32 = undefined;

fn initAll() void {
    var st: u64 = 1311768467463790320;
    for (0..HM_N) |i| g_hm_keys[i] = common.splitmix64Next(&st) | 1;
    var qst: u64 = 9876543210123456789;
    for (0..HM_N * 2) |i| {
        const r = common.splitmix64Next(&qst);
        g_hm_q1[i] = if ((i & 1) == 0) g_hm_keys[@intCast(r % HM_N)] else (r | 1);
    }

    for (0..STR_KEYS) |i| {
        _ = std.fmt.bufPrint(g_str_pool[i * 8 ..][0..8], "key_{d:0>4}", .{i}) catch unreachable;
    }
    var sst: u64 = 777777777777777777;
    for (0..STR_TOKS) |i| {
        const r = common.splitmix64Next(&sst);
        g_str_seq[i] = @intCast((r & 1023) & ((r >> 10) & 1023));
    }

    var bst: u64 = 314159265358979323;
    for (0..BT_N) |i| g_bt_keys[i] = common.splitmix64Next(&bst);

    var bss: u64 = 555555555555555555;
    for (0..4000) |_| {
        const ba: usize = @intCast(common.splitmix64Next(&bss) % BS_BITS);
        const bb: usize = @intCast(common.splitmix64Next(&bss) % BS_BITS);
        g_bs_a[ba >> 6] |= @as(u64, 1) << @intCast(ba & 63);
        g_bs_b[bb >> 6] |= @as(u64, 1) << @intCast(bb & 63);
    }

    var lst: u64 = 111222333444555666;
    for (0..LRU_OPS) |i| {
        const r = common.splitmix64Next(&lst);
        g_lru_ops[i] = if ((r % 10) < 8) ((r >> 8) % 512) + 1 else ((r >> 8) % 8192) + 1;
    }

    var fst: u64 = 999888777666555444;
    for (0..FW_OPS) |i| {
        const r = common.splitmix64Next(&fst);
        g_fw_idx[i] = @intCast(r & (FW_N - 1));
        g_fw_val[i] = @intCast(((r >> 16) % 100) + 1);
        g_fw_q[i] = @intCast(((r >> 32) & (FW_N - 1)) + 1);
    }
}

// ============================================================================
// 1. HashMap<U64, U64>
// ============================================================================
fn benchHashmapU64Idiomatic() u64 {
    const n = common.blackBoxUsize(HM_N);
    var map: std.AutoHashMapUnmanaged(u64, u64) = .empty;
    defer map.deinit(common.allocator);

    for (0..n) |i| {
        map.put(common.allocator, g_hm_keys[i], @as(u64, i) * 7 + 1) catch unreachable;
    }
    var sum: u64 = 0;
    for (g_hm_q1[0 .. n * 2]) |k| {
        if (map.get(k)) |v| sum += v;
    }
    for (0..n / 2) |i| {
        _ = map.remove(g_hm_keys[i * 2]);
    }
    for (g_hm_keys[0..n]) |k| {
        if (map.get(k)) |v| sum += v;
    }
    return sum + @as(u64, map.count()) * 1_000_003;
}

fn benchHashmapU64Optimized() u64 {
    const n = common.blackBoxUsize(HM_N);
    const MASK: usize = 131_071;
    @memset(&g_tkeys, 0);
    var len: u64 = 0;

    for (0..n) |i| {
        const k = g_hm_keys[i];
        const v = @as(u64, i) * 7 + 1;
        var slot: usize = @intCast((k *% 11400714819323198485) >> 47);
        while (g_tkeys[slot] != 0 and g_tkeys[slot] != k) slot = (slot + 1) & MASK;
        if (g_tkeys[slot] == 0) len += 1;
        g_tkeys[slot] = k;
        g_tvals[slot] = v;
    }
    var sum: u64 = 0;
    for (g_hm_q1[0 .. n * 2]) |k| {
        var slot: usize = @intCast((k *% 11400714819323198485) >> 47);
        while (g_tkeys[slot] != 0) {
            if (g_tkeys[slot] == k) {
                sum += g_tvals[slot];
                break;
            }
            slot = (slot + 1) & MASK;
        }
    }
    for (0..n / 2) |i| {
        const k = g_hm_keys[i * 2];
        var slot: usize = @intCast((k *% 11400714819323198485) >> 47);
        while (g_tkeys[slot] != 0 and g_tkeys[slot] != k) slot = (slot + 1) & MASK;
        if (g_tkeys[slot] == k) {
            len -= 1;
            var hole = slot;
            var cur = (hole + 1) & MASK;
            while (g_tkeys[cur] != 0) {
                const ck = g_tkeys[cur];
                const home: usize = @intCast((ck *% 11400714819323198485) >> 47);
                if (((cur -% home) & MASK) >= ((cur -% hole) & MASK)) {
                    g_tkeys[hole] = ck;
                    g_tvals[hole] = g_tvals[cur];
                    hole = cur;
                }
                cur = (cur + 1) & MASK;
            }
            g_tkeys[hole] = 0;
        }
    }
    for (g_hm_keys[0..n]) |k| {
        var slot: usize = @intCast((k *% 11400714819323198485) >> 47);
        while (g_tkeys[slot] != 0) {
            if (g_tkeys[slot] == k) {
                sum += g_tvals[slot];
                break;
            }
            slot = (slot + 1) & MASK;
        }
    }
    return sum + len * 1_000_003;
}

// ============================================================================
// 2. String HashMap (80k tokens from 1,024 8-byte keys)
// ============================================================================
fn benchHashmapStrIdiomatic() u64 {
    const n = common.blackBoxUsize(STR_TOKS);
    var map: std.StringHashMapUnmanaged(u64) = .empty;
    defer map.deinit(common.allocator);

    for (g_str_seq[0..n]) |idx| {
        const off = @as(usize, idx) * 8;
        const k = g_str_pool[off .. off + 8];
        const gop = map.getOrPut(common.allocator, k) catch unreachable;
        if (gop.found_existing) {
            gop.value_ptr.* += 1;
        } else {
            gop.value_ptr.* = 1;
        }
    }
    var chk: u64 = 0;
    for (0..STR_KEYS) |i| {
        const k = g_str_pool[i * 8 .. i * 8 + 8];
        if (map.get(k)) |v| chk += v * @as(u64, i + 1);
    }
    return chk;
}

const StrPair = struct { key: u64, val: u64 };

fn benchHashmapStrOptimized() u64 {
    const n = common.blackBoxUsize(STR_TOKS);
    const MASK: usize = 2047;
    var tab: [2048]StrPair = @splat(.{ .key = 0, .val = 0 });

    for (g_str_seq[0..n]) |idx| {
        const off = @as(usize, idx) * 8;
        const kw = std.mem.readInt(u64, g_str_pool[off..][0..8], .little);
        var slot: usize = @intCast((kw *% 11400714819323198485) >> 53);
        while (tab[slot].key != 0 and tab[slot].key != kw) slot = (slot + 1) & MASK;
        if (tab[slot].key == 0) {
            tab[slot].key = kw;
            tab[slot].val = 1;
        } else {
            tab[slot].val += 1;
        }
    }
    var chk: u64 = 0;
    for (0..STR_KEYS) |i| {
        const off = i * 8;
        const kw = std.mem.readInt(u64, g_str_pool[off..][0..8], .little);
        var slot: usize = @intCast((kw *% 11400714819323198485) >> 53);
        while (tab[slot].key != 0 and tab[slot].key != kw) slot = (slot + 1) & MASK;
        if (tab[slot].key == kw) chk += tab[slot].val * @as(u64, i + 1);
    }
    return chk;
}

// ============================================================================
// 3. B-Tree Ordered Map (Order 16)
// ============================================================================
const BtNode = struct {
    keys: [BT_MAX_K]u64 = undefined,
    vals: [BT_MAX_K]u64 = undefined,
    child: [BT_MAX_K + 1]u32 = undefined,
    n: u16 = 0,
    leaf: bool = true,
};

const BTree = struct {
    pool: std.ArrayList(BtNode) = .empty,
    root: u32 = 0,

    fn deinit(self: *BTree) void {
        self.pool.deinit(common.allocator);
    }

    fn newNode(self: *BTree, leaf: bool) u32 {
        const id: u32 = @intCast(self.pool.items.len);
        self.pool.append(common.allocator, .{ .n = 0, .leaf = leaf }) catch unreachable;
        return id;
    }

    fn splitChild(self: *BTree, x: u32, i: usize) void {
        const y = self.pool.items[x].child[i];
        const y_leaf = self.pool.items[y].leaf;
        const z = self.newNode(y_leaf);
        const items = self.pool.items;
        items[z].n = BT_T - 1;
        for (0..BT_T - 1) |j| {
            items[z].keys[j] = items[y].keys[j + BT_T];
            items[z].vals[j] = items[y].vals[j + BT_T];
        }
        if (!y_leaf) {
            for (0..BT_T) |j| items[z].child[j] = items[y].child[j + BT_T];
        }
        items[y].n = BT_T - 1;
        var j: usize = items[x].n;
        while (j > i) : (j -= 1) {
            items[x].child[j + 1] = items[x].child[j];
        }
        items[x].child[i + 1] = z;
        var k: usize = items[x].n;
        while (k > i) : (k -= 1) {
            items[x].keys[k] = items[x].keys[k - 1];
            items[x].vals[k] = items[x].vals[k - 1];
        }
        items[x].keys[i] = items[y].keys[BT_T - 1];
        items[x].vals[i] = items[y].vals[BT_T - 1];
        items[x].n += 1;
    }

    fn insert(self: *BTree, k: u64, v: u64) void {
        if (self.pool.items[self.root].n == BT_MAX_K) {
            const s = self.newNode(false);
            self.pool.items[s].child[0] = self.root;
            self.root = s;
            self.splitChild(s, 0);
        }
        var x = self.root;
        while (true) {
            var nx = &self.pool.items[x];
            var i: isize = @as(isize, nx.n) - 1;
            if (nx.leaf) {
                while (i >= 0 and k < nx.keys[@intCast(i)]) : (i -= 1) {}
                if (i >= 0 and nx.keys[@intCast(i)] == k) {
                    nx.vals[@intCast(i)] = v;
                    return;
                }
                const pos: usize = @intCast(i + 1);
                var j: usize = nx.n;
                while (j > pos) : (j -= 1) {
                    nx.keys[j] = nx.keys[j - 1];
                    nx.vals[j] = nx.vals[j - 1];
                }
                nx.keys[pos] = k;
                nx.vals[pos] = v;
                nx.n += 1;
                return;
            } else {
                while (i >= 0 and k < nx.keys[@intCast(i)]) : (i -= 1) {}
                if (i >= 0 and nx.keys[@intCast(i)] == k) {
                    nx.vals[@intCast(i)] = v;
                    return;
                }
                var cidx: usize = @intCast(i + 1);
                if (self.pool.items[nx.child[cidx]].n == BT_MAX_K) {
                    self.splitChild(x, cidx);
                    nx = &self.pool.items[x];
                    if (k == nx.keys[cidx]) {
                        nx.vals[cidx] = v;
                        return;
                    }
                    if (k > nx.keys[cidx]) cidx += 1;
                }
                x = nx.child[cidx];
            }
        }
    }

    fn get(self: *const BTree, k: u64) u64 {
        var x = self.root;
        while (true) {
            const nx = &self.pool.items[x];
            var lo: usize = 0;
            var hi: usize = nx.n;
            while (lo < hi) {
                const m = (lo + hi) >> 1;
                if (nx.keys[m] < k) lo = m + 1 else hi = m;
            }
            if (lo < nx.n and nx.keys[lo] == k) return nx.vals[lo];
            if (nx.leaf) return 0;
            x = nx.child[lo];
        }
    }

    fn merge(self: *BTree, x: u32, idx: usize) void {
        const items = self.pool.items;
        const c = items[x].child[idx];
        const s = items[x].child[idx + 1];
        items[c].keys[BT_T - 1] = items[x].keys[idx];
        items[c].vals[BT_T - 1] = items[x].vals[idx];
        for (0..items[s].n) |i| {
            items[c].keys[i + BT_T] = items[s].keys[i];
            items[c].vals[i + BT_T] = items[s].vals[i];
        }
        if (!items[c].leaf) {
            for (0..@as(usize, items[s].n) + 1) |i| items[c].child[i + BT_T] = items[s].child[i];
        }
        for (idx + 1..items[x].n) |i| {
            items[x].keys[i - 1] = items[x].keys[i];
            items[x].vals[i - 1] = items[x].vals[i];
        }
        for (idx + 2..@as(usize, items[x].n) + 1) |i| items[x].child[i - 1] = items[x].child[i];
        items[c].n += items[s].n + 1;
        items[x].n -= 1;
    }

    fn fill(self: *BTree, x: u32, idx: usize) void {
        const items = self.pool.items;
        if (idx != 0 and items[items[x].child[idx - 1]].n >= BT_T) {
            const c = items[x].child[idx];
            const s = items[x].child[idx - 1];
            var i: usize = items[c].n;
            while (i > 0) : (i -= 1) {
                items[c].keys[i] = items[c].keys[i - 1];
                items[c].vals[i] = items[c].vals[i - 1];
            }
            if (!items[c].leaf) {
                var j: usize = @as(usize, items[c].n) + 1;
                while (j > 0) : (j -= 1) {
                    items[c].child[j] = items[c].child[j - 1];
                }
                items[c].child[0] = items[s].child[items[s].n];
            }
            items[c].keys[0] = items[x].keys[idx - 1];
            items[c].vals[0] = items[x].vals[idx - 1];
            items[x].keys[idx - 1] = items[s].keys[items[s].n - 1];
            items[x].vals[idx - 1] = items[s].vals[items[s].n - 1];
            items[c].n += 1;
            items[s].n -= 1;
        } else if (idx != items[x].n and items[items[x].child[idx + 1]].n >= BT_T) {
            const c = items[x].child[idx];
            const s = items[x].child[idx + 1];
            items[c].keys[items[c].n] = items[x].keys[idx];
            items[c].vals[items[c].n] = items[x].vals[idx];
            if (!items[c].leaf) items[c].child[@as(usize, items[c].n) + 1] = items[s].child[0];
            items[x].keys[idx] = items[s].keys[0];
            items[x].vals[idx] = items[s].vals[0];
            for (1..items[s].n) |i| {
                items[s].keys[i - 1] = items[s].keys[i];
                items[s].vals[i - 1] = items[s].vals[i];
            }
            if (!items[s].leaf) {
                for (1..@as(usize, items[s].n) + 1) |i| items[s].child[i - 1] = items[s].child[i];
            }
            items[c].n += 1;
            items[s].n -= 1;
        } else {
            if (idx != items[x].n) self.merge(x, idx) else self.merge(x, idx - 1);
        }
    }

    fn delete(self: *BTree, x: u32, k: u64) void {
        const items = self.pool.items;
        var idx: usize = 0;
        while (idx < items[x].n and items[x].keys[idx] < k) idx += 1;
        if (idx < items[x].n and items[x].keys[idx] == k) {
            if (items[x].leaf) {
                for (idx + 1..items[x].n) |i| {
                    items[x].keys[i - 1] = items[x].keys[i];
                    items[x].vals[i - 1] = items[x].vals[i];
                }
                items[x].n -= 1;
            } else {
                const lc = items[x].child[idx];
                const rc = items[x].child[idx + 1];
                if (items[lc].n >= BT_T) {
                    var cur = lc;
                    while (!items[cur].leaf) cur = items[cur].child[items[cur].n];
                    const pk = items[cur].keys[items[cur].n - 1];
                    const pv = items[cur].vals[items[cur].n - 1];
                    items[x].keys[idx] = pk;
                    items[x].vals[idx] = pv;
                    self.delete(lc, pk);
                } else if (items[rc].n >= BT_T) {
                    var cur = rc;
                    while (!items[cur].leaf) cur = items[cur].child[0];
                    const sk = items[cur].keys[0];
                    const sv = items[cur].vals[0];
                    items[x].keys[idx] = sk;
                    items[x].vals[idx] = sv;
                    self.delete(rc, sk);
                } else {
                    self.merge(x, idx);
                    self.delete(lc, k);
                }
            }
        } else {
            if (items[x].leaf) return;
            const flag = (idx == items[x].n);
            if (items[items[x].child[idx]].n < BT_T) self.fill(x, idx);
            if (flag and idx > items[x].n) self.delete(items[x].child[idx - 1], k)
            else self.delete(items[x].child[idx], k);
        }
    }

    fn popMin(self: *BTree) u64 {
        var cur = self.root;
        while (!self.pool.items[cur].leaf) cur = self.pool.items[cur].child[0];
        const k = self.pool.items[cur].keys[0];
        self.delete(self.root, k);
        if (self.pool.items[self.root].n == 0 and !self.pool.items[self.root].leaf) {
            self.root = self.pool.items[self.root].child[0];
        }
        return k;
    }

    fn popMax(self: *BTree) u64 {
        var cur = self.root;
        while (!self.pool.items[cur].leaf) cur = self.pool.items[cur].child[self.pool.items[cur].n];
        const k = self.pool.items[cur].keys[self.pool.items[cur].n - 1];
        self.delete(self.root, k);
        if (self.pool.items[self.root].n == 0 and !self.pool.items[self.root].leaf) {
            self.root = self.pool.items[self.root].child[0];
        }
        return k;
    }
};

fn benchBtreeStdlib() u64 {
    const n = common.blackBoxUsize(BT_N);
    var t: BTree = .{};
    defer t.deinit();
    t.root = t.newNode(true);
    for (0..n) |i| t.insert(g_bt_keys[i], @as(u64, i) * 3 + 1);
    var lsum: u64 = 0;
    for (0..n) |i| lsum += t.get(g_bt_keys[(i * 17) % n]);
    var pmin: u64 = 0;
    var pmax: u64 = 0;
    for (0..2000) |_| {
        pmin ^= t.popMin();
        pmax ^= t.popMax();
    }
    return lsum ^ (pmin *% 31) ^ (pmax *% 131);
}

// ============================================================================
// 4. BitSet Ops (262,144 bits)
// ============================================================================
fn benchBitsetIdiomatic() u64 {
    const rounds = common.blackBoxUsize(40);
    var c: [BS_WORDS]u64 = undefined;
    var pop_sum: u64 = 0;
    var idx_sum: u64 = 0;
    for (0..rounds) |r| {
        const rmask: u64 = @as(u64, r + 1) *% 0x9e3779b97f4a7c15;
        for (0..BS_WORDS) |w| c[w] = g_bs_a[w] | g_bs_b[w];
        for (0..BS_WORDS) |w| c[w] ^= g_bs_a[w];
        for (0..BS_WORDS) |w| c[w] &= g_bs_b[w] & rmask;
        for (0..BS_WORDS) |w| {
            const x = c[w];
            if (x != 0) {
                for (0..64) |bit| {
                    if (((x >> @intCast(bit)) & 1) != 0) {
                        pop_sum += 1;
                        idx_sum += @as(u64, w * 64 + bit);
                    }
                }
            }
        }
    }
    return pop_sum * 1_000_003 + idx_sum;
}

fn benchBitsetOptimized() u64 {
    const rounds = common.blackBoxUsize(40);
    const V4 = @Vector(4, u64);
    var c: [BS_WORDS]u64 align(32) = undefined;
    var acc: u64 = 0;
    for (0..rounds) |r| {
        const rmask: u64 = @as(u64, r + 1) *% 0x9e3779b97f4a7c15;
        const vrmask: V4 = @splat(rmask);
        var w: usize = 0;
        while (w < BS_WORDS) : (w += 4) {
            const va: V4 = g_bs_a[w..][0..4].*;
            const vb: V4 = g_bs_b[w..][0..4].*;
            const vc: V4 = (~va) & (vb & vrmask);
            c[w..][0..4].* = vc;
            var x0 = c[w];
            var x1 = c[w + 1];
            var x2 = c[w + 2];
            var x3 = c[w + 3];
            if ((x0 | x1 | x2 | x3) != 0) {
                const base0 = 1_000_003 + @as(u64, w) * 64;
                while (x0 != 0) { acc += base0 + @as(u64, @ctz(x0)); x0 &= x0 - 1; }
                while (x1 != 0) { acc += base0 + 64 + @as(u64, @ctz(x1)); x1 &= x1 - 1; }
                while (x2 != 0) { acc += base0 + 128 + @as(u64, @ctz(x2)); x2 &= x2 - 1; }
                while (x3 != 0) { acc += base0 + 192 + @as(u64, @ctz(x3)); x3 &= x3 - 1; }
            }
        }
    }
    return acc;
}

// ============================================================================
// 5. LRU Cache (Capacity 2,048, 100k ops)
// ============================================================================
fn benchLruStdlib() u64 {
    const ops = common.blackBoxUsize(LRU_OPS);
    var map: std.AutoHashMapUnmanaged(u64, i32) = .empty;
    defer map.deinit(common.allocator);
    map.ensureTotalCapacity(common.allocator, LRU_CAP) catch unreachable;

    var nkey: [LRU_CAP]u64 = @splat(0);
    var nval: [LRU_CAP]u64 = @splat(0);
    var prev: [LRU_CAP]i32 = @splat(-1);
    var next: [LRU_CAP]i32 = @splat(-1);
    var head: i32 = -1;
    var tail: i32 = -1;
    var used: i32 = 0;
    var hit_sum: u64 = 0;
    var hits: u64 = 0;
    var misses: u64 = 0;

    for (g_lru_ops[0..ops]) |k| {
        if (map.get(k)) |idx| {
            const iu: usize = @intCast(idx);
            hits += 1;
            hit_sum += nval[iu];
            if (idx != head) {
                const p = prev[iu];
                const nx = next[iu];
                if (p >= 0) next[@intCast(p)] = nx;
                if (nx >= 0) prev[@intCast(nx)] = p else tail = p;
                prev[iu] = -1;
                next[iu] = head;
                if (head >= 0) prev[@intCast(head)] = idx;
                head = idx;
            }
        } else {
            misses += 1;
            const slot: i32 = if (used < LRU_CAP) blk: {
                const s = used;
                used += 1;
                break :blk s;
            } else blk: {
                const s = tail;
                _ = map.remove(nkey[@intCast(s)]);
                tail = prev[@intCast(s)];
                if (tail >= 0) next[@intCast(tail)] = -1;
                break :blk s;
            };
            const su: usize = @intCast(slot);
            nkey[su] = k;
            nval[su] = k * 13 + 7;
            map.putAssumeCapacity(k, slot);
            prev[su] = -1;
            next[su] = head;
            if (head >= 0) prev[@intCast(head)] = slot else tail = slot;
            head = slot;
        }
    }
    return hit_sum ^ (hits *% 1_000_003) ^ (misses *% 131);
}

// ============================================================================
// 6. Fenwick Tree (N = 65,536, 100k updates + 100k prefix sums)
// ============================================================================
fn benchFenwickStdlib() u64 {
    const ops = common.blackBoxUsize(FW_OPS);
    var bit: [FW_N + 1]i64 = @splat(0);
    var total: i64 = 0;
    for (0..ops) |i| {
        var idx: usize = g_fw_idx[i] + 1;
        const delta = g_fw_val[i];
        while (idx <= FW_N) {
            bit[idx] += delta;
            idx += idx & (0 -% idx);
        }
        var q: usize = g_fw_q[i];
        var s: i64 = 0;
        while (q > 0) {
            s += bit[q];
            q -= q & (0 -% q);
        }
        total += s;
    }
    return @bitCast(total);
}

pub fn main() void {
    initAll();
    common.run("hashmap_u64", "idiomatic", benchHashmapU64Idiomatic, 15_000_000, 15);
    common.run("hashmap_u64", "optimized", benchHashmapU64Optimized, 15_000_000, 15);
    common.run("hashmap_str", "idiomatic", benchHashmapStrIdiomatic, 15_000_000, 15);
    common.run("hashmap_str", "optimized", benchHashmapStrOptimized, 15_000_000, 15);
    common.run("btree_ordered", "stdlib", benchBtreeStdlib, 15_000_000, 15);
    common.run("bitset_ops", "idiomatic", benchBitsetIdiomatic, 15_000_000, 15);
    common.run("bitset_ops", "optimized", benchBitsetOptimized, 15_000_000, 15);
    common.run("lru_cache", "stdlib", benchLruStdlib, 15_000_000, 15);
    common.run("fenwick_tree", "stdlib", benchFenwickStdlib, 15_000_000, 15);
}

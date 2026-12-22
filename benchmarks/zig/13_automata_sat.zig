const std = @import("std");
const common = @import("bench_common.zig");

// Suite 13: Automata, Suffix Arrays, Regex NFA & 3-SAT
// 1. aho_corasick (500 patterns, 8-letter alphabet, 131072-byte text: classic fail-walk trie vs collapsed complete DFA + 4x scan)
// 2. suffix_array (N=16384 repetitive text + Kasai LCP: 2-pass counting sort vs 1-pass sa-reuse + padded rank + compressed sigma)
// 3. regex_nfa    (4096 x 64-byte log lines, 29-state Thompson NFA: state-set simulation vs 16-bit table-driven bitmask NFA)
// 4. sat_dpll     (32 random 3-SAT instances, 36 vars / 153 clauses, iterative DPLL: clause-scanning UP vs two-watched-literals)

// ============================================================================
// 1. Aho-Corasick Multi-Pattern Matching
// ============================================================================
const AC_LETTERS: usize = 8;
const AC_PATTERNS: usize = 500;
const AC_MAX_NODES: usize = 6144;
const AC_TEXT_LEN: usize = 131072;
const AC_MAX_PAT_BYTES: usize = AC_PATTERNS * 12;

var g_ac_pat_off: [AC_PATTERNS + 1]u32 = undefined;
var g_ac_pat_bytes: [AC_MAX_PAT_BYTES]u8 = undefined;
var g_ac_text: [AC_TEXT_LEN]u8 = undefined;

var g_ac_next: [AC_MAX_NODES * AC_LETTERS]u32 = undefined;
var g_ac_fail: [AC_MAX_NODES]u32 = undefined;
var g_ac_queue: [AC_MAX_NODES]u32 = undefined;
var g_ac_ending: [AC_PATTERNS]u32 = undefined;
var g_ac_outputs: [AC_MAX_NODES]u32 = undefined;
var g_ac_visits: [AC_MAX_NODES]u32 = undefined;

fn acInit() void {
    var seed: u64 = 0x1122334455667788;
    var off: u32 = 0;
    for (0..AC_PATTERNS) |p| {
        g_ac_pat_off[p] = off;
        const len: usize = 4 + @as(usize, @truncate(common.splitmix64Next(&seed) & 7));
        for (0..len) |_| {
            g_ac_pat_bytes[off] = @truncate(common.splitmix64Next(&seed) & 7);
            off += 1;
        }
    }
    g_ac_pat_off[AC_PATTERNS] = off;

    var at: usize = 0;
    while (at < AC_TEXT_LEN) : (at += 8) {
        const r = common.splitmix64Next(&seed);
        for (0..8) |i| {
            g_ac_text[at + i] = @truncate((r >> @as(u6, @intCast(8 * i))) & 7);
        }
    }
}

fn benchAhoCorasickIdiomatic() u64 {
    const next = common.allocator.alloc(u32, AC_MAX_NODES * AC_LETTERS) catch unreachable;
    const fail = common.allocator.alloc(u32, AC_MAX_NODES) catch unreachable;
    const queue = common.allocator.alloc(u32, AC_MAX_NODES) catch unreachable;
    const ending = common.allocator.alloc(u32, AC_PATTERNS) catch unreachable;
    const outputs = common.allocator.alloc(u32, AC_MAX_NODES) catch unreachable;
    const visits = common.allocator.alloc(u32, AC_MAX_NODES) catch unreachable;
    defer common.allocator.free(next);
    defer common.allocator.free(fail);
    defer common.allocator.free(queue);
    defer common.allocator.free(ending);
    defer common.allocator.free(outputs);
    defer common.allocator.free(visits);

    @memset(next, 0);
    @memset(fail, 0);
    @memset(outputs, 0);
    @memset(visits, 0);

    var nodes: u32 = 1;
    for (0..AC_PATTERNS) |p| {
        const start: usize = g_ac_pat_off[p];
        const end: usize = g_ac_pat_off[p + 1];
        var node: usize = 0;
        for (start..end) |i| {
            const c: usize = g_ac_pat_bytes[i];
            const slot = node * AC_LETTERS + c;
            if (next[slot] == 0) {
                next[slot] = nodes;
                nodes += 1;
            }
            node = next[slot];
        }
        ending[p] = @intCast(node);
        outputs[node] += 1;
    }

    var head: usize = 0;
    var tail: usize = 0;
    for (0..AC_LETTERS) |c| {
        if (next[c] != 0) {
            fail[next[c]] = 0;
            queue[tail] = next[c];
            tail += 1;
        }
    }
    while (head < tail) {
        const node: usize = queue[head];
        head += 1;
        const fn_node: usize = fail[node];
        outputs[node] += outputs[fn_node];
        for (0..AC_LETTERS) |c| {
            const child = next[node * AC_LETTERS + c];
            if (child != 0) {
                var f = fn_node;
                while (f != 0 and next[f * AC_LETTERS + c] == 0) {
                    f = fail[f];
                }
                fail[child] = next[f * AC_LETTERS + c];
                queue[tail] = child;
                tail += 1;
            }
        }
    }

    var matches: u64 = 0;
    var node: usize = 0;
    for (0..AC_TEXT_LEN) |i| {
        const c: usize = g_ac_text[i];
        while (node != 0 and next[node * AC_LETTERS + c] == 0) {
            node = fail[node];
        }
        node = next[node * AC_LETTERS + c];
        matches += outputs[node];
        visits[node] += 1;
    }

    var i = tail;
    while (i > 0) {
        i -= 1;
        const qn: usize = queue[i];
        visits[fail[qn]] += visits[qn];
    }

    var chk: u64 = 0;
    for (0..AC_PATTERNS) |p| {
        chk = chk *% 31 +% visits[ending[p]];
    }
    return chk ^ (matches *% 0x9e3779b97f4a7c15);
}

fn benchAhoCorasickOptimized() u64 {
    const next: [*]u32 = &g_ac_next;
    const fail: [*]u32 = &g_ac_fail;
    const queue: [*]u32 = &g_ac_queue;
    const ending: [*]u32 = &g_ac_ending;
    const outputs: [*]u32 = &g_ac_outputs;
    const visits: [*]u32 = &g_ac_visits;

    @memset(g_ac_next[0..AC_LETTERS], 0);
    outputs[0] = 0;
    var nodes: u32 = 1;

    for (0..AC_PATTERNS) |p| {
        const start: usize = g_ac_pat_off[p];
        const end: usize = g_ac_pat_off[p + 1];
        var node: usize = 0;
        for (start..end) |i| {
            const slot = (node << 3) | @as(usize, g_ac_pat_bytes[i]);
            var child = next[slot];
            if (child == 0) {
                child = nodes;
                nodes += 1;
                const cbase = @as(usize, child) << 3;
                next[cbase] = 0;
                next[cbase + 1] = 0;
                next[cbase + 2] = 0;
                next[cbase + 3] = 0;
                next[cbase + 4] = 0;
                next[cbase + 5] = 0;
                next[cbase + 6] = 0;
                next[cbase + 7] = 0;
                outputs[child] = 0;
                next[slot] = child;
            }
            node = child;
        }
        ending[p] = @intCast(node);
        outputs[node] += 1;
    }

    fail[0] = 0;
    var head: usize = 0;
    var tail: usize = 0;
    for (0..AC_LETTERS) |c| {
        const child = next[c];
        if (child != 0) {
            fail[child] = 0;
            queue[tail] = child;
            tail += 1;
        }
    }
    while (head < tail) {
        const node: usize = queue[head];
        head += 1;
        const fn_node: usize = fail[node];
        outputs[node] += outputs[fn_node];
        const nbase = node << 3;
        const fbase = fn_node << 3;
        for (0..AC_LETTERS) |c| {
            const child = next[nbase + c];
            const by_fail = next[fbase + c];
            if (child == 0) {
                next[nbase + c] = by_fail;
            } else {
                fail[child] = by_fail;
                queue[tail] = child;
                tail += 1;
            }
        }
    }

    @memset(g_ac_visits[0..nodes], 0);
    var matches: u64 = 0;
    var node: usize = 0;
    const text: [*]const u8 = &g_ac_text;
    var i: usize = 0;
    while (i < AC_TEXT_LEN) : (i += 4) {
        node = next[(node << 3) | @as(usize, text[i])];
        matches += outputs[node];
        visits[node] += 1;

        node = next[(node << 3) | @as(usize, text[i + 1])];
        matches += outputs[node];
        visits[node] += 1;

        node = next[(node << 3) | @as(usize, text[i + 2])];
        matches += outputs[node];
        visits[node] += 1;

        node = next[(node << 3) | @as(usize, text[i + 3])];
        matches += outputs[node];
        visits[node] += 1;
    }

    var j = tail;
    while (j > 0) {
        j -= 1;
        const qn: usize = queue[j];
        visits[fail[qn]] += visits[qn];
    }

    var chk: u64 = 0;
    for (0..AC_PATTERNS) |p| {
        chk = chk *% 31 +% visits[ending[p]];
    }
    return chk ^ (matches *% 0x9e3779b97f4a7c15);
}

// ============================================================================
// 2. Suffix Array Construction (Prefix Doubling) + Kasai LCP
// ============================================================================
const SA_N: usize = 16384;

var g_sa_text: [SA_N]u8 = undefined;
var g_sa_sa: [SA_N]u32 = undefined;
var g_sa_order: [SA_N]u32 = undefined;
var g_sa_rank_a: [SA_N * 2]u32 = undefined;
var g_sa_rank_b: [SA_N * 2]u32 = undefined;
var g_sa_count: [SA_N + 1]u32 = undefined;

fn saInit() void {
    var state: u64 = 0x2233445566778899;
    var at: usize = 0;
    while (at < SA_N) {
        const r = common.splitmix64Next(&state);
        if (at < 64 or (r & 3) == 0) {
            g_sa_text[at] = 'a' + @as(u8, @truncate((r >> 2) & 3));
            at += 1;
        } else {
            const count: usize = 8 + @as(usize, @intCast((r >> 4) % 56));
            const from: usize = @intCast((r >> 32) % @as(u64, at));
            for (0..count) |i| {
                if (at >= SA_N) break;
                g_sa_text[at] = g_sa_text[from + i];
                at += 1;
            }
        }
    }
}

fn saKasaiChecksum(text: [*]const u8, sa: [*]const u32, inv: [*]u32) u64 {
    for (0..SA_N) |r| {
        inv[sa[r]] = @intCast(r);
    }
    var lcp_sum: u64 = 0;
    var lcp_max: u64 = 0;
    var h: usize = 0;
    for (0..SA_N) |i| {
        const r: usize = inv[i];
        if (r == 0) {
            h = 0;
            continue;
        }
        const j: usize = sa[r - 1];
        while (i + h < SA_N and j + h < SA_N and text[i + h] == text[j + h]) {
            h += 1;
        }
        lcp_sum += @as(u64, h);
        if (@as(u64, h) > lcp_max) lcp_max = @as(u64, h);
        if (h > 0) h -= 1;
    }
    var fnv: u64 = 0xcbf29ce484222325;
    for (0..SA_N) |r| {
        fnv = (fnv ^ @as(u64, sa[r])) *% 0x100000001b3;
    }
    return fnv ^ (lcp_sum *% 0x9e3779b97f4a7c15) ^ (lcp_max << 32);
}

fn benchSuffixArrayIdiomatic() u64 {
    const sa = common.allocator.alloc(u32, SA_N) catch unreachable;
    const order = common.allocator.alloc(u32, SA_N) catch unreachable;
    const rank = common.allocator.alloc(u32, SA_N) catch unreachable;
    const next_rank = common.allocator.alloc(u32, SA_N) catch unreachable;
    const count = common.allocator.alloc(u32, SA_N + 1) catch unreachable;
    defer common.allocator.free(sa);
    defer common.allocator.free(order);
    defer common.allocator.free(rank);
    defer common.allocator.free(next_rank);
    defer common.allocator.free(count);

    for (0..SA_N) |i| {
        sa[i] = @intCast(i);
        rank[i] = g_sa_text[i];
    }
    var classes: usize = 256;
    var k: usize = 1;
    while (k < SA_N) : (k <<= 1) {
        @memset(count[0..classes], 0);
        for (0..SA_N) |i| {
            const key2: usize = if (i + k < SA_N) rank[i + k] else 0;
            count[key2] += 1;
        }
        for (1..classes) |c| count[c] += count[c - 1];
        var i: usize = SA_N;
        while (i > 0) {
            i -= 1;
            const key2: usize = if (i + k < SA_N) rank[i + k] else 0;
            count[key2] -= 1;
            order[count[key2]] = @intCast(i);
        }

        @memset(count[0..classes], 0);
        for (0..SA_N) |j| count[rank[order[j]]] += 1;
        for (1..classes) |c| count[c] += count[c - 1];
        var j: usize = SA_N;
        while (j > 0) {
            j -= 1;
            const idx: usize = order[j];
            const r: usize = rank[idx];
            count[r] -= 1;
            sa[count[r]] = @intCast(idx);
        }

        next_rank[sa[0]] = 1;
        var rnum: u32 = 1;
        for (1..SA_N) |jj| {
            const a: usize = sa[jj - 1];
            const b: usize = sa[jj];
            const a2: u32 = if (a + k < SA_N) rank[a + k] else 0;
            const b2: u32 = if (b + k < SA_N) rank[b + k] else 0;
            if (rank[a] != rank[b] or a2 != b2) rnum += 1;
            next_rank[b] = rnum;
        }
        @memcpy(rank, next_rank);
        classes = @as(usize, rnum) + 1;
        if (rnum == SA_N) break;
    }

    return saKasaiChecksum(&g_sa_text, sa.ptr, rank.ptr);
}

fn benchSuffixArrayOptimized() u64 {
    const sa: [*]u32 = &g_sa_sa;
    const order: [*]u32 = &g_sa_order;
    var rank: [*]u32 = &g_sa_rank_a;
    var next_rank: [*]u32 = &g_sa_rank_b;
    const count: [*]u32 = &g_sa_count;
    const text: [*]const u8 = &g_sa_text;

    @memset(g_sa_rank_a[SA_N .. SA_N * 2], 0);
    @memset(g_sa_rank_b[SA_N .. SA_N * 2], 0);

    @memset(g_sa_count[0..256], 0);
    for (0..SA_N) |i| count[text[i]] += 1;
    for (1..256) |c| count[c] += count[c - 1];
    var i: usize = SA_N;
    while (i > 0) {
        i -= 1;
        const ch: usize = text[i];
        count[ch] -= 1;
        sa[count[ch]] = @intCast(i);
    }
    var rnum: u32 = 1;
    rank[sa[0]] = 1;
    var prev_ch = text[sa[0]];
    for (1..SA_N) |j| {
        const idx: usize = sa[j];
        const ch = text[idx];
        if (ch != prev_ch) {
            rnum += 1;
            prev_ch = ch;
        }
        rank[idx] = rnum;
    }

    var k: usize = 1;
    while (k < SA_N and rnum < SA_N) : (k <<= 1) {
        var m: usize = 0;
        for (SA_N - k..SA_N) |ii| {
            order[m] = @intCast(ii);
            m += 1;
        }
        for (0..SA_N) |j| {
            const s: usize = sa[j];
            if (s >= k) {
                order[m] = @intCast(s - k);
                m += 1;
            }
        }

        const classes: usize = @as(usize, rnum) + 1;
        @memset(count[0..classes], 0);
        for (0..SA_N) |ii| count[rank[ii]] += 1;
        for (1..classes) |c| count[c] += count[c - 1];
        var j: usize = SA_N;
        while (j > 0) {
            j -= 1;
            const idx: usize = order[j];
            const r: usize = rank[idx];
            count[r] -= 1;
            sa[count[r]] = @intCast(idx);
        }

        const p0: usize = sa[0];
        var prev1 = rank[p0];
        var prev2 = rank[p0 + k];
        rnum = 1;
        next_rank[p0] = 1;
        for (1..SA_N) |jj| {
            const idx: usize = sa[jj];
            const cur1 = rank[idx];
            const cur2 = rank[idx + k];
            if (cur1 != prev1 or cur2 != prev2) {
                rnum += 1;
                prev1 = cur1;
                prev2 = cur2;
            }
            next_rank[idx] = rnum;
        }
        const tmp = rank;
        rank = next_rank;
        next_rank = tmp;
    }

    return saKasaiChecksum(text, sa, order);
}

// ============================================================================
// 3. Regex NFA Matching (Thompson NFA vs 16-bit Table-Driven Bitmask NFA)
// ============================================================================
const REGEX_LINES: usize = 4096;
const REGEX_LINE_LEN: usize = 64;
const REGEX_STATES: usize = 29;

const RX_RANGE: u32 = 0;
const RX_SPLIT: u32 = 1;
const RX_JUMP: u32 = 2;
const RX_MATCH: u32 = 3;

const RxInst = struct {
    op: u32,
    a: u32,
    b: u32,
};

const g_rx_prog = [REGEX_STATES]RxInst{
    .{ .op = RX_SPLIT, .a = 1, .b = 3 },
    .{ .op = RX_RANGE, .a = 0, .b = 255 },
    .{ .op = RX_JUMP, .a = 0, .b = 0 },
    .{ .op = RX_SPLIT, .a = 4, .b = 8 },
    .{ .op = RX_RANGE, .a = 'e', .b = 'e' },
    .{ .op = RX_RANGE, .a = 'r', .b = 'r' },
    .{ .op = RX_RANGE, .a = 'r', .b = 'r' },
    .{ .op = RX_JUMP, .a = 12, .b = 0 },
    .{ .op = RX_RANGE, .a = 'w', .b = 'w' },
    .{ .op = RX_RANGE, .a = 'a', .b = 'a' },
    .{ .op = RX_RANGE, .a = 'r', .b = 'r' },
    .{ .op = RX_RANGE, .a = 'n', .b = 'n' },
    .{ .op = RX_RANGE, .a = '0', .b = '9' },
    .{ .op = RX_SPLIT, .a = 12, .b = 14 },
    .{ .op = RX_RANGE, .a = ':', .b = ':' },
    .{ .op = RX_RANGE, .a = 'a', .b = 'z' },
    .{ .op = RX_SPLIT, .a = 15, .b = 17 },
    .{ .op = RX_SPLIT, .a = 18, .b = 21 },
    .{ .op = RX_RANGE, .a = 'd', .b = 'd' },
    .{ .op = RX_RANGE, .a = 'x', .b = 'x' },
    .{ .op = RX_JUMP, .a = 23, .b = 0 },
    .{ .op = RX_RANGE, .a = 'v', .b = 'v' },
    .{ .op = RX_RANGE, .a = 'k', .b = 'k' },
    .{ .op = RX_SPLIT, .a = 24, .b = 26 },
    .{ .op = RX_RANGE, .a = '0', .b = '9' },
    .{ .op = RX_JUMP, .a = 27, .b = 0 },
    .{ .op = RX_RANGE, .a = 'a', .b = 'f' },
    .{ .op = RX_SPLIT, .a = 23, .b = 28 },
    .{ .op = RX_MATCH, .a = 0, .b = 0 },
};

var g_rx_lines: [REGEX_LINES * REGEX_LINE_LEN]u8 = undefined;
var g_rx_char_mask: [256]u32 = undefined;
var g_rx_trans_lo: [256]u32 = undefined;
var g_rx_trans_hi: [256]u32 = undefined;

fn regexInit() void {
    const entries = [8][]const u8{
        "err42:shddx3f", "warn7:qvk0a", "err:shddx3f", "note42:shddx3f",
        "warn13_shddx3f", "err5:shdgl3f", "warn99:vk", "err1:abvkf",
    };
    var state: u64 = 0x33445566778899aa;
    for (0..REGEX_LINES) |n| {
        const r = common.splitmix64Next(&state);
        const base = n * REGEX_LINE_LEN;
        for (0..REGEX_LINE_LEN) |i| {
            g_rx_lines[base + i] = 'a' + @as(u8, @intCast((r +% @as(u64, 7 * i)) % 26));
        }
        const ei: usize = @truncate((r >> 8) & 7);
        const at: usize = @intCast((r >> 16) % 32);
        const entry = entries[ei];
        for (entry, 0..) |b, i| {
            g_rx_lines[base + at + i] = b;
        }
    }
}

fn rxAddState(set: *[REGEX_STATES]u32, count: *usize, seen: *[REGEX_STATES]u32, gen: u32, start: u32) void {
    var stk: [16]u32 = undefined;
    var sp: usize = 0;
    stk[sp] = start;
    sp += 1;
    while (sp > 0) {
        sp -= 1;
        const s: usize = stk[sp];
        const inst = g_rx_prog[s];
        if (inst.op == RX_SPLIT) {
            stk[sp] = inst.b;
            sp += 1;
            stk[sp] = inst.a;
            sp += 1;
        } else if (inst.op == RX_JUMP) {
            stk[sp] = inst.a;
            sp += 1;
        } else if (seen[s] != gen) {
            seen[s] = gen;
            set[count.*] = @intCast(s);
            count.* += 1;
        }
    }
}

fn benchRegexNfaIdiomatic() u64 {
    var cur: [REGEX_STATES]u32 = undefined;
    var nxt: [REGEX_STATES]u32 = undefined;
    var seen: [REGEX_STATES]u32 = @splat(0);
    var gen: u32 = 1;

    var matched: u64 = 0;
    var sum: u64 = 0;
    for (0..REGEX_LINES) |n| {
        const line = g_rx_lines[n * REGEX_LINE_LEN .. (n + 1) * REGEX_LINE_LEN];
        var count: usize = 0;
        gen += 1;
        rxAddState(&cur, &count, &seen, gen, 0);
        var is_match = false;
        for (line) |byte| {
            const ch: u32 = byte;
            var nxt_count: usize = 0;
            gen += 1;
            for (0..count) |k| {
                const s: usize = cur[k];
                const inst = g_rx_prog[s];
                if (inst.op == RX_MATCH) {
                    is_match = true;
                    break;
                }
                if (ch >= inst.a and ch <= inst.b) {
                    rxAddState(&nxt, &nxt_count, &seen, gen, @intCast(s + 1));
                }
            }
            if (is_match) break;
            @memcpy(cur[0..nxt_count], nxt[0..nxt_count]);
            count = nxt_count;
        }
        if (!is_match) {
            for (0..count) |k| {
                if (g_rx_prog[cur[k]].op == RX_MATCH) {
                    is_match = true;
                    break;
                }
            }
        }
        if (is_match) {
            matched += 1;
            sum += @as(u64, n);
        }
    }
    return (matched << 32) ^ sum;
}

fn rxEpsMaskCompact(start: u32, state_to_bit: *const [REGEX_STATES]i32) u32 {
    var stk: [16]u32 = undefined;
    var sp: usize = 0;
    var mask: u32 = 0;
    stk[sp] = start;
    sp += 1;
    while (sp > 0) {
        sp -= 1;
        const s: usize = stk[sp];
        const inst = g_rx_prog[s];
        if (inst.op == RX_SPLIT) {
            stk[sp] = inst.b;
            sp += 1;
            stk[sp] = inst.a;
            sp += 1;
        } else if (inst.op == RX_JUMP) {
            stk[sp] = inst.a;
            sp += 1;
        } else {
            const b = state_to_bit[s];
            if (b >= 0) mask |= @as(u32, 1) << @as(u5, @intCast(b));
        }
    }
    return mask;
}

fn benchRegexNfaOptimized() u64 {
    var state_to_bit: [REGEX_STATES]i32 = @splat(-1);
    var bit_to_state: [17]usize = undefined;
    var nbits: usize = 0;
    const match_bit_idx: u5 = 16;
    for (0..REGEX_STATES) |s| {
        if (g_rx_prog[s].op == RX_RANGE and s != 1) {
            state_to_bit[s] = @intCast(nbits);
            bit_to_state[nbits] = s;
            nbits += 1;
        } else if (g_rx_prog[s].op == RX_MATCH) {
            state_to_bit[s] = match_bit_idx;
        }
    }

    const init_mask = rxEpsMaskCompact(0, &state_to_bit);
    const match_bit: u32 = @as(u32, 1) << match_bit_idx;
    var step_mask: [16]u32 = undefined;
    for (0..16) |k| {
        step_mask[k] = rxEpsMaskCompact(@intCast(bit_to_state[k] + 1), &state_to_bit);
    }

    for (0..256) |ch| {
        var cm: u32 = 0;
        for (0..16) |k| {
            const inst = g_rx_prog[bit_to_state[k]];
            if (ch >= inst.a and ch <= inst.b) cm |= @as(u32, 1) << @as(u5, @intCast(k));
        }
        g_rx_char_mask[ch] = cm;
    }

    g_rx_trans_lo[0] = 0;
    g_rx_trans_hi[0] = 0;
    for (1..256) |m| {
        const lsb: usize = @ctz(@as(u32, @intCast(m)));
        const prev = m & (m - 1);
        g_rx_trans_lo[m] = g_rx_trans_lo[prev] | step_mask[lsb];
        g_rx_trans_hi[m] = g_rx_trans_hi[prev] | step_mask[8 + lsb];
    }

    const cmask: [*]const u32 = &g_rx_char_mask;
    const tlo: [*]const u32 = &g_rx_trans_lo;
    const thi: [*]const u32 = &g_rx_trans_hi;

    var matched: u64 = 0;
    var sum: u64 = 0;
    for (0..REGEX_LINES) |n| {
        const line: [*]const u8 = @as([*]const u8, &g_rx_lines) + n * REGEX_LINE_LEN;
        var st = init_mask;
        var i: usize = 0;
        while (i < REGEX_LINE_LEN) : (i += 4) {
            const m0 = st & cmask[line[i]];
            st = (st & match_bit) | init_mask | tlo[m0 & 255] | thi[m0 >> 8];
            const m1 = st & cmask[line[i + 1]];
            st = (st & match_bit) | init_mask | tlo[m1 & 255] | thi[m1 >> 8];
            const m2 = st & cmask[line[i + 2]];
            st = (st & match_bit) | init_mask | tlo[m2 & 255] | thi[m2 >> 8];
            const m3 = st & cmask[line[i + 3]];
            st = (st & match_bit) | init_mask | tlo[m3 & 255] | thi[m3 >> 8];
        }
        if ((st & match_bit) != 0) {
            matched += 1;
            sum += @as(u64, n);
        }
    }
    return (matched << 32) ^ sum;
}

// ============================================================================
// 4. Random 3-SAT DPLL Solver (36 vars, 153 clauses, 32 instances)
// ============================================================================
const SAT_VARS: usize = 36;
const SAT_LITS: usize = SAT_VARS * 2;
const SAT_CLAUSES: usize = 153;
const SAT_INSTANCES: usize = 32;

var g_sat_clauses: [SAT_INSTANCES * SAT_CLAUSES * 3]u32 = undefined;
var g_sat_work_clauses: [SAT_CLAUSES * 3]u32 = undefined;
var g_sat_watch_buf: [SAT_LITS * SAT_CLAUSES]u32 = undefined;
var g_sat_watch_len: [SAT_LITS]u32 = undefined;

fn satInit() void {
    var state: u64 = 0x445566778899aabb;
    for (0..SAT_INSTANCES) |inst| {
        const base = inst * SAT_CLAUSES * 3;
        for (0..SAT_CLAUSES) |c| {
            const cb = base + c * 3;
            for (0..3) |k| {
                while (true) {
                    const r = common.splitmix64Next(&state);
                    const v: u32 = @intCast(r % SAT_VARS);
                    var dup = false;
                    for (0..k) |j| {
                        if ((g_sat_clauses[cb + j] >> 1) == v) {
                            dup = true;
                            break;
                        }
                    }
                    if (!dup) {
                        g_sat_clauses[cb + k] = (v << 1) | @as(u32, @truncate(r >> 63));
                        break;
                    }
                }
            }
        }
    }
}

fn satIdiomPropagate(
    clauses: [*]const u32,
    lit_val: *[SAT_LITS]u32,
    trail: *[SAT_VARS]u32,
    assigned: *usize,
) bool {
    var changed = true;
    while (changed) {
        changed = false;
        for (0..SAT_CLAUSES) |c| {
            const l0: usize = clauses[c * 3];
            const l1: usize = clauses[c * 3 + 1];
            const l2: usize = clauses[c * 3 + 2];
            const v0 = lit_val[l0];
            const v1 = lit_val[l1];
            const v2 = lit_val[l2];
            if (v0 == 1 or v1 == 1 or v2 == 1) continue;
            var free_cnt: u32 = 0;
            var unit_lit: usize = 0;
            if (v0 == 0) { free_cnt += 1; unit_lit = l0; }
            if (v1 == 0) { free_cnt += 1; unit_lit = l1; }
            if (v2 == 0) { free_cnt += 1; unit_lit = l2; }
            if (free_cnt == 0) return false;
            if (free_cnt == 1) {
                lit_val[unit_lit] = 1;
                lit_val[unit_lit ^ 1] = 2;
                trail[assigned.*] = @intCast(unit_lit);
                assigned.* += 1;
                changed = true;
            }
        }
    }
    return true;
}

fn benchSatDpllIdiomatic() u64 {
    var lit_val: [SAT_LITS]u32 = undefined;
    var trail: [SAT_VARS]u32 = undefined;
    var dec_var: [SAT_VARS]u32 = undefined;
    var dec_branch: [SAT_VARS]u32 = undefined;
    var dec_mark: [SAT_VARS]usize = undefined;

    var sat_count: u64 = 0;
    var decisions: u64 = 0;
    var sat_hash: u64 = 0;

    for (0..SAT_INSTANCES) |inst| {
        const clauses: [*]const u32 = @as([*]const u32, &g_sat_clauses) + inst * SAT_CLAUSES * 3;
        @memset(&lit_val, 0);
        var assigned: usize = 0;
        var depth: usize = 0;
        var is_sat = false;

        while (true) {
            if (satIdiomPropagate(clauses, &lit_val, &trail, &assigned)) {
                var v: usize = 0;
                while (v < SAT_VARS and lit_val[v << 1] != 0) : (v += 1) {}
                if (v == SAT_VARS) {
                    is_sat = true;
                    break;
                }
                decisions += 1;
                dec_var[depth] = @intCast(v);
                dec_branch[depth] = 0;
                dec_mark[depth] = assigned;
                depth += 1;
                const lit = v << 1;
                lit_val[lit] = 1;
                lit_val[lit ^ 1] = 2;
                trail[assigned] = @intCast(lit);
                assigned += 1;
            } else {
                var ok = false;
                while (depth > 0) {
                    depth -= 1;
                    const mark = dec_mark[depth];
                    while (assigned > mark) {
                        assigned -= 1;
                        const u: usize = trail[assigned];
                        lit_val[u] = 0;
                        lit_val[u ^ 1] = 0;
                    }
                    if (dec_branch[depth] == 0) {
                        const v: usize = dec_var[depth];
                        dec_branch[depth] = 1;
                        depth += 1;
                        const lit = (v << 1) | 1;
                        lit_val[lit] = 1;
                        lit_val[lit ^ 1] = 2;
                        trail[assigned] = @intCast(lit);
                        assigned += 1;
                        ok = true;
                        break;
                    }
                }
                if (!ok) break;
            }
        }

        if (is_sat) {
            sat_count += 1;
            sat_hash = sat_hash *% 31 +% @as(u64, inst + 1);
        }
    }
    return (sat_count << 48) ^ (decisions *% 2654435761) ^ sat_hash;
}

inline fn satOptPropagate(
    clauses: [*]u32,
    watch_buf: [*]u32,
    watch_len: [*]u32,
    lit_val: [*]u32,
    trail: [*]u32,
    assigned: *usize,
    propagated: *usize,
) bool {
    while (propagated.* < assigned.*) {
        const falsified: usize = trail[propagated.*] ^ 1;
        propagated.* += 1;
        const wl = watch_buf + falsified * SAT_CLAUSES;
        const cnt: usize = watch_len[falsified];
        var kept: usize = 0;
        var i: usize = 0;
        while (i < cnt) : (i += 1) {
            const c: usize = wl[i];
            const cl = clauses + c * 3;
            if (cl[0] == falsified) {
                cl[0] = cl[1];
                cl[1] = @intCast(falsified);
            }
            const l0: usize = cl[0];
            const v0 = lit_val[l0];
            if (v0 == 1) {
                wl[kept] = @intCast(c);
                kept += 1;
            } else {
                const l2: usize = cl[2];
                if (lit_val[l2] <= 1) {
                    cl[1] = @intCast(l2);
                    cl[2] = @intCast(falsified);
                    const nl_len: usize = watch_len[l2];
                    watch_buf[l2 * SAT_CLAUSES + nl_len] = @intCast(c);
                    watch_len[l2] = @intCast(nl_len + 1);
                } else if (v0 == 0) {
                    wl[kept] = @intCast(c);
                    kept += 1;
                    lit_val[l0] = 1;
                    lit_val[l0 ^ 1] = 2;
                    trail[assigned.*] = @intCast(l0);
                    assigned.* += 1;
                } else {
                    while (i < cnt) : (i += 1) {
                        wl[kept] = wl[i];
                        kept += 1;
                    }
                    watch_len[falsified] = @intCast(kept);
                    return false;
                }
            }
        }
        watch_len[falsified] = @intCast(kept);
    }
    return true;
}

fn benchSatDpllOptimized() u64 {
    const clauses: [*]u32 = &g_sat_work_clauses;
    const watch_buf: [*]u32 = &g_sat_watch_buf;
    const watch_len: [*]u32 = &g_sat_watch_len;
    var lit_val: [SAT_LITS]u32 = undefined;
    var trail: [SAT_VARS]u32 = undefined;
    var dec_var: [SAT_VARS]u32 = undefined;
    var dec_branch: [SAT_VARS]u32 = undefined;
    var dec_mark: [SAT_VARS]usize = undefined;

    var sat_count: u64 = 0;
    var decisions: u64 = 0;
    var sat_hash: u64 = 0;

    for (0..SAT_INSTANCES) |inst| {
        const src = g_sat_clauses[inst * SAT_CLAUSES * 3 .. (inst + 1) * SAT_CLAUSES * 3];
        @memcpy(&g_sat_work_clauses, src);
        @memset(&g_sat_watch_len, 0);
        for (0..SAT_CLAUSES) |c| {
            const l0: usize = clauses[c * 3];
            const l1: usize = clauses[c * 3 + 1];
            const n0: usize = watch_len[l0];
            watch_buf[l0 * SAT_CLAUSES + n0] = @intCast(c);
            watch_len[l0] = @intCast(n0 + 1);
            const n1: usize = watch_len[l1];
            watch_buf[l1 * SAT_CLAUSES + n1] = @intCast(c);
            watch_len[l1] = @intCast(n1 + 1);
        }
        @memset(&lit_val, 0);
        var assigned: usize = 0;
        var propagated: usize = 0;
        var depth: usize = 0;
        var is_sat = false;

        while (true) {
            if (satOptPropagate(clauses, watch_buf, watch_len, &lit_val, &trail, &assigned, &propagated)) {
                var v: usize = if (depth == 0) 0 else @as(usize, dec_var[depth - 1]) + 1;
                while (v < SAT_VARS and lit_val[v << 1] != 0) : (v += 1) {}
                if (v == SAT_VARS) {
                    is_sat = true;
                    break;
                }
                decisions += 1;
                dec_var[depth] = @intCast(v);
                dec_branch[depth] = 0;
                dec_mark[depth] = assigned;
                depth += 1;
                const lit = v << 1;
                lit_val[lit] = 1;
                lit_val[lit ^ 1] = 2;
                trail[assigned] = @intCast(lit);
                assigned += 1;
            } else {
                var ok = false;
                while (depth > 0) {
                    depth -= 1;
                    const mark = dec_mark[depth];
                    while (assigned > mark) {
                        assigned -= 1;
                        const u: usize = trail[assigned];
                        lit_val[u] = 0;
                        lit_val[u ^ 1] = 0;
                    }
                    propagated = mark;
                    if (dec_branch[depth] == 0) {
                        const v: usize = dec_var[depth];
                        dec_branch[depth] = 1;
                        depth += 1;
                        const lit = (v << 1) | 1;
                        lit_val[lit] = 1;
                        lit_val[lit ^ 1] = 2;
                        trail[assigned] = @intCast(lit);
                        assigned += 1;
                        ok = true;
                        break;
                    }
                }
                if (!ok) break;
            }
        }

        if (is_sat) {
            sat_count += 1;
            sat_hash = sat_hash *% 31 +% @as(u64, inst + 1);
        }
    }
    return (sat_count << 48) ^ (decisions *% 2654435761) ^ sat_hash;
}

pub fn main() void {
    acInit();
    saInit();
    regexInit();
    satInit();

    common.run("aho_corasick", "idiomatic", benchAhoCorasickIdiomatic, 15_000_000, 15);
    common.run("aho_corasick", "optimized", benchAhoCorasickOptimized, 15_000_000, 15);
    common.run("suffix_array", "idiomatic", benchSuffixArrayIdiomatic, 15_000_000, 15);
    common.run("suffix_array", "optimized", benchSuffixArrayOptimized, 15_000_000, 15);
    common.run("regex_nfa", "idiomatic", benchRegexNfaIdiomatic, 15_000_000, 15);
    common.run("regex_nfa", "optimized", benchRegexNfaOptimized, 15_000_000, 15);
    common.run("sat_dpll", "idiomatic", benchSatDpllIdiomatic, 15_000_000, 15);
    common.run("sat_dpll", "optimized", benchSatDpllOptimized, 15_000_000, 15);
}

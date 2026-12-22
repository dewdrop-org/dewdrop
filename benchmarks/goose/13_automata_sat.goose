import std;
import os;
import bench_common;

// Suite 13: Automata, Suffix Arrays, Regex NFA & 3-SAT
// 1. aho_corasick (500 patterns, 8-letter alphabet, 131072-byte text: classic fail-walk trie vs collapsed complete DFA + 4x scan)
// 2. suffix_array (N=16384 repetitive text + Kasai LCP: 2-pass counting sort vs 1-pass sa-reuse + padded rank + compressed sigma)
// 3. regex_nfa    (4096 x 64-byte log lines, 29-state Thompson NFA: state-set simulation vs 16-bit table-driven bitmask NFA)
// 4. sat_dpll     (32 random 3-SAT instances, 36 vars / 153 clauses, iterative DPLL: clause-scanning UP vs two-watched-literals)

// ============================================================================
// 1. Aho-Corasick Multi-Pattern Matching
// ============================================================================
let AC_LETTERS = 8;
let AC_PATTERNS = 500;
let AC_MAX_NODES = 8192;
let AC_TEXT_LEN = 131072;

fn ac_init(pat_off: u32[>..]&, pat_bytes: u8[>..]&, text: u8[>..]&) {
    pat_off.resize(AC_PATTERNS + 1, 0);
    text.resize(AC_TEXT_LEN, 0);
    var seed: u64 = 1234605616436508552;
    for p in AC_PATTERNS {
        pat_off[p] = pat_bytes.len as! u32;
        let plen = 4 + ((splitmix64_next(seed) & 7) as! i64);
        for i in plen {
            pat_bytes.push((splitmix64_next(seed) & 7) as! u8);
        }
    }
    pat_off[AC_PATTERNS] = pat_bytes.len as! u32;

    var at = 0;
    while at < AC_TEXT_LEN {
        let r = splitmix64_next(seed);
        for i in 8 {
            text[at + i] = ((r >> ((8 * i) as! u64)) & 7) as! u8;
        }
        at += 8;
    }
}

fn bench_aho_corasick_idiomatic(
    pat_off: const u32[:], pat_bytes: const u8[:], text: const u8[:]
) -> u64 {
    var next: u32[>..] = []; next.resize(AC_MAX_NODES * AC_LETTERS, 0);
    var fail: u32[>..] = []; fail.resize(AC_MAX_NODES, 0);
    var queue: u32[>..] = []; queue.resize(AC_MAX_NODES, 0);
    var ending: u32[>..] = []; ending.resize(AC_PATTERNS, 0);
    var outputs: u32[>..] = []; outputs.resize(AC_MAX_NODES, 0);
    var visits: u32[>..] = []; visits.resize(AC_MAX_NODES, 0);

    var nodes: u32 = 1;
    for p in AC_PATTERNS {
        let start = pat_off[p] as i64;
        let end = pat_off[p + 1] as i64;
        var node: i64 = 0;
        for i in start..end {
            let c = pat_bytes[i] as i64;
            let slot = node * AC_LETTERS + c;
            if next[slot] == 0 {
                next[slot] = nodes;
                nodes += 1;
            }
            node = next[slot] as i64;
        }
        ending[p] = node as! u32;
        outputs[node] += 1;
    }

    var head = 0;
    var tail = 0;
    for c in AC_LETTERS {
        if next[c] != 0 {
            let child = next[c];
            fail[child as i64] = 0;
            queue[tail] = child;
            tail += 1;
        }
    }
    while head < tail {
        let node = queue[head] as i64;
        head += 1;
        let fn_node = fail[node] as i64;
        outputs[node] += outputs[fn_node];
        for c in AC_LETTERS {
            let child = next[node * AC_LETTERS + c];
            if child != 0 {
                var f = fn_node;
                while f != 0 && next[f * AC_LETTERS + c] == 0 {
                    f = fail[f] as i64;
                }
                fail[child as i64] = next[f * AC_LETTERS + c];
                queue[tail] = child;
                tail += 1;
            }
        }
    }

    var matches: u64 = 0;
    var node: i64 = 0;
    for i in AC_TEXT_LEN {
        let c = text[i] as i64;
        while node != 0 && next[node * AC_LETTERS + c] == 0 {
            node = fail[node] as i64;
        }
        node = next[node * AC_LETTERS + c] as i64;
        matches += outputs[node] as u64;
        visits[node] += 1;
    }

    var j = tail;
    while j > 0 {
        j -= 1;
        let qn = queue[j] as i64;
        let fqn = fail[qn] as i64;
        visits[fqn] += visits[qn];
    }

    var chk: u64 = 0;
    for p in AC_PATTERNS {
        chk = chk * 31 + (visits[ending[p] as i64] as u64);
    }
    return chk ^ (matches * 11400714819323198485);
}

checkfree fn bench_aho_corasick_optimized(
    pat_off: const u32[:], pat_bytes: const u8[:], text: const u8[:],
    next: u32[:], fail: u32[:], queue: u32[:],
    ending: u32[:], outputs: u32[:], visits: u32[:]
) -> u64 {
    if pat_off.len < 501 || text.len < 131072 || next.len < 65536 || fail.len < 8192 || queue.len < 8192 || ending.len < 500 || outputs.len < 8192 || visits.len < 8192 {
        return 0;
    }
    for c in 8 { next[c] = 0; }
    outputs[0] = 0;
    var nodes: u32 = 1;

    for p in 500 {
        var i = pat_off[p] as i64;
        var end = pat_off[p + 1] as i64;
        if i < 0 { i = 0; }
        if end > pat_bytes.len { end = pat_bytes.len; }
        var node: i64 = 0;
        while i < end {
            let slot = (((node & 8191) << 3) | ((pat_bytes[i] as i64) & 7)) & 65535;
            var child = next[slot];
            if child == 0 {
                child = nodes;
                nodes += 1;
                let cn = (child as i64) & 8191;
                let cbase = cn * 8;
                next[cbase] = 0; next[cbase + 1] = 0; next[cbase + 2] = 0; next[cbase + 3] = 0;
                next[cbase + 4] = 0; next[cbase + 5] = 0; next[cbase + 6] = 0; next[cbase + 7] = 0;
                outputs[cn] = 0;
                next[slot] = child;
            }
            node = (child as i64) & 8191;
            i += 1;
        }
        ending[p] = node as! u32;
        outputs[node] += 1;
    }

    fail[0] = 0;
    var head = 0;
    var tail = 0;
    for c in 8 {
        let child = next[c];
        if child != 0 {
            let cn = (child as i64) & 8191;
            fail[cn] = 0;
            queue[tail & 8191] = child;
            tail += 1;
        }
    }
    while head < tail {
        let node = (queue[head & 8191] as i64) & 8191;
        head += 1;
        let fn_node = (fail[node] as i64) & 8191;
        outputs[node] += outputs[fn_node];
        let nbase = node * 8;
        let fbase = fn_node * 8;
        for c in 8 {
            let child = next[nbase + c];
            let by_fail = next[fbase + c];
            if child == 0 {
                next[nbase + c] = by_fail;
            } else {
                let cn = (child as i64) & 8191;
                fail[cn] = by_fail;
                queue[tail & 8191] = child;
                tail += 1;
            }
        }
    }

    var ncnt = nodes as i64;
    if ncnt > 8192 { ncnt = 8192; }
    for i in ncnt { visits[i] = 0; }

    var matches: u64 = 0;
    var node: i64 = 0;
    var i = 0;
    while i + 3 < 131072 {
        node = (next[(node * 8 + ((text[i] as i64) & 7)) & 65535] as i64) & 8191;
        matches += outputs[node];
        visits[node] += 1;

        node = (next[(node * 8 + ((text[i + 1] as i64) & 7)) & 65535] as i64) & 8191;
        matches += outputs[node];
        visits[node] += 1;

        node = (next[(node * 8 + ((text[i + 2] as i64) & 7)) & 65535] as i64) & 8191;
        matches += outputs[node];
        visits[node] += 1;

        node = (next[(node * 8 + ((text[i + 3] as i64) & 7)) & 65535] as i64) & 8191;
        matches += outputs[node];
        visits[node] += 1;

        i += 4;
    }

    var j = tail;
    while j > 0 {
        j -= 1;
        let qn = (queue[j & 8191] as i64) & 8191;
        let fqn = (fail[qn] as i64) & 8191;
        visits[fqn] += visits[qn];
    }

    var chk: u64 = 0;
    for p in 500 {
        let ep = (ending[p] as i64) & 8191;
        chk = chk * 31 + (visits[ep] as u64);
    }
    return chk ^ (matches * 11400714819323198485);
}

// ============================================================================
// 2. Suffix Array Construction (Prefix Doubling) + Kasai LCP
// ============================================================================
let SA_N = 16384;

fn sa_init(text: u8[>..]&) {
    text.resize(SA_N, 0);
    var state: u64 = 2464388554683811993;
    var at = 0;
    while at < SA_N {
        let r = splitmix64_next(state);
        if at < 64 || (r & 3) == 0 {
            text[at] = (97 + (((r >> 2) & 3) as! i64)) as! u8;
            at += 1;
        } else {
            let count = 8 + (((r >> 4) % 56) as! i64);
            let from = ((r >> 32) % (at as! u64)) as! i64;
            var i = 0;
            while i < count && at < SA_N {
                text[at] = text[from + i];
                at += 1;
                i += 1;
            }
        }
    }
}

fn sa_kasai_checksum(text: const u8[:], sa: const u32[:], inv: u32[:]) -> u64 {
    for r in SA_N {
        inv[sa[r] as i64] = r as! u32;
    }
    var lcp_sum: u64 = 0;
    var lcp_max: u64 = 0;
    var h = 0;
    for i in SA_N {
        let r = inv[i] as i64;
        if r == 0 {
            h = 0;
        } else {
            let j = sa[r - 1] as i64;
            while i + h < SA_N && j + h < SA_N && text[i + h] == text[j + h] {
                h += 1;
            }
            lcp_sum += h as! u64;
            if (h as! u64) > lcp_max { lcp_max = h as! u64; }
            if h > 0 { h -= 1; }
        }
    }
    var fnv: u64 = 14695981039346656037;
    for r in SA_N {
        fnv = (fnv ^ (sa[r] as u64)) * 1099511628211;
    }
    return fnv ^ (lcp_sum * 11400714819323198485) ^ (lcp_max << 32);
}

fn bench_suffix_array_idiomatic(text: const u8[:]) -> u64 {
    var sa: u32[>..] = []; sa.resize(SA_N, 0);
    var order: u32[>..] = []; order.resize(SA_N, 0);
    var rank: u32[>..] = []; rank.resize(SA_N, 0);
    var next_rank: u32[>..] = []; next_rank.resize(SA_N, 0);
    var count: u32[>..] = []; count.resize(SA_N + 1, 0);

    for i in SA_N {
        sa[i] = i as! u32;
        rank[i] = text[i] as u32;
    }
    var classes = 256;
    var k = 1;
    while k < SA_N {
        for c in classes { count[c] = 0; }
        for i in SA_N {
            var key2 = 0;
            if i + k < SA_N { key2 = rank[i + k] as i64; }
            count[key2] += 1;
        }
        for c in 1..classes { count[c] += count[c - 1]; }
        var i = SA_N;
        while i > 0 {
            i -= 1;
            var key2 = 0;
            if i + k < SA_N { key2 = rank[i + k] as i64; }
            count[key2] -= 1;
            order[count[key2] as i64] = i as! u32;
        }

        for c in classes { count[c] = 0; }
        for j in SA_N { count[rank[order[j] as i64] as i64] += 1; }
        for c in 1..classes { count[c] += count[c - 1]; }
        var j = SA_N;
        while j > 0 {
            j -= 1;
            let idx = order[j] as i64;
            let r = rank[idx] as i64;
            count[r] -= 1;
            sa[count[r] as i64] = idx as! u32;
        }

        next_rank[sa[0] as i64] = 1;
        var rnum: u32 = 1;
        for jj in 1..SA_N {
            let a = sa[jj - 1] as i64;
            let b = sa[jj] as i64;
            var a2: u32 = 0;
            var b2: u32 = 0;
            if a + k < SA_N { a2 = rank[a + k]; }
            if b + k < SA_N { b2 = rank[b + k]; }
            if rank[a] != rank[b] || a2 != b2 { rnum += 1; }
            next_rank[b] = rnum;
        }
        for ii in SA_N { rank[ii] = next_rank[ii]; }
        classes = (rnum as i64) + 1;
        if (rnum as i64) == SA_N { break; }
        k <<= 1;
    }

    return sa_kasai_checksum(text, sa, rank);
}

fn sa_opt_step(
    sa: u32[:], order: u32[:], rank: const u32[:], next_rank: u32[:],
    count: u32[:], k: i64, rnum_in: u32
) -> u32 {
    var m = 0;
    for ii in (SA_N - k)..SA_N {
        order[m] = ii as! u32;
        m += 1;
    }
    for j in SA_N {
        let s = sa[j] as i64;
        if s >= k {
            order[m] = (s - k) as! u32;
            m += 1;
        }
    }

    let classes = (rnum_in as i64) + 1;
    for c in classes { count[c] = 0; }
    for ii in SA_N { count[rank[ii] as i64] += 1; }
    for c in 1..classes { count[c] += count[c - 1]; }
    var j = SA_N;
    while j > 0 {
        j -= 1;
        let idx = order[j] as i64;
        let r = rank[idx] as i64;
        count[r] -= 1;
        sa[count[r] as i64] = idx as! u32;
    }

    let p0 = sa[0] as i64;
    var prev1 = rank[p0];
    var prev2 = rank[p0 + k];
    var rnum: u32 = 1;
    next_rank[p0] = 1;
    for jj in 1..SA_N {
        let idx = sa[jj] as i64;
        let cur1 = rank[idx];
        let cur2 = rank[idx + k];
        if cur1 != prev1 || cur2 != prev2 {
            rnum += 1;
            prev1 = cur1;
            prev2 = cur2;
        }
        next_rank[idx] = rnum;
    }
    return rnum;
}

fn bench_suffix_array_optimized(
    text: const u8[:], sa: u32[:], order: u32[:],
    rank_a: u32[:], rank_b: u32[:], count: u32[:]
) -> u64 {
    for i in SA_N..(SA_N * 2) {
        rank_a[i] = 0;
        rank_b[i] = 0;
    }

    for c in 256 { count[c] = 0; }
    for i in SA_N { count[text[i] as i64] += 1; }
    for c in 1..256 { count[c] += count[c - 1]; }
    var i = SA_N;
    while i > 0 {
        i -= 1;
        let ch = text[i] as i64;
        count[ch] -= 1;
        sa[count[ch] as i64] = i as! u32;
    }
    var rnum: u32 = 1;
    let s0 = sa[0] as i64;
    rank_a[s0] = 1;
    var prev_ch = text[s0];
    for j in 1..SA_N {
        let idx = sa[j] as i64;
        let ch = text[idx];
        if ch != prev_ch {
            rnum += 1;
            prev_ch = ch;
        }
        rank_a[idx] = rnum;
    }

    var k = 1;
    var ping = 0;
    while k < SA_N && (rnum as i64) < SA_N {
        if ping == 0 {
            rnum = sa_opt_step(sa, order, rank_a, rank_b, count, k, rnum);
            ping = 1;
        } else {
            rnum = sa_opt_step(sa, order, rank_b, rank_a, count, k, rnum);
            ping = 0;
        }
        k <<= 1;
    }

    return sa_kasai_checksum(text, sa, order);
}

// ============================================================================
// 3. Regex NFA Matching (Thompson NFA vs 16-bit Table-Driven Bitmask NFA)
// ============================================================================
let REGEX_LINES = 4096;
let REGEX_LINE_LEN = 64;
let REGEX_STATES = 29;
let RX_RANGE: u32 = 0;
let RX_SPLIT: u32 = 1;
let RX_JUMP: u32 = 2;
let RX_MATCH: u32 = 3;

fn rx_prog_init(op: u32[>..]&, a: u32[>..]&, b: u32[>..]&) {
    op.resize(REGEX_STATES, 0);
    a.resize(REGEX_STATES, 0);
    b.resize(REGEX_STATES, 0);
    op[0] = RX_SPLIT; a[0] = 1; b[0] = 3;
    op[1] = RX_RANGE; a[1] = 0; b[1] = 255;
    op[2] = RX_JUMP;  a[2] = 0; b[2] = 0;
    op[3] = RX_SPLIT; a[3] = 4; b[3] = 8;
    op[4] = RX_RANGE; a[4] = 101; b[4] = 101;
    op[5] = RX_RANGE; a[5] = 114; b[5] = 114;
    op[6] = RX_RANGE; a[6] = 114; b[6] = 114;
    op[7] = RX_JUMP;  a[7] = 12; b[7] = 0;
    op[8] = RX_RANGE; a[8] = 119; b[8] = 119;
    op[9] = RX_RANGE; a[9] = 97; b[9] = 97;
    op[10] = RX_RANGE; a[10] = 114; b[10] = 114;
    op[11] = RX_RANGE; a[11] = 110; b[11] = 110;
    op[12] = RX_RANGE; a[12] = 48; b[12] = 57;
    op[13] = RX_SPLIT; a[13] = 12; b[13] = 14;
    op[14] = RX_RANGE; a[14] = 58; b[14] = 58;
    op[15] = RX_RANGE; a[15] = 97; b[15] = 122;
    op[16] = RX_SPLIT; a[16] = 15; b[16] = 17;
    op[17] = RX_SPLIT; a[17] = 18; b[17] = 21;
    op[18] = RX_RANGE; a[18] = 100; b[18] = 100;
    op[19] = RX_RANGE; a[19] = 120; b[19] = 120;
    op[20] = RX_JUMP;  a[20] = 23; b[20] = 0;
    op[21] = RX_RANGE; a[21] = 118; b[21] = 118;
    op[22] = RX_RANGE; a[22] = 107; b[22] = 107;
    op[23] = RX_SPLIT; a[23] = 24; b[23] = 26;
    op[24] = RX_RANGE; a[24] = 48; b[24] = 57;
    op[25] = RX_JUMP;  a[25] = 27; b[25] = 0;
    op[26] = RX_RANGE; a[26] = 97; b[26] = 102;
    op[27] = RX_SPLIT; a[27] = 23; b[27] = 28;
    op[28] = RX_MATCH; a[28] = 0; b[28] = 0;
}

fn rx_write_entry(lines: u8[:], pos: i64, ei: i64) {
    let e0 = "err42:shddx3f";
    let e1 = "warn7:qvk0a";
    let e2 = "err:shddx3f";
    let e3 = "note42:shddx3f";
    let e4 = "warn13_shddx3f";
    let e5 = "err5:shdgl3f";
    let e6 = "warn99:vk";
    let e7 = "err1:abvkf";
    if ei == 0 { for i in e0.len { lines[pos + i] = e0[i]; } }
    else if ei == 1 { for i in e1.len { lines[pos + i] = e1[i]; } }
    else if ei == 2 { for i in e2.len { lines[pos + i] = e2[i]; } }
    else if ei == 3 { for i in e3.len { lines[pos + i] = e3[i]; } }
    else if ei == 4 { for i in e4.len { lines[pos + i] = e4[i]; } }
    else if ei == 5 { for i in e5.len { lines[pos + i] = e5[i]; } }
    else if ei == 6 { for i in e6.len { lines[pos + i] = e6[i]; } }
    else { for i in e7.len { lines[pos + i] = e7[i]; } }
}

fn regex_init(lines: u8[>..]&) {
    lines.resize(REGEX_LINES * REGEX_LINE_LEN, 0);
    var state: u64 = 3694171492931115434;
    for n in REGEX_LINES {
        let r = splitmix64_next(state);
        let base = n * REGEX_LINE_LEN;
        for i in REGEX_LINE_LEN {
            lines[base + i] = (97 + (((r + ((7 * i) as! u64)) % 26) as! i64)) as! u8;
        }
        let ei = ((r >> 8) & 7) as! i64;
        let at = ((r >> 16) % 32) as! i64;
        rx_write_entry(lines, base + at, ei);
    }
}

fn rx_add_state(
    prog_op: const u32[:], prog_a: const u32[:], prog_b: const u32[:],
    set: u32[:], count: i64&, seen: u32[:], gen: u32, start: u32, stk: u32[:]
) {
    var sp = 0;
    stk[sp] = start;
    sp += 1;
    while sp > 0 {
        sp -= 1;
        let s = stk[sp] as i64;
        let op = prog_op[s];
        if op == RX_SPLIT {
            stk[sp] = prog_b[s]; sp += 1;
            stk[sp] = prog_a[s]; sp += 1;
        } else if op == RX_JUMP {
            stk[sp] = prog_a[s]; sp += 1;
        } else if seen[s] != gen {
            seen[s] = gen;
            set[count] = s as! u32;
            count += 1;
        }
    }
}

fn bench_regex_nfa_idiomatic(
    lines: const u8[:], prog_op: const u32[:], prog_a: const u32[:], prog_b: const u32[:]
) -> u64 {
    var cur: u32[>..] = []; cur.resize(REGEX_STATES, 0);
    var nxt: u32[>..] = []; nxt.resize(REGEX_STATES, 0);
    var seen: u32[>..] = []; seen.resize(REGEX_STATES, 0);
    var stk: u32[>..] = []; stk.resize(16, 0);
    var gen: u32 = 1;

    var matched: u64 = 0;
    var sum: u64 = 0;
    for n in REGEX_LINES {
        let base = n * REGEX_LINE_LEN;
        var count = 0;
        gen += 1;
        rx_add_state(prog_op, prog_a, prog_b, cur, count, seen, gen, 0, stk);
        var is_match = false;
        for i in REGEX_LINE_LEN {
            let ch = lines[base + i] as u32;
            var nxt_count = 0;
            gen += 1;
            for k in count {
                let s = cur[k] as i64;
                if prog_op[s] == RX_MATCH {
                    is_match = true;
                    break;
                }
                if ch >= prog_a[s] && ch <= prog_b[s] {
                    rx_add_state(prog_op, prog_a, prog_b, nxt, nxt_count, seen, gen, (s + 1) as! u32, stk);
                }
            }
            if is_match { break; }
            for k in nxt_count { cur[k] = nxt[k]; }
            count = nxt_count;
        }
        if !is_match {
            for k in count {
                if prog_op[cur[k] as i64] == RX_MATCH {
                    is_match = true;
                    break;
                }
            }
        }
        if is_match {
            matched += 1;
            sum += n as! u64;
        }
    }
    return (matched << 32) ^ sum;
}

fn rx_eps_mask_compact(
    prog_op: const u32[:], prog_a: const u32[:], prog_b: const u32[:],
    start: u32, state_to_bit: const i32[:], stk: u32[:]
) -> u32 {
    var sp = 0;
    var mask: u32 = 0;
    stk[sp] = start;
    sp += 1;
    while sp > 0 {
        sp -= 1;
        let s = stk[sp] as i64;
        let op = prog_op[s];
        if op == RX_SPLIT {
            stk[sp] = prog_b[s]; sp += 1;
            stk[sp] = prog_a[s]; sp += 1;
        } else if op == RX_JUMP {
            stk[sp] = prog_a[s]; sp += 1;
        } else {
            let b = state_to_bit[s];
            if b >= 0 { mask |= (1 as u32) << (b as! u32); }
        }
    }
    return mask;
}

checkfree fn rx_opt_scan(
    lines: const u8[:], cmask: const u32[:], tlo: const u32[:], thi: const u32[:],
    init_mask: u32, match_bit: u32
) -> u64 {
    if lines.len < 262144 || cmask.len < 256 || tlo.len < 256 || thi.len < 256 { return 0; }
    var matched: u64 = 0;
    var sum: u64 = 0;
    for n in 4096 {
        let base = n * 64;
        var st = init_mask;
        for i4 in 16 {
            let pos = base + i4 * 4;
            let m0 = st & cmask[(lines[pos] as i64) & 255];
            st = (st & match_bit) | init_mask | tlo[(m0 & 255) as i64] | thi[((m0 >> 8) & 255) as i64];
            let m1 = st & cmask[(lines[pos + 1] as i64) & 255];
            st = (st & match_bit) | init_mask | tlo[(m1 & 255) as i64] | thi[((m1 >> 8) & 255) as i64];
            let m2 = st & cmask[(lines[pos + 2] as i64) & 255];
            st = (st & match_bit) | init_mask | tlo[(m2 & 255) as i64] | thi[((m2 >> 8) & 255) as i64];
            let m3 = st & cmask[(lines[pos + 3] as i64) & 255];
            st = (st & match_bit) | init_mask | tlo[(m3 & 255) as i64] | thi[((m3 >> 8) & 255) as i64];
        }
        if (st & match_bit) != 0 {
            matched += 1;
            sum += n as! u64;
        }
    }
    return (matched << 32) ^ sum;
}

fn bench_regex_nfa_optimized(
    lines: const u8[:], prog_op: const u32[:], prog_a: const u32[:], prog_b: const u32[:],
    cmask: u32[:], tlo: u32[:], thi: u32[:]
) -> u64 {
    var state_to_bit: i32[>..] = []; state_to_bit.resize(REGEX_STATES, -1);
    var bit_to_state: i64[>..] = []; bit_to_state.resize(17, 0);
    var stk: u32[>..] = []; stk.resize(16, 0);
    var nbits = 0;
    for s in REGEX_STATES {
        if prog_op[s] == RX_RANGE && s != 1 {
            state_to_bit[s] = nbits as! i32;
            bit_to_state[nbits] = s;
            nbits += 1;
        } else if prog_op[s] == RX_MATCH {
            state_to_bit[s] = 16;
        }
    }

    let init_mask = rx_eps_mask_compact(prog_op, prog_a, prog_b, 0, state_to_bit, stk);
    let match_bit: u32 = (1 as u32) << 16;
    var step_mask: u32[>..] = []; step_mask.resize(16, 0);
    for k in 16 {
        step_mask[k] = rx_eps_mask_compact(prog_op, prog_a, prog_b, (bit_to_state[k] + 1) as! u32, state_to_bit, stk);
    }

    for ch in 256 {
        var cm: u32 = 0;
        let chu = ch as! u32;
        for k in 16 {
            let st_idx = bit_to_state[k];
            if chu >= prog_a[st_idx] && chu <= prog_b[st_idx] {
                cm |= (1 as u32) << (k as! u32);
            }
        }
        cmask[ch] = cm;
    }

    tlo[0] = 0;
    thi[0] = 0;
    for m in 1..256 {
        var lsb = 0;
        var tmp = m;
        while (tmp & 1) == 0 {
            tmp >>= 1;
            lsb += 1;
        }
        let prev = m & (m - 1);
        tlo[m] = tlo[prev] | step_mask[lsb];
        thi[m] = thi[prev] | step_mask[8 + lsb];
    }

    return rx_opt_scan(lines, cmask, tlo, thi, init_mask, match_bit);
}

// ============================================================================
// 4. Random 3-SAT DPLL Solver (36 vars, 153 clauses, 32 instances)
// ============================================================================
let SAT_VARS = 36;
let SAT_LITS = 72;
let SAT_CLAUSES = 153;
let SAT_INSTANCES = 32;

fn sat_init(clauses: u32[>..]&) {
    clauses.resize(SAT_INSTANCES * SAT_CLAUSES * 3, 0);
    var state: u64 = 4923954431178418875;
    for inst in SAT_INSTANCES {
        let base = inst * SAT_CLAUSES * 3;
        for c in SAT_CLAUSES {
            let cb = base + c * 3;
            for k in 3 {
                var done = false;
                while !done {
                    let r = splitmix64_next(state);
                    let v = (r % (SAT_VARS as! u64)) as! u32;
                    var dup = false;
                    for j in k {
                        if (clauses[cb + j] >> 1) == v { dup = true; }
                    }
                    if !dup {
                        clauses[cb + k] = (v << 1) | ((r >> 63) as! u32);
                        done = true;
                    }
                }
            }
        }
    }
}

fn sat_idiom_propagate(
    clauses: const u32[:], base: i64,
    lit_val: u32[:], trail: u32[:], assigned: i64&
) -> bool {
    var changed = true;
    while changed {
        changed = false;
        for c in SAT_CLAUSES {
            let cb = base + c * 3;
            let l0 = clauses[cb] as i64;
            let l1 = clauses[cb + 1] as i64;
            let l2 = clauses[cb + 2] as i64;
            let v0 = lit_val[l0];
            let v1 = lit_val[l1];
            let v2 = lit_val[l2];
            if v0 != 1 && v1 != 1 && v2 != 1 {
                var free_cnt = 0;
                var unit_lit = 0;
                if v0 == 0 { free_cnt += 1; unit_lit = l0; }
                if v1 == 0 { free_cnt += 1; unit_lit = l1; }
                if v2 == 0 { free_cnt += 1; unit_lit = l2; }
                if free_cnt == 0 { return false; }
                if free_cnt == 1 {
                    lit_val[unit_lit] = 1;
                    lit_val[unit_lit ^ 1] = 2;
                    trail[assigned] = unit_lit as! u32;
                    assigned += 1;
                    changed = true;
                }
            }
        }
    }
    return true;
}

fn bench_sat_dpll_idiomatic(all_clauses: const u32[:]) -> u64 {
    var lit_val: u32[>..] = []; lit_val.resize(SAT_LITS, 0);
    var trail: u32[>..] = []; trail.resize(SAT_VARS, 0);
    var dec_var: u32[>..] = []; dec_var.resize(SAT_VARS, 0);
    var dec_branch: u32[>..] = []; dec_branch.resize(SAT_VARS, 0);
    var dec_mark: i64[>..] = []; dec_mark.resize(SAT_VARS, 0);

    var sat_count: u64 = 0;
    var decisions: u64 = 0;
    var sat_hash: u64 = 0;

    for inst in SAT_INSTANCES {
        let base = inst * SAT_CLAUSES * 3;
        for i in SAT_LITS { lit_val[i] = 0; }
        var assigned = 0;
        var depth = 0;
        var is_sat = false;
        var running = true;

        while running {
            if sat_idiom_propagate(all_clauses, base, lit_val, trail, assigned) {
                var v = 0;
                while v < SAT_VARS && lit_val[v << 1] != 0 { v += 1; }
                if v == SAT_VARS {
                    is_sat = true;
                    running = false;
                } else {
                    decisions += 1;
                    dec_var[depth] = v as! u32;
                    dec_branch[depth] = 0;
                    dec_mark[depth] = assigned;
                    depth += 1;
                    let lit = v << 1;
                    lit_val[lit] = 1;
                    lit_val[lit ^ 1] = 2;
                    trail[assigned] = lit as! u32;
                    assigned += 1;
                }
            } else {
                var ok = false;
                while depth > 0 && !ok {
                    depth -= 1;
                    let mark = dec_mark[depth];
                    while assigned > mark {
                        assigned -= 1;
                        let u = trail[assigned] as i64;
                        lit_val[u] = 0;
                        lit_val[u ^ 1] = 0;
                    }
                    if dec_branch[depth] == 0 {
                        let v = dec_var[depth] as i64;
                        dec_branch[depth] = 1;
                        depth += 1;
                        let lit = (v << 1) | 1;
                        lit_val[lit] = 1;
                        lit_val[lit ^ 1] = 2;
                        trail[assigned] = lit as! u32;
                        assigned += 1;
                        ok = true;
                    }
                }
                if !ok { running = false; }
            }
        }

        if is_sat {
            sat_count += 1;
            sat_hash = sat_hash * 31 + ((inst + 1) as! u64);
        }
    }
    return (sat_count << 48) ^ (decisions * 2654435761) ^ sat_hash;
}

fn sat_opt_propagate(
    clauses: u32[:], watch_buf: u32[:], watch_len: u32[:],
    lit_val: u32[:], trail: u32[:], assigned: i64&, propagated: i64&
) -> bool {
    while propagated < assigned {
        let falsified = (trail[propagated] as i64) ^ 1;
        propagated += 1;
        let wbase = falsified * SAT_CLAUSES;
        let cnt = watch_len[falsified] as i64;
        var kept = 0;
        var i = 0;
        while i < cnt {
            let c = watch_buf[wbase + i] as i64;
            let cb = c * 3;
            if (clauses[cb] as i64) == falsified {
                clauses[cb] = clauses[cb + 1];
                clauses[cb + 1] = falsified as! u32;
            }
            let l0 = clauses[cb] as i64;
            let v0 = lit_val[l0];
            if v0 == 1 {
                watch_buf[wbase + kept] = c as! u32;
                kept += 1;
            } else {
                let l2 = clauses[cb + 2] as i64;
                if lit_val[l2] <= 1 {
                    clauses[cb + 1] = l2 as! u32;
                    clauses[cb + 2] = falsified as! u32;
                    let nl_len = watch_len[l2] as i64;
                    watch_buf[l2 * SAT_CLAUSES + nl_len] = c as! u32;
                    watch_len[l2] = (nl_len + 1) as! u32;
                } else if v0 == 0 {
                    watch_buf[wbase + kept] = c as! u32;
                    kept += 1;
                    lit_val[l0] = 1;
                    lit_val[l0 ^ 1] = 2;
                    trail[assigned] = l0 as! u32;
                    assigned += 1;
                } else {
                    while i < cnt {
                        watch_buf[wbase + kept] = watch_buf[wbase + i];
                        kept += 1;
                        i += 1;
                    }
                    watch_len[falsified] = kept as! u32;
                    return false;
                }
            }
            i += 1;
        }
        watch_len[falsified] = kept as! u32;
    }
    return true;
}

fn bench_sat_dpll_optimized(
    all_clauses: const u32[:], clauses: u32[:], watch_buf: u32[:], watch_len: u32[:]
) -> u64 {
    var lit_val: u32[>..] = []; lit_val.resize(SAT_LITS, 0);
    var trail: u32[>..] = []; trail.resize(SAT_VARS, 0);
    var dec_var: u32[>..] = []; dec_var.resize(SAT_VARS, 0);
    var dec_branch: u32[>..] = []; dec_branch.resize(SAT_VARS, 0);
    var dec_mark: i64[>..] = []; dec_mark.resize(SAT_VARS, 0);

    var sat_count: u64 = 0;
    var decisions: u64 = 0;
    var sat_hash: u64 = 0;

    for inst in SAT_INSTANCES {
        let src_base = inst * SAT_CLAUSES * 3;
        for i in (SAT_CLAUSES * 3) { clauses[i] = all_clauses[src_base + i]; }
        for l in SAT_LITS { watch_len[l] = 0; }
        for c in SAT_CLAUSES {
            let l0 = clauses[c * 3] as i64;
            let l1 = clauses[c * 3 + 1] as i64;
            let n0 = watch_len[l0] as i64;
            watch_buf[l0 * SAT_CLAUSES + n0] = c as! u32;
            watch_len[l0] = (n0 + 1) as! u32;
            let n1 = watch_len[l1] as i64;
            watch_buf[l1 * SAT_CLAUSES + n1] = c as! u32;
            watch_len[l1] = (n1 + 1) as! u32;
        }
        for i in SAT_LITS { lit_val[i] = 0; }
        var assigned = 0;
        var propagated = 0;
        var depth = 0;
        var is_sat = false;
        var running = true;

        while running {
            if sat_opt_propagate(clauses, watch_buf, watch_len, lit_val, trail, assigned, propagated) {
                var v = 0;
                if depth > 0 { v = (dec_var[depth - 1] as i64) + 1; }
                while v < SAT_VARS && lit_val[v << 1] != 0 { v += 1; }
                if v == SAT_VARS {
                    is_sat = true;
                    running = false;
                } else {
                    decisions += 1;
                    dec_var[depth] = v as! u32;
                    dec_branch[depth] = 0;
                    dec_mark[depth] = assigned;
                    depth += 1;
                    let lit = v << 1;
                    lit_val[lit] = 1;
                    lit_val[lit ^ 1] = 2;
                    trail[assigned] = lit as! u32;
                    assigned += 1;
                }
            } else {
                var ok = false;
                while depth > 0 && !ok {
                    depth -= 1;
                    let mark = dec_mark[depth];
                    while assigned > mark {
                        assigned -= 1;
                        let u = trail[assigned] as i64;
                        lit_val[u] = 0;
                        lit_val[u ^ 1] = 0;
                    }
                    propagated = mark;
                    if dec_branch[depth] == 0 {
                        let v = dec_var[depth] as i64;
                        dec_branch[depth] = 1;
                        depth += 1;
                        let lit = (v << 1) | 1;
                        lit_val[lit] = 1;
                        lit_val[lit ^ 1] = 2;
                        trail[assigned] = lit as! u32;
                        assigned += 1;
                        ok = true;
                    }
                }
                if !ok { running = false; }
            }
        }

        if is_sat {
            sat_count += 1;
            sat_hash = sat_hash * 31 + ((inst + 1) as! u64);
        }
    }
    return (sat_count << 48) ^ (decisions * 2654435761) ^ sat_hash;
}

fn dispatch_case(
    id: i64,
    ac_pat_off: const u32[:], ac_pat_bytes: const u8[:], ac_text: const u8[:],
    ac_next: u32[:], ac_fail: u32[:], ac_queue: u32[:],
    ac_ending: u32[:], ac_outputs: u32[:], ac_visits: u32[:],
    sa_text: const u8[:], sa_sa: u32[:], sa_order: u32[:],
    sa_ra: u32[:], sa_rb: u32[:], sa_cnt: u32[:],
    rx_lines: const u8[:], rx_op: const u32[:], rx_a: const u32[:], rx_b: const u32[:],
    rx_cm: u32[:], rx_tlo: u32[:], rx_thi: u32[:],
    sat_all: const u32[:], sat_wcl: u32[:], sat_wbuf: u32[:], sat_wlen: u32[:]
) -> u64 {
    if id == 0 { return bench_aho_corasick_idiomatic(ac_pat_off, ac_pat_bytes, ac_text); }
    else if id == 1 { return bench_aho_corasick_optimized(ac_pat_off, ac_pat_bytes, ac_text, ac_next, ac_fail, ac_queue, ac_ending, ac_outputs, ac_visits); }
    else if id == 2 { return bench_suffix_array_idiomatic(sa_text); }
    else if id == 3 { return bench_suffix_array_optimized(sa_text, sa_sa, sa_order, sa_ra, sa_rb, sa_cnt); }
    else if id == 4 { return bench_regex_nfa_idiomatic(rx_lines, rx_op, rx_a, rx_b); }
    else if id == 5 { return bench_regex_nfa_optimized(rx_lines, rx_op, rx_a, rx_b, rx_cm, rx_tlo, rx_thi); }
    else if id == 6 { return bench_sat_dpll_idiomatic(sat_all); }
    else { return bench_sat_dpll_optimized(sat_all, sat_wcl, sat_wbuf, sat_wlen); }
}

fn run_case(
    name: const u8[:], variant: const u8[:], id: i64,
    ac_pat_off: const u32[:], ac_pat_bytes: const u8[:], ac_text: const u8[:],
    ac_next: u32[:], ac_fail: u32[:], ac_queue: u32[:],
    ac_ending: u32[:], ac_outputs: u32[:], ac_visits: u32[:],
    sa_text: const u8[:], sa_sa: u32[:], sa_order: u32[:],
    sa_ra: u32[:], sa_rb: u32[:], sa_cnt: u32[:],
    rx_lines: const u8[:], rx_op: const u32[:], rx_a: const u32[:], rx_b: const u32[:],
    rx_cm: u32[:], rx_tlo: u32[:], rx_thi: u32[:],
    sat_all: const u32[:], sat_wcl: u32[:], sat_wbuf: u32[:], sat_wlen: u32[:]
) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;

    let t0 = clock_ns();
    var chk = bench_black_box(dispatch_case(
        id, ac_pat_off, ac_pat_bytes, ac_text, ac_next, ac_fail, ac_queue, ac_ending, ac_outputs, ac_visits,
        sa_text, sa_sa, sa_order, sa_ra, sa_rb, sa_cnt,
        rx_lines, rx_op, rx_a, rx_b, rx_cm, rx_tlo, rx_thi,
        sat_all, sat_wcl, sat_wbuf, sat_wlen));
    var dt = clock_ns() - t0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }

    for w in 2 {
        chk = bench_black_box(dispatch_case(
            id, ac_pat_off, ac_pat_bytes, ac_text, ac_next, ac_fail, ac_queue, ac_ending, ac_outputs, ac_visits,
            sa_text, sa_sa, sa_order, sa_ra, sa_rb, sa_cnt,
            rx_lines, rx_op, rx_a, rx_b, rx_cm, rx_tlo, rx_thi,
            sat_all, sat_wcl, sat_wbuf, sat_wlen));
    }

    var samples: u64[>..] = [];
    for s in num_samples {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            acc = bench_black_box(dispatch_case(
                id, ac_pat_off, ac_pat_bytes, ac_text, ac_next, ac_fail, ac_queue, ac_ending, ac_outputs, ac_visits,
                sa_text, sa_sa, sa_order, sa_ra, sa_rb, sa_cnt,
                rx_lines, rx_op, rx_a, rx_b, rx_cm, rx_tlo, rx_thi,
                sat_all, sat_wcl, sat_wbuf, sat_wlen));
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report(name, variant, chk, batch, samples);
}

fn main() {
    var ac_pat_off: u32[>..] = [];
    var ac_pat_bytes: u8[>..] = [];
    var ac_text: u8[>..] = [];
    ac_init(ac_pat_off, ac_pat_bytes, ac_text);
    var ac_next: u32[>..] = []; ac_next.resize(AC_MAX_NODES * AC_LETTERS, 0);
    var ac_fail: u32[>..] = []; ac_fail.resize(AC_MAX_NODES, 0);
    var ac_queue: u32[>..] = []; ac_queue.resize(AC_MAX_NODES, 0);
    var ac_ending: u32[>..] = []; ac_ending.resize(AC_PATTERNS, 0);
    var ac_outputs: u32[>..] = []; ac_outputs.resize(AC_MAX_NODES, 0);
    var ac_visits: u32[>..] = []; ac_visits.resize(AC_MAX_NODES, 0);

    var sa_text: u8[>..] = [];
    sa_init(sa_text);
    var sa_sa: u32[>..] = []; sa_sa.resize(SA_N, 0);
    var sa_order: u32[>..] = []; sa_order.resize(SA_N, 0);
    var sa_ra: u32[>..] = []; sa_ra.resize(SA_N * 2, 0);
    var sa_rb: u32[>..] = []; sa_rb.resize(SA_N * 2, 0);
    var sa_cnt: u32[>..] = []; sa_cnt.resize(SA_N + 1, 0);

    var rx_lines: u8[>..] = [];
    regex_init(rx_lines);
    var rx_op: u32[>..] = [];
    var rx_a: u32[>..] = [];
    var rx_b: u32[>..] = [];
    rx_prog_init(rx_op, rx_a, rx_b);
    var rx_cm: u32[>..] = []; rx_cm.resize(256, 0);
    var rx_tlo: u32[>..] = []; rx_tlo.resize(256, 0);
    var rx_thi: u32[>..] = []; rx_thi.resize(256, 0);

    var sat_all: u32[>..] = [];
    sat_init(sat_all);
    var sat_wcl: u32[>..] = []; sat_wcl.resize(SAT_CLAUSES * 3, 0);
    var sat_wbuf: u32[>..] = []; sat_wbuf.resize(SAT_LITS * SAT_CLAUSES, 0);
    var sat_wlen: u32[>..] = []; sat_wlen.resize(SAT_LITS, 0);

    run_case("aho_corasick", "idiomatic", 0, ac_pat_off, ac_pat_bytes, ac_text, ac_next, ac_fail, ac_queue, ac_ending, ac_outputs, ac_visits, sa_text, sa_sa, sa_order, sa_ra, sa_rb, sa_cnt, rx_lines, rx_op, rx_a, rx_b, rx_cm, rx_tlo, rx_thi, sat_all, sat_wcl, sat_wbuf, sat_wlen);
    run_case("aho_corasick", "optimized", 1, ac_pat_off, ac_pat_bytes, ac_text, ac_next, ac_fail, ac_queue, ac_ending, ac_outputs, ac_visits, sa_text, sa_sa, sa_order, sa_ra, sa_rb, sa_cnt, rx_lines, rx_op, rx_a, rx_b, rx_cm, rx_tlo, rx_thi, sat_all, sat_wcl, sat_wbuf, sat_wlen);
    run_case("suffix_array", "idiomatic", 2, ac_pat_off, ac_pat_bytes, ac_text, ac_next, ac_fail, ac_queue, ac_ending, ac_outputs, ac_visits, sa_text, sa_sa, sa_order, sa_ra, sa_rb, sa_cnt, rx_lines, rx_op, rx_a, rx_b, rx_cm, rx_tlo, rx_thi, sat_all, sat_wcl, sat_wbuf, sat_wlen);
    run_case("suffix_array", "optimized", 3, ac_pat_off, ac_pat_bytes, ac_text, ac_next, ac_fail, ac_queue, ac_ending, ac_outputs, ac_visits, sa_text, sa_sa, sa_order, sa_ra, sa_rb, sa_cnt, rx_lines, rx_op, rx_a, rx_b, rx_cm, rx_tlo, rx_thi, sat_all, sat_wcl, sat_wbuf, sat_wlen);
    run_case("regex_nfa", "idiomatic", 4, ac_pat_off, ac_pat_bytes, ac_text, ac_next, ac_fail, ac_queue, ac_ending, ac_outputs, ac_visits, sa_text, sa_sa, sa_order, sa_ra, sa_rb, sa_cnt, rx_lines, rx_op, rx_a, rx_b, rx_cm, rx_tlo, rx_thi, sat_all, sat_wcl, sat_wbuf, sat_wlen);
    run_case("regex_nfa", "optimized", 5, ac_pat_off, ac_pat_bytes, ac_text, ac_next, ac_fail, ac_queue, ac_ending, ac_outputs, ac_visits, sa_text, sa_sa, sa_order, sa_ra, sa_rb, sa_cnt, rx_lines, rx_op, rx_a, rx_b, rx_cm, rx_tlo, rx_thi, sat_all, sat_wcl, sat_wbuf, sat_wlen);
    run_case("sat_dpll", "idiomatic", 6, ac_pat_off, ac_pat_bytes, ac_text, ac_next, ac_fail, ac_queue, ac_ending, ac_outputs, ac_visits, sa_text, sa_sa, sa_order, sa_ra, sa_rb, sa_cnt, rx_lines, rx_op, rx_a, rx_b, rx_cm, rx_tlo, rx_thi, sat_all, sat_wcl, sat_wbuf, sat_wlen);
    run_case("sat_dpll", "optimized", 7, ac_pat_off, ac_pat_bytes, ac_text, ac_next, ac_fail, ac_queue, ac_ending, ac_outputs, ac_visits, sa_text, sa_sa, sa_order, sa_ra, sa_rb, sa_cnt, rx_lines, rx_op, rx_a, rx_b, rx_cm, rx_tlo, rx_thi, sat_all, sat_wcl, sat_wbuf, sat_wlen);
}

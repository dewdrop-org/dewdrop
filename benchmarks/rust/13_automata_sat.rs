#[path = "bench_common.rs"]
mod bench_common;
use bench_common::{bench_run, splitmix64_next};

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

struct AcData {
    pat_off: Vec<u32>,
    pat_bytes: Vec<u8>,
    text: Vec<u8>,
}

struct AcWork {
    next: Vec<u32>,
    fail: Vec<u32>,
    queue: Vec<u32>,
    ending: Vec<u32>,
    outputs: Vec<u32>,
    visits: Vec<u32>,
}

fn ac_make() -> AcData {
    let mut seed = 0x1122334455667788u64;
    let mut pat_off = vec![0u32; AC_PATTERNS + 1];
    let mut pat_bytes = Vec::with_capacity(AC_PATTERNS * 12);
    for p in 0..AC_PATTERNS {
        pat_off[p] = pat_bytes.len() as u32;
        let len = 4 + (splitmix64_next(&mut seed) & 7) as usize;
        for _ in 0..len {
            pat_bytes.push((splitmix64_next(&mut seed) & 7) as u8);
        }
    }
    pat_off[AC_PATTERNS] = pat_bytes.len() as u32;

    let mut text = vec![0u8; AC_TEXT_LEN];
    let mut at = 0usize;
    while at < AC_TEXT_LEN {
        let r = splitmix64_next(&mut seed);
        for i in 0..8 {
            text[at + i] = ((r >> (8 * i)) & 7) as u8;
        }
        at += 8;
    }
    AcData { pat_off, pat_bytes, text }
}

fn bench_aho_corasick_idiomatic(d: &AcData) -> u64 {
    let mut next = vec![0u32; AC_MAX_NODES * AC_LETTERS];
    let mut fail = vec![0u32; AC_MAX_NODES];
    let mut queue = vec![0u32; AC_MAX_NODES];
    let mut ending = vec![0u32; AC_PATTERNS];
    let mut outputs = vec![0u32; AC_MAX_NODES];
    let mut visits = vec![0u32; AC_MAX_NODES];

    let mut nodes = 1u32;
    for p in 0..AC_PATTERNS {
        let start = d.pat_off[p] as usize;
        let end = d.pat_off[p + 1] as usize;
        let mut node = 0usize;
        for i in start..end {
            let c = d.pat_bytes[i] as usize;
            let slot = node * AC_LETTERS + c;
            if next[slot] == 0 {
                next[slot] = nodes;
                nodes += 1;
            }
            node = next[slot] as usize;
        }
        ending[p] = node as u32;
        outputs[node] += 1;
    }

    let mut head = 0usize;
    let mut tail = 0usize;
    for c in 0..AC_LETTERS {
        if next[c] != 0 {
            let child = next[c];
            fail[child as usize] = 0;
            queue[tail] = child;
            tail += 1;
        }
    }
    while head < tail {
        let node = queue[head] as usize;
        head += 1;
        let fn_node = fail[node] as usize;
        outputs[node] += outputs[fn_node];
        for c in 0..AC_LETTERS {
            let child = next[node * AC_LETTERS + c];
            if child != 0 {
                let mut f = fn_node;
                while f != 0 && next[f * AC_LETTERS + c] == 0 {
                    f = fail[f] as usize;
                }
                fail[child as usize] = next[f * AC_LETTERS + c];
                queue[tail] = child;
                tail += 1;
            }
        }
    }

    let mut matches = 0u64;
    let mut node = 0usize;
    for i in 0..AC_TEXT_LEN {
        let c = d.text[i] as usize;
        while node != 0 && next[node * AC_LETTERS + c] == 0 {
            node = fail[node] as usize;
        }
        node = next[node * AC_LETTERS + c] as usize;
        matches += outputs[node] as u64;
        visits[node] += 1;
    }

    let mut i = tail;
    while i > 0 {
        i -= 1;
        let qn = queue[i] as usize;
        let fn_qn = fail[qn] as usize;
        visits[fn_qn] += visits[qn];
    }

    let mut chk = 0u64;
    for p in 0..AC_PATTERNS {
        chk = chk.wrapping_mul(31).wrapping_add(visits[ending[p] as usize] as u64);
    }
    chk ^ matches.wrapping_mul(0x9e3779b97f4a7c15)
}

fn bench_aho_corasick_optimized(d: &AcData, w: &mut AcWork) -> u64 {
    unsafe {
        let next = w.next.as_mut_ptr();
        let fail = w.fail.as_mut_ptr();
        let queue = w.queue.as_mut_ptr();
        let ending = w.ending.as_mut_ptr();
        let outputs = w.outputs.as_mut_ptr();
        let visits = w.visits.as_mut_ptr();
        let pat_off = d.pat_off.as_ptr();
        let pat_bytes = d.pat_bytes.as_ptr();
        let text = d.text.as_ptr();

        std::ptr::write_bytes(next, 0, AC_LETTERS);
        *outputs = 0;
        let mut nodes = 1u32;

        for p in 0..AC_PATTERNS {
            let start = *pat_off.add(p) as usize;
            let end = *pat_off.add(p + 1) as usize;
            let mut node = 0usize;
            for i in start..end {
                let slot = (node << 3) | (*pat_bytes.add(i) as usize);
                let mut child = *next.add(slot);
                if child == 0 {
                    child = nodes;
                    nodes += 1;
                    let cbase = (child as usize) << 3;
                    std::ptr::write_bytes(next.add(cbase), 0, AC_LETTERS);
                    *outputs.add(child as usize) = 0;
                    *next.add(slot) = child;
                }
                node = child as usize;
            }
            *ending.add(p) = node as u32;
            *outputs.add(node) += 1;
        }

        *fail = 0;
        let mut head = 0usize;
        let mut tail = 0usize;
        for c in 0..AC_LETTERS {
            let child = *next.add(c);
            if child != 0 {
                *fail.add(child as usize) = 0;
                *queue.add(tail) = child;
                tail += 1;
            }
        }
        while head < tail {
            let node = *queue.add(head) as usize;
            head += 1;
            let fn_node = *fail.add(node) as usize;
            *outputs.add(node) += *outputs.add(fn_node);
            let nbase = node << 3;
            let fbase = fn_node << 3;
            for c in 0..AC_LETTERS {
                let child = *next.add(nbase + c);
                let by_fail = *next.add(fbase + c);
                if child == 0 {
                    *next.add(nbase + c) = by_fail;
                } else {
                    *fail.add(child as usize) = by_fail;
                    *queue.add(tail) = child;
                    tail += 1;
                }
            }
        }

        std::ptr::write_bytes(visits, 0, nodes as usize);
        let mut matches = 0u64;
        let mut node = 0usize;
        let mut i = 0usize;
        while i < AC_TEXT_LEN {
            node = *next.add((node << 3) | (*text.add(i) as usize)) as usize;
            matches += *outputs.add(node) as u64;
            *visits.add(node) += 1;

            node = *next.add((node << 3) | (*text.add(i + 1) as usize)) as usize;
            matches += *outputs.add(node) as u64;
            *visits.add(node) += 1;

            node = *next.add((node << 3) | (*text.add(i + 2) as usize)) as usize;
            matches += *outputs.add(node) as u64;
            *visits.add(node) += 1;

            node = *next.add((node << 3) | (*text.add(i + 3) as usize)) as usize;
            matches += *outputs.add(node) as u64;
            *visits.add(node) += 1;
            i += 4;
        }

        let mut j = tail;
        while j > 0 {
            j -= 1;
            let qn = *queue.add(j) as usize;
            let fn_qn = *fail.add(qn) as usize;
            *visits.add(fn_qn) += *visits.add(qn);
        }

        let mut chk = 0u64;
        for p in 0..AC_PATTERNS {
            chk = chk.wrapping_mul(31).wrapping_add(*visits.add(*ending.add(p) as usize) as u64);
        }
        chk ^ matches.wrapping_mul(0x9e3779b97f4a7c15)
    }
}

// ============================================================================
// 2. Suffix Array Construction (Prefix Doubling) + Kasai LCP
// ============================================================================
const SA_N: usize = 16384;

struct SaWork {
    sa: Vec<u32>,
    order: Vec<u32>,
    rank_a: Vec<u32>,
    rank_b: Vec<u32>,
    count: Vec<u32>,
}

fn sa_make() -> Vec<u8> {
    let mut text = vec![0u8; SA_N];
    let mut state = 0x2233445566778899u64;
    let mut at = 0usize;
    while at < SA_N {
        let r = splitmix64_next(&mut state);
        if at < 64 || (r & 3) == 0 {
            text[at] = b'a' + (((r >> 2) & 3) as u8);
            at += 1;
        } else {
            let count = 8 + ((r >> 4) % 56) as usize;
            let from = ((r >> 32) % (at as u64)) as usize;
            for i in 0..count {
                if at >= SA_N {
                    break;
                }
                text[at] = text[from + i];
                at += 1;
            }
        }
    }
    text
}

fn sa_kasai_checksum(text: &[u8], sa: &[u32], inv: &mut [u32]) -> u64 {
    for r in 0..SA_N {
        inv[sa[r] as usize] = r as u32;
    }
    let mut lcp_sum = 0u64;
    let mut lcp_max = 0u64;
    let mut h = 0usize;
    for i in 0..SA_N {
        let r = inv[i] as usize;
        if r == 0 {
            h = 0;
            continue;
        }
        let j = sa[r - 1] as usize;
        while i + h < SA_N && j + h < SA_N && text[i + h] == text[j + h] {
            h += 1;
        }
        lcp_sum += h as u64;
        if (h as u64) > lcp_max {
            lcp_max = h as u64;
        }
        if h > 0 {
            h -= 1;
        }
    }
    let mut fnv = 0xcbf29ce484222325u64;
    for r in 0..SA_N {
        fnv = (fnv ^ (sa[r] as u64)).wrapping_mul(0x100000001b3);
    }
    fnv ^ lcp_sum.wrapping_mul(0x9e3779b97f4a7c15) ^ (lcp_max << 32)
}

fn bench_suffix_array_idiomatic(text: &[u8]) -> u64 {
    let mut sa = vec![0u32; SA_N];
    let mut order = vec![0u32; SA_N];
    let mut rank = vec![0u32; SA_N];
    let mut next_rank = vec![0u32; SA_N];
    let mut count = vec![0u32; SA_N + 1];

    for i in 0..SA_N {
        sa[i] = i as u32;
        rank[i] = text[i] as u32;
    }
    let mut classes = 256usize;
    let mut k = 1usize;
    while k < SA_N {
        count[..classes].fill(0);
        for i in 0..SA_N {
            let key2 = if i + k < SA_N { rank[i + k] as usize } else { 0 };
            count[key2] += 1;
        }
        for c in 1..classes {
            count[c] += count[c - 1];
        }
        let mut i = SA_N;
        while i > 0 {
            i -= 1;
            let key2 = if i + k < SA_N { rank[i + k] as usize } else { 0 };
            count[key2] -= 1;
            order[count[key2] as usize] = i as u32;
        }

        count[..classes].fill(0);
        for j in 0..SA_N {
            count[rank[order[j] as usize] as usize] += 1;
        }
        for c in 1..classes {
            count[c] += count[c - 1];
        }
        let mut j = SA_N;
        while j > 0 {
            j -= 1;
            let idx = order[j] as usize;
            let r = rank[idx] as usize;
            count[r] -= 1;
            sa[count[r] as usize] = idx as u32;
        }

        next_rank[sa[0] as usize] = 1;
        let mut rnum = 1u32;
        for j in 1..SA_N {
            let a = sa[j - 1] as usize;
            let b = sa[j] as usize;
            let a2 = if a + k < SA_N { rank[a + k] } else { 0 };
            let b2 = if b + k < SA_N { rank[b + k] } else { 0 };
            if rank[a] != rank[b] || a2 != b2 {
                rnum += 1;
            }
            next_rank[b] = rnum;
        }
        rank.copy_from_slice(&next_rank);
        classes = (rnum as usize) + 1;
        if rnum as usize == SA_N {
            break;
        }
        k <<= 1;
    }

    sa_kasai_checksum(text, &sa, &mut rank)
}

fn bench_suffix_array_optimized(text: &[u8], w: &mut SaWork) -> u64 {
    unsafe {
        let sa = w.sa.as_mut_ptr();
        let order = w.order.as_mut_ptr();
        let mut rank = w.rank_a.as_mut_ptr();
        let mut next_rank = w.rank_b.as_mut_ptr();
        let count = w.count.as_mut_ptr();
        let tp = text.as_ptr();

        std::ptr::write_bytes(rank.add(SA_N), 0, SA_N);
        std::ptr::write_bytes(next_rank.add(SA_N), 0, SA_N);

        std::ptr::write_bytes(count, 0, 256);
        for i in 0..SA_N {
            *count.add(*tp.add(i) as usize) += 1;
        }
        for c in 1..256usize {
            *count.add(c) += *count.add(c - 1);
        }
        let mut i = SA_N;
        while i > 0 {
            i -= 1;
            let ch = *tp.add(i) as usize;
            let pos = *count.add(ch) - 1;
            *count.add(ch) = pos;
            *sa.add(pos as usize) = i as u32;
        }
        let mut rnum = 1u32;
        let s0 = *sa as usize;
        *rank.add(s0) = 1;
        let mut prev_ch = *tp.add(s0);
        for j in 1..SA_N {
            let idx = *sa.add(j) as usize;
            let ch = *tp.add(idx);
            if ch != prev_ch {
                rnum += 1;
                prev_ch = ch;
            }
            *rank.add(idx) = rnum;
        }

        let mut k = 1usize;
        while k < SA_N && (rnum as usize) < SA_N {
            let mut m = 0usize;
            for i in (SA_N - k)..SA_N {
                *order.add(m) = i as u32;
                m += 1;
            }
            for j in 0..SA_N {
                let s = *sa.add(j) as usize;
                if s >= k {
                    *order.add(m) = (s - k) as u32;
                    m += 1;
                }
            }

            let classes = (rnum as usize) + 1;
            std::ptr::write_bytes(count, 0, classes);
            for i in 0..SA_N {
                *count.add(*rank.add(i) as usize) += 1;
            }
            for c in 1..classes {
                *count.add(c) += *count.add(c - 1);
            }
            let mut j = SA_N;
            while j > 0 {
                j -= 1;
                let idx = *order.add(j) as usize;
                let r = *rank.add(idx) as usize;
                let pos = *count.add(r) - 1;
                *count.add(r) = pos;
                *sa.add(pos as usize) = idx as u32;
            }

            let p0 = *sa as usize;
            let mut prev1 = *rank.add(p0);
            let mut prev2 = *rank.add(p0 + k);
            rnum = 1;
            *next_rank.add(p0) = 1;
            for j in 1..SA_N {
                let idx = *sa.add(j) as usize;
                let cur1 = *rank.add(idx);
                let cur2 = *rank.add(idx + k);
                if cur1 != prev1 || cur2 != prev2 {
                    rnum += 1;
                    prev1 = cur1;
                    prev2 = cur2;
                }
                *next_rank.add(idx) = rnum;
            }
            std::mem::swap(&mut rank, &mut next_rank);
            k <<= 1;
        }
    }

    sa_kasai_checksum(text, &w.sa, &mut w.order)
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

#[derive(Copy, Clone)]
struct RxInst {
    op: u32,
    a: u32,
    b: u32,
}

const RX_PROG: [RxInst; REGEX_STATES] = [
    RxInst { op: RX_SPLIT, a: 1, b: 3 },
    RxInst { op: RX_RANGE, a: 0, b: 255 },
    RxInst { op: RX_JUMP, a: 0, b: 0 },
    RxInst { op: RX_SPLIT, a: 4, b: 8 },
    RxInst { op: RX_RANGE, a: b'e' as u32, b: b'e' as u32 },
    RxInst { op: RX_RANGE, a: b'r' as u32, b: b'r' as u32 },
    RxInst { op: RX_RANGE, a: b'r' as u32, b: b'r' as u32 },
    RxInst { op: RX_JUMP, a: 12, b: 0 },
    RxInst { op: RX_RANGE, a: b'w' as u32, b: b'w' as u32 },
    RxInst { op: RX_RANGE, a: b'a' as u32, b: b'a' as u32 },
    RxInst { op: RX_RANGE, a: b'r' as u32, b: b'r' as u32 },
    RxInst { op: RX_RANGE, a: b'n' as u32, b: b'n' as u32 },
    RxInst { op: RX_RANGE, a: b'0' as u32, b: b'9' as u32 },
    RxInst { op: RX_SPLIT, a: 12, b: 14 },
    RxInst { op: RX_RANGE, a: b':' as u32, b: b':' as u32 },
    RxInst { op: RX_RANGE, a: b'a' as u32, b: b'z' as u32 },
    RxInst { op: RX_SPLIT, a: 15, b: 17 },
    RxInst { op: RX_SPLIT, a: 18, b: 21 },
    RxInst { op: RX_RANGE, a: b'd' as u32, b: b'd' as u32 },
    RxInst { op: RX_RANGE, a: b'x' as u32, b: b'x' as u32 },
    RxInst { op: RX_JUMP, a: 23, b: 0 },
    RxInst { op: RX_RANGE, a: b'v' as u32, b: b'v' as u32 },
    RxInst { op: RX_RANGE, a: b'k' as u32, b: b'k' as u32 },
    RxInst { op: RX_SPLIT, a: 24, b: 26 },
    RxInst { op: RX_RANGE, a: b'0' as u32, b: b'9' as u32 },
    RxInst { op: RX_JUMP, a: 27, b: 0 },
    RxInst { op: RX_RANGE, a: b'a' as u32, b: b'f' as u32 },
    RxInst { op: RX_SPLIT, a: 23, b: 28 },
    RxInst { op: RX_MATCH, a: 0, b: 0 },
];

struct RxWork {
    char_mask: [u32; 256],
    trans_lo: [u32; 256],
    trans_hi: [u32; 256],
}

fn regex_make() -> Vec<u8> {
    let entries: [&[u8]; 8] = [
        b"err42:shddx3f",
        b"warn7:qvk0a",
        b"err:shddx3f",
        b"note42:shddx3f",
        b"warn13_shddx3f",
        b"err5:shdgl3f",
        b"warn99:vk",
        b"err1:abvkf",
    ];
    let mut lines = vec![0u8; REGEX_LINES * REGEX_LINE_LEN];
    let mut state = 0x33445566778899aau64;
    for n in 0..REGEX_LINES {
        let r = splitmix64_next(&mut state);
        let base = n * REGEX_LINE_LEN;
        for i in 0..REGEX_LINE_LEN {
            lines[base + i] = b'a' + ((r.wrapping_add((7 * i) as u64) % 26) as u8);
        }
        let ei = ((r >> 8) & 7) as usize;
        let at = ((r >> 16) % 32) as usize;
        let entry = entries[ei];
        for (i, &b) in entry.iter().enumerate() {
            lines[base + at + i] = b;
        }
    }
    lines
}

fn rx_add_state(set: &mut [u32], count: &mut usize, seen: &mut [u32], gen: u32, start: u32) {
    let mut stk = [0u32; 16];
    let mut sp = 0usize;
    stk[sp] = start;
    sp += 1;
    while sp > 0 {
        sp -= 1;
        let s = stk[sp] as usize;
        let inst = RX_PROG[s];
        if inst.op == RX_SPLIT {
            stk[sp] = inst.b;
            sp += 1;
            stk[sp] = inst.a;
            sp += 1;
        } else if inst.op == RX_JUMP {
            stk[sp] = inst.a;
            sp += 1;
        } else if seen[s] != gen {
            seen[s] = gen;
            set[*count] = s as u32;
            *count += 1;
        }
    }
}

fn bench_regex_nfa_idiomatic(lines: &[u8]) -> u64 {
    let mut cur = [0u32; REGEX_STATES];
    let mut nxt = [0u32; REGEX_STATES];
    let mut seen = [0u32; REGEX_STATES];
    let mut gen = 1u32;

    let mut matched = 0u64;
    let mut sum = 0u64;
    for n in 0..REGEX_LINES {
        let line = &lines[n * REGEX_LINE_LEN..(n + 1) * REGEX_LINE_LEN];
        let mut count = 0usize;
        gen += 1;
        rx_add_state(&mut cur, &mut count, &mut seen, gen, 0);
        let mut is_match = false;
        for &byte in line {
            let ch = byte as u32;
            let mut nxt_count = 0usize;
            gen += 1;
            for k in 0..count {
                let s = cur[k] as usize;
                let inst = RX_PROG[s];
                if inst.op == RX_MATCH {
                    is_match = true;
                    break;
                }
                if ch >= inst.a && ch <= inst.b {
                    rx_add_state(&mut nxt, &mut nxt_count, &mut seen, gen, (s + 1) as u32);
                }
            }
            if is_match {
                break;
            }
            cur[..nxt_count].copy_from_slice(&nxt[..nxt_count]);
            count = nxt_count;
        }
        if !is_match {
            for k in 0..count {
                if RX_PROG[cur[k] as usize].op == RX_MATCH {
                    is_match = true;
                    break;
                }
            }
        }
        if is_match {
            matched += 1;
            sum += n as u64;
        }
    }
    (matched << 32) ^ sum
}

fn rx_eps_mask_compact(start: u32, state_to_bit: &[i32; REGEX_STATES]) -> u32 {
    let mut stk = [0u32; 16];
    let mut sp = 0usize;
    let mut mask = 0u32;
    stk[sp] = start;
    sp += 1;
    while sp > 0 {
        sp -= 1;
        let s = stk[sp] as usize;
        let inst = RX_PROG[s];
        if inst.op == RX_SPLIT {
            stk[sp] = inst.b;
            sp += 1;
            stk[sp] = inst.a;
            sp += 1;
        } else if inst.op == RX_JUMP {
            stk[sp] = inst.a;
            sp += 1;
        } else {
            let b = state_to_bit[s];
            if b >= 0 {
                mask |= 1u32 << (b as u32);
            }
        }
    }
    mask
}

fn bench_regex_nfa_optimized(lines: &[u8], w: &mut RxWork) -> u64 {
    let mut state_to_bit = [-1i32; REGEX_STATES];
    let mut bit_to_state = [0usize; 17];
    let mut nbits = 0usize;
    let match_bit_idx = 16u32;
    for s in 0..REGEX_STATES {
        if RX_PROG[s].op == RX_RANGE && s != 1 {
            state_to_bit[s] = nbits as i32;
            bit_to_state[nbits] = s;
            nbits += 1;
        } else if RX_PROG[s].op == RX_MATCH {
            state_to_bit[s] = match_bit_idx as i32;
        }
    }

    let init_mask = rx_eps_mask_compact(0, &state_to_bit);
    let match_bit = 1u32 << match_bit_idx;
    let mut step_mask = [0u32; 16];
    for k in 0..16 {
        step_mask[k] = rx_eps_mask_compact((bit_to_state[k] + 1) as u32, &state_to_bit);
    }

    for ch in 0..256u32 {
        let mut cm = 0u32;
        for k in 0..16 {
            let inst = RX_PROG[bit_to_state[k]];
            if ch >= inst.a && ch <= inst.b {
                cm |= 1u32 << (k as u32);
            }
        }
        w.char_mask[ch as usize] = cm;
    }

    w.trans_lo[0] = 0;
    w.trans_hi[0] = 0;
    for m in 1..256usize {
        let lsb = m.trailing_zeros() as usize;
        let prev = m & (m - 1);
        w.trans_lo[m] = w.trans_lo[prev] | step_mask[lsb];
        w.trans_hi[m] = w.trans_hi[prev] | step_mask[8 + lsb];
    }

    let mut matched = 0u64;
    let mut sum = 0u64;
    unsafe {
        let cmask = w.char_mask.as_ptr();
        let tlo = w.trans_lo.as_ptr();
        let thi = w.trans_hi.as_ptr();
        let lp = lines.as_ptr();
        for n in 0..REGEX_LINES {
            let line = lp.add(n * REGEX_LINE_LEN);
            let mut st = init_mask;
            let mut i = 0usize;
            while i < REGEX_LINE_LEN {
                let m0 = st & *cmask.add(*line.add(i) as usize);
                st = (st & match_bit) | init_mask | *tlo.add((m0 & 255) as usize) | *thi.add((m0 >> 8) as usize);
                let m1 = st & *cmask.add(*line.add(i + 1) as usize);
                st = (st & match_bit) | init_mask | *tlo.add((m1 & 255) as usize) | *thi.add((m1 >> 8) as usize);
                let m2 = st & *cmask.add(*line.add(i + 2) as usize);
                st = (st & match_bit) | init_mask | *tlo.add((m2 & 255) as usize) | *thi.add((m2 >> 8) as usize);
                let m3 = st & *cmask.add(*line.add(i + 3) as usize);
                st = (st & match_bit) | init_mask | *tlo.add((m3 & 255) as usize) | *thi.add((m3 >> 8) as usize);
                i += 4;
            }
            if (st & match_bit) != 0 {
                matched += 1;
                sum += n as u64;
            }
        }
    }
    (matched << 32) ^ sum
}

// ============================================================================
// 4. Random 3-SAT DPLL Solver (36 vars, 153 clauses, 32 instances)
// ============================================================================
const SAT_VARS: usize = 36;
const SAT_LITS: usize = SAT_VARS * 2;
const SAT_CLAUSES: usize = 153;
const SAT_INSTANCES: usize = 32;

struct SatWork {
    work_clauses: Vec<u32>,
    watch_buf: Vec<u32>,
    watch_len: Vec<u32>,
}

fn sat_make() -> Vec<u32> {
    let mut clauses = vec![0u32; SAT_INSTANCES * SAT_CLAUSES * 3];
    let mut state = 0x445566778899aabbu64;
    for inst in 0..SAT_INSTANCES {
        let base = inst * SAT_CLAUSES * 3;
        for c in 0..SAT_CLAUSES {
            let cb = base + c * 3;
            for k in 0..3 {
                loop {
                    let r = splitmix64_next(&mut state);
                    let v = (r % (SAT_VARS as u64)) as u32;
                    let mut dup = false;
                    for j in 0..k {
                        if (clauses[cb + j] >> 1) == v {
                            dup = true;
                            break;
                        }
                    }
                    if !dup {
                        clauses[cb + k] = (v << 1) | ((r >> 63) as u32);
                        break;
                    }
                }
            }
        }
    }
    clauses
}

fn sat_idiom_propagate(
    clauses: &[u32],
    lit_val: &mut [u32; SAT_LITS],
    trail: &mut [u32; SAT_VARS],
    assigned: &mut usize,
) -> bool {
    let mut changed = true;
    while changed {
        changed = false;
        for c in 0..SAT_CLAUSES {
            let l0 = clauses[c * 3] as usize;
            let l1 = clauses[c * 3 + 1] as usize;
            let l2 = clauses[c * 3 + 2] as usize;
            let v0 = lit_val[l0];
            let v1 = lit_val[l1];
            let v2 = lit_val[l2];
            if v0 == 1 || v1 == 1 || v2 == 1 {
                continue;
            }
            let mut free_cnt = 0u32;
            let mut unit_lit = 0usize;
            if v0 == 0 { free_cnt += 1; unit_lit = l0; }
            if v1 == 0 { free_cnt += 1; unit_lit = l1; }
            if v2 == 0 { free_cnt += 1; unit_lit = l2; }
            if free_cnt == 0 {
                return false;
            }
            if free_cnt == 1 {
                lit_val[unit_lit] = 1;
                lit_val[unit_lit ^ 1] = 2;
                trail[*assigned] = unit_lit as u32;
                *assigned += 1;
                changed = true;
            }
        }
    }
    true
}

fn bench_sat_dpll_idiomatic(all_clauses: &[u32]) -> u64 {
    let mut lit_val = [0u32; SAT_LITS];
    let mut trail = [0u32; SAT_VARS];
    let mut dec_var = [0u32; SAT_VARS];
    let mut dec_branch = [0u32; SAT_VARS];
    let mut dec_mark = [0usize; SAT_VARS];

    let mut sat_count = 0u64;
    let mut decisions = 0u64;
    let mut sat_hash = 0u64;

    for inst in 0..SAT_INSTANCES {
        let clauses = &all_clauses[inst * SAT_CLAUSES * 3..(inst + 1) * SAT_CLAUSES * 3];
        lit_val.fill(0);
        let mut assigned = 0usize;
        let mut depth = 0usize;
        let mut is_sat = false;

        loop {
            if sat_idiom_propagate(clauses, &mut lit_val, &mut trail, &mut assigned) {
                let mut v = 0usize;
                while v < SAT_VARS && lit_val[v << 1] != 0 {
                    v += 1;
                }
                if v == SAT_VARS {
                    is_sat = true;
                    break;
                }
                decisions += 1;
                dec_var[depth] = v as u32;
                dec_branch[depth] = 0;
                dec_mark[depth] = assigned;
                depth += 1;
                let lit = v << 1;
                lit_val[lit] = 1;
                lit_val[lit ^ 1] = 2;
                trail[assigned] = lit as u32;
                assigned += 1;
            } else {
                let mut ok = false;
                while depth > 0 {
                    depth -= 1;
                    let mark = dec_mark[depth];
                    while assigned > mark {
                        assigned -= 1;
                        let u = trail[assigned] as usize;
                        lit_val[u] = 0;
                        lit_val[u ^ 1] = 0;
                    }
                    if dec_branch[depth] == 0 {
                        let v = dec_var[depth] as usize;
                        dec_branch[depth] = 1;
                        depth += 1;
                        let lit = (v << 1) | 1;
                        lit_val[lit] = 1;
                        lit_val[lit ^ 1] = 2;
                        trail[assigned] = lit as u32;
                        assigned += 1;
                        ok = true;
                        break;
                    }
                }
                if !ok {
                    break;
                }
            }
        }

        if is_sat {
            sat_count += 1;
            sat_hash = sat_hash.wrapping_mul(31).wrapping_add((inst + 1) as u64);
        }
    }
    (sat_count << 48) ^ decisions.wrapping_mul(2654435761) ^ sat_hash
}

#[inline(always)]
unsafe fn sat_opt_propagate(
    clauses: *mut u32,
    watch_buf: *mut u32,
    watch_len: *mut u32,
    lit_val: *mut u32,
    trail: *mut u32,
    assigned: &mut usize,
    propagated: &mut usize,
) -> bool {
    while *propagated < *assigned {
        let falsified = (*trail.add(*propagated) ^ 1) as usize;
        *propagated += 1;
        let wl = watch_buf.add(falsified * SAT_CLAUSES);
        let cnt = *watch_len.add(falsified) as usize;
        let mut kept = 0usize;
        let mut i = 0usize;
        while i < cnt {
            let c = *wl.add(i) as usize;
            let cl = clauses.add(c * 3);
            if *cl as usize == falsified {
                *cl = *cl.add(1);
                *cl.add(1) = falsified as u32;
            }
            let l0 = *cl as usize;
            let v0 = *lit_val.add(l0);
            if v0 == 1 {
                *wl.add(kept) = c as u32;
                kept += 1;
            } else {
                let l2 = *cl.add(2) as usize;
                if *lit_val.add(l2) <= 1 {
                    *cl.add(1) = l2 as u32;
                    *cl.add(2) = falsified as u32;
                    let nl_len = *watch_len.add(l2) as usize;
                    *watch_buf.add(l2 * SAT_CLAUSES + nl_len) = c as u32;
                    *watch_len.add(l2) = (nl_len + 1) as u32;
                } else if v0 == 0 {
                    *wl.add(kept) = c as u32;
                    kept += 1;
                    *lit_val.add(l0) = 1;
                    *lit_val.add(l0 ^ 1) = 2;
                    *trail.add(*assigned) = l0 as u32;
                    *assigned += 1;
                } else {
                    while i < cnt {
                        *wl.add(kept) = *wl.add(i);
                        kept += 1;
                        i += 1;
                    }
                    *watch_len.add(falsified) = kept as u32;
                    return false;
                }
            }
            i += 1;
        }
        *watch_len.add(falsified) = kept as u32;
    }
    true
}

fn bench_sat_dpll_optimized(all_clauses: &[u32], w: &mut SatWork) -> u64 {
    let mut lit_val = [0u32; SAT_LITS];
    let mut trail = [0u32; SAT_VARS];
    let mut dec_var = [0u32; SAT_VARS];
    let mut dec_branch = [0u32; SAT_VARS];
    let mut dec_mark = [0usize; SAT_VARS];

    let mut sat_count = 0u64;
    let mut decisions = 0u64;
    let mut sat_hash = 0u64;

    unsafe {
        let clauses = w.work_clauses.as_mut_ptr();
        let watch_buf = w.watch_buf.as_mut_ptr();
        let watch_len = w.watch_len.as_mut_ptr();
        let lv = lit_val.as_mut_ptr();
        let tr = trail.as_mut_ptr();

        for inst in 0..SAT_INSTANCES {
            let src = all_clauses.as_ptr().add(inst * SAT_CLAUSES * 3);
            std::ptr::copy_nonoverlapping(src, clauses, SAT_CLAUSES * 3);
            std::ptr::write_bytes(watch_len, 0, SAT_LITS);
            for c in 0..SAT_CLAUSES {
                let l0 = *clauses.add(c * 3) as usize;
                let l1 = *clauses.add(c * 3 + 1) as usize;
                let n0 = *watch_len.add(l0) as usize;
                *watch_buf.add(l0 * SAT_CLAUSES + n0) = c as u32;
                *watch_len.add(l0) = (n0 + 1) as u32;
                let n1 = *watch_len.add(l1) as usize;
                *watch_buf.add(l1 * SAT_CLAUSES + n1) = c as u32;
                *watch_len.add(l1) = (n1 + 1) as u32;
            }
            std::ptr::write_bytes(lv, 0, SAT_LITS);
            let mut assigned = 0usize;
            let mut propagated = 0usize;
            let mut depth = 0usize;
            let mut is_sat = false;

            loop {
                if sat_opt_propagate(clauses, watch_buf, watch_len, lv, tr, &mut assigned, &mut propagated) {
                    let mut v = if depth == 0 { 0 } else { (dec_var[depth - 1] as usize) + 1 };
                    while v < SAT_VARS && *lv.add(v << 1) != 0 {
                        v += 1;
                    }
                    if v == SAT_VARS {
                        is_sat = true;
                        break;
                    }
                    decisions += 1;
                    dec_var[depth] = v as u32;
                    dec_branch[depth] = 0;
                    dec_mark[depth] = assigned;
                    depth += 1;
                    let lit = v << 1;
                    *lv.add(lit) = 1;
                    *lv.add(lit ^ 1) = 2;
                    *tr.add(assigned) = lit as u32;
                    assigned += 1;
                } else {
                    let mut ok = false;
                    while depth > 0 {
                        depth -= 1;
                        let mark = dec_mark[depth];
                        while assigned > mark {
                            assigned -= 1;
                            let u = *tr.add(assigned) as usize;
                            *lv.add(u) = 0;
                            *lv.add(u ^ 1) = 0;
                        }
                        propagated = mark;
                        if dec_branch[depth] == 0 {
                            let v = dec_var[depth] as usize;
                            dec_branch[depth] = 1;
                            depth += 1;
                            let lit = (v << 1) | 1;
                            *lv.add(lit) = 1;
                            *lv.add(lit ^ 1) = 2;
                            *tr.add(assigned) = lit as u32;
                            assigned += 1;
                            ok = true;
                            break;
                        }
                    }
                    if !ok {
                        break;
                    }
                }
            }

            if is_sat {
                sat_count += 1;
                sat_hash = sat_hash.wrapping_mul(31).wrapping_add((inst + 1) as u64);
            }
        }
    }
    (sat_count << 48) ^ decisions.wrapping_mul(2654435761) ^ sat_hash
}

fn main() {
    let ac_data = ac_make();
    let mut ac_work = AcWork {
        next: vec![0u32; AC_MAX_NODES * AC_LETTERS],
        fail: vec![0u32; AC_MAX_NODES],
        queue: vec![0u32; AC_MAX_NODES],
        ending: vec![0u32; AC_PATTERNS],
        outputs: vec![0u32; AC_MAX_NODES],
        visits: vec![0u32; AC_MAX_NODES],
    };

    let sa_text = sa_make();
    let mut sa_work = SaWork {
        sa: vec![0u32; SA_N],
        order: vec![0u32; SA_N],
        rank_a: vec![0u32; SA_N * 2],
        rank_b: vec![0u32; SA_N * 2],
        count: vec![0u32; SA_N + 1],
    };

    let rx_lines = regex_make();
    let mut rx_work = RxWork {
        char_mask: [0u32; 256],
        trans_lo: [0u32; 256],
        trans_hi: [0u32; 256],
    };

    let sat_clauses = sat_make();
    let mut sat_work = SatWork {
        work_clauses: vec![0u32; SAT_CLAUSES * 3],
        watch_buf: vec![0u32; SAT_LITS * SAT_CLAUSES],
        watch_len: vec![0u32; SAT_LITS],
    };

    bench_run("aho_corasick", "idiomatic", || bench_aho_corasick_idiomatic(&ac_data), 15_000_000, 15);
    bench_run("aho_corasick", "optimized", || bench_aho_corasick_optimized(&ac_data, &mut ac_work), 15_000_000, 15);
    bench_run("suffix_array", "idiomatic", || bench_suffix_array_idiomatic(&sa_text), 15_000_000, 15);
    bench_run("suffix_array", "optimized", || bench_suffix_array_optimized(&sa_text, &mut sa_work), 15_000_000, 15);
    bench_run("regex_nfa", "idiomatic", || bench_regex_nfa_idiomatic(&rx_lines), 15_000_000, 15);
    bench_run("regex_nfa", "optimized", || bench_regex_nfa_optimized(&rx_lines, &mut rx_work), 15_000_000, 15);
    bench_run("sat_dpll", "idiomatic", || bench_sat_dpll_idiomatic(&sat_clauses), 15_000_000, 15);
    bench_run("sat_dpll", "optimized", || bench_sat_dpll_optimized(&sat_clauses, &mut sat_work), 15_000_000, 15);
}

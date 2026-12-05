import std;
import os;
import dictionary;
import bench_common;

let HM_N = 50000;
let STR_KEYS = 1024;
let STR_TOKS = 80000;
let BT_N = 30000;
let BS_WORDS = 4096;
let BS_BITS = 262144;
let LRU_CAP = 2048;
let LRU_OPS = 100000;
let FW_N = 65536;
let FW_OPS = 100000;

// ============================================================================
// 1. HashMap<U64, U64> (idiomatic stdlib dictionary vs pre-sized open-addressed)
// ============================================================================
fn bench_hashmap_u64_idiomatic(keys: const u64[:], q1: const u64[:]) -> u64 {
    var d: dictionary<u64, u64> = dictionary<u64, u64> {};
    for i in keys.len {
        let _ = insert(d, keys[i], (i as! u64) * 7 + 1);
    }
    var sum: u64 = 0;
    for k in q1 {
        let v = get(d, k);
        if v != null { sum += v; }
    }
    for i in (keys.len / 2) {
        let _ = remove(d, keys[i * 2]);
    }
    for k in keys {
        let v = get(d, k);
        if v != null { sum += v; }
    }
    return sum + (d.count as! u64) * 1000003;
}

checkfree fn bench_hashmap_u64_optimized(keys_in: const u64[:], q1: const u64[:], tkeys: u64[131072]&, tvals: u64[131072]&) -> u64 {
    for i in 131072 { tkeys[i] = 0; }
    var len: u64 = 0;
    let n = keys_in.len;
    for i in n {
        let k = keys_in[i];
        let v = (i as! u64) * 7 + 1;
        var slot = (((k * 11400714819323198485) >> 47) as! i64) & 131071;
        while tkeys[slot & 131071] != 0 && tkeys[slot & 131071] != k { slot = (slot + 1) & 131071; }
        let s = slot & 131071;
        if tkeys[s] == 0 { len += 1; }
        tkeys[s] = k; tvals[s] = v;
    }
    var sum: u64 = 0;
    for i in q1.len {
        let k = q1[i];
        var slot = (((k * 11400714819323198485) >> 47) as! i64) & 131071;
        while tkeys[slot & 131071] != 0 {
            let s = slot & 131071;
            if tkeys[s] == k { sum += tvals[s]; break; }
            slot = (s + 1) & 131071;
        }
    }
    let half = n / 2;
    for i in half {
        let k = keys_in[i * 2];
        var slot = (((k * 11400714819323198485) >> 47) as! i64) & 131071;
        while tkeys[slot & 131071] != 0 && tkeys[slot & 131071] != k { slot = (slot + 1) & 131071; }
        if tkeys[slot & 131071] == k {
            len -= 1;
            var hole = slot & 131071;
            var cur = (hole + 1) & 131071;
            while tkeys[cur & 131071] != 0 {
                let c = cur & 131071;
                let h = hole & 131071;
                let ck = tkeys[c];
                let home = (((ck * 11400714819323198485) >> 47) as! i64) & 131071;
                if ((c - home) & 131071) >= ((c - h) & 131071) {
                    tkeys[h] = ck; tvals[h] = tvals[c];
                    hole = c;
                }
                cur = (c + 1) & 131071;
            }
            tkeys[hole & 131071] = 0;
        }
    }
    for i in n {
        let k = keys_in[i];
        var slot = (((k * 11400714819323198485) >> 47) as! i64) & 131071;
        while tkeys[slot & 131071] != 0 {
            let s = slot & 131071;
            if tkeys[s] == k { sum += tvals[s]; break; }
            slot = (s + 1) & 131071;
        }
    }
    return sum + len * 1000003;
}

// ============================================================================
// 2. String HashMap (80k tokens from 1,024 8-byte keys)
// ============================================================================
fn bench_hashmap_str_idiomatic(pool: u8[:], seq: const u32[:]) -> u64 {
    var d: dictionary<u8[:], u64> = dictionary<u8[:], u64> {};
    for idx in seq {
        let off = (idx as i64) * 8;
        let k = pool[off..off + 8];
        d.update(k, 0) { it += 1; };
    }
    var chk: u64 = 0;
    for i in STR_KEYS {
        let k = pool[i * 8..i * 8 + 8];
        let v = get(d, k);
        if v != null { chk += v * ((i + 1) as! u64); }
    }
    return chk;
}

struct StrPair { key: u64 = 0, val: u64 = 0 }

checkfree inline fn load_u64_le8_fixed(pool: const u8[8192]&, idx: i64) -> u64 {
    let off = (idx & 1023) * 8;
    return pool[off] | ((pool[off + 1] as u64) << 8) | ((pool[off + 2] as u64) << 16) | ((pool[off + 3] as u64) << 24)
         | ((pool[off + 4] as u64) << 32) | ((pool[off + 5] as u64) << 40) | ((pool[off + 6] as u64) << 48) | ((pool[off + 7] as u64) << 56);
}

checkfree fn bench_hashmap_str_optimized(pool: const u8[8192]&, seq: const u32[:]) -> u64 {
    var tab: StrPair[2048] = [StrPair {}; 2048];
    for i in seq.len {
        let kw = load_u64_le8_fixed(pool, seq[i]);
        var slot = (((kw * 11400714819323198485) >> 53) as! i64) & 2047;
        while tab[slot & 2047].key != 0 && tab[slot & 2047].key != kw { slot = (slot + 1) & 2047; }
        let s = slot & 2047;
        if tab[s].key == 0 { tab[s].key = kw; tab[s].val = 1; }
        else { tab[s].val += 1; }
    }
    var chk: u64 = 0;
    for i in 1024 {
        let kw = load_u64_le8_fixed(pool, i);
        var slot = (((kw * 11400714819323198485) >> 53) as! i64) & 2047;
        while tab[slot & 2047].key != 0 && tab[slot & 2047].key != kw { slot = (slot + 1) & 2047; }
        let s = slot & 2047;
        if tab[s].key == kw { chk += tab[s].val * ((i + 1) as! u64); }
    }
    return chk;
}

// ============================================================================
// 3. B-Tree Ordered Map (Order 16)
// ============================================================================
let BT_T = 8;
let BT_MAX_K = 15;

struct BtNode {
    keys: u64[15] = [0; 15],
    vals: u64[15] = [0; 15],
    child: i32[16] = [0; 16],
    n: i64 = 0,
    leaf: bool = true,
}

struct BTree {
    root: i64 = 0,
    pool: BtNode[>..] = [],
}

fn bt_new_node(t: BTree&, leaf: bool) -> i64 {
    let id = t.pool.len;
    t.pool.push(BtNode { leaf: leaf });
    return id;
}

fn bt_split_child(t: BTree&, x: i64, i: i64) {
    let y = t.pool[x].child[i] as i64;
    let z = bt_new_node(t, t.pool[y].leaf);
    t.pool[z].n = BT_T - 1;
    for j in (BT_T - 1) {
        t.pool[z].keys[j] = t.pool[y].keys[j + BT_T];
        t.pool[z].vals[j] = t.pool[y].vals[j + BT_T];
    }
    if !t.pool[y].leaf {
        for j in BT_T { t.pool[z].child[j] = t.pool[y].child[j + BT_T]; }
    }
    t.pool[y].n = BT_T - 1;
    var j = t.pool[x].n;
    while j >= i + 1 { t.pool[x].child[j + 1] = t.pool[x].child[j]; j -= 1; }
    t.pool[x].child[i + 1] = z as! i32;
    j = t.pool[x].n - 1;
    while j >= i {
        t.pool[x].keys[j + 1] = t.pool[x].keys[j];
        t.pool[x].vals[j + 1] = t.pool[x].vals[j];
        j -= 1;
    }
    t.pool[x].keys[i] = t.pool[y].keys[BT_T - 1];
    t.pool[x].vals[i] = t.pool[y].vals[BT_T - 1];
    t.pool[x].n += 1;
}

fn bt_insert(t: BTree&, k: u64, v: u64) {
    if t.pool[t.root].n == BT_MAX_K {
        let s = bt_new_node(t, false);
        t.pool[s].child[0] = t.root as! i32;
        t.root = s;
        bt_split_child(t, s, 0);
    }
    var x = t.root;
    loop {
        var i = t.pool[x].n - 1;
        if t.pool[x].leaf {
            while i >= 0 && k < t.pool[x].keys[i] { i -= 1; }
            if i >= 0 && t.pool[x].keys[i] == k { t.pool[x].vals[i] = v; return; }
            let pos = i + 1;
            var j = t.pool[x].n - 1;
            while j >= pos {
                t.pool[x].keys[j + 1] = t.pool[x].keys[j];
                t.pool[x].vals[j + 1] = t.pool[x].vals[j];
                j -= 1;
            }
            t.pool[x].keys[pos] = k; t.pool[x].vals[pos] = v; t.pool[x].n += 1;
            return;
        } else {
            while i >= 0 && k < t.pool[x].keys[i] { i -= 1; }
            if i >= 0 && t.pool[x].keys[i] == k { t.pool[x].vals[i] = v; return; }
            var cidx = i + 1;
            if t.pool[t.pool[x].child[cidx] as i64].n == BT_MAX_K {
                bt_split_child(t, x, cidx);
                if k == t.pool[x].keys[cidx] { t.pool[x].vals[cidx] = v; return; }
                if k > t.pool[x].keys[cidx] { cidx += 1; }
            }
            x = t.pool[x].child[cidx] as i64;
        }
    }
}

fn bt_get(t: const BTree&, k: u64) -> u64 {
    var x = t.root;
    loop {
        var lo = 0; var hi = t.pool[x].n;
        while lo < hi {
            let m = (lo + hi) >> 1;
            if t.pool[x].keys[m] < k { lo = m + 1; } else { hi = m; }
        }
        if lo < t.pool[x].n && t.pool[x].keys[lo] == k { return t.pool[x].vals[lo]; }
        if t.pool[x].leaf { return 0; }
        x = t.pool[x].child[lo] as i64;
    }
}

fn bt_merge(t: BTree&, x: i64, idx: i64) {
    let c = t.pool[x].child[idx] as i64;
    let s = t.pool[x].child[idx + 1] as i64;
    t.pool[c].keys[BT_T - 1] = t.pool[x].keys[idx];
    t.pool[c].vals[BT_T - 1] = t.pool[x].vals[idx];
    for i in t.pool[s].n {
        t.pool[c].keys[i + BT_T] = t.pool[s].keys[i];
        t.pool[c].vals[i + BT_T] = t.pool[s].vals[i];
    }
    if !t.pool[c].leaf {
        for i in (t.pool[s].n + 1) { t.pool[c].child[i + BT_T] = t.pool[s].child[i]; }
    }
    for i in (idx + 1)..t.pool[x].n {
        t.pool[x].keys[i - 1] = t.pool[x].keys[i];
        t.pool[x].vals[i - 1] = t.pool[x].vals[i];
    }
    for i in (idx + 2)..(t.pool[x].n + 1) { t.pool[x].child[i - 1] = t.pool[x].child[i]; }
    t.pool[c].n += t.pool[s].n + 1;
    t.pool[x].n -= 1;
}

fn bt_fill(t: BTree&, x: i64, idx: i64) {
    if idx != 0 && t.pool[t.pool[x].child[idx - 1] as i64].n >= BT_T {
        let c = t.pool[x].child[idx] as i64; let s = t.pool[x].child[idx - 1] as i64;
        var i = t.pool[c].n - 1;
        while i >= 0 { t.pool[c].keys[i + 1] = t.pool[c].keys[i]; t.pool[c].vals[i + 1] = t.pool[c].vals[i]; i -= 1; }
        if !t.pool[c].leaf {
            i = t.pool[c].n;
            while i >= 0 { t.pool[c].child[i + 1] = t.pool[c].child[i]; i -= 1; }
            t.pool[c].child[0] = t.pool[s].child[t.pool[s].n];
        }
        t.pool[c].keys[0] = t.pool[x].keys[idx - 1]; t.pool[c].vals[0] = t.pool[x].vals[idx - 1];
        t.pool[x].keys[idx - 1] = t.pool[s].keys[t.pool[s].n - 1];
        t.pool[x].vals[idx - 1] = t.pool[s].vals[t.pool[s].n - 1];
        t.pool[c].n += 1; t.pool[s].n -= 1;
    } else if idx != t.pool[x].n && t.pool[t.pool[x].child[idx + 1] as i64].n >= BT_T {
        let c = t.pool[x].child[idx] as i64; let s = t.pool[x].child[idx + 1] as i64;
        t.pool[c].keys[t.pool[c].n] = t.pool[x].keys[idx];
        t.pool[c].vals[t.pool[c].n] = t.pool[x].vals[idx];
        if !t.pool[c].leaf { t.pool[c].child[t.pool[c].n + 1] = t.pool[s].child[0]; }
        t.pool[x].keys[idx] = t.pool[s].keys[0]; t.pool[x].vals[idx] = t.pool[s].vals[0];
        for i in 1..t.pool[s].n {
            t.pool[s].keys[i - 1] = t.pool[s].keys[i]; t.pool[s].vals[i - 1] = t.pool[s].vals[i];
        }
        if !t.pool[s].leaf {
            for i in 1..(t.pool[s].n + 1) { t.pool[s].child[i - 1] = t.pool[s].child[i]; }
        }
        t.pool[c].n += 1; t.pool[s].n -= 1;
    } else {
        if idx != t.pool[x].n { bt_merge(t, x, idx); }
        else { bt_merge(t, x, idx - 1); }
    }
}

recursive fn bt_delete(t: BTree&, x: i64, k: u64) {
    var idx = 0;
    while idx < t.pool[x].n && t.pool[x].keys[idx] < k { idx += 1; }
    if idx < t.pool[x].n && t.pool[x].keys[idx] == k {
        if t.pool[x].leaf {
            for i in (idx + 1)..t.pool[x].n {
                t.pool[x].keys[i - 1] = t.pool[x].keys[i];
                t.pool[x].vals[i - 1] = t.pool[x].vals[i];
            }
            t.pool[x].n -= 1;
        } else {
            let lc = t.pool[x].child[idx] as i64; let rc = t.pool[x].child[idx + 1] as i64;
            if t.pool[lc].n >= BT_T {
                var cur = lc;
                while !t.pool[cur].leaf { cur = t.pool[cur].child[t.pool[cur].n] as i64; }
                let pk = t.pool[cur].keys[t.pool[cur].n - 1];
                let pv = t.pool[cur].vals[t.pool[cur].n - 1];
                t.pool[x].keys[idx] = pk; t.pool[x].vals[idx] = pv;
                bt_delete(t, lc, pk);
            } else if t.pool[rc].n >= BT_T {
                var cur = rc;
                while !t.pool[cur].leaf { cur = t.pool[cur].child[0] as i64; }
                let sk = t.pool[cur].keys[0]; let sv = t.pool[cur].vals[0];
                t.pool[x].keys[idx] = sk; t.pool[x].vals[idx] = sv;
                bt_delete(t, rc, sk);
            } else {
                bt_merge(t, x, idx);
                bt_delete(t, lc, k);
            }
        }
    } else {
        if t.pool[x].leaf { return; }
        let flag = idx == t.pool[x].n;
        if t.pool[t.pool[x].child[idx] as i64].n < BT_T { bt_fill(t, x, idx); }
        if flag && idx > t.pool[x].n { bt_delete(t, t.pool[x].child[idx - 1] as i64, k); }
        else { bt_delete(t, t.pool[x].child[idx] as i64, k); }
    }
}

fn bt_pop_min(t: BTree&) -> u64 {
    var cur = t.root;
    while !t.pool[cur].leaf { cur = t.pool[cur].child[0] as i64; }
    let k = t.pool[cur].keys[0];
    bt_delete(t, t.root, k);
    if t.pool[t.root].n == 0 && !t.pool[t.root].leaf { t.root = t.pool[t.root].child[0] as i64; }
    return k;
}

fn bt_pop_max(t: BTree&) -> u64 {
    var cur = t.root;
    while !t.pool[cur].leaf { cur = t.pool[cur].child[t.pool[cur].n] as i64; }
    let k = t.pool[cur].keys[t.pool[cur].n - 1];
    bt_delete(t, t.root, k);
    if t.pool[t.root].n == 0 && !t.pool[t.root].leaf { t.root = t.pool[t.root].child[0] as i64; }
    return k;
}

fn bench_btree_stdlib(keys: const u64[:]) -> u64 {
    var t = BTree {};
    t.root = bt_new_node(t, true);
    let n = keys.len;
    for i in n { bt_insert(t, keys[i], (i as! u64) * 3 + 1); }
    var lsum: u64 = 0;
    for i in n { lsum += bt_get(t, keys[(i * 17) % n]); }
    var pmin: u64 = 0; var pmax: u64 = 0;
    for i in 2000 {
        pmin ^= bt_pop_min(t);
        pmax ^= bt_pop_max(t);
    }
    return lsum ^ (pmin * 31) ^ (pmax * 131);
}

// ============================================================================
// 4. BitSet Ops (262,144 bits)
// ============================================================================
fn bench_bitset_idiomatic(a: const u64[4096]&, b: const u64[4096]&) -> u64 {
    var c: u64[4096] = [0; 4096];
    var pop_sum: u64 = 0; var idx_sum: u64 = 0;
    for r in 40 {
        let rmask: u64 = ((r + 1) as! u64) * 11400714819323198485;
        for w in 4096 { c[w] = a[w] | b[w]; }
        for w in 4096 { c[w] ^= a[w]; }
        for w in 4096 { c[w] &= b[w] & rmask; }
        for w in 4096 {
            let x = c[w];
            if x != 0 {
                for bit in 64 {
                    if ((x >> (bit as! u64)) & 1) != 0 {
                        pop_sum += 1;
                        idx_sum += (w * 64 + bit) as! u64;
                    }
                }
            }
        }
    }
    return pop_sum * 1000003 + idx_sum;
}

checkfree simd fn bitset_round_opt(a: const u64[4096]&, b: const u64[4096]&, c: u64[4096]&, rmask: u64) -> u64 {
    var acc: u64 = 0;
    for g in 1024 {
        let w = g * 4;
        var x0 = (~a[w]) & (b[w] & rmask);
        var x1 = (~a[w + 1]) & (b[w + 1] & rmask);
        var x2 = (~a[w + 2]) & (b[w + 2] & rmask);
        var x3 = (~a[w + 3]) & (b[w + 3] & rmask);
        c[w] = x0; c[w + 1] = x1; c[w + 2] = x2; c[w + 3] = x3;
        if (x0 | x1 | x2 | x3) != 0 {
            let base0 = 1000003 + ((w * 64) as! u64);
            while x0 != 0 { acc += base0 + (ctz(x0) as! u64); x0 &= x0 - 1; }
            while x1 != 0 { acc += base0 + 64 + (ctz(x1) as! u64); x1 &= x1 - 1; }
            while x2 != 0 { acc += base0 + 128 + (ctz(x2) as! u64); x2 &= x2 - 1; }
            while x3 != 0 { acc += base0 + 192 + (ctz(x3) as! u64); x3 &= x3 - 1; }
        }
    }
    return acc;
}

fn bench_bitset_optimized(a: const u64[4096]&, b: const u64[4096]&) -> u64 {
    var c: u64[4096] = [0; 4096];
    var total: u64 = 0;
    for r in 40 {
        let rmask: u64 = ((r + 1) as! u64) * 11400714819323198485;
        total += bitset_round_opt(a, b, c, rmask);
    }
    return total;
}

// ============================================================================
// 5. LRU Cache (Capacity 2,048, 100k ops)
// ============================================================================
fn bench_lru_stdlib(ops: const u64[:]) -> u64 {
    var d: dictionary<u64, i32> = dictionary<u64, i32> {};
    var nkey: u64[2048] = [0; 2048];
    var nval: u64[2048] = [0; 2048];
    var prev: i32[2048] = [-1; 2048];
    var next: i32[2048] = [-1; 2048];
    var head = -1; var tail = -1; var used = 0;
    var hit_sum: u64 = 0; var hits: u64 = 0; var misses: u64 = 0;

    for k in ops {
        let got = get(d, k);
        if got != null {
            let idx = got as i64;
            hits += 1;
            hit_sum += nval[idx];
            if idx != head {
                let p = prev[idx] as i64;
                let nx = next[idx] as i64;
                if p >= 0 { next[p] = nx as! i32; }
                if nx >= 0 { prev[nx] = p as! i32; } else { tail = p; }
                prev[idx] = -1; next[idx] = head as! i32;
                if head >= 0 { prev[head] = idx as! i32; }
                head = idx;
            }
        } else {
            misses += 1;
            var slot = 0;
            if used < LRU_CAP {
                slot = used; used += 1;
            } else {
                slot = tail;
                let _ = remove(d, nkey[slot]);
                tail = prev[slot] as i64;
                if tail >= 0 { next[tail] = -1; }
            }
            nkey[slot] = k;
            nval[slot] = k * 13 + 7;
            let _ = insert(d, k, slot as! i32);
            prev[slot] = -1; next[slot] = head as! i32;
            if head >= 0 { prev[head] = slot as! i32; } else { tail = slot; }
            head = slot;
        }
    }
    return hit_sum ^ (hits * 1000003) ^ (misses * 131);
}

// ============================================================================
// 6. Fenwick Tree (N = 65,536, 100k updates + 100k prefix sums)
// ============================================================================
fn bench_fenwick_stdlib(idxs: const u32[:], vals: const i64[:], qs: const u32[:]) -> u64 {
    var bit: i64[65537] = [0; 65537];
    var total = 0;
    for i in idxs.len {
        var idx = (idxs[i] as i64) + 1;
        let delta = vals[i];
        while idx <= FW_N { bit[idx] += delta; idx += idx & (-idx); }
        var q = qs[i] as i64;
        var s = 0;
        while q > 0 { s += bit[q]; q -= q & (-q); }
        total += s;
    }
    return total as! u64;
}

fn dispatch_case(id: i64,
                 hm_keys: const u64[:], hm_q1: const u64[:], tkeys: u64[131072]&, tvals: u64[131072]&,
                 str_pool: u8[:], str_pool_fixed: const u8[8192]&, str_seq: const u32[:], bt_keys: const u64[:],
                 bs_a: const u64[4096]&, bs_b: const u64[4096]&,
                 lru_ops: const u64[:], fw_idx: const u32[:], fw_val: const i64[:], fw_q: const u32[:]) -> u64 {
    if id == 0 { return bench_hashmap_u64_idiomatic(hm_keys, hm_q1); }
    else if id == 1 { return bench_hashmap_u64_optimized(hm_keys, hm_q1, tkeys, tvals); }
    else if id == 2 { return bench_hashmap_str_idiomatic(str_pool, str_seq); }
    else if id == 3 { return bench_hashmap_str_optimized(str_pool_fixed, str_seq); }
    else if id == 4 { return bench_btree_stdlib(bt_keys); }
    else if id == 5 { return bench_bitset_idiomatic(bs_a, bs_b); }
    else if id == 6 { return bench_bitset_optimized(bs_a, bs_b); }
    else if id == 7 { return bench_lru_stdlib(lru_ops); }
    else { return bench_fenwick_stdlib(fw_idx, fw_val, fw_q); }
}

fn run_case(name: const u8[:], variant: const u8[:], id: i64,
            hm_keys: const u64[:], hm_q1: const u64[:], tkeys: u64[131072]&, tvals: u64[131072]&,
            str_pool: u8[:], str_pool_fixed: const u8[8192]&, str_seq: const u32[:], bt_keys: const u64[:],
            bs_a: const u64[4096]&, bs_b: const u64[4096]&,
            lru_ops: const u64[:], fw_idx: const u32[:], fw_val: const i64[:], fw_q: const u32[:]) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;
    let t0 = clock_ns();
    var chk = bench_black_box(dispatch_case(id, hm_keys, hm_q1, tkeys, tvals, str_pool, str_pool_fixed, str_seq, bt_keys, bs_a, bs_b, lru_ops, fw_idx, fw_val, fw_q));
    var dt = clock_ns() - t0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }
    for w in 2 {
        chk = bench_black_box(dispatch_case(id, hm_keys, hm_q1, tkeys, tvals, str_pool, str_pool_fixed, str_seq, bt_keys, bs_a, bs_b, lru_ops, fw_idx, fw_val, fw_q));
    }

    var samples: u64[>..] = [];
    for s in num_samples {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            acc = bench_black_box(dispatch_case(id, hm_keys, hm_q1, tkeys, tvals, str_pool, str_pool_fixed, str_seq, bt_keys, bs_a, bs_b, lru_ops, fw_idx, fw_val, fw_q));
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report(name, variant, chk, batch, samples);
}

fn main() {
    var st: u64 = 1311768467463790320;
    var hm_keys: u64[>..] = []; hm_keys.resize(HM_N, 0);
    for i in HM_N { hm_keys[i] = splitmix64_next(st) | 1; }
    var qst: u64 = 9876543210123456789;
    var hm_q1: u64[>..] = []; hm_q1.resize(HM_N * 2, 0);
    let hm_n_u64: u64 = 50000;
    for i in (HM_N * 2) {
        let r = splitmix64_next(qst);
        hm_q1[i] = if (i & 1) == 0 { hm_keys[(r % hm_n_u64) as! i64] } else { r | 1 };
    }
    var tkeys: u64[131072] = [0; 131072];
    var tvals: u64[131072] = [0; 131072];

    var str_pool: u8[>..] = [];
    for i in STR_KEYS {
        format(str_pool, "key_");
        if i < 1000 { str_pool.push('0'); }
        if i < 100 { str_pool.push('0'); }
        if i < 10 { str_pool.push('0'); }
        format(str_pool, i);
    }
    var str_pool_fixed: u8[8192] = [0; 8192];
    for i in 8192 { str_pool_fixed[i] = str_pool[i]; }
    var sst: u64 = 777777777777777777;
    var str_seq: u32[>..] = []; str_seq.resize(STR_TOKS, 0);
    for i in STR_TOKS {
        let r = splitmix64_next(sst);
        str_seq[i] = ((r & 1023) & ((r >> 10) & 1023)) as! u32;
    }

    var bst: u64 = 314159265358979323;
    var bt_keys: u64[>..] = []; bt_keys.resize(BT_N, 0);
    for i in BT_N { bt_keys[i] = splitmix64_next(bst); }

    var bs_a: u64[4096] = [0; 4096];
    var bs_b: u64[4096] = [0; 4096];
    var bss: u64 = 555555555555555555;
    let bs_bits_u64: u64 = 262144;
    for i in 4000 {
        let ba = (splitmix64_next(bss) % bs_bits_u64) as! i64;
        let bb = (splitmix64_next(bss) % bs_bits_u64) as! i64;
        bs_a[ba >> 6] |= (1 as u64) << ((ba & 63) as! u64);
        bs_b[bb >> 6] |= (1 as u64) << ((bb & 63) as! u64);
    }

    var lst: u64 = 111222333444555666;
    var lru_ops: u64[>..] = []; lru_ops.resize(LRU_OPS, 0);
    for i in LRU_OPS {
        let r = splitmix64_next(lst);
        lru_ops[i] = if (r % 10) < 8 { ((r >> 8) % 512) + 1 } else { ((r >> 8) % 8192) + 1 };
    }

    var fst: u64 = 999888777666555444;
    var fw_idx: u32[>..] = []; fw_idx.resize(FW_OPS, 0);
    var fw_val: i64[>..] = []; fw_val.resize(FW_OPS, 0);
    var fw_q: u32[>..] = []; fw_q.resize(FW_OPS, 0);
    for i in FW_OPS {
        let r = splitmix64_next(fst);
        fw_idx[i] = (r & 65535) as! u32;
        fw_val[i] = (((r >> 16) % 100) + 1) as! i64;
        fw_q[i] = (((r >> 32) & 65535) + 1) as! u32;
    }

    run_case("hashmap_u64", "idiomatic", 0, hm_keys, hm_q1, tkeys, tvals, str_pool, str_pool_fixed, str_seq, bt_keys, bs_a, bs_b, lru_ops, fw_idx, fw_val, fw_q);
    run_case("hashmap_u64", "optimized", 1, hm_keys, hm_q1, tkeys, tvals, str_pool, str_pool_fixed, str_seq, bt_keys, bs_a, bs_b, lru_ops, fw_idx, fw_val, fw_q);
    run_case("hashmap_str", "idiomatic", 2, hm_keys, hm_q1, tkeys, tvals, str_pool, str_pool_fixed, str_seq, bt_keys, bs_a, bs_b, lru_ops, fw_idx, fw_val, fw_q);
    run_case("hashmap_str", "optimized", 3, hm_keys, hm_q1, tkeys, tvals, str_pool, str_pool_fixed, str_seq, bt_keys, bs_a, bs_b, lru_ops, fw_idx, fw_val, fw_q);
    run_case("btree_ordered", "stdlib", 4, hm_keys, hm_q1, tkeys, tvals, str_pool, str_pool_fixed, str_seq, bt_keys, bs_a, bs_b, lru_ops, fw_idx, fw_val, fw_q);
    run_case("bitset_ops", "idiomatic", 5, hm_keys, hm_q1, tkeys, tvals, str_pool, str_pool_fixed, str_seq, bt_keys, bs_a, bs_b, lru_ops, fw_idx, fw_val, fw_q);
    run_case("bitset_ops", "optimized", 6, hm_keys, hm_q1, tkeys, tvals, str_pool, str_pool_fixed, str_seq, bt_keys, bs_a, bs_b, lru_ops, fw_idx, fw_val, fw_q);
    run_case("lru_cache", "stdlib", 7, hm_keys, hm_q1, tkeys, tvals, str_pool, str_pool_fixed, str_seq, bt_keys, bs_a, bs_b, lru_ops, fw_idx, fw_val, fw_q);
    run_case("fenwick_tree", "stdlib", 8, hm_keys, hm_q1, tkeys, tvals, str_pool, str_pool_fixed, str_seq, bt_keys, bs_a, bs_b, lru_ops, fw_idx, fw_val, fw_q);
}

#[path = "bench_common.rs"]
mod bench_common;
use bench_common::{bench_run, splitmix64_next};
use std::collections::{BTreeMap, HashMap};
use std::hash::{BuildHasher, Hasher};
use std::hint::black_box;

const HM_N: usize = 50_000;
const STR_KEYS: usize = 1024;
const STR_TOKS: usize = 80_000;
const BT_N: usize = 30_000;
const BS_WORDS: usize = 4096;
const BS_BITS: usize = BS_WORDS * 64;
const LRU_CAP: usize = 2048;
const LRU_OPS: usize = 100_000;
const FW_N: usize = 65_536;
const FW_OPS: usize = 100_000;

// Fast non-cryptographic FxHasher so std::collections::HashMap benchmarks table mechanics, not SipHash.
#[derive(Default)]
struct FxHasher(u64);

impl Hasher for FxHasher {
    #[inline(always)]
    fn finish(&self) -> u64 {
        let mut h = self.0;
        h ^= h >> 32;
        h.wrapping_mul(0x9e3779b97f4a7c15)
    }
    #[inline(always)]
    fn write(&mut self, bytes: &[u8]) {
        let mut h = self.0;
        let mut chunks = bytes.chunks_exact(8);
        for c in &mut chunks {
            let w = u64::from_ne_bytes(c.try_into().unwrap());
            h = (h.rotate_left(5) ^ w).wrapping_mul(0x517cc1b727220a95);
        }
        for &b in chunks.remainder() {
            h = (h.rotate_left(5) ^ (b as u64)).wrapping_mul(0x517cc1b727220a95);
        }
        self.0 = h;
    }
    #[inline(always)]
    fn write_usize(&mut self, i: usize) { self.write_u64(i as u64); }
    #[inline(always)]
    fn write_u64(&mut self, i: u64) {
        self.0 = (self.0.rotate_left(5) ^ i).wrapping_mul(0x517cc1b727220a95);
    }
}

#[derive(Default, Clone)]
struct FxBuildHasher;

impl BuildHasher for FxBuildHasher {
    type Hasher = FxHasher;
    #[inline(always)]
    fn build_hasher(&self) -> FxHasher { FxHasher(0) }
}

// ============================================================================
// 1. HashMap<U64, U64>
// ============================================================================
fn bench_hashmap_u64_idiomatic(keys: &[u64], q1: &[u64]) -> u64 {
    let keys = black_box(keys);
    let q1 = black_box(q1);
    let mut map: HashMap<u64, u64, FxBuildHasher> = HashMap::with_hasher(FxBuildHasher);
    for (i, &k) in keys.iter().enumerate() {
        map.insert(k, (i as u64) * 7 + 1);
    }
    let mut sum = 0u64;
    for &k in q1 {
        if let Some(&v) = map.get(&k) { sum += v; }
    }
    for i in 0..(keys.len() / 2) {
        map.remove(&keys[i * 2]);
    }
    for &k in keys {
        if let Some(&v) = map.get(&k) { sum += v; }
    }
    sum + (map.len() as u64) * 1_000_003
}

fn bench_hashmap_u64_optimized(keys_in: &[u64], q1: &[u64], tkeys: &mut [u64], tvals: &mut [u64]) -> u64 {
    let keys_in = black_box(keys_in);
    let q1 = black_box(q1);
    const MASK: usize = 131_071;
    tkeys.fill(0);
    let mut len = 0u64;
    unsafe {
        for (i, &k) in keys_in.iter().enumerate() {
            let v = (i as u64) * 7 + 1;
            let mut slot = (k.wrapping_mul(11400714819323198485) >> 47) as usize;
            while *tkeys.get_unchecked(slot) != 0 && *tkeys.get_unchecked(slot) != k {
                slot = (slot + 1) & MASK;
            }
            if *tkeys.get_unchecked(slot) == 0 { len += 1; }
            *tkeys.get_unchecked_mut(slot) = k;
            *tvals.get_unchecked_mut(slot) = v;
        }
        let mut sum = 0u64;
        for &k in q1 {
            let mut slot = (k.wrapping_mul(11400714819323198485) >> 47) as usize;
            while *tkeys.get_unchecked(slot) != 0 {
                if *tkeys.get_unchecked(slot) == k { sum += *tvals.get_unchecked(slot); break; }
                slot = (slot + 1) & MASK;
            }
        }
        for i in 0..(keys_in.len() / 2) {
            let k = *keys_in.get_unchecked(i * 2);
            let mut slot = (k.wrapping_mul(11400714819323198485) >> 47) as usize;
            while *tkeys.get_unchecked(slot) != 0 && *tkeys.get_unchecked(slot) != k {
                slot = (slot + 1) & MASK;
            }
            if *tkeys.get_unchecked(slot) == k {
                len -= 1;
                let mut hole = slot;
                let mut cur = (hole + 1) & MASK;
                while *tkeys.get_unchecked(cur) != 0 {
                    let ck = *tkeys.get_unchecked(cur);
                    let home = (ck.wrapping_mul(11400714819323198485) >> 47) as usize;
                    if ((cur.wrapping_sub(home)) & MASK) >= ((cur.wrapping_sub(hole)) & MASK) {
                        *tkeys.get_unchecked_mut(hole) = ck;
                        *tvals.get_unchecked_mut(hole) = *tvals.get_unchecked(cur);
                        hole = cur;
                    }
                    cur = (cur + 1) & MASK;
                }
                *tkeys.get_unchecked_mut(hole) = 0;
            }
        }
        for &k in keys_in {
            let mut slot = (k.wrapping_mul(11400714819323198485) >> 47) as usize;
            while *tkeys.get_unchecked(slot) != 0 {
                if *tkeys.get_unchecked(slot) == k { sum += *tvals.get_unchecked(slot); break; }
                slot = (slot + 1) & MASK;
            }
        }
        sum + len * 1_000_003
    }
}

// ============================================================================
// 2. String HashMap (80k tokens from 1,024 8-byte keys)
// ============================================================================
fn bench_hashmap_str_idiomatic(pool: &[u8], seq: &[u32]) -> u64 {
    let pool = black_box(pool);
    let seq = black_box(seq);
    let mut map: HashMap<&[u8], u64, FxBuildHasher> = HashMap::with_hasher(FxBuildHasher);
    for &idx in seq {
        let off = idx as usize * 8;
        let k = &pool[off..off + 8];
        *map.entry(k).or_insert(0) += 1;
    }
    let mut chk = 0u64;
    for i in 0..STR_KEYS {
        let k = &pool[i * 8..i * 8 + 8];
        if let Some(&v) = map.get(k) { chk += v * (i as u64 + 1); }
    }
    chk
}

fn bench_hashmap_str_optimized(pool: &[u8], seq: &[u32]) -> u64 {
    let pool = black_box(pool);
    let seq = black_box(seq);
    const MASK: usize = 2047;
    let mut tab = [(0u64, 0u64); 2048];
    unsafe {
        let ptr = pool.as_ptr();
        for &idx in seq {
            let off = idx as usize * 8;
            let kw = (ptr.add(off) as *const u64).read_unaligned();
            let mut slot = (kw.wrapping_mul(11400714819323198485) >> 53) as usize;
            while tab.get_unchecked(slot).0 != 0 && tab.get_unchecked(slot).0 != kw {
                slot = (slot + 1) & MASK;
            }
            let e = tab.get_unchecked_mut(slot);
            if e.0 == 0 { e.0 = kw; e.1 = 1; }
            else { e.1 += 1; }
        }
        let mut chk = 0u64;
        for i in 0..STR_KEYS {
            let off = i * 8;
            let kw = (ptr.add(off) as *const u64).read_unaligned();
            let mut slot = (kw.wrapping_mul(11400714819323198485) >> 53) as usize;
            while tab.get_unchecked(slot).0 != 0 && tab.get_unchecked(slot).0 != kw {
                slot = (slot + 1) & MASK;
            }
            let e = tab.get_unchecked(slot);
            if e.0 == kw { chk += e.1 * (i as u64 + 1); }
        }
        chk
    }
}

// ============================================================================
// 3. BTreeMap<U64, U64> (stdlib)
// ============================================================================
fn bench_btree_stdlib(keys: &[u64]) -> u64 {
    let keys = black_box(keys);
    let n = keys.len();
    let mut tree: BTreeMap<u64, u64> = BTreeMap::new();
    for (i, &k) in keys.iter().enumerate() {
        tree.insert(k, (i as u64) * 3 + 1);
    }
    let mut lsum = 0u64;
    for i in 0..n {
        if let Some(&v) = tree.get(&keys[(i * 17) % n]) { lsum += v; }
    }
    let (mut pmin, mut pmax) = (0u64, 0u64);
    for _ in 0..2000 {
        if let Some((k, _)) = tree.pop_first() { pmin ^= k; }
        if let Some((k, _)) = tree.pop_last() { pmax ^= k; }
    }
    lsum ^ pmin.wrapping_mul(31) ^ pmax.wrapping_mul(131)
}

// ============================================================================
// 4. BitSet Ops (262,144 bits)
// ============================================================================
fn bench_bitset_idiomatic(a: &[u64; BS_WORDS], b: &[u64; BS_WORDS]) -> u64 {
    let rounds = black_box(40usize);
    let mut c = [0u64; BS_WORDS];
    let (mut pop_sum, mut idx_sum) = (0u64, 0u64);
    for r in 0..rounds {
        let rmask = ((r + 1) as u64).wrapping_mul(0x9e3779b97f4a7c15);
        for w in 0..BS_WORDS { c[w] = a[w] | b[w]; }
        for w in 0..BS_WORDS { c[w] ^= a[w]; }
        for w in 0..BS_WORDS { c[w] &= b[w] & rmask; }
        for w in 0..BS_WORDS {
            let x = c[w];
            if x != 0 {
                for bit in 0..64 {
                    if ((x >> bit) & 1) != 0 {
                        pop_sum += 1;
                        idx_sum += (w * 64 + bit) as u64;
                    }
                }
            }
        }
    }
    pop_sum * 1_000_003 + idx_sum
}

#[cfg(target_arch = "x86_64")]
fn bench_bitset_optimized(a: &[u64; BS_WORDS], b: &[u64; BS_WORDS]) -> u64 {
    use std::arch::x86_64::*;
    let rounds = black_box(40usize);
    let mut c = [0u64; BS_WORDS];
    let mut acc = 0u64;
    unsafe {
        for r in 0..rounds {
            let rmask = ((r + 1) as u64).wrapping_mul(0x9e3779b97f4a7c15);
            let vrmask = _mm256_set1_epi64x(rmask as i64);
            for w in (0..BS_WORDS).step_by(4) {
                let va = _mm256_loadu_si256(a.as_ptr().add(w) as *const __m256i);
                let vb = _mm256_loadu_si256(b.as_ptr().add(w) as *const __m256i);
                let vc = _mm256_andnot_si256(va, _mm256_and_si256(vb, vrmask));
                _mm256_storeu_si256(c.as_mut_ptr().add(w) as *mut __m256i, vc);
                let mut x0 = *c.get_unchecked(w);
                let mut x1 = *c.get_unchecked(w + 1);
                let mut x2 = *c.get_unchecked(w + 2);
                let mut x3 = *c.get_unchecked(w + 3);
                if (x0 | x1 | x2 | x3) != 0 {
                    let base0 = 1_000_003u64 + (w as u64) * 64;
                    while x0 != 0 { acc += base0 + x0.trailing_zeros() as u64; x0 &= x0 - 1; }
                    while x1 != 0 { acc += base0 + 64 + x1.trailing_zeros() as u64; x1 &= x1 - 1; }
                    while x2 != 0 { acc += base0 + 128 + x2.trailing_zeros() as u64; x2 &= x2 - 1; }
                    while x3 != 0 { acc += base0 + 192 + x3.trailing_zeros() as u64; x3 &= x3 - 1; }
                }
            }
        }
    }
    acc
}

#[cfg(target_arch = "aarch64")]
fn bench_bitset_optimized(a: &[u64; BS_WORDS], b: &[u64; BS_WORDS]) -> u64 {
    use std::arch::aarch64::*;
    let rounds = black_box(40usize);
    let mut c = [0u64; BS_WORDS];
    let mut acc = 0u64;
    unsafe {
        for r in 0..rounds {
            let rmask = ((r + 1) as u64).wrapping_mul(0x9e3779b97f4a7c15);
            let vrmask = vdupq_n_u64(rmask);
            for w in (0..BS_WORDS).step_by(4) {
                let va0 = vld1q_u64(a.as_ptr().add(w));
                let va1 = vld1q_u64(a.as_ptr().add(w + 2));
                let vb0 = vld1q_u64(b.as_ptr().add(w));
                let vb1 = vld1q_u64(b.as_ptr().add(w + 2));
                let vc0 = vbicq_u64(vandq_u64(vb0, vrmask), va0);
                let vc1 = vbicq_u64(vandq_u64(vb1, vrmask), va1);
                vst1q_u64(c.as_mut_ptr().add(w), vc0);
                vst1q_u64(c.as_mut_ptr().add(w + 2), vc1);
                let vor = vorrq_u64(vc0, vc1);
                if vmaxvq_u32(vreinterpretq_u32_u64(vor)) != 0 {
                    let mut x0 = vgetq_lane_u64::<0>(vc0);
                    let mut x1 = vgetq_lane_u64::<1>(vc0);
                    let mut x2 = vgetq_lane_u64::<0>(vc1);
                    let mut x3 = vgetq_lane_u64::<1>(vc1);
                    let base0 = 1_000_003u64 + (w as u64) * 64;
                    while x0 != 0 { acc += base0 + x0.trailing_zeros() as u64; x0 &= x0 - 1; }
                    while x1 != 0 { acc += base0 + 64 + x1.trailing_zeros() as u64; x1 &= x1 - 1; }
                    while x2 != 0 { acc += base0 + 128 + x2.trailing_zeros() as u64; x2 &= x2 - 1; }
                    while x3 != 0 { acc += base0 + 192 + x3.trailing_zeros() as u64; x3 &= x3 - 1; }
                }
            }
        }
    }
    acc
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_bitset_optimized(a: &[u64; BS_WORDS], b: &[u64; BS_WORDS]) -> u64 {
    bench_bitset_idiomatic(a, b)
}

// ============================================================================
// 5. LRU Cache (Capacity 2,048, 100k ops)
// ============================================================================
fn bench_lru_stdlib(ops: &[u64]) -> u64 {
    let ops = black_box(ops);
    let mut map: HashMap<u64, i32, FxBuildHasher> = HashMap::with_capacity_and_hasher(LRU_CAP, FxBuildHasher);
    let mut nkey = [0u64; LRU_CAP];
    let mut nval = [0u64; LRU_CAP];
    let mut prev = [-1i32; LRU_CAP];
    let mut next = [-1i32; LRU_CAP];
    let (mut head, mut tail, mut used) = (-1i32, -1i32, 0i32);
    let (mut hit_sum, mut hits, mut misses) = (0u64, 0u64, 0u64);

    for &k in ops {
        if let Some(&idx) = map.get(&k) {
            hits += 1;
            hit_sum += nval[idx as usize];
            if idx != head {
                let p = prev[idx as usize];
                let nx = next[idx as usize];
                if p >= 0 { next[p as usize] = nx; }
                if nx >= 0 { prev[nx as usize] = p; } else { tail = p; }
                prev[idx as usize] = -1;
                next[idx as usize] = head;
                if head >= 0 { prev[head as usize] = idx; }
                head = idx;
            }
        } else {
            misses += 1;
            let slot = if used < LRU_CAP as i32 {
                let s = used; used += 1; s
            } else {
                let s = tail;
                map.remove(&nkey[s as usize]);
                tail = prev[s as usize];
                if tail >= 0 { next[tail as usize] = -1; }
                s
            };
            let su = slot as usize;
            nkey[su] = k;
            nval[su] = k * 13 + 7;
            map.insert(k, slot);
            prev[su] = -1;
            next[su] = head;
            if head >= 0 { prev[head as usize] = slot; } else { tail = slot; }
            head = slot;
        }
    }
    hit_sum ^ hits.wrapping_mul(1_000_003) ^ misses.wrapping_mul(131)
}

// ============================================================================
// 6. Fenwick Tree (N = 65,536, 100k updates + 100k prefix sums)
// ============================================================================
fn bench_fenwick_stdlib(idxs: &[u32], vals: &[i64], qs: &[u32]) -> u64 {
    let idxs = black_box(idxs);
    let mut bit = [0i64; FW_N + 1];
    let mut total = 0i64;
    for i in 0..idxs.len() {
        let mut idx = idxs[i] as usize + 1;
        let delta = vals[i];
        while idx <= FW_N { bit[idx] += delta; idx += idx & idx.wrapping_neg(); }
        let mut q = qs[i] as usize;
        let mut s = 0i64;
        while q > 0 { s += bit[q]; q -= q & q.wrapping_neg(); }
        total += s;
    }
    total as u64
}

fn main() {
    let mut st = 1311768467463790320u64;
    let hm_keys: Vec<u64> = (0..HM_N).map(|_| splitmix64_next(&mut st) | 1).collect();
    let mut qst = 9876543210123456789u64;
    let hm_q1: Vec<u64> = (0..HM_N * 2).map(|i| {
        let r = splitmix64_next(&mut qst);
        if (i & 1) == 0 { hm_keys[(r as usize) % HM_N] } else { r | 1 }
    }).collect();
    let mut tkeys = vec![0u64; 131_072];
    let mut tvals = vec![0u64; 131_072];

    let mut str_pool = Vec::with_capacity(STR_KEYS * 8);
    for i in 0..STR_KEYS { str_pool.extend_from_slice(format!("key_{:04}", i).as_bytes()); }
    let mut sst = 777777777777777777u64;
    let str_seq: Vec<u32> = (0..STR_TOKS).map(|_| {
        let r = splitmix64_next(&mut sst);
        ((r & 1023) & ((r >> 10) & 1023)) as u32
    }).collect();

    let mut bst = 314159265358979323u64;
    let bt_keys: Vec<u64> = (0..BT_N).map(|_| splitmix64_next(&mut bst)).collect();

    let mut bs_a = [0u64; BS_WORDS];
    let mut bs_b = [0u64; BS_WORDS];
    let mut bss = 555555555555555555u64;
    for _ in 0..4000 {
        let ba = (splitmix64_next(&mut bss) % BS_BITS as u64) as usize;
        let bb = (splitmix64_next(&mut bss) % BS_BITS as u64) as usize;
        bs_a[ba >> 6] |= 1u64 << (ba & 63);
        bs_b[bb >> 6] |= 1u64 << (bb & 63);
    }

    let mut lst = 111222333444555666u64;
    let lru_ops: Vec<u64> = (0..LRU_OPS).map(|_| {
        let r = splitmix64_next(&mut lst);
        if (r % 10) < 8 { ((r >> 8) % 512) + 1 } else { ((r >> 8) % 8192) + 1 }
    }).collect();

    let mut fst = 999888777666555444u64;
    let mut fw_idx = Vec::with_capacity(FW_OPS);
    let mut fw_val = Vec::with_capacity(FW_OPS);
    let mut fw_q = Vec::with_capacity(FW_OPS);
    for _ in 0..FW_OPS {
        let r = splitmix64_next(&mut fst);
        fw_idx.push((r & (FW_N as u64 - 1)) as u32);
        fw_val.push((((r >> 16) % 100) + 1) as i64);
        fw_q.push((((r >> 32) & (FW_N as u64 - 1)) + 1) as u32);
    }

    bench_run("hashmap_u64", "idiomatic", || bench_hashmap_u64_idiomatic(&hm_keys, &hm_q1), 15_000_000, 15);
    bench_run("hashmap_u64", "optimized", || bench_hashmap_u64_optimized(&hm_keys, &hm_q1, &mut tkeys, &mut tvals), 15_000_000, 15);
    bench_run("hashmap_str", "idiomatic", || bench_hashmap_str_idiomatic(&str_pool, &str_seq), 15_000_000, 15);
    bench_run("hashmap_str", "optimized", || bench_hashmap_str_optimized(&str_pool, &str_seq), 15_000_000, 15);
    bench_run("btree_ordered", "stdlib", || bench_btree_stdlib(&bt_keys), 15_000_000, 15);
    bench_run("bitset_ops", "idiomatic", || bench_bitset_idiomatic(&bs_a, &bs_b), 15_000_000, 15);
    bench_run("bitset_ops", "optimized", || bench_bitset_optimized(&bs_a, &bs_b), 15_000_000, 15);
    bench_run("lru_cache", "stdlib", || bench_lru_stdlib(&lru_ops), 15_000_000, 15);
    bench_run("fenwick_tree", "stdlib", || bench_fenwick_stdlib(&fw_idx, &fw_val, &fw_q), 15_000_000, 15);
}

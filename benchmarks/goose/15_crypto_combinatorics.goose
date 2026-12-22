import std;
import os;
import binary;
import bench_common;

// Suite 15: BLAKE3, Interval Trees, Gorilla Compression & Combinatorics
// 1. blake3         (256 KiB = 256 chunks x 1024 B: scalar compress/round vs unrolled 7-round register-resident)
// 2. bedcov         (32768 sorted intervals + 32768 queries: AoS cgranges + hits buffer vs SoA fused left-spine query)
// 3. gorilla        (65536 (timestamp, f64) samples compress + decompress + verify: bit-by-bit vs 64-bit register buffer + clz/ctz)
// 4. fannkuch_redux (N = 8 -> 40320 permutations: clean stepper/flip vs fast-path swaps + unrolled rotations)

// ============================================================================
// 1. BLAKE3 (256 KiB = 256 chunks x 1024 B)
// ============================================================================
let B3_CHUNKS = 256;
let B3_CHUNK_BYTES = 1024;
let B3_LEN = 262144;
let B3_CHUNK_START: u32 = 1;
let B3_CHUNK_END:   u32 = 2;
let B3_PARENT:      u32 = 4;
let B3_ROOT:        u32 = 8;

let B3_IV: u32[8] = [
    0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
    0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19
];

let B3_PERM: i64[16] = [2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8];

fn blake3_init(msg: u8[>..]&, msg_w: u32[>..]&) {
    msg.resize(B3_LEN, 0);
    msg_w.resize(B3_LEN / 4, 0);
    var seed: u64 = 0;
    var i = 0;
    var wi = 0;
    while i < B3_LEN {
        let r = splitmix64_next(seed);
        msg[i]     = (r & 255) as! u8;
        msg[i + 1] = ((r >> 8) & 255) as! u8;
        msg[i + 2] = ((r >> 16) & 255) as! u8;
        msg[i + 3] = ((r >> 24) & 255) as! u8;
        msg[i + 4] = ((r >> 32) & 255) as! u8;
        msg[i + 5] = ((r >> 40) & 255) as! u8;
        msg[i + 6] = ((r >> 48) & 255) as! u8;
        msg[i + 7] = ((r >> 56) & 255) as! u8;
        msg_w[wi]     = (r & 0xFFFFFFFF) as! u32;
        msg_w[wi + 1] = (r >> 32) as! u32;
        i += 8;
        wi += 2;
    }
}

checkfree inline fn b3_digest_checksum(cvs: const u32[:]) -> u64 {
    if cvs.len < 8 { return 0; }
    let h0 = (cvs[0] as u64) | ((cvs[1] as u64) << 32);
    let h1 = (cvs[2] as u64) | ((cvs[3] as u64) << 32);
    let h2 = (cvs[4] as u64) | ((cvs[5] as u64) << 32);
    let h3 = (cvs[6] as u64) | ((cvs[7] as u64) << 32);
    return h0 ^ (h1 * 0x9e3779b97f4a7c15) ^ (h2 * 0xbf58476d1ce4e5b9) ^ (h3 * 0x94d049bb133111eb);
}

inline fn b3_g_idiom(v: u32[16]&, a: i64, b: i64, c: i64, d: i64, x: u32, y: u32) {
    v[a] += v[b] + x;
    v[d] = rotr(v[d] ^ v[a], 16);
    v[c] += v[d];
    v[b] = rotr(v[b] ^ v[c], 12);
    v[a] += v[b] + y;
    v[d] = rotr(v[d] ^ v[a], 8);
    v[c] += v[d];
    v[b] = rotr(v[b] ^ v[c], 7);
}

fn b3_compress_idiom(cv: u32[8]&, words: u32[16], counter: u64, len: u32, flags: u32) {
    var v: u32[16] = [
        cv[0], cv[1], cv[2], cv[3], cv[4], cv[5], cv[6], cv[7],
        B3_IV[0], B3_IV[1], B3_IV[2], B3_IV[3],
        counter as! u32, (counter >> 32) as! u32, len, flags
    ];
    var m = words;
    for round in 7 {
        b3_g_idiom(v, 0, 4, 8, 12, m[0], m[1]);
        b3_g_idiom(v, 1, 5, 9, 13, m[2], m[3]);
        b3_g_idiom(v, 2, 6, 10, 14, m[4], m[5]);
        b3_g_idiom(v, 3, 7, 11, 15, m[6], m[7]);
        b3_g_idiom(v, 0, 5, 10, 15, m[8], m[9]);
        b3_g_idiom(v, 1, 6, 11, 12, m[10], m[11]);
        b3_g_idiom(v, 2, 7, 8, 13, m[12], m[13]);
        b3_g_idiom(v, 3, 4, 9, 14, m[14], m[15]);
        var perm: u32[16] = [0; 16];
        for i in 16 { perm[i] = m[B3_PERM[i]]; }
        m = perm;
    }
    for i in 8 { cv[i] = v[i] ^ v[i + 8]; }
}

fn bench_blake3_idiomatic(msg: const u8[:]) -> u64 {
    var cvs: u32[>..] = [];
    cvs.resize(B3_CHUNKS * 8, 0);

    for c in B3_CHUNKS {
        var cv: u32[8] = B3_IV;
        let cbase = c * B3_CHUNK_BYTES;
        for b in 16 {
            let bbase = cbase + b * 64;
            var words: u32[16] = [0; 16];
            for i in 16 {
                let off = bbase + i * 4;
                words[i] = (msg[off] as u32)
                    | ((msg[off + 1] as u32) << 8)
                    | ((msg[off + 2] as u32) << 16)
                    | ((msg[off + 3] as u32) << 24);
            }
            var flags: u32 = 0;
            if b == 0 { flags |= B3_CHUNK_START; }
            if b == 15 { flags |= B3_CHUNK_END; }
            b3_compress_idiom(cv, words, c as! u64, 64, flags);
        }
        let dst = c * 8;
        for i in 8 { cvs[dst + i] = cv[i]; }
    }

    var count = B3_CHUNKS;
    while count > 1 {
        let half = count >> 1;
        var flags = B3_PARENT;
        if half == 1 { flags |= B3_ROOT; }
        for i in half {
            var children: u32[16] = [0; 16];
            let s0 = (2 * i) * 8;
            let s1 = (2 * i + 1) * 8;
            for k in 8 { children[k] = cvs[s0 + k]; }
            for k in 8 { children[8 + k] = cvs[s1 + k]; }
            var cv: u32[8] = B3_IV;
            b3_compress_idiom(cv, children, 0, 64, flags);
            let dst = i * 8;
            for k in 8 { cvs[dst + k] = cv[k]; }
        }
        count = half;
    }
    return b3_digest_checksum(cvs);
}

checkfree inline fn b3_g_ref(a: u32&, b: u32&, c: u32&, d: u32&, x: u32, y: u32) {
    a = a + b + x;
    d = rotr(d ^ a, 16);
    c = c + d;
    b = rotr(b ^ c, 12);
    a = a + b + y;
    d = rotr(d ^ a, 8);
    c = c + d;
    b = rotr(b ^ c, 7);
}

checkfree inline fn b3_round_opt(
    v0: u32&, v1: u32&, v2: u32&, v3: u32&,
    v4: u32&, v5: u32&, v6: u32&, v7: u32&,
    v8: u32&, v9: u32&, v10: u32&, v11: u32&,
    v12: u32&, v13: u32&, v14: u32&, v15: u32&,
    m0: u32, m1: u32, m2: u32, m3: u32,
    m4: u32, m5: u32, m6: u32, m7: u32,
    m8: u32, m9: u32, m10: u32, m11: u32,
    m12: u32, m13: u32, m14: u32, m15: u32
) {
    b3_g_ref(v0, v4, v8,  v12, m0,  m1);
    b3_g_ref(v1, v5, v9,  v13, m2,  m3);
    b3_g_ref(v2, v6, v10, v14, m4,  m5);
    b3_g_ref(v3, v7, v11, v15, m6,  m7);
    b3_g_ref(v0, v5, v10, v15, m8,  m9);
    b3_g_ref(v1, v6, v11, v12, m10, m11);
    b3_g_ref(v2, v7, v8,  v13, m12, m13);
    b3_g_ref(v3, v4, v9,  v14, m14, m15);
}

checkfree fn b3_compress_opt(
    cv: u32[8]&, m: const u32[:], m_off: i64, counter_lo: u32, flags: u32
) {
    if m_off < 0 || m_off + 16 > m.len { return; }
    var v0 = cv[0]; var v1 = cv[1]; var v2 = cv[2]; var v3 = cv[3];
    var v4 = cv[4]; var v5 = cv[5]; var v6 = cv[6]; var v7 = cv[7];
    var v8:  u32 = 0x6a09e667; var v9:  u32 = 0xbb67ae85;
    var v10: u32 = 0x3c6ef372; var v11: u32 = 0xa54ff53a;
    var v12 = counter_lo; var v13: u32 = 0; var v14: u32 = 64; var v15 = flags;

    let w0  = m[m_off];      let w1  = m[m_off + 1];  let w2  = m[m_off + 2];  let w3  = m[m_off + 3];
    let w4  = m[m_off + 4];  let w5  = m[m_off + 5];  let w6  = m[m_off + 6];  let w7  = m[m_off + 7];
    let w8  = m[m_off + 8];  let w9  = m[m_off + 9];  let w10 = m[m_off + 10]; let w11 = m[m_off + 11];
    let w12 = m[m_off + 12]; let w13 = m[m_off + 13]; let w14 = m[m_off + 14]; let w15 = m[m_off + 15];

    b3_round_opt(v0,v1,v2,v3,v4,v5,v6,v7,v8,v9,v10,v11,v12,v13,v14,v15, w0,w1,w2,w3,w4,w5,w6,w7,w8,w9,w10,w11,w12,w13,w14,w15);
    b3_round_opt(v0,v1,v2,v3,v4,v5,v6,v7,v8,v9,v10,v11,v12,v13,v14,v15, w2,w6,w3,w10,w7,w0,w4,w13,w1,w11,w12,w5,w9,w14,w15,w8);
    b3_round_opt(v0,v1,v2,v3,v4,v5,v6,v7,v8,v9,v10,v11,v12,v13,v14,v15, w3,w4,w10,w12,w13,w2,w7,w14,w6,w5,w9,w0,w11,w15,w8,w1);
    b3_round_opt(v0,v1,v2,v3,v4,v5,v6,v7,v8,v9,v10,v11,v12,v13,v14,v15, w10,w7,w12,w9,w14,w3,w13,w15,w4,w0,w11,w2,w5,w8,w1,w6);
    b3_round_opt(v0,v1,v2,v3,v4,v5,v6,v7,v8,v9,v10,v11,v12,v13,v14,v15, w12,w13,w9,w11,w15,w10,w14,w8,w7,w2,w5,w3,w0,w1,w6,w4);
    b3_round_opt(v0,v1,v2,v3,v4,v5,v6,v7,v8,v9,v10,v11,v12,v13,v14,v15, w9,w14,w11,w5,w8,w12,w15,w1,w13,w3,w0,w10,w2,w6,w4,w7);
    b3_round_opt(v0,v1,v2,v3,v4,v5,v6,v7,v8,v9,v10,v11,v12,v13,v14,v15, w11,w15,w5,w0,w1,w9,w8,w6,w14,w10,w2,w12,w3,w4,w7,w13);

    cv[0] = v0 ^ v8;  cv[1] = v1 ^ v9;  cv[2] = v2 ^ v10; cv[3] = v3 ^ v11;
    cv[4] = v4 ^ v12; cv[5] = v5 ^ v13; cv[6] = v6 ^ v14; cv[7] = v7 ^ v15;
}

checkfree fn bench_blake3_optimized(msg_w: const u32[:], cvs: u32[:]) -> u64 {
    if msg_w.len < 65536 || cvs.len < 2048 { return 0; }
    for c in 256 {
        var cv: u32[8] = [
            0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
            0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19
        ];
        let cbase = c * 256;
        b3_compress_opt(cv, msg_w, cbase, c as! u32, B3_CHUNK_START);
        for b in 1..15 {
            b3_compress_opt(cv, msg_w, cbase + b * 16, c as! u32, 0);
        }
        b3_compress_opt(cv, msg_w, cbase + 240, c as! u32, B3_CHUNK_END);
        let dst = c * 8;
        cvs[dst] = cv[0]; cvs[dst + 1] = cv[1]; cvs[dst + 2] = cv[2]; cvs[dst + 3] = cv[3];
        cvs[dst + 4] = cv[4]; cvs[dst + 5] = cv[5]; cvs[dst + 6] = cv[6]; cvs[dst + 7] = cv[7];
    }

    var count = 256;
    while count > 1 {
        let half = count >> 1;
        var flags = B3_PARENT;
        if half == 1 { flags |= B3_ROOT; }
        for i in half {
            var cv: u32[8] = [
                0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
                0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19
            ];
            b3_compress_opt(cv, cvs, (2 * i) * 8, 0, flags);
            let dst = i * 8;
            cvs[dst] = cv[0]; cvs[dst + 1] = cv[1]; cvs[dst + 2] = cv[2]; cvs[dst + 3] = cv[3];
            cvs[dst + 4] = cv[4]; cvs[dst + 5] = cv[5]; cvs[dst + 6] = cv[6]; cvs[dst + 7] = cv[7];
        }
        count = half;
    }
    return b3_digest_checksum(cvs);
}

// ============================================================================
// 2. Bedcov (cgranges augmented implicit interval tree, 32768 intervals + 32768 queries)
// ============================================================================
let BED_N = 32768;
let BED_Q = 32768;

struct BedInterval { start: u32, end: u32, max: u32 }
struct BedFrame { x: i64, k: i64, w: i64 }

fn bedcov_init(
    init_iv: BedInterval[>..]&,
    starts: u32[>..]&, ends: u32[>..]&,
    qstart: u32[>..]&, qend: u32[>..]&
) {
    init_iv.resize(BED_N, BedInterval { start: 0, end: 0, max: 0 });
    starts.resize(BED_N, 0);
    ends.resize(BED_N, 0);
    qstart.resize(BED_Q, 0);
    qend.resize(BED_Q, 0);
    var seed: u64 = 11;
    var cur: u32 = 0;
    for i in BED_N {
        let r0 = splitmix64_next(seed);
        let r1 = splitmix64_next(seed);
        cur += (r0 >> 52) as! u32;
        let len = ((r1 >> 50) as! u32) + 1;
        init_iv[i] = BedInterval { start: cur, end: cur + len, max: 0 };
        starts[i] = cur;
        ends[i] = cur + len;
    }
    for j in BED_Q {
        let r0 = splitmix64_next(seed);
        let r1 = splitmix64_next(seed);
        let s = (r0 >> 38) as! u32;
        let len = ((r1 >> 50) as! u32) + 1;
        qstart[j] = s;
        qend[j] = s + len;
    }
}

fn bench_bedcov_idiomatic(
    init_iv: const BedInterval[:], qstart: const u32[:], qend: const u32[:]
) -> u64 {
    var a: BedInterval[>..] = [];
    a.resize(BED_N, BedInterval { start: 0, end: 0, max: 0 });
    for i in BED_N { a[i] = init_iv[i]; }

    var last_i = 0;
    var last: u32 = 0;
    var i = 0;
    while i < BED_N {
        last_i = i;
        last = a[i].end;
        a[i].max = last;
        i += 2;
    }
    var k = 1;
    while (1 << k) <= BED_N {
        let half = 1 << (k - 1);
        let step = half << 2;
        var idx = (half << 1) - 1;
        while idx < BED_N {
            let right = if idx + half < BED_N { a[idx + half].max } else { last };
            var m = a[idx].end;
            if a[idx - half].max > m { m = a[idx - half].max; }
            if right > m { m = right; }
            a[idx].max = m;
            idx += step;
        }
        last_i = if ((last_i >> k) & 1) != 0 { last_i - half } else { last_i + half };
        if last_i < BED_N && a[last_i].max > last { last = a[last_i].max; }
        k += 1;
    }
    let root_k = k - 1;
    let root_x = (1 << root_k) - 1;

    var hits: BedInterval[>..] = [];
    var stack: BedFrame[64] = [BedFrame { x: 0, k: 0, w: 0 }; 64];
    var overlaps: u64 = 0;
    var covered: u64 = 0;

    for j in BED_Q {
        let qs = qstart[j];
        let qe = qend[j];
        hits.clear();
        var sp = 1;
        stack[0] = BedFrame { x: root_x, k: root_k, w: 0 };

        while sp > 0 {
            sp -= 1;
            let f = stack[sp];
            if f.k <= 3 {
                let first = (f.x >> f.k) << f.k;
                var past = first + (2 << f.k) - 1;
                if past > BED_N { past = BED_N; }
                var ii = first;
                while ii < past && a[ii].start < qe {
                    if qs < a[ii].end { hits.push(a[ii]); }
                    ii += 1;
                }
            } else if f.w == 0 {
                let half = 1 << (f.k - 1);
                stack[sp] = BedFrame { x: f.x, k: f.k, w: 1 };
                sp += 1;
                let left = f.x - half;
                if left >= BED_N || a[left].max > qs {
                    stack[sp] = BedFrame { x: left, k: f.k - 1, w: 0 };
                    sp += 1;
                }
            } else if f.x < BED_N && a[f.x].start < qe {
                if qs < a[f.x].end { hits.push(a[f.x]); }
                let half = 1 << (f.k - 1);
                stack[sp] = BedFrame { x: f.x + half, k: f.k - 1, w: 0 };
                sp += 1;
            }
        }

        overlaps += hits.len as! u64;
        if hits.len > 0 {
            var from = if hits[0].start > qs { hits[0].start } else { qs };
            var to = if hits[0].end < qe { hits[0].end } else { qe };
            for hi in 1..hits.len {
                let s = if hits[hi].start > qs { hits[hi].start } else { qs };
                let e = if hits[hi].end < qe { hits[hi].end } else { qe };
                if s > to {
                    covered += (to - from) as u64;
                    from = s;
                    to = e;
                } else if e > to {
                    to = e;
                }
            }
            covered += (to - from) as u64;
        }
    }
    return (overlaps * 0x9e3779b97f4a7c15) ^ covered;
}

checkfree fn bench_bedcov_optimized(
    starts: const u32[:], ends: const u32[:], maxes: u32[:],
    qstart: const u32[:], qend: const u32[:]
) -> u64 {
    if starts.len < 32768 || ends.len < 32768 || maxes.len < 32768 || qstart.len < 32768 || qend.len < 32768 {
        return 0;
    }
    var last_i = 0;
    var last: u32 = 0;
    var i = 0;
    while i < 32768 {
        last_i = i;
        last = ends[i];
        maxes[i] = last;
        i += 2;
    }
    var k = 1;
    while (1 << k) <= 32768 {
        let half = 1 << (k - 1);
        let step = half << 2;
        var idx = (half << 1) - 1;
        while idx < 32768 {
            let right = if idx + half < 32768 { maxes[(idx + half) & 32767] } else { last };
            var m = ends[idx & 32767];
            let lm = maxes[(idx - half) & 32767];
            if lm > m { m = lm; }
            if right > m { m = right; }
            maxes[idx & 32767] = m;
            idx += step;
        }
        last_i = if ((last_i >> k) & 1) != 0 { last_i - half } else { last_i + half };
        if last_i >= 0 && last_i < 32768 && maxes[last_i & 32767] > last { last = maxes[last_i & 32767]; }
        k += 1;
    }
    let root_k = k - 1;
    let root_x = (1 << root_k) - 1;

    var st_x: i64[32] = [0; 32];
    var st_k: i64[32] = [0; 32];
    var overlaps: u64 = 0;
    var covered: u64 = 0;

    for j in 32768 {
        let qs = qstart[j];
        let qe = qend[j];
        var has_run = false;
        var from: u32 = 0;
        var to: u32 = 0;
        var sp = 0;

        var x = root_x;
        var lk = root_k;
        loop {
            while lk > 3 {
                let half = 1 << (lk - 1);
                if x >= 0 && x < 32768 && starts[x] < qe {
                    if sp < 32 {
                        st_x[sp] = x;
                        st_k[sp] = lk;
                        sp += 1;
                    }
                }
                let left = x - half;
                if left < 0 || left >= 32768 || maxes[left] > qs {
                    x = left;
                    lk -= 1;
                } else {
                    break;
                }
            }
            if lk <= 3 && lk >= 0 {
                var first = (x >> lk) << lk;
                if first < 0 { first = 0; }
                var past = first + (2 << lk) - 1;
                if past > 32768 { past = 32768; }
                var ii = first;
                while ii < past {
                    let si = starts[ii];
                    if si >= qe { break; }
                    let ei = ends[ii];
                    if qs < ei {
                        overlaps += 1;
                        let s = if si > qs { si } else { qs };
                        let e = if ei < qe { ei } else { qe };
                        if !has_run {
                            has_run = true;
                            from = s;
                            to = e;
                        } else if s > to {
                            covered += (to - from) as u64;
                            from = s;
                            to = e;
                        } else if e > to {
                            to = e;
                        }
                    }
                    ii += 1;
                }
            }

            var next_found = false;
            while sp > 0 {
                sp -= 1;
                let sidx = sp & 31;
                let px = st_x[sidx];
                let pk = st_k[sidx];
                if px >= 0 && px < 32768 {
                    let ei = ends[px];
                    if qs < ei {
                        let si = starts[px];
                        overlaps += 1;
                        let s = if si > qs { si } else { qs };
                        let e = if ei < qe { ei } else { qe };
                        if !has_run {
                            has_run = true;
                            from = s;
                            to = e;
                        } else if s > to {
                            covered += (to - from) as u64;
                            from = s;
                            to = e;
                        } else if e > to {
                            to = e;
                        }
                    }
                }
                let right = px + (1 << (pk - 1));
                if right < 0 || right >= 32768 || maxes[right] > qs {
                    x = right;
                    lk = pk - 1;
                    next_found = true;
                    break;
                }
            }
            if !next_found { break; }
        }
        if has_run { covered += (to - from) as u64; }
    }
    return (overlaps * 0x9e3779b97f4a7c15) ^ covered;
}

// ============================================================================
// 3. Gorilla Time-Series Compression (65536 (timestamp, f64) points)
// ============================================================================
let GORILLA_N = 65536;
let GORILLA_WORDS = 131080;

fn gorilla_init(times: i64[>..]&, vbits: u64[>..]&) {
    times.resize(GORILLA_N, 0);
    vbits.resize(GORILLA_N, 0);
    var seed: u64 = 0;
    var t: i64 = 1700000000;
    var eighths: i64 = 80000;
    for i in GORILLA_N {
        let r = splitmix64_next(seed);
        let rmod = r & 15;
        if rmod < 12 {
            t += 60;
        } else if rmod < 15 {
            t += 40 + ((r >> 4) % 41) as! i64;
        } else {
            t += 60 + ((r >> 4) % 4000) as! i64;
        }
        let s = splitmix64_next(seed);
        if (s & 3) != 0 {
            eighths += ((s >> 2) % 33) as! i64 - 16;
        }
        times[i] = t;
        vbits[i] = binary::bits_of_f64((eighths as f64) * 0.125);
    }
}

inline fn gor_put(words: u64[:], length: i64&, value: u64, width: i64) {
    let offset = length & 63;
    let free_b = 64 - offset;
    let wi = length >> 6;
    if offset == 0 { words[wi] = 0; }
    if width <= free_b {
        words[wi] |= value << ((free_b - width) as! u64);
    } else {
        let rest = width - free_b;
        words[wi] |= value >> (rest as! u64);
        words[wi + 1] = value << ((64 - rest) as! u64);
    }
    length += width;
}

inline fn gor_get(words: const u64[:], pos: i64&, width: i64) -> u64 {
    let p = pos;
    let offset = p & 63;
    let free_b = 64 - offset;
    let wi = p >> 6;
    pos = p + width;
    let w0 = words[wi] << (offset as! u64);
    if width <= free_b { return w0 >> ((64 - width) as! u64); }
    let rest = width - free_b;
    return ((w0 >> (offset as! u64)) << (rest as! u64)) | (words[wi + 1] >> ((64 - rest) as! u64));
}

inline fn gor_put_delta(words: u64[:], length: i64&, d: i64) {
    let du = d as! u64;
    if d == 0 {
        gor_put(words, length, 0, 1);
    } else if d >= -63 && d <= 64 {
        gor_put(words, length, 2, 2);
        gor_put(words, length, du & 0x7f, 7);
    } else if d >= -255 && d <= 256 {
        gor_put(words, length, 6, 3);
        gor_put(words, length, du & 0x1ff, 9);
    } else if d >= -2047 && d <= 2048 {
        gor_put(words, length, 14, 4);
        gor_put(words, length, du & 0xfff, 12);
    } else {
        gor_put(words, length, 15, 4);
        gor_put(words, length, du & 0xffffffff, 32);
    }
}

inline fn gor_get_signed(words: const u64[:], pos: i64&, width: i64) -> i64 {
    let field = gor_get(words, pos, width) as! i64;
    let half = 1 << (width - 1);
    if field > half { return field - (1 << width); }
    return field;
}

inline fn gor_get_delta(words: const u64[:], pos: i64&) -> i64 {
    if gor_get(words, pos, 1) == 0 { return 0; }
    if gor_get(words, pos, 1) == 0 { return gor_get_signed(words, pos, 7); }
    if gor_get(words, pos, 1) == 0 { return gor_get_signed(words, pos, 9); }
    if gor_get(words, pos, 1) == 0 { return gor_get_signed(words, pos, 12); }
    return gor_get_signed(words, pos, 32);
}

fn bench_gorilla_idiomatic(times: const i64[:], vbits: const u64[:]) -> u64 {
    var words: u64[>..] = [];
    words.resize(GORILLA_WORDS, 0);
    var length = 0;

    gor_put(words, length, times[0] as! u64, 64);
    gor_put(words, length, vbits[0], 64);
    var prev_delta: i64 = 0;
    var win_lead = 64;
    var win_trail = 64;

    for i in 1..GORILLA_N {
        let next_delta = times[i] - times[i - 1];
        gor_put_delta(words, length, next_delta - prev_delta);
        prev_delta = next_delta;

        let x = vbits[i] ^ vbits[i - 1];
        if x == 0 {
            gor_put(words, length, 0, 1);
        } else {
            var lead = clz(x);
            if lead > 31 { lead = 31; }
            let trail = ctz(x);
            if lead >= win_lead && trail >= win_trail {
                gor_put(words, length, 2, 2);
            } else {
                gor_put(words, length, 3, 2);
                gor_put(words, length, lead as! u64, 5);
                gor_put(words, length, ((64 - lead - trail) & 63) as! u64, 6);
                win_lead = lead;
                win_trail = trail;
            }
            gor_put(words, length, x >> (win_trail as! u64), 64 - win_lead - win_trail);
        }
    }

    var rt: i64[>..] = [];
    var rv: u64[>..] = [];
    rt.resize(GORILLA_N, 0);
    rv.resize(GORILLA_N, 0);
    var pos = 0;
    rt[0] = gor_get(words, pos, 64) as! i64;
    var val = gor_get(words, pos, 64);
    rv[0] = val;
    var delta: i64 = 0;
    win_lead = 0;
    win_trail = 0;

    for i in 1..GORILLA_N {
        delta += gor_get_delta(words, pos);
        rt[i] = rt[i - 1] + delta;
        if gor_get(words, pos, 1) != 0 {
            if gor_get(words, pos, 1) != 0 {
                win_lead = gor_get(words, pos, 5) as! i64;
                var len = gor_get(words, pos, 6) as! i64;
                if len == 0 { len = 64; }
                win_trail = 64 - win_lead - len;
            }
            val ^= gor_get(words, pos, 64 - win_lead - win_trail) << (win_trail as! u64);
        }
        rv[i] = val;
    }

    var chk: u64 = 0;
    var ok = true;
    for i in GORILLA_N {
        if rt[i] != times[i] || rv[i] != vbits[i] { ok = false; }
        chk += (rt[i] as! u64) ^ rv[i];
    }
    if ok { return chk ^ ((length as! u64) * 0x9e3779b97f4a7c15); }
    return 0;
}

checkfree inline fn gor_w_put(words: u64[:], wi: i64&, wbuf: u64&, wfree: i64&, v: u64, width: i64) {
    let idx = wi;
    if idx < 0 || idx >= words.len { return; }
    if width < wfree {
        wfree -= width;
        wbuf |= v << (wfree as! u64);
    } else if width == wfree {
        words[idx] = wbuf | v;
        wi = idx + 1;
        wbuf = 0;
        wfree = 64;
    } else {
        let rem = width - wfree;
        words[idx] = wbuf | (v >> (rem as! u64));
        wi = idx + 1;
        wfree = 64 - rem;
        wbuf = v << (wfree as! u64);
    }
}

checkfree inline fn gor_r_get(words: const u64[:], ri: i64&, rbuf: u64&, ravail: i64&, width: i64) -> u64 {
    let idx = ri;
    if idx < 0 || idx >= words.len { return 0; }
    if width < ravail {
        let res = rbuf >> ((64 - width) as! u64);
        rbuf <<= width as! u64;
        ravail -= width;
        return res;
    } else if width == ravail {
        let res = rbuf >> ((64 - width) as! u64);
        rbuf = words[idx];
        ri = idx + 1;
        ravail = 64;
        return res;
    } else {
        let rem = width - ravail;
        let hi = rbuf >> ((64 - width) as! u64);
        let nw = words[idx];
        ri = idx + 1;
        rbuf = nw << (rem as! u64);
        ravail = 64 - rem;
        return hi | (nw >> ((64 - rem) as! u64));
    }
}

checkfree fn bench_gorilla_optimized(times: const i64[:], vbits: const u64[:], words: u64[:]) -> u64 {
    if times.len < 65536 || vbits.len < 65536 || words.len < 131080 { return 0; }

    words[0] = times[0] as! u64;
    words[1] = vbits[0];
    var wi = 2;
    var wbuf: u64 = 0;
    var wfree = 64;

    var prev_t = times[0];
    var prev_v = vbits[0];
    var prev_delta: i64 = 0;
    var win_lead = 64;
    var win_trail = 64;

    for i in 1..65536 {
        let cur_t = times[i];
        let next_delta = cur_t - prev_t;
        let d = next_delta - prev_delta;
        prev_t = cur_t;
        prev_delta = next_delta;

        if d == 0 {
            if wfree > 1 {
                wfree -= 1;
            } else {
                if wi >= 0 && wi < 131080 { words[wi] = wbuf; wi += 1; }
                wbuf = 0;
                wfree = 64;
            }
        } else {
            let du = d as! u64;
            if d >= -63 && d <= 64 {
                gor_w_put(words, wi, wbuf, wfree, ((2 as u64) << 7) | (du & 0x7f), 9);
            } else if d >= -255 && d <= 256 {
                gor_w_put(words, wi, wbuf, wfree, ((6 as u64) << 9) | (du & 0x1ff), 12);
            } else if d >= -2047 && d <= 2048 {
                gor_w_put(words, wi, wbuf, wfree, ((14 as u64) << 12) | (du & 0xfff), 16);
            } else {
                gor_w_put(words, wi, wbuf, wfree, ((15 as u64) << 32) | (du & 0xffffffff), 36);
            }
        }

        let cur_v = vbits[i];
        let x = cur_v ^ prev_v;
        prev_v = cur_v;
        if x == 0 {
            if wfree > 1 {
                wfree -= 1;
            } else {
                if wi >= 0 && wi < 131080 { words[wi] = wbuf; wi += 1; }
                wbuf = 0;
                wfree = 64;
            }
        } else {
            var lead = clz(x);
            if lead > 31 { lead = 31; }
            let trail = ctz(x);
            if lead >= win_lead && trail >= win_trail {
                gor_w_put(words, wi, wbuf, wfree, 2, 2);
            } else {
                let mlen = (64 - lead - trail) & 63;
                gor_w_put(words, wi, wbuf, wfree, ((3 as u64) << 11) | ((lead as! u64) << 6) | (mlen as! u64), 13);
                win_lead = lead;
                win_trail = trail;
            }
            gor_w_put(words, wi, wbuf, wfree, x >> (win_trail as! u64), 64 - win_lead - win_trail);
        }
    }

    let bit_len = (wi as! u64) * 64 + ((64 - wfree) as! u64);
    if wfree < 64 && wi >= 0 && wi < 131078 { words[wi] = wbuf; wi += 1; }
    if wi >= 0 && wi < 131078 { words[wi] = 0; words[wi + 1] = 0; }

    var rt = words[0] as! i64;
    var rv = words[1];
    var ok = (rt == times[0] && rv == vbits[0]);
    var chk = (rt as! u64) ^ rv;

    var ri = 3;
    var rbuf = words[2];
    var ravail = 64;
    var delta: i64 = 0;
    win_lead = 0;
    win_trail = 0;

    for i in 1..65536 {
        if gor_r_get(words, ri, rbuf, ravail, 1) != 0 {
            var dod: i64 = 0;
            if gor_r_get(words, ri, rbuf, ravail, 1) == 0 {
                let sf = gor_r_get(words, ri, rbuf, ravail, 7) as! i64;
                dod = if sf > 64 { sf - 128 } else { sf };
            } else if gor_r_get(words, ri, rbuf, ravail, 1) == 0 {
                let sf = gor_r_get(words, ri, rbuf, ravail, 9) as! i64;
                dod = if sf > 256 { sf - 512 } else { sf };
            } else if gor_r_get(words, ri, rbuf, ravail, 1) == 0 {
                let sf = gor_r_get(words, ri, rbuf, ravail, 12) as! i64;
                dod = if sf > 2048 { sf - 4096 } else { sf };
            } else {
                let sf = gor_r_get(words, ri, rbuf, ravail, 32) as! i64;
                dod = if sf > 2147483648 { sf - 4294967296 } else { sf };
            }
            delta += dod;
        }
        rt += delta;

        if gor_r_get(words, ri, rbuf, ravail, 1) != 0 {
            if gor_r_get(words, ri, rbuf, ravail, 1) != 0 {
                let hdr = gor_r_get(words, ri, rbuf, ravail, 11);
                win_lead = (hdr >> 6) as! i64;
                var len = (hdr & 63) as! i64;
                if len == 0 { len = 64; }
                win_trail = 64 - win_lead - len;
            }
            rv ^= gor_r_get(words, ri, rbuf, ravail, 64 - win_lead - win_trail) << (win_trail as! u64);
        }

        if rt != times[i] || rv != vbits[i] { ok = false; }
        chk += (rt as! u64) ^ rv;
    }

    if ok { return chk ^ (bit_len * 0x9e3779b97f4a7c15); }
    return 0;
}

// ============================================================================
// 4. Fannkuch-Redux (N = 8 -> 40,320 permutations)
// ============================================================================
fn bench_fannkuch_idiomatic() -> u64 {
    let n = bench_black_box(8) as! i64;
    var order: i64[16] = [0; 16];
    var turns: i64[16] = [0; 16];
    var perm: i64[16] = [0; 16];
    for i in n { order[i] = i; }

    var checksum: i64 = 0;
    var max_flips: u64 = 0;
    var index: u64 = 0;

    loop {
        for i in n { perm[i] = order[i]; }
        var flips: u64 = 0;
        while perm[0] != 0 {
            var lo = 0;
            var hi = perm[0];
            while lo < hi {
                let t = perm[lo];
                perm[lo] = perm[hi];
                perm[hi] = t;
                lo += 1;
                hi -= 1;
            }
            flips += 1;
        }
        if (index & 1) == 0 { checksum += flips as! i64; } else { checksum -= flips as! i64; }
        if flips > max_flips { max_flips = flips; }
        index += 1;

        var done = true;
        for i in 1..n {
            let f = order[0];
            for j in i { order[j] = order[j + 1]; }
            order[i] = f;
            turns[i] += 1;
            if turns[i] <= i {
                done = false;
                break;
            }
            turns[i] = 0;
        }
        if done { break; }
    }
    return (max_flips << 32) ^ ((checksum as! u64) & 0xFFFFFFFF);
}

checkfree fn bench_fannkuch_optimized() -> u64 {
    let n = bench_black_box(8) as! i64;
    if n < 3 || n > 15 { return 0; }
    var order: u8[16] = [0; 16];
    var turns: u8[16] = [0; 16];
    var p: u8[16] = [0; 16];
    for i in n { order[i] = i as! u8; }

    var checksum: i64 = 0;
    var max_flips: u64 = 0;
    var sign = 0;

    loop {
        let f0 = (order[0] as i64) & 15;
        if f0 != 0 {
            var flips: u64 = 0;
            if order[f0] == 0 {
                flips = 1;
            } else {
                for i in n { p[i] = order[i]; }
                var k = f0;
                loop {
                    let ki = k & 15;
                    let nxt = (p[ki] as i64) & 15;
                    p[ki] = ki as! u8;
                    if ki > 2 {
                        var lo = 1;
                        var hi = ki - 1;
                        while lo < hi {
                            let t = p[lo];
                            p[lo] = p[hi];
                            p[hi] = t;
                            lo += 1;
                            hi -= 1;
                        }
                    }
                    k = nxt;
                    flips += 1;
                    if p[nxt] == 0 { break; }
                }
                flips += 1;
            }
            if sign == 0 { checksum += flips as! i64; } else { checksum -= flips as! i64; }
            if flips > max_flips { max_flips = flips; }
        }
        sign ^= 1;

        if turns[1] == 0 {
            let t = order[0];
            order[0] = order[1];
            order[1] = t;
            turns[1] = 1;
            continue;
        }
        let t0 = order[0];
        order[0] = order[1];
        order[1] = t0;
        turns[1] = 0;

        let a0 = order[0];
        order[0] = order[1];
        order[1] = order[2];
        order[2] = a0;
        turns[2] += 1;
        if turns[2] <= 2 { continue; }
        turns[2] = 0;

        var done = true;
        for i in 3..n {
            let f = order[0];
            for j in i { order[j] = order[j + 1]; }
            order[i] = f;
            turns[i] += 1;
            if (turns[i] as i64) <= i {
                done = false;
                break;
            }
            turns[i] = 0;
        }
        if done { break; }
    }
    return (max_flips << 32) ^ ((checksum as! u64) & 0xFFFFFFFF);
}

// ============================================================================
// Harness
// ============================================================================
fn dispatch_case(
    id: i64,
    b3_msg: const u8[:], b3_msg_w: const u32[:], b3_cvs: u32[:],
    bed_init: const BedInterval[:], bed_starts: const u32[:], bed_ends: const u32[:],
    bed_maxes: u32[:], bed_qs: const u32[:], bed_qe: const u32[:],
    gor_times: const i64[:], gor_vbits: const u64[:], gor_words: u64[:]
) -> u64 {
    if id == 0 { return bench_blake3_idiomatic(b3_msg); }
    else if id == 1 { return bench_blake3_optimized(b3_msg_w, b3_cvs); }
    else if id == 2 { return bench_bedcov_idiomatic(bed_init, bed_qs, bed_qe); }
    else if id == 3 { return bench_bedcov_optimized(bed_starts, bed_ends, bed_maxes, bed_qs, bed_qe); }
    else if id == 4 { return bench_gorilla_idiomatic(gor_times, gor_vbits); }
    else if id == 5 { return bench_gorilla_optimized(gor_times, gor_vbits, gor_words); }
    else if id == 6 { return bench_fannkuch_idiomatic(); }
    else { return bench_fannkuch_optimized(); }
}

fn run_case(
    name: const u8[:], variant: const u8[:], id: i64,
    b3_msg: const u8[:], b3_msg_w: const u32[:], b3_cvs: u32[:],
    bed_init: const BedInterval[:], bed_starts: const u32[:], bed_ends: const u32[:],
    bed_maxes: u32[:], bed_qs: const u32[:], bed_qe: const u32[:],
    gor_times: const i64[:], gor_vbits: const u64[:], gor_words: u64[:]
) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;

    let t0 = clock_ns();
    var chk = bench_black_box(dispatch_case(
        id, b3_msg, b3_msg_w, b3_cvs,
        bed_init, bed_starts, bed_ends, bed_maxes, bed_qs, bed_qe,
        gor_times, gor_vbits, gor_words));
    var dt = clock_ns() - t0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }

    for w in 2 {
        chk = bench_black_box(dispatch_case(
            id, b3_msg, b3_msg_w, b3_cvs,
            bed_init, bed_starts, bed_ends, bed_maxes, bed_qs, bed_qe,
            gor_times, gor_vbits, gor_words));
    }

    var samples: u64[>..] = [];
    for s in num_samples {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            acc = bench_black_box(dispatch_case(
                id, b3_msg, b3_msg_w, b3_cvs,
                bed_init, bed_starts, bed_ends, bed_maxes, bed_qs, bed_qe,
                gor_times, gor_vbits, gor_words));
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report(name, variant, chk, batch, samples);
}

fn main() {
    var b3_msg: u8[>..] = [];
    var b3_msg_w: u32[>..] = [];
    blake3_init(b3_msg, b3_msg_w);
    var b3_cvs: u32[>..] = []; b3_cvs.resize(B3_CHUNKS * 8, 0);

    var bed_init: BedInterval[>..] = [];
    var bed_starts: u32[>..] = [];
    var bed_ends: u32[>..] = [];
    var bed_qs: u32[>..] = [];
    var bed_qe: u32[>..] = [];
    bedcov_init(bed_init, bed_starts, bed_ends, bed_qs, bed_qe);
    var bed_maxes: u32[>..] = []; bed_maxes.resize(BED_N, 0);

    var gor_times: i64[>..] = [];
    var gor_vbits: u64[>..] = [];
    gorilla_init(gor_times, gor_vbits);
    var gor_words: u64[>..] = []; gor_words.resize(GORILLA_WORDS, 0);

    run_case("blake3", "idiomatic", 0, b3_msg, b3_msg_w, b3_cvs, bed_init, bed_starts, bed_ends, bed_maxes, bed_qs, bed_qe, gor_times, gor_vbits, gor_words);
    run_case("blake3", "optimized", 1, b3_msg, b3_msg_w, b3_cvs, bed_init, bed_starts, bed_ends, bed_maxes, bed_qs, bed_qe, gor_times, gor_vbits, gor_words);
    run_case("bedcov", "idiomatic", 2, b3_msg, b3_msg_w, b3_cvs, bed_init, bed_starts, bed_ends, bed_maxes, bed_qs, bed_qe, gor_times, gor_vbits, gor_words);
    run_case("bedcov", "optimized", 3, b3_msg, b3_msg_w, b3_cvs, bed_init, bed_starts, bed_ends, bed_maxes, bed_qs, bed_qe, gor_times, gor_vbits, gor_words);
    run_case("gorilla", "idiomatic", 4, b3_msg, b3_msg_w, b3_cvs, bed_init, bed_starts, bed_ends, bed_maxes, bed_qs, bed_qe, gor_times, gor_vbits, gor_words);
    run_case("gorilla", "optimized", 5, b3_msg, b3_msg_w, b3_cvs, bed_init, bed_starts, bed_ends, bed_maxes, bed_qs, bed_qe, gor_times, gor_vbits, gor_words);
    run_case("fannkuch_redux", "idiomatic", 6, b3_msg, b3_msg_w, b3_cvs, bed_init, bed_starts, bed_ends, bed_maxes, bed_qs, bed_qe, gor_times, gor_vbits, gor_words);
    run_case("fannkuch_redux", "optimized", 7, b3_msg, b3_msg_w, b3_cvs, bed_init, bed_starts, bed_ends, bed_maxes, bed_qs, bed_qe, gor_times, gor_vbits, gor_words);
}

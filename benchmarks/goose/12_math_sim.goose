import std;
import os;
import bench_common;

// Suite 12: Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters
// 1. bigint_mul   (256x256-limb u32 -> 512-limb product x 32 pairs: schoolbook vs 2-level Karatsuba + 4x delayed-carry 64x64)
// 2. game_of_life (256x256 toroidal grid x 100 gens: byte-per-cell vs 64-bit SWAR full-adder)
// 3. sparse_spmv  (16384x16384 CSR, 16 nnz/row, 20 iters, exact dyadic f64: scalar vs 4-pass blocked CSR)
// 4. bloom_filter (131072 bits, K=4 double-hash, 16384 inserts + 200000 queries: scalar early-exit vs 4-wide batched branchless)

// ============================================================================
// 1. BigInt Multiplication (256-limb x 256-limb u32 -> 512-limb, 32 pairs)
// ============================================================================
let BIGINT_N = 256;
let BIGINT_OUT = 512;
let BIGINT_PAIRS = 32;

fn bigint_init(bi_a: u32[>..]&, bi_b: u32[>..]&) {
    bi_a.resize(BIGINT_PAIRS * BIGINT_N, 0);
    bi_b.resize(BIGINT_PAIRS * BIGINT_N, 0);
    var seed: u64 = 1311768467463790320;
    for p in BIGINT_PAIRS {
        let base = p * BIGINT_N;
        for i in BIGINT_N {
            let r = splitmix64_next(seed);
            bi_a[base + i] = (r & 4294967295) as! u32;
            bi_b[base + i] = (r >> 32) as! u32;
        }
    }
}

fn bench_bigint_mul_idiomatic(bi_a: const u32[:], bi_b: const u32[:]) -> u64 {
    var out: u32[>..] = [];
    out.resize(BIGINT_OUT, 0);
    var chk: u64 = 0;
    for p in BIGINT_PAIRS {
        let base = p * BIGINT_N;
        for k in BIGINT_OUT { out[k] = 0; }
        for i in BIGINT_N {
            let ai: u64 = bi_a[base + i];
            var carry: u64 = 0;
            for j in BIGINT_N {
                let prod = ai * bi_b[base + j] + out[i + j] + carry;
                out[i + j] = (prod & 4294967295) as! u32;
                carry = prod >> 32;
            }
            out[i + BIGINT_N] = carry as! u32;
        }
        var h: u64 = 0;
        for k in BIGINT_OUT {
            h = h * 6364136223846793005 + out[k] + 1;
        }
        chk ^= h + (p as! u64) * 11400714819323198485;
    }
    return chk;
}

checkfree fn bigint_mul64_opt(
    a: const u32[:], a_off: i64,
    b: const u32[:], b_off: i64,
    out: u32[:], out_off: i64,
    acc: u64[:]
) {
    if a_off < 0 || a_off + 64 > a.len || b_off < 0 || b_off + 64 > b.len || out_off < 0 || out_off + 128 > out.len || acc.len < 128 {
        return;
    }
    for k in 128 { acc[k] = 0; }
    for i in 64 {
        let ai: u64 = a[a_off + i];
        var hi_prev: u64 = 0;
        for j4 in 16 {
            let j = j4 * 4;
            let p0 = ai * b[b_off + j];
            let p1 = ai * b[b_off + j + 1];
            let p2 = ai * b[b_off + j + 2];
            let p3 = ai * b[b_off + j + 3];
            acc[i + j]     += hi_prev + (p0 & 4294967295);
            acc[i + j + 1] += (p0 >> 32) + (p1 & 4294967295);
            acc[i + j + 2] += (p1 >> 32) + (p2 & 4294967295);
            acc[i + j + 3] += (p2 >> 32) + (p3 & 4294967295);
            hi_prev = p3 >> 32;
        }
        acc[i + 64] += hi_prev;
    }
    var carry: u64 = 0;
    for k in 128 {
        let s = acc[k] + carry;
        out[out_off + k] = (s & 4294967295) as! u32;
        carry = s >> 32;
    }
}

checkfree fn bigint_karatsuba128_opt(
    a: const u32[:], a_off: i64,
    b: const u32[:], b_off: i64,
    out: u32[:], out_off: i64,
    sa: u32[:], sb: u32[:], p: u32[:], acc: u64[:]
) {
    if a_off < 0 || a_off + 128 > a.len || b_off < 0 || b_off + 128 > b.len || out_off < 0 || out_off + 256 > out.len || sa.len < 64 || sb.len < 64 || p.len < 128 || acc.len < 128 {
        return;
    }
    bigint_mul64_opt(a, a_off, b, b_off, out, out_off, acc);
    bigint_mul64_opt(a, a_off + 64, b, b_off + 64, out, out_off + 128, acc);

    var ca: u64 = 0;
    var cb: u64 = 0;
    for k in 64 {
        let sa_s = (a[a_off + k] as u64) + a[a_off + 64 + k] + ca;
        sa[k] = (sa_s & 4294967295) as! u32;
        ca = sa_s >> 32;
        let sb_s = (b[b_off + k] as u64) + b[b_off + 64 + k] + cb;
        sb[k] = (sb_s & 4294967295) as! u32;
        cb = sb_s >> 32;
    }

    bigint_mul64_opt(sa, 0, sb, 0, p, 0, acc);

    var p_hi = ca & cb;
    if ca != 0 {
        var c: u64 = 0;
        for k in 64 {
            let s = (p[64 + k] as u64) + sb[k] + c;
            p[64 + k] = (s & 4294967295) as! u32;
            c = s >> 32;
        }
        p_hi += c;
    }
    if cb != 0 {
        var c: u64 = 0;
        for k in 64 {
            let s = (p[64 + k] as u64) + sa[k] + c;
            p[64 + k] = (s & 4294967295) as! u32;
            c = s >> 32;
        }
        p_hi += c;
    }

    var borrow: u64 = 0;
    let two33: u64 = 8589934592;
    for k in 128 {
        let s = two33 + p[k] - out[out_off + k] - out[out_off + 128 + k] - borrow;
        p[k] = (s & 4294967295) as! u32;
        borrow = 2 - (s >> 32);
    }
    let z1_hi = p_hi - borrow;

    var carry: u64 = 0;
    for k in 128 {
        let s = (out[out_off + 64 + k] as u64) + p[k] + carry;
        out[out_off + 64 + k] = (s & 4294967295) as! u32;
        carry = s >> 32;
    }
    carry += z1_hi;
    var idx = 192;
    while carry != 0 && idx < 256 {
        let s = (out[out_off + idx] as u64) + carry;
        out[out_off + idx] = (s & 4294967295) as! u32;
        carry = s >> 32;
        idx += 1;
    }
}

checkfree fn bench_bigint_mul_optimized(
    bi_a: const u32[:], bi_b: const u32[:],
    out: u32[:],
    sa256: u32[:], sb256: u32[:], p256: u32[:],
    sa128: u32[:], sb128: u32[:], p128: u32[:],
    acc: u64[:]
) -> u64 {
    if bi_a.len < 8192 || bi_b.len < 8192 || out.len < 512 || sa256.len < 128 || sb256.len < 128 || p256.len < 256 || sa128.len < 64 || sb128.len < 64 || p128.len < 128 || acc.len < 128 {
        return 0;
    }
    var chk: u64 = 0;
    let two33: u64 = 8589934592;
    for pair in 32 {
        let base = pair * 256;
        bigint_karatsuba128_opt(bi_a, base, bi_b, base, out, 0, sa128, sb128, p128, acc);
        bigint_karatsuba128_opt(bi_a, base + 128, bi_b, base + 128, out, 256, sa128, sb128, p128, acc);

        var ca: u64 = 0;
        var cb: u64 = 0;
        for k in 128 {
            let sa_s = (bi_a[base + k] as u64) + bi_a[base + 128 + k] + ca;
            sa256[k] = (sa_s & 4294967295) as! u32;
            ca = sa_s >> 32;
            let sb_s = (bi_b[base + k] as u64) + bi_b[base + 128 + k] + cb;
            sb256[k] = (sb_s & 4294967295) as! u32;
            cb = sb_s >> 32;
        }

        bigint_karatsuba128_opt(sa256, 0, sb256, 0, p256, 0, sa128, sb128, p128, acc);

        var p_hi = ca & cb;
        if ca != 0 {
            var c: u64 = 0;
            for k in 128 {
                let s = (p256[128 + k] as u64) + sb256[k] + c;
                p256[128 + k] = (s & 4294967295) as! u32;
                c = s >> 32;
            }
            p_hi += c;
        }
        if cb != 0 {
            var c: u64 = 0;
            for k in 128 {
                let s = (p256[128 + k] as u64) + sa256[k] + c;
                p256[128 + k] = (s & 4294967295) as! u32;
                c = s >> 32;
            }
            p_hi += c;
        }

        var borrow: u64 = 0;
        for k in 256 {
            let s = two33 + p256[k] - out[k] - out[256 + k] - borrow;
            p256[k] = (s & 4294967295) as! u32;
            borrow = 2 - (s >> 32);
        }
        let z1_hi = p_hi - borrow;

        var carry: u64 = 0;
        for k in 256 {
            let s = (out[128 + k] as u64) + p256[k] + carry;
            out[128 + k] = (s & 4294967295) as! u32;
            carry = s >> 32;
        }
        carry += z1_hi;
        var idx = 384;
        while carry != 0 && idx < 512 {
            let s = (out[idx] as u64) + carry;
            out[idx] = (s & 4294967295) as! u32;
            carry = s >> 32;
            idx += 1;
        }

        var h: u64 = 0;
        for k in 512 {
            h = h * 6364136223846793005 + out[k] + 1;
        }
        chk ^= h + (pair as! u64) * 11400714819323198485;
    }
    return chk;
}

// ============================================================================
// 2. Conway's Game of Life (256x256 toroidal grid x 100 generations)
// ============================================================================
let GOL_W = 256;
let GOL_H = 256;
let GOL_CELLS = 65536;
let GOL_WORDS = 1024;
let GOL_GENS = 100;

fn gol_init(init_bytes: u8[>..]&, init_bits: u64[>..]&) {
    init_bytes.resize(GOL_CELLS, 0);
    init_bits.resize(GOL_WORDS, 0);
    var seed: u64 = 16045690984503098046;
    for y in GOL_H {
        for w in 4 {
            let r0 = splitmix64_next(seed);
            let r1 = splitmix64_next(seed);
            let word = r0 & r1;
            init_bits[y * 4 + w] = word;
            let base = y * GOL_W + w * 64;
            for b in 64 {
                init_bytes[base + b] = ((word >> (b as! u64)) & 1) as! u8;
            }
        }
    }
}

fn bench_game_of_life_idiomatic(init_bytes: const u8[:]) -> u64 {
    var cur: u8[>..] = [];
    var nxt: u8[>..] = [];
    cur.resize(GOL_CELLS, 0);
    nxt.resize(GOL_CELLS, 0);
    for i in GOL_CELLS { cur[i] = init_bytes[i]; }

    for half in 50 {
        for y in GOL_H {
            let ym = ((y + 255) & 255) << 8;
            let yc = y << 8;
            let yp = ((y + 1) & 255) << 8;
            for x in GOL_W {
                let xm = (x + 255) & 255;
                let xp = (x + 1) & 255;
                let n = (cur[ym + xm] as u32) + cur[ym + x] + cur[ym + xp]
                      + cur[yc + xm]                        + cur[yc + xp]
                      + cur[yp + xm] + cur[yp + x] + cur[yp + xp];
                let alive = cur[yc + x];
                if n == 3 || (n == 2 && alive != 0) { nxt[yc + x] = 1; } else { nxt[yc + x] = 0; }
            }
        }
        for y in GOL_H {
            let ym = ((y + 255) & 255) << 8;
            let yc = y << 8;
            let yp = ((y + 1) & 255) << 8;
            for x in GOL_W {
                let xm = (x + 255) & 255;
                let xp = (x + 1) & 255;
                let n = (nxt[ym + xm] as u32) + nxt[ym + x] + nxt[ym + xp]
                      + nxt[yc + xm]                        + nxt[yc + xp]
                      + nxt[yp + xm] + nxt[yp + x] + nxt[yp + xp];
                let alive = nxt[yc + x];
                if n == 3 || (n == 2 && alive != 0) { cur[yc + x] = 1; } else { cur[yc + x] = 0; }
            }
        }
    }

    var live: u64 = 0;
    var pos_hash: u64 = 0;
    for idx in GOL_CELLS {
        if cur[idx] != 0 {
            live += 1;
            pos_hash += (idx as! u64) * 2654435761 + 1;
        }
    }
    return (live << 32) ^ pos_hash;
}

checkfree inline fn gol_swar_word(
    tl: u64, tc: u64, tr: u64,
    ml: u64, c: u64, mr: u64,
    bl: u64, bc: u64, br: u64
) -> u64 {
    let t0 = tl ^ tc;
    let a0 = t0 ^ tr;
    let a1 = (tl & tc) | (t0 & tr);

    let t1 = bl ^ bc;
    let b0 = t1 ^ br;
    let b1 = (bl & bc) | (t1 & br);

    let m0 = ml ^ mr;
    let m1 = ml & mr;

    let t2 = a0 ^ b0;
    let s0 = t2 ^ m0;
    let c1 = (a0 & b0) | (t2 & m0);

    let t3 = a1 ^ b1;
    let d1 = t3 ^ m1;
    let d2 = (a1 & b1) | (t3 & m1);

    let s1 = d1 ^ c1;
    let e2 = d1 & c1;

    return ~(d2 | e2) & s1 & (s0 | c);
}

checkfree fn gol_swar_step(cur: const u64[:], nxt: u64[:]) {
    if cur.len < 1024 || nxt.len < 1024 { return; }
    var t0 = cur[1020];
    var t1 = cur[1021];
    var t2 = cur[1022];
    var t3 = cur[1023];

    var m0 = cur[0];
    var m1 = cur[1];
    var m2 = cur[2];
    var m3 = cur[3];

    for y in 256 {
        let yb = ((y + 1) & 255) * 4;
        let b0 = cur[yb];
        let b1 = cur[yb + 1];
        let b2 = cur[yb + 2];
        let b3 = cur[yb + 3];

        let yc = y * 4;
        nxt[yc] = gol_swar_word(
            (t0 << 1) | (t3 >> 63), t0, (t0 >> 1) | (t1 << 63),
            (m0 << 1) | (m3 >> 63), m0, (m0 >> 1) | (m1 << 63),
            (b0 << 1) | (b3 >> 63), b0, (b0 >> 1) | (b1 << 63));
        nxt[yc + 1] = gol_swar_word(
            (t1 << 1) | (t0 >> 63), t1, (t1 >> 1) | (t2 << 63),
            (m1 << 1) | (m0 >> 63), m1, (m1 >> 1) | (m2 << 63),
            (b1 << 1) | (b0 >> 63), b1, (b1 >> 1) | (b2 << 63));
        nxt[yc + 2] = gol_swar_word(
            (t2 << 1) | (t1 >> 63), t2, (t2 >> 1) | (t3 << 63),
            (m2 << 1) | (m1 >> 63), m2, (m2 >> 1) | (m3 << 63),
            (b2 << 1) | (b1 >> 63), b2, (b2 >> 1) | (b3 << 63));
        nxt[yc + 3] = gol_swar_word(
            (t3 << 1) | (t2 >> 63), t3, (t3 >> 1) | (t0 << 63),
            (m3 << 1) | (m2 >> 63), m3, (m3 >> 1) | (m0 << 63),
            (b3 << 1) | (b2 >> 63), b3, (b3 >> 1) | (b0 << 63));

        t0 = m0; t1 = m1; t2 = m2; t3 = m3;
        m0 = b0; m1 = b1; m2 = b2; m3 = b3;
    }
}

checkfree fn bench_game_of_life_optimized(init_bits: const u64[:], cur: u64[:], nxt: u64[:]) -> u64 {
    if init_bits.len < 1024 || cur.len < 1024 || nxt.len < 1024 { return 0; }
    for i in 1024 { cur[i] = init_bits[i]; }
    for half in 50 {
        gol_swar_step(cur, nxt);
        gol_swar_step(nxt, cur);
    }

    var live: u64 = 0;
    var pos_hash: u64 = 0;
    for wi in 1024 {
        var w = cur[wi];
        var idx = (wi as! u64) << 6;
        while w != 0 {
            if (w & 1) != 0 {
                live += 1;
                pos_hash += idx * 2654435761 + 1;
            }
            w >>= 1;
            idx += 1;
        }
    }
    return (live << 32) ^ pos_hash;
}

// ============================================================================
// 3. CSR Sparse Matrix-Vector Multiplication (16384x16384, 16 nnz/row, 20 iters)
// ============================================================================
let SPMV_N = 16384;
let SPMV_ROW_NNZ = 16;
let SPMV_NNZ = 262144;
let SPMV_ITERS = 20;
let SPMV_X_LEN = 16404;

fn spmv_init(rp: u32[>..]&, cols: u32[>..]&, vals: f64[>..]&, x: f64[>..]&) {
    rp.resize(SPMV_N + 1, 0);
    cols.resize(SPMV_NNZ, 0);
    vals.resize(SPMV_NNZ, 0.0);
    x.resize(SPMV_X_LEN, 0.0);
    var seed: u64 = 6149008513670862456;
    for r in (SPMV_N + 1) {
        rp[r] = (r * SPMV_ROW_NNZ) as! u32;
    }
    for r in SPMV_N {
        let base = r * SPMV_ROW_NNZ;
        for s in SPMV_ROW_NNZ {
            let h = splitmix64_next(seed);
            var col: u32 = 0;
            if s < 8 {
                col = (((r as! u32) + ((h & 255) as! u32) + 16256) & 16383);
            } else {
                col = (h & 16383) as! u32;
            }
            cols[base + s] = col;
            vals[base + s] = (((h >> 16) & 31) as! u32) as f64 - 15.5;
        }
    }
    for i in SPMV_X_LEN {
        x[i] = ((i & 15) + 1) as f64 * 0.0625;
    }
}

fn bench_sparse_spmv_idiomatic(
    rp: const u32[:], cols: const u32[:], vals: const f64[:], x: const f64[:]
) -> u64 {
    var y: f64[>..] = [];
    y.resize(SPMV_N, 0.0);
    for iter in SPMV_ITERS {
        for r in SPMV_N {
            let start = rp[r] as i64;
            let end = rp[r + 1] as i64;
            var sum = 0.0;
            for k in start..end {
                sum += vals[k] * x[(cols[k] as i64) + iter];
            }
            y[r] += sum;
        }
    }
    var chk: u64 = 0;
    for r in SPMV_N {
        let iv = (y[r] * 32.0 + 1048576.0) as! u64;
        chk = (chk ^ iv) * 11400714819323198485 + (r as! u64);
    }
    return chk;
}

checkfree simd fn bench_sparse_spmv_optimized(
    rp: const u32[:], cols: const u32[:], vals: const f64[:], x: const f64[:], y: f64[:]
) -> u64 {
    if rp.len < 16385 || cols.len < 262144 || vals.len < 262144 || x.len < 16404 || y.len < 16384 {
        return 0;
    }
    for r in 16384 { y[r] = 0.0; }
    for it4 in 5 {
        let iter = it4 * 4;
        for r in 16384 {
            var k = rp[r] as i64;
            var end = rp[r + 1] as i64;
            if k < 0 { k = 0; }
            if end > 262144 { end = 262144; }
            var a0 = 0.0; var a1 = 0.0; var a2 = 0.0; var a3 = 0.0;
            var b0 = 0.0; var b1 = 0.0; var b2 = 0.0; var b3 = 0.0;
            while k + 1 < end {
                let v0 = vals[k];
                let col0 = (cols[k] as! i64) & 16383;
                let c0 = col0 + iter;
                a0 += v0 * x[c0];
                a1 += v0 * x[c0 + 1];
                a2 += v0 * x[c0 + 2];
                a3 += v0 * x[c0 + 3];

                let v1 = vals[k + 1];
                let col1 = (cols[k + 1] as! i64) & 16383;
                let c1 = col1 + iter;
                b0 += v1 * x[c1];
                b1 += v1 * x[c1 + 1];
                b2 += v1 * x[c1 + 2];
                b3 += v1 * x[c1 + 3];
                k += 2;
            }
            while k < end {
                let v0 = vals[k];
                let col0 = (cols[k] as! i64) & 16383;
                let c0 = col0 + iter;
                a0 += v0 * x[c0];
                a1 += v0 * x[c0 + 1];
                a2 += v0 * x[c0 + 2];
                a3 += v0 * x[c0 + 3];
                k += 1;
            }
            y[r] += ((a0 + b0) + (a1 + b1)) + ((a2 + b2) + (a3 + b3));
        }
    }
    var chk: u64 = 0;
    for r in 16384 {
        let iv = (y[r] * 32.0 + 1048576.0) as! u64;
        chk = (chk ^ iv) * 11400714819323198485 + (r as! u64);
    }
    return chk;
}

// ============================================================================
// 4. Bloom Filter (131072 bits = 2048 u64, K=4, 16384 inserts, 200000 queries)
// ============================================================================
let BLOOM_WORDS = 2048;
let BLOOM_MASK: u64 = 131071;
let BLOOM_INSERTS = 16384;
let BLOOM_QUERIES = 200000;

checkfree inline fn bloom_mix(x: u64) -> u64 {
    var z = x;
    z = (z ^ (z >> 30)) * 13787848793156543929;
    z = (z ^ (z >> 27)) * 10723151780598845931;
    return z ^ (z >> 31);
}

fn bloom_init(ins: u64[>..]&, qry: u64[>..]&) {
    ins.resize(BLOOM_INSERTS, 0);
    qry.resize(BLOOM_QUERIES, 0);
    var seed: u64 = 8608499333015906986;
    for i in BLOOM_INSERTS {
        ins[i] = splitmix64_next(seed);
    }
    for i in BLOOM_QUERIES {
        let r = splitmix64_next(seed);
        if (i & 3) == 0 {
            qry[i] = ins[(r & 16383) as! i64];
        } else {
            qry[i] = r;
        }
    }
}

fn bench_bloom_filter_idiomatic(ins: const u64[:], qry: const u64[:]) -> u64 {
    var bits: u64[>..] = [];
    bits.resize(BLOOM_WORDS, 0);
    for i in BLOOM_INSERTS {
        let key = ins[i];
        let h1 = bloom_mix(key);
        let h2 = bloom_mix(key ^ 11400714819323198485) | 1;
        for j in 4 {
            let pos = (h1 + (j as! u64) * h2) & BLOOM_MASK;
            bits[(pos >> 6) as! i64] |= (1 as u64) << (pos & 63);
        }
    }

    var hits: u64 = 0;
    var hit_hash: u64 = 0;
    for q in BLOOM_QUERIES {
        let key = qry[q];
        let h1 = bloom_mix(key);
        let h2 = bloom_mix(key ^ 11400714819323198485) | 1;
        var found = true;
        for j in 4 {
            let pos = (h1 + (j as! u64) * h2) & BLOOM_MASK;
            if ((bits[(pos >> 6) as! i64] >> (pos & 63)) & 1) == 0 {
                found = false;
                break;
            }
        }
        if found {
            hits += 1;
            hit_hash += (q as! u64) * 2654435761 + 1;
        }
    }
    return (hits << 32) ^ hit_hash;
}

checkfree fn bench_bloom_filter_optimized(ins: const u64[:], qry: const u64[:], bits: u64[:]) -> u64 {
    if ins.len < 16384 || qry.len < 200000 || bits.len < 2048 { return 0; }
    for i in 2048 { bits[i] = 0; }
    for i in 16384 {
        let key = ins[i];
        let a = bloom_mix(key) & 131071;
        let b = (bloom_mix(key ^ 11400714819323198485) | 1) & 131071;
        let p0 = a;
        let p1 = (p0 + b) & 131071;
        let p2 = (p1 + b) & 131071;
        let p3 = (p2 + b) & 131071;
        bits[((p0 >> 6) & 2047) as! i64] |= (1 as u64) << (p0 & 63);
        bits[((p1 >> 6) & 2047) as! i64] |= (1 as u64) << (p1 & 63);
        bits[((p2 >> 6) & 2047) as! i64] |= (1 as u64) << (p2 & 63);
        bits[((p3 >> 6) & 2047) as! i64] |= (1 as u64) << (p3 & 63);
    }

    var hits: u64 = 0;
    var hit_hash: u64 = 0;
    var q = 0;
    while q + 3 < 200000 {
        let k0 = qry[q];
        let k1 = qry[q + 1];
        let k2 = qry[q + 2];
        let k3 = qry[q + 3];

        let a0 = bloom_mix(k0) & 131071;
        let b0 = (bloom_mix(k0 ^ 11400714819323198485) | 1) & 131071;
        let a1 = bloom_mix(k1) & 131071;
        let b1 = (bloom_mix(k1 ^ 11400714819323198485) | 1) & 131071;
        let a2 = bloom_mix(k2) & 131071;
        let b2 = (bloom_mix(k2 ^ 11400714819323198485) | 1) & 131071;
        let a3 = bloom_mix(k3) & 131071;
        let b3 = (bloom_mix(k3 ^ 11400714819323198485) | 1) & 131071;

        let p00 = a0; let p01 = (a0 + b0) & 131071; let p02 = (p01 + b0) & 131071; let p03 = (p02 + b0) & 131071;
        let p10 = a1; let p11 = (a1 + b1) & 131071; let p12 = (p11 + b1) & 131071; let p13 = (p12 + b1) & 131071;
        let p20 = a2; let p21 = (a2 + b2) & 131071; let p22 = (p21 + b2) & 131071; let p23 = (p22 + b2) & 131071;
        let p30 = a3; let p31 = (a3 + b3) & 131071; let p32 = (p31 + b3) & 131071; let p33 = (p32 + b3) & 131071;

        let ok0 = ((bits[((p00 >> 6) & 2047) as! i64] >> (p00 & 63))
                 & (bits[((p01 >> 6) & 2047) as! i64] >> (p01 & 63))
                 & (bits[((p02 >> 6) & 2047) as! i64] >> (p02 & 63))
                 & (bits[((p03 >> 6) & 2047) as! i64] >> (p03 & 63))) & 1;
        let ok1 = ((bits[((p10 >> 6) & 2047) as! i64] >> (p10 & 63))
                 & (bits[((p11 >> 6) & 2047) as! i64] >> (p11 & 63))
                 & (bits[((p12 >> 6) & 2047) as! i64] >> (p12 & 63))
                 & (bits[((p13 >> 6) & 2047) as! i64] >> (p13 & 63))) & 1;
        let ok2 = ((bits[((p20 >> 6) & 2047) as! i64] >> (p20 & 63))
                 & (bits[((p21 >> 6) & 2047) as! i64] >> (p21 & 63))
                 & (bits[((p22 >> 6) & 2047) as! i64] >> (p22 & 63))
                 & (bits[((p23 >> 6) & 2047) as! i64] >> (p23 & 63))) & 1;
        let ok3 = ((bits[((p30 >> 6) & 2047) as! i64] >> (p30 & 63))
                 & (bits[((p31 >> 6) & 2047) as! i64] >> (p31 & 63))
                 & (bits[((p32 >> 6) & 2047) as! i64] >> (p32 & 63))
                 & (bits[((p33 >> 6) & 2047) as! i64] >> (p33 & 63))) & 1;

        hits += ok0 + ok1 + ok2 + ok3;
        let q64 = q as! u64;
        hit_hash += ok0 * (q64 * 2654435761 + 1)
                  + ok1 * ((q64 + 1) * 2654435761 + 1)
                  + ok2 * ((q64 + 2) * 2654435761 + 1)
                  + ok3 * ((q64 + 3) * 2654435761 + 1);
        q += 4;
    }
    return (hits << 32) ^ hit_hash;
}

fn dispatch_case(
    id: i64,
    bi_a: const u32[:], bi_b: const u32[:], bi_out: u32[:],
    sa256: u32[:], sb256: u32[:], p256: u32[:],
    sa128: u32[:], sb128: u32[:], p128: u32[:], bi_acc: u64[:],
    gol_bytes: const u8[:], gol_bits: const u64[:], gol_a: u64[:], gol_b: u64[:],
    spmv_rp: const u32[:], spmv_cols: const u32[:], spmv_vals: const f64[:], spmv_x: const f64[:], spmv_y: f64[:],
    bf_ins: const u64[:], bf_qry: const u64[:], bf_bits: u64[:]
) -> u64 {
    if id == 0 { return bench_bigint_mul_idiomatic(bi_a, bi_b); }
    else if id == 1 { return bench_bigint_mul_optimized(bi_a, bi_b, bi_out, sa256, sb256, p256, sa128, sb128, p128, bi_acc); }
    else if id == 2 { return bench_game_of_life_idiomatic(gol_bytes); }
    else if id == 3 { return bench_game_of_life_optimized(gol_bits, gol_a, gol_b); }
    else if id == 4 { return bench_sparse_spmv_idiomatic(spmv_rp, spmv_cols, spmv_vals, spmv_x); }
    else if id == 5 { return bench_sparse_spmv_optimized(spmv_rp, spmv_cols, spmv_vals, spmv_x, spmv_y); }
    else if id == 6 { return bench_bloom_filter_idiomatic(bf_ins, bf_qry); }
    else { return bench_bloom_filter_optimized(bf_ins, bf_qry, bf_bits); }
}

fn run_case(
    name: const u8[:], variant: const u8[:], id: i64,
    bi_a: const u32[:], bi_b: const u32[:], bi_out: u32[:],
    sa256: u32[:], sb256: u32[:], p256: u32[:],
    sa128: u32[:], sb128: u32[:], p128: u32[:], bi_acc: u64[:],
    gol_bytes: const u8[:], gol_bits: const u64[:], gol_a: u64[:], gol_b: u64[:],
    spmv_rp: const u32[:], spmv_cols: const u32[:], spmv_vals: const f64[:], spmv_x: const f64[:], spmv_y: f64[:],
    bf_ins: const u64[:], bf_qry: const u64[:], bf_bits: u64[:]
) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;

    let t0 = clock_ns();
    var chk = bench_black_box(dispatch_case(
        id, bi_a, bi_b, bi_out, sa256, sb256, p256, sa128, sb128, p128, bi_acc,
        gol_bytes, gol_bits, gol_a, gol_b, spmv_rp, spmv_cols, spmv_vals, spmv_x, spmv_y,
        bf_ins, bf_qry, bf_bits));
    var dt = clock_ns() - t0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }

    for w in 2 {
        chk = bench_black_box(dispatch_case(
            id, bi_a, bi_b, bi_out, sa256, sb256, p256, sa128, sb128, p128, bi_acc,
            gol_bytes, gol_bits, gol_a, gol_b, spmv_rp, spmv_cols, spmv_vals, spmv_x, spmv_y,
            bf_ins, bf_qry, bf_bits));
    }

    var samples: u64[>..] = [];
    for s in num_samples {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            acc = bench_black_box(dispatch_case(
                id, bi_a, bi_b, bi_out, sa256, sb256, p256, sa128, sb128, p128, bi_acc,
                gol_bytes, gol_bits, gol_a, gol_b, spmv_rp, spmv_cols, spmv_vals, spmv_x, spmv_y,
                bf_ins, bf_qry, bf_bits));
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report(name, variant, chk, batch, samples);
}

fn main() {
    var bi_a: u32[>..] = [];
    var bi_b: u32[>..] = [];
    bigint_init(bi_a, bi_b);
    var bi_out: u32[>..] = []; bi_out.resize(BIGINT_OUT, 0);
    var sa256: u32[>..] = []; sa256.resize(128, 0);
    var sb256: u32[>..] = []; sb256.resize(128, 0);
    var p256: u32[>..] = []; p256.resize(256, 0);
    var sa128: u32[>..] = []; sa128.resize(64, 0);
    var sb128: u32[>..] = []; sb128.resize(64, 0);
    var p128: u32[>..] = []; p128.resize(128, 0);
    var bi_acc: u64[>..] = []; bi_acc.resize(128, 0);

    var gol_bytes: u8[>..] = [];
    var gol_bits: u64[>..] = [];
    gol_init(gol_bytes, gol_bits);
    var gol_a: u64[>..] = []; gol_a.resize(GOL_WORDS, 0);
    var gol_b: u64[>..] = []; gol_b.resize(GOL_WORDS, 0);

    var spmv_rp: u32[>..] = [];
    var spmv_cols: u32[>..] = [];
    var spmv_vals: f64[>..] = [];
    var spmv_x: f64[>..] = [];
    spmv_init(spmv_rp, spmv_cols, spmv_vals, spmv_x);
    var spmv_y: f64[>..] = []; spmv_y.resize(SPMV_N, 0.0);

    var bf_ins: u64[>..] = [];
    var bf_qry: u64[>..] = [];
    bloom_init(bf_ins, bf_qry);
    var bf_bits: u64[>..] = []; bf_bits.resize(BLOOM_WORDS, 0);

    run_case("bigint_mul", "idiomatic", 0, bi_a, bi_b, bi_out, sa256, sb256, p256, sa128, sb128, p128, bi_acc, gol_bytes, gol_bits, gol_a, gol_b, spmv_rp, spmv_cols, spmv_vals, spmv_x, spmv_y, bf_ins, bf_qry, bf_bits);
    run_case("bigint_mul", "optimized", 1, bi_a, bi_b, bi_out, sa256, sb256, p256, sa128, sb128, p128, bi_acc, gol_bytes, gol_bits, gol_a, gol_b, spmv_rp, spmv_cols, spmv_vals, spmv_x, spmv_y, bf_ins, bf_qry, bf_bits);
    run_case("game_of_life", "idiomatic", 2, bi_a, bi_b, bi_out, sa256, sb256, p256, sa128, sb128, p128, bi_acc, gol_bytes, gol_bits, gol_a, gol_b, spmv_rp, spmv_cols, spmv_vals, spmv_x, spmv_y, bf_ins, bf_qry, bf_bits);
    run_case("game_of_life", "optimized", 3, bi_a, bi_b, bi_out, sa256, sb256, p256, sa128, sb128, p128, bi_acc, gol_bytes, gol_bits, gol_a, gol_b, spmv_rp, spmv_cols, spmv_vals, spmv_x, spmv_y, bf_ins, bf_qry, bf_bits);
    run_case("sparse_spmv", "idiomatic", 4, bi_a, bi_b, bi_out, sa256, sb256, p256, sa128, sb128, p128, bi_acc, gol_bytes, gol_bits, gol_a, gol_b, spmv_rp, spmv_cols, spmv_vals, spmv_x, spmv_y, bf_ins, bf_qry, bf_bits);
    run_case("sparse_spmv", "optimized", 5, bi_a, bi_b, bi_out, sa256, sb256, p256, sa128, sb128, p128, bi_acc, gol_bytes, gol_bits, gol_a, gol_b, spmv_rp, spmv_cols, spmv_vals, spmv_x, spmv_y, bf_ins, bf_qry, bf_bits);
    run_case("bloom_filter", "idiomatic", 6, bi_a, bi_b, bi_out, sa256, sb256, p256, sa128, sb128, p128, bi_acc, gol_bytes, gol_bits, gol_a, gol_b, spmv_rp, spmv_cols, spmv_vals, spmv_x, spmv_y, bf_ins, bf_qry, bf_bits);
    run_case("bloom_filter", "optimized", 7, bi_a, bi_b, bi_out, sa256, sb256, p256, sa128, sb128, p128, bi_acc, gol_bytes, gol_bits, gol_a, gol_b, spmv_rp, spmv_cols, spmv_vals, spmv_x, spmv_y, bf_ins, bf_qry, bf_bits);
}

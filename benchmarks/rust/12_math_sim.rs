#[path = "bench_common.rs"]
mod bench_common;
use bench_common::{bench_run, splitmix64_next};

// Suite 12: Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters
// 1. bigint_mul   (256x256-limb u32 -> 512-limb product x 32 pairs: schoolbook vs 2-level Karatsuba + 4x delayed-carry 64x64)
// 2. game_of_life (256x256 toroidal grid x 100 gens: byte-per-cell vs 64-bit SWAR full-adder)
// 3. sparse_spmv  (16384x16384 CSR, 16 nnz/row, 20 iters, exact dyadic f64: scalar vs 4-pass AVX2 blocked CSR)
// 4. bloom_filter (131072 bits, K=4 double-hash, 16384 inserts + 200000 queries: scalar early-exit vs 4-wide batched branchless)

// ============================================================================
// 1. BigInt Multiplication (256-limb x 256-limb u32 -> 512-limb, 32 pairs)
// ============================================================================
const BIGINT_N: usize = 256;
const BIGINT_OUT: usize = 512;
const BIGINT_PAIRS: usize = 32;

struct BigIntWork {
    out: [u32; BIGINT_OUT],
    sa256: [u32; 128],
    sb256: [u32; 128],
    p256: [u32; 256],
    sa128: [u32; 64],
    sb128: [u32; 64],
    p128: [u32; 128],
    acc: [u64; 128],
}

fn bigint_make() -> (Vec<u32>, Vec<u32>) {
    let mut a = vec![0u32; BIGINT_PAIRS * BIGINT_N];
    let mut b = vec![0u32; BIGINT_PAIRS * BIGINT_N];
    let mut seed = 0x123456789abcdef0u64;
    for p in 0..BIGINT_PAIRS {
        let base = p * BIGINT_N;
        for i in 0..BIGINT_N {
            let r = splitmix64_next(&mut seed);
            a[base + i] = (r & 0xFFFF_FFFF) as u32;
            b[base + i] = (r >> 32) as u32;
        }
    }
    (a, b)
}

fn bench_bigint_mul_idiomatic(bi_a: &[u32], bi_b: &[u32]) -> u64 {
    let mut out = vec![0u32; BIGINT_OUT];
    let mut chk = 0u64;
    for p in 0..BIGINT_PAIRS {
        let a = &bi_a[p * BIGINT_N..(p + 1) * BIGINT_N];
        let b = &bi_b[p * BIGINT_N..(p + 1) * BIGINT_N];
        out.fill(0);
        for i in 0..BIGINT_N {
            let ai = a[i] as u64;
            let mut carry = 0u64;
            for j in 0..BIGINT_N {
                let prod = ai * (b[j] as u64) + (out[i + j] as u64) + carry;
                out[i + j] = prod as u32;
                carry = prod >> 32;
            }
            out[i + BIGINT_N] = carry as u32;
        }
        let mut h = 0u64;
        for k in 0..BIGINT_OUT {
            h = h.wrapping_mul(6364136223846793005).wrapping_add(out[k] as u64).wrapping_add(1);
        }
        chk ^= h.wrapping_add((p as u64).wrapping_mul(0x9e3779b97f4a7c15));
    }
    chk
}

#[inline(always)]
fn bigint_mul64_opt(a: &[u32], b: &[u32], out: &mut [u32], acc: &mut [u64; 128]) {
    acc.fill(0);
    unsafe {
        let ap = a.as_ptr();
        let bp = b.as_ptr();
        let op = out.as_mut_ptr();
        let accp = acc.as_mut_ptr();
        for i in 0..64usize {
            let ai = *ap.add(i) as u64;
            let mut hi_prev = 0u64;
            let row = accp.add(i);
            let mut j = 0usize;
            while j < 64 {
                let p0 = ai * (*bp.add(j) as u64);
                let p1 = ai * (*bp.add(j + 1) as u64);
                let p2 = ai * (*bp.add(j + 2) as u64);
                let p3 = ai * (*bp.add(j + 3) as u64);
                *row.add(j) += hi_prev + (p0 & 0xFFFF_FFFF);
                *row.add(j + 1) += (p0 >> 32) + (p1 & 0xFFFF_FFFF);
                *row.add(j + 2) += (p1 >> 32) + (p2 & 0xFFFF_FFFF);
                *row.add(j + 3) += (p2 >> 32) + (p3 & 0xFFFF_FFFF);
                hi_prev = p3 >> 32;
                j += 4;
            }
            *row.add(64) += hi_prev;
        }
        let mut carry = 0u64;
        for k in 0..128usize {
            let s = *accp.add(k) + carry;
            *op.add(k) = s as u32;
            carry = s >> 32;
        }
    }
}

#[inline(always)]
fn bigint_karatsuba128_opt(
    a: &[u32],
    b: &[u32],
    out: &mut [u32],
    sa: &mut [u32; 64],
    sb: &mut [u32; 64],
    p: &mut [u32; 128],
    acc: &mut [u64; 128],
) {
    bigint_mul64_opt(&a[0..64], &b[0..64], &mut out[0..128], acc);
    bigint_mul64_opt(&a[64..128], &b[64..128], &mut out[128..256], acc);

    let mut ca = 0u64;
    let mut cb = 0u64;
    for k in 0..64 {
        let sa_s = (a[k] as u64) + (a[64 + k] as u64) + ca;
        sa[k] = sa_s as u32;
        ca = sa_s >> 32;
        let sb_s = (b[k] as u64) + (b[64 + k] as u64) + cb;
        sb[k] = sb_s as u32;
        cb = sb_s >> 32;
    }

    bigint_mul64_opt(sa, sb, p, acc);

    let mut p_hi = ca & cb;
    if ca != 0 {
        let mut c = 0u64;
        for k in 0..64 {
            let s = (p[64 + k] as u64) + (sb[k] as u64) + c;
            p[64 + k] = s as u32;
            c = s >> 32;
        }
        p_hi += c;
    }
    if cb != 0 {
        let mut c = 0u64;
        for k in 0..64 {
            let s = (p[64 + k] as u64) + (sa[k] as u64) + c;
            p[64 + k] = s as u32;
            c = s >> 32;
        }
        p_hi += c;
    }

    let mut borrow = 0u64;
    for k in 0..128 {
        let s = 0x2_0000_0000u64 + (p[k] as u64) - (out[k] as u64) - (out[128 + k] as u64) - borrow;
        p[k] = s as u32;
        borrow = 2u64 - (s >> 32);
    }
    let z1_hi = p_hi - borrow;

    let mut carry = 0u64;
    for k in 0..128 {
        let s = (out[64 + k] as u64) + (p[k] as u64) + carry;
        out[64 + k] = s as u32;
        carry = s >> 32;
    }
    carry += z1_hi;
    let mut idx = 192usize;
    while carry != 0 && idx < 256 {
        let s = (out[idx] as u64) + carry;
        out[idx] = s as u32;
        carry = s >> 32;
        idx += 1;
    }
}

fn bigint_karatsuba256_opt(a: &[u32], b: &[u32], w: &mut BigIntWork) {
    bigint_karatsuba128_opt(&a[0..128], &b[0..128], &mut w.out[0..256], &mut w.sa128, &mut w.sb128, &mut w.p128, &mut w.acc);
    bigint_karatsuba128_opt(&a[128..256], &b[128..256], &mut w.out[256..512], &mut w.sa128, &mut w.sb128, &mut w.p128, &mut w.acc);

    let mut ca = 0u64;
    let mut cb = 0u64;
    for k in 0..128 {
        let sa_s = (a[k] as u64) + (a[128 + k] as u64) + ca;
        w.sa256[k] = sa_s as u32;
        ca = sa_s >> 32;
        let sb_s = (b[k] as u64) + (b[128 + k] as u64) + cb;
        w.sb256[k] = sb_s as u32;
        cb = sb_s >> 32;
    }

    bigint_karatsuba128_opt(&w.sa256, &w.sb256, &mut w.p256, &mut w.sa128, &mut w.sb128, &mut w.p128, &mut w.acc);

    let mut p_hi = ca & cb;
    if ca != 0 {
        let mut c = 0u64;
        for k in 0..128 {
            let s = (w.p256[128 + k] as u64) + (w.sb256[k] as u64) + c;
            w.p256[128 + k] = s as u32;
            c = s >> 32;
        }
        p_hi += c;
    }
    if cb != 0 {
        let mut c = 0u64;
        for k in 0..128 {
            let s = (w.p256[128 + k] as u64) + (w.sa256[k] as u64) + c;
            w.p256[128 + k] = s as u32;
            c = s >> 32;
        }
        p_hi += c;
    }

    let mut borrow = 0u64;
    for k in 0..256 {
        let s = 0x2_0000_0000u64 + (w.p256[k] as u64) - (w.out[k] as u64) - (w.out[256 + k] as u64) - borrow;
        w.p256[k] = s as u32;
        borrow = 2u64 - (s >> 32);
    }
    let z1_hi = p_hi - borrow;

    let mut carry = 0u64;
    for k in 0..256 {
        let s = (w.out[128 + k] as u64) + (w.p256[k] as u64) + carry;
        w.out[128 + k] = s as u32;
        carry = s >> 32;
    }
    carry += z1_hi;
    let mut idx = 384usize;
    while carry != 0 && idx < 512 {
        let s = (w.out[idx] as u64) + carry;
        w.out[idx] = s as u32;
        carry = s >> 32;
        idx += 1;
    }
}

fn bench_bigint_mul_optimized(bi_a: &[u32], bi_b: &[u32], w: &mut BigIntWork) -> u64 {
    let mut chk = 0u64;
    for p in 0..BIGINT_PAIRS {
        let a = &bi_a[p * BIGINT_N..(p + 1) * BIGINT_N];
        let b = &bi_b[p * BIGINT_N..(p + 1) * BIGINT_N];
        bigint_karatsuba256_opt(a, b, w);
        let mut h = 0u64;
        for k in 0..BIGINT_OUT {
            h = h.wrapping_mul(6364136223846793005).wrapping_add(w.out[k] as u64).wrapping_add(1);
        }
        chk ^= h.wrapping_add((p as u64).wrapping_mul(0x9e3779b97f4a7c15));
    }
    chk
}

// ============================================================================
// 2. Conway's Game of Life (256x256 toroidal grid x 100 generations)
// ============================================================================
const GOL_W: usize = 256;
const GOL_H: usize = 256;
const GOL_CELLS: usize = GOL_W * GOL_H;
const GOL_WORDS: usize = GOL_H * 4;
const GOL_GENS: usize = 100;

fn gol_make() -> (Vec<u8>, Vec<u64>) {
    let mut bytes = vec![0u8; GOL_CELLS];
    let mut bits = vec![0u64; GOL_WORDS];
    let mut seed = 0xdeadbeefcafebabeu64;
    for y in 0..GOL_H {
        for w in 0..4 {
            let r0 = splitmix64_next(&mut seed);
            let r1 = splitmix64_next(&mut seed);
            let word = r0 & r1;
            bits[y * 4 + w] = word;
            let base = y * GOL_W + w * 64;
            for b in 0..64 {
                bytes[base + b] = ((word >> b) & 1) as u8;
            }
        }
    }
    (bytes, bits)
}

fn bench_game_of_life_idiomatic(init_bytes: &[u8]) -> u64 {
    let mut cur = init_bytes.to_vec();
    let mut nxt = vec![0u8; GOL_CELLS];

    for _ in 0..GOL_GENS {
        for y in 0..GOL_H {
            let ym = (y.wrapping_sub(1) & 255) << 8;
            let yc = y << 8;
            let yp = ((y + 1) & 255) << 8;
            for x in 0..GOL_W {
                let xm = x.wrapping_sub(1) & 255;
                let xp = (x + 1) & 255;
                let n = cur[ym + xm] as u32 + cur[ym + x] as u32 + cur[ym + xp] as u32
                      + cur[yc + xm] as u32                      + cur[yc + xp] as u32
                      + cur[yp + xm] as u32 + cur[yp + x] as u32 + cur[yp + xp] as u32;
                let alive = cur[yc + x];
                nxt[yc + x] = ((n == 3) || (n == 2 && alive != 0)) as u8;
            }
        }
        std::mem::swap(&mut cur, &mut nxt);
    }

    let mut live = 0u64;
    let mut pos_hash = 0u64;
    for idx in 0..GOL_CELLS {
        if cur[idx] != 0 {
            live += 1;
            pos_hash = pos_hash.wrapping_add((idx as u64).wrapping_mul(2654435761).wrapping_add(1));
        }
    }
    (live << 32) ^ pos_hash
}

#[inline(always)]
fn gol_swar_word(
    tl: u64, tc: u64, tr: u64,
    ml: u64, c: u64,  mr: u64,
    bl: u64, bc: u64, br: u64,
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

    !(d2 | e2) & s1 & (s0 | c)
}

fn bench_game_of_life_optimized(init_bits: &[u64], buf_a: &mut [u64], buf_b: &mut [u64]) -> u64 {
    buf_a.copy_from_slice(init_bits);
    let mut cur: &mut [u64] = buf_a;
    let mut nxt: &mut [u64] = buf_b;

    unsafe {
        for _ in 0..GOL_GENS {
            let cp = cur.as_ptr();
            let np = nxt.as_mut_ptr();
            let mut t0 = *cp.add(255 * 4);
            let mut t1 = *cp.add(255 * 4 + 1);
            let mut t2 = *cp.add(255 * 4 + 2);
            let mut t3 = *cp.add(255 * 4 + 3);

            let mut m0 = *cp;
            let mut m1 = *cp.add(1);
            let mut m2 = *cp.add(2);
            let mut m3 = *cp.add(3);

            for y in 0..GOL_H {
                let yb = ((y + 1) & 255) * 4;
                let b0 = *cp.add(yb);
                let b1 = *cp.add(yb + 1);
                let b2 = *cp.add(yb + 2);
                let b3 = *cp.add(yb + 3);

                let yc = y * 4;
                *np.add(yc) = gol_swar_word(
                    (t0 << 1) | (t3 >> 63), t0, (t0 >> 1) | (t1 << 63),
                    (m0 << 1) | (m3 >> 63), m0, (m0 >> 1) | (m1 << 63),
                    (b0 << 1) | (b3 >> 63), b0, (b0 >> 1) | (b1 << 63),
                );
                *np.add(yc + 1) = gol_swar_word(
                    (t1 << 1) | (t0 >> 63), t1, (t1 >> 1) | (t2 << 63),
                    (m1 << 1) | (m0 >> 63), m1, (m1 >> 1) | (m2 << 63),
                    (b1 << 1) | (b0 >> 63), b1, (b1 >> 1) | (b2 << 63),
                );
                *np.add(yc + 2) = gol_swar_word(
                    (t2 << 1) | (t1 >> 63), t2, (t2 >> 1) | (t3 << 63),
                    (m2 << 1) | (m1 >> 63), m2, (m2 >> 1) | (m3 << 63),
                    (b2 << 1) | (b1 >> 63), b2, (b2 >> 1) | (b3 << 63),
                );
                *np.add(yc + 3) = gol_swar_word(
                    (t3 << 1) | (t2 >> 63), t3, (t3 >> 1) | (t0 << 63),
                    (m3 << 1) | (m2 >> 63), m3, (m3 >> 1) | (m0 << 63),
                    (b3 << 1) | (b2 >> 63), b3, (b3 >> 1) | (b0 << 63),
                );

                t0 = m0; t1 = m1; t2 = m2; t3 = m3;
                m0 = b0; m1 = b1; m2 = b2; m3 = b3;
            }
            std::mem::swap(&mut cur, &mut nxt);
        }
    }

    let mut live = 0u64;
    let mut pos_hash = 0u64;
    for wi in 0..GOL_WORDS {
        let mut w = cur[wi];
        let base = (wi as u64) << 6;
        while w != 0 {
            let b = w.trailing_zeros() as u64;
            let idx = base + b;
            live += 1;
            pos_hash = pos_hash.wrapping_add(idx.wrapping_mul(2654435761).wrapping_add(1));
            w &= w - 1;
        }
    }
    (live << 32) ^ pos_hash
}

// ============================================================================
// 3. CSR Sparse Matrix-Vector Multiplication (16384x16384, 16 nnz/row, 20 iters)
// ============================================================================
const SPMV_N: usize = 16384;
const SPMV_ROW_NNZ: usize = 16;
const SPMV_NNZ: usize = SPMV_N * SPMV_ROW_NNZ;
const SPMV_ITERS: usize = 20;
const SPMV_X_LEN: usize = SPMV_N + SPMV_ITERS;

fn spmv_make() -> (Vec<u32>, Vec<u32>, Vec<f64>, Vec<f64>) {
    let mut row_ptr = vec![0u32; SPMV_N + 1];
    let mut cols = vec![0u32; SPMV_NNZ];
    let mut vals = vec![0.0f64; SPMV_NNZ];
    let mut x = vec![0.0f64; SPMV_X_LEN];
    let mut seed = 0x5555aaaa12345678u64;
    for r in 0..=SPMV_N {
        row_ptr[r] = (r * SPMV_ROW_NNZ) as u32;
    }
    for r in 0..SPMV_N {
        let base = r * SPMV_ROW_NNZ;
        for s in 0..SPMV_ROW_NNZ {
            let h = splitmix64_next(&mut seed);
            let col = if s < 8 {
                ((r as u32) + ((h & 255) as u32) + 16256) & 16383
            } else {
                (h & 16383) as u32
            };
            cols[base + s] = col;
            vals[base + s] = (((h >> 16) & 31) as u32) as f64 - 15.5;
        }
    }
    for i in 0..SPMV_X_LEN {
        x[i] = ((i & 15) + 1) as f64 * 0.0625;
    }
    (row_ptr, cols, vals, x)
}

fn bench_sparse_spmv_idiomatic(row_ptr: &[u32], cols: &[u32], vals: &[f64], x: &[f64]) -> u64 {
    let mut y = vec![0.0f64; SPMV_N];
    for iter in 0..SPMV_ITERS {
        let xb = &x[iter..];
        for r in 0..SPMV_N {
            let start = row_ptr[r] as usize;
            let end = row_ptr[r + 1] as usize;
            let mut sum = 0.0f64;
            for k in start..end {
                sum += vals[k] * xb[cols[k] as usize];
            }
            y[r] += sum;
        }
    }
    let mut chk = 0u64;
    for r in 0..SPMV_N {
        let iv = (y[r] * 32.0 + 1048576.0) as i64 as u64;
        chk = (chk ^ iv).wrapping_mul(11400714819323198485).wrapping_add(r as u64);
    }
    chk
}

#[cfg(target_arch = "x86_64")]
fn bench_sparse_spmv_optimized(row_ptr: &[u32], cols: &[u32], vals: &[f64], x: &[f64], y: &mut [f64]) -> u64 {
    use std::arch::x86_64::*;

    y.fill(0.0);
    unsafe {
        let rpp = row_ptr.as_ptr();
        let cp = cols.as_ptr();
        let vp = vals.as_ptr();
        let xp = x.as_ptr();
        let yp = y.as_mut_ptr();

        let mut iter = 0usize;
        while iter < SPMV_ITERS {
            let xb = xp.add(iter);
            for r in 0..SPMV_N {
                let mut k = *rpp.add(r) as usize;
                let end = *rpp.add(r + 1) as usize;
                let mut acc0 = _mm256_setzero_pd();
                let mut acc1 = _mm256_setzero_pd();
                while k + 2 <= end {
                    let v0 = _mm256_broadcast_sd(&*vp.add(k));
                    let x0 = _mm256_loadu_pd(xb.add(*cp.add(k) as usize));
                    acc0 = _mm256_fmadd_pd(v0, x0, acc0);
                    let v1 = _mm256_broadcast_sd(&*vp.add(k + 1));
                    let x1 = _mm256_loadu_pd(xb.add(*cp.add(k + 1) as usize));
                    acc1 = _mm256_fmadd_pd(v1, x1, acc1);
                    k += 2;
                }
                while k < end {
                    let v0 = _mm256_broadcast_sd(&*vp.add(k));
                    let x0 = _mm256_loadu_pd(xb.add(*cp.add(k) as usize));
                    acc0 = _mm256_fmadd_pd(v0, x0, acc0);
                    k += 1;
                }
                acc0 = _mm256_add_pd(acc0, acc1);
                let lo = _mm256_castpd256_pd128(acc0);
                let hi = _mm256_extractf128_pd(acc0, 1);
                let s2 = _mm_add_pd(lo, hi);
                let sh = _mm_unpackhi_pd(s2, s2);
                *yp.add(r) += _mm_cvtsd_f64(_mm_add_sd(s2, sh));
            }
            iter += 4;
        }
    }
    let mut chk = 0u64;
    for r in 0..SPMV_N {
        let iv = (y[r] * 32.0 + 1048576.0) as i64 as u64;
        chk = (chk ^ iv).wrapping_mul(11400714819323198485).wrapping_add(r as u64);
    }
    chk
}

#[cfg(target_arch = "aarch64")]
fn bench_sparse_spmv_optimized(row_ptr: &[u32], cols: &[u32], vals: &[f64], x: &[f64], y: &mut [f64]) -> u64 {
    use std::arch::aarch64::*;

    y.fill(0.0);
    unsafe {
        let rpp = row_ptr.as_ptr();
        let cp = cols.as_ptr();
        let vp = vals.as_ptr();
        let xp = x.as_ptr();
        let yp = y.as_mut_ptr();

        let mut iter = 0usize;
        while iter < SPMV_ITERS {
            let xb = xp.add(iter);
            for r in 0..SPMV_N {
                let mut k = *rpp.add(r) as usize;
                let end = *rpp.add(r + 1) as usize;
                let mut acc0_lo = vdupq_n_f64(0.0);
                let mut acc0_hi = vdupq_n_f64(0.0);
                let mut acc1_lo = vdupq_n_f64(0.0);
                let mut acc1_hi = vdupq_n_f64(0.0);
                while k + 2 <= end {
                    let v0 = vdupq_n_f64(*vp.add(k));
                    let x0p = xb.add(*cp.add(k) as usize);
                    acc0_lo = vfmaq_f64(acc0_lo, v0, vld1q_f64(x0p));
                    acc0_hi = vfmaq_f64(acc0_hi, v0, vld1q_f64(x0p.add(2)));
                    let v1 = vdupq_n_f64(*vp.add(k + 1));
                    let x1p = xb.add(*cp.add(k + 1) as usize);
                    acc1_lo = vfmaq_f64(acc1_lo, v1, vld1q_f64(x1p));
                    acc1_hi = vfmaq_f64(acc1_hi, v1, vld1q_f64(x1p.add(2)));
                    k += 2;
                }
                while k < end {
                    let v0 = vdupq_n_f64(*vp.add(k));
                    let x0p = xb.add(*cp.add(k) as usize);
                    acc0_lo = vfmaq_f64(acc0_lo, v0, vld1q_f64(x0p));
                    acc0_hi = vfmaq_f64(acc0_hi, v0, vld1q_f64(x0p.add(2)));
                    k += 1;
                }
                let s = vaddq_f64(vaddq_f64(acc0_lo, acc0_hi), vaddq_f64(acc1_lo, acc1_hi));
                *yp.add(r) += vaddvq_f64(s);
            }
            iter += 4;
        }
    }
    let mut chk = 0u64;
    for r in 0..SPMV_N {
        let iv = (y[r] * 32.0 + 1048576.0) as i64 as u64;
        chk = (chk ^ iv).wrapping_mul(11400714819323198485).wrapping_add(r as u64);
    }
    chk
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_sparse_spmv_optimized(row_ptr: &[u32], cols: &[u32], vals: &[f64], x: &[f64], _y: &mut [f64]) -> u64 {
    bench_sparse_spmv_idiomatic(row_ptr, cols, vals, x)
}

// ============================================================================
// 4. Bloom Filter (131072 bits = 2048 u64, K=4, 16384 inserts, 200000 queries)
// ============================================================================
const BLOOM_WORDS: usize = 2048;
const BLOOM_MASK: u32 = 131071;
const BLOOM_INSERTS: usize = 16384;
const BLOOM_QUERIES: usize = 200000;

#[inline(always)]
fn bloom_mix(mut z: u64) -> u64 {
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
    z ^ (z >> 31)
}

fn bloom_make() -> (Vec<u64>, Vec<u64>) {
    let mut ins = vec![0u64; BLOOM_INSERTS];
    let mut qry = vec![0u64; BLOOM_QUERIES];
    let mut seed = 0x777788889999aaaau64;
    for i in 0..BLOOM_INSERTS {
        ins[i] = splitmix64_next(&mut seed);
    }
    for i in 0..BLOOM_QUERIES {
        let r = splitmix64_next(&mut seed);
        if (i & 3) == 0 {
            qry[i] = ins[(r & 16383) as usize];
        } else {
            qry[i] = r;
        }
    }
    (ins, qry)
}

fn bench_bloom_filter_idiomatic(ins: &[u64], qry: &[u64]) -> u64 {
    let mut bits = vec![0u64; BLOOM_WORDS];
    for &key in ins {
        let h1 = bloom_mix(key);
        let h2 = bloom_mix(key ^ 0x9e3779b97f4a7c15) | 1;
        for j in 0..4u64 {
            let pos = (h1.wrapping_add(j.wrapping_mul(h2)) & (BLOOM_MASK as u64)) as usize;
            bits[pos >> 6] |= 1u64 << (pos & 63);
        }
    }

    let mut hits = 0u64;
    let mut hit_hash = 0u64;
    for q in 0..BLOOM_QUERIES {
        let key = qry[q];
        let h1 = bloom_mix(key);
        let h2 = bloom_mix(key ^ 0x9e3779b97f4a7c15) | 1;
        let mut found = true;
        for j in 0..4u64 {
            let pos = (h1.wrapping_add(j.wrapping_mul(h2)) & (BLOOM_MASK as u64)) as usize;
            if ((bits[pos >> 6] >> (pos & 63)) & 1) == 0 {
                found = false;
                break;
            }
        }
        if found {
            hits += 1;
            hit_hash = hit_hash.wrapping_add((q as u64).wrapping_mul(2654435761).wrapping_add(1));
        }
    }
    (hits << 32) ^ hit_hash
}

fn bench_bloom_filter_optimized(ins: &[u64], qry: &[u64], bits: &mut [u64]) -> u64 {
    bits.fill(0);
    let mut hits = 0u64;
    let mut hit_hash = 0u64;

    unsafe {
        let bp = bits.as_mut_ptr();
        let ip = ins.as_ptr();
        let qp = qry.as_ptr();

        for i in 0..BLOOM_INSERTS {
            let key = *ip.add(i);
            let a = (bloom_mix(key) as u32) & BLOOM_MASK;
            let b = ((bloom_mix(key ^ 0x9e3779b97f4a7c15) | 1) as u32) & BLOOM_MASK;
            let p0 = a;
            let p1 = p0.wrapping_add(b) & BLOOM_MASK;
            let p2 = p1.wrapping_add(b) & BLOOM_MASK;
            let p3 = p2.wrapping_add(b) & BLOOM_MASK;
            *bp.add((p0 >> 6) as usize) |= 1u64 << (p0 & 63);
            *bp.add((p1 >> 6) as usize) |= 1u64 << (p1 & 63);
            *bp.add((p2 >> 6) as usize) |= 1u64 << (p2 & 63);
            *bp.add((p3 >> 6) as usize) |= 1u64 << (p3 & 63);
        }

        let mut q = 0usize;
        while q < BLOOM_QUERIES {
            let k0 = *qp.add(q);
            let k1 = *qp.add(q + 1);
            let k2 = *qp.add(q + 2);
            let k3 = *qp.add(q + 3);

            let a0 = (bloom_mix(k0) as u32) & BLOOM_MASK;
            let b0 = ((bloom_mix(k0 ^ 0x9e3779b97f4a7c15) | 1) as u32) & BLOOM_MASK;
            let a1 = (bloom_mix(k1) as u32) & BLOOM_MASK;
            let b1 = ((bloom_mix(k1 ^ 0x9e3779b97f4a7c15) | 1) as u32) & BLOOM_MASK;
            let a2 = (bloom_mix(k2) as u32) & BLOOM_MASK;
            let b2 = ((bloom_mix(k2 ^ 0x9e3779b97f4a7c15) | 1) as u32) & BLOOM_MASK;
            let a3 = (bloom_mix(k3) as u32) & BLOOM_MASK;
            let b3 = ((bloom_mix(k3 ^ 0x9e3779b97f4a7c15) | 1) as u32) & BLOOM_MASK;

            let p00 = a0;
            let p01 = a0.wrapping_add(b0) & BLOOM_MASK;
            let p02 = p01.wrapping_add(b0) & BLOOM_MASK;
            let p03 = p02.wrapping_add(b0) & BLOOM_MASK;

            let p10 = a1;
            let p11 = a1.wrapping_add(b1) & BLOOM_MASK;
            let p12 = p11.wrapping_add(b1) & BLOOM_MASK;
            let p13 = p12.wrapping_add(b1) & BLOOM_MASK;

            let p20 = a2;
            let p21 = a2.wrapping_add(b2) & BLOOM_MASK;
            let p22 = p21.wrapping_add(b2) & BLOOM_MASK;
            let p23 = p22.wrapping_add(b2) & BLOOM_MASK;

            let p30 = a3;
            let p31 = a3.wrapping_add(b3) & BLOOM_MASK;
            let p32 = p31.wrapping_add(b3) & BLOOM_MASK;
            let p33 = p32.wrapping_add(b3) & BLOOM_MASK;

            let ok0 = ((*bp.add((p00 >> 6) as usize) >> (p00 & 63))
                     & (*bp.add((p01 >> 6) as usize) >> (p01 & 63))
                     & (*bp.add((p02 >> 6) as usize) >> (p02 & 63))
                     & (*bp.add((p03 >> 6) as usize) >> (p03 & 63))) & 1;
            let ok1 = ((*bp.add((p10 >> 6) as usize) >> (p10 & 63))
                     & (*bp.add((p11 >> 6) as usize) >> (p11 & 63))
                     & (*bp.add((p12 >> 6) as usize) >> (p12 & 63))
                     & (*bp.add((p13 >> 6) as usize) >> (p13 & 63))) & 1;
            let ok2 = ((*bp.add((p20 >> 6) as usize) >> (p20 & 63))
                     & (*bp.add((p21 >> 6) as usize) >> (p21 & 63))
                     & (*bp.add((p22 >> 6) as usize) >> (p22 & 63))
                     & (*bp.add((p23 >> 6) as usize) >> (p23 & 63))) & 1;
            let ok3 = ((*bp.add((p30 >> 6) as usize) >> (p30 & 63))
                     & (*bp.add((p31 >> 6) as usize) >> (p31 & 63))
                     & (*bp.add((p32 >> 6) as usize) >> (p32 & 63))
                     & (*bp.add((p33 >> 6) as usize) >> (p33 & 63))) & 1;

            hits += ok0 + ok1 + ok2 + ok3;
            let q64 = q as u64;
            hit_hash = hit_hash
                .wrapping_add(ok0.wrapping_mul(q64.wrapping_mul(2654435761).wrapping_add(1)))
                .wrapping_add(ok1.wrapping_mul((q64 + 1).wrapping_mul(2654435761).wrapping_add(1)))
                .wrapping_add(ok2.wrapping_mul((q64 + 2).wrapping_mul(2654435761).wrapping_add(1)))
                .wrapping_add(ok3.wrapping_mul((q64 + 3).wrapping_mul(2654435761).wrapping_add(1)));
            q += 4;
        }
    }
    (hits << 32) ^ hit_hash
}

fn main() {
    let (bi_a, bi_b) = bigint_make();
    let mut bi_work = Box::new(BigIntWork {
        out: [0u32; BIGINT_OUT],
        sa256: [0u32; 128],
        sb256: [0u32; 128],
        p256: [0u32; 256],
        sa128: [0u32; 64],
        sb128: [0u32; 64],
        p128: [0u32; 128],
        acc: [0u64; 128],
    });

    let (gol_bytes, gol_bits) = gol_make();
    let mut gol_a = vec![0u64; GOL_WORDS];
    let mut gol_b = vec![0u64; GOL_WORDS];

    let (spmv_rp, spmv_cols, spmv_vals, spmv_x) = spmv_make();
    let mut spmv_y = vec![0.0f64; SPMV_N];

    let (bf_ins, bf_qry) = bloom_make();
    let mut bf_bits = vec![0u64; BLOOM_WORDS];

    bench_run("bigint_mul", "idiomatic", || bench_bigint_mul_idiomatic(&bi_a, &bi_b), 15_000_000, 15);
    bench_run("bigint_mul", "optimized", || bench_bigint_mul_optimized(&bi_a, &bi_b, &mut bi_work), 15_000_000, 15);
    bench_run("game_of_life", "idiomatic", || bench_game_of_life_idiomatic(&gol_bytes), 15_000_000, 15);
    bench_run("game_of_life", "optimized", || bench_game_of_life_optimized(&gol_bits, &mut gol_a, &mut gol_b), 15_000_000, 15);
    bench_run("sparse_spmv", "idiomatic", || bench_sparse_spmv_idiomatic(&spmv_rp, &spmv_cols, &spmv_vals, &spmv_x), 15_000_000, 15);
    bench_run("sparse_spmv", "optimized", || bench_sparse_spmv_optimized(&spmv_rp, &spmv_cols, &spmv_vals, &spmv_x, &mut spmv_y), 15_000_000, 15);
    bench_run("bloom_filter", "idiomatic", || bench_bloom_filter_idiomatic(&bf_ins, &bf_qry), 15_000_000, 15);
    bench_run("bloom_filter", "optimized", || bench_bloom_filter_optimized(&bf_ins, &bf_qry, &mut bf_bits), 15_000_000, 15);
}

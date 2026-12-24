#[path = "bench_common.rs"]
mod bench_common;
use bench_common::{bench_run, splitmix64_next};
use std::hint::black_box;

// ============================================================================
// 1. LU / Gaussian Elimination Linear Solver (128x128 f64, partial pivoting)
// ============================================================================
const LU_N: usize = 128;
const LU_N2: usize = LU_N * LU_N;

fn lu_make() -> (Vec<f64>, Vec<f64>) {
    let mut a = vec![0.0f64; LU_N2];
    let mut b = vec![0.0f64; LU_N];
    for i in 0..LU_N {
        for j in 0..LU_N {
            if i == j {
                a[i * LU_N + j] = 20.0 + ((i * 17 + 3) & 31) as f64 * 0.1;
            } else {
                a[i * LU_N + j] = (((i * 31 + j * 13) & 63) as f64 - 32.0) * 0.01;
            }
        }
        b[i] = ((i * 23 + 7) & 63) as f64 * 0.1 + 1.0;
    }
    (a, b)
}

fn bench_lu_solve_idiomatic() -> u64 {
    let n = black_box(LU_N);
    if n > LU_N { return 0; }
    let mut a = vec![0.0f64; n * n];
    let mut rhs = vec![0.0f64; n];
    let mut x = vec![0.0f64; n];
    for i in 0..n {
        for j in 0..n {
            if i == j {
                a[i * n + j] = 20.0 + ((i * 17 + 3) & 31) as f64 * 0.1;
            } else {
                a[i * n + j] = (((i * 31 + j * 13) & 63) as f64 - 32.0) * 0.01;
            }
        }
        rhs[i] = ((i * 23 + 7) & 63) as f64 * 0.1 + 1.0;
    }

    for k in 0..n {
        let mut piv = k;
        let mut max_val = a[k * n + k].abs();
        for i in (k + 1)..n {
            let v = a[i * n + k].abs();
            if v > max_val {
                max_val = v;
                piv = i;
            }
        }
        if piv != k {
            for j in k..n {
                a.swap(k * n + j, piv * n + j);
            }
            rhs.swap(k, piv);
        }
        for i in (k + 1)..n {
            let factor = a[i * n + k] / a[k * n + k];
            for j in (k + 1)..n {
                a[i * n + j] -= factor * a[k * n + j];
            }
            rhs[i] -= factor * rhs[k];
        }
    }

    for i in (0..n).rev() {
        let mut sum = rhs[i];
        for j in (i + 1)..n {
            sum -= a[i * n + j] * x[j];
        }
        x[i] = sum / a[i * n + i];
    }

    let acc: f64 = x.iter().map(|v| v.abs()).sum();
    (acc * 1_000_000.0).round() as u64
}

#[cfg(target_arch = "x86_64")]
fn bench_lu_solve_optimized(
    orig_a: &[f64],
    orig_b: &[f64],
    work_a: &mut [f64],
    work_b: &mut [f64],
    work_x: &mut [f64],
) -> u64 {
    use std::arch::x86_64::*;

    let n = black_box(LU_N);
    if n > LU_N { return 0; }
    work_a.copy_from_slice(orig_a);
    work_b.copy_from_slice(orig_b);
    let a = work_a.as_mut_ptr();
    let rhs = work_b.as_mut_ptr();
    let x = work_x.as_mut_ptr();

    unsafe {
        for k in 0..n {
            let ak = a.add(k * LU_N);
            let mut piv = k;
            let mut max_val = (*ak.add(k)).abs();
            for i in (k + 1)..n {
                let v = (*a.add(i * LU_N + k)).abs();
                if v > max_val {
                    max_val = v;
                    piv = i;
                }
            }
            if piv != k {
                let ap = a.add(piv * LU_N);
                for j in k..n {
                    std::ptr::swap(ak.add(j), ap.add(j));
                }
                std::ptr::swap(rhs.add(k), rhs.add(piv));
            }
            let inv_piv = 1.0 / *ak.add(k);
            let rk = *rhs.add(k);

            let mut i = k + 1;
            while i + 1 < n {
                let ai0 = a.add(i * LU_N);
                let ai1 = a.add((i + 1) * LU_N);
                let f0 = *ai0.add(k) * inv_piv;
                let f1 = *ai1.add(k) * inv_piv;
                *rhs.add(i) -= f0 * rk;
                *rhs.add(i + 1) -= f1 * rk;
                let vf0 = _mm256_set1_pd(f0);
                let vf1 = _mm256_set1_pd(f1);
                let mut j = k + 1;
                while j + 7 < n {
                    let ak0 = _mm256_loadu_pd(ak.add(j));
                    let ak1 = _mm256_loadu_pd(ak.add(j + 4));
                    _mm256_storeu_pd(ai0.add(j),     _mm256_fnmadd_pd(vf0, ak0, _mm256_loadu_pd(ai0.add(j))));
                    _mm256_storeu_pd(ai0.add(j + 4), _mm256_fnmadd_pd(vf0, ak1, _mm256_loadu_pd(ai0.add(j + 4))));
                    _mm256_storeu_pd(ai1.add(j),     _mm256_fnmadd_pd(vf1, ak0, _mm256_loadu_pd(ai1.add(j))));
                    _mm256_storeu_pd(ai1.add(j + 4), _mm256_fnmadd_pd(vf1, ak1, _mm256_loadu_pd(ai1.add(j + 4))));
                    j += 8;
                }
                while j + 3 < n {
                    let ak0 = _mm256_loadu_pd(ak.add(j));
                    _mm256_storeu_pd(ai0.add(j), _mm256_fnmadd_pd(vf0, ak0, _mm256_loadu_pd(ai0.add(j))));
                    _mm256_storeu_pd(ai1.add(j), _mm256_fnmadd_pd(vf1, ak0, _mm256_loadu_pd(ai1.add(j))));
                    j += 4;
                }
                while j < n {
                    let akj = *ak.add(j);
                    *ai0.add(j) -= f0 * akj;
                    *ai1.add(j) -= f1 * akj;
                    j += 1;
                }
                i += 2;
            }
            if i < n {
                let ai = a.add(i * LU_N);
                let f = *ai.add(k) * inv_piv;
                *rhs.add(i) -= f * rk;
                let vf = _mm256_set1_pd(f);
                let mut j = k + 1;
                while j + 3 < n {
                    _mm256_storeu_pd(ai.add(j), _mm256_fnmadd_pd(vf, _mm256_loadu_pd(ak.add(j)), _mm256_loadu_pd(ai.add(j))));
                    j += 4;
                }
                while j < n {
                    *ai.add(j) -= f * *ak.add(j);
                    j += 1;
                }
            }
        }

        for i in (0..n).rev() {
            let ai = a.add(i * LU_N);
            let mut vacc = _mm256_setzero_pd();
            let mut j = i + 1;
            while j + 3 < n {
                vacc = _mm256_fmadd_pd(_mm256_loadu_pd(ai.add(j)), _mm256_loadu_pd(x.add(j)), vacc);
                j += 4;
            }
            let mut lanes = [0.0f64; 4];
            _mm256_storeu_pd(lanes.as_mut_ptr(), vacc);
            let mut dot = (lanes[0] + lanes[1]) + (lanes[2] + lanes[3]);
            while j < n {
                dot += *ai.add(j) * *x.add(j);
                j += 1;
            }
            *x.add(i) = (*rhs.add(i) - dot) / *ai.add(i);
        }
    }

    let acc: f64 = work_x[..n].iter().map(|v| v.abs()).sum();
    (acc * 1_000_000.0).round() as u64
}

#[cfg(target_arch = "aarch64")]
fn bench_lu_solve_optimized(
    orig_a: &[f64],
    orig_b: &[f64],
    work_a: &mut [f64],
    work_b: &mut [f64],
    work_x: &mut [f64],
) -> u64 {
    use std::arch::aarch64::*;

    let n = black_box(LU_N);
    if n > LU_N { return 0; }
    work_a.copy_from_slice(orig_a);
    work_b.copy_from_slice(orig_b);
    let a = work_a.as_mut_ptr();
    let rhs = work_b.as_mut_ptr();
    let x = work_x.as_mut_ptr();

    unsafe {
        for k in 0..n {
            let ak = a.add(k * LU_N);
            let mut piv = k;
            let mut max_val = (*ak.add(k)).abs();
            for i in (k + 1)..n {
                let v = (*a.add(i * LU_N + k)).abs();
                if v > max_val {
                    max_val = v;
                    piv = i;
                }
            }
            if piv != k {
                let ap = a.add(piv * LU_N);
                for j in k..n {
                    std::ptr::swap(ak.add(j), ap.add(j));
                }
                std::ptr::swap(rhs.add(k), rhs.add(piv));
            }
            let inv_piv = 1.0 / *ak.add(k);
            let rk = *rhs.add(k);

            let mut i = k + 1;
            while i + 1 < n {
                let ai0 = a.add(i * LU_N);
                let ai1 = a.add((i + 1) * LU_N);
                let f0 = *ai0.add(k) * inv_piv;
                let f1 = *ai1.add(k) * inv_piv;
                *rhs.add(i) -= f0 * rk;
                *rhs.add(i + 1) -= f1 * rk;
                let vf0 = vdupq_n_f64(f0);
                let vf1 = vdupq_n_f64(f1);
                let mut j = k + 1;
                while j + 7 < n {
                    let ak0 = vld1q_f64(ak.add(j));
                    let ak1 = vld1q_f64(ak.add(j + 2));
                    let ak2 = vld1q_f64(ak.add(j + 4));
                    let ak3 = vld1q_f64(ak.add(j + 6));
                    vst1q_f64(ai0.add(j),     vfmsq_f64(vld1q_f64(ai0.add(j)),     vf0, ak0));
                    vst1q_f64(ai0.add(j + 2), vfmsq_f64(vld1q_f64(ai0.add(j + 2)), vf0, ak1));
                    vst1q_f64(ai0.add(j + 4), vfmsq_f64(vld1q_f64(ai0.add(j + 4)), vf0, ak2));
                    vst1q_f64(ai0.add(j + 6), vfmsq_f64(vld1q_f64(ai0.add(j + 6)), vf0, ak3));
                    vst1q_f64(ai1.add(j),     vfmsq_f64(vld1q_f64(ai1.add(j)),     vf1, ak0));
                    vst1q_f64(ai1.add(j + 2), vfmsq_f64(vld1q_f64(ai1.add(j + 2)), vf1, ak1));
                    vst1q_f64(ai1.add(j + 4), vfmsq_f64(vld1q_f64(ai1.add(j + 4)), vf1, ak2));
                    vst1q_f64(ai1.add(j + 6), vfmsq_f64(vld1q_f64(ai1.add(j + 6)), vf1, ak3));
                    j += 8;
                }
                while j + 1 < n {
                    let ak0 = vld1q_f64(ak.add(j));
                    vst1q_f64(ai0.add(j), vfmsq_f64(vld1q_f64(ai0.add(j)), vf0, ak0));
                    vst1q_f64(ai1.add(j), vfmsq_f64(vld1q_f64(ai1.add(j)), vf1, ak0));
                    j += 2;
                }
                while j < n {
                    let akj = *ak.add(j);
                    *ai0.add(j) -= f0 * akj;
                    *ai1.add(j) -= f1 * akj;
                    j += 1;
                }
                i += 2;
            }
            if i < n {
                let ai = a.add(i * LU_N);
                let f = *ai.add(k) * inv_piv;
                *rhs.add(i) -= f * rk;
                let vf = vdupq_n_f64(f);
                let mut j = k + 1;
                while j + 3 < n {
                    vst1q_f64(ai.add(j),     vfmsq_f64(vld1q_f64(ai.add(j)),     vf, vld1q_f64(ak.add(j))));
                    vst1q_f64(ai.add(j + 2), vfmsq_f64(vld1q_f64(ai.add(j + 2)), vf, vld1q_f64(ak.add(j + 2))));
                    j += 4;
                }
                while j + 1 < n {
                    vst1q_f64(ai.add(j), vfmsq_f64(vld1q_f64(ai.add(j)), vf, vld1q_f64(ak.add(j))));
                    j += 2;
                }
                while j < n {
                    *ai.add(j) -= f * *ak.add(j);
                    j += 1;
                }
            }
        }

        for i in (0..n).rev() {
            let ai = a.add(i * LU_N);
            let mut vacc0 = vdupq_n_f64(0.0);
            let mut vacc1 = vdupq_n_f64(0.0);
            let mut j = i + 1;
            while j + 3 < n {
                vacc0 = vfmaq_f64(vacc0, vld1q_f64(ai.add(j)),     vld1q_f64(x.add(j)));
                vacc1 = vfmaq_f64(vacc1, vld1q_f64(ai.add(j + 2)), vld1q_f64(x.add(j + 2)));
                j += 4;
            }
            while j + 1 < n {
                vacc0 = vfmaq_f64(vacc0, vld1q_f64(ai.add(j)), vld1q_f64(x.add(j)));
                j += 2;
            }
            let mut dot = vaddvq_f64(vaddq_f64(vacc0, vacc1));
            while j < n {
                dot += *ai.add(j) * *x.add(j);
                j += 1;
            }
            *x.add(i) = (*rhs.add(i) - dot) / *ai.add(i);
        }
    }

    let acc: f64 = work_x[..n].iter().map(|v| v.abs()).sum();
    (acc * 1_000_000.0).round() as u64
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_lu_solve_optimized(
    _orig_a: &[f64],
    _orig_b: &[f64],
    _work_a: &mut [f64],
    _work_b: &mut [f64],
    _work_x: &mut [f64],
) -> u64 {
    bench_lu_solve_idiomatic()
}

// ============================================================================
// 2. 2D Separable Gaussian Blur (256x256 u32, 10 rounds)
// ============================================================================
const IMG_W: usize = 256;
const IMG_H: usize = 256;
const IMG_N: usize = IMG_W * IMG_H;
const BLUR_ROUNDS: usize = 10;

fn blur_make() -> Vec<u32> {
    let mut img = vec![0u32; IMG_N];
    for y in 0..IMG_H {
        for x in 0..IMG_W {
            img[y * IMG_W + x] = (((y as u32) * 73 + (x as u32) * 37) ^ ((y as u32) >> 2)) & 255;
        }
    }
    img
}

fn bench_conv2d_blur_idiomatic() -> u64 {
    let rounds = black_box(BLUR_ROUNDS);
    let mut src = vec![0u32; IMG_N];
    let mut dst = vec![0u32; IMG_N];
    for y in 0..IMG_H {
        for x in 0..IMG_W {
            let v = (((y as u32) * 73 + (x as u32) * 37) ^ ((y as u32) >> 2)) & 255;
            src[y * IMG_W + x] = v;
            dst[y * IMG_W + x] = v;
        }
    }
    for _ in 0..rounds {
        for y in 1..(IMG_H - 1) {
            for x in 1..(IMG_W - 1) {
                let s =
                    src[(y - 1) * IMG_W + (x - 1)] + 2 * src[(y - 1) * IMG_W + x] + src[(y - 1) * IMG_W + (x + 1)] +
                    2 * src[y * IMG_W + (x - 1)]   + 4 * src[y * IMG_W + x]       + 2 * src[y * IMG_W + (x + 1)] +
                    src[(y + 1) * IMG_W + (x - 1)] + 2 * src[(y + 1) * IMG_W + x] + src[(y + 1) * IMG_W + (x + 1)];
                dst[y * IMG_W + x] = s >> 4;
            }
        }
        std::mem::swap(&mut src, &mut dst);
    }
    let mut sum = 0u64;
    for i in 0..IMG_N {
        sum += src[i] as u64 * (i as u64 + 1);
    }
    sum
}

#[cfg(target_arch = "x86_64")]
#[inline(always)]
unsafe fn blur_horiz_row_avx2(row: *const u32, out: *mut u32) {
    use std::arch::x86_64::*;
    let mut x = 1usize;
    while x + 7 < IMG_W - 1 {
        let l = _mm256_loadu_si256(row.add(x - 1) as *const __m256i);
        let c = _mm256_loadu_si256(row.add(x) as *const __m256i);
        let r = _mm256_loadu_si256(row.add(x + 1) as *const __m256i);
        let s = _mm256_add_epi32(_mm256_add_epi32(l, r), _mm256_slli_epi32(c, 1));
        _mm256_storeu_si256(out.add(x) as *mut __m256i, s);
        x += 8;
    }
    while x < IMG_W - 1 {
        *out.add(x) = *row.add(x - 1) + (*row.add(x) << 1) + *row.add(x + 1);
        x += 1;
    }
}

#[cfg(target_arch = "x86_64")]
fn bench_conv2d_blur_optimized(orig: &[u32], buf_a: &mut [u32], buf_b: &mut [u32]) -> u64 {
    use std::arch::x86_64::*;

    let rounds = black_box(BLUR_ROUNDS);
    buf_a.copy_from_slice(orig);
    buf_b[..IMG_W].copy_from_slice(&orig[..IMG_W]);
    buf_b[(IMG_H - 1) * IMG_W..IMG_N].copy_from_slice(&orig[(IMG_H - 1) * IMG_W..IMG_N]);
    for y in 1..(IMG_H - 1) {
        buf_b[y * IMG_W] = orig[y * IMG_W];
        buf_b[y * IMG_W + (IMG_W - 1)] = orig[y * IMG_W + (IMG_W - 1)];
    }
    let mut src = buf_a.as_mut_ptr();
    let mut dst = buf_b.as_mut_ptr();
    let mut row0 = [0u32; IMG_W];
    let mut row1 = [0u32; IMG_W];
    let mut row2 = [0u32; IMG_W];

    unsafe {
        for _ in 0..rounds {
            let mut r0 = row0.as_mut_ptr();
            let mut r1 = row1.as_mut_ptr();
            let mut r2 = row2.as_mut_ptr();
            blur_horiz_row_avx2(src, r0);
            blur_horiz_row_avx2(src.add(IMG_W), r1);
            for y in 1..(IMG_H - 1) {
                blur_horiz_row_avx2(src.add((y + 1) * IMG_W), r2);
                let drow = dst.add(y * IMG_W);
                let mut x = 1usize;
                while x + 7 < IMG_W - 1 {
                    let t0 = _mm256_loadu_si256(r0.add(x) as *const __m256i);
                    let t1 = _mm256_loadu_si256(r1.add(x) as *const __m256i);
                    let t2 = _mm256_loadu_si256(r2.add(x) as *const __m256i);
                    let s = _mm256_add_epi32(_mm256_add_epi32(t0, t2), _mm256_slli_epi32(t1, 1));
                    _mm256_storeu_si256(drow.add(x) as *mut __m256i, _mm256_srli_epi32(s, 4));
                    x += 8;
                }
                while x < IMG_W - 1 {
                    *drow.add(x) = (*r0.add(x) + (*r1.add(x) << 1) + *r2.add(x)) >> 4;
                    x += 1;
                }
                let rot = r0;
                r0 = r1;
                r1 = r2;
                r2 = rot;
            }
            std::mem::swap(&mut src, &mut dst);
        }
    }

    let mut sum = 0u64;
    unsafe {
        for i in 0..IMG_N {
            sum += (*src.add(i)) as u64 * (i as u64 + 1);
        }
    }
    sum
}

#[cfg(target_arch = "aarch64")]
#[inline(always)]
unsafe fn blur_horiz_row_neon(row: *const u32, out: *mut u32) {
    use std::arch::aarch64::*;
    let mut x = 1usize;
    while x + 7 < IMG_W - 1 {
        let l0 = vld1q_u32(row.add(x - 1));
        let c0 = vld1q_u32(row.add(x));
        let r0 = vld1q_u32(row.add(x + 1));
        let l1 = vld1q_u32(row.add(x + 3));
        let c1 = vld1q_u32(row.add(x + 4));
        let r1 = vld1q_u32(row.add(x + 5));
        let s0 = vaddq_u32(vaddq_u32(l0, r0), vshlq_n_u32::<1>(c0));
        let s1 = vaddq_u32(vaddq_u32(l1, r1), vshlq_n_u32::<1>(c1));
        vst1q_u32(out.add(x), s0);
        vst1q_u32(out.add(x + 4), s1);
        x += 8;
    }
    while x + 3 < IMG_W - 1 {
        let l = vld1q_u32(row.add(x - 1));
        let c = vld1q_u32(row.add(x));
        let r = vld1q_u32(row.add(x + 1));
        let s = vaddq_u32(vaddq_u32(l, r), vshlq_n_u32::<1>(c));
        vst1q_u32(out.add(x), s);
        x += 4;
    }
    while x < IMG_W - 1 {
        *out.add(x) = *row.add(x - 1) + (*row.add(x) << 1) + *row.add(x + 1);
        x += 1;
    }
}

#[cfg(target_arch = "aarch64")]
fn bench_conv2d_blur_optimized(orig: &[u32], buf_a: &mut [u32], buf_b: &mut [u32]) -> u64 {
    use std::arch::aarch64::*;

    let rounds = black_box(BLUR_ROUNDS);
    buf_a.copy_from_slice(orig);
    buf_b[..IMG_W].copy_from_slice(&orig[..IMG_W]);
    buf_b[(IMG_H - 1) * IMG_W..IMG_N].copy_from_slice(&orig[(IMG_H - 1) * IMG_W..IMG_N]);
    for y in 1..(IMG_H - 1) {
        buf_b[y * IMG_W] = orig[y * IMG_W];
        buf_b[y * IMG_W + (IMG_W - 1)] = orig[y * IMG_W + (IMG_W - 1)];
    }
    let mut src = buf_a.as_mut_ptr();
    let mut dst = buf_b.as_mut_ptr();
    let mut row0 = [0u32; IMG_W];
    let mut row1 = [0u32; IMG_W];
    let mut row2 = [0u32; IMG_W];

    unsafe {
        for _ in 0..rounds {
            let mut r0 = row0.as_mut_ptr();
            let mut r1 = row1.as_mut_ptr();
            let mut r2 = row2.as_mut_ptr();
            blur_horiz_row_neon(src, r0);
            blur_horiz_row_neon(src.add(IMG_W), r1);
            for y in 1..(IMG_H - 1) {
                blur_horiz_row_neon(src.add((y + 1) * IMG_W), r2);
                let drow = dst.add(y * IMG_W);
                let mut x = 1usize;
                while x + 7 < IMG_W - 1 {
                    let t0a = vld1q_u32(r0.add(x));
                    let t1a = vld1q_u32(r1.add(x));
                    let t2a = vld1q_u32(r2.add(x));
                    let t0b = vld1q_u32(r0.add(x + 4));
                    let t1b = vld1q_u32(r1.add(x + 4));
                    let t2b = vld1q_u32(r2.add(x + 4));
                    let sa = vaddq_u32(vaddq_u32(t0a, t2a), vshlq_n_u32::<1>(t1a));
                    let sb = vaddq_u32(vaddq_u32(t0b, t2b), vshlq_n_u32::<1>(t1b));
                    vst1q_u32(drow.add(x), vshrq_n_u32::<4>(sa));
                    vst1q_u32(drow.add(x + 4), vshrq_n_u32::<4>(sb));
                    x += 8;
                }
                while x + 3 < IMG_W - 1 {
                    let t0 = vld1q_u32(r0.add(x));
                    let t1 = vld1q_u32(r1.add(x));
                    let t2 = vld1q_u32(r2.add(x));
                    let s = vaddq_u32(vaddq_u32(t0, t2), vshlq_n_u32::<1>(t1));
                    vst1q_u32(drow.add(x), vshrq_n_u32::<4>(s));
                    x += 4;
                }
                while x < IMG_W - 1 {
                    *drow.add(x) = (*r0.add(x) + (*r1.add(x) << 1) + *r2.add(x)) >> 4;
                    x += 1;
                }
                let rot = r0;
                r0 = r1;
                r1 = r2;
                r2 = rot;
            }
            std::mem::swap(&mut src, &mut dst);
        }
    }

    let mut sum = 0u64;
    unsafe {
        for i in 0..IMG_N {
            sum += (*src.add(i)) as u64 * (i as u64 + 1);
        }
    }
    sum
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_conv2d_blur_optimized(_orig: &[u32], _buf_a: &mut [u32], _buf_b: &mut [u32]) -> u64 {
    bench_conv2d_blur_idiomatic()
}

// ============================================================================
// 3. Prefix Sum + 256-Bin Histogram (262,144 u32 inputs)
// ============================================================================
const PH_N: usize = 262_144;

fn prefix_hist_make() -> Vec<u32> {
    let mut st = 0x123456789ABCDEF0u64;
    let mut inp = vec![0u32; PH_N];
    for v in &mut inp {
        *v = (splitmix64_next(&mut st) & 65535) as u32;
    }
    inp
}

fn bench_prefix_hist_idiomatic(inp: &[u32]) -> u64 {
    let n = black_box(inp.len());
    if n > inp.len() { return 0; }
    let mut hist = [0u32; 256];
    let mut out = vec![0u64; n];
    let mut acc = 0u64;
    for i in 0..n {
        let v = inp[i];
        hist[(v & 255) as usize] += 1;
        acc += v as u64;
        out[i] = acc;
    }
    let mut hist_hash = 0u64;
    for b in 0..256 {
        hist_hash += hist[b] as u64 * (b as u64 * 17 + 1);
    }
    hist_hash ^ out[n - 1] ^ (out[n / 2] * 31)
}

#[cfg(target_arch = "x86_64")]
fn bench_prefix_hist_optimized(inp: &[u32], out: &mut [u64]) -> u64 {
    use std::arch::x86_64::*;

    let n = black_box(PH_N);
    if n > inp.len() || n > out.len() { return 0; }
    let mut h0 = [0u32; 256];
    let mut h1 = [0u32; 256];
    let mut h2 = [0u32; 256];
    let mut h3 = [0u32; 256];
    let ip = inp.as_ptr();
    let op = out.as_mut_ptr();
    unsafe {
        let mut vacc = _mm256_setzero_si256();
        let vzero = _mm256_setzero_si256();
        let mut i = 0usize;
        while i < n {
            let raw = _mm_loadu_si128(ip.add(i) as *const __m128i);
            let v0 = *ip.add(i);
            let v1 = *ip.add(i + 1);
            let v2 = *ip.add(i + 2);
            let v3 = *ip.add(i + 3);
            *h0.get_unchecked_mut((v0 & 255) as usize) += 1;
            *h1.get_unchecked_mut((v1 & 255) as usize) += 1;
            *h2.get_unchecked_mut((v2 & 255) as usize) += 1;
            *h3.get_unchecked_mut((v3 & 255) as usize) += 1;

            let v = _mm256_cvtepu32_epi64(raw);
            let s1 = _mm256_add_epi64(v, _mm256_slli_si256(v, 8));
            let carry_lo = _mm256_permute4x64_epi64(s1, 0x55);
            let carry_hi = _mm256_blend_epi32(vzero, carry_lo, 0xF0);
            let psum = _mm256_add_epi64(_mm256_add_epi64(s1, carry_hi), vacc);
            _mm256_storeu_si256(op.add(i) as *mut __m256i, psum);
            vacc = _mm256_permute4x64_epi64(psum, 0xFF);
            i += 4;
        }
    }
    let mut hist_hash = 0u64;
    for b in 0..256 {
        let c = h0[b] + h1[b] + h2[b] + h3[b];
        hist_hash += c as u64 * (b as u64 * 17 + 1);
    }
    hist_hash ^ out[n - 1] ^ (out[n / 2] * 31)
}

#[cfg(target_arch = "aarch64")]
fn bench_prefix_hist_optimized(inp: &[u32], out: &mut [u64]) -> u64 {
    use std::arch::aarch64::*;

    let n = black_box(PH_N);
    if n > inp.len() || n > out.len() { return 0; }
    let mut h0 = [0u32; 256];
    let mut h1 = [0u32; 256];
    let mut h2 = [0u32; 256];
    let mut h3 = [0u32; 256];
    let ip = inp.as_ptr();
    let op = out.as_mut_ptr();
    unsafe {
        let mut vacc = vdupq_n_u64(0);
        let vzero = vdupq_n_u64(0);
        let mut i = 0usize;
        while i + 3 < n {
            let raw = vld1q_u32(ip.add(i));
            let v0 = *ip.add(i);
            let v1 = *ip.add(i + 1);
            let v2 = *ip.add(i + 2);
            let v3 = *ip.add(i + 3);
            *h0.get_unchecked_mut((v0 & 255) as usize) += 1;
            *h1.get_unchecked_mut((v1 & 255) as usize) += 1;
            *h2.get_unchecked_mut((v2 & 255) as usize) += 1;
            *h3.get_unchecked_mut((v3 & 255) as usize) += 1;

            let lo = vmovl_u32(vget_low_u32(raw));
            let hi = vmovl_u32(vget_high_u32(raw));
            let s_lo = vaddq_u64(lo, vextq_u64::<1>(vzero, lo));
            let s_hi = vaddq_u64(hi, vextq_u64::<1>(vzero, hi));
            let s_hi_full = vaddq_u64(s_hi, vdupq_laneq_u64::<1>(s_lo));
            let p_lo = vaddq_u64(s_lo, vacc);
            let p_hi = vaddq_u64(s_hi_full, vacc);
            vst1q_u64(op.add(i), p_lo);
            vst1q_u64(op.add(i + 2), p_hi);
            vacc = vaddq_u64(vacc, vdupq_laneq_u64::<1>(s_hi_full));
            i += 4;
        }
        let mut acc = vgetq_lane_u64::<1>(vacc);
        while i < n {
            let v = *ip.add(i);
            *h0.get_unchecked_mut((v & 255) as usize) += 1;
            acc += v as u64;
            *op.add(i) = acc;
            i += 1;
        }
    }
    let mut hist_hash = 0u64;
    for b in 0..256 {
        let c = h0[b] + h1[b] + h2[b] + h3[b];
        hist_hash += c as u64 * (b as u64 * 17 + 1);
    }
    hist_hash ^ out[n - 1] ^ (out[n / 2] * 31)
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_prefix_hist_optimized(inp: &[u32], _out: &mut [u64]) -> u64 {
    bench_prefix_hist_idiomatic(inp)
}

// ============================================================================
// 4. Monte Carlo Pi (2,000,000 samples = 4 streams x 500,000 xorshift64*)
// ============================================================================
const MC_PER_STREAM: usize = 500_000;
const MC_MUL: u64 = 2685821657736338717;

#[inline(always)]
fn xorshift64s(s: &mut u64) -> u64 {
    let mut x = *s;
    x ^= x >> 12;
    x ^= x << 25;
    x ^= x >> 27;
    *s = x;
    x.wrapping_mul(MC_MUL)
}

fn bench_monte_carlo_pi_idiomatic() -> u64 {
    let seeds = [
        black_box(0x9e3779b97f4a7c15u64),
        black_box(0xbf58476d1ce4e5b9u64),
        black_box(0x94d049bb133111ebu64),
        black_box(0x2545f4914f6cdd1du64),
    ];
    let scale = 1.0f64 / 16777216.0f64;
    let mut inside = 0u64;
    for &seed in &seeds {
        let mut s = seed;
        for _ in 0..MC_PER_STREAM {
            let r = xorshift64s(&mut s);
            let x = (r & 0xFFFFFF) as f64 * scale;
            let y = ((r >> 24) & 0xFFFFFF) as f64 * scale;
            if x * x + y * y <= 1.0 {
                inside += 1;
            }
        }
    }
    inside
}

#[cfg(target_arch = "x86_64")]
fn bench_monte_carlo_pi_optimized() -> u64 {
    use std::arch::x86_64::*;

    let mut s0 = black_box(0x9e3779b97f4a7c15u64);
    let mut s1 = black_box(0xbf58476d1ce4e5b9u64);
    let mut s2 = black_box(0x94d049bb133111ebu64);
    let mut s3 = black_box(0x2545f4914f6cdd1du64);
    let mut inside = 0u64;

    unsafe {
        let v1 = _mm256_set1_pd(1.0);
        let vexp = _mm256_set1_epi64x(0x3FF0000000000000u64 as i64);
        let vmask = _mm256_set1_epi64x(0xFFFFFFi64);
        for _ in 0..MC_PER_STREAM {
            s0 ^= s0 >> 12; s0 ^= s0 << 25; s0 ^= s0 >> 27; let r0 = s0.wrapping_mul(MC_MUL);
            s1 ^= s1 >> 12; s1 ^= s1 << 25; s1 ^= s1 >> 27; let r1 = s1.wrapping_mul(MC_MUL);
            s2 ^= s2 >> 12; s2 ^= s2 << 25; s2 ^= s2 >> 27; let r2 = s2.wrapping_mul(MC_MUL);
            s3 ^= s3 >> 12; s3 ^= s3 << 25; s3 ^= s3 >> 27; let r3 = s3.wrapping_mul(MC_MUL);

            let vr = _mm256_set_epi64x(r3 as i64, r2 as i64, r1 as i64, r0 as i64);
            let vxi = _mm256_or_si256(vexp, _mm256_slli_epi64(_mm256_and_si256(vr, vmask), 28));
            let vyi = _mm256_or_si256(vexp, _mm256_slli_epi64(_mm256_and_si256(_mm256_srli_epi64(vr, 24), vmask), 28));
            let vx = _mm256_sub_pd(_mm256_castsi256_pd(vxi), v1);
            let vy = _mm256_sub_pd(_mm256_castsi256_pd(vyi), v1);
            let dist2 = _mm256_fmadd_pd(vx, vx, _mm256_mul_pd(vy, vy));
            let mask = _mm256_movemask_pd(_mm256_cmp_pd(dist2, v1, _CMP_LE_OQ)) as u32;
            inside += mask.count_ones() as u64;
        }
    }
    inside
}

#[cfg(target_arch = "aarch64")]
fn bench_monte_carlo_pi_optimized() -> u64 {
    use std::arch::aarch64::*;

    let mut s0 = black_box(0x9e3779b97f4a7c15u64);
    let mut s1 = black_box(0xbf58476d1ce4e5b9u64);
    let mut s2 = black_box(0x94d049bb133111ebu64);
    let mut s3 = black_box(0x2545f4914f6cdd1du64);

    unsafe {
        let v1 = vdupq_n_f64(1.0);
        let vmask = vdupq_n_u64(0xFFFFFFu64);
        let mut vinside0 = vdupq_n_u64(0);
        let mut vinside1 = vdupq_n_u64(0);
        for _ in 0..MC_PER_STREAM {
            s0 ^= s0 >> 12; s0 ^= s0 << 25; s0 ^= s0 >> 27; let r0 = s0.wrapping_mul(MC_MUL);
            s1 ^= s1 >> 12; s1 ^= s1 << 25; s1 ^= s1 >> 27; let r1 = s1.wrapping_mul(MC_MUL);
            s2 ^= s2 >> 12; s2 ^= s2 << 25; s2 ^= s2 >> 27; let r2 = s2.wrapping_mul(MC_MUL);
            s3 ^= s3 >> 12; s3 ^= s3 << 25; s3 ^= s3 >> 27; let r3 = s3.wrapping_mul(MC_MUL);

            let vr0 = vsetq_lane_u64::<1>(r1, vdupq_n_u64(r0));
            let vr1 = vsetq_lane_u64::<1>(r3, vdupq_n_u64(r2));

            let vx0 = vcvtq_n_f64_u64::<24>(vandq_u64(vr0, vmask));
            let vy0 = vcvtq_n_f64_u64::<24>(vandq_u64(vshrq_n_u64::<24>(vr0), vmask));
            let dist2_0 = vfmaq_f64(vmulq_f64(vy0, vy0), vx0, vx0);
            vinside0 = vsubq_u64(vinside0, vcleq_f64(dist2_0, v1));

            let vx1 = vcvtq_n_f64_u64::<24>(vandq_u64(vr1, vmask));
            let vy1 = vcvtq_n_f64_u64::<24>(vandq_u64(vshrq_n_u64::<24>(vr1), vmask));
            let dist2_1 = vfmaq_f64(vmulq_f64(vy1, vy1), vx1, vx1);
            vinside1 = vsubq_u64(vinside1, vcleq_f64(dist2_1, v1));
        }
        let vtot = vaddq_u64(vinside0, vinside1);
        vgetq_lane_u64::<0>(vtot).wrapping_add(vgetq_lane_u64::<1>(vtot))
    }
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_monte_carlo_pi_optimized() -> u64 {
    bench_monte_carlo_pi_idiomatic()
}

fn main() {
    let (orig_a, orig_b) = lu_make();
    let mut work_a = vec![0.0f64; LU_N2];
    let mut work_b = vec![0.0f64; LU_N];
    let mut work_x = vec![0.0f64; LU_N];

    let orig_img = blur_make();
    let mut img_a = vec![0u32; IMG_N];
    let mut img_b = vec![0u32; IMG_N];

    let ph_in = prefix_hist_make();
    let mut ph_out = vec![0u64; PH_N];

    bench_run("lu_solve", "idiomatic", bench_lu_solve_idiomatic, 15_000_000, 15);
    bench_run("lu_solve", "optimized", || bench_lu_solve_optimized(&orig_a, &orig_b, &mut work_a, &mut work_b, &mut work_x), 15_000_000, 15);
    bench_run("conv2d_blur", "idiomatic", bench_conv2d_blur_idiomatic, 15_000_000, 15);
    bench_run("conv2d_blur", "optimized", || bench_conv2d_blur_optimized(&orig_img, &mut img_a, &mut img_b), 15_000_000, 15);
    bench_run("prefix_hist", "idiomatic", || bench_prefix_hist_idiomatic(&ph_in), 15_000_000, 15);
    bench_run("prefix_hist", "optimized", || bench_prefix_hist_optimized(&ph_in, &mut ph_out), 15_000_000, 15);
    bench_run("monte_carlo_pi", "idiomatic", bench_monte_carlo_pi_idiomatic, 15_000_000, 15);
    bench_run("monte_carlo_pi", "optimized", bench_monte_carlo_pi_optimized, 15_000_000, 15);
}

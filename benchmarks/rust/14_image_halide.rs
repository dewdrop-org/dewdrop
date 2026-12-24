#[path = "bench_common.rs"]
mod bench_common;
use bench_common::{bench_run, splitmix64_next};

// Suite 14: Halide Image Pipelines & 2D Stencils
// 1. bilateral_grid (256x256 u8 -> 34x34x17 3D grid: f64 generic blur vs u32 branchless AVX2 blur + fused fixed-point slice)
// 2. camera_pipe    (384x384 Bayer raw -> 370x370 sharpened RGB: full-frame multi-stage vs L1 rolling-row fused pipeline)
// 3. nl_means       (96x96 dyadic f64, 7x7 search x 7x7 patch: O(R) clamped vs padded L1 sliding-window + AVX2 weight)
// 4. jacobi_2d      (256x256 f64 x 30 steps: full-grid ping-pong vs 2-step L1 wavefront fusion + AVX2 4-wide stencil)

// ============================================================================
// 1. Bilateral Grid
// ============================================================================
const BG_N: usize = 256;
const BG_CELL: usize = 8;
const BG_LEVELS: usize = 16;
const BG_DEPTH: usize = 17;
const BG_W: usize = BG_N / BG_CELL + 2;
const BG_CELLS: usize = BG_W * BG_W * BG_DEPTH;

struct BgWork {
    s0: Vec<u32>,
    s1: Vec<u32>,
    c0: Vec<u32>,
    c1: Vec<u32>,
}

fn bg_make() -> Vec<u8> {
    let mut img = vec![0u8; BG_N * BG_N];
    let mut seed = 42u64;
    for y in 0..BG_N {
        for x in 0..BG_N {
            let square = (((x / 32 + y / 32) % 2) * 128) as i32;
            let noise = (splitmix64_next(&mut seed) >> 59) as i32;
            let val = ((x + y) * 96 / BG_N) as i32 + square + noise - 16;
            img[y * BG_N + x] = val.clamp(0, 255) as u8;
        }
    }
    img
}

fn bg_blur_idi(from: &[f64], to: &mut [f64], stride: usize, extent: usize) {
    const WEIGHTS: [f64; 5] = [1.0, 4.0, 6.0, 4.0, 1.0];
    for i in 0..from.len() {
        let at = ((i / stride) % extent) as isize;
        let mut sum = 0.0f64;
        for k in -2isize..=2 {
            let pos = at + k;
            if pos >= 0 && (pos as usize) < extent {
                let idx = (i as isize + k * stride as isize) as usize;
                sum += WEIGHTS[(k + 2) as usize] * from[idx];
            }
        }
        to[i] = sum;
    }
}

fn bg_blur_grid_idi(grid: &mut [f64], blurred: &mut [f64]) {
    bg_blur_idi(grid, blurred, 1, BG_DEPTH);
    bg_blur_idi(blurred, grid, BG_DEPTH, BG_W);
    bg_blur_idi(grid, blurred, BG_DEPTH * BG_W, BG_W);
}

#[inline(always)]
fn bg_lerp(a: f64, b: f64, t: f64) -> f64 {
    a + (b - a) * t
}

#[inline(always)]
fn bg_sample_idi(grid: &[f64], x: usize, y: usize, k: usize) -> f64 {
    let i = ((y / BG_CELL) * BG_W + x / BG_CELL) * BG_DEPTH + k / BG_LEVELS;
    let across = BG_DEPTH;
    let down = BG_W * BG_DEPTH;
    let tx = (x % BG_CELL) as f64 / BG_CELL as f64;
    let ty = (y % BG_CELL) as f64 / BG_CELL as f64;
    let tz = (k % BG_LEVELS) as f64 / BG_LEVELS as f64;
    let low = bg_lerp(
        bg_lerp(grid[i], grid[i + across], tx),
        bg_lerp(grid[i + down], grid[i + down + across], tx),
        ty,
    );
    let i1 = i + 1;
    let high = bg_lerp(
        bg_lerp(grid[i1], grid[i1 + across], tx),
        bg_lerp(grid[i1 + down], grid[i1 + down + across], tx),
        ty,
    );
    bg_lerp(low, high, tz)
}

fn bench_bilateral_grid_idiomatic(img: &[u8]) -> u64 {
    let mut sums = vec![0.0f64; BG_CELLS];
    let mut counts = vec![0.0f64; BG_CELLS];
    let mut blurred_sums = vec![0.0f64; BG_CELLS];
    let mut blurred_counts = vec![0.0f64; BG_CELLS];

    for y in 0..BG_N {
        for x in 0..BG_N {
            let k = img[y * BG_N + x] as usize;
            let idx = (((y + BG_CELL / 2) / BG_CELL) * BG_W + (x + BG_CELL / 2) / BG_CELL) * BG_DEPTH
                + (k + BG_LEVELS / 2) / BG_LEVELS;
            sums[idx] += k as f64;
            counts[idx] += 1.0;
        }
    }

    bg_blur_grid_idi(&mut sums, &mut blurred_sums);
    bg_blur_grid_idi(&mut counts, &mut blurred_counts);

    let mut total = 0u64;
    let mut change = 0u64;
    for y in 0..BG_N {
        for x in 0..BG_N {
            let k = img[y * BG_N + x] as usize;
            let smoothed = bg_sample_idi(&blurred_sums, x, y, k) / bg_sample_idi(&blurred_counts, x, y, k);
            let rounded = (smoothed + 0.5) as i64;
            total += rounded as u64;
            change += (rounded - k as i64).unsigned_abs();
        }
    }
    (total << 32) ^ change
}

fn bg_blur_u32_opt(grid: &mut [u32], tmp: &mut [u32]) {
    let row_stride = BG_W * BG_DEPTH;
    unsafe {
        let gp = grid.as_mut_ptr();
        let tp = tmp.as_mut_ptr();

        // Pass 1: Z axis
        for xy in 0..(BG_W * BG_W) {
            let s = gp.add(xy * BG_DEPTH);
            let d = tp.add(xy * BG_DEPTH);
            *d = 6 * *s + 4 * *s.add(1) + *s.add(2);
            *d.add(1) = 4 * *s + 6 * *s.add(1) + 4 * *s.add(2) + *s.add(3);
            for z in 2..(BG_DEPTH - 2) {
                *d.add(z) = *s.add(z - 2) + 4 * (*s.add(z - 1) + *s.add(z + 1)) + 6 * *s.add(z) + *s.add(z + 2);
            }
            *d.add(BG_DEPTH - 2) = *s.add(BG_DEPTH - 4) + 4 * *s.add(BG_DEPTH - 3)
                + 6 * *s.add(BG_DEPTH - 2) + 4 * *s.add(BG_DEPTH - 1);
            *d.add(BG_DEPTH - 1) = *s.add(BG_DEPTH - 3) + 4 * *s.add(BG_DEPTH - 2) + 6 * *s.add(BG_DEPTH - 1);
        }

        // Pass 2: X axis
        for gy in 0..BG_W {
            let sr = tp.add(gy * row_stride);
            let dr = gp.add(gy * row_stride);
            for z in 0..BG_DEPTH {
                *dr.add(z) = 6 * *sr.add(z) + 4 * *sr.add(BG_DEPTH + z) + *sr.add(2 * BG_DEPTH + z);
                *dr.add(BG_DEPTH + z) = 4 * *sr.add(z) + 6 * *sr.add(BG_DEPTH + z)
                    + 4 * *sr.add(2 * BG_DEPTH + z) + *sr.add(3 * BG_DEPTH + z);
            }
            for gx in 2..(BG_W - 2) {
                let p = sr.add(gx * BG_DEPTH);
                let q = dr.add(gx * BG_DEPTH);
                let mut z = 0usize;
                #[cfg(target_arch = "x86_64")]
                {
                    use std::arch::x86_64::*;
                    while z + 8 <= BG_DEPTH {
                        let m2 = _mm256_loadu_si256(p.sub(2 * BG_DEPTH).add(z) as *const __m256i);
                        let m1 = _mm256_loadu_si256(p.sub(BG_DEPTH).add(z) as *const __m256i);
                        let c0 = _mm256_loadu_si256(p.add(z) as *const __m256i);
                        let p1 = _mm256_loadu_si256(p.add(BG_DEPTH + z) as *const __m256i);
                        let p2 = _mm256_loadu_si256(p.add(2 * BG_DEPTH + z) as *const __m256i);
                        let s1 = _mm256_add_epi32(m2, p2);
                        let s4 = _mm256_slli_epi32(_mm256_add_epi32(m1, p1), 2);
                        let s6 = _mm256_add_epi32(_mm256_slli_epi32(c0, 2), _mm256_slli_epi32(c0, 1));
                        _mm256_storeu_si256(q.add(z) as *mut __m256i, _mm256_add_epi32(_mm256_add_epi32(s1, s4), s6));
                        z += 8;
                    }
                }
                #[cfg(target_arch = "aarch64")]
                {
                    use std::arch::aarch64::*;
                    while z + 4 <= BG_DEPTH {
                        let m2 = vld1q_u32(p.sub(2 * BG_DEPTH).add(z));
                        let m1 = vld1q_u32(p.sub(BG_DEPTH).add(z));
                        let c0 = vld1q_u32(p.add(z));
                        let p1 = vld1q_u32(p.add(BG_DEPTH + z));
                        let p2 = vld1q_u32(p.add(2 * BG_DEPTH + z));
                        let s1 = vaddq_u32(m2, p2);
                        let s4 = vshlq_n_u32(vaddq_u32(vaddq_u32(m1, p1), c0), 2);
                        let s2 = vshlq_n_u32(c0, 1);
                        vst1q_u32(q.add(z), vaddq_u32(vaddq_u32(s1, s4), s2));
                        z += 4;
                    }
                }
                while z < BG_DEPTH {
                    *q.add(z) = *p.sub(2 * BG_DEPTH).add(z)
                        + 4 * (*p.sub(BG_DEPTH).add(z) + *p.add(BG_DEPTH + z))
                        + 6 * *p.add(z) + *p.add(2 * BG_DEPTH + z);
                    z += 1;
                }
            }
            let be = (BG_W - 2) * BG_DEPTH;
            for z in 0..BG_DEPTH {
                *dr.add(be + z) = *sr.add(be - 2 * BG_DEPTH + z) + 4 * *sr.add(be - BG_DEPTH + z)
                    + 6 * *sr.add(be + z) + 4 * *sr.add(be + BG_DEPTH + z);
                *dr.add(be + BG_DEPTH + z) = *sr.add(be - BG_DEPTH + z) + 4 * *sr.add(be + z)
                    + 6 * *sr.add(be + BG_DEPTH + z);
            }
        }

        // Pass 3: Y axis
        for i in 0..row_stride {
            *tp.add(i) = 6 * *gp.add(i) + 4 * *gp.add(row_stride + i) + *gp.add(2 * row_stride + i);
            *tp.add(row_stride + i) = 4 * *gp.add(i) + 6 * *gp.add(row_stride + i)
                + 4 * *gp.add(2 * row_stride + i) + *gp.add(3 * row_stride + i);
        }
        for gy in 2..(BG_W - 2) {
            let p = gp.add(gy * row_stride);
            let q = tp.add(gy * row_stride);
            let mut i = 0usize;
            #[cfg(target_arch = "x86_64")]
            {
                use std::arch::x86_64::*;
                while i + 8 <= row_stride {
                    let m2 = _mm256_loadu_si256(p.sub(2 * row_stride).add(i) as *const __m256i);
                    let m1 = _mm256_loadu_si256(p.sub(row_stride).add(i) as *const __m256i);
                    let c0 = _mm256_loadu_si256(p.add(i) as *const __m256i);
                    let p1 = _mm256_loadu_si256(p.add(row_stride + i) as *const __m256i);
                    let p2 = _mm256_loadu_si256(p.add(2 * row_stride + i) as *const __m256i);
                    let s1 = _mm256_add_epi32(m2, p2);
                    let s4 = _mm256_slli_epi32(_mm256_add_epi32(m1, p1), 2);
                    let s6 = _mm256_add_epi32(_mm256_slli_epi32(c0, 2), _mm256_slli_epi32(c0, 1));
                    _mm256_storeu_si256(q.add(i) as *mut __m256i, _mm256_add_epi32(_mm256_add_epi32(s1, s4), s6));
                    i += 8;
                }
            }
            #[cfg(target_arch = "aarch64")]
            {
                use std::arch::aarch64::*;
                while i + 8 <= row_stride {
                    let m2a = vld1q_u32(p.sub(2 * row_stride).add(i));
                    let m1a = vld1q_u32(p.sub(row_stride).add(i));
                    let c0a = vld1q_u32(p.add(i));
                    let p1a = vld1q_u32(p.add(row_stride + i));
                    let p2a = vld1q_u32(p.add(2 * row_stride + i));
                    let s1a = vaddq_u32(m2a, p2a);
                    let s4a = vshlq_n_u32(vaddq_u32(vaddq_u32(m1a, p1a), c0a), 2);
                    let s2a = vshlq_n_u32(c0a, 1);
                    vst1q_u32(q.add(i), vaddq_u32(vaddq_u32(s1a, s4a), s2a));

                    let m2b = vld1q_u32(p.sub(2 * row_stride).add(i + 4));
                    let m1b = vld1q_u32(p.sub(row_stride).add(i + 4));
                    let c0b = vld1q_u32(p.add(i + 4));
                    let p1b = vld1q_u32(p.add(row_stride + i + 4));
                    let p2b = vld1q_u32(p.add(2 * row_stride + i + 4));
                    let s1b = vaddq_u32(m2b, p2b);
                    let s4b = vshlq_n_u32(vaddq_u32(vaddq_u32(m1b, p1b), c0b), 2);
                    let s2b = vshlq_n_u32(c0b, 1);
                    vst1q_u32(q.add(i + 4), vaddq_u32(vaddq_u32(s1b, s4b), s2b));
                    i += 8;
                }
                while i + 4 <= row_stride {
                    let m2 = vld1q_u32(p.sub(2 * row_stride).add(i));
                    let m1 = vld1q_u32(p.sub(row_stride).add(i));
                    let c0 = vld1q_u32(p.add(i));
                    let p1 = vld1q_u32(p.add(row_stride + i));
                    let p2 = vld1q_u32(p.add(2 * row_stride + i));
                    let s1 = vaddq_u32(m2, p2);
                    let s4 = vshlq_n_u32(vaddq_u32(vaddq_u32(m1, p1), c0), 2);
                    let s2 = vshlq_n_u32(c0, 1);
                    vst1q_u32(q.add(i), vaddq_u32(vaddq_u32(s1, s4), s2));
                    i += 4;
                }
            }
            while i < row_stride {
                *q.add(i) = *p.sub(2 * row_stride).add(i)
                    + 4 * (*p.sub(row_stride).add(i) + *p.add(row_stride + i))
                    + 6 * *p.add(i) + *p.add(2 * row_stride + i);
                i += 1;
            }
        }
        let by = (BG_W - 2) * row_stride;
        for i in 0..row_stride {
            *tp.add(by + i) = *gp.add(by - 2 * row_stride + i) + 4 * *gp.add(by - row_stride + i)
                + 6 * *gp.add(by + i) + 4 * *gp.add(by + row_stride + i);
            *tp.add(by + row_stride + i) = *gp.add(by - row_stride + i) + 4 * *gp.add(by + i)
                + 6 * *gp.add(by + row_stride + i);
        }
    }
}

fn bench_bilateral_grid_optimized(img: &[u8], w: &mut BgWork) -> u64 {
    w.s0[..BG_CELLS].fill(0);
    w.c0[..BG_CELLS].fill(0);

    unsafe {
        let ip = img.as_ptr();
        let sp = w.s0.as_mut_ptr();
        let cp = w.c0.as_mut_ptr();
        for y in 0..BG_N {
            let gy_base = ((y + 4) >> 3) * BG_W;
            let row = ip.add(y * BG_N);
            for x in 0..BG_N {
                let k = *row.add(x) as u32;
                let idx = (gy_base + ((x + 4) >> 3)) * BG_DEPTH + ((k as usize + 8) >> 4);
                *sp.add(idx) += k;
                *cp.add(idx) += 1;
            }
        }
    }

    bg_blur_u32_opt(&mut w.s0, &mut w.s1);
    bg_blur_u32_opt(&mut w.c0, &mut w.c1);

    let across = BG_DEPTH;
    let down = BG_W * BG_DEPTH;
    let mut total = 0u64;
    let mut change = 0u64;

    unsafe {
        let ip = img.as_ptr();
        let bs = w.s1.as_ptr();
        let bc = w.c1.as_ptr();
        for y in 0..BG_N {
            let gy_base = (y >> 3) * BG_W;
            let fy = (y & 7) as u64;
            let iy = 8 - fy;
            let row = ip.add(y * BG_N);
            for x in 0..BG_N {
                let k = *row.add(x) as usize;
                let fx = (x & 7) as u64;
                let ix = 8 - fx;
                let fz = (k & 15) as u64;
                let iz = 16 - fz;
                let idx = (gy_base + (x >> 3)) * BG_DEPTH + (k >> 4);

                let s_low = (*bs.add(idx) as u64 * ix + *bs.add(idx + across) as u64 * fx) * iy
                    + (*bs.add(idx + down) as u64 * ix + *bs.add(idx + down + across) as u64 * fx) * fy;
                let s_hi = (*bs.add(idx + 1) as u64 * ix + *bs.add(idx + 1 + across) as u64 * fx) * iy
                    + (*bs.add(idx + 1 + down) as u64 * ix + *bs.add(idx + 1 + down + across) as u64 * fx) * fy;
                let s_val = s_low * iz + s_hi * fz;

                let c_low = (*bc.add(idx) as u64 * ix + *bc.add(idx + across) as u64 * fx) * iy
                    + (*bc.add(idx + down) as u64 * ix + *bc.add(idx + down + across) as u64 * fx) * fy;
                let c_hi = (*bc.add(idx + 1) as u64 * ix + *bc.add(idx + 1 + across) as u64 * fx) * iy
                    + (*bc.add(idx + 1 + down) as u64 * ix + *bc.add(idx + 1 + down + across) as u64 * fx) * fy;
                let c_val = c_low * iz + c_hi * fz;

                let smoothed = (s_val as i64) as f64 / (c_val as i64) as f64;
                let rounded = (smoothed + 0.5) as i64;
                total += rounded as u64;
                change += (rounded - k as i64).unsigned_abs();
            }
        }
    }
    (total << 32) ^ change
}

// ============================================================================
// 2. Camera Pipe (384x384 Bayer raw -> 370x370 sharpened RGB)
// ============================================================================
const CP_N: usize = 384;
const CP_P: usize = (CP_N - 4) / 2;
const CP_M: usize = CP_N - 12;

const CP_MATRIX: [[i32; 4]; 3] = [
    [548, -103, 7, -10220],
    [-96, 373, 61, -7254],
    [-30, -260, 882, -5562],
];

struct CpWork {
    gr: [[u16; CP_P]; 4],
    rr: [[u16; CP_P]; 4],
    bb: [[u16; CP_P]; 4],
    gb: [[u16; CP_P]; 4],
    g_r: [[u16; CP_P]; 4],
    g_b: [[u16; CP_P]; 4],
    rgb: [[u8; CP_M * 3]; 4],
    vblur: [u8; CP_M * 3],
}

fn cp_make() -> (Vec<u16>, [u8; 1024]) {
    let mut raw = vec![0u16; CP_N * CP_N];
    let mut state = 0u64;
    for y in 0..CP_N {
        for x in 0..CP_N {
            let mut base = if (x & 1) == (y & 1) {
                32 + (768 * y) / CP_N
            } else if (y & 1) == 0 {
                32 + (768 * x) / CP_N
            } else {
                32 + (384 * (x + y)) / CP_N
            };
            if ((x / 32 + y / 32) & 1) == 1 {
                base += 160;
            }
            let r = splitmix64_next(&mut state);
            raw[y * CP_N + x] = if (r >> 54) == 0 { 1023 } else { (base + (r & 63) as usize) as u16 };
        }
    }

    let mut curve = [0u8; 1024];
    let b = 2.0 - 2.0f64.sqrt();
    let a = 2.0 - 2.0 * b;
    for v in 26..1024 {
        let g = ((v - 25) as f64 / 998.0).sqrt();
        let z = if g > 0.5 {
            let h = 1.0 - g;
            1.0 - (a * h * h + b * h)
        } else {
            a * g * g + b * g
        };
        curve[v] = (z * 255.0 + 0.5) as u8;
    }
    (raw, curve)
}

#[inline(always)]
fn cp_avg(a: i32, b: i32) -> i32 {
    (a + b + 1) >> 1
}

#[inline(always)]
fn cp_suppressed(raw: &[u16], x: usize, y: usize) -> u16 {
    let i = y * CP_N + x;
    let brightest = raw[i - 2].max(raw[i + 2]).max(raw[i - 2 * CP_N].max(raw[i + 2 * CP_N]));
    raw[i].min(brightest)
}

#[inline(always)]
fn cp_green(along: i32, along_next: i32, across: i32, across_next: i32) -> u16 {
    if (across - across_next).abs() < (along - along_next).abs() {
        cp_avg(across, across_next) as u16
    } else {
        cp_avg(along, along_next) as u16
    }
}

#[inline(always)]
fn cp_put(curve: &[u8; 1024], out: &mut [u8], r: i32, g: i32, b: i32) {
    let v0 = (CP_MATRIX[0][3] + CP_MATRIX[0][0] * r + CP_MATRIX[0][1] * g + CP_MATRIX[0][2] * b) >> 8;
    let v1 = (CP_MATRIX[1][3] + CP_MATRIX[1][0] * r + CP_MATRIX[1][1] * g + CP_MATRIX[1][2] * b) >> 8;
    let v2 = (CP_MATRIX[2][3] + CP_MATRIX[2][0] * r + CP_MATRIX[2][1] * g + CP_MATRIX[2][2] * b) >> 8;
    out[0] = curve[v0.clamp(0, 1023) as usize];
    out[1] = curve[v1.clamp(0, 1023) as usize];
    out[2] = curve[v2.clamp(0, 1023) as usize];
}

fn bench_camera_pipe_idiomatic(raw: &[u16], curve: &[u8; 1024]) -> u64 {
    let mut gr = vec![0u16; CP_P * CP_P];
    let mut rr = vec![0u16; CP_P * CP_P];
    let mut bb = vec![0u16; CP_P * CP_P];
    let mut gb = vec![0u16; CP_P * CP_P];

    for y in 0..CP_P {
        for x in 0..CP_P {
            let i = y * CP_P + x;
            let rx = 2 * x + 2;
            let ry = 2 * y + 2;
            gr[i] = cp_suppressed(raw, rx, ry);
            rr[i] = cp_suppressed(raw, rx + 1, ry);
            bb[i] = cp_suppressed(raw, rx, ry + 1);
            gb[i] = cp_suppressed(raw, rx + 1, ry + 1);
        }
    }

    let mut g_r = vec![0u16; CP_P * CP_P];
    let mut g_b = vec![0u16; CP_P * CP_P];
    for y in 1..(CP_P - 1) {
        for x in 1..(CP_P - 1) {
            let i = y * CP_P + x;
            g_r[i] = cp_green(gb[i - CP_P] as i32, gb[i] as i32, gr[i + 1] as i32, gr[i] as i32);
            g_b[i] = cp_green(gr[i + CP_P] as i32, gr[i] as i32, gb[i - 1] as i32, gb[i] as i32);
        }
    }

    let mut image = vec![0u8; CP_M * CP_M * 3];
    for y in 2..(CP_P - 2) {
        for x in 2..(CP_P - 2) {
            let i = y * CP_P + x;
            let r_gr = gr[i] as i32 - cp_avg(g_r[i] as i32, g_r[i - 1] as i32) + cp_avg(rr[i - 1] as i32, rr[i] as i32);
            let b_gr = gr[i] as i32 - cp_avg(g_b[i] as i32, g_b[i - CP_P] as i32) + cp_avg(bb[i] as i32, bb[i - CP_P] as i32);
            let r_gb = gb[i] as i32 - cp_avg(g_r[i] as i32, g_r[i + CP_P] as i32) + cp_avg(rr[i] as i32, rr[i + CP_P] as i32);
            let b_gb = gb[i] as i32 - cp_avg(g_b[i] as i32, g_b[i + 1] as i32) + cp_avg(bb[i] as i32, bb[i + 1] as i32);

            let dl = i + CP_P - 1;
            let r_b = if (rr[i] as i32 - rr[dl] as i32).abs() < (rr[i - 1] as i32 - rr[i + CP_P] as i32).abs() {
                g_b[i] as i32 - cp_avg(g_r[i] as i32, g_r[dl] as i32) + cp_avg(rr[i] as i32, rr[dl] as i32)
            } else {
                g_b[i] as i32 - cp_avg(g_r[i - 1] as i32, g_r[i + CP_P] as i32) + cp_avg(rr[i - 1] as i32, rr[i + CP_P] as i32)
            };
            let ur = i - CP_P + 1;
            let b_r = if (bb[i] as i32 - bb[ur] as i32).abs() < (bb[i + 1] as i32 - bb[i - CP_P] as i32).abs() {
                g_r[i] as i32 - cp_avg(g_b[i] as i32, g_b[ur] as i32) + cp_avg(bb[i] as i32, bb[ur] as i32)
            } else {
                g_r[i] as i32 - cp_avg(g_b[i + 1] as i32, g_b[i - CP_P] as i32) + cp_avg(bb[i + 1] as i32, bb[i - CP_P] as i32)
            };

            let off = ((2 * y - 4) * CP_M + (2 * x - 4)) * 3;
            cp_put(curve, &mut image[off..off + 3], r_gr, gr[i] as i32, b_gr);
            cp_put(curve, &mut image[off + 3..off + 6], rr[i] as i32, g_r[i] as i32, b_r);
            cp_put(curve, &mut image[off + 3 * CP_M..off + 3 * CP_M + 3], r_b, g_b[i] as i32, bb[i] as i32);
            cp_put(curve, &mut image[off + 3 * CP_M + 3..off + 3 * CP_M + 6], r_gb, gb[i] as i32, b_gb);
        }
    }

    let mut s0 = 0u64;
    let mut s1 = 0u64;
    let mut s2 = 0u64;
    let mut hash = 0xcbf29ce484222325u64;
    for y in 1..(CP_M - 1) {
        for x in 1..(CP_M - 1) {
            for c in 0..3 {
                let at = (y * CP_M + x) * 3 + c;
                let b0 = cp_avg(cp_avg(image[at - 3 * CP_M - 3] as i32, image[at + 3 * CP_M - 3] as i32), image[at - 3] as i32);
                let b1 = cp_avg(cp_avg(image[at - 3 * CP_M] as i32, image[at + 3 * CP_M] as i32), image[at] as i32);
                let b2 = cp_avg(cp_avg(image[at - 3 * CP_M + 3] as i32, image[at + 3 * CP_M + 3] as i32), image[at + 3] as i32);
                let unsharp = cp_avg(cp_avg(b0, b2), b1);
                let v = (2 * image[at] as i32 - unsharp).clamp(0, 255) as u64;
                if c == 0 { s0 += v; } else if c == 1 { s1 += v; } else { s2 += v; }
                hash = (hash ^ v).wrapping_mul(0x100000001b3);
            }
        }
    }
    hash ^ (s0 + (s1 << 16) + (s2 << 32))
}

#[inline(always)]
fn cp_stage1_row(raw: &[u16], w: &mut CpWork, py: usize) {
    let slot = py & 3;
    unsafe {
        let rp0 = raw.as_ptr().add((2 * py + 2) * CP_N);
        let rp1 = rp0.add(CP_N);
        let gr = w.gr[slot].as_mut_ptr();
        let rr = w.rr[slot].as_mut_ptr();
        let bb = w.bb[slot].as_mut_ptr();
        let gb = w.gb[slot].as_mut_ptr();
        for x in 0..CP_P {
            let rx = 2 * x + 2;
            let br0 = (*rp0.add(rx - 2)).max(*rp0.add(rx + 2))
                .max((*rp0.sub(2 * CP_N).add(rx)).max(*rp0.add(2 * CP_N + rx)));
            *gr.add(x) = (*rp0.add(rx)).min(br0);
            let rx1 = rx + 1;
            let br1 = (*rp0.add(rx1 - 2)).max(*rp0.add(rx1 + 2))
                .max((*rp0.sub(2 * CP_N).add(rx1)).max(*rp0.add(2 * CP_N + rx1)));
            *rr.add(x) = (*rp0.add(rx1)).min(br1);
            let bb0 = (*rp1.add(rx - 2)).max(*rp1.add(rx + 2))
                .max((*rp1.sub(2 * CP_N).add(rx)).max(*rp1.add(2 * CP_N + rx)));
            *bb.add(x) = (*rp1.add(rx)).min(bb0);
            let bg1 = (*rp1.add(rx1 - 2)).max(*rp1.add(rx1 + 2))
                .max((*rp1.sub(2 * CP_N).add(rx1)).max(*rp1.add(2 * CP_N + rx1)));
            *gb.add(x) = (*rp1.add(rx1)).min(bg1);
        }
    }
}

#[inline(always)]
fn cp_stage2_row(w: &mut CpWork, py: usize) {
    let sm = (py - 1) & 3;
    let s0 = py & 3;
    let sp = (py + 1) & 3;
    unsafe {
        let gb_m = w.gb[sm].as_ptr();
        let gb_0 = w.gb[s0].as_ptr();
        let gr_0 = w.gr[s0].as_ptr();
        let gr_p = w.gr[sp].as_ptr();
        let g_r = w.g_r[s0].as_mut_ptr();
        let g_b = w.g_b[s0].as_mut_ptr();
        for x in 1..(CP_P - 1) {
            *g_r.add(x) = cp_green(*gb_m.add(x) as i32, *gb_0.add(x) as i32, *gr_0.add(x + 1) as i32, *gr_0.add(x) as i32);
            *g_b.add(x) = cp_green(*gr_p.add(x) as i32, *gr_0.add(x) as i32, *gb_0.add(x - 1) as i32, *gb_0.add(x) as i32);
        }
    }
}

#[inline(always)]
fn cp_sharpen_row(
    prev: &[u8; CP_M * 3],
    cur: &[u8; CP_M * 3],
    next: &[u8; CP_M * 3],
    vblur: &mut [u8; CP_M * 3],
    s0: &mut u64,
    s1: &mut u64,
    s2: &mut u64,
    hash: &mut u64,
) {
    unsafe {
        let pp = prev.as_ptr();
        let cp = cur.as_ptr();
        let np = next.as_ptr();
        let vb = vblur.as_mut_ptr();
        for k in 0..(CP_M * 3) {
            *vb.add(k) = cp_avg(cp_avg(*pp.add(k) as i32, *np.add(k) as i32), *cp.add(k) as i32) as u8;
        }
        let mut h = *hash;
        let mut c0 = *s0;
        let mut c1 = *s1;
        let mut c2 = *s2;
        for x in 1..(CP_M - 1) {
            let o = x * 3;
            let u0 = cp_avg(cp_avg(*vb.add(o - 3) as i32, *vb.add(o + 3) as i32), *vb.add(o) as i32);
            let v0 = (2 * *cp.add(o) as i32 - u0).clamp(0, 255) as u64;
            let u1 = cp_avg(cp_avg(*vb.add(o - 2) as i32, *vb.add(o + 4) as i32), *vb.add(o + 1) as i32);
            let v1 = (2 * *cp.add(o + 1) as i32 - u1).clamp(0, 255) as u64;
            let u2 = cp_avg(cp_avg(*vb.add(o - 1) as i32, *vb.add(o + 5) as i32), *vb.add(o + 2) as i32);
            let v2 = (2 * *cp.add(o + 2) as i32 - u2).clamp(0, 255) as u64;
            c0 += v0;
            c1 += v1;
            c2 += v2;
            h = (h ^ v0).wrapping_mul(0x100000001b3);
            h = (h ^ v1).wrapping_mul(0x100000001b3);
            h = (h ^ v2).wrapping_mul(0x100000001b3);
        }
        *s0 = c0; *s1 = c1; *s2 = c2; *hash = h;
    }
}

fn bench_camera_pipe_optimized(raw: &[u16], curve: &[u8; 1024], w: &mut CpWork) -> u64 {
    cp_stage1_row(raw, w, 0);
    cp_stage1_row(raw, w, 1);
    cp_stage1_row(raw, w, 2);
    cp_stage1_row(raw, w, 3);
    cp_stage2_row(w, 1);
    cp_stage2_row(w, 2);

    let mut s0 = 0u64;
    let mut s1 = 0u64;
    let mut s2 = 0u64;
    let mut hash = 0xcbf29ce484222325u64;

    for y in 2..(CP_P - 2) {
        cp_stage1_row(raw, w, y + 2);
        cp_stage2_row(w, y + 1);

        let sm = (y - 1) & 3;
        let sc = y & 3;
        let sp = (y + 1) & 3;
        let ry0 = 2 * y - 4;
        let ry1 = ry0 + 1;

        unsafe {
            let gr_c = w.gr[sc].as_ptr();
            let rr_c = w.rr[sc].as_ptr();
            let rr_p = w.rr[sp].as_ptr();
            let bb_m = w.bb[sm].as_ptr();
            let bb_c = w.bb[sc].as_ptr();
            let gb_c = w.gb[sc].as_ptr();
            let g_r_c = w.g_r[sc].as_ptr();
            let g_r_p = w.g_r[sp].as_ptr();
            let g_b_m = w.g_b[sm].as_ptr();
            let g_b_c = w.g_b[sc].as_ptr();
            let out0 = w.rgb[ry0 & 3].as_mut_ptr();
            let out1 = w.rgb[ry1 & 3].as_mut_ptr();
            let cp = curve.as_ptr();

            let put_ptr = |dst: *mut u8, r: i32, g: i32, b: i32| {
                let v0 = (CP_MATRIX[0][3] + CP_MATRIX[0][0] * r + CP_MATRIX[0][1] * g + CP_MATRIX[0][2] * b) >> 8;
                let v1 = (CP_MATRIX[1][3] + CP_MATRIX[1][0] * r + CP_MATRIX[1][1] * g + CP_MATRIX[1][2] * b) >> 8;
                let v2 = (CP_MATRIX[2][3] + CP_MATRIX[2][0] * r + CP_MATRIX[2][1] * g + CP_MATRIX[2][2] * b) >> 8;
                *dst = *cp.add(v0.clamp(0, 1023) as usize);
                *dst.add(1) = *cp.add(v1.clamp(0, 1023) as usize);
                *dst.add(2) = *cp.add(v2.clamp(0, 1023) as usize);
            };

            for x in 2..(CP_P - 2) {
                let grv = *gr_c.add(x) as i32;
                let rrv = *rr_c.add(x) as i32;
                let bbv = *bb_c.add(x) as i32;
                let gbv = *gb_c.add(x) as i32;
                let gr_v = *g_r_c.add(x) as i32;
                let gb_v = *g_b_c.add(x) as i32;

                let r_gr = grv - cp_avg(gr_v, *g_r_c.add(x - 1) as i32) + cp_avg(*rr_c.add(x - 1) as i32, rrv);
                let b_gr = grv - cp_avg(gb_v, *g_b_m.add(x) as i32) + cp_avg(bbv, *bb_m.add(x) as i32);
                let r_gb = gbv - cp_avg(gr_v, *g_r_p.add(x) as i32) + cp_avg(rrv, *rr_p.add(x) as i32);
                let b_gb = gbv - cp_avg(gb_v, *g_b_c.add(x + 1) as i32) + cp_avg(bbv, *bb_c.add(x + 1) as i32);

                let r_b = if (rrv - *rr_p.add(x - 1) as i32).abs() < (*rr_c.add(x - 1) as i32 - *rr_p.add(x) as i32).abs() {
                    gb_v - cp_avg(gr_v, *g_r_p.add(x - 1) as i32) + cp_avg(rrv, *rr_p.add(x - 1) as i32)
                } else {
                    gb_v - cp_avg(*g_r_c.add(x - 1) as i32, *g_r_p.add(x) as i32) + cp_avg(*rr_c.add(x - 1) as i32, *rr_p.add(x) as i32)
                };
                let b_r = if (bbv - *bb_m.add(x + 1) as i32).abs() < (*bb_c.add(x + 1) as i32 - *bb_m.add(x) as i32).abs() {
                    gr_v - cp_avg(gb_v, *g_b_m.add(x + 1) as i32) + cp_avg(bbv, *bb_m.add(x + 1) as i32)
                } else {
                    gr_v - cp_avg(*g_b_c.add(x + 1) as i32, *g_b_m.add(x) as i32) + cp_avg(*bb_c.add(x + 1) as i32, *bb_m.add(x) as i32)
                };

                let ox = (2 * x - 4) * 3;
                put_ptr(out0.add(ox), r_gr, grv, b_gr);
                put_ptr(out0.add(ox + 3), rrv, gr_v, b_r);
                put_ptr(out1.add(ox), r_b, gb_v, bbv);
                put_ptr(out1.add(ox + 3), r_gb, gbv, b_gb);
            }
        }

        if ry0 >= 2 {
            let p_idx = (ry0 - 2) & 3;
            let c_idx = (ry0 - 1) & 3;
            let n_idx = ry0 & 3;
            let prev = &w.rgb[p_idx];
            let cur = &w.rgb[c_idx];
            let next = &w.rgb[n_idx];
            cp_sharpen_row(prev, cur, next, &mut w.vblur, &mut s0, &mut s1, &mut s2, &mut hash);
        }
        if ry1 >= 2 {
            let p_idx = (ry1 - 2) & 3;
            let c_idx = (ry1 - 1) & 3;
            let n_idx = ry1 & 3;
            let prev = &w.rgb[p_idx];
            let cur = &w.rgb[c_idx];
            let next = &w.rgb[n_idx];
            cp_sharpen_row(prev, cur, next, &mut w.vblur, &mut s0, &mut s1, &mut s2, &mut hash);
        }
    }

    hash ^ (s0 + (s1 << 16) + (s2 << 32))
}

// ============================================================================
// 3. Non-Local Means Denoiser (96x96 dyadic f64, 7x7 search x 7x7 patch)
// ============================================================================
const NL_N: usize = 96;
const NL_RADIUS: usize = 3;
const NL_SIDE: usize = 7;
const NL_P: usize = NL_N + 2 * NL_RADIUS;
const NL_PAD: usize = NL_N + 4 * NL_RADIUS;

struct NlWork {
    sums: Vec<f64>,
    weights: Vec<f64>,
    diff_ring: [[f64; NL_P + 8]; 8],
    col_sum: [f64; NL_P + 8],
    pref: [f64; NL_P + 8],
}

#[inline(always)]
fn nl_clamp(i: isize, n: usize) -> usize {
    if i < 0 { 0 } else if (i as usize) >= n { n - 1 } else { i as usize }
}

#[inline(always)]
fn nl_pixel(img: &[f64], x: isize, y: isize) -> f64 {
    img[nl_clamp(y, NL_N) * NL_N + nl_clamp(x, NL_N)]
}

#[inline(always)]
fn nl_weight(dist: f64) -> f64 {
    let mut w = 1.0 - dist / 180.0;
    if w < 0.0 { return 0.0; }
    w *= w; w *= w; w *= w; w *= w;
    w *= w; w *= w; w *= w; w *= w;
    w
}

fn nl_make() -> (Vec<f64>, Vec<f64>) {
    let mut img = vec![0.0f64; NL_N * NL_N];
    let mut seed = 42u64;
    for y in 0..NL_N {
        for x in 0..NL_N {
            let grad = (768 * (x + y)) / (2 * NL_N);
            let noise = (splitmix64_next(&mut seed) >> 56) as usize;
            img[y * NL_N + x] = (grad + noise) as f64 * (1.0 / 1024.0);
        }
    }
    let mut pad = vec![0.0f64; NL_PAD * NL_PAD];
    for y in 0..NL_PAD {
        let sy = nl_clamp(y as isize - (2 * NL_RADIUS) as isize, NL_N);
        for x in 0..NL_PAD {
            let sx = nl_clamp(x as isize - (2 * NL_RADIUS) as isize, NL_N);
            pad[y * NL_PAD + x] = img[sy * NL_N + sx];
        }
    }
    (img, pad)
}

fn bench_nl_means_idiomatic(img: &[f64]) -> u64 {
    let mut differences = vec![0.0f64; NL_P * NL_P];
    let mut columns = vec![0.0f64; NL_N * NL_P];
    let mut sums = vec![0.0f64; NL_N * NL_N];
    let mut weights = vec![0.0f64; NL_N * NL_N];

    for dy in -(NL_RADIUS as isize)..=(NL_RADIUS as isize) {
        for dx in -(NL_RADIUS as isize)..=(NL_RADIUS as isize) {
            for y in 0..NL_P {
                for x in 0..NL_P {
                    let d = nl_pixel(img, x as isize - NL_RADIUS as isize, y as isize - NL_RADIUS as isize)
                        - nl_pixel(img, x as isize - NL_RADIUS as isize + dx, y as isize - NL_RADIUS as isize + dy);
                    differences[y * NL_P + x] = d * d;
                }
            }
            for y in 0..NL_N {
                for x in 0..NL_P {
                    let mut s = 0.0f64;
                    for t in 0..NL_SIDE {
                        s += differences[(y + t) * NL_P + x];
                    }
                    columns[y * NL_P + x] = s;
                }
            }
            for y in 0..NL_N {
                for x in 0..NL_N {
                    let mut dist = 0.0f64;
                    for t in 0..NL_SIDE {
                        dist += columns[y * NL_P + x + t];
                    }
                    let w = nl_weight(dist);
                    sums[y * NL_N + x] += w * nl_pixel(img, x as isize + dx, y as isize + dy);
                    weights[y * NL_N + x] += w;
                }
            }
        }
    }

    let mut sum = 0u64;
    for i in 0..(NL_N * NL_N) {
        sum += (sums[i] / weights[i] * 255.0 + 0.5) as i64 as u64;
    }
    sum
}

fn bench_nl_means_optimized(img: &[f64], pad: &[f64], w: &mut NlWork) -> u64 {
    w.sums.fill(0.0);
    w.weights.fill(0.0);

    unsafe {
        let sp = w.sums.as_mut_ptr();
        let wp = w.weights.as_mut_ptr();
        let pp = pad.as_ptr();
        let csp = w.col_sum.as_mut_ptr();
        let prp = w.pref.as_mut_ptr();

        #[cfg(target_arch = "x86_64")]
        let (v_one, v_zero, v_180) = {
            use std::arch::x86_64::*;
            (_mm256_set1_pd(1.0), _mm256_setzero_pd(), _mm256_set1_pd(180.0))
        };
        #[cfg(target_arch = "aarch64")]
        let (v_one, v_zero, v_180) = {
            use std::arch::aarch64::*;
            (vdupq_n_f64(1.0), vdupq_n_f64(0.0), vdupq_n_f64(180.0))
        };

        for dy in -(NL_RADIUS as isize)..=(NL_RADIUS as isize) {
            for dx in -(NL_RADIUS as isize)..=(NL_RADIUS as isize) {
                if dx == 0 && dy == 0 {
                    for i in 0..(NL_N * NL_N) {
                        *sp.add(i) += *img.get_unchecked(i);
                        *wp.add(i) += 1.0;
                    }
                    continue;
                }

                w.col_sum[..NL_P].fill(0.0);
                for ry in 0..NL_SIDE {
                    let a = pp.add((ry + NL_RADIUS) * NL_PAD + NL_RADIUS);
                    let b = pp.add(((ry + NL_RADIUS) as isize + dy) as usize * NL_PAD + (NL_RADIUS as isize + dx) as usize);
                    let dr = w.diff_ring[ry & 7].as_mut_ptr();
                    let mut x = 0usize;
                    #[cfg(target_arch = "x86_64")]
                    {
                        use std::arch::x86_64::*;
                        while x + 4 <= NL_P {
                            let d = _mm256_sub_pd(_mm256_loadu_pd(a.add(x)), _mm256_loadu_pd(b.add(x)));
                            let d2 = _mm256_mul_pd(d, d);
                            _mm256_storeu_pd(dr.add(x), d2);
                            _mm256_storeu_pd(csp.add(x), _mm256_add_pd(_mm256_loadu_pd(csp.add(x)), d2));
                            x += 4;
                        }
                    }
                    #[cfg(target_arch = "aarch64")]
                    {
                        use std::arch::aarch64::*;
                        while x + 4 <= NL_P {
                            let d0 = vsubq_f64(vld1q_f64(a.add(x)), vld1q_f64(b.add(x)));
                            let d1 = vsubq_f64(vld1q_f64(a.add(x + 2)), vld1q_f64(b.add(x + 2)));
                            let d2_0 = vmulq_f64(d0, d0);
                            let d2_1 = vmulq_f64(d1, d1);
                            vst1q_f64(dr.add(x), d2_0);
                            vst1q_f64(dr.add(x + 2), d2_1);
                            vst1q_f64(csp.add(x), vaddq_f64(vld1q_f64(csp.add(x)), d2_0));
                            vst1q_f64(csp.add(x + 2), vaddq_f64(vld1q_f64(csp.add(x + 2)), d2_1));
                            x += 4;
                        }
                        while x + 2 <= NL_P {
                            let d0 = vsubq_f64(vld1q_f64(a.add(x)), vld1q_f64(b.add(x)));
                            let d2_0 = vmulq_f64(d0, d0);
                            vst1q_f64(dr.add(x), d2_0);
                            vst1q_f64(csp.add(x), vaddq_f64(vld1q_f64(csp.add(x)), d2_0));
                            x += 2;
                        }
                    }
                    while x < NL_P {
                        let d = *a.add(x) - *b.add(x);
                        let d2 = d * d;
                        *dr.add(x) = d2;
                        *csp.add(x) += d2;
                        x += 1;
                    }
                }

                for y in 0..NL_N {
                    if y > 0 {
                        let add_y = y + NL_SIDE - 1;
                        let a = pp.add((add_y + NL_RADIUS) * NL_PAD + NL_RADIUS);
                        let b = pp.add(((add_y + NL_RADIUS) as isize + dy) as usize * NL_PAD + (NL_RADIUS as isize + dx) as usize);
                        let dr_new = w.diff_ring[add_y & 7].as_mut_ptr();
                        let dr_old = w.diff_ring[(y - 1) & 7].as_ptr();
                        let mut x = 0usize;
                        #[cfg(target_arch = "x86_64")]
                        {
                            use std::arch::x86_64::*;
                            while x + 4 <= NL_P {
                                let d = _mm256_sub_pd(_mm256_loadu_pd(a.add(x)), _mm256_loadu_pd(b.add(x)));
                                let d2 = _mm256_mul_pd(d, d);
                                let old = _mm256_loadu_pd(dr_old.add(x));
                                _mm256_storeu_pd(dr_new.add(x), d2);
                                _mm256_storeu_pd(csp.add(x), _mm256_add_pd(_mm256_sub_pd(_mm256_loadu_pd(csp.add(x)), old), d2));
                                x += 4;
                            }
                        }
                        #[cfg(target_arch = "aarch64")]
                        {
                            use std::arch::aarch64::*;
                            while x + 4 <= NL_P {
                                let d0 = vsubq_f64(vld1q_f64(a.add(x)), vld1q_f64(b.add(x)));
                                let d1 = vsubq_f64(vld1q_f64(a.add(x + 2)), vld1q_f64(b.add(x + 2)));
                                let d2_0 = vmulq_f64(d0, d0);
                                let d2_1 = vmulq_f64(d1, d1);
                                let old0 = vld1q_f64(dr_old.add(x));
                                let old1 = vld1q_f64(dr_old.add(x + 2));
                                vst1q_f64(dr_new.add(x), d2_0);
                                vst1q_f64(dr_new.add(x + 2), d2_1);
                                vst1q_f64(csp.add(x), vaddq_f64(vsubq_f64(vld1q_f64(csp.add(x)), old0), d2_0));
                                vst1q_f64(csp.add(x + 2), vaddq_f64(vsubq_f64(vld1q_f64(csp.add(x + 2)), old1), d2_1));
                                x += 4;
                            }
                            while x + 2 <= NL_P {
                                let d0 = vsubq_f64(vld1q_f64(a.add(x)), vld1q_f64(b.add(x)));
                                let d2_0 = vmulq_f64(d0, d0);
                                let old0 = vld1q_f64(dr_old.add(x));
                                vst1q_f64(dr_new.add(x), d2_0);
                                vst1q_f64(csp.add(x), vaddq_f64(vsubq_f64(vld1q_f64(csp.add(x)), old0), d2_0));
                                x += 2;
                            }
                        }
                        while x < NL_P {
                            let d = *a.add(x) - *b.add(x);
                            let d2 = d * d;
                            let old = *dr_old.add(x);
                            *dr_new.add(x) = d2;
                            *csp.add(x) = (*csp.add(x) - old) + d2;
                            x += 1;
                        }
                    }

                    let mut acc = 0.0f64;
                    *prp = 0.0;
                    for px in 0..NL_P {
                        acc += *csp.add(px);
                        *prp.add(px + 1) = acc;
                    }

                    let s_row = sp.add(y * NL_N);
                    let w_row = wp.add(y * NL_N);
                    let nbr = pp.add(((y + 2 * NL_RADIUS) as isize + dy) as usize * NL_PAD + ((2 * NL_RADIUS) as isize + dx) as usize);

                    let mut x = 0usize;
                    #[cfg(target_arch = "x86_64")]
                    {
                        use std::arch::x86_64::*;
                        while x + 8 <= NL_N {
                            let vd0 = _mm256_sub_pd(_mm256_loadu_pd(prp.add(x + NL_SIDE)), _mm256_loadu_pd(prp.add(x)));
                            let vd1 = _mm256_sub_pd(_mm256_loadu_pd(prp.add(x + 4 + NL_SIDE)), _mm256_loadu_pd(prp.add(x + 4)));
                            let mut vw0 = _mm256_max_pd(_mm256_sub_pd(v_one, _mm256_div_pd(vd0, v_180)), v_zero);
                            let mut vw1 = _mm256_max_pd(_mm256_sub_pd(v_one, _mm256_div_pd(vd1, v_180)), v_zero);
                            vw0 = _mm256_mul_pd(vw0, vw0); vw1 = _mm256_mul_pd(vw1, vw1);
                            vw0 = _mm256_mul_pd(vw0, vw0); vw1 = _mm256_mul_pd(vw1, vw1);
                            vw0 = _mm256_mul_pd(vw0, vw0); vw1 = _mm256_mul_pd(vw1, vw1);
                            vw0 = _mm256_mul_pd(vw0, vw0); vw1 = _mm256_mul_pd(vw1, vw1);
                            vw0 = _mm256_mul_pd(vw0, vw0); vw1 = _mm256_mul_pd(vw1, vw1);
                            vw0 = _mm256_mul_pd(vw0, vw0); vw1 = _mm256_mul_pd(vw1, vw1);
                            vw0 = _mm256_mul_pd(vw0, vw0); vw1 = _mm256_mul_pd(vw1, vw1);
                            vw0 = _mm256_mul_pd(vw0, vw0); vw1 = _mm256_mul_pd(vw1, vw1);
                            _mm256_storeu_pd(s_row.add(x), _mm256_add_pd(_mm256_loadu_pd(s_row.add(x)), _mm256_mul_pd(vw0, _mm256_loadu_pd(nbr.add(x)))));
                            _mm256_storeu_pd(w_row.add(x), _mm256_add_pd(_mm256_loadu_pd(w_row.add(x)), vw0));
                            _mm256_storeu_pd(s_row.add(x + 4), _mm256_add_pd(_mm256_loadu_pd(s_row.add(x + 4)), _mm256_mul_pd(vw1, _mm256_loadu_pd(nbr.add(x + 4)))));
                            _mm256_storeu_pd(w_row.add(x + 4), _mm256_add_pd(_mm256_loadu_pd(w_row.add(x + 4)), vw1));
                            x += 8;
                        }
                    }
                    #[cfg(target_arch = "aarch64")]
                    {
                        use std::arch::aarch64::*;
                        while x + 8 <= NL_N {
                            let vd0 = vsubq_f64(vld1q_f64(prp.add(x + NL_SIDE)), vld1q_f64(prp.add(x)));
                            let vd1 = vsubq_f64(vld1q_f64(prp.add(x + 2 + NL_SIDE)), vld1q_f64(prp.add(x + 2)));
                            let vd2 = vsubq_f64(vld1q_f64(prp.add(x + 4 + NL_SIDE)), vld1q_f64(prp.add(x + 4)));
                            let vd3 = vsubq_f64(vld1q_f64(prp.add(x + 6 + NL_SIDE)), vld1q_f64(prp.add(x + 6)));
                            let mut vw0 = vmaxq_f64(vsubq_f64(v_one, vdivq_f64(vd0, v_180)), v_zero);
                            let mut vw1 = vmaxq_f64(vsubq_f64(v_one, vdivq_f64(vd1, v_180)), v_zero);
                            let mut vw2 = vmaxq_f64(vsubq_f64(v_one, vdivq_f64(vd2, v_180)), v_zero);
                            let mut vw3 = vmaxq_f64(vsubq_f64(v_one, vdivq_f64(vd3, v_180)), v_zero);
                            vw0 = vmulq_f64(vw0, vw0); vw1 = vmulq_f64(vw1, vw1); vw2 = vmulq_f64(vw2, vw2); vw3 = vmulq_f64(vw3, vw3);
                            vw0 = vmulq_f64(vw0, vw0); vw1 = vmulq_f64(vw1, vw1); vw2 = vmulq_f64(vw2, vw2); vw3 = vmulq_f64(vw3, vw3);
                            vw0 = vmulq_f64(vw0, vw0); vw1 = vmulq_f64(vw1, vw1); vw2 = vmulq_f64(vw2, vw2); vw3 = vmulq_f64(vw3, vw3);
                            vw0 = vmulq_f64(vw0, vw0); vw1 = vmulq_f64(vw1, vw1); vw2 = vmulq_f64(vw2, vw2); vw3 = vmulq_f64(vw3, vw3);
                            vw0 = vmulq_f64(vw0, vw0); vw1 = vmulq_f64(vw1, vw1); vw2 = vmulq_f64(vw2, vw2); vw3 = vmulq_f64(vw3, vw3);
                            vw0 = vmulq_f64(vw0, vw0); vw1 = vmulq_f64(vw1, vw1); vw2 = vmulq_f64(vw2, vw2); vw3 = vmulq_f64(vw3, vw3);
                            vw0 = vmulq_f64(vw0, vw0); vw1 = vmulq_f64(vw1, vw1); vw2 = vmulq_f64(vw2, vw2); vw3 = vmulq_f64(vw3, vw3);
                            vw0 = vmulq_f64(vw0, vw0); vw1 = vmulq_f64(vw1, vw1); vw2 = vmulq_f64(vw2, vw2); vw3 = vmulq_f64(vw3, vw3);
                            vst1q_f64(s_row.add(x), vaddq_f64(vld1q_f64(s_row.add(x)), vmulq_f64(vw0, vld1q_f64(nbr.add(x)))));
                            vst1q_f64(w_row.add(x), vaddq_f64(vld1q_f64(w_row.add(x)), vw0));
                            vst1q_f64(s_row.add(x + 2), vaddq_f64(vld1q_f64(s_row.add(x + 2)), vmulq_f64(vw1, vld1q_f64(nbr.add(x + 2)))));
                            vst1q_f64(w_row.add(x + 2), vaddq_f64(vld1q_f64(w_row.add(x + 2)), vw1));
                            vst1q_f64(s_row.add(x + 4), vaddq_f64(vld1q_f64(s_row.add(x + 4)), vmulq_f64(vw2, vld1q_f64(nbr.add(x + 4)))));
                            vst1q_f64(w_row.add(x + 4), vaddq_f64(vld1q_f64(w_row.add(x + 4)), vw2));
                            vst1q_f64(s_row.add(x + 6), vaddq_f64(vld1q_f64(s_row.add(x + 6)), vmulq_f64(vw3, vld1q_f64(nbr.add(x + 6)))));
                            vst1q_f64(w_row.add(x + 6), vaddq_f64(vld1q_f64(w_row.add(x + 6)), vw3));
                            x += 8;
                        }
                    }
                    while x < NL_N {
                        let dist = *prp.add(x + NL_SIDE) - *prp.add(x);
                        let wt = nl_weight(dist);
                        *s_row.add(x) += wt * *nbr.add(x);
                        *w_row.add(x) += wt;
                        x += 1;
                    }
                }
            }
        }
    }

    let mut sum = 0u64;
    for i in 0..(NL_N * NL_N) {
        sum += (w.sums[i] / w.weights[i] * 255.0 + 0.5) as i64 as u64;
    }
    sum
}

// ============================================================================
// 4. Jacobi-2D 5-Point Stencil (256x256 f64 x 30 steps)
// ============================================================================
const JAC_N: usize = 256;
const JAC_STEPS: usize = 30;

struct JacWork {
    a: Vec<f64>,
    b_ring: [[f64; JAC_N]; 3],
}

fn jac_make() -> (Vec<f64>, Vec<f64>) {
    let mut a = vec![0.0f64; JAC_N * JAC_N];
    let mut b = vec![0.0f64; JAC_N * JAC_N];
    let inv_n = 1.0 / JAC_N as f64;
    for i in 0..JAC_N {
        for j in 0..JAC_N {
            a[i * JAC_N + j] = (i * (j + 2) + 2) as f64 * inv_n;
            b[i * JAC_N + j] = (i * (j + 3) + 3) as f64 * inv_n;
        }
    }
    (a, b)
}

fn jac_step_idi(from: &[f64], to: &mut [f64]) {
    for i in 1..(JAC_N - 1) {
        let r = i * JAC_N;
        for j in 1..(JAC_N - 1) {
            to[r + j] = 0.2 * ((((from[r + j] + from[r + j - 1]) + from[r + j + 1])
                + from[r + JAC_N + j]) + from[r - JAC_N + j]);
        }
    }
}

fn bench_jacobi_2d_idiomatic(init_a: &[f64], init_b: &[f64]) -> u64 {
    let mut a = init_a.to_vec();
    let mut b = init_b.to_vec();
    for _ in 0..JAC_STEPS {
        jac_step_idi(&a, &mut b);
        jac_step_idi(&b, &mut a);
    }
    let mut sum = 0.0f64;
    for &v in &a {
        sum += v;
    }
    ((sum / (JAC_N * JAC_N) as f64) * 1_000_000.0 + 0.5) as i64 as u64
}

#[inline(always)]
unsafe fn jac_stencil_row_opt(r_up: *const f64, r_mid: *const f64, r_dn: *const f64, dst: *mut f64) {
    let mut j = 1usize;
    #[cfg(target_arch = "x86_64")]
    {
        use std::arch::x86_64::*;
        let v02 = _mm256_set1_pd(0.2);
        while j + 4 <= JAC_N - 1 {
            let vc = _mm256_loadu_pd(r_mid.add(j));
            let vl = _mm256_loadu_pd(r_mid.add(j - 1));
            let vr = _mm256_loadu_pd(r_mid.add(j + 1));
            let vd = _mm256_loadu_pd(r_dn.add(j));
            let vu = _mm256_loadu_pd(r_up.add(j));
            let mut s = _mm256_add_pd(vc, vl);
            s = _mm256_add_pd(s, vr);
            s = _mm256_add_pd(s, vd);
            s = _mm256_add_pd(s, vu);
            _mm256_storeu_pd(dst.add(j), _mm256_mul_pd(v02, s));
            j += 4;
        }
    }
    #[cfg(target_arch = "aarch64")]
    {
        use std::arch::aarch64::*;
        let v02 = vdupq_n_f64(0.2);
        while j + 4 <= JAC_N - 1 {
            let vc0 = vld1q_f64(r_mid.add(j));
            let vl0 = vld1q_f64(r_mid.add(j - 1));
            let vr0 = vld1q_f64(r_mid.add(j + 1));
            let vd0 = vld1q_f64(r_dn.add(j));
            let vu0 = vld1q_f64(r_up.add(j));
            let mut s0 = vaddq_f64(vc0, vl0);
            s0 = vaddq_f64(s0, vr0);
            s0 = vaddq_f64(s0, vd0);
            s0 = vaddq_f64(s0, vu0);
            vst1q_f64(dst.add(j), vmulq_f64(v02, s0));

            let vc1 = vld1q_f64(r_mid.add(j + 2));
            let vl1 = vld1q_f64(r_mid.add(j + 1));
            let vr1 = vld1q_f64(r_mid.add(j + 3));
            let vd1 = vld1q_f64(r_dn.add(j + 2));
            let vu1 = vld1q_f64(r_up.add(j + 2));
            let mut s1 = vaddq_f64(vc1, vl1);
            s1 = vaddq_f64(s1, vr1);
            s1 = vaddq_f64(s1, vd1);
            s1 = vaddq_f64(s1, vu1);
            vst1q_f64(dst.add(j + 2), vmulq_f64(v02, s1));
            j += 4;
        }
        while j + 2 <= JAC_N - 1 {
            let vc = vld1q_f64(r_mid.add(j));
            let vl = vld1q_f64(r_mid.add(j - 1));
            let vr = vld1q_f64(r_mid.add(j + 1));
            let vd = vld1q_f64(r_dn.add(j));
            let vu = vld1q_f64(r_up.add(j));
            let mut s = vaddq_f64(vc, vl);
            s = vaddq_f64(s, vr);
            s = vaddq_f64(s, vd);
            s = vaddq_f64(s, vu);
            vst1q_f64(dst.add(j), vmulq_f64(v02, s));
            j += 2;
        }
    }
    while j < JAC_N - 1 {
        *dst.add(j) = 0.2 * ((((*r_mid.add(j) + *r_mid.add(j - 1)) + *r_mid.add(j + 1))
            + *r_dn.add(j)) + *r_up.add(j));
        j += 1;
    }
}

fn bench_jacobi_2d_optimized(init_a: &[f64], init_b: &[f64], w: &mut JacWork) -> u64 {
    w.a.copy_from_slice(init_a);
    unsafe {
        let ap = w.a.as_mut_ptr();
        let bp_init = init_b.as_ptr();
        let b_bot = bp_init.add((JAC_N - 1) * JAC_N);
        let r0 = w.b_ring[0].as_mut_ptr();
        let r1 = w.b_ring[1].as_mut_ptr();
        let r2 = w.b_ring[2].as_mut_ptr();

        for _ in 0..JAC_STEPS {
            let mut b_prev = r0;
            let mut b_cur = r1;
            let mut b_next = r2;

            std::ptr::copy_nonoverlapping(bp_init, b_prev, JAC_N);
            *b_cur = *bp_init.add(JAC_N);
            *b_cur.add(JAC_N - 1) = *bp_init.add(2 * JAC_N - 1);
            jac_stencil_row_opt(ap, ap.add(JAC_N), ap.add(2 * JAC_N), b_cur);

            for i in 2..(JAC_N - 1) {
                *b_next = *bp_init.add(i * JAC_N);
                *b_next.add(JAC_N - 1) = *bp_init.add(i * JAC_N + JAC_N - 1);
                jac_stencil_row_opt(ap.add((i - 1) * JAC_N), ap.add(i * JAC_N), ap.add((i + 1) * JAC_N), b_next);
                jac_stencil_row_opt(b_prev, b_cur, b_next, ap.add((i - 1) * JAC_N));
                let tmp = b_prev;
                b_prev = b_cur;
                b_cur = b_next;
                b_next = tmp;
            }
            jac_stencil_row_opt(b_prev, b_cur, b_bot, ap.add((JAC_N - 2) * JAC_N));
        }
    }

    let mut sum = 0.0f64;
    for &v in &w.a {
        sum += v;
    }
    ((sum / (JAC_N * JAC_N) as f64) * 1_000_000.0 + 0.5) as i64 as u64
}

fn main() {
    let bg_img = bg_make();
    let mut bg_work = BgWork {
        s0: vec![0u32; BG_CELLS + 8],
        s1: vec![0u32; BG_CELLS + 8],
        c0: vec![0u32; BG_CELLS + 8],
        c1: vec![0u32; BG_CELLS + 8],
    };

    let (cp_raw, cp_curve) = cp_make();
    let mut cp_work = Box::new(CpWork {
        gr: [[0u16; CP_P]; 4],
        rr: [[0u16; CP_P]; 4],
        bb: [[0u16; CP_P]; 4],
        gb: [[0u16; CP_P]; 4],
        g_r: [[0u16; CP_P]; 4],
        g_b: [[0u16; CP_P]; 4],
        rgb: [[0u8; CP_M * 3]; 4],
        vblur: [0u8; CP_M * 3],
    });

    let (nl_img, nl_pad) = nl_make();
    let mut nl_work = Box::new(NlWork {
        sums: vec![0.0f64; NL_N * NL_N],
        weights: vec![0.0f64; NL_N * NL_N],
        diff_ring: [[0.0f64; NL_P + 8]; 8],
        col_sum: [0.0f64; NL_P + 8],
        pref: [0.0f64; NL_P + 8],
    });

    let (jac_a, jac_b) = jac_make();
    let mut jac_work = JacWork {
        a: vec![0.0f64; JAC_N * JAC_N],
        b_ring: [[0.0f64; JAC_N]; 3],
    };

    bench_run("bilateral_grid", "idiomatic", || bench_bilateral_grid_idiomatic(&bg_img), 15_000_000, 15);
    bench_run("bilateral_grid", "optimized", || bench_bilateral_grid_optimized(&bg_img, &mut bg_work), 15_000_000, 15);
    bench_run("camera_pipe", "idiomatic", || bench_camera_pipe_idiomatic(&cp_raw, &cp_curve), 15_000_000, 15);
    bench_run("camera_pipe", "optimized", || bench_camera_pipe_optimized(&cp_raw, &cp_curve, &mut cp_work), 15_000_000, 15);
    bench_run("nl_means", "idiomatic", || bench_nl_means_idiomatic(&nl_img), 15_000_000, 15);
    bench_run("nl_means", "optimized", || bench_nl_means_optimized(&nl_img, &nl_pad, &mut nl_work), 15_000_000, 15);
    bench_run("jacobi_2d", "idiomatic", || bench_jacobi_2d_idiomatic(&jac_a, &jac_b), 15_000_000, 15);
    bench_run("jacobi_2d", "optimized", || bench_jacobi_2d_optimized(&jac_a, &jac_b, &mut jac_work), 15_000_000, 15);
}

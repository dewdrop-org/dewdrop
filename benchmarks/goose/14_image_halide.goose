import std;
import math;
import os;
import bench_common;

// Suite 14: Halide Image Pipelines & 2D Stencils
// 1. bilateral_grid (256x256 u8 -> 34x34x17 3D grid: f64 generic blur vs u32 branchless blur + fused fixed-point slice)
// 2. camera_pipe    (384x384 Bayer raw -> 370x370 sharpened RGB: full-frame multi-stage vs L1 rolling-row fused pipeline)
// 3. nl_means       (96x96 dyadic f64, 7x7 search x 7x7 patch: O(R) clamped vs padded L1 sliding-window + vectorized weight)
// 4. jacobi_2d      (256x256 f64 x 30 steps: full-grid ping-pong vs 2-step L1 wavefront fusion + SIMD stencil)

// ============================================================================
// 1. Bilateral Grid
// ============================================================================
let BG_N = 256;
let BG_CELL = 8;
let BG_LEVELS = 16;
let BG_DEPTH = 17;
let BG_W = 34;
let BG_CELLS = 19652;

fn bg_init(img: u8[>..]&) {
    img.resize(BG_N * BG_N, 0);
    var seed: u64 = 42;
    for y in BG_N {
        for x in BG_N {
            let square = ((x / 32 + y / 32) % 2) * 128;
            let noise = (splitmix64_next(seed) >> 59) as i64;
            let val = (x + y) * 96 / BG_N + square + noise - 16;
            img[y * BG_N + x] = clamp(val, 0, 255) as! u8;
        }
    }
}

fn bg_blur_idi(from: const f64[:], to: f64[:], stride: i64, extent: i64) {
    let weights = [1.0, 4.0, 6.0, 4.0, 1.0];
    for i in to.len {
        let at = (i / stride) % extent;
        var sum = 0.0;
        for k in -2..3 {
            if at + k >= 0 && at + k < extent {
                sum += weights[k + 2] * from[i + k * stride];
            }
        }
        to[i] = sum;
    }
}

fn bg_blur_grid_idi(grid: f64[:], blurred: f64[:]) {
    bg_blur_idi(grid, blurred, 1, BG_DEPTH);
    bg_blur_idi(blurred, grid, BG_DEPTH, BG_W);
    bg_blur_idi(grid, blurred, BG_DEPTH * BG_W, BG_W);
}

inline fn bg_lerp(a: f64, b: f64, t: f64) -> f64 {
    return a + (b - a) * t;
}

fn bg_sample_idi(grid: const f64[:], x: i64, y: i64, k: i64) -> f64 {
    let i = ((y / BG_CELL) * BG_W + x / BG_CELL) * BG_DEPTH + k / BG_LEVELS;
    let across = BG_DEPTH;
    let down = BG_W * BG_DEPTH;
    let tx = (x % BG_CELL) as f64 / (BG_CELL as f64);
    let ty = (y % BG_CELL) as f64 / (BG_CELL as f64);
    let tz = (k % BG_LEVELS) as f64 / (BG_LEVELS as f64);
    let low = bg_lerp(
        bg_lerp(grid[i], grid[i + across], tx),
        bg_lerp(grid[i + down], grid[i + down + across], tx),
        ty);
    let high = bg_lerp(
        bg_lerp(grid[i + 1], grid[i + 1 + across], tx),
        bg_lerp(grid[i + 1 + down], grid[i + 1 + down + across], tx),
        ty);
    return bg_lerp(low, high, tz);
}

fn bench_bilateral_grid_idiomatic(img: const u8[:]) -> u64 {
    var sums: f64[>..] = [];
    var counts: f64[>..] = [];
    var blurred_sums: f64[>..] = [];
    var blurred_counts: f64[>..] = [];
    sums.resize(BG_CELLS, 0.0);
    counts.resize(BG_CELLS, 0.0);
    blurred_sums.resize(BG_CELLS, 0.0);
    blurred_counts.resize(BG_CELLS, 0.0);

    for y in BG_N {
        for x in BG_N {
            let k = img[y * BG_N + x] as i64;
            let idx = (((y + 4) / BG_CELL) * BG_W + (x + 4) / BG_CELL) * BG_DEPTH + (k + 8) / BG_LEVELS;
            sums[idx] += k as f64;
            counts[idx] += 1.0;
        }
    }

    bg_blur_grid_idi(sums, blurred_sums);
    bg_blur_grid_idi(counts, blurred_counts);

    var total: u64 = 0;
    var change: u64 = 0;
    for y in BG_N {
        for x in BG_N {
            let k = img[y * BG_N + x] as i64;
            let smoothed = bg_sample_idi(blurred_sums, x, y, k) / bg_sample_idi(blurred_counts, x, y, k);
            let rounded = (smoothed + 0.5) as i64;
            total += rounded as! u64;
            change += abs(rounded - k) as! u64;
        }
    }
    return (total << 32) ^ change;
}

fn bg_blur_u32_opt(grid: u32[:], tmp: u32[:]) {
    let row_stride = BG_W * BG_DEPTH;
    // Pass 1: Z axis
    for xy in (BG_W * BG_W) {
        let base = xy * BG_DEPTH;
        tmp[base] = 6 * grid[base] + 4 * grid[base + 1] + grid[base + 2];
        tmp[base + 1] = 4 * grid[base] + 6 * grid[base + 1] + 4 * grid[base + 2] + grid[base + 3];
        for z in 2..(BG_DEPTH - 2) {
            tmp[base + z] = grid[base + z - 2] + 4 * (grid[base + z - 1] + grid[base + z + 1])
                          + 6 * grid[base + z] + grid[base + z + 2];
        }
        tmp[base + 15] = grid[base + 13] + 4 * grid[base + 14] + 6 * grid[base + 15] + 4 * grid[base + 16];
        tmp[base + 16] = grid[base + 14] + 4 * grid[base + 15] + 6 * grid[base + 16];
    }

    // Pass 2: X axis
    for gy in BG_W {
        let r = gy * row_stride;
        for z in BG_DEPTH {
            grid[r + z] = 6 * tmp[r + z] + 4 * tmp[r + BG_DEPTH + z] + tmp[r + 2 * BG_DEPTH + z];
            grid[r + BG_DEPTH + z] = 4 * tmp[r + z] + 6 * tmp[r + BG_DEPTH + z]
                                   + 4 * tmp[r + 2 * BG_DEPTH + z] + tmp[r + 3 * BG_DEPTH + z];
        }
        for gx in 2..(BG_W - 2) {
            let p = r + gx * BG_DEPTH;
            for z in BG_DEPTH {
                grid[p + z] = tmp[p - 2 * BG_DEPTH + z] + 4 * (tmp[p - BG_DEPTH + z] + tmp[p + BG_DEPTH + z])
                            + 6 * tmp[p + z] + tmp[p + 2 * BG_DEPTH + z];
            }
        }
        let be = r + (BG_W - 2) * BG_DEPTH;
        for z in BG_DEPTH {
            grid[be + z] = tmp[be - 2 * BG_DEPTH + z] + 4 * tmp[be - BG_DEPTH + z]
                         + 6 * tmp[be + z] + 4 * tmp[be + BG_DEPTH + z];
            grid[be + BG_DEPTH + z] = tmp[be - BG_DEPTH + z] + 4 * tmp[be + z] + 6 * tmp[be + BG_DEPTH + z];
        }
    }

    // Pass 3: Y axis
    for i in row_stride {
        tmp[i] = 6 * grid[i] + 4 * grid[row_stride + i] + grid[2 * row_stride + i];
        tmp[row_stride + i] = 4 * grid[i] + 6 * grid[row_stride + i]
                            + 4 * grid[2 * row_stride + i] + grid[3 * row_stride + i];
    }
    for gy in 2..(BG_W - 2) {
        let p = gy * row_stride;
        for i in row_stride {
            tmp[p + i] = grid[p - 2 * row_stride + i] + 4 * (grid[p - row_stride + i] + grid[p + row_stride + i])
                       + 6 * grid[p + i] + grid[p + 2 * row_stride + i];
        }
    }
    let by = (BG_W - 2) * row_stride;
    for i in row_stride {
        tmp[by + i] = grid[by - 2 * row_stride + i] + 4 * grid[by - row_stride + i]
                    + 6 * grid[by + i] + 4 * grid[by + row_stride + i];
        tmp[by + row_stride + i] = grid[by - row_stride + i] + 4 * grid[by + i] + 6 * grid[by + row_stride + i];
    }
}

fn bench_bilateral_grid_optimized(
    img: const u8[:], s0: u32[:], s1: u32[:], c0: u32[:], c1: u32[:]
) -> u64 {
    for i in BG_CELLS { s0[i] = 0; c0[i] = 0; }
    for y in BG_N {
        let gy_base = ((y + 4) >> 3) * BG_W;
        let row = y * BG_N;
        for x in BG_N {
            let k = img[row + x] as u32;
            let idx = (gy_base + ((x + 4) >> 3)) * BG_DEPTH + (((k as i64) + 8) >> 4);
            s0[idx] += k;
            c0[idx] += 1;
        }
    }

    bg_blur_u32_opt(s0, s1);
    bg_blur_u32_opt(c0, c1);

    let across = BG_DEPTH;
    let down = BG_W * BG_DEPTH;
    var total: u64 = 0;
    var change: u64 = 0;
    for y in BG_N {
        let gy_base = (y >> 3) * BG_W;
        let fy = (y & 7) as! u64;
        let iy = 8 - fy;
        let row = y * BG_N;
        for x in BG_N {
            let k = img[row + x] as i64;
            let fx = (x & 7) as! u64;
            let ix = 8 - fx;
            let fz = (k & 15) as! u64;
            let iz = 16 - fz;
            let idx = (gy_base + (x >> 3)) * BG_DEPTH + (k >> 4);

            let s_low = ((s1[idx] as u64) * ix + (s1[idx + across] as u64) * fx) * iy
                      + ((s1[idx + down] as u64) * ix + (s1[idx + down + across] as u64) * fx) * fy;
            let s_hi  = ((s1[idx + 1] as u64) * ix + (s1[idx + 1 + across] as u64) * fx) * iy
                      + ((s1[idx + 1 + down] as u64) * ix + (s1[idx + 1 + down + across] as u64) * fx) * fy;
            let s_val = s_low * iz + s_hi * fz;

            let c_low = ((c1[idx] as u64) * ix + (c1[idx + across] as u64) * fx) * iy
                      + ((c1[idx + down] as u64) * ix + (c1[idx + down + across] as u64) * fx) * fy;
            let c_hi  = ((c1[idx + 1] as u64) * ix + (c1[idx + 1 + across] as u64) * fx) * iy
                      + ((c1[idx + 1 + down] as u64) * ix + (c1[idx + 1 + down + across] as u64) * fx) * fy;
            let c_val = c_low * iz + c_hi * fz;

            let smoothed = (s_val as f64) / (c_val as f64);
            let rounded = (smoothed + 0.5) as i64;
            total += rounded as! u64;
            change += abs(rounded - k) as! u64;
        }
    }
    return (total << 32) ^ change;
}

// ============================================================================
// 2. Camera Pipe (384x384 Bayer raw -> 370x370 sharpened RGB)
// ============================================================================
let CP_N = 384;
let CP_P = 190;
let CP_M = 372;

let CP_MATRIX: i64[12] = [
    548, -103, 7, -10220,
    -96, 373, 61, -7254,
    -30, -260, 882, -5562,
];

fn cp_init(raw: u16[>..]&, curve: u8[>..]&) {
    raw.resize(CP_N * CP_N, 0);
    var state: u64 = 0;
    for y in CP_N {
        for x in CP_N {
            var base = 0;
            if (x & 1) == (y & 1) { base = 32 + 768 * y / CP_N; }
            else if (y & 1) == 0 { base = 32 + 768 * x / CP_N; }
            else { base = 32 + 384 * (x + y) / CP_N; }
            if ((x / 32 + y / 32) & 1) == 1 { base += 160; }
            let r = splitmix64_next(state);
            if (r >> 54) == 0 {
                raw[y * CP_N + x] = 1023;
            } else {
                raw[y * CP_N + x] = (base + (r & 63) as i64) as! u16;
            }
        }
    }

    let b = 2.0 - sqrt(2.0);
    let a = 2.0 - 2.0 * b;
    curve.resize(1024, 0);
    for v in 26..1024 {
        let g = sqrt((v - 25) as f64 / 998.0);
        var z = a * g * g + b * g;
        if g > 0.5 {
            let h = 1.0 - g;
            z = 1.0 - (a * h * h + b * h);
        }
        curve[v] = (z * 255.0 + 0.5) as! u8;
    }
}

inline fn cp_avg(a: i64, b: i64) -> i64 {
    return (a + b + 1) >> 1;
}

inline fn cp_suppressed(raw: const u16[:], x: i64, y: i64) -> u16 {
    let i = y * CP_N + x;
    let brightest = max(max(raw[i - 2], raw[i + 2]), max(raw[i - 2 * CP_N], raw[i + 2 * CP_N]));
    return min(raw[i], brightest);
}

inline fn cp_green(along: i64, along_next: i64, across: i64, across_next: i64) -> u16 {
    if abs(across - across_next) < abs(along - along_next) {
        return cp_avg(across, across_next) as! u16;
    }
    return cp_avg(along, along_next) as! u16;
}

inline fn cp_put(curve: const u8[:], image: u8[:], at: i64, r: i64, g: i64, b: i64) {
    let v0 = (CP_MATRIX[3] + CP_MATRIX[0] * r + CP_MATRIX[1] * g + CP_MATRIX[2] * b) >> 8;
    let v1 = (CP_MATRIX[7] + CP_MATRIX[4] * r + CP_MATRIX[5] * g + CP_MATRIX[6] * b) >> 8;
    let v2 = (CP_MATRIX[11] + CP_MATRIX[8] * r + CP_MATRIX[9] * g + CP_MATRIX[10] * b) >> 8;
    image[at]     = curve[clamp(v0, 0, 1023)];
    image[at + 1] = curve[clamp(v1, 0, 1023)];
    image[at + 2] = curve[clamp(v2, 0, 1023)];
}

fn bench_camera_pipe_idiomatic(raw: const u16[:], curve: const u8[:]) -> u64 {
    var gr: u16[>..] = []; gr.resize(CP_P * CP_P, 0);
    var rr: u16[>..] = []; rr.resize(CP_P * CP_P, 0);
    var bb: u16[>..] = []; bb.resize(CP_P * CP_P, 0);
    var gb: u16[>..] = []; gb.resize(CP_P * CP_P, 0);

    for y in CP_P {
        for x in CP_P {
            let i = y * CP_P + x;
            let rx = 2 * x + 2;
            let ry = 2 * y + 2;
            gr[i] = cp_suppressed(raw, rx, ry);
            rr[i] = cp_suppressed(raw, rx + 1, ry);
            bb[i] = cp_suppressed(raw, rx, ry + 1);
            gb[i] = cp_suppressed(raw, rx + 1, ry + 1);
        }
    }

    var g_r: u16[>..] = []; g_r.resize(CP_P * CP_P, 0);
    var g_b: u16[>..] = []; g_b.resize(CP_P * CP_P, 0);
    for y in 1..(CP_P - 1) {
        for x in 1..(CP_P - 1) {
            let i = y * CP_P + x;
            g_r[i] = cp_green(gb[i - CP_P], gb[i], gr[i + 1], gr[i]);
            g_b[i] = cp_green(gr[i + CP_P], gr[i], gb[i - 1], gb[i]);
        }
    }

    var image: u8[>..] = []; image.resize(CP_M * CP_M * 3, 0);
    for y in 2..(CP_P - 2) {
        for x in 2..(CP_P - 2) {
            let i = y * CP_P + x;
            let r_gr = (gr[i] as i64) - cp_avg(g_r[i], g_r[i - 1]) + cp_avg(rr[i - 1], rr[i]);
            let b_gr = (gr[i] as i64) - cp_avg(g_b[i], g_b[i - CP_P]) + cp_avg(bb[i], bb[i - CP_P]);
            let r_gb = (gb[i] as i64) - cp_avg(g_r[i], g_r[i + CP_P]) + cp_avg(rr[i], rr[i + CP_P]);
            let b_gb = (gb[i] as i64) - cp_avg(g_b[i], g_b[i + 1]) + cp_avg(bb[i], bb[i + 1]);

            let dl = i + CP_P - 1;
            var r_b = (g_b[i] as i64) - cp_avg(g_r[i], g_r[dl]) + cp_avg(rr[i], rr[dl]);
            if abs((rr[i] as i64) - (rr[dl] as i64)) >= abs((rr[i - 1] as i64) - (rr[i + CP_P] as i64)) {
                r_b = (g_b[i] as i64) - cp_avg(g_r[i - 1], g_r[i + CP_P]) + cp_avg(rr[i - 1], rr[i + CP_P]);
            }
            let ur = i - CP_P + 1;
            var b_r = (g_r[i] as i64) - cp_avg(g_b[i], g_b[ur]) + cp_avg(bb[i], bb[ur]);
            if abs((bb[i] as i64) - (bb[ur] as i64)) >= abs((bb[i + 1] as i64) - (bb[i - CP_P] as i64)) {
                b_r = (g_r[i] as i64) - cp_avg(g_b[i + 1], g_b[i - CP_P]) + cp_avg(bb[i + 1], bb[i - CP_P]);
            }

            let top = ((2 * y - 4) * CP_M + (2 * x - 4)) * 3;
            let bot = top + 3 * CP_M;
            cp_put(curve, image, top,     r_gr, gr[i], b_gr);
            cp_put(curve, image, top + 3, rr[i], g_r[i], b_r);
            cp_put(curve, image, bot,     r_b, g_b[i], bb[i]);
            cp_put(curve, image, bot + 3, r_gb, gb[i], b_gb);
        }
    }

    var s0: u64 = 0;
    var s1: u64 = 0;
    var s2: u64 = 0;
    var hash: u64 = 0xcbf29ce484222325;
    for y in 1..(CP_M - 1) {
        for x in 1..(CP_M - 1) {
            for c in 3 {
                let at = (y * CP_M + x) * 3 + c;
                let b0 = cp_avg(cp_avg(image[at - 3 * CP_M - 3], image[at + 3 * CP_M - 3]), image[at - 3]);
                let b1 = cp_avg(cp_avg(image[at - 3 * CP_M],     image[at + 3 * CP_M]),     image[at]);
                let b2 = cp_avg(cp_avg(image[at - 3 * CP_M + 3], image[at + 3 * CP_M + 3]), image[at + 3]);
                let unsharp = cp_avg(cp_avg(b0, b2), b1);
                let v = clamp(2 * (image[at] as i64) - unsharp, 0, 255) as! u64;
                if c == 0 { s0 += v; } else if c == 1 { s1 += v; } else { s2 += v; }
                hash = (hash ^ v) * 0x100000001b3;
            }
        }
    }
    return hash ^ (s0 + (s1 << 16) + (s2 << 32));
}

fn cp_stage1_row(raw: const u16[:], gr: u16[:], rr: u16[:], bb: u16[:], gb: u16[:], py: i64) {
    let base = (py & 3) * CP_P;
    let r0 = (2 * py + 2) * CP_N;
    let r1 = r0 + CP_N;
    for x in CP_P {
        let rx = 2 * x + 2;
        let i0 = r0 + rx;
        let br0 = max(max(raw[i0 - 2], raw[i0 + 2]), max(raw[i0 - 2 * CP_N], raw[i0 + 2 * CP_N]));
        gr[base + x] = min(raw[i0], br0);
        let i1 = i0 + 1;
        let br1 = max(max(raw[i1 - 2], raw[i1 + 2]), max(raw[i1 - 2 * CP_N], raw[i1 + 2 * CP_N]));
        rr[base + x] = min(raw[i1], br1);
        let j0 = r1 + rx;
        let bb0 = max(max(raw[j0 - 2], raw[j0 + 2]), max(raw[j0 - 2 * CP_N], raw[j0 + 2 * CP_N]));
        bb[base + x] = min(raw[j0], bb0);
        let j1 = j0 + 1;
        let bg1 = max(max(raw[j1 - 2], raw[j1 + 2]), max(raw[j1 - 2 * CP_N], raw[j1 + 2 * CP_N]));
        gb[base + x] = min(raw[j1], bg1);
    }
}

fn cp_stage2_row(gr: const u16[:], gb: const u16[:], g_r: u16[:], g_b: u16[:], py: i64) {
    let bm = ((py - 1) & 3) * CP_P;
    let b0 = (py & 3) * CP_P;
    let bp = ((py + 1) & 3) * CP_P;
    for x in 1..(CP_P - 1) {
        g_r[b0 + x] = cp_green(gb[bm + x], gb[b0 + x], gr[b0 + x + 1], gr[b0 + x]);
        g_b[b0 + x] = cp_green(gr[bp + x], gr[b0 + x], gb[b0 + x - 1], gb[b0 + x]);
    }
}

fn cp_sharpen_row(
    rgb: const u8[:], vblur: u8[:],
    rp: i64, rc: i64, rn: i64,
    s0: u64&, s1: u64&, s2: u64&, hash: u64&
) {
    let stride = CP_M * 3;
    let op = rp * stride;
    let oc = rc * stride;
    let on = rn * stride;
    for k in stride {
        vblur[k] = cp_avg(cp_avg(rgb[op + k], rgb[on + k]), rgb[oc + k]) as! u8;
    }
    var h = hash;
    var c0 = s0;
    var c1 = s1;
    var c2 = s2;
    for x in 1..(CP_M - 1) {
        let o = x * 3;
        let u0 = cp_avg(cp_avg(vblur[o - 3], vblur[o + 3]), vblur[o]);
        let v0 = clamp(2 * (rgb[oc + o] as i64) - u0, 0, 255) as! u64;
        let u1 = cp_avg(cp_avg(vblur[o - 2], vblur[o + 4]), vblur[o + 1]);
        let v1 = clamp(2 * (rgb[oc + o + 1] as i64) - u1, 0, 255) as! u64;
        let u2 = cp_avg(cp_avg(vblur[o - 1], vblur[o + 5]), vblur[o + 2]);
        let v2 = clamp(2 * (rgb[oc + o + 2] as i64) - u2, 0, 255) as! u64;
        c0 += v0; c1 += v1; c2 += v2;
        h = (h ^ v0) * 0x100000001b3;
        h = (h ^ v1) * 0x100000001b3;
        h = (h ^ v2) * 0x100000001b3;
    }
    s0 = c0; s1 = c1; s2 = c2; hash = h;
}

fn bench_camera_pipe_optimized(
    raw: const u16[:], curve: const u8[:],
    gr: u16[:], rr: u16[:], bb: u16[:], gb: u16[:],
    g_r: u16[:], g_b: u16[:], rgb: u8[:], vblur: u8[:]
) -> u64 {
    cp_stage1_row(raw, gr, rr, bb, gb, 0);
    cp_stage1_row(raw, gr, rr, bb, gb, 1);
    cp_stage1_row(raw, gr, rr, bb, gb, 2);
    cp_stage1_row(raw, gr, rr, bb, gb, 3);
    cp_stage2_row(gr, gb, g_r, g_b, 1);
    cp_stage2_row(gr, gb, g_r, g_b, 2);

    var s0: u64 = 0;
    var s1: u64 = 0;
    var s2: u64 = 0;
    var hash: u64 = 0xcbf29ce484222325;
    let rgb_stride = CP_M * 3;

    for y in 2..(CP_P - 2) {
        cp_stage1_row(raw, gr, rr, bb, gb, y + 2);
        cp_stage2_row(gr, gb, g_r, g_b, y + 1);

        let bm = ((y - 1) & 3) * CP_P;
        let bc = (y & 3) * CP_P;
        let bp = ((y + 1) & 3) * CP_P;

        let ry0 = 2 * y - 4;
        let ry1 = ry0 + 1;
        let out0 = (ry0 & 3) * rgb_stride;
        let out1 = (ry1 & 3) * rgb_stride;

        for x in 2..(CP_P - 2) {
            let grv = gr[bc + x] as i64;
            let rrv = rr[bc + x] as i64;
            let bbv = bb[bc + x] as i64;
            let gbv = gb[bc + x] as i64;
            let gr_v = g_r[bc + x] as i64;
            let gb_v = g_b[bc + x] as i64;

            let r_gr = grv - cp_avg(gr_v, g_r[bc + x - 1]) + cp_avg(rr[bc + x - 1], rrv);
            let b_gr = grv - cp_avg(gb_v, g_b[bm + x]) + cp_avg(bbv, bb[bm + x]);
            let r_gb = gbv - cp_avg(gr_v, g_r[bp + x]) + cp_avg(rrv, rr[bp + x]);
            let b_gb = gbv - cp_avg(gb_v, g_b[bc + x + 1]) + cp_avg(bbv, bb[bc + x + 1]);

            var r_b = gb_v - cp_avg(gr_v, g_r[bp + x - 1]) + cp_avg(rrv, rr[bp + x - 1]);
            if abs(rrv - (rr[bp + x - 1] as i64)) >= abs((rr[bc + x - 1] as i64) - (rr[bp + x] as i64)) {
                r_b = gb_v - cp_avg(g_r[bc + x - 1], g_r[bp + x]) + cp_avg(rr[bc + x - 1], rr[bp + x]);
            }
            var b_r = gr_v - cp_avg(gb_v, g_b[bm + x + 1]) + cp_avg(bbv, bb[bm + x + 1]);
            if abs(bbv - (bb[bm + x + 1] as i64)) >= abs((bb[bc + x + 1] as i64) - (bb[bm + x] as i64)) {
                b_r = gr_v - cp_avg(g_b[bc + x + 1], g_b[bm + x]) + cp_avg(bb[bc + x + 1], bb[bm + x]);
            }

            let ox = (2 * x - 4) * 3;
            cp_put(curve, rgb, out0 + ox,     r_gr, grv,  b_gr);
            cp_put(curve, rgb, out0 + ox + 3, rrv,  gr_v, b_r);
            cp_put(curve, rgb, out1 + ox,     r_b,  gb_v, bbv);
            cp_put(curve, rgb, out1 + ox + 3, r_gb, gbv,  b_gb);
        }

        if ry0 >= 2 {
            cp_sharpen_row(rgb, vblur, (ry0 - 2) & 3, (ry0 - 1) & 3, ry0 & 3, s0, s1, s2, hash);
        }
        if ry1 >= 2 {
            cp_sharpen_row(rgb, vblur, (ry1 - 2) & 3, (ry1 - 1) & 3, ry1 & 3, s0, s1, s2, hash);
        }
    }

    return hash ^ (s0 + (s1 << 16) + (s2 << 32));
}

// ============================================================================
// 3. Non-Local Means Denoiser (96x96 dyadic f64, 7x7 search x 7x7 patch)
// ============================================================================
let NL_N = 96;
let NL_RADIUS = 3;
let NL_SIDE = 7;
let NL_P = 102;
let NL_PAD = 108;

inline fn nl_clamp(i: i64, n: i64) -> i64 {
    if i < 0 { return 0; }
    if i >= n { return n - 1; }
    return i;
}

inline fn nl_pixel(img: const f64[:], x: i64, y: i64) -> f64 {
    return img[nl_clamp(y, NL_N) * NL_N + nl_clamp(x, NL_N)];
}

inline fn nl_weight(dist: f64) -> f64 {
    var w = 1.0 - dist / 180.0;
    if w < 0.0 { return 0.0; }
    w = w * w; w = w * w; w = w * w; w = w * w;
    w = w * w; w = w * w; w = w * w; w = w * w;
    return w;
}

fn nl_init(img: f64[>..]&, padded: f64[>..]&) {
    img.resize(NL_N * NL_N, 0.0);
    padded.resize(NL_PAD * NL_PAD, 0.0);
    var seed: u64 = 42;
    for y in NL_N {
        for x in NL_N {
            let grad = (768 * (x + y)) / (2 * NL_N);
            let noise = (splitmix64_next(seed) >> 56) as i64;
            img[y * NL_N + x] = (grad + noise) as f64 * (1.0 / 1024.0);
        }
    }
    for y in NL_PAD {
        let sy = nl_clamp(y - 2 * NL_RADIUS, NL_N);
        for x in NL_PAD {
            let sx = nl_clamp(x - 2 * NL_RADIUS, NL_N);
            padded[y * NL_PAD + x] = img[sy * NL_N + sx];
        }
    }
}

fn bench_nl_means_idiomatic(img: const f64[:]) -> u64 {
    var differences: f64[>..] = []; differences.resize(NL_P * NL_P, 0.0);
    var columns: f64[>..] = []; columns.resize(NL_N * NL_P, 0.0);
    var sums: f64[>..] = []; sums.resize(NL_N * NL_N, 0.0);
    var weights: f64[>..] = []; weights.resize(NL_N * NL_N, 0.0);

    for dy in -NL_RADIUS..(NL_RADIUS + 1) {
        for dx in -NL_RADIUS..(NL_RADIUS + 1) {
            for y in NL_P {
                for x in NL_P {
                    let d = nl_pixel(img, x - NL_RADIUS, y - NL_RADIUS)
                          - nl_pixel(img, x - NL_RADIUS + dx, y - NL_RADIUS + dy);
                    differences[y * NL_P + x] = d * d;
                }
            }
            for y in NL_N {
                for x in NL_P {
                    var s = 0.0;
                    for t in NL_SIDE {
                        s += differences[(y + t) * NL_P + x];
                    }
                    columns[y * NL_P + x] = s;
                }
            }
            for y in NL_N {
                for x in NL_N {
                    var dist = 0.0;
                    for t in NL_SIDE {
                        dist += columns[y * NL_P + x + t];
                    }
                    let w = nl_weight(dist);
                    sums[y * NL_N + x] += w * nl_pixel(img, x + dx, y + dy);
                    weights[y * NL_N + x] += w;
                }
            }
        }
    }

    var sum: u64 = 0;
    for i in (NL_N * NL_N) {
        sum += (sums[i] / weights[i] * 255.0 + 0.5) as! u64;
    }
    return sum;
}

fn bench_nl_means_optimized(
    img: const f64[:], padded: const f64[:],
    sums: f64[:], weights: f64[:],
    diff_ring: f64[:], col_sum: f64[:], pref: f64[:]
) -> u64 {
    for i in (NL_N * NL_N) { sums[i] = 0.0; weights[i] = 0.0; }

    for dy in -NL_RADIUS..(NL_RADIUS + 1) {
        for dx in -NL_RADIUS..(NL_RADIUS + 1) {
            if dx == 0 && dy == 0 {
                for i in (NL_N * NL_N) {
                    sums[i] += img[i];
                    weights[i] += 1.0;
                }
                continue;
            }

            for x in NL_P { col_sum[x] = 0.0; }
            for ry in NL_SIDE {
                let ao = (ry + NL_RADIUS) * NL_PAD + NL_RADIUS;
                let bo = (ry + NL_RADIUS + dy) * NL_PAD + (NL_RADIUS + dx);
                let dro = (ry & 7) * NL_P;
                for x in NL_P {
                    let d = padded[ao + x] - padded[bo + x];
                    let d2 = d * d;
                    diff_ring[dro + x] = d2;
                    col_sum[x] += d2;
                }
            }

            for y in NL_N {
                if y > 0 {
                    let add_y = y + NL_SIDE - 1;
                    let ao = (add_y + NL_RADIUS) * NL_PAD + NL_RADIUS;
                    let bo = (add_y + NL_RADIUS + dy) * NL_PAD + (NL_RADIUS + dx);
                    let dr_new = (add_y & 7) * NL_P;
                    let dr_old = ((y - 1) & 7) * NL_P;
                    for x in NL_P {
                        let d = padded[ao + x] - padded[bo + x];
                        let d2 = d * d;
                        let old = diff_ring[dr_old + x];
                        diff_ring[dr_new + x] = d2;
                        col_sum[x] = (col_sum[x] - old) + d2;
                    }
                }

                var acc = 0.0;
                pref[0] = 0.0;
                for px in NL_P {
                    acc += col_sum[px];
                    pref[px + 1] = acc;
                }

                let row = y * NL_N;
                let nbr = (y + 2 * NL_RADIUS + dy) * NL_PAD + (2 * NL_RADIUS + dx);
                for x in NL_N {
                    let dist = pref[x + NL_SIDE] - pref[x];
                    let w = nl_weight(dist);
                    sums[row + x] += w * padded[nbr + x];
                    weights[row + x] += w;
                }
            }
        }
    }

    var sum: u64 = 0;
    for i in (NL_N * NL_N) {
        sum += (sums[i] / weights[i] * 255.0 + 0.5) as! u64;
    }
    return sum;
}

// ============================================================================
// 4. Jacobi-2D 5-Point Stencil (256x256 f64 x 30 steps)
// ============================================================================
let JAC_N = 256;
let JAC_STEPS = 30;

fn jac_init(a: f64[>..]&, b: f64[>..]&) {
    a.resize(JAC_N * JAC_N, 0.0);
    b.resize(JAC_N * JAC_N, 0.0);
    let inv_n = 1.0 / (JAC_N as f64);
    for i in JAC_N {
        for j in JAC_N {
            a[i * JAC_N + j] = (i * (j + 2) + 2) as f64 * inv_n;
            b[i * JAC_N + j] = (i * (j + 3) + 3) as f64 * inv_n;
        }
    }
}

fn jac_step_idi(from: const f64[:], to: f64[:]) {
    for i in 1..(JAC_N - 1) {
        let r = i * JAC_N;
        for j in 1..(JAC_N - 1) {
            to[r + j] = 0.2 * ((((from[r + j] + from[r + j - 1]) + from[r + j + 1])
                                + from[r + JAC_N + j]) + from[r - JAC_N + j]);
        }
    }
}

fn bench_jacobi_2d_idiomatic(init_a: const f64[:], init_b: const f64[:]) -> u64 {
    var a: f64[>..] = []; a.resize(JAC_N * JAC_N, 0.0);
    var b: f64[>..] = []; b.resize(JAC_N * JAC_N, 0.0);
    for i in (JAC_N * JAC_N) { a[i] = init_a[i]; b[i] = init_b[i]; }
    for t in JAC_STEPS {
        jac_step_idi(a, b);
        jac_step_idi(b, a);
    }
    var sum = 0.0;
    for i in (JAC_N * JAC_N) { sum += a[i]; }
    return ((sum / ((JAC_N * JAC_N) as f64)) * 1000000.0 + 0.5) as! u64;
}

simd fn jac_stencil_row(
    src: const f64[:], up_off: i64, mid_off: i64, dn_off: i64,
    dst: f64[:], dst_off: i64
) {
    if up_off < 0 || mid_off < 0 || dn_off < 0 || dst_off < 0 { return; }
    if up_off + 256 > src.len || mid_off + 256 > src.len || dn_off + 256 > src.len || dst_off + 256 > dst.len { return; }
    for j in 1..255 {
        dst[dst_off + j] = 0.2 * ((((src[mid_off + j] + src[mid_off + j - 1]) + src[mid_off + j + 1])
                                    + src[dn_off + j]) + src[up_off + j]);
    }
}

simd fn jac_stencil_ring(
    ring: const f64[:], up_off: i64, mid_off: i64, dn_off: i64,
    dst: f64[:], dst_off: i64
) {
    if up_off < 0 || mid_off < 0 || dn_off < 0 || dst_off < 0 { return; }
    if up_off + 256 > ring.len || mid_off + 256 > ring.len || dn_off + 256 > ring.len || dst_off + 256 > dst.len { return; }
    for j in 1..255 {
        dst[dst_off + j] = 0.2 * ((((ring[mid_off + j] + ring[mid_off + j - 1]) + ring[mid_off + j + 1])
                                    + ring[dn_off + j]) + ring[up_off + j]);
    }
}

fn bench_jacobi_2d_optimized(
    init_a: const f64[:], init_b: const f64[:],
    a: f64[:], b_ring: f64[:]
) -> u64 {
    for i in (JAC_N * JAC_N) { a[i] = init_a[i]; }
    let bot_off = (JAC_N - 1) * JAC_N;

    for t in JAC_STEPS {
        var o_prev = 0;
        var o_cur = JAC_N;
        var o_next = 2 * JAC_N;

        for j in JAC_N { b_ring[o_prev + j] = init_b[j]; }
        b_ring[o_cur] = init_b[JAC_N];
        b_ring[o_cur + JAC_N - 1] = init_b[2 * JAC_N - 1];
        jac_stencil_row(a, 0, JAC_N, 2 * JAC_N, b_ring, o_cur);

        for i in 2..(JAC_N - 1) {
            b_ring[o_next] = init_b[i * JAC_N];
            b_ring[o_next + JAC_N - 1] = init_b[i * JAC_N + JAC_N - 1];
            jac_stencil_row(a, (i - 1) * JAC_N, i * JAC_N, (i + 1) * JAC_N, b_ring, o_next);
            jac_stencil_ring(b_ring, o_prev, o_cur, o_next, a, (i - 1) * JAC_N);
            let tmp = o_prev;
            o_prev = o_cur;
            o_cur = o_next;
            o_next = tmp;
        }
        // Final row i = JAC_N - 2 using init_b bottom row copied into o_next
        for j in JAC_N { b_ring[o_next + j] = init_b[bot_off + j]; }
        jac_stencil_ring(b_ring, o_prev, o_cur, o_next, a, (JAC_N - 2) * JAC_N);
    }

    var sum = 0.0;
    for i in (JAC_N * JAC_N) { sum += a[i]; }
    return ((sum / ((JAC_N * JAC_N) as f64)) * 1000000.0 + 0.5) as! u64;
}

// ============================================================================
// Harness
// ============================================================================
fn dispatch_case(
    id: i64,
    bg_img: const u8[:], bg_s0: u32[:], bg_s1: u32[:], bg_c0: u32[:], bg_c1: u32[:],
    cp_raw: const u16[:], cp_curve: const u8[:],
    cp_gr: u16[:], cp_rr: u16[:], cp_bb: u16[:], cp_gb: u16[:],
    cp_g_r: u16[:], cp_g_b: u16[:], cp_rgb: u8[:], cp_vblur: u8[:],
    nl_img: const f64[:], nl_pad: const f64[:],
    nl_sums: f64[:], nl_weights: f64[:], nl_ring: f64[:], nl_cs: f64[:], nl_pref: f64[:],
    jac_ia: const f64[:], jac_ib: const f64[:], jac_a: f64[:], jac_ring: f64[:]
) -> u64 {
    if id == 0 { return bench_bilateral_grid_idiomatic(bg_img); }
    else if id == 1 { return bench_bilateral_grid_optimized(bg_img, bg_s0, bg_s1, bg_c0, bg_c1); }
    else if id == 2 { return bench_camera_pipe_idiomatic(cp_raw, cp_curve); }
    else if id == 3 { return bench_camera_pipe_optimized(cp_raw, cp_curve, cp_gr, cp_rr, cp_bb, cp_gb, cp_g_r, cp_g_b, cp_rgb, cp_vblur); }
    else if id == 4 { return bench_nl_means_idiomatic(nl_img); }
    else if id == 5 { return bench_nl_means_optimized(nl_img, nl_pad, nl_sums, nl_weights, nl_ring, nl_cs, nl_pref); }
    else if id == 6 { return bench_jacobi_2d_idiomatic(jac_ia, jac_ib); }
    else { return bench_jacobi_2d_optimized(jac_ia, jac_ib, jac_a, jac_ring); }
}

fn run_case(
    name: const u8[:], variant: const u8[:], id: i64,
    bg_img: const u8[:], bg_s0: u32[:], bg_s1: u32[:], bg_c0: u32[:], bg_c1: u32[:],
    cp_raw: const u16[:], cp_curve: const u8[:],
    cp_gr: u16[:], cp_rr: u16[:], cp_bb: u16[:], cp_gb: u16[:],
    cp_g_r: u16[:], cp_g_b: u16[:], cp_rgb: u8[:], cp_vblur: u8[:],
    nl_img: const f64[:], nl_pad: const f64[:],
    nl_sums: f64[:], nl_weights: f64[:], nl_ring: f64[:], nl_cs: f64[:], nl_pref: f64[:],
    jac_ia: const f64[:], jac_ib: const f64[:], jac_a: f64[:], jac_ring: f64[:]
) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;

    let t0 = clock_ns();
    var chk = bench_black_box(dispatch_case(
        id, bg_img, bg_s0, bg_s1, bg_c0, bg_c1,
        cp_raw, cp_curve, cp_gr, cp_rr, cp_bb, cp_gb, cp_g_r, cp_g_b, cp_rgb, cp_vblur,
        nl_img, nl_pad, nl_sums, nl_weights, nl_ring, nl_cs, nl_pref,
        jac_ia, jac_ib, jac_a, jac_ring));
    var dt = clock_ns() - t0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }

    for w in 2 {
        chk = bench_black_box(dispatch_case(
            id, bg_img, bg_s0, bg_s1, bg_c0, bg_c1,
            cp_raw, cp_curve, cp_gr, cp_rr, cp_bb, cp_gb, cp_g_r, cp_g_b, cp_rgb, cp_vblur,
            nl_img, nl_pad, nl_sums, nl_weights, nl_ring, nl_cs, nl_pref,
            jac_ia, jac_ib, jac_a, jac_ring));
    }

    var samples: u64[>..] = [];
    for s in num_samples {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            acc = bench_black_box(dispatch_case(
                id, bg_img, bg_s0, bg_s1, bg_c0, bg_c1,
                cp_raw, cp_curve, cp_gr, cp_rr, cp_bb, cp_gb, cp_g_r, cp_g_b, cp_rgb, cp_vblur,
                nl_img, nl_pad, nl_sums, nl_weights, nl_ring, nl_cs, nl_pref,
                jac_ia, jac_ib, jac_a, jac_ring));
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report(name, variant, chk, batch, samples);
}

fn main() {
    var bg_img: u8[>..] = []; bg_init(bg_img);
    var bg_s0: u32[>..] = []; bg_s0.resize(BG_CELLS, 0);
    var bg_s1: u32[>..] = []; bg_s1.resize(BG_CELLS, 0);
    var bg_c0: u32[>..] = []; bg_c0.resize(BG_CELLS, 0);
    var bg_c1: u32[>..] = []; bg_c1.resize(BG_CELLS, 0);

    var cp_raw: u16[>..] = [];
    var cp_curve: u8[>..] = [];
    cp_init(cp_raw, cp_curve);
    var cp_gr: u16[>..] = []; cp_gr.resize(4 * CP_P, 0);
    var cp_rr: u16[>..] = []; cp_rr.resize(4 * CP_P, 0);
    var cp_bb: u16[>..] = []; cp_bb.resize(4 * CP_P, 0);
    var cp_gb: u16[>..] = []; cp_gb.resize(4 * CP_P, 0);
    var cp_g_r: u16[>..] = []; cp_g_r.resize(4 * CP_P, 0);
    var cp_g_b: u16[>..] = []; cp_g_b.resize(4 * CP_P, 0);
    var cp_rgb: u8[>..] = []; cp_rgb.resize(4 * CP_M * 3, 0);
    var cp_vblur: u8[>..] = []; cp_vblur.resize(CP_M * 3, 0);

    var nl_img: f64[>..] = [];
    var nl_pad: f64[>..] = [];
    nl_init(nl_img, nl_pad);
    var nl_sums: f64[>..] = []; nl_sums.resize(NL_N * NL_N, 0.0);
    var nl_weights: f64[>..] = []; nl_weights.resize(NL_N * NL_N, 0.0);
    var nl_ring: f64[>..] = []; nl_ring.resize(8 * NL_P, 0.0);
    var nl_cs: f64[>..] = []; nl_cs.resize(NL_P, 0.0);
    var nl_pref: f64[>..] = []; nl_pref.resize(NL_P + 1, 0.0);

    var jac_ia: f64[>..] = [];
    var jac_ib: f64[>..] = [];
    jac_init(jac_ia, jac_ib);
    var jac_a: f64[>..] = []; jac_a.resize(JAC_N * JAC_N, 0.0);
    var jac_ring: f64[>..] = []; jac_ring.resize(3 * JAC_N, 0.0);

    run_case("bilateral_grid", "idiomatic", 0, bg_img, bg_s0, bg_s1, bg_c0, bg_c1, cp_raw, cp_curve, cp_gr, cp_rr, cp_bb, cp_gb, cp_g_r, cp_g_b, cp_rgb, cp_vblur, nl_img, nl_pad, nl_sums, nl_weights, nl_ring, nl_cs, nl_pref, jac_ia, jac_ib, jac_a, jac_ring);
    run_case("bilateral_grid", "optimized", 1, bg_img, bg_s0, bg_s1, bg_c0, bg_c1, cp_raw, cp_curve, cp_gr, cp_rr, cp_bb, cp_gb, cp_g_r, cp_g_b, cp_rgb, cp_vblur, nl_img, nl_pad, nl_sums, nl_weights, nl_ring, nl_cs, nl_pref, jac_ia, jac_ib, jac_a, jac_ring);
    run_case("camera_pipe", "idiomatic", 2, bg_img, bg_s0, bg_s1, bg_c0, bg_c1, cp_raw, cp_curve, cp_gr, cp_rr, cp_bb, cp_gb, cp_g_r, cp_g_b, cp_rgb, cp_vblur, nl_img, nl_pad, nl_sums, nl_weights, nl_ring, nl_cs, nl_pref, jac_ia, jac_ib, jac_a, jac_ring);
    run_case("camera_pipe", "optimized", 3, bg_img, bg_s0, bg_s1, bg_c0, bg_c1, cp_raw, cp_curve, cp_gr, cp_rr, cp_bb, cp_gb, cp_g_r, cp_g_b, cp_rgb, cp_vblur, nl_img, nl_pad, nl_sums, nl_weights, nl_ring, nl_cs, nl_pref, jac_ia, jac_ib, jac_a, jac_ring);
    run_case("nl_means", "idiomatic", 4, bg_img, bg_s0, bg_s1, bg_c0, bg_c1, cp_raw, cp_curve, cp_gr, cp_rr, cp_bb, cp_gb, cp_g_r, cp_g_b, cp_rgb, cp_vblur, nl_img, nl_pad, nl_sums, nl_weights, nl_ring, nl_cs, nl_pref, jac_ia, jac_ib, jac_a, jac_ring);
    run_case("nl_means", "optimized", 5, bg_img, bg_s0, bg_s1, bg_c0, bg_c1, cp_raw, cp_curve, cp_gr, cp_rr, cp_bb, cp_gb, cp_g_r, cp_g_b, cp_rgb, cp_vblur, nl_img, nl_pad, nl_sums, nl_weights, nl_ring, nl_cs, nl_pref, jac_ia, jac_ib, jac_a, jac_ring);
    run_case("jacobi_2d", "idiomatic", 6, bg_img, bg_s0, bg_s1, bg_c0, bg_c1, cp_raw, cp_curve, cp_gr, cp_rr, cp_bb, cp_gb, cp_g_r, cp_g_b, cp_rgb, cp_vblur, nl_img, nl_pad, nl_sums, nl_weights, nl_ring, nl_cs, nl_pref, jac_ia, jac_ib, jac_a, jac_ring);
    run_case("jacobi_2d", "optimized", 7, bg_img, bg_s0, bg_s1, bg_c0, bg_c1, cp_raw, cp_curve, cp_gr, cp_rr, cp_bb, cp_gb, cp_g_r, cp_g_b, cp_rgb, cp_vblur, nl_img, nl_pad, nl_sums, nl_weights, nl_ring, nl_cs, nl_pref, jac_ia, jac_ib, jac_a, jac_ring);
}

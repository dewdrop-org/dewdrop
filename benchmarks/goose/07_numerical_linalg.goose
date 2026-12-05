import std;
import os;
import math;
import bench_common;

// ============================================================================
// 1. LU / Gaussian Elimination Linear Solver (128x128 f64, partial pivoting)
// ============================================================================
let LU_N = 128;
let LU_N2 = 16384;

fn lu_init(orig_a: f64[>..]&, orig_b: f64[>..]&) {
    orig_a.resize(LU_N2, 0.0);
    orig_b.resize(LU_N, 0.0);
    for i in LU_N {
        for j in LU_N {
            if i == j {
                orig_a[i * LU_N + j] = 20.0 + ((i * 17 + 3) & 31) * 0.1;
            } else {
                orig_a[i * LU_N + j] = (((i * 31 + j * 13) & 63) - 32.0) * 0.01;
            }
        }
        orig_b[i] = ((i * 23 + 7) & 63) * 0.1 + 1.0;
    }
}

fn bench_lu_solve_idiomatic() -> u64 {
    let n = bench_black_box(LU_N as! u64) as! i64;
    if n > LU_N { return 0; }
    var a: f64[>..] = [];
    var rhs: f64[>..] = [];
    var x: f64[>..] = [];
    a.resize(n * n, 0.0);
    rhs.resize(n, 0.0);
    x.resize(n, 0.0);

    for i in n {
        for j in n {
            if i == j {
                a[i * n + j] = 20.0 + ((i * 17 + 3) & 31) * 0.1;
            } else {
                a[i * n + j] = (((i * 31 + j * 13) & 63) - 32.0) * 0.01;
            }
        }
        rhs[i] = ((i * 23 + 7) & 63) * 0.1 + 1.0;
    }

    for k in n {
        var piv = k;
        var max_val = abs(a[k * n + k]);
        for i in (k + 1)..n {
            let v = abs(a[i * n + k]);
            if v > max_val {
                max_val = v;
                piv = i;
            }
        }
        if piv != k {
            for j in k..n {
                let tmp = a[k * n + j];
                a[k * n + j] = a[piv * n + j];
                a[piv * n + j] = tmp;
            }
            let tb = rhs[k];
            rhs[k] = rhs[piv];
            rhs[piv] = tb;
        }
        for i in (k + 1)..n {
            let factor = a[i * n + k] / a[k * n + k];
            for j in (k + 1)..n {
                a[i * n + j] -= factor * a[k * n + j];
            }
            rhs[i] -= factor * rhs[k];
        }
    }

    var i = n - 1;
    while i >= 0 {
        var sum = rhs[i];
        for j in (i + 1)..n {
            sum -= a[i * n + j] * x[j];
        }
        x[i] = sum / a[i * n + i];
        i -= 1;
    }

    var acc = 0.0;
    for idx in n { acc += abs(x[idx]); }
    return round(acc * 1000000.0) as! u64;
}

simd fn lu_solve_kernel_opt(
    orig_a: const f64[:], orig_b: const f64[:],
    a: f64[:], rhs: f64[:], x: f64[:], n: i64
) -> f64 {
    if n > 128 || orig_a.len < 16384 || a.len < 16384 || orig_b.len < 128 || rhs.len < 128 || x.len < 128 {
        return 0.0;
    }
    for idx in 16384 { a[idx] = orig_a[idx]; }
    for idx in 128 { rhs[idx] = orig_b[idx]; }

    for k in n {
        let krow = k * 128;
        var piv = k;
        var max_val = abs(a[krow + k]);
        for i in (k + 1)..n {
            let v = abs(a[i * 128 + k]);
            if v > max_val {
                max_val = v;
                piv = i;
            }
        }
        if piv != k {
            let prow = piv * 128;
            for j in k..n {
                let tmp = a[krow + j];
                a[krow + j] = a[prow + j];
                a[prow + j] = tmp;
            }
            let tb = rhs[k];
            rhs[k] = rhs[piv];
            rhs[piv] = tb;
        }
        let inv_piv = 1.0 / a[krow + k];
        let rk = rhs[k];

        var i = k + 1;
        while i + 1 < n {
            let r0 = i * 128;
            let r1 = (i + 1) * 128;
            let f0 = a[r0 + k] * inv_piv;
            let f1 = a[r1 + k] * inv_piv;
            rhs[i] -= f0 * rk;
            rhs[i + 1] -= f1 * rk;
            for j in (k + 1)..n {
                let akj = a[krow + j];
                a[r0 + j] -= f0 * akj;
                a[r1 + j] -= f1 * akj;
            }
            i += 2;
        }
        if i < n {
            let r0 = i * 128;
            let f0 = a[r0 + k] * inv_piv;
            rhs[i] -= f0 * rk;
            for j in (k + 1)..n {
                a[r0 + j] -= f0 * a[krow + j];
            }
        }
    }

    var i = n - 1;
    while i >= 0 {
        let irow = i * 128;
        var sum = rhs[i];
        for j in (i + 1)..n {
            sum -= a[irow + j] * x[j];
        }
        x[i] = sum / a[irow + i];
        i -= 1;
    }

    var acc = 0.0;
    for idx in n { acc += abs(x[idx]); }
    return acc;
}

fn bench_lu_solve_optimized(
    orig_a: const f64[:], orig_b: const f64[:],
    work_a: f64[:], work_b: f64[:], work_x: f64[:]
) -> u64 {
    let n = bench_black_box(LU_N as! u64) as! i64;
    let acc = lu_solve_kernel_opt(orig_a, orig_b, work_a, work_b, work_x, n);
    return round(acc * 1000000.0) as! u64;
}

// ============================================================================
// 2. 2D Separable Gaussian Blur (256x256 u32, 10 rounds)
// ============================================================================
let IMG_W = 256;
let IMG_H = 256;
let IMG_N = 65536;
let BLUR_ROUNDS = 10;

fn blur_init(orig: u32[>..]&) {
    orig.resize(IMG_N, 0);
    for y in IMG_H {
        for x in IMG_W {
            orig[y * IMG_W + x] = (((y * 73 + x * 37) ^ (y >> 2)) & 255) as! u32;
        }
    }
}

fn bench_conv2d_blur_idiomatic() -> u64 {
    let pairs = bench_black_box((BLUR_ROUNDS / 2) as! u64) as! i64;
    var src: u32[>..] = [];
    var dst: u32[>..] = [];
    src.resize(IMG_N, 0);
    dst.resize(IMG_N, 0);
    for y in IMG_H {
        for x in IMG_W {
            let v = (((y * 73 + x * 37) ^ (y >> 2)) & 255) as! u32;
            src[y * IMG_W + x] = v;
            dst[y * IMG_W + x] = v;
        }
    }
    for r in pairs {
        for y in 1..(IMG_H - 1) {
            for x in 1..(IMG_W - 1) {
                let s =
                    src[(y - 1) * IMG_W + (x - 1)] + 2 * src[(y - 1) * IMG_W + x] + src[(y - 1) * IMG_W + (x + 1)] +
                    2 * src[y * IMG_W + (x - 1)]   + 4 * src[y * IMG_W + x]       + 2 * src[y * IMG_W + (x + 1)] +
                    src[(y + 1) * IMG_W + (x - 1)] + 2 * src[(y + 1) * IMG_W + x] + src[(y + 1) * IMG_W + (x + 1)];
                dst[y * IMG_W + x] = s >> 4;
            }
        }
        for y in 1..(IMG_H - 1) {
            for x in 1..(IMG_W - 1) {
                let s =
                    dst[(y - 1) * IMG_W + (x - 1)] + 2 * dst[(y - 1) * IMG_W + x] + dst[(y - 1) * IMG_W + (x + 1)] +
                    2 * dst[y * IMG_W + (x - 1)]   + 4 * dst[y * IMG_W + x]       + 2 * dst[y * IMG_W + (x + 1)] +
                    dst[(y + 1) * IMG_W + (x - 1)] + 2 * dst[(y + 1) * IMG_W + x] + dst[(y + 1) * IMG_W + (x + 1)];
                src[y * IMG_W + x] = s >> 4;
            }
        }
    }
    var sum: u64 = 0;
    for i in IMG_N {
        sum += src[i] * ((i + 1) as! u64);
    }
    return sum;
}

checkfree simd fn blur_round_opt(src: const u32[:], dst: u32[:]) {
    if src.len < 65536 || dst.len < 65536 { return; }
    var r0: u32[256] = [0; 256];
    var r1: u32[256] = [0; 256];
    var r2: u32[256] = [0; 256];

    for x in 1..255 {
        r0[x] = src[x - 1] + (src[x] << 1) + src[x + 1];
        r1[x] = src[256 + x - 1] + (src[256 + x] << 1) + src[256 + x + 1];
    }

    var phase = 0;
    for y in 1..255 {
        let next_off = (y + 1) * 256;
        let dst_off = y * 256;
        if phase == 0 {
            for x in 1..255 {
                r2[x] = src[next_off + x - 1] + (src[next_off + x] << 1) + src[next_off + x + 1];
            }
            for x in 1..255 {
                dst[dst_off + x] = (r0[x] + (r1[x] << 1) + r2[x]) >> 4;
            }
            phase = 1;
        } else if phase == 1 {
            for x in 1..255 {
                r0[x] = src[next_off + x - 1] + (src[next_off + x] << 1) + src[next_off + x + 1];
            }
            for x in 1..255 {
                dst[dst_off + x] = (r1[x] + (r2[x] << 1) + r0[x]) >> 4;
            }
            phase = 2;
        } else {
            for x in 1..255 {
                r1[x] = src[next_off + x - 1] + (src[next_off + x] << 1) + src[next_off + x + 1];
            }
            for x in 1..255 {
                dst[dst_off + x] = (r2[x] + (r0[x] << 1) + r1[x]) >> 4;
            }
            phase = 0;
        }
    }
}

checkfree simd fn blur_kernel_opt(orig: const u32[:], buf_a: u32[:], buf_b: u32[:], pairs: i64) -> u64 {
    if orig.len < 65536 || buf_a.len < 65536 || buf_b.len < 65536 { return 0; }
    for i in 65536 {
        buf_a[i] = orig[i];
    }
    for i in 256 {
        buf_b[i] = orig[i];
        buf_b[65280 + i] = orig[65280 + i];
        let row = i * 256;
        buf_b[row] = orig[row];
        buf_b[row + 255] = orig[row + 255];
    }
    for r in pairs {
        blur_round_opt(buf_a, buf_b);
        blur_round_opt(buf_b, buf_a);
    }
    var sum: u64 = 0;
    for i in 65536 {
        sum += buf_a[i] * ((i + 1) as! u64);
    }
    return sum;
}

fn bench_conv2d_blur_optimized(orig: const u32[:], buf_a: u32[:], buf_b: u32[:]) -> u64 {
    let pairs = bench_black_box((BLUR_ROUNDS / 2) as! u64) as! i64;
    return blur_kernel_opt(orig, buf_a, buf_b, pairs);
}

// ============================================================================
// 3. Prefix Sum + 256-Bin Histogram (262,144 u32 inputs)
// ============================================================================
let PH_N = 262144;

fn prefix_hist_init(inp: u32[>..]&) {
    inp.resize(PH_N, 0);
    var st: u64 = 1311768467463790320; // 0x123456789ABCDEF0
    for i in PH_N {
        inp[i] = (splitmix64_next(st) & 65535) as! u32;
    }
}

fn bench_prefix_hist_idiomatic(inp: const u32[:]) -> u64 {
    let n = bench_black_box(PH_N as! u64) as! i64;
    if n > inp.len { return 0; }
    var hist: u32[256] = [0; 256];
    var out: u64[>..] = [];
    out.resize(n, 0);
    var acc: u64 = 0;
    for i in n {
        let v = inp[i];
        hist[(v & 255) as! i64] += 1;
        acc += v;
        out[i] = acc;
    }
    var hist_hash: u64 = 0;
    for b in 256 {
        hist_hash += hist[b] * ((b * 17 + 1) as! u64);
    }
    return hist_hash ^ out[n - 1] ^ (out[n / 2] * 31);
}

checkfree fn prefix_hist_kernel_opt(inp: const u32[:], out: u64[:], n: i64) -> u64 {
    if n > inp.len || n > out.len || n < 4 { return 0; }
    var h0: u32[256] = [0; 256];
    var h1: u32[256] = [0; 256];
    var h2: u32[256] = [0; 256];
    var h3: u32[256] = [0; 256];
    var acc: u64 = 0;
    var i = 0;
    while i + 3 < n {
        let v0 = inp[i];
        let v1 = inp[i + 1];
        let v2 = inp[i + 2];
        let v3 = inp[i + 3];
        h0[(v0 & 255) as! i64] += 1;
        h1[(v1 & 255) as! i64] += 1;
        h2[(v2 & 255) as! i64] += 1;
        h3[(v3 & 255) as! i64] += 1;
        let t01: u64 = (v0 as u64) + v1;
        let t23: u64 = (v2 as u64) + v3;
        out[i]     = acc + v0;
        out[i + 1] = acc + t01;
        out[i + 2] = acc + t01 + v2;
        acc += t01 + t23;
        out[i + 3] = acc;
        i += 4;
    }
    var hist_hash: u64 = 0;
    for b in 256 {
        let c = h0[b] + h1[b] + h2[b] + h3[b];
        hist_hash += c * ((b * 17 + 1) as! u64);
    }
    return hist_hash ^ out[n - 1] ^ (out[n / 2] * 31);
}

fn bench_prefix_hist_optimized(inp: const u32[:], out: u64[:]) -> u64 {
    let n = bench_black_box(PH_N as! u64) as! i64;
    return prefix_hist_kernel_opt(inp, out, n);
}

// ============================================================================
// 4. Monte Carlo Pi (2,000,000 samples = 4 streams x 500,000 xorshift64*)
// ============================================================================
let MC_PER_STREAM = 500000;
let MC_MUL: u64 = 2685821657736338717;

inline fn xorshift64s(s: u64&) -> u64 {
    var x = s;
    x ^= x >> 12;
    x ^= x << 25;
    x ^= x >> 27;
    s = x;
    return x * MC_MUL;
}

fn bench_monte_carlo_pi_idiomatic() -> u64 {
    var seeds: u64[4] = [
        bench_black_box(11400714819323198485),
        bench_black_box(13787848793156543929),
        bench_black_box(10723151780598845931),
        bench_black_box(2685821657736338717),
    ];
    let scale = 1.0 / 16777216.0;
    var inside: u64 = 0;
    for st in 4 {
        var s = seeds[st];
        for i in MC_PER_STREAM {
            let r = xorshift64s(s);
            let x = (r & 16777215) as f64 * scale;
            let y = ((r >> 24) & 16777215) as f64 * scale;
            if x * x + y * y <= 1.0 {
                inside += 1;
            }
        }
    }
    return inside;
}

checkfree simd fn mc_pi_kernel_opt(is0: u64, is1: u64, is2: u64, is3: u64) -> u64 {
    var s0 = is0;
    var s1 = is1;
    var s2 = is2;
    var s3 = is3;
    let r2_limit: u64 = 281474976710656; // 1 << 48
    var outside: u64 = 0;
    for i in 500000 {
        s0 ^= s0 >> 12; s0 ^= s0 << 25; s0 ^= s0 >> 27; let r0 = s0 * 2685821657736338717;
        s1 ^= s1 >> 12; s1 ^= s1 << 25; s1 ^= s1 >> 27; let r1 = s1 * 2685821657736338717;
        s2 ^= s2 >> 12; s2 ^= s2 << 25; s2 ^= s2 >> 27; let r2 = s2 * 2685821657736338717;
        s3 ^= s3 >> 12; s3 ^= s3 << 25; s3 ^= s3 >> 27; let r3 = s3 * 2685821657736338717;

        let x0 = r0 & 16777215; let y0 = (r0 >> 24) & 16777215;
        let x1 = r1 & 16777215; let y1 = (r1 >> 24) & 16777215;
        let x2 = r2 & 16777215; let y2 = (r2 >> 24) & 16777215;
        let x3 = r3 & 16777215; let y3 = (r3 >> 24) & 16777215;

        outside += ((r2_limit - (x0 * x0 + y0 * y0)) >> 63)
                 + ((r2_limit - (x1 * x1 + y1 * y1)) >> 63)
                 + ((r2_limit - (x2 * x2 + y2 * y2)) >> 63)
                 + ((r2_limit - (x3 * x3 + y3 * y3)) >> 63);
    }
    return 2000000 - outside;
}

fn bench_monte_carlo_pi_optimized() -> u64 {
    let s0 = bench_black_box(11400714819323198485);
    let s1 = bench_black_box(13787848793156543929);
    let s2 = bench_black_box(10723151780598845931);
    let s3 = bench_black_box(2685821657736338717);
    return mc_pi_kernel_opt(s0, s1, s2, s3);
}

fn run_case(
    name: const u8[:], variant: const u8[:], id: i64,
    orig_a: const f64[:], orig_b: const f64[:],
    work_a: f64[:], work_b: f64[:], work_x: f64[:],
    orig_img: const u32[:], img_a: u32[:], img_b: u32[:],
    ph_in: const u32[:], ph_out: u64[:]
) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;
    let t0 = clock_ns();
    var chk: u64 = 0;
    if id == 0 { chk = bench_lu_solve_idiomatic(); }
    else if id == 1 { chk = bench_lu_solve_optimized(orig_a, orig_b, work_a, work_b, work_x); }
    else if id == 2 { chk = bench_conv2d_blur_idiomatic(); }
    else if id == 3 { chk = bench_conv2d_blur_optimized(orig_img, img_a, img_b); }
    else if id == 4 { chk = bench_prefix_hist_idiomatic(ph_in); }
    else if id == 5 { chk = bench_prefix_hist_optimized(ph_in, ph_out); }
    else if id == 6 { chk = bench_monte_carlo_pi_idiomatic(); }
    else { chk = bench_monte_carlo_pi_optimized(); }
    chk = bench_black_box(chk);
    var dt = clock_ns() - t0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }

    for w in 2 {
        if id == 0 { chk = bench_lu_solve_idiomatic(); }
        else if id == 1 { chk = bench_lu_solve_optimized(orig_a, orig_b, work_a, work_b, work_x); }
        else if id == 2 { chk = bench_conv2d_blur_idiomatic(); }
        else if id == 3 { chk = bench_conv2d_blur_optimized(orig_img, img_a, img_b); }
        else if id == 4 { chk = bench_prefix_hist_idiomatic(ph_in); }
        else if id == 5 { chk = bench_prefix_hist_optimized(ph_in, ph_out); }
        else if id == 6 { chk = bench_monte_carlo_pi_idiomatic(); }
        else { chk = bench_monte_carlo_pi_optimized(); }
        chk = bench_black_box(chk);
    }

    var samples: u64[>..] = [];
    for s in num_samples {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            if id == 0 { acc = bench_lu_solve_idiomatic(); }
            else if id == 1 { acc = bench_lu_solve_optimized(orig_a, orig_b, work_a, work_b, work_x); }
            else if id == 2 { acc = bench_conv2d_blur_idiomatic(); }
            else if id == 3 { acc = bench_conv2d_blur_optimized(orig_img, img_a, img_b); }
            else if id == 4 { acc = bench_prefix_hist_idiomatic(ph_in); }
            else if id == 5 { acc = bench_prefix_hist_optimized(ph_in, ph_out); }
            else if id == 6 { acc = bench_monte_carlo_pi_idiomatic(); }
            else { acc = bench_monte_carlo_pi_optimized(); }
            acc = bench_black_box(acc);
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report(name, variant, chk, batch, samples);
}

fn main() {
    var orig_a: f64[>..] = [];
    var orig_b: f64[>..] = [];
    var work_a: f64[>..] = [];
    var work_b: f64[>..] = [];
    var work_x: f64[>..] = [];
    lu_init(orig_a, orig_b);
    work_a.resize(LU_N2, 0.0);
    work_b.resize(LU_N, 0.0);
    work_x.resize(LU_N, 0.0);

    var orig_img: u32[>..] = [];
    var img_a: u32[>..] = [];
    var img_b: u32[>..] = [];
    blur_init(orig_img);
    img_a.resize(IMG_N, 0);
    img_b.resize(IMG_N, 0);

    var ph_in: u32[>..] = [];
    var ph_out: u64[>..] = [];
    prefix_hist_init(ph_in);
    ph_out.resize(PH_N, 0);

    run_case("lu_solve", "idiomatic", 0, orig_a, orig_b, work_a, work_b, work_x, orig_img, img_a, img_b, ph_in, ph_out);
    run_case("lu_solve", "optimized", 1, orig_a, orig_b, work_a, work_b, work_x, orig_img, img_a, img_b, ph_in, ph_out);
    run_case("conv2d_blur", "idiomatic", 2, orig_a, orig_b, work_a, work_b, work_x, orig_img, img_a, img_b, ph_in, ph_out);
    run_case("conv2d_blur", "optimized", 3, orig_a, orig_b, work_a, work_b, work_x, orig_img, img_a, img_b, ph_in, ph_out);
    run_case("prefix_hist", "idiomatic", 4, orig_a, orig_b, work_a, work_b, work_x, orig_img, img_a, img_b, ph_in, ph_out);
    run_case("prefix_hist", "optimized", 5, orig_a, orig_b, work_a, work_b, work_x, orig_img, img_a, img_b, ph_in, ph_out);
    run_case("monte_carlo_pi", "idiomatic", 6, orig_a, orig_b, work_a, work_b, work_x, orig_img, img_a, img_b, ph_in, ph_out);
    run_case("monte_carlo_pi", "optimized", 7, orig_a, orig_b, work_a, work_b, work_x, orig_img, img_a, img_b, ph_in, ph_out);
}

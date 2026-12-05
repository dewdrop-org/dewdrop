import std;
import os;
import math;
import bench_common;

var g_bb_f64: f64 = 0.0;

checkfree fn bb_f64(x: f64) -> f64 {
    g_bb_f64 = x;
    return g_bb_f64;
}

// ============================================================================
// 1. N-Body (5-body solar system, 50,000 steps)
// ============================================================================
let NBODY_PI = 3.14159265358979323846;
let NBODY_SOLAR_MASS = 4.0 * NBODY_PI * NBODY_PI;
let NBODY_DAYS_PER_YEAR = 365.24;
let NBODY_STEPS = 50000;

struct Body {
    x: f64, y: f64, z: f64,
    vx: f64, vy: f64, vz: f64,
    mass: f64,
}

fn nbody_init() -> Body[5] {
    var b: Body[5] = [
        Body { 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, NBODY_SOLAR_MASS },
        Body {
            4.84143144246472090e+00, -1.16032004402742839e+00, -1.03622044471123109e-01,
            1.66007664274403694e-03 * NBODY_DAYS_PER_YEAR,
            7.69901118419740425e-03 * NBODY_DAYS_PER_YEAR,
            -6.90460016972063023e-05 * NBODY_DAYS_PER_YEAR,
            9.54791938424326609e-04 * NBODY_SOLAR_MASS
        },
        Body {
            8.34336671824457987e+00, 4.12479856412430479e+00, -4.03523417114321381e-01,
            -2.76742510726862411e-03 * NBODY_DAYS_PER_YEAR,
            4.99852801234917238e-03 * NBODY_DAYS_PER_YEAR,
            2.30417297573763929e-05 * NBODY_DAYS_PER_YEAR,
            2.85885980666130812e-04 * NBODY_SOLAR_MASS
        },
        Body {
            1.28943695621391310e+01, -1.51111514016986312e+01, -2.23307578892655734e-01,
            2.96460137564761618e-03 * NBODY_DAYS_PER_YEAR,
            2.37847173959480950e-03 * NBODY_DAYS_PER_YEAR,
            -2.96589568540237556e-05 * NBODY_DAYS_PER_YEAR,
            4.36624404335156298e-05 * NBODY_SOLAR_MASS
        },
        Body {
            1.53796971148509165e+01, -2.59193146099879641e+01, 1.79258772950371181e-01,
            2.68067772490389322e-03 * NBODY_DAYS_PER_YEAR,
            1.62824170038242295e-03 * NBODY_DAYS_PER_YEAR,
            -9.51592254519715870e-05 * NBODY_DAYS_PER_YEAR,
            5.15138902046611451e-05 * NBODY_SOLAR_MASS
        },
    ];
    var px = 0.0; var py = 0.0; var pz = 0.0;
    for i in 5 {
        px += b[i].vx * b[i].mass;
        py += b[i].vy * b[i].mass;
        pz += b[i].vz * b[i].mass;
    }
    b[0].vx = -px / NBODY_SOLAR_MASS;
    b[0].vy = -py / NBODY_SOLAR_MASS;
    b[0].vz = -pz / NBODY_SOLAR_MASS;
    return b;
}

fn nbody_energy(b: const Body[5]&) -> f64 {
    var e = 0.0;
    for i in 5 {
        e += 0.5 * b[i].mass * (b[i].vx * b[i].vx + b[i].vy * b[i].vy + b[i].vz * b[i].vz);
        for j in (i + 1)..5 {
            let dx = b[i].x - b[j].x;
            let dy = b[i].y - b[j].y;
            let dz = b[i].z - b[j].z;
            e -= (b[i].mass * b[j].mass) / sqrt(dx * dx + dy * dy + dz * dz);
        }
    }
    return e;
}

fn bench_nbody_idiomatic() -> u64 {
    var b = nbody_init();
    let dt = bb_f64(0.01);
    for step in NBODY_STEPS {
        for i in 5 {
            for j in (i + 1)..5 {
                let dx = b[i].x - b[j].x;
                let dy = b[i].y - b[j].y;
                let dz = b[i].z - b[j].z;
                let d2 = dx * dx + dy * dy + dz * dz;
                let mag = dt / (d2 * sqrt(d2));
                let mi = b[i].mass * mag;
                let mj = b[j].mass * mag;
                b[i].vx -= dx * mj; b[i].vy -= dy * mj; b[i].vz -= dz * mj;
                b[j].vx += dx * mi; b[j].vy += dy * mi; b[j].vz += dz * mi;
            }
        }
        for i in 5 {
            b[i].x += dt * b[i].vx;
            b[i].y += dt * b[i].vy;
            b[i].z += dt * b[i].vz;
        }
    }
    return round(abs(nbody_energy(b)) * 100000000.0) as! u64;
}

checkfree simd fn nbody_step_opt(
    x: f64[5]&, y: f64[5]&, z: f64[5]&,
    vx: f64[5]&, vy: f64[5]&, vz: f64[5]&,
    m: const f64[5]&, dt: f64, steps: i64
) {
    let m0 = m[0]; let m1 = m[1]; let m2 = m[2]; let m3 = m[3]; let m4 = m[4];
    var x0 = x[0]; var y0 = y[0]; var z0 = z[0];
    var x1 = x[1]; var y1 = y[1]; var z1 = z[1];
    var x2 = x[2]; var y2 = y[2]; var z2 = z[2];
    var x3 = x[3]; var y3 = y[3]; var z3 = z[3];
    var x4 = x[4]; var y4 = y[4]; var z4 = z[4];
    var vx0 = vx[0]; var vy0 = vy[0]; var vz0 = vz[0];
    var vx1 = vx[1]; var vy1 = vy[1]; var vz1 = vz[1];
    var vx2 = vx[2]; var vy2 = vy[2]; var vz2 = vz[2];
    var vx3 = vx[3]; var vy3 = vy[3]; var vz3 = vz[3];
    var vx4 = vx[4]; var vy4 = vy[4]; var vz4 = vz[4];

    var dx: f64[10] = [0.0; 10];
    var dy: f64[10] = [0.0; 10];
    var dz: f64[10] = [0.0; 10];
    var mag: f64[10] = [0.0; 10];

    for step in steps {
        dx[0] = x0 - x1; dy[0] = y0 - y1; dz[0] = z0 - z1;
        dx[1] = x0 - x2; dy[1] = y0 - y2; dz[1] = z0 - z2;
        dx[2] = x0 - x3; dy[2] = y0 - y3; dz[2] = z0 - z3;
        dx[3] = x0 - x4; dy[3] = y0 - y4; dz[3] = z0 - z4;
        dx[4] = x1 - x2; dy[4] = y1 - y2; dz[4] = z1 - z2;
        dx[5] = x1 - x3; dy[5] = y1 - y3; dz[5] = z1 - z3;
        dx[6] = x1 - x4; dy[6] = y1 - y4; dz[6] = z1 - z4;
        dx[7] = x2 - x3; dy[7] = y2 - y3; dz[7] = z2 - z3;
        dx[8] = x2 - x4; dy[8] = y2 - y4; dz[8] = z2 - z4;
        dx[9] = x3 - x4; dy[9] = y3 - y4; dz[9] = z3 - z4;

        for k in 10 {
            let d2 = dx[k] * dx[k] + dy[k] * dy[k] + dz[k] * dz[k];
            mag[k] = dt / (d2 * sqrt(d2));
        }

        var g = mag[0];
        vx0 -= dx[0] * m1 * g; vy0 -= dy[0] * m1 * g; vz0 -= dz[0] * m1 * g;
        vx1 += dx[0] * m0 * g; vy1 += dy[0] * m0 * g; vz1 += dz[0] * m0 * g;
        g = mag[1];
        vx0 -= dx[1] * m2 * g; vy0 -= dy[1] * m2 * g; vz0 -= dz[1] * m2 * g;
        vx2 += dx[1] * m0 * g; vy2 += dy[1] * m0 * g; vz2 += dz[1] * m0 * g;
        g = mag[2];
        vx0 -= dx[2] * m3 * g; vy0 -= dy[2] * m3 * g; vz0 -= dz[2] * m3 * g;
        vx3 += dx[2] * m0 * g; vy3 += dy[2] * m0 * g; vz3 += dz[2] * m0 * g;
        g = mag[3];
        vx0 -= dx[3] * m4 * g; vy0 -= dy[3] * m4 * g; vz0 -= dz[3] * m4 * g;
        vx4 += dx[3] * m0 * g; vy4 += dy[3] * m0 * g; vz4 += dz[3] * m0 * g;
        g = mag[4];
        vx1 -= dx[4] * m2 * g; vy1 -= dy[4] * m2 * g; vz1 -= dz[4] * m2 * g;
        vx2 += dx[4] * m1 * g; vy2 += dy[4] * m1 * g; vz2 += dz[4] * m1 * g;
        g = mag[5];
        vx1 -= dx[5] * m3 * g; vy1 -= dy[5] * m3 * g; vz1 -= dz[5] * m3 * g;
        vx3 += dx[5] * m1 * g; vy3 += dy[5] * m1 * g; vz3 += dz[5] * m1 * g;
        g = mag[6];
        vx1 -= dx[6] * m4 * g; vy1 -= dy[6] * m4 * g; vz1 -= dz[6] * m4 * g;
        vx4 += dx[6] * m1 * g; vy4 += dy[6] * m1 * g; vz4 += dz[6] * m1 * g;
        g = mag[7];
        vx2 -= dx[7] * m3 * g; vy2 -= dy[7] * m3 * g; vz2 -= dz[7] * m3 * g;
        vx3 += dx[7] * m2 * g; vy3 += dy[7] * m2 * g; vz3 += dz[7] * m2 * g;
        g = mag[8];
        vx2 -= dx[8] * m4 * g; vy2 -= dy[8] * m4 * g; vz2 -= dz[8] * m4 * g;
        vx4 += dx[8] * m2 * g; vy4 += dy[8] * m2 * g; vz4 += dz[8] * m2 * g;
        g = mag[9];
        vx3 -= dx[9] * m4 * g; vy3 -= dy[9] * m4 * g; vz3 -= dz[9] * m4 * g;
        vx4 += dx[9] * m3 * g; vy4 += dy[9] * m3 * g; vz4 += dz[9] * m3 * g;

        x0 += dt * vx0; y0 += dt * vy0; z0 += dt * vz0;
        x1 += dt * vx1; y1 += dt * vy1; z1 += dt * vz1;
        x2 += dt * vx2; y2 += dt * vy2; z2 += dt * vz2;
        x3 += dt * vx3; y3 += dt * vy3; z3 += dt * vz3;
        x4 += dt * vx4; y4 += dt * vy4; z4 += dt * vz4;
    }

    x[0] = x0; y[0] = y0; z[0] = z0; vx[0] = vx0; vy[0] = vy0; vz[0] = vz0;
    x[1] = x1; y[1] = y1; z[1] = z1; vx[1] = vx1; vy[1] = vy1; vz[1] = vz1;
    x[2] = x2; y[2] = y2; z[2] = z2; vx[2] = vx2; vy[2] = vy2; vz[2] = vz2;
    x[3] = x3; y[3] = y3; z[3] = z3; vx[3] = vx3; vy[3] = vy3; vz[3] = vz3;
    x[4] = x4; y[4] = y4; z[4] = z4; vx[4] = vx4; vy[4] = vy4; vz[4] = vz4;
}

fn bench_nbody_optimized() -> u64 {
    var b = nbody_init();
    var x: f64[5] = [0.0; 5]; var y: f64[5] = [0.0; 5]; var z: f64[5] = [0.0; 5];
    var vx: f64[5] = [0.0; 5]; var vy: f64[5] = [0.0; 5]; var vz: f64[5] = [0.0; 5];
    var m: f64[5] = [0.0; 5];
    for i in 5 {
        x[i] = b[i].x; y[i] = b[i].y; z[i] = b[i].z;
        vx[i] = b[i].vx; vy[i] = b[i].vy; vz[i] = b[i].vz;
        m[i] = b[i].mass;
    }
    let dt = bb_f64(0.01);
    nbody_step_opt(x, y, z, vx, vy, vz, m, dt, NBODY_STEPS);
    for i in 5 {
        b[i].x = x[i]; b[i].y = y[i]; b[i].z = z[i];
        b[i].vx = vx[i]; b[i].vy = vy[i]; b[i].vz = vz[i];
    }
    return round(abs(nbody_energy(b)) * 100000000.0) as! u64;
}

// ============================================================================
// 2. Mandelbrot (256x256, max_iter=256)
// ============================================================================
let MANDEL_W = 256;
let MANDEL_H = 256;
let MANDEL_MAX = 256;

fn bench_mandelbrot_idiomatic() -> u64 {
    var total: u64 = 0;
    let x0 = bb_f64(-2.0); let y0 = -1.25;
    let dx = 2.5 / MANDEL_W as f64;
    let dy = 2.5 / MANDEL_H as f64;
    for py in MANDEL_H {
        let cy = y0 + py as f64 * dy;
        for px in MANDEL_W {
            let cx = x0 + px as f64 * dx;
            var zr = 0.0; var zi = 0.0;
            var iter = 0;
            while iter < MANDEL_MAX {
                let zr2 = zr * zr;
                let zi2 = zi * zi;
                if zr2 + zi2 > 4.0 { break; }
                zi = 2.0 * zr * zi + cy;
                zr = zr2 - zi2 + cx;
                iter += 1;
            }
            total += iter as! u64;
        }
    }
    return total;
}

checkfree inline fn mandel_in_bulb(cx: f64, cy2: f64) -> bool {
    let xm = cx - 0.25;
    let q = xm * xm + cy2;
    let xp = cx + 1.0;
    return (q * (q + xm) <= 0.25 * cy2) || (xp * xp + cy2 <= 0.0625);
}

checkfree inline fn mandel_scalar(cx: f64, cy: f64) -> u64 {
    var zr = 0.0; var zi = 0.0;
    var iter = 0;
    while iter < 256 {
        let zr2 = zr * zr;
        let zi2 = zi * zi;
        if zr2 + zi2 > 4.0 { return iter as! u64; }
        zi = 2.0 * zr * zi + cy;
        zr = zr2 - zi2 + cx;
        iter += 1;
    }
    return 256;
}

checkfree simd fn mandel_vec4(cx0: f64, dx: f64, cy: f64) -> u64 {
    let cx: f64[4] = [cx0, cx0 + dx, cx0 + 2.0 * dx, cx0 + 3.0 * dx];
    var zr: f64[4] = [0.0; 4];
    var zi: f64[4] = [0.0; 4];
    var alive: i64[4] = [1, 1, 1, 1];
    var cnt: i64[4] = [0; 4];
    for iter in 256 {
        var zr2: f64[4] = [0.0; 4];
        var zi2: f64[4] = [0.0; 4];
        var m: f64[4] = [0.0; 4];
        for k in 4 {
            zr2[k] = zr[k] * zr[k];
            zi2[k] = zi[k] * zi[k];
            m[k] = zr2[k] + zi2[k];
        }
        if m[0] > 4.0 { alive[0] = 0; }
        if m[1] > 4.0 { alive[1] = 0; }
        if m[2] > 4.0 { alive[2] = 0; }
        if m[3] > 4.0 { alive[3] = 0; }
        if (alive[0] | alive[1] | alive[2] | alive[3]) == 0 { break; }
        for k in 4 {
            cnt[k] += alive[k];
            zi[k] = (zr[k] + zr[k]) * zi[k] + cy;
            zr[k] = (zr2[k] - zi2[k]) + cx[k];
        }
    }
    return (cnt[0] + cnt[1] + cnt[2] + cnt[3]) as! u64;
}

checkfree simd fn mandel_row_opt(cy: f64, x0: f64, dx: f64) -> u64 {
    let cy2 = cy * cy;
    var row_sum: u64 = 0;
    var px = 0;
    while px < 256 {
        let cx0 = x0 + px as f64 * dx;
        let in0 = mandel_in_bulb(cx0, cy2);
        let in1 = mandel_in_bulb(cx0 + dx, cy2);
        let in2 = mandel_in_bulb(cx0 + 2.0 * dx, cy2);
        let in3 = mandel_in_bulb(cx0 + 3.0 * dx, cy2);
        if in0 && in1 && in2 && in3 {
            row_sum += 1024;
        } else if !in0 && !in1 && !in2 && !in3 {
            row_sum += mandel_vec4(cx0, dx, cy);
        } else {
            if in0 { row_sum += 256; } else { row_sum += mandel_scalar(cx0, cy); }
            if in1 { row_sum += 256; } else { row_sum += mandel_scalar(cx0 + dx, cy); }
            if in2 { row_sum += 256; } else { row_sum += mandel_scalar(cx0 + 2.0 * dx, cy); }
            if in3 { row_sum += 256; } else { row_sum += mandel_scalar(cx0 + 3.0 * dx, cy); }
        }
        px += 4;
    }
    return row_sum;
}

fn bench_mandelbrot_optimized() -> u64 {
    let x0 = bb_f64(-2.0); let y0 = -1.25;
    let dx = 2.5 / MANDEL_W as f64;
    let dy = 2.5 / MANDEL_H as f64;
    var total = mandel_row_opt(y0, x0, dx) + mandel_row_opt(0.0, x0, dx);
    for py in 1..128 {
        let cy = y0 + py as f64 * dy;
        total += mandel_row_opt(cy, x0, dx) << 1;
    }
    return total;
}

// ============================================================================
// 3. Dense Matrix Multiplication (128x128 f64)
// ============================================================================
let MAT_N = 128;

fn matmul_init(a: f64[>..]&, b: f64[>..]&) {
    a.resize(MAT_N * MAT_N, 0.0);
    b.resize(MAT_N * MAT_N, 0.0);
    for i in MAT_N {
        for j in MAT_N {
            a[i * MAT_N + j] = ((i * 131 + j * 17) & 63) as f64 * 0.015625;
            b[i * MAT_N + j] = ((i * 29 + j * 97) & 63) as f64 * 0.015625;
        }
    }
}

fn bench_matmul_idiomatic(a: const f64[:], b: const f64[:], c: f64[:]) -> u64 {
    for i in MAT_N {
        for j in MAT_N {
            var sum = 0.0;
            for k in MAT_N {
                sum += a[i * MAT_N + k] * b[k * MAT_N + j];
            }
            c[i * MAT_N + j] = sum;
        }
    }
    var total = 0.0;
    for v in c { total += v; }
    return round(total * 4096.0) as! u64;
}

checkfree simd fn matmul_kernel_opt(a: const f64[:], b: const f64[:], c: f64[:]) -> f64 {
    if a.len < 16384 || b.len < 16384 || c.len < 16384 { return 0.0; }
    for ib in 32 {
        let r0 = ib * 512;
        let r1 = r0 + 128;
        let r2 = r0 + 256;
        let r3 = r0 + 384;
        for jb in 16 {
            let j = jb * 8;
            var c00: f64[4] = [0.0; 4]; var c01: f64[4] = [0.0; 4];
            var c10: f64[4] = [0.0; 4]; var c11: f64[4] = [0.0; 4];
            var c20: f64[4] = [0.0; 4]; var c21: f64[4] = [0.0; 4];
            var c30: f64[4] = [0.0; 4]; var c31: f64[4] = [0.0; 4];
            for k in 128 {
                let bk = k * 128 + j;
                let a0 = a[r0 + k];
                let a1 = a[r1 + k];
                let a2 = a[r2 + k];
                let a3 = a[r3 + k];
                for m in 4 {
                    let b0 = b[bk + m];
                    let b1 = b[bk + 4 + m];
                    c00[m] += a0 * b0; c01[m] += a0 * b1;
                    c10[m] += a1 * b0; c11[m] += a1 * b1;
                    c20[m] += a2 * b0; c21[m] += a2 * b1;
                    c30[m] += a3 * b0; c31[m] += a3 * b1;
                }
            }
            for m in 4 {
                c[r0 + j + m] = c00[m]; c[r0 + j + 4 + m] = c01[m];
                c[r1 + j + m] = c10[m]; c[r1 + j + 4 + m] = c11[m];
                c[r2 + j + m] = c20[m]; c[r2 + j + 4 + m] = c21[m];
                c[r3 + j + m] = c30[m]; c[r3 + j + 4 + m] = c31[m];
            }
        }
    }
    var vt: f64[4] = [0.0; 4];
    for idx4 in 4096 {
        let idx = idx4 * 4;
        for m in 4 { vt[m] += c[idx + m]; }
    }
    return (vt[0] + vt[1]) + (vt[2] + vt[3]);
}

fn bench_matmul_optimized(a: const f64[:], b: const f64[:], c: f64[:]) -> u64 {
    let total = matmul_kernel_opt(a, b, c);
    return round(total * 4096.0) as! u64;
}

// ============================================================================
// 4. Spectral Norm (N=400, 10 power iterations)
// ============================================================================
let SPEC_N = 400;

inline fn eval_a(i: i64, j: i64) -> f64 {
    let ij = i + j;
    return 1.0 / ((ij * (ij + 1)) / 2 + i + 1) as f64;
}

fn bench_spectral_idiomatic() -> u64 {
    let init_v = bb_f64(1.0);
    var u: f64[400] = [init_v; 400];
    var v: f64[400] = [0.0; 400];
    var tmp: f64[400] = [0.0; 400];
    for it in 10 {
        for i in SPEC_N {
            var s = 0.0;
            for j in SPEC_N { s += eval_a(i, j) * u[j]; }
            tmp[i] = s;
        }
        for i in SPEC_N {
            var s = 0.0;
            for j in SPEC_N { s += eval_a(j, i) * tmp[j]; }
            v[i] = s;
        }
        for i in SPEC_N {
            var s = 0.0;
            for j in SPEC_N { s += eval_a(i, j) * v[j]; }
            tmp[i] = s;
        }
        for i in SPEC_N {
            var s = 0.0;
            for j in SPEC_N { s += eval_a(j, i) * tmp[j]; }
            u[i] = s;
        }
    }
    var vbv = 0.0; var vv = 0.0;
    for i in SPEC_N { vbv += u[i] * v[i]; vv += v[i] * v[i]; }
    return round(sqrt(vbv / vv) * 1000000000.0) as! u64;
}

checkfree simd fn spec_av_opt(u: const f64[400]&, out: f64[400]&) {
    for i in 400 {
        let base = (i * (i + 1)) / 2 + i + 1;
        let s = i + 1;
        var vidx0: f64[4] = [
            base as f64,
            (base + s) as f64,
            (base + 2 * s + 1) as f64,
            (base + 3 * s + 3) as f64,
        ];
        var vinc0: f64[4] = [
            (4 * s + 6) as f64,
            (4 * s + 10) as f64,
            (4 * s + 14) as f64,
            (4 * s + 18) as f64,
        ];
        var vidx1: f64[4] = [0.0; 4];
        var vinc1: f64[4] = [0.0; 4];
        for k in 4 {
            vidx1[k] = vidx0[k] + vinc0[k];
            let t1 = vinc0[k] + 16.0;
            vinc0[k] = vinc0[k] + t1;
            vinc1[k] = vinc0[k] + 32.0;
        }
        var acc0: f64[4] = [0.0; 4];
        var acc1: f64[4] = [0.0; 4];
        for jb in 50 {
            let j = jb * 8;
            for k in 4 {
                acc0[k] += u[j + k] / vidx0[k];
                acc1[k] += u[j + 4 + k] / vidx1[k];
                vidx0[k] += vinc0[k];
                vidx1[k] += vinc1[k];
                vinc0[k] += 64.0;
                vinc1[k] += 64.0;
            }
        }
        out[i] = ((acc0[0] + acc1[0]) + (acc0[1] + acc1[1])) + ((acc0[2] + acc1[2]) + (acc0[3] + acc1[3]));
    }
}

checkfree simd fn spec_atv_opt(u: const f64[400]&, out: f64[400]&) {
    for i in 400 {
        let base = (i * (i + 1)) / 2 + 1;
        let s = i + 2;
        var vidx0: f64[4] = [
            base as f64,
            (base + s) as f64,
            (base + 2 * s + 1) as f64,
            (base + 3 * s + 3) as f64,
        ];
        var vinc0: f64[4] = [
            (4 * s + 6) as f64,
            (4 * s + 10) as f64,
            (4 * s + 14) as f64,
            (4 * s + 18) as f64,
        ];
        var vidx1: f64[4] = [0.0; 4];
        var vinc1: f64[4] = [0.0; 4];
        for k in 4 {
            vidx1[k] = vidx0[k] + vinc0[k];
            let t1 = vinc0[k] + 16.0;
            vinc0[k] = vinc0[k] + t1;
            vinc1[k] = vinc0[k] + 32.0;
        }
        var acc0: f64[4] = [0.0; 4];
        var acc1: f64[4] = [0.0; 4];
        for jb in 50 {
            let j = jb * 8;
            for k in 4 {
                acc0[k] += u[j + k] / vidx0[k];
                acc1[k] += u[j + 4 + k] / vidx1[k];
                vidx0[k] += vinc0[k];
                vidx1[k] += vinc1[k];
                vinc0[k] += 64.0;
                vinc1[k] += 64.0;
            }
        }
        out[i] = ((acc0[0] + acc1[0]) + (acc0[1] + acc1[1])) + ((acc0[2] + acc1[2]) + (acc0[3] + acc1[3]));
    }
}

fn bench_spectral_optimized() -> u64 {
    let init_v = bb_f64(1.0);
    var u: f64[400] = [init_v; 400];
    var v: f64[400] = [0.0; 400];
    var tmp: f64[400] = [0.0; 400];
    for it in 10 {
        spec_av_opt(u, tmp);
        spec_atv_opt(tmp, v);
        spec_av_opt(v, tmp);
        spec_atv_opt(tmp, u);
    }
    var vbv = 0.0; var vv = 0.0;
    for i in SPEC_N { vbv += u[i] * v[i]; vv += v[i] * v[i]; }
    return round(sqrt(vbv / vv) * 1000000000.0) as! u64;
}

// ============================================================================
// 5. Raytrace Spheres (128x128, 8 spheres, diffuse + shadow ray)
// ============================================================================
let RT_W = 128;
let RT_H = 128;

struct Vec3 { x: f64, y: f64, z: f64 }
struct Sphere { c: Vec3, r: f64, albedo: f64 }

inline fn v3_sub(a: Vec3, b: Vec3) -> Vec3 { Vec3 { a.x - b.x, a.y - b.y, a.z - b.z } }
inline fn v3_add(a: Vec3, b: Vec3) -> Vec3 { Vec3 { a.x + b.x, a.y + b.y, a.z + b.z } }
inline fn v3_scale(a: Vec3, s: f64) -> Vec3 { Vec3 { a.x * s, a.y * s, a.z * s } }
inline fn v3_dot(a: Vec3, b: Vec3) -> f64 { a.x * b.x + a.y * b.y + a.z * b.z }
inline fn v3_norm(a: Vec3) -> Vec3 { v3_scale(a, 1.0 / sqrt(v3_dot(a, a))) }

fn rt_spheres() -> Sphere[8] {
    return [
        Sphere { Vec3 { 0.0, -100.5, -3.0 }, 100.0, 0.5 },
        Sphere { Vec3 { 0.0, 0.0, -3.0 }, 0.5, 0.9 },
        Sphere { Vec3 { -1.1, 0.1, -2.8 }, 0.5, 0.8 },
        Sphere { Vec3 { 1.1, 0.1, -2.8 }, 0.5, 0.7 },
        Sphere { Vec3 { -0.6, 0.6, -3.8 }, 0.4, 0.85 },
        Sphere { Vec3 { 0.6, 0.6, -3.8 }, 0.4, 0.75 },
        Sphere { Vec3 { 0.0, 1.2, -4.5 }, 0.55, 0.95 },
        Sphere { Vec3 { 0.2, -0.25, -2.0 }, 0.25, 0.65 },
    ];
}

fn bench_raytrace_idiomatic() -> u64 {
    let spheres = rt_spheres();
    let light_dir = v3_norm(Vec3 { 0.6, 0.8, 0.5 });
    let cam = Vec3 { 0.0, bb_f64(0.35), 0.0 };
    var checksum: u64 = 0;

    for py in RT_H {
        let v = (0.5 - (py as f64 + 0.5) / RT_H as f64) * 1.2;
        for px in RT_W {
            let u = ((px as f64 + 0.5) / RT_W as f64 - 0.5) * 1.2;
            let dir = v3_norm(Vec3 { u, v, -1.0 });
            var best_t = 1e9;
            var hit = -1;
            for i in 8 {
                let oc = v3_sub(cam, spheres[i].c);
                let b = v3_dot(oc, dir);
                let c = v3_dot(oc, oc) - spheres[i].r * spheres[i].r;
                let disc = b * b - c;
                if disc > 0.0 {
                    let t = -b - sqrt(disc);
                    if t > 1e-4 && t < best_t {
                        best_t = t;
                        hit = i;
                    }
                }
            }
            var lum = 0.0;
            if hit >= 0 {
                let p = v3_add(cam, v3_scale(dir, best_t));
                let n = v3_norm(v3_sub(p, spheres[hit].c));
                var ndl = v3_dot(n, light_dir);
                if ndl < 0.0 { ndl = 0.0; }
                if ndl > 0.0 {
                    let orig = v3_add(p, v3_scale(n, 1e-4));
                    for i in 8 {
                        let oc = v3_sub(orig, spheres[i].c);
                        let b = v3_dot(oc, light_dir);
                        let c = v3_dot(oc, oc) - spheres[i].r * spheres[i].r;
                        let disc = b * b - c;
                        if disc > 0.0 && -b - sqrt(disc) > 1e-4 {
                            ndl = 0.0;
                            break;
                        }
                    }
                }
                lum = spheres[hit].albedo * (0.15 + 0.85 * ndl);
            } else {
                lum = 0.1 + 0.2 * (dir.y + 0.5);
            }
            if lum < 0.0 { lum = 0.0; }
            if lum > 1.0 { lum = 1.0; }
            checksum += round(lum * 255.0) as! u64;
        }
    }
    return checksum;
}

checkfree inline fn rt_clamp_byte(lum: f64) -> u64 {
    var cl = lum;
    if cl < 0.0 { cl = 0.0; }
    if cl > 1.0 { cl = 1.0; }
    return round(cl * 255.0) as! u64;
}

checkfree fn rt_shade_one(
    dx: f64, dy: f64, dz: f64, best_t: f64, hit: i64, camy: f64,
    sx: const f64[8]&, sy: const f64[8]&, sz: const f64[8]&,
    sr2: const f64[8]&, sinvr: const f64[8]&, salb: const f64[8]&,
    lx: f64, ly: f64, lz: f64
) -> u64 {
    if hit < 0 || hit >= 8 {
        return rt_clamp_byte(0.1 + 0.2 * (dy + 0.5));
    }
    let pxh = dx * best_t;
    let pyh = camy + dy * best_t;
    let pzh = dz * best_t;
    let ir = sinvr[hit];
    let nx = (pxh - sx[hit]) * ir;
    let ny = (pyh - sy[hit]) * ir;
    let nz = (pzh - sz[hit]) * ir;
    var ndl = nx * lx + ny * ly + nz * lz;
    if ndl > 0.0 {
        let ox = pxh + nx * 1e-4;
        let oy = pyh + ny * 1e-4;
        let oz = pzh + nz * 1e-4;
        for j in 8 {
            let ocx = ox - sx[j]; let ocy = oy - sy[j]; let ocz = oz - sz[j];
            let b = ocx * lx + ocy * ly + ocz * lz;
            if b < 0.0 {
                let c = ocx * ocx + ocy * ocy + ocz * ocz - sr2[j];
                let disc = b * b - c;
                if disc > 0.0 && (-b - sqrt(disc)) > 1e-4 {
                    ndl = 0.0;
                    break;
                }
            }
        }
    } else {
        ndl = 0.0;
    }
    return rt_clamp_byte(salb[hit] * (0.15 + 0.85 * ndl));
}

checkfree simd fn bench_raytrace_optimized() -> u64 {
    let sx: f64[8] = [0.0, 0.0, -1.1, 1.1, -0.6, 0.6, 0.0, 0.2];
    let sy: f64[8] = [-100.5, 0.0, 0.1, 0.1, 0.6, 0.6, 1.2, -0.25];
    let sz: f64[8] = [-3.0, -3.0, -2.8, -2.8, -3.8, -3.8, -4.5, -2.0];
    let sr: f64[8] = [100.0, 0.5, 0.5, 0.5, 0.4, 0.4, 0.55, 0.25];
    let salb: f64[8] = [0.5, 0.9, 0.8, 0.7, 0.85, 0.75, 0.95, 0.65];
    var sr2: f64[8] = [0.0; 8];
    var sinvr: f64[8] = [0.0; 8];
    var ocx0: f64[8] = [0.0; 8];
    var ocy0: f64[8] = [0.0; 8];
    var ocz0: f64[8] = [0.0; 8];
    var c0: f64[8] = [0.0; 8];
    let camy = bb_f64(0.35);
    for i in 8 {
        sr2[i] = sr[i] * sr[i];
        sinvr[i] = 1.0 / sr[i];
        ocx0[i] = -sx[i]; ocy0[i] = camy - sy[i]; ocz0[i] = -sz[i];
        c0[i] = ocx0[i] * ocx0[i] + ocy0[i] * ocy0[i] + ocz0[i] * ocz0[i] - sr2[i];
    }
    let lnorm = 1.0 / sqrt(0.6 * 0.6 + 0.8 * 0.8 + 0.5 * 0.5);
    let lx = 0.6 * lnorm; let ly = 0.8 * lnorm; let lz = 0.5 * lnorm;
    let du = 1.2 / 128.0;
    let u_start = (0.5 / 128.0 - 0.5) * 1.2;
    var checksum: u64 = 0;

    for py in 128 {
        let v = (0.5 - (py as f64 + 0.5) / 128.0) * 1.2;
        let v2p1 = v * v + 1.0;
        var vu: f64[4] = [u_start, u_start + du, u_start + 2.0 * du, u_start + 3.0 * du];
        var px = 0;
        while px < 128 {
            var vdx: f64[4] = [0.0; 4];
            var vdy: f64[4] = [0.0; 4];
            var vdz: f64[4] = [0.0; 4];
            for k in 4 {
                let inv_l = 1.0 / sqrt(vu[k] * vu[k] + v2p1);
                vdx[k] = vu[k] * inv_l;
                vdy[k] = v * inv_l;
                vdz[k] = -inv_l;
            }
            var vbest: f64[4] = [1e9, 1e9, 1e9, 1e9];
            var h0 = -1; var h1 = -1; var h2 = -1; var h3 = -1;
            for s in 8 {
                let ox = ocx0[s]; let oy = ocy0[s]; let oz = ocz0[s]; let cs = c0[s];
                var vb: f64[4] = [0.0; 4];
                var vd: f64[4] = [0.0; 4];
                for k in 4 {
                    let b = ox * vdx[k] + oy * vdy[k] + oz * vdz[k];
                    vb[k] = b;
                    vd[k] = b * b - cs;
                }
                let ok0 = vb[0] < 0.0 && vd[0] > 0.0;
                let ok1 = vb[1] < 0.0 && vd[1] > 0.0;
                let ok2 = vb[2] < 0.0 && vd[2] > 0.0;
                let ok3 = vb[3] < 0.0 && vd[3] > 0.0;
                if ok0 || ok1 || ok2 || ok3 {
                    if ok0 {
                        let t = -vb[0] - sqrt(vd[0]);
                        if t > 1e-4 && t < vbest[0] { vbest[0] = t; h0 = s; }
                    }
                    if ok1 {
                        let t = -vb[1] - sqrt(vd[1]);
                        if t > 1e-4 && t < vbest[1] { vbest[1] = t; h1 = s; }
                    }
                    if ok2 {
                        let t = -vb[2] - sqrt(vd[2]);
                        if t > 1e-4 && t < vbest[2] { vbest[2] = t; h2 = s; }
                    }
                    if ok3 {
                        let t = -vb[3] - sqrt(vd[3]);
                        if t > 1e-4 && t < vbest[3] { vbest[3] = t; h3 = s; }
                    }
                }
            }

            if h0 < 0 && h1 < 0 && h2 < 0 && h3 < 0 {
                var vlum: f64[4] = [0.0; 4];
                for k in 4 {
                    vlum[k] = 0.1 + 0.2 * (vdy[k] + 0.5);
                }
                checksum += rt_clamp_byte(vlum[0]) + rt_clamp_byte(vlum[1])
                          + rt_clamp_byte(vlum[2]) + rt_clamp_byte(vlum[3]);
            } else if h0 >= 0 && h0 < 8 && h0 == h1 && h0 == h2 && h0 == h3 {
                let sxh = sx[h0]; let syh = sy[h0]; let szh = sz[h0];
                let hir = sinvr[h0];
                let alb = salb[h0];
                var vpxh: f64[4] = [0.0; 4]; var vpyh: f64[4] = [0.0; 4]; var vpzh: f64[4] = [0.0; 4];
                var vnx: f64[4] = [0.0; 4]; var vny: f64[4] = [0.0; 4]; var vnz: f64[4] = [0.0; 4];
                var vndl: f64[4] = [0.0; 4];
                for k in 4 {
                    vpxh[k] = vdx[k] * vbest[k];
                    vpyh[k] = camy + vdy[k] * vbest[k];
                    vpzh[k] = vdz[k] * vbest[k];
                    vnx[k] = (vpxh[k] - sxh) * hir;
                    vny[k] = (vpyh[k] - syh) * hir;
                    vnz[k] = (vpzh[k] - szh) * hir;
                    vndl[k] = vnx[k] * lx + vny[k] * ly + vnz[k] * lz;
                }
                var active = 0;
                if vndl[0] > 0.0 { active |= 1; } else { vndl[0] = 0.0; }
                if vndl[1] > 0.0 { active |= 2; } else { vndl[1] = 0.0; }
                if vndl[2] > 0.0 { active |= 4; } else { vndl[2] = 0.0; }
                if vndl[3] > 0.0 { active |= 8; } else { vndl[3] = 0.0; }
                if active != 0 {
                    var vox: f64[4] = [0.0; 4]; var voy: f64[4] = [0.0; 4]; var voz: f64[4] = [0.0; 4];
                    for k in 4 {
                        vox[k] = vpxh[k] + vnx[k] * 1e-4;
                        voy[k] = vpyh[k] + vny[k] * 1e-4;
                        voz[k] = vpzh[k] + vnz[k] * 1e-4;
                    }
                    var j = 0;
                    while j < 8 && active != 0 {
                        let sxj = sx[j]; let syj = sy[j]; let szj = sz[j]; let sr2j = sr2[j];
                        var sb: f64[4] = [0.0; 4];
                        var sd: f64[4] = [0.0; 4];
                        for k in 4 {
                            let sox = vox[k] - sxj; let soy = voy[k] - syj; let soz = voz[k] - szj;
                            let b = sox * lx + soy * ly + soz * lz;
                            let c = sox * sox + soy * soy + soz * soz - sr2j;
                            sb[k] = b;
                            sd[k] = b * b - c;
                        }
                        if (active & 1) != 0 && sb[0] < 0.0 && sd[0] > 0.0 && (-sb[0] - sqrt(sd[0])) > 1e-4 { vndl[0] = 0.0; active &= ~1; }
                        if (active & 2) != 0 && sb[1] < 0.0 && sd[1] > 0.0 && (-sb[1] - sqrt(sd[1])) > 1e-4 { vndl[1] = 0.0; active &= ~2; }
                        if (active & 4) != 0 && sb[2] < 0.0 && sd[2] > 0.0 && (-sb[2] - sqrt(sd[2])) > 1e-4 { vndl[2] = 0.0; active &= ~4; }
                        if (active & 8) != 0 && sb[3] < 0.0 && sd[3] > 0.0 && (-sb[3] - sqrt(sd[3])) > 1e-4 { vndl[3] = 0.0; active &= ~8; }
                        j += 1;
                    }
                }
                var vlum: f64[4] = [0.0; 4];
                for k in 4 {
                    vlum[k] = alb * (0.15 + 0.85 * vndl[k]);
                }
                checksum += rt_clamp_byte(vlum[0]) + rt_clamp_byte(vlum[1])
                          + rt_clamp_byte(vlum[2]) + rt_clamp_byte(vlum[3]);
            } else {
                checksum += rt_shade_one(vdx[0], vdy[0], vdz[0], vbest[0], h0, camy, sx, sy, sz, sr2, sinvr, salb, lx, ly, lz)
                          + rt_shade_one(vdx[1], vdy[1], vdz[1], vbest[1], h1, camy, sx, sy, sz, sr2, sinvr, salb, lx, ly, lz)
                          + rt_shade_one(vdx[2], vdy[2], vdz[2], vbest[2], h2, camy, sx, sy, sz, sr2, sinvr, salb, lx, ly, lz)
                          + rt_shade_one(vdx[3], vdy[3], vdz[3], vbest[3], h3, camy, sx, sy, sz, sr2, sinvr, salb, lx, ly, lz);
            }
            for k in 4 { vu[k] += 4.0 * du; }
            px += 4;
        }
    }
    return checksum;
}

fn dispatch_case(id: i64, a: const f64[:], b: const f64[:], c: f64[:]) -> u64 {
    if id == 0 { return bench_nbody_idiomatic(); }
    if id == 1 { return bench_nbody_optimized(); }
    if id == 2 { return bench_mandelbrot_idiomatic(); }
    if id == 3 { return bench_mandelbrot_optimized(); }
    if id == 4 { return bench_matmul_idiomatic(a, b, c); }
    if id == 5 { return bench_matmul_optimized(a, b, c); }
    if id == 6 { return bench_spectral_idiomatic(); }
    if id == 7 { return bench_spectral_optimized(); }
    if id == 8 { return bench_raytrace_idiomatic(); }
    return bench_raytrace_optimized();
}

fn run_case(name: const u8[:], variant: const u8[:], id: i64, a: const f64[:], b: const f64[:], c: f64[:]) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;
    let t0 = clock_ns();
    var chk = bench_black_box(dispatch_case(id, a, b, c));
    var dt = clock_ns() - t0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }
    for w in 2 {
        chk = bench_black_box(dispatch_case(id, a, b, c));
    }

    var samples: u64[>..] = [];
    for s in num_samples {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            acc = bench_black_box(dispatch_case(id, a, b, c));
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report(name, variant, chk, batch, samples);
}

fn main() {
    var a: f64[>..] = [];
    var b: f64[>..] = [];
    var c: f64[>..] = [];
    matmul_init(a, b);
    c.resize(MAT_N * MAT_N, 0.0);
    run_case("nbody", "idiomatic", 0, a, b, c);
    run_case("nbody", "optimized", 1, a, b, c);
    run_case("mandelbrot", "idiomatic", 2, a, b, c);
    run_case("mandelbrot", "optimized", 3, a, b, c);
    run_case("matmul", "idiomatic", 4, a, b, c);
    run_case("matmul", "optimized", 5, a, b, c);
    run_case("spectral_norm", "idiomatic", 6, a, b, c);
    run_case("spectral_norm", "optimized", 7, a, b, c);
    run_case("raytrace_spheres", "idiomatic", 8, a, b, c);
    run_case("raytrace_spheres", "optimized", 9, a, b, c);
}

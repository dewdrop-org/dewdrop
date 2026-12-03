import std;
import os;
import math;
import bench_common;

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
    let dt = 0.01;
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

simd fn nbody_step_opt(
    x: f64[5]&, y: f64[5]&, z: f64[5]&,
    vx: f64[5]&, vy: f64[5]&, vz: f64[5]&,
    m: const f64[5]&, steps: i64
) {
    let dt = 0.01;
    let pi: i64[10] = [0, 0, 0, 0, 1, 1, 1, 2, 2, 3];
    let pj: i64[10] = [1, 2, 3, 4, 2, 3, 4, 3, 4, 4];
    var dx: f64[10] = [0.0; 10];
    var dy: f64[10] = [0.0; 10];
    var dz: f64[10] = [0.0; 10];
    var mag: f64[10] = [0.0; 10];
    for step in steps {
        for k in 10 {
            let i = pi[k];
            let j = pj[k];
            dx[k] = x[i] - x[j];
            dy[k] = y[i] - y[j];
            dz[k] = z[i] - z[j];
        }
        for k in 10 {
            let d2 = dx[k] * dx[k] + dy[k] * dy[k] + dz[k] * dz[k];
            mag[k] = dt / (d2 * sqrt(d2));
        }
        for k in 10 {
            let i = pi[k];
            let j = pj[k];
            let mi = m[i] * mag[k];
            let mj = m[j] * mag[k];
            vx[i] -= dx[k] * mj; vy[i] -= dy[k] * mj; vz[i] -= dz[k] * mj;
            vx[j] += dx[k] * mi; vy[j] += dy[k] * mi; vz[j] += dz[k] * mi;
        }
        for i in 5 {
            x[i] += dt * vx[i]; y[i] += dt * vy[i]; z[i] += dt * vz[i];
        }
    }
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
    nbody_step_opt(x, y, z, vx, vy, vz, m, NBODY_STEPS);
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
    let x0 = -2.0; let y0 = -1.25;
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

checkfree simd fn bench_mandelbrot_optimized() -> u64 {
    var total: u64 = 0;
    let x0 = -2.0; let y0 = -1.25;
    let dx = 2.5 / MANDEL_W as f64;
    let dy = 2.5 / MANDEL_H as f64;
    for py in MANDEL_H {
        let cy = y0 + py as f64 * dy;
        let cy2 = cy * cy;
        var px = 0;
        while px < MANDEL_W {
            let cx0 = x0 + px as f64 * dx;
            var all_inside = true;
            for k in 4 {
                let cx = cx0 + k as f64 * dx;
                let xm = cx - 0.25;
                let q = xm * xm + cy2;
                let xp = cx + 1.0;
                if !(q * (q + xm) <= 0.25 * cy2 || xp * xp + cy2 <= 0.0625) {
                    all_inside = false;
                    break;
                }
            }
            if all_inside {
                total += (4 * MANDEL_MAX) as! u64;
                px += 4;
                continue;
            }
            var cx: f64[4] = [cx0, cx0 + dx, cx0 + 2.0 * dx, cx0 + 3.0 * dx];
            var zr: f64[4] = [0.0; 4];
            var zi: f64[4] = [0.0; 4];
            var cnt: i64[4] = [0; 4];
            for iter in MANDEL_MAX {
                var active = 0;
                for k in 4 {
                    let zr2 = zr[k] * zr[k];
                    let zi2 = zi[k] * zi[k];
                    if zr2 + zi2 <= 4.0 {
                        cnt[k] += 1;
                        zi[k] = 2.0 * zr[k] * zi[k] + cy;
                        zr[k] = zr2 - zi2 + cx[k];
                        active += 1;
                    }
                }
                if active == 0 { break; }
            }
            total += (cnt[0] + cnt[1] + cnt[2] + cnt[3]) as! u64;
            px += 4;
        }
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

simd fn matmul_kernel_opt(a: const f64[:], b: const f64[:], c: f64[:]) {
    if a.len < 16384 || b.len < 16384 || c.len < 16384 { return; }
    for idx in 16384 { c[idx] = 0.0; }
    let bs = 32;
    var ii = 0;
    while ii < 128 {
        var kk = 0;
        while kk < 128 {
            var jj = 0;
            while jj < 128 {
                for i in ii..(ii + bs) {
                    let ci_off = i * 128;
                    for k in kk..(kk + bs) {
                        let aik = a[ci_off + k];
                        let bk_off = k * 128;
                        for j in jj..(jj + bs) {
                            c[ci_off + j] += aik * b[bk_off + j];
                        }
                    }
                }
                jj += bs;
            }
            kk += bs;
        }
        ii += bs;
    }
}

fn bench_matmul_optimized(a: const f64[:], b: const f64[:], c: f64[:]) -> u64 {
    matmul_kernel_opt(a, b, c);
    var total = 0.0;
    for v in c { total += v; }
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
    var u: f64[400] = [1.0; 400];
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

simd fn spec_av_opt(u: const f64[400]&, out: f64[400]&) {
    for i in 400 {
        var s0 = 0.0; var s1 = 0.0; var s2 = 0.0; var s3 = 0.0;
        var idx = (i * (i + 1)) / 2 + i + 1;
        var step = i + 1;
        var j = 0;
        while j + 3 < 400 {
            let d0 = idx; idx += step; step += 1;
            let d1 = idx; idx += step; step += 1;
            let d2 = idx; idx += step; step += 1;
            let d3 = idx; idx += step; step += 1;
            s0 += u[j] / d0;
            s1 += u[j + 1] / d1;
            s2 += u[j + 2] / d2;
            s3 += u[j + 3] / d3;
            j += 4;
        }
        out[i] = (s0 + s1) + (s2 + s3);
    }
}

simd fn spec_atv_opt(u: const f64[400]&, out: f64[400]&) {
    for i in 400 {
        var s0 = 0.0; var s1 = 0.0; var s2 = 0.0; var s3 = 0.0;
        var idx = (i * (i + 1)) / 2 + 1;
        var step = i + 2;
        var j = 0;
        while j + 3 < 400 {
            let d0 = idx; idx += step; step += 1;
            let d1 = idx; idx += step; step += 1;
            let d2 = idx; idx += step; step += 1;
            let d3 = idx; idx += step; step += 1;
            s0 += u[j] / d0;
            s1 += u[j + 1] / d1;
            s2 += u[j + 2] / d2;
            s3 += u[j + 3] / d3;
            j += 4;
        }
        out[i] = (s0 + s1) + (s2 + s3);
    }
}

fn bench_spectral_optimized() -> u64 {
    var u: f64[400] = [1.0; 400];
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
    let cam = Vec3 { 0.0, 0.35, 0.0 };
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
    let camx = 0.0; let camy = 0.35; let camz = 0.0;
    for i in 8 {
        sr2[i] = sr[i] * sr[i];
        sinvr[i] = 1.0 / sr[i];
        ocx0[i] = camx - sx[i]; ocy0[i] = camy - sy[i]; ocz0[i] = camz - sz[i];
        c0[i] = ocx0[i] * ocx0[i] + ocy0[i] * ocy0[i] + ocz0[i] * ocz0[i] - sr2[i];
    }
    let lnorm = 1.0 / sqrt(0.6 * 0.6 + 0.8 * 0.8 + 0.5 * 0.5);
    let lx = 0.6 * lnorm; let ly = 0.8 * lnorm; let lz = 0.5 * lnorm;
    var checksum: u64 = 0;

    for py in 128 {
        let v = (0.5 - (py as f64 + 0.5) / 128.0) * 1.2;
        let v2p1 = v * v + 1.0;
        for px in 128 {
            let u = ((px as f64 + 0.5) / 128.0 - 0.5) * 1.2;
            let inv_len = 1.0 / sqrt(u * u + v2p1);
            let dx = u * inv_len; let dy = v * inv_len; let dz = -inv_len;
            var best_t = 1e9;
            var hit = -1;
            for i in 8 {
                let b = ocx0[i] * dx + ocy0[i] * dy + ocz0[i] * dz;
                let disc = b * b - c0[i];
                if disc > 0.0 {
                    let t = -b - sqrt(disc);
                    if t > 1e-4 && t < best_t {
                        best_t = t;
                        hit = i;
                    }
                }
            }
            var lum = 0.0;
            if hit >= 0 && hit < 8 {
                let pxh = camx + dx * best_t;
                let pyh = camy + dy * best_t;
                let pzh = camz + dz * best_t;
                let ir = sinvr[hit];
                let nx = (pxh - sx[hit]) * ir;
                let ny = (pyh - sy[hit]) * ir;
                let nz = (pzh - sz[hit]) * ir;
                var ndl = nx * lx + ny * ly + nz * lz;
                if ndl > 0.0 {
                    let ox = pxh + nx * 1e-4;
                    let oy = pyh + ny * 1e-4;
                    let oz = pzh + nz * 1e-4;
                    for i in 8 {
                        let ocx = ox - sx[i]; let ocy = oy - sy[i]; let ocz = oz - sz[i];
                        let b = ocx * lx + ocy * ly + ocz * lz;
                        if b < 0.0 {
                            let c = ocx * ocx + ocy * ocy + ocz * ocz - sr2[i];
                            let disc = b * b - c;
                            if disc > 0.0 && -b - sqrt(disc) > 1e-4 {
                                ndl = 0.0;
                                break;
                            }
                        }
                    }
                } else {
                    ndl = 0.0;
                }
                lum = salb[hit] * (0.15 + 0.85 * ndl);
            } else {
                lum = 0.1 + 0.2 * (dy + 0.5);
            }
            if lum < 0.0 { lum = 0.0; }
            if lum > 1.0 { lum = 1.0; }
            checksum += round(lum * 255.0) as! u64;
        }
    }
    return checksum;
}

fn run_case(name: const u8[:], variant: const u8[:], id: i64, a: const f64[:], b: const f64[:], c: f64[:]) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;
    let t0 = clock_ns();
    var chk: u64 = 0;
    if id == 0 { chk = bench_nbody_idiomatic(); }
    else if id == 1 { chk = bench_nbody_optimized(); }
    else if id == 2 { chk = bench_mandelbrot_idiomatic(); }
    else if id == 3 { chk = bench_mandelbrot_optimized(); }
    else if id == 4 { chk = bench_matmul_idiomatic(a, b, c); }
    else if id == 5 { chk = bench_matmul_optimized(a, b, c); }
    else if id == 6 { chk = bench_spectral_idiomatic(); }
    else if id == 7 { chk = bench_spectral_optimized(); }
    else if id == 8 { chk = bench_raytrace_idiomatic(); }
    else { chk = bench_raytrace_optimized(); }
    chk = bench_black_box(chk);
    var dt = clock_ns() - t0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }

    var samples: u64[>..] = [];
    for s in num_samples {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            if id == 0 { acc = bench_nbody_idiomatic(); }
            else if id == 1 { acc = bench_nbody_optimized(); }
            else if id == 2 { acc = bench_mandelbrot_idiomatic(); }
            else if id == 3 { acc = bench_mandelbrot_optimized(); }
            else if id == 4 { acc = bench_matmul_idiomatic(a, b, c); }
            else if id == 5 { acc = bench_matmul_optimized(a, b, c); }
            else if id == 6 { acc = bench_spectral_idiomatic(); }
            else if id == 7 { acc = bench_spectral_optimized(); }
            else if id == 8 { acc = bench_raytrace_idiomatic(); }
            else { acc = bench_raytrace_optimized(); }
            acc = bench_black_box(acc);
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

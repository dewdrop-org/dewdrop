#[path = "bench_common.rs"]
mod bench_common;
use bench_common::bench_run;

// ============================================================================
// 1. N-Body (5-body solar system, 50,000 steps)
// ============================================================================
const NBODY_PI: f64 = 3.14159265358979323846;
const NBODY_SOLAR_MASS: f64 = 4.0 * NBODY_PI * NBODY_PI;
const NBODY_DAYS_PER_YEAR: f64 = 365.24;
const NBODY_STEPS: usize = 50_000;

#[derive(Clone, Copy)]
struct Body {
    x: f64, y: f64, z: f64,
    vx: f64, vy: f64, vz: f64,
    mass: f64,
}

fn nbody_init() -> [Body; 5] {
    let mut b = [
        Body { x: 0.0, y: 0.0, z: 0.0, vx: 0.0, vy: 0.0, vz: 0.0, mass: NBODY_SOLAR_MASS },
        Body {
            x: 4.84143144246472090e+00, y: -1.16032004402742839e+00, z: -1.03622044471123109e-01,
            vx: 1.66007664274403694e-03 * NBODY_DAYS_PER_YEAR,
            vy: 7.69901118419740425e-03 * NBODY_DAYS_PER_YEAR,
            vz: -6.90460016972063023e-05 * NBODY_DAYS_PER_YEAR,
            mass: 9.54791938424326609e-04 * NBODY_SOLAR_MASS,
        },
        Body {
            x: 8.34336671824457987e+00, y: 4.12479856412430479e+00, z: -4.03523417114321381e-01,
            vx: -2.76742510726862411e-03 * NBODY_DAYS_PER_YEAR,
            vy: 4.99852801234917238e-03 * NBODY_DAYS_PER_YEAR,
            vz: 2.30417297573763929e-05 * NBODY_DAYS_PER_YEAR,
            mass: 2.85885980666130812e-04 * NBODY_SOLAR_MASS,
        },
        Body {
            x: 1.28943695621391310e+01, y: -1.51111514016986312e+01, z: -2.23307578892655734e-01,
            vx: 2.96460137564761618e-03 * NBODY_DAYS_PER_YEAR,
            vy: 2.37847173959480950e-03 * NBODY_DAYS_PER_YEAR,
            vz: -2.96589568540237556e-05 * NBODY_DAYS_PER_YEAR,
            mass: 4.36624404335156298e-05 * NBODY_SOLAR_MASS,
        },
        Body {
            x: 1.53796971148509165e+01, y: -2.59193146099879641e+01, z: 1.79258772950371181e-01,
            vx: 2.68067772490389322e-03 * NBODY_DAYS_PER_YEAR,
            vy: 1.62824170038242295e-03 * NBODY_DAYS_PER_YEAR,
            vz: -9.51592254519715870e-05 * NBODY_DAYS_PER_YEAR,
            mass: 5.15138902046611451e-05 * NBODY_SOLAR_MASS,
        },
    ];
    let (mut px, mut py, mut pz) = (0.0, 0.0, 0.0);
    for body in &b {
        px += body.vx * body.mass;
        py += body.vy * body.mass;
        pz += body.vz * body.mass;
    }
    b[0].vx = -px / NBODY_SOLAR_MASS;
    b[0].vy = -py / NBODY_SOLAR_MASS;
    b[0].vz = -pz / NBODY_SOLAR_MASS;
    b
}

fn nbody_energy(b: &[Body; 5]) -> f64 {
    let mut e = 0.0;
    for i in 0..5 {
        e += 0.5 * b[i].mass * (b[i].vx * b[i].vx + b[i].vy * b[i].vy + b[i].vz * b[i].vz);
        for j in (i + 1)..5 {
            let dx = b[i].x - b[j].x;
            let dy = b[i].y - b[j].y;
            let dz = b[i].z - b[j].z;
            let dist = (dx * dx + dy * dy + dz * dz).sqrt();
            e -= (b[i].mass * b[j].mass) / dist;
        }
    }
    e
}

fn bench_nbody_idiomatic() -> u64 {
    let mut b = nbody_init();
    let dt = std::hint::black_box(0.01f64);
    let steps = std::hint::black_box(NBODY_STEPS);
    for _ in 0..steps {
        for i in 0..5 {
            for j in (i + 1)..5 {
                let dx = b[i].x - b[j].x;
                let dy = b[i].y - b[j].y;
                let dz = b[i].z - b[j].z;
                let d2 = dx * dx + dy * dy + dz * dz;
                let dist = d2.sqrt();
                let mag = dt / (d2 * dist);
                let mi = b[i].mass * mag;
                let mj = b[j].mass * mag;
                b[i].vx -= dx * mj;
                b[i].vy -= dy * mj;
                b[i].vz -= dz * mj;
                b[j].vx += dx * mi;
                b[j].vy += dy * mi;
                b[j].vz += dz * mi;
            }
        }
        for body in &mut b {
            body.x += dt * body.vx;
            body.y += dt * body.vy;
            body.z += dt * body.vz;
        }
    }
    (nbody_energy(&b).abs() * 100_000_000.0).round() as u64
}

fn bench_nbody_optimized() -> u64 {
    #[cfg(target_arch = "x86_64")]
    use std::arch::x86_64::*;

    let mut b = nbody_init();
    let mut x = [0.0f64; 5];
    let mut y = [0.0f64; 5];
    let mut z = [0.0f64; 5];
    let mut vx = [0.0f64; 5];
    let mut vy = [0.0f64; 5];
    let mut vz = [0.0f64; 5];
    let mut m = [0.0f64; 5];
    for i in 0..5 {
        x[i] = b[i].x; y[i] = b[i].y; z[i] = b[i].z;
        vx[i] = b[i].vx; vy[i] = b[i].vy; vz[i] = b[i].vz;
        m[i] = b[i].mass;
    }
    const PI: [usize; 10] = [0, 0, 0, 0, 1, 1, 1, 2, 2, 3];
    const PJ: [usize; 10] = [1, 2, 3, 4, 2, 3, 4, 3, 4, 4];
    let dt = std::hint::black_box(0.01f64);
    let steps = std::hint::black_box(NBODY_STEPS);
    let mut dx = [1.0f64; 12];
    let mut dy = [1.0f64; 12];
    let mut dz = [1.0f64; 12];
    let mut mag = [0.0f64; 12];

    unsafe {
        let vdt = _mm256_set1_pd(dt);
        let vhalf = _mm256_set1_pd(0.5);
        let v1p5 = _mm256_set1_pd(1.5);
        for _ in 0..steps {
            for k in 0..10 {
                dx[k] = x[PI[k]] - x[PJ[k]];
                dy[k] = y[PI[k]] - y[PJ[k]];
                dz[k] = z[PI[k]] - z[PJ[k]];
            }
            for k in (0..12).step_by(4) {
                let vdx = _mm256_loadu_pd(dx.as_ptr().add(k));
                let vdy = _mm256_loadu_pd(dy.as_ptr().add(k));
                let vdz = _mm256_loadu_pd(dz.as_ptr().add(k));
                let d2 = _mm256_fmadd_pd(vdx, vdx, _mm256_fmadd_pd(vdy, vdy, _mm256_mul_pd(vdz, vdz)));
                let rsqrt_f = _mm_rsqrt_ps(_mm256_cvtpd_ps(d2));
                let mut inv = _mm256_cvtps_pd(rsqrt_f);
                let hd2 = _mm256_mul_pd(vhalf, d2);
                inv = _mm256_mul_pd(inv, _mm256_fnmadd_pd(hd2, _mm256_mul_pd(inv, inv), v1p5));
                inv = _mm256_mul_pd(inv, _mm256_fnmadd_pd(hd2, _mm256_mul_pd(inv, inv), v1p5));
                let inv3 = _mm256_mul_pd(_mm256_mul_pd(inv, inv), inv);
                _mm256_storeu_pd(mag.as_mut_ptr().add(k), _mm256_mul_pd(vdt, inv3));
            }
            for k in 0..10 {
                let i = PI[k];
                let j = PJ[k];
                let mi = m[i] * mag[k];
                let mj = m[j] * mag[k];
                vx[i] -= dx[k] * mj; vy[i] -= dy[k] * mj; vz[i] -= dz[k] * mj;
                vx[j] += dx[k] * mi; vy[j] += dy[k] * mi; vz[j] += dz[k] * mi;
            }
            for i in 0..5 {
                x[i] += dt * vx[i]; y[i] += dt * vy[i]; z[i] += dt * vz[i];
            }
        }
    }
    for i in 0..5 {
        b[i].x = x[i]; b[i].y = y[i]; b[i].z = z[i];
        b[i].vx = vx[i]; b[i].vy = vy[i]; b[i].vz = vz[i];
    }
    (nbody_energy(&b).abs() * 100_000_000.0).round() as u64
}

// ============================================================================
// 2. Mandelbrot (256x256, max_iter=256)
// ============================================================================
const MANDEL_W: usize = 256;
const MANDEL_H: usize = 256;
const MANDEL_MAX: usize = 256;

fn bench_mandelbrot_idiomatic() -> u64 {
    let mut total = 0u64;
    let x0 = -2.0;
    let y0 = -1.25;
    let dx = 2.5 / MANDEL_W as f64;
    let dy = 2.5 / MANDEL_H as f64;
    for py in 0..MANDEL_H {
        let cy = y0 + py as f64 * dy;
        for px in 0..MANDEL_W {
            let cx = x0 + px as f64 * dx;
            let (mut zr, mut zi) = (0.0, 0.0);
            let mut iter = 0;
            while iter < MANDEL_MAX {
                let zr2 = zr * zr;
                let zi2 = zi * zi;
                if zr2 + zi2 > 4.0 { break; }
                zi = 2.0 * zr * zi + cy;
                zr = zr2 - zi2 + cx;
                iter += 1;
            }
            total += iter as u64;
        }
    }
    total
}

fn bench_mandelbrot_optimized() -> u64 {
    use std::arch::x86_64::*;
    let mut total = 0u64;
    let x0 = -2.0;
    let y0 = -1.25;
    let dx = 2.5 / MANDEL_W as f64;
    let dy = 2.5 / MANDEL_H as f64;

    unsafe {
        let v4 = _mm256_set1_pd(4.0);
        let v2 = _mm256_set1_pd(2.0);
        let v1 = _mm256_set1_pd(1.0);
        let vdx_offs = _mm256_set_pd(3.0 * dx, 2.0 * dx, 1.0 * dx, 0.0);
        for py in 0..MANDEL_H {
            let cy = y0 + py as f64 * dy;
            let cy2 = cy * cy;
            let vcy = _mm256_set1_pd(cy);
            for px in (0..MANDEL_W).step_by(4) {
                let cx0 = x0 + px as f64 * dx;
                let mut all_inside = true;
                for k in 0..4 {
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
                    total += (4 * MANDEL_MAX) as u64;
                    continue;
                }
                let vcx = _mm256_add_pd(_mm256_set1_pd(cx0), vdx_offs);
                let mut zr = _mm256_setzero_pd();
                let mut zi = _mm256_setzero_pd();
                let mut vcnt = _mm256_setzero_pd();
                for _ in 0..MANDEL_MAX {
                    let zr2 = _mm256_mul_pd(zr, zr);
                    let zi2 = _mm256_mul_pd(zi, zi);
                    let mag2 = _mm256_add_pd(zr2, zi2);
                    let mask = _mm256_cmp_pd(mag2, v4, _CMP_LE_OQ);
                    if _mm256_movemask_pd(mask) == 0 { break; }
                    vcnt = _mm256_add_pd(vcnt, _mm256_and_pd(mask, v1));
                    let nzi = _mm256_fmadd_pd(_mm256_mul_pd(v2, zr), zi, vcy);
                    let nzr = _mm256_add_pd(_mm256_sub_pd(zr2, zi2), vcx);
                    zr = nzr;
                    zi = nzi;
                }
                let mut cnts = [0.0f64; 4];
                _mm256_storeu_pd(cnts.as_mut_ptr(), vcnt);
                total += cnts[0] as u64 + cnts[1] as u64 + cnts[2] as u64 + cnts[3] as u64;
            }
        }
    }
    total
}

// ============================================================================
// 3. Dense Matrix Multiplication (128x128 f64)
// ============================================================================
const MAT_N: usize = 128;

fn matmul_make() -> (Vec<f64>, Vec<f64>) {
    let mut a = vec![0.0; MAT_N * MAT_N];
    let mut b = vec![0.0; MAT_N * MAT_N];
    for i in 0..MAT_N {
        for j in 0..MAT_N {
            a[i * MAT_N + j] = ((i * 131 + j * 17) & 63) as f64 * 0.015625;
            b[i * MAT_N + j] = ((i * 29 + j * 97) & 63) as f64 * 0.015625;
        }
    }
    (a, b)
}

fn bench_matmul_idiomatic(a: &[f64], b: &[f64], c: &mut [f64]) -> u64 {
    for i in 0..MAT_N {
        for j in 0..MAT_N {
            let mut sum = 0.0;
            for k in 0..MAT_N {
                sum += a[i * MAT_N + k] * b[k * MAT_N + j];
            }
            c[i * MAT_N + j] = sum;
        }
    }
    let total: f64 = c.iter().sum();
    (total * 4096.0).round() as u64
}

fn bench_matmul_optimized(a: &[f64], b: &[f64], c: &mut [f64]) -> u64 {
    use std::arch::x86_64::*;
    c.fill(0.0);
    const BS: usize = 32;
    unsafe {
        for ii in (0..MAT_N).step_by(BS) {
            for kk in (0..MAT_N).step_by(BS) {
                for jj in (0..MAT_N).step_by(BS) {
                    for i in ii..(ii + BS) {
                        let ci = c.as_mut_ptr().add(i * MAT_N);
                        for k in kk..(kk + BS) {
                            let va = _mm256_set1_pd(*a.get_unchecked(i * MAT_N + k));
                            let bk = b.as_ptr().add(k * MAT_N);
                            for j in (jj..(jj + BS)).step_by(8) {
                                let c0 = _mm256_loadu_pd(ci.add(j));
                                let c1 = _mm256_loadu_pd(ci.add(j + 4));
                                let b0 = _mm256_loadu_pd(bk.add(j));
                                let b1 = _mm256_loadu_pd(bk.add(j + 4));
                                _mm256_storeu_pd(ci.add(j), _mm256_fmadd_pd(va, b0, c0));
                                _mm256_storeu_pd(ci.add(j + 4), _mm256_fmadd_pd(va, b1, c1));
                            }
                        }
                    }
                }
            }
        }
    }
    let total: f64 = c.iter().sum();
    (total * 4096.0).round() as u64
}

// ============================================================================
// 4. Spectral Norm (N=400, 10 power iterations)
// ============================================================================
const SPEC_N: usize = 400;

#[inline(always)]
fn eval_a(i: usize, j: usize) -> f64 {
    let ij = i + j;
    1.0 / ((ij * (ij + 1)) / 2 + i + 1) as f64
}

fn bench_spectral_idiomatic() -> u64 {
    let mut u = [1.0f64; SPEC_N];
    let mut v = [0.0f64; SPEC_N];
    let mut tmp = [0.0f64; SPEC_N];
    for _ in 0..10 {
        for i in 0..SPEC_N {
            let mut s = 0.0;
            for j in 0..SPEC_N { s += eval_a(i, j) * u[j]; }
            tmp[i] = s;
        }
        for i in 0..SPEC_N {
            let mut s = 0.0;
            for j in 0..SPEC_N { s += eval_a(j, i) * tmp[j]; }
            v[i] = s;
        }
        for i in 0..SPEC_N {
            let mut s = 0.0;
            for j in 0..SPEC_N { s += eval_a(i, j) * v[j]; }
            tmp[i] = s;
        }
        for i in 0..SPEC_N {
            let mut s = 0.0;
            for j in 0..SPEC_N { s += eval_a(j, i) * tmp[j]; }
            u[i] = s;
        }
    }
    let (mut vbv, mut vv) = (0.0, 0.0);
    for i in 0..SPEC_N {
        vbv += u[i] * v[i];
        vv += v[i] * v[i];
    }
    ((vbv / vv).sqrt() * 1_000_000_000.0).round() as u64
}

fn spec_av_opt(u: &[f64; SPEC_N], out: &mut [f64; SPEC_N]) {
    use std::arch::x86_64::*;
    unsafe {
        for i in 0..SPEC_N {
            let mut acc = _mm256_setzero_pd();
            let mut idx = (i * (i + 1)) / 2 + i + 1;
            let mut step = i + 1;
            for j in (0..SPEC_N).step_by(4) {
                let d0 = idx; idx += step; step += 1;
                let d1 = idx; idx += step; step += 1;
                let d2 = idx; idx += step; step += 1;
                let d3 = idx; idx += step; step += 1;
                let denom = _mm256_set_pd(d3 as f64, d2 as f64, d1 as f64, d0 as f64);
                let vu = _mm256_loadu_pd(u.as_ptr().add(j));
                acc = _mm256_add_pd(acc, _mm256_div_pd(vu, denom));
            }
            let mut lane = [0.0f64; 4];
            _mm256_storeu_pd(lane.as_mut_ptr(), acc);
            out[i] = (lane[0] + lane[1]) + (lane[2] + lane[3]);
        }
    }
}

fn spec_atv_opt(u: &[f64; SPEC_N], out: &mut [f64; SPEC_N]) {
    use std::arch::x86_64::*;
    unsafe {
        for i in 0..SPEC_N {
            let mut acc = _mm256_setzero_pd();
            let mut idx = (i * (i + 1)) / 2 + 1;
            let mut step = i + 2;
            for j in (0..SPEC_N).step_by(4) {
                let d0 = idx; idx += step; step += 1;
                let d1 = idx; idx += step; step += 1;
                let d2 = idx; idx += step; step += 1;
                let d3 = idx; idx += step; step += 1;
                let denom = _mm256_set_pd(d3 as f64, d2 as f64, d1 as f64, d0 as f64);
                let vu = _mm256_loadu_pd(u.as_ptr().add(j));
                acc = _mm256_add_pd(acc, _mm256_div_pd(vu, denom));
            }
            let mut lane = [0.0f64; 4];
            _mm256_storeu_pd(lane.as_mut_ptr(), acc);
            out[i] = (lane[0] + lane[1]) + (lane[2] + lane[3]);
        }
    }
}

fn bench_spectral_optimized() -> u64 {
    let mut u = [1.0f64; SPEC_N];
    let mut v = [0.0f64; SPEC_N];
    let mut tmp = [0.0f64; SPEC_N];
    for _ in 0..10 {
        spec_av_opt(&u, &mut tmp);
        spec_atv_opt(&tmp, &mut v);
        spec_av_opt(&v, &mut tmp);
        spec_atv_opt(&tmp, &mut u);
    }
    let (mut vbv, mut vv) = (0.0, 0.0);
    for i in 0..SPEC_N {
        vbv += u[i] * v[i];
        vv += v[i] * v[i];
    }
    ((vbv / vv).sqrt() * 1_000_000_000.0).round() as u64
}

// ============================================================================
// 5. Raytrace Spheres (128x128, 8 spheres, diffuse + shadow ray)
// ============================================================================
const RT_W: usize = 128;
const RT_H: usize = 128;

#[derive(Clone, Copy)]
struct Vec3 { x: f64, y: f64, z: f64 }
#[derive(Clone, Copy)]
struct Sphere { c: Vec3, r: f64, albedo: f64 }

impl Vec3 {
    #[inline(always)] fn sub(self, o: Vec3) -> Vec3 { Vec3 { x: self.x - o.x, y: self.y - o.y, z: self.z - o.z } }
    #[inline(always)] fn add(self, o: Vec3) -> Vec3 { Vec3 { x: self.x + o.x, y: self.y + o.y, z: self.z + o.z } }
    #[inline(always)] fn scale(self, s: f64) -> Vec3 { Vec3 { x: self.x * s, y: self.y * s, z: self.z * s } }
    #[inline(always)] fn dot(self, o: Vec3) -> f64 { self.x * o.x + self.y * o.y + self.z * o.z }
    #[inline(always)] fn norm(self) -> Vec3 { self.scale(1.0 / self.dot(self).sqrt()) }
}

fn rt_spheres() -> [Sphere; 8] {
    [
        Sphere { c: Vec3 { x: 0.0, y: -100.5, z: -3.0 }, r: 100.0, albedo: 0.5 },
        Sphere { c: Vec3 { x: 0.0, y: 0.0, z: -3.0 }, r: 0.5, albedo: 0.9 },
        Sphere { c: Vec3 { x: -1.1, y: 0.1, z: -2.8 }, r: 0.5, albedo: 0.8 },
        Sphere { c: Vec3 { x: 1.1, y: 0.1, z: -2.8 }, r: 0.5, albedo: 0.7 },
        Sphere { c: Vec3 { x: -0.6, y: 0.6, z: -3.8 }, r: 0.4, albedo: 0.85 },
        Sphere { c: Vec3 { x: 0.6, y: 0.6, z: -3.8 }, r: 0.4, albedo: 0.75 },
        Sphere { c: Vec3 { x: 0.0, y: 1.2, z: -4.5 }, r: 0.55, albedo: 0.95 },
        Sphere { c: Vec3 { x: 0.2, y: -0.25, z: -2.0 }, r: 0.25, albedo: 0.65 },
    ]
}

fn bench_raytrace_idiomatic() -> u64 {
    let spheres = std::hint::black_box(rt_spheres());
    let light_dir = Vec3 { x: 0.6, y: 0.8, z: 0.5 }.norm();
    let cam = std::hint::black_box(Vec3 { x: 0.0, y: 0.35, z: 0.0 });
    let mut checksum = 0u64;

    for py in 0..RT_H {
        let v = (0.5 - (py as f64 + 0.5) / RT_H as f64) * 1.2;
        for px in 0..RT_W {
            let u = ((px as f64 + 0.5) / RT_W as f64 - 0.5) * 1.2;
            let dir = Vec3 { x: u, y: v, z: -1.0 }.norm();
            let mut best_t = 1e9;
            let mut hit: Option<usize> = None;
            for (i, s) in spheres.iter().enumerate() {
                let oc = cam.sub(s.c);
                let b = oc.dot(dir);
                let c = oc.dot(oc) - s.r * s.r;
                let disc = b * b - c;
                if disc > 0.0 {
                    let t = -b - disc.sqrt();
                    if t > 1e-4 && t < best_t {
                        best_t = t;
                        hit = Some(i);
                    }
                }
            }
            let lum = if let Some(idx) = hit {
                let p = cam.add(dir.scale(best_t));
                let n = p.sub(spheres[idx].c).norm();
                let mut ndl = n.dot(light_dir).max(0.0);
                if ndl > 0.0 {
                    let orig = p.add(n.scale(1e-4));
                    for s in &spheres {
                        let oc = orig.sub(s.c);
                        let b = oc.dot(light_dir);
                        let c = oc.dot(oc) - s.r * s.r;
                        let disc = b * b - c;
                        if disc > 0.0 && -b - disc.sqrt() > 1e-4 {
                            ndl = 0.0;
                            break;
                        }
                    }
                }
                spheres[idx].albedo * (0.15 + 0.85 * ndl)
            } else {
                0.1 + 0.2 * (dir.y + 0.5)
            };
            checksum += (lum.clamp(0.0, 1.0) * 255.0).round() as u64;
        }
    }
    checksum
}

fn bench_raytrace_optimized() -> u64 {
    let spheres = std::hint::black_box(rt_spheres());
    let (mut sx, mut sy, mut sz, mut sr2, mut sinvr, mut salb) = ([0.0; 8], [0.0; 8], [0.0; 8], [0.0; 8], [0.0; 8], [0.0; 8]);
    let (camx, camy, camz) = std::hint::black_box((0.0f64, 0.35f64, 0.0f64));
    let (mut ocx0, mut ocy0, mut ocz0, mut c0) = ([0.0; 8], [0.0; 8], [0.0; 8], [0.0; 8]);
    for i in 0..8 {
        sx[i] = spheres[i].c.x; sy[i] = spheres[i].c.y; sz[i] = spheres[i].c.z;
        sr2[i] = spheres[i].r * spheres[i].r;
        sinvr[i] = 1.0 / spheres[i].r;
        salb[i] = spheres[i].albedo;
        ocx0[i] = camx - sx[i]; ocy0[i] = camy - sy[i]; ocz0[i] = camz - sz[i];
        c0[i] = ocx0[i] * ocx0[i] + ocy0[i] * ocy0[i] + ocz0[i] * ocz0[i] - sr2[i];
    }
    let lnorm = 1.0 / (0.6f64 * 0.6 + 0.8 * 0.8 + 0.5 * 0.5).sqrt();
    let (lx, ly, lz) = (0.6 * lnorm, 0.8 * lnorm, 0.5 * lnorm);
    let mut checksum = 0u64;

    for py in 0..RT_H {
        let v = (0.5 - (py as f64 + 0.5) / RT_H as f64) * 1.2;
        let v2p1 = v * v + 1.0;
        for px in 0..RT_W {
            let u = ((px as f64 + 0.5) / RT_W as f64 - 0.5) * 1.2;
            let inv_len = 1.0 / (u * u + v2p1).sqrt();
            let (dx, dy, dz) = (u * inv_len, v * inv_len, -inv_len);
            let mut best_t = 1e9;
            let mut hit: i32 = -1;
            for i in 0..8 {
                let b = ocx0[i] * dx + ocy0[i] * dy + ocz0[i] * dz;
                let disc = b * b - c0[i];
                if disc > 0.0 {
                    let t = -b - disc.sqrt();
                    if t > 1e-4 && t < best_t {
                        best_t = t;
                        hit = i as i32;
                    }
                }
            }
            let lum = if hit >= 0 {
                let h = hit as usize;
                let pxh = camx + dx * best_t;
                let pyh = camy + dy * best_t;
                let pzh = camz + dz * best_t;
                let ir = sinvr[h];
                let nx = (pxh - sx[h]) * ir;
                let ny = (pyh - sy[h]) * ir;
                let nz = (pzh - sz[h]) * ir;
                let mut ndl = nx * lx + ny * ly + nz * lz;
                if ndl > 0.0 {
                    let ox = pxh + nx * 1e-4;
                    let oy = pyh + ny * 1e-4;
                    let oz = pzh + nz * 1e-4;
                    for i in 0..8 {
                        let ocx = ox - sx[i];
                        let ocy = oy - sy[i];
                        let ocz = oz - sz[i];
                        let b = ocx * lx + ocy * ly + ocz * lz;
                        if b < 0.0 {
                            let c = ocx * ocx + ocy * ocy + ocz * ocz - sr2[i];
                            let disc = b * b - c;
                            if disc > 0.0 && -b - disc.sqrt() > 1e-4 {
                                ndl = 0.0;
                                break;
                            }
                        }
                    }
                } else {
                    ndl = 0.0;
                }
                salb[h] * (0.15 + 0.85 * ndl)
            } else {
                0.1 + 0.2 * (dy + 0.5)
            };
            checksum += (lum.clamp(0.0, 1.0) * 255.0).round() as u64;
        }
    }
    checksum
}

fn main() {
    let (a, b) = matmul_make();
    let mut c = vec![0.0; MAT_N * MAT_N];
    bench_run("nbody", "idiomatic", bench_nbody_idiomatic, 15_000_000, 15);
    bench_run("nbody", "optimized", bench_nbody_optimized, 15_000_000, 15);
    bench_run("mandelbrot", "idiomatic", bench_mandelbrot_idiomatic, 15_000_000, 15);
    bench_run("mandelbrot", "optimized", bench_mandelbrot_optimized, 15_000_000, 15);
    bench_run("matmul", "idiomatic", || bench_matmul_idiomatic(&a, &b, &mut c), 15_000_000, 15);
    bench_run("matmul", "optimized", || bench_matmul_optimized(&a, &b, &mut c), 15_000_000, 15);
    bench_run("spectral_norm", "idiomatic", bench_spectral_idiomatic, 15_000_000, 15);
    bench_run("spectral_norm", "optimized", bench_spectral_optimized, 15_000_000, 15);
    bench_run("raytrace_spheres", "idiomatic", bench_raytrace_idiomatic, 15_000_000, 15);
    bench_run("raytrace_spheres", "optimized", bench_raytrace_optimized, 15_000_000, 15);
}

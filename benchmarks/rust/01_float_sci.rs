#[path = "bench_common.rs"]
mod bench_common;
use bench_common::bench_run;
#[cfg(target_arch = "x86_64")]
use std::arch::x86_64::*;
#[cfg(target_arch = "aarch64")]
use std::arch::aarch64::*;

#[cfg(target_arch = "x86_64")]
#[inline(always)]
unsafe fn hsum256_pd(v: __m256d) -> f64 {
    let lo = _mm256_castpd256_pd128(v);
    let hi = _mm256_extractf128_pd(v, 1);
    let s = _mm_add_pd(lo, hi);
    _mm_cvtsd_f64(_mm_add_sd(s, _mm_unpackhi_pd(s, s)))
}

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
    for _ in 0..NBODY_STEPS {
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

#[cfg(target_arch = "x86_64")]
fn bench_nbody_optimized() -> u64 {
    let mut b = nbody_init();
    let dt = std::hint::black_box(0.01f64);
    unsafe {
        let vdt = _mm256_set1_pd(dt);
        let sm = b[0].mass;
        let vsm = _mm256_set1_pd(sm);
        let pm = _mm256_set_pd(b[4].mass, b[3].mass, b[2].mass, b[1].mass);
        let pm1 = _mm256_permute4x64_pd(pm, 0x39);
        let pm2 = _mm256_permute4x64_pd(pm, 0x4E);

        let (mut sx, mut sy, mut sz) = (b[0].x, b[0].y, b[0].z);
        let (mut svx, mut svy, mut svz) = (b[0].vx, b[0].vy, b[0].vz);
        let mut px = _mm256_set_pd(b[4].x, b[3].x, b[2].x, b[1].x);
        let mut py = _mm256_set_pd(b[4].y, b[3].y, b[2].y, b[1].y);
        let mut pz = _mm256_set_pd(b[4].z, b[3].z, b[2].z, b[1].z);
        let mut pvx = _mm256_set_pd(b[4].vx, b[3].vx, b[2].vx, b[1].vx);
        let mut pvy = _mm256_set_pd(b[4].vy, b[3].vy, b[2].vy, b[1].vy);
        let mut pvz = _mm256_set_pd(b[4].vz, b[3].vz, b[2].vz, b[1].vz);

        for _ in 0..NBODY_STEPS {
            // Batch 0: Sun (0) vs planets (1,2,3,4)
            let dx0 = _mm256_sub_pd(_mm256_set1_pd(sx), px);
            let dy0 = _mm256_sub_pd(_mm256_set1_pd(sy), py);
            let dz0 = _mm256_sub_pd(_mm256_set1_pd(sz), pz);
            let d2_0 = _mm256_fmadd_pd(dx0, dx0, _mm256_fmadd_pd(dy0, dy0, _mm256_mul_pd(dz0, dz0)));
            let mag0 = _mm256_div_pd(vdt, _mm256_mul_pd(d2_0, _mm256_sqrt_pd(d2_0)));
            let smag0 = _mm256_mul_pd(pm, mag0);
            let pmag0 = _mm256_mul_pd(vsm, mag0);
            svx -= hsum256_pd(_mm256_mul_pd(dx0, smag0));
            svy -= hsum256_pd(_mm256_mul_pd(dy0, smag0));
            svz -= hsum256_pd(_mm256_mul_pd(dz0, smag0));
            pvx = _mm256_fmadd_pd(dx0, pmag0, pvx);
            pvy = _mm256_fmadd_pd(dy0, pmag0, pvy);
            pvz = _mm256_fmadd_pd(dz0, pmag0, pvz);

            // Batch 1: planets (1,2,3,4) vs rot1 (2,3,4,1)
            let dx1 = _mm256_sub_pd(px, _mm256_permute4x64_pd(px, 0x39));
            let dy1 = _mm256_sub_pd(py, _mm256_permute4x64_pd(py, 0x39));
            let dz1 = _mm256_sub_pd(pz, _mm256_permute4x64_pd(pz, 0x39));
            let d2_1 = _mm256_fmadd_pd(dx1, dx1, _mm256_fmadd_pd(dy1, dy1, _mm256_mul_pd(dz1, dz1)));
            let mag1 = _mm256_div_pd(vdt, _mm256_mul_pd(d2_1, _mm256_sqrt_pd(d2_1)));
            let f1a = _mm256_mul_pd(pm1, mag1);
            let f1b = _mm256_mul_pd(pm, mag1);
            pvx = _mm256_fnmadd_pd(dx1, f1a, pvx);
            pvy = _mm256_fnmadd_pd(dy1, f1a, pvy);
            pvz = _mm256_fnmadd_pd(dz1, f1a, pvz);
            pvx = _mm256_add_pd(pvx, _mm256_permute4x64_pd(_mm256_mul_pd(dx1, f1b), 0x93));
            pvy = _mm256_add_pd(pvy, _mm256_permute4x64_pd(_mm256_mul_pd(dy1, f1b), 0x93));
            pvz = _mm256_add_pd(pvz, _mm256_permute4x64_pd(_mm256_mul_pd(dz1, f1b), 0x93));

            // Batch 2: planets (1,2,3,4) vs rot2 (3,4,1,2)
            let dx2 = _mm256_sub_pd(px, _mm256_permute4x64_pd(px, 0x4E));
            let dy2 = _mm256_sub_pd(py, _mm256_permute4x64_pd(py, 0x4E));
            let dz2 = _mm256_sub_pd(pz, _mm256_permute4x64_pd(pz, 0x4E));
            let d2_2 = _mm256_fmadd_pd(dx2, dx2, _mm256_fmadd_pd(dy2, dy2, _mm256_mul_pd(dz2, dz2)));
            let mag2 = _mm256_div_pd(vdt, _mm256_mul_pd(d2_2, _mm256_sqrt_pd(d2_2)));
            let f2 = _mm256_mul_pd(pm2, mag2);
            pvx = _mm256_fnmadd_pd(dx2, f2, pvx);
            pvy = _mm256_fnmadd_pd(dy2, f2, pvy);
            pvz = _mm256_fnmadd_pd(dz2, f2, pvz);

            // Advance positions
            sx += dt * svx; sy += dt * svy; sz += dt * svz;
            px = _mm256_fmadd_pd(vdt, pvx, px);
            py = _mm256_fmadd_pd(vdt, pvy, py);
            pz = _mm256_fmadd_pd(vdt, pvz, pz);
        }

        b[0].x = sx; b[0].y = sy; b[0].z = sz;
        b[0].vx = svx; b[0].vy = svy; b[0].vz = svz;
        let (mut tx, mut ty, mut tz) = ([0.0f64; 4], [0.0f64; 4], [0.0f64; 4]);
        let (mut tvx, mut tvy, mut tvz) = ([0.0f64; 4], [0.0f64; 4], [0.0f64; 4]);
        _mm256_storeu_pd(tx.as_mut_ptr(), px);
        _mm256_storeu_pd(ty.as_mut_ptr(), py);
        _mm256_storeu_pd(tz.as_mut_ptr(), pz);
        _mm256_storeu_pd(tvx.as_mut_ptr(), pvx);
        _mm256_storeu_pd(tvy.as_mut_ptr(), pvy);
        _mm256_storeu_pd(tvz.as_mut_ptr(), pvz);
        for i in 0..4 {
            b[i + 1].x = tx[i]; b[i + 1].y = ty[i]; b[i + 1].z = tz[i];
            b[i + 1].vx = tvx[i]; b[i + 1].vy = tvy[i]; b[i + 1].vz = tvz[i];
        }
    }
    (nbody_energy(&b).abs() * 100_000_000.0).round() as u64
}

#[cfg(target_arch = "aarch64")]
fn bench_nbody_optimized() -> u64 {
    let mut b = nbody_init();
    let dt = std::hint::black_box(0.01f64);
    unsafe {
        let vdt = vdupq_n_f64(dt);
        let sm = b[0].mass;
        let vsm = vdupq_n_f64(sm);
        let pm0 = vld1q_f64([b[1].mass, b[2].mass].as_ptr());
        let pm1 = vld1q_f64([b[3].mass, b[4].mass].as_ptr());
        let pm_rot1_0 = vextq_f64(pm0, pm1, 1); // [m2, m3]
        let pm_rot1_1 = vextq_f64(pm1, pm0, 1); // [m4, m1]

        let (mut sx, mut sy, mut sz) = (b[0].x, b[0].y, b[0].z);
        let (mut svx, mut svy, mut svz) = (b[0].vx, b[0].vy, b[0].vz);
        let mut px0 = vld1q_f64([b[1].x, b[2].x].as_ptr());
        let mut px1 = vld1q_f64([b[3].x, b[4].x].as_ptr());
        let mut py0 = vld1q_f64([b[1].y, b[2].y].as_ptr());
        let mut py1 = vld1q_f64([b[3].y, b[4].y].as_ptr());
        let mut pz0 = vld1q_f64([b[1].z, b[2].z].as_ptr());
        let mut pz1 = vld1q_f64([b[3].z, b[4].z].as_ptr());
        let mut pvx0 = vld1q_f64([b[1].vx, b[2].vx].as_ptr());
        let mut pvx1 = vld1q_f64([b[3].vx, b[4].vx].as_ptr());
        let mut pvy0 = vld1q_f64([b[1].vy, b[2].vy].as_ptr());
        let mut pvy1 = vld1q_f64([b[3].vy, b[4].vy].as_ptr());
        let mut pvz0 = vld1q_f64([b[1].vz, b[2].vz].as_ptr());
        let mut pvz1 = vld1q_f64([b[3].vz, b[4].vz].as_ptr());

        for _ in 0..NBODY_STEPS {
            // Batch 0: Sun (0) vs planets (1,2) and (3,4)
            let vsx = vdupq_n_f64(sx);
            let vsy = vdupq_n_f64(sy);
            let vsz = vdupq_n_f64(sz);
            let dx0_a = vsubq_f64(vsx, px0);
            let dy0_a = vsubq_f64(vsy, py0);
            let dz0_a = vsubq_f64(vsz, pz0);
            let dx0_b = vsubq_f64(vsx, px1);
            let dy0_b = vsubq_f64(vsy, py1);
            let dz0_b = vsubq_f64(vsz, pz1);
            let d2_0a = vfmaq_f64(vfmaq_f64(vmulq_f64(dz0_a, dz0_a), dy0_a, dy0_a), dx0_a, dx0_a);
            let d2_0b = vfmaq_f64(vfmaq_f64(vmulq_f64(dz0_b, dz0_b), dy0_b, dy0_b), dx0_b, dx0_b);
            let mag0_a = vdivq_f64(vdt, vmulq_f64(d2_0a, vsqrtq_f64(d2_0a)));
            let mag0_b = vdivq_f64(vdt, vmulq_f64(d2_0b, vsqrtq_f64(d2_0b)));
            let smag0_a = vmulq_f64(pm0, mag0_a);
            let smag0_b = vmulq_f64(pm1, mag0_b);
            let pmag0_a = vmulq_f64(vsm, mag0_a);
            let pmag0_b = vmulq_f64(vsm, mag0_b);
            svx -= vaddvq_f64(vaddq_f64(vmulq_f64(dx0_a, smag0_a), vmulq_f64(dx0_b, smag0_b)));
            svy -= vaddvq_f64(vaddq_f64(vmulq_f64(dy0_a, smag0_a), vmulq_f64(dy0_b, smag0_b)));
            svz -= vaddvq_f64(vaddq_f64(vmulq_f64(dz0_a, smag0_a), vmulq_f64(dz0_b, smag0_b)));
            pvx0 = vfmaq_f64(pvx0, dx0_a, pmag0_a);
            pvy0 = vfmaq_f64(pvy0, dy0_a, pmag0_a);
            pvz0 = vfmaq_f64(pvz0, dz0_a, pmag0_a);
            pvx1 = vfmaq_f64(pvx1, dx0_b, pmag0_b);
            pvy1 = vfmaq_f64(pvy1, dy0_b, pmag0_b);
            pvz1 = vfmaq_f64(pvz1, dz0_b, pmag0_b);

            // Batch 1: planets (1,2,3,4) vs rot1 (2,3,4,1)
            let dx1_a = vsubq_f64(px0, vextq_f64(px0, px1, 1));
            let dy1_a = vsubq_f64(py0, vextq_f64(py0, py1, 1));
            let dz1_a = vsubq_f64(pz0, vextq_f64(pz0, pz1, 1));
            let dx1_b = vsubq_f64(px1, vextq_f64(px1, px0, 1));
            let dy1_b = vsubq_f64(py1, vextq_f64(py1, py0, 1));
            let dz1_b = vsubq_f64(pz1, vextq_f64(pz1, pz0, 1));
            let d2_1a = vfmaq_f64(vfmaq_f64(vmulq_f64(dz1_a, dz1_a), dy1_a, dy1_a), dx1_a, dx1_a);
            let d2_1b = vfmaq_f64(vfmaq_f64(vmulq_f64(dz1_b, dz1_b), dy1_b, dy1_b), dx1_b, dx1_b);
            let mag1_a = vdivq_f64(vdt, vmulq_f64(d2_1a, vsqrtq_f64(d2_1a)));
            let mag1_b = vdivq_f64(vdt, vmulq_f64(d2_1b, vsqrtq_f64(d2_1b)));
            let f1a_a = vmulq_f64(pm_rot1_0, mag1_a);
            let f1a_b = vmulq_f64(pm_rot1_1, mag1_b);
            let f1b_a = vmulq_f64(pm0, mag1_a);
            let f1b_b = vmulq_f64(pm1, mag1_b);
            pvx0 = vfmsq_f64(pvx0, dx1_a, f1a_a);
            pvy0 = vfmsq_f64(pvy0, dy1_a, f1a_a);
            pvz0 = vfmsq_f64(pvz0, dz1_a, f1a_a);
            pvx1 = vfmsq_f64(pvx1, dx1_b, f1a_b);
            pvy1 = vfmsq_f64(pvy1, dy1_b, f1a_b);
            pvz1 = vfmsq_f64(pvz1, dz1_b, f1a_b);
            let rx_a = vmulq_f64(dx1_a, f1b_a);
            let rx_b = vmulq_f64(dx1_b, f1b_b);
            let ry_a = vmulq_f64(dy1_a, f1b_a);
            let ry_b = vmulq_f64(dy1_b, f1b_b);
            let rz_a = vmulq_f64(dz1_a, f1b_a);
            let rz_b = vmulq_f64(dz1_b, f1b_b);
            pvx0 = vaddq_f64(pvx0, vextq_f64(rx_b, rx_a, 1));
            pvy0 = vaddq_f64(pvy0, vextq_f64(ry_b, ry_a, 1));
            pvz0 = vaddq_f64(pvz0, vextq_f64(rz_b, rz_a, 1));
            pvx1 = vaddq_f64(pvx1, vextq_f64(rx_a, rx_b, 1));
            pvy1 = vaddq_f64(pvy1, vextq_f64(ry_a, ry_b, 1));
            pvz1 = vaddq_f64(pvz1, vextq_f64(rz_a, rz_b, 1));

            // Batch 2: pairs (1,3) and (2,4) in a single float64x2_t
            let dx2 = vsubq_f64(px0, px1);
            let dy2 = vsubq_f64(py0, py1);
            let dz2 = vsubq_f64(pz0, pz1);
            let d2_2 = vfmaq_f64(vfmaq_f64(vmulq_f64(dz2, dz2), dy2, dy2), dx2, dx2);
            let mag2 = vdivq_f64(vdt, vmulq_f64(d2_2, vsqrtq_f64(d2_2)));
            let f2_0 = vmulq_f64(pm1, mag2);
            let f2_1 = vmulq_f64(pm0, mag2);
            pvx0 = vfmsq_f64(pvx0, dx2, f2_0);
            pvy0 = vfmsq_f64(pvy0, dy2, f2_0);
            pvz0 = vfmsq_f64(pvz0, dz2, f2_0);
            pvx1 = vfmaq_f64(pvx1, dx2, f2_1);
            pvy1 = vfmaq_f64(pvy1, dy2, f2_1);
            pvz1 = vfmaq_f64(pvz1, dz2, f2_1);

            // Advance positions
            sx += dt * svx; sy += dt * svy; sz += dt * svz;
            px0 = vfmaq_f64(px0, vdt, pvx0);
            py0 = vfmaq_f64(py0, vdt, pvy0);
            pz0 = vfmaq_f64(pz0, vdt, pvz0);
            px1 = vfmaq_f64(px1, vdt, pvx1);
            py1 = vfmaq_f64(py1, vdt, pvy1);
            pz1 = vfmaq_f64(pz1, vdt, pvz1);
        }

        b[0].x = sx; b[0].y = sy; b[0].z = sz;
        b[0].vx = svx; b[0].vy = svy; b[0].vz = svz;
        let (mut tx, mut ty, mut tz) = ([0.0f64; 4], [0.0f64; 4], [0.0f64; 4]);
        let (mut tvx, mut tvy, mut tvz) = ([0.0f64; 4], [0.0f64; 4], [0.0f64; 4]);
        vst1q_f64(tx.as_mut_ptr(), px0);
        vst1q_f64(tx.as_mut_ptr().add(2), px1);
        vst1q_f64(ty.as_mut_ptr(), py0);
        vst1q_f64(ty.as_mut_ptr().add(2), py1);
        vst1q_f64(tz.as_mut_ptr(), pz0);
        vst1q_f64(tz.as_mut_ptr().add(2), pz1);
        vst1q_f64(tvx.as_mut_ptr(), pvx0);
        vst1q_f64(tvx.as_mut_ptr().add(2), pvx1);
        vst1q_f64(tvy.as_mut_ptr(), pvy0);
        vst1q_f64(tvy.as_mut_ptr().add(2), pvy1);
        vst1q_f64(tvz.as_mut_ptr(), pvz0);
        vst1q_f64(tvz.as_mut_ptr().add(2), pvz1);
        for i in 0..4 {
            b[i + 1].x = tx[i]; b[i + 1].y = ty[i]; b[i + 1].z = tz[i];
            b[i + 1].vx = tvx[i]; b[i + 1].vy = tvy[i]; b[i + 1].vz = tvz[i];
        }
    }
    (nbody_energy(&b).abs() * 100_000_000.0).round() as u64
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_nbody_optimized() -> u64 {
    bench_nbody_idiomatic()
}

// ============================================================================
// 2. Mandelbrot (256x256, max_iter=256)
// ============================================================================
const MANDEL_W: usize = 256;
const MANDEL_H: usize = 256;
const MANDEL_MAX: usize = 256;

fn bench_mandelbrot_idiomatic() -> u64 {
    let mut total = 0u64;
    let x0 = std::hint::black_box(-2.0f64);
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

#[inline(always)]
fn mandel_in_bulb(cx: f64, cy2: f64) -> bool {
    let xm = cx - 0.25;
    let q = xm * xm + cy2;
    let xp = cx + 1.0;
    (q * (q + xm) <= 0.25 * cy2) || (xp * xp + cy2 <= 0.0625)
}

#[inline(always)]
fn mandel_scalar(cx: f64, cy: f64) -> u64 {
    let (mut zr, mut zi) = (0.0, 0.0);
    for iter in 0..MANDEL_MAX {
        let zr2 = zr * zr;
        let zi2 = zi * zi;
        if zr2 + zi2 > 4.0 { return iter as u64; }
        zi = 2.0 * zr * zi + cy;
        zr = zr2 - zi2 + cx;
    }
    MANDEL_MAX as u64
}

#[cfg(target_arch = "x86_64")]
#[inline(always)]
unsafe fn mandel_vec4(cx0: f64, dx: f64, cy: f64) -> u64 {
    let vcx = _mm256_set_pd(cx0 + 3.0 * dx, cx0 + 2.0 * dx, cx0 + dx, cx0);
    let vcy = _mm256_set1_pd(cy);
    let v4 = _mm256_set1_pd(4.0);
    let mut alive = _mm256_set1_epi64x(-1);
    let mut vcounts = _mm256_setzero_si256();
    let mut vzr = _mm256_setzero_pd();
    let mut vzi = _mm256_setzero_pd();
    for _ in 0..MANDEL_MAX {
        let vzr2 = _mm256_mul_pd(vzr, vzr);
        let vzi2 = _mm256_mul_pd(vzi, vzi);
        let vmag = _mm256_add_pd(vzr2, vzi2);
        let le4 = _mm256_cmp_pd(vmag, v4, _CMP_LE_OQ);
        alive = _mm256_and_si256(alive, _mm256_castpd_si256(le4));
        if _mm256_movemask_pd(_mm256_castsi256_pd(alive)) == 0 { break; }
        vcounts = _mm256_sub_epi64(vcounts, alive);
        vzi = _mm256_fmadd_pd(_mm256_add_pd(vzr, vzr), vzi, vcy);
        vzr = _mm256_add_pd(_mm256_sub_pd(vzr2, vzi2), vcx);
    }
    let mut cnts = [0u64; 4];
    _mm256_storeu_si256(cnts.as_mut_ptr() as *mut __m256i, vcounts);
    cnts[0] + cnts[1] + cnts[2] + cnts[3]
}

#[cfg(target_arch = "aarch64")]
#[inline(always)]
unsafe fn mandel_vec2_finish(
    mut vzr: float64x2_t,
    mut vzi: float64x2_t,
    vcx: float64x2_t,
    vcy: float64x2_t,
    v4: float64x2_t,
    mut alive: uint64x2_t,
    mut vcounts: uint64x2_t,
    rem: usize,
) -> u64 {
    for _ in 0..rem {
        let vzr2 = vmulq_f64(vzr, vzr);
        let vzi2 = vmulq_f64(vzi, vzi);
        let vmag = vaddq_f64(vzr2, vzi2);
        let le4 = vcleq_f64(vmag, v4);
        alive = vandq_u64(alive, le4);
        if vmaxvq_u32(vreinterpretq_u32_u64(alive)) == 0 {
            break;
        }
        vcounts = vsubq_u64(vcounts, alive);
        vzi = vfmaq_f64(vcy, vaddq_f64(vzr, vzr), vzi);
        vzr = vaddq_f64(vsubq_f64(vzr2, vzi2), vcx);
    }
    vaddvq_u64(vcounts)
}

#[cfg(target_arch = "aarch64")]
#[inline(always)]
unsafe fn mandel_vec4(cx0: f64, dx: f64, cy: f64) -> u64 {
    let cx_lo = [cx0, cx0 + dx];
    let cx_hi = [cx0 + 2.0 * dx, cx0 + 3.0 * dx];
    let vcx0 = vld1q_f64(cx_lo.as_ptr());
    let vcx1 = vld1q_f64(cx_hi.as_ptr());
    let vcy = vdupq_n_f64(cy);
    let v4 = vdupq_n_f64(4.0);
    let mut alive0: uint64x2_t = vdupq_n_u64(!0u64);
    let mut alive1: uint64x2_t = vdupq_n_u64(!0u64);
    let mut cnt0: uint64x2_t = vdupq_n_u64(0);
    let mut cnt1: uint64x2_t = vdupq_n_u64(0);
    let mut vzr0 = vdupq_n_f64(0.0);
    let mut vzi0 = vdupq_n_f64(0.0);
    let mut vzr1 = vdupq_n_f64(0.0);
    let mut vzi1 = vdupq_n_f64(0.0);
    let mut iter = 0usize;
    while iter < MANDEL_MAX {
        let vzr0_2 = vmulq_f64(vzr0, vzr0);
        let vzi0_2 = vmulq_f64(vzi0, vzi0);
        let vzr1_2 = vmulq_f64(vzr1, vzr1);
        let vzi1_2 = vmulq_f64(vzi1, vzi1);
        let vmag0 = vaddq_f64(vzr0_2, vzi0_2);
        let vmag1 = vaddq_f64(vzr1_2, vzi1_2);
        alive0 = vandq_u64(alive0, vcleq_f64(vmag0, v4));
        alive1 = vandq_u64(alive1, vcleq_f64(vmag1, v4));
        let a0 = vmaxvq_u32(vreinterpretq_u32_u64(alive0));
        let a1 = vmaxvq_u32(vreinterpretq_u32_u64(alive1));
        if (a0 == 0) | (a1 == 0) {
            if a0 != 0 {
                cnt0 = vsubq_u64(cnt0, alive0);
                vzi0 = vfmaq_f64(vcy, vaddq_f64(vzr0, vzr0), vzi0);
                vzr0 = vaddq_f64(vsubq_f64(vzr0_2, vzi0_2), vcx0);
                return vaddvq_u64(cnt1)
                    + mandel_vec2_finish(vzr0, vzi0, vcx0, vcy, v4, alive0, cnt0, MANDEL_MAX - iter - 1);
            }
            if a1 != 0 {
                cnt1 = vsubq_u64(cnt1, alive1);
                vzi1 = vfmaq_f64(vcy, vaddq_f64(vzr1, vzr1), vzi1);
                vzr1 = vaddq_f64(vsubq_f64(vzr1_2, vzi1_2), vcx1);
                return vaddvq_u64(cnt0)
                    + mandel_vec2_finish(vzr1, vzi1, vcx1, vcy, v4, alive1, cnt1, MANDEL_MAX - iter - 1);
            }
            break;
        }
        cnt0 = vsubq_u64(cnt0, alive0);
        cnt1 = vsubq_u64(cnt1, alive1);
        vzi0 = vfmaq_f64(vcy, vaddq_f64(vzr0, vzr0), vzi0);
        vzr0 = vaddq_f64(vsubq_f64(vzr0_2, vzi0_2), vcx0);
        vzi1 = vfmaq_f64(vcy, vaddq_f64(vzr1, vzr1), vzi1);
        vzr1 = vaddq_f64(vsubq_f64(vzr1_2, vzi1_2), vcx1);
        iter += 1;
    }
    vaddvq_u64(vaddq_u64(cnt0, cnt1))
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
#[inline(always)]
unsafe fn mandel_vec4(cx0: f64, dx: f64, cy: f64) -> u64 {
    mandel_scalar(cx0, cy)
        + mandel_scalar(cx0 + dx, cy)
        + mandel_scalar(cx0 + 2.0 * dx, cy)
        + mandel_scalar(cx0 + 3.0 * dx, cy)
}

unsafe fn mandel_row_opt(cy: f64, x0: f64, dx: f64) -> u64 {
    let cy2 = cy * cy;
    let mut row_sum = 0u64;
    for px in (0..MANDEL_W).step_by(4) {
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
            row_sum += if in0 { 256 } else { mandel_scalar(cx0, cy) };
            row_sum += if in1 { 256 } else { mandel_scalar(cx0 + dx, cy) };
            row_sum += if in2 { 256 } else { mandel_scalar(cx0 + 2.0 * dx, cy) };
            row_sum += if in3 { 256 } else { mandel_scalar(cx0 + 3.0 * dx, cy) };
        }
    }
    row_sum
}

fn bench_mandelbrot_optimized() -> u64 {
    let x0 = std::hint::black_box(-2.0f64);
    let y0 = -1.25;
    let dx = 2.5 / MANDEL_W as f64;
    let dy = 2.5 / MANDEL_H as f64;
    unsafe {
        let mut total = mandel_row_opt(y0, x0, dx) + mandel_row_opt(0.0, x0, dx);
        for py in 1..128 {
            let cy = y0 + py as f64 * dy;
            total += mandel_row_opt(cy, x0, dx) << 1;
        }
        total
    }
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

#[cfg(target_arch = "x86_64")]
fn bench_matmul_optimized(a: &[f64], b: &[f64], c: &mut [f64]) -> u64 {
    assert!(a.len() >= MAT_N * MAT_N && b.len() >= MAT_N * MAT_N && c.len() >= MAT_N * MAT_N);
    unsafe {
        let ap = a.as_ptr();
        let bp = b.as_ptr();
        let cp = c.as_mut_ptr();
        for i in (0..MAT_N).step_by(4) {
            let a0p = ap.add((i + 0) * MAT_N);
            let a1p = ap.add((i + 1) * MAT_N);
            let a2p = ap.add((i + 2) * MAT_N);
            let a3p = ap.add((i + 3) * MAT_N);
            let c0p = cp.add((i + 0) * MAT_N);
            let c1p = cp.add((i + 1) * MAT_N);
            let c2p = cp.add((i + 2) * MAT_N);
            let c3p = cp.add((i + 3) * MAT_N);
            for j in (0..MAT_N).step_by(8) {
                let (mut c00, mut c01) = (_mm256_setzero_pd(), _mm256_setzero_pd());
                let (mut c10, mut c11) = (_mm256_setzero_pd(), _mm256_setzero_pd());
                let (mut c20, mut c21) = (_mm256_setzero_pd(), _mm256_setzero_pd());
                let (mut c30, mut c31) = (_mm256_setzero_pd(), _mm256_setzero_pd());
                for k in 0..MAT_N {
                    let bk = bp.add(k * MAT_N + j);
                    let b0 = _mm256_loadu_pd(bk);
                    let b1 = _mm256_loadu_pd(bk.add(4));
                    let a0 = _mm256_set1_pd(*a0p.add(k));
                    c00 = _mm256_fmadd_pd(a0, b0, c00);
                    c01 = _mm256_fmadd_pd(a0, b1, c01);
                    let a1 = _mm256_set1_pd(*a1p.add(k));
                    c10 = _mm256_fmadd_pd(a1, b0, c10);
                    c11 = _mm256_fmadd_pd(a1, b1, c11);
                    let a2 = _mm256_set1_pd(*a2p.add(k));
                    c20 = _mm256_fmadd_pd(a2, b0, c20);
                    c21 = _mm256_fmadd_pd(a2, b1, c21);
                    let a3 = _mm256_set1_pd(*a3p.add(k));
                    c30 = _mm256_fmadd_pd(a3, b0, c30);
                    c31 = _mm256_fmadd_pd(a3, b1, c31);
                }
                _mm256_storeu_pd(c0p.add(j), c00); _mm256_storeu_pd(c0p.add(j + 4), c01);
                _mm256_storeu_pd(c1p.add(j), c10); _mm256_storeu_pd(c1p.add(j + 4), c11);
                _mm256_storeu_pd(c2p.add(j), c20); _mm256_storeu_pd(c2p.add(j + 4), c21);
                _mm256_storeu_pd(c3p.add(j), c30); _mm256_storeu_pd(c3p.add(j + 4), c31);
            }
        }
        let mut vtot = _mm256_setzero_pd();
        for idx in (0..(MAT_N * MAT_N)).step_by(4) {
            vtot = _mm256_add_pd(vtot, _mm256_loadu_pd(cp.add(idx)));
        }
        (hsum256_pd(vtot) * 4096.0).round() as u64
    }
}

#[cfg(target_arch = "aarch64")]
fn bench_matmul_optimized(a: &[f64], b: &[f64], c: &mut [f64]) -> u64 {
    assert!(a.len() >= MAT_N * MAT_N && b.len() >= MAT_N * MAT_N && c.len() >= MAT_N * MAT_N);
    unsafe {
        let ap = a.as_ptr();
        let bp = b.as_ptr();
        let cp = c.as_mut_ptr();
        for i in (0..MAT_N).step_by(4) {
            let a0p = ap.add((i + 0) * MAT_N);
            let a1p = ap.add((i + 1) * MAT_N);
            let a2p = ap.add((i + 2) * MAT_N);
            let a3p = ap.add((i + 3) * MAT_N);
            let c0p = cp.add((i + 0) * MAT_N);
            let c1p = cp.add((i + 1) * MAT_N);
            let c2p = cp.add((i + 2) * MAT_N);
            let c3p = cp.add((i + 3) * MAT_N);
            for j in (0..MAT_N).step_by(8) {
                let (mut c00, mut c01, mut c02, mut c03) = (
                    vdupq_n_f64(0.0), vdupq_n_f64(0.0), vdupq_n_f64(0.0), vdupq_n_f64(0.0),
                );
                let (mut c10, mut c11, mut c12, mut c13) = (
                    vdupq_n_f64(0.0), vdupq_n_f64(0.0), vdupq_n_f64(0.0), vdupq_n_f64(0.0),
                );
                let (mut c20, mut c21, mut c22, mut c23) = (
                    vdupq_n_f64(0.0), vdupq_n_f64(0.0), vdupq_n_f64(0.0), vdupq_n_f64(0.0),
                );
                let (mut c30, mut c31, mut c32, mut c33) = (
                    vdupq_n_f64(0.0), vdupq_n_f64(0.0), vdupq_n_f64(0.0), vdupq_n_f64(0.0),
                );
                for k in 0..MAT_N {
                    let bk = bp.add(k * MAT_N + j);
                    let b0 = vld1q_f64(bk);
                    let b1 = vld1q_f64(bk.add(2));
                    let b2 = vld1q_f64(bk.add(4));
                    let b3 = vld1q_f64(bk.add(6));
                    let a0 = *a0p.add(k);
                    c00 = vfmaq_n_f64(c00, b0, a0);
                    c01 = vfmaq_n_f64(c01, b1, a0);
                    c02 = vfmaq_n_f64(c02, b2, a0);
                    c03 = vfmaq_n_f64(c03, b3, a0);
                    let a1 = *a1p.add(k);
                    c10 = vfmaq_n_f64(c10, b0, a1);
                    c11 = vfmaq_n_f64(c11, b1, a1);
                    c12 = vfmaq_n_f64(c12, b2, a1);
                    c13 = vfmaq_n_f64(c13, b3, a1);
                    let a2 = *a2p.add(k);
                    c20 = vfmaq_n_f64(c20, b0, a2);
                    c21 = vfmaq_n_f64(c21, b1, a2);
                    c22 = vfmaq_n_f64(c22, b2, a2);
                    c23 = vfmaq_n_f64(c23, b3, a2);
                    let a3 = *a3p.add(k);
                    c30 = vfmaq_n_f64(c30, b0, a3);
                    c31 = vfmaq_n_f64(c31, b1, a3);
                    c32 = vfmaq_n_f64(c32, b2, a3);
                    c33 = vfmaq_n_f64(c33, b3, a3);
                }
                vst1q_f64(c0p.add(j), c00); vst1q_f64(c0p.add(j + 2), c01);
                vst1q_f64(c0p.add(j + 4), c02); vst1q_f64(c0p.add(j + 6), c03);
                vst1q_f64(c1p.add(j), c10); vst1q_f64(c1p.add(j + 2), c11);
                vst1q_f64(c1p.add(j + 4), c12); vst1q_f64(c1p.add(j + 6), c13);
                vst1q_f64(c2p.add(j), c20); vst1q_f64(c2p.add(j + 2), c21);
                vst1q_f64(c2p.add(j + 4), c22); vst1q_f64(c2p.add(j + 6), c23);
                vst1q_f64(c3p.add(j), c30); vst1q_f64(c3p.add(j + 2), c31);
                vst1q_f64(c3p.add(j + 4), c32); vst1q_f64(c3p.add(j + 6), c33);
            }
        }
        let mut vtot0 = vdupq_n_f64(0.0);
        let mut vtot1 = vdupq_n_f64(0.0);
        for idx in (0..(MAT_N * MAT_N)).step_by(4) {
            vtot0 = vaddq_f64(vtot0, vld1q_f64(cp.add(idx)));
            vtot1 = vaddq_f64(vtot1, vld1q_f64(cp.add(idx + 2)));
        }
        (vaddvq_f64(vaddq_f64(vtot0, vtot1)) * 4096.0).round() as u64
    }
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_matmul_optimized(a: &[f64], b: &[f64], c: &mut [f64]) -> u64 {
    bench_matmul_idiomatic(a, b, c)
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
    let init_v = std::hint::black_box(1.0f64);
    let mut u = [init_v; SPEC_N];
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

#[cfg(target_arch = "x86_64")]
fn spec_av_opt(u: &[f64; SPEC_N], out: &mut [f64; SPEC_N]) {
    unsafe {
        let v16 = _mm256_set1_pd(16.0);
        let v32 = _mm256_set1_pd(32.0);
        let v64 = _mm256_set1_pd(64.0);
        for i in 0..SPEC_N {
            let base = (i * (i + 1)) / 2 + i + 1;
            let s = i + 1;
            let mut vidx0 = _mm256_set_pd(
                (base + 3 * s + 3) as f64,
                (base + 2 * s + 1) as f64,
                (base + s) as f64,
                base as f64,
            );
            let mut vinc0 = _mm256_set_pd(
                (4 * s + 18) as f64,
                (4 * s + 14) as f64,
                (4 * s + 10) as f64,
                (4 * s + 6) as f64,
            );
            let mut vidx1 = _mm256_add_pd(vidx0, vinc0);
            let mut vinc1 = _mm256_add_pd(vinc0, v16);
            vinc0 = _mm256_add_pd(vinc0, vinc1);
            vinc1 = _mm256_add_pd(vinc0, v32);
            let mut acc0 = _mm256_setzero_pd();
            let mut acc1 = _mm256_setzero_pd();
            for j in (0..SPEC_N).step_by(8) {
                acc0 = _mm256_add_pd(acc0, _mm256_div_pd(_mm256_loadu_pd(u.as_ptr().add(j)), vidx0));
                acc1 = _mm256_add_pd(acc1, _mm256_div_pd(_mm256_loadu_pd(u.as_ptr().add(j + 4)), vidx1));
                vidx0 = _mm256_add_pd(vidx0, vinc0);
                vidx1 = _mm256_add_pd(vidx1, vinc1);
                vinc0 = _mm256_add_pd(vinc0, v64);
                vinc1 = _mm256_add_pd(vinc1, v64);
            }
            out[i] = hsum256_pd(_mm256_add_pd(acc0, acc1));
        }
    }
}

#[cfg(target_arch = "x86_64")]
fn spec_atv_opt(u: &[f64; SPEC_N], out: &mut [f64; SPEC_N]) {
    unsafe {
        let v16 = _mm256_set1_pd(16.0);
        let v32 = _mm256_set1_pd(32.0);
        let v64 = _mm256_set1_pd(64.0);
        for i in 0..SPEC_N {
            let base = (i * (i + 1)) / 2 + 1;
            let s = i + 2;
            let mut vidx0 = _mm256_set_pd(
                (base + 3 * s + 3) as f64,
                (base + 2 * s + 1) as f64,
                (base + s) as f64,
                base as f64,
            );
            let mut vinc0 = _mm256_set_pd(
                (4 * s + 18) as f64,
                (4 * s + 14) as f64,
                (4 * s + 10) as f64,
                (4 * s + 6) as f64,
            );
            let mut vidx1 = _mm256_add_pd(vidx0, vinc0);
            let mut vinc1 = _mm256_add_pd(vinc0, v16);
            vinc0 = _mm256_add_pd(vinc0, vinc1);
            vinc1 = _mm256_add_pd(vinc0, v32);
            let mut acc0 = _mm256_setzero_pd();
            let mut acc1 = _mm256_setzero_pd();
            for j in (0..SPEC_N).step_by(8) {
                acc0 = _mm256_add_pd(acc0, _mm256_div_pd(_mm256_loadu_pd(u.as_ptr().add(j)), vidx0));
                acc1 = _mm256_add_pd(acc1, _mm256_div_pd(_mm256_loadu_pd(u.as_ptr().add(j + 4)), vidx1));
                vidx0 = _mm256_add_pd(vidx0, vinc0);
                vidx1 = _mm256_add_pd(vidx1, vinc1);
                vinc0 = _mm256_add_pd(vinc0, v64);
                vinc1 = _mm256_add_pd(vinc1, v64);
            }
            out[i] = hsum256_pd(_mm256_add_pd(acc0, acc1));
        }
    }
}

#[cfg(target_arch = "aarch64")]
fn spec_av_opt(u: &[f64; SPEC_N], out: &mut [f64; SPEC_N]) {
    unsafe {
        let v64 = vdupq_n_f64(64.0);
        for i in 0..SPEC_N {
            let base = (i * (i + 1)) / 2 + i + 1;
            let s = i + 1;
            let mut vidx0 = vld1q_f64([base as f64, (base + s) as f64].as_ptr());
            let mut vidx1 = vld1q_f64([(base + 2 * s + 1) as f64, (base + 3 * s + 3) as f64].as_ptr());
            let mut vidx2 = vld1q_f64([(base + 4 * s + 6) as f64, (base + 5 * s + 10) as f64].as_ptr());
            let mut vidx3 = vld1q_f64([(base + 6 * s + 15) as f64, (base + 7 * s + 21) as f64].as_ptr());
            let mut vinc0 = vld1q_f64([(8 * s + 28) as f64, (8 * s + 36) as f64].as_ptr());
            let mut vinc1 = vld1q_f64([(8 * s + 44) as f64, (8 * s + 52) as f64].as_ptr());
            let mut vinc2 = vld1q_f64([(8 * s + 60) as f64, (8 * s + 68) as f64].as_ptr());
            let mut vinc3 = vld1q_f64([(8 * s + 76) as f64, (8 * s + 84) as f64].as_ptr());
            let mut acc0 = vdupq_n_f64(0.0);
            let mut acc1 = vdupq_n_f64(0.0);
            let mut acc2 = vdupq_n_f64(0.0);
            let mut acc3 = vdupq_n_f64(0.0);
            for j in (0..SPEC_N).step_by(8) {
                let up = u.as_ptr().add(j);
                acc0 = vaddq_f64(acc0, vdivq_f64(vld1q_f64(up), vidx0));
                acc1 = vaddq_f64(acc1, vdivq_f64(vld1q_f64(up.add(2)), vidx1));
                acc2 = vaddq_f64(acc2, vdivq_f64(vld1q_f64(up.add(4)), vidx2));
                acc3 = vaddq_f64(acc3, vdivq_f64(vld1q_f64(up.add(6)), vidx3));
                vidx0 = vaddq_f64(vidx0, vinc0);
                vidx1 = vaddq_f64(vidx1, vinc1);
                vidx2 = vaddq_f64(vidx2, vinc2);
                vidx3 = vaddq_f64(vidx3, vinc3);
                vinc0 = vaddq_f64(vinc0, v64);
                vinc1 = vaddq_f64(vinc1, v64);
                vinc2 = vaddq_f64(vinc2, v64);
                vinc3 = vaddq_f64(vinc3, v64);
            }
            out[i] = vaddvq_f64(vaddq_f64(vaddq_f64(acc0, acc1), vaddq_f64(acc2, acc3)));
        }
    }
}

#[cfg(target_arch = "aarch64")]
fn spec_atv_opt(u: &[f64; SPEC_N], out: &mut [f64; SPEC_N]) {
    unsafe {
        let v64 = vdupq_n_f64(64.0);
        for i in 0..SPEC_N {
            let base = (i * (i + 1)) / 2 + 1;
            let s = i + 2;
            let mut vidx0 = vld1q_f64([base as f64, (base + s) as f64].as_ptr());
            let mut vidx1 = vld1q_f64([(base + 2 * s + 1) as f64, (base + 3 * s + 3) as f64].as_ptr());
            let mut vidx2 = vld1q_f64([(base + 4 * s + 6) as f64, (base + 5 * s + 10) as f64].as_ptr());
            let mut vidx3 = vld1q_f64([(base + 6 * s + 15) as f64, (base + 7 * s + 21) as f64].as_ptr());
            let mut vinc0 = vld1q_f64([(8 * s + 28) as f64, (8 * s + 36) as f64].as_ptr());
            let mut vinc1 = vld1q_f64([(8 * s + 44) as f64, (8 * s + 52) as f64].as_ptr());
            let mut vinc2 = vld1q_f64([(8 * s + 60) as f64, (8 * s + 68) as f64].as_ptr());
            let mut vinc3 = vld1q_f64([(8 * s + 76) as f64, (8 * s + 84) as f64].as_ptr());
            let mut acc0 = vdupq_n_f64(0.0);
            let mut acc1 = vdupq_n_f64(0.0);
            let mut acc2 = vdupq_n_f64(0.0);
            let mut acc3 = vdupq_n_f64(0.0);
            for j in (0..SPEC_N).step_by(8) {
                let up = u.as_ptr().add(j);
                acc0 = vaddq_f64(acc0, vdivq_f64(vld1q_f64(up), vidx0));
                acc1 = vaddq_f64(acc1, vdivq_f64(vld1q_f64(up.add(2)), vidx1));
                acc2 = vaddq_f64(acc2, vdivq_f64(vld1q_f64(up.add(4)), vidx2));
                acc3 = vaddq_f64(acc3, vdivq_f64(vld1q_f64(up.add(6)), vidx3));
                vidx0 = vaddq_f64(vidx0, vinc0);
                vidx1 = vaddq_f64(vidx1, vinc1);
                vidx2 = vaddq_f64(vidx2, vinc2);
                vidx3 = vaddq_f64(vidx3, vinc3);
                vinc0 = vaddq_f64(vinc0, v64);
                vinc1 = vaddq_f64(vinc1, v64);
                vinc2 = vaddq_f64(vinc2, v64);
                vinc3 = vaddq_f64(vinc3, v64);
            }
            out[i] = vaddvq_f64(vaddq_f64(vaddq_f64(acc0, acc1), vaddq_f64(acc2, acc3)));
        }
    }
}

#[cfg(any(target_arch = "x86_64", target_arch = "aarch64"))]
fn bench_spectral_optimized() -> u64 {
    let init_v = std::hint::black_box(1.0f64);
    let mut u = [init_v; SPEC_N];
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

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_spectral_optimized() -> u64 {
    bench_spectral_idiomatic()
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
    let spheres = rt_spheres();
    let light_dir = Vec3 { x: 0.6, y: 0.8, z: 0.5 }.norm();
    let cam = Vec3 { x: 0.0, y: std::hint::black_box(0.35f64), z: 0.0 };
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

#[cfg(any(target_arch = "x86_64", target_arch = "aarch64"))]
#[inline(always)]
fn rt_shade_one(
    dx: f64, dy: f64, dz: f64, best_t: f64, hit: i32, camy: f64,
    sx: &[f64; 8], sy: &[f64; 8], sz: &[f64; 8],
    sr2: &[f64; 8], sinvr: &[f64; 8], salb: &[f64; 8],
    lx: f64, ly: f64, lz: f64,
) -> u64 {
    if hit < 0 {
        return ((0.1 + 0.2 * (dy + 0.5)).clamp(0.0, 1.0) * 255.0).round() as u64;
    }
    let h = hit as usize;
    let pxh = dx * best_t;
    let pyh = camy + dy * best_t;
    let pzh = dz * best_t;
    let ir = sinvr[h];
    let nx = (pxh - sx[h]) * ir;
    let ny = (pyh - sy[h]) * ir;
    let nz = (pzh - sz[h]) * ir;
    let mut ndl = nx * lx + ny * ly + nz * lz;
    if ndl > 0.0 {
        let ox = pxh + nx * 1e-4;
        let oy = pyh + ny * 1e-4;
        let oz = pzh + nz * 1e-4;
        for j in 0..8 {
            let ocx = ox - sx[j];
            let ocy = oy - sy[j];
            let ocz = oz - sz[j];
            let b = ocx * lx + ocy * ly + ocz * lz;
            if b < 0.0 {
                let c = ocx * ocx + ocy * ocy + ocz * ocz - sr2[j];
                let disc = b * b - c;
                if disc > 0.0 && (-b - disc.sqrt()) > 1e-4 {
                    ndl = 0.0;
                    break;
                }
            }
        }
    } else {
        ndl = 0.0;
    }
    ((salb[h] * (0.15 + 0.85 * ndl)).clamp(0.0, 1.0) * 255.0).round() as u64
}

#[cfg(target_arch = "x86_64")]
fn bench_raytrace_optimized() -> u64 {
    let spheres = rt_spheres();
    let (mut sx, mut sy, mut sz, mut sr2, mut sinvr, mut salb) =
        ([0.0; 8], [0.0; 8], [0.0; 8], [0.0; 8], [0.0; 8], [0.0; 8]);
    let (mut ocx0, mut ocy0, mut ocz0, mut c0) = ([0.0; 8], [0.0; 8], [0.0; 8], [0.0; 8]);
    let camy = std::hint::black_box(0.35f64);
    for i in 0..8 {
        sx[i] = spheres[i].c.x; sy[i] = spheres[i].c.y; sz[i] = spheres[i].c.z;
        sr2[i] = spheres[i].r * spheres[i].r;
        sinvr[i] = 1.0 / spheres[i].r;
        salb[i] = spheres[i].albedo;
        ocx0[i] = -sx[i]; ocy0[i] = camy - sy[i]; ocz0[i] = -sz[i];
        c0[i] = ocx0[i] * ocx0[i] + ocy0[i] * ocy0[i] + ocz0[i] * ocz0[i] - sr2[i];
    }
    let lnorm = 1.0 / (0.6f64 * 0.6 + 0.8 * 0.8 + 0.5 * 0.5).sqrt();
    let (lx, ly, lz) = (0.6 * lnorm, 0.8 * lnorm, 0.5 * lnorm);
    let mut checksum = 0u64;

    unsafe {
        let vlx = _mm256_set1_pd(lx);
        let vly = _mm256_set1_pd(ly);
        let vlz = _mm256_set1_pd(lz);
        let vzero = _mm256_setzero_pd();
        let vone = _mm256_set1_pd(1.0);
        let veps = _mm256_set1_pd(1e-4);
        let vinf = _mm256_set1_pd(1e9);
        let vcamy = _mm256_set1_pd(camy);
        let du = 1.2 / 128.0;
        let u_start = (0.5 / 128.0 - 0.5) * 1.2;
        let vu_init = _mm256_set_pd(u_start + 3.0 * du, u_start + 2.0 * du, u_start + du, u_start);
        let v4du = _mm256_set1_pd(4.0 * du);

        for py in 0..RT_H {
            let v = (0.5 - (py as f64 + 0.5) / RT_H as f64) * 1.2;
            let vv = _mm256_set1_pd(v);
            let vv2p1 = _mm256_set1_pd(v * v + 1.0);
            let mut vu = vu_init;
            for _ in (0..RT_W).step_by(4) {
                let vinv_l = _mm256_div_pd(vone, _mm256_sqrt_pd(_mm256_fmadd_pd(vu, vu, vv2p1)));
                let vdx = _mm256_mul_pd(vu, vinv_l);
                let vdy = _mm256_mul_pd(vv, vinv_l);
                let vdz = _mm256_sub_pd(vzero, vinv_l);

                let mut vbest = vinf;
                let (mut h0, mut h1, mut h2, mut h3) = (-1i32, -1i32, -1i32, -1i32);
                for s in 0..8 {
                    let vb = _mm256_fmadd_pd(_mm256_set1_pd(ocx0[s]), vdx,
                             _mm256_fmadd_pd(_mm256_set1_pd(ocy0[s]), vdy,
                                             _mm256_mul_pd(_mm256_set1_pd(ocz0[s]), vdz)));
                    let vd = _mm256_fmsub_pd(vb, vb, _mm256_set1_pd(c0[s]));
                    let valid_v = _mm256_and_pd(_mm256_cmp_pd(vb, vzero, _CMP_LT_OQ),
                                                _mm256_cmp_pd(vzero, vd, _CMP_LT_OQ));
                    if _mm256_movemask_pd(valid_v) != 0 {
                        let vt = _mm256_sub_pd(_mm256_sub_pd(vzero, vb), _mm256_sqrt_pd(vd));
                        let better_v = _mm256_and_pd(valid_v,
                                       _mm256_and_pd(_mm256_cmp_pd(veps, vt, _CMP_LT_OQ),
                                                     _mm256_cmp_pd(vt, vbest, _CMP_LT_OQ)));
                        let bm = _mm256_movemask_pd(better_v);
                        if bm != 0 {
                            vbest = _mm256_blendv_pd(vbest, vt, better_v);
                            if (bm & 1) != 0 { h0 = s as i32; }
                            if (bm & 2) != 0 { h1 = s as i32; }
                            if (bm & 4) != 0 { h2 = s as i32; }
                            if (bm & 8) != 0 { h3 = s as i32; }
                        }
                    }
                }

                if h0 < 0 && h1 < 0 && h2 < 0 && h3 < 0 {
                    let vlum = _mm256_fmadd_pd(_mm256_set1_pd(0.2), _mm256_add_pd(vdy, _mm256_set1_pd(0.5)), _mm256_set1_pd(0.1));
                    let vlum = _mm256_min_pd(vone, _mm256_max_pd(vzero, vlum));
                    let v255 = _mm256_mul_pd(vlum, _mm256_set1_pd(255.0));
                    let mut vals = [0.0f64; 4];
                    _mm256_storeu_pd(vals.as_mut_ptr(), v255);
                    checksum += vals[0].round() as u64 + vals[1].round() as u64
                              + vals[2].round() as u64 + vals[3].round() as u64;
                } else if h0 >= 0 && h0 == h1 && h0 == h2 && h0 == h3 {
                    let hu = h0 as usize;
                    let vpxh = _mm256_mul_pd(vdx, vbest);
                    let vpyh = _mm256_fmadd_pd(vdy, vbest, vcamy);
                    let vpzh = _mm256_mul_pd(vdz, vbest);
                    let vhir = _mm256_set1_pd(sinvr[hu]);
                    let vnx = _mm256_mul_pd(_mm256_sub_pd(vpxh, _mm256_set1_pd(sx[hu])), vhir);
                    let vny = _mm256_mul_pd(_mm256_sub_pd(vpyh, _mm256_set1_pd(sy[hu])), vhir);
                    let vnz = _mm256_mul_pd(_mm256_sub_pd(vpzh, _mm256_set1_pd(sz[hu])), vhir);
                    let raw_ndl = _mm256_fmadd_pd(vnx, vlx, _mm256_fmadd_pd(vny, vly, _mm256_mul_pd(vnz, vlz)));
                    let pos_v = _mm256_cmp_pd(vzero, raw_ndl, _CMP_LT_OQ);
                    let mut vndl = _mm256_and_pd(pos_v, raw_ndl);
                    let mut active = _mm256_movemask_pd(pos_v);
                    if active != 0 {
                        let vox = _mm256_fmadd_pd(vnx, veps, vpxh);
                        let voy = _mm256_fmadd_pd(vny, veps, vpyh);
                        let voz = _mm256_fmadd_pd(vnz, veps, vpzh);
                        let mut j = 0usize;
                        while j < 8 && active != 0 {
                            let sox = _mm256_sub_pd(vox, _mm256_set1_pd(sx[j]));
                            let soy = _mm256_sub_pd(voy, _mm256_set1_pd(sy[j]));
                            let soz = _mm256_sub_pd(voz, _mm256_set1_pd(sz[j]));
                            let sb = _mm256_fmadd_pd(sox, vlx, _mm256_fmadd_pd(soy, vly, _mm256_mul_pd(soz, vlz)));
                            let sc = _mm256_sub_pd(_mm256_fmadd_pd(sox, sox, _mm256_fmadd_pd(soy, soy, _mm256_mul_pd(soz, soz))),
                                                   _mm256_set1_pd(sr2[j]));
                            let sd = _mm256_fmsub_pd(sb, sb, sc);
                            let sm_v = _mm256_and_pd(_mm256_cmp_pd(sb, vzero, _CMP_LT_OQ),
                                                     _mm256_cmp_pd(vzero, sd, _CMP_LT_OQ));
                            if (_mm256_movemask_pd(sm_v) & active) != 0 {
                                let st = _mm256_sub_pd(_mm256_sub_pd(vzero, sb), _mm256_sqrt_pd(sd));
                                let hit_v = _mm256_and_pd(sm_v, _mm256_cmp_pd(veps, st, _CMP_LT_OQ));
                                let hm = _mm256_movemask_pd(hit_v);
                                if (hm & active) != 0 {
                                    vndl = _mm256_andnot_pd(hit_v, vndl);
                                    active &= !hm;
                                }
                            }
                            j += 1;
                        }
                    }
                    let vlum = _mm256_mul_pd(_mm256_set1_pd(salb[hu]),
                                             _mm256_fmadd_pd(_mm256_set1_pd(0.85), vndl, _mm256_set1_pd(0.15)));
                    let vlum = _mm256_min_pd(vone, _mm256_max_pd(vzero, vlum));
                    let v255 = _mm256_mul_pd(vlum, _mm256_set1_pd(255.0));
                    let mut vals = [0.0f64; 4];
                    _mm256_storeu_pd(vals.as_mut_ptr(), v255);
                    checksum += vals[0].round() as u64 + vals[1].round() as u64
                              + vals[2].round() as u64 + vals[3].round() as u64;
                } else {
                    let (mut adx, mut ady, mut adz, mut abest) = ([0.0f64; 4], [0.0f64; 4], [0.0f64; 4], [0.0f64; 4]);
                    _mm256_storeu_pd(adx.as_mut_ptr(), vdx);
                    _mm256_storeu_pd(ady.as_mut_ptr(), vdy);
                    _mm256_storeu_pd(adz.as_mut_ptr(), vdz);
                    _mm256_storeu_pd(abest.as_mut_ptr(), vbest);
                    checksum += rt_shade_one(adx[0], ady[0], adz[0], abest[0], h0, camy, &sx, &sy, &sz, &sr2, &sinvr, &salb, lx, ly, lz)
                              + rt_shade_one(adx[1], ady[1], adz[1], abest[1], h1, camy, &sx, &sy, &sz, &sr2, &sinvr, &salb, lx, ly, lz)
                              + rt_shade_one(adx[2], ady[2], adz[2], abest[2], h2, camy, &sx, &sy, &sz, &sr2, &sinvr, &salb, lx, ly, lz)
                              + rt_shade_one(adx[3], ady[3], adz[3], abest[3], h3, camy, &sx, &sy, &sz, &sr2, &sinvr, &salb, lx, ly, lz);
                }
                vu = _mm256_add_pd(vu, v4du);
            }
        }
    }
    checksum
}

#[cfg(target_arch = "aarch64")]
fn bench_raytrace_optimized() -> u64 {
    let spheres = rt_spheres();
    let (mut sx, mut sy, mut sz, mut sr2, mut sinvr, mut salb) =
        ([0.0; 8], [0.0; 8], [0.0; 8], [0.0; 8], [0.0; 8], [0.0; 8]);
    let (mut ocx0, mut ocy0, mut ocz0, mut c0) = ([0.0; 8], [0.0; 8], [0.0; 8], [0.0; 8]);
    let camy = std::hint::black_box(0.35f64);
    for i in 0..8 {
        sx[i] = spheres[i].c.x; sy[i] = spheres[i].c.y; sz[i] = spheres[i].c.z;
        sr2[i] = spheres[i].r * spheres[i].r;
        sinvr[i] = 1.0 / spheres[i].r;
        salb[i] = spheres[i].albedo;
        ocx0[i] = -sx[i]; ocy0[i] = camy - sy[i]; ocz0[i] = -sz[i];
        c0[i] = ocx0[i] * ocx0[i] + ocy0[i] * ocy0[i] + ocz0[i] * ocz0[i] - sr2[i];
    }
    let lnorm = 1.0 / (0.6f64 * 0.6 + 0.8 * 0.8 + 0.5 * 0.5).sqrt();
    let (lx, ly, lz) = (0.6 * lnorm, 0.8 * lnorm, 0.5 * lnorm);
    let mut checksum = 0u64;

    unsafe {
        let vlx = vdupq_n_f64(lx);
        let vly = vdupq_n_f64(ly);
        let vlz = vdupq_n_f64(lz);
        let vzero = vdupq_n_f64(0.0);
        let vone = vdupq_n_f64(1.0);
        let veps = vdupq_n_f64(1e-4);
        let vinf = vdupq_n_f64(1e9);
        let vcamy = vdupq_n_f64(camy);
        let v255 = vdupq_n_f64(255.0);
        let v01 = vdupq_n_f64(0.1);
        let v02 = vdupq_n_f64(0.2);
        let v05 = vdupq_n_f64(0.5);
        let v015 = vdupq_n_f64(0.15);
        let v085 = vdupq_n_f64(0.85);
        let du = 1.2 / 128.0;
        let u_start = (0.5 / 128.0 - 0.5) * 1.2;
        let vu_init = vld1q_f64([u_start, u_start + du].as_ptr());
        let v2du = vdupq_n_f64(2.0 * du);

        for py in 0..RT_H {
            let v = (0.5 - (py as f64 + 0.5) / RT_H as f64) * 1.2;
            let vv = vdupq_n_f64(v);
            let vv2p1 = vdupq_n_f64(v * v + 1.0);
            let mut vu = vu_init;
            for _ in (0..RT_W).step_by(2) {
                let vinv_l = vdivq_f64(vone, vsqrtq_f64(vfmaq_f64(vv2p1, vu, vu)));
                let vdx = vmulq_f64(vu, vinv_l);
                let vdy = vmulq_f64(vv, vinv_l);
                let vdz = vnegq_f64(vinv_l);

                let mut vbest = vinf;
                let mut vhit: int64x2_t = vdupq_n_s64(-1);
                for s in 0..8 {
                    let vb = vfmaq_f64(
                        vfmaq_f64(vmulq_f64(vdupq_n_f64(ocz0[s]), vdz), vdupq_n_f64(ocy0[s]), vdy),
                        vdupq_n_f64(ocx0[s]),
                        vdx,
                    );
                    let vd = vfmaq_f64(vdupq_n_f64(-c0[s]), vb, vb);
                    let valid_v = vandq_u64(vcltq_f64(vb, vzero), vcltq_f64(vzero, vd));
                    if vmaxvq_u32(vreinterpretq_u32_u64(valid_v)) != 0 {
                        let vt = vsubq_f64(vnegq_f64(vb), vsqrtq_f64(vd));
                        let better_v = vandq_u64(
                            valid_v,
                            vandq_u64(vcltq_f64(veps, vt), vcltq_f64(vt, vbest)),
                        );
                        vbest = vbslq_f64(better_v, vt, vbest);
                        vhit = vbslq_s64(better_v, vdupq_n_s64(s as i64), vhit);
                    }
                }

                let h0 = vgetq_lane_s64(vhit, 0) as i32;
                let h1 = vgetq_lane_s64(vhit, 1) as i32;
                if h0 < 0 && h1 < 0 {
                    let vlum = vfmaq_f64(v01, v02, vaddq_f64(vdy, v05));
                    let vlum = vminq_f64(vone, vmaxq_f64(vzero, vlum));
                    let vr = vrndaq_f64(vmulq_f64(vlum, v255));
                    checksum += vaddvq_u64(vcvtq_u64_f64(vr));
                } else if h0 >= 0 && h0 == h1 {
                    let hu = h0 as usize;
                    let vpxh = vmulq_f64(vdx, vbest);
                    let vpyh = vfmaq_f64(vcamy, vdy, vbest);
                    let vpzh = vmulq_f64(vdz, vbest);
                    let vhir = vdupq_n_f64(sinvr[hu]);
                    let vnx = vmulq_f64(vsubq_f64(vpxh, vdupq_n_f64(sx[hu])), vhir);
                    let vny = vmulq_f64(vsubq_f64(vpyh, vdupq_n_f64(sy[hu])), vhir);
                    let vnz = vmulq_f64(vsubq_f64(vpzh, vdupq_n_f64(sz[hu])), vhir);
                    let raw_ndl = vfmaq_f64(
                        vfmaq_f64(vmulq_f64(vnz, vlz), vny, vly),
                        vnx,
                        vlx,
                    );
                    let pos_v = vcltq_f64(vzero, raw_ndl);
                    let mut vndl = vbslq_f64(pos_v, raw_ndl, vzero);
                    let mut active_v = pos_v;
                    if vmaxvq_u32(vreinterpretq_u32_u64(active_v)) != 0 {
                        let vox = vfmaq_f64(vpxh, vnx, veps);
                        let voy = vfmaq_f64(vpyh, vny, veps);
                        let voz = vfmaq_f64(vpzh, vnz, veps);
                        let mut j = 0usize;
                        while j < 8 && vmaxvq_u32(vreinterpretq_u32_u64(active_v)) != 0 {
                            let sox = vsubq_f64(vox, vdupq_n_f64(sx[j]));
                            let soy = vsubq_f64(voy, vdupq_n_f64(sy[j]));
                            let soz = vsubq_f64(voz, vdupq_n_f64(sz[j]));
                            let sb = vfmaq_f64(
                                vfmaq_f64(vmulq_f64(soz, vlz), soy, vly),
                                sox,
                                vlx,
                            );
                            let sc = vsubq_f64(
                                vfmaq_f64(vfmaq_f64(vmulq_f64(soz, soz), soy, soy), sox, sox),
                                vdupq_n_f64(sr2[j]),
                            );
                            let sd = vfmaq_f64(vnegq_f64(sc), sb, sb);
                            let sm_v = vandq_u64(
                                vandq_u64(vcltq_f64(sb, vzero), vcltq_f64(vzero, sd)),
                                active_v,
                            );
                            if vmaxvq_u32(vreinterpretq_u32_u64(sm_v)) != 0 {
                                let st = vsubq_f64(vnegq_f64(sb), vsqrtq_f64(sd));
                                let hit_v = vandq_u64(sm_v, vcltq_f64(veps, st));
                                if vmaxvq_u32(vreinterpretq_u32_u64(hit_v)) != 0 {
                                    vndl = vbslq_f64(hit_v, vzero, vndl);
                                    active_v = vbicq_u64(active_v, hit_v);
                                }
                            }
                            j += 1;
                        }
                    }
                    let vlum = vmulq_f64(vdupq_n_f64(salb[hu]), vfmaq_f64(v015, v085, vndl));
                    let vlum = vminq_f64(vone, vmaxq_f64(vzero, vlum));
                    let vr = vrndaq_f64(vmulq_f64(vlum, v255));
                    checksum += vaddvq_u64(vcvtq_u64_f64(vr));
                } else {
                    checksum += rt_shade_one(
                        vgetq_lane_f64(vdx, 0), vgetq_lane_f64(vdy, 0), vgetq_lane_f64(vdz, 0),
                        vgetq_lane_f64(vbest, 0), h0, camy, &sx, &sy, &sz, &sr2, &sinvr, &salb, lx, ly, lz,
                    ) + rt_shade_one(
                        vgetq_lane_f64(vdx, 1), vgetq_lane_f64(vdy, 1), vgetq_lane_f64(vdz, 1),
                        vgetq_lane_f64(vbest, 1), h1, camy, &sx, &sy, &sz, &sr2, &sinvr, &salb, lx, ly, lz,
                    );
                }
                vu = vaddq_f64(vu, v2du);
            }
        }
    }
    checksum
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_raytrace_optimized() -> u64 {
    bench_raytrace_idiomatic()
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

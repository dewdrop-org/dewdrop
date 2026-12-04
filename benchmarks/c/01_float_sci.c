#include "bench_common.h"
#include <immintrin.h>

// ============================================================================
// 1. N-Body (5-body solar system, 50,000 steps)
// ============================================================================
#define NBODY_PI 3.14159265358979323846
#define NBODY_SOLAR_MASS (4.0 * NBODY_PI * NBODY_PI)
#define NBODY_DAYS_PER_YEAR 365.24
#define NBODY_STEPS 50000

typedef struct {
    double x, y, z;
    double vx, vy, vz;
    double mass;
} Body;

static void nbody_init(Body b[5]) {
    b[0] = (Body){0.0, 0.0, 0.0, 0.0, 0.0, 0.0, NBODY_SOLAR_MASS};
    b[1] = (Body){
        4.84143144246472090e+00, -1.16032004402742839e+00, -1.03622044471123109e-01,
        1.66007664274403694e-03 * NBODY_DAYS_PER_YEAR,
        7.69901118419740425e-03 * NBODY_DAYS_PER_YEAR,
        -6.90460016972063023e-05 * NBODY_DAYS_PER_YEAR,
        9.54791938424326609e-04 * NBODY_SOLAR_MASS
    };
    b[2] = (Body){
        8.34336671824457987e+00, 4.12479856412430479e+00, -4.03523417114321381e-01,
        -2.76742510726862411e-03 * NBODY_DAYS_PER_YEAR,
        4.99852801234917238e-03 * NBODY_DAYS_PER_YEAR,
        2.30417297573763929e-05 * NBODY_DAYS_PER_YEAR,
        2.85885980666130812e-04 * NBODY_SOLAR_MASS
    };
    b[3] = (Body){
        1.28943695621391310e+01, -1.51111514016986312e+01, -2.23307578892655734e-01,
        2.96460137564761618e-03 * NBODY_DAYS_PER_YEAR,
        2.37847173959480950e-03 * NBODY_DAYS_PER_YEAR,
        -2.96589568540237556e-05 * NBODY_DAYS_PER_YEAR,
        4.36624404335156298e-05 * NBODY_SOLAR_MASS
    };
    b[4] = (Body){
        1.53796971148509165e+01, -2.59193146099879641e+01, 1.79258772950371181e-01,
        2.68067772490389322e-03 * NBODY_DAYS_PER_YEAR,
        1.62824170038242295e-03 * NBODY_DAYS_PER_YEAR,
        -9.51592254519715870e-05 * NBODY_DAYS_PER_YEAR,
        5.15138902046611451e-05 * NBODY_SOLAR_MASS
    };
    double px = 0.0, py = 0.0, pz = 0.0;
    for (int i = 0; i < 5; i++) {
        px += b[i].vx * b[i].mass;
        py += b[i].vy * b[i].mass;
        pz += b[i].vz * b[i].mass;
    }
    b[0].vx = -px / NBODY_SOLAR_MASS;
    b[0].vy = -py / NBODY_SOLAR_MASS;
    b[0].vz = -pz / NBODY_SOLAR_MASS;
}

static double nbody_energy(const Body b[5]) {
    double e = 0.0;
    for (int i = 0; i < 5; i++) {
        e += 0.5 * b[i].mass * (b[i].vx * b[i].vx + b[i].vy * b[i].vy + b[i].vz * b[i].vz);
        for (int j = i + 1; j < 5; j++) {
            double dx = b[i].x - b[j].x;
            double dy = b[i].y - b[j].y;
            double dz = b[i].z - b[j].z;
            double dist = sqrt(dx * dx + dy * dy + dz * dz);
            e -= (b[i].mass * b[j].mass) / dist;
        }
    }
    return e;
}

static uint64_t bench_nbody_idiomatic(void) {
    Body b[5];
    nbody_init(b);
    const double dt = bench_black_box_f64(0.01);
    for (int step = 0; step < NBODY_STEPS; step++) {
        for (int i = 0; i < 5; i++) {
            for (int j = i + 1; j < 5; j++) {
                double dx = b[i].x - b[j].x;
                double dy = b[i].y - b[j].y;
                double dz = b[i].z - b[j].z;
                double d2 = dx * dx + dy * dy + dz * dz;
                double dist = sqrt(d2);
                double mag = dt / (d2 * dist);
                b[i].vx -= dx * b[j].mass * mag;
                b[i].vy -= dy * b[j].mass * mag;
                b[i].vz -= dz * b[j].mass * mag;
                b[j].vx += dx * b[i].mass * mag;
                b[j].vy += dy * b[i].mass * mag;
                b[j].vz += dz * b[i].mass * mag;
            }
        }
        for (int i = 0; i < 5; i++) {
            b[i].x += dt * b[i].vx;
            b[i].y += dt * b[i].vy;
            b[i].z += dt * b[i].vz;
        }
    }
    double e = nbody_energy(b);
    return (uint64_t)llround(fabs(e) * 100000000.0);
}

static uint64_t bench_nbody_optimized(void) {
    Body b[5];
    nbody_init(b);
    double x[5], y[5], z[5], vx[5], vy[5], vz[5], m[5];
    for (int i = 0; i < 5; i++) {
        x[i] = b[i].x; y[i] = b[i].y; z[i] = b[i].z;
        vx[i] = b[i].vx; vy[i] = b[i].vy; vz[i] = b[i].vz;
        m[i] = b[i].mass;
    }
    const double dt = bench_black_box_f64(0.01);
    const __m128d vdt = _mm_set1_pd(dt);
    const __m128d vhalf = _mm_set1_pd(0.5);
    const __m128d v1p5 = _mm_set1_pd(1.5);
    static const int pi[10] = {0, 0, 0, 0, 1, 1, 1, 2, 2, 3};
    static const int pj[10] = {1, 2, 3, 4, 2, 3, 4, 3, 4, 4};

    for (int step = 0; step < NBODY_STEPS; step++) {
        double dx[10], dy[10], dz[10], mag[10];
        for (int k = 0; k < 10; k++) {
            dx[k] = x[pi[k]] - x[pj[k]];
            dy[k] = y[pi[k]] - y[pj[k]];
            dz[k] = z[pi[k]] - z[pj[k]];
        }
        for (int k = 0; k < 10; k += 2) {
            __m128d vdx = _mm_loadu_pd(&dx[k]);
            __m128d vdy = _mm_loadu_pd(&dy[k]);
            __m128d vdz = _mm_loadu_pd(&dz[k]);
            __m128d d2 = _mm_fmadd_pd(vdx, vdx, _mm_fmadd_pd(vdy, vdy, _mm_mul_pd(vdz, vdz)));
            __m128d inv = _mm_cvtps_pd(_mm_rsqrt_ps(_mm_cvtpd_ps(d2)));
            __m128d hd2 = _mm_mul_pd(vhalf, d2);
            inv = _mm_mul_pd(inv, _mm_fnmadd_pd(hd2, _mm_mul_pd(inv, inv), v1p5));
            inv = _mm_mul_pd(inv, _mm_fnmadd_pd(hd2, _mm_mul_pd(inv, inv), v1p5));
            __m128d inv3 = _mm_mul_pd(_mm_mul_pd(inv, inv), inv);
            _mm_storeu_pd(&mag[k], _mm_mul_pd(vdt, inv3));
        }
        for (int k = 0; k < 10; k++) {
            int i = pi[k], j = pj[k];
            double mi = m[i] * mag[k];
            double mj = m[j] * mag[k];
            vx[i] -= dx[k] * mj; vy[i] -= dy[k] * mj; vz[i] -= dz[k] * mj;
            vx[j] += dx[k] * mi; vy[j] += dy[k] * mi; vz[j] += dz[k] * mi;
        }
        for (int i = 0; i < 5; i++) {
            x[i] += dt * vx[i]; y[i] += dt * vy[i]; z[i] += dt * vz[i];
        }
    }
    for (int i = 0; i < 5; i++) {
        b[i].x = x[i]; b[i].y = y[i]; b[i].z = z[i];
        b[i].vx = vx[i]; b[i].vy = vy[i]; b[i].vz = vz[i];
    }
    double e = nbody_energy(b);
    return (uint64_t)llround(fabs(e) * 100000000.0);
}

// ============================================================================
// 2. Mandelbrot (256x256, max_iter=256)
// ============================================================================
#define MANDEL_W 256
#define MANDEL_H 256
#define MANDEL_MAX 256

static uint64_t bench_mandelbrot_idiomatic(void) {
    uint64_t total = 0;
    const double x0 = -2.0, y0 = -1.25;
    const double dx = 2.5 / (double)MANDEL_W;
    const double dy = 2.5 / (double)MANDEL_H;
    for (int py = 0; py < MANDEL_H; py++) {
        double cy = y0 + (double)py * dy;
        for (int px = 0; px < MANDEL_W; px++) {
            double cx = x0 + (double)px * dx;
            double zr = 0.0, zi = 0.0;
            int iter = 0;
            while (iter < MANDEL_MAX) {
                double zr2 = zr * zr;
                double zi2 = zi * zi;
                if (zr2 + zi2 > 4.0) break;
                zi = 2.0 * zr * zi + cy;
                zr = zr2 - zi2 + cx;
                iter++;
            }
            total += (uint64_t)iter;
        }
    }
    return total;
}

static uint64_t bench_mandelbrot_optimized(void) {
    uint64_t total = 0;
    const double x0 = -2.0, y0 = -1.25;
    const double dx = 2.5 / (double)MANDEL_W;
    const double dy = 2.5 / (double)MANDEL_H;
    const __m256d v4 = _mm256_set1_pd(4.0);
    const __m256d v2 = _mm256_set1_pd(2.0);
    const __m256d v1 = _mm256_set1_pd(1.0);
    const __m256d vdx_offs = _mm256_set_pd(3.0 * dx, 2.0 * dx, 1.0 * dx, 0.0);

    for (int py = 0; py < MANDEL_H; py++) {
        double cy = y0 + (double)py * dy;
        double cy2 = cy * cy;
        __m256d vcy = _mm256_set1_pd(cy);
        for (int px = 0; px < MANDEL_W; px += 4) {
            double cx0 = x0 + (double)px * dx;
            // Quick cardioid/bulb check for all 4 pixels
            int all_inside = 1;
            for (int k = 0; k < 4; k++) {
                double cx = cx0 + (double)k * dx;
                double xm = cx - 0.25;
                double q = xm * xm + cy2;
                double xp = cx + 1.0;
                if (!(q * (q + xm) <= 0.25 * cy2 || xp * xp + cy2 <= 0.0625)) {
                    all_inside = 0;
                    break;
                }
            }
            if (all_inside) {
                total += (uint64_t)(4 * MANDEL_MAX);
                continue;
            }
            __m256d vcx = _mm256_add_pd(_mm256_set1_pd(cx0), vdx_offs);
            __m256d zr = _mm256_setzero_pd();
            __m256d zi = _mm256_setzero_pd();
            __m256d vcnt = _mm256_setzero_pd();
            for (int iter = 0; iter < MANDEL_MAX; iter++) {
                __m256d zr2 = _mm256_mul_pd(zr, zr);
                __m256d zi2 = _mm256_mul_pd(zi, zi);
                __m256d mag2 = _mm256_add_pd(zr2, zi2);
                __m256d mask = _mm256_cmp_pd(mag2, v4, _CMP_LE_OQ);
                if (_mm256_movemask_pd(mask) == 0) break;
                vcnt = _mm256_add_pd(vcnt, _mm256_and_pd(mask, v1));
                __m256d nzi = _mm256_fmadd_pd(_mm256_mul_pd(v2, zr), zi, vcy);
                __m256d nzr = _mm256_add_pd(_mm256_sub_pd(zr2, zi2), vcx);
                zr = nzr;
                zi = nzi;
            }
            double cnts[4];
            _mm256_storeu_pd(cnts, vcnt);
            total += (uint64_t)cnts[0] + (uint64_t)cnts[1] + (uint64_t)cnts[2] + (uint64_t)cnts[3];
        }
    }
    return total;
}

// ============================================================================
// 3. Dense Matrix Multiplication (128x128 f64)
// ============================================================================
#define MAT_N 128

static double g_mat_a[MAT_N * MAT_N];
static double g_mat_b[MAT_N * MAT_N];
static double g_mat_c[MAT_N * MAT_N];

static void matmul_init(void) {
    for (int i = 0; i < MAT_N; i++) {
        for (int j = 0; j < MAT_N; j++) {
            g_mat_a[i * MAT_N + j] = (double)((i * 131 + j * 17) & 63) * 0.015625;
            g_mat_b[i * MAT_N + j] = (double)((i * 29 + j * 97) & 63) * 0.015625;
        }
    }
}

static uint64_t bench_matmul_idiomatic(void) {
    for (int i = 0; i < MAT_N; i++) {
        for (int j = 0; j < MAT_N; j++) {
            double sum = 0.0;
            for (int k = 0; k < MAT_N; k++) {
                sum += g_mat_a[i * MAT_N + k] * g_mat_b[k * MAT_N + j];
            }
            g_mat_c[i * MAT_N + j] = sum;
        }
    }
    double total = 0.0;
    for (int i = 0; i < MAT_N * MAT_N; i++) total += g_mat_c[i];
    return (uint64_t)llround(total * 4096.0);
}

static uint64_t bench_matmul_optimized(void) {
    memset(g_mat_c, 0, sizeof(g_mat_c));
    const int BS = 32;
    for (int ii = 0; ii < MAT_N; ii += BS) {
        for (int kk = 0; kk < MAT_N; kk += BS) {
            for (int jj = 0; jj < MAT_N; jj += BS) {
                for (int i = ii; i < ii + BS; i++) {
                    double *ci = &g_mat_c[i * MAT_N];
                    for (int k = kk; k < kk + BS; k++) {
                        __m256d va = _mm256_set1_pd(g_mat_a[i * MAT_N + k]);
                        const double *bk = &g_mat_b[k * MAT_N];
                        for (int j = jj; j < jj + BS; j += 8) {
                            __m256d c0 = _mm256_loadu_pd(&ci[j]);
                            __m256d c1 = _mm256_loadu_pd(&ci[j + 4]);
                            __m256d b0 = _mm256_loadu_pd(&bk[j]);
                            __m256d b1 = _mm256_loadu_pd(&bk[j + 4]);
                            _mm256_storeu_pd(&ci[j], _mm256_fmadd_pd(va, b0, c0));
                            _mm256_storeu_pd(&ci[j + 4], _mm256_fmadd_pd(va, b1, c1));
                        }
                    }
                }
            }
        }
    }
    double total = 0.0;
    for (int i = 0; i < MAT_N * MAT_N; i++) total += g_mat_c[i];
    return (uint64_t)llround(total * 4096.0);
}

// ============================================================================
// 4. Spectral Norm (N=400, 10 power iterations)
// ============================================================================
#define SPEC_N 400

static inline double eval_a(int i, int j) {
    int ij = i + j;
    return 1.0 / (double)((ij * (ij + 1)) / 2 + i + 1);
}

static uint64_t bench_spectral_idiomatic(void) {
    double u[SPEC_N], v[SPEC_N], tmp[SPEC_N];
    for (int i = 0; i < SPEC_N; i++) u[i] = 1.0;
    for (int it = 0; it < 10; it++) {
        for (int i = 0; i < SPEC_N; i++) {
            double s = 0.0;
            for (int j = 0; j < SPEC_N; j++) s += eval_a(i, j) * u[j];
            tmp[i] = s;
        }
        for (int i = 0; i < SPEC_N; i++) {
            double s = 0.0;
            for (int j = 0; j < SPEC_N; j++) s += eval_a(j, i) * tmp[j];
            v[i] = s;
        }
        for (int i = 0; i < SPEC_N; i++) {
            double s = 0.0;
            for (int j = 0; j < SPEC_N; j++) s += eval_a(i, j) * v[j];
            tmp[i] = s;
        }
        for (int i = 0; i < SPEC_N; i++) {
            double s = 0.0;
            for (int j = 0; j < SPEC_N; j++) s += eval_a(j, i) * tmp[j];
            u[i] = s;
        }
    }
    double vBv = 0.0, vv = 0.0;
    for (int i = 0; i < SPEC_N; i++) {
        vBv += u[i] * v[i];
        vv += v[i] * v[i];
    }
    return (uint64_t)llround(sqrt(vBv / vv) * 1000000000.0);
}

static void spec_av_opt(const double *u, double *out) {
    for (int i = 0; i < SPEC_N; i++) {
        __m256d acc = _mm256_setzero_pd();
        int idx = (i * (i + 1)) / 2 + i + 1;
        int step = i + 1;
        for (int j = 0; j < SPEC_N; j += 4) {
            int d0 = idx; idx += step; step++;
            int d1 = idx; idx += step; step++;
            int d2 = idx; idx += step; step++;
            int d3 = idx; idx += step; step++;
            __m256d denom = _mm256_set_pd((double)d3, (double)d2, (double)d1, (double)d0);
            __m256d vu = _mm256_loadu_pd(&u[j]);
            acc = _mm256_add_pd(acc, _mm256_div_pd(vu, denom));
        }
        double lane[4];
        _mm256_storeu_pd(lane, acc);
        out[i] = (lane[0] + lane[1]) + (lane[2] + lane[3]);
    }
}

static void spec_atv_opt(const double *u, double *out) {
    for (int i = 0; i < SPEC_N; i++) {
        __m256d acc = _mm256_setzero_pd();
        int idx = (i * (i + 1)) / 2 + 1;
        int step = i + 2;
        for (int j = 0; j < SPEC_N; j += 4) {
            int d0 = idx; idx += step; step++;
            int d1 = idx; idx += step; step++;
            int d2 = idx; idx += step; step++;
            int d3 = idx; idx += step; step++;
            __m256d denom = _mm256_set_pd((double)d3, (double)d2, (double)d1, (double)d0);
            __m256d vu = _mm256_loadu_pd(&u[j]);
            acc = _mm256_add_pd(acc, _mm256_div_pd(vu, denom));
        }
        double lane[4];
        _mm256_storeu_pd(lane, acc);
        out[i] = (lane[0] + lane[1]) + (lane[2] + lane[3]);
    }
}

static uint64_t bench_spectral_optimized(void) {
    double u[SPEC_N], v[SPEC_N], tmp[SPEC_N];
    for (int i = 0; i < SPEC_N; i++) u[i] = 1.0;
    for (int it = 0; it < 10; it++) {
        spec_av_opt(u, tmp);
        spec_atv_opt(tmp, v);
        spec_av_opt(v, tmp);
        spec_atv_opt(tmp, u);
    }
    double vBv = 0.0, vv = 0.0;
    for (int i = 0; i < SPEC_N; i++) {
        vBv += u[i] * v[i];
        vv += v[i] * v[i];
    }
    return (uint64_t)llround(sqrt(vBv / vv) * 1000000000.0);
}

// ============================================================================
// 5. Raytrace Spheres (128x128, 8 spheres, diffuse + shadow ray)
// ============================================================================
#define RT_W 128
#define RT_H 128
#define RT_SPHERES 8

typedef struct { double x, y, z; } Vec3;
typedef struct { Vec3 c; double r; double albedo; } Sphere;

static inline Vec3 v3_sub(Vec3 a, Vec3 b) { return (Vec3){a.x - b.x, a.y - b.y, a.z - b.z}; }
static inline Vec3 v3_add(Vec3 a, Vec3 b) { return (Vec3){a.x + b.x, a.y + b.y, a.z + b.z}; }
static inline Vec3 v3_scale(Vec3 a, double s) { return (Vec3){a.x * s, a.y * s, a.z * s}; }
static inline double v3_dot(Vec3 a, Vec3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline Vec3 v3_norm(Vec3 a) {
    double inv = 1.0 / sqrt(v3_dot(a, a));
    return v3_scale(a, inv);
}

static void rt_init_spheres(Sphere s[RT_SPHERES]) {
    s[0] = (Sphere){{ 0.0,  -100.5, -3.0}, 100.0, 0.5};
    s[1] = (Sphere){{ 0.0,   0.0,   -3.0},   0.5, 0.9};
    s[2] = (Sphere){{-1.1,   0.1,   -2.8},   0.5, 0.8};
    s[3] = (Sphere){{ 1.1,   0.1,   -2.8},   0.5, 0.7};
    s[4] = (Sphere){{-0.6,   0.6,   -3.8},   0.4, 0.85};
    s[5] = (Sphere){{ 0.6,   0.6,   -3.8},   0.4, 0.75};
    s[6] = (Sphere){{ 0.0,   1.2,   -4.5},   0.55, 0.95};
    s[7] = (Sphere){{ 0.2,  -0.25,  -2.0},   0.25, 0.65};
}

static uint64_t bench_raytrace_idiomatic(void) {
    Sphere spheres[RT_SPHERES];
    rt_init_spheres(spheres);
    Vec3 light_dir = v3_norm((Vec3){0.6, 0.8, 0.5});
    Vec3 cam = {0.0, 0.35, 0.0};
    uint64_t checksum = 0;

    for (int py = 0; py < RT_H; py++) {
        double v = (0.5 - ((double)py + 0.5) / (double)RT_H) * 1.2;
        for (int px = 0; px < RT_W; px++) {
            double u = (((double)px + 0.5) / (double)RT_W - 0.5) * 1.2;
            Vec3 dir = v3_norm((Vec3){u, v, -1.0});
            double best_t = 1e9;
            int hit = -1;
            for (int i = 0; i < RT_SPHERES; i++) {
                Vec3 oc = v3_sub(cam, spheres[i].c);
                double b = v3_dot(oc, dir);
                double c = v3_dot(oc, oc) - spheres[i].r * spheres[i].r;
                double disc = b * b - c;
                if (disc > 0.0) {
                    double t = -b - sqrt(disc);
                    if (t > 1e-4 && t < best_t) {
                        best_t = t;
                        hit = i;
                    }
                }
            }
            double lum = 0.0;
            if (hit >= 0) {
                Vec3 p = v3_add(cam, v3_scale(dir, best_t));
                Vec3 n = v3_norm(v3_sub(p, spheres[hit].c));
                double ndl = v3_dot(n, light_dir);
                if (ndl < 0.0) ndl = 0.0;
                int shadowed = 0;
                if (ndl > 0.0) {
                    Vec3 orig = v3_add(p, v3_scale(n, 1e-4));
                    for (int i = 0; i < RT_SPHERES; i++) {
                        Vec3 oc = v3_sub(orig, spheres[i].c);
                        double b = v3_dot(oc, light_dir);
                        double c = v3_dot(oc, oc) - spheres[i].r * spheres[i].r;
                        double disc = b * b - c;
                        if (disc > 0.0) {
                            double t = -b - sqrt(disc);
                            if (t > 1e-4) { shadowed = 1; break; }
                        }
                    }
                }
                double diffuse = shadowed ? 0.0 : ndl;
                lum = spheres[hit].albedo * (0.15 + 0.85 * diffuse);
            } else {
                lum = 0.1 + 0.2 * (dir.y + 0.5);
            }
            if (lum < 0.0) lum = 0.0;
            if (lum > 1.0) lum = 1.0;
            checksum += (uint64_t)llround(lum * 255.0);
        }
    }
    return checksum;
}

static uint64_t bench_raytrace_optimized(void) {
    Sphere spheres[RT_SPHERES];
    rt_init_spheres(spheres);
    double sx[8], sy[8], sz[8], sr2[8], sinvr[8], salb[8];
    double camx = 0.0, camy = 0.35, camz = 0.0;
    double ocx0[8], ocy0[8], ocz0[8], c0[8];
    for (int i = 0; i < 8; i++) {
        sx[i] = spheres[i].c.x; sy[i] = spheres[i].c.y; sz[i] = spheres[i].c.z;
        sr2[i] = spheres[i].r * spheres[i].r;
        sinvr[i] = 1.0 / spheres[i].r;
        salb[i] = spheres[i].albedo;
        ocx0[i] = camx - sx[i]; ocy0[i] = camy - sy[i]; ocz0[i] = camz - sz[i];
        c0[i] = ocx0[i] * ocx0[i] + ocy0[i] * ocy0[i] + ocz0[i] * ocz0[i] - sr2[i];
    }
    double lnorm = 1.0 / sqrt(0.6 * 0.6 + 0.8 * 0.8 + 0.5 * 0.5);
    double lx = 0.6 * lnorm, ly = 0.8 * lnorm, lz = 0.5 * lnorm;
    uint64_t checksum = 0;

    for (int py = 0; py < RT_H; py++) {
        double v = (0.5 - ((double)py + 0.5) / (double)RT_H) * 1.2;
        double v2p1 = v * v + 1.0;
        for (int px = 0; px < RT_W; px++) {
            double u = (((double)px + 0.5) / (double)RT_W - 0.5) * 1.2;
            double inv_len = 1.0 / sqrt(u * u + v2p1);
            double dx = u * inv_len, dy = v * inv_len, dz = -inv_len;

            double best_t = 1e9;
            int hit = -1;
            for (int i = 0; i < 8; i++) {
                double b = ocx0[i] * dx + ocy0[i] * dy + ocz0[i] * dz;
                double disc = b * b - c0[i];
                if (disc > 0.0) {
                    double t = -b - sqrt(disc);
                    if (t > 1e-4 && t < best_t) {
                        best_t = t;
                        hit = i;
                    }
                }
            }
            double lum;
            if (hit >= 0) {
                double pxh = camx + dx * best_t;
                double pyh = camy + dy * best_t;
                double pzh = camz + dz * best_t;
                double ir = sinvr[hit];
                double nx = (pxh - sx[hit]) * ir;
                double ny = (pyh - sy[hit]) * ir;
                double nz = (pzh - sz[hit]) * ir;
                double ndl = nx * lx + ny * ly + nz * lz;
                if (ndl > 0.0) {
                    double ox = pxh + nx * 1e-4;
                    double oy = pyh + ny * 1e-4;
                    double oz = pzh + nz * 1e-4;
                    for (int i = 0; i < 8; i++) {
                        double ocx = ox - sx[i], ocy = oy - sy[i], ocz = oz - sz[i];
                        double b = ocx * lx + ocy * ly + ocz * lz;
                        if (b < 0.0) {
                            double c = ocx * ocx + ocy * ocy + ocz * ocz - sr2[i];
                            double disc = b * b - c;
                            if (disc > 0.0 && -b - sqrt(disc) > 1e-4) {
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
            if (lum < 0.0) lum = 0.0;
            if (lum > 1.0) lum = 1.0;
            checksum += (uint64_t)llround(lum * 255.0);
        }
    }
    return checksum;
}

int main(void) {
    matmul_init();
    bench_run("nbody", "idiomatic", bench_nbody_idiomatic, 15000000ULL, 15);
    bench_run("nbody", "optimized", bench_nbody_optimized, 15000000ULL, 15);
    bench_run("mandelbrot", "idiomatic", bench_mandelbrot_idiomatic, 15000000ULL, 15);
    bench_run("mandelbrot", "optimized", bench_mandelbrot_optimized, 15000000ULL, 15);
    bench_run("matmul", "idiomatic", bench_matmul_idiomatic, 15000000ULL, 15);
    bench_run("matmul", "optimized", bench_matmul_optimized, 15000000ULL, 15);
    bench_run("spectral_norm", "idiomatic", bench_spectral_idiomatic, 15000000ULL, 15);
    bench_run("spectral_norm", "optimized", bench_spectral_optimized, 15000000ULL, 15);
    bench_run("raytrace_spheres", "idiomatic", bench_raytrace_idiomatic, 15000000ULL, 15);
    bench_run("raytrace_spheres", "optimized", bench_raytrace_optimized, 15000000ULL, 15);
    return 0;
}

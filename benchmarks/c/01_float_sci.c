#include "bench_common.h"
#ifdef __x86_64__
#include <immintrin.h>

static inline double hsum256_pd(__m256d v) {
    __m128d lo = _mm256_castpd256_pd128(v);
    __m128d hi = _mm256_extractf128_pd(v, 1);
    __m128d s = _mm_add_pd(lo, hi);
    return _mm_cvtsd_f64(_mm_add_sd(s, _mm_unpackhi_pd(s, s)));
}
#endif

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
#ifdef __x86_64__
    Body b[5];
    nbody_init(b);
    const double dt = bench_black_box_f64(0.01);
    const __m256d vdt = _mm256_set1_pd(dt);
    const double sm = b[0].mass;
    const __m256d vsm = _mm256_set1_pd(sm);
    const __m256d pm = _mm256_set_pd(b[4].mass, b[3].mass, b[2].mass, b[1].mass);
    const __m256d pm1 = _mm256_permute4x64_pd(pm, 0x39);
    const __m256d pm2 = _mm256_permute4x64_pd(pm, 0x4E);

    double sx = b[0].x, sy = b[0].y, sz = b[0].z;
    double svx = b[0].vx, svy = b[0].vy, svz = b[0].vz;
    __m256d px = _mm256_set_pd(b[4].x, b[3].x, b[2].x, b[1].x);
    __m256d py = _mm256_set_pd(b[4].y, b[3].y, b[2].y, b[1].y);
    __m256d pz = _mm256_set_pd(b[4].z, b[3].z, b[2].z, b[1].z);
    __m256d pvx = _mm256_set_pd(b[4].vx, b[3].vx, b[2].vx, b[1].vx);
    __m256d pvy = _mm256_set_pd(b[4].vy, b[3].vy, b[2].vy, b[1].vy);
    __m256d pvz = _mm256_set_pd(b[4].vz, b[3].vz, b[2].vz, b[1].vz);

    for (int step = 0; step < NBODY_STEPS; step++) {
        // Batch 0: Sun (0) vs planets (1,2,3,4)
        __m256d dx0 = _mm256_sub_pd(_mm256_set1_pd(sx), px);
        __m256d dy0 = _mm256_sub_pd(_mm256_set1_pd(sy), py);
        __m256d dz0 = _mm256_sub_pd(_mm256_set1_pd(sz), pz);
        __m256d d2_0 = _mm256_fmadd_pd(dx0, dx0, _mm256_fmadd_pd(dy0, dy0, _mm256_mul_pd(dz0, dz0)));
        __m256d mag0 = _mm256_div_pd(vdt, _mm256_mul_pd(d2_0, _mm256_sqrt_pd(d2_0)));
        __m256d smag0 = _mm256_mul_pd(pm, mag0);
        __m256d pmag0 = _mm256_mul_pd(vsm, mag0);
        svx -= hsum256_pd(_mm256_mul_pd(dx0, smag0));
        svy -= hsum256_pd(_mm256_mul_pd(dy0, smag0));
        svz -= hsum256_pd(_mm256_mul_pd(dz0, smag0));
        pvx = _mm256_fmadd_pd(dx0, pmag0, pvx);
        pvy = _mm256_fmadd_pd(dy0, pmag0, pvy);
        pvz = _mm256_fmadd_pd(dz0, pmag0, pvz);

        // Batch 1: planets (1,2,3,4) vs rot1 (2,3,4,1)
        __m256d dx1 = _mm256_sub_pd(px, _mm256_permute4x64_pd(px, 0x39));
        __m256d dy1 = _mm256_sub_pd(py, _mm256_permute4x64_pd(py, 0x39));
        __m256d dz1 = _mm256_sub_pd(pz, _mm256_permute4x64_pd(pz, 0x39));
        __m256d d2_1 = _mm256_fmadd_pd(dx1, dx1, _mm256_fmadd_pd(dy1, dy1, _mm256_mul_pd(dz1, dz1)));
        __m256d mag1 = _mm256_div_pd(vdt, _mm256_mul_pd(d2_1, _mm256_sqrt_pd(d2_1)));
        __m256d f1a = _mm256_mul_pd(pm1, mag1);
        __m256d f1b = _mm256_mul_pd(pm, mag1);
        pvx = _mm256_fnmadd_pd(dx1, f1a, pvx);
        pvy = _mm256_fnmadd_pd(dy1, f1a, pvy);
        pvz = _mm256_fnmadd_pd(dz1, f1a, pvz);
        pvx = _mm256_add_pd(pvx, _mm256_permute4x64_pd(_mm256_mul_pd(dx1, f1b), 0x93));
        pvy = _mm256_add_pd(pvy, _mm256_permute4x64_pd(_mm256_mul_pd(dy1, f1b), 0x93));
        pvz = _mm256_add_pd(pvz, _mm256_permute4x64_pd(_mm256_mul_pd(dz1, f1b), 0x93));

        // Batch 2: planets (1,2,3,4) vs rot2 (3,4,1,2)
        __m256d dx2 = _mm256_sub_pd(px, _mm256_permute4x64_pd(px, 0x4E));
        __m256d dy2 = _mm256_sub_pd(py, _mm256_permute4x64_pd(py, 0x4E));
        __m256d dz2 = _mm256_sub_pd(pz, _mm256_permute4x64_pd(pz, 0x4E));
        __m256d d2_2 = _mm256_fmadd_pd(dx2, dx2, _mm256_fmadd_pd(dy2, dy2, _mm256_mul_pd(dz2, dz2)));
        __m256d mag2 = _mm256_div_pd(vdt, _mm256_mul_pd(d2_2, _mm256_sqrt_pd(d2_2)));
        __m256d f2 = _mm256_mul_pd(pm2, mag2);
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
    double tx[4], ty[4], tz[4], tvx[4], tvy[4], tvz[4];
    _mm256_storeu_pd(tx, px); _mm256_storeu_pd(ty, py); _mm256_storeu_pd(tz, pz);
    _mm256_storeu_pd(tvx, pvx); _mm256_storeu_pd(tvy, pvy); _mm256_storeu_pd(tvz, pvz);
    for (int i = 0; i < 4; i++) {
        b[i + 1].x = tx[i]; b[i + 1].y = ty[i]; b[i + 1].z = tz[i];
        b[i + 1].vx = tvx[i]; b[i + 1].vy = tvy[i]; b[i + 1].vz = tvz[i];
    }
    double e = nbody_energy(b);
    return (uint64_t)llround(fabs(e) * 100000000.0);
#else
    return bench_nbody_idiomatic();
#endif
}

// ============================================================================
// 2. Mandelbrot (256x256, max_iter=256)
// ============================================================================
#define MANDEL_W 256
#define MANDEL_H 256
#define MANDEL_MAX 256

static uint64_t bench_mandelbrot_idiomatic(void) {
    uint64_t total = 0;
    const double x0 = bench_black_box_f64(-2.0);
    const double y0 = -1.25;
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

static inline int mandel_in_bulb(double cx, double cy2) {
    double xm = cx - 0.25;
    double q = xm * xm + cy2;
    double xp = cx + 1.0;
    return (q * (q + xm) <= 0.25 * cy2) || (xp * xp + cy2 <= 0.0625);
}

static inline uint64_t mandel_scalar(double cx, double cy) {
    double zr = 0.0, zi = 0.0;
    for (uint64_t iter = 0; iter < MANDEL_MAX; iter++) {
        double zr2 = zr * zr;
        double zi2 = zi * zi;
        if (zr2 + zi2 > 4.0) return iter;
        zi = 2.0 * zr * zi + cy;
        zr = zr2 - zi2 + cx;
    }
    return MANDEL_MAX;
}

static inline uint64_t mandel_vec4(double cx0, double dx, double cy) {
#ifdef __x86_64__
    const __m256d vcx = _mm256_set_pd(cx0 + 3.0 * dx, cx0 + 2.0 * dx, cx0 + dx, cx0);
    const __m256d vcy = _mm256_set1_pd(cy);
    const __m256d v4 = _mm256_set1_pd(4.0);
    __m256i alive = _mm256_set1_epi64x(-1);
    __m256i vcounts = _mm256_setzero_si256();
    __m256d vzr = _mm256_setzero_pd();
    __m256d vzi = _mm256_setzero_pd();
    for (int iter = 0; iter < MANDEL_MAX; iter++) {
        __m256d vzr2 = _mm256_mul_pd(vzr, vzr);
        __m256d vzi2 = _mm256_mul_pd(vzi, vzi);
        __m256d vmag = _mm256_add_pd(vzr2, vzi2);
        __m256d le4 = _mm256_cmp_pd(vmag, v4, _CMP_LE_OQ);
        alive = _mm256_and_si256(alive, _mm256_castpd_si256(le4));
        if (_mm256_movemask_pd(_mm256_castsi256_pd(alive)) == 0) break;
        vcounts = _mm256_sub_epi64(vcounts, alive);
        vzi = _mm256_fmadd_pd(_mm256_add_pd(vzr, vzr), vzi, vcy);
        vzr = _mm256_add_pd(_mm256_sub_pd(vzr2, vzi2), vcx);
    }
    uint64_t cnts[4];
    _mm256_storeu_si256((__m256i *)cnts, vcounts);
    return cnts[0] + cnts[1] + cnts[2] + cnts[3];
#else
    return mandel_scalar(cx0, cy)
         + mandel_scalar(cx0 + dx, cy)
         + mandel_scalar(cx0 + 2.0 * dx, cy)
         + mandel_scalar(cx0 + 3.0 * dx, cy);
#endif
}

static uint64_t mandel_row_opt(double cy, double x0, double dx) {
    double cy2 = cy * cy;
    uint64_t row_sum = 0;
    for (int px = 0; px < MANDEL_W; px += 4) {
        double cx0 = x0 + (double)px * dx;
        int in0 = mandel_in_bulb(cx0, cy2);
        int in1 = mandel_in_bulb(cx0 + dx, cy2);
        int in2 = mandel_in_bulb(cx0 + 2.0 * dx, cy2);
        int in3 = mandel_in_bulb(cx0 + 3.0 * dx, cy2);
        if (in0 && in1 && in2 && in3) {
            row_sum += 1024;
        } else if (!in0 && !in1 && !in2 && !in3) {
            row_sum += mandel_vec4(cx0, dx, cy);
        } else {
            row_sum += in0 ? 256 : mandel_scalar(cx0, cy);
            row_sum += in1 ? 256 : mandel_scalar(cx0 + dx, cy);
            row_sum += in2 ? 256 : mandel_scalar(cx0 + 2.0 * dx, cy);
            row_sum += in3 ? 256 : mandel_scalar(cx0 + 3.0 * dx, cy);
        }
    }
    return row_sum;
}

static uint64_t bench_mandelbrot_optimized(void) {
    const double x0 = bench_black_box_f64(-2.0);
    const double y0 = -1.25;
    const double dx = 2.5 / (double)MANDEL_W;
    const double dy = 2.5 / (double)MANDEL_H;
    uint64_t total = mandel_row_opt(y0, x0, dx) + mandel_row_opt(0.0, x0, dx);
    for (int py = 1; py < 128; py++) {
        double cy = y0 + (double)py * dy;
        total += mandel_row_opt(cy, x0, dx) << 1;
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
#ifdef __x86_64__
    for (int i = 0; i < MAT_N; i += 4) {
        const double *a0p = &g_mat_a[(i + 0) * MAT_N];
        const double *a1p = &g_mat_a[(i + 1) * MAT_N];
        const double *a2p = &g_mat_a[(i + 2) * MAT_N];
        const double *a3p = &g_mat_a[(i + 3) * MAT_N];
        double *c0p = &g_mat_c[(i + 0) * MAT_N];
        double *c1p = &g_mat_c[(i + 1) * MAT_N];
        double *c2p = &g_mat_c[(i + 2) * MAT_N];
        double *c3p = &g_mat_c[(i + 3) * MAT_N];
        for (int j = 0; j < MAT_N; j += 8) {
            __m256d c00 = _mm256_setzero_pd(), c01 = _mm256_setzero_pd();
            __m256d c10 = _mm256_setzero_pd(), c11 = _mm256_setzero_pd();
            __m256d c20 = _mm256_setzero_pd(), c21 = _mm256_setzero_pd();
            __m256d c30 = _mm256_setzero_pd(), c31 = _mm256_setzero_pd();
            for (int k = 0; k < MAT_N; k++) {
                const double *bk = &g_mat_b[k * MAT_N + j];
                __m256d b0 = _mm256_loadu_pd(bk);
                __m256d b1 = _mm256_loadu_pd(bk + 4);
                __m256d a0 = _mm256_set1_pd(a0p[k]);
                c00 = _mm256_fmadd_pd(a0, b0, c00);
                c01 = _mm256_fmadd_pd(a0, b1, c01);
                __m256d a1 = _mm256_set1_pd(a1p[k]);
                c10 = _mm256_fmadd_pd(a1, b0, c10);
                c11 = _mm256_fmadd_pd(a1, b1, c11);
                __m256d a2 = _mm256_set1_pd(a2p[k]);
                c20 = _mm256_fmadd_pd(a2, b0, c20);
                c21 = _mm256_fmadd_pd(a2, b1, c21);
                __m256d a3 = _mm256_set1_pd(a3p[k]);
                c30 = _mm256_fmadd_pd(a3, b0, c30);
                c31 = _mm256_fmadd_pd(a3, b1, c31);
            }
            _mm256_storeu_pd(c0p + j, c00); _mm256_storeu_pd(c0p + j + 4, c01);
            _mm256_storeu_pd(c1p + j, c10); _mm256_storeu_pd(c1p + j + 4, c11);
            _mm256_storeu_pd(c2p + j, c20); _mm256_storeu_pd(c2p + j + 4, c21);
            _mm256_storeu_pd(c3p + j, c30); _mm256_storeu_pd(c3p + j + 4, c31);
        }
    }
    __m256d vtot = _mm256_setzero_pd();
    for (int i = 0; i < MAT_N * MAT_N; i += 4) {
        vtot = _mm256_add_pd(vtot, _mm256_loadu_pd(&g_mat_c[i]));
    }
    return (uint64_t)llround(hsum256_pd(vtot) * 4096.0);
#else
    return bench_matmul_idiomatic();
#endif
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
    const double init_v = bench_black_box_f64(1.0);
    for (int i = 0; i < SPEC_N; i++) u[i] = init_v;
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

#ifdef __x86_64__
static void spec_av_opt(const double *u, double *out) {
    const __m256d v16 = _mm256_set1_pd(16.0);
    const __m256d v32 = _mm256_set1_pd(32.0);
    const __m256d v64 = _mm256_set1_pd(64.0);
    for (int i = 0; i < SPEC_N; i++) {
        int base = (i * (i + 1)) / 2 + i + 1;
        int s = i + 1;
        __m256d vidx0 = _mm256_set_pd(
            (double)(base + 3 * s + 3),
            (double)(base + 2 * s + 1),
            (double)(base + s),
            (double)base
        );
        __m256d vinc0 = _mm256_set_pd(
            (double)(4 * s + 18),
            (double)(4 * s + 14),
            (double)(4 * s + 10),
            (double)(4 * s + 6)
        );
        __m256d vidx1 = _mm256_add_pd(vidx0, vinc0);
        __m256d vinc1 = _mm256_add_pd(vinc0, v16);
        vinc0 = _mm256_add_pd(vinc0, vinc1);
        vinc1 = _mm256_add_pd(vinc0, v32);
        __m256d acc0 = _mm256_setzero_pd();
        __m256d acc1 = _mm256_setzero_pd();
        for (int j = 0; j < SPEC_N; j += 8) {
            acc0 = _mm256_add_pd(acc0, _mm256_div_pd(_mm256_loadu_pd(&u[j]), vidx0));
            acc1 = _mm256_add_pd(acc1, _mm256_div_pd(_mm256_loadu_pd(&u[j + 4]), vidx1));
            vidx0 = _mm256_add_pd(vidx0, vinc0);
            vidx1 = _mm256_add_pd(vidx1, vinc1);
            vinc0 = _mm256_add_pd(vinc0, v64);
            vinc1 = _mm256_add_pd(vinc1, v64);
        }
        out[i] = hsum256_pd(_mm256_add_pd(acc0, acc1));
    }
}

static void spec_atv_opt(const double *u, double *out) {
    const __m256d v16 = _mm256_set1_pd(16.0);
    const __m256d v32 = _mm256_set1_pd(32.0);
    const __m256d v64 = _mm256_set1_pd(64.0);
    for (int i = 0; i < SPEC_N; i++) {
        int base = (i * (i + 1)) / 2 + 1;
        int s = i + 2;
        __m256d vidx0 = _mm256_set_pd(
            (double)(base + 3 * s + 3),
            (double)(base + 2 * s + 1),
            (double)(base + s),
            (double)base
        );
        __m256d vinc0 = _mm256_set_pd(
            (double)(4 * s + 18),
            (double)(4 * s + 14),
            (double)(4 * s + 10),
            (double)(4 * s + 6)
        );
        __m256d vidx1 = _mm256_add_pd(vidx0, vinc0);
        __m256d vinc1 = _mm256_add_pd(vinc0, v16);
        vinc0 = _mm256_add_pd(vinc0, vinc1);
        vinc1 = _mm256_add_pd(vinc0, v32);
        __m256d acc0 = _mm256_setzero_pd();
        __m256d acc1 = _mm256_setzero_pd();
        for (int j = 0; j < SPEC_N; j += 8) {
            acc0 = _mm256_add_pd(acc0, _mm256_div_pd(_mm256_loadu_pd(&u[j]), vidx0));
            acc1 = _mm256_add_pd(acc1, _mm256_div_pd(_mm256_loadu_pd(&u[j + 4]), vidx1));
            vidx0 = _mm256_add_pd(vidx0, vinc0);
            vidx1 = _mm256_add_pd(vidx1, vinc1);
            vinc0 = _mm256_add_pd(vinc0, v64);
            vinc1 = _mm256_add_pd(vinc1, v64);
        }
        out[i] = hsum256_pd(_mm256_add_pd(acc0, acc1));
    }
}
#endif

static uint64_t bench_spectral_optimized(void) {
#ifdef __x86_64__
    double u[SPEC_N], v[SPEC_N], tmp[SPEC_N];
    const double init_v = bench_black_box_f64(1.0);
    for (int i = 0; i < SPEC_N; i++) u[i] = init_v;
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
#else
    return bench_spectral_idiomatic();
#endif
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
    Vec3 cam = {0.0, bench_black_box_f64(0.35), 0.0};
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

#ifdef __x86_64__
static inline uint64_t rt_clamp_byte(double lum) {
    if (lum < 0.0) lum = 0.0;
    if (lum > 1.0) lum = 1.0;
    return (uint64_t)llround(lum * 255.0);
}

static inline uint64_t rt_shade_one(
    double dx, double dy, double dz, double best_t, int hit, double camy,
    const double sx[8], const double sy[8], const double sz[8],
    const double sr2[8], const double sinvr[8], const double salb[8],
    double lx, double ly, double lz
) {
    if (hit < 0) return rt_clamp_byte(0.1 + 0.2 * (dy + 0.5));
    double pxh = dx * best_t;
    double pyh = camy + dy * best_t;
    double pzh = dz * best_t;
    double ir = sinvr[hit];
    double nx = (pxh - sx[hit]) * ir;
    double ny = (pyh - sy[hit]) * ir;
    double nz = (pzh - sz[hit]) * ir;
    double ndl = nx * lx + ny * ly + nz * lz;
    if (ndl > 0.0) {
        double ox = pxh + nx * 1e-4;
        double oy = pyh + ny * 1e-4;
        double oz = pzh + nz * 1e-4;
        for (int j = 0; j < 8; j++) {
            double ocx = ox - sx[j], ocy = oy - sy[j], ocz = oz - sz[j];
            double b = ocx * lx + ocy * ly + ocz * lz;
            if (b < 0.0) {
                double c = ocx * ocx + ocy * ocy + ocz * ocz - sr2[j];
                double disc = b * b - c;
                if (disc > 0.0 && (-b - sqrt(disc)) > 1e-4) {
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
#endif

static uint64_t bench_raytrace_optimized(void) {
#ifdef __x86_64__
    Sphere spheres[RT_SPHERES];
    rt_init_spheres(spheres);
    double sx[8], sy[8], sz[8], sr2[8], sinvr[8], salb[8];
    double ocx0[8], ocy0[8], ocz0[8], c0[8];
    const double camy = bench_black_box_f64(0.35);
    for (int i = 0; i < 8; i++) {
        sx[i] = spheres[i].c.x; sy[i] = spheres[i].c.y; sz[i] = spheres[i].c.z;
        sr2[i] = spheres[i].r * spheres[i].r;
        sinvr[i] = 1.0 / spheres[i].r;
        salb[i] = spheres[i].albedo;
        ocx0[i] = -sx[i]; ocy0[i] = camy - sy[i]; ocz0[i] = -sz[i];
        c0[i] = ocx0[i] * ocx0[i] + ocy0[i] * ocy0[i] + ocz0[i] * ocz0[i] - sr2[i];
    }
    double lnorm = 1.0 / sqrt(0.6 * 0.6 + 0.8 * 0.8 + 0.5 * 0.5);
    double lx = 0.6 * lnorm, ly = 0.8 * lnorm, lz = 0.5 * lnorm;
    const __m256d vlx = _mm256_set1_pd(lx);
    const __m256d vly = _mm256_set1_pd(ly);
    const __m256d vlz = _mm256_set1_pd(lz);
    const __m256d vzero = _mm256_setzero_pd();
    const __m256d vone = _mm256_set1_pd(1.0);
    const __m256d veps = _mm256_set1_pd(1e-4);
    const __m256d vinf = _mm256_set1_pd(1e9);
    const __m256d vcamy = _mm256_set1_pd(camy);
    const double du = 1.2 / 128.0;
    const double u_start = (0.5 / 128.0 - 0.5) * 1.2;
    const __m256d vu_init = _mm256_set_pd(u_start + 3.0 * du, u_start + 2.0 * du, u_start + du, u_start);
    const __m256d v4du = _mm256_set1_pd(4.0 * du);

    uint64_t checksum = 0;
    for (int py = 0; py < RT_H; py++) {
        double v = (0.5 - ((double)py + 0.5) / (double)RT_H) * 1.2;
        __m256d vv = _mm256_set1_pd(v);
        __m256d vv2p1 = _mm256_set1_pd(v * v + 1.0);
        __m256d vu = vu_init;
        for (int px = 0; px < RT_W; px += 4) {
            __m256d vinv_l = _mm256_div_pd(vone, _mm256_sqrt_pd(_mm256_fmadd_pd(vu, vu, vv2p1)));
            __m256d vdx = _mm256_mul_pd(vu, vinv_l);
            __m256d vdy = _mm256_mul_pd(vv, vinv_l);
            __m256d vdz = _mm256_sub_pd(vzero, vinv_l);

            __m256d vbest = vinf;
            int h0 = -1, h1 = -1, h2 = -1, h3 = -1;
            for (int s = 0; s < 8; s++) {
                __m256d vb = _mm256_fmadd_pd(_mm256_set1_pd(ocx0[s]), vdx,
                             _mm256_fmadd_pd(_mm256_set1_pd(ocy0[s]), vdy,
                                             _mm256_mul_pd(_mm256_set1_pd(ocz0[s]), vdz)));
                __m256d vd = _mm256_fmsub_pd(vb, vb, _mm256_set1_pd(c0[s]));
                __m256d valid_v = _mm256_and_pd(_mm256_cmp_pd(vb, vzero, _CMP_LT_OQ),
                                                _mm256_cmp_pd(vzero, vd, _CMP_LT_OQ));
                if (_mm256_movemask_pd(valid_v) != 0) {
                    __m256d vt = _mm256_sub_pd(_mm256_sub_pd(vzero, vb), _mm256_sqrt_pd(vd));
                    __m256d better_v = _mm256_and_pd(valid_v,
                                       _mm256_and_pd(_mm256_cmp_pd(veps, vt, _CMP_LT_OQ),
                                                     _mm256_cmp_pd(vt, vbest, _CMP_LT_OQ)));
                    int bm = _mm256_movemask_pd(better_v);
                    if (bm != 0) {
                        vbest = _mm256_blendv_pd(vbest, vt, better_v);
                        if (bm & 1) h0 = s;
                        if (bm & 2) h1 = s;
                        if (bm & 4) h2 = s;
                        if (bm & 8) h3 = s;
                    }
                }
            }

            if (h0 < 0 && h1 < 0 && h2 < 0 && h3 < 0) {
                __m256d vlum = _mm256_fmadd_pd(_mm256_set1_pd(0.2), _mm256_add_pd(vdy, _mm256_set1_pd(0.5)), _mm256_set1_pd(0.1));
                vlum = _mm256_min_pd(vone, _mm256_max_pd(vzero, vlum));
                __m256d v255 = _mm256_mul_pd(vlum, _mm256_set1_pd(255.0));
                double vals[4];
                _mm256_storeu_pd(vals, v255);
                checksum += (uint64_t)llround(vals[0]) + (uint64_t)llround(vals[1])
                          + (uint64_t)llround(vals[2]) + (uint64_t)llround(vals[3]);
            } else if (h0 >= 0 && h0 == h1 && h0 == h2 && h0 == h3) {
                __m256d vpxh = _mm256_mul_pd(vdx, vbest);
                __m256d vpyh = _mm256_fmadd_pd(vdy, vbest, vcamy);
                __m256d vpzh = _mm256_mul_pd(vdz, vbest);
                __m256d vhir = _mm256_set1_pd(sinvr[h0]);
                __m256d vnx = _mm256_mul_pd(_mm256_sub_pd(vpxh, _mm256_set1_pd(sx[h0])), vhir);
                __m256d vny = _mm256_mul_pd(_mm256_sub_pd(vpyh, _mm256_set1_pd(sy[h0])), vhir);
                __m256d vnz = _mm256_mul_pd(_mm256_sub_pd(vpzh, _mm256_set1_pd(sz[h0])), vhir);
                __m256d raw_ndl = _mm256_fmadd_pd(vnx, vlx, _mm256_fmadd_pd(vny, vly, _mm256_mul_pd(vnz, vlz)));
                __m256d pos_v = _mm256_cmp_pd(vzero, raw_ndl, _CMP_LT_OQ);
                __m256d vndl = _mm256_and_pd(pos_v, raw_ndl);
                int active = _mm256_movemask_pd(pos_v);
                if (active != 0) {
                    __m256d vox = _mm256_fmadd_pd(vnx, veps, vpxh);
                    __m256d voy = _mm256_fmadd_pd(vny, veps, vpyh);
                    __m256d voz = _mm256_fmadd_pd(vnz, veps, vpzh);
                    for (int j = 0; j < 8 && active != 0; j++) {
                        __m256d sox = _mm256_sub_pd(vox, _mm256_set1_pd(sx[j]));
                        __m256d soy = _mm256_sub_pd(voy, _mm256_set1_pd(sy[j]));
                        __m256d soz = _mm256_sub_pd(voz, _mm256_set1_pd(sz[j]));
                        __m256d sb = _mm256_fmadd_pd(sox, vlx, _mm256_fmadd_pd(soy, vly, _mm256_mul_pd(soz, vlz)));
                        __m256d sc = _mm256_sub_pd(_mm256_fmadd_pd(sox, sox, _mm256_fmadd_pd(soy, soy, _mm256_mul_pd(soz, soz))),
                                                   _mm256_set1_pd(sr2[j]));
                        __m256d sd = _mm256_fmsub_pd(sb, sb, sc);
                        __m256d sm_v = _mm256_and_pd(_mm256_cmp_pd(sb, vzero, _CMP_LT_OQ),
                                                     _mm256_cmp_pd(vzero, sd, _CMP_LT_OQ));
                        if ((_mm256_movemask_pd(sm_v) & active) != 0) {
                            __m256d st = _mm256_sub_pd(_mm256_sub_pd(vzero, sb), _mm256_sqrt_pd(sd));
                            __m256d hit_v = _mm256_and_pd(sm_v, _mm256_cmp_pd(veps, st, _CMP_LT_OQ));
                            int hm = _mm256_movemask_pd(hit_v);
                            if ((hm & active) != 0) {
                                vndl = _mm256_andnot_pd(hit_v, vndl);
                                active &= ~hm;
                            }
                        }
                    }
                }
                __m256d vlum = _mm256_mul_pd(_mm256_set1_pd(salb[h0]),
                                             _mm256_fmadd_pd(_mm256_set1_pd(0.85), vndl, _mm256_set1_pd(0.15)));
                vlum = _mm256_min_pd(vone, _mm256_max_pd(vzero, vlum));
                __m256d v255 = _mm256_mul_pd(vlum, _mm256_set1_pd(255.0));
                double vals[4];
                _mm256_storeu_pd(vals, v255);
                checksum += (uint64_t)llround(vals[0]) + (uint64_t)llround(vals[1])
                          + (uint64_t)llround(vals[2]) + (uint64_t)llround(vals[3]);
            } else {
                double adx[4], ady[4], adz[4], abest[4];
                _mm256_storeu_pd(adx, vdx);
                _mm256_storeu_pd(ady, vdy);
                _mm256_storeu_pd(adz, vdz);
                _mm256_storeu_pd(abest, vbest);
                checksum += rt_shade_one(adx[0], ady[0], adz[0], abest[0], h0, camy, sx, sy, sz, sr2, sinvr, salb, lx, ly, lz)
                          + rt_shade_one(adx[1], ady[1], adz[1], abest[1], h1, camy, sx, sy, sz, sr2, sinvr, salb, lx, ly, lz)
                          + rt_shade_one(adx[2], ady[2], adz[2], abest[2], h2, camy, sx, sy, sz, sr2, sinvr, salb, lx, ly, lz)
                          + rt_shade_one(adx[3], ady[3], adz[3], abest[3], h3, camy, sx, sy, sz, sr2, sinvr, salb, lx, ly, lz);
            }
            vu = _mm256_add_pd(vu, v4du);
        }
    }
    return checksum;
#else
    return bench_raytrace_idiomatic();
#endif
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

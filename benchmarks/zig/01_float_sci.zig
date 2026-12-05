const std = @import("std");
const common = @import("bench_common.zig");

const F64x4 = @Vector(4, f64);
const U64x4 = @Vector(4, u64);
const I64x4 = @Vector(4, i64);
const Bool4 = @Vector(4, bool);

inline fn hsum4(v: F64x4) f64 {
    return (v[0] + v[1]) + (v[2] + v[3]);
}

inline fn movemask4(m: Bool4) u4 {
    return @bitCast(m);
}

// ============================================================================
// 1. N-Body (5-body solar system, 50,000 steps)
// ============================================================================
const NBODY_PI: f64 = 3.14159265358979323846;
const NBODY_SOLAR_MASS: f64 = 4.0 * NBODY_PI * NBODY_PI;
const NBODY_DAYS_PER_YEAR: f64 = 365.24;
const NBODY_STEPS: usize = 50_000;

const Body = struct {
    x: f64,
    y: f64,
    z: f64,
    vx: f64,
    vy: f64,
    vz: f64,
    mass: f64,
};

fn nbodyInit() [5]Body {
    var b = [5]Body{
        .{ .x = 0.0, .y = 0.0, .z = 0.0, .vx = 0.0, .vy = 0.0, .vz = 0.0, .mass = NBODY_SOLAR_MASS },
        .{
            .x = 4.84143144246472090e+00,
            .y = -1.16032004402742839e+00,
            .z = -1.03622044471123109e-01,
            .vx = 1.66007664274403694e-03 * NBODY_DAYS_PER_YEAR,
            .vy = 7.69901118419740425e-03 * NBODY_DAYS_PER_YEAR,
            .vz = -6.90460016972063023e-05 * NBODY_DAYS_PER_YEAR,
            .mass = 9.54791938424326609e-04 * NBODY_SOLAR_MASS,
        },
        .{
            .x = 8.34336671824457987e+00,
            .y = 4.12479856412430479e+00,
            .z = -4.03523417114321381e-01,
            .vx = -2.76742510726862411e-03 * NBODY_DAYS_PER_YEAR,
            .vy = 4.99852801234917238e-03 * NBODY_DAYS_PER_YEAR,
            .vz = 2.30417297573763929e-05 * NBODY_DAYS_PER_YEAR,
            .mass = 2.85885980666130812e-04 * NBODY_SOLAR_MASS,
        },
        .{
            .x = 1.28943695621391310e+01,
            .y = -1.51111514016986312e+01,
            .z = -2.23307578892655734e-01,
            .vx = 2.96460137564761618e-03 * NBODY_DAYS_PER_YEAR,
            .vy = 2.37847173959480950e-03 * NBODY_DAYS_PER_YEAR,
            .vz = -2.96589568540237556e-05 * NBODY_DAYS_PER_YEAR,
            .mass = 4.36624404335156298e-05 * NBODY_SOLAR_MASS,
        },
        .{
            .x = 1.53796971148509165e+01,
            .y = -2.59193146099879641e+01,
            .z = 1.79258772950371181e-01,
            .vx = 2.68067772490389322e-03 * NBODY_DAYS_PER_YEAR,
            .vy = 1.62824170038242295e-03 * NBODY_DAYS_PER_YEAR,
            .vz = -9.51592254519715870e-05 * NBODY_DAYS_PER_YEAR,
            .mass = 5.15138902046611451e-05 * NBODY_SOLAR_MASS,
        },
    };
    var px: f64 = 0.0;
    var py: f64 = 0.0;
    var pz: f64 = 0.0;
    for (b) |body| {
        px += body.vx * body.mass;
        py += body.vy * body.mass;
        pz += body.vz * body.mass;
    }
    b[0].vx = -px / NBODY_SOLAR_MASS;
    b[0].vy = -py / NBODY_SOLAR_MASS;
    b[0].vz = -pz / NBODY_SOLAR_MASS;
    return b;
}

fn nbodyEnergy(b: *const [5]Body) f64 {
    var e: f64 = 0.0;
    for (0..5) |i| {
        e += 0.5 * b[i].mass * (b[i].vx * b[i].vx + b[i].vy * b[i].vy + b[i].vz * b[i].vz);
        for (i + 1..5) |j| {
            const dx = b[i].x - b[j].x;
            const dy = b[i].y - b[j].y;
            const dz = b[i].z - b[j].z;
            const dist = @sqrt(dx * dx + dy * dy + dz * dz);
            e -= (b[i].mass * b[j].mass) / dist;
        }
    }
    return e;
}

fn benchNbodyIdiomatic() u64 {
    var b = nbodyInit();
    const dt = common.blackBoxF64(0.01);
    for (0..NBODY_STEPS) |_| {
        for (0..5) |i| {
            for (i + 1..5) |j| {
                const dx = b[i].x - b[j].x;
                const dy = b[i].y - b[j].y;
                const dz = b[i].z - b[j].z;
                const d2 = dx * dx + dy * dy + dz * dz;
                const dist = @sqrt(d2);
                const mag = dt / (d2 * dist);
                const mi = b[i].mass * mag;
                const mj = b[j].mass * mag;
                b[i].vx -= dx * mj;
                b[i].vy -= dy * mj;
                b[i].vz -= dz * mj;
                b[j].vx += dx * mi;
                b[j].vy += dy * mi;
                b[j].vz += dz * mi;
            }
        }
        for (&b) |*body| {
            body.x += dt * body.vx;
            body.y += dt * body.vy;
            body.z += dt * body.vz;
        }
    }
    const e = nbodyEnergy(&b);
    return @intFromFloat(@round(@abs(e) * 100_000_000.0));
}

fn benchNbodyOptimized() u64 {
    var b = nbodyInit();
    const dt = common.blackBoxF64(0.01);
    const vdt: F64x4 = @splat(dt);
    const sm = b[0].mass;
    const vsm: F64x4 = @splat(sm);
    const pm = F64x4{ b[1].mass, b[2].mass, b[3].mass, b[4].mass };
    const pm1 = @shuffle(f64, pm, undefined, [4]i32{ 1, 2, 3, 0 });
    const pm2 = @shuffle(f64, pm, undefined, [4]i32{ 2, 3, 0, 1 });

    var sx = b[0].x;
    var sy = b[0].y;
    var sz = b[0].z;
    var svx = b[0].vx;
    var svy = b[0].vy;
    var svz = b[0].vz;
    var px = F64x4{ b[1].x, b[2].x, b[3].x, b[4].x };
    var py = F64x4{ b[1].y, b[2].y, b[3].y, b[4].y };
    var pz = F64x4{ b[1].z, b[2].z, b[3].z, b[4].z };
    var pvx = F64x4{ b[1].vx, b[2].vx, b[3].vx, b[4].vx };
    var pvy = F64x4{ b[1].vy, b[2].vy, b[3].vy, b[4].vy };
    var pvz = F64x4{ b[1].vz, b[2].vz, b[3].vz, b[4].vz };

    for (0..NBODY_STEPS) |_| {
        // Batch 0: Sun (0) vs planets (1,2,3,4)
        const dx0 = @as(F64x4, @splat(sx)) - px;
        const dy0 = @as(F64x4, @splat(sy)) - py;
        const dz0 = @as(F64x4, @splat(sz)) - pz;
        const d2_0 = @mulAdd(F64x4, dx0, dx0, @mulAdd(F64x4, dy0, dy0, dz0 * dz0));
        const mag0 = vdt / (d2_0 * @sqrt(d2_0));
        const smag0 = pm * mag0;
        const pmag0 = vsm * mag0;
        svx -= hsum4(dx0 * smag0);
        svy -= hsum4(dy0 * smag0);
        svz -= hsum4(dz0 * smag0);
        pvx = @mulAdd(F64x4, dx0, pmag0, pvx);
        pvy = @mulAdd(F64x4, dy0, pmag0, pvy);
        pvz = @mulAdd(F64x4, dz0, pmag0, pvz);

        // Batch 1: planets (1,2,3,4) vs rot1 (2,3,4,1)
        const dx1 = px - @shuffle(f64, px, undefined, [4]i32{ 1, 2, 3, 0 });
        const dy1 = py - @shuffle(f64, py, undefined, [4]i32{ 1, 2, 3, 0 });
        const dz1 = pz - @shuffle(f64, pz, undefined, [4]i32{ 1, 2, 3, 0 });
        const d2_1 = @mulAdd(F64x4, dx1, dx1, @mulAdd(F64x4, dy1, dy1, dz1 * dz1));
        const mag1 = vdt / (d2_1 * @sqrt(d2_1));
        const f1a = pm1 * mag1;
        const f1b = pm * mag1;
        pvx = @mulAdd(F64x4, -dx1, f1a, pvx);
        pvy = @mulAdd(F64x4, -dy1, f1a, pvy);
        pvz = @mulAdd(F64x4, -dz1, f1a, pvz);
        pvx += @shuffle(f64, dx1 * f1b, undefined, [4]i32{ 3, 0, 1, 2 });
        pvy += @shuffle(f64, dy1 * f1b, undefined, [4]i32{ 3, 0, 1, 2 });
        pvz += @shuffle(f64, dz1 * f1b, undefined, [4]i32{ 3, 0, 1, 2 });

        // Batch 2: planets (1,2,3,4) vs rot2 (3,4,1,2)
        const dx2 = px - @shuffle(f64, px, undefined, [4]i32{ 2, 3, 0, 1 });
        const dy2 = py - @shuffle(f64, py, undefined, [4]i32{ 2, 3, 0, 1 });
        const dz2 = pz - @shuffle(f64, pz, undefined, [4]i32{ 2, 3, 0, 1 });
        const d2_2 = @mulAdd(F64x4, dx2, dx2, @mulAdd(F64x4, dy2, dy2, dz2 * dz2));
        const mag2 = vdt / (d2_2 * @sqrt(d2_2));
        const f2 = pm2 * mag2;
        pvx = @mulAdd(F64x4, -dx2, f2, pvx);
        pvy = @mulAdd(F64x4, -dy2, f2, pvy);
        pvz = @mulAdd(F64x4, -dz2, f2, pvz);

        // Advance positions
        sx += dt * svx;
        sy += dt * svy;
        sz += dt * svz;
        px = @mulAdd(F64x4, vdt, pvx, px);
        py = @mulAdd(F64x4, vdt, pvy, py);
        pz = @mulAdd(F64x4, vdt, pvz, pz);
    }

    b[0].x = sx;
    b[0].y = sy;
    b[0].z = sz;
    b[0].vx = svx;
    b[0].vy = svy;
    b[0].vz = svz;
    const tx: [4]f64 = px;
    const ty: [4]f64 = py;
    const tz: [4]f64 = pz;
    const tvx: [4]f64 = pvx;
    const tvy: [4]f64 = pvy;
    const tvz: [4]f64 = pvz;
    for (0..4) |i| {
        b[i + 1].x = tx[i];
        b[i + 1].y = ty[i];
        b[i + 1].z = tz[i];
        b[i + 1].vx = tvx[i];
        b[i + 1].vy = tvy[i];
        b[i + 1].vz = tvz[i];
    }
    const e = nbodyEnergy(&b);
    return @intFromFloat(@round(@abs(e) * 100_000_000.0));
}

// ============================================================================
// 2. Mandelbrot (256x256, max_iter=256)
// ============================================================================
const MANDEL_W: usize = 256;
const MANDEL_H: usize = 256;
const MANDEL_MAX: usize = 256;

fn benchMandelbrotIdiomatic() u64 {
    var total: u64 = 0;
    const x0 = common.blackBoxF64(-2.0);
    const y0: f64 = -1.25;
    const dx: f64 = 2.5 / @as(f64, @floatFromInt(MANDEL_W));
    const dy: f64 = 2.5 / @as(f64, @floatFromInt(MANDEL_H));
    for (0..MANDEL_H) |py| {
        const cy = y0 + @as(f64, @floatFromInt(py)) * dy;
        for (0..MANDEL_W) |px| {
            const cx = x0 + @as(f64, @floatFromInt(px)) * dx;
            var zr: f64 = 0.0;
            var zi: f64 = 0.0;
            var iter: usize = 0;
            while (iter < MANDEL_MAX) : (iter += 1) {
                const zr2 = zr * zr;
                const zi2 = zi * zi;
                if (zr2 + zi2 > 4.0) break;
                zi = 2.0 * zr * zi + cy;
                zr = zr2 - zi2 + cx;
            }
            total += @intCast(iter);
        }
    }
    return total;
}

inline fn mandelInBulb(cx: f64, cy2: f64) bool {
    const xm = cx - 0.25;
    const q = xm * xm + cy2;
    const xp = cx + 1.0;
    return (q * (q + xm) <= 0.25 * cy2) or (xp * xp + cy2 <= 0.0625);
}

inline fn mandelScalar(cx: f64, cy: f64) u64 {
    var zr: f64 = 0.0;
    var zi: f64 = 0.0;
    for (0..MANDEL_MAX) |iter| {
        const zr2 = zr * zr;
        const zi2 = zi * zi;
        if (zr2 + zi2 > 4.0) return @intCast(iter);
        zi = 2.0 * zr * zi + cy;
        zr = zr2 - zi2 + cx;
    }
    return MANDEL_MAX;
}

inline fn mandelVec4(cx0: f64, dx: f64, cy: f64) u64 {
    const vcx = F64x4{ cx0, cx0 + dx, cx0 + 2.0 * dx, cx0 + 3.0 * dx };
    const vcy: F64x4 = @splat(cy);
    const v4: F64x4 = @splat(4.0);
    const vones: U64x4 = @splat(1);
    const vzeros: U64x4 = @splat(0);
    var alive: Bool4 = @splat(true);
    var vcounts: U64x4 = @splat(0);
    var vzr: F64x4 = @splat(0.0);
    var vzi: F64x4 = @splat(0.0);
    for (0..MANDEL_MAX) |_| {
        const vzr2 = vzr * vzr;
        const vzi2 = vzi * vzi;
        const vmag = vzr2 + vzi2;
        const le4 = vmag <= v4;
        alive = @select(bool, alive, le4, @as(Bool4, @splat(false)));
        if (movemask4(alive) == 0) break;
        vcounts += @select(u64, alive, vones, vzeros);
        vzi = @mulAdd(F64x4, vzr + vzr, vzi, vcy);
        vzr = (vzr2 - vzi2) + vcx;
    }
    const c: [4]u64 = vcounts;
    return c[0] + c[1] + c[2] + c[3];
}

fn mandelRowOpt(cy: f64, x0: f64, dx: f64) u64 {
    const cy2 = cy * cy;
    var row_sum: u64 = 0;
    var px: usize = 0;
    while (px < MANDEL_W) : (px += 4) {
        const cx0 = x0 + @as(f64, @floatFromInt(px)) * dx;
        const in0 = mandelInBulb(cx0, cy2);
        const in1 = mandelInBulb(cx0 + dx, cy2);
        const in2 = mandelInBulb(cx0 + 2.0 * dx, cy2);
        const in3 = mandelInBulb(cx0 + 3.0 * dx, cy2);
        if (in0 and in1 and in2 and in3) {
            row_sum += 1024;
        } else if (!in0 and !in1 and !in2 and !in3) {
            row_sum += mandelVec4(cx0, dx, cy);
        } else {
            row_sum += if (in0) 256 else mandelScalar(cx0, cy);
            row_sum += if (in1) 256 else mandelScalar(cx0 + dx, cy);
            row_sum += if (in2) 256 else mandelScalar(cx0 + 2.0 * dx, cy);
            row_sum += if (in3) 256 else mandelScalar(cx0 + 3.0 * dx, cy);
        }
    }
    return row_sum;
}

fn benchMandelbrotOptimized() u64 {
    const x0 = common.blackBoxF64(-2.0);
    const y0: f64 = -1.25;
    const dx: f64 = 2.5 / @as(f64, @floatFromInt(MANDEL_W));
    const dy: f64 = 2.5 / @as(f64, @floatFromInt(MANDEL_H));
    var total = mandelRowOpt(y0, x0, dx) + mandelRowOpt(0.0, x0, dx);
    for (1..128) |py| {
        const cy = y0 + @as(f64, @floatFromInt(py)) * dy;
        total += mandelRowOpt(cy, x0, dx) << 1;
    }
    return total;
}

// ============================================================================
// 3. Dense Matrix Multiplication (128x128 f64)
// ============================================================================
const MAT_N: usize = 128;

var g_mat_a: [MAT_N * MAT_N]f64 = undefined;
var g_mat_b: [MAT_N * MAT_N]f64 = undefined;
var g_mat_c: [MAT_N * MAT_N]f64 = undefined;

fn matmulInit() void {
    for (0..MAT_N) |i| {
        for (0..MAT_N) |j| {
            g_mat_a[i * MAT_N + j] = @as(f64, @floatFromInt((i * 131 + j * 17) & 63)) * 0.015625;
            g_mat_b[i * MAT_N + j] = @as(f64, @floatFromInt((i * 29 + j * 97) & 63)) * 0.015625;
            g_mat_c[i * MAT_N + j] = 0.0;
        }
    }
}

fn benchMatmulIdiomatic() u64 {
    for (0..MAT_N) |i| {
        for (0..MAT_N) |j| {
            var sum: f64 = 0.0;
            for (0..MAT_N) |k| {
                sum += g_mat_a[i * MAT_N + k] * g_mat_b[k * MAT_N + j];
            }
            g_mat_c[i * MAT_N + j] = sum;
        }
    }
    var total: f64 = 0.0;
    for (g_mat_c) |val| total += val;
    return @intFromFloat(@round(total * 4096.0));
}

fn benchMatmulOptimized() u64 {
    var i: usize = 0;
    while (i < MAT_N) : (i += 4) {
        const r0 = (i + 0) * MAT_N;
        const r1 = (i + 1) * MAT_N;
        const r2 = (i + 2) * MAT_N;
        const r3 = (i + 3) * MAT_N;
        var j: usize = 0;
        while (j < MAT_N) : (j += 8) {
            var c00: F64x4 = @splat(0.0);
            var c01: F64x4 = @splat(0.0);
            var c10: F64x4 = @splat(0.0);
            var c11: F64x4 = @splat(0.0);
            var c20: F64x4 = @splat(0.0);
            var c21: F64x4 = @splat(0.0);
            var c30: F64x4 = @splat(0.0);
            var c31: F64x4 = @splat(0.0);
            for (0..MAT_N) |k| {
                const bk = k * MAT_N + j;
                const b0: F64x4 = g_mat_b[bk..][0..4].*;
                const b1: F64x4 = g_mat_b[bk + 4 ..][0..4].*;
                const a0: F64x4 = @splat(g_mat_a[r0 + k]);
                c00 = @mulAdd(F64x4, a0, b0, c00);
                c01 = @mulAdd(F64x4, a0, b1, c01);
                const a1: F64x4 = @splat(g_mat_a[r1 + k]);
                c10 = @mulAdd(F64x4, a1, b0, c10);
                c11 = @mulAdd(F64x4, a1, b1, c11);
                const a2: F64x4 = @splat(g_mat_a[r2 + k]);
                c20 = @mulAdd(F64x4, a2, b0, c20);
                c21 = @mulAdd(F64x4, a2, b1, c21);
                const a3: F64x4 = @splat(g_mat_a[r3 + k]);
                c30 = @mulAdd(F64x4, a3, b0, c30);
                c31 = @mulAdd(F64x4, a3, b1, c31);
            }
            g_mat_c[r0 + j ..][0..4].* = c00;
            g_mat_c[r0 + j + 4 ..][0..4].* = c01;
            g_mat_c[r1 + j ..][0..4].* = c10;
            g_mat_c[r1 + j + 4 ..][0..4].* = c11;
            g_mat_c[r2 + j ..][0..4].* = c20;
            g_mat_c[r2 + j + 4 ..][0..4].* = c21;
            g_mat_c[r3 + j ..][0..4].* = c30;
            g_mat_c[r3 + j + 4 ..][0..4].* = c31;
        }
    }
    var vtot: F64x4 = @splat(0.0);
    var idx: usize = 0;
    while (idx < MAT_N * MAT_N) : (idx += 4) {
        const vc: F64x4 = g_mat_c[idx..][0..4].*;
        vtot += vc;
    }
    return @intFromFloat(@round(hsum4(vtot) * 4096.0));
}

// ============================================================================
// 4. Spectral Norm (N=400, 10 power iterations)
// ============================================================================
const SPEC_N: usize = 400;

inline fn evalA(i: usize, j: usize) f64 {
    const ij = i + j;
    return 1.0 / @as(f64, @floatFromInt((ij * (ij + 1)) / 2 + i + 1));
}

fn benchSpectralIdiomatic() u64 {
    const init_v = common.blackBoxF64(1.0);
    var u: [SPEC_N]f64 = undefined;
    @memset(&u, init_v);
    var v: [SPEC_N]f64 = @splat(0.0);
    var tmp: [SPEC_N]f64 = @splat(0.0);
    for (0..10) |_| {
        for (0..SPEC_N) |i| {
            var s: f64 = 0.0;
            for (0..SPEC_N) |j| s += evalA(i, j) * u[j];
            tmp[i] = s;
        }
        for (0..SPEC_N) |i| {
            var s: f64 = 0.0;
            for (0..SPEC_N) |j| s += evalA(j, i) * tmp[j];
            v[i] = s;
        }
        for (0..SPEC_N) |i| {
            var s: f64 = 0.0;
            for (0..SPEC_N) |j| s += evalA(i, j) * v[j];
            tmp[i] = s;
        }
        for (0..SPEC_N) |i| {
            var s: f64 = 0.0;
            for (0..SPEC_N) |j| s += evalA(j, i) * tmp[j];
            u[i] = s;
        }
    }
    var vbv: f64 = 0.0;
    var vv: f64 = 0.0;
    for (0..SPEC_N) |i| {
        vbv += u[i] * v[i];
        vv += v[i] * v[i];
    }
    return @intFromFloat(@round(@sqrt(vbv / vv) * 1_000_000_000.0));
}

fn specAvOpt(u: *const [SPEC_N]f64, out: *[SPEC_N]f64) void {
    const v16: F64x4 = @splat(16.0);
    const v32: F64x4 = @splat(32.0);
    const v64: F64x4 = @splat(64.0);
    for (0..SPEC_N) |i| {
        const base = (i * (i + 1)) / 2 + i + 1;
        const s = i + 1;
        var vidx0 = F64x4{
            @floatFromInt(base),
            @floatFromInt(base + s),
            @floatFromInt(base + 2 * s + 1),
            @floatFromInt(base + 3 * s + 3),
        };
        var vinc0 = F64x4{
            @floatFromInt(4 * s + 6),
            @floatFromInt(4 * s + 10),
            @floatFromInt(4 * s + 14),
            @floatFromInt(4 * s + 18),
        };
        var vidx1 = vidx0 + vinc0;
        var vinc1 = vinc0 + v16;
        vinc0 = vinc0 + vinc1;
        vinc1 = vinc0 + v32;
        var acc0: F64x4 = @splat(0.0);
        var acc1: F64x4 = @splat(0.0);
        var j: usize = 0;
        while (j < SPEC_N) : (j += 8) {
            const vu0: F64x4 = u[j..][0..4].*;
            const vu1: F64x4 = u[j + 4 ..][0..4].*;
            acc0 += vu0 / vidx0;
            acc1 += vu1 / vidx1;
            vidx0 += vinc0;
            vidx1 += vinc1;
            vinc0 += v64;
            vinc1 += v64;
        }
        out[i] = hsum4(acc0 + acc1);
    }
}

fn specAtvOpt(u: *const [SPEC_N]f64, out: *[SPEC_N]f64) void {
    const v16: F64x4 = @splat(16.0);
    const v32: F64x4 = @splat(32.0);
    const v64: F64x4 = @splat(64.0);
    for (0..SPEC_N) |i| {
        const base = (i * (i + 1)) / 2 + 1;
        const s = i + 2;
        var vidx0 = F64x4{
            @floatFromInt(base),
            @floatFromInt(base + s),
            @floatFromInt(base + 2 * s + 1),
            @floatFromInt(base + 3 * s + 3),
        };
        var vinc0 = F64x4{
            @floatFromInt(4 * s + 6),
            @floatFromInt(4 * s + 10),
            @floatFromInt(4 * s + 14),
            @floatFromInt(4 * s + 18),
        };
        var vidx1 = vidx0 + vinc0;
        var vinc1 = vinc0 + v16;
        vinc0 = vinc0 + vinc1;
        vinc1 = vinc0 + v32;
        var acc0: F64x4 = @splat(0.0);
        var acc1: F64x4 = @splat(0.0);
        var j: usize = 0;
        while (j < SPEC_N) : (j += 8) {
            const vu0: F64x4 = u[j..][0..4].*;
            const vu1: F64x4 = u[j + 4 ..][0..4].*;
            acc0 += vu0 / vidx0;
            acc1 += vu1 / vidx1;
            vidx0 += vinc0;
            vidx1 += vinc1;
            vinc0 += v64;
            vinc1 += v64;
        }
        out[i] = hsum4(acc0 + acc1);
    }
}

fn benchSpectralOptimized() u64 {
    const init_v = common.blackBoxF64(1.0);
    var u: [SPEC_N]f64 = undefined;
    @memset(&u, init_v);
    var v: [SPEC_N]f64 = @splat(0.0);
    var tmp: [SPEC_N]f64 = @splat(0.0);
    for (0..10) |_| {
        specAvOpt(&u, &tmp);
        specAtvOpt(&tmp, &v);
        specAvOpt(&v, &tmp);
        specAtvOpt(&tmp, &u);
    }
    var vbv: f64 = 0.0;
    var vv: f64 = 0.0;
    for (0..SPEC_N) |i| {
        vbv += u[i] * v[i];
        vv += v[i] * v[i];
    }
    return @intFromFloat(@round(@sqrt(vbv / vv) * 1_000_000_000.0));
}

// ============================================================================
// 5. Raytrace Spheres (128x128, 8 spheres, diffuse + shadow ray)
// ============================================================================
const RT_W: usize = 128;
const RT_H: usize = 128;

const Vec3 = struct {
    x: f64,
    y: f64,
    z: f64,

    inline fn sub(self: Vec3, o: Vec3) Vec3 {
        return .{ .x = self.x - o.x, .y = self.y - o.y, .z = self.z - o.z };
    }
    inline fn add(self: Vec3, o: Vec3) Vec3 {
        return .{ .x = self.x + o.x, .y = self.y + o.y, .z = self.z + o.z };
    }
    inline fn scale(self: Vec3, s: f64) Vec3 {
        return .{ .x = self.x * s, .y = self.y * s, .z = self.z * s };
    }
    inline fn dot(self: Vec3, o: Vec3) f64 {
        return self.x * o.x + self.y * o.y + self.z * o.z;
    }
    inline fn norm(self: Vec3) Vec3 {
        return self.scale(1.0 / @sqrt(self.dot(self)));
    }
};

const Sphere = struct {
    c: Vec3,
    r: f64,
    albedo: f64,
};

fn rtSpheres() [8]Sphere {
    return .{
        .{ .c = .{ .x = 0.0, .y = -100.5, .z = -3.0 }, .r = 100.0, .albedo = 0.5 },
        .{ .c = .{ .x = 0.0, .y = 0.0, .z = -3.0 }, .r = 0.5, .albedo = 0.9 },
        .{ .c = .{ .x = -1.1, .y = 0.1, .z = -2.8 }, .r = 0.5, .albedo = 0.8 },
        .{ .c = .{ .x = 1.1, .y = 0.1, .z = -2.8 }, .r = 0.5, .albedo = 0.7 },
        .{ .c = .{ .x = -0.6, .y = 0.6, .z = -3.8 }, .r = 0.4, .albedo = 0.85 },
        .{ .c = .{ .x = 0.6, .y = 0.6, .z = -3.8 }, .r = 0.4, .albedo = 0.75 },
        .{ .c = .{ .x = 0.0, .y = 1.2, .z = -4.5 }, .r = 0.55, .albedo = 0.95 },
        .{ .c = .{ .x = 0.2, .y = -0.25, .z = -2.0 }, .r = 0.25, .albedo = 0.65 },
    };
}

inline fn rtClampByte(lum: f64) u64 {
    const cl = @min(1.0, @max(0.0, lum));
    return @intFromFloat(@round(cl * 255.0));
}

fn benchRaytraceIdiomatic() u64 {
    const spheres = rtSpheres();
    const light_dir = (Vec3{ .x = 0.6, .y = 0.8, .z = 0.5 }).norm();
    const cam = Vec3{ .x = 0.0, .y = common.blackBoxF64(0.35), .z = 0.0 };
    var checksum: u64 = 0;

    for (0..RT_H) |py| {
        const v = (0.5 - (@as(f64, @floatFromInt(py)) + 0.5) / @as(f64, @floatFromInt(RT_H))) * 1.2;
        for (0..RT_W) |px| {
            const u = ((@as(f64, @floatFromInt(px)) + 0.5) / @as(f64, @floatFromInt(RT_W)) - 0.5) * 1.2;
            const dir = (Vec3{ .x = u, .y = v, .z = -1.0 }).norm();
            var best_t: f64 = 1e9;
            var hit: ?usize = null;
            for (spheres, 0..) |s, i| {
                const oc = cam.sub(s.c);
                const b = oc.dot(dir);
                const c = oc.dot(oc) - s.r * s.r;
                const disc = b * b - c;
                if (disc > 0.0) {
                    const t = -b - @sqrt(disc);
                    if (t > 1e-4 and t < best_t) {
                        best_t = t;
                        hit = i;
                    }
                }
            }
            const lum: f64 = if (hit) |idx| blk: {
                const p = cam.add(dir.scale(best_t));
                const n = p.sub(spheres[idx].c).norm();
                var ndl = @max(0.0, n.dot(light_dir));
                if (ndl > 0.0) {
                    const orig = p.add(n.scale(1e-4));
                    for (spheres) |s| {
                        const oc = orig.sub(s.c);
                        const b = oc.dot(light_dir);
                        const c = oc.dot(oc) - s.r * s.r;
                        const disc = b * b - c;
                        if (disc > 0.0 and -b - @sqrt(disc) > 1e-4) {
                            ndl = 0.0;
                            break;
                        }
                    }
                }
                break :blk spheres[idx].albedo * (0.15 + 0.85 * ndl);
            } else 0.1 + 0.2 * (dir.y + 0.5);
            checksum += rtClampByte(lum);
        }
    }
    return checksum;
}

inline fn rtShadeOne(
    dx: f64,
    dy: f64,
    dz: f64,
    best_t: f64,
    hit: i32,
    camy: f64,
    sx: *const [8]f64,
    sy: *const [8]f64,
    sz: *const [8]f64,
    sr2: *const [8]f64,
    sinvr: *const [8]f64,
    salb: *const [8]f64,
    lx: f64,
    ly: f64,
    lz: f64,
) u64 {
    if (hit < 0) return rtClampByte(0.1 + 0.2 * (dy + 0.5));
    const h: usize = @intCast(hit);
    const pxh = dx * best_t;
    const pyh = camy + dy * best_t;
    const pzh = dz * best_t;
    const ir = sinvr[h];
    const nx = (pxh - sx[h]) * ir;
    const ny = (pyh - sy[h]) * ir;
    const nz = (pzh - sz[h]) * ir;
    var ndl = nx * lx + ny * ly + nz * lz;
    if (ndl > 0.0) {
        const ox = pxh + nx * 1e-4;
        const oy = pyh + ny * 1e-4;
        const oz = pzh + nz * 1e-4;
        for (0..8) |j| {
            const ocx = ox - sx[j];
            const ocy = oy - sy[j];
            const ocz = oz - sz[j];
            const b = ocx * lx + ocy * ly + ocz * lz;
            if (b < 0.0) {
                const c = ocx * ocx + ocy * ocy + ocz * ocz - sr2[j];
                const disc = b * b - c;
                if (disc > 0.0 and (-b - @sqrt(disc)) > 1e-4) {
                    ndl = 0.0;
                    break;
                }
            }
        }
    } else {
        ndl = 0.0;
    }
    return rtClampByte(salb[h] * (0.15 + 0.85 * ndl));
}

fn benchRaytraceOptimized() u64 {
    const spheres = rtSpheres();
    var sx: [8]f64 = undefined;
    var sy: [8]f64 = undefined;
    var sz: [8]f64 = undefined;
    var sr2: [8]f64 = undefined;
    var sinvr: [8]f64 = undefined;
    var salb: [8]f64 = undefined;
    var ocx0: [8]f64 = undefined;
    var ocy0: [8]f64 = undefined;
    var ocz0: [8]f64 = undefined;
    var c0: [8]f64 = undefined;
    const camy = common.blackBoxF64(0.35);
    for (0..8) |i| {
        sx[i] = spheres[i].c.x;
        sy[i] = spheres[i].c.y;
        sz[i] = spheres[i].c.z;
        sr2[i] = spheres[i].r * spheres[i].r;
        sinvr[i] = 1.0 / spheres[i].r;
        salb[i] = spheres[i].albedo;
        ocx0[i] = -sx[i];
        ocy0[i] = camy - sy[i];
        ocz0[i] = -sz[i];
        c0[i] = ocx0[i] * ocx0[i] + ocy0[i] * ocy0[i] + ocz0[i] * ocz0[i] - sr2[i];
    }
    const lnorm = 1.0 / @sqrt(0.6 * 0.6 + 0.8 * 0.8 + 0.5 * 0.5);
    const lx = 0.6 * lnorm;
    const ly = 0.8 * lnorm;
    const lz = 0.5 * lnorm;
    const vlx: F64x4 = @splat(lx);
    const vly: F64x4 = @splat(ly);
    const vlz: F64x4 = @splat(lz);
    const vzero: F64x4 = @splat(0.0);
    const vone: F64x4 = @splat(1.0);
    const veps: F64x4 = @splat(1e-4);
    const vinf: F64x4 = @splat(1e9);
    const vcamy: F64x4 = @splat(camy);
    const du: f64 = 1.2 / 128.0;
    const u_start: f64 = (0.5 / 128.0 - 0.5) * 1.2;
    const vu_init = F64x4{ u_start, u_start + du, u_start + 2.0 * du, u_start + 3.0 * du };
    const v4du: F64x4 = @splat(4.0 * du);

    var checksum: u64 = 0;
    for (0..RT_H) |py| {
        const v = (0.5 - (@as(f64, @floatFromInt(py)) + 0.5) / @as(f64, @floatFromInt(RT_H))) * 1.2;
        const vv: F64x4 = @splat(v);
        const vv2p1: F64x4 = @splat(v * v + 1.0);
        var vu = vu_init;
        var px: usize = 0;
        while (px < RT_W) : (px += 4) {
            const vinv_l = vone / @sqrt(@mulAdd(F64x4, vu, vu, vv2p1));
            const vdx = vu * vinv_l;
            const vdy = vv * vinv_l;
            const vdz = -vinv_l;

            var vbest = vinf;
            var h0: i32 = -1;
            var h1: i32 = -1;
            var h2: i32 = -1;
            var h3: i32 = -1;
            for (0..8) |s| {
                const vb = @mulAdd(F64x4, @as(F64x4, @splat(ocx0[s])), vdx, @mulAdd(F64x4, @as(F64x4, @splat(ocy0[s])), vdy, @as(F64x4, @splat(ocz0[s])) * vdz));
                const vd = @mulAdd(F64x4, vb, vb, @as(F64x4, @splat(-c0[s])));
                const valid_v = @select(bool, vb < vzero, vd > vzero, @as(Bool4, @splat(false)));
                if (movemask4(valid_v) != 0) {
                    const vt = -vb - @sqrt(vd);
                    const in_range = @select(bool, vt > veps, vt < vbest, @as(Bool4, @splat(false)));
                    const better_v = @select(bool, valid_v, in_range, @as(Bool4, @splat(false)));
                    const bm = movemask4(better_v);
                    if (bm != 0) {
                        vbest = @select(f64, better_v, vt, vbest);
                        const si: i32 = @intCast(s);
                        if ((bm & 1) != 0) h0 = si;
                        if ((bm & 2) != 0) h1 = si;
                        if ((bm & 4) != 0) h2 = si;
                        if ((bm & 8) != 0) h3 = si;
                    }
                }
            }

            if (h0 < 0 and h1 < 0 and h2 < 0 and h3 < 0) {
                var vlum = @mulAdd(F64x4, @as(F64x4, @splat(0.2)), vdy + @as(F64x4, @splat(0.5)), @as(F64x4, @splat(0.1)));
                vlum = @min(vone, @max(vzero, vlum));
                const vals: [4]f64 = vlum * @as(F64x4, @splat(255.0));
                checksum += @as(u64, @intFromFloat(@round(vals[0]))) +
                    @as(u64, @intFromFloat(@round(vals[1]))) +
                    @as(u64, @intFromFloat(@round(vals[2]))) +
                    @as(u64, @intFromFloat(@round(vals[3])));
            } else if (h0 >= 0 and h0 == h1 and h0 == h2 and h0 == h3) {
                const hu: usize = @intCast(h0);
                const vpxh = vdx * vbest;
                const vpyh = @mulAdd(F64x4, vdy, vbest, vcamy);
                const vpzh = vdz * vbest;
                const vhir: F64x4 = @splat(sinvr[hu]);
                const vnx = (vpxh - @as(F64x4, @splat(sx[hu]))) * vhir;
                const vny = (vpyh - @as(F64x4, @splat(sy[hu]))) * vhir;
                const vnz = (vpzh - @as(F64x4, @splat(sz[hu]))) * vhir;
                const raw_ndl = @mulAdd(F64x4, vnx, vlx, @mulAdd(F64x4, vny, vly, vnz * vlz));
                const pos_v = raw_ndl > vzero;
                var vndl = @select(f64, pos_v, raw_ndl, vzero);
                var active = movemask4(pos_v);
                if (active != 0) {
                    const vox = @mulAdd(F64x4, vnx, veps, vpxh);
                    const voy = @mulAdd(F64x4, vny, veps, vpyh);
                    const voz = @mulAdd(F64x4, vnz, veps, vpzh);
                    var j: usize = 0;
                    while (j < 8 and active != 0) : (j += 1) {
                        const sox = vox - @as(F64x4, @splat(sx[j]));
                        const soy = voy - @as(F64x4, @splat(sy[j]));
                        const soz = voz - @as(F64x4, @splat(sz[j]));
                        const sb = @mulAdd(F64x4, sox, vlx, @mulAdd(F64x4, soy, vly, soz * vlz));
                        const sc = @mulAdd(F64x4, sox, sox, @mulAdd(F64x4, soy, soy, soz * soz)) - @as(F64x4, @splat(sr2[j]));
                        const sd = @mulAdd(F64x4, sb, sb, -sc);
                        const sm_v = @select(bool, sb < vzero, sd > vzero, @as(Bool4, @splat(false)));
                        if ((movemask4(sm_v) & active) != 0) {
                            const st = -sb - @sqrt(sd);
                            const hit_v = @select(bool, sm_v, st > veps, @as(Bool4, @splat(false)));
                            const hm = movemask4(hit_v);
                            if ((hm & active) != 0) {
                                vndl = @select(f64, hit_v, vzero, vndl);
                                active &= ~hm;
                            }
                        }
                    }
                }
                var vlum = @as(F64x4, @splat(salb[hu])) * @mulAdd(F64x4, @as(F64x4, @splat(0.85)), vndl, @as(F64x4, @splat(0.15)));
                vlum = @min(vone, @max(vzero, vlum));
                const vals: [4]f64 = vlum * @as(F64x4, @splat(255.0));
                checksum += @as(u64, @intFromFloat(@round(vals[0]))) +
                    @as(u64, @intFromFloat(@round(vals[1]))) +
                    @as(u64, @intFromFloat(@round(vals[2]))) +
                    @as(u64, @intFromFloat(@round(vals[3])));
            } else {
                const adx: [4]f64 = vdx;
                const ady: [4]f64 = vdy;
                const adz: [4]f64 = vdz;
                const abest: [4]f64 = vbest;
                checksum += rtShadeOne(adx[0], ady[0], adz[0], abest[0], h0, camy, &sx, &sy, &sz, &sr2, &sinvr, &salb, lx, ly, lz) +
                    rtShadeOne(adx[1], ady[1], adz[1], abest[1], h1, camy, &sx, &sy, &sz, &sr2, &sinvr, &salb, lx, ly, lz) +
                    rtShadeOne(adx[2], ady[2], adz[2], abest[2], h2, camy, &sx, &sy, &sz, &sr2, &sinvr, &salb, lx, ly, lz) +
                    rtShadeOne(adx[3], ady[3], adz[3], abest[3], h3, camy, &sx, &sy, &sz, &sr2, &sinvr, &salb, lx, ly, lz);
            }
            vu += v4du;
        }
    }
    return checksum;
}

pub fn main() void {
    matmulInit();
    common.run("nbody", "idiomatic", benchNbodyIdiomatic, 15_000_000, 15);
    common.run("nbody", "optimized", benchNbodyOptimized, 15_000_000, 15);
    common.run("mandelbrot", "idiomatic", benchMandelbrotIdiomatic, 15_000_000, 15);
    common.run("mandelbrot", "optimized", benchMandelbrotOptimized, 15_000_000, 15);
    common.run("matmul", "idiomatic", benchMatmulIdiomatic, 15_000_000, 15);
    common.run("matmul", "optimized", benchMatmulOptimized, 15_000_000, 15);
    common.run("spectral_norm", "idiomatic", benchSpectralIdiomatic, 15_000_000, 15);
    common.run("spectral_norm", "optimized", benchSpectralOptimized, 15_000_000, 15);
    common.run("raytrace_spheres", "idiomatic", benchRaytraceIdiomatic, 15_000_000, 15);
    common.run("raytrace_spheres", "optimized", benchRaytraceOptimized, 15_000_000, 15);
}

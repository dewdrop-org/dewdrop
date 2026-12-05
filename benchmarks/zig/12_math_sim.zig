const std = @import("std");
const common = @import("bench_common.zig");

// Suite 12: Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters
// 1. bigint_mul   (256x256-limb u32 -> 512-limb product x 32 pairs: schoolbook vs 2-level Karatsuba + 4x delayed-carry 64x64)
// 2. game_of_life (256x256 toroidal grid x 100 gens: byte-per-cell vs 64-bit SWAR full-adder)
// 3. sparse_spmv  (16384x16384 CSR, 16 nnz/row, 20 iters, exact dyadic f64: scalar vs 4-pass SIMD blocked CSR)
// 4. bloom_filter (131072 bits, K=4 double-hash, 16384 inserts + 200000 queries: scalar early-exit vs 4-wide batched branchless)

// ============================================================================
// 1. BigInt Multiplication (256-limb x 256-limb u32 -> 512-limb, 32 pairs)
// ============================================================================
const BIGINT_N: usize = 256;
const BIGINT_OUT: usize = 512;
const BIGINT_PAIRS: usize = 32;

var g_bi_a: [BIGINT_PAIRS * BIGINT_N]u32 = undefined;
var g_bi_b: [BIGINT_PAIRS * BIGINT_N]u32 = undefined;
var g_bi_out: [BIGINT_OUT]u32 = undefined;
var g_bi_sa256: [128]u32 = undefined;
var g_bi_sb256: [128]u32 = undefined;
var g_bi_p256: [256]u32 = undefined;
var g_bi_sa128: [64]u32 = undefined;
var g_bi_sb128: [64]u32 = undefined;
var g_bi_p128: [128]u32 = undefined;
var g_bi_acc: [128]u64 = undefined;

fn bigintInit() void {
    var seed: u64 = 0x123456789abcdef0;
    for (0..BIGINT_PAIRS) |p| {
        const base = p * BIGINT_N;
        for (0..BIGINT_N) |i| {
            const r = common.splitmix64Next(&seed);
            g_bi_a[base + i] = @truncate(r);
            g_bi_b[base + i] = @truncate(r >> 32);
        }
    }
}

fn benchBigintMulIdiomatic() u64 {
    const out = common.allocator.alloc(u32, BIGINT_OUT) catch unreachable;
    defer common.allocator.free(out);
    var chk: u64 = 0;
    for (0..BIGINT_PAIRS) |p| {
        const a = g_bi_a[p * BIGINT_N .. (p + 1) * BIGINT_N];
        const b = g_bi_b[p * BIGINT_N .. (p + 1) * BIGINT_N];
        @memset(out, 0);
        for (0..BIGINT_N) |i| {
            const ai: u64 = a[i];
            var carry: u64 = 0;
            for (0..BIGINT_N) |j| {
                const prod = ai * @as(u64, b[j]) + @as(u64, out[i + j]) + carry;
                out[i + j] = @truncate(prod);
                carry = prod >> 32;
            }
            out[i + BIGINT_N] = @truncate(carry);
        }
        var h: u64 = 0;
        for (0..BIGINT_OUT) |k| {
            h = h *% 6364136223846793005 +% @as(u64, out[k]) +% 1;
        }
        chk ^= h +% @as(u64, p) *% 0x9e3779b97f4a7c15;
    }
    return chk;
}

inline fn bigintMul64Opt(a: [*]const u32, b: [*]const u32, out: [*]u32, acc: *[128]u64) void {
    @memset(acc, 0);
    for (0..64) |i| {
        const ai: u64 = a[i];
        var hi_prev: u64 = 0;
        const row: [*]u64 = @as([*]u64, acc) + i;
        var j: usize = 0;
        while (j < 64) : (j += 4) {
            const p0 = ai * @as(u64, b[j]);
            const p1 = ai * @as(u64, b[j + 1]);
            const p2 = ai * @as(u64, b[j + 2]);
            const p3 = ai * @as(u64, b[j + 3]);
            row[j] += hi_prev + (p0 & 0xFFFFFFFF);
            row[j + 1] += (p0 >> 32) + (p1 & 0xFFFFFFFF);
            row[j + 2] += (p1 >> 32) + (p2 & 0xFFFFFFFF);
            row[j + 3] += (p2 >> 32) + (p3 & 0xFFFFFFFF);
            hi_prev = p3 >> 32;
        }
        row[64] += hi_prev;
    }
    var carry: u64 = 0;
    for (0..128) |k| {
        const s = acc[k] + carry;
        out[k] = @truncate(s);
        carry = s >> 32;
    }
}

inline fn bigintKaratsuba128Opt(
    a: [*]const u32,
    b: [*]const u32,
    out: [*]u32,
    sa: *[64]u32,
    sb: *[64]u32,
    p: *[128]u32,
    acc: *[128]u64,
) void {
    bigintMul64Opt(a, b, out, acc);
    bigintMul64Opt(a + 64, b + 64, out + 128, acc);

    var ca: u64 = 0;
    var cb: u64 = 0;
    for (0..64) |k| {
        const sa_s = @as(u64, a[k]) + @as(u64, a[64 + k]) + ca;
        sa[k] = @truncate(sa_s);
        ca = sa_s >> 32;
        const sb_s = @as(u64, b[k]) + @as(u64, b[64 + k]) + cb;
        sb[k] = @truncate(sb_s);
        cb = sb_s >> 32;
    }

    bigintMul64Opt(sa, sb, p, acc);

    var p_hi: u64 = ca & cb;
    if (ca != 0) {
        var c: u64 = 0;
        for (0..64) |k| {
            const s = @as(u64, p[64 + k]) + @as(u64, sb[k]) + c;
            p[64 + k] = @truncate(s);
            c = s >> 32;
        }
        p_hi += c;
    }
    if (cb != 0) {
        var c: u64 = 0;
        for (0..64) |k| {
            const s = @as(u64, p[64 + k]) + @as(u64, sa[k]) + c;
            p[64 + k] = @truncate(s);
            c = s >> 32;
        }
        p_hi += c;
    }

    var borrow: u64 = 0;
    for (0..128) |k| {
        const s = @as(u64, 0x200000000) + @as(u64, p[k]) - @as(u64, out[k]) - @as(u64, out[128 + k]) - borrow;
        p[k] = @truncate(s);
        borrow = 2 - (s >> 32);
    }
    const z1_hi = p_hi - borrow;

    var carry: u64 = 0;
    for (0..128) |k| {
        const s = @as(u64, out[64 + k]) + @as(u64, p[k]) + carry;
        out[64 + k] = @truncate(s);
        carry = s >> 32;
    }
    carry += z1_hi;
    var idx: usize = 192;
    while (carry != 0 and idx < 256) : (idx += 1) {
        const s = @as(u64, out[idx]) + carry;
        out[idx] = @truncate(s);
        carry = s >> 32;
    }
}

fn bigintKaratsuba256Opt(a: [*]const u32, b: [*]const u32, out: [*]u32) void {
    bigintKaratsuba128Opt(a, b, out, &g_bi_sa128, &g_bi_sb128, &g_bi_p128, &g_bi_acc);
    bigintKaratsuba128Opt(a + 128, b + 128, out + 256, &g_bi_sa128, &g_bi_sb128, &g_bi_p128, &g_bi_acc);

    var ca: u64 = 0;
    var cb: u64 = 0;
    for (0..128) |k| {
        const sa_s = @as(u64, a[k]) + @as(u64, a[128 + k]) + ca;
        g_bi_sa256[k] = @truncate(sa_s);
        ca = sa_s >> 32;
        const sb_s = @as(u64, b[k]) + @as(u64, b[128 + k]) + cb;
        g_bi_sb256[k] = @truncate(sb_s);
        cb = sb_s >> 32;
    }

    bigintKaratsuba128Opt(&g_bi_sa256, &g_bi_sb256, &g_bi_p256, &g_bi_sa128, &g_bi_sb128, &g_bi_p128, &g_bi_acc);

    var p_hi: u64 = ca & cb;
    if (ca != 0) {
        var c: u64 = 0;
        for (0..128) |k| {
            const s = @as(u64, g_bi_p256[128 + k]) + @as(u64, g_bi_sb256[k]) + c;
            g_bi_p256[128 + k] = @truncate(s);
            c = s >> 32;
        }
        p_hi += c;
    }
    if (cb != 0) {
        var c: u64 = 0;
        for (0..128) |k| {
            const s = @as(u64, g_bi_p256[128 + k]) + @as(u64, g_bi_sa256[k]) + c;
            g_bi_p256[128 + k] = @truncate(s);
            c = s >> 32;
        }
        p_hi += c;
    }

    var borrow: u64 = 0;
    for (0..256) |k| {
        const s = @as(u64, 0x200000000) + @as(u64, g_bi_p256[k]) - @as(u64, out[k]) - @as(u64, out[256 + k]) - borrow;
        g_bi_p256[k] = @truncate(s);
        borrow = 2 - (s >> 32);
    }
    const z1_hi = p_hi - borrow;

    var carry: u64 = 0;
    for (0..256) |k| {
        const s = @as(u64, out[128 + k]) + @as(u64, g_bi_p256[k]) + carry;
        out[128 + k] = @truncate(s);
        carry = s >> 32;
    }
    carry += z1_hi;
    var idx: usize = 384;
    while (carry != 0 and idx < 512) : (idx += 1) {
        const s = @as(u64, out[idx]) + carry;
        out[idx] = @truncate(s);
        carry = s >> 32;
    }
}

fn benchBigintMulOptimized() u64 {
    var chk: u64 = 0;
    for (0..BIGINT_PAIRS) |p| {
        bigintKaratsuba256Opt(@as([*]const u32, &g_bi_a) + p * BIGINT_N, @as([*]const u32, &g_bi_b) + p * BIGINT_N, &g_bi_out);
        var h: u64 = 0;
        for (0..BIGINT_OUT) |k| {
            h = h *% 6364136223846793005 +% @as(u64, g_bi_out[k]) +% 1;
        }
        chk ^= h +% @as(u64, p) *% 0x9e3779b97f4a7c15;
    }
    return chk;
}

// ============================================================================
// 2. Conway's Game of Life (256x256 toroidal grid x 100 generations)
// ============================================================================
const GOL_W: usize = 256;
const GOL_H: usize = 256;
const GOL_CELLS: usize = GOL_W * GOL_H;
const GOL_WORDS: usize = GOL_H * 4;
const GOL_GENS: usize = 100;

var g_gol_init_bytes: [GOL_CELLS]u8 = undefined;
var g_gol_init_bits: [GOL_WORDS]u64 = undefined;
var g_gol_bits_a: [GOL_WORDS]u64 = undefined;
var g_gol_bits_b: [GOL_WORDS]u64 = undefined;

fn golInit() void {
    var seed: u64 = 0xdeadbeefcafebabe;
    for (0..GOL_H) |y| {
        for (0..4) |w| {
            const r0 = common.splitmix64Next(&seed);
            const r1 = common.splitmix64Next(&seed);
            const word = r0 & r1;
            g_gol_init_bits[y * 4 + w] = word;
            const base = y * GOL_W + w * 64;
            for (0..64) |b| {
                g_gol_init_bytes[base + b] = @truncate((word >> @as(u6, @intCast(b))) & 1);
            }
        }
    }
}

fn benchGameOfLifeIdiomatic() u64 {
    var cur = common.allocator.alloc(u8, GOL_CELLS) catch unreachable;
    var nxt = common.allocator.alloc(u8, GOL_CELLS) catch unreachable;
    defer common.allocator.free(cur);
    defer common.allocator.free(nxt);
    @memcpy(cur, &g_gol_init_bytes);

    for (0..GOL_GENS) |_| {
        for (0..GOL_H) |y| {
            const ym = ((y -% 1) & 255) << 8;
            const yc = y << 8;
            const yp = ((y + 1) & 255) << 8;
            for (0..GOL_W) |x| {
                const xm = (x -% 1) & 255;
                const xp = (x + 1) & 255;
                const n: u32 = @as(u32, cur[ym + xm]) + @as(u32, cur[ym + x]) + @as(u32, cur[ym + xp]) +
                    @as(u32, cur[yc + xm]) + @as(u32, cur[yc + xp]) +
                    @as(u32, cur[yp + xm]) + @as(u32, cur[yp + x]) + @as(u32, cur[yp + xp]);
                const alive = cur[yc + x];
                nxt[yc + x] = @intFromBool((n == 3) or (n == 2 and alive != 0));
            }
        }
        const tmp = cur;
        cur = nxt;
        nxt = tmp;
    }

    var live: u64 = 0;
    var pos_hash: u64 = 0;
    for (0..GOL_CELLS) |idx| {
        if (cur[idx] != 0) {
            live += 1;
            pos_hash +%= @as(u64, idx) *% 2654435761 +% 1;
        }
    }
    return (live << 32) ^ pos_hash;
}

inline fn golSwarWord(
    tl: u64, tc: u64, tr: u64,
    ml: u64, c: u64, mr: u64,
    bl: u64, bc: u64, br: u64,
) u64 {
    const t0 = tl ^ tc;
    const a0 = t0 ^ tr;
    const a1 = (tl & tc) | (t0 & tr);

    const t1 = bl ^ bc;
    const b0 = t1 ^ br;
    const b1 = (bl & bc) | (t1 & br);

    const m0 = ml ^ mr;
    const m1 = ml & mr;

    const t2 = a0 ^ b0;
    const s0 = t2 ^ m0;
    const c1 = (a0 & b0) | (t2 & m0);

    const t3 = a1 ^ b1;
    const d1 = t3 ^ m1;
    const d2 = (a1 & b1) | (t3 & m1);

    const s1 = d1 ^ c1;
    const e2 = d1 & c1;

    return ~(d2 | e2) & s1 & (s0 | c);
}

fn benchGameOfLifeOptimized() u64 {
    var cur: *[GOL_WORDS]u64 = &g_gol_bits_a;
    var nxt: *[GOL_WORDS]u64 = &g_gol_bits_b;
    @memcpy(cur, &g_gol_init_bits);

    for (0..GOL_GENS) |_| {
        var t0 = cur[255 * 4 + 0];
        var t1 = cur[255 * 4 + 1];
        var t2 = cur[255 * 4 + 2];
        var t3 = cur[255 * 4 + 3];

        var m0 = cur[0];
        var m1 = cur[1];
        var m2 = cur[2];
        var m3 = cur[3];

        for (0..GOL_H) |y| {
            const yb = ((y + 1) & 255) * 4;
            const b0 = cur[yb + 0];
            const b1 = cur[yb + 1];
            const b2 = cur[yb + 2];
            const b3 = cur[yb + 3];

            const yc = y * 4;
            nxt[yc + 0] = golSwarWord(
                (t0 << 1) | (t3 >> 63), t0, (t0 >> 1) | (t1 << 63),
                (m0 << 1) | (m3 >> 63), m0, (m0 >> 1) | (m1 << 63),
                (b0 << 1) | (b3 >> 63), b0, (b0 >> 1) | (b1 << 63),
            );
            nxt[yc + 1] = golSwarWord(
                (t1 << 1) | (t0 >> 63), t1, (t1 >> 1) | (t2 << 63),
                (m1 << 1) | (m0 >> 63), m1, (m1 >> 1) | (m2 << 63),
                (b1 << 1) | (b0 >> 63), b1, (b1 >> 1) | (b2 << 63),
            );
            nxt[yc + 2] = golSwarWord(
                (t2 << 1) | (t1 >> 63), t2, (t2 >> 1) | (t3 << 63),
                (m2 << 1) | (m1 >> 63), m2, (m2 >> 1) | (m3 << 63),
                (b2 << 1) | (b1 >> 63), b2, (b2 >> 1) | (b3 << 63),
            );
            nxt[yc + 3] = golSwarWord(
                (t3 << 1) | (t2 >> 63), t3, (t3 >> 1) | (t0 << 63),
                (m3 << 1) | (m2 >> 63), m3, (m3 >> 1) | (m0 << 63),
                (b3 << 1) | (b2 >> 63), b3, (b3 >> 1) | (b0 << 63),
            );

            t0 = m0; t1 = m1; t2 = m2; t3 = m3;
            m0 = b0; m1 = b1; m2 = b2; m3 = b3;
        }
        const tmp = cur;
        cur = nxt;
        nxt = tmp;
    }

    var live: u64 = 0;
    var pos_hash: u64 = 0;
    for (0..GOL_WORDS) |wi| {
        var w = cur[wi];
        const base: u64 = @as(u64, wi) << 6;
        while (w != 0) {
            const b: u64 = @ctz(w);
            const idx = base + b;
            live += 1;
            pos_hash +%= idx *% 2654435761 +% 1;
            w &= w - 1;
        }
    }
    return (live << 32) ^ pos_hash;
}

// ============================================================================
// 3. CSR Sparse Matrix-Vector Multiplication (16384x16384, 16 nnz/row, 20 iters)
// ============================================================================
const SPMV_N: usize = 16384;
const SPMV_ROW_NNZ: usize = 16;
const SPMV_NNZ: usize = SPMV_N * SPMV_ROW_NNZ;
const SPMV_ITERS: usize = 20;
const SPMV_X_LEN: usize = SPMV_N + SPMV_ITERS;

var g_spmv_row_ptr: [SPMV_N + 1]u32 = undefined;
var g_spmv_cols: [SPMV_NNZ]u32 = undefined;
var g_spmv_vals: [SPMV_NNZ]f64 = undefined;
var g_spmv_x: [SPMV_X_LEN]f64 = undefined;
var g_spmv_y: [SPMV_N]f64 = undefined;

fn spmvInit() void {
    var seed: u64 = 0x5555aaaa12345678;
    for (0..SPMV_N + 1) |r| {
        g_spmv_row_ptr[r] = @intCast(r * SPMV_ROW_NNZ);
    }
    for (0..SPMV_N) |r| {
        const base = r * SPMV_ROW_NNZ;
        for (0..SPMV_ROW_NNZ) |s| {
            const h = common.splitmix64Next(&seed);
            const col: u32 = if (s < 8)
                ((@as(u32, @intCast(r)) +% @as(u32, @truncate(h & 255)) +% 16256) & 16383)
            else
                @truncate(h & 16383);
            g_spmv_cols[base + s] = col;
            g_spmv_vals[base + s] = @as(f64, @floatFromInt((h >> 16) & 31)) - 15.5;
        }
    }
    for (0..SPMV_X_LEN) |i| {
        g_spmv_x[i] = @as(f64, @floatFromInt((i & 15) + 1)) * 0.0625;
    }
}

fn benchSparseSpmvIdiomatic() u64 {
    const y = common.allocator.alloc(f64, SPMV_N) catch unreachable;
    defer common.allocator.free(y);
    @memset(y, 0.0);

    for (0..SPMV_ITERS) |iter| {
        const xb = g_spmv_x[iter..];
        for (0..SPMV_N) |r| {
            const start: usize = g_spmv_row_ptr[r];
            const end: usize = g_spmv_row_ptr[r + 1];
            var sum: f64 = 0.0;
            for (start..end) |k| {
                sum += g_spmv_vals[k] * xb[g_spmv_cols[k]];
            }
            y[r] += sum;
        }
    }
    var chk: u64 = 0;
    for (0..SPMV_N) |r| {
        const iv: u64 = @intFromFloat(y[r] * 32.0 + 1048576.0);
        chk = (chk ^ iv) *% 11400714819323198485 +% @as(u64, r);
    }
    return chk;
}

fn benchSparseSpmvOptimized() u64 {
    const V4 = @Vector(4, f64);
    @memset(&g_spmv_y, 0.0);

    var iter: usize = 0;
    while (iter < SPMV_ITERS) : (iter += 4) {
        const xb: [*]const f64 = @as([*]const f64, &g_spmv_x) + iter;
        for (0..SPMV_N) |r| {
            var k: usize = g_spmv_row_ptr[r];
            const end: usize = g_spmv_row_ptr[r + 1];
            var acc0: V4 = @splat(0.0);
            var acc1: V4 = @splat(0.0);
            while (k + 2 <= end) : (k += 2) {
                const v0: V4 = @splat(g_spmv_vals[k]);
                const c0: usize = g_spmv_cols[k];
                const x0: V4 = xb[c0..][0..4].*;
                acc0 = @mulAdd(V4, v0, x0, acc0);

                const v1: V4 = @splat(g_spmv_vals[k + 1]);
                const c1: usize = g_spmv_cols[k + 1];
                const x1: V4 = xb[c1..][0..4].*;
                acc1 = @mulAdd(V4, v1, x1, acc1);
            }
            while (k < end) : (k += 1) {
                const v0: V4 = @splat(g_spmv_vals[k]);
                const c0: usize = g_spmv_cols[k];
                const x0: V4 = xb[c0..][0..4].*;
                acc0 = @mulAdd(V4, v0, x0, acc0);
            }
            const s = acc0 + acc1;
            g_spmv_y[r] += (s[0] + s[1]) + (s[2] + s[3]);
        }
    }
    var chk: u64 = 0;
    for (0..SPMV_N) |r| {
        const iv: u64 = @intFromFloat(g_spmv_y[r] * 32.0 + 1048576.0);
        chk = (chk ^ iv) *% 11400714819323198485 +% @as(u64, r);
    }
    return chk;
}

// ============================================================================
// 4. Bloom Filter (131072 bits = 2048 u64, K=4, 16384 inserts, 200000 queries)
// ============================================================================
const BLOOM_WORDS: usize = 2048;
const BLOOM_MASK: u32 = 131071;
const BLOOM_INSERTS: usize = 16384;
const BLOOM_QUERIES: usize = 200000;

var g_bf_ins: [BLOOM_INSERTS]u64 = undefined;
var g_bf_qry: [BLOOM_QUERIES]u64 = undefined;
var g_bf_bits: [BLOOM_WORDS]u64 = undefined;

inline fn bloomMix(x: u64) u64 {
    var z = x;
    z = (z ^ (z >> 30)) *% 0xbf58476d1ce4e5b9;
    z = (z ^ (z >> 27)) *% 0x94d049bb133111eb;
    return z ^ (z >> 31);
}

fn bloomInit() void {
    var seed: u64 = 0x777788889999aaaa;
    for (0..BLOOM_INSERTS) |i| {
        g_bf_ins[i] = common.splitmix64Next(&seed);
    }
    for (0..BLOOM_QUERIES) |i| {
        const r = common.splitmix64Next(&seed);
        if ((i & 3) == 0) {
            g_bf_qry[i] = g_bf_ins[@intCast(r & 16383)];
        } else {
            g_bf_qry[i] = r;
        }
    }
}

fn benchBloomFilterIdiomatic() u64 {
    const bits = common.allocator.alloc(u64, BLOOM_WORDS) catch unreachable;
    defer common.allocator.free(bits);
    @memset(bits, 0);

    for (0..BLOOM_INSERTS) |i| {
        const key = g_bf_ins[i];
        const h1 = bloomMix(key);
        const h2 = bloomMix(key ^ 0x9e3779b97f4a7c15) | 1;
        for (0..4) |j| {
            const pos: u32 = @truncate((h1 +% @as(u64, j) *% h2) & BLOOM_MASK);
            bits[pos >> 6] |= @as(u64, 1) << @as(u6, @truncate(pos));
        }
    }

    var hits: u64 = 0;
    var hit_hash: u64 = 0;
    for (0..BLOOM_QUERIES) |q| {
        const key = g_bf_qry[q];
        const h1 = bloomMix(key);
        const h2 = bloomMix(key ^ 0x9e3779b97f4a7c15) | 1;
        var found = true;
        for (0..4) |j| {
            const pos: u32 = @truncate((h1 +% @as(u64, j) *% h2) & BLOOM_MASK);
            if (((bits[pos >> 6] >> @as(u6, @truncate(pos))) & 1) == 0) {
                found = false;
                break;
            }
        }
        if (found) {
            hits += 1;
            hit_hash +%= @as(u64, q) *% 2654435761 +% 1;
        }
    }
    return (hits << 32) ^ hit_hash;
}

fn benchBloomFilterOptimized() u64 {
    const bits: [*]u64 = &g_bf_bits;
    @memset(&g_bf_bits, 0);

    for (0..BLOOM_INSERTS) |i| {
        const key = g_bf_ins[i];
        const a: u32 = @as(u32, @truncate(bloomMix(key))) & BLOOM_MASK;
        const b: u32 = @as(u32, @truncate(bloomMix(key ^ 0x9e3779b97f4a7c15) | 1)) & BLOOM_MASK;
        const p0 = a;
        const p1 = (p0 +% b) & BLOOM_MASK;
        const p2 = (p1 +% b) & BLOOM_MASK;
        const p3 = (p2 +% b) & BLOOM_MASK;
        bits[p0 >> 6] |= @as(u64, 1) << @as(u6, @truncate(p0));
        bits[p1 >> 6] |= @as(u64, 1) << @as(u6, @truncate(p1));
        bits[p2 >> 6] |= @as(u64, 1) << @as(u6, @truncate(p2));
        bits[p3 >> 6] |= @as(u64, 1) << @as(u6, @truncate(p3));
    }

    var hits: u64 = 0;
    var hit_hash: u64 = 0;
    var q: usize = 0;
    while (q < BLOOM_QUERIES) : (q += 4) {
        const k0 = g_bf_qry[q];
        const k1 = g_bf_qry[q + 1];
        const k2 = g_bf_qry[q + 2];
        const k3 = g_bf_qry[q + 3];

        const a0: u32 = @as(u32, @truncate(bloomMix(k0))) & BLOOM_MASK;
        const b0: u32 = @as(u32, @truncate(bloomMix(k0 ^ 0x9e3779b97f4a7c15) | 1)) & BLOOM_MASK;
        const a1: u32 = @as(u32, @truncate(bloomMix(k1))) & BLOOM_MASK;
        const b1: u32 = @as(u32, @truncate(bloomMix(k1 ^ 0x9e3779b97f4a7c15) | 1)) & BLOOM_MASK;
        const a2: u32 = @as(u32, @truncate(bloomMix(k2))) & BLOOM_MASK;
        const b2: u32 = @as(u32, @truncate(bloomMix(k2 ^ 0x9e3779b97f4a7c15) | 1)) & BLOOM_MASK;
        const a3: u32 = @as(u32, @truncate(bloomMix(k3))) & BLOOM_MASK;
        const b3: u32 = @as(u32, @truncate(bloomMix(k3 ^ 0x9e3779b97f4a7c15) | 1)) & BLOOM_MASK;

        const p00 = a0;
        const p01 = (a0 +% b0) & BLOOM_MASK;
        const p02 = (p01 +% b0) & BLOOM_MASK;
        const p03 = (p02 +% b0) & BLOOM_MASK;

        const p10 = a1;
        const p11 = (a1 +% b1) & BLOOM_MASK;
        const p12 = (p11 +% b1) & BLOOM_MASK;
        const p13 = (p12 +% b1) & BLOOM_MASK;

        const p20 = a2;
        const p21 = (a2 +% b2) & BLOOM_MASK;
        const p22 = (p21 +% b2) & BLOOM_MASK;
        const p23 = (p22 +% b2) & BLOOM_MASK;

        const p30 = a3;
        const p31 = (a3 +% b3) & BLOOM_MASK;
        const p32 = (p31 +% b3) & BLOOM_MASK;
        const p33 = (p32 +% b3) & BLOOM_MASK;

        const ok0 = ((bits[p00 >> 6] >> @as(u6, @truncate(p00))) &
            (bits[p01 >> 6] >> @as(u6, @truncate(p01))) &
            (bits[p02 >> 6] >> @as(u6, @truncate(p02))) &
            (bits[p03 >> 6] >> @as(u6, @truncate(p03)))) & 1;
        const ok1 = ((bits[p10 >> 6] >> @as(u6, @truncate(p10))) &
            (bits[p11 >> 6] >> @as(u6, @truncate(p11))) &
            (bits[p12 >> 6] >> @as(u6, @truncate(p12))) &
            (bits[p13 >> 6] >> @as(u6, @truncate(p13)))) & 1;
        const ok2 = ((bits[p20 >> 6] >> @as(u6, @truncate(p20))) &
            (bits[p21 >> 6] >> @as(u6, @truncate(p21))) &
            (bits[p22 >> 6] >> @as(u6, @truncate(p22))) &
            (bits[p23 >> 6] >> @as(u6, @truncate(p23)))) & 1;
        const ok3 = ((bits[p30 >> 6] >> @as(u6, @truncate(p30))) &
            (bits[p31 >> 6] >> @as(u6, @truncate(p31))) &
            (bits[p32 >> 6] >> @as(u6, @truncate(p32))) &
            (bits[p33 >> 6] >> @as(u6, @truncate(p33)))) & 1;

        hits += ok0 + ok1 + ok2 + ok3;
        const q64: u64 = @intCast(q);
        hit_hash +%= ok0 *% (q64 *% 2654435761 +% 1) +%
            ok1 *% ((q64 + 1) *% 2654435761 +% 1) +%
            ok2 *% ((q64 + 2) *% 2654435761 +% 1) +%
            ok3 *% ((q64 + 3) *% 2654435761 +% 1);
    }
    return (hits << 32) ^ hit_hash;
}

pub fn main() void {
    bigintInit();
    golInit();
    spmvInit();
    bloomInit();

    common.run("bigint_mul", "idiomatic", benchBigintMulIdiomatic, 15_000_000, 15);
    common.run("bigint_mul", "optimized", benchBigintMulOptimized, 15_000_000, 15);
    common.run("game_of_life", "idiomatic", benchGameOfLifeIdiomatic, 15_000_000, 15);
    common.run("game_of_life", "optimized", benchGameOfLifeOptimized, 15_000_000, 15);
    common.run("sparse_spmv", "idiomatic", benchSparseSpmvIdiomatic, 15_000_000, 15);
    common.run("sparse_spmv", "optimized", benchSparseSpmvOptimized, 15_000_000, 15);
    common.run("bloom_filter", "idiomatic", benchBloomFilterIdiomatic, 15_000_000, 15);
    common.run("bloom_filter", "optimized", benchBloomFilterOptimized, 15_000_000, 15);
}

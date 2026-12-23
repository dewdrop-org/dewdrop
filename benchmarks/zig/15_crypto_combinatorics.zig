const std = @import("std");
const common = @import("bench_common.zig");

// Suite 15: BLAKE3, Interval Trees, Gorilla Compression & Combinatorics
// 1. blake3         (256 KiB = 256 chunks x 1024 B: scalar compress/round vs 8-chunk @Vector(8, u32) SIMD)
// 2. bedcov         (32768 sorted intervals + 32768 queries: AoS cgranges + hits buffer vs SoA fused left-spine query)
// 3. gorilla        (65536 (timestamp, f64) samples compress + decompress + verify: bit-by-bit vs 64-bit register buffer + clz/ctz)
// 4. fannkuch_redux (N = 8 -> 40320 permutations: clean stepper/flip vs fast-path swaps + unrolled rotations)

// ============================================================================
// 1. BLAKE3 (256 KiB = 256 chunks x 1024 B)
// ============================================================================
const B3_CHUNKS: usize = 256;
const B3_CHUNK_BYTES: usize = 1024;
const B3_LEN: usize = B3_CHUNKS * B3_CHUNK_BYTES;
const B3_CHUNK_START: u32 = 1;
const B3_CHUNK_END: u32 = 2;
const B3_PARENT: u32 = 4;
const B3_ROOT: u32 = 8;

const B3_IV = [8]u32{
    0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
    0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
};

const B3_PERM = [16]usize{ 2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8 };

const B3_MSG_SCHED = [7][16]usize{
    .{ 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15 },
    .{ 2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8 },
    .{ 3, 4, 10, 12, 13, 2, 7, 14, 6, 5, 9, 0, 11, 15, 8, 1 },
    .{ 10, 7, 12, 9, 14, 3, 13, 15, 4, 0, 11, 2, 5, 8, 1, 6 },
    .{ 12, 13, 9, 11, 15, 10, 14, 8, 7, 2, 5, 3, 0, 1, 6, 4 },
    .{ 9, 14, 11, 5, 8, 12, 15, 1, 13, 3, 0, 10, 2, 6, 4, 7 },
    .{ 11, 15, 5, 0, 1, 9, 8, 6, 14, 10, 2, 12, 3, 4, 7, 13 },
};

var g_b3_msg: [B3_LEN]u8 = undefined;
var g_b3_cvs: [B3_CHUNKS * 8]u32 = undefined;

fn blake3Init() void {
    var seed: u64 = 0;
    var i: usize = 0;
    while (i < B3_LEN) : (i += 8) {
        const r = common.splitmix64Next(&seed);
        std.mem.writeInt(u64, g_b3_msg[i..][0..8], r, .little);
    }
}

inline fn b3DigestChecksum(cv: *const [8]u32) u64 {
    const h0 = @as(u64, cv[0]) | (@as(u64, cv[1]) << 32);
    const h1 = @as(u64, cv[2]) | (@as(u64, cv[3]) << 32);
    const h2 = @as(u64, cv[4]) | (@as(u64, cv[5]) << 32);
    const h3 = @as(u64, cv[6]) | (@as(u64, cv[7]) << 32);
    return h0 ^ (h1 *% 0x9e3779b97f4a7c15) ^ (h2 *% 0xbf58476d1ce4e5b9) ^ (h3 *% 0x94d049bb133111eb);
}

inline fn b3GIdiom(v: *[16]u32, a: usize, b: usize, c: usize, d: usize, x: u32, y: u32) void {
    v[a] = v[a] +% v[b] +% x;
    v[d] = std.math.rotr(u32, v[d] ^ v[a], 16);
    v[c] = v[c] +% v[d];
    v[b] = std.math.rotr(u32, v[b] ^ v[c], 12);
    v[a] = v[a] +% v[b] +% y;
    v[d] = std.math.rotr(u32, v[d] ^ v[a], 8);
    v[c] = v[c] +% v[d];
    v[b] = std.math.rotr(u32, v[b] ^ v[c], 7);
}

fn b3CompressIdiom(cv: *[8]u32, block: *const [16]u32, counter: u64, len: u32, flags: u32) void {
    var v = [16]u32{
        cv[0], cv[1], cv[2], cv[3], cv[4], cv[5], cv[6], cv[7],
        B3_IV[0], B3_IV[1], B3_IV[2], B3_IV[3],
        @truncate(counter), @truncate(counter >> 32), len, flags,
    };
    var m = block.*;
    for (0..7) |_| {
        b3GIdiom(&v, 0, 4, 8, 12, m[0], m[1]);
        b3GIdiom(&v, 1, 5, 9, 13, m[2], m[3]);
        b3GIdiom(&v, 2, 6, 10, 14, m[4], m[5]);
        b3GIdiom(&v, 3, 7, 11, 15, m[6], m[7]);
        b3GIdiom(&v, 0, 5, 10, 15, m[8], m[9]);
        b3GIdiom(&v, 1, 6, 11, 12, m[10], m[11]);
        b3GIdiom(&v, 2, 7, 8, 13, m[12], m[13]);
        b3GIdiom(&v, 3, 4, 9, 14, m[14], m[15]);
        var perm: [16]u32 = undefined;
        for (0..16) |i| perm[i] = m[B3_PERM[i]];
        m = perm;
    }
    for (0..8) |i| cv[i] = v[i] ^ v[i + 8];
}

fn benchBlake3Idiomatic() u64 {
    const cvs = common.allocator.alloc(u32, B3_CHUNKS * 8) catch unreachable;
    defer common.allocator.free(cvs);

    for (0..B3_CHUNKS) |c| {
        var cv = B3_IV;
        const chunk = g_b3_msg[c * B3_CHUNK_BYTES .. (c + 1) * B3_CHUNK_BYTES];
        for (0..16) |b| {
            const blk = chunk[b * 64 .. (b + 1) * 64];
            var words: [16]u32 = undefined;
            for (0..16) |i| {
                const off = i * 4;
                words[i] = @as(u32, blk[off]) |
                    (@as(u32, blk[off + 1]) << 8) |
                    (@as(u32, blk[off + 2]) << 16) |
                    (@as(u32, blk[off + 3]) << 24);
            }
            const flags: u32 = (if (b == 0) B3_CHUNK_START else 0) | (if (b == 15) B3_CHUNK_END else 0);
            b3CompressIdiom(&cv, &words, @intCast(c), 64, flags);
        }
        @memcpy(cvs[c * 8 .. (c + 1) * 8], &cv);
    }

    var count: usize = B3_CHUNKS;
    while (count > 1) {
        const half = count >> 1;
        const flags: u32 = B3_PARENT | (if (half == 1) B3_ROOT else 0);
        for (0..half) |i| {
            var children: [16]u32 = undefined;
            @memcpy(children[0..8], cvs[(2 * i) * 8 .. (2 * i + 1) * 8]);
            @memcpy(children[8..16], cvs[(2 * i + 1) * 8 .. (2 * i + 2) * 8]);
            var cv = B3_IV;
            b3CompressIdiom(&cv, &children, 0, 64, flags);
            @memcpy(cvs[i * 8 .. (i + 1) * 8], &cv);
        }
        count = half;
    }
    return b3DigestChecksum(cvs[0..8]);
}

inline fn b3GScalar(a: *u32, b: *u32, c: *u32, d: *u32, x: u32, y: u32) void {
    a.* = a.* +% b.* +% x;
    d.* = std.math.rotr(u32, d.* ^ a.*, 16);
    c.* = c.* +% d.*;
    b.* = std.math.rotr(u32, b.* ^ c.*, 12);
    a.* = a.* +% b.* +% y;
    d.* = std.math.rotr(u32, d.* ^ a.*, 8);
    c.* = c.* +% d.*;
    b.* = std.math.rotr(u32, b.* ^ c.*, 7);
}

inline fn b3CompressScalarOpt(cv: *[8]u32, m: *const [16]u32, counter_lo: u32, counter_hi: u32, len: u32, flags: u32) void {
    var v0 = cv[0]; var v1 = cv[1]; var v2 = cv[2]; var v3 = cv[3];
    var v4 = cv[4]; var v5 = cv[5]; var v6 = cv[6]; var v7 = cv[7];
    var v8 = B3_IV[0]; var v9 = B3_IV[1]; var v10 = B3_IV[2]; var v11 = B3_IV[3];
    var v12 = counter_lo; var v13 = counter_hi; var v14 = len; var v15 = flags;

    inline for (0..7) |r| {
        const s = B3_MSG_SCHED[r];
        b3GScalar(&v0, &v4, &v8, &v12, m[s[0]], m[s[1]]);
        b3GScalar(&v1, &v5, &v9, &v13, m[s[2]], m[s[3]]);
        b3GScalar(&v2, &v6, &v10, &v14, m[s[4]], m[s[5]]);
        b3GScalar(&v3, &v7, &v11, &v15, m[s[6]], m[s[7]]);
        b3GScalar(&v0, &v5, &v10, &v15, m[s[8]], m[s[9]]);
        b3GScalar(&v1, &v6, &v11, &v12, m[s[10]], m[s[11]]);
        b3GScalar(&v2, &v7, &v8, &v13, m[s[12]], m[s[13]]);
        b3GScalar(&v3, &v4, &v9, &v14, m[s[14]], m[s[15]]);
    }

    cv[0] = v0 ^ v8;  cv[1] = v1 ^ v9;  cv[2] = v2 ^ v10; cv[3] = v3 ^ v11;
    cv[4] = v4 ^ v12; cv[5] = v5 ^ v13; cv[6] = v6 ^ v14; cv[7] = v7 ^ v15;
}

const V8 = @Vector(8, u32);

inline fn rotrV8(x: V8, comptime n: u5) V8 {
    return (x >> @as(@Vector(8, u5), @splat(n))) | (x << @as(@Vector(8, u5), @splat(@as(u5, @intCast(32 - @as(u32, n))))));
}

inline fn b3GV8(a: *V8, b: *V8, c: *V8, d: *V8, x: V8, y: V8) void {
    a.* = a.* +% b.* +% x;
    d.* = rotrV8(d.* ^ a.*, 16);
    c.* = c.* +% d.*;
    b.* = rotrV8(b.* ^ c.*, 12);
    a.* = a.* +% b.* +% y;
    d.* = rotrV8(d.* ^ a.*, 8);
    c.* = c.* +% d.*;
    b.* = rotrV8(b.* ^ c.*, 7);
}

fn b3Hash8ChunksV8(base: [*]const u8, c0: u32, out_cvs: [*]u32) void {
    var cv0: V8 = @splat(B3_IV[0]);
    var cv1: V8 = @splat(B3_IV[1]);
    var cv2: V8 = @splat(B3_IV[2]);
    var cv3: V8 = @splat(B3_IV[3]);
    var cv4: V8 = @splat(B3_IV[4]);
    var cv5: V8 = @splat(B3_IV[5]);
    var cv6: V8 = @splat(B3_IV[6]);
    var cv7: V8 = @splat(B3_IV[7]);

    const vc = V8{ c0, c0 + 1, c0 + 2, c0 + 3, c0 + 4, c0 + 5, c0 + 6, c0 + 7 };
    const vzero: V8 = @splat(0);
    const v64: V8 = @splat(64);
    const viv0: V8 = @splat(B3_IV[0]);
    const viv1: V8 = @splat(B3_IV[1]);
    const viv2: V8 = @splat(B3_IV[2]);
    const viv3: V8 = @splat(B3_IV[3]);

    for (0..16) |b| {
        const off = b * 64;
        var mv: [16]V8 = undefined;
        var m_buf: [16][8]u32 = undefined;
        for (0..8) |lane| {
            const p = base + lane * B3_CHUNK_BYTES + off;
            for (0..16) |k| {
                m_buf[k][lane] = std.mem.readInt(u32, (p + k * 4)[0..4], .little);
            }
        }
        for (0..16) |k| mv[k] = m_buf[k];

        const fl: u32 = (if (b == 0) B3_CHUNK_START else 0) | (if (b == 15) B3_CHUNK_END else 0);
        var v0 = cv0; var v1 = cv1; var v2 = cv2; var v3 = cv3;
        var v4 = cv4; var v5 = cv5; var v6 = cv6; var v7 = cv7;
        var v8 = viv0; var v9 = viv1; var v10 = viv2; var v11 = viv3;
        var v12 = vc; var v13 = vzero; var v14 = v64; var v15: V8 = @splat(fl);

        inline for (0..7) |r| {
            const s = B3_MSG_SCHED[r];
            b3GV8(&v0, &v4, &v8, &v12, mv[s[0]], mv[s[1]]);
            b3GV8(&v1, &v5, &v9, &v13, mv[s[2]], mv[s[3]]);
            b3GV8(&v2, &v6, &v10, &v14, mv[s[4]], mv[s[5]]);
            b3GV8(&v3, &v7, &v11, &v15, mv[s[6]], mv[s[7]]);
            b3GV8(&v0, &v5, &v10, &v15, mv[s[8]], mv[s[9]]);
            b3GV8(&v1, &v6, &v11, &v12, mv[s[10]], mv[s[11]]);
            b3GV8(&v2, &v7, &v8, &v13, mv[s[12]], mv[s[13]]);
            b3GV8(&v3, &v4, &v9, &v14, mv[s[14]], mv[s[15]]);
        }

        cv0 = v0 ^ v8;  cv1 = v1 ^ v9;  cv2 = v2 ^ v10; cv3 = v3 ^ v11;
        cv4 = v4 ^ v12; cv5 = v5 ^ v13; cv6 = v6 ^ v14; cv7 = v7 ^ v15;
    }

    const a0: [8]u32 = cv0; const a1: [8]u32 = cv1; const a2: [8]u32 = cv2; const a3: [8]u32 = cv3;
    const a4: [8]u32 = cv4; const a5: [8]u32 = cv5; const a6: [8]u32 = cv6; const a7: [8]u32 = cv7;
    for (0..8) |lane| {
        const base_o = lane * 8;
        out_cvs[base_o + 0] = a0[lane];
        out_cvs[base_o + 1] = a1[lane];
        out_cvs[base_o + 2] = a2[lane];
        out_cvs[base_o + 3] = a3[lane];
        out_cvs[base_o + 4] = a4[lane];
        out_cvs[base_o + 5] = a5[lane];
        out_cvs[base_o + 6] = a6[lane];
        out_cvs[base_o + 7] = a7[lane];
    }
}

fn benchBlake3Optimized() u64 {
    var c: usize = 0;
    while (c < B3_CHUNKS) : (c += 8) {
        b3Hash8ChunksV8(@as([*]const u8, &g_b3_msg) + c * B3_CHUNK_BYTES, @intCast(c), @as([*]u32, &g_b3_cvs) + c * 8);
    }

    var count: usize = B3_CHUNKS;
    while (count > 1) {
        const half = count >> 1;
        const flags: u32 = B3_PARENT | (if (half == 1) B3_ROOT else 0);
        for (0..half) |i| {
            var cv = B3_IV;
            b3CompressScalarOpt(&cv, @ptrCast(g_b3_cvs[(2 * i) * 8 ..][0..16]), 0, 0, 64, flags);
            @memcpy(g_b3_cvs[i * 8 .. (i + 1) * 8], &cv);
        }
        count = half;
    }
    return b3DigestChecksum(g_b3_cvs[0..8]);
}

// ============================================================================
// 2. Bedcov (cgranges augmented implicit interval tree, 32768 intervals + 32768 queries)
// ============================================================================
const BED_N: usize = 32768;
const BED_Q: usize = 32768;

const BedInterval = struct {
    start: u32,
    end: u32,
    max: u32,
};

var g_bed_init: [BED_N]BedInterval = undefined;
var g_bed_starts: [BED_N]u32 = undefined;
var g_bed_ends: [BED_N]u32 = undefined;
var g_bed_maxes: [BED_N]u32 = undefined;
var g_bed_qstart: [BED_Q]u32 = undefined;
var g_bed_qend: [BED_Q]u32 = undefined;

fn bedcovInit() void {
    var seed: u64 = 11;
    var cur: u32 = 0;
    for (0..BED_N) |i| {
        const r0 = common.splitmix64Next(&seed);
        const r1 = common.splitmix64Next(&seed);
        cur += @truncate(r0 >> 52);
        const len: u32 = @as(u32, @truncate(r1 >> 50)) + 1;
        g_bed_init[i] = .{ .start = cur, .end = cur + len, .max = 0 };
        g_bed_starts[i] = cur;
        g_bed_ends[i] = cur + len;
    }
    for (0..BED_Q) |j| {
        const r0 = common.splitmix64Next(&seed);
        const r1 = common.splitmix64Next(&seed);
        const s: u32 = @truncate(r0 >> 38);
        const len: u32 = @as(u32, @truncate(r1 >> 50)) + 1;
        g_bed_qstart[j] = s;
        g_bed_qend[j] = s + len;
    }
}

const BedFrame = struct { x: usize, k: usize, w: u8 };

fn benchBedcovIdiomatic() u64 {
    const a = common.allocator.alloc(BedInterval, BED_N) catch unreachable;
    defer common.allocator.free(a);
    @memcpy(a, &g_bed_init);

    var last_i: usize = 0;
    var last: u32 = 0;
    var i: usize = 0;
    while (i < BED_N) : (i += 2) {
        last_i = i;
        last = a[i].end;
        a[i].max = last;
    }
    var k: usize = 1;
    while ((@as(usize, 1) << @intCast(k)) <= BED_N) : (k += 1) {
        const half = @as(usize, 1) << @intCast(k - 1);
        const step = half << 2;
        var idx = (half << 1) - 1;
        while (idx < BED_N) : (idx += step) {
            const right = if (idx + half < BED_N) a[idx + half].max else last;
            a[idx].max = @max(@max(a[idx].end, a[idx - half].max), right);
        }
        last_i = if (((last_i >> @intCast(k)) & 1) != 0) last_i - half else last_i + half;
        if (last_i < BED_N and a[last_i].max > last) last = a[last_i].max;
    }
    const root_k = k - 1;
    const root_x = (@as(usize, 1) << @intCast(root_k)) - 1;

    var hits = std.ArrayList(BedInterval).empty;
    defer hits.deinit(common.allocator);
    hits.ensureTotalCapacity(common.allocator, 256) catch unreachable;
    var stack: [64]BedFrame = undefined;
    var overlaps: u64 = 0;
    var covered: u64 = 0;

    for (0..BED_Q) |j| {
        const qs = g_bed_qstart[j];
        const qe = g_bed_qend[j];
        hits.clearRetainingCapacity();
        var sp: usize = 1;
        stack[0] = .{ .x = root_x, .k = root_k, .w = 0 };

        while (sp > 0) {
            sp -= 1;
            const f = stack[sp];
            if (f.k <= 3) {
                const first = (f.x >> @intCast(f.k)) << @intCast(f.k);
                const past = @min(first + (@as(usize, 2) << @intCast(f.k)) - 1, BED_N);
                for (first..past) |ii| {
                    if (a[ii].start >= qe) break;
                    if (qs < a[ii].end) {
                        hits.append(common.allocator, a[ii]) catch unreachable;
                    }
                }
            } else if (f.w == 0) {
                const half = @as(usize, 1) << @intCast(f.k - 1);
                stack[sp] = .{ .x = f.x, .k = f.k, .w = 1 };
                sp += 1;
                const left = f.x - half;
                if (left >= BED_N or a[left].max > qs) {
                    stack[sp] = .{ .x = left, .k = f.k - 1, .w = 0 };
                    sp += 1;
                }
            } else if (f.x < BED_N and a[f.x].start < qe) {
                if (qs < a[f.x].end) {
                    hits.append(common.allocator, a[f.x]) catch unreachable;
                }
                const half = @as(usize, 1) << @intCast(f.k - 1);
                stack[sp] = .{ .x = f.x + half, .k = f.k - 1, .w = 0 };
                sp += 1;
            }
        }

        overlaps += hits.items.len;
        if (hits.items.len > 0) {
            var from = @max(hits.items[0].start, qs);
            var to = @min(hits.items[0].end, qe);
            for (hits.items[1..]) |h| {
                const s = @max(h.start, qs);
                const e = @min(h.end, qe);
                if (s > to) {
                    covered += to - from;
                    from = s;
                    to = e;
                } else if (e > to) {
                    to = e;
                }
            }
            covered += to - from;
        }
    }
    return (overlaps *% 0x9e3779b97f4a7c15) ^ covered;
}

fn benchBedcovOptimized() u64 {
    const starts: [*]const u32 = &g_bed_starts;
    const ends: [*]const u32 = &g_bed_ends;
    const maxes: [*]u32 = &g_bed_maxes;

    var last_i: usize = 0;
    var last: u32 = 0;
    var i: usize = 0;
    while (i < BED_N) : (i += 2) {
        last_i = i;
        last = ends[i];
        maxes[i] = last;
    }
    var k: usize = 1;
    while ((@as(usize, 1) << @intCast(k)) <= BED_N) : (k += 1) {
        const half = @as(usize, 1) << @intCast(k - 1);
        const step = half << 2;
        var idx = (half << 1) - 1;
        while (idx < BED_N) : (idx += step) {
            const right = if (idx + half < BED_N) maxes[idx + half] else last;
            maxes[idx] = @max(@max(ends[idx], maxes[idx - half]), right);
        }
        last_i = if (((last_i >> @intCast(k)) & 1) != 0) last_i - half else last_i + half;
        if (last_i < BED_N and maxes[last_i] > last) last = maxes[last_i];
    }
    const root_k = k - 1;
    const root_x = (@as(usize, 1) << @intCast(root_k)) - 1;

    var st_x: [32]usize = undefined;
    var st_k: [32]usize = undefined;
    var overlaps: u64 = 0;
    var covered: u64 = 0;

    for (0..BED_Q) |j| {
        const qs = g_bed_qstart[j];
        const qe = g_bed_qend[j];
        var has_run = false;
        var from: u32 = 0;
        var to: u32 = 0;
        var sp: usize = 0;

        var x = root_x;
        var lk = root_k;
        while (true) {
            while (lk > 3) {
                const half = @as(usize, 1) << @intCast(lk - 1);
                if (x < BED_N and starts[x] < qe) {
                    st_x[sp] = x;
                    st_k[sp] = lk;
                    sp += 1;
                }
                const left = x - half;
                if (left >= BED_N or maxes[left] > qs) {
                    x = left;
                    lk -= 1;
                } else {
                    break;
                }
            }
            if (lk <= 3) {
                const first = (x >> @intCast(lk)) << @intCast(lk);
                const past = @min(first + (@as(usize, 2) << @intCast(lk)) - 1, BED_N);
                for (first..past) |ii| {
                    const si = starts[ii];
                    if (si >= qe) break;
                    const ei = ends[ii];
                    if (qs < ei) {
                        overlaps += 1;
                        const s = @max(si, qs);
                        const e = @min(ei, qe);
                        if (!has_run) {
                            has_run = true;
                            from = s;
                            to = e;
                        } else if (s > to) {
                            covered += to - from;
                            from = s;
                            to = e;
                        } else if (e > to) {
                            to = e;
                        }
                    }
                }
            }

            var next_found = false;
            while (sp > 0) {
                sp -= 1;
                const px = st_x[sp];
                const pk = st_k[sp];
                const ei = ends[px];
                if (qs < ei) {
                    const si = starts[px];
                    overlaps += 1;
                    const s = @max(si, qs);
                    const e = @min(ei, qe);
                    if (!has_run) {
                        has_run = true;
                        from = s;
                        to = e;
                    } else if (s > to) {
                        covered += to - from;
                        from = s;
                        to = e;
                    } else if (e > to) {
                        to = e;
                    }
                }
                const right = px + (@as(usize, 1) << @intCast(pk - 1));
                if (right >= BED_N or maxes[right] > qs) {
                    x = right;
                    lk = pk - 1;
                    next_found = true;
                    break;
                }
            }
            if (!next_found) break;
        }
        if (has_run) covered += to - from;
    }
    return (overlaps *% 0x9e3779b97f4a7c15) ^ covered;
}

// ============================================================================
// 3. Gorilla Time-Series Compression (65536 (timestamp, f64) points)
// ============================================================================
const GORILLA_N: usize = 65536;
const GORILLA_WORDS: usize = GORILLA_N * 2 + 8;

var g_gor_times: [GORILLA_N]i64 = undefined;
var g_gor_vbits: [GORILLA_N]u64 = undefined;
var g_gor_words: [GORILLA_WORDS]u64 = undefined;

fn gorillaInit() void {
    var seed: u64 = 0;
    var t: i64 = 1_700_000_000;
    var eighths: i64 = 80_000;
    for (0..GORILLA_N) |i| {
        const r = common.splitmix64Next(&seed);
        const rmod = r & 15;
        if (rmod < 12) {
            t += 60;
        } else if (rmod < 15) {
            t += 40 + @as(i64, @intCast((r >> 4) % 41));
        } else {
            t += 60 + @as(i64, @intCast((r >> 4) % 4000));
        }
        const s = common.splitmix64Next(&seed);
        if ((s & 3) != 0) {
            eighths += @as(i64, @intCast((s >> 2) % 33)) - 16;
        }
        g_gor_times[i] = t;
        g_gor_vbits[i] = common.f64ToBits(@as(f64, @floatFromInt(eighths)) * 0.125);
    }
}

inline fn gorPut(words: []u64, length: *usize, value: u64, width: u32) void {
    const offset: u32 = @intCast(length.* & 63);
    const free_b: u32 = 64 - offset;
    const wi = length.* >> 6;
    if (offset == 0) words[wi] = 0;
    if (width <= free_b) {
        words[wi] |= value << @as(u6, @intCast(free_b - width));
    } else {
        const rest = width - free_b;
        words[wi] |= value >> @as(u6, @intCast(rest));
        words[wi + 1] = value << @as(u6, @intCast(64 - rest));
    }
    length.* += width;
}

inline fn gorGet(words: []const u64, pos: *usize, width: u32) u64 {
    const p = pos.*;
    const offset: u32 = @intCast(p & 63);
    const free_b: u32 = 64 - offset;
    const wi = p >> 6;
    pos.* = p + width;
    const w0 = words[wi] << @as(u6, @intCast(offset));
    if (width <= free_b) return w0 >> @as(u6, @intCast(64 - width));
    const rest = width - free_b;
    return ((w0 >> @as(u6, @intCast(offset))) << @as(u6, @intCast(rest))) | (words[wi + 1] >> @as(u6, @intCast(64 - rest)));
}

inline fn gorPutDelta(words: []u64, length: *usize, d: i64) void {
    const du: u64 = @bitCast(d);
    if (d == 0) {
        gorPut(words, length, 0, 1);
    } else if (d >= -63 and d <= 64) {
        gorPut(words, length, 2, 2);
        gorPut(words, length, du & 0x7f, 7);
    } else if (d >= -255 and d <= 256) {
        gorPut(words, length, 6, 3);
        gorPut(words, length, du & 0x1ff, 9);
    } else if (d >= -2047 and d <= 2048) {
        gorPut(words, length, 14, 4);
        gorPut(words, length, du & 0xfff, 12);
    } else {
        gorPut(words, length, 15, 4);
        gorPut(words, length, du & 0xffffffff, 32);
    }
}

inline fn gorGetSigned(words: []const u64, pos: *usize, width: u32) i64 {
    const field: i64 = @intCast(gorGet(words, pos, width));
    const half: i64 = @as(i64, 1) << @as(u6, @intCast(width - 1));
    return if (field > half) field - (@as(i64, 1) << @as(u6, @intCast(width))) else field;
}

inline fn gorGetDelta(words: []const u64, pos: *usize) i64 {
    if (gorGet(words, pos, 1) == 0) return 0;
    if (gorGet(words, pos, 1) == 0) return gorGetSigned(words, pos, 7);
    if (gorGet(words, pos, 1) == 0) return gorGetSigned(words, pos, 9);
    if (gorGet(words, pos, 1) == 0) return gorGetSigned(words, pos, 12);
    return gorGetSigned(words, pos, 32);
}

fn benchGorillaIdiomatic() u64 {
    const words = common.allocator.alloc(u64, GORILLA_WORDS) catch unreachable;
    defer common.allocator.free(words);
    @memset(words, 0);
    var length: usize = 0;

    gorPut(words, &length, @bitCast(g_gor_times[0]), 64);
    gorPut(words, &length, g_gor_vbits[0], 64);
    var prev_delta: i64 = 0;
    var win_lead: u32 = 64;
    var win_trail: u32 = 64;

    for (1..GORILLA_N) |i| {
        const next_delta = g_gor_times[i] - g_gor_times[i - 1];
        gorPutDelta(words, &length, next_delta - prev_delta);
        prev_delta = next_delta;

        const x = g_gor_vbits[i] ^ g_gor_vbits[i - 1];
        if (x == 0) {
            gorPut(words, &length, 0, 1);
        } else {
            const lead: u32 = @min(@as(u32, @clz(x)), 31);
            const trail: u32 = @ctz(x);
            if (lead >= win_lead and trail >= win_trail) {
                gorPut(words, &length, 2, 2);
            } else {
                gorPut(words, &length, 3, 2);
                gorPut(words, &length, lead, 5);
                gorPut(words, &length, (64 - lead - trail) & 63, 6);
                win_lead = lead;
                win_trail = trail;
            }
            gorPut(words, &length, x >> @as(u6, @intCast(win_trail)), 64 - win_lead - win_trail);
        }
    }

    const rt = common.allocator.alloc(i64, GORILLA_N) catch unreachable;
    const rv = common.allocator.alloc(u64, GORILLA_N) catch unreachable;
    defer common.allocator.free(rt);
    defer common.allocator.free(rv);

    var pos: usize = 0;
    rt[0] = @bitCast(gorGet(words, &pos, 64));
    var val = gorGet(words, &pos, 64);
    rv[0] = val;
    var delta: i64 = 0;
    win_lead = 0;
    win_trail = 0;

    for (1..GORILLA_N) |i| {
        delta += gorGetDelta(words, &pos);
        rt[i] = rt[i - 1] + delta;
        if (gorGet(words, &pos, 1) != 0) {
            if (gorGet(words, &pos, 1) != 0) {
                win_lead = @intCast(gorGet(words, &pos, 5));
                var len: u32 = @intCast(gorGet(words, &pos, 6));
                if (len == 0) len = 64;
                win_trail = 64 - win_lead - len;
            }
            val ^= gorGet(words, &pos, 64 - win_lead - win_trail) << @as(u6, @intCast(win_trail));
        }
        rv[i] = val;
    }

    var chk: u64 = 0;
    var ok = true;
    for (0..GORILLA_N) |i| {
        if (rt[i] != g_gor_times[i] or rv[i] != g_gor_vbits[i]) ok = false;
        chk +%= @as(u64, @bitCast(rt[i])) ^ rv[i];
    }
    return if (ok) chk ^ (@as(u64, length) *% 0x9e3779b97f4a7c15) else 0;
}

const GorWriter = struct {
    words: [*]u64,
    wi: usize,
    buf: u64,
    free_b: u32,

    inline fn put(self: *GorWriter, v: u64, width: u32) void {
        var fb = self.free_b;
        if (width < fb) {
            fb -= width;
            self.buf |= v << @as(u6, @intCast(fb));
            self.free_b = fb;
        } else if (width == fb) {
            self.words[self.wi] = self.buf | v;
            self.wi += 1;
            self.buf = 0;
            self.free_b = 64;
        } else {
            const rem = width - fb;
            self.words[self.wi] = self.buf | (v >> @as(u6, @intCast(rem)));
            self.wi += 1;
            fb = 64 - rem;
            self.buf = v << @as(u6, @intCast(fb));
            self.free_b = fb;
        }
    }
};

const GorReader = struct {
    words: [*]const u64,
    ri: usize,
    buf: u64,
    avail: u32,

    inline fn get(self: *GorReader, width: u32) u64 {
        const av = self.avail;
        const b = self.buf;
        if (width < av) {
            const res = b >> @as(u6, @intCast(64 - width));
            self.buf = b << @as(u6, @intCast(width));
            self.avail = av - width;
            return res;
        } else if (width == av) {
            const res = b >> @as(u6, @intCast(64 - width));
            self.buf = self.words[self.ri];
            self.ri += 1;
            self.avail = 64;
            return res;
        } else {
            const rem = width - av;
            const hi = b >> @as(u6, @intCast(64 - width));
            const nw = self.words[self.ri];
            self.ri += 1;
            self.buf = nw << @as(u6, @intCast(rem));
            self.avail = 64 - rem;
            return hi | (nw >> @as(u6, @intCast(64 - rem)));
        }
    }
};

fn benchGorillaOptimized() u64 {
    const times: [*]const i64 = &g_gor_times;
    const vbits: [*]const u64 = &g_gor_vbits;
    const words: [*]u64 = &g_gor_words;

    words[0] = @bitCast(times[0]);
    words[1] = vbits[0];
    var gw = GorWriter{ .words = words, .wi = 2, .buf = 0, .free_b = 64 };

    var prev_t = times[0];
    var prev_v = vbits[0];
    var prev_delta: i64 = 0;
    var win_lead: u32 = 64;
    var win_trail: u32 = 64;

    for (1..GORILLA_N) |i| {
        const cur_t = times[i];
        const next_delta = cur_t - prev_t;
        const d = next_delta - prev_delta;
        prev_t = cur_t;
        prev_delta = next_delta;

        if (d == 0) {
            if (gw.free_b > 1) {
                gw.free_b -= 1;
            } else {
                words[gw.wi] = gw.buf;
                gw.wi += 1;
                gw.buf = 0;
                gw.free_b = 64;
            }
        } else {
            const du: u64 = @bitCast(d);
            if (d >= -63 and d <= 64) {
                gw.put((@as(u64, 2) << 7) | (du & 0x7f), 9);
            } else if (d >= -255 and d <= 256) {
                gw.put((@as(u64, 6) << 9) | (du & 0x1ff), 12);
            } else if (d >= -2047 and d <= 2048) {
                gw.put((@as(u64, 14) << 12) | (du & 0xfff), 16);
            } else {
                gw.put((@as(u64, 15) << 32) | (du & 0xffffffff), 36);
            }
        }

        const cur_v = vbits[i];
        const x = cur_v ^ prev_v;
        prev_v = cur_v;
        if (x == 0) {
            if (gw.free_b > 1) {
                gw.free_b -= 1;
            } else {
                words[gw.wi] = gw.buf;
                gw.wi += 1;
                gw.buf = 0;
                gw.free_b = 64;
            }
        } else {
            const lead: u32 = @min(@as(u32, @clz(x)), 31);
            const trail: u32 = @ctz(x);
            if (lead >= win_lead and trail >= win_trail) {
                gw.put(2, 2);
            } else {
                const mlen = (64 - lead - trail) & 63;
                gw.put((@as(u64, 3) << 11) | (@as(u64, lead) << 6) | @as(u64, mlen), 13);
                win_lead = lead;
                win_trail = trail;
            }
            gw.put(x >> @as(u6, @intCast(win_trail)), 64 - win_lead - win_trail);
        }
    }

    const bit_len: u64 = @as(u64, gw.wi) * 64 + @as(u64, 64 - gw.free_b);
    if (gw.free_b < 64) {
        words[gw.wi] = gw.buf;
        gw.wi += 1;
    }
    words[gw.wi] = 0;
    words[gw.wi + 1] = 0;

    var rt: i64 = @bitCast(words[0]);
    var rv: u64 = words[1];
    var ok = (rt == times[0] and rv == vbits[0]);
    var chk: u64 = @as(u64, @bitCast(rt)) ^ rv;

    var gr = GorReader{ .words = words, .ri = 3, .buf = words[2], .avail = 64 };
    var delta: i64 = 0;
    win_lead = 0;
    win_trail = 0;

    for (1..GORILLA_N) |i| {
        if (gr.get(1) != 0) {
            const dod: i64 = if (gr.get(1) == 0) blk: {
                const sf: i64 = @intCast(gr.get(7));
                break :blk if (sf > 64) sf - 128 else sf;
            } else if (gr.get(1) == 0) blk: {
                const sf: i64 = @intCast(gr.get(9));
                break :blk if (sf > 256) sf - 512 else sf;
            } else if (gr.get(1) == 0) blk: {
                const sf: i64 = @intCast(gr.get(12));
                break :blk if (sf > 2048) sf - 4096 else sf;
            } else blk: {
                const sf: i64 = @intCast(gr.get(32));
                break :blk if (sf > 2_147_483_648) sf - 4_294_967_296 else sf;
            };
            delta += dod;
        }
        rt += delta;

        if (gr.get(1) != 0) {
            if (gr.get(1) != 0) {
                const hdr = gr.get(11);
                win_lead = @intCast(hdr >> 6);
                var len: u32 = @intCast(hdr & 63);
                if (len == 0) len = 64;
                win_trail = 64 - win_lead - len;
            }
            rv ^= gr.get(64 - win_lead - win_trail) << @as(u6, @intCast(win_trail));
        }

        if (rt != times[i] or rv != vbits[i]) ok = false;
        chk +%= @as(u64, @bitCast(rt)) ^ rv;
    }

    return if (ok) chk ^ (bit_len *% 0x9e3779b97f4a7c15) else 0;
}

// ============================================================================
// 4. Fannkuch-Redux (N = 8 -> 40,320 permutations)
// ============================================================================
fn benchFannkuchIdiomatic() u64 {
    const n = common.blackBoxUsize(8);
    var order: [16]usize = undefined;
    var turns: [16]usize = undefined;
    var perm: [16]usize = undefined;
    for (0..n) |i| {
        order[i] = i;
        turns[i] = 0;
    }

    var checksum: i64 = 0;
    var max_flips: u32 = 0;
    var index: u64 = 0;

    while (true) {
        for (0..n) |i| perm[i] = order[i];
        var flips: u32 = 0;
        while (perm[0] != 0) {
            var lo: usize = 0;
            var hi: usize = perm[0];
            while (lo < hi) {
                const t = perm[lo];
                perm[lo] = perm[hi];
                perm[hi] = t;
                lo += 1;
                hi -= 1;
            }
            flips += 1;
        }
        if ((index & 1) == 0) checksum += flips else checksum -= flips;
        if (flips > max_flips) max_flips = flips;
        index += 1;

        var done = true;
        for (1..n) |i| {
            const f = order[0];
            for (0..i) |j| order[j] = order[j + 1];
            order[i] = f;
            turns[i] += 1;
            if (turns[i] <= i) {
                done = false;
                break;
            }
            turns[i] = 0;
        }
        if (done) break;
    }
    return (@as(u64, max_flips) << 32) ^ (@as(u64, @bitCast(checksum)) & 0xFFFFFFFF);
}

fn benchFannkuchOptimized() u64 {
    const n = common.blackBoxUsize(8);
    var order: [16]u8 = undefined;
    var turns: [16]u8 = undefined;
    var p: [16]u8 = undefined;
    for (0..n) |i| {
        order[i] = @intCast(i);
        turns[i] = 0;
    }

    var checksum: i64 = 0;
    var max_flips: u32 = 0;
    var sign: u32 = 0;

    while (true) {
        const f0: usize = order[0];
        if (f0 != 0) {
            const flips: u32 = if (order[f0] == 0) 1 else blk: {
                for (0..n) |i| p[i] = order[i];
                var k: usize = f0;
                var fl: u32 = 0;
                while (true) {
                    const nxt: usize = p[k];
                    p[k] = @intCast(k);
                    if (k > 2) {
                        var lo: usize = 1;
                        var hi: usize = k - 1;
                        while (lo < hi) {
                            const t = p[lo];
                            p[lo] = p[hi];
                            p[hi] = t;
                            lo += 1;
                            hi -= 1;
                        }
                    }
                    k = nxt;
                    fl += 1;
                    if (p[k] == 0) break;
                }
                break :blk fl + 1;
            };
            if (sign == 0) checksum += flips else checksum -= flips;
            if (flips > max_flips) max_flips = flips;
        }
        sign ^= 1;

        if (turns[1] == 0) {
            const t = order[0];
            order[0] = order[1];
            order[1] = t;
            turns[1] = 1;
            continue;
        }
        const t0 = order[0];
        order[0] = order[1];
        order[1] = t0;
        turns[1] = 0;

        const a0 = order[0];
        order[0] = order[1];
        order[1] = order[2];
        order[2] = a0;
        turns[2] += 1;
        if (turns[2] <= 2) continue;
        turns[2] = 0;

        var done = true;
        for (3..n) |i| {
            const f = order[0];
            for (0..i) |j| order[j] = order[j + 1];
            order[i] = f;
            turns[i] += 1;
            if (turns[i] <= i) {
                done = false;
                break;
            }
            turns[i] = 0;
        }
        if (done) break;
    }
    return (@as(u64, max_flips) << 32) ^ (@as(u64, @bitCast(checksum)) & 0xFFFFFFFF);
}

pub fn main() void {
    blake3Init();
    bedcovInit();
    gorillaInit();

    common.run("blake3", "idiomatic", benchBlake3Idiomatic, 15_000_000, 15);
    common.run("blake3", "optimized", benchBlake3Optimized, 15_000_000, 15);
    common.run("bedcov", "idiomatic", benchBedcovIdiomatic, 15_000_000, 15);
    common.run("bedcov", "optimized", benchBedcovOptimized, 15_000_000, 15);
    common.run("gorilla", "idiomatic", benchGorillaIdiomatic, 15_000_000, 15);
    common.run("gorilla", "optimized", benchGorillaOptimized, 15_000_000, 15);
    common.run("fannkuch_redux", "idiomatic", benchFannkuchIdiomatic, 15_000_000, 15);
    common.run("fannkuch_redux", "optimized", benchFannkuchOptimized, 15_000_000, 15);
}

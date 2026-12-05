const std = @import("std");
const common = @import("bench_common.zig");

const U8x32 = @Vector(32, u8);
const U32x8 = @Vector(8, u32);
const F64x4 = @Vector(4, f64);

// ============================================================================
// 1. Prime Sieve up to N = 1,000,000
// ============================================================================
const SIEVE_N: usize = 1_000_000;

fn benchSieveIdiomatic() u64 {
    const n = common.blackBoxUsize(SIEVE_N);
    const comp = common.allocator.alloc(u8, n + 1) catch unreachable;
    defer common.allocator.free(comp);
    @memset(comp, 0);
    var p: usize = 2;
    while (p * p <= n) : (p += 1) {
        if (comp[p] == 0) {
            var m = p * p;
            while (m <= n) : (m += p) {
                comp[m] = 1;
            }
        }
    }
    var sum: u64 = 0;
    for (2..n + 1) |i| {
        if (comp[i] == 0) sum += @intCast(i);
    }
    return sum;
}

fn benchSieveOptimized() u64 {
    const n = common.blackBoxUsize(SIEVE_N);
    const limit: usize = @as(usize, @intFromFloat(@sqrt(@as(f64, @floatFromInt(n))))) + 1;
    var small: [1024]u8 = @splat(0);
    var primes: [256]usize = undefined;
    var nprimes: usize = 0;
    var p: usize = 3;
    while (p <= limit) : (p += 2) {
        if (small[p] == 0) {
            if (p > 7) {
                primes[nprimes] = p;
                nprimes += 1;
            }
            var m = p * p;
            while (m <= limit) : (m += 2 * p) {
                small[m] = 1;
            }
        }
    }

    // {3, 5, 7} wheel pre-sieve: period = 105 bytes, padded by 32 bytes for AVX2 copies
    var wheel: [105 + 32]u8 = @splat(0);
    var wi: usize = 0;
    while (wi < 105) : (wi += 3) wheel[wi] = 1;
    wi = 1;
    while (wi < 105) : (wi += 5) wheel[wi] = 1;
    wi = 2;
    while (wi < 105) : (wi += 7) wheel[wi] = 1;
    @memcpy(wheel[105 .. 105 + 32], wheel[0..32]);

    const SEG_BYTES: usize = 32_736;
    var seg: [32_768]u8 = undefined;
    const vzero: U8x32 = @splat(0);
    var sum: u64 = 17; // 2 + 3 + 5 + 7
    const max_odd_idx = (n - 1) >> 1;
    var wpos: usize = 0;

    var low: usize = 1;
    while (low <= max_odd_idx) : (low += SEG_BYTES) {
        const high = @min(low + SEG_BYTES - 1, max_odd_idx);
        const seg_len = high - low + 1;
        const fill_len = (seg_len + 31) & ~@as(usize, 31);
        var wp = wpos;
        var off: usize = 0;
        while (off < fill_len) : (off += 32) {
            const v: U8x32 = wheel[wp..][0..32].*;
            seg[off..][0..32].* = v;
            wp += 32;
            if (wp >= 105) wp -= 105;
        }
        wpos = (wpos + seg_len) % 105;

        const seg_val_lo = (low << 1) + 1;
        const seg_val_hi = (high << 1) + 1;
        for (primes[0..nprimes]) |pr| {
            var start = pr * pr;
            if (start > seg_val_hi) break;
            if (start < seg_val_lo) {
                const rem = seg_val_lo % pr;
                start = if (rem == 0) seg_val_lo else seg_val_lo + (pr - rem);
                if ((start & 1) == 0) start += pr;
            }
            var idx = (start - seg_val_lo) >> 1;
            const pr2 = pr << 1;
            const pr3 = pr2 + pr;
            const pr4 = pr << 2;
            while (idx + pr3 < seg_len) : (idx += pr4) {
                seg[idx] = 1;
                seg[idx + pr] = 1;
                seg[idx + pr2] = 1;
                seg[idx + pr3] = 1;
            }
            while (idx < seg_len) : (idx += pr) {
                seg[idx] = 1;
            }
        }

        const full = seg_len & ~@as(usize, 31);
        var si: usize = 0;
        while (si < full) : (si += 32) {
            const v: U8x32 = seg[si..][0..32].*;
            var m: u32 = @bitCast(v == vzero);
            if (m != 0) {
                const base_val: u64 = @intCast(seg_val_lo + (si << 1));
                while (m != 0) {
                    sum += base_val + (@as(u64, @ctz(m)) << 1);
                    m &= m - 1;
                }
            }
        }
        while (si < seg_len) : (si += 1) {
            if (seg[si] == 0) sum += @intCast(seg_val_lo + (si << 1));
        }
    }
    return sum;
}

// ============================================================================
// 2. SHA-256 on 256 KiB deterministic buffer
// ============================================================================
const SHA_LEN: usize = 262_144;

var g_sha_buf: [SHA_LEN]u8 = undefined;

const SHA256_K = [64]u32{
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
};

inline fn rotr32(x: u32, comptime n: u5) u32 {
    return std.math.rotr(u32, x, n);
}

fn shaInitBuf() void {
    for (0..SHA_LEN) |i| {
        g_sha_buf[i] = @truncate(((i * 131 + 17) ^ (i >> 3)) & 255);
    }
}

fn benchSha256Idiomatic() u64 {
    const len = common.blackBoxUsize(SHA_LEN);
    var h0: u32 = 0x6a09e667;
    var h1: u32 = 0xbb67ae85;
    var h2: u32 = 0x3c6ef372;
    var h3: u32 = 0xa54ff53a;
    var h4: u32 = 0x510e527f;
    var h5: u32 = 0x9b05688c;
    var h6: u32 = 0x1f83d9ab;
    var h7: u32 = 0x5be0cd19;
    var w: [64]u32 = undefined;

    var off: usize = 0;
    while (off < len) : (off += 64) {
        const p = g_sha_buf[off..];
        for (0..16) |i| {
            w[i] = (@as(u32, p[i * 4]) << 24) | (@as(u32, p[i * 4 + 1]) << 16) |
                (@as(u32, p[i * 4 + 2]) << 8) | @as(u32, p[i * 4 + 3]);
        }
        for (16..64) |i| {
            const s0 = rotr32(w[i - 15], 7) ^ rotr32(w[i - 15], 18) ^ (w[i - 15] >> 3);
            const s1 = rotr32(w[i - 2], 17) ^ rotr32(w[i - 2], 19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16] +% s0 +% w[i - 7] +% s1;
        }
        var a = h0;
        var b = h1;
        var c = h2;
        var d = h3;
        var e = h4;
        var f = h5;
        var g = h6;
        var h = h7;
        for (0..64) |i| {
            const S1 = rotr32(e, 6) ^ rotr32(e, 11) ^ rotr32(e, 25);
            const ch = (e & f) ^ ((~e) & g);
            const t1 = h +% S1 +% ch +% SHA256_K[i] +% w[i];
            const S0 = rotr32(a, 2) ^ rotr32(a, 13) ^ rotr32(a, 22);
            const maj = (a & b) ^ (a & c) ^ (b & c);
            const t2 = S0 +% maj;
            h = g;
            g = f;
            f = e;
            e = d +% t1;
            d = c;
            c = b;
            b = a;
            a = t1 +% t2;
        }
        h0 +%= a;
        h1 +%= b;
        h2 +%= c;
        h3 +%= d;
        h4 +%= e;
        h5 +%= f;
        h6 +%= g;
        h7 +%= h;
    }
    return ((@as(u64, h0) << 32) | @as(u64, h1)) ^ ((@as(u64, h2) << 32) | @as(u64, h7));
}

inline fn shaRnd(a: u32, b: u32, c: u32, d: *u32, e: u32, f: u32, g: u32, h: *u32, ki: u32, wi: u32) void {
    const S1 = rotr32(e, 6) ^ rotr32(e, 11) ^ rotr32(e, 25);
    const ch = g ^ (e & (f ^ g));
    const t1 = h.* +% S1 +% ch +% ki +% wi;
    const S0 = rotr32(a, 2) ^ rotr32(a, 13) ^ rotr32(a, 22);
    const maj = (a & b) | (c & (a | b));
    d.* +%= t1;
    h.* = t1 +% S0 +% maj;
}

inline fn shaSched(w: *[16]u32, idx: usize) u32 {
    const w1 = w[(idx + 1) & 15];
    const w14 = w[(idx + 14) & 15];
    const s0 = rotr32(w1, 7) ^ rotr32(w1, 18) ^ (w1 >> 3);
    const s1 = rotr32(w14, 17) ^ rotr32(w14, 19) ^ (w14 >> 10);
    const v = w[idx & 15] +% s0 +% w[(idx + 9) & 15] +% s1;
    w[idx & 15] = v;
    return v;
}

fn benchSha256Optimized() u64 {
    const len = common.blackBoxUsize(SHA_LEN);
    var h0: u32 = 0x6a09e667;
    var h1: u32 = 0xbb67ae85;
    var h2: u32 = 0x3c6ef372;
    var h3: u32 = 0xa54ff53a;
    var h4: u32 = 0x510e527f;
    var h5: u32 = 0x9b05688c;
    var h6: u32 = 0x1f83d9ab;
    var h7: u32 = 0x5be0cd19;
    var w: [16]u32 = undefined;

    var off: usize = 0;
    while (off < len) : (off += 64) {
        for (0..16) |i| {
            w[i] = std.mem.readInt(u32, g_sha_buf[off + i * 4 ..][0..4], .big);
        }
        var a = h0;
        var b = h1;
        var c = h2;
        var d = h3;
        var e = h4;
        var f = h5;
        var g = h6;
        var h = h7;
        var i: usize = 0;
        while (i < 16) : (i += 8) {
            shaRnd(a, b, c, &d, e, f, g, &h, SHA256_K[i + 0], w[i + 0]);
            shaRnd(h, a, b, &c, d, e, f, &g, SHA256_K[i + 1], w[i + 1]);
            shaRnd(g, h, a, &b, c, d, e, &f, SHA256_K[i + 2], w[i + 2]);
            shaRnd(f, g, h, &a, b, c, d, &e, SHA256_K[i + 3], w[i + 3]);
            shaRnd(e, f, g, &h, a, b, c, &d, SHA256_K[i + 4], w[i + 4]);
            shaRnd(d, e, f, &g, h, a, b, &c, SHA256_K[i + 5], w[i + 5]);
            shaRnd(c, d, e, &f, g, h, a, &b, SHA256_K[i + 6], w[i + 6]);
            shaRnd(b, c, d, &e, f, g, h, &a, SHA256_K[i + 7], w[i + 7]);
        }
        while (i < 64) : (i += 8) {
            shaRnd(a, b, c, &d, e, f, g, &h, SHA256_K[i + 0], shaSched(&w, i + 0));
            shaRnd(h, a, b, &c, d, e, f, &g, SHA256_K[i + 1], shaSched(&w, i + 1));
            shaRnd(g, h, a, &b, c, d, e, &f, SHA256_K[i + 2], shaSched(&w, i + 2));
            shaRnd(f, g, h, &a, b, c, d, &e, SHA256_K[i + 3], shaSched(&w, i + 3));
            shaRnd(e, f, g, &h, a, b, c, &d, SHA256_K[i + 4], shaSched(&w, i + 4));
            shaRnd(d, e, f, &g, h, a, b, &c, SHA256_K[i + 5], shaSched(&w, i + 5));
            shaRnd(c, d, e, &f, g, h, a, &b, SHA256_K[i + 6], shaSched(&w, i + 6));
            shaRnd(b, c, d, &e, f, g, h, &a, SHA256_K[i + 7], shaSched(&w, i + 7));
        }
        h0 +%= a;
        h1 +%= b;
        h2 +%= c;
        h3 +%= d;
        h4 +%= e;
        h5 +%= f;
        h6 +%= g;
        h7 +%= h;
    }
    return ((@as(u64, h0) << 32) | @as(u64, h1)) ^ ((@as(u64, h2) << 32) | @as(u64, h7));
}

// ============================================================================
// 3. ChaCha20 Stream Cipher (16,384 blocks = 1 MiB)
// ============================================================================
const CHACHA_BLOCKS: u32 = 16_384;

inline fn rotl32(x: u32, comptime n: u5) u32 {
    return std.math.rotl(u32, x, n);
}

inline fn chachaQr(s: *[16]u32, a: usize, b: usize, c: usize, d: usize) void {
    s[a] +%= s[b];
    s[d] = rotl32(s[d] ^ s[a], 16);
    s[c] +%= s[d];
    s[b] = rotl32(s[b] ^ s[c], 12);
    s[a] +%= s[b];
    s[d] = rotl32(s[d] ^ s[a], 8);
    s[c] +%= s[d];
    s[b] = rotl32(s[b] ^ s[c], 7);
}

fn benchChacha20Idiomatic() u64 {
    const blocks: u32 = @truncate(common.blackBoxU64(CHACHA_BLOCKS));
    var base = [16]u32{
        0x61707865, 0x3320646e, 0x79622d32, 0x6b206574,
        0x03020100, 0x07060504, 0x0b0a0908, 0x0f0e0d0c,
        0x13121110, 0x17161514, 0x1b1a1918, 0x1f1e1d1c,
        0,          0x09000000, 0x4a000000, 0x00000000,
    };
    var acc: u64 = 0;
    for (0..blocks) |blk_u| {
        base[12] = @truncate(blk_u);
        var x = base;
        for (0..10) |_| {
            chachaQr(&x, 0, 4, 8, 12);
            chachaQr(&x, 1, 5, 9, 13);
            chachaQr(&x, 2, 6, 10, 14);
            chachaQr(&x, 3, 7, 11, 15);
            chachaQr(&x, 0, 5, 10, 15);
            chachaQr(&x, 1, 6, 11, 12);
            chachaQr(&x, 2, 7, 8, 13);
            chachaQr(&x, 3, 4, 9, 14);
        }
        var i: usize = 0;
        while (i < 16) : (i += 2) {
            const lo: u64 = x[i] +% base[i];
            const hi: u64 = x[i + 1] +% base[i + 1];
            acc ^= lo | (hi << 32);
        }
    }
    return acc;
}

inline fn rotlVec8(x: U32x8, comptime n: u5) U32x8 {
    return (x << @as(@Vector(8, u5), @splat(n))) | (x >> @as(@Vector(8, u5), @splat(@as(u5, @intCast(32 - @as(u6, n))))));
}

inline fn qrVec8(a: *U32x8, b: *U32x8, c: *U32x8, d: *U32x8) void {
    a.* +%= b.*;
    d.* = rotlVec8(d.* ^ a.*, 16);
    c.* +%= d.*;
    b.* = rotlVec8(b.* ^ c.*, 12);
    a.* +%= b.*;
    d.* = rotlVec8(d.* ^ a.*, 8);
    c.* +%= d.*;
    b.* = rotlVec8(b.* ^ c.*, 7);
}

fn benchChacha20Optimized() u64 {
    const blocks: u32 = @truncate(common.blackBoxU64(CHACHA_BLOCKS));
    const s0: U32x8 = @splat(0x61707865);
    const s1: U32x8 = @splat(0x3320646e);
    const s2: U32x8 = @splat(0x79622d32);
    const s3: U32x8 = @splat(0x6b206574);
    const s4: U32x8 = @splat(0x03020100);
    const s5: U32x8 = @splat(0x07060504);
    const s6: U32x8 = @splat(0x0b0a0908);
    const s7: U32x8 = @splat(0x0f0e0d0c);
    const s8: U32x8 = @splat(0x13121110);
    const s9: U32x8 = @splat(0x17161514);
    const s10: U32x8 = @splat(0x1b1a1918);
    const s11: U32x8 = @splat(0x1f1e1d1c);
    const s13: U32x8 = @splat(0x09000000);
    const s14: U32x8 = @splat(0x4a000000);
    const s15: U32x8 = @splat(0x00000000);

    var vblk = U32x8{ 0, 1, 2, 3, 4, 5, 6, 7 };
    const v8: U32x8 = @splat(8);
    var acc_lo: U32x8 = @splat(0);
    var acc_hi: U32x8 = @splat(0);

    var blk: u32 = 0;
    while (blk < blocks) : (blk += 8) {
        var x0 = s0;
        var x1 = s1;
        var x2 = s2;
        var x3 = s3;
        var x4 = s4;
        var x5 = s5;
        var x6 = s6;
        var x7 = s7;
        var x8 = s8;
        var x9 = s9;
        var x10 = s10;
        var x11 = s11;
        var x12 = vblk;
        var x13 = s13;
        var x14 = s14;
        var x15 = s15;
        for (0..10) |_| {
            qrVec8(&x0, &x4, &x8, &x12);
            qrVec8(&x1, &x5, &x9, &x13);
            qrVec8(&x2, &x6, &x10, &x14);
            qrVec8(&x3, &x7, &x11, &x15);
            qrVec8(&x0, &x5, &x10, &x15);
            qrVec8(&x1, &x6, &x11, &x12);
            qrVec8(&x2, &x7, &x8, &x13);
            qrVec8(&x3, &x4, &x9, &x14);
        }
        x0 +%= s0;
        x1 +%= s1;
        x2 +%= s2;
        x3 +%= s3;
        x4 +%= s4;
        x5 +%= s5;
        x6 +%= s6;
        x7 +%= s7;
        x8 +%= s8;
        x9 +%= s9;
        x10 +%= s10;
        x11 +%= s11;
        x12 +%= vblk;
        x13 +%= s13;
        x14 +%= s14;
        x15 +%= s15;

        acc_lo ^= (x0 ^ x2 ^ x4 ^ x6) ^ (x8 ^ x10 ^ x12 ^ x14);
        acc_hi ^= (x1 ^ x3 ^ x5 ^ x7) ^ (x9 ^ x11 ^ x13 ^ x15);
        vblk +%= v8;
    }
    const lo_a: [8]u32 = acc_lo;
    const hi_a: [8]u32 = acc_hi;
    var fl: u32 = 0;
    var fh: u32 = 0;
    for (0..8) |i| {
        fl ^= lo_a[i];
        fh ^= hi_a[i];
    }
    return @as(u64, fl) | (@as(u64, fh) << 32);
}

// ============================================================================
// 4. Iterative Radix-2 Cooley-Tukey FFT (N = 8,192 complex f64)
// ============================================================================
const FFT_N: usize = 8192;
const FFT_PI: f64 = 3.14159265358979323846;

var g_fft_re: [FFT_N]f64 = undefined;
var g_fft_im: [FFT_N]f64 = undefined;
var g_tw_re: [FFT_N]f64 = undefined;
var g_tw_im: [FFT_N]f64 = undefined;

inline fn polyCos(x: f64) f64 {
    const x2 = x * x;
    return 1.0 + x2 * (-0.5 + x2 * (0.041666666666666664 + x2 * (-0.001388888888888889 +
        x2 * (0.0000248015873015873 + x2 * (-2.755731922398589e-7 + x2 * 2.08767569878681e-9)))));
}

inline fn polySin(x: f64) f64 {
    const x2 = x * x;
    return x * (1.0 + x2 * (-0.16666666666666666 + x2 * (0.008333333333333333 +
        x2 * (-0.0001984126984126984 + x2 * (2.755731922398589e-6 +
        x2 * (-2.505210838544172e-8 + x2 * 1.6059043836821613e-10))))));
}

inline fn trigAngle(theta: f64) struct { f64, f64 } {
    if (theta < -FFT_PI * 0.5) {
        const a = theta + FFT_PI;
        return .{ -polyCos(a), -polySin(a) };
    }
    return .{ polyCos(theta), polySin(theta) };
}

fn fftInitTwiddles() void {
    var half: usize = 4;
    while (half <= FFT_N / 2) : (half <<= 1) {
        const len_f: f64 = @floatFromInt(half << 1);
        for (0..half) |k| {
            const c, const s = trigAngle(-2.0 * FFT_PI * @as(f64, @floatFromInt(k)) / len_f);
            g_tw_re[half + k] = c;
            g_tw_im[half + k] = s;
        }
    }
}

fn fftFillInput(n: usize) void {
    for (0..n) |i| {
        g_fft_re[i] = @as(f64, @floatFromInt(@as(i32, @intCast((i * 37 + 13) & 255)) - 128)) * 0.0078125;
        g_fft_im[i] = @as(f64, @floatFromInt(@as(i32, @intCast((i * 73 + 29) & 255)) - 128)) * 0.0078125;
    }
}

fn fftBitReverse(n: usize) void {
    var j: usize = 0;
    for (1..n) |i| {
        var bit = n >> 1;
        while ((j & bit) != 0) : (bit >>= 1) {
            j ^= bit;
        }
        j ^= bit;
        if (i < j) {
            std.mem.swap(f64, &g_fft_re[i], &g_fft_re[j]);
            std.mem.swap(f64, &g_fft_im[i], &g_fft_im[j]);
        }
    }
}

fn benchFftIdiomatic() u64 {
    const n = common.blackBoxUsize(FFT_N);
    fftFillInput(n);
    fftBitReverse(n);
    var len: usize = 2;
    while (len <= n) : (len <<= 1) {
        const half = len >> 1;
        const wlen_r, const wlen_i = trigAngle(-2.0 * FFT_PI / @as(f64, @floatFromInt(len)));
        var i: usize = 0;
        while (i < n) : (i += len) {
            var wr: f64 = 1.0;
            var wi: f64 = 0.0;
            for (0..half) |k| {
                const u = i + k;
                const v = u + half;
                const vr = g_fft_re[v] * wr - g_fft_im[v] * wi;
                const vi = g_fft_re[v] * wi + g_fft_im[v] * wr;
                g_fft_re[v] = g_fft_re[u] - vr;
                g_fft_im[v] = g_fft_im[u] - vi;
                g_fft_re[u] += vr;
                g_fft_im[u] += vi;
                const nwr = wr * wlen_r - wi * wlen_i;
                wi = wr * wlen_i + wi * wlen_r;
                wr = nwr;
            }
        }
    }
    var acc: f64 = 0.0;
    for (0..n) |i| acc += @abs(g_fft_re[i]) + @abs(g_fft_im[i]);
    return @intFromFloat(@round(acc * 100.0));
}

fn benchFftOptimized() u64 {
    const n = common.blackBoxUsize(FFT_N);
    fftFillInput(n);
    fftBitReverse(n);
    var i: usize = 0;
    while (i < n) : (i += 4) {
        const r0 = g_fft_re[i];
        const im0 = g_fft_im[i];
        const r1 = g_fft_re[i + 1];
        const im1 = g_fft_im[i + 1];
        const r2 = g_fft_re[i + 2];
        const im2 = g_fft_im[i + 2];
        const r3 = g_fft_re[i + 3];
        const im3 = g_fft_im[i + 3];
        const a0r = r0 + r1;
        const a0i = im0 + im1;
        const a1r = r0 - r1;
        const a1i = im0 - im1;
        const a2r = r2 + r3;
        const a2i = im2 + im3;
        const a3r = r2 - r3;
        const a3i = im2 - im3;
        g_fft_re[i] = a0r + a2r;
        g_fft_im[i] = a0i + a2i;
        g_fft_re[i + 2] = a0r - a2r;
        g_fft_im[i + 2] = a0i - a2i;
        g_fft_re[i + 1] = a1r + a3i;
        g_fft_im[i + 1] = a1i - a3r;
        g_fft_re[i + 3] = a1r - a3i;
        g_fft_im[i + 3] = a1i + a3r;
    }
    var len: usize = 8;
    while (len <= n) : (len <<= 1) {
        const half = len >> 1;
        const twr = g_tw_re[half..];
        const twi = g_tw_im[half..];
        var b: usize = 0;
        while (b < n) : (b += len) {
            var k: usize = 0;
            while (k < half) : (k += 4) {
                const wr: F64x4 = twr[k..][0..4].*;
                const wi: F64x4 = twi[k..][0..4].*;
                const ur: F64x4 = g_fft_re[b + k ..][0..4].*;
                const ui: F64x4 = g_fft_im[b + k ..][0..4].*;
                const vr: F64x4 = g_fft_re[b + k + half ..][0..4].*;
                const vi: F64x4 = g_fft_im[b + k + half ..][0..4].*;
                const tr = @mulAdd(F64x4, vr, wr, -(vi * wi));
                const ti = @mulAdd(F64x4, vr, wi, vi * wr);
                g_fft_re[b + k ..][0..4].* = ur + tr;
                g_fft_im[b + k ..][0..4].* = ui + ti;
                g_fft_re[b + k + half ..][0..4].* = ur - tr;
                g_fft_im[b + k + half ..][0..4].* = ui - ti;
            }
        }
    }
    var acc: f64 = 0.0;
    for (0..n) |idx| acc += @abs(g_fft_re[idx]) + @abs(g_fft_im[idx]);
    return @intFromFloat(@round(acc * 100.0));
}

pub fn main() void {
    shaInitBuf();
    fftInitTwiddles();
    common.run("sieve", "idiomatic", benchSieveIdiomatic, 15_000_000, 15);
    common.run("sieve", "optimized", benchSieveOptimized, 15_000_000, 15);
    common.run("sha256", "idiomatic", benchSha256Idiomatic, 15_000_000, 15);
    common.run("sha256", "optimized", benchSha256Optimized, 15_000_000, 15);
    common.run("chacha20", "idiomatic", benchChacha20Idiomatic, 15_000_000, 15);
    common.run("chacha20", "optimized", benchChacha20Optimized, 15_000_000, 15);
    common.run("fft", "idiomatic", benchFftIdiomatic, 15_000_000, 15);
    common.run("fft", "optimized", benchFftOptimized, 15_000_000, 15);
}

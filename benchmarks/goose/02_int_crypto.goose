import std;
import os;
import math;
import bench_common;

// ============================================================================
// 1. Prime Sieve up to N = 1,000,000
// ============================================================================
let SIEVE_N = 1000000;

fn bench_sieve_idiomatic() -> u64 {
    let n = SIEVE_N;
    var comp: u8[>..] = [];
    comp.resize(n + 1, 0);
    var p = 2;
    while p * p <= n {
        if comp[p] == 0 {
            var m = p * p;
            while m <= n {
                comp[m] = 1;
                m += p;
            }
        }
        p += 1;
    }
    var sum: u64 = 0;
    for i in 2..(n + 1) {
        if comp[i] == 0 { sum += i as! u64; }
    }
    return sum;
}

fn bench_sieve_optimized() -> u64 {
    let n = SIEVE_N;
    let limit = (sqrt(n as f64) as! i64) + 1;
    var small: u8[1024] = [0; 1024];
    var primes: i64[>..] = [];
    var p = 3;
    while p <= limit {
        if small[p] == 0 {
            primes.push(p);
            var m = p * p;
            while m <= limit {
                small[m] = 1;
                m += 2 * p;
            }
        }
        p += 2;
    }
    let seg_bits = 262144;
    let seg_words = 4096;
    var seg: u64[4096] = [0; 4096];
    var sum: u64 = 2;
    let max_odd_idx = (n - 1) / 2;
    var low = 1;
    while low <= max_odd_idx {
        var high = low + seg_bits - 1;
        if high > max_odd_idx { high = max_odd_idx; }
        let seg_len = high - low + 1;
        let words = (seg_len + 63) / 64;
        for w in words { seg[w] = 0; }
        let seg_val_lo = 2 * low + 1;
        let seg_val_hi = 2 * high + 1;
        for pi in primes.len {
            let pr = primes[pi];
            var start = pr * pr;
            if start > seg_val_hi { break; }
            if start < seg_val_lo {
                let rem = seg_val_lo % pr;
                start = if rem == 0 { seg_val_lo } else { seg_val_lo + (pr - rem) };
                if (start & 1) == 0 { start += pr; }
            }
            var idx = (start - seg_val_lo) >> 1;
            while idx < seg_len {
                seg[idx >> 6] |= (1 as u64) << ((idx & 63) as! u64);
                idx += pr;
            }
        }
        let tail = seg_len & 63;
        if tail != 0 {
            seg[words - 1] |= ~(((1 as u64) << (tail as! u64)) - 1);
        }
        for w in words {
            var inv = ~seg[w];
            let base_val = (seg_val_lo + w * 128) as! u64;
            while inv != 0 {
                let tz = ctz(inv) as! u64;
                sum += base_val + tz * 2;
                inv &= inv - 1;
            }
        }
        low += seg_bits;
    }
    return sum;
}

// ============================================================================
// 2. SHA-256 on 256 KiB deterministic buffer
// ============================================================================
let SHA_LEN = 262144;

let SHA256_K: u32[64] = [
    0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
    0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
    0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
    0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
    0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
    0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
    0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2
];

inline fn rotr32(x: u32, n: u32) -> u32 { (x >> n) | (x << (32 - n)) }

fn make_sha_buf(out: u8[>..]&) {
    out.resize(SHA_LEN, 0);
    for i in SHA_LEN {
        out[i] = (((i * 131 + 17) ^ (i >> 3)) & 255) as! u8;
    }
}

fn bench_sha256_idiomatic(buf: const u8[:]) -> u64 {
    var h0: u32 = 0x6a09e667; var h1: u32 = 0xbb67ae85;
    var h2: u32 = 0x3c6ef372; var h3: u32 = 0xa54ff53a;
    var h4: u32 = 0x510e527f; var h5: u32 = 0x9b05688c;
    var h6: u32 = 0x1f83d9ab; var h7: u32 = 0x5be0cd19;
    var w: u32[64] = [0; 64];

    var off = 0;
    while off + 64 <= buf.len {
        for i in 16 {
            let p = off + i * 4;
            w[i] = ((buf[p] as u32) << 24) | ((buf[p + 1] as u32) << 16) |
                   ((buf[p + 2] as u32) << 8) | (buf[p + 3] as u32);
        }
        for i in 16..64 {
            let w15 = w[i - 15];
            let w2 = w[i - 2];
            let s0 = rotr32(w15, 7) ^ rotr32(w15, 18) ^ (w15 >> 3);
            let s1 = rotr32(w2, 17) ^ rotr32(w2, 19) ^ (w2 >> 10);
            w[i] = w[i - 16] + s0 + w[i - 7] + s1;
        }
        var a = h0; var b = h1; var c = h2; var d = h3;
        var e = h4; var f = h5; var g = h6; var h = h7;
        for i in 64 {
            let s1 = rotr32(e, 6) ^ rotr32(e, 11) ^ rotr32(e, 25);
            let ch = (e & f) ^ ((~e) & g);
            let t1 = h + s1 + ch + SHA256_K[i] + w[i];
            let s0 = rotr32(a, 2) ^ rotr32(a, 13) ^ rotr32(a, 22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let t2 = s0 + maj;
            h = g; g = f; f = e; e = d + t1;
            d = c; c = b; b = a; a = t1 + t2;
        }
        h0 += a; h1 += b; h2 += c; h3 += d;
        h4 += e; h5 += f; h6 += g; h7 += h;
        off += 64;
    }
    return (((h0 as u64) << 32) | (h1 as u64)) ^ (((h2 as u64) << 32) | (h7 as u64));
}

inline fn sha_sched(w: u32[16]&, idx: i64) -> u32 {
    let w1 = w[(idx + 1) & 15];
    let w14 = w[(idx + 14) & 15];
    let s0 = rotr32(w1, 7) ^ rotr32(w1, 18) ^ (w1 >> 3);
    let s1 = rotr32(w14, 17) ^ rotr32(w14, 19) ^ (w14 >> 10);
    let v = w[idx & 15] + s0 + w[(idx + 9) & 15] + s1;
    w[idx & 15] = v;
    return v;
}

inline fn sha_step(a: u32, b: u32, c: u32, d: u32&, e: u32, f: u32, g: u32, h: u32&, ki: u32, wi: u32) {
    let s1 = rotr32(e, 6) ^ rotr32(e, 11) ^ rotr32(e, 25);
    let ch = g ^ (e & (f ^ g));
    let t1 = h + s1 + ch + ki + wi;
    let s0 = rotr32(a, 2) ^ rotr32(a, 13) ^ rotr32(a, 22);
    let maj = (a & b) | (c & (a | b));
    d += t1;
    h = t1 + s0 + maj;
}

simd fn bench_sha256_optimized(buf: const u8[:]) -> u64 {
    var h0: u32 = 0x6a09e667; var h1: u32 = 0xbb67ae85;
    var h2: u32 = 0x3c6ef372; var h3: u32 = 0xa54ff53a;
    var h4: u32 = 0x510e527f; var h5: u32 = 0x9b05688c;
    var h6: u32 = 0x1f83d9ab; var h7: u32 = 0x5be0cd19;
    var w: u32[16] = [0; 16];

    var off = 0;
    while off + 64 <= buf.len {
        for i in 16 {
            let p = off + i * 4;
            w[i] = ((buf[p] as u32) << 24) | ((buf[p + 1] as u32) << 16) |
                   ((buf[p + 2] as u32) << 8) | (buf[p + 3] as u32);
        }
        var a = h0; var b = h1; var c = h2; var d = h3;
        var e = h4; var f = h5; var g = h6; var h = h7;
        var i = 0;
        while i < 16 {
            sha_step(a,b,c,d,e,f,g,h, SHA256_K[i], w[i]);
            sha_step(h,a,b,c,d,e,f,g, SHA256_K[i+1], w[i+1]);
            sha_step(g,h,a,b,c,d,e,f, SHA256_K[i+2], w[i+2]);
            sha_step(f,g,h,a,b,c,d,e, SHA256_K[i+3], w[i+3]);
            sha_step(e,f,g,h,a,b,c,d, SHA256_K[i+4], w[i+4]);
            sha_step(d,e,f,g,h,a,b,c, SHA256_K[i+5], w[i+5]);
            sha_step(c,d,e,f,g,h,a,b, SHA256_K[i+6], w[i+6]);
            sha_step(b,c,d,e,f,g,h,a, SHA256_K[i+7], w[i+7]);
            i += 8;
        }
        while i < 64 {
            sha_step(a,b,c,d,e,f,g,h, SHA256_K[i], sha_sched(w, i));
            sha_step(h,a,b,c,d,e,f,g, SHA256_K[i+1], sha_sched(w, i+1));
            sha_step(g,h,a,b,c,d,e,f, SHA256_K[i+2], sha_sched(w, i+2));
            sha_step(f,g,h,a,b,c,d,e, SHA256_K[i+3], sha_sched(w, i+3));
            sha_step(e,f,g,h,a,b,c,d, SHA256_K[i+4], sha_sched(w, i+4));
            sha_step(d,e,f,g,h,a,b,c, SHA256_K[i+5], sha_sched(w, i+5));
            sha_step(c,d,e,f,g,h,a,b, SHA256_K[i+6], sha_sched(w, i+6));
            sha_step(b,c,d,e,f,g,h,a, SHA256_K[i+7], sha_sched(w, i+7));
            i += 8;
        }
        h0 += a; h1 += b; h2 += c; h3 += d;
        h4 += e; h5 += f; h6 += g; h7 += h;
        off += 64;
    }
    return (((h0 as u64) << 32) | (h1 as u64)) ^ (((h2 as u64) << 32) | (h7 as u64));
}

// ============================================================================
// 3. ChaCha20 Stream Cipher (16,384 blocks = 1 MiB)
// ============================================================================
let CHACHA_BLOCKS = 16384;

checkfree inline fn rotl32(x: u32, n: u32) -> u32 { (x << n) | (x >> (32 - n)) }

fn chacha_qr(s: u32[16]&, a: i64, b: i64, c: i64, d: i64) {
    s[a] += s[b]; s[d] = rotl32(s[d] ^ s[a], 16);
    s[c] += s[d]; s[b] = rotl32(s[b] ^ s[c], 12);
    s[a] += s[b]; s[d] = rotl32(s[d] ^ s[a], 8);
    s[c] += s[d]; s[b] = rotl32(s[b] ^ s[c], 7);
}

fn bench_chacha20_idiomatic() -> u64 {
    var base: u32[16] = [
        0x61707865, 0x3320646e, 0x79622d32, 0x6b206574,
        0x03020100, 0x07060504, 0x0b0a0908, 0x0f0e0d0c,
        0x13121110, 0x17161514, 0x1b1a1918, 0x1f1e1d1c,
        0, 0x09000000, 0x4a000000, 0x00000000
    ];
    var acc: u64 = 0;
    for blk in CHACHA_BLOCKS {
        base[12] = blk as! u32;
        var x = base;
        for r in 10 {
            chacha_qr(x, 0, 4, 8, 12);
            chacha_qr(x, 1, 5, 9, 13);
            chacha_qr(x, 2, 6, 10, 14);
            chacha_qr(x, 3, 7, 11, 15);
            chacha_qr(x, 0, 5, 10, 15);
            chacha_qr(x, 1, 6, 11, 12);
            chacha_qr(x, 2, 7, 8, 13);
            chacha_qr(x, 3, 4, 9, 14);
        }
        var i = 0;
        while i < 16 {
            let lo = (x[i] + base[i]) as u64;
            let hi = (x[i + 1] + base[i + 1]) as u64;
            acc ^= lo | (hi << 32);
            i += 2;
        }
    }
    return acc;
}

checkfree simd fn bench_chacha20_optimized() -> u64 {
    var fl: u32[8] = [0; 8];
    var fh: u32[8] = [0; 8];
    var blk: u32 = 0;
    while blk < 16384 {
        var x0: u32[8] = [0x61707865; 8]; var x1: u32[8] = [0x3320646e; 8];
        var x2: u32[8] = [0x79622d32; 8]; var x3: u32[8] = [0x6b206574; 8];
        var x4: u32[8] = [0x03020100; 8]; var x5: u32[8] = [0x07060504; 8];
        var x6: u32[8] = [0x0b0a0908; 8]; var x7: u32[8] = [0x0f0e0d0c; 8];
        var x8: u32[8] = [0x13121110; 8]; var x9: u32[8] = [0x17161514; 8];
        var x10: u32[8] = [0x1b1a1918; 8]; var x11: u32[8] = [0x1f1e1d1c; 8];
        var x12: u32[8] = [blk, blk+1, blk+2, blk+3, blk+4, blk+5, blk+6, blk+7];
        var x13: u32[8] = [0x09000000; 8]; var x14: u32[8] = [0x4a000000; 8];
        var x15: u32[8] = [0; 8];
        for r in 10 {
            for k in 8 {
                x0[k] += x4[k]; x12[k] = rotl32(x12[k] ^ x0[k], 16); x8[k] += x12[k]; x4[k] = rotl32(x4[k] ^ x8[k], 12);
                x0[k] += x4[k]; x12[k] = rotl32(x12[k] ^ x0[k], 8);  x8[k] += x12[k]; x4[k] = rotl32(x4[k] ^ x8[k], 7);
                x1[k] += x5[k]; x13[k] = rotl32(x13[k] ^ x1[k], 16); x9[k] += x13[k]; x5[k] = rotl32(x5[k] ^ x9[k], 12);
                x1[k] += x5[k]; x13[k] = rotl32(x13[k] ^ x1[k], 8);  x9[k] += x13[k]; x5[k] = rotl32(x5[k] ^ x9[k], 7);
                x2[k] += x6[k]; x14[k] = rotl32(x14[k] ^ x2[k], 16); x10[k] += x14[k]; x6[k] = rotl32(x6[k] ^ x10[k], 12);
                x2[k] += x6[k]; x14[k] = rotl32(x14[k] ^ x2[k], 8);  x10[k] += x14[k]; x6[k] = rotl32(x6[k] ^ x10[k], 7);
                x3[k] += x7[k]; x15[k] = rotl32(x15[k] ^ x3[k], 16); x11[k] += x15[k]; x7[k] = rotl32(x7[k] ^ x11[k], 12);
                x3[k] += x7[k]; x15[k] = rotl32(x15[k] ^ x3[k], 8);  x11[k] += x15[k]; x7[k] = rotl32(x7[k] ^ x11[k], 7);
                x0[k] += x5[k]; x15[k] = rotl32(x15[k] ^ x0[k], 16); x10[k] += x15[k]; x5[k] = rotl32(x5[k] ^ x10[k], 12);
                x0[k] += x5[k]; x15[k] = rotl32(x15[k] ^ x0[k], 8);  x10[k] += x15[k]; x5[k] = rotl32(x5[k] ^ x10[k], 7);
                x1[k] += x6[k]; x12[k] = rotl32(x12[k] ^ x1[k], 16); x11[k] += x12[k]; x6[k] = rotl32(x6[k] ^ x11[k], 12);
                x1[k] += x6[k]; x12[k] = rotl32(x12[k] ^ x1[k], 8);  x11[k] += x12[k]; x6[k] = rotl32(x6[k] ^ x11[k], 7);
                x2[k] += x7[k]; x13[k] = rotl32(x13[k] ^ x2[k], 16); x8[k] += x13[k]; x7[k] = rotl32(x7[k] ^ x8[k], 12);
                x2[k] += x7[k]; x13[k] = rotl32(x13[k] ^ x2[k], 8);  x8[k] += x13[k]; x7[k] = rotl32(x7[k] ^ x8[k], 7);
                x3[k] += x4[k]; x14[k] = rotl32(x14[k] ^ x3[k], 16); x9[k] += x14[k]; x4[k] = rotl32(x4[k] ^ x9[k], 12);
                x3[k] += x4[k]; x14[k] = rotl32(x14[k] ^ x3[k], 8);  x9[k] += x14[k]; x4[k] = rotl32(x4[k] ^ x9[k], 7);
            }
        }
        for k in 8 {
            fl[k] ^= (x0[k] + 0x61707865) ^ (x2[k] + 0x79622d32) ^ (x4[k] + 0x03020100) ^ (x6[k] + 0x0b0a0908)
                   ^ (x8[k] + 0x13121110) ^ (x10[k] + 0x1b1a1918) ^ (x12[k] + blk + (k as! u32)) ^ (x14[k] + 0x4a000000);
            fh[k] ^= (x1[k] + 0x3320646e) ^ (x3[k] + 0x6b206574) ^ (x5[k] + 0x07060504) ^ (x7[k] + 0x0f0e0d0c)
                   ^ (x9[k] + 0x17161514) ^ (x11[k] + 0x1f1e1d1c) ^ (x13[k] + 0x09000000) ^ x15[k];
        }
        blk += 8;
    }
    var rl: u32 = 0; var rh: u32 = 0;
    for k in 8 { rl ^= fl[k]; rh ^= fh[k]; }
    return (rl as u64) | ((rh as u64) << 32);
}

// ============================================================================
// 4. Iterative Radix-2 Cooley-Tukey FFT (N = 8,192 complex f64)
// ============================================================================
let FFT_N = 8192;
let FFT_PI = 3.14159265358979323846;

inline fn poly_cos(x: f64) -> f64 {
    let x2 = x * x;
    return 1.0 + x2 * (-0.5 + x2 * (0.041666666666666664 + x2 * (-0.001388888888888889
        + x2 * (0.0000248015873015873 + x2 * (-2.755731922398589e-7 + x2 * 2.08767569878681e-9)))));
}

inline fn poly_sin(x: f64) -> f64 {
    let x2 = x * x;
    return x * (1.0 + x2 * (-0.16666666666666666 + x2 * (0.008333333333333333
        + x2 * (-0.0001984126984126984 + x2 * (2.755731922398589e-6
        + x2 * (-2.505210838544172e-8 + x2 * 1.6059043836821613e-10))))));
}

fn fft_fill_input(re: f64[:], im: f64[:]) {
    for i in FFT_N {
        re[i] = (((i * 37 + 13) & 255) - 128) * 0.0078125;
        im[i] = (((i * 73 + 29) & 255) - 128) * 0.0078125;
    }
}

fn bench_fft_idiomatic(re: f64[:], im: f64[:]) -> u64 {
    let n = FFT_N;
    fft_fill_input(re, im);
    var j = 0;
    for i in 1..n {
        var bit = n >> 1;
        while (j & bit) != 0 { j ^= bit; bit >>= 1; }
        j ^= bit;
        if i < j {
            let tr = re[i]; re[i] = re[j]; re[j] = tr;
            let ti = im[i]; im[i] = im[j]; im[j] = ti;
        }
    }
    var len = 2;
    while len <= n {
        let half = len >> 1;
        let ang = -2.0 * FFT_PI / len;
        var wlen_r = 0.0; var wlen_i = 0.0;
        if ang < -FFT_PI * 0.5 {
            let a = ang + FFT_PI;
            wlen_r = -poly_cos(a); wlen_i = -poly_sin(a);
        } else {
            wlen_r = poly_cos(ang); wlen_i = poly_sin(ang);
        }
        var i = 0;
        while i < n {
            var wr = 1.0; var wi = 0.0;
            for k in half {
                let u = i + k; let v = u + half;
                let vr = re[v] * wr - im[v] * wi;
                let vi = re[v] * wi + im[v] * wr;
                re[v] = re[u] - vr; im[v] = im[u] - vi;
                re[u] += vr; im[u] += vi;
                let nwr = wr * wlen_r - wi * wlen_i;
                wi = wr * wlen_i + wi * wlen_r;
                wr = nwr;
            }
            i += len;
        }
        len <<= 1;
    }
    var acc = 0.0;
    for i in n { acc += abs(re[i]) + abs(im[i]); }
    return round(acc * 100.0) as! u64;
}

simd fn fft_stages_opt(re: f64[:], im: f64[:], tw_r: const f64[:], tw_i: const f64[:]) {
    let n = 8192;
    var i = 0;
    while i < n {
        let r0 = re[i]; let i0 = im[i];
        let r1 = re[i+1]; let i1 = im[i+1];
        let r2 = re[i+2]; let i2 = im[i+2];
        let r3 = re[i+3]; let i3 = im[i+3];
        let a0r = r0 + r1; let a0i = i0 + i1;
        let a1r = r0 - r1; let a1i = i0 - i1;
        let a2r = r2 + r3; let a2i = i2 + i3;
        let a3r = r2 - r3; let a3i = i2 - i3;
        re[i] = a0r + a2r; im[i] = a0i + a2i;
        re[i+2] = a0r - a2r; im[i+2] = a0i - a2i;
        re[i+1] = a1r + a3i; im[i+1] = a1i - a3r;
        re[i+3] = a1r - a3i; im[i+3] = a1i + a3r;
        i += 4;
    }
    var len = 8;
    while len <= n {
        let half = len >> 1;
        let step = n / len;
        var b = 0;
        while b < n {
            for k in half {
                let tw = k * step;
                let wr = tw_r[tw]; let wi = tw_i[tw];
                let u = b + k; let v = u + half;
                let vr = re[v] * wr - im[v] * wi;
                let vi = re[v] * wi + im[v] * wr;
                re[v] = re[u] - vr; im[v] = im[u] - vi;
                re[u] += vr; im[u] += vi;
            }
            b += len;
        }
        len <<= 1;
    }
}

fn bench_fft_optimized(re: f64[:], im: f64[:], tw_r: const f64[:], tw_i: const f64[:]) -> u64 {
    let n = FFT_N;
    fft_fill_input(re, im);
    var j = 0;
    for i in 1..n {
        var bit = n >> 1;
        while (j & bit) != 0 { j ^= bit; bit >>= 1; }
        j ^= bit;
        if i < j {
            let tr = re[i]; re[i] = re[j]; re[j] = tr;
            let ti = im[i]; im[i] = im[j]; im[j] = ti;
        }
    }
    fft_stages_opt(re, im, tw_r, tw_i);
    var acc = 0.0;
    for i in n { acc += abs(re[i]) + abs(im[i]); }
    return round(acc * 100.0) as! u64;
}

fn run_case(name: const u8[:], variant: const u8[:], id: i64, sha_buf: const u8[:],
            re: f64[:], im: f64[:], tw_r: const f64[:], tw_i: const f64[:]) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;
    let t0 = clock_ns();
    var chk: u64 = 0;
    if id == 0 { chk = bench_sieve_idiomatic(); }
    else if id == 1 { chk = bench_sieve_optimized(); }
    else if id == 2 { chk = bench_sha256_idiomatic(sha_buf); }
    else if id == 3 { chk = bench_sha256_optimized(sha_buf); }
    else if id == 4 { chk = bench_chacha20_idiomatic(); }
    else if id == 5 { chk = bench_chacha20_optimized(); }
    else if id == 6 { chk = bench_fft_idiomatic(re, im); }
    else { chk = bench_fft_optimized(re, im, tw_r, tw_i); }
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
            if id == 0 { acc = bench_sieve_idiomatic(); }
            else if id == 1 { acc = bench_sieve_optimized(); }
            else if id == 2 { acc = bench_sha256_idiomatic(sha_buf); }
            else if id == 3 { acc = bench_sha256_optimized(sha_buf); }
            else if id == 4 { acc = bench_chacha20_idiomatic(); }
            else if id == 5 { acc = bench_chacha20_optimized(); }
            else if id == 6 { acc = bench_fft_idiomatic(re, im); }
            else { acc = bench_fft_optimized(re, im, tw_r, tw_i); }
            acc = bench_black_box(acc);
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report(name, variant, chk, batch, samples);
}

fn main() {
    var sha_buf: u8[>..] = [];
    make_sha_buf(sha_buf);
    var re: f64[>..] = []; re.resize(FFT_N, 0.0);
    var im: f64[>..] = []; im.resize(FFT_N, 0.0);
    var tw_r: f64[>..] = []; tw_r.resize(FFT_N / 2, 0.0);
    var tw_i: f64[>..] = []; tw_i.resize(FFT_N / 2, 0.0);
    for k in (FFT_N / 2) {
        let ang = -2.0 * FFT_PI * k / FFT_N;
        if ang < -FFT_PI * 0.5 {
            let a = ang + FFT_PI;
            tw_r[k] = -poly_cos(a); tw_i[k] = -poly_sin(a);
        } else {
            tw_r[k] = poly_cos(ang); tw_i[k] = poly_sin(ang);
        }
    }
    run_case("sieve", "idiomatic", 0, sha_buf, re, im, tw_r, tw_i);
    run_case("sieve", "optimized", 1, sha_buf, re, im, tw_r, tw_i);
    run_case("sha256", "idiomatic", 2, sha_buf, re, im, tw_r, tw_i);
    run_case("sha256", "optimized", 3, sha_buf, re, im, tw_r, tw_i);
    run_case("chacha20", "idiomatic", 4, sha_buf, re, im, tw_r, tw_i);
    run_case("chacha20", "optimized", 5, sha_buf, re, im, tw_r, tw_i);
    run_case("fft", "idiomatic", 6, sha_buf, re, im, tw_r, tw_i);
    run_case("fft", "optimized", 7, sha_buf, re, im, tw_r, tw_i);
}

#[path = "bench_common.rs"]
mod bench_common;
use bench_common::bench_run;
use std::hint::black_box;

// ============================================================================
// 1. Prime Sieve up to N = 1,000,000
// ============================================================================
const SIEVE_N: usize = 1_000_000;

fn bench_sieve_idiomatic() -> u64 {
    let n = black_box(SIEVE_N);
    let mut comp = vec![false; n + 1];
    let mut p = 2;
    while p * p <= n {
        if !comp[p] {
            let mut m = p * p;
            while m <= n {
                comp[m] = true;
                m += p;
            }
        }
        p += 1;
    }
    let mut sum = 0u64;
    for i in 2..=n {
        if !comp[i] { sum += i as u64; }
    }
    sum
}

#[cfg(target_arch = "x86_64")]
fn bench_sieve_optimized() -> u64 {
    use std::arch::x86_64::*;
    let n = black_box(SIEVE_N);
    let limit = (n as f64).sqrt() as usize + 1;
    let mut small = [false; 1024];
    let mut primes = [0usize; 256];
    let mut nprimes = 0usize;
    let mut p = 3;
    while p <= limit {
        if !small[p] {
            if p > 7 {
                primes[nprimes] = p;
                nprimes += 1;
            }
            let mut m = p * p;
            while m <= limit {
                small[m] = true;
                m += 2 * p;
            }
        }
        p += 2;
    }
    let mut wheel = [0u8; 105 + 32];
    let mut i = 0usize;
    while i < 105 { wheel[i] = 1; i += 3; }
    i = 1;
    while i < 105 { wheel[i] = 1; i += 5; }
    i = 2;
    while i < 105 { wheel[i] = 1; i += 7; }
    wheel.copy_within(0..32, 105);

    const SEG_BYTES: usize = 32_736;
    let mut seg = [0u8; 32_768];
    let mut sum = 17u64; // 2 + 3 + 5 + 7
    let max_odd_idx = (n - 1) >> 1;
    let mut wpos = 0usize;

    unsafe {
        let vzero = _mm256_setzero_si256();
        let mut low = 1usize;
        while low <= max_odd_idx {
            let high = (low + SEG_BYTES - 1).min(max_odd_idx);
            let seg_len = high - low + 1;
            let fill_len = (seg_len + 31) & !31;
            let mut wp = wpos;
            let mut off = 0usize;
            while off < fill_len {
                let v = _mm256_loadu_si256(wheel.as_ptr().add(wp) as *const __m256i);
                _mm256_storeu_si256(seg.as_mut_ptr().add(off) as *mut __m256i, v);
                wp += 32;
                if wp >= 105 { wp -= 105; }
                off += 32;
            }
            wpos = (wpos + seg_len) % 105;

            let seg_val_lo = (low << 1) + 1;
            let seg_val_hi = (high << 1) + 1;
            let seg_ptr = seg.as_mut_ptr();
            for pi in 0..nprimes {
                let pr = *primes.get_unchecked(pi);
                let mut start = pr * pr;
                if start > seg_val_hi { break; }
                if start < seg_val_lo {
                    let rem = seg_val_lo % pr;
                    start = if rem == 0 { seg_val_lo } else { seg_val_lo + (pr - rem) };
                    if (start & 1) == 0 { start += pr; }
                }
                let mut idx = (start - seg_val_lo) >> 1;
                let pr2 = pr << 1;
                let pr3 = pr2 + pr;
                let pr4 = pr << 2;
                while idx + pr3 < seg_len {
                    *seg_ptr.add(idx) = 1;
                    *seg_ptr.add(idx + pr) = 1;
                    *seg_ptr.add(idx + pr2) = 1;
                    *seg_ptr.add(idx + pr3) = 1;
                    idx += pr4;
                }
                while idx < seg_len {
                    *seg_ptr.add(idx) = 1;
                    idx += pr;
                }
            }

            let full = seg_len & !31;
            let mut si = 0usize;
            while si < full {
                let mut m = _mm256_movemask_epi8(
                    _mm256_cmpeq_epi8(_mm256_loadu_si256(seg_ptr.add(si) as *const __m256i), vzero),
                ) as u32;
                if m != 0 {
                    let base_val = (seg_val_lo + (si << 1)) as u64;
                    while m != 0 {
                        sum += base_val + ((m.trailing_zeros() as u64) << 1);
                        m &= m - 1;
                    }
                }
                si += 32;
            }
            while si < seg_len {
                if *seg_ptr.add(si) == 0 {
                    sum += (seg_val_lo + (si << 1)) as u64;
                }
                si += 1;
            }
            low += SEG_BYTES;
        }
    }
    sum
}

#[cfg(target_arch = "aarch64")]
fn bench_sieve_optimized() -> u64 {
    use std::arch::aarch64::*;
    let n = black_box(SIEVE_N);
    let limit = (n as f64).sqrt() as usize + 1;
    let mut small = [false; 1024];
    let mut primes = [0usize; 256];
    let mut nprimes = 0usize;
    let mut p = 3;
    while p <= limit {
        if !small[p] {
            if p > 7 {
                primes[nprimes] = p;
                nprimes += 1;
            }
            let mut m = p * p;
            while m <= limit {
                small[m] = true;
                m += 2 * p;
            }
        }
        p += 2;
    }
    let mut wheel = [0u8; 105 + 32];
    let mut i = 0usize;
    while i < 105 { wheel[i] = 1; i += 3; }
    i = 1;
    while i < 105 { wheel[i] = 1; i += 5; }
    i = 2;
    while i < 105 { wheel[i] = 1; i += 7; }
    wheel.copy_within(0..32, 105);

    const SEG_BYTES: usize = 32_736;
    let mut seg = [0u8; 32_768];
    let mut sum = 17u64; // 2 + 3 + 5 + 7
    let max_odd_idx = (n - 1) >> 1;
    let mut wpos = 0usize;

    unsafe {
        let vzero = vdupq_n_u8(0);
        let bit_mask_arr: [u8; 16] = [1, 2, 4, 8, 16, 32, 64, 128, 1, 2, 4, 8, 16, 32, 64, 128];
        let bit_mask = vld1q_u8(bit_mask_arr.as_ptr());
        let mut low = 1usize;
        while low <= max_odd_idx {
            let high = (low + SEG_BYTES - 1).min(max_odd_idx);
            let seg_len = high - low + 1;
            let fill_len = (seg_len + 31) & !31;
            let mut wp = wpos;
            let mut off = 0usize;
            while off < fill_len {
                let v0 = vld1q_u8(wheel.as_ptr().add(wp));
                let v1 = vld1q_u8(wheel.as_ptr().add(wp + 16));
                vst1q_u8(seg.as_mut_ptr().add(off), v0);
                vst1q_u8(seg.as_mut_ptr().add(off + 16), v1);
                wp += 32;
                if wp >= 105 { wp -= 105; }
                off += 32;
            }
            wpos = (wpos + seg_len) % 105;

            let seg_val_lo = (low << 1) + 1;
            let seg_val_hi = (high << 1) + 1;
            let seg_ptr = seg.as_mut_ptr();
            for pi in 0..nprimes {
                let pr = *primes.get_unchecked(pi);
                let mut start = pr * pr;
                if start > seg_val_hi { break; }
                if start < seg_val_lo {
                    let rem = seg_val_lo % pr;
                    start = if rem == 0 { seg_val_lo } else { seg_val_lo + (pr - rem) };
                    if (start & 1) == 0 { start += pr; }
                }
                let mut idx = (start - seg_val_lo) >> 1;
                let pr2 = pr << 1;
                let pr3 = pr2 + pr;
                let pr4 = pr << 2;
                while idx + pr3 < seg_len {
                    *seg_ptr.add(idx) = 1;
                    *seg_ptr.add(idx + pr) = 1;
                    *seg_ptr.add(idx + pr2) = 1;
                    *seg_ptr.add(idx + pr3) = 1;
                    idx += pr4;
                }
                while idx < seg_len {
                    *seg_ptr.add(idx) = 1;
                    idx += pr;
                }
            }

            let full = seg_len & !31;
            let mut si = 0usize;
            while si < full {
                let eq0 = vceqq_u8(vld1q_u8(seg_ptr.add(si)), vzero);
                let eq1 = vceqq_u8(vld1q_u8(seg_ptr.add(si + 16)), vzero);
                let t0 = vandq_u8(eq0, bit_mask);
                let t1 = vandq_u8(eq1, bit_mask);
                let p0 = vpaddq_u8(t0, t1);
                let p1 = vpaddq_u8(p0, p0);
                let p2 = vpaddq_u8(p1, p1);
                let mut m = vgetq_lane_u32(vreinterpretq_u32_u8(p2), 0);
                if m != 0 {
                    let base_val = (seg_val_lo + (si << 1)) as u64;
                    while m != 0 {
                        sum += base_val + ((m.trailing_zeros() as u64) << 1);
                        m &= m - 1;
                    }
                }
                si += 32;
            }
            while si < seg_len {
                if *seg_ptr.add(si) == 0 {
                    sum += (seg_val_lo + (si << 1)) as u64;
                }
                si += 1;
            }
            low += SEG_BYTES;
        }
    }
    sum
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_sieve_optimized() -> u64 {
    bench_sieve_idiomatic()
}

// ============================================================================
// 2. SHA-256 on 256 KiB deterministic buffer
// ============================================================================
const SHA_LEN: usize = 262_144;

const SHA256_K: [u32; 64] = [
    0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
    0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
    0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
    0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
    0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
    0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
    0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2,
];

fn make_sha_buf() -> Vec<u8> {
    (0..SHA_LEN).map(|i| (((i * 131 + 17) ^ (i >> 3)) & 255) as u8).collect()
}

fn bench_sha256_idiomatic(buf: &[u8]) -> u64 {
    let buf = black_box(buf);
    let (mut h0, mut h1, mut h2, mut h3) = (0x6a09e667u32, 0xbb67ae85u32, 0x3c6ef372u32, 0xa54ff53au32);
    let (mut h4, mut h5, mut h6, mut h7) = (0x510e527fu32, 0x9b05688cu32, 0x1f83d9abu32, 0x5be0cd19u32);
    let mut w = [0u32; 64];

    for chunk in buf.chunks_exact(64) {
        for i in 0..16 {
            w[i] = u32::from_be_bytes([chunk[i*4], chunk[i*4+1], chunk[i*4+2], chunk[i*4+3]]);
        }
        for i in 16..64 {
            let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
            let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16].wrapping_add(s0).wrapping_add(w[i - 7]).wrapping_add(s1);
        }
        let (mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut h) = (h0, h1, h2, h3, h4, h5, h6, h7);
        for i in 0..64 {
            let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ ((!e) & g);
            let t1 = h.wrapping_add(s1).wrapping_add(ch).wrapping_add(SHA256_K[i]).wrapping_add(w[i]);
            let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let t2 = s0.wrapping_add(maj);
            h = g; g = f; f = e; e = d.wrapping_add(t1);
            d = c; c = b; b = a; a = t1.wrapping_add(t2);
        }
        h0 = h0.wrapping_add(a); h1 = h1.wrapping_add(b);
        h2 = h2.wrapping_add(c); h3 = h3.wrapping_add(d);
        h4 = h4.wrapping_add(e); h5 = h5.wrapping_add(f);
        h6 = h6.wrapping_add(g); h7 = h7.wrapping_add(h);
    }
    (((h0 as u64) << 32) | (h1 as u64)) ^ (((h2 as u64) << 32) | (h7 as u64))
}

#[inline(always)]
fn sha_rnd(a: u32, b: u32, c: u32, d: &mut u32, e: u32, f: u32, g: u32, h: &mut u32, ki: u32, wi: u32) {
    let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
    let ch = g ^ (e & (f ^ g));
    let t1 = (*h).wrapping_add(s1).wrapping_add(ch).wrapping_add(ki).wrapping_add(wi);
    let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
    let maj = (a & b) | (c & (a | b));
    *d = (*d).wrapping_add(t1);
    *h = t1.wrapping_add(s0).wrapping_add(maj);
}

#[inline(always)]
fn sha_sched(w: &mut [u32; 16], idx: usize) -> u32 {
    let w1 = w[(idx + 1) & 15];
    let w14 = w[(idx + 14) & 15];
    let s0 = w1.rotate_right(7) ^ w1.rotate_right(18) ^ (w1 >> 3);
    let s1 = w14.rotate_right(17) ^ w14.rotate_right(19) ^ (w14 >> 10);
    let v = w[idx & 15].wrapping_add(s0).wrapping_add(w[(idx + 9) & 15]).wrapping_add(s1);
    w[idx & 15] = v;
    v
}

fn bench_sha256_optimized(buf: &[u8]) -> u64 {
    let buf = black_box(buf);
    let (mut h0, mut h1, mut h2, mut h3) = (0x6a09e667u32, 0xbb67ae85u32, 0x3c6ef372u32, 0xa54ff53au32);
    let (mut h4, mut h5, mut h6, mut h7) = (0x510e527fu32, 0x9b05688cu32, 0x1f83d9abu32, 0x5be0cd19u32);
    let mut w = [0u32; 16];

    for chunk in buf.chunks_exact(64) {
        for i in 0..16 {
            w[i] = u32::from_be_bytes([chunk[i*4], chunk[i*4+1], chunk[i*4+2], chunk[i*4+3]]);
        }
        let (mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut h) = (h0, h1, h2, h3, h4, h5, h6, h7);
        for i in (0..16).step_by(8) {
            sha_rnd(a,b,c,&mut d,e,f,g,&mut h, SHA256_K[i],   w[i]);
            sha_rnd(h,a,b,&mut c,d,e,f,&mut g, SHA256_K[i+1], w[i+1]);
            sha_rnd(g,h,a,&mut b,c,d,e,&mut f, SHA256_K[i+2], w[i+2]);
            sha_rnd(f,g,h,&mut a,b,c,d,&mut e, SHA256_K[i+3], w[i+3]);
            sha_rnd(e,f,g,&mut h,a,b,c,&mut d, SHA256_K[i+4], w[i+4]);
            sha_rnd(d,e,f,&mut g,h,a,b,&mut c, SHA256_K[i+5], w[i+5]);
            sha_rnd(c,d,e,&mut f,g,h,a,&mut b, SHA256_K[i+6], w[i+6]);
            sha_rnd(b,c,d,&mut e,f,g,h,&mut a, SHA256_K[i+7], w[i+7]);
        }
        for i in (16..64).step_by(8) {
            let w0 = sha_sched(&mut w, i);     sha_rnd(a,b,c,&mut d,e,f,g,&mut h, SHA256_K[i],   w0);
            let w1 = sha_sched(&mut w, i + 1); sha_rnd(h,a,b,&mut c,d,e,f,&mut g, SHA256_K[i+1], w1);
            let w2 = sha_sched(&mut w, i + 2); sha_rnd(g,h,a,&mut b,c,d,e,&mut f, SHA256_K[i+2], w2);
            let w3 = sha_sched(&mut w, i + 3); sha_rnd(f,g,h,&mut a,b,c,d,&mut e, SHA256_K[i+3], w3);
            let w4 = sha_sched(&mut w, i + 4); sha_rnd(e,f,g,&mut h,a,b,c,&mut d, SHA256_K[i+4], w4);
            let w5 = sha_sched(&mut w, i + 5); sha_rnd(d,e,f,&mut g,h,a,b,&mut c, SHA256_K[i+5], w5);
            let w6 = sha_sched(&mut w, i + 6); sha_rnd(c,d,e,&mut f,g,h,a,&mut b, SHA256_K[i+6], w6);
            let w7 = sha_sched(&mut w, i + 7); sha_rnd(b,c,d,&mut e,f,g,h,&mut a, SHA256_K[i+7], w7);
        }
        h0 = h0.wrapping_add(a); h1 = h1.wrapping_add(b);
        h2 = h2.wrapping_add(c); h3 = h3.wrapping_add(d);
        h4 = h4.wrapping_add(e); h5 = h5.wrapping_add(f);
        h6 = h6.wrapping_add(g); h7 = h7.wrapping_add(h);
    }
    (((h0 as u64) << 32) | (h1 as u64)) ^ (((h2 as u64) << 32) | (h7 as u64))
}

// ============================================================================
// 3. ChaCha20 Stream Cipher (16,384 blocks = 1 MiB)
// ============================================================================
const CHACHA_BLOCKS: u32 = 16_384;

#[inline(always)]
fn chacha_qr(s: &mut [u32; 16], a: usize, b: usize, c: usize, d: usize) {
    s[a] = s[a].wrapping_add(s[b]); s[d] = (s[d] ^ s[a]).rotate_left(16);
    s[c] = s[c].wrapping_add(s[d]); s[b] = (s[b] ^ s[c]).rotate_left(12);
    s[a] = s[a].wrapping_add(s[b]); s[d] = (s[d] ^ s[a]).rotate_left(8);
    s[c] = s[c].wrapping_add(s[d]); s[b] = (s[b] ^ s[c]).rotate_left(7);
}

fn bench_chacha20_idiomatic() -> u64 {
    let blocks = black_box(CHACHA_BLOCKS);
    let mut base: [u32; 16] = [
        0x61707865, 0x3320646e, 0x79622d32, 0x6b206574,
        0x03020100, 0x07060504, 0x0b0a0908, 0x0f0e0d0c,
        0x13121110, 0x17161514, 0x1b1a1918, 0x1f1e1d1c,
        0, 0x09000000, 0x4a000000, 0x00000000,
    ];
    let mut acc = 0u64;
    for blk in 0..blocks {
        base[12] = blk;
        let mut x = base;
        for _ in 0..10 {
            chacha_qr(&mut x, 0, 4, 8, 12);
            chacha_qr(&mut x, 1, 5, 9, 13);
            chacha_qr(&mut x, 2, 6, 10, 14);
            chacha_qr(&mut x, 3, 7, 11, 15);
            chacha_qr(&mut x, 0, 5, 10, 15);
            chacha_qr(&mut x, 1, 6, 11, 12);
            chacha_qr(&mut x, 2, 7, 8, 13);
            chacha_qr(&mut x, 3, 4, 9, 14);
        }
        for i in (0..16).step_by(2) {
            let lo = x[i].wrapping_add(base[i]) as u64;
            let hi = x[i + 1].wrapping_add(base[i + 1]) as u64;
            acc ^= lo | (hi << 32);
        }
    }
    acc
}

#[cfg(target_arch = "x86_64")]
fn bench_chacha20_optimized() -> u64 {
    use std::arch::x86_64::*;
    let blocks = black_box(CHACHA_BLOCKS);
    let base: [u32; 16] = [
        0x61707865, 0x3320646e, 0x79622d32, 0x6b206574,
        0x03020100, 0x07060504, 0x0b0a0908, 0x0f0e0d0c,
        0x13121110, 0x17161514, 0x1b1a1918, 0x1f1e1d1c,
        0, 0x09000000, 0x4a000000, 0x00000000,
    ];

    macro_rules! rotl {
        ($x:expr, $n:expr) => {
            _mm256_or_si256(_mm256_slli_epi32($x, $n), _mm256_srli_epi32($x, 32 - $n))
        };
    }
    macro_rules! qr {
        ($a:expr, $b:expr, $c:expr, $d:expr) => {
            $a = _mm256_add_epi32($a, $b); $d = rotl!(_mm256_xor_si256($d, $a), 16);
            $c = _mm256_add_epi32($c, $d); $b = rotl!(_mm256_xor_si256($b, $c), 12);
            $a = _mm256_add_epi32($a, $b); $d = rotl!(_mm256_xor_si256($d, $a), 8);
            $c = _mm256_add_epi32($c, $d); $b = rotl!(_mm256_xor_si256($b, $c), 7);
        };
    }

    unsafe {
        let voff = _mm256_set_epi32(7, 6, 5, 4, 3, 2, 1, 0);
        let mut acc_lo = _mm256_setzero_si256();
        let mut acc_hi = _mm256_setzero_si256();
        let s0 = _mm256_set1_epi32(base[0] as i32); let s1 = _mm256_set1_epi32(base[1] as i32);
        let s2 = _mm256_set1_epi32(base[2] as i32); let s3 = _mm256_set1_epi32(base[3] as i32);
        let s4 = _mm256_set1_epi32(base[4] as i32); let s5 = _mm256_set1_epi32(base[5] as i32);
        let s6 = _mm256_set1_epi32(base[6] as i32); let s7 = _mm256_set1_epi32(base[7] as i32);
        let s8 = _mm256_set1_epi32(base[8] as i32); let s9 = _mm256_set1_epi32(base[9] as i32);
        let s10 = _mm256_set1_epi32(base[10] as i32); let s11 = _mm256_set1_epi32(base[11] as i32);
        let s13 = _mm256_set1_epi32(base[13] as i32); let s14 = _mm256_set1_epi32(base[14] as i32);
        let s15 = _mm256_set1_epi32(base[15] as i32);

        for blk in (0..blocks).step_by(8) {
            let s12 = _mm256_add_epi32(_mm256_set1_epi32(blk as i32), voff);
            let (mut x0, mut x1, mut x2, mut x3) = (s0, s1, s2, s3);
            let (mut x4, mut x5, mut x6, mut x7) = (s4, s5, s6, s7);
            let (mut x8, mut x9, mut x10, mut x11) = (s8, s9, s10, s11);
            let (mut x12, mut x13, mut x14, mut x15) = (s12, s13, s14, s15);
            for _ in 0..10 {
                qr!(x0, x4, x8, x12);  qr!(x1, x5, x9, x13);
                qr!(x2, x6, x10, x14); qr!(x3, x7, x11, x15);
                qr!(x0, x5, x10, x15); qr!(x1, x6, x11, x12);
                qr!(x2, x7, x8, x13);  qr!(x3, x4, x9, x14);
            }
            x0 = _mm256_add_epi32(x0, s0); x1 = _mm256_add_epi32(x1, s1);
            x2 = _mm256_add_epi32(x2, s2); x3 = _mm256_add_epi32(x3, s3);
            x4 = _mm256_add_epi32(x4, s4); x5 = _mm256_add_epi32(x5, s5);
            x6 = _mm256_add_epi32(x6, s6); x7 = _mm256_add_epi32(x7, s7);
            x8 = _mm256_add_epi32(x8, s8); x9 = _mm256_add_epi32(x9, s9);
            x10 = _mm256_add_epi32(x10, s10); x11 = _mm256_add_epi32(x11, s11);
            x12 = _mm256_add_epi32(x12, s12); x13 = _mm256_add_epi32(x13, s13);
            x14 = _mm256_add_epi32(x14, s14); x15 = _mm256_add_epi32(x15, s15);

            let ev = _mm256_xor_si256(
                _mm256_xor_si256(_mm256_xor_si256(x0, x2), _mm256_xor_si256(x4, x6)),
                _mm256_xor_si256(_mm256_xor_si256(x8, x10), _mm256_xor_si256(x12, x14)),
            );
            let od = _mm256_xor_si256(
                _mm256_xor_si256(_mm256_xor_si256(x1, x3), _mm256_xor_si256(x5, x7)),
                _mm256_xor_si256(_mm256_xor_si256(x9, x11), _mm256_xor_si256(x13, x15)),
            );
            acc_lo = _mm256_xor_si256(acc_lo, ev);
            acc_hi = _mm256_xor_si256(acc_hi, od);
        }
        let mut lo_a = [0u32; 8];
        let mut hi_a = [0u32; 8];
        _mm256_storeu_si256(lo_a.as_mut_ptr() as *mut __m256i, acc_lo);
        _mm256_storeu_si256(hi_a.as_mut_ptr() as *mut __m256i, acc_hi);
        let (mut fl, mut fh) = (0u32, 0u32);
        for i in 0..8 { fl ^= lo_a[i]; fh ^= hi_a[i]; }
        (fl as u64) | ((fh as u64) << 32)
    }
}

#[cfg(target_arch = "aarch64")]
fn bench_chacha20_optimized() -> u64 {
    use std::arch::aarch64::*;
    let blocks = black_box(CHACHA_BLOCKS);
    let base: [u32; 16] = [
        0x61707865, 0x3320646e, 0x79622d32, 0x6b206574,
        0x03020100, 0x07060504, 0x0b0a0908, 0x0f0e0d0c,
        0x13121110, 0x17161514, 0x1b1a1918, 0x1f1e1d1c,
        0, 0x09000000, 0x4a000000, 0x00000000,
    ];

    macro_rules! rotl16 {
        ($x:expr) => {
            vreinterpretq_u32_u16(vrev32q_u16(vreinterpretq_u16_u32($x)))
        };
    }
    macro_rules! rotl {
        ($x:expr, $n:expr) => {{
            let _v = $x;
            vsriq_n_u32::<{ 32 - $n }>(vshlq_n_u32::<$n>(_v), _v)
        }};
    }
    macro_rules! qr {
        ($a:expr, $b:expr, $c:expr, $d:expr) => {
            $a = vaddq_u32($a, $b); $d = rotl16!(veorq_u32($d, $a));
            $c = vaddq_u32($c, $d); $b = rotl!(veorq_u32($b, $c), 12);
            $a = vaddq_u32($a, $b); $d = rotl!(veorq_u32($d, $a), 8);
            $c = vaddq_u32($c, $d); $b = rotl!(veorq_u32($b, $c), 7);
        };
    }

    unsafe {
        let voff = vld1q_u32([0u32, 1, 2, 3].as_ptr());
        let mut acc_lo = vdupq_n_u32(0);
        let mut acc_hi = vdupq_n_u32(0);
        let s0 = vdupq_n_u32(base[0]); let s1 = vdupq_n_u32(base[1]);
        let s2 = vdupq_n_u32(base[2]); let s3 = vdupq_n_u32(base[3]);
        let s4 = vdupq_n_u32(base[4]); let s5 = vdupq_n_u32(base[5]);
        let s6 = vdupq_n_u32(base[6]); let s7 = vdupq_n_u32(base[7]);
        let s8 = vdupq_n_u32(base[8]); let s9 = vdupq_n_u32(base[9]);
        let s10 = vdupq_n_u32(base[10]); let s11 = vdupq_n_u32(base[11]);
        let s13 = vdupq_n_u32(base[13]); let s14 = vdupq_n_u32(base[14]);
        let s15 = vdupq_n_u32(base[15]);

        for blk in (0..blocks).step_by(4) {
            let s12 = vaddq_u32(vdupq_n_u32(blk), voff);
            let (mut x0, mut x1, mut x2, mut x3) = (s0, s1, s2, s3);
            let (mut x4, mut x5, mut x6, mut x7) = (s4, s5, s6, s7);
            let (mut x8, mut x9, mut x10, mut x11) = (s8, s9, s10, s11);
            let (mut x12, mut x13, mut x14, mut x15) = (s12, s13, s14, s15);
            for _ in 0..10 {
                qr!(x0, x4, x8, x12);  qr!(x1, x5, x9, x13);
                qr!(x2, x6, x10, x14); qr!(x3, x7, x11, x15);
                qr!(x0, x5, x10, x15); qr!(x1, x6, x11, x12);
                qr!(x2, x7, x8, x13);  qr!(x3, x4, x9, x14);
            }
            x0 = vaddq_u32(x0, s0); x1 = vaddq_u32(x1, s1);
            x2 = vaddq_u32(x2, s2); x3 = vaddq_u32(x3, s3);
            x4 = vaddq_u32(x4, s4); x5 = vaddq_u32(x5, s5);
            x6 = vaddq_u32(x6, s6); x7 = vaddq_u32(x7, s7);
            x8 = vaddq_u32(x8, s8); x9 = vaddq_u32(x9, s9);
            x10 = vaddq_u32(x10, s10); x11 = vaddq_u32(x11, s11);
            x12 = vaddq_u32(x12, s12); x13 = vaddq_u32(x13, s13);
            x14 = vaddq_u32(x14, s14); x15 = vaddq_u32(x15, s15);

            let ev = veorq_u32(
                veorq_u32(veorq_u32(x0, x2), veorq_u32(x4, x6)),
                veorq_u32(veorq_u32(x8, x10), veorq_u32(x12, x14)),
            );
            let od = veorq_u32(
                veorq_u32(veorq_u32(x1, x3), veorq_u32(x5, x7)),
                veorq_u32(veorq_u32(x9, x11), veorq_u32(x13, x15)),
            );
            acc_lo = veorq_u32(acc_lo, ev);
            acc_hi = veorq_u32(acc_hi, od);
        }
        let fl = vgetq_lane_u32(acc_lo, 0)
            ^ vgetq_lane_u32(acc_lo, 1)
            ^ vgetq_lane_u32(acc_lo, 2)
            ^ vgetq_lane_u32(acc_lo, 3);
        let fh = vgetq_lane_u32(acc_hi, 0)
            ^ vgetq_lane_u32(acc_hi, 1)
            ^ vgetq_lane_u32(acc_hi, 2)
            ^ vgetq_lane_u32(acc_hi, 3);
        (fl as u64) | ((fh as u64) << 32)
    }
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_chacha20_optimized() -> u64 {
    bench_chacha20_idiomatic()
}

// ============================================================================
// 4. Iterative Radix-2 Cooley-Tukey FFT (N = 8,192 complex f64)
// ============================================================================
const FFT_N: usize = 8192;
const FFT_PI: f64 = 3.14159265358979323846;

#[inline(always)]
fn poly_cos(x: f64) -> f64 {
    let x2 = x * x;
    1.0 + x2 * (-0.5 + x2 * (0.041666666666666664 + x2 * (-0.001388888888888889
        + x2 * (0.0000248015873015873 + x2 * (-2.755731922398589e-7 + x2 * 2.08767569878681e-9)))))
}

#[inline(always)]
fn poly_sin(x: f64) -> f64 {
    let x2 = x * x;
    x * (1.0 + x2 * (-0.16666666666666666 + x2 * (0.008333333333333333
        + x2 * (-0.0001984126984126984 + x2 * (2.755731922398589e-6
        + x2 * (-2.505210838544172e-8 + x2 * 1.6059043836821613e-10))))))
}

#[inline(always)]
fn trig_angle(theta: f64) -> (f64, f64) {
    if theta < -FFT_PI * 0.5 {
        let a = theta + FFT_PI;
        (-poly_cos(a), -poly_sin(a))
    } else {
        (poly_cos(theta), poly_sin(theta))
    }
}

fn fft_fill_input(re: &mut [f64], im: &mut [f64]) {
    for i in 0..re.len() {
        re[i] = (((i * 37 + 13) & 255) as i32 - 128) as f64 * 0.0078125;
        im[i] = (((i * 73 + 29) & 255) as i32 - 128) as f64 * 0.0078125;
    }
}

fn bench_fft_idiomatic(re: &mut [f64], im: &mut [f64]) -> u64 {
    let n = black_box(FFT_N);
    fft_fill_input(re, im);
    let mut j = 0usize;
    for i in 1..n {
        let mut bit = n >> 1;
        while (j & bit) != 0 { j ^= bit; bit >>= 1; }
        j ^= bit;
        if i < j {
            re.swap(i, j);
            im.swap(i, j);
        }
    }
    let mut len = 2;
    while len <= n {
        let half = len >> 1;
        let (wlen_r, wlen_i) = trig_angle(-2.0 * FFT_PI / len as f64);
        for i in (0..n).step_by(len) {
            let (mut wr, mut wi) = (1.0, 0.0);
            for k in 0..half {
                let u = i + k;
                let v = u + half;
                let vr = re[v] * wr - im[v] * wi;
                let vi = re[v] * wi + im[v] * wr;
                re[v] = re[u] - vr;
                im[v] = im[u] - vi;
                re[u] += vr;
                im[u] += vi;
                let nwr = wr * wlen_r - wi * wlen_i;
                wi = wr * wlen_i + wi * wlen_r;
                wr = nwr;
            }
        }
        len <<= 1;
    }
    let acc: f64 = re.iter().zip(im.iter()).map(|(r, i)| r.abs() + i.abs()).sum();
    (acc * 100.0).round() as u64
}

#[cfg(target_arch = "x86_64")]
fn bench_fft_optimized(re: &mut [f64], im: &mut [f64], tw_r: &[f64], tw_i: &[f64]) -> u64 {
    use std::arch::x86_64::*;
    let n = black_box(FFT_N);
    fft_fill_input(re, im);
    let mut j = 0usize;
    for i in 1..n {
        let mut bit = n >> 1;
        while (j & bit) != 0 { j ^= bit; bit >>= 1; }
        j ^= bit;
        if i < j {
            re.swap(i, j);
            im.swap(i, j);
        }
    }
    for i in (0..n).step_by(4) {
        let (r0, i0) = (re[i], im[i]);
        let (r1, i1) = (re[i + 1], im[i + 1]);
        let (r2, i2) = (re[i + 2], im[i + 2]);
        let (r3, i3) = (re[i + 3], im[i + 3]);
        let (a0r, a0i) = (r0 + r1, i0 + i1);
        let (a1r, a1i) = (r0 - r1, i0 - i1);
        let (a2r, a2i) = (r2 + r3, i2 + i3);
        let (a3r, a3i) = (r2 - r3, i2 - i3);
        re[i] = a0r + a2r; im[i] = a0i + a2i;
        re[i + 2] = a0r - a2r; im[i + 2] = a0i - a2i;
        re[i + 1] = a1r + a3i; im[i + 1] = a1i - a3r;
        re[i + 3] = a1r - a3i; im[i + 3] = a1i + a3r;
    }
    unsafe {
        let mut len = 8;
        while len <= n {
            let half = len >> 1;
            let twr = tw_r.as_ptr().add(half);
            let twi = tw_i.as_ptr().add(half);
            for i in (0..n).step_by(len) {
                for k in (0..half).step_by(4) {
                    let wr = _mm256_loadu_pd(twr.add(k));
                    let wi = _mm256_loadu_pd(twi.add(k));
                    let ur = _mm256_loadu_pd(re.as_ptr().add(i + k));
                    let ui = _mm256_loadu_pd(im.as_ptr().add(i + k));
                    let vr = _mm256_loadu_pd(re.as_ptr().add(i + k + half));
                    let vi = _mm256_loadu_pd(im.as_ptr().add(i + k + half));
                    let tr = _mm256_fmsub_pd(vr, wr, _mm256_mul_pd(vi, wi));
                    let ti = _mm256_fmadd_pd(vr, wi, _mm256_mul_pd(vi, wr));
                    _mm256_storeu_pd(re.as_mut_ptr().add(i + k), _mm256_add_pd(ur, tr));
                    _mm256_storeu_pd(im.as_mut_ptr().add(i + k), _mm256_add_pd(ui, ti));
                    _mm256_storeu_pd(re.as_mut_ptr().add(i + k + half), _mm256_sub_pd(ur, tr));
                    _mm256_storeu_pd(im.as_mut_ptr().add(i + k + half), _mm256_sub_pd(ui, ti));
                }
            }
            len <<= 1;
        }
    }
    let acc: f64 = re.iter().zip(im.iter()).map(|(r, i)| r.abs() + i.abs()).sum();
    (acc * 100.0).round() as u64
}

#[cfg(target_arch = "aarch64")]
fn bench_fft_optimized(re: &mut [f64], im: &mut [f64], tw_r: &[f64], tw_i: &[f64]) -> u64 {
    use std::arch::aarch64::*;
    let n = black_box(FFT_N);
    fft_fill_input(re, im);
    let mut j = 0usize;
    for i in 1..n {
        let mut bit = n >> 1;
        while (j & bit) != 0 { j ^= bit; bit >>= 1; }
        j ^= bit;
        if i < j {
            re.swap(i, j);
            im.swap(i, j);
        }
    }
    for i in (0..n).step_by(4) {
        let (r0, i0) = (re[i], im[i]);
        let (r1, i1) = (re[i + 1], im[i + 1]);
        let (r2, i2) = (re[i + 2], im[i + 2]);
        let (r3, i3) = (re[i + 3], im[i + 3]);
        let (a0r, a0i) = (r0 + r1, i0 + i1);
        let (a1r, a1i) = (r0 - r1, i0 - i1);
        let (a2r, a2i) = (r2 + r3, i2 + i3);
        let (a3r, a3i) = (r2 - r3, i2 - i3);
        re[i] = a0r + a2r; im[i] = a0i + a2i;
        re[i + 2] = a0r - a2r; im[i + 2] = a0i - a2i;
        re[i + 1] = a1r + a3i; im[i + 1] = a1i - a3r;
        re[i + 3] = a1r - a3i; im[i + 3] = a1i + a3r;
    }
    unsafe {
        let mut len = 8;
        while len <= n {
            let half = len >> 1;
            let twr = tw_r.as_ptr().add(half);
            let twi = tw_i.as_ptr().add(half);
            let rep = re.as_mut_ptr();
            let imp = im.as_mut_ptr();
            for i in (0..n).step_by(len) {
                for k in (0..half).step_by(4) {
                    let wr0 = vld1q_f64(twr.add(k));
                    let wi0 = vld1q_f64(twi.add(k));
                    let wr1 = vld1q_f64(twr.add(k + 2));
                    let wi1 = vld1q_f64(twi.add(k + 2));
                    let ur0 = vld1q_f64(rep.add(i + k));
                    let ui0 = vld1q_f64(imp.add(i + k));
                    let vr0 = vld1q_f64(rep.add(i + k + half));
                    let vi0 = vld1q_f64(imp.add(i + k + half));
                    let ur1 = vld1q_f64(rep.add(i + k + 2));
                    let ui1 = vld1q_f64(imp.add(i + k + 2));
                    let vr1 = vld1q_f64(rep.add(i + k + half + 2));
                    let vi1 = vld1q_f64(imp.add(i + k + half + 2));
                    let tr0 = vfmsq_f64(vmulq_f64(vr0, wr0), vi0, wi0);
                    let ti0 = vfmaq_f64(vmulq_f64(vi0, wr0), vr0, wi0);
                    let tr1 = vfmsq_f64(vmulq_f64(vr1, wr1), vi1, wi1);
                    let ti1 = vfmaq_f64(vmulq_f64(vi1, wr1), vr1, wi1);
                    vst1q_f64(rep.add(i + k), vaddq_f64(ur0, tr0));
                    vst1q_f64(imp.add(i + k), vaddq_f64(ui0, ti0));
                    vst1q_f64(rep.add(i + k + half), vsubq_f64(ur0, tr0));
                    vst1q_f64(imp.add(i + k + half), vsubq_f64(ui0, ti0));
                    vst1q_f64(rep.add(i + k + 2), vaddq_f64(ur1, tr1));
                    vst1q_f64(imp.add(i + k + 2), vaddq_f64(ui1, ti1));
                    vst1q_f64(rep.add(i + k + half + 2), vsubq_f64(ur1, tr1));
                    vst1q_f64(imp.add(i + k + half + 2), vsubq_f64(ui1, ti1));
                }
            }
            len <<= 1;
        }
        let mut acc0 = vdupq_n_f64(0.0);
        let mut acc1 = vdupq_n_f64(0.0);
        for i in (0..n).step_by(4) {
            acc0 = vaddq_f64(acc0, vaddq_f64(vabsq_f64(vld1q_f64(re.as_ptr().add(i))), vabsq_f64(vld1q_f64(im.as_ptr().add(i)))));
            acc1 = vaddq_f64(acc1, vaddq_f64(vabsq_f64(vld1q_f64(re.as_ptr().add(i + 2))), vabsq_f64(vld1q_f64(im.as_ptr().add(i + 2)))));
        }
        (vaddvq_f64(vaddq_f64(acc0, acc1)) * 100.0).round() as u64
    }
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_fft_optimized(re: &mut [f64], im: &mut [f64], _tw_r: &[f64], _tw_i: &[f64]) -> u64 {
    bench_fft_idiomatic(re, im)
}

fn main() {
    let sha_buf = make_sha_buf();
    let mut re = vec![0.0; FFT_N];
    let mut im = vec![0.0; FFT_N];
    let mut tw_r = vec![0.0; FFT_N];
    let mut tw_i = vec![0.0; FFT_N];
    let mut half = 4usize;
    while half <= FFT_N / 2 {
        let len_f = (half << 1) as f64;
        for k in 0..half {
            let (c, s) = trig_angle(-2.0 * FFT_PI * k as f64 / len_f);
            tw_r[half + k] = c;
            tw_i[half + k] = s;
        }
        half <<= 1;
    }

    bench_run("sieve", "idiomatic", bench_sieve_idiomatic, 15_000_000, 15);
    bench_run("sieve", "optimized", bench_sieve_optimized, 15_000_000, 15);
    bench_run("sha256", "idiomatic", || bench_sha256_idiomatic(&sha_buf), 15_000_000, 15);
    bench_run("sha256", "optimized", || bench_sha256_optimized(&sha_buf), 15_000_000, 15);
    bench_run("chacha20", "idiomatic", bench_chacha20_idiomatic, 15_000_000, 15);
    bench_run("chacha20", "optimized", bench_chacha20_optimized, 15_000_000, 15);
    bench_run("fft", "idiomatic", || bench_fft_idiomatic(&mut re, &mut im), 15_000_000, 15);
    bench_run("fft", "optimized", || bench_fft_optimized(&mut re, &mut im, &tw_r, &tw_i), 15_000_000, 15);
}

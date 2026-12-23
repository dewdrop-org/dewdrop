#[path = "bench_common.rs"]
mod bench_common;
use bench_common::{bench_run, splitmix64_next};
use std::hint::black_box;

// Suite 15: BLAKE3, Interval Trees, Gorilla Compression & Combinatorics
// 1. blake3         (256 KiB = 256 chunks x 1024 B: scalar compress/round vs 8-chunk AVX2 / unrolled 7-round)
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

const B3_IV: [u32; 8] = [
    0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
    0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
];

const B3_PERM: [usize; 16] = [2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8];

const B3_MSG_SCHED: [[usize; 16]; 7] = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15],
    [2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8],
    [3, 4, 10, 12, 13, 2, 7, 14, 6, 5, 9, 0, 11, 15, 8, 1],
    [10, 7, 12, 9, 14, 3, 13, 15, 4, 0, 11, 2, 5, 8, 1, 6],
    [12, 13, 9, 11, 15, 10, 14, 8, 7, 2, 5, 3, 0, 1, 6, 4],
    [9, 14, 11, 5, 8, 12, 15, 1, 13, 3, 0, 10, 2, 6, 4, 7],
    [11, 15, 5, 0, 1, 9, 8, 6, 14, 10, 2, 12, 3, 4, 7, 13],
];

fn blake3_make() -> Vec<u8> {
    let mut msg = vec![0u8; B3_LEN];
    let mut seed = 0u64;
    let mut i = 0usize;
    while i < B3_LEN {
        let r = splitmix64_next(&mut seed);
        msg[i..i + 8].copy_from_slice(&r.to_le_bytes());
        i += 8;
    }
    msg
}

#[inline(always)]
fn b3_digest_checksum(cv: &[u32]) -> u64 {
    let h0 = (cv[0] as u64) | ((cv[1] as u64) << 32);
    let h1 = (cv[2] as u64) | ((cv[3] as u64) << 32);
    let h2 = (cv[4] as u64) | ((cv[5] as u64) << 32);
    let h3 = (cv[6] as u64) | ((cv[7] as u64) << 32);
    h0 ^ h1.wrapping_mul(0x9e3779b97f4a7c15)
        ^ h2.wrapping_mul(0xbf58476d1ce4e5b9)
        ^ h3.wrapping_mul(0x94d049bb133111eb)
}

#[inline(always)]
fn b3_g_idiom(v: &mut [u32; 16], a: usize, b: usize, c: usize, d: usize, x: u32, y: u32) {
    v[a] = v[a].wrapping_add(v[b]).wrapping_add(x);
    v[d] = (v[d] ^ v[a]).rotate_right(16);
    v[c] = v[c].wrapping_add(v[d]);
    v[b] = (v[b] ^ v[c]).rotate_right(12);
    v[a] = v[a].wrapping_add(v[b]).wrapping_add(y);
    v[d] = (v[d] ^ v[a]).rotate_right(8);
    v[c] = v[c].wrapping_add(v[d]);
    v[b] = (v[b] ^ v[c]).rotate_right(7);
}

fn b3_compress_idiom(cv: &mut [u32; 8], block: &[u32; 16], counter: u64, len: u32, flags: u32) {
    let mut v = [
        cv[0], cv[1], cv[2], cv[3], cv[4], cv[5], cv[6], cv[7],
        B3_IV[0], B3_IV[1], B3_IV[2], B3_IV[3],
        counter as u32, (counter >> 32) as u32, len, flags,
    ];
    let mut m = *block;
    for _ in 0..7 {
        b3_g_idiom(&mut v, 0, 4, 8, 12, m[0], m[1]);
        b3_g_idiom(&mut v, 1, 5, 9, 13, m[2], m[3]);
        b3_g_idiom(&mut v, 2, 6, 10, 14, m[4], m[5]);
        b3_g_idiom(&mut v, 3, 7, 11, 15, m[6], m[7]);
        b3_g_idiom(&mut v, 0, 5, 10, 15, m[8], m[9]);
        b3_g_idiom(&mut v, 1, 6, 11, 12, m[10], m[11]);
        b3_g_idiom(&mut v, 2, 7, 8, 13, m[12], m[13]);
        b3_g_idiom(&mut v, 3, 4, 9, 14, m[14], m[15]);
        let mut perm = [0u32; 16];
        for i in 0..16 {
            perm[i] = m[B3_PERM[i]];
        }
        m = perm;
    }
    for i in 0..8 {
        cv[i] = v[i] ^ v[i + 8];
    }
}

fn bench_blake3_idiomatic(msg: &[u8]) -> u64 {
    let mut cvs = vec![0u32; B3_CHUNKS * 8];
    for c in 0..B3_CHUNKS {
        let mut cv = B3_IV;
        let chunk = &msg[c * B3_CHUNK_BYTES..(c + 1) * B3_CHUNK_BYTES];
        for b in 0..16usize {
            let blk = &chunk[b * 64..(b + 1) * 64];
            let mut words = [0u32; 16];
            for i in 0..16 {
                let off = i * 4;
                words[i] = (blk[off] as u32)
                    | ((blk[off + 1] as u32) << 8)
                    | ((blk[off + 2] as u32) << 16)
                    | ((blk[off + 3] as u32) << 24);
            }
            let flags = (if b == 0 { B3_CHUNK_START } else { 0 })
                | (if b == 15 { B3_CHUNK_END } else { 0 });
            b3_compress_idiom(&mut cv, &words, c as u64, 64, flags);
        }
        cvs[c * 8..(c + 1) * 8].copy_from_slice(&cv);
    }

    let mut count = B3_CHUNKS;
    while count > 1 {
        let half = count >> 1;
        let flags = B3_PARENT | if half == 1 { B3_ROOT } else { 0 };
        for i in 0..half {
            let mut children = [0u32; 16];
            children[0..8].copy_from_slice(&cvs[(2 * i) * 8..(2 * i + 1) * 8]);
            children[8..16].copy_from_slice(&cvs[(2 * i + 1) * 8..(2 * i + 2) * 8]);
            let mut cv = B3_IV;
            b3_compress_idiom(&mut cv, &children, 0, 64, flags);
            cvs[i * 8..(i + 1) * 8].copy_from_slice(&cv);
        }
        count = half;
    }
    b3_digest_checksum(&cvs[0..8])
}

#[inline(always)]
fn b3_g_scalar(a: &mut u32, b: &mut u32, c: &mut u32, d: &mut u32, x: u32, y: u32) {
    *a = a.wrapping_add(*b).wrapping_add(x);
    *d = (*d ^ *a).rotate_right(16);
    *c = c.wrapping_add(*d);
    *b = (*b ^ *c).rotate_right(12);
    *a = a.wrapping_add(*b).wrapping_add(y);
    *d = (*d ^ *a).rotate_right(8);
    *c = c.wrapping_add(*d);
    *b = (*b ^ *c).rotate_right(7);
}

#[inline(always)]
fn b3_compress_scalar_opt(
    cv: &mut [u32; 8], m: &[u32; 16], counter_lo: u32, counter_hi: u32, len: u32, flags: u32,
) {
    let (mut v0, mut v1, mut v2, mut v3) = (cv[0], cv[1], cv[2], cv[3]);
    let (mut v4, mut v5, mut v6, mut v7) = (cv[4], cv[5], cv[6], cv[7]);
    let (mut v8, mut v9, mut v10, mut v11) = (B3_IV[0], B3_IV[1], B3_IV[2], B3_IV[3]);
    let (mut v12, mut v13, mut v14, mut v15) = (counter_lo, counter_hi, len, flags);

    for r in 0..7 {
        let s = &B3_MSG_SCHED[r];
        b3_g_scalar(&mut v0, &mut v4, &mut v8, &mut v12, m[s[0]], m[s[1]]);
        b3_g_scalar(&mut v1, &mut v5, &mut v9, &mut v13, m[s[2]], m[s[3]]);
        b3_g_scalar(&mut v2, &mut v6, &mut v10, &mut v14, m[s[4]], m[s[5]]);
        b3_g_scalar(&mut v3, &mut v7, &mut v11, &mut v15, m[s[6]], m[s[7]]);
        b3_g_scalar(&mut v0, &mut v5, &mut v10, &mut v15, m[s[8]], m[s[9]]);
        b3_g_scalar(&mut v1, &mut v6, &mut v11, &mut v12, m[s[10]], m[s[11]]);
        b3_g_scalar(&mut v2, &mut v7, &mut v8, &mut v13, m[s[12]], m[s[13]]);
        b3_g_scalar(&mut v3, &mut v4, &mut v9, &mut v14, m[s[14]], m[s[15]]);
    }

    cv[0] = v0 ^ v8;
    cv[1] = v1 ^ v9;
    cv[2] = v2 ^ v10;
    cv[3] = v3 ^ v11;
    cv[4] = v4 ^ v12;
    cv[5] = v5 ^ v13;
    cv[6] = v6 ^ v14;
    cv[7] = v7 ^ v15;
}

#[cfg(target_arch = "x86_64")]
#[inline(always)]
unsafe fn b3_hash_8chunks_avx2(base: *const u8, c0: u32, out_cvs: *mut u32) {
    use std::arch::x86_64::*;

    #[inline(always)]
    unsafe fn rotr16(x: __m256i) -> __m256i {
        let m = _mm256_setr_epi8(
            2, 3, 0, 1, 6, 7, 4, 5, 10, 11, 8, 9, 14, 15, 12, 13,
            2, 3, 0, 1, 6, 7, 4, 5, 10, 11, 8, 9, 14, 15, 12, 13,
        );
        _mm256_shuffle_epi8(x, m)
    }
    #[inline(always)]
    unsafe fn rotr8(x: __m256i) -> __m256i {
        let m = _mm256_setr_epi8(
            1, 2, 3, 0, 5, 6, 7, 4, 9, 10, 11, 8, 13, 14, 15, 12,
            1, 2, 3, 0, 5, 6, 7, 4, 9, 10, 11, 8, 13, 14, 15, 12,
        );
        _mm256_shuffle_epi8(x, m)
    }
    #[inline(always)]
    unsafe fn rotr12(x: __m256i) -> __m256i {
        _mm256_or_si256(_mm256_srli_epi32(x, 12), _mm256_slli_epi32(x, 20))
    }
    #[inline(always)]
    unsafe fn rotr7(x: __m256i) -> __m256i {
        _mm256_or_si256(_mm256_srli_epi32(x, 7), _mm256_slli_epi32(x, 25))
    }
    #[inline(always)]
    unsafe fn gv8(a: &mut __m256i, b: &mut __m256i, c: &mut __m256i, d: &mut __m256i, x: __m256i, y: __m256i) {
        *a = _mm256_add_epi32(_mm256_add_epi32(*a, *b), x);
        *d = rotr16(_mm256_xor_si256(*d, *a));
        *c = _mm256_add_epi32(*c, *d);
        *b = rotr12(_mm256_xor_si256(*b, *c));
        *a = _mm256_add_epi32(_mm256_add_epi32(*a, *b), y);
        *d = rotr8(_mm256_xor_si256(*d, *a));
        *c = _mm256_add_epi32(*c, *d);
        *b = rotr7(_mm256_xor_si256(*b, *c));
    }

    let mut cv0 = _mm256_set1_epi32(B3_IV[0] as i32);
    let mut cv1 = _mm256_set1_epi32(B3_IV[1] as i32);
    let mut cv2 = _mm256_set1_epi32(B3_IV[2] as i32);
    let mut cv3 = _mm256_set1_epi32(B3_IV[3] as i32);
    let mut cv4 = _mm256_set1_epi32(B3_IV[4] as i32);
    let mut cv5 = _mm256_set1_epi32(B3_IV[5] as i32);
    let mut cv6 = _mm256_set1_epi32(B3_IV[6] as i32);
    let mut cv7 = _mm256_set1_epi32(B3_IV[7] as i32);

    let vc = _mm256_setr_epi32(
        (c0) as i32, (c0 + 1) as i32, (c0 + 2) as i32, (c0 + 3) as i32,
        (c0 + 4) as i32, (c0 + 5) as i32, (c0 + 6) as i32, (c0 + 7) as i32,
    );
    let vzero = _mm256_setzero_si256();
    let v64 = _mm256_set1_epi32(64);
    let viv0 = _mm256_set1_epi32(B3_IV[0] as i32);
    let viv1 = _mm256_set1_epi32(B3_IV[1] as i32);
    let viv2 = _mm256_set1_epi32(B3_IV[2] as i32);
    let viv3 = _mm256_set1_epi32(B3_IV[3] as i32);

    for b in 0..16usize {
        let off = b * 64;
        let mut m_buf = [[0u32; 8]; 16];
        for lane in 0..8usize {
            let p = base.add(lane * B3_CHUNK_BYTES + off) as *const u32;
            for k in 0..16usize {
                m_buf[k][lane] = u32::from_le(p.add(k).read_unaligned());
            }
        }
        let mut mv = [vzero; 16];
        for k in 0..16usize {
            mv[k] = _mm256_loadu_si256(m_buf[k].as_ptr() as *const __m256i);
        }

        let fl = (if b == 0 { B3_CHUNK_START } else { 0 }) | (if b == 15 { B3_CHUNK_END } else { 0 });
        let (mut v0, mut v1, mut v2, mut v3) = (cv0, cv1, cv2, cv3);
        let (mut v4, mut v5, mut v6, mut v7) = (cv4, cv5, cv6, cv7);
        let (mut v8, mut v9, mut v10, mut v11) = (viv0, viv1, viv2, viv3);
        let (mut v12, mut v13, mut v14, mut v15) = (vc, vzero, v64, _mm256_set1_epi32(fl as i32));

        for r in 0..7usize {
            let s = &B3_MSG_SCHED[r];
            gv8(&mut v0, &mut v4, &mut v8, &mut v12, mv[s[0]], mv[s[1]]);
            gv8(&mut v1, &mut v5, &mut v9, &mut v13, mv[s[2]], mv[s[3]]);
            gv8(&mut v2, &mut v6, &mut v10, &mut v14, mv[s[4]], mv[s[5]]);
            gv8(&mut v3, &mut v7, &mut v11, &mut v15, mv[s[6]], mv[s[7]]);
            gv8(&mut v0, &mut v5, &mut v10, &mut v15, mv[s[8]], mv[s[9]]);
            gv8(&mut v1, &mut v6, &mut v11, &mut v12, mv[s[10]], mv[s[11]]);
            gv8(&mut v2, &mut v7, &mut v8, &mut v13, mv[s[12]], mv[s[13]]);
            gv8(&mut v3, &mut v4, &mut v9, &mut v14, mv[s[14]], mv[s[15]]);
        }

        cv0 = _mm256_xor_si256(v0, v8);
        cv1 = _mm256_xor_si256(v1, v9);
        cv2 = _mm256_xor_si256(v2, v10);
        cv3 = _mm256_xor_si256(v3, v11);
        cv4 = _mm256_xor_si256(v4, v12);
        cv5 = _mm256_xor_si256(v5, v13);
        cv6 = _mm256_xor_si256(v6, v14);
        cv7 = _mm256_xor_si256(v7, v15);
    }

    let mut tmp = [[0u32; 8]; 8];
    _mm256_storeu_si256(tmp[0].as_mut_ptr() as *mut __m256i, cv0);
    _mm256_storeu_si256(tmp[1].as_mut_ptr() as *mut __m256i, cv1);
    _mm256_storeu_si256(tmp[2].as_mut_ptr() as *mut __m256i, cv2);
    _mm256_storeu_si256(tmp[3].as_mut_ptr() as *mut __m256i, cv3);
    _mm256_storeu_si256(tmp[4].as_mut_ptr() as *mut __m256i, cv4);
    _mm256_storeu_si256(tmp[5].as_mut_ptr() as *mut __m256i, cv5);
    _mm256_storeu_si256(tmp[6].as_mut_ptr() as *mut __m256i, cv6);
    _mm256_storeu_si256(tmp[7].as_mut_ptr() as *mut __m256i, cv7);
    for lane in 0..8usize {
        for k in 0..8usize {
            *out_cvs.add(lane * 8 + k) = tmp[k][lane];
        }
    }
}

#[cfg(target_arch = "aarch64")]
#[inline(always)]
unsafe fn b3_hash_4chunks_neon(base: *const u8, c0: u32, out_cvs: *mut u32) {
    use std::arch::aarch64::*;

    #[inline(always)]
    unsafe fn rotr16(x: uint32x4_t) -> uint32x4_t {
        vreinterpretq_u32_u16(vrev32q_u16(vreinterpretq_u16_u32(x)))
    }
    #[inline(always)]
    unsafe fn rotr8(x: uint32x4_t, tbl: uint8x16_t) -> uint32x4_t {
        vreinterpretq_u32_u8(vqtbl1q_u8(vreinterpretq_u8_u32(x), tbl))
    }
    #[inline(always)]
    unsafe fn rotr12(x: uint32x4_t) -> uint32x4_t {
        vsriq_n_u32(vshlq_n_u32(x, 20), x, 12)
    }
    #[inline(always)]
    unsafe fn rotr7(x: uint32x4_t) -> uint32x4_t {
        vsriq_n_u32(vshlq_n_u32(x, 25), x, 7)
    }
    #[inline(always)]
    unsafe fn transpose4x4(
        r0: uint32x4_t, r1: uint32x4_t, r2: uint32x4_t, r3: uint32x4_t,
    ) -> (uint32x4_t, uint32x4_t, uint32x4_t, uint32x4_t) {
        let t0 = vtrn1q_u32(r0, r1);
        let t1 = vtrn2q_u32(r0, r1);
        let t2 = vtrn1q_u32(r2, r3);
        let t3 = vtrn2q_u32(r2, r3);
        let c0 = vreinterpretq_u32_u64(vtrn1q_u64(vreinterpretq_u64_u32(t0), vreinterpretq_u64_u32(t2)));
        let c1 = vreinterpretq_u32_u64(vtrn1q_u64(vreinterpretq_u64_u32(t1), vreinterpretq_u64_u32(t3)));
        let c2 = vreinterpretq_u32_u64(vtrn2q_u64(vreinterpretq_u64_u32(t0), vreinterpretq_u64_u32(t2)));
        let c3 = vreinterpretq_u32_u64(vtrn2q_u64(vreinterpretq_u64_u32(t1), vreinterpretq_u64_u32(t3)));
        (c0, c1, c2, c3)
    }
    #[inline(always)]
    unsafe fn gv4(
        a: &mut uint32x4_t, b: &mut uint32x4_t, c: &mut uint32x4_t, d: &mut uint32x4_t,
        x: uint32x4_t, y: uint32x4_t, rot8_tbl: uint8x16_t,
    ) {
        *a = vaddq_u32(vaddq_u32(*a, *b), x);
        *d = rotr16(veorq_u32(*d, *a));
        *c = vaddq_u32(*c, *d);
        *b = rotr12(veorq_u32(*b, *c));
        *a = vaddq_u32(vaddq_u32(*a, *b), y);
        *d = rotr8(veorq_u32(*d, *a), rot8_tbl);
        *c = vaddq_u32(*c, *d);
        *b = rotr7(veorq_u32(*b, *c));
    }

    let rot8_arr: [u8; 16] = [1, 2, 3, 0, 5, 6, 7, 4, 9, 10, 11, 8, 13, 14, 15, 12];
    let rot8_tbl = vld1q_u8(rot8_arr.as_ptr());

    let mut cv0 = vdupq_n_u32(B3_IV[0]);
    let mut cv1 = vdupq_n_u32(B3_IV[1]);
    let mut cv2 = vdupq_n_u32(B3_IV[2]);
    let mut cv3 = vdupq_n_u32(B3_IV[3]);
    let mut cv4 = vdupq_n_u32(B3_IV[4]);
    let mut cv5 = vdupq_n_u32(B3_IV[5]);
    let mut cv6 = vdupq_n_u32(B3_IV[6]);
    let mut cv7 = vdupq_n_u32(B3_IV[7]);

    let vc_arr: [u32; 4] = [c0, c0 + 1, c0 + 2, c0 + 3];
    let vc = vld1q_u32(vc_arr.as_ptr());
    let vzero = vdupq_n_u32(0);
    let v64 = vdupq_n_u32(64);
    let viv0 = vdupq_n_u32(B3_IV[0]);
    let viv1 = vdupq_n_u32(B3_IV[1]);
    let viv2 = vdupq_n_u32(B3_IV[2]);
    let viv3 = vdupq_n_u32(B3_IV[3]);

    let p0 = base as *const u32;
    let p1 = base.add(B3_CHUNK_BYTES) as *const u32;
    let p2 = base.add(2 * B3_CHUNK_BYTES) as *const u32;
    let p3 = base.add(3 * B3_CHUNK_BYTES) as *const u32;

    for b in 0..16usize {
        let woff = b * 16;
        let (m0, m1, m2, m3) = transpose4x4(
            vld1q_u32(p0.add(woff)),
            vld1q_u32(p1.add(woff)),
            vld1q_u32(p2.add(woff)),
            vld1q_u32(p3.add(woff)),
        );
        let (m4, m5, m6, m7) = transpose4x4(
            vld1q_u32(p0.add(woff + 4)),
            vld1q_u32(p1.add(woff + 4)),
            vld1q_u32(p2.add(woff + 4)),
            vld1q_u32(p3.add(woff + 4)),
        );
        let (m8, m9, m10, m11) = transpose4x4(
            vld1q_u32(p0.add(woff + 8)),
            vld1q_u32(p1.add(woff + 8)),
            vld1q_u32(p2.add(woff + 8)),
            vld1q_u32(p3.add(woff + 8)),
        );
        let (m12, m13, m14, m15) = transpose4x4(
            vld1q_u32(p0.add(woff + 12)),
            vld1q_u32(p1.add(woff + 12)),
            vld1q_u32(p2.add(woff + 12)),
            vld1q_u32(p3.add(woff + 12)),
        );
        let mv = [m0, m1, m2, m3, m4, m5, m6, m7, m8, m9, m10, m11, m12, m13, m14, m15];

        let fl = (if b == 0 { B3_CHUNK_START } else { 0 }) | (if b == 15 { B3_CHUNK_END } else { 0 });
        let (mut v0, mut v1, mut v2, mut v3) = (cv0, cv1, cv2, cv3);
        let (mut v4, mut v5, mut v6, mut v7) = (cv4, cv5, cv6, cv7);
        let (mut v8, mut v9, mut v10, mut v11) = (viv0, viv1, viv2, viv3);
        let (mut v12, mut v13, mut v14, mut v15) = (vc, vzero, v64, vdupq_n_u32(fl));

        for r in 0..7usize {
            let s = &B3_MSG_SCHED[r];
            gv4(&mut v0, &mut v4, &mut v8, &mut v12, mv[s[0]], mv[s[1]], rot8_tbl);
            gv4(&mut v1, &mut v5, &mut v9, &mut v13, mv[s[2]], mv[s[3]], rot8_tbl);
            gv4(&mut v2, &mut v6, &mut v10, &mut v14, mv[s[4]], mv[s[5]], rot8_tbl);
            gv4(&mut v3, &mut v7, &mut v11, &mut v15, mv[s[6]], mv[s[7]], rot8_tbl);
            gv4(&mut v0, &mut v5, &mut v10, &mut v15, mv[s[8]], mv[s[9]], rot8_tbl);
            gv4(&mut v1, &mut v6, &mut v11, &mut v12, mv[s[10]], mv[s[11]], rot8_tbl);
            gv4(&mut v2, &mut v7, &mut v8, &mut v13, mv[s[12]], mv[s[13]], rot8_tbl);
            gv4(&mut v3, &mut v4, &mut v9, &mut v14, mv[s[14]], mv[s[15]], rot8_tbl);
        }

        cv0 = veorq_u32(v0, v8);
        cv1 = veorq_u32(v1, v9);
        cv2 = veorq_u32(v2, v10);
        cv3 = veorq_u32(v3, v11);
        cv4 = veorq_u32(v4, v12);
        cv5 = veorq_u32(v5, v13);
        cv6 = veorq_u32(v6, v14);
        cv7 = veorq_u32(v7, v15);
    }

    let (o0_lo, o1_lo, o2_lo, o3_lo) = transpose4x4(cv0, cv1, cv2, cv3);
    let (o0_hi, o1_hi, o2_hi, o3_hi) = transpose4x4(cv4, cv5, cv6, cv7);
    vst1q_u32(out_cvs, o0_lo);
    vst1q_u32(out_cvs.add(4), o0_hi);
    vst1q_u32(out_cvs.add(8), o1_lo);
    vst1q_u32(out_cvs.add(12), o1_hi);
    vst1q_u32(out_cvs.add(16), o2_lo);
    vst1q_u32(out_cvs.add(20), o2_hi);
    vst1q_u32(out_cvs.add(24), o3_lo);
    vst1q_u32(out_cvs.add(28), o3_hi);
}

fn bench_blake3_optimized(msg: &[u8], cvs: &mut [u32]) -> u64 {
    #[cfg(target_arch = "x86_64")]
    unsafe {
        let mut c = 0usize;
        while c < B3_CHUNKS {
            b3_hash_8chunks_avx2(msg.as_ptr().add(c * B3_CHUNK_BYTES), c as u32, cvs.as_mut_ptr().add(c * 8));
            c += 8;
        }
    }
    #[cfg(target_arch = "aarch64")]
    unsafe {
        let mut c = 0usize;
        while c < B3_CHUNKS {
            b3_hash_4chunks_neon(msg.as_ptr().add(c * B3_CHUNK_BYTES), c as u32, cvs.as_mut_ptr().add(c * 8));
            c += 4;
        }
    }
    #[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
    {
        for c in 0..B3_CHUNKS {
            let mut cv = B3_IV;
            let chunk = &msg[c * B3_CHUNK_BYTES..(c + 1) * B3_CHUNK_BYTES];
            for b in 0..16usize {
                let blk = &chunk[b * 64..(b + 1) * 64];
                let mut words = [0u32; 16];
                for i in 0..16 {
                    let off = i * 4;
                    words[i] = u32::from_le_bytes([blk[off], blk[off + 1], blk[off + 2], blk[off + 3]]);
                }
                let flags = (if b == 0 { B3_CHUNK_START } else { 0 })
                    | (if b == 15 { B3_CHUNK_END } else { 0 });
                b3_compress_scalar_opt(&mut cv, &words, c as u32, 0, 64, flags);
            }
            cvs[c * 8..(c + 1) * 8].copy_from_slice(&cv);
        }
    }

    let mut count = B3_CHUNKS;
    while count > 1 {
        let half = count >> 1;
        let flags = B3_PARENT | if half == 1 { B3_ROOT } else { 0 };
        for i in 0..half {
            let mut children = [0u32; 16];
            children.copy_from_slice(&cvs[(2 * i) * 8..(2 * i + 2) * 8]);
            let mut cv = B3_IV;
            b3_compress_scalar_opt(&mut cv, &children, 0, 0, 64, flags);
            cvs[i * 8..(i + 1) * 8].copy_from_slice(&cv);
        }
        count = half;
    }
    b3_digest_checksum(&cvs[0..8])
}

// ============================================================================
// 2. Bedcov (cgranges augmented implicit interval tree, 32768 intervals + 32768 queries)
// ============================================================================
const BED_N: usize = 32768;
const BED_Q: usize = 32768;

#[derive(Clone, Copy)]
struct BedInterval {
    start: u32,
    end: u32,
    max: u32,
}

fn bedcov_make() -> (Vec<BedInterval>, Vec<u32>, Vec<u32>, Vec<u32>, Vec<u32>) {
    let mut init = Vec::with_capacity(BED_N);
    let mut starts = Vec::with_capacity(BED_N);
    let mut ends = Vec::with_capacity(BED_N);
    let mut qstart = Vec::with_capacity(BED_Q);
    let mut qend = Vec::with_capacity(BED_Q);
    let mut seed = 11u64;
    let mut cur = 0u32;
    for _ in 0..BED_N {
        let r0 = splitmix64_next(&mut seed);
        let r1 = splitmix64_next(&mut seed);
        cur += (r0 >> 52) as u32;
        let len = (r1 >> 50) as u32 + 1;
        init.push(BedInterval { start: cur, end: cur + len, max: 0 });
        starts.push(cur);
        ends.push(cur + len);
    }
    for _ in 0..BED_Q {
        let r0 = splitmix64_next(&mut seed);
        let r1 = splitmix64_next(&mut seed);
        let s = (r0 >> 38) as u32;
        let len = (r1 >> 50) as u32 + 1;
        qstart.push(s);
        qend.push(s + len);
    }
    (init, starts, ends, qstart, qend)
}

fn bench_bedcov_idiomatic(init: &[BedInterval], qstart: &[u32], qend: &[u32]) -> u64 {
    let mut a = init.to_vec();
    let mut last_i = 0usize;
    let mut last = 0u32;
    let mut i = 0usize;
    while i < BED_N {
        last_i = i;
        last = a[i].end;
        a[i].max = last;
        i += 2;
    }
    let mut k = 1usize;
    while (1usize << k) <= BED_N {
        let half = 1usize << (k - 1);
        let step = half << 2;
        let mut idx = (half << 1) - 1;
        while idx < BED_N {
            let right = if idx + half < BED_N { a[idx + half].max } else { last };
            a[idx].max = a[idx].end.max(a[idx - half].max).max(right);
            idx += step;
        }
        last_i = if ((last_i >> k) & 1) != 0 { last_i - half } else { last_i + half };
        if last_i < BED_N && a[last_i].max > last {
            last = a[last_i].max;
        }
        k += 1;
    }
    let root_k = k - 1;
    let root_x = (1usize << root_k) - 1;

    let mut hits: Vec<BedInterval> = Vec::with_capacity(256);
    let mut stack = [(0usize, 0usize, 0u8); 64];
    let mut overlaps = 0u64;
    let mut covered = 0u64;

    for j in 0..BED_Q {
        let qs = qstart[j];
        let qe = qend[j];
        hits.clear();
        let mut sp = 1usize;
        stack[0] = (root_x, root_k, 0);

        while sp > 0 {
            sp -= 1;
            let (x, fk, w) = stack[sp];
            if fk <= 3 {
                let first = (x >> fk) << fk;
                let past = (first + (2usize << fk) - 1).min(BED_N);
                for ii in first..past {
                    if a[ii].start >= qe { break; }
                    if qs < a[ii].end {
                        hits.push(a[ii]);
                    }
                }
            } else if w == 0 {
                let half = 1usize << (fk - 1);
                stack[sp] = (x, fk, 1);
                sp += 1;
                let left = x - half;
                if left >= BED_N || a[left].max > qs {
                    stack[sp] = (left, fk - 1, 0);
                    sp += 1;
                }
            } else if x < BED_N && a[x].start < qe {
                if qs < a[x].end {
                    hits.push(a[x]);
                }
                let half = 1usize << (fk - 1);
                stack[sp] = (x + half, fk - 1, 0);
                sp += 1;
            }
        }

        overlaps += hits.len() as u64;
        if !hits.is_empty() {
            let mut from = hits[0].start.max(qs);
            let mut to = hits[0].end.min(qe);
            for h in &hits[1..] {
                let s = h.start.max(qs);
                let e = h.end.min(qe);
                if s > to {
                    covered += (to - from) as u64;
                    from = s;
                    to = e;
                } else if e > to {
                    to = e;
                }
            }
            covered += (to - from) as u64;
        }
    }
    overlaps.wrapping_mul(0x9e3779b97f4a7c15) ^ covered
}

fn bench_bedcov_optimized(starts: &[u32], ends: &[u32], maxes: &mut [u32], qstart: &[u32], qend: &[u32]) -> u64 {
    let mut overlaps = 0u64;
    let mut covered = 0u64;
    unsafe {
        let sp_arr = starts.as_ptr();
        let ep_arr = ends.as_ptr();
        let mp_arr = maxes.as_mut_ptr();
        let qsp = qstart.as_ptr();
        let qep = qend.as_ptr();

        let mut last_i = 0usize;
        let mut last = 0u32;
        let mut i = 0usize;
        while i < BED_N {
            last_i = i;
            last = *ep_arr.add(i);
            *mp_arr.add(i) = last;
            i += 2;
        }
        let mut k = 1usize;
        while (1usize << k) <= BED_N {
            let half = 1usize << (k - 1);
            let step = half << 2;
            let mut idx = (half << 1) - 1;
            while idx < BED_N {
                let right = if idx + half < BED_N { *mp_arr.add(idx + half) } else { last };
                let m = (*ep_arr.add(idx)).max(*mp_arr.add(idx - half)).max(right);
                *mp_arr.add(idx) = m;
                idx += step;
            }
            last_i = if ((last_i >> k) & 1) != 0 { last_i - half } else { last_i + half };
            if last_i < BED_N {
                let v = *mp_arr.add(last_i);
                if v > last { last = v; }
            }
            k += 1;
        }
        let root_k = k - 1;
        let root_x = (1usize << root_k) - 1;

        let mut st_x = [0usize; 32];
        let mut st_k = [0usize; 32];

        for j in 0..BED_Q {
            let qs = *qsp.add(j);
            let qe = *qep.add(j);
            let mut has_run = false;
            let mut from = 0u32;
            let mut to = 0u32;
            let mut sp = 0usize;

            let mut x = root_x;
            let mut lk = root_k;
            loop {
                while lk > 3 {
                    let half = 1usize << (lk - 1);
                    if x < BED_N && *sp_arr.add(x) < qe {
                        st_x[sp] = x;
                        st_k[sp] = lk;
                        sp += 1;
                    }
                    let left = x - half;
                    if left >= BED_N || *mp_arr.add(left) > qs {
                        x = left;
                        lk -= 1;
                    } else {
                        break;
                    }
                }
                if lk <= 3 {
                    let first = (x >> lk) << lk;
                    let past = (first + (2usize << lk) - 1).min(BED_N);
                    for ii in first..past {
                        let si = *sp_arr.add(ii);
                        if si >= qe { break; }
                        let ei = *ep_arr.add(ii);
                        if qs < ei {
                            overlaps += 1;
                            let s = si.max(qs);
                            let e = ei.min(qe);
                            if !has_run {
                                has_run = true;
                                from = s;
                                to = e;
                            } else if s > to {
                                covered += (to - from) as u64;
                                from = s;
                                to = e;
                            } else if e > to {
                                to = e;
                            }
                        }
                    }
                }

                let mut next_found = false;
                while sp > 0 {
                    sp -= 1;
                    let px = st_x[sp];
                    let pk = st_k[sp];
                    let ei = *ep_arr.add(px);
                    if qs < ei {
                        let si = *sp_arr.add(px);
                        overlaps += 1;
                        let s = si.max(qs);
                        let e = ei.min(qe);
                        if !has_run {
                            has_run = true;
                            from = s;
                            to = e;
                        } else if s > to {
                            covered += (to - from) as u64;
                            from = s;
                            to = e;
                        } else if e > to {
                            to = e;
                        }
                    }
                    let right = px + (1usize << (pk - 1));
                    if right >= BED_N || *mp_arr.add(right) > qs {
                        x = right;
                        lk = pk - 1;
                        next_found = true;
                        break;
                    }
                }
                if !next_found { break; }
            }
            if has_run {
                covered += (to - from) as u64;
            }
        }
    }
    overlaps.wrapping_mul(0x9e3779b97f4a7c15) ^ covered
}

// ============================================================================
// 3. Gorilla Time-Series Compression (65536 (timestamp, f64) points)
// ============================================================================
const GORILLA_N: usize = 65536;
const GORILLA_WORDS: usize = GORILLA_N * 2 + 8;

fn gorilla_make() -> (Vec<i64>, Vec<u64>) {
    let mut times = Vec::with_capacity(GORILLA_N);
    let mut vbits = Vec::with_capacity(GORILLA_N);
    let mut seed = 0u64;
    let mut t = 1_700_000_000i64;
    let mut eighths = 80_000i64;
    for _ in 0..GORILLA_N {
        let r = splitmix64_next(&mut seed);
        let rmod = r & 15;
        if rmod < 12 {
            t += 60;
        } else if rmod < 15 {
            t += 40 + ((r >> 4) % 41) as i64;
        } else {
            t += 60 + ((r >> 4) % 4000) as i64;
        }
        let s = splitmix64_next(&mut seed);
        if (s & 3) != 0 {
            eighths += ((s >> 2) % 33) as i64 - 16;
        }
        times.push(t);
        vbits.push(((eighths as f64) * 0.125).to_bits());
    }
    (times, vbits)
}

#[inline(always)]
fn gor_put(words: &mut [u64], length: &mut usize, value: u64, width: u32) {
    let offset = (*length & 63) as u32;
    let free_b = 64 - offset;
    let wi = *length >> 6;
    if offset == 0 {
        words[wi] = 0;
    }
    if width <= free_b {
        words[wi] |= value << (free_b - width);
    } else {
        let rest = width - free_b;
        words[wi] |= value >> rest;
        words[wi + 1] = value << (64 - rest);
    }
    *length += width as usize;
}

#[inline(always)]
fn gor_get(words: &[u64], pos: &mut usize, width: u32) -> u64 {
    let p = *pos;
    let offset = (p & 63) as u32;
    let free_b = 64 - offset;
    let wi = p >> 6;
    *pos = p + width as usize;
    let w0 = words[wi] << offset;
    if width <= free_b {
        return w0 >> (64 - width);
    }
    let rest = width - free_b;
    ((w0 >> offset) << rest) | (words[wi + 1] >> (64 - rest))
}

#[inline(always)]
fn gor_put_delta(words: &mut [u64], length: &mut usize, d: i64) {
    if d == 0 {
        gor_put(words, length, 0, 1);
    } else if (-63..=64).contains(&d) {
        gor_put(words, length, 2, 2);
        gor_put(words, length, (d as u64) & 0x7f, 7);
    } else if (-255..=256).contains(&d) {
        gor_put(words, length, 6, 3);
        gor_put(words, length, (d as u64) & 0x1ff, 9);
    } else if (-2047..=2048).contains(&d) {
        gor_put(words, length, 14, 4);
        gor_put(words, length, (d as u64) & 0xfff, 12);
    } else {
        gor_put(words, length, 15, 4);
        gor_put(words, length, (d as u64) & 0xffff_ffff, 32);
    }
}

#[inline(always)]
fn gor_get_signed(words: &[u64], pos: &mut usize, width: u32) -> i64 {
    let field = gor_get(words, pos, width) as i64;
    let half = 1i64 << (width - 1);
    if field > half { field - (1i64 << width) } else { field }
}

#[inline(always)]
fn gor_get_delta(words: &[u64], pos: &mut usize) -> i64 {
    if gor_get(words, pos, 1) == 0 { return 0; }
    if gor_get(words, pos, 1) == 0 { return gor_get_signed(words, pos, 7); }
    if gor_get(words, pos, 1) == 0 { return gor_get_signed(words, pos, 9); }
    if gor_get(words, pos, 1) == 0 { return gor_get_signed(words, pos, 12); }
    gor_get_signed(words, pos, 32)
}

fn bench_gorilla_idiomatic(times: &[i64], vbits: &[u64]) -> u64 {
    let mut words = vec![0u64; GORILLA_WORDS];
    let mut length = 0usize;

    gor_put(&mut words, &mut length, times[0] as u64, 64);
    gor_put(&mut words, &mut length, vbits[0], 64);
    let mut prev_delta = 0i64;
    let mut win_lead = 64u32;
    let mut win_trail = 64u32;

    for i in 1..GORILLA_N {
        let next_delta = times[i] - times[i - 1];
        gor_put_delta(&mut words, &mut length, next_delta - prev_delta);
        prev_delta = next_delta;

        let x = vbits[i] ^ vbits[i - 1];
        if x == 0 {
            gor_put(&mut words, &mut length, 0, 1);
        } else {
            let lead = x.leading_zeros().min(31);
            let trail = x.trailing_zeros();
            if lead >= win_lead && trail >= win_trail {
                gor_put(&mut words, &mut length, 2, 2);
            } else {
                gor_put(&mut words, &mut length, 3, 2);
                gor_put(&mut words, &mut length, lead as u64, 5);
                gor_put(&mut words, &mut length, ((64 - lead - trail) & 63) as u64, 6);
                win_lead = lead;
                win_trail = trail;
            }
            gor_put(&mut words, &mut length, x >> win_trail, 64 - win_lead - win_trail);
        }
    }

    let mut rt = vec![0i64; GORILLA_N];
    let mut rv = vec![0u64; GORILLA_N];
    let mut pos = 0usize;
    rt[0] = gor_get(&words, &mut pos, 64) as i64;
    let mut val = gor_get(&words, &mut pos, 64);
    rv[0] = val;
    let mut delta = 0i64;
    win_lead = 0;
    win_trail = 0;

    for i in 1..GORILLA_N {
        delta += gor_get_delta(&words, &mut pos);
        rt[i] = rt[i - 1] + delta;
        if gor_get(&words, &mut pos, 1) != 0 {
            if gor_get(&words, &mut pos, 1) != 0 {
                win_lead = gor_get(&words, &mut pos, 5) as u32;
                let mut len = gor_get(&words, &mut pos, 6) as u32;
                if len == 0 { len = 64; }
                win_trail = 64 - win_lead - len;
            }
            val ^= gor_get(&words, &mut pos, 64 - win_lead - win_trail) << win_trail;
        }
        rv[i] = val;
    }

    let mut chk = 0u64;
    let mut ok = true;
    for i in 0..GORILLA_N {
        if rt[i] != times[i] || rv[i] != vbits[i] { ok = false; }
        chk = chk.wrapping_add((rt[i] as u64) ^ rv[i]);
    }
    if ok { chk ^ (length as u64).wrapping_mul(0x9e3779b97f4a7c15) } else { 0 }
}

struct GorWriter {
    words: *mut u64,
    wi: usize,
    buf: u64,
    free_b: u32,
}

impl GorWriter {
    #[inline(always)]
    unsafe fn put(&mut self, v: u64, width: u32) {
        let mut fb = self.free_b;
        if width < fb {
            fb -= width;
            self.buf |= v << fb;
            self.free_b = fb;
        } else if width == fb {
            *self.words.add(self.wi) = self.buf | v;
            self.wi += 1;
            self.buf = 0;
            self.free_b = 64;
        } else {
            let rem = width - fb;
            *self.words.add(self.wi) = self.buf | (v >> rem);
            self.wi += 1;
            fb = 64 - rem;
            self.buf = v << fb;
            self.free_b = fb;
        }
    }
}

struct GorReader {
    words: *const u64,
    ri: usize,
    buf: u64,
    avail: u32,
}

impl GorReader {
    #[inline(always)]
    unsafe fn get(&mut self, width: u32) -> u64 {
        let av = self.avail;
        let b = self.buf;
        if width < av {
            let res = b >> (64 - width);
            self.buf = b << width;
            self.avail = av - width;
            res
        } else if width == av {
            let res = b >> (64 - width);
            self.buf = *self.words.add(self.ri);
            self.ri += 1;
            self.avail = 64;
            res
        } else {
            let rem = width - av;
            let hi = b >> (64 - width);
            let nw = *self.words.add(self.ri);
            self.ri += 1;
            self.buf = nw << rem;
            self.avail = 64 - rem;
            hi | (nw >> (64 - rem))
        }
    }
}

fn bench_gorilla_optimized(times: &[i64], vbits: &[u64], words: &mut [u64]) -> u64 {
    unsafe {
        let tp = times.as_ptr();
        let vp = vbits.as_ptr();
        let wp = words.as_mut_ptr();

        *wp = *tp as u64;
        *wp.add(1) = *vp;
        let mut gw = GorWriter { words: wp, wi: 2, buf: 0, free_b: 64 };

        let mut prev_t = *tp;
        let mut prev_v = *vp;
        let mut prev_delta = 0i64;
        let mut win_lead = 64u32;
        let mut win_trail = 64u32;

        for i in 1..GORILLA_N {
            let cur_t = *tp.add(i);
            let next_delta = cur_t - prev_t;
            let d = next_delta - prev_delta;
            prev_t = cur_t;
            prev_delta = next_delta;

            if d == 0 {
                if gw.free_b > 1 {
                    gw.free_b -= 1;
                } else {
                    *wp.add(gw.wi) = gw.buf;
                    gw.wi += 1;
                    gw.buf = 0;
                    gw.free_b = 64;
                }
            } else if (-63..=64).contains(&d) {
                gw.put((2u64 << 7) | ((d as u64) & 0x7f), 9);
            } else if (-255..=256).contains(&d) {
                gw.put((6u64 << 9) | ((d as u64) & 0x1ff), 12);
            } else if (-2047..=2048).contains(&d) {
                gw.put((14u64 << 12) | ((d as u64) & 0xfff), 16);
            } else {
                gw.put((15u64 << 32) | ((d as u64) & 0xffff_ffff), 36);
            }

            let cur_v = *vp.add(i);
            let x = cur_v ^ prev_v;
            prev_v = cur_v;
            if x == 0 {
                if gw.free_b > 1 {
                    gw.free_b -= 1;
                } else {
                    *wp.add(gw.wi) = gw.buf;
                    gw.wi += 1;
                    gw.buf = 0;
                    gw.free_b = 64;
                }
            } else {
                let lead = x.leading_zeros().min(31);
                let trail = x.trailing_zeros();
                if lead >= win_lead && trail >= win_trail {
                    gw.put(2, 2);
                } else {
                    let mlen = (64 - lead - trail) & 63;
                    gw.put((3u64 << 11) | ((lead as u64) << 6) | (mlen as u64), 13);
                    win_lead = lead;
                    win_trail = trail;
                }
                gw.put(x >> win_trail, 64 - win_lead - win_trail);
            }
        }

        let bit_len = (gw.wi as u64) * 64 + (64 - gw.free_b) as u64;
        if gw.free_b < 64 {
            *wp.add(gw.wi) = gw.buf;
            gw.wi += 1;
        }
        *wp.add(gw.wi) = 0;
        *wp.add(gw.wi + 1) = 0;

        let mut rt = *wp as i64;
        let mut rv = *wp.add(1);
        let mut ok = rt == *tp && rv == *vp;
        let mut chk = (rt as u64) ^ rv;

        let mut gr = GorReader { words: wp, ri: 3, buf: *wp.add(2), avail: 64 };
        let mut delta = 0i64;
        win_lead = 0;
        win_trail = 0;

        for i in 1..GORILLA_N {
            if gr.get(1) != 0 {
                let dod = if gr.get(1) == 0 {
                    let sf = gr.get(7) as i64;
                    if sf > 64 { sf - 128 } else { sf }
                } else if gr.get(1) == 0 {
                    let sf = gr.get(9) as i64;
                    if sf > 256 { sf - 512 } else { sf }
                } else if gr.get(1) == 0 {
                    let sf = gr.get(12) as i64;
                    if sf > 2048 { sf - 4096 } else { sf }
                } else {
                    let sf = gr.get(32) as i64;
                    if sf > 2_147_483_648 { sf - 4_294_967_296 } else { sf }
                };
                delta += dod;
            }
            rt += delta;

            if gr.get(1) != 0 {
                if gr.get(1) != 0 {
                    let hdr = gr.get(11);
                    win_lead = (hdr >> 6) as u32;
                    let mut len = (hdr & 63) as u32;
                    if len == 0 { len = 64; }
                    win_trail = 64 - win_lead - len;
                }
                rv ^= gr.get(64 - win_lead - win_trail) << win_trail;
            }

            if rt != *tp.add(i) || rv != *vp.add(i) { ok = false; }
            chk = chk.wrapping_add((rt as u64) ^ rv);
        }

        if ok { chk ^ bit_len.wrapping_mul(0x9e3779b97f4a7c15) } else { 0 }
    }
}

// ============================================================================
// 4. Fannkuch-Redux (N = 8 -> 40,320 permutations)
// ============================================================================
fn bench_fannkuch_idiomatic() -> u64 {
    let n = black_box(8usize);
    let mut order = [0usize; 16];
    let mut turns = [0usize; 16];
    let mut perm = [0usize; 16];
    for i in 0..n {
        order[i] = i;
    }

    let mut checksum = 0i64;
    let mut max_flips = 0u32;
    let mut index = 0u64;

    loop {
        perm[..n].copy_from_slice(&order[..n]);
        let mut flips = 0u32;
        while perm[0] != 0 {
            let mut lo = 0usize;
            let mut hi = perm[0];
            while lo < hi {
                perm.swap(lo, hi);
                lo += 1;
                hi -= 1;
            }
            flips += 1;
        }
        if (index & 1) == 0 { checksum += flips as i64; } else { checksum -= flips as i64; }
        if flips > max_flips { max_flips = flips; }
        index += 1;

        let mut done = true;
        for i in 1..n {
            let f = order[0];
            for j in 0..i {
                order[j] = order[j + 1];
            }
            order[i] = f;
            turns[i] += 1;
            if turns[i] <= i {
                done = false;
                break;
            }
            turns[i] = 0;
        }
        if done { break; }
    }
    ((max_flips as u64) << 32) ^ ((checksum as u64) & 0xFFFF_FFFF)
}

fn bench_fannkuch_optimized() -> u64 {
    let n = black_box(8usize);
    let mut order = [0u8; 16];
    let mut turns = [0u8; 16];
    let mut p = [0u8; 16];
    for i in 0..n {
        order[i] = i as u8;
    }

    let mut checksum = 0i64;
    let mut max_flips = 0u32;
    let mut sign = 0u32;

    unsafe {
        let op = order.as_mut_ptr();
        let tp = turns.as_mut_ptr();
        let pp = p.as_mut_ptr();
        loop {
            let f0 = *op as usize;
            if f0 != 0 {
                let flips = if *op.add(f0) == 0 {
                    1u32
                } else {
                    std::ptr::copy_nonoverlapping(op, pp, n);
                    let mut k = f0;
                    let mut fl = 0u32;
                    loop {
                        let nxt = *pp.add(k) as usize;
                        *pp.add(k) = k as u8;
                        if k > 2 {
                            let mut lo = 1usize;
                            let mut hi = k - 1;
                            while lo < hi {
                                let t = *pp.add(lo);
                                *pp.add(lo) = *pp.add(hi);
                                *pp.add(hi) = t;
                                lo += 1;
                                hi -= 1;
                            }
                        }
                        k = nxt;
                        fl += 1;
                        if *pp.add(k) == 0 { break; }
                    }
                    fl + 1
                };
                if sign == 0 { checksum += flips as i64; } else { checksum -= flips as i64; }
                if flips > max_flips { max_flips = flips; }
            }
            sign ^= 1;

            if *tp.add(1) == 0 {
                let t = *op;
                *op = *op.add(1);
                *op.add(1) = t;
                *tp.add(1) = 1;
                continue;
            }
            let t0 = *op;
            *op = *op.add(1);
            *op.add(1) = t0;
            *tp.add(1) = 0;

            let a0 = *op;
            *op = *op.add(1);
            *op.add(1) = *op.add(2);
            *op.add(2) = a0;
            *tp.add(2) += 1;
            if *tp.add(2) <= 2 { continue; }
            *tp.add(2) = 0;

            let mut done = true;
            for i in 3..n {
                let f = *op;
                for j in 0..i {
                    *op.add(j) = *op.add(j + 1);
                }
                *op.add(i) = f;
                *tp.add(i) += 1;
                if (*tp.add(i) as usize) <= i {
                    done = false;
                    break;
                }
                *tp.add(i) = 0;
            }
            if done { break; }
        }
    }
    ((max_flips as u64) << 32) ^ ((checksum as u64) & 0xFFFF_FFFF)
}

fn main() {
    let b3_msg = blake3_make();
    let mut b3_cvs = vec![0u32; B3_CHUNKS * 8];

    let (bed_init, bed_starts, bed_ends, bed_qstart, bed_qend) = bedcov_make();
    let mut bed_maxes = vec![0u32; BED_N];

    let (gor_times, gor_vbits) = gorilla_make();
    let mut gor_words = vec![0u64; GORILLA_WORDS];

    bench_run("blake3", "idiomatic", || bench_blake3_idiomatic(&b3_msg), 15_000_000, 15);
    bench_run("blake3", "optimized", || bench_blake3_optimized(&b3_msg, &mut b3_cvs), 15_000_000, 15);
    bench_run("bedcov", "idiomatic", || bench_bedcov_idiomatic(&bed_init, &bed_qstart, &bed_qend), 15_000_000, 15);
    bench_run("bedcov", "optimized", || bench_bedcov_optimized(&bed_starts, &bed_ends, &mut bed_maxes, &bed_qstart, &bed_qend), 15_000_000, 15);
    bench_run("gorilla", "idiomatic", || bench_gorilla_idiomatic(&gor_times, &gor_vbits), 15_000_000, 15);
    bench_run("gorilla", "optimized", || bench_gorilla_optimized(&gor_times, &gor_vbits, &mut gor_words), 15_000_000, 15);
    bench_run("fannkuch_redux", "idiomatic", bench_fannkuch_idiomatic, 15_000_000, 15);
    bench_run("fannkuch_redux", "optimized", bench_fannkuch_optimized, 15_000_000, 15);
}

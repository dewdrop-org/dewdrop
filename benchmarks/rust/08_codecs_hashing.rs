#[path = "bench_common.rs"]
mod bench_common;
use bench_common::{bench_run, splitmix64_next};
use std::hint::black_box;

// ============================================================================
// Shared 1 MiB deterministic data buffer & CRC-32 tables
// ============================================================================
const DATA_LEN: usize = 1_048_576;

fn make_data_buf() -> Vec<u8> {
    (0..DATA_LEN)
        .map(|i| (((i.wrapping_mul(131).wrapping_add(17)) ^ (i >> 5)) & 255) as u8)
        .collect()
}

struct CrcTables {
    t: [[u32; 256]; 16],
}

fn make_crc_tables() -> CrcTables {
    let mut t = [[0u32; 256]; 16];
    for b in 0..256 {
        let mut c = b as u32;
        for _ in 0..8 {
            c = if (c & 1) != 0 { (c >> 1) ^ 0xEDB88320 } else { c >> 1 };
        }
        t[0][b] = c;
    }
    for s in 1..16 {
        for b in 0..256 {
            let prev = t[s - 1][b];
            t[s][b] = (prev >> 8) ^ t[0][(prev & 0xFF) as usize];
        }
    }
    CrcTables { t }
}

// ============================================================================
// 1. IEEE CRC-32 (1 MiB buffer: 1-byte LUT vs Slicing-by-16)
// ============================================================================
fn bench_crc32_idiomatic(buf: &[u8], tbl: &CrcTables) -> u64 {
    let buf = black_box(buf);
    let mut crc = 0xFFFF_FFFFu32;
    for &b in buf {
        crc = (crc >> 8) ^ tbl.t[0][((crc ^ b as u32) & 0xFF) as usize];
    }
    (crc ^ 0xFFFF_FFFFu32) as u64
}

fn bench_crc32_optimized(buf: &[u8], tbl: &CrcTables) -> u64 {
    let buf = black_box(buf);
    let mut crc = 0xFFFF_FFFFu32;
    let mut chunks = buf.chunks_exact(16);
    let t = &tbl.t;
    for c in &mut chunks {
        let w0 = u32::from_le_bytes([c[0], c[1], c[2], c[3]]) ^ crc;
        let w1 = u32::from_le_bytes([c[4], c[5], c[6], c[7]]);
        let w2 = u32::from_le_bytes([c[8], c[9], c[10], c[11]]);
        let w3 = u32::from_le_bytes([c[12], c[13], c[14], c[15]]);
        crc = t[15][(w0 & 0xFF) as usize]
            ^ t[14][((w0 >> 8) & 0xFF) as usize]
            ^ t[13][((w0 >> 16) & 0xFF) as usize]
            ^ t[12][(w0 >> 24) as usize]
            ^ t[11][(w1 & 0xFF) as usize]
            ^ t[10][((w1 >> 8) & 0xFF) as usize]
            ^ t[9][((w1 >> 16) & 0xFF) as usize]
            ^ t[8][(w1 >> 24) as usize]
            ^ t[7][(w2 & 0xFF) as usize]
            ^ t[6][((w2 >> 8) & 0xFF) as usize]
            ^ t[5][((w2 >> 16) & 0xFF) as usize]
            ^ t[4][(w2 >> 24) as usize]
            ^ t[3][(w3 & 0xFF) as usize]
            ^ t[2][((w3 >> 8) & 0xFF) as usize]
            ^ t[1][((w3 >> 16) & 0xFF) as usize]
            ^ t[0][(w3 >> 24) as usize];
    }
    for &b in chunks.remainder() {
        crc = (crc >> 8) ^ t[0][((crc ^ b as u32) & 0xFF) as usize];
    }
    (crc ^ 0xFFFF_FFFFu32) as u64
}

// ============================================================================
// 2. xxHash64 (1 MiB buffer: byte-loading helper vs unrolled 2-stripe fast load)
// ============================================================================
const XXH_P1: u64 = 11400714785074694791;
const XXH_P2: u64 = 14029467366897019727;
const XXH_P3: u64 = 1609587929392839161;
const XXH_P4: u64 = 9650029242287828579;
const XXH_P5: u64 = 2870177450012600261;

#[inline(always)]
fn xxh_round(acc: u64, input: u64) -> u64 {
    acc.wrapping_add(input.wrapping_mul(XXH_P2))
        .rotate_left(31)
        .wrapping_mul(XXH_P1)
}

#[inline(always)]
fn xxh_merge_round(acc: u64, val: u64) -> u64 {
    let v = xxh_round(0, val);
    (acc ^ v).wrapping_mul(XXH_P1).wrapping_add(XXH_P4)
}

#[inline]
fn load_le64_bytes(buf: &[u8], off: usize) -> u64 {
    (buf[off] as u64)
        | ((buf[off + 1] as u64) << 8)
        | ((buf[off + 2] as u64) << 16)
        | ((buf[off + 3] as u64) << 24)
        | ((buf[off + 4] as u64) << 32)
        | ((buf[off + 5] as u64) << 40)
        | ((buf[off + 6] as u64) << 48)
        | ((buf[off + 7] as u64) << 56)
}

#[inline(always)]
fn load_le64_fast(buf: &[u8], off: usize) -> u64 {
    u64::from_le_bytes(buf[off..off + 8].try_into().unwrap())
}

fn bench_xxhash64_idiomatic(buf: &[u8]) -> u64 {
    let buf = black_box(buf);
    let len = buf.len();
    let seed = 0u64;
    let mut p = 0usize;
    let mut h: u64;

    if len >= 32 {
        let mut v1 = seed.wrapping_add(XXH_P1).wrapping_add(XXH_P2);
        let mut v2 = seed.wrapping_add(XXH_P2);
        let mut v3 = seed;
        let mut v4 = seed.wrapping_sub(XXH_P1);

        while p + 32 <= len {
            v1 = xxh_round(v1, load_le64_bytes(buf, p));
            v2 = xxh_round(v2, load_le64_bytes(buf, p + 8));
            v3 = xxh_round(v3, load_le64_bytes(buf, p + 16));
            v4 = xxh_round(v4, load_le64_bytes(buf, p + 24));
            p += 32;
        }
        h = v1
            .rotate_left(1)
            .wrapping_add(v2.rotate_left(7))
            .wrapping_add(v3.rotate_left(12))
            .wrapping_add(v4.rotate_left(18));
        h = xxh_merge_round(h, v1);
        h = xxh_merge_round(h, v2);
        h = xxh_merge_round(h, v3);
        h = xxh_merge_round(h, v4);
    } else {
        h = seed.wrapping_add(XXH_P5);
    }

    h = h.wrapping_add(len as u64);
    while p + 8 <= len {
        let k1 = xxh_round(0, load_le64_bytes(buf, p));
        h ^= k1;
        h = h.rotate_left(27).wrapping_mul(XXH_P1).wrapping_add(XXH_P4);
        p += 8;
    }
    while p + 4 <= len {
        let k1 = (buf[p] as u64)
            | ((buf[p + 1] as u64) << 8)
            | ((buf[p + 2] as u64) << 16)
            | ((buf[p + 3] as u64) << 24);
        h ^= k1.wrapping_mul(XXH_P1);
        h = h.rotate_left(23).wrapping_mul(XXH_P2).wrapping_add(XXH_P3);
        p += 4;
    }
    while p < len {
        h ^= (buf[p] as u64).wrapping_mul(XXH_P5);
        h = h.rotate_left(11).wrapping_mul(XXH_P1);
        p += 1;
    }

    h ^= h >> 33;
    h = h.wrapping_mul(XXH_P2);
    h ^= h >> 29;
    h = h.wrapping_mul(XXH_P3);
    h ^= h >> 32;
    h
}

fn bench_xxhash64_optimized(buf: &[u8]) -> u64 {
    let buf = black_box(buf);
    let len = buf.len();
    let seed = 0u64;
    let mut p = 0usize;
    let mut h: u64;

    if len >= 32 {
        let mut v1 = seed.wrapping_add(XXH_P1).wrapping_add(XXH_P2);
        let mut v2 = seed.wrapping_add(XXH_P2);
        let mut v3 = seed;
        let mut v4 = seed.wrapping_sub(XXH_P1);

        while p + 64 <= len {
            let chunk = &buf[p..p + 64];
            v1 = xxh_round(v1, load_le64_fast(chunk, 0));
            v2 = xxh_round(v2, load_le64_fast(chunk, 8));
            v3 = xxh_round(v3, load_le64_fast(chunk, 16));
            v4 = xxh_round(v4, load_le64_fast(chunk, 24));
            v1 = xxh_round(v1, load_le64_fast(chunk, 32));
            v2 = xxh_round(v2, load_le64_fast(chunk, 40));
            v3 = xxh_round(v3, load_le64_fast(chunk, 48));
            v4 = xxh_round(v4, load_le64_fast(chunk, 56));
            p += 64;
        }
        while p + 32 <= len {
            let chunk = &buf[p..p + 32];
            v1 = xxh_round(v1, load_le64_fast(chunk, 0));
            v2 = xxh_round(v2, load_le64_fast(chunk, 8));
            v3 = xxh_round(v3, load_le64_fast(chunk, 16));
            v4 = xxh_round(v4, load_le64_fast(chunk, 24));
            p += 32;
        }
        h = v1
            .rotate_left(1)
            .wrapping_add(v2.rotate_left(7))
            .wrapping_add(v3.rotate_left(12))
            .wrapping_add(v4.rotate_left(18));
        h = xxh_merge_round(h, v1);
        h = xxh_merge_round(h, v2);
        h = xxh_merge_round(h, v3);
        h = xxh_merge_round(h, v4);
    } else {
        h = seed.wrapping_add(XXH_P5);
    }

    h = h.wrapping_add(len as u64);
    while p + 8 <= len {
        let k1 = xxh_round(0, load_le64_fast(buf, p));
        h ^= k1;
        h = h.rotate_left(27).wrapping_mul(XXH_P1).wrapping_add(XXH_P4);
        p += 8;
    }
    while p + 4 <= len {
        let w = u32::from_le_bytes(buf[p..p + 4].try_into().unwrap()) as u64;
        h ^= w.wrapping_mul(XXH_P1);
        h = h.rotate_left(23).wrapping_mul(XXH_P2).wrapping_add(XXH_P3);
        p += 4;
    }
    while p < len {
        h ^= (buf[p] as u64).wrapping_mul(XXH_P5);
        h = h.rotate_left(11).wrapping_mul(XXH_P1);
        p += 1;
    }

    h ^= h >> 33;
    h = h.wrapping_mul(XXH_P2);
    h ^= h >> 29;
    h = h.wrapping_mul(XXH_P3);
    h ^= h >> 32;
    h
}

// ============================================================================
// 3. Unsigned LEB128 Varint Codec (262,144 deltas)
// ============================================================================
const VARINT_N: usize = 262_144;

fn make_varint_vals() -> Vec<u64> {
    let mut vals = Vec::with_capacity(VARINT_N);
    let mut state = 0x1234_5678_9ABC_DEF0u64;
    for _ in 0..VARINT_N {
        let r = splitmix64_next(&mut state);
        let bucket = r % 100;
        let payload = r >> 16;
        let v = if bucket < 70 {
            payload & 127
        } else if bucket < 95 {
            128 + (payload % 16256)
        } else {
            16384 + (payload % 1032192)
        };
        vals.push(v);
    }
    vals
}

fn bench_varint_idiomatic(vals: &[u64], enc: &mut [u8]) -> u64 {
    let vals = black_box(vals);
    let mut pos = 0usize;
    for &val in vals {
        let mut v = val;
        while v >= 128 {
            enc[pos] = ((v & 127) | 128) as u8;
            pos += 1;
            v >>= 7;
        }
        enc[pos] = v as u8;
        pos += 1;
    }
    let encoded_len = pos as u64;
    let mut decoded_sum = 0u64;
    let mut p = 0usize;
    for _ in 0..vals.len() {
        let mut v = 0u64;
        let mut shift = 0u32;
        loop {
            let b = enc[p];
            p += 1;
            v |= ((b & 127) as u64) << shift;
            if (b & 128) == 0 {
                break;
            }
            shift += 7;
        }
        decoded_sum = decoded_sum.wrapping_add(v);
    }
    encoded_len.wrapping_mul(1_000_003) ^ decoded_sum
}

fn bench_varint_optimized(vals: &[u64], enc: &mut [u8]) -> u64 {
    let vals = black_box(vals);
    let mut pos = 0usize;
    let ep = enc.as_mut_ptr();
    unsafe {
        for &val in vals {
            if val < 16384 {
                let v32 = val as u32;
                let hi = v32 >> 7;
                let cont = (hi != 0) as u32;
                let w = (v32 & 127) | (cont << 7) | (hi << 8);
                std::ptr::write_unaligned(ep.add(pos) as *mut u32, w);
                pos += 1 + cont as usize;
            } else if val < 2_097_152 {
                let v32 = val as u32;
                let w = (v32 & 127) | 128 | (((v32 >> 7) & 127) << 8) | 32768 | ((v32 >> 14) << 16);
                std::ptr::write_unaligned(ep.add(pos) as *mut u32, w);
                pos += 3;
            } else {
                let mut v = val;
                while v >= 128 {
                    *ep.add(pos) = ((v & 127) | 128) as u8;
                    pos += 1;
                    v >>= 7;
                }
                *ep.add(pos) = v as u8;
                pos += 1;
            }
        }
    }
    let encoded_len = pos as u64;
    let mut decoded_sum = 0u64;
    let mut p = 0usize;
    let n = vals.len();
    let rp = enc.as_ptr();
    unsafe {
        for _ in 0..n {
            let w = std::ptr::read_unaligned(rp.add(p) as *const u32);
            let b0 = w & 255;
            let b1 = (w >> 8) & 255;
            if (b0 & b1) < 128 {
                let two = b0 >> 7;
                let mask = 0u32.wrapping_sub(two);
                decoded_sum = decoded_sum.wrapping_add(((b0 & 127) | ((b1 & mask) << 7)) as u64);
                p += 1 + two as usize;
            } else {
                let b2 = (w >> 16) & 255;
                if b2 < 128 {
                    decoded_sum = decoded_sum.wrapping_add(((b0 & 127) | ((b1 & 127) << 7) | (b2 << 14)) as u64);
                    p += 3;
                } else {
                    let mut v = ((b0 & 127) as u64) | (((b1 & 127) as u64) << 7) | (((b2 & 127) as u64) << 14);
                    p += 3;
                    let mut shift = 21u32;
                    loop {
                        let b = *rp.add(p);
                        p += 1;
                        v |= ((b & 127) as u64) << shift;
                        if b < 128 {
                            break;
                        }
                        shift += 7;
                    }
                    decoded_sum = decoded_sum.wrapping_add(v);
                }
            }
        }
    }
    encoded_len.wrapping_mul(1_000_003) ^ decoded_sum
}

// ============================================================================
// 4. UTF-8 Validation & Codepoint Counting (512 KiB valid UTF-8)
// ============================================================================
const UTF8_LEN: usize = 524_288;
const UTF8_LINES: usize = 8_192;

fn make_utf8_buf() -> Vec<u8> {
    let mut buf = Vec::with_capacity(UTF8_LEN);
    for line in 0..UTF8_LINES {
        if (line % 5) != 4 {
            buf.extend_from_slice(b"2026-12-04 INFO worker=");
            let w = line % 100;
            buf.push(b'0' + (w / 10) as u8);
            buf.push(b'0' + (w % 10) as u8);
            buf.extend_from_slice(b" req=");
            let r = (line * 131 + 7) % 100_000;
            buf.push(b'0' + ((r / 10_000) % 10) as u8);
            buf.push(b'0' + ((r / 1_000) % 10) as u8);
            buf.push(b'0' + ((r / 100) % 10) as u8);
            buf.push(b'0' + ((r / 10) % 10) as u8);
            buf.push(b'0' + (r % 10) as u8);
            buf.extend_from_slice(b" status=200 msg=valid_ascii_\n");
        } else {
            for _ in 0..7 {
                buf.extend_from_slice(&[0xC3, 0xA9, 0xE2, 0x82, 0xAC, 0xF0, 0x9F, 0x98, 0x80]);
            }
            buf.push(b'\n');
        }
    }
    assert_eq!(buf.len(), UTF8_LEN);
    buf
}

fn bench_utf8_idiomatic(buf: &[u8]) -> u64 {
    let buf = black_box(buf);
    let n = buf.len();
    let mut codepoints = 0u64;
    let mut multibyte = 0u64;
    let mut valid = 1u64;
    let mut i = 0usize;
    while i < n {
        let b0 = buf[i];
        if b0 < 0x80 {
            codepoints += 1;
            i += 1;
        } else if (0xC2..=0xDF).contains(&b0) {
            if i + 1 >= n || (buf[i + 1] & 0xC0) != 0x80 {
                valid = 0;
                break;
            }
            codepoints += 1;
            multibyte += 1;
            i += 2;
        } else if (0xE0..=0xEF).contains(&b0) {
            if i + 2 >= n {
                valid = 0;
                break;
            }
            let b1 = buf[i + 1];
            let b2 = buf[i + 2];
            if (b1 & 0xC0) != 0x80 || (b2 & 0xC0) != 0x80 {
                valid = 0;
                break;
            }
            if (b0 == 0xE0 && b1 < 0xA0) || (b0 == 0xED && b1 >= 0xA0) {
                valid = 0;
                break;
            }
            codepoints += 1;
            multibyte += 1;
            i += 3;
        } else if (0xF0..=0xF4).contains(&b0) {
            if i + 3 >= n {
                valid = 0;
                break;
            }
            let b1 = buf[i + 1];
            let b2 = buf[i + 2];
            let b3 = buf[i + 3];
            if (b1 & 0xC0) != 0x80 || (b2 & 0xC0) != 0x80 || (b3 & 0xC0) != 0x80 {
                valid = 0;
                break;
            }
            if (b0 == 0xF0 && b1 < 0x90) || (b0 == 0xF4 && b1 >= 0x90) {
                valid = 0;
                break;
            }
            codepoints += 1;
            multibyte += 1;
            i += 4;
        } else {
            valid = 0;
            break;
        }
    }
    codepoints * 1_000_003 + multibyte * 131 + valid
}

#[cfg(target_arch = "x86_64")]
fn bench_utf8_optimized(buf: &[u8]) -> u64 {
    use std::arch::x86_64::*;

    let buf = black_box(buf);
    let n = buf.len();
    let mut codepoints = 0u64;
    let mut multibyte = 0u64;
    let mut i = 0usize;
    let bp = buf.as_ptr();

    unsafe {
        let fe = _mm256_set1_epi8(0xFEu8 as i8);
        let c0 = _mm256_set1_epi8(0xC0u8 as i8);
        let e0 = _mm256_set1_epi8(0xE0u8 as i8);
        let ed = _mm256_set1_epi8(0xEDu8 as i8);
        let f0 = _mm256_set1_epi8(0xF0u8 as i8);
        let f4 = _mm256_set1_epi8(0xF4u8 as i8);
        let sign80 = _mm256_set1_epi8(0x80u8 as i8);
        let f4_bias = _mm256_set1_epi8((0xF4u8 ^ 0x80u8) as i8);

        while i + 32 <= n {
            let bytes = _mm256_loadu_si256(bp.add(i) as *const __m256i);
            let high = _mm256_movemask_epi8(bytes) as u32;
            if high == 0 {
                i += 32;
                codepoints += 32;
                continue;
            }
            let twice = _mm256_add_epi8(bytes, bytes);
            let four_times = _mm256_add_epi8(twice, twice);
            let bit5 = _mm256_movemask_epi8(four_times) as u32;
            let bit4 = _mm256_movemask_epi8(_mm256_add_epi8(four_times, four_times)) as u32;
            let lead = high & (_mm256_movemask_epi8(twice) as u32);
            let three_or_more = lead & bit5;
            let four = three_or_more & bit4;
            let cont = high ^ lead;
            let expected = (lead << 1) | (three_or_more << 2) | (four << 3);
            if expected != cont {
                break;
            }
            let illegal = _mm256_or_si256(
                _mm256_cmpeq_epi8(_mm256_and_si256(bytes, fe), c0),
                _mm256_cmpgt_epi8(_mm256_xor_si256(bytes, sign80), f4_bias),
            );
            if _mm256_movemask_epi8(illegal) != 0 {
                break;
            }
            let e0_next = (_mm256_movemask_epi8(_mm256_cmpeq_epi8(bytes, e0)) as u32) << 1;
            let ed_next = (_mm256_movemask_epi8(_mm256_cmpeq_epi8(bytes, ed)) as u32) << 1;
            let f0_next = (_mm256_movemask_epi8(_mm256_cmpeq_epi8(bytes, f0)) as u32) << 1;
            let f4_next = (_mm256_movemask_epi8(_mm256_cmpeq_epi8(bytes, f4)) as u32) << 1;
            let top = bit5 | bit4;
            if (e0_next & bit5) != e0_next
                || (ed_next & bit5) != 0
                || (f0_next & top) != f0_next
                || (f4_next & top) != 0
            {
                break;
            }

            let tail = if (lead & 0x8000_0000) != 0 {
                1u32
            } else if (three_or_more & 0x4000_0000) != 0 {
                2u32
            } else if (four & 0x2000_0000) != 0 {
                3u32
            } else {
                0u32
            };
            let used = 0xFFFF_FFFFu32 >> tail;
            let count = 32 - tail;
            codepoints += (count - (cont & used).count_ones()) as u64;
            multibyte += (lead & used).count_ones() as u64;
            i += count as usize;
        }
    }

    let mut valid = 1u64;
    while i < n {
        let b0 = buf[i];
        if b0 < 0x80 {
            codepoints += 1;
            i += 1;
        } else if (0xC2..=0xDF).contains(&b0) {
            if i + 1 >= n || (buf[i + 1] & 0xC0) != 0x80 {
                valid = 0;
                break;
            }
            codepoints += 1;
            multibyte += 1;
            i += 2;
        } else if (0xE0..=0xEF).contains(&b0) {
            if i + 2 >= n {
                valid = 0;
                break;
            }
            let b1 = buf[i + 1];
            let b2 = buf[i + 2];
            if (b1 & 0xC0) != 0x80 || (b2 & 0xC0) != 0x80 {
                valid = 0;
                break;
            }
            if (b0 == 0xE0 && b1 < 0xA0) || (b0 == 0xED && b1 >= 0xA0) {
                valid = 0;
                break;
            }
            codepoints += 1;
            multibyte += 1;
            i += 3;
        } else if (0xF0..=0xF4).contains(&b0) {
            if i + 3 >= n {
                valid = 0;
                break;
            }
            let b1 = buf[i + 1];
            let b2 = buf[i + 2];
            let b3 = buf[i + 3];
            if (b1 & 0xC0) != 0x80 || (b2 & 0xC0) != 0x80 || (b3 & 0xC0) != 0x80 {
                valid = 0;
                break;
            }
            if (b0 == 0xF0 && b1 < 0x90) || (b0 == 0xF4 && b1 >= 0x90) {
                valid = 0;
                break;
            }
            codepoints += 1;
            multibyte += 1;
            i += 4;
        } else {
            valid = 0;
            break;
        }
    }
    codepoints * 1_000_003 + multibyte * 131 + valid
}

#[cfg(target_arch = "aarch64")]
fn bench_utf8_optimized(buf: &[u8]) -> u64 {
    use std::arch::aarch64::*;

    let buf = black_box(buf);
    let n = buf.len();
    let mut codepoints = 0u64;
    let mut multibyte = 0u64;
    let mut i = 0usize;
    let bp = buf.as_ptr();

    unsafe {
        let zero = vdupq_n_u8(0);
        let v_neg64 = vdupq_n_s8(-64);
        let v_c0 = vdupq_n_u8(0xC0);
        let v_e0 = vdupq_n_u8(0xE0);
        let v_ed = vdupq_n_u8(0xED);
        let v_f0 = vdupq_n_u8(0xF0);
        let v_f4 = vdupq_n_u8(0xF4);
        let v_fe = vdupq_n_u8(0xFE);
        let v_a0 = vdupq_n_u8(0xA0);
        let v_90 = vdupq_n_u8(0x90);

        while i + 16 <= n {
            let bytes = vld1q_u8(bp.add(i));
            if i + 32 <= n {
                let b1 = vld1q_u8(bp.add(i + 16));
                if vmaxvq_u8(vorrq_u8(bytes, b1)) < 0x80 {
                    i += 32;
                    codepoints += 32;
                    continue;
                }
            }
            if vmaxvq_u8(bytes) < 0x80 {
                i += 16;
                codepoints += 16;
                continue;
            }

            let is_cont = vcltq_s8(vreinterpretq_s8_u8(bytes), v_neg64);
            let is_lead = vcgeq_u8(bytes, v_c0);
            let is_3plus = vcgeq_u8(bytes, v_e0);
            let is_4 = vcgeq_u8(bytes, v_f0);

            let exp1 = vextq_u8::<15>(zero, is_lead);
            let exp2 = vextq_u8::<14>(zero, is_3plus);
            let exp3 = vextq_u8::<13>(zero, is_4);
            let expected = vorrq_u8(vorrq_u8(exp1, exp2), exp3);

            let bad_c0c1 = vceqq_u8(vandq_u8(bytes, v_fe), v_c0);
            let bad_gt_f4 = vcgtq_u8(bytes, v_f4);

            let prev = vextq_u8::<15>(zero, bytes);
            let bad_e0 = vandq_u8(vceqq_u8(prev, v_e0), vcltq_u8(bytes, v_a0));
            let bad_ed = vandq_u8(vceqq_u8(prev, v_ed), vcgeq_u8(bytes, v_a0));
            let bad_f0 = vandq_u8(vceqq_u8(prev, v_f0), vcltq_u8(bytes, v_90));
            let bad_f4 = vandq_u8(vceqq_u8(prev, v_f4), vcgeq_u8(bytes, v_90));

            let err = vorrq_u8(
                vorrq_u8(veorq_u8(expected, is_cont), vorrq_u8(bad_c0c1, bad_gt_f4)),
                vorrq_u8(vorrq_u8(bad_e0, bad_ed), vorrq_u8(bad_f0, bad_f4)),
            );
            if vmaxvq_u8(err) != 0 {
                break;
            }

            let tail = if *bp.add(i + 15) >= 0xC0 {
                1usize
            } else if *bp.add(i + 14) >= 0xE0 {
                2usize
            } else if *bp.add(i + 13) >= 0xF0 {
                3usize
            } else {
                0usize
            };

            let total_cont = 0u8.wrapping_sub(vaddvq_u8(is_cont)) as u64;
            let total_lead = 0u8.wrapping_sub(vaddvq_u8(is_lead)) as u64;
            let count = 16 - tail;
            let used_cont = total_cont - tail.saturating_sub(1) as u64;
            let used_lead = total_lead - (tail > 0) as u64;
            codepoints += count as u64 - used_cont;
            multibyte += used_lead;
            i += count;
        }
    }

    let mut valid = 1u64;
    while i < n {
        let b0 = buf[i];
        if b0 < 0x80 {
            codepoints += 1;
            i += 1;
        } else if (0xC2..=0xDF).contains(&b0) {
            if i + 1 >= n || (buf[i + 1] & 0xC0) != 0x80 {
                valid = 0;
                break;
            }
            codepoints += 1;
            multibyte += 1;
            i += 2;
        } else if (0xE0..=0xEF).contains(&b0) {
            if i + 2 >= n {
                valid = 0;
                break;
            }
            let b1 = buf[i + 1];
            let b2 = buf[i + 2];
            if (b1 & 0xC0) != 0x80 || (b2 & 0xC0) != 0x80 {
                valid = 0;
                break;
            }
            if (b0 == 0xE0 && b1 < 0xA0) || (b0 == 0xED && b1 >= 0xA0) {
                valid = 0;
                break;
            }
            codepoints += 1;
            multibyte += 1;
            i += 3;
        } else if (0xF0..=0xF4).contains(&b0) {
            if i + 3 >= n {
                valid = 0;
                break;
            }
            let b1 = buf[i + 1];
            let b2 = buf[i + 2];
            let b3 = buf[i + 3];
            if (b1 & 0xC0) != 0x80 || (b2 & 0xC0) != 0x80 || (b3 & 0xC0) != 0x80 {
                valid = 0;
                break;
            }
            if (b0 == 0xF0 && b1 < 0x90) || (b0 == 0xF4 && b1 >= 0x90) {
                valid = 0;
                break;
            }
            codepoints += 1;
            multibyte += 1;
            i += 4;
        } else {
            valid = 0;
            break;
        }
    }
    codepoints * 1_000_003 + multibyte * 131 + valid
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_utf8_optimized(buf: &[u8]) -> u64 {
    bench_utf8_idiomatic(buf)
}

fn main() {
    let data_buf = make_data_buf();
    let crc_tbl = make_crc_tables();
    let varint_vals = make_varint_vals();
    let mut varint_enc = vec![0u8; VARINT_N * 4];
    let utf8_buf = make_utf8_buf();

    bench_run("crc32", "idiomatic", || bench_crc32_idiomatic(&data_buf, &crc_tbl), 15_000_000, 15);
    bench_run("crc32", "optimized", || bench_crc32_optimized(&data_buf, &crc_tbl), 15_000_000, 15);
    bench_run("xxhash64", "idiomatic", || bench_xxhash64_idiomatic(&data_buf), 15_000_000, 15);
    bench_run("xxhash64", "optimized", || bench_xxhash64_optimized(&data_buf), 15_000_000, 15);
    bench_run("varint_codec", "idiomatic", || bench_varint_idiomatic(&varint_vals, &mut varint_enc), 15_000_000, 15);
    bench_run("varint_codec", "optimized", || bench_varint_optimized(&varint_vals, &mut varint_enc), 15_000_000, 15);
    bench_run("utf8_count", "idiomatic", || bench_utf8_idiomatic(&utf8_buf), 15_000_000, 15);
    bench_run("utf8_count", "optimized", || bench_utf8_optimized(&utf8_buf), 15_000_000, 15);
}

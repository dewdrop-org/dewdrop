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
    t0: [u32; 256],
    t1: [u32; 256],
    t2: [u32; 256],
    t3: [u32; 256],
}

fn make_crc_tables() -> CrcTables {
    let mut t0 = [0u32; 256];
    let mut t1 = [0u32; 256];
    let mut t2 = [0u32; 256];
    let mut t3 = [0u32; 256];
    for b in 0..256 {
        let mut c = b as u32;
        for _ in 0..8 {
            c = if (c & 1) != 0 { (c >> 1) ^ 0xEDB88320 } else { c >> 1 };
        }
        t0[b] = c;
    }
    for b in 0..256 {
        let c1 = (t0[b] >> 8) ^ t0[(t0[b] & 0xFF) as usize];
        let c2 = (c1 >> 8) ^ t0[(c1 & 0xFF) as usize];
        let c3 = (c2 >> 8) ^ t0[(c2 & 0xFF) as usize];
        t1[b] = c1;
        t2[b] = c2;
        t3[b] = c3;
    }
    CrcTables { t0, t1, t2, t3 }
}

// ============================================================================
// 1. IEEE CRC-32 (1 MiB buffer: 1-byte LUT vs Slicing-by-4)
// ============================================================================
fn bench_crc32_idiomatic(buf: &[u8], tbl: &CrcTables) -> u64 {
    let buf = black_box(buf);
    let mut crc = 0xFFFF_FFFFu32;
    for &b in buf {
        crc = (crc >> 8) ^ tbl.t0[((crc ^ b as u32) & 0xFF) as usize];
    }
    (crc ^ 0xFFFF_FFFFu32) as u64
}

fn bench_crc32_optimized(buf: &[u8], tbl: &CrcTables) -> u64 {
    let buf = black_box(buf);
    let mut crc = 0xFFFF_FFFFu32;
    let mut chunks = buf.chunks_exact(4);
    for c in &mut chunks {
        let w = u32::from_le_bytes([c[0], c[1], c[2], c[3]]);
        crc ^= w;
        crc = tbl.t3[(crc & 0xFF) as usize]
            ^ tbl.t2[((crc >> 8) & 0xFF) as usize]
            ^ tbl.t1[((crc >> 16) & 0xFF) as usize]
            ^ tbl.t0[(crc >> 24) as usize];
    }
    for &b in chunks.remainder() {
        crc = (crc >> 8) ^ tbl.t0[((crc ^ b as u32) & 0xFF) as usize];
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

#[inline(never)]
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
    for &val in vals {
        if val < 16384 {
            let hi = (val >> 7) as u32;
            let cont = (hi != 0) as u32;
            enc[pos] = ((val as u32 & 127) | (cont << 7)) as u8;
            enc[pos + 1] = hi as u8;
            pos += 1 + cont as usize;
        } else {
            let mut v = val;
            while v >= 128 {
                enc[pos] = ((v & 127) | 128) as u8;
                pos += 1;
                v >>= 7;
            }
            enc[pos] = v as u8;
            pos += 1;
        }
    }
    let encoded_len = pos as u64;
    let mut decoded_sum = 0u64;
    let mut p = 0usize;
    let n = vals.len();
    for _ in 0..n {
        let b0 = enc[p] as u32;
        let b1 = enc[p + 1] as u32;
        if (b0 & b1) < 128 {
            let two = b0 >> 7;
            let mask = 0u32.wrapping_sub(two);
            decoded_sum = decoded_sum.wrapping_add(((b0 & 127) | ((b1 & mask) << 7)) as u64);
            p += 1 + two as usize;
        } else {
            let mut v = ((b0 & 127) as u64) | (((b1 & 127) as u64) << 7);
            p += 2;
            let mut shift = 14u32;
            loop {
                let b = enc[p];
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

fn bench_utf8_optimized(buf: &[u8]) -> u64 {
    let buf = black_box(buf);
    let n = buf.len();
    let mut codepoints = 0u64;
    let mut multibyte = 0u64;
    let mut valid = 1u64;
    let mut i = 0usize;
    while i < n {
        let b0 = buf[i];
        if b0 < 0x80 {
            while i + 8 <= n {
                let w = u64::from_le_bytes(buf[i..i + 8].try_into().unwrap());
                if (w & 0x8080_8080_8080_8080) == 0 {
                    codepoints += 8;
                    i += 8;
                } else {
                    break;
                }
            }
            while i < n && buf[i] < 0x80 {
                codepoints += 1;
                i += 1;
            }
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

import std;
import os;
import bench_common;

// ============================================================================
// Shared 1 MiB deterministic data buffer & CRC-32 tables
// ============================================================================
let DATA_LEN = 1048576;

fn make_data_buf(out: u8[>..]&) {
    out.resize(DATA_LEN, 0);
    for i in DATA_LEN {
        out[i] = (((i * 131 + 17) ^ (i >> 5)) & 255) as! u8;
    }
}

fn init_crc_tables(tbl: u32[4096]&) {
    for b in 256 {
        var c = b as! u32;
        for k in 8 {
            if (c & 1) != 0 { c = (c >> 1) ^ 0xEDB88320; }
            else { c = c >> 1; }
        }
        tbl[b] = c;
    }
    for s in 1..16 {
        let prev_off = (s - 1) * 256;
        let cur_off = s * 256;
        for b in 256 {
            let c = tbl[prev_off + b];
            tbl[cur_off + b] = (c >> 8) ^ tbl[(c & 255) as! i64];
        }
    }
}

// ============================================================================
// 1. IEEE CRC-32 (1 MiB buffer: 1-byte LUT vs Slicing-by-16)
// ============================================================================
fn bench_crc32_idiomatic(buf: const u8[:], tbl: const u32[4096]&) -> u64 {
    let n = buf.len;
    var crc: u32 = 0xFFFFFFFF;
    for i in n {
        let idx = ((crc ^ buf[i]) & 255) as! i64;
        crc = (crc >> 8) ^ tbl[idx];
    }
    return crc ^ 0xFFFFFFFF;
}

checkfree fn bench_crc32_optimized(buf: const u8[:], tbl: const u32[4096]&) -> u64 {
    let n = buf.len;
    var crc: u32 = 0xFFFFFFFF;
    var i = 0;
    while i + 16 <= n {
        let w0: u32 = (buf[i] | ((buf[i + 1] as u32) << 8) |
                       ((buf[i + 2] as u32) << 16) | ((buf[i + 3] as u32) << 24)) ^ crc;
        let w1: u32 = buf[i + 4] | ((buf[i + 5] as u32) << 8) |
                      ((buf[i + 6] as u32) << 16) | ((buf[i + 7] as u32) << 24);
        let w2: u32 = buf[i + 8] | ((buf[i + 9] as u32) << 8) |
                      ((buf[i + 10] as u32) << 16) | ((buf[i + 11] as u32) << 24);
        let w3: u32 = buf[i + 12] | ((buf[i + 13] as u32) << 8) |
                      ((buf[i + 14] as u32) << 16) | ((buf[i + 15] as u32) << 24);
        crc = tbl[3840 + ((w0 & 255) as! i64)] ^
              tbl[3584 + (((w0 >> 8) & 255) as! i64)] ^
              tbl[3328 + (((w0 >> 16) & 255) as! i64)] ^
              tbl[3072 + ((w0 >> 24) as! i64)] ^
              tbl[2816 + ((w1 & 255) as! i64)] ^
              tbl[2560 + (((w1 >> 8) & 255) as! i64)] ^
              tbl[2304 + (((w1 >> 16) & 255) as! i64)] ^
              tbl[2048 + ((w1 >> 24) as! i64)] ^
              tbl[1792 + ((w2 & 255) as! i64)] ^
              tbl[1536 + (((w2 >> 8) & 255) as! i64)] ^
              tbl[1280 + (((w2 >> 16) & 255) as! i64)] ^
              tbl[1024 + ((w2 >> 24) as! i64)] ^
              tbl[768 + ((w3 & 255) as! i64)] ^
              tbl[512 + (((w3 >> 8) & 255) as! i64)] ^
              tbl[256 + (((w3 >> 16) & 255) as! i64)] ^
              tbl[(w3 >> 24) as! i64];
        i += 16;
    }
    while i < n {
        let idx = ((crc ^ buf[i]) & 255) as! i64;
        crc = (crc >> 8) ^ tbl[idx];
        i += 1;
    }
    return crc ^ 0xFFFFFFFF;
}

// ============================================================================
// 2. xxHash64 (1 MiB buffer: byte-loading helper vs unrolled 2-stripe fast load)
// ============================================================================
let XXH_P1: u64 = 11400714785074694791;
let XXH_P2: u64 = 14029467366897019727;
let XXH_P3: u64 = 1609587929392839161;
let XXH_P4: u64 = 9650029242287828579;
let XXH_P5: u64 = 2870177450012600261;

checkfree inline fn rotl64(x: u64, r: u64) -> u64 { (x << r) | (x >> (64 - r)) }

checkfree inline fn xxh_round(acc: u64, input: u64) -> u64 {
    return rotl64(acc + input * XXH_P2, 31) * XXH_P1;
}

checkfree inline fn xxh_merge_round(acc: u64, val: u64) -> u64 {
    let v = xxh_round(0, val);
    return (acc ^ v) * XXH_P1 + XXH_P4;
}

inline fn load_le64_bytes(buf: const u8[:], off: i64) -> u64 {
    return (buf[off] as u64) | ((buf[off + 1] as u64) << 8) |
           ((buf[off + 2] as u64) << 16) | ((buf[off + 3] as u64) << 24) |
           ((buf[off + 4] as u64) << 32) | ((buf[off + 5] as u64) << 40) |
           ((buf[off + 6] as u64) << 48) | ((buf[off + 7] as u64) << 56);
}

checkfree inline fn load_le64_fast(buf: const u8[:], off: i64) -> u64 {
    return buf[off] | ((buf[off + 1] as u64) << 8) |
           ((buf[off + 2] as u64) << 16) | ((buf[off + 3] as u64) << 24) |
           ((buf[off + 4] as u64) << 32) | ((buf[off + 5] as u64) << 40) |
           ((buf[off + 6] as u64) << 48) | ((buf[off + 7] as u64) << 56);
}

fn bench_xxhash64_idiomatic(buf: const u8[:]) -> u64 {
    let len = buf.len;
    let seed: u64 = 0;
    var p = 0;
    var h: u64 = 0;

    if len >= 32 {
        var v1 = seed + XXH_P1 + XXH_P2;
        var v2 = seed + XXH_P2;
        var v3 = seed;
        var v4 = seed - XXH_P1;

        while p + 32 <= len {
            v1 = xxh_round(v1, load_le64_bytes(buf, p));
            v2 = xxh_round(v2, load_le64_bytes(buf, p + 8));
            v3 = xxh_round(v3, load_le64_bytes(buf, p + 16));
            v4 = xxh_round(v4, load_le64_bytes(buf, p + 24));
            p += 32;
        }
        h = rotl64(v1, 1) + rotl64(v2, 7) + rotl64(v3, 12) + rotl64(v4, 18);
        h = xxh_merge_round(h, v1);
        h = xxh_merge_round(h, v2);
        h = xxh_merge_round(h, v3);
        h = xxh_merge_round(h, v4);
    } else {
        h = seed + XXH_P5;
    }

    h += len as! u64;
    while p + 8 <= len {
        let k1 = xxh_round(0, load_le64_bytes(buf, p));
        h ^= k1;
        h = rotl64(h, 27) * XXH_P1 + XXH_P4;
        p += 8;
    }
    while p + 4 <= len {
        let k1 = (buf[p] as u64) | ((buf[p + 1] as u64) << 8) |
                 ((buf[p + 2] as u64) << 16) | ((buf[p + 3] as u64) << 24);
        h ^= k1 * XXH_P1;
        h = rotl64(h, 23) * XXH_P2 + XXH_P3;
        p += 4;
    }
    while p < len {
        h ^= (buf[p] as u64) * XXH_P5;
        h = rotl64(h, 11) * XXH_P1;
        p += 1;
    }

    h ^= h >> 33;
    h *= XXH_P2;
    h ^= h >> 29;
    h *= XXH_P3;
    h ^= h >> 32;
    return h;
}

checkfree fn bench_xxhash64_optimized(buf: const u8[:]) -> u64 {
    let len = buf.len;
    let seed: u64 = 0;
    var p = 0;
    var h: u64 = 0;

    if len >= 32 {
        var v1 = seed + XXH_P1 + XXH_P2;
        var v2 = seed + XXH_P2;
        var v3 = seed;
        var v4 = seed - XXH_P1;

        while p + 64 <= len {
            v1 = xxh_round(v1, load_le64_fast(buf, p));
            v2 = xxh_round(v2, load_le64_fast(buf, p + 8));
            v3 = xxh_round(v3, load_le64_fast(buf, p + 16));
            v4 = xxh_round(v4, load_le64_fast(buf, p + 24));
            v1 = xxh_round(v1, load_le64_fast(buf, p + 32));
            v2 = xxh_round(v2, load_le64_fast(buf, p + 40));
            v3 = xxh_round(v3, load_le64_fast(buf, p + 48));
            v4 = xxh_round(v4, load_le64_fast(buf, p + 56));
            p += 64;
        }
        while p + 32 <= len {
            v1 = xxh_round(v1, load_le64_fast(buf, p));
            v2 = xxh_round(v2, load_le64_fast(buf, p + 8));
            v3 = xxh_round(v3, load_le64_fast(buf, p + 16));
            v4 = xxh_round(v4, load_le64_fast(buf, p + 24));
            p += 32;
        }
        h = rotl64(v1, 1) + rotl64(v2, 7) + rotl64(v3, 12) + rotl64(v4, 18);
        h = xxh_merge_round(h, v1);
        h = xxh_merge_round(h, v2);
        h = xxh_merge_round(h, v3);
        h = xxh_merge_round(h, v4);
    } else {
        h = seed + XXH_P5;
    }

    h += len as! u64;
    while p + 8 <= len {
        let k1 = xxh_round(0, load_le64_fast(buf, p));
        h ^= k1;
        h = rotl64(h, 27) * XXH_P1 + XXH_P4;
        p += 8;
    }
    while p + 4 <= len {
        let k1 = (buf[p] as u64) | ((buf[p + 1] as u64) << 8) |
                 ((buf[p + 2] as u64) << 16) | ((buf[p + 3] as u64) << 24);
        h ^= k1 * XXH_P1;
        h = rotl64(h, 23) * XXH_P2 + XXH_P3;
        p += 4;
    }
    while p < len {
        h ^= (buf[p] as u64) * XXH_P5;
        h = rotl64(h, 11) * XXH_P1;
        p += 1;
    }

    h ^= h >> 33;
    h *= XXH_P2;
    h ^= h >> 29;
    h *= XXH_P3;
    h ^= h >> 32;
    return h;
}

// ============================================================================
// 3. Unsigned LEB128 Varint Codec (262,144 deltas)
// ============================================================================
let VARINT_N = 262144;

fn make_varint_vals(out: u64[>..]&) {
    out.resize(VARINT_N, 0);
    var state: u64 = 1311768467463790320; // 0x123456789ABCDEF0
    for i in VARINT_N {
        let r = splitmix64_next(state);
        let bucket = r % 100;
        let payload = r >> 16;
        if bucket < 70 {
            out[i] = payload & 127;
        } else if bucket < 95 {
            out[i] = 128 + (payload % 16256);
        } else {
            out[i] = 16384 + (payload % 1032192);
        }
    }
}

fn bench_varint_idiomatic(vals: const u64[:], enc: u8[:]) -> u64 {
    let n = vals.len;
    var pos = 0;
    for i in n {
        var v = vals[i];
        while v >= 128 {
            enc[pos] = ((v & 127) | 128) as! u8;
            pos += 1;
            v >>= 7;
        }
        enc[pos] = v as! u8;
        pos += 1;
    }
    let encoded_len = pos as! u64;
    var decoded_sum: u64 = 0;
    var p = 0;
    for i in n {
        var v: u64 = 0;
        var shift: u64 = 0;
        while true {
            let b = enc[p];
            p += 1;
            v |= ((b & 127) as u64) << shift;
            if (b & 128) == 0 { break; }
            shift += 7;
        }
        decoded_sum += v;
    }
    return (encoded_len * 1000003) ^ decoded_sum;
}

fn bench_varint_optimized(vals: const u64[:], enc: u8[:]) -> u64 {
    let n = vals.len;
    var pos = 0;
    for i in n {
        let val = vals[i];
        if val < 16384 {
            let hi = (val >> 7) as! u32;
            let cont: u32 = if hi != 0 { 1 } else { 0 };
            enc[pos] = (((val as! u32) & 127) | (cont << 7)) as! u8;
            enc[pos + 1] = hi as! u8;
            pos += 1 + (cont as! i64);
        } else if val < 2097152 {
            let v32 = val as! u32;
            enc[pos] = ((v32 & 127) | 128) as! u8;
            enc[pos + 1] = (((v32 >> 7) & 127) | 128) as! u8;
            enc[pos + 2] = (v32 >> 14) as! u8;
            pos += 3;
        } else {
            var v = val;
            while v >= 128 {
                enc[pos] = ((v & 127) | 128) as! u8;
                pos += 1;
                v >>= 7;
            }
            enc[pos] = v as! u8;
            pos += 1;
        }
    }
    let encoded_len = pos as! u64;
    var decoded_sum: u64 = 0;
    var p = 0;
    for i in n {
        let b0: u32 = enc[p];
        let b1: u32 = enc[p + 1];
        if (b0 & b1) < 128 {
            let two = b0 >> 7;
            let mask: u32 = (0 as u32) - two;
            decoded_sum += ((b0 & 127) | ((b1 & mask) << 7));
            p += 1 + (two as! i64);
        } else {
            let b2: u32 = enc[p + 2];
            if b2 < 128 {
                decoded_sum += ((b0 & 127) | ((b1 & 127) << 7) | (b2 << 14));
                p += 3;
            } else {
                var v: u64 = ((b0 & 127) as u64) | (((b1 & 127) as u64) << 7) | (((b2 & 127) as u64) << 14);
                p += 3;
                var shift: u64 = 21;
                while true {
                    let b = enc[p];
                    p += 1;
                    v |= ((b & 127) as u64) << shift;
                    if b < 128 { break; }
                    shift += 7;
                }
                decoded_sum += v;
            }
        }
    }
    return (encoded_len * 1000003) ^ decoded_sum;
}

// ============================================================================
// 4. UTF-8 Validation & Codepoint Counting (512 KiB valid UTF-8)
// ============================================================================
let UTF8_LINES = 8192;

fn make_utf8_buf(out: u8[>..]&) {
    let pfx = "2026-12-04 INFO worker=";
    let mid = " req=";
    let sfx = " status=200 msg=valid_ascii_\n";
    for line in UTF8_LINES {
        if (line % 5) != 4 {
            for k in pfx.len { out.push(pfx[k]); }
            let w = line % 100;
            out.push((48 + (w / 10)) as! u8);
            out.push((48 + (w % 10)) as! u8);
            for k in mid.len { out.push(mid[k]); }
            let r = (line * 131 + 7) % 100000;
            out.push((48 + ((r / 10000) % 10)) as! u8);
            out.push((48 + ((r / 1000) % 10)) as! u8);
            out.push((48 + ((r / 100) % 10)) as! u8);
            out.push((48 + ((r / 10) % 10)) as! u8);
            out.push((48 + (r % 10)) as! u8);
            for k in sfx.len { out.push(sfx[k]); }
        } else {
            for k in 7 {
                out.push(0xC3); out.push(0xA9);
                out.push(0xE2); out.push(0x82); out.push(0xAC);
                out.push(0xF0); out.push(0x9F); out.push(0x98); out.push(0x80);
            }
            out.push(0x0A);
        }
    }
}

fn bench_utf8_idiomatic(buf: const u8[:]) -> u64 {
    let n = buf.len;
    var codepoints: u64 = 0;
    var multibyte: u64 = 0;
    var valid: u64 = 1;
    var i = 0;
    while i < n {
        let b0 = buf[i];
        if b0 < 0x80 {
            codepoints += 1;
            i += 1;
        } else if b0 >= 0xC2 && b0 <= 0xDF {
            if i + 1 >= n || (buf[i + 1] & 0xC0) != 0x80 { valid = 0; break; }
            codepoints += 1;
            multibyte += 1;
            i += 2;
        } else if b0 >= 0xE0 && b0 <= 0xEF {
            if i + 2 >= n { valid = 0; break; }
            let b1 = buf[i + 1];
            let b2 = buf[i + 2];
            if (b1 & 0xC0) != 0x80 || (b2 & 0xC0) != 0x80 { valid = 0; break; }
            if (b0 == 0xE0 && b1 < 0xA0) || (b0 == 0xED && b1 >= 0xA0) { valid = 0; break; }
            codepoints += 1;
            multibyte += 1;
            i += 3;
        } else if b0 >= 0xF0 && b0 <= 0xF4 {
            if i + 3 >= n { valid = 0; break; }
            let b1 = buf[i + 1];
            let b2 = buf[i + 2];
            let b3 = buf[i + 3];
            if (b1 & 0xC0) != 0x80 || (b2 & 0xC0) != 0x80 || (b3 & 0xC0) != 0x80 { valid = 0; break; }
            if (b0 == 0xF0 && b1 < 0x90) || (b0 == 0xF4 && b1 >= 0x90) { valid = 0; break; }
            codepoints += 1;
            multibyte += 1;
            i += 4;
        } else {
            valid = 0;
            break;
        }
    }
    return codepoints * 1000003 + multibyte * 131 + valid;
}

checkfree simd fn bench_utf8_optimized(buf: const u8[:]) -> u64 {
    let n = buf.len;
    var codepoints: u64 = 0;
    var multibyte: u64 = 0;
    var valid: u64 = 1;
    var i = 0;
    while i >= 0 && i < n {
        let b0 = buf[i];
        if b0 < 0x80 {
            while i >= 0 && i + 32 <= n {
                let m0 = buf[i] | buf[i + 1] | buf[i + 2] | buf[i + 3] |
                         buf[i + 4] | buf[i + 5] | buf[i + 6] | buf[i + 7];
                let m1 = buf[i + 8] | buf[i + 9] | buf[i + 10] | buf[i + 11] |
                         buf[i + 12] | buf[i + 13] | buf[i + 14] | buf[i + 15];
                let m2 = buf[i + 16] | buf[i + 17] | buf[i + 18] | buf[i + 19] |
                         buf[i + 20] | buf[i + 21] | buf[i + 22] | buf[i + 23];
                let m3 = buf[i + 24] | buf[i + 25] | buf[i + 26] | buf[i + 27] |
                         buf[i + 28] | buf[i + 29] | buf[i + 30] | buf[i + 31];
                if (m0 | m1 | m2 | m3) < 0x80 {
                    codepoints += 32;
                    i += 32;
                } else {
                    break;
                }
            }
            while i >= 0 && i < n && buf[i] < 0x80 {
                codepoints += 1;
                i += 1;
            }
        } else if b0 >= 0xC2 && b0 <= 0xDF {
            if i + 1 >= n || (buf[i + 1] & 0xC0) != 0x80 { valid = 0; break; }
            codepoints += 1;
            multibyte += 1;
            i += 2;
        } else if b0 >= 0xE0 && b0 <= 0xEF {
            if i + 2 >= n { valid = 0; break; }
            let b1 = buf[i + 1];
            let b2 = buf[i + 2];
            if (b1 & 0xC0) != 0x80 || (b2 & 0xC0) != 0x80 { valid = 0; break; }
            if (b0 == 0xE0 && b1 < 0xA0) || (b0 == 0xED && b1 >= 0xA0) { valid = 0; break; }
            codepoints += 1;
            multibyte += 1;
            i += 3;
        } else if b0 >= 0xF0 && b0 <= 0xF4 {
            if i + 3 >= n { valid = 0; break; }
            let b1 = buf[i + 1];
            let b2 = buf[i + 2];
            let b3 = buf[i + 3];
            if (b1 & 0xC0) != 0x80 || (b2 & 0xC0) != 0x80 || (b3 & 0xC0) != 0x80 { valid = 0; break; }
            if (b0 == 0xF0 && b1 < 0x90) || (b0 == 0xF4 && b1 >= 0x90) { valid = 0; break; }
            codepoints += 1;
            multibyte += 1;
            i += 4;
        } else {
            valid = 0;
            break;
        }
    }
    return codepoints * 1000003 + multibyte * 131 + valid;
}

fn run_case(
    name: const u8[:], variant: const u8[:], id: i64,
    data_buf: const u8[:], crc_tbl: const u32[4096]&,
    varint_vals: const u64[:], varint_enc: u8[:], utf8_buf: const u8[:]
) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;
    let start0 = clock_ns();
    var chk: u64 = 0;
    if id == 0 { chk = bench_crc32_idiomatic(data_buf, crc_tbl); }
    else if id == 1 { chk = bench_crc32_optimized(data_buf, crc_tbl); }
    else if id == 2 { chk = bench_xxhash64_idiomatic(data_buf); }
    else if id == 3 { chk = bench_xxhash64_optimized(data_buf); }
    else if id == 4 { chk = bench_varint_idiomatic(varint_vals, varint_enc); }
    else if id == 5 { chk = bench_varint_optimized(varint_vals, varint_enc); }
    else if id == 6 { chk = bench_utf8_idiomatic(utf8_buf); }
    else { chk = bench_utf8_optimized(utf8_buf); }
    chk = bench_black_box(chk);
    var dt = clock_ns() - start0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }

    for w in 2 {
        if id == 0 { chk = bench_crc32_idiomatic(data_buf, crc_tbl); }
        else if id == 1 { chk = bench_crc32_optimized(data_buf, crc_tbl); }
        else if id == 2 { chk = bench_xxhash64_idiomatic(data_buf); }
        else if id == 3 { chk = bench_xxhash64_optimized(data_buf); }
        else if id == 4 { chk = bench_varint_idiomatic(varint_vals, varint_enc); }
        else if id == 5 { chk = bench_varint_optimized(varint_vals, varint_enc); }
        else if id == 6 { chk = bench_utf8_idiomatic(utf8_buf); }
        else { chk = bench_utf8_optimized(utf8_buf); }
        chk = bench_black_box(chk);
    }

    var samples: u64[>..] = [];
    for s in num_samples {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            if id == 0 { acc = bench_crc32_idiomatic(data_buf, crc_tbl); }
            else if id == 1 { acc = bench_crc32_optimized(data_buf, crc_tbl); }
            else if id == 2 { acc = bench_xxhash64_idiomatic(data_buf); }
            else if id == 3 { acc = bench_xxhash64_optimized(data_buf); }
            else if id == 4 { acc = bench_varint_idiomatic(varint_vals, varint_enc); }
            else if id == 5 { acc = bench_varint_optimized(varint_vals, varint_enc); }
            else if id == 6 { acc = bench_utf8_idiomatic(utf8_buf); }
            else { acc = bench_utf8_optimized(utf8_buf); }
            acc = bench_black_box(acc);
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report(name, variant, chk, batch, samples);
}

fn main() {
    var data_buf: u8[>..] = [];
    make_data_buf(data_buf);
    var crc_tbl: u32[4096] = [0; 4096];
    init_crc_tables(crc_tbl);

    var varint_vals: u64[>..] = [];
    make_varint_vals(varint_vals);
    var varint_enc: u8[>..] = [];
    varint_enc.resize(VARINT_N * 4, 0);

    var utf8_buf: u8[>..] = [];
    make_utf8_buf(utf8_buf);

    run_case("crc32", "idiomatic", 0, data_buf, crc_tbl, varint_vals, varint_enc, utf8_buf);
    run_case("crc32", "optimized", 1, data_buf, crc_tbl, varint_vals, varint_enc, utf8_buf);
    run_case("xxhash64", "idiomatic", 2, data_buf, crc_tbl, varint_vals, varint_enc, utf8_buf);
    run_case("xxhash64", "optimized", 3, data_buf, crc_tbl, varint_vals, varint_enc, utf8_buf);
    run_case("varint_codec", "idiomatic", 4, data_buf, crc_tbl, varint_vals, varint_enc, utf8_buf);
    run_case("varint_codec", "optimized", 5, data_buf, crc_tbl, varint_vals, varint_enc, utf8_buf);
    run_case("utf8_count", "idiomatic", 6, data_buf, crc_tbl, varint_vals, varint_enc, utf8_buf);
    run_case("utf8_count", "optimized", 7, data_buf, crc_tbl, varint_vals, varint_enc, utf8_buf);
}

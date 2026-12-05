const std = @import("std");
const common = @import("bench_common.zig");

// ============================================================================
// Shared 1 MiB deterministic data buffer & CRC-32 Slicing-by-16 tables
// ============================================================================
const DATA_LEN: usize = 1_048_576;

var g_data_buf: [DATA_LEN]u8 = undefined;
var g_crc_tbl: [16][256]u32 = undefined;

fn initDataAndCrcTables() void {
    for (0..DATA_LEN) |i| {
        const i32v: u32 = @intCast(i);
        g_data_buf[i] = @intCast(((i32v *% 131 +% 17) ^ (i32v >> 5)) & 255);
    }
    for (0..256) |b| {
        var c: u32 = @intCast(b);
        for (0..8) |_| {
            c = if ((c & 1) != 0) ((c >> 1) ^ 0xEDB88320) else (c >> 1);
        }
        g_crc_tbl[0][b] = c;
    }
    for (1..16) |s| {
        for (0..256) |b| {
            const prev = g_crc_tbl[s - 1][b];
            g_crc_tbl[s][b] = (prev >> 8) ^ g_crc_tbl[0][prev & 0xFF];
        }
    }
}

// ============================================================================
// 1. IEEE CRC-32 (1 MiB buffer: 1-byte LUT vs Slicing-by-16)
// ============================================================================
fn benchCrc32Idiomatic() u64 {
    const len = common.blackBoxUsize(DATA_LEN);
    const buf: [*]const u8 = &g_data_buf;
    var crc: u32 = 0xFFFF_FFFF;
    for (0..len) |i| {
        crc = (crc >> 8) ^ g_crc_tbl[0][(crc ^ buf[i]) & 0xFF];
    }
    return @as(u64, crc ^ 0xFFFF_FFFF);
}

fn benchCrc32Optimized() u64 {
    const len = common.blackBoxUsize(DATA_LEN);
    const buf: [*]const u8 = &g_data_buf;
    var crc: u32 = 0xFFFF_FFFF;
    var i: usize = 0;
    while (i + 16 <= len) : (i += 16) {
        const w0 = std.mem.readInt(u32, buf[i..][0..4], .little) ^ crc;
        const w1 = std.mem.readInt(u32, buf[i + 4 ..][0..4], .little);
        const w2 = std.mem.readInt(u32, buf[i + 8 ..][0..4], .little);
        const w3 = std.mem.readInt(u32, buf[i + 12 ..][0..4], .little);
        crc = g_crc_tbl[15][w0 & 0xFF] ^
            g_crc_tbl[14][(w0 >> 8) & 0xFF] ^
            g_crc_tbl[13][(w0 >> 16) & 0xFF] ^
            g_crc_tbl[12][w0 >> 24] ^
            g_crc_tbl[11][w1 & 0xFF] ^
            g_crc_tbl[10][(w1 >> 8) & 0xFF] ^
            g_crc_tbl[9][(w1 >> 16) & 0xFF] ^
            g_crc_tbl[8][w1 >> 24] ^
            g_crc_tbl[7][w2 & 0xFF] ^
            g_crc_tbl[6][(w2 >> 8) & 0xFF] ^
            g_crc_tbl[5][(w2 >> 16) & 0xFF] ^
            g_crc_tbl[4][w2 >> 24] ^
            g_crc_tbl[3][w3 & 0xFF] ^
            g_crc_tbl[2][(w3 >> 8) & 0xFF] ^
            g_crc_tbl[1][(w3 >> 16) & 0xFF] ^
            g_crc_tbl[0][w3 >> 24];
    }
    while (i < len) : (i += 1) {
        crc = (crc >> 8) ^ g_crc_tbl[0][(crc ^ buf[i]) & 0xFF];
    }
    return @as(u64, crc ^ 0xFFFF_FFFF);
}

// ============================================================================
// 2. xxHash64 (1 MiB buffer: byte-loading helper vs unrolled 2-stripe fast load)
// ============================================================================
const XXH_P1: u64 = 11400714785074694791;
const XXH_P2: u64 = 14029467366897019727;
const XXH_P3: u64 = 1609587929392839161;
const XXH_P4: u64 = 9650029242287828579;
const XXH_P5: u64 = 2870177450012600261;

inline fn rotl64(x: u64, comptime r: u6) u64 {
    return std.math.rotl(u64, x, r);
}

inline fn xxhRound(acc: u64, input: u64) u64 {
    return rotl64(acc +% input *% XXH_P2, 31) *% XXH_P1;
}

inline fn xxhMergeRound(acc: u64, val: u64) u64 {
    const v = xxhRound(0, val);
    return (acc ^ v) *% XXH_P1 +% XXH_P4;
}

inline fn loadLe64Bytes(p: [*]const u8) u64 {
    return @as(u64, p[0]) |
        (@as(u64, p[1]) << 8) |
        (@as(u64, p[2]) << 16) |
        (@as(u64, p[3]) << 24) |
        (@as(u64, p[4]) << 32) |
        (@as(u64, p[5]) << 40) |
        (@as(u64, p[6]) << 48) |
        (@as(u64, p[7]) << 56);
}

inline fn loadLe64Fast(p: [*]const u8) u64 {
    return std.mem.readInt(u64, p[0..8], .little);
}

fn benchXxhash64Idiomatic() u64 {
    const len = common.blackBoxUsize(DATA_LEN);
    const buf: [*]const u8 = &g_data_buf;
    const seed: u64 = 0;
    var p: usize = 0;
    var h: u64 = undefined;

    if (len >= 32) {
        var v1 = seed +% XXH_P1 +% XXH_P2;
        var v2 = seed +% XXH_P2;
        var v3 = seed;
        var v4 = seed -% XXH_P1;

        while (p + 32 <= len) : (p += 32) {
            v1 = xxhRound(v1, loadLe64Bytes(buf + p));
            v2 = xxhRound(v2, loadLe64Bytes(buf + p + 8));
            v3 = xxhRound(v3, loadLe64Bytes(buf + p + 16));
            v4 = xxhRound(v4, loadLe64Bytes(buf + p + 24));
        }
        h = rotl64(v1, 1) +% rotl64(v2, 7) +% rotl64(v3, 12) +% rotl64(v4, 18);
        h = xxhMergeRound(h, v1);
        h = xxhMergeRound(h, v2);
        h = xxhMergeRound(h, v3);
        h = xxhMergeRound(h, v4);
    } else {
        h = seed +% XXH_P5;
    }

    h +%= @as(u64, len);
    while (p + 8 <= len) : (p += 8) {
        const k1 = xxhRound(0, loadLe64Bytes(buf + p));
        h ^= k1;
        h = rotl64(h, 27) *% XXH_P1 +% XXH_P4;
    }
    while (p + 4 <= len) : (p += 4) {
        const k1 = @as(u64, buf[p]) |
            (@as(u64, buf[p + 1]) << 8) |
            (@as(u64, buf[p + 2]) << 16) |
            (@as(u64, buf[p + 3]) << 24);
        h ^= k1 *% XXH_P1;
        h = rotl64(h, 23) *% XXH_P2 +% XXH_P3;
    }
    while (p < len) : (p += 1) {
        h ^= @as(u64, buf[p]) *% XXH_P5;
        h = rotl64(h, 11) *% XXH_P1;
    }

    h ^= h >> 33;
    h *%= XXH_P2;
    h ^= h >> 29;
    h *%= XXH_P3;
    h ^= h >> 32;
    return h;
}

fn benchXxhash64Optimized() u64 {
    const len = common.blackBoxUsize(DATA_LEN);
    const buf: [*]const u8 = &g_data_buf;
    const seed: u64 = 0;
    var p: usize = 0;
    var h: u64 = undefined;

    if (len >= 32) {
        var v1 = seed +% XXH_P1 +% XXH_P2;
        var v2 = seed +% XXH_P2;
        var v3 = seed;
        var v4 = seed -% XXH_P1;

        while (p + 64 <= len) : (p += 64) {
            v1 = xxhRound(v1, loadLe64Fast(buf + p));
            v2 = xxhRound(v2, loadLe64Fast(buf + p + 8));
            v3 = xxhRound(v3, loadLe64Fast(buf + p + 16));
            v4 = xxhRound(v4, loadLe64Fast(buf + p + 24));
            v1 = xxhRound(v1, loadLe64Fast(buf + p + 32));
            v2 = xxhRound(v2, loadLe64Fast(buf + p + 40));
            v3 = xxhRound(v3, loadLe64Fast(buf + p + 48));
            v4 = xxhRound(v4, loadLe64Fast(buf + p + 56));
        }
        while (p + 32 <= len) : (p += 32) {
            v1 = xxhRound(v1, loadLe64Fast(buf + p));
            v2 = xxhRound(v2, loadLe64Fast(buf + p + 8));
            v3 = xxhRound(v3, loadLe64Fast(buf + p + 16));
            v4 = xxhRound(v4, loadLe64Fast(buf + p + 24));
        }
        h = rotl64(v1, 1) +% rotl64(v2, 7) +% rotl64(v3, 12) +% rotl64(v4, 18);
        h = xxhMergeRound(h, v1);
        h = xxhMergeRound(h, v2);
        h = xxhMergeRound(h, v3);
        h = xxhMergeRound(h, v4);
    } else {
        h = seed +% XXH_P5;
    }

    h +%= @as(u64, len);
    while (p + 8 <= len) : (p += 8) {
        const k1 = xxhRound(0, loadLe64Fast(buf + p));
        h ^= k1;
        h = rotl64(h, 27) *% XXH_P1 +% XXH_P4;
    }
    while (p + 4 <= len) : (p += 4) {
        const w = std.mem.readInt(u32, buf[p..][0..4], .little);
        h ^= @as(u64, w) *% XXH_P1;
        h = rotl64(h, 23) *% XXH_P2 +% XXH_P3;
    }
    while (p < len) : (p += 1) {
        h ^= @as(u64, buf[p]) *% XXH_P5;
        h = rotl64(h, 11) *% XXH_P1;
    }

    h ^= h >> 33;
    h *%= XXH_P2;
    h ^= h >> 29;
    h *%= XXH_P3;
    h ^= h >> 32;
    return h;
}

// ============================================================================
// 3. Unsigned LEB128 Varint Codec (262,144 deltas)
// ============================================================================
const VARINT_N: usize = 262_144;

var g_varint_vals: [VARINT_N]u64 = undefined;
var g_varint_enc: [VARINT_N * 4]u8 = @splat(0);

fn initVarintData() void {
    var state: u64 = 0x123456789ABCDEF0;
    for (0..VARINT_N) |i| {
        const r = common.splitmix64Next(&state);
        const bucket = r % 100;
        const payload = r >> 16;
        if (bucket < 70) {
            g_varint_vals[i] = payload & 127;
        } else if (bucket < 95) {
            g_varint_vals[i] = 128 + (payload % 16256);
        } else {
            g_varint_vals[i] = 16384 + (payload % 1032192);
        }
    }
}

fn benchVarintIdiomatic() u64 {
    const n = common.blackBoxUsize(VARINT_N);
    const enc: [*]u8 = &g_varint_enc;
    var pos: usize = 0;
    for (0..n) |i| {
        var v = g_varint_vals[i];
        while (v >= 128) {
            enc[pos] = @intCast((v & 127) | 128);
            pos += 1;
            v >>= 7;
        }
        enc[pos] = @intCast(v);
        pos += 1;
    }
    const encoded_len: u64 = @intCast(pos);
    var decoded_sum: u64 = 0;
    var p: usize = 0;
    for (0..n) |_| {
        var v: u64 = 0;
        var shift: u6 = 0;
        while (true) {
            const b = enc[p];
            p += 1;
            v |= @as(u64, b & 127) << shift;
            if ((b & 128) == 0) break;
            shift += 7;
        }
        decoded_sum +%= v;
    }
    return (encoded_len *% 1_000_003) ^ decoded_sum;
}

fn benchVarintOptimized() u64 {
    const n = common.blackBoxUsize(VARINT_N);
    const vals: [*]const u64 = &g_varint_vals;
    const enc: [*]u8 = &g_varint_enc;
    var pos: usize = 0;
    for (0..n) |i| {
        var v = vals[i];
        if (v < 16384) {
            const v32: u32 = @intCast(v);
            const hi = v32 >> 7;
            const cont: u32 = @intFromBool(hi != 0);
            const w: u32 = (v32 & 127) | (cont << 7) | (hi << 8);
            std.mem.writeInt(u32, enc[pos..][0..4], w, .little);
            pos += 1 + cont;
        } else if (v < 2_097_152) {
            const v32: u32 = @intCast(v);
            const w: u32 = (v32 & 127) | 128 | (((v32 >> 7) & 127) << 8) | 32768 | ((v32 >> 14) << 16);
            std.mem.writeInt(u32, enc[pos..][0..4], w, .little);
            pos += 3;
        } else {
            while (v >= 128) {
                enc[pos] = @intCast((v & 127) | 128);
                pos += 1;
                v >>= 7;
            }
            enc[pos] = @intCast(v);
            pos += 1;
        }
    }
    const encoded_len: u64 = @intCast(pos);
    var decoded_sum: u64 = 0;
    var p: usize = 0;
    for (0..n) |_| {
        const w = std.mem.readInt(u32, enc[p..][0..4], .little);
        const b0 = w & 255;
        const b1 = (w >> 8) & 255;
        if ((b0 & b1) < 128) {
            const two = b0 >> 7;
            const mask: u32 = 0 -% two;
            decoded_sum +%= @as(u64, (b0 & 127) | ((b1 & mask) << 7));
            p += 1 + two;
        } else {
            const b2 = (w >> 16) & 255;
            if (b2 < 128) {
                decoded_sum +%= @as(u64, (b0 & 127) | ((b1 & 127) << 7) | (b2 << 14));
                p += 3;
            } else {
                var v: u64 = @as(u64, b0 & 127) | (@as(u64, b1 & 127) << 7) | (@as(u64, b2 & 127) << 14);
                p += 3;
                var shift: u6 = 21;
                while (true) {
                    const b = enc[p];
                    p += 1;
                    v |= @as(u64, b & 127) << shift;
                    if (b < 128) break;
                    shift += 7;
                }
                decoded_sum +%= v;
            }
        }
    }
    return (encoded_len *% 1_000_003) ^ decoded_sum;
}

// ============================================================================
// 4. UTF-8 Validation & Codepoint Counting (512 KiB valid UTF-8)
// ============================================================================
const UTF8_LEN: usize = 524_288;
const UTF8_LINES: usize = 8_192;

var g_utf8_buf: [UTF8_LEN + 32]u8 = @splat(0);

fn initUtf8Data() void {
    const pfx = "2026-12-04 INFO worker=";
    const mid = " req=";
    const sfx = " status=200 msg=valid_ascii_\n";
    var pos: usize = 0;
    for (0..UTF8_LINES) |line| {
        if ((line % 5) != 4) {
            @memcpy(g_utf8_buf[pos..][0..pfx.len], pfx);
            pos += pfx.len;
            const w = line % 100;
            g_utf8_buf[pos] = @intCast('0' + (w / 10));
            pos += 1;
            g_utf8_buf[pos] = @intCast('0' + (w % 10));
            pos += 1;
            @memcpy(g_utf8_buf[pos..][0..mid.len], mid);
            pos += mid.len;
            const r = (line * 131 + 7) % 100_000;
            g_utf8_buf[pos] = @intCast('0' + (r / 10_000) % 10);
            pos += 1;
            g_utf8_buf[pos] = @intCast('0' + (r / 1_000) % 10);
            pos += 1;
            g_utf8_buf[pos] = @intCast('0' + (r / 100) % 10);
            pos += 1;
            g_utf8_buf[pos] = @intCast('0' + (r / 10) % 10);
            pos += 1;
            g_utf8_buf[pos] = @intCast('0' + (r % 10));
            pos += 1;
            @memcpy(g_utf8_buf[pos..][0..sfx.len], sfx);
            pos += sfx.len;
        } else {
            const mb = [9]u8{ 0xC3, 0xA9, 0xE2, 0x82, 0xAC, 0xF0, 0x9F, 0x98, 0x80 };
            for (0..7) |_| {
                @memcpy(g_utf8_buf[pos..][0..9], &mb);
                pos += 9;
            }
            g_utf8_buf[pos] = 0x0A;
            pos += 1;
        }
    }
}

fn benchUtf8Idiomatic() u64 {
    const n = common.blackBoxUsize(UTF8_LEN);
    const buf: [*]const u8 = &g_utf8_buf;
    var codepoints: u64 = 0;
    var multibyte: u64 = 0;
    var valid: u64 = 1;
    var i: usize = 0;
    while (i < n) {
        const b0 = buf[i];
        if (b0 < 0x80) {
            codepoints += 1;
            i += 1;
        } else if (b0 >= 0xC2 and b0 <= 0xDF) {
            if (i + 1 >= n or (buf[i + 1] & 0xC0) != 0x80) {
                valid = 0;
                break;
            }
            codepoints += 1;
            multibyte += 1;
            i += 2;
        } else if (b0 >= 0xE0 and b0 <= 0xEF) {
            if (i + 2 >= n) {
                valid = 0;
                break;
            }
            const b1 = buf[i + 1];
            const b2 = buf[i + 2];
            if ((b1 & 0xC0) != 0x80 or (b2 & 0xC0) != 0x80) {
                valid = 0;
                break;
            }
            if ((b0 == 0xE0 and b1 < 0xA0) or (b0 == 0xED and b1 >= 0xA0)) {
                valid = 0;
                break;
            }
            codepoints += 1;
            multibyte += 1;
            i += 3;
        } else if (b0 >= 0xF0 and b0 <= 0xF4) {
            if (i + 3 >= n) {
                valid = 0;
                break;
            }
            const b1 = buf[i + 1];
            const b2 = buf[i + 2];
            const b3 = buf[i + 3];
            if ((b1 & 0xC0) != 0x80 or (b2 & 0xC0) != 0x80 or (b3 & 0xC0) != 0x80) {
                valid = 0;
                break;
            }
            if ((b0 == 0xF0 and b1 < 0x90) or (b0 == 0xF4 and b1 >= 0x90)) {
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
    return codepoints *% 1_000_003 +% multibyte *% 131 +% valid;
}

inline fn movemask32(v: @Vector(32, u8)) u32 {
    const signed: @Vector(32, i8) = @bitCast(v);
    return @bitCast(signed < @as(@Vector(32, i8), @splat(0)));
}

fn benchUtf8Optimized() u64 {
    const Vec32 = @Vector(32, u8);
    const n = common.blackBoxUsize(UTF8_LEN);
    const buf: [*]const u8 = &g_utf8_buf;
    var codepoints: u64 = 0;
    var multibyte: u64 = 0;
    var i: usize = 0;

    const fe: Vec32 = @splat(0xFE);
    const c0: Vec32 = @splat(0xC0);
    const e0: Vec32 = @splat(0xE0);
    const ed: Vec32 = @splat(0xED);
    const f0: Vec32 = @splat(0xF0);
    const f4: Vec32 = @splat(0xF4);

    while (i + 32 <= n) {
        const bytes: Vec32 = buf[i..][0..32].*;
        const high = movemask32(bytes);
        if (high == 0) {
            i += 32;
            codepoints += 32;
            continue;
        }
        const twice = bytes +% bytes;
        const four_times = twice +% twice;
        const bit5 = movemask32(four_times);
        const bit4 = movemask32(four_times +% four_times);
        const lead = high & movemask32(twice);
        const three_or_more = lead & bit5;
        const four = three_or_more & bit4;
        const cont = high ^ lead;
        const expected = (lead << 1) | (three_or_more << 2) | (four << 3);
        if (expected != cont) break;

        const ill1: u32 = @bitCast((bytes & fe) == c0);
        const ill2: u32 = @bitCast(bytes > f4);
        if ((ill1 | ill2) != 0) break;

        const e0_next = @as(u32, @bitCast(bytes == e0)) << 1;
        const ed_next = @as(u32, @bitCast(bytes == ed)) << 1;
        const f0_next = @as(u32, @bitCast(bytes == f0)) << 1;
        const f4_next = @as(u32, @bitCast(bytes == f4)) << 1;
        const top = bit5 | bit4;
        if ((e0_next & bit5) != e0_next or (ed_next & bit5) != 0 or
            (f0_next & top) != f0_next or (f4_next & top) != 0) break;

        const tail: u5 = if ((lead & 0x8000_0000) != 0)
            1
        else if ((three_or_more & 0x4000_0000) != 0)
            2
        else if ((four & 0x2000_0000) != 0)
            3
        else
            0;
        const used: u32 = @as(u32, 0xFFFF_FFFF) >> tail;
        const count: u32 = 32 - @as(u32, tail);
        codepoints += @as(u64, count - @popCount(cont & used));
        multibyte += @as(u64, @popCount(lead & used));
        i += count;
    }

    var valid: u64 = 1;
    while (i < n) {
        const b0 = buf[i];
        if (b0 < 0x80) {
            codepoints += 1;
            i += 1;
        } else if (b0 >= 0xC2 and b0 <= 0xDF) {
            if (i + 1 >= n or (buf[i + 1] & 0xC0) != 0x80) {
                valid = 0;
                break;
            }
            codepoints += 1;
            multibyte += 1;
            i += 2;
        } else if (b0 >= 0xE0 and b0 <= 0xEF) {
            if (i + 2 >= n) {
                valid = 0;
                break;
            }
            const b1 = buf[i + 1];
            const b2 = buf[i + 2];
            if ((b1 & 0xC0) != 0x80 or (b2 & 0xC0) != 0x80) {
                valid = 0;
                break;
            }
            if ((b0 == 0xE0 and b1 < 0xA0) or (b0 == 0xED and b1 >= 0xA0)) {
                valid = 0;
                break;
            }
            codepoints += 1;
            multibyte += 1;
            i += 3;
        } else if (b0 >= 0xF0 and b0 <= 0xF4) {
            if (i + 3 >= n) {
                valid = 0;
                break;
            }
            const b1 = buf[i + 1];
            const b2 = buf[i + 2];
            const b3 = buf[i + 3];
            if ((b1 & 0xC0) != 0x80 or (b2 & 0xC0) != 0x80 or (b3 & 0xC0) != 0x80) {
                valid = 0;
                break;
            }
            if ((b0 == 0xF0 and b1 < 0x90) or (b0 == 0xF4 and b1 >= 0x90)) {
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
    return codepoints *% 1_000_003 +% multibyte *% 131 +% valid;
}

pub fn main() void {
    initDataAndCrcTables();
    initVarintData();
    initUtf8Data();

    common.run("crc32", "idiomatic", benchCrc32Idiomatic, 15_000_000, 15);
    common.run("crc32", "optimized", benchCrc32Optimized, 15_000_000, 15);
    common.run("xxhash64", "idiomatic", benchXxhash64Idiomatic, 15_000_000, 15);
    common.run("xxhash64", "optimized", benchXxhash64Optimized, 15_000_000, 15);
    common.run("varint_codec", "idiomatic", benchVarintIdiomatic, 15_000_000, 15);
    common.run("varint_codec", "optimized", benchVarintOptimized, 15_000_000, 15);
    common.run("utf8_count", "idiomatic", benchUtf8Idiomatic, 15_000_000, 15);
    common.run("utf8_count", "optimized", benchUtf8Optimized, 15_000_000, 15);
}

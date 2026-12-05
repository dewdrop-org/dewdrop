const std = @import("std");
const common = @import("bench_common.zig");

const U8x32 = @Vector(32, u8);

fn appendU32Dec(list: *std.ArrayList(u8), v_in: u32) void {
    var tmp: [16]u8 = undefined;
    var n: usize = 0;
    var v = v_in;
    if (v == 0) {
        list.append(common.allocator, '0') catch unreachable;
        return;
    }
    while (v > 0) : (v /= 10) {
        tmp[n] = @as(u8, @intCast('0' + (v % 10)));
        n += 1;
    }
    while (n > 0) {
        n -= 1;
        list.append(common.allocator, tmp[n]) catch unreachable;
    }
}

fn appendU32Pad(list: *std.ArrayList(u8), v: u32, width: u32) void {
    if (width >= 4 and v < 1000) list.append(common.allocator, '0') catch unreachable;
    if (width >= 3 and v < 100) list.append(common.allocator, '0') catch unreachable;
    if (width >= 2 and v < 10) list.append(common.allocator, '0') catch unreachable;
    appendU32Dec(list, v);
}

// ============================================================================
// 1. JSON Parsing (Idiomatic Scanner vs AVX2 SIMD Structural Indexer)
// ============================================================================
var g_json_buf: []u8 = &.{};
var g_json_len: usize = 0;

fn buildJsonDataset() void {
    var out: std.ArrayList(u8) = .empty;
    out.ensureTotalCapacity(common.allocator, 256 * 1024) catch unreachable;
    out.append(common.allocator, '[') catch unreachable;
    for (0..1000) |idx| {
        const i: u32 = @intCast(idx);
        if (i > 0) out.append(common.allocator, ',') catch unreachable;
        out.appendSlice(common.allocator, "{\"id\":") catch unreachable;
        appendU32Dec(&out, i * 17 + 3);
        out.appendSlice(common.allocator, ",\"name\":\"user_") catch unreachable;
        appendU32Dec(&out, i);
        out.appendSlice(common.allocator, "_\\\"ok\\\"\",\"active\":") catch unreachable;
        if ((i & 1) == 0) {
            out.appendSlice(common.allocator, "true") catch unreachable;
        } else {
            out.appendSlice(common.allocator, "false") catch unreachable;
        }
        out.appendSlice(common.allocator, ",\"score\":") catch unreachable;
        appendU32Dec(&out, i % 100);
        out.append(common.allocator, '.') catch unreachable;
        appendU32Dec(&out, i % 10);
        out.appendSlice(common.allocator, ",\"tags\":[") catch unreachable;
        appendU32Dec(&out, i);
        out.append(common.allocator, ',') catch unreachable;
        appendU32Dec(&out, i + 1);
        out.append(common.allocator, ',') catch unreachable;
        appendU32Dec(&out, i + 2);
        out.appendSlice(common.allocator, "],\"meta\":{\"k\":") catch unreachable;
        appendU32Dec(&out, i % 7);
        out.appendSlice(common.allocator, ",\"nil\":null}}") catch unreachable;
    }
    out.append(common.allocator, ']') catch unreachable;
    g_json_len = out.items.len;
    out.appendNTimes(common.allocator, 0, 64) catch unreachable;
    g_json_buf = out.items;
}

inline fn jsonTokHash(chk: u64, kind: u32, start: u32, end: u32) u64 {
    return chk *% 1315423911 +% @as(u64, kind) *% 1000003 +% @as(u64, start) *% 31 +% @as(u64, end);
}

fn benchJsonIdiomatic() u64 {
    const buf = g_json_buf;
    const n = common.blackBoxUsize(g_json_len);
    var chk: u64 = 0;
    var i: usize = 0;
    while (i < n) {
        const c = buf[i];
        if (c == ' ' or c == '\t' or c == '\n' or c == '\r' or c == ':' or c == ',') {
            i += 1;
            continue;
        }
        const start: u32 = @intCast(i);
        var kind: u32 = 0;
        switch (c) {
            '{' => {
                kind = 1;
                i += 1;
            },
            '}' => {
                kind = 2;
                i += 1;
            },
            '[' => {
                kind = 3;
                i += 1;
            },
            ']' => {
                kind = 4;
                i += 1;
            },
            '"' => {
                kind = 5;
                i += 1;
                while (i < n) {
                    const sc = buf[i];
                    if (sc == '\\') {
                        i += 2;
                        continue;
                    }
                    i += 1;
                    if (sc == '"') break;
                }
            },
            '-', '0'...'9' => {
                kind = 6;
                i += 1;
                while (i < n) {
                    const nc = buf[i];
                    if ((nc >= '0' and nc <= '9') or nc == '.' or nc == 'e' or nc == 'E' or nc == '+' or nc == '-') {
                        i += 1;
                    } else break;
                }
            },
            't' => {
                kind = 7;
                i += 4;
            },
            'f' => {
                kind = 8;
                i += 5;
            },
            'n' => {
                kind = 9;
                i += 4;
            },
            else => {
                i += 1;
                continue;
            },
        }
        chk = jsonTokHash(chk, kind, start, @intCast(i));
    }
    return chk;
}

inline fn movemask32(mask: @Vector(32, bool)) u32 {
    return @bitCast(mask);
}

fn benchJsonOptimized() u64 {
    const buf = g_json_buf;
    const n = common.blackBoxUsize(g_json_len);
    var chk: u64 = 0;

    const v_quote: U8x32 = @splat('"');
    const v_bs: U8x32 = @splat('\\');
    const v_lbr: U8x32 = @splat('{');
    const v_rbr: U8x32 = @splat('}');
    const v_lsq: U8x32 = @splat('[');
    const v_rsq: U8x32 = @splat(']');
    const v_col: U8x32 = @splat(':');
    const v_com: U8x32 = @splat(',');
    const v_sp: U8x32 = @splat(' ');

    var prev_escaped: u32 = 0;
    var prev_in_str: u32 = 0;
    var prev_scalar_bit: u32 = 0;
    var pending_str: u32 = 0;
    var pending_num: u32 = 0;
    var tok_start: u32 = 0;

    var base: usize = 0;
    while (base < n) : (base += 32) {
        const chunk: U8x32 = buf[base..][0..32].*;
        const valid_mask: u32 = if (base + 32 <= n)
            0xFFFF_FFFF
        else
            (@as(u32, 1) << @as(u5, @intCast(n - base))) - 1;

        const quotes = movemask32(chunk == v_quote) & valid_mask;
        const bs = movemask32(chunk == v_bs) & valid_mask;

        var escaped: u32 = 0;
        if ((bs | prev_escaped) != 0) {
            var starts = bs & ~(bs << 1);
            if (prev_escaped != 0) starts &= ~@as(u32, 1);
            const odd_mask: u32 = 0x5555_5555;
            const even_starts = starts & odd_mask;
            const odd_starts = starts & ~odd_mask;
            const even_end = (even_starts +% bs) & ~bs;
            const odd_end = (odd_starts +% bs) & ~bs;
            const odd_run_ends = (even_end & ~odd_mask) | (odd_end & odd_mask);
            escaped = odd_run_ends | prev_escaped;
            prev_escaped = if ((bs & 0x8000_0000) != 0 and (escaped & 0x8000_0000) == 0) 1 else 0;
        }
        const unescaped_quotes = quotes & ~escaped;

        var str_mask = unescaped_quotes;
        str_mask ^= str_mask << 1;
        str_mask ^= str_mask << 2;
        str_mask ^= str_mask << 4;
        str_mask ^= str_mask << 8;
        str_mask ^= str_mask << 16;
        str_mask ^= prev_in_str;
        prev_in_str = @bitCast(@as(i32, @bitCast(str_mask)) >> 31);

        const outside = ~str_mask;
        const open_quotes = unescaped_quotes & str_mask;
        const close_quotes = unescaped_quotes & outside;

        const s_vec = @as(@Vector(32, u1), @bitCast(chunk == v_lbr)) |
            @as(@Vector(32, u1), @bitCast(chunk == v_rbr)) |
            @as(@Vector(32, u1), @bitCast(chunk == v_lsq)) |
            @as(@Vector(32, u1), @bitCast(chunk == v_rsq));
        const d_vec = @as(@Vector(32, u1), @bitCast(chunk == v_col)) |
            @as(@Vector(32, u1), @bitCast(chunk == v_com)) |
            @as(@Vector(32, u1), @bitCast(chunk <= v_sp));
        const structs = @as(u32, @bitCast(s_vec)) & outside & valid_mask;
        const delims = @as(u32, @bitCast(d_vec)) & outside & valid_mask;

        const scalar_bytes = outside & ~(structs | delims | unescaped_quotes) & valid_mask;
        const non_scalar = ~scalar_bytes;
        const scalar_starts = scalar_bytes & ~((scalar_bytes << 1) | prev_scalar_bit);
        prev_scalar_bit = (scalar_bytes >> 31) & 1;

        if (pending_str != 0) {
            if (close_quotes != 0) {
                chk = jsonTokHash(chk, 5, tok_start, @as(u32, @intCast(base)) + @ctz(close_quotes) + 1);
                pending_str = 0;
            }
        } else if (pending_num != 0) {
            if (non_scalar != 0) {
                chk = jsonTokHash(chk, 6, tok_start, @as(u32, @intCast(base)) + @ctz(non_scalar));
                pending_num = 0;
            }
        }

        var tokens = (open_quotes | structs | scalar_starts) & valid_mask;
        while (tokens != 0) {
            const bit: u5 = @intCast(@ctz(tokens));
            const bm = @as(u32, 1) << bit;
            tokens &= tokens - 1;
            const pos: u32 = @intCast(base + bit);
            const ch = buf[pos];
            switch (ch) {
                '"' => {
                    const cq = close_quotes & (0 -% bm);
                    if (cq != 0) {
                        chk = jsonTokHash(chk, 5, pos, @as(u32, @intCast(base)) + @ctz(cq) + 1);
                    } else {
                        tok_start = pos;
                        pending_str = 1;
                    }
                },
                '-', '0'...'9' => {
                    const ns = non_scalar & (0 -% bm);
                    if (ns != 0) {
                        chk = jsonTokHash(chk, 6, pos, @as(u32, @intCast(base)) + @ctz(ns));
                    } else {
                        tok_start = pos;
                        pending_num = 1;
                    }
                },
                '{' => chk = jsonTokHash(chk, 1, pos, pos + 1),
                '}' => chk = jsonTokHash(chk, 2, pos, pos + 1),
                '[' => chk = jsonTokHash(chk, 3, pos, pos + 1),
                ']' => chk = jsonTokHash(chk, 4, pos, pos + 1),
                't' => chk = jsonTokHash(chk, 7, pos, pos + 4),
                'f' => chk = jsonTokHash(chk, 8, pos, pos + 5),
                'n' => chk = jsonTokHash(chk, 9, pos, pos + 4),
                else => {},
            }
        }
    }
    if (pending_num != 0) {
        chk = jsonTokHash(chk, 6, tok_start, @intCast(n));
    }
    return chk;
}

// ============================================================================
// 2. CSV Parsing & Aggregation (20,000 rows x 6 columns)
// ============================================================================
var g_csv_buf: []u8 = &.{};
var g_csv_len: usize = 0;

fn buildCsvDataset() void {
    var out: std.ArrayList(u8) = .empty;
    out.ensureTotalCapacity(common.allocator, 1536 * 1024) catch unreachable;
    for (0..20000) |idx| {
        const i: u32 = @intCast(idx);
        appendU32Dec(&out, i + 1);
        out.append(common.allocator, ',') catch unreachable;
        appendU32Dec(&out, 1000 + (i % 900));
        out.appendSlice(common.allocator, ",\"item_") catch unreachable;
        appendU32Dec(&out, i);
        out.appendSlice(common.allocator, ", tag_") catch unreachable;
        appendU32Dec(&out, i % 13);
        out.appendSlice(common.allocator, "\",") catch unreachable;
        appendU32Dec(&out, i * 7 + 1);
        out.append(common.allocator, ',') catch unreachable;
        appendU32Dec(&out, i * 13 + 2);
        out.append(common.allocator, ',') catch unreachable;
        appendU32Dec(&out, i * 29 + 3);
        out.append(common.allocator, '\n') catch unreachable;
    }
    g_csv_len = out.items.len;
    out.appendNTimes(common.allocator, 0, 64) catch unreachable;
    g_csv_buf = out.items;
}

fn benchCsvIdiomatic() u64 {
    const buf = g_csv_buf;
    const n = common.blackBoxUsize(g_csv_len);
    var sum: u64 = 0;
    var i: usize = 0;
    while (i < n) {
        if (buf[i] == '"') {
            i += 1;
            const start = i;
            while (i < n and buf[i] != '"') : (i += 1) {}
            sum +%= @as(u64, i - start);
            if (i < n) i += 1;
            if (i < n and (buf[i] == ',' or buf[i] == '\n')) i += 1;
        } else {
            var val: u64 = 0;
            while (i < n and buf[i] != ',' and buf[i] != '\n') : (i += 1) {
                val = val *% 10 +% @as(u64, buf[i] - '0');
            }
            sum +%= val;
            if (i < n) i += 1;
        }
    }
    return sum;
}

inline fn csvEightDigits(word: u64) u64 {
    const digits = word & 0x0f0f_0f0f_0f0f_0f0f;
    const pairs = ((digits *% 2561) >> 8) & 0x00ff_00ff_00ff_00ff;
    const quads = ((pairs *% 6553601) >> 16) & 0x0000_ffff_0000_ffff;
    return (quads *% 42949672960001) >> 32;
}

fn benchCsvOptimized() u64 {
    const buf = g_csv_buf;
    const n = common.blackBoxUsize(g_csv_len);
    var sum: u64 = 0;
    const v_quote: U8x32 = @splat('"');
    const v_comma: U8x32 = @splat(',');
    const v_nl: U8x32 = @splat('\n');

    var i: usize = 0;
    while (i < n) {
        const c0: U8x32 = buf[i..][0..32].*;
        const qm0 = movemask32(c0 == v_quote);
        const cm0 = movemask32(c0 == v_comma);
        const nm0 = movemask32(c0 == v_nl);
        if (qm0 != 0 and cm0 != 0) {
            const p0: u32 = @ctz(cm0);
            const cm1 = cm0 & (cm0 - 1);
            const q0: u32 = @ctz(qm0);
            const qm1 = qm0 & (qm0 - 1);
            if (p0 > 0 and p0 <= 8 and cm1 != 0 and qm1 != 0) {
                const p1: u32 = @ctz(cm1);
                if (q0 == p1 + 1 and (nm0 == 0 or @ctz(nm0) > q0)) {
                    const d1 = p1 - p0 - 1;
                    const q1: u32 = @ctz(qm1);
                    if (d1 > 0 and d1 <= 8) {
                        const w0 = std.mem.readInt(u64, buf[i..][0..8], .little);
                        const w1 = std.mem.readInt(u64, buf[i + p0 + 1 ..][0..8], .little);
                        const v0 = csvEightDigits(w0 << @as(u6, @intCast((8 - p0) << 3)));
                        const v1 = csvEightDigits(w1 << @as(u6, @intCast((8 - d1) << 3)));
                        const slen: u64 = @intCast(q1 - q0 - 1);
                        const rest = i + q1 + 2;
                        const c1: U8x32 = buf[rest..][0..32].*;
                        const sep = movemask32(c1 == v_comma) | movemask32(c1 == v_nl);
                        const sep1 = sep & (sep -% 1);
                        const sep2 = sep1 & (sep1 -% 1);
                        if (sep != 0 and sep1 != 0 and sep2 != 0) {
                            const r0: u32 = @ctz(sep);
                            const r1: u32 = @ctz(sep1);
                            const r2: u32 = @ctz(sep2);
                            const d4 = r1 - r0 - 1;
                            const d5 = r2 - r1 - 1;
                            if (r0 > 0 and r0 <= 8 and d4 > 0 and d4 <= 8 and d5 > 0 and d5 <= 8) {
                                const w3 = std.mem.readInt(u64, buf[rest..][0..8], .little);
                                const w4 = std.mem.readInt(u64, buf[rest + r0 + 1 ..][0..8], .little);
                                const w5 = std.mem.readInt(u64, buf[rest + r1 + 1 ..][0..8], .little);
                                const v3 = csvEightDigits(w3 << @as(u6, @intCast((8 - r0) << 3)));
                                const v4 = csvEightDigits(w4 << @as(u6, @intCast((8 - d4) << 3)));
                                const v5 = csvEightDigits(w5 << @as(u6, @intCast((8 - d5) << 3)));
                                sum +%= v0 +% v1 +% slen +% v3 +% v4 +% v5;
                                i = rest + r2 + 1;
                                continue;
                            }
                        }
                    }
                }
            }
        }
        if (buf[i] == '"') {
            i += 1;
            const start = i;
            while (i < n and buf[i] != '"') : (i += 1) {}
            sum +%= @as(u64, i - start);
            if (i < n) i += 1;
        } else {
            var val: u64 = 0;
            while (i < n) : (i += 1) {
                const d = buf[i] -% '0';
                if (d > 9) break;
                val = val *% 10 +% d;
            }
            sum +%= val;
        }
        if (i < n) i += 1;
    }
    return sum;
}

// ============================================================================
// 3. Base64 Encode + Decode Roundtrip (128 KiB)
// ============================================================================
const B64_LEN: usize = 131072;
const B64_ENC: *const [64]u8 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

var g_b64_src: [B64_LEN + 32]u8 = @splat(0);
var g_b64_enc: [(B64_LEN / 3 + 2) * 4 + 32]u8 = @splat(0);
var g_b64_dec: [B64_LEN + 32]u8 = @splat(0);
var g_b64_dec_tbl: [256]u8 = @splat(0);
var g_b64_enc12: [4096]u32 = @splat(0);
var g_b64_dec4: [1024]u32 = @splat(0);

fn b64Init() void {
    for (0..B64_LEN) |idx| {
        g_b64_src[idx] = @truncate(((idx *% 131 +% 17) ^ (idx >> 4)) & 255);
    }
    for (0..64) |idx| {
        g_b64_dec_tbl[B64_ENC[idx]] = @intCast(idx);
    }
    for (0..4096) |idx| {
        g_b64_enc12[idx] = @as(u32, B64_ENC[idx >> 6]) | (@as(u32, B64_ENC[idx & 63]) << 8);
    }
    for (0..256) |idx| {
        const v: u32 = g_b64_dec_tbl[idx];
        g_b64_dec4[idx] = v << 2;
        g_b64_dec4[256 + idx] = (v >> 4) | ((v & 15) << 12);
        g_b64_dec4[512 + idx] = ((v >> 2) << 8) | ((v & 3) << 22);
        g_b64_dec4[768 + idx] = v << 16;
    }
}

inline fn fnvBytes(b: []const u8) u64 {
    var h: u64 = 14695981039346656037;
    for (b) |x| {
        h = (h ^ @as(u64, x)) *% 1099511628211;
    }
    return h;
}

fn benchBase64Idiomatic() u64 {
    const n = common.blackBoxUsize(B64_LEN);
    var i: usize = 0;
    var j: usize = 0;
    while (i + 3 <= n) : (i += 3) {
        const v = (@as(u32, g_b64_src[i]) << 16) | (@as(u32, g_b64_src[i + 1]) << 8) | g_b64_src[i + 2];
        g_b64_enc[j] = B64_ENC[(v >> 18) & 63];
        g_b64_enc[j + 1] = B64_ENC[(v >> 12) & 63];
        g_b64_enc[j + 2] = B64_ENC[(v >> 6) & 63];
        g_b64_enc[j + 3] = B64_ENC[v & 63];
        j += 4;
    }
    if (i < n) {
        const b0: u32 = g_b64_src[i];
        const b1: u32 = if (i + 1 < n) g_b64_src[i + 1] else 0;
        g_b64_enc[j] = B64_ENC[b0 >> 2];
        g_b64_enc[j + 1] = B64_ENC[((b0 & 3) << 4) | (b1 >> 4)];
        g_b64_enc[j + 2] = if (i + 1 < n) B64_ENC[(b1 & 15) << 2] else '=';
        g_b64_enc[j + 3] = '=';
        j += 4;
    }
    const enc_len = j;
    var d: usize = 0;
    var k: usize = 0;
    while (k < enc_len) : (k += 4) {
        const a: u32 = g_b64_dec_tbl[g_b64_enc[k]];
        const b: u32 = g_b64_dec_tbl[g_b64_enc[k + 1]];
        const c: u32 = if (g_b64_enc[k + 2] == '=') 0 else g_b64_dec_tbl[g_b64_enc[k + 2]];
        const e: u32 = if (g_b64_enc[k + 3] == '=') 0 else g_b64_dec_tbl[g_b64_enc[k + 3]];
        g_b64_dec[d] = @truncate((a << 2) | (b >> 4));
        d += 1;
        if (g_b64_enc[k + 2] != '=') {
            g_b64_dec[d] = @truncate(((b & 15) << 4) | (c >> 2));
            d += 1;
        }
        if (g_b64_enc[k + 3] != '=') {
            g_b64_dec[d] = @truncate(((c & 3) << 6) | e);
            d += 1;
        }
    }
    return fnvBytes(g_b64_dec[0..d]) ^ @as(u64, enc_len);
}

fn benchBase64Optimized() u64 {
    const n = common.blackBoxUsize(B64_LEN);
    const full_blocks = n / 24;
    var i: usize = 0;
    var j: usize = 0;
    for (0..full_blocks) |_| {
        const w0 = std.mem.readInt(u64, g_b64_src[i..][0..8], .little);
        const w1 = std.mem.readInt(u64, g_b64_src[i + 8 ..][0..8], .little);
        const w2 = std.mem.readInt(u64, g_b64_src[i + 16 ..][0..8], .little);

        const a0: u32 = @truncate(w0);
        const t0 = ((a0 & 255) << 16) | (a0 & 65280) | ((a0 >> 16) & 255);
        const e0 = g_b64_enc12[(t0 >> 12) & 4095] | (g_b64_enc12[t0 & 4095] << 16);
        const a1: u32 = @truncate(w0 >> 24);
        const t1 = ((a1 & 255) << 16) | (a1 & 65280) | ((a1 >> 16) & 255);
        const e1 = g_b64_enc12[(t1 >> 12) & 4095] | (g_b64_enc12[t1 & 4095] << 16);
        std.mem.writeInt(u64, g_b64_enc[j..][0..8], @as(u64, e0) | (@as(u64, e1) << 32), .little);

        const a2: u32 = @truncate((w0 >> 48) | (w1 << 16));
        const t2 = ((a2 & 255) << 16) | (a2 & 65280) | ((a2 >> 16) & 255);
        const e2 = g_b64_enc12[(t2 >> 12) & 4095] | (g_b64_enc12[t2 & 4095] << 16);
        const a3: u32 = @truncate(w1 >> 8);
        const t3 = ((a3 & 255) << 16) | (a3 & 65280) | ((a3 >> 16) & 255);
        const e3 = g_b64_enc12[(t3 >> 12) & 4095] | (g_b64_enc12[t3 & 4095] << 16);
        std.mem.writeInt(u64, g_b64_enc[j + 8 ..][0..8], @as(u64, e2) | (@as(u64, e3) << 32), .little);

        const a4: u32 = @truncate(w1 >> 32);
        const t4 = ((a4 & 255) << 16) | (a4 & 65280) | ((a4 >> 16) & 255);
        const e4 = g_b64_enc12[(t4 >> 12) & 4095] | (g_b64_enc12[t4 & 4095] << 16);
        const a5: u32 = @truncate((w1 >> 56) | (w2 << 8));
        const t5 = ((a5 & 255) << 16) | (a5 & 65280) | ((a5 >> 16) & 255);
        const e5 = g_b64_enc12[(t5 >> 12) & 4095] | (g_b64_enc12[t5 & 4095] << 16);
        std.mem.writeInt(u64, g_b64_enc[j + 16 ..][0..8], @as(u64, e4) | (@as(u64, e5) << 32), .little);

        const a6: u32 = @truncate(w2 >> 16);
        const t6 = ((a6 & 255) << 16) | (a6 & 65280) | ((a6 >> 16) & 255);
        const e6 = g_b64_enc12[(t6 >> 12) & 4095] | (g_b64_enc12[t6 & 4095] << 16);
        const a7: u32 = @truncate(w2 >> 40);
        const t7 = ((a7 & 255) << 16) | (a7 & 65280) | ((a7 >> 16) & 255);
        const e7 = g_b64_enc12[(t7 >> 12) & 4095] | (g_b64_enc12[t7 & 4095] << 16);
        std.mem.writeInt(u64, g_b64_enc[j + 24 ..][0..8], @as(u64, e6) | (@as(u64, e7) << 32), .little);

        i += 24;
        j += 32;
    }
    while (i + 3 <= n) {
        const r = std.mem.readInt(u32, g_b64_src[i..][0..4], .little);
        const v = ((r & 255) << 16) | (r & 65280) | ((r >> 16) & 255);
        const e = g_b64_enc12[(v >> 12) & 4095] | (g_b64_enc12[v & 4095] << 16);
        std.mem.writeInt(u32, g_b64_enc[j..][0..4], e, .little);
        i += 3;
        j += 4;
    }
    if (i < n) {
        const b0: u32 = g_b64_src[i];
        const b1: u32 = if (i + 1 < n) g_b64_src[i + 1] else 0;
        const lo0 = g_b64_enc12[((b0 << 4) | (b1 >> 4)) & 4095];
        const c2: u32 = if (i + 1 < n) (g_b64_enc12[(b1 & 15) << 2] >> 8) else '=';
        std.mem.writeInt(u32, g_b64_enc[j..][0..4], lo0 | (c2 << 16) | (@as(u32, '=') << 24), .little);
        j += 4;
    }

    const enc_len = j;
    const body = if (enc_len >= 4) enc_len - 4 else 0;
    const dec_blocks = body >> 5;
    var d: usize = 0;
    var k: usize = 0;
    for (0..dec_blocks) |_| {
        const ew0 = std.mem.readInt(u64, g_b64_enc[k..][0..8], .little);
        const ew1 = std.mem.readInt(u64, g_b64_enc[k + 8 ..][0..8], .little);
        const ew2 = std.mem.readInt(u64, g_b64_enc[k + 16 ..][0..8], .little);
        const ew3 = std.mem.readInt(u64, g_b64_enc[k + 24 ..][0..8], .little);
        const q0: u32 = @truncate(ew0);
        const q1: u32 = @truncate(ew0 >> 32);
        const q2: u32 = @truncate(ew1);
        const q3: u32 = @truncate(ew1 >> 32);
        const q4: u32 = @truncate(ew2);
        const q5: u32 = @truncate(ew2 >> 32);
        const q6: u32 = @truncate(ew3);
        const q7: u32 = @truncate(ew3 >> 32);

        const o0 = g_b64_dec4[q0 & 255] | g_b64_dec4[256 + ((q0 >> 8) & 255)] | g_b64_dec4[512 + ((q0 >> 16) & 255)] | g_b64_dec4[768 + (q0 >> 24)];
        const o1 = g_b64_dec4[q1 & 255] | g_b64_dec4[256 + ((q1 >> 8) & 255)] | g_b64_dec4[512 + ((q1 >> 16) & 255)] | g_b64_dec4[768 + (q1 >> 24)];
        const o2 = g_b64_dec4[q2 & 255] | g_b64_dec4[256 + ((q2 >> 8) & 255)] | g_b64_dec4[512 + ((q2 >> 16) & 255)] | g_b64_dec4[768 + (q2 >> 24)];
        std.mem.writeInt(u64, g_b64_dec[d..][0..8], @as(u64, o0 | (o1 << 24)) | (@as(u64, (o1 >> 8) | (o2 << 16)) << 32), .little);

        const o3 = g_b64_dec4[q3 & 255] | g_b64_dec4[256 + ((q3 >> 8) & 255)] | g_b64_dec4[512 + ((q3 >> 16) & 255)] | g_b64_dec4[768 + (q3 >> 24)];
        const o4 = g_b64_dec4[q4 & 255] | g_b64_dec4[256 + ((q4 >> 8) & 255)] | g_b64_dec4[512 + ((q4 >> 16) & 255)] | g_b64_dec4[768 + (q4 >> 24)];
        const o5 = g_b64_dec4[q5 & 255] | g_b64_dec4[256 + ((q5 >> 8) & 255)] | g_b64_dec4[512 + ((q5 >> 16) & 255)] | g_b64_dec4[768 + (q5 >> 24)];
        std.mem.writeInt(u64, g_b64_dec[d + 8 ..][0..8], @as(u64, (o2 >> 16) | (o3 << 8)) | (@as(u64, o4 | (o5 << 24)) << 32), .little);

        const o6 = g_b64_dec4[q6 & 255] | g_b64_dec4[256 + ((q6 >> 8) & 255)] | g_b64_dec4[512 + ((q6 >> 16) & 255)] | g_b64_dec4[768 + (q6 >> 24)];
        const o7 = g_b64_dec4[q7 & 255] | g_b64_dec4[256 + ((q7 >> 8) & 255)] | g_b64_dec4[512 + ((q7 >> 16) & 255)] | g_b64_dec4[768 + (q7 >> 24)];
        std.mem.writeInt(u64, g_b64_dec[d + 16 ..][0..8], @as(u64, (o5 >> 8) | (o6 << 16)) | (@as(u64, (o6 >> 16) | (o7 << 8)) << 32), .little);

        k += 32;
        d += 24;
    }
    while (k < enc_len) : (k += 4) {
        const q = std.mem.readInt(u32, g_b64_enc[k..][0..4], .little);
        const c2 = (q >> 16) & 255;
        const c3 = q >> 24;
        const out3 = g_b64_dec4[q & 255] | g_b64_dec4[256 + ((q >> 8) & 255)] | g_b64_dec4[512 + c2] | g_b64_dec4[768 + c3];
        std.mem.writeInt(u32, g_b64_dec[d..][0..4], out3, .little);
        d += 1;
        if (c2 != '=') d += 1;
        if (c3 != '=') d += 1;
    }
    return fnvBytes(g_b64_dec[0..d]) ^ @as(u64, enc_len);
}

// ============================================================================
// 4. LZ77-style Hash Compression + Decompression (128 KiB structured text)
// ============================================================================
const LZ_LEN: usize = 131072;

var g_lz_src: [LZ_LEN + 32]u8 = @splat(0);
var g_lz_cmp: [LZ_LEN * 2 + 32]u8 = @splat(0);
var g_lz_dec: [LZ_LEN + 32]u8 = @splat(0);

fn lzInit() void {
    var pos: usize = 0;
    var id: u32 = 0;
    var line: std.ArrayList(u8) = .empty;
    defer line.deinit(common.allocator);
    while (pos < LZ_LEN) : (id += 1) {
        line.clearRetainingCapacity();
        line.appendSlice(common.allocator, "2026-12-03 INFO worker=") catch unreachable;
        appendU32Pad(&line, id % 16, 2);
        line.appendSlice(common.allocator, " status=ok latency=") catch unreachable;
        appendU32Pad(&line, (id * 37) % 250, 3);
        line.appendSlice(common.allocator, "ms req=") catch unreachable;
        appendU32Pad(&line, id % 1000, 4);
        line.append(common.allocator, '\n') catch unreachable;
        for (line.items) |ch| {
            if (pos >= LZ_LEN) break;
            g_lz_src[pos] = ch;
            pos += 1;
        }
    }
}

fn benchLzIdiomatic() u64 {
    const n = common.blackBoxUsize(LZ_LEN);
    var htab: [4096]i32 = @splat(-1);
    var out: usize = 0;
    var i: usize = 0;
    var lit_start: usize = 0;
    while (i + 4 <= n) {
        const v = @as(u32, g_lz_src[i]) | (@as(u32, g_lz_src[i + 1]) << 8) |
            (@as(u32, g_lz_src[i + 2]) << 16) | (@as(u32, g_lz_src[i + 3]) << 24);
        const h: usize = (v *% 2654435761) >> 20;
        const prev = htab[h];
        htab[h] = @intCast(i);
        if (prev >= 0) {
            const p: usize = @intCast(prev);
            if (i - p <= 65535 and
                g_lz_src[p] == g_lz_src[i] and g_lz_src[p + 1] == g_lz_src[i + 1] and
                g_lz_src[p + 2] == g_lz_src[i + 2] and g_lz_src[p + 3] == g_lz_src[i + 3])
            {
                while (lit_start < i) {
                    const run = @min(i - lit_start, 128);
                    g_lz_cmp[out] = @intCast(run - 1);
                    out += 1;
                    for (0..run) |k| {
                        g_lz_cmp[out] = g_lz_src[lit_start + k];
                        out += 1;
                    }
                    lit_start += run;
                }
                var mlen: usize = 4;
                while (mlen < 131 and i + mlen < n and g_lz_src[p + mlen] == g_lz_src[i + mlen]) : (mlen += 1) {}
                const dist = i - p;
                g_lz_cmp[out] = @intCast(128 + (mlen - 4));
                g_lz_cmp[out + 1] = @truncate(dist);
                g_lz_cmp[out + 2] = @truncate(dist >> 8);
                out += 3;
                i += mlen;
                lit_start = i;
                continue;
            }
        }
        i += 1;
    }
    while (lit_start < n) {
        const run = @min(n - lit_start, 128);
        g_lz_cmp[out] = @intCast(run - 1);
        out += 1;
        for (0..run) |k| {
            g_lz_cmp[out] = g_lz_src[lit_start + k];
            out += 1;
        }
        lit_start += run;
    }
    var d: usize = 0;
    var p: usize = 0;
    while (p < out) {
        const tag = g_lz_cmp[p];
        p += 1;
        if (tag < 128) {
            const run: usize = @as(usize, tag) + 1;
            for (0..run) |_| {
                g_lz_dec[d] = g_lz_cmp[p];
                d += 1;
                p += 1;
            }
        } else {
            const mlen: usize = @as(usize, tag - 128) + 4;
            const dist: usize = @as(usize, g_lz_cmp[p]) | (@as(usize, g_lz_cmp[p + 1]) << 8);
            p += 2;
            const src = d - dist;
            for (0..mlen) |k| {
                g_lz_dec[d] = g_lz_dec[src + k];
                d += 1;
            }
        }
    }
    return (@as(u64, out) *% 1000003) ^ fnvBytes(g_lz_dec[0..d]);
}

fn benchLzOptimized() u64 {
    const n = common.blackBoxUsize(LZ_LEN);
    var htab: [4096]i32 = @splat(-1);
    var out: usize = 0;
    var i: usize = 0;
    var lit_start: usize = 0;
    while (i + 4 <= n) {
        const v = std.mem.readInt(u32, g_lz_src[i..][0..4], .little);
        const h: usize = (v *% 2654435761) >> 20;
        const prev = htab[h];
        htab[h] = @intCast(i);
        if (prev >= 0) {
            const p: usize = @intCast(prev);
            if (i - p <= 65535 and std.mem.readInt(u32, g_lz_src[p..][0..4], .little) == v) {
                while (lit_start < i) {
                    const run = @min(i - lit_start, 128);
                    g_lz_cmp[out] = @intCast(run - 1);
                    out += 1;
                    @memcpy(g_lz_cmp[out .. out + run], g_lz_src[lit_start .. lit_start + run]);
                    out += run;
                    lit_start += run;
                }
                var mlen: usize = 4;
                const max_len = @min(n - i, 131);
                var matched_early = false;
                while (mlen + 8 <= max_len) {
                    const a = std.mem.readInt(u64, g_lz_src[p + mlen ..][0..8], .little);
                    const b = std.mem.readInt(u64, g_lz_src[i + mlen ..][0..8], .little);
                    if (a != b) {
                        mlen += @as(usize, @ctz(a ^ b)) >> 3;
                        matched_early = true;
                        break;
                    }
                    mlen += 8;
                }
                if (!matched_early) {
                    while (mlen < max_len and g_lz_src[p + mlen] == g_lz_src[i + mlen]) : (mlen += 1) {}
                }
                const dist = i - p;
                g_lz_cmp[out] = @intCast(128 + (mlen - 4));
                g_lz_cmp[out + 1] = @truncate(dist);
                g_lz_cmp[out + 2] = @truncate(dist >> 8);
                out += 3;
                i += mlen;
                lit_start = i;
                continue;
            }
        }
        i += 1;
    }
    while (lit_start < n) {
        const run = @min(n - lit_start, 128);
        g_lz_cmp[out] = @intCast(run - 1);
        out += 1;
        @memcpy(g_lz_cmp[out .. out + run], g_lz_src[lit_start .. lit_start + run]);
        out += run;
        lit_start += run;
    }
    var d: usize = 0;
    var p: usize = 0;
    while (p < out) {
        const tag = g_lz_cmp[p];
        p += 1;
        if (tag < 128) {
            const run: usize = @as(usize, tag) + 1;
            var k: usize = 0;
            while (k < run) : (k += 8) {
                const w = std.mem.readInt(u64, g_lz_cmp[p + k ..][0..8], .little);
                std.mem.writeInt(u64, g_lz_dec[d + k ..][0..8], w, .little);
            }
            d += run;
            p += run;
        } else {
            const mlen: usize = @as(usize, tag - 128) + 4;
            const dist: usize = std.mem.readInt(u16, g_lz_cmp[p..][0..2], .little);
            p += 2;
            const src = d - dist;
            if (dist >= 8) {
                var k: usize = 0;
                while (k < mlen) : (k += 8) {
                    const w = std.mem.readInt(u64, g_lz_dec[src + k ..][0..8], .little);
                    std.mem.writeInt(u64, g_lz_dec[d + k ..][0..8], w, .little);
                }
                d += mlen;
            } else {
                for (0..mlen) |k| {
                    g_lz_dec[d] = g_lz_dec[src + k];
                    d += 1;
                }
            }
        }
    }
    return (@as(u64, out) *% 1000003) ^ fnvBytes(g_lz_dec[0..d]);
}

// ============================================================================
// 5. Arithmetic Expression Parser + Evaluator (5,000 expressions)
// ============================================================================
var g_expr_buf: []u8 = &.{};

fn buildExprDataset() void {
    var out: std.ArrayList(u8) = .empty;
    out.ensureTotalCapacity(common.allocator, 256 * 1024) catch unreachable;
    for (0..5000) |idx| {
        const i: u32 = @intCast(idx);
        const a = 10 + (i % 89);
        const b = 3 + (i % 19);
        const c = 1 + (i % 47);
        const d = 2 + (i % 7);
        const e = 50 + (i % 50);
        const f = 1 + (i % 29);
        const g = 2 + (i % 13);
        const h = 11 + (i % 37);
        out.appendSlice(common.allocator, "((") catch unreachable;
        appendU32Dec(&out, a);
        out.append(common.allocator, '*') catch unreachable;
        appendU32Dec(&out, b);
        out.append(common.allocator, '-') catch unreachable;
        appendU32Dec(&out, c);
        out.appendSlice(common.allocator, ")/") catch unreachable;
        appendU32Dec(&out, d);
        out.appendSlice(common.allocator, "+(") catch unreachable;
        appendU32Dec(&out, e);
        out.append(common.allocator, '-') catch unreachable;
        appendU32Dec(&out, f);
        out.appendSlice(common.allocator, ")*") catch unreachable;
        appendU32Dec(&out, g);
        out.appendSlice(common.allocator, ")-(") catch unreachable;
        appendU32Dec(&out, h);
        out.append(common.allocator, '+') catch unreachable;
        appendU32Dec(&out, a);
        out.appendSlice(common.allocator, ")/(") catch unreachable;
        appendU32Dec(&out, d);
        out.appendSlice(common.allocator, "+1)\n") catch unreachable;
    }
    g_expr_buf = out.items;
}

const Parser = struct {
    s: []const u8,
    pos: usize,

    fn factor(self: *Parser) i64 {
        if (self.s[self.pos] == '(') {
            self.pos += 1;
            const v = self.expr();
            if (self.pos < self.s.len and self.s[self.pos] == ')') self.pos += 1;
            return v;
        }
        if (self.s[self.pos] == '-') {
            self.pos += 1;
            return -self.factor();
        }
        var v: i64 = 0;
        while (self.pos < self.s.len and self.s[self.pos] >= '0' and self.s[self.pos] <= '9') {
            v = v * 10 + @as(i64, self.s[self.pos] - '0');
            self.pos += 1;
        }
        return v;
    }

    fn term(self: *Parser) i64 {
        var v = self.factor();
        while (self.pos < self.s.len) {
            const op = self.s[self.pos];
            if (op == '*') {
                self.pos += 1;
                v *= self.factor();
            } else if (op == '/') {
                self.pos += 1;
                v = @divTrunc(v, self.factor());
            } else break;
        }
        return v;
    }

    fn expr(self: *Parser) i64 {
        var v = self.term();
        while (self.pos < self.s.len) {
            const op = self.s[self.pos];
            if (op == '+') {
                self.pos += 1;
                v += self.term();
            } else if (op == '-') {
                self.pos += 1;
                v -= self.term();
            } else break;
        }
        return v;
    }
};

fn benchExprIdiomatic() u64 {
    const n = common.blackBoxUsize(g_expr_buf.len);
    var p = Parser{ .s = g_expr_buf[0..n], .pos = 0 };
    var sum: i64 = 0;
    while (p.pos < p.s.len) {
        sum += p.expr() + 100000;
        if (p.pos < p.s.len and p.s[p.pos] == '\n') p.pos += 1;
    }
    return @bitCast(sum);
}

fn benchExprOptimized() u64 {
    const ptr = g_expr_buf.ptr;
    const n = common.blackBoxUsize(g_expr_buf.len);
    var vals: [32]i64 = undefined;
    var ops: [32]u8 = undefined;
    var i: usize = 0;
    var sum: i64 = 0;
    var value: i64 = 0;
    var depth: usize = 0;
    var top: u8 = 0;
    while (i < n) {
        var c: u8 = ptr[i];
        i += 1;
        const d0 = c -% '0';
        if (d0 <= 9) {
            value = @intCast(d0);
            while (i < n) {
                c = ptr[i];
                i += 1;
                const digit = c -% '0';
                if (digit > 9) break;
                value = value *% 10 +% @as(i64, digit);
            }
            if ((c -% '0') <= 9) c = '\n';
        }
        switch (c) {
            '(' => {
                const slot = depth & 31;
                vals[slot] = value;
                ops[slot] = top;
                depth +%= 1;
                top = '(';
                value = 0;
            },
            '*', '/' => {
                while (top == '*' or top == '/') {
                    depth -%= 1;
                    const slot = depth & 31;
                    const lhs = vals[slot];
                    value = if (top == '*') lhs *% value else @divTrunc(lhs, value);
                    top = ops[slot];
                }
                const slot = depth & 31;
                vals[slot] = value;
                ops[slot] = top;
                depth +%= 1;
                top = c;
                value = 0;
            },
            '+', '-' => {
                while (top != 0 and top != '(') {
                    depth -%= 1;
                    const slot = depth & 31;
                    const lhs = vals[slot];
                    value = switch (top) {
                        '+' => lhs +% value,
                        '-' => lhs -% value,
                        '*' => lhs *% value,
                        else => @divTrunc(lhs, value),
                    };
                    top = ops[slot];
                }
                const slot = depth & 31;
                vals[slot] = value;
                ops[slot] = top;
                depth +%= 1;
                top = c;
                value = 0;
            },
            ')' => {
                while (top != 0 and top != '(') {
                    depth -%= 1;
                    const slot = depth & 31;
                    const lhs = vals[slot];
                    value = switch (top) {
                        '+' => lhs +% value,
                        '-' => lhs -% value,
                        '*' => lhs *% value,
                        else => @divTrunc(lhs, value),
                    };
                    top = ops[slot];
                }
                depth -%= 1;
                top = ops[depth & 31];
            },
            '\n' => {
                while (top != 0 and top != '(') {
                    depth -%= 1;
                    const slot = depth & 31;
                    const lhs = vals[slot];
                    value = switch (top) {
                        '+' => lhs +% value,
                        '-' => lhs -% value,
                        '*' => lhs *% value,
                        else => @divTrunc(lhs, value),
                    };
                    top = ops[slot];
                }
                sum +%= value +% 100000;
                value = 0;
                depth = 0;
                top = 0;
            },
            else => {},
        }
    }
    return @bitCast(sum);
}

pub fn main() void {
    buildJsonDataset();
    buildCsvDataset();
    b64Init();
    lzInit();
    buildExprDataset();

    common.run("json_parse", "idiomatic", benchJsonIdiomatic, 15_000_000, 15);
    common.run("json_parse", "optimized", benchJsonOptimized, 15_000_000, 15);
    common.run("csv_parse", "idiomatic", benchCsvIdiomatic, 15_000_000, 15);
    common.run("csv_parse", "optimized", benchCsvOptimized, 15_000_000, 15);
    common.run("base64", "idiomatic", benchBase64Idiomatic, 15_000_000, 15);
    common.run("base64", "optimized", benchBase64Optimized, 15_000_000, 15);
    common.run("lz_compress", "idiomatic", benchLzIdiomatic, 15_000_000, 15);
    common.run("lz_compress", "optimized", benchLzOptimized, 15_000_000, 15);
    common.run("expr_eval", "idiomatic", benchExprIdiomatic, 15_000_000, 15);
    common.run("expr_eval", "optimized", benchExprOptimized, 15_000_000, 15);
}

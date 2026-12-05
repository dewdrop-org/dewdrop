const std = @import("std");
const common = @import("bench_common.zig");

// ============================================================================
// Suite 10: Compression, Hex Codecs, Wildcards & IP Routing
// 1. huffman_codec (128 KiB skewed 64-symbol canonical Huffman encode + decode)
// 2. hex_codec     (512 KiB hex encode + decode)
// 3. glob_match    (4,096 paths x 16 glob patterns)
// 4. ip_cidr_match (2,048 IPv4 /8../24 routes x 100,000 lookups)
// ============================================================================

const FNV_OFFSET: u64 = 14695981039346656037;
const FNV_PRIME: u64 = 1099511628211;

// ============================================================================
// 1. Canonical Huffman Codec (128 KiB, 64 symbols, code lengths 1..10 bits)
// ============================================================================
const HUFF_N: usize = 131072;
const HUFF_SYMS: usize = 64;
const HUFF_MAX_BITS: u32 = 10;
const HUFF_LUT_SIZE: usize = 1024;
const HUFF_ENC_WORDS: usize = 20512;
const HUFF_ENC_BYTES: usize = HUFF_ENC_WORDS * 8;

var g_huff_in: []u8 = undefined;
var g_huff_enc_bytes: []u8 = undefined;
var g_huff_enc_words: []u64 = undefined;
var g_huff_dec: []u8 = undefined;
var g_huff_len: [HUFF_SYMS]u32 = undefined;
var g_huff_rev_code: [HUFF_SYMS]u32 = undefined;
var g_huff_lut: [HUFF_LUT_SIZE]u32 = undefined;
var g_huff_left: [256]i32 = undefined;
var g_huff_right: [256]i32 = undefined;
var g_huff_sym: [256]i32 = undefined;

fn reverseBits(v_in: u32, nbits: u32) u32 {
    var v = v_in;
    var r: u32 = 0;
    var i: u32 = 0;
    while (i < nbits) : (i += 1) {
        r = (r << 1) | (v & 1);
        v >>= 1;
    }
    return r;
}

fn initHuffman() void {
    g_huff_in = common.allocator.alloc(u8, HUFF_N) catch unreachable;
    g_huff_enc_bytes = common.allocator.alloc(u8, HUFF_ENC_BYTES) catch unreachable;
    g_huff_enc_words = common.allocator.alloc(u64, HUFF_ENC_WORDS) catch unreachable;
    g_huff_dec = common.allocator.alloc(u8, HUFF_N) catch unreachable;

    for (0..HUFF_SYMS) |s| {
        g_huff_len[s] = if (s == 0)
            1
        else if (s == 1)
            3
        else if (s <= 3)
            4
        else if (s <= 5)
            5
        else if (s <= 9)
            6
        else if (s <= 15)
            7
        else if (s <= 21)
            8
        else if (s <= 35)
            9
        else
            10;
    }

    var code: u32 = 0;
    var prev_len: u32 = 0;
    for (0..HUFF_SYMS) |s| {
        const l = g_huff_len[s];
        code <<= @as(u5, @intCast(l - prev_len));
        g_huff_rev_code[s] = reverseBits(code, l);
        code += 1;
        prev_len = l;
    }

    for (0..HUFF_SYMS) |s| {
        const l = g_huff_len[s];
        const rc: usize = g_huff_rev_code[s];
        const entry: u32 = @as(u32, @intCast(s)) | (l << 8);
        const reps: usize = @as(usize, 1) << @as(u6, @intCast(HUFF_MAX_BITS - l));
        for (0..reps) |hi| {
            g_huff_lut[rc | (hi << @as(u6, @intCast(l)))] = entry;
        }
    }

    @memset(&g_huff_left, -1);
    @memset(&g_huff_right, -1);
    @memset(&g_huff_sym, -1);
    var node_count: i32 = 1;
    for (0..HUFF_SYMS) |s| {
        const l = g_huff_len[s];
        const rc = g_huff_rev_code[s];
        var cur: usize = 0;
        var k: u32 = 0;
        while (k < l) : (k += 1) {
            const bit = (rc >> @as(u5, @intCast(k))) & 1;
            const nxt = if (bit == 0) g_huff_left[cur] else g_huff_right[cur];
            if (nxt < 0) {
                const ni = node_count;
                node_count += 1;
                if (bit == 0) {
                    g_huff_left[cur] = ni;
                } else {
                    g_huff_right[cur] = ni;
                }
                cur = @intCast(ni);
            } else {
                cur = @intCast(nxt);
            }
        }
        g_huff_sym[cur] = @intCast(s);
    }

    var state: u64 = 0x517CC1B727220A95;
    for (0..HUFF_N) |i| {
        const r = common.splitmix64Next(&state);
        const u: u32 = @truncate(r & 1023);
        const p: u32 = @truncate(r >> 10);
        const sym: u32 = if (u < 512)
            0
        else if (u < 640)
            1
        else if (u < 768)
            2 + (p & 1)
        else if (u < 832)
            4 + (p & 1)
        else if (u < 896)
            6 + (p & 3)
        else if (u < 944)
            10 + (p % 6)
        else if (u < 968)
            16 + (p % 6)
        else if (u < 996)
            22 + (p % 14)
        else
            36 + (p % 28);
        g_huff_in[i] = @truncate(sym);
    }
}

fn benchHuffmanIdiomatic() u64 {
    const n = common.blackBoxUsize(HUFF_N);
    const input = g_huff_in;
    const enc = g_huff_enc_bytes;
    const dec = g_huff_dec;

    var bit_pos: usize = 0;
    for (0..n) |i| {
        const s: usize = input[i];
        const rc = g_huff_rev_code[s];
        const l = g_huff_len[s];
        var k: u32 = 0;
        while (k < l) : (k += 1) {
            const byte_i = bit_pos >> 3;
            const bit_o: u3 = @truncate(bit_pos & 7);
            if (bit_o == 0) enc[byte_i] = 0;
            const bit: u8 = @truncate((rc >> @as(u5, @intCast(k))) & 1);
            enc[byte_i] |= bit << bit_o;
            bit_pos += 1;
        }
    }
    const total_bits: u64 = @intCast(bit_pos);

    var rpos: usize = 0;
    for (0..n) |i| {
        var node: usize = 0;
        while (g_huff_sym[node] < 0) {
            const bit = (enc[rpos >> 3] >> @as(u3, @truncate(rpos & 7))) & 1;
            rpos += 1;
            node = @intCast(if (bit == 0) g_huff_left[node] else g_huff_right[node]);
        }
        dec[i] = @intCast(g_huff_sym[node]);
    }

    var h: u64 = FNV_OFFSET;
    var i: usize = 0;
    while (i < n) : (i += 4) {
        const w: u32 = @as(u32, dec[i]) |
            (@as(u32, dec[i + 1]) << 8) |
            (@as(u32, dec[i + 2]) << 16) |
            (@as(u32, dec[i + 3]) << 24);
        h = (h ^ @as(u64, w)) *% FNV_PRIME;
    }
    return (total_bits *% 1000003) ^ h;
}

fn benchHuffmanOptimized() u64 {
    const n = common.blackBoxUsize(HUFF_N);
    const input = g_huff_in;
    const enc = g_huff_enc_words;
    const dec = g_huff_dec;

    var bitbuf: u64 = 0;
    var bits: u32 = 0;
    var wi: usize = 0;
    for (0..n) |i| {
        const s: usize = input[i];
        const rc: u64 = g_huff_rev_code[s];
        const l = g_huff_len[s];
        bitbuf |= rc << @as(u6, @intCast(bits));
        const nb = bits + l;
        if (nb >= 64) {
            enc[wi] = bitbuf;
            wi += 1;
            bitbuf = rc >> @as(u6, @intCast(64 - bits));
            bits = nb - 64;
        } else {
            bits = nb;
        }
    }
    const total_bits: u64 = @as(u64, @intCast(wi)) *% 64 +% @as(u64, bits);
    enc[wi] = bitbuf;
    enc[wi + 1] = 0;
    enc[wi + 2] = 0;

    var bit_pos: usize = 0;
    var i: usize = 0;
    while (i + 4 <= n) : (i += 4) {
        const widx = bit_pos >> 6;
        const bo: u6 = @truncate(bit_pos & 63);
        const lo = enc[widx];
        const hi = enc[widx + 1];
        var w = (lo >> bo) | ((hi << @as(u6, @intCast(63 - @as(u32, bo)))) << 1);

        const e0 = g_huff_lut[@as(usize, @truncate(w & 1023))];
        const l0 = e0 >> 8;
        w >>= @as(u6, @intCast(l0));

        const e1 = g_huff_lut[@as(usize, @truncate(w & 1023))];
        const l1 = e1 >> 8;
        w >>= @as(u6, @intCast(l1));

        const e2 = g_huff_lut[@as(usize, @truncate(w & 1023))];
        const l2 = e2 >> 8;
        w >>= @as(u6, @intCast(l2));

        const e3 = g_huff_lut[@as(usize, @truncate(w & 1023))];
        const l3 = e3 >> 8;

        bit_pos += @as(usize, l0 + l1 + l2 + l3);
        const packed_val: u32 = (e0 & 255) |
            ((e1 & 255) << 8) |
            ((e2 & 255) << 16) |
            ((e3 & 255) << 24);
        std.mem.writeInt(u32, dec[i..][0..4], packed_val, .little);
    }
    while (i < n) : (i += 1) {
        const widx = bit_pos >> 6;
        const bo: u6 = @truncate(bit_pos & 63);
        const w = (enc[widx] >> bo) | ((enc[widx + 1] << @as(u6, @intCast(63 - @as(u32, bo)))) << 1);
        const e = g_huff_lut[@as(usize, @truncate(w & 1023))];
        dec[i] = @truncate(e & 255);
        bit_pos += @as(usize, e >> 8);
    }

    var h: u64 = FNV_OFFSET;
    var k: usize = 0;
    while (k < n) : (k += 4) {
        const w = std.mem.readInt(u32, dec[k..][0..4], .little);
        h = (h ^ @as(u64, w)) *% FNV_PRIME;
    }
    return (total_bits *% 1000003) ^ h;
}

// ============================================================================
// 2. Hexadecimal Codec (512 KiB encode + decode)
// ============================================================================
const HEX_N: usize = 524288;
const HEX_ENC_N: usize = HEX_N * 2;
const HEX_ALPHA = "0123456789abcdef";

var g_hex_in: []u8 = undefined;
var g_hex_enc: []u8 = undefined;
var g_hex_dec: []u8 = undefined;
var g_hex_enc_lut: [256]u16 = undefined;
var g_hex_dec_hi: [256]u8 = undefined;
var g_hex_dec_lo: [256]u8 = undefined;

fn initHex() void {
    g_hex_in = common.allocator.alloc(u8, HEX_N) catch unreachable;
    g_hex_enc = common.allocator.alloc(u8, HEX_ENC_N) catch unreachable;
    g_hex_dec = common.allocator.alloc(u8, HEX_N) catch unreachable;

    var state: u64 = 0xA0761D6478BD642F;
    for (0..(HEX_N / 8)) |wi| {
        const r = common.splitmix64Next(&state);
        std.mem.writeInt(u64, g_hex_in[wi * 8 ..][0..8], r, .little);
    }
    for (0..256) |b| {
        g_hex_enc_lut[b] = @as(u16, HEX_ALPHA[b >> 4]) | (@as(u16, HEX_ALPHA[b & 15]) << 8);
    }
    @memset(&g_hex_dec_hi, 0);
    @memset(&g_hex_dec_lo, 0);
    for (0..10) |c| {
        const cv: u8 = @intCast(c);
        g_hex_dec_lo['0' + c] = cv;
        g_hex_dec_hi['0' + c] = cv << 4;
    }
    for (0..6) |c| {
        const cv: u8 = @intCast(10 + c);
        g_hex_dec_lo['a' + c] = cv;
        g_hex_dec_hi['a' + c] = cv << 4;
        g_hex_dec_lo['A' + c] = cv;
        g_hex_dec_hi['A' + c] = cv << 4;
    }
}

noinline fn hexVal(c: u8) u8 {
    if (c >= '0' and c <= '9') return c - '0';
    if (c >= 'a' and c <= 'f') return c - 'a' + 10;
    if (c >= 'A' and c <= 'F') return c - 'A' + 10;
    return 0;
}

fn benchHexIdiomatic() u64 {
    const n = common.blackBoxUsize(HEX_N);
    const input = g_hex_in;
    const enc = g_hex_enc;
    const dec = g_hex_dec;

    for (0..n) |i| {
        const b = input[i];
        enc[i * 2] = HEX_ALPHA[b >> 4];
        enc[i * 2 + 1] = HEX_ALPHA[b & 15];
    }
    for (0..n) |i| {
        const hi = hexVal(enc[i * 2]);
        const lo = hexVal(enc[i * 2 + 1]);
        dec[i] = (hi << 4) | lo;
    }

    var esum: u64 = 0;
    var exor: u64 = 0;
    const enw = (n * 2) / 8;
    for (0..enw) |k| {
        const w = std.mem.readInt(u64, enc[k * 8 ..][0..8], .little);
        const idx: u64 = @as(u64, @intCast(k)) +% 1;
        esum +%= w *% idx;
        exor ^= w ^ idx;
    }
    var dsum: u64 = 0;
    var dxor: u64 = 0;
    const nw = n / 8;
    for (0..nw) |k| {
        const w = std.mem.readInt(u64, dec[k * 8 ..][0..8], .little);
        const idx: u64 = @as(u64, @intCast(k)) +% 1;
        dsum +%= w *% idx;
        dxor ^= w ^ idx;
    }
    return (esum ^ exor) ^ ((dsum ^ dxor) *% 1000003);
}

fn benchHexOptimized() u64 {
    const n = common.blackBoxUsize(HEX_N);
    const input = g_hex_in;
    const enc = g_hex_enc;
    const dec = g_hex_dec;

    var i: usize = 0;
    while (i < n) : (i += 8) {
        const w = std.mem.readInt(u64, input[i..][0..8], .little);
        const o0: u64 = @as(u64, g_hex_enc_lut[@truncate(w & 255)]) |
            (@as(u64, g_hex_enc_lut[@truncate((w >> 8) & 255)]) << 16) |
            (@as(u64, g_hex_enc_lut[@truncate((w >> 16) & 255)]) << 32) |
            (@as(u64, g_hex_enc_lut[@truncate((w >> 24) & 255)]) << 48);
        const o1: u64 = @as(u64, g_hex_enc_lut[@truncate((w >> 32) & 255)]) |
            (@as(u64, g_hex_enc_lut[@truncate((w >> 40) & 255)]) << 16) |
            (@as(u64, g_hex_enc_lut[@truncate((w >> 48) & 255)]) << 32) |
            (@as(u64, g_hex_enc_lut[@truncate((w >> 56) & 255)]) << 48);
        std.mem.writeInt(u64, enc[i * 2 ..][0..8], o0, .little);
        std.mem.writeInt(u64, enc[i * 2 + 8 ..][0..8], o1, .little);
    }

    var j: usize = 0;
    while (j < n) : (j += 8) {
        const e0 = std.mem.readInt(u64, enc[j * 2 ..][0..8], .little);
        const e1 = std.mem.readInt(u64, enc[j * 2 + 8 ..][0..8], .little);
        const b0: u64 = g_hex_dec_hi[@truncate(e0 & 255)] | g_hex_dec_lo[@truncate((e0 >> 8) & 255)];
        const b1: u64 = g_hex_dec_hi[@truncate((e0 >> 16) & 255)] | g_hex_dec_lo[@truncate((e0 >> 24) & 255)];
        const b2: u64 = g_hex_dec_hi[@truncate((e0 >> 32) & 255)] | g_hex_dec_lo[@truncate((e0 >> 40) & 255)];
        const b3: u64 = g_hex_dec_hi[@truncate((e0 >> 48) & 255)] | g_hex_dec_lo[@truncate((e0 >> 56) & 255)];
        const b4: u64 = g_hex_dec_hi[@truncate(e1 & 255)] | g_hex_dec_lo[@truncate((e1 >> 8) & 255)];
        const b5: u64 = g_hex_dec_hi[@truncate((e1 >> 16) & 255)] | g_hex_dec_lo[@truncate((e1 >> 24) & 255)];
        const b6: u64 = g_hex_dec_hi[@truncate((e1 >> 32) & 255)] | g_hex_dec_lo[@truncate((e1 >> 40) & 255)];
        const b7: u64 = g_hex_dec_hi[@truncate((e1 >> 48) & 255)] | g_hex_dec_lo[@truncate((e1 >> 56) & 255)];
        const out_w = b0 | (b1 << 8) | (b2 << 16) | (b3 << 24) |
            (b4 << 32) | (b5 << 40) | (b6 << 48) | (b7 << 56);
        std.mem.writeInt(u64, dec[j..][0..8], out_w, .little);
    }

    var esum: u64 = 0;
    var exor: u64 = 0;
    const enw = (n * 2) / 8;
    for (0..enw) |k| {
        const w = std.mem.readInt(u64, enc[k * 8 ..][0..8], .little);
        const idx: u64 = @as(u64, @intCast(k)) +% 1;
        esum +%= w *% idx;
        exor ^= w ^ idx;
    }
    var dsum: u64 = 0;
    var dxor: u64 = 0;
    const nw = n / 8;
    for (0..nw) |k| {
        const w = std.mem.readInt(u64, dec[k * 8 ..][0..8], .little);
        const idx: u64 = @as(u64, @intCast(k)) +% 1;
        dsum +%= w *% idx;
        dxor ^= w ^ idx;
    }
    return (esum ^ exor) ^ ((dsum ^ dxor) *% 1000003);
}

// ============================================================================
// 3. Glob Wildcard Matching (4,096 file paths x 16 patterns)
// ============================================================================
const GLOB_N_PATHS: usize = 4096;
const GLOB_N_PATS: usize = 16;

var g_paths_buf: []u8 = undefined;
var g_path_off: [GLOB_N_PATHS]u32 = undefined;
var g_path_len: [GLOB_N_PATHS]u32 = undefined;
var g_pats_buf: [1024]u8 = undefined;
var g_pat_off: [GLOB_N_PATS]u32 = undefined;
var g_pat_len: [GLOB_N_PATS]u32 = undefined;
var g_pat_pfx: [GLOB_N_PATS]u32 = undefined;

fn appendSlice(buf: []u8, pos: *usize, s: []const u8) void {
    @memcpy(buf[pos.* .. pos.* + s.len], s);
    pos.* += s.len;
}

fn initGlob() void {
    g_paths_buf = common.allocator.alloc(u8, GLOB_N_PATHS * 80) catch unreachable;
    const ROOTS = [_][]const u8{ "src", "lib", "pkg", "app", "bin", "opt", "var", "usr" };
    const PKGS = [_][]const u8{ "compiler", "runtime", "network", "storage", "metrics", "planner", "encoder", "service" };
    const SUBS = [_][]const u8{ "internal", "frontend", "handlers", "adapters", "pipeline", "backends", "fixtures", "protocol" };
    const TIERS = [_][]const u8{ "v1", "v2", "test", "impl", "core", "fast", "safe", "util" };
    const MODS = [_][]const u8{
        "parser",  "lexer",   "router",  "socket",  "buffer",  "stream",  "cipher",  "huffman",
        "matcher", "decoder", "planner", "scanner", "checker", "emitter", "builder", "session",
    };
    const EXTS = [_][]const u8{ "dew", "zig", "rs", "c", "h", "json", "toml", "wasm" };

    var state: u64 = 0x2545F4914F6CDD1D;
    var pos: usize = 0;
    for (0..GLOB_N_PATHS) |i| {
        const r1 = common.splitmix64Next(&state);
        const r2 = common.splitmix64Next(&state);
        g_path_off[i] = @intCast(pos);
        appendSlice(g_paths_buf, &pos, ROOTS[@truncate(r1 & 7)]);
        g_paths_buf[pos] = '/';
        pos += 1;
        appendSlice(g_paths_buf, &pos, PKGS[@truncate((r1 >> 3) & 7)]);
        g_paths_buf[pos] = '/';
        pos += 1;
        appendSlice(g_paths_buf, &pos, SUBS[@truncate((r1 >> 6) & 7)]);
        g_paths_buf[pos] = '/';
        pos += 1;
        appendSlice(g_paths_buf, &pos, TIERS[@truncate((r1 >> 9) & 7)]);
        g_paths_buf[pos] = '/';
        pos += 1;
        appendSlice(g_paths_buf, &pos, MODS[@truncate((r1 >> 12) & 15)]);
        g_paths_buf[pos] = '_';
        pos += 1;
        const id: u32 = @truncate(r2 % 10000);
        g_paths_buf[pos] = '0' + @as(u8, @intCast((id / 1000) % 10));
        g_paths_buf[pos + 1] = '0' + @as(u8, @intCast((id / 100) % 10));
        g_paths_buf[pos + 2] = '0' + @as(u8, @intCast((id / 10) % 10));
        g_paths_buf[pos + 3] = '0' + @as(u8, @intCast(id % 10));
        g_paths_buf[pos + 4] = '_';
        pos += 5;
        appendSlice(g_paths_buf, &pos, MODS[@truncate((r1 >> 16) & 15)]);
        g_paths_buf[pos] = '.';
        pos += 1;
        appendSlice(g_paths_buf, &pos, EXTS[@truncate((r1 >> 20) & 7)]);
        g_path_len[i] = @intCast(pos - g_path_off[i]);
    }

    const PATS = [_][]const u8{
        "src/compiler/*/parser_*.dew",
        "lib/runtime/internal/v?/buffer_*_stream.rs",
        "*/network/*/*_0???_*.c",
        "pkg/*/handlers/core/*encoder*.json",
        "app/service/frontend/fast/router_????_*.zig",
        "*.wasm",
        "src/*/*/*/lexer_*_*.dew",
        "???/storage/adapters/*/socket_*_buffer.?",
        "opt/metrics/pipeline/safe/*_12*_*.toml",
        "*/*/*/*/*huffman*.*",
        "usr/planner/backends/util/matcher_????_checker.h",
        "var/encoder/fixtures/test/*decoder*_*.*",
        "*/compiler/frontend/*/*_??0?_*.dew",
        "lib/*/pipeline/*/*scanner*.rs",
        "bin/network/*/impl/*_*_*.c",
        "*/*/*/*/*_00*_*.*",
    };

    var ppos: usize = 0;
    for (0..GLOB_N_PATS) |p| {
        g_pat_off[p] = @intCast(ppos);
        appendSlice(&g_pats_buf, &ppos, PATS[p]);
        const plen = PATS[p].len;
        g_pat_len[p] = @intCast(plen);
        var pfx: usize = 0;
        while (pfx < plen and PATS[p][pfx] != '*' and PATS[p][pfx] != '?') {
            pfx += 1;
        }
        g_pat_pfx[p] = @intCast(pfx);
    }
}

fn globDpMatch(s: []const u8, p: []const u8) bool {
    const plen = p.len;
    var prev: [64]u8 = undefined;
    var curr: [64]u8 = undefined;
    prev[0] = 1;
    for (1..plen + 1) |j| {
        prev[j] = if (p[j - 1] == '*') prev[j - 1] else 0;
    }
    for (s) |sc| {
        curr[0] = 0;
        for (1..plen + 1) |j| {
            const pc = p[j - 1];
            if (pc == '*') {
                curr[j] = prev[j] | curr[j - 1];
            } else if (pc == '?' or pc == sc) {
                curr[j] = prev[j - 1];
            } else {
                curr[j] = 0;
            }
        }
        @memcpy(prev[0 .. plen + 1], curr[0 .. plen + 1]);
    }
    return prev[plen] != 0;
}

inline fn globTwoPtrMatch(s: []const u8, p: []const u8, pfx_len: usize) bool {
    const slen = s.len;
    const plen = p.len;
    if (pfx_len > 0) {
        if (slen < pfx_len or s[0] != p[0]) return false;
        for (1..pfx_len) |k| {
            if (s[k] != p[k]) return false;
        }
    }
    var si: usize = pfx_len;
    var pi: usize = pfx_len;
    var star_p: usize = std.math.maxInt(usize);
    var star_s: usize = 0;
    while (si < slen) {
        if (pi < plen and (p[pi] == '?' or p[pi] == s[si])) {
            si += 1;
            pi += 1;
        } else if (pi < plen and p[pi] == '*') {
            star_p = pi;
            star_s = si;
            pi += 1;
        } else if (star_p != std.math.maxInt(usize)) {
            pi = star_p + 1;
            star_s += 1;
            si = star_s;
        } else {
            return false;
        }
    }
    while (pi < plen and p[pi] == '*') {
        pi += 1;
    }
    return pi == plen;
}

fn benchGlobIdiomatic() u64 {
    const n_paths = common.blackBoxUsize(GLOB_N_PATHS);
    var matched: u64 = 0;
    var whash: u64 = 0;
    for (0..n_paths) |i| {
        const soff: usize = g_path_off[i];
        const slen: usize = g_path_len[i];
        const s = g_paths_buf[soff .. soff + slen];
        for (0..GLOB_N_PATS) |p| {
            const poff: usize = g_pat_off[p];
            const plen: usize = g_pat_len[p];
            if (globDpMatch(s, g_pats_buf[poff .. poff + plen])) {
                matched += 1;
                const id: u64 = @as(u64, @intCast(i)) *% 16 +% @as(u64, @intCast(p)) +% 1;
                whash = (whash *% 1315423911) ^ (id *% 2654435761);
            }
        }
    }
    return (matched << 32) ^ whash;
}

fn benchGlobOptimized() u64 {
    const n_paths = common.blackBoxUsize(GLOB_N_PATHS);
    var matched: u64 = 0;
    var whash: u64 = 0;
    for (0..n_paths) |i| {
        const soff: usize = g_path_off[i];
        const slen: usize = g_path_len[i];
        const s = g_paths_buf[soff .. soff + slen];
        for (0..GLOB_N_PATS) |p| {
            const poff: usize = g_pat_off[p];
            const plen: usize = g_pat_len[p];
            if (globTwoPtrMatch(s, g_pats_buf[poff .. poff + plen], g_pat_pfx[p])) {
                matched += 1;
                const id: u64 = @as(u64, @intCast(i)) *% 16 +% @as(u64, @intCast(p)) +% 1;
                whash = (whash *% 1315423911) ^ (id *% 2654435761);
            }
        }
    }
    return (matched << 32) ^ whash;
}

// ============================================================================
// 4. IPv4 CIDR Longest-Prefix Match (2,048 routes /8../24, 100,000 lookups)
// ============================================================================
const CIDR_N_ROUTES: usize = 2048;
const CIDR_N_LOOKUPS: usize = 100000;
const TRIE_MAX_NODES: usize = 50000;
const DIR24_MAX_BLKS: usize = 2048;

var g_lookups: []u32 = undefined;
var g_trie_left: []u32 = undefined;
var g_trie_right: []u32 = undefined;
var g_trie_nh: []u32 = undefined;
var g_tbl16: []u32 = undefined;
var g_tbl24: []u32 = undefined;

fn initIpCidr() void {
    const route_ip = common.allocator.alloc(u32, CIDR_N_ROUTES) catch unreachable;
    const route_len = common.allocator.alloc(u32, CIDR_N_ROUTES) catch unreachable;
    const route_nh = common.allocator.alloc(u32, CIDR_N_ROUTES) catch unreachable;
    defer common.allocator.free(route_ip);
    defer common.allocator.free(route_len);
    defer common.allocator.free(route_nh);

    g_lookups = common.allocator.alloc(u32, CIDR_N_LOOKUPS) catch unreachable;
    g_trie_left = common.allocator.alloc(u32, TRIE_MAX_NODES) catch unreachable;
    g_trie_right = common.allocator.alloc(u32, TRIE_MAX_NODES) catch unreachable;
    g_trie_nh = common.allocator.alloc(u32, TRIE_MAX_NODES) catch unreachable;
    g_tbl16 = common.allocator.alloc(u32, 65536) catch unreachable;
    g_tbl24 = common.allocator.alloc(u32, DIR24_MAX_BLKS * 256) catch unreachable;

    @memset(g_trie_left, 0);
    @memset(g_trie_right, 0);
    @memset(g_trie_nh, 0);
    @memset(g_tbl16, 0);
    @memset(g_tbl24, 0);

    var state: u64 = 0x9E3779B97F4A7C15;
    for (0..CIDR_N_ROUTES) |i| {
        const r = common.splitmix64Next(&state);
        var ip: u32 = 0;
        var plen: u32 = 8;
        if (i < 32) {
            ip = (((@as(u32, @intCast(i)) *% 7 +% 10) & 255) << 24);
            plen = 8;
        } else if (i < 288) {
            const oct0: u32 = if ((r & 3) < 3)
                route_ip[@as(usize, @truncate((r >> 2) & 31))] >> 24
            else
                @as(u32, @truncate((r >> 16) & 255));
            const oct1: u32 = @truncate((r >> 24) & 255);
            ip = (oct0 << 24) | (oct1 << 16);
            plen = 12 + @as(u32, @truncate((r >> 8) % 5));
        } else {
            const top16: u32 = if ((r & 3) < 3)
                route_ip[32 + @as(usize, @truncate((r >> 2) & 255))] >> 16
            else
                @as(u32, @truncate((r >> 16) & 0xFFFF));
            const oct2: u32 = @truncate((r >> 32) & 255);
            ip = (top16 << 16) | (oct2 << 8);
            plen = 17 + @as(u32, @truncate((r >> 40) & 7));
        }
        const mask: u32 = @as(u32, 0xFFFFFFFF) << @as(u5, @intCast(32 - plen));
        route_ip[i] = ip & mask;
        route_len[i] = plen;
        route_nh[i] = ((@as(u32, @intCast(i)) *% 37 +% 1) & 0x7FFF) + 1;
    }

    for (0..CIDR_N_LOOKUPS) |i| {
        const r = common.splitmix64Next(&state);
        const bucket = r & 15;
        if (bucket < 12) {
            const idx: usize = @truncate((r >> 4) & 2047);
            const host_mask: u32 = (@as(u32, 1) << @as(u5, @intCast(32 - route_len[idx]))) - 1;
            g_lookups[i] = route_ip[idx] | (@as(u32, @truncate(r >> 16)) & host_mask);
        } else if (bucket < 14) {
            const base = route_ip[@as(usize, @truncate((r >> 4) & 31))];
            g_lookups[i] = base | (@as(u32, @truncate(r >> 16)) & 0x00FFFFFF);
        } else {
            g_lookups[i] = @truncate(r >> 32);
        }
    }

    var trie_count: u32 = 1;
    for (0..CIDR_N_ROUTES) |i| {
        const ip = route_ip[i];
        const plen = route_len[i];
        var cur: usize = 0;
        var b: u32 = 0;
        while (b < plen) : (b += 1) {
            const bit = (ip >> @as(u5, @intCast(31 - b))) & 1;
            const nxt = if (bit == 0) g_trie_left[cur] else g_trie_right[cur];
            if (nxt == 0) {
                const ni = trie_count;
                trie_count += 1;
                if (bit == 0) {
                    g_trie_left[cur] = ni;
                } else {
                    g_trie_right[cur] = ni;
                }
                cur = ni;
            } else {
                cur = nxt;
            }
        }
        g_trie_nh[cur] = route_nh[i];
    }

    var blk_count: u32 = 0;
    var plen: u32 = 8;
    while (plen <= 16) : (plen += 1) {
        const span: usize = @as(usize, 1) << @as(u6, @intCast(16 - plen));
        for (0..CIDR_N_ROUTES) |i| {
            if (route_len[i] != plen) continue;
            const start: usize = route_ip[i] >> 16;
            const nh = route_nh[i];
            for (0..span) |k| {
                g_tbl16[start + k] = nh;
            }
        }
    }
    plen = 17;
    while (plen <= 24) : (plen += 1) {
        const span: usize = @as(usize, 1) << @as(u6, @intCast(24 - plen));
        for (0..CIDR_N_ROUTES) |i| {
            if (route_len[i] != plen) continue;
            const top16: usize = route_ip[i] >> 16;
            const entry = g_tbl16[top16];
            var blk_idx: usize = 0;
            if ((entry & 0x80000000) == 0) {
                const bi = blk_count;
                blk_count += 1;
                blk_idx = bi;
                const base = blk_idx << 8;
                for (0..256) |c| {
                    g_tbl24[base + c] = entry;
                }
                g_tbl16[top16] = 0x80000000 | bi;
            } else {
                blk_idx = entry & 0x7FFFFFFF;
            }
            const base = blk_idx << 8;
            const start: usize = (route_ip[i] >> 8) & 255;
            const nh = route_nh[i];
            for (0..span) |k| {
                g_tbl24[base + start + k] = nh;
            }
        }
    }
}

fn benchIpCidrIdiomatic() u64 {
    const n = common.blackBoxUsize(CIDR_N_LOOKUPS);
    var sum: u64 = 0;
    var wsum: u64 = 0;
    for (0..n) |i| {
        const ip = g_lookups[i];
        var cur: usize = 0;
        var best: u32 = 0;
        var step: u32 = 0;
        while (step < 32) : (step += 1) {
            const bit = (ip >> @as(u5, @intCast(31 - step))) & 1;
            const nxt = if (bit == 0) g_trie_left[cur] else g_trie_right[cur];
            if (nxt == 0) break;
            cur = nxt;
            const nh = g_trie_nh[cur];
            if (nh != 0) best = nh;
        }
        sum +%= best;
        wsum +%= @as(u64, best) *% (@as(u64, @intCast(i)) +% 1);
    }
    return wsum ^ (sum *% 1000003);
}

fn benchIpCidrOptimized() u64 {
    const n = common.blackBoxUsize(CIDR_N_LOOKUPS);
    const lookups = g_lookups;
    const tbl16 = g_tbl16;
    const tbl24 = g_tbl24;
    var sum: u64 = 0;
    var wsum: u64 = 0;
    var i: usize = 0;
    while (i + 4 <= n) : (i += 4) {
        const ip0 = lookups[i];
        const ip1 = lookups[i + 1];
        const ip2 = lookups[i + 2];
        const ip3 = lookups[i + 3];

        const e0 = tbl16[ip0 >> 16];
        const nh0 = if ((e0 & 0x80000000) != 0)
            tbl24[(@as(usize, e0 & 0x7FFFFFFF) << 8) | ((ip0 >> 8) & 255)]
        else
            e0;

        const e1 = tbl16[ip1 >> 16];
        const nh1 = if ((e1 & 0x80000000) != 0)
            tbl24[(@as(usize, e1 & 0x7FFFFFFF) << 8) | ((ip1 >> 8) & 255)]
        else
            e1;

        const e2 = tbl16[ip2 >> 16];
        const nh2 = if ((e2 & 0x80000000) != 0)
            tbl24[(@as(usize, e2 & 0x7FFFFFFF) << 8) | ((ip2 >> 8) & 255)]
        else
            e2;

        const e3 = tbl16[ip3 >> 16];
        const nh3 = if ((e3 & 0x80000000) != 0)
            tbl24[(@as(usize, e3 & 0x7FFFFFFF) << 8) | ((ip3 >> 8) & 255)]
        else
            e3;

        const base: u64 = @intCast(i);
        sum +%= @as(u64, nh0) +% @as(u64, nh1) +% @as(u64, nh2) +% @as(u64, nh3);
        wsum +%= @as(u64, nh0) *% (base +% 1) +%
            @as(u64, nh1) *% (base +% 2) +%
            @as(u64, nh2) *% (base +% 3) +%
            @as(u64, nh3) *% (base +% 4);
    }
    while (i < n) : (i += 1) {
        const ip = lookups[i];
        const e = tbl16[ip >> 16];
        const nh = if ((e & 0x80000000) != 0)
            tbl24[(@as(usize, e & 0x7FFFFFFF) << 8) | ((ip >> 8) & 255)]
        else
            e;
        sum +%= nh;
        wsum +%= @as(u64, nh) *% (@as(u64, @intCast(i)) +% 1);
    }
    return wsum ^ (sum *% 1000003);
}

pub fn main() void {
    initHuffman();
    initHex();
    initGlob();
    initIpCidr();

    common.run("huffman_codec", "idiomatic", benchHuffmanIdiomatic, 15_000_000, 15);
    common.run("huffman_codec", "optimized", benchHuffmanOptimized, 15_000_000, 15);
    common.run("hex_codec", "idiomatic", benchHexIdiomatic, 15_000_000, 15);
    common.run("hex_codec", "optimized", benchHexOptimized, 15_000_000, 15);
    common.run("glob_match", "idiomatic", benchGlobIdiomatic, 15_000_000, 15);
    common.run("glob_match", "optimized", benchGlobOptimized, 15_000_000, 15);
    common.run("ip_cidr_match", "idiomatic", benchIpCidrIdiomatic, 15_000_000, 15);
    common.run("ip_cidr_match", "optimized", benchIpCidrOptimized, 15_000_000, 15);
}

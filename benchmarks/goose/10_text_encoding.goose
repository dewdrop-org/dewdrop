import std;
import os;
import bench_common;

// ============================================================================
// Suite 10: Compression, Hex Codecs, Wildcards & IP Routing
// 1. huffman_codec (128 KiB skewed 64-symbol canonical Huffman encode + decode)
// 2. hex_codec     (512 KiB hex encode + decode)
// 3. glob_match    (4,096 paths x 16 glob patterns)
// 4. ip_cidr_match (2,048 IPv4 /8../24 routes x 100,000 lookups)
// ============================================================================

let FNV_OFFSET: u64 = 14695981039346656037;
let FNV_PRIME: u64 = 1099511628211;

// ============================================================================
// 1. Canonical Huffman Codec (128 KiB, 64 symbols, code lengths 1..10 bits)
// ============================================================================
let HUFF_N = 131072;
let HUFF_SYMS = 64;
let HUFF_MAX_BITS: u32 = 10;
let HUFF_LUT_SIZE = 1024;
let HUFF_ENC_WORDS = 32768; // power-of-2 >= 20512 for checkfree masking
let HUFF_ENC_BYTES = 164096;

fn reverse_bits(v_in: u32, nbits: u32) -> u32 {
    var v = v_in;
    var r: u32 = 0;
    for i in nbits {
        r = (r << 1) | (v & 1);
        v >>= 1;
    }
    return r;
}

fn init_huffman(
    huff_in: u8[>..]&,
    huff_len: u32[64]&,
    huff_rev: u32[64]&,
    huff_lut: u32[1024]&,
    huff_left: i32[256]&,
    huff_right: i32[256]&,
    huff_sym: i32[256]&
) {
    for s in HUFF_SYMS {
        var l: u32 = 10;
        if s == 0 { l = 1; }
        else if s == 1 { l = 3; }
        else if s <= 3 { l = 4; }
        else if s <= 5 { l = 5; }
        else if s <= 9 { l = 6; }
        else if s <= 15 { l = 7; }
        else if s <= 21 { l = 8; }
        else if s <= 35 { l = 9; }
        huff_len[s] = l;
    }

    var code: u32 = 0;
    var prev_len: u32 = 0;
    for s in HUFF_SYMS {
        let l = huff_len[s];
        code <<= (l - prev_len);
        huff_rev[s] = reverse_bits(code, l);
        code += 1;
        prev_len = l;
    }

    for s in HUFF_SYMS {
        let l = huff_len[s];
        let rc: i64 = huff_rev[s];
        let entry: u32 = (s as! u32) | (l << 8);
        let reps: i64 = (1 as i64) << (HUFF_MAX_BITS - l);
        for hi in reps {
            huff_lut[rc | (hi << l)] = entry;
        }
    }

    for i in 256 {
        huff_left[i] = -1;
        huff_right[i] = -1;
        huff_sym[i] = -1;
    }
    var node_count: i32 = 1;
    for s in HUFF_SYMS {
        let l = huff_len[s];
        let rc = huff_rev[s];
        var cur: i64 = 0;
        for k in l {
            let bit = (rc >> k) & 1;
            var nxt = if bit == 0 { huff_left[cur] } else { huff_right[cur] };
            if nxt < 0 {
                nxt = node_count;
                node_count += 1;
                if bit == 0 { huff_left[cur] = nxt; }
                else { huff_right[cur] = nxt; }
            }
            cur = nxt;
        }
        huff_sym[cur] = s as! i32;
    }

    huff_in.resize(HUFF_N, 0);
    var state: u64 = 5871781006564002453; // 0x517CC1B727220A95
    for i in HUFF_N {
        let r = splitmix64_next(state);
        let u = (r & 1023) as! u32;
        let p = (r >> 10) as! u32;
        var sym: u32 = 0;
        if u < 512 { sym = 0; }
        else if u < 640 { sym = 1; }
        else if u < 768 { sym = 2 + (p & 1); }
        else if u < 832 { sym = 4 + (p & 1); }
        else if u < 896 { sym = 6 + (p & 3); }
        else if u < 944 { sym = 10 + (p % 6); }
        else if u < 968 { sym = 16 + (p % 6); }
        else if u < 996 { sym = 22 + (p % 14); }
        else { sym = 36 + (p % 28); }
        huff_in[i] = sym as! u8;
    }
}

fn bench_huffman_idiomatic(
    huff_in: const u8[:],
    huff_len: const u32[64]&,
    huff_rev: const u32[64]&,
    huff_left: const i32[256]&,
    huff_right: const i32[256]&,
    huff_sym: const i32[256]&,
    enc: u8[:],
    dec: u8[:]
) -> u64 {
    let n = huff_in.len;
    var bit_pos = 0;
    for i in n {
        let s: i64 = huff_in[i];
        let rc = huff_rev[s];
        let l: i64 = huff_len[s];
        for k in l {
            let byte_i = bit_pos >> 3;
            let bit_o = (bit_pos & 7) as! u32;
            if bit_o == 0 { enc[byte_i] = 0; }
            enc[byte_i] = enc[byte_i] | ((((rc >> (k as! u32)) & 1) << bit_o) as! u8);
            bit_pos += 1;
        }
    }
    let total_bits = bit_pos as! u64;

    var rpos = 0;
    for i in n {
        var node: i64 = 0;
        while huff_sym[node] < 0 {
            let bit = (enc[rpos >> 3] >> ((rpos & 7) as! u8)) & 1;
            rpos += 1;
            if bit == 0 { node = huff_left[node]; }
            else { node = huff_right[node]; }
        }
        dec[i] = huff_sym[node] as! u8;
    }

    var h = FNV_OFFSET;
    var i = 0;
    while i < n {
        let w: u32 = dec[i]
                   | ((dec[i + 1] as u32) << 8)
                   | ((dec[i + 2] as u32) << 16)
                   | ((dec[i + 3] as u32) << 24);
        h = (h ^ w) * FNV_PRIME;
        i += 4;
    }
    return (total_bits * 1000003) ^ h;
}

checkfree fn bench_huffman_optimized(
    huff_in: const u8[:],
    huff_len: const u32[64]&,
    huff_rev: const u32[64]&,
    huff_lut: const u32[1024]&,
    enc: u64[:],
    dec_u32: u32[:]
) -> u64 {
    let n = huff_in.len;
    let n4 = n >> 2;
    if enc.len < 32768 || dec_u32.len < n4 { return 0; }

    var bitbuf: u64 = 0;
    var bits: u64 = 0;
    var wi: i64 = 0;
    for i in n {
        let s: i64 = huff_in[i] & 63;
        let rc: u64 = huff_rev[s];
        let l: u64 = huff_len[s];
        bitbuf |= rc << bits;
        let nb = bits + l;
        if nb >= 64 {
            enc[wi & 32767] = bitbuf;
            wi += 1;
            bitbuf = rc >> (64 - bits);
            bits = nb - 64;
        } else {
            bits = nb;
        }
    }
    let total_bits = ((wi as! u64) * 64) + bits;
    enc[wi & 32767] = bitbuf;
    enc[(wi + 1) & 32767] = 0;
    enc[(wi + 2) & 32767] = 0;

    var bit_pos: i64 = 0;
    for di in n4 {
        let widx = bit_pos >> 6;
        let bo = (bit_pos & 63) as! u64;
        let lo = enc[widx & 32767];
        let hi = enc[(widx + 1) & 32767];
        var w = (lo >> bo) | ((hi << (63 - bo)) << 1);

        let e0 = huff_lut[(w & 1023) as! i64];
        let l0: u64 = e0 >> 8;
        w >>= l0;

        let e1 = huff_lut[(w & 1023) as! i64];
        let l1: u64 = e1 >> 8;
        w >>= l1;

        let e2 = huff_lut[(w & 1023) as! i64];
        let l2: u64 = e2 >> 8;
        w >>= l2;

        let e3 = huff_lut[(w & 1023) as! i64];
        let l3: u64 = e3 >> 8;

        bit_pos += (l0 + l1 + l2 + l3) as! i64;
        dec_u32[di] = (e0 & 255)
                    | ((e1 & 255) << 8)
                    | ((e2 & 255) << 16)
                    | ((e3 & 255) << 24);
    }

    var h = FNV_OFFSET;
    for k in n4 {
        h = (h ^ dec_u32[k]) * FNV_PRIME;
    }
    return (total_bits * 1000003) ^ h;
}

// ============================================================================
// 2. Hexadecimal Codec (512 KiB encode + decode)
// ============================================================================
let HEX_N = 524288;
let HEX_ENC_N = 1048576;
let HEX_WORDS = 65536;

fn init_hex(
    hex_in: u8[>..]&,
    hex_in_u64: u64[>..]&,
    hex_alpha: u8[16]&,
    enc_lut: u32[256]&,
    dec_hi: u32[256]&,
    dec_lo: u32[256]&
) {
    let alpha_str = "0123456789abcdef";
    for i in 16 { hex_alpha[i] = alpha_str[i]; }

    hex_in.resize(HEX_N, 0);
    hex_in_u64.resize(HEX_WORDS, 0);
    var state: u64 = 11562461410679940143; // 0xA0761D6478BD642F
    for wi in HEX_WORDS {
        let r = splitmix64_next(state);
        hex_in_u64[wi] = r;
        let base = wi * 8;
        for k in 8 {
            hex_in[base + k] = ((r >> ((k * 8) as! u64)) & 255) as! u8;
        }
    }

    for b in 256 {
        enc_lut[b] = hex_alpha[b >> 4] | ((hex_alpha[b & 15] as u32) << 8);
        dec_hi[b] = 0;
        dec_lo[b] = 0;
    }
    for c in 10 {
        let cv = c as! u32;
        dec_lo[48 + c] = cv;
        dec_hi[48 + c] = cv << 4;
    }
    for c in 6 {
        let cv = (10 + c) as! u32;
        dec_lo[97 + c] = cv;
        dec_hi[97 + c] = cv << 4;
        dec_lo[65 + c] = cv;
        dec_hi[65 + c] = cv << 4;
    }
}

fn hex_val(c: u8) -> u8 {
    if c >= 48 && c <= 57 { return c - 48; }
    if c >= 97 && c <= 102 { return c - 97 + 10; }
    if c >= 65 && c <= 70 { return c - 65 + 10; }
    return 0;
}

fn bench_hex_idiomatic(
    hex_in: const u8[:],
    hex_alpha: const u8[16]&,
    enc: u8[:],
    dec: u8[:]
) -> u64 {
    let n = hex_in.len;
    for i in n {
        let b: i64 = hex_in[i];
        enc[i * 2] = hex_alpha[b >> 4];
        enc[i * 2 + 1] = hex_alpha[b & 15];
    }
    for i in n {
        let hi = hex_val(enc[i * 2]);
        let lo = hex_val(enc[i * 2 + 1]);
        dec[i] = (hi << 4) | lo;
    }

    var esum: u64 = 0;
    var exor: u64 = 0;
    let enw = (n * 2) / 8;
    for k in enw {
        let i = k * 8;
        let w: u64 = enc[i]
                   | ((enc[i + 1] as u64) << 8)
                   | ((enc[i + 2] as u64) << 16)
                   | ((enc[i + 3] as u64) << 24)
                   | ((enc[i + 4] as u64) << 32)
                   | ((enc[i + 5] as u64) << 40)
                   | ((enc[i + 6] as u64) << 48)
                   | ((enc[i + 7] as u64) << 56);
        let idx = (k as! u64) + 1;
        esum += w * idx;
        exor ^= w ^ idx;
    }
    var dsum: u64 = 0;
    var dxor: u64 = 0;
    let nw = n / 8;
    for k in nw {
        let i = k * 8;
        let w: u64 = dec[i]
                   | ((dec[i + 1] as u64) << 8)
                   | ((dec[i + 2] as u64) << 16)
                   | ((dec[i + 3] as u64) << 24)
                   | ((dec[i + 4] as u64) << 32)
                   | ((dec[i + 5] as u64) << 40)
                   | ((dec[i + 6] as u64) << 48)
                   | ((dec[i + 7] as u64) << 56);
        let idx = (k as! u64) + 1;
        dsum += w * idx;
        dxor ^= w ^ idx;
    }
    return (esum ^ exor) ^ ((dsum ^ dxor) * 1000003);
}

checkfree fn bench_hex_optimized(
    in_u64: const u64[:],
    enc_lut: const u32[256]&,
    dec_hi: const u32[256]&,
    dec_lo: const u32[256]&,
    enc_u64: u64[:],
    dec_u64: u64[:]
) -> u64 {
    let nw = in_u64.len;
    let enw = nw * 2;
    if enc_u64.len < enw || dec_u64.len < nw { return 0; }

    for wi in nw {
        let w = in_u64[wi];
        let o0: u64 = enc_lut[(w & 255) as! i64]
                    | ((enc_lut[((w >> 8) & 255) as! i64] as u64) << 16)
                    | ((enc_lut[((w >> 16) & 255) as! i64] as u64) << 32)
                    | ((enc_lut[((w >> 24) & 255) as! i64] as u64) << 48);
        let o1: u64 = enc_lut[((w >> 32) & 255) as! i64]
                    | ((enc_lut[((w >> 40) & 255) as! i64] as u64) << 16)
                    | ((enc_lut[((w >> 48) & 255) as! i64] as u64) << 32)
                    | ((enc_lut[((w >> 56) & 255) as! i64] as u64) << 48);
        enc_u64[wi * 2] = o0;
        enc_u64[wi * 2 + 1] = o1;
    }

    for wi in nw {
        let e0 = enc_u64[wi * 2];
        let e1 = enc_u64[wi * 2 + 1];
        let b0: u64 = dec_hi[(e0 & 255) as! i64] | dec_lo[((e0 >> 8) & 255) as! i64];
        let b1: u64 = dec_hi[((e0 >> 16) & 255) as! i64] | dec_lo[((e0 >> 24) & 255) as! i64];
        let b2: u64 = dec_hi[((e0 >> 32) & 255) as! i64] | dec_lo[((e0 >> 40) & 255) as! i64];
        let b3: u64 = dec_hi[((e0 >> 48) & 255) as! i64] | dec_lo[((e0 >> 56) & 255) as! i64];
        let b4: u64 = dec_hi[(e1 & 255) as! i64] | dec_lo[((e1 >> 8) & 255) as! i64];
        let b5: u64 = dec_hi[((e1 >> 16) & 255) as! i64] | dec_lo[((e1 >> 24) & 255) as! i64];
        let b6: u64 = dec_hi[((e1 >> 32) & 255) as! i64] | dec_lo[((e1 >> 40) & 255) as! i64];
        let b7: u64 = dec_hi[((e1 >> 48) & 255) as! i64] | dec_lo[((e1 >> 56) & 255) as! i64];
        dec_u64[wi] = b0 | (b1 << 8) | (b2 << 16) | (b3 << 24)
                    | (b4 << 32) | (b5 << 40) | (b6 << 48) | (b7 << 56);
    }

    var esum: u64 = 0;
    var exor: u64 = 0;
    for k in enw {
        let w = enc_u64[k];
        let idx = (k as! u64) + 1;
        esum += w * idx;
        exor ^= w ^ idx;
    }
    var dsum: u64 = 0;
    var dxor: u64 = 0;
    for k in nw {
        let w = dec_u64[k];
        let idx = (k as! u64) + 1;
        dsum += w * idx;
        dxor ^= w ^ idx;
    }
    return (esum ^ exor) ^ ((dsum ^ dxor) * 1000003);
}

// ============================================================================
// 3. Glob Wildcard Matching (4,096 file paths x 16 patterns)
// ============================================================================
let GLOB_N_PATHS = 4096;
let GLOB_N_PATS = 16;

fn push_str(out: u8[>..]&, s: const u8[:]) {
    for i in s.len { out.push(s[i]); }
}

fn push_root(out: u8[>..]&, idx: i64) {
    if idx == 0 { push_str(out, "src"); }
    else if idx == 1 { push_str(out, "lib"); }
    else if idx == 2 { push_str(out, "pkg"); }
    else if idx == 3 { push_str(out, "app"); }
    else if idx == 4 { push_str(out, "bin"); }
    else if idx == 5 { push_str(out, "opt"); }
    else if idx == 6 { push_str(out, "var"); }
    else { push_str(out, "usr"); }
}

fn push_pkg(out: u8[>..]&, idx: i64) {
    if idx == 0 { push_str(out, "compiler"); }
    else if idx == 1 { push_str(out, "runtime"); }
    else if idx == 2 { push_str(out, "network"); }
    else if idx == 3 { push_str(out, "storage"); }
    else if idx == 4 { push_str(out, "metrics"); }
    else if idx == 5 { push_str(out, "planner"); }
    else if idx == 6 { push_str(out, "encoder"); }
    else { push_str(out, "service"); }
}

fn push_sub(out: u8[>..]&, idx: i64) {
    if idx == 0 { push_str(out, "internal"); }
    else if idx == 1 { push_str(out, "frontend"); }
    else if idx == 2 { push_str(out, "handlers"); }
    else if idx == 3 { push_str(out, "adapters"); }
    else if idx == 4 { push_str(out, "pipeline"); }
    else if idx == 5 { push_str(out, "backends"); }
    else if idx == 6 { push_str(out, "fixtures"); }
    else { push_str(out, "protocol"); }
}

fn push_tier(out: u8[>..]&, idx: i64) {
    if idx == 0 { push_str(out, "v1"); }
    else if idx == 1 { push_str(out, "v2"); }
    else if idx == 2 { push_str(out, "test"); }
    else if idx == 3 { push_str(out, "impl"); }
    else if idx == 4 { push_str(out, "core"); }
    else if idx == 5 { push_str(out, "fast"); }
    else if idx == 6 { push_str(out, "safe"); }
    else { push_str(out, "util"); }
}

fn push_mod(out: u8[>..]&, idx: i64) {
    if idx == 0 { push_str(out, "parser"); }
    else if idx == 1 { push_str(out, "lexer"); }
    else if idx == 2 { push_str(out, "router"); }
    else if idx == 3 { push_str(out, "socket"); }
    else if idx == 4 { push_str(out, "buffer"); }
    else if idx == 5 { push_str(out, "stream"); }
    else if idx == 6 { push_str(out, "cipher"); }
    else if idx == 7 { push_str(out, "huffman"); }
    else if idx == 8 { push_str(out, "matcher"); }
    else if idx == 9 { push_str(out, "decoder"); }
    else if idx == 10 { push_str(out, "planner"); }
    else if idx == 11 { push_str(out, "scanner"); }
    else if idx == 12 { push_str(out, "checker"); }
    else if idx == 13 { push_str(out, "emitter"); }
    else if idx == 14 { push_str(out, "builder"); }
    else { push_str(out, "session"); }
}

fn push_ext(out: u8[>..]&, idx: i64) {
    if idx == 0 { push_str(out, "dew"); }
    else if idx == 1 { push_str(out, "zig"); }
    else if idx == 2 { push_str(out, "rs"); }
    else if idx == 3 { push_str(out, "c"); }
    else if idx == 4 { push_str(out, "h"); }
    else if idx == 5 { push_str(out, "json"); }
    else if idx == 6 { push_str(out, "toml"); }
    else { push_str(out, "wasm"); }
}

fn add_pat(
    pats_buf: u8[>..]&,
    pat_off: i64[16]&,
    pat_len: i64[16]&,
    pat_pfx: i64[16]&,
    idx: i64,
    s: const u8[:]
) {
    let off = pats_buf.len;
    pat_off[idx] = off;
    push_str(pats_buf, s);
    let plen = pats_buf.len - off;
    pat_len[idx] = plen;
    var pfx = 0;
    while pfx < plen && pats_buf[off + pfx] != 42 && pats_buf[off + pfx] != 63 {
        pfx += 1;
    }
    pat_pfx[idx] = pfx;
}

fn init_glob(
    paths_buf: u8[>..]&,
    path_off: i64[>..]&,
    path_len: i64[>..]&,
    pats_buf: u8[>..]&,
    pat_off: i64[16]&,
    pat_len: i64[16]&,
    pat_pfx: i64[16]&
) {
    path_off.resize(GLOB_N_PATHS, 0);
    path_len.resize(GLOB_N_PATHS, 0);
    var state: u64 = 2685821657736338717; // 0x2545F4914F6CDD1D
    for i in GLOB_N_PATHS {
        let r1 = splitmix64_next(state);
        let r2 = splitmix64_next(state);
        let off = paths_buf.len;
        path_off[i] = off;
        push_root(paths_buf, (r1 & 7) as! i64);
        paths_buf.push(47);
        push_pkg(paths_buf, ((r1 >> 3) & 7) as! i64);
        paths_buf.push(47);
        push_sub(paths_buf, ((r1 >> 6) & 7) as! i64);
        paths_buf.push(47);
        push_tier(paths_buf, ((r1 >> 9) & 7) as! i64);
        paths_buf.push(47);
        push_mod(paths_buf, ((r1 >> 12) & 15) as! i64);
        paths_buf.push(95);
        let id = (r2 % 10000) as! i64;
        paths_buf.push((48 + ((id / 1000) % 10)) as! u8);
        paths_buf.push((48 + ((id / 100) % 10)) as! u8);
        paths_buf.push((48 + ((id / 10) % 10)) as! u8);
        paths_buf.push((48 + (id % 10)) as! u8);
        paths_buf.push(95);
        push_mod(paths_buf, ((r1 >> 16) & 15) as! i64);
        paths_buf.push(46);
        push_ext(paths_buf, ((r1 >> 20) & 7) as! i64);
        path_len[i] = paths_buf.len - off;
    }

    add_pat(pats_buf, pat_off, pat_len, pat_pfx, 0, "src/compiler/*/parser_*.dew");
    add_pat(pats_buf, pat_off, pat_len, pat_pfx, 1, "lib/runtime/internal/v?/buffer_*_stream.rs");
    add_pat(pats_buf, pat_off, pat_len, pat_pfx, 2, "*/network/*/*_0???_*.c");
    add_pat(pats_buf, pat_off, pat_len, pat_pfx, 3, "pkg/*/handlers/core/*encoder*.json");
    add_pat(pats_buf, pat_off, pat_len, pat_pfx, 4, "app/service/frontend/fast/router_????_*.zig");
    add_pat(pats_buf, pat_off, pat_len, pat_pfx, 5, "*.wasm");
    add_pat(pats_buf, pat_off, pat_len, pat_pfx, 6, "src/*/*/*/lexer_*_*.dew");
    add_pat(pats_buf, pat_off, pat_len, pat_pfx, 7, "???/storage/adapters/*/socket_*_buffer.?");
    add_pat(pats_buf, pat_off, pat_len, pat_pfx, 8, "opt/metrics/pipeline/safe/*_12*_*.toml");
    add_pat(pats_buf, pat_off, pat_len, pat_pfx, 9, "*/*/*/*/*huffman*.*");
    add_pat(pats_buf, pat_off, pat_len, pat_pfx, 10, "usr/planner/backends/util/matcher_????_checker.h");
    add_pat(pats_buf, pat_off, pat_len, pat_pfx, 11, "var/encoder/fixtures/test/*decoder*_*.*");
    add_pat(pats_buf, pat_off, pat_len, pat_pfx, 12, "*/compiler/frontend/*/*_??0?_*.dew");
    add_pat(pats_buf, pat_off, pat_len, pat_pfx, 13, "lib/*/pipeline/*/*scanner*.rs");
    add_pat(pats_buf, pat_off, pat_len, pat_pfx, 14, "bin/network/*/impl/*_*_*.c");
    add_pat(pats_buf, pat_off, pat_len, pat_pfx, 15, "*/*/*/*/*_00*_*.*");
}

fn glob_dp_match(
    paths_buf: const u8[:], soff: i64, slen: i64,
    pats_buf: const u8[:], poff: i64, plen: i64
) -> bool {
    var prev: u8[64] = [0; 64];
    var curr: u8[64] = [0; 64];
    prev[0] = 1;
    for j in 1..(plen + 1) {
        if pats_buf[poff + j - 1] == 42 { prev[j] = prev[j - 1]; }
        else { prev[j] = 0; }
    }
    for i in slen {
        let sc = paths_buf[soff + i];
        curr[0] = 0;
        for j in 1..(plen + 1) {
            let pc = pats_buf[poff + j - 1];
            if pc == 42 {
                curr[j] = prev[j] | curr[j - 1];
            } else if pc == 63 || pc == sc {
                curr[j] = prev[j - 1];
            } else {
                curr[j] = 0;
            }
        }
        for j in 0..(plen + 1) {
            prev[j] = curr[j];
        }
    }
    return prev[plen] != 0;
}

checkfree inline fn glob_two_ptr_match(s: const u8[:], p: const u8[:], pfx_len: i64) -> bool {
    let slen = s.len;
    let plen = p.len;
    if pfx_len < 0 || pfx_len > plen { return false; }
    if pfx_len > 0 {
        if slen < pfx_len || s[0] != p[0] { return false; }
        var k = 1;
        while k < pfx_len {
            if s[k] != p[k] { return false; }
            k += 1;
        }
    }
    var si = pfx_len;
    var pi = pfx_len;
    var star_p: i64 = -1;
    var star_s: i64 = 0;
    while si >= 0 && si < slen {
        if pi >= 0 && pi < plen && (p[pi] == 63 || p[pi] == s[si]) {
            si += 1;
            pi += 1;
        } else if pi >= 0 && pi < plen && p[pi] == 42 {
            star_p = pi;
            star_s = si;
            pi += 1;
        } else if star_p >= 0 {
            pi = star_p + 1;
            star_s += 1;
            si = star_s;
        } else {
            return false;
        }
    }
    while pi >= 0 && pi < plen && p[pi] == 42 {
        pi += 1;
    }
    return pi == plen;
}

fn bench_glob_idiomatic(
    paths_buf: const u8[:], path_off: const i64[:], path_len: const i64[:],
    pats_buf: const u8[:], pat_off: const i64[16]&, pat_len: const i64[16]&
) -> u64 {
    let n_paths = path_off.len;
    var matched: u64 = 0;
    var whash: u64 = 0;
    for i in n_paths {
        let soff = path_off[i];
        let slen = path_len[i];
        for p in GLOB_N_PATS {
            if glob_dp_match(paths_buf, soff, slen, pats_buf, pat_off[p], pat_len[p]) {
                matched += 1;
                let id = (i as! u64) * 16 + (p as! u64) + 1;
                whash = (whash * 1315423911) ^ (id * 2654435761);
            }
        }
    }
    return (matched << 32) ^ whash;
}

fn bench_glob_optimized(
    paths_buf: const u8[:], path_off: const i64[:], path_len: const i64[:],
    pats_buf: const u8[:], pat_off: const i64[16]&, pat_len: const i64[16]&, pat_pfx: const i64[16]&
) -> u64 {
    let n_paths = path_off.len;
    var matched: u64 = 0;
    var whash: u64 = 0;
    for i in n_paths {
        let soff = path_off[i];
        let slen = path_len[i];
        let s = paths_buf[soff..(soff + slen)];
        for p in GLOB_N_PATS {
            let poff = pat_off[p];
            let plen = pat_len[p];
            if glob_two_ptr_match(s, pats_buf[poff..(poff + plen)], pat_pfx[p]) {
                matched += 1;
                let id = (i as! u64) * 16 + (p as! u64) + 1;
                whash = (whash * 1315423911) ^ (id * 2654435761);
            }
        }
    }
    return (matched << 32) ^ whash;
}

// ============================================================================
// 4. IPv4 CIDR Longest-Prefix Match (2,048 routes /8../24, 100,000 lookups)
// ============================================================================
let CIDR_N_ROUTES = 2048;
let CIDR_N_LOOKUPS = 100000;
let TRIE_MAX_NODES = 50000;
let DIR24_MAX_BLKS = 2048;

fn init_ip_cidr(
    lookups: u32[>..]&,
    trie_left: u32[>..]&,
    trie_right: u32[>..]&,
    trie_nh: u32[>..]&,
    tbl16: u32[>..]&,
    tbl24: u32[>..]&
) {
    var route_ip: u32[>..] = [];
    var route_len: u32[>..] = [];
    var route_nh: u32[>..] = [];
    route_ip.resize(CIDR_N_ROUTES, 0);
    route_len.resize(CIDR_N_ROUTES, 0);
    route_nh.resize(CIDR_N_ROUTES, 0);

    var state: u64 = 11400714819323198485; // 0x9E3779B97F4A7C15
    for i in CIDR_N_ROUTES {
        let r = splitmix64_next(state);
        var ip: u32 = 0;
        var plen: u32 = 8;
        if i < 32 {
            ip = ((((i as! u32) * 7 + 10) & 255) << 24);
            plen = 8;
        } else if i < 288 {
            var oct0: u32 = 0;
            if (r & 3) < 3 { oct0 = route_ip[((r >> 2) & 31) as! i64] >> 24; }
            else { oct0 = ((r >> 16) & 255) as! u32; }
            let oct1 = ((r >> 24) & 255) as! u32;
            ip = (oct0 << 24) | (oct1 << 16);
            plen = 12 + (((r >> 8) % 5) as! u32);
        } else {
            var top16: u32 = 0;
            if (r & 3) < 3 { top16 = route_ip[32 + (((r >> 2) & 255) as! i64)] >> 16; }
            else { top16 = ((r >> 16) & 65535) as! u32; }
            let oct2 = ((r >> 32) & 255) as! u32;
            ip = (top16 << 16) | (oct2 << 8);
            plen = 17 + (((r >> 40) & 7) as! u32);
        }
        let mask: u32 = (0xFFFFFFFF as u32) << (32 - plen);
        route_ip[i] = ip & mask;
        route_len[i] = plen;
        route_nh[i] = ((((i as! u32) * 37 + 1) & 32767) + 1);
    }

    lookups.resize(CIDR_N_LOOKUPS, 0);
    for i in CIDR_N_LOOKUPS {
        let r = splitmix64_next(state);
        let bucket = r & 15;
        if bucket < 12 {
            let idx = ((r >> 4) & 2047) as! i64;
            let host_mask: u32 = ((1 as u32) << (32 - route_len[idx])) - 1;
            lookups[i] = route_ip[idx] | (((r >> 16) as! u32) & host_mask);
        } else if bucket < 14 {
            let base = route_ip[((r >> 4) & 31) as! i64];
            lookups[i] = base | (((r >> 16) as! u32) & 0x00FFFFFF);
        } else {
            lookups[i] = (r >> 32) as! u32;
        }
    }

    trie_left.resize(TRIE_MAX_NODES, 0);
    trie_right.resize(TRIE_MAX_NODES, 0);
    trie_nh.resize(TRIE_MAX_NODES, 0);
    var trie_count: u32 = 1;
    for i in CIDR_N_ROUTES {
        let ip = route_ip[i];
        let plen: i64 = route_len[i];
        var cur: i64 = 0;
        for b in plen {
            let bit = (ip >> ((31 - b) as! u32)) & 1;
            var nxt = if bit == 0 { trie_left[cur] } else { trie_right[cur] };
            if nxt == 0 {
                nxt = trie_count;
                trie_count += 1;
                if bit == 0 { trie_left[cur] = nxt; }
                else { trie_right[cur] = nxt; }
            }
            cur = nxt;
        }
        trie_nh[cur] = route_nh[i];
    }

    tbl16.resize(65536, 0);
    tbl24.resize(DIR24_MAX_BLKS * 256, 0);
    var blk_count: u32 = 0;
    for plen in 8..17 {
        let span = 1 << (16 - plen);
        let plen_u = plen as! u32;
        for i in CIDR_N_ROUTES {
            if route_len[i] != plen_u { continue; }
            let start: i64 = route_ip[i] >> 16;
            let nh = route_nh[i];
            for k in span {
                tbl16[start + k] = nh;
            }
        }
    }
    for plen in 17..25 {
        let span = 1 << (24 - plen);
        let plen_u = plen as! u32;
        for i in CIDR_N_ROUTES {
            if route_len[i] != plen_u { continue; }
            let top16: i64 = route_ip[i] >> 16;
            let entry = tbl16[top16];
            var blk_idx: i64 = 0;
            if (entry & 0x80000000) == 0 {
                let bi = blk_count;
                blk_count += 1;
                blk_idx = bi;
                let base = blk_idx << 8;
                for c in 256 {
                    tbl24[base + c] = entry;
                }
                tbl16[top16] = 0x80000000 | bi;
            } else {
                blk_idx = entry & 0x7FFFFFFF;
            }
            let base = blk_idx << 8;
            let start: i64 = (route_ip[i] >> 8) & 255;
            let nh = route_nh[i];
            for k in span {
                tbl24[base + start + k] = nh;
            }
        }
    }
}

fn bench_ip_cidr_idiomatic(
    lookups: const u32[:],
    trie_left: const u32[:],
    trie_right: const u32[:],
    trie_nh: const u32[:]
) -> u64 {
    let n = lookups.len;
    var sum: u64 = 0;
    var wsum: u64 = 0;
    for i in n {
        let ip = lookups[i];
        var cur: i64 = 0;
        var best: u32 = 0;
        for step in 32 {
            let bit = (ip >> ((31 - step) as! u32)) & 1;
            let nxt = if bit == 0 { trie_left[cur] } else { trie_right[cur] };
            if nxt == 0 { break; }
            cur = nxt;
            let nh = trie_nh[cur];
            if nh != 0 { best = nh; }
        }
        sum += best;
        wsum += best * ((i as! u64) + 1);
    }
    return wsum ^ (sum * 1000003);
}

checkfree fn bench_ip_cidr_optimized(
    lookups: const u32[:],
    tbl16: const u32[:],
    tbl24: const u32[:]
) -> u64 {
    let n = lookups.len;
    if tbl16.len < 65536 || tbl24.len < 524288 { return 0; }
    var sum: u64 = 0;
    var wsum: u64 = 0;
    var i = 0;
    while i + 4 <= n {
        let ip0 = lookups[i];
        let ip1 = lookups[i + 1];
        let ip2 = lookups[i + 2];
        let ip3 = lookups[i + 3];

        let e0 = tbl16[(ip0 >> 16) & 65535];
        let nh0: u64 = if (e0 & 0x80000000) != 0 {
            tbl24[(((e0 & 2047) << 8) | ((ip0 >> 8) & 255)) & 524287]
        } else { e0 };

        let e1 = tbl16[(ip1 >> 16) & 65535];
        let nh1: u64 = if (e1 & 0x80000000) != 0 {
            tbl24[(((e1 & 2047) << 8) | ((ip1 >> 8) & 255)) & 524287]
        } else { e1 };

        let e2 = tbl16[(ip2 >> 16) & 65535];
        let nh2: u64 = if (e2 & 0x80000000) != 0 {
            tbl24[(((e2 & 2047) << 8) | ((ip2 >> 8) & 255)) & 524287]
        } else { e2 };

        let e3 = tbl16[(ip3 >> 16) & 65535];
        let nh3: u64 = if (e3 & 0x80000000) != 0 {
            tbl24[(((e3 & 2047) << 8) | ((ip3 >> 8) & 255)) & 524287]
        } else { e3 };

        let base = i as! u64;
        sum += nh0 + nh1 + nh2 + nh3;
        wsum += nh0 * (base + 1)
              + nh1 * (base + 2)
              + nh2 * (base + 3)
              + nh3 * (base + 4);
        i += 4;
    }
    while i < n {
        let ip = lookups[i];
        let e = tbl16[(ip >> 16) & 65535];
        let nh: u64 = if (e & 0x80000000) != 0 {
            tbl24[(((e & 2047) << 8) | ((ip >> 8) & 255)) & 524287]
        } else { e };
        sum += nh;
        wsum += nh * ((i as! u64) + 1);
        i += 1;
    }
    return wsum ^ (sum * 1000003);
}

// ============================================================================
// Per-benchmark runners (1 calibration + 2 extra warmups, 15 samples, 15ms)
// ============================================================================
fn run_huff(
    variant: const u8[:], is_opt: bool,
    huff_in: const u8[:], huff_len: const u32[64]&, huff_rev: const u32[64]&,
    huff_lut: const u32[1024]&, huff_left: const i32[256]&, huff_right: const i32[256]&,
    huff_sym: const i32[256]&, enc_b: u8[:], enc_w: u64[:], dec_b: u8[:], dec_u32: u32[:]
) {
    let min_ns: i64 = 15000000;
    let start0 = clock_ns();
    var chk: u64 = if !is_opt {
        bench_huffman_idiomatic(huff_in, huff_len, huff_rev, huff_left, huff_right, huff_sym, enc_b, dec_b)
    } else {
        bench_huffman_optimized(huff_in, huff_len, huff_rev, huff_lut, enc_w, dec_u32)
    };
    chk = bench_black_box(chk);
    var dt = clock_ns() - start0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }

    for w in 2 {
        chk = if !is_opt {
            bench_huffman_idiomatic(huff_in, huff_len, huff_rev, huff_left, huff_right, huff_sym, enc_b, dec_b)
        } else {
            bench_huffman_optimized(huff_in, huff_len, huff_rev, huff_lut, enc_w, dec_u32)
        };
        chk = bench_black_box(chk);
    }

    var samples: u64[>..] = [];
    for s in 15 {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            acc = if !is_opt {
                bench_huffman_idiomatic(huff_in, huff_len, huff_rev, huff_left, huff_right, huff_sym, enc_b, dec_b)
            } else {
                bench_huffman_optimized(huff_in, huff_len, huff_rev, huff_lut, enc_w, dec_u32)
            };
            acc = bench_black_box(acc);
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report("huffman_codec", variant, chk, batch, samples);
}

fn run_hex(
    variant: const u8[:], is_opt: bool,
    hex_in: const u8[:], hex_in_u64: const u64[:], hex_alpha: const u8[16]&,
    enc_lut: const u32[256]&, dec_hi: const u32[256]&, dec_lo: const u32[256]&,
    enc_b: u8[:], dec_b: u8[:], enc_u64: u64[:], dec_u64: u64[:]
) {
    let min_ns: i64 = 15000000;
    let start0 = clock_ns();
    var chk: u64 = if !is_opt {
        bench_hex_idiomatic(hex_in, hex_alpha, enc_b, dec_b)
    } else {
        bench_hex_optimized(hex_in_u64, enc_lut, dec_hi, dec_lo, enc_u64, dec_u64)
    };
    chk = bench_black_box(chk);
    var dt = clock_ns() - start0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }

    for w in 2 {
        chk = if !is_opt {
            bench_hex_idiomatic(hex_in, hex_alpha, enc_b, dec_b)
        } else {
            bench_hex_optimized(hex_in_u64, enc_lut, dec_hi, dec_lo, enc_u64, dec_u64)
        };
        chk = bench_black_box(chk);
    }

    var samples: u64[>..] = [];
    for s in 15 {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            acc = if !is_opt {
                bench_hex_idiomatic(hex_in, hex_alpha, enc_b, dec_b)
            } else {
                bench_hex_optimized(hex_in_u64, enc_lut, dec_hi, dec_lo, enc_u64, dec_u64)
            };
            acc = bench_black_box(acc);
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report("hex_codec", variant, chk, batch, samples);
}

fn run_glob(
    variant: const u8[:], is_opt: bool,
    paths_buf: const u8[:], path_off: const i64[:], path_len: const i64[:],
    pats_buf: const u8[:], pat_off: const i64[16]&, pat_len: const i64[16]&, pat_pfx: const i64[16]&
) {
    let min_ns: i64 = 15000000;
    let start0 = clock_ns();
    var chk: u64 = if !is_opt {
        bench_glob_idiomatic(paths_buf, path_off, path_len, pats_buf, pat_off, pat_len)
    } else {
        bench_glob_optimized(paths_buf, path_off, path_len, pats_buf, pat_off, pat_len, pat_pfx)
    };
    chk = bench_black_box(chk);
    var dt = clock_ns() - start0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }

    for w in 2 {
        chk = if !is_opt {
            bench_glob_idiomatic(paths_buf, path_off, path_len, pats_buf, pat_off, pat_len)
        } else {
            bench_glob_optimized(paths_buf, path_off, path_len, pats_buf, pat_off, pat_len, pat_pfx)
        };
        chk = bench_black_box(chk);
    }

    var samples: u64[>..] = [];
    for s in 15 {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            acc = if !is_opt {
                bench_glob_idiomatic(paths_buf, path_off, path_len, pats_buf, pat_off, pat_len)
            } else {
                bench_glob_optimized(paths_buf, path_off, path_len, pats_buf, pat_off, pat_len, pat_pfx)
            };
            acc = bench_black_box(acc);
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report("glob_match", variant, chk, batch, samples);
}

fn run_cidr(
    variant: const u8[:], is_opt: bool,
    lookups: const u32[:], trie_left: const u32[:], trie_right: const u32[:],
    trie_nh: const u32[:], tbl16: const u32[:], tbl24: const u32[:]
) {
    let min_ns: i64 = 15000000;
    let start0 = clock_ns();
    var chk: u64 = if !is_opt {
        bench_ip_cidr_idiomatic(lookups, trie_left, trie_right, trie_nh)
    } else {
        bench_ip_cidr_optimized(lookups, tbl16, tbl24)
    };
    chk = bench_black_box(chk);
    var dt = clock_ns() - start0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }

    for w in 2 {
        chk = if !is_opt {
            bench_ip_cidr_idiomatic(lookups, trie_left, trie_right, trie_nh)
        } else {
            bench_ip_cidr_optimized(lookups, tbl16, tbl24)
        };
        chk = bench_black_box(chk);
    }

    var samples: u64[>..] = [];
    for s in 15 {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            acc = if !is_opt {
                bench_ip_cidr_idiomatic(lookups, trie_left, trie_right, trie_nh)
            } else {
                bench_ip_cidr_optimized(lookups, tbl16, tbl24)
            };
            acc = bench_black_box(acc);
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report("ip_cidr_match", variant, chk, batch, samples);
}

fn main() {
    // 1. Huffman setup
    var huff_in: u8[>..] = [];
    var huff_len: u32[64] = [0; 64];
    var huff_rev: u32[64] = [0; 64];
    var huff_lut: u32[1024] = [0; 1024];
    var huff_left: i32[256] = [0; 256];
    var huff_right: i32[256] = [0; 256];
    var huff_sym: i32[256] = [0; 256];
    init_huffman(huff_in, huff_len, huff_rev, huff_lut, huff_left, huff_right, huff_sym);
    var huff_enc_b: u8[>..] = [];
    huff_enc_b.resize(HUFF_ENC_BYTES, 0);
    var huff_enc_w: u64[>..] = [];
    huff_enc_w.resize(HUFF_ENC_WORDS, 0);
    var huff_dec_b: u8[>..] = [];
    huff_dec_b.resize(HUFF_N, 0);
    var huff_dec_u32: u32[>..] = [];
    huff_dec_u32.resize(HUFF_N / 4, 0);

    // 2. Hex setup
    var hex_in: u8[>..] = [];
    var hex_in_u64: u64[>..] = [];
    var hex_alpha: u8[16] = [0; 16];
    var hex_enc_lut: u32[256] = [0; 256];
    var hex_dec_hi: u32[256] = [0; 256];
    var hex_dec_lo: u32[256] = [0; 256];
    init_hex(hex_in, hex_in_u64, hex_alpha, hex_enc_lut, hex_dec_hi, hex_dec_lo);
    var hex_enc_b: u8[>..] = [];
    hex_enc_b.resize(HEX_ENC_N, 0);
    var hex_dec_b: u8[>..] = [];
    hex_dec_b.resize(HEX_N, 0);
    var hex_enc_u64: u64[>..] = [];
    hex_enc_u64.resize(HEX_WORDS * 2, 0);
    var hex_dec_u64: u64[>..] = [];
    hex_dec_u64.resize(HEX_WORDS, 0);

    // 3. Glob setup
    var paths_buf: u8[>..] = [];
    var path_off: i64[>..] = [];
    var path_len: i64[>..] = [];
    var pats_buf: u8[>..] = [];
    var pat_off: i64[16] = [0; 16];
    var pat_len: i64[16] = [0; 16];
    var pat_pfx: i64[16] = [0; 16];
    init_glob(paths_buf, path_off, path_len, pats_buf, pat_off, pat_len, pat_pfx);

    // 4. IP CIDR setup
    var lookups: u32[>..] = [];
    var trie_left: u32[>..] = [];
    var trie_right: u32[>..] = [];
    var trie_nh: u32[>..] = [];
    var tbl16: u32[>..] = [];
    var tbl24: u32[>..] = [];
    init_ip_cidr(lookups, trie_left, trie_right, trie_nh, tbl16, tbl24);

    run_huff("idiomatic", false, huff_in, huff_len, huff_rev, huff_lut, huff_left, huff_right, huff_sym, huff_enc_b, huff_enc_w, huff_dec_b, huff_dec_u32);
    run_huff("optimized", true,  huff_in, huff_len, huff_rev, huff_lut, huff_left, huff_right, huff_sym, huff_enc_b, huff_enc_w, huff_dec_b, huff_dec_u32);
    run_hex("idiomatic", false, hex_in, hex_in_u64, hex_alpha, hex_enc_lut, hex_dec_hi, hex_dec_lo, hex_enc_b, hex_dec_b, hex_enc_u64, hex_dec_u64);
    run_hex("optimized", true,  hex_in, hex_in_u64, hex_alpha, hex_enc_lut, hex_dec_hi, hex_dec_lo, hex_enc_b, hex_dec_b, hex_enc_u64, hex_dec_u64);
    run_glob("idiomatic", false, paths_buf, path_off, path_len, pats_buf, pat_off, pat_len, pat_pfx);
    run_glob("optimized", true,  paths_buf, path_off, path_len, pats_buf, pat_off, pat_len, pat_pfx);
    run_cidr("idiomatic", false, lookups, trie_left, trie_right, trie_nh, tbl16, tbl24);
    run_cidr("optimized", true,  lookups, trie_left, trie_right, trie_nh, tbl16, tbl24);
}

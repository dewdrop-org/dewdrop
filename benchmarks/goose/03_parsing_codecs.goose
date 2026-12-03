import std;
import os;
import base64;
import bench_common;

// ============================================================================
// 1. JSON Parsing (Idiomatic Scanner vs SWAR 8-byte Structural Scanner)
// ============================================================================
fn build_json_dataset(out: u8[>..]&) {
    out.push('[');
    for i in 1000 {
        if i > 0 { out.push(','); }
        let act = if (i & 1) == 0 { "true" } else { "false" };
        format(out, "{\"id\":", i * 17 + 3, ",\"name\":\"user_", i, "_\\\"ok\\\"\",\"active\":", act,
               ",\"score\":", i % 100, ".", i % 10, ",\"tags\":[", i, ",", i + 1, ",", i + 2,
               "],\"meta\":{\"k\":", i % 7, ",\"nil\":null}}");
    }
    out.push(']');
}

checkfree inline fn json_tok_hash(chk: u64, kind: u64, start: u64, end: u64) -> u64 {
    return chk * 1315423911 + kind * 1000003 + start * 31 + end;
}

fn bench_json_idiomatic(buf: const u8[:]) -> u64 {
    let n = buf.len;
    var chk: u64 = 0;
    var i = 0;
    while i < n {
        let c = buf[i];
        if c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == ':' || c == ',' {
            i += 1;
            continue;
        }
        let start = i as! u64;
        var kind: u64 = 0;
        if c == '{' { kind = 1; i += 1; }
        else if c == '}' { kind = 2; i += 1; }
        else if c == '[' { kind = 3; i += 1; }
        else if c == ']' { kind = 4; i += 1; }
        else if c == '"' {
            kind = 5;
            i += 1;
            while i < n {
                let sc = buf[i];
                if sc == '\\' { i += 2; continue; }
                i += 1;
                if sc == '"' { break; }
            }
        } else if c == '-' || (c >= '0' && c <= '9') {
            kind = 6;
            i += 1;
            while i < n {
                let nc = buf[i];
                if (nc >= '0' && nc <= '9') || nc == '.' || nc == 'e' || nc == 'E' || nc == '+' || nc == '-' { i += 1; }
                else { break; }
            }
        } else if c == 't' { kind = 7; i += 4; }
        else if c == 'f' { kind = 8; i += 5; }
        else if c == 'n' { kind = 9; i += 4; }
        else { i += 1; continue; }
        chk = json_tok_hash(chk, kind, start, i as! u64);
    }
    return chk;
}

// SWAR 8-byte parallel quote/backslash/structural scanner in Goose (`simd fn`)
inline fn swar_eq_mask(w: u64, byte_splat: u64) -> u64 {
    let x = w ^ byte_splat;
    return (x - 0x0101010101010101) & (~x) & 0x8080808080808080;
}

inline fn load_u64_le(buf: const u8[:], off: i64) -> u64 {
    return (buf[off] as u64) | ((buf[off+1] as u64) << 8) | ((buf[off+2] as u64) << 16) | ((buf[off+3] as u64) << 24)
         | ((buf[off+4] as u64) << 32) | ((buf[off+5] as u64) << 40) | ((buf[off+6] as u64) << 48) | ((buf[off+7] as u64) << 56);
}

simd fn bench_json_optimized(buf: const u8[:]) -> u64 {
    let n = buf.len;
    var chk: u64 = 0;
    var i = 0;
    let q_splat: u64 = 0x2222222222222222;
    let bs_splat: u64 = 0x5c5c5c5c5c5c5c5c;
    while i < n {
        let c = buf[i];
        if c == ':' || c == ',' || c == ' ' { i += 1; continue; }
        let start = i as! u64;
        if c == '"' {
            i += 1;
            // SWAR 8-byte fast scan inside strings!
            while i + 8 <= n {
                let w = load_u64_le(buf, i);
                let hits = swar_eq_mask(w, q_splat) | swar_eq_mask(w, bs_splat);
                if hits == 0 { i += 8; continue; }
                let tz = ctz(hits) >> 3;
                i += tz;
                if buf[i] == '\\' { i += 2; continue; }
                i += 1;
                chk = json_tok_hash(chk, 5, start, i as! u64);
                break;
            }
            if i + 8 > n {
                while i < n {
                    let sc = buf[i];
                    if sc == '\\' { i += 2; continue; }
                    i += 1;
                    if sc == '"' { chk = json_tok_hash(chk, 5, start, i as! u64); break; }
                }
            }
        } else if c == '{' { i += 1; chk = json_tok_hash(chk, 1, start, i as! u64); }
        else if c == '}' { i += 1; chk = json_tok_hash(chk, 2, start, i as! u64); }
        else if c == '[' { i += 1; chk = json_tok_hash(chk, 3, start, i as! u64); }
        else if c == ']' { i += 1; chk = json_tok_hash(chk, 4, start, i as! u64); }
        else if c == 't' { i += 4; chk = json_tok_hash(chk, 7, start, i as! u64); }
        else if c == 'f' { i += 5; chk = json_tok_hash(chk, 8, start, i as! u64); }
        else if c == 'n' { i += 4; chk = json_tok_hash(chk, 9, start, i as! u64); }
        else if c == '-' || (c >= '0' && c <= '9') {
            i += 1;
            while i < n {
                let nc = buf[i];
                if (nc >= '0' && nc <= '9') || nc == '.' || nc == 'e' || nc == 'E' || nc == '+' || nc == '-' { i += 1; }
                else { break; }
            }
            chk = json_tok_hash(chk, 6, start, i as! u64);
        } else { i += 1; }
    }
    return chk;
}

// ============================================================================
// 2. CSV Parsing & Aggregation (20,000 rows x 6 columns)
// ============================================================================
fn build_csv_dataset(out: u8[>..]&) {
    for i in 20000 {
        format(out, i + 1, ",", 1000 + (i % 900), ",\"item_", i, ", tag_", i % 13, "\",",
               i * 7 + 1, ",", i * 13 + 2, ",", i * 29 + 3, "\n");
    }
}

fn bench_csv_idiomatic(buf: const u8[:]) -> u64 {
    let n = buf.len;
    var sum: u64 = 0;
    var i = 0;
    while i < n {
        if buf[i] == '"' {
            i += 1;
            let start = i;
            while i < n && buf[i] != '"' { i += 1; }
            sum += (i - start) as! u64;
            if i < n { i += 1; }
            if i < n && (buf[i] == ',' || buf[i] == '\n') { i += 1; }
        } else {
            var val: u64 = 0;
            while i < n && buf[i] != ',' && buf[i] != '\n' {
                val = val * 10 + (buf[i] - '0') as u64;
                i += 1;
            }
            sum += val;
            if i < n { i += 1; }
        }
    }
    return sum;
}

simd fn bench_csv_optimized(buf: const u8[:]) -> u64 {
    let n = buf.len;
    var sum: u64 = 0;
    var i = 0;
    let q_splat: u64 = 0x2222222222222222;
    while i < n {
        var v0: u64 = 0;
        while i < n && buf[i] != ',' { v0 = v0 * 10 + (buf[i] - '0') as u64; i += 1; }
        i += 1;
        var v1: u64 = 0;
        while i < n && buf[i] != ',' { v1 = v1 * 10 + (buf[i] - '0') as u64; i += 1; }
        i += 2; // skip ',"'
        let s0 = i;
        while i + 8 <= n {
            let m = swar_eq_mask(load_u64_le(buf, i), q_splat);
            if m != 0 { i += ctz(m) >> 3; break; }
            i += 8;
        }
        while i < n && buf[i] != '"' { i += 1; }
        let slen = (i - s0) as! u64;
        i += 2;
        var v3: u64 = 0;
        while i < n && buf[i] != ',' { v3 = v3 * 10 + (buf[i] - '0') as u64; i += 1; }
        i += 1;
        var v4: u64 = 0;
        while i < n && buf[i] != ',' { v4 = v4 * 10 + (buf[i] - '0') as u64; i += 1; }
        i += 1;
        var v5: u64 = 0;
        while i < n && buf[i] != '\n' { v5 = v5 * 10 + (buf[i] - '0') as u64; i += 1; }
        i += 1;
        sum += v0 + v1 + slen + v3 + v4 + v5;
    }
    return sum;
}

// ============================================================================
// 3. Base64 Encode + Decode Roundtrip (128 KiB)
// ============================================================================
let B64_LEN = 131072;
let B64_ENC = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

fn make_b64_dec_table() -> u8[256] {
    var t: u8[256] = [255; 256];
    for i in 64 { t[B64_ENC[i]] = i as! u8; }
    return t;
}

checkfree fn fnv_bytes(b: const u8[:]) -> u64 {
    var h: u64 = 14695981039346656037;
    for x in b { h = (h ^ (x as u64)) * 1099511628211; }
    return h;
}

fn bench_base64_idiomatic(src: const u8[:], enc: u8[>..]&, dec: u8[>..]&, dec_tbl: const u8[256]&) -> u64 {
    enc.clear(); dec.clear();
    let n = src.len;
    var i = 0;
    while i + 3 <= n {
        let v = ((src[i] as u32) << 16) | ((src[i+1] as u32) << 8) | (src[i+2] as u32);
        enc.push(B64_ENC[(v >> 18) & 63]);
        enc.push(B64_ENC[(v >> 12) & 63]);
        enc.push(B64_ENC[(v >> 6) & 63]);
        enc.push(B64_ENC[v & 63]);
        i += 3;
    }
    if i < n {
        let b0 = src[i] as u32;
        let b1: u32 = if i + 1 < n { src[i+1] as u32 } else { 0 };
        enc.push(B64_ENC[b0 >> 2]);
        enc.push(B64_ENC[((b0 & 3) << 4) | (b1 >> 4)]);
        enc.push(if i + 1 < n { B64_ENC[(b1 & 15) << 2] } else { '=' });
        enc.push('=');
    }
    let enc_len = enc.len;
    var k = 0;
    while k < enc_len {
        let a = dec_tbl[enc[k]] as u32;
        let b = dec_tbl[enc[k+1]] as u32;
        let c: u32 = if enc[k+2] == '=' { 0 } else { dec_tbl[enc[k+2]] as u32 };
        let e: u32 = if enc[k+3] == '=' { 0 } else { dec_tbl[enc[k+3]] as u32 };
        dec.push(((a << 2) | (b >> 4)) as! u8);
        if enc[k+2] != '=' { dec.push((((b & 15) << 4) | (c >> 2)) as! u8); }
        if enc[k+3] != '=' { dec.push((((c & 3) << 6) | e) as! u8); }
        k += 4;
    }
    return fnv_bytes(dec) ^ (enc_len as! u64);
}

fn bench_base64_optimized(src: const u8[:], enc: u8[>..]&, dec: u8[>..]&) -> u64 {
    enc.clear(); dec.clear();
    base64::encode(enc, src);
    let _ = base64::decode(dec, enc);
    return fnv_bytes(dec) ^ (enc.len as! u64);
}

// ============================================================================
// 4. LZ77-style Hash Compression + Decompression (128 KiB structured text)
// ============================================================================
let LZ_LEN = 131072;

fn build_lz_src(out: u8[>..]&) {
    var line: u8[>..] = [];
    var id = 0;
    while out.len < LZ_LEN {
        line.clear();
        let w = id % 16;
        let ms = (id * 37) % 250;
        let req = id % 1000;
        format(line, "2026-12-03 INFO worker=");
        if w < 10 { line.push('0'); }
        format(line, w, " status=ok latency=");
        if ms < 100 { line.push('0'); }
        if ms < 10 { line.push('0'); }
        format(line, ms, "ms req=");
        if req < 1000 { line.push('0'); }
        if req < 100 { line.push('0'); }
        if req < 10 { line.push('0'); }
        format(line, req, "\n");
        let rem = LZ_LEN - out.len;
        let take = if line.len < rem { line.len } else { rem };
        out.append(line[..take]);
        id += 1;
    }
}

fn bench_lz_idiomatic(src: const u8[:], cmp: u8[>..]&, dec: u8[>..]&) -> u64 {
    cmp.clear(); dec.clear();
    let n = src.len;
    var htab: i32[4096] = [-1; 4096];
    var i = 0; var lit_start = 0;
    while i + 4 <= n {
        let v = (src[i] as u32) | ((src[i+1] as u32) << 8) | ((src[i+2] as u32) << 16) | ((src[i+3] as u32) << 24);
        let h = ((v * 2654435761) >> 20) as i64;
        let prev = htab[h] as i64;
        htab[h] = i as! i32;
        if prev >= 0 && i - prev <= 65535 &&
           src[prev] == src[i] && src[prev+1] == src[i+1] && src[prev+2] == src[i+2] && src[prev+3] == src[i+3] {
            while lit_start < i {
                var run = i - lit_start;
                if run > 128 { run = 128; }
                cmp.push((run - 1) as! u8);
                for k in run { cmp.push(src[lit_start + k]); }
                lit_start += run;
            }
            var mlen = 4;
            while mlen < 131 && i + mlen < n && src[prev + mlen] == src[i + mlen] { mlen += 1; }
            let dist = i - prev;
            cmp.push((128 + (mlen - 4)) as! u8);
            cmp.push((dist & 255) as! u8);
            cmp.push(((dist >> 8) & 255) as! u8);
            i += mlen;
            lit_start = i;
        } else {
            i += 1;
        }
    }
    while lit_start < n {
        var run = n - lit_start;
        if run > 128 { run = 128; }
        cmp.push((run - 1) as! u8);
        for k in run { cmp.push(src[lit_start + k]); }
        lit_start += run;
    }
    var p = 0;
    while p < cmp.len {
        let tag = cmp[p] as i64; p += 1;
        if tag < 128 {
            let run = tag + 1;
            for k in run { dec.push(cmp[p]); p += 1; }
        } else {
            let mlen = (tag - 128) + 4;
            let dist = (cmp[p] as i64) | ((cmp[p + 1] as i64) << 8);
            p += 2;
            let s = dec.len - dist;
            for k in mlen { dec.push(dec[s + k]); }
        }
    }
    return ((cmp.len as! u64) * 1000003) ^ fnv_bytes(dec);
}

simd fn bench_lz_optimized(src: const u8[:], cmp: u8[>..]&, dec: u8[>..]&) -> u64 {
    cmp.clear(); dec.clear();
    let n = src.len;
    var htab: i32[4096] = [-1; 4096];
    var i = 0; var lit_start = 0;
    while i + 4 <= n {
        let v = (src[i] as u32) | ((src[i+1] as u32) << 8) | ((src[i+2] as u32) << 16) | ((src[i+3] as u32) << 24);
        let h = ((v * 2654435761) >> 20) as i64;
        let prev = htab[h] as i64;
        htab[h] = i as! i32;
        if prev >= 0 && i - prev <= 65535 {
            let pv = (src[prev] as u32) | ((src[prev+1] as u32) << 8) | ((src[prev+2] as u32) << 16) | ((src[prev+3] as u32) << 24);
            if pv == v {
                while lit_start < i {
                    var run = i - lit_start;
                    if run > 128 { run = 128; }
                    cmp.push((run - 1) as! u8);
                    cmp.append(src[lit_start..lit_start + run]);
                    lit_start += run;
                }
                var mlen = 4;
                var max_len = n - i;
                if max_len > 131 { max_len = 131; }
                while mlen + 8 <= max_len {
                    let a = load_u64_le(src, prev + mlen);
                    let b = load_u64_le(src, i + mlen);
                    if a != b { mlen += ctz(a ^ b) >> 3; break; }
                    mlen += 8;
                }
                if mlen + 8 > max_len {
                    while mlen < max_len && src[prev + mlen] == src[i + mlen] { mlen += 1; }
                }
                let dist = i - prev;
                cmp.push((128 + (mlen - 4)) as! u8);
                cmp.push((dist & 255) as! u8);
                cmp.push(((dist >> 8) & 255) as! u8);
                i += mlen;
                lit_start = i;
                continue;
            }
        }
        i += 1;
    }
    while lit_start < n {
        var run = n - lit_start;
        if run > 128 { run = 128; }
        cmp.push((run - 1) as! u8);
        cmp.append(src[lit_start..lit_start + run]);
        lit_start += run;
    }
    var p = 0;
    while p < cmp.len {
        let tag = cmp[p] as i64; p += 1;
        if tag < 128 {
            let run = tag + 1;
            dec.append(cmp[p..p + run]);
            p += run;
        } else {
            let mlen = (tag - 128) + 4;
            let dist = (cmp[p] as i64) | ((cmp[p + 1] as i64) << 8);
            p += 2;
            let s = dec.len - dist;
            for k in mlen { dec.push(dec[s + k]); }
        }
    }
    return ((cmp.len as! u64) * 1000003) ^ fnv_bytes(dec);
}

// ============================================================================
// 5. Arithmetic Expression Parser + Evaluator (5,000 expressions)
// ============================================================================
fn build_expr_dataset(out: u8[>..]&) {
    for i in 5000 {
        let a = 10 + (i % 89); let b = 3 + (i % 19); let c = 1 + (i % 47); let d = 2 + (i % 7);
        let e = 50 + (i % 50); let f = 1 + (i % 29); let g = 2 + (i % 13); let h = 11 + (i % 37);
        format(out, "((", a, "*", b, "-", c, ")/", d, "+(", e, "-", f, ")*", g, ")-(", h, "+", a, ")/(", d, "+1)\n");
    }
}

recursive fn parse_factor(s: const u8[:], pos: i64&) -> i64 {
    if s[pos] == '(' {
        pos += 1;
        let v = parse_expr(s, pos);
        if pos < s.len && s[pos] == ')' { pos += 1; }
        return v;
    }
    if s[pos] == '-' {
        pos += 1;
        return -parse_factor(s, pos);
    }
    var v = 0;
    while pos < s.len && s[pos] >= '0' && s[pos] <= '9' {
        v = v * 10 + (s[pos] - '0') as i64;
        pos += 1;
    }
    return v;
}

recursive fn parse_term(s: const u8[:], pos: i64&) -> i64 {
    var v = parse_factor(s, pos);
    while pos < s.len {
        let op = s[pos];
        if op == '*' { pos += 1; v *= parse_factor(s, pos); }
        else if op == '/' { pos += 1; v /= parse_factor(s, pos); }
        else { break; }
    }
    return v;
}

recursive fn parse_expr(s: const u8[:], pos: i64&) -> i64 {
    var v = parse_term(s, pos);
    while pos < s.len {
        let op = s[pos];
        if op == '+' { pos += 1; v += parse_term(s, pos); }
        else if op == '-' { pos += 1; v -= parse_term(s, pos); }
        else { break; }
    }
    return v;
}

fn bench_expr_idiomatic(s: const u8[:]) -> u64 {
    var pos = 0;
    var sum = 0;
    while pos < s.len {
        sum += parse_expr(s, pos) + 100000;
        if pos < s.len && s[pos] == '\n' { pos += 1; }
    }
    return sum as! u64;
}

inline fn apply_op(vals: i64[32]&, vp: i64&, op: u8) {
    vp -= 1; let r = vals[vp];
    vp -= 1; let l = vals[vp];
    vals[vp] = if op == '+' { l + r } else if op == '-' { l - r } else if op == '*' { l * r } else { l / r };
    vp += 1;
}

fn bench_expr_optimized(s: const u8[:]) -> u64 {
    let n = s.len;
    var vals: i64[32] = [0; 32];
    var ops: u8[32] = [0; 32];
    var sum = 0;
    var i = 0;
    while i < n {
        var vp = 0; var op = 0;
        while i < n && s[i] != '\n' {
            let c = s[i];
            if c >= '0' && c <= '9' {
                var v = (c - '0') as i64;
                i += 1;
                while i < n && s[i] >= '0' && s[i] <= '9' { v = v * 10 + (s[i] - '0') as i64; i += 1; }
                vals[vp] = v; vp += 1;
            } else if c == '(' {
                ops[op] = '('; op += 1; i += 1;
            } else if c == ')' {
                while op > 0 && ops[op - 1] != '(' { op -= 1; apply_op(vals, vp, ops[op]); }
                if op > 0 { op -= 1; }
                i += 1;
            } else {
                let prec = if c == '*' || c == '/' { 2 } else { 1 };
                while op > 0 && ops[op - 1] != '(' {
                    let p2 = if ops[op - 1] == '*' || ops[op - 1] == '/' { 2 } else { 1 };
                    if p2 >= prec { op -= 1; apply_op(vals, vp, ops[op]); }
                    else { break; }
                }
                ops[op] = c; op += 1; i += 1;
            }
        }
        while op > 0 { op -= 1; apply_op(vals, vp, ops[op]); }
        sum += vals[0] + 100000;
        if i < n { i += 1; }
    }
    return sum as! u64;
}

fn run_case(name: const u8[:], variant: const u8[:], id: i64,
            json_buf: const u8[:], csv_buf: const u8[:],
            b64_src: const u8[:], b64_enc: u8[>..]&, b64_dec: u8[>..]&, b64_dt: const u8[256]&,
            lz_src: const u8[:], lz_cmp: u8[>..]&, lz_dec: u8[>..]&,
            expr_buf: const u8[:]) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;
    let t0 = clock_ns();
    var chk: u64 = 0;
    if id == 0 { chk = bench_json_idiomatic(json_buf); }
    else if id == 1 { chk = bench_json_optimized(json_buf); }
    else if id == 2 { chk = bench_csv_idiomatic(csv_buf); }
    else if id == 3 { chk = bench_csv_optimized(csv_buf); }
    else if id == 4 { chk = bench_base64_idiomatic(b64_src, b64_enc, b64_dec, b64_dt); }
    else if id == 5 { chk = bench_base64_optimized(b64_src, b64_enc, b64_dec); }
    else if id == 6 { chk = bench_lz_idiomatic(lz_src, lz_cmp, lz_dec); }
    else if id == 7 { chk = bench_lz_optimized(lz_src, lz_cmp, lz_dec); }
    else if id == 8 { chk = bench_expr_idiomatic(expr_buf); }
    else { chk = bench_expr_optimized(expr_buf); }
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
            if id == 0 { acc = bench_json_idiomatic(json_buf); }
            else if id == 1 { acc = bench_json_optimized(json_buf); }
            else if id == 2 { acc = bench_csv_idiomatic(csv_buf); }
            else if id == 3 { acc = bench_csv_optimized(csv_buf); }
            else if id == 4 { acc = bench_base64_idiomatic(b64_src, b64_enc, b64_dec, b64_dt); }
            else if id == 5 { acc = bench_base64_optimized(b64_src, b64_enc, b64_dec); }
            else if id == 6 { acc = bench_lz_idiomatic(lz_src, lz_cmp, lz_dec); }
            else if id == 7 { acc = bench_lz_optimized(lz_src, lz_cmp, lz_dec); }
            else if id == 8 { acc = bench_expr_idiomatic(expr_buf); }
            else { acc = bench_expr_optimized(expr_buf); }
            acc = bench_black_box(acc);
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report(name, variant, chk, batch, samples);
}

fn main() {
    var json_buf: u8[>..] = []; build_json_dataset(json_buf);
    var csv_buf: u8[>..] = []; build_csv_dataset(csv_buf);
    var b64_src: u8[>..] = []; b64_src.resize(B64_LEN, 0);
    for i in B64_LEN { b64_src[i] = (((i * 131 + 17) ^ (i >> 4)) & 255) as! u8; }
    var b64_enc: u8[>..] = [];
    var b64_dec: u8[>..] = [];
    let b64_dt = make_b64_dec_table();
    var lz_src: u8[>..] = []; build_lz_src(lz_src);
    var lz_cmp: u8[>..] = [];
    var lz_dec: u8[>..] = [];
    var expr_buf: u8[>..] = []; build_expr_dataset(expr_buf);

    run_case("json_parse", "idiomatic", 0, json_buf, csv_buf, b64_src, b64_enc, b64_dec, b64_dt, lz_src, lz_cmp, lz_dec, expr_buf);
    run_case("json_parse", "optimized", 1, json_buf, csv_buf, b64_src, b64_enc, b64_dec, b64_dt, lz_src, lz_cmp, lz_dec, expr_buf);
    run_case("csv_parse", "idiomatic", 2, json_buf, csv_buf, b64_src, b64_enc, b64_dec, b64_dt, lz_src, lz_cmp, lz_dec, expr_buf);
    run_case("csv_parse", "optimized", 3, json_buf, csv_buf, b64_src, b64_enc, b64_dec, b64_dt, lz_src, lz_cmp, lz_dec, expr_buf);
    run_case("base64", "idiomatic", 4, json_buf, csv_buf, b64_src, b64_enc, b64_dec, b64_dt, lz_src, lz_cmp, lz_dec, expr_buf);
    run_case("base64", "optimized", 5, json_buf, csv_buf, b64_src, b64_enc, b64_dec, b64_dt, lz_src, lz_cmp, lz_dec, expr_buf);
    run_case("lz_compress", "idiomatic", 6, json_buf, csv_buf, b64_src, b64_enc, b64_dec, b64_dt, lz_src, lz_cmp, lz_dec, expr_buf);
    run_case("lz_compress", "optimized", 7, json_buf, csv_buf, b64_src, b64_enc, b64_dec, b64_dt, lz_src, lz_cmp, lz_dec, expr_buf);
    run_case("expr_eval", "idiomatic", 8, json_buf, csv_buf, b64_src, b64_enc, b64_dec, b64_dt, lz_src, lz_cmp, lz_dec, expr_buf);
    run_case("expr_eval", "optimized", 9, json_buf, csv_buf, b64_src, b64_enc, b64_dec, b64_dt, lz_src, lz_cmp, lz_dec, expr_buf);
}

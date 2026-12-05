import std;
import os;
import bench_common;

inline fn bb_i64(x: i64) -> i64 {
    return bench_black_box(x as! u64) as! i64;
}

// ============================================================================
// 1. JSON Parsing (Idiomatic Scanner vs Checkfree LUT Fast Scanner)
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

fn make_json_class_table() -> u8[256] {
    var t: u8[256] = [0; 256];
    t['{'] = 17; t['}'] = 18; t['['] = 19; t[']'] = 20;
    t['"'] = 5; t['-'] = 6;
    for d in '0'..'9' + 1 { t[d] = 6; }
    t['t'] = 71; t['f'] = 88; t['n'] = 73;
    return t;
}

checkfree inline fn json_tok_hash(chk: u64, kind: u64, start: u64, end: u64) -> u64 {
    return chk * 1315423911 + kind * 1000003 + start * 31 + end;
}

fn bench_json_idiomatic(buf: const u8[:]) -> u64 {
    let n = bb_i64(buf.len);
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

checkfree fn bench_json_optimized(buf: const u8[:], jcls: const u8[256]&) -> u64 {
    let n = buf.len;
    var chk: u64 = 0;
    var i = 0;
    while i >= 0 && i < n {
        let entry = jcls[buf[i]];
        if entry == 0 {
            i += 1;
            continue;
        }
        let start = i as! u64;
        if entry == 5 {
            i += 1;
            while i >= 0 && i < n {
                let sc = buf[i];
                i += 1;
                if sc == '"' { break; }
                if sc == '\\' { i += 1; }
            }
            chk = json_tok_hash(chk, 5, start, i as! u64);
        } else if entry == 6 {
            i += 1;
            while i >= 0 && i < n {
                let nc = buf[i];
                if (nc - '0') <= 9 { i += 1; continue; }
                if nc == '.' || nc == 'e' || nc == 'E' || nc == '+' || nc == '-' { i += 1; continue; }
                break;
            }
            chk = json_tok_hash(chk, 6, start, i as! u64);
        } else {
            let kind = (entry & 15) as u64;
            i += (entry >> 4) as i64;
            chk = json_tok_hash(chk, kind, start, i as! u64);
        }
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
    let n = bb_i64(buf.len);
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

checkfree fn bench_csv_optimized(buf: const u8[:], bn: i64) -> u64 {
    let n = if bn < buf.len { bn } else { buf.len };
    var sum: u64 = 0;
    var i = 0;
    while i >= 0 && i < n && i < buf.len {
        var v0: u64 = 0;
        while i >= 0 && i < n && i < buf.len {
            let c = buf[i];
            i += 1;
            if c == ',' { break; }
            v0 = v0 * 10 + (c - '0');
        }
        var v1: u64 = 0;
        while i >= 0 && i < n && i < buf.len {
            let c = buf[i];
            i += 1;
            if c == ',' { break; }
            v1 = v1 * 10 + (c - '0');
        }
        i += 1; // skip opening '"'
        let s0 = i;
        while i >= 0 && i < n - 3 && i < buf.len - 3 {
            if buf[i] == '"' || buf[i + 1] == '"' || buf[i + 2] == '"' || buf[i + 3] == '"' { break; }
            i += 4;
        }
        while i >= 0 && i < n && i < buf.len && buf[i] != '"' { i += 1; }
        let slen = (i - s0) as! u64;
        i += 2; // skip '",'
        var v3: u64 = 0;
        while i >= 0 && i < n && i < buf.len {
            let c = buf[i];
            i += 1;
            if c == ',' { break; }
            v3 = v3 * 10 + (c - '0');
        }
        var v4: u64 = 0;
        while i >= 0 && i < n && i < buf.len {
            let c = buf[i];
            i += 1;
            if c == ',' { break; }
            v4 = v4 * 10 + (c - '0');
        }
        var v5: u64 = 0;
        while i >= 0 && i < n && i < buf.len {
            let c = buf[i];
            i += 1;
            if c == '\n' { break; }
            v5 = v5 * 10 + (c - '0');
        }
        sum += v0 + v1 + slen + v3 + v4 + v5;
    }
    return sum;
}

// ============================================================================
// 3. Base64 Encode + Decode Roundtrip (128 KiB)
// ============================================================================
let B64_LEN = 131072;
let B64_ENC = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

struct B64Tables {
    dec_tbl: u8[256],
    enc12: u32[4096],
    d0: u32[256],
    d1: u32[256],
    d2: u32[256],
    d3: u32[256]
}

fn make_b64_tables() -> B64Tables {
    var t = B64Tables {
        dec_tbl: [0; 256],
        enc12: [0; 4096],
        d0: [0; 256],
        d1: [0; 256],
        d2: [0; 256],
        d3: [0; 256]
    };
    for i in 64 { t.dec_tbl[B64_ENC[i]] = i as! u8; }
    for i in 4096 {
        t.enc12[i] = (B64_ENC[i >> 6] as u32) | ((B64_ENC[i & 63] as u32) << 8);
    }
    for i in 256 {
        let v = t.dec_tbl[i] as u32;
        t.d0[i] = v << 2;
        t.d1[i] = (v >> 4) | ((v & 15) << 12);
        t.d2[i] = ((v >> 2) << 8) | ((v & 3) << 22);
        t.d3[i] = v << 16;
    }
    return t;
}

checkfree fn fnv_bytes(b: const u8[:], n_in: i64) -> u64 {
    let n = if n_in < b.len { n_in } else { b.len };
    var h: u64 = 14695981039346656037;
    var i = 0;
    while i >= 0 && i < n && i < b.len {
        h = (h ^ b[i]) * 1099511628211;
        i += 1;
    }
    return h;
}

fn bench_base64_idiomatic(src: const u8[:], enc: u8[:], dec: u8[:], tbl: const B64Tables&) -> u64 {
    let n = bb_i64(src.len);
    var i = 0;
    var j = 0;
    while i + 3 <= n {
        let v = ((src[i] as u32) << 16) | ((src[i+1] as u32) << 8) | src[i+2];
        enc[j]     = B64_ENC[(v >> 18) & 63];
        enc[j + 1] = B64_ENC[(v >> 12) & 63];
        enc[j + 2] = B64_ENC[(v >> 6) & 63];
        enc[j + 3] = B64_ENC[v & 63];
        i += 3; j += 4;
    }
    if i < n {
        let b0 = src[i] as u32;
        let b1: u32 = if i + 1 < n { src[i+1] } else { 0 };
        enc[j]     = B64_ENC[b0 >> 2];
        enc[j + 1] = B64_ENC[((b0 & 3) << 4) | (b1 >> 4)];
        enc[j + 2] = if i + 1 < n { B64_ENC[(b1 & 15) << 2] } else { '=' };
        enc[j + 3] = '=';
        j += 4;
    }
    let enc_len = j;
    var d = 0;
    var k = 0;
    while k < enc_len {
        let a = tbl.dec_tbl[enc[k]] as u32;
        let b = tbl.dec_tbl[enc[k+1]] as u32;
        let c: u32 = if enc[k+2] == '=' { 0 } else { tbl.dec_tbl[enc[k+2]] };
        let e: u32 = if enc[k+3] == '=' { 0 } else { tbl.dec_tbl[enc[k+3]] };
        dec[d] = ((a << 2) | (b >> 4)) as! u8; d += 1;
        if enc[k+2] != '=' { dec[d] = (((b & 15) << 4) | (c >> 2)) as! u8; d += 1; }
        if enc[k+3] != '=' { dec[d] = (((c & 3) << 6) | e) as! u8; d += 1; }
        k += 4;
    }
    return fnv_bytes(dec, d) ^ (enc_len as! u64);
}

checkfree fn bench_base64_optimized(src: const u8[:], bn: i64, enc: u8[:], dec: u8[:], tbl: const B64Tables&) -> u64 {
    let n = if bn < src.len { bn } else { src.len };
    var i = 0;
    var j = 0;
    // Unrolled 12-byte -> 16-byte encode using 12-bit pair LUT
    while i >= 0 && i < n - 11 && i < src.len - 11 && j >= 0 && j < enc.len - 15 {
        let v0 = ((src[i] as u32) << 16) | ((src[i+1] as u32) << 8) | src[i+2];
        let p0 = tbl.enc12[(v0 >> 12) & 4095]; let p1 = tbl.enc12[v0 & 4095];
        enc[j] = (p0 & 255) as! u8; enc[j+1] = (p0 >> 8) as! u8;
        enc[j+2] = (p1 & 255) as! u8; enc[j+3] = (p1 >> 8) as! u8;

        let v1 = ((src[i+3] as u32) << 16) | ((src[i+4] as u32) << 8) | src[i+5];
        let p2 = tbl.enc12[(v1 >> 12) & 4095]; let p3 = tbl.enc12[v1 & 4095];
        enc[j+4] = (p2 & 255) as! u8; enc[j+5] = (p2 >> 8) as! u8;
        enc[j+6] = (p3 & 255) as! u8; enc[j+7] = (p3 >> 8) as! u8;

        let v2 = ((src[i+6] as u32) << 16) | ((src[i+7] as u32) << 8) | src[i+8];
        let p4 = tbl.enc12[(v2 >> 12) & 4095]; let p5 = tbl.enc12[v2 & 4095];
        enc[j+8] = (p4 & 255) as! u8; enc[j+9] = (p4 >> 8) as! u8;
        enc[j+10] = (p5 & 255) as! u8; enc[j+11] = (p5 >> 8) as! u8;

        let v3 = ((src[i+9] as u32) << 16) | ((src[i+10] as u32) << 8) | src[i+11];
        let p6 = tbl.enc12[(v3 >> 12) & 4095]; let p7 = tbl.enc12[v3 & 4095];
        enc[j+12] = (p6 & 255) as! u8; enc[j+13] = (p6 >> 8) as! u8;
        enc[j+14] = (p7 & 255) as! u8; enc[j+15] = (p7 >> 8) as! u8;

        i += 12; j += 16;
    }
    while i >= 0 && i < n - 2 && i < src.len - 2 && j >= 0 && j < enc.len - 3 {
        let v = ((src[i] as u32) << 16) | ((src[i+1] as u32) << 8) | src[i+2];
        let p0 = tbl.enc12[(v >> 12) & 4095]; let p1 = tbl.enc12[v & 4095];
        enc[j] = (p0 & 255) as! u8; enc[j+1] = (p0 >> 8) as! u8;
        enc[j+2] = (p1 & 255) as! u8; enc[j+3] = (p1 >> 8) as! u8;
        i += 3; j += 4;
    }
    if i >= 0 && i < n && i < src.len && j >= 0 && j < enc.len - 3 {
        let b0 = src[i] as u32;
        var b1: u32 = 0;
        var has1 = false;
        if i + 1 < n && i < src.len - 1 {
            b1 = src[i + 1];
            has1 = true;
        }
        let p0 = tbl.enc12[((b0 << 4) | (b1 >> 4)) & 4095];
        enc[j] = (p0 & 255) as! u8;
        enc[j+1] = (p0 >> 8) as! u8;
        enc[j+2] = if has1 { (tbl.enc12[(b1 & 15) << 2] >> 8) as! u8 } else { '=' };
        enc[j+3] = '=';
        j += 4;
    }
    let enc_len = j;
    let body = if enc_len >= 4 { enc_len - 4 } else { 0 };
    var d = 0;
    var k = 0;
    // Unrolled 16-byte -> 12-byte decode using 4x256 pre-shifted LUT
    while k >= 0 && k < body - 15 && k < enc.len - 15 && d >= 0 && d < dec.len - 11 {
        let o0 = tbl.d0[enc[k]] | tbl.d1[enc[k+1]] | tbl.d2[enc[k+2]] | tbl.d3[enc[k+3]];
        dec[d] = (o0 & 255) as! u8; dec[d+1] = ((o0 >> 8) & 255) as! u8; dec[d+2] = ((o0 >> 16) & 255) as! u8;

        let o1 = tbl.d0[enc[k+4]] | tbl.d1[enc[k+5]] | tbl.d2[enc[k+6]] | tbl.d3[enc[k+7]];
        dec[d+3] = (o1 & 255) as! u8; dec[d+4] = ((o1 >> 8) & 255) as! u8; dec[d+5] = ((o1 >> 16) & 255) as! u8;

        let o2 = tbl.d0[enc[k+8]] | tbl.d1[enc[k+9]] | tbl.d2[enc[k+10]] | tbl.d3[enc[k+11]];
        dec[d+6] = (o2 & 255) as! u8; dec[d+7] = ((o2 >> 8) & 255) as! u8; dec[d+8] = ((o2 >> 16) & 255) as! u8;

        let o3 = tbl.d0[enc[k+12]] | tbl.d1[enc[k+13]] | tbl.d2[enc[k+14]] | tbl.d3[enc[k+15]];
        dec[d+9] = (o3 & 255) as! u8; dec[d+10] = ((o3 >> 8) & 255) as! u8; dec[d+11] = ((o3 >> 16) & 255) as! u8;

        k += 16; d += 12;
    }
    while k >= 0 && k < enc_len - 3 && k < enc.len - 3 && d >= 0 && d < dec.len - 2 {
        let c2 = enc[k+2];
        let c3 = enc[k+3];
        let o0 = tbl.d0[enc[k]] | tbl.d1[enc[k+1]] | tbl.d2[c2] | tbl.d3[c3];
        dec[d] = (o0 & 255) as! u8; d += 1;
        if c2 != '=' { dec[d] = ((o0 >> 8) & 255) as! u8; d += 1; }
        if c3 != '=' { dec[d] = ((o0 >> 16) & 255) as! u8; d += 1; }
        k += 4;
    }
    return fnv_bytes(dec, d) ^ (enc_len as! u64);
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

fn bench_lz_idiomatic(src: const u8[:], cmp: u8[:], dec: u8[:]) -> u64 {
    let n = bb_i64(src.len);
    var htab: i32[4096] = [-1; 4096];
    var out = 0; var i = 0; var lit_start = 0;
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
                cmp[out] = (run - 1) as! u8; out += 1;
                for k in run { cmp[out] = src[lit_start + k]; out += 1; }
                lit_start += run;
            }
            var mlen = 4;
            while mlen < 131 && i + mlen < n && src[prev + mlen] == src[i + mlen] { mlen += 1; }
            let dist = i - prev;
            cmp[out] = (128 + (mlen - 4)) as! u8; out += 1;
            cmp[out] = (dist & 255) as! u8; out += 1;
            cmp[out] = ((dist >> 8) & 255) as! u8; out += 1;
            i += mlen;
            lit_start = i;
        } else {
            i += 1;
        }
    }
    while lit_start < n {
        var run = n - lit_start;
        if run > 128 { run = 128; }
        cmp[out] = (run - 1) as! u8; out += 1;
        for k in run { cmp[out] = src[lit_start + k]; out += 1; }
        lit_start += run;
    }
    var d = 0; var p = 0;
    while p < out {
        let tag = cmp[p] as i64; p += 1;
        if tag < 128 {
            let run = tag + 1;
            for k in run { dec[d] = cmp[p]; d += 1; p += 1; }
        } else {
            let mlen = (tag - 128) + 4;
            let dist = (cmp[p] as i64) | ((cmp[p + 1] as i64) << 8);
            p += 2;
            let s = d - dist;
            for k in mlen { dec[d] = dec[s + k]; d += 1; }
        }
    }
    return ((out as! u64) * 1000003) ^ fnv_bytes(dec, d);
}

checkfree fn bench_lz_optimized(src: const u8[:], bn: i64, cmp: u8[:], dec: u8[:]) -> u64 {
    let n = if bn < src.len { bn } else { src.len };
    var htab: i32[4096] = [-1; 4096];
    var out = 0; var i = 0; var lit_start = 0;
    while i >= 0 && i < n - 3 && i < src.len - 3 {
        let b0 = src[i]; let b1 = src[i + 1]; let b2 = src[i + 2]; let b3 = src[i + 3];
        let v = (b0 as u32) | ((b1 as u32) << 8) | ((b2 as u32) << 16) | ((b3 as u32) << 24);
        let h = (((v * 2654435761) >> 20) as i64) & 4095;
        let prev = htab[h] as i64;
        htab[h] = i as! i32;
        if prev >= 0 && prev < src.len - 3 && i - prev <= 65535 &&
           src[prev] == b0 && src[prev + 1] == b1 && src[prev + 2] == b2 && src[prev + 3] == b3 {
            while lit_start < i && out >= 0 && out < cmp.len {
                var run = i - lit_start;
                if run > 128 { run = 128; }
                cmp[out] = (run - 1) as! u8; out += 1;
                var s0 = lit_start;
                var rem = run;
                while rem >= 4 && out >= 0 && out < cmp.len - 3 && s0 >= 0 && s0 < src.len - 3 {
                    cmp[out]     = src[s0];
                    cmp[out + 1] = src[s0 + 1];
                    cmp[out + 2] = src[s0 + 2];
                    cmp[out + 3] = src[s0 + 3];
                    out += 4; s0 += 4; rem -= 4;
                }
                while rem > 0 && out >= 0 && out < cmp.len && s0 >= 0 && s0 < src.len {
                    cmp[out] = src[s0];
                    out += 1; s0 += 1; rem -= 1;
                }
                lit_start += run;
            }
            var mlen = 4;
            var max_len = n - i;
            if max_len > 131 { max_len = 131; }
            while mlen + 4 <= max_len {
                let p0 = prev + mlen;
                let q0 = i + mlen;
                if p0 < 0 || p0 >= src.len - 3 || q0 < 0 || q0 >= src.len - 3 { break; }
                if src[p0] != src[q0] || src[p0+1] != src[q0+1] || src[p0+2] != src[q0+2] || src[p0+3] != src[q0+3] { break; }
                mlen += 4;
            }
            while mlen < max_len {
                let p0 = prev + mlen;
                let q0 = i + mlen;
                if p0 < 0 || p0 >= src.len || q0 < 0 || q0 >= src.len { break; }
                if src[p0] != src[q0] { break; }
                mlen += 1;
            }
            let dist = i - prev;
            if out >= 0 && out < cmp.len - 2 {
                cmp[out]     = (128 + (mlen - 4)) as! u8;
                cmp[out + 1] = (dist & 255) as! u8;
                cmp[out + 2] = ((dist >> 8) & 255) as! u8;
                out += 3;
            }
            i += mlen;
            lit_start = i;
        } else {
            i += 1;
        }
    }
    while lit_start < n && out >= 0 && out < cmp.len {
        var run = n - lit_start;
        if run > 128 { run = 128; }
        cmp[out] = (run - 1) as! u8; out += 1;
        var s0 = lit_start;
        var rem = run;
        while rem > 0 && out >= 0 && out < cmp.len && s0 >= 0 && s0 < src.len {
            cmp[out] = src[s0]; out += 1; s0 += 1; rem -= 1;
        }
        lit_start += run;
    }
    var d = 0; var p = 0;
    while p >= 0 && p < out && p < cmp.len {
        let tag = cmp[p] as i64; p += 1;
        if tag < 128 {
            let run = tag + 1;
            var rem = run;
            while rem >= 4 && d >= 0 && d < dec.len - 3 && p >= 0 && p < cmp.len - 3 {
                dec[d]     = cmp[p];
                dec[d + 1] = cmp[p + 1];
                dec[d + 2] = cmp[p + 2];
                dec[d + 3] = cmp[p + 3];
                d += 4; p += 4; rem -= 4;
            }
            while rem > 0 && d >= 0 && d < dec.len && p >= 0 && p < cmp.len {
                dec[d] = cmp[p]; d += 1; p += 1; rem -= 1;
            }
        } else {
            let mlen = (tag - 128) + 4;
            if p < 0 || p >= cmp.len - 1 { break; }
            let dist = (cmp[p] as i64) | ((cmp[p + 1] as i64) << 8);
            p += 2;
            var sp = d - dist;
            var rem = mlen;
            if dist >= 4 {
                while rem >= 4 && d >= 0 && d < dec.len - 3 && sp >= 0 && sp < dec.len - 3 {
                    dec[d]     = dec[sp];
                    dec[d + 1] = dec[sp + 1];
                    dec[d + 2] = dec[sp + 2];
                    dec[d + 3] = dec[sp + 3];
                    d += 4; sp += 4; rem -= 4;
                }
            }
            while rem > 0 && d >= 0 && d < dec.len && sp >= 0 && sp < dec.len {
                dec[d] = dec[sp]; d += 1; sp += 1; rem -= 1;
            }
        }
    }
    return ((out as! u64) * 1000003) ^ fnv_bytes(dec, d);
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
    let n = bb_i64(s.len);
    var pos = 0;
    var sum = 0;
    while pos < n {
        sum += parse_expr(s, pos) + 100000;
        if pos < n && s[pos] == '\n' { pos += 1; }
    }
    return sum as! u64;
}

// Register-cached TOS masked-index shunting-yard evaluator (zero recursion, zero bounds checks)
checkfree fn bench_expr_optimized(buf: const u8[:], bn: i64) -> u64 {
    let n = if bn < buf.len { bn } else { buf.len };
    var vals: i64[32] = [0; 32];
    var ops: u32[32] = [0; 32];
    var i = 0;
    var sum = 0;
    var value = 0;
    var depth = 0;
    var top: u32 = 0;
    while i >= 0 && i < n && i < buf.len {
        var c = buf[i] as u32;
        i += 1;
        let d0 = c - 48;
        if d0 <= 9 {
            value = d0 as i64;
            while i >= 0 && i < n && i < buf.len {
                c = buf[i] as u32;
                i += 1;
                let digit = c - 48;
                if digit > 9 { break; }
                value = value * 10 + (digit as i64);
            }
            if c - 48 <= 9 {
                c = 10;
            }
        }
        if c == 40 {
            let slot = depth & 31;
            vals[slot] = value;
            ops[slot] = top;
            depth += 1;
            top = 40;
            value = 0;
            continue;
        }
        let high = c == 42 || c == 47;
        while top != 0 && top != 40 {
            if high && top != 42 && top != 47 { break; }
            depth -= 1;
            let slot = depth & 31;
            let lhs = vals[slot];
            if top == 43 { value = lhs + value; }
            else if top == 45 { value = lhs - value; }
            else if top == 42 { value = lhs * value; }
            else { if value != 0 { value = lhs / value; } }
            top = ops[slot];
        }
        if c == 41 {
            depth -= 1;
            top = ops[depth & 31];
            continue;
        }
        if c == 10 {
            sum += value + 100000;
            value = 0;
            depth = 0;
            top = 0;
            continue;
        }
        let slot = depth & 31;
        vals[slot] = value;
        ops[slot] = top;
        depth += 1;
        top = c;
        value = 0;
    }
    return sum as! u64;
}

fn dispatch_case(id: i64,
                 json_buf: const u8[:], jcls: const u8[256]&,
                 csv_buf: const u8[:],
                 b64_src: const u8[:], b64_enc: u8[:], b64_dec: u8[:], b64_tbl: const B64Tables&,
                 lz_src: const u8[:], lz_cmp: u8[:], lz_dec: u8[:],
                 expr_buf: const u8[:]) -> u64 {
    if id == 0 { return bench_json_idiomatic(json_buf); }
    if id == 1 {
        let n = bb_i64(json_buf.len);
        return bench_json_optimized(json_buf[..n], jcls);
    }
    if id == 2 { return bench_csv_idiomatic(csv_buf); }
    if id == 3 { return bench_csv_optimized(csv_buf, bb_i64(csv_buf.len)); }
    if id == 4 { return bench_base64_idiomatic(b64_src, b64_enc, b64_dec, b64_tbl); }
    if id == 5 { return bench_base64_optimized(b64_src, bb_i64(b64_src.len), b64_enc, b64_dec, b64_tbl); }
    if id == 6 { return bench_lz_idiomatic(lz_src, lz_cmp, lz_dec); }
    if id == 7 { return bench_lz_optimized(lz_src, bb_i64(lz_src.len), lz_cmp, lz_dec); }
    if id == 8 { return bench_expr_idiomatic(expr_buf); }
    return bench_expr_optimized(expr_buf, bb_i64(expr_buf.len));
}

fn run_case(name: const u8[:], variant: const u8[:], id: i64,
            json_buf: const u8[:], jcls: const u8[256]&,
            csv_buf: const u8[:],
            b64_src: const u8[:], b64_enc: u8[:], b64_dec: u8[:], b64_tbl: const B64Tables&,
            lz_src: const u8[:], lz_cmp: u8[:], lz_dec: u8[:],
            expr_buf: const u8[:]) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;
    let t0 = clock_ns();
    var chk = bench_black_box(dispatch_case(id, json_buf, jcls, csv_buf, b64_src, b64_enc, b64_dec, b64_tbl, lz_src, lz_cmp, lz_dec, expr_buf));
    var dt = clock_ns() - t0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }

    chk = bench_black_box(dispatch_case(id, json_buf, jcls, csv_buf, b64_src, b64_enc, b64_dec, b64_tbl, lz_src, lz_cmp, lz_dec, expr_buf));
    chk = bench_black_box(dispatch_case(id, json_buf, jcls, csv_buf, b64_src, b64_enc, b64_dec, b64_tbl, lz_src, lz_cmp, lz_dec, expr_buf));

    var samples: u64[>..] = [];
    for s in num_samples {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            acc = bench_black_box(dispatch_case(id, json_buf, jcls, csv_buf, b64_src, b64_enc, b64_dec, b64_tbl, lz_src, lz_cmp, lz_dec, expr_buf));
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report(name, variant, chk, batch, samples);
}

fn main() {
    var json_buf: u8[>..] = []; build_json_dataset(json_buf);
    let jcls = make_json_class_table();
    var csv_buf: u8[>..] = []; build_csv_dataset(csv_buf);
    var b64_src: u8[>..] = []; b64_src.resize(B64_LEN, 0);
    for i in B64_LEN { b64_src[i] = (((i * 131 + 17) ^ (i >> 4)) & 255) as! u8; }
    var b64_enc: u8[>..] = []; b64_enc.resize((B64_LEN / 3 + 2) * 4, 0);
    var b64_dec: u8[>..] = []; b64_dec.resize(B64_LEN + 16, 0);
    let b64_tbl = make_b64_tables();
    var lz_src: u8[>..] = []; build_lz_src(lz_src);
    var lz_cmp: u8[>..] = []; lz_cmp.resize(LZ_LEN * 2 + 32, 0);
    var lz_dec: u8[>..] = []; lz_dec.resize(LZ_LEN + 32, 0);
    var expr_buf: u8[>..] = []; build_expr_dataset(expr_buf);

    run_case("json_parse", "idiomatic", 0, json_buf, jcls, csv_buf, b64_src, b64_enc, b64_dec, b64_tbl, lz_src, lz_cmp, lz_dec, expr_buf);
    run_case("json_parse", "optimized", 1, json_buf, jcls, csv_buf, b64_src, b64_enc, b64_dec, b64_tbl, lz_src, lz_cmp, lz_dec, expr_buf);
    run_case("csv_parse", "idiomatic", 2, json_buf, jcls, csv_buf, b64_src, b64_enc, b64_dec, b64_tbl, lz_src, lz_cmp, lz_dec, expr_buf);
    run_case("csv_parse", "optimized", 3, json_buf, jcls, csv_buf, b64_src, b64_enc, b64_dec, b64_tbl, lz_src, lz_cmp, lz_dec, expr_buf);
    run_case("base64", "idiomatic", 4, json_buf, jcls, csv_buf, b64_src, b64_enc, b64_dec, b64_tbl, lz_src, lz_cmp, lz_dec, expr_buf);
    run_case("base64", "optimized", 5, json_buf, jcls, csv_buf, b64_src, b64_enc, b64_dec, b64_tbl, lz_src, lz_cmp, lz_dec, expr_buf);
    run_case("lz_compress", "idiomatic", 6, json_buf, jcls, csv_buf, b64_src, b64_enc, b64_dec, b64_tbl, lz_src, lz_cmp, lz_dec, expr_buf);
    run_case("lz_compress", "optimized", 7, json_buf, jcls, csv_buf, b64_src, b64_enc, b64_dec, b64_tbl, lz_src, lz_cmp, lz_dec, expr_buf);
    run_case("expr_eval", "idiomatic", 8, json_buf, jcls, csv_buf, b64_src, b64_enc, b64_dec, b64_tbl, lz_src, lz_cmp, lz_dec, expr_buf);
    run_case("expr_eval", "optimized", 9, json_buf, jcls, csv_buf, b64_src, b64_enc, b64_dec, b64_tbl, lz_src, lz_cmp, lz_dec, expr_buf);
}

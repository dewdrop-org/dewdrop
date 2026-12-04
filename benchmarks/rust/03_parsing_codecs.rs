#[path = "bench_common.rs"]
mod bench_common;
use bench_common::bench_run;
use std::hint::black_box;
use std::fmt::Write as _;

// ============================================================================
// 1. JSON Parsing (Idiomatic Scanner vs AVX2 SIMD Structural Indexer)
// ============================================================================
fn build_json_dataset() -> Vec<u8> {
    let mut s = String::with_capacity(200_000);
    s.push('[');
    for i in 0..1000usize {
        if i > 0 { s.push(','); }
        let _ = write!(
            s,
            "{{\"id\":{},\"name\":\"user_{}_\\\"ok\\\"\",\"active\":{},\"score\":{}.{},\"tags\":[{},{},{}],\"meta\":{{\"k\":{},\"nil\":null}}}}",
            i * 17 + 3, i, if (i & 1) == 0 { "true" } else { "false" },
            i % 100, i % 10, i, i + 1, i + 2, i % 7
        );
    }
    s.push(']');
    let mut bytes = s.into_bytes();
    bytes.resize(bytes.len() + 64, 0);
    bytes
}

#[inline(always)]
fn json_tok_hash(chk: u64, kind: u32, start: u32, end: u32) -> u64 {
    chk.wrapping_mul(1315423911)
        .wrapping_add((kind as u64).wrapping_mul(1000003))
        .wrapping_add((start as u64).wrapping_mul(31))
        .wrapping_add(end as u64)
}

fn bench_json_idiomatic(buf: &[u8], n: usize) -> u64 {
    let buf = black_box(buf);
    let n = black_box(n);
    let mut chk = 0u64;
    let mut i = 0usize;
    while i < n {
        let c = buf[i];
        if matches!(c, b' ' | b'\t' | b'\n' | b'\r' | b':' | b',') {
            i += 1;
            continue;
        }
        let start = i as u32;
        let kind: u32;
        match c {
            b'{' => { kind = 1; i += 1; }
            b'}' => { kind = 2; i += 1; }
            b'[' => { kind = 3; i += 1; }
            b']' => { kind = 4; i += 1; }
            b'"' => {
                kind = 5;
                i += 1;
                while i < n {
                    let sc = buf[i];
                    if sc == b'\\' { i += 2; continue; }
                    i += 1;
                    if sc == b'"' { break; }
                }
            }
            b'-' | b'0'..=b'9' => {
                kind = 6;
                i += 1;
                while i < n {
                    let nc = buf[i];
                    if nc.is_ascii_digit() || matches!(nc, b'.' | b'e' | b'E' | b'+' | b'-') { i += 1; }
                    else { break; }
                }
            }
            b't' => { kind = 7; i += 4; }
            b'f' => { kind = 8; i += 5; }
            b'n' => { kind = 9; i += 4; }
            _ => { i += 1; continue; }
        }
        chk = json_tok_hash(chk, kind, start, i as u32);
    }
    chk
}

fn bench_json_optimized(buf: &[u8], n: usize) -> u64 {
    use std::arch::x86_64::*;
    let buf = black_box(buf);
    let n = black_box(n);
    let mut chk = 0u64;

    unsafe {
        let v_quote = _mm256_set1_epi8(b'"' as i8);
        let v_bs    = _mm256_set1_epi8(b'\\' as i8);
        let v_lbr   = _mm256_set1_epi8(b'{' as i8);
        let v_rbr   = _mm256_set1_epi8(b'}' as i8);
        let v_lsq   = _mm256_set1_epi8(b'[' as i8);
        let v_rsq   = _mm256_set1_epi8(b']' as i8);
        let v_col   = _mm256_set1_epi8(b':' as i8);
        let v_com   = _mm256_set1_epi8(b',' as i8);
        let v_sp    = _mm256_set1_epi8(b' ' as i8);

        let mut prev_escaped = 0u32;
        let mut prev_in_str = 0u32;
        let mut in_token = 0u32;
        let mut tok_start = 0u32;
        let mut tok_kind = 0u32;

        let mut base = 0usize;
        while base < n {
            let chunk = _mm256_loadu_si256(buf.as_ptr().add(base) as *const __m256i);
            let valid_mask = if base + 32 <= n { 0xFFFF_FFFFu32 } else { (1u32 << (n - base)) - 1 };

            let quotes = (_mm256_movemask_epi8(_mm256_cmpeq_epi8(chunk, v_quote)) as u32) & valid_mask;
            let bs = (_mm256_movemask_epi8(_mm256_cmpeq_epi8(chunk, v_bs)) as u32) & valid_mask;

            let mut escaped = 0u32;
            if (bs | prev_escaped) != 0 {
                let mut starts = bs & !(bs << 1);
                if prev_escaped != 0 { starts &= !1u32; }
                let odd_mask = 0x5555_5555u32;
                let even_starts = starts & odd_mask;
                let odd_starts = starts & !odd_mask;
                let even_end = even_starts.wrapping_add(bs) & !bs;
                let odd_end = odd_starts.wrapping_add(bs) & !bs;
                let odd_run_ends = (even_end & !odd_mask) | (odd_end & odd_mask);
                escaped = odd_run_ends | prev_escaped;
                prev_escaped = if (bs & 0x8000_0000) != 0 && (escaped & 0x8000_0000) == 0 { 1 } else { 0 };
            }
            let unescaped_quotes = quotes & !escaped;

            let mut str_mask = unescaped_quotes;
            str_mask ^= str_mask << 1;
            str_mask ^= str_mask << 2;
            str_mask ^= str_mask << 4;
            str_mask ^= str_mask << 8;
            str_mask ^= str_mask << 16;
            str_mask ^= prev_in_str;
            prev_in_str = ((str_mask as i32) >> 31) as u32;

            let outside = !str_mask;
            let s_mask = _mm256_or_si256(
                _mm256_or_si256(_mm256_cmpeq_epi8(chunk, v_lbr), _mm256_cmpeq_epi8(chunk, v_rbr)),
                _mm256_or_si256(_mm256_cmpeq_epi8(chunk, v_lsq), _mm256_cmpeq_epi8(chunk, v_rsq)),
            );
            let d_mask = _mm256_or_si256(_mm256_cmpeq_epi8(chunk, v_col), _mm256_cmpeq_epi8(chunk, v_com));
            let w_mask = _mm256_cmpeq_epi8(chunk, v_sp);

            let structs = (_mm256_movemask_epi8(s_mask) as u32) & outside & valid_mask;
            let delims = (_mm256_movemask_epi8(_mm256_or_si256(d_mask, w_mask)) as u32) & outside & valid_mask;

            let scalar_bytes = outside & !(structs | delims | unescaped_quotes) & valid_mask;
            let prev_scalar = (scalar_bytes << 1) | in_token;
            let scalar_starts = scalar_bytes & !prev_scalar;
            let scalar_ends = prev_scalar & !scalar_bytes;

            let mut events = (unescaped_quotes | structs | scalar_starts | scalar_ends) & valid_mask;
            while events != 0 {
                let bit = events.trailing_zeros();
                let bm = 1u32 << bit;
                events &= events - 1;
                let pos = (base as u32) + bit;
                if (scalar_ends & bm) != 0 {
                    chk = json_tok_hash(chk, tok_kind, tok_start, pos);
                    in_token = 0;
                }
                if (unescaped_quotes & bm) != 0 {
                    if (str_mask & bm) != 0 {
                        tok_start = pos;
                    } else {
                        chk = json_tok_hash(chk, 5, tok_start, pos + 1);
                    }
                } else if (structs & bm) != 0 {
                    let ch = *buf.get_unchecked(pos as usize);
                    let k = match ch { b'{' => 1, b'}' => 2, b'[' => 3, _ => 4 };
                    chk = json_tok_hash(chk, k, pos, pos + 1);
                } else if (scalar_starts & bm) != 0 {
                    let ch = *buf.get_unchecked(pos as usize);
                    tok_start = pos;
                    tok_kind = match ch { b't' => 7, b'f' => 8, b'n' => 9, _ => 6 };
                    in_token = 1;
                }
            }
            in_token = (scalar_bytes >> 31) & 1;
            base += 32;
        }
        if in_token != 0 {
            chk = json_tok_hash(chk, tok_kind, tok_start, n as u32);
        }
    }
    chk
}

// ============================================================================
// 2. CSV Parsing & Aggregation (20,000 rows x 6 columns)
// ============================================================================
fn build_csv_dataset() -> (Vec<u8>, usize) {
    let mut s = String::with_capacity(1_200_000);
    for i in 0..20_000usize {
        let _ = writeln!(
            s,
            "{},{},\"item_{}, tag_{}\",{},{},{}",
            i + 1, 1000 + (i % 900), i, i % 13, i * 7 + 1, i * 13 + 2, i * 29 + 3
        );
    }
    let len = s.len();
    let mut bytes = s.into_bytes();
    bytes.resize(len + 64, 0);
    (bytes, len)
}

fn bench_csv_idiomatic(buf: &[u8], n: usize) -> u64 {
    let buf = black_box(buf);
    let n = black_box(n);
    let mut sum = 0u64;
    let mut i = 0usize;
    while i < n {
        if buf[i] == b'"' {
            i += 1;
            let start = i;
            while i < n && buf[i] != b'"' { i += 1; }
            sum += (i - start) as u64;
            if i < n { i += 1; }
            if i < n && (buf[i] == b',' || buf[i] == b'\n') { i += 1; }
        } else {
            let mut val = 0u64;
            while i < n && buf[i] != b',' && buf[i] != b'\n' {
                val = val * 10 + (buf[i] - b'0') as u64;
                i += 1;
            }
            sum += val;
            if i < n { i += 1; }
        }
    }
    sum
}

fn bench_csv_optimized(buf: &[u8], n: usize) -> u64 {
    use std::arch::x86_64::*;
    let buf = black_box(buf);
    let n = black_box(n);
    let mut sum = 0u64;
    unsafe {
        let v_q = _mm256_set1_epi8(b'"' as i8);
        let mut p = buf.as_ptr();
        let end = p.add(n);
        while p < end {
            let mut v0 = 0u64;
            while *p != b',' { v0 = v0 * 10 + (*p - b'0') as u64; p = p.add(1); }
            p = p.add(1);
            let mut v1 = 0u64;
            while *p != b',' { v1 = v1 * 10 + (*p - b'0') as u64; p = p.add(1); }
            p = p.add(2); // skip ',"'
            let s0 = p;
            loop {
                let ch = _mm256_loadu_si256(p as *const __m256i);
                let m = _mm256_movemask_epi8(_mm256_cmpeq_epi8(ch, v_q)) as u32;
                if m != 0 { p = p.add(m.trailing_zeros() as usize); break; }
                p = p.add(32);
            }
            let slen = p.offset_from(s0) as u64;
            p = p.add(2);
            let mut v3 = 0u64;
            while *p != b',' { v3 = v3 * 10 + (*p - b'0') as u64; p = p.add(1); }
            p = p.add(1);
            let mut v4 = 0u64;
            while *p != b',' { v4 = v4 * 10 + (*p - b'0') as u64; p = p.add(1); }
            p = p.add(1);
            let mut v5 = 0u64;
            while *p != b'\n' { v5 = v5 * 10 + (*p - b'0') as u64; p = p.add(1); }
            p = p.add(1);
            sum += v0 + v1 + slen + v3 + v4 + v5;
        }
    }
    sum
}

// ============================================================================
// 3. Base64 Encode + Decode Roundtrip (128 KiB)
// ============================================================================
const B64_LEN: usize = 131_072;
const B64_ENC: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

fn make_b64_dec_table() -> [u8; 256] {
    let mut t = [0xFFu8; 256];
    for (i, &c) in B64_ENC.iter().enumerate() { t[c as usize] = i as u8; }
    t
}

#[inline(always)]
fn fnv_bytes(b: &[u8]) -> u64 {
    let mut h = 14695981039346656037u64;
    for &x in b { h = (h ^ x as u64).wrapping_mul(1099511628211); }
    h
}

fn bench_base64_idiomatic(src: &[u8], enc: &mut [u8], dec: &mut [u8], dec_tbl: &[u8; 256]) -> u64 {
    let src = black_box(src);
    let n = src.len();
    let (mut i, mut j) = (0, 0);
    while i + 3 <= n {
        let v = ((src[i] as u32) << 16) | ((src[i+1] as u32) << 8) | (src[i+2] as u32);
        enc[j] = B64_ENC[((v >> 18) & 63) as usize];
        enc[j+1] = B64_ENC[((v >> 12) & 63) as usize];
        enc[j+2] = B64_ENC[((v >> 6) & 63) as usize];
        enc[j+3] = B64_ENC[(v & 63) as usize];
        i += 3; j += 4;
    }
    if i < n {
        let b0 = src[i] as u32;
        let b1 = if i + 1 < n { src[i+1] as u32 } else { 0 };
        enc[j] = B64_ENC[(b0 >> 2) as usize];
        enc[j+1] = B64_ENC[(((b0 & 3) << 4) | (b1 >> 4)) as usize];
        enc[j+2] = if i + 1 < n { B64_ENC[((b1 & 15) << 2) as usize] } else { b'=' };
        enc[j+3] = b'=';
        j += 4;
    }
    let enc_len = j;
    let mut d = 0;
    let mut k = 0;
    while k < enc_len {
        let a = dec_tbl[enc[k] as usize] as u32;
        let b = dec_tbl[enc[k+1] as usize] as u32;
        let c = if enc[k+2] == b'=' { 0 } else { dec_tbl[enc[k+2] as usize] as u32 };
        let e = if enc[k+3] == b'=' { 0 } else { dec_tbl[enc[k+3] as usize] as u32 };
        dec[d] = ((a << 2) | (b >> 4)) as u8; d += 1;
        if enc[k+2] != b'=' { dec[d] = (((b & 15) << 4) | (c >> 2)) as u8; d += 1; }
        if enc[k+3] != b'=' { dec[d] = (((c & 3) << 6) | e) as u8; d += 1; }
        k += 4;
    }
    fnv_bytes(&dec[..d]) ^ (enc_len as u64)
}

fn bench_base64_optimized(src: &[u8], enc: &mut [u8], dec: &mut [u8], dec_tbl: &[u8; 256]) -> u64 {
    let src = black_box(src);
    let n = src.len();
    let (mut i, mut j) = (0, 0);
    unsafe {
        while i + 12 <= n {
            let v0 = ((*src.get_unchecked(i) as u32) << 16) | ((*src.get_unchecked(i+1) as u32) << 8) | (*src.get_unchecked(i+2) as u32);
            let v1 = ((*src.get_unchecked(i+3) as u32) << 16) | ((*src.get_unchecked(i+4) as u32) << 8) | (*src.get_unchecked(i+5) as u32);
            let v2 = ((*src.get_unchecked(i+6) as u32) << 16) | ((*src.get_unchecked(i+7) as u32) << 8) | (*src.get_unchecked(i+8) as u32);
            let v3 = ((*src.get_unchecked(i+9) as u32) << 16) | ((*src.get_unchecked(i+10) as u32) << 8) | (*src.get_unchecked(i+11) as u32);
            *enc.get_unchecked_mut(j)    = *B64_ENC.get_unchecked(((v0 >> 18) & 63) as usize);
            *enc.get_unchecked_mut(j+1)  = *B64_ENC.get_unchecked(((v0 >> 12) & 63) as usize);
            *enc.get_unchecked_mut(j+2)  = *B64_ENC.get_unchecked(((v0 >> 6) & 63) as usize);
            *enc.get_unchecked_mut(j+3)  = *B64_ENC.get_unchecked((v0 & 63) as usize);
            *enc.get_unchecked_mut(j+4)  = *B64_ENC.get_unchecked(((v1 >> 18) & 63) as usize);
            *enc.get_unchecked_mut(j+5)  = *B64_ENC.get_unchecked(((v1 >> 12) & 63) as usize);
            *enc.get_unchecked_mut(j+6)  = *B64_ENC.get_unchecked(((v1 >> 6) & 63) as usize);
            *enc.get_unchecked_mut(j+7)  = *B64_ENC.get_unchecked((v1 & 63) as usize);
            *enc.get_unchecked_mut(j+8)  = *B64_ENC.get_unchecked(((v2 >> 18) & 63) as usize);
            *enc.get_unchecked_mut(j+9)  = *B64_ENC.get_unchecked(((v2 >> 12) & 63) as usize);
            *enc.get_unchecked_mut(j+10) = *B64_ENC.get_unchecked(((v2 >> 6) & 63) as usize);
            *enc.get_unchecked_mut(j+11) = *B64_ENC.get_unchecked((v2 & 63) as usize);
            *enc.get_unchecked_mut(j+12) = *B64_ENC.get_unchecked(((v3 >> 18) & 63) as usize);
            *enc.get_unchecked_mut(j+13) = *B64_ENC.get_unchecked(((v3 >> 12) & 63) as usize);
            *enc.get_unchecked_mut(j+14) = *B64_ENC.get_unchecked(((v3 >> 6) & 63) as usize);
            *enc.get_unchecked_mut(j+15) = *B64_ENC.get_unchecked((v3 & 63) as usize);
            i += 12; j += 16;
        }
    }
    while i + 3 <= n {
        let v = ((src[i] as u32) << 16) | ((src[i+1] as u32) << 8) | (src[i+2] as u32);
        enc[j] = B64_ENC[((v >> 18) & 63) as usize]; enc[j+1] = B64_ENC[((v >> 12) & 63) as usize];
        enc[j+2] = B64_ENC[((v >> 6) & 63) as usize]; enc[j+3] = B64_ENC[(v & 63) as usize];
        i += 3; j += 4;
    }
    if i < n {
        let b0 = src[i] as u32;
        let b1 = if i + 1 < n { src[i+1] as u32 } else { 0 };
        enc[j] = B64_ENC[(b0 >> 2) as usize];
        enc[j+1] = B64_ENC[(((b0 & 3) << 4) | (b1 >> 4)) as usize];
        enc[j+2] = if i + 1 < n { B64_ENC[((b1 & 15) << 2) as usize] } else { b'=' };
        enc[j+3] = b'=';
        j += 4;
    }
    let enc_len = j;
    let body = if enc_len >= 4 && enc[enc_len - 1] == b'=' { enc_len - 4 } else { enc_len };
    let (mut d, mut k) = (0, 0);
    unsafe {
        while k + 16 <= body {
            let t0 = ((*dec_tbl.get_unchecked(*enc.get_unchecked(k) as usize) as u32) << 18)
                | ((*dec_tbl.get_unchecked(*enc.get_unchecked(k+1) as usize) as u32) << 12)
                | ((*dec_tbl.get_unchecked(*enc.get_unchecked(k+2) as usize) as u32) << 6)
                | (*dec_tbl.get_unchecked(*enc.get_unchecked(k+3) as usize) as u32);
            let t1 = ((*dec_tbl.get_unchecked(*enc.get_unchecked(k+4) as usize) as u32) << 18)
                | ((*dec_tbl.get_unchecked(*enc.get_unchecked(k+5) as usize) as u32) << 12)
                | ((*dec_tbl.get_unchecked(*enc.get_unchecked(k+6) as usize) as u32) << 6)
                | (*dec_tbl.get_unchecked(*enc.get_unchecked(k+7) as usize) as u32);
            let t2 = ((*dec_tbl.get_unchecked(*enc.get_unchecked(k+8) as usize) as u32) << 18)
                | ((*dec_tbl.get_unchecked(*enc.get_unchecked(k+9) as usize) as u32) << 12)
                | ((*dec_tbl.get_unchecked(*enc.get_unchecked(k+10) as usize) as u32) << 6)
                | (*dec_tbl.get_unchecked(*enc.get_unchecked(k+11) as usize) as u32);
            let t3 = ((*dec_tbl.get_unchecked(*enc.get_unchecked(k+12) as usize) as u32) << 18)
                | ((*dec_tbl.get_unchecked(*enc.get_unchecked(k+13) as usize) as u32) << 12)
                | ((*dec_tbl.get_unchecked(*enc.get_unchecked(k+14) as usize) as u32) << 6)
                | (*dec_tbl.get_unchecked(*enc.get_unchecked(k+15) as usize) as u32);
            *dec.get_unchecked_mut(d)    = (t0 >> 16) as u8; *dec.get_unchecked_mut(d+1)  = (t0 >> 8) as u8; *dec.get_unchecked_mut(d+2)  = t0 as u8;
            *dec.get_unchecked_mut(d+3)  = (t1 >> 16) as u8; *dec.get_unchecked_mut(d+4)  = (t1 >> 8) as u8; *dec.get_unchecked_mut(d+5)  = t1 as u8;
            *dec.get_unchecked_mut(d+6)  = (t2 >> 16) as u8; *dec.get_unchecked_mut(d+7)  = (t2 >> 8) as u8; *dec.get_unchecked_mut(d+8)  = t2 as u8;
            *dec.get_unchecked_mut(d+9)  = (t3 >> 16) as u8; *dec.get_unchecked_mut(d+10) = (t3 >> 8) as u8; *dec.get_unchecked_mut(d+11) = t3 as u8;
            k += 16; d += 12;
        }
    }
    while k < enc_len {
        let a = dec_tbl[enc[k] as usize] as u32;
        let b = dec_tbl[enc[k+1] as usize] as u32;
        let c = if enc[k+2] == b'=' { 0 } else { dec_tbl[enc[k+2] as usize] as u32 };
        let e = if enc[k+3] == b'=' { 0 } else { dec_tbl[enc[k+3] as usize] as u32 };
        dec[d] = ((a << 2) | (b >> 4)) as u8; d += 1;
        if enc[k+2] != b'=' { dec[d] = (((b & 15) << 4) | (c >> 2)) as u8; d += 1; }
        if enc[k+3] != b'=' { dec[d] = (((c & 3) << 6) | e) as u8; d += 1; }
        k += 4;
    }
    fnv_bytes(&dec[..d]) ^ (enc_len as u64)
}

// ============================================================================
// 4. LZ77-style Hash Compression + Decompression (128 KiB structured text)
// ============================================================================
const LZ_LEN: usize = 131_072;

fn build_lz_src() -> Vec<u8> {
    let mut out = Vec::with_capacity(LZ_LEN + 64);
    let mut id = 0usize;
    let mut line = String::new();
    while out.len() < LZ_LEN {
        line.clear();
        let _ = writeln!(
            line,
            "2026-12-03 INFO worker={:02} status=ok latency={:03}ms req={:04}",
            id % 16, (id * 37) % 250, id % 1000
        );
        let rem = LZ_LEN - out.len();
        out.extend_from_slice(&line.as_bytes()[..rem.min(line.len())]);
        id += 1;
    }
    out
}

fn bench_lz_idiomatic(src: &[u8], cmp: &mut [u8], dec: &mut [u8]) -> u64 {
    let src = black_box(src);
    let n = src.len();
    let mut htab = [-1i32; 4096];
    let (mut out, mut i, mut lit_start) = (0usize, 0usize, 0usize);
    while i + 4 <= n {
        let v = u32::from_le_bytes([src[i], src[i+1], src[i+2], src[i+3]]);
        let h = (v.wrapping_mul(2654435761) >> 20) as usize;
        let prev = htab[h];
        htab[h] = i as i32;
        if prev >= 0 {
            let p = prev as usize;
            if i - p <= 65535 && src[p..p+4] == src[i..i+4] {
                while lit_start < i {
                    let run = (i - lit_start).min(128);
                    cmp[out] = (run - 1) as u8; out += 1;
                    for k in 0..run { cmp[out] = src[lit_start + k]; out += 1; }
                    lit_start += run;
                }
                let mut mlen = 4;
                while mlen < 131 && i + mlen < n && src[p + mlen] == src[i + mlen] { mlen += 1; }
                let dist = i - p;
                cmp[out] = (128 + (mlen - 4)) as u8; out += 1;
                cmp[out] = (dist & 255) as u8; out += 1;
                cmp[out] = ((dist >> 8) & 255) as u8; out += 1;
                i += mlen;
                lit_start = i;
                continue;
            }
        }
        i += 1;
    }
    while lit_start < n {
        let run = (n - lit_start).min(128);
        cmp[out] = (run - 1) as u8; out += 1;
        for k in 0..run { cmp[out] = src[lit_start + k]; out += 1; }
        lit_start += run;
    }
    let (mut d, mut p) = (0usize, 0usize);
    while p < out {
        let tag = cmp[p]; p += 1;
        if tag < 128 {
            let run = tag as usize + 1;
            for _ in 0..run { dec[d] = cmp[p]; d += 1; p += 1; }
        } else {
            let mlen = (tag as usize - 128) + 4;
            let dist = (cmp[p] as usize) | ((cmp[p + 1] as usize) << 8);
            p += 2;
            let s = d - dist;
            for k in 0..mlen { dec[d] = dec[s + k]; d += 1; }
        }
    }
    ((out as u64).wrapping_mul(1000003)) ^ fnv_bytes(&dec[..d])
}

fn bench_lz_optimized(src: &[u8], cmp: &mut [u8], dec: &mut [u8]) -> u64 {
    let src = black_box(src);
    let n = src.len();
    let mut htab = [-1i32; 4096];
    let (mut out, mut i, mut lit_start) = (0usize, 0usize, 0usize);
    while i + 4 <= n {
        let v = u32::from_le_bytes(src[i..i+4].try_into().unwrap());
        let h = (v.wrapping_mul(2654435761) >> 20) as usize;
        let prev = htab[h];
        htab[h] = i as i32;
        if prev >= 0 {
            let p = prev as usize;
            let pv = u32::from_le_bytes(src[p..p+4].try_into().unwrap());
            if i - p <= 65535 && pv == v {
                while lit_start < i {
                    let run = (i - lit_start).min(128);
                    cmp[out] = (run - 1) as u8; out += 1;
                    cmp[out..out+run].copy_from_slice(&src[lit_start..lit_start+run]);
                    out += run; lit_start += run;
                }
                let mut mlen = 4;
                let max_len = (n - i).min(131);
                while mlen + 8 <= max_len {
                    let a = u64::from_le_bytes(src[p+mlen..p+mlen+8].try_into().unwrap());
                    let b = u64::from_le_bytes(src[i+mlen..i+mlen+8].try_into().unwrap());
                    if a != b { mlen += ((a ^ b).trailing_zeros() >> 3) as usize; break; }
                    mlen += 8;
                }
                if mlen + 8 > max_len {
                    while mlen < max_len && src[p + mlen] == src[i + mlen] { mlen += 1; }
                }
                let dist = i - p;
                cmp[out] = (128 + (mlen - 4)) as u8;
                cmp[out + 1] = (dist & 255) as u8;
                cmp[out + 2] = ((dist >> 8) & 255) as u8;
                out += 3;
                i += mlen;
                lit_start = i;
                continue;
            }
        }
        i += 1;
    }
    while lit_start < n {
        let run = (n - lit_start).min(128);
        cmp[out] = (run - 1) as u8; out += 1;
        cmp[out..out+run].copy_from_slice(&src[lit_start..lit_start+run]);
        out += run; lit_start += run;
    }
    let (mut d, mut p) = (0usize, 0usize);
    while p < out {
        let tag = cmp[p]; p += 1;
        if tag < 128 {
            let run = tag as usize + 1;
            dec[d..d+run].copy_from_slice(&cmp[p..p+run]);
            d += run; p += run;
        } else {
            let mlen = (tag as usize - 128) + 4;
            let dist = (cmp[p] as usize) | ((cmp[p + 1] as usize) << 8);
            p += 2;
            let s = d - dist;
            if dist >= mlen {
                dec.copy_within(s..s+mlen, d);
                d += mlen;
            } else {
                for k in 0..mlen { dec[d] = dec[s + k]; d += 1; }
            }
        }
    }
    ((out as u64).wrapping_mul(1000003)) ^ fnv_bytes(&dec[..d])
}

// ============================================================================
// 5. Arithmetic Expression Parser + Evaluator (5,000 expressions)
// ============================================================================
fn build_expr_dataset() -> Vec<u8> {
    let mut s = String::with_capacity(250_000);
    for i in 0..5000usize {
        let (a, b, c, d) = (10 + (i % 89), 3 + (i % 19), 1 + (i % 47), 2 + (i % 7));
        let (e, f, g, h) = (50 + (i % 50), 1 + (i % 29), 2 + (i % 13), 11 + (i % 37));
        let _ = writeln!(s, "(({}*{}-{})/{}+({}-{})*{})-({}+{})/({}+1)", a, b, c, d, e, f, g, h, a, d);
    }
    s.into_bytes()
}

struct Parser<'a> { s: &'a [u8], pos: usize }

impl<'a> Parser<'a> {
    fn factor(&mut self) -> i64 {
        if self.s[self.pos] == b'(' {
            self.pos += 1;
            let v = self.expr();
            if self.pos < self.s.len() && self.s[self.pos] == b')' { self.pos += 1; }
            return v;
        }
        if self.s[self.pos] == b'-' {
            self.pos += 1;
            return -self.factor();
        }
        let mut v = 0i64;
        while self.pos < self.s.len() && self.s[self.pos].is_ascii_digit() {
            v = v * 10 + (self.s[self.pos] - b'0') as i64;
            self.pos += 1;
        }
        v
    }
    fn term(&mut self) -> i64 {
        let mut v = self.factor();
        while self.pos < self.s.len() {
            match self.s[self.pos] {
                b'*' => { self.pos += 1; v *= self.factor(); }
                b'/' => { self.pos += 1; v /= self.factor(); }
                _ => break,
            }
        }
        v
    }
    fn expr(&mut self) -> i64 {
        let mut v = self.term();
        while self.pos < self.s.len() {
            match self.s[self.pos] {
                b'+' => { self.pos += 1; v += self.term(); }
                b'-' => { self.pos += 1; v -= self.term(); }
                _ => break,
            }
        }
        v
    }
}

fn bench_expr_idiomatic(buf: &[u8]) -> u64 {
    let mut p = Parser { s: black_box(buf), pos: 0 };
    let mut sum = 0i64;
    while p.pos < p.s.len() {
        sum += p.expr() + 100_000;
        if p.pos < p.s.len() && p.s[p.pos] == b'\n' { p.pos += 1; }
    }
    sum as u64
}

#[inline(always)]
fn apply_op(vals: &mut [i64; 32], vp: &mut usize, op: u8) {
    *vp -= 1; let r = vals[*vp];
    *vp -= 1; let l = vals[*vp];
    vals[*vp] = match op { b'+' => l + r, b'-' => l - r, b'*' => l * r, _ => l / r };
    *vp += 1;
}

fn bench_expr_optimized(s: &[u8]) -> u64 {
    let s = black_box(s);
    let n = s.len();
    let mut vals = [0i64; 32];
    let mut ops = [0u8; 32];
    let mut sum = 0i64;
    let mut i = 0usize;
    while i < n {
        let (mut vp, mut op) = (0usize, 0usize);
        while i < n && s[i] != b'\n' {
            let c = s[i];
            if c.is_ascii_digit() {
                let mut v = (c - b'0') as i64;
                i += 1;
                while i < n && s[i].is_ascii_digit() { v = v * 10 + (s[i] - b'0') as i64; i += 1; }
                vals[vp] = v; vp += 1;
            } else if c == b'(' {
                ops[op] = b'('; op += 1; i += 1;
            } else if c == b')' {
                while op > 0 && ops[op - 1] != b'(' { op -= 1; apply_op(&mut vals, &mut vp, ops[op]); }
                if op > 0 { op -= 1; }
                i += 1;
            } else {
                let prec = if c == b'*' || c == b'/' { 2 } else { 1 };
                while op > 0 && ops[op - 1] != b'(' {
                    let p2 = if ops[op - 1] == b'*' || ops[op - 1] == b'/' { 2 } else { 1 };
                    if p2 >= prec { op -= 1; apply_op(&mut vals, &mut vp, ops[op]); }
                    else { break; }
                }
                ops[op] = c; op += 1; i += 1;
            }
        }
        while op > 0 { op -= 1; apply_op(&mut vals, &mut vp, ops[op]); }
        sum += vals[0] + 100_000;
        if i < n { i += 1; }
    }
    sum as u64
}

fn main() {
    let json_buf = build_json_dataset();
    let json_len = json_buf.len() - 64;
    let (csv_buf, csv_len) = build_csv_dataset();
    let b64_src: Vec<u8> = (0..B64_LEN).map(|i| (((i * 131 + 17) ^ (i >> 4)) & 255) as u8).collect();
    let mut b64_enc = vec![0u8; (B64_LEN / 3 + 2) * 4];
    let mut b64_dec = vec![0u8; B64_LEN + 16];
    let b64_dec_tbl = make_b64_dec_table();
    let lz_src = build_lz_src();
    let mut lz_cmp = vec![0u8; LZ_LEN * 2];
    let mut lz_dec = vec![0u8; LZ_LEN + 16];
    let expr_buf = build_expr_dataset();

    bench_run("json_parse", "idiomatic", || bench_json_idiomatic(&json_buf, json_len), 15_000_000, 15);
    bench_run("json_parse", "optimized", || bench_json_optimized(&json_buf, json_len), 15_000_000, 15);
    bench_run("csv_parse", "idiomatic", || bench_csv_idiomatic(&csv_buf, csv_len), 15_000_000, 15);
    bench_run("csv_parse", "optimized", || bench_csv_optimized(&csv_buf, csv_len), 15_000_000, 15);
    bench_run("base64", "idiomatic", || bench_base64_idiomatic(&b64_src, &mut b64_enc, &mut b64_dec, &b64_dec_tbl), 15_000_000, 15);
    bench_run("base64", "optimized", || bench_base64_optimized(&b64_src, &mut b64_enc, &mut b64_dec, &b64_dec_tbl), 15_000_000, 15);
    bench_run("lz_compress", "idiomatic", || bench_lz_idiomatic(&lz_src, &mut lz_cmp, &mut lz_dec), 15_000_000, 15);
    bench_run("lz_compress", "optimized", || bench_lz_optimized(&lz_src, &mut lz_cmp, &mut lz_dec), 15_000_000, 15);
    bench_run("expr_eval", "idiomatic", || bench_expr_idiomatic(&expr_buf), 15_000_000, 15);
    bench_run("expr_eval", "optimized", || bench_expr_optimized(&expr_buf), 15_000_000, 15);
}

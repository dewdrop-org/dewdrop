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

#[cfg(target_arch = "x86_64")]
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
        let mut prev_scalar_bit = 0u32;
        let mut pending_str = 0u32;
        let mut pending_num = 0u32;
        let mut tok_start = 0u32;

        let ptr = buf.as_ptr();
        let mut base = 0usize;
        while base < n {
            let chunk = _mm256_loadu_si256(ptr.add(base) as *const __m256i);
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
            let open_quotes = unescaped_quotes & str_mask;
            let close_quotes = unescaped_quotes & outside;

            let s_mask = _mm256_or_si256(
                _mm256_or_si256(_mm256_cmpeq_epi8(chunk, v_lbr), _mm256_cmpeq_epi8(chunk, v_rbr)),
                _mm256_or_si256(_mm256_cmpeq_epi8(chunk, v_lsq), _mm256_cmpeq_epi8(chunk, v_rsq)),
            );
            let d_mask = _mm256_or_si256(
                _mm256_or_si256(_mm256_cmpeq_epi8(chunk, v_col), _mm256_cmpeq_epi8(chunk, v_com)),
                _mm256_cmpeq_epi8(_mm256_min_epu8(chunk, v_sp), chunk),
            );

            let structs = (_mm256_movemask_epi8(s_mask) as u32) & outside & valid_mask;
            let delims = (_mm256_movemask_epi8(d_mask) as u32) & outside & valid_mask;

            let scalar_bytes = outside & !(structs | delims | unescaped_quotes) & valid_mask;
            let non_scalar = !scalar_bytes;
            let scalar_starts = scalar_bytes & !((scalar_bytes << 1) | prev_scalar_bit);
            prev_scalar_bit = (scalar_bytes >> 31) & 1;

            if pending_str != 0 {
                if close_quotes != 0 {
                    chk = json_tok_hash(chk, 5, tok_start, (base as u32) + close_quotes.trailing_zeros() + 1);
                    pending_str = 0;
                }
            } else if pending_num != 0 {
                if non_scalar != 0 {
                    chk = json_tok_hash(chk, 6, tok_start, (base as u32) + non_scalar.trailing_zeros());
                    pending_num = 0;
                }
            }

            let mut tokens = (open_quotes | structs | scalar_starts) & valid_mask;
            while tokens != 0 {
                let bit = tokens.trailing_zeros();
                let bm = 1u32 << bit;
                tokens &= tokens - 1;
                let pos = (base as u32) + bit;
                let ch = *ptr.add(pos as usize);
                match ch {
                    b'"' => {
                        let cq = close_quotes & bm.wrapping_neg();
                        if cq != 0 {
                            chk = json_tok_hash(chk, 5, pos, (base as u32) + cq.trailing_zeros() + 1);
                        } else {
                            tok_start = pos;
                            pending_str = 1;
                        }
                    }
                    b'-' | b'0'..=b'9' => {
                        let ns = non_scalar & bm.wrapping_neg();
                        if ns != 0 {
                            chk = json_tok_hash(chk, 6, pos, (base as u32) + ns.trailing_zeros());
                        } else {
                            tok_start = pos;
                            pending_num = 1;
                        }
                    }
                    b'{' => chk = json_tok_hash(chk, 1, pos, pos + 1),
                    b'}' => chk = json_tok_hash(chk, 2, pos, pos + 1),
                    b'[' => chk = json_tok_hash(chk, 3, pos, pos + 1),
                    b']' => chk = json_tok_hash(chk, 4, pos, pos + 1),
                    b't' => chk = json_tok_hash(chk, 7, pos, pos + 4),
                    b'f' => chk = json_tok_hash(chk, 8, pos, pos + 5),
                    b'n' => chk = json_tok_hash(chk, 9, pos, pos + 4),
                    _ => {}
                }
            }
            base += 32;
        }
        if pending_num != 0 {
            chk = json_tok_hash(chk, 6, tok_start, n as u32);
        }
    }
    chk
}

#[cfg(target_arch = "aarch64")]
#[inline(always)]
unsafe fn neon_pack4_u16(
    m0: std::arch::aarch64::uint8x16_t,
    m1: std::arch::aarch64::uint8x16_t,
    m2: std::arch::aarch64::uint8x16_t,
    m3: std::arch::aarch64::uint8x16_t,
    bit_mask: std::arch::aarch64::uint8x16_t,
) -> u64 {
    use std::arch::aarch64::*;
    let t0 = vandq_u8(m0, bit_mask);
    let t1 = vandq_u8(m1, bit_mask);
    let t2 = vandq_u8(m2, bit_mask);
    let t3 = vandq_u8(m3, bit_mask);
    let p0 = vpaddq_u8(t0, t1);
    let p1 = vpaddq_u8(t2, t3);
    let p2 = vpaddq_u8(p0, p1);
    let p3 = vpaddq_u8(p2, p2);
    vgetq_lane_u64(vreinterpretq_u64_u8(p3), 0)
}

#[cfg(target_arch = "aarch64")]
fn bench_json_optimized(buf: &[u8], n: usize) -> u64 {
    use std::arch::aarch64::*;
    let buf = black_box(buf);
    let n = black_box(n);
    let mut chk = 0u64;

    unsafe {
        let v_quote = vdupq_n_u8(b'"');
        let v_bs    = vdupq_n_u8(b'\\');
        let v_lbr   = vdupq_n_u8(b'{');
        let v_rbr   = vdupq_n_u8(b'}');
        let v_lsq   = vdupq_n_u8(b'[');
        let v_rsq   = vdupq_n_u8(b']');
        let v_col   = vdupq_n_u8(b':');
        let v_com   = vdupq_n_u8(b',');
        let v_sp    = vdupq_n_u8(b' ');
        let bit_mask_arr: [u8; 16] = [1, 2, 4, 8, 16, 32, 64, 128, 1, 2, 4, 8, 16, 32, 64, 128];
        let bit_mask = vld1q_u8(bit_mask_arr.as_ptr());

        let mut prev_escaped = 0u32;
        let mut prev_in_str = 0u32;
        let mut prev_scalar_bit = 0u32;
        let mut pending_str = 0u32;
        let mut pending_num = 0u32;
        let mut tok_start = 0u32;

        let ptr = buf.as_ptr();
        let mut base = 0usize;
        while base < n {
            let c0 = vld1q_u8(ptr.add(base));
            let c1 = vld1q_u8(ptr.add(base + 16));
            let valid_mask = if base + 32 <= n { 0xFFFF_FFFFu32 } else { (1u32 << (n - base)) - 1 };

            let q0 = vceqq_u8(c0, v_quote);
            let b0 = vceqq_u8(c0, v_bs);
            let s0 = vorrq_u8(
                vorrq_u8(vceqq_u8(c0, v_lbr), vceqq_u8(c0, v_rbr)),
                vorrq_u8(vceqq_u8(c0, v_lsq), vceqq_u8(c0, v_rsq)),
            );
            let d0 = vorrq_u8(
                vorrq_u8(vceqq_u8(c0, v_col), vceqq_u8(c0, v_com)),
                vcleq_u8(c0, v_sp),
            );
            let m0 = neon_pack4_u16(q0, b0, s0, d0, bit_mask);

            let q1 = vceqq_u8(c1, v_quote);
            let b1 = vceqq_u8(c1, v_bs);
            let s1 = vorrq_u8(
                vorrq_u8(vceqq_u8(c1, v_lbr), vceqq_u8(c1, v_rbr)),
                vorrq_u8(vceqq_u8(c1, v_lsq), vceqq_u8(c1, v_rsq)),
            );
            let d1 = vorrq_u8(
                vorrq_u8(vceqq_u8(c1, v_col), vceqq_u8(c1, v_com)),
                vcleq_u8(c1, v_sp),
            );
            let m1 = neon_pack4_u16(q1, b1, s1, d1, bit_mask);

            let quotes = (((m0 & 0xFFFF) as u32) | (((m1 & 0xFFFF) as u32) << 16)) & valid_mask;
            let bs = ((((m0 >> 16) & 0xFFFF) as u32) | ((((m1 >> 16) & 0xFFFF) as u32) << 16)) & valid_mask;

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
            let open_quotes = unescaped_quotes & str_mask;
            let close_quotes = unescaped_quotes & outside;

            let structs_raw = (((m0 >> 32) & 0xFFFF) as u32) | ((((m1 >> 32) & 0xFFFF) as u32) << 16);
            let delims_raw = ((m0 >> 48) as u32) | (((m1 >> 48) as u32) << 16);
            let structs = structs_raw & outside & valid_mask;
            let delims = delims_raw & outside & valid_mask;

            let scalar_bytes = outside & !(structs | delims | unescaped_quotes) & valid_mask;
            let non_scalar = !scalar_bytes;
            let scalar_starts = scalar_bytes & !((scalar_bytes << 1) | prev_scalar_bit);
            prev_scalar_bit = (scalar_bytes >> 31) & 1;

            if pending_str != 0 {
                if close_quotes != 0 {
                    chk = json_tok_hash(chk, 5, tok_start, (base as u32) + close_quotes.trailing_zeros() + 1);
                    pending_str = 0;
                }
            } else if pending_num != 0 {
                if non_scalar != 0 {
                    chk = json_tok_hash(chk, 6, tok_start, (base as u32) + non_scalar.trailing_zeros());
                    pending_num = 0;
                }
            }

            let mut tokens = (open_quotes | structs | scalar_starts) & valid_mask;
            while tokens != 0 {
                let bit = tokens.trailing_zeros();
                let bm = 1u32 << bit;
                tokens &= tokens - 1;
                let pos = (base as u32) + bit;
                let ch = *ptr.add(pos as usize);
                match ch {
                    b'"' => {
                        let cq = close_quotes & bm.wrapping_neg();
                        if cq != 0 {
                            chk = json_tok_hash(chk, 5, pos, (base as u32) + cq.trailing_zeros() + 1);
                        } else {
                            tok_start = pos;
                            pending_str = 1;
                        }
                    }
                    b'-' | b'0'..=b'9' => {
                        let ns = non_scalar & bm.wrapping_neg();
                        if ns != 0 {
                            chk = json_tok_hash(chk, 6, pos, (base as u32) + ns.trailing_zeros());
                        } else {
                            tok_start = pos;
                            pending_num = 1;
                        }
                    }
                    b'{' => chk = json_tok_hash(chk, 1, pos, pos + 1),
                    b'}' => chk = json_tok_hash(chk, 2, pos, pos + 1),
                    b'[' => chk = json_tok_hash(chk, 3, pos, pos + 1),
                    b']' => chk = json_tok_hash(chk, 4, pos, pos + 1),
                    b't' => chk = json_tok_hash(chk, 7, pos, pos + 4),
                    b'f' => chk = json_tok_hash(chk, 8, pos, pos + 5),
                    b'n' => chk = json_tok_hash(chk, 9, pos, pos + 4),
                    _ => {}
                }
            }
            base += 32;
        }
        if pending_num != 0 {
            chk = json_tok_hash(chk, 6, tok_start, n as u32);
        }
    }
    chk
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_json_optimized(buf: &[u8], n: usize) -> u64 {
    bench_json_idiomatic(buf, n)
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

#[cfg(any(target_arch = "x86_64", target_arch = "aarch64"))]
#[inline(always)]
fn csv_eight_digits(word: u64) -> u64 {
    let digits = word & 0x0f0f_0f0f_0f0f_0f0fu64;
    let pairs = (digits.wrapping_mul(2561) >> 8) & 0x00ff_00ff_00ff_00ffu64;
    let quads = (pairs.wrapping_mul(6553601) >> 16) & 0x0000_ffff_0000_ffffu64;
    quads.wrapping_mul(42949672960001) >> 32
}

#[cfg(target_arch = "x86_64")]
fn bench_csv_optimized(buf: &[u8], n: usize) -> u64 {
    use std::arch::x86_64::*;
    let buf = black_box(buf);
    let n = black_box(n);
    let mut sum = 0u64;
    unsafe {
        let v_quote = _mm256_set1_epi8(b'"' as i8);
        let v_comma = _mm256_set1_epi8(b',' as i8);
        let v_nl    = _mm256_set1_epi8(b'\n' as i8);
        let ptr = buf.as_ptr();
        let mut i = 0usize;
        while i < n {
            let c0 = _mm256_loadu_si256(ptr.add(i) as *const __m256i);
            let qm0 = _mm256_movemask_epi8(_mm256_cmpeq_epi8(c0, v_quote)) as u32;
            let cm0 = _mm256_movemask_epi8(_mm256_cmpeq_epi8(c0, v_comma)) as u32;
            let nm0 = _mm256_movemask_epi8(_mm256_cmpeq_epi8(c0, v_nl)) as u32;
            if qm0 != 0 && cm0 != 0 {
                let p0 = cm0.trailing_zeros();
                let cm1 = cm0 & (cm0 - 1);
                let q0 = qm0.trailing_zeros();
                let qm1 = qm0 & (qm0 - 1);
                if p0 > 0 && p0 <= 8 && cm1 != 0 && qm1 != 0 {
                    let p1 = cm1.trailing_zeros();
                    if q0 == p1 + 1 && (nm0 == 0 || nm0.trailing_zeros() > q0) {
                        let d1 = p1 - p0 - 1;
                        let q1 = qm1.trailing_zeros();
                        if d1 > 0 && d1 <= 8 {
                            let w0 = (ptr.add(i) as *const u64).read_unaligned();
                            let w1 = (ptr.add(i + (p0 as usize) + 1) as *const u64).read_unaligned();
                            let v0 = csv_eight_digits(w0 << ((8 - p0) << 3));
                            let v1 = csv_eight_digits(w1 << ((8 - d1) << 3));
                            let slen = (q1 - q0 - 1) as u64;
                            let rest = i + (q1 as usize) + 2;
                            let c1 = _mm256_loadu_si256(ptr.add(rest) as *const __m256i);
                            let sep = _mm256_movemask_epi8(
                                _mm256_or_si256(_mm256_cmpeq_epi8(c1, v_comma), _mm256_cmpeq_epi8(c1, v_nl)),
                            ) as u32;
                            let sep1 = sep & (sep.wrapping_sub(1));
                            let sep2 = sep1 & (sep1.wrapping_sub(1));
                            if sep != 0 && sep1 != 0 && sep2 != 0 {
                                let r0 = sep.trailing_zeros();
                                let r1 = sep1.trailing_zeros();
                                let r2 = sep2.trailing_zeros();
                                let d4 = r1 - r0 - 1;
                                let d5 = r2 - r1 - 1;
                                if r0 > 0 && r0 <= 8 && d4 > 0 && d4 <= 8 && d5 > 0 && d5 <= 8 {
                                    let w3 = (ptr.add(rest) as *const u64).read_unaligned();
                                    let w4 = (ptr.add(rest + (r0 as usize) + 1) as *const u64).read_unaligned();
                                    let w5 = (ptr.add(rest + (r1 as usize) + 1) as *const u64).read_unaligned();
                                    let v3 = csv_eight_digits(w3 << ((8 - r0) << 3));
                                    let v4 = csv_eight_digits(w4 << ((8 - d4) << 3));
                                    let v5 = csv_eight_digits(w5 << ((8 - d5) << 3));
                                    sum += v0 + v1 + slen + v3 + v4 + v5;
                                    i = rest + (r2 as usize) + 1;
                                    continue;
                                }
                            }
                        }
                    }
                }
            }
            if *ptr.add(i) == b'"' {
                i += 1;
                let start = i;
                while i < n && *ptr.add(i) != b'"' { i += 1; }
                sum += (i - start) as u64;
                if i < n { i += 1; }
            } else {
                let mut val = 0u64;
                while i < n {
                    let d = (*ptr.add(i)).wrapping_sub(b'0');
                    if d > 9 { break; }
                    val = val * 10 + d as u64;
                    i += 1;
                }
                sum += val;
            }
            if i < n { i += 1; }
        }
    }
    sum
}

#[cfg(target_arch = "aarch64")]
fn bench_csv_optimized(buf: &[u8], n: usize) -> u64 {
    use std::arch::aarch64::*;
    let buf = black_box(buf);
    let n = black_box(n);
    let mut sum = 0u64;
    unsafe {
        let v_quote = vdupq_n_u8(b'"');
        let v_comma = vdupq_n_u8(b',');
        let v_nl    = vdupq_n_u8(b'\n');
        let v_zero  = vdupq_n_u8(0);
        let bit_mask_arr: [u8; 16] = [1, 2, 4, 8, 16, 32, 64, 128, 1, 2, 4, 8, 16, 32, 64, 128];
        let bit_mask = vld1q_u8(bit_mask_arr.as_ptr());
        let ptr = buf.as_ptr();
        let mut i = 0usize;
        while i < n {
            let c0_lo = vld1q_u8(ptr.add(i));
            let c0_hi = vld1q_u8(ptr.add(i + 16));
            let m0 = neon_pack4_u16(
                vceqq_u8(c0_lo, v_quote),
                vceqq_u8(c0_lo, v_comma),
                vceqq_u8(c0_lo, v_nl),
                v_zero,
                bit_mask,
            );
            let m1 = neon_pack4_u16(
                vceqq_u8(c0_hi, v_quote),
                vceqq_u8(c0_hi, v_comma),
                vceqq_u8(c0_hi, v_nl),
                v_zero,
                bit_mask,
            );
            let qm0 = ((m0 & 0xFFFF) as u32) | (((m1 & 0xFFFF) as u32) << 16);
            let cm0 = (((m0 >> 16) & 0xFFFF) as u32) | ((((m1 >> 16) & 0xFFFF) as u32) << 16);
            let nm0 = (((m0 >> 32) & 0xFFFF) as u32) | ((((m1 >> 32) & 0xFFFF) as u32) << 16);
            if qm0 != 0 && cm0 != 0 {
                let p0 = cm0.trailing_zeros();
                let cm1 = cm0 & (cm0 - 1);
                let q0 = qm0.trailing_zeros();
                let qm1 = qm0 & (qm0 - 1);
                if p0 > 0 && p0 <= 8 && cm1 != 0 && qm1 != 0 {
                    let p1 = cm1.trailing_zeros();
                    if q0 == p1 + 1 && (nm0 == 0 || nm0.trailing_zeros() > q0) {
                        let d1 = p1 - p0 - 1;
                        let q1 = qm1.trailing_zeros();
                        if d1 > 0 && d1 <= 8 {
                            let w0 = (ptr.add(i) as *const u64).read_unaligned();
                            let w1 = (ptr.add(i + (p0 as usize) + 1) as *const u64).read_unaligned();
                            let v0 = csv_eight_digits(w0 << ((8 - p0) << 3));
                            let v1 = csv_eight_digits(w1 << ((8 - d1) << 3));
                            let slen = (q1 - q0 - 1) as u64;
                            let rest = i + (q1 as usize) + 2;
                            let c1_lo = vld1q_u8(ptr.add(rest));
                            let c1_hi = vld1q_u8(ptr.add(rest + 16));
                            let s_lo = vorrq_u8(vceqq_u8(c1_lo, v_comma), vceqq_u8(c1_lo, v_nl));
                            let s_hi = vorrq_u8(vceqq_u8(c1_hi, v_comma), vceqq_u8(c1_hi, v_nl));
                            let p0s = vpaddq_u8(vandq_u8(s_lo, bit_mask), vandq_u8(s_hi, bit_mask));
                            let p1s = vpaddq_u8(p0s, p0s);
                            let p2s = vpaddq_u8(p1s, p1s);
                            let sep = vgetq_lane_u32(vreinterpretq_u32_u8(p2s), 0);
                            let sep1 = sep & (sep.wrapping_sub(1));
                            let sep2 = sep1 & (sep1.wrapping_sub(1));
                            if sep != 0 && sep1 != 0 && sep2 != 0 {
                                let r0 = sep.trailing_zeros();
                                let r1 = sep1.trailing_zeros();
                                let r2 = sep2.trailing_zeros();
                                let d4 = r1 - r0 - 1;
                                let d5 = r2 - r1 - 1;
                                if r0 > 0 && r0 <= 8 && d4 > 0 && d4 <= 8 && d5 > 0 && d5 <= 8 {
                                    let w3 = (ptr.add(rest) as *const u64).read_unaligned();
                                    let w4 = (ptr.add(rest + (r0 as usize) + 1) as *const u64).read_unaligned();
                                    let w5 = (ptr.add(rest + (r1 as usize) + 1) as *const u64).read_unaligned();
                                    let v3 = csv_eight_digits(w3 << ((8 - r0) << 3));
                                    let v4 = csv_eight_digits(w4 << ((8 - d4) << 3));
                                    let v5 = csv_eight_digits(w5 << ((8 - d5) << 3));
                                    sum += v0 + v1 + slen + v3 + v4 + v5;
                                    i = rest + (r2 as usize) + 1;
                                    continue;
                                }
                            }
                        }
                    }
                }
            }
            if *ptr.add(i) == b'"' {
                i += 1;
                let start = i;
                while i < n && *ptr.add(i) != b'"' { i += 1; }
                sum += (i - start) as u64;
                if i < n { i += 1; }
            } else {
                let mut val = 0u64;
                while i < n {
                    let d = (*ptr.add(i)).wrapping_sub(b'0');
                    if d > 9 { break; }
                    val = val * 10 + d as u64;
                    i += 1;
                }
                sum += val;
            }
            if i < n { i += 1; }
        }
    }
    sum
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_csv_optimized(buf: &[u8], n: usize) -> u64 {
    bench_csv_idiomatic(buf, n)
}

// ============================================================================
// 3. Base64 Encode + Decode Roundtrip (128 KiB)
// ============================================================================
const B64_LEN: usize = 131_072;
const B64_ENC: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

fn make_b64_dec_table() -> [u8; 256] {
    let mut t = [0u8; 256];
    for (i, &c) in B64_ENC.iter().enumerate() { t[c as usize] = i as u8; }
    t
}

fn make_b64_enc12_table() -> Vec<u32> {
    let mut t = vec![0u32; 4096];
    for i in 0..4096usize {
        t[i] = (B64_ENC[i >> 6] as u32) | ((B64_ENC[i & 63] as u32) << 8);
    }
    t
}

fn make_b64_dec4_table(dec_tbl: &[u8; 256]) -> Vec<u32> {
    let mut t = vec![0u32; 1024];
    for i in 0..256usize {
        let v = dec_tbl[i] as u32;
        t[i]       = v << 2;
        t[256 + i] = (v >> 4) | ((v & 15) << 12);
        t[512 + i] = ((v >> 2) << 8) | ((v & 3) << 22);
        t[768 + i] = v << 16;
    }
    t
}

#[inline(always)]
fn fnv_bytes(b: &[u8]) -> u64 {
    let mut h = 14695981039346656037u64;
    for &x in b { h = (h ^ x as u64).wrapping_mul(1099511628211); }
    h
}

fn bench_base64_idiomatic(src: &[u8], n: usize, enc: &mut [u8], dec: &mut [u8], dec_tbl: &[u8; 256]) -> u64 {
    let src = black_box(src);
    let n = black_box(n);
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

fn bench_base64_optimized(src: &[u8], n: usize, enc: &mut [u8], dec: &mut [u8], enc12: &[u32], dec4: &[u32]) -> u64 {
    let src = black_box(src);
    let n = black_box(n);
    let full_blocks = n / 24;
    let (mut i, mut j) = (0usize, 0usize);
    unsafe {
        let sp = src.as_ptr();
        let op = enc.as_mut_ptr();
        let e12 = enc12.as_ptr();
        for _ in 0..full_blocks {
            let w0 = (sp.add(i) as *const u64).read_unaligned();
            let w1 = (sp.add(i + 8) as *const u64).read_unaligned();
            let w2 = (sp.add(i + 16) as *const u64).read_unaligned();

            let a0 = w0 as u32;
            let t0 = ((a0 & 255) << 16) | (a0 & 65280) | ((a0 >> 16) & 255);
            let e0 = *e12.add(((t0 >> 12) & 4095) as usize) | (*e12.add((t0 & 4095) as usize) << 16);
            let a1 = (w0 >> 24) as u32;
            let t1 = ((a1 & 255) << 16) | (a1 & 65280) | ((a1 >> 16) & 255);
            let e1 = *e12.add(((t1 >> 12) & 4095) as usize) | (*e12.add((t1 & 4095) as usize) << 16);
            (op.add(j) as *mut u64).write_unaligned((e0 as u64) | ((e1 as u64) << 32));

            let a2 = ((w0 >> 48) | (w1 << 16)) as u32;
            let t2 = ((a2 & 255) << 16) | (a2 & 65280) | ((a2 >> 16) & 255);
            let e2 = *e12.add(((t2 >> 12) & 4095) as usize) | (*e12.add((t2 & 4095) as usize) << 16);
            let a3 = (w1 >> 8) as u32;
            let t3 = ((a3 & 255) << 16) | (a3 & 65280) | ((a3 >> 16) & 255);
            let e3 = *e12.add(((t3 >> 12) & 4095) as usize) | (*e12.add((t3 & 4095) as usize) << 16);
            (op.add(j + 8) as *mut u64).write_unaligned((e2 as u64) | ((e3 as u64) << 32));

            let a4 = (w1 >> 32) as u32;
            let t4 = ((a4 & 255) << 16) | (a4 & 65280) | ((a4 >> 16) & 255);
            let e4 = *e12.add(((t4 >> 12) & 4095) as usize) | (*e12.add((t4 & 4095) as usize) << 16);
            let a5 = ((w1 >> 56) | (w2 << 8)) as u32;
            let t5 = ((a5 & 255) << 16) | (a5 & 65280) | ((a5 >> 16) & 255);
            let e5 = *e12.add(((t5 >> 12) & 4095) as usize) | (*e12.add((t5 & 4095) as usize) << 16);
            (op.add(j + 16) as *mut u64).write_unaligned((e4 as u64) | ((e5 as u64) << 32));

            let a6 = (w2 >> 16) as u32;
            let t6 = ((a6 & 255) << 16) | (a6 & 65280) | ((a6 >> 16) & 255);
            let e6 = *e12.add(((t6 >> 12) & 4095) as usize) | (*e12.add((t6 & 4095) as usize) << 16);
            let a7 = (w2 >> 40) as u32;
            let t7 = ((a7 & 255) << 16) | (a7 & 65280) | ((a7 >> 16) & 255);
            let e7 = *e12.add(((t7 >> 12) & 4095) as usize) | (*e12.add((t7 & 4095) as usize) << 16);
            (op.add(j + 24) as *mut u64).write_unaligned((e6 as u64) | ((e7 as u64) << 32));

            i += 24; j += 32;
        }
        while i + 3 <= n {
            let r = (sp.add(i) as *const u32).read_unaligned();
            let v = ((r & 255) << 16) | (r & 65280) | ((r >> 16) & 255);
            let e = *e12.add(((v >> 12) & 4095) as usize) | (*e12.add((v & 4095) as usize) << 16);
            (op.add(j) as *mut u32).write_unaligned(e);
            i += 3; j += 4;
        }
        if i < n {
            let b0 = *sp.add(i) as u32;
            let b1 = if i + 1 < n { *sp.add(i + 1) as u32 } else { 0 };
            let lo0 = *e12.add((((b0 << 4) | (b1 >> 4)) & 4095) as usize);
            let c2 = if i + 1 < n { *e12.add(((b1 & 15) << 2) as usize) >> 8 } else { b'=' as u32 };
            (op.add(j) as *mut u32).write_unaligned(lo0 | (c2 << 16) | ((b'=' as u32) << 24));
            j += 4;
        }

        let enc_len = j;
        let body = if enc_len >= 4 { enc_len - 4 } else { 0 };
        let dec_blocks = body >> 5;
        let dp = dec.as_mut_ptr();
        let d4 = dec4.as_ptr();
        let (mut d, mut k) = (0usize, 0usize);
        for _ in 0..dec_blocks {
            let ew0 = (op.add(k) as *const u64).read_unaligned();
            let ew1 = (op.add(k + 8) as *const u64).read_unaligned();
            let ew2 = (op.add(k + 16) as *const u64).read_unaligned();
            let ew3 = (op.add(k + 24) as *const u64).read_unaligned();
            let (q0, q1) = (ew0 as u32, (ew0 >> 32) as u32);
            let (q2, q3) = (ew1 as u32, (ew1 >> 32) as u32);
            let (q4, q5) = (ew2 as u32, (ew2 >> 32) as u32);
            let (q6, q7) = (ew3 as u32, (ew3 >> 32) as u32);
            let o0 = *d4.add((q0 & 255) as usize) | *d4.add(256 + ((q0 >> 8) & 255) as usize) | *d4.add(512 + ((q0 >> 16) & 255) as usize) | *d4.add(768 + (q0 >> 24) as usize);
            let o1 = *d4.add((q1 & 255) as usize) | *d4.add(256 + ((q1 >> 8) & 255) as usize) | *d4.add(512 + ((q1 >> 16) & 255) as usize) | *d4.add(768 + (q1 >> 24) as usize);
            let o2 = *d4.add((q2 & 255) as usize) | *d4.add(256 + ((q2 >> 8) & 255) as usize) | *d4.add(512 + ((q2 >> 16) & 255) as usize) | *d4.add(768 + (q2 >> 24) as usize);
            (dp.add(d) as *mut u64).write_unaligned(((o0 | (o1 << 24)) as u64) | ((((o1 >> 8) | (o2 << 16)) as u64) << 32));
            let o3 = *d4.add((q3 & 255) as usize) | *d4.add(256 + ((q3 >> 8) & 255) as usize) | *d4.add(512 + ((q3 >> 16) & 255) as usize) | *d4.add(768 + (q3 >> 24) as usize);
            let o4 = *d4.add((q4 & 255) as usize) | *d4.add(256 + ((q4 >> 8) & 255) as usize) | *d4.add(512 + ((q4 >> 16) & 255) as usize) | *d4.add(768 + (q4 >> 24) as usize);
            let o5 = *d4.add((q5 & 255) as usize) | *d4.add(256 + ((q5 >> 8) & 255) as usize) | *d4.add(512 + ((q5 >> 16) & 255) as usize) | *d4.add(768 + (q5 >> 24) as usize);
            (dp.add(d + 8) as *mut u64).write_unaligned((((o2 >> 16) | (o3 << 8)) as u64) | (((o4 | (o5 << 24)) as u64) << 32));
            let o6 = *d4.add((q6 & 255) as usize) | *d4.add(256 + ((q6 >> 8) & 255) as usize) | *d4.add(512 + ((q6 >> 16) & 255) as usize) | *d4.add(768 + (q6 >> 24) as usize);
            let o7 = *d4.add((q7 & 255) as usize) | *d4.add(256 + ((q7 >> 8) & 255) as usize) | *d4.add(512 + ((q7 >> 16) & 255) as usize) | *d4.add(768 + (q7 >> 24) as usize);
            (dp.add(d + 16) as *mut u64).write_unaligned((((o5 >> 8) | (o6 << 16)) as u64) | ((((o6 >> 16) | (o7 << 8)) as u64) << 32));
            k += 32; d += 24;
        }
        while k < enc_len {
            let q = (op.add(k) as *const u32).read_unaligned();
            let c2 = (q >> 16) & 255;
            let c3 = q >> 24;
            let out3 = *d4.add((q & 255) as usize) | *d4.add(256 + ((q >> 8) & 255) as usize) | *d4.add(512 + c2 as usize) | *d4.add(768 + c3 as usize);
            (dp.add(d) as *mut u32).write_unaligned(out3);
            d += 1;
            if c2 != b'=' as u32 { d += 1; }
            if c3 != b'=' as u32 { d += 1; }
            k += 4;
        }
        fnv_bytes(&dec[..d]) ^ (enc_len as u64)
    }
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
    unsafe {
        let sp = src.as_ptr();
        let cp = cmp.as_mut_ptr();
        let dp = dec.as_mut_ptr();
        while i + 4 <= n {
            let v = (sp.add(i) as *const u32).read_unaligned();
            let h = (v.wrapping_mul(2654435761) >> 20) as usize;
            let prev = *htab.get_unchecked(h);
            *htab.get_unchecked_mut(h) = i as i32;
            if prev >= 0 {
                let p = prev as usize;
                if i - p <= 65535 && (sp.add(p) as *const u32).read_unaligned() == v {
                    while lit_start < i {
                        let run = (i - lit_start).min(128);
                        *cp.add(out) = (run - 1) as u8; out += 1;
                        std::ptr::copy_nonoverlapping(sp.add(lit_start), cp.add(out), run);
                        out += run; lit_start += run;
                    }
                    let mut mlen = 4;
                    let max_len = (n - i).min(131);
                    while mlen + 8 <= max_len {
                        let a = (sp.add(p + mlen) as *const u64).read_unaligned();
                        let b = (sp.add(i + mlen) as *const u64).read_unaligned();
                        if a != b { mlen += ((a ^ b).trailing_zeros() >> 3) as usize; break; }
                        mlen += 8;
                    }
                    if mlen + 8 > max_len {
                        while mlen < max_len && *sp.add(p + mlen) == *sp.add(i + mlen) { mlen += 1; }
                    }
                    let dist = i - p;
                    *cp.add(out) = (128 + (mlen - 4)) as u8;
                    *cp.add(out + 1) = (dist & 255) as u8;
                    *cp.add(out + 2) = ((dist >> 8) & 255) as u8;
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
            *cp.add(out) = (run - 1) as u8; out += 1;
            std::ptr::copy_nonoverlapping(sp.add(lit_start), cp.add(out), run);
            out += run; lit_start += run;
        }
        let (mut d, mut p) = (0usize, 0usize);
        while p < out {
            let tag = *cp.add(p); p += 1;
            if tag < 128 {
                let run = tag as usize + 1;
                let mut k = 0usize;
                while k < run {
                    let w = (cp.add(p + k) as *const u64).read_unaligned();
                    (dp.add(d + k) as *mut u64).write_unaligned(w);
                    k += 8;
                }
                d += run; p += run;
            } else {
                let mlen = (tag as usize - 128) + 4;
                let dist = (cp.add(p) as *const u16).read_unaligned() as usize;
                p += 2;
                let s = d - dist;
                if dist >= 8 {
                    let mut k = 0usize;
                    while k < mlen {
                        let w = (dp.add(s + k) as *const u64).read_unaligned();
                        (dp.add(d + k) as *mut u64).write_unaligned(w);
                        k += 8;
                    }
                    d += mlen;
                } else {
                    for k in 0..mlen { *dp.add(d) = *dp.add(s + k); d += 1; }
                }
            }
        }
        ((out as u64).wrapping_mul(1000003)) ^ fnv_bytes(&dec[..d])
    }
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

fn bench_expr_optimized(buf: &[u8]) -> u64 {
    let buf = black_box(buf);
    let n = buf.len();
    let mut vals = [0i64; 32];
    let mut ops = [0u32; 32];
    let mut i = 0usize;
    let mut sum = 0i64;
    let mut value = 0i64;
    let mut depth = 0usize;
    let mut top = 0u32;
    let ptr = buf.as_ptr();
    unsafe {
        while i < n {
            let mut c = *ptr.add(i) as u32;
            i += 1;
            let d0 = c.wrapping_sub(b'0' as u32);
            if d0 <= 9 {
                value = d0 as i64;
                while i < n {
                    c = *ptr.add(i) as u32;
                    i += 1;
                    let digit = c.wrapping_sub(b'0' as u32);
                    if digit > 9 { break; }
                    value = value * 10 + digit as i64;
                }
                if c.wrapping_sub(b'0' as u32) <= 9 {
                    c = b'\n' as u32;
                }
            }
            if c == b'(' as u32 {
                let slot = depth & 31;
                vals[slot] = value;
                ops[slot] = top;
                depth += 1;
                top = b'(' as u32;
                value = 0;
                continue;
            }
            let high = c == b'*' as u32 || c == b'/' as u32;
            while top != 0 && top != b'(' as u32 {
                if high && top != b'*' as u32 && top != b'/' as u32 { break; }
                depth -= 1;
                let slot = depth & 31;
                let lhs = vals[slot];
                value = if top == b'+' as u32 { lhs + value }
                    else if top == b'-' as u32 { lhs - value }
                    else if top == b'*' as u32 { lhs * value }
                    else { lhs / value };
                top = ops[slot];
            }
            if c == b')' as u32 {
                depth -= 1;
                top = ops[depth & 31];
                continue;
            }
            if c == b'\n' as u32 {
                sum += value + 100_000;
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
    }
    sum as u64
}

fn main() {
    let json_buf = build_json_dataset();
    let json_len = json_buf.len() - 64;
    let (csv_buf, csv_len) = build_csv_dataset();
    let mut b64_src: Vec<u8> = (0..B64_LEN).map(|i| (((i * 131 + 17) ^ (i >> 4)) & 255) as u8).collect();
    b64_src.resize(B64_LEN + 32, 0);
    let mut b64_enc = vec![0u8; (B64_LEN / 3 + 2) * 4 + 32];
    let mut b64_dec = vec![0u8; B64_LEN + 32];
    let b64_dec_tbl = make_b64_dec_table();
    let b64_enc12 = make_b64_enc12_table();
    let b64_dec4 = make_b64_dec4_table(&b64_dec_tbl);
    let lz_src = build_lz_src();
    let mut lz_cmp = vec![0u8; LZ_LEN * 2 + 32];
    let mut lz_dec = vec![0u8; LZ_LEN + 32];
    let expr_buf = build_expr_dataset();

    bench_run("json_parse", "idiomatic", || bench_json_idiomatic(&json_buf, json_len), 15_000_000, 15);
    bench_run("json_parse", "optimized", || bench_json_optimized(&json_buf, json_len), 15_000_000, 15);
    bench_run("csv_parse", "idiomatic", || bench_csv_idiomatic(&csv_buf, csv_len), 15_000_000, 15);
    bench_run("csv_parse", "optimized", || bench_csv_optimized(&csv_buf, csv_len), 15_000_000, 15);
    bench_run("base64", "idiomatic", || bench_base64_idiomatic(&b64_src, B64_LEN, &mut b64_enc, &mut b64_dec, &b64_dec_tbl), 15_000_000, 15);
    bench_run("base64", "optimized", || bench_base64_optimized(&b64_src, B64_LEN, &mut b64_enc, &mut b64_dec, &b64_enc12, &b64_dec4), 15_000_000, 15);
    bench_run("lz_compress", "idiomatic", || bench_lz_idiomatic(&lz_src, &mut lz_cmp, &mut lz_dec), 15_000_000, 15);
    bench_run("lz_compress", "optimized", || bench_lz_optimized(&lz_src, &mut lz_cmp, &mut lz_dec), 15_000_000, 15);
    bench_run("expr_eval", "idiomatic", || bench_expr_idiomatic(&expr_buf), 15_000_000, 15);
    bench_run("expr_eval", "optimized", || bench_expr_optimized(&expr_buf), 15_000_000, 15);
}

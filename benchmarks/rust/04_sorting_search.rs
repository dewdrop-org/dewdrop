#[path = "bench_common.rs"]
mod bench_common;
use bench_common::{bench_run, splitmix64_next};
use std::fmt::Write as _;
use std::hint::black_box;

const SORT_N: usize = 1_000_000;
const QUERY_N: usize = 100_000;
const TEXT_LEN: usize = 524_288;

fn hash_u64_arr(a: &[u64]) -> u64 {
    let n = a.len();
    a[0] ^ a[n / 4].wrapping_mul(31) ^ a[n / 2].wrapping_mul(131)
         ^ a[3 * n / 4].wrapping_mul(1009) ^ a[n - 1].wrapping_mul(65537)
}

fn hash_u32_arr(a: &[u32]) -> u64 {
    let n = a.len();
    (a[0] as u64) ^ (a[n / 4] as u64).wrapping_mul(31) ^ (a[n / 2] as u64).wrapping_mul(131)
                  ^ (a[3 * n / 4] as u64).wrapping_mul(1009) ^ (a[n - 1] as u64).wrapping_mul(65537)
}

#[inline(always)]
unsafe fn insertion_sort_u64(a: &mut [u64]) {
    let n = a.len();
    for i in 1..n {
        let key = *a.get_unchecked(i);
        let mut j = i;
        while j > 0 && *a.get_unchecked(j - 1) > key {
            *a.get_unchecked_mut(j) = *a.get_unchecked(j - 1);
            j -= 1;
        }
        *a.get_unchecked_mut(j) = key;
    }
}

fn bench_sort_u64_idiomatic(src: &[u64], work: &mut [u64]) -> u64 {
    work.copy_from_slice(black_box(src));
    work.sort_unstable();
    hash_u64_arr(work)
}

fn bench_sort_u64_optimized(src_in: &[u64], work: &mut [u64], tmp: &mut [u64]) -> u64 {
    work.copy_from_slice(black_box(src_in));
    let n = work.len();
    // 2-level L1-blocked 8-bit MSD radix sort (bytes 7 and 6) + L1 insertion sort.
    let mut starts0 = [0u32; 256];
    let mut cursors0 = [0u32; 256];
    unsafe {
        for i in 0..n {
            let b = (*work.get_unchecked(i) >> 56) as usize;
            *cursors0.get_unchecked_mut(b) += 1;
        }
        if *cursors0.get_unchecked((*work.get_unchecked(0) >> 56) as usize) == n as u32 {
            work.sort_unstable();
            return hash_u64_arr(work);
        }
        let mut sum = 0u32;
        for b in 0..256 {
            let c = *cursors0.get_unchecked(b);
            *starts0.get_unchecked_mut(b) = sum;
            *cursors0.get_unchecked_mut(b) = sum;
            sum += c;
        }
        for i in 0..n {
            let v = *work.get_unchecked(i);
            let bucket = (v >> 56) as usize;
            let pos = *cursors0.get_unchecked(bucket) as usize;
            *cursors0.get_unchecked_mut(bucket) = (pos + 1) as u32;
            *tmp.get_unchecked_mut(pos) = v;
        }
        let mut hist1 = [0u32; 256];
        for b in 0..256 {
            let start = *starts0.get_unchecked(b) as usize;
            let end = *cursors0.get_unchecked(b) as usize;
            let cnt = end - start;
            if cnt == 0 {
                continue;
            }
            if cnt <= 32 {
                work.get_unchecked_mut(start..end)
                    .copy_from_slice(tmp.get_unchecked(start..end));
                if cnt > 1 {
                    insertion_sort_u64(work.get_unchecked_mut(start..end));
                }
            } else {
                hist1.fill(0);
                for i in start..end {
                    let sb = ((*tmp.get_unchecked(i) >> 48) & 255) as usize;
                    *hist1.get_unchecked_mut(sb) += 1;
                }
                let mut s1 = 0u32;
                let mut max_c = 0u32;
                for k in 0..256 {
                    let c = *hist1.get_unchecked(k);
                    if c > max_c {
                        max_c = c;
                    }
                    *hist1.get_unchecked_mut(k) = s1;
                    s1 += c;
                }
                if max_c <= 32 {
                    for i in start..end {
                        let v = *tmp.get_unchecked(i);
                        let sb = ((v >> 48) & 255) as usize;
                        let pos = *hist1.get_unchecked(sb) as usize;
                        *hist1.get_unchecked_mut(sb) = (pos + 1) as u32;
                        *work.get_unchecked_mut(start + pos) = v;
                    }
                    insertion_sort_u64(work.get_unchecked_mut(start..end));
                } else {
                    work.get_unchecked_mut(start..end)
                        .copy_from_slice(tmp.get_unchecked(start..end));
                    work.get_unchecked_mut(start..end).sort_unstable();
                }
            }
        }
    }
    hash_u64_arr(work)
}

fn bench_sort_u32_idiomatic(src: &[u32], work: &mut [u32]) -> u64 {
    work.copy_from_slice(black_box(src));
    work.sort_unstable();
    hash_u32_arr(work)
}

fn bench_sort_u32_optimized(src_in: &[u32], work: &mut [u32], tmp: &mut [u32]) -> u64 {
    work.copy_from_slice(black_box(src_in));
    let n = work.len();
    let mut hist = [[0u32; 256]; 4];
    for &v in work.iter() {
        hist[0][(v & 255) as usize] += 1;
        hist[1][((v >> 8) & 255) as usize] += 1;
        hist[2][((v >> 16) & 255) as usize] += 1;
        hist[3][((v >> 24) & 255) as usize] += 1;
    }
    let mut a: &mut [u32] = work;
    let mut b: &mut [u32] = tmp;
    for p in 0..4 {
        let cnt = &mut hist[p];
        let mut sum = 0u32;
        for c in cnt.iter_mut() {
            let v = *c;
            *c = sum;
            sum += v;
        }
        let shift = p * 8;
        unsafe {
            for i in 0..n {
                let v = *a.get_unchecked(i);
                let bucket = ((v >> shift) & 255) as usize;
                let pos = *cnt.get_unchecked(bucket) as usize;
                *cnt.get_unchecked_mut(bucket) = (pos + 1) as u32;
                *b.get_unchecked_mut(pos) = v;
            }
        }
        std::mem::swap(&mut a, &mut b);
    }
    hash_u32_arr(a)
}

fn bench_bsearch_idiomatic(sorted: &[u64], queries: &[u64]) -> u64 {
    let sorted = black_box(sorted);
    let queries = black_box(queries);
    let n = sorted.len();
    let mut acc = 0u64;
    for &target in queries {
        let mut lo = 0usize;
        let mut hi = n;
        let mut found = usize::MAX;
        while lo < hi {
            let mid = lo + ((hi - lo) >> 1);
            let v = sorted[mid];
            if v < target {
                lo = mid + 1;
            } else if v > target {
                hi = mid;
            } else {
                found = mid;
                break;
            }
        }
        if found != usize::MAX {
            acc += found as u64 + 1;
        }
    }
    acc
}

fn bench_bsearch_optimized(sorted: &[u64], queries: &[u64]) -> u64 {
    let sorted = black_box(sorted);
    let queries = black_box(queries);
    let mut acc = 0u64;
    let n = sorted.len();
    for &target in queries {
        let mut base = 0usize;
        let mut len = n;
        while len > 1 {
            let half = len >> 1;
            let mid = base + half;
            let v = unsafe { *sorted.get_unchecked(mid) };
            base = std::hint::select_unpredictable(v <= target, mid, base);
            len -= half;
        }
        unsafe {
            if *sorted.get_unchecked(base) == target {
                acc += base as u64 + 1;
            }
        }
    }
    acc
}

const PATTERNS: [&[u8]; 16] = [
    b"status=timeout",
    b"worker=13 status",
    b"latency=247ms",
    b"req=0999",
    b"2026-12-03 WARN",
    b"retry=3 code=503",
    b"cache=miss shard",
    b"worker=07 status=ok",
    b"nonexistent_needle",
    b"latency=000ms",
    b"INFO worker=15",
    b"shard=04 ok",
    b"ERR disk_full",
    b"req=0420\n",
    b"status=ok latency=111",
    b"worker=00 status=ok",
];

fn build_text() -> Vec<u8> {
    let mut out = Vec::with_capacity(TEXT_LEN + 128);
    let mut line = String::new();
    let mut id = 0usize;
    while out.len() < TEXT_LEN {
        line.clear();
        if id % 97 == 0 {
            let _ = writeln!(line, "2026-12-03 WARN worker={:02} status=timeout retry=3 code=503 req={:04}", id % 16, id % 1000);
        } else if id % 53 == 0 {
            let _ = writeln!(line, "2026-12-03 INFO worker={:02} cache=miss shard={:02} ok req={:04}", id % 16, id % 8, id % 1000);
        } else {
            let _ = writeln!(line, "2026-12-03 INFO worker={:02} status=ok latency={:03}ms req={:04}", id % 16, (id * 37) % 250, id % 1000);
        }
        let rem = TEXT_LEN - out.len();
        out.extend_from_slice(&line.as_bytes()[..rem.min(line.len())]);
        id += 1;
    }
    out.resize(TEXT_LEN + 128, 0);
    out
}

fn bench_strsearch_idiomatic(text: &[u8]) -> u64 {
    let hay = &black_box(text)[..TEXT_LEN];
    let mut total = 0u64;
    for &pat in &PATTERNS {
        let m = pat.len();
        let mut count = 0u64;
        for i in 0..=(hay.len() - m) {
            if hay[i] == pat[0] && &hay[i..i + m] == pat {
                count += 1;
                total += i as u64 + 1;
            }
        }
        total += count * 1_000_003;
    }
    total
}

#[cfg(target_arch = "x86_64")]
fn bench_strsearch_optimized(text: &[u8]) -> u64 {
    use std::arch::x86_64::*;
    let text = black_box(text);
    let n = TEXT_LEN;
    let mut total = 0u64;
    unsafe {
        let ptr = text.as_ptr();
        for &pat in &PATTERNS {
            let m = pat.len();
            let last_off = m - 1;
            let vfirst = _mm256_set1_epi8(pat[0] as i8);
            let vlast = _mm256_set1_epi8(pat[last_off] as i8);
            let mut count = 0u64;
            let limit = n - m + 1;
            let mut i = 0usize;
            while i + 128 <= limit {
                let e0 = _mm256_and_si256(
                    _mm256_cmpeq_epi8(_mm256_loadu_si256(ptr.add(i) as *const __m256i), vfirst),
                    _mm256_cmpeq_epi8(_mm256_loadu_si256(ptr.add(i + last_off) as *const __m256i), vlast),
                );
                let e1 = _mm256_and_si256(
                    _mm256_cmpeq_epi8(_mm256_loadu_si256(ptr.add(i + 32) as *const __m256i), vfirst),
                    _mm256_cmpeq_epi8(_mm256_loadu_si256(ptr.add(i + 32 + last_off) as *const __m256i), vlast),
                );
                let e2 = _mm256_and_si256(
                    _mm256_cmpeq_epi8(_mm256_loadu_si256(ptr.add(i + 64) as *const __m256i), vfirst),
                    _mm256_cmpeq_epi8(_mm256_loadu_si256(ptr.add(i + 64 + last_off) as *const __m256i), vlast),
                );
                let e3 = _mm256_and_si256(
                    _mm256_cmpeq_epi8(_mm256_loadu_si256(ptr.add(i + 96) as *const __m256i), vfirst),
                    _mm256_cmpeq_epi8(_mm256_loadu_si256(ptr.add(i + 96 + last_off) as *const __m256i), vlast),
                );
                let any = _mm256_or_si256(_mm256_or_si256(e0, e1), _mm256_or_si256(e2, e3));
                if _mm256_movemask_epi8(any) != 0 {
                    let masks = [
                        _mm256_movemask_epi8(e0) as u32,
                        _mm256_movemask_epi8(e1) as u32,
                        _mm256_movemask_epi8(e2) as u32,
                        _mm256_movemask_epi8(e3) as u32,
                    ];
                    for (k, &mut_m) in masks.iter().enumerate() {
                        let mut mask = mut_m;
                        let base_pos = i + k * 32;
                        while mask != 0 {
                            let bit = mask.trailing_zeros() as usize;
                            mask &= mask - 1;
                            let pos = base_pos + bit;
                            if text.get_unchecked(pos + 1..pos + last_off) == pat.get_unchecked(1..last_off) {
                                count += 1;
                                total += pos as u64 + 1;
                            }
                        }
                    }
                }
                i += 128;
            }
            while i + 32 <= limit {
                let c0 = _mm256_loadu_si256(ptr.add(i) as *const __m256i);
                let c1 = _mm256_loadu_si256(ptr.add(i + last_off) as *const __m256i);
                let mut mask = _mm256_movemask_epi8(
                    _mm256_and_si256(_mm256_cmpeq_epi8(c0, vfirst), _mm256_cmpeq_epi8(c1, vlast)),
                ) as u32;
                while mask != 0 {
                    let bit = mask.trailing_zeros() as usize;
                    mask &= mask - 1;
                    let pos = i + bit;
                    if text.get_unchecked(pos + 1..pos + last_off) == pat.get_unchecked(1..last_off) {
                        count += 1;
                        total += pos as u64 + 1;
                    }
                }
                i += 32;
            }
            while i < limit {
                if text[i] == pat[0] && &text[i..i + m] == pat {
                    count += 1;
                    total += i as u64 + 1;
                }
                i += 1;
            }
            total += count * 1_000_003;
        }
    }
    total
}

#[cfg(target_arch = "aarch64")]
fn bench_strsearch_optimized(text: &[u8]) -> u64 {
    use std::arch::aarch64::*;
    let text = black_box(text);
    let n = TEXT_LEN;
    let mut total = 0u64;
    unsafe {
        let ptr = text.as_ptr();
        let bit_mask_arr: [u8; 16] = [1, 2, 4, 8, 16, 32, 64, 128, 1, 2, 4, 8, 16, 32, 64, 128];
        let bit_mask = vld1q_u8(bit_mask_arr.as_ptr());
        for &pat in &PATTERNS {
            let m = pat.len();
            let last_off = m - 1;
            let vfirst = vdupq_n_u8(pat[0]);
            let vlast = vdupq_n_u8(pat[last_off]);
            let mut count = 0u64;
            let limit = n - m + 1;
            let mut i = 0usize;
            while i + 64 <= limit {
                let e0 = vandq_u8(
                    vceqq_u8(vld1q_u8(ptr.add(i)), vfirst),
                    vceqq_u8(vld1q_u8(ptr.add(i + last_off)), vlast),
                );
                let e1 = vandq_u8(
                    vceqq_u8(vld1q_u8(ptr.add(i + 16)), vfirst),
                    vceqq_u8(vld1q_u8(ptr.add(i + 16 + last_off)), vlast),
                );
                let e2 = vandq_u8(
                    vceqq_u8(vld1q_u8(ptr.add(i + 32)), vfirst),
                    vceqq_u8(vld1q_u8(ptr.add(i + 32 + last_off)), vlast),
                );
                let e3 = vandq_u8(
                    vceqq_u8(vld1q_u8(ptr.add(i + 48)), vfirst),
                    vceqq_u8(vld1q_u8(ptr.add(i + 48 + last_off)), vlast),
                );
                let any = vorrq_u8(vorrq_u8(e0, e1), vorrq_u8(e2, e3));
                if vmaxvq_u32(vreinterpretq_u32_u8(any)) != 0 {
                    let t0 = vandq_u8(e0, bit_mask);
                    let t1 = vandq_u8(e1, bit_mask);
                    let t2 = vandq_u8(e2, bit_mask);
                    let t3 = vandq_u8(e3, bit_mask);
                    let p0 = vpaddq_u8(t0, t1);
                    let p1 = vpaddq_u8(t2, t3);
                    let p2 = vpaddq_u8(p0, p1);
                    let p3 = vpaddq_u8(p2, p2);
                    let mut mask64 = vgetq_lane_u64(vreinterpretq_u64_u8(p3), 0);
                    while mask64 != 0 {
                        let bit = mask64.trailing_zeros() as usize;
                        mask64 &= mask64 - 1;
                        let pos = i + bit;
                        if text.get_unchecked(pos + 1..pos + last_off) == pat.get_unchecked(1..last_off) {
                            count += 1;
                            total += pos as u64 + 1;
                        }
                    }
                }
                i += 64;
            }
            while i + 16 <= limit {
                let eq = vandq_u8(
                    vceqq_u8(vld1q_u8(ptr.add(i)), vfirst),
                    vceqq_u8(vld1q_u8(ptr.add(i + last_off)), vlast),
                );
                if vmaxvq_u32(vreinterpretq_u32_u8(eq)) != 0 {
                    let t = vandq_u8(eq, bit_mask);
                    let lo = vaddv_u8(vget_low_u8(t)) as u32;
                    let hi = vaddv_u8(vget_high_u8(t)) as u32;
                    let mut mask = lo | (hi << 8);
                    while mask != 0 {
                        let bit = mask.trailing_zeros() as usize;
                        mask &= mask - 1;
                        let pos = i + bit;
                        if text.get_unchecked(pos + 1..pos + last_off) == pat.get_unchecked(1..last_off) {
                            count += 1;
                            total += pos as u64 + 1;
                        }
                    }
                }
                i += 16;
            }
            while i < limit {
                if text[i] == pat[0] && &text[i..i + m] == pat {
                    count += 1;
                    total += i as u64 + 1;
                }
                i += 1;
            }
            total += count * 1_000_003;
        }
    }
    total
}

#[cfg(not(any(target_arch = "x86_64", target_arch = "aarch64")))]
fn bench_strsearch_optimized(text: &[u8]) -> u64 {
    bench_strsearch_idiomatic(text)
}

fn main() {
    let mut st = 0x123456789ABCDEF0u64;
    let mut src_u64 = Vec::with_capacity(SORT_N);
    let mut src_u32 = Vec::with_capacity(SORT_N);
    for _ in 0..SORT_N {
        let v = splitmix64_next(&mut st);
        src_u64.push(v);
        src_u32.push(v as u32);
    }
    let mut work_u64 = vec![0u64; SORT_N];
    let mut tmp_u64 = vec![0u64; SORT_N];
    let mut work_u32 = vec![0u32; SORT_N];
    let mut tmp_u32 = vec![0u32; SORT_N];

    let mut sorted_u64 = src_u64.clone();
    sorted_u64.sort_unstable();
    let mut qst = 0xCAFEBABE12345678u64;
    let mut queries = Vec::with_capacity(QUERY_N);
    for i in 0..QUERY_N {
        let r = splitmix64_next(&mut qst);
        if (i & 1) == 0 {
            queries.push(sorted_u64[(r as usize) % SORT_N]);
        } else {
            queries.push(r);
        }
    }
    let text = build_text();

    bench_run("sort_u64", "idiomatic", || bench_sort_u64_idiomatic(&src_u64, &mut work_u64), 15_000_000, 15);
    bench_run("sort_u64", "optimized", || bench_sort_u64_optimized(&src_u64, &mut work_u64, &mut tmp_u64), 15_000_000, 15);
    bench_run("sort_u32", "idiomatic", || bench_sort_u32_idiomatic(&src_u32, &mut work_u32), 15_000_000, 15);
    bench_run("sort_u32", "optimized", || bench_sort_u32_optimized(&src_u32, &mut work_u32, &mut tmp_u32), 15_000_000, 15);
    bench_run("binary_search", "idiomatic", || bench_bsearch_idiomatic(&sorted_u64, &queries), 15_000_000, 15);
    bench_run("binary_search", "optimized", || bench_bsearch_optimized(&sorted_u64, &queries), 15_000_000, 15);
    bench_run("string_search", "idiomatic", || bench_strsearch_idiomatic(&text), 15_000_000, 15);
    bench_run("string_search", "optimized", || bench_strsearch_optimized(&text), 15_000_000, 15);
}

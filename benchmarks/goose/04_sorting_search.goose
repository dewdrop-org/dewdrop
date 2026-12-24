import std;
import os;
import bench_common;

let SORT_N = 1000000;
let QUERY_N = 100000;
let TEXT_LEN = 524288;

fn hash_u64_arr(a: const u64[:]) -> u64 {
    let n = a.len;
    return a[0] ^ (a[n / 4] * 31) ^ (a[n / 2] * 131) ^ (a[3 * n / 4] * 1009) ^ (a[n - 1] * 65537);
}

fn hash_u32_arr(a: const u32[:]) -> u64 {
    let n = a.len;
    let a0: u64 = a[0];
    let a1: u64 = a[n / 4];
    let a2: u64 = a[n / 2];
    let a3: u64 = a[3 * n / 4];
    let a4: u64 = a[n - 1];
    return a0 ^ (a1 * 31) ^ (a2 * 131) ^ (a3 * 1009) ^ (a4 * 65537);
}

fn bench_sort_u64_idiomatic(src: const u64[:], work: u64[:]) -> u64 {
    for i in src.len { work[i] = src[i]; }
    sort(work);
    return hash_u64_arr(work);
}

fn insertion_sort_u64(a: u64[:]) {
    let cnt = a.len;
    for idx in 1..cnt {
        let key = a[idx];
        var j = idx;
        while j > 0 && a[j - 1] > key {
            a[j] = a[j - 1];
            j -= 1;
        }
        a[j] = key;
    }
}

checkfree fn hist_u64_s56(a: const u64[:], hist: u32[256]&) {
    for i in a.len {
        hist[((a[i] >> 56) & 255) as! i64] += 1;
    }
}

checkfree fn hist_u64_s48(a: const u64[:], hist: u32[256]&) {
    for k in 256 { hist[k] = 0; }
    for i in a.len {
        hist[((a[i] >> 48) & 255) as! i64] += 1;
    }
}

checkfree fn prefix_sum_256(hist: u32[256]&) -> u32 {
    var sum: u32 = 0;
    var max_c: u32 = 0;
    for k in 256 {
        let c = hist[k];
        if c > max_c { max_c = c; }
        hist[k] = sum;
        sum += c;
    }
    return max_c;
}

fn bench_sort_u64_optimized(src_in: const u64[:], work: u64[:], tmp: u64[:]) -> u64 {
    let n = src_in.len;
    for i in n { work[i] = src_in[i]; }
    var starts0: u32[256] = [0; 256];
    var cursors0: u32[256] = [0; 256];
    hist_u64_s56(work, cursors0);
    if cursors0[((work[0] >> 56) & 255) as! i64] == n {
        sort(work);
        return hash_u64_arr(work);
    }
    var sum: u32 = 0;
    for b in 256 {
        let c = cursors0[b];
        starts0[b] = sum;
        cursors0[b] = sum;
        sum += c;
    }
    for i in n {
        let v = work[i];
        let b = ((v >> 56) & 255) as! i64;
        let pos = cursors0[b] as i64;
        cursors0[b] = (pos + 1) as! u32;
        tmp[pos] = v;
    }
    var hist1: u32[256] = [0; 256];
    for b in 256 {
        let start = starts0[b] as i64;
        let end = cursors0[b] as i64;
        let cnt = end - start;
        if cnt == 0 { continue; }
        if cnt <= 32 {
            for i in cnt { work[start + i] = tmp[start + i]; }
            if cnt > 1 { insertion_sort_u64(work[start..end]); }
        } else {
            hist_u64_s48(tmp[start..end], hist1);
            let max_c = prefix_sum_256(hist1);
            if max_c <= 32 {
                for i in start..end {
                    let v = tmp[i];
                    let sb = ((v >> 48) & 255) as! i64;
                    let pos = hist1[sb] as i64;
                    hist1[sb] = (pos + 1) as! u32;
                    work[start + pos] = v;
                }
                insertion_sort_u64(work[start..end]);
            } else {
                for i in cnt { work[start + i] = tmp[start + i]; }
                sort(work[start..end]);
            }
        }
    }
    return hash_u64_arr(work);
}

fn bench_sort_u32_idiomatic(src: const u32[:], work: u32[:]) -> u64 {
    for i in src.len { work[i] = src[i]; }
    sort(work);
    return hash_u32_arr(work);
}

checkfree fn hist_u32_4pass(a: const u32[:], h0: u32[256]&, h1: u32[256]&, h2: u32[256]&, h3: u32[256]&) {
    for i in a.len {
        let v = a[i];
        h0[(v & 255) as! i64] += 1;
        h1[((v >> 8) & 255) as! i64] += 1;
        h2[((v >> 16) & 255) as! i64] += 1;
        h3[((v >> 24) & 255) as! i64] += 1;
    }
}

fn radix_pass_u32(src: const u32[:], dst: u32[:], cnt: u32[256]&, shift: u32) {
    let _ = prefix_sum_256(cnt);
    for v in src {
        let bucket = ((v >> shift) & 255) as! i64;
        let pos = cnt[bucket] as i64;
        cnt[bucket] = (pos + 1) as! u32;
        dst[pos] = v;
    }
}

fn bench_sort_u32_optimized(src_in: const u32[:], work: u32[:], tmp: u32[:]) -> u64 {
    for i in src_in.len { work[i] = src_in[i]; }
    var h0: u32[256] = [0; 256]; var h1: u32[256] = [0; 256];
    var h2: u32[256] = [0; 256]; var h3: u32[256] = [0; 256];
    hist_u32_4pass(work, h0, h1, h2, h3);
    radix_pass_u32(work, tmp, h0, 0);  radix_pass_u32(tmp, work, h1, 8);
    radix_pass_u32(work, tmp, h2, 16); radix_pass_u32(tmp, work, h3, 24);
    return hash_u32_arr(work);
}

fn bench_bsearch_idiomatic(sorted: const u64[:], queries: const u64[:]) -> u64 {
    let n = sorted.len;
    var acc: u64 = 0;
    for target in queries {
        var lo = 0; var hi = n;
        var found = -1;
        while lo < hi {
            let mid = lo + ((hi - lo) >> 1);
            let v = sorted[mid];
            if v < target { lo = mid + 1; }
            else if v > target { hi = mid; }
            else { found = mid; break; }
        }
        if found >= 0 { acc += (found as! u64) + 1; }
    }
    return acc;
}

fn bench_bsearch_optimized(sorted: const u64[:], queries: const u64[:]) -> u64 {
    let n = sorted.len;
    var acc: u64 = 0;
    for target in queries {
        var base = 0;
        var len = n;
        while len > 1 {
            let half = len >> 1;
            let mid = base + half;
            base = if sorted[mid] <= target { mid } else { base };
            len -= half;
        }
        if sorted[base] == target { acc += (base as! u64) + 1; }
    }
    return acc;
}

fn build_text(out: u8[>..]&) {
    var line: u8[>..] = [];
    var id = 0;
    while out.len < TEXT_LEN {
        line.clear();
        let w = id % 16;
        let req = id % 1000;
        if id % 97 == 0 {
            format(line, "2026-12-03 WARN worker=");
            if w < 10 { line.push('0'); }
            format(line, w, " status=timeout retry=3 code=503 req=");
            if req < 1000 { line.push('0'); } if req < 100 { line.push('0'); } if req < 10 { line.push('0'); }
            format(line, req, "\n");
        } else if id % 53 == 0 {
            let sh = id % 8;
            format(line, "2026-12-03 INFO worker=");
            if w < 10 { line.push('0'); }
            format(line, w, " cache=miss shard=0", sh, " ok req=");
            if req < 1000 { line.push('0'); } if req < 100 { line.push('0'); } if req < 10 { line.push('0'); }
            format(line, req, "\n");
        } else {
            let ms = (id * 37) % 250;
            format(line, "2026-12-03 INFO worker=");
            if w < 10 { line.push('0'); }
            format(line, w, " status=ok latency=");
            if ms < 100 { line.push('0'); } if ms < 10 { line.push('0'); }
            format(line, ms, "ms req=");
            if req < 1000 { line.push('0'); } if req < 100 { line.push('0'); } if req < 10 { line.push('0'); }
            format(line, req, "\n");
        }
        let rem = TEXT_LEN - out.len;
        let take = if line.len < rem { line.len } else { rem };
        out.append(line[..take]);
        id += 1;
    }
}

fn search_one_idiomatic(text: const u8[:], pat: const u8[:]) -> u64 {
    let n = text.len;
    let m = pat.len;
    let first = pat[0];
    var count: u64 = 0;
    var sum: u64 = 0;
    for i in (n - m + 1) {
        if text[i] == first && text[i..i + m] == pat {
            count += 1;
            sum += (i as! u64) + 1;
        }
    }
    return sum + count * 1000003;
}

checkfree simd fn chunk_has_hit128(a: const u8[:], b: const u8[:], first: u8, last: u8) -> u8 {
    if a.len < 128 || b.len < 128 { return 0; }
    var hit: u8 = 0;
    for k in 128 {
        let d = (a[k] ^ first) | (b[k] ^ last);
        if d == 0 { hit = 1; }
    }
    return hit;
}

fn search_one_opt(text: const u8[:], pat: const u8[:]) -> u64 {
    let n = text.len;
    let m = pat.len;
    let last_off = m - 1;
    let first = pat[0];
    let last = pat[last_off];
    let limit = n - m + 1;
    var count: u64 = 0;
    var sum: u64 = 0;
    var i = 0;
    while i + 128 <= limit {
        if chunk_has_hit128(text[i..i + 128], text[i + last_off..i + last_off + 128], first, last) != 0 {
            for k in 128 {
                let pos = i + k;
                if text[pos] == first && text[pos + last_off] == last && text[pos..pos + m] == pat {
                    count += 1;
                    sum += (pos as! u64) + 1;
                }
            }
        }
        i += 128;
    }
    while i < limit {
        if text[i] == first && text[i..i + m] == pat {
            count += 1;
            sum += (i as! u64) + 1;
        }
        i += 1;
    }
    return sum + count * 1000003;
}

fn bench_strsearch_idiomatic(text: const u8[:]) -> u64 {
    var total: u64 = 0;
    total += search_one_idiomatic(text, "status=timeout");
    total += search_one_idiomatic(text, "worker=13 status");
    total += search_one_idiomatic(text, "latency=247ms");
    total += search_one_idiomatic(text, "req=0999");
    total += search_one_idiomatic(text, "2026-12-03 WARN");
    total += search_one_idiomatic(text, "retry=3 code=503");
    total += search_one_idiomatic(text, "cache=miss shard");
    total += search_one_idiomatic(text, "worker=07 status=ok");
    total += search_one_idiomatic(text, "nonexistent_needle");
    total += search_one_idiomatic(text, "latency=000ms");
    total += search_one_idiomatic(text, "INFO worker=15");
    total += search_one_idiomatic(text, "shard=04 ok");
    total += search_one_idiomatic(text, "ERR disk_full");
    total += search_one_idiomatic(text, "req=0420\n");
    total += search_one_idiomatic(text, "status=ok latency=111");
    total += search_one_idiomatic(text, "worker=00 status=ok");
    return total;
}

fn bench_strsearch_optimized(text: const u8[:]) -> u64 {
    var total: u64 = 0;
    total += search_one_opt(text, "status=timeout");
    total += search_one_opt(text, "worker=13 status");
    total += search_one_opt(text, "latency=247ms");
    total += search_one_opt(text, "req=0999");
    total += search_one_opt(text, "2026-12-03 WARN");
    total += search_one_opt(text, "retry=3 code=503");
    total += search_one_opt(text, "cache=miss shard");
    total += search_one_opt(text, "worker=07 status=ok");
    total += search_one_opt(text, "nonexistent_needle");
    total += search_one_opt(text, "latency=000ms");
    total += search_one_opt(text, "INFO worker=15");
    total += search_one_opt(text, "shard=04 ok");
    total += search_one_opt(text, "ERR disk_full");
    total += search_one_opt(text, "req=0420\n");
    total += search_one_opt(text, "status=ok latency=111");
    total += search_one_opt(text, "worker=00 status=ok");
    return total;
}

fn dispatch_case(id: i64,
                 src64: const u64[:], work64: u64[:], tmp64: u64[:],
                 src32: const u32[:], work32: u32[:], tmp32: u32[:],
                 sorted64: const u64[:], queries64: const u64[:], text: const u8[:]) -> u64 {
    if id == 0 { return bench_sort_u64_idiomatic(src64, work64); }
    else if id == 1 { return bench_sort_u64_optimized(src64, work64, tmp64); }
    else if id == 2 { return bench_sort_u32_idiomatic(src32, work32); }
    else if id == 3 { return bench_sort_u32_optimized(src32, work32, tmp32); }
    else if id == 4 { return bench_bsearch_idiomatic(sorted64, queries64); }
    else if id == 5 { return bench_bsearch_optimized(sorted64, queries64); }
    else if id == 6 { return bench_strsearch_idiomatic(text); }
    else { return bench_strsearch_optimized(text); }
}

fn run_case(name: const u8[:], variant: const u8[:], id: i64,
            src64: const u64[:], work64: u64[:], tmp64: u64[:],
            src32: const u32[:], work32: u32[:], tmp32: u32[:],
            sorted64: const u64[:], queries64: const u64[:], text: const u8[:]) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;
    let t0 = clock_ns();
    var chk = bench_black_box(dispatch_case(id, src64, work64, tmp64, src32, work32, tmp32, sorted64, queries64, text));
    var dt = clock_ns() - t0;
    if dt <= 0 { dt = 1; }
    var batch = min_ns / dt;
    if batch < 1 { batch = 1; }
    if batch > 1000000 { batch = 1000000; }
    for w in 2 {
        chk = bench_black_box(dispatch_case(id, src64, work64, tmp64, src32, work32, tmp32, sorted64, queries64, text));
    }

    var samples: u64[>..] = [];
    for s in num_samples {
        let start = clock_ns();
        var acc: u64 = 0;
        for i in batch {
            acc = bench_black_box(dispatch_case(id, src64, work64, tmp64, src32, work32, tmp32, sorted64, queries64, text));
        }
        let elapsed = clock_ns() - start;
        chk = acc;
        samples.push((elapsed / batch) as! u64);
    }
    bench_report(name, variant, chk, batch, samples);
}

fn main() {
    var st: u64 = 0x123456789ABCDEF0;
    var src64: u64[>..] = []; src64.resize(SORT_N, 0);
    var src32: u32[>..] = []; src32.resize(SORT_N, 0);
    for i in SORT_N {
        let v = splitmix64_next(st);
        src64[i] = v;
        src32[i] = v as! u32;
    }
    var work64: u64[>..] = []; work64.resize(SORT_N, 0);
    var tmp64: u64[>..] = []; tmp64.resize(SORT_N, 0);
    var work32: u32[>..] = []; work32.resize(SORT_N, 0);
    var tmp32: u32[>..] = []; tmp32.resize(SORT_N, 0);
    var sorted64: u64[>..] = []; sorted64.resize(SORT_N, 0);
    for i in SORT_N { sorted64[i] = src64[i]; }
    sort(sorted64);
    var qst: u64 = 0xCAFEBABE12345678;
    var queries64: u64[>..] = []; queries64.resize(QUERY_N, 0);
    let sort_n_u64: u64 = 1000000;
    for i in QUERY_N {
        let r = splitmix64_next(qst);
        if (i & 1) == 0 { queries64[i] = sorted64[(r % sort_n_u64) as! i64]; }
        else { queries64[i] = r; }
    }
    var text: u8[>..] = []; build_text(text);

    run_case("sort_u64", "idiomatic", 0, src64, work64, tmp64, src32, work32, tmp32, sorted64, queries64, text);
    run_case("sort_u64", "optimized", 1, src64, work64, tmp64, src32, work32, tmp32, sorted64, queries64, text);
    run_case("sort_u32", "idiomatic", 2, src64, work64, tmp64, src32, work32, tmp32, sorted64, queries64, text);
    run_case("sort_u32", "optimized", 3, src64, work64, tmp64, src32, work32, tmp32, sorted64, queries64, text);
    run_case("binary_search", "idiomatic", 4, src64, work64, tmp64, src32, work32, tmp32, sorted64, queries64, text);
    run_case("binary_search", "optimized", 5, src64, work64, tmp64, src32, work32, tmp32, sorted64, queries64, text);
    run_case("string_search", "idiomatic", 6, src64, work64, tmp64, src32, work32, tmp32, sorted64, queries64, text);
    run_case("string_search", "optimized", 7, src64, work64, tmp64, src32, work32, tmp32, sorted64, queries64, text);
}

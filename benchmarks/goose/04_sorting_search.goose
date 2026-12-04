import std;
import os;
import bench_common;

let SORT_N = 100000;
let TEXT_LEN = 524288;

fn hash_u64_arr(a: const u64[:]) -> u64 {
    let n = a.len;
    return a[0] ^ (a[n / 4] * 31) ^ (a[n / 2] * 131) ^ (a[3 * n / 4] * 1009) ^ (a[n - 1] * 65537);
}

fn hash_u32_arr(a: const u32[:]) -> u64 {
    let n = a.len;
    return (a[0] as u64) ^ ((a[n / 4] as u64) * 31) ^ ((a[n / 2] as u64) * 131)
         ^ ((a[3 * n / 4] as u64) * 1009) ^ ((a[n - 1] as u64) * 65537);
}

fn bench_sort_u64_idiomatic(src: const u64[:], work: u64[:]) -> u64 {
    for i in src.len { work[i] = src[i]; }
    sort(work);
    return hash_u64_arr(work);
}

fn radix_pass_u64(src: const u64[:], dst: u64[:], cnt: i64[256]&, shift: u64) {
    var sum = 0;
    for b in 256 { let c = cnt[b]; cnt[b] = sum; sum += c; }
    for v in src {
        let bucket = ((v >> shift) & 255) as i64;
        let pos = cnt[bucket];
        cnt[bucket] = pos + 1;
        dst[pos] = v;
    }
}

fn bench_sort_u64_optimized(src_in: const u64[:], work: u64[:], tmp: u64[:]) -> u64 {
    for i in src_in.len { work[i] = src_in[i]; }
    var h0: i64[256] = [0; 256]; var h1: i64[256] = [0; 256];
    var h2: i64[256] = [0; 256]; var h3: i64[256] = [0; 256];
    var h4: i64[256] = [0; 256]; var h5: i64[256] = [0; 256];
    var h6: i64[256] = [0; 256]; var h7: i64[256] = [0; 256];
    for v in work {
        h0[(v & 255) as i64] += 1; h1[((v >> 8) & 255) as i64] += 1;
        h2[((v >> 16) & 255) as i64] += 1; h3[((v >> 24) & 255) as i64] += 1;
        h4[((v >> 32) & 255) as i64] += 1; h5[((v >> 40) & 255) as i64] += 1;
        h6[((v >> 48) & 255) as i64] += 1; h7[((v >> 56) & 255) as i64] += 1;
    }
    radix_pass_u64(work, tmp, h0, 0);  radix_pass_u64(tmp, work, h1, 8);
    radix_pass_u64(work, tmp, h2, 16); radix_pass_u64(tmp, work, h3, 24);
    radix_pass_u64(work, tmp, h4, 32); radix_pass_u64(tmp, work, h5, 40);
    radix_pass_u64(work, tmp, h6, 48); radix_pass_u64(tmp, work, h7, 56);
    return hash_u64_arr(work);
}

fn bench_sort_u32_idiomatic(src: const u32[:], work: u32[:]) -> u64 {
    for i in src.len { work[i] = src[i]; }
    sort(work);
    return hash_u32_arr(work);
}

fn radix_pass_u32(src: const u32[:], dst: u32[:], cnt: i64[256]&, shift: u32) {
    var sum = 0;
    for b in 256 { let c = cnt[b]; cnt[b] = sum; sum += c; }
    for v in src {
        let bucket = ((v >> shift) & 255) as i64;
        let pos = cnt[bucket];
        cnt[bucket] = pos + 1;
        dst[pos] = v;
    }
}

fn bench_sort_u32_optimized(src_in: const u32[:], work: u32[:], tmp: u32[:]) -> u64 {
    for i in src_in.len { work[i] = src_in[i]; }
    var h0: i64[256] = [0; 256]; var h1: i64[256] = [0; 256];
    var h2: i64[256] = [0; 256]; var h3: i64[256] = [0; 256];
    for v in work {
        h0[(v & 255) as i64] += 1; h1[((v >> 8) & 255) as i64] += 1;
        h2[((v >> 16) & 255) as i64] += 1; h3[((v >> 24) & 255) as i64] += 1;
    }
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
            if sorted[mid] <= target { base = mid; }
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

simd fn search_one_bmh(text: const u8[:], pat: const u8[:]) -> u64 {
    let n = text.len;
    let m = pat.len;
    var shift: i64[256] = [m; 256];
    for k in (m - 1) { shift[pat[k]] = m - 1 - k; }
    let last = pat[m - 1];
    let first = pat[0];
    var count: u64 = 0;
    var sum: u64 = 0;
    var i = 0;
    let limit = n - m;
    while i <= limit {
        let c = text[i + m - 1];
        if c == last && text[i] == first {
            if text[i..i + m] == pat {
                count += 1;
                sum += (i as! u64) + 1;
            }
        }
        i += shift[c];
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
    total += search_one_bmh(text, "status=timeout");
    total += search_one_bmh(text, "worker=13 status");
    total += search_one_bmh(text, "latency=247ms");
    total += search_one_bmh(text, "req=0999");
    total += search_one_bmh(text, "2026-12-03 WARN");
    total += search_one_bmh(text, "retry=3 code=503");
    total += search_one_bmh(text, "cache=miss shard");
    total += search_one_bmh(text, "worker=07 status=ok");
    total += search_one_bmh(text, "nonexistent_needle");
    total += search_one_bmh(text, "latency=000ms");
    total += search_one_bmh(text, "INFO worker=15");
    total += search_one_bmh(text, "shard=04 ok");
    total += search_one_bmh(text, "ERR disk_full");
    total += search_one_bmh(text, "req=0420\n");
    total += search_one_bmh(text, "status=ok latency=111");
    total += search_one_bmh(text, "worker=00 status=ok");
    return total;
}

fn run_case(name: const u8[:], variant: const u8[:], id: i64,
            src64: const u64[:], work64: u64[:], tmp64: u64[:],
            src32: const u32[:], work32: u32[:], tmp32: u32[:],
            sorted64: const u64[:], queries64: const u64[:], text: const u8[:]) {
    let min_ns: i64 = 15000000;
    let num_samples = 15;
    let t0 = clock_ns();
    var chk: u64 = 0;
    if id == 0 { chk = bench_sort_u64_idiomatic(src64, work64); }
    else if id == 1 { chk = bench_sort_u64_optimized(src64, work64, tmp64); }
    else if id == 2 { chk = bench_sort_u32_idiomatic(src32, work32); }
    else if id == 3 { chk = bench_sort_u32_optimized(src32, work32, tmp32); }
    else if id == 4 { chk = bench_bsearch_idiomatic(sorted64, queries64); }
    else if id == 5 { chk = bench_bsearch_optimized(sorted64, queries64); }
    else if id == 6 { chk = bench_strsearch_idiomatic(text); }
    else { chk = bench_strsearch_optimized(text); }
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
            if id == 0 { acc = bench_sort_u64_idiomatic(src64, work64); }
            else if id == 1 { acc = bench_sort_u64_optimized(src64, work64, tmp64); }
            else if id == 2 { acc = bench_sort_u32_idiomatic(src32, work32); }
            else if id == 3 { acc = bench_sort_u32_optimized(src32, work32, tmp32); }
            else if id == 4 { acc = bench_bsearch_idiomatic(sorted64, queries64); }
            else if id == 5 { acc = bench_bsearch_optimized(sorted64, queries64); }
            else if id == 6 { acc = bench_strsearch_idiomatic(text); }
            else { acc = bench_strsearch_optimized(text); }
            acc = bench_black_box(acc);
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
    var queries64: u64[>..] = []; queries64.resize(SORT_N, 0);
    for i in SORT_N {
        let r = splitmix64_next(qst);
        if (i & 1) == 0 { queries64[i] = sorted64[(r % (SORT_N as! u64)) as! i64]; }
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

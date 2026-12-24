const std = @import("std");
const builtin = @import("builtin");
const common = @import("bench_common.zig");

const SORT_N: usize = 1_000_000;
const QUERY_N: usize = 100_000;
const TEXT_LEN: usize = 524_288;

var g_src_u64: [SORT_N]u64 = undefined;
var g_work_u64: [SORT_N]u64 = undefined;
var g_tmp_u64: [SORT_N]u64 = undefined;

var g_src_u32: [SORT_N]u32 = undefined;
var g_work_u32: [SORT_N]u32 = undefined;
var g_tmp_u32: [SORT_N]u32 = undefined;

var g_sorted_u64: [SORT_N]u64 = undefined;
var g_queries_u64: [QUERY_N]u64 = undefined;
var g_text: [TEXT_LEN + 128]u8 = undefined;

const PATTERNS = [_][]const u8{
    "status=timeout",
    "worker=13 status",
    "latency=247ms",
    "req=0999",
    "2026-12-03 WARN",
    "retry=3 code=503",
    "cache=miss shard",
    "worker=07 status=ok",
    "nonexistent_needle",
    "latency=000ms",
    "INFO worker=15",
    "shard=04 ok",
    "ERR disk_full",
    "req=0420\n",
    "status=ok latency=111",
    "worker=00 status=ok",
};

fn sortInit() void {
    var st: u64 = 0x123456789ABCDEF0;
    for (0..SORT_N) |i| {
        const v = common.splitmix64Next(&st);
        g_src_u64[i] = v;
        g_src_u32[i] = @truncate(v);
    }
    @memcpy(&g_sorted_u64, &g_src_u64);
    std.sort.pdq(u64, &g_sorted_u64, {}, std.sort.asc(u64));
    var qst: u64 = 0xCAFEBABE12345678;
    for (0..QUERY_N) |i| {
        const r = common.splitmix64Next(&qst);
        if ((i & 1) == 0) {
            g_queries_u64[i] = g_sorted_u64[@intCast(r % SORT_N)];
        } else {
            g_queries_u64[i] = r;
        }
    }
}

fn textInit() void {
    var pos: usize = 0;
    var id: usize = 0;
    var line_buf: [160]u8 = undefined;
    while (pos < TEXT_LEN) : (id += 1) {
        const line = if (id % 97 == 0)
            std.fmt.bufPrint(&line_buf, "2026-12-03 WARN worker={d:0>2} status=timeout retry=3 code=503 req={d:0>4}\n", .{ id % 16, id % 1000 }) catch unreachable
        else if (id % 53 == 0)
            std.fmt.bufPrint(&line_buf, "2026-12-03 INFO worker={d:0>2} cache=miss shard={d:0>2} ok req={d:0>4}\n", .{ id % 16, id % 8, id % 1000 }) catch unreachable
        else
            std.fmt.bufPrint(&line_buf, "2026-12-03 INFO worker={d:0>2} status=ok latency={d:0>3}ms req={d:0>4}\n", .{ id % 16, (id * 37) % 250, id % 1000 }) catch unreachable;
        const take = @min(line.len, TEXT_LEN - pos);
        @memcpy(g_text[pos .. pos + take], line[0..take]);
        pos += take;
    }
    @memset(g_text[TEXT_LEN..], 0);
}

inline fn hashU64Arr(a: []const u64) u64 {
    const n = a.len;
    return a[0] ^ (a[n / 4] *% 31) ^ (a[n / 2] *% 131) ^ (a[3 * n / 4] *% 1009) ^ (a[n - 1] *% 65537);
}

inline fn hashU32Arr(a: []const u32) u64 {
    const n = a.len;
    return @as(u64, a[0]) ^ (@as(u64, a[n / 4]) *% 31) ^ (@as(u64, a[n / 2]) *% 131) ^
        (@as(u64, a[3 * n / 4]) *% 1009) ^ (@as(u64, a[n - 1]) *% 65537);
}

inline fn insertionSortU64(a: []u64) void {
    var i: usize = 1;
    while (i < a.len) : (i += 1) {
        const key = a[i];
        var j = i;
        while (j > 0 and a[j - 1] > key) : (j -= 1) {
            a[j] = a[j - 1];
        }
        a[j] = key;
    }
}

fn benchSortU64Idiomatic() u64 {
    const n = common.blackBoxUsize(SORT_N);
    @memcpy(g_work_u64[0..n], g_src_u64[0..n]);
    std.sort.pdq(u64, g_work_u64[0..n], {}, std.sort.asc(u64));
    return hashU64Arr(g_work_u64[0..n]);
}

fn benchSortU64Optimized() u64 {
    const n = common.blackBoxUsize(SORT_N);
    @memcpy(g_work_u64[0..n], g_src_u64[0..n]);
    var starts0: [256]u32 = undefined;
    var cursors0: [256]u32 = @splat(0);
    for (g_work_u64[0..n]) |v| {
        cursors0[@intCast(v >> 56)] += 1;
    }
    if (cursors0[@intCast(g_work_u64[0] >> 56)] == n) {
        std.sort.pdq(u64, g_work_u64[0..n], {}, std.sort.asc(u64));
        return hashU64Arr(g_work_u64[0..n]);
    }
    var sum: u32 = 0;
    for (0..256) |b| {
        const c = cursors0[b];
        starts0[b] = sum;
        cursors0[b] = sum;
        sum += c;
    }
    for (g_work_u64[0..n]) |v| {
        const b: usize = @intCast(v >> 56);
        const pos = cursors0[b];
        cursors0[b] = pos + 1;
        g_tmp_u64[pos] = v;
    }
    var hist1: [256]u32 = undefined;
    for (0..256) |b| {
        const start: usize = starts0[b];
        const end: usize = cursors0[b];
        const cnt = end - start;
        if (cnt == 0) continue;
        const aux_b = g_tmp_u64[start..end];
        const dst_b = g_work_u64[start..end];
        if (cnt <= 32) {
            @memcpy(dst_b, aux_b);
            if (cnt > 1) insertionSortU64(dst_b);
        } else {
            @memset(&hist1, 0);
            for (aux_b) |v| {
                hist1[@intCast((v >> 48) & 255)] += 1;
            }
            var s1: u32 = 0;
            var max_c: u32 = 0;
            for (0..256) |k| {
                const c = hist1[k];
                if (c > max_c) max_c = c;
                hist1[k] = s1;
                s1 += c;
            }
            if (max_c <= 32) {
                for (aux_b) |v| {
                    const sb: usize = @intCast((v >> 48) & 255);
                    const pos = hist1[sb];
                    hist1[sb] = pos + 1;
                    dst_b[pos] = v;
                }
                insertionSortU64(dst_b);
            } else {
                @memcpy(dst_b, aux_b);
                std.sort.pdq(u64, dst_b, {}, std.sort.asc(u64));
            }
        }
    }
    return hashU64Arr(g_work_u64[0..n]);
}

fn benchSortU32Idiomatic() u64 {
    const n = common.blackBoxUsize(SORT_N);
    @memcpy(g_work_u32[0..n], g_src_u32[0..n]);
    std.sort.pdq(u32, g_work_u32[0..n], {}, std.sort.asc(u32));
    return hashU32Arr(g_work_u32[0..n]);
}

fn benchSortU32Optimized() u64 {
    const n = common.blackBoxUsize(SORT_N);
    @memcpy(g_work_u32[0..n], g_src_u32[0..n]);
    var hist: [4][256]u32 = std.mem.zeroes([4][256]u32);
    for (g_work_u32[0..n]) |v| {
        hist[0][v & 255] += 1;
        hist[1][(v >> 8) & 255] += 1;
        hist[2][(v >> 16) & 255] += 1;
        hist[3][(v >> 24) & 255] += 1;
    }
    var src: []u32 = g_work_u32[0..n];
    var dst: []u32 = g_tmp_u32[0..n];
    inline for (0..4) |p| {
        var sum: u32 = 0;
        for (0..256) |b| {
            const c = hist[p][b];
            hist[p][b] = sum;
            sum += c;
        }
        const shift: u5 = @intCast(p * 8);
        for (src) |v| {
            const bucket: usize = (v >> shift) & 255;
            const pos = hist[p][bucket];
            hist[p][bucket] = pos + 1;
            dst[pos] = v;
        }
        const t = src;
        src = dst;
        dst = t;
    }
    return hashU32Arr(src);
}

fn benchBsearchIdiomatic() u64 {
    const n = common.blackBoxUsize(SORT_N);
    const qn = common.blackBoxUsize(QUERY_N);
    var acc: u64 = 0;
    for (g_queries_u64[0..qn]) |target| {
        var lo: usize = 0;
        var hi: usize = n;
        var found: usize = std.math.maxInt(usize);
        while (lo < hi) {
            const mid = lo + ((hi - lo) >> 1);
            const v = g_sorted_u64[mid];
            if (v < target) {
                lo = mid + 1;
            } else if (v > target) {
                hi = mid;
            } else {
                found = mid;
                break;
            }
        }
        if (found != std.math.maxInt(usize)) {
            acc += @as(u64, found) + 1;
        }
    }
    return acc;
}

fn benchBsearchOptimized() u64 {
    const n = common.blackBoxUsize(SORT_N);
    const qn = common.blackBoxUsize(QUERY_N);
    var acc: u64 = 0;
    for (g_queries_u64[0..qn]) |target| {
        var base: usize = 0;
        var len: usize = n;
        while (len > 1) {
            const half = len >> 1;
            const mid = base + half;
            const v = g_sorted_u64[mid];
            if (comptime builtin.cpu.arch == .x86_64) {
                asm (
                    \\cmp %[target], %[v]
                    \\cmovbe %[mid], %[base]
                    : [base] "+r" (base),
                    : [v] "r" (v),
                      [target] "r" (target),
                      [mid] "r" (mid),
                    : .{ .cc = true }
                );
            } else {
                base = if (v <= target) mid else base;
            }
            len -= half;
        }
        if (g_sorted_u64[base] == target) {
            acc += @as(u64, base) + 1;
        }
    }
    return acc;
}

fn benchStrsearchIdiomatic() u64 {
    const n = common.blackBoxUsize(TEXT_LEN);
    const hay = g_text[0..n];
    var total: u64 = 0;
    for (PATTERNS) |pat| {
        const m = pat.len;
        const first = pat[0];
        var count: u64 = 0;
        var i: usize = 0;
        const limit = n - m + 1;
        while (i < limit) : (i += 1) {
            if (hay[i] == first and std.mem.eql(u8, hay[i .. i + m], pat)) {
                count += 1;
                total += @as(u64, i) + 1;
            }
        }
        total += count * 1_000_003;
    }
    return total;
}

fn benchStrsearchOptimized() u64 {
    const n = common.blackBoxUsize(TEXT_LEN);
    const V32 = @Vector(32, u8);
    const B32 = @Vector(32, u1);
    var total: u64 = 0;
    for (PATTERNS) |pat| {
        const m = pat.len;
        const last_off = m - 1;
        const vfirst: V32 = @splat(pat[0]);
        const vlast: V32 = @splat(pat[last_off]);
        var count: u64 = 0;
        const limit = n - m + 1;
        var i: usize = 0;
        while (i + 128 <= limit) : (i += 128) {
            const c0: V32 = g_text[i..][0..32].*;
            const d0: V32 = g_text[i + last_off ..][0..32].*;
            const e0: B32 = @as(B32, @bitCast(c0 == vfirst)) & @as(B32, @bitCast(d0 == vlast));

            const c1: V32 = g_text[i + 32 ..][0..32].*;
            const d1: V32 = g_text[i + 32 + last_off ..][0..32].*;
            const e1: B32 = @as(B32, @bitCast(c1 == vfirst)) & @as(B32, @bitCast(d1 == vlast));

            const c2: V32 = g_text[i + 64 ..][0..32].*;
            const d2: V32 = g_text[i + 64 + last_off ..][0..32].*;
            const e2: B32 = @as(B32, @bitCast(c2 == vfirst)) & @as(B32, @bitCast(d2 == vlast));

            const c3: V32 = g_text[i + 96 ..][0..32].*;
            const d3: V32 = g_text[i + 96 + last_off ..][0..32].*;
            const e3: B32 = @as(B32, @bitCast(c3 == vfirst)) & @as(B32, @bitCast(d3 == vlast));

            const any_vec: B32 = (e0 | e1) | (e2 | e3);
            if (@as(u32, @bitCast(any_vec)) != 0) {
                const masks = [4]u32{
                    @bitCast(e0),
                    @bitCast(e1),
                    @bitCast(e2),
                    @bitCast(e3),
                };
                for (masks, 0..) |m_init, k| {
                    var mask = m_init;
                    const base_pos = i + k * 32;
                    while (mask != 0) {
                        const bit: usize = @ctz(mask);
                        mask &= mask - 1;
                        const pos = base_pos + bit;
                        if (std.mem.eql(u8, g_text[pos + 1 .. pos + last_off], pat[1..last_off])) {
                            count += 1;
                            total += @as(u64, pos) + 1;
                        }
                    }
                }
            }
        }
        while (i + 32 <= limit) : (i += 32) {
            const c0: V32 = g_text[i..][0..32].*;
            const d0: V32 = g_text[i + last_off ..][0..32].*;
            const e0: B32 = @as(B32, @bitCast(c0 == vfirst)) & @as(B32, @bitCast(d0 == vlast));
            var mask: u32 = @bitCast(e0);
            while (mask != 0) {
                const bit: usize = @ctz(mask);
                mask &= mask - 1;
                const pos = i + bit;
                if (std.mem.eql(u8, g_text[pos + 1 .. pos + last_off], pat[1..last_off])) {
                    count += 1;
                    total += @as(u64, pos) + 1;
                }
            }
        }
        while (i < limit) : (i += 1) {
            if (g_text[i] == pat[0] and std.mem.eql(u8, g_text[i .. i + m], pat)) {
                count += 1;
                total += @as(u64, i) + 1;
            }
        }
        total += count * 1_000_003;
    }
    return total;
}

pub fn main() void {
    sortInit();
    textInit();
    common.run("sort_u64", "idiomatic", benchSortU64Idiomatic, 15_000_000, 15);
    common.run("sort_u64", "optimized", benchSortU64Optimized, 15_000_000, 15);
    common.run("sort_u32", "idiomatic", benchSortU32Idiomatic, 15_000_000, 15);
    common.run("sort_u32", "optimized", benchSortU32Optimized, 15_000_000, 15);
    common.run("binary_search", "idiomatic", benchBsearchIdiomatic, 15_000_000, 15);
    common.run("binary_search", "optimized", benchBsearchOptimized, 15_000_000, 15);
    common.run("string_search", "idiomatic", benchStrsearchIdiomatic, 15_000_000, 15);
    common.run("string_search", "optimized", benchStrsearchOptimized, 15_000_000, 15);
}

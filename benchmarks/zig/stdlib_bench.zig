// Zig 0.17.1 peer for Dewdrop Stdlib Benchmark Suite (-OReleaseFast -mcpu=x86_64_v3)
const std = @import("std");
const linux = std.os.linux;

const allocator = std.heap.smp_allocator;
const MIN_SAMPLE_NS: u64 = 15_000_000;
const TIMED_SAMPLES: usize = 11;

inline fn nowNs() u64 {
    var ts: linux.timespec = undefined;
    _ = linux.clock_gettime(.MONOTONIC, &ts);
    return @as(u64, @intCast(ts.sec)) * 1_000_000_000 + @as(u64, @intCast(ts.nsec));
}

inline fn blackBoxU64(x: u64) u64 {
    var v = x;
    asm volatile (""
        : [v] "+r" (v),
        :
        : .{ .memory = true }
    );
    return v;
}

fn writeStdoutAll(bytes: []const u8) void {
    var off: usize = 0;
    while (off < bytes.len) {
        const rc = linux.write(1, bytes.ptr + off, bytes.len - off);
        const signed: isize = @bitCast(rc);
        if (signed <= 0) break;
        off += rc;
    }
}

fn sm64Mix(x: u64) u64 {
    const z1 = (x ^ (x >> 30)) *% 13787848793156543929;
    const z2 = (z1 ^ (z1 >> 27)) *% 10723151780598845931;
    return z2 ^ (z2 >> 31);
}

fn fillPatternBytes(out: []u8, seed: u64) void {
    var s = seed;
    for (out) |*b| {
        s +%= 11400714819323198485;
        b.* = @truncate(sm64Mix(s));
    }
}

fn fillAsciiText(out: []u8) void {
    var s: u64 = 0x123456789abcdef0;
    for (out) |*b| {
        s +%= 11400714819323198485;
        const v: u32 = @truncate(sm64Mix(s) & 63);
        b.* = if (v < 26) @intCast(65 + v) else if (v < 52) @intCast(97 + (v - 26)) else if (v < 62) @intCast(48 + (v - 52)) else if (v == 62) 32 else 10;
    }
}

fn fillUtf8Mixed(out: []u8) void {
    var tmp: [65552]u8 = undefined;
    var len: usize = 0;
    var i: u32 = 0;
    while (len < out.len) : (i += 1) {
        const r = i & 15;
        if (r < 12) {
            tmp[len] = @intCast(97 + (i % 26));
            len += 1;
        } else if (r == 12) {
            tmp[len] = 0xc3;
            tmp[len + 1] = 0xa9;
            len += 2;
        } else if (r == 13) {
            tmp[len] = 0xce;
            tmp[len + 1] = 0xb1;
            len += 2;
        } else if (r == 14) {
            tmp[len] = 0xe4;
            tmp[len + 1] = 0xb8;
            tmp[len + 2] = 0xad;
            len += 3;
        } else {
            tmp[len] = 0xf0;
            tmp[len + 1] = 0x9f;
            tmp[len + 2] = 0x9a;
            tmp[len + 3] = 0x80;
            len += 4;
        }
    }
    @memcpy(out, tmp[0..out.len]);
    if (out.len >= 4) {
        out[out.len - 4] = 'a';
        out[out.len - 3] = 'b';
        out[out.len - 2] = 'c';
        out[out.len - 1] = 'd';
    }
}

fn digestChk(d: []const u8) u64 {
    var h: u64 = 0;
    for (d[0..8]) |b| h = (h << 8) | b;
    return h;
}

fn sortSamples(a: []u64) void {
    var i: usize = 1;
    while (i < a.len) : (i += 1) {
        const key = a[i];
        var j = i;
        while (j > 0 and a[j - 1] > key) : (j -= 1) a[j] = a[j - 1];
        a[j] = key;
    }
}

fn runCase(group: []const u8, name: []const u8, ctx: anytype, comptime func: anytype) void {
    const t0 = nowNs();
    var chk = blackBoxU64(func(ctx));
    var dt = nowNs() - t0;
    var batch: u64 = 1;
    if (dt < MIN_SAMPLE_NS) {
        if (dt == 0) dt = 1;
        batch = MIN_SAMPLE_NS / dt;
        if (batch < 1) batch = 1;
        if (batch > 200_000) batch = 200_000;
    }
    var samples: [TIMED_SAMPLES]u64 = undefined;
    for (0..TIMED_SAMPLES) |s| {
        const s0 = nowNs();
        var k: u64 = 0;
        while (k < batch) : (k += 1) {
            chk = blackBoxU64(func(ctx));
        }
        samples[s] = (nowNs() - s0) / batch;
    }
    sortSamples(&samples);
    const med = samples[TIMED_SAMPLES / 2];
    const min_v = samples[0];
    const p95 = samples[(TIMED_SAMPLES - 1) * 95 / 100];
    var buf: [256]u8 = undefined;
    const line = std.fmt.bufPrint(&buf, "RESULT {s} {s} {d} {d} {d} {d} {d}\n", .{ group, name, chk, batch, med, min_v, p95 }) catch unreachable;
    writeStdoutAll(line);
}

// --- Group 3: bytes_utf8 ---
const BytesCtx = struct { a: []const u8, b: []const u8, hay: []const u8, needle: []const u8, u8buf: []const u8 };

inline fn blackBoxSlice(s: []const u8) []const u8 {
    var p = s.ptr;
    asm volatile ("" : [p] "+r" (p) : : .{ .memory = true });
    return p[0..s.len];
}

fn benchBytesEq(c: BytesCtx) u64 {
    var acc: u64 = 0;
    for (0..256) |_| if (std.mem.eql(u8, blackBoxSlice(c.a), blackBoxSlice(c.b))) { acc += 1; };
    return acc;
}
fn benchFindByte(c: BytesCtx) u64 {
    var acc: u64 = 0;
    for (0..256) |_| if (std.mem.indexOfScalar(u8, blackBoxSlice(c.hay), '!')) |p| { acc += p; };
    return acc;
}
fn benchFindSub(c: BytesCtx) u64 {
    var acc: u64 = 0;
    for (0..64) |_| if (std.mem.indexOf(u8, blackBoxSlice(c.hay), blackBoxSlice(c.needle))) |p| { acc += p; };
    return acc;
}
fn benchCopyAppend(c: BytesCtx) u64 {
    var acc: u64 = 0;
    for (0..64) |_| {
        const src = blackBoxSlice(c.a);
        const dst = allocator.alloc(u8, src.len) catch unreachable;
        @memcpy(dst, src);
        std.mem.doNotOptimizeAway(dst.ptr);
        acc += dst.len + dst[dst.len - 1];
        allocator.free(dst);
    }
    return acc;
}
fn benchAsciiLower(c: BytesCtx) u64 {
    var acc: u64 = 0;
    for (0..32) |_| {
        const src = blackBoxSlice(c.a);
        const out = allocator.alloc(u8, src.len) catch unreachable;
        for (src, 0..) |ch, idx| out[idx] = std.ascii.toLower(ch);
        std.mem.doNotOptimizeAway(out.ptr);
        acc += out.len + out[0] + out[out.len - 1];
        allocator.free(out);
    }
    return acc;
}
fn benchUtf8Valid(c: BytesCtx) u64 {
    var acc: u64 = 0;
    for (0..32) |_| {
        const s = blackBoxSlice(c.u8buf);
        std.mem.doNotOptimizeAway(s.ptr);
        if (std.unicode.utf8ValidateSlice(s)) { acc += 1; }
    }
    return acc;
}
fn benchUtf8Count(c: BytesCtx) u64 {
    var acc: u64 = 0;
    for (0..32) |_| {
        const s = blackBoxSlice(c.u8buf);
        std.mem.doNotOptimizeAway(s.ptr);
        acc += std.unicode.utf8CountCodepoints(s) catch 0;
    }
    return acc;
}

// --- Group 4: crypto ---
const CryptoCtx = struct { d256: []const u8, d64: []const u8, d64b: []const u8, key: []const u8, salt: []const u8 };

fn benchCrc32(c: CryptoCtx) u64 {
    return std.hash.Crc32.hash(c.d256);
}
fn benchSha256(c: CryptoCtx) u64 {
    var out: [32]u8 = undefined;
    std.crypto.hash.sha2.Sha256.hash(c.d256, &out, .{});
    return digestChk(&out);
}
fn benchSha512(c: CryptoCtx) u64 {
    var out: [64]u8 = undefined;
    std.crypto.hash.sha2.Sha512.hash(c.d256, &out, .{});
    return digestChk(&out);
}
fn benchBlake3(c: CryptoCtx) u64 {
    var out: [32]u8 = undefined;
    std.crypto.hash.Blake3.hash(c.d256, &out, .{});
    return digestChk(&out);
}
fn benchHmacSha256(c: CryptoCtx) u64 {
    var out: [32]u8 = undefined;
    std.crypto.auth.hmac.sha2.HmacSha256.create(&out, c.d64, c.key);
    return digestChk(&out);
}
fn benchPbkdf2(c: CryptoCtx) u64 {
    var out: [32]u8 = undefined;
    std.crypto.pwhash.pbkdf2(&out, c.key, c.salt, 1000, std.crypto.auth.hmac.sha2.HmacSha256) catch unreachable;
    return digestChk(&out);
}
fn benchCtEq(c: CryptoCtx) u64 {
    var acc: u64 = 0;
    for (0..128) |_| {
        const a = blackBoxSlice(c.d64);
        const b = blackBoxSlice(c.d64b);
        std.mem.doNotOptimizeAway(a.ptr);
        std.mem.doNotOptimizeAway(b.ptr);
        var diff: u8 = 0;
        for (a, b) |x, y| diff |= x ^ y;
        if (diff == 0) acc += 1;
    }
    return acc;
}

// --- Group 5: compress ---
const CompCtx = struct { d256: []const u8 };
fn benchAdler32(c: CompCtx) u64 {
    return std.hash.Adler32.hash(c.d256);
}

// --- Group 6: numbers ---
const NumCtx = struct { ubuf: []const u8, uoffs: []const u32, fbuf: []const u8, foffs: []const u32 };

fn benchFmtU64(_: NumCtx) u64 {
    var out = allocator.alloc(u8, 220000) catch unreachable;
    defer allocator.free(out);
    var pos: usize = 0;
    var s: u64 = 0x9e3779b97f4a7c15;
    var i: u32 = 0;
    while (i < 10000) : (i += 1) {
        s +%= 11400714819323198485;
        const v = sm64Mix(s) >> @intCast((i & 3) * 16);
        const sl = std.fmt.bufPrint(out[pos..], "{d}\n", .{v}) catch unreachable;
        pos += sl.len;
    }
    return std.hash.Adler32.hash(out[0..pos]);
}

fn benchParseU64(c: NumCtx) u64 {
    var acc: u64 = 0;
    var i: usize = 0;
    while (i < c.uoffs.len) : (i += 2) {
        acc +%= std.fmt.parseInt(u64, c.ubuf[c.uoffs[i]..c.uoffs[i + 1]], 10) catch 0;
    }
    return acc;
}

fn benchFmtF64(_: NumCtx) u64 {
    var out = allocator.alloc(u8, 200000) catch unreachable;
    defer allocator.free(out);
    var pos: usize = 0;
    var i: u32 = 0;
    while (i < 10000) : (i += 1) {
        const v: f64 = @as(f64, @floatFromInt(i)) * 0.3141592653589793 - 1500.25;
        const sl = std.fmt.bufPrint(out[pos..], "{d:.6}\n", .{v}) catch unreachable;
        pos += sl.len;
    }
    return std.hash.Adler32.hash(out[0..pos]);
}

fn benchParseF64(c: NumCtx) u64 {
    var sum: f64 = 0.0;
    var i: usize = 0;
    while (i < c.foffs.len) : (i += 2) {
        sum += (std.fmt.parseFloat(f64, c.fbuf[c.foffs[i]..c.foffs[i + 1]]) catch 0.0) * 1e-23;
    }
    return @as(u64, @bitCast(sum)) >> 16;
}

// --- Group 7: parsers (JSON) ---
const JsonCtx = struct { doc: []const u8 };
fn benchJsonScan(c: JsonCtx) u64 {
    var scanner = std.json.Scanner.initCompleteInput(allocator, c.doc);
    defer scanner.deinit();
    var acc: u64 = 0;
    var want_score = false;
    while (true) {
        const tok = scanner.next() catch break;
        switch (tok) {
            .end_of_document => break,
            .string => |s| {
                want_score = std.mem.eql(u8, s, "score");
                acc += 1;
            },
            .number => |n| {
                if (want_score) {
                    acc += std.fmt.parseInt(u64, n, 10) catch 0;
                    want_score = false;
                }
                acc += 1;
            },
            else => {
                want_score = false;
                acc += 1;
            },
        }
    }
    return acc;
}

// --- Group 8: alloc_io ---
const AllocCtx = struct { chunk: []const u8 };
fn benchGrow256k(c: AllocCtx) u64 {
    var acc: u64 = 0;
    for (0..8) |_| {
        var list: std.ArrayList(u8) = .empty;
        for (0..4096) |_| list.appendSlice(allocator, blackBoxSlice(c.chunk)) catch unreachable;
        std.mem.doNotOptimizeAway(list.items.ptr);
        acc += list.items.len + list.items[list.items.len - 1];
        list.deinit(allocator);
    }
    return acc;
}

// --- Group 10: math ---
const EmptyCtx = struct {};
fn benchMathExpLn(_: EmptyCtx) u64 {
    var acc: f64 = 0.0;
    var i: u32 = 1;
    while (i <= 50000) : (i += 1) {
        const x = @as(f64, @floatFromInt(i)) * 0.0001 - 2.5;
        acc += @log(@exp(x) + 1.0);
    }
    return @as(u64, @bitCast(acc)) >> 20;
}
fn benchMathSinCos(_: EmptyCtx) u64 {
    var acc: f64 = 0.0;
    var i: u32 = 0;
    while (i < 50000) : (i += 1) {
        const x = @as(f64, @floatFromInt(i)) * 0.0013 - 30.0;
        const s = @sin(x);
        const co = @cos(x);
        acc += s * s + co * co;
    }
    return @as(u64, @bitCast(acc)) >> 20;
}
fn benchMathAtan2Pow(_: EmptyCtx) u64 {
    var acc: f64 = 0.0;
    var i: u32 = 1;
    while (i <= 20000) : (i += 1) {
        const y = @as(f64, @floatFromInt(i)) * 0.0005 - 5.0;
        const x = @as(f64, @floatFromInt((i * 7) & 1023)) * 0.01 - 5.0;
        acc += std.math.atan2(y, x) + std.math.pow(f64, 1.0 + @as(f64, @floatFromInt(i & 255)) * 0.01, 2.35);
    }
    return @as(u64, @bitCast(acc)) >> 20;
}
fn benchMathExpm1Log1pCbrt(_: EmptyCtx) u64 {
    var acc: f64 = 0.0;
    var i: u32 = 1;
    while (i <= 50000) : (i += 1) {
        const x = @as(f64, @floatFromInt(i)) * 0.00002;
        acc += std.math.expm1(x) + std.math.log1p(x) + std.math.cbrt(x * 1000.0);
    }
    return @as(u64, @bitCast(acc)) >> 20;
}

fn wantGroup(filter: ?[]const u8, g: []const u8) bool {
    if (filter) |f| return std.mem.eql(u8, f, g);
    return true;
}

pub fn main(init: std.process.Init.Minimal) !void {
    var filter: ?[]const u8 = null;
    const argv = init.args.vector;
    var arg_i: usize = 1;
    while (arg_i < argv.len) : (arg_i += 1) {
        const arg = std.mem.span(argv[arg_i]);
        if (std.mem.eql(u8, arg, "--group") and arg_i + 1 < argv.len) {
            arg_i += 1;
            filter = std.mem.span(argv[arg_i]);
        }
    }

    // bytes_utf8
    if (wantGroup(filter, "bytes_utf8")) {
        const a = try allocator.alloc(u8, 65536);
        defer allocator.free(a);
        const b = try allocator.alloc(u8, 65536);
        defer allocator.free(b);
        const hay = try allocator.alloc(u8, 65536);
        defer allocator.free(hay);
        const u8buf = try allocator.alloc(u8, 65536);
        defer allocator.free(u8buf);
        fillAsciiText(a);
        @memcpy(b, a);
        @memcpy(hay, a);
        hay[65500] = '!';
        const needle = "NEEDLE_12345";
        @memcpy(hay[65400..65412], needle);
        fillUtf8Mixed(u8buf);
        const bc = BytesCtx{ .a = a, .b = b, .hay = hay, .needle = needle, .u8buf = u8buf };
        runCase("bytes_utf8", "bytes_eq_64k", bc, benchBytesEq);
        runCase("bytes_utf8", "bytes_find_byte_64k", bc, benchFindByte);
        runCase("bytes_utf8", "bytes_find_sub_64k", bc, benchFindSub);
        runCase("bytes_utf8", "bytes_copy_append_64k", bc, benchCopyAppend);
        runCase("bytes_utf8", "bytes_ascii_lower_64k", bc, benchAsciiLower);
        runCase("bytes_utf8", "utf8_valid_64k", bc, benchUtf8Valid);
        runCase("bytes_utf8", "utf8_char_count_64k", bc, benchUtf8Count);
    }

    // crypto & compress
    if (wantGroup(filter, "crypto") or wantGroup(filter, "compress")) {
        const d256 = try allocator.alloc(u8, 262144);
        defer allocator.free(d256);
        fillPatternBytes(d256, 0xfeedfacecafebeef);
        if (wantGroup(filter, "crypto")) {
            const d64 = try allocator.alloc(u8, 65536);
            defer allocator.free(d64);
            const d64b = try allocator.alloc(u8, 65536);
            defer allocator.free(d64b);
            fillPatternBytes(d64, 0xfeedfacecafebeef);
            @memcpy(d64b, d64);
            const cc = CryptoCtx{ .d256 = d256, .d64 = d64, .d64b = d64b, .key = "super-secret-benchmark-key-0123456789", .salt = "benchmark-salt-16b" };
            runCase("crypto", "crc32_256k", cc, benchCrc32);
            runCase("crypto", "sha256_256k", cc, benchSha256);
            runCase("crypto", "sha512_256k", cc, benchSha512);
            runCase("crypto", "blake3_256k", cc, benchBlake3);
            runCase("crypto", "hmac_sha256_64k", cc, benchHmacSha256);
            runCase("crypto", "pbkdf2_sha256_1k", cc, benchPbkdf2);
            runCase("crypto", "ct_bytes_equal_64k", cc, benchCtEq);
        }
        if (wantGroup(filter, "compress")) {
            runCase("compress", "adler32_256k", CompCtx{ .d256 = d256 }, benchAdler32);
        }
    }

    // numbers
    if (wantGroup(filter, "numbers")) {
        var ubuf = try allocator.alloc(u8, 220000);
        defer allocator.free(ubuf);
        var uoffs = try allocator.alloc(u32, 20000);
        defer allocator.free(uoffs);
        var upos: usize = 0;
        var s: u64 = 0x9e3779b97f4a7c15;
        for (0..10000) |i| {
            uoffs[i * 2] = @intCast(upos);
            s +%= 11400714819323198485;
            const v = sm64Mix(s) >> @intCast((i & 3) * 16);
            const sl = try std.fmt.bufPrint(ubuf[upos..], "{d}", .{v});
            upos += sl.len;
            uoffs[i * 2 + 1] = @intCast(upos);
            ubuf[upos] = '\n';
            upos += 1;
        }
        var fbuf = try allocator.alloc(u8, 240000);
        defer allocator.free(fbuf);
        var foffs = try allocator.alloc(u32, 20000);
        defer allocator.free(foffs);
        var fpos: usize = 0;
        const fstrs = [_][]const u8{ "3.141592653589793", "-12345.67890123", "6.02214076e23", "1.602176634e-19" };
        for (0..10000) |i| {
            foffs[i * 2] = @intCast(fpos);
            const st = fstrs[i & 3];
            @memcpy(fbuf[fpos .. fpos + st.len], st);
            fpos += st.len;
            foffs[i * 2 + 1] = @intCast(fpos);
            fbuf[fpos] = '\n';
            fpos += 1;
        }
        const nc = NumCtx{ .ubuf = ubuf, .uoffs = uoffs, .fbuf = fbuf, .foffs = foffs };
        runCase("numbers", "fmt_u64_10k", nc, benchFmtU64);
        runCase("numbers", "parse_u64_10k", nc, benchParseU64);
        runCase("numbers", "fmt_f64_10k", nc, benchFmtF64);
        runCase("numbers", "parse_f64_10k", nc, benchParseF64);
    }

    // parsers (JSON)
    if (wantGroup(filter, "parsers")) {
        var jlist: std.ArrayList(u8) = .empty;
        defer jlist.deinit(allocator);
        try jlist.append(allocator, '[');
        var jtmp: [256]u8 = undefined;
        for (0..600) |i| {
            if (i > 0) try jlist.append(allocator, ',');
            const piece = try std.fmt.bufPrint(&jtmp, "{{\"id\":{d},\"name\":\"item_{d}\",\"active\":true,\"score\":{d},\"tags\":[\"alpha\",\"beta\",\"gamma\"]}}", .{ i, i, (i * 97) & 1023 });
            try jlist.appendSlice(allocator, piece);
        }
        try jlist.append(allocator, ']');
        runCase("parsers", "json_scan_nav_64k", JsonCtx{ .doc = jlist.items }, benchJsonScan);
    }

    // alloc_io
    if (wantGroup(filter, "alloc_io")) {
        var chunk: [64]u8 = undefined;
        fillAsciiText(&chunk);
        runCase("alloc_io", "array_u8_grow_256k", AllocCtx{ .chunk = &chunk }, benchGrow256k);
    }

    // math
    if (wantGroup(filter, "math")) {
        runCase("math", "math_exp_ln_50k", EmptyCtx{}, benchMathExpLn);
        runCase("math", "math_sin_cos_50k", EmptyCtx{}, benchMathSinCos);
        runCase("math", "math_atan2_pow_20k", EmptyCtx{}, benchMathAtan2Pow);
        runCase("math", "math_expm1_log1p_cbrt_50k", EmptyCtx{}, benchMathExpm1Log1pCbrt);
    }
}

const std = @import("std");
const builtin = @import("builtin");

pub const allocator: std.mem.Allocator = std.heap.smp_allocator;

pub inline fn nowNs() u64 {
    if (comptime builtin.os.tag == .linux) {
        const linux = std.os.linux;
        var ts: linux.timespec = undefined;
        _ = linux.clock_gettime(.MONOTONIC, &ts);
        return @as(u64, @intCast(ts.sec)) * 1_000_000_000 + @as(u64, @intCast(ts.nsec));
    } else {
        var ts: std.c.timespec = undefined;
        _ = std.c.clock_gettime(std.c.CLOCK.MONOTONIC, &ts);
        return @as(u64, @intCast(ts.sec)) * 1_000_000_000 + @as(u64, @intCast(ts.nsec));
    }
}

pub inline fn blackBoxU64(x: u64) u64 {
    var v = x;
    asm volatile (""
        : [v] "+r" (v),
        :
        : .{ .memory = true }
    );
    return v;
}

pub inline fn blackBoxF64(x: f64) f64 {
    var v = x;
    if (comptime builtin.cpu.arch == .x86_64) {
        asm volatile (""
            : [v] "+x" (v),
            :
            : .{ .memory = true }
        );
    } else if (comptime builtin.cpu.arch == .riscv64 or builtin.cpu.arch == .riscv32) {
        asm volatile (""
            : [v] "+f" (v),
            :
            : .{ .memory = true }
        );
    } else if (comptime builtin.cpu.arch == .aarch64) {
        asm volatile (""
            : [v] "+w" (v),
            :
            : .{ .memory = true }
        );
    } else {
        asm volatile (""
            : [v] "+m" (v),
            :
            : .{ .memory = true }
        );
    }
    return v;
}

pub inline fn blackBoxUsize(x: usize) usize {
    var v = x;
    asm volatile (""
        : [v] "+r" (v),
        :
        : .{ .memory = true }
    );
    return v;
}

pub inline fn splitmix64Next(state: *u64) u64 {
    state.* +%= 0x9e3779b97f4a7c15;
    var z = state.*;
    z = (z ^ (z >> 30)) *% 0xbf58476d1ce4e5b9;
    z = (z ^ (z >> 27)) *% 0x94d049bb133111eb;
    return z ^ (z >> 31);
}

pub inline fn f64ToBits(x: f64) u64 {
    return @bitCast(x);
}

pub inline fn bitsToF64(u: u64) f64 {
    return @bitCast(u);
}

fn sortSamples(a: []u64) void {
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

fn writeStdoutAll(bytes: []const u8) void {
    var off: usize = 0;
    while (off < bytes.len) {
        if (comptime builtin.os.tag == .linux) {
            const linux = std.os.linux;
            const rc = linux.write(1, bytes.ptr + off, bytes.len - off);
            const signed: isize = @bitCast(rc);
            if (signed <= 0) break;
            off += rc;
        } else {
            const rc = std.c.write(1, bytes.ptr + off, bytes.len - off);
            if (rc <= 0) break;
            off += @intCast(rc);
        }
    }
}

pub fn run(
    name: []const u8,
    variant: []const u8,
    comptime func: fn () u64,
    min_sample_ns: u64,
    num_samples_in: usize,
) void {
    const t0 = nowNs();
    var chk = blackBoxU64(func());
    var dt = nowNs() - t0;
    var batch: u64 = 1;
    if (dt < min_sample_ns) {
        if (dt == 0) dt = 1;
        batch = min_sample_ns / dt;
        if (batch < 1) batch = 1;
        if (batch > 1_000_000) batch = 1_000_000;
    }
    var w: u64 = 0;
    while (w < 2) : (w += 1) {
        chk = blackBoxU64(func());
    }

    var n = num_samples_in;
    if (n > 64) n = 64;
    if (n < 3) n = 3;
    var samples: [64]u64 = undefined;

    for (0..n) |s| {
        const start = nowNs();
        var acc: u64 = 0;
        var i: u64 = 0;
        while (i < batch) : (i += 1) {
            acc = blackBoxU64(func());
        }
        const elapsed = nowNs() - start;
        chk = acc;
        samples[s] = elapsed / batch;
    }

    sortSamples(samples[0..n]);
    const med = samples[n / 2];
    const min_v = samples[0];
    const p95 = samples[(n - 1) * 95 / 100];

    var buf: [256]u8 = undefined;
    const line = std.fmt.bufPrint(
        &buf,
        "RESULT {s} {s} {d} {d} {d} {d} {d}\n",
        .{ name, variant, chk, batch, med, min_v, p95 },
    ) catch unreachable;
    writeStdoutAll(line);
}

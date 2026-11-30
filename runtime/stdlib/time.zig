const std = @import("std");
const target = @import("builtin").target;
const mem = @import("memory.zig");
const nanoseconds_per_second = 1_000_000_000;

const Stamp = struct { seconds: i64, nanos: u32 };

fn clock(monotonic: bool) ?Stamp {
    if (target.cpu.arch == .wasm32) {
        const wasi = std.os.wasi;
        var time: wasi.timestamp_t = undefined;
        if (wasi.clock_time_get(if (monotonic) .MONOTONIC else .REALTIME, 1, &time) != .SUCCESS) return null;
        return .{ .seconds = @intCast(time / nanoseconds_per_second), .nanos = @intCast(time % nanoseconds_per_second) };
    }
    if (target.os.tag == .linux) {
        const linux = std.os.linux;
        var time: linux.timespec = undefined;
        if (linux.errno(linux.syscall2(.clock_gettime, @backingInt(if (monotonic) linux.clockid_t.MONOTONIC else linux.clockid_t.REALTIME), @intFromPtr(&time))) != .SUCCESS) return null;
        return .{ .seconds = time.sec, .nanos = @intCast(time.nsec) };
    }
    return null;
}

export fn ds_epoch_seconds() callconv(mem.abi) i64 {
    const time = clock(false) orelse return std.math.minInt(i64);
    return time.seconds;
}

export fn ds_monotonic_nanos() callconv(mem.abi) u64 {
    const time = clock(true) orelse return std.math.maxInt(u64);
    if (time.seconds < 0) return std.math.maxInt(u64);
    const seconds = std.math.mul(u64, @intCast(time.seconds), nanoseconds_per_second) catch return std.math.maxInt(u64);
    return std.math.add(u64, seconds, time.nanos) catch std.math.maxInt(u64);
}

const Date = struct { year: u32, month: u32, day: u32 };

// Count Gregorian years in 400-year eras starting on March 1. Starting
// after February keeps the leap day at the end of its computational year.
fn civilDate(days: i64) Date {
    const shifted = days + 719468;
    const era = @divFloor(shifted, 146097);
    const era_day = @mod(shifted, 146097);
    const era_year = @divTrunc(era_day - @divTrunc(era_day, 1460) +
        @divTrunc(era_day, 36524) - @divTrunc(era_day, 146096), 365);
    const year_day = era_day - (365 * era_year + @divTrunc(era_year, 4) - @divTrunc(era_year, 100));
    const month_index = @divTrunc(5 * year_day + 2, 153);
    const month = month_index + (if (month_index < 10) @as(i64, 3) else -9);
    return .{
        .year = @intCast(era * 400 + era_year + @intFromBool(month <= 2)),
        .month = @intCast(month),
        .day = @intCast(year_day - @divTrunc(153 * month_index + 2, 5) + 1),
    };
}

export fn ds_time_iso(seconds: i64, nanos: u32, output: u64) callconv(mem.abi) bool {
    if (nanos >= nanoseconds_per_second or seconds < -62167219200 or seconds > 253402300799) return false;
    const date = civilDate(@divFloor(seconds, 86400));
    const within_day: u32 = @intCast(@mod(seconds, 86400));
    const hour = within_day / 3600;
    const minute = (within_day / 60) % 60;
    const second = within_day % 60;
    var storage: [30]u8 = undefined;
    const prefix = std.fmt.bufPrint(&storage, "{d:0>4}-{d:0>2}-{d:0>2}T{d:0>2}:{d:0>2}:{d:0>2}", .{
        date.year, date.month, date.day, hour, minute, second,
    }) catch unreachable;
    const suffix = if (nanos == 0)
        std.fmt.bufPrint(storage[prefix.len..], "Z", .{}) catch unreachable
    else
        std.fmt.bufPrint(storage[prefix.len..], ".{d:0>9}Z", .{nanos}) catch unreachable;
    mem.append(output, storage[0 .. prefix.len + suffix.len]);
    return true;
}

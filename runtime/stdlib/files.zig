const std = @import("std");
const target = @import("builtin").target;
const checked = @import("../checked.zig");
const mem = @import("memory.zig");
const linux = std.os.linux;
const wasi = std.os.wasi;
const wasm = target.cpu.arch == .wasm32;
const supported = wasm or target.os.tag == .linux;

fn firstPreopen() ?wasi.fd_t {
    for (3..64) |candidate| {
        const fd: wasi.fd_t = @intCast(candidate);
        var prestat: wasi.prestat_t = undefined;
        if (wasi.fd_prestat_get(fd, &prestat) == .SUCCESS and prestat.pr_type == .DIR) return fd;
    }
    return null;
}

fn open(path: [:0]const u8, writing: bool) ?i32 {
    if (wasm) {
        const rights: wasi.rights_t = if (writing) .{ .FD_WRITE = true } else .{ .FD_READ = true };
        const flags: wasi.oflags_t = if (writing) .{ .CREAT = true, .TRUNC = true } else .{};
        var fd: wasi.fd_t = undefined;
        const directory = firstPreopen() orelse return null;
        if (wasi.path_open(directory, .{ .SYMLINK_FOLLOW = true }, path.ptr, path.len, flags, rights, .{}, .{}, &fd) != .SUCCESS) return null;
        return fd;
    }
    const flags: linux.O = if (writing) .{ .ACCMODE = .WRONLY, .CREAT = true, .TRUNC = true, .CLOEXEC = true } else .{ .CLOEXEC = true };
    while (true) {
        const result = linux.openat(linux.AT.FDCWD, path, flags, 0o666);
        switch (linux.errno(result)) {
            .SUCCESS => return @intCast(result),
            .INTR => continue,
            else => return null,
        }
    }
}

fn close(fd: i32) bool {
    if (wasm) return wasi.fd_close(fd) == .SUCCESS;
    return linux.errno(linux.close(fd)) == .SUCCESS;
}

fn read(fd: i32, buffer: []u8) ?usize {
    while (true) {
        if (wasm) {
            const iov = [1]wasi.iovec_t{.{ .base = buffer.ptr, .len = buffer.len }};
            var used: usize = undefined;
            switch (wasi.fd_read(fd, &iov, 1, &used)) {
                .SUCCESS => return used,
                .INTR => continue,
                else => return null,
            }
        }
        const used = linux.read(fd, buffer.ptr, buffer.len);
        switch (linux.errno(used)) {
            .SUCCESS => return used,
            .INTR => continue,
            else => return null,
        }
    }
}

fn write(fd: i32, bytes: []const u8) bool {
    var remaining = bytes;
    while (remaining.len != 0) {
        const used = if (wasm) count: {
            const iov = [1]wasi.ciovec_t{.{ .base = remaining.ptr, .len = remaining.len }};
            var used: usize = undefined;
            switch (wasi.fd_write(fd, &iov, 1, &used)) {
                .SUCCESS => break :count used,
                .INTR => continue,
                else => return false,
            }
        } else count: {
            const used = linux.write(fd, remaining.ptr, remaining.len);
            switch (linux.errno(used)) {
                .SUCCESS => break :count used,
                .INTR => continue,
                else => return false,
            }
        };
        if (used == 0 or used > remaining.len) return false;
        remaining = remaining[used..];
    }
    return true;
}

fn pathFrom(reference: u64, storage: *[4096]u8) ?[:0]const u8 {
    const length = mem.length(reference);
    if (length == 0 or length >= storage.len) return null;
    for (storage[0..length], 0..) |*byte, i| {
        byte.* = @truncate(mem.get(reference, @intCast(i)));
        if (byte.* == 0) return null;
    }
    storage[length] = 0;
    return storage[0..length :0];
}

export fn ds_file_read(path: u64, output: u64, limit: u32) callconv(mem.abi) bool {
    if (!supported) return false;
    var storage: [4096]u8 = undefined;
    const name = pathFrom(path, &storage) orelse return false;
    const fd = open(name, false) orelse return false;
    defer _ = close(fd);
    const first = mem.length(output);
    var complete = false;
    defer if (!complete) checked.truncateByteView(output, first);
    var buffer: [8192]u8 = undefined;
    var remaining = limit;
    while (true) {
        const count = read(fd, buffer[0..@min(buffer.len, @as(u64, remaining) + 1)]) orelse return false;
        if (count == 0) {
            complete = true;
            return true;
        }
        if (count > remaining) return false;
        mem.append(output, buffer[0..count]);
        remaining -= @intCast(count);
    }
}

export fn ds_file_write(path: u64, input: u64) callconv(mem.abi) bool {
    if (!supported) return false;
    var storage: [4096]u8 = undefined;
    const name = pathFrom(path, &storage) orelse return false;
    const buffer = mem.Buffer.snapshot(input) orelse return false;
    defer buffer.deinit();
    const fd = open(name, true) orelse return false;
    const written = write(fd, buffer.bytes);
    return close(fd) and written;
}

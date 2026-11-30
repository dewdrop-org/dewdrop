const std = @import("std");
const wasi = std.os.wasi;
const options = @import("../compiler_options.zig");

var storage: [8192]u8 = undefined;

pub fn configure() ?options.Options {
    var arg_count: usize = 0;
    var arg_bytes: usize = 0;
    var args: [3][*:0]u8 = undefined;
    if (wasi.args_sizes_get(&arg_count, &arg_bytes) != .SUCCESS or
        arg_count < 2 or arg_count > args.len or arg_bytes > storage.len or
        wasi.args_get(&args, &storage) != .SUCCESS) return null;
    const target = if (arg_count == 3)
        options.targetOption(options.argument(args[2]) orelse return null) orelse return null
    else
        0;
    return .{ .source = args[1], .target = target };
}

pub fn open(path: [:0]const u8) isize {
    var opened: wasi.fd_t = -1;
    const rights: wasi.rights_t = .{ .FD_READ = true, .FD_SEEK = true, .FD_FILESTAT_GET = true };
    if (wasi.path_open(3, .{ .SYMLINK_FOLLOW = true }, path.ptr, path.len, .{}, rights, .{}, .{}, &opened) != .SUCCESS) return -1;
    return opened;
}

pub fn size(file: isize) i64 {
    var stat: wasi.filestat_t = undefined;
    if (wasi.fd_filestat_get(@intCast(file), &stat) != .SUCCESS or stat.filetype != .REGULAR_FILE or
        stat.size > std.math.maxInt(i64)) return -1;
    return @intCast(stat.size);
}

pub fn readAt(file: isize, data: [*]u8, count: usize, offset: u64) isize {
    const iov = [1]wasi.iovec_t{.{ .base = data, .len = count }};
    var read: usize = 0;
    const status = wasi.fd_pread(@intCast(file), &iov, iov.len, offset, &read);
    if (status == .INTR) return -4;
    if (status != .SUCCESS) return -1;
    return @intCast(read);
}

pub fn close(file: isize) void {
    _ = wasi.fd_close(@intCast(file));
}

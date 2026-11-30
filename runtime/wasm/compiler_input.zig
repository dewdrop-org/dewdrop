const std = @import("std");
const wasi = std.os.wasi;

var file: wasi.fd_t = -1;
var requested_target: u32 = 0;

pub fn target() u32 {
    return requested_target;
}

pub fn size() i64 {
    var arg_count: usize = 0;
    var arg_bytes: usize = 0;
    var args: [3][*:0]u8 = undefined;
    var storage: [8192]u8 = undefined;
    if (wasi.args_sizes_get(&arg_count, &arg_bytes) != .SUCCESS or
        arg_count < 2 or arg_count > args.len or arg_bytes > storage.len or
        wasi.args_get(&args, &storage) != .SUCCESS) return -1;
    if (arg_count == 3) {
        const option = std.mem.span(args[2]);
        requested_target = if (std.mem.eql(u8, option, "--target=x86_64")) 1
            else if (std.mem.eql(u8, option, "--target=aarch64")) 2
            else if (std.mem.eql(u8, option, "--target=wasm32-fp16")) 4
            else if (std.mem.eql(u8, option, "--target=x86_64-fp16")) 5
            else if (std.mem.eql(u8, option, "--target=aarch64-fp16")) 6
            else if (std.mem.eql(u8, option, "--target=wasm32")) 0
            else return -1;
    }

    const name = std.mem.span(args[1]);
    var opened: wasi.fd_t = -1;
    const rights: wasi.rights_t = .{ .FD_READ = true, .FD_SEEK = true, .FD_FILESTAT_GET = true };
    if (wasi.path_open(3, .{}, name.ptr, name.len, .{}, rights, .{}, .{}, &opened) != .SUCCESS) return -1;
    var stat: wasi.filestat_t = undefined;
    if (wasi.fd_filestat_get(opened, &stat) != .SUCCESS or stat.filetype != .REGULAR_FILE or
        stat.size > std.math.maxInt(i64))
    {
        _ = wasi.fd_close(opened);
        return -1;
    }
    file = opened;
    return @intCast(stat.size);
}

pub fn readAt(data: [*]u8, count: usize, offset: u64) isize {
    const iov = [1]wasi.iovec_t{.{ .base = data, .len = count }};
    var read: usize = 0;
    const status = wasi.fd_pread(file, &iov, iov.len, offset, &read);
    if (status == .INTR) return -4;
    if (status != .SUCCESS) return -1;
    return @intCast(read);
}

pub fn close() void {
    if (file >= 0) _ = wasi.fd_close(file);
    file = -1;
}

const Handle = *anyopaque;
const std = @import("std");
extern "kernel32" fn GetStdHandle(kind: u32) ?Handle;
extern "kernel32" fn CreateFileW(path: [*:0]const u16, access: u32, share: u32, attributes: ?*anyopaque, disposition: u32, flags: u32, template: ?Handle) ?Handle;
extern "kernel32" fn CloseHandle(file: Handle) c_int;
extern "kernel32" fn GetFileSizeEx(file: Handle, bytes: *i64) c_int;
extern "kernel32" fn SetFilePointerEx(file: Handle, offset: i64, current: ?*i64, origin: u32) c_int;
extern "kernel32" fn ReadFile(file: Handle, data: [*]u8, size: u32, count: *u32, overlapped: ?*anyopaque) c_int;

var wide_path: [4096]u16 = undefined;

fn descriptor(file: ?Handle) isize {
    return @bitCast(@intFromPtr(file orelse return -1));
}

fn handle(file: isize) Handle {
    return @ptrFromInt(@as(usize, @bitCast(file)));
}

export fn dd_compiler_stdin() isize {
    return descriptor(GetStdHandle(@bitCast(@as(i32, -10))));
}

export fn dd_compiler_open(path: [*:0]const u8, length: usize) isize {
    if (length >= wide_path.len) return -1;
    const name = path[0..length];
    const count = std.unicode.utf8ToUtf16Le(wide_path[0 .. wide_path.len - 1], name) catch return -1;
    wide_path[count] = 0;
    // GENERIC_READ, FILE_SHARE_READ, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL
    return descriptor(CreateFileW(wide_path[0..count :0].ptr, 0x80000000, 1, null, 3, 0x80, null));
}

export fn dd_compiler_close(file: isize) void {
    _ = CloseHandle(handle(file));
}

export fn dd_compiler_size(file: isize) i64 {
    var bytes: i64 = 0;
    if (GetFileSizeEx(handle(file), &bytes) == 0) return -1;
    return bytes;
}

export fn dd_compiler_read_at(descriptor_value: isize, data: [*]u8, size: usize, offset: u64) isize {
    const file = handle(descriptor_value);
    if (SetFilePointerEx(file, @intCast(offset), null, 0) == 0) return -1;
    var count: u32 = 0;
    if (ReadFile(file, data, @intCast(size), &count, null) == 0) return -1;
    return count;
}

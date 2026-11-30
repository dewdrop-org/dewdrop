const Handle = *anyopaque;
extern "kernel32" fn GetStdHandle(kind: u32) ?Handle;
extern "kernel32" fn GetFileSizeEx(file: Handle, bytes: *i64) c_int;
extern "kernel32" fn SetFilePointerEx(file: Handle, offset: i64, current: ?*i64, origin: u32) c_int;
extern "kernel32" fn ReadFile(file: Handle, data: [*]u8, size: u32, count: *u32, overlapped: ?*anyopaque) c_int;

var input: ?Handle = null;

export fn dd_compiler_size() i64 {
    const file = GetStdHandle(@bitCast(@as(i32, -10))) orelse return -1;
    var bytes: i64 = 0;
    if (GetFileSizeEx(file, &bytes) == 0) return -1;
    input = file;
    return bytes;
}

export fn dd_compiler_read_at(data: [*]u8, size: usize, offset: u64) isize {
    const file = input orelse return -1;
    if (SetFilePointerEx(file, @intCast(offset), null, 0) == 0) return -1;
    var count: u32 = 0;
    if (ReadFile(file, data, @intCast(size), &count, null) == 0) return -1;
    return count;
}

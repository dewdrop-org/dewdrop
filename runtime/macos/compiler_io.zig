extern "System" fn lseek(fd: c_int, offset: i64, origin: c_int) i64;
extern "System" fn pread(fd: c_int, data: [*]u8, size: usize, offset: i64) isize;
extern "System" fn open(path: [*:0]const u8, flags: c_int, ...) c_int;
extern "System" fn close(fd: c_int) c_int;
extern "System" fn __error() *c_int;

export fn dd_compiler_stdin() isize {
    return 0;
}

export fn dd_compiler_open(path: [*:0]const u8, _: usize) isize {
    return open(path, 0x1000004); // O_CLOEXEC | O_NONBLOCK
}

export fn dd_compiler_close(file: isize) void {
    _ = close(@intCast(file));
}

export fn dd_compiler_size(file: isize) i64 {
    return lseek(@intCast(file), 0, 2);
}

export fn dd_compiler_read_at(file: isize, data: [*]u8, size: usize, offset: u64) isize {
    const result = pread(@intCast(file), data, size, @intCast(offset));
    return if (result < 0 and __error().* == 4) -4 else result;
}

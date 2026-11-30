extern "System" fn lseek(fd: c_int, offset: i64, origin: c_int) i64;
extern "System" fn pread(fd: c_int, data: [*]u8, size: usize, offset: i64) isize;
extern "System" fn __error() *c_int;

export fn dd_compiler_size() i64 {
    return lseek(0, 0, 2);
}

export fn dd_compiler_read_at(data: [*]u8, size: usize, offset: u64) isize {
    const result = pread(0, data, size, @intCast(offset));
    return if (result < 0 and __error().* == 4) -4 else result;
}

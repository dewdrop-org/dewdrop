// Platform ABI for the checked runtime. Memory sizes use 64 KiB granules.
extern fn dd_os_reserve(size: usize, code: bool) ?[*]u8;
extern fn dd_os_commit(address: [*]u8, size: usize, code: bool) bool;
extern fn dd_os_publish(address: [*]u8, size: usize) bool;
extern fn dd_os_release(address: [*]u8, size: usize) bool;
extern fn dd_os_write(fd: u32, address: [*]const u8, size: usize) isize;
extern fn dd_os_exit(status: u32) noreturn;
extern fn dd_os_thread_key() usize;

pub const reserve = dd_os_reserve;
pub const commit = dd_os_commit;
pub const publish = dd_os_publish;
pub const release = dd_os_release;
pub const exit = dd_os_exit;
pub inline fn threadKey() usize {
    const target = @import("builtin").target;
    if (target.os.tag == .linux and target.cpu.arch == .x86_64) {
        // Linux x86-64 startup provides the same TLS key as the platform ABI.
        return asm ("movq %%fs:0, %[key]"
            : [key] "=r" (-> usize),
        );
    }
    return dd_os_thread_key();
}

pub fn allocateScratch(size: usize) ?[*]u8 {
    const linux = @import("std").os.linux;
    const result = linux.mmap(null, size, .{ .READ = true, .WRITE = true }, .{ .TYPE = .PRIVATE, .ANONYMOUS = true }, -1, 0);
    return if (linux.errno(result) == .SUCCESS) @ptrFromInt(result) else null;
}

pub fn discardScratch(address: [*]u8, size: usize) bool {
    const linux = @import("std").os.linux;
    return linux.errno(linux.madvise(address, size, linux.MADV.DONTNEED)) == .SUCCESS;
}

pub fn resizeScratch(address: [*]u8, old_size: usize, new_size: usize) ?[*]u8 {
    const linux = @import("std").os.linux;
    const result = linux.mremap(address, old_size, new_size, .{ .MAYMOVE = true }, null);
    return if (linux.errno(result) == .SUCCESS) @ptrFromInt(result) else null;
}

pub fn write(fd: u32, bytes: []const u8) bool {
    var offset: usize = 0;
    while (offset < bytes.len) {
        const remaining = bytes[offset..];
        const written = dd_os_write(fd, remaining.ptr, remaining.len);
        if (written == -4) continue; // normalized interruption
        if (written <= 0 or written > remaining.len) return false;
        offset += @intCast(written);
    }
    return true;
}

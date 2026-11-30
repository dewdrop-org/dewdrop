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
pub const threadKey = dd_os_thread_key;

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
